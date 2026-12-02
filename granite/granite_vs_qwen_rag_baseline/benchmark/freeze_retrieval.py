"""Freeze source-equivalent retrieval contexts without language-model inference."""
from support import ROOT,BENCH,Worker,load,save,sha,stamp
import datetime

def main():
    questions=load(ROOT/'BENCHMARK_QUESTIONS.json');directory=BENCH/'retrieval_freeze'/stamp();directory.mkdir(parents=True);contexts={}
    with Worker('Q',directory/'worker') as worker:
        for c in questions['cases']:
            r=worker.call('retrieve',question=c['question'],history=c.get('history'));contexts[c['id']]=r['value'];assert len(r['value']['evidence'])<=5;assert sum(len(x['text']) for x in r['value']['evidence'])<=5000
            print('FREEZE',c['id'],[x['page'] for x in r['value']['evidence']],flush=True)
        metadata=worker.ready
    save(ROOT/'FROZEN_RETRIEVAL.json',{'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'source-equivalent pipeline retrieval; no language-model inference','worker_metadata':metadata,'cases':contexts})
    names=['BENCHMARK_QUESTIONS.json','FROZEN_RETRIEVAL.json','benchmark/rubric.json','prompts/A_original.json','prompts/B_grounding.json','pipeline_core.py','rag_pipeline.py','granite_adapter.py']
    save(ROOT/'BENCHMARK_FREEZE.json',{'frozen_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':{n:sha(ROOT/n) for n in names},'known_cases':24,'additional_questions':30,'total_questions':54,'policy':'No question, expected-answer, source-context or prompt tuning after this freeze. Pilot may correct measurement code only; execution-source hashes recorded per run.'})
    print('Benchmark questions, rubric, prompt versions and common retrieved contexts frozen.',flush=True)
if __name__=='__main__':main()
