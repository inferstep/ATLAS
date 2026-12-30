# Which task property makes a confirmation task solvable

Registered on 2026-12-30, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The [limit test](confirmation-split-token-use.md) decided that the medium and long tasks of the confirmation split change, and that the limits stay.
This page answers the next question: which change of a task is enough for the bare arm to deliver some of the runs?
The answer guides the change of the medium tasks, the long tasks and the session scripts.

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
