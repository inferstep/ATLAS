# Where does the time of the home card go?

Date 2026-12-30. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records, and one small comparison with a rule from before its runs.**
It changes no registered round, no threshold and no published result.

## The answer in short

- Bookings held the card for 21.7 of the 24 hours of a day. The night window takes 1.17 hours. About 1.1 hours are idle.
- The largest loss that the project can recover is inside the bookings. The harness graded the same unchanged work folder again and again.
  In the calibration this used about 11.4 of 74.1 hours (15 %, ESTIMATE).
- The harness now uses the last grade again when the folder is equal. New rules for new rounds also fill most of the idle time before the night window.
- In the comparison on four development tasks, the change saved 8.0 % of the run time (MEASURED). This is less than the estimate, so the forecast uses 8.0 %.
- All verdicts were equal with both versions of the harness, and all requests to the model were equal.

## Terms

- The **card** is the graphics card (GPU) of the home server.
- A **booking** reserves the card for one session, for at most 120 minutes. A **block** is the work of a round in one booking.
- The **night window** is 07:50 to 09:00 UTC. The nightly tests use the card then, and no booking can run.
- A **run** is one task with one seed. A **round** is a set of runs that one registration planned.
- The **harness** is the test program that starts each run. Its **relay** is between the coding client and the model.
- The **check** is the work of the relay before it sends a request to the model: it copies the work folder and grades the copy.
- The **folder is unchanged** when the reply before the check only read files (`read`, `glob`, `grep`) or had no tool call.
- The **calibration** is the round that measured the long tasks: 400 runs of the bare model in 43 blocks, 2026-12-22 to 2026-12-30.

## The card by day

These are the seven full UTC days from 2026-12-23 to 2026-12-29. The values are hours. All values are MEASURED.

| Day | Held by a booking | Night window | Idle before the window | Idle after the window | Gaps below 10 minutes | Longer gaps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12-23 | 22.02 | 1.17 | 0.74 | 0.01 | 0.06 | 0 |
| 12-24 | 22.03 | 1.17 | 0.23 | 0.01 | 0.16 | 0.40 |
| 12-25 | 20.73 | 1.17 | 1.26 | 0.01 | 0.60 | 0.25 |
| 12-26 | 21.99 | 1.17 | 0.77 | 0.01 | 0.06 | 0 |
| 12-27 | 22.07 | 1.17 | 0.71 | 0.02 | 0.03 | 0 |
| 12-28 | 20.78 | 1.17 | 2.01 | 0.02 | 0.02 | 0 |
| 12-29 | 22.27 | 1.17 | 0.50 | 0.02 | 0.04 | 0 |
| **Mean** | **21.70** | **1.17** | **0.89** | **0.01** | **0.14** | **0.09** |

**Source.** The start of a booking is the time at which the booking service made its log file.
The end is the time in the end record of the service. The service keeps these records for 7 days.
For the first bookings of 2026-12-23 the end record is gone, so the first line of the cleanup log gives the end.
In the 106 bookings that have both, that line is less than 1 second from the end record.
The table leaves out the booking of the personal model, because it gives the card to each experiment.

| Idle time | Recoverable | Reason |
| --- | --- | --- |
| Night window | About 0.6 to 0.75 hours each day | The nightly tests usually end by 08:17 UTC, but the window stays closed until 09:00. The change is in the booking service. |
| Before the window | Most of the 0.89 hours | A booking of 120 minutes cannot start after 05:40 UTC. A shorter last booking uses this time. |
| Gaps below 10 minutes | Most of the 0.14 hours | A gap is 0 to 0.3 minutes when another session waits. It is 2.4 to 6 minutes when one round is alone. The change is in the booking service. |
| Longer gaps | Not known | There were two, of 24 and 15 minutes. This page did not examine them. |

## Inside the blocks

This is the calibration: 43 blocks, 400 runs, 74.1 hours.

