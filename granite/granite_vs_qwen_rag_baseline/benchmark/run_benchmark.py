"""Sequential Q / G-A / G-B comparison. Frozen data; no prompt tuning."""
from support import ROOT,BENCH,Worker,Monitor,provider_pid,save,load,sha,stamp
import argparse,collections,datetime,json,psutil,time,urllib.request

def verify_freeze():
    freeze=load(ROOT/'BENCHMARK_FREEZE.json')
    for name,h in freeze['files'].items():
        if sha(ROOT/name)!=h:raise RuntimeError('Frozen benchmark input changed: '+name)
    return freeze

def timed(worker,configuration,operation,**kwargs):
    pids=[worker.process.pid,provider_pid(configuration)]
    background=[]
    for p in psutil.process_iter(['pid','cmdline']):
        args=p.info['cmdline'] or []
        if any('launch_chatbot.py' in x or 'serve_ui.py' in x for x in args):
            try:t=p.cpu_times();background.append((p.pid,p.create_time(),t.user+t.system))
            except psutil.NoSuchProcess:pass
    with Monitor(pids) as monitor:response=worker.call(operation,**kwargs)
    measured=monitor.result();bg=[]
    for pid,created,before in background:
        try:
            p=psutil.Process(pid)
            if p.create_time()==created:
                t=p.cpu_times();bg.append({'pid':pid,'cpu_delta_seconds':max(0,t.user+t.system-before)})
        except psutil.NoSuchProcess:pass
    measured['background_ui_cpu']=bg;measured['background_ui_activity_observed']=any(x['cpu_delta_seconds']>.5 for x in bg)
    return response,measured

