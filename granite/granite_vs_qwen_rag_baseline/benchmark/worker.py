"""JSON-line benchmark worker; reuses audited standalone pipeline unchanged."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from runtime_environment import configure_environment,ROOT
configure_environment()
sys.stdin.reconfigure(encoding='utf-8')
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import argparse,contextlib,copy,json,logging,os,time,traceback
from rag_pipeline import RAGPipeline
from qwen_replica import QwenReplica

def output(value):print(json.dumps(value,ensure_ascii=False),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--configuration',choices=['Q','G-A','G-B'],required=True);p.add_argument('--log-dir',required=True);a=p.parse_args();directory=Path(a.log_dir).resolve();directory.mkdir(parents=True,exist_ok=True)
    if not directory.is_relative_to(ROOT):raise ValueError('Logs must stay in independent project')
    logging.basicConfig(filename=directory/'application.log',level=logging.WARNING);start=time.perf_counter()
    with (directory/'initialization.log').open('x',encoding='utf-8') as init,contextlib.redirect_stdout(init):pipeline=QwenReplica() if a.configuration=='Q' else RAGPipeline()
    mode='B' if a.configuration=='G-B' else 'A'
    metadata={'configuration':a.configuration,'worker_pid':os.getpid(),'initialization_seconds':time.perf_counter()-start,'index':pipeline.index_metadata(),'provider':'ollama' if a.configuration=='Q' else 'llama.cpp','source_equivalent_replica':a.configuration=='Q','adapter_metadata':pipeline.adapter.metadata if a.configuration=='Q' else pipeline.adapter.metadata()}
    output({'ready':True,'metadata':metadata})
    for line in sys.stdin:
        req=json.loads(line);started=time.perf_counter();op=req['operation']
        try:
            if op=='shutdown':output({'ok':True});return
            if op=='warm':value=pipeline.adapter.warm() if a.configuration=='Q' else {'note':'Standalone model already resident; startup recorded separately'}
            elif op=='clear_answers':
                with pipeline._lock:
                    for cache in pipeline._answer_caches.values():cache.clear()
                value={'cleared_benchmark_answer_caches':True,'retrieval_cache_preserved':True}
            elif op=='retrieve':value=pipeline.retrieve(req['question'],req.get('history'),clear_cache=False)
            elif op=='ask':value=pipeline.ask(req['question'],req.get('history'),mode=mode,persist=False,cache_policy='preserve')
            elif op=='raw_frozen':
                pipeline.set_mode(mode);pipeline.adapter.calls=[];query=pipeline.ns['resolve_question'](req['question'],req.get('history'));evidence={int(i):c for i,c in req['evidence'].items()};metrics={}
                excerpts='\n\n'.join(f"[{i}] {pipeline.ns['page_sections'].get(c['page'],'')} (PDF page {c['page']}): {c['text']}" for i,c in evidence.items())
                schema={'type':'object','properties':{'reason':{'type':'string'},'supported':{'type':'boolean'},'source_ids':{'type':'array','minItems':1,'maxItems':4,'items':{'type':'integer','enum':list(evidence)}}},'required':['reason','supported','source_ids'],'additionalProperties':False}
                selected=pipeline.adapter.generate(pipeline.adapter.prompts['A']['selection'],'QUESTION: '+query+'\nMANUAL PASSAGES:\n'+excerpts,metrics,'selection',schema)
                facts='\n\n'.join(pipeline.ns['page_sections'].get(c['page'],'')+': '+c['text'] for c in evidence.values())
                answer=pipeline.adapter.generate(pipeline.adapter.prompts['A']['generation'],'QUESTION: '+query+'\nMANUAL FACTS:\n'+facts,metrics,'generation')
                value={'resolved_query':query,'evidence':evidence,'selection':selected,'raw_answer':answer,'metrics':metrics,'inference_calls':copy.deepcopy(pipeline.adapter.calls),'note':'Selection and generation independent on identical frozen evidence; no NLI or final-answer repair'}
            else:raise ValueError(op)
            output({'ok':True,'value':value,'worker_operation_seconds':time.perf_counter()-started})
        except BaseException as exc:output({'ok':False,'error_type':type(exc).__name__,'error':str(exc),'traceback':traceback.format_exc(),'worker_operation_seconds':time.perf_counter()-started})
if __name__=='__main__':main()
