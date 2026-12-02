"""Record assistant semantic annotations without changing raw outputs or frozen tests."""
import json,hashlib,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def record(entries,filename):
    run=sorted((ROOT/'runs').iterdir())[-1];reviews=[]
    for number,verdict,note,flags in entries:
        name=f'row-{number:03d}.json';row=json.loads((run/name).read_text(encoding='utf-8'))
        reviews.append({'row_file':name,'configuration':row['configuration'],'split':row['split'],'case_id':row['case_id'],'stage':row['stage'],'verdict':verdict,'note':note,'flags':flags,'content_sha256':hashlib.sha256(row['record'].get('content','').strip().encode()).hexdigest()})
    with (ROOT/filename).open('x',encoding='utf-8') as f:json.dump({'method':'Assistant semantic inspection against frozen evidence and requirements; not blinded external human adjudication. No raw-output repair or prompt tuning.','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rows':reviews},f,ensure_ascii=False,indent=2);f.write('\n')
    print('Recorded',len(reviews),'semantic reviews in',filename)
