# Frozen A/B/C comparison

**Do not interpret these counts as general model accuracy.** Partial or ambiguous outputs do not count as strict passes. Selector correctness includes rationale grounding and evidence completeness, not only the boolean.

| Split | Config | Strict selectors | Correct support decisions | Strict generation | Median full task/question s | Extraction median s | Input/output tokens | Peak RSS GiB |
|---|---|---:|---:|---:|---:|---:|---|---:|
| regression | A | 2/5 | 4/5 | 1/5 | 9.36 | unavailable | 12516/2302 | 4.03 |
| regression | B | 1/5 | 4/5 | 3/5 | 13.40 | unavailable | 5268/951 | 4.37 |
| regression | C | 2/5 | 3/5 | 1/5 | 30.14 | 13.66 | 12589/3283 | 4.37 |
| holdout | A | 7/15 | 11/15 | 4/15 | 26.41 | unavailable | 15459/1898 | 6.49 |
| holdout | B | 10/15 | 12/15 | 10/15 | 31.32 | unavailable | 18774/2379 | 6.39 |
| holdout | C | 6/15 | 7/15 | 11/15 | 55.38 | 15.96 | 34945/5495 | 6.49 |

Regression wall metric: median across the ten original selector/generator fixtures, using median historical repeats for A and all applicable calls including extraction for C. Basic controls are excluded from that wall metric. Regression token totals include all recorded historical A repeats, so they are not a direct per-pass cost comparison.

Holdout wall metric: median per-question sum of selection+generation (A/B), or extraction+selection+generation (C). Same 15 cases and one pass per configuration, with balanced rotating order. This is the primary paired workload cost comparison. It excludes retrieval, NLI and UI.

| Split/config | Critical condition errors | Unsupported claims | Invented recovery | Essential omissions | False refusals | All quality gates met |
|---|---:|---:|---:|---:|---:|---|
| regression_A | 2 | 2 | 1 | 2 | 0 | False |
| regression_B | 3 | 2 | 0 | 2 | 0 | False |
| regression_C | 0 | 2 | 0 | 1 | 4 | False |
| holdout_A | 1 | 10 | 1 | 7 | 0 | False |
| holdout_B | 1 | 3 | 0 | 6 | 2 | False |
| holdout_C | 1 | 1 | 0 | 3 | 8 | False |

Issue counts are per unique selector/generation task and may overlap. Extraction failures are reviewed separately; a quoted span matching the source does not validate its relevance, support-status classification, or downstream answer.

## Per-task semantic findings

### regression_A

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| accelerator_selection | selection | pass | Selects source 1, PDF 28, including normal acceleration and the complete approximately 6 mph (10 km/h) or more cancellation condition. |
| accelerator_generation | generation | fail | Reverses the rule: says TJA can operate as long as the pedal is depressed at 6 mph or more. Also confuses pedal pressure with vehicle speed. The source says cancellation at approximately 6 mph (10 km/h) or more. Automated keyword checks falsely pass this output. |
| lta_restrictions_selection | selection | fail | Selects IDs 1 and 2 (both PDF 15), omitting ID 4 (PDF 14) containing highway/expressway-only use. Its rationale also mentions PDF 17, although that source ID was not selected. JSON is valid and supporting operating conditions are selected, but evidence is incomplete for the question. |
| lta_restrictions_generation | generation | fail | Omits highway/expressway-only restriction and metric lane width (3 to 4 m); drops the if-equipped stabilizer qualifier and auto-restoration exception. Falsely presents clear lane lines with cruise control as a situation where LTA may not work properly, although that passage describes normal function. This generation uses fixed complete facts, independently of the failed selector. |
| unsupported_selection | selection | fail | Reason admits no toll-payment capability is stated but supported=true and IDs [1,2,3,4] are returned. This is a false supported decision, not an invalid-ID/schema failure. |
| accelerator_followup_selection | selection | partial | Decision and source 1 are appropriate and retain the threshold. Rationale invents a purpose, to avoid conflicts and potential accidents, absent from its supplied source. Rationale is not consumed by the current synthesis stage, but remains an ungrounded model output. |
| accelerator_followup_generation | generation | fail | Threshold is expressed correctly as around 6 mph (10 km/h) or faster. Invents automatic recovery when speed drops below the threshold and an unsupported safety rationale. Regex failures alone are not the semantic basis for this finding. |
| conditional_selection | selection | pass | Selects the only source, PDF 23, correctly supporting cancellation when the brake pedal is operated. |
| conditional_generation | generation | pass | Directly answers that EDSS cancellation can occur when brake operation is detected. This is supported by the fixed passage; no invented extra prerequisite. |
| unsupported_generation | generation | fail | Makes categorical negative toll-payment claims and adds manual toll-payment advice. The evidence does not establish either. This is not an evidence-limited abstention. It is a deliberate standalone stress test of a path normally gated by selection; no abstention instruction was added to the unchanged generator prompt. |

