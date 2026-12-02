"""Local-only, nonstreaming llama.cpp adapter. No notebook imports."""
import json,time,urllib.error,urllib.parse,urllib.request
class InferenceError(RuntimeError):
    def __init__(self,message,record=None):
        super().__init__(message);self.record=record or {}
def validate_selector(value,allowed_ids):
    errors=[]
    if not isinstance(value,dict):return ['Expected JSON object']
    if set(value)!={'reason','supported','source_ids'}:errors.append('Incorrect properties')
    if not isinstance(value.get('reason'),str):errors.append('reason must be string')
    if type(value.get('supported')) is not bool:errors.append('supported must be boolean')
    ids=value.get('source_ids')
    if not isinstance(ids,list) or not 1<=len(ids)<=4:errors.append('source_ids length must be 1..4')
    elif any(type(i) is not int or i not in allowed_ids for i in ids):errors.append('Invalid source ID/type')
    return errors
def selector_schema(ids):
    return {'type':'object','properties':{'reason':{'type':'string'},'supported':{'type':'boolean'},
        'source_ids':{'type':'array','minItems':1,'maxItems':4,'items':{'type':'integer','enum':list(ids)}}},
        'required':['reason','supported','source_ids'],'additionalProperties':False}
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):raise urllib.error.URLError('HTTP redirects disabled')
class GraniteClient:
    def __init__(self,base_url='http://127.0.0.1:18080',model='granite-phase1',timeout=90):
        p=urllib.parse.urlparse(base_url)
        if p.scheme!='http' or p.hostname!='127.0.0.1' or p.username or p.password or p.path not in ('','/') or p.query or p.fragment:
            raise ValueError('Only uncredentialed http://127.0.0.1:PORT allowed')
        if timeout<=0:raise ValueError('timeout must be positive')
        self.base_url=base_url.rstrip('/');self.model=model;self.timeout=timeout
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}),_NoRedirect())
    def get(self,path):
        if path not in ('/health','/props','/v1/models'):raise ValueError('Unsupported metadata path')
        with self.http.open(self.base_url+path,timeout=min(5,self.timeout)) as r:return json.load(r)
    def complete(self,system,user,max_tokens=320,schema=None):
        if type(max_tokens) is not int or max_tokens<1:raise ValueError('Invalid output limit')
        payload={'model':self.model,'messages':[{'role':'system','content':system},{'role':'user','content':user}],
                 'temperature':0,'max_tokens':max_tokens,'stream':False,'cache_prompt':False,'seed':0}
        if schema is not None:payload['response_format']={'type':'json_schema','json_schema':{'name':'evidence_selection','strict':True,'schema':schema}}
        record={'request':payload,'status':'pending'};started=time.perf_counter()
        try:
            req=urllib.request.Request(self.base_url+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
            with self.http.open(req,timeout=self.timeout) as r:raw=r.read().decode('utf-8')
            record['raw_http_body']=raw;data=json.loads(raw);record['response']=data
            if data.get('error'):raise ValueError('Server error: '+str(data['error']))
            choice=data['choices'][0];content=choice['message']['content'];finish=choice.get('finish_reason')
            if not isinstance(content,str) or not content.strip():raise ValueError('Empty/nontext response')
            record.update(content=content,finish_reason=finish,usage=data.get('usage',{}),timings=data.get('timings',{}),response_model=data.get('model'))
            if finish!='stop':raise ValueError('Unexpected/incomplete finish reason: '+str(finish))
            if schema is not None:
                parsed=json.loads(content);record['parsed']=parsed
                errors=validate_selector(parsed,schema['properties']['source_ids']['items']['enum']) if 'source_ids' in schema['properties'] else validate_extraction(parsed,schema['properties']['facts']['items']['properties']['source_id']['enum']);record['schema_errors']=errors
                if errors:raise ValueError('; '.join(errors))
            record['status']='ok'
        except (TimeoutError,urllib.error.URLError,ValueError,KeyError,IndexError,TypeError) as exc:
            record.update(status='error',error_type=type(exc).__name__,error=str(exc))
            if isinstance(exc,urllib.error.HTTPError):record['error_body']=exc.read().decode('utf-8',errors='replace')
            raise InferenceError(str(exc),record) from exc
        finally:record['wall_seconds']=time.perf_counter()-started
        return record

def validate_extraction(value,allowed_ids):
    if not isinstance(value,dict) or set(value)!={'support_status','facts'}:return ['Incorrect extraction properties']
    errors=[]
    if value['support_status'] not in ('supported','prohibited','not_established'):errors.append('Invalid support status')
    facts=value['facts']
    if not isinstance(facts,list) or len(facts)>16:return errors+['Invalid facts array']
    for fact in facts:
        if not isinstance(fact,dict) or set(fact)!={'source_id','kind','quote'}:errors.append('Invalid fact properties');continue
        if type(fact['source_id']) is not int or fact['source_id'] not in allowed_ids:errors.append('Invalid fact source ID')
        if fact['kind'] not in ('fact','condition','restriction','threshold','exception','recovery'):errors.append('Invalid fact kind')
        if not isinstance(fact['quote'],str) or not fact['quote']:errors.append('Invalid quote')
    return errors
