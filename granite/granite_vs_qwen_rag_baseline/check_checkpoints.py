"""Architecture, fixture parity and small Granite smoke checks; no full benchmark."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,ast,copy,datetime,hashlib,json,sys,time,uuid
from pathlib import Path
from rag_pipeline import RAGPipeline,save_new

def load(p):return json.loads(p.read_text(encoding='utf-8'))
def function_map(text):return {n.name:n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
def ast_hash(node):return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
def source_checks():
    snap=load(ROOT/'provenance/source_snapshot.json');text=(ROOT/'pipeline_core.py').read_text(encoding='utf-8');actual=function_map(text);results=[]
    for cell,source in snap['cells'].items():
        for name,node in function_map(source).items():
            ref=node;kind='exact_ast'
            if name=='generate_local':
                results.append({'function':name,'cell':int(cell),'line':node.lineno,'parity':'declared_transport_replacement','signature_equal':ast.dump(node.args)==ast.dump(actual[name].args)});continue
            if name=='answer_manual':
                code=ast.get_source_segment(source,node).replace('The local model is unavailable. Start Ollama and try again.','The local model is unavailable. Start the isolated Granite server and try again.')
                ref=ast.parse(code).body[0];kind='identical_except_declared_backend_error_text'
            results.append({'function':name,'cell':int(cell),'line':node.lineno,'parity':kind,'equal':ast_hash(ref)==ast_hash(actual[name]),'original_ast_sha256':ast_hash(node),'copied_ast_sha256':ast_hash(actual[name])})
    assert all(r.get('equal',r.get('signature_equal',False)) for r in results)
    exact_cells={cell:snap['cells'][cell] in text for cell in ['2','3','4']};assert all(exact_cells.values())
    return {'functions':results,'cells_2_3_4_exact_source_substrings':exact_cells,'source_notebook_sha256':snap['sha256'],'full_benchmark_started':False}
def main():
    p=argparse.ArgumentParser();p.add_argument('--granite-smoke',action='store_true');a=p.parse_args();directory=ROOT/'results'/('checkpoints-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:6]);directory.mkdir()
    data={'purpose':'Checkpoint1/2 architecture and standalone pipeline verification, not a comparative benchmark','source_parity':source_checks(),'retrieval':[],'verifier_replay':[],'smoke':[],'status':'starting'};runtime=None
    try:
        print('Source parity passed. Loading independent local models...',flush=True);pipeline=RAGPipeline();save_new(directory/'index_metadata.json',pipeline.index_metadata());data['index']=pipeline.index_metadata()
        for case in load(ROOT/'fixtures/historical_retrieval.json')['cases']:
            got=pipeline.retrieve(case['question'],case['history'],clear_cache=True);expected=list(case['expected_evidence'].values())
            match=got['evidence']==expected;querymatch=got['resolved_query']==case['resolved_query'];limits=len(got['evidence'])<=5 and sum(len(c['text']) for c in got['evidence'])<=5000
            row={'case':case['case'],'query_equal':querymatch,'ordered_page_text_equal':match,'limits_respected':limits,'actual':got,'expected_evidence':expected};data['retrieval'].append(row)
            print('Retrieval',case['case'],match,querymatch,flush=True)
        assert all(r['query_equal'] and r['ordered_page_text_equal'] and r['limits_respected'] for r in data['retrieval']),'Historical retrieval mismatch; stop before inference'
        prepare=pipeline.ns['prepare_evidence'];generate=pipeline.ns['generate_local']
        try:
            for case in load(ROOT/'fixtures/historical_verifier.json')['cases']:
                available={int(i):v for i,v in case['expected_evidence'].items()};calls=[]
                def replay(system,user,metrics,stage,schema=None):
                    calls.append(stage)
                    if stage not in case['recordings']:raise AssertionError('Unexpected stage in recorded replay')
                    raw=case['recordings'][stage];return json.loads(raw) if schema is not None else raw
                pipeline.ns['generate_local']=replay;pipeline.ns['prepare_evidence']=lambda *args,**kwargs:copy.deepcopy(available)
                got=pipeline.ask(case['question'],case['history'],cache_policy='clear_all',persist=False);equal=got['result']==case['expected_result'];data['verifier_replay'].append({'case':case['case'],'exact_result_equal':equal,'logical_stages':calls,'actual':got,'expected':case['expected_result']})
                print('Verifier replay',case['case'],equal,flush=True)
        finally:pipeline.ns['generate_local']=generate;pipeline.ns['prepare_evidence']=prepare
        assert all(r['exact_result_equal'] for r in data['verifier_replay']),'Verifier replay mismatch; stop before inference'
        from app import build_ui
        ui=build_ui(pipeline);data['ui_constructed_without_launch']=True
        print('Independent UI constructs successfully (not launched).',flush=True)
        if a.granite_smoke:
            from runtime_server import GraniteRuntime
            runtime=GraniteRuntime();data['runtime_startup']=runtime.start();pipeline.clear_caches()
            tasks=[('greeting','hello',None,'A'),('overview','What does Traffic Jam Assist do?',None,'A'),('brake','Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?',None,'A'),('followup','What if I accelerate?',[{'role':'user','content':'Explain Traffic Jam Assist.'}],'A'),('grounding_followup','What if I accelerate?',[{'role':'user','content':'Explain Traffic Jam Assist.'}],'B'),('unsupported','Can Traffic Jam Assist automatically pay tolls?',None,'A')]
            for label,q,history,mode in tasks:
                got=pipeline.ask(q,history,mode=mode,cache_policy='clear_all');data['smoke'].append({'case':label,'record':got})
                print('Smoke',label,mode,got['result']['status'],got['result']['pages'],len(got['inference_calls']),flush=True)
                assert got['result']['status'] not in ('error','unavailable','timeout'),'Implementation/runtime failure in smoke; preserve diagnostics'
                if label=='grounding_followup':
                    repeat=pipeline.ask(q,history,mode=mode);data['cache_check']={'same_result':repeat['result']==got['result'],'cache_hit':repeat['metrics']['cache_hit'],'no_inference':not repeat['inference_calls']}
                    assert all(data['cache_check'].values())
            # A->B cannot reuse another mode's result; each actual stage records the effective prompt hash.
            assert all(call['prompt_mode']==x['record']['prompt_mode'] for x in data['smoke'] for call in x['record']['inference_calls'])
        data['status']='passed';data['checkpoint1']='complete';data['checkpoint2']='complete' if a.granite_smoke else 'parity_only';data['checkpoint3']='UI built, launch/session testing deferred';data['checkpoint4']='deferred';data['checkpoint5']='not run; awaiting architecture review'
    except BaseException as exc:data.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
    finally:
        if runtime:data['owned_server_stopped']=runtime.stop()
        save_new(directory/'results.json',data);print('Saved checkpoint results:',directory/'results.json',flush=True)
if __name__=='__main__':main()
