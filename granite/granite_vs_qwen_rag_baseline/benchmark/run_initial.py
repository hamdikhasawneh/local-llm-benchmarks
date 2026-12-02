"""User-shortened comparison: reuse completed records; run only missing cases."""
from support import ROOT,BENCH,Worker,save,load,sha,stamp
from run_benchmark import timed,verify_freeze
import datetime
IDS=('R01','R02','R03','R04','R05','R06','R07','R08','R09','K04','N19','N28')
def main():
    verify_freeze();cases={c['id']:c for c in load(ROOT/'BENCHMARK_QUESTIONS.json')['cases']};frozen=load(ROOT/'FROZEN_RETRIEVAL.json')['cases'];directory=BENCH/'initial_comparison'/stamp();directory.mkdir(parents=True);full=BENCH/'runs/full-20261116T103652Z-6caf14';pilot=BENCH/'runs/pilot-20261116T102953Z-44472d';references={};missing={}
    for config in ('Q','G-A','G-B'):
        refs={}
        for source in (full,pilot):
            for p in sorted((source/config).glob('[0-9]*.json')):
                row=load(p)
                if row['case_id'] in IDS and row['case_id'] not in refs:refs[row['case_id']]=str(p.relative_to(ROOT))
        references[config]=refs;missing[config]=[cid for cid in IDS if cid not in refs]
    save(directory/'plan.json',{'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'case_ids':IDS,'reused':references,'missing':missing,'reason':'User requested initial 10-15 question comparison; maximize reuse of completed regression cases plus width, speed and phase/equipment restrictions.','selection_after_some_results_seen':True,'not_an_unseen_holdout':True,'no_statistical_significance_claim':True,'skip_new_repetitions':True,'skip_new_controlled_raw_tests':True,'frozen_questions_prompts_rubric_unchanged':True})
    for config in ('Q','G-A','G-B'):
        if not missing[config]:continue
        sub=directory/config;sub.mkdir();print('ONLY MISSING',config,missing[config],flush=True)
        with Worker(config,sub/'worker') as worker:
            for cid in missing[config]:
                case=cases[cid];worker.call('clear_answers');response,resources=timed(worker,config,'ask',question=case['question'],history=case.get('history'));record=response['value'];same=list(record['diagnostics'].get('retrieved_evidence',{}).values())==frozen[cid]['evidence'];assert same and not record['metrics']['cache_hit']
                row={'configuration':config,'case_id':cid,'trial_type':'uncached_answer_supplement_user_shortened','response':record,'ipc_total_seconds':response['ipc_total_seconds'],'worker_operation_seconds':response['worker_operation_seconds'],'ipc_overhead_seconds':max(0,response['ipc_total_seconds']-record['wall_seconds']),'resources':resources,'frozen_retrieval_equal':same,'note':'Fresh owned pipeline worker; no repeated warm-up question or cache/repeat/raw optional test. Model already resident; initialization stored separately.'};p=sub/(cid+'.json');save(p,row);references[config][cid]=str(p.relative_to(ROOT));print(config,cid,record['result']['status'],round(response['ipc_total_seconds'],3),flush=True)
    verify_freeze();save(directory/'completed.json',{'references':references,'case_ids':IDS,'completed':True,'new_questions_run':sum(map(len,missing.values())),'all_reused_files_sha256':{p:sha(ROOT/p) for refs in references.values() for p in refs.values()}});save(BENCH/'INITIAL_RUN.json',{'directory':str(directory.relative_to(ROOT)),'case_ids':IDS,'references':references,'status':'completed'});print('INITIAL COMPARISON COMPLETE',directory,flush=True)
if __name__=='__main__':main()
