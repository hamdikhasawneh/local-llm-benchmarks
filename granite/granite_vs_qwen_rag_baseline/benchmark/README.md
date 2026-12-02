# Benchmark architecture-review gate

The full benchmark has not been built or launched in this checkpoint delivery. Checkpoints4/5 are explicitly deferred for the requested architecture review.

Before harness implementation, choose the live-Qwen observation strategy described in COMPARISON_REPORT.md. The production callback exposes final replies, not all raw/stage diagnostics. An instrumented source-equivalent Qwen replica must be labeled separately from the running production application, without modifying/restarting it.

Freeze known regression/Phase1B questions and separately authored unseen cases, expected facts/conditions/units, prohibited claims, evidence and rubric before comparison. Phase1B holdouts are already observed and cannot be relabeled unseen.

Use identical frozen retrieved contexts for provider-only inference replay. For full pipelines preserve identical routing, original overview selector bypass, conditional recovery, verifier policy and citation logic. Compare Qwen/Ollama, Granite-original and Granite-grounding sequentially with matched warm/cache policies. Report startup separately and raw/final quality separately. Capture process-tree CPU/RAM and use common timing boundaries. Treat model and runtime differences as combined effects unless a separate ablation isolates them.

Do not launch a comparison automatically after checkpoint tests.
