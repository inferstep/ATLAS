# Level 1 against the bare engine on the stored runs

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

This page is an exploratory analysis of the 900 stored runs of the
[integrated round of the evidence chain](integrated-round-evidence-chain.md).
The registered outcome of that round stays "No difference", and the evidence chain stays off.
This page compares two arms that the round did not register as a comparison: `level1` against `bare`.

This page uses stored records only. No run is new.

## Short answer

This section is exploratory. The page examines many numbers, so no single number here is a proof.

1. **Level 1 against bare.** `level1` has 10.50 delivered runs for each GPU hour, and `bare` has 9.40. The change is +11.7 %, with the interval +3.1 % to +21.6 %.
   The delivery rate alone shows no clear change: +2.7 points, with the interval -1.3 to +6.7.
2. **The reason.** `level1` generates 9.6 % fewer tokens at the same speed, so it uses fewer GPU seconds. That gives 63 % of the change, and more delivered runs give 37 %.
   The cause of the fewer tokens is not established.
   Masking makes the engine read more prompt text. This is an established cause, and it works against the advantage.
3. **Errors.** Without the six pairs with an error of `bare`, the change is still +10.9 % (+2.2 % to +21.0 %). The delivery rate then changes by +1.7 points (-2.4 to +5.8).
4. **Groups.** The change is positive in each of the nine groups. No group has a proven gain, and no two groups have a proven difference.
5. **The 45 repairs.** At most 6 recovered wrong work, and at most 1 caused a regression. The other 38 did not change the result of the hidden check.
6. **The schedule.** Four blocks had runs of two seeds. This does not affect the validity of the round.
7. **A dedicated comparison.** Not now. Register this measure as a secondary measure of the planned proof run, at no extra cost.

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

## Results: Level 1 against bare