| Cause | Hours | Share | Kind | Recoverable |
| --- | ---: | ---: | --- | --- |
| Model calls | 51.2 | 69 % | MEASURED | No. This is the experiment. |
| Check of an unchanged folder | 11.4 | 15 % | ESTIMATE | Yes. The harness can use the last grade again. |
| Check of a changed folder | 1.8 | 2 % | ESTIMATE | No. The record needs this grade. |
| Client, tools and other pauses between calls | 3.6 | 5 % | ESTIMATE | No |
| Before the first call and after the last call of a run | 2.5 | 3 % | MEASURED | No |
| Outside the runs | 3.6 | 5 % | MEASURED | A part. See below. |

**Source.** The engine log gives the start and the end of each model call. The run rows give the start and the length of each run.
The request records give the tools of each reply. The number of calls in the log agrees with the records in all 400 runs.

**The estimate.** The records of the calibration hold no time of a check. So the page takes, for each run, the median pause after a reply
with only quick tools (`read`, `glob`, `grep`, `edit`, `write`). This is the time of one check in that run, and at most the full pause counts.

**The repeated checks.** The calibration has 12,806 pauses between two calls. In 11,152 of them the folder was unchanged.
The verdict of the whole check before and after these pauses was different 0 times.
So these checks used card time and gave no new information.

**Outside the runs.** The start of the blocks used 0.7 hours, the time between the runs 1.5 hours, and runs that the block end cut 1.4 hours.
A rule in the README now prevents the cut runs: a round starts no run that cannot end in its block.

## Two changes that this page does not recommend

- **A limit above 120 minutes.** The block starts and the cut runs cost about 3 minutes for each block, about 0.5 hours each day.
  A longer booking recovers a part of this, but each other session then waits longer. The limit stays.
- **An engine that stays loaded between blocks.** The first run starts a median of 46 seconds after the start of the block.
  So the gain is at most about 0.15 hours each day. An engine that keeps its cache can also change results. Each block starts a new engine, as before.

## The change

The relay now compares the copied folder with the last folder that it graded in the same run.
It compares the paths, types, modes, contents and link targets, and the modification times of the files and links, before the grader starts.
When all are equal, the relay uses the stored grade again and marks it in the request record.

- The label for the messages sent so far is calculated again for each request.
- A grader error is not used again.
- The grade of the final folder always comes from a new grader run.

The [README of the harness](../../../scripts/eval/README.md) describes the new fields.

## The comparison

The rule was written before the first run. It compares the harness without the change (commit `d4f69a41`) and with it (commit `d1f143bf` of the branch).

- **Tasks:** the first task of each of the four groups of the development split: short, medium, long with one message, long with more messages.
- **Runs:** each task one time with each commit, one directly after the other. The order changed from task to task. The seed is 1642, with the bare model.
- **Booking:** gpu-RB3FB7 on 2026-12-30, from 20:07 to 20:36 UTC. Both commits used the same engine, and its cache was erased before each run.
- **Limits of a run:** 32,768 tokens of context, 4,096 tokens for each reply, and the budget of generated tokens.
- **Engine image:** `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`
- **Client image:** `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d`
- **Grader image:** `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`

| Measure, all four tasks (MEASURED) | Without the change | With the change |
| --- | ---: | ---: |
| Median pause after a reply that only read files (25 pauses) | 0.98 s | 0.19 s |
| Grader runs, without the three controls before each run | 57 | 19 |
| Grader seconds | 166.2 | 71.8 |
| Time of the runs | 775.8 s | 693.6 s |
| Engine busy, share of the runs | 75 % | 85 % |

The engine was busy for 66 % of the full block of 1,781 seconds. The block has the runs of both commits and the start of the engine.

**The two versions did the same work.** Each pair had the same number of model calls. All requests were equal when the page ignores
random identifiers and times. All verdicts of all checks were equal too.