def run_configuration(configuration,directory,cases,frozen,stage):
    rows=[];subdir=directory/configuration;subdir.mkdir();save(subdir/'configuration.json',{'configuration':configuration,'sequential':True,'source':'isolated source-equivalent Q replica' if configuration=='Q' else 'standalone Granite replica','production_process':False})
    print('START CONFIGURATION',configuration,flush=True)
    with Worker(configuration,subdir/'worker') as worker:
        warm=worker.call('warm');save(subdir/'provider_warmup.json',warm)
        # Same known warm-up compiles retrieval/reranking/NLI before measured questions.
        init_response=worker.call('ask',question='Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?');save(subdir/'pipeline_warmup.json',init_response);worker.call('clear_answers')
        if configuration=='Q':
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=5) as r:resident=json.load(r)
            save(subdir/'resident_models.json',resident)
            q=next(m for m in resident['models'] if m['name']=='qwen2.5:3b')
            if q.get('size_vram',0)!=0:raise RuntimeError('Qwen is not CPU-only; no global changes will be made')
        planned=cases if stage=='full' else [c for c in cases if c['id'] in ('R01','R03','R05')]
        for case in planned:
            worker.call('clear_answers')
            response,resources=timed(worker,configuration,'ask',question=case['question'],history=case.get('history'));record=response['value'];reference=frozen[case['id']]
            actual=record['diagnostics'].get('retrieved_evidence',{});actual_list=list(actual.values());same=actual_list==reference['evidence']
            if record['metrics']['cache_hit']:raise RuntimeError('Primary trial unexpectedly served answer cache')
            row={'configuration':configuration,'case_id':case['id'],'trial_type':'uncached_answer_warm_runtime','answer_cache_cleared_before':True,'retrieval_cache_policy':'benchmark-owned, retained between questions; hit flag recorded','response':record,'ipc_total_seconds':response['ipc_total_seconds'],'worker_operation_seconds':response['worker_operation_seconds'],'ipc_overhead_seconds':max(0,response['ipc_total_seconds']-record['wall_seconds']),'resources':resources,'frozen_retrieval_equal':same,'reference_rerank_metadata':reference['rerank_calls'],'reference_rerank_note':'Reference capture is not a new rerank on current cache-hit trials.'}
            filename=f'{len(rows)+1:03d}-{case["id"]}.json';save(subdir/filename,row);rows.append(row)
            print(stage,configuration,case['id'],record['result']['status'],record['result']['pages'],round(response['ipc_total_seconds'],3),'retrieval_equal',same,flush=True)
            if not same:raise RuntimeError('Retrieval mismatch; preserve data and stop before claiming a fair comparison')
            if record['result']['status']=='verified':
                cached,cresources=timed(worker,configuration,'ask',question=case['question'],history=case.get('history'))
                cr=cached['value'];hit=cr['metrics']['cache_hit'];no_inference=not cr['inference_calls']
                cachedrow={'configuration':configuration,'case_id':case['id'],'trial_type':'warm_answer_cache','reused_primary':filename,'response':cr,'ipc_total_seconds':cached['ipc_total_seconds'],'worker_operation_seconds':cached['worker_operation_seconds'],'resources':cresources,'cache_hit':hit,'no_fresh_inference':no_inference,'same_final_result':cr['result']==record['result']}
                save(subdir/f'cached-{case["id"]}.json',cachedrow)
                if not hit or not no_inference or not cachedrow['same_final_result']:raise RuntimeError('Warm cache measurement defect')
            else:save(subdir/f'cached-{case["id"]}.json',{'configuration':configuration,'case_id':case['id'],'trial_type':'warm_answer_cache','not_run':'Original policy caches only verified successful answers; no cached latency is invented for this outcome.'})
        repeats=[c for c in cases if c['id'] in ('R01','R05','K10')] if stage=='full' else []
        for case in repeats:
            for repeat in (2,3):
                worker.call('clear_answers');response,resources=timed(worker,configuration,'ask',question=case['question'],history=case.get('history'))
                save(subdir/f'warm-repeat-{case["id"]}-{repeat}.json',{'configuration':configuration,'case_id':case['id'],'repeat':repeat,'trial_type':'uncached_answer_warm_repeat','response':response['value'],'ipc_total_seconds':response['ipc_total_seconds'],'resources':resources,'note':'Secondary timing repeat; not counted as an independent accuracy example.'})
        raw_ids=('R01',) if stage=='pilot' else ('R01','R03','R05','R06','N19','N28')
        for cid in raw_ids:
            case=next(c for c in cases if c['id']==cid);evidence={str(i+1):x for i,x in enumerate(frozen[cid]['evidence'])}
            response,resources=timed(worker,configuration,'raw_frozen',question=case['question'],history=case.get('history'),evidence=evidence)
            save(subdir/f'raw-frozen-{cid}.json',{'configuration':configuration,'case_id':cid,'trial_type':'controlled_raw_identical_evidence','response':response['value'],'ipc_total_seconds':response['ipc_total_seconds'],'resources':resources,'note':'Two independent model calls: selection and generation use identical fixed contexts across providers, without NLI/repair.'})
    save(subdir/'completed.json',{'configuration':configuration,'status':'completed','primary_questions':len(rows),'worker_stopped':worker.process.poll() is not None});return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=['pilot','full'],required=True);a=p.parse_args();freeze=verify_freeze()
    if a.stage=='full' and not (ROOT/'BENCHMARK_PILOT_VALIDATION.json').is_file():p.error('Pilot validation required before full evaluation')
    cases=load(ROOT/'BENCHMARK_QUESTIONS.json')['cases'];frozen=load(ROOT/'FROZEN_RETRIEVAL.json')['cases'];directory=BENCH/'runs'/(a.stage+'-'+stamp());directory.mkdir(parents=True)
    metadata={'stage':a.stage,'started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'freeze':freeze,'order':['Q','G-A','G-B'],'execution_source_hashes':{p.name:sha(p) for p in BENCH.glob('*.py')},'ui_files_before':sorted(p.name for p in (ROOT/'results').glob('question-*.json')),'primary_rows':[],'status':'running'};save(directory/'start.json',metadata)
    try:
        for configuration in ('Q','G-A','G-B'):metadata['primary_rows'].extend(run_configuration(configuration,directory,cases,frozen,a.stage))
        metadata['status']='completed';verify_freeze()
    except BaseException as exc:metadata.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
    finally:
        metadata['ended_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();metadata['ui_files_after']=sorted(p.name for p in (ROOT/'results').glob('question-*.json'));metadata['additional_live_granite_ui_requests']=sorted(set(metadata['ui_files_after'])-set(metadata['ui_files_before']));save(directory/'results.json',metadata);print('SAVED RUN',directory,flush=True)
    if a.stage=='pilot':
        assert len(metadata['primary_rows'])==9 and all(r['frozen_retrieval_equal'] and not r['response']['metrics']['cache_hit'] for r in metadata['primary_rows'])
        save(ROOT/'BENCHMARK_PILOT_VALIDATION.json',{'status':'passed','run_directory':str(directory.relative_to(ROOT)),'primary_rows':9,'retrieval_equal':True,'uncached_rows_are_uncached':True,'cache_tests_passed':True,'raw_frozen_requests_recorded':True,'questions_prompts_unchanged':True,'note':'Implementation measurement checks, not semantic pass/fail tuning.'})
    else:save(BENCH/'FULL_RUN.json',{'directory':str(directory.relative_to(ROOT)),'status':'completed','primary_rows':len(metadata['primary_rows'])})
if __name__=='__main__':main()
