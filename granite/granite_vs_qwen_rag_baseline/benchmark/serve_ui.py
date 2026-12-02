"""Persistent experiment-owned UI with file-based runtime lifecycle controls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,datetime,json,logging,os,time,traceback
from app import build_ui,PREMIUM_CSS
from rag_pipeline import RAGPipeline
from runtime_server import GraniteRuntime

def write(path,value):
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temporary,path)
def main():
    p=argparse.ArgumentParser();p.add_argument('--state-dir',required=True);a=p.parse_args();state=Path(a.state_dir).resolve()
    if not state.is_relative_to((ROOT/'benchmark').resolve()):raise ValueError('State must stay inside benchmark')
    state.mkdir(parents=True,exist_ok=True);(state/'commands').mkdir(exist_ok=True);(state/'acks').mkdir(exist_ok=True)
    logging.basicConfig(filename=state/'application.log',filemode='a',level=logging.INFO)
    status={'pid':os.getpid(),'state':'starting','ui_url':'http://127.0.0.1:7861','inference_url':'http://127.0.0.1:18082'};write(state/'state.json',status);runtime=None;ui=None
    try:
        runtime=GraniteRuntime();runtime.start();pipeline=RAGPipeline();ui=build_ui(pipeline);ui.queue(max_size=8,default_concurrency_limit=1)
        ui.launch(server_name='127.0.0.1',server_port=7861,share=False,inbrowser=False,enable_monitoring=False,prevent_thread_lock=True,css=PREMIUM_CSS)
        status.update(state='ready',runtime_pid=runtime.process.pid,pipeline_initialization_seconds=pipeline.initialization_seconds);write(state/'state.json',status)
        seen=set()
        while True:
            for command in sorted((state/'commands').glob('*.json')):
                if command.name in seen:continue
                seen.add(command.name);request=json.loads(command.read_text());action=request['action'];ack={'action':action,'ok':True}
                try:
                    if action=='stop_inference':runtime.stop();status.update(state='inference_stopped',runtime_pid=None)
                    elif action=='start_inference':
                        if runtime and runtime.process and runtime.process.poll() is None:raise RuntimeError('Already running')
                        runtime=GraniteRuntime();runtime.start();status.update(state='ready',runtime_pid=runtime.process.pid)
                    elif action=='shutdown':
                        write(state/'acks'/command.name,ack);return
                    else:raise ValueError('Unknown lifecycle command')
                except Exception as exc:ack.update(ok=False,error=str(exc))
                write(state/'state.json',status);write(state/'acks'/command.name,ack)
            time.sleep(.2)
    except BaseException as exc:status.update(state='failed',error=str(exc),traceback=traceback.format_exc());write(state/'state.json',status);raise
    finally:
        if ui:ui.close()
        if runtime:runtime.stop()
        status.update(state='stopped',runtime_pid=None);write(state/'state.json',status)
if __name__=='__main__':main()
