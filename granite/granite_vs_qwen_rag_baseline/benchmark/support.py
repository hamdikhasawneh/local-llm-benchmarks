"""Benchmark-owned IPC, resource sampling and append-only data helpers."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from runtime_environment import configure_environment,ROOT
configure_environment()
import datetime,hashlib,json,os,psutil,subprocess,threading,time,uuid
BENCH=ROOT/'benchmark';PYTHON=sys.executable

def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,data):
    Path(p).parent.mkdir(parents=True,exist_ok=True)
    with Path(p).open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:6]
class Worker:
    def __init__(self,configuration,directory):
        self.configuration=configuration;self.directory=Path(directory);self.directory.mkdir(parents=True,exist_ok=True);self.err=(self.directory/'stderr.log').open('xb');env=os.environ.copy()
        self.process=subprocess.Popen([PYTHON,'-B','-u',str(BENCH/'worker.py'),'--configuration',configuration,'--log-dir',str(self.directory)],cwd=str(BENCH),env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.err,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Worker startup failed; inspect '+str(self.directory))
        self.ready=json.loads(line);assert self.ready.get('ready'),self.ready;save(self.directory/'startup.json',self.ready)
    def call(self,operation,**kwargs):
        request=dict(operation=operation,**kwargs);start=time.perf_counter();self.process.stdin.write(json.dumps(request,ensure_ascii=False)+'\n');self.process.stdin.flush();line=self.process.stdout.readline()
        if not line:raise RuntimeError('Worker exited unexpectedly')
        response=json.loads(line);response['ipc_total_seconds']=time.perf_counter()-start
        if not response['ok']:raise RuntimeError(response)
        return response
    def stop(self):
        if self.process.poll() is None:
            try:self.call('shutdown');self.process.wait(timeout=20)
            except Exception:
                self.process.terminate()
                try:self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        if not self.err.closed:self.err.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.stop()
class Monitor:
    def __init__(self,pids):self.pids=list(pids);self.rows=[];self.last={};self.event=threading.Event();self.thread=threading.Thread(target=self.sample,daemon=True)
    def sample(self):
        psutil.cpu_percent(None)
        while not self.event.is_set():
            seen={};errors=[];rss=cpu=0
            for pid in self.pids:
                try:
                    p=psutil.Process(pid)
                    for x in [p]+p.children(recursive=True):seen[(x.pid,x.create_time())]=x
                except (psutil.NoSuchProcess,psutil.AccessDenied) as exc:errors.append(type(exc).__name__)
            for key,p in seen.items():
                try:
                    rss+=p.memory_info().rss;t=p.cpu_times();total=t.user+t.system
                    if key in self.last:cpu+=max(0,total-self.last[key])
                    self.last[key]=total
                except (psutil.NoSuchProcess,psutil.AccessDenied) as exc:errors.append(type(exc).__name__)
            self.rows.append({'elapsed_seconds':time.perf_counter()-self.started,'rss_bytes':rss,'cpu_delta_seconds':cpu,'system_cpu_percent':psutil.cpu_percent(None),'available_system_ram_bytes':psutil.virtual_memory().available,'sampling_errors':errors});self.event.wait(.25)
    def __enter__(self):self.started=time.perf_counter();self.thread.start();return self
    def __exit__(self,*a):self.event.set();self.thread.join(5)
    def result(self):
        elapsed=max(.001,time.perf_counter()-self.started);cpu=sum(r['cpu_delta_seconds'] for r in self.rows)
        return {'scope_pids':self.pids,'peak_tree_rss_bytes':max((r['rss_bytes'] for r in self.rows),default=None),'cpu_time_delta_seconds':cpu,'cpu_estimate_available':len(self.rows)>=2,'cpu_percent_one_core':cpu/elapsed*100 if len(self.rows)>=2 else None,'cpu_percent_machine':cpu/elapsed*100/(psutil.cpu_count() or 1) if len(self.rows)>=2 else None,'samples':self.rows,'limitations':'250ms target sampling misses brief peaks/first CPU interval; summed RSS can double-count shared pages. Scope is active worker plus its provider, not the entire machine or production UI.'}
def provider_pid(configuration):
    if configuration=='Q':
        found=[p.pid for p in psutil.process_iter(['name','cmdline']) if p.info['name'].lower()=='ollama.exe' and 'serve' in (p.info['cmdline'] or [])]
        if len(found)!=1:raise RuntimeError('Cannot identify unique existing Ollama server')
        return found[0]
    active=load(BENCH/'live_ui/active.json');state=load(ROOT/active['state_directory']/'state.json');assert state['state']=='ready';return state['runtime_pid']
