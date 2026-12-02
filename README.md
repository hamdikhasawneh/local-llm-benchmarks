# Local LLM Benchmarks

CPU-only evaluation of small language models and local inference backends for grounded question answering over vehicle manuals. It compares IBM Granite 4.0 Micro with Qwen2.5 3B, llama.cpp with Ollama and Hugging Face Transformers, and CPU with an integrated-GPU (Vulkan) path. It also tests prompt formats and generation strategies. Successful and unsuccessful experiments are both reported, with their measured results.

---

## Problem statement

The RAG assistant had to run on an ordinary business laptop with no discrete GPU and no cloud access. That constrains model size and inference speed. A 3-4B model on CPU can answer in seconds, but small models are prone to reversing conditions, inventing capabilities and dropping qualifiers. The question was which model, runtime and generation strategy give grounded answers at acceptable latency on this hardware, and what the trade-offs are.

## Technical objectives

- Verify that candidate models run correctly on the CPU runtime: template, schema compliance, determinism.
- Measure grounding quality on fixed evidence with frozen, pre-written keys, separately for evidence selection and answer generation.
- Measure latency, token throughput and memory under recorded conditions.
- Compare inference backends for the same model, and test whether the integrated GPU helps.
- Test whether prompting or output-format changes make single-pass generation reliable enough.

## Hardware and software environment

| Item | Value (verified on the test machine) |
|---|---|
| OS | Windows 11 Enterprise, x64 |
| CPU | Intel Core i7-1185G7 @ 3.00 GHz: 4 physical cores, 8 logical threads |
| RAM | 31.7 GB |
| GPU | Intel Iris Xe (integrated); used only in the Vulkan experiment |
| Inference | CPU-only unless stated otherwise |
| Python | 3.14 |
| Ollama | 0.40.x (0.40.16 at the time of the GPU experiment) |
| llama.cpp | official Windows CPU build b12413 (commit `dd099a6bf`) |

## Key concepts

| Term | Meaning in this project |
|---|---|
| Language model | The trained weights, for example `Qwen2.5-3B-Instruct` or `granite-4.0-micro` |
| Inference backend (runtime) | The software that executes a model: llama.cpp, Ollama (which embeds llama.cpp) or Hugging Face Transformers on PyTorch |
| Hugging Face Hub | The repository from which model files are downloaded (pinned revisions here) |
| Hugging Face Transformers | A Python library that loads the model into PyTorch and generates text; here on CPU with bfloat16 weights |
| Ollama | A local model server that runs quantized GGUF models through llama.cpp behind an HTTP API |
| PyTorch | The tensor library that Transformers uses for CPU computation |
| Quantization | Storing weights at lower precision (for example Q4_K_M, about 4.5 bits per weight) to reduce memory and speed up CPU inference, at some cost in fidelity |

The same model (Qwen2.5 3B) was run as a Q4_K_M GGUF through Ollama and as bfloat16 safetensors through Transformers. Those are **different weights and runtimes**, so their outputs and speeds are not expected to match.

---

## Methodology

- **Fixed evidence.** Selection and generation are tested on frozen, pre-retrieved passages, so model behaviour is isolated from retrieval.
- **Frozen keys.** Questions, required facts, prohibited claims and expected sources are written and hashed before inference. Prompts are never tuned afterwards.
- **Semantic review.** Outputs are inspected against the source passages, with strict and partial passes reported separately. Automated keyword checks are reported but never trusted alone; one Granite answer passed them while reversing a rule. There is no blinded external review.
- **Recorded conditions.** Threads, context size, batch size, temperature 0 and seed are recorded. Warm-up and model load are separated from warm timings. Process-tree RSS and CPU are sampled every 250 ms.
- **Honest comparisons.** Unequal conditions (prefix caching, warm state, question order) are stated explicitly. Small samples are not treated as general accuracy.

## Repository structure

