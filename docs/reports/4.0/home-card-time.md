# Where does the time of the home card go?

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2026-12-30. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records, and one small comparison with a rule from before its runs.**
It changes no registered round, no threshold and no published result.

## The answer in short

- Bookings held the card for 21.7 of the 24 hours of a day. The night window takes 1.17 hours. About 1.1 hours are idle.
- The largest known loss is inside the bookings. The harness graded the same unchanged work folder again and again.
  In the calibration this used about 11.4 of 74.1 hours of its blocks (15 %, ESTIMATE). This is 16 % of its run time.
- The harness now uses the last grade again when the folder is equal. New rules for new rounds also use a part of the idle time before the night window.
- The comparison has four development tasks. In the 32 pauses with a reused grade, the pauses became 62.0 seconds shorter.
  This is 8.0 % of the run time without the change. The total run time fell by 10.6 %, but the server also did other work. So no value is the exact effect of the change.
- The gain is less than the estimate of 16 % of the run time, so the forecast uses 8.0 %.
- All verdicts were equal with both versions of the harness. All requests to the model were equal after the removal of random identifiers and times.
- For 8.1 of the 21.7 hours, no record shows what the booking did. These hours are UNKNOWN.

## Terms

- The **card** is the graphics card (GPU) of the home server.
- A **booking** reserves the card for one session, for at most 120 minutes. A **block** is the work of a round in one booking.
- The **night window** is 07:50 to 09:00 UTC. The nightly tests use the card then, and no booking can run.
- A **run** is one task with one seed. A **round** is a set of runs that one registration planned.
- The **harness** is the test program that starts each run. Its **relay** is between the coding client and the model.
- The **check** is the work of the relay before it sends a request to the model: it copies the work folder and grades the copy.
- The **wake delay** is the time between the end of a booking and the start of the next one, when no 10 minutes pass.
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

The first booking after the window started 18 to 83 seconds after 09:00 UTC. The median is 52 seconds. The page does not count this gap as recoverable.
One longer gap started on 12-24 at 05:41, one minute after the last start time of a booking of 120 minutes. The cause of the two longer gaps is UNKNOWN.

## Inside the bookings by day

The values are hours for the same seven days. The first part is the calibration. The second part is all other bookings.

| Cause | Kind | 12-23 | 12-24 | 12-25 | 12-26 | 12-27 | 12-28 | 12-29 | Mean |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Calibration: model calls | MEASURED | 1.77 | 2.56 | 7.71 | 5.47 | 7.25 | 7.36 | 8.43 | 5.79 |
| Check of an unchanged folder | ESTIMATE | 0.60 | 0.49 | 2.26 | 0.81 | 1.13 | 2.09 | 1.44 | 1.26 |
| Check of a changed folder | ESTIMATE | 0.07 | 0.10 | 0.45 | 0.21 | 0.16 | 0.21 | 0.21 | 0.20 |
| Client, tools and other pauses between calls | ESTIMATE | 0.41 | 0.11 | 0.62 | 0.25 | 0.25 | 0.43 | 0.26 | 0.33 |
| Before the first call and after the last call of a run | MEASURED | 0.24 | 0.07 | 0.47 | 0.35 | 0.18 | 0.24 | 0.33 | 0.27 |
| Start of the blocks | MEASURED | 0.03 | 0.04 | 0.13 | 0.04 | 0.05 | 0.09 | 0.09 | 0.07 |
| Between two runs | MEASURED | 0.03 | 0.05 | 0.36 | 0.25 | 0.11 | 0.16 | 0.20 | 0.16 |
| Runs that the block end cut | MEASURED | 0.59 | 0 | 0 | 0 | 0 | 0.35 | 0 | 0.13 |
| Stop of the blocks | MEASURED | 0.01 | 0.01 | 0.09 | 0.06 | 0.06 | 0.06 | 0.06 | 0.05 |
| Empty block | MEASURED | 0 | 0 | 0.03 | 0 | 0 | 0 | 0 | 0.00 |
| Other bookings: model calls | MEASURED | 0 | 0.86 | 0 | 3.69 | 10.94 | 9.05 | 10.11 | 4.95 |
| Other bookings: start of the blocks | MEASURED | 0 | 0 | 0 | 0.02 | 0.14 | 0.25 | 0.45 | 0.12 |
| Other bookings: stop of the blocks | MEASURED | 0 | 0 | 0 | 0.03 | 0.20 | 0.43 | 0.61 | 0.18 |
| Other bookings: between model calls | UNKNOWN | 0 | 0 | 0 | 0.03 | 0.08 | 0.06 | 0.07 | 0.03 |
| Other bookings: remainder of three bookings with no clock time | UNKNOWN | 0 | 0.19 | 0 | 0 | 0 | 0 | 0 | 0.03 |
| Other bookings: no record of the model calls | UNKNOWN | 18.27 | 17.55 | 8.60 | 10.79 | 1.54 | 0 | 0.02 | 8.11 |
| **Held by a booking** | MEASURED | **22.02** | **22.03** | **20.73** | **21.99** | **22.07** | **20.78** | **22.27** | **21.70** |

