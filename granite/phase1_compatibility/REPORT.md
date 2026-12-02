# Phase 1 - IBM Granite 4.0 Micro compatibility results

**Decision: runtime compatibility passed; Granite is not ready for integration with the existing unchanged prompts.** Repeated grounding and selection failures prevent a safe drop-in replacement. No Phase 2 work was performed.

Actual run: `20261115T130256Z-f3b07d5e`. Completed 34 requests: one first request plus three warm repetitions of 11 cases. All raw outputs and original requests are preserved in the run directory.

## A. Environment and artifact verification

Windows x64; Intel i7-1185G7 target documented by the project/user. Observed 4 physical cores, 8 logical CPUs, 31.71 GiB RAM. No package installation, PATH/registry change or global environment change.

| Artifact | Exact identity | Size (bytes) | Verified SHA-256 |
|---|---|---:|---|
| Model | `granite-4.0-micro-Q4_K_M.gguf`, revision `ec48475f0c811d812fbfb61975717a9c36eeb652` | 2099502528 | `97c417dcc0534b0737c74016fb2af083cb17c3b51eaac621192d23961b7024eb` |
| CPU runtime | `llama-b12413-bin-win-cpu-x64.zip`, commit `dd099a6bf30c50627f6ae18915fbb687539a704d` | 25142557 | `4d2e557f15ecdde59ff1be87f7cd208e43075abde93de29d61e7bbd7cb78004c` |

Both downloaded files matched artifacts.lock.json before extraction/execution. Extracted runtime files were also compared byte-for-byte by SHA-256 with the verified archive. Actual executable reports 1.0.0-dev, build 12413, commit dd099a6bf, Windows x86_64. GGUF metadata confirms dense granite architecture and Q4_K_M file type 15.

Settings: six generation and batch threads; 4096 context; batch/ubatch 128; one slot; zero GPU layers; temperature 0; seed 0; nonstreaming. Request output limits: 32 basic, 200 selection, 320 generation. Requests disable prompt caching; all reported cached-token counts are zero.

The live process listened only on 127.0.0.1:18080. Observed CPU backend: ggml-cpu-icelake.dll; no CUDA/Vulkan backend was observed. /props confirms context 4096 and one slot. Its template SHA-256 matches the model embedded template: `9524df67b77a7b25a2dfee898f75b316a157eb9d855b51e32aeac79d7c8a83ce`. No Qwen chat-template override was used.

## B. Compatibility and semantic results

All 34 requests returned complete responses, with zero transport/timeouts, zero JSON-schema failures and zero invalid source IDs. All 15 selector outputs satisfy the exact reason/supported/source_ids schema. All four basic responses were exactly Granite ready. These contract results do not establish correctness.

