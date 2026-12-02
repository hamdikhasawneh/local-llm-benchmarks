# Prompt-only grounded generation experiment

**Decision: retain the original prompt in the single-pass experiment.** Keep v4 as the working chatbot. The proposed prompt can elicit more direct explanations and some useful synthesis, but it can also turn irrelevant evidence into confident incorrect advice. The results do not support integrating either single-pass prompt into the original chatbot.

## Baseline and experimental control

The exact original prompt occurs in `single_pass_generative_rag/pipeline.py`. The backup preserves that file. In the isolated copy, the only application-code difference is the `ANSWER_PROMPT` assignment, verified by comparing Python syntax trees. The other runtime source files, registry, ingestion and shared-index inputs were copied unchanged. The standard chatbot launch uses prompt B.

Both arms ran on the locally installed Ollama Qwen2.5:3B with the same model digest, environment, output schema, generation options and token budget. The harness computed each route and retrieval once, froze the unaltered result and checked that paired API requests differed only in the system prompt. It alternated order and ran requests sequentially. Recorded response times cover the frozen-evidence answer path. They exclude actual retrieval, index initialization and Gradio overhead. The larger prompt changes prompt-token counts and can affect prefill. No other inference jobs were started by this experiment.

Qwen writes the displayed claim text. The parser accepts a list of claims with source IDs and an `insufficient` boolean, and the formatter adds citations and a generic partial-answer notice. It does not replace generated claims with source extracts. The schema has no dedicated field for explaining an unsupported portion. Both prompts have to express any such explanation within the existing claim contract or rely on the generic notice. The lightweight validator can check source IDs, routed scope, numbers and some negations, but it cannot check component alignment and arbitrary entailment. In particular, a real numeric value from the wrong component can pass validation.

The 20 questions and PDF-based key were frozen before inference. The primary and selected earlier questions serve as regressions, with additional topics such as camera delay, phone-key capacity and three-vehicle adaptive cruise. This is a small development sample scored by one reviewer, with no blinding, independent holdout or repeated-seed trial. Scores use the actual answers; mechanically valid citations do not earn credit for unsupported claims.

## Primary acceptance question

**What is the difference between BMW and Ford Bronco driver assistance?**

The same context supplied BMW Distance Control and Speed Limit Assistant, BMW safety language, and Bronco Pre-Collision Assist and Lane Keeping System. It did not include the Bronco adaptive-cruise passage that would support directly comparing both vehicles on following-distance control.

Prompt A abstained despite receiving relevant evidence. Prompt B correctly described BMW speed and following-distance features and Bronco collision and lane assistance. It also called BMW “Safety Information” and Bronco “Function” distinct features, although those were passage headings, and attached a BMW safety page to the Bronco paragraph. The opening asserted that the systems differ but did not explain a meaningful shared function. It largely returned two lists, and omitted a clear qualification about incomplete comparison coverage. That is a meaningful improvement over an empty answer for this question, but falls short of the acceptance criteria. Both exact outputs are included under C01 below.

## What the experiment establishes

- Prompt wording affects the generated text and can improve directness. P03 goes from a question echo to a useful touchscreen procedure. E02 goes from a refusal to a grounded distinction between brake support and automatic emergency braking. E04 connects BMW speed-limit and following-distance features, while still omitting how adoption works.
- The revised prompt can make unsupported conclusions sound more authoritative. F01 assigns 22 mph from a BMW parking-assist passage to Traffic Jam Assistant, whose documented upper speed is 40 mph. P02 invents a step for applying the parking brake while answering a release question. These P02 and F01 claims survived the unchanged checks.
- Some remaining limitations are upstream. F01 missed the exact source; C01 excluded Bronco adaptive cruise. Other failures occurred with relevant evidence present. The structured format and formatter remain possible contributors to empty output and over-generic caveats. This A/B cannot isolate the individual effects of generation constraints or measure the model's capability outside this configuration.
- Hierarchical indexing and query decomposition were not tested. The results show that prompt wording alone is insufficient for reliable production use. They do not establish that either retrieval redesign is necessary. The existing architecture can render natural generated claims when the model produces them.

## Launch and files

Run from PowerShell with the existing Ollama instance available. Port 7870 was available during the experiment. The app's original queue, session history, timing display, reset, routing, and formatting were preserved.

```powershell
Set-Location '<project-root>\multi_manual_qwen\experiments\prompt_only_generative_rag'
& "python" -B .\app.py --port 7870
```

Runtime sources in the isolated copy are app.py, environment.py, ingest.py, legacy_rules.py, manuals.json, original_ui_assets.py, pipeline.py, retrieval.py, routing.py and single_pass_answer.py, plus the copied ingestion JSON and vector cache. The modified pipeline prompt has its original in pipeline.baseline.py.bak. Experiment artifacts include the prompts, case list, freeze manifest, protected snapshots, benchmark and review scripts, score notes, paired results and Gradio capture. No GitHub changes were made.

## Overall judgment

B eliminated the six question echoes and increased complete answers from one to three. It improved some individual explanations and exposed an ability to connect facts when the right passages were available. Both broad synthesis questions still failed under both prompts. B did not consistently reduce the copy-paste appearance. Several claims closely followed the manual, and the primary comparison still read as separate feature lists.

B displayed unsupported claims in five answers, against zero for A. That measure counts displayed answers with at least one unsupported claim. It excludes the truncated A response to C04 that incorrectly generalized the Cayenne speed range and unrelated steering information to all three vehicles. No arm correctly handled both parts of the Cayenne cup-holder question or clearly abstained on the Bronco price question.

Median answer-path latency rose from 10.01 to 16.30 s, and P90 from 20.50 to 32.21 s. This is a material difference in this sample. The paired sign test below is exploratory because each arm ran only once per question.

The Gradio test passed. Both prompts accepted the primary comparison through the live queue, displayed an assistant response and processing time, and cleared history on reset. Prompt A again abstained. Prompt B displayed a shorter comparison than in the controlled run, but again categorized “Safety Information” as a feature and listed the vehicles separately. This UI check confirms operation and illustrates that a single run per arm does not measure repeatability.

No architecture changes or prompt tuning followed the benchmark.
