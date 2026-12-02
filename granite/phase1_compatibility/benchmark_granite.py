"""Managed CPU-only Phase 1 runner; starts/stops only its own server."""
import argparse,datetime,hashlib,json,os,socket,subprocess,threading,time,uuid
from pathlib import Path
import psutil
from granite_client import GraniteClient
from setup_artifacts import verify,sha256
from test_granite import run_case
ROOT=Path(__file__).resolve().parent

def write_new(path,data):
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
def check_protected():
    expected=json.loads((ROOT/'protected_files.sha256.json').read_text())
    changed=[name for name,digest in expected.items() if not (ROOT.parent/name).is_file() or sha256(ROOT.parent/name)!=digest]
    return {'checked_files':len(expected),'changed_files':changed,'unchanged':not changed}
class Monitor:
    def __init__(self,pid):
        self.pid=pid;self.rows=[];self.stop=threading.Event();self.known={};self.thread=threading.Thread(target=self.sample,daemon=True)
    def __enter__(self):self.started=time.perf_counter();self.thread.start();return self
    def sample(self):
        while not self.stop.is_set():
            try:
                root=psutil.Process(self.pid);procs=[root]+root.children(recursive=True);rss=cpu=0;connections=[];errors=[]
                for p in procs:
                    try:
                        rss+=p.memory_info().rss;t=p.cpu_times();total=t.user+t.system;identity=(p.pid,p.create_time());last=self.known.get(identity)
                        if last is not None:cpu+=max(0,total-last)
                        self.known[identity]=total
                        for c in p.net_connections(kind='inet'):
                            if c.raddr and c.raddr.ip not in ('127.0.0.1','::1'):connections.append({'pid':p.pid,'remote_ip':c.raddr.ip})
                    except (psutil.NoSuchProcess,psutil.AccessDenied) as exc:errors.append(type(exc).__name__)
                self.rows.append({'elapsed_seconds':time.perf_counter()-self.started,'rss_bytes':rss,'cpu_delta_seconds':cpu,'nonloopback_connections':connections,'sampling_errors':errors})
            except (psutil.NoSuchProcess,psutil.AccessDenied):break
            self.stop.wait(.25)
    def __exit__(self,*args):self.stop.set();self.thread.join(timeout=3)
    def result(self):
        elapsed=max(.001,time.perf_counter()-self.started);cpu=sum(r['cpu_delta_seconds'] for r in self.rows)
        return {'sampling_interval_seconds':.25,'samples':len(self.rows),'peak_tree_rss_bytes':max((r['rss_bytes'] for r in self.rows),default=None),
            'cpu_time_delta_seconds':cpu,'cpu_percent_one_core_basis':100*cpu/elapsed,'cpu_percent_machine_basis':100*cpu/elapsed/(psutil.cpu_count() or 1),
            'nonloopback_connections_seen':[c for r in self.rows for c in r['nonloopback_connections']],
            'sampling_errors':[e for r in self.rows for e in r['sampling_errors']],
            'sampled_wall_seconds':elapsed,'raw_samples':self.rows,'limitations':'RSS sums shared pages more than once; 250ms sampling misses short peaks/connections; CPU excludes first sample and may miss short-lived children. No firewall-enforced egress proof.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--execution-approved',action='store_true');p.add_argument('--repetitions',type=int,default=3);p.add_argument('--port',type=int,default=18080);a=p.parse_args()
    if not a.execution_approved:p.error('Explicit approval required before executing external runtime')
    if a.repetitions<3:p.error('At least three warm repetitions required')
    lock=json.loads((ROOT/'artifacts.lock.json').read_text());model=ROOT/'artifacts'/lock['model']['filename'];archive=ROOT/'artifacts'/lock['runtime']['filename']
    verify(model,lock['model']);verify(archive,lock['runtime'])
    runtime=ROOT/'artifacts/runtime';manifest=json.loads((ROOT/'artifacts/runtime_files.sha256.json').read_text())
    for name,digest in manifest.items():
        if not (runtime/name).resolve().is_relative_to(runtime.resolve()) or sha256(runtime/name)!=digest:raise RuntimeError('Runtime file changed or unsafe path: '+name)
    exes=list(runtime.rglob('llama-server.exe'))
    if len(exes)!=1:raise RuntimeError('Expected exactly one official llama-server.exe')
    exe=exes[0];before=check_protected()
    if not before['unchanged']:raise RuntimeError('Protected files changed since preparation; inspect before continuing')
    with socket.socket() as probe:probe.bind(('127.0.0.1',a.port))
    run=ROOT/'runs'/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]);run.mkdir(parents=True)
    data={'status':'starting','run_id':run.name,'artifacts':lock,'protected_before':before,'rows':[],
        'settings':{'threads':6,'threads_batch':6,'context':4096,'batch':128,'ubatch':128,'gpu_layers':0,'parallel':1,'temperature':0,'seed':0,'cache_prompt':False},
        'hardware':{'logical_cpus':psutil.cpu_count(),'physical_cpus':psutil.cpu_count(logical=False),'ram_bytes':psutil.virtual_memory().total},
        'offline_assessment':'Local model path, --offline, loopback HTTP. Sampling is not firewall proof.',
        'semantic_review_status':'pending independent review; automated checks are partial'}
    creation=getattr(subprocess,'CREATE_NO_WINDOW',0);env=os.environ.copy()
    temporary=run/'tmp';temporary.mkdir()
    env.update(TEMP=str(temporary),TMP=str(temporary),TMPDIR=str(temporary),LLAMA_CACHE=str(temporary/'llama-cache'),HF_HOME=str(temporary/'huggingface'),XDG_CACHE_HOME=str(temporary/'cache'))
    env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1')
    for name in list(env):
        if name.upper() in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY'):env.pop(name)
    cmd=[str(exe),'-m',os.path.relpath(model,exe.parent),'--alias','granite-phase1','--host','127.0.0.1','--port',str(a.port),'-t','6','-tb','6','-c','4096','-b','128','-ub','128','-ngl','0','--parallel','1','--offline','--jinja','--no-webui']
    data['command']=[str(exe.relative_to(ROOT))]+cmd[1:]
    client=GraniteClient('http://127.0.0.1:'+str(a.port));proc=None;stable=True
    try:
        version=subprocess.run([str(exe),'--version'],capture_output=True,text=True,timeout=20,creationflags=creation,env=env,cwd=str(exe.parent))
        data['runtime_version']={'returncode':version.returncode,'stdout':version.stdout,'stderr':version.stderr}
        if version.returncode:raise RuntimeError('Runtime version command failed')
        with (run/'server.stdout.log').open('wb') as stdout,(run/'server.stderr.log').open('wb') as stderr:
            started=time.perf_counter();proc=subprocess.Popen(cmd,stdout=stdout,stderr=stderr,env=env,cwd=str(exe.parent),creationflags=creation);data['server_pid']=proc.pid
            with Monitor(proc.pid) as mon:
                while True:
                    if proc.poll() is not None:raise RuntimeError('Server exited during startup; inspect logs')
                    if time.perf_counter()-started>180:raise TimeoutError('Startup health timeout')
                    try:
                        if client.get('/health').get('status')=='ok':break
                    except Exception:pass
                    time.sleep(.25)
            data['startup']={'process_to_health_seconds':time.perf_counter()-started,'resources':mon.result(),'classification':'Fresh process startup, not guaranteed cold filesystem cache or pure loading time'}
            for path in ['/props','/v1/models']:
                try:data[path]=client.get(path)
                except Exception as exc:data[path]={'error':str(exc)}
            props=data.get('/props',{});template=props.get('chat_template')
            data['chat_template']={'source':'GGUF embedded template via --jinja; no override','sha256':hashlib.sha256(template.encode()).hexdigest() if isinstance(template,str) else None}
            if not template:raise RuntimeError('Cannot verify nonempty embedded chat template from /props')
            cases=json.loads((ROOT/'test_cases.json').read_text(encoding='utf-8'))['cases'];write_new(run/'test_cases.json',cases)
            phases=[('first_request',[(cases[0],0)]),('warm',[(c,i+1) for i in range(a.repetitions) for c in cases])]
            for phase,selected in phases:
                for case,repetition in selected:
                    with Monitor(proc.pid) as mon:row=run_case(client,case)
                    row.update(phase=phase,repetition=repetition,resources=mon.result());timings=row['record'].get('timings',{});usage=row['record'].get('usage',{})
                    predicted_ms=timings.get('predicted_ms');tokens=usage.get('completion_tokens')
                    row['derived']={'prompt_seconds':timings.get('prompt_ms')/1000 if isinstance(timings.get('prompt_ms'),(int,float)) else None,
                        'generation_seconds':predicted_ms/1000 if isinstance(predicted_ms,(int,float)) else None,
                        'decode_tokens_per_second':tokens/(predicted_ms/1000) if isinstance(tokens,int) and isinstance(predicted_ms,(int,float)) and predicted_ms>0 else None}
                    data['rows'].append(row);write_new(run/f'row-{len(data["rows"]):03d}.json',row)
                    print(case['id'],phase,row['record']['status'],round(row['record']['wall_seconds'],3),flush=True)
                    if row['record'].get('error_type') in ('TimeoutError','URLError') or proc.poll() is not None:stable=False;break
                if not stable:break
            data['status']='completed' if stable else 'stopped_runtime_unstable'
    except Exception as exc:data.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
    finally:
        if proc is not None:
            try:
                # Terminate only the exact Popen server owned by this run.
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
                data['owned_server_stopped']=proc.poll() is not None
            except psutil.NoSuchProcess:data['owned_server_stopped']=True
        data['protected_after']=check_protected();data['protected_unchanged']=data['protected_after']['unchanged'];write_new(run/'results.json',data)
        print('Saved',run/'results.json',flush=True)
if __name__=='__main__':main()
