# Results of the integrated round with the small parts

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-30. [Issue #1199](https://github.com/inferstep/ATLAS/issues/1199). Part 5, sections 5.1 and 5.5, Part 7, section 7.8, and Part 8, section 8.2 of the 4.0 plan.
This page gives the result of the [registered round](integrated-round-small-parts.md). The registration defines the terms.

**Outcome of the primary comparison, `integrated` against `level1`: No difference.**
Permitted sentence: "The round does not show a gain or a harm of the integrated arm against Level 1 on these tasks."

**The outcome No difference does not exclude a useful gain.** The registered [power table](integrated-round-small-parts.md#power) shows this limit. It also does not show that the two arms are equal.

**The round ended early, at its limit of 75 GPU hours.** Four of the five registered seeds are complete, and only these four count. With four seeds, a small gain is more difficult to find.

- `bare` is the engine with no endpoint. `level1` is Level 1, the product default.
- `integrated` is Level 1 with the context method and five small parts.
- The **context method** has the switches `CompiledPrompt`, `SessionScope`, `SessionRank` and `SessionRecall`.
- The **five small parts** are `ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement` and `ShortToolView`.
- The outcome uses 708 runs: 59 tasks, the seeds 88, 89, 90 and 91, and three arms. The other 123 complete runs have the seed 92. They stay in the records and do not count.
- All runs have the harness and the endpoint of commit `c4504a6903530ed369d0a1021fa734886c80aedc`. This commit has the registration page.

## Count before and after the round

This count shows whether a part could act in undelivered runs of Level 1. The number is the count of tasks with such a run.
A part needs four or more tasks. With fewer than four, it has the class Not tested for itself.

- **Before:** 295 `level1` runs of the [round of the evidence chain](integrated-round-evidence-chain.md). 102 runs of 33 tasks are not delivered.
- **After:** the 236 `level1` runs of this round that count. 62 runs of 28 tasks are not delivered.

| Part and case | Before the round | After the round | Class after the round |
| --- | ---: | ---: | --- |
| `MaskingTuned`, context method off | 27 | 19 | four or more |
| `MaskingTuned`, context method full | 26 | 14 | four or more |
| `MaskingTuned`, context method full, only requests with a packet | 0 | 0 | below four |
| `ShortToolView` | 33 | 28 | four or more |
| `LoopChecks` | 5 | 1 | **Not tested** |
| `LoopChecks`, only repeated output | 2 | 0 | below four |
| `LoopChecks`, only a repeated tool call | 3 | 1 | below four |
| `ApplyGate` | 11 | 8 | four or more |
| `PlanElement`, context method full | 18 | 16 | four or more |
| A packet (`CompiledPrompt`) | 18 | 16 | four or more |
| A task card or a session rule (`SessionScope`) | 4 and 3 of 12 scripts | 9 | four or more |
| An old region (`SessionRank`) | 5 and 4 of 12 scripts | 9 | four or more |
| A recall (`SessionRecall`) | 0 and 0 of 12 scripts | 0 | **Not tested** |
| `SyntaxCheck`, not in the round | 3 | 2 | **Not tested** |
| `SessionRuleGate`, typed rules, not in the round | 0 | 0 | **Not tested** |
| `SessionRowRepair`, not in the round | 0 | 0 | **Not tested** |

- One or more parts of the `integrated` arm would act in undelivered `level1` runs of **28 tasks**. So the outcome of the round is not Not tested.
- The registration gives the [count before the round](integrated-round-small-parts.md#count-before-the-round). The values with "of 12 scripts" come from two older sets of runs, so do not compare them with the values after the round.
- `TestSmallPartsReplay`, `TestContextMethodReplay` and `scripts/research/small_parts_count.py` made the count after the round. They ran on the processor with no model call, and each one passed.
- The counts were in a file at 06:25:35 UTC on 2026-12-30. The first calculation of the outcome ended at 06:26:50 UTC.
- The [full output](#full-output-of-the-calculation-block) has the number of runs, undelivered runs and tasks for each row.

**The second count of `SyntaxCheck`.** It would act in 7 of the 236 runs. Two of these runs are not delivered, and they are of two tasks. The rule needs four tasks, so `SyntaxCheck` stays off with the class Not tested.
The two counts are not added together. This count is not a test of `SyntaxCheck`, and this page makes no claim from it.

## Results

| Measure | `bare` | `level1` | `integrated` |
| --- | ---: | ---: | ---: |
| Delivered runs, of 236 | 153 | 174 | 179 |
| Delivered tasks, of 59 | 53 | 52 | 54 |
| Delivered runs for each GPU hour | 8.59 | 10.53 | 9.81 |
| Delivered tasks for each GPU hour | 2.97 | 3.15 | 2.96 |
| GPU seconds of the runs | 64,151 | 59,511 | 65,692 |
| Generated tokens | 2,676,688 | 2,404,386 | 2,663,425 |
| Generated tokens for each delivered task | 50,504 | 46,238 | 49,323 |
| Prompt tokens | 54,181,101 | 56,277,013 | 52,169,043 |
| Model calls | 5,550 | 5,668 | 5,880 |
| Wall time of the runs, seconds | 72,629 | 69,662 | 76,128 |
| Median time of a turn, seconds | 4.86 | 5.04 | 5.26 |

| Comparison | p, `integrated` above | p, `integrated` below | Recovered runs | Harmed runs | Mean difference of the delivery rate | 95 % interval |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `integrated` against `level1` | 0.2827 | 0.8064 | 24 | 19 | +0.0212 | -0.0381 to +0.0763 |
| `integrated` against `bare` | 0.0014 | 0.9994 | 43 | 17 | +0.1102 | +0.0424 to +0.1737 |

- **Recovered** runs are delivered in `integrated` only. **Harmed** runs are delivered in the base arm only.
- `integrated` against `level1`: 18 tasks have more delivered runs in `integrated`, and 9 tasks have fewer.
- The relative change of delivered runs for each GPU hour is -6.81 % against `level1`. Its 95 % interval is from -15.64 % to +2.61 %. Against `bare` it is +14.25 %, from +1.70 % to +28.15 %.
- `integrated` used 10.4 % more GPU seconds than `level1` for its 236 runs.
- The compute guard is met. The GPU seconds for each 1,000 generated tokens of `integrated` are 0.996 times those of `level1`.
- **This page makes no claim from `integrated` against `bare`.** The registration permits such a claim only after a Gain of `integrated` against `level1`. There is no such Gain.
- `level1` against `bare` is descriptive only: 174 against 153 delivered runs. 40 runs are delivered in `level1` only, and 19 in `bare` only.

### Task groups

These groups are descriptive and have no outcome. The session scripts are a part of the other groups. Each cell of the first three columns gives the delivered runs.

| Group | `bare` | `level1` | `integrated` | Runs of each arm |
| --- | ---: | ---: | ---: | ---: |
| Short, 8 tasks | 30 | 30 | 32 | 32 |
| Medium, 21 tasks | 62 | 71 | 72 | 84 |
| Long, 30 tasks | 61 | 73 | 75 | 120 |
| Session scripts, 18 tasks | 32 | 44 | 40 | 72 |

The [full output](#full-output-of-the-calculation-block) has each measure for each group.

### Tasks in which each part acted

This count comes from the log of the `integrated` arm, in delivered and undelivered runs.

| Part | Tasks, of 59 |
| --- | ---: |
| `ShortToolView` | 59 |
| A packet (`CompiledPrompt`) | 35 |
| `PlanElement` | 30 |
| `ApplyGate` | 17 |
| `LoopChecks` | 4 |
| `MaskingTuned` | not known, because no log line shows its act |

### Runs that are not delivered

The registration defines the [loss classes](integrated-round-small-parts.md#loss-classes). These numbers are the sums of the rows and the columns of the class tables in the full output. They have no test and no outcome.

| Class | `bare` | `level1` | `integrated` |
| --- | ---: | ---: | ---: |
| error | 7 | 0 | 1 |
| delivered | 153 | 174 | 179 |
| correct work that a limit ended | 0 | 0 | 0 |
| false claim | 52 | 48 | 36 |
| limit on wrong work | 24 | 14 | 20 |

Of the 19 harmed runs against `level1`, 12 have the class false claim in `integrated`, 6 have limit on wrong work and 1 has error.
Of the 24 recovered runs, 18 have the class false claim in `level1`, and 6 have limit on wrong work.

## Consequence

The [table of the registration](integrated-round-small-parts.md#consequences) gives the consequence of No difference:

- All parts of the arm stay off and eligible. No default changes.
- The next step is the search for parts that offset each other. The board item GF-1523 did this search: [small-parts-loss-classes.md](small-parts-loss-classes.md). The search pointed to `MaskingTuned` by its fixed count rule in both views, found no repairable defect, and proposed no follow-up round at this cost because 4-seed power for a +5-point gain in the gain-and-loss case is 0.445 (below 0.50).

**Nothing is removed.** Rule 2 of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) needs both upper bounds against `level1` below the smallest useful gains.
The upper bound of the delivery rate is +0.0763, and the smallest useful gain is +0.03. So the rule does not apply.

## Checks by hand

| Check | Result |
| --- | --- |
| The two registered blocks have their registered SHA-256 | Passed. The count block and the calculation block come from the registration page with no change |
| One endpoint program | Passed. Its SHA-256 is `607a1b3e835e1ec6ba4292b11b44283cee09dc287e81dbcc43895142625a971f`, as in the amendment |
| Same environment of the two endpoint processes, except the two settings of the arms, `HOME`, the key file and the port | Passed in each block |
| Two engine slots and no steering vector | Passed in each block |
| The engine image, the engine settings and the model file of the registration | Passed in each block |
| No block of runs has two seeds | Passed in each block |
| GPU hours of 75 or less | Passed: 73.4 hours, with the smoke check |
| Cost of 20 dollars or less | Passed: 16.64 dollars |
| The calculation block after each block of runs | Passed. It stopped with "The round is not complete" and "The checks of these runs passed." |
| No early grade | Passed. Nobody read a grade or opened `harness.log` before the last run and the counts |
| The copy of the records | Passed. Each file has the same SHA-256 on the rented machine and on the development server |
| The grading on the development server | Passed. All 831 rows have the final grade and the SHA-256 of the registered suite |

The first scored block started on 2026-12-26 at 21:17:45 UTC, after the [amendment](integrated-round-small-parts.md#amendment-before-the-first-scored-run). The last run ended on 2026-12-30 at 02:35 UTC.

## Machine, cost, repeated runs and client exits

**One machine did all scored runs.** It was a rented virtual machine. Its card is a GeForce RTX 5060 Ti with 16 GB and a power limit of 180 W. The amendment describes it.

| Cost | Value |
| --- | ---: |
| Rental | 81.1 hours, 16.64 dollars |
| GPU hours for the limit of 75: the full time of each block, with the smoke check | 73.4 |
| GPU hours of the model calls: the 831 runs and the smoke check | 62.7 |

**No run was repeated.** The number of moved attempts is zero.

In eight of the 708 runs, the client ended with the exit code 1. By the [fault rules](integrated-round-small-parts.md#faults), these runs count. They are the runs with the class error.

| End of the run | `bare` | `level1` | `integrated` |
| --- | ---: | ---: | ---: |
| After replies that were cut at the output limit | 5 | 0 | 1 |
| After a request that was longer than the context of the engine | 2 | 0 | 0 |

## Parts on, off and not built in the round

The [table of the registration](integrated-round-small-parts.md#parts-that-are-on-off-and-not-built) names all parts. The commit did not change during the round.

- **On in `level1` and in `integrated`:** `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots`, `SavedStart` and the parts with no switch. The saved start of a session had no folder, so it did not act.
- **On in `integrated` only:** `CompiledPrompt`, `SessionScope`, `SessionRank`, `SessionRecall`, `ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement` and `ShortToolView`.
- **Off in each arm:** `EvidenceChain`, `SyntaxCheck`, `SessionRuleGate`, `SessionRowRepair`, `SaveEngineRequests` and each other part with the state "off".
- **Not built:** the rows of the inventory with the state "not built".

The [pipeline inventory](pipeline-inventory.md) gives the state of each part on `dev` now.

## Limits of the result

- The [limits of the registration](integrated-round-small-parts.md#limits) and its [open risks](integrated-round-small-parts.md#open-risks) apply. The 59 tasks are development tasks.
- **The result is for all parts together.** It does not show which part helps or harms, or whether parts offset each other.
- **Four seeds find less than five.** With four seeds, the registered simulation finds a true gain of 5 points in 46 % to 57 % of the rounds. With five seeds, it is 52 % to 64 %.
- **`LoopChecks` and `SessionRecall` have the class Not tested.** The round makes no statement about these two parts alone.
- This page establishes no cause for the recovered runs or the harmed runs.
- Do not compare the times of this round with times of the development server or of other rounds.
- While parts are not built, the round makes no statement about ATLAS as a whole.

## Departures from the registration

No task, seed, order, setting or rule changed. The registration page has the four public notes, word for word.

| What happened | Effect on the result |
| --- | --- |
| The round ended at the GPU limit after 831 of 885 runs. The [rule for an early end](integrated-round-small-parts.md#gpu-cap-and-early-end) permits a result with four complete seeds | 177 planned runs do not count: the 123 complete runs of the seed 92 and the 54 missing runs. A small gain is more difficult to find |
| Two public notes expected 66 and 68 GPU hours. They counted the model calls only, and the limit counts the full time of each block. The note on the early end corrected this | None on the runs. The early end did not depend on a grade |
| The limit of the rental hours changed from 82 to 88 and then to 92. A public note came before each change | None on the runs. The rental ended after 81.1 hours |
| The machine had no run for about one hour on 2026-12-27 and for 2 hours and 52 minutes on 2026-12-28. The start program stopped after a check of the copied records | None on the runs. It added cost |
| After the last run, the start program started seven blocks with no run | None on the runs. The blocks are in the 73.4 GPU hours, and the last run ended before them |

## Full output of the calculation block

The registered block ran two times after the grading, on the processor of the development server. **Both runs gave the same output, byte for byte.**
This is the output, unchanged. Its SHA-256 is `176edce7be1267813b58842c2c3cfb06004c81b89a866cdd01eae4c17ddfa2fc`.

```text
Validity checks: passed. Complete seeds: 4 of 5.

### Count after the round

| Part and case | Runs | Undelivered runs | Tasks | Tasks with an undelivered run | Class |
| --- | ---: | ---: | ---: | ---: | --- |
| `MaskingTuned`, context method off | 109 | 38 | 42 | 19 | four or more |
| `MaskingTuned`, context method full | 83 | 28 | 36 | 14 | four or more |
| `MaskingTuned`, context method full, only requests with a packet | 0 | 0 | 0 | 0 | below four |
| `ShortToolView` | 236 | 62 | 59 | 28 | four or more |
| `LoopChecks` | 2 | 1 | 2 | 1 | below four |
| `LoopChecks`, only repeated output | 0 | 0 | 0 | 0 | below four |
| `LoopChecks`, only a repeated tool call | 2 | 1 | 2 | 1 | below four |
| `ApplyGate` | 31 | 11 | 21 | 8 | four or more |
| `SyntaxCheck` | 7 | 2 | 5 | 2 | below four |
| `SessionRuleGate`, typed rules | 0 | 0 | 0 | 0 | below four |
| `SessionRowRepair` | 0 | 0 | 0 | 0 | below four |
| `PlanElement`, context method full | 71 | 31 | 35 | 16 | four or more |
| a packet | 71 | 31 | 35 | 16 | four or more |
| a task card or a session rule | 34 | 16 | 15 | 9 | four or more |
| an old region | 24 | 12 | 14 | 9 | four or more |
| a recall | 0 | 0 | 0 | 0 | below four |

Tasks with an undelivered level1 run in which one or more parts of the integrated arm would act: 28

### Acts in the integrated arm

| Part | Tasks |
| --- | --- |
| ApplyGate | 17 |
| LoopChecks | 4 |
| PlanElement | 30 |
| ShortToolView | 59 |
| a packet | 35 |

### Arms, all: 59 tasks

| Measure | bare | level1 | integrated |
| --- | --- | --- | --- |
| Runs | 236 | 236 | 236 |
| Delivered runs | 153 | 174 | 179 |
| Delivered tasks | 53 | 52 | 54 |
| GPU seconds | 64151.466 | 59511.154 | 65691.788 |
| Generated tokens | 2676688 | 2404386 | 2663425 |
| Generated tokens / delivered task | 50503.54717 | 46238.192308 | 49322.685185 |
| Prompt tokens | 54181101 | 56277013 | 52169043 |
| Model calls | 5550 | 5668 | 5880 |
| Wall seconds | 72628.8 | 69662.1 | 76128.1 |
| Median turn (s) | 4.8635 | 5.043 | 5.256 |
| GPU s / 1,000 generated tokens | 23.966733 | 24.751082 | 24.664403 |
| Delivered runs / GPU hour | 8.58593 | 10.525758 | 9.809445 |
| Delivered tasks / GPU hour | 2.974211 | 3.145629 | 2.959274 |

### Arms, short: 8 tasks

| Measure | bare | level1 | integrated |
| --- | --- | --- | --- |
| Runs | 32 | 32 | 32 |
| Delivered runs | 30 | 30 | 32 |
| Delivered tasks | 8 | 8 | 8 |
| GPU seconds | 5353.553 | 4806.193 | 4425.236 |
| Generated tokens | 237968 | 210781 | 195321 |
| Generated tokens / delivered task | 29746 | 26347.625 | 24415.125 |
| Prompt tokens | 1316847 | 1429903 | 1028644 |
| Model calls | 200 | 207 | 198 |
| Wall seconds | 5745.9 | 5264 | 4864 |
| Median turn (s) | 15.38 | 10.979 | 13.539 |
| GPU s / 1,000 generated tokens | 22.496945 | 22.801832 | 22.656222 |
| Delivered runs / GPU hour | 20.173518 | 22.471008 | 26.03251 |
| Delivered tasks / GPU hour | 5.379605 | 5.992269 | 6.508127 |

### Arms, medium: 21 tasks

| Measure | bare | level1 | integrated |
| --- | --- | --- | --- |
| Runs | 84 | 84 | 84 |
| Delivered runs | 62 | 71 | 72 |
| Delivered tasks | 21 | 20 | 20 |
| GPU seconds | 17918.504 | 17407.008 | 19687.991 |
| Generated tokens | 746742 | 707997 | 801922 |
| Generated tokens / delivered task | 35559.142857 | 35399.85 | 40096.1 |
| Prompt tokens | 14095717 | 14361460 | 14405379 |
| Model calls | 1536 | 1544 | 1680 |
| Wall seconds | 20120.5 | 20013.7 | 22491.1 |
| Median turn (s) | 4.597 | 5.1895 | 5.391 |
| GPU s / 1,000 generated tokens | 23.995575 | 24.586274 | 24.551005 |
| Delivered runs / GPU hour | 12.456397 | 14.683741 | 13.165386 |
| Delivered tasks / GPU hour | 4.219102 | 4.136265 | 3.657052 |

### Arms, long: 30 tasks

| Measure | bare | level1 | integrated |
| --- | --- | --- | --- |
| Runs | 120 | 120 | 120 |
| Delivered runs | 61 | 73 | 75 |
| Delivered tasks | 24 | 24 | 26 |
| GPU seconds | 40879.409 | 37297.953 | 41578.561 |
| Generated tokens | 1691978 | 1485608 | 1666182 |
| Generated tokens / delivered task | 70499.083333 | 61900.333333 | 64083.923077 |
| Prompt tokens | 38768537 | 40485650 | 36735020 |
| Model calls | 3814 | 3917 | 4002 |
| Wall seconds | 46762.4 | 44384.4 | 48773 |
| Median turn (s) | 4.7335 | 4.8375 | 5.0875 |
| GPU s / 1,000 generated tokens | 24.160721 | 25.106188 | 24.954393 |
| Delivered runs / GPU hour | 5.371898 | 7.045963 | 6.493731 |
| Delivered tasks / GPU hour | 2.113533 | 2.316481 | 2.25116 |

### Arms, session scripts: 18 tasks

| Measure | bare | level1 | integrated |
| --- | --- | --- | --- |
| Runs | 72 | 72 | 72 |
| Delivered runs | 32 | 44 | 40 |
| Delivered tasks | 15 | 14 | 14 |
| GPU seconds | 30181.878 | 27135.819 | 30250.502 |
| Generated tokens | 1254226 | 1081598 | 1209361 |
| Generated tokens / delivered task | 83615.066667 | 77257 | 86382.928571 |
| Prompt tokens | 28058211 | 29571541 | 27061887 |
| Model calls | 2703 | 2789 | 2873 |
| Wall seconds | 34496.9 | 32364.8 | 35583.3 |
| Median turn (s) | 5.051 | 5.104 | 5.327 |
| GPU s / 1,000 generated tokens | 24.064146 | 25.088636 | 25.013625 |
| Delivered runs / GPU hour | 3.81686 | 5.837303 | 4.760252 |
| Delivered tasks / GPU hour | 1.789153 | 1.857324 | 1.666088 |

### integrated against level1

Pairs: 236. Delivered in both: 155. In no arm: 38.
Recovered, delivered in integrated only: 24. Harmed, delivered in level1 only: 19.
Tasks with more delivered runs: [1, 8, 21, 22, 23, 24, 26, 33, 34, 38, 40, 44, 46, 47, 48, 50, 52, 53]
Tasks with fewer delivered runs: [15, 18, 27, 36, 41, 45, 51, 54, 58]

| Class in level1 (rows), in integrated (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 0 | 0 | 0 | 0 |
| delivered | 1 | 155 | 0 | 12 | 6 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 18 | 0 | 20 | 10 |
| limit on wrong work | 0 | 6 | 0 | 4 | 4 |

p, integrated above level1: 0.2827. p, integrated below level1: 0.8064.
Mean difference of the task delivery rate: +0.0212, 95 % interval -0.0381 to +0.0763
Relative change of delivered runs for each GPU hour: -0.0681, 95 % interval -0.1564 to +0.0261
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False

### integrated against bare

Pairs: 236. Delivered in both: 136. In no arm: 40.
Recovered, delivered in integrated only: 43. Harmed, delivered in bare only: 17.
Tasks with more delivered runs: [1, 2, 10, 19, 20, 22, 23, 24, 25, 26, 28, 32, 33, 35, 38, 39, 40, 41, 43, 47, 48, 50, 51, 59]
Tasks with fewer delivered runs: [11, 44, 45, 52, 54, 58]

| Class in bare (rows), in integrated (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 7 | 0 | 0 | 0 |
| delivered | 1 | 136 | 0 | 7 | 9 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 23 | 0 | 23 | 6 |
| limit on wrong work | 0 | 13 | 0 | 6 | 5 |

p, integrated above bare: 0.0014. p, integrated below bare: 0.9994.
Mean difference of the task delivery rate: +0.1102, 95 % interval +0.0424 to +0.1737
Relative change of delivered runs for each GPU hour: +0.1425, 95 % interval +0.0170 to +0.2815
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False

### level1 against bare

Pairs: 236. Delivered in both: 134. In no arm: 43.
Recovered, delivered in level1 only: 40. Harmed, delivered in bare only: 19.
Tasks with more delivered runs: [2, 10, 15, 18, 19, 20, 24, 25, 26, 27, 28, 32, 33, 35, 36, 39, 41, 43, 47, 48, 51, 54, 59]
Tasks with fewer delivered runs: [8, 11, 21, 34, 44, 46, 52, 53]

| Class in bare (rows), in level1 (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 7 | 0 | 0 | 0 |
| delivered | 0 | 134 | 0 | 15 | 4 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 22 | 0 | 27 | 3 |
| limit on wrong work | 0 | 11 | 0 | 6 | 7 |

This comparison of level1 with bare is descriptive only.

### Outcome

GPU seconds for each 1,000 generated tokens, integrated divided by level1: 0.996. Equal compute: True. Guard met: True.
Outcome, integrated against level1: No difference
Permitted sentence: The round does not show a gain or a harm of the integrated arm against Level 1 on these tasks.
```
