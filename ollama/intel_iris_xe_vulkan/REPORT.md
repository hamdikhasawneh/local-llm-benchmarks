# Isolated Intel Iris Xe / Vulkan experiment

12 November 2026. **GPU acceleration is available, but do not apply it to the chatbot based on these results.**

The fixed prompt suite finished approximately 15.2% faster in aggregate on Vulkan. This modest gain is not a quality-preserving chatbot speedup: decoding was slower per token, output lengths differed, and support/final-answer regressions occurred. Keep the current six-thread CPU configuration.

## Availability and actual execution

- Installed Ollama: 0.40.16. Intel Iris Xe driver: 32.0.101.7085. Installed ggml-vulkan.dll and Windows Vulkan loader were present. No installation or download was needed.
- Main server log explicitly reported detecting the Intel Vulkan device but dropping integrated GPUs unless OLLAMA_IGPU_ENABLE=1.
- Temporary GPU server: localhost:11435; process-local OLLAMA_VULKAN=1, OLLAMA_IGPU_ENABLE=1 and GGML_VK_VISIBLE_DEVICES=0. CPU baseline: separate localhost:11436, Vulkan disabled and num_gpu=0. Both used the existing model files with OLLAMA_NOPRUNE=1 and cloud disabled. No environment variables were set globally.
- GPU log confirmed **37/37 layers offloaded**; every measured GPU response had nonzero size_vram, every CPU response had zero. Qwen model digest matched the existing application.
- /api/ps reported 2,097,099,570 bytes (~1.95 GiB) for GPU model allocation. Windows process counters independently recorded peak shared GPU memory of 2,397,544,448 bytes (~2.23 GiB); dedicated usage was zero, as expected for integrated graphics. Shared allocation includes more than just the model weights.
- Process-specific Windows engine counters recorded active GPU execution up to approximately full utilization. Raw maximum 102 is retained as a sampling/counter artifact, not claimed as physical utilization above 100%. There are 172 timestamped samples.

## Benchmark design

Five questions: direct accelerator, accelerator follow-up, broad LTA restrictions, unsupported toll payment, and EDSS brake cancellation. Original notebook system prompts, selection schema, resolved questions and frozen PDF evidence were replayed byte-for-byte across backends. The compact selector was not used. Two passes reversed CPU/GPU order, giving 36 timed calls: 10 selector calls and eight generation calls per backend. Unsupported questions have no synthesis.

Qwen2.5 3B Q4_K_M, temperature=0, context=4096, six CPU threads, batch=128, selection ceiling=200 and generation ceiling=320 were preserved. num_gpu was the backend-specific option (0 CPU, 999 requested offload on GPU). Runtime backend implementation can change floating-point behavior; deterministic temperature does not imply identical CPU/GPU text.

Model loading and initial accelerator-prompt warm-ups were excluded from timings. Probe wall time was 15.43 s GPU and 3.63 s CPU; these are this-session loads, not controlled cold-boot measurements. Ollama prompt caching remains enabled and reuse differs by question order; both backends reported the same aggregate prompt token count. Tests were sequential, with the main demo idle but still running. No CPU thread sweep was performed.

## Measured results

| Metric | Six-thread CPU | Vulkan GPU |
|---|---:|---:|
| Total wall time, 18 calls (s) | 138.09 | 117.08 |
| Prompt processing, summed (s) | 47.06 | 19.36 |
| Output generation, summed (s) | 90.58 | 95.85 |
| Generated tokens | 1534.00 | 1364.00 |
| Output tokens/s, weighted | 16.93 | 14.23 |
| Mean selector latency (s) | 7.37 | 5.44 |
| Mean answer-generation latency (s) | 8.04 | 7.84 |

| Question | CPU mean combined calls (s) | GPU mean combined calls (s) |
|---|---:|---:|
| accelerator | 9.02 | 7.90 |
| lta_restrictions | 22.45 | 21.47 |
| unsupported | 9.71 | 6.82 |
| accelerator_followup | 13.54 | 9.64 |
| conditional | 14.33 | 12.71 |

**These are fixed inference-stage timings, not browser end-to-end response times.** Retrieval, NLI verification and UI rendering are excluded. Answer-generation evidence was held fixed even when a selector refused, so the speed comparison cannot gain by skipping synthesis. It is a hardware/prompt replay, not a live deployment test. Output length still varies: GPU generated 1,364 tokens versus CPU 1,534. Prompt processing fell about 59%, while weighted decode throughput fell about 16%. Only two passes were measured; no general throughput or statistical reliability claim is made.

## Independent PDF and unchanged-verifier review

Captured raw outputs were separately replayed through the unchanged notebook backend and verification logic, in an isolated process with no Ollama inference. This audit was untimed and did not serve or modify the UI. Complete results are in verification_replay.json and pdf_review.json.

- **Direct accelerator, PDF 28:** GPU falsely refused in both passes; CPU answered one and falsely refused one. The CPU answer that reached verification preserved approximately 6 mph (10 km/h) or more.
- **Accelerator follow-up, PDF 28:** raw CPU and GPU drafts invented automatic takeover below the threshold. Existing verification repaired both final answers and retained the correct threshold, units, normal acceleration and page citation.
- **LTA restrictions, PDFs 14-15:** both selectors retained complete operating passages. CPU final answers still omit multiple conditions and weaken highway-only wording. GPU final answers omit both the highway-only restriction and dynamic radar cruise prerequisite entirely. The application labels these verified despite their incompleteness.
- **Unsupported toll payment:** both variants abstained twice without citations.
- **EDSS brake condition, PDF 23:** GPU falsely refused twice and its raw answer invented extra negative conditions. Existing conditional recovery and verification repaired both final answers to the actual brake-operation rule. CPU raw unsupported explanation was also removed.

## Cleanup and decision

No crashes, timeouts or device-loss errors occurred. The pilot did not trigger the predefined stop condition of GPU being at least 50% slower on both warm accelerator stages. Both planned passes finished.

All temporary Ollama server/runner processes and the GPU counter sampler have stopped; ports 11435 and 11436 are closed. SHA-256 hashes confirm existing workspace files, including rag_chatbot.ipynb and the interface source, remain unchanged. The original demo responds with HTTP 200 and its original Ollama model remains CPU-only on port 11434. No drivers, models or software were installed/downloaded; no system settings were changed.

**Recommendation:** retain the existing CPU application. Vulkan is technically usable, but this experiment does not establish a meaningful, accuracy-preserving improvement. Any future deployment requires separate user approval.

## Artifacts and sources

- benchmark.py: isolated benchmark and automatic cleanup harness; archived single-run script. Use a new output directory for any future experiment to preserve results and avoid an existing sampler stop file.
- results.json / summary.json: raw timing, runtime allocation, hashes, cleanup and summary.
- prompts.json: exact frozen input prompts and evidence.
- gpu_server.log / cpu_server.log: offload and runtime evidence.
- gpu_counters.jsonl: independent Windows GPU memory/utilization samples.
- verify_recordings.py / verification_replay.json / pdf_review.json: unchanged-backend replay and independent PDF assessment.
- pdf_reference.json: direct PDF extraction for review.

Ollama documentation: [Hardware support](https://docs.ollama.com/gpu), [FAQ: processor/offload reporting](https://docs.ollama.com/faq). Local executable help and server logs establish behavior of the installed build.
