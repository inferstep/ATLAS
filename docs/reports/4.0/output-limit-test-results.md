# Result of the test of a higher output limit for the client

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is No result.** Two validity checks of the registration failed. One work request of arm 12,288 asked for another output limit.
In both arms, a few lines of the endpoint log also have a masking budget other than the registered one.

The default output limit of the client stays 4,096 tokens. By the registration, a new round needs a new registration.

This page is the result of the [registration of the test](output-limit-test.md). [Issue #1152](https://github.com/inferstep/ATLAS/issues/1152).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 3c, section 3c.6).

The **output limit** is the largest number of generated tokens for one reply. **Arm 4,096** and **arm 12,288** differ only in this limit.
A **run** is one task with one seed in one arm. A **work request** is a request of the client for the task.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | No result |
| Row of the [results table](output-limit-test.md#results) | "A validity check fails" |
| Failed checks | "Each work request of the client asks for the output limit of its arm", and the second check by hand on the `stage=mask` lines |
| Effect | None. The round gives no comparison of the two arms |
| Next step of the registration | The default stays 4,096. A new round needs a new registration |

- No result says nothing about the two arms. It shows no gain, no harm and no equality.
- The round stopped after 66 of the 216 registered runs. The calculation block stops at the check of the work requests, so more runs could not change the outcome.
- This page names no cause for the work request with the smaller output limit or for the other budgets. The records show what was asked, not why.

## Output of the calculation block

The [calculation block](output-limit-test.md#calculation) ran one time, on 2026-12-18 at 13:31 UTC, after the development server had graded all 66 runs.
It ran in a clean checkout of the commit of the round, with Python 3.12. This is its unchanged output:

```text
No result: a work request asks for another output limit than its arm
```

The block stops at its first failed check. So it prints no count after the round, no value of an arm and no p-value.
The failed row is the last row of arm 12,288, so the block checked the registered settings of all 66 rows before it stopped.

## Why the round stopped

After each run, the script of the rented machine did the checks of the registration on the rows of that run. Nobody read a grade.

| Measure | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Runs | 33 | 33 |
| Work requests | 660 | 626 |
| Work requests that ask for another output limit | 0 | 1 |
| Runs with such a request | 0 | 1 |

- The request asked for 9,469 tokens. The other 10 work requests of the same run asked for 12,288 tokens.
- The run ended with the status `ok` and the stop `token_limit`, at the generated-token budget of its task.
- The run was the arm 12,288 run of the 33rd task of seed 56. Arm 4,096 had run first for this task and seed, so the 33 pairs are complete.
- The round stopped at 12:17 UTC. No run is repeated.

## The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `04173dde7aab349a67788541dd9cb9ba742d52cb`, 2026-12-18 |
| SHA-256 of the program `atlas-endpoint` | `17b7553e7be20ada1e98bc29980b6b9de578d2e6e75c9687b92e40f01b97fc06`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot`, `SessionSlots` |
| Switches that are off | `LoopChecks`, `Candidates` (the start command does not set `ATLAS_CANDIDATES`) |
| Machine | One rented machine for all runs, as named in the [amendment](output-limit-test.md#amendment-before-the-first-scored-run) |
| First scored run | 2026-12-18 at 07:37 UTC |
| Last scored run | Started on 2026-12-18 at 12:11 UTC |
| Runs | 66 of 216: the first 33 tasks of seed 56, in both arms, in the registered order |

- The amendment named the commit and the machine. It was committed at 07:36 UTC and posted on issue #1152 at 07:36 UTC, before the first scored run.
- The machine got the tasks with no hidden test. After the round, the development server graded each packed work folder with the registered suite.
- The manifest of the private records has 2,229 files. SHA-256 of the manifest of the private records: `e34943872c07bfe8e729d2bbb706b357f7341a1ba255107cfaaa15b759229b11`.
  The records stay private, because the development split is private.

### Checks before the calculation

The checks of the registration ran on the graded records. The check of the work requests failed, as on the rented machine. The second check by hand also failed.

| Check | Output |
| --- | --- |
| Rows of each arm | 33 and 33 |
| Order of the runs | The registered order, from 07:37 to 12:11 UTC |
| Registered settings of each row | Passed: the calculation block checked all 66 rows |
| Home grading | Passed: each row has the limits of its stratum, its grade follows the rule of the amendment, and its other fields equal the machine row |
| The cap did not stop the round | Passed: 18,113 of 108,000 GPU seconds |
| Endpoint log lines with `stage=mask` and a budget other than 0 | Failed. Arm 4,096: 603 lines with 28,672 and 4 lines with other budgets. Arm 12,288: 575 lines with 20,480 and 7 lines with other budgets |

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each booking.

| Booking | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Proof requests | 2026-12-18 06:38 | 92 | 2 requests, with no score |
| Smoke check | 2026-12-18 06:51 | 1,306 | 6, with no score |
| 1 | 2026-12-18 07:37 | 5,875 | 34 |
| 2 | 2026-12-18 09:16 | 5,793 | 18 |
| 3 | 2026-12-18 10:53 | 5,047 | 14 |
| Total | | 18,113 | 66 scored |

The total is 5.03 GPU hours. The cap of the round is 30 GPU hours.

The rented machine cost 0.94 dollars, at 0.1385 dollars for each hour. It ran from 06:22 UTC to 13:05 UTC on 2026-12-18.
This time contains the setup, the proof requests, the smoke check and 47 minutes after booking 3 before the machine was destroyed.

## Items that the registration asks for

The registration lists [what the results page must publish](output-limit-test.md#what-the-results-page-must-publish).

| Item | Where |
| --- | --- |
| The count after the round | Not printed: the calculation block stops before this line |
| The output of the calculation block, the commit, the program hash, the GPU hours and the cost | [Output of the calculation block](#output-of-the-calculation-block), [the round](#the-round) |
| Final claims, delivered runs, delivered tasks and delivered tasks for each GPU hour | Not printed: the calculation block stops before these lines |
| Replies cut at the output limit and replies cut by the rest of the run budget | Not printed: the calculation block stops before these lines |
| Compactions of the client | Not printed: the calculation block stops before this line |
| Requests that the endpoint masked or cut, from the log | [Requests that the endpoint masked or cut](#requests-that-the-endpoint-masked-or-cut) |
| Prompt tokens, generated tokens, model calls, GPU seconds and wall-clock time of each arm | Not printed: the calculation block stops before these lines. The GPU time of the bookings is in [GPU time and cost](#gpu-time-and-cost) |
| Short, medium and long tasks | The lines of the strata are not printed. Each arm has 8 short, 9 medium and 16 long tasks |
| Runs stopped by the token limit, the call limit or a client exit | [How the runs ended](#how-the-runs-ended) |
| Repeated and stopped attempts | [Repeated and stopped attempts](#repeated-and-stopped-attempts) |
| Parts on, off and not built | [Parts on, off and not built](#parts-on-off-and-not-built) |
| SHA-256 of the manifest of the private records | [The round](#the-round) |

This page calculates no other value from the rows. The registration has one calculation, and it stopped.

### How the runs ended

These counts come from the fields `status`, `stop` and `error` of the rows. They hold no grade.

| Status | Stop | Arm 4,096 | Arm 12,288 |
| --- | --- | ---: | ---: |
| `ok` | `client_ended`: the client program ended the run | 30 | 28 |
| `ok` | `token_limit`: the generated-token budget of the task | 3 | 5 |

No run stopped at the call limit, and no row has an error of the client.

### Requests that the endpoint masked or cut

These counts come from the `stage=mask` lines of the log of each endpoint, with the [command of the registration](output-limit-test.md#commands).

| Outcome in the log | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| `masked` | 65 | 64 |
| `overflow_masked` | 0 | 39 |
| `unchanged` | 599 | 528 |
| All `stage=mask` lines | 664 | 631 |

The other budgets of the second check by hand are between 28,750 and 30,874 in arm 4,096, and between 20,777 and 31,465 in arm 12,288.

## Repeated and stopped attempts

| Arm | Repeated attempts | Stopped attempts |
| --- | ---: | ---: |
| 4,096 | 0 | 0 |
| 12,288 | 0 | 0 |

- The round itself stopped after booking 3, for the failed check of the work requests. Its cause is in [why the round stopped](#why-the-round-stopped).
- No booking had an engine stop, a memory stop or a harness fault.

## Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 16 mechanisms that are on, 18 that are off, 40 that are not built and 17 that are deleted.

- On: the form checks with the private form repair, masking, the agent slot, one slot for each session and 11 mechanisms with no switch of their own, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the candidate step, the V3 stages, the save of the engine requests and other mechanisms, for example the steering vector.
- Not built: for example the ledger, the obligations and the completion note.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-18 07:35 | The amendment of the registration: the commit, the machine, the hidden tests at home and the grading at home with the generated-token limits. |
| 2026-12-18 13:05 | The round stopped after the failed validity check, with 66 of 216 runs. The registration has no rule for this case. The calculation block stops at the check, so more runs could not change the outcome. |

No registered rule changed after the first scored run.
