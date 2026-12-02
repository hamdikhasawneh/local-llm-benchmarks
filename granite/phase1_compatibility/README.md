# Granite Phase 1: isolated compatibility environment

Phase 1 execution completed with explicit user approval. See REPORT.md for actual findings. Future reruns still require authorization. All new artifacts stay here. No notebook cell execution, Ollama inference, NLI repair, prompt optimization, PATH changes or system installation.

## Prerequisites and official sources
Windows x64 and the existing Python 3.14 interpreter. psutil is already present. Client and contract tests otherwise use Python's standard library; jsonschema is not required.

- Model: https://huggingface.co/ibm-granite/granite-4.0-micro-GGUF
- Runtime: https://github.com/ggml-org/llama.cpp/releases/tag/b12413

artifacts.lock.json records the exact model revision, filename, runtime commit, URLs, byte lengths and expected SHA-256 checksums. These were read from official Hugging Face and GitHub metadata, not inferred. Download total: 2,124,645,085 bytes (about 2.12 GB), plus extraction space. The pinned artifacts were downloaded with approval and both checksums verified; see REPORT.md. Integrity checks are not an independent binary security audit.

## Reproduction commands
Run from this directory in PowerShell:

```powershell
$pythonExe = 'python'
& $pythonExe -B test_granite.py --self-test
# Only after explicit approval for official downloads:
& $pythonExe -B setup_artifacts.py --download-approved
# Only after explicit approval to execute the external runtime:
& $pythonExe -B benchmark_granite.py --execution-approved --repetitions 3
```

The setup script downloads only the pinned official archive/model, checks size/SHA-256, checks archive paths, extracts locally, and records extracted-file hashes. It never runs a binary. The runner verifies the artifacts and extracted files again before execution. No dependencies are installed. No global environment variables change.

## Runtime and tests
127.0.0.1:18080; six generation/batch threads; context 4096; batch/ubatch 128; one slot; zero GPU layers; CPU-only archive. --offline, local model path, --jinja and the embedded GGUF template, with no Qwen template override. Runtime/template support remains unverified until execution; actual /props, version, command and logs are retained.

Requests use temperature 0, seed 0, stream false, cache_prompt false, 200 selection tokens and 320 generation tokens. No hidden retries/repairs. Length termination, invalid JSON, invalid schema/IDs and HTTP/timeouts are recorded as failures with raw responses when available. The client returns a measured record containing string content or a parsed selector object; a future adapter could unwrap those values. It is NOT integrated with generate_local.

11 cases: basic instruction following; five selection tests; five generation tests. Source fixtures cover accelerator threshold, follow-up, LTA conditions/restrictions, unsupported toll payment and EDSS brake cancellation. Production selector/generator system prompts match the active notebook byte-for-byte. Fixtures are copied from saved JSON; notebook cells and PDF extraction are never executed. Independent review must judge complete conditions, exceptions, unsupported claims and abstention. Page/regex checks are diagnostics, not proof of semantic accuracy. Unsupported generation deliberately probes a path normally blocked by selection; the unchanged generation prompt lacks an explicit abstention contract.

## Measurements and output
Every execution gets a unique runs/TIMESTAMP-ID directory with frozen cases, per-request JSON, logs and results.json. No prior benchmark data is overwritten. Top-level results.json records preparation status; actual inference results belong in unique run directories. One first request precedes three warm repetitions per case (34 requests total if stable). Timeouts/runtime failures stop further sampling; ordinary schema/semantic failures remain recorded. No Qwen comparison runs.

Model startup is measured as process-launch to healthy endpoint. This includes initialization and is not pure loading or guaranteed cold filesystem-cache time. First-request latency and warm latency are separate. Prompt/decode timing and token counts are nullable when absent in runtime responses. Different tokenizers prevent direct token-count equivalence with Qwen.

Process-tree RSS/CPU is sampled every 250ms; CPU reports both one-core and machine-normalized percentages. RSS can double-count shared pages; sampling misses brief peaks, connections and children, and first-interval CPU is excluded. Samples/errors are summarized, not a full OS trace. Background workloads are left untouched and can affect results. Nonloopback connections seen are recorded. --offline, local files and loopback requests establish offline configuration; empty sampled connections do NOT establish firewall-enforced egress blocking. No cloud inference is configured.

protected_files.sha256.json contains hashes of the 97 pre-existing workspace files. Runner checks before and after; it stops if the baseline changed. Do not run notebook rewrite scripts. Do not launch or stop the existing chatbot/Ollama. Phase 2 is excluded.

## Completed Phase 1 run

Actual run: `runs/20261115T130256Z-f3b07d5e`. Runtime/schema compatibility passed, but semantic grounding failed; not ready for drop-in integration. No Phase 2 work. Top-level results.json now indexes immutable actual run outputs; earlier preparation status is preserved in the run directory. See REPORT.md and RAW_OUTPUTS.md for details.
