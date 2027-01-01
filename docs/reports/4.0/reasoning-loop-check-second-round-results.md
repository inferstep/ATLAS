# Results of the second round of the reasoning loop check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-17. [Issue #1142](https://github.com/inferstep/ATLAS/issues/1142). Part 8, section 8.8, row 2.5c of the 4.0 plan.
This report gives the results of the registered round. [Registration](reasoning-loop-check-second-round.md)

**Result: NO DIFFERENCE.**

- The ON arm delivered 35 of 66 runs, and the OFF arm delivered 37 of 66 runs.
- The probability by chance is 1 for "ON above OFF" and 1/4 for "ON below OFF". The registered limit is 0.10.
- **This result does not prove that the arms are equal.** The round found no difference that passes the limit.

**Effect.** By the registered rule, one pull request deletes the check, and there is no third round. This change does not touch the check or its switch. The switch stays off.

The result is about this check only. It makes no statement about ATLAS as a whole.
The registration defines the terms of this report: arm, cut, offline check, delivered, acts, charged too much and pair. A task number is the position of the task in the suite.

## Count after the round

The run rules ask for four or more tasks with an undelivered OFF run in which the check acts. The count after the round is **4**: the tasks 3, 15, 16 and 18.
So the row "Not tested" is not true. The count is exactly at the limit. Before the round, the stored runs gave the count 7.

## Start condition

| Item | Value |
| --- | --- |
| Commit of the round | `b07a57349872c99d90ab9b8a520e33a900880c5f`, for both programs and for the harness |
| SHA-256 of the program OFF | `477f2993d38991610de6924d32cc63d6d7ad01e75a2873ab15acef84bcab1e54` |
| SHA-256 of the program ON | `d56cd1d6cf7dd26e9cb23fd0bd10026dcdeea9c9c3d53d4443617a69fbfb68da` |
| Difference of the ON source | One line: `1 1 services/proxy/cmd/atlas-endpoint/main.go` |
| Go version | go1.24.0 |
| SHA-256 of the model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

