# Capability gap before the proof run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2027-01-02.
This page asks why Level 1 does not deliver more, and which part of the gap a change of ATLAS can close.
It uses stored development records only. No model runs for this page.

## Short answer

**State: draft.** The challenge by another model provider is open. It can change each conclusion.

- **The gap.** In the two largest rounds, Level 1 delivered 372 of 536 runs, and the bare engine delivered 343. Level 1 removed 13 errors and 16 stops at a limit. Both arms have 132 runs that claim complete work with wrong work.
- **The reason for most failures.** The model misses a stated rule in its first reading, and its own tests do not examine this rule. This was so in 32 of 35 read runs. ATLAS has no general sign of it at run time.
- **Defects of ATLAS.** Four losses of information are confirmed in the code. No record shows that one of them cost a delivered run.
- **Realistic headroom.** One narrow sign exists: a document names a folder, and the model never opened it. A line to the model could give about 2 points more delivered runs, with an upper bound of 4.6 points. Of the 164 failed runs, 83 are in tasks that no seed delivered.
- **The nine parts.** 24 recovered and 19 harmed pairs agree with chance. The 12 fewer false claims became 6 delivered runs and 6 stops at a limit.
- **Recommendation.** Keep the release candidate. Offer one experiment in two stages. Its first stage costs at most 5 GPU hours and 0 dollars.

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
- **Delivered run**: a run with correct final work and a normal end. **Failed run**: each other run.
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
- Fifteen flags give about one value below 0.05 by chance alone. The page says so for each such value.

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
After the first count, the author added one flag, one calculation and one count. No class, total or earlier flag changed.

- **Unopened folder**: a Markdown file that the model read names a folder, and no user message and no tool call names this folder.
  The reading of failed runs gave the idea. So the flag is post hoc, and it has an overfitting risk.
- The command `power` of the script calculates the power of the proposed test. The reason is that a reader must be able to repeat the numbers.
- **Exact repeats**: the number of stored replies in which `periodic_run` finds an exact repeat at the end of the reasoning. The reason is the check of the repeated text, which came after the first count.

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
| 18 | 89 | delivered | limit, claim before | reply to an equal input | – | MaskingTuned, PlanElement, packet | none | unfinished work | not established |
| 18 | 91 | delivered | false claim, no record | reply to an equal input | – | MaskingTuned | none | stated rule of the request | not established |
| 26 | 91 | delivered | limit, claim before | reply to an equal input | – | – | did not cover the wrong part | unfinished work | other parts excluded |
| 27 | 89 | delivered | error | reply to an equal input | – | – | did not cover the wrong part | error after cut replies | other parts excluded |
| 27 | 91 | delivered | false claim, passed | reply to an equal input | MaskingTuned, PlanElement, SessionRank, SessionScope, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 31 | 91 | delivered | limit, claim before | reply to an equal input | MaskingTuned | – | showed the failure | unfinished work | not established |
| 36 | 89 | delivered | limit, claim before | reply to an equal input | – | – | none | unfinished work | other parts excluded |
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
| 34 | 90 | limit, claim before | delivered | reply to an equal input | – | – | did not cover the wrong part | unfinished work | other parts excluded |
| 36 | 88 | limit, no claim | delivered | reply to an equal input | – | – | none | unfinished work | other parts excluded |
| 38 | 90 | limit, no claim | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | unfinished work | not established |
| 40 | 88 | false claim, passed | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | stated rule of the request | not established |
| 40 | 89 | false claim, passed | delivered | reply to an equal input | ApplyGate, PlanElement, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 44 | 89 | false claim, passed | delivered | reply to an equal input | – | packet | did not cover the wrong part | stated rule of the request | not established |
| 46 | 89 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 47 | 91 | limit, claim before | delivered | tool result | – | – | none | unfinished work | other parts excluded |
| 48 | 89 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 48 | 91 | false claim, passed | delivered | reply to an equal input | – | – | did not cover the wrong part | stated rule of the request | other parts excluded |
| 50 | 91 | false claim, passed | delivered | reply to an equal input | – | PlanElement, SessionRank, SessionScope, packet | did not cover the wrong part | stated rule of the request | not established |
| 52 | 88 | false claim, passed | delivered | reply to an equal input | PlanElement, SessionScope, packet | – | did not cover the wrong part | stated rule of the request | not established |
| 53 | 89 | false claim, passed | delivered | reply to an equal input | ApplyGate, MaskingTuned | – | did not cover the wrong part | stated rule of the request | not established |

