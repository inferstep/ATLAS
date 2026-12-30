# Registration of the integrated round with the small parts

Registered on 2026-12-26, before the first run. This page holds no result.
Part 5, sections 5.1 and 5.5, Part 7, section 7.8, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.
[Issue #1199](https://github.com/inferstep/ATLAS/issues/1199) holds this round and the decision after it.

**Question 1.** Does the endpoint with the context method and five small parts deliver more than Level 1?

**Question 2.** Does it deliver more than the bare engine?

- The **endpoint** is the program `atlas-endpoint` between the coding client and the model server (the engine).
- **Level 1** is the endpoint with its product default.
- The **context method** replaces the old part of a long session with one message, the **packet**. It has the switches `CompiledPrompt`, `SessionScope`, `SessionRank` and `SessionRecall`.
- A **small part** is one of the eight switches of the [count of the small parts](small-parts-count.md). This round has five of them.
- An **arm** is one configuration of the round. The three arms are `bare`, `level1` and `integrated`.
- A **triple** is the three runs of one task and one seed, one run in each arm.
- A run is **delivered** when its row has the status `ok` and the grade `pass`. A task is delivered in an arm when one or more of its runs are delivered.
- A **session script** is a task with more than one user message.
- The **registered test** is the exact one-sided sign test on the task differences, with the limit 1/10.

## Why there is a round

The [round of the evidence chain](integrated-round-evidence-chain.md#results) and the [round of the context method](integrated-round-context-method-results.md) each tested one group of parts. Both gave No difference.
No round has tested the eligible parts together.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) demands a measured gain before a mechanism becomes a part of the product.
[ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) permits a test of several mechanisms together. The tests of single parts come after a gain.
The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply to this round.

## Arms

| Property | `bare` | `level1` | `integrated` |
| --- | --- | --- | --- |
| Path of a request | client, engine | client, endpoint, engine | client, endpoint, engine |
| Harness `scripts/eval/phase0.py` | `--arm A` | `--arm B` | `--arm B` |
| Program | none | `atlas-endpoint` | the same file as `level1` |
| `ATLAS_CONTEXT_METHOD` | none | `off` | `full` |
| `ATLAS_SWITCHES_ON` | none | not set | `ApplyGate,LoopChecks,MaskingTuned,PlanElement,ShortToolView` |

`level1` is the product default of the commit of the round. The two endpoint arms differ only in these two settings, the `HOME` folder, the key file and the port.
Each of them has its own process and its own log. Only one run is active at a time.

### Parts that are on, off and not built

[The pipeline inventory](pipeline-inventory.md) describes each part.

| State | Parts |
| --- | --- |
| On in `level1` and in `integrated`, with a switch | `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots`, `SavedStart` |
| On in `level1` and in `integrated`, with no switch | The rows of the inventory with the state "on" and the switch "none", for example the session store, the request record, the token budget and the client profile |
| On in `integrated` only | The context method: `CompiledPrompt`, `SessionScope`, `SessionRank`, `SessionRecall`. The five small parts: `ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement`, `ShortToolView` |
| Off in each arm | `EvidenceChain`, `SyntaxCheck`, `SessionRuleGate`, `SessionRowRepair`, `SaveEngineRequests`, and each other row of the inventory with the state "off" |
| Not built | The rows of the inventory with the state "not built" |

**The saved start does not act.** `ATLAS_SAVED_START` is not set, so it has its default `true`. `ATLAS_SAVED_START_FOLDER` is not set, so it is empty.
With an empty folder, the endpoint saves no engine state. This is equal in the two endpoint arms.

### Why each part is in the round or not

| Part | In the round | Reason |
| --- | --- | --- |
| The context method | yes | Its [round](integrated-round-context-method-results.md) gave No difference, and it was near Harm: 20 against 25 delivered runs of 54. ADR 0027 keeps it eligible. A [later change](compiled-prompt.md#the-phrases-for-a-changed-file) ([#1947](https://github.com/inferstep/ATLAS/pull/1947)) repaired the known gap of the packet. In that round, its rank, its recall and the small parts were off |
| `ApplyGate`, `LoopChecks`, `MaskingTuned`, `PlanElement`, `ShortToolView` | yes | Each one acts in four or more tasks of the [count](#count-before-the-round) |
| `EvidenceChain` | no | The endpoint does not start with `EvidenceChain` and the context method on together |
| `SyntaxCheck`, `SessionRuleGate`, `SessionRowRepair` | no | They act in 3, 0 and 0 tasks of the count. The rule needs four. They stay off and eligible |

The round has no arm with the context method alone. Such an arm adds about 17 to 20 GPU hours. After a Gain, the screening round answers which part helps.

### Open risks

These risks are known before the round. They do not stop it.

- **The phrases for a changed file.** No model has read the rows that #1947 added to the packet.
- **`PlanElement` with the held packet.** Its [harm test](plan-element-replay-results.md) gave NO HARM with an earlier form of the packet. The harm with the present, [held form](held-compiled-prompt-replay-results.md) is not measured.
- **`SessionRecall`.** It has no harm test with a model. It acted in no stored run, so it probably does not act in this round.
- **`SessionRank`.** Its [newest harm test](session-index-repaired-replay-results.md) gave NO HARM. No live round has tested it.
- **`LoopChecks`.** It [failed its frozen replay rule](loop-gate-replay.md). It acts in five tasks of the count, so its margin is one task.
- **`MaskingTuned`.** It changes only requests with no packet.

## Tasks

The 59 tasks of the main set of the private suite tag `phase0-development-split-v7`, commit `1d2886a061b8e1713af2d82f5320b1b33e2d48e0`.
The SHA-256 of its `suite.json` is `36e9c791653960e9e96989895d046cedde9f7777727591f494ece2dea2eeb3d5`.
The set has 8 short, 21 medium and 30 long tasks. 18 of the 59 tasks are session scripts.
The regression group of the suite is not in the round. The confirmation split stays sealed: this round reads no file of it.
The [page of the development split](../phase0-development-split.md) tells how the split changed after the tag v4.

## Seeds and run order

The seeds are 88, 89, 90, 91 and 92. Each arm has 59 tasks and five seeds, thus 295 runs. The round has 885 runs.

| Seeds | Use |
| --- | --- |
| 20 to 79 | Used or reserved by other rounds |
| 80 to 84 | The [round of the evidence chain](integrated-round-evidence-chain.md) |
| 85 to 87 | The [round of the context method](integrated-round-context-method.md) |
| 88 to 92 | This round |
| 99 | Smoke checks, with no score |

A read-only scan ran on the development server on 2026-12-26, from 17:01 to 17:08 UTC.
It read 375 `runs.jsonl` files: 177 files in folders and 198 files in packed archives. The files hold 11,656 rows, and no row has a seed from 88 to 92.
111 other files have the name of an archive, but they are not readable archives. None of them has the name `runs.jsonl`.
95 of them are single compressed files. A second read found none of the five seeds in them. The other 16 are test files of other software.

A new scan before the first scored run must also find no such row. If a seed is used, take the next free seed and record this in the amendment.
The amendment then also gives the changed line `SEEDS` of the calculation block.

- Finish each triple before the next triple. Finish each seed before the next seed.
- The tasks run in the sorted order of their identifiers.
- The first arm of a triple is at the position (task index + seed index) modulo 3 in the list `bare`, `level1`, `integrated`. Both indexes start at 0. The other two arms follow in the order of the list, and `bare` comes after `integrated`.
- The harness has no mode for three arms. So each run is one command for one arm.
- Start a new triple only when the booking or the rental has at least 45 minutes left.

**A block of runs has at most one seed.** The start program is the program that starts the runs, and it enforces this rule:

- It takes exactly one seed, and it stops with an error when it gets two.
- It makes its list of runs from that seed only. It ends at the end of this list, also when time is left.

In the round of the evidence chain, the time alone ended a block. So 4 of its 13 blocks had runs of two seeds.

## Fixed settings

These settings are equal to those of the [round of the evidence chain](integrated-round-evidence-chain.md#fixed-settings). This round uses no V3 image, because no part of the arms calls the V3 service.

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Engine settings | Two slots of 32,768 tokens (`--parallel 2`, 65,536 tokens in total), no host prompt cache (`LLAMA_ARG_CACHE_RAM=0`), no steering vector |
| Limits of the client | Context 32,768 tokens, output 4,096 tokens |
| Limits of a run | `--generated-token-budget` in each arm. The [limits of a run](generated-token-budget.md#the-limits-of-a-run) are equal in the three arms |

| File | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

- **Model calls of the parts.** A part can start a model call. Its tokens and its GPU time count in the `integrated` arm.
- **Images.** Give the images to Docker and to the harness by their IDs, not by a tag.
- **Check by hand.** Do this check before the first run of each block. Compare the images, the engine settings, the two slots and the model file with these tables. The rows of the harness do not hold these values.

## Count before the round

The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) demand this count: the tasks with one or more undelivered Level 1 runs in which the part would act.
The [count of the small parts](small-parts-count.md#the-rules) defines when each part acts.

The stored runs are the `level1` runs of the round of the evidence chain, with the seeds 80 to 84.
`TestSmallPartsReplay` sent their requests through the endpoint two times on 2026-12-25. This page reads the stored output of both passes again, for the 59 tasks only. No model ran.
Both passes give the same table. The 59 tasks have 295 runs. 102 runs of 33 tasks are not delivered.

| Part and case | Runs | Undelivered runs | Tasks | Tasks with an undelivered run | Class |
| --- | ---: | ---: | ---: | ---: | --- |
| `MaskingTuned`, context method off | 138 | 61 | 44 | 27 | four or more |
| `MaskingTuned`, context method full | 108 | 52 | 41 | 26 | four or more |
| `MaskingTuned`, context method full, only requests with a packet | 0 | 0 | 0 | 0 | below four |
| `ShortToolView` | 295 | 102 | 59 | 33 | four or more |
| `LoopChecks` | 6 | 5 | 6 | 5 | four or more |
| `LoopChecks`, only repeated output | 3 | 2 | 3 | 2 | below four |
| `LoopChecks`, only a repeated tool call | 3 | 3 | 3 | 3 | below four |
| `ApplyGate` | 40 | 21 | 20 | 11 | four or more |
| `SyntaxCheck` | 9 | 4 | 4 | 3 | below four |
| `SessionRuleGate`, typed rules | 0 | 0 | 0 | 0 | below four |
| `SessionRowRepair` | 0 | 0 | 0 | 0 | below four |
| `PlanElement`, context method full | 75 | 34 | 35 | 18 | four or more |

**Decision: each of the five small parts has four or more tasks, so all five stay in the `integrated` arm and the round can start.**

The stored counts of the context method come from two other pages:

| The context method would send | Tasks with such an undelivered run | Source |
| --- | ---: | --- |
| a packet | 18 of 59 | The same replay: 75 runs have a packet, and 34 of them are not delivered |
| a packet | 5 and 4 of 12 scripts | [The two stored sets](integrated-round-context-method.md#count-before-the-round) of the context method round |
| a task card or a session rule | 4 and 3 of 12 scripts | The same two sets |
| an old region | 5 and 4 of 12 scripts | The same two sets |
| a recall | 0 and 0 of 12 scripts | The same two sets |
| a packet | 6 of 18 scripts | [The count after the context method round](integrated-round-context-method-results.md#count-before-and-after-the-round) |

- **Some task texts changed after these records.** The records have the requests of the tag v4. The tags [v5](../phase0-development-split.md#correction-of-the-requests-for-split-v5), [v6](../phase0-development-split.md#correction-of-the-requests-for-split-v6) and [v7](../phase0-development-split.md#correction-of-a-request-for-split-v7) corrected requests. So the counts of this round can be different.
- The count of the old regions is older than the [newest rule of the rank](session-index-request-place.md).
- The replay sends the requests of stored Level 1 runs. A model that receives a packet or a short tool text can work in another way.

The [count block](#count-block) made the first table.

## Comparisons

The primary measure is the delivery of each task: the number of its delivered runs, from 0 to 5.

**Primary comparison: `integrated` against `level1`.** The registered test runs on the 59 task differences, in both directions.

**Second comparison: `integrated` against `bare`.** The test is the same. The order of the two comparisons is fixed.
The second comparison supports a claim only after a Gain in the primary comparison. So the level of the round stays 0.10.
The compute guard is not a part of the second comparison. The results page gives the GPU cost of both arms beside the sentence.

**The comparison of `level1` with `bare` is descriptive only.** It has no test and no outcome.

**Intervals.** Both comparisons give the two intervals of ADR 0027:

1. the mean difference of the task delivery rate;
2. the relative change of delivered runs for each GPU hour, over all scheduled runs.

Each interval is a 95 % two-sided percentile bootstrap over the tasks, with 10,000 draws and the random seed 1330.
When a draw has no delivered run in the base arm, the ratio is undefined. Rule 2 of ADR 0027 then does not apply.

## Outcomes of the primary comparison

The **count after the round** comes before the outcome. It uses the same replays and definitions, on the `level1` runs of this round.
It is the number of tasks with an undelivered run in which one or more parts of the `integrated` arm would act: a packet or one of the five small parts.

The rules are checked in the order of this table. The first rule that is true gives the outcome.

| Order | Outcome | Rule | Permitted sentence |
| ---: | --- | --- | --- |
| 1 | No result | A [validity check](#validity-checks) fails, or fewer than three seeds are complete | The round gives no result about the parts. |
| 2 | Harm | p is 0.10 or less for `integrated` below `level1`, and one or more parts acted in four or more tasks of the `integrated` arm, in delivered or undelivered runs | The integrated arm delivers less than Level 1 on these tasks. |
| 3 | Not tested | The count after the round is less than four tasks | The parts would act in undelivered runs of fewer than four tasks, so the round did not test them. |
| 4 | Gain | p is 0.10 or less for `integrated` above `level1`, and the compute guard is met | The integrated arm delivers more than Level 1 on these tasks. |
| 5 | No difference | Each other result | The round does not show a gain or a harm of the integrated arm against Level 1 on these tasks. |

After a Gain, the page adds one sentence of the second comparison:

- With a p-value of 0.10 or less: "The integrated arm also delivers more than the bare engine on these tasks."
- With a larger p-value: "The round does not show that it delivers more than the bare engine."

After each other outcome, the page makes no claim from the second comparison.

**Compute guard.** The compute is equal when the GPU seconds for each 1,000 generated tokens of `integrated` and `level1` differ by 5 % or less.
If they differ by more, a Gain also needs that `integrated` has at least as many delivered tasks for each GPU hour as `level1`.

**The class of each part.** The count after the round also gives one number for each part. A part with fewer than four tasks has the class Not tested for itself, also after a Gain.

## Consequences

These consequences are fixed before the round. The product default does not change in any row.

| Outcome | Consequence |
| --- | --- |
| Gain | The next step is the screening round of the parts that acted (GF-1523, item C of GF-1514). No default changes before its result |
| No difference | All parts of the arm stay off and eligible. The next step is the search for parts that offset each other (GF-1523) |
| Harm | All parts of the arm stay off. The next step is a search for a defect that can be repaired. The round cannot name one part as the cause, so it removes no code |
| Not tested or No result | No statement about the parts, and no removal |

## Loss classes

The classes are those of [Finding 1](level-1-findings-reproduction.md#finding-1-the-end-of-a-run), in the same order:

1. **error**: the run has no verified result;
2. **delivered**: the grade is pass;
3. **correct work that a limit ended**: the final hidden check passes, but the run is not delivered;
4. **false claim**: the client ended the run, and the final hidden check fails;
5. **limit on wrong work**: each other run.

For each pair of arms, a table gives the class of the base run (rows) and the class of the other run (columns).

## What the round reports

For each arm:

- delivered runs and delivered tasks;
- delivered tasks and delivered runs for each GPU hour;
- generated tokens for each delivered task;
- GPU seconds, generated tokens, prompt tokens and model calls;
- latency: the wall time, and the median time of a turn.

For each comparison, side by side:

- **recovered** runs: delivered in the new arm and not in the base arm;
- **harmed** runs: delivered in the base arm and not in the new arm;
- the class of each loss.

The same arm table comes also for the short, medium and long tasks and for the session scripts. These groups are descriptive and have no outcome.
For the `integrated` arm, the page also gives the number of tasks in which each part acted. This count comes from the log. No log line shows an act of `MaskingTuned`.

## Power

A simulation gives the share of rounds with a p-value of 0.10 or less for `integrated` above `level1`. Each cell has 4,000 simulated rounds of 59 tasks and five seeds.

- **The spread of the tasks.** The stored `level1` runs give the number of delivered runs of each task, out of five: 0 runs in 11 tasks, 1 in 4, 2 in 4, 3 in 5, 4 in 9 and 5 in 26 tasks.
  In each simulated round, each task gets a true rate from a Beta distribution. For k delivered runs, its parameters are k + 0.5 and 5.5 - k.
- **The spread of the gain.** There are three rules. Each one gives the same mean gain over the 59 tasks:
  - **All tasks**: each task loses the same share of its missing rate.
  - **Half of the tasks**: the same, but only for 29 random tasks. The other tasks do not change.
  - **Gain and loss**: 29 random tasks have the gain and 3 more points. The other 30 tasks lose these 3 points.
- **The runs.** The two runs of a pair are independent of each other.
- **The random seeds** are 1552 and 1553. The table gives the mean of the two simulations. They differed by up to 0.03.

| True gain | All tasks | Half of the tasks | Gain and loss |
| --- | ---: | ---: | ---: |
| 0 points (a false Gain) | 0.08 | 0.08 | 0.07 |
| +3 points | 0.36 | 0.36 | 0.30 |
| +5 points | 0.64 | 0.61 | 0.52 |
| +10 points | 0.98 | 0.97 | 0.93 |

- **The round can miss a gain of 3 points.** About two of three simulated rounds miss it. So No difference does not exclude such a gain.
- With no true gain, the test for harm is also 0.10 or less in 7 % to 8 % of the rounds.
- Four seeds find a gain of 5 points less often: 0.57, 0.55 and 0.46. So the round has five seeds.
- The compute guard and the count are not in the simulation. They can only make a Gain less frequent.

## Machine and rental

**One machine does all scored runs.** The reason: two machines are not equal. Their speed and their engine replies can differ, and such a difference must not look like a gain.

**Choice.** The machine is the development server, or one rented machine with the same card model: an RTX 5060 Ti with 16 GB.
Before the first run, the second part of this work writes the end time for both machines and the choice in a dated amendment.
Rent a machine only when it ends the work 24 hours or more before the development server.

**Rental.**

- This round costs at most 20 dollars. The planned hours multiplied by the price for each hour must stay under this limit.
- Set the planned hours in the rental guard right after the rent. End the machine when its work ends.
- Turn off the automatic updates of the machine before the smoke check.

**What stays on the development server.** The [rules for the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply.
No key of the project, hidden test, reference solution or control goes to the machine. The machine gets the suite without the grading files.
The development server grades the packed work folders after the last run, as in this [earlier amendment](output-limit-test.md#amendment-before-the-first-scored-run).
The grading writes the final grade into each row and the hidden checks into the request records. The rows then have the SHA-256 of the registered suite.

**Folders.** The folder of each arm has the mode 700 on each machine, also after a copy. The harness refuses a folder that other users can open.

## GPU cap and early end

**GPU cap.** The round stops when it has used 75 GPU hours, with the smoke check.
The estimate is about 62 GPU hours for 885 runs. The [round of the evidence chain](integrated-round-evidence-chain.md#results) measured 242 GPU seconds for each `bare` run and 226 for each `level1` run.
The value for `integrated` is an assumption: 285 GPU seconds. It is above the additional cost of 12 % that the context method had in its round.

**No early result.** Nobody reads a grade before the last run. The harness writes grades to `harness.log`, so nobody opens this file before that time.

**Early end.** A cap or a lost machine can end the round before 885 runs.

- After three or four complete seeds, the calculation uses the complete seeds only. The results page says how many seeds this is.
- With fewer than three complete seeds, the outcome is No result.
- A grade never decides the end. No seed is added.

## Faults

- A run is repeated only for a fault of the machine or of the harness, with a written reason. It is never repeated for its grade.
- A client exit after a reply of the model is not a fault. The run counts.
- The rule for the [row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) applies. `ARM` is `bare`, `level1` or `integrated`. Repeat the run before any other run starts.
- The logs of the endpoint keep the lines of a moved attempt. So the calculation reads copies of the two logs that leave out these lines. The results page names each moved attempt.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`, and the commit of the round contains it. The harness and the endpoint run from one clean checkout of that commit. This commit does not change during the round.
2. The switches of the [arms](#arms) are equal to `services/proxy/cmd/atlas-endpoint/main.go` in that commit.
3. On a rented machine, the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) give the same replies as on the development server.
4. The new seed scan is clean.
5. The start program refuses two seeds, and the folder of each arm has the mode 700.
6. The smoke check passed.
7. A dated amendment on issue #1199 is public before the first scored run. It names the commit, the SHA-256 of the endpoint program and the image IDs. It also names the machine, the two end times and the price.

**Smoke check.** Run one short, one medium and one long task in each of the three arms with the seed 99. The long task is a session script.
These nine runs do not count, and nobody reads their grades. They have a folder and logs of their own.
The smoke check passes when the [calculation block](#calculation-block) stops with "No result: a run is missing, or the runs did not start in the registered order".
The seed 99 is not a registered seed, so this text shows that the checks before it passed. They include the check that the parts are on in `integrated` and off in `level1`.
If only the packet, the plan line or the tuned mask is missing, the three tasks were too short for it. Then repeat the smoke check with another long session script.

On a rented machine, the block has a different value in its line `suite_sha256`: the SHA-256 of `suite.json` on that machine. The final calculation uses the block of this page unchanged.

## Validity checks

The calculation block does these checks before it reads a grade. When a check fails, it stops with "No result:" and the reason.

1. **Suite.** The suite folder has the registered SHA-256.
2. **Rows.** Each row has the registered suite, model, limits, budget and images. All rows have one harness commit, and the harness is clean. No two rows have the same arm, task and seed.
3. **Arms.** Each `bare` row is arm A with no engine door. Each other row is arm B with the engine door.
4. **Level 1 has no part of the round.** The log of `level1` has no line of a part of the `integrated` arm. No log has a line of the evidence chain.
5. **The parts were on.** The log of `integrated` has a packet, a plan line, a short tool text and a tuned mask. Each packet line has the fields of the rank and the recall.
6. **Order.** Each scheduled run is present, and the runs started in the registered order. No two runs were active at the same time.
7. **Replays.** Each replay after the round has one line for each `level1` run.

The log has a line of `ApplyGate` or of `LoopChecks` only when the part acts. So the environment of the process shows that these two are on.

After each block of runs, run the calculation block on the round until then. It must stop with "The round is not complete: N of 885 runs. The checks of these runs passed."
After the last block, it prints "Validity checks: passed." and then stops with an error, because the files of the replays do not exist yet. It prints no grade before that point.
Do not open `harness.log` for this check.
Each other text stops the round until its cause is known. This check reads no grade.

These checks are done by hand:

- The GPU hours are 75 or less, and the cost is 20 dollars or less.
- Both endpoint processes ran the same program file. Their environments differ only in the two settings of the [arms](#arms), `HOME`, the key file and the port.
- The engine had two slots and loaded no steering vector in each block.
- No block of runs has two seeds.

## Commands

`CHECKOUT` is the clean checkout of the commit of the round. `ROUND` is the private folder of the round. `DOOR` is the engine door of the harness as HOST:PORT.

The endpoint. Build it one time. `ARM` is `level1` or `integrated`. For `level1`, `METHOD` is `off` and `SWITCHES` is empty. An empty value is equal to a setting that is not set:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
env -i PATH="$PATH" HOME="$ROUND/home-$ARM" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/key-$ARM" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_PROXY_PORT="$PORT" ATLAS_CONTEXT_METHOD="$METHOD" ATLAS_SWITCHES_ON="$SWITCHES" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-$ARM.log"
```

One run of `level1` or `integrated`. `PHASE0_API_KEY` holds the key of the process:

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log" 2>&1
```

One run of `bare` has `--arm A` and `--out "$ROUND/bare"`. It has no `--endpoint-url` and no `--engine-door`.

The two replays for the count after the round, on the processor. `TOKENIZER` is an engine that only counts tokens. `V3` is a V3 service that only parses files:

```sh
cd "$CHECKOUT/services/proxy"
export ATLAS_COMPILED_PROMPT_REPLAY_RUNS="$ROUND/level1" ATLAS_COMPILED_PROMPT_REPLAY_ENGINE="$TOKENIZER"
ATLAS_SYNTAX_REPLAY_V3="$V3" ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS="$ROUND/small-parts.jsonl" \
  go test ./internal/endpoint -run '^TestSmallPartsReplay$' -parallel 4 -timeout 90m -v
ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS="$ROUND/context-method.jsonl" \
  go test ./internal/endpoint -run '^TestContextMethodReplay$' -timeout 100m -v
```

The calculation, one time, after the grading. It runs on the development server with Python 3.12, on the processor and with no network.
Save the two blocks below as `count_acts.py` and `calculation.py` in the folder `BLOCKS`. After an early end, add `--ended-early`.

```sh
cd "$CHECKOUT"
PYTHONPATH="scripts/research:scripts/eval:$BLOCKS" python3 "$BLOCKS/calculation.py" "$ROUND" "$SUITE"
```

### Count block

The SHA-256 of this block is `2448135f46046420e1ce5bddbcd1fc57227ece8d9f3fe65da1d7bf84a636e4d2`.
The count before the round used the command `python3 count_acts.py REPLAY RUNS_FOLDER SUITE` for each of the two stored passes.

```python
"""Count the tasks in which each part of the `integrated` arm would act, on stored Level 1 runs. It prints counts only.

docs/reports/4.0/integrated-round-small-parts.md, section "Count before the round".
REPLAY is the output of TestSmallPartsReplay. RUNS_FOLDER is the folder of the runs that the replay read.
Only the runs of the tasks in SUITE count.
Usage: python3 count_acts.py REPLAY RUNS_FOLDER SUITE
"""
import json
import sys
from pathlib import Path

from small_parts_count import CASES, LIMIT, count_case, delivered, join_runs, read_lines


def suite_tasks(suite):
    """Give the identifiers of the tasks in the registered order."""
    return sorted(task["id"] for task in json.loads((suite / "suite.json").read_text(encoding="utf-8"))["tasks"])


def print_count(runs, cases):
    """Print one line for each case. runs holds the row and the replay line of each run."""
    print("| Part and case | Runs | Undelivered runs | Tasks | Tasks with an undelivered run | Class |")
    print("| --- | ---: | ---: | ---: | ---: | --- |")
    for name, field in cases:
        counts = count_case(runs, field)
        print(f"| {name} | {' | '.join(map(str, counts))} | {'four or more' if counts[-1] >= LIMIT else 'below four'} |")


def main():
    replay, folder, suite = map(Path, sys.argv[1:])
    tasks = suite_tasks(suite)
    joined = join_runs(read_lines(replay), read_lines(folder / "runs.jsonl"), folder.name)
    runs = [(row, line) for row, line in joined if row["task"] in tasks]
    not_delivered = [row["task"] for row, _ in runs if not delivered(row)]
    print(f"{len(runs)} runs of {len({row['task'] for row, _ in runs})} tasks. "
          f"{len(not_delivered)} runs of {len(set(not_delivered))} tasks are not delivered.\n")
    print_count(runs, CASES)


if __name__ == "__main__":
    main()
```

### Calculation block

The SHA-256 of this block is `0c13402efd0c6a6f7c9e614bc07abc724bb4f33ee14c8b116ed80a396b55ff6d`.
It takes the row checks and the rules of a delivered run from `scripts/eval/phase0_compare.py`, and the count from the count block.

```python
"""Calculate the integrated round of docs/reports/4.0/integrated-round-small-parts.md.

Usage: python3 calculation.py ROUND SUITE [--ended-early]
ROUND holds the folders bare, level1 and integrated, the logs endpoint-level1.log and endpoint-integrated.log,
and the replay files small-parts.jsonl and context-method.jsonl. It prints counts and task numbers only.
"""
import argparse
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import mean

from count_acts import CASES, join_runs, print_count, read_lines, suite_tasks
from evidence_chain_round import LOG_FIELD, read_log
from grading import GraderState
from phase0_compare import (SIGNIFICANCE, STRATA, InputError, check_settings, load_arm, median_turn_time, number,
                            sign_test, table_header, table_row)
from suite import suite_digest

ARMS = ["bare", "level1", "integrated"]
LETTER = {"bare": "A", "level1": "B", "integrated": "B"}  # the arm of the harness
SEEDS = [88, 89, 90, 91, 92]
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
REGISTERED = {
    "suite_sha256": "36e9c791653960e9e96989895d046cedde9f7777727591f494ece2dea2eeb3d5",
    "model": "default", "context_tokens": 32768, "output_tokens": 4096, "budget": "generated_tokens",
    "client_image": {"ref": CLIENT, "id": CLIENT}, "grader_image": {"ref": GRADER, "id": GRADER},
}
DRAWS, RANDOM_SEED = 10_000, 1330
CLASSES = ["error", "delivered", "correct work that a limit ended", "false claim", "limit on wrong work"]
CONTEXT_CASES = (("a packet", "packets"), ("a task card or a session rule", "scopes"), ("an old region", "regions"),
                 ("a recall", "recalled"))
# The replay fields of the parts of the integrated arm.
ARM_FIELDS = ("packets", "masking_tuned_full", "short_tool_view", "loop_checks", "apply_gate", "plan_element")
# The log lines that show an act in the integrated arm. No log line shows an act of MaskingTuned.
STAGE_ACTS = {("compiled_prompt", "sent"): "a packet", ("plan_element", "made"): "PlanElement",
              ("plan_element", "reused"): "PlanElement", ("tool_view", "short"): "ShortToolView"}
CHECK_ACTS = {"apply": "ApplyGate", "loop": "LoopChecks"}
PERMITTED = {
    "Gain": "The integrated arm delivers more than Level 1 on these tasks.",
    "No difference": "The round does not show a gain or a harm of the integrated arm against Level 1 on these tasks.",
    "Harm": "The integrated arm delivers less than Level 1 on these tasks.",
    "Not tested": "The parts would act in undelivered runs of fewer than four tasks, so the round did not test them.",
}


def no_result(reason):
    sys.exit(f"No result: {reason}")


# The validity checks. They read no grade.

def registered_order(tasks):
    """Give (task, seed, arm) of each run in the registered order. The first arm of a triple rotates."""
    order = []
    for s, seed in enumerate(SEEDS):
        for t, task in enumerate(tasks):
            first = (t + s) % 3
            order += [(task, seed, arm) for arm in ARMS[first:] + ARMS[:first]]
    return order


def check_rows(rows):
    """Check the settings of each row. rows holds (arm, row) for each run."""
    reference = dict(REGISTERED)
    for arm, row in rows:
        try:
            check_settings(row, LETTER[arm], reference)
        except InputError as error:
            no_result(f"{arm}: {error}")
        if row["engine_door"] != (arm != "bare"):
            no_result(f"{arm}: a row has the wrong value of engine_door")
    if len({(arm, row["task"], row["seed"]) for arm, row in rows}) < len(rows):
        no_result("two rows have the same arm, task and seed")


def check_order(rows, planned, ended_early):
    """Check the order and the times of the runs. Give the seeds of the calculation."""
    rows = sorted(rows, key=lambda item: item[1]["started_utc"])
    if [(row["task"], row["seed"], arm) for arm, row in rows] != planned[:len(rows)]:
        no_result("a run is missing, or the runs did not start in the registered order")
    end_before = datetime.min
    for _, row in rows:
        start = datetime.strptime(row["started_utc"], "%Y-%m-%dT%H:%M:%SZ")
        if start + timedelta(seconds=1) <= end_before:  # started_utc has no parts of a second
            no_result("two runs were active at the same time")
        end_before = start + timedelta(seconds=row["wall_s"])
    if ended_early:
        complete = len(rows) * len(SEEDS) // len(planned)
        if complete < 3:
            no_result(f"the round ended early with {complete} complete seeds, and it needs three")
        return SEEDS[:complete]
    if len(rows) < len(planned):
        sys.exit(f"The round is not complete: {len(rows)} of {len(planned)} runs. The checks of these runs passed.")
    return SEEDS


def read_endpoint_log(path):
    """Give the fields of each line of an endpoint log that names a request."""
    lines = [{name: value.strip('"') for name, value in LOG_FIELD.findall(text)}
             for text in path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if "request_id" in line]


def act_of(line):
    """Give the part that acts by this log line, or None."""
    return STAGE_ACTS.get((line.get("stage"), line.get("outcome"))) or CHECK_ACTS.get(line.get("check"))


def check_switches(logs):
    """Check in the logs that the parts were off in level1 and on in integrated."""
    stages = {arm: {line.get("stage") for line in lines} for arm, lines in logs.items()}
    masks = {arm: {line["kept_steps"] for line in lines if line.get("stage") == "mask"} for arm, lines in logs.items()}
    if stages["level1"] & {"compiled_prompt", "plan_element", "tool_view"} or masks["level1"] - {"0"} \
            or any(map(act_of, logs["level1"])):
        no_result("the level1 log has a line of a part of the integrated arm")
    acts = set(map(act_of, logs["integrated"]))
    if not {"a packet", "ShortToolView"} <= acts or "plan_element" not in stages["integrated"] or not masks["integrated"] - {"0"}:
        no_result("the integrated log has no packet, no plan line, no short tool view or no tuned mask")
    for line in logs["integrated"]:  # The endpoint writes these fields only with SessionRank and SessionRecall.
        if line.get("stage") == "compiled_prompt" and not {"regions", "names_missing"} <= line.keys():
            no_result("the integrated log has a packet line without the rank or the recall")


# The statistics.

def exact_p(differences):
    """Give the value of sign_test(). sign_test() lists the sums of each half of the signs, which is too much for
    60 tasks. This function counts how many sign assignments have each sum."""
    ways = Counter({0: 1})
    for difference in differences:
        longer = Counter()
        for total, count in ways.items():
            longer[total + difference] += count
            longer[total - difference] += count
        ways = longer
    observed = sum(differences)
    return Fraction(sum(count for total, count in ways.items() if total >= observed), 2 ** len(differences))


def relative_change(base, new):
    """Give the relative change of delivered runs for each GPU hour, or None when the base arm delivers no run."""
    base_runs, base_gpu = map(sum, zip(*base))
    new_runs, new_gpu = map(sum, zip(*new))
    return (new_runs / new_gpu) / (base_runs / base_gpu) - 1 if base_runs else None


def intervals(base, new, seeds):
    """Give the two intervals of ADR 0027. base and new hold (delivered runs, GPU seconds) for each task.

    The second interval is None when a draw has no delivered run in the base arm."""
    draw = random.Random(RANDOM_SEED)
    rates, changes = [], []
    for _ in range(DRAWS):
        drawn = draw.choices(list(zip(base, new)), k=len(base))
        base_runs = sum(b[0] for b, _ in drawn)
        new_runs = sum(n[0] for _, n in drawn)
        rates.append((new_runs - base_runs) / (len(base) * seeds))
        changes.append(relative_change(*zip(*drawn)))
    return middle_95(rates), None if None in changes else middle_95(changes)


def middle_95(values):
    values = sorted(values)
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def primary_outcome(above, below, guard_met, count, acted):
    """Give the outcome of integrated against level1. count is the count after the round. acted is for Harm."""
    if below <= SIGNIFICANCE and acted >= 4:
        return "Harm"
    if count < 4:
        return "Not tested"
    return "Gain" if above <= SIGNIFICANCE and guard_met else "No difference"


def loss_class(run):
    """The five classes of Finding 1 in level-1-findings-reproduction.md, in their order."""
    if run.unverified:
        return "error"
    if run.delivered:
        return "delivered"
    if run.grader_state == GraderState.PASS:
        return "correct work that a limit ended"
    return "false claim" if run.false_completion else "limit on wrong work"


# The tables. rows[arm] and runs[arm] have the key (task, seed).

def arm_totals(rows, runs, keys):
    """Give the numbers of one arm for a group of runs."""
    gpu_s = sum(rows[key]["gpu_s"] for key in keys)
    generated = sum(rows[key]["generated_tokens"] for key in keys)
    won = [key for key in keys if runs[key].delivered]
    tasks = len({task for task, _ in won})
    return {
        "Runs": len(keys), "Delivered runs": len(won), "Delivered tasks": tasks,
        "GPU seconds": number(gpu_s), "Generated tokens": generated,
        "Generated tokens / delivered task": number(generated / tasks if tasks else None),
        "Prompt tokens": sum(rows[key]["prompt_tokens"] for key in keys),
        "Model calls": sum(rows[key]["calls"] for key in keys),
        "Wall seconds": number(sum(rows[key]["wall_s"] for key in keys)),
        "Median turn (s)": number(median_turn_time(runs[key] for key in keys)),
        "GPU s / 1,000 generated tokens": number(gpu_s * 1000 / generated),
        "Delivered runs / GPU hour": number(len(won) * 3600 / gpu_s),
        "Delivered tasks / GPU hour": number(tasks * 3600 / gpu_s),
    }


def print_groups(rows, runs, groups):
    for title, tasks in groups.items():
        print(f"\n### Arms, {title}: {len(tasks)} tasks\n")
        totals = {arm: arm_totals(rows[arm], runs[arm], [key for key in rows[arm] if key[0] in tasks]) for arm in ARMS}
        table_header(["Measure", *ARMS])
        for measure in totals["bare"]:
            table_row([measure, *(totals[arm][measure] for arm in ARMS)])


def print_pairs(base, new, runs, tasks):
    """Print the pairs of two arms. Give the difference in delivered runs of each task."""
    print(f"\n### {new} against {base}\n")
    pairs = Counter((runs[base][key].delivered, runs[new][key].delivered) for key in runs[base])
    print(f"Pairs: {pairs.total()}. Delivered in both: {pairs[True, True]}. In no arm: {pairs[False, False]}.")
    print(f"Recovered, delivered in {new} only: {pairs[False, True]}. Harmed, delivered in {base} only: {pairs[True, False]}.")
    differences = [sum(runs[new][key].delivered - runs[base][key].delivered for key in runs[base] if key[0] == task)
                   for task in tasks]
    print("Tasks with more delivered runs:", [n for n, d in enumerate(differences, 1) if d > 0])
    print("Tasks with fewer delivered runs:", [n for n, d in enumerate(differences, 1) if d < 0])
    print()
    classes = Counter((loss_class(runs[base][key]), loss_class(runs[new][key])) for key in runs[base])
    table_header([f"Class in {base} (rows), in {new} (columns)", *CLASSES])
    for row in CLASSES:
        table_row([row, *(classes[row, column] for column in CLASSES)])
    return differences


def print_test(base, new, differences, rows, runs, tasks, seeds):
    """Print the registered test and the two intervals. Give the p-values in both directions."""
    above, below = exact_p(differences), exact_p([-d for d in differences])
    print(f"\np, {new} above {base}: {float(above):.4f}. p, {new} below {base}: {float(below):.4f}.")
    by_task = {arm: [(sum(runs[arm][task, seed].delivered for seed in seeds),
                      sum(rows[arm][task, seed]["gpu_s"] for seed in seeds)) for task in tasks] for arm in (base, new)}
    rate, change = intervals(by_task[base], by_task[new], len(seeds))
    print(f"Mean difference of the task delivery rate: {mean(differences) / len(seeds):+.4f}, "
          f"95 % interval {rate[0]:+.4f} to {rate[1]:+.4f}")
    if change is None:
        print("Relative change of delivered runs for each GPU hour: undefined, a draw has no delivered run in the base arm. "
              "Rule 2 of ADR 0027 does not apply.")
    else:
        print(f"Relative change of delivered runs for each GPU hour: {relative_change(by_task[base], by_task[new]):+.4f}, "
              f"95 % interval {change[0]:+.4f} to {change[1]:+.4f}")
        print(f"Both upper bounds are below the smallest useful gains (+0.03 and +0.05): {rate[1] < 0.03 and change[1] < 0.05}")
    return above, below


def print_count_after(folder, rows, runs):
    """Print the count after the round. Give the tasks with an undelivered level1 run in which a part would act."""
    all_rows = read_lines(folder / "level1" / "runs.jsonl")
    try:
        small, context = (join_runs(read_lines(folder / name), all_rows, "level1")
                          for name in ("small-parts.jsonl", "context-method.jsonl"))
    except ValueError as error:
        no_result(f"the count after the round: {error}")
    joined = [(row, line | context_line) for (row, line), (_, context_line) in zip(small, context)
              if (row["task"], row["seed"]) in rows]
    print("\n### Count after the round\n")
    print_count(joined, CASES + CONTEXT_CASES)
    count = len({row["task"] for row, line in joined
                 if not runs[row["task"], row["seed"]].delivered and any(line[field] for field in ARM_FIELDS)})
    print(f"\nTasks with an undelivered level1 run in which one or more parts of the integrated arm would act: {count}")
    return count


def print_acts(folder, rows, log):
    """Print in how many tasks each part acted in the integrated arm. Give the tasks in which one or more parts acted."""
    task_of = {record["request_id"]: task for (task, _), row in rows.items()
               for record in read_lines(folder / "integrated" / row["requests_file"]) if "request_id" in record}
    acting = {(act_of(line), task_of[line["request_id"]]) for line in log if act_of(line) and line["request_id"] in task_of}
    print("\n### Acts in the integrated arm\n")
    table_header(["Part", "Tasks"])
    for part, tasks in sorted(Counter(part for part, _ in acting).items()):
        table_row([part, tasks])
    return len({task for _, task in acting})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("round", type=Path)
    parser.add_argument("suite", type=Path)
    parser.add_argument("--ended-early", action="store_true", help="a cap or a lost machine ended the round")
    args = parser.parse_args()
    for example in ([], [2], [1, -1, 3], [0, 5, 4, -2, 1, 1], [1] * 7 + [-1] * 3):
        assert exact_p(example) == sign_test(example)

    if suite_digest(args.suite) != REGISTERED["suite_sha256"]:
        no_result("SUITE is not the registered suite")
    all_rows = [(arm, row) for arm in ARMS for row in read_lines(args.round / arm / "runs.jsonl")]
    logs = {arm: read_endpoint_log(args.round / f"endpoint-{arm}.log") for arm in ("level1", "integrated")}
    tasks = suite_tasks(args.suite)
    check_rows(all_rows)
    if any(read_log(args.round / f"endpoint-{arm}.log") for arm in logs):
        no_result("a log has a line of the evidence chain")
    check_switches(logs)
    seeds = check_order(all_rows, registered_order(tasks), args.ended_early)

    # From here on, the block reads the grades.
    print(f"Validity checks: passed. Complete seeds: {len(seeds)} of {len(SEEDS)}.")
    rows = {arm: {(row["task"], row["seed"]): row for a, row in all_rows if a == arm and row["seed"] in seeds} for arm in ARMS}
    reference = {}
    runs = {arm: {key: run for key, run in load_arm(args.round / arm, LETTER[arm], reference).items() if key[1] in seeds}
            for arm in ARMS}
    count = print_count_after(args.round, rows["level1"], runs["level1"])
    acted = print_acts(args.round, rows["integrated"], logs["integrated"])

    groups = {"all": set(tasks)}
    groups |= {name: {task for task in tasks if rows["bare"][task, seeds[0]]["stratum"] == name} for name in STRATA}
    groups["session scripts"] = {task for task in tasks if rows["bare"][task, seeds[0]]["messages"] > 1}
    print_groups(rows, runs, groups)

    above, below = print_test("level1", "integrated", print_pairs("level1", "integrated", runs, tasks), rows, runs, tasks, seeds)
    above_bare, _ = print_test("bare", "integrated", print_pairs("bare", "integrated", runs, tasks), rows, runs, tasks, seeds)
    print_pairs("bare", "level1", runs, tasks)
    print("\nThis comparison of level1 with bare is descriptive only.")

    print("\n### Outcome\n")
    gpu, tokens, won = {}, {}, {}
    for arm in ("level1", "integrated"):
        gpu[arm] = sum(Fraction(str(row["gpu_s"])) for row in rows[arm].values())
        tokens[arm] = sum(row["generated_tokens"] for row in rows[arm].values())
        won[arm] = len({task for (task, _), run in runs[arm].items() if run.delivered})
    ratio = (gpu["integrated"] / tokens["integrated"]) / (gpu["level1"] / tokens["level1"])
    equal_compute = abs(ratio - 1) <= Fraction(5, 100)
    guard_met = equal_compute or won["integrated"] / gpu["integrated"] >= won["level1"] / gpu["level1"]
    print(f"GPU seconds for each 1,000 generated tokens, integrated divided by level1: {float(ratio):.3f}. "
          f"Equal compute: {equal_compute}. Guard met: {guard_met}.")
    outcome = primary_outcome(above, below, guard_met, count, acted)
    print(f"Outcome, integrated against level1: {outcome}")
    print("Permitted sentence:", PERMITTED[outcome])
    if outcome == "Gain":
        print("Second comparison:", "The integrated arm also delivers more than the bare engine on these tasks."
              if above_bare <= SIGNIFICANCE else "The round does not show that it delivers more than the bare engine.")


if __name__ == "__main__":
    main()
```

- **The SHA-256 of a block** covers its lines with one line end after the last line.
- **The exact value of the test.** `sign_test` lists the sums of the sign assignments. This needs too much memory for 59 tasks with a difference.
  `exact_p` counts how many sign assignments give each sum. At each start, the block checks that both functions give equal values on five small examples.
- **Printed text.** The block prints counts and the task numbers 1 to 59 only. It prints no task identifier. The task number is the position in the sorted list.

### Tested cases

The two blocks ran on 40 invented rounds before this registration. Each complete invented round has 885 rows.
`bare`, `level1` and `integrated` deliver the tasks 1 to 35, and the parts act in all tasks, unless the table tells a different number.
Each case gave the expected text, and no output had a task identifier.

| Case | Text of the block |
| --- | --- |
| `integrated` delivers five more tasks than `level1` and `bare` | p = 0.0312. "Gain", with the sentence "also delivers more than the bare engine" |
| The same, and `bare` delivers ten more tasks than `level1` | "Gain", with the sentence "The round does not show that it delivers more than the bare engine" |
| `integrated` delivers five fewer tasks than `level1` | "Harm" |
| The same, and the parts act in three tasks | "Not tested" |
| `integrated` delivers two more tasks | p = 0.25. "No difference" |
| `integrated` delivers one more task than `level1` and six more than `bare` | "No difference", and no sentence on the bare engine |
| `integrated` delivers five more tasks, and the parts act in three tasks | "Not tested" |
| `integrated` delivers four more tasks, with 30 % more GPU seconds | p = 0.0625. "Guard met: False", "No difference". The compute guard stops the Gain |
| `integrated` delivers 12 more tasks, with 10 % more GPU seconds | "Guard met: True", "Gain" |
| `level1` and `bare` deliver one task only, so a draw has a zero base | "undefined, a draw has no delivered run in the base arm. Rule 2 of ADR 0027 does not apply." |
| Early end after 531 runs | "Complete seeds: 3 of 5", and an outcome |
| Early end after 530 runs | "No result: the round ended early with 2 complete seeds, and it needs three" |
| 531 runs, and no early end | "The round is not complete: 531 of 885 runs. The checks of these runs passed." |
| Nine rows of a smoke check with the seed 99 | "No result: a run is missing, or the runs did not start in the registered order" |
| A missing row, or two runs in the wrong order | The same text |
| Two equal rows | "No result: two rows have the same arm, task and seed" |
| The suite folder is another suite | "No result: SUITE is not the registered suite" |
| A row has the SHA-256 of another suite | "No result: level1: arm B differs in suite_sha256" |
| A row has a different context limit, budget, client image or harness commit | "No result:" with the arm and the name of the value |
| A harness that is not clean | "No result: bare: arm A has a dirty driver" |
| A row with a different arm letter | "No result: bare: arm A folder contains a row for another arm" |
| A row with the wrong engine door | "No result: bare: a row has the wrong value of engine_door" |
| A run starts before the end of the run before it | "No result: two runs were active at the same time" |
| A packet, a loop stop, a short tool text or a tuned mask in the log of `level1` | "No result: the level1 log has a line of a part of the integrated arm" |
| A line of the evidence chain in a log | "No result: a log has a line of the evidence chain" |
| No packet, no plan line, no short tool text or no tuned mask in the log of `integrated` | "No result: the integrated log has no packet, no plan line, no short tool view or no tuned mask" |
| A packet line without the field of the rank or the recall | "No result: the integrated log has a packet line without the rank or the recall" |
| A replay that misses a run, or that names other runs | "No result: the count after the round: the replay does not have one line for each run" |

## What the results page must publish

The second part of this work makes a new page for the results. It adds the amendment and a link to that page at the end of this page. It changes no registered line. The results page gives:

- the full output of the calculation block, unchanged, and the result of each check by hand;
- the count before the round and the count after the round, before the outcome;
- the class of each part, with the class Not tested for a part with fewer than four tasks;
- the parts that were on, off and not built, with a link to the pipeline inventory;
- each repeated run with its written reason;
- the cost in dollars and in GPU hours;
- the outcome, the permitted sentence and the limits;
- the consequence of the outcome, by the table above.

## Limits

- **One result for all parts.** The round does not show which part causes a gain or a loss.
- **Parts with few acts.** `LoopChecks` acts in few tasks, and `SessionRecall` probably in none. A gain or a loss of such a part alone is not visible in this round.
- **The tasks are development tasks.** The parts were made with records of some of these tasks. The results are not a proof for other tasks.
- **No pooling.** The results are not added to those of a round with an earlier tag of the split.
- **Times on a rented card are descriptive.** Do not compare them with times of the development server or of other rounds.
- **Scope.** The numbers apply to this model file, this client, these limits and these 59 tasks. While parts are not built, the round makes no statement about ATLAS as a whole.

## Amendment before the first scored run

This text was public on [issue #1199](https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8103489127) on 2026-12-26 at 21:17:35 UTC. The first scored block of runs started at 21:17:45 UTC, after it.

> This is the amendment for the integrated round with the small parts (docs/reports/4.0/integrated-round-small-parts.md). No scored run started before it. It changes no task, seed, order, setting or rule of the page.
>
> The harness and the endpoint come from commit c4504a6903530ed369d0a1021fa734886c80aedc, which has the registration page. The endpoint program has the SHA-256 607a1b3e835e1ec6ba4292b11b44283cee09dc287e81dbcc43895142625a971f. The level1 and integrated arms both use it. They differ only in ATLAS_CONTEXT_METHOD and ATLAS_SWITCHES_ON, as the page says.
>
> The images are the registered ones. Engine: sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033. Client: sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d. Grader: sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b. The model file has the registered SHA-256 too.
>
> All runs, and the smoke check, use one rented virtual machine of Vast.ai and not the development server: instance 68179539, host id 79466, machine id 23867. It has one NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), a power limit of 180 W and the graphics driver 580.95.05. It runs Docker 29.0.3, the kernel 6.8.0-87 and Python 3.10.12. It answered the two proof requests of the check of a rented machine (docs/reports/4.0/rented-gpu-worker-check.md), and its two replies are equal to those of the development server.
>
> I calculated both end times on 2026-12-26 at 19:10 UTC. The development server would end the last scored run at about 11:00 UTC on 2026-12-31, because other tests need its card for about 47 hours. The rented machine ends it at about 16:00 UTC on 2026-12-29. That is about 43 hours earlier, and our rule asks for 24. The setup of the machine then took about an hour longer than planned, so I now expect the end between 17:00 and 21:00 UTC on 2026-12-29. That is still more than 24 hours earlier.
>
> The price is 0.2052 dollars for each hour. The rental started on 2026-12-26 at 19:11 UTC and has at most 82 hours, thus at most about 16.83 dollars plus a little traffic. The caps stay 75 GPU hours and 20 dollars. The times of this round are descriptive. Do not compare them with times of the development server.
>
> The rented machine has no hidden test, no reference solution and no key of ours. The check there tests nothing and packs each work folder. The development server grades these folders after the last run. The suite.json there has the SHA-256 0ca30107dbbbca3e02d2ef3795069693566fcdc353ece7c2c278246586d9703e, and only the line suite_sha256 of the calculation on that machine is different. The final calculation uses the block of the page unchanged.
>
> A new scan of 11,680 rows in 379 files found no run with the seeds 88 to 92. It could not read 102 files. 101 of them are test data of software packages. The other one is a gzip file that I read directly, and it has no run with these seeds.
>
> The smoke check passed on 2026-12-26 at 21:07 UTC: one short, one medium and one long task in each of the three arms with the seed 99, nine runs in 0.76 GPU hours. The calculation block stopped with the registered text, "No result: a run is missing, or the runs did not start in the registered order". So the parts are on in the integrated arm and off in the level1 arm, as registered. Its log has compiled prompts, plan lines, short tool texts and the tuned mask. Nobody read a grade of these runs.

## First note during the round: 88 rental hours

This text was public on [issue #1199](https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8134249865) on 2026-12-28 at 00:24:01 UTC. It changes the limit of the rental hours only.

> A second note for the integrated round with the small parts, after the amendment at https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8103489127.
>
> The rented machine now has at most 88 hours and not 82. The runs of the second seed take about 6 % longer than the same runs of the first seed. So the last run would end between 02:25 and 03:41 UTC on 2026-12-30, and 82 hours permit runs only until about 04:26 UTC. That margin is too small.
>
> The new limit costs at most about 18.06 dollars plus a little traffic. The caps stay 75 GPU hours and 20 dollars. I expect about 66 GPU hours. The end is still more than 24 hours earlier than on the development server.
>
> 306 of 885 runs are complete at 00:23 UTC on 2026-12-28. The reason is only the time of the runs. Nobody read a grade. No task, seed, order, setting or rule of the page changes.

## Second note during the round: 92 rental hours

This text was public on [issue #1199](https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8168335446) on 2026-12-28 at 23:53:43 UTC. It changes the limit of the rental hours only. The text calls itself the third note, because it counts the amendment.

> A third note for the integrated round with the small parts, after the note at https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8134249865.
>
> The first three seeds are complete, 531 of 885 runs, and the registered checks of these runs passed. The round then stood still from 21:00 to 23:52 UTC on 2026-12-28. A copy of the records to the development server took more than its limit of 20 minutes. My script did not see that, so it checked an incomplete copy and stopped. I made the copy again, and every file is equal. No run was lost or repeated. The script now tries a failed copy again.
>
> Because of the lost time, the rented machine now has at most 92 hours and not 88. I expect the last run between 08:00 and 09:00 UTC on 2026-12-30. The new limit costs at most about 18.88 dollars plus a little traffic. The caps stay 75 GPU hours and 20 dollars, and I expect about 68 GPU hours.
>
> Nobody read a grade. No task, seed, order, setting or rule of the page changes.

## Early end of the round, before the grading

This text was public on [issue #1199](https://github.com/inferstep/ATLAS/issues/1199#issuecomment-8209359913) on 2026-12-30 at 04:03:22 UTC. It applies the registered rule for an [early end](#gpu-cap-and-early-end). It changes no rule.

> The integrated round with the small parts ended early today, 2026-12-30, at its limit of 75 GPU hours. 831 of the 885 runs are complete. Nobody has read a grade, and the grading has not started.
>
> The registration has a rule for this case (docs/reports/4.0/integrated-round-small-parts.md, "GPU cap and early end"). With three or four complete seeds, the calculation uses the complete seeds only. The seeds 88, 89, 90 and 91 are complete, so the calculation uses 708 runs. The 123 runs of the seed 92 stay in the records and do not count. I add no run.
>
> I must correct my two earlier notes. They said that I expected about 66 and then about 68 GPU hours. Those numbers were the time of the model calls only: 62.7 hours for the 831 runs and the smoke check. The limit counts the full time of each block on the card, also the start of the engine, the client and the checks between two runs. The earlier rounds count it in the same way, and the script of this round did so before the first scored run. In that measure the round has used 73.4 hours. The last 54 runs need about 5 hours more, so they do not fit. I did not see this in time because I looked at the wrong number.
>
> The last run ended at 02:35 UTC. The script then started seven short blocks with no run until I stopped it at 04:02 UTC. So the machine has done no useful work since 02:35 UTC. The rental ends as soon as the last copy is checked.
>
> With four seeds and not five, the round can find a small difference less easily. The results page will say this.

## Results

The [results page](integrated-round-small-parts-results.md) gives the outcome of the round.
The [search for parts that offset each other](small-parts-loss-classes.md) reports the post-round search on the stored records.
