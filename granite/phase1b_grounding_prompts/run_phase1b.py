"""Frozen Phase1B experiment; never executes original application code."""
import collections,datetime,hashlib,json,os,psutil,socket,subprocess,threading,time,uuid,urllib.request
from pathlib import Path
from client import GraniteClient,InferenceError,selector_schema
ROOT=Path(__file__).resolve().parent;PHASE1=ROOT.parent;PROJECT=PHASE1.parent

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,data):
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
def integrity():
    original=load(ROOT/'original97.sha256.json');old=load(ROOT/'phase1_files.sha256.json')
    a=[n for n,h in original.items() if not (PROJECT/n).is_file() or sha(PROJECT/n)!=h]
    b=[n for n,h in old.items() if not (PHASE1/n).is_file() or sha(PHASE1/n)!=h]
    current={str(p.relative_to(PHASE1)) for p in PHASE1.rglob('*') if p.is_file() and not p.is_relative_to(ROOT)}
    return {'original_files_checked':len(original),'original_changed':a,'phase1_files_checked':len(old),'phase1_changed':b,'unexpected_new_phase1_files':sorted(current-set(old)),'unchanged':not a and not b and current==set(old)}
def verify_freeze():
    freeze=load(ROOT/'evaluation_freeze.json')
    for n,h in freeze['files'].items():
        if sha(ROOT/n)!=h:raise RuntimeError('Frozen protocol changed: '+n)
class Monitor:
    def __init__(self,pid):self.pid=pid;self.rows=[];self.last={};self.stop=threading.Event();self.thread=threading.Thread(target=self.sample,daemon=True)
    def sample(self):
        while not self.stop.is_set():
            rss=cpu=0;errors=[];remote=[]
            try:
                root=psutil.Process(self.pid)
                for p in [root]+root.children(recursive=True):
                    try:
                        rss+=p.memory_info().rss;times=p.cpu_times();total=times.user+times.system;key=(p.pid,p.create_time());previous=self.last.get(key)
                        if previous is not None:cpu+=max(0,total-previous)
                        self.last[key]=total
                        for c in p.net_connections(kind='inet'):
                            if c.raddr and c.raddr.ip not in ('127.0.0.1','::1'):remote.append(c.raddr.ip)
                    except (psutil.NoSuchProcess,psutil.AccessDenied) as exc:errors.append(type(exc).__name__)
            except (psutil.NoSuchProcess,psutil.AccessDenied):break
            self.rows.append({'elapsed':time.perf_counter()-self.started,'rss_bytes':rss,'cpu_delta_seconds':cpu,'sampling_errors':errors,'nonloopback':remote});self.stop.wait(.25)
    def __enter__(self):self.started=time.perf_counter();self.thread.start();return self
    def __exit__(self,*a):self.stop.set();self.thread.join(3)
    def result(self):
        elapsed=time.perf_counter()-self.started;cpu=sum(r['cpu_delta_seconds'] for r in self.rows)
        return {'peak_tree_rss_bytes':max((r['rss_bytes'] for r in self.rows),default=None),'cpu_percent_machine':cpu/max(elapsed,.001)*100/(psutil.cpu_count() or 1),'cpu_percent_one_core':cpu/max(elapsed,.001)*100,'sampling_interval_target_seconds':.25,'raw_samples':self.rows,'limitations':'250ms sampling misses brief peaks/connections; CPU omits first interval; summed RSS can double count shared pages.'}
def extraction_schema(ids):
    return {'type':'object','properties':{'support_status':{'type':'string','enum':['supported','prohibited','not_established']},'facts':{'type':'array','maxItems':16,'items':{'type':'object','properties':{'source_id':{'type':'integer','enum':ids},'kind':{'type':'string','enum':['fact','condition','restriction','threshold','exception','recovery']},'quote':{'type':'string','minLength':1}},'required':['source_id','kind','quote'],'additionalProperties':False}}},'required':['support_status','facts'],'additionalProperties':False}
