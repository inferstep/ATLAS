# K and the token budget of the compiled prompt (experiment P0-4)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-09. Issue #1093. Part 8, section 8.8, row 0.5.
The development server ran each run on its graphics processing unit (GPU), an NVIDIA GeForce RTX 5060 Ti.
The GPU hours were at least 25.32 (91,166 seconds), in 18 bookings. The plan estimates about 20 GPU hours (Part 5, section 5.4).

**The chosen cell is cell 2: K 5 and a budget of 16,384 tokens.**
By the rule of part a, cells 1 and 4 (K 3) had higher repeated reads than cell 6, and cell 2 passed.
K 5 and 16,384 tokens are the start values of the model profile of the default model.
"Passes" means that the test showed no increase. It does not mean that there is no increase, and the test has little power.

## Registration

This section was written before the first booking that runs a task of this experiment.
It does not change after that booking. A correction of an error is a separate commit with its reason.

### a. Question and decision rule

The question comes from Part 5, section 5.4 (experiment P0-4).
How many recent steps must stay complete (K), and how large must the prompt budget be?
A step is one message of the model with the results of its tool calls.
The budget is the cap: arm C sends a compiled prompt to the engine only when the engine count of the prompt is below the cap.

The decision rule of Part 5, section 5.4 is: take the smallest K and the smallest budget
for which the repeated reads for each task are not higher than in the largest cell.
The six cells of part b are the full search. The build runs no seventh cell.

The test of "not higher":

1. The repeated reads of a cell for one task are the sum over the 2 seeds of that task.
2. For each of the cells 1 to 5, take the 16 differences, task by task: the repeated reads of the cell minus those of cell 6.
3. The test is the paired permutation test of Part 5, section 5.5. It changes the sign of each difference.
   It is one-sided, and its level is 0.10. A difference of zero does not change the result.
   The function is `sign_test` of `scripts/eval/phase0_compare.py`.
4. The question of the test is "is the cell above cell 6?".
   A cell has **higher** repeated reads when p is 0.10 or less. Each other cell **passes**.
   Cell 6 always passes.

The choice is the first cell that passes, in the order 1, 4, 2, 5, 3, 6.
This order is the smallest K first, then the smallest budget.

The K and the budget of the chosen cell become the start values of the model profile of the default model
(Part 3, sections 3.7 and 3.18; Part 3b, section 3b.7).

"Passes" means that the test showed no increase. It does not mean that there is no increase.
The test has little power when the runs have few repeated reads.

### b. Cells, prototype and settings

All six cells are arm C of the P0-5 round: the ledger and the compiled prompt, with the tool view `client`.
Only K and the budget change.

| Cell | K (recent steps kept word for word) | Budget (prompt tokens) |
|---|---:|---:|
| 1 | 3 | 16,384 |
| 2 | 5 | 16,384 |
| 3 | 10 | 16,384 |
| 4 | 3 | 24,576 |
| 5 | 5 | 24,576 |
| 6 | 10 | 24,576 |

Cell 6 is "the largest cell". Cell 1 has the values of the registered arm C of P0-5 and of variant 1 of P0-2.

The prototype revision adds two options to the endpoint: `--recent-steps` (K, default 3) and `--token-cap` (the budget, default 16,384).
Arm C keeps the latest K steps word for word, and sends a compiled prompt only when the engine count is below the cap.
The context error names the values of the options. Each endpoint record names K and the cap.
No other behavior changes.

| Item | Value |
|---|---|
| Commit | `f033476920b40cbda63189bf92dfe8583eb5752f`, on top of `08028f4328d1b47561ce8b91f5e12942db03a3fe` (P0-2) |
| Git bundle | `p0-4-649-f0334769.bundle`, range `fca6942c..f0334769` |
| Bundle SHA-256 | `13e23db843931938b4ca9b04ee6c2295f92c451693efaf5e5c61d2deb328a21f` |

The bundle stays in a folder with mode 700 on the development server. The prototype is not merged.

