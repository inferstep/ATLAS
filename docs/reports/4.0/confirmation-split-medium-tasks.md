# New medium tasks for the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-31, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The [task property trial](confirmation-split-task-properties.md) decided that new tasks replace the medium candidates of the confirmation split.
This page describes 12 new medium tasks and a trial of their form.
The question: does the bare arm deliver some of the runs when each task has its properties inside the ranges of the development tasks?
The answer decides whether the other 48 medium tasks get the same form.

## Terms

- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- A **candidate** is a task of the confirmation pool. A **development task** is a task of the development split.
- The **starting files** are the files of the work folder that the model gets at the start of a run.
- **Data files** are the starting files with the endings `.csv`, `.json`, `.jsonl`, `.tsv` and `.log`, and the file `go.mod`. All other starting files are **code and documents**.
- The **text to read** is the number of tokens in the starting files that the work needs.
- The **reference solution** is the stored correct solution of a task. A **changed file** is a file that it changes or adds.
- The **hidden check** is the test of a task that the model does not see. An **obligation** is one requirement that the hidden check tests.
- A run is **delivered** when the hidden check passes on its work folder and the run is inside its limits.
- A run is **unverified** when the harness could not measure it, or when the check gave no verdict.
- The client **shortens the conversation** when the text reaches the limit of the context: it replaces old messages with a summary.
  The count takes each model request whose prompt is more than 3,000 tokens smaller than the prompt before it.

## Path from the earlier trial

The task property trial had 8 medium candidates. In step 1, the request named the changed files. In step 2, about half of the work was also done.

| Step | Medium runs delivered |
| --- | ---: |
| 1 | 0 of 8 |
| 2 | 0 of 8 |

The registered rule of that trial gives this decision for 0 or 1 of 8 in step 2: new tasks replace the medium candidates.

## Comparison of the stored medium runs

This comparison was made after the results of these runs were known. It is a description and no registered test, and it establishes no cause.
The numbers were calculated again from the stored rows for this page. The two pools have different tasks, seeds and harness commits.

| Measure | Candidates | Development tasks |
| --- | ---: | ---: |
| Tasks | 60 | 21 |
| Tasks in Python, Go and Node | 20, 20 and 20 | 21, 0 and 0 |
| Runs of the bare arm | 120 | 99 |
| Runs delivered | 1 | 72 |
| Obligations met, sum of all runs | 12 of 234 | 219 of 268 |
| Runs in which the client shortened the conversation before the first change | 82 | 2 |
| Runs with no change of a file | 18 | 0 |
| Generated tokens at the first change, median | 5,892 | 2,650 |

| Property of a task: smallest, median and largest value | Candidates | Development tasks |
| --- | ---: | ---: |
| Characters of code and documents | 14,703, 35,786 and 58,121 | 0, 3,856 and 5,881 |
| Characters of data files | 0, 1,967.5 and 30,206 | 9,683, 15,912 and 24,798 |
| Characters of all starting files | 24,534, 40,456 and 61,080 | 9,683, 19,803 and 27,524 |
| Characters of the request | 751, 1,371 and 2,077 | 270, 371 and 587 |
| Text to read, tokens | 9,610, 13,412 and 26,319 | 9,276, 11,531 and 18,162 |

A change by a shell command does not count as a change here. The median of the first change uses only the runs with a change.

- **Observed.** The text to read is almost equal in the two pools, but its kind is not.
  The ranges for code and documents do not overlap: the smallest candidate has more than twice the text of the largest development task.
- **Hypothesis.** Much code and document text makes the client shorten the conversation before the model changes a file. This page does not test this hypothesis alone.
- **Not shown.** No run shows that the size of the model is the cause. The pools also differ in the language, the length of the request and the number of changed files.

**No fault of the harness or of the task package was found.** These checks support this statement:

