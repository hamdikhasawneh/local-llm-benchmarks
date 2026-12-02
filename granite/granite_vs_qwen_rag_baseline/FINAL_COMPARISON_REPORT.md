# Initial Qwen versus Granite comparison

On this 12-question matched, assistant-reviewed sample, the isolated source-equivalent Qwen system had the highest strict final pass count and the lowest observed latency. Qwen passed 7/12, Granite A 6/12, and Granite B 5/12. This is an initial observation, not a statistically significant or general model ranking. The existing production Qwen application was not changed.

Granite is working independently at http://127.0.0.1:7861 . Qwen remains at http://127.0.0.1:7860 . Live Granite tests passed normal/follow-up/unsupported questions, citations, history, reset, A/B switching, unavailable-runtime handling and recovery; displayed API-event responses matched final backend records. Browser visual/DOM testing was not performed. See [UI test report](UI_TEST_REPORT.md) and [launch instructions](benchmark/OPERATIONS.md).

## Matched quality and safety

| Configuration | Raw generation pass | Pre-verifier question outcome | Final strict pass | Partial final | False refusal | Appropriate abstention |
|---|---|---|---|---|---|---|
| Qwen replica | 2/9 | 4/12 | 7/12 | 4 | 1 | 2/2 |
| Granite A | 3/12 | 3/12 | 6/12 | 4 | 0 | 2/2 |
| Granite B | 4/12 | 4/12 | 5/12 | 6 | 0 | 1/2 |

| Configuration | Unsupported raw additions | Unsupported final additions | Raw critical condition errors | Final critical condition errors | Final citation coverage |
|---|---|---|---|---|---|
| Qwen replica | 5 | 0 | 3 | 0 | 9/9 |
| Granite A | 5 | 1 | 5 | 0 | 9/10 |
| Granite B | 2 | 0 | 1 | 1 | 10/11 |

Strict pass requires every frozen required core fact and no unsupported addition, changed number/condition or false refusal. Partial/ambiguous results are shown separately from factual failures. Raw-generation percentages have unequal denominators because Qwen skipped generation on three selector refusals; use the all-question pre-verifier column for a comparable denominator. Assistant review and granular reasons are provided for all 36 included answers. No blinded human evaluation is claimed.

## Measured performance

| Configuration | Median response s | Mean response s | Maximum response s | Peak scoped RSS GiB | Mean scoped machine CPU % | Mean generation decode tokens/s |
|---|---|---|---|---|---|---|
| Qwen replica | 11.67 | 13.08 | 37.74 | 3.76 | 67.3 | 15.9 |
| Granite A | 19.50 | 21.96 | 48.07 | 5.13 | 68.6 | 13.8 |
| Granite B | 23.37 | 25.36 | 46.48 | 5.36 | 69.9 | 13.8 |

All 36 primary answers were answer-cache misses and all retrieved evidence lists exactly matched the frozen reference. Models ran sequentially on CPU. Common response latency is parent-to-worker IPC round trip, not browser UI latency. No HTTP/model errors were recorded in these matched trials. No background UI CPU activity crossed the harness threshold; that is not proof of zero external contention. All matched latency outliers are retained.

RSS/CPU cover the active worker plus provider process tree, not total machine RAM. Shared pages can be double-counted and 250ms sampling can miss peaks. Granite runtime persisted across A/B, so mode-memory differences are not a causal prompt-memory result. Tokenizers differ; tokens/s is not equal-text throughput.

Existing cached measurements were reused only: Qwen n=9, Granite A n=9, Granite B n=2, approximately 1ms median each, with identical final results and zero new inference. These unequal cached samples are not a new head-to-head inference benchmark. No additional repetitions or optional runtime experiments were run after the shortened request.

## Verification findings

| Configuration | Nonpassing drafts made complete/correct | Incorrect/unsupported drafts corrected | Nonpassing drafts rejected | Correct drafts incorrectly rejected | Correct drafts degraded | Nonpassing finals labeled verified | Incorrect claims passing verifier |
|---|---|---|---|---|---|---|---|
| Qwen replica | 3 | 3 | 0 | 0 | 0 | 4 | 0 |
| Granite A | 5 | 4 | 2 | 0 | 2 | 6 | 1 |
| Granite B | 2 | 0 | 0 | 0 | 1 | 7 | 1 |

Post-synthesis verification improves the comparable all-question strict outcomes from 4 to 7 for Qwen, 3 to 6 for Granite A, and 4 to 5 for Granite B. It also degrades correct answers: Granite A loses metric width units and the requested LCA speed; Granite B loses metric width units. The inherited verified label is not proof of correctness: incomplete/unresponsive answers and specific wrong claims pass it. See [raw versus verified](RAW_VS_VERIFIED.md) for stage timings and examples. The shared retrieval architecture was preserved, not ablated, so this does not independently prove retrieval superiority.

## What was completed and what was shortened

The original 54-question full benchmark was stopped at the user's request. Preserve its completed 54 Qwen and 48 Granite A primary rows; Granite B had not started that extended run. Only 12 matched questions are scored here: R01?R09, K04, N19, N28. These cover factual control behavior, thresholds/units, follow-ups, unsupported questions, broad restrictions and phase/equipment conditions. Selection prioritized completed regression reuse plus numerical/phase coverage after some results were already available; this is not an untouched unseen holdout.

The matched set reuses 12 Qwen extended-run records, 11 Granite A extended-run records and 3 Granite B pilot records. Only one missing Granite A and nine missing Granite B answers were then run. No completed case was restarted. Pilot-versus-extended-versus-supplemental reuse, fresh worker warm state, fixed configuration order, elapsed time and runtime prefix-cache differences limit timing/model-only conclusions. No runtime artifact was downloaded or converted. Previously completed Qwen repeats and controlled-raw outputs remain saved but do not inflate the 12-question score.

Unmatched extended records (42 additional Qwen, 37 additional Granite A), non-selected pilot duplicates and the interrupted request are outside the matched denominator. A preserved unmatched Granite A N24 trial took 3439.5 seconds; its cause was not established and it is not silently deleted or used as a matched latency. The interruption record documents the user-requested worker stop rather than a model-quality failure. Native evidence and every preserved trial are indexed in [structured results](BENCHMARK_RESULTS.json).

The Qwen comparison uses an isolated source-equivalent replica, not diagnostics from the production Python process. Only hello/help/thanks were safely observed and matched against the production UI. Manual-answer parity with production was not established because production inference could append to protected logs. The authorized replica fallback was used. Retrieval/reranking/verification code is source-audited and shared; all included retrieval outputs match, but model/runtime and prefix-cache effects remain confounded.

The original 54-question methodology remains preserved in [BENCHMARK_METHODOLOGY.md](BENCHMARK_METHODOLOGY.md); the [shortened-method addendum](benchmark/INITIAL_METHODOLOGY.md) governs this final initial comparison. Questions, gold facts, prompts and rubric were never tuned after the freeze.

## Integrity and recommendation

Final SHA-256 checks passed for all original 97 files, 303 prior experiment files, 41 pre-existing standalone files, the original PDF and all 43 original cached-model files. Ollama, original Gradio and independent Granite UI all returned HTTP 200. Only experiment-owned processes were controlled. See [continuation integrity report](benchmark/INTEGRITY_REPORT.json); the previous checkpoint integrity report was preserved.

Keep the working Qwen application as the production baseline. Granite is functional as a separate experimental chatbot, but this small comparison does not demonstrate an upgrade in final answer quality or speed. The shared verifier's completeness loss and missed errors merit investigation before considering integration. No production integration was performed, and no larger benchmark or further model tests are required to use these initial findings.