Before this registration, a new checkout from the bundle passed the 42 tests of the prototype: the 40 earlier tests and 2 new tests.
The new tests cover K 5 and the cap 24,576: a prompt of 16,384 or 24,575 tokens goes to the engine,
and a prompt that has 24,576 tokens after all cuts of the packet gets the context error with the values of the options in its text.
With the default options, the replay gave the 20 digests of the registered arm C (revision `c2204f0b`).

Each run uses arm C of `scripts/eval/phase0.py` with the settings of the P0-5 replacement round and of P0-2:

- The frozen suite, with the fingerprint `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde`.
- The driver commit `93ead40336da0cc290a1e0b064928ddecc4a8973`.
- The model, the engine flags and the two engine slots of that round.
- A window of 32,768 tokens and an output limit of 4,096 tokens.
- The pinned client image and the pinned grader image.
- The limits for each size group: medium 16 calls and 155,000 tokens, long 30 calls and 340,000 tokens.
- The tool view `client`.
- A new workspace and an empty engine cache for each run.

Each cell has its own private output folder.

### c. Tasks

The tasks are all 16 tasks of the medium and long groups of the frozen suite: 8 medium tasks and 8 long tasks.
The long group has the 4 session scripts and 4 other tasks. A session script is a task with three messages.
The short group is not in this experiment.

### d. Seeds

The seeds are 14 and 15.

The build read each run record in the private folders on the development server.
The runs on this suite used the seeds 9 to 13. The run records of all suites have the seeds 1 to 5 and 9 to 13.
No record has the seed 14 or 15.
The seeds 6 to 8 also have no record, but the P0-5 registration kept them for a repair round of that experiment.

### e. Order

For each task, in the order of the task ids:

1. Seed 14: cell 1, 2, 3, 4, 5, then 6.
2. Seed 15: cell 6, 5, 4, 3, 2, then 1.

The round has 192 runs: 32 for each cell. The six runs of one task and seed can be in two bookings.

### f. Measures

Each measure is for one cell and its 32 scored runs.
A run of an abandoned attempt is not in the comparison.

The tool calls of a run come from the work requests that the slot relay recorded:
the function `tool_calls` of `scripts/eval/phase0_compare.py` takes each completed call when its result first appears in a request.
The path of a call is normalized below the workspace folder.

- **Repeated reads of one file.** The function `repeated_reads`. A read of a path counts when the run read the same path before,
  with no edit or write of that path between the two reads. This is the measure of the decision rule.
- **Repeated identical calls.** The function `repeated_calls`: the calls after the first with the same tool name and the same arguments.
- **Delivered runs.** The runs with the status "ok" and the grade "pass", of 32.
  Each other run counts as undelivered, also an unverified run.
- **Median wall time.** The median of the wall time of the 32 runs, in seconds.

Only to describe the cells, not for the decision:

- **Median prompt tokens.** The median of the prompt tokens of the work requests, as the engine counts them.
  The source is the usage that the engine reported for each engine call that has tool definitions:
  the first call of a work request and each repair call.
- **Refused compiled requests.** The compiled prompts that the endpoint did not send because they were not below the cap of the cell:
  a work request that got the context error, and each repair that the endpoint did not send for that reason.

The tables give these measures for each cell, the test of part a for each of the cells 1 to 5,
and the delivered runs and the repeated reads of each cell for each size group.

### g. Fault rule

The fault rule is the rule of the P0-5 replacement round and of P0-2.

- The runner inspects each completed row before the next run.
  It checks the settings of part b, and the K and the cap of the cell in each endpoint record.
- A fault of the harness or of the grader stops the round. The build keeps the records and reports the fault.
  Then the round starts again with two new seeds for all six cells.
- Each other unverified run counts as undelivered and stays in the count.
- From the first booking, the runner recognizes two kinds of unverified runs by itself:
  1. The client stopped after two continuations at the output limit. The first reply and both continuations reached the output limit,
     each engine call had valid usage, and the grader completed.
  2. Arm C refused a request at the cap of the cell, before an engine call. Each request error is the context error,
     the endpoint record shows a count at or above the cap of the cell and no engine call, and the grader completed.
- The runner stops for a review by hand at each other unverified run or grading error.
  The review decides if the run shows a fault of the harness or of the grader.
