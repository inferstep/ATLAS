# New long tasks for the confirmation split

Registered on 2026-12-31, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The confirmation split needs long tasks that the bare arm can deliver in some of its runs. A set that the bare arm never solves cannot show a gain or a loss of ATLAS.
This page covers the 60 long candidates with one message. It names the change, the trial of the new form and the counts of the tasks.

**Path.** New tasks replace the old candidates (path B of the approved plan).
The reason is [the decision for the long group](confirmation-split-task-properties.md#decision): "Neither change is enough. New tasks replace the long candidates with one message".
In step 2 of that trial, 0 of 8 long runs were delivered.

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
