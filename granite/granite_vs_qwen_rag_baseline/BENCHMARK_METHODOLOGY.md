# Benchmark methodology - frozen before final evaluation

## Configurations and observation sources
Q is an isolated source-equivalent Qwen2.5:3b replica using the existing Ollama service, not the production Python/Gradio process. G-A and G-B use the same source-audited standalone Granite pipeline and pinned llama.cpp runtime with original and frozen grounding prompts respectively. Retrieval, evidence formatting, routing/bypass, conditional recovery, NLI/Python verification and citations share unchanged pipeline_core.py.

The actual production UI is an observational anchor only. Three non-inference controls (hello/help/thanks) were requested through its real API and compared with the replica after removing only the processing-time footer. They matched. Manual inference parity with the production process is NOT established: that process has protected stdout/stderr files open and inference may append progress/warnings. No production model questions were issued, caches cleared, artificial text appended, source changed or process restarted. The user-authorized fallback to the isolated replica is used and remains clearly labeled.

## UI validation
Actual Gradio HTTP prediction/reset requests exercised normal questions, history follow-ups, unsupported questions, citations, mode switching, reset, unavailable inference and recovery. Every displayed answer matched saved backend final output. No browser automation package was installed; DOM/visual rendering was not tested. Granite UI: http://127.0.0.1:7861; production Qwen UI: http://127.0.0.1:7860. Only the experiment-owned inference process was stopped/restarted for the unavailable-server test.

## Dataset and freeze
54 unique questions: 9 known regression, 15 previously observed Phase1B questions, and 30 newly authored questions source-reviewed against the actual PDF before evaluation. The source-review ledger contains exact supporting quotes and per-question review disclosure. Authorship and source review are assistant-only, not a blinded human or separate external reviewer. New questions are over the same manual, not unseen documents.

Required core facts, prohibited claims, support labels, source references and the common rubric are stored before evaluation. Gold facts are scoped to the actual question. Any actual page supporting a claim can be cited; preferred page lists are not exact-match grading requirements. The functions-only known question does not require unsolicited not-automated characterization. Previously observed Phase1B data is never relabeled unseen.

BENCHMARK_FREEZE.json hashes the questions, rubric, source-equivalent frozen retrieval contexts, prompt versions and shared pipeline code. No prompt/expectation adjustment is allowed after freeze. The pilot may repair measurement software only; all failed/pilot artifacts and source hashes are retained. No model is tuned on final questions.

## Execution and cache policy
Order: Q, G-A, G-B, executed sequentially. Each configuration has a fresh owned worker/process and independent answer/retrieval caches; the original services remain running. Each worker uses the same known brake question to warm retrieval/reranking/NLI before primary measurements. Provider model-residency warm-up and worker/index initialization are saved separately.

Before every primary uncached-answer trial, clear only that worker's answer caches. Preserve its retrieval cache and record retrieval-cache hits. Never clear production caches or append cache-busting text. Immediately repeat verified successful results to measure warm answer-cache latency, assert the same final result and zero new inference. Refusals/errors are not cached by the original policy, so no cached timing is invented for them.

Three representative known cases receive two additional warm-runtime/uncached-answer repetitions (three observations including primary). Repeats are timing observations, not independent accuracy examples. The main quality denominator is one primary response per unique question/configuration.

For six fixed cases, an additional raw-only replay sends identical frozen original evidence to all three configurations. Selection and generation are independent calls and generation receives the same complete frozen context regardless of selector decision. This is NOT the full pipeline and uses no NLI/answer repair; its outputs are reported separately.

Granite requests explicitly disable prompt caching. Ollama's internal prefix/KV reuse is left at its existing service behavior; it is not disabled by changing production configuration. Native token/timing fields are saved. This runtime-cache difference limits model-only causal interpretation.

## Timing and resources
Save native prompt/decode/load times when exposed, selection/generation HTTP wall time, retrieval/reranking/verification stages, original backend total, facade wall time and common parent-to-worker IPC round-trip. IPC overhead is separate from UI/API overhead; production UI and live Granite UI API timings are separate observational results. Do not mix these boundaries or rank backend timings against UI timings.

Process-tree RSS and CPU sampling targets250ms and covers the active benchmark worker plus its provider process/tree. Q scope includes the existing Ollama server/runner; Granite scope includes its standalone runtime. It excludes unrelated/idle UI and other inactive pipelines. System CPU/available RAM and background UI CPU activity are recorded. Idle/background resident processes still exist; background contention and time/thermal drift are limitations. Fewer than two CPU samples means CPU estimate unavailable, not zero.

RSS may double-count shared pages; sampling misses brief peaks and the initial CPU interval. The Granite runtime persists across modes, so observed RSS is not proof of independent minimum memory or a causal prompt allocation effect. All latency outliers are retained. Primary one-pass results do not establish statistical significance. Qwen/Granite tokenizers differ; reported tokens/s is not identical text throughput. No extra model/runtime is downloaded or converted for optional runtime isolation.

## Semantic evaluation and verifier value
Use one rubric for Q/G-A/G-B. Assistant source-based review is separate from JSON validity, ID validity and keyword/provenance checks. Record factual correctness, completeness, numbers, conditions/negation, unsupported claims, hallucinations, false refusals, abstention and citation coverage, with explicit critical-condition flags and per-question reasons. Partial/ambiguous results are not strict passes; do not infer a model error from formatting alone.

Raw-generation quality is measured only when a draft was actually generated. Separately report all-question pre-synthesis-verifier outcome quality, where selector-level refusals are explicit no-draft outcomes. Do not invent a raw answer for a skipped generation. Conditional NLI recovery can occur before synthesis; raw-versus-final is a post-synthesis verification comparison, not a complete no-verifier ablation.

Compare raw versus final to count incorrect drafts corrected, incorrect drafts rejected, correct drafts falsely rejected, incorrect final answers labeled verified, and errors introduced by verification. Report accuracy gains and safety rejections separately: rejecting a bad answer to an answerable question is not a correct complete answer. Factual manual support, supplied-context grounding and final citation coverage are distinct. A fact true elsewhere in the manual may still be absent from the model's supplied passages.

Per-question raw/final responses, selection, evidence, verifier edits and timings are preserved for external human review. No automated/assistant scoring is described as blinded human evaluation. The inherited verified status is not proof of correctness. No assumption that Qwen wins or verification always helps is permitted.

## Protection and interpretation
Preserve original97, prior303 experiment files, all41 existing standalone checkpoint source/results, original PDF and original model caches. Existing checkpoint INTEGRITY_REPORT.json is preserved; the continuation's final integrity report will be under benchmark/INTEGRITY_REPORT.json. Only owned workers/Granite processes may be controlled. No global packages/PATH/registry/environment or original source changes.

The final comparison is between model-plus-runtime systems using a source-equivalent architecture. It cannot attribute every difference solely to language-model weights, prove live production manual-answer parity, or establish a causal retrieval advantage without a no-retrieval ablation. The raw/final comparison can directly demonstrate observed changes made by the shared post-synthesis verifier on this workload.
