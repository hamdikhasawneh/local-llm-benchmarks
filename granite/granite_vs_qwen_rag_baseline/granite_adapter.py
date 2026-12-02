"""Dedicated loopback llama.cpp transport; preserves original two-stage contract."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import hashlib,json,time,urllib.parse
import requests

def sha_text(value):return hashlib.sha256(value.encode('utf-8')).hexdigest()
class GraniteAdapter:
    def __init__(self,config=None):
        self.config=config or json.loads((ROOT/'config.json').read_text());self.lock=json.loads((ROOT/'artifact_lock.json').read_text());self.model_sha256=self.lock['model']['sha256']
        parsed=urllib.parse.urlparse(self.config['inference_url'])
        if parsed.scheme!='http' or parsed.hostname!='127.0.0.1' or parsed.username or parsed.password or parsed.path not in ('','') or parsed.query or parsed.fragment:raise ValueError('Only plain 127.0.0.1 HTTP is allowed')
        self.url=self.config['inference_url'].rstrip('/');self.http=requests.Session();self.http.trust_env=False
        self.prompts={'A':json.loads((ROOT/'prompts/A_original.json').read_text()),'B':json.loads((ROOT/'prompts/B_grounding.json').read_text())};self.mode='A';self.calls=[]
        self.prompt_hashes={mode:sha_text(json.dumps(p,sort_keys=True,ensure_ascii=False)) for mode,p in self.prompts.items()}
    def set_mode(self,mode):
        if mode not in self.prompts:raise ValueError('Prompt mode must be A or B')
        self.mode=mode
    def metadata(self):
        r=self.http.get(self.url+'/props',timeout=(3,5),allow_redirects=False);r.raise_for_status();p=r.json()
        if p.get('model_alias')!=self.config['inference_alias']:raise ValueError('Unexpected server model alias')
        if p.get('total_slots')!=1 or p.get('default_generation_settings',{}).get('n_ctx')!=4096:raise ValueError('Unexpected server context/slots')
        return p
    def generate(self,system,user,metrics,stage,schema=None):
        if stage not in ('selection','generation'):raise ValueError('Unsupported inference stage')
        if system!=self.prompts['A'][stage]:raise ValueError('Copied original system prompt drifted')
        effective=self.prompts[self.mode][stage]
        payload={'model':self.config['inference_alias'],'messages':[{'role':'system','content':effective},{'role':'user','content':user}],'temperature':0,'seed':0,'stream':False,'cache_prompt':False,'max_tokens':200 if stage=='selection' else 320}
        if schema is not None:payload['response_format']={'type':'json_schema','json_schema':{'name':'evidence_selection','strict':True,'schema':schema}}
        record={'stage':stage,'prompt_mode':self.mode,'original_system_sha256':sha_text(system),'effective_system_sha256':sha_text(effective),'request':payload,'status':'pending'};self.calls.append(record);started=time.perf_counter()
        metrics['llama_calls']=metrics.get('llama_calls',0)+1;metrics['inference_calls']=metrics.get('inference_calls',0)+1
        try:
            response=self.http.post(self.url+'/v1/chat/completions',json=payload,timeout=(self.config['transport_timeout_connect_seconds'],self.config['transport_timeout_read_seconds']),allow_redirects=False)
            record['http_status']=response.status_code;record['raw_http_body']=response.text;response.raise_for_status();data=response.json();record['response']=data
            if data.get('error'):raise ValueError('Local server returned error')
            choice=data['choices'][0];content=choice['message']['content'];record['content']=content;record['finish_reason']=choice.get('finish_reason')
            if choice.get('finish_reason')!='stop' or not isinstance(content,str) or not content.strip():raise ValueError('Incomplete local generation')
            usage=data.get('usage',{});timings=data.get('timings',{});record['usage']=usage;record['timings']=timings
            metrics[stage+'_prompt_tokens']=usage.get('prompt_tokens');metrics[stage+'_output_tokens']=usage.get('completion_tokens')
            metrics[stage+'_load_duration_seconds']=None
            metrics[stage+'_prompt_eval_duration_seconds']=timings['prompt_ms']/1000 if 'prompt_ms' in timings else None
            metrics[stage+'_eval_duration_seconds']=timings['predicted_ms']/1000 if 'predicted_ms' in timings else None
            metrics[stage+'_decode_tokens_per_second']=timings.get('predicted_per_second')
            value=json.loads(content.strip()) if schema is not None else content.strip();record['parsed']=value if schema is not None else None;record['status']='ok';return value
        except Exception as exc:record.update(status='error',error_type=type(exc).__name__,error=str(exc));raise
        finally:
            record['wall_seconds']=round(time.perf_counter()-started,6);metrics[stage+'_seconds']=record['wall_seconds']