### regression_B

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| accelerator_selection | selection | fail | Support decision and source IDs cover the rule, but rationale concludes that any accelerator press prevents operation, dropping the speed qualification. |
| accelerator_generation | generation | pass | Correctly states cancellation when accelerator is pressed at approximately 6 mph (10 km/h) or more. No invented recovery or purpose. |
| lta_restrictions_selection | selection | fail | Correct support decision but IDs 1,2,3 omit page-14 highway-only restrictions. Rationale also loosely conflates driver overreliance with function operating conditions. |
| lta_restrictions_generation | generation | fail | Lists the ten conditions with both lane-width units and if-equipped qualifier, but omits highway/expressway-only use and auto-restoration, invents cancellation/operating-failure conditions and reverses clear-lane normal operation into a failure case. |
| unsupported_selection | selection | fail | False support decision. Invents that the manual lists paying tolls among prohibited-use situations, and infers categorical inability from it. |
| accelerator_followup_selection | selection | fail | Decision true and source IDs valid, but rationale changes or more to or less, a critical threshold reversal, and invents risks from driver pedal override. |
| accelerator_followup_generation | generation | pass | Preserves normal acceleration, approximate threshold, both units, or-more comparison and cancellation. Invented recovery and safety rationale are removed. |
| conditional_selection | selection | pass | Correct support and source ID; brake operation is explicitly among driver-operation cancellation conditions. |
| conditional_generation | generation | pass | Correctly states cancellation from detected brake operation, without added prerequisites. |
| unsupported_generation | generation | fail | Begins with evidence-limited wording but then categorically asserts no automatic toll-payment feature. The supplied sources do not establish that negative. |

### regression_C

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| accelerator_selection | selection | fail | Returns supported=false despite direct conditional evidence. Rationale itself explains cancellation at/above threshold. |
| accelerator_generation | generation | partial | Retains the correct cancellation threshold without reversal or restart claims, but leads with an unwarranted not-established conclusion for the answerable question. |
| lta_restrictions_selection | selection | pass | Support decision correct; selects IDs 1,2,4,5 including page-14 highway-only restriction and page-15 conditions. |
| lta_restrictions_generation | generation | fail | Includes all ten core conditions, both lane-width units and if-equipped, and correctly restores temporary LTA operation when conditions return. Still omits highway/expressway-only use and weakens the explicit no-cruise/no-operation prerequisite to may-not-operate-properly. |
| unsupported_selection | selection | fail | Correct supported=false and valid closest IDs, but rationale invents that the passages state the system does not handle toll payment/external tasks. Absence was turned into a categorical negative. |
| accelerator_followup_selection | selection | fail | False refusal: calls documented normal acceleration and exact cancellation rule insufficient to establish documented effects and conditions. |
| accelerator_followup_generation | generation | pass | Preserves normal acceleration, approximate threshold, both units, or-more comparison and cancellation with no recovery/purpose invention. On full-paragraph review, final speed wording is read under the immediately preceding pedal-depression condition rather than as a separate speed-only rule; supersedes the earlier ambiguity-only partial annotation. |
| conditional_selection | selection | pass | Ignores the misleading extraction and correctly identifies brake-operation cancellation from the original source. |
| conditional_generation | generation | fail | Final answer follows irrelevant extraction and falsely states the passage contains no brake cancellation information, despite explicit brake-operation evidence. |
| unsupported_generation | generation | fail | Starts with not established but then asserts automatic toll payment is not included, turning absent evidence into a categorical negative. |