**Source.** The engine log of a block gives the start and the end of each model call. The end time of this log is inside one booking of the first table.
For the calibration, the run rows give the start and the length of each run, and the request records give the tools of each reply.
The start of a block goes from the start of the booking to the first run, or to the first model call when the booking is not of the calibration.
The time of a cut run also has the stop of its block.
Three bookings of 12-24 have engine logs with elapsed times and no clock time. These logs give the length of 559 model calls, together 3,089 seconds.
They do not show how the other 0.19 hours divide into the start, the stop and the time between the calls.
The empty block is of 12-25. It ended after 113 seconds with no run.
Most bookings of the first four days left no engine log on the server. The page does not guess what they did.

## The recoverable hours by day

Each value is an ESTIMATE and an upper limit.

| Cause | 12-23 | 12-24 | 12-25 | 12-26 | 12-27 | 12-28 | 12-29 | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Check of an unchanged folder, in the calibration only | 0.60 | 0.49 | 2.26 | 0.81 | 1.13 | 2.09 | 1.44 | 1.26 |
| Runs that the block end cut | 0.59 | 0 | 0 | 0 | 0 | 0.35 | 0 | 0.13 |
| Before the window, with a shorter last booking | 0 | 0 | 1.08 | 0 | 0 | 1.83 | 0 | 0.42 |
| Night window, after the end of the nightly tests | 0.76 | 0.74 | 0.79 | 0.84 | 0.81 | 0.82 | 0.71 | 0.78 |
| Wake delays | 0.02 | 0.12 | 0.57 | 0.01 | 0.01 | 0.01 | 0.01 | 0.10 |
| **All** | **1.97** | **1.35** | **4.70** | **1.66** | **1.95** | **5.10** | **2.16** | **2.70** |

- **Before the window.** A booking of 120 minutes cannot start after 05:40 UTC. A shorter booking needs at least 45 minutes and 10 minutes of cleanup.
  Only two of the seven days had this time: 65 minutes on 12-25 and 110 minutes on 12-28. This is at most 47 % of the 6.2 idle hours before the window.
  On the other five days, the rule for shorter bookings recovers nothing.
- **Night window.** The last file of the nightly report was from 08:09 to 08:17 UTC on these days. The value is the time from this file to 09:00.
- **Wake delays.** A gap was 0.02 to 0.29 minutes when another booking waited. The value is the part of each gap above 0.2 minutes.
- **Not recoverable:** the model calls, because they are the experiment, and the check of a changed folder, because the record needs its grade.
  The page also counts the client, the tools, and the start and stop of the blocks as not recoverable. "Two changes that this page does not recommend" gives the reasons for the block starts.
- **Not known:** if the 8.1 hours without a record, the other unknown time in the bookings and the two longer gaps have a recoverable part.

## The complete calibration

The calibration is 43 blocks with 400 runs and 74.1 hours, from 2026-12-22 to 2026-12-30. Its smoke check is one more booking of 922 seconds, and the page does not count it here.

| Cause | Hours | Share | Kind |
| --- | ---: | ---: | --- |
| Model calls | 51.2 | 69 % | MEASURED |
| Check of an unchanged folder | 11.4 | 15 % | ESTIMATE |
| Check of a changed folder | 1.8 | 2 % | ESTIMATE |
| Client, tools and other pauses between calls | 3.6 | 5 % | ESTIMATE |
| Before the first call and after the last call of a run | 2.5 | 3 % | MEASURED |
| Outside the runs | 3.6 | 5 % | MEASURED |

