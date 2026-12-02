"""Summarize an existing Phase 1 run without invoking any inference."""
import argparse,collections,json,re,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def median(rows,key):
    vals=[key(r) for r in rows if isinstance(key(r),(int,float))]
    return statistics.median(vals) if vals else None

def summarize(run):
    data=json.loads((run/'results.json').read_text(encoding='utf-8'));rows=data['rows'];warm=[r for r in rows if r['phase']=='warm'];groups=collections.defaultdict(list)
    for r in warm:groups[r['case_id']].append(r)
    def one(rs):
        t=[r['record'].get('timings',{}) for r in rs];decode=sum(x.get('predicted_ms',0) for x in t)/1000
        return {'requests':len(rs),'transport_or_schema_errors':sum(r['record']['status']!='ok' for r in rs),'automated_passes':sum(bool(r['checks'].get('automated_pass')) for r in rs),
            'median_wall_seconds':median(rs,lambda r:r['record']['wall_seconds']),
            'median_prompt_seconds':median(rs,lambda r:r['derived']['prompt_seconds']),
            'median_generation_seconds':median(rs,lambda r:r['derived']['generation_seconds']),
            'prompt_tokens':[r['record'].get('usage',{}).get('prompt_tokens') for r in rs],
            'output_tokens':[r['record'].get('usage',{}).get('completion_tokens') for r in rs],
            'weighted_runtime_decode_tokens_per_second':sum(x.get('predicted_per_second',0)*x.get('predicted_ms',0)/1000 for x in t)/decode if decode else None,
            'output_count_divided_by_decode_seconds':sum(r['record'].get('usage',{}).get('completion_tokens',0) for r in rs)/decode if decode else None,
            'peak_tree_rss_bytes':max(r['resources']['peak_tree_rss_bytes'] or 0 for r in rs),
            'median_cpu_percent_machine_basis':median(rs,lambda r:r['resources']['cpu_percent_machine_basis']),
            'median_cpu_percent_one_core_basis':median(rs,lambda r:r['resources']['cpu_percent_one_core_basis'])}
    text=(run/'server.stderr.log').read_text(encoding='utf-8',errors='replace');load_start=loaded=None
    for line in text.splitlines():
        m=re.match(r'(\d+)\.(\d+)\.(\d+)\.(\d+)\s',line)
        if not m:continue
        minute,sec,ms,us=map(int,m.groups());elapsed=minute*60+sec+ms/1000+us/1e6
        if 'loading model ' in line and load_start is None:load_start=elapsed
        if 'model loaded' in line and loaded is None:loaded=elapsed
    result={'run_id':run.name,'status':data['status'],'total_requests':len(rows),'warm_requests':len(warm),
        'startup':data.get('startup'),'logged_load_and_initialization_seconds':loaded-load_start if loaded is not None and load_start is not None else None,
        'load_measurement_note':'Logged loading-model to model-loaded includes initialization; neither pure I/O nor controlled cold disk-cache loading.',
        'warm_by_case':{key:one(rs) for key,rs in groups.items()},'warm_all':one(warm),
        'warm_selection':one([r for r in warm if r['stage']=='selection']),
        'warm_generation':one([r for r in warm if r['stage']=='generation']),
        'nonloopback_connections_seen':[x for r in rows for x in r['resources']['nonloopback_connections_seen']],
        'sampling_errors':[x for r in rows for x in r['resources']['sampling_errors']],
        'runtime_cached_token_counts':[r['record'].get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens') for r in rows],
        'owned_server_stopped':data.get('owned_server_stopped'),'protected_before':data['protected_before'],'protected_after':data['protected_after'],
        'accuracy_note':'Automated passes are not semantic correctness. See semantic_review.json and RAW_OUTPUTS.md.'}
    with (run/'summary.json').open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    blocks=['# Raw Granite outputs','', 'Unmodified model content, separate from automated checks. Full requests, HTTP responses and telemetry are in per-request JSON and results.json. No NLI or other answer repair was applied.','']
    for r in rows:
        blocks += [f"## {r['case_id']} ? {r['phase']}, repetition {r['repetition']}",'','```json' if r['stage']=='selection' else '```text',r['record'].get('content',r['record'].get('error','(no output)')),'```','', 'Automated diagnostics: `'+json.dumps(r['checks'],ensure_ascii=False)+'`','']
    with (run/'RAW_OUTPUTS.md').open('x',encoding='utf-8') as f:f.write('\n'.join(blocks))
    print(json.dumps({k:v for k,v in result.items() if k in ('total_requests','warm_requests','warm_all','warm_selection','warm_generation','logged_load_and_initialization_seconds','protected_after','owned_server_stopped')},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('run_directory');a=p.parse_args();run=Path(a.run_directory).resolve()
    if not run.is_relative_to((ROOT/'runs').resolve()):p.error('Run must be inside granite_experiment/runs')
    summarize(run)
