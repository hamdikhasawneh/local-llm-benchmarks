"""Actual Gradio HTTP API interaction tests, not direct callback calls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,datetime,hashlib,html,json,re,time,uuid,urllib.request
from gradio_client import Client

def save(path,data):
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
def flatten(value):
    if isinstance(value,str):return value
    if isinstance(value,list):return ''.join(flatten(x) for x in value)
    if isinstance(value,dict):return flatten(value.get('text',value.get('content','')))
    return ''
def command(state,action):
    name=uuid.uuid4().hex+'.json';save(state/'commands'/name,{'action':action});deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        p=state/'acks'/name
        if p.exists():
            r=json.loads(p.read_text());assert r['ok'],r;return r
        time.sleep(.2)
    raise TimeoutError(action)
def main():
    p=argparse.ArgumentParser();p.add_argument('--state-dir',required=True);a=p.parse_args();state=Path(a.state_dir).resolve();out=state/'ui_tests';out.mkdir()
    deadline=time.monotonic()+240
    while time.monotonic()<deadline:
        if (state/'state.json').exists():
            s=json.loads((state/'state.json').read_text())
            if s['state']=='ready':break
            if s['state']=='failed':raise RuntimeError(s)
        time.sleep(.5)
    else:raise TimeoutError('UI startup')
    client=Client('http://127.0.0.1:7861',verbose=False,download_files=False,analytics_enabled=False,httpx_kwargs={'trust_env':False,'timeout':180})
    results=[];history=[]
    def ask(label,q,mode='A'):
        nonlocal history
        before=set((ROOT/'results').glob('question-*.json'));start=time.perf_counter();response=client.predict(q,history,mode,api_name='/respond');elapsed=time.perf_counter()-start;history=response[1]
        new=set((ROOT/'results').glob('question-*.json'))-before
        if len(new)!=1:raise AssertionError('Could not uniquely correlate backend diagnostics')
        file=new.pop();backend=json.loads(file.read_text(encoding='utf-8'));shown=html.unescape(flatten(history[-1]['content']));equal=shown==backend['result']['answer']
        row={'case':label,'question':q,'mode':mode,'ui_api_response':response,'ui_api_wall_seconds':elapsed,'backend_file':str(file.relative_to(ROOT)),'backend':backend,'displayed_answer_equals_backend_final':equal,'history_messages':len(history)};results.append(row);save(out/f'{len(results):02d}-{label}.json',row)
        assert equal and backend['prompt_mode']==mode
        print('UI',label,mode,backend['result']['status'],backend['result']['pages'],'history',len(history),flush=True)
        return row
    try:
        first=ask('normal','What does Traffic Jam Assist do?');assert first['backend']['result']['pages'] and len(history)==2
        follow=ask('followup','What if I accelerate?');assert len(history)==4 and 'Traffic Jam Assist' in follow['backend']['metrics']['resolved_query']
        unsupported=ask('unsupported','Can Traffic Jam Assist automatically pay tolls?');assert unsupported['backend']['result']['status'] not in ('error','unavailable','timeout')
        reset=client.predict(api_name='/reset');history=reset[1];assert history==[];save(out/'reset.json',{'response':reset,'empty_history':True})
        switched=ask('mode_B','Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?','B');assert len(history)==2
        reset=client.predict(api_name='/reset');history=reset[1]
        command(state,'stop_inference')
        unavailable=ask('server_unavailable','When can Lane Change Assist cancel if the turn signal lever is moved in the opposite direction?','A');assert unavailable['backend']['result']['status']=='unavailable'
        command(state,'start_inference');reset=client.predict(api_name='/reset');history=reset[1]
        recovered=ask('server_recovery','When can Lane Change Assist cancel if the turn signal lever is moved in the opposite direction?','A');assert recovered['backend']['result']['status'] not in ('error','timeout','unavailable')
        with urllib.request.urlopen('http://127.0.0.1:7860/',timeout=5) as response:original_status=response.status
        summary={'status':'passed','actual_ui_api_calls':True,'tests':results,'reset_test_passed':True,'mode_switch_passed':True,'unavailability_and_recovery_passed':True,'all_displayed_answers_equal_backend_final':True,'original_ui_http_status':original_status,'granite_ui_url':'http://127.0.0.1:7861','browser_dom_visual_test':False,'note':'Uses the same Gradio HTTP prediction/reset endpoints as the UI; no browser automation package was installed.'}
        save(out/'results.json',summary)
        report=['# Granite UI test report','', 'Checkpoint3: passed actual Gradio HTTP UI-event requests. Browser DOM/visual testing was not performed.','', '| Test | Mode | Backend status | Display matches final backend | History messages |','|---|---|---|---|---:|']
        for r in results:report.append(f"| {r['case']} | {r['mode']} | {r['backend']['result']['status']} | {r['displayed_answer_equals_backend_final']} | {r['history_messages']} |")
        report+=['','Normal questions, follow-ups, citations, history, reset, A/B selection, unavailable-server error and recovery were exercised. The Granite UI stays available at http://127.0.0.1:7861; Qwen remains independently available at http://127.0.0.1:7860.','', 'Launch: use benchmark/serve_ui.py with a unique --state-dir under benchmark/live_ui/. It owns only its new Granite runtime. Full backend records and exact UI responses are in '+str(out.relative_to(ROOT))+'.','']
        with (ROOT/'UI_TEST_REPORT.md').open('x',encoding='utf-8') as f:f.write('\n'.join(report))
    finally:
        s=json.loads((state/'state.json').read_text())
        if s['state']=='inference_stopped':command(state,'start_inference')
if __name__=='__main__':main()