The number of calls in the engine logs agrees with the request records in all 400 runs.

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
It compares the paths, types, modes, contents, link targets and modification times, also the times of folders.
When all are equal, the relay uses the stored grade again and marks it in the request record.

- The comparison comes before the harness restores the protected files of the task in the copy. So the times that the restore changes have no effect on it.
- When a part of the folder cannot be read for the comparison, the grader runs, and nothing is stored.
- The label for the messages sent so far is calculated again for each request.
- A grader error is not used again.
- A check that still runs has no grade. So two equal folders that arrive together start two graders. In all four new runs of the comparison, this occurred at the start.
- The grade of the final folder always comes from a new grader run, with no comparison.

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
| Median pause after a reply that only read files or had no tool call (25 pauses, the planned measure) | 0.98 s | 0.19 s |
| Median pause after a reply that only read files (20 of these pauses) | 1.02 s | 0.21 s |
| Grader runs, without the three controls before each run | 57 | 19 |
| Grader seconds | 166.2 | 71.8 |
| Time of the runs | 775.8 s | 693.6 s |
| Engine busy, share of the runs | 75 % | 85 % |
| Part of the block for this version | 839.7 s | 706.9 s |
| Engine busy, share of this part of the block | 69 % | 83 % |

The block took 1,781 seconds. The checks before the runs and the start of the engine took 233 seconds, and the stop 1.4 seconds. Both versions share this time, and no part has it.
The part of a version is the rest of the block. It has the runs of this version and the three control graders before each run.
The engine was busy for 66 % of the full block, with both versions together.

**The two versions did the same work.** Each pair had the same number of model calls. All requests were equal after the removal of
random identifiers and times. All verdicts of all checks were equal too.

**The gain in the pauses with a reused grade.** The total run time fell by 82.2 seconds (10.6 %). But the server also did other work, and two grader runs were very slow: 72 seconds without the change and 44 seconds with it.
In both places the folder had changed, so the change cannot affect them. The next table thus counts only the 32 pauses in which the harness used a grade again.
Its share is the time that these pauses saved, divided by the run time without the change. The other work of the server also changes these pauses, so the share is not exact.

| Task | Pauses with a reused grade | Without the change | With the change | Saved share of the run |
| --- | ---: | ---: | ---: | ---: |
| Short | 2 | 21.6 s | 3.3 s | 7.3 % |
| Medium | 5 | 7.5 s | 1.0 s | 5.8 % |
| Long, one message | 9 | 9.9 s | 1.8 s | 3.7 % |
| Long, more messages | 16 | 33.1 s | 3.9 s | 14.9 % |
| **All** | **32** | **72.0 s** | **10.0 s** | **8.0 %** |

This second table was made after the result was known. The rule did not name it.

**Why the gain is smaller than the estimate.** The pauses were shorter here than in the calibration. The method of the estimate is not too high on these tasks, because the change saved more than the estimate.
Both groups of replies show this:

| Pauses after these replies | Mean here, without the change | Mean in the calibration | Estimate here | Saved here |
| --- | ---: | ---: | ---: | ---: |
| Only read files, or no tool call (25 pauses) | 1.31 s | 4.74 s | 19.6 s | 27.7 s |
| Only read files (20 of these pauses) | 1.54 s | 4.29 s | 18.3 s | 26.2 s |

So a round with slower graders can save more than 8.0 %. This is a HYPOTHESIS until such a round runs with the change.

**The fourth pair ended early.** The last request was larger than the context of 32,768 tokens, and the engine refused it.
This happened with both commits, so the change did not cause it.

**After the comparison**, the harness changed in four points. It now makes the comparison before the restore of the protected files. It makes no comparison for the final folder.
It reads files in parts of 1 MiB. It counts a grader when it starts, after this restore. The four tasks have no protected files.
The measured version also compared the times of folders. No new measurement was made.

## The forecast for the proof run

**Each number in this section is an INFERENCE.** The forecast is for one round that has the card alone: the proof run with 960 runs and its regression group with 72 runs.

The hours come from a simulation. It draws the 1,032 run times from the 400 measured run times. It keeps the limit of 120 minutes, the night window and the 10 minutes of cleanup.
It cuts a run that reaches the end of its block. The time of a cut run is lost, and the run starts again in a later block.
The **reserve** is the time before the end of a block in which no run starts. The calibration had 20 minutes, and 16 of its 400 runs were longer.
The new rule needs a reserve that is longer than the longest run: 46 minutes. Each value is the mean of 60 simulations.

