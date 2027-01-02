# ATLAS evaluation reports

## Evaluation classes

1. **Internal development benchmark.** The ATLAS team designs the tasks and uses them to develop and select changes.
   Results apply to those tasks and settings only. They support no external performance claim.
   Registering a run in advance does not make development tasks a sealed test.
2. **Internal confirmation study.** The ATLAS team designs the tasks, seals them and registers the method before the run.
   A completed study can support the registered claim on those tasks only.
3. **Modified external evaluation.** Another team supplies the tasks or recorded runs. We change the conditions.
   A subset, changed prompts, changed limits or our own grading puts an evaluation here, even if a report calls it internal.
   These results support engineering decisions or preliminary research only. They do not count as official benchmark scores.
   An engineering trial on external tasks belongs to class 3. It does not form a fifth class.
4. **Complete official benchmark evaluation.** We use the benchmark authors’ complete official dataset, original prompts, official grading and official conditions.
   We list each unavoidable deviation. Only this class can support an official benchmark score.

**As of 2027-01-01, ATLAS has no class 4 result. No class 2 study is complete.**

A calibration, smoke test, trial run, control or replay takes the class of the study it serves.
If it compares no arms or settings, its label also says “not a comparison result”.
A trial that helps select confirmation tasks gives no confirmation result.

When a new page reports a result, add its label and index row in the same pull request.
Index a registration even when it has no result.

