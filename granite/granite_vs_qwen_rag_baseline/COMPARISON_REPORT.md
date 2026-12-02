# Independent Granite RAG - checkpoint implementation results

**Checkpoints1 and2 complete. Full benchmark not launched; architecture review gate remains in place.**

## Implemented architecture

New project: granite_experiment/granite_rag_baseline. The active notebook supplies the copied extraction, paragraph retrieval, routing, verification and citation logic. rag_pipeline.py adds a standalone facade/diagnostics; granite_adapter.py provides llama.cpp inference; app.py provides the separate UI. Older backend source files were not used as authority.

Actual index: **30 pages, 179 active paragraph units, 384 dimensions**. The 95 legacy chunks are initialization metadata, not a substituted retrieval pipeline.

## Conformance

| Check | Result |
|---|---|
| Source | 18 exact function ASTs; one transport replacement; one error-text-only difference |
| Initialization | Original cells2-4 copied exactly |
| Recorded retrieval | 9/9 exact resolved-query and ordered page/text matches |
| Recorded verifier replay | 5/5 exact final-result matches, no Qwen inference |
| Prompts | A original and B frozen grounding values checked in actual requests |
| Cache | Repeat B answer matched, cache_hit=true, zero inference |
| UI | Constructs successfully; not launched/session-tested |

## Standalone Granite smoke tests

| Case | Mode | Pipeline status | PDF pages | Model calls |
|---|---|---|---|---:|
| greeting | A | conversation | [] | 0 |
| overview | A | verified | [25, 26] | 1 |
| brake | A | verified | [23] | 2 |
| followup | A | verified | [28] | 2 |
| grounding_followup | B | verified | [28] | 2 |
| unsupported | A | insufficient_evidence | [] | 2 |

Functionality checks are not comparative accuracy/performance scores. In the A-mode accelerator follow-up, the raw model invented below-threshold recovery; the unchanged verifier removed it and restored the source rule. The unsupported-capability draft was rejected. Incorrect raw output is not counted as correct because verification repairs/rejects it. Full evidence, rerank scores, raw requests/responses, verifier changes/rejections, citations and timings are saved.

## Fairness decisions before the full comparison

1. The inspected live Qwen UI callback exposes final replies rather than all raw/stage diagnostics. Do not silently label a newly instrumented Qwen copy as the running production application. Decide whether to use production-UI results as an anchor plus a separately labeled source-equivalent Qwen replica for controlled metrics, or an approved existing read-only diagnostic interface.
2. Establish consistent warm-up/cache policies without restarting or mutating the original app. Do not append artificial query text to defeat caches. Cached answers are separate and have no new raw-model sample.
3. Match timing boundaries and account for diagnostic overhead: backend, model API, UI processing and HTTP end-to-end times are different.
4. Use identical frozen retrieved evidence for independent raw inference comparisons. Preserve overview selection bypass, conditional recovery and verifier rewriting in full-pipeline comparisons.
5. Keep mode A primary and mode B a separate intervention. Freeze final questions, expected facts/conditions/units, forbidden claims, sources and rubric before running. Phase1B holdouts are already observed data; additional unseen questions must remain untouched by prompt tuning.
6. Run inference sequentially with recorded background conditions, startup separate from warm requests, actual weights/revisions and runtime-prefix-cache policy. Qwen/Ollama versus Granite/llama.cpp differences combine model and runtime effects; this design cannot assign causality solely to the model.

Source parity and replay establish an architecture baseline, not a completed fair live-service comparison. These checkpoints do not demonstrate that either system performs better.

## Checkpoint status

- Checkpoint1 complete: protection, source inspection and architecture mapped.
- Checkpoint2 complete: real standalone retrieval/selection/generation/NLI/citations exercised locally.
- Checkpoint3: UI implemented/constructed; live launch, reset/session and browser checks deferred.
- Checkpoint4: benchmark design documented; harness/final unseen set deferred for review.
- Checkpoint5: not run; no full comparison launched automatically.

## Integrity

All 97 originals, 303 prior experiment files, the PDF and 43 original model-cache files retain their hashes. Original Ollama process identities are unchanged; Ollama/Gradio returned HTTP200. Only the owned Granite server was stopped; its port is closed. See INTEGRITY_REPORT.json.

ARCHITECTURE.md maps functions and differences. Actual checkpoint results: results\checkpoints-20261115T143157Z-55272f\results.json.
