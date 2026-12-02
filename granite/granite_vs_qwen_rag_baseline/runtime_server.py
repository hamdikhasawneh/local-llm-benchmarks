"""Owns only the standalone Granite process started by this object."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,datetime,hashlib,json,os,socket,subprocess,time,uuid
from pathlib import Path
from granite_adapter import GraniteAdapter

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
class GraniteRuntime:
    def __init__(self):self.config=json.loads((ROOT/'config.json').read_text());self.lock=json.loads((ROOT/'artifact_lock.json').read_text());self.process=None;self.handles=[];self.session=None
    def start(self):
        if self.process is not None:raise RuntimeError('This runtime already owns a process')
        model=Path(self.config['model_path']);archive=ROOT.parent/'artifacts'/self.lock['runtime']['filename']
        for path,info in [(model,self.lock['model']),(archive,self.lock['runtime'])]:
            if path.stat().st_size!=info['size'] or sha(path)!=info['sha256']:raise RuntimeError('STOP artifact checksum mismatch: '+path.name)
        runtime=Path(self.config['runtime_directory']);manifest=json.loads((runtime.parent/'runtime_files.sha256.json').read_text())
        for name,h in manifest.items():
            p=(runtime/name).resolve()
            if not p.is_relative_to(runtime.resolve()) or sha(p)!=h:raise RuntimeError('STOP runtime file mismatch')
        exes=list(runtime.rglob('llama-server.exe'))
        if len(exes)!=1:raise RuntimeError('Expected one verified llama-server.exe')
        with socket.socket() as probe:probe.bind(('127.0.0.1',18082))
        self.session=ROOT/'results'/('runtime-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:6]);self.session.mkdir()
        self.handles=[(self.session/'inference.stdout.log').open('wb'),(self.session/'inference.stderr.log').open('wb')]
        cmd=[str(exes[0]),'-m',os.path.relpath(model,self.session),'--alias',self.config['inference_alias'],'--host','127.0.0.1','--port','18082','-t','6','-tb','6','-c','4096','-b','128','-ub','128','-ngl','0','--parallel','1','--offline','--jinja','--no-webui']
        started=time.perf_counter();self.process=subprocess.Popen(cmd,cwd=str(self.session),env=os.environ.copy(),stdout=self.handles[0],stderr=self.handles[1],creationflags=subprocess.CREATE_NO_WINDOW)
        client=GraniteAdapter(self.config)
        try:
            while True:
                if self.process.poll() is not None:raise RuntimeError('Granite server exited; inspect isolated inference logs')
                if time.perf_counter()-started>180:raise TimeoutError('Granite startup exceeded 180 seconds')
                try:
                    props=client.metadata();break
                except Exception:time.sleep(.25)
            self.metadata={'pid':self.process.pid,'process_to_ready_seconds':time.perf_counter()-started,'props':props,'model_sha256':self.lock['model']['sha256'],'runtime_archive_sha256':self.lock['runtime']['sha256'],'command':[str(exes[0].relative_to(ROOT.parent))]+cmd[1:],'startup_note':'Fresh process, not guaranteed cold filesystem cache'}
            with (self.session/'startup.json').open('x',encoding='utf-8') as f:json.dump(self.metadata,f,ensure_ascii=False,indent=2)
            return self.metadata
        except BaseException:self.stop();raise
    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=10)
        for handle in self.handles:
            if not handle.closed:handle.close()
        return self.process is None or self.process.poll() is not None
    def __enter__(self):self.start();return self
    def __exit__(self,*a):self.stop()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--serve',action='store_true');a=p.parse_args()
    if not a.serve:p.error('Use --serve to start the isolated inference server')
    with GraniteRuntime() as runtime:
        print('Granite inference ready on http://127.0.0.1:18082',flush=True)
        try:
            while runtime.process.poll() is None:time.sleep(1)
        except KeyboardInterrupt:pass
