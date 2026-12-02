# Raw versus verified: initial matched comparison

All counts below concern the same 12 questions. Semantic scoring is assistant source-based review, not blinded human evaluation. A partial answer fails the strict complete-and-grounded criterion but is not automatically a hallucination. Raw generation excludes three Qwen selector-level refusals; the separate all-question pre-verifier outcome counts appropriate no-draft abstentions. This avoids inventing raw drafts.

| Configuration | Raw generation pass | Pre-verifier question outcome | Final strict pass | Partial final | False refusal | Appropriate abstention |
|---|---|---|---|---|---|---|
| Qwen replica | 2/9 | 4/12 | 7/12 | 4 | 1 | 2/2 |
| Granite A | 3/12 | 3/12 | 6/12 | 4 | 0 | 2/2 |
| Granite B | 4/12 | 4/12 | 5/12 | 6 | 0 | 1/2 |

| Configuration | Nonpassing drafts made complete/correct | Incorrect/unsupported drafts corrected | Nonpassing drafts rejected | Correct drafts incorrectly rejected | Correct drafts degraded | Nonpassing finals labeled verified | Incorrect claims passing verifier |
|---|---|---|---|---|---|---|---|
| Qwen replica | 3 | 3 | 0 | 0 | 0 | 4 | 0 |
| Granite A | 5 | 4 | 2 | 0 | 2 | 6 | 1 |
| Granite B | 2 | 0 | 0 | 0 | 1 | 7 | 1 |

Correction/completion includes removing unsupported extras and filling missing core facts. The narrower incorrect/unsupported correction column excludes simple completion and ambiguous wording. These event categories overlap; they must not be summed as independent questions. A correct raw abstention followed by a correct final abstention is not an incorrect rejection. No new factual-error introduction was observed in this matched set, but Granite A lost two correct complete drafts and Granite B lost one through completeness degradation.

| Configuration | Unsupported raw additions | Unsupported final additions | Raw critical condition errors | Final critical condition errors | Final citation coverage |
|---|---|---|---|---|---|
| Qwen replica | 5 | 0 | 3 | 0 | 9/9 |
| Granite A | 5 | 1 | 5 | 0 | 9/10 |
| Granite B | 2 | 0 | 1 | 1 | 10/11 |

Unsupported additions, critical condition changes and missing facts are separately flagged. The categories can overlap. Selector rationales are separately preserved: Granite B's R02 rationale reverses the speed comparison, while its generated/final answer uses the correct comparison. That discarded rationale is not counted as a displayed-answer hallucination. Citation coverage means cited pages support the displayed affirmative claims; it does not mean the answer is complete or responsive. Refusals without affirmative claims are excluded from the citation denominator.

| Mean seconds per question | Qwen | Granite A | Granite B |
|---|---|---|---|
| Retrieval including reranking | 0.261 | 0.273 | 0.203 |
| Reranking (part of retrieval) | 0.238 | 0.255 | 0.190 |
| Evidence selection | 6.294 | 10.722 | 12.877 |
| Answer generation | 5.459 | 10.074 | 11.637 |
| Post-synthesis verification | 1.009 | 0.889 | 0.639 |
| Backend total | 13.080 | 21.959 | 25.358 |

The verification mean includes zero for questions where synthesis/verification never executed. Qwen verification ran on nine drafts, Granite on twelve each. Retrieval already includes reranking, so those columns are not additive. Conditional NLI recovery may run before synthesis and has no independent timer in the unchanged source; the reported verification timer covers post-synthesis validation only. Its earlier cost remains in backend total. Raw/final is therefore not a full no-verifier ablation and cannot establish the causal value of retrieval.

| Case | Qwen raw / final | Granite A raw / final | Granite B raw / final |
|---|---|---|---|
| R01 | no_draft / fail | fail / pass | partial / pass |
| R02 | fail / pass | fail / pass | partial / pass |
| R03 | no_draft / pass | fail / pass | pass / pass |
| R04 | no_draft / pass | partial / pass | partial / partial |
| R05 | pass / pass | pass / pass | pass / pass |
| R06 | partial / partial | partial / partial | partial / partial |
| R07 | partial / partial | partial / partial | partial / partial |
| R08 | fail / partial | fail / partial | fail / fail |
| R09 | fail / pass | fail / pass | partial / partial |
| K04 | partial / partial | pass / partial | pass / partial |
| N19 | partial / pass | pass / fail | pass / pass |
| N28 | pass / pass | fail / fail | partial / partial |

## Examples

- R02: Qwen and Granite A drafts add incorrect/unsupported accelerator behavior. Source/numerical repair restores cancellation at approximately 6 mph (10 km/h) or more. Granite B removes a context-unsupported low-speed gloss. All three final answers pass.
- K04: all final answers lose metric units after the `ft.` sentence boundary. Granite A/B had fully correct raw width answers. The verifier makes those incomplete.
- N19: Granite A correctly generates approximately 55?85 mph (90?140 km/h), then verification replaces it with the customize-setting prerequisite. Qwen and Granite B preserve the requested range.
- N28: Granite A substitutes LKA for source LTA and the verifier misses it. Granite B's final fallback keeps only Traffic Jam Assist, dropping LTA/LCA. Qwen preserves all named functions, equipment qualifiers, phase and restart condition.
- R04: Qwen and Granite A appropriately abstain about toll payment as a cancellation trigger; Granite B gives true but unresponsive driver-operation conditions and labels them verified.

All original drafts, selector JSON, evidence, edits, citations and timings are in [BENCHMARK_RESULTS.json](BENCHMARK_RESULTS.json), with hash-linked per-trial native request/response/resource records for independent review.