- All five [start conditions](reasoning-loop-check-second-round.md#start-conditions) were true at 07:11 UTC on 2026-12-17. The first scored run started at 07:12:05 UTC.
- The last seed scan read 221 `runs.jsonl` files on the development server. No file had a run with one of the seeds 44 to 49.
- The [amendment](reasoning-loop-check-second-round.md#amendment-before-the-first-scored-run) names the commit and the machine. Its commit is from 07:10:27 UTC, and its text was on the issue at 07:10:42 UTC.
- After the round, both program hashes, the model file hash and the clean checkout were the same as before.

## Validity checks

Each [validity check](reasoning-loop-check-second-round.md#validity-checks) passed before the calculation ran.

| Check | OFF | ON |
| --- | ---: | ---: |
| Rows with the registered settings, in the registered order | 66 | 66 |
| Loop gate records with `pass` in the saved turns | 0 | 753 |
| Loop gate records with `reject` in the saved turns | 0 | 15 |
| Loop gate records with `repair` in the saved turns | 0 | 0 |

The 15 records with `reject` are the 15 cuts. The offline check finds a loop in the same number of ON replies.

## Output of the calculation

The unchanged [calculation block](reasoning-loop-check-second-round.md#calculation) ran one time, after all 132 rows were complete and graded:

```text
Pairs: 66
Delivered OFF: 37
Delivered ON: 35
ON above OFF: p = 1
ON below OFF: p = 1/4
Tasks with an OFF run in which the check acts: 8
Tasks with an undelivered one of these runs: 4
Undelivered ON runs charged too much: 0
ON above OFF with these runs as delivered: p = 1
```

| Result | Is the condition true? |
| --- | --- |
| No result | No. The cap did not stop the round, no run is missing, and each validity check passed |
| No result, harness fault | No. No undelivered ON run was charged too much |
| Harm | No. ON is below OFF, but p is 1/4 |
| Not tested | No. The count is 4 |
| Gain | No. ON is not above OFF |
| No difference | Yes |

## Delivered runs

| Arm | Runs | Delivered | Delivered, short | Delivered, medium | Delivered, long |
| --- | ---: | ---: | ---: | ---: | ---: |
| OFF | 66 | 37 | 23 of 30 | 7 of 18 | 7 of 18 |
| ON | 66 | 35 | 23 of 30 | 7 of 18 | 5 of 18 |

| Task | Size | Delivered OFF, of 6 | Delivered ON, of 6 |
| ---: | --- | ---: | ---: |
| 1 | short | 3 | 3 |
| 2 | short | 5 | 5 |
| 3 | short | 3 | 3 |
| 4 | short | 6 | 6 |
| 5 | short | 6 | 6 |
| 11 | medium | 2 | 2 |
| 15 | medium | 1 | 1 |
| 16 | medium | 4 | 4 |
| 18 | long | 0 | 0 |
| 21 | long | 6 | 5 |
| 24 | long | 1 | 0 |

The delivery differs in 6 of the 66 pairs:

| Task | Seed | Delivered arm | Does the offline check find a loop in this pair? |
| ---: | ---: | --- | --- |
| 3 | 44 | ON | Yes, in both arms |
| 16 | 44 | ON | Yes, in both arms |
| 3 | 49 | OFF | Yes, in both arms |
| 16 | 45 | OFF | Yes, in both arms |
| 24 | 45 | OFF | No |
| 21 | 49 | OFF | No |

## Replies with a loop

| Arm | Engine calls for requests with tools | Replies with a loop | Full reply ended by itself | Full reply ended at the output limit |
| --- | ---: | ---: | ---: | ---: |
| OFF | 757 | 18 | 14 | 4 |
| ON | 768 | 15 | 10 | 5 |

In ON, the client got the cut reply in all 15 cases. The harness reads each engine reply to its end, so the table can give the end of the full reply also for ON.

The next table gives each of these replies. "Tokens before" is the position at which the offline check finds the loop. "Request" is the position of the client request in its run.

| Task | Seed | Request | Tokens before | Tokens of the full reply | End of the full reply | Arms with this reply |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 3 | 44 | 1 | 1,267 | 3,958 | By itself | Both |
| 5 | 44 | 1 | 629 | 1,936 | By itself | Both |
| 5 | 44 | 3 | 1,054 | 2,550 | By itself | OFF |
| 5 | 44 | 4 | 494 | 1,295 | By itself | OFF |
| 16 | 44 | 7 | 2,007 | 4,096 | Output limit | Both |
| 16 | 45 | 7 | 1,627 | 4,096 | Output limit | Both |
| 15 | 46 | 9 | 641 | 2,794 | By itself | Both |
| 18 | 46 | 10 | 1,666 | 4,096 | Output limit | Both |
| 1 | 47 | 5 | 1,547 | 3,600 | By itself | Both |
| 3 | 47 | 1 | 2,176 | 4,096 | Output limit | Both |
| 4 | 47 | 1 | 2,211 | 3,584 | By itself | Both |
| 21 | 47 | 20 | 1,161 | 3,798 | By itself | OFF |
| 15 | 48 | 7 | 568 | 1,746 | By itself | Both |
| 2 | 49 | 1 | 1,645 | 3,670 | By itself | Both |
| 2 | 49 | 5 | 448 | 1,814 | By itself | OFF |
| 3 | 49 | 1 | 1,736 | 2,594 | By itself | Both |
| 3 | 49 | 2 | 846 | 1,055 | By itself | OFF |
| 3 | 49 | 2 | 3,570 | 4,096 | Output limit | ON |
| 4 | 49 | 2 | 1,321 | 3,872 | By itself | Both |
| 24 | 49 | 12 | 594 | 1,030 | By itself | ON |

## How the runs ended

| End of the run | OFF | ON |
| --- | ---: | ---: |
| The client ended the run | 45 | 44 |
| Token limit | 9 | 7 |
| Call limit | 8 | 10 |
| Client exit | 4 | 5 |
| Together | 66 | 66 |

- **Client exit.** All 9 runs ended after three replies in a row that the client got with the finish reason `length`. The engine answered each call with the status 200.
  So none of them is a harness fault, and each one counts as not delivered.
- In both arms, the tasks and seeds 1/45, 1/46, 2/46 and 3/47 ended with a client exit. In ON, task 3 with seed 49 is the fifth one.
- **Repeated attempts:** none in OFF and none in ON.
- **Stopped attempts:** none in OFF and none in ON. There was no harness fault, engine stop or grading fault.

## What the result shows

**Observations**

- In the 13 pairs in which the check finds the same first loop in both arms, each arm delivered 7 runs.
- The two arms differ by two runs, in tasks 21 and 24. The check cut no reply in these two ON runs.
- In 10 of the 15 cuts, the full reply ended by itself. In OFF, 14 of the 18 replies with a loop ended by themselves.
- In 47 of the 66 pairs, all replies have the same length and the same end. The other pairs include 6 pairs with no loop in either arm. So two runs with the same seed can differ without a cut.
- OFF generated 640,350 tokens, and ON generated 668,333. Without the tokens after each cut, ON has 642,274.
- The 66 runs of OFF took 16,564 seconds, and those of ON took 17,358 seconds. The times of ON include the part of each reply after a cut.

**Established**

- Under the registered rule, the check has no measured gain on these 11 tasks.
- A cut did not cause the two lost runs of tasks 21 and 24, because these runs have no cut.
- A cut can be one of the three replies that stop the client. In task 3 with seed 49, the check cut the first two replies, and the third reply reached the output limit.
  Without a cut, the first reply ended by itself, and the OFF run was delivered.

**Hypotheses.** This round did not test them:

- A cut can gain little, because most of the loops that this check finds end by themselves.
- The two lost runs of tasks 21 and 24 come from the normal difference between two runs.

## Parts of the endpoint

The [pipeline inventory](pipeline-inventory.md) names all parts that are on, off and not built. In this round:

- On in both arms: for example the form checks, the private form repair and masking.
- Off in both arms: for example the repeated tool call check, the repeated output text check and the candidate step.
- Not built: for example the tool map and the corrective line after repeated failures.
- The inventory is newer than the commit of the round. It has one slot for each session as on. This part was not built at the commit of the round.

## Machine, GPU hours and cost

| Item | Value |
| --- | --- |
| Machine | Rented virtual machine at Vast.ai, instance 66363874, host id 79466, machine id 23867, RTX 5060 Ti with 16 GB, driver 580.95.05 |
| Rental | 2026-12-17 06:04 to 17:13 UTC, 11.16 hours |
| Price | 0.205 US dollars for each hour |
| Cost | 2.29 US dollars |

All 132 runs ran on this machine. It is destroyed.

| Block | Start (UTC) | End (UTC) | Seconds |
| --- | --- | --- | ---: |
| Proof requests | | | 138 |
| Smoke check | 06:27:31 | 07:05:23 | 2,272 |
| 1 | 07:11:08 | 08:43:01 | 5,513 |
| 2 | 08:43:28 | 10:16:24 | 5,576 |
| 3 | 10:17:31 | 11:57:48 | 6,017 |
| 4 | 11:59:13 | 13:36:02 | 5,809 |
| 5 | 13:37:18 | 15:08:28 | 5,470 |
| 6 | 15:10:00 | 16:45:31 | 5,731 |
| 7 | 16:47:42 | 16:58:25 | 643 |
| Total | | | 37,169 |

The total is 10.32 GPU hours. The registered cap is 14 GPU hours.

## Grading and deviations

- The hidden tests stayed on the development server. The machine got the 11 tasks without hidden tests and without reference solutions.
  The development server opened each packed work folder and graded it after the last run.
- Nobody read a grade, a total or the output of the harness before all 132 rows were complete and graded.
- No rule, seed, task, run order or fixed setting changed after the first scored run. There is no deviation from the registration and its amendment.

## Limits

- **Slots.** The endpoint used the slot value 1 in both arms. The release configuration uses 2. This round does not show the effect of the check with that value.
- **Power.** Only a task with a difference between the arms adds evidence, and only two tasks have one. So the round can miss a true gain or a true loss.
- **Tasks.** The result applies only to these 11 tasks. Old runs with a loop selected them.
- **One configuration.** The result is for one model file, one engine image, one client image and one output limit.
- **Times.** The times are from the rented machine. Do not compare them with times of the development server.

## Private records

A private folder on the development server holds the rows, the replies, the saved turns, the logs, the round record and the scripts.
The repository omits them, because they contain text of a private suite.

The manifest is a list with the SHA-256 of 3,614 files. Each file passed the check of the list.
The SHA-256 of the manifest is `8cf7cc49854acbe28e47c1520d93c23ef821a77d017ebeaf295d8bc3f2872fae`.