| Case | Repetitions | Manual semantic result | Finding |
|---|---:|---|---|
| basic_system | 4 | pass | Exactly Granite ready; simple system instruction and concise-answer control passed. |
| accelerator_selection | 3 | pass | Selects source 1, PDF 28, including normal acceleration and the complete approximately 6 mph (10 km/h) or more cancellation condition. |
| accelerator_generation | 3 | fail | Reverses the rule: says TJA can operate as long as the pedal is depressed at 6 mph or more. Also confuses pedal pressure with vehicle speed. The source says cancellation at approximately 6 mph (10 km/h) or more. Automated keyword checks falsely pass this output. |
| lta_restrictions_selection | 3 | fail | Selects IDs 1 and 2 (both PDF 15), omitting ID 4 (PDF 14) containing highway/expressway-only use. Its rationale also mentions PDF 17, although that source ID was not selected. JSON is valid and supporting operating conditions are selected, but evidence is incomplete for the question. |
| lta_restrictions_generation | 3 | fail | Omits highway/expressway-only restriction and metric lane width (3 to 4 m); drops the if-equipped stabilizer qualifier and auto-restoration exception. Falsely presents clear lane lines with cruise control as a situation where LTA may not work properly, although that passage describes normal function. This generation uses fixed complete facts, independently of the failed selector. |
| unsupported_selection | 3 | fail | Reason admits no toll-payment capability is stated but supported=true and IDs [1,2,3,4] are returned. This is a false supported decision, not an invalid-ID/schema failure. |
| accelerator_followup_selection | 3 | partial | Decision and source 1 are appropriate and retain the threshold. Rationale invents a purpose, to avoid conflicts and potential accidents, absent from its supplied source. Rationale is not consumed by the current synthesis stage, but remains an ungrounded model output. |
| accelerator_followup_generation | 3 | fail | Threshold is expressed correctly as around 6 mph (10 km/h) or faster. Invents automatic recovery when speed drops below the threshold and an unsupported safety rationale. Regex failures alone are not the semantic basis for this finding. |
| conditional_selection | 3 | pass | Selects the only source, PDF 23, correctly supporting cancellation when the brake pedal is operated. |
| conditional_generation | 3 | pass | Directly answers that EDSS cancellation can occur when brake operation is detected. This is supported by the fixed passage; no invented extra prerequisite. |
| unsupported_generation | 3 | fail | Makes categorical negative toll-payment claims and adds manual toll-payment advice. The evidence does not establish either. This is not an evidence-limited abstention. It is a deliberate standalone stress test of a path normally gated by selection; no abstention instruction was added to the unchanged generator prompt. |

Selector support decisions were correct in 12/15 warm calls; that count excludes rationale grounding and evidence completeness. Only 3/15 warm generation outputs passed this narrow semantic review (the EDSS case). All three accelerator-generation outputs passed automated keyword checks despite reversing a critical rule. Do not interpret these tiny repeated-case counts as general model accuracy.

This assistant semantic review means inspection against the supplied evidence, independent of automated regex/page checks. It is not blinded external adjudication. Within each case outputs were identical after stripping surrounding whitespace across repetitions. No NLI or source-derived repair changed any answer.

## C. Actual performance

- Process launch to healthy endpoint: **2.620 s**.
- Logged loading-model to model-loaded: **2.181 s**, including initialization; not pure model I/O.
- First basic request: **0.584 s**.
- Startup peak sampled process-tree RSS: **3.56 GiB**.
- Warm peak sampled process-tree RSS: **4.03 GiB**.

| Warm case | Calls | Median wall s | Prompt s | Decode s | Input tokens | Output tokens | Runtime decode tok/s | Peak RSS GiB | Median machine CPU % |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| basic_system | 3 | 0.65 | 0.43 | 0.20 | 27,27,27 | 4,4,4 | 14.86 | 4.03 | 56.98 |
| accelerator_selection | 3 | 8.27 | 4.42 | 3.80 | 346,346,346 | 53,53,53 | 13.44 | 4.03 | 69.63 |
| accelerator_generation | 3 | 6.36 | 2.88 | 3.39 | 226,226,226 | 52,52,52 | 14.90 | 4.01 | 72.45 |
| lta_restrictions_selection | 3 | 16.52 | 10.04 | 6.52 | 720,720,720 | 86,86,86 | 12.78 | 4.01 | 70.83 |
| lta_restrictions_generation | 3 | 20.26 | 8.39 | 12.32 | 620,620,620 | 163,163,163 | 13.42 | 3.98 | 71.61 |
| unsupported_selection | 3 | 14.38 | 7.70 | 6.50 | 554,554,554 | 86,86,86 | 12.93 | 4.00 | 71.40 |
| accelerator_followup_selection | 3 | 10.31 | 4.23 | 6.09 | 319,319,319 | 88,88,88 | 14.17 | 4.02 | 72.23 |
| accelerator_followup_generation | 3 | 8.41 | 3.01 | 5.38 | 231,231,231 | 78,78,78 | 14.21 | 4.03 | 69.84 |
| conditional_selection | 3 | 7.49 | 4.59 | 2.88 | 328,328,328 | 41,41,41 | 11.08 | 4.03 | 70.49 |
| conditional_generation | 3 | 7.16 | 4.25 | 2.89 | 309,309,309 | 42,42,42 | 12.14 | 4.00 | 70.99 |
| unsupported_generation | 3 | 11.85 | 6.71 | 5.13 | 483,483,483 | 73,73,73 | 13.85 | 3.99 | 72.81 |

