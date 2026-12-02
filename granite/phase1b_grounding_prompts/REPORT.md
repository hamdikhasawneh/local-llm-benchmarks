# Phase 1B - Granite grounding and accuracy comparison

**Recommendation: do not start Phase 2 integration.** The tested grounding prompts correct some raw answer failures, but neither B nor C meets the zero-error acceptance gates. Evaluate another candidate model, or run a separately authorized regression-only prompt ablation followed by a fresh holdout before considering integration.

## 1. Scope, isolation and reproducibility

Completed run `20261115T132614Z-bb75c8b6`: **137 new requests** plus **34 unchanged historical Phase 1 records**. All new files, logs, temporary data, caches and results are inside granite_experiment/phase1b. No download, installation, global environment/PATH/registry change, notebook execution, Qwen inference, NLI repair or Phase 2 work occurred.

Reused dense IBM `granite-4.0-micro-Q4_K_M.gguf`, revision `ec48475f0c811d812fbfb61975717a9c36eeb652`, SHA-256 `97c417dcc0534b0737c74016fb2af083cb17c3b51eaac621192d23961b7024eb`. Reused official CPU runtime `llama-b12413-bin-win-cpu-x64.zip`, commit `dd099a6bf30c50627f6ae18915fbb687539a704d`, archive SHA-256 `4d2e557f15ecdde59ff1be87f7cd208e43075abde93de29d61e7bbd7cb78004c`. Both were rehashed before execution; extracted runtime files were checked against the existing verified manifest.

CPU runtime settings: 6 generation/batch threads; context 4096; batch/ubatch 128/128; one slot; zero GPU layers; 127.0.0.1:18081; temperature 0; seed 0; nonstreaming; prompt caching disabled. Output caps: selection 200, generation 320, extraction 1024. Request read timeout 120s. The embedded Granite template is used via --jinja without override.

## 2. Frozen configurations and evaluation method

- **A:** exact Phase 1 system prompts. Regression outputs are reused, not rerun. New holdout questions use original prompts on the same fixed evidence as B/C.
- **B:** explicit evidence-only answers, threshold/comparison/unit preservation, complete restrictions, three-way evidence distinction and evidence-limited abstention; no unstated causes/recovery.
- **C:** B-style downstream grounding with a separate extraction call. Source quotes, fact kinds and IDs are supplied as a fallible draft alongside unchanged original evidence. Drafts are not repaired or filtered. Holdout C shares extraction across selection/generation: three calls per question versus two for A/B.

Prompts were frozen before holdout authorship. Fifteen new questions, support labels, required facts, prohibited claims, numerical requirements and source expectations were then frozen before any holdout inference. Final SHA-256 checks confirmed no retuning or expected-answer edits. Prompt JSON and freeze manifests provide exact versions.

Selection and generation are separate fixed-context tests: final generation does not depend on selector decisions. This isolates failures and does not simulate the complete deployed pipeline. Holdout contexts contain the same original passage text and page/ID labels across A/B/C; section titles are not always included as in some original regression fixtures. No context-format ablation was performed.

Semantic evaluation is assistant inspection against source evidence, independent of schema/provenance checks. It is not blinded external human adjudication. Every new response has a content-hash-matched review. Partial/ambiguous responses do not count as strict passes. Unsupported-claim flags identify clear unestablished assertions; omissions, false refusals and uncertainty are reported separately. Later review batches may refine an earlier draft interpretation; every earlier annotation remains preserved, and no prompt or expected answer is changed.

Regression A has three historical warm repetitions; B/C have one new pass. Quality tables count unique regression tasks, not repeated outputs as independent examples. Holdouts have one deterministic pass with balanced rotating A/B/C order. These are new questions over overlapping familiar evidence, not unseen documents. No general-accuracy or statistical-significance claim is justified.

## 3. Regression results

| Config | Strict selectors | Correct support booleans | Strict answers | Median full task s |
|---|---:|---:|---:|---:|
| A | 2/5 | 4/5 | 1/5 | 9.36 |
| B | 1/5 | 4/5 | 3/5 | 13.40 |
| C | 2/5 | 3/5 | 1/5 | 30.14 |

