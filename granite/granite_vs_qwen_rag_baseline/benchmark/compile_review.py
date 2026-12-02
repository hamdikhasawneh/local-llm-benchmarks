"""Compile explicit assistant semantic annotations; never infer truth from text keywords."""
from support import ROOT,BENCH,load,save,sha
import collections,hashlib

FACT_FLAGS={'unsupported_claim','critical_condition','numerical','manual_supported_but_context_missing'}

def main():
    run=ROOT/load(BENCH/'FULL_RUN.json')['directory'];questions={c['id']:c for c in load(ROOT/'BENCHMARK_QUESTIONS.json')['cases']};annotations={}
    sources={}
    for p in sorted((BENCH/'reviews').glob('Q-*.json'))+sorted((BENCH/'reviews').glob('G-A-*.json'))+sorted((BENCH/'reviews').glob('G-B-*.json')):
        config=p.name.rsplit('-',1)[0]
        for cid,v in load(p)['annotations'].items():
            key=(config,cid)
            if key in annotations:raise ValueError('Duplicate annotation '+str(key))
            annotations[key]=v;sources[key]=str(p.relative_to(ROOT))
    output={'review_type':'assistant source-based semantic evaluation, not blinded human evaluation','rubric_sha256':sha(BENCH/'rubric.json'),'question_sha256':sha(ROOT/'BENCHMARK_QUESTIONS.json'),'strict_pass_note':'All frozen required core facts and no unsupported addition/condition change. Partial or ambiguous is not strict pass. Incompleteness and factual errors are separately flagged.','raw_note':'Raw-generation denominator excludes no-draft selector refusals. All-question pre-verifier outcomes include appropriate no-draft abstentions. Conditional recovery may already run before synthesis; not a complete verifier ablation.','per_question':[],'configurations':{}}
    for config in ('Q','G-A','G-B'):
        reviews=[]
        for p in sorted((run/config).glob('[0-9]*.json')):
            row=load(p);cid=row['case_id'];q=questions[cid];a=annotations[(config,cid)];r=row['response'];draft=r['diagnostics'].get('raw_draft');has=draft is not None
            assert has==(a['raw']!='no_draft'),(config,cid,'draft annotation mismatch')
            rawpass=a['raw']=='pass';finalpass=a['final']=='pass';prepass=rawpass if has else not q['supported'] and r['result']['status']=='insufficient_evidence'
            event=[]
            if has:
                if not rawpass and finalpass:event.append('nonpassing_raw_corrected')
                if not rawpass and r['result']['status']=='insufficient_evidence':event.append('nonpassing_raw_rejected')
                if rawpass and r['result']['status']=='insufficient_evidence':event.append('correct_raw_incorrectly_rejected')
                if rawpass and not finalpass:event.append('correct_raw_degraded')
                if not rawpass and finalpass and FACT_FLAGS.intersection(a['raw_flags']):event.append('incorrect_or_unsupported_raw_corrected')
                introduced=FACT_FLAGS.intersection(a['final_flags'])-FACT_FLAGS.intersection(a['raw_flags'])
                if introduced:event.append('new_factual_or_condition_error_introduced')
            if not finalpass and r['result']['status']=='verified':event.append('nonpassing_final_labeled_verified')
            if FACT_FLAGS.intersection(a['final_flags']) and r['result']['status']=='verified':event.append('factual_condition_or_context_error_passed_verification')
            x={'configuration':config,'case_id':cid,'question_set':q['set'],'supported_in_manual':q['supported'],'record':str(p.relative_to(ROOT)),'record_sha256':sha(p),'annotation_source':sources[(config,cid)],'raw_text':draft,'raw_sha256':hashlib.sha256(draft.encode()).hexdigest() if has else None,'final_text':r['result']['answer'],'final_sha256':hashlib.sha256(r['result']['answer'].encode()).hexdigest(),'selector':r['metrics'].get('selection'),'selected_source_ids':r['diagnostics'].get('selected_source_ids'),'effective_source_ids':r['diagnostics'].get('effective_source_ids'),'citation_pages':r['result']['pages'],'backend_status':r['result']['status'],'raw_generated':has,'raw_strict_pass':rawpass if has else None,'pre_verifier_question_outcome_pass':prepass,'final_strict_pass':finalpass,'verification_events':event,'semantic_review':a,'raw_dimensions':dimensions(a['raw'],a['raw_flags'],q,raw=True),'final_dimensions':dimensions(a['final'],a['final_flags'],q,citation=a['citation']),'verification_seconds':r['metrics'].get('verification_seconds',0),'conditional_recovery_before_synthesis':bool(r['metrics'].get('conditional_support_recovered'))}
            reviews.append(x);output['per_question'].append(x)
        assert len(reviews)==54
        generated=[x for x in reviews if x['raw_generated']];supported=[x for x in reviews if x['supported_in_manual']];unknown=[x for x in reviews if not x['supported_in_manual']]
        counts=collections.Counter(e for x in reviews for e in x['verification_events']);citation=[x for x in reviews if x['semantic_review']['citation']!='not_applicable']
        output['configurations'][config]={'questions':len(reviews),'raw_generation_count':len(generated),'raw_generation_strict_pass':sum(x['raw_strict_pass'] for x in generated),'pre_verifier_all_question_pass':sum(x['pre_verifier_question_outcome_pass'] for x in reviews),'final_all_question_pass':sum(x['final_strict_pass'] for x in reviews),'raw_grade_counts':dict(collections.Counter(x['semantic_review']['raw'] for x in reviews)),'final_grade_counts':dict(collections.Counter(x['semantic_review']['final'] for x in reviews)),'false_refusals':sum('false_refusal' in x['semantic_review']['final_flags'] for x in reviews),'supported_question_count':len(supported),'appropriate_abstentions':sum(x['final_strict_pass'] for x in unknown),'unsupported_question_count':len(unknown),'raw_unsupported_claims':sum('unsupported_claim' in x['semantic_review']['raw_flags'] for x in generated),'final_unsupported_claims':sum('unsupported_claim' in x['semantic_review']['final_flags'] for x in reviews),'raw_critical_conditions':sum('critical_condition' in x['semantic_review']['raw_flags'] for x in generated),'final_critical_conditions':sum('critical_condition' in x['semantic_review']['final_flags'] for x in reviews),'final_incomplete':sum('incomplete' in x['semantic_review']['final_flags'] for x in reviews),'final_citation_coverage_correct':sum(x['semantic_review']['citation']=='correct' for x in citation),'final_citation_coverage_denominator':len(citation),'events':dict(counts),'by_question_set':{s:{'questions':sum(x['question_set']==s for x in reviews),'final_pass':sum(x['final_strict_pass'] for x in reviews if x['question_set']==s),'pre_verifier_pass':sum(x['pre_verifier_question_outcome_pass'] for x in reviews if x['question_set']==s)} for s in sorted(set(x['question_set'] for x in reviews))}}
    assert len(annotations)==162
    save(BENCH/'SEMANTIC_REVIEW.json',output);print(output['configurations'])

