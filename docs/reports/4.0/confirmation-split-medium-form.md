# The last trial of the form of the medium tasks of the confirmation split

Registered on 2026-12-31, before the first scored run of the trial.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The confirmation split needs medium tasks that the bare arm delivers in some of the runs.
The trial of the [first 12 new medium tasks](confirmation-split-medium-tasks.md) delivered 1 of 12 runs. [Two single changes](confirmation-split-medium-changes.md) of these tasks delivered 0 of 6 runs each.
Both pages keep their registered text and their results.
This page registers one trial of 12 more medium tasks. They have the form of the new long tasks of the split, whose trial delivered 4 of 8 runs.
The question: does the bare arm deliver 3 or more of the 12 runs? This is the last trial of a form of the medium tasks.
[The result](#result), added after the last run: the bare arm delivered 8 of 12 runs, and the form is confirmed.

The terms of the [first trial](confirmation-split-medium-tasks.md#terms) apply here: bare arm, development task, starting files, data files, reference solution, changed file, hidden check, obligation, delivered and unverified.
These terms are also used:

- The **main set** is the 160 tasks that the split selects from its candidates: 40 short tasks, 50 medium tasks, 50 long tasks and 20 session scripts. The calibration of the bare arm has 2 runs of each task, so this is 320 runs.
- The **registered target** is 64 to 192 delivered runs of the bare arm of 320, which is 20 % to 60 %.
- The **raw rate** of a group is the delivery rate of its tasks before the selection. In the medium and the long group, the selection removes up to 10 of 60 tasks: tasks with 2 of 2 delivered runs.
- A **rule document** is a starting file that is no code and no data file.

## Forecast before the trial

The forecast uses the stored results of each group. It was calculated two times, and the two calculations agree within their random differences.

| Group of the main set | Runs | Basis | Delivered runs in the forecast |
| --- | ---: | --- | ---: |
| Short tasks | 80 | Selected candidates | 20 |
| Session scripts | 40 | Trial with no delivered run | 0 |
| Long tasks | 100 | 4 of 8 runs of the new long tasks | 40 (80 % range 18 to 66) |
| Medium tasks | 100 | See the next table | 1 to 28 |

| Medium group | Median of the total | 80 % range | Chance of 64 or more |
| --- | ---: | ---: | ---: |
| The old candidates stay, about 1 of 100 delivered | 61 | 39 to 87 | 46 % |
| New tasks with a raw rate of 10 % | 67 | 45 to 94 | 57 % |
| New tasks with a raw rate of 25 % | 77 | 54 to 103 | 73 % |
| New tasks with a raw rate of 40 % | 88 | 65 to 116 | 92 % |

- No case comes near the upper limit of the target, 192.
- A raw rate of 25 % gives about 16 delivered runs of the 100 medium runs, because the selection removes easy tasks.
- **Assumptions.** The spread between tasks is that of the short candidates, for each group. The rate of the long tasks comes from 8 runs, with a Beta(0.5, 0.5) prior.
  The largest uncertainty is the long group. A second calculation with a larger spread between tasks changes the chance for 25 % from 73 % to 68 %.

### Cost of a medium group near zero

A medium group near zero also makes the comparison of the confirmation run weaker. The simulation compares the bare arm with ATLAS on the 160 tasks, with 3 runs of each task and arm.

| Medium group | Small gain: mean gain | Small gain: power | Larger gain: power |
| --- | ---: | ---: | ---: |
| Near zero | 5.0 points | 65 % | 94 % |
| Raw rate of 30 % | 7.1 points | 79 % | 99 % |

- **Power** is the chance that the confirmation run shows a gain when the gain is real.
- For the small gain, the chance to show a gain and to have a mean gain of 5 points or more rises from 51 % to 78 %.
- The power for the long tasks and the session scripts alone does not change with the medium group. It is about 40 % for the small gain and 74 % for the larger gain.
- **Assumptions.** The gain is equal for each task in log-odds: 0.45 for the small gain and 0.68 for the larger gain. The raw rate is 40 % for the short tasks, 50 % for the long tasks and 1 % for the session scripts.

## Comparison of the stored tasks

This comparison was made after the results of these runs were known. It is a description and no registered test, and it establishes no cause.
Each cell with three numbers gives the smallest, the median and the largest value.

| Property | Medium development tasks with a program | New long tasks | First 12 new medium tasks |
| --- | ---: | ---: | ---: |
| Tasks | 13 | 8 | 12 |
| Runs of the bare arm delivered | 42 of 59 | 4 of 8 | 1 of 12 |
| Test files in the starting folder | 1, 1 and 2 | 1, 1 and 1 | 0, 0 and 0 |
| Rule documents | 2, 2 and 2 | 2, 2 and 2 | 1, 1 and 1 |
| Characters of the documents together | 1,064, 1,599 and 2,328 | 2,279, 2,539 and 3,219 | 1,565, 2,194.5 and 2,780 |
| Different table formats in the data | 1, 1 and 2 | 1, 2 and 3 | 2, 3 and 5 |
| Characters of the existing code, without tests | 1,431, 2,047 and 3,243 | 1,774, 2,195 and 3,121 | 1,256, 3,364 and 3,921 |
| Characters of the existing code files that change | 472, 1,286 and 2,423 | 786, 975 and 2,451 | 0, 2,368.5 and 3,722 |
| Changed code files | 1, 3 and 4 | 3, 3 and 4 | 1, 2 and 4 |
| Changed code files that the request names | 0, 2 and 3 | 3, 3 and 4 | 1, 1.5 and 3 |
| Changed lines of code | 14, 33 and 56 | 51, 96.5 and 124 | 10, 32 and 65 |
| Tasks whose request speaks of other data folders | 0 of 13 | 4 of 8 | 12 of 12 |

The other 8 medium development tasks have only data files. The bare arm delivered 30 of their 40 runs.

- **Observed.** The new long tasks have starting tests, two short documents and few table formats. Their requests name each changed file. The first new medium tasks do not have this form.
- **Hypothesis.** Medium tasks with the form of the new long tasks have a higher delivery than the first new medium tasks.
- **Not shown.** The groups also differ in the size, the limits, the authors and the subjects. The development runs used another harness commit and another machine. No run shows that the size of the model is the cause.
- **Limit of the evidence.** Only 2 of the 4 delivered runs of the long tasks used fewer than 16,000 generated tokens, which is the limit of a medium run.

**The trial changes several properties together.** So its result does not tell which property helped, also when the form is confirmed.

## The 12 tasks

The tasks are on the private branch `confirmation-medium-v2` of the private task repository, at commit `0faf67fd8dc85fd946a080bbaa57d00fbbe28a51`.
The branch only got added files. No earlier task, list or tag changed. The new tasks have new task ids, and no stored row has one of them.
No subject repeats a subject of the pool or of the development tasks. There are 4 tasks for each of Python 3.13, Go 1.27 and Node 24, with 36 obligations together.

**How the tasks were made.** Four author agents wrote three tasks each. They got the authoring rules, the ranges below and one subject for each task. They got no other task, no stored run and no grade.
Another agent reviewed each task against the request, the documents and the check.

| Property | Lowest allowed | Highest allowed | Smallest | Median | Largest |
| --- | ---: | ---: | ---: | ---: | ---: |
| Characters of the request | 300 | 700 | 489 | 521 | 539 |
| Starting files | 12 | 20 | 13 | 15 | 16 |
| Data files | 7 | 14 | 9 | 10 | 12 |
| Characters of the largest starting file | 1,000 | 3,000 | 1,234 | 1,636 | 2,260 |
| Text to read, tokens | 8,500 | 18,200 | 12,366 | 13,590 | 16,061 |
| Share of data in the characters of the starting files | 70 % | 95 % | 74.1 % | 76.0 % | 81.2 % |
| Different table formats in the data | 1 | 2 | 1 | 1 | 2 |
| Characters of the existing code, without tests | 1,000 | 3,300 | 1,425 | 2,077.5 | 2,922 |
| Characters of the existing code files that change | 0 | 1,800 | 621 | 719.5 | 914 |
| Rule documents | 1 | 2 | 1 | 1 | 2 |
| Characters of the documents together | 800 | 2,400 | 1,380 | 1,521.5 | 1,740 |
| Test files in the starting folder | 1 | 1 | 1 | 1 | 1 |
| Changed code files, with new files | 2 | 3 | 2 | 2 | 2 |
| New code files | 1 | 1 | 1 | 1 | 1 |
| Changed lines of code | 14 | 60 | 35 | 40 | 50 |
| Obligations | 3 | 4 | 3 | 3 | 3 |

A test of the count script has one task inside the ranges and one task outside the ranges.
The first 12 new medium tasks had a second set of ranges. The 12 tasks of this page are also inside those ranges.

Each task also has these properties:

- The program takes the data folder as an argument. It works at the start, and it has no hidden fault.
- The request names each code file that changes or is new. It asks for no saved result file.
- The request and the documents state each rule. The hidden check has no demand of its own.
- The hidden check tests each obligation on the starting data and on one or more other small data folders.
- The test file passes on the starting folder and on the reference solution.

### Controls

All controls ran in the grading image of the calibration, before this registration.

| Control | Required result | Tasks |
| --- | --- | ---: |
| Reference solution | Pass | 12 of 12 |
| Wrong answer | Fail | 12 of 12 |
| Untouched starting files | Fail | 12 of 12 |
| The wrong answer misses exactly one obligation | Yes | 12 of 12 |
| One result line for each obligation | Yes | 12 of 12 |
| Reference solution with a decimal point | Pass | 9 of 9 |
| Copy of the reference solution whose programs never end | Fail, with no error of the check | 12 of 12 |
| Test file of the task, on the starting files and on the reference solution | Pass | 12 of 12 |

Three tasks have no control with a decimal point, because their rule document fixes the form of the numbers. The private branch has the reason for each one.
The check command of the harness (`scripts/eval/driver.py check`) also passed for the 12 tasks.

**Blind control.** A second solver got only the request and the starting files of each task. All 12 results passed in the grading image, and no task was changed because of a blind result.
The solvers were not the authors and not the reviewers. The review came before the blind control. It changed the checks of 4 tasks and one sentence in the document of a fifth task.

## Registration

### Runs

| Item | Value |
| --- | --- |
| Tasks | The 12 tasks: 4 Python, 4 Go and 4 Node |
| SHA-256 of the list of the 12 tasks, in the run order, with one task id in each line | `3864efc10f3ccbd6cccad82b607bc36ece6df9bc64318a26419dc2da2d0b9eba` |
| SHA-256 of the private `suite.json` | `0a4b5e336d89c44b2015cab1223eaba967922c4c029f5a7880e0beb38bf034e7` |
| SHA-256 of the run list, with the seed and the smallest time that the booking must have left | `4a1244de7af0e211efad693a6a022dce0afc836dc69645d22d5531b04c39b626` |
| Runs | One run for each task, all with arm A |
| Seed | 1609003. No stored row of the development server had this seed on 2026-12-31 |
| Order | The order of the list. It changes the language after each run: Python, Go, Node |

No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task goes to a rented machine.

### Fixed settings

The settings are those of the [first trial](confirmation-split-medium-tasks.md#fixed-settings).

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Limits of a run | 64 calls and 16,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Booking script | SHA-256 `0f2af3082e9973ff9e54bb5e357151f8c0926d2ad1c06baae553e2a92f73cbdd` |
| Script that counts the results and applies the rule | SHA-256 `8034be37597a02a5c74c03c49a2e528f6afbcbf46d2e4da91e94e5605e385948` |

### Decision rule

| Delivered of 12 | Decision |
| --- | --- |
| 0 to 2 | The form is not confirmed. No further form is written. The goal is not reached |
| 3 to 12 | The form is confirmed. Part 3b writes the other 48 tasks with the same ranges |

- A run that is not done counts as not delivered. The page tells it when this occurs. A run is done when the harness wrote its row.
- An unverified run also counts as not delivered.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.
- When the form is not confirmed, the old medium candidates stay, and a new plan decides the next step (Part 8, section 8.9).

**The reason for the number 3.** The main set needs a raw rate of about 25 % in the medium tasks. The table uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 3 or more of 12 |
| ---: | ---: |
| 4 % | 1 % |
| 10 % | 11 % |
| 25 % | 61 % |
| 40 % | 92 % |

After 3 of 12, the forecast gives a chance of 75 % that the main set has 64 or more delivered runs. The median of the total is then 78.
There is no upper rule, because no case of the forecast comes near 192.

### Measures

- The delivered runs, the unverified runs, the stop reasons and the obligations met. The delivered runs for each language are a description only.
- The generated tokens at the first change of a file. A change by a shell command does not count.
- The runs with a command after a change of a file.
- The prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- The delivered runs for each GPU hour, and the GPU seconds for each 1,000 generated tokens.
- The 95 % interval of the delivery rate (exact binomial), and the forecast with the result.

Only the delivered runs enter the rule. The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply where they concern a round with one arm.

### Stopping rule

- The cap is 2 hours of block time with the smoke run. Block time is the time from the start to the end of a booking on the card.
- `scripts/eval/round_budget.py` checks the forecast before the first scored run, and the time that is left before each block.
  On an ALERT of this script, the trial continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No run starts with less than 15 minutes left in the booking. The longest of the 12 runs of the first trial took 9 minutes.
- After the first result, the trial gets no more tasks and no more seeds. There is no second trial.
- No task is changed or removed because of its own result.
- The session reads no grade before the last run ended.

One smoke run on a development task with the seed 99 checked the booking script before this registration. It has no score.

## Limits of the trial

- 12 runs separate a very low rate from a useful rate. They do not measure the rate. At a true rate of 25 %, the form fails with a chance of 39 %.
- Several properties change together, and the subjects are new. A higher or lower delivery than in the first trial does not prove a cause.
- Each language has only 4 tasks.
- The authors, the reviewers and the blind solvers are sessions of agent tools of the same model family.
- Long tasks, session scripts, other limits and the ATLAS arms are not in the trial.

## Result

Added on 2026-12-31, after the last run. The registration is commit `afae0322` (2026-12-31, 14:58:14 UTC). The first scored run started at 15:01:51 UTC. No registered rule changed after it.

**The bare arm delivered 8 of the 12 runs.** All 12 runs are done, and none is unverified.

| Measure | Value |
| --- | ---: |
| Delivered | 8 of 12 |
| Unverified | 0 |
| Runs that are not done | 0 |
| 95 % interval of the delivery rate (exact binomial) | 35 % to 90 % |
| Obligations met | 26 of 36 |
| Ended by the client with no error | 8 |
| Stopped at the token limit | 4 |
| Ended by the client with an error | 0 |
| Generated tokens at the first change, median | 4,466 |
| Runs with no change of a file | 1 |
| Runs with a command after a change of a file | 11 |
| Prompt tokens | 2,199,132 |
| Generated tokens | 143,864 |
| Model calls | 229 |
| GPU seconds | 3,422 |
| Wall-clock hours of the runs | 1.14 |
| Delivered runs for each GPU hour | 8.42 |
| GPU seconds for each 1,000 generated tokens | 23.8 |

The median of the first change uses only the 11 runs with a change.

| Language | Delivered |
| --- | ---: |
| Python | 3 of 4 |
| Go | 2 of 4 |
| Node | 3 of 4 |

The table of the languages is a description only.

- **Delivered runs at the token limit.** Of the 8 delivered runs, 5 ended by the client, and 3 stopped at the token limit. The last work folder of these 3 runs passes the check. The calibration counts such a run as delivered too.
- **The 4 other runs.** In one run, the program stops with an error. In one run, the program does not build. In one run, the model changed no file with a file tool before the token limit. In one run, 2 of the 3 obligations are met.

### Checks of the result

- **Second grade.** One run needed a second grade by the rule of the calibration. The second grade is valid, and it did not change the check.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 12 rows gives the same delivered runs, the registered order, the registered seed and the registered `suite.json`.
- **GPU time.** The trial used one block of 4,250 seconds. With the smoke run of 152 seconds, this is 1.22 hours of the cap of 2 hours. The budget script gave no ALERT. No booking cut a run, and no run was repeated.
- **Disk writes.** The largest value in the record of the block is 13,952 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

## Decision

The second line of the rule applies: **the form is confirmed. Part 3b writes the other 48 tasks with the same ranges.** The goal of this part is reached.

What the result shows, and what it does not show:

- **Shown.** The bare arm delivers medium tasks of this form in some of the runs. The rule needed 3 of 12.
- **Uncertain.** The 95 % interval is 35 % to 90 %. So 12 runs do not give the rate of the 60 tasks.
- **No established cause.** The first 12 new medium tasks had 1 of 12 delivered runs. Several properties and all subjects changed together, so the difference does not tell which property helped.
- **Observed.** The first 12 new medium tasks had the same model, harness and limits. So these inputs do not explain the difference.

### Forecast with the result

The forecast has the same method as [before the trial](#forecast-before-the-trial), with 8 of 12 for the medium tasks.

| Quantity | Median | 80 % range |
| --- | ---: | ---: |
| Delivered runs of the 100 medium runs of the main set | 60 | 36 to 79 |
| Delivered runs of all 320 runs of the main set | 119 | 89 to 152 |

- The chance of 64 or more delivered runs is 99 %. The chance of more than 192 is below 1 %. The second calculation, with a larger spread between tasks, gives the same two values.
- The total still depends on the long group, whose rate comes from 8 runs.
- **A point for the calibration.** At a raw rate near 8 of 12, about half of the 60 medium tasks can have 2 of 2 delivered runs. The selection removes only 10 of them.
  So the main set can have many medium tasks that the bare arm nearly always delivers. Such tasks leave little room for a gain. No power was calculated for this case.

The medium group stays open in [#1103](https://github.com/inferstep/ATLAS/issues/1103) until the other 48 tasks exist and the calibration has measured all 60.

## Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (1,350 files) | `136c8fe21ce77f5e9a4bf9d49ba25e79e1ea241d71d8302255e17ccdaaec4b4d` |
| The 12 rows of the trial | `6f4101ad390af1e77d7bea90d8bbd755aae8dae52f86e4e9b8fcd397660ee133` |
| Second grades (1) | `9a6fdfa1acdeadbb59dc1af3b2811185dda3488715f3bd615195294e04d8a277` |
| Counts of the trial | `de951318c226a5c95972dcfc96db1ac23568031ea9e3208309d0d6a42dcfc318` |

No earlier task, tag or stored row of an earlier round changed.