```text
local-llm-benchmarks/
├── granite/
│   ├── phase1_compatibility/        # runtime + template + schema checks; latency/RSS per case
│   ├── phase1b_grounding_prompts/   # prompts A/B/C, frozen 15-question holdout
│   └── granite_vs_qwen_rag_baseline/ # matched 12-question Qwen vs Granite comparison, UI tests
├── ollama/
│   └── intel_iris_xe_vulkan/        # CPU vs integrated-GPU (Vulkan) on the same prompts
├── huggingface/
│   └── transformers_cpu_generation/ # local Transformers generation harness
├── qwen/
│   ├── single_pass_generation/      # one-call cited generation; paired diagnostic
│   ├── prompt_only_generation/      # prompt A/B on frozen evidence
│   ├── generation_output_formats/   # claim schema vs plain text vs simple JSON
│   └── prepared_evidence_generation/ # generation from curated evidence
└── requirements.txt
```

**What is executable.** Granite phase 1 and 1B scripts need the official llama.cpp CPU build and the GGUF model (`artifacts.lock.json` records exact URLs, sizes and SHA-256 hashes; `setup_artifacts.py` verifies them). The Qwen and Transformers experiments run inside the five-manual pipeline. Their `pipeline.py` files are the experiment-specific variants, and they import the shared modules from the v4 engine in [advanced-rag-engine](https://github.com/hamdikhasawneh/advanced-rag-engine) (`versions/v4`). They are published as a record of the experiments, not as standalone packages. Raw model outputs and run directories are not published, because they quote the manuals at length.

## Installation

```powershell
git clone https://github.com/hamdikhasawneh/local-llm-benchmarks.git
cd local-llm-benchmarks
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Granite: download the artifacts listed in granite/phase1_compatibility/artifacts.lock.json, then
python granite\phase1_compatibility\setup_artifacts.py    # verifies hashes before use
# Qwen via Ollama:
ollama pull qwen2.5:3b
```

## Usage

Each experiment folder has a README or report that describes its runner and outputs, for example `granite/phase1b_grounding_prompts/README.md` and `qwen/single_pass_generation/README.md`. Launch commands in historical READMEs refer to the original workspace layout (shown as `<project-root>`).

---

## Measured results

All results come from the reports in this repository. Every table describes a different setup and question set; they are not comparable with each other.

### Granite 4.0 Micro (Q4_K_M, llama.cpp CPU, 6 threads, context 4096)

Phase 1: compatibility ([report](granite/phase1_compatibility/REPORT.md)). 34 requests, 0 transport, schema or source-ID errors.

| Measure | Value |
|---|---|
| Process launch to healthy endpoint | 2.62 s |
| Warm peak process-tree RSS | 4.03 GiB |
| Decode throughput (warm cases) | 11.1 to 14.9 tokens/s |
| Median wall time per warm case | 0.65 s (trivial) to 20.26 s (long generation) |
| Selector support decisions | 12/15 correct |
| Generation outputs passing semantic review | 3/15 |

Phase 1B: grounding prompts ([report](granite/phase1b_grounding_prompts/REPORT.md)). 15-question frozen holdout.

| Prompt configuration | Strict selectors | Correct support decisions | Strict answers |
|---|---:|---:|---:|
| A: original prompts | 7/15 | 11/15 | 4/15 |
| B: explicit grounding rules | 10/15 | 12/15 | 10/15 |
| C: separate extraction call | 6/15 | 7/15 | 11/15 (with 8 false refusals) |

None of the configurations met the zero-error acceptance gates. Recommendation recorded: do not integrate.

### Qwen2.5 3B vs Granite 4.0 Micro: matched 12-question RAG comparison

([report](granite/granite_vs_qwen_rag_baseline/FINAL_COMPARISON_REPORT.md)). Same retrieval and verifier; models run sequentially on CPU.

| Configuration | Final strict pass | Median response | Mean response | Peak scoped RSS | Decode tokens/s |
|---|---:|---:|---:|---:|---:|
| Qwen2.5 3B (Ollama) | 7/12 | 11.67 s | 13.08 s | 3.76 GiB | 15.9 |
| Granite A | 6/12 | 19.50 s | 21.96 s | 5.13 GiB | 13.8 |
| Granite B | 5/12 | 23.37 s | 25.36 s | 5.36 GiB | 13.8 |

This is an initial 12-question observation, not a statistically significant ranking. Tokenizers differ, so tokens/s is not equal-text throughput. **Why the project moved from Granite to Qwen:** on matched questions Qwen was faster and at least as accurate. Granite showed critical condition reversals (for example, turning a cancellation threshold into an operating condition) that prompt changes reduced but did not eliminate.

### CPU vs integrated GPU (Ollama, Qwen2.5 3B Q4_K_M)

([report](ollama/intel_iris_xe_vulkan/REPORT.md)). 18 timed calls per backend, order reversed between passes.

| Metric | 6-thread CPU | Vulkan iGPU |
|---|---:|---:|
| Total wall time | 138.09 s | 117.08 s |
| Prompt processing (summed) | 47.06 s | 19.36 s |
| Output generation (summed) | 90.58 s | 95.85 s |
| Output tokens/s (weighted) | 16.93 | 14.23 |

The GPU was about 15% faster in aggregate, mostly in prompt processing, but slower per generated token, and it produced support and answer regressions. Decision: keep CPU.

### Single-pass generation with Qwen2.5 3B

([report](qwen/single_pass_generation/DIAGNOSTIC_REPORT.md)). 10 paired questions, normal retrieval vs curated evidence.

| Outcome | Normal retrieval | Curated evidence |
|---|---:|---:|
| Complete answers | 0 | 1 |
| Incorrect or question echoed | 6 | 4 |
| False refusals | 4 | 5 |
| Median response | 12.16 s | 5.49 s |

Prompt changes alone made answers more direct but also made wrong claims sound authoritative ([report](qwen/prompt_only_generation/PROMPT_EXPERIMENT_REPORT.md)). One example assigned a 22 mph parking-assist value to Traffic Jam Assistant, whose documented limit is 40 mph. Conclusion: single-pass generation was not reliable enough. The project moved to model-selected evidence with extractive answers, and later to controlled synthesis (see [advanced-rag-engine](https://github.com/hamdikhasawneh/advanced-rag-engine)).

### Hugging Face Transformers on CPU (Qwen2.5-3B-Instruct, bfloat16)

Measured in the final application (see [automotive-rag-api](https://github.com/hamdikhasawneh/automotive-rag-api)):

| Measurement | Value |
|---|---|
| Model initialization (first use) | about 8 s |
| Additional process memory once loaded | about 6 GB |
| End-to-end Natural request (one composition call) | 124.8 s, 133.1 s and 308.7 s in three measured requests |
| Same request through Ollama (Q4_K_M) | 11.1 s to 33.5 s across the measured requests |
| Drafts accepted by verification | 0 |

The Ollama Q4_K_M model was roughly an order of magnitude faster on this CPU than bfloat16 Transformers. Variation between Transformers runs was large, and laptop power state was not controlled. One request that coincided with system sleep was excluded.

### Other experiments

- **Qwen3 4B variants** (`qwen3:4b` and custom Ollama variants) were tried in the early notebook ([rag-retrieval-experiments](https://github.com/hamdikhasawneh/rag-retrieval-experiments), notebook 01). No measured comparison was saved.
- **Qwen2.5 7B** (Ollama) was evaluated briefly during final development and not adopted. No saved measurement report exists, so no numbers are claimed.
- **Compact evidence selector:** see [rag-retrieval-experiments](https://github.com/hamdikhasawneh/rag-retrieval-experiments).

## Known limitations

- Small samples (5 to 30 questions) with assistant review against keys; no blinded human evaluation and no statistical significance.
- Timing conditions were recorded but not fully controlled (prefix caching, warm state, background load, laptop power state).
- Results are specific to this hardware, these quantizations and these documents.
- Granite artifacts and Qwen weights are not redistributed; experiments need the original artifacts or equivalent pinned downloads.

## Related projects

1. [rag-retrieval-experiments](https://github.com/hamdikhasawneh/rag-retrieval-experiments): foundations (document processing, chunking, hybrid retrieval, reranking)
2. **local-llm-benchmarks** (this repository): research and evaluation of local LLMs and backends
3. [advanced-rag-engine](https://github.com/hamdikhasawneh/advanced-rag-engine): intelligence and optimization
4. [automotive-rag-api](https://github.com/hamdikhasawneh/automotive-rag-api): the final integrated application

Personal portfolio project; not affiliated with or endorsed by any model provider, manufacturer or employer. No open-source license has been granted yet; all rights are reserved by the author.
