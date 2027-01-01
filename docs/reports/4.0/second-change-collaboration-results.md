# Results: collaborative reasoning at the second file change

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-30 (UTC). Board item GF-1578. Part 3a, section 3a.4, Part 5, section 5.7 and Part 8, section 8.9 of the 4.0 plan.
This page gives the result of the registered replay. [Registration](second-change-collaboration.md). [Input, program and card decision](second-change-integrated-round.md).

**Result: NO DIFFERENCE in each of the three comparisons that decide.**
The model did not give more good second changes when it checked, rewrote and merged its own candidates.
It got the same number of generated tokens for independent candidates, and that gave the same share of good changes.

| Comparison that decides | Plain question | Outcome |
| --- | --- | --- |
| C against D(C) | Is the full collaboration better than independent candidates? | NO DIFFERENCE |
| Main effect of criticism | Does the step "check and rewrite" help? | NO DIFFERENCE |
| Main effect of synthesis | Does the step "merge two candidates" help? | NO DIFFERENCE |

All other comparisons are descriptive only.

**This result is inconclusive. It does not show that the methods are equal.**
Only one of the 22 tasks has a value that is not 0 in any comparison. A test needs four such tasks or more to reach its level.
In the other 21 tasks, each arm gives the same share of good changes as its D. See [What the result can show](#what-the-result-can-show).

**Effect.** The result changes no switch, no gate and no mechanism. It is a proxy number by [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 3, so it admits or stops no mechanism.

## Terms

The [registration](second-change-collaboration.md) defines all terms. These are the short forms:

- **Candidate 0:** the stored reply of the original run.
- **C:** two candidates, a check of each one, a rewrite and a second check after a failed check, and a synthesis of the two results.
- **The four cells:** `neither`, `criticism`, `synthesis` and `both`. They switch the step "check and rewrite" and the step "synthesis" on or off.
- **D(arm):** independent candidates with the same number of generated tokens as that arm.
- **Good:** the changed files meet all demands of the messages that the client sent before the change.
- **Recovered and harmed:** candidate 0 is not good and the arm is good, or the opposite.

## Validity

The group is valid. 200 of 216 requests are scored, on 22 tasks.
The base of 216 includes the 16 requests that the [control](second-change-integrated-round.md) did not decide. They are 7.4 %, and the limit is 1 in 10.

- All 201 requests and conditions are closed. One of the 200 requests also has the condition with hidden results.
- A second start of `run` found "requests closed: 201 of 201" and sent no call. The SHA-256 of the rows did not change.
- The 13,777 tries are all different, and each has the HTTP status 200. No reply and no grade is missing.
- The rows are exactly the calls that the program makes with the registered scored seeds. A separate count compared all 13,777 rows.
- `score` ran two times and gave the same text.
- The check setting was `reasoning_budget_tokens` 2,048, as the [trial](second-change-integrated-round.md) selected it.

## Comparisons

The value of a task is the mean of its requests. The interval and the probabilities use the 22 tasks.

| Comparison | Mean of the task values | 95 % interval | Tasks with a gain | Tasks with a harm | Probability of a gain by chance | Probability of a harm by chance | Outcome |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| C against D(C) | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | NO DIFFERENCE |
| neither against D(neither) | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| criticism against D(criticism) | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| synthesis against D(synthesis) | +0.9% | +0.0% to +2.7% | 1 | 0 | 0.5000 | 1.0000 | descriptive only |
| both against D(both) | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| Main effect of criticism | +0.5% | +0.0% to +1.4% | 1 | 0 | 0.5000 | 1.0000 | NO DIFFERENCE |
| Main effect of synthesis | +0.5% | +0.0% to +1.4% | 1 | 0 | 0.5000 | 1.0000 | NO DIFFERENCE |
| Interaction | -0.9% | -2.7% to +0.0% | 0 | 1 | 1.0000 | 0.5000 | descriptive only |

## Correctness

| Arm | Good, mean of the task shares | Good, share of requests | Recovered | Harmed | change | no change | edit does not fit | refused path | output limit | engine error | context too long | not sent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate 0 | 8.2% | 6.0% | 0 (0.0%) | 0 (0.0%) | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 189 | 10 | 1 | 0 | 0 | 0 | 0 | 0 |
| D(C) | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 198 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| neither | 8.2% | 6.0% | 0 (0.0%) | 0 (0.0%) | 193 | 4 | 2 | 0 | 1 | 0 | 0 | 0 |
| D(neither) | 8.2% | 6.0% | 0 (0.0%) | 0 (0.0%) | 179 | 7 | 2 | 0 | 12 | 0 | 0 | 0 |
| criticism | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 186 | 10 | 1 | 0 | 3 | 0 | 0 | 0 |
| D(criticism) | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 198 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| synthesis | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 167 | 25 | 2 | 0 | 6 | 0 | 0 | 0 |
| D(synthesis) | 8.2% | 6.0% | 0 (0.0%) | 0 (0.0%) | 186 | 6 | 0 | 0 | 8 | 0 | 0 | 0 |
| both | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 170 | 26 | 1 | 0 | 3 | 0 | 0 | 0 |
| D(both) | 9.1% | 7.0% | 2 (1.0%) | 0 (0.0%) | 198 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |

## Cost

| Arm | Calls | Generated tokens | Prompt tokens | GPU seconds | Latency, s | Good for each 1,000 generated tokens | Good for each GPU hour | GPU seconds for each 1,000 generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 4.5 | 5660 | 43012 | 134.5 | 134.7 | 0.0124 | 1.87 | 23.77 |
| D(C) | 18.4 | 5660 | 169273 | 129.3 | 130.0 | 0.0124 | 1.95 | 22.84 |
| neither | 2.0 | 1003 | 18458 | 28.5 | 28.6 | 0.0598 | 7.58 | 28.40 |
| D(neither) | 2.4 | 1003 | 21902 | 22.6 | 22.7 | 0.0598 | 9.55 | 22.54 |
| criticism | 6.0 | 6204 | 57242 | 147.8 | 148.0 | 0.0113 | 1.71 | 23.82 |
| D(criticism) | 20.2 | 6204 | 185948 | 140.9 | 141.7 | 0.0113 | 1.79 | 22.71 |
| synthesis | 3.0 | 1860 | 28294 | 48.5 | 48.6 | 0.0376 | 5.20 | 26.06 |
| D(synthesis) | 4.5 | 1860 | 41718 | 42.0 | 42.2 | 0.0323 | 5.14 | 22.58 |
| both | 7.0 | 7012 | 67039 | 166.3 | 166.6 | 0.0100 | 1.51 | 23.72 |
| D(both) | 22.4 | 7012 | 206417 | 159.2 | 160.1 | 0.0100 | 1.58 | 22.71 |

Each cost is the mean of a request.

- C against its D: 1131988 and 1131988 generated tokens in total, remaining difference 0. GPU seconds for each 1,000 generated tokens: +4.09%, inside the guard
- neither against its D: 200681 and 200681 generated tokens in total, remaining difference 0. GPU seconds for each 1,000 generated tokens: +26.01%, the compute was not equal
- criticism against its D: 1240789 and 1240789 generated tokens in total, remaining difference 0. GPU seconds for each 1,000 generated tokens: +4.87%, inside the guard
- synthesis against its D: 371968 and 371968 generated tokens in total, remaining difference 0. GPU seconds for each 1,000 generated tokens: +15.43%, the compute was not equal
- both against its D: 1402397 and 1402397 generated tokens in total, remaining difference 0. GPU seconds for each 1,000 generated tokens: +4.48%, inside the guard

**Equal tokens.** Each arm and its D have the same number of generated tokens. The remaining difference is 0 for each arm.

**The compute was not equal for `neither` and `synthesis`.** The limit of the guard is 5 %. Both comparisons are descriptive only.

The cause is the time to read the prompt. The engine generates at the same speed in each type of call: 21.7 to 22.4 seconds for each 1,000 tokens.
The first base candidate of a request reads a prompt that is not in the slot. The 201 first base candidates needed 1,172 seconds for their prompts. The 201 second ones needed 49 seconds.
D comes later and reuses the prompt in the slot. `neither` and `synthesis` generate few tokens, so the time of this first prompt has more weight.

### Second full try

This table compares with a second full try of the task and a perfect choice, at the generated tokens of the arm. It decides nothing.

| Second full try with a perfect choice, at the generated tokens of the arm | C | neither | criticism | synthesis | both |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stored runs of `bare` | +4.9% | +0.9% | +5.3% | +1.6% | +6.0% |
| Stored runs of `level1` | +4.3% | +0.8% | +4.8% | +1.4% | +5.4% |

For the comparison: the highest gain of an arm against candidate 0 is about +0.9 percentage points, from 8.2% to 9.1%.

## Visible against hidden

**This table is descriptive only. It has one clean pair, so it shows nothing about the value of the test results in the request.**

| Comparison | Mean of the task values | 95 % interval | Tasks with a gain | Tasks with a harm | Probability of a gain by chance | Probability of a harm by chance | Outcome |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| C | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| neither | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| criticism | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| synthesis | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| both | +0.0% | +0.0% to +0.0% | 0 | 0 | 1.0000 | 1.0000 | descriptive only |
| Change: C against D(C) | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |
| Change: neither against D(neither) | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |
| Change: criticism against D(criticism) | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |
| Change: synthesis against D(synthesis) | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |
| Change: both against D(both) | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |
| Change: Interaction | +0.0% | +0.0% to +0.0% | 0 | 0 | no test | no test | descriptive only |

## Calls

| Call type | Tries | Status | Finish reasons | With a tool call | Context too long | No token count | With a verdict line | Generated tokens | Prompt tokens | Reused prompt tokens | Seconds |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 402 | 200: 402 | length: 5, tool_calls: 397 | 398 | 0 | 0 | 0 | 200821 | 3710988 | 1837261 | 5725.6 |
| check | 402 | 200: 402 | length: 10, stop: 392 | 0 | 0 | 0 | 355 | 773787 | 3864883 | 3729333 | 17606.0 |
| rewrite | 402 | 200: 402 | length: 12, tool_calls: 390 | 392 | 0 | 0 | 0 | 270597 | 3931646 | 3709710 | 6381.6 |
| recheck | 402 | 200: 402 | length: 6, stop: 396 | 0 | 0 | 0 | 361 | 745731 | 3856933 | 3724164 | 16948.8 |
| synthesis | 402 | 200: 402 | length: 9, tool_calls: 393 | 394 | 0 | 0 | 0 | 332955 | 3946516 | 3767004 | 7727.1 |
| D | 11767 | 200: 11767 | length: 994, tool_calls: 10773 | 11332 | 0 | 0 | 0 | 3369712 | 108162733 | 107693179 | 76969.9 |

| Registered number for all requests | Value |
| --- | ---: |
| Different checks with a verdict line | 355 of 402 (88.3 %) |
| Different rechecks with a verdict line | 361 of 402 (89.8 %) |
| Checks and rechecks together | 716 of 804 (89.1 %) |
| Tries with no token count | 0 |
| Calls with a context that is too long | 0 |
| Calls after a stop, on an empty slot | 20 |
| Remaining token difference between each arm and its D | 0 |

- **Verdict line.** The trial had 14 of 15 (93.3 %), and its limit was 90 %. The rate of all requests is 89.1 %. The limit applied to the trial only. A check with no verdict line counts as failed, so it causes a rewrite.
- **Empty slot.** The scored calls ran in blocks. A block can stop between two calls of a request, and the next call then starts with an empty slot. This changes the prompt time of 20 calls. The seed and the body of each call are as registered.
- **Reuse.** The 221 first calls after an erase reused 0 prompt tokens. All 13,556 later calls reused a part of their prompt.

## What the result can show

The power check before the replay gave 92.5 % for C against D and 86.1 % for a main effect, at a true gain of +10 percentage points.
It assumed that 33 % of the tasks are always good and 17 % are never good. The other tasks had their own chance from 10 % to 90 %.
The scored group is different: in each arm, only 6.0 % to 7.0 % of the requests have a good reply.
So these two numbers do not describe this group. This page makes no new power calculation.

These counts were made after the result was known. They are descriptive only:

- In 2 of the 22 tasks, an arm or a D selects a good reply. In the other 20 tasks, none of them does.
- **A harm could not reach its level.** It needs four tasks where the arm is worse. Only two tasks have a good reply that an arm can lose.
- **A gain was possible in the other 20 tasks, and none appeared.** No arm changed a reply that is not good into a good one there. Independent candidates did not do this either.
- 2 of the 200 requests have a different "good" value between two arms. Both are of the same task.
- 20 of the 200 requests have a different number of met demands between two arms. So the arms do select different changes, but few of them change the grade.
- The new grades of the 200 stored replies are equal to the grades in the records of the original runs. So the low share is also in the original runs, and the grading of this replay did not cause it.

These are observations. This replay does not show why most second changes on these tasks are not good.

## Limits

- The result is true only for checks with a reasoning limit of 2,048 tokens.
- The stored requests come from a rented card with two engine slots. The replay used the home card and one fixed slot. Candidate 0 keeps its stored reply.
- The 200 requests are a selected set on 22 tasks: the first change of the run was not good, and the control decided the request. The numbers are not true for all tasks.
- The visible-against-hidden table has one clean pair only.
- The added user message hides the reasoning of the current turn from the check, the rewrite and the synthesis, but not from the base candidates or D. The replay cannot separate this loss from the effect of the steps.
- The base candidates use the temperatures 0.3 and 0.6, and D uses the engine default. So `neither` against its D also shows the effect of the temperature.
- The replay does not run the client. A good reply here does not mean a delivered task.
- One model file, one engine and one card. The result says nothing about other models or clients.

## Parts on, off and not built

[The pipeline inventory](pipeline-inventory.md) describes each part and its state now.

| Where | State |
| --- | --- |
| Replay | The calls went directly to the engine. No endpoint and no V3 service was in the path, so no part of the endpoint was on |
| Stored requests of `bare` (108 of the 216) | The client used the engine directly. No part was on |
| Stored requests of `level1` (108 of the 216) | The product default of that round was on: `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots` and the parts with no switch. `EvidenceChain`, with its V3 stages PR-CoT repair and Refinement Loop, was off. [All parts](integrated-round-evidence-chain.md#parts-that-are-on-off-and-not-built) |
| Not built | The collaborative reasoning of this page is only a research program. The endpoint has no such part. The candidate step was a different part, and it left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)) |

## The run

| Step | Time (UTC) |
| --- | --- |
| Commit of the [card decision](second-change-integrated-round.md#the-run), `8d445e2f02f5124000a65828cb41928b5ae00034` | 2026-12-26 10:41:35 |
| First `started_utc` of a scored call | 2026-12-26 13:00:10 |
| Start of the last scored call | 2026-12-30 05:47:17 |
| Start of the first grade | 2026-12-30 08:17:18 |
| End of the last grade | 2026-12-30 08:39:56 |

- **Card.** All scored calls ran on the home card, in 22 bookings with 38.96 card hours in total. The estimate was 37.4 hours, and the limit was 60. No machine was rented.
- **One booking sent no call.** A cleaning job of the server had deleted the temporary checkout. The checkout was made again from the same commit, with equal hashes. The run then continued at the first missing try.
- **Engine.** The command line, the environment, the image and the model file were the same in each booking with calls, and the same as in the trial. The calls ran one at a time on slot 0, with the host prompt cache off.
- **Programs.** `second_change_replies.py`, `second_change_replay.py` and `second_change_collaboration.py` had their registered SHA-256 values, from the `dev` commit `59bcffc2d0119ff3f87273840eef29b17338cf61`.
- **Request list.** `requests.jsonl` had its registered SHA-256 `c594dd67ec7104292c616a9922cf9d10223f589a24eedb1c8afb54266af2c901`.

The replies, the changed folders and the choices were complete before the first grade. The private folder of this run keeps the files.

| Private file | Last written (UTC) | SHA-256 |
| --- | --- | --- |
| `replies.jsonl` | 2026-12-30 05:47:19 | `1c1fd50aaf431c2113ddf43522e9f7da0a41ba0f85daba915b83ae50535cbd31` |
| `applied.jsonl` | 2026-12-30 08:12:05 | `bff67770428cc1135c185fe62f4b8cfa3897524fec874769ff39c45d06eeb082` |
| `choices.jsonl` | 2026-12-30 08:17:16 | `2b39a77c8753fe8a5ec7ab2949add2403dac6d587d4b4f776a30043390273f85` |
| `grades.jsonl` | 2026-12-30 08:39:56 | `77fc92983dd1192002de787ca4fbd7968761ead58a167967c95fac86def71e2b` |
| Saved output of `score` | 2026-12-30 09:19:34 | `0a40a8a5ad5f72738f634a44f54155b0e09c82242b545d1f3dabaaa9a2f58938` |

**Who read which records.** The replay program read the stored requests and the replies. The grader read the changed folders and the hidden tests. Both ran on the development server.
The build session read counts, sums, times, hashes, settings, the output of `score` and the grades as counts for each numbered task. Before the grades were complete, it read no grade.
It read no reply text, no task text and no hidden test. No hidden test, grade or task state left the development server.
