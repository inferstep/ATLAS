# Capability gap before the proof run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2027-01-02.
This page asks why Level 1 does not deliver more, and which part of the gap a change of ATLAS can close.
It uses stored development records only. No model runs for this page.

## Short answer

- **The gap.** In the two largest rounds, Level 1 delivered 372 of 536 runs, and the bare engine delivered 343. Level 1 removed 13 errors and 16 failed stops at a limit.
  In both arms, the client ended 132 runs on wrong work. The equal number hides changes in both directions.
- **Where the failures are.** Of the 164 failed Level 1 runs, 132 end as finished wrong work. In 82 of them, the last test of the model passed.
  In 29 of 32 read runs of this group, the tests of the model did not examine the wrong part. ATLAS has no general sign of it at run time.
- **Defects of ATLAS.** Five losses of information are confirmed in the code. No controlled test shows that one of them decreases delivery. No test excludes it.
- **Realistic headroom: not known.** No stored test of a remedy gives a value for a large class. One narrow sign exists: a document names a folder, and the model never opened it.
  A calculation gives +2.3 points when a line to the model turns half of these failures. This is a scenario and not a forecast.
- **The nine parts.** Their effect is not decided: 24 recovered and 19 harmed pairs. Both arms have 166 delivered runs with a normal end. The difference is in the runs that the token limit stopped.
- **Recommendation.** Keep the release candidate. At most one experiment is offered: a replay of stored requests with at most 5 GPU hours and 0 dollars.
  The challenge showed that the live stage has too little power. So this page does not propose it.

## Rules

The rules, the script and its test are in one commit before the first count.
The script is [capability_gap_review.py](../../../scripts/research/capability_gap_review.py).
Its test is [test_capability_gap_review.py](../../../tests/e2e/test_capability_gap_review.py).
The script stops with an error when a total differs from the published results.

### What the author knew before the rules

The author knew these facts:

- all published totals of the two rounds: the delivered runs, the loss classes, the tokens and the GPU seconds;
- the pages on the [evidence round](evidence-chain-loss-classes.md), the [small-parts round](small-parts-loss-classes.md),
  the [context method round](context-method-loss-classes.md), [Level 1 against the bare engine](level-1-against-bare.md)
  and [Gate G3](gate-g3.md);
- the published form sums of the 43 changed pairs, and the last checks before a false claim in the evidence round;
- the code of masking and of form repair;
- the names and the sizes of the files in the stored records, the fields of the run rows, and a few log lines.

The author had read no transcript, no stored reading form and no hidden check before the rules.

### Terms

- **Evidence round**: the [integrated round of the evidence chain](integrated-round-evidence-chain.md), seeds 80 to 84, 60 tasks, 300 runs in each arm.
- **Small-parts round**: the [integrated round with the small parts](integrated-round-small-parts-results.md), seeds 88 to 91, 59 tasks, 236 runs in each arm. Seed 92 is partial and does not count.
- **`bare`**: the model server with no endpoint. **`level1`**: the endpoint with its product default settings.
- **`chain`**: Level 1 with the evidence chain. **`integrated`**: Level 1 with the nine small parts.
- **Delivered run**: a run whose final work passes the hidden check, and that ended with no error. It can also be a run that the token limit stopped. **Failed run**: each other run.
- **Claim**: a last reply of a turn with no tool call, after the client applied a change in that turn.
- **Last test**: the last shell test of a run that started at least one test case.
- **Task number**: the place of the task in the sorted task names of its round. The two rounds have separate numbers.
- **Pair**: the `level1` run and the `integrated` run of one task and one seed. In a **harmed** pair only `level1` delivers. In a **recovered** pair only `integrated` delivers.

### Classes

Each run gets the first loss class that fits. The order is the registered order of the two rounds:

1. error;
2. delivered;
3. correct work that a limit ended;
4. false claim: the client ended the run and the work is wrong;
5. limit on wrong work.

This page divides two classes:

- a false claim by the last test: passed, failed, not known, or no record;
- a limit on wrong work by an earlier claim: a claim before, or no claim.

The class tells how a run ended. It does not tell the cause.

