# Architecture conformance - Checkpoints1/2

Source of truth: active rag_chatbot.ipynb, inspected as JSON/AST only. Its required code was copied into pipeline_core.py. Only the new standalone copy is executed; no original notebook, launcher or historical rewrite script is imported/executed.

```mermaid
flowchart TD
  PDF[Same read-only PDF] --> EX[Original PyMuPDF extraction]
  EX --> OLD[95 legacy chunks for identity initialization]
  EX --> P[179 active paragraph units]
  P --> V[MiniLM normalized NumPy vectors]
  P --> B[BM25]
  Q[Question and history] --> N[Original routing/normalization]
  N --> R[RRF k=60]
  V --> R
  B --> R
  R --> CE[Cross-encoder reranking]
  CE --> E[Up to 5 units / 5000 characters]
  E --> S[Granite selection or original overview bypass]
  S --> G[Granite generation]
  G --> C[Original NLI/source repair and Python citations]
  C --> UI[Separate Granite UI]
```

## Source mapping

| Function | Original cell:line | New core line | Parity |
|---|---|---:|---|
| extract_page_blocks | 2:2 | 41 | exact function AST |
| create_manual_chunks_v3 | 2:46 | 85 | exact function AST |
| section_aliases | 3:51 | 184 | exact function AST |
| query_section | 3:64 | 197 | exact function AST |
| is_feature_overview | 3:72 | 205 | exact function AST |
| is_pure_feature_question | 3:77 | 210 | exact function AST |
| search_manual | 4:31 | 253 | exact function AST |
| prepare_evidence | 4:83 | 305 | exact function AST |
| message_text | 5:8 | 318 | exact function AST |
| conversational_reply | 5:15 | 325 | exact function AST |
| resolve_question | 5:32 | 342 | exact function AST |
| out_of_scope | 5:56 | 366 | exact function AST |
| source_evidence | 5:60 | 370 | exact function AST |
| generate_local | 5:73 | 383 | dedicated transport replacement |
| measurement_values | 5:93 | 387 | exact function AST |
| recover_conditional_support | 5:98 | 392 | exact function AST |
| validate_synthesis | 5:125 | 419 | exact function AST |
| answer_manual | 5:290 | 584 | same AST except backend-unavailable text |
| clear_answer_cache | 5:408 | 702 | exact function AST |
| toyota_chat_backend | 5:412 | 706 | exact function AST |

18 of 20 function ASTs match exactly; generate_local is replaced with a dedicated adapter and answer_manual changes only Start-Ollama error text in the new copy. Original initialization/extraction/index/search source blocks from cells2-4 occur byte-for-byte in pipeline_core.py. Full hashes are in provenance/source_manifest.json and checkpoint outputs.

## Actual retrieval and verification contract

30 pages; 95 legacy chunks retained for initialization/identity; **179 active paragraph units** with vector shape [179, 384]. search_manual uses unit_vectors/unit_bm25, not the old chunk matrix.

Preserved: all-MiniLM-L6-v2; normalized NumPy dot products; BM25 regex tokens; full-rank RRF denominator60+rank; original section filtering; 12 cross-encoder candidates; ms-marco-MiniLM-L-6-v2 batch8; max-score-minus3 cutoff; >90% token duplicate rule; top5/5000-character budget; overview-introduction injection; retrieval LRU128.

Preserved verification: original nli-MiniLM2-L6-H768 weights/policy, 512-token inputs, thresholds, direct-source acceptance, numerical/condition repairs, source fallbacks, responsibility/restriction additions, support-page tracking and citations. No verifier redesign or threshold tuning. PyTorch preprocessing stays four threads; the LLM uses six.

## Declared differences

| Difference | Scope |
|---|---|
| Provider/startup | Verified standalone llama.cpp lifecycle and /v1/chat/completions replace Ollama model checks/chat/warm-up; Granite has no Ollama dependency. |
| Telemetry | llama_calls/inference_calls and normalized llama.cpp token/timing fields; absent API load timing remains null, startup recorded separately. |
| Prompt B | Explicit secondary mode copied exactly from frozen Phase1B B. A retains active original literals; no extraction mode. |
| Cache identity | Original LRU/query behavior; provider/runtime/mode/prompt identity partitions A/B answer caches. Retrieval cache remains shared/model-independent. |
| Local model paths | Independent byte-verified copies of existing three model caches, same IDs/revisions. No downloads or original-cache writes. |
| Observability | Transparent delegates capture rerank inputs/scores, evidence, raw/final answers and verifier edits; prediction values returned unchanged. Added overhead must be accounted for in future timings. |
| UI | New labeled Blocks UI/port; existing floating UI untouched. UI constructs; live browser/session checks pending. |
| Errors | New copy names the isolated Granite server in the unavailable-backend message. |

## Behavioral evidence and limits

9/9 historical retrieval cases match resolved queries and ordered page/text evidence exactly. 5/5 recorded Qwen verifier replays match complete final results exactly. These replay existing response data and perform no Qwen inference. Six small real Granite smoke cases exercise the full standalone pipeline.

These checks establish active-source conformance and selected recorded behaviors. Live Qwen in-memory state/caches were not inspected; all possible query/runtime states are not proven equivalent. No full benchmark or model ranking has been run.
