# Level 1 against the bare engine on the stored runs

This page is an exploratory analysis of the 900 stored runs of the
[integrated round of the evidence chain](integrated-round-evidence-chain.md).
The registered outcome of that round stays "No difference", and the evidence chain stays off.
This page compares two arms that the round did not register as a comparison: `level1` against `bare`.

This page uses stored records only. No run is new.

## Rules

The rules, the [script](../../../scripts/research/level_1_against_bare.py) and its test were in one commit before the first full count.

### What the author knew before the rules

This analysis started after its main result was known. So it can find questions, but it cannot confirm an answer.
The author knew:

- the published totals of the three arms, their task groups and their loss classes;
- the counts of the [loss class page](evidence-chain-loss-classes.md);
- the published text about the four blocks of runs that held two seeds;
- the code of Level 1 at the commit of the round (`44469154`), and the forms of the log lines and of the records;
- the number of runs in each block, the start and end time of each block, and the size of each capture file;
- the number of calls with no tools in each run, and that exactly six runs of `bare` have an error text;
- the records of one task with seed 80 in both arms.

The plan of this work also gave these totals. No interval was known.

| Measure | `bare` | `level1` |
| --- | --- | --- |
| Seconds to generate text | 67,176 | 60,696 |
| Seconds to read prompts | 5,227 | 6,823 |
| Milliseconds for each generated token | 20.94 | 20.93 |
| Generated tokens | 3,208,308 | 2,900,197 |
| Replies that the output limit cut | 144 | 127 |
| Generated tokens in these replies | 492,033 | 401,442 |
| Runs that the token limit ended | 36 | 27 |

The author tested the script on the nine unscored test runs with seed 99. They are not in the 900 runs.

### Added after the first full count

The author read the output of the first full count, and then added these numbers to the script. No earlier number or rule changed.

- The row for the tasks that are not session scripts. The rules name this group, but the first script had no row for it.
- The long prompts that masking did not change. They are the control for the prompt tokens that the engine read.
- The runs with none of the three actions.
- The place of the first difference of a pair, with the function of the [loss class page](evidence-chain-loss-classes.md#the-first-difference-of-a-pair).
  After a second look, the author split it: the text of the client differs, or only the reply to an equal request.
- The cut replies directly after a cut reply, and the cut replies of calls with no tools.

### Arms and terms

- **`bare`**: the coding client uses the model engine directly.
- **`level1`**: the client uses the endpoint with its Level 1 mechanisms on. Level 1 is the base set of mechanisms of the endpoint.
- **`chain`**: Level 1 and the evidence chain.
- **Pair**: the two runs of one task with the same seed in two arms. Each comparison has 60 tasks and 300 pairs.
- **Delivered run**: a run whose final work passes the hidden check.
- **Error**: the harness or the grader has no result for the run.
- **Recovered pair**: `level1` delivers and `bare` does not. **Harmed pair**: `bare` delivers and `level1` does not.
- **Cut reply**: a reply that the output limit ended.

These actions of Level 1 are in the endpoint log:

- **Masking**: the endpoint shortens old tool results. It starts at 16,384 prompt tokens, or when the prompt is over its budget.
- **Return of cut reasoning**: the endpoint gives the model its reasoning from a cut reply again.
- **Form repair**: the endpoint asks the engine again when a reply is empty or when its tool call is not complete.
  The client does not see the first reply when the repair succeeds.
- **Title request**: the client asks for a title of the session. The endpoint permits 1,024 output tokens. `bare` permits 4,096.

### Measures

- **Delivery rate**: delivered runs divided by runs. Its difference is in percentage points.
- **GPU seconds**: the time of all model calls, as the harness measured it. Calls with no tools are included.
- **Delivered runs for each GPU hour**: delivered runs, times 3,600, divided by GPU seconds.
- **Wall time**: the time of the runs from start to end.
- **Median turn time**: the median over all turns of an arm.
  For the change with an interval, the measure is the sum over tasks of the median turn of each task.
- **Generation time and prompt reading time**: the times that the engine reports for each call.
  The rest is the GPU seconds without these two parts.
- **Change**: the value of the second arm divided by the value of the first arm, minus 1.

### Intervals and tests

- Each interval is a 95 % percentile bootstrap over the 60 tasks, with 10,000 draws and the random seed 1330.
- A draw takes 60 tasks with replacement. Each drawn task keeps both arms and all its seeds together.
- This is the form of the registered calculation. So the script must give the published interval of `chain` against `bare` again.
- The delivery difference also has the exact sign test over tasks, in both directions.
- For a task group, the draws take tasks of that group only.
  The difference between a group and the tasks outside it uses independent draws for the two sides.

This page examines many numbers. So no single interval and no single p-value is a proof, and there is no correction for their number.

### When a cause is established

A cause is established only when one of these is true:

1. The record shows that the program itself (not the model) made the difference.
2. A controlled comparison shows it: runs with and without only the named part.

No arm of the round has one part of Level 1 off. So rule 2 cannot be met here.
A comparison of runs with and without an action shows an association only.
An action occurs mostly in long or difficult runs, and that selection also changes the result.

### Check of the published totals

The script first compares the totals of `bare` and `level1` with the published totals. It stops when one differs.

The published count of prompt tokens that the engine read is not equal for the two arms.
It leaves out the 300 title requests of `bare` (173,495 tokens) and includes those of `level1`.
This page uses the equal count for `bare`: 4,591,197 tokens. The page of the round keeps its number.

### Check of the schedule

The registered order is: one seed after the other, then the tasks by identifier, then the three arms.
The first arm changes from triple to triple. A triple is the three runs of one task and one seed.
The script calculates the place of each run with its own code, not with the code of the registered calculation.
It compares this place with the stored start times. The start times have no parts of a second.