B corrected the direct accelerator generation and accelerator follow-up: the approximate 6 mph (10 km/h) or-more cancellation condition is preserved, and invented automatic TJA recovery/purpose is removed. However, B still misses the broad LTA highway-only restriction, invents LTA failure conditions, and changes or more to or less in a selector rationale. Both B/C still add unsupported toll-payment negatives after starting with an abstention. C improves the broad LTA selection IDs but does not reliably preserve the restriction in final generation; it also creates false refusals on answerable questions.

## 4. Holdout results

| Config | Strict selectors | Correct support booleans | Strict answers | Complete selector JSON/IDs |
|---|---:|---:|---:|---:|
| A | 7/15 | 11/15 | 4/15 | 15/15 |
| B | 10/15 | 12/15 | 10/15 | 15/15 |
| C | 6/15 | 7/15 | 11/15 | 15/15 |

Examples of transfer to new questions: B gives the lane-width range without added advice, B/C limit the stabilizer condition to equipped vehicles, and B/C appropriately abstain on the unstated traffic-light recognition capability. C correctly answers some road-use and cruise-control restrictions and avoids an unsupported cancellation exclusion in the steering-override answer.

Important remaining failures: the unstated why-cancellation question elicits invented purposes or circular explanations rather than proper abstention; several selectors conflate a supported negative answer with not-established evidence; C reverses not-unlocked into must-be-unlocked in the stabilizer selector rationale. That stabilizer failure is a source-negation error despite an exact source quote and valid JSON.

Strict source coverage is evaluated against frozen expectations as well as passage meaning. For example, H06 expects page14 with the explicit no-cruise/no-operation statement; selecting only page15 with the positive prerequisite is recorded as partial source coverage, separately from a correct support decision. Read per-case notes rather than interpreting strict counts as an absolute universal accuracy score.

## 5. Extraction, schema and hallucination findings

New transport/schema error records: **0**. C extraction statuses: `{'not_established': 25}`. Exact copied source quotes: **94/99**; whitespace-normalized matches: **94/99**. Valid IDs alone do not establish correct attribution. At least one C quote is assigned to the wrong source, and some multi-bullet quotes alter separators/casing.

C frequently copies true facts but labels explicitly answerable questions not_established. It can also extract an irrelevant driving-assist-switch condition for a brake or emergency-flasher question. Downstream selection sometimes recovers by using the original passage, but final generation sometimes follows the misleading extraction. Therefore, exact span copying did not guarantee relevance, correct support classification or correct downstream reasoning.

| Split/config | Critical condition errors | Unsupported claims | Invented recovery | Essential omissions | False refusals | Hallucination-tagged tasks | All quality gates met |
|---|---:|---:|---:|---:|---:|---:|---|
| regression_A | 2 | 2 | 1 | 2 | 0 | 6 | False |
| regression_B | 3 | 2 | 0 | 2 | 0 | 5 | False |
| regression_C | 0 | 2 | 0 | 1 | 4 | 3 | False |
| holdout_A | 1 | 10 | 1 | 7 | 0 | 13 | False |
| holdout_B | 1 | 3 | 0 | 6 | 2 | 4 | False |
| holdout_C | 1 | 1 | 0 | 3 | 8 | 4 | False |

Issue counts are per unique selector/generation task and can overlap. Critical errors include direct operator/negation reversals and invalid operating-condition assertions; per-case notes identify whether the error is in a hidden selector rationale or a final answer. Extraction-stage reviews are separate. False refusals are not counted as hallucinated positive capabilities. Style-only repetition is not treated as factual error.

The original production verifier was deliberately not run. These are raw outputs, not a prediction that the existing verifier would accept or repair every error. No change was made to that verifier or its thresholds.

## 6. Performance and resource measurements

Primary cost comparison: median per-holdout-question sum of selection+generation for A/B, or extraction+selection+generation for C. This includes C extraction, but excludes retrieval, NLI, UI and request-queue time.

