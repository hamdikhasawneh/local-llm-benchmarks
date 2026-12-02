# Phase 1B: frozen grounding comparison

Only this directory is writable. Phase 1 and the original project are protected by SHA-256 snapshots. No downloads, package installation, notebook execution, NLI repair, chatbot integration, global settings changes, or Qwen inference.

## Frozen protocol
Prompt configurations were written and hashed before holdout authorship. Fifteen new questions and explicit support labels, required facts, prohibited claims and numerical requirements were then frozen before inference. See prompt_freeze.json and evaluation_freeze.json. No prompt tuning or expectation edits are allowed after viewing holdout results.

- A: exact Phase 1 system prompts. Regression outputs reuse the original 34 records, including three historical warm passes. New holdouts run A on the same evidence as B/C.
- B: generic evidence-only grounding instructions, three-way support distinction, numerical/qualification preservation, complete restrictions, and explicit evidence-limited abstention. No question-specific answers are embedded in the prompt.
- C: B-style grounding plus a separate schema-constrained extraction call. Quotes, fact kinds, conditions, restrictions, thresholds and source IDs are extracted, then supplied as a fallible draft alongside the unchanged original evidence. Drafts are not filtered or repaired, and no NLI is used. Holdout selection and generation share one extraction; C uses three calls per question versus two for A/B. Regression fixtures for selection and generation have different fixed contexts, so each C task gets its own extraction.

Selection and generation are evaluated separately against fixed original passages. Generator contexts do not depend on selector decisions: this isolates failure stages and is not a full RAG pipeline test. C's only context addition is its own extraction output, explicitly marked fallible. Generation and extraction never receive expected answers or evaluation labels.

11 regression fixtures (one basic, five selectors, five generators); 15 new holdout questions, each with selection and generation. One new deterministic pass per configuration/task; historical A regression has three warm repetitions. This yields 137 new requests and 34 reused records if stable. No significance or general-accuracy claim can be made. Holdout configurations rotate A/B/C order, balanced over 15 questions; caches are disabled per request. No mid-study prompt changes or retries.

## Runtime
Reuse pinned model/runtime outside this subdirectory read-only. CPU only; six generation/batch threads, context 4096, batch/ubatch 128, one slot, zero GPU layers; 127.0.0.1:18081. Temperature 0, seed 0, nonstreaming. Selector cap 200; generator cap 320; extractor cap 1024. The extra extraction budget/call is an explicit cost of C. Request read timeout 120 seconds. All logs, temporary files, run data and process-local caches stay here.

Run only with authorization, from this directory:

```powershell
$pythonExe = 'python'
& $pythonExe -B -u run_phase1b.py --execution-approved
```

The runner creates a unique run directory, verifies all frozen files and shared artifact checksums, verifies the 97 originals and all 124 Phase 1 files, starts its own server, records every response, stops only its exact Popen process, and verifies integrity/services afterward. Re-running never overwrites previous run outputs. Do not edit any completed output to improve a result.

## Evaluation
Schema/type/ID checks, exact quote provenance and keyword diagnostics are not semantic accuracy. Assistant semantic review must inspect each unique raw output against its fixed evidence and expected requirements, with no external judge model or NLI answer repair. Review is not blinded external human adjudication. Uncertain results cannot satisfy a zero-error acceptance gate.

Provisional gates: no critical threshold/safety-condition reversal, no unsupported capability claims, no invented recovery, correct abstention for every unsupported question, all essential restrictions preserved, valid selector schema/IDs. Latency is descriptive; one new pass does not establish statistical significance. Full C latency includes extraction; do not compare only its final generation call.

Process-tree RSS/CPU sampling targets 250ms, misses brief peaks/connections and initial CPU interval, and can double count shared pages. Saved raw samples document limitations. No filesystem-cache flush or unrelated service shutdown. Existing workloads can affect latency. Offline/local operation is configured, not firewall-enforced proof of no possible network egress.

Read REPORT.md and COMPARISON.md after completion; RAW_OUTPUTS.md contains unmodified content, results.json indexes immutable run records. Phase 2 is excluded.
