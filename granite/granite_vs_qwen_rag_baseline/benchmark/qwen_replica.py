"""Source-equivalent benchmark replica, NOT the production process."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from runtime_environment import configure_environment,ROOT
configure_environment()
import hashlib,json,time,requests
from rag_pipeline import RAGPipeline

class OllamaAdapter:
    def __init__(self):
        self.http=requests.Session();self.http.trust_env=False;self.url='http://127.0.0.1:11434';self.model='qwen2.5:3b';self.calls=[];self.mode='A'
        self.prompts={'A':json.loads((ROOT/'prompts/A_original.json').read_text())};self.prompt_hashes={'A':hashlib.sha256(json.dumps(self.prompts['A'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
        tags=self.http.get(self.url+'/api/tags',timeout=(3,10));tags.raise_for_status();model=next(m for m in tags.json()['models'] if m['name']==self.model);version=self.http.get(self.url+'/api/version',timeout=(3,10));version.raise_for_status()
        self.model_sha256=model['digest'];self.metadata={'model':model,'ollama_version':version.json(),'identity_note':'Ollama model digest; not claimed as a standalone GGUF file hash'}
        self.lock={'runtime':{'commit':'ollama-version-'+version.json()['version']}}
        self.options={'temperature':0,'num_ctx':4096,'num_predict':420,'num_thread':6,'num_batch':128}
    def set_mode(self,mode):
        if mode!='A':raise ValueError('Q replica only uses exact original prompts')
        self.mode=mode
    def warm(self):
        started=time.perf_counter();payload={'model':self.model,'prompt':'','stream':False,'keep_alive':'2h','options':self.options};r=self.http.post(self.url+'/api/generate',json=payload,timeout=(5,120));r.raise_for_status()
        return {'wall_seconds':time.perf_counter()-started,'request':payload,'response':r.json(),'note':'Separate model-residency/startup warm-up; not a measured question'}
    def generate(self,system,user,metrics,stage,schema=None):
        if system!=self.prompts['A'][stage]:raise ValueError('Original prompt mismatch')
        payload={'model':self.model,'stream':False,'keep_alive':'2h','messages':[{'role':'system','content':system},{'role':'user','content':user}],'options':dict(self.options,num_predict=200 if stage=='selection' else 320)}
        if schema is not None:payload['format']=schema
        record={'stage':stage,'prompt_mode':'A','request':payload,'status':'pending'};self.calls.append(record);started=time.perf_counter();metrics['ollama_calls']=metrics.get('ollama_calls',0)+1;metrics['inference_calls']=metrics.get('inference_calls',0)+1
        try:
            r=self.http.post(self.url+'/api/chat',json=payload,timeout=(5,90));record['http_status']=r.status_code;record['raw_http_body']=r.text;r.raise_for_status();data=r.json();record['response']=data
            for name in ('load_duration','prompt_eval_duration','eval_duration'):metrics[stage+'_'+name+'_seconds']=data.get(name,0)/1e9
            metrics[stage+'_prompt_tokens']=data.get('prompt_eval_count',0);metrics[stage+'_output_tokens']=data.get('eval_count',0)
            record['usage']={'prompt_tokens':data.get('prompt_eval_count'),'completion_tokens':data.get('eval_count')}
            record['timings']={'prompt_ms':data.get('prompt_eval_duration',0)/1e6,'predicted_ms':data.get('eval_duration',0)/1e6,'predicted_per_second':data.get('eval_count',0)/(data['eval_duration']/1e9) if data.get('eval_duration') else None,'load_seconds':data.get('load_duration',0)/1e9}
            if data.get('error') or not data.get('done') or data.get('done_reason')=='length':raise ValueError('Incomplete local generation')
            content=data['message']['content'].strip();record['content']=content;record['finish_reason']=data.get('done_reason');value=json.loads(content) if schema is not None else content;record['parsed']=value if schema is not None else None;record['status']='ok';return value
        except Exception as exc:record.update(status='error',error_type=type(exc).__name__,error=str(exc));raise
        finally:record['wall_seconds']=time.perf_counter()-started;metrics[stage+'_seconds']=record['wall_seconds']

class QwenReplica(RAGPipeline):
    def __init__(self):
        # Reuse the already source-audited facade/core; switch only the transport before any question.
        super().__init__();self.adapter=OllamaAdapter();self.ns['TRANSPORT']=self.adapter;self.ns['MODEL_DIGEST']=self.adapter.model_sha256
    def set_mode(self,mode):
        self.adapter.set_mode(mode);self.ns['answer_cache']=self._answer_caches['A'];self.ns['PIPELINE_VERSION']=self._base_version+'|isolated-qwen-replica|'+self.adapter.prompt_hashes['A']+'|'+self.adapter.lock['runtime']['commit']
