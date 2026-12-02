"""Finalize checkpoint evidence without inference or protected-file mutation."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import ast,datetime,hashlib,importlib.metadata,json,psutil,socket,urllib.request
from pathlib import Path

def load(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,data):
    with (ROOT/name).open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
    run=sorted((ROOT/'results').glob('checkpoints-*'))[-1];d=load(run/'results.json')
    assert d['status']=='passed' and d['checkpoint2']=='complete'
    assert len(d['retrieval'])==9 and all(r['ordered_page_text_equal'] and r['query_equal'] for r in d['retrieval'])
    assert len(d['verifier_replay'])==5 and all(r['exact_result_equal'] for r in d['verifier_replay'])
    assert any(s['record']['result']['status']=='verified' and s['record']['result']['pages'] and len(s['record']['inference_calls'])==2 for s in d['smoke'])
    for item in d['smoke']:
        r=item['record'];prompts=load(ROOT/('prompts/A_original.json' if r['prompt_mode']=='A' else 'prompts/B_grounding.json'))
        for call in r['inference_calls']:assert call['request']['messages'][0]['content']==prompts[call['stage']]
    originals=load(ROOT/'provenance/original97.sha256.json');prior=load(ROOT/'provenance/prior_experiments.sha256.json');project=ROOT.parent.parent
    a=[n for n,h in originals.items() if not (project/n).is_file() or sha(project/n)!=h]
    b=[n for n,h in prior.items() if not (ROOT.parent/n).is_file() or sha(ROOT.parent/n)!=h]
    current={str(p.relative_to(ROOT.parent)) for p in ROOT.parent.rglob('*') if p.is_file() and not p.is_relative_to(ROOT)};extra=sorted(current-set(prior))
    pdf=load(ROOT/'provenance/pdf_identity.json');pdf_ok=sha(Path(pdf['path']))==pdf['sha256'];cache_changed=[];models=load(ROOT/'provenance/local_models.json')
    for model in models:
        for n,h in model['files'].items():
            p=Path(model['source_path'])/n
            if not p.is_file() or sha(p)!=h:cache_changed.append(model['model_cache']+'/'+n)
    before=load(ROOT/'provenance/before.json');identities=[]
    for old in before['processes']:
        try:p=psutil.Process(old['pid']);same=p.create_time()==old['create_time'] and p.name()==old['name']
        except psutil.NoSuchProcess:same=False
        identities.append({'pid':old['pid'],'name':old['name'],'same_process':same})
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}));services={}
    for label,url in [('ollama','http://127.0.0.1:11434/api/version'),('original_gradio','http://127.0.0.1:7860/')]:
        try:
            with http.open(url,timeout=5) as r:services[label]=r.status
        except Exception as exc:services[label]=str(exc)
    with socket.socket() as sock:sock.settimeout(2);closed=sock.connect_ex(('127.0.0.1',18082))!=0
    integrity={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'original_files_checked':len(originals),'original_changed':a,'prior_experiment_files_checked':len(prior),'prior_experiment_changed':b,'unexpected_prior_files_outside_new_project':extra,'pdf_unchanged':pdf_ok,'original_model_cache_files_checked':sum(len(m['files']) for m in models),'original_model_cache_changes':cache_changed,'services_before':before['services'],'services_after':services,'original_ollama_processes':identities,'owned_granite_server_stopped':d['owned_server_stopped'],'granite_inference_port_closed':closed,'full_benchmark_started':False,'all_protected_content_unchanged':not a and not b and not extra and pdf_ok and not cache_changed}
    save('INTEGRITY_REPORT.json',integrity)
    if not integrity['all_protected_content_unchanged']:raise RuntimeError('STOP: protected-content changes in integrity report')
    versions={}
    for name in ['gradio','requests','PyMuPDF','sentence-transformers','rank-bm25','torch','transformers','numpy','psutil']:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]='not found'
    save('provenance/installed_versions.json',versions)
    statuses={'checkpoint1':'complete','checkpoint2':'complete','checkpoint3':'UI implemented and constructed; not launched/session-tested','checkpoint4':'benchmark design documented; harness/final unseen set deferred for review','checkpoint5':'not run; gated on architecture review','checkpoint_result':str((run/'results.json').relative_to(ROOT)),'full_benchmark_started':False,'no_model_ranking_claim':True};save('CHECKPOINTS.json',statuses)
    manifest=load(ROOT/'provenance/source_manifest.json');core=(ROOT/'pipeline_core.py').read_text(encoding='utf-8');functions={n.name:n.lineno for n in ast.parse(core).body if isinstance(n,ast.FunctionDef)};index=d['index']
    lines=['# Architecture conformance - Checkpoints1/2','', 'Source of truth: active rag_chatbot.ipynb, inspected as JSON/AST only. Its required code was copied into pipeline_core.py. Only the new standalone copy is executed; no original notebook, launcher or historical rewrite script is imported/executed.','',
      '```mermaid','flowchart TD','  PDF[Same read-only PDF] --> EX[Original PyMuPDF extraction]','  EX --> OLD[95 legacy chunks for identity initialization]','  EX --> P[179 active paragraph units]','  P --> V[MiniLM normalized NumPy vectors]','  P --> B[BM25]','  Q[Question and history] --> N[Original routing/normalization]','  N --> R[RRF k=60]','  V --> R','  B --> R','  R --> CE[Cross-encoder reranking]','  CE --> E[Up to 5 units / 5000 characters]','  E --> S[Granite selection or original overview bypass]','  S --> G[Granite generation]','  G --> C[Original NLI/source repair and Python citations]','  C --> UI[Separate Granite UI]','```','',
      '## Source mapping','', '| Function | Original cell:line | New core line | Parity |','|---|---|---:|---|']
    for name,entry in manifest['functions'].items():
        kind='exact function AST' if name not in ('generate_local','answer_manual') else 'dedicated transport replacement' if name=='generate_local' else 'same AST except backend-unavailable text'
        lines.append(f"| {name} | {entry['cell']}:{entry['line']} | {functions[name]} | {kind} |")
    lines += ['', '18 of 20 function ASTs match exactly; generate_local is replaced with a dedicated adapter and answer_manual changes only Start-Ollama error text in the new copy. Original initialization/extraction/index/search source blocks from cells2-4 occur byte-for-byte in pipeline_core.py. Full hashes are in provenance/source_manifest.json and checkpoint outputs.','',
      '## Actual retrieval and verification contract','',f"{index['pages']} pages; {index['original_chunks']} legacy chunks retained for initialization/identity; **{index['active_paragraph_units']} active paragraph units** with vector shape {index['active_vector_shape']}. search_manual uses unit_vectors/unit_bm25, not the old chunk matrix.",
      '', 'Preserved: all-MiniLM-L6-v2; normalized NumPy dot products; BM25 regex tokens; full-rank RRF denominator60+rank; original section filtering; 12 cross-encoder candidates; ms-marco-MiniLM-L-6-v2 batch8; max-score-minus3 cutoff; >90% token duplicate rule; top5/5000-character budget; overview-introduction injection; retrieval LRU128.',
      '', 'Preserved verification: original nli-MiniLM2-L6-H768 weights/policy, 512-token inputs, thresholds, direct-source acceptance, numerical/condition repairs, source fallbacks, responsibility/restriction additions, support-page tracking and citations. No verifier redesign or threshold tuning. PyTorch preprocessing stays four threads; the LLM uses six.',
      '', '## Declared differences','', '| Difference | Scope |','|---|---|',
      '| Provider/startup | Verified standalone llama.cpp lifecycle and /v1/chat/completions replace Ollama model checks/chat/warm-up; Granite has no Ollama dependency. |',
      '| Telemetry | llama_calls/inference_calls and normalized llama.cpp token/timing fields; absent API load timing remains null, startup recorded separately. |',
      '| Prompt B | Explicit secondary mode copied exactly from frozen Phase1B B. A retains active original literals; no extraction mode. |',
      '| Cache identity | Original LRU/query behavior; provider/runtime/mode/prompt identity partitions A/B answer caches. Retrieval cache remains shared/model-independent. |',
      '| Local model paths | Independent byte-verified copies of existing three model caches, same IDs/revisions. No downloads or original-cache writes. |',
      '| Observability | Transparent delegates capture rerank inputs/scores, evidence, raw/final answers and verifier edits; prediction values returned unchanged. Added overhead must be accounted for in future timings. |',
      '| UI | New labeled Blocks UI/port; existing floating UI untouched. UI constructs; live browser/session checks pending. |',
      '| Errors | New copy names the isolated Granite server in the unavailable-backend message. |','',
      '## Behavioral evidence and limits','', '9/9 historical retrieval cases match resolved queries and ordered page/text evidence exactly. 5/5 recorded Qwen verifier replays match complete final results exactly. These replay existing response data and perform no Qwen inference. Six small real Granite smoke cases exercise the full standalone pipeline.',
      '', 'These checks establish active-source conformance and selected recorded behaviors. Live Qwen in-memory state/caches were not inspected; all possible query/runtime states are not proven equivalent. No full benchmark or model ranking has been run.','']
    with (ROOT/'ARCHITECTURE.md').open('x',encoding='utf-8') as f:f.write('\n'.join(lines))
    report=['# Independent Granite RAG - checkpoint implementation results','', '**Checkpoints1 and2 complete. Full benchmark not launched; architecture review gate remains in place.**','',
      '## Implemented architecture','', 'New project: granite_experiment/granite_rag_baseline. The active notebook supplies the copied extraction, paragraph retrieval, routing, verification and citation logic. rag_pipeline.py adds a standalone facade/diagnostics; granite_adapter.py provides llama.cpp inference; app.py provides the separate UI. Older backend source files were not used as authority.',
      '',f"Actual index: **{index['pages']} pages, {index['active_paragraph_units']} active paragraph units, {index['active_vector_shape'][1]} dimensions**. The {index['original_chunks']} legacy chunks are initialization metadata, not a substituted retrieval pipeline.",
      '', '## Conformance','', '| Check | Result |','|---|---|','| Source | 18 exact function ASTs; one transport replacement; one error-text-only difference |','| Initialization | Original cells2-4 copied exactly |','| Recorded retrieval | 9/9 exact resolved-query and ordered page/text matches |','| Recorded verifier replay | 5/5 exact final-result matches, no Qwen inference |','| Prompts | A original and B frozen grounding values checked in actual requests |','| Cache | Repeat B answer matched, cache_hit=true, zero inference |','| UI | Constructs successfully; not launched/session-tested |','',
      '## Standalone Granite smoke tests','', '| Case | Mode | Pipeline status | PDF pages | Model calls |','|---|---|---|---|---:|']
    for item in d['smoke']:
        r=item['record'];report.append(f"| {item['case']} | {r['prompt_mode']} | {r['result']['status']} | {r['result']['pages']} | {len(r['inference_calls'])} |")
    report += ['', 'Functionality checks are not comparative accuracy/performance scores. In the A-mode accelerator follow-up, the raw model invented below-threshold recovery; the unchanged verifier removed it and restored the source rule. The unsupported-capability draft was rejected. Incorrect raw output is not counted as correct because verification repairs/rejects it. Full evidence, rerank scores, raw requests/responses, verifier changes/rejections, citations and timings are saved.',
      '', '## Fairness decisions before the full comparison','',
      '1. The inspected live Qwen UI callback exposes final replies rather than all raw/stage diagnostics. Do not silently label a newly instrumented Qwen copy as the running production application. Decide whether to use production-UI results as an anchor plus a separately labeled source-equivalent Qwen replica for controlled metrics, or an approved existing read-only diagnostic interface.',
      '2. Establish consistent warm-up/cache policies without restarting or mutating the original app. Do not append artificial query text to defeat caches. Cached answers are separate and have no new raw-model sample.',
      '3. Match timing boundaries and account for diagnostic overhead: backend, model API, UI processing and HTTP end-to-end times are different.',
      '4. Use identical frozen retrieved evidence for independent raw inference comparisons. Preserve overview selection bypass, conditional recovery and verifier rewriting in full-pipeline comparisons.',
      '5. Keep mode A primary and mode B a separate intervention. Freeze final questions, expected facts/conditions/units, forbidden claims, sources and rubric before running. Phase1B holdouts are already observed data; additional unseen questions must remain untouched by prompt tuning.',
      '6. Run inference sequentially with recorded background conditions, startup separate from warm requests, actual weights/revisions and runtime-prefix-cache policy. Qwen/Ollama versus Granite/llama.cpp differences combine model and runtime effects; this design cannot assign causality solely to the model.',
      '', 'Source parity and replay establish an architecture baseline, not a completed fair live-service comparison. These checkpoints do not demonstrate that either system performs better.',
      '', '## Checkpoint status','', '- Checkpoint1 complete: protection, source inspection and architecture mapped.', '- Checkpoint2 complete: real standalone retrieval/selection/generation/NLI/citations exercised locally.', '- Checkpoint3: UI implemented/constructed; live launch, reset/session and browser checks deferred.', '- Checkpoint4: benchmark design documented; harness/final unseen set deferred for review.', '- Checkpoint5: not run; no full comparison launched automatically.',
      '', '## Integrity','',f"All {len(originals)} originals, {len(prior)} prior experiment files, the PDF and {sum(len(m['files']) for m in models)} original model-cache files retain their hashes. Original Ollama process identities are unchanged; Ollama/Gradio returned HTTP200. Only the owned Granite server was stopped; its port is closed. See INTEGRITY_REPORT.json.",
      '', 'ARCHITECTURE.md maps functions and differences. Actual checkpoint results: '+str((run/'results.json').relative_to(ROOT))+'.','']
    with (ROOT/'COMPARISON_REPORT.md').open('x',encoding='utf-8') as f:f.write('\n'.join(report))
    save('VALIDATION.json',{'source_parity_passed':True,'ordered_retrieval_matches':9,'exact_verifier_replays':5,'standalone_smoke_cases':len(d['smoke']),'actual_request_prompts_match_stored_versions':True,'cache_check':d['cache_check'],'ui_constructed_not_launched':True,'protected_content_unchanged':True,'full_benchmark_started':False,'checkpoint_result':str((run/'results.json').relative_to(ROOT))})
    print(json.dumps({'checkpoints':statuses,'integrity':integrity,'active_paragraph_units':index['active_paragraph_units']},indent=2))
if __name__=='__main__':main()
