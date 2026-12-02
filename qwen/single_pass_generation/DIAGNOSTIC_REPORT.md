# Single-pass generative RAG diagnostic

**Retain working_chatbot_v4.** The tested Qwen2.5:3B prompt and structured output did not produce reliable single-pass answers, even with curated PDF passages. Run no independent benchmark on this implementation. The result does not establish a general capability limit for Qwen2.5:3B or warrant a larger model.

The paired development run covers ten automotive questions and all five manuals. Each question ran once with normal retrieval and once with curated passages from the same corpus. Curated passages were selected by inspection and cross-checked against their original PDF pages. The lowest ordered token match was 83.6%, reflecting extraction and reading-order differences. Curated evidence is a development control, and the questions are not an unseen evaluation. The same prompt, Ollama model, settings and output constraints applied to both conditions. Execution order alternated without parallel inference initiated by this evaluation.

| Outcome | Normal retrieval | Curated evidence |
| --- | ---: | ---: |
| Complete | 0 | 1 |
| Partially correct | 0 | 0 |
| Incorrect or question echoed | 6 | 4 |
| Correct abstention | 0 | 0 |
| False refusal | 4 | 5 |
| Qwen calls | 10 | 10 |
| Extractive fallbacks | 0 | 0 |
| Median response | 12.16 s | 5.49 s |
| P90 response, nearest rank | 16.44 s | 7.59 s |
| Maximum response | 36.63 s | 11.42 s |
| Median generation | 11.41 s | 5.49 s |
| Median retrieval plus reranking | 0.82 s | Bypassed |
| Total prompt tokens | 6,266 | 3,634 |
| Total generated tokens | 733 | 434 |

These are paired diagnostic timings, with no separate cold/warm benchmark. Python index initialization is outside response time. Reranking and lightweight validation were not timed independently. Historical v4 and adaptive timing comparisons are descriptive because the question sets and conditions differ.

## What failed

- **Retrieval.** D02 retrieved BMW parking, reversing and general assisted-driving passages and missed the exact 40 mph Traffic Jam Assistant passage. With that passage supplied, Qwen still returned no claims. D07 retrieval found the brake cancellation passage and missed the steering cancellation passage. With both supplied, Qwen correctly explained both conditions and cited Toyota PDF page 28.
- **Routing and context.** D09 routed Ford plus Bronco to two Ford manuals. Even with only the Bronco passage supplied, final formatting included an irrelevant Mustang qualification. D04 retrieved BMW Assisted Driving Mode Plus alongside Traffic Jam Assistant. It missed the most specific traffic-jam condition passages and gave the generator an opportunity to confuse the two modes.
- **Generation.** Nine responses repeated all or part of their question, and one more returned a tautology. D04 normal retrieval generated unsupported cross-vehicle and wrong-mode speed claims, including 85 mph for hands-off traffic-jam assistance, before running out of output tokens. The final answer withheld that truncated response. No unsupported vehicle specification appeared in the displayed diagnostic answers. This result offers little safety assurance because the system rarely provided substantive answers.
- **Verification.** The validator accepted question echoes with valid source IDs. It rejected zero parsed claims in this run. D04 was intercepted at output completion before individual claim checks, and the false refusals generally began with empty raw answers. Stricter citation rules alone would not recover those answers. The only complete answer was supported at claim level. Several other outputs cited real pages while providing no answer to the question.

## Evidence and reproducibility

- [Verbatim answers, displayed citations, raw model responses, contextual evidence and original PDF page checks](results/paired-diagnostic-1795680377337884700.jsonl)
- [Per-response judgments and machine-readable measurements](results/paired-diagnostic-scorecard.json)
- [Architecture and PowerShell launch commands](README.md)
- [Protected-file comparison](INTEGRITY_CONTINUATION_AFTER.json) checked 1,958 files outside the isolated experiment with no differences. The inherited manifest also listed 100 files inside the experiment, including the already edited experimental pipeline. Those entries were excluded from the protected-file count.

## Files changed in the isolated experiment

- Updated pipeline.py, single_pass_answer.py, app.py and README.md.
- Added paired_diagnostic.py and queue_smoke.py.
- Added pre- and post-continuation integrity records, this report, and timestamped diagnostic artifacts under results/.
- The inherited v4 reports and evaluation artifacts inside the experimental copy predate this run. The paired diagnostic files named above are the evidence for this implementation.

## Recommendation

Use v4 for the working chatbot. Both conditions failed on simple tasks, so retrieval and context improvements alone would not resolve the observed failures. Curation helped on a narrow synthesis case, while the prevalence of empty and copied output shows that the prompt and structured-generation interface also need investigation before a model-size comparison would be informative. No implementation was integrated into the main chatbot.

## Gradio smoke test

Six live messages passed through the local Gradio queue on a free loopback port. The test covered a direct question, explanation, comparison, topic establishment, follow-up and unsupported question. It checked assistant messages and timing display, then verified that reset cleared the conversation. This was an interface check. The diagnostic scorecard remains the answer-quality evidence.

[Verbatim Gradio smoke responses](results/queue-smoke-1795680764417195000.jsonl)
