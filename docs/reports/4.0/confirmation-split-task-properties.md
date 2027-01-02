# Which task property makes a confirmation task solvable

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-30, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The [limit test](confirmation-split-token-use.md) decided that the medium and long tasks of the confirmation split change, and that the limits stay.
This page answers the next question: which change of a task is enough for the bare arm to deliver some of the runs?
The answer guides the change of the medium tasks, the long tasks and the session scripts.

**Answer:** neither change is enough. No run of the trial is delivered, with the names of the files or with the names and about half of the work already done.
New tasks replace the medium and the long candidates. [Decision](#decision)

## Terms

- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- A **candidate** is a task of the confirmation pool. A **development task** is a task of the development split.
- The **reference solution** is the stored correct solution of a task.
- A **changed file** is a file that the reference solution changes or adds.
- A **test file** is a file in a folder `test`, `tests` or `testdata`, or a file whose name marks it as a test (`test_*`, `*_test.*` or `*.test.*`).
- The **starting folder** is the work folder that the model gets at the start of a run.
- The **hidden check** is the test of a task that the model does not see. An **obligation** is one requirement that the hidden check tests.
- A run is **delivered** when the hidden check passes on its work folder and the run is inside its limits.
- A run is **unverified** when the harness could not measure it, or when the check gave no verdict.
- A **session script** is a long task with more than one user message.

## Counts of the stored runs

These counts were made after the results were known. They are a description and no registered test, and they give no established cause.
They use the medium and long tasks with one message: 240 calibration runs on 120 candidates, and 153 bare-arm runs on 33 development tasks.
The two pools have different tasks, seeds and harness commits. [Comparison of the stored runs](confirmation-split-token-use.md#comparison-of-the-stored-runs)

| Changed files | Candidates | Runs delivered | Development tasks | Runs delivered |
| --- | ---: | ---: | ---: | ---: |
| 1 or 2 | 10 | 0 of 20 | 10 | 36 of 50 |
| 3 or 4 | 14 | 0 of 28 | 11 | 28 of 50 |
| 5 or 6 | 33 | 1 of 66 | 12 | 41 of 53 |
| 7 to 9 | 30 | 0 of 60 | 0 | none |
| 10 or more | 33 | 0 of 66 | 0 | none |

| Measure | Candidates | Development tasks |
| --- | ---: | ---: |
| Tasks whose request names no changed file | 89 of 120 | 0 of 33 |
| Obligations met, sum of all runs | 31 of 738 | 390 of 478 |

These counts include the test files that the reference solution changes.

**Why the names come first.** Each development task names one or more of its changed files, and 89 of 120 candidates name none.
A sentence with the names is also the smallest change of a task. It does not change the work, the starting folder or the check.

**Why there is no test of fewer files alone.** Candidates with 1 to 4 changed files delivered 0 of 48 runs. Development tasks with 5 or 6 changed files delivered 41 of 53.
So fewer files alone is a weak candidate, and its test would cost about 4 GPU hours more. Step 2 tests fewer files together with the names.

## Registration of the trial

### Runs

| Item | Value |
| --- | --- |
| Tasks | The 16 candidates of the [limit test](confirmation-split-token-use.md#runs-1): 8 medium and 8 long with one message |
| SHA-256 of the list of the 16 tasks, in the run order | `6fb29459c127ee4959929afb95db5527a2d532177220baea89be5558b984562a` |
| Runs | One run for each task and step, all with arm A |
| Seed | 1608001. No stored row of the development server had this seed on 2026-12-30 |
| Order | The order of the list: one long run and then one medium run |
| Step 1 | All 16 tasks |
| Step 2 | Only the tasks of a group that the rule below sends to step 2 |

No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task or variant goes to a rented machine.
The unchanged tasks get no new run. They have 48 stored runs, and none of them is delivered.

### Variants

A private script makes a changed copy of each task. The candidates themselves do not change.

1. **Names (step 1).** One sentence at the end of the request lists the path of each changed file, without the test files. Nothing else of the task changes.
2. **Names and half of the files (step 2).** The request is the same as in step 1, but the sentence lists only the files that are left.
   The starting folder already has the reference version of the other files.
   Only files that are not test files count. The files with the most changed lines are left to change: half of the files, rounded up. A tie goes by the path.

The sentence has this form: "The work changes or adds these files, test files not counted: `PATH`, `PATH`."

**A test file is never applied in advance.** It would show the model a part of the check.

| Median of a task | Medium, step 1 | Medium, step 2 | Long, step 1 | Long, step 2 |
| --- | ---: | ---: | ---: | ---: |
| Files left to change | 6.5 | 3.5 | 6.5 | 3.5 |
| Changed lines left | 108 | 86 | 172.5 | 136 |
| Obligations that the starting folder already meets | 0 | 0 | 0 | 0 |

These values do not count the test files.
In step 2, the starting folders already meet 2 of 21 obligations in the medium group and 5 of 33 in the long group.
Two medium tasks and three long tasks have such an obligation.
In step 1 the starting folders are those of the candidates. They meet none of the 21 and 33 obligations.

**Controls.** The check command of the harness (`scripts/eval/driver.py check`) passed for all 32 variant tasks before this registration.
The reference solution passes, and the starting folder and the wrong answer fail.
No task needed one more file left to change in step 2 to pass this check.

### Fixed settings

The settings are those of the [calibration](../confirmation-split.md#fixed-settings), also the limits.

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Limits of a medium run | 64 calls and 16,000 generated tokens |
| Limits of a long run | 120 calls and 25,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Script that makes the variants | SHA-256 `1e234816272442f9d22e2bf4525e344731b71cbca685b72211cc856a5e759032` |
| `suite.json` of step 1 | SHA-256 `7c5418427d9610509e20653a4e4ca4a8147dc7ad6ee5309ddb471b221a842cd5` |
| `suite.json` of step 2 | SHA-256 `59107a6aedb148ee268b6901e1540267f9b0489aba36d7ed0429fd32b520d879` |
| Booking script | SHA-256 `39943451162c70adb0e66cc9d6a10e39659dd4f65dc4ef49724c46767785b6e4` |
| Script that counts the results and applies the rule | SHA-256 `b206691695b5964e071ee941e009125120bdf6fc34f9eae31b57c0cf1cebe374` |

### Decision rule

The rule applies to the 8 medium tasks and to the 8 long tasks apart.

| Step | Delivered of 8 | Decision for the group |
| --- | --- | --- |
| 1 | 6 or more | Names are enough, but the tasks become too easy. The next part names about half of the files |
| 1 | 2 to 5 | Names are enough. The next part names all of the files |
| 1 | 0 or 1 | Names are not enough. The group gets step 2 |
| 2 | 2 or more | Names and fewer files together are enough. The next part uses both |
| 2 | 0 or 1 | Neither is enough. The next part replaces the candidates of the group with new tasks, whose property counts are inside the ranges of the development tasks |

**No result.** A step gives No result for a group when more than 1 of its 8 runs is not done and fewer than 2 are delivered.
After No result in step 1, the group gets step 2. After No result in step 2, the last line of the table applies.

- A run is done when the harness wrote its row. A run that the client ended with an error is done and not delivered, as in the calibration.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.

**The reason for the number 2.** The table gives the chance that 2 or more of 8 runs are delivered. It uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 2 or more of 8 |
| ---: | ---: |
| 1 % | 0.3 % |
| 5 % | 5.7 % |
| 25 % | 63 % |
| 40 % | 89 % |

### Measures

The page reports these measures for each step and group:

- The delivered runs, the unverified runs, the stop reasons and the obligations met at the end of the runs.
- The repeated reads, which are reads of a file that the same run read before.
- The generated tokens at the first change of a file, and the runs with no change. A change by a shell command does not count.
- The prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- The delivered runs for each GPU hour, and the GPU seconds for each 1,000 generated tokens. Both use the time in which the engine works on a call.

The 32 calibration runs of the same 16 tasks stand beside them. Their seeds are 1 and 2, so this comparison is a description. Only the delivered runs enter the rule.

### Stopping rule

- The cap is 5 GPU hours for each step and 10 GPU hours together, with the smoke run. It counts the time of the blocks on the card, from the start to the end of each block.
- `scripts/eval/round_budget.py` checks the forecast before each step and the hours that are left before each block.
  On an ALERT of this script, the trial continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No long run starts with less than 50 minutes left in the booking, and no medium run with less than 30 minutes left.
- After the first result, the trial gets no more tasks and no more seeds. There is no third step.
- The session reads no grade before the last run of the step ended.

One smoke run on a development task with the seed 99 checked the booking script before this registration. It has no score.
Its row has the harness commit, the images and the limits of this page. Its block used 135 seconds, and this time counts for the cap of step 1.
The forecast for step 1 is 3.87 GPU hours. It uses the calibration blocks that hold only medium runs or long runs with one message.

## Limits of the trial

- 8 runs for each group separate a very low rate from a useful rate. They do not measure the rate.
- Step 2 changes two properties together. It cannot show which one made the difference.
- Short tasks, session scripts, other limits and the ATLAS arms are not in the trial.

## Result of the trial

Added on 2026-12-31, after the last run. The registration is commit `f6fc7ccc` (2026-12-30, 20:46:12 UTC). The first scored run started at 20:49:16 UTC. No registered rule changed after it.

**No run is delivered in step 1 or in step 2.** All 32 runs are done, and none is unverified. After step 1, the rule gave step 2 to both groups.

The columns "Calibration" hold the 32 stored runs of the same 16 tasks. Those runs have the seeds 1 and 2, and the trial has another seed.
So a comparison with them is a description.

| Measure | Medium, calibration | Medium, step 1 | Medium, step 2 | Long, calibration | Long, step 1 | Long, step 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Runs | 16 | 8 | 8 | 16 | 8 | 8 |
| Delivered | 0 | 0 | 0 | 0 | 0 | 0 |
| Unverified | 0 | 0 | 0 | 3 | 0 | 0 |
| Stopped at the token limit | 15 | 8 | 8 | 13 | 7 | 8 |
| Stopped at the call limit | 1 | 0 | 0 | 0 | 0 | 0 |
| Ended by the client | 0 | 0 | 0 | 3 | 1 | 0 |
| Obligations met at the start | 0 of 42 | 0 of 21 | 2 of 21 | 0 of 66 | 0 of 33 | 5 of 33 |
| Obligations met at the end | 0 of 42 | 1 of 21 | 1 of 21 | 3 of 66 | 1 of 33 | 5 of 33 |
| File reads, median | 20 | 17.5 | 22.5 | 31.5 | 30.5 | 29.5 |
| Repeated reads, median | 11.5 | 9.5 | 12.5 | 18 | 17.5 | 15.5 |
| Generated tokens at the first change, median | 3,974 | 4,944.5 | 6,282 | 8,012 | 7,898 | 18,021 |
| Runs with no change of a file | 3 | 2 | 3 | 2 | 2 | 7 |
| Prompt tokens | 5,936,726 | 2,873,384 | 3,109,176 | 8,361,065 | 4,507,040 | 4,306,060 |
| Generated tokens | 253,612 | 128,000 | 128,000 | 392,699 | 198,060 | 200,000 |
| Model calls | 528 | 248 | 268 | 721 | 385 | 367 |
| GPU seconds | 6,519 | 3,204 | 3,194 | 9,725 | 4,942 | 4,941 |
| GPU hours | 1.81 | 0.89 | 0.89 | 2.70 | 1.37 | 1.37 |
| Wall-clock hours of the runs | 3.14 | 1.42 | 1.31 | 3.42 | 2.00 | 1.80 |
| Delivered runs for each GPU hour | 0 | 0 | 0 | 0 | 0 | 0 |
| GPU seconds for each 1,000 generated tokens | 25.7 | 25.0 | 25.0 | 24.8 | 25.0 | 24.7 |

The median of the first change uses only the runs with a change. In step 2 of the long group, it is the value of one run.

- **The names reached the model.** The first model request of each of the 32 runs has the sentence with the names.
  In step 2, one task has only one file left, so its sentence says "this file".
- **No run of step 2 met a new obligation.** All obligations met at the end were met by the starting folder. One medium run lost one of them.
- **Seven of the 8 long runs of step 2 changed no file.** A comparison of each last work folder with its starting folder gives the same count. The cause is not known.
- **Second grades.** Four runs of each step needed one. All 8 are valid, and none changed a result. One second grade of step 1 was not valid at first, and its repeat was.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 32 rows gives the same delivered runs.
- **GPU time.** The blocks used 3.63 hours for step 1, with the smoke run, and 3.26 hours for step 2. Together this is 6.90 hours of the cap of 10.
  No booking cut a run, and no run was repeated.

**Other work ran at the same time.** Test tasks of another work item used the processor and the disk of the server beside parts of both steps.
The wall-clock time and the GPU seconds can include their effect. The limits are calls and tokens, so this work took no part of a run's limit.
The disk writes were above the limit of the second-grade rule at 23:57:01 and 00:00:11 UTC in step 1, and at 00:47:24, 00:50:54 and 00:53:24 UTC in step 2.

## Decision

The last line of the registered rule applies to both groups: 0 of 8 runs are delivered in step 2.

| Group | Decision |
| --- | --- |
| Medium | Neither change is enough. New tasks replace the medium candidates |
| Long, one message | Neither change is enough. New tasks replace the long candidates with one message |
| Session scripts | The decision of the long group applies: new tasks. **This is not tested** |

**The ranges for the new tasks.** Each new task has all of its counts inside the range of its group. The ranges are those of the development tasks, as minimum to maximum, with the median in parentheses.
They were counted after the result, with the count script of the [limit test](confirmation-split-token-use.md#tasks). The changed files include the test files.

| Property | Medium (21 tasks) | Long, one message (12 tasks) | Session script (18 tasks) |
| --- | ---: | ---: | ---: |
| Files that the reference solution changes | 1 to 5 (3) | 3 to 6 (5) | 3 to 8 (5) |
| Of these, files that the request names | 1 to 4 (1) | 1 to 5 (3.5) | 3 to 6 (5) |
| Changed lines | 4 to 3,437 (70) | 27 to 172 (64.5) | 32 to 238 (56.5) |
| Characters of the starting files | 9,683 to 27,524 (19,803) | 49,538 to 63,670 (57,495.5) | 42,176 to 75,811 (56,311) |
| Obligations | 1 to 4 (4) | 3 to 5 (4) | 5 to 7 (5) |

One medium development task has 3,437 changed lines. The next highest value is 466, so new medium tasks use 466 as the maximum.

What the result shows, and what it does not show:

- **Shown.** For these 16 tasks, a sentence with the file names is not enough. The names together with about half of the files done are not enough.
- **Uncertain.** With 0 of 8, the 95 % interval of the delivery rate goes up to 37 % (exact binomial). A small effect of either change is possible.
- **Observed after the result.** All 16 tasks of step 2 are still outside the range of one property: their starting files have more characters.
  The values are 33,764 to 59,650 in the medium group and 95,859 to 112,805 in the long group.
  The trial did not change this property alone, so its effect is a hypothesis.
- **Not shown.** Counts inside the ranges can be not enough. One medium candidate of 60 is inside all ranges, and its 2 calibration runs are not delivered.
  The next calibration measures the new tasks.
- **No established cause.** The trial does not show why the runs fail. It does not show that the model cannot do these tasks.

## Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (3,003 files) | `915d0fb36702ca3e2730e5d555f595c6928d1dd2d0ed275959baa1e8b92a20ac` |
| The 16 rows of step 1 | `a06b289ca13ecc0bdcdd287d80629e74ef6cae25339a0a157fb9890b80a03fc6` |
| The 16 rows of step 2 | `56f9c50dc05896c18dd547cb0f65b19834716e06b04213cc887156ac3d323273` |
| Second grades of step 1 (5, with 1 not valid) | `8809d9939da7caf1817ca33e42200378b060f54390a3c3e5a193051b8126b9ac` |
| Second grades of step 2 (4) | `cddee55b4949c8eeef2556f17b7e23ca775b0b54817b36f94adec92935080e4e` |
| Counts of step 1 | `ec08a76f9180678b3c6ee8e113e3d92d8a0a1760968fc4681d05008a807773d3` |
| Counts of step 2 | `2221a93d5db3db5b1999658ae0cdd6bdd271bfba155cd66581de7cd75c9c77e7` |
| Ranges of the development tasks | `6f6c8d4a3dd0e0f9f66dfd85ee9215d998bbc46cc0e712c3f4d0d7102cda899a` |

No candidate, control, tag or stored row of an earlier round changed.
