"""Isolated CPU/Vulkan prompt replay; never changes or calls inference on the demo server."""
import ast,copy,hashlib,json,os,re,socket,statistics,subprocess,sys,threading,time
from pathlib import Path
import psutil,requests,pymupdf
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parent.parent;OUT=Path(__file__).resolve().parent
MODEL='qwen2.5:3b';EXE=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/ollama.exe'
MODELS=Path(os.environ['USERPROFILE'])/'.ollama/models'
NO_WINDOW=subprocess.CREATE_NO_WINDOW
http=requests.Session();http.trust_env=False
protected={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.iterdir() if p.is_file()}
servers={};handles=[];sampler=None
results={'model':MODEL,'options':{'temperature':0,'num_ctx':4096,'num_thread':6,'num_batch':128},'protected_before':protected,'rows':[],'phase':'preflight'}
def save(): (OUT/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
def status(msg):print(msg,flush=True);save()
def get(url,path):
 r=http.get(url+path,timeout=5);r.raise_for_status();return r.json()
def health():
 return {'ollama_version':get('http://127.0.0.1:11434','/api/version'),'ollama_ps':get('http://127.0.0.1:11434','/api/ps'),'demo_http':http.get('http://127.0.0.1:7860/',timeout=5).status_code}
def start(variant,port):
 with socket.socket() as sock:
  sock.bind(('127.0.0.1',port))
 env=os.environ.copy()
 env.update(OLLAMA_HOST=f'127.0.0.1:{port}',OLLAMA_MODELS=str(MODELS),OLLAMA_NO_CLOUD='1',OLLAMA_NOPRUNE='1',OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_DEBUG='1',OLLAMA_KEEP_ALIVE='10m',OLLAMA_LOAD_TIMEOUT='90s',OLLAMA_VULKAN='1' if variant=='gpu' else '0',OLLAMA_IGPU_ENABLE='1' if variant=='gpu' else '0')
 if variant=='gpu':env['GGML_VK_VISIBLE_DEVICES']='0'
 else:env['GGML_VK_VISIBLE_DEVICES']='-1'
 log=open(OUT/f'{variant}_server.log','wb');handles.append(log)
 p=subprocess.Popen([str(EXE),'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
 servers[variant]={'pid':p.pid,'process':p,'url':f'http://127.0.0.1:{port}'}
 results[variant+'_server']={'pid':p.pid,'port':port,'local_environment':{k:env[k] for k in ['OLLAMA_HOST','OLLAMA_VULKAN','OLLAMA_IGPU_ENABLE','GGML_VK_VISIBLE_DEVICES','OLLAMA_NUM_PARALLEL','OLLAMA_NOPRUNE','OLLAMA_MODELS']}}
 for _ in range(100):
  if p.poll() is not None:raise RuntimeError(variant+' server exited')
  try:
   v=get(servers[variant]['url'],'/api/version');status(variant+' ready '+str(v));return
  except requests.RequestException:time.sleep(.5)
 raise RuntimeError(variant+' server startup timeout')
def request(variant,payload,timeout=90):
 start_t=time.perf_counter();start_utc=time.time()
 r=http.post(servers[variant]['url']+'/api/chat',json=payload,timeout=(5,timeout));r.raise_for_status();d=r.json()
 if not d.get('done') or d.get('error') or d.get('done_reason')=='length':raise RuntimeError(variant+' incomplete response '+str(d.get('error') or d.get('done_reason')))
 return {'wall_seconds':time.perf_counter()-start_t,'started_unix':start_utc,'ended_unix':time.time(),'response':d,'loaded':get(servers[variant]['url'],'/api/ps')}
def payload_for(item,variant):
 p=copy.deepcopy(item['payload']);p['options']['num_gpu']=999 if variant=='gpu' else 0
 return p
def cleanup():
 if sampler is not None:
  (OUT/'sampling.stop').touch()
  try:sampler.wait(timeout=8)
  except subprocess.TimeoutExpired:sampler.terminate();sampler.wait(timeout=5)
 ended=[]
 for variant,info in reversed(list(servers.items())):
  try:
   root=psutil.Process(info['pid']);children=root.children(recursive=True);targets=[root]+children
   for proc in targets:
    try:proc.terminate()
    except psutil.NoSuchProcess:pass
   _,alive=psutil.wait_procs(targets,timeout=5)
   for proc in alive:
    try:proc.kill()
    except psutil.NoSuchProcess:pass
   psutil.wait_procs(alive,timeout=3)
   ended.append({'variant':variant,'pids':[x.pid for x in targets],'all_stopped':all(not p.is_running() for p in targets)})
  except psutil.NoSuchProcess:ended.append({'variant':variant,'all_stopped':True})
 for h in handles:h.close()
 results['cleanup']=ended
 results['protected_after']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in protected}
 results['application_files_unchanged']=results['protected_after']==protected
 try:results['main_after']=health()
 except Exception as e:results['main_after_error']=str(e)
 save()
try:
 results['main_before']=health()
 prior=json.loads((ROOT/'selector_experiment/results.json').read_text(encoding='utf-8'))
 assert prior['metadata']['options']['num_thread']==6
 results['model_digest']=prior['metadata']['digest']
 nb=json.loads((ROOT/'rag_chatbot.ipynb').read_text(encoding='utf-8'))
 calls=[x for x in ast.walk(ast.parse(''.join(nb['cells'][5]['source']))) if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='generate_local']
 systems={ast.literal_eval(x.args[3]):ast.literal_eval(x.args[0]) for x in calls}
 sections={};section='';pdf=[]
 with pymupdf.open(r'<desktop>\Land Cruiser Manual.pdf') as doc:
  for number,page in enumerate(doc,1):
   pdf.append({'page':number,'text':page.get_text()})
   spans=[span for block in page.get_text('dict')['blocks'] if 'lines' in block for line in block['lines'] for span in line['spans'] if 40<=span['bbox'][1]<75 and span['bbox'][0]<page.rect.width/2-10 and 10.4<=span['size']<=11.0]
   title=' '.join(s['text'].strip() for s in spans).strip()
   if len(title)>5:section=title
   sections[number]=section
 (OUT/'pdf_reference.json').write_text(json.dumps(pdf,ensure_ascii=False,indent=2),encoding='utf-8')
 jobs=[]
 for case in ['accelerator','lta_restrictions','unsupported','accelerator_followup','conditional']:
  row=next(r for r in prior['rows'] if r['case']==case and r['variant']=='baseline' and r['repeat']==1)
  query=row['metrics']['resolved_query'];evidence={int(k):v for k,v in row['available_evidence'].items()}
  excerpts='\n\n'.join(f"[{i}] {sections[c['page']]} (PDF page {c['page']}): {c['text']}" for i,c in evidence.items())
  schema={'type':'object','properties':{'reason':{'type':'string'},'supported':{'type':'boolean'},'source_ids':{'type':'array','minItems':1,'maxItems':4,'items':{'type':'integer','enum':list(evidence)}}},'required':['reason','supported','source_ids'],'additionalProperties':False}
  p={'model':MODEL,'stream':False,'keep_alive':'10m','messages':[{'role':'system','content':systems['selection']},{'role':'user','content':'QUESTION: '+query+'\nMANUAL PASSAGES:\n'+excerpts}],'options':dict(results['options'],num_predict=200),'format':schema}
  jobs.append({'case':case,'stage':'selection','payload':p,'evidence':evidence})
  if row['expected_supported']:
   used=row['result']['evidence'];facts='\n\n'.join(sections[c['page']]+': '+c['text'] for c in used)
   p={'model':MODEL,'stream':False,'keep_alive':'10m','messages':[{'role':'system','content':systems['generation']},{'role':'user','content':'QUESTION: '+query+'\nMANUAL FACTS:\n'+facts}],'options':dict(results['options'],num_predict=320)}
   jobs.append({'case':case,'stage':'generation','payload':p,'evidence':used})
 (OUT/'prompts.json').write_text(json.dumps(jobs,ensure_ascii=False,indent=2),encoding='utf-8')
 results['method']='Fixed original selection and answer-generation prompts replayed with identical evidence. Two reversed-order passes if pilot is stable. num_gpu=0 CPU versus 999 GPU; all other inference options identical. Six threads throughout. No compact selector; no inference calls to main service.'
 results['stop_rule']='Stop on missing GPU offload, error/timeout, or both warm accelerator stages slower than CPU by at least 50%. Cold model load and shader warmup excluded from paired timing.'
 start('gpu',11435)
 # Windows GPU counters provide independent process-specific activity and memory.
 stop_path=str(OUT/'sampling.stop').replace("'","''");samples=str(OUT/'gpu_counters.jsonl').replace("'","''")
 sample_script=r'''$ErrorActionPreference='SilentlyContinue'; while (!(Test-Path -LiteralPath '__STOP__')) { $procs=Get-CimInstance Win32_Process; $tracked=@(__PID__); for($i=0;$i -lt 4;$i++) { $tracked+=@($procs | Where-Object { $_.ParentProcessId -in $tracked } | ForEach-Object { $_.ProcessId }); $tracked=@($tracked | Select-Object -Unique) }; $memory=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory | Where-Object { [int](($_.Name -split '_')[1]) -in $tracked } | Select-Object Name,DedicatedUsage,SharedUsage,TotalCommitted); $engines=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object { [int](($_.Name -split '_')[1]) -in $tracked } | Select-Object Name,UtilizationPercentage); @{unix_ms=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds();pids=$tracked;memory=$memory;engines=$engines} | ConvertTo-Json -Depth 5 -Compress | Add-Content -LiteralPath '__SAMPLES__' -Encoding UTF8; Start-Sleep -Seconds 1 }'''.replace('__STOP__',stop_path).replace('__SAMPLES__',samples).replace('__PID__',str(servers['gpu']['pid']))
 sampler=subprocess.Popen(['powershell','-NoProfile','-Command',sample_script],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=NO_WINDOW)
 status('GPU probe: loading existing Qwen model; no downloads.')
 warm={'model':MODEL,'messages':[{'role':'user','content':'Reply with the word ready.'}],'stream':False,'keep_alive':'10m','options':dict(results['options'],num_predict=12,num_gpu=999)}
 results['gpu_probe']=request('gpu',warm,timeout=150)
 loaded=results['gpu_probe']['loaded']['models'];assert any(m['digest']==results['model_digest'] for m in loaded),'Model digest mismatch'
 offloaded=any(m.get('size_vram',0)>0 for m in loaded)
 log=(OUT/'gpu_server.log').read_text(encoding='utf-8',errors='replace')
 results['gpu_offload_log_lines']=[line for line in log.splitlines() if re.search('offload|Vulkan|buffer size|inference compute',line,re.I)]
 if not offloaded:raise RuntimeError('STOP: Vulkan enabled but no model offloading reported')
 status('GPU offload confirmed by /api/ps: '+str([(m['name'],m.get('size_vram')) for m in loaded]))
 start('cpu',11436)
 warm['options']['num_gpu']=0;results['cpu_probe']=request('cpu',warm,timeout=90)
 assert all(m.get('size_vram',0)==0 for m in results['cpu_probe']['loaded']['models'])
 results['phase']='benchmark'
 # Warm identical accelerator stages once on each backend to exclude first shader compilation.
 for variant in ['cpu','gpu']:
  for item in jobs[:2]:
   status('Warmup '+variant+' '+item['stage'])
   request(variant,payload_for(item,variant),timeout=90)
 for repeat in range(2):
  for index,item in enumerate(jobs):
   for variant in (['cpu','gpu'] if repeat==0 else ['gpu','cpu']):
    status(f'Run {repeat+1} {variant} {item["case"]} {item["stage"]}')
    r=request(variant,payload_for(item,variant));r.update(repeat=repeat+1,variant=variant,case=item['case'],stage=item['stage'])
    r['prompt_sha256']=hashlib.sha256(json.dumps(item['payload'],sort_keys=True).encode()).hexdigest()
    results['rows'].append(r)
    a=r['response'];status(json.dumps({'variant':variant,'case':item['case'],'stage':item['stage'],'wall':round(r['wall_seconds'],3),'prompt_s':a.get('prompt_eval_duration',0)/1e9,'decode_s':a.get('eval_duration',0)/1e9,'tokens':a.get('eval_count'),'size_vram':r['loaded']['models'][0].get('size_vram')},ensure_ascii=False))
   if repeat==0 and index==1:
    pairs=[]
    for stage in ['selection','generation']:
     c=next(r for r in results['rows'] if r['variant']=='cpu' and r['stage']==stage)
     v=next(r for r in results['rows'] if r['variant']=='gpu' and r['stage']==stage)
     pairs.append(v['wall_seconds']/c['wall_seconds'])
    results['pilot_gpu_cpu_ratios']=pairs
    if all(x>=1.5 for x in pairs):raise RuntimeError('STOP: GPU at least 50% slower on both warm accelerator stages')
 results['phase']='completed'
except Exception as e:
 results['phase']='stopped';results['stop_reason']=str(e);status('EXPERIMENT STOPPED: '+str(e))
finally:
 cleanup();status('Temporary processes cleaned up; application files unchanged: '+str(results.get('application_files_unchanged')))
