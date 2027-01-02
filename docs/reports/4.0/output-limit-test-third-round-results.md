# Result of the third round of the test of a higher output limit for the client

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is No difference.** Arm 12,288 delivered 77 of 108 runs, and arm 4,096 delivered 80 of 108 runs.
Neither one-sided p-value is 0.10 or less. All validity checks passed.

The default output limit of the client stays 4,096 tokens. By the registration, the search for a cause follows [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md).
No difference does not prove that the two arms are equal.
The [search for the cause](output-limit-test-third-round-causes.md) is a page of its own.

This page is the result of the [registration of the third round](output-limit-test-third-round.md). [Issue #1152](https://github.com/inferstep/ATLAS/issues/1152).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 3c, section 3c.6 and Part 5, section 5.5).

The **output limit** is the largest number of generated tokens for one reply. **Arm 4,096** and **arm 12,288** differ only in this limit.
A **run** is one task with one seed in one arm. A **work request** is a request of the client for the task.
The **budget** of a `stage=mask` line of the endpoint log is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.
The other terms are the [definitions of the first registration](output-limit-test.md#definitions).

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | No difference |
| Row of the [results table](output-limit-test.md#results) | "Each other case" |
| Effect | The default stays 4,096. The search for a cause follows ADR 0024 |
| 12,288 above 4,096 | p = 221/256, about 0.86 |
| 12,288 below 4,096 | p = 151/512, about 0.29 |
| Count after the round | 9 tasks have an undelivered run of arm 4,096 in which the part acts. This is four or more, so the row Not tested does not apply |
| Guard | The cost of arm 12,288 is 1.008 times the cost of arm 4,096. The difference is less than 5 %, so the guard is met |

- No difference does not prove that the arms are equal. A test with 36 tasks and three seeds can miss a true gain or a true loss. This is a [known limit](output-limit-test.md#known-risks-and-limits) of the registration.
- The p-values come from the paired sign-change test on the 36 differences of delivered runs, one time for each direction, as the [primary measure](output-limit-test.md#primary-measure-delivery) asks.
- Arm 12,288 had fewer replies cut at the output limit: 4, against 48 in arm 4,096. It did not have more delivered runs.
  The records show the counts, not their cause. This page names no cause for the result.

## Output of the calculation block

The [calculation block](output-limit-test-third-round.md#calculation) ran one time, on 2026-12-20 at 02:20 UTC, after the development server had graded all 216 runs.
It ran in a clean checkout of the commit of the round, with Python 3.12. This is its unchanged output:

```text
Pairs: 108
Arm 4096
  Work requests that ask for a smaller output limit than the arm: 0
  Mask lines after the first line of a request: 19
  Runs with a final claim: 103
  Delivered runs: 80
  Delivered tasks: 33
  Delivered tasks for each GPU hour: 4.393
  Replies cut at the output limit: 48
  Replies cut by the rest of the run budget: 16
  Compactions of the client: 50
  Prompt tokens: 21466982
  Generated tokens: 1179117
  Model calls: 2194
  GPU seconds: 27044.8
  Wall-clock seconds: 29032.3
  GPU seconds for each 1,000 generated tokens: 22.936
  short: runs 24, delivered 22, final claims 22
  medium: runs 36, delivered 28, final claims 36
  long: runs 48, delivered 30, final claims 45
Arm 12288
  Work requests that ask for a smaller output limit than the arm: 9
  Mask lines after the first line of a request: 16
  Runs with a final claim: 100
  Delivered runs: 77
  Delivered tasks: 30
  Delivered tasks for each GPU hour: 3.992
  Replies cut at the output limit: 4
  Replies cut by the rest of the run budget: 16
  Compactions of the client: 56
  Prompt tokens: 21044309
  Generated tokens: 1170584
  Model calls: 2126
  GPU seconds: 27053.8
  Wall-clock seconds: 28989.8
  GPU seconds for each 1,000 generated tokens: 23.111
  short: runs 24, delivered 23, final claims 22
  medium: runs 36, delivered 28, final claims 33
  long: runs 48, delivered 26, final claims 45
12,288 above 4,096: p = 221/256
12,288 below 4,096: p = 151/512
Tasks with a 4,096 run in which the part acts: 21
Tasks with an undelivered one of these runs: 9
Cost of 12,288 divided by cost of 4,096: 1.008. Guard met: True
Outcome, if the checks by hand passed: No difference
```

The check by hand passed (see [checks before the calculation](#checks-before-the-calculation)). So the outcome is No difference.

## The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `18095c770929929300398e1cffbd2538a1fb0dca`, 2026-12-19 |
| SHA-256 of the program `atlas-endpoint` | `d36849c263d514a56b7d46f32cf5b2be988f9e581fb2787fddd57a5ce359b394`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot`, `SessionSlots` |
| Switches that are off | `LoopChecks`, `Candidates` (the start command does not set `ATLAS_CANDIDATES`) |
| Machine | One rented machine, as named in the [amendment](output-limit-test-third-round.md#amendment-before-the-first-scored-run) |
| First scored run | 2026-12-19 at 08:25 UTC |
| Last scored run | Started on 2026-12-20 at 00:58 UTC |
| Runs | 216 of 216: the 36 pairs of seeds 68, 69 and 70, in the registered order |

- The amendment was committed at 08:24 UTC and posted on issue #1152 at 08:25 UTC, before the first scored run.
- The machine got the tasks with no hidden test. After the round, the development server graded each packed work folder with the registered suite.
- The manifest of the private records has 4,710 files. SHA-256 of the manifest of the private records: `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
  The records stay private, because the development split is private.

### Checks before the calculation

The checks of the registration ran on the graded records.

| Check | Output |
| --- | --- |
| Rows of each arm | 108 and 108: 216 different runs, seeds 68, 69 and 70, 36 tasks |
| Order of the runs | The registered order, from 08:25 UTC on 2026-12-19 to 00:58 UTC on 2026-12-20, in 10 bookings |
| Registered settings of each row | Passed on all 216 rows, with the SHA-256 of the registered suite |
| Home grading | Passed: each row has the limits of its stratum, its grade follows the rule of the first round's amendment, and its other fields equal the machine row |
| The cap did not stop the round | Passed: 61,082 of 108,000 GPU seconds |
| Checks after each booking | Passed after the smoke check and after each of the 10 bookings. After bookings 1 to 9, the calculation block gave the expected stop text. After booking 10, the round had 216 rows, so the block did not run before the grading |

- The first run of the check of the rows stopped with an error, because it did not find the file with the commit of the round.
  The step that copied the records from the machine had put this file in another folder. The operator copied the file to the folder of the check.
  The file holds the commit of the round. The second run of the check passed. No rule, row or script changed.
- Before the calculation, nobody read a grade, a total or the log of the harness.

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each booking. All bookings started on 2026-12-19 (UTC).

| Booking | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Proof requests | 07:27 | 111 | 2 requests, with no score |
| Smoke check | 07:43 | 2,253 | 6, with no score |
| 1 | 08:25 | 5,871 | 32 |
| 2 | 10:04 | 6,400 | 16 |
| 3 | 11:51 | 6,169 | 16 |
| 4 | 13:36 | 5,747 | 30 |
| 5 | 15:14 | 5,495 | 18 |
| 6 | 16:48 | 6,419 | 24 |
| 7 | 18:38 | 5,480 | 28 |
| 8 | 20:12 | 5,515 | 18 |
| 9 | 21:47 | 5,706 | 16 |
| 10 | 23:26 | 5,916 | 18 |
| Total | | 61,082 | 216 scored |

The total is 16.97 GPU hours. The cap of the round is 30 GPU hours.

The rented machine cost 4.00 dollars, at 0.2185 dollars for each hour.
It ran from 06:57 UTC on 2026-12-19 to 01:13 UTC on 2026-12-20. Its time contains the setup, the proof requests, the smoke check and 8 minutes after booking 10 before the machine was destroyed.

## Items that the registration asks for

The first registration lists [what the results page must publish](output-limit-test.md#what-the-results-page-must-publish). The second registration adds the [two counts of the causes](output-limit-test-second-round.md#counts-of-the-two-causes) and the [count before the round](output-limit-test-second-round.md#count-before-the-round).

| Item | Where |
| --- | --- |
| The count before the round | 16 tasks, the [count of the first registration](output-limit-test.md#count-before-the-round). The third registration does not count again |
| The count after the round | 9 tasks. See [what the outcome means](#what-the-outcome-means) |
| The two counts of the causes for each arm | [Counts of the two causes](#counts-of-the-two-causes) |
| The output of the calculation block, the commit, the program hash, the GPU hours and the cost | [Output of the calculation block](#output-of-the-calculation-block), [the round](#the-round) |
| Final claims, delivered runs, delivered tasks and delivered tasks for each GPU hour | [Delivery and cost](#delivery-and-cost) |
| Replies cut at the output limit and replies cut by the rest of the run budget | [Delivery and cost](#delivery-and-cost) |
| Compactions of the client | [Delivery and cost](#delivery-and-cost) |
| Requests that the endpoint masked or cut, from the log | [Requests that the endpoint masked or cut](#requests-that-the-endpoint-masked-or-cut) |
| Prompt tokens, generated tokens, model calls, GPU seconds and wall-clock time of each arm | [Delivery and cost](#delivery-and-cost) |
| Short, medium and long tasks | [Short, medium and long tasks](#short-medium-and-long-tasks) |
| Runs stopped by the token limit, the call limit or a client exit | [How the runs ended](#how-the-runs-ended) |
| Repeated and stopped attempts | [Repeated and stopped attempts](#repeated-and-stopped-attempts) |
| Parts on, off and not built | [Parts on, off and not built](#parts-on-off-and-not-built) |
| SHA-256 of the manifest of the private records | [The round](#the-round) |

### Delivery and cost

The [registered calculation block](output-limit-test-third-round.md#calculation) and its [output](#output-of-the-calculation-block) are unchanged.
The registered function can count a refusal from the relay as a final claim when the harness ends a run at its token limit.
The two rows below “Runs with a final claim” show the effect of this [known limit](run-limit-causes.md#final-claims-at-the-run-limit).
They use the number of generated tokens (`completion_tokens`) in the last work reply that the client received in each run.

| Measure | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Runs with a final claim | 103 | 100 |
| Of these, replies with the refusal text of the relay and 0 generated tokens | 12 | 9 |
| Remaining claims with more than 0 generated tokens | 91 | 91 |
| Delivered runs | 80 | 77 |
| Delivered tasks | 33 | 30 |
| Delivered tasks for each GPU hour | 4.393 | 3.992 |
| Replies cut at the output limit | 48 | 4 |
| Replies cut by the rest of the run budget | 16 | 16 |
| Compactions of the client | 50 | 56 |
| Prompt tokens | 21,466,982 | 21,044,309 |
| Generated tokens | 1,179,117 | 1,170,584 |
| Model calls | 2,194 | 2,126 |
| GPU seconds | 27,044.8 | 27,053.8 |
| Wall-clock seconds | 29,032.3 | 28,989.8 |
| GPU seconds for each 1,000 generated tokens | 22.936 | 23.111 |

The times are descriptive. Do not compare them with times of the development server or of other rounds.

### Counts of the two causes

The block printed these counts. They are descriptions. They are not outcome measures, and they decide nothing.

| Count | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Work requests that ask for a smaller output limit than the arm | 0 | 9 |
| Mask lines after the first line of a request | 19 | 16 |

- The 9 smaller limits are in 7 runs. They asked for 7,519, 7,557, 7,561, 9,616, 9,658, 9,665, 9,873, 11,278 and 11,907 tokens.
  Each one was inside the bound of [point 2](output-limit-test-third-round.md#validity-checks), because point 2 passed.
- Arm 4,096 had 2,081 work requests, and arm 12,288 had 2,018.

### Requests that the endpoint masked or cut

These counts come from the `stage=mask` lines of the log of each endpoint, with the [command of the registration](output-limit-test.md#commands).
Both endpoints started again with new logs after the smoke check, so the logs hold only the scored runs.

| Outcome in the log | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| `masked` | 222 | 193 |
| `overflow_cut` | 2 | 2 |
| `overflow_masked` | 1 | 81 |
| `unchanged` | 1,874 | 1,757 |
| All `stage=mask` lines | 2,099 | 2,033 |

### Short, medium and long tasks

Each arm has 8 short, 12 medium and 16 long tasks, with 24, 36 and 48 runs. These numbers are descriptive.
The final claim counts include the [refusals at the run limit](#delivery-and-cost).

| Stratum | Delivered runs, arm 4,096 | Delivered runs, arm 12,288 | Final claims, arm 4,096 | Final claims, arm 12,288 |
| --- | ---: | ---: | ---: | ---: |
| Short | 22 of 24 | 23 of 24 | 22 | 22 |
| Medium | 28 of 36 | 28 of 36 | 36 | 33 |
| Long | 30 of 48 | 26 of 48 | 45 | 45 |

### How the runs ended

These counts come from the fields `status`, `stop` and `error` of the rows. They hold no grade.

| Status | Stop | Arm 4,096 | Arm 12,288 |
| --- | --- | ---: | ---: |
| `ok` | `client_ended`: the client program ended the run | 91 | 91 |
| `ok` | `token_limit`: the generated-token budget of the task | 14 | 17 |
| `infra_error` | `client_ended`, with the error "the client exited 1" | 3 | 0 |

- The rows with the error are the runs of arm 4,096 in the 2nd and the 4th task of seed 68, and in the 26th task of seed 69.
  In each of them, the last three work replies have the finish reason `length`. Then the client stopped.
  By the [fault rules](output-limit-test.md#faults-gpu-cap-and-result), this is a client exit, not a harness fault. Each run counts as not delivered, with no repeat.
- No run stopped at the call limit.

## Repeated and stopped attempts

| Arm | Repeated runs | Stopped attempts |
| --- | ---: | ---: |
| 4,096 | 0 | 0 |
| 12,288 | 0 | 0 |

Each of the 10 bookings ended with no fault. The 216 rows are 216 different runs.

## Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 16 mechanisms that are on, 18 that are off, 40 that are not built and 17 that are deleted.

- On: the form checks with the private form repair, masking, the agent slot and one slot for each session.
  11 mechanisms with no switch of their own are also on, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the candidate step, the V3 stages, the save of the engine requests and other mechanisms, for example the steering vector.
- Not built: for example the ledger, the obligations and the completion note.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-19 08:24 | The amendment: the commit, the program, the machine and the hidden tests at home. |

No registered rule changed after the first scored run.