- The first model request has the same size in all 219 runs: 8,581 tokens and 12 tools.
- The reference solution of each of the 60 candidates passed its hidden check in the same grading image. The wrong answer and the starting files failed.
- A second solver passed the blind control of the candidates with only the request and the starting files. [Blind control](../confirmation-split.md#blind-control)
- The client cut the text of a tool result in few cases in both pools: 8 of 2,974 results and 6 of 1,531 results.
- 3 of the 120 candidate runs and 2 of the 99 development runs ended with a fault that the harness recorded. The other runs have a verdict of the check.

These checks do not prove that no fault exists.

## The 12 new tasks

The tasks are on the private branch `confirmation-medium-v2` of the private task repository, at commit `5936147fc6d310e6f47a017293d7e7ea849991ad`.
This branch starts at the head of the branch of the candidates. No candidate changed, and the stored list of the candidates did not change.
The new tasks have new task ids. No subject repeats a subject of the pool or of the development tasks.

**How the tasks were made.** Four author agents wrote three tasks each. They got the authoring rules, the ranges below and one subject for each task. They got no development task.
The form and the hidden check of one candidate showed them the form of a task.
The text to read comes mostly from data files that the program reads.

| Property | Required range | Smallest | Median | Largest |
| --- | --- | ---: | ---: | ---: |
| Characters of code and documents | at most 5,881 | 3,916 | 5,702.5 | 5,849 |
| Characters of data files | no range | 10,387 | 12,145.5 | 13,873 |
| Characters of all starting files | 9,683 to 27,524 | 15,420 | 17,703.5 | 18,665 |
| Text to read, tokens | 9,276 to 18,162 | 10,259 | 13,278.5 | 14,401 |
| Starting files | 5 to 19 | 8 | 10.5 | 13 |
| Characters of the largest starting file | at most 4,833 | 1,957 | 2,873.5 | 4,330 |
| Changed files | 1 to 5 | 1 | 2 | 4 |
| Changed files that the request names | at least 1 | 1 | 1.5 | 3 |
| Changed lines | 4 to 200 | 10 | 32 | 65 |
| Characters of the request | 270 to 587 | 434 | 477.5 | 564 |
| Obligations | 1 to 4 | 1 | 2 | 3 |

The required ranges are the ranges of the 21 medium development tasks, with one exception. The largest number of changed lines there is 3,437, and the limit of 200 is a choice.
The private audit tool checks these ranges. Its tests have one task inside all ranges and one task outside all ranges.

| Group | Tasks | Obligations |
| --- | ---: | ---: |
| Python 3.13 | 4 | 8 |
| Go 1.27 | 4 | 7 |
| Node 24 | 4 | 9 |

The tokens were counted with the tokenizer of the calibration. The current model file has the same tokenizer data as the file that the task forms name. Only its chat template differs.

### Controls

All controls ran in the grading image of the calibration. The check command of the harness (`scripts/eval/driver.py check`) also passed for the 12 tasks.

| Control | Required result | Tasks |
| --- | --- | ---: |
| Reference solution | Pass | 12 of 12 |
| Wrong answer | Fail | 12 of 12 |
| Untouched starting files | Fail | 12 of 12 |
| First line of the wrong-answer result names the missed obligation | Yes | 12 of 12 |
| One result line for each obligation | Yes | 12 of 12 |
| The wrong answer misses exactly one obligation, in a task with more than one | Yes | 8 of 8 |
| Reference solution with a decimal point | Pass | 8 of 8 |
| Copy of the reference solution whose programs never end | Fail, within the time limit of the check minus 10 seconds | 12 of 12 |

The other 4 tasks have no control with a decimal point. Each one records the reason: the language gives the number a whole-number type.

**Blind control.** A second solver got only the request and the starting files of each task. The grading image graded each result.
The last result of each of the 12 tasks passed on its final files. The 6 solver sessions were not the author sessions. They are of the same model family.

- One task has two results. The first one failed, and the cause was a fault of the solver.
  A rule document states the rule plainly, and the solver left the starting code wrong at this rule. A new solver got the same files and passed.
- One other task has two results, because its author made the data files smaller after the first result. Both results passed.
- No task was changed because of a blind result.

## Registration of the trial

### Runs

| Item | Value |
| --- | --- |
| Tasks | The 12 new tasks: 4 Python, 4 Go and 4 Node |
| SHA-256 of the list of the 12 tasks, in the run order, with one task id in each line | `97ecb2c321caa8864f29ec5b18b5f56f385b082634872a96c1466e5baacf7c48` |
| SHA-256 of the private `suite.json` | `ed559dcaf96e6576aa2c7a92199f143489685645b20994605e2f54b74626c00c` |
| Runs | One run for each task, all with arm A |
| Seed | 1609001. No stored row of the development server had this seed on 2026-12-31 |
| Order | The order of the list. It changes the language after each run: Python, Go, Node |

No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task goes to a rented machine.

### Fixed settings

The settings are those of the [calibration](../confirmation-split.md#fixed-settings), also the limits.

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Limits of a run | 64 calls and 16,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Booking script | SHA-256 `d9468e2ddc73fb4093aa3da66c96afb607a99e1aa84f5625acb87e5e26a04a28` |
| Script that counts the results and applies the rule | SHA-256 `d41e41462e374d27b8e23e1ad2cf0cdbe8b5485ab4a78a2534ef191b9952bca3` |

### Decision rule

| Delivered of 12 | Decision |
| --- | --- |
| 0 to 2 | The new form is not enough. No more tasks are written, and the goal of this part is not reached |
| 3 to 9 | The form is confirmed. The next part writes the other 48 tasks with the same ranges |
| 10 to 12 | The form is confirmed but easy. The next part uses the upper half of the ranges for code and documents, all starting files and changed files |

**No result.** More than 2 runs that are not done, together with fewer than 3 delivered runs, give No result. Then the first line of the table applies.

- A run is done when the harness wrote its row. A run that the client ended with an error is done and not delivered, as in the calibration.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.

**The reason for the number 3.** The table gives the chance that 3 or more of 12 runs are delivered. It uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 3 or more of 12 |
| ---: | ---: |
| 5 % | 2 % |
| 25 % | 61 % |
| 40 % | 92 % |

### Measures

- The delivered runs, the unverified runs, the stop reasons and the obligations met.
- The runs in which the client shortened the conversation before the first change, and the runs with no change of a file.
- The generated tokens at the first change of a file. A change by a shell command does not count.
- The prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- The delivered runs for each GPU hour, and the GPU seconds for each 1,000 generated tokens. Both use the time in which the engine works on a call.
- The delivered runs for each language. This is a description only.

Only the delivered runs and the runs that are done enter the rule.
The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply where they concern a round with one arm.
The rules that compare two arms or a switch do not apply: this trial has no ATLAS arm and no switch.

### Stopping rule

- The cap is 3.5 GPU hours with the smoke run. It counts the time of the blocks on the card, from the start to the end of each block.
- `scripts/eval/round_budget.py` checks the forecast before the first scored run and the hours that are left before each block.
  On an ALERT of this script, the trial continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No run starts with less than 30 minutes left in the booking.
- After the first result, the trial gets no more tasks and no more seeds. There is no second trial.
- No task is changed or removed because of its own result in the trial.
- The session reads no grade before the last run ended.

One smoke run on a development task with the seed 99 checked the booking script before this registration. It has no score.
Its row has the harness commit, the images and the limits of this page. Its block used 250 seconds, and this time counts for the cap.
The smoke run ended with an error of the client after 10 calls. One command of the model printed so much text that the next request had 32,859 tokens.
This is more than the context limit, so the engine refused the request and the client stopped.
The set-up has no known fault from this run, and a scored run that ends in this way counts as not delivered.
The forecast is 2.27 GPU hours. It uses the calibration blocks that hold only medium runs.

## Limits of the trial

- The trial changes several properties together: the code and document text, the data, the request, the names of files and the changed files. So its result does not name one cause.
- 12 runs separate a very low rate from a useful rate. They do not measure the rate.
- The new tasks have new authors and subjects. A difference from the candidates can also come from them.
- Long tasks, session scripts, other limits and the ATLAS arms are not in the trial.

## Result of the trial

Added on 2026-12-31, after the last run. The registration is commit `b368b41d` (2026-12-31, 05:26:02 UTC). The first scored run started at 05:27:25 UTC. No registered rule changed after it.

**The bare arm delivered 1 of the 12 runs.** All 12 runs are done, and none is unverified.

| Measure | 12 new tasks |
| --- | ---: |
| Runs | 12 |
| Delivered | 1 |
| Unverified | 0 |
| Stopped at the token limit | 8 |
| Stopped at the call limit | 0 |
| Ended by the client | 4 |
| Runs in which the client ended with an error | 0 |
| Obligations met | 7 of 24 |
| Runs in which the client shortened the conversation before the first change | 5 |
| Runs with no change of a file | 2 |
| Generated tokens at the first change, median | 7,567.5 |
| File reads, median | 8 |
| Repeated reads, median | 3 |
| Prompt tokens | 2,109,023 |
| Generated tokens | 173,840 |
| Model calls | 223 |
| GPU seconds | 4,151 |
| GPU hours | 1.15 |
| Wall-clock hours of the runs | 1.35 |
| Delivered runs for each GPU hour | 0.87 |
| GPU seconds for each 1,000 generated tokens | 23.9 |

The median of the first change uses only the 10 runs with a change.

| Language | Delivered |
| --- | ---: |
| Python | 1 of 4 |
| Go | 0 of 4 |
| Node | 0 of 4 |

The table of the languages is a description only. Four runs for each language are too few for a comparison.

- **All 7 obligations were met in the 4 runs that ended before a limit.** One of these runs is delivered. Each of the other 3 missed one obligation.
  The 8 runs that stopped at the token limit met no obligation.
- **Second grade.** One run needed a second grade, because the record of the disk writes ended 9 seconds before the end of the run. The second grade is valid, and it did not change the result.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 12 rows gives the same delivered runs.
- **Controls after the trial.** The private audit, with its hang check, ran again on the committed tasks after the last run. It passed for 12 of 12 tasks.
- **GPU time.** The trial used one block of 4,969 seconds. With the smoke run, this is 1.45 hours of the cap of 3.5. No booking cut a run, and no run was repeated.
- **Disk writes.** The largest value in the record of the block is 14,820 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

## Decision

The first line of the registered rule applies: **the new form is not enough.** No more tasks are written with these ranges, and the goal of this part is not reached.
The 12 tasks stay on their private branch. They are not in a frozen selection.

The next table puts the new tasks beside the stored runs of the [comparison](#comparison-of-the-stored-medium-runs). The three columns have different tasks and seeds, so it is a description and no test.

| Measure | Candidates | New tasks | Development tasks |
| --- | ---: | ---: | ---: |
| Runs | 120 | 12 | 99 |
| Delivered | 1 (0.8 %) | 1 (8 %) | 72 (73 %) |
| Obligations met | 12 of 234 (5 %) | 7 of 24 (29 %) | 219 of 268 (82 %) |
| Conversation shortened before the first change | 82 (68 %) | 5 (42 %) | 2 (2 %) |
| Runs with no change of a file | 18 (15 %) | 2 (17 %) | 0 |
| Generated tokens at the first change, median | 5,892 | 7,567.5 | 2,650 |

What the result shows, and what it does not show:

- **Shown.** For these 12 tasks, counts inside the ranges of the development tasks did not give enough delivered runs. So the ranges alone do not describe an easy task.
- **Uncertain.** With 1 of 12, the 95 % interval of the delivery rate is 0.2 % to 38 % (exact binomial). A rate of 25 % gives 2 or fewer delivered runs with a chance of 39 %.
  So the trial does not prove that the rate of this form is below the target of 20 % to 60 %.
- **Observed.** The first change of a file came late, and 8 of the 12 runs used all their tokens. In 5 of these 8 runs the first change came after 8,000 generated tokens, and 2 of them made no change.
  The largest prompt of each run was between 10,490 and 30,411 tokens.
- **Observed.** The new tasks are in the upper part of the range for code and documents. Their median is 5,702.5 characters, and the median of the development tasks is 3,856.
- **Not controlled: the harness and the machine.** The 99 development runs used a newer harness commit, `c4504a69`, on a rented machine. All candidate runs and this trial used `d3a20484` on the card of the development server.
  So the tasks and the set-up changed together. At `d3a20484`, one medium development task has stored runs: 5 runs with one seed, of which 3 passed and 2 ended with an error of the client.
  The difference between the two commits shows no change of the request body, the limits or the grading for the bare arm. That is a reading of the code and not a measurement.
- **Hypotheses.** The set-up, the language, the kind of the rules in the documents and the hidden checks can each have a part. No controlled comparison separates them.
- **No established cause.** The trial does not show why the runs fail. It does not show that the model cannot do these tasks.

### The new Python tasks beside the development tasks

All 21 medium development tasks are in Python. This description compares them with the 4 new Python tasks only. It was made after the result.

| Measure | New Python tasks | Development tasks |
| --- | ---: | ---: |
| Runs | 4 | 99 |
| Delivered | 1 | 72 |
| Obligations met | 3 of 8 | 219 of 268 |
| Stopped at the token limit | 2 | 18 |
| Conversation shortened before the first change | 2 | 2 |
| Generated tokens at the first change, median | 9,249.5 | 2,650 |

So the language alone does not explain the difference in this small sample.

**What a development task gives the model, and a new task does not.** The author agents got no development task, so these differences were not planned.

- 13 of the 21 development tasks have starting tests that the model can run. None of the 12 new tasks has one.
- The other 8 development tasks have only data files, with no starting program and no document. The request holds the complete rule. In each new task, the rules are in a document, and the model must correct or extend a program.
- The two kinds of development tasks have almost the same delivery: 42 of 59 runs with starting tests, and 30 of 40 runs with only data. So the starting tests alone do not explain the difference either.

### What comes next

The other 48 medium tasks do not start with these ranges. The medium group of the confirmation split stays open in [#1103](https://github.com/inferstep/ATLAS/issues/1103).
A control must come first: medium development tasks on the harness commit and the card of this trial. The registration of this trial permits no more seeds, so the control is separate work.
This page proposes no other form of tasks before that control has its result.

## Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (631 files) | `acec2ea854b5a501affe1f328699b8c486adeb7625e5c889d8abb72ca5168f60` |
| The 12 rows of the trial | `d7d65bfa54fd73cfcc6a9717830fd24fcf865d4023e89bdbfd702c1b16e16c91` |
| Second grades (1) | `d4401e5d1bd30aa248320f9fa300671f67e2ba2093694989dd1117d0bf69e0c7` |
| Counts of the trial | `4862ab1dab84dbb6d288f8f5d53263ab235b4c0668383cc99d5f15836365da52` |

No candidate, control, tag or stored row of an earlier round changed.
