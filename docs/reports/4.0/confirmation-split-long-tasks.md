# New long tasks for the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-31, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The confirmation split needs long tasks that the bare arm can deliver in some of its runs. A set that the bare arm never solves cannot show a gain or a loss of ATLAS.
This page covers the 60 long candidates with one message. It names the change, the trial of the new form and the counts of the tasks.

**Path.** New tasks replace the old candidates (path B of the approved plan).
The reason is [the decision for the long group](confirmation-split-task-properties.md#decision): "Neither change is enough. New tasks replace the long candidates with one message".
In step 2 of that trial, 0 of 8 long runs were delivered.

**Result.** The bare arm delivered 4 of the 8 runs of the trial, and the registered rule needed 2. So 60 new tasks replace the old candidates.
All [controls](#controls) passed for the 60 tasks. The delivery rate of the 60 tasks is not known before the next calibration.

## Terms

- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- An **old candidate** is one of the 60 long candidates with one message in the private tag `confirmation-candidates-v1`.
- A **new task** is a task that this work adds. The new tasks have the ids l101 to l160.
- A **development task** is one of the 12 long tasks with one message of the development split. All 12 are Python tasks.
- The **reference solution** is the stored correct solution of a task.
- The **starting folder** is the work folder that the model gets at the start of a run.
- A **test file** is a file in a folder `test`, `tests` or `testdata`, or a file whose name marks it as a test (`test_*`, `*_test.*` or `*.test.*`).
- A **changed code file** is a file that the reference solution changes or adds and that is not a test file.
- The **hidden check** is the test of a task that the model does not see. An **obligation** is one requirement that the hidden check tests.
- The **early fact** is a rule in a file of the starting folder. A solution needs it, and the request does not state it.
- A run is **delivered** when the hidden check passes on its work folder and the run is inside its limits.
- A run is **unverified** when the harness could not measure it, or when the check gave no verdict.

## Ranges for the new tasks

Each new task has all of its counts inside the range of the development tasks. The table gives the lowest, median and highest value.

| Property | Old candidates (60) | Development tasks (12) |
| --- | ---: | ---: |
| Characters of the request | 1,561 / 1,985 / 2,730 | 304 / 448 / 985 |
| Starting files | 28 / 42 / 69 | 22 / 32 / 46 |
| Characters of the largest starting file | 5,316 / 8,372 / 10,913 | 1,504 / 2,647 / 3,436 |
| Text to read, in tokens | 34,402 / 38,367 / 54,175 | 35,784 / 44,872.5 / 54,622 |
| Obligations | 3 / 4 / 5 | 3 / 4 / 5 |
| Changed code files | 2 / 7 / 14 | 3 / 5 / 6 |
| Changed code files that the request names | 0 / 0 / 3 | 1 / 3.5 / 5 |
| New code files | 0 / 0 / 3 | 1 / 2 / 3 |
| Changed lines of code | 77 / 198 / 594 | 27 / 64.5 / 172 |
| Characters of the existing code files to change | 1,351 / 12,094.5 / 26,269 | 0 / 702.5 / 2,588 |
| Test files in the starting folder | 3 / 9 / 19 | 0 / 1 / 2 |
| Test files that the reference solution changes | 0 / 4.5 / 17 | 0 / 0 / 0 |
| Characters of all starting files | 82,851 / 107,403 / 140,433 | 49,538 / 57,495.5 / 63,670 |

- **These counts were made after the results were known.** They are a description. They give no established cause of the failed runs.
- The last row is not in the approved plan of this work. The [property page](confirmation-split-task-properties.md#decision) asks for it, so the new tasks obey it too.
- Two separately written programs give the same values for both groups.
- No old candidate is inside all of the ranges.
- **The tasks also differ in kind.** In the development tasks, about 90 % of the characters of the starting folder are small data files.
  In the old candidates, most of the characters are code and documents. The new tasks follow the development tasks here too.
- All 12 development tasks are Python tasks. The new tasks use Python, Go and Node in equal parts, so the ranges have no evidence for Go and Node.

**Changed lines.** The median of the changed lines of all new tasks is at most 96.
No run solved two of the development tasks. They have 138 and 172 changed lines, and the others have 27 to 96. This limit is a precaution. The number of changed lines is not an established cause.

**Authors.** The authors got the ranges, one page of rules and the private author guide.
They did not read a development task, a stored run or a grade. No subject repeats a subject of the 200 candidates or of the 60 planned new tasks.

## Registration of the trial

The work is worth its cost only if the bare arm can solve tasks of the new form. So 8 tasks get a trial before anyone writes the other 52.

### Runs

| Item | Value |
| --- | --- |
| Tasks | The first 8 tasks: l101, l102 and l103 (Python), l104, l105 and l106 (Go), l107 and l108 (Node) |
| Runs | One run for each task, all with arm A |
| Seed | 1610001. No stored row of the development server had this seed on 2026-12-31 |
| Order | l101, l104, l107, l102, l105, l108, l103, l106. The languages alternate, so a cut block still has runs of each language |

No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task goes to a rented machine.

### Checks before the registration

All 8 tasks passed these checks in the grader image of the fixed settings.

| Check | Tasks that passed |
| --- | ---: |
| The reference solution passes | 8 of 8 |
| The untouched starting folder fails | 8 of 8 |
| A wrong answer misses exactly the obligation of the early fact | 8 of 8 |
| The reference solution with its whole numbers written with a decimal point passes | 8 of 8 |
| A copy whose programs never end fails inside the time limit of the check | 8 of 8 |
| `scripts/eval/driver.py check` of the harness commit accepts the suite of the 8 tasks | 8 of 8 |
| Blind control: another solver session, with only the request and the starting folder, delivers the task | 8 of 8 |
| Both count programs give the same values, and all counts are inside the ranges | 8 of 8 |

- Each blind solver was a new session in a new folder. No blind solver was an author.
- One blind solver reported a case that the documents of its task did not state, but its solution passed. One sentence in a document of that task was changed. The controls then ran again and passed. That task had no second blind control.
- The median of the changed lines of these 8 tasks is 96.5. The limit of 96 applies to the 60 tasks, so the other tasks must have fewer changed lines.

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
| `suite.json` of the 8 tasks | SHA-256 `2ea34253229379d3772bd0e8ccbb8a61334a994f57ba016cce3d7ba72d0f58ce` |
| Booking script | SHA-256 `f52367c5370b545497729ab5bb285d51bade0bf3e1f5c2d88f5baff912aac26c` |
| Script that counts the results and applies the rule | SHA-256 `fb478ad70b8063ccec114cb8e6e128327fc5a1b416f49d9c1741b59df2ae975c` |

### Decision rule

| Delivered of 8 | Decision |
| --- | --- |
| 2 or more | Write the other 52 tasks |
| 0 or 1 | Stop. Write no more tasks. The goal of this work is not reached |

**No result.** The trial gives No result when more than 1 of its 8 runs is not done and fewer than 2 are delivered. The decision is then also to stop.

- A run is done when the harness wrote its row. A run that the client ended with an error is done and not delivered, as in the calibration.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.
- No task changes, leaves or enters because of its own result in this trial. When the work goes on, the 8 tasks stay in the set. The next calibration runs them again with other seeds.
- When the trial stops the work, the 60 old candidates stay as they are.

**What the number 2 can show.** The table gives the chance that 2 or more of 8 runs are delivered. It uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 2 or more of 8 |
| ---: | ---: |
| 5 % | 5.7 % |
| 18 % | 44 % |
| 30 % | 74 % |
| 40 % | 89 % |

The medium and long groups together need a rate of about 18 %, so that the main set reaches its target.
At that rate, the trial gives "go on" in fewer than half of the cases. So the trial finds only a clear failure or a clear gain.

### Measures

The page reports the delivered and unverified runs, the stop reasons and the obligations met.
It reports the file reads, the generated tokens at the first change of a file and the runs with no change. A change by a shell command does not count.
It also reports the tokens, the model calls, the GPU seconds and the wall-clock time. Only the delivered runs and the runs that are not done enter the rule.

### Stopping rule

- The cap is 5 GPU hours, with the smoke run. It counts the time of the blocks on the card, from the start to the end of each block.
- `scripts/eval/round_budget.py` checks the forecast before the first scored run and the hours that are left before each block.
  On an ALERT of this script, the trial continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No run starts with less than 50 minutes left in the booking.
- After the first result, the trial gets no more tasks and no more seeds. There is no further trial.
- The session reads no grade before the last run ended.

Two smoke bookings on a development task with the seed 99 checked the booking script before this registration. They have no score, and their 270 seconds count toward the cap.

- The first booking checked the engine and started no run, because its reserve time was longer than the booking.
- The second booking wrote one row, with the fixed images, model and harness commit. The engine refused the last request of that run, because it was longer than the context limit. The client then ended with an error.
  The calibration has the same rule for this case: the run is done and not delivered.

The forecast before the registration is 1.93 GPU hours for the 8 runs, from the block time of the earlier long runs with a margin of 10 %.

### Amendment before the first scored run: an open control

The bare arm passed 72 of 99 stored runs on the medium development tasks and 1 of 106 stored runs on the old medium candidates.
These two groups of runs also had different harness commits and different machines. The images, the limits and the card model were the same.
So the harness commit or the machine can be a cause of the difference. No stored result excludes this.

Another work item runs a control: 12 medium development tasks with the harness commit and the machine of this trial. The control passes when 6 or more of its 12 runs pass.
On 2026-12-31, before the first scored run of this trial, the control is open. This page depends on it as follows:

- **The control passes:** the result of the trial counts as registered.
- **The control fails:** the result of the trial does not show that the new tasks are too hard or good enough. Nobody writes the other 52 tasks before the cause is known.
- The order of the control and the trial does not change this rule. The tasks, the seed, the settings and the decision rule of the trial do not change.

## Result of the trial

Added on 2026-12-31, after the last run. The registration is commit `564531c2` (2026-12-31, 05:27:02 UTC), and the amendment is commit `cf46230b` (06:56:47 UTC).
The first scored run started at 09:41:36 UTC. No registered rule changed after it.

**The control passed.** The [control of the harness](confirmation-split-harness-control.md#result) delivered 10 of its 12 runs, and its limit was 6. So the result of this trial counts as registered.

**The bare arm delivered 4 of the 8 runs.** All 8 runs are done, and none is unverified.

| Measure | 8 new tasks |
| --- | ---: |
| Runs | 8 |
| Delivered | 4 |
| Unverified | 0 |
| Ended by the client | 6 |
| Stopped at the token limit | 2 |
| Stopped at the call limit | 0 |
| Runs in which the client ended with an error | 0 |
| Obligations met | 19 of 29 |
| File reads, median | 12.5 |
| Repeated reads, median | 5 |
| Generated tokens at the first change, median | 7,908.5 |
| Runs with no change of a file | 0 |
| Prompt tokens | 2,410,404 |
| Generated tokens | 153,170 |
| Model calls | 241 |
| GPU seconds | 3,663 |
| GPU hours | 1.02 |
| Wall-clock hours of the runs | 1.27 |
| Delivered runs for each GPU hour | 3.93 |
| GPU seconds for each 1,000 generated tokens | 23.9 |

| Language | Delivered |
| --- | ---: |
| Python | 0 of 3 |
| Go | 2 of 3 |
| Node | 2 of 2 |

The table of the languages is a description only. Two or three runs for each language are too few for a comparison.

- **One delivered run stopped at the token limit.** Its last work folder passes the check. The calibration counts such a run as delivered too.
- **Second grades.** Two runs needed one, because the record of the disk writes ended before the end of the run. Both second grades are valid, and they changed no result.
  They ran after the decision, on 2026-12-31 at 14:00 UTC. Three delivered runs had a final grade before, so the two grades could not change the decision.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 8 rows gives the same delivered runs.
- **GPU time.** The two blocks used 4,239 and 461 seconds. With the smoke runs, this is 1.38 hours of the cap of 5. No booking cut a run, and no run was repeated.
  The first block had less than 50 minutes left after 7 runs. So the last run had its own block, as the stopping rule requires.
- **Disk writes.** The largest value in the records of the blocks is 23,540 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

## Decision

The first line of the registered rule applies, because 4 is 2 or more: **the other 52 tasks are written.** The 8 tasks of the trial stay in the set.

What the result shows, and what it does not show:

- **Shown.** The bare arm can deliver tasks of the new form inside the limits. A true delivery rate of 5 % gives 4 or more of 8 with a chance of 0.04 %.
- **Uncertain.** With 4 of 8, the 95 % interval of the delivery rate is 16 % to 84 % (exact binomial). The next calibration measures the rate on all 60 tasks.
- **Not tested.** The bare arm did not run on the other 52 tasks.
- **Observed.** The trial of the [new medium tasks](confirmation-split-medium-tasks.md#decision) used the same method with other ranges, and it delivered 1 of 12. So counts inside the ranges are not enough in each group.
- **No established cause.** The new tasks differ from the old candidates in many properties at the same time. The trial does not show which one matters.

## The 60 new tasks

Added on 2026-12-31, after the last check. The set has 20 Python tasks, 20 Go tasks and 20 Node tasks. Each task has one message.
The limits do not change: 120 calls and 25,000 generated tokens.

### Property counts

Each value is the lowest, median and highest value.

| Property | Old candidates (60) | New tasks (60) | Development tasks (12) |
| --- | ---: | ---: | ---: |
| Characters of the request | 1,561 / 1,985 / 2,730 | 633 / 824.5 / 933 | 304 / 448 / 985 |
| Starting files | 28 / 42 / 69 | 29 / 34 / 41 | 22 / 32 / 46 |
| Characters of the largest starting file | 5,316 / 8,372 / 10,913 | 1,552 / 1,934 / 3,346 | 1,504 / 2,647 / 3,436 |
| Text to read, in tokens | 34,402 / 38,367 / 54,175 | 37,752 / 48,421.5 / 53,259 | 35,784 / 44,872.5 / 54,622 |
| Obligations | 3 / 4 / 5 | 3 / 4 / 5 | 3 / 4 / 5 |
| Changed code files | 2 / 7 / 14 | 3 / 3 / 4 | 3 / 5 / 6 |
| Changed code files that the request names | 0 / 0 / 3 | 3 / 3 / 4 | 1 / 3.5 / 5 |
| New code files | 0 / 0 / 3 | 1 / 2 / 3 | 1 / 2 / 3 |
| Changed lines of code | 77 / 198 / 594 | 46 / 74 / 124 | 27 / 64.5 / 172 |
| Characters of the existing code files to change | 1,351 / 12,094.5 / 26,269 | 552 / 1,109.5 / 2,453 | 0 / 702.5 / 2,588 |
| Test files in the starting folder | 3 / 9 / 19 | 1 / 1 / 1 | 0 / 1 / 2 |
| Test files that the reference solution changes | 0 / 4.5 / 17 | 0 / 0 / 0 | 0 / 0 / 0 |
| Characters of all starting files | 82,851 / 107,403 / 140,433 | 50,779 / 54,346 / 59,459 | 49,538 / 57,495.5 / 63,670 |

- **These counts were made after the results of the old candidates were known.** They are a description and no established cause.
- **All 60 new tasks are inside all 13 ranges.** Two separately written programs give the same values.
- **Changed lines.** The median of the new tasks is 74, and the limit is 96. This limit is a precaution. It is not a cause.
- All 12 development tasks are Python tasks. So the ranges have no evidence for Go and Node.

### Controls

All controls ran in the grader image of the [fixed settings](#fixed-settings), on the final files of each task.

| Check | Tasks that passed |
| --- | ---: |
| The reference solution passes | 60 of 60 |
| The untouched starting folder fails | 60 of 60 |
| A wrong answer misses exactly the obligation of the early fact | 60 of 60 |
| The reference solution with its whole numbers written with a decimal point passes | 56 of 56 |
| A copy whose programs never end fails inside the time limit of the check | 60 of 60 |
| `scripts/eval/driver.py check` of the harness commit accepts a temporary suite of the 60 tasks | 60 of 60 |
| Blind control: another solver session, with only the request and the starting folder, delivers the task | 60 of 60 |

- The other 4 tasks have no control with a decimal point. Each one records the reason: a document of the task sets the written form of the numbers.
- **The blind control** had one new solver session and one new folder for each task. No solver was an author, and no result failed. The solvers use a larger model than the bare arm, so this control tests the task and not its difficulty.
- One task changed after its blind control, as the [registration](#checks-before-the-registration) tells. The other 59 tasks are the same as the copies that the solvers got.
- **Review.** Another agent read each of the 52 later tasks with its check before the blind control. The reviews led to repairs in 23 of the 52, mostly in the hidden checks.
- Each starting file has fewer than 4,096 tokens. The text to read is 34,000 to 65,000 tokens in each task.
- The authors of the 52 tasks got no result of a run. No task changed, left or entered because of a result of the trial.

### What the next part must add

The private branch does not change a shared file. The next part of [#1103](https://github.com/inferstep/ATLAS/issues/1103) joins the groups, and it must do these steps:

1. Write the shared list of the private branch again with its tool. The 60 old long candidates with one message leave the list, and l101 to l160 enter it.
2. Add the 13 ranges for new long tasks to the shared author guide.
3. Change the counts of the long group on the [pool page](../confirmation-split.md): the form, the text to read, the early facts, the controls and the blind control.
4. Give the next calibration other seeds than 1610001, also for the 8 tasks of the trial.
5. Compare the subjects of all groups again. Two of the 8 trial tasks are near the subjects of two tasks of the [medium trial](confirmation-split-medium-tasks.md). Those two are not in the pool of 200 candidates.

## Private records

The records stay private, because they hold the text of the tasks.

| Record | Value |
| --- | --- |
| Private commit on the branch `confirmation-long-v2`, from the commit of the tag `confirmation-candidates-v1` | `fa1e4f977a1bc3283281ac6efafb178946a83dac` |
| Manifest with the SHA-256 of each file of the 60 tasks and their extra controls (2,794 files) | SHA-256 `f1130f34abad782505566d70f7d2a8994f8069f2b34dca46b7fe84d1361619b1` |
| The 8 rows of the trial | SHA-256 `f7dfedefe046a9e8fd0f30c0df96a25dcf0cdbd456b33993623a049f7a543194` |
| Second grades of the trial (2) | SHA-256 `601dae5404d8470f45b93d65b25666c0323c2d62167a3e0632ef1badcf3a667f` |
| Counts of the trial | SHA-256 `307f33e776f4402432e1557592f7e5070d497b3d1d7f7ee3574710aa9e0669a5` |

The old tag did not move, and no new tag exists. The 60 old candidates stay in the old tag. No stored row of an earlier round changed.
