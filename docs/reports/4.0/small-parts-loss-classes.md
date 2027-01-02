# Search of the integrated round for parts that offset each other

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-30. [Issue #1199](https://github.com/inferstep/ATLAS/issues/1199).
This page searches the stored records of the
[integrated round with the small parts](integrated-round-small-parts-results.md)
for parts that offset each other.
In that round, `integrated` delivered 179 of 236 runs, `level1` delivered 174 and `bare` delivered 153.
The registered outcome is No difference.
The registered consequence is this search before any screening round or removal.

This page uses stored records only. No model runs for this page.
Only the four complete seeds (88 to 91) count. Seed 92 is partial and is in no table.

**Answer.** The records point to **`MaskingTuned`** by the fixed count rule (Rule B) in both views. They point to no other part or group by Rule A or Rule B.

- **`MaskingTuned` meets all four points of Rule B in both views.**
  - In View 1 (`integrated` run, with `TestSmallPartsReplay` for `MaskingTuned`): among the 76 pairs with the act, 8 are harmed (across 7 tasks) and 7 are recovered. Among the 160 other pairs, 17 are recovered and 11 are harmed.
  - In View 2 (`level1` replay): among the 83 pairs with the predicted act, 11 are harmed (across 6 tasks) and 6 are recovered. Among the 153 other pairs, 18 are recovered and 8 are harmed.
  - Rule B is a pointer to a test and not proof of a cause.
- **No part meets Rule A (Link).** In 0 of the 19 harmed runs does the record show a program-only step chain from an act to the failure. In 9 of the 19 harmed runs, no part other than `ShortToolView` acted.
- **No repairable defect was found** in the 43 changed pairs that were read.
- **Overall GPU time rose by 6,181 seconds (+259,039 generated tokens), all from pairs with a packet.** The 61 pairs with a packet in `integrated` added 7,099 GPU seconds (+257,165 generated tokens). The 175 pairs without a packet used 919 fewer GPU seconds (+1,874 generated tokens). Extra `PlanElement` calls accounted for 211 admitted calls, 23,174 generated tokens and 1,409.4 seconds of endpoint wall time (1,371.0 seconds of engine timing).
- **Nothing is removed, no default or switch changes, and no follow-up round is proposed at this cost.** Although the records point to `MaskingTuned`, a 4-seed test without it (about 41.2 block GPU hours, within the 45 GPU hour limit) has power of **0.445** for a 5-point gain in the gain-and-loss case, which is below the 0.50 minimum ([Next experiment](#next-experiment)). All nine parts stay off and eligible for a later integrated round.

## Rules

The rules, the script and its test were in one commit before each count that joins acts with outcomes.
The script is [small_parts_loss_classes.py](../../../scripts/research/small_parts_loss_classes.py).
Its test is [test_small_parts_loss_classes.py](../../../tests/e2e/test_small_parts_loss_classes.py).
The script stops with an error when any total differs from the published results.

### What the plan session and the author knew before the rules

The plan session knew the published results of the round and these counts with no grade, for the 236 pairs of seeds 88 to 91:

- a packet in 61 runs of 35 tasks;
- `PlanElement` in 54 of these runs;
- `ApplyGate` in 30 runs of 17 tasks;
- `LoopChecks` in 4 runs of 4 tasks;
- masking with kept steps (`kept_steps` not equal to 0) in 104 runs of 42 tasks;
- only `ShortToolView` in 118 runs.

The author knew:

- the [registration](integrated-round-small-parts.md), the [results page](integrated-round-small-parts-results.md) and the full output of the calculation block;
- the [pipeline inventory](pipeline-inventory.md), the [count of the small parts](small-parts-count.md) and the [chance rate](chance-rate-and-session-reach.md);
- the method of the [evidence chain page](evidence-chain-loss-classes.md) and the [context method page](context-method-loss-classes.md);
- the endpoint code, the research scripts and the plan session counts above;
- the folder layout and line counts of the stored records on the development server, confirming that `counted/level1` holds the 236 runs of seeds 88 to 91 and that its replay files match the top-level replay files on those runs;
- sample log lines from the unscored smoke check (seed 99).

The author had not joined acts with outcomes or read any transcript or grade of the 708 counted runs before the rules commit.

### Terms

- **`bare`**: the model server (the engine) with no endpoint.
- **`level1`**: the endpoint with its product default settings.
- **`integrated`**: Level 1 with the nine switches of the round on: the context method (`CompiledPrompt`, `SessionScope`, `SessionRank`, `SessionRecall`) and five small parts (`ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement`, `ShortToolView`).
- **Packet**: the one message that replaces the older part of a long session when `CompiledPrompt` acts.
- **Pair**: the `level1` run and the `integrated` run of one task and one seed (88 to 91). There are 236 pairs.
- **Harmed pair**: only `level1` delivers. There are 19 harmed pairs.
- **Recovered pair**: only `integrated` delivers. There are 24 recovered pairs.
- **Changed pair**: a harmed pair or a recovered pair. There are 43 changed pairs.

The five loss classes follow the registration in the same order: `error`, `delivered`, `correct work that a limit ended`, `false claim`, `limit on wrong work`.

### Two views of an act and run-length bias

The script counts all 236 pairs by outcome (`harmed`, `recovered`, `delivered in both`, `in no arm`) for each part or group of parts, with and without its act.
The rows for each part add up to 236.
The table has two views:

1. **View 1 (`integrated` run)**: the acts recorded in the endpoint log of `integrated`, joined to the 236 counted runs by request identifier.
2. **View 2 (`level1` replay)**: the acts that `TestSmallPartsReplay` and `TestContextMethodReplay` predict on the `level1` run of the same pair.

The act of a part depends on the length of a run, and the two views can have errors in opposite directions:

- In View 1, a failing `integrated` run often runs longer than a delivering run, so it is more likely to cross the token threshold or hit a check. View 1 can therefore overstate harm for parts that act in longer runs.
- In View 2, a failing `level1` run often runs longer than a delivering run, so it is more likely to trigger a predicted act. Because a failing `level1` run can only be recovered and never harmed, View 2 can overstate recovery for parts that act in longer runs.

### Parts that act together and `MaskingTuned`

The page treats parts that act together as one group when the records cannot separate them:

- `SessionScope`, `SessionRank`, `SessionRecall` and `PlanElement` act only when `CompiledPrompt` sends a packet. In View 2, `PlanElement` acts in every run with a packet. The table reports the packet group together and also shows each sub-part inside the packet for completeness.
- `ShortToolView` acted in every run (236 of 236 runs, 59 of 59 tasks) in both views. This round cannot separate `ShortToolView`.
- For `MaskingTuned` in View 1, the author runs `TestSmallPartsReplay` on the 236 `integrated` runs on the processor. When that replay does not work, the script uses the log lines with `kept_steps` not equal to 0 as an upper limit, and the page states which source it used.

### Fixed rule for pointing to a part or group

The records point to a part or group when **A** or **B** is true:

- **A. Link**: in one or more harmed runs, the record shows each step from the act to the failure, and the program (not the model) made each step.
- **B. Count**: all four points are true in both views:
  1. Among the pairs with the act, more are harmed than recovered.
  2. The harmed pairs with the act are of four or more tasks.
  3. Among the other pairs (without the act), more are recovered than harmed.
  4. The part is not on in all pairs.

Rule B is a pointer to a test and not proof of a cause.

### The first difference of a pair

The script pairs each client work request with its first main engine call (skipping extra `PlanElement` calls) in both `level1` and `integrated`.
It compares the messages read by the model, the first engine reply and the final client reply, without call identifiers.
Each pair gets the first kind that applies at the first turn that differs:

| Kind | Rule |
| --- | --- |
| `tool result` | The messages after the last reply of the model differ. |
| `tool result, only digits differ` | The same, but the texts are equal when each number is replaced. |
| `packet` | An older message differs, and the `integrated` call has a packet. |
| `masking` | An older tool result differs only in whether it is masked. |
| `other` | Another older message differs, or one run has more turns. |
| `reply to an equal input` | The messages are equal (while `ShortToolView` still shortens `tools`) and the first engine replies differ. |
| `repair of reply` | The messages and first engine replies are equal, and the final client replies differ after a repair. |
| `never` | All turns are equal. |

The script also counts in how many of the 43 changed pairs the first difference comes before each act of a part other than `ShortToolView`.
The page compares the 43 changed pairs of 236 with the [published chance rate](chance-rate-and-session-reach.md) of 4 of 108 for equal arms. That comparison is descriptive and claims no proof.

### The reading form

The author reads both runs of all 19 harmed and 24 recovered pairs with one fixed form.
The author knows the arm and the grade of each run.
The form stays with the private records. This page gives only the sums of the form.

| Field | Permitted values |
| --- | --- |
| Pair outcome | harmed; recovered |
| First difference | kind from the script; before each act other than `ShortToolView` (yes or no) |
| Parts acting in `integrated` | only `ShortToolView`; packet group (`CompiledPrompt`, `PlanElement`, `SessionScope`, `SessionRank`, `SessionRecall`); `MaskingTuned`; `ApplyGate`; `LoopChecks` |
| Act before wrong part or deciding step | yes; only later; no act other than `ShortToolView` |
| Program step from act to failure (Rule A) | yes; no |
| Suspected defect | named part and place in the code; none found |
| Last check before the end | none; did not cover the wrong part; wrong expected value; showed the failure |
| Unmet requirement | stated rule of the request; earlier behavior that must stay; rule not stated in the request; unfinished work; error after cut replies; not decided |
| Class of cause | other parts excluded; fault of a part (Rule A); not established |

For a recovered pair, the wrong part, the last check and the unmet requirement describe the undelivered `level1` run.

### Efficiency and cost

The script reproduces the efficiency table of `bare`, `level1` and `integrated` from the results page:
delivered tasks for each GPU hour, delivered runs for each GPU hour, generated tokens for each delivered task, median time of a turn and delivery rate.

The script splits the extra GPU seconds and generated tokens of `integrated` against `level1` by pairs with and without a packet in `integrated`.
It also reports the calls, generated tokens and wall time of the extra `PlanElement` calls from `endpoint-integrated.log`, and notes that this wall time comes from the endpoint clock, which is another clock than the engine GPU seconds.

### When a cause is established

A cause is established only by the two rules of [context-method-loss-classes.md](context-method-loss-classes.md#when-a-cause-is-established):

1. Runs from the same state, with and without only the named part, differ more than runs with no difference do.
2. The record shows each step from the part to the failure, and the program (not the model) made each step.

Each other explanation is a hypothesis. No sentence on this page names the size or a limit of the model as an established cause.

## Records and runs of the script

The records are the 708 counted runs (seeds 88 to 91) of `bare`, `level1` and `integrated` from the [round](integrated-round-small-parts-results.md).
They stay on the development server. Seed 92 (123 runs) is excluded from every count and table.
The script verified all published totals and matched each one with no difference.

| Item | Value |
| --- | --- |
| Commit with the rules, the script and its test | `9ed0760f151b8009d499c185f0aefff5b8861208`, 2026-12-30 at 09:28:12 UTC |
| First count (initial run with log `kept_steps` upper limit) | 2026-12-30, 09:29:34 to 09:33:20 UTC |
| `TestSmallPartsReplay` on the 236 `integrated` runs (CPU) | 2026-12-30, 09:49:22 to 10:05:08 UTC (932.1 s, 236 of 236 passed) |
| Initial two runs with `--integrated-replay` (original script) | 2026-12-30, 10:05:20 to 10:09:11 UTC and 10:09:11 to 10:12:58 UTC (output SHA-256 `cdf0ab67a172299d8d349e65c9b26b426e77c833d23735fdd740af6101eb914b`) |
| Final two runs with `--integrated-replay` (corrected script) | 2026-12-30, 11:06:18 to 11:09:49 UTC and 11:09:49 to 11:13:07 UTC |
| Original SHA-256 of `scripts/research/small_parts_loss_classes.py` | `8e38a9070ac8c11eec02d4084fb7215dde3d0c7f228aebbe59f58a8c9ded30d9` |
| Corrected SHA-256 of `scripts/research/small_parts_loss_classes.py` | `886d9186d8f4b73c9761cb0cc34901789e92a1ae50f80a19da42dc501189684b` |
| SHA-256 of the corrected script output, equal in both final runs | `afe36136f2d0e815d0893d23ebb98bf5ec5f6b9d270bb483fbb3e7afa5d8c310` |
| SHA-256 of `integrated-small-parts.jsonl` (private replay output) | `587c8f1bcf026e6097c22de534ab74a9e91699950b5f5be913ea1b9f9254ac10` |

**Later corrections after the rules commit (review and CI checks of GF-1523).** No rule, outcome, loss class or Rule B result changed. Five corrections were made:

1. **Admitted engine calls only.** The original script counted all `engine_call` records, which included 60 requests refused by the relay at the token limit (24 in `level1`, 36 in `integrated`). The corrected script counts only records with a relay `"call"` number (matching `phase0_relay.py`), skips refused records in `answered_turns` and prints the refusal count separately.
2. **Command cleaning before `measure`.** The original script ran `remove_variables` only on an unused command count after `measure` had already read the records. The corrected script applies `remove_variables` to a copy before `measure` and `loss_class` analyze commands, while keeping the original messages for comparing model inputs. No delivery total or loss class changed.
3. **Turn index of first differences.** The corrected script prints the turn index of each `reply to an equal input` pair (227 on turn 0, 5 on turn 1 and 1 on turn 2 across all 233 pairs; 38 on turn 0 and 3 on turn 1 across the 41 changed pairs).
4. **Power calculation for the follow-up test.** Repeating the registration's `power4.py` allocation on the round's `level1` distribution gave 0.445 (below 0.50) for a +5-point gain in the gain-and-loss case, so no follow-up round is proposed at this cost.
5. **Safe last-message lookup in `is_plan_call`.** Replaced `messages[-1]` with `next(reversed(body.get("messages") or ()), None)` to fix SonarCloud finding `pythonbugs:S6466`; the script output did not change.

**How `MaskingTuned` was found in View 1.** `TestSmallPartsReplay` ran on the 236 counted `integrated` runs on the processor of the development server, with the CPU tokenizer and the V3 parse service.
It passed on all 236 runs with zero faults and found `masking_tuned_full > 0` in **76 runs** (105 requests changed; 1 request with a packet).
For comparison, the log upper limit (`stage=mask` with `kept_steps` not equal to 0) marked 104 runs.
The log line fires before `CompiledPrompt` replaces old messages with a packet, so 104 includes runs where a packet overwrote the mask.
The replay removes those overwritten requests and also finds non-packet requests where `MaskingTuned` left all tool results in full (`kept_steps = 0`) while Level 1 masked older results.

## Efficiency of each arm

These values match the [results page](integrated-round-small-parts-results.md) for the 236 counted runs (seeds 88 to 91) of each arm.

| Measure | `bare` | `level1` | `integrated` |
| --- | ---: | ---: | ---: |
| Delivered runs, of 236 | 153 | 174 | 179 |
| Delivery rate | 64.83 % (0.6483) | 73.73 % (0.7373) | 75.85 % (0.7585) |
| Delivered tasks, of 59 | 53 | 52 | 54 |
| Delivered tasks for each GPU hour | 2.97 | 3.15 | 2.96 |
| Delivered runs for each GPU hour | 8.59 | 10.53 | 9.81 |
| Generated tokens for each delivered task | 50,504 | 46,238 | 49,323 |
| Median time of a turn, seconds | 4.86 | 5.04 | 5.26 |

## Pair outcomes by part or group

Each part or group splits all 236 pairs of `integrated` against `level1` into rows with and without its act.
The two rows of each part add up to 236 in each view.
`SessionScope`, `SessionRank`, `SessionRecall` and `PlanElement` act only inside a packet (`CompiledPrompt`).
`ShortToolView` acted in all 236 pairs in both views, so this round cannot separate it.

| Part or group | Act | View 1 (`integrated`): Harmed | Rec. | Both | Neither | All | Harmed tasks | Rule B (V1) | View 2 (`level1` replay): Harmed | Rec. | Both | Neither | All | Harmed tasks | Rule B (V2) | Rule B (both) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | with act | 7 | 7 | 27 | 20 | 61 | 7 | no | 7 | 8 | 33 | 23 | 71 | 5 | no | no |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | without act | 12 | 17 | 128 | 18 | 175 | 10 | — | 12 | 16 | 122 | 15 | 165 | 8 | — | — |
| `PlanElement` (inside a packet) | with act | 6 | 6 | 22 | 20 | 54 | 6 | no | 7 | 8 | 33 | 23 | 71 | 5 | no | no |
| `PlanElement` (inside a packet) | without act | 13 | 18 | 133 | 18 | 182 | 10 | — | 12 | 16 | 122 | 15 | 165 | 8 | — | — |
| `SessionScope` (task cards or rules) | with act | 3 | 3 | 9 | 10 | 25 | 3 | no | 4 | 5 | 14 | 11 | 34 | 2 | no | no |
| `SessionScope` (task cards or rules) | without act | 16 | 21 | 146 | 28 | 211 | 11 | — | 15 | 19 | 141 | 27 | 202 | 10 | — | — |
| `SessionRank` (old regions) | with act | 2 | 2 | 8 | 8 | 20 | 2 | no | 2 | 5 | 10 | 7 | 24 | 2 | no | no |
| `SessionRank` (old regions) | without act | 17 | 22 | 147 | 30 | 216 | 11 | — | 17 | 19 | 145 | 31 | 212 | 11 | — | — |
| `SessionRecall` (recalled regions) | with act | 0 | 0 | 0 | 0 | 0 | 0 | no | 0 | 0 | 0 | 0 | 0 | 0 | no | no |
| `SessionRecall` (recalled regions) | without act | 19 | 24 | 155 | 38 | 236 | 12 | — | 19 | 24 | 155 | 38 | 236 | 12 | — | — |
| **`MaskingTuned`** | **with act** | **8** | **7** | **40** | **21** | **76** | **7** | **yes** | **11** | **6** | **44** | **22** | **83** | **6** | **yes** | **yes** |
| **`MaskingTuned`** | **without act** | **11** | **17** | **115** | **17** | **160** | **8** | **—** | **8** | **18** | **111** | **16** | **153** | **8** | **—** | **—** |
| `ApplyGate` | with act | 1 | 4 | 21 | 4 | 30 | 1 | no | 3 | 4 | 17 | 7 | 31 | 2 | no | no |
| `ApplyGate` | without act | 18 | 20 | 134 | 34 | 206 | 12 | — | 16 | 20 | 138 | 31 | 205 | 12 | — | — |
| `LoopChecks` | with act | 0 | 1 | 3 | 0 | 4 | 0 | no | 0 | 0 | 1 | 1 | 2 | 0 | no | no |
| `LoopChecks` | without act | 19 | 23 | 152 | 38 | 232 | 12 | — | 19 | 24 | 154 | 37 | 234 | 12 | — | — |
| Any part other than `ShortToolView` | with act | 10 | 13 | 73 | 30 | 126 | 9 | no | 14 | 14 | 62 | 30 | 120 | 9 | no | no |
| Any part other than `ShortToolView` | without act | 9 | 11 | 82 | 8 | 110 | 7 | — | 5 | 10 | 93 | 8 | 116 | 5 | — | — |
| `ShortToolView` | with act | 19 | 24 | 155 | 38 | 236 | 12 | no | 19 | 24 | 155 | 38 | 236 | 12 | no | no |
| `ShortToolView` | without act | 0 | 0 | 0 | 0 | 0 | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | — | — |

**Observations.**

- **`MaskingTuned` is the only part that meets Rule B.** It meets all four points in both views: 8 harmed vs 7 recovered (7 tasks) in View 1, and 11 harmed vs 6 recovered (6 tasks) in View 2, while the remaining pairs show net recovery in both views (+6 in View 1, +10 in View 2).
- **Sensitivity note on `MaskingTuned`.** With the log upper limit (`kept_steps` not equal to 0, 104 runs) instead of the replay (76 runs), View 1 gave 10 harmed vs 11 recovered (Rule B not met in View 1). Removing the packet-overwritten runs via `TestSmallPartsReplay` dropped 6 recovered pairs and 2 harmed pairs from `MaskingTuned` and added 2 recovered pairs where `MaskingTuned` kept 5 steps (`kept_steps = 0`) while Level 1 masked. The margin in View 1 is one pair (8 vs 7).
- **Packet group (`CompiledPrompt` + `SessionScope` + `SessionRank` + `SessionRecall` + `PlanElement`).** Pairs with a packet are tied in View 1 (7 harmed, 7 recovered) and slightly positive in View 2 (7 harmed, 8 recovered). Neither view meets Rule B.
- **`ApplyGate` and `LoopChecks`.** `ApplyGate` has more recovered than harmed pairs in both views (4 recovered against 1 harmed in View 1, 4 against 3 in View 2). `LoopChecks` has 1 recovered against 0 harmed in View 1 and a tie (0 recovered against 0 harmed) in View 2; it has class Not tested for itself.

## Loss classes of harmed and recovered pairs

For a harmed pair, `level1` has class `delivered` and `integrated` has the loss class shown.
For a recovered pair, `integrated` has class `delivered` and `level1` has the loss class shown.
No pair in either arm has class `correct work that a limit ended` (0 in every row).

### View 1: act in the `integrated` run

| Part or group | Act | Harmed (`level1` delivered → `integrated`): false claim | limit on wrong work | error | all | Recovered (`level1` → `integrated` delivered): false claim | limit on wrong work | error | all |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | with act | 4 | 3 | 0 | 7 | 7 | 0 | 0 | 7 |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | without act | 8 | 3 | 1 | 12 | 11 | 6 | 0 | 17 |
| `PlanElement` (inside a packet) | with act | 3 | 3 | 0 | 6 | 6 | 0 | 0 | 6 |
| `PlanElement` (inside a packet) | without act | 9 | 3 | 1 | 13 | 12 | 6 | 0 | 18 |
| `SessionScope` (task cards or rules) | with act | 2 | 1 | 0 | 3 | 3 | 0 | 0 | 3 |
| `SessionScope` (task cards or rules) | without act | 10 | 5 | 1 | 16 | 15 | 6 | 0 | 21 |
| `SessionRank` (old regions) | with act | 2 | 0 | 0 | 2 | 2 | 0 | 0 | 2 |
| `SessionRank` (old regions) | without act | 10 | 6 | 1 | 17 | 16 | 6 | 0 | 22 |
| `SessionRecall` (recalled regions) | with act | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `SessionRecall` (recalled regions) | without act | 12 | 6 | 1 | 19 | 18 | 6 | 0 | 24 |
| `MaskingTuned` | with act | 4 | 4 | 0 | 8 | 4 | 3 | 0 | 7 |
| `MaskingTuned` | without act | 8 | 2 | 1 | 11 | 14 | 3 | 0 | 17 |
| `ApplyGate` | with act | 0 | 1 | 0 | 1 | 3 | 1 | 0 | 4 |
| `ApplyGate` | without act | 12 | 5 | 1 | 18 | 15 | 5 | 0 | 20 |
| `LoopChecks` | with act | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| `LoopChecks` | without act | 12 | 6 | 1 | 19 | 17 | 6 | 0 | 23 |
| Any part other than `ShortToolView` | with act | 6 | 4 | 0 | 10 | 10 | 3 | 0 | 13 |
| Any part other than `ShortToolView` | without act | 6 | 2 | 1 | 9 | 8 | 3 | 0 | 11 |
| `ShortToolView` | with act | 12 | 6 | 1 | 19 | 18 | 6 | 0 | 24 |
| `ShortToolView` | without act | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### View 2: replay prediction on the `level1` run

| Part or group | Act | Harmed (`level1` delivered → `integrated`): false claim | limit on wrong work | error | all | Recovered (`level1` → `integrated` delivered): false claim | limit on wrong work | error | all |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | with act | 5 | 2 | 0 | 7 | 6 | 2 | 0 | 8 |
| Packet group (`CompiledPrompt` + context method + `PlanElement`) | without act | 7 | 4 | 1 | 12 | 12 | 4 | 0 | 16 |
| `PlanElement` (inside a packet) | with act | 5 | 2 | 0 | 7 | 6 | 2 | 0 | 8 |
| `PlanElement` (inside a packet) | without act | 7 | 4 | 1 | 12 | 12 | 4 | 0 | 16 |
| `SessionScope` (task cards or rules) | with act | 3 | 1 | 0 | 4 | 4 | 1 | 0 | 5 |
| `SessionScope` (task cards or rules) | without act | 9 | 5 | 1 | 15 | 14 | 5 | 0 | 19 |
| `SessionRank` (old regions) | with act | 1 | 1 | 0 | 2 | 4 | 1 | 0 | 5 |
| `SessionRank` (old regions) | without act | 11 | 5 | 1 | 17 | 14 | 5 | 0 | 19 |
| `SessionRecall` (recalled regions) | with act | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `SessionRecall` (recalled regions) | without act | 12 | 6 | 1 | 19 | 18 | 6 | 0 | 24 |
| `MaskingTuned` | with act | 6 | 5 | 0 | 11 | 4 | 2 | 0 | 6 |
| `MaskingTuned` | without act | 6 | 1 | 1 | 8 | 14 | 4 | 0 | 18 |
| `ApplyGate` | with act | 2 | 1 | 0 | 3 | 4 | 0 | 0 | 4 |
| `ApplyGate` | without act | 10 | 5 | 1 | 16 | 14 | 6 | 0 | 20 |
| `LoopChecks` | with act | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `LoopChecks` | without act | 12 | 6 | 1 | 19 | 18 | 6 | 0 | 24 |
| Any part other than `ShortToolView` | with act | 9 | 5 | 0 | 14 | 11 | 3 | 0 | 14 |
| Any part other than `ShortToolView` | without act | 3 | 1 | 1 | 5 | 7 | 3 | 0 | 10 |
| `ShortToolView` | with act | 12 | 6 | 1 | 19 | 18 | 6 | 0 | 24 |
| `ShortToolView` | without act | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## First difference of all pairs and the 43 changed pairs

| First difference | Harmed | Recovered | Delivered in both | In no arm | All 236 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `reply to an equal input` | 19 | 22 | 154 | 38 | 233 |
| `tool result` | 0 | 1 | 0 | 0 | 1 |
| `other` | 0 | 1 | 1 | 0 | 2 |
| `packet` | 0 | 0 | 0 | 0 | 0 |
| `masking` | 0 | 0 | 0 | 0 | 0 |
| `tool result, only digits differ` | 0 | 0 | 0 | 0 | 0 |
| `repair of reply` | 0 | 0 | 0 | 0 | 0 |
| `never` | 0 | 0 | 0 | 0 | 0 |
| all | 19 | 24 | 155 | 38 | 236 |

**First difference before each act other than `ShortToolView`.**
In **all 43 of the 43 changed pairs** (19 of 19 harmed and 24 of 24 recovered), the first difference came before each act of a part other than `ShortToolView`.

- In 41 of the 43 changed pairs (all 19 harmed and 22 recovered), the messages were equal on the first differing turn (38 on turn 0 and 3 on turn 1), while `ShortToolView` shortened the tool definitions (`tools`). The model wrote a different reply on that turn.
- In 1 recovered pair (`other`), the date in the system message of the client changed across midnight.
- In 1 recovered pair (`tool result`), a file search returned paths in a different order.

**Comparison with the published chance rate.**
This round has **43 changed pairs of 236** (18.2 %: 19 harmed and 24 recovered).
The [published chance rate](chance-rate-and-session-reach.md) for two equal passes of 108 pairs is **4 changed pairs of 108** (3.7 %, task bootstrap 95 % interval 0.9 % to 7.4 %).
This comparison is descriptive and claims no proof.
The two measurements used different task splits, seeds and machines.
Here `ShortToolView` changed the tool definitions on every first turn, and 233 of 236 pairs first differed in a reply to equal messages (227 on turn 0, 5 on turn 1 and 1 on turn 2); whether `ShortToolView` caused that early divergence is a hypothesis, because neither cause rule isolates it.

## Reading of the 19 harmed and 24 recovered pairs

The author read both runs of all 19 harmed and 24 recovered pairs with the fixed reading form.
The completed form stays with the private records on the development server.
This table gives only the sums of the form.
For a recovered pair, the last check and the unmet requirement describe the undelivered `level1` run.

| Field and value | Harmed (19) | Recovered (24) | All changed (43) |
| --- | ---: | ---: | ---: |
| **First difference before other acts**: yes | 19 | 24 | 43 |
| no | 0 | 0 | 0 |
| **Act before wrong part or deciding step**: yes | 3 | 8 | 11 |
| only later | 7 | 5 | 12 |
| no act other than `ShortToolView` | 9 | 11 | 20 |
| **Program step from act to failure (Rule A)**: yes | 0 | 0 | 0 |
| no | 19 | 24 | 43 |
| **Suspected defect**: found | 0 | 0 | 0 |
| none found | 19 | 24 | 43 |
| **Last check before the end**: none | 6 | 10 | 16 |
| did not cover the wrong part | 11 | 14 | 25 |
| wrong expected value | 0 | 0 | 0 |
| showed the failure | 2 | 0 | 2 |
| **Unmet requirement**: stated rule of the request | 12 | 18 | 30 |
| earlier behavior that must stay | 0 | 0 | 0 |
| rule not stated in the request | 0 | 0 | 0 |
| unfinished work | 6 | 6 | 12 |
| error after cut replies | 1 | 0 | 1 |
| not decided | 0 | 0 | 0 |
| **Class of cause**: other parts excluded | 9 | 11 | 20 |
| fault of a part (Rule A) | 0 | 0 | 0 |
| not established | 10 | 13 | 23 |

**Observations from the reading.**

- In 9 of the 19 harmed pairs, no part other than `ShortToolView` acted. Those 9 pairs exclude the packet group, `MaskingTuned`, `ApplyGate` and `LoopChecks` as their cause.
- In 7 of the 10 remaining harmed pairs, the first act of another part came only after the wrong file or program was already written (or on a client compaction request after the work was already done).
- In 3 harmed pairs, an act other than `ShortToolView` came before the wrong part or the token limit. In each of these 3 pairs, the packet or compaction mask carried accurate facts from the transcript, and the model (not the program) wrote the wrong code or looped until the token limit.
- In the 8 harmed pairs where `MaskingTuned` acted in View 1, the act occurred mainly on client compaction requests or pre-packet turns where `MaskingTuned` kept more tool results than Level 1. No record showed a program step from `MaskingTuned` to the failure.
- In 25 of the 43 failed runs (11 harmed, 14 recovered), a test command ran and passed before the end, but it did not cover the failing requirement.

## Cost of `integrated` against `level1`

`integrated` used 6,181 more GPU seconds (+10.4 %) and 259,039 more generated tokens (+10.8 %) than `level1` across the 236 pairs.

| Pairs | Number | GPU s, `level1` | GPU s, `integrated` | Extra GPU s | Generated tokens, `level1` | Generated tokens, `integrated` | Extra tokens | Engine calls, `level1` | Engine calls, `integrated` | Gen s, `level1` | Gen s, `integrated` | Prompt s, `level1` | Prompt s, `integrated` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| With a packet in `integrated` | 61 | 19,061 | 26,160 | +7,099 | 755,177 | 1,012,342 | +257,165 | 1,970 | 2,478 | 16,323 | 21,909 | 2,517 | 4,022 |
| Without a packet in `integrated` | 175 | 40,450 | 39,531 | -919 | 1,649,209 | 1,651,083 | +1,874 | 3,698 | 3,402 | 35,580 | 35,557 | 4,500 | 3,679 |
| All pairs | 236 | 59,511 | 65,692 | +6,181 | 2,404,386 | 2,663,425 | +259,039 | 5,668 | 5,880 | 51,904 | 57,466 | 7,017 | 7,701 |

Engine calls count only requests admitted by the relay (those with a `"call"` number).
The relay refused 24 engine requests in `level1` and 36 in `integrated` at the token limit, and those refused requests are excluded above.
All 211 extra `PlanElement` calls were admitted.

### Extra calls of `PlanElement`

| Source | Calls | Generated tokens | Time (s) | Note |
| --- | ---: | ---: | ---: | --- |
| Endpoint log (`stage=plan_element`, `calls > 0`) | 211 | 23,174 | 1,409.4 | Endpoint wall clock, which is another clock than the engine GPU seconds; outcomes: `made` 132, `invalid` 77, `too_large` 2 |
| Engine call records (`tool_choice=none`, plan prompt) | 211 | 23,174 | 1,371.0 | Sum of engine prompt and generation timings; included in the `integrated` GPU seconds above |

**Observations.**

- **All net extra GPU time and almost all extra generated tokens come from the 61 pairs with a packet** (+7,099 GPU seconds, +257,165 generated tokens).
- **The 175 pairs without a packet were faster in `integrated`** (-919 GPU seconds), mainly because prompt reading time fell from 4,500 to 3,679 seconds while generation time stayed flat (35,580 vs 35,557 seconds).
- **`PlanElement` made 211 extra model calls** (23,174 generated tokens; 1,409.4 seconds of endpoint wall time, or 1,371.0 seconds of engine timing). Of the 211 calls, 77 (36.5 %) produced an invalid plan format and 2 were too large to fit.
- Because the endpoint log measures wall time with the endpoint clock (which includes token counting after the call), do not subtract 1,409.4 seconds directly from the engine GPU seconds. The engine timing sum (1,371.0 seconds) uses the engine clock and accounts for about 19 % of the +7,099 extra GPU seconds in the packet pairs.

## Observations, hypotheses and established causes

| Statement | State |
| --- | --- |
| In 9 of the 19 harmed pairs, no part other than `ShortToolView` acted, so those other parts did not cause those failures | established |
| In all 43 changed pairs, the first difference between `level1` and `integrated` occurred before any act of a part other than `ShortToolView` | established |
| Overall GPU time rose by 6,181 s (+7,099 s in the 61 pairs with a packet and -919 s in the 175 pairs without a packet) | established |
| `PlanElement` made 211 admitted extra calls (77 invalid, 132 made, 2 too large), totaling 23,174 generated tokens and 1,409.4 s of endpoint wall time | established |
| `MaskingTuned` harms delivery in the integrated arm or offsets gains of other parts | hypothesis (pointed to by Rule B, not proved) |
| The packet and `PlanElement` caused longer runs or looping in some packet pairs | hypothesis |
| `ShortToolView` reduced prompt reading time in pairs without a packet and caused early reply divergence (227 pairs on turn 0, 5 on turn 1 and 1 on turn 2) | hypothesis |

The records do not separate a limit of the model from other explanations. This page does not name the size or a limit of the model as an established cause.

## Defects

**No repairable defect was found** in the 43 changed pairs that were read (19 harmed and 24 recovered).
The author did not inspect the 193 unchanged pairs, so this search does not prove that no defect exists in those pairs.
The high invalid rate of `PlanElement` calls (77 of 211 calls) is an efficiency observation, not a program defect linked to a failure.

## No removal

**Nothing is removed.** No switch, default, product code, task or split changes in this work.
Under [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), a result of No difference keeps all nine parts off and eligible.

Five parts have the class **Not tested**:

- `LoopChecks` (1 undelivered `level1` task in this round; below 4)
- `SessionRecall` (0 undelivered `level1` tasks in this round; below 4)
- `SyntaxCheck` (2 undelivered `level1` tasks in this round; below 4; not in the round)
- `SessionRuleGate` (0 undelivered `level1` tasks; below 4; not in the round)
- `SessionRowRepair` (0 undelivered `level1` tasks; below 4; not in the round)

A part with the class Not tested leaves release 4.0 only with the explicit approval of Isaac by name.

## Next experiment

The fixed rule (Rule B) points to `MaskingTuned` in both views, and no repairable defect was found.
However, **no follow-up round is proposed at this cost**, because the 4-seed power for a +5-point gain falls below 0.50 in the gain-and-loss case within the 45 GPU hour limit.

- **Candidate design checked.** Two arms (`level1` with `ATLAS_CONTEXT_METHOD=off`, `ATLAS_SWITCHES_ON=` against `integrated` without `MaskingTuned`: `ATLAS_CONTEXT_METHOD=full`, `ATLAS_SWITCHES_ON=ApplyGate,LoopChecks,PlanElement,ShortToolView`) on the 59 tasks of `phase0-development-split-v7` across 4 new seeds (472 scored runs), using the graphics card of the development server.
- **Cost from block time.** In the integrated round, 4 seeds of `level1` and `integrated` summed to 125,203 row GPU seconds (34.78 row GPU hours).
  Applying the round's block-time factor of 1.171 (73.4 block GPU hours divided by 62.7 model-call GPU hours, about 17 % above the row sum) gives **40.7 block GPU hours**, plus about 0.5 GPU hours for a 6-run smoke check: **about 41.2 block GPU hours**.
  Adding a fifth seed would cost about 51.4 block GPU hours, above the 45 GPU hour limit.
- **Power (4 seeds of 59 tasks, exact one-sided sign test at alpha = 0.10).**
  Simulations of 4,000 rounds each (random seeds 1552 and 1553) using the exact allocation method of the [registration](integrated-round-small-parts.md#power) (`power4.py`: gain-and-loss adds `gain + 3` points on half the tasks and subtracts 3 points on the other half) with the round's `level1` per-task delivery distribution (`0: 7, 1: 4, 2: 5, 3: 12, 4: 31` out of 4 seeds; Beta prior `k + 0.5, 4.5 - k`) give:

| True gain | All tasks | Half of the tasks | Gain and loss |
| --- | ---: | ---: | ---: |
| 0 points (false Gain) | 0.077 (0.08) | 0.080 (0.08) | 0.065 (0.07) |
| +3 points | 0.317 (0.32) | 0.318 (0.32) | 0.260 (0.26) |
| +5 points | 0.549 (0.55) | 0.522 (0.52) | **0.445 (0.44)** |

  In the gain-and-loss case for +5 points, seeds 1552 and 1553 gave 0.442 and 0.448 (mean **0.445**).
  For comparison, the registration's earlier v4 prior gave 4-seed power for +5 points of 0.57 (all tasks), 0.55 (half of the tasks) and 0.46 (gain and loss).
- **Consequence.** Because power for a +5-point gain is **0.445** (below 0.50) in the gain-and-loss case at 41.2 block GPU hours, the power gate is not met and **no follow-up round follows from this search at this cost**.
  Board item GF-1613 (filed before this correction) does not meet the power gate and should not proceed.
  All nine parts stay off and eligible for a later integrated round under [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md).

## Who read the private checks

The build session that wrote this page (GF-1523) read hidden check outputs and transcripts of the 43 changed pairs.
The review session for GF-1523 read anonymized actions and grade changes in both runs of 6 harmed and 8 recovered pairs and checked the form totals for all 43; it did not read every transcript or inspect the sealed confirmation set.
The plan session read only ungraded act counts and published totals, with no hidden checks or expected values.

Any session that read hidden checks or expected values (including both the build session and the review session of GF-1523) must not:

- tune a mechanism, a selector, a stop rule or prompt text on these 59 tasks;
- choose tasks, seeds or limits for a later test after inspecting these outcomes.

## Limits

- The splits in this page were not registered before the round. They have no hypothesis test and no p-value.
- Rule B is a pointer to a test and not proof of a cause. In View 1, `MaskingTuned` passed Rule B by one pair (8 harmed vs 7 recovered), and the log upper limit did not meet Rule B in View 1.
- The author alone read all 43 changed pairs and knew the arm and grade of each run.
- `ShortToolView` acted in every run of `integrated` (changing tool definitions on every first turn). Replies to equal messages first differed in 233 of 236 pairs (227 on turn 0, 5 on turn 1 and 1 on turn 2), and neither cause rule isolates `ShortToolView`.
- The 59 tasks are development tasks. Any decision on defaults needs fresh runs and follows the registered gate rules.
- Private records, replay outputs and the completed reading form stay on the development server. This page contains no private task name, task text, model text, hidden check name or expected value.