A new V4.0 page that reports a gain names the kind of improvement: successful delivery, underlying reasoning, distinct task coverage, error recovery or verification quality.
It writes "not measured" for a kind without evidence. It reports efficiency and consistency apart.
It credits a single mechanism only with a test that separates this mechanism.
The table in [What improved and what did not](4.0/capability-gap-review.md#what-improved-and-what-did-not) is the example.
This rule applies to new pages only. No earlier page is rewritten.

## Report index

The class applies to the work we report. A citation of another team's work keeps its original attribution.
The index also identifies results that decision records and release notes repeat.
A replay uses stored sessions, replies or runs. A comparison by replay compares arms or settings. A plain replay does not.

| Report or entry | Class | Kind of run |
| --- | --- | --- |
| [Phase 0 development tasks](phase0-development-split.md) | 1 | Calibration, not a comparison result |
| [Phase 0 prototype](p0-5-prototype-acceptance.md) | 1 | Replay of calibration sessions |
| [Phase 0 context management](p0-5-first-round.md) | 1 | Comparison |
| [Development tasks, version 4](4.0/development-split-v4-calibration.md) | 1 | Calibration, not a comparison result |
| [Agent slot choice](4.0/agent-slot-choice.md) | 1 | Comparison |
| [Agent slots with long prompts](4.0/agent-slot-long-prompts.md) | 1 | Comparison |
| [Agent slots with two sessions](4.0/agent-slot-two-sessions.md) | 1 | Comparison |
| [Edit and parse checks](4.0/apply-gate.md) | 1 | Replay |
| [Candidate selection and failed checks](4.0/candidate-path-v1.md) | 1 | Replay |
| [Capability gap review](4.0/capability-gap-review.md) | 1 | Replay |
| [Chance rate and session reach](4.0/chance-rate-and-session-reach.md) | 1 | Comparison |
| [Checks on changed files](4.0/checked-run-replay.md) | 1 | Replay |
| [Claim agreement](4.0/claim-agreement-replay.md) | 1 | Registration without a result |
| [Claim agreement results](4.0/claim-agreement-replay-result.md) | 1 | Comparison by replay |
| [Client compaction](4.0/client-compaction.md) | 1 | Replay and control |
| [Client evidence on development tasks](4.0/client-evidence-count.md) | 1 | Replay |
| [Client errors and parity of the two arms](4.0/client-errors-and-arm-parity.md) | 1 | Comparison of stored runs |
| [Rules for client facts](4.0/client-fact-rules.md) | 1 | Replay |
| [Client result rules](4.0/client-result-replay.md) | 1 | Replay |
| [Client tests across task sets](4.0/client-test-evidence-reconciliation.md) | 1 | Replay |
| [Compiled prompt](4.0/compiled-prompt.md) | 1 | Replay |
| [Compiled prompt time and harm](4.0/compiled-prompt-replay.md) | 1 | Registration without a result |
| [Compiled prompt results](4.0/compiled-prompt-replay-results.md) | 1 | Comparison by replay |
| [Context method losses](4.0/context-method-loss-classes.md) | 1 | Replay |
| [Sessions for the context replay](4.0/context-replay-session-supply.md) | 1 | Calibration, not a comparison result |
| [Context method](4.0/context-replay-test.md) | 1 | Comparison by replay |
| [Drift events](4.0/drift-event-replay.md) | 1 | Replay |
| [Early candidate rule](4.0/early-rule-count.md) | 1 | Replay |
| [Efficiency proposal, development runs](4.0/efficiency-claim-proposal.md) | 1 | Comparison of stored runs |
| [False completion measure](4.0/false-completion-measure.md) | 1 | Comparison of stored runs |
| [Signs that work has finished](4.0/end-of-work-signs.md) | 1 | Replay |
| [Endpoint differences](4.0/endpoint-differences.md) | 1 | Comparison of stored runs |
| [Evidence chain baseline](4.0/evidence-chain.md) | 1 | Replay |
| [Evidence chain early check](4.0/evidence-chain-early-check.md) | 1 | Replay |
| [Evidence chain from start to finish](4.0/evidence-chain-end-to-end.md) | 1 | Smoke test, not a comparison result |
| [Evidence chain losses](4.0/evidence-chain-loss-classes.md) | 1 | Replay |
| [Engine versions](4.0/experiment-e1-llama-pin.md) | 1 | Comparison by replay |
| [First change candidates](4.0/first-change-candidates.md) | 1 | Registration without a result |
| [First change results](4.0/first-change-candidates-results.md) | 1 | Comparison by replay |
| [Form errors by model file](4.0/form-errors-by-model-file.md) | 1 | Comparison of stored replies |
| [Gate G1](4.0/gate-g1.md) | 1 | Repeated comparison and replay results |
| [Gate G2, development runs](4.0/gate-g2.md) | 1 | Repeated comparison results |
| [Gate G2 second check, development runs](4.0/gate-g2-second-check.md) | 1 | Repeated comparison results |
| [Gate G3, development runs](4.0/gate-g3.md) | 1 | Repeated comparison results |
| [Generated token budget](4.0/generated-token-budget.md) | 1 | Comparison |
| [Held compiled prompt](4.0/held-compiled-prompt-replay.md) | 1 | Registration without a result |
| [Held compiled prompt results](4.0/held-compiled-prompt-replay-results.md) | 1 | Comparison by replay |
| [Home card time on development tasks](4.0/home-card-time.md#the-comparison) | 1 | Comparison |
| [Host prompt cache memory](4.0/host-prompt-cache-memory.md) | 1 | Comparison |
| [Integrated context method](4.0/integrated-round-context-method.md) | 1 | Registration without a result |
| [Integrated context method results](4.0/integrated-round-context-method-results.md) | 1 | Comparison |
| [Integrated evidence chain](4.0/integrated-round-evidence-chain.md) | 1 | Comparison |
| [Integrated small parts](4.0/integrated-round-small-parts.md) | 1 | Registration without a result |
| [Integrated small parts results](4.0/integrated-round-small-parts-results.md) | 1 | Comparison |
| [Compiled prompt token budget](4.0/k-and-token-budget.md) | 1 | Comparison |
| [Session ledger](4.0/ledger.md) | 1 | Replay |
| [Level 1 against the bare engine](4.0/level-1-against-bare.md) | 1 | Comparison of stored runs |
| [Level 1 check](4.0/level-1-check.md) | 1 | Registration without a result |
| [Level 1 results](4.0/level-1-check-results.md) | 1 | Comparison |
| [Second count of Level 1 findings](4.0/level-1-findings-reproduction.md) | 1 | Replay |
| [Level 1 masking](4.0/level-1-masking-check.md) | 1 | Registration without a result |
| [Level 1 masking results](4.0/level-1-masking-check-results.md) | 1 | Comparison |
| [Level 1 second round](4.0/level-1-second-round.md) | 1 | Registration without a result |
| [Level 1 second round results](4.0/level-1-second-round-results.md) | 1 | Comparison |
| [Level 1 loop checks](4.0/loop-gate-replay.md) | 1 | Comparison by replay |
| [Text check for loops](4.0/loop-text-check-replay.md) | 1 | Replay |
| [Model precision and delivery](4.0/model-checks.md) | 1 | Replay and comparison |
| [Model file selection](4.0/model-file-selection.md) | 1 | Comparison |
| [Cost of several model calls](4.0/multi-call-cost.md) | 1 | Comparison |
| [Next-step hints](4.0/next-step-replay.md) | 1 | Replay |
| [Output limit on development tasks](4.0/output-limit-test.md) | 1 | Registration without a result |
| [Output limit results](4.0/output-limit-test-results.md) | 1 | Comparison, no valid result |
| [Output limit second round](4.0/output-limit-test-second-round.md) | 1 | Registration without a result |
| [Output limit second round results](4.0/output-limit-test-second-round-results.md) | 1 | Comparison, no valid result |
| [Output limit third round](4.0/output-limit-test-third-round.md) | 1 | Registration without a result |
| [Output limit third round results](4.0/output-limit-test-third-round-results.md) | 1 | Comparison |
| [Output limit third round causes](4.0/output-limit-test-third-round-causes.md) | 1 | Replay |
| [Pipeline inventory, development runs](4.0/pipeline-inventory.md) | 1 | Repeated comparison results |
| [Plan element](4.0/plan-element.md) | 1 | Replay |
| [Plan element harm test](4.0/plan-element-replay.md) | 1 | Registration without a result |
| [Plan element results](4.0/plan-element-replay-results.md) | 1 | Comparison by replay |
| [Product masking](4.0/product-masking-replay.md) | 1 | Registration without a result |
| [Product masking results](4.0/product-masking-replay-results.md) | 1 | Comparison by replay |
| [Product masking screen](4.0/product-masking-screen.md) | 1 | Registration without a result |
| [Product masking screen results](4.0/product-masking-results.md) | 1 | Comparison |
| [Prompt cache](4.0/prompt-cache-replay.md) | 1 | Comparison by replay |
| [Proof run power, development inputs](4.0/proof-run-power.md#fitted-values) | 1 | Comparison of stored runs |
| [Final proof-run power, development inputs](4.0/proof-run-power-final.md#combined-false-completion-analysis) | 1 | Comparison of stored runs |
| [Separate check of the proof-run power, development inputs](4.0/proof-run-power-check.md#model) | 1 | Comparison of stored runs |
| [Python writes](4.0/python-write-replay.md) | 1 | Comparison by replay |
| [Python writes with new seeds](4.0/python-write-replay-repeat.md) | 1 | Comparison by replay |
| [Reasoning budget](4.0/reasoning-budget-replay.md) | 1 | Registration without a result |
| [Reasoning budget results](4.0/reasoning-budget-replay-result.md) | 1 | Replay of the baseline only |
| [Reasoning loop setting](4.0/reasoning-loop-check-fit.md) | 1 | Comparison by replay |
| [Reasoning loop gain](4.0/reasoning-loop-check-gain.md) | 1 | Registration without a result |
| [Reasoning loop gain results](4.0/reasoning-loop-check-gain-results.md) | 1 | Comparison |
| [Reasoning loop implementation](4.0/reasoning-loop-check-port.md) | 1 | Replay |
| [Reasoning loop second round](4.0/reasoning-loop-check-second-round.md) | 1 | Registration without a result |
| [Reasoning loop second round results](4.0/reasoning-loop-check-second-round-results.md) | 1 | Comparison |
| [Reasoning loop counts](4.0/reasoning-loop-count.md) | 1 | Replay |
| [Rented card speed and cost](4.0/rented-gpu-card-pilot.md) | 1 | Comparison |
| [Rented machine check](4.0/rented-gpu-worker-check.md) | 1 | Comparison by replay |
| [Requests that name the rules](4.0/rule-ask-replay.md) | 1 | Comparison by replay |
| [Saved start](4.0/saved-start.md) | 1 | Comparison |
| [Saved start repair](4.0/saved-start-repair.md) | 1 | Comparison |
| [Scratch sandbox](4.0/scratch-sandbox-review.md) | 1 | Replay |
| [Second change candidates](4.0/second-change-candidates.md) | 1 | Registration without a result |
| [Second change results](4.0/second-change-candidates-results.md) | 1 | Comparison by replay |
| [Collaboration at the second change](4.0/second-change-collaboration.md) | 1 | Replay |
| [Collaboration results](4.0/second-change-collaboration-results.md) | 1 | Comparison by replay |
| [Integrated second change round](4.0/second-change-integrated-round.md) | 1 | Replay and trial runs |
| [Session rules and repairs](4.0/session-gates.md) | 1 | Replay |
| [Invalid session index replies](4.0/session-index-invalid-replies.md) | 1 | Replay and registration |
| [Session index region text](4.0/session-index-region-text-results.md) | 1 | Comparison by replay |
| [Repaired session index](4.0/session-index-repaired-replay.md) | 1 | Registration without a result |
| [Repaired session index results](4.0/session-index-repaired-replay-results.md) | 1 | Comparison by replay |
| [Session index harm and time](4.0/session-index-replay.md) | 1 | Registration without a result |
| [Session index harm and time results](4.0/session-index-replay-results.md) | 1 | Comparison by replay |
| [Position of the current request](4.0/session-index-request-place.md) | 1 | Replay |
| [Session index](4.0/session-index.md) | 1 | Replay |
| [Session recall](4.0/session-recall.md) | 1 | Replay |
| [Task cards and session rules](4.0/session-scope.md) | 1 | Replay |
| [Task card harm test](4.0/session-scope-replay.md) | 1 | Registration without a result |
| [Task card results](4.0/session-scope-replay-results.md) | 1 | Comparison by replay |
| [One engine slot per session](4.0/session-slots.md) | 1 | Comparison |
| [Short tool view](4.0/short-tool-view-replay.md) | 1 | Registration without a result |
| [Short tool view results](4.0/short-tool-view-replay-results.md) | 1 | Comparison by replay |
| [Short tool view screen](4.0/short-tool-view-screen.md) | 1 | Comparison |
| [Silent reply check](4.0/silent-reply-check-measure.md) | 1 | Comparison by replay |
| [Silent replies](4.0/silent-reply-replay.md) | 1 | Replay |
| [Small parts on stored tasks](4.0/small-parts-count.md) | 1 | Replay |
| [Small part losses](4.0/small-parts-loss-classes.md) | 1 | Replay |
| [Superseded model file](4.0/superseded-model-file-assessment.md) | 1 | Repeated comparison and replay results |
| [Superseded model file, recount](4.0/superseded-model-file-assessment.md#recount-on-the-selected-file-2026-12-16) | 1 | Replay |
| [Text checks](4.0/text-gates.md) | 1 | Replay |
| [Facts in the final work request](4.0/transcript-fact-paper-check.md) | 1 | Replay |
| [Tuned masking](4.0/tuned-masking-replay.md) | 1 | Registration without a result |
| [Tuned masking results](4.0/tuned-masking-replay-results.md) | 1 | Comparison by replay |
| [Typed rule trial](4.0/typed-rule-trial.md) | 1 | Control, not a comparison result |
| [Verifier bench inputs](4.0/verifier-bench-registration.md) | 1 | Registration without a result |
| [Verifier bench scores](4.0/verifier-bench-run.md) | 1 | Replay |
| [Verifier bench results](4.0/verifier-bench-result.md) | 1 | Comparison |
| [Verifier failure analysis](4.0/verifier-failure-report.md) | 1 | Replay |
| [Verifier on middle steps](4.0/verifier-step-screen.md) | 1 | Replay |
| [Write and edit defects](4.0/write-defect-replay.md) | 1 | Replay |
| [Development runs in the run limit report](4.0/run-limit-causes.md#the-masking-test) | 1 | Replay |
| [Experiment L3 in the reader test](4.0/verifier-reader-test.md#the-second-table) | 1 | Replay |
| [Development runs in the verifier assessment](4.0/verifier-research-assessment.md#the-27-claims-of-l3-by-task) | 1 | Replay |
| [Confirmation tasks](confirmation-split.md) | 2 | Calibration, not a confirmation result |
| [Second calibration](4.0/confirmation-split-second-calibration.md) | 2 | Calibration, not a confirmation result |
| [Client errors of the second calibration](4.0/client-errors-and-arm-parity.md#client-errors) | 2 | Calibration, a count of errors, not a confirmation result |
| [Harness control](4.0/confirmation-split-harness-control.md) | 2 | Control, not a confirmation result |
| [Similarity with the development tasks](4.0/confirmation-split-similarity.md) | 2 | Control, not a confirmation result |
| [New long tasks](4.0/confirmation-split-long-tasks.md) | 2 | Calibration trial, not a confirmation result |
| [Changes of the medium tasks](4.0/confirmation-split-medium-changes.md) | 2 | Calibration trial, not a confirmation result |
| [Last form of the medium tasks](4.0/confirmation-split-medium-form.md) | 2 | Calibration trial, not a confirmation result |
| [New medium tasks](4.0/confirmation-split-medium-tasks.md) | 2 | Calibration trial, not a confirmation result |
| [New session scripts](4.0/confirmation-split-session-scripts.md) | 2 | Calibration trial, not a confirmation result |
| [Task properties](4.0/confirmation-split-task-properties.md) | 2 | Calibration trial, not a confirmation result |
| [Token limits](4.0/confirmation-split-token-use.md) | 2 | Calibration trial, not a confirmation result |
| [Client evidence on confirmation tasks](4.0/client-evidence-count.md) | 2 | Calibration, a count of tasks, not a confirmation result |
| [Gate G3, confirmation split](4.0/gate-g3.md#line-4-the-confirmation-split-is-frozen-and-no-atlas-arm-ran-on-it) | 2 | Calibration, not a confirmation result |
| [Home card time of the calibration](4.0/home-card-time.md#the-complete-calibration) | 2 | Calibration, not a confirmation result |
| [Proof run power, calibration inputs](4.0/proof-run-power.md#data) | 2 | Calibration, not a confirmation result |
| [Final proof-run power, calibration inputs](4.0/proof-run-power-final.md#second-calibration-inputs-and-fits) | 2 | Calibration, not a confirmation result |
| [Separate check of the proof-run power, calibration inputs](4.0/proof-run-power-check.md#model) | 2 | Calibration, not a confirmation result |
| [Superseded model file, confirmation tasks](4.0/superseded-model-file-assessment.md) | 2 | Repeated calibration results |
| [Terminal-Bench set of 40 tasks](4.0/public-benchmark-suite.md#the-terminal-bench-21-set) | 3 | Smoke test (engineering trial), not a comparison result |
| [Aider Polyglot set of 40 exercises](4.0/public-benchmark-suite.md#the-aider-polyglot-engineering-trial) | 3 | Smoke test (engineering trial), not a comparison result |
| [All 225 exercises of Aider Polyglot](4.0/public-benchmark-suite.md#the-official-aider-polyglot-evaluation) | 4 | Check of the exercises without a model, no result |
| [Timed sample of the official Aider evaluation](4.0/public-benchmark-suite.md#the-timed-sample) | 3 | Engineering trial of time and cost, not a comparison result |
| [Timed sample of Terminal-Bench 2.1](4.0/public-benchmark-suite.md#the-timed-sample-of-terminal-bench-21) | 3 | Engineering trial of time and cost, not a comparison result |
| [Repeated text in the timed Aider sample](4.0/public-benchmark-suite.md#the-repeated-text) | 3 | Engineering trial of the cause, not a comparison result |
| [Terminal-Bench 4.1](4.0/public-benchmark-suite.md#the-smoke-test-of-terminal-bench-41) | 3 | Smoke test, not a comparison result |
| [Claims on public exercises](4.0/verifier-claim-test.md) | 3 | Engineering trial, not a comparison result |
| [Output limit on public exercises](4.0/output-limit-exercises.md) | 3 | Comparison, no valid result |
| [Output limit on public exercises, second round](4.0/output-limit-exercises-second-round.md) | 3 | Comparison |
| [Return of cut reasoning](4.0/cut-reasoning-return.md) | 3 | Registration without a result |
| [Return of cut reasoning results](4.0/cut-reasoning-return-results.md) | 3 | Comparison |
| [Run limits on public exercises](4.0/run-limit-causes.md) | 3 | Comparison by replay |
| [Reader test on public agent runs](4.0/verifier-reader-test.md#the-five-comparisons) | 3 | Comparison |
| [Verifier scores on public agent runs](4.0/verifier-research-assessment.md#the-280-public-runs) | 3 | Replay |
| [Gate G2, public exercises and runs](4.0/gate-g2.md) | 3 | Repeated comparison results |
| [Gate G2 second check, public exercises and runs](4.0/gate-g2-second-check.md) | 3 | Repeated comparison results |
| [Gate G3, public exercises](4.0/gate-g3.md) | 3 | Repeated comparison results |
| [Pipeline inventory, public exercises and runs](4.0/pipeline-inventory.md) | 3 | Repeated comparison results |
| [Superseded model file, public exercises and runs](4.0/superseded-model-file-assessment.md) | 3 | Repeated replay results |
| [V3.0 ablation](ablation/README.md) | 3 | Comparison, withdrawn |
| [ADR 0014, the lens](../adr/0014-the-lens-is-removed.md) | 1 | Comparison |
| [ADR 0031, the evidence chain](../adr/0031-the-evidence-chain-leaves-release-4-0.md) | 1 | Repeated comparison results |
| [ADR 0032, the repair stages](../adr/0032-the-repair-stages-leave-release-4-0.md) | 1 | Repeated comparison results |
| [CHANGELOG, harness integrity of saved sessions](../../CHANGELOG.md#verbatim-reproduction) | 1 | Replay |
| [CHANGELOG, 8-level and 5-language tests](../../CHANGELOG.md#reliability) | 1 | Smoke test, not a comparison result |
| [CHANGELOG, V1 suite, custom tasks](../../CHANGELOG.md#100---2026-02-04) | 1 | Scored run without a comparison |
| [CHANGELOG, Terminal-Bench 2.0, second round](../../CHANGELOG.md#agent-loop-stop-killing-iteration-terminal-bench-20-round-2-2026-07-19) | 3 | Engineering trial |
| [CHANGELOG, Terminal-Bench 2.0, first round](../../CHANGELOG.md#agent-loop-hardening-from-the-terminal-bench-20-dogfood-round-2026-07-18) | 3 | Engineering trial |
| [CHANGELOG, V3.0](../../CHANGELOG.md#v30-benchmark-release) | 3 | Comparison, withdrawn |
| [CHANGELOG, 2.5.1 ablation](../../CHANGELOG.md#confirmation-ablation-embedding-source-hypothesis--strong-confirmation) | 3 | Comparison, withdrawn |
| [CHANGELOG, 2.5.0 ablation](../../CHANGELOG.md#ablation-study) | 3 | Comparison, withdrawn |
| [CHANGELOG, 2.0.0 results](../../CHANGELOG.md#benchmark-results-run-id-v2_run_20260217_125310) | 3 | Scored run without a comparison, LiveCodeBench part withdrawn |
| [CHANGELOG, V1 suite, HumanEval and MBPP](../../CHANGELOG.md#100---2026-02-04) | 3 | Scored run without a comparison |
| [Quality standard for release 4.0](4.0/quality-standard.md) | None | Evidence list, no run of a model |

## Checks and records

These pages are checks and records, not evaluations. They have no evaluation class.

- [OpenCode and Crush with the real model](4.0/client-live-run.md)
- [Stock llama.cpp conformance](4.0/engine-conformance.md)
- [One file edit in each editor with the built packages](4.0/extension-acceptance.md)
- [One harness program for both editor extensions](4.0/extension-harness-form.md)
- [The installed commands with the real model](4.0/installed-live-check.md)
- [The nightly run after a pause](4.0/nightly-pause-check.md)
- [Registered container images and model files](4.0/registered-artifacts.md)
- [Repository quality before the cleanup of release 4.0](4.0/repository-quality-audit.md)
- [Merged pull requests and linked issues, December 2, 2026](2026-12-02-linked-issues.md)
- [Check counts and baselines of October 2026](2026-10-check-counts-and-baselines.md)
