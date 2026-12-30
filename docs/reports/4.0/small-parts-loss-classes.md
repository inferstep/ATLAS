# Search of the integrated round for parts that offset each other

This page searches the stored records of the
[integrated round with the small parts](integrated-round-small-parts-results.md)
for parts that offset each other ([issue #1199](https://github.com/inferstep/ATLAS/issues/1199)).
In that round, `integrated` delivered 179 of 236 runs, `level1` delivered 174 and `bare` delivered 153.
The registered outcome is No difference.
The registered consequence is this search before any screening round or removal.

This page uses stored records only. No model runs for this page.
Only the four complete seeds (88 to 91) count. Seed 92 is partial and is in no table.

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

The author had not joined acts with outcomes or read any transcript or grade of the 708 counted runs before this commit.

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