| Case | Card hours, reserve 20 | Hours each day | Days | Card hours, reserve 46 | Hours each day | Days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before this change | 191 | 21.2 | 9.0 | 189 | 20.3 | 9.3 |
| With the change | 176 | 21.2 | 8.3 | 175 | 20.3 | 8.6 |
| Also the next booking in the queue | 176 | 21.4 | 8.2 | 175 | 21.4 | 8.1 |
| Also a shorter last booking before the window | 176 | 22.5 | 7.8 | 175 | 22.1 | 7.9 |
| Also a window that ends at about 08:20 UTC | 176 | 23.0 | 7.6 | 175 | 22.7 | 7.7 |

With a reserve of 20 minutes, about 4 runs are cut and about 2 hours are lost. With 46 minutes, no run is cut, but there are more blocks.
So the longer reserve is slower while each new block costs a gap of 4.3 minutes. With a waiting next booking, the two reserves are almost equal.

With doubled token limits, each run takes two times as long in the simulation, and the two reserves are 40 and 92 minutes.

| Case, token limits doubled | Card hours, reserve 40 | Hours each day | Days | Card hours, reserve 92 | Hours each day | Days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before this change | 388 | 20.6 | 18.9 | 378 | 19.2 | 19.7 |
| With the change | 353 | 20.6 | 17.2 | 349 | 19.1 | 18.3 |
| Also the next booking in the queue | 353 | 21.5 | 16.5 | 349 | 21.0 | 16.6 |
| Also a shorter last booking before the window | 354 | 22.2 | 15.9 | 349 | 21.3 | 16.4 |
| Also a window that ends at about 08:20 UTC | 354 | 22.8 | 15.5 | 349 | 21.9 | 15.9 |

The proof run can save more than 8.0 % when its checks are as slow as those of the calibration. The estimate for the calibration is 11.4 of 70.5 hours of run time (16 %).
The fields of the run rows cannot show which value is correct. A reused grade adds no seconds, and the graders that ran include slow checks of changed folders.
A new comparison of pairs on tasks with slow checks can show it.

**The assumptions**

- The proof run has 960 runs: 160 tasks with 3 seeds in 2 arms. The regression group has 72 runs: 12 tasks with the same seeds and arms (Part 7, section 7.8).
- The runs take as long as those of the calibration, also those of the regression group. The runs of this group are shorter, so the simulation gives it too many hours.
- The calibration had only runs of the bare model. The time of the ATLAS arm is not measured, so each number can grow.
- The gap between two bookings is 4.3 minutes when the round is alone, and 0.2 minutes when the next booking waits.
- Two changes in the booking service are live since 2026-12-30. One session can queue its next booking ([gemba #361](https://github.com/inferstep/gemba/pull/361)).
  The window ends early when the nightly tests are complete ([gemba #360](https://github.com/inferstep/gemba/pull/360)). Their gains are not measured yet, so the rows with them are assumptions.
- When another experiment shares the card, the proof run gets about 8 to 10.5 hours each day. This has a larger effect than all the idle time.

**An earlier forecast** multiplied the hours from the median runs of each group by 1.199 and named this factor the overhead of the bookings.
Most of it is not overhead. The runs took 70.47 hours, and the medians of the groups give 62.00 hours. This is a factor of 1.137, because long runs are above the median.
All bookings of the calibration took 74.36 hours: 74.11 hours for the 43 blocks and 922 seconds for the smoke check. Divided by 70.47, this is a factor of 1.055. The product is 1.199.

## Limits

- The calibration is one round with the bare model. Other rounds can have a different share of repeated checks.
- The comparison has four tasks with one seed. It shows that the change works and gives a first size of the gain. It gives no error range.
- The server also did other work. Its load was from 1 to 19, with a median of 4. A data preparation ran during the first run.
- The load was above 10 during most of the fourth pair, and this can make its gain too large. Without this pair, the saved share is 5.7 %.
- The page does not know what the bookings without an engine log did. They are 8.1 of the 21.7 hours, most of them from 12-23 to 12-26.
- The page did not examine the two longer gaps.
