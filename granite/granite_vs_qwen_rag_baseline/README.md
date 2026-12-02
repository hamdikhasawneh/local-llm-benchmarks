# IBM Granite 4.0 Micro - standalone RAG baseline

Checkpoints1/2 are complete. Full comparison is gated for architecture review. Start with ARCHITECTURE.md, COMPARISON_REPORT.md, CHECKPOINTS.json and INTEGRITY_REPORT.json. This is an experimental baseline, not production-ready.

All new code, logs, diagnostic results, temporary files and caches remain here. The PDF and previously verified Granite GGUF/runtime are read-only shared inputs. Three retrieval/NLI model caches were independently copied and byte-verified, with identical IDs and snapshot revisions. No downloads, package changes, original-notebook execution or original-service restart.

## Commands
Run PowerShell from this directory using the existing interpreter:

```powershell
$pythonExe = 'python'
# One full pipeline question; owns/stops only its newly started Granite server:
& $pythonExe -B rag_pipeline.py --manage-runtime --mode A --question 'What does Traffic Jam Assist do?'
# Separate experimental UI plus its owned inference server, when ready to launch:
& $pythonExe -B app.py --manage-runtime
# Alternatively run server and UI in separate terminals:
& $pythonExe -B runtime_server.py --serve
& $pythonExe -B app.py
# Architecture/replay/small smoke checks, NOT the full comparison:
& $pythonExe -B check_checkpoints.py --granite-smoke
```

Inference: http://127.0.0.1:18082. New UI: http://127.0.0.1:7861. Original Qwen UI remains http://127.0.0.1:7860. The new UI opens no browser automatically. Ctrl+C closes the launched application/runtime; process cleanup targets only the Popen process it owns. Occupied ports cause an error, never termination of an existing owner.

## Modules
- pipeline_core.py: active extraction, corpus construction, retrieval, routing, verification and citations copied from the notebook. Provenance and exact function/cell hashes are under provenance/.
- rag_pipeline.py: standalone loading, A/B cache partition, diagnostic observers and question CLI.
- granite_adapter.py: llama.cpp HTTP transport, original effective stage limits/schema, token/timing telemetry. No Ollama endpoint/client is used for Granite.
- runtime_server.py: hash-verified standalone CPU runtime lifecycle: six generation/batch threads, context4096, batch/ubatch128, one slot, zero GPU layers, embedded template.
- prompts/: A exact original selector/generator values; B exact frozen Phase1B grounding values. No three-call extraction mode.
- app.py: separate labeled Gradio UI with history, prompt modes, reset and cancellation. It constructs successfully; live browser/session checks are pending Checkpoint3.

The active corpus is 179 paragraph units, not the legacy95 chunks retained for identity initialization. MiniLM embeddings, BM25, RRF, reranker, five-unit/5000-character limits, special routing, NLI/source repairs and Python-owned citations match the active source. The legacy OLLAMA_OPTIONS variable is retained only for the copied cache-settings expression; the core has no active Ollama URL/model/API.

## Caches and diagnostics
A/B answer caches are separated by provider/runtime/prompt identity. The original LRU/query identities are preserved; retrieval cache is shared across modes as model-independent data. Default caching preserves normal behavior. ask(cache_policy='clear_all') clears only standalone caches for controlled tests. It never clears production-Qwen caches.

Each ask saves a unique results/question-*.json with requests/responses, retrieved units, candidate rerank inputs/scores/order, selected IDs, raw draft, verified answer, verifier modifications/rejections, citations and per-stage timings. Verifier records preserve actual used-evidence order. effective_source_ids is a derived list in retrieval order; original selector order is in metrics.selection.source_ids. Cached replies have no fresh raw generation and are explicitly marked cache_result_only.

Runtime logs: results/runtime-*/inference.*.log. UI application logs: logs/application-*.log. All environments/cache paths are process-local. Absent API model-load telemetry is null, not a fabricated zero. Initialization and server startup are separate from answer timing.

The inherited verified status is not independent factual correctness. Score raw and final answers separately. Diagnostic observers return original prediction values unchanged but add some overhead; match or disclose it in any later timing comparison.

No package installation command is required. Installed versions and copied-model identities are recorded in provenance/. Architecture checks match nine historical ordered retrieval outputs and five recorded verifier results. This does not inspect live Qwen in-memory caches or prove every possible query/runtime state.

No full benchmark command is provided yet. Checkpoints3-5 and the production-Qwen diagnostics/cache strategy need review first; see benchmark/README.md. No claim is made that either system performs better.
