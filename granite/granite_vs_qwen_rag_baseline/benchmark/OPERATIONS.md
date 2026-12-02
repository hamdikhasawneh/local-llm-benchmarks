# Independent Granite operations

Granite UI: http://127.0.0.1:7861 . Original Qwen UI: http://127.0.0.1:7860 . Granite inference binds only 127.0.0.1:18082. Do not start a second server while these Granite ports are occupied. The live controller and owned runtime are identified in `live_ui/active.json` and that directory's `state.json`.

From the original project directory, launch in a terminal after the previous experiment-owned controller has exited:

```powershell
& 'python' -B -u granite_experiment/granite_rag_baseline/benchmark/serve_ui.py --state-dir granite_experiment/granite_rag_baseline/benchmark/live_ui/session-UNIQUE
```

Replace UNIQUE with a fresh timestamp. The existing process-local environment helper confines model caches, temporary files and logs to the standalone project and enables offline model use. No install or global environment changes are required. The runtime manager checks the inference port, verifies pinned artifacts and launches CPU six-thread, 4096-context, batch/ubatch128, one-slot, zero-GPU-layer inference. UI mode A uses original prompts; B uses the frozen grounding prompts. Responses and PDF links are produced by the same verified backend.

Use Ctrl+C in that controller's own terminal to close its UI and its owned inference runtime. For the already background-launched controller, place a uniquely named JSON file containing `{"action":"shutdown"}` in its state directory's `commands/`; the corresponding `acks/` entry records acknowledgement. Never terminate Ollama, the original launcher or unrelated processes. `stop_inference` and `start_inference` control only that controller's runtime (used by the live error-handling tests).

Benchmark reproduction, with the Granite runtime already ready and no interactive questions sent during measurement:

```powershell
& 'python' -B -u granite_experiment/granite_rag_baseline/benchmark/run_benchmark.py --stage full
```

Each invocation creates a new timestamped run with exclusive file creation; previous trials are preserved. Frozen input checks are mandatory. The completed-run pointer and published aggregate filenames deliberately use exclusive creation, so a later reproduction can finish its per-trial run and then refuse to overwrite the existing pointer/report. Preserve the new run and use a new reporting destination when reproducing. Never delete the first results to make a repeat appear primary.

The Q configuration is an isolated source-equivalent replica, not the production Gradio process. It uses normal local inference requests to the existing Ollama service and independent benchmark caches. Production manual-inference parity was not tested because inference could append to protected production logs; only safe non-inference controls were observed there.