**The gain of the change alone.** The server also did other work, and two grader runs were very slow: 72 seconds without the change and 44 seconds with it.
In both places the folder had changed, so the change cannot affect them. The next table thus counts only the 32 pauses in which the harness used a grade again.

| Task | Pauses with a reused grade | Without the change | With the change | Saved share of the run |
| --- | ---: | ---: | ---: | ---: |
| Short | 2 | 21.6 s | 3.3 s | 7.3 % |
| Medium | 5 | 7.5 s | 1.0 s | 5.8 % |
| Long, one message | 9 | 9.9 s | 1.8 s | 3.7 % |
| Long, more messages | 16 | 33.1 s | 3.9 s | 14.9 % |
| **All** | **32** | **72.0 s** | **10.0 s** | **8.0 %** |

This second table was made after the result was known. The rule did not name it.

**Why the gain is smaller than the estimate.** A pause after a reply that only read files took a mean of 1.3 seconds here, and 4.7 seconds in the calibration.
The method of the estimate is not too high on these tasks: it gives 19.6 seconds for the pauses after such replies, and the change saved 27.7 seconds there.
So a round with slower graders can save more than 8.0 %. This is a HYPOTHESIS until such a round runs with the change.

**The fourth pair ended early.** The last request was larger than the context of 32,768 tokens, and the engine refused it.
This happened with both commits, so the change did not cause it.

**After the comparison**, one detail of the harness changed. The comparison of two folders now ignores the modification time of a folder, but not of a file.
A new function of the harness restores the protected files of a task in each copy, and this gives their folders a new time.
The four tasks have no protected files.

## The forecast for the proof run

**Each number in this section is an INFERENCE.** The forecast is for one round that has the card alone.

The runs are 95 % of the block time in the calibration. So 8.0 % of the run time is 7.6 % of the card hours.

| Case | Card hours | Hours each day | Days |
| --- | ---: | ---: | ---: |
| Before this change | 189 | 21.0 | 9.0 |
| With the change | 175 | 21.0 | 8.3 |
| Also the next booking in the queue and a shorter last booking before the window | 175 | 22.3 | 7.8 |
| Also a window that ends at about 08:20 UTC | 175 | 23.0 | 7.6 |
| Token limits doubled, before this change | 377 | 21.0 | 18.0 |
| Token limits doubled, with the first three changes | 348 | 22.3 | 15.6 |

If the proof run has as many slow checks as the calibration, the saving is about 15 %. Then the card hours are about 160 and not 175.
The first blocks of the proof run show which value is correct: compare `grader_s` with the time of the runs.

**The assumptions**

- The proof run has 960 runs: 160 tasks with 3 seeds in 2 arms. The regression group adds about 8 of the 189 card hours.
- The runs take as long as those of the calibration. These were runs of the bare model. The time of the ATLAS arm is not measured, so each number can grow.
- The hours for each day come from a simulation that draws from the 400 measured run times. It uses the night window, the 10 minutes of cleanup before it and the gap between two bookings.
- Two of the changes are in the booking service and are not live. They are a waiting booking behind the current one, and a window that ends after the nightly tests.
- When another experiment shares the card, the proof run gets about 8 to 10.5 hours each day. This has a larger effect than all the idle time.

An earlier forecast multiplied the median run by 1.199 and named this factor the overhead of the bookings.
Most of it is not overhead: the mean run is 1.139 times the median run, and the blocks add 1.055.

## Limits

- The calibration is one round with the bare model. Other rounds can have a different share of repeated checks.
- The comparison has four tasks with one seed. It shows that the change works and gives a first size of the gain. It gives no error range.
- The server also did other work. Its load was from 1 to 19, with a median of 4. A data preparation ran during the first run.
- The load was above 10 during most of the fourth pair, and this can make its gain too large. Without this pair, the saved share is 5.7 %.
  The proof run then needs about 179 card hours.
- The page did not examine the two longer gaps.
