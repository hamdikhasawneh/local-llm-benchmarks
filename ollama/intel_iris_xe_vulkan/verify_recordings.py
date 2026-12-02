"""Offline replay through unchanged notebook verification; no new model inference."""
import copy,hashlib,json,sys,time
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parent.parent;OUT=Path(__file__).resolve().parent
n=json.loads((ROOT/'rag_chatbot.ipynb').read_text(encoding='utf-8'));g={'__name__':'isolated_offline_verification'}
for i in range(1,6):exec(compile(''.join(n['cells'][i]['source']),f'unchanged_cell_{i}','exec'),g)
d=json.loads((OUT/'results.json').read_text(encoding='utf-8'));prior=json.loads((ROOT/'selector_experiment/results.json').read_text(encoding='utf-8'));replays=[]
for repeat in [1,2]:
 for variant in ['cpu','gpu']:
  for case in ['accelerator','lta_restrictions','unsupported','accelerator_followup','conditional']:
   frozen=next(r for r in prior['rows'] if r['variant']=='baseline' and r['repeat']==1 and r['case']==case)
   recordings={r['stage']:r for r in d['rows'] if r['repeat']==repeat and r['variant']==variant and r['case']==case}
   evidence={int(k):copy.deepcopy(v) for k,v in frozen['available_evidence'].items()}
   def replay_generate(system,user,metrics,stage,schema=None):
    assert stage in recordings,'Unexpected inference required; replay cannot infer'
    content=recordings[stage]['response']['message']['content']
    return json.loads(content) if schema else content
   g['generate_local']=replay_generate;g['prepare_evidence']=lambda *a:copy.deepcopy(evidence);g['clear_answer_cache']()
   result=g['answer_manual'](frozen['question'],history=frozen['history'])
   row={'repeat':repeat,'variant':variant,'case':case,'result':result,'metrics':copy.deepcopy(g['last_rag_metrics'])}
   replays.append(row)
   (OUT/'verification_replay.json').write_text(json.dumps(replays,ensure_ascii=False,indent=2),encoding='utf-8')
   print(json.dumps({'repeat':repeat,'variant':variant,'case':case,'status':result['status'],'answer':result['answer']},ensure_ascii=False),flush=True)
assert d['protected_before']['rag_chatbot.ipynb']==hashlib.sha256((ROOT/'rag_chatbot.ipynb').read_bytes()).hexdigest()
print('Offline verification complete; notebook unchanged; no Ollama inference performed.',flush=True)