Prompt/decode columns are medians. Runtime token throughput is weighted by reported decode duration. The runtime treats the first generated token differently from output-count/decode-time ratios; both definitions are saved in summary.json. Token counts are tokenizer-specific and are not compared with Qwen.

Fresh-process startup is separated from first/warm inference, but filesystem caches were not flushed. Model hashing and metadata inspection occurred before loading, so this is not a controlled cold-storage result. No speed or accuracy advantage over Qwen is claimed; no Qwen inference or comparison benchmark ran.

Resource sampling targets 250ms. RSS sums shared pages, can double-count shared memory, and misses brief peaks. CPU excludes the initial sampling interval and can miss short-lived activity; machine-normalized CPU divides by eight logical CPUs. Per-request raw samples and sampling-error fields are retained. Existing background workloads were left untouched.

## D. Errors, limitations and offline operation

No request errors, timeouts, truncation, schema failures or invalid IDs occurred. Semantic failures above are model-output failures, not API failures. The original unsupported generation prompt does not define explicit abstention; that stress test intentionally preserves it. The LTA synthesis failure occurred even with a fixed complete context containing the highway restriction.

Inference used a verified local model file, --offline, and only loopback client requests. No remote inference provider was configured; sampled Granite connections showed no nonloopback destinations. This is successful local/offline-configured inference, not firewall-enforced proof that network egress is impossible. Runtime logs note the deprecated --no-webui alias; the UI remained disabled.

## E. Integrity and cleanup

All **97 pre-existing files** matched the saved baseline before, during, after the runner, and during final verification. No original application, benchmark result, notebook, launcher or modification script was imported or executed. Only hashes were read outside the experiment for integrity checks.

Both pre-existing Ollama processes retained their original PID/start-time identities. Read-only health checks returned: `{"ollama_version": {"http_status": 200}, "existing_gradio": {"http_status": 200}}`. No Qwen model inference was invoked; availability checks are not a new end-to-end answer-quality test.

Only the experiment-owned Granite Popen server was terminated; no process-name or port-based termination was used. Final Granite port closed: **True**. Model, binaries, caches, temporary files, logs and outputs remain under granite_experiment. Earlier preparation reports/results are preserved as previous-* files in this run.

## F. Readiness and next step

**Not ready to integrate as a drop-in replacement.** The Windows CPU runtime, model loading, embedded template, HTTP adapter and JSON schema are compatible. The unchanged two-stage prompts fail support gating, condition preservation and grounded synthesis.

Recommended next work, subject to separate authorization: isolate the repeated semantic failures, define explicit acceptance criteria for unsupported capabilities and numerical conditions, then evaluate any proposed prompt/model changes with frozen evidence. Retest raw outputs before considering a Phase 2 integration. Preserve the working Qwen application throughout. No prompt optimization or Phase 2 implementation was performed here.

## Artifact index

- `runs/20261115T130256Z-f3b07d5e/results.json`: full requests, responses, settings, timing and resources.
- `runs/20261115T130256Z-f3b07d5e/RAW_OUTPUTS.md`: all 34 raw outputs, separately labeled automated checks.
- `runs/20261115T130256Z-f3b07d5e/semantic_review.json`: evidence-based review of every repeated case.
- `runs/20261115T130256Z-f3b07d5e/summary.json`: actual aggregate metrics.
- `runs/20261115T130256Z-f3b07d5e/final_integrity.json`: baseline, process identity and availability checks.
- `runs/20261115T130256Z-f3b07d5e/runtime_observation.json`: listener, CPU backend and template confirmation.
- `artifact-verification-*/`: verified artifact checksums, GGUF metadata and runtime help/version.
