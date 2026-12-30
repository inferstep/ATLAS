# Where does the time of the home card go?

Date 2026-12-30. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records, and one small comparison with a rule from before its runs.**
It changes no registered round, no threshold and no published result.

## The answer in short

- Bookings held the card for 21.7 of the 24 hours of a day. The night window takes 1.17 hours. About 1.1 hours are idle.
- The largest loss that the project can recover is inside the bookings. The harness graded the same unchanged work folder again and again.
  In the calibration this used about 11.4 of 74.1 hours (15 %, ESTIMATE).
- The harness now uses the last grade again when the folder is equal. New rules for new rounds also fill most of the idle time before the night window.
- The measured gain is not known yet. The comparison waits for the card.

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

The comparison did not run yet. This section gets its rule and its result.

## The forecast for the proof run

**Each number in this section is an INFERENCE.** The forecast is for one round that has the card alone.

The table of the forecast waits for the measured value of the comparison.

**The assumptions**

- The proof run has 960 runs: 160 tasks with 3 seeds in 2 arms. The regression group adds about 8 card hours to the case of today.
- The runs take as long as those of the calibration. These were runs of the bare model. The time of the ATLAS arm is not measured, so each number can grow.
- The hours for each day come from a simulation that draws from the 400 measured run times. It uses the night window, the 10 minutes of cleanup before it and the gap between two bookings.
- Two of the changes are in the booking service and are not live. They are a waiting booking behind the current one, and a window that ends after the nightly tests.
- When another experiment shares the card, the proof run gets about 8 to 10.5 hours each day. This has a larger effect than all the idle time.

An earlier forecast multiplied the median run by 1.199 and named this factor the overhead of the bookings.
Most of it is not overhead: the mean run is 1.139 times the median run, and the blocks add 1.055.

## Limits

- The calibration is one round with the bare model. Other rounds can have a different share of repeated checks.
- The page did not examine the two longer gaps.
