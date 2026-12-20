# Pipeline inventory of the 4.0 endpoint

Date 2026-12-16. The states are the states of `dev` at `783589eae67f85f2c4ca3346ed59c5ba9aabd5d2`.
This page cites the 4.0 plan by part and section only. The plan files are not in the repository.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) has the rule for a mechanism: it needs a measured gain. After a negative result, the cause is searched first. ADR 0024 says when the code is deleted.

The table has one row for each mechanism of the plan. It shows which mechanisms a measurement of the endpoint contains, and which it does not contain.

## Terms

| Term | Meaning |
| --- | --- |
| on | The endpoint uses the mechanism with its default settings. |
| off | The code is on `dev`, but the endpoint does not use it with its default settings. A switch is off, or no product code calls the code. |
| deleted | A result or a written decision removed the mechanism from 4.0, and the endpoint has no code for it. |
| not built | The endpoint has no code for the mechanism, and no decision removed it. |
| Measured alone | "yes" only when a merged page gives a result for this mechanism alone. A registration with no result is "no". The reason names the kind of measurement. |
| Combined configuration | The endpoint with the default settings of `services/proxy/cmd/atlas-endpoint/main.go` at the commit of this page. At Gate G3, it becomes the release configuration. |
| Switch | A field of the struct `ChatCompletions` in `services/proxy/internal/endpoint/chat.go`. "none" means that the mechanism has no switch of its own. |
| LATER | The plan does not put the mechanism in release 4.0, unless a measurement asks for it. |
| V3 | The pipeline that makes, checks, selects and repairs candidates. The candidate step calls it. |

## How to use this page

- The reports of Gates G2, G3 and G4 and the registration of the proof run copy the table at the commit that they measure.
- Each gate report names in its first lines each mechanism that is not in the measured configuration. The last column shows these mechanisms.
- That line is information for Isaac. It is not a question, and no work waits for a reply.
- A pull request that builds, switches, measures or deletes a mechanism changes its row in the same pull request.

The test `tests/contracts/docs/test_pipeline_inventory.py` compares the rows that name a switch with the code. A person must keep the other rows correct.

## The result of the combined configuration

The [Level 1 check](level-1-check-results.md) compared this configuration, at an earlier commit, with the bare engine in live runs.
The result is BELOW: the endpoint delivered 38 of 72 runs, and the bare engine delivered 44 of 72.
The form checks, masking and the agent slot were on, as in this table. The endpoint had the setting for one engine slot, so the agent slot had no effect.
The result does not show which mechanism causes the loss.
The [second round](level-1-second-round-results.md) repeated the check with six seeds at commit `1db62c47f503fa6c0e9ccf269f3c144f95c42aff`. Its result is NOT BELOW:
the endpoint delivered 84 of 144 runs, and the bare engine delivered 81 of 144. Line 5 of Gate G2 is met.
The endpoint had two engine slots, so the agent slot was in use. The round does not contain one slot for each session, because that switch came later.
The page on the [known differences](endpoint-differences.md) gives the state of each difference between the bare engine and the endpoint.
The [second count of the Level 1 findings](level-1-findings-reproduction.md) tells how the stored runs of both arms end, and what they cost.

## The V3 stages

The flag of each V3 stage is on when the candidate step is on. The candidate step is off, so each V3 stage is off.
Only the project owner removes a V3 stage ([ADR 0017](../../adr/0017-one-turn-is-one-v3-run.md) and [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md)).
The project owner removed two stages from 4.0: the self-tests and the sandbox test ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)).
Their code stays in the V3 service for the 3.x agent loop. V3 does not run them for a request of the endpoint.

## The table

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

**The steering vector and a measurement.** The last column reads `main.go` only. So a report that measures the endpoint must also say if its engine loaded a steering vector.