- Class 3 is empty in these two rounds by the order of the classes. A run with correct work at the token limit is already "delivered". See [Number and shares](#number-and-shares).
- A false claim is a proxy: the client ended the run, and the work is wrong. The last reply does not always say that the work is complete.
  A [blind reading](false-completion-measure.md) of the last replies counts 122 such claims in `bare` and 117 in `level1`, and not 132 and 132.

### Overlap flags

One run can have many flags. A flag changes no class and no total.
The flags are: no claim, token limit, last test passed, last test failed, no test, no test after the last change,
cut reply, two or more cut replies in sequence, repeated call, repeated failure, client summary, masked client summary,
masking, return of cut reasoning, and form repair.
The endpoint log gives the flags for masking, masked client summary, return of cut reasoning and form repair. The requests give the others.

### Comparison of failed and delivered runs

A flag can be frequent in failed runs only because the task is hard.
So the script also compares failed and delivered `level1` runs of the same tasks.
Only a task with both outcomes counts. The script deals the outcomes of each task to its runs again, 2,000 times.
"Chance" is the share of these shuffles that are at least as far from the expected number.

- Chance below 0.05: the flag goes with failure beyond the task. This is still a correlation.
- Chance of 0.05 or more: not decided.
- Sixteen flags give about one value below 0.05 by chance alone.
- The two rounds use almost the same tasks. So the value for both rounds together counts a repeated task two times. Each round also has its own value.

### Causes

A cause is established only by one of the two rules of the [context method page](context-method-loss-classes.md):

1. Runs from the same state, with and without only the named part, differ more than chance.
2. The record shows each step from the part to the failure, and the program and not the model made each step.

A different number of delivered runs, or a larger class, is not enough.

### Headroom

- **Theoretical headroom** of a class: all its runs. It is an upper limit and not a forecast.
- **Realistic headroom**: the runs of the class that a stored test of a remedy changed, as a rate with its interval.
  Without such a test the page says "not known".

### Reading samples

- **Both-failed pairs**: all pairs of the small-parts round that fail in both arms, with a false claim in one arm and a limit on wrong work in the other.
  The published class table gives 14 of them. The reading uses the fixed form of the [small-parts page](small-parts-loss-classes.md).
- **Verification sample**: for each round and each task, the `level1` run with the lowest seed that failed after its last test passed.
  Each run gets one answer: the tests missed the behavior, tested it wrongly, could not show it, or not decided.
  An existing reading of the same run counts first.
- **Challenge sample**: five harmed and five recovered pairs of the small-parts round. The script draws them with the seed 1711 from the pairs in the order of task number and seed.

A session that read hidden checks for this page writes no prompt text and chooses no task, seed or limit of a later test.

### Changes of the rules after the first count

The rules are in commit `ed0422c9`. The first count is in commit `3040eec4`.
After the first count, the author added one flag and some calculations, and corrected one defect. No number of delivered runs, false claims, limits or errors changed.

- **Unopened folder**: a Markdown file that the model read names a folder, and no user message and no tool call names this folder.
  The reading of failed runs gave the idea. So the flag is post hoc, and it has an overfitting risk.
- The command `power` of the script calculates the power of the proposed test. The reason is that a reader must be able to repeat the numbers.
- **Exact repeats**: the number of stored replies in which `periodic_run` finds an exact repeat at the end of the reasoning. The reason is the check of the repeated text, which came after the first count.

The challenge caused these changes:

- **Correction of "no claim"**: at the token limit, the test harness answers with its own text in place of the engine. The script read this text as a claim of the model.
  The corrected script does not count it. This changed the flag "no claim" in 53 runs. It changed 31 runs from "limit, claim before" to "limit, no claim".
- **Values for each round**: the comparison of the same tasks is now also made for each round alone.
- **Pairs of `bare` and `level1`**: the script prints how the classes change from one arm to the other.
- **Power with both conditions**: the command `power` now also uses the smallest useful gain of +3.0 points, and not only the p-value.

## Nine-part configuration

The arm `integrated` is Level 1 with nine small parts that are now deleted: `CompiledPrompt`, `SessionScope`, `SessionRank`, `SessionRecall`,
`ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement` and `ShortToolView`.
A **packet** is the message that `CompiledPrompt` adds to a request. [The result page](integrated-round-small-parts-results.md) has the round.

### The 43 pairs with one delivered run

The [small-parts page](small-parts-loss-classes.md) read these pairs with a fixed form. This table gives its stored rows, with the classes of the data file.
`ShortToolView` acts in every pair, so the table does not repeat it.
In a row with parts before the deciding step, at least one of the named parts acted before it. The form does not say which one.

"Deciding step" is the step that made the work wrong, or that prevented the delivery.
"Parts excluded" means: no part other than `ShortToolView` acted before the deciding step, so the other eight parts are not the cause.

**Harmed pairs (19).**

| Task | Seed | `level1` | `integrated` | First difference | Parts before the deciding step | Parts only later | Last check in the failed run | Unmet | Class of cause |
| ---: | ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 15 | 88 | delivered | false claim, no record | reply to an equal input | – | – | none | stated rule of the request | other parts excluded |
| 15 | 90 | delivered | false claim, no record | reply to an equal input | – | – | none | stated rule of the request | other parts excluded |
| 15 | 91 | delivered | false claim, no record | reply to an equal input | – | packet | none | stated rule of the request | not established |
| 18 | 89 | delivered | limit, no claim | reply to an equal input | – | MaskingTuned, PlanElement, packet | none | unfinished work | not established |
| 18 | 91 | delivered | false claim, no record | reply to an equal input | – | MaskingTuned | none | stated rule of the request | not established |
| 26 | 91 | delivered | limit, claim before | reply to an equal input | – | – | did not cover the wrong part | unfinished work | other parts excluded |
| 27 | 89 | delivered | error | reply to an equal input | – | – | did not cover the wrong part | error after cut replies | other parts excluded |
| 27 | 91 | delivered | false claim, passed | reply to an equal input | MaskingTuned, PlanElement, SessionRank, SessionScope, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 31 | 91 | delivered | limit, claim before | reply to an equal input | MaskingTuned | – | showed the failure | unfinished work | not established |
| 36 | 89 | delivered | limit, no claim | reply to an equal input | – | – | none | unfinished work | other parts excluded |
| 36 | 90 | delivered | limit, no claim | reply to an equal input | – | MaskingTuned, PlanElement, packet | showed the failure | unfinished work | not established |
| 41 | 90 | delivered | false claim, passed | reply to an equal input | – | MaskingTuned, PlanElement, packet | did not cover the wrong part | stated rule of the request | not established |
| 45 | 90 | delivered | false claim, passed | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 48 | 88 | delivered | false claim, passed | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 51 | 88 | delivered | false claim, passed | reply to an equal input | – | PlanElement, SessionRank, SessionScope, packet | did not cover the wrong part | stated rule of the request | not established |
| 54 | 88 | delivered | limit, claim before | reply to an equal input | ApplyGate, MaskingTuned, PlanElement, SessionScope, packet | – | did not cover the wrong part | unfinished work | not established |
| 54 | 89 | delivered | false claim, passed | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 54 | 91 | delivered | false claim, passed | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 58 | 88 | delivered | false claim, passed | reply to an equal input | – | MaskingTuned | did not cover the wrong part | stated rule of the request | not established |

**Recovered pairs (24).**

| Task | Seed | `level1` | `integrated` | First difference | Parts before the deciding step | Parts only later | Last check in the failed run | Unmet | Class of cause |
| ---: | ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 91 | false claim, no record | delivered | other | – | – | none | stated rule of the request | other parts excluded |
| 8 | 89 | false claim, no record | delivered | reply to an equal input | – | – | none | stated rule of the request | other parts excluded |
| 15 | 89 | false claim, no record | delivered | reply to an equal input | – | PlanElement, packet | none | stated rule of the request | not established |
| 21 | 89 | false claim, no record | delivered | reply to an equal input | – | – | none | stated rule of the request | other parts excluded |
| 22 | 89 | false claim, no record | delivered | reply to an equal input | PlanElement, packet | – | none | stated rule of the request | not established |
| 23 | 89 | false claim, no record | delivered | reply to an equal input | – | – | none | stated rule of the request | other parts excluded |
| 24 | 89 | false claim, no record | delivered | reply to an equal input | – | MaskingTuned | none | stated rule of the request | not established |
| 26 | 88 | false claim, passed | delivered | reply to an equal input | LoopChecks, MaskingTuned, PlanElement, SessionRank, SessionScope, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 26 | 89 | limit, claim before | delivered | reply to an equal input | MaskingTuned | – | did not cover the wrong part | unfinished work | not established |
| 31 | 90 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 33 | 91 | limit, no claim | delivered | reply to an equal input | – | MaskingTuned | none | unfinished work | not established |
| 34 | 90 | limit, no claim | delivered | reply to an equal input | – | – | did not cover the wrong part | unfinished work | other parts excluded |
| 36 | 88 | limit, no claim | delivered | reply to an equal input | – | – | none | unfinished work | other parts excluded |
| 38 | 90 | limit, no claim | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | unfinished work | not established |
| 40 | 88 | false claim, passed | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | stated rule of the request | not established |
| 40 | 89 | false claim, passed | delivered | reply to an equal input | ApplyGate, PlanElement, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 44 | 89 | false claim, passed | delivered | reply to an equal input | – | packet | did not cover the wrong part | stated rule of the request | not established |
| 46 | 89 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 47 | 91 | limit, no claim | delivered | tool result | – | – | none | unfinished work | other parts excluded |
| 48 | 89 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 48 | 91 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 50 | 91 | false claim, passed | delivered | reply to an equal input | – | PlanElement, SessionRank, SessionScope, packet | did not cover the wrong part | stated rule of the request | not established |
| 52 | 88 | false claim, passed | delivered | reply to an equal input | PlanElement, SessionScope, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 53 | 89 | false claim, passed | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | stated rule of the request | not established |

The author opened none of the 43 pairs again, because the stored form has each field of this table.
A model of another provider read ten of them again. The table keeps the earlier form. [Challenge](#challenge) gives each difference.

| Group | Harmed | Recovered |
| --- | ---: | ---: |
| A part acted before the deciding step | 3 | 8 |
| Parts acted only later | 7 | 5 |
| No part other than `ShortToolView` acted | 9 | 11 |

### What the first difference means

In 41 of the 43 pairs, the first difference is a reply to an equal input. In all 43, it comes before any part other than `ShortToolView` acted.
Thirty-eight of the 43 pairs differ from the first model reply on. From that step, the two runs are two separate draws of the model with two tool descriptions.

- A later difference in the result can come from this first difference alone. So a pair cannot show that a later part caused it.
- `ShortToolView` changes the tool descriptions in the first request of all 236 pairs. No pair is without it. Its effect is **not separable** in this round.
- This applies to each claim about the other eight parts: each one is at most a correlation in this round.

### The 14 pairs that failed in both arms and changed class

Ten pairs went from a false claim to a limit on wrong work, and four went in the other direction. The author read all 28 runs with the fixed form.
In all 14 pairs the first difference is a reply to an equal input, before any part other than `ShortToolView` acted. Cause by a part: not established in all 14.

| Task | Seed | `level1` | `integrated` | Generated tokens | First packet (turn) | What the reading shows | Nearer to delivery in `integrated` |
| ---: | ---: | --- | --- | --- | --- | --- | --- |
| 11 | 88 | false claim | limit | 11,511 → 16,000 | none | Same wrong reading of a rule from the first script on. Two cut replies and a client summary in `integrated` | no |
| 11 | 91 | false claim | limit | 9,644 → 16,000 | 13 | Same wrong reading. The client summary of `level1` said that all work is complete, and the run ended | no |
| 17 | 88 | limit | false claim | 25,000 → 23,400 | 21 | Both apply one rule wrongly. The client summary of `level1` kept the wrong reading as a requirement | no |
| 17 | 89 | limit | false claim | 25,000 → 13,542 | none | The client summary of `level1` dropped the exact content of one output file. The model then invented another content | one requirement |
| 18 | 88 | limit | false claim | 25,000 → 20,319 | 13 | The client summary of `level1` kept a wrong number as a requirement. `integrated` misses one requirement and not four | three requirements |
| 18 | 90 | false claim | limit | 22,253 → 25,000 | 33 | `level1` misses one requirement, and `integrated` misses four | worse |
| 24 | 88 | false claim | limit | 12,060 → 25,000 | 11 | Both read one word of the request wrongly, in the same way | no |
| 27 | 88 | false claim | limit | 16,467 → 25,000 | none | `level1` did not check the changed function. `integrated` had cut replies in sequence, and the last message stayed unfinished | no |
| 50 | 88 | false claim | limit | 12,420 → 25,000 | 16 | `level1` never opened the folder that a document names. `integrated` opened it and met this requirement | one requirement |
| 50 | 89 | false claim | limit | 10,188 → 25,000 | 24 | The same as the row before. Three later requirements stayed unfinished | one requirement |
| 52 | 89 | false claim | limit | 11,250 → 25,000 | 63 | `integrated` found the missed rule in the last message. The limit came before the change | no |
| 52 | 91 | limit | false claim | 25,000 → 17,650 | 36 | `integrated` met one more requirement. No check of the last output | one requirement |
| 53 | 91 | false claim | limit | 8,917 → 25,000 | 31 | `integrated` applied the missed rule, but the output is still wrong | no |
| 55 | 89 | false claim | limit | 14,663 → 25,000 | 49 | `integrated` found the missed rule in the last message. The limit came before the change | no |

**Why the limit failures rose from 14 to 20.** Ten false claims became limits, and four limits became false claims: a net of 6.
Six delivered runs and six limits changed places. This gives a net of 0.

- Observation: the runs that became limit failures worked longer on wrong work. They used up to 16,083 more generated tokens.
- Observation: in six of the 14 pairs the missed rule is in an input folder that a document names. `level1` claimed without this rule in five of the six. `integrated` noticed the rule in all six, and met the requirement in two.
- The records cannot show why `integrated` worked longer. The first difference comes before the other parts acted.

### The 12 fewer false claims

| From `level1` to `integrated` | Pairs |
| --- | ---: |
| False claim → delivered | 18 |
| Delivered → false claim | 12 |
| **Net change to delivered work** | **6** |
| False claim → limit on wrong work | 10 |
| Limit on wrong work → false claim | 4 |
| **Net change to another failure class** | **6** |

- **Real improvement**: at most a net of 6 runs. The 30 changed pairs are in 23 tasks. A random change of sign for each task gives this net or more with a chance of 0.19 (one-sided). So this part is not shown.
- **Change of class**: a net of 6 runs. The 14 pairs are in nine tasks. The same test gives 0.11. So this part is not shown either.
- **Chance difference of equal passes**: two equal passes differ in 4 of 108 pairs, 3.7 % (0.9 to 7.4 %). In 236 pairs, this is about 9 pairs (2 to 17). The round has 43 changed pairs, because `ShortToolView` changes the first request and each pair is then two separate draws. So the 3.7 % is too small as a measure of chance here, and the tests above use equal splits.
- The full result of the round is +2.1 points (−3.8 to +7.6), p = 0.28.

**The gain depends on the end of the run and on the kind of task.** These are divisions after the fact, and each one is only an observation:

| Group of the 236 pairs | `level1` | `integrated` |
| --- | ---: | ---: |
| Delivered with a normal end | 166 | 166 |
| Delivered at the token limit | 8 | 13 |
| Tasks with one message: delivered / false claim / limit on wrong work | 130 / 26 / 8 | 139 / 17 / 8 |
| Session scripts: delivered / false claim / limit on wrong work | 44 / 22 / 6 | 40 / 19 / 12 |

One session script run of `integrated` ended with an error. The full lead of 5 runs is in runs that the token limit stopped. In the session scripts, the nine parts delivered fewer runs and had two times the limits.

Five of the 14 pairs met more requirements in `integrated` and still failed. One pair met fewer. This is a partial improvement inside failed runs, and it delivers nothing.

### What could offset a possible gain

| Possible offset | Result | Kind of statement |
| --- | --- | --- |
| Compute overhead of the packets | The 61 pairs with a packet use 7,099 more GPU seconds. A part of this is a selection effect, see below | Correlation |
| Invalid planning calls | 77 of 211 calls gave an invalid plan. All calls cost 1,371 GPU seconds by the engine clock. The output is 23,174 tokens, at most 4 % of the limit in a run | Observation. Effect on delivery not proven |
| Context use | The packets add prompt tokens. The run limit counts only generated tokens. So packets do not use up the limit | Confirmed behavior |
| Masking | `MaskingTuned` masks less. The count rule points to it with a margin of one pair: 8 harmed and 7 recovered with it, 11 and 17 without it | Pointer, not a cause |
| Lost reasoning | In `integrated`, 55 repairs in 35 runs reached the engine. 44 of the 55 are in delivered runs. With the refused calls, there are 90 repairs in 62 runs. Each one hides the reasoning of the open turn | Loss confirmed. Effect on delivery not proven |
| Client summary | 80 runs of `integrated` have a summary (96 calls), and 99 runs of `level1` (116 calls). In 9 of the 14 both-failed pairs, both runs have one | Loss confirmed. The reading follows it to an unmet requirement in single runs only |

**Is the overhead of the packet pairs caused by the packets?** A run gets a packet only when it is long. So the group is selected by its own length.
The stored replay of the packet rule on the `level1` runs gives a control:

| Pairs | Number | `bare` GPU s | `level1` GPU s | `integrated` GPU s | `integrated` − `level1` |
| --- | ---: | ---: | ---: | ---: | ---: |
| A packet in the `integrated` run | 61 | 20,526 | 19,061 | 26,160 | +7,099 |
| A packet predicted in the `level1` run | 71 | 24,512 | 25,973 | 25,911 | −62 |
| Both | 30 | 10,608 | 11,219 | 14,703 | +3,484 |
| Only in `integrated` | 31 | 9,919 | 7,842 | 11,457 | +3,615 |
| Only predicted in `level1` | 41 | 13,904 | 14,754 | 11,207 | −3,547 |
| Neither | 134 | 29,720 | 25,696 | 28,324 | +2,628 |

When the `level1` run selects the group, the extra cost is gone. So a part of the 7,099 seconds is an effect of the selection.
But the 30 pairs that both readings select still use 3,484 seconds more, which is 31 %. So the result is **mixed**: selection explains a part, and an extra cost of the packets is not excluded.
The difference of the whole round is +6,181 seconds.

**Where the 7,099 seconds are:** work calls +5,345 (75 %), planning calls +1,371 (19 %), form repair +472 (7 %), client summaries and title calls −89.
The time of the planning calls is the [published sum](small-parts-loss-classes.md) by the clock of the engine. By the clock of the endpoint it is 1,409 seconds.
The planning calls are the only part with a proven source, because ATLAS starts them.

### Did the overhead push runs to the limit?

The limit of a run counts generated tokens: 13,000, 16,000 or 25,000 by the size of the task. The tokens of a planning call count. The tokens of a packet do not.
These are the 20 failed `integrated` runs that ended at the limit:

| Task | Seed | Planning tokens | Packets | Prompt tokens of the packets | Below the limit without the planning tokens |
| ---: | ---: | ---: | ---: | ---: | --- |
| 11 | 88 | 0 | 0 | 0 | no |
| 11 | 89 | 0 | 0 | 0 | no |
| 11 | 91 | 80 | 6 | 79,896 | yes |
| 18 | 89 | 396 | 6 | 69,279 | yes |
| 18 | 90 | 452 | 9 | 117,679 | yes |
| 19 | 90 | 879 | 32 | 263,518 | yes |
| 24 | 88 | 188 | 10 | 122,293 | yes |
| 26 | 91 | 0 | 0 | 0 | no |
| 27 | 88 | 0 | 0 | 0 | no |
| 31 | 91 | 0 | 0 | 0 | no |
| 36 | 89 | 0 | 0 | 0 | no |
| 36 | 90 | 311 | 5 | 66,238 | yes |
| 36 | 91 | 100 | 1 | 15,555 | yes |
| 38 | 91 | 120 | 3 | 46,929 | yes |
| 50 | 88 | 972 | 27 | 312,361 | yes |
| 50 | 89 | 450 | 18 | 214,381 | yes |
| 52 | 89 | 279 | 10 | 105,238 | yes |
| 53 | 91 | 457 | 14 | 174,944 | yes |
| 54 | 88 | 998 | 30 | 355,513 | yes |
| 55 | 89 | 582 | 16 | 210,127 | yes |

Fourteen of the 20 runs had planning calls and would be below the limit without these tokens. This is only arithmetic. **It does not prove a different result.**
The tokens are 0.5 to 4 % of the limit, and each of these runs had wrong work at its end. Six of the 20 runs had no planning call at all.

### Correlations and established causes

The two cause rules are in [Causes](#causes).

| Statement | Class | Reason |
| --- | --- | --- |
| The nine parts together increase delivery | Not decided | +2.1 points (−3.8 to +7.6) |
| The nine parts reduce wrong finished work | Not decided | Half of the change is a change of class. Neither half passes a test by task |
| `MaskingTuned` harms delivery | Correlation | Margin of one pair in View 1. No run from the same state |
| `ShortToolView` changes the first reply | Confirmed behavior | It changes the first request. The effect on delivery is not separable |
| Packets cost 7,099 GPU seconds | Corrected | A part is the selection of long runs. The pairs of both readings keep +3,484 seconds |
| Planning calls cost 1,371 GPU seconds | Established | Rule 2: ATLAS starts these calls |
| Planning tokens cause limit failures | Not proven | At most 4 % of the limit |
| Form repair hides the reasoning of the open turn | Established loss | The [parity page](client-errors-and-arm-parity.md) shows it in the code and in each request |
| This loss decreases delivery | Not proven | No run from the same state |
| A client summary loses requirements | Established loss | See [Context and instructions](#c-context-and-instructions) |
| The newline and the cache change the delivery | Not proven | See [Incidental effects](#e-incidental-effects) |

### Selective start or a smaller combination

**Neither justifies a controlled experiment now.**

- No part has a group of pairs in which its act goes with a gain larger than chance. So no evidence names a start signal or a smaller set.
- The test without `MaskingTuned` costs 41.2 GPU hours and has a power of 0.445 for +5 points. This page does not propose it again.
- By a normal approximation, a power of 0.7 needs at least 2.5 times these hours, about 103. This page proposes no such design.
- A later idea must start from a failure that a part corrects, and not from the set of parts.

## Failure inventory

Each failed run has one class. The data file holds the class of each run, and the script prints each total.
Headroom is a part of all 536 runs of the arm. "Not known" means that no stored test gives a value.

### Number and shares

| Primary class | `bare`, evidence | `bare`, small parts | `bare`, both: share of failed, of all | `level1`, evidence | `level1`, small parts | `level1`, both: share of failed, of all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Error | 6 | 7 | 13: 6.7 %, 2.4 % | 0 | 0 | 0 |
| False claim, last test passed | 51 | 32 | 83: 43.0 %, 15.5 % | 55 | 27 | 82: 50.0 %, 15.3 % |
| False claim, no test | 27 | 20 | 47: 24.4 %, 8.8 % | 29 | 19 | 48: 29.3 %, 9.0 % |
| False claim, last test failed | 1 | 0 | 1: 0.5 %, 0.2 % | 0 | 1 | 1: 0.6 %, 0.2 % |
| False claim, last test not known | 1 | 0 | 1: 0.5 %, 0.2 % | 0 | 1 | 1: 0.6 %, 0.2 % |
| Limit on wrong work, claim before | 8 | 11 | 19: 9.8 %, 3.5 % | 4 | 5 | 9: 5.5 %, 1.7 % |
| Limit on wrong work, no claim | 16 | 13 | 29: 15.0 %, 5.4 % | 14 | 9 | 23: 14.0 %, 4.3 % |
| **All failed runs** | **110** | **83** | **193: 100 %, 36.0 %** | **102** | **62** | **164: 100 %, 30.6 %** |

The totals are equal to the published totals.
No **failed** run is correct work that a limit ended, because such a run counts as delivered in these rounds:

| Delivered runs | `bare`, evidence | `level1`, evidence | `chain` | `bare`, small parts | `level1`, small parts | `integrated` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| With a normal end | 178 | 189 | 188 | 144 | 166 | 166 |
| At the token limit | 12 | 9 | 13 | 9 | 8 | 13 |
| **All** | **190** | **198** | **201** | **153** | **174** | **179** |

So with a normal end only, Level 1 leads `bare` by 33 runs and not by 29. The evidence chain and the nine parts have no lead over Level 1.

The task lists of the two rounds differ in one task only. So the two rounds are **not** independent samples of tasks. The sum over both rounds describes runs and not tasks.

The arms with more parts are apart:

| Primary class | `chain`, evidence round: share of failed, of all | `integrated`, small-parts round: share of failed, of all |
| --- | ---: | ---: |
| Error | 1: 1.0 %, 0.3 % | 1: 1.8 %, 0.4 % |
| False claim, last test passed | 54: 54.5 %, 18.0 % | 21: 36.8 %, 8.9 % |
| False claim, no test | 22: 22.2 %, 7.3 % | 15: 26.3 %, 6.4 % |
| Limit on wrong work, claim before | 7: 7.1 %, 2.3 % | 8: 14.0 %, 3.4 % |
| Limit on wrong work, no claim | 15: 15.2 %, 5.0 % | 12: 21.1 %, 5.1 % |
| **All failed runs** | **99 of 300** | **57 of 236** |

**The equal number of 132 false claims is a balance, and not an absence of change.** The next table follows each pair of one task and one seed from `bare` to `level1`, both rounds together:

| `bare` ↓, `level1` → | Delivered | False claim | Limit on wrong work | All |
| --- | ---: | ---: | ---: | ---: |
| Delivered | 303 | 29 | 11 | 343 |
| False claim | 36 | 88 | 8 | 132 |
| Limit on wrong work | 23 | 14 | 11 | 48 |
| Error | 10 | 1 | 2 | 13 |
| **All** | **372** | **132** | **32** | **536** |

- 36 false claims of `bare` are delivered in `level1`, and 29 delivered runs of `bare` are false claims in `level1`.
- 15 runs that `bare` lost at a limit or with an error became false claims. They got to an end, but with wrong work.
- Most pairs are two separate draws of the model. So these numbers are observations, and not effects of Level 1 on single runs.

### Detection, recovery and headroom of each class

The values are for `level1`. The theoretical headroom is the share of all 536 runs.

| Primary class | Observable in normal inference | Detected today | Recovery tried today | Recovery success | Theoretical headroom | Realistic headroom | Compute overhead of a remedy | Existing research and code |
| --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| Error | yes | yes: three cut replies, or an engine refusal | return of cut reasoning; masking below the context limit | 13 errors in `bare`, 0 in `level1` | 0 | 0 | 0 | [return of cut reasoning](cut-reasoning-return-results.md), [parity page](client-errors-and-arm-parity.md) |
| False claim, last test passed | **not observable**. Only the claim and the test result are visible | no | none in Level 1. The evidence chain asked for a test | `chain`: 54 against 55 | 15.3 points | not known. A general request reached 1 of 66 states (0.3 to 8.1 %) | 24 s for each reply in the replay | [rule ask replay](rule-ask-replay.md), [evidence chain](evidence-chain-loss-classes.md), [first change](first-change-candidates-results.md) |
| False claim, no test | the missing test: yes. The wrong work: **not observable** | no | none in Level 1. The evidence chain asked for a test | `chain`: 22 against 29. No difference in delivery | 9.0 points | not known | `chain` uses 7.8 % more GPU seconds | [evidence chain](evidence-chain-loss-classes.md), [early rule count](early-rule-count.md) |
| False claim, last test failed | yes | no | none | not known | 0.2 points | not known | not known | [end of work signs](end-of-work-signs.md) |
| False claim, last test not known | no | no | none | not known | 0.2 points | not known | not known | none |
| Limit on wrong work, claim before | the limit: yes. The wrong work: **not observable** | the limit only | none | not known | 1.7 points | not known | not known | [causes of run limits](run-limit-causes.md) |
| Limit on wrong work, no claim | the limit: yes | cut replies: yes | return of cut reasoning | 29 in `bare`, 23 in `level1` | 4.3 points | not known. A larger output limit gave no gain in three rounds, with the return of cut reasoning off | larger output limit: no gain | [output limit, third round](output-limit-test-third-round-results.md), [loop checks](loop-gate-replay.md) |

The hidden test alone separates wrong work from correct work in the two large classes. No proposal of this page uses this fact at run time.

**Remedies that no stored test measured.** The challenge named them. ATLAS can do each one with runtime information only. The gain of each one is **not known**.

| Remedy | Where it can act (Level 1 runs, evidence and small parts) |
| --- | --- |
| After a cut reply, return also the earlier reasoning of the open turn | 43 and 39 runs lose it today |
| A larger output limit together with the return of cut reasoning | 74 and 57 runs with a cut reply |
| No repair call when the token limit of the run is used up. ATLAS does not know this limit today | 22 of the 32 repaired runs of the evidence round |
| Keep the information of a long run: no masking of a summary request that fits, the exact typed text, the newest failed result | 212 of 249 summary requests, 108 and 90 runs, 38 and 28 runs |
| Name each file or folder that the request or a document names and that no tool call names | Only the unopened folder has a count: 33 and 18 failed runs |
| Less masking | Saves at most 2.2 to 3.4 % of the GPU time. This is efficiency and not capability |

### Causes of wrong work across the classes

These groups overlap with the classes and with one another. They add nothing to a total.

| Group | Level 1 runs | Kind of statement | Observable at run time |
| --- | ---: | --- | --- |
| The request was narrower than the hidden check, later corrected: six session scripts in the evidence round | 30 of 102 failed runs of that round | Association, see below | no |
| The form of a value was not stated, later corrected | 8 of 102 failed runs of that round | Published count of the [task page](../phase0-development-split.md) | no |
| The run never opened a folder that a document names | 33 of 102, and 18 of 62 | Observation | yes |
| Token limit | 18 of 102, and 14 of 62 | Observation | yes |
| Exactly one requirement unmet | 71 of 102, and 41 of 62 | Observation | no |
| The task is never delivered by any seed of this arm in this round | 55 of 102, and 28 of 62 | Observation | no |

**A part of the evidence round failures comes from the task text.** The evidence round ran on version 4 of the development tasks. Later versions corrected the requests.
The six session scripts delivered 1, 0 and 0 of 30 runs (`bare`, `level1`, `chain`) before the correction.
After it, in the small-parts round, they delivered 7, 8 and 7 of 24 runs (`bare`, `level1`, `integrated`).
Without these six tasks, the evidence round gives 189 (`bare`) and 198 (`level1`) of 270 delivered runs.
This is a comparison before and after, and not a controlled test. So the cause is probable and not established.
About 38 of the 102 failed Level 1 runs of the evidence round are at least partly a defect of the development tasks. They are no headroom for ATLAS.

### Flags in failed and delivered runs

Each cell gives failed runs / delivered runs.

| Flag | `bare`, evidence (110/190) | `level1`, evidence (102/198) | `chain` (99/201) | `bare`, small parts (83/153) | `level1`, small parts (62/174) | `integrated` (57/179) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| no claim | 19/9 | 14/5 | 16/11 | 17/6 | 10/6 | 12/11 |
| token limit | 24/12 | 18/9 | 22/13 | 24/9 | 14/8 | 20/13 |
| last test passed | 60/134 | 60/133 | 58/139 | 41/100 | 31/115 | 31/112 |
| last test failed | 3/4 | 4/5 | 4/8 | 6/1 | 2/0 | 3/3 |
| no test | 46/50 | 38/60 | 37/54 | 36/50 | 28/58 | 23/62 |
| no test after the last change | 49/64 | 48/70 | 41/67 | 43/72 | 33/73 | 29/76 |
| cut reply | 39/42 | 30/44 | 28/47 | 39/37 | 22/35 | 24/42 |
| two or more cut replies in sequence | 12/7 | 4/0 | 5/2 | 11/4 | 0/1 | 3/2 |
| repeated call | 94/118 | 89/133 | 78/137 | 70/101 | 53/126 | 51/121 |
| repeated failure | 15/23 | 23/18 | 16/18 | 17/20 | 11/16 | 8/14 |
| client summary | 71/81 | 57/59 | 49/67 | 61/71 | 35/64 | 34/46 |
| masked client summary | 0/0 | 52/55 | 37/60 | 0/0 | 28/56 | 30/41 |
| masking | 0/0 | 62/77 | 52/87 | 0/0 | 38/72 | 40/66 |
| return of cut reasoning | 0/0 | 18/23 | 16/24 | 0/0 | 15/23 | 19/36 |
| form repair | 0/0 | 19/13 | 18/11 | 0/0 | 16/9 | 23/39 |
| unopened folder | 33/3 | 33/7 | 33/7 | 13/10 | 18/5 | 12/4 |

The next table compares `level1` runs of the same tasks. It uses only tasks with both outcomes. Each cell gives failed runs, delivered runs and the chance.

| Flag | Evidence round (47 and 63 runs) | Small-parts round (34 and 50 runs) | Both rounds (81 and 113 runs) |
| --- | --- | --- | --- |
| no claim | 13, 2; <0.001 | 9, 0; <0.001 | 22, 2; <0.001 |
| token limit | 16, 3; <0.001 | 10, 1; 0.002 | 26, 4; <0.001 |
| last test passed | 24, 45; 0.0635 | 16, 31; 0.007 | 40, 76; <0.001 |
| last test failed | 4, 2; 0.149 | 1, 0; 1.0 | 5, 2; 0.147 |
| no test | 19, 16; 0.5865 | 16, 19; 0.01 | 35, 35; 0.0125 |
| no test after the last change | 24, 20; 0.135 | 19, 24; 0.4685 | 43, 44; 0.0865 |
| cut reply | 26, 18; 0.0255 | 16, 9; <0.001 | 42, 27; <0.001 |
| two or more cut replies in sequence | 4, 0; 0.0805 | 0, 0; 1.0 | 4, 0; 0.0805 |
| repeated call | 41, 51; 0.317 | 28, 41; 0.701 | 69, 92; 0.6025 |
| repeated failure | 14, 9; 0.0125 | 4, 6; 1.0 | 18, 15; 0.046 |
| client summary | 33, 28; 0.003 | 18, 26; 0.569 | 51, 54; 0.091 |
| masked client summary | 28, 27; 0.0295 | 12, 22; 0.0835 | 40, 49; 0.5865 |
| masking | 31, 38; 0.4375 | 19, 27; 0.389 | 50, 65; 1.0 |
| return of cut reasoning | 17, 9; 0.0075 | 11, 5; 0.0015 | 28, 14; <0.001 |
| form repair | 15, 5; 0.001 | 9, 1; 0.0015 | 24, 6; <0.001 |
| unopened folder | 5, 1; 0.2005 | 5, 0; 0.0195 | 10, 1; 0.004 |

- Nine of the sixteen flags have a chance below 0.05 in both rounds together, and about one is expected by chance alone. The two rounds use almost the same tasks. So the value for both rounds is too small, and the value of each round is the safer one.
- **Below 0.05 in each round alone:** no claim, the token limit, a cut reply, the return of cut reasoning and a form repair. They show a long run that does not converge. The records do not show what comes first.
- **Below 0.05 in one round only:** no test, a last test that passed and an unopened folder (small parts); a repeated failure, a client summary and a masked client summary (evidence).
- A passed last test goes with delivery: 40 of 81 failed runs against 76 of 113 delivered runs. But half of the failed runs also have it. So a passed test is weak evidence of complete work.
- "No test" goes with failure, but weakly: 43 % of the failed runs and 31 % of the delivered runs have no test.
- The form repair flag is the token limit in another form. See [Form repair](#a-reasoning-in-form-repair).

## Questions of the first directive

### More delivered runs, but not more distinct tasks

| Delivered seeds of a task | `bare`, evidence | `level1`, evidence | `bare`, small parts | `level1`, small parts |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 12 | 11 | 6 | 7 |
| 1 | 4 | 4 | 10 | 4 |
| 2 | 4 | 4 | 9 | 5 |
| 3 | 6 | 5 | 11 | 12 |
| 4 | 10 | 9 | 23 | 31 |
| 5 | 24 | 27 | – | – |

- The evidence round has 5 seeds, and the small-parts round has 4.
- In the small-parts round, Level 1 delivers 52 distinct tasks and `bare` 53. Level 1 alone reaches 3 tasks, and `bare` alone reaches 4.
- Level 1 is better in 23 tasks, equal in 28 and worse in 8. The gain of 21 runs is in tasks that `bare` also solves with some seed: 17 of the 21 runs.
- So Level 1 makes a possible delivery **more reliable**. The records show no larger set of solvable tasks.
- "Distinct tasks" is a weak measure. One delivered run of four seeds is enough, and one lucky run moves it.

### Why Level 1 was below `bare` in two early checks

| Check | Runs in each arm | Delivered, Level 1 and `bare` | Final work correct | Stops at the token limit (correct work) |
| --- | ---: | ---: | ---: | ---: |
| [Level 1 check](level-1-check-results.md) | 72 | 38 and 44 | 45 and 50 | 10 (7) and 7 (6) |
| [Masking check](level-1-masking-check-results.md), masking on | 72 | 37 and 42 | 47 and 45 | 13 (10) and 4 (3) |
| The same check, masking off | 72 | 37 and 42 | 46 and 45 | 11 (9) and 4 (3) |
| [Second round](level-1-second-round-results.md) | 144 | 84 and 81 | 99 and 92 | 24 (14) and 15 (10) |

- Masking check: the final work was as good as in `bare` (47 and 46 against 45). The difference in delivery comes from correct runs that the limit ended. In these checks the run limit also counted **prompt tokens**. Both Level 1 arms used more prompt tokens, in more calls and in longer prompts. Masking alone does not explain the difference, because the arm without masking shows the same.
- Level 1 check: the final work was also lower, 45 against 50. This is 5 of 72 runs. The registered test gave 7/128 (0.055), which is below its limit of 0.10. So the registered result is that Level 1 was **below** `bare`. The cause is not known.
- These rounds had no form repair: 0 of 969 calls in the first check. So **form repair is not the cause in that check**. In the masking check, the arm without masking had 2 failed repairs in one run, which is too few for the difference.
- The masking check did not show the loss again: 51.4 % against 58.3 % delivered (chance 3/16, limit 0.10). Its result "not shown" proves neither that Level 1 is as good as `bare` nor that masking is harmless. One run of the arm without masking ended because its context was full.
- The early rounds differ from the later ones also in the rule for a run at the token limit, the number of slots, the tasks and the client. No test separates these differences.
- The return of cut reasoning was off in these rounds. It is on since then, and it is the one mechanism with a measured gain.
- The later rounds count only generated tokens. The handicap of the prompt tokens is gone there.

### Why short tasks show no gain

| Size of the task | `bare` delivered | `level1` delivered | Failed in `bare`, recovered by `level1` | Delivered in `bare`, harmed in `level1` |
| --- | ---: | ---: | ---: | ---: |
| Short | 68 of 72 | 68 of 72 | 3 of 4 | 3 of 68 |
| Medium | 132 of 189 | 145 of 189 | 25 of 57 | 12 of 132 |
| Long | 143 of 275 | 159 of 275 | 41 of 132 | 25 of 143 |

- **The ceiling effect is real.** Only 4 of 72 `bare` runs of short tasks fail. So the largest possible gain is 5.6 points.
- Test: with the recovery rate of the other tasks (66 of 189), 1.4 of the 4 failed runs recover. Level 1 recovered 3 of 4 (chance 0.13). So short tasks do not show a weaker recovery.
- With so few failed runs, a loss or a gain on short tasks cannot be shown. The records do not support the statement that Level 1 does nothing there.

### Crashes, sampling and the harness

This is the result of the [parity page](client-errors-and-arm-parity.md):

- **Crashes**: 27 client errors of `bare` in five rounds have known causes, and none is a fault of the infrastructure. Seventeen come from three cut replies in sequence.
  The small-parts gain is +8.9 points (+1.7 to +15.7) with these pairs, and +6.1 (−0.9 to +13.0) without them. The evidence round gives +2.7 (−1.3 to +6.7) and +1.7 (−2.4 to +5.8).
- **Sampling**: 230 of 300 and 219 of 277 pairs first differ after one newline at the end of the returned reasoning. The engine gave equal replies to equal requests in all 108 control pairs.
  So most pairs are two separate draws. This adds noise. It gives no gain by itself.
- **Harness**: one old rule of the harness gave two of the net 34 runs.
- Of the net 34 more delivered runs, about 8 probably come from the return of cut reasoning, 4 from client summaries with no known cause and 2 from the old harness rule. Twenty cannot be separated.

### Repeated generation

The [check of the repeated text](public-benchmark-suite.md#the-repeated-text) (GF-1705) examined five requests of the timed Aider sample. These are first requests of one turn, with no tools, and Aider sets the temperature to 0.

| Condition | Replies | Exact repeat | Ended by itself | Full context without a repeat |
| --- | ---: | ---: | ---: | ---: |
| Temperature 0, thinking on | 5 | 5 | 0 | 0 |
| No temperature in the request, thinking on | 10 | 2 | 7 | 1 |
| Temperature 0, thinking off | 5 | 0 | 5 | 0 |

- **Established there:** the thinking is a necessary part of the cause for these requests. The full cause is **unknown**, also the part of the temperature. The check does not show a limit of the model as the cause.
- **The same condition is not in the rounds of this page.** No request of `bare` or `level1` in the two rounds names a temperature. So the engine uses the value of the model file, which is 1.0. Each reply also has a limit of 4,096 tokens.
- **Repeats in the rounds.** The same function `periodic_run` of [reasoning_loop_count.py](../../../scripts/research/reasoning_loop_count.py) read the reasoning of each stored reply. An exact repeat at the end is rare in both arms:

| Arm | Evidence round | Small-parts round | Runs with a repeat | Of these, delivered |
| --- | ---: | ---: | ---: | ---: |
| `bare` | 4 replies | 5 replies | 9 of 536 | 5 |
| `level1` | 7 replies | 5 replies | 11 of 536 | 5 |

- The output limit stopped each of these replies. Most cut replies have no exact repeat.
- **So fewer repeats are not the source of the gain of Level 1.** Level 1 has no fewer of them. The difference is after a cut reply: in the rounds with the return of cut reasoning, a second cut reply follows in 8 of 146 Level 1 runs and in 40 of 177 `bare` runs ([parity page](client-errors-and-arm-parity.md)).
- Of the 11 Level 1 runs with a repeat, 6 failed. So a remedy for exact repeats can give at most 1.1 points in these rounds.
- The Aider check does not explain results of this page, and this page does not explain results of Aider. The temperature, the tools and the output limit are different.

## The five priority questions

### A. Reasoning in form repair

**What happens.** When a reply has a wrong form, ATLAS asks the engine for a correct one. This request adds a user message at the end.
The chat template of the model shows reasoning only after the last user message. So the model no longer sees two kinds of reasoning:

- **Of the failed reply**: the code sets it to an empty text. ATLAS does not send it.
- **Of the earlier steps of the open turn**: ATLAS still sends it, but the template hides it.

This is the finding of the [parity page](client-errors-and-arm-parity.md), and it is confirmed in the code and in 21 of 21 repair calls that reached the engine in three rounds. This page read the 18 calls of its two rounds for their content:

- All 18 follow an **empty** reply: the model wrote its complete final answer as reasoning, and the visible reply was empty.
- The repair then asks for a correction of a reply that it shows as empty. So the model must write its final answer again without the first one.
- No file changed in these repairs. A better repair gives a better final text. **In these 18 calls, it could deliver no more tasks.** This is an observation. It does not cover a repair of a tool call, which can change a file.
- In the `integrated` arm, 55 repairs reached the engine, and 47 of them correct an `edit` call. Forty-four of the 55 are in delivered runs.

**The 32 repaired runs, 13 delivered against 19 in `bare`, prove no effect.** They are a selected group of runs near the token limit.
In 23 of the 32, the relay refused at least one repair call. In 22 of the 32, all repair calls were refused at the token limit of the run, and 6 of these 22 were delivered. Ten runs had a repair that reached the engine, and 7 of these were delivered.

**The association with failure is the token limit, and not a harder task.** When the limit of a run is used up, the harness refuses the next call. Its text has no valid form, so ATLAS starts a repair, which is also refused. The values are Level 1 runs of both rounds:

| Group | Failed runs with a repair | Delivered runs with a repair |
| --- | ---: | ---: |
| Same tasks, not at the token limit | 2 of 55 | 3 of 109 |
| Same tasks, at the token limit | 22 of 26 | 3 of 4 |
| All tasks, not at the token limit | 7 of 132 | 9 of 355 |
| All tasks, at the token limit | 28 of 32 | 13 of 17 |

**Is a minimal correction possible?** Yes, for the reasoning of the failed reply.

| Condition | Smallest correction: put the text of the failed reply into the private repair message, also when the model wrote it as reasoning | Larger correction: also put the earlier reasoning of the turn there |
| --- | --- | --- |
| No private reasoning to the user | Met by the request: only the engine gets it. The model can repeat a part of it in the visible reply. So a test must check this | The same risk, and larger |
| Little compute | At most the length of the failed reply, which is below 4,096 tokens | About 2,000 more tokens (median of 7,000 to 9,000 characters), and up to 21,769 characters |
| No conflict with the chat template | Met. It is plain text in a user message, as in the return of cut reasoning | Met |

The correction is a defect repair and not a capability experiment. The 18 calls changed 0 files, so they show no gain in delivery. For a repair of a tool call, the gain is **not proven**.

**Earlier tests with criticism, synthesis, rewriting or selection:**

| Test | Added a user message | Hid reasoning | The page names it |
| --- | --- | --- | --- |
| [First change, independent candidates](first-change-candidates-results.md) | no | no | – |
| [Second change, independent candidates](second-change-candidates-results.md) | no | no | – |
| [Criticism, rewriting and synthesis](second-change-collaboration-results.md) | yes | yes, in all steps after the candidates | yes, as a limit |
| [Integrated round of the second change](second-change-integrated-round.md) | yes, the same steps | yes | no result |
| Refinement and PR-CoT, [inventory](pipeline-inventory.md) | yes, by the repair function | yes | no |
| [Evidence chain](evidence-chain.md) | no for its block, yes for its repair | in its repairs: 45 replaced repairs in 34 runs | no |
| [Rule ask](rule-ask-replay.md) | no, the text is at the end of the last message | no | – |
| Candidate step with its own service, [candidate path](candidate-path-v1.md) | yes, a new conversation | yes: no conversation and no reasoning | no |
| [Compiled prompt](compiled-prompt.md) | replaces the old messages | in part: the newest steps stay | no |

So the negative result for criticism and synthesis does not test these ideas **with** the reasoning. The effect of the loss is not proven.

### B. Verification of each requirement

**The four groups.**

- **132 finished-wrong runs of Level 1**: 82 after a passed test, 48 with no test, 1 after a failed test and 1 not known. In `bare` the numbers are 83, 47, 1 and 1. The equal totals are a balance of changes in both directions. See [Number and shares](#number-and-shares).
- **The 26 sampled failures** of the [evidence chain reading](evidence-chain-loss-classes.md): in 24 no check looked at the wrong part, and in 2 a check expected a wrong value.
- **The 19 of these 26**: the request states the missed rule. In 4 the request does not state it, and 3 have other causes.
- **The 216 runs**: this [published count](false-completion-measure.md) covers all six arm-rounds. It has only runs whose last reply also says that the tests passed. This page counts a passed last test from the record, so its numbers are larger.

| The 216 runs | `bare` | `level1` | `chain` or `integrated` |
| --- | ---: | ---: | ---: |
| Evidence round | 45 | 49 | 52 |
| Small-parts round | 28 | 23 | 19 |

**The registered sample.** One Level 1 run from each task with a failed run after a passed test: 35 runs (21 in the evidence round, 14 in the small-parts round).

| Did the tests of the model examine the unmet requirement? | Runs | Share | 95 % interval |
| --- | ---: | ---: | --- |
| The tests missed it | 32 of 35 | 91 % | 78 to 97 % |
| The tests examined it with a wrong expected value | 0 of 35 | 0 % | 0 to 10 % |
| The records could not show it | 3 of 35 | 9 % | 3 to 22 % |

- The sample is from the 91 failed Level 1 runs with a passed last test (60 and 31). It says nothing about the other 73 failed runs.
- The sample has 32 false claims and 3 runs of the class "limit on wrong work". The tests missed the requirement in all 3 limit runs.
- **For the 32 false claims alone**, the tests missed it in 29 (91 %, 76 to 97 %), and the records could not show it in 3 (9 %, 3 to 24 %).
  The missed rule is stated in 24 of these 32 runs. In 14 of them, the model never opened the named folder.
- In 27 of the 35 runs, the request or a document states the missed rule. In 8 runs of the evidence round, the request was narrower than the hidden check, and a later version corrected it.
- In 14 of the 35 runs, the model never opened an input folder that a document names.
- Without the six corrected session scripts of the evidence round, the tests missed the requirement in 26 of 29 runs.

**Can ATLAS see missing verification with runtime information only?** In part. These signs need no hidden data. The values are Level 1 runs of the same tasks (81 failed, 113 delivered):

| Runtime sign | Failed runs | Delivered runs | Reading |
| --- | ---: | ---: | --- |
| No test | 35 | 35 | Weak. It fires in 31 % of the delivered runs |
| No test after the last change | 43 | 44 | Weak |
| Last test failed | 5 | 2 | Rare |
| A repeated failure | 18 | 15 | Weak |
| Passed last test and a claim | 35 | 75 | It goes with delivery |
| **A named folder was never opened** | **10** | **1** | Strong, but rare and post hoc |

**The sign "unopened folder"** fires in these runs (failed / delivered):

| Round | `bare` | `level1` | `chain` or `integrated` |
| --- | ---: | ---: | ---: |
| Evidence | 33 of 110 / 3 of 190 | 33 of 102 / 7 of 198 | 33 of 99 / 7 of 201 |
| Small parts | 13 of 83 / 10 of 153 | 18 of 62 / 5 of 174 | 12 of 57 / 4 of 179 |

- It is the only sign that names a concrete missing step. The model read a document, and the document says where more input is.
- In the evidence round, 28 of the 33 Level 1 runs are in the six narrow session scripts. Without these scripts in both rounds, Level 1 has 7 of 77 failed and 1 of 109 delivered runs (chance 0.033). In one of the three tasks, each run has the sign. So only two tasks with three failed runs give this value.
- So it is strong in **one family** of our development tasks. For other tasks the rate is not known. This is an overfitting risk.

**Did the evidence chain stop its request too early?** Yes as a behavior, and no as a defect.
The [registered design](evidence-chain.md#the-request-for-a-relevant-test) ends the request after any test that ran, or after three shell commands since the last change.

| State at the end of a `chain` run | False claim (76) | Limit on wrong work (22) | Delivered (201) |
| --- | ---: | ---: | ---: |
| A test ran after the last change, so the request stops | 42 | 3 | 92 |
| No test, but three shell commands, so the request stops | 9 | 8 | 14 |
| Neither, so the request can stay | 25 | 11 | 95 |

So in 51 of 76 false claims, an unrelated test or three commands had ended the request. In the other 25 the request could stay, and the model still claimed.
The [rule ask replay](rule-ask-replay.md) kept the request in each state, and the model reached the missed part in 1 of 66 states. So the early stop alone does not explain the missing gain.
The counts here come from the text of the commands. The earlier page counts five runs with the three-command stop among 22 runs with no test, by the state at the last request.

**Could a check of each requirement do better than the general request?** Hypothesis, not proven. The general request failed also when it named "each rule of the request and of the files".
A list of each requirement needs a model call that reads the request again. The model already read these rules and applied them wrongly or not at all. No record shows that it then finds the missed one.
A request that names **one concrete missing step** is a different case, and no stored test has it. Experiment 1 asks only if the model then opens the folder.

### C. Context and instructions

**Where can information get lost?** "Lost" is a confirmed behavior. It says nothing about the effect. The counts are runs of Level 1 in the evidence round and in the small-parts round, from the [parity page](client-errors-and-arm-parity.md).

| Step | User requirements | Constraints | Earlier execution results | Unresolved failures | Relevant earlier information |
| --- | --- | --- | --- | --- | --- |
| Client summary (client) | **lost** in the exact words: 108 and 90 runs. Single facts mostly kept | not known in other words | **lost**: 115 and 98 | **lost**: 44 and 34 | not known |
| Masking (ATLAS) | kept: 0 changed user messages | kept | **lost** for the request: 139 and 110 | **lost** for the request: 38 and 28 | lost when it is only in an old result |
| Form repair (ATLAS) | kept | kept | kept | kept | **lost**: the reasoning of the open turn, 28 and 23 |
| Formatting (ATLAS) | kept: 0 changes | kept: 0 changes | kept | kept | the last white space of reasoning only |
| Context management (ATLAS: context limit, slots) | kept | kept | kept, except by masking | kept, except by masking | returned reasoning that does not fit: at most 2 and 1 |

**The client summary.** After it, each later request has the system message and one user message with the summary.

- The complete typed request stays in full for all messages in 0 of 686 runs. The newest typed message stays in 25 to 35 %.
- Single facts stay mostly: 83 to 91 % of the typed values (numbers and names) are in the summary or the next message.
- Level 1 runs with at least one lost value: 19 of 56 failed and 16 of 59 delivered (evidence), 14 of 34 and 22 of 64 (small parts).
- In the same tasks, the mean share of lost values is 5 % in failed runs and 11 % in delivered runs. So **lost values do not go with failure**. This measure reads only numbers and names. It does not see a rule in words.
- A summary itself goes with failure in the evidence round (33 of 47 against 28 of 63, chance 0.003), and not in the small-parts round (18 of 34 against 26 of 50, chance 0.57). Long runs have more summaries. So the cause is not separated.

**Failed runs where a summary misses a requirement that is also unmet.** This needs reading. The author read 35 sampled runs and the 28 runs of the 14 pairs. Two runs are in both groups. So these are 61 runs, and 39 of them have a client summary.

| Runs that show it | What the summary did |
| --- | --- |
| Evidence 32 / seed 84 | Kept a cap, and dropped that the cap is a rule of the user |
| Evidence 27 / seed 81 | Did not record a temporary change of correct work, and said that the work is complete |
| Small parts 17 / seed 89 | Dropped the exact content of an output file. The model invented another content |
| Small parts 18 / seed 88 | Recorded a wrong number as a requirement, and dropped one file |

Two more runs (evidence 31 / 81, small parts 17 / 88) had the wrong rule before the summary, and the summary carried it on. So the count is 4 of 39 read runs with a summary. For all failed runs the count is not known.

**Masked requests for a summary.** ATLAS also masks the request in which the client asks for a summary. This is the written condition in `mask.go`, so it is a design and not a defect.

- 212 of 249 Level 1 requests for a summary fit the context without masking, but masking removed results from them.
- On average, about 15 tool results became one line each. So the model wrote the summary without these results. User messages stay complete.
- The share of lost typed values is about equal: 10.6 % in `bare` and 11.3 % in `level1` (evidence), 11.3 % and 14.4 % (small parts).
- So the loss is confirmed, and an effect on the summary or on delivery is not proven.
- The counts of runs with a summary differ by their rule. The flag of this page counts each run with a request for a summary (116 and 99). The parity page also needs a later request (115 and 98).

**Could the exact requirements stay?** The typed text has about 700 characters in a run, which is about 200 tokens. So the cost is small: about 200 prompt tokens in each request after a summary, and mostly cached.
The gain is **not known**. The single facts mostly stay, and the loss of values does not go with failure. No test kept the exact text.

**What ATLAS has and what the model sees.** ATLAS keeps no conversation. It sees each request and stores little between requests.

| Fact | Does ATLAS have it at run time? | Does the model see it? |
| --- | --- | --- |
| Original request | In each request before a client summary. Afterwards not, because ATLAS does not store it | Before the summary yes. Afterwards only in the words of the summary |
| Completed work | Only as tool calls in the request | Yes, until the summary. Masked results are one line |
| Open requirements | No. No part derives them | Only as its own reasoning or the summary |
| Client results | Yes, in each request until the summary | The three newest. Older ones are masked in a long request |
| Failed approaches | Only as results in the request | The same as client results |
| Current action | Yes, the newest tool call | Yes |
| Final claim | Yes, a reply with no tool call | It is the reply of the model. Nothing asks about it |

So the unused facts are: the exact typed text before a summary, a folder that a document names and nobody opened, and the newest failed result that masking removed.

### D. Masking

| Question | Answer |
| --- | --- |
| Is 5,806 against 1,176 tokens representative and controlled? | The means are correct. They are not controlled: the calls are at other positions of other runs |
| Real cost with the cache, for calls with matched positions | 5,120 tokens read for 441 necessary ones (evidence), 4,094 for 387 (small parts) |
| The same in time | 1,496 to 2,208 GPU seconds of 67,864 (2.2 to 3.3 %), and 1,434 to 2,008 of 59,511 (2.4 to 3.4 %) |
| Calls of a similar length (8,000 to 16,000 tokens, evidence round) | 5,007 tokens read and 3.1 s in a masked call, 387 and 0.6 s in a plain call. A full call is 11.4 s against 10.0 s |
| Effect on delivery | None shown. The [masking check](level-1-masking-check-results.md) gives 37 and 37 of 72. Level 1 delivers 77 and `bare` 72 in the 139 pairs with masking |
| Effect on reliability | **Established by the program**: a request above the context limit is made shorter before the engine can refuse it. 0 errors by a long request in Level 1 with masking, two in `bare` of the small-parts round |
| Effect on the cache | **Established by the program**: a change in an earlier message makes the engine read the text after it again |
| Effect on the context | Shorter prompts. 115 Level 1 and 151 `bare` runs used a client summary in the evidence round |
| Suppression of another part | Possible for the client summary and for the repair of a known failure. The loss is confirmed and the effect not proven |
| Selective start | Reasonable for requests for a summary that fit. It can also mask in larger steps, so that the prompt changes less often. Both save compute or keep information, and neither has evidence for more delivered tasks |
| Is a controlled experiment needed? | Not for the capability question. The whole cost is about 3 %. A test that decides a 3 % change is much larger than this cost permits |

The time of an unmasked request for a summary is not known. The earlier requests were also masked, so the cache differs.

### E. Incidental effects

The facts are from the [parity page](client-errors-and-arm-parity.md). It counts all 277 pairs of the small-parts round, with the partial seed 92.

| Group | Behavior | Pairs with this first difference (evidence, small parts) | Effect on the gain |
| --- | --- | --- | --- |
| Intentional capability | Return of cut reasoning, form repair | 16, 13 | **Enhances**. The gain of the return of cut reasoning is established in its [own test](cut-reasoning-return-results.md): 14 against 6 of 36 runs (chance 1/16). Its share here, about 8 of the net 34 runs, is an estimate |
| Intentional compute savings | Masking, fixed slots, saved start | 0, 0 | No gain in delivery is shown. Masking costs 2 to 3 %. The saved start was not active in these rounds. Its [own test](saved-start-repair.md) shows a shorter wait: 724 against 3,624 ms |
| Formatting and transport | The removed newline at the end of returned reasoning | 230, 219 | Saves GPU time by the cache: 1.2 and 1.5 % of the time of `bare`. Effect on delivery **not known** |
| Engine and caching | Different replies to equal requests | 9, 3 | **Not known** |
| Client and harness | Text of tool results, dates, the old harness rule | 41, 33 | **Explains** a part of the gain: 2 runs by the old rule |

- The newline is incidental and useful: the engine reuses its last reply in the cache. **No removal is proposed.** A behavior is not wrong because it was not planned.
- Level 1 generates 9.6 % fewer tokens in the evidence round. Calls that the output limit cut are 33 % of the saved tokens there, and 40 % in the small-parts round. The cause of the other part is not established.

## Timing of interventions

The values are Level 1 runs, failed / delivered. The same-task values are in [Flags in failed and delivered runs](#flags-in-failed-and-delivered-runs).

| Moment | Evidence (102/198) | Small parts (62/174) | Note |
| --- | ---: | ---: | --- |
| Premature completion: a claim on wrong work | 84 / – | 48 / – | By definition only in failed runs. Not observable |
| Repeated failed attempts | 23 / 18 | 11 / 16 | Observable, weak |
| Open requirements | 102 / 0 | 62 / 0 | Known only by the hidden check. The rate of observable open requirements is not known |
| Missing checks: no test after the last change | 48 / 70 | 33 / 73 | Observable, weak |
| Contradiction: a claim after a failed last test | 0 / not known | 1 / not known | Very rare |
| Contradiction: a last failed test in any run | 4 / 5 | 2 / 0 | Rare |
| Loops: cut replies in sequence | 4 / 0 | 0 / 1 | Rare after the return of cut reasoning |
| Loops: a repeated call | 89 / 133 | 53 / 126 | Normal work. No sign of failure |
| Incomplete work: limit on wrong work | 18 / – | 14 / – | The limit is observable |
| Too much work after correct work | 3 of 161 runs lost a passing state | 0 of 130 | Only tasks with one message. All 3 are at the token limit |
| Context limits | 0 | 0 | No Level 1 error |
| Output limit: a cut reply | 30 / 44 | 22 / 35 | Observable, and a tested recovery exists |

- **Work after correct work costs compute and not correctness.** In delivered runs with one message, 36 % (evidence) and 40 % (small parts) of the generated tokens come after the first passing state.
  ATLAS cannot see this state, because only the hidden check shows it. So this is no usable saving today.
- **The large losses are early and silent.** In all 14 both-failed pairs, the wrong reading was there in the first version of the work, or the missed rule was never read. Nothing later showed it to the model.

## Candidates

The OptiLLM comparison had three approved experiments. MARS is the multi-agent method of OptiLLM. CePO is its planning method. No item tested CePO itself. The [evidence chain page](evidence-chain.md) puts both out of its scope.

| Stored result | Question | Result |
| --- | --- | --- |
| [Reasoning budget](reasoning-budget-replay-result.md) | Does a limit for reasoning save cut replies? | Not needed: 30 of 32 replies are usable with a larger output limit |
| [Claim agreement](claim-agreement-replay-result.md) | Does agreement of samples find a wrong claim? | Not better than a control that knows only the task: +0.089 (−0.114 to +0.287) |
| [First change](first-change-candidates-results.md) | Do more candidates contain a better change? | Headroom 1.4 % and 5.6 %. No selector works |
| [Second change](second-change-candidates-results.md) | The same at the second change | Headroom 2.6 % (0 to 5.7) and 10.0 % (0 to 20.7). No selector works |
| [Collaboration in the style of MARS](second-change-collaboration-results.md) | Do criticism and synthesis help? | No difference. In 20 of 22 tasks no arm selects a good change. One task decides the result |

**Generation or selection?** The other seeds of a task show if the model can generate correct work at all:

| Failed Level 1 runs | Evidence | Small parts | Together |
| --- | ---: | ---: | ---: |
| In tasks that another Level 1 seed of the round delivers: a **selection** problem in theory | 47 | 34 | 81 (49 %) |
| In tasks that no Level 1 seed delivers, but another arm of the round delivers | 15 | 20 | 35 (21 %) |
| In tasks that no arm of the round delivers: a **generation** or task problem | 40 | 8 | 48 (29 %) |

- "No seed delivers" depends on the number of seeds. With four or five seeds, a task with a low rate can have no delivered run. So it is no proof that the model cannot generate the work.
- Theoretical headroom of a perfect selection between Level 1 seeds: 81 of 536 runs, 15.1 points. With the runs of all arms, 116 of 536 runs, 21.6 points.
- Of the 48 runs that no arm delivers, 25 are in five of the narrow session scripts. So 23 of 164 failed runs (14 %) are in other tasks that no arm delivers.
- Realistic headroom: **not known, and no stored selector reaches any of it**. Three kinds of selector failed: agreement, check scores and criticism.
- **Equal compute.** A second full try at equal tokens gives +7.3 % and +5.1 % at the first change, and +4.9 % and +4.3 % in the collaboration replay. The candidates give less, with one exception: +6.2 % on 12 new tasks at the second change. This estimate has no published interval.
  But a second full try also needs a selector, and it needs a second workspace. The client owns the workspace. So this is no option for ATLAS.
- **Client execution evidence.** It is the only evidence that is not text of the model. It tells if the tests of the model pass. In 32 of 35 sampled runs, these tests did not examine the wrong part. So it cannot select.
- **Start after a failure signal.** A failed last test is in 5 of 81 failed runs, and a repeated failure in 18 of 81 (15 of 113 delivered). Together, 20 of 81 failed and 16 of 113 delivered runs give such a signal. No test measured the recovery after it.

## Architecture: mechanisms not built, removed or inconclusive

The table has the 21 mechanisms that were not built, by [Gate G3](gate-g3.md), and each removed or inconclusive mechanism of the [inventory](pipeline-inventory.md).
A row can hold more than one mechanism when they share the same code, the same test and the same result.

- **Population** gives Level 1 runs of both rounds, failed / delivered. It is the group in which the mechanism can act, and not the group that it repairs.
- **Gain** is the realistic recoverable capability. "Not known" means that no record gives a value. A bound in points is theoretical, and it uses all 536 runs.
- **Cost** gives the compute cost first and the implementation cost second. "Tag" means that the code exists in a research tag. "New" means that no code exists. The sizes small, medium and large are estimates of the author.
- **Class** uses these words: ineffective idea, ineffective implementation, unsuitable experiment, underpowered experiment, needs another component, not decided. A part with a shown gain has the class "measured gain".

**No row proves that an idea fails.** So no row has the class "ineffective idea". The first version of this page gave it to two rows, and the challenge corrected them.
This page does not propose to restore these mechanisms or to build all of them.

### The 21 mechanisms that were not built

| Mechanism and purpose | Population | Evidence for | Evidence against | Did a test measure the intended behavior? | Can a defect or a missing part suppress it? | Gain | Cost | Class |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Corrective line after repeated failures**: one line to the model when the same command fails again ([#1178](https://github.com/inferstep/ATLAS/issues/1178)) | 34 / 34 with a repeated failure | The sign goes with failure: 18 of 81 against 15 of 113 in the same tasks | Half of the runs with the sign deliver without help | No | Nothing exists to suppress | Not known. Bound 6.3 points | Very small; small, new | not decided |
| **Hidden tools**: show fewer tools | Not known | None | The sister mechanism had 33 invalid calls against 30 ([screen](short-tool-view-screen.md)) | No. The result of the sister mechanism decided it | Yes: its rule depended on the short tool view | Not known | Saves prompt tokens; small, new | unsuitable experiment |
| **Plain-text file bodies**: write a file without the form of a tool call ([recount](write-defect-replay.md#recount-on-the-selected-model-file)) | 5 of 590 calls with a defect | 46 writes cut by the length in eleven record folders | The entry rule needed 2 %. It found 3 of 219, then 5 of 590 calls | No. Only the population was counted | No | Near 0 for this model file | Small; medium, new | not decided: the population is rare |
| **Agreement between candidates**: select by equal behavior ([#1192](https://github.com/inferstep/ATLAS/issues/1192)) | 81 failed runs in tasks that another seed delivers | None in ATLAS | Agreement of text samples: +0.089 (−0.114 to +0.287) against a control ([replay](claim-agreement-replay-result.md)) | No. The replay compared text, not behavior | Yes: it needs code execution and several workspaces. The client owns both | Not known | Some full candidates for each use; large, new | needs another component |
| **Relatedness record**: the class of each target ([replay](drift-event-replay.md)) | 5 of 137 failed runs with a drift | None | No code reads the record | No. It is only data | Yes: no reader exists | 0 alone | Very small; small, new | needs another component |
| **Drift event**: a sign that the run left its files ([replay](drift-event-replay.md)) | 5 of 137 failed runs | The script finds the event | Rare | The count: yes. An action on it: no | No action exists | Not known, and small by the count | Very small; small, new | not decided: the population is rare |
| **Path prior**: rank files by the newest calls ([session index](session-index.md)) | Not known | None | None | No | Yes: the index that used it is deleted | Not known | Very small; medium, new | needs another component |
| **Next-step hint**: name the next probable file ([replay](next-step-replay.md)) | 28.21 % of the steps | 67.57 % of the hints are correct | The rule needed 70 % correct on 40 % of the steps | The accuracy: yes. The effect on delivery: no | No | Not known | Very small; medium, new | not decided |
| **Working set**: keep the files in use in view ([drift replay](drift-event-replay.md)) | 5 of 137 failed runs left their files | None | Drift from the files is rare | No | Yes: the parts that covered it are deleted | Not known | Prompt tokens; medium, new | needs another component |
| **Self-check score**: token scores that tell if the work is correct ([bench](verifier-bench-result.md)) | 132 false claims | Share of correct orders 0.719 against 0.500 in a task ([reader test](verifier-reader-test.md)) | The bench failed: the route and the end of a turn did not pass. Only 47 of 218 outputs of the second step were good | Yes, offline. No live test | Yes: the runtime asks for no token scores ([ADR 0028](../../adr/0028-runtime-token-scores.md)) | Not known | One short read for each claim; medium, new | ineffective implementation for the tested forms, and in part unsuitable experiment: the bench also read 27 replies to a request for a summary and 18 cut replies |
| **End of a turn by the score** ([bench](verifier-bench-result.md)) | 132 false claims | None | This line of the bench failed | Offline only | Yes: it needs the self-check score | Not known | As the score; medium, new | needs another component |
| **Transcript exit gates**: check the final claim against facts of the request ([paper check](transcript-fact-paper-check.md)) | 132 false claims | The facts of 12 of 15 gates are in at least half of 20 requests | No gate has the facts in 18 of 20 requests | No. Only the facts were counted | Yes: a client summary and masking remove facts | Not known. Experiment 1 tests one rule of this type: a named folder that no call names. The same form can cover each named file | Very small; small for each gate, new | not decided |
| **Check sub-turn**: an extra turn in which the model checks its work ([#1191](https://github.com/inferstep/ATLAS/issues/1191)) | 132 false claims | None | A general request found the missed part in 1 of 66 states ([replay](rule-ask-replay.md)) | No | Yes: the client owns the turn and runs each command | Not known | One more turn for each claim; large, new | not decided |
| **Tool call that ATLAS composes**: start a test for the model ([#1178](https://github.com/inferstep/ATLAS/issues/1178)) | 66 / 118 with no test | No test goes with failure: 35 of 81 against 35 of 113 | The tests of the model miss the wrong part in 32 of 35 read runs | No | Yes: ATLAS does not know which test examines the missed rule | Not known | One call; medium, new | not decided |
| **Trial of a candidate by the client** ([#1192](https://github.com/inferstep/ATLAS/issues/1192)) | 81 failed runs in tasks that another seed delivers | None | The same 32 of 35 runs: the tests do not separate the candidates | No | Yes: it needs the candidate step, which is deleted | Not known | Some candidates and client time; large, new | needs another component |
| **Compaction answer from the ledger**: ATLAS writes the summary ([#1184](https://github.com/inferstep/ATLAS/issues/1184)) | 92 / 123 with a client summary | The loss of exact words and results is confirmed | In the same tasks, lost values do not go with failure | No | Yes: the ledger is deleted | Not known | Saves a model call; large, tag in part | needs another component |
| **Return of a removed result**: give a masked result again ([#1183](https://github.com/inferstep/ATLAS/issues/1183)) | 100 / 149 with masking | In a prototype, 18 repeated reads at 3 kept steps and 7 at 5 steps | The masking check gives 37 and 37 of 72 | No | No | Not known. 66 runs lose their newest failed result | Prompt tokens; medium, new | not decided |
| **Live answer text**: show the reply early ([#1178](https://github.com/inferstep/ATLAS/issues/1178)) | None | – | – | No | No | 0. It changes the display only | None; small, new | not decided: no capability purpose |
| **Learning from outcomes**: weights from earlier sessions ([#1195](https://github.com/inferstep/ATLAS/issues/1195)) | Not known | None | None | No | Yes: ATLAS does not see a true outcome | Not known | Small; large, new | needs another component |
| **PageRank on the session graph** ([#1195](https://github.com/inferstep/ATLAS/issues/1195)) | Not known | None | One step on the same graph added 0.0 points ([replay](context-replay-test.md)) | No | Yes: the index is deleted | Not known | Small; medium, new | needs another component |
| **Table of path probabilities** ([#1195](https://github.com/inferstep/ATLAS/issues/1195)) | Not known | None | None | No | Yes: the index is deleted | Not known | Small; medium, new | needs another component |

### Removed, off or inconclusive mechanisms

"Round N" is the [round with all nine parts](integrated-round-small-parts-results.md): 179 against 174 of 236 runs, +2.1 points (−3.8 to +7.6).
"Round C" is the [context method round](integrated-round-context-method-results.md): 20 against 25 of 54 runs. "Round E" is the [evidence chain round](integrated-round-evidence-chain.md): 201 against 198 of 300 runs, +1.0 point (−3.3 to +5.0).
None of these rounds separates its parts.

| Mechanism and purpose | Population | Evidence for | Evidence against | Did a test measure the intended behavior? | Can a defect or a missing part suppress it? | Gain | Cost | Class |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Masking** (on): shorter prompts | 100 / 149 | Shorter prompts. 0 errors by a long request | [Check](level-1-masking-check-results.md): 37 and 37 of 72. An early prototype had 23 against 29 of 72 | Yes | It can suppress others: the client summary and the newest failed result | 0 shown | 2 to 3 % of the GPU time | underpowered experiment |
| **Return of cut reasoning** (on): continue after a cut reply ([test](cut-reasoning-return-results.md)) | 52 / 79 with a cut reply | 14 against 6 of 36 runs, chance 1/16. 2 against 17 client stops after three cut replies | 33 failed Level 1 runs have it and still fail | Yes, on 12 public exercises | Yes: the earlier reasoning of the open turn stays hidden in 43 and 39 runs | The gain is already in the candidate. For the earlier reasoning: not known | A few prompt tokens; the larger return is small, new | measured gain |
| **Saved start** (on): a shorter wait for the first reply ([test](saved-start-repair.md)) | Each new session. It did not act in the two rounds | 724 against 3,624 ms | 66.7 % of the first replies change. No scored round has it | The wait: yes. Delivery: no | No | 0 expected. It is a gain in time | None; in the candidate | not decided for delivery. Isaac accepted it as the one exception of [Gate G3](gate-g3.md) |
| **Agent slot and one slot for each session** (on): keep the cache of a session ([slots](session-slots.md)) | Sessions at the same time | 84 against 162 s for two sessions | None | The time: yes. Delivery: no | No | 0 expected. It is a gain in time | None; in the candidate | not decided for delivery |
| **Private form repair** (on): correct a wrong form | 35 / 22 | It gives a correct form | No result compares delivery with and without it | The form: yes. Delivery: no | **Yes, confirmed**: the model does not see its failed reply. See [A](#a-reasoning-in-form-repair) | 0 expected from 18 read calls | Up to 2 calls; small | ineffective implementation |
| **Masking tuned**: keep five steps and not three results | 100 / 149 | Fewer repeated reads in a prototype: 7 against 18 | 8 harmed and 7 recovered pairs in round N | No. Only together with eight parts | No | Not known | Prompt tokens; small, tag | underpowered experiment |
| **Repeated tool call check** and **repeated output text check** ([replay](loop-gate-replay.md)) | 4 / 1 with two or more cut replies in sequence | 23 of 29 fresh loops stopped, no healthy reply cut | The check failed the frozen rule | The text check: yes, offline. The call check: no result of its own | The return of cut reasoning already removes most of these errors | Bound 0.7 points | Saves tokens; small, tag | not decided: the population is rare |
| **Reasoning loop check** ([first](reasoning-loop-check-gain-results.md), [second round](reasoning-loop-check-second-round-results.md)) | 52 / 79 with a cut reply | None | 41 against 39 of 72, and 35 against 37 of 66 | Yes | In round one, its repair call. Round two had none | Not known | Saves tokens; small, tag | underpowered experiment |
| **Silent reply check** ([count](silent-reply-check-measure.md)) | 1 of 113 requests | None | The rule needed 10 requests | No | No | Near 0 | Small; small, tag | not decided: the population is rare |
| **Text gates**: promised content, deferred reply, announced tool ([replay](text-gates.md)) | 0 of 1,128 replies | No harm | No match at all | No. They never acted | The reading rule can miss real cases: it misses 2 right ones | Near 0 on these records | Small; small, tag | not decided: the population is rare |
| **Ledger, obligations, state table and file copies** ([design](compiled-prompt.md)) | Not known | None | Prototype with three parts: 27 against 29 of 72. Rounds N and C | No. Only together with the compiled prompt | Yes: the packet starts only in long runs | Not known | As the compiled prompt; medium, tag | underpowered experiment, needs another component |
| **Compiled prompt**: replace old messages with facts ([design](compiled-prompt.md)) | A packet in 61 of 236 runs | None | Rounds N and C, and the same prototype | In part. Round C had six tasks with a narrow request, and no arm delivered them | Yes: it replaces the old messages and their reasoning. In one read run, the packet also named a completed step as the active one. See [Challenge](#challenge) | Not known | +3,484 GPU s in the pairs with a packet by both readings; large, tag | unsuitable experiment (round C), underpowered experiment (round N) |
| **Plan and active step** ([replay](plan-element-replay-results.md)) | 211 calls in round N | No harm: 7 invalid replies with it and 10 without it | 77 of 211 calls gave an invalid plan | No. More than a third of the plans were not usable | **Yes**: the invalid plans, and it acts only in a packet | Not known | 1,371 GPU s in 236 runs; medium, tag | ineffective implementation, underpowered experiment |
| **Session map, session rules, task cards** ([replay](session-scope-replay-results.md)) | Runs with several messages and a packet | No harm: 9 invalid replies with it and 12 without it. The map keeps the typed words | Rounds N and C | No. Only together with the compiled prompt | Yes: it acts only in a packet | Not known | About 200 tokens for the map; medium, tag | underpowered experiment, needs another component |
| **Session index, rank by text match** ([first](session-index-replay-results.md), [repaired](session-index-repaired-replay-results.md)) | Not known | The repaired rule: no harm by its registered rule. 12 invalid replies with it and 7 without it | The first form: **harm**, 16 invalid replies with it and 4 without it. Round N | In part: first replies only | Yes: a confirmed defect of the first form, later repaired | Not known | 2.7 s for each request; large, tag | ineffective implementation (first form), underpowered experiment |
| **Rank by typed match, rank by the graph step, static embeddings** ([replay](context-replay-test.md)) | 27 needs that the text match misses | None | 0.0, 0.0 points and 0 of 27 | No. The order changes nothing when each old part fits, and 26 of the 27 needs were removed before the ranking | Yes: that removal | Not known | Small; medium, tag | unsuitable experiment |
| **Reference without a name, recall on a miss** ([design](session-recall.md)) | Not known | No harm | Round N only | No | Yes: both need the packet and the index | Not known | Small; medium, tag | underpowered experiment, needs another component |
| **Short tool view** ([replay](short-tool-view-replay-results.md)) | All requests | 27 and 27 invalid replies: no harm | 33 against 30 in the screen | No. It acts in all 236 pairs of round N, so its effect is not separable | No | Not known | Saves prompt tokens; small, tag | unsuitable experiment |
| **Apply gate** ([replay](apply-gate.md)) | 56 edits that the client refused | It finds these edits | The model sees the refusal of the client and can correct the edit itself. Round N | No | The repair call has the loss of section A | Not known | One call; small, tag | underpowered experiment |
| **Parse check of a file (`SyntaxCheck`)** ([replay](apply-gate.md#the-parse-check-of-a-written-file)) | 24 bodies | It finds these bodies | No live test. Python only | No | The repair call has the loss of section A | Not known | One call; small, tag | not decided |
| **Session row repair** and **session rule gate** ([replay](session-gates.md)) | 0 of 210 writes, and 0 natural rules | The rule gate finds 1,022 of 1,022 planted calls | No natural case | No | The repair call has the loss of section A | Not known. These records have no case | One call; small, tag | unsuitable experiment: the tasks have no such case |
| **Work state, completion note**, and the **request for a test** of the chain ([design](evidence-chain.md)) | 66 / 118 with no test | None | Round E. The general request reached 1 of 66 states | In part. The request asks for a test, and not for the missed rule | The request stops after any test, by design. See [B](#b-verification-of-each-requirement) | 0 shown. +3 points are not excluded | +7.8 % GPU seconds; medium, tag | ineffective implementation, underpowered experiment |
| **Repair after a failed check**: PR-CoT, refinement loop, V3 parse check, stop rule after six failed checks ([ADR 0032](../../adr/0032-the-repair-stages-leave-release-4-0.md)) | 6 / 5 with a failed last test | None | Round E: 45 replaced repairs in 34 runs. At most 6 runs recovered, and at most 1 became worse | In part: a few cases, and not apart from the chain | **Yes, confirmed**: the repair call has the loss of section A | Not known | One call or more; medium, tag | underpowered experiment, ineffective implementation |
| **Candidate step** and its stages: probe, early exit, number of candidates, PlanSearch, DivSampling, budget forcing, selection ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)) | 81 failed runs in tasks that another seed delivers | Candidates hold 1.4 to 10.0 % more good changes | No selector reaches them. In 20 of 22 tasks no arm selects a good change | No. Experiment V1 is "Not tested" | **Yes**: no selector, no code execution, and a new conversation without the reasoning | Not known | Several times the tokens; large, tag | needs another component, underpowered experiment |
| **Connection of the score** ([#1152](https://github.com/inferstep/ATLAS/issues/1152)) | – | – | No score exists | No | Yes: it needs the self-check score | 0 alone | None; small, tag | needs another component |
| **Self-tests** and **sandbox test** ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)) | 14 of 277 files with a fault | It finds these faults | ATLAS runs no code of the model. This decision stays | Offline only | The client runs the commands | Not known | Large; excluded | not decided |
| **Corrective line after a drift event** ([replay](drift-event-replay.md)) | 5 of 137 failed runs | None | Rare | No | No | Not known, and small by the count | Very small; small, tag | not decided: the population is rare |
| **Profile drift event** ([#1182](https://github.com/inferstep/ATLAS/issues/1182)) | 0. The tests have one client version | None | None | No | The tests cannot show it | 0 on these tasks. It is a reliability part | None; small, tag | unsuitable experiment |
| **Exit gates that need the disk or a process** ([#1193](https://github.com/inferstep/ATLAS/issues/1193)) | Not known | None | The endpoint does not see the disk | No | Yes: the client owns the disk | Not known | Large; excluded | needs another component |
| **Evidence request** and **hold of a final reply** ([#1191](https://github.com/inferstep/ATLAS/issues/1191)) | 132 false claims | None | The general request: 1 of 66. The project owner removed both | No | The turn-by-turn architecture excludes them | Not known | One or more turns; excluded | not decided |
| **Geometric Lens** ([ADR 0014](../../adr/0014-the-lens-is-removed.md)) | Not known | None | 20 against 23 of 28 runs. The words alone are as good as the probe | In part. The review found eight defects in the training and the test | **Yes, confirmed**: these defects, and stored scores of 0.0 | Not known | 3 to 7 s for each candidate; large, excluded | ineffective implementation, underpowered experiment |
| **Checked facts** and **tool map** (off) ([replay](checked-run-replay.md)) | 91 / 248 with a passed last test | They read the result of a test | The hidden check passed at only 137 of 275 "passed" states. But only 5 of the 275 were real tests, and 4 of these were correct. Of 195 "failed" states, 175 were correct | No. Most states came from a script that was no test | Yes: the rule takes a script as a test | Not known | Very small; small, in the tree | unsuitable experiment, ineffective implementation |
| **Steering vector** (off) ([#239](https://github.com/inferstep/ATLAS/issues/239)) | Not known | None | None in release 4.0 | No | Yes: no vector exists | Not known | None; large, new | not decided |

**What the two tables show.**

- No mechanism has a test that measured its intended behavior alone, in live runs, with enough power, and then failed. So the plan has no proven dead idea. It also has no proven unused gain. One mechanism has a shown gain, the return of cut reasoning, and it is on.
- Five suppressing causes are confirmed: the removal of 26 of 27 needs before the ranking, the loss of text in the repair call, the invalid plans, the first form of the session index, and the defects in the tests of the lens.
- The largest class of failures is a false claim on wrong work. Only the check mechanisms can act there, and each one needs a fact that separates wrong work from correct work. No stored record gives such a general fact.

## Confirmed losses and their smallest repairs

These are facts of the code. None has a proven effect on delivery, and no test excludes an effect. This page changes no code and proposes no item for them before the decision.

| Loss | Place in the code | Effect | Smallest repair |
| --- | --- | --- | --- |
| The repair call shows the failed reply as empty when the model wrote it as reasoning | `services/proxy/internal/endpoint/form_request.go`, `repairBody` | The model must write its final answer again. 18 of 18 read calls. No file changed in them | Put the text of the failed reply into the private repair message |
| The repair call hides the reasoning of the open turn | The same function adds a user message. The chat template then hides the earlier reasoning | All repair calls of both rounds | No small repair. The larger correction adds about 2,000 tokens |
| ATLAS masks a request for a client summary also when it fits | `services/proxy/internal/endpoint/mask.go`, the condition for a compaction request. This is the written design | 212 of 249 such requests. About 15 results become one line each | Do not mask a compaction request that fits the context |
| After a cut reply, only the cut reply comes back. The earlier reasoning of the open turn stays hidden | `services/proxy/internal/endpoint`, the return of cut reasoning, and the chat template | 43 and 39 Level 1 runs | Return also the earlier reasoning of the turn. It adds prompt tokens |
| ATLAS masks the newest failed result of a command | `mask.go`, the rule of the three newest results | 66 Level 1 runs of both rounds. 38 and 28 by round | Keep the newest failed result. It needs a rule that reads failures |

A repair changes the release candidate. So each one has the cost of [Revise](#schedule-for-keep-and-for-revise), also without a capability experiment.

## Causal effect, correlation or consequence

Isaac asked for this table in the fourth part of his instructions of 2027-01-02.

| Finding | Class | Evidence | What would decide it |
| --- | --- | --- | --- |
| The pairs differ after one newline | **Not decided** for delivery. The newline as the place of the first difference is established | 230 of 300 and 219 of 277 pairs. 0 of 108 control pairs | Two arms, with and without the newline. 216 runs (14.6 GPU hours) show only a large effect. About 684 runs (45 GPU hours) show the observed difference |
| Invalid planning calls | Cost: **causal effect**, 1,371 GPU seconds for all calls. Delivery: **not decided**. They are not in the release candidate | 77 of 211 calls. At most 4 % of the token limit of a run | The nine parts with and without the planning call. The stored effect is too small for a test of an acceptable size |
| Overhead of the packets | **Mixed**: an effect of the selection, and a possible extra cost. Packets are not in the release candidate | +7,099 GPU seconds when the packet runs select the group, −62 when the Level 1 runs select it, +3,484 (31 %) in the pairs of both readings | Runs from the same state, with and without the packet |
| Missed explicit requirements | It is the **direct content of the failure**, and not a cause from outside. Why the model misses them is **not decided** | 27 of 35 read runs: the rule was stated. A named folder was never opened: 10 of 81 failed and 1 of 113 delivered runs of the same tasks | Experiment 1: the same states, with and without the name of the unopened folder |
| Inadequate verification | **Correlation**, weak. The comparison is in the same tasks, so a harder task does not explain it. A harder draw can | No test: 35 of 81 against 35 of 113. In 29 of 32 read false claims after a passed test, the tests missed the wrong part | A test with a forced check of the missed rule. No runtime fact can name this rule in general |
| Form repair suppresses useful reasoning | The loss is **established**. The low delivery of these runs is mostly a **consequence of the token limit** | 24 of 81 against 6 of 113 runs. Without the runs at the token limit: 2 of 55 against 3 of 109 | A replay of the 73 stored repair requests with and without the reasoning |
| Client summaries suppress requirements | The loss is **established**. The effect on delivery is **not decided** | Summaries in 51 of 81 failed and 54 of 113 delivered runs (chance 0.091; 0.003 and 0.57 for each round alone). Lost values are not higher in failed runs | Runs from the same state, with the exact typed text kept |
| Useful mechanisms hidden by other mechanisms | **Not decided** | The return of cut reasoning works with masking on. No mechanism has a live test without the others | A test of one part with one named failure |

The planning call and the packets are not on in Gate G3. So they cannot explain a result of Level 1.

## Leads of the factory lead

| Lead | Answer | Numbers |
| --- | --- | --- |
| Totals of the two rounds | **Confirmed** | 343 and 372 of 536 delivered. False claims 132 and 132. Limits 48 and 32. Errors 13 and 0 |
| Opportunity: recovery from cut or repeating replies | **Corrected**. The return of cut reasoning already uses most of it | 4 failed and 1 delivered Level 1 run have two or more cut replies in sequence, against 23 and 11 in `bare` |
| Opportunity: the exact words of the user after a client summary | The loss is **confirmed**. The gain is **not decided** | 0 of 686 runs keep all typed text. 4 of 39 read runs with a summary miss a requirement that is also unmet |
| Opportunity: a check of each requirement before the final claim | **Not decided** | The general request: 1 of 66 (0.3 to 8.1 %). One narrow runtime sign exists |
| Context method round: 20 against 25 of 54 | **Confirmed**. The cause is **not decided** | 7 harmed and 2 recovered pairs. 3 and 2 of them with a packet, 4 and 0 without one |
| ATLAS masks the request for a client summary | **Confirmed**. It is the written design. The effect is **not decided** | 212 of 249 requests fit without masking |
| Form repair: 13 against 19 delivered in 32 runs | The numbers are **confirmed**. The reading as harm is **corrected** | In 22 of the 32 runs, no repair reached the engine, because of the token limit |
| 20 of 22 tasks with no good change | **Confirmed** | One task has both outcomes that decide the comparison |
| Nine parts: no second reading of the 43 pairs | **Done** | The stored form is the table of this page. The challenge checks ten pairs |
| Nine parts: the 14 pairs that changed class | **Done** | Net 6 to delivered work and net 6 to limits. Cause not established |
| Nine parts: `ShortToolView` is not separable | **Confirmed** | It acts in 236 of 236 pairs |
| Nine parts: `MaskingTuned` is a pointer only | **Confirmed** | A margin of one pair |
| Nine parts: 7,099 GPU seconds and 77 of 211 plans pushed runs to the limit | The numbers are **confirmed**, the explanation is **corrected** | The control gives −62 seconds. Planning tokens are at most 4 % of the limit |
| Nine parts: the test of 41.2 GPU hours | **Not proposed** | Power 0.445 |

## Experiments

This page proposes **at most one** experiment: a replay of stored requests. It is not started, registered or built. Its result cannot change the decision to keep or to revise, because it does not measure delivery.

**Why the corrections of the confirmed losses are not experiments.** They come first by the order of the instructions. But no test of an acceptable size can show their gain in delivery:

- **Form repair**: in 18 of 18 read calls no file changed. A replay can show more correct forms. This is reliability and not capability.
- **Client summary**: 28 of the 39 read runs with a summary are Level 1 runs. In 4 of these 28, a lost requirement is also unmet. The same rate in all 92 failed Level 1 runs with a summary gives 13 runs, 2.4 points. This is a rough value, because the runs are no random sample.
  A round of 216 runs finds a gain of 5 points with a power of about 0.4. So the power for 2.4 points is far below 0.50.
- **Earlier reasoning after a cut reply**: 43 and 39 runs have the loss. No record gives a rate of recovery, so no power can be calculated.

### Experiment 1: name the folder that nobody opened

| Point | Value |
| --- | --- |
| Failure | The model read a document that names an input folder. It never opened the folder, and it ended with wrong work |
| Evidence | The sign is in 33 of 102 and 18 of 62 failed Level 1 runs, and in 7 of 198 and 5 of 174 delivered runs. In the same tasks: 10 of 81 against 1 of 113 (chance 0.004). For each round alone: 0.20 and 0.02 |
| Hypothesis | A line at the end of the newest message that names this folder makes the model open it |
| Difference from the failed general request | It acts only when the sign is there, and it names one concrete path from the documents. The general request named no concrete path |
| Realistic improvement | For delivery: **not known**. The scenarios are below. The stated gain of the replay is only that the model opens the folder |
| Uncertainty | The sign is post hoc. It is strong in one family of the development tasks. For other tasks and for real use, the rate is not known. In the evidence round, a part of these failures comes from task text that is corrected now |
| Possible regressions | It fires in 12 of 372 delivered runs. There it can cause unneeded work or an unneeded change |
| Implementation effort | Small: a reading rule for folder names in documents, one switch and tests. No user sees the line |
| Compute overhead | A few tokens for the line. The extra work after the line is not known |
| Design | About 50 stored failed states with the sign, and 12 delivered states with the sign. Three arms: no line, a general line, the line with the folder. Three seeds. About 560 replies |
| Comparison with the Gate G3 baseline | Yes. The arm "no line" is the Gate G3 configuration with no change. The other two arms add only the line |
| Comparison with `bare` | Not possible in this replay. The states come from Level 1 runs, so `bare` did not produce their history. The replay also measures no delivery, and the gain against `bare` is a gain in delivery. Only a live round can measure it, and the live stage is withdrawn |
| Enough unsolved tasks | Yes for the rule of four tasks of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md): failed Level 1 runs with the sign are in 8 tasks of the evidence round and 7 tasks of the small-parts round |
| Power | When the true share of opened folders is 60 %, the 50 states reach the limit of 50 % with a chance of about 0.94. This treats the states as independent. With about 11 tasks as the units, the chance is about 0.75 |
| Cost | About 3.8 GPU hours on the home card, with a limit of 5 hours. 0 dollars |
| Duration | 1 day |
| Success | The model opens the folder in 50 % or more of the failed states with the line, and more often than in both other arms. In delivered states, no more unneeded changes than with the general line |
| Stop | Each other result. No second wording is tried |
| Efficiency, consistency, reliability | The replay measures none of them. It reports the tokens of each reply apart |

- A session that read no hidden check must write the text of the line, and choose the states, the seeds and the limits.
- The evidence round used earlier task texts. Its stored states show if the model opens the folder. They cannot show delivery.

**The live stage is withdrawn.** The first version of this page also proposed a live round of 13 tasks with 16 seeds. The challenge showed that its power was too high, because it used only the p-value.
Success also needs a gain of +3.0 points in all 59 tasks. The command `power` of the script now uses both conditions.
It uses a paired test that changes the sign of each task by chance, 262 GPU seconds for each run, and a delivery rate of 6 of 10 for runs that opened the folder:

| Share of the failures that the line turns | 6 seeds: p-value alone / both conditions | 10 seeds | 16 seeds | Mean gain in all 59 tasks |
| ---: | ---: | ---: | ---: | ---: |
| 25 % | 0.15 / 0.08 | 0.19 / 0.03 | 0.27 / 0.01 | +1.1 to +1.2 points |
| 50 % | 0.34 / 0.28 | 0.45 / 0.24 | 0.63 / **0.17** | +2.3 points |
| 75 % | 0.53 / 0.50 | 0.70 / 0.60 | 0.86 / 0.68 | +3.4 points |
| 100 % | 0.75 / 0.74 | 0.86 / 0.85 | 0.96 / 0.95 | +4.6 points |

- Half of the failures gives a power of 0.17 with 16 seeds. This is below 0.50, so the instructions do not permit the proposal. More seeds make it worse, because the true gain is below the limit.
- **The gains are scenarios.** The rate of 6 of 10 pools the tasks, and its 95 % interval is 31 to 83 %. With this interval, the last row is +2.4 to +6.3 points. The theoretical bound is 18 of 236 runs, +7.6 points.
- The rate is not equal in the tasks. Runs that opened the folder are delivered in 6 of 7 cases in three tasks, and in 0 of 3 cases in two other tasks. Thirteen of the 18 failed runs with the sign are in tasks with no such delivered run.
- One task is delivered in 3 of 3 `bare` runs with the folder unopened. So opening the folder is not always necessary.
- The simulation has no harm by the line. A harm makes the power smaller.

**No second and no third experiment.** The other ideas have no runtime sign, no selector, no rate of recovery or no expected gain. The challenge named a replay of the 212 masked requests for a summary, about 5 GPU hours.
It can show if a summary keeps more facts. This is a question of information and not of delivery, so this page does not propose it.

## Recommendation

**Keep the release candidate of Gate G3.** Start the freeze, the soak test and the proof run with it.
The replay of experiment 1 can follow after the proof run. If Isaac wants it earlier, it costs at most 5 GPU hours and 0 dollars, and it does not change this recommendation.

The check of the repeated text (GF-1705) does not change this recommendation: exact repeats are rare in both arms of these rounds.
The model of the other provider also recommends to keep. Its strongest argument against it is: known losses stay in the candidate, and no scored round has the saved start.

### The eight questions

1. **What prevents a larger gain?** The model finishes wrong work. This is 132 of the 164 failed Level 1 runs. In 82 of them, its last test passed. In 29 of 32 read runs of these, the tests did not examine the wrong part. ATLAS sees no general sign of this at run time.
2. **How much is realistically addressable?** **Not known.** No stored test of a remedy gives a rate for a large class. The one narrow sign has scenarios: +2.3 points when a line turns half of its failures, and +4.6 when it turns all. The theoretical value for all tasks that some arm delivers is 21.6 points, but no known selector or sign reaches it.
3. **Which failures come from the model, and which from ATLAS?** Most wrong work starts in the first reading or the first version of the model. This is in the records, and it is no proof of a limit of the model.
   Five losses in ATLAS and one loss in the client are confirmed. No controlled test shows that one of them decreased delivery, and none excludes it.
   About 38 of the 102 failures of the evidence round come at least partly from the task text.
4. **Is the original architecture exhausted?** No. At least nine planned mechanisms have no measurement at all, and many removed ones had only a test together with others. But none of them has evidence of a gain, and the largest failure class needs a fact that none of them supplies.
5. **Which three interventions have the strongest evidence?**
   First, a line that names the unopened folder (experiment 1). It has a runtime sign.
   Second, the return of the full reasoning after a cut reply. The part that exists has a measured gain, and 43 and 39 runs still lose the earlier reasoning.
   Third, more information in long runs: no masking of a request for a summary that fits, the exact typed text, and the newest failed result. The losses are confirmed.
   The gain of each one in delivery is not known. The repair call that shows the failed reply is a correction for reliability, and not one of the three.
6. **Improve the candidate before the confirmation?** No. No intervention has a measured gain. The best one has a scenario value below the smallest useful gain of +3.0 points, unless it turns about two thirds of its failures. It was also found on the same tasks that would test it.
7. **What are the added cost and the added time?** Revise adds at least about 7 days and about 90 GPU hours on the home card, plus the time for new tasks. See the next table.
8. **What shows diminishing returns?** For one group of mechanisms: a live test with a power of 0.70 or more, and an upper limit of its gain below +3.0 points. That is the smallest useful gain of ADR 0027. This rule also works when Isaac keeps the candidate.
   **By this rule, diminishing returns are not shown today.** The nine parts gave +2.1 points (−3.8 to +7.6). The evidence chain gave +1.0 (−3.3 to +5.0) for 7.8 % more GPU time. Both upper limits are above +3.0.
   Three other results point to it: the general request reached 1 of 66 states, three rounds with other output limits gave no gain, and three kinds of selector failed.

### Schedule for keep and for revise

The hours of the home card are hours of the booking. They are the GPU seconds times 1.171, by the [measured ratio](small-parts-loss-classes.md) of the small-parts round. A day has 21.7 of these hours.

| Step | Keep | Revise with the line of experiment 1 |
| --- | --- | --- |
| Replay | – | 1 day, at most 5 hours |
| Build and review of the change | – | 2 days. This is an assumption with no measured basis |
| New tasks of another family, by a session that read no hidden check | – | Needed, because the sign comes from the development tasks. The time is not known |
| Live round | – | At least 45.3 hours, 2.1 days. This is the size of the withdrawn stage. Its power is too low for the likely gain, so a useful round is larger |
| Repeat of the comparison of Gate G3, 236 runs in each of two arms | – | 40.2 hours, 1.9 days |
| Regression checks: full test suite, harm replay, client acceptance | Done for the baseline | Again. Included in the days above |
| Freeze and tag | Once | Once, after the new gate |
| Soak test | 3 days | 3 days, later |
| Proof run | 12.9 days at home, or 1.74 days on four rented cards | The same |
| **Added time before the proof run** | **0** | **At least about 7 days, plus the new tasks** |
| **Added cost** | **0** | **At least about 90 hours at home and 0 dollars. A rented live round costs about 8 dollars, and the other steps stay at home** |

- The soak test must not start before the change is complete. If it starts earlier, it must start again.
- **Room of the rental limit.** 66.68 of 200 dollars are spent. The plan with a rented proof run and the two public benchmarks needs 150.55 to 177.14 dollars in total. So 23 to 49 dollars are left, and both choices fit.
- **Risk of keep**: the confirmed losses stay in the candidate. No scored round has the saved start, which changes 66.7 % of the first replies. No round compared the full candidate with `bare`.
  The proof run can also show a gain that is too small. A later change then needs a new registration and a new run.
- **Risk of revise**: more time for a gain that is not known, an overfit to one task family, and a new gate for the complete candidate.
- **Cost of a repair of the confirmed losses alone**: each repair changes the candidate, so it needs the repeat of the gate, 40.2 hours. Their gain in delivery is not known. So this page does not recommend it now.

### Decision of Isaac

**Keep.** Isaac decided this on 2027-01-02. This is his complete reply:

> Keep.
>
> I approve retaining the current Gate G3 configuration for V4.0 and proceeding toward confirmation under the separately approved experimental design.
>
> Capability improvement remains a primary objective of ATLAS. Efficiency, consistency and reliability remain important complementary objectives.
>
> Preserve the complete findings of GF-1711, GF-1704 and GF-1705, including the independent challenge, unresolved hypotheses, proposed experiments, estimated costs and limitations, as the research foundation for V4.1.
>
> Defer the optional five-hour replay and additional capability experiments to V4.1. Do not initiate them now.
>
> Ensure the V4.0 research documentation explicitly distinguishes improvements in successful delivery from improvements in underlying reasoning, distinct task coverage, error recovery and verification quality. Do not attribute gains to individual mechanisms without supporting evidence.
>
> Document the known weaknesses transparently for the eventual white paper and public research materials.
>
> Continue addressing material correctness, security and experimental validity defects through the existing review process.
>
> Create no additional investigation or workstream through this item. Preserve the existing experimental integrity requirements and $200 rental ceiling.
>
> This decision resolves the candidate selection question. Existing owner holds remain under my control.

The Gate G3 configuration at commit `7b14148c` goes to the freeze, the soak test and the proof run under the separately approved design. The start of each step stays with Isaac.
The recommendation above says that the replay of experiment 1 can follow after the proof run. Isaac deferred it to V4.1.

## What improved and what did not

These are results on development tasks ([class 1](../README.md#evaluation-classes)). Only the proof run can confirm a gain.
The table compares Level 1 with the bare engine in the evidence round and the small-parts round, 536 runs in each arm.

| Kind of improvement | Finding | Evidence | What is not shown |
| --- | --- | --- | --- |
| Successful delivery | More delivered runs | [372 against 343 of 536 runs](#number-and-shares) | A confirmed gain. In the evidence round alone, the delivery rate shows [no clear change](level-1-against-bare.md#results-level-1-against-bare): +2.7 points (-1.3 to +6.7) |
| Underlying reasoning | Not measured. No measurement shows an improvement | Both arms use [the same model file and the same engine settings](client-errors-and-arm-parity.md#parity-of-the-two-arms) | The causes inside the model. The records show [what the model did, and not why](#what-this-page-does-not-show) |
| Distinct task coverage | No improvement shown. The records show more reliable delivery, and no larger set of solvable tasks | Small-parts round: [52 tasks against 53, of 59](#more-delivered-runs-but-not-more-distinct-tasks). Evidence round: [49 against 48, of 60](integrated-round-evidence-chain.md#results). In the small-parts round, [17 of the 21 additional runs](#more-delivered-runs-but-not-more-distinct-tasks) are in tasks that the bare engine also solves with some seed | That the coverage is equal. The measure is [weak](#more-delivered-runs-but-not-more-distinct-tasks): one lucky run moves it |
| Error recovery | The clearest difference | [Errors: 0 against 13. Stops at a limit on wrong work: 32 against 48](#number-and-shares) | Recovery from wrong work. [36 false claims of the bare engine are delivered in Level 1, and 29 delivered runs of the bare engine are false claims in Level 1](#number-and-shares) |
| Verification quality | No improvement shown | [132 false claims in each arm](#number-and-shares). In [82 of the 132](#number-and-shares) of Level 1, the last test of the model passed. In [29 of 32 read runs](#b-verification-of-each-requirement) of this group, the tests did not examine the wrong part | That a request for one concrete missing step helps. [No stored test has such a request](#b-verification-of-each-requirement) |

**Which gain belongs to which mechanism.** Only the return of cut reasoning has a measured gain in delivery of its own: [14 against 6 of 36 runs](cut-reasoning-return-results.md), one-sided p = 1/16. This test used 12 public exercises with 3 seeds.

A separate count uses the three rounds with this part on. There, Level 1 delivered [a net of 34 more runs](client-errors-and-arm-parity.md#delivery):

- 8 are probably creditable to the return of cut reasoning. This is an estimate and not a proven gain.
- 4 have no known cause.
- 2 come from the old harness rule.
- 20 cannot be separated.

Do not mix this net of 34 runs in three rounds with the 536 runs of two rounds in the table.

## Known weaknesses

- **Finished wrong work.** ATLAS has no general sign of it at run time. It is the largest class: [132 of the 164 failed Level 1 runs](#number-and-shares).
- **Losses of information.** The [five confirmed losses](#confirmed-losses-and-their-smallest-repairs) stay in the release candidate. Their effect on delivery is not known.
- **Masking.** It costs [2 % to 3 % of the GPU time](client-errors-and-arm-parity.md#the-cost-of-masking) of Level 1.
- **Client summaries.** After a client summary, the original task message is [no longer in the next request](client-errors-and-arm-parity.md#lost-context). The client does this, in both arms.
- **The complete release candidate.** [No round compared it with the bare engine](gate-g3.md#limits-of-this-gate), and [no scored round has the saved start](#schedule-for-keep-and-for-revise).
- **Repeated text.** In the timed public Aider sample, [22 of 23 stored replies](public-benchmark-suite.md#the-repeated-text) repeated text until the context was full. This occurred in both arms, and the full cause is not known.
- **Narrow evidence.** The results of the table come from [one model file, one client and the development tasks](integrated-round-evidence-chain.md#limits) of this project.
- **Task text.** About [38 of the 102 failed Level 1 runs](#causes-of-wrong-work-across-the-classes) of the evidence round are at least partly a defect of the task text.

## Foundation for V4.1

Isaac deferred the replay and all further capability experiments to V4.1. None is started, registered or scheduled.
These pages keep the findings:

- **This page (GF-1711):**
  - the [challenge](#challenge), with the point that stays in dispute;
  - the [causes that are not decided](#causal-effect-correlation-or-consequence);
  - the [remedies that no stored test measured](#detection-recovery-and-headroom-of-each-class);
  - [experiment 1](#experiment-1-name-the-folder-that-nobody-opened), with its cost of about 3.8 GPU hours (limit 5 hours, 0 dollars), and the withdrawn live stage;
  - the [review of the architecture](#architecture-mechanisms-not-built-removed-or-inconclusive) and the [limits](#what-this-page-does-not-show).
- **Client errors and parity of the two arms (GF-1704):** [six tests with their GPU hours and dollars](client-errors-and-arm-parity.md#for-the-capability-review), and [the limits of that page](client-errors-and-arm-parity.md#what-this-page-does-not-show).
- **Public benchmarks (GF-1705):** [the repeated text](public-benchmark-suite.md#the-repeated-text), with what the check did not separate.

One rule stays in force. The [sessions that read hidden checks or grades](#protected-facts) must not write the text of experiment 1. They must not choose its states, tasks, seeds or limits.

## Challenge

| Point | Value |
| --- | --- |
| Provider and models | Google. `gemini-4-neon-high` read the ten pairs. `gemini-4-neon-xhigh` made two reviews: one of the numbers and one of the reasoning |
| Date | 2027-01-02 |
| First try | A model of OpenAI stopped at a usage limit and gave no result |
| Input | The draft of this page, the data file, the script and the public pages. For the ten pairs also their development run records and the names of the unmet requirements. No hidden test, no reference solution and no sealed record |
| Isolation | Each run had an own closed folder with only these files |

**Recalculation.** The reviewer wrote its own program. The class totals of all six arms (1,608 runs) agree with this page. The flags, the pairs and the GPU seconds also agree, except for the findings below.
This was before the correction of "no claim". The correction changed no loss total, and the author calculated the changed values again with the script only.

### The ten pairs

The rule in the first commit of this page fixed the ten pairs. Each new form was complete before the comparison with the earlier form.

| Field of the form | Equal |
| --- | ---: |
| First difference | 10 of 10 |
| The difference comes before another act | 10 of 10 |
| Act of a part before the deciding step | 10 of 10. In 5 of them, only the words differ |
| Group of the cause by the rule | 10 of 10 |
| Suspected defect | 9 of 10 |
| Last check of the model | 7 of 10 |
| Unmet requirement | 7 of 10 |
| Class of the cause | 8 of 10 |

- **Last check** (15/91, 27/91, 54/88): in 15/91 the new reading is correct, a check expected a wrong value. In the other two, the readers use the word "none" differently.
- **Unmet requirement** (27/91, 36/89, 38/90): both readings fit. The author did not read 38/90 again in detail. **This stays open.**
- **Class of the cause** (15/91, 44/89): "not established" against "other parts excluded". The parts acted only later, so the second class follows from the definition. No total of this page uses this field.
- **Suspected defect** (54/88): the new reading found one, and the author confirmed it in the records. The packet of the compiled prompt removed the text of an edit, and it named a completed step as the active one.
  The model then repeated work until the token limit. The loss is established. Its effect on delivery is a hypothesis. This part is not in the release candidate.
  A count of equal calls with no edit between them shows no general pattern: 16 runs of `level1` and 15 of `integrated` have five or more.

### Findings on the numbers

| No. | Weight | Finding | Answer | Change |
| ---: | --- | --- | --- | --- |
| 1 | High | The power leaves out the limit of +3.0 points | Accepted | Table with both conditions |
| 2 | High | The simulation pools unequal tasks and has no harm | Accepted | The limits are named. The live stage is withdrawn |
| 3 | Medium | +4.6 points is an estimate and no upper bound | Accepted | Interval +2.4 to +6.3, theoretical bound +7.6 |
| 4 | Medium | The evidence chain had 45 replaced repairs and not 5 | Accepted | Two places corrected |
| 5 | Medium | The result of the repaired session index is reversed | Accepted | Corrected. Each such row now names the side |
| 6 | Medium | 80 and 99 are runs and not calls | Accepted | Runs and calls are both given |
| 7 | Medium | Sixteen flags, not independent rounds, and one constant task | Accepted | Corrected in the rules, in the table and in section B |
| 8 | Medium | GPU hours and booking hours are mixed | Accepted | The schedule uses booking hours |
| 9 | Medium | A power of 0.7 needs 2.5 times the hours | Accepted | Corrected |
| 10 | Medium | An interval belongs to another number | Accepted | Corrected |
| 11 | Medium | 1,389 seconds do not agree with the source page | Accepted | 1,371 seconds in each place |
| 12 | Medium | A table counts 277 pairs, with the partial seed | Accepted | The table says so |
| 13 | Medium | Two chances treat pairs of one task as independent | Accepted | 0.19 and 0.11 in place of 0.18 and 0.09 |
| 14 | Medium | Flags and published counts use different rules | Accepted | Both counts and both rules are named |
| 15 | Low | Two sentences are not clear | Accepted | Rewritten |

### Findings on the reasoning

| No. | Weight | Finding | Answer | Change |
| ---: | --- | --- | --- | --- |
| 1 | High | Runs at the token limit with correct work count as delivered, and the page hid this | Accepted | New definition, and a table with both ends. With a normal end, the chain and the nine parts have no lead |
| 2 | High | The text of the harness at the token limit counts as a claim of the model | Accepted | Script and data corrected. 53 flags and 31 classes changed, and no loss total |
| 3 | Medium | "False claim" is a proxy and not a read statement | Accepted | The class has this note, with the blind counts 122 and 117 |
| 4 | High | The realistic headroom of 2 points has no measured basis | Accepted | It is "not known". The values are scenarios |
| 5 | High | "No seed delivers" makes the model look worse than it is | Accepted | Table with the other arms: 48 of 164 and not 83 |
| 6 | Medium | Remedies are missing | Accepted | Table of remedies without a test |
| 7 | High | "Level 1 changes nothing in this class" is wrong | Accepted | Table of the changes from `bare` to `level1` |
| 8 | High | The reading of the nine parts hides opposite effects and an extra cost | Accepted | Table by end and by kind of task. The cost is "mixed" |
| 9 | High | The association of form repair is the token limit | Accepted | Table with and without the token limit |
| 10 | Medium | The reading of the client summary is too broad | Accepted | Values for each round |
| 11 | Medium | The early checks are softer on this page than in their records | Accepted | The registered result "below" is named. Masking "alone" does not explain it |
| 12 | Medium | Each round needs its own values | Accepted | Three columns in the table of the same tasks |
| 13 | High | Some statements are stronger than the evidence | Accepted | The limit of the 35 read runs, and "no controlled test" in place of "no failed run" |
| 14 | Medium | Some effects are stronger than the page says | Accepted | Established: the gain of the return of cut reasoning in its own test, the shorter wait, and two effects of masking on length and cache |
| 15 | High | Two rows have the class "ineffective idea" without a fit test | Accepted | No row has this class now |
| 16 | Medium | Active mechanisms are missing in the tables | Accepted | Three rows added |
| 17 | High | The power of the live stage is below 0.50 | Accepted | The live stage is withdrawn |
| 18 | High | The recommendation leaves out the power of the proof run, the saved start and new tasks | **Accepted in part** | Saved start, new tasks and the rule for diminishing returns are in. The power of the proof run is **not** in, see below |

**What stays in dispute.** The reviewer wants the power of the proof run in the recommendation (finding 18). The author did not add it.
The instructions of this work permit the page of the [proof-run power](proof-run-power-final.md) only for the cost and the time. That page also uses calibration results, and this page must not use them to choose.
So Isaac must read the chance of success of the proof run on that page, and not here.

**What the reviewer attacked and did not change:** silent wrong work is the largest class, exact repeats do not explain these rounds, the ceiling of short tasks is real, and Level 1 is more reliable and not broader.
It also agrees that the original architecture is not exhausted.

**What it could not check:** the raw records of the 35 read runs and the 14 pairs, and the product code. So these readings have one reader.

## Protected facts

- This page used no outcome of the sealed confirmation tasks, no calibration record and no calibration total to choose a mechanism. [Gate G3](gate-g3.md) and the [parity page](client-errors-and-arm-parity.md) show some calibration numbers. This page does not use them.
  The page of the [final proof-run power](proof-run-power-final.md) gives only the cost and the time.
- The author did not open the page that compares the sealed tasks with the development tasks.
- The baseline is the Gate G3 configuration at commit `7b14148c7cdfab7c9ada10a2a1c222207575b1c5`. It did not change.
- This work changed no product code, switch, default, benchmark task, success rule or earlier result page. No removed mechanism came back.
- No model ran on a GPU for this page, and no machine was rented. The stored archives did not change.
- **Sessions that read hidden checks or grades**: the session of GF-1711 (this page), the sessions of GF-1523 and its review, the session of GF-1548, and the sessions of the [rule ask replay](rule-ask-replay.md).
  These sessions must not write the text of experiment 1 and must not choose its states, tasks, seeds or limits.

## What this page does not show

- It shows no effect of a change. Each estimate of a gain is a calculation from stored runs.
- The causes inside the model are not separated. The records show what the model did, and not why.
- The unopened folder is a post hoc sign on development tasks.
- The reading of the 35 sampled runs and of the 28 runs of the 14 pairs is the work of one reader.