- The build writes a review for each unverified run.
- The runner starts a run only when the booking has 30 minutes or more left.
  A run that the end of a booking cuts leaves no row. It runs again in the next booking and counts as a restart.

## Data

The private folder of the round on the development server has one output folder for each cell.
Each output folder holds the run records of `scripts/eval/phase0.py`, the records of the slot relay
and the records of the prototype endpoint. The repository omits the records because the development split is private.

Each cell has 32 scored runs from 32 attempts: 8 tasks of each size group with each of the 2 seeds.
Each run has the settings of part b: arm C, the driver commit `93ead403` with no local change,
a window of 32,768 tokens and an output limit of 4,096 tokens.
The runner found the K and the cap of the cell in each endpoint record.
The 192 runs ran in the order of part e. No attempt was abandoned, and no run started again.

A private manifest lists the SHA-256 of the 390 record files: the 6 run files, the 192 relay record files and the 192 endpoint record files.
The SHA-256 of the manifest is `d28f391e892839807266f754efebb92cdb87db4192f1474d89d336e17115a691`.

The prototype checks of part b were done before the registration: the 42 tests and the replay with the default options.

### Bookings

The script clock runs from the start to the end of the booking script.
The scheduler clock runs from the start to the end of the booking, by the records of the scheduler.
The table gives a lower bound (≥) where a record is missing:

- The replay check booking wrote no start file and no end file. Its script seconds run from its first file to its last file.
- The replay check booking and booking 2 have no start receipt of the scheduler. Their scheduler seconds start at the booking script.
- The scheduler deleted its records of the replay check booking and of bookings 1 to 3 during the round.
  Their scheduler times come from the scheduler output that the build read during the round.
  For bookings 2 and 3, the end is the time when the scheduler gave the GPU to the next booking.
  For booking 1, that time and the recorded end are the same.

| Booking | Scheduler identifier | Scored runs | Restarts | Script seconds | Scheduler seconds |
|---|---|---:|---:|---:|---:|
| Replay check | gpu-UH7GJT | 0 | 0 | ≥51 | ≥61 |
| 1 | gpu-JZUN6A | 19 | 0 | 5,541 | 5,561 |
| 2 | gpu-4UGMZH | 0 | 0 | 125 | ≥135 |
| 3 | gpu-7WEH3J | 14 | 0 | 5,538 | 5,557 |
| 4 | gpu-CW9TAN | 22 | 0 | 5,440 | 5,450 |
| 5 | gpu-VFKU4X | 18 | 0 | 5,402 | 5,421 |
| 6 | gpu-GZMW7X | 19 | 0 | 5,635 | 5,675 |
| 7 | gpu-T6AT2C | 10 | 0 | 5,591 | 5,655 |
| 8 | gpu-3AFDB6 | 11 | 0 | 5,460 | 5,520 |
| 9 | gpu-C28QZF | 9 | 0 | 5,580 | 5,650 |
| 10 | gpu-WJZQ3E | 7 | 0 | 5,823 | 5,861 |
| 11 | gpu-ARA89V | 7 | 0 | 5,453 | 5,520 |
| 12 | gpu-Z3YSKP | 11 | 0 | 6,090 | 6,115 |
| 13 | gpu-VJ6G6W | 9 | 0 | 5,830 | 5,871 |
| 14 | gpu-KSHQB7 | 9 | 0 | 5,511 | 5,550 |
| 15 | gpu-VPFB5X | 11 | 0 | 5,474 | 5,495 |
| 16 | gpu-8SY8KA | 8 | 0 | 5,535 | 5,574 |
| 17 | gpu-ZH3C5C | 8 | 0 | 6,463 | 6,495 |
| Total | | 192 | 0 | ≥90,542 | ≥91,166 |

The total is at least 25.15 GPU hours by the script clock and at least 25.32 GPU hours by the scheduler clock.
The plan estimates about 20 GPU hours (Part 5, section 5.4). The round used about 5.3 hours more, about 27 % more.
The estimate of this item was 24 to 30 GPU hours.