| Config | Median total s/question | Observed min-max s/question | Median extraction s | Prompt/output tokens | Weighted decode tok/s | Peak sampled RSS GiB | Median machine CPU % |
|---|---:|---|---:|---|---:|---:|---:|
| A | 26.41 | 13.13-54.96 | unavailable | 15459/1898 | 13.25 | 6.49 | 71.59 |
| B | 31.32 | 17.38-41.09 | unavailable | 18774/2379 | 14.14 | 6.39 | 73.02 |
| C | 55.38 | 30.99-205.95 | 15.96 | 34945/5495 | 11.79 | 6.49 | 72.26 |

Observed holdout median cost ratios versus A: B **1.19x**, C **2.10x**. This is a descriptive one-pass workload comparison, not a statistical significance claim. C has a separately measured additional extraction call and token budget; its extra cost did not produce acceptance-gate compliance.

Large fluctuations are retained, including the approximately 115-second stabilizer extraction. The cause of these fluctuations was not established. A/B/C share one persistent server with growing/reused allocations, so per-configuration RSS is the footprint observed during those calls, not an independently measured minimum model-memory requirement or proof that one prompt alone caused the allocation difference.

RSS/CPU sampling targets 250ms, misses short peaks and the initial CPU interval, and can double-count shared pages. Existing background workloads were left untouched. Token counts use the same Granite tokenizer across this study; no Qwen token comparison is made. Regression A performance is historical, so new holdout timings are the primary comparison. No filesystem-cache flush or controlled cold-boot measurement was performed.

Observed nonloopback Granite connections: 0; resource sampling errors: 0. Inference used a local verified GGUF and --offline with loopback-only requests. This is not firewall-enforced proof that all possible network egress was blocked.

## 7. Explicit answers

1. **Did prompt engineering correct the Phase1 factual errors?** Partly. B corrected the two accelerator generation examples and removed the invented TJA restart. It did not eliminate unsupported categorical negatives, missing broad LTA restrictions, or new selector errors.
2. **Most reliable evidence selection?** In this holdout, **B** had the most strict selector passes; support-boolean counts are shown separately. No configuration met the full selection/grounding gates, and C introduced dangerous rationale reversals despite valid source IDs.
3. **Most accurate answers?** In this holdout, **C** had the most strict generation passes. Regression and holdout counts remain separate; there is no claim of general model accuracy.
4. **Did improvements generalize?** Some narrow numerical, equipment-qualified and unsupported-capability answers improved on new questions. The improvements did not generalize reliably across the whole holdout or satisfy the zero-error gates.
5. **Latency cost?** Holdout medians were A 26.41s, B 31.32s and C 55.38s per paired question, including extraction for C. See variability and measurement limitations above.
6. **Ready for Phase2 or another model?** Not ready for integration under the requested gates. Evaluating another candidate is justified. If Granite is retained, any new prompt ablation should use regression data for tuning and a fresh untouched holdout for acceptance; do not relabel this already-observed holdout as unseen.

## 8. Preservation and cleanup

Before execution: 97 original files and 124 Phase1 files checked. Final verification: 97 originals and 124 Phase1 files; unchanged=True; unexpected new Phase1 files outside phase1b=[].

Service availability after testing: `{"ollama": 200, "gradio": 200}`. Original Ollama process identities: `[{"pid": 20588, "name": "ollama app.exe", "same_process": true}, {"pid": 23936, "name": "ollama.exe", "same_process": true}]`. Only the Popen Granite server started by this experiment was stopped; final experiment port closed=True. No Qwen inference or new end-to-end chatbot-quality check was performed.

## 9. Deliverables

- `prompts/`, `prompt_freeze.json`, `evaluation_freeze.json`: exact frozen configurations and chronology.
- `test_cases.json`, `holdout_cases.json`: fixed questions, evidence and predeclared expectations.
- `results.json`, immutable `runs/*/row-*.json`: full model requests/responses, timings and raw resource samples.
- `RAW_OUTPUTS.md`: all historical/new raw outputs, without repair.
- `semantic_evaluations.json`, `review-*.json`: per-case evidence-based assessments; earlier draft interpretations preserved.
- `COMPARISON.md`, `summary.json`: split-by-split quality and actual cost comparison.
- `final_integrity.json`: original-project/Phase1 hashes, service availability and owned-process cleanup.

**No Phase2 implementation was performed. The working Qwen/Ollama RAG application and all completed Phase1 files remain unchanged.**
