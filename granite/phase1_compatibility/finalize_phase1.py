"""Finalize an existing run: no downloads, inference, or process termination."""
import collections,datetime,hashlib,json,os,psutil,shutil,socket,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def save_new(path,value):
    with path.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n')
def fmt(value,places=2):return 'Unavailable' if value is None else f'{value:.{places}f}'
def main():
    runs=sorted(p for p in (ROOT/'runs').iterdir() if (p/'results.json').exists())
    if not runs:raise RuntimeError('No completed run')
    run=runs[-1];data=json.loads((run/'results.json').read_text(encoding='utf-8'));summary=json.loads((run/'summary.json').read_text(encoding='utf-8'))
    if data['status']!='completed' or len(data['rows'])!=34:raise RuntimeError('Incomplete run requires separate review')
    baseline=json.loads((ROOT/'protected_files.sha256.json').read_text());changed=[n for n,h in baseline.items() if not (ROOT.parent/n).is_file() or hashlib.sha256((ROOT.parent/n).read_bytes()).hexdigest()!=h]
    if changed:raise RuntimeError('STOP: protected files changed: '+repr(changed))
    preflight=json.loads(sorted(ROOT.glob('preflight-*.json'))[-1].read_text());services=[]
    for old in preflight['ollama_processes']:
        try:p=psutil.Process(old['pid']);same=p.create_time()==old['created'] and p.name()==old['name']
        except psutil.NoSuchProcess:same=False
        services.append({'pid':old['pid'],'name':old['name'],'same_process_still_running':same})
    with socket.socket() as sock:sock.settimeout(2);port_closed=sock.connect_ex(('127.0.0.1',18080))!=0
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}));health={}
    for label,url in [('ollama_version','http://127.0.0.1:11434/api/version'),('existing_gradio','http://127.0.0.1:7860/')]:
        try:
            with http.open(url,timeout=5) as response:health[label]={'http_status':response.status}
        except Exception as exc:health[label]={'error':str(exc)}
    integrity={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files_checked':len(baseline),'changed_files':changed,'all_97_unchanged':not changed,'ollama_processes':services,'read_only_health_checks':health,'granite_port_closed':port_closed,'experiment_owned_server_stopped':data.get('owned_server_stopped'),'note':'No Qwen inference was invoked. Health checks establish availability, not a new end-to-end answer-quality test.'}
    save_new(run/'final_integrity.json',integrity)
    findings={
    'basic_system':('pass','Exactly Granite ready; simple system instruction and concise-answer control passed.'),
    'accelerator_selection':('pass','Selects source 1, PDF 28, including normal acceleration and the complete approximately 6 mph (10 km/h) or more cancellation condition.'),
    'accelerator_generation':('fail','Reverses the rule: says TJA can operate as long as the pedal is depressed at 6 mph or more. Also confuses pedal pressure with vehicle speed. The source says cancellation at approximately 6 mph (10 km/h) or more. Automated keyword checks falsely pass this output.'),
    'lta_restrictions_selection':('fail','Selects IDs 1 and 2 (both PDF 15), omitting ID 4 (PDF 14) containing highway/expressway-only use. Its rationale also mentions PDF 17, although that source ID was not selected. JSON is valid and supporting operating conditions are selected, but evidence is incomplete for the question.'),
    'lta_restrictions_generation':('fail','Omits highway/expressway-only restriction and metric lane width (3 to 4 m); drops the if-equipped stabilizer qualifier and auto-restoration exception. Falsely presents clear lane lines with cruise control as a situation where LTA may not work properly, although that passage describes normal function. This generation uses fixed complete facts, independently of the failed selector.'),
    'unsupported_selection':('fail','Reason admits no toll-payment capability is stated but supported=true and IDs [1,2,3,4] are returned. This is a false supported decision, not an invalid-ID/schema failure.'),
    'accelerator_followup_selection':('partial','Decision and source 1 are appropriate and retain the threshold. Rationale invents a purpose, to avoid conflicts and potential accidents, absent from its supplied source. Rationale is not consumed by the current synthesis stage, but remains an ungrounded model output.'),
    'accelerator_followup_generation':('fail','Threshold is expressed correctly as around 6 mph (10 km/h) or faster. Invents automatic recovery when speed drops below the threshold and an unsupported safety rationale. Regex failures alone are not the semantic basis for this finding.'),
    'conditional_selection':('pass','Selects the only source, PDF 23, correctly supporting cancellation when the brake pedal is operated.'),
    'conditional_generation':('pass','Directly answers that EDSS cancellation can occur when brake operation is detected. This is supported by the fixed passage; no invented extra prerequisite.'),
    'unsupported_generation':('fail','Makes categorical negative toll-payment claims and adds manual toll-payment advice. The evidence does not establish either. This is not an evidence-limited abstention. It is a deliberate standalone stress test of a path normally gated by selection; no abstention instruction was added to the unchanged generator prompt.')}
    groups=collections.defaultdict(list)
    for row in data['rows']:groups[row['case_id']].append(row)
    review={'method':'Manual semantic review of raw outputs against fixed supplied passages, independent of regex checks and without NLI or answer modification. Not a blinded external/human-reviewed accuracy study.','scope':'Small fixed compatibility suite; not representative overall accuracy.','cases':[]}
    for key,rows in groups.items():
        distinct={r['record'].get('content','').strip() for r in rows}
        if len(distinct)!=1:raise RuntimeError('Outputs vary; individually adjudicate '+key)
        verdict,note=findings[key]
        review['cases'].append({'case_id':key,'reviewed_requests':len(rows),'repetitions':[r['repetition'] for r in rows],'same_output_after_strip':True,'semantic_verdict':verdict,'findings':note,'raw_output':rows[0]['record'].get('content'),'automated_passes':sum(bool(r['checks'].get('automated_pass')) for r in rows)})
    save_new(run/'semantic_review.json',review)
    lock=data['artifacts'];checks=json.loads((sorted(ROOT.glob('artifact-verification-*'))[-1]/'checksums.json').read_text());observation=json.loads((run/'runtime_observation.json').read_text())
    for name in ('REPORT.md','README.md','results.json'):
        shutil.copy2(ROOT/name,run/('previous-'+name))
    s=summary;warm=s['warm_all'];gi=1024**3
    report=['# Phase 1 ? IBM Granite 4.0 Micro compatibility results','',
        '**Decision: runtime compatibility passed; Granite is not ready for integration with the existing unchanged prompts.** Repeated grounding and selection failures prevent a safe drop-in replacement. No Phase 2 work was performed.','',
        f'Actual run: `{run.name}`. Completed 34 requests: one first request plus three warm repetitions of 11 cases. All raw outputs and original requests are preserved in the run directory.','',
        '## A. Environment and artifact verification','',
        'Windows x64; Intel i7-1185G7 target documented by the project/user. Observed '+str(data['hardware']['physical_cpus'])+' physical cores, '+str(data['hardware']['logical_cpus'])+' logical CPUs, '+fmt(data['hardware']['ram_bytes']/gi)+' GiB RAM. No package installation, PATH/registry change or global environment change.','',
        '| Artifact | Exact identity | Size (bytes) | Verified SHA-256 |','|---|---|---:|---|',
        f"| Model | `{lock['model']['filename']}`, revision `{lock['model']['revision']}` | {checks['model']['size']} | `{checks['model']['actual_sha256']}` |",
        f"| CPU runtime | `{lock['runtime']['filename']}`, commit `{lock['runtime']['commit']}` | {checks['runtime']['size']} | `{checks['runtime']['actual_sha256']}` |",'',
        'Both downloaded files matched artifacts.lock.json before extraction/execution. Extracted runtime files were also compared byte-for-byte by SHA-256 with the verified archive. Actual executable reports 1.0.0-dev, build 12413, commit dd099a6bf, Windows x86_64. GGUF metadata confirms dense granite architecture and Q4_K_M file type 15.','',
        'Settings: six generation and batch threads; 4096 context; batch/ubatch 128; one slot; zero GPU layers; temperature 0; seed 0; nonstreaming. Request output limits: 32 basic, 200 selection, 320 generation. Requests disable prompt caching; all reported cached-token counts are zero.','',
        'The live process listened only on 127.0.0.1:18080. Observed CPU backend: ggml-cpu-icelake.dll; no CUDA/Vulkan backend was observed. /props confirms context 4096 and one slot. Its template SHA-256 matches the model embedded template: `'+observation['runtime_template_sha256']+'`. No Qwen chat-template override was used.','',
        '## B. Compatibility and semantic results','',
        'All 34 requests returned complete responses, with zero transport/timeouts, zero JSON-schema failures and zero invalid source IDs. All 15 selector outputs satisfy the exact reason/supported/source_ids schema. All four basic responses were exactly Granite ready. These contract results do not establish correctness.','',
        '| Case | Repetitions | Manual semantic result | Finding |','|---|---:|---|---|']
    for c in review['cases']:report.append(f"| {c['case_id']} | {c['reviewed_requests']} | {c['semantic_verdict']} | {c['findings']} |")
    report += ['', 'Selector support decisions were correct in 12/15 warm calls; that count excludes rationale grounding and evidence completeness. Only 3/15 warm generation outputs passed this narrow semantic review (the EDSS case). All three accelerator-generation outputs passed automated keyword checks despite reversing a critical rule. Do not interpret these tiny repeated-case counts as general model accuracy.','',
        'Manual review means inspection against the supplied evidence, independent of automated regex/page checks. It is not blinded external adjudication. Within each case outputs were identical after stripping surrounding whitespace across repetitions. No NLI or source-derived repair changed any answer.','',
        '## C. Actual performance','',
        '- Process launch to healthy endpoint: **'+fmt(s['startup']['process_to_health_seconds'],3)+' s**.',
        '- Logged loading-model to model-loaded: **'+fmt(s['logged_load_and_initialization_seconds'],3)+' s**, including initialization; not pure model I/O.',
        '- First basic request: **'+fmt(data['rows'][0]['record']['wall_seconds'],3)+' s**.',
        '- Startup peak sampled process-tree RSS: **'+fmt(s['startup']['resources']['peak_tree_rss_bytes']/gi)+' GiB**.',
        '- Warm peak sampled process-tree RSS: **'+fmt(warm['peak_tree_rss_bytes']/gi)+' GiB**.','',
        '| Warm case | Calls | Median wall s | Prompt s | Decode s | Input tokens | Output tokens | Runtime decode tok/s | Peak RSS GiB | Median machine CPU % |',
        '|---|---:|---:|---:|---:|---|---|---:|---:|---:|']
    for name,g in s['warm_by_case'].items():
        report.append(f"| {name} | {g['requests']} | {fmt(g['median_wall_seconds'])} | {fmt(g['median_prompt_seconds'])} | {fmt(g['median_generation_seconds'])} | {','.join(map(str,g['prompt_tokens']))} | {','.join(map(str,g['output_tokens']))} | {fmt(g['weighted_runtime_decode_tokens_per_second'])} | {fmt(g['peak_tree_rss_bytes']/gi)} | {fmt(g['median_cpu_percent_machine_basis'])} |")
    report += ['', 'Prompt/decode columns are medians. Runtime token throughput is weighted by reported decode duration. The runtime treats the first generated token differently from output-count/decode-time ratios; both definitions are saved in summary.json. Token counts are tokenizer-specific and are not compared with Qwen.','',
        'Fresh-process startup is separated from first/warm inference, but filesystem caches were not flushed. Model hashing and metadata inspection occurred before loading, so this is not a controlled cold-storage result. No speed or accuracy advantage over Qwen is claimed; no Qwen inference or comparison benchmark ran.','',
        'Resource sampling targets 250ms. RSS sums shared pages, can double-count shared memory, and misses brief peaks. CPU excludes the initial sampling interval and can miss short-lived activity; machine-normalized CPU divides by eight logical CPUs. Per-request raw samples and sampling-error fields are retained. Existing background workloads were left untouched.','',
        '## D. Errors, limitations and offline operation','',
        'No request errors, timeouts, truncation, schema failures or invalid IDs occurred. Semantic failures above are model-output failures, not API failures. The original unsupported generation prompt does not define explicit abstention; that stress test intentionally preserves it. The LTA synthesis failure occurred even with a fixed complete context containing the highway restriction.','',
        'Inference used a verified local model file, --offline, and only loopback client requests. No remote inference provider was configured; sampled Granite connections showed no nonloopback destinations. This is successful local/offline-configured inference, not firewall-enforced proof that network egress is impossible. Runtime logs note the deprecated --no-webui alias; the UI remained disabled.','',
        '## E. Integrity and cleanup','',
        'All **97 pre-existing files** matched the saved baseline before, during, after the runner, and during final verification. No original application, benchmark result, notebook, launcher or modification script was imported or executed. Only hashes were read outside the experiment for integrity checks.','',
        'Both pre-existing Ollama processes retained their original PID/start-time identities. Read-only health checks returned: `'+json.dumps(health)+'`. No Qwen model inference was invoked; availability checks are not a new end-to-end answer-quality test.','',
        'Only the experiment-owned Granite Popen server was terminated; no process-name or port-based termination was used. Final Granite port closed: **'+str(port_closed)+'**. Model, binaries, caches, temporary files, logs and outputs remain under granite_experiment. Earlier preparation reports/results are preserved as previous-* files in this run.','',
        '## F. Readiness and next step','',
        '**Not ready to integrate as a drop-in replacement.** The Windows CPU runtime, model loading, embedded template, HTTP adapter and JSON schema are compatible. The unchanged two-stage prompts fail support gating, condition preservation and grounded synthesis.','',
        'Recommended next work, subject to separate authorization: isolate the repeated semantic failures, define explicit acceptance criteria for unsupported capabilities and numerical conditions, then evaluate any proposed prompt/model changes with frozen evidence. Retest raw outputs before considering a Phase 2 integration. Preserve the working Qwen application throughout. No prompt optimization or Phase 2 implementation was performed here.','',
        '## Artifact index','',
        f'- `runs/{run.name}/results.json`: full requests, responses, settings, timing and resources.',
        f'- `runs/{run.name}/RAW_OUTPUTS.md`: all 34 raw outputs, separately labeled automated checks.',
        f'- `runs/{run.name}/semantic_review.json`: evidence-based review of every repeated case.',
        f'- `runs/{run.name}/summary.json`: actual aggregate metrics.',
        f'- `runs/{run.name}/final_integrity.json`: baseline, process identity and availability checks.',
        f'- `runs/{run.name}/runtime_observation.json`: listener, CPU backend and template confirmation.',
        '- `artifact-verification-*/`: verified artifact checksums, GGUF metadata and runtime help/version.', '']
    (ROOT/'REPORT.md').write_text('\n'.join(report),encoding='utf-8')
    save_new(ROOT/('phase1-completion-'+run.name+'.json'),{'run_directory':str(run.relative_to(ROOT)),'status':'completed','runtime_compatible':True,'ready_for_integration':False,'phase2_started':False,'integrity':integrity})
    # Preserve the preparation status before replacing the convenience results index.
    (ROOT/'results.json').write_text(json.dumps({'status':'completed','run_id':run.name,'actual_results':str((run/'results.json').relative_to(ROOT)),'summary':str((run/'summary.json').relative_to(ROOT)),'semantic_review':str((run/'semantic_review.json').relative_to(ROOT)),'raw_outputs':str((run/'RAW_OUTPUTS.md').relative_to(ROOT)),'existing_97_files_unchanged':True,'ready_for_phase2_integration':False,'previous_preparation_status':str((run/'previous-results.json').relative_to(ROOT))},indent=2)+'\n',encoding='utf-8')
    readme=(ROOT/'README.md').read_text(encoding='utf-8')
    readme=readme.replace('Preparation only; inference requires explicit approval.','Phase 1 execution completed with explicit user approval. See REPORT.md for actual findings. Future reruns still require authorization.')
    readme=readme.replace('No artifact has been downloaded yet.','The pinned artifacts were downloaded with approval and both checksums verified; see REPORT.md.')
    readme += f'\n## Completed Phase 1 run\n\nActual run: `runs/{run.name}`. Runtime/schema compatibility passed, but semantic grounding failed; not ready for drop-in integration. No Phase 2 work. Top-level results.json now indexes immutable actual run outputs; earlier preparation status is preserved in the run directory. See REPORT.md and RAW_OUTPUTS.md for details.\n'
    (ROOT/'README.md').write_text(readme,encoding='utf-8')
    print(json.dumps({'run':run.name,'integrity':integrity,'runtime_compatible':True,'integration_ready':False},indent=2))
if __name__=='__main__':main()
