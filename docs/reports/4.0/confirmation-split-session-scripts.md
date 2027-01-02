# New session scripts for the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-31, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The calibration delivered no run of the 25 session scripts of the confirmation split.
This page tells how the session scripts change, and it registers a trial of the change.

**The path.** New session scripts replace the 25 session candidates.
The reason is the decision for the long group in the [task property trial](confirmation-split-task-properties.md#decision): "Neither change is enough. New tasks replace the long candidates with one message".
Its step 2 delivered 0 of 8 long runs. That page applies the decision to the session scripts too, and says that this is not tested there.

## Terms

- A **session script** is a task with three, four or five user messages in one session of the client.
- The **session candidates** are the 25 session scripts of the confirmation pool. The **development session scripts** are the 18 session scripts of the development split.
- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- The **reference solution** is the stored correct solution of a task. The **starting folder** is the work folder that the model gets at the start of a run.
- The **hidden check** is the test of a task that the model does not see. An **obligation** is one requirement that the hidden check tests.
- A run is **delivered** when the hidden check passes on its work folder, all messages were sent, and the run is inside its limits.
- A run is **unverified** when the harness could not measure it, or when the check gave no verdict.
- An **early fact** is a rule that only a file of the starting folder states. A **carried fact** is a rule that one message states and a later message needs.
- A **blind control** is a test of the task text: a solver that did not write the task solves it from the messages and the starting folder only.

## Counts of the stored runs

These counts were made after the results were known. They are a description and no registered test, and they establish no cause.
They use 50 calibration runs on the 25 session candidates, and 84 bare-arm runs on the 18 development session scripts.
The two pools have different tasks, seeds and harness commits. The candidates are 9 Python, 8 Go and 8 Node tasks. **All development session scripts are Python**, so the language differs too.

| Measure of the runs | Session candidates | Development session scripts |
| --- | ---: | ---: |
| Runs | 50 | 84 |
| Delivered | 0 | 38 |
| Finished message 1 | 4 | 79 |
| Generated tokens in message 1, minimum / median / maximum | 15,627 / 25,000 / 25,000 | 1,314 / 6,516.5 / 25,000 |
| Shortened conversation before the first change of a file | 42 | 8 |
| Obligations met, sum of all runs | 19 of 392 | 376 of 462 |
| Stopped at the token limit | 49 | 20 |

46 of the 50 candidate runs ended in message 1. So the later messages had almost no part in these results.

| Property, minimum / median / maximum | Session candidates | Development session scripts |
| --- | ---: | ---: |
| Characters of message 1 | 1,334 / 1,811 / 2,870 | 286 / 432.5 / 1,015 |
| Characters of all messages | 3,368 / 5,297 / 7,314 | 999 / 1,346 / 1,794 |
| Starting files | 38 / 54 / 69 | 18 / 22.5 / 49 |
| Characters of all starting files | 74,537 / 108,189 / 164,485 | 42,176 / 56,311 / 75,811 |
| Characters of code and documents in the starting folder | 50,747 / 86,105 / 133,617 | 909 / 3,975.5 / 4,989 |
| Characters of the largest starting file | 4,134 / 7,300 / 11,151 | 1,449 / 3,590 / 4,361 |
| Text to read, in tokens | 34,485 / 44,499 / 59,528 | 34,701 / 43,848 / 63,732 |
| Obligations | 5 / 8 / 11 | 5 / 5 / 7 |
| Obligations of message 1 | 2 / 3 / 3 | 1 / 3 / 4 |
| Changed files, with new files | 5 / 9 / 15 | 3 / 5 / 8 |
| Of these, named in a message | 0 / 0 / 4 | 3 / 5 / 6 |
| Of these, named in message 1 | 0 / 0 / 2 | 2 / 2 / 3 |
| New files | 0 / 1 / 4 | 1 / 2 / 5 |
| Changed lines | 80 / 256 / 655 | 32 / 56.5 / 238 |
| Characters of the existing code files to change | 4,690 / 16,370 / 26,241 | 0 / 646.5 / 1,966 |
| Test files in the starting folder | 6 / 11 / 20 | 0 / 1 / 1 |
| Test files that the reference solution changes | 3 / 8 / 19 | 0 / 0 / 0 |

The changed files, the new files and the changed lines do not count test files. "Code and documents" does not count data files (`.csv`, `.json`, `.jsonl`, `.tsv`, `.log`) and `go.mod`.
No session candidate is inside all of the development ranges.

- **Observed.** The two pools need about the same quantity of text to read. In the development scripts this text is mostly data. In the candidates it is mostly code and documents.
- **Hypothesis.** These properties make a session script too expensive for the token limit. The counts do not show which property does this, or whether one of them does it.
- **Not established.** The counts do not show why the candidate runs fail. They do not show that the model cannot do these tasks.

**Why half of the files is not done in advance.** Step 2 of the [task property trial](confirmation-split-task-properties.md#variants) put about half of the finished files in the starting folder.
In 23 of the 25 session candidates, a file done in advance by that rule would hold work of a later message.
The model would then see a later message before the user sends it. So that rule is not used for session scripts.

## The new session scripts

Each new session script obeys sections 2, 4 and 5 of the [task specification](../../project/task-specification-4.0.md), and it is inside these ranges.
They are the ranges of the development session scripts, with two exceptions.

| Property | Lowest | Highest |
| --- | ---: | ---: |
| Characters of message 1 | 286 | 1,015 |
| Characters of all messages | 999 | 1,794 |
| Starting files | 18 | 49 |
| Characters of all starting files | 42,176 | 75,811 |
| Characters of code and documents in the starting folder | 0 | 4,989 |
| Characters of the largest starting file | 1,449 | 4,361 |
| Text to read, in tokens | 34,701 | 63,732 |
| Obligations | 5 | 7 |
| Obligations of message 1 | 1 | 3 |
| Changed files, with new files | 3 | 8 |
| Of these, named in a message | 3 | 6 |
| Of these, named in message 1 | 2 | 3 |
| New files | 1 | 5 |
| Changed lines | 32 | 150 |
| Characters of the existing code files to change | 0 | 1,966 |
| Test files in the starting folder | 0 | 1 |
| Test files that the reference solution changes | 0 | 0 |

- **Obligations of message 1.** The highest development value is 4. The author guide of the split permits at most 3.
- **Changed lines.** The highest development value is 238. The two development session scripts with 222 and 238 changed lines delivered 0 of 10 runs, so the limit is 150.
  This is a precaution. It is not an established cause.
- **Authors.** Agents wrote the session scripts from the rules and the ranges only. They read no development task, no stored run and no grade.
  No subject repeats a subject of the 200 candidates or of another new session script.
- **Limits of a run.** They stay at 120 calls and 25,000 generated tokens.

The trial below comes first, with 8 new session scripts. The other 17 are written only when the trial passes.

## Registration of the trial

### Runs

| Item | Value |
| --- | --- |
| Tasks | 8 new session scripts: 3 Python, 3 Go and 2 Node. 3 have three messages, 3 have four and 2 have five. The list was fixed before the authors started |
| SHA-256 of the list of the 8 tasks, in the run order | `85fa13a8203c3c840b37954c5ee538d89b2a5e18f9d08eaccc19b18b9cd918e1` |
| Runs | One run for each task, all with arm A |
| Seed | 1611002. No stored row of the development server had this seed on 2026-12-31 |

No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task goes to a rented machine.

**Controls.** Before this registration, the audit passed for all 8 tasks in the grader image, and so did the check command of the harness (`scripts/eval/driver.py check`).
The reference solution passes. The starting folder, the wrong answer and the copy whose programs never end fail.
Each stage control meets the obligations of the messages up to its stage and no later obligation. A count program confirms that all 8 tasks are inside the ranges.

**Blind control.** A solver that is no author got message 1 and the starting folder. It got each later message only after it reported the message before as done.
All 8 tasks passed. One solver found that an example in a message did not agree with the data. The example was corrected, and the controls and the blind control of that task ran again and passed.

### Fixed settings

The settings are those of the [calibration](../confirmation-split.md#fixed-settings), also the limits.

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Limits of a run | 120 calls and 25,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| `suite.json` of the trial | SHA-256 `a66b91111f0a3f442aa9a1b7b0f32625757d22579aa53478dd7470bf0d9116f7` |
| Booking script | SHA-256 `15908f36bbdc0a0b21f83ce475eb8c58ffa29e8a3c64c1069dc7f590a35094da` |
| Script that counts the results and applies the rule | SHA-256 `53bab2465eab99ba0efb7ffb08ca3046668dd85472dc29eb4c6898e0b83ffb68` |

### Decision rule

| Result | Decision |
| --- | --- |
| 2 or more of 8 delivered | The change is enough. The other 17 session scripts follow |
| 0 or 1 of 8 delivered | The change is not enough. The work stops, and the 25 session candidates stay as they are |
| More than 1 run not done, and fewer than 2 delivered | No result. The work stops, as in the line above |

- A run is done when the harness wrote its row. A run that the client ended with an error is done and not delivered, as in the calibration.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.
- No session script changes, leaves or enters because of its own result in this trial.

**The reason for the number 2.** The table gives the chance that 2 or more of 8 runs are delivered. It uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 2 or more of 8 |
| ---: | ---: |
| 1 % | 0.3 % |
| 5 % | 5.7 % |
| 25 % | 63 % |
| 40 % | 89 % |

### Measures

The page reports these measures. Only the delivered runs and the runs that are not done enter the rule.

- The delivered runs, the unverified runs, the stop reasons and the messages sent.
- The runs that finished message 1, and the generated tokens in message 1.
- The obligations met at the end of the runs.
- The prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- The delivered runs for each GPU hour, and the GPU seconds for each 1,000 generated tokens. Both use the time in which the engine works on a call.

### Stopping rule

- The cap is 3.5 GPU hours, with the smoke run. It counts the time of the blocks on the card, from the start to the end of each block.
- `scripts/eval/round_budget.py` checks the forecast before the trial and the hours that are left before each block.
  On an ALERT of this script, the trial continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No run starts with less than 50 minutes left in the booking.
- After the first result, the trial gets no more tasks and no more seeds. There is no second trial.
- The session reads no grade before the last run ended.

One smoke run on a development session script with the seed 99 checked the booking script before this registration. It has no score.
Its row has the harness commit, the images and the limits of this page. Its block used 990 seconds, and this time counts for the cap.
The forecast is 2.49 GPU hours. It uses the calibration blocks that hold only session script runs.

## Limits of the trial

- The new session scripts differ from the candidates in many properties at the same time, and also in subject and author. So the result names no cause.
- 8 runs separate a very low rate from a useful rate. They do not measure the rate.
- The trial has no ATLAS arm, so no part of the [pipeline inventory](pipeline-inventory.md) is on. It does not say what ATLAS adds on these tasks.

## Result of the trial

Added on 2026-12-31, after the last run. The registration is commit `e3468732` (2026-12-31, 05:33:04 UTC). The first scored run started at 11:06:59 UTC. No registered rule changed after it.

**The bare arm delivered 0 of the 8 runs.** All 8 runs are done, so the registered rule applies.

| Measure | 8 new session scripts |
| --- | ---: |
| Runs | 8 |
| Delivered | 0 |
| Unverified | 1 |
| Stopped at the token limit | 5 |
| Stopped at the call limit | 0 |
| Ended by the client | 3 |
| Runs in which the client ended with an error | 1 |
| Finished message 1 | 5 |
| Generated tokens in message 1, minimum / median / maximum | 4,575 / 15,807 / 25,000 |
| [Shortened conversation](#corrections-after-the-review) before the first change of a file | 1 |
| Obligations met | 15 of 47 |
| Prompt tokens | 2,838,622 |
| Generated tokens | 174,685 |
| Model calls | 269 |
| GPU seconds | 4,152 |
| GPU hours | 1.15 |
| Wall-clock hours of the runs | 1.32 |
| Delivered runs for each GPU hour | 0 |
| GPU seconds for each 1,000 generated tokens | 23.8 |

| Messages of the session script | Runs | Delivered | Messages sent in each run |
| ---: | ---: | ---: | --- |
| 3 | 3 | 0 | 1, 1, 3 |
| 4 | 3 | 0 | 1, 3, 4 |
| 5 | 2 | 0 | 2, 5 |

- **Three runs got all of their messages.** Two of them ended before a limit, and each missed one obligation. The third stopped at the token limit in its last message.
- **The unverified run.** The client ended with an error in message 1. By the registered rule, this run is done, not delivered and not repeated.
- **Second grades.** The last run of each of the two blocks with runs needed one, because the record of the disk writes ended before the end of the run.
  Both second grades are valid, and they changed no result.
- **Disk writes.** The largest value in the records of the scored blocks is 21,908 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.
  The record of the smoke block has a larger value, 90,064 KiB/s. The smoke run has no score, so the rule does not apply to it.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 8 rows gives the same delivered runs.
- **GPU time.** The trial used 1.64 hours of the cap of 3.5, with the smoke run. No booking cut a run, and no run was repeated.
- **A block with no run.** The first block stopped after 35 seconds, because the folder for the rows was open to other users and the harness refused it.
  No run started. The access was corrected, and the 35 seconds count for the cap. After this, the block script got a change that permits a new block when the cause of a fault is written down.

**The control of the harness.** The start of the trial waited for a [separate control](confirmation-split-harness-control.md) of the harness commit and the machine.
Its bare arm delivered 10 of 12 medium development tasks. So the harness commit and the machine are not the main cause of a low delivery there. That control has no session script.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

## Decision

The second line of the registered rule applies: **the change is not enough. The work stops, and the 25 session candidates stay as they are.**
The other 17 session scripts are not written, and the goal of this part is not reached. The 8 new session scripts stay on their private branch. They are not in a frozen selection.

The next table puts the new session scripts beside the stored runs. The three columns have different tasks and seeds, so it is a description and no test.

| Measure | Session candidates | New session scripts | Development session scripts |
| --- | ---: | ---: | ---: |
| Runs | 50 | 8 | 84 |
| Delivered | 0 | 0 | 38 (45 %) |
| Finished message 1 | 4 (8 %) | 5 (62 %) | 79 (94 %) |
| Generated tokens in message 1, median | 25,000 | 15,807 | 6,516.5 |
| Shortened conversation before the first change | 42 (84 %) | 1 (12 %) | 8 (10 %) |
| Obligations met | 19 of 392 (5 %) | 15 of 47 (32 %) | 376 of 462 (81 %) |

What the result shows, and what it does not show:

- **Shown.** For these 8 tasks, properties inside the ranges did not give enough delivered runs. So the ranges alone do not describe a session script that the bare arm can deliver.
- **Uncertain.** With 0 of 8, the 95 % interval of the delivery rate goes up to 37 % (exact binomial). A true rate of 25 % gives 0 or 1 delivered run with a chance of 37 %.
  So the trial does not prove that the rate of the new session scripts is below the target of 20 % to 60 %.
- **Observed.** More of the new runs went past message 1, and they met a larger part of the obligations than the candidate runs. The trial does not show which difference between the tasks causes this.
- **Not controlled.** The new session scripts are in three languages, and all development session scripts are Python. The subjects and the authors differ too.
- **No established cause.** The trial does not show why the runs fail. It does not show that the model cannot do these tasks.

**What comes next.** The registration permits no second trial and no more tasks. This page proposes no other form of the session scripts.
The target of 20 % to 60 % is a target of the whole main set and not of each group. The plan gives the session scripts as a described subgroup that supports no claim of its own (Part 7, section 7.5).
The work on the confirmation split stays open in [#1103](https://github.com/inferstep/ATLAS/issues/1103).

### Corrections after the review

A review of this page on 2026-12-31 found one wrong count and faults in six of the eight hidden checks. A hidden check is the private program that grades a result.
The registration, the tasks of the trial, the 8 rows and the result did not change. There was no second trial. The corrected hidden checks are separate copies.

**The count of shortened conversations.** This page gave 2 runs. The correct number is 1.
A conversation is shortened when a model call has more than 3,000 prompt tokens fewer than the call before it.
The count takes the calls of message 1 before the first change of a file. When a run changed no file in message 1, the count takes all calls of message 1.
The first count program counted each run with no change of a file as a shortened conversation. This was wrong for the run that ended with a client error.
The corrected program gives the same numbers as before for the stored runs: 42 of 50 and 8 of 84.

**The path check.** The registration says that each new session script obeys section 2 of the task specification. This was not correct for six hidden checks.
They read results of the tested program from a temporary folder and did not check the real path of the file. Two of them also read input files with no such check.
The corrected copies keep these results inside the work folder, and they check the real path before each read.

**The requests and the hidden checks.** Four hidden checks did not agree with the request of the user:

- Two were too strict. One refused a correct way to write a data file. One asked for a form of a number that the request shows only in an example.
- Two were not strict enough. One did not check the position of a column, and one did not check the number of decimals.

**Checks of the corrected copies.** All of them used the registered grading image.

| Check | Result |
| --- | ---: |
| Audit with all controls, and with programs that never end, for the changed session scripts | 6 of 6 |
| Stored results of the blind control | 8 of 8 passed |
| Test cases (6 unchanged reference solutions and 23 changed ones) with the expected result from the first and from the corrected hidden check | 29 of 29 |
| Of these, solutions with a link to a file outside the work folder: the first check passed them, the corrected check refuses them | 16 of 16 |
| Check command of the harness | passed |

The requests and the starting folders did not change. So the stored results of the blind control were graded again, and no new solver session was necessary.

**How much the result depends on these faults.** The corrected hidden checks graded the 8 stored final work folders one more time. This count is separate from the result of the trial.

| Measure | Hidden checks of the trial | Corrected hidden checks |
| --- | ---: | ---: |
| Final work folders that pass | 0 of 8 | 1 of 8 |
| Obligations met | 15 of 47 | 16 of 47 |

The difference is one run that got all of its messages and missed only the form of a number.
The registered result stays 0 of 8. The rule needed 2 delivered runs, so the decision is the same with both counts.

### Shared lists

**After this stop, the shared lists need no change for the session scripts.** The work item that joins the changed groups uses the 25 session candidates of the tag `confirmation-candidates-v1`.

The 8 new session scripts are in no shared list. If a later decision uses them, that work item must use the corrected copies and do these steps:

1. Decide which session candidates they replace, so that the number of tasks and the mix of languages and messages stay correct.
2. Add the hashes of their files to `suite.json` with the shared build program, and remove the entries of the replaced candidates.
3. Add the ranges of this page to the author guide, and count again the limit for early facts that give a start date.
4. Name the new tasks and their controls in the [report of the split](../confirmation-split.md).
5. Set a new tag, and calibrate the new tasks. The runs of this trial are no calibration runs.

## Private records

The private branch is `confirmation-session-v2`, at commit `dcd7c596572e4e2dceda7b6b16fec2e2bf9ff6fe`. It starts at commit `6acc056603526a703cfa5bf27f377375c0427d60`, the commit of the tag `confirmation-candidates-v1`.
It adds the 8 session scripts, their extra controls and one record with counts. It changes no other file.
The corrected copies are at commit `756cad9729982799097a0ec3310a74028ffee06b` of that branch. It has six changed hidden checks and one more record with counts.
A second, separately written program counted the properties of the 8 session scripts. Its output is equal to that of the first program.

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (2,366 files) | `67e79d1def7d7fc383ba6f63465e8da37ba06883edcab31b5fe1d3ff78414d10` |
| The 8 rows of the trial | `8eb4b58b7cef1a6f658fa123156ce51fb859e4b3317043aa180d0e9e66c168e2` |
| Second grades (2) | `bc21adc1c03face40a89a4187c835c5881bef433175e6bc78433ad4dbdb98c6a` |
| Counts of the trial | `3aa9021fef82df4476a24478c899d264c5a15ad1d97b1b69baeb7febcd97cf4e` |
| Manifest of the folder of the corrections (1,240 files) | `7476401086352cdd68ae5baa397fdbf3fb4a8e8cfe1ee3b8a578e7d1a11f2b2a` |

The counts of the trial hold the wrong number of shortened conversations. That file stays as it was, and the folder of the corrections has the correct count.

No candidate, control, tag or stored row of an earlier round changed.