def dimensions(grade,flags,q,raw=False,citation='not_applicable'):
    if grade=='no_draft':return {'not_scored':'No generated draft; selector outcome scored separately'}
    uncertain='ambiguous_condition' in flags
    return {'factual_correctness':'ambiguous' if uncertain else 'manual_supported_outside_given_context' if 'manual_supported_but_context_missing' in flags else 'unsupported_or_incorrect' if FACT_FLAGS.intersection(flags) else 'source_supported_statements','completeness_of_required_core_facts':False if ('incomplete' in flags or 'false_refusal' in flags) else grade=='pass','numerical_accuracy':'incorrect' if 'numerical' in flags else 'no_numerical_error_flagged; see per-question reason for missing units/facts','conditions_and_negation':'incorrect' if 'critical_condition' in flags else 'ambiguous' if uncertain else 'no_condition_error_flagged','unsupported_claims':'unsupported_claim' in flags,'manual_true_but_context_missing':'manual_supported_but_context_missing' in flags,'hallucination_note':'Unsupported affirmative additions are flagged separately from incomplete answers, ambiguous wording and true manual facts missing from supplied context.','false_refusal':'false_refusal' in flags,'appropriate_abstention':grade=='pass' and not q['supported'],'citation_coverage':'not_scored_for_uncited_draft' if raw else citation}
if __name__=='__main__':main()
