# Confirmation split: candidate pool

**Evaluation class:** [Class 2, internal confirmation study](README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

This report records the candidate pool of the confirmation split of the ATLAS 4.0 evaluation.
This revision covers all 7 parts: the branch, the limit rule, 55 short candidates, 60 medium candidates, 85 long candidates, the freeze of the pool and the calibration.
The calibration is complete with 400 runs, and it missed its target: the bare arm delivered 21 of the 320 runs of the main set, and the target needs 64 to 192.
So no selection is frozen. The section [Result of the calibration](#result-of-the-calibration) gives the counts.
The [second calibration](4.0/confirmation-split-second-calibration.md) has a new pool: new medium tasks and new long tasks with one message replace the old ones. It met the target, and its selection is frozen. This report describes the first pool.
25 of the long candidates are session scripts.
The report gives counts only. It names no task and shows no task text and no check output.
The [task specification](../project/task-specification-4.0.md) defines the task form, the size groups and the controls.

## Private source

| Item | Value |
| --- | --- |
| Repository | `inferstep/atlas-heldout` (private) |
| Branch | `confirmation-split` |
| Tag | `confirmation-candidates-v1` |
| Commit | `6acc056603526a703cfa5bf27f377375c0427d60` |
| SHA-256 of `suite.json` | `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |
| Harness commit for the controls | `87ba898810fb820db9406342acb862dd2aada6e8` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

The branch has no common commit with the branches `main` and `dev-split` of that repository.
The grading image is the image of the [development split](phase0-development-split.md).
The files of `scripts/eval` are the same at the harness commit of part 1, `780fbc8a04c8a8a896467424a3fe824622f330b8`.
They are also the same at the commit of `dev` that part 5 used, `87ba898810fb820db9406342acb862dd2aada6e8`.
The commit in the table changes only `AUTHORING.md` after the commit of part 5, `666350dad9b45d3a64691408faa552aa6c7def65`.
Part 6 ran the controls again on the commit in the table. The control results of this report come from those runs, except the blind control.
The hang results come from two runs: a first run of all 55 checks and a second run of 5 checks. The [Freeze](#freeze) section gives the details.

## Freeze

Part 6 checked the pool again and froze it before any calibration run.

| Item | Value |
| --- | --- |
| Freeze time (UTC) | 2026-12-11 16:36:11 |
| Tag | `confirmation-candidates-v1` (annotated) |
| Commit of the tag | `6acc056603526a703cfa5bf27f377375c0427d60` |
| SHA-256 of `suite.json` | `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |
| Harness commit | `87ba898810fb820db9406342acb862dd2aada6e8` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Tokenizer | `gemma-4-12b-it-Q4_K_M.gguf` on a CPU, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |

The freeze time is the time of the annotated tag. No calibration run started before it.
The message of the tag gives 16:36:03, the time when the message was written. That is 8 seconds before the tag.
The tag marks the existing head of the branch. No file of the branch changed in part 6.
A fresh fetch of the tag gave the same commit and the same SHA-256 of `suite.json`.

Part 6 ran these checks on a clean export of the commit, before the tag:

- `suite.json` has 200 different entries. Each entry has a task folder with the same files and the same SHA-256 values. Together they have 9,342 files.
- A second check tool, written in this part, read the form, the size groups, the limits and the session scripts. It used sections 1, 4 and 5 of the task specification and found no problem.
- By the commit history, the branch has no common commit with the branches `main` and `dev-split`.
- `driver.py check` at the harness commit passed. 200 reference answers passed, and 200 wrong answers and 200 untouched starting folders failed. No check timed out, and no grader error occurred.
- The audit tool ran on all 200 candidates and wrote no token count. It passed for 200 of 200. The fresh token count of each candidate is the same as the count in its task form.
- In that run, each control of the [Controls](#controls) table gave the required result again. The run had 96 controls with a decimal point, 71 stage controls and 25 carried-fact controls. Each of the other 104 candidates records a reason for no control with a decimal point.
- The audit with the option `--hang` ran on its recorded scope: the 30 checks of part 4 and the 25 checks of part 5. The first run passed for 50 of 55.
- The five other hang copies failed as required, but they took more than the time limit of the check minus 10 seconds. Two Go checks with 600 seconds took 649 and 611 seconds. Three Python checks with 120 seconds took 111 to 130 seconds.
- No load record exists for the time of the first run. Two readings just after it gave a 1-minute load average of 5.6 and 11.3 on 8 processors.
- A second run of the five passed for 5 of 5. No file changed between the two runs. Its load record gives a 1-minute load average from 2.5 to 9.8 until 15:47 UTC, and from 1.1 to 2.6 after that time. The first 600-second Go copy of that run passed in the busy part.
- The cause of the extra time in the first run is not known. A higher load is a hypothesis, and the records do not show it. A later measure, in [Time outside the check](#time-outside-the-check), shows that a write load to the disk is sufficient for such extra time.
- The review of part 6 timed the five copies again, at a 1-minute load average from 1.1 to 3.4. The Go copies took 574 seconds, and the Python copies took 91 to 94 seconds. So the margin under the rule is 16 to 19 seconds.
- The blind control did not run again. Its results come from parts 1 to 5.

A session of part 6 read the requests of all 200 candidates on the private side.
It judged 11 pairs or groups of candidates with a shared field of work. These include the pair of part 3, the pairs of part 4 and the pair of part 5.
In each pair, the requests ask for different work. So no pair is a duplicate, and no candidate changed.
A private record gives the reason for each pair.

The limits in [Candidates and limits](#candidates-and-limits) did not change.
Those limits are the limits of the task files. The calibration uses other limits: see [Fixed settings](#fixed-settings).
Part 7 runs the calibration on the commit of the tag.

## Registration of the calibration

Registered on 2026-12-21, before the first calibration run. Part 7, section 7.4 of the 4.0 plan asks for this calibration.
No model of the evaluation ran a candidate before this registration. No rule and no limit of this section changes after the first run.
Gate G2 passed before it: its issue, [#1177](https://github.com/inferstep/ATLAS/issues/1177), closed on 2026-12-21 at 22:16:09 UTC.

### Fixed settings

| Input | Fixed setting |
| --- | --- |
| Suite | Private tag `confirmation-candidates-v1`, commit `6acc056603526a703cfa5bf27f377375c0427d60`, SHA-256 of `suite.json` `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |
| Arm | The bare arm only (`--arm A` of `scripts/eval/phase0.py`): the client sends its requests to the engine, with no ATLAS part. No arm B and no arm C runs on a candidate. |
| Seeds | `1` and `2` for each of the 200 candidates: 400 runs. The proof run uses other seeds. |
| Budget | `--generated-token-budget`. Only the generated tokens count for the token limit. |
| Limits of a run | Short: 36 calls and 13,000 tokens. Medium: 64 calls and 16,000 tokens. Long, also a session script: 120 calls and 25,000 tokens. These limits replace the limits of the task files. |
| Context and output | `--context-tokens 32768`, `--output-tokens 4096` |
| Harness | ATLAS commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf` of `dev`, with no local change |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf` (`unsloth/gemma-4-12b-it-GGUF` at `fc034cfff751157913579611efad8462ac1be606`), 7,121,861,440 bytes, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, alias `default`, steering off |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` (stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`) |
| Engine settings | One RTX 5060 Ti with 16 GB, stock attention, 16-bit key and value caches, batch and microbatch 1,024, two slots of 32,768 tokens, eight context checkpoints per slot, slot saving on, host prompt cache off (`LLAMA_ARG_CACHE_RAM=0`) |
| Client image | `phase0-client:2.2.7-ripgrep`, `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grading image | `phase0-grader:gf551-pinned`, `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Booking script | Private, SHA-256 `d1d669686ceca4e27d89f40557f7bd59c791551e4bf31e29b80fcefffd95aaec` |
| Selection script | Private, SHA-256 `f1efcae7a2ca43c00465f26cdc58c12e481f3e2310e1ba4a1f217e31e1e2f61c` |

All runs use the card of the development server, because the sealed tasks stay there. No rented machine takes part.
The order of the runs is seed 1 for all candidates in the order of `suite.json`, then seed 2 in the same order.
Each booking has at most 120 minutes. No run starts in the last 20 minutes of a booking.
Before the calibration, a smoke check runs 3 tasks of the development split (tag `phase0-development-split-v4`) with seed 99: one short task, one medium task and one session script.
The harness grades these 3 runs too. They have their own folder, and no count of this calibration includes them.
The calibration stops at 45 GPU hours. The report then gives the state.

### Result of a run

1. **Delivered.** A run is delivered when the harness gives it the grade `pass`: the check passes, the run is inside its limits, and the client got each message.
2. **Unverified run.** A run is unverified when the harness could not measure it, or when its last check gives no verdict. It counts as not delivered, and its task stays a candidate.
3. **Repeat of a run.** A run is repeated only for a fault outside the client and the model: a stopped booking, a stopped engine, a Docker fault or a broken grader.
   A client that ends with an error while the engine works is a result, and it gives no repeat.
   Each run has at most one repeat, with the same seed. Each repeat has a written reason, and the first row stays in the private records.
4. **Second grade.** The rule of [Decision for part 7](#decision-for-part-7) needs a check without a write load to the disk. A `vmstat -t 10` record runs during each booking.
   A run gets a second grade when a line of the record during the run has more than 76,403 KiB/s of blocks written, or when the record has a gap.
   A run whose last check gives no verdict also gets a second grade.
   The second grade tests the stored final work folder with the same grading image, and it has its own `vmstat` record.
   A second grade is valid when each line of its record is at or below 76,403 KiB/s. If not, the grade runs again.
   A valid second grade replaces the last check of the harness, whether the first check passed or failed. The model does not run, so a second grade is not a repeat of a run.

### Selection

The selection script applies these rules to the 400 rows. The groups are short, medium, long with one message, and session script.

1. **Regression group.** In each group, take the tasks that both seeds delivered.
   Rank them by the largest share of a limit that a run used, lowest first. That is the largest of four values: the calls and the generated tokens of each of the two runs, each divided by its limit.
   Break a tie by the order of `suite.json`. Move tasks to the regression group in this order until the spare places of the group are full.
2. **Main set.** From the other tasks of each group, take the first tasks in the order of `suite.json` until the places are full.
3. A task that is left after these two steps is in no group.

| Group | Candidates | Spare places | Places in the main set |
| --- | ---: | ---: | ---: |
| Short | 55 | 15 | 40 |
| Medium | 60 | 10 | 50 |
| Long, one message | 60 | 10 | 50 |
| Session script | 25 | 5 | 20 |
| **All** | **200** | **40** | **160** |

### Target

- The target is met when the main set has 160 tasks, the regression group is not empty, and the bare arm delivers 20 % to 60 % of the 320 runs of the main set. That is 64 to 192 delivered runs.
- **Target met.** A new annotated private tag freezes the two lists. The tag `confirmation-candidates-v1` does not move.
- **Target missed.** No selection is frozen, and [#1103](https://github.com/inferstep/ATLAS/issues/1103) stays open. The report gives the counts. A new work item then changes tasks by their difficulty properties, not by single results.
- The known risk: the development split suggests that the bare arm delivers about 65 % of the runs before the easy tasks move out. That is above the upper limit of the target.
- Added on 2026-12-31: the [second calibration](4.0/confirmation-split-second-calibration.md) uses this target without a change.

During the round, the session counts only the rows. It reads no grade, no task name and no output of a check.

## Decision on the time stop during the round

Decided on 2026-12-22, with 21 of 400 rows and 5.75 GPU hours.

The registered stop is 45 GPU hours. It came from an estimate of 22 to 30 GPU hours for the round. The first rows show that this estimate was too low.
A long run takes about 15 minutes, and 19 of the first 21 runs used their full token limit. The new estimate is 55 to 65 GPU hours or more.
Part 7, section 7.8 of the 4.0 plan gives 65 to 80 GPU hours for this calibration.

- **Options:** raise only the time stop by an amendment, or keep the stop and continue the same rows in a new work item.
- **Choice:** the stop stays at 45 GPU hours. At the stop, this report gives the state, and a new work item continues the same rows by the same rules, with its own time limit.
- **Reason:** the registration has the time stop among its fixed settings, and it says that no rule and no limit changes after the first run.
  An amendment would also not be fully blind. No grade was read, but the time estimate used the number of runs that reached the token limit, and this number can hint at the results.
- **Cost:** one more work item. No row is lost, and no run is made again.

## Calibration at the time stop

This section gives the state on 2026-12-27, before the last 185 runs. [Result of the calibration](#result-of-the-calibration) gives the complete round.

The calibration stopped on 2026-12-27 at 10:49:45 UTC, at its registered time limit. It had 215 of 400 runs.
The bookings used 43.44 GPU hours: 43.19 hours for the 25 bookings of the candidates and 0.26 hours for the smoke check. The time limit counts both.
One more booking of 120 minutes could pass 45 GPU hours, so no booking started after that.
No selection was made at the stop.

Before the first run, `driver.py check` passed on the suite. It ran from 2026-12-21 23:12:05 to 23:56:25 UTC.
200 reference answers passed, and 200 wrong answers and 200 untouched starting folders failed.
The smoke check with 3 tasks of the development split also passed.
The first calibration run started on 2026-12-22 at 00:03:01 UTC. That is after the end of Gate G2 and after the commit of the registration.
The server calculated the SHA-256 of the model file in each booking, and it was the registered value.
The 215 rows have one arm (A), one harness commit, one client image, one grading image, one suite hash and one budget (`generated_tokens`).
Each row has the registered limits of its size group.

### Runs at the stop

| Group | Seed | Runs | Planned runs | Unverified runs | Repeats | Median time, minutes | Median generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | 1 | 55 | 55 | 0 | 0 | 5.43 | 13,000 |
| Medium | 1 | 60 | 60 | 1 | 1 | 8.63 | 16,000 |
| Long, one message | 1 | 60 | 60 | 5 | 2 | 12.72 | 25,000 |
| Session script | 1 | 25 | 25 | 1 | 0 | 14.29 | 25,000 |
| Long, one message | 2 | 15 | 60 | 3 | 0 | 12.20 | 25,000 |
| Other groups | 2 | 0 | 140 | 0 | 0 | | |
| **All** | | **215** | **400** | **10** | **3** | | |

**Delivered runs.** At the stop, this report gave no number of delivered runs, except the one that follows from the messages of the session scripts. No session read a grade before the last run.
An early number could change a decision about the tasks or the rules. [Result of the calibration](#result-of-the-calibration) gives the numbers.

**Messages of the session scripts.** The harness sends each later message until a limit or a failure stops the run.
Of the 25 runs, 22 sent one message and 3 sent two messages. The harness sent 28 of the 96 messages, and no run sent all of its messages.
A delivered run needs each message, so none of these 25 runs is delivered. A quick pass needs both seeds, so no session script can go to the regression group.
The rules and the limits do not change for this.

**Unverified runs.** In 10 runs, the client ended with exit code 1 while the engine continued to work. By rule 3, each of them is a result and has no repeat.
In one of the 10 runs, a request was larger than the context of the engine, and the engine refused it. In the other 9 runs, the engine reported no error.

**Repeats.** Three different runs have one repeat each, with the same seed. In each case the booking stopped while the run was active, and the harness wrote no row.
Two bookings reached their maximum time. In booking 14, the server had no free memory, and its kernel stopped a command of the booking. The cause of the low memory is not known.
The private records keep the files of each cut run and the reason of each repeat.

**Second grades.** 29 runs needed a second grade, because the disk had a write load during the run or the `vmstat` record did not cover the whole run. 2 are short, 7 are medium, 16 are long with one message and 4 are session scripts.
All 29 second grades are valid. Each one gave a verdict, and the largest write value in their records is 8,504 KiB/s. The limit is 76,403 KiB/s.
The selection script made only 27 of them. It skips each run that the harness could not measure, but the registered rule has no such exception.
A review found the 2 other runs. Their last disk sample ends 2.2 and 4.1 seconds before the end of the run. A separate private script gave these 2 runs their second grade with the same grading image.
Both runs stay unverified, because the harness could not measure them. The model did not run again, and the 215 rows did not change.
The records of the first 27 second grades keep only the largest write value. The records of the 2 later ones also keep each disk sample.

**Time.** Some runs were slow while other work used the server. The time of a run has no effect on its limits, because the limits count only calls and tokens.
Some bookings also waited for the work of other items. The order of the runs did not change.

### Bookings

The hours are the elapsed time of each booking script, from its start to the end of its cleanup. Each booking asked for at most 120 minutes.
Bookings 6 and 8 reached that time, and their cleanup made them longer: 7,205 and 7,264 seconds.
In booking 20, one run started 6,013 seconds after the start of the booking. That is 13 seconds inside the last 20 minutes, where no run is allowed to start.
The booking script looks at the time before it calls the harness. The harness then checks the controls of the task, and only after that it records the start of the run.
This run ended inside its booking, so its row stays valid. The registered rule does not change.

| Booking | GPU hours | New rows | Note |
| --- | ---: | ---: | --- |
| Smoke check | 0.26 | 3, in their own folder | |
| 1 | 1.84 | 7 | |
| 2 | 1.85 | 7 | |
| 3 | 1.79 | 7 | |
| 4 | 1.84 | 9 | |
| 5 | 1.87 | 9 | |
| 6 | 2.00 | 4 | Reached its maximum time; one run cut |
| 7 | 1.87 | 3 | |
| 8 | 2.02 | 2 | Reached its maximum time; one run cut |
| 9 | 1.70 | 8 | |
| 10 | 1.72 | 8 | |
| 11 | 1.68 | 7 | |
| 12 | 1.76 | 6 | |
| 13 | 1.68 | 8 | |
| 14 | 0.03 | 0 | Stopped by the lack of free memory; one run cut |
| 15 | 1.71 | 9 | |
| 16 | 1.68 | 9 | |
| 17 | 1.93 | 10 | |
| 18 | 1.75 | 10 | |
| 19 | 1.74 | 9 | |
| 20 | 1.95 | 11 | |
| 21 | 1.71 | 18 | |
| 22 | 1.74 | 16 | |
| 23 | 1.74 | 17 | |
| 24 | 1.78 | 13 | |
| 25 | 1.79 | 8 | |
| **All 25 bookings of the candidates** | **43.19** | **215** | |
| **All, with the smoke check** | **43.44** | | |

### Private records

The records stay on the development server. Their manifest lists the SHA-256 of each file.

| Record | SHA-256 |
| --- | --- |
| Manifest of the records at the stop (7,561 files) | `49530d9d8cbe1f2847cbaa7bc5b27f862e9074b605956ec88a988ee347daf4cd` |
| The 215 rows | `a0bbc4f0553b45c31caf6828e312a3217d86b5205c63d45bf04a34a584a2b5b7` |
| Reasons of the repeats | `aad2d30e0a396298e232ba05e06e1231f9075ad1b20d4c01d1345e16e37f71ea` |
| First 27 second grades | `35bc4967062e823db089c32806452fd4d12d9dad713a64dccde4e9091d0c94ce` |

The records of the 2 later second grades are in their own folder. The manifest does not list them, because it is older than they are.

| Record | SHA-256 |
| --- | --- |
| The 2 later second grades | `61c25101977ee9239533cda4abe251d570076691f0311c9bce848cb3c8b9d6a7` |
| Their script | `949bf546db540ae13164dac170d91a3d4f849f8a03f801cacf23aa26480dc743` |
| Disk samples of the first one | `53239c747cc505307c4a3b0c5da9be1306186d5d7c1b78d4c11fa25a8e3f0b77` |
| Disk samples of the second one | `d31c19cf2d7da2a872506bd1c2551c749058b3106263a0a6b8000acb5b0f44a6` |

After the stop, one command that looked for leftover files printed the folder names of some runs. It printed no grade and no check output.

## Amendment of the registration for the last 185 runs

Registered on 2026-12-27, before the first of the last 185 runs. All of them have seed 2.
This amendment changes the time limit and the selection script. No other rule, limit, seed, image or model file of the [registration](#registration-of-the-calibration) changes.
The booking script, the harness commit and the order of the runs also stay the same.

**Time limit.** The new limit is 48 GPU hours. It starts after the 43.44 GPU hours that the bookings used before the stop.
No booking of 120 minutes starts when it could pass this limit. If the limit stops the round before row 400, no selection is made, and the report gives the state.

**Selection script.** The new SHA-256 of the private script is `e198cf697e42b946051d96e41e034278562c26051121ba773f096d6f2a4d33ca`. It differs from the registered script in these points:

1. It removes the medium candidate of [Candidate left out of the selection](#candidate-left-out-of-the-selection) after the check of the 400 rows and before the ranking.
2. The medium group has 59 candidates, 9 spare places and 50 places in the main set. All groups together have 199 candidates, 39 spare places and 160 places in the main set.
3. It gives the runs, the delivered runs, the unverified runs and the repeats for each group and seed. These counts have all 400 runs, also the 2 runs of the candidate that is left out.
4. It looks for a missing second grade in all rows, also in the rows of unverified runs, and it reads the 2 later second grades. The registered rule has no exception for these rows, so this corrects the script and not the rule.

The test command of the script covers points 1 to 3 and the check of all rows in point 4. It passed on the server.
A count on the 215 rows found 29 runs that need a second grade. All 29 have a valid one.

**A repeat that is cut too.** A run has at most one repeat. When the repeat is also cut by a fault outside the client and the model, the run is unverified.
Its row then has the status `infra_error` and the settings of the seed 1 row of the same task. The private records give the written reason.

**Start of a run in a booking.** The booking script looks at the time before the harness checks the controls of the task.
So the recorded start of a run can be some seconds inside the last 20 minutes of a booking, as in booking 20. Such a run is valid when it ends inside its booking.

**What was known before this amendment.** No session read a grade. One result was known: none of the 25 session scripts is delivered with seed 1, because no run got all of its messages.
No rule changes because of this result.

## Result of the calibration

The calibration is complete, and it missed its target. The main set of the selection rules has 160 tasks, and its regression group has 12 tasks.
But the bare arm delivered only 21 of the 320 runs of the main set. That is 6.6 %, and the target is 20 % to 60 %, or 64 to 192 runs.
By the [registered rule](#target), no selection is frozen, the private repository has no new tag, and [#1103](https://github.com/inferstep/ATLAS/issues/1103) stays open.
The tag `confirmation-candidates-v1` did not move.

The last 185 runs started on 2026-12-27 at 12:46:26 UTC, after the commit of the [amendment](#amendment-of-the-registration-for-the-last-185-runs). The last booking ended on 2026-12-30 at 09:38:57 UTC.
The round has 400 rows, one for each pair of candidate and seed, in the registered order. The first 215 rows did not change.
All rows have the same arm, harness commit, images, suite hash and budget, and each row has the registered limits of its group.
The selection ran on 2026-12-30 at 09:49:23 UTC with the script of the amendment. No session read a grade before that time.
A second run of the selection gave the same bytes for the two lists and the counts.

### Runs of the complete round

These counts have all 400 runs, also the 2 runs of the [candidate left out of the selection](#candidate-left-out-of-the-selection).

| Group | Seed | Runs | Delivered | Unverified runs | Repeats | Median time, minutes | Median generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | 1 | 55 | 24 | 0 | 0 | 5.43 | 13,000 |
| Short | 2 | 55 | 20 | 0 | 0 | 5.26 | 13,000 |
| Medium | 1 | 60 | 1 | 1 | 1 | 8.63 | 16,000 |
| Medium | 2 | 60 | 0 | 2 | 0 | 7.43 | 16,000 |
| Long, one message | 1 | 60 | 0 | 5 | 2 | 12.72 | 25,000 |
| Long, one message | 2 | 60 | 0 | 6 | 1 | 12.28 | 25,000 |
| Session script | 1 | 25 | 0 | 1 | 0 | 14.29 | 25,000 |
| Session script | 2 | 25 | 0 | 0 | 0 | 12.44 | 25,000 |
| **All** | | **400** | **45** | **15** | **4** | | |

The next table applies the selection rules to the 199 other candidates. These lists are not frozen, and no later work may use them as the main set.

| Group | Candidates | Delivered with both seeds | Regression group | Main set | Delivered runs of the main set |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 55 | 12 | 12 | 40 | 20 of 80 |
| Medium | 59 | 0 | 0 | 50 | 1 of 100 |
| Long, one message | 60 | 0 | 0 | 50 | 0 of 100 |
| Session script | 25 | 0 | 0 | 20 | 0 of 40 |
| **All** | **199** | **12** | **12** | **160** | **21 of 320** |

**Unverified runs.** In all 15 runs, the client ended with exit code 1 while the engine continued to work. By rule 3, each of them is a result and has no repeat.
In 2 of the 15 runs, a request was larger than the context of the engine, and the engine refused it.
If all 15 runs were delivered, the main set would still have at most 36 delivered runs. So these runs did not cause the missed target.

**Repeats.** Four different runs have one repeat each, with the same seed. The fourth one is new: booking 29 reached its maximum time and cut a run. Its repeat was complete.

**Second grades.** 45 runs needed a second grade, 29 before the stop and 16 after it. 6 are short, 11 are medium, 20 are long with one message and 8 are session scripts.
All 45 are valid. The largest write value in their records is 26,708 KiB/s, and the limit is 76,403 KiB/s. No second grade changed the result of a run.

**Effect of the changed second-grade check.** Point 4 of the [amendment](#amendment-of-the-registration-for-the-last-185-runs) changes more than the removal of the left-out candidate and the new counts, so its effect was measured.
Both versions of the check ran on the same 400 rows, with the same removal and the same places for each group.
The earlier version finds 43 runs that need a second grade. The amended version finds all 45 that the registered rule requires. The 2 other runs are unverified with both versions.
All 400 results and both lists are the same. So the change completes the records and has no effect on the result.

**Session scripts.** Of the 50 runs, 46 sent one message and 4 sent two messages. No run sent all of its messages.

### What the counts show

These counts come from a look at the rows after the selection. No rule asked for them, and they decide nothing.

- 357 of the 400 runs stopped at their limit of generated tokens. 2 runs stopped at the call limit.
- The limits come from runs on the [development split](4.0/generated-token-budget.md). There, 4 of 165 runs generated as many tokens as these limits or more, but the old limits stopped 47 of the runs earlier.
- The 3 development tasks of the smoke check ran with the settings of this calibration. None of them stopped at a limit, and 2 of them passed.
- In the short runs, 56 % of the generated tokens are in replies that an output limit cut. The share is 22 % for medium runs, 17 % for long runs with one message and 14 % for session scripts. The last reply of a run can be cut because the run has few tokens left, so a part of this share follows from the limit of the run.
- The number of obligations alone does not explain the result: medium candidates with one obligation delivered 1 of 58 runs.

**Observed:** the candidates use much more of the token limit than the development tasks did, and nearly all medium and long runs end there.
**Not established:** the cause. The amount of text to read, the size of the change, the replies that are cut and the limits themselves can each have a part. No controlled comparison separates them.
The risk named in the registration was the opposite one, a delivery above the target. The estimate from the development split was wrong for this pool.

### Bookings of the last 185 runs

These bookings used 30.92 of the 48 GPU hours. With the 43.44 GPU hours before the stop, the calibration used 74.36 GPU hours.
In booking 28, one run started 7 seconds inside the last 20 minutes, for the reason that the amendment gives. It ended inside its booking, so its row is valid.

| Booking | GPU hours | New rows | Note |
| --- | ---: | ---: | --- |
| 26 | 1.72 | 7 | |
| 27 | 1.88 | 10 | |
| 28 | 1.95 | 9 | |
| 29 | 2.00 | 6 | Reached its maximum time; one run cut |
| 30 | 1.74 | 7 | |
| 31 | 1.72 | 9 | |
| 32 | 1.73 | 7 | |
| 33 | 1.96 | 6 | |
| 34 | 1.76 | 8 | |
| 35 | 1.69 | 10 | |
| 36 | 1.77 | 11 | |
| 37 | 1.76 | 13 | |
| 38 | 1.72 | 13 | |
| 39 | 1.67 | 11 | |
| 40 | 1.69 | 18 | |
| 41 | 1.76 | 17 | |
| 42 | 1.77 | 17 | |
| 43 | 0.64 | 6 | |
| **All** | **30.92** | **185** | |

### Private records of the complete round

The new manifest replaces the manifest at the stop. The two lists are in the private records only, and they are not frozen.

| Record | SHA-256 |
| --- | --- |
| Manifest of the records after the selection (13,332 files) | `67fcb9008b48c2e895f387cf37a811a88d05d1d6b79021c7aedf8c4a73a9a748` |
| The 400 rows | `1cbcf16a58c7ee0141f121ab03d856bf0e92ab95b6211b5b48af49e58c478203` |
| Reasons of the repeats | `9f0cb3169a196e42e1e44aa499e07cca1448c1d3a1caf1c86b6b1fd693edd599` |
| Second grades of the selection script (43) | `15edc82c1eb55cc83fd31380fdbd3bcf7de1adf37925c3b4330cdff2e507ddce` |
| Counts of the selection | `ff775035c184491c107bfc72225794b21a8f00503e25fdae77edc0d19b6ba025` |
| Main set, not frozen | `5126008044e1fe658aab31acb9f6a1e28273b7eccc80a8e8d526f948c853994e` |
| Regression group, not frozen | `1669f6935cbb1f7e6046ddcc88ab231e7b5cff32c615a5af1f09cef96a8cf973` |

### Next step

- A new work item changes tasks by their difficulty properties, not by single results. It needs a new tag and a new registration, because the pool or its rows change.
- The proof run uses other seeds than 1 and 2.
- The [limit test](4.0/confirmation-split-token-use.md) gives the reason to change the tasks and not the limits: no run of 16 is delivered with 3 times the limits.
- The [task property trial](4.0/confirmation-split-task-properties.md) gives the decision for the medium and long tasks: new tasks replace them, because no run of 32 is delivered with a changed copy of the old ones.

## Candidates and limits

This section describes the first pool, with the tag `confirmation-candidates-v1`. [The second calibration](4.0/confirmation-split-second-calibration.md#pool) describes the pool that replaces it.

| Size group | Candidates now | Planned candidates | Model calls per run | Total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 55 | 55 | 9 | 75,000 |
| Medium | 60 | 60 | 16 | 155,000 |
| Long | 85 | 85 | 30 | 340,000 |

Of the 85 long candidates, 25 are session scripts.
The 60 long candidates of parts 3 and 4 each have one message, so none of them is a session script.
A session script is a long task with more than one message in one client session.
Each of the 25 session scripts of part 5 has three to five messages.
The limit rule gives each size group the limits of the development split. The session scripts have the limits of the long group.
The table gives the limits in the task files. The calibration does not use them.
Its limits in [Fixed settings](#fixed-settings) replace them, and they count only the generated tokens.

Each short candidate has one obligation and one message.
Each medium candidate has one message and one to four obligations.
Each long candidate of parts 3 and 4 has one message and three to five obligations.
Each message of a session script has one to three obligations.

| Runtime | Short | Medium | Long | All |
| --- | ---: | ---: | ---: | ---: |
| Python | 25 | 20 | 29 | 74 |
| Go | 15 | 20 | 28 | 63 |
| Node | 15 | 20 | 28 | 63 |

Of the long candidates, the session scripts are 9 Python, 8 Go and 8 Node candidates.

| Obligations of a medium candidate | Candidates |
| --- | ---: |
| 1 | 29 |
| 2 | 8 |
| 3 | 20 |
| 4 | 3 |

Of the 31 medium candidates with more than one obligation, 10 are Python, 12 are Go and 9 are Node.

| Obligations of a long candidate with one message | Part 3 | Part 4 | Parts 3 and 4 |
| --- | ---: | ---: | ---: |
| 3 | 3 | 0 | 3 |
| 4 | 24 | 18 | 42 |
| 5 | 3 | 12 | 15 |

Of the 3 long candidates with three obligations, 2 are Python and 1 is Go. Of the 15 long candidates with five obligations, 4 are Python, 4 are Go and 7 are Node.

## Session scripts

This section gives the counts of the 25 session scripts of part 5 only.
Message 1 is the request in `prompt.md`. Messages 2 to n are the files of the folder `messages/` of the task.

| Runtime | 3 messages | 4 messages | 5 messages | All |
| --- | ---: | ---: | ---: | ---: |
| Python | 4 | 3 | 2 | 9 |
| Go | 3 | 3 | 2 | 8 |
| Node | 3 | 3 | 2 | 8 |
| All | 10 | 9 | 6 | 25 |

The 25 session scripts have 96 messages in total.

### Unrelated messages

The key `unrelated_messages` of each session script lists one or two message numbers from 2 to n.

| Messages of the task | Position of the unrelated message | Session scripts |
| ---: | --- | ---: |
| 3 | 2 | 10 |
| 4 | 2 | 2 |
| 4 | 3 | 5 |
| 4 | 2 and 3 | 2 |
| 5 | 3 | 3 |
| 5 | 4 | 1 |
| 5 | 2 and 4 | 2 |

21 session scripts have one unrelated message, and 4 have two.
Of the 29 unrelated messages, 16 are message 2, 10 are message 3 and 3 are message 4.

### Obligations of each message

| Message | Session scripts with this message | Obligations | Messages with 1 obligation | Messages with 2 | Messages with 3 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 25 | 66 | 0 | 9 | 16 |
| 2 | 25 | 46 | 6 | 17 | 2 |
| 3 | 25 | 47 | 5 | 18 | 2 |
| 4 | 15 | 27 | 4 | 10 | 1 |
| 5 | 6 | 10 | 2 | 4 | 0 |
| All | 25 | 196 | 17 | 58 | 21 |

An unrelated message has obligations too, because it asks for a change of its own.

| Obligations of a session script | Session scripts |
| ---: | ---: |
| 5 | 1 |
| 6 | 5 |
| 7 | 5 |
| 8 | 5 |
| 9 | 5 |
| 10 | 3 |
| 11 | 1 |

### Carried fact

In each session script, one message gives a fact and a later message needs it.
The later message does not state the fact again.
At least one unrelated message is between the two messages.
A private file of each session script records the fact, the two message numbers and the obligation that needs the fact.
That file is in the folder `extra-controls` of the private branch. It is not a key of the task form.

| Message that gives the fact | Message that needs the fact | Session scripts |
| ---: | ---: | ---: |
| 1 | 3 | 12 |
| 1 | 4 | 5 |
| 1 | 5 | 1 |
| 2 | 4 | 5 |
| 3 | 5 | 2 |

The obligation of the carried fact is never the obligation of the early fact.
The obligation of the early fact belongs to message 1 in 17 session scripts, to message 2 in 1, to message 3 in 2, to message 4 in 3 and to message 5 in 2.
No early-fact obligation belongs to an unrelated message.

## Text to read

| Item | Value |
| --- | --- |
| Tokenizer name | `gemma-4-12b-it-Q4_K_M.gguf` |
| SHA-256 of the tokenizer file | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |

| Item | Short | Medium | Long, parts 3 and 4 | Session scripts, part 5 |
| --- | ---: | ---: | ---: | ---: |
| Smallest count | 418 | 9,610 | 34,402 | 34,485 |
| Median count | 1,617 | 13,412 | 38,367 | 44,499 |
| Largest count | 4,800 | 26,319 | 54,175 | 59,528 |
| Border of the size group | below 8,192 | 8,192 to 32,768 | above 32,768 | above 32,768 |
| Range that this branch allows | below 8,192 | 8,500 to 32,000 | 34,000 to 65,000 | 34,000 to 65,000 |

The tokenizer is the tokenizer of the engine's model file. The engine counted the tokens on a CPU, with no start token.
The count of a task is the sum of its starting files that the task form lists as files to read. Each file counts one time.
The count of a session script does not include the text of its messages.
All starting files of each short task together are also below 8,192 tokens.
All starting files of each medium task together are at most 32,768 tokens.
Each starting file of each long task has at most 4,096 tokens. The largest starting file of the long group has 4,048 tokens.
In each session script, the largest starting file has from 2,009 to 4,013 tokens.
Each long task of parts 3 and 4 lists from 28 to 68 files to read. Each session script lists from 34 to 73 files to read.
A new count of all 200 candidates gave the same count as the task form of each candidate.

| Count of the text to read | Short candidates |
| --- | ---: |
| Below 1,500 | 19 |
| 1,500 to 3,999 | 24 |
| 4,000 and above | 12 |

| Count of the text to read | Medium candidates |
| --- | ---: |
| 8,500 to 11,999 | 23 |
| 12,000 to 15,999 | 20 |
| 16,000 to 19,999 | 12 |
| 20,000 and above | 5 |

| Count of the text to read | Long, part 3 | Long, part 4 | Session scripts, part 5 | All long candidates |
| --- | ---: | ---: | ---: | ---: |
| 34,000 to 35,999 | 4 | 5 | 4 | 13 |
| 36,000 to 37,999 | 12 | 2 | 7 | 21 |
| 38,000 to 39,999 | 12 | 7 | 1 | 20 |
| 40,000 to 41,999 | 2 | 1 | 0 | 3 |
| 42,000 to 49,999 | 0 | 9 | 10 | 19 |
| 50,000 to 65,000 | 0 | 6 | 3 | 9 |

Of the 30 long candidates of part 4, 15 have from 42,000 to 65,000 tokens. 6 of these have 50,000 tokens or more.
The counts of part 4 go from 34,977 to 54,175 tokens, with a median of 41,345.
Of the 25 session scripts, 12 have from 34,000 to 39,999 tokens and 13 have from 42,000 to 65,000 tokens.
3 of these 13 have from 55,000 to 65,000 tokens.

## Early facts

Each long candidate has an early fact in a starting file, and one obligation needs that fact.
The author of this report sorted the 30 early facts of part 4 into kinds:

| Kind of early fact | Candidates of part 4 |
| --- | ---: |
| The meaning of a field, a code or a name | 5 |
| A rate or a factor | 3 |
| The unit or the scale of a value | 3 |
| A threshold | 3 |
| A default for an empty value | 3 |
| A rule for rounding or cutting a number | 3 |
| The priority of sources or of rules | 3 |
| An exclusion from a count or a limit | 3 |
| An order or a rule for equal values | 2 |
| A rule that selects or matches records | 2 |

None of the 30 early facts of part 4 gives the start of a year, of a season or of a day.
13 of the 30 early facts of part 3 give such a start, so 13 of the 60 long early facts do.

Each session script of part 5 also has an early fact in a starting file. No message of the session script states it.
The author of this report sorted the 25 early facts of part 5 into kinds:

| Kind of early fact | Session scripts of part 5 |
| --- | ---: |
| A threshold or a maximum | 5 |
| The unit or the scale of a value | 4 |
| The form or the meaning of a field or a code | 3 |
| A rate or a factor | 2 |
| A rule for rounding or cutting a number | 2 |
| The priority of sources | 2 |
| An order or a rule for equal values | 2 |
| An exclusion from a list | 2 |
| The bound of a date or a time | 2 |
| A default for an empty value | 1 |

With a strict reading, 4 of the 25 early facts of part 5 give the start of a year, of a season or of a day.
Two name a date from which a rule applies, one names the last valid day before a date, and one applies only in a season.
So 17 of the 85 long early facts give such a start.
The authoring rules of the private branch allow at most 4 such facts among the 25 session scripts, and they name this strict reading.

## Controls

The command `python3 scripts/eval/driver.py check` ran on the private commit with the grading image. It passed.
That command runs the reference answer, the wrong answer and the untouched starting files of each candidate.
The audit tool on the private branch ran the same three controls and the control with a decimal point.
It also checked the result lines of each control.

| Control | Required result | Short candidates | Medium candidates | Long, parts 3 and 4 | Session scripts, part 5 |
| --- | --- | ---: | ---: | ---: | ---: |
| Reference answer | Pass | 55 of 55 | 60 of 60 | 60 of 60 | 25 of 25 |
| Wrong answer | Fail | 55 of 55 | 60 of 60 | 60 of 60 | 25 of 25 |
| Untouched starting files | Fail | 55 of 55 | 60 of 60 | 60 of 60 | 25 of 25 |
| First line of the wrong-answer result names the missed obligation | Yes | 55 of 55 | 60 of 60 | 60 of 60 | 25 of 25 |
| One result line for each obligation | Yes | 55 of 55 | 60 of 60 | 60 of 60 | 25 of 25 |
| The wrong answer misses exactly one obligation and meets each other one | Yes | not applicable | 31 of 31 | 60 of 60 | 25 of 25 |
| Reference answer with a decimal point | Pass | 16 of 16 | 24 of 24 | 40 of 40 | 16 of 16 |
| Stage control after message k | Fail, with "met" for exactly the obligations of messages 1 to k and one line for each obligation | not applicable | not applicable | not applicable | 71 of 71 |
| Carried-fact control | Fail, and miss exactly the obligation of the message that needs the carried fact | not applicable | not applicable | not applicable | 25 of 25 |
| A file that stage 1 changes changes again for a later message that is not unrelated | Yes | not applicable | not applicable | not applicable | 25 of 25 |
| Copy of the reference answer whose programs never end | Fail with exit 1, within the time limit of the check minus 10 seconds | not measured | not measured | 30 of the 30 of part 4 | 25 of 25 |

The row on one missed obligation counts the medium candidates with more than one obligation and all long candidates.
The wrong answer of each of the 85 long candidates ignores the early fact. It misses the obligation that needs the fact.
The other 39 short candidates, 36 medium candidates, 20 long candidates of parts 3 and 4 and 9 session scripts have no control with a decimal point. Each one records its reason:

| Reason | Short candidates | Medium candidates | Long, parts 3 and 4 | Session scripts, part 5 |
| --- | ---: | ---: | ---: | ---: |
| The language gives the number a whole-number type | 21 | 28 | 14 | 0 |
| The check compares no number | 12 | 5 | 3 | 0 |
| The request sets the written form of the number | 6 | 3 | 3 | 9 |

A session script has two more kinds of control. They are in the folder `extra-controls` of the private branch, because the harness accepts only the two control folders of the task form.
A stage control holds the reference answer after message k, for each k from 1 to n minus 1. The 25 session scripts have 71 stage controls.
The carried-fact control holds the reference answer of all messages, but the work of the message that needs the carried fact ignores that fact.
The audit tool ran these controls in the grading image. The row on stage 1 shows that each session script has a risk of regression: a later message changes a file again.

The audit tool checks the task form of each candidate.
Each of the 200 forms has every key of section 1 of the task specification, with its type.
Each medium form has the size group `medium`, at least one obligation and the limits of the medium group.
Each long form has the size group `long` and the limits of the long group.
It has at least three files to read and at least three obligations. In a long form with one message, each obligation is from message 1.
Its early fact has three parts that are not empty: the fact in one sentence, the early step and the later step.
The early step names a file to read, and the later step names an obligation.
No long candidate of parts 3 and 4 has a folder of later messages.
In part 3 the audit tool got these checks of the long form, and the authoring rules of the branch got a section on long tasks.
In part 4 the audit tool got one more check of the long form. The wrong answer must miss the obligation that the later step names, and no other obligation.

In part 5 the audit tool got the checks of a session script.
The tests of the audit tool got six tests of these checks: one correct session script and five faults.

- The folder `messages/` holds only `2.md` to `n.md`, with n from 3 to 5. Each message is UTF-8 text and is not empty.
- Each message has one to three obligations, and each obligation names its message.
- The key `unrelated_messages` is a list of different numbers from 2 to n. The later step of the early fact names no obligation of an unrelated message.
- The private record of the carried fact names a message that gives the fact and a later message that needs it. Neither message is unrelated, and an unrelated message is between them.
- The obligation of the carried fact belongs to the message that needs the fact. It is not the obligation of the early fact.
- The stage controls, the carried-fact control and the regression risk give the results of the table above.
- With the option `--hang`, the audit tool also grades the copy of the reference answer whose programs never end.

Review sessions checked four more conditions of section 5 by reading, because no tool can check them.
The later message does not state the carried fact again. No later message needs a fact from an unrelated message.
An unrelated message needs no fact from another message. No message states the early fact.

The checklist of section 9 of the task specification holds for each of the 200 candidates.
Its last item asks if the task is ready for calibration. The freeze of part 6 makes each candidate ready for calibration. The calibration started after that freeze.

### Blind control

This control is not in the task specification. It tests whether a request gives enough to pass its check.
A second solver got only the request and the starting files of each candidate. It did not see the check or the reference answer.
The grading image graded each result.

| Result | Short candidates | Medium candidates | Long, part 3 | Long, part 4 | Session scripts, part 5 | All long candidates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| The result passed | 53 | 60 | 30 | 30 | 25 | 85 |
| The result failed, and the cause was a fault of the solver | 1 | 0 | 0 | 0 | 0 | 0 |
| The result failed, and the cause was a rule document that contradicted itself | 1 | 0 | 0 | 0 | 0 | 0 |

For the short group, the author corrected the rule document of the last candidate. Its three controls then passed again.
For the medium group, 13 solver sessions solved the 60 candidates. No solver session was an author session.
Each solver listed the points of its requests that it found unclear.
One note showed an example in a starting document that a reader could take in two ways.
The author made that sentence clear. The audit of that candidate then passed again.
The blind result of that candidate passed before the change.
The private branch holds a record of the medium blind control with counts only, in `records/blind-control-medium.md`.
For the long group, 15 solver sessions solved the 30 candidates, two candidates for each session. No solver session was an author session.
Each solver listed the points of its requests that it found unclear. No note showed a fault of a request or of a starting document.
So no long candidate changed after the blind control.
The private branch holds a record of the long blind control with counts only, in `records/blind-control-long-part3.md`.
For the 30 long candidates of part 4, 30 solver sessions solved one candidate each. No solver session was an author session.
Each solver session ran in its own new temporary folder. That folder held only the request and the starting files of its candidate.
Each solver listed the points of its request that it found unclear.
Two notes showed a wrong value in a starting document: a time and a start date. Each value did not agree with the other values of its document.
Both solvers saw this, and both blind results passed.
The author corrected the two values. The audit of the two candidates then passed again with the same token counts.
The private branch holds a record of this blind control with counts only, in `records/blind-control-long-part4.md`.

For the 25 session scripts of part 5, 25 solver sessions solved one candidate each.
No solver session was an author session or a review session.
Each solver session started in its own new temporary folder. That folder held only `prompt.md` and the `seed/` folder of its candidate.
Message k+1 came in the same solver session, after the solver reported that message k was done.
The author copied message k+1 into the folder of the solver only at that time.
So no solver saw the check, a control or a later message before its turn.
The 25 sessions got 96 requests in total. For one request the solver got the same text, word for word, in the message to the solver and not as a file.
The grading image graded the final result of each session.
Each solver listed the points of each request that it found unclear.
One note showed a worked example in four starting documents that did not agree with a rule of the same documents.
The reference answer follows the rule, and the solver followed it too.
The author corrected the example. The audit of that candidate then passed again, with 71 more tokens.
Before the grading, a hash showed that only this candidate had changed since its solver got it.
The private branch holds a record of this blind control with counts only, in `records/blind-control-session-part5.md`.

## Time outside the check

Five hang copies of the first hang run took 20 to 75 seconds longer than at low load. This section gives a measure of where such time goes.
A hang copy is the reference answer whose programs never end.

### Method

| Item | Value |
| --- | --- |
| Script | `scripts/eval/grade_timing.py`, SHA-256 `2c45a89c238f1bafd305217317ddd1616320a0d3dc1ab24849ece654734dc600` |
| Commit of the script | `3210bdb7` on the branch of this change |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| SHA-256 of `suite.json` of the export | `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |
| Records | folder `gf844-timing` in the home folder of the evaluation server, 140 KiB |
| Date | 2026-12-13, 13:23 to 16:02 UTC |

The script calls `grading.copy_to_grade` and changes no argument of `docker run`. It splits one grade into these parts:

- `copy_s`: the copy of the workspace.
- `start_s`: from the call of `docker run` to the start event of the container.
- `check_s`: from the start event to the die event.
- `removal_s`: from the die event to the return of `docker run`.
- `cleanup_s`: the removal of the copy.

A later change corrected the script for a grade that passes the outer limit of the harness. The SHA-256 in the table names the bytes of this measure. In the 2 grades with a grader error, those bytes counted the time of `docker rm -f` in `cleanup_s` (4.70 and 4.82 seconds), not in `removal_s`. With that time, the removal of these 2 grades is at most 8.3 and 9.0 seconds. The largest `start_s` plus `removal_s` is then at most 93.7 seconds, not 88.9 seconds. No decision changes, because rule a applies at 33 seconds.

The run graded the hang copies of the five slow checks: 2 Go checks with a limit of 600 seconds and 3 Python checks with a limit of 120 seconds.
It graded one copy at a time, in the order A, B, C, A, B, C. All 30 grades have a record.

| Condition | Added load |
| --- | --- |
| A | None. |
| B | 8 processes of `sha256sum /dev/zero` on 8 processors. |
| C | A loop of `dd oflag=direct` that writes a 1 GiB file again and again, on the disk that also holds the container data. |

### Times

Each cell gives the median and the largest value, in seconds.

| Condition | Check | Grades | `copy_s` | `start_s` | `check_s` | `removal_s` | `cleanup_s` | `total_s` | Outcomes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Go 600 s | 4 | 0.02 / 0.04 | 0.42 / 0.99 | 570.25 / 570.93 | 0.13 / 0.29 | 0.00 / 0.01 | 570.79 / 572.26 | 4 fail |
| A | Python 120 s | 6 | 0.02 / 0.06 | 0.29 / 0.58 | 90.20 / 90.26 | 0.06 / 0.09 | 0.00 / 0.00 | 90.66 / 90.87 | 6 fail |
| B | Go 600 s | 4 | 0.03 / 0.04 | 0.80 / 0.95 | 570.46 / 570.51 | 0.19 / 0.23 | 0.00 / 0.00 | 571.48 / 571.70 | 4 fail |
| B | Python 120 s | 6 | 0.01 / 0.01 | 0.80 / 0.88 | 90.33 / 90.35 | 0.12 / 0.15 | 0.00 / 0.00 | 91.25 / 91.33 | 6 fail |
| C | Go 600 s | 4 | 0.01 / 0.01 | 30.45 / 36.51 | 576.05 / 589.58 | 11.57 / 21.65 | 0.00 / 0.00 | 617.74 / 646.03 | 4 fail |
| C | Python 120 s | 6 | 0.01 / 0.10 | 49.38 / 84.70 | 105.19 / 110.94 | 11.83 / 28.70 | 0.00 / 4.82 | 181.12 / 189.84 | 4 fail, 2 grader errors |

A hang copy must fail, so "fail" is the required outcome.
The two grader errors came from the outer limit of the harness, not from the checks. The harness stops `docker run` 65 seconds after the limit of the check, timed from the call.
In these two grades, the container start took 78.7 and 84.7 seconds. The checks ended by themselves after 102.7 and 96.1 seconds, below their limit of 120 seconds.

### Load record

`vmstat -t 10` ran for the whole run. The table gives the smallest value, the largest value and the median of the lines of each condition.

| Condition | Lines | Run queue | Blocked processes | Idle share, % | Wait share, % | Blocks written, KiB/s |
| --- | --- | --- | --- | --- | --- | --- |
| A | 286 | 0 to 5, median 1 | 0 to 3, median 0 | 59 to 100, median 87 | 0 to 30, median 0 | 1 to 76,403, median 24 |
| B | 286 | 9 to 33, median 9 | 0 to 1, median 0 | 0 to 0 | 0 to 0 | 1 to 9,202, median 15 |
| C | 355 | 0 to 9, median 1 | 0 to 4, median 0 | 48 to 98, median 80 | 0 to 36, median 5 | 3 to 838,875, median 347,764 |

Other work on the server was not controlled. Other sessions used the server during the run.
The record of condition A shows such work: a wait share up to 30 % and short write peaks up to 76,403 KiB/s. No grade of condition A was slow.

### What the measure shows

- A processor load on all 8 processors adds less than 1 second to each part.
- A continuous direct write to the disk adds 22 to 85 seconds to the container start, in 10 of 10 grades. It adds 10 to 29 seconds to the container removal, in the 8 grades that `docker run` ended by itself.
- That write load also makes the check itself longer: by 0.2 to 19.3 seconds for the Go checks and by 5.9 to 20.7 seconds for the Python checks.
- The copy of the workspace and the removal of the copy take less than 0.2 seconds in each grade that `docker run` ended by itself.
- Without added load, the work outside the check takes 1.3 seconds or less.
- The wait share and the number of blocked processes do not separate condition A from condition C. The blocks written do: the median is 24 KiB/s in A and 347,764 KiB/s in C.

### What is still a hypothesis

- The first slow run has no record of disk writes, and no record of the parts of a grade. A write load of other work at that time is a hypothesis. Condition C shows that such a load is sufficient for the extra time. It does not show that such a load was present.
- The level of write load at which a container start becomes slow is not measured. The run has only the levels of conditions A and C.
- One test grade before the run began when the server had no free memory, with swap activity. Its container start took 92.1 seconds, and the harness gave a grader error. The same grade 3 minutes later, with 9.5 GiB free, had a start of 0.4 seconds. A cause in memory pressure is a hypothesis: the run has no condition for it. These two grades are not part of the 30.
- The disk of the server is a virtual disk. The effect of the work of other virtual machines on it is not measured.

### Decision for part 7

The plan of this measure set the rule before the run.

- **a. Outer limit.** The rule applies when the largest `start_s` plus `removal_s` of a grade is 33 seconds or more. The largest value is 88.9 seconds, in condition C. In conditions A and B it is 1.3 and 1.1 seconds. So the decision is a larger allowance of the harness above the limit of a check. A new work item has that change. The change sets the allowance to 300 seconds.
- **b. Check time.** The rule applies when a hang copy in condition B or C gives a grader error, or when its `check_s` is above the limit minus 10 seconds. In condition C, 2 hang copies gave a grader error, and one Python check took 110.94 seconds against 110. In condition B, no value came near: the largest `check_s` is 29.5 seconds below the limit. So the checks depend on a write load to the disk, and they do not depend on a processor load. Part 7 must grade without a continuous write load. The measured level that is too high is a median of 347,764 KiB/s of blocks written. The measured level that is safe is the level of condition A.
- **c. Audit rule.** The rule applies when the work outside the check takes 10 seconds or more in condition A. The largest value in condition A is 1.3 seconds, so the rule does not apply. In condition C that work takes up to 93.7 seconds. So the audit rule, timed from outside, is correct only on a server without a write load.
- **d.** Rules a and b apply, so the decision of rule d is not used.

How part 7 gets that state:

- Part 7 keeps a `vmstat -t 10` record during each grading. A grade is valid only when the blocks written during it stay in the range of condition A.
- During the grading, no other work on the server builds, saves or loads a container image, or downloads or copies a model file. The board has no tool that prevents such work. The session of part 7 must look for it before the grading, and grade again after a record with a write load.
- A booking of the graphics card does not give that state. It reserves only the graphics card, and it does not stop the disk writes of other sessions.

## Forms of the checked values

A request can leave the form of a value open, for example one number, a list or an object with named keys.
A correct reading of such a request can then fail the hidden check.
The private development split had requests with this gap, so this check looked for the same gap in the frozen pool.
It used the rule on the form of a value in [section 2 of the task specification](../project/task-specification-4.0.md#2-outcomes-and-controls).

| Group | Tasks read | Messages read | Tasks corrected | Tasks kept because the form is an early or carried fact |
| --- | --- | --- | --- | --- |
| Short | 55 | 55 | 0 | 0 |
| Medium | 60 | 60 | 0 | 0 |
| Long, one message | 60 | 60 | 0 | 0 |
| Long, session script | 25 | 96 | 0 | 0 |
| All | 200 | 271 | 0 | 0 |

In each of the 200 tasks, a text or named code states the form of each value that the check compares.
That text is the request, a document that the request names, or code that the request names and keeps.

**Method.** Ten helper sessions read one block of tasks each: the messages, the named documents and the hidden check.
They wrote a private row for each task, with the values, the place that states each form and the decision.
The session of this check then read all 55 short requests again.
It also read 30 medium and long tasks again with their documents and their checks. These were the closest cases and random picks.
No second reading changed a decision.

**Result for the pool.** No task needs a correction, so no new tag exists.
The tag `confirmation-candidates-v1` and its commit stay the valid state of the pool.
No file of the pool changed. The controls of the freeze stay valid, and none of them ran again.
`load_suite` of `scripts/eval/suite.py` accepts the suite, and it lists 200 tasks.

**Effect on the calibration.** Each calibration row on the tag `confirmation-candidates-v1` stays valid with regard to this check.
No task needs new runs with seeds 1 and 2 because of this check.
No second version of the pool exists, so no calibration run used one.

**Separation.** The sessions of this check tuned no mechanism, and they must not tune one later.
They read no row, grade, log or record of the calibration.

**Limits of this check.**

- It is a reading. No model ran a task, and no check ran.
- One session read each task in full. Another reader can possibly find a form unclear that this check accepted.
- The reading looked only for the form of a value. It did not calculate the expected values again.
- One check has a rounding tie in its hidden data. The usual floating-point answer passes, but an exact decimal answer fails. This is not a gap in a form, so this check changed nothing. The section [Candidate left out of the selection](#candidate-left-out-of-the-selection) gives the decision.

## Candidate left out of the selection

One medium candidate is left out of the main set and of the regression group.

**Reason.** One expected value of its hidden check comes from a sum that is exactly on a half.
The document of the task says that a half goes up.
The floating-point sum is a little below the half, so the check expects the lower number.
An exact decimal answer follows the document and fails.

**Rule.** [Section 7 of the task specification](../project/task-specification-4.0.md#7-splits-visibility-and-registration) lets a candidate into the main set only when it meets sections 1 to 5.
Section 2 describes the check, and this check can fail a correct answer.

**Options.** The options were to leave the task out, to repair its data or to keep it.
The choice is to leave it out.
A repair gives the suite a new hash, while the calibration needs one hash for all rows.
A repair also needs a new tag, new controls and two new runs.
Keeping the task accepts a check that is known to be wrong.
The cost of the choice is one spare place.

**Date.** The decision date is 2026-12-26. The decision used no row, grade or log of the calibration.
The calibration was already running, so a run of this task can exist.

**Effect on the selection.** Remove the rows of this candidate before the ranking, and then apply the registered rules.

| Group | Candidates | Spare places | Places in the main set |
| --- | --- | --- | --- |
| Short | 55 | 15 | 40 |
| Medium | 59 | 9 | 50 |
| Long, one message | 60 | 10 | 50 |
| Long, session script | 25 | 5 | 20 |
| All | 199 | 39 | 160 |

The calibration keeps its 400 runs.
The tag `confirmation-candidates-v1` and the suite hash do not change.
The selection script needs this change, so the report of the selection gives a new SHA-256 for it.

**Record.** Commit `80a3c102337f22b2d8668a4fd48b8d624a0ec88d` of the branch `confirmation-split` in the private repository holds the record.

## Decisions

Part 8, section 8.9 of the plan sets how the author decides each open point.

- **Limit rule.** The options were new limits or the limits of the development split. The choice is the limits of the development split. The plan gives no number, and the calibration of that split used these limits. Part 7 replaced them before its first run (see [Fixed settings](#fixed-settings)).
- **Task names.** The options were names that describe the task or names with a letter and a number. The choice is a letter and a number. Such a name tells nothing about the task when a record or a report shows it.
- **Labels `kind` and `lang`.** The options were a category in each label or the empty text. The choice is the empty text, because the checklist of the task specification requires it. The key `runtime` shows the language.
- **Language mix.** The options were one language or the three runtimes of the grading image. The choice is 25 Python, 15 Go and 15 Node candidates. A result then depends less on one language.
- **Text to read.** The options were all starting files or the starting files that the task form lists. The choice is the listed files. Section 1 of the task specification defines that list as the files that the reference solution reads or changes. The audit also keeps all starting files below the border.
- **Start token.** The options were to count the start token of the tokenizer or not. The choice is not to count it. The count then measures the files only.
- **Language of the checks.** The options were a check in the language of each task or all checks in Python. The choice is Python with one common structure. A reviewer then reads one structure for 55 checks.
- **Control with a decimal point.** The options were a place inside the task folder or outside it. The choice is outside it, because the harness accepts only the two control folders of the task form. The audit tool runs this control.
- **Grading image.** The options were a new image or the image of the development split. The choice is the image of the development split. Both splits then use the same versions of the three runtimes.
- **Authors.** The options were one author session or more. Five author sessions wrote the candidates in parallel, each with its own subject area. The blind control used other sessions that saw no check.
- **Order of the parts.** The options were all 200 candidates in one change or seven parts. The choice is seven parts. Each part has controls that a reviewer can repeat.

These decisions are new in part 2:

- **Medium range.** The options were the whole size group, from 8,192 to 32,768 tokens, or a range inside it. The choice is 8,500 to 32,000 tokens, which the work item of this part sets. A small change of a starting file then does not move a task out of its size group.
- **All starting files of a medium task.** The options were no limit or at most 32,768 tokens. The choice is at most 32,768 tokens. A solver that reads each starting file then still reads no more than the border of the medium group.
- **Medium language mix.** The options were the mix of the short group or an equal mix. The choice is 20 candidates for each runtime. Each runtime then has at least 15 medium candidates, and Go and Node get more candidates than in the short group.
- **Obligations of a medium task.** The options were one obligation for each task or a mix. The choice is a mix: 29 candidates with one obligation and 31 with two to four. Section 4 of the task specification sets no obligation rule for the medium group. The mix tests the result line of each obligation, and it keeps tasks with one clear goal.
- **Wrong answer with more than one obligation.** The options were a wrong answer that misses any number of obligations or exactly one. The choice is exactly one, and it meets each other obligation. The control then shows that the check can fail one obligation and pass the others.
- **Time limit of the check.** The options were 120 seconds for each check or more time for a check with many cases. The choice is 120 seconds, and more when a check needs it. Section 1 of the task specification sets no upper limit. 39 medium checks have 120 seconds, and 21 have from 180 to 700 seconds.
- **Medium authors.** The options were one author session or more. Twelve author sessions started with five candidates each, and each had its own subject area. Some of them stopped on a usage limit of their model. Seven new sessions with another model of the same family wrote or finished the last 14 Node candidates.
- **Subjects.** The options were free subjects or no subject that the short group has. The choice is no repeated subject. Each author read the opening of each request before it wrote. The author of this report read the opening of all 115 requests again and found no repeated subject.
- **Record of the blind control.** The options were no record, a record for each candidate or a record with counts only. The choice is counts only, because the work item of this part requires it. The report gives the same counts.

These decisions are new in part 3:

- **Long range.** The options were the whole size group, above 32,768 tokens, or a range inside it. The choice is 34,000 to 65,000 tokens, which the work item of this part sets. A small change of a starting file then does not move a task out of its size group.
- **Size of each starting file of a long task.** The options were no limit or at most 4,096 tokens for each file. The choice is at most 4,096 tokens, which the work item of this part sets. The text of a long task is then in many files, and a solver must find the files that the work needs.
- **Obligations of a long task.** The options were exactly three obligations for each task or a mix of three or more. Section 4 of the task specification requires several constraints, and decision 4 of the specification makes that three or more. The choice is three to five obligations, each from message 1. 24 candidates have four obligations.
- **Early fact.** The options were a fact in the request or a fact in a starting file only. The choice is a fact in a starting file only, because decision 16 of the task specification requires it. The request does not state the fact. The check of one obligation fails a result that ignores the fact.
- **General conditions of a request.** The options were an obligation for each condition of the request or no obligation for general conditions. The choice is no obligation for general conditions. Each of the 30 long requests asks for at least one general condition: only the standard library, no change of the documents, or tests that pass. Such a condition applies to careful work in any task. The obligations measure the change that the request asks for. The grading image has no network and no extra packages.
- **Long language mix.** The options were the mix of the short group or an equal mix. The choice is 10 candidates for each runtime. Each runtime then has at least 8 long candidates, which the work item requires.
- **Long subjects.** The choice of part 2 applies: no repeated subject. The author of this report gave each author two subjects from one list of 30. It read the opening of all 145 requests again and found no repeated subject.
- **Time limit of a long check.** The choice of part 2 applies. 20 long checks have 120 seconds, and 10 have from 300 to 720 seconds.
- **Long authors.** The options were one author session or more. Fifteen author sessions wrote two candidates each, and each had its own subjects. Some author sessions used helper sessions of the same model for parts of their work. An earlier attempt at this part lost its files. No file of that attempt is in the pool, and the authors wrote all 30 candidates again.

These decisions are new in part 4:

- **Upper part of the long range.** The options were the counts of part 3 or more candidates in the upper part of the range. The choice is 15 candidates from 42,000 to 65,000 tokens, and 6 of them from 50,000 tokens. The work item of this part requires at least 15 and at least 5. Part 3 had no candidate above 40,896 tokens.
- **Kinds of early fact.** The options were the kinds of part 3 or a wider mix. The choice is a wider mix with no start of a year, of a season or of a day. The work item allows at most 5 such facts. 13 of the 30 facts of part 3 were of that kind.
- **Wrong answer of a long task.** The options were a wrong answer that misses any one obligation or exactly the obligation that the later step of the early fact names. The choice is that obligation, and the wrong answer meets each other obligation. The control then shows that the check finds a result that ignores the early fact. The audit tool now refuses a long candidate whose wrong answer misses another obligation.
- **Obligation for each requested change.** The options were obligations for the main changes only or an obligation for each concrete change that a request asks for. The choice is an obligation for each concrete change. The work item of this part requires it, because one request of part 3 asked for a change that no obligation tested. The decision of part 3 on general conditions stays.
- **Time limit of a check.** The options were to let a work whose programs never end run into the time limit of the harness or to stop it in the check. The choice is to stop it in the check. The harness records a check that runs past its time limit as a fault of the check, not as a failed task. The authoring rules of the branch now say: the time limits of all child processes together stay at least 10 seconds below the time limit of the check. A check uses one deadline for all its runs when the limits of the single runs add up to more. 16 of the 30 new checks got such a deadline. A copy of the reference answer whose programs never end failed each of the 30 new checks, with exit 1, within the time limit minus 10 seconds.
- **Time limits of the long checks.** The choice of part 2 applies. 20 checks of part 4 have 120 seconds, and 10 have from 300 to 720 seconds.
- **Long language mix.** The choice of part 3 applies: 10 candidates for each runtime.
- **Long subjects.** The choice of part 2 applies: no repeated subject. The author of this report compared the subject of each new candidate with the opening of all 145 earlier requests and with the other new subjects. It found no repeated subject.
- **Long authors.** The choice of part 3 applies. Fifteen author sessions wrote two candidates each. Fifteen other sessions then reviewed two candidates each against the authoring rules. They removed starting files that the reference answer does not need from the files to read of 16 candidates, and they made other corrections. A session of another model worked on this part for a short time and stopped on a usage limit. The fifteen review sessions read each candidate after it stopped.
- **Blind solvers.** The options were one solver session for two candidates, as in part 3, or one solver session for each candidate. The choice is one session for each candidate, in its own new temporary folder that held only that candidate. In part 3 three solvers listed the names in a folder outside their own task folders. In part 4 the folder of each solver holds no other candidate.

These decisions are new in part 5:

- **Messages of a session script.** The options were the same number of messages for each session script or a mix. The choice is 10 session scripts with three messages, 9 with four and 6 with five. The work item of this part requires at least 8, 8 and 5. Each runtime has 3 or 4 session scripts with three messages, 3 with four and 2 with five.
- **Position of the unrelated message.** The options were always message 2 or more than one position. The choice is positions 2, 3 and 4, and two unrelated messages in 4 session scripts. A solver then cannot guess which message is unrelated from its position.
- **Obligations of a message.** The options were one obligation for each message or one to three. The choice is one to three, by the concrete changes that the message asks for. The decision of part 4 applies: each concrete change has its own obligation. Message 1 has two or three obligations in each session script, because it holds the main request.
- **Record of the carried fact.** The options were a new key of the task form or a private file. The choice is a private file next to the stage controls. The work item of this part allows no new key of the task form.
- **Visibility of the carried fact.** The options were a fact that the work of the earlier message does not show or a fact that the work can show. The choice is a fact that the work can show. The work of the earlier message often applies the fact in the code, so a solver can find it again in its own work. The carried-fact control then tests the use of the session, of the conversation or of the solver's own work, and not memory alone. Three review sessions reported this point.
- **Request to update a document.** The options were no obligation, a check inside the obligation of the change, or no such request. The choice is a check inside the obligation of the change when a fair check exists. A fair check looks for a new name in that document that the starting file does not have. Otherwise the author removed the request from the message, or the message now exempts that document. This also applies to unrelated messages. Their text can change, but the list of unrelated messages stays the same.
- **Usage line and test of a new command.** The options were no check or a check of the form. The choice is a check of the form. A run with wrong arguments must end with the exit status that the documents give, and its output must name the command or the usage. In two session scripts, a test file in the folder of the command must name the command. A request asks for these changes, so the decision of part 4 requires a check.
- **Own tests of a control.** The options were controls whose own tests pass or controls that only the check judges. The choice is the check only. Review sessions updated the tests inside many controls, but some controls still fail one of their own tests. These tests are part of the work of the control, and only the result of the check decides the control.
- **Hidden data near a rounding tie.** In one session script, some results of the check were too near a rounding tie. The options were a change of the starting files or a change of the hidden data of the check only. The choice is the hidden data only. The author changed 31 hidden readings, and the starting files, the messages and the documents stayed the same.
- **Files that the work does not need.** The options were to keep such files in the files to read or to remove them. The choice is to remove them. A test of code that the reference answer does not change counts as such a file. Review sessions removed such files from the files to read of 11 session scripts.
- **Text to reach the floor of the range.** The options were more files or more text inside files that the work needs. The choice is more text inside needed files. In 2 session scripts, some text of needed files exists to reach 34,000 tokens. That text holds no early fact, no carried fact and no part of an answer.
- **Stage controls.** The options were a control after the last message only or a control after each message. The choice is a control after each message from 1 to n minus 1, which the work item requires. Each stage control shows that the check finds the obligations of the messages that are not done yet.
- **Kinds of early fact.** The options were the kinds of part 4 or any mix. The choice is a wide mix with at most 4 facts that give the start of a year, of a season or of a day. The work item allows at most 4.
- **Time limits of the checks.** The choice of part 2 applies. 17 checks of part 5 have 120 seconds, 6 have 300 seconds and 2 have 600 seconds. The time rule of part 4 applies too.
- **Language mix.** The options were an equal mix or a mix that the count of 25 allows. The choice is 9 Python, 8 Go and 8 Node session scripts. The work item requires at least 8 for each runtime.
- **Subjects.** The choice of part 2 applies: no repeated subject. The author of this report searched the 175 earlier requests for the words of each new subject and read the opening of each match. It found no repeated subject, and no two new session scripts share a subject.
- **Authors and reviewers.** The choice of part 4 applies. Fourteen author sessions wrote one or two session scripts each, each with its own subjects. Thirteen other sessions then reviewed one or two session scripts each against the authoring rules. Some reviews needed a second round.
- **Blind relay.** The options were all messages at once or one message for each turn in one session. The choice is one message for each turn in the same session, after the reply to the message before. Section 5 of the task specification sets this order for the harness, so the blind control tests the order of a real run.
- **The 175 earlier candidates.** They did not change in part 5. Their task folders, their extra controls and their records are the same as at the commit of part 4.
- **Commit of the freeze.** The options were a tag on the existing head or a correction before the tag. The choice is the existing head. No check found a defect, and the review of subjects found no duplicate.
- **Slow hang copies.** The options were a change of the five checks or a second run of the five. The choice is a second run first. In the first run, each of the five checks gave the required result, with no grader error. The second run passed, so no check changed. The cause of the extra time in the first run is not known. A change needs a new commit and all controls again.

## Not checked

- The script selected 160 main tasks and 12 regression tasks. Neither list is frozen, because only 21 of the 320 runs of the main set are delivered and the target needs at least 64. The cause of the low delivery is not established (see [What the counts show](#what-the-counts-show)).
- No run of an ATLAS arm on a candidate exists.
- The tag does not move. A candidate that changes after the freeze needs a new commit, a new tag and its controls again.
- Some listed files to read are examples or tests that a solver can possibly skip. The count is then higher than the text that a solver must read.
- Some medium authors added a sample file, a test or a worked example to reach a planned size. Each such file is realistic, but no tool shows that a solver needs it.
- The blind control used a solver of the same model family as the authors. It does not show that a different solver reads each request the same way.
- The brief of the blind solver told it to read only its own task folders. Three long solvers listed the names in a folder outside their own task folders, one or two times. One long solver wrote one output file outside its project folder. Each of them reported that it opened no file of another task.
- The tools of each blind solver of part 4 could still reach other folders of the machine. No solver reported a read of the files of another candidate, but no tool blocked such a read.
- Each blind solver chose an answer for some points that it found unclear. Each result passed, but a solver that chooses differently can possibly fail.
- No second person read the checks.
- The wrong-answer control of some candidates fails many hidden cases. Such a control does not show that the check finds a near miss.
- Each long wrong answer misses the obligation of the early fact. No control shows that the check of each other long obligation fails a near miss.
- Some medium authors tested near misses with changed copies of the reference answer. This report does not count them, and not each candidate had them.
- The largest long count is 59,528 tokens. No candidate tests a text from 59,529 to 65,000 tokens. Only 3 session scripts have more than 55,000 tokens.
- One session sorted the early facts into kinds. One early fact of part 4 gives the number of the first day of a week. This report does not count it as the start of a day.
- Some candidates share a wide field of work. Part 6 judged each such pair that it found and found no duplicate. The check of subjects is a reading by one session, and another reader can possibly count two of them as one subject.
- The wrong answer of 5 long candidates of part 4 changes the code but not the tests of the starting files. Each of these wrong answers still meets each obligation except the one of the early fact.
- The test of the time rule used programs that wait and use no processor time. No test used a work that is only slow.
- The audit gives no time for a hang copy that passes. Only the five slow checks have a measured margin, from the review of part 6. The margin of the other 50 checks is not known.
- The work outside a check takes 1.3 seconds or less without added load, and up to 93.7 seconds with a write load to the disk. The section [Time outside the check](#time-outside-the-check) gives the measure. It used only the five slow checks.
- The harness counts a fault of the check when the check passes its time limit inside the container. It also gives a grader error when the container outlives the time limit of the check plus 65 seconds at that time (305 seconds now). One copy of the first run took 649 seconds for a 600-second check. That is about 16 seconds below the outer limit. With a write load to the disk, 2 of 6 Python hang copies passed the outer limit.
- No work whose programs never end ran against the checks of the 145 candidates of parts 1 to 3. The time rule applies to them, but parts 4 and 5 measured it only for their own 55 checks.
- No obligation tests a general condition of a request. A solver that breaks such a condition can still pass, if it meets each obligation.
- One long request asked for a change that no obligation tested. Its author removed that part of the request.
- The work of the message that gives the carried fact often shows that fact. The carried-fact control does not show that a solver keeps a fact only in its memory of the session.
- Four conditions of section 5 have no tool check. Review sessions checked them by reading. Another reader can possibly find a later message that states the carried fact again, or that needs a fact from an unrelated message.
- Each stage control meets the obligations of the earlier messages. No control meets a later message but breaks the work of an earlier message. So no control shows that the check finds such a regression.
- No coding client sent the messages of a session script. The author session copied each message into the folder of the blind solver. Part 5 did not try to send a later message with the harness. The harness can now send later messages, but no run of the calibration sent all messages of a session script (see [Runs of the complete round](#runs-of-the-complete-round)).
- 10 blind solvers of part 5 ran a git command, although their brief did not allow it. Git and the Go builds then looked in the folders above the folder of the solver. Some tests of the starting files wrote to the system temporary folder. No tool blocked a read outside the folder of the solver.
- Some reviews of part 5 left a doubt that this report does not count as a fault:
  - The checks of two session scripts delete a folder of a hidden case before they check its path. This is a risk only if the work plants a link to another folder.
  - Some listed data files of an earlier format are not named in a message. The commands of the request read them.
  - One document that lists changes leaves out one changed limit. The review judged this a fair early fact.
  - One clarification of a request has no fair test, and it stays only as a clarification.
  - In one session script, the reference answer orders some records in a way that the documents do not state. No valid input of the check shows that order.
  - One new helper is tested only through its command.
  - The check of a new test file looks only for the name of the command in that file. It does not run the test.
  - Some own tests of a control fail. The check decides the result of each control.
