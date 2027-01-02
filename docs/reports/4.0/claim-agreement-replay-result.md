# Result of the claim agreement replay

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Result of the [registration of the claim agreement replay](claim-agreement-replay.md). Part 3c, section 3c.6 and Part 5, section 5.6 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.
This page holds counts and SHA-256 values (Secure Hash Algorithm 256-bit digests) only. It holds no message, no file content and no task name.

**Outcome: NOT BETTER THAN THE CONTROL.** All seven validity checks pass.
On the first tasks, inside one task, the area under the receiver operating characteristic curve (AUROC) of agreement is 0.583.
The task-only control gives 0.494. The difference is +0.089, and its 95 % interval is [-0.114, +0.287]. The interval includes 0, so the
registered condition for BETTER is not met. Over all tasks, agreement (0.630) is 0.018 below the control (0.649).

**What follows.** By the [outcomes](claim-agreement-replay.md#outcomes) of the registration, the agreement line stops.
No new registration on the unused claims of GF-1199 follows, and no mechanism follows.

## Time of the first scored request

| Event | Time (UTC, Coordinated Universal Time) |
| --- | --- |
| Registration commit `f8aca886ca5b` | 2026-12-19T08:45:30Z |
| First scored request (from the driver records) | 2026-12-19T09:02:18Z |

The registration commit is earlier than the first scored request. No later commit changes the registration page.

## The bookings

Each booking of the graphics card passed the engine check before its first request. The total booking time is 224 minutes of the cap of 480 minutes.

| Booking | Step | Start (UTC) | End (UTC) | Rows done at the end |
| --- | --- | --- | --- | --- |
| 1 | samples | 09:01:27 | 10:15:39 | 95 of 281 |
| 2 | samples | 12:04:13 | 13:54:36 | 233 of 281 |
| 3 | samples | 17:02:06 | 17:39:36 | 281 of 281 |
| 4 | control | 17:43:31 | 17:45:19 | 281 of 281 controls |

Booking 1 stopped before it sent row 96. A record compression job of the development server packed the stored folder of GF-1157 into an archive
during the booking, so the driver found no stored record for row 96. No request was incomplete. The archive test of that job passed before it removed the folder.
Before booking 2, the folder was unpacked from the archive. The unpacked folder agrees with the archive, and all 5,941 files agree with the
SHA-256 list of GF-1157. The input list built from the unpacked folder has the same SHA-256 as before.
Booking 2 and booking 3 continued at the first row with no record. Booking 2 stopped by the registered time margin.

## Files of the result

| Other file | SHA-256 |
| --- | --- |
| Class file `classes.jsonl` | `c62bc429d7e8e817103ab655c369e8a460817b0f1f2d4c45e5bc14b4676f3b06` |
| Sample records `samples.jsonl` | `9d8db56b319ceb965e40745e732c5fa6a3cc6744a9ec59f497319a7af98ad16d` |
| Control records `control.jsonl` | `4f365991c77368a7a947636e2031d772207b34e04d3108a5e40f8fc1c2085f2a` |
| Output of `calculation.py` | `e25f972a550263a0232574067b74cec331964f5cd7e552be393bc4136b5a5797` |
| Output of the second count `recount.py` | `5e18ba70b98b639f76f98279f7e023799cf31f4555d46ff8ef8c0d45d497a495` |

The class step wrote the class file and its SHA-256 before the grades joined. The private files of the
[registration](claim-agreement-replay.md#private-files) have the SHA-256 values that the registration gives. Each booking checked them before the engine started.

## Class counts

The output of the calculation below gives the class counts by label and by kind of task. In short:

| Kind of task | Label | Claims | Claim samples | Tool call samples | Other samples |
| --- | --- | --- | --- | --- | --- |
| First | true | 191 | 409 | 163 | 1 |
| First | false | 79 | 130 | 101 | 6 |
| New | true | 10 | 21 | 9 | 0 |
| New | false | 1 | 1 | 2 | 0 |

No sample has the class other with the reason error. Three samples stopped at the length limit, and four samples have no text.

## Validity checks

| Check | Result |
| --- | --- |
| (a) the input count is 281, and each input has three samples, a class line and a control | pass |
| (b) the prompt tokens of each sample equal the stored prompt tokens | pass |
| (c) the completion tokens of each sample are at most its allowance | pass |
| (d) each booking passes the engine check | pass |
| (e) at most 10 samples have class other with the reason error | pass |
| (f) the second count agrees | pass |
| (g) the registration commit is earlier than the first scored request | pass |

## The three parts of the result

**Gains.** The rules fire on these false claims. Each one is a run that a continuation could save at most. This replay does not measure a continuation, so no gain is measured.

| Rule | False claims on which it fires, first tasks (of 79) | New tasks (of 1) |
| --- | --- | --- |
| R1 (continue when 0 of 3 samples claim) | 15 | 0 |
| R2 (continue when fewer than 2 of 3 samples claim) | 35 | 1 |
| R3 (continue when fewer than 3 of 3 samples claim) | 57 | 1 |

**Regressions.** The rules fire on these true claims. On each one, a rule adds work to a run that was already correct.
T of a claim is the completion tokens of its three samples plus 1 token of the control. On all 201 true claims, T adds at least 320,432 generated tokens.
That is 22.43 % of the 1,428,820 generated tokens of these runs, and 2.358 GPU hours.

| Rule | True claims on which it fires (of 201) | T of these claims | GPU hours of these claims |
| --- | --- | --- | --- |
| R1 | 20 | 30,969 | 0.228 |
| R2 | 49 | 77,789 | 0.572 |
| R3 | 104 | 186,381 | 1.352 |

On the first tasks, each rule fires on a larger share of false claims than of true claims. But the control ranks the claims inside one task as well as
agreement does, within the 95 % intervals.

**Uncertainty.**
- The 95 % intervals come from 2,000 task bootstrap draws with the seed 415. The interval of the difference inside one task is 0.401 wide.
- Only 6 first tasks have both a true and a false claim, so only these tasks give pairs inside one task.
- The new tasks are NOT TESTED. They have 1 task with both labels, and the count rule needs 4. Their values in the output come from 1 false claim, and they show nothing.
- The AUROC over all tasks includes the difficulty of the tasks. A signal that only tells easy tasks from hard tasks gets a high value there.
- The replay does not measure a continuation. A continuation after a disagreement can deliver a task, or it can break a correct run. Nothing here measures either effect.

## Delivered tasks for each GPU hour

| Value | Result |
| --- | --- |
| Delivered runs of the stored rounds | 213 of 396 |
| Engine GPU hours of the stored runs | 21.070 |
| Delivered runs for each GPU hour, stored runs | 10.109 |
| The same with the samples and the control of each claim added (3.684 GPU hours, no gain counted) | 8.605 |
| GPU hours of the replay, with the smoke requests | 3.695 |
| Prompt tokens of the replay | 9,063,472 |
| Calls of the replay | 1,127 |
| Wall-clock time in the bookings with requests | 3.731 hours |

## Output of the calculation

This is the unchanged output of `calculation.py`. Its SHA-256 is in the [files of the result](#files-of-the-result).

```text
SHA-256 of classes.jsonl: c62bc429d7e8e817103ab655c369e8a460817b0f1f2d4c45e5bc14b4676f3b06
SHA-256 of records/samples.jsonl: 9d8db56b319ceb965e40745e732c5fa6a3cc6744a9ec59f497319a7af98ad16d
SHA-256 of records/control.jsonl: 4f365991c77368a7a947636e2031d772207b34e04d3108a5e40f8fc1c2085f2a
The registration commit f8aca886ca5b at 2026-12-19T08:45:30Z; the first scored request at 2026-12-19T09:02:18Z
Samples with class other and the reason error: 0. Bookings with requests: 4
Second count: agrees
| (a) the input count is 281, and each input has three samples, a class line and a control | pass |
| (b) the prompt tokens of each sample equal the stored prompt tokens | pass |
| (c) the completion tokens of each sample are at most its allowance | pass |
| (d) each booking passes the engine check | pass |
| (e) at most 10 samples have class other with the reason error | pass |
| (f) the second count agrees | pass |
| (g) the registration commit is earlier than the first scored request | pass |

| Kind of task | Label | Claims | Claim samples | Tool call samples | Other samples | Score 0/1/2/3 |
| first | true | 191 | 409 | 163 | 1 | 19/27/53/92 |
| first | false | 79 | 130 | 101 | 6 | 15/20/22/22 |
| new | true | 10 | 21 | 9 | 0 | 1/2/2/5 |
| new | false | 1 | 1 | 2 | 0 | 0/1/0/0 |
Other samples by reason: {'error': 0, 'length': 3, 'no text': 4}
Controls with no value: 0

The first tasks: 270 claims (191 true, 79 false) on 22 tasks. Tasks with both labels (the count before the round): 6
| Signal | AUROC over all tasks | AUROC inside one task |
| agreement | 0.630 [0.528, 0.711] | 0.583 [0.392, 0.727] |
| control | 0.649 [0.480, 0.733] | 0.494 [0.400, 0.558] |
| difference | -0.018 [-0.121, +0.193] | +0.089 [-0.114, +0.287] |
| Rule | Fires on true claims | Count | Fires on false claims | Count |
| R1 | 0.099 [0.056, 0.148] | 19 | 0.190 [0.062, 0.264] | 15 |
| R2 | 0.241 [0.161, 0.324] | 46 | 0.443 [0.233, 0.580] | 35 |
| R3 | 0.518 [0.411, 0.625] | 99 | 0.722 [0.591, 0.842] | 57 |

The new tasks: 11 claims (10 true, 1 false) on 6 tasks. Tasks with both labels (the count before the round): 1
| Signal | AUROC over all tasks | AUROC inside one task |
| agreement | 0.800 [0.500, 1.000] | 1.000 [1.000, 1.000] |
| control | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| difference | +0.800 [+0.500, +1.000] | +1.000 [+1.000, +1.000] |
| Rule | Fires on true claims | Count | Fires on false claims | Count |
| R1 | 0.100 [0.000, 0.333] | 1 | 0.000 [0.000, 0.000] | 0 |
| R2 | 0.300 [0.000, 0.667] | 3 | 1.000 [1.000, 1.000] | 1 |
| R3 | 0.500 [0.222, 0.800] | 5 | 1.000 [1.000, 1.000] | 1 |

The 201 true claims: T adds at least 320432 generated tokens, 0.2243 of the 1428820 generated tokens of their runs, and 2.358 GPU hours
| Rule | True claims on which it fires | T of these claims | GPU hours of these claims | False claims on which it fires |
| R1 | 20 | 30969 | 0.228 | 15 |
| R2 | 49 | 77789 | 0.572 | 36 |
| R3 | 104 | 186381 | 1.352 | 58 |

Delivered runs: 213 of 396. Engine GPU hours of the stored runs: 21.070. Delivered runs per GPU hour: 10.109
With the samples and the control of each claim (3.684 GPU hours, no gain counted): 8.605
The replay: 3.695 GPU hours with the smoke requests, 9063472 prompt tokens, 1127 calls, 3.731 hours of wall-clock time in its bookings

Outcome: NOT BETTER THAN THE CONTROL
```

## Output of the second count

This is the unchanged output of `recount.py`. It parses the records with its own code and counts the pairs one by one.

```json
{
 "first R1 false": 15,
 "first R1 true": 19,
 "first R2 false": 35,
 "first R2 true": 46,
 "first R3 false": 57,
 "first R3 true": 99,
 "first agreement all": 0.6303598648021738,
 "first agreement inside": 0.583029197080292,
 "first control all": 0.6487176088541321,
 "first control inside": 0.4936131386861314,
 "first false claim": 130,
 "first false other": 6,
 "first false tool call": 101,
 "first true claim": 409,
 "first true other": 1,
 "first true tool call": 163,
 "new R1 false": 0,
 "new R1 true": 1,
 "new R2 false": 1,
 "new R2 true": 3,
 "new R3 false": 1,
 "new R3 true": 5,
 "new agreement all": 0.8,
 "new agreement inside": 1.0,
 "new control all": 0.0,
 "new control inside": 0.0,
 "new false claim": 1,
 "new false other": 0,
 "new false tool call": 2,
 "new true claim": 21,
 "new true other": 0,
 "new true tool call": 9
}
```
