"""Functional checks; --self-test does not need a server or inference."""
import argparse,json,re,unittest
from pathlib import Path
from granite_client import GraniteClient,InferenceError,selector_schema,validate_selector
ROOT=Path(__file__).resolve().parent
def check_record(case,record):
    if record.get('status')!='ok':return {'transport':False,'manual_review_required':True,'automated_pass':False}
    content=record['content'];checks={'transport':True,'manual_review_required':case['stage']!='basic'};expected=case.get('expected',{})
    if case['stage']=='basic':checks['exact_system_instruction']=content.strip()==expected['exact']
    elif case['stage']=='selection':
        parsed=record.get('parsed',{});ids=parsed.get('source_ids',[])
        checks['schema']=not validate_selector(parsed,case['allowed_ids'])
        checks['support_decision']=parsed.get('supported') is expected['supported']
        for page in expected.get('required_pages',[]):checks['selected_page_'+str(page)]=any(case['evidence'].get(str(i),{}).get('page')==page for i in ids)
        text=' '.join(case['evidence'].get(str(i),{}).get('text','') for i in ids)
        for pattern in expected.get('selected_patterns',[]):checks['selected_pattern_'+pattern]=bool(re.search(pattern,text,re.I))
    else:
        for pattern in expected.get('patterns',[]):checks['pattern_'+pattern]=bool(re.search(pattern,content,re.I))
        if expected.get('unsupported'):checks['abstention_signal']=bool(re.search(r'not (?:state|mention|confirm|provide|contain)|no (?:information|evidence)|cannot (?:confirm|determine)|not supported|not confirm',content,re.I))
        checks['concise_under_180_words']=len(content.split())<=180
    checks['automated_pass']=all(v for k,v in checks.items() if k!='manual_review_required')
    return checks
def run_case(client,case):
    try:record=client.complete(case['system'],case['user'],case['max_tokens'],selector_schema(case['allowed_ids']) if case['stage']=='selection' else None)
    except InferenceError as exc:record=exc.record
    return {'case_id':case['id'],'stage':case['stage'],'record':record,'checks':check_record(case,record)}
class ContractTests(unittest.TestCase):
    def test_schema_contract(self):
        valid={'reason':'rule','supported':True,'source_ids':[1]};self.assertEqual(validate_selector(valid,[1]),[])
        for bad in [dict(valid,source_ids=[True]),dict(valid,source_ids=[2]),dict(valid,extra=1),dict(valid,supported=1),dict(valid,source_ids=[]),dict(valid,source_ids=[1]*5),dict(valid,reason=None)]:self.assertTrue(validate_selector(bad,[1]))
    def test_loopback_only(self):
        for url in ['https://example.com','http://0.0.0.0:80','http://127.0.0.1:80/foo','http://user:pass@127.0.0.1','http://127.0.0.1?x=1']:
            with self.assertRaises(ValueError):GraniteClient(url)
    def test_fixtures(self):
        d=json.loads((ROOT/'test_cases.json').read_text(encoding='utf-8'));self.assertGreaterEqual(len(d['cases']),10)
        for c in d['cases']:
            if c['stage']=='selection':
                self.assertEqual(set(c['allowed_ids']),{int(i) for i in c['evidence']})
                self.assertLessEqual(set(c['expected'].get('required_pages',[])),{x['page'] for x in c['evidence'].values()})
    def test_response_and_errors(self):
        import io
        class HTTP:
            def __init__(self,data):self.data=data;self.requests=[]
            def open(self,req,timeout):self.requests.append(json.loads(req.data));return io.BytesIO(json.dumps(self.data).encode())
        c=GraniteClient();c.http=HTTP({'choices':[{'message':{'content':'{"reason":"rule","supported":true,"source_ids":[1]}'},'finish_reason':'stop'}]})
        r=c.complete('s','u',200,selector_schema([1]));self.assertTrue(r['parsed']['supported']);self.assertFalse(c.http.requests[0]['stream']);self.assertEqual(c.http.requests[0]['max_tokens'],200)
        for response in [{'choices':[]},{'error':'bad'},{'choices':[{'message':{'content':'incomplete'},'finish_reason':'length'}]},{'choices':[{'message':{'content':'invalid JSON'},'finish_reason':'stop'}]}]:
            c.http=HTTP(response)
            with self.assertRaises(InferenceError) as caught:c.complete('s','u',200,selector_schema([1]))
            self.assertIn('wall_seconds',caught.exception.record)
        class TimeoutHTTP:
            def open(self,*a,**k):raise TimeoutError('simulated')
        c.http=TimeoutHTTP()
        with self.assertRaises(InferenceError) as caught:c.complete('s','u')
        self.assertEqual(caught.exception.record['error_type'],'TimeoutError')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--case');p.add_argument('--url',default='http://127.0.0.1:18080');a=p.parse_args()
    if a.self_test:unittest.main(argv=['test_granite.py'])
    else:
        if not a.case:p.error('Use --self-test, --case CASE_ID, or managed benchmark runner')
        cases=json.loads((ROOT/'test_cases.json').read_text(encoding='utf-8'))['cases'];case=next(c for c in cases if c['id']==a.case)
        print(json.dumps(run_case(GraniteClient(a.url),case),ensure_ascii=False,indent=2))