def evidence_text(evidence):return '\n\n'.join(f"[{i}] (PDF page {p['page']}): {p['text']}" for i,p in evidence.items())
def reg_evidence(c):return c['evidence'] if isinstance(c['evidence'],dict) else {str(i+1):p for i,p in enumerate(c['evidence'])}
def health():
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}));result={}
    for name,url in [('ollama','http://127.0.0.1:11434/api/version'),('gradio','http://127.0.0.1:7860/')]:
        try:
            with http.open(url,timeout=5) as r:result[name]=r.status
        except Exception as exc:result[name]=str(exc)
    return result

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--execution-approved',action='store_true');a=p.parse_args()
    if not a.execution_approved:p.error('Explicit experiment execution authorization required')
    verify_freeze();before=integrity()
    if not before['unchanged']:raise RuntimeError('STOP: integrity mismatch '+repr(before))
    settings=load(PHASE1/'artifacts.lock.json');model=PHASE1/'artifacts'/settings['model']['filename'];archive=PHASE1/'artifacts'/settings['runtime']['filename']
    for key,path in [('model',model),('runtime',archive)]:
        if path.stat().st_size!=settings[key]['size'] or sha(path)!=settings[key]['sha256']:raise RuntimeError('STOP checksum mismatch '+key)
    runtime=PHASE1/'artifacts/runtime';manifest=load(PHASE1/'artifacts/runtime_files.sha256.json')
    for name,h in manifest.items():
        if sha(runtime/name)!=h:raise RuntimeError('STOP extracted runtime mismatch')
    exe=list(runtime.rglob('llama-server.exe'))
    if len(exe)!=1:raise RuntimeError('Expected exactly one verified executable')
    exe=exe[0]
    with socket.socket() as s:s.bind(('127.0.0.1',18081))
    run=ROOT/'runs'/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]);run.mkdir(parents=True);tmp=run/'tmp';tmp.mkdir()
    env=os.environ.copy();env.update(TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp),LLAMA_CACHE=str(tmp/'llama-cache'),HF_HOME=str(tmp/'hf'),XDG_CACHE_HOME=str(tmp/'cache'),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    for name in list(env):
        if name.upper() in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY'):env.pop(name)
    cmd=[str(exe),'-m',os.path.relpath(model,run),'--alias','granite-phase1b','--host','127.0.0.1','--port','18081','-t','6','-tb','6','-c','4096','-b','128','-ub','128','-ngl','0','--parallel','1','--offline','--jinja','--no-webui']
    result={'status':'starting','run_id':run.name,'before_integrity':before,'before_services':health(),'artifacts':settings,'command':[str(exe.relative_to(PHASE1))]+cmd[1:],'protocol':load(ROOT/'evaluation_freeze.json'),'rows':[],'settings':{'threads':6,'threads_batch':6,'context':4096,'batch':128,'ubatch':128,'slots':1,'gpu_layers':0,'temperature':0,'seed':0,'stream':False,'cache_prompt':False,'selection_max_tokens':200,'generation_max_tokens':320,'extraction_max_tokens':1024,'request_timeout_seconds':120},'semantic_assessment':'pending separate review; no keyword-only accuracy claims'}
    prompts={k:load(ROOT/'prompts'/f'{k}.json') for k in ('A_original','B_grounding','C_structured')};configs={'A':prompts['A_original'],'B':prompts['B_grounding'],'C':prompts['C_structured']}
    original_run=PHASE1/'runs/20261115T130256Z-f3b07d5e/results.json';baseline=load(original_run)
    for index,r in enumerate(baseline['rows']):result['rows'].append({'configuration':'A','split':'regression','historical_phase1':True,'historical_row':index+1,'case_id':r['case_id'],'stage':r['stage'],'record':r['record'],'resources':r['resources'],'repetition':r['repetition'],'phase':r['phase']})
    result['baseline_source']={'relative_path':str(original_run.relative_to(PHASE1)),'sha256':sha(original_run),'note':'Original Phase1 rows reused, not rerun or overwritten. Performance historical and not concurrent.'}
    proc=None;client=GraniteClient('http://127.0.0.1:18081','granite-phase1b',120);counter=0
    def invoke(config,split,caseid,stage,system,user,limit,evidence,schema=None):
        nonlocal counter
        with Monitor(proc.pid) as monitor:
            try:record=client.complete(system,user,limit,schema)
            except InferenceError as exc:record=exc.record
        row={'configuration':config,'split':split,'case_id':caseid,'stage':stage,'historical_phase1':False,'record':record,'resources':monitor.result()}
        if stage=='extraction' and record.get('parsed'):
            facts=record['parsed'].get('facts',[]);row['quote_provenance']=[{'source_id':f['source_id'],'exact_substring':f['quote'] in evidence.get(str(f['source_id']),{}).get('text',''),'normalized_substring':' '.join(f['quote'].split()) in ' '.join(evidence.get(str(f['source_id']),{}).get('text','').split())} for f in facts]
        result['rows'].append(row);counter+=1;save(run/f'row-{counter:03d}.json',row)
        print(split,config,caseid,stage,record['status'],round(record['wall_seconds'],2),flush=True)
        if proc.poll() is not None or record.get('error_type') in ('TimeoutError','URLError'):raise RuntimeError('Runtime became unstable; preserving outputs and stopping owned server')
        return row
    def extract(split,caseid,question,evidence):return invoke('C',split,caseid,'extraction',configs['C']['extraction'],'QUESTION: '+question+'\nMANUAL PASSAGES:\n'+evidence_text(evidence),1024,evidence,extraction_schema([int(i) for i in evidence]))
    def append_draft(user,row):return user+'\n\nEXTRACTED EVIDENCE (fallible draft; original passages remain authoritative):\n'+row['record'].get('content','[Extraction failed; no usable extracted evidence]')
    try:
        with (run/'server.stdout.log').open('wb') as stdout,(run/'server.stderr.log').open('wb') as stderr:
            start=time.perf_counter();proc=subprocess.Popen(cmd,cwd=str(run),env=env,stdout=stdout,stderr=stderr,creationflags=subprocess.CREATE_NO_WINDOW);result['server_pid']=proc.pid
            with Monitor(proc.pid) as mon:
                while True:
                    if proc.poll() is not None:raise RuntimeError('Server startup failed')
                    if time.perf_counter()-start>180:raise TimeoutError('Server startup timeout')
                    try:
                        if client.get('/health').get('status')=='ok':break
                    except Exception:pass
                    time.sleep(.25)
            result['startup']={'process_to_health_seconds':time.perf_counter()-start,'resources':mon.result()};result['props']=client.get('/props')
            if result['props']['default_generation_settings']['n_ctx']!=4096 or result['props']['total_slots']!=1:raise RuntimeError('Unexpected runtime settings')
            save(run/'startup.json',{'startup':result['startup'],'props':result['props'],'server_pid':proc.pid})
            regression=load(ROOT/'test_cases.json')['cases']
            for index,case in enumerate(regression):
                for config in (['B','C'] if index%2==0 else ['C','B']):
                    stage=case['stage'];caseid=case['id']
                    if stage=='basic':invoke(config,'regression',caseid,stage,case['system'],case['user'],case['max_tokens'],{});continue
                    evidence=reg_evidence(case);question=case['user'].split('\n',1)[0].removeprefix('QUESTION: ');user=case['user']
                    if config=='C':draft=extract('regression',caseid,question,evidence);user=append_draft(user,draft)
                    invoke(config,'regression',caseid,stage,configs[config][stage],user,case['max_tokens'],evidence,selector_schema([int(i) for i in evidence]) if stage=='selection' else None)
            holdouts=load(ROOT/'holdout_cases.json')['cases']
            for index,case in enumerate(holdouts):
                order=['A','B','C'];order=order[index%3:]+order[:index%3]
                evidence=case['evidence'];q=case['question'];selection_user='QUESTION: '+q+'\nMANUAL PASSAGES:\n'+evidence_text(evidence);generation_user='QUESTION: '+q+'\nMANUAL FACTS:\n'+evidence_text(evidence)
                for config in order:
                    su,gu=selection_user,generation_user
                    if config=='C':draft=extract('holdout',case['id'],q,evidence);su=append_draft(su,draft);gu=append_draft(gu,draft)
                    invoke(config,'holdout',case['id'],'selection',configs[config]['selection'],su,200,evidence,selector_schema([int(i) for i in evidence]))
                    invoke(config,'holdout',case['id'],'generation',configs[config]['generation'],gu,320,evidence)
            result['status']='completed';verify_freeze()
    except BaseException as exc:result.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
        result['owned_server_stopped']=proc is None or proc.poll() is not None
        result['after_integrity']=integrity();result['after_services']=health();save(run/'results.json',result)
        print('SAVED',run/'results.json',flush=True)
        if not result['after_integrity']['unchanged']:print('STOP: INTEGRITY DIFFERENCES',result['after_integrity'],flush=True)
if __name__=='__main__':main()