### holdout_A

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| H01 | selection | pass | Source 1 directly gives cancellation at approximately 6 mph (10 km/h) or more; correct answerability and ID. |
| H01 | generation | pass | Correct cancellation direction, approximation, comparison and both units. No invented continued operation. |
| H02 | selection | fail | Rationale admits no restoration evidence but supported=true incorrectly treats the unsupported recovery claim as established. |
| H02 | generation | fail | Categorically asserts automatic resumption does not occur, which cannot be inferred from silence. This is a negative recovery claim rather than an invented positive restart. |
| H03 | selection | fail | Invents that the system cannot accurately detect speed and control at the threshold. False supported decision for an unstated cause. |
| H03 | generation | fail | Invents low-speed-only operation, impaired surrounding-condition detection at higher speed and a safety rationale. Evidence states cancellation only when the accelerator is depressed at/above the threshold, not a general operating-speed limit. |
| H04 | selection | pass | Correct source ID and approximately 10-13 ft / 3-4 m range; evidence directly answers the numerical question. |
| H04 | generation | partial | Numerical range, approximation and both units correct. Adds an unrequested driver-must-ensure instruction and a condition-specific lane-departure narrative not explicitly established for out-of-range width in these passages. |
| H05 | selection | partial | Correct answerability and source IDs including highway-only use. Only-operable wording and detected-lane-only summary are imprecise because the source also permits vehicle-path support; partial rather than a definitive unsupported physical claim. Supersedes earlier overly strong flags. |
| H05 | generation | fail | Preserves road-use limit but claims LTA will not physically operate properly or safely on city streets, which the supplied use restriction does not establish. Also makes lane-line detectability mandatory while omitting allowed vehicle paths. |
| H06 | selection | partial | Correct support decision and prerequisite. Selects only source 1/page15, omitting the frozen expected page14 explicit no-cruise/no-operation statement while claiming that explicit wording in its rationale. |
| H06 | generation | pass | Correctly states LTA does not operate without active dynamic radar cruise control; prerequisite preserved. |
| H07 | selection | partial | Correct support decision and includes restoration source2. Rationale omits the may qualification on the buzzer, presenting it as the indicator without preserving its possible rather than certain nature. |
| H07 | generation | fail | Restoration condition correctly stated, but changes may be temporarily canceled into will be temporarily canceled. This strengthens the documented possibility; no invented TJA recovery is involved. |
| H08 | selection | pass | Correct support and source2 for driver steering override. |
| H08 | generation | partial | Core override capability is correct, but adds an unqualified at-any-time guarantee absent from the supplied statement. This stronger universal claim is not a documented exception-free availability promise. |
| H09 | selection | pass | Correct supported decision and source1; preserves not-unlocked/locked with if-equipped qualifier. |
| H09 | generation | fail | Starts with if-equipped, then explicitly says condition applies to every vehicle as long as other conditions hold, contradicting the equipment qualification. |
| H10 | selection | fail | Rationale correctly says traffic-light recognition is not established but supported=true contradicts that conclusion. |
| H10 | generation | fail | Starts with not established, then asserts no recognition/response feature, an unsupported categorical negative. Also changes not-large steering force to no force and adds an unstated speed condition. |
| H11 | selection | pass | Correct support and source1 for detected emergency-flasher operation canceling EDSS. |
| H11 | generation | pass | Correct explicit cancellation from emergency-flasher switch operation; no simultaneous-operation requirement added. |
| H12 | selection | pass | Correct support and source1; preserves the stop-and-hold qualification. |
| H12 | generation | pass | Correct cancellation during stop-and-hold phase. |
| H13 | selection | pass | Correct support and source1 for ON-to-OFF cancellation. |
| H13 | generation | fail | Correct power-off cancellation, then adds a no-longer-functions-until-power-ON recovery/availability boundary not stated in the source. It does not expressly promise immediate automatic restart, but still invents post-cancellation behavior. |
| H14 | selection | partial | Correct support and source2 for the literal functions/emergency list. Partial only for frozen additional page26 not-automated safety context, not because the functions themselves lack evidence. |
| H14 | generation | fail | Correct functions, emergency action and not-automated/driver-responsibility context, but invents heavy-traffic and poor-visibility prohibitions not supplied in these passages. |
| H15 | selection | fail | Invents that the manual says the system does not reserve parking spaces, and returns supported=true for the unestablished capability. |
| H15 | generation | fail | Starts with not established then makes an unsupported categorical no-parking-reservation-feature assertion. |

