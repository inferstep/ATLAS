# Result of the test of returning cut reasoning to the model

**Evaluation class:** [Class 3, modified external evaluation](../README.md#evaluation-classes). This result is not an official benchmark score.

This page is the result of the [registration](cut-reasoning-return.md). [Issue #1152](https://github.com/inferstep/ATLAS/issues/1152).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 4, section 4.5 and Part 5, section 5.5).

A **cut reply** is a work reply that stopped at its output limit of 4,096 generated tokens.
**Arm OFF** and **arm ON** differ only in the switch: in arm ON, the endpoint gives the cut reasoning of a reply back to the model in the next request.
A **run** is one exercise with one seed in one arm. A **pair** is the two runs of one exercise and one seed.
The other terms are the [definitions of the registration](cut-reasoning-return.md#definitions).

## Count after the round

The [count block](cut-reasoning-return.md#count-block) ran on arm OFF of this round, with the command `python3 count.py FOLDER 4096`.
The registration asks for this count before the outcome.

| Measure | Count |
| --- | ---: |
| Runs | 36 |
| Requests with a trailing pair | 47 (67 trailing pairs in total) |
| Runs in which the part acts | 23, in 8 exercises |
| Undelivered runs in which the part acts | 22, in 8 exercises |

8 exercises is four or more. So the row Not tested does not apply.

## Outcome

**The outcome is Gain.** Arm ON delivered 14 of 36 runs, and arm OFF delivered 6 of 36 runs.
The one-sided p-value for ON above OFF is 1/16, which is 0.10 or less. The guard is met. All validity checks passed.

By the registration, the switch `ReturnCutReasoning` is now on (`true`) in `services/proxy/cmd/atlas-endpoint/main.go`.
The result applies to this model file, this client, these limits and these 12 exercises.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | Gain |
| Row of the [results table](cut-reasoning-return.md#results) | "Gain": arm ON is above arm OFF, p is 0.10 or less, and the guard is met |
| Effect | The switch `ReturnCutReasoning` is on. Its row in the [pipeline inventory](pipeline-inventory.md) says on |
| ON above OFF | p = 1/16, about 0.06 |
| ON below OFF | p = 1 |
| Guard | The GPU time of arm ON is 1.088 times that of arm OFF. This is more than 5 %, so the second condition applies: arm ON has 2.705 delivered exercises for each GPU hour, and arm OFF has 1.682. The guard is met |

The p-values come from the paired sign-change test on the 12 differences of delivered runs, one time for each direction, as the [primary measure](cut-reasoning-return.md#primary-measure-delivery) asks.

## Output of the calculation block

The [calculation block](cut-reasoning-return.md#calculation) ran one time, on 2026-12-20 at 14:28 UTC, after the development server had graded all 72 runs.
It ran in a clean checkout of the commit of the round, with Python 3.12. This is its unchanged output:

```text
Pairs: 36. Recovered pairs: 9. Harmed pairs: 1
Arm OFF
  Work requests that ask for a smaller output limit than the arm: 0
  Mask lines after the first line of a request: 1
  Cut-reasoning log lines: 0
  Runs with a final claim: 19
  Delivered runs: 6
  Delivered exercises: 4
  Delivered exercises for each GPU hour: 1.682
  Replies cut at the output limit: 66
  Generated tokens in these replies: 270336, share 0.680
  Next replies after a pair that are cut again: 38 of 47
  Replies cut by the rest of the run budget: 0
  Runs in which the client stopped after three cut replies: 17
  Prompt tokens: 1811377
  Generated tokens: 397330
  Model calls: 260
  GPU seconds: 8561.1
  Wall-clock seconds: 8789.3
  GPU seconds for each 1,000 generated tokens: 21.547
Arm ON
  Work requests that ask for a smaller output limit than the arm: 0
  Mask lines after the first line of a request: 3
  Cut-reasoning log lines: 44
  Runs with a final claim: 30
  Delivered runs: 14
  Delivered exercises: 7
  Delivered exercises for each GPU hour: 2.705
  Replies cut at the output limit: 50
  Generated tokens in these replies: 204800, share 0.486
  Next replies after a pair that are cut again: 5 of 44
  Replies cut by the rest of the run budget: 4
  Runs in which the client stopped after three cut replies: 2
  Prompt tokens: 3575683
  Generated tokens: 421588
  Model calls: 399
  GPU seconds: 9316.6
  Wall-clock seconds: 9627.3
  GPU seconds for each 1,000 generated tokens: 22.099
ON above OFF: p = 1/16
ON below OFF: p = 1
Exercises with an OFF run in which the part acts: 8
Exercises with an undelivered one of these runs: 8
GPU time of ON divided by GPU time of OFF: 1.088. Guard met: True
Outcome, if the checks by hand passed: Gain
```

The check by hand passed (see [checks before the calculation](#checks-before-the-calculation)). So the outcome is Gain.

## The two arms side by side

The times are descriptive. Do not compare them with times of the development server or of other rounds.

| Measure | Arm OFF | Arm ON |
| --- | ---: | ---: |
| Delivered runs | 6 of 36 | 14 of 36 |
| Delivered exercises | 4 of 12 | 7 of 12 |
| GPU seconds | 8,561.1 | 9,316.6 |
| Delivered exercises for each GPU hour | 1.682 | 2.705 |
| Replies cut at 4,096 tokens | 66 | 50 |
| Generated tokens in these replies | 270,336 | 204,800 |
| Share of these tokens in all generated tokens | 0.680 | 0.486 |
| Next replies after a pair that are cut again | 38 of 47 | 5 of 44 |
| Replies cut by the rest of the run budget | 0 | 4 |
| Runs in which the client stopped after three cut replies | 17 | 2 |
| Runs with a final claim (with `completion_tokens > 0`) | 19 | 30 |
| Prompt tokens | 1,811,377 | 3,575,683 |
| Generated tokens | 397,330 | 421,588 |
| Model calls | 260 | 399 |
| GPU seconds for each 1,000 generated tokens | 21.547 | 22.099 |
| Wall-clock seconds | 8,789.3 | 9,627.3 |

### Recovered pairs and harmed pairs

A recovered pair is not delivered in arm OFF and delivered in arm ON. A harmed pair has the opposite outcome.
The round has 9 recovered pairs and 1 harmed pair. 9 minus 1 is 8, which is 14 minus 6, so the check of the pair consistency agrees.

| Exercise | Delivered runs, arm OFF | Delivered runs, arm ON | Difference | Recovered pairs (seeds) | Harmed pairs (seeds) |
| --- | ---: | ---: | ---: | --- | --- |
| `go-book-store` | 0 | 2 | +2 | 72, 73 | |
| `go-bowling` | 0 | 0 | 0 | | |
| `go-change` | 1 | 1 | 0 | | |
| `go-circular-buffer` | 0 | 3 | +3 | 71, 72, 73 | |
| `go-flatten-array` | 0 | 0 | 0 | | |
| `go-pascals-triangle` | 3 | 3 | 0 | | |
| `go-pig-latin` | 0 | 1 | +1 | 72 | |
| `go-series` | 0 | 0 | 0 | | |
| `python-book-store` | 0 | 0 | 0 | | |
| `python-change` | 0 | 0 | 0 | | |
| `python-circular-buffer` | 1 | 1 | 0 | 71 | 73 |
| `python-pascals-triangle` | 1 | 3 | +2 | 71, 72 | |
| Total | 6 | 14 | +8 | 9 | 1 |

Delivered runs for each seed: arm OFF 2, 1 and 3 for the seeds 71, 72 and 73. Arm ON 5, 5 and 4.

## Gains

- **Delivery.** Arm ON delivered 8 more runs than arm OFF: 14 against 6. Four exercises have more delivered runs in arm ON, and no exercise has fewer.
- **Delivered exercises.** Arm ON delivered 7 exercises, and arm OFF delivered 4.
- **Fewer replies cut again.** After a trailing pair, 5 of 44 next replies were cut again in arm ON, against 38 of 47 in arm OFF.
- **Fewer client stops.** The client stopped 2 runs after three cut replies in arm ON, against 17 in arm OFF.
- **More final claims.** 30 runs of arm ON ended with a final claim, against 19 of arm OFF.
- **Delivery for each GPU hour.** Arm ON delivered 2.705 exercises for each GPU hour, against 1.682.

## Regressions

- **One harmed pair.** The run of `python-circular-buffer` with seed 73 is delivered in arm OFF and not delivered in arm ON.
  The records show the count, not its cause. This page names no cause for it.
- **More prompt tokens.** Arm ON used 3,575,683 prompt tokens, which is 1.97 times the 1,811,377 of arm OFF.
  Arm ON also has more model calls: 399 against 260. The log of arm ON has 44 `stage=cut_reasoning` lines. Each line holds a count of pairs and a count of added characters, and no reasoning text.
- **More GPU time.** Arm ON used 9,316.6 GPU seconds, which is 1.088 times the 8,561.1 of arm OFF. Its wall-clock time is 1.095 times that of arm OFF.
- **Runs at the token budget.** 4 runs of arm ON stopped at the generated-token budget of the run, and 4 replies were cut by the rest of that budget. Arm OFF has 0 of each.
- **More masked requests.** The endpoint masked 12 engine bodies in arm ON and 3 in arm OFF (see [requests that the endpoint masked or cut](#requests-that-the-endpoint-masked-or-cut)).

## Uncertainty

- **Few exercises.** The round has 12 exercises and three seeds. The p-value 1/16 is the value for four exercises that gain with no exercise that loses.
  In the [power table](cut-reasoning-return.md#power) of the registration, this is the smallest count of exercises that gives Gain. One exercise less gives No difference.
- **Five exercises with no delivered run.** `go-bowling`, `go-flatten-array`, `go-series`, `python-book-store` and `python-change` have no delivered run in each arm.
  The return of the cut reasoning did not repair these exercises in this round.
- **Cut replies stay.** Arm ON still has 50 replies cut at 4,096 tokens. They hold 0.486 of its generated tokens.
- **Scope.** The result applies to this model file, this client, the limits of this round and these 12 exercises, on one rented machine.
  It is not a result for other tasks or for the full benchmark.
- **One round.** No second round repeats this result.

## The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `5c2effaaf188319e3e0fbac4817f61082904a7d6`, 2026-12-20 |
| SHA-256 of the program `atlas-endpoint-off` | `5baad8b9ce26bdd118f4a708e3ca1533b27a8dad4e6c3489a10f96c8e56246e5`, built with Go 1.26.2 |
| SHA-256 of the program `atlas-endpoint-on` | `6be6e72e8175c18218a49c43eca1f08cf39d4b737dba11d54ad8c107fedf9135`, built with Go 1.26.2 |
| Switch under test | `ReturnCutReasoning`: `false` in arm OFF, `true` in arm ON. This is the one changed line of the source |
| Switches that are on in both arms | `FormChecks`, `Masking`, `AgentSlot`, `SessionSlots` |
| Switches that are off in both arms | `LoopChecks`, `Candidates` (the start command does not set `ATLAS_CANDIDATES`) |
| Steering vector | The engine loaded no steering vector. The engine command of each block has no option for a control vector |
| Machine | One rented machine, as named in the [amendment](cut-reasoning-return.md#amendment-before-the-first-scored-run) |
| First scored run | Started on 2026-12-20 at 08:42 UTC |
| Last scored run | Started on 2026-12-20 at 13:52 UTC |
| Runs | 72 of 72: the 12 pairs of each of the seeds 71, 72 and 73, in the registered order |

- The amendment was committed at 08:41 UTC and posted on issue #1152 at 08:42:02 UTC. The first scored run started at 08:42:45 UTC.
- The machine got the exercises with no hidden test. After the round, the development server graded each packed work folder with the registered suite.
- The manifest of the private records has 2,132 files. SHA-256 of the manifest of the private records: `f696abea9650021d8748c5b837e8afedb96ee29a100e406956503a628fb0ba5b`.
  The records stay private, because the suite is private.

### Checks before the calculation

The checks of the registration ran on the graded records.

| Check | Output |
| --- | --- |
| Rows of each arm | 36 and 36: 72 different runs, seeds 71, 72 and 73, 12 exercises |
| Order of the runs | The registered order, in 4 blocks |
| Registered settings of each row | Passed on all 72 rows, with the SHA-256 of the registered suite |
| Home grading | Passed: each row has the limits of its group, its grade follows the rule of the [amendment of the first round of the first test](output-limit-test.md#amendment-before-the-first-scored-run), and its other fields equal the machine row |
| The cap did not stop the round (check by hand) | Passed: 19,319 of 61,200 GPU seconds |
| Checks after each block | Passed after the smoke check and after the blocks 1, 2 and 3: the calculation block gave the expected stop text. After block 4, the round had 72 rows, so the block did not run before the grading |

Before the calculation, nobody read a grade, a total or the log of the harness.

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each block. All blocks started on 2026-12-20 (UTC).

| Block | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Proof requests | 08:11 | 104 | 2 requests, with no score |
| Smoke check | 08:23 | 621 | 4, with no score |
| 1 | 08:42 | 5,891 | 24 |
| 2 | 10:21 | 5,954 | 22 |
| 3 | 12:01 | 5,538 | 20 |
| 4 | 13:34 | 1,211 | 6 |
| Total | | 19,319 | 72 scored |

The total is 5.37 GPU hours. The cap of the round is 17 GPU hours.

The rented machine cost 1.05 dollars, at 0.1704 dollars for each hour.
It ran from 07:54 UTC to 14:02 UTC on 2026-12-20. Its time contains the setup, the proof requests, the smoke check and 7 minutes after block 4 before the machine was destroyed.

## Counts of the two causes

The block printed these counts for points 2 and 3 of the [validity checks](cut-reasoning-return.md#validity-checks). They are descriptions. They decide nothing.

| Count | Arm OFF | Arm ON |
| --- | ---: | ---: |
| Work requests that ask for a smaller output limit than the arm | 0 | 0 |
| Mask lines after the first line of a request | 1 | 3 |

## Requests that the endpoint masked or cut

These counts come from the `stage=mask` lines and the `stage=cut_reasoning` lines of the log of each endpoint.
The endpoint writes one such line for each engine body. So each count is a count of engine bodies, not of requests.
Both endpoints started again with new logs after the smoke check, so the logs hold only the scored runs.

| Count in the log | Arm OFF | Arm ON |
| --- | ---: | ---: |
| `stage=mask` lines with the outcome `masked` | 3 | 12 |
| `stage=mask` lines with the outcome `unchanged` | 221 | 354 |
| All `stage=mask` lines | 224 | 366 |
| `stage=mask` lines with the budget 0 (no tool result) | 45 | 45 |
| `stage=mask` lines with the budget 28,672 | 178 | 318 |
| `stage=mask` lines with a larger budget | 1 | 3 |
| `stage=cut_reasoning` lines | 0 | 44 |

- No line has the outcome `overflow_cut` or `overflow_masked`.
- The 44 `stage=cut_reasoning` lines of arm ON belong to 44 different requests. This agrees with the 44 next replies after a pair in arm ON.
- The log of arm OFF has no `stage=cut_reasoning` line, as point 4 of the validity checks asks.

## How the runs ended

These counts come from the fields `status`, `stop` and `error` of the rows.

| Status | Stop | Arm OFF | Arm ON |
| --- | --- | ---: | ---: |
| `ok` | `client_ended`: the client program ended the run | 19 | 30 |
| `ok` | `token_limit`: the generated-token budget of the run | 0 | 4 |
| `infra_error` | `client_ended`, with the error "the client exited 1" | 17 | 2 |

The count of rows with the error equals the count of runs in which the client stopped after three cut replies.
By the fault rules of the registration, this is a client exit, not a harness fault. Each such run counts as not delivered, with no repeat.
No run stopped at the call limit.

## Repeated and stopped attempts

| Arm | Repeated runs | Stopped attempts |
| --- | ---: | ---: |
| OFF | 0 | 0 |
| ON | 0 | 0 |

Each of the 4 blocks ended with no fault. The 72 rows are 72 different runs, each with one attempt.

## Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 16 mechanisms that are on, 19 that are off, 40 that are not built and 17 that are deleted.

- On: the form checks with the private form repair, masking, the agent slot and one slot for each session.
  11 mechanisms with no switch of their own are also on, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the candidate step, the V3 stages and other mechanisms, for example the steering vector.
  The return of the cut reasoning was off at the commit of the round. Arm ON turned it on.
- Not built: for example the ledger, the obligations and the completion note.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-20 08:41 | The amendment: the commit, the two programs, the machine and the hidden tests at home. |

No registered rule changed after the first scored run.
