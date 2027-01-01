# Two single changes of the medium tasks of the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-31, before the first scored run of the experiment.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The trial of the [12 new medium tasks](confirmation-split-medium-tasks.md) delivered 1 of 12 runs. That page keeps its registered text and its result.
This page registers a new experiment with two changed copies of each of the same 12 tasks.
The question: does one single change of the task give enough delivered runs of the bare arm?
The answer decides whether the medium tasks of the confirmation split are written with this change.

The terms of the [earlier page](confirmation-split-medium-tasks.md#terms) apply here: bare arm, development task, starting files, reference solution, hidden check, obligation, delivered and unverified.

## Reason for the two changes

This comparison was made after the results of these runs were known. It is a description and no registered test, and it establishes no cause.
The numbers were calculated again from the stored rows for this page.

| Medium tasks | Tasks | Runs of the bare arm | Runs delivered |
| --- | ---: | ---: | ---: |
| Development tasks with only data files as starting files | 8 | 40 | 30 |
| Development tasks with a program, a rule document and starting tests | 13 | 59 | 42 |
| New tasks: a program, a rule document and no starting tests | 12 | 12 | 1 |

- **Observed.** Each kind of development task gives the model something that the new tasks do not give.
  A task of the first kind asks for a result file, so the model must run its work. A task of the second kind has tests that the model can run.
- **Observed.** After a change of a file, 95 of the 99 development runs ran a command. Of the 12 runs of the new tasks, 5 did this.
- **Hypothesis.** The delivery is higher when the task makes the model run its own work, by a result file (change F) or by starting tests (change T).
- **Set-up.** The development runs used another harness commit and another machine. The [control of the harness](confirmation-split-harness-control.md) delivered 10 of 12 medium development tasks on the commit and the card of this page.
  So the set-up is not the main cause of the low delivery of the new tasks.
- **Not shown.** The groups also differ in the language and in the kind of the rules. No run shows that the size of the model is the cause.

## The two changes

Each of the 12 tasks has two copies. No copy has both changes.

| Copy | Change of the request | Change of the starting files |
| --- | --- | --- |
| Change F, the result file | One more sentence at the end. It asks the client to run the program for the data folder at the end, and to save the output in a named file in `out/` | None |
| Change T, the starting tests | One more sentence at the end. It gives the test command and asks the client to run the tests before the end | One test file and one small example folder |

- One task has two commands. Its sentence for change F names both commands and one file for each command.
- The hidden check, the obligations, the documents, the data files and the limits are the same as in the original task. A comparison of all files confirms this for the 24 copies.
- Each copy has a new task id. No stored row has one of these ids.
- The starting tests use only the standard test tool of the runtime: `unittest`, `go test` or `node --test`.
- Each test runs the program on the example folder and compares the output with the expected output.
- The example is new. It is no case of the hidden check, and none of its 182 rows is a row of the hidden check or of the given data.
- The example applies the main rules of the document. It does not have each special case of the hidden check.
- The author read the hidden checks of the tasks before the author wrote the examples. The author wrote the expected output from the document, and the reference solution gives the same output.

**The hidden check does not grade the added demand.** A run can be delivered with no result file, or with tests that it did not run.
This is correct for this experiment, because it compares the same check. A final task must grade each demand of its request.

### Controls

All controls ran in the grading image of the calibration, before this registration. The starting tests ran in the client image, because the model runs them there.

| Control | Required result | Copies |
| --- | --- | ---: |
| Reference solution | Pass | 24 of 24 |
| Wrong answer | Fail | 24 of 24 |
| Untouched starting files | Fail | 24 of 24 |
| Change F: reference solution with the result file in `out/` | Pass | 12 of 12 |
| Change T: starting tests on the reference solution | Pass | 12 of 12 |
| Change T: starting tests on the untouched starting files | Fail | 12 of 12 |

The starting tests also ran on the stored wrong answer of each task. They pass on 6 of the 12 wrong answers, so they do not show each fault that the hidden check finds.

**No new blind control ran.** The 12 original tasks passed their blind control. The copies only add information, and they change no rule, no data file and no check.

## Registration

### Runs

| Step | Tasks | Runs |
| --- | --- | --- |
| 1 | The first two task ids of each runtime: 6 tasks | One run with change F and one run with change T for each task: 12 runs |
| 2 | The other 6 tasks | One run for each task, with the change that step 1 selects: 6 runs |

| Item | Value |
| --- | --- |
| SHA-256 of the private `suite.json` of the 24 copies | `323ebcbd0d0e5f3aaf10cc93a0a14dc5605bc819aba55af99be50fbd3143ea8e` |
| SHA-256 of the private `suite.json` of the control with the result file | `584f1037b1aaa6738374f792c65816e4db194c524d801054cf1db9450308e090` |
| SHA-256 of the run list of step 1 | `ec6d8f2297f632e14e77f7b24c4ba81f04b5e653869ae511bb865c511859ac18` |
| SHA-256 of the run list of step 2, change F | `f78c955c24ababcf01a1e933e2a4ddad7c79ab0f4b36be892162e5bab19a932f` |
| SHA-256 of the run list of step 2, change T | `4389e58984ac97383acab449148c6ba6f1f41f9bc3b0ca231564ee2d427f9415` |
| Seed | 1609002. No stored row of the development server had this seed on 2026-12-31 |
| Order in step 1 | The two copies of a task run one after the other. The change that runs first alternates from task to task |

Each line of a run list has the task id, the seed and the smallest time in seconds that the booking must have left at the start of the run.
All runs use arm A. No ATLAS arm runs on these tasks. All runs use the card of the development server, and no task goes to a rented machine.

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
| Booking script | SHA-256 `a5fb4d90865c15e9fe54ce9dec06814b17674a78b4a708122d3a5bcbc7a236d3` |
| Script that counts the results and applies the rules | SHA-256 `d5b8c060f8cbe4c9af8ab228cb73fcd3f84815bc7d20a9cd62257f3956e427d6` |

### Decision rules

**Step 1.** The rule uses the delivered runs of 6 for each change.

| Result | Decision |
| --- | --- |
| Both changes have 0 or 1 | No change is confirmed. The experiment stops, and step 2 does not run |
| One change has 2 or more | This change goes to step 2 |
| Both changes have 2 or more | The change with more delivered runs goes to step 2. With an equal number, change F goes, because it is the smaller change |

**Step 2.** The rule uses the delivered runs of the 6 new runs.

| Delivered of 6 | Decision |
| --- | --- |
| 0 or 1 | The change is not confirmed. The experiment stops |
| 2 to 6 | The change is confirmed. The next part writes the medium tasks with the same property ranges and this change |

When the two steps together have 10 or more of 12 delivered runs for the confirmed change, the next part uses the upper half of the ranges.

- A run is done when the harness wrote its row. A run that is not done counts as not delivered. The page tells it when this occurs.
- An unverified run also counts as not delivered.
- The rules of the [calibration](../confirmation-split.md#result-of-a-run) for an unverified run, a repeat and a second grade apply without a change.

**The reason for the number 2.** The table uses the binomial distribution, with independent runs and one true rate.

| True delivery rate | Chance of 2 or more of 6 in one step | Chance of 2 or more of 6 in both steps |
| ---: | ---: | ---: |
| 1 of 12 | 8 % | Less than 1 % |
| 40 % | 77 % | 59 % |
| 50 % | 89 % | 79 % |
| 70 % | 99 % | 98 % |

### Measures

For each change and each step:

- The delivered runs, the unverified runs, the stop reasons and the obligations met.
- The generated tokens at the first change of a file. A change by a shell command does not count.
- The runs with a command after a change of a file.
- The runs that did the added sentence. For change F, each named file is in the work folder at the end and is not empty. For change T, a command of the run started the tests.
- The prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- The delivered runs for each GPU hour, and the GPU seconds for each 1,000 generated tokens.

The page puts the stored runs of the same original tasks beside these numbers. This is a description only, because the seed is different.
Only the delivered runs enter the rules. The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply where they concern a round with one arm.

### Stopping rule

- The cap is 2 hours of block time for step 1 with the smoke run, and 1 hour for step 2. Block time is the time from the start to the end of a booking on the card.
- `scripts/eval/round_budget.py` checks the forecast before the first scored run of each step, and the time that is left before each block.
  On an ALERT of this script, the step continues to its cap and no limit changes. A run with no row at the cap is not done.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- No run starts with less than 15 minutes left in the booking. The longest of the 12 runs of the first trial took 9 minutes.
- After the first result, the experiment gets no more tasks, no more seeds and no more changes. There is no second experiment.
- No copy is changed or removed because of its own result.
- The session reads no grade of a step before the last run of the step ended.

One smoke run on a development task with the seed 99 checked the booking script before this registration. It has no score.
Its row has the harness commit, the images and the limits of this page, and the run had no error. Its block used 194 seconds, and this time counts for the cap.
The forecast for step 1 is 1.57 hours. It uses the block of the first trial, 414 seconds for each run, with 10 % added.

## Limits of the experiment

- Two changes are tested against a stored result with another seed. So a difference from the unchanged tasks is a description, and it does not prove the cause.
- 6 runs separate a very low rate from a useful rate. They do not measure the rate.
- Two changes have two chances to pass step 1. With a true rate of 1 of 12 for both, the chance that one of them goes to step 2 is 16 %.
- Each language has only 2 tasks in each step.
- The author of the examples knew the hidden checks. An example of another author can help more or less.
- Long tasks, session scripts, other limits and the ATLAS arms are not in the experiment.

## Result of step 1

Added on 2026-12-31, after the last run. The registration is commit `e2d0d6cf` (2026-12-31, 11:00:21 UTC). The first scored run started at 12:20:12 UTC. No registered rule changed after it.

**The bare arm delivered 0 of 6 runs with change F and 0 of 6 runs with change T.** All 12 runs are done.

The last column shows the stored runs of the same 6 original tasks. It is a description only, because the seed is different: 1609001 there and 1609002 here.

| Measure | Change F | Change T | No change, stored runs |
| --- | ---: | ---: | ---: |
| Runs | 6 | 6 | 6 |
| Delivered | 0 | 0 | 0 |
| Unverified | 3 | 0 | 0 |
| Obligations met | 5 of 13 | 2 of 13 | 3 of 13 |
| Stopped at the token limit | 3 | 4 | 4 |
| Stopped at the call limit | 0 | 1 | 0 |
| Ended by the client with no error | 0 | 1 | 2 |
| Ended by the client with an error | 3 | 0 | 0 |
| Generated tokens at the first change, median | 5,803.5 | 9,072 | 6,912 |
| Runs with no change of a file | 0 | 2 | 1 |
| Runs with a command after a change of a file | 4 | 4 | 2 |
| Runs that did the added sentence | 4 | 2 | Not applicable |
| Prompt tokens | 875,822 | 2,459,787 | 1,227,329 |
| Generated tokens | 68,607 | 89,415 | 86,345 |
| Model calls | 98 | 214 | 125 |
| GPU seconds | 1,638 | 2,452 | 2,115 |
| Wall-clock hours of the runs | 0.54 | 0.83 | 0.69 |
| Delivered runs for each GPU hour | 0 | 0 | 0 |
| GPU seconds for each 1,000 generated tokens | 23.9 | 27.4 | 24.5 |

The median of the first change uses only the runs with a change.

### The three client errors

The harness records a stop reason for each run. For one of the three runs it is the end of the client, and for two it is an unknown token usage.

- **Cause of the errors.** In each of the three runs, the model read its complete saved result file back into the conversation. These tool results had 28,912 to 36,938 characters.
  In two runs, the next request had 36,019 and 36,228 tokens. The engine refused it, because the context has 32,768 tokens. In the third run, the prompt had 32,089 tokens, and the reply was cut.
- **No repeat.** The engine worked in all three runs. The registered rule counts such an end of the client as a result, so no run was repeated.
- **Effect on the decision.** The final files of one of the three runs pass the hidden check, and the files of the other two fail it. With this run as delivered, change F has 1 of 6, and the decision is the same.
- **Not known.** The page cannot tell whether the other two runs would have passed with more context.

### Checks of the result

- **Second grade.** One run with change F needed a second grade, because the record of the disk writes ended before the run. The second grade is valid, and it did not change the check.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 12 rows shows the same result: one row passes its check, and the client ended this run with an error.
- **GPU time.** Step 1 used one block of 5,074 seconds. With the smoke run, this is 1.46 hours of the cap of 2 hours. No booking cut a run.
- **Disk writes.** The largest value in the record of the block is 17,643 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

## Decision

The first line of the rule for step 1 applies: **no change is confirmed.** The experiment stops, and step 2 does not run. The goal of this part is not reached.
The medium tasks of the confirmation split are not written with change F or with change T. The copies stay private, and they are in no frozen selection.

What the result shows, and what it does not show:

- **Shown.** In these 6 tasks, neither single change gave the 2 delivered runs that the rule needs.
- **Uncertain.** With 0 of 6, the 95 % interval of the delivery rate is 0 % to 46 % (exact binomial). So the result does not prove that a change has no effect.
- **Observed.** With each change, 4 of 6 runs ran a command after a change of a file. In the stored runs without a change, 2 of 6 did this. These runs did not deliver more. The numbers are too small for a conclusion about the hypothesis.
- **Observed.** Only 2 of the 6 runs with change T started the tests, although the request gave the command. So the result says little about runs that use the tests.
- **Observed.** Of the 12 runs, 7 stopped at the token limit, and 1 stopped at the call limit.
- **Side effect of change F.** A saved result file can be too large for the context when the model reads it back. A later task that asks for a result file needs a small file.
- **No established cause.** The experiment does not show why the new tasks have a low delivery. It does not show that the model cannot do them.

### What comes next

One hypothesis is next, and no run for it started: **the demand that the program also works for other folders lowers the delivery.** Each new task has this demand, and the hidden check tests it with other data.
A test of this hypothesis needs its own registration. The medium group of the confirmation split stays open in [#1103](https://github.com/inferstep/ATLAS/issues/1103).

## Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (1,048 files) | `f1687d4d1ea0be437233b70844295363fb33451b70b4fbb7449787ab87f33cda` |
| The 12 rows of step 1 | `7a4c9518695ca1a9901854d4f35482002231d34a3605a7e1de227bd95244f29a` |
| Second grades (1) | `0a3b267e3b1ba9f1e77dcd95e3b77f2c0d3a0120e9887e85b6881378e886610b` |
| Counts of step 1 | `37250a09fa7c9c2d5783fc2279c2c429a662648410754a0ed0fb2ee86f31e5eb` |
| Counts before each client error | `5034d5fabaf6d3802216f83736b4addb09ebbfc69ed3222943d47d1394f01c6c` |
| Origin of the large tool results | `2162e9045a67c08d398ae5147c24e464dfc13f35204e1e564eedd2affd6060fd` |

No original task, private branch, tag or stored row of an earlier round changed.