This section is exploratory. The numbers come from the [output of the script](#output-of-the-script).
The other results sections use the same output. Some differences and sums are calculated from its values. Other sources have a link.

| Measure | `bare` | `level1` |
| --- | ---: | ---: |
| Runs | 300 | 300 |
| Delivered runs | 190 | 198 |
| Errors | 6 | 0 |
| GPU seconds | 72,740 | 67,864 |
| Delivered runs for each GPU hour | 9.40 | 10.50 |
| Wall time for each run, in seconds | 260.1 | 246.6 |
| Median turn time, in seconds | 4.373 | 4.441 |

| Change from `bare` to `level1` | Value | 95 % interval |
| --- | ---: | --- |
| Delivery rate, in percentage points | +2.7 | -1.3 to +6.7 |
| GPU seconds | -6.7 % | -10.8 % to -2.5 % |
| Delivered runs for each GPU hour | +11.7 % | +3.1 % to +21.6 % |
| Wall time | -5.2 % | -9.2 % to -1.1 % |
| Turn time, sum of the task medians | -13.4 % | -31.1 % to +4.9 % |
| Generated tokens | -9.6 % | -13.5 % to -5.4 % |

- **Delivery.** The interval includes zero. `level1` delivers more runs in 16 tasks, fewer in 10 and the same number in 34.
  The exact sign test over tasks gives p = 0.13 for "more" and p = 0.93 for "fewer".
- **Errors.** `bare` has six errors, in four tasks. `level1` has none.
- **Turn time.** The two measures do not have the same direction. The median over all turns is 1.6 % higher in `level1`.
  The sum of the task medians is 13.4 % lower, and its interval is wide and includes zero. So these records show no clear change.
- **GPU use.** The intervals of the GPU seconds and of the delivered runs for each GPU hour do not include zero.
  This is a reason for a new test. It is not a proof, because the author chose this comparison after its result was known.

| Seed | Delivered `bare` | Delivered `level1` | Change of the delivered runs for each GPU hour |
| --- | ---: | ---: | ---: |
| 80 | 36 | 40 | +23.7 % |
| 81 | 40 | 39 | +13.7 % |
| 82 | 39 | 39 | +2.8 % |
| 83 | 38 | 46 | +25.5 % |
| 84 | 37 | 34 | -5.2 % |

Four of the five seeds have a gain, and seed 84 has a loss.
With one task left out at a time, the change stays between +10.0 % and +13.2 %. So no single task makes the result.

`chain` contains Level 1. Against `bare`, `chain` has a change of +5.2 %, with the interval -5.3 % to +17.6 %.
It uses 0.6 % more GPU seconds than `bare`. So the arm with more mechanisms does not show the same clear direction.
This is one more reason for care with the 11.7 %.

## Results: the parts of the 11.7 %

This section is exploratory. It describes where the difference is. It does not prove why the difference exists.

### Two factors

| Factor | Value | Share on a log scale |
| --- | ---: | ---: |
| Delivered runs, 198 / 190 | 1.042 | 37 % |
| GPU seconds, 72,740 / 67,864 | 1.072 | 63 % |
| Product | 1.117 | 100 % |

So the larger part comes from fewer GPU seconds, not from more delivered runs.

### GPU seconds

| Part | `bare` | `level1` | Difference |
| --- | ---: | ---: | ---: |
| Seconds to generate text | 67,175.8 | 60,696.4 | -6,479.4 |
| Seconds to read prompts | 5,227.1 | 6,823.4 | +1,596.4 |
| Rest | 337.3 | 344.3 | +7.1 |
| GPU seconds | 72,740.1 | 67,864.2 | -4,875.9 |
| Milliseconds for each generated token | 20.938 | 20.928 | |

The engine generates text at the same speed in both arms. `level1` generates 9.6 % fewer tokens in almost the same number of calls (6,814 and 6,854).
It uses more time to read prompts, because masking makes the engine read more text again. This works against the gain.

| Requests with tools | Calls | Prompt tokens read for each call |
| --- | ---: | ---: |
| `bare`, 16,384 prompt tokens or more | 337 | 1,176 |
| `bare`, shorter prompts | 6,217 | 647 |
| `level1`, masking changed the request | 668 | 5,806 |
| `level1`, other shorter prompts | 5,841 | 612 |

In total, the engine read 4,591,197 prompt tokens for `bare` and 7,631,102 for `level1`.

### Where the fewer tokens are

`level1` has 308,111 fewer generated tokens.

| End of the reply | Calls `bare` | Calls `level1` | Generated tokens, `level1` - `bare` |
| --- | ---: | ---: | ---: |
| Tool call | 5,735 | 5,743 | -150,963 |
| Cut at the output limit, call with tools | 144 | 116 | -101,855 |
| Stop, call with tools | 674 | 651 | -55,229 |
| Call with no tools | 300 | 304 | -64 |

`level1` also has 11 title replies that ended at their limit of 1,024 tokens. Together with the 116 replies, these are the 127 cut replies of the plan.
The difference is not only in the cut replies. About half of it is in the replies with a tool call.

| Outcome in `bare` | Outcome in `level1` | Pairs | Generated tokens, `level1` - `bare` |
| --- | --- | ---: | ---: |
| delivered | delivered | 169 | -135,916 |
| delivered | false claim | 14 | -17,170 |
| delivered | limit on wrong work | 7 | +25,150 |
| false claim | delivered | 14 | -20,096 |
| false claim | false claim | 61 | -35,830 |
| false claim | limit on wrong work | 5 | +19,465 |
| limit on wrong work | delivered | 12 | -86,727 |
| limit on wrong work | false claim | 8 | -68,384 |
| limit on wrong work | limit on wrong work | 4 | 0 |
| error | any | 6 | +11,397 |

The [loss class page](evidence-chain-loss-classes.md) defines the classes. Two groups hold most of the difference:

- the 169 pairs that both arms deliver;
- the 20 pairs in which only `bare` ended at a limit. The token limit ended 36 runs of `bare` and 27 runs of `level1`.

By task, 44 tasks have fewer tokens (-379,930 together) and 16 have more (+71,819 together).
The five tasks with the largest decrease hold 118,371 tokens, 31 % of the decrease. So the difference is spread over many tasks.

### Actions of Level 1

| Pairs in which the `level1` run has | Client requests | Pairs | Delivered `bare` | Delivered `level1` | Generated tokens | GPU seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| masking | 664 | 139 | 72 | 77 | -3.1 % | +1.8 % |
| no masking | | 161 | 118 | 121 | -18.8 % | -18.7 % |
| return of cut reasoning | 49 | 41 | 22 | 23 | -4.6 % | -1.6 % |
| no return of cut reasoning | | 259 | 168 | 175 | -10.8 % | -7.8 % |
| form repair | 33 | 32 | 19 | 13 | +13.2 % | +17.1 % |
| no form repair | | 268 | 171 | 185 | -13.4 % | -10.7 % |
| one or more of the three | | 169 | 93 | 97 | -4.3 % | -0.1 % |
| none of the three | | 131 | 97 | 101 | -21.7 % | -21.6 % |

There are also 304 title requests, in all 300 runs.

**These rows show an association, not an effect. The selection effect is strong.** A `level1` run that stays short needs no masking and has no cut reply.
So the rows with no action select the short runs of `level1`, but they do not select the short runs of `bare`. This alone can make `level1` look faster there.
In the same way, a form repair occurs in runs that already have a problem.

### The first difference of a pair

| Place of the first difference | Pairs | Recovered | Harmed | GPU seconds, `level1` - `bare` |
| --- | ---: | ---: | ---: | ---: |
| Before each action, in the reply to an equal request | 239 | 26 | 14 | -3,361.5 |
| Before each action, in the text of the client | 41 | 2 | 5 | -1,020.1 |
| At an action, in the reply to an equal request | 16 | 1 | 2 | -494.6 |
| No difference in the common requests | 4 | 0 | 0 | +0.2 |

Here an action is masking, a return of cut reasoning or a form repair. "Equal" is the text and the tool calls that the client sent.
This comparison does not include the returned reasoning, the slot number or the title request.
In 280 of the 300 pairs, the two runs became different before the first action. In 10 pairs, they were different from the first request or its reply.
So these actions did not start most of the differences. They can still change what comes later.

### The two earlier Level 1 rounds

This section is exploratory. It was added on 2026-12-25, after all results were known. It uses published totals only.

| Round | Runs in each arm | Generated tokens, bare | Generated tokens, Level 1 | Change | Engine hours, bare | Engine hours, Level 1 | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Level 1 check](level-1-check-results.md#values-that-each-arm-used) | 72 | 594,676 | 620,410 | +4.3 % | 3.91 | 4.18 | +7.0 % |
| [Second round](level-1-second-round-results.md#values-that-each-arm-used) | 144 | 1,326,847 | 1,235,335 | -6.9 % | 8.21 | 7.86 | -4.3 % |
| This page | 300 | 3,208,308 | 2,900,197 | -9.6 % | 20.11 | 18.76 | -6.7 % |

"Engine time" is the prompt time plus the generation time that the engine reports.
In both earlier rounds, arm A is the bare engine and arm B is the endpoint at Level 1.
All totals include the title requests.

The direction is not the same in all rounds. The first round has more tokens and more engine time for Level 1.
The other two rounds have less. The cause is not established.

The settings differ between the rounds:

- **Tasks and seeds.** The first round has 24 tasks with the seeds 20 to 22.
  The second round has the same 24 tasks with the seeds 50 to 55.
  This page has 60 tasks with the seeds 80 to 84.
- **Limits of a run.** The two earlier rounds limit the total tokens (prompt and generated tokens).
  For example, a short task has 9 calls and 75,000 tokens.
  The round of this page limits the generated tokens and permits four times the calls
  ([the limits of a run](generated-token-budget.md#the-limits-of-a-run)).
- **Client image.** The image of the two earlier rounds has no ripgrep.
  The image of this page has it ([the client reconciliation page](client-test-evidence-reconciliation.md)).
- **Endpoint commit.** The endpoint commits are `129674e1`, `1db62c47` and `44469154`.
- **Engine slots.** In the first round, an agent request named no slot.
  In the second round, it named slot 0.
  In the round of this page, `SessionSlots` is also on, and each session keeps a slot of its own.
- **Other mechanisms.** `ReturnCutReasoning` is on only in the round of this page.
  The two earlier rounds made no form repair.
  This round has 33 client requests with a form repair.
- **Machine.** The first round ran on the development server.
  Each of the other two rounds ran on a rented machine.

The limits of a run and the client image also change the bare arm.
So the rows do not compare one setting. The rounds are not added together.

### Observations, hypotheses and established causes

**Observations.** The records show these facts:

1. `level1` uses fewer GPU seconds, because it generates fewer tokens. The speed for each token is equal.
2. The saving is in the pairs with none of the three actions. In the pairs with an action, the GPU seconds are almost equal (-0.1 %).
3. Most pairs become different before the first of the three actions.
4. `level1` has fewer cut replies, fewer cut replies directly after a cut reply (5 as the client sees them, and 25 in `bare`),
   and fewer runs that ended at the token limit.
5. `chain` contains Level 1. Its change against `bare` is +5.2 %, and its interval includes zero.
6. No single task makes the result, and one of the five seeds has a loss.

**Hypotheses.** Each one can explain a part of the difference. These records cannot separate them:

1. *Chance.* Two runs with the same seed can become different, and a long run costs much more than a short run.
   The interval of the task bootstrap includes this chance, but the comparison was chosen after its result was known.
2. *Small changes in each request.* The endpoint names an engine slot and removes the last newline of the returned reasoning.
   The page on the [known differences](endpoint-differences.md) has both as open for delivery.
   In an [earlier round](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16), the first different reply came directly after such a newline in 58 of 72 pairs.
3. *Return of cut reasoning and form repair.* They can stop a sequence of cut replies. The lower number of sequences agrees with this.
4. *Masking.* A shorter prompt can make later replies shorter or better. It can also hide text that the model needs.
5. *Selection.* The rows with and without an action are different sorts of runs.

**Established causes.** One, and it works against the advantage:

- Masking increases the time to read prompts. The program itself changes the earlier text of the prompt.
  The engine can use its stored prompt only up to the first changed token, so it must read the rest again.
  A request that masking changed reads 5,806 tokens. A long request of `bare` reads 1,176.

No cause is established for the fewer generated tokens, for the 8 more delivered runs or for the 11.7 %.
The round has no arm with one part of Level 1 off, so it cannot give one.

## Results: errors and correct code

This section is exploratory. It separates the six pairs with an error of `bare` from the other 294 pairs.

| Measure | Six pairs with an error | Other 294 pairs |
| --- | ---: | ---: |
| Tasks | 4 | 60 |
| Delivered `bare` | 0 | 190 |
| Delivered `level1` | 3 | 195 |
| Recovered pairs | 3 | 26 |
| Harmed pairs | 0 | 21 |
| GPU seconds `bare` | 2,184.6 | 70,555.6 |
| GPU seconds `level1` | 2,579.3 | 65,284.9 |

- **Delivery.** 3 of the 8 more delivered runs are in the six pairs. The other 5 are the balance of 26 recovered and 21 harmed pairs.
  Without the six pairs, the delivery rate changes by +1.7 points, with the interval -2.4 to +5.8. So these records show no clear gain in correct code.
- **GPU use.** Without the six pairs, the delivered runs for each GPU hour change by +10.9 %, with the interval +2.2 % to +21.0 %.
  The GPU seconds change by -7.5 % (-11.5 % to -3.2 %). So the errors do not explain the 11.7 %.

The [page of the round](integrated-round-evidence-chain.md#repeated-runs-and-client-exits) gives the reasons of the client for the six errors:

| Reason | Runs of `bare` |
| --- | ---: |
| Three cut replies in sequence | 4 |
| The summary of the session reached the output limit | 1 |
| The summary did not have the necessary form, after the engine refused a request that was too long | 1 |

**Does Level 1 prevent such an error?** This is a hypothesis.

| Longest sequence of cut replies that the client saw | Runs of `bare` | Runs of `level1` |
| --- | ---: | ---: |
| 0 | 219 | 226 |
| 1 | 62 | 70 |
| 2 | 13 | 3 |
| 3 or more | 6 | 1 |

`level1` had two or more cut replies in sequence in 4 runs, and `bare` in 19.
In 5 of the 6 pairs, the `level1` run has a return of cut reasoning or a form repair.
This agrees with a preventive effect. But no record shows what the same run does without this step.
A sequence of three does not always end in an error: 2 of the 6 such runs of `bare`, and the one of `level1`, have no error.

## Results: task groups

This section is exploratory. The groups overlap: each task is in one group of each comparison. A small group has a wide interval.
The change is the change of the delivered runs for each GPU hour from `bare` to `level1`.

| Group | Tasks | Delivered `bare` | Delivered `level1` | Change | 95 % interval |
| --- | ---: | ---: | ---: | ---: | --- |
| older tasks | 36 | 125 | 130 | +9.9 % | -1.0 % to +23.0 % |
| new tasks | 24 | 65 | 68 | +15.1 % | +2.8 % to +31.6 % |
| short | 8 | 38 | 38 | +3.0 % | -11.2 % to +19.9 % |
| medium | 21 | 70 | 74 | +15.8 % | +3.7 % to +32.1 % |
| long | 31 | 82 | 86 | +11.8 % | -2.3 % to +29.0 % |
| session scripts | 18 | 39 | 40 | +7.5 % | -14.1 % to +32.2 % |
| not session scripts | 42 | 151 | 158 | +14.1 % | +4.9 % to +25.1 % |
| with a meaningful starting test | 30 | 86 | 89 | +13.3 % | +2.6 % to +26.8 % |
| without a meaningful starting test | 30 | 104 | 109 | +9.8 % | -2.3 % to +24.6 % |

The change is positive in each group. But five of the nine intervals include zero, and this page examines many groups.
So no group has a proven gain. No two groups have a proven difference: each interval of the difference between a group and the tasks outside it includes zero.
For example, new tasks minus older tasks gives +5.2 points, with the interval -13.0 to +24.7.

## Results: the 45 replaced repairs

This section is exploratory. It cites the counts of the [loss class page](evidence-chain-loss-classes.md#actions-of-the-chain). It does not count them again.
In a replaced repair, the evidence chain put a repaired file change in the place of the change of the model.

| Hidden check before and after the repair | Repairs |
| --- | ---: |
| failed before, passed after | 6 |
| passed before, failed after | 1 |
| passed both times | 23 |
| failed both times | 15 |

So at most 6 repairs recovered wrong work, and at most 1 caused a regression. The other 38 did not change the result of the hidden check.
The state after a request also holds the other actions of that request. So 6 and 1 are upper limits for the effect of the repair itself, and "recovered" is not a proven effect.
Only `chain` has these repairs. `bare` and `level1` have none, so they do not explain the 11.7 %.

## Results: the schedule

This section is exploratory, but its answer about validity rests on complete counts.

**The deviation does not affect the validity of the round. The check found no effect.**

- **Rule.** The [fixed settings](integrated-round-evidence-chain.md#fixed-settings) say: "A block of runs has at most one seed."
- **Reason for the rule.** Each block has a new V3 capture file. V3 is the service that repairs a file change. The rule keeps one file under its limit of 64 MiB.
- **Cause of the deviation.** The program that started the runs ended a block for the time only, not at a change of the seed. The page of the round gives this cause.

| Block | Runs | Seeds |
| --- | ---: | --- |
| 1 | 78 | 80 |
| 2 | 72 | 80 |
| **3** | 87 | 30 runs of 80, 57 runs of 81 |
| 4 | 60 | 81 |
| **5** | 96 | 63 runs of 81, 33 runs of 82 |
| 6 | 60 | 82 |
| 7 | 75 | 82 |
| **8** | 84 | 12 runs of 82, 72 runs of 83 |
| 9 | 66 | 83 |
| **10** | 87 | 42 runs of 83, 45 runs of 84 |
| 11 | 51 | 84 |
| 12 | 75 | 84 |
| 13 | 9 | 84 |

The script has its own code for the order. It confirms the published numbers of blocks 3, 5, 8 and 10. The deviation has no effect, for these reasons:

1. **The order is correct.** All 900 runs have their registered place, and no two runs overlap.
2. **The three arms stay together.** No block ended inside a triple. So a slow or fast block has the same effect on each arm.
3. **The purpose of the rule is met.** The 12 capture files are all below the limit. The largest has 74,628 bytes, about 0.1 % of the limit.
   Block 13 has no file, because V3 opens the file only when a repair starts, and the three `chain` runs of this block made no call of V3.
4. **The arms stay separate.** No run of `bare` or `level1` called V3.
5. **The speed is the same.** A generated token takes 20.88 to 20.99 milliseconds in each block, in both arms.
6. **The calculation does not use the blocks.** It reads all capture files together.

As a sensitivity check only, this table leaves out the four blocks. 182 pairs stay.

| Comparison | All blocks | Without the four blocks |
| --- | ---: | ---: |
| `chain` - `level1`, delivery rate in points | +1.00 | +0.55 |
| `chain` - `bare`, delivery rate in points | +3.67 | +3.85 |
| `level1` against `bare`, delivered runs for each GPU hour | +11.7 % | +10.7 % |

## Recommendation: no dedicated comparison now

This section is exploratory. It is a recommendation only. It approves no run and no cost.

**Do not run a dedicated, preregistered efficiency comparison now.** Register the delivered runs for each GPU hour as a secondary measure of the planned proof run.
That run belongs to Phase 4 ([issue #1207](https://github.com/inferstep/ATLAS/issues/1207)). It already pairs ATLAS with the bare engine, so this measure needs no more GPU time.
The 4.0 plan already lists time and tokens as secondary measures there (Part 7, section 7.6).

This table gives the approximate size of a dedicated comparison for 80 % power, with two arms and five seeds. It uses the variation of these records.

| True change | Tasks | Runs | GPU hours |
| --- | ---: | ---: | ---: |
| +5 % | 352 | 3,518 | 229 |
| +10 % | 92 | 922 | 60 |
| +11.7 % | 68 | 684 | 45 |
| +20 % | 25 | 252 | 16 |

- **Value.** Level 1 is already the product default. A positive result changes no default. It can only support a statement about efficiency on the development tasks.
- **Cost.** The true change is probably smaller than 11.7 %, because this comparison was chosen after its result was known. A smaller change needs many more runs.
- **Tasks.** The development set has 60 tasks. Each change of 11.7 % or less needs more tasks than that.
- **Limit of the free option.** The proof run measures ATLAS as a whole, not Level 1 alone. So it can tell if ATLAS is more efficient, but not which part makes the difference.

A dedicated comparison becomes useful when one of these decisions is open: to remove a part of Level 1 because of its cost, or to publish a statement about Level 1 alone.
Then a comparison with only one part off is better than a repeat of this one, because it can also show a cause.

## Limits

- The analysis started after its results were known, and it examines many numbers.
- The 60 tasks are development tasks. They do not represent other work.
- The records have one model, one type of graphics card and one client. Only one run was active at a time.
- No arm has only one part of Level 1 off. So no part has a measured effect here.
- The place of the first difference tells where two runs part. It does not tell why.
- The GPU seconds include all calls of a run, but not the time between the calls.

## Records and runs of the script

- **Rules, script and test**: commit `0e564578e4aba17759d7b15c4371f01b27f4a8ca`. The first full count came after it. Its output has the SHA-256 `87c44da7eda1081cf62411b9424e3a3334904ed40ac45a29fc52c696065772ca`.
- **Added tables**: commits `292b127e39e813e57c9c2e9a6d9b5db1b4d51ca6` and `c29e40f734b1fda99cb8253620ea7e189f4f51ae`. [The rules](#added-after-the-first-full-count) list them. No number of the first count changed. One row, the calls with no tools, became two rows.
- **Script of the last count**: commit `c29e40f734b1fda99cb8253620ea7e189f4f51ae`, SHA-256 `fe7e134a04f680e6501c4110bef070acbfb5673c1a15708f2eb5e35a1cb636c3`.
- **Present script**: commit `f83ee542bc5ae9ba10d7c5af2084355c5f8113b8`, SHA-256 `a4cf119382e53bfb059ae0f1bad1891292c7384962a4b718c04590db147adf56`.
  After the last count, the author gave each repeated table name one constant in the code, because a code check asked for it. No rule changed.
- **Output**: SHA-256 `c7f1b2425457e9f56d98420edf495aa692fb7dbcbdc931e5b852c622bab6cfa5`. Two runs of the script of the last count and one run of the present script gave the same output.
- **Records**: the check of all 8,426 files against the list of SHA-256 values of the round passed before the first count and after the run of the present script.
  This list has the SHA-256 `e87b4f4b64b7a54b4427ee2a17ddad1c89322788efbc95ec903427f5e66b3491`.

The command, in the client image `phase0-client:2.2.7-ripgrep` with no network and with all folders read-only:

```bash
python3 scripts/research/level_1_against_bare.py ROUND CLASSIFIER_FOLDER SUITE_FOLDER
```

The [head of the script](../../../scripts/research/level_1_against_bare.py) names the necessary files. The records and the classifier are private, because they hold the text of the tasks.

## Output of the script

The output prints the difference of a delivery rate with the sign `%`. The unit is percentage points.

```text
Exploratory analysis. The totals of bare and level1 are the published ones.

### Totals

|  | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 300 | 300 | 300 |
| Delivered runs | 190 | 198 | 201 |
| Errors | 6 | 0 | 1 |
| GPU seconds | 72740.14 | 67864.206 | 73171.193 |
| Delivered runs / GPU hour | 9.403336 | 10.503328 | 9.889138 |
| Wall seconds | 78024.9 | 73986.7 | 79334.1 |
| Wall seconds / run | 260.083 | 246.622333 | 264.447 |
| Median turn (s) | 4.373 | 4.441 | 4.772 |
| Generated tokens | 3208308 | 2900197 | 3098376 |
| Model calls | 6854 | 6814 | 7083 |
| Prompt tokens read | 4591197 | 7631102 | 9823527 |

### level1 against bare: 300 pairs, 60 tasks

| Measure | Value | 95 % interval |
| --- | --- | --- |
| Delivery rate, difference | +2.7 % | -1.3 % to +6.7 % |
| GPU seconds, change | -6.7 % | -10.8 % to -2.5 % |
| Delivered runs / GPU hour, change | +11.7 % | +3.1 % to +21.6 % |
| Wall time, change | -5.2 % | -9.2 % to -1.1 % |
| Turn time, change | -13.4 % | -31.1 % to +4.9 % |
| Generated tokens, change | -9.6 % | -13.5 % to -5.4 % |

Tasks with more delivered runs: 16, with fewer: 10, with the same number: 34
Sign test over tasks: p above 0.1292, p below 0.9278
Tasks with an error of bare: 4

### Level 1 against bare for each seed

| Seed | Delivered bare | Delivered level1 | GPU seconds bare | GPU seconds level1 | Delivered runs / GPU hour, change |
| --- | --- | --- | --- | --- | --- |
| 80 | 36 | 40 | 14701.485 | 13208.634 | +23.7 % |
| 81 | 40 | 39 | 14247.332 | 12217.271 | +13.7 % |
| 82 | 39 | 39 | 14036.164 | 13656.438 | +2.8 % |
| 83 | 38 | 46 | 14481.805 | 13973.538 | +25.5 % |
| 84 | 37 | 34 | 15273.354 | 14808.325 | -5.2 % |

Delivered runs / GPU hour, change, with one task left out: +10.0 % to +13.2 %

### chain against bare: 300 pairs, 60 tasks

| Measure | Value | 95 % interval |
| --- | --- | --- |
| Delivery rate, difference | +3.7 % | -1.3 % to +8.7 % |
| GPU seconds, change | +0.6 % | -4.8 % to +6.1 % |
| Delivered runs / GPU hour, change | +5.2 % | -5.3 % to +17.6 % |
| Wall time, change | +1.7 % | -3.5 % to +7.0 % |
| Turn time, change | -5.8 % | -25.9 % to +22.2 % |
| Generated tokens, change | -3.4 % | -8.6 % to +1.9 % |

### Factors of the change

| Factor | Value | Share of the change, on a log scale |
| --- | --- | --- |
| Delivered runs | 1.0421 | 37 % |
| GPU seconds, bare / level1 | 1.0718 | 63 % |
| Product | 1.1170 | 100 % |

### Parts of the GPU seconds

|  | bare | level1 | chain |
| --- | --- | --- | --- |
| Seconds to generate text | 67175.797021 | 60696.441246 | 64792.099577 |
| Seconds to read prompts | 5227.074375 | 6823.436888 | 8025.776808 |
| Rest | 337.268604 | 344.327866 | 353.316615 |
| GPU seconds | 72740.14 | 67864.206 | 73171.193 |
| Milliseconds / generated token | 20.938 | 20.928 | 20.912 |
| Milliseconds / prompt token read | 1.138 | 0.894 | 0.817 |
| Generated tokens / model call | 468.1 | 425.6 | 437.4 |

### Model calls by the end of the reply

| End of the reply | bare calls | bare generated tokens | level1 calls | level1 generated tokens | chain calls | chain generated tokens |
| --- | --- | --- | --- | --- | --- | --- |
| length, call with no tools | 0 | 0 | 11 | 11264 | 19 | 18676 |
| stop, call with no tools | 300 | 160896 | 293 | 149568 | 489 | 305173 |
| length | 144 | 492033 | 116 | 390178 | 121 | 399951 |
| no reply | 1 | 0 | 0 | 0 | 0 | 0 |
| stop | 674 | 467746 | 651 | 412517 | 629 | 389170 |
| tool_calls | 5735 | 2087633 | 5743 | 1936670 | 5825 | 1985406 |

### Runs by their end

|  | bare | level1 | chain |
| --- | --- | --- | --- |
| client_ended | 263 | 273 | 265 |
| token_limit | 36 | 27 | 35 |
| usage_unknown | 1 | 0 | 0 |

### Generated tokens by loss class of the pair

| Class in bare | Class in level1 | Pairs | Generated tokens, level1 - bare | GPU seconds, level1 - bare |
| --- | --- | --- | --- | --- |
| delivered | delivered | 169 | -135916 | -2444.598 |
| delivered | false claim | 14 | -17170 | -217.599 |
| delivered | limit on wrong work | 7 | 25150 | 661.661 |
| error | delivered | 3 | 2170 | 149.649 |
| error | false claim | 1 | 697 | 42.582 |
| error | limit on wrong work | 2 | 8530 | 202.481 |
| false claim | delivered | 14 | -20096 | -359.668 |
| false claim | false claim | 61 | -35830 | -370.492 |
| false claim | limit on wrong work | 5 | 19465 | 504.49 |
| limit on wrong work | delivered | 12 | -86727 | -1665.876 |
| limit on wrong work | false claim | 8 | -68384 | -1441.647 |
| limit on wrong work | limit on wrong work | 4 | 0 | 63.083 |

Generated tokens by task, level1 - bare: -308111 in total. 44 tasks have fewer (-379930), and 16 tasks have more (71819).
The five tasks with the largest decrease: [-31243, -24682, -21853, -20300, -20293], sum -118371
The five tasks with the largest increase: [4277, 7047, 7278, 11056, 24478], sum 54136

### Level 1 actions in the runs of level1

| Action | Client requests | Pairs | Delivered bare | Delivered level1 | Generated tokens, change | GPU seconds, change |
| --- | --- | --- | --- | --- | --- | --- |
| masking | 664 | 139 | 72 | 77 | -3.1 % | +1.8 % |
| no masking | 0 | 161 | 118 | 121 | -18.8 % | -18.7 % |
| return of cut reasoning | 49 | 41 | 22 | 23 | -4.6 % | -1.6 % |
| no return of cut reasoning | 0 | 259 | 168 | 175 | -10.8 % | -7.8 % |
| form repair | 33 | 32 | 19 | 13 | +13.2 % | +17.1 % |
| no form repair | 0 | 268 | 171 | 185 | -13.4 % | -10.7 % |
| one of the three actions or more |  | 169 | 93 | 97 | -4.3 % | -0.1 % |
| none of the three actions | 0 | 131 | 97 | 101 | -21.7 % | -21.6 % |

Title requests: 304, in 300 runs

### The first difference of a pair

| Place | Pairs | Delivered bare | Delivered level1 | Recovered pairs | Harmed pairs | Generated tokens, level1 - bare | GPU seconds, level1 - bare |
| --- | --- | --- | --- | --- | --- | --- | --- |
| at an action of Level 1, in the reply to an equal request | 16 | 14 | 13 | 1 | 2 | -25403 | -494.562 |
| before each action, in the reply to an equal request | 239 | 144 | 156 | 26 | 14 | -222954 | -3361.488 |
| before each action, in the text of the client | 41 | 28 | 25 | 2 | 5 | -59754 | -1020.081 |
| no difference in the common requests | 4 | 4 | 4 | 0 | 0 | 0 | 0.197 |

Pairs that differ in the first request or its reply: 10

### Prompt tokens that the engine read

| Arm | Kind of call | Calls | Prompt tokens read | Read / call | Seconds to read |
| --- | --- | --- | --- | --- | --- |
| bare | others, 16384 prompt tokens or more | 337 | 396250 | 1176 | 402.195639 |
| bare | others, shorter prompts | 6217 | 4021452 | 647 | 4688.159256 |
| bare | no tools | 300 | 173495 | 578 | 136.71948 |
| level1 | masking changed the request | 668 | 3878102 | 5806 | 2368.990853 |
| level1 | others, 16384 prompt tokens or more | 1 | 4155 | 4155 | 2.857626 |
| level1 | others, shorter prompts | 5841 | 3574099 | 612 | 4313.131145 |
| level1 | no tools | 304 | 174746 | 575 | 138.457264 |
| chain | masking changed the request | 735 | 4387120 | 5969 | 2652.442011 |
| chain | others, 16384 prompt tokens or more | 1 | 4155 | 4155 | 2.853705 |
| chain | others, shorter prompts | 5839 | 4862873 | 833 | 4973.85387 |
| chain | no tools | 508 | 569379 | 1121 | 396.627222 |

### Errors and correctness

|  | pairs with a bare error | other pairs |
| --- | --- | --- |
| Pairs | 6 | 294 |
| Tasks | 4 | 60 |
| Delivered bare | 0 | 190 |
| Delivered level1 | 3 | 195 |
| Recovered pairs | 3 | 26 |
| Harmed pairs | 0 | 21 |
| Pairs with 3 or more cut replies in sequence in bare | 4 | 2 |
| Pairs with a return of cut reasoning or a form repair in level1 | 5 | 56 |
| GPU seconds bare | 2184.576 | 70555.564 |
| GPU seconds level1 | 2579.288 | 65284.918 |

### level1 against bare, without the pairs with a bare error: 294 pairs, 60 tasks

| Measure | Value | 95 % interval |
| --- | --- | --- |
| Delivery rate, difference | +1.7 % | -2.4 % to +5.8 % |
| GPU seconds, change | -7.5 % | -11.5 % to -3.2 % |
| Delivered runs / GPU hour, change | +10.9 % | +2.2 % to +21.0 % |
| Wall time, change | -6.0 % | -9.9 % to -1.8 % |
| Turn time, change | -13.1 % | -30.9 % to +5.4 % |
| Generated tokens, change | -10.3 % | -14.3 % to -6.0 % |

### Cut replies in sequence

|  | bare, engine | bare, client | level1, engine | level1, client | chain, engine | chain, client |
| --- | --- | --- | --- | --- | --- | --- |
| Cut replies | 144 | 144 | 116 | 101 | 121 | 99 |
| Cut replies directly after a cut reply | 25 | 25 | 6 | 5 | 8 | 8 |
| Runs, longest sequence 0 | 219 | 219 | 223 | 226 | 220 | 225 |
| Runs, longest sequence 1 | 62 | 62 | 72 | 70 | 73 | 68 |
| Runs, longest sequence 2 | 13 | 13 | 4 | 3 | 6 | 6 |
| Runs, longest sequence 3 or more | 6 | 6 | 1 | 1 | 1 | 1 |

### Delivered runs / GPU hour, change, by task group

| Group | Tasks | Delivered bare | Delivered level1 | Change | 95 % interval | Change - change of the tasks outside | 95 % interval of this difference |
| --- | --- | --- | --- | --- | --- | --- | --- |
| short | 8 | 38 | 38 | +3.0 % | -11.2 % to +19.9 % | -10.3 % | -29.0 % to +9.4 % |
| medium | 21 | 70 | 74 | +15.8 % | +3.7 % to +32.1 % | +6.0 % | -11.7 % to +25.6 % |
| long | 31 | 82 | 86 | +11.8 % | -2.3 % to +29.0 % | -0.2 % | -18.3 % to +19.4 % |
| session scripts | 18 | 39 | 40 | +7.5 % | -14.1 % to +32.2 % | -6.6 % | -30.9 % to +19.9 % |
| with a meaningful starting test | 30 | 86 | 89 | +13.3 % | +2.6 % to +26.8 % | +3.5 % | -15.5 % to +21.7 % |
| the others | 30 | 104 | 109 | +9.8 % | -2.3 % to +24.6 % | -3.5 % | -22.1 % to +15.2 % |
| older | 36 | 125 | 130 | +9.9 % | -1.0 % to +23.0 % | -5.2 % | -24.9 % to +12.7 % |
| new | 24 | 65 | 68 | +15.1 % | +2.8 % to +31.6 % | +5.2 % | -13.0 % to +24.7 % |
| not session scripts | 42 | 151 | 158 | +14.1 % | +4.9 % to +25.1 % | +6.6 % | -20.0 % to +29.9 % |

### Blocks of runs

| Block | Runs | Runs of each seed | Incomplete triples | Milliseconds / generated token, bare | level1 |
| --- | --- | --- | --- | --- | --- |
| 1 | 78 | 78 of seed 80 | 0 | 20.934 | 20.929 |
| 2 | 72 | 72 of seed 80 | 0 | 20.952 | 20.939 |
| 3 | 87 | 30 of seed 80, 57 of seed 81 | 0 | 20.929 | 20.888 |
| 4 | 60 | 60 of seed 81 | 0 | 20.968 | 20.954 |
| 5 | 96 | 63 of seed 81, 33 of seed 82 | 0 | 20.904 | 20.886 |
| 6 | 60 | 60 of seed 82 | 0 | 20.980 | 20.958 |
| 7 | 75 | 75 of seed 82 | 0 | 20.914 | 20.920 |
| 8 | 84 | 12 of seed 82, 72 of seed 83 | 0 | 20.920 | 20.916 |
| 9 | 66 | 66 of seed 83 | 0 | 20.928 | 20.939 |
| 10 | 87 | 42 of seed 83, 45 of seed 84 | 0 | 20.878 | 20.877 |
| 11 | 51 | 51 of seed 84 | 0 | 20.989 | 20.958 |
| 12 | 75 | 75 of seed 84 | 0 | 20.956 | 20.967 |
| 13 | 9 | 9 of seed 84 | 0 | 20.922 | 20.952 |

Runs: 900. Runs in a block: 900. Faults of the order or overlaps: none
Capture files: 12. Largest: 74628 bytes. Files at or above the limit: 0
Runs with a call of V3: bare 0, level1 0, chain 38

### With and without the blocks with two seeds

| Comparison | Pairs | Delivery rate, difference | Delivered runs / GPU hour, change |
| --- | --- | --- | --- |
| chain against level1, all blocks | 300 | +0.0100 | -5.8 % |
| chain against level1, without them | 182 | +0.0055 | -3.5 % |
| chain against bare, all blocks | 300 | +0.0367 | +5.2 % |
| chain against bare, without them | 182 | +0.0385 | +6.9 % |
| level1 against bare, all blocks | 300 | +0.0267 | +11.7 % |
| level1 against bare, without them | 182 | +0.0330 | +10.7 % |

### Size of a new comparison for 80 % power, with two arms and five seeds

| True change | Tasks | Runs | GPU hours |
| --- | --- | --- | --- |
| +5.0 % | 352 | 3518 | 229 |
| +10.0 % | 92 | 922 | 60 |
| +11.7 % | 68 | 684 | 45 |
| +20.0 % | 25 | 252 | 16 |
```