This build opened none of the 43 pairs again, because the stored form has each field of this table.
The challenge reads ten of them again. See [Challenge](#challenge).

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

- **Real improvement**: at most a net of 6 runs. An equal split of 30 changed pairs gives 18 or more with a chance of 0.18 (one-sided). So this part is not shown.
- **Change of class**: a net of 6 runs. An equal split of 14 pairs gives 10 or more with a chance of 0.09. So this part is not shown either.
- **Chance difference of equal passes**: two equal passes differ in 4 of 108 pairs, 3.7 % (0.9 to 7.4 %). In 236 pairs, this is about 9 pairs (2 to 17). The round has 43 changed pairs, because `ShortToolView` changes the first request and each pair is then two separate draws. So the 3.7 % is too small as a measure of chance here, and the tests above use equal splits.
- The full result of the round is +2.1 points (−3.8 to +7.6), p = 0.28.

Five of the 14 pairs met more requirements in `integrated` and still failed. One pair met fewer. This is a partial improvement inside failed runs, and it delivers nothing.

### What could offset a possible gain

| Possible offset | Result | Kind of statement |
| --- | --- | --- |
| Compute overhead of the packets | The 61 pairs with a packet use 7,099 more GPU seconds. This number is mostly a selection effect, see below | Correlation |
| Invalid planning calls | 77 of 211 calls gave an invalid plan. All calls cost 1,389 GPU seconds. The output is 23,174 tokens, at most 4 % of the limit in a run | Observation. Effect on delivery not proven |
| Context use | The packets add prompt tokens. The run limit counts only generated tokens. So packets do not use up the limit | Confirmed behavior |
| Masking | `MaskingTuned` masks less. The count rule points to it with a margin of one pair: 8 harmed and 7 recovered with it, 11 and 17 without it | Pointer, not a cause |
| Lost reasoning | `integrated` has 55 repairs in 35 runs. 44 of the 55 are in delivered runs. Each one hides the reasoning of the open turn | Loss confirmed. Effect on delivery not proven |
| Client summary | 80 summary calls in `integrated`, 99 in `level1`. 11 of the 14 both-failed pairs have a summary in each arm | Loss confirmed. The reading follows it to an unmet requirement in single runs only |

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

When the `level1` run selects the group, the extra cost is gone. The same selection in the other direction gives a saving of the same size.
So the 7,099 seconds do not show that the packets make the runs longer. The difference of the whole round is +6,181 seconds.

**Where the 7,099 seconds are:** work calls +5,327 (75 %), planning calls +1,389 (20 %), form repair +472 (7 %), client summaries and title calls −89.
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
| The nine parts reduce wrong finished work | Not decided | Half of the change is a change of class. Both halves are inside chance |
| `MaskingTuned` harms delivery | Correlation | Margin of one pair in View 1. No run from the same state |
| `ShortToolView` changes the first reply | Confirmed behavior | It changes the first request. The effect on delivery is not separable |
| Packets cost 7,099 GPU seconds | Corrected | Mostly the selection of long runs |
| Planning calls cost 1,389 GPU seconds | Established | Rule 2: ATLAS starts these calls |
| Planning tokens cause limit failures | Not proven | At most 4 % of the limit |
| Form repair hides the reasoning of the open turn | Established loss | The [parity page](client-errors-and-arm-parity.md) shows it in the code and in each request |
| This loss decreases delivery | Not proven | No run from the same state |
| A client summary loses requirements | Established loss | See [Context and instructions](#c-context-and-instructions) |
| The newline and the cache change the delivery | Not proven | See [Incidental effects](#e-incidental-effects) |

### Selective start or a smaller combination

**Neither justifies a controlled experiment now.**

- No part has a group of pairs in which its act goes with a gain larger than chance. So no evidence names a start signal or a smaller set.
- The test without `MaskingTuned` costs 41.2 GPU hours and has a power of 0.445 for +5 points. This page does not propose it again.
- By a normal approximation, a power of 0.7 needs about twice these hours. This page proposes no such design.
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
| Limit on wrong work, claim before | 8 | 11 | 19: 9.8 %, 3.5 % | 12 | 9 | 21: 12.8 %, 3.9 % |
| Limit on wrong work, no claim | 16 | 13 | 29: 15.0 %, 5.4 % | 6 | 5 | 11: 6.7 %, 2.1 % |
| **All failed runs** | **110** | **83** | **193: 100 %, 36.0 %** | **102** | **62** | **164: 100 %, 30.6 %** |

No run is correct work that a limit ended. The totals are equal to the published totals.
The task lists of the two rounds differ in one task only. So the two rounds are **not** independent samples of tasks. The sum over both rounds describes runs and not tasks.

The arms with more parts are apart:

| Primary class | `chain`, evidence round: share of failed, of all | `integrated`, small-parts round: share of failed, of all |
| --- | ---: | ---: |
| Error | 1: 1.0 %, 0.3 % | 1: 1.8 %, 0.4 % |
| False claim, last test passed | 54: 54.5 %, 18.0 % | 21: 36.8 %, 8.9 % |
| False claim, no test | 22: 22.2 %, 7.3 % | 15: 26.3 %, 6.4 % |
| Limit on wrong work, claim before | 16: 16.2 %, 5.3 % | 18: 31.6 %, 7.6 % |
| Limit on wrong work, no claim | 6: 6.1 %, 2.0 % | 2: 3.5 %, 0.8 % |
| **All failed runs** | **99 of 300** | **57 of 236** |

### Detection, recovery and headroom of each class

The values are for `level1`. The theoretical headroom is the share of all 536 runs.

| Primary class | Observable in normal inference | Detected today | Recovery tried today | Recovery success | Theoretical headroom | Realistic headroom | Compute overhead of a remedy | Existing research and code |
| --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| Error | yes | yes: three cut replies, or an engine refusal | return of cut reasoning; masking below the context limit | 13 errors in `bare`, 0 in `level1` | 0 | 0 | 0 | [return of cut reasoning](cut-reasoning-return-results.md), [parity page](client-errors-and-arm-parity.md) |
| False claim, last test passed | **not observable**. Only the claim and the test result are visible | no | none in Level 1. The evidence chain asked for a test | `chain`: 54 against 55 | 15.3 points | not known. A general request reached 1 of 66 states (0.3 to 8.1 %) | 24 s for each reply in the replay | [rule ask replay](rule-ask-replay.md), [evidence chain](evidence-chain-loss-classes.md), [first change](first-change-candidates-results.md) |
| False claim, no test | the missing test: yes. The wrong work: **not observable** | no | none in Level 1. The evidence chain asked for a test | `chain`: 22 against 29. No difference in delivery | 9.0 points | not known | `chain` uses 7.8 % more GPU seconds | [evidence chain](evidence-chain-loss-classes.md), [early rule count](early-rule-count.md) |
| False claim, last test failed | yes | no | none | not known | 0.2 points | not known | not known | [end of work signs](end-of-work-signs.md) |
| False claim, last test not known | no | no | none | not known | 0.2 points | not known | not known | none |
| Limit on wrong work, claim before | the limit: yes. The wrong work: **not observable** | the limit only | none | not known | 3.9 points | not known | not known | [causes of run limits](run-limit-causes.md) |
| Limit on wrong work, no claim | the limit: yes | cut replies: yes | return of cut reasoning | 29 in `bare`, 11 in `level1`. Part of it by the tested mechanism | 2.1 points | not known. A larger output limit gave no gain in three rounds | larger output limit: no gain | [output limit, third round](output-limit-test-third-round-results.md), [loop checks](loop-gate-replay.md) |

The hidden test alone separates wrong work from correct work in the two large classes. No proposal of this page uses this fact at run time.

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
| no claim | 19/9 | 6/1 | 7/6 | 17/6 | 6/1 | 2/3 |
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

The next table compares `level1` runs of the same tasks. It uses both rounds and only tasks with both outcomes: 81 failed and 113 delivered runs.

| Flag | Failed runs | Delivered runs | Chance |
| --- | ---: | ---: | ---: |
| no claim | 11/81 | 0/113 | 0.001 |
| token limit | 26/81 | 4/113 | <0.001 |
| last test passed | 40/81 | 76/113 | <0.001 |
| last test failed | 5/81 | 2/113 | 0.147 |
| no test | 35/81 | 35/113 | 0.0125 |
| no test after the last change | 43/81 | 44/113 | 0.0865 |
| cut reply | 42/81 | 27/113 | <0.001 |
| two or more cut replies in sequence | 4/81 | 0/113 | 0.0805 |
| repeated call | 69/81 | 92/113 | 0.6025 |
| repeated failure | 18/81 | 15/113 | 0.046 |
| client summary | 51/81 | 54/113 | 0.091 |
| masked client summary | 40/81 | 49/113 | 0.5865 |
| masking | 50/81 | 65/113 | 1.0 |
| return of cut reasoning | 28/81 | 14/113 | <0.001 |
| form repair | 24/81 | 6/113 | <0.001 |
| unopened folder | 10/81 | 1/113 | 0.004 |

- Nine of the sixteen flags have a chance below 0.05, and about one is expected by chance alone.
- No claim, the token limit, a cut reply and the return of cut reasoning go with failure. They show a long run that does not converge. They are mostly consequences of a hard draw and not causes.
- A passed last test goes with delivery: 40 of 81 failed runs against 76 of 113 delivered runs. But half of the failed runs also have it. So a passed test is weak evidence of complete work.
- "No test" goes with failure, but weakly: 43 % of the failed runs and 31 % of the delivered runs have no test.
- The form repair flag is mostly the token limit. See [Form repair](#a-reasoning-in-form-repair).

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

- Masking check: the final work was as good as in `bare` (47 and 46 against 45). The difference in delivery comes from correct runs that the limit ended. In these checks the run limit also counted **prompt tokens**. Both Level 1 arms used more prompt tokens, in more calls and in longer prompts. Masking is not the cause, because the arm without masking shows the same.
- Level 1 check: the final work was also lower, 45 against 50. This is 5 of 72 runs, and the records do not show a cause. Chance is not excluded: the registered test gave 7/128.
- These rounds had no form repair: 0 of 969 calls in the first check. So **form repair is not their cause**.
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
- No file changed in these repairs. A better repair gives a better final text. **It delivers no more tasks.** This is an observation on 18 calls.
- The `integrated` arm had 55 repairs, and 47 of them correct an `edit` call. Forty-four of the 55 are in delivered runs.

**The 32 repaired runs, 13 delivered against 19 in `bare`, prove no effect.** They are a selected group of long runs.
In 22 of the 32, all repair calls were refused at the token limit of the run, and 6 of these 22 were delivered. Ten runs had a repair that reached the engine, and 7 of these were delivered.

**Is a minimal correction possible?** Yes, for the reasoning of the failed reply.

| Condition | Smallest correction: put the text of the failed reply into the private repair message, also when the model wrote it as reasoning | Larger correction: also put the earlier reasoning of the turn there |
| --- | --- | --- |
| No private reasoning to the user | Met by the request: only the engine gets it. The model can repeat a part of it in the visible reply. So a test must check this | The same risk, and larger |
| Little compute | At most the length of the failed reply, which is below 4,096 tokens | About 2,000 more tokens (median of 7,000 to 9,000 characters), and up to 21,769 characters |
| No conflict with the chat template | Met. It is plain text in a user message, as in the return of cut reasoning | Met |

The correction is a defect repair and not a capability experiment. Its expected gain in delivery is **0**, from the 18 calls.

**Earlier tests with criticism, synthesis, rewriting or selection:**

| Test | Added a user message | Hid reasoning | The page names it |
| --- | --- | --- | --- |
| [First change, independent candidates](first-change-candidates-results.md) | no | no | – |
| [Second change, independent candidates](second-change-candidates-results.md) | no | no | – |
| [Criticism, rewriting and synthesis](second-change-collaboration-results.md) | yes | yes, in all steps after the candidates | yes, as a limit |
| [Integrated round of the second change](second-change-integrated-round.md) | yes, the same steps | yes | no result |
| Refinement and PR-CoT, [inventory](pipeline-inventory.md) | yes, by the repair function | yes | no |
| [Evidence chain](evidence-chain.md) | no for its block, yes for its repair | only in its 5 repairs | no |
| [Rule ask](rule-ask-replay.md) | no, the text is at the end of the last message | no | – |
| Candidate step with its own service, [candidate path](candidate-path-v1.md) | yes, a new conversation | yes: no conversation and no reasoning | no |
| [Compiled prompt](compiled-prompt.md) | replaces the old messages | in part: the newest steps stay | no |

So the negative result for criticism and synthesis does not test these ideas **with** the reasoning. The effect of the loss is not proven.

### B. Verification of each requirement

**The four groups.**

- **132 finished-wrong runs of Level 1**: 82 after a passed test, 48 with no test, 1 after a failed test and 1 not known. In `bare` the numbers are 83, 47, 1 and 1. Level 1 changes nothing in this class.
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
| Passed last test and a claim | 39 | 76 | It goes with delivery |
| **A named folder was never opened** | **10** | **1** | Strong, but rare and post hoc |

**The sign "unopened folder"** fires in these runs (failed / delivered):

| Round | `bare` | `level1` | `chain` or `integrated` |
| --- | ---: | ---: | ---: |
| Evidence | 33 of 110 / 3 of 190 | 33 of 102 / 7 of 198 | 33 of 99 / 7 of 201 |
| Small parts | 13 of 83 / 10 of 153 | 18 of 62 / 5 of 174 | 12 of 57 / 4 of 179 |

- It is the only sign that names a concrete missing step. The model read a document, and the document says where more input is.
- In the evidence round, 28 of the 33 Level 1 runs are in the six narrow session scripts. Without these scripts in both rounds, Level 1 has 7 of 77 failed and 1 of 109 delivered runs (chance 0.034), in three tasks only.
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
A request that names **one concrete missing step** is a different case, and no stored test has it. This is experiment 1.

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
- In the same tasks, the mean share of lost values is 5 % in failed runs and 11 % in delivered runs. So **lost values do not go with failure**.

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

**Could the exact requirements stay?** The typed text has about 700 characters in a run, which is about 200 tokens. So the cost is small: about 200 prompt tokens in each request after a summary, and mostly cached.
A large gain is **not realistic**: the single facts mostly stay, and the loss does not go with failure.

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
| Effect on reliability | 0 errors by a long request in Level 1 with masking, two in `bare` of the small-parts round |
| Effect on the context | Shorter prompts. 115 Level 1 and 151 `bare` runs used a client summary in the evidence round |
| Suppression of another part | Possible for the client summary and for the repair of a known failure. The loss is confirmed and the effect not proven |
| Selective start | Reasonable for requests for a summary that fit. It can also mask in larger steps, so that the prompt changes less often. Both save compute or keep information, and neither has evidence for more delivered tasks |
| Is a controlled experiment needed? | Not for the capability question. The whole cost is about 3 %. A test that decides a 3 % change is much larger than this cost permits |

The time of an unmasked request for a summary is not known. The earlier requests were also masked, so the cache differs.

### E. Incidental effects

The facts are from the [parity page](client-errors-and-arm-parity.md).

| Group | Behavior | Pairs with this first difference (evidence, small parts) | Effect on the gain |
| --- | --- | --- | --- |
| Intentional capability | Return of cut reasoning, form repair | 16, 13 | **Enhances**, probably: about 8 of the net 34 runs |
| Intentional compute savings | Masking, fixed slots, saved start | 0, 0 | Explains a small part of the time at most. Masking costs 2 to 3 % |
| Formatting and transport | The removed newline at the end of returned reasoning | 230, 219 | Saves 1.2 and 1.5 % of the GPU time by the cache. Effect on delivery **not known** |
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
| In tasks that no seed delivers: a **generation** or task problem | 55 | 28 | 83 (51 %) |
| In tasks that another seed delivers: a **selection** problem in theory | 47 | 34 | 81 (49 %) |

- Theoretical headroom of a perfect selection: 81 of 536 runs, 15.1 points. Thirty of the 83 other runs are in the six narrow scripts.
- Realistic headroom: **not known, and no stored selector reaches any of it**. Three kinds of selector failed: agreement, check scores and criticism.
- **Equal compute.** A second full try at equal tokens gives +7.3 % and +5.1 % at the first change, and +4.9 % and +4.3 % in the collaboration replay. The candidates give less, with one exception: +6.2 % on 12 new tasks at the second change, with an interval from 0 to 20.7 %.
  But a second full try also needs a selector, and it needs a second workspace. The client owns the workspace. So this is no option for ATLAS.
- **Client execution evidence.** It is the only evidence that is not text of the model. It tells if the tests of the model pass. In 32 of 35 sampled runs, these tests did not examine the wrong part. So it cannot select.
- **Start after a failure signal.** A failed last test is in 5 of 81 failed runs, and a repeated failure in 18 of 81 (15 of 113 delivered). Together, 20 of 81 failed and 16 of 113 delivered runs give such a signal. No test measured the recovery after it.

## Architecture: mechanisms not built, removed or inconclusive

The table has the 21 mechanisms that were not built, by [Gate G3](gate-g3.md), and each removed or inconclusive mechanism of the [inventory](pipeline-inventory.md).
A row can hold more than one mechanism when they share the same code, the same test and the same result.

- **Population** gives Level 1 runs of both rounds, failed / delivered. It is the group in which the mechanism can act, and not the group that it repairs.
- **Gain** is the realistic recoverable capability. "Not known" means that no record gives a value. A bound in points is theoretical, and it uses all 536 runs.
- **Cost** gives the compute cost first and the implementation cost second. "Tag" means that the code exists in a research tag. "New" means that no code exists. The sizes small, medium and large are estimates of the author.
- **Class** uses these words: ineffective idea, ineffective implementation, unsuitable experiment, underpowered experiment, needs another component, not decided.

**No row proves that an idea fails.** "Ineffective idea" applies only to the need that the named test measured.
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
| **Self-check score**: token scores that tell if the work is correct ([bench](verifier-bench-result.md)) | 132 false claims | Share of correct orders 0.719 against 0.500 in a task ([reader test](verifier-reader-test.md)) | The bench failed: the route and the end of a turn did not pass. Only 47 of 218 outputs of the second step were good | Yes, offline. No live test | Yes: the runtime asks for no token scores ([ADR 0028](../../adr/0028-runtime-token-scores.md)) | Not known | One short read for each claim; medium, new | ineffective implementation for the tested forms |
| **End of a turn by the score** ([bench](verifier-bench-result.md)) | 132 false claims | None | This line of the bench failed | Offline only | Yes: it needs the self-check score | Not known | As the score; medium, new | needs another component |
| **Transcript exit gates**: check the final claim against facts of the request ([paper check](transcript-fact-paper-check.md)) | 132 false claims | The facts of 12 of 15 gates are in at least half of 20 requests | No gate has the facts in 18 of 20 requests | No. Only the facts were counted | Yes: a client summary and masking remove facts | Not known. Experiment 1 tests one rule of this type | Very small; small for each gate, new | not decided |
| **Check sub-turn**: an extra turn in which the model checks its work ([#1191](https://github.com/inferstep/ATLAS/issues/1191)) | 132 false claims | None | A general request found the missed part in 1 of 66 states ([replay](rule-ask-replay.md)) | No | Yes: the client owns the turn and runs each command | Not known | One more turn for each claim; large, new | not decided |
| **Tool call that ATLAS composes**: start a test for the model ([#1178](https://github.com/inferstep/ATLAS/issues/1178)) | 66 / 118 with no test | No test goes with failure: 35 of 81 against 35 of 113 | The tests of the model miss the wrong part in 32 of 35 read runs | No | Yes: ATLAS does not know which test examines the missed rule | Not known | One call; medium, new | not decided |
| **Trial of a candidate by the client** ([#1192](https://github.com/inferstep/ATLAS/issues/1192)) | 81 failed runs in tasks that another seed delivers | None | The same 32 of 35 runs: the tests do not separate the candidates | No | Yes: it needs the candidate step, which is deleted | Not known | Some candidates and client time; large, new | needs another component |
| **Compaction answer from the ledger**: ATLAS writes the summary ([#1184](https://github.com/inferstep/ATLAS/issues/1184)) | 92 / 123 with a client summary | The loss of exact words and results is confirmed | In the same tasks, lost values do not go with failure | No | Yes: the ledger is deleted | Not known | Saves a model call; large, tag in part | needs another component |
| **Return of a removed result**: give a masked result again ([#1183](https://github.com/inferstep/ATLAS/issues/1183)) | 100 / 149 with masking | In a prototype, 18 repeated reads at 3 kept steps and 7 at 5 steps | The masking check gives 37 and 37 of 72 | No | No | Not known. No loss of delivery by masking is shown | Prompt tokens; medium, new | not decided |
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
| **Private form repair** (on): correct a wrong form | 35 / 22 | It gives a correct form | No result compares delivery with and without it | The form: yes. Delivery: no | **Yes, confirmed**: the model does not see its failed reply. See [A](#a-reasoning-in-form-repair) | 0 expected from 18 read calls | Up to 2 calls; small | ineffective implementation |
| **Masking tuned**: keep five steps and not three results | 100 / 149 | Fewer repeated reads in a prototype: 7 against 18 | 8 harmed and 7 recovered pairs in round N | No. Only together with eight parts | No | Not known | Prompt tokens; small, tag | underpowered experiment |
| **Repeated tool call check** and **repeated output text check** ([replay](loop-gate-replay.md)) | 4 / 1 with two or more cut replies in sequence | 23 of 29 fresh loops stopped, no healthy reply cut | The check failed the frozen rule | The text check: yes, offline. The call check: no result of its own | The return of cut reasoning already removes most of these errors | Bound 0.7 points | Saves tokens; small, tag | not decided: the population is rare |
| **Reasoning loop check** ([first](reasoning-loop-check-gain-results.md), [second round](reasoning-loop-check-second-round-results.md)) | 52 / 79 with a cut reply | None | 41 against 39 of 72, and 35 against 37 of 66 | Yes | In round one, its repair call. Round two had none | Not known | Saves tokens; small, tag | underpowered experiment |
| **Silent reply check** ([count](silent-reply-check-measure.md)) | 1 of 113 requests | None | The rule needed 10 requests | No | No | Near 0 | Small; small, tag | not decided: the population is rare |
| **Text gates**: promised content, deferred reply, announced tool ([replay](text-gates.md)) | 0 of 1,128 replies | No harm | No match at all | No. They never acted | The reading rule can miss real cases: it misses 2 right ones | Near 0 on these records | Small; small, tag | not decided: the population is rare |
| **Ledger, obligations, state table and file copies** ([design](compiled-prompt.md)) | Not known | None | Prototype with three parts: 27 against 29 of 72. Rounds N and C | No. Only together with the compiled prompt | Yes: the packet starts only in long runs | Not known | As the compiled prompt; medium, tag | underpowered experiment, needs another component |
| **Compiled prompt**: replace old messages with facts ([design](compiled-prompt.md)) | A packet in 61 of 236 runs | None | Rounds N and C, and the same prototype | In part. Round C had six tasks with a narrow request, and no arm delivered them | Yes: it replaces the old messages and their reasoning | Not known | +3,484 GPU s in the pairs with a packet by both readings; large, tag | unsuitable experiment (round C), underpowered experiment (round N) |
| **Plan and active step** ([replay](plan-element-replay-results.md)) | 211 calls in round N | No harm: 7 against 10 invalid replies | 77 of 211 calls gave an invalid plan | No. More than a third of the plans were not usable | **Yes**: the invalid plans, and it acts only in a packet | Not known | 1,389 GPU s in 236 runs; medium, tag | ineffective implementation, underpowered experiment |
| **Session map, session rules, task cards** ([replay](session-scope-replay-results.md)) | Runs with several messages and a packet | No harm: 9 against 12 invalid replies. The map keeps the typed words | Rounds N and C | No. Only together with the compiled prompt | Yes: it acts only in a packet | Not known | About 200 tokens for the map; medium, tag | underpowered experiment, needs another component |
| **Session index, rank by text match** ([first](session-index-replay-results.md), [repaired](session-index-repaired-replay-results.md)) | Not known | The repaired rule: 7 against 12 invalid replies | The first form: **harm**, 16 against 4 invalid replies. Round N | In part: first replies only | Yes: a confirmed defect of the first form, later repaired | Not known | 2.7 s for each request; large, tag | ineffective implementation (first form), underpowered experiment |
| **Rank by typed match, rank by the graph step, static embeddings** ([replay](context-replay-test.md)) | 27 needs that the text match misses | None | 0.0, 0.0 points and 0 of 27 | Yes, offline, for this need | No | 0 for the tested need | Small; medium, tag | ineffective idea for the tested need |
| **Reference without a name, recall on a miss** ([design](session-recall.md)) | Not known | No harm | Round N only | No | Yes: both need the packet and the index | Not known | Small; medium, tag | underpowered experiment, needs another component |
| **Short tool view** ([replay](short-tool-view-replay-results.md)) | All requests | 27 and 27 invalid replies: no harm | 33 against 30 in the screen | No. It acts in all 236 pairs of round N, so its effect is not separable | No | Not known | Saves prompt tokens; small, tag | unsuitable experiment |
| **Apply gate** ([replay](apply-gate.md)) | 56 edits that the client refused | It finds these edits | The model sees the refusal of the client and can correct the edit itself. Round N | No | The repair call has the loss of section A | Not known | One call; small, tag | underpowered experiment |
| **Parse check of a file (`SyntaxCheck`)** ([replay](apply-gate.md#the-parse-check-of-a-written-file)) | 24 bodies | It finds these bodies | No live test. Python only | No | The repair call has the loss of section A | Not known | One call; small, tag | not decided |
| **Session row repair** and **session rule gate** ([replay](session-gates.md)) | 0 of 210 writes, and 0 natural rules | The rule gate finds 1,022 of 1,022 planted calls | No natural case | No | The repair call has the loss of section A | Not known. These records have no case | One call; small, tag | unsuitable experiment: the tasks have no such case |
| **Work state, completion note**, and the **request for a test** of the chain ([design](evidence-chain.md)) | 66 / 118 with no test | None | Round E. The general request reached 1 of 66 states | In part. The request asks for a test, and not for the missed rule | The request stops after any test, by design. See [B](#b-verification-of-each-requirement) | 0 shown. +3 points are not excluded | +7.8 % GPU seconds; medium, tag | ineffective implementation, underpowered experiment |
| **Repair after a failed check**: PR-CoT, refinement loop, V3 parse check, stop rule after six failed checks ([ADR 0032](../../adr/0032-the-repair-stages-leave-release-4-0.md)) | 6 / 5 with a failed last test | None | Only 5 repairs in round E | No: almost no case | **Yes, confirmed**: the repair call has the loss of section A | Not known | One call or more; medium, tag | underpowered experiment, ineffective implementation |
| **Candidate step** and its stages: probe, early exit, number of candidates, PlanSearch, DivSampling, budget forcing, selection ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)) | 81 failed runs in tasks that another seed delivers | Candidates hold 1.4 to 10.0 % more good changes | No selector reaches them. In 20 of 22 tasks no arm selects a good change | No. Experiment V1 is "Not tested" | **Yes**: no selector, no code execution, and a new conversation without the reasoning | Not known | Several times the tokens; large, tag | needs another component, underpowered experiment |
| **Connection of the score** ([#1152](https://github.com/inferstep/ATLAS/issues/1152)) | – | – | No score exists | No | Yes: it needs the self-check score | 0 alone | None; small, tag | needs another component |
| **Self-tests** and **sandbox test** ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)) | 14 of 277 files with a fault | It finds these faults | ATLAS runs no code of the model. This decision stays | Offline only | The client runs the commands | Not known | Large; excluded | not decided |
| **Corrective line after a drift event** ([replay](drift-event-replay.md)) | 5 of 137 failed runs | None | Rare | No | No | Not known, and small by the count | Very small; small, tag | not decided: the population is rare |
| **Profile drift event** ([#1182](https://github.com/inferstep/ATLAS/issues/1182)) | 0. The tests have one client version | None | None | No | The tests cannot show it | 0 on these tasks. It is a reliability part | None; small, tag | unsuitable experiment |
| **Exit gates that need the disk or a process** ([#1193](https://github.com/inferstep/ATLAS/issues/1193)) | Not known | None | The endpoint does not see the disk | No | Yes: the client owns the disk | Not known | Large; excluded | needs another component |
| **Evidence request** and **hold of a final reply** ([#1191](https://github.com/inferstep/ATLAS/issues/1191)) | 132 false claims | None | The general request: 1 of 66. The project owner removed both | No | The turn-by-turn architecture excludes them | Not known | One or more turns; excluded | not decided |
| **Geometric Lens** ([ADR 0014](../../adr/0014-the-lens-is-removed.md)) | Not known | None | 20 against 23 of 28 runs. The words alone are as good as the probe | In part. The review found eight defects in the training and the test | **Yes, confirmed**: these defects, and stored scores of 0.0 | Not known | 3 to 7 s for each candidate; large, excluded | ineffective implementation, underpowered experiment |
| **Checked facts** and **tool map** (off) ([replay](checked-run-replay.md)) | 91 / 248 with a passed last test | They read the result of a test | The hidden check passed at only 137 of 275 "passed" states | Yes, offline | No | Not known | Very small; small, in the tree | ineffective idea for the tested need: a passed test of the model is weak evidence |
| **Steering vector** (off) ([#239](https://github.com/inferstep/ATLAS/issues/239)) | Not known | None | None in release 4.0 | No | Yes: no vector exists | Not known | None; large, new | not decided |

**What the two tables show.**

- No mechanism has a test that measured its intended behavior alone, in live runs, with enough power, and then failed. So the plan has no proven dead idea. It also has no proven unused gain.
- Four suppressing causes are confirmed: the loss of text in the repair call, the invalid plans, the first form of the session index, and the defects in the tests of the lens.
- The largest class of failures is a false claim on wrong work. Only the check mechanisms can act there, and each one needs a fact that separates wrong work from correct work. No stored record gives such a general fact.

## Confirmed losses and their smallest repairs

These are facts of the code. None has a proven effect on delivery. This page changes no code and proposes no item for them before the decision.

| Loss | Place in the code | Effect | Smallest repair |
| --- | --- | --- | --- |
| The repair call shows the failed reply as empty when the model wrote it as reasoning | `services/proxy/internal/endpoint/form_request.go`, `repairBody` | The model must write its final answer again. 18 of 18 read calls. No file changed in them | Put the text of the failed reply into the private repair message |
| The repair call hides the reasoning of the open turn | The same function adds a user message. The chat template then hides the earlier reasoning | All repair calls of both rounds | No small repair. The larger correction adds about 2,000 tokens |
| ATLAS masks a request for a client summary also when it fits | `services/proxy/internal/endpoint/mask.go`, the condition for a compaction request. This is the written design | 212 of 249 such requests. About 15 results become one line each | Do not mask a compaction request that fits the context |
| ATLAS masks the newest failed result of a command | `mask.go`, the rule of the three newest results | 66 Level 1 runs of both rounds. 38 and 28 by round | Keep the newest failed result. It needs a rule that reads failures |

A repair changes the release candidate. So each one has the cost of [Revise](#schedule-for-keep-and-for-revise), also without a capability experiment.

## Causal effect, correlation or consequence

Isaac asked for this table in the fourth part of his instructions of 2027-01-02.

| Finding | Class | Evidence | What would decide it |
| --- | --- | --- | --- |
| The pairs differ after one newline | **Not decided** for delivery. The newline as the place of the first difference is established | 230 of 300 and 219 of 277 pairs. 0 of 108 control pairs | Two arms, with and without the newline. 216 runs (14.6 GPU hours) show only a large effect. About 684 runs (45 GPU hours) show the observed difference |
| Invalid planning calls | Cost: **causal effect**, 1,389 GPU seconds for all calls. Delivery: **not decided**. They are not in the release candidate | 77 of 211 calls. At most 4 % of the token limit of a run | The nine parts with and without the planning call. The stored effect is too small for a test of an acceptable size |
| Overhead of the packets | **Consequence of difficult tasks**, mostly, and incidental correlation. Packets are not in the release candidate | +7,099 GPU seconds when the packet runs select the group, −62 when the Level 1 runs select it | Runs from the same state, with and without the packet |
| Missed explicit requirements | It is the **direct content of the failure**, and not a cause from outside. Why the model misses them is **not decided** | 27 of 35 read runs: the rule was stated. A named folder was never opened: 10 of 81 failed and 1 of 113 delivered runs of the same tasks | Experiment 1: the same states, with and without the name of the unopened folder |
| Inadequate verification | **Correlation**, weak. Partly a consequence of difficult tasks | No test: 35 of 81 against 35 of 113. In 32 of 35 read runs the tests missed the wrong part | A test with a forced check of the missed rule. No runtime fact can name this rule in general |
| Form repair suppresses useful reasoning | The loss is **established**. The low delivery of these runs is mostly a **consequence of difficult tasks** | 24 of 81 against 6 of 113 runs. In 22 of 32 evidence runs, only the token limit refused the calls | A replay of the 73 stored repair requests with and without the reasoning |
| Client summaries suppress requirements | The loss is **established**. The effect on delivery is **not decided** | Summaries in 51 of 81 failed and 54 of 113 delivered runs (chance 0.091). Lost values are not higher in failed runs | Runs from the same state, with the exact typed text kept |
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

This page proposes **one** experiment, in two stages. It is not started, registered or built.

**Why the corrections of the confirmed losses are not experiments.** They come first by the order of the instructions. But no test of an acceptable size can show their gain in delivery:

- **Form repair**: in 18 of 18 read calls no file changed. The expected gain in delivery is 0. A replay can show more correct forms, and this is reliability and not capability.
- **Client summary**: in 4 of the 28 read Level 1 runs with a summary, a lost requirement is also unmet. The same rate in all 92 failed runs with a summary gives 13 runs, 2.4 points. This is a rough upper bound, because the runs are no random sample.
  A round of 216 runs finds a gain of 5 points with a power of about 0.4. So the power for 2.4 points is far below 0.50.

### Experiment 1: name the folder that nobody opened

| Point | Value |
| --- | --- |
| Failure | The model read a document that names an input folder. It never opened the folder, and it claims that the work is complete |
| Evidence | The sign is in 33 of 102 and 18 of 62 failed Level 1 runs, and in 7 of 198 and 5 of 174 delivered runs. In the same tasks: 10 of 81 against 1 of 113 (chance 0.004) |
| Hypothesis | A line at the end of the newest message that names this folder makes the model open it. The runs that open it are then delivered as often as other runs of the same task |
| Difference from the failed general request | It acts only when the sign is there, and it names one concrete path from the documents. The general request named no concrete path |
| Realistic improvement | About +2 points in all tasks of the small-parts round (1.8 to 2.3), when the line turns half of these failures. The upper bound is +4.6 points. **This is below the smallest useful gain of +3.0 points of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), unless the line turns about two thirds of them** |
| Uncertainty | The sign is post hoc. It is strong in one family of the development tasks. For other tasks and for real use, the rate is not known. The evidence round has more such failures (33 of 300 runs), but partly from task text that is corrected now |
| Possible regressions | It fires in 12 of 372 delivered runs. There it can cause unneeded work or an unneeded change |
| Implementation effort | Small: a reading rule for folder names in documents, one switch and tests. No user sees the line |
| Compute overhead | A few tokens, and the extra work after the line. Measured in stage 2 |
| Design, stage 1 (replay) | About 50 stored failed states with the sign, and 12 delivered states with the sign. Three arms: no line, a general line, the line with the folder. Three seeds. About 560 replies |
| Design, stage 2 (live) | 13 tasks, 16 seeds, Level 1 with and without the line: 416 runs. `bare` with 8 seeds: 104 runs. So the test has both comparisons. Level 1 without the line is the Gate G3 baseline |
| Enough unsolved tasks | Yes for the rule of four tasks: the 13 tasks are all tasks with the sign in the small-parts round, and 7 of them have a false claim of Level 1 with the sign |
| Power of stage 2 | 0.63 when the line turns half of the failures (+10 points on these 13 tasks). 0.86 when it turns three quarters. **Only 0.27 when it turns a quarter**. So stage 1 must come first |
| Cost, stage 1 | About 3.8 GPU hours on the home card, with a limit of 5 hours. 0 dollars |
| Cost, stage 2 | 37.8 GPU hours. On the home card: 1.7 days and 0 dollars. On one rented card: about 22.5 hours and 6.8 dollars |
| Success, stage 1 | The model opens the folder in 50 % or more of the failed states with the line, and more often than in both other arms. In delivered states, no more unneeded changes than with the general line |
| Stop, stage 1 | Each other result. No second wording is tried |
| Success, stage 2 | One-sided sign test over the tasks, p ≤ 0.05, and a gain that gives +3.0 points or more in all tasks |
| Stop, stage 2 | The sign fires in fewer than four tasks, or the harm rule of ADR 0027 is met, or the cost limit is reached |
| Efficiency, consistency, reliability | Reported apart: GPU seconds for each delivered run, tasks with all seeds delivered, and client errors |

The next table shows the power of the live stage. The command `power` of the script makes it. The simulation uses the 13 tasks, 262 GPU seconds for each run and the delivery rate of 6 of 10 runs that opened the folder.

| Share of the failures that the line turns | 6 seeds | 10 seeds | 16 seeds | Mean gain on these tasks |
| ---: | ---: | ---: | ---: | ---: |
| 25 % | 0.15 | 0.19 | 0.27 | +5 points |
| 50 % | 0.34 | 0.45 | 0.63 | +10 points |
| 75 % | 0.53 | 0.70 | 0.86 | +15.5 points |
| 100 % | 0.75 | 0.86 | 0.96 | +20.7 points |

- A session that read no hidden check must write the text of the line, and choose the states, the tasks, the seeds and the limits.
- The evidence round used earlier task texts. Its stored states show if the model opens the folder. They cannot show delivery.
- A gain is a result on development tasks. The line also needs new tasks of another family before it can support a product claim.

**No second and no third experiment.** The other ideas have no runtime sign, no selector or no expected gain. A test of them cannot decide.

## Recommendation

**Keep the release candidate of Gate G3.** Start the freeze, the soak test and the proof run with it.
Experiment 1 can follow after the proof run. If Isaac wants to know more before the proof run, stage 1 alone costs at most 5 GPU hours and 0 dollars.

The check of the repeated text (GF-1705) does not change this recommendation: exact repeats are rare in both arms of these rounds.
This recommendation waits for the challenge.

### The eight questions

1. **What prevents a larger gain?** The model finishes wrong work and says that it is complete. This is 132 of the 164 failed Level 1 runs, the same number as in `bare`. In 32 of 35 read runs, its tests did not examine the wrong part. ATLAS sees no general sign of this at run time.
2. **How much is realistically addressable?** A narrow runtime sign gives about +2 points, and the upper bound is +4.6 points. Of the other failures, 83 of 164 are in tasks that no seed delivers. The other 81 need a selector that no stored test has found. A larger realistic value is not known.
3. **Which failures come from the model, and which from ATLAS?** Most wrong work starts in the first reading or the first version of the model. No failed run is shown to come from ATLAS. Four losses in ATLAS are confirmed, and their effect is not proven. About 38 of the 102 failures of the evidence round come at least partly from the task text. No record separates a limit of the model from the missing information or the missing check. So this page names no limit of the model as a cause.
4. **Is the original architecture exhausted?** No. At least nine planned mechanisms have no measurement at all, and many removed ones had only a test together with others. But none of them has evidence of a gain, and the largest failure class needs a fact that none of them supplies.
5. **Which three interventions have the strongest evidence?**
   First, the line with the unopened folder (experiment 1).
   Second, a client summary with the exact typed text and without masking when it fits. The loss is confirmed, and the gain is not.
   Third, a repair call that shows the failed reply. The loss is confirmed, and the expected gain in delivery is 0.
6. **Improve the candidate before the confirmation?** No. The best lead is below the smallest useful gain on all tasks by its realistic estimate. It was also found on the same tasks that would test it.
7. **What are the added cost and the added time?** Revise adds about 6 to 8 days and about 76 GPU hours on the home card. See the next table.
8. **What shows diminishing returns?** These values are there now:
   - The general request reached 1 of 66 states. Three rounds with other output limits gave no gain.
   - The nine parts gave +2.1 points (−3.8 to +7.6), and the evidence chain gave +1.0 (−3.3 to +5.0) for 7.8 % more GPU time.
   - A second full try at equal compute gives +4 to +7 %. A new mechanism must do better than this.

   Diminishing returns are shown when these three statements are true: stage 1 opens the folder in less than 50 % of the states; the next live test of a new mechanism has an upper limit below +3 points; and no runtime sign is left that separates failed from delivered runs in four tasks or more.

### Schedule for keep and for revise

| Step | Keep | Revise with experiment 1 |
| --- | --- | --- |
| Stage 1, replay | – | 1 day, at most 5 GPU hours |
| Build and review of the change | – | 2 days. This is an assumption with no measured basis |
| Stage 2, live round | – | 1.7 days on the home card, 37.8 GPU hours |
| Repeat of the comparison of Gate G3, 236 runs in each of two arms | – | 1.6 days, 34.4 GPU hours |
| Regression checks: full test suite, harm replay, client acceptance | Done for the baseline | Again. Included in the days above |
| Freeze and tag | Once | Once, after the new gate |
| Soak test | 3 days | 3 days, later |
| Proof run | 12.9 days at home, or 1.74 days on four rented cards | The same |
| **Added time before the proof run** | **0** | **About 6 to 8 days** |
| **Added cost** | **0** | **76 GPU hours at home and 0 dollars, or about 7 dollars for a rented stage 2** |

- The soak test must not start before the change is complete. If it starts earlier, it must start again.
- **Room of the rental limit.** 66.68 of 200 dollars are spent. The plan with a rented proof run and the two public benchmarks needs 150.55 to 177.14 dollars in total. So 23 to 49 dollars are left, and both choices fit.
- **Risk of keep**: the proof run can show a gain that is too small, and a later change then needs a new registration and a new run.
- **Risk of revise**: more time for a gain that is probably below 3 points, an overfit to one task family, and a new gate for the complete candidate.
- **Cost of the other two interventions**: both change the candidate, so each needs the repeat of the gate. Their expected gain does not justify it now.

### Decision of Isaac

Open. This section will hold his decision and its date.

## Challenge

Open. A model of another provider challenges this page.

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
