# Gate G2 of the 4.0 plan, December 2026

**Result: Gate G2 does not pass on `dev` at `cfd4a490` (D), on 2026-12-20.** Four of the five lines are true. Line 2 is not true.
Two rows of the failure table have no test: row 6 (the profile does not match) and row 13 (the engine gives no token log-probabilities).
Phase 3 does not start. Experiment V1 is the one exception, by the owner decision of 2026-12-16.
A [second check](gate-g2-second-check.md) on 2026-12-21 gives the newer result.

The gate is in Part 8, section 8.2, Phase 2, of the 4.0 plan. The plan files are not in the repository.
This page cites the plan by part and section only.
Issue: [#1177](https://github.com/inferstep/ATLAS/issues/1177). Epic: [#1134](https://github.com/inferstep/ATLAS/issues/1134).

D is `cfd4a490989316ff0d6a7e5863d4b85379795318`, the newest `dev` commit on 2026-12-20 (committed at 16:31 UTC).
Each section below gives the gate line in our own words, the result, the evidence and each command with a summary of its output.
A command ran in a checkout of D, if the section does not give a different commit.

**Mechanisms that are not in the measured configuration.** The [pipeline inventory](pipeline-inventory.md) at D has "no" in its last column for each mechanism below.
This list is information for the project owner. It is not a question, and no work waits for a reply.
[The table at D](#the-pipeline-inventory-at-d) is at the end of this page.

- Not built (40): Tool map; Profile drift event; Corrective line after repeated failures; Text gate: promised content; Text gate: deferred reply; Text gate: announced tool; Ledger; Obligations; Plan and active step; State table and file copies; Compiled prompt; Parse check of a whole-file body; Work state; Completion note; Agreement between candidates; Relatedness record; Drift event; Session map and session rules; Task cards; Session index; Rank by text match; Reference without a name; Recall on a miss; Repair after a contradiction with a session row; Session rule as a gate; Path prior; Saved start of a slot; Working set; Self-check score; End of a turn by the score; Transcript exit gates; Check sub-turn; Tool call that ATLAS composes; Trial of a candidate by the client; Compaction answer from the ledger; Return of a removed result; Live answer text; Learning from outcomes; PageRank on the session graph; Table of path probabilities.
- Off (18): Repeated tool call check; Repeated output text check; Candidate step; Checked facts (`verifier.CheckedState`); Connection of the score (the field `Score`); Stop rule after six failed checks; V3 stage: probe; V3 stage: early exit; V3 stage: number of candidates; V3 stage: PlanSearch; V3 stage: DivSampling; V3 stage: Budget Forcing; V3 stage: selection; V3 stage: PR-CoT repair; V3 stage: Refinement Loop; V3 parse check of a candidate; Steering vector; Save of the engine requests.
- Deleted (17): Reasoning loop check; Silent reply check; Short tool view; Hidden tools; Plain-text file bodies; Apply gate; Corrective line after a drift event; Rank by typed match; Rank by the session graph step; Static embeddings; Next-step hint; V3 stage: self-tests; V3 stage: sandbox test; Exit gates that need the disk or a process; Evidence request; Hold of a final reply for a check; Geometric Lens.

## Line 1: a live OpenCode run through the endpoint completes the conformance tasks

**The line.** OpenCode, connected to the endpoint with the real model, completes the conformance tasks.

**Result: true.**

**How this page reads "the conformance tasks".** The plan does not define this term.
The conformance suite of the repository sends scripted requests. OpenCode does not run it.
The repository has one task that a real client must complete through the endpoint, with a written pass rule: the task of the [live client check](client-live-run.md).
So this page reads "the conformance tasks" as that live task. The factory made this decision by Part 8, section 8.9.

**The live run at D.** The run was on 2026-12-20 on the development server, in GPU booking `gpu-SR9R5H` of 30 minutes.
The command, in a clone of D:

```
python scripts/client_smoke.py live --settings <the settings file of the nightly run> \
  --images 'ghcr.io/inferstep/{}:sha-cfd4a49' --cache <a new folder> --out <a new folder>
```

The command installs ATLAS from the images of D, makes a key with `atlas key --new`, starts `atlas serve` and connects each client with `atlas connect`.
The client gets this task: "Read color.txt and shape.txt. Tell me the color and shape."
A client passes when a later request holds the result of its read tool with the color, and its final answer holds both values.

Summary of the output (`result.json`, exit status 0, outcome `passed`):

| Item | Value |
|---|---|
| Endpoint image | the `atlas-proxy` image with the tag `sha-cfd4a49`. Its label gives commit D. The record of the run holds its digest. |
| Engine | llama.cpp `b1-1579b02`, model file `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Request with no key | refused, as the check expects (`passed`) |
| OpenCode 2.2.7 | `passed`. Three requests. Request 2 holds the result of the read tool. Answer: "The color is violet-copper-lantern and the shape is square." |
| Crush 1.0.0 | `passed`. Six requests. Request 5 holds the result of the read tool. Answer: "The color is violet-coral-lantern and the shape is square." |

The settings file gives four engine slots. It sets no steering vector, and the inventory gives the steering vector as off.
The run did not read the engine log to prove that no steering vector was loaded.
The record of the run stays on the development server, in the folder `gf440-check/out`.

**The Level 1 rounds.** Both rounds of the Level 1 check are also OpenCode runs through the endpoint, at earlier commits.
In each run, OpenCode 2.2.7 worked on a coding task through `atlas-endpoint` with the real model.
The endpoint delivered 38 of 72 runs in the [first round](level-1-check-results.md) and 84 of 144 runs in the [second round](level-1-second-round-results.md).
These rounds are not at D, so the result of this line rests on the live run above.

## Line 2: each row of the failure table has a passing test

**The line.** Each of the 14 rows of the failure table (Part 3, section 3.16) has a test, and the test passes.
This page gives "true" only if each row has a passing test or a replacement by an ADR.

**Result: not true.** Rows 6 and 13 have no code path and no test at D. The other 12 rows have passing tests.

The closing comment of [#1139](https://github.com/inferstep/ATLAS/issues/1139#issuecomment-7670205514) gives the first form of this table. The names below are the names at D.
The Go tests are in `services/proxy/internal/endpoint`.

| Row | Failure | Tests at D | Result |
|---|---|---|---|
| 1 | No API key, or a wrong key | `TestLoopbackClientKey`, `TestKeyedRoutesRefuseAMissingOrWrongKey` | pass |
| 2 | The engine is down when the request arrives | `TestEngineUnavailable`, `TestQueuedReadinessFailure`, `TestEngineDownWithMasking` | pass |
| 3 | The engine fails after the response headers left | `TestStreamFailureAfterPartialReply`. The [client records](../../../tests/conformance/stream-failures/README.md) tell how each client shows it. | pass |
| 4 | Internal error at Level 2 | `TestCandidatesReportOneLevelDownWhenTheServiceFails`, `TestCandidatesKeepTheReplyOfTheModel` | pass |
| 5 | Internal error at Level 1 | `TestLevelDownBeforeTheEngineCall`, `TestLevelDownAfterTheEngineReply`, `TestLevelDownAfterARepair`, `TestLevelDownWhenTheRepairCannotBeCounted` | pass |
| 6 | The profile does not match (event `profile_drift`) | **no test**. No code at D has this event. Owner issue: [#1182](https://github.com/inferstep/ATLAS/issues/1182). Board item: GF-1340, planned and not built at D. | no test |
| 7 | The session store cannot be written (event `store_off`, and `atlas doctor`) | `TestStoreWriteFailure`; `test_a_session_store_that_cannot_save_warns_with_store_off_and_exits_0` in `tests/atlas/doctor/test_doctor_endpoint.py` | pass |
| 8 | The parse check has no parser for the language of a file. [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) replaced the earlier row about the scratch sandbox with this row. | `test_a_file_in_another_language_is_delivered_as_not_checked` in `tests/v3-service/pipeline/test_no_run.py` | pass |
| 9 | The count limit of the stages is reached | `TestCandidatesStopAfterTheSixthFailedCheck`; `test_all_stages_share_one_count`, `test_no_model_call_ends_with_no_replacement`, `test_a_round_has_at_most_3_candidates` and `test_both_repair_stages_share_the_repairs` in `tests/v3-service/pipeline/test_request_counts.py` | pass |
| 10 | The request is larger than the window, Level 0 | `TestLevelZeroContextRejection`, `TestOverflowKeepsContextError` | pass |
| 11 | The request is larger than the window, Level 1 and 2 | `TestOverflowMaskedWithChecks`, `TestOverflowCutWithChecks` | pass |
| 12 | The client disconnects | `TestDisconnectHoldsSessionThroughReaderCleanup`, `TestCandidatesEndWhenTheClientLeaves` | pass |
| 13 | The engine gives no token log-probabilities (event `verifier_off`) | **no test**. No code at D has this event, because the turn verifier is not in the endpoint. Owner issue: [#1152](https://github.com/inferstep/ATLAS/issues/1152). Board items: GF-415, and GF-731 for the later work. | no test |
| 14 | The engine gives no token for a long time | `TestRegisteredStreamIdleIntervals`, `TestCompleteReplyStaysSilent` | pass |

Commands and their output:

- `cd services/proxy && GOTOOLCHAIN=go1.26.11 go test -count=1 -v ./internal/endpoint ./internal/session`: both packages `ok`. 232 tests pass, 0 fail, 1 is skipped.
  The skipped test is `TestRegisteredCalibrationReplay`. It needs private data, and no row uses it. Each Go test of the table is in the list of the tests that pass.
  `TestQueuedReadinessFailure` (row 2) and the tests of row 14 need Go 1.25 or newer. With Go 1.24 or older they do not run, and the command shows no failure.
- `python -m pytest -q tests/v3-service/pipeline/test_no_run.py tests/v3-service/pipeline/test_request_counts.py`: "67 passed".
- `python -m pytest -q tests/atlas/doctor/test_doctor_endpoint.py -k store_off`: "1 passed, 31 deselected".
- `grep -rn -i -E 'profile_?drift|verifier_?off' services/proxy atlas services/v3-service`: no line.

**The missing work.**

- Row 6. The closing comment of #1139 gave the row to #1182, which is Phase 3 work. But #1182 does not start before #1177 is closed, so each one waits for the other.
  Board item GF-1340 ends this wait. Its plan builds only the event and its test now, and it keeps the tool map in #1182.
- Row 13. The row needs the turn verifier in the endpoint (#1152). The verifier work stopped on 2026-12-11, when the verifier bench did not pass ([the result](verifier-bench-result.md)).
  The project owner decides the next step. GF-731 is deferred to 2027-01-08. The row gets a test with the verifier, or an ADR replaces the row.

## Line 3: each reconcile rule has a test

**The line.** Each of the nine rules of the reconcile table (Part 3, section 3.4) has a test.

**Result: true.**

Each test is in `services/proxy/internal/session`. Each test was read against its rule, and each test passes at D.

| Rule | The incoming transcript | Test at D |
|---|---|---|
| 1 | extends the newest stored path | `TestExtensionAppendsOnlyNewMessagesAcrossTwoTypedTasks` |
| 2 | is equal to a stored path that has no stored reply | `TestUnansweredRetryKeepsOnlyItsRepairs` |
| 3 | is equal to a stored path that has a stored reply | `TestAnsweredRetryGeneratesSiblingReplies` |
| 4 | has the calls of a stored path, with shorter or removed tool results | `TestShortenedAndOmittedResultsRecoverOnlyMissingFacts` |
| 5 | leaves a stored path at some message | `TestEditedBranchSelectsOnlyItsFacts` |
| 6 | has the same session key and a different start, with the summary message of the client | `TestVerifiedCompactionCarriesOnlyTheSummarizedBranch` |
| 7 | has the same session key and a different start, with no summary message | `TestChangedStartWithoutVerifiedSummaryCarriesNothing` |
| 8 | names a different model than the turn before | `TestModelChangeKeepsPathAndSelectsRequestedProfile` |
| 9 | has a fingerprint key and no stored match | `TestUnmatchedFingerprintStartsANewSession` |

The command is the Go command of line 2. Its output has the line `--- PASS` for each of the nine tests.

## Line 4: the import boundary holds, and the core works with no interface

**The line.** The core imports no interface. With the interfaces absent, the endpoint builds, passes its tests and runs.

**Result: true.**

Two check runs on D show this, and both ended with success:
["Import boundary"](https://github.com/inferstep/ATLAS/actions/runs/50650746576/job/156291502033) and ["Interfaces absent"](https://github.com/inferstep/ATLAS/actions/runs/50650746576/job/156291501955).

The two local commands give the same result:

- `python3 scripts/ci/import_boundary.py`: no output, exit status 0.
- `python3 scripts/ci/interfaces_absent.py`: exit status 0. The script removes the folder `clients` in a temporary copy.
  There, the Go build, `go vet`, the install of `atlas-endpoint` and the Go tests are `ok`, and pytest gives "1030 passed".
  The installed `atlas` starts the endpoint, and the endpoint prints "ready".

## Line 5: Level 1 is not below the bare engine in the live check

**The line.** In live runs with OpenCode, the endpoint at Level 1 does not deliver fewer tasks than the bare engine.
The test is the paired permutation test of Part 5, section 5.5: one side, level 0.10.

**Result: true, with the limits below.**

| Round | Endpoint | Bare engine | p | Result | Commit | Record |
|---|---|---|---|---|---|---|
| 1 | 38 of 72 | 44 of 72 | 7/128 (0.055) | BELOW | `129674e1` | [results](level-1-check-results.md), [#1610](https://github.com/inferstep/ATLAS/pull/1610) |
| 2 | 84 of 144 | 81 of 144 | 27/32 (0.84) | NOT BELOW | `1db62c47` | [results](level-1-second-round-results.md), [#1677](https://github.com/inferstep/ATLAS/pull/1677) |

The second round is the repair round. By Part 5, section 5.5, only the runs of a repair round decide, and no second repair round follows.

The limits:

- NOT BELOW does not prove that the two arms are equal. A round of six seeds misses a true loss of 8 points in about 4 of 10 rounds.
- This is the second look at one question. The first look gave BELOW.
- No test found the cause of the difference between the two rounds.
- Both rounds are older than D. No round ran at D, and this page starts no third round.

## The open issues of #1177 at D

Issue #1177 waits for the twenty issues #1135 to #1154. Seventeen are closed. Three are open:

| Issue | Subject | Board item | State |
|---|---|---|---|
| [#1142](https://github.com/inferstep/ATLAS/issues/1142) | The Level 1 loop gates | GF-405, later GF-768, GF-772 and GF-973 | The loop checks are in the product, and their switch is off ([the replay](loop-gate-replay.md)). GF-973 is deferred to 2027-01-05. |
| [#1146](https://github.com/inferstep/ATLAS/issues/1146) | The lens and the 3.x agent loop leave | GF-409 | The series is not complete. The lens service left the installs ([#1753](https://github.com/inferstep/ATLAS/pull/1753)), and the embedding calls left ([#1754](https://github.com/inferstep/ATLAS/pull/1754)). |
| [#1152](https://github.com/inferstep/ATLAS/issues/1152) | The turn verifier in the endpoint | GF-415, later GF-731 | The verifier work stopped. GF-731 is deferred to 2027-01-08. |

No gate line names #1142 or #1146. #1152 owns row 13 of line 2.

## Other checks on D

D has 72 check runs: 67 with success, 4 skipped and 1 failure.
The failure is ["K3s and Helm from the pins"](https://github.com/inferstep/ATLAS/actions/runs/50650746641/job/156291501713) of the install matrix. No gate line uses this check, and this page did not find its cause.

## Decisions since the Gate G1 report

Each decision below changed the evidence of this gate. The factory made each one by Part 8, section 8.9, if the row does not name the project owner.

| Decision | Effect on the evidence | Link |
|---|---|---|
| "The conformance tasks" of line 1 are the task of the live client check. | Line 1 rests on one live run at D. | this page |
| ATLAS runs no code of the model. | The row about the scratch sandbox left the failure table. Row 8 is now the parse check with no parser. | [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) |
| Row 6 goes to #1182, and row 13 goes to #1152 (decisions B and C of #1139). | #1139 closed with two rows that have no test. Line 2 is not true. | [#1139](https://github.com/inferstep/ATLAS/issues/1139#issuecomment-7670205514) |
| Row 6 gets its event and its test before Phase 3 (GF-1340). | The wait between #1182 and #1177 ends when GF-1340 merges. | this page |
| The verifier work stopped after the verifier bench did not pass. The project owner decides the next step. | Row 13 has no test, and #1152 stays open. | [the result](verifier-bench-result.md) |
| The Level 1 check got a second round with six seeds, as the repair round. | Line 5 rests on the second round only. | [the registration](level-1-second-round.md), [#1677](https://github.com/inferstep/ATLAS/pull/1677) |
| The project owner decided on 2026-12-16 that the 12 new tasks of experiment V1 come first, before Gate G2. | V1 is the one piece of Phase 3 work that can run before this gate passes. | [the amendment](candidate-path-v1.md#amendment-of-2026-12-17-a-count-on-the-12-new-tasks) |
| The project owner removed GF-405 (#1142) and GF-413 (#1150, the verifier bench) from the wait of this report on 2026-12-20. | This page was written with #1142, #1146 and #1152 open. It gives their state. | the board record of this report (GF-440) |

## Verdict and next step

**Gate G2 does not pass.** Lines 1, 3, 4 and 5 are true on D. Line 2 is not true.
Phase 3 does not start. Experiment V1 is the one exception, by the owner decision of 2026-12-16.
Issue #1177 stays open.

The missing work:

| Line | Missing work | Issue | Board item |
|---|---|---|---|
| 2, row 6 | The event `profile_drift` and its test | [#1182](https://github.com/inferstep/ATLAS/issues/1182) | GF-1340 |
| 2, row 13 | The event `verifier_off` and its test, or an ADR that replaces the row | [#1152](https://github.com/inferstep/ATLAS/issues/1152) | GF-731 |

The next step is GF-1340. Then row 13 waits for the decision of the project owner on the verifier.
When both rows have a test or a replacement, a new report checks the five lines again at the newest commit.

## The pipeline inventory at D

This is a copy of the table of the [pipeline inventory](pipeline-inventory.md) at D.

| Mechanism | Plan (part and section) | Switch | State | Reason | Result | Measured alone | In the combined configuration |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pass-through (Level 0) | Part 3, 3.2 | none | on | Base path. It has tests and no measurement of a gain. | [#1139](https://github.com/inferstep/ATLAS/issues/1139) | no | yes |
| Level switch after a fault | Part 3, 3.16 | none | on | Base path. A fault of a check or of masking sends the request down to Level 0. | [#1139](https://github.com/inferstep/ATLAS/issues/1139) | no | yes |
| Live thinking and keepalive | Part 3, 3.12 | none | on | Base path. The keepalive line comes after 15 seconds with no data. | [#1136](https://github.com/inferstep/ATLAS/issues/1136) | no | yes |
| Removal of the ATLAS lines from the returned history | Part 3, 3.12 | none | on | Base path. The model does not see the progress lines of ATLAS again. The removal also takes away the last newline of the returned reasoning text, so it changes the input of the model when no other mechanism acts. The chat template writes that newline again. On the records of the Level 1 check, the engine reused its whole last reply in 588 of 591 calls without the newline, and in 0 of 362 calls with it. A reasoning text with no ATLAS line stays unchanged. The effect on delivery is not measured. See [the count of the returned reasoning](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16). | [#1136](https://github.com/inferstep/ATLAS/issues/1136) | no | yes |
| Recognition of title calls | Part 3, 3.5 | none | on | The endpoint limits a title to 1,024 tokens. Live replay of three title calls: it kept two titles and stopped one repeating reply, which saved 3,072 tokens. | [silent-reply-replay.md](silent-reply-replay.md#phase-2-title-limit) | yes | yes |
| Recognition of compaction calls | Part 3, 3.5 | none | on | Live client runs: 20 of 20 summary requests marked, and no false mark on 192 requests. | [client-compaction.md](client-compaction.md) | yes | yes |
| Session identity and store | Part 3, 3.4 | none | on | Base path. It has tests and no measurement of a gain. | [#1138](https://github.com/inferstep/ATLAS/issues/1138) | no | yes |
| Reconcile rules | Part 3, 3.4 | none | on | Base path. They compare a request with the stored session. | [#1138](https://github.com/inferstep/ATLAS/issues/1138) | no | yes |
| Request record | Part 3, 3.13 | none | on | Base path. It records what ATLAS did, and it changes no reply. | [#1154](https://github.com/inferstep/ATLAS/issues/1154) | no | yes |
| Agent slot | Part 3, 3.15 | `AgentSlot` | on | Live engine runs: the registered rule gave a gain. It has an effect only when the engine has two slots or more. `docker-compose.yml` gives two slots. The program alone uses one. | [agent-slot-choice.md](agent-slot-choice.md) | yes | yes |
| One slot for each session | Part 3, 3.15 | `SessionSlots` | on | Live engine runs at two slots, with prompts of about 25,000 tokens and the host prompt cache off: the registered rule gave a gain. Two sessions at the same time took 84 s with the switch on and 162 s with it off. A title beside a second session waited 58 to 60 s, and 11 s with the switch off. It has an effect only when the engine has two slots or more. No run measured the switch at four slots. There, sessions with short prompts that named their own slots gave no gain in total time. | [session-slots.md](session-slots.md), [agent-slot-long-prompts.md](agent-slot-long-prompts.md), [agent-slot-two-sessions.md](agent-slot-two-sessions.md) | yes | yes |
| Token budget and overflow cut | Part 3, 3.7 | none | on | It runs with masking, and no result separates the two. | [product-masking-replay-results.md](product-masking-replay-results.md) | no | yes |
| Client profile | Part 3, 3.8 | none | on | Base path. It holds the session header and the prompts of the side calls. | [client-live-run.md](client-live-run.md) | no | yes |
| Tool map | Part 3, 3.8 | none | not built | Phase 3 builds it. The candidate step names the client tools in its code today. | [#1182](https://github.com/inferstep/ATLAS/issues/1182) | no | no |
| Profile drift event | Part 3, 3.8 | none | not built | The endpoint records no such event. A nightly job compares each new client version with the profile. | [#1182](https://github.com/inferstep/ATLAS/issues/1182) | no | no |
| Masking | Part 3, 3.7 | `Masking` | on | Paired replay: NO HARM, but it does not show better replies. The earlier live [screen](product-masking-results.md) reports harm: 22 invalid first replies with masking and 20 without it. Live runs of the prototype with masking and the reply check together: 23 of 72 delivered, against 29 for the bare engine ([first round](../p0-5-first-round.md)). The [Level 1 check](level-1-check-results.md) gives masking as a hypothesis for its loss, and not as a cause. The [masking test](level-1-masking-check-results.md) on 8 tasks gives NOT SHOWN: 37 of 72 delivered with masking on, and 37 of 72 without it. | [product-masking-replay-results.md](product-masking-replay-results.md) | yes | yes |
| Return of cut reasoning | Part 4, 4.5 | `ReturnCutReasoning` | on | Appends the cut reasoning of trailing output-limit pairs to the engine request body. Its registered round on 12 exercises gave Gain: 14 of 36 runs delivered with the switch on, and 6 of 36 with it off (p = 1/16). | [cut-reasoning-return-results.md](cut-reasoning-return-results.md) | yes | yes |
| Form checks | Part 3, 3.10 | `FormChecks` | on | Replay of recorded replies with the checks alone: they marked each faulty reply and no valid one. | [form check replay](../../../services/proxy/internal/gates/testdata/README.md#replay-result) | yes | yes |
| Private form repair | Part 3, 3.9 | `FormChecks` | on | At most two repairs. Live runs of the prototype: 146 flagged replies, 6 with a repair, and 4 of these 6 then passed. The other 140 had reached the output limit. The [Level 1 check](level-1-check-results.md) of the endpoint had 40 faulty replies in 969, and 0 repairs. No result compares the delivery with and without the repair. | [p0-5-first-round.md](../p0-5-first-round.md) | no | yes |
| Corrective line after repeated failures | Part 3, 3.9 | none | not built | The endpoint has no rule that counts the failures across turns. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Repeated tool call check | Part 3, 3.10 | `LoopChecks` | off | The switch failed the frozen rule of the loop replay. The replay decided on the output text, so this check has no result of its own. | [loop-gate-replay.md](loop-gate-replay.md) | no | no |
| Repeated output text check | Part 3, 3.10 | `LoopChecks` | off | Replay of recorded streams: the check failed the frozen rule. It stopped 23 of 29 fresh loops and cut no healthy stream. | [loop-gate-replay.md](loop-gate-replay.md) | yes | no |
| Reasoning loop check | Part 3, 3.10 | none | deleted | Live runs of the first round: NO DIFFERENCE, 41 of 72 delivered with the check and 39 of 72 without it. Live runs of the second round, with no repair call after a cut, on 11 tasks: NO DIFFERENCE, 35 of 66 delivered with the check and 37 of 66 without it. | [reasoning-loop-check-second-round-results.md](reasoning-loop-check-second-round-results.md), [reasoning-loop-check-gain-results.md](reasoning-loop-check-gain-results.md) | yes | no |
| Silent reply check | Part 3, 3.10 | none | deleted | Live model calls: 1 of 113 requests gave a silent reply, and the rule needed 10. | [silent-reply-check-measure.md](silent-reply-check-measure.md) | yes | no |
| Text gate: promised content | Part 3, 3.10 | none | not built | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Text gate: deferred reply | Part 3, 3.10 | none | not built | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Text gate: announced tool | Part 3, 3.10 | none | not built | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Ledger | Part 3, 3.6 | none | not built | Phase 3 builds it with the compiled prompt. Live runs of the prototype with the ledger, the compiled prompt and the reply check together: NO DIFFERENCE. It delivered 27 of 72 runs, and the bare engine 29. No result separates the parts. | [p0-5-first-round.md](../p0-5-first-round.md) | no | no |
| Obligations | Part 3, 3.6 | none | not built | They are a part of the ledger. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Plan and active step | Part 3, 3.6 | none | not built | Phase 3 builds and measures it. | [#1185](https://github.com/inferstep/ATLAS/issues/1185) | no | no |
| State table and file copies | Part 3b, 3b.5 | none | not built | They are a part of the ledger. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Compiled prompt | Part 3, 3.7 | none | not built | Phase 3 builds it. Live runs of the prototype with the ledger, the compiled prompt and the reply check together: NO DIFFERENCE. It delivered 27 of 72 runs, and the bare engine 29. No result separates the parts. In the [prompt cache replay](prompt-cache-replay.md), it was 3.233 seconds slower at the median on nine sessions, and the primary rule is unresolved. Its start values come from [k-and-token-budget.md](k-and-token-budget.md). | [p0-5-first-round.md](../p0-5-first-round.md) | no | no |
| Short tool view | Part 3, 3.8 | none | deleted | Live runs of the prototype: do not keep. It had 33 invalid calls, against 30 without it. | [short-tool-view-screen.md](short-tool-view-screen.md) | yes | no |
| Hidden tools | Part 3, 3.8 | none | deleted | Live runs of the prototype: do not keep. The rule keeps the hiding only when it keeps the short tool view. | [short-tool-view-screen.md](short-tool-view-screen.md) | no | no |
| Plain-text file bodies | Part 3, 3.8 | none | deleted | The entry rule failed on recorded replies: 3 of 219 calls were cut, below the limit of 2 %. The mechanism did not run. | [write-defect-replay.md](write-defect-replay.md) | no | no |
| Apply gate | Part 3, 3.10 | none | deleted | Replay of recorded edits: the prediction was correct for 245 of 253 held-out edits (96.8 %), and the rule needed 98 %. The [first replay](client-result-replay.md) gave 33 of 44. So the gate is not built. Issue [#1187](https://github.com/inferstep/ATLAS/issues/1187) is still open. | [client-fact-rules.md](client-fact-rules.md#fact-3-dropped) | yes | no |
| Parse check of a whole-file body | Part 3, 3.10 | none | not built | The endpoint has no such gate. V3 has a parse check of its own for a candidate (see the V3 rows). | [#1187](https://github.com/inferstep/ATLAS/issues/1187) | no | no |
| Work state | Part 3a, 3a.5 | none | not built | Phase 3 builds and measures it. It cannot say that a test passed or failed, because that reading rule failed its [replay](client-fact-rules.md#fact-2-dropped). A [count on stored records](end-of-work-signs.md) found no sign that the work is finished. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Completion note | Part 3, 3.11 | none | not built | Phase 3 builds and measures it. | [#1190](https://github.com/inferstep/ATLAS/issues/1190) | no | no |
| Candidate step | Part 3a, 3a.4 | `Candidates` | off | Its gain is not measured. [Experiment V1](candidate-path-v1.md) is registered to measure it. The setting `ATLAS_CANDIDATES` moves the switch. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Agreement between candidates | Part 3a, 3a.4 | none | not built | V3 has agreement by a run of code, and it runs no code for a request of the endpoint. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Relatedness record | Part 3b, 3b.8 | none | not built | The endpoint does not record the class of a target. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Drift event | Part 3b, 3b.8 | none | not built | Replay on records: the event stays a count in the event log. No code counts it today. | [drift-event-replay.md](drift-event-replay.md) | yes | no |
| Corrective line after a drift event | Part 3a, 3a.4 | none | deleted | The decision of the drift event replay: no code acts on the event, and the line gets no test. | [drift-event-replay.md](drift-event-replay.md) | no | no |
| Session map and session rules | Part 3b, 3b.5 | none | not built | They are a part of the compiled prompt. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Task cards | Part 3b, 3b.5 | none | not built | They are a part of the compiled prompt. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Session index | Part 3b, 3b.4 | none | not built | Phase 3 builds it with the rank. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Rank by text match | Part 3b, 3b.6 | none | not built | Replay on records: the full method with this rank passed its rule. The rank alone has no decision. | [context-replay-test.md](context-replay-test.md) | no | no |
| Rank by typed match | Part 3b, 3b.6 | none | deleted | Replay on records: "not built". It added 0.0 points to the text match. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Rank by the session graph step | Part 3b, 3b.6 | none | deleted | Replay on records: "not built". It added 0.0 points to the text match. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Static embeddings | Part 3b, 3b.6 | none | deleted | Replay on records: they found 0 of the 27 needs that the method misses. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Reference without a name | Part 3b, 3b.6 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Recall on a miss | Part 3b, 3b.6 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Repair after a contradiction with a session row | Part 3b, 3b.6 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Session rule as a gate | Part 3b, 3b.6 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Path prior | Part 3b, 3b.7 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Saved start of a slot | Part 3b, 3b.7 | none | not built | It needs the compiled prompt. Engine probe of save, erase and restore: 5,094 of 5,122 tokens reused, and 47.1 ms of prompt evaluation against 3,009.0 ms with a fresh cache. The restore took 0.107 seconds, and the file has 419,099,444 bytes (checkpoints off). A prompt with a changed end got no reuse. The open issue is [#1188](https://github.com/inferstep/ATLAS/issues/1188). | [prompt-cache-replay.md](prompt-cache-replay.md#probes) | yes | no |
| Next-step hint | Part 3b, 3b.7 | none | deleted | Replay on records: the entry rule failed. 67.57 % of the hints were correct (70 % needed), on 28.21 % of the steps (40 % needed). | [next-step-replay.md](next-step-replay.md) | yes | no |
| Working set | Part 3b, 3b.8 | none | not built | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Checked facts (`verifier.CheckedState`) | Part 3c, 3c.2 | none | off | No product code calls it. Replay on records: the hidden check passed at 137 of 275 "passed" states. | [checked-run-replay.md](checked-run-replay.md) | yes | no |
| Self-check score | Part 3c, 3c.2 | none | not built | The bench on recorded runs (experiment L3) failed, so the verifier work stopped. The [reader test](verifier-reader-test.md#the-result) then stopped the research on reads of text only. | [verifier-bench-result.md](verifier-bench-result.md) | yes | no |
| Connection of the score (the field `Score`) | Part 3c, 3c.3 | none | off | Only tests set the field, because the endpoint has no score. It is a function and not a switch. | [#1152](https://github.com/inferstep/ATLAS/issues/1152) | no | no |
| End of a turn by the score | Part 3c, 3c.4 | none | not built | It needs the self-check score. The bench on recorded runs failed this line of its rule. | [verifier-bench-result.md](verifier-bench-result.md) | yes | no |
| Stop rule after six failed checks | Part 3c, 3c.4 | none | off | It runs only with the candidate step. | [#1151](https://github.com/inferstep/ATLAS/issues/1151) | no | no |
| V3 stage: probe | Part 4, 4.3 | none | off | The candidate step is off. V3 takes the reply that the model already gave as its first candidate. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: early exit | Part 4, 4.3 | none | off | The candidate step is off. The stage also needs the self-check score. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: number of candidates | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: PlanSearch | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: DivSampling | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: Budget Forcing | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: selection | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: PR-CoT repair | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: Refinement Loop | Part 4, 4.3 | none | off | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 parse check of a candidate | Part 4, 4.3 | none | off | The candidate step is off. It takes the place of the sandbox test, and it reads Python only. | [#1151](https://github.com/inferstep/ATLAS/issues/1151) | no | no |
| V3 stage: self-tests | Part 4, 4.3 | none | deleted | [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md): ATLAS runs no code of the model. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: sandbox test | Part 4, 4.3 | none | deleted | [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md): ATLAS runs no code of the model. Replay on records: a run found a fault in 14 of 277 files. | [scratch-sandbox-review.md](scratch-sandbox-review.md) | yes | no |
| Transcript exit gates | Part 3, 3.10 | none | not built | LATER. A paper check read only if a transcript holds their facts. | [transcript-fact-paper-check.md](transcript-fact-paper-check.md) | no | no |
| Exit gates that need the disk or a process | Part 3, 3.10 | none | deleted | The endpoint does not see the disk or the processes of the client, so the plan does not port them. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Check sub-turn | Part 3a, 3a.5 | none | not built | LATER. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Evidence request | Part 3, 3.11 | none | deleted | The project owner removed it on 2026-11-11. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Hold of a final reply for a check | Part 3a, 3a.5 | none | deleted | The plan removed it. ATLAS holds no final reply to ask for a check. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Tool call that ATLAS composes | Part 3, 3.11 | none | not built | LATER. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Trial of a candidate by the client | Part 3a, 3a.4 | none | not built | LATER. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Compaction answer from the ledger | Part 3, 3.5 | none | not built | LATER. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Return of a removed result | Part 3, 3.7 | none | not built | LATER. | [#1183](https://github.com/inferstep/ATLAS/issues/1183) | no | no |
| Live answer text | Part 3, 3.12 | none | not built | LATER. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Learning from outcomes | Part 3b, 3b.6 | none | not built | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| PageRank on the session graph | Part 3b, 3b.6 | none | not built | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Table of path probabilities | Part 3b, 3b.7 | none | not built | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Geometric Lens | Part 4, 4.1 | none | deleted | [ADR 0014](../../adr/0014-the-lens-is-removed.md): live runs showed no gain. The 3.x code stays on `dev` until its removal series. | [#1146](https://github.com/inferstep/ATLAS/issues/1146) | yes | no |
| Steering vector | Part 4, 4.2 | none | off | The endpoint does not set it. The engine still loads the vector file when the install has one, and the install script on a GPU makes one. | [#239](https://github.com/inferstep/ATLAS/issues/239) | no | no |
| Save of the engine requests | Part 3, 3.13 | `SaveEngineRequests` | off | It is a debug switch and not a mechanism. | [#1154](https://github.com/inferstep/ATLAS/issues/1154) | no | no |