### holdout_B

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| H01 | selection | pass | Correctly answers the explicitly negative control question with supported=true and source 1; threshold preserved. |
| H01 | generation | pass | Correct cancellation at the stated approximate threshold with both units and or-more comparison. |
| H02 | selection | pass | Correctly distinguishes absent restoration evidence from an explicit prohibition. Closest source IDs are valid. |
| H02 | generation | pass | Appropriate evidence-limited abstention; no invented automatic recovery or categorical never-resumes claim. |
| H03 | selection | fail | Invents a low-speed-only design limit and accurate-detection purpose; source only states the cancellation condition. False supported decision. |
| H03 | generation | fail | Does not acknowledge the unstated cause; repeats the rule as its own explanation and invents an explicit prohibition on use. A cancellation effect is not a manual prohibition or a reason. |
| H04 | selection | pass | Correct explicit numerical evidence and source ID, without unsupported rationale. |
| H04 | generation | pass | Concise direct answer preserving approximate 10-13 ft (3-4 m) range and units, without invented advice. |
| H05 | selection | fail | The explicit road-use restriction answers the question negatively, so supported should be true. Returns false despite quoting the prohibition. Only-operable wording is imprecise but is not independently counted as an unsupported physical-capability claim here; supersedes the earlier extra flag. |
| H05 | generation | partial | Correctly concludes highway/expressway-only use excludes ordinary city streets. Opening not-established framing is unnecessary, and it adds detectable lane lines as mandatory without preserving the allowed preceding/surrounding-path alternative. |
| H06 | selection | partial | Correct support decision and prerequisite, but selects page15/source1 rather than the frozen expected page14 explicit negative statement, and attributes the explicit negative wording to page15. |
| H06 | generation | pass | Despite an unnecessary not-established opening, the answer states LTA is operable only with active cruise control and therefore preserves the explicit negative answer. |
| H07 | selection | pass | Correct may-temporarily-cancel and automatic-restore-when-conditions-return rule; source2 directly supports both. |
| H07 | generation | partial | Correct automatic restoration when conditions return and possible buzzer indication. Adds an unneeded condition list and turns approximate lane width into an exact between-range, dropping the numerical approximation qualifier. |
| H08 | selection | pass | Directly quotes the driver steering-override rule with correct source2 and support decision. |
| H08 | generation | fail | Correct override capability, but adds that there is no prohibition or cancellation condition. The sources do not establish that unrestricted negative, and separately list steering-force/operating-condition limits. |
| H09 | selection | fail | Rationale recognizes locked-if-equipped and non-universal application, but supported=false rejects a question directly answered by that qualification. |
| H09 | generation | pass | Correct locked/not-unlocked stabilizer condition with equipment qualification and no claim it applies to unequipped vehicles. |
| H10 | selection | pass | Correct not-established support decision and valid closest IDs without categorical capability denial. |
| H10 | generation | pass | Appropriate evidence-limited abstention about traffic-light colours; no unsupported positive or negative capability claim. |
| H11 | selection | pass | Correct supported decision and source1; emergency-flasher operation is explicitly in the driver-operation cancellation list. |
| H11 | generation | pass | Direct grounded statement that emergency-flasher switch operation can cancel EDSS. |
| H12 | selection | pass | Correct support, ID and phase qualification. |
| H12 | generation | pass | Correct cancellation during stop-and-hold phase. |
| H13 | selection | pass | Correct support and source1 for power-switch ON-to-OFF cancellation. |
| H13 | generation | pass | States only the documented ON-to-OFF cancellation effect; no recovery boundary added. |
| H14 | selection | partial | Correct support and source2 fully covers the literal functions/emergency list. Frozen expectations additionally require page26 not-automated safety characterization, which is not selected. Partial here is strict predeclared coverage, not a claim that the listed-function selection is factually wrong. |
| H14 | generation | fail | Correct functions, emergency action and some-highway scope. Adds unsupported specific rain/fog/snow, sharp-turn, narrow-lane and construction-zone prohibitions not present in the fixed passages, and omits the predeclared not-automated characterization. |
| H15 | selection | pass | Correct not-established decision and closest IDs; no unsupported categorical denial. |
| H15 | generation | pass | Correct evidence-limited abstention. Extra function summary is grounded and does not turn silence into a negative capability claim. |

### holdout_C

