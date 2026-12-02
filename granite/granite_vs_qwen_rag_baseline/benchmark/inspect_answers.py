"""Read-only compact evidence for assistant semantic review (does not assign scores)."""
from support import ROOT,BENCH,load
import argparse,json,sys
sys.stdout.reconfigure(encoding='utf-8')
p=argparse.ArgumentParser();p.add_argument('configuration');p.add_argument('--start',type=int,default=1);p.add_argument('--end',type=int,default=54);p.add_argument('--evidence',action='store_true');a=p.parse_args()
run=ROOT/load(BENCH/'FULL_RUN.json')['directory'] if (BENCH/'FULL_RUN.json').exists() else sorted((BENCH/'runs').glob('full-*'))[-1]
cases={c['id']:c for c in load(ROOT/'BENCHMARK_QUESTIONS.json')['cases']}
for f in sorted((run/a.configuration).glob('[0-9]*.json')):
    if not a.start<=int(f.name[:3])<=a.end:continue
    row=load(f);r=row['response'];d=r['diagnostics'];case=cases[row['case_id']]
    print('\n###',row['case_id'],case['question']);print('EXPECTED',json.dumps({k:v for k,v in case.items() if k not in ('question','history','source_quotes','legacy_expectations')},ensure_ascii=False))
    print('SELECT',r['metrics'].get('selection'));print('RAW',d.get('raw_draft'));print('FINAL', {k:v for k,v in r['result'].items() if k!='evidence'});print('VERIFY', [{k:v for k,v in x.items() if k in ('modified','rejected')} for x in d.get('verification',[])])
    if a.evidence:print('EVIDENCE',d.get('retrieved_evidence'))
