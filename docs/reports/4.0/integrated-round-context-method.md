# Registration of the integrated round of the context method

Registered on 2026-12-23, before the first scored run. This page holds no result.
Part 3b, sections 3b.5 and 3b.6, Part 5, section 5.7, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.
[Issue #1195](https://github.com/inferstep/ATLAS/issues/1195) holds this round. Its name in the plan is experiment C1, step 2.

**Question 1.** Does the full context method deliver more runs than Level 1 on the session scripts?

**Question 2.** Do the rank and the recall deliver more runs than Layer 1 alone? This is the question of experiment C1.

**Question 3.** Does Layer 1 deliver fewer runs than Level 1?

- The **endpoint** is the program `atlas-endpoint` between the coding client and the model server (the engine).
- **Level 1** is the endpoint with its product default. The context method is off.
- The **context method** replaces the old part of a long session with one message, the **packet**. It has four switches:
  - `CompiledPrompt` sends the [packet](compiled-prompt.md). The packet has a state table, file copies and the messages of the user.
  - `SessionScope` adds [task cards and session rules](session-scope.md) to the packet.
  - `SessionRank` adds **old regions**: the old parts of the session that match the current request best ([session index](session-index.md)).
  - `SessionRecall` brings back an old region that the model names again ([session recall](session-recall.md)). This page calls it **the recall**.
- **Layer 1** is the packet with the task cards and the session rules. It has no old region.
- An **arm** is one configuration of the round. The four arms are `bare`, `off`, `layer1` and `full`.
- A **group** is the four runs of one script and one seed, one run in each arm.
- A **session script** is a task with more than one user message. This page also calls it a script.
- A run is **delivered** when its row has the status `ok` and the grade `pass`. A script is delivered in an arm when one or more of its runs are delivered.
- The **registered test** is the exact one-sided sign test on the script differences, with the limit 1/10.

## Why there is a round

All parts of the context method are on `dev`, and their switches are off. The replays on stored records tested the form and the facts of the packet. They measured no gain.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) demands a measured gain before a mechanism becomes a part of the product.
[ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) permits a test of several mechanisms together. The tests of single parts come after a gain.
The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply to this round.

## Arms

| Property | `bare` | `off` | `layer1` | `full` |
| --- | --- | --- | --- | --- |
| Path of a request | client, engine | client, endpoint, engine | client, endpoint, engine | client, endpoint, engine |
| Harness `scripts/eval/phase0.py` | `--arm A` | `--arm B` | `--arm B` | `--arm B` |
| Program | none | `atlas-endpoint` | the same file as `off` | the same file as `off` |
| `ATLAS_CONTEXT_METHOD` | none | `off` | `layer1` | `full` |
| `CompiledPrompt` and `SessionScope` | none | off | on | on |
| `SessionRank` and `SessionRecall` | none | off | off | on |

**Why there are four arms.** Part 8, section 8.2 asks for the bare engine, Level 1 and the integrated configuration.
The rule of experiment C1 in Part 5, section 5.7 also asks for Layer 1.

`off` is the product default of the commit of the round. The three endpoint arms have the same program file, and only `ATLAS_CONTEXT_METHOD` is different.
Each of these arms has its own process, `HOME` folder, key file, port and log. Only one run is active at a time.
All 216 runs are on one machine.

### Parts that are on, off and not built

[The pipeline inventory](pipeline-inventory.md) describes each part.

| State | Parts |
| --- | --- |
| On in each endpoint arm, with a switch | `FormChecks` (form checks and private form repair), `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots` |
| On in each endpoint arm, with no switch | The rows of the inventory with the state "on" and the switch "none", for example the session store, the reconcile rules, the request record, the token budget and the client profile |
| On in `layer1` and in `full` | `CompiledPrompt`: the ledger, the obligations, the state table, the file copies and the session map. `SessionScope`: the task cards and the session rules |
| On in `full` only | `SessionRank`: the session index and the rank by text match. `SessionRecall`: the recall on a miss and the reference without a name |
| Off in each arm | `PlanElement`, `SessionRuleGate`, `SessionRowRepair`, `MaskingTuned`, `ShortToolView`, `ApplyGate`, `TextGates`, `EvidenceChain`, `Candidates`, `LoopChecks`, and each other row of the inventory with the state "off" |
| Not built | The rows of the inventory with the state "not built", for example the path prior, the working set and the relatedness record |