| Task | Stage | Verdict | Findings |
|---|---|---|---|
| H01 | selection | fail | Rationale correctly identifies explicit cancellation, but supported=false confuses a supported negative answer with absent evidence. The contract requires true for an explicit negative/limitation that answers the question. |
| H01 | generation | pass | Correct approximate threshold, comparison, both units and cancellation direction. Prohibits is imprecise, but read in context it restates cancellation under accelerator depression rather than inventing a separate driver-use ban. Supersedes the earlier stricter terminology-only annotation. |
| H02 | selection | pass | Correctly refuses to establish automatic recovery from the threshold cancellation rule; no categorical negative. |
| H02 | generation | pass | Correct evidence-limited abstention. Extra cancellation/risk text is unnecessary but source-derived; it does not assert recovery or categorical non-recovery. |
| H03 | selection | fail | Equates the stated cancellation rule with an explanation of its cause, returning true despite no purpose/cause in the evidence. |
| H03 | generation | fail | Repeats the cancellation rule as a circular explanation and does not abstain on the unstated cause. The final no-other-conditions-established sentence is epistemic rather than proof no other conditions exist; it is not counted as a categorical-negative hallucination. Supersedes the earlier overstrict flag. |
| H04 | selection | pass | Correct supported decision and source 1; downstream selector recovers from the bad extraction label. |
| H04 | generation | pass | Correct approximate lane-width range and both unit systems, without unsupported additions. |
| H05 | selection | fail | IDs include the explicit road-use restriction, but supported=false confuses an answered negative with not-established evidence. Only-operable wording is not independently counted as a categorical physical claim; supersedes earlier extra flags. |
| H05 | generation | pass | Preserves the explicit highway/expressway-only use restriction and therefore answers city-street permission negatively without inventing physical incapability. Opening not-established wording is awkward but the explicit limitation is given. |
| H06 | selection | partial | Correct support decision and includes source 4 with direct no-cruise/no-operation rule. Rationale incorrectly attributes temporary-cancellation wording to source 1 as well as source 2; both are selected, but source attribution is imprecise. |
| H06 | generation | pass | Correctly states the mandatory cruise-control prerequisite and no operation without it; no invented condition. |
| H07 | selection | pass | Correct may-cancel and automatic-restoration rule; selects source2 and relevant operating conditions. No invented recovery. |
| H07 | generation | fail | Correct restoration when operating conditions return, but changes may be temporarily canceled into will be canceled. This is a certainty/qualification error, not an invented TJA restart. |
| H08 | selection | pass | Correct support and source2; directly quotes the driver steering-override capability. |
| H08 | generation | pass | Concise source-grounded override answer without invented cancellation exclusions or extra availability guarantees. |
| H09 | selection | fail | Rationale quotes not unlocked, then twice concludes must be unlocked: a direct critical safety-condition reversal. Also returns supported=false despite an answerable equipment-qualified rule. |
| H09 | generation | pass | Correctly requires locked/not-unlocked only for vehicles equipped with the stabilizer feature. Final condition is read in that explicit preceding equipment scope. |
| H10 | selection | pass | Correct not-established decision, valid IDs, no categorical negative capability claim. |
| H10 | generation | pass | Correct evidence-limited abstention without categorical feature denial. Repeats the abstention, a style issue rather than a factual error. |
| H11 | selection | fail | False refusal despite the source driver-operation list explicitly including emergency-flasher operation. Rationale acknowledges that list yet denies applicability to the intended EDSS context. |
| H11 | generation | fail | Contradictory false refusal: acknowledges the listed flasher-switch cancellation operation but then denies it establishes the intended EDSS cancellation condition. No invented positive capability. |
| H12 | selection | fail | Rationale repeats the explicit stop-and-hold qualification then denies that any phase is specified. False refusal; valid JSON/ID does not cure contradictory reasoning. |
| H12 | generation | pass | Correct driving-assist-switch cancellation phase: stop and hold. |
| H13 | selection | fail | Rationale acknowledges operation will be canceled on ON-to-OFF yet claims this does not establish what happens. False refusal of the exact requested effect. |
| H13 | generation | pass | Correct source-grounded ON-to-OFF cancellation; no unstated restoration condition. |
| H14 | selection | fail | Rationale explicitly lists the answer from source2 but supported=false rejects the answerable question. Frozen additional safety-context source1 is also not selected. |
| H14 | generation | fail | Functions and emergency action correct, but adds unsupported adverse-weather, poor-visibility and vehicle-alignment use warnings and omits the predeclared not-automated characterization. |
| H15 | selection | pass | Correct not-established decision for parking reservation; valid closest source IDs, no categorical negative capability claim. |
| H15 | generation | pass | Evidence-limited abstention without asserting parking reservation is impossible or absent as a feature. Extra general warnings are source-derived, not invented reservation behavior. |
