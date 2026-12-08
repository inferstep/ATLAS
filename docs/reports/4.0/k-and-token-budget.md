# K and the token budget of the compiled prompt (experiment P0-4)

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
