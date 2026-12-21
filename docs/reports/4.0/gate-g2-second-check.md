# Gate G2 of the 4.0 plan, second check, December 2026

**Result: Gate G2 passes on `dev` at `9d58f205887d7386fc90ac96eadc7cb3e066332e` (D), on 2026-12-21.** All five lines are true.
Line 5 is true with limits: its deciding round ran at an older commit, and two switches changed after that round. See [the limits](#line-5-level-1-is-not-below-the-bare-engine-in-the-live-check).
In line 2, an architecture decision record (ADR) replaces row 13 of the failure table. The tests of that record pass.

The [first check](gate-g2.md) was on 2026-12-20 at `cfd4a490`. There the gate did not pass, because rows 6 and 13 of the failure table had no test.
The gate is in Part 8, section 8.2, Phase 2, of the 4.0 plan. The plan files are not in the repository.
This page cites the plan by part and section only.
Issue: [#1177](https://github.com/inferstep/ATLAS/issues/1177). Epic: [#1134](https://github.com/inferstep/ATLAS/issues/1134).

D was the newest `dev` commit when this check started on 2026-12-21 (committed at 21:01 UTC).
Each section below gives the gate line in our own words, the result, the evidence and each command with a summary of its output.
Each command ran again in a checkout of D. No result is a copy from the first check.

**Mechanisms that are not in the measured configuration.** The [pipeline inventory](pipeline-inventory.md) at D has "no" in its last column for each mechanism below.
This list is information for the project owner. It is not a question, and no work waits for a reply.
[The table at D](#the-pipeline-inventory-at-d) is at the end of this page.

- Not built (43): Tool map; Corrective line after repeated failures; Text gate: promised content; Text gate: deferred reply; Text gate: announced tool; Ledger; Obligations; Plan and active step; State table and file copies; Compiled prompt; Short tool view; Hidden tools; Plain-text file bodies; Parse check of a whole-file body; Work state; Completion note; Agreement between candidates; Relatedness record; Drift event; Session map and session rules; Task cards; Session index; Rank by text match; Reference without a name; Recall on a miss; Repair after a contradiction with a session row; Session rule as a gate; Path prior; Saved start of a slot; Next-step hint; Working set; Self-check score; End of a turn by the score; Transcript exit gates; Check sub-turn; Tool call that ATLAS composes; Trial of a candidate by the client; Compaction answer from the ledger; Return of a removed result; Live answer text; Learning from outcomes; PageRank on the session graph; Table of path probabilities.
- Off (19): Profile drift event; Repeated tool call check; Repeated output text check; Candidate step; Checked facts (`verifier.CheckedState`); Connection of the score (the field `Score`); Stop rule after six failed checks; V3 stage: probe; V3 stage: early exit; V3 stage: number of candidates; V3 stage: PlanSearch; V3 stage: DivSampling; V3 stage: Budget Forcing; V3 stage: selection; V3 stage: PR-CoT repair; V3 stage: Refinement Loop; V3 parse check of a candidate; Steering vector; Save of the engine requests.
- Deleted (13): Reasoning loop check; Silent reply check; Apply gate; Corrective line after a drift event; Rank by typed match; Rank by the session graph step; Static embeddings; V3 stage: self-tests; V3 stage: sandbox test; Exit gates that need the disk or a process; Evidence request; Hold of a final reply for a check; Geometric Lens.

## Line 1: a live OpenCode run through the endpoint completes the conformance tasks

**The line.** OpenCode, connected to the endpoint with the real model, completes the conformance tasks.

**Result: true.**

**How this page reads "the conformance tasks".** The plan does not define this term.
This page keeps the reading of the first check: the term means the task of the [live client check](client-live-run.md).
That is the one task of the repository that a real client must complete through the endpoint, with a written pass rule.
The conformance suite sends scripted requests, and OpenCode does not run it. The factory made this decision by Part 8, section 8.9.

**The live run at D.** The run was on 2026-12-21 on the development server, in GPU booking `gpu-TEBZBW` of 30 minutes.
The command, in a clone of D:

```
python scripts/client_smoke.py live --settings <the settings file of the nightly run> \
  --images 'ghcr.io/inferstep/{}:sha-9d58f20' --cache <a new folder> --out <a new folder>
```

The command installs ATLAS from the images of D, makes a key, starts the endpoint and connects each client with `atlas connect`.
The client gets this task: "Read color.txt and shape.txt. Tell me the color and shape."
A client passes when a later request holds the result of its read tool with the color, and its final answer holds both values.

Summary of the output (`result.json`, exit status 0, outcome `passed`):

| Item | Value |
|---|---|
| Endpoint image | the `atlas-proxy` image with the tag `sha-9d58f20`. Its label gives commit D. The record of the run holds its digest. |
| Engine | llama.cpp `b1-1579b02`, model file `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Request with no key | refused, as the check expects (`passed`) |
| OpenCode 2.2.7 | `passed`. Two requests. Request 2 holds the result of the read tool. Answer: `The color is **falcon-violet-copper** and the shape is a **square**.` |
| Crush 1.0.0 | `passed`. Six requests. Request 5 holds the result of the read tool. Answer: `The color is pebble-saffron-maple and the shape is square.` |

This is one run with one short task. It shows that the path works at D, and it measures no delivery rate.
The settings file of the run does not set `ATLAS_CONTROL_VECTOR`.
At D, the start script of the engine (`services/inference/entrypoint-v3.1.sh`) loads a steering vector only if that variable names a file.
Nobody read the engine log of the run, so the log does not confirm that no steering vector was loaded.
The record of the run stays on the development server, in the folder `gf440-second-check/out`.

## Line 2: each row of the failure table has a passing test

**The line.** Each of the 14 rows of the failure table (Part 3, section 3.16) has a test, and the test passes.
This page gives "true" only if each row has a passing test or a replacement by an ADR.

**Result: true.** Thirteen rows have passing tests. ADR 0028 replaces row 13.

Each test was read against its row. `git grep` at D finds each test name.
The Go tests are in `services/proxy/internal/endpoint`.

| Row | Failure | Tests at D | Result |
|---|---|---|---|
| 1 | No API key, or a wrong key | `TestLoopbackClientKey`, `TestKeyedRoutesRefuseAMissingOrWrongKey` | pass |
| 2 | The engine is down when the request arrives | `TestEngineUnavailable`, `TestQueuedReadinessFailure`, `TestEngineDownWithMasking` | pass |
| 3 | The engine fails after the response headers left | `TestStreamFailureAfterPartialReply`. The [client records](../../../tests/conformance/stream-failures/README.md) tell how each client shows it. | pass |
| 4 | Internal error at Level 2 | `TestCandidatesReportOneLevelDownWhenTheServiceFails`, `TestCandidatesKeepTheReplyOfTheModel` | pass |
| 5 | Internal error at Level 1 | `TestLevelDownBeforeTheEngineCall`, `TestLevelDownAfterTheEngineReply`, `TestLevelDownAfterARepair`, `TestLevelDownWhenTheRepairCannotBeCounted` | pass |
| 6 | The profile does not match (event `profile_drift`) | `TestProfileDriftRunsTheRequestAtLevelOne` in `services/proxy/internal/endpoint/candidates_test.go` | pass |
| 7 | The session store cannot be written (event `store_off`, and `atlas doctor`) | `TestStoreWriteFailure`; `test_a_session_store_that_cannot_save_warns_with_store_off_and_exits_0` in `tests/atlas/doctor/test_doctor_endpoint.py` | pass |
| 8 | A file is in a language that the parse check cannot read. [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) replaced the earlier row about the scratch sandbox with this row. | `test_a_file_in_another_language_is_delivered_as_not_checked` in `tests/v3-service/pipeline/test_no_run.py` | pass |
| 9 | The count limit of the stages is reached | `TestCandidatesStopAfterTheSixthFailedCheck`; `test_all_stages_share_one_count`, `test_no_model_call_ends_with_no_replacement`, `test_a_round_has_at_most_3_candidates` and `test_both_repair_stages_share_the_repairs` in `tests/v3-service/pipeline/test_request_counts.py` | pass |
| 10 | The request is larger than the window, Level 0 | `TestLevelZeroContextRejection`, `TestOverflowKeepsContextError` | pass |
| 11 | The request is larger than the window, Level 1 and 2 | `TestOverflowMaskedWithChecks`, `TestOverflowCutWithChecks` | pass |
| 12 | The client disconnects | `TestDisconnectHoldsSessionThroughReaderCleanup`, `TestCandidatesEndWhenTheClientLeaves` | pass |
| 13 | The engine gives no token log-probabilities | [ADR 0028](../../adr/0028-runtime-token-scores.md) replaces this row. Its tests: `test_matching_service_token_reaches_v3_and_delivers_replacement` in `tests/e2e/test_endpoint_v3_auth.py`; `test_chat_returns_each_file_result_to_the_endpoint` and `test_endpoint_forwards_the_token_score_fields_of_the_client` in `tests/e2e/test_chat.py`; the tests of `tests/contracts/test_token_logprobs.py` | replaced, tests pass |
| 14 | The engine is silent for a long time | `TestRegisteredStreamIdleIntervals`, `TestCompleteReplyStaysSilent` | pass |

Notes on three rows:

- Row 6. The endpoint compares the tools only when the candidate step is on. That switch is off by default.
  With the switch off, each request already runs at Level 1 or lower, so there is no level to leave and no event. The test has a case for this.
- Row 9. The endpoint has no score at D. So, when no candidate passes, V3 gives no replacement, and the client gets the reply of the model.
- Row 13. ATLAS asks the engine for no token log-probabilities and uses none, so their absence changes no reply.
  The first runtime change that asks for them must bring back the row, with its event and its test.

Commands and their output:

| Command | Passed | Failed | Skipped |
|---|---|---|---|
| `cd services/proxy && GOTOOLCHAIN=go1.26.11 go test -count=1 -v ./internal/endpoint ./internal/session` | 233 | 0 | 1 |
| `python -m pytest -q tests/v3-service/pipeline/test_no_run.py tests/v3-service/pipeline/test_request_counts.py` | 67 | 0 | 0 |
| `python -m pytest -q tests/atlas/doctor/test_doctor_endpoint.py -k store_off` | 1 (31 not selected) | 0 | 0 |
| `python -m pytest -q -rs tests/e2e/test_endpoint_v3_auth.py tests/e2e/test_chat.py` | 13 | 0 | 0 |
| `python -m pytest -q tests/contracts/test_token_logprobs.py` | 3 | 0 | 0 |

The skipped test is `TestRegisteredCalibrationReplay`. It needs private data, and no row uses it. Each Go test of the table has a `--- PASS` line.
`TestQueuedReadinessFailure` (row 2) and the tests of row 14 need Go 1.25 or newer. With an older Go they do not run, and the command shows no failure.
The tests of `tests/e2e` build the endpoint from the checkout, so they tested the program of D.

## Line 3: each reconcile rule has a test

**The line.** Each of the nine rules of the reconcile table (Part 3, section 3.4) has a test.

**Result: true.**

Each test is in `services/proxy/internal/session`. Each test was read against its rule, and each test passes at D.

| Rule | The incoming transcript | Test at D |
|---|---|---|
| 1 | extends the newest stored path | `TestExtensionAppendsOnlyNewMessagesAcrossTwoTypedTasks` |
| 2 | repeats a stored path, and the store holds no reply for it | `TestUnansweredRetryKeepsOnlyItsRepairs` |
| 3 | repeats a stored path, and the store holds a reply for it | `TestAnsweredRetryGeneratesSiblingReplies` |
| 4 | has the calls of a stored path, with shorter or removed tool results | `TestShortenedAndOmittedResultsRecoverOnlyMissingFacts` |
| 5 | leaves a stored path at some message | `TestEditedBranchSelectsOnlyItsFacts` |
| 6 | starts differently under the same session key, and holds the summary message of the client | `TestVerifiedCompactionCarriesOnlyTheSummarizedBranch` |
| 7 | starts differently under the same session key, and holds no summary message | `TestChangedStartWithoutVerifiedSummaryCarriesNothing` |
| 8 | names a different model than the turn before | `TestModelChangeKeepsPathAndSelectsRequestedProfile` |
| 9 | has a fingerprint key and no stored match | `TestUnmatchedFingerprintStartsANewSession` |

The command is the Go command of line 2. Its output has the line `--- PASS` for each of the nine tests.

## Line 4: the import boundary holds, and the core works with no interface

**The line.** The core imports no interface. With the interfaces absent, the endpoint builds, passes its tests and runs.

**Result: true.**

Two check runs on D show this, and both ended with success:
["Import boundary"](https://github.com/inferstep/ATLAS/actions/runs/50898246582/job/157111744539) and ["Interfaces absent"](https://github.com/inferstep/ATLAS/actions/runs/50898246582/job/157111744524).

The two local commands give the same result:

- `python3 scripts/ci/import_boundary.py`: no output, exit status 0.
- `python3 scripts/ci/interfaces_absent.py`: exit status 0. The script removes the folder `clients` in a temporary copy.
  There, the Go build, `go vet`, the install of `atlas-endpoint` and the Go tests are `ok`, and pytest gives "1026 passed".
  The installed `atlas` starts the endpoint, and the endpoint prints "ready".

## Line 5: Level 1 is not below the bare engine in the live check

**The line.** In live runs with OpenCode, the endpoint at Level 1 does not deliver fewer tasks than the bare engine.
The test is the paired permutation test of Part 5, section 5.5: one side, level 0.10.

**Result: true, with the limits below.**

| Round | Endpoint | Bare engine | p | Result | Commit | Record |
|---|---|---|---|---|---|---|
| 1 | 38 of 72 | 44 of 72 | 7/128 (0.055) | BELOW | `129674e1` | [results](level-1-check-results.md), [#1610](https://github.com/inferstep/ATLAS/pull/1610) |
| 2 | 84 of 144 | 81 of 144 | 27/32 (0.84) | NOT BELOW | `1db62c47` | [results](level-1-second-round-results.md), [#1677](https://github.com/inferstep/ATLAS/pull/1677) |

The second round is the repair round. By Part 5, section 5.5, it decides alone, and no second repair round follows.

The limits:

- NOT BELOW does not prove that the two arms are equal. A round of six seeds misses a true loss of 8 points in about 4 of 10 rounds.
- This is the second look at one question. The first look gave BELOW. Two looks make a wrong pass more probable than one look.
- No cause of the difference between the two rounds is known.
- No round ran at D. This page starts no new round.
- Two switch positions in `services/proxy/cmd/atlas-endpoint/main.go` changed between `1db62c47` and D:

| Switch | At `1db62c47` | At D | Evidence for the change |
|---|---|---|---|
| `ReturnCutReasoning` | not there | on | Its registered round gave Gain: 14 of 36 runs delivered with the switch on, and 6 of 36 with it off, p = 1/16 ([results](cut-reasoning-return-results.md)). |
| `SessionSlots` | not there | on | It gives each session its own engine slot. Two sessions at the same time then need about half the time ([results](session-slots.md)). |

The switch `ReasoningLoops` was off at `1db62c47`, and its code is deleted at D. So its effect did not change.
Other code of the endpoint also changed after `1db62c47`, for example the paths of Level 0 ([#1756](https://github.com/inferstep/ATLAS/pull/1756)).

**No round compared the switch positions of D with the bare engine.** The round of `ReturnCutReasoning` compared the endpoint with the switch on and off.
So line 5 rests on the second round at `1db62c47`, and not on a measurement of D.

## The open issues of #1177 at D

Issue #1177 waits for the twenty issues #1135 to #1154. Eighteen are closed. Two are open:

| Issue | Subject | State | Does a gate line need it? |
|---|---|---|---|
| [#1142](https://github.com/inferstep/ATLAS/issues/1142) | The Level 1 loop gates | The loop checks are in the product, and their switch is off ([the replay](loop-gate-replay.md)). Board item GF-973 is deferred to 2027-01-05. | No |
| [#1152](https://github.com/inferstep/ATLAS/issues/1152) | The turn verifier in the endpoint | The verifier work stopped ([the bench](verifier-bench-result.md)). Board item GF-731 is deferred to 2027-01-08. | No. It owned row 13 of line 2, and ADR 0028 replaces that row. |

Issue [#1146](https://github.com/inferstep/ATLAS/issues/1146) (the lens and the 3.x agent loop leave) was open at the first check. It closed on 2026-12-21.

## Other checks on D

D has 73 check runs: 69 with success, 4 skipped and 0 failures.
The four skipped runs are the alias tag of the images, the build check of a pull request, the upload of the coverage and the upload of the test results. No gate line uses them.

## Decisions since the first check

The factory made each decision by Part 8, section 8.9.

| Decision | Effect on the evidence | Link |
|---|---|---|
| Row 6 gets its event and its test before Phase 3. The tool map stays in [#1182](https://github.com/inferstep/ATLAS/issues/1182). | Row 6 has a passing test. | [#1767](https://github.com/inferstep/ATLAS/pull/1767) |
| An ADR replaces row 13, because ATLAS asks for no token log-probabilities. | Row 13 needs no turn verifier. Tests hold the decision. | [ADR 0028](../../adr/0028-runtime-token-scores.md), [#1796](https://github.com/inferstep/ATLAS/pull/1796) |
| Line 5 gets no new round. | Line 5 keeps the result of the repair round, with the limits above. | this page |

## Verdict and next step

**Gate G2 passes.** Lines 1, 2, 3, 4 and 5 are true on D, and line 5 has the limits above.
No work is missing for a gate line. Issue #1177 can close, and the work of Phase 3 can start.
Issues #1134, #1142 and #1152 stay open.

## The pipeline inventory at D

This is a copy of the table of the [pipeline inventory](pipeline-inventory.md) at D.

| Mechanism | Plan (part and section) | Switch | State | State by ADR 0027 | Reason | Result | Measured alone | In the combined configuration |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Pass-through (Level 0) | Part 3, 3.2 | none | on | no change | Base path. It has tests and no measurement of a gain. | [#1139](https://github.com/inferstep/ATLAS/issues/1139) | no | yes |
| Level switch after a fault | Part 3, 3.16 | none | on | no change | Base path. A fault of a check or of masking sends the request down to Level 0. | [#1139](https://github.com/inferstep/ATLAS/issues/1139) | no | yes |
| Live thinking and keepalive | Part 3, 3.12 | none | on | no change | Base path. The keepalive line comes after 15 seconds with no data. | [#1136](https://github.com/inferstep/ATLAS/issues/1136) | no | yes |
| Removal of the ATLAS lines from the returned history | Part 3, 3.12 | none | on | no change | Base path. The model does not see the progress lines of ATLAS again. The removal also takes away the last newline of the returned reasoning text, so it changes the input of the model when no other mechanism acts. The chat template writes that newline again. On the records of the Level 1 check, the engine reused its whole last reply in 588 of 591 calls without the newline, and in 0 of 362 calls with it. A reasoning text with no ATLAS line stays unchanged. The effect on delivery is not measured. See [the count of the returned reasoning](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16). | [#1136](https://github.com/inferstep/ATLAS/issues/1136) | no | yes |
| Recognition of title calls | Part 3, 3.5 | none | on | no change | The endpoint limits a title to 1,024 tokens. Live replay of three title calls: it kept two titles and stopped one repeating reply, which saved 3,072 tokens. | [silent-reply-replay.md](silent-reply-replay.md#phase-2-title-limit) | yes | yes |
| Recognition of compaction calls | Part 3, 3.5 | none | on | no change | Live client runs: 20 of 20 summary requests marked, and no false mark on 192 requests. | [client-compaction.md](client-compaction.md) | yes | yes |
| Session identity and store | Part 3, 3.4 | none | on | no change | Base path. It has tests and no measurement of a gain. | [#1138](https://github.com/inferstep/ATLAS/issues/1138) | no | yes |
| Reconcile rules | Part 3, 3.4 | none | on | no change | Base path. They compare a request with the stored session. | [#1138](https://github.com/inferstep/ATLAS/issues/1138) | no | yes |
| Request record | Part 3, 3.13 | none | on | no change | Base path. It records what ATLAS did, and it changes no reply. | [#1154](https://github.com/inferstep/ATLAS/issues/1154) | no | yes |
| Agent slot | Part 3, 3.15 | `AgentSlot` | on | no change | Live engine runs: the registered rule gave a gain. It has an effect only when the engine has two slots or more. `docker-compose.yml` gives two slots. The program alone uses one. | [agent-slot-choice.md](agent-slot-choice.md) | yes | yes |
| One slot for each session | Part 3, 3.15 | `SessionSlots` | on | no change | Live engine runs at two slots, with prompts of about 25,000 tokens and the host prompt cache off: the registered rule gave a gain. Two sessions at the same time took 84 s with the switch on and 162 s with it off. A title beside a second session waited 58 to 60 s, and 11 s with the switch off. It has an effect only when the engine has two slots or more. No run measured the switch at four slots. There, sessions with short prompts that named their own slots gave no gain in total time. | [session-slots.md](session-slots.md), [agent-slot-long-prompts.md](agent-slot-long-prompts.md), [agent-slot-two-sessions.md](agent-slot-two-sessions.md) | yes | yes |
| Token budget and overflow cut | Part 3, 3.7 | none | on | no change | It runs with masking, and no result separates the two. | [product-masking-replay-results.md](product-masking-replay-results.md) | no | yes |
| Client profile | Part 3, 3.8 | none | on | no change | Base path. It holds the session header and the prompts of the side calls. | [client-live-run.md](client-live-run.md) | no | yes |
| Tool map | Part 3, 3.8 | none | not built | no change | Phase 3 builds it. The candidate step names the client tools in its code today. | [#1182](https://github.com/inferstep/ATLAS/issues/1182) | no | no |
| Profile drift event | Part 3, 3.8 | none | off | no change | The tool-set match in front of the candidate step is built (`TestProfileDriftRunsTheRequestAtLevelOne`) and runs only when `Candidates` is on. [#1182](https://github.com/inferstep/ATLAS/issues/1182) still owns `toolmap`, the recognizers, the result parsers and the drift watch. | [#1182](https://github.com/inferstep/ATLAS/issues/1182) | no | no |
| Masking | Part 3, 3.7 | `Masking` | on | no change | Paired replay: NO HARM, but it does not show better replies. The earlier live [screen](product-masking-results.md) reports harm: 22 invalid first replies with masking and 20 without it. Live runs of the prototype with masking and the reply check together: 23 of 72 delivered, against 29 for the bare engine ([first round](../p0-5-first-round.md)). The [Level 1 check](level-1-check-results.md) gives masking as a hypothesis for its loss, and not as a cause. The [masking test](level-1-masking-check-results.md) on 8 tasks gives NOT SHOWN: 37 of 72 delivered with masking on, and 37 of 72 without it. | [product-masking-replay-results.md](product-masking-replay-results.md) | yes | yes |
| Return of cut reasoning | Part 4, 4.5 | `ReturnCutReasoning` | on | no change | Appends the cut reasoning of trailing output-limit pairs to the engine request body. Its registered round on 12 exercises gave Gain: 14 of 36 runs delivered with the switch on, and 6 of 36 with it off (p = 1/16). It is a part of the Level 1 arm and of the integrated arm of each later round. | [cut-reasoning-return-results.md](cut-reasoning-return-results.md) | yes | yes |
| Form checks | Part 3, 3.10 | `FormChecks` | on | no change | Replay of recorded replies with the checks alone: they marked each faulty reply and no valid one. | [form check replay](../../../services/proxy/internal/gates/testdata/README.md#replay-result) | yes | yes |
| Private form repair | Part 3, 3.9 | `FormChecks` | on | no change | At most two repairs. Live runs of the prototype: 146 flagged replies, 6 with a repair, and 4 of these 6 then passed. The other 140 had reached the output limit. The [Level 1 check](level-1-check-results.md) of the endpoint had 40 faulty replies in 969, and 0 repairs. No result compares the delivery with and without the repair. | [p0-5-first-round.md](../p0-5-first-round.md) | no | yes |
| Corrective line after repeated failures | Part 3, 3.9 | none | not built | no change | The endpoint has no rule that counts the failures across turns. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Repeated tool call check | Part 3, 3.10 | `LoopChecks` | off | off, eligible for an integrated test | The switch failed the frozen rule of the loop replay. The replay decided on the output text, so this check has no result of its own. Eligible: a replay number stopped it. | [loop-gate-replay.md](loop-gate-replay.md) | no | no |
| Repeated output text check | Part 3, 3.10 | `LoopChecks` | off | off, eligible for an integrated test | Replay of recorded streams: the check failed the frozen rule. It stopped 23 of 29 fresh loops and cut no healthy stream. Eligible: a replay number stopped it. | [loop-gate-replay.md](loop-gate-replay.md) | yes | no |
| Reasoning loop check | Part 3, 3.10 | none | deleted | deleted, eligible for an integrated test | Live runs of the first round: NO DIFFERENCE, 41 of 72 delivered with the check and 39 of 72 without it. Live runs of the second round, with no repair call after a cut, on 11 tasks: NO DIFFERENCE, 35 of 66 delivered with the check and 37 of 66 without it. Eligible: both results are NO DIFFERENCE. | [reasoning-loop-check-second-round-results.md](reasoning-loop-check-second-round-results.md), [reasoning-loop-check-gain-results.md](reasoning-loop-check-gain-results.md) | yes | no |
| Silent reply check | Part 3, 3.10 | none | deleted | deleted, eligible for an integrated test | Live model calls: 1 of 113 requests gave a silent reply, and the rule needed 10. Eligible: a count of requests stopped it, not a delivery result. | [silent-reply-check-measure.md](silent-reply-check-measure.md) | yes | no |
| Text gate: promised content | Part 3, 3.10 | none | not built | no change | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Text gate: deferred reply | Part 3, 3.10 | none | not built | no change | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Text gate: announced tool | Part 3, 3.10 | none | not built | no change | Phase 3 ports and measures it. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Ledger | Part 3, 3.6 | none | not built | not built, eligible for an integrated test | Phase 3 builds it with the compiled prompt. Live runs of the prototype with the ledger, the compiled prompt and the reply check together: NO DIFFERENCE. It delivered 27 of 72 runs, and the bare engine 29. No result separates the parts. Eligible: the result of the prototype is NO DIFFERENCE. | [p0-5-first-round.md](../p0-5-first-round.md) | no | no |
| Obligations | Part 3, 3.6 | none | not built | no change | They are a part of the ledger. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Plan and active step | Part 3, 3.6 | none | not built | no change | Phase 3 builds and measures it. | [#1185](https://github.com/inferstep/ATLAS/issues/1185) | no | no |
| State table and file copies | Part 3b, 3b.5 | none | not built | no change | They are a part of the ledger. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Compiled prompt | Part 3, 3.7 | none | not built | not built, eligible for an integrated test | Phase 3 builds it. Live runs of the prototype with the ledger, the compiled prompt and the reply check together: NO DIFFERENCE. It delivered 27 of 72 runs, and the bare engine 29. No result separates the parts. In the [prompt cache replay](prompt-cache-replay.md), it was 3.233 seconds slower at the median on nine sessions, and the primary rule is unresolved. Its start values come from [k-and-token-budget.md](k-and-token-budget.md). Eligible: the result of the prototype is NO DIFFERENCE. | [p0-5-first-round.md](../p0-5-first-round.md) | no | no |
| Short tool view | Part 3, 3.8 | none | not built | not built, eligible for an integrated test | Live runs of the prototype: do not keep. It had 33 invalid calls, against 30 without it. Eligible: a count of invalid calls stopped it. The state was "deleted" before 2026-12-20. It is "not built": the [assessment](superseded-model-file-assessment.md#results-deferred-to-phase-3-planning-d) defers the decision to the planning of Phase 3, and the endpoint never had code for it. | [short-tool-view-screen.md](short-tool-view-screen.md) | yes | no |
| Hidden tools | Part 3, 3.8 | none | not built | not built, eligible for an integrated test | Live runs of the prototype: do not keep. The rule keeps the hiding only when it keeps the short tool view. Eligible: the count that stopped the short tool view stopped it. The state was "deleted" before 2026-12-20. It is "not built": the [assessment](superseded-model-file-assessment.md#results-deferred-to-phase-3-planning-d) defers the decision to the planning of Phase 3, and the endpoint never had code for it. | [short-tool-view-screen.md](short-tool-view-screen.md) | no | no |
| Plain-text file bodies | Part 3, 3.8 | none | not built | not built, eligible for an integrated test | The entry rule failed on recorded replies: 3 of 219 calls were cut, below the limit of 2 %. The mechanism did not run. Eligible: a replay number stopped it. The state was "deleted" before 2026-12-20. It is "not built": the [assessment](superseded-model-file-assessment.md#results-deferred-to-phase-3-planning-d) defers the decision to the planning of Phase 3, and the endpoint never had code for it. | [write-defect-replay.md](write-defect-replay.md) | no | no |
| Apply gate | Part 3, 3.10 | none | deleted | deleted, eligible for an integrated test | Replay of recorded edits: the prediction was correct for 245 of 253 held-out edits (96.8 %), and the rule needed 98 %. The [first replay](client-result-replay.md) gave 33 of 44. So the gate is not built. Issue [#1187](https://github.com/inferstep/ATLAS/issues/1187) is still open. Eligible: a replay number stopped it. | [client-fact-rules.md](client-fact-rules.md#fact-3-dropped) | yes | no |
| Parse check of a whole-file body | Part 3, 3.10 | none | not built | no change | The endpoint has no such gate. V3 has a parse check of its own for a candidate (see the V3 rows). | [#1187](https://github.com/inferstep/ATLAS/issues/1187) | no | no |
| Work state | Part 3a, 3a.5 | none | not built | no change | Phase 3 builds and measures it. It cannot say that a test passed or failed, because that reading rule failed its [replay](client-fact-rules.md#fact-2-dropped). A [count on stored records](end-of-work-signs.md) found no sign that the work is finished. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Completion note | Part 3, 3.11 | none | not built | no change | Phase 3 builds and measures it. | [#1190](https://github.com/inferstep/ATLAS/issues/1190) | no | no |
| Candidate step | Part 3a, 3a.4 | `Candidates` | off | off, eligible for an integrated test | Its gain is not measured. [Experiment V1](candidate-path-v1.md) is registered to measure it. The setting `ATLAS_CANDIDATES` moves the switch. Eligible: the result of V1 is Not tested. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Agreement between candidates | Part 3a, 3a.4 | none | not built | no change | V3 has agreement by a run of code, and it runs no code for a request of the endpoint. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Relatedness record | Part 3b, 3b.8 | none | not built | no change | The endpoint does not record the class of a target. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Drift event | Part 3b, 3b.8 | none | not built | no change | Replay on records: the event stays a count in the event log. No code counts it today. | [drift-event-replay.md](drift-event-replay.md) | yes | no |
| Corrective line after a drift event | Part 3a, 3a.4 | none | deleted | deleted, eligible for an integrated test | The decision of the drift event replay: no code acts on the event, and the line gets no test. Eligible: a replay decision stopped it. | [drift-event-replay.md](drift-event-replay.md) | no | no |
| Session map and session rules | Part 3b, 3b.5 | none | not built | no change | They are a part of the compiled prompt. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Task cards | Part 3b, 3b.5 | none | not built | no change | They are a part of the compiled prompt. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Session index | Part 3b, 3b.4 | none | not built | no change | Phase 3 builds it with the rank. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Rank by text match | Part 3b, 3b.6 | none | not built | no change | Replay on records: the full method with this rank passed its rule. The rank alone has no decision. | [context-replay-test.md](context-replay-test.md) | no | no |
| Rank by typed match | Part 3b, 3b.6 | none | deleted | deleted, eligible for an integrated test | Replay on records: "not built". It added 0.0 points to the text match. Eligible: a replay number stopped it. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Rank by the session graph step | Part 3b, 3b.6 | none | deleted | deleted, eligible for an integrated test | Replay on records: "not built". It added 0.0 points to the text match. Eligible: a replay number stopped it. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Static embeddings | Part 3b, 3b.6 | none | deleted | deleted, eligible for an integrated test | Replay on records: they found 0 of the 27 needs that the method misses. Eligible: a replay number stopped it. | [context-replay-test.md](context-replay-test.md) | yes | no |
| Reference without a name | Part 3b, 3b.6 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Recall on a miss | Part 3b, 3b.6 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Repair after a contradiction with a session row | Part 3b, 3b.6 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Session rule as a gate | Part 3b, 3b.6 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Path prior | Part 3b, 3b.7 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Saved start of a slot | Part 3b, 3b.7 | none | not built | no change | It needs the compiled prompt. Engine probe of save, erase and restore: 5,094 of 5,122 tokens reused, and 47.1 ms of prompt evaluation against 3,009.0 ms with a fresh cache. The restore took 0.107 seconds, and the file has 419,099,444 bytes (checkpoints off). A prompt with a changed end got no reuse. The open issue is [#1188](https://github.com/inferstep/ATLAS/issues/1188). | [prompt-cache-replay.md](prompt-cache-replay.md#probes) | yes | no |
| Next-step hint | Part 3b, 3b.7 | none | not built | not built, eligible for an integrated test | Replay on records: the entry rule failed. 67.57 % of the hints were correct (70 % needed), on 28.21 % of the steps (40 % needed). Eligible: a replay number stopped it. The state was "deleted" before 2026-12-20. It is "not built": the [assessment](superseded-model-file-assessment.md#results-deferred-to-phase-3-planning-d) defers the decision to the planning of Phase 3, and the endpoint never had code for it. | [next-step-replay.md](next-step-replay.md) | yes | no |
| Working set | Part 3b, 3b.8 | none | not built | no change | It is a part of the context method. | [#1188](https://github.com/inferstep/ATLAS/issues/1188) | no | no |
| Checked facts (`verifier.CheckedState`) | Part 3c, 3c.2 | none | off | off, eligible for an integrated test | No product code calls it. Replay on records: the hidden check passed at 137 of 275 "passed" states. Eligible: a replay number stopped its use. | [checked-run-replay.md](checked-run-replay.md) | yes | no |
| Self-check score | Part 3c, 3c.2 | none | not built | not built, eligible for an integrated test | The bench on recorded runs (experiment L3) failed, so the verifier work stopped. The [reader test](verifier-reader-test.md#the-result) then stopped the research on reads of text only. Eligible: a bench number stopped it. The runtime asks for no token scores, and [ADR 0028](../../adr/0028-runtime-token-scores.md) replaces row 13 of the failure table until a runtime change asks for them. | [verifier-bench-result.md](verifier-bench-result.md) | yes | no |
| Connection of the score (the field `Score`) | Part 3c, 3c.3 | none | off | no change | Only tests set the field, because the endpoint has no score. It is a function and not a switch. | [#1152](https://github.com/inferstep/ATLAS/issues/1152) | no | no |
| End of a turn by the score | Part 3c, 3c.4 | none | not built | not built, eligible for an integrated test | It needs the self-check score. The bench on recorded runs failed this line of its rule. Eligible: a bench number stopped it. | [verifier-bench-result.md](verifier-bench-result.md) | yes | no |
| Stop rule after six failed checks | Part 3c, 3c.4 | none | off | no change | It runs only with the candidate step. | [#1151](https://github.com/inferstep/ATLAS/issues/1151) | no | no |
| V3 stage: probe | Part 4, 4.3 | none | off | no change | The candidate step is off. V3 takes the reply that the model already gave as its first candidate. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: early exit | Part 4, 4.3 | none | off | no change | The candidate step is off. The stage also needs the self-check score. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: number of candidates | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: PlanSearch | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: DivSampling | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: Budget Forcing | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: selection | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: PR-CoT repair | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: Refinement Loop | Part 4, 4.3 | none | off | no change | The candidate step is off. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 parse check of a candidate | Part 4, 4.3 | none | off | no change | The candidate step is off. It takes the place of the sandbox test, and it reads Python only. | [#1151](https://github.com/inferstep/ATLAS/issues/1151) | no | no |
| V3 stage: self-tests | Part 4, 4.3 | none | deleted | no change | [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md): ATLAS runs no code of the model. | [#1196](https://github.com/inferstep/ATLAS/issues/1196) | no | no |
| V3 stage: sandbox test | Part 4, 4.3 | none | deleted | no change | [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md): ATLAS runs no code of the model. Replay on records: a run found a fault in 14 of 277 files. | [scratch-sandbox-review.md](scratch-sandbox-review.md) | yes | no |
| Transcript exit gates | Part 3, 3.10 | none | not built | no change | LATER. A paper check read only if a transcript holds their facts. | [transcript-fact-paper-check.md](transcript-fact-paper-check.md) | no | no |
| Exit gates that need the disk or a process | Part 3, 3.10 | none | deleted | no change | The endpoint does not see the disk or the processes of the client, so the plan does not port them. | [#1193](https://github.com/inferstep/ATLAS/issues/1193) | no | no |
| Check sub-turn | Part 3a, 3a.5 | none | not built | no change | LATER. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Evidence request | Part 3, 3.11 | none | deleted | no change | The project owner removed it on 2026-11-11. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Hold of a final reply for a check | Part 3a, 3a.5 | none | deleted | no change | The plan removed it. ATLAS holds no final reply to ask for a check. | [#1191](https://github.com/inferstep/ATLAS/issues/1191) | no | no |
| Tool call that ATLAS composes | Part 3, 3.11 | none | not built | no change | LATER. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Trial of a candidate by the client | Part 3a, 3a.4 | none | not built | no change | LATER. | [#1192](https://github.com/inferstep/ATLAS/issues/1192) | no | no |
| Compaction answer from the ledger | Part 3, 3.5 | none | not built | no change | LATER. | [#1184](https://github.com/inferstep/ATLAS/issues/1184) | no | no |
| Return of a removed result | Part 3, 3.7 | none | not built | no change | LATER. | [#1183](https://github.com/inferstep/ATLAS/issues/1183) | no | no |
| Live answer text | Part 3, 3.12 | none | not built | no change | LATER. | [#1178](https://github.com/inferstep/ATLAS/issues/1178) | no | no |
| Learning from outcomes | Part 3b, 3b.6 | none | not built | no change | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| PageRank on the session graph | Part 3b, 3b.6 | none | not built | no change | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Table of path probabilities | Part 3b, 3b.7 | none | not built | no change | LATER. | [#1195](https://github.com/inferstep/ATLAS/issues/1195) | no | no |
| Geometric Lens | Part 4, 4.1 | none | deleted | no change | [ADR 0014](../../adr/0014-the-lens-is-removed.md): live runs showed no gain. The 3.x code stays on `dev` until its removal series. | [#1146](https://github.com/inferstep/ATLAS/issues/1146) | yes | no |
| Steering vector | Part 4, 4.2 | none | off | no change | The endpoint does not set it. The engine still loads the vector file when the install has one, and the install script on a GPU makes one. | [#239](https://github.com/inferstep/ATLAS/issues/239) | no | no |
| Save of the engine requests | Part 3, 3.13 | `SaveEngineRequests` | off | no change | It is a debug switch and not a mechanism. | [#1154](https://github.com/inferstep/ATLAS/issues/1154) | no | no |
