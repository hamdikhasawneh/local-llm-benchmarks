"""Validate source-equivalent Q replica; production controls are non-inference only."""
from support import ROOT,BENCH,Worker,load,save,sha,stamp
import html,json,re,time
from ui_tests import flatten
from gradio_client import Client

def main():
    directory=BENCH/'validation'/stamp();directory.mkdir(parents=True)
    original=load(ROOT/'provenance/original97.sha256.json');project=ROOT.parent.parent
    def changed():return [n for n,h in original.items() if sha(project/n)!=h]
    assert not changed();anchors=[]
    client=Client('http://127.0.0.1:7860',verbose=False,download_files=False,analytics_enabled=False,httpx_kwargs={'trust_env':False,'timeout':60})
    for q in ['hello','help','thanks']:
        start=time.perf_counter();response=client.predict(q,[],api_name='/respond_to_message');elapsed=time.perf_counter()-start
        displayed=html.unescape(flatten(response[1][-1]['content']));normalized=re.sub(r'\s*<small class="processing-time">.*?</small>\s*$','',displayed,flags=re.S).strip()
        anchors.append({'question':q,'source':'actual production Qwen UI, non-inference conversational control','response':response,'normalized_final_answer':normalized,'external_ui_api_wall_seconds':elapsed,'cache_policy':'No production cache cleared, inspected, or bypassed; these controls route before retrieval/inference.'})
        if changed():raise RuntimeError('STOP: original files changed after production control '+q)
    save(directory/'production_anchor.json',{'anchors':anchors,'limitation':'Production manual-inference requests were not issued because the process owns protected stdout/stderr files and may append progress/warnings. User-authorized safe fallback: production controls/availability only; manual inference parity with live production is not claimed.'})
    with Worker('Q',directory/'Q-worker') as worker:
        validation=[]
        for anchor in anchors:
            response=worker.call('ask',question=anchor['question']);replica=response['value'];equal=replica['result']['answer']==anchor['normalized_final_answer'];validation.append({'question':anchor['question'],'matches_production_control':equal,'replica':replica,'source_label':'isolated source-equivalent Qwen benchmark replica, not production'});assert equal
        warm=worker.call('warm');save(directory/'warmup.json',warm)
        for q in ['What does Traffic Jam Assist do?','Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?','Can Traffic Jam Assist automatically pay tolls?']:
            worker.call('clear_answers');response=worker.call('ask',question=q);save(directory/('manual-'+str(len(validation))+'.json'),response);validation.append({'question':q,'replica_only':True,'record':response['value']});print('Q replica',q,response['value']['result']['status'],response['value']['result']['pages'],flush=True)
            assert response['value']['result']['status'] not in ('error','timeout','unavailable')
        summary={'status':'passed_with_production_anchor_limit','replica_initialization':worker.ready,'control_matches':3,'manual_smoke_cases':3,'validations':validation,'production_model_output_parity_established':False,'reason':'Protected production stdout/stderr prohibit risking inference progress/error writes. Actual non-inference UI responses matched; active-source architecture was previously verified and reused unchanged. No claim of exact live production manual-answer parity.'};save(directory/'results.json',summary)
    assert not changed();save(BENCH/'Q_REPLICA_VALIDATION.json',{'directory':str(directory.relative_to(ROOT)),'status':'passed_with_production_anchor_limit','production_model_output_parity_established':False,'original97_unchanged':True})
    print('Validation saved',directory,flush=True)
if __name__=='__main__':main()
