"""Independent facade over copied, source-audited pipeline algorithms."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,collections,copy,datetime,hashlib,importlib.util,json,threading,time,uuid
from pathlib import Path
from granite_adapter import GraniteAdapter

def json_default(value):
    if hasattr(value,'tolist'):return value.tolist()
    if isinstance(value,Path):return str(value)
    raise TypeError(type(value).__name__)
def save_new(path,value):
    with path.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2,default=json_default);f.write('\n')

class RerankerObserver:
    def __init__(self,model,pipeline):self.model=model;self.pipeline=pipeline
    def __getattr__(self,name):return getattr(self.model,name)
    def predict(self,pairs,*args,**kwargs):
        values=self.model.predict(pairs,*args,**kwargs)
        if self.pipeline._trace is not None:
            ns=self.pipeline.ns;rows=[]
            for pair,score in zip(pairs,values):
                matches=[copy.deepcopy(c) for c in ns['retrieval_units'] if ns['page_sections'].get(c['page'],'')+': '+c['text']==pair[1]] if self.pipeline._stage=='retrieval' else []
                rows.append({'query':pair[0],'text':pair[1],'score':float(score),'matching_units':matches})
            order=ns['np'].argsort(values)[::-1].tolist()
            self.pipeline._trace['rerank_calls'].append({'stage':self.pipeline._stage,'input_order':rows,'descending_order':order})
        return values

class RAGPipeline:
    def __init__(self,config=None,diagnostics=True):
        started=time.perf_counter();self.config=config or json.loads((ROOT/'config.json').read_text());self.adapter=GraniteAdapter(self.config);self._lock=threading.RLock();self._trace=None;self._stage='idle';self.diagnostics=diagnostics
        spec=importlib.util.spec_from_file_location('standalone_granite_core_'+uuid.uuid4().hex,ROOT/'pipeline_core.py');module=importlib.util.module_from_spec(spec)
        module.PDF_PATH=Path(self.config['pdf_path']);module.TRANSPORT=self.adapter;spec.loader.exec_module(module)
        self.module=module;self.ns=module.__dict__;self._base_version=self.ns['PIPELINE_VERSION'];self._answer_caches={'A':self.ns['answer_cache'],'B':collections.OrderedDict()}
        self.ns['reranker_v3']=RerankerObserver(self.ns['reranker_v3'],self)
        self._original_prepare=self.ns['prepare_evidence'];self._original_verify=self.ns['validate_synthesis']
        self.ns['prepare_evidence']=self._prepare;self.ns['validate_synthesis']=self._verify
        self.initialization_seconds=time.perf_counter()-started
    def _prepare(self,query,metrics):
        old=self._stage;self._stage='retrieval'
        try:
            value=self._original_prepare(query,metrics)
            if self._trace is not None:self._trace['retrieved_evidence']=copy.deepcopy(value)
            return value
        finally:self._stage=old
    def _verify(self,answer,used,metrics,query=''):
        old=self._stage;self._stage='verification';record={'raw_answer':answer,'used_evidence':copy.deepcopy(used),'query':query}
        try:
            value=self._original_verify(answer,used,metrics,query);record['verified_text']=value;record['rejected']=value is None;record['modified']=value!=answer;return value
        except Exception as exc:record['error']=str(exc);raise
        finally:
            if self._trace is not None:self._trace['verification'].append(record)
            self._stage=old
    def set_mode(self,mode):
        self.adapter.set_mode(mode);self.ns['answer_cache']=self._answer_caches[mode]
        self.ns['PIPELINE_VERSION']=self._base_version+'|granite-baseline|'+mode+'|'+self.adapter.prompt_hashes[mode]+'|'+self.adapter.lock['runtime']['commit']
    def clear_caches(self):
        with self._lock:
            for cache in self._answer_caches.values():cache.clear()
            self.ns['retrieval_cache'].clear()
    def retrieve(self,question,history=None,clear_cache=False):
        with self._lock:
            if clear_cache:self.ns['retrieval_cache'].clear()
            query=self.ns['resolve_question'](question,history);metrics={};self._trace={'rerank_calls':[]};self._stage='retrieval'
            try:units=self.ns['search_manual'](query,metrics=metrics);return {'resolved_query':query,'evidence':copy.deepcopy(units),'metrics':metrics,'rerank_calls':copy.deepcopy(self._trace['rerank_calls'])}
            finally:self._trace=None;self._stage='idle'
    def ask(self,question,history=None,mode='A',cache_policy='preserve',persist=True,cancelled=None,progress=None):
        with self._lock:
            if cache_policy not in ('preserve','clear_all'):raise ValueError('Unknown cache policy')
            if cache_policy=='clear_all':self.clear_caches()
            self.set_mode(mode);self.adapter.calls=[];self._stage='pipeline';self._trace={'rerank_calls':[],'verification':[]} if self.diagnostics else None
            wall=time.perf_counter();result=self.ns['answer_manual'](question,history=history,progress=progress,cancelled=cancelled);metrics=copy.deepcopy(self.ns['last_rag_metrics']);trace=copy.deepcopy(self._trace)
            record={'question':question,'history':copy.deepcopy(history or []),'prompt_mode':mode,'prompt_hash':self.adapter.prompt_hashes[mode],'cache_policy':cache_policy,'result':copy.deepcopy(result),'metrics':metrics,'diagnostics':trace,'inference_calls':copy.deepcopy(self.adapter.calls),'wall_seconds':time.perf_counter()-wall,'quality_note':'verified is the original verifier status, not independent factual correctness. Raw and final quality must be reviewed separately.'}
            if trace is not None:
                trace['selected_source_ids']=metrics.get('selection',{}).get('source_ids');trace['selection_bypassed']=metrics.get('selection_skipped');trace['raw_draft']=metrics.get('draft_answer');trace['final_answer']=result['answer'];trace['citation_pages']=result['pages'];trace['cache_result_only']=bool(metrics.get('cache_hit'))
                used=trace['verification'][0]['used_evidence'] if trace['verification'] else result.get('evidence',[]);available=trace.get('retrieved_evidence',{})
                trace['effective_source_ids']=[int(i) for i,c in available.items() if c in used]
            self._trace=None;self._stage='idle'
            if persist:
                name='question-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'.json';path=ROOT/'results'/name;save_new(path,record);record['saved_diagnostics']=str(path.relative_to(ROOT))
            return record
    def index_metadata(self):
        ns=self.ns;return {'pdf_sha256':ns['PDF_DIGEST'],'pages':len(ns['manual_pages_v3']),'original_chunks':len(ns['manual_chunks_v3']),'active_paragraph_units':len(ns['retrieval_units']),'active_vector_shape':list(ns['unit_vectors'].shape),'embedding_model':ns['EMBEDDING_MODEL'],'reranker':ns['RERANK_MODEL'],'nli_model':ns['NLI_MODEL'],'index_digest':ns['INDEX_DIGEST'],'paragraph_signature':ns['unit_signature'],'top_k':5,'character_budget':5000,'rrf_k':60,'pre_rerank_candidates':12,'rerank_batch_size':8,'torch_threads':ns['torch'].get_num_threads(),'initialization_seconds':self.initialization_seconds}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--question',required=True);p.add_argument('--mode',choices=['A','B'],default='A');p.add_argument('--manage-runtime',action='store_true');a=p.parse_args();runtime=None
    try:
        if a.manage_runtime:
            from runtime_server import GraniteRuntime
            runtime=GraniteRuntime();runtime.start()
        pipeline=RAGPipeline();pipeline.adapter.metadata();r=pipeline.ask(a.question,mode=a.mode);print(r['result']['answer']);print('Diagnostics:',r.get('saved_diagnostics'))
    finally:
        if runtime:runtime.stop()