Booking 2 ended with an error after 125 seconds: the engine was still loading the model, and the script waited only 120 seconds for it.
No run started in booking 2. Bookings 1 and 3 to 16 ended when less than 30 minutes were left for the next run.
Booking 17 ended at the end of the round.

### Unverified runs

The runner inspected each completed run before the next run, by the fault rule of part g.
No run had a fault of the harness or of the grader, so the round did not start again with new seeds.
57 runs are unverified. Each has a written review, and each stays in the count as undelivered.
The runner recognized all 57 runs by itself. No run stopped the round for a review by hand.

| Cell | The client stopped after two continuations at the output limit | Arm C refused a request at the cap of the cell, before an engine call | Total |
|---|---:|---:|---:|
| 1 | 4 | 5 | 9 |
| 2 | 7 | 4 | 11 |
| 3 | 7 | 6 | 13 |
| 4 | 5 | 2 | 7 |
| 5 | 5 | 1 | 6 |
| 6 | 7 | 4 | 11 |
| Total | 35 | 22 | 57 |

In each of these runs, all engine calls had valid usage, and the grader completed.
Table 1 below counts refused compiled requests, not runs. One run can have more than one,
and a repair that the endpoint did not send also counts (part f).

## Decision and measurement

The numbers come from `scripts/research/k_and_token_budget.py`. The measures have the definitions of part f.

Table 1. The measures of each cell:

| Cell | K | Budget | Repeated reads | Repeated identical calls | Delivered runs | Median wall time (s) | Median prompt tokens | Refused compiled requests |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 16384 | 18 | 102 | 5 of 32 | 426.45 | 8930.5 | 7 |
| 2 | 5 | 16384 | 7 | 86 | 5 of 32 | 441.75 | 9097 | 4 |
| 3 | 10 | 16384 | 8 | 54 | 3 of 32 | 391.65 | 10024.5 | 10 |
| 4 | 3 | 24576 | 16 | 100 | 6 of 32 | 427.1 | 8944 | 4 |
| 5 | 5 | 24576 | 7 | 88 | 6 of 32 | 414.2 | 9169 | 2 |
| 6 | 10 | 24576 | 6 | 55 | 3 of 32 | 326.15 | 10006 | 8 |

Table 2. The test of part a against cell 6:

| Cell | K | Budget | Differences that are not zero | p | p (decimal) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 16384 | 8 | 5/128 | 0.039062 | higher |
| 2 | 5 | 16384 | 4 | 1/2 | 0.5 | passes |
| 3 | 10 | 16384 | 2 | 1/4 | 0.25 | passes |
| 4 | 3 | 24576 | 7 | 9/128 | 0.070312 | higher |
| 5 | 5 | 24576 | 4 | 1/2 | 0.5 | passes |

Table 3. The delivered runs and the repeated reads of each size group:

| Cell | Delivered runs, medium | Delivered runs, long | Repeated reads, medium | Repeated reads, long |
| --- | --- | --- | --- | --- |
| 1 | 4 of 16 | 1 of 16 | 4 | 14 |
| 2 | 3 of 16 | 2 of 16 | 1 | 6 |
| 3 | 3 of 16 | 0 of 16 | 1 | 7 |
| 4 | 4 of 16 | 2 of 16 | 3 | 13 |
| 5 | 4 of 16 | 2 of 16 | 1 | 6 |
| 6 | 3 of 16 | 0 of 16 | 1 | 5 |

### The decision

The rule of part a takes the first cell that passes, in the order 1, 4, 2, 5, 3, 6:

1. Cell 1 (K 3, budget 16,384): p is 5/128 (0.039). This is 0.10 or less, so cell 1 has **higher** repeated reads.
2. Cell 4 (K 3, budget 24,576): p is 9/128 (0.070). This is 0.10 or less, so cell 4 has **higher** repeated reads.
3. Cell 2 (K 5, budget 16,384): p is 1/2. Cell 2 **passes**.

The chosen cell is **cell 2: K 5 and a budget of 16,384 tokens**. The cells 5 and 3 also pass, but the rule does not need them.

