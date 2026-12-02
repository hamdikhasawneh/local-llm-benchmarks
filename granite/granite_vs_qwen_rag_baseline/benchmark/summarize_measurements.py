"""Aggregate measured timings, resources, cache and transport checks; no semantic grading."""
from support import ROOT,BENCH,load,save
import statistics,collections,math

def summary(values):
    x=sorted(v for v in values if v is not None)
    return {'n':len(x),'mean':statistics.mean(x) if x else None,'median':statistics.median(x) if x else None,'p95_nearest_rank':x[max(0,math.ceil(len(x)*.95)-1)] if x else None,'min':min(x) if x else None,'max':max(x) if x else None}

def main():
    run=ROOT/load(BENCH/'FULL_RUN.json')['directory'];output={'run_directory':str(run.relative_to(ROOT)),'configurations':{}}
    for config in ('Q','G-A','G-B'):
        rows=[load(f) for f in sorted((run/config).glob('[0-9]*.json'))];cached=[load(f) for f in sorted((run/config).glob('cached-*.json'))];cached=[x for x in cached if 'not_run' not in x];repeats=[load(f) for f in sorted((run/config).glob('warm-repeat-*.json'))];raw=[load(f) for f in sorted((run/config).glob('raw-frozen-*.json'))]
        ms=[r['response']['metrics'] for r in rows];stages={k:summary([m.get(k) for m in ms]) for k in sorted(set().union(*(m.keys() for m in ms))) if k.endswith('_seconds') and all(m.get(k) is None or isinstance(m.get(k),(int,float)) for m in ms)}
        native={}
        for stage in ('selection','generation'):
            native[stage]={}
            for metric in ('prompt_tokens','output_tokens','prompt_eval_duration_seconds','eval_duration_seconds','decode_tokens_per_second'):
                native[stage][metric]=summary([m.get(stage+'_'+metric) for m in ms]) if metric!='decode_tokens_per_second' else summary([c.get('timings',{}).get('predicted_per_second') for r in rows for c in r['response']['inference_calls'] if c['stage']==stage and c.get('status')=='ok'])
        result={'primary_count':len(rows),'status_counts':dict(collections.Counter(r['response']['result']['status'] for r in rows)),'all_retrieval_equal':all(r['frozen_retrieval_equal'] for r in rows),'all_primary_answer_cache_misses':all(not r['response']['metrics']['cache_hit'] for r in rows),'ipc_end_to_end_seconds':summary([r['ipc_total_seconds'] for r in rows]),'facade_wall_seconds':summary([r['response']['wall_seconds'] for r in rows]),'ipc_overhead_seconds':summary([r['ipc_overhead_seconds'] for r in rows]),'stages':stages,'native':native,'resource_peak_rss_bytes':summary([r['resources']['peak_tree_rss_bytes'] for r in rows]),'resource_cpu_machine_percent':summary([r['resources']['cpu_percent_machine'] for r in rows]),'resource_cpu_time_seconds':summary([r['resources']['cpu_time_delta_seconds'] for r in rows]),'background_ui_activity_trials':sum(r['resources']['background_ui_activity_observed'] for r in rows),'sampling_error_trials':sum(any(s['sampling_errors'] for s in r['resources']['samples']) for r in rows),'inference_call_statuses':dict(collections.Counter(c.get('status','unspecified') for r in rows for c in r['response']['inference_calls'])),'cached':{'count':len(cached),'ipc_seconds':summary([r['ipc_total_seconds'] for r in cached]),'all_hits_zero_inference_same_result':all(r['cache_hit'] and r['no_fresh_inference'] and r['same_final_result'] for r in cached),'cpu_estimates_available':sum(r['resources']['cpu_estimate_available'] for r in cached)},'warm_uncached_repeats':{'count':len(repeats),'by_case':{cid:summary([r['ipc_total_seconds'] for r in rows+repeats if r['case_id']==cid]) for cid in ('R01','R05','K10')}},'controlled_raw':{'count':len(raw),'ipc_seconds':summary([r['ipc_total_seconds'] for r in raw])},'initialization':load(run/config/'worker/startup.json'),'provider_warmup':load(run/config/'provider_warmup.json')}
        output['configurations'][config]=result
    save(BENCH/'MEASUREMENTS.json',output);print({k:{'primary':v['primary_count'],'median_seconds':v['ipc_end_to_end_seconds']['median'],'cache_median_seconds':v['cached']['ipc_seconds']['median'],'peak_rss':v['resource_peak_rss_bytes']['max']} for k,v in output['configurations'].items()})
if __name__=='__main__':main()