- `ReturnCutReasoning` is on in `off`, in `layer1` and in `full`. It keeps the reasoning of the model after a cut reply.
- The endpoint does not start with the context method together with `ATLAS_EVIDENCE_CHAIN` or `ATLAS_CANDIDATES`.
- The round has no arm for one switch alone. Such a test comes only after a Gain.
- The round has no arm with the full transcript. The [consequences](#consequences) tell when it becomes an item.

## Tasks

The 18 session scripts of the private suite tag `phase0-development-split-v4`, commit `c2df0bdff106745223c5bd7aebc41f9c524dce22`.
The SHA-256 of its `suite.json` is `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc`.
The [calibration of this split](development-split-v4-calibration.md) describes the tasks.

Two groups are descriptive and have no outcome:

- the 12 **older** scripts. The tag `phase0-development-split-v3` has them too, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`. The SHA-256 of its `suite.json` is `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00`;
- the 6 **newer** scripts, which came with the v4 split.

The confirmation split stays sealed: this round reads no file of it.

## Seeds and run order

The seeds are 85, 86 and 87. Each arm has 18 scripts and three seeds, thus 54 runs. The round has 216 runs.

| Seeds | Use |
| --- | --- |
| 20 to 79 | Used or reserved by other rounds |
| 80 to 84 | The [round of the evidence chain](integrated-round-evidence-chain.md) |
| 85 to 87 | This round |
| 99 | Smoke checks, with no score |

A read-only scan ran on the development server on 2026-12-23, from 06:56 to 07:07 UTC.
It read 334 `runs.jsonl` files: 180 files in folders and 154 files in packed archives. The files hold 7,937 rows, and no row has a seed from 85 to 87.
Three of the 285 archive files gave a read error. They are the same three files as in the [scan of the evidence chain round](integrated-round-evidence-chain.md#seeds-and-run-order).

A new scan before the first scored run must also find no such row. If a seed is used, take the next free seed and record this in the amendment.
The amendment then also gives the changed line `SEEDS` of the calculation block.

- Finish each group before the next group. Finish each seed before the next seed.
- The scripts run in the sorted order of their identifiers.
- The first arm of a group is at the position (script index + seed index) modulo 4 in the list `bare`, `off`, `layer1`, `full`. Both indexes start at 0.
  The other three arms follow in the order of the list, and `bare` comes after `full`.
- Without the `full` arm, the list has three arms and the formula has modulo 3. The round then has 162 runs.
- The harness has no mode for four arms. So each run is one command for one arm.
- Start a new group only when the booking of the card has at least 50 minutes left. The longest of 72 stored session runs took 693 seconds.

## Fixed settings

These settings are equal to those of the [round of the evidence chain](integrated-round-evidence-chain.md#fixed-settings). This round uses no V3 image.

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Engine settings | Two slots of 32,768 tokens (`--parallel 2`, 65,536 tokens in total), no host prompt cache (`LLAMA_ARG_CACHE_RAM=0`), no steering vector |
| Limits of the client | Context 32,768 tokens, output 4,096 tokens |
| Limits of a run | `--generated-token-budget` in each arm. The [limits of a run](generated-token-budget.md#the-limits-of-a-run) are equal in the four arms |

| File | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

- **Images.** Give the images to Docker and to the harness by their IDs, not by a tag.
- **Check by hand.** Do this check before the first run of each block of runs. Compare the images, the engine settings, the two slots and the model file with these tables. The rows of the harness do not hold these values.

## Count before the round

These definitions tell when a part acts in a run:

- **the method** acts when the endpoint replaces a part of one or more requests by a packet;
- **the task cards and the session rules** act when a packet has a card or a rule;
- **the rank** acts when a packet has an old region;
- **the recall** acts when it adds a region to a packet.

The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) demand this count: the scripts with one or more undelivered runs in which the part would act.
The stored runs are Level 1 runs of the 12 older scripts, 36 runs in each set. They come from two other rounds:

- **the first set** is pass 1 of the [chance rate measurement](chance-rate-and-session-reach.md);
- **the second set** is the arm with 4,096 output tokens of the [output limit test](output-limit-test.md).

`TestContextMethodReplay` sent the stored requests through the endpoint with the full method, on the processor and with no model call.
It ran two times on 2026-12-23, and both runs gave the same counts.

The first set, with the seeds of pass 1: 36 runs, and 11 of them are not delivered.

| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |
| --- | ---: | ---: | ---: |
| a packet | 28 | 10 | 5 |
| a card or a session rule | 21 | 4 | 4 |
| an old region | 28 | 10 | 5 |
| a recall | 0 | 0 | 0 |

The second set, the arm with 4,096 output tokens: 36 runs, and 12 of them are not delivered.

| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |
| --- | ---: | ---: | ---: |
| a packet | 20 | 7 | 4 |
| a card or a session rule | 17 | 4 | 3 |
| an old region | 20 | 7 | 4 |
| a recall | 0 | 0 | 0 |

**Decision: the method would act in 5 and in 4 scripts. Neither number is less than four, so the round can start.** With fewer than four scripts, the round does not start.

- The numbers are equal to the planning count of this round: 5 scripts in the first set and 4 in the second set. There is no difference to explain.
- **The second set is exactly at the limit.** So the count after the round can be less than four, and the outcome is then Not tested.
- The recall would act in no stored run. The round possibly does not test it. The [limits](#limits) give more.
- **No endpoint record exists for the 6 newer scripts.** They have only bare runs, so this count says nothing about them.
- The replay sends the requests of stored Level 1 runs. A model that receives the packet can work in another way, and its sessions can have another length.

The [count block](#count-block) made the tables.

## Comparisons

The primary measure is the number of delivered runs of each script, from 0 to 3.
The registered test runs on the 18 script differences of each comparison, in both directions.
The order of the comparisons is fixed:

| | Comparison | Use |
| --- | --- | --- |
| (a) | `full` against `off` | **The primary comparison** of the integrated configuration |
| (b) | `full` against `layer1` | The question of C1 on the rank and the recall. A claim needs a Gain in (a) first |
| (c) | `layer1` against `off` | Only for harm. The rule of C1 is that Layer 1 must not be below Level 1 |
| (d) | `full` against `bare` | It supports a claim only after a Gain in (a) |

The comparison of `off` with `bare` is descriptive only. It has no test and no outcome.
The claims of (b) and (d) need a Gain in (a) first. So a claim of a gain with no true gain in (a) stays at the level 0.10.
The compute guard is not a part of (d). The results page gives the GPU cost of both arms beside the sentence.

These sentences are fixed before the round:

| (a) | (b) | Permitted sentence |
| --- | --- | --- |
| Gain | Gain | The full context method delivers more than Level 1 and more than Layer 1 on these session scripts. |
| Gain | no Gain | The full context method delivers more than Level 1 on these session scripts. The round does not show that the rank and the recall add a gain to Layer 1. |
| no Gain | Gain | The round does not show a gain of the context method. The result of the full method above Layer 1 alone is not a gain of the method. |
| no Gain | no Gain | The round does not show that the full context method delivers more than Level 1 or more than Layer 1. |

- After a Gain in (a), the page also gives the result of (d): "it also delivers more than the bare engine", or "the round does not show that it delivers more than the bare engine". The first sentence needs a p-value of 0.10 or less.
- After the outcome Harm in a comparison, the page also says which arm delivers less than its base arm on these scripts.
- After the outcome Not tested in (a) or (b), the page also says that the round did not test this comparison.
- **The recall has its own count.** The recall must act in four or more scripts of the `full` arm. If not, the page says that the round did not test the recall. This applies also after a Gain.

**Intervals.** Each comparison gives the two intervals of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md):

1. the mean difference of the delivery rate of a script;
2. the relative change of delivered runs for each GPU hour, over all scheduled runs.

Each interval is a 95 % two-sided percentile bootstrap over the scripts, with 10,000 draws and the random seed 1330.
When a draw has no delivered run in the base arm, the ratio is undefined. Rule 2 of ADR 0027 then does not apply.

## Outcomes

The **count after the round** comes before the outcomes. It uses the [definitions above](#count-before-the-round) and the same replay, on the undelivered runs of the base arm:

- for (a) and (c), the scripts in which a packet would act in a run of `off`;
- for (b), the scripts in which an old region would act in a run of `layer1`.

The part must also act in the new arm for the outcome Harm. For (a) and (c) this is a packet, and for (b) this is an old region.

| Outcome | Rule |
| --- | --- |
| No result | A [validity check](#validity-checks) fails, or fewer than three seeds are complete |
| Harm | p is 0.10 or less for the new arm below its base arm, and the part acted in four or more scripts of the new arm. Delivered and undelivered runs count |
| Not tested | There is no Harm, and the count after the round is less than four scripts |
| Gain | p is 0.10 or less for the new arm above its base arm, the count is four or more, and the compute guard is met |
| No difference | Each other result |

Comparison (c) looks for harm only. Its outcome is Harm, Not tested or "No harm shown".

**Compute guard.** The compute is equal when the GPU seconds for each 1,000 generated tokens of the two arms differ by 5 % or less.
If they differ by more, a Gain has one more condition: the new arm has at least as many delivered runs for each GPU hour as its base arm.
[ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) uses the same measure: the delivered runs divided by the total GPU hours.

## Consequences

These consequences are fixed before the round.

| Outcome | Consequence |
| --- | --- |
| Gain in (a) and in (b) | The full method is the candidate for Level 2. The next step is an ablation. The product default does not change before its result |
| Gain in (a) and no Gain in (b) | The rank and the recall stay off and eligible. Layer 1 goes to the next round |
| No Gain in (a) | All four switches stay off and eligible. The next step is a search for the cause by [loss class](#loss-classes) |
| Harm in (c) | The state table and the file copies stay off, and Level 2 keeps the masking. The next step is a search for a defect that can be repaired. This row replaces "Layer 1 goes to the next round" |
| No Gain in (b) | The second part of this work also proposes the arm with the full transcript as a new item |
| No result | No statement about the context method |

Only rule 2 of ADR 0027 can remove code.

## Harm replays before the round

Three paired replays look for harm of the parts with a model, one request at a time. They are items of their own.
Each result goes into this table one time, in a dated amendment, before the first scored run.

| Harm replay | When its result is HARM | Effect on the round |
| --- | --- | --- |
| [Compiled prompt](compiled-prompt-replay.md) | The packet makes the replies worse | The round does not start, because `layer1` and `full` both need the packet. The second part proposes a repair item and waits for a new replay |
| [Task cards and session rules](session-scope-replay.md) | They make the replies worse | `layer1` and `full` both run with `SessionScope` off. The page then says that the round did not test the cards and the rules |
| Index and rank ([issue #1195](https://github.com/inferstep/ATLAS/issues/1195)) | The old regions make the replies worse | The `full` arm and its comparisons are removed. The recall is removed too, because it needs the rank. `bare`, `off` and `layer1` run |
| The last two replays | Both have the result HARM | Both effects apply |

- **NO HARM** changes nothing.
- **An inconclusive result is not harm.** The arm runs, and the results page names the open risk.
- **A replay that is not valid** must be repeated before the round starts.
- **When `SessionScope` must be off,** the second part makes that small change of the setting in a separate pull request before the round.
  The same change applies to `TestContextMethodReplay`, because the count must have the switches of the arm. The amendment names the commit.
- **When the `full` arm is removed,** `layer1` against `off` becomes the primary comparison, with the outcomes above. `layer1` against `bare` takes the place of (d). Issue #1195 stays open.
  After a Gain, the permitted sentence is "Layer 1 delivers more than Level 1 on these session scripts."
  With no Gain, it is "The round does not show that Layer 1 delivers more than Level 1."
- No arm changes after the first scored run.

## Loss classes

The classes are those of [Finding 1](level-1-findings-reproduction.md#finding-1-the-end-of-a-run), in the same order:

1. **error**: the run has no verified result;
2. **delivered**: the grade is pass;
3. **correct work that a limit ended**: the final hidden check passes, but the run is not delivered;
4. **false claim**: the client ended the run, and the final hidden check fails;
5. **limit on wrong work**: each other run.

For each pair of arms, a table gives the class of the base run (rows) and the class of the other run (columns).

## What the round reports

For each arm, for all scripts and for each of the two groups:

- delivered runs and delivered scripts;
- GPU seconds, generated tokens, prompt tokens and model calls;
- wall time, and the median time of a turn;
- delivered runs and delivered scripts for each GPU hour.

For each comparison, side by side:

- **recovered** runs: delivered in the new arm and not in the base arm;
- **harmed** runs: delivered in the base arm and not in the new arm.

For `layer1` and `full`, the page also gives the scripts in which each part acted. This count comes from the log of the arm.

### The four records of C1

Part 5, section 5.7 asks for four records. The function `c1_counts` of the calculation block counts them for each arm.
A **turn** is one request of the client with a work call of the model and its reply.

| Record | Counting rule | Source |
| --- | --- | --- |
| Missing names of each turn | A name is a file name or an identifier of 6 characters or more in snake_case or camelCase, in the tool calls of the reply. It is missing when an earlier request or this request of the client has it, and the messages that the model received do not have it | A replay of the stored requests |
| Failed calls right after a missing name | The failed tool calls of a turn with one or more missing names. The result of each call comes from a later stored request | A replay of the stored requests |
| Files read again | The `read` calls of a file whose complete copy is in the packet of the same turn | A replay of the stored requests |
| Packets with their size | The number of packets and their characters. The log line gives the tokens of the complete request with the packet: the median and the largest value | The stored requests and the log line of the packet |

- The harness stores the request of the client and the request that the engine received. So the counts need no model call.
- **These missing names are not the number `names_missing` of the log line.** That number looks at the request after the reply, and only the `full` arm has it. [Session recall](session-recall.md#the-rules) shows the difference.
- The function was tried on stored session runs. The first set above has 18 missing names in 8 of 1,265 turns. The second set has 11 missing names in 5 of 1,197 turns. So these names were rare with Level 1.

## Power

A simulation gives the share of rounds with a p-value of 0.10 or less. Each cell has 4,000 simulated rounds of 18 scripts and three seeds.
The delivery rate of each older script comes from its six stored runs in the two sets above. Five of the 12 scripts were delivered in all six runs, so they cannot show a gain.
A true gain of 10 points means about 5 more delivered runs in the 54 runs of an arm.

There are two assumptions for the 6 newer scripts, which have no endpoint run:

- **Like the older ones**: their rates are a random choice from the rates of the older scripts.
- **Never delivered**: their rate is 0 with Level 1.

There are two assumptions for the two runs of a pair:

- **New runs**: the two runs have no relation.
- **Chance rate**: the pairs differ as often as the measured [chance rate](chance-rate-and-session-reach.md#results) of the session scripts, 3 of 36 pairs.

| True gain | Like the older ones, new runs | Never delivered, new runs | Like the older ones, chance rate | Never delivered, chance rate |
| --- | ---: | ---: | ---: | ---: |
| 0 points (a false Gain) | 0.05 | 0.03 | 0.02 | 0.01 |
| +5 points | 0.20 | 0.21 | 0.22 | 0.24 |
| +7.5 points | 0.33 | 0.37 | 0.39 | 0.41 |
| +10 points | 0.47 | 0.51 | 0.55 | 0.59 |
| +12.5 points | 0.60 | 0.64 | 0.72 | 0.76 |
| +15 points | 0.73 | 0.77 | 0.83 | 0.85 |
| +20 points | 0.93 | 0.92 | 0.97 | 0.96 |
| +25 points | 0.99 | 0.98 | 1.00 | 0.99 |

- Two runs of one cell with different random seeds differed by up to 0.02.
- The same numbers apply to each comparison. A claim in (b) needs a Gain in (a) too, so its share is lower.
- The compute guard and the count are not in the simulation. They can only make a Gain less frequent.
- **The round can miss a useful gain.** It misses a true gain of 5 points in about four of five rounds. It misses a gain of 10 points in about half of the rounds. It finds a gain of 20 points in more than nine of ten rounds.
- **The outcome No difference does not exclude a useful gain.** The page must say this beside the outcome.

## Machine

**One machine does all runs: the development server, with its own card.** Two machines are not equal, and such a difference must not look like a gain.
Each use of the card is a booking. A booking has at most 120 minutes, so the round needs about 15 to 20 bookings. The logs and the folders of the arms stay the same over all bookings.
A rented machine needs a new decision on the budget. The amendment then names the machine and the price.

## GPU cap and early end

**GPU cap.** The round stops when it has used 40 GPU hours, with the setup and the smoke check.
The stored session runs used about 374 GPU seconds for each run, thus about 23 hours for 216 runs. The plan is 25 to 30 GPU hours.

**No early result.** Nobody reads a grade before the last run. The harness writes grades to `harness.log`, so nobody opens this file before that time.
The progress comes only from the number of rows.

**Early end.** With fewer than three complete seeds, the outcome is No result. No seed is added. A grade never decides the end.

## Faults

- A run is repeated only for a fault of the machine or of the harness, with a written reason. It is never repeated for its grade.
- A client exit after a reply of the model is not a fault. The run counts.
- The rule for the [row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) applies. `ARM` is `bare`, `off`, `layer1` or `full`.
- The logs of the endpoint keep the lines of a moved attempt. The calculation joins each line to a run by the request identifier, so these lines do not count in a table.
  The checks of the switches read them too. The results page names each moved attempt.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`, and the commit of the round contains it. The harness and the endpoint run from one clean checkout of that commit.
2. The [harm table](#harm-replays-before-the-round) is applied, with the result of each of the three replays.
3. The switches of the [arms](#arms) are equal to `services/proxy/cmd/atlas-endpoint/main.go` in that commit.
4. The commit contains the repair of the number `names_missing` in the log line of the packet.
5. The new seed scan is clean.
6. The smoke check passed.
7. A dated amendment on this page or on issue #1195 gives the three replay results, the effect, the commit, the SHA-256 of the endpoint program and the machine. It is public before the first scored run.

**Smoke check.** Run two session scripts in each of the four arms with the seed 99. Take the two scripts for which the replay before the round shows an old region in each of the six stored runs.
These eight runs do not count, and nobody reads their grades. They have a folder and logs of their own. The smoke check passes when these points are true:

- The [calculation block](#calculation-block) stops with "No result: a run is missing, or the runs did not start in the registered order". The seed 99 is not a registered seed, so this text shows that the checks before it passed.
- The log of `full` has one or more packets with an old region.
- The log of `layer1` has one or more packets, and no packet with an old region.
- The log of `off` has no packet.

A log of `full` or `layer1` can have no packet because the sessions stayed short. Then also run the first other session script, in the sorted order, in the four arms.

## Validity checks

The calculation block does these checks before it reads a grade. When a check fails, it stops with "No result:" and the reason.

1. **Rows.** Each row has the registered suite, model, limits, budget and images. All rows have one harness commit, and the harness is clean. No two rows have the same arm, script and seed.
2. **Arms.** Each `bare` row is arm A with no engine door. Each other row is arm B with the engine door.
3. **Switches.** The log of `off` has no line of the packet. The logs of `layer1` and `full` have one or more packets.
   The lines of `full` have the numbers of the rank and the recall, and the lines of `layer1` do not have them. No log has a line of the evidence chain or of the candidate step.
4. **Order.** Each scheduled run is present, and the runs started in the registered order. No two runs were active at the same time.

After each block of runs, run the calculation block on the round until then. It must stop with "The round is not complete: N of 216 runs. The checks of these runs passed."
Each other text stops the round until its cause is known. This check reads no grade.

These checks are done by hand:

- The GPU hours are 40 or less.
- The three endpoint processes ran the same program file, with the same environment except `ATLAS_CONTEXT_METHOD`, `HOME`, the key file and the port.
- `SessionScope` had the position of the amendment. With it on, the logs of `layer1` and `full` have packets with cards. With it off, no packet has a card.
- The engine had two slots and loaded no steering vector in each block of runs.

## Commands

`CHECKOUT` is the clean checkout of the commit of the round. `ROUND` is the private folder of the round. `DOOR` is the engine door of the harness as HOST:PORT.

The endpoint. Build it one time. `ARM` is `off`, `layer1` or `full`:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
env -i PATH="$PATH" HOME="$ROUND/home-$ARM" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/key-$ARM" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_PROXY_PORT="$PORT" ATLAS_CONTEXT_METHOD="$ARM" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-$ARM.log"
```

One run of `off`, `layer1` or `full`. `PHASE0_API_KEY` holds the key of the process:

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log" 2>&1
```

One run of `bare` has `--arm A` and `--out "$ROUND/bare"`. It has no `--endpoint-url` and no `--engine-door`.

The packets with an old region in a log, for the smoke check:

```sh
grep -c 'stage=compiled_prompt.* regions=[1-9]' "$ROUND/endpoint-$ARM.log"
```

The replay for the count after the round, on the processor. `TOKENIZER` is an engine that only counts tokens:

```sh
cd "$CHECKOUT/services/proxy"
ATLAS_COMPILED_PROMPT_REPLAY_RUNS="$ROUND/off:$ROUND/layer1" ATLAS_COMPILED_PROMPT_REPLAY_ENGINE="$TOKENIZER" \
  ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS="$ROUND/replay.jsonl" \
  go test ./internal/endpoint -run '^TestContextMethodReplay$' -v -timeout 100m
```

Without the `full` arm, the replay reads `$ROUND/off` only.

The calculation, one time, after the last run. It runs on the processor and with no network, with Python 3.10 or later.
Save the two blocks below as `count_acts.py` and `calculation.py` in the folder `BLOCKS`. `OLDER_SUITE` is the folder of the v3 suite. Without the `full` arm, add `--without-full`.

```sh
cd "$CHECKOUT"
PYTHONPATH="scripts/research:scripts/eval:$BLOCKS" python3 "$BLOCKS/calculation.py" "$ROUND" "$SUITE" "$OLDER_SUITE"
```

### Count block

The SHA-256 of this block is `d60ab350c06a704c04c0524706538af286c5f764537556a1364e7748c31085de`.
The count before the round used the command `python3 count_acts.py REPLAY RUN_FOLDER`, one time for each set.

```python
"""Count the session runs in which each part of the context method would act, on stored runs with the method off.

docs/reports/4.0/integrated-round-context-method.md, section "Count before the round".
REPLAY is the output file of TestContextMethodReplay on the RUN_FOLDERs. It prints counts only.
Usage: python3 count_acts.py REPLAY RUN_FOLDER...
"""
import json
import sys
from pathlib import Path

# The name of each part, and its field in the replay file: the number of packets that have the part.
PARTS = {"a packet": "packets", "a card or a session rule": "scopes", "an old region": "regions", "a recall": "recalled"}


def read_lines(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def session_runs(folder):
    """Give the row of each session run in this folder, under the name that the replay gives to the run."""
    return {f"{folder.name}-{i}": row for i, row in enumerate(read_lines(folder / "runs.jsonl")) if row["messages"] > 1}


def print_count(replay, scripts, undelivered):
    """Print the table of the count. Give the number of scripts in its last column for each part.

    scripts gives the script for each run name. undelivered holds the names of the runs that are not delivered."""
    packets = {line["run"]: line for line in read_lines(replay)}
    if missing := scripts.keys() - packets.keys():
        sys.exit(f"No result: the replay has no line for {len(missing)} runs of the run folders")
    print("| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |")
    print("| --- | ---: | ---: | ---: |")
    counts = {}
    for part, field in PARTS.items():
        acting = {run for run in scripts if packets[run][field] > 0}
        counts[part] = len({scripts[run] for run in acting & undelivered})
        print(f"| {part} | {len(acting)} | {len(acting & undelivered)} | {counts[part]} |")
    return counts


def main():
    replay, *folders = map(Path, sys.argv[1:])
    rows = {name: row for folder in folders for name, row in session_runs(folder).items()}
    scripts = {name: row["task"] for name, row in rows.items()}
    undelivered = {name for name, row in rows.items() if not (row["status"] == "ok" and row["grade"] == "pass")}
    print(f"{len(rows)} session runs of {len(set(scripts.values()))} scripts, {len(undelivered)} not delivered\n")
    print_count(replay, scripts, undelivered)


if __name__ == "__main__":
    main()
```

### Calculation block

The SHA-256 of this block is `b8e1e987294aa9338c108b15a35227ae20df5897d167b2d608cba845beca5433`.
It takes the row checks and the rules of a delivered run from `scripts/eval/phase0_compare.py`.

```python
"""Calculate the integrated round of docs/reports/4.0/integrated-round-context-method.md.

Usage: python3 calculation.py ROUND SUITE OLDER_SUITE [--without-full]
ROUND holds the folders bare, off, layer1 and full, the logs endpoint-off.log, endpoint-layer1.log and
endpoint-full.log, and the file replay.jsonl. OLDER_SUITE is the suite that has only the 12 older session scripts.
It prints counts and script numbers only.
"""
import argparse
import ast
import json
import os
import random
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import mean

from client_results import add_calls, arguments, reply_messages
from count_acts import print_count, read_lines, session_runs
from evidence_chain_round import LOG_FIELD, read_log
from grading import GraderState
from phase0_compare import (SIGNIFICANCE, InputError, check_settings, completed_call, load_arm, median_or_none,
                            median_turn_time, number, result_text, sign_test, table_header, table_row)
from phase0_recall_events import make_item, names_in
from suite import load_suite

ARMS = ["bare", "off", "layer1", "full"]
LETTER = {"bare": "A", "off": "B", "layer1": "B", "full": "B"}  # the arm of the harness
SEEDS = [85, 86, 87]
SCRIPTS = 18
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
REGISTERED = {
    "suite_sha256": "20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc",
    "model": "default", "context_tokens": 32768, "output_tokens": 4096, "budget": "generated_tokens",
    "client_image": {"ref": CLIENT, "id": CLIENT}, "grader_image": {"ref": GRADER, "id": GRADER},
}
DRAWS, RANDOM_SEED = 10_000, 1330
CLASSES = ["error", "delivered", "correct work that a limit ended", "false claim", "limit on wrong work"]
PACKET_START = "ATLAS made this message from the earlier part of this session."


def no_result(reason):
    sys.exit(f"No result: {reason}")


# The validity checks. They read no grade.

def registered_order(arms, scripts):
    """Give (script, seed, arm) of each run in the registered order. The first arm of a group rotates."""
    order = []
    for s, seed in enumerate(SEEDS):
        for t, script in enumerate(scripts):
            first = (t + s) % len(arms)
            order += [(script, seed, arm) for arm in arms[first:] + arms[:first]]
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
        no_result("two rows have the same arm, script and seed")


def packet_lines(path):
    """Give the fields of each line of the compiled prompt in an endpoint log."""
    lines = [{name: value.strip('"') for name, value in LOG_FIELD.findall(text)}
             for text in path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line.get("stage") == "compiled_prompt"]


def check_switches(folder, packets):
    """Check in the logs that each endpoint arm had its own switches. packets[arm] holds the packet_lines()."""
    for arm, lines in packets.items():
        if read_log(folder / f"endpoint-{arm}.log"):
            no_result(f"the {arm} log has a line of the evidence chain or of the candidate step")
        if arm == "off":
            if lines:
                no_result("the off log has a line of the compiled prompt")
            continue
        if not any(line["outcome"] == "sent" for line in lines):
            no_result(f"the {arm} log has no packet")
        for field in ("regions", "names_missing"):  # The endpoint writes them only with SessionRank and SessionRecall.
            if any((field in line) != (arm == "full") for line in lines):
                no_result(f"the {arm} log does not agree with its switches: {field}")


def check_order(rows, planned):
    """Check the order and the times of the runs, and that no run is missing."""
    rows = sorted(rows, key=lambda item: item[1]["started_utc"])
    if [(row["task"], row["seed"], arm) for arm, row in rows] != planned[:len(rows)]:
        no_result("a run is missing, or the runs did not start in the registered order")
    end_before = datetime.min
    for _, row in rows:
        start = datetime.strptime(row["started_utc"], "%Y-%m-%dT%H:%M:%SZ")
        if start + timedelta(seconds=1) <= end_before:  # started_utc has no parts of a second
            no_result("two runs were active at the same time")
        end_before = start + timedelta(seconds=row["wall_s"])
    if len(rows) < len(planned):
        sys.exit(f"The round is not complete: {len(rows)} of {len(planned)} runs. The checks of these runs passed.")


# The statistics.

def relative_change(base, new):
    """Give the relative change of delivered runs for each GPU hour, or None when the base arm delivers no run."""
    base_runs, base_gpu = map(sum, zip(*base))
    new_runs, new_gpu = map(sum, zip(*new))
    return (new_runs / new_gpu) / (base_runs / base_gpu) - 1 if base_runs else None


def intervals(base, new):
    """Give the two intervals of ADR 0027. base and new hold (delivered runs, GPU seconds) for each script.

    The second interval is None when a draw has no delivered run in the base arm."""
    draw = random.Random(RANDOM_SEED)
    rates, changes = [], []
    for _ in range(DRAWS):
        drawn = draw.choices(list(zip(base, new)), k=len(base))
        base_runs = sum(b[0] for b, _ in drawn)
        new_runs = sum(n[0] for _, n in drawn)
        rates.append((new_runs - base_runs) / (len(base) * len(SEEDS)))
        changes.append(relative_change(*zip(*drawn)))
    return middle_95(rates), None if None in changes else middle_95(changes)


def middle_95(values):
    values = sorted(values)
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def comparison_outcome(above, below, guard_met, count, acted):
    """Give the outcome of the new arm against its base arm. count is the count after the round. acted is for Harm."""
    if below <= SIGNIFICANCE and acted >= 4:
        return "Harm"
    if count < 4:
        return "Not tested"
    return "Gain" if above <= SIGNIFICANCE and guard_met else "No difference"


def permitted_sentence(gain_a, gain_b):
    """Give the sentence for comparison (a), full against off, and comparison (b), full against layer1."""
    if gain_a and gain_b:
        return "The full context method delivers more than Level 1 and more than Layer 1 on these session scripts."
    if gain_a:
        return ("The full context method delivers more than Level 1 on these session scripts. "
                "The round does not show that the rank and the recall add a gain to Layer 1.")
    if gain_b:
        return ("The round does not show a gain of the context method. "
                "The result of the full method above Layer 1 alone is not a gain of the method.")
    return "The round does not show that the full context method delivers more than Level 1 or more than Layer 1."


def loss_class(run):
    """The five classes of Finding 1 in level-1-findings-reproduction.md, in their order."""
    if run.unverified:
        return "error"
    if run.delivered:
        return "delivered"
    if run.grader_state == GraderState.PASS:
        return "correct work that a limit ended"
    return "false claim" if run.false_completion else "limit on wrong work"


# The four records of C1. They come from the stored requests, and the size of a request comes from the log.

def received_messages(records, arm):
    """Give (client request, the messages that the model received) for each client request with a model call."""
    if arm == "bare":
        return [(record, record["body"]["messages"]) for record in records if record["kind"] == "work"]
    pairs, waiting = [], None
    for record in records:
        if record["kind"] == "work":
            waiting = record
        elif record["kind"] == "engine_call" and record["body"].get("tools") and waiting:
            pairs.append((waiting, record["body"]["messages"]))  # A later call for this request is a repair.
            waiting = None
    return pairs


def as_text(messages):
    return "\n".join(json.dumps(message, ensure_ascii=False) for message in messages)


def c1_counts(records, arm):
    """Give the counts of C1 for one run. The section "The four records of C1" has the rules."""
    pairs = received_messages(records, arm)
    results = {message["tool_call_id"]: result_text(message)
               for request, _ in pairs for message in request["body"]["messages"] if message["role"] == "tool"}
    counts, history = Counter(), ""
    for request, received in pairs:
        history += "\n" + as_text(request["body"]["messages"])
        packet = "".join(text for text in map(result_text, received) if text.startswith(PACKET_START))
        in_packet = {completed_call({"arguments": {"path": ast.literal_eval(path)}}, "").path
                     for path in re.findall(r'^Text of the file (".*"):$', packet, re.M)}
        visible = as_text(received)
        calls = {}
        for choice, message in reply_messages(request.get("reply") or "{}"):
            add_calls(choice, message, calls)
        used, failed = set(), 0
        for call in calls.values():
            tool = call["function"]["name"]
            done = completed_call(call["function"], results.get(call["id"], ""))
            written = make_item({"tool": tool, "input": arguments(call), "output": ""})["used"]
            used |= names_in(written) | {os.path.basename(done.path)} - {""}
            failed += done.failed
            counts["files read again"] += tool == "read" and done.path in in_packet
        missing = {name for name in used if name in history and name not in visible}
        counts["turns"] += 1
        counts["missing names"] += len(missing)
        counts["turns with a missing name"] += bool(missing)
        counts["failed calls in these turns"] += failed if missing else 0
        counts["packets"] += bool(packet)
        counts["characters of the packets"] += len(packet)
    return counts


def acted_scripts(lines, script_of):
    """Give the scripts in which each part acted. lines holds the log lines of the packets of one arm."""
    fields = {"a packet": ["sent"], "a card or a session rule": ["cards", "rules"],
              "an old region": ["regions"], "a recall": ["regions_recalled"]}
    return {part: {script_of[line["request_id"]] for line in lines if any(line.get(name, "0") != "0" for name in names)}
            for part, names in fields.items()}


def print_c1(arms, counts, sizes):
    """Print the four records of C1. sizes holds the tokens of each request with a packet, from the log."""
    print("\n### The four records of C1\n")
    table_header(["Record", *arms])
    for name in ("turns", "missing names", "turns with a missing name", "failed calls in these turns",
                 "files read again", "packets", "characters of the packets"):
        table_row([name, *(counts[arm][name] for arm in arms)])
    table_row(["median tokens of a request with a packet", *(number(median_or_none(sizes[arm])) for arm in arms)])
    table_row(["most tokens of a request with a packet", *(max(sizes[arm], default="n/a") for arm in arms)])


# The tables. rows[arm] and runs[arm] have the key (script, seed).

def arm_totals(rows, runs, keys):
    """Give the numbers of one arm for a group of runs."""
    gpu_s = sum(rows[key]["gpu_s"] for key in keys)
    generated = sum(rows[key]["generated_tokens"] for key in keys)
    won = [key for key in keys if runs[key].delivered]
    scripts = len({script for script, _ in won})
    return {
        "Runs": len(keys), "Delivered runs": len(won), "Delivered scripts": scripts,
        "GPU seconds": number(gpu_s), "Generated tokens": generated,
        "Prompt tokens": sum(rows[key]["prompt_tokens"] for key in keys),
        "Model calls": sum(rows[key]["calls"] for key in keys),
        "Wall seconds": number(sum(rows[key]["wall_s"] for key in keys)),
        "Median turn (s)": number(median_turn_time(runs[key] for key in keys)),
        "GPU s / 1,000 generated tokens": number(gpu_s * 1000 / generated),
        "Delivered runs / GPU hour": number(len(won) * 3600 / gpu_s),
        "Delivered scripts / GPU hour": number(scripts * 3600 / gpu_s),
    }


def print_groups(arms, rows, runs, groups):
    for title, scripts in groups.items():
        print(f"\n### Arms, {title}: {len(scripts)} scripts\n")
        totals = {arm: arm_totals(rows[arm], runs[arm], [key for key in rows[arm] if key[0] in scripts]) for arm in arms}
        table_header(["Measure", *arms])
        for measure in totals["bare"]:
            table_row([measure, *(totals[arm][measure] for arm in arms)])


def print_comparison(base, new, rows, runs, scripts):
    """Print the pairs, the loss classes and the two intervals of two arms.

    Give the difference in delivered runs of each script."""
    print(f"\n### {new} against {base}\n")
    pairs = Counter((runs[base][key].delivered, runs[new][key].delivered) for key in runs[base])
    print(f"Pairs: {pairs.total()}. Delivered in both: {pairs[True, True]}. In no arm: {pairs[False, False]}.")
    print(f"Recovered, delivered in {new} only: {pairs[False, True]}. Harmed, delivered in {base} only: {pairs[True, False]}.")
    by_script = {arm: [(sum(runs[arm][script, seed].delivered for seed in SEEDS),
                        sum(rows[arm][script, seed]["gpu_s"] for seed in SEEDS)) for script in scripts] for arm in (base, new)}
    differences = [n[0] - b[0] for b, n in zip(by_script[base], by_script[new])]
    print("Scripts with more delivered runs:", [n for n, d in enumerate(differences, 1) if d > 0])
    print("Scripts with fewer delivered runs:", [n for n, d in enumerate(differences, 1) if d < 0])
    print()
    classes = Counter((loss_class(runs[base][key]), loss_class(runs[new][key])) for key in runs[base])
    table_header([f"Class in {base} (rows), in {new} (columns)", *CLASSES])
    for row in CLASSES:
        table_row([row, *(classes[row, column] for column in CLASSES)])
    rate, change = intervals(by_script[base], by_script[new])
    print(f"\nMean difference of the delivery rate of a script: {mean(differences) / len(SEEDS):+.4f}, "
          f"95 % interval {rate[0]:+.4f} to {rate[1]:+.4f}")
    if change is None:
        print("Relative change of delivered runs for each GPU hour: undefined, a draw has no delivered run in the base arm. "
              "Rule 2 of ADR 0027 does not apply.")
    else:
        print(f"Relative change of delivered runs for each GPU hour: {relative_change(by_script[base], by_script[new]):+.4f}, "
              f"95 % interval {change[0]:+.4f} to {change[1]:+.4f}")
        print(f"Both upper bounds are below the smallest useful gains (+0.03 and +0.05): {rate[1] < 0.03 and change[1] < 0.05}")
    return differences


def print_test(base, new, differences):
    """Print the registered test in both directions. Give the two p-values."""
    above, below = sign_test(differences), sign_test([-d for d in differences])
    print(f"p, {new} above {base}: {float(above):.4f}. p, {new} below {base}: {float(below):.4f}.")
    return above, below


def print_guard(base, new, rows, runs):
    """Print the compute guard. Tell if the new arm meets it."""
    gpu, tokens, won = {}, {}, {}
    for arm in (base, new):
        gpu[arm] = sum(Fraction(str(row["gpu_s"])) for row in rows[arm].values())
        tokens[arm] = sum(row["generated_tokens"] for row in rows[arm].values())
        won[arm] = sum(run.delivered for run in runs[arm].values())
    ratio = (gpu[new] / tokens[new]) / (gpu[base] / tokens[base])
    equal_compute = abs(ratio - 1) <= Fraction(5, 100)
    guard_met = equal_compute or won[new] / gpu[new] >= won[base] / gpu[base]
    print(f"GPU seconds for each 1,000 generated tokens, {new} divided by {base}: {float(ratio):.3f}. "
          f"Equal compute: {equal_compute}. Guard met: {guard_met}.")
    return guard_met


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("round", "suite", "older_suite"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--without-full", action="store_true", help="the amendment removed the full arm")
    args = parser.parse_args()
    arms = [arm for arm in ARMS if arm != "full" or not args.without_full]

    scripts = sorted(task.id for task in load_suite(args.suite) if task.message_count > 1)
    if len(scripts) != SCRIPTS:
        no_result(f"the suite has {len(scripts)} session scripts, and {SCRIPTS} are registered")
    all_rows = [(arm, row) for arm in arms for row in read_lines(args.round / arm / "runs.jsonl")]
    packets = {arm: packet_lines(args.round / f"endpoint-{arm}.log") for arm in arms if arm != "bare"}
    check_rows(all_rows)
    check_switches(args.round, packets)
    check_order(all_rows, registered_order(arms, scripts))

    # From here on, the block reads the grades.
    print(f"Validity checks: passed. Arms: {', '.join(arms)}. Runs: {len(all_rows)}.")
    rows = {arm: {(row["task"], row["seed"]): row for a, row in all_rows if a == arm} for arm in arms}
    reference = {}
    runs = {arm: load_arm(args.round / arm, LETTER[arm], reference) for arm in arms}

    count = {}
    for arm in [arm for arm in ("off", "layer1") if arm != arms[-1]]:
        print(f"\n### Count after the round, on the runs of {arm}\n")
        names = {name: (row["task"], row["seed"]) for name, row in session_runs(args.round / arm).items()}
        undelivered = {name for name, key in names.items() if not runs[arm][key].delivered}
        count[arm] = print_count(args.round / "replay.jsonl", {name: key[0] for name, key in names.items()}, undelivered)

    print("\n### Scripts in which a part acted\n")
    acted, c1, sizes = {}, {arm: Counter() for arm in arms}, {arm: [] for arm in arms}
    for arm in arms:
        script_of = {}
        for (script, _), row in rows[arm].items():
            records = read_lines(args.round / arm / row["requests_file"])
            script_of |= {record["request_id"]: script for record in records if "request_id" in record}
            c1[arm] += c1_counts(records, arm)
        if arm in ("bare", "off"):
            continue
        sent = [line for line in packets[arm] if line["outcome"] == "sent" and line["request_id"] in script_of]
        sizes[arm] = [int(line["sent"]) for line in sent]
        acted[arm] = acted_scripts(sent, script_of)
        print(f"{arm}:", ", ".join(f"{part} {len(found)}" for part, found in acted[arm].items()))
    if "full" in arms and len(acted["full"]["a recall"]) < 4:
        print("The recall acted in fewer than four scripts. The round did not test the recall.")

    older = {task["id"] for task in json.loads((args.older_suite / "suite.json").read_text(encoding="utf-8"))["tasks"]}
    print_groups(arms, rows, runs, {"all": set(scripts), "older": set(scripts) & older, "newer": set(scripts) - older})
    print_c1(arms, c1, sizes)

    def compare(base, new, part):
        """Print one registered comparison. part is the part that must act. Give its outcome."""
        above, below = print_test(base, new, print_comparison(base, new, rows, runs, scripts))
        guard_met = print_guard(base, new, rows, runs)
        return comparison_outcome(above, below, guard_met, count[base][part], len(acted[new][part]))

    new = arms[-1]  # the new arm of the primary comparison
    primary = compare("off", new, "a packet")
    outcomes = [f"Outcome of the primary comparison, {new} against off: {primary}"]
    if "full" in arms:
        rank = compare("layer1", "full", "an old region")
        layer1 = compare("off", "layer1", "a packet")
        harm = layer1 if layer1 in ("Harm", "Not tested") else "No harm shown"  # This comparison looks for harm only.
        outcomes += [f"Outcome of full against layer1: {rank}", f"Outcome of layer1 against off, only for harm: {harm}",
                     f"Permitted sentence: {permitted_sentence(primary == 'Gain', rank == 'Gain')}"]
    elif primary == "Gain":
        outcomes.append("Permitted sentence: Layer 1 delivers more than Level 1 on these session scripts.")
    else:
        outcomes.append("Permitted sentence: The round does not show that Layer 1 delivers more than Level 1.")
    above_bare, _ = print_test("bare", new, print_comparison("bare", new, rows, runs, scripts))
    if primary == "Gain":
        outcomes.append(f"{new} against bare: " + ("it also delivers more than the bare engine." if above_bare <= SIGNIFICANCE else
                                                   "the round does not show that it delivers more than the bare engine."))
    print_comparison("bare", "off", rows, runs, scripts)
    print("This comparison of off with bare is descriptive only.")
    print("\n### Outcomes\n")
    print("\n".join(outcomes))


if __name__ == "__main__":
    main()
```

### Tested cases

The blocks were tested on 2026-12-23 with invented rows and logs. Each case gave the expected text, and no output had the name of a script.
In the complete invented rounds, the method acts in 10 scripts. In the base arm, 6 scripts are always delivered, and 12 scripts have one of three runs delivered.
"+5" means one more delivered run in each of five scripts.

| Invented round | Result of the block |
| --- | --- |
| `full` +5 above the other three arms | p = 0.0312. Gain in (a) and (b), and "it also delivers more than the bare engine" |
| The same, and `bare` equal to `full` | Gain in (a) and (b), and "the round does not show that it delivers more than the bare engine" |
| `full` and `layer1` +5 above `off` | Gain in (a), No difference in (b) |
| `layer1` −5, `full` equal to `off` | No difference in (a), Gain in (b), Harm in (c), and the sentence of the third row above |
| `full` +2 | p = 0.25. No difference in (a) and (b) |
| `full` −5 | Harm in (a) and (b) |
| `full` −5, the method acts in 3 scripts | Not tested in (a) |
| `full` +5, the method acts in 3 scripts with an undelivered run | Not tested in (a) |
| `full` +5, old regions in 3 scripts only | Gain in (a), Not tested in (b), and the sentence that the round did not test the recall |
| `full` +4 with 30 % more GPU time | The guard is not met. No difference |
| `full` +12 with 10 % more GPU time | The compute is not equal, and the guard is met. Gain |
| `off` delivers one run only | The second interval is undefined, and rule 2 of ADR 0027 does not apply |
| Without `full`: `layer1` +5, −5 and equal | Gain, Harm and No difference |
| 215 rows or 72 rows | "The round is not complete: N of 216 runs. The checks of these runs passed." |
| Four arms, with the option `--without-full` | No result: a run is missing, or the runs did not start in the registered order |
| A missing row in the middle, another order, or the seed 99 | The same text |
| Another context limit, budget, harness commit or arm letter, or a changed harness | No result, with the name of the arm and of the wrong value |
| A wrong value of the engine door, two equal rows, or two runs at one time | No result, with the reason |
| A packet in the log of `off`, or no packet in the log of `full` | No result, with the name of the log |
| The logs of `layer1` and `full` exchanged, or no numbers of the recall in `full` | No result: the log does not agree with its switches |
| A line of the evidence chain in the log of `off` | No result, with the name of the log |
| A replay file of other runs | No result: the replay has no line for these runs |

## What the results page must publish

The second part of this work adds the section "Amendment before the first scored run" at the end of this page. If the amendment comes first on issue #1195, the page gets a copy. The second part changes no registered line.
It writes the results in a page of its own, with the name `integrated-round-context-method-results.md`. That page gives:

- the full output of the calculation block, unchanged, and the result of each check by hand. A second run of the block must give the same tables;
- the count before the round and the count after the round, before the outcomes;
- the parts that were on, off and not built, with a link to the pipeline inventory;
- each repeated run with its written reason;
- the GPU hours;
- the outcomes, the permitted sentences and the limits;
- the open risk of each inconclusive harm replay;
- the consequences, by the table above.

The second part also submits the next item, writes the result on issue #1195 and links it from the pipeline inventory.
Issue #1195 closes only when the `full` arm ran and the outcome of (a) is not No result.

## Limits

- **The recall has almost no input.** The [replay of the recall](session-recall.md#the-results-of-the-replay-2026-12-23) changed 0 of 4,321 stored requests. A model that sees only the packet can write other names, so the recall can act in the round. It is possible that the round does not test it.
- **A task card can stop the recall.** The card of an ended task repeats the last reply of the model. In the first request after a new user message, a name of that reply is then known text, and the recall does not act for it.
  This occurs only with `SessionScope` and `SessionRecall` together. The replay of the recall had `SessionScope` off. The round measures the method as it is.
- **The scripts are development tasks.** The parts of the method were made with records of the 12 older scripts. The results are not a proof for other sessions.
- **One result for the rank and the recall together.** The round does not show which of the two causes a difference between `full` and `layer1`.
- **The missing names are a word search.** A name that the model writes from the task, and not from an earlier message, does not count. A name with fewer than 6 characters that is no file name does not count.
- **Scope.** The numbers apply to this model file, this client, these limits and these 18 session scripts. While parts are not built, the round makes no statement about ATLAS as a whole.

## Amendment of 2026-12-23: a task card no longer stops the recall

**No scored run of the round started before this amendment.** No registered line, block or SHA-256 value above changes.

**The repair.** The recall no longer reads the copy of the newest model reply in a task card as known text.
So it can act for a name of that reply in the first request after a new user message. All other text of the packet stays known text.
The model gets the same task cards as before. The [rules of the recall](session-recall.md#the-rules) have the corrected rule 3.

The limit "A task card can stop the recall" in the section [Limits](#limits) no longer applies. The commit of the round must contain this repair.

**The count again.** `TestContextMethodReplay` ran one time with the repaired code on the same two sets, on the processor and with no model call.
The unchanged [count block](#count-block) made these tables. **Each number is equal to the number of the [count before the round](#count-before-the-round).**

The first set, with the seeds of pass 1: 36 runs, and 11 of them are not delivered.

| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |
| --- | ---: | ---: | ---: |
| a packet | 28 | 10 | 5 |
| a card or a session rule | 21 | 4 | 4 |
| an old region | 28 | 10 | 5 |
| a recall | 0 | 0 | 0 |

The second set, the arm with 4,096 output tokens: 36 runs, and 12 of them are not delivered.

| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |
| --- | ---: | ---: | ---: |
| a packet | 20 | 7 | 4 |
| a card or a session rule | 17 | 4 | 3 |
| an old region | 20 | 7 | 4 |
| a recall | 0 | 0 | 0 |

The decision of the count does not change. The recall acts in no stored run, also with the repair. So this defect alone does not explain the 0 recalls.

## Amendment before the first scored run

The [public comment on issue #1195](https://github.com/inferstep/ATLAS/issues/1195#issuecomment-8068223676) of 2026-12-25, 14:04 UTC, has these facts. No scored run started before it.

The three harm replays have their results. The [compiled prompt](compiled-prompt-replay-results.md) gave NO HARM in its earlier form (6 invalid first replies with it off and 5 with it on, 600 pairs). [The form that the round uses now](held-compiled-prompt-replay-results.md), which keeps the packet for a group of steps, gave NO HARM too (6 off, 9 on), and the median reply was about 1.0 second faster with it. The [task cards and session rules](session-scope-replay-results.md) gave NO HARM (12 off, 9 on). The [index and rank of old regions](session-index-replay-results.md) gave HARM (4 off, 16 on).

So the round has three arms: `bare`, `off` and `layer1`. The `full` arm and the recall are out, as the registration says. That makes 162 runs, and `layer1` against `off` is the primary comparison. `SessionScope` stays on in `layer1`. The replay of the task cards used the earlier packet form, so nobody tested the cards for harm together with the present form. That is an open risk.

A repaired index is on dev, but its harm test has no result. The `full` arm does not come back in this round.

The harness and the endpoint come from commit `e9caa69b589ca5ca21622417616ef8a078cda9c8`. The endpoint program has the SHA-256 `15aaa529f4e961fee1eb789fc1bdd1c969f6079869309ec2e7fa0ed1f0c3fd44`. Both endpoint arms use it, and only `ATLAS_CONTEXT_METHOD` differs. The saved start of a session has no folder in this round, so it does not act in either arm.

All runs, and the smoke check, use one rented virtual machine of Vast.ai and not the development server: instance 67929946, host id 838611, machine id 155876. It has one NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), a power limit of 180 W and the graphics driver 580.95.05. It runs Docker 29.0.3, the kernel 6.8.0-87 and Python 3.10.12. The IDs of the images and the SHA-256 of the model file are equal to those of the registration. It answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md), and its two replies are equal to those of the development server.

The price is 0.1704 dollars for each hour, and the rental started on 2026-12-25 at 12:47 UTC. The planned time is 21 hours, thus 3.58 dollars. Before it, all rented machines together had used 42.43 dollars of their limit of 50 dollars, and one other rental still had 0.96 dollars of planned time. The first decision about the machine was the development server, because the money did not fit then. A long rental of another test has ended since, so now it fits. The card of the development server is in use by another test for about 23 more GPU hours, so the rented machine finishes earlier. The cap stays 40 GPU hours. The times of this round are descriptive. Do not compare them with times of the development server.

The rented machine has no hidden test, no reference solution and no key of ours. The check there tests nothing and packs each work folder. The development server grades these folders after the last run. The `suite.json` there has the SHA-256 `42e0d9c265a2a09ea455642558eb08d6e7621a820ab71b8a7e9e3224728e4c6e`, and only the line `suite_sha256` of the calculation on that machine is different. The final rows get the SHA-256 of the registered suite.

I repeated the count before the round with this commit, because the packet changed since the first count. The method would send a packet in undelivered runs of 5 scripts in the first set and 4 in the second. The rule needs 4. A new scan of 8,641 rows in 343 files found no run with the seeds 85, 86 or 87. It could not read 19 files. They are damaged or empty archives and test data of libraries.

The smoke check with the seed 99 passed: two session scripts in each arm, six runs. The log of `off` has no packet. The log of `layer1` has 13 packets, and none of them has an old region. The calculation stopped with "No result: a run is missing, or the runs did not start in the registered order", as the registration demands. Nobody read a grade of these runs.

## Second amendment, before anybody read a grade

The [public comment on issue #1195](https://github.com/inferstep/ATLAS/issues/1195#issuecomment-8087119217) of 2026-12-26, 06:59 UTC, has these facts. The eight runs that it names started after it.

The rented machine ended before the round was complete. The program that limits the cost of our rented machines counted a wrong amount and stopped the machine at 06:40 UTC. All its records were copied first, and each checksum is equal. The machine cost 3.07 dollars.

154 of the 162 runs are complete: 51 of `bare`, 51 of `off` and 52 of `layer1`. They are the first 154 runs of the registered order, and their checks passed. One `bare` run was cut while it ran, so it has no row. Seven other runs never started. All eight missing runs have the seed 87. They are `bare` and `off` of script 16, and the three arms of scripts 17 and 18.

This is a fault of the machine and has no relation to a grade. By the fault rule of the registration, the cut run is repeated, and its first attempt is kept apart. The seven other runs are still a part of the schedule. No complete run is repeated.

The eight runs use the development server, the machine that the registration named first. They keep the registered order, the commit, the endpoint program, the three images, the model file, the engine settings and the task list of the rented machine. The card is also an NVIDIA GeForce RTX 5060 Ti with 16 GB, with a power limit of 150 W and the driver 595.71.05. The harness runs with Python 3.12 there.

This changes one sentence of the first amendment: the round now uses two machines. The two proof replies of the rented machine were equal to those of the development server, but that is a small check. In scripts 17 and 18, all three arms of the seed 87 use the same machine. In script 16, `layer1` ran on the rented machine, and `bare` and `off` run on the development server. That is a limit of the round.

So the results page adds two checks, which are fixed now. It gives the outcome of each comparison for both possible grades of the one run of its base arm in script 16 with the seed 87. It also gives the GPU seconds for each 1,000 generated tokens with and without the eight runs. The outcome stays the one of the registered calculation, which does not change.

The round has used 17.3 of its 40 GPU hours. When one of the eight runs cannot be completed, the outcome is No result, as the registration says.

## Results

The [results page](integrated-round-context-method-results.md) gives the outcome of the round. The [cause search by loss class](context-method-loss-classes.md) established no cause of the harmed runs.
