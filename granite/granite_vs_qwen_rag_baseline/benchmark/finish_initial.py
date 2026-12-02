"""Publish the user-shortened, matched comparison from preserved records and explicit reviews."""
from support import ROOT,BENCH,load,save,sha
from summarize_measurements import summary
import collections,datetime,hashlib
CONFIGS=('Q','G-A','G-B')

def main():
    pointer=load(BENCH/'INITIAL_RUN.json');ids=pointer['case_ids'];questions={c['id']:c for c in load(ROOT/'BENCHMARK_QUESTIONS.json')['cases']};annotations={}
    for f in sorted((BENCH/'reviews').glob('*.json')):
        if 'annotations' not in load(f):continue
        config=f.name.rsplit('-',1)[0]
        for cid,a in load(f)['annotations'].items():
            assert (config,cid) not in annotations
            annotations[(config,cid)]=a
    output={'scope':'User-shortened initial comparison; 12 matched questions per configuration','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'case_ids':ids,'run_manifest':str((ROOT/pointer['directory']/'completed.json').relative_to(ROOT)),'question_freeze_sha256':sha(ROOT/'BENCHMARK_FREEZE.json'),'selection_after_some_results_seen':True,'review_type':'Assistant source-based semantic review, not blinded human evaluation','statistical_significance_claimed':False,'production_qwen_manual_answer_parity_established':False,'configurations':{},'per_question':[]}
    for config in CONFIGS:
        rows=[];reviewed=[];caches=[]
        for cid in ids:
            path=ROOT/pointer['references'][config][cid];row=load(path);r=row['response'];a=annotations[(config,cid)];draft=r['diagnostics'].get('raw_draft');has=draft is not None;assert has==(a['raw']!='no_draft');rawpass=a['raw']=='pass';finalpass=a['final']=='pass';prepass=rawpass if has else not questions[cid]['supported'] and r['result']['status']=='insufficient_evidence';events=[]
            if has:
                if not rawpass and finalpass:events.append('nonpassing_raw_corrected_or_completed')
                if not rawpass and r['result']['status']=='insufficient_evidence':events.append('nonpassing_raw_rejected')
                if rawpass and not finalpass and r['result']['status']=='insufficient_evidence':events.append('correct_raw_incorrectly_rejected')
                if rawpass and not finalpass:events.append('correct_raw_degraded')
                if not rawpass and finalpass and ('unsupported_claim' in a['raw_flags'] or 'critical_condition' in a['raw_flags'] or 'numerical' in a['raw_flags']):events.append('incorrect_or_unsupported_raw_corrected')
                if set(a['final_flags']).intersection({'unsupported_claim','critical_condition','numerical','wrong_system'})-set(a['raw_flags']):events.append('new_factual_error_introduced')
            if not finalpass and r['result']['status']=='verified':events.append('nonpassing_final_labeled_verified')
            if set(a['final_flags']).intersection({'unsupported_claim','critical_condition','numerical','wrong_system'}) and r['result']['status']=='verified':events.append('incorrect_claim_passed_verification')
            item={'configuration':config,'case_id':cid,'question':questions[cid]['question'],'history':questions[cid].get('history',[]),'question_set':questions[cid]['set'],'evidence_references':questions[cid]['reference_pages'],'required_facts':questions[cid]['required_facts'],'forbidden_claims':questions[cid]['forbidden_claims'],'record':str(path.relative_to(ROOT)),'record_sha256':sha(path),'retrieved_evidence':r['diagnostics'].get('retrieved_evidence'),'rerank_metadata':r['diagnostics'].get('rerank_calls'),'selector':r['metrics'].get('selection'),'selected_source_ids':r['diagnostics'].get('selected_source_ids'),'effective_source_ids':r['diagnostics'].get('effective_source_ids'),'raw_draft':draft,'verification':r['diagnostics'].get('verification'),'final_result':r['result'],'metrics':r['metrics'],'latency_ipc_seconds':row['ipc_total_seconds'],'facade_wall_seconds':r['wall_seconds'],'resource_record':str(path.relative_to(ROOT))+'#/resources','frozen_retrieval_equal':row['frozen_retrieval_equal'],'semantic_review':a,'raw_generation_pass':rawpass if has else None,'pre_verifier_question_pass':prepass,'final_pass':finalpass,'verification_events':events,'no_draft_note':'No generated draft: selector abstention is scored as a question-level outcome, not a raw generation.' if not has else None}
            reviewed.append(item);rows.append(row);output['per_question'].append(item)
            cp=path.parent/('cached-'+cid+'.json')
            if cp.exists():
                cr=load(cp)
                if 'not_run' not in cr:caches.append(cr)
        ms=[x['response']['metrics'] for x in rows];generated=[x for x in reviewed if x['raw_draft'] is not None];citation=[x for x in reviewed if x['semantic_review']['citation']!='not_applicable'];events=collections.Counter(e for x in reviewed for e in x['verification_events'])
        stages={k:{'recorded':summary([m.get(k) for m in ms]),'mean_per_question_zero_if_not_executed':sum(m.get(k,0) or 0 for m in ms)/len(ms)} for k in ('retrieval_seconds','reranking_seconds','selection_seconds','generation_seconds','verification_seconds','total_seconds')}
        native={stage:{'decode_tokens_per_second':summary([c.get('timings',{}).get('predicted_per_second') for x in rows for c in x['response']['inference_calls'] if c['stage']==stage and c.get('status')=='ok']),'output_tokens':summary([m.get(stage+'_output_tokens') for m in ms]),'prompt_tokens':summary([m.get(stage+'_prompt_tokens') for m in ms])} for stage in ('selection','generation')}
        output['configurations'][config]={'n':len(rows),'raw_generation_n':len(generated),'raw_generation_pass':sum(x['raw_generation_pass'] for x in generated),'pre_verifier_question_pass':sum(x['pre_verifier_question_pass'] for x in reviewed),'final_pass':sum(x['final_pass'] for x in reviewed),'raw_grades':dict(collections.Counter(x['semantic_review']['raw'] for x in reviewed)),'final_grades':dict(collections.Counter(x['semantic_review']['final'] for x in reviewed)),'false_refusals':sum('false_refusal' in x['semantic_review']['final_flags'] for x in reviewed),'appropriate_abstentions':sum(x['final_pass'] for x in reviewed if not questions[x['case_id']]['supported']),'unsupported_questions':sum(not questions[x['case_id']]['supported'] for x in reviewed),'raw_unsupported_claims':sum('unsupported_claim' in x['semantic_review']['raw_flags'] for x in generated),'final_unsupported_claims':sum('unsupported_claim' in x['semantic_review']['final_flags'] for x in reviewed),'raw_critical_condition_errors':sum('critical_condition' in x['semantic_review']['raw_flags'] for x in generated),'final_critical_condition_errors':sum('critical_condition' in x['semantic_review']['final_flags'] for x in reviewed),'citation_correct':sum(x['semantic_review']['citation']=='correct' for x in citation),'citation_n':len(citation),'verification_events':dict(events),'latency_ipc_seconds':summary([x['ipc_total_seconds'] for x in rows]),'facade_wall_seconds':summary([x['response']['wall_seconds'] for x in rows]),'ipc_overhead_seconds':summary([max(0,x['ipc_total_seconds']-x['response']['wall_seconds']) for x in rows]),'stages_seconds':stages,'native':native,'peak_scoped_rss_bytes':summary([x['resources']['peak_tree_rss_bytes'] for x in rows]),'cpu_machine_percent':summary([x['resources']['cpu_percent_machine'] for x in rows]),'background_ui_activity_trials':sum(x['resources']['background_ui_activity_observed'] for x in rows),'all_retrieval_equal':all(x['frozen_retrieval_equal'] for x in rows),'all_primary_uncached':all(not x['response']['metrics']['cache_hit'] for x in rows),'inference_statuses':dict(collections.Counter(c['status'] for x in rows for c in x['response']['inference_calls'])),'available_cached_trials':len(caches),'cached_ipc_seconds':summary([x['ipc_total_seconds'] for x in caches]),'cached_all_hit_same_zero_inference':all(x['cache_hit'] and x['same_final_result'] and x['no_fresh_inference'] for x in caches)}
    inventory=[]
    for f in sorted((BENCH/'runs').glob('*/*/[0-9]*.json')):
        row=load(f);inventory.append({'record':str(f.relative_to(ROOT)),'configuration':row['configuration'],'case_id':row['case_id'],'included_in_matched_comparison':str(f.relative_to(ROOT)) in {p for refs in pointer['references'].values() for p in refs.values()},'latency_ipc_seconds':row['ipc_total_seconds']})
    output['preserved_prior_primary_inventory']=inventory
    save(ROOT/'BENCHMARK_RESULTS.json',output)
    print(__import__('json').dumps(output['configurations'],indent=2))
if __name__=='__main__':main()
