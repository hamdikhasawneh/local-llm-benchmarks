# Single-pass generative RAG

Run this isolated Gradio experiment in PowerShell with the existing Ollama service running and the five original PDFs and local model snapshots in place.

```powershell
Set-Location '<project-root>\multi_manual_qwen\experiments\single_pass_generative_rag'
& "python" -B .\app.py --port 7869
```

Open http://127.0.0.1:7869 and select **Ask Vehicle Assistant**. Use another free loopback port if needed. Ctrl+C stops this instance.

## Architecture

```mermaid
flowchart LR
    R["Context, routing, hybrid retrieval and reranking"]
    R --> A["v4: Qwen selects verbatim evidence"]
    A --> AV["Extractive alignment and formatting"]
    R --> B["Adaptive: Qwen selects evidence"]
    B --> BD["Direct: extractive alignment"]
    B --> BS["Other intents: second Qwen synthesis call"]
    BS --> BV["Synthesis claim checks and citations"]
    R --> C["Single-pass: Qwen generates cited claims"]
    C --> CV["Source checks and deterministic citations"]
```

The experiment retains v4 ingestion, routing, embeddings, hybrid retrieval, and reranking. Whole evidence passages go directly to Qwen. Comparison evidence is interleaved by vehicle within the context budget. Generated claims carry source IDs, and Python maps accepted IDs to manual names and PDF pages. The validator checks citation IDs, routed document scope, numeric strings, and some unsupported negations. Those checks cannot establish entailment, component alignment, or completeness. Failure uses an explicit partial answer or abstention with no second Qwen call.

## Why investigate one call

The adaptive implementation first selects evidence and then calls a synthesis prompt for non-direct intents. That branch still calls synthesis after extractive screening and can discard details found by the selector. The previous 30-question evaluation reports 30 versus 47 Qwen calls, 2.87 versus 6.35 seconds median, and 5.65 versus 30.11 seconds P90 for v4 and adaptive respectively. These timings are historical.

The adaptive evaluation identified retrieval or topic selection problems when an unrelated passage displaced requested evidence, and context failures on follow-ups. Generation added claims of exclusivity, feature absence and purpose that the passages did not establish, and sometimes substituted a settings procedure for the operating-conditions question. Verification accepted several correctly resolved but unsupported citations and could also discard relevant details. Those observations do not isolate model capability.

## Paired development diagnostic

```powershell
& "python" -B .\paired_diagnostic.py
```

Each run creates a new JSONL record. Conditions use the same prompt, model and output settings and alternate execution order. The records retain retrieved and curated passages, PDF-page cross-checks, raw model output, displayed answers and citations, latency, token usage, rejected claims and abstentions. Development questions may overlap prior experiments. They are excluded from any independent benchmark.
