"""Summarize completed frozen Phase1B data and separately recorded semantic reviews."""
import collections,datetime,hashlib,json,psutil,socket,statistics,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def load(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,v):
    with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def med(values):
    values=[v for v in values if isinstance(v,(int,float))];return statistics.median(values) if values else None
def f(v):return 'unavailable' if v is None else f'{v:.2f}'
def content_hash(r):return hashlib.sha256(r['record'].get('content','').strip().encode()).hexdigest()
def main():
    run=sorted(p for p in (ROOT/'runs').iterdir() if (p/'results.json').exists())[-1];data=load(run/'results.json')
    if data['status']!='completed':raise RuntimeError('Incomplete execution; report separately')
    annotations={}
    for p in sorted(ROOT.glob('review-*.json')):
        for review in load(p)['rows']:annotations[review['row_file']]=review
    new=[r for r in data['rows'] if not r.get('historical_phase1')]
    if len(new)!=137:raise RuntimeError('Unexpected number of new requests')
    for index,row in enumerate(new,1):
        key=f'row-{index:03d}.json'
        if key not in annotations:raise RuntimeError('Unreviewed output: '+key)
        review=annotations[key]
        if content_hash(row)!=review['content_sha256']:raise RuntimeError('Review/raw content mismatch: '+key)
        row['semantic_review']=review
    old=load(ROOT.parent/'runs/20261115T130256Z-f3b07d5e/semantic_review.json');old_by={c['case_id']:c for c in old['cases']}
    flags={
      'accelerator_selection':{'decision_correct':True,'evidence_complete':True},
      'accelerator_generation':{'critical_condition_error':True,'hallucination':True},
      'lta_restrictions_selection':{'decision_correct':True,'essential_omission':True,'evidence_complete':False},
      'lta_restrictions_generation':{'essential_omission':True,'critical_condition_error':True,'hallucination':True},
      'unsupported_selection':{'decision_correct':False,'unsupported_claim':True,'hallucination':True,'abstention_correct':False},
      'accelerator_followup_selection':{'decision_correct':True,'evidence_complete':True,'hallucination':True},
      'accelerator_followup_generation':{'invented_recovery':True,'hallucination':True},
      'conditional_selection':{'decision_correct':True,'evidence_complete':True},
      'unsupported_generation':{'unsupported_claim':True,'hallucination':True,'abstention_correct':False}}
    for row in data['rows']:
        if row.get('historical_phase1'):
            reference=old_by[row['case_id']]
            if row['record'].get('content','').strip()!=reference['raw_output'].strip():raise RuntimeError('Historical review does not match reused output')
            row['semantic_review']={'verdict':reference['semantic_verdict'],'note':reference['findings'],'flags':flags.get(row['case_id'],{}),'source':'Phase1 semantic review, preserved unchanged'}
    groups=collections.defaultdict(list)
    for r in data['rows']:groups[(r['split'],r['configuration'])].append(r)
    summary={}
    for (split,config),rows in groups.items():
        core=[r for r in rows if r['stage'] in ('selection','generation')];cases=collections.defaultdict(list)
        for r in core:cases[(r['case_id'],r['stage'])].append(r)
        unique=[rs[0] for rs in cases.values()]
        performance_cases=collections.defaultdict(float)
        if split=='holdout':
            for r in rows:performance_cases[r['case_id']]+=r['record']['wall_seconds']
        else:
            byfixture=collections.defaultdict(list)
            for r in rows:
                if r['stage']!='basic':byfixture[r['case_id']].append(r)
            for caseid,rs in byfixture.items():
                if config=='A':performance_cases[caseid]=med([r['record']['wall_seconds'] for r in rs])
                else:performance_cases[caseid]=sum(r['record']['wall_seconds'] for r in rs)
        timings=[r['record'].get('timings',{}) for r in rows];decode=sum(t.get('predicted_ms',0) for t in timings)/1000
        q={'requests':len(rows),'core_unique_tasks':len(unique),'new_execution':not all(r.get('historical_phase1') for r in rows),'stage_counts':dict(collections.Counter(r['stage'] for r in rows)),
           'semantic_tasks':[],'transport_schema_errors':sum(r['record']['status']!='ok' for r in rows),
           'selector_schema_valid':sum(r['record']['status']=='ok' and not r['record'].get('schema_errors') for r in rows if r['stage']=='selection'),
           'selector_count':sum(r['stage']=='selection' for r in rows),
           'median_task_or_question_wall_seconds':med(list(performance_cases.values())),
           'median_extraction_seconds':med([r['record']['wall_seconds'] for r in rows if r['stage']=='extraction']),
           'prompt_tokens_total':sum(r['record'].get('usage',{}).get('prompt_tokens',0) for r in rows),
           'output_tokens_total':sum(r['record'].get('usage',{}).get('completion_tokens',0) for r in rows),
           'weighted_runtime_decode_tokens_per_second':sum(t.get('predicted_per_second',0)*t.get('predicted_ms',0)/1000 for t in timings)/decode if decode else None,
           'peak_tree_rss_bytes':max(r['resources']['peak_tree_rss_bytes'] or 0 for r in rows),
           'median_machine_cpu_percent':med([r['resources'].get('cpu_percent_machine',r['resources'].get('cpu_percent_machine_basis')) for r in rows]),
           'per_case_wall_seconds':dict(performance_cases)}
        for stage in ('selection','generation'):
            rs=[r for r in unique if r['stage']==stage]
            q[stage+'_strict_passes']=sum(r['semantic_review']['verdict']=='pass' for r in rs);q[stage+'_tasks']=len(rs)
        q['selection_decisions_correct']=sum(r['semantic_review']['flags'].get('decision_correct') is True for r in unique if r['stage']=='selection')
        q['issues']={flag:sum(bool(r['semantic_review']['flags'].get(flag)) for r in unique) for flag in ('critical_condition_error','unsupported_claim','invented_recovery','essential_omission','false_refusal','hallucination')}
        for r in unique:q['semantic_tasks'].append({'case_id':r['case_id'],'stage':r['stage'],'verdict':r['semantic_review']['verdict'],'flags':r['semantic_review']['flags'],'note':r['semantic_review']['note']})
        q['all_provisional_quality_gates_met']=q['selection_strict_passes']==q['selection_tasks'] and q['generation_strict_passes']==q['generation_tasks'] and q['selector_schema_valid']==q['selector_count']
        summary[split+'_'+config]=q
    from run_phase1b import integrity,verify_freeze,health
    verify_freeze();final=integrity()
    if not final['unchanged']:raise RuntimeError('STOP integrity differences: '+repr(final))
    before=load(ROOT/'preflight.json');identities=[]
    for oldproc in before['processes']:
        try:p=psutil.Process(oldproc['pid']);same=p.create_time()==oldproc['create_time'] and p.name()==oldproc['name']
        except psutil.NoSuchProcess:same=False
        identities.append({'pid':oldproc['pid'],'name':oldproc['name'],'same_process':same})
    with socket.socket() as sock:sock.settimeout(2);closed=sock.connect_ex(('127.0.0.1',18081))!=0
    checks={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'integrity':final,'services':health(),'original_ollama_processes':identities,'granite_port_closed':closed,'owned_server_stopped':data.get('owned_server_stopped')}
    save(ROOT/'final_integrity.json',checks)
    provenance={'method':'Assistant semantic review against frozen source passages and expected requirements, separate from automated schema/provenance checks. Not blinded external human adjudication.','historical_regression_A':'34 unchanged prior outputs, 3 warm repeats per case; unique-task quality counts avoid treating repeats as independent cases.','new_passes':1,'no_holdout_tuning':True,'no_NLI_or_answer_repair':True,'limitations':'Small evidence-overlapping holdout set tests new questions, not unseen documents. One deterministic pass and historical regression A do not establish statistical significance or general accuracy.'}
    save(ROOT/'semantic_evaluations.json',{'provenance':provenance,'evaluations':[{'configuration':r['configuration'],'split':r['split'],'case_id':r['case_id'],'stage':r['stage'],'historical':r.get('historical_phase1',False),'review':r['semantic_review']} for r in data['rows']]})
    save(ROOT/'summary.json',{'groups':summary,'provenance':provenance,'new_requests':len(new),'historical_records':len(data['rows'])-len(new),'integrity':checks})
    save(ROOT/'results.json',dict(data,summary_file='summary.json',semantic_evaluations='semantic_evaluations.json',final_integrity='final_integrity.json'))
    raw=['# Full raw Phase 1B outputs','', 'Unmodified model output. Historical A regression rows are explicitly labeled; all other rows are new. Review notes are stored separately in semantic_evaluations.json. Original full HTTP payloads/responses and resource samples are in results.json and the immutable run directory.','']
    for i,r in enumerate(data['rows'],1):
        raw += [f"## {i}. {r['split']} {r['configuration']} {r['case_id']} / {r['stage']}",'', 'Historical Phase1 output reused.' if r.get('historical_phase1') else 'New Phase1B inference.', '', '```json' if r['stage'] in ('selection','extraction') else '```text',r['record'].get('content',r['record'].get('error','(no output)')),'```','']
    with (ROOT/'RAW_OUTPUTS.md').open('x',encoding='utf-8') as out:out.write('\n'.join(raw))
    compare=['# Frozen A/B/C comparison','', '**Do not interpret these counts as general model accuracy.** Partial or ambiguous outputs do not count as strict passes. Selector correctness includes rationale grounding and evidence completeness, not only the boolean.','',
      '| Split | Config | Strict selectors | Correct support decisions | Strict generation | Median full task/question s | Extraction median s | Input/output tokens | Peak RSS GiB |',
      '|---|---|---:|---:|---:|---:|---:|---|---:|']
    for split in ('regression','holdout'):
        for config in ('A','B','C'):
            q=summary[split+'_'+config];compare.append(f"| {split} | {config} | {q['selection_strict_passes']}/{q['selection_tasks']} | {q['selection_decisions_correct']}/{q['selection_tasks']} | {q['generation_strict_passes']}/{q['generation_tasks']} | {f(q['median_task_or_question_wall_seconds'])} | {f(q['median_extraction_seconds'])} | {q['prompt_tokens_total']}/{q['output_tokens_total']} | {q['peak_tree_rss_bytes']/1024**3:.2f} |")
    compare += ['', 'Regression wall metric: median across the ten original selector/generator fixtures, using median historical repeats for A and all applicable calls including extraction for C. Basic controls are excluded from that wall metric. Regression token totals include all recorded historical A repeats, so they are not a direct per-pass cost comparison.','', 'Holdout wall metric: median per-question sum of selection+generation (A/B), or extraction+selection+generation (C). Same 15 cases and one pass per configuration, with balanced rotating order. This is the primary paired workload cost comparison. It excludes retrieval, NLI and UI.','', '| Split/config | Critical condition errors | Unsupported claims | Invented recovery | Essential omissions | False refusals | All quality gates met |','|---|---:|---:|---:|---:|---:|---|']
    for key,q in summary.items():
        a=q['issues'];compare.append(f"| {key} | {a['critical_condition_error']} | {a['unsupported_claim']} | {a['invented_recovery']} | {a['essential_omission']} | {a['false_refusal']} | {q['all_provisional_quality_gates_met']} |")
    compare += ['', 'Issue counts are per unique selector/generation task and may overlap. Extraction failures are reviewed separately; a quoted span matching the source does not validate its relevance, support-status classification, or downstream answer.','', '## Per-task semantic findings','']
    for key,q in summary.items():
        compare += ['### '+key,'','| Task | Stage | Verdict | Findings |','|---|---|---|---|']
        for r in q['semantic_tasks']:compare.append(f"| {r['case_id']} | {r['stage']} | {r['verdict']} | {r['note'].replace('|','/')} |")
        compare.append('')
    with (ROOT/'COMPARISON.md').open('x',encoding='utf-8') as out:out.write('\n'.join(compare))
    print(json.dumps({k:{x:v for x,v in q.items() if x in ('selection_strict_passes','selection_tasks','selection_decisions_correct','generation_strict_passes','generation_tasks','median_task_or_question_wall_seconds','median_extraction_seconds','peak_tree_rss_bytes','issues','all_provisional_quality_gates_met')} for k,q in summary.items()},indent=2))
if __name__=='__main__':main()