"Passes" means that the test showed no increase against cell 6. It does not mean that there is no increase.
The test has little power when the runs have few repeated reads.
With n differences that are not zero, the smallest possible p is 1/2^n.
So a cell with 3 or fewer such differences cannot get "higher": 1/8 is 0.125.
Cell 3 had 2 such differences, so its test could not give "higher".
Cell 2 had 4 such differences. Its test gives "higher" only when all 4 are above zero (p is then 1/16, 0.0625).

### Consequences

- K 5 and the budget of 16,384 tokens are the start values of the model profile of the default model
  (Part 3, sections 3.7 and 3.18, question 2).
- The ledger and the compiled prompt stay gated by their own measurement in Phase 3,
  as the Gate G0 report says (`docs/reports/p0-5-first-round.md`). This result does not decide whether the product keeps them.
- The room numbers of the parts of the packet (Part 3b, section 3b.7) stay the start values of the replay,
  because the six cells test only K and the budget.

### Observations

These are observations. This report does not give their cause,
because the data of this round cannot separate the possible causes.

- The chosen cell did not deliver fewer runs than cell 6, and it did not have more refused compiled requests.
  Cell 2 delivered 5 runs of 32 and had 4 refused compiled requests. Cell 6 delivered 3 runs of 32 and had 8.
- The two cells with K 3 had the most repeated reads (18 and 16) and the most repeated identical calls (102 and 100).
- The two cells with K 10 had the fewest repeated identical calls (54 and 55). They delivered the fewest runs (3 of 32 each),
  no run of a long task, and they had the most refused compiled requests (10 and 8).
- The median prompt tokens rose with K: about 8,940 with K 3, about 9,100 to 9,170 with K 5 and about 10,000 with K 10.
  In each pair of cells with the same K, the budget changed the median by less than 100 tokens.
- In each cell, the long tasks had more than three quarters of the repeated reads.
- The long tasks delivered 0 to 2 runs of 16 in each cell. The medium tasks delivered 3 or 4 runs of 16.
- The delivered runs of the cells differ by 3 runs of 32 or less. This round cannot show if such a difference is larger than the noise between seeds.
- Cell 6 had the lowest median wall time: 326.15 s. The other cells had 391.65 s to 441.75 s.

## Limits

- The round has 16 tasks and 2 seeds: 32 runs for each cell.
- The result is for arm C with the client tool view, this client and this model only.
- The tasks are the development split. So the result is no release claim (Part 7, section 7.4).
- The count of repeated reads does not depend on the length of a run. A run that ends early has fewer chances to repeat a read.
- The test has little power with few repeated reads (see "The decision"). Cells 2, 3 and 5 had only 4, 2 and 4 differences that are not zero.
- The six cells are the full search (Part 5, section 5.4). No other value of K or of the budget was measured.
- The build changed the booking script two times during the round. Neither change changes a record or a grade.
  - After booking 2, the script waits up to 600 seconds for the engine, not 120 seconds.
  - After booking 3, the start receipt finds the booking by the command that the scheduler records.
    The start receipt of booking 3 was missing, so the build saved the scheduler start by hand during that booking.
- Some GPU seconds are lower bounds. Four bookings have scheduler times that the build read before the scheduler deleted its records (see "Bookings").
- The registration commit (2026-12-08, 18:06:30 UTC) came after the end of the replay check booking (18:05:59 UTC).
  It came before the start of booking 1 (18:09:23 UTC by the scheduler).
  The replay check sent recorded requests of the P0-5 round with the default options, and no task of this round.
  So no record of this round existed before the registration.

## How to run it again

Run these commands on the development server.
`ROUND` is the private folder of the round, and `CHECKOUT` is a checkout of the branch of this report.

```sh
cd "$ROUND"
sha256sum --check --quiet manifest.sha256 && sha256sum manifest.sha256
sha256sum bundle/p0-4-649-f0334769.bundle
python3 "$CHECKOUT/scripts/research/k_and_token_budget.py" --self-check
python3 "$CHECKOUT/scripts/research/k_and_token_budget.py" c1 c2 c3 c4 c5 c6
```

The first `sha256sum` prints the SHA-256 of the manifest of "Data". The second prints the bundle SHA-256 of part b.
The last command prints the three tables of "Decision and measurement" and the chosen cell.
