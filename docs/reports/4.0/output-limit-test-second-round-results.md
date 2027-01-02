# Result of the second round of the test of a higher output limit for the client

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is No result.** Validity check 3 of the registration failed. One request of arm 12,288 has a later masking budget that is equal to the budget before it.
The registration asks for a larger budget.

The default output limit of the client stays 4,096 tokens. By the registration, a new round needs a new registration.

This page is the result of the [registration of the second round](output-limit-test-second-round.md). [Issue #1152](https://github.com/inferstep/ATLAS/issues/1152).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 3c, section 3c.6 and Part 5, section 5.5).

The **output limit** is the largest number of generated tokens for one reply. **Arm 4,096** and **arm 12,288** differ only in this limit.
A **run** is one task with one seed in one arm. A **work request** is a request of the client for the task.
The **budget** of a `stage=mask` line of the endpoint log is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | No result |
| Row of the [results table](output-limit-test.md#results) | "A validity check fails" |
| Failed check | [Point 3, the mask budgets](output-limit-test-second-round.md#validity-checks): "Each later budget is larger than the budget before it, and 32,768 or less" |
| Effect | None. The round gives no comparison of the two arms |
| Next step of the registration | The default stays 4,096. A new round needs a new registration |

- No result says nothing about the two arms. It shows no gain, no harm and no equality.
- The round stopped after 78 of the 216 registered runs, by the early-stop rule of the [first amendment](output-limit-test-second-round.md#amendment-before-the-first-scored-run).
  The failed log lines stay in the log, so the registered block gives No result at the end of the round too. More runs could not change the outcome.
- This page names no cause for the equal budgets. The records show the budgets, not why they are equal.
- Added on 2026-12-19: the [registration of the third round](output-limit-test-third-round.md#the-cause) gives the cause of the equal budgets, from the code and the records.

## Output of the calculation block

The [calculation block](output-limit-test-second-round.md#calculation) ran one time, on 2026-12-19 at 00:45 UTC, after the development server had graded all 78 runs.
It ran in a clean checkout of the commit of the round, with Python 3.12. This is its unchanged output:

```text
No result: a later mask budget of a request is not larger than the budget before it
```

The block stops at its first failed check. So it prints no count after the round, neither of the [two counts of the causes](#counts-of-the-two-causes), no value of an arm and no p-value.
Before it stopped, the block checked the registered settings and point 2 on all 78 rows, and point 3 on all requests of arm 4,096.

## Why the round stopped

After each booking, the checks of the first amendment ran on the copy of the records on the development server. Nobody read a grade.
After booking 5, the calculation block stopped with the text above. So the round stopped, and the second machine was destroyed.

| Measure | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Runs | 39 | 39 |
| Work requests | 724 | 736 |
| Requests with a `stage=mask` budget other than 0 | 659 | 675 |
| Requests with no client record | 0 | 0 |
| Requests whose first budget does not follow from their limit | 0 | 0 |
| Requests with a later budget that is not larger than the budget before it | 0 | 1 |

The last three rows come from the rules of point 3, applied to each request and not stopped at the first failure. The block stopped at the first failure.

The failed request:

- It is work request 37 of 38 of the run of arm 12,288 in the 32nd task of seed 62. It asked for 12,288 tokens.
- Its three budgets in the log are 20,480, 21,286 and 21,286, in this order.
  The first budget is 32,768 - 12,288. The second budget is 806 more than the first. The third budget is equal to the second.
- The reply to the client has 806 generated tokens and the finish reason `length`. The run ended with the status `ok` and the stop `token_limit`.
- The run started and ended in booking 5, on the second machine. The records of the first machine and the repeated run have no line of this request.

## The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `2ca9bd2190078705de08d9a383955cd85a2a29b3`, 2026-12-18 |
| SHA-256 of the program `atlas-endpoint` | `1d3e520c0db4af29e3da7269f5ed6097d779f88c4f703f9cffbe89cb6c7d4083`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot`, `SessionSlots` |
| Switches that are off | `LoopChecks`, `Candidates` (the start command does not set `ATLAS_CANDIDATES`) |
| Machines | Two rented machines of the same host, one after the other, as named in the [first amendment](output-limit-test-second-round.md#amendment-before-the-first-scored-run) and the [second amendment](output-limit-test-second-round.md#amendment-after-the-loss-of-the-first-machine) |
| First scored run | 2026-12-18 at 17:39 UTC |
| Last scored run | Started on 2026-12-18 at 23:57 UTC |
| Runs | 78 of 216: the 36 pairs of seed 62 and the first 3 pairs of seed 63, in the registered order |

- The first amendment was committed at 17:38 UTC and posted on issue #1152 at 17:39 UTC, before the first scored run.
- The second amendment was committed at 20:51 UTC and posted on issue #1152 at 20:52 UTC, before the first run on the second machine.
- The machines got the tasks with no hidden test. After the round, the development server graded each packed work folder with the registered suite.
- The manifest of the private records has 6,910 files. SHA-256 of the manifest of the private records: `8ff17f92e43ecd40cf1769012adf6fa9c46eda45ffa06a8354eef8b1b5f9edda`.
  The records stay private, because the development split is private.

### Checks before the calculation

The checks of the registration ran on the graded records.

| Check | Output |
| --- | --- |
| Rows of each arm | 39 and 39 |
| Order of the runs | The registered order, from 17:39 to 23:57 UTC, in 5 bookings |
| Registered settings of each row | Passed: the calculation block checked all 78 rows |
| Home grading | Passed: each row has the limits of its stratum, its grade follows the rule of the first round's amendment, and its other fields equal the machine row |
| The cap did not stop the round | Passed: 20,441 of 108,000 GPU seconds |
| Checks after each booking | Passed after the smoke check and after bookings 1 and 4. After booking 2, the calculation block gave the expected stop text. The check of the rows stopped at its count of rows (`12288: 21 rows`). The [stopped attempt](#repeated-and-stopped-attempts) left 21 rows in arm 12,288 and 22 rows in arm 4,096. The check after booking 4 also checked the 7 rows of booking 2. Booking 3 completed no run. Failed after booking 5: point 3 |

**Correction of 2026-12-19.** Before this date, the row "Checks after each booking" said that the checks passed after booking 2.

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each booking. All times are on 2026-12-18 (UTC).

| Booking | Machine | Start (UTC) | Booked seconds | Completed runs |
| --- | ---: | --- | ---: | ---: |
| Proof requests | 1 | 17:01 | 91 | 2 requests, with no score |
| Smoke check | 1 | 17:12 | 1,299 | 6, with no score |
| 1 | 1 | 17:39 | 6,260 | 36 |
| 2 | 1 | 19:24 | 1,533 | 7 |
| Proof requests | 2 | 20:39 | 93 | 2 requests, with no score |
| 3 | 2 | 20:52 | 16 | 0 |
| 4 | 2 | 20:55 | 5,598 | 17 |
| 5 | 2 | 22:29 | 5,551 | 18 |
| Total | | | 20,441 | 78 scored |

The total is 5.68 GPU hours. The cap of the round is 30 GPU hours.

The two rented machines cost 1.03 dollars together, at 0.1385 dollars for each hour.

- The first machine ran from 16:47 to 19:51 UTC and cost 0.43 dollars. Its time contains the setup, the proof requests and the smoke check.
- The second machine ran from 20:23 UTC on 2026-12-18 to 00:37 UTC on 2026-12-19 and cost 0.59 dollars.
  Its time contains the setup, the proof requests and 35 minutes after booking 5 before the machine was destroyed.

## Items that the registration asks for

The first registration lists [what the results page must publish](output-limit-test.md#what-the-results-page-must-publish). The second registration adds the [two counts of the causes](output-limit-test-second-round.md#counts-of-the-two-causes) and the [count before the round](output-limit-test-second-round.md#count-before-the-round).

| Item | Where |
| --- | --- |
| The count before the round | 16 tasks, the [count of the first registration](output-limit-test.md#count-before-the-round). The second registration does not count again |
| The count after the round | Not printed: the calculation block stops before this line |
| The two counts of the causes for each arm | [Counts of the two causes](#counts-of-the-two-causes) |
| The output of the calculation block, the commit, the program hash, the GPU hours and the cost | [Output of the calculation block](#output-of-the-calculation-block), [the round](#the-round) |
| Final claims, delivered runs, delivered tasks and delivered tasks for each GPU hour | Not printed: the calculation block stops before these lines |
| Replies cut at the output limit and replies cut by the rest of the run budget | Not printed: the calculation block stops before these lines |
| Compactions of the client | Not printed: the calculation block stops before this line |
| Requests that the endpoint masked or cut, from the log | [Requests that the endpoint masked or cut](#requests-that-the-endpoint-masked-or-cut) |
| Prompt tokens, generated tokens, model calls, GPU seconds and wall-clock time of each arm | Not printed: the calculation block stops before these lines. The GPU time of the bookings is in [GPU time and cost](#gpu-time-and-cost) |
| Short, medium and long tasks | The lines of the strata are not printed. Each arm has 8 short, 12 medium and 16 long tasks, with 11, 12 and 16 runs |
| Runs stopped by the token limit, the call limit or a client exit | [How the runs ended](#how-the-runs-ended) |
| Repeated and stopped attempts | [Repeated and stopped attempts](#repeated-and-stopped-attempts) |
| Parts on, off and not built | [Parts on, off and not built](#parts-on-off-and-not-built) |
| SHA-256 of the manifest of the private records | [The round](#the-round) |

This page calculates no outcome measure from the rows. The registration has one calculation, and it stopped.

### Counts of the two causes

The block did not print these counts, because it stopped before its print lines. The counts below use the rules of the block.
They are descriptions. They are not outcome measures, and they decide nothing.

| Count | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Work requests that ask for a smaller output limit than the arm | 0 | 1 |
| Mask lines after the first line of a request | 7 | 5 |

- The block did point 2 on all 78 rows. The one smaller limit asked for 7,974 tokens, and it was inside the bound of point 2.
- The block did point 3 on all requests of arm 4,096, so it had the count 7 when it stopped.
- The count 5 of arm 12,288 is calculated over all 675 requests of that arm. 2 of the 5 lines are the later lines of the failed request.

### How the runs ended

These counts come from the fields `status`, `stop` and `error` of the rows. They hold no grade.

| Status | Stop | Arm 4,096 | Arm 12,288 |
| --- | --- | ---: | ---: |
| `ok` | `client_ended`: the client program ended the run | 30 | 33 |
| `ok` | `token_limit`: the generated-token budget of the task | 8 | 6 |
| `infra_error` | `client_ended`, with the error "the client exited 1" | 1 | 0 |

- The row with the error is the run of arm 4,096 in the 29th task of seed 62. Its last three work replies have the finish reason `length`. Then the client stopped.
  By the [fault rules](output-limit-test.md#faults-gpu-cap-and-result), this is a client exit, not a harness fault. The run counts as not delivered, with no repeat.
- No run stopped at the call limit.

### Requests that the endpoint masked or cut

These counts come from the `stage=mask` lines of the log of each endpoint, with the [command of the registration](output-limit-test.md#commands).
Each log holds the lines of both machines.

| Outcome in the log | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| `masked` | 86 | 84 |
| `overflow_cut` | 0 | 1 |
| `overflow_masked` | 0 | 29 |
| `overflow_unfitted` | 1 | 0 |
| `unchanged` | 643 | 628 |
| All `stage=mask` lines | 730 | 742 |

## Repeated and stopped attempts

| Arm | Repeated runs | Stopped attempts |
| --- | ---: | ---: |
| 4,096 | 0 | 0 |
| 12,288 | 1 | 2 |

The run of arm 12,288 in the 22nd pair of seed 62 started three times:

1. In booking 2, on the first machine. The watchdog of the rented machines stopped the machine at its planned hours.
   The operator did not raise the planned hours after the setup. This was an error of the operator. The client had sent one request, and the run has no row.
2. In booking 3, on the second machine. The harness refused to start the run, because the private record folders were open to other users.
   The copy of the records to the second machine did not keep the modes of the folders. This was an error of the operator. No request was sent.
   The operator then closed the folders to other users. This changed no file.
3. In booking 4. The run completed, and the checks after booking 4 passed.

- The registration names a [known limit](output-limit-test-second-round.md#known-limits-of-the-new-checks): a repeated run gives No result when a stopped attempt has a `stage=mask` line with no client record.
  The two stopped attempts have no `stage=mask` line, and no request of either log is without a client record. The failed request is in a different run.
- The round itself stopped after booking 5, for the failed check of point 3. Its details are in [why the round stopped](#why-the-round-stopped).
- The checks after each booking found no process that the kernel stopped for lack of memory.

## Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 16 mechanisms that are on, 18 that are off, 40 that are not built and 17 that are deleted.

- On: the form checks with the private form repair, masking, the agent slot and one slot for each session.
  11 mechanisms with no switch of their own are also on, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the candidate step, the V3 stages, the save of the engine requests and other mechanisms, for example the steering vector.
- Not built: for example the ledger, the obligations and the completion note.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-18 17:38 | The first amendment: the commit, the program, the first machine, the hidden tests at home and the early stop after a failed check. |
| 2026-12-18 20:51 | The second amendment: the second machine after the loss of the first machine, by the registered rule for a lost machine. |
| 2026-12-19 00:04 | The round stopped by the early-stop rule of the first amendment, after the failed check of point 3, with 78 of 216 runs. |

No registered rule changed after the first scored run.
