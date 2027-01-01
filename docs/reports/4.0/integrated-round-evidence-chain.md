# Registration of the integrated round of the evidence chain

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-22, before the first run. This page holds no result.
Part 5, sections 5.1 and 5.5, Part 7, section 7.8, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.
[Issue #1770](https://github.com/inferstep/ATLAS/issues/1770) holds this round. [Issue #1771](https://github.com/inferstep/ATLAS/issues/1771) holds the work after it.

**Question 1.** Does the evidence chain deliver more runs than Level 1?

**Question 2.** Does the evidence chain deliver more runs than the bare engine?

- The **endpoint** is the program `atlas-endpoint` between the coding client and the model server (the engine).
- **Level 1** is the endpoint with its product default. The [evidence chain](evidence-chain.md) is off.
- The **evidence chain** adds three parts to Level 1. A block of facts tells the model what changed and which tests ran.
  A repair by V3 replaces a reply after a failed test. V3 is the ATLAS service that makes and repairs candidate replies. A completion note tells the user what was tested.
- An **arm** is one configuration of the round. The three arms are `bare`, `level1` and `chain`.
- A **triple** is the three runs of one task and one seed, one run in each arm.
- A run is **delivered** when its row has the status `ok` and the grade `pass`. A task is delivered in an arm when one or more of its runs are delivered.
- A **session script** is a task with more than one user message.
- The **registered test** is the exact one-sided sign test on the task differences, with the limit 1/10.

## Why there is a round

All parts of the evidence chain are on `dev` behind one switch, and the switch is off.
The [end-to-end run](evidence-chain-end-to-end.md) shows that the parts run together and that each number has its record. It measured no gain.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) demands a measured gain before a mechanism becomes a part of the product.
[ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) permits a test of several mechanisms together. The tests of single parts come after a gain.
The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply to this round.

## Arms

| Property | `bare` | `level1` | `chain` |
| --- | --- | --- | --- |
| Path of a request | client, engine | client, endpoint, engine | client, endpoint, engine and V3 |
| Harness `scripts/eval/phase0.py` | `--arm A` | `--arm B` | `--arm B` |
| Program | none | `atlas-endpoint` | the same file as `level1` |
| `ATLAS_EVIDENCE_CHAIN` | none | `false` | `true` |

`level1` is the product default of the commit of the round. `chain` has the same program file and the same settings, and only `ATLAS_EVIDENCE_CHAIN` is different.
Each of the two endpoint arms has its own process, `HOME` folder, key file, port and log. Only one run is active at a time.

### Parts that are on, off and not built

[The pipeline inventory](pipeline-inventory.md) describes each part.

| State | Parts |
| --- | --- |
| On in `level1` and in `chain`, with a switch | `FormChecks` (form checks and private form repair), `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots` |
| On in `level1` and in `chain`, with no switch | The rows of the inventory with the state "on" and the switch "none", for example the session store, the reconcile rules, the request record, the token budget and the client profile |
| On in `chain` only | `EvidenceChain`: the work state block, the completion note, and the V3 stages PR-CoT repair and Refinement Loop after a failed test of the client. Four parts work for these repairs: the tool map, the profile drift event, the stop rule after six failed checks, and the V3 parse check of a candidate |
| Off in each arm | `LoopChecks` (repeated tool calls and repeated output text). `Candidates` (the candidate step with the V3 stages probe, early exit, number of candidates, PlanSearch, DivSampling, Budget Forcing and selection). The checked facts, the connection of the score, the steering vector, and the save of the engine requests (`SaveEngineRequests`) |
| Not built | The rows of the inventory with the state "not built", for example the ledger, the obligations, the plan and active step, the compiled prompt, the corrective line, the text gates, the short tool view, the hidden tools, the session map, the session index and the self-check score |

- `ReturnCutReasoning` is on in `level1` and in `chain`. It keeps the reasoning of the model after a cut reply. No arm with the endpoint turns it off or makes it weaker.
- In the inventory, the rows of the four parts for the repairs have the state "off". They describe the endpoint with `EvidenceChain` off.
- The tool map also gives the work state block and the completion note their facts.
- `ATLAS_CANDIDATES` stays false. The endpoint does not start with `Candidates` and `EvidenceChain` both on.
- There is no rule that prefers one of two equal candidates. It is not built.
- The round has no arm with only one part of the chain. Such an arm is a part of [issue #1771](https://github.com/inferstep/ATLAS/issues/1771), and only the result of this round starts it.

## Tasks

All 60 tasks of the private suite tag `phase0-development-split-v4`, commit `c2df0bdff106745223c5bd7aebc41f9c524dce22`.
The SHA-256 of its `suite.json` is `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc`.
The [calibration of this split](development-split-v4-calibration.md) describes the tasks: 36 older tasks and 24 new tasks.
30 tasks have a meaningful starting test (class `C2`). The confirmation split stays sealed: this round reads no file of it.

## Seeds and run order

The seeds are 80, 81, 82, 83 and 84. Each arm has 60 tasks and five seeds, thus 300 runs. The round has 900 runs.

| Seeds | Use |
| --- | --- |
| 20 to 79 | Used or reserved by other rounds |
| 80 to 84 | This round |
| 99 | Smoke checks, with no score |

A read-only scan ran on the development server on 2026-12-22, from 13:16 to 13:23 UTC.
It read 318 `runs.jsonl` files: 188 files in folders and 130 files in packed archives. The files hold 7,321 rows, and no row has a seed from 80 to 84.
The number of unreadable `runs.jsonl` files is 0.
Three of the 278 archive files gave a read error. Two are demo files of 1 byte. One is an archive of source files that ends early. Its readable part has no `runs.jsonl` file, and it is older than the v4 split.

A new scan before the first scored run must also find no such row. If a seed is used, take the next free seed and record this in the amendment.
The amendment then also gives the changed line `SEEDS` of the calculation block.

- Finish each triple before the next triple. Finish each seed before the next seed.
- The tasks run in the sorted order of their identifiers.
- The first arm of a triple is at the position (task index + seed index) modulo 3 in the list `bare`, `level1`, `chain`. Both indexes start at 0. The other two arms follow in the order of the list, and `bare` comes after `chain`.
- Thus each arm is the first one in 20 triples of each seed.
- The harness has no mode for three arms. So each run is one command for one arm.
- Start a new triple only when the booking or the rental has at least 45 minutes left.

## Fixed settings

These settings are equal to those of the [end-to-end run](evidence-chain-end-to-end.md#the-rules-of-the-run).

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| V3 image | `sha256:e2f579c33c91785d7586c2c9d9db9e0b744d2238000580630e961f578cdd1e75`, with the V3 code of the commit of the round mounted over the code of the image |
| Engine settings | Two slots of 32,768 tokens (`--parallel 2`, 65,536 tokens in total), `LLAMA_ARG_CACHE_RAM=0`, no steering vector |
| Limits of the client | Context 32,768 tokens, output 4,096 tokens |
| Limits of a run | `--generated-token-budget` in each arm. The [limits of a run](generated-token-budget.md#the-limits-of-a-run) are equal in the three arms |

| File | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The private classifier of the test results is the pair of files `coverage_v4.py` and `classify_blind.py` of the v4 calibration.

| Classifier file | SHA-256 |
| --- | --- |
| `coverage_v4.py` | `7b93c78c77497360cd8e47ea3279d4fdaef2c9e3cad8f86a1dae28bf488ef371` |
| `classify_blind.py` | `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3` |

- **V3 address of the engine.** `ATLAS_INFERENCE_URL` of V3 is the engine door of the harness. So the harness records each call of V3.
- **V3 cost.** The tokens, the calls and the GPU time of V3 count in the `chain` arm.
- **V3 capture.** `ATLAS_V3_CAPTURE_POOL` is on. One file has a limit of 64 MiB, so each block of runs has a new file. A block of runs has at most one seed.
- **Images.** Give the images to Docker and to the harness by their IDs, not by a tag.
- **Check by hand.** Do this check before the first run of each block. Compare the images, the engine settings, the two slots and the model file with these tables. The rows of the harness do not hold these values.

## Count before the round

**The chain acts in a run** when the endpoint does one or more of these things in the run:

- it adds a block to a request;
- it replaces a reply by a repair;
- it adds a completion note to a reply.

The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) demand this count: the tasks with one or more undelivered runs in which the chain would act.
The stored runs are the 216 Level 1 runs of the [chance rate measurement](chance-rate-and-session-reach.md), with the seeds 74, 75 and 76. Of these runs, 58 are not delivered.
`TestWorkStateReplay` and `TestEvidenceChainReplay` sent the stored requests through the endpoint with the chain on. Both tests passed on 2026-12-22 on the commit `4afc8193fb`.

| The chain would add or start | Runs | Undelivered runs | Tasks with such an undelivered run |
| --- | ---: | ---: | ---: |
| a block | 210 | 54 | 16 |
| a repair start | 13 | 2 | 1 |
| a completion note | 179 | 40 | 12 |
| **one of the three** | 210 | 54 | 16 |

**Decision: 16 is not less than four, so the round can start.** With fewer than four tasks in the last row, the round does not start.

- These runs cover only the 36 older tasks. The 24 new tasks have only bare runs, so this count says nothing about them.
- The replay has no live V3. It shows that a repair starts, and not that the repair replaces the reply.
- The repair starts in 13 runs of 6 tasks here. An earlier replay read a different set of 216 runs. There, it started in [15 of 216 runs and 8 of 36 tasks](evidence-chain.md#note-of-2026-12-22-the-check-sets-the-priority).

The [count block](#count-block) made the table.

## Comparisons

The primary measure is the number of delivered runs for each task, from 0 to 5.

**Primary comparison: `chain` against `level1`.** The registered test runs on the 60 task differences, in both directions.

**Second comparison: `chain` against `bare`.** The test is the same. The order of the two comparisons is fixed.
The second comparison supports a claim only after a Gain in the primary comparison. So the level of the round stays 0.10.
The compute guard is not a part of the second comparison. The results page gives the GPU cost of both arms beside the sentence.

These sentences are fixed before the round. "Above" means a p-value of 0.10 or less.

| Primary comparison | `chain` against `bare` | Permitted sentence |
| --- | --- | --- |
| Gain | above | The chain delivers more than Level 1 and more than the bare engine on these tasks. |
| Gain | not above | The chain delivers more than Level 1 on these tasks. The round does not show that it delivers more than the bare engine. |
| No Gain | above | The round does not show a gain of the chain. Its result above the bare engine alone is not a gain of the chain. |
| No Gain | not above | The round does not show that the chain delivers more than Level 1 or more than the bare engine. |

After the outcome Harm, the page also says that the chain delivers less than Level 1 on these tasks.

**The comparison of `level1` with `bare` is descriptive only.** It has no test and no outcome.

**Intervals.** Both comparisons give the two intervals of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md):

1. the mean difference of the task delivery rate;
2. the relative change of delivered runs for each GPU hour, over all scheduled runs.

Each interval is a 95 % two-sided percentile bootstrap over the tasks, with 10,000 draws and the random seed 1330.
When a draw has no delivered run in the base arm, the ratio is undefined. Rule 2 of ADR 0027 then does not apply.

## Outcomes of the primary comparison

The count after the round comes before the outcome. It uses the [definition above](#count-before-the-round) and the same replay, on the `level1` runs of this round.

| Outcome | Rule |
| --- | --- |
| No result | A [validity check](#validity-checks) fails, or fewer than three seeds are complete |
| Harm | p is 0.10 or less for `chain` below `level1`, and the chain acted in four or more tasks of the `chain` arm, in delivered or undelivered runs |
| Not tested | There is no Harm, and the count after the round is less than four tasks |
| Gain | p is 0.10 or less for `chain` above `level1`, the count is four or more, and the compute guard is met |
| No difference | Each other result |

**Compute guard.** The compute is equal when the GPU seconds for each 1,000 generated tokens of `chain` and `level1` differ by 5 % or less.
If they differ by more, a Gain also needs that `chain` has at least as many delivered tasks for each GPU hour as `level1`.

## Consequences

These consequences are fixed before the round.

| Outcome | Consequence |
| --- | --- |
| Gain | Submit one registered ablation or screening round ([issue #1771](https://github.com/inferstep/ATLAS/issues/1771)). The product default does not change before that result |
| No difference or Not tested | The chain stays off and eligible. Submit a search for the cause by loss class (issue #1771). The search first counts how often the model started a check |
| Harm | The chain stays off. Search for a defect that can be repaired. A removal is possible only by rule 2 of ADR 0027, and only the project owner removes a V3 stage |
| No result | No statement about the chain |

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
- GPU seconds, generated tokens, prompt tokens and model calls;
- wall time, and the median time of a turn;
- delivered runs and delivered tasks for each GPU hour;
- the numbers (a) to (h) of [the design](evidence-chain.md#what-the-integrated-round-reports). Number (f) uses the hidden checks before and after each repair.

For each comparison, side by side:

- **recovered** runs: delivered in the new arm and not in the base arm;
- **harmed** runs: delivered in the base arm and not in the new arm.

The same arm table comes also for these groups. The groups are descriptive and have no outcome:

- the 30 tasks with a meaningful starting test, and the other 30 tasks;
- the short, medium and long tasks;
- the session scripts;
- the 36 older tasks and the 24 new tasks.

## Power

A simulation gives the share of rounds with a p-value of 0.10 or less. Each cell has 4,000 simulated rounds of 60 tasks and five seeds.
The first column uses the assumptions of the [v4 calibration](development-split-v4-calibration.md): the chain acts in 60 % of the pairs, and 45 % of the other pairs part by chance.
The other two columns use the measured [chance rate](chance-rate-and-session-reach.md#results): 4 of 108 pairs differ. This rate comes from about 19 % of pairs that part.

| True gain | Assumptions of the calibration | Measured chance rate, pairs with no act | Measured chance rate, all pairs |
| --- | ---: | ---: | ---: |
| 0 points (a false Gain) | 0.08 | 0.07 | 0.06 |
| +3 points | 0.42 | 0.46 | 0.71 |
| +5 points | 0.71 | 0.76 | 0.94 |
| +6 points | 0.82 | 0.86 | 0.98 |
| +7.5 points | 0.92 | 0.96 | 1.00 |

- In the first two columns, the two runs of each pair in which the chain acts part. In the last column, they part only as often as other pairs do.
- Two runs of one cell differed by up to 0.02.
- An earlier simulation for the plan of this round gave 0.74 to 0.82 at +5 points and 0.47 to 0.51 at +3 points. It gave a false Gain in 7 % to 8 % of the rounds. Its method had small differences.
- The compute guard and the count are not in the simulation. They can only make a Gain less frequent.
- **The outcome No difference does not exclude a true gain of 3 points.** In the first two columns, more than half of the simulated rounds miss such a gain.

## Machine and rental

**One machine does all 900 runs.** The reason: two machines are not equal. Their speed and their engine replies can differ, and such a difference must not look like a gain.

**Choice.** Use the card of the development server only if it finishes the round earlier than a rented machine. The amendment gives the queue of that card and the estimate for both.

**Rental.**

- The machine has one RTX 5060 Ti with 16 GB. The V3 image goes to it with the other images.
- This round costs at most 20 dollars. On 2026-12-22, all rented machines together had used 26.60 dollars of their limit of 50 dollars.
- The planned hours multiplied by the price for each hour must stay under 20 dollars. Set the planned hours in the rental guard right after the rent.
- End the machine when its work ends.

**What stays on the development server.** The [rules for the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply.
No key, token, hidden test, reference solution or control goes to the machine. The machine gets the suite without the grading files.
The development server grades the packed work folders after the last run, as in this [earlier amendment](output-limit-test.md#amendment-before-the-first-scored-run).
The grading writes the final grade into each row and the hidden checks into the request records. The rows then have the SHA-256 of the registered suite.

## GPU cap and early end

**GPU cap.** The round stops when it has used 95 GPU hours, with the setup and the smoke check.
The estimate is 288 GPU seconds for each run, thus 72 hours for 900 runs. The chain can need more, so the plan is 72 to 80 GPU hours.

**No early result.** Nobody reads a grade before the last run. The harness writes grades to `harness.log`, so nobody opens this file before that time.

**Early end.** A cap or a lost machine can end the round before 900 runs.

- After three or four complete seeds, the calculation uses the complete seeds only. The results section says how many seeds this is.
- With fewer than three complete seeds, the outcome is No result.
- A grade never decides the end. No seed is added.

## Faults

- A run is repeated only for a fault of the machine or of the harness, with a written reason. It is never repeated for its grade.
- A client exit after a reply of the model is not a fault. The run counts.
- The rule for the [row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) applies. `ARM` is `bare`, `level1` or `chain`.
- If V3 does not get a repair request, or V3 does not answer, this is a fault of the machine. The run is repeated before any other run starts.
- The logs of the endpoint keep the lines of a moved attempt. So the calculation reads copies of the two logs that leave out these lines. The results section names each moved attempt.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`, and the commit of the round contains it. The harness, the endpoint and V3 run from one clean checkout of that commit.
2. The switches of the [arms](#arms) are equal to `services/proxy/cmd/atlas-endpoint/main.go` in that commit.
3. The two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) give replies that are equal to those of the development server.
4. The new seed scan is clean.
5. The smoke check passed.
6. A dated amendment on this page or on issue #1770 names the commit, the SHA-256 of the endpoint program, the machine and the price. It is public before the first scored run.

**Smoke check.** Run one short, one medium and one long task in each of the three arms with the seed 99.
These nine runs do not count, and nobody reads their grades. They have a folder and logs of their own. The smoke check passes when these points are true:

- The [calculation block](#calculation-block) stops with "No result: a run is missing, or the runs did not start in the registered order". The seed 99 is not a registered seed, so this text shows that the checks before it passed.
- The log of `chain` has one or more blocks. The log of `level1` has no block, no repair and no note.
- The V3 service answers its health request, and it can import `tree_sitter` and `tree_sitter_python`. Without these packages, the name checks of V3 keep each candidate and give no error.

On a rented machine, the block has a different value in its line `suite_sha256`: the SHA-256 of `suite.json` on that machine. The final calculation uses the block of this page unchanged.

## Validity checks

The calculation block does these checks before it reads a grade. When a check fails, it stops with "No result:" and the reason.

1. **Rows.** Each row has the registered suite, model, limits, budget and images. All rows have one harness commit, and the harness is clean. No two rows have the same arm, task and seed.
2. **Arms.** Each `bare` row is arm A with no engine door. Each other row is arm B with the engine door.
3. **Order.** Each scheduled run is present, and the runs started in the registered order. No two runs were active at the same time.
4. **Level 1 has no chain.** The log of `level1` has no line of a block, a repair or a note. No run of `bare` or `level1` has a call of V3.
5. **The chain ran.** The log of `chain` has one or more blocks.
6. **Repairs.** Each repair in the log of `chain` has its V3 calls in the harness records and its record in the V3 capture.
   A repair with 0 model calls needs only its record in the capture. A repair with the outcome `client_left` needs neither, because the endpoint stops V3 when the client leaves.

After each block of runs, run the calculation block on the round until then. It must stop with "The round is not complete: N of 900 runs. The checks of these runs passed."
Each other text stops the round until its cause is known. This check reads no grade.

These checks are done by hand:

- The GPU hours are 95 or less, and the cost is 20 dollars or less.
- Both endpoint processes ran the same program file, with the same environment except `ATLAS_EVIDENCE_CHAIN`, `HOME`, the key file and the port.
- The engine had two slots and loaded no steering vector in each block.

## Commands

`CHECKOUT` is the clean checkout of the commit of the round. `ROUND` is the private folder of the round. `DOOR` is the engine door of the harness as HOST:PORT. `N` is the number of the block of runs.

The V3 service, with a new capture file for each block:

```sh
docker run -d --network host -v "$CHECKOUT/services/v3-service:/app:ro" -v "$ROUND/v3:/private" -e ATLAS_V3_PORT="$V3_PORT" \
  -e ATLAS_INFERENCE_URL="http://$DOOR" -e ATLAS_MODEL_NAME=default -e ATLAS_PARALLEL_SLOTS=2 \
  -e ATLAS_V3_CAPTURE_POOL="/private/capture-$N.jsonl" -e ATLAS_V3_TELEMETRY_DIR=0 -e ATLAS_LOG_FORMAT=json "$V3_IMAGE"
```

The endpoint. Build it one time. `ARM` is `level1` or `chain`, and `VALUE` is `false` or `true`:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
env -i PATH="$PATH" HOME="$ROUND/home-$ARM" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/key-$ARM" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_PROXY_PORT="$PORT" ATLAS_V3_URL="http://127.0.0.1:$V3_PORT" ATLAS_EVIDENCE_CHAIN="$VALUE" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-$ARM.log"
```

One run of `level1` or `chain`. `PHASE0_API_KEY` holds the key of the process:

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log" 2>&1
```

One run of `bare` has `--arm A` and `--out "$ROUND/bare"`. It has no `--endpoint-url` and no `--engine-door`.

The replay for the count after the round, on the processor. `TOKENIZER` is an engine that only counts tokens:

```sh
cd "$CHECKOUT/services/proxy" && mkdir -p "$ROUND/replay"
ATLAS_WORK_STATE_REPLAY_RUNS="$ROUND/level1" ATLAS_WORK_STATE_REPLAY_ENGINE="$TOKENIZER" \
  ATLAS_WORK_STATE_REPLAY_BLOCKS="$ROUND/replay/blocks.jsonl" \
  go test ./internal/endpoint -run '^TestWorkStateReplay$' -v -timeout 100m
ATLAS_REPAIR_REPLAY_RUNS="$ROUND/level1" ATLAS_REPAIR_REPLAY_STARTS="$ROUND/replay/starts.jsonl" \
  ATLAS_REPAIR_REPLAY_FINALS="$ROUND/replay/finals.jsonl" \
  go test ./internal/endpoint -run '^TestEvidenceChainReplay$' -v -timeout 100m
```

The calculation, one time, after the grading. It runs in the client image on the development server, on the processor and with no network.
Save the two blocks below as `count_acts.py` and `calculation.py` in the folder `BLOCKS`. `CLASSIFIER` is the folder of the classifier. After an early end, add `--ended-early`.

```sh
cd "$CHECKOUT"
PYTHONPATH="scripts/research:scripts/eval:$BLOCKS" python3 "$BLOCKS/calculation.py" "$ROUND" "$CLASSIFIER" "$SUITE"
```

### Count block

The SHA-256 of this block is `af700bf6fab8d53743fdbe805aa2ef3d1ddde86cc0e4bb04468d62216dd330b1`.
The count before the round used the command `python3 count_acts.py REPLAY RUN_FOLDER...` with the folders of the two passes of the chance rate measurement.

```python
"""Count the runs in which the evidence chain would act, on stored runs with the chain off.

docs/reports/4.0/integrated-round-evidence-chain.md, section "Count before the round".
REPLAY holds the output files of the two replay tests on the RUN_FOLDERs. It prints counts only.
Usage: python3 count_acts.py REPLAY RUN_FOLDER...
"""
import json
import sys
from pathlib import Path


def read_lines(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def would_act(replay):
    """Give the names of the runs with a block, with a repair start and with a completion note."""
    return {
        "a block": {line["run"] for line in read_lines(replay / "blocks.jsonl")},
        "a repair start": {line["run"] for line in read_lines(replay / "starts.jsonl")},
        "a completion note": {line["run"] for line in read_lines(replay / "finals.jsonl") if line["note"]},
    }


def print_count(acts, runs, undelivered):
    """Print the table of the count. Give the tasks with an undelivered run in which the chain would act.

    runs gives the task for each run name. undelivered holds the names of the runs that are not delivered."""
    if unknown := set.union(*acts.values()) - runs.keys():
        sys.exit(f"No result: the replay names {len(unknown)} runs that are not in the run folders")
    print("| The chain would add or start | Runs | Undelivered runs | Tasks with such an undelivered run |")
    print("| --- | ---: | ---: | ---: |")
    for name, acting in (acts | {"**one of the three**": set.union(*acts.values())}).items():
        tasks = {runs[run] for run in acting & undelivered}
        print(f"| {name} | {len(acting)} | {len(acting & undelivered)} | {len(tasks)} |")
    return tasks


def main():
    replay, *folders = map(Path, sys.argv[1:])
    rows = {f"{folder.name}/{Path(row['requests_file']).stem}": row
            for folder in folders for row in read_lines(folder / "runs.jsonl")}
    undelivered = {name for name, row in rows.items() if not (row["status"] == "ok" and row["grade"] == "pass")}
    print(f"{len(rows)} runs, {len(undelivered)} not delivered\n")
    print_count(would_act(replay), {name: row["task"] for name, row in rows.items()}, undelivered)


if __name__ == "__main__":
    main()
```

### Calculation block

The SHA-256 of this block is `af86526e49ef70b5fefc4ea84d5b7cce4600095055ecf892130fa516e84f67ee`.
It takes the row checks and the rules of a delivered run from `scripts/eval/phase0_compare.py`, and the numbers (a) to (h) from `scripts/research/evidence_chain_round.py`.

```python
"""Calculate the integrated round of docs/reports/4.0/integrated-round-evidence-chain.md.

Usage: python3 calculation.py ROUND CLASSIFIER SUITE [--ended-early]
ROUND holds the folders bare, level1, chain and replay, the logs endpoint-level1.log and endpoint-chain.log,
and the files v3/capture-*.jsonl. It prints counts and task numbers only.
"""
import argparse
import json
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import mean

from count_acts import print_count, read_lines, would_act
from evidence_chain_round import Run, count_pairs, from_v3, load_classifier, print_arm, print_counts, read_log, read_runs
from grading import GraderState
from phase0_compare import (SIGNIFICANCE, STRATA, InputError, check_settings, load_arm, median_turn_time, number,
                            sign_test, table_header, table_row)

ARMS = ["bare", "level1", "chain"]
LETTER = {"bare": "A", "level1": "B", "chain": "B"}  # the arm of the harness
SEEDS = [80, 81, 82, 83, 84]
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
REGISTERED = {
    "suite_sha256": "20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc",
    "model": "default", "context_tokens": 32768, "output_tokens": 4096, "budget": "generated_tokens",
    "client_image": {"ref": CLIENT, "id": CLIENT}, "grader_image": {"ref": GRADER, "id": GRADER},
}
DRAWS, RANDOM_SEED = 10_000, 1330
CLASSES = ["error", "delivered", "correct work that a limit ended", "false claim", "limit on wrong work"]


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


def request_id(record):
    return next(value for name, value in record["headers"].items() if name.lower() == "x-atlas-request-id")


def check_chain(folder, rows, logs):
    """Check that the chain ran in its own arm only, and that each repair has its records.

    Give the task and the seed for each request_id of the chain arm."""
    if logs["level1"]:
        no_result("the level1 log has a line of a block, a repair or a note")
    if not any(line["stage"] == "work_state" and line["outcome"] == "added" for line in logs["chain"]):
        no_result("the chain log has no block")
    runs, repaired = {}, set()
    for arm, row in rows:
        records = read_lines(folder / arm / row["requests_file"])
        if arm == "chain":
            runs |= {record["request_id"]: (row["task"], row["seed"]) for record in records if "request_id" in record}
            repaired |= {request_id(record) for record in records if from_v3(record)}
        elif any(map(from_v3, records)):
            no_result(f"{arm}: a run has a call of V3")
    captured = {line["request_id"] for path in folder.glob("v3/capture-*.jsonl") for line in read_lines(path)}
    for line in logs["chain"]:
        # The endpoint stops V3 when the client leaves. So V3 can end such a repair before its first call.
        if line["stage"] != "repair" or line["outcome"] == "client_left":
            continue
        if line["model_calls"] != "0" and line["request_id"] not in repaired:
            no_result("a repair of the chain log has no V3 call in the harness records")
        if line["request_id"] not in captured:
            no_result("a repair of the chain log has no record in the capture")
    return runs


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
    """Give the outcome of chain against level1. count is the count after the round. acted is for Harm."""
    if below <= SIGNIFICANCE and acted >= 4:
        return "Harm"
    if count < 4:
        return "Not tested"
    return "Gain" if above <= SIGNIFICANCE and guard_met else "No difference"


def permitted_sentence(gain, above_bare):
    if gain and above_bare:
        return "The chain delivers more than Level 1 and more than the bare engine on these tasks."
    if gain:
        return "The chain delivers more than Level 1 on these tasks. The round does not show that it delivers more than the bare engine."
    if above_bare:
        return "The round does not show a gain of the chain. Its result above the bare engine alone is not a gain of the chain."
    return "The round does not show that the chain delivers more than Level 1 or more than the bare engine."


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


def print_chain_numbers(folder, classifier, specs, seeds):
    """Print the numbers (a) to (h) of evidence-chain.md. It keeps the request records of one arm at a time."""
    slim = {}
    for arm in ARMS:
        print()
        arm_runs = [run for run in read_runs(folder / arm, classifier, specs) if run.row["seed"] in seeds]
        joined = print_arm(arm, arm_runs, None if arm == "bare" else folder / f"endpoint-{arm}.log", False)
        slim[arm] = [Run(run.row, [], []) for run in arm_runs]
    for base in ("level1", "bare"):
        print_counts(f"pairs of {base} and chain", count_pairs(slim[base], slim["chain"], joined))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("round", "classifier", "suite"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--ended-early", action="store_true", help="a cap or a lost machine ended the round")
    args = parser.parse_args()
    for example in ([], [2], [1, -1, 3], [0, 5, 4, -2, 1, 1], [1] * 7 + [-1] * 3):
        assert exact_p(example) == sign_test(example)

    all_rows = [(arm, row) for arm in ARMS for row in read_lines(args.round / arm / "runs.jsonl")]
    logs = {arm: read_log(args.round / f"endpoint-{arm}.log") for arm in ("level1", "chain")}
    tasks = sorted(task["id"] for task in json.loads((args.suite / "suite.json").read_text(encoding="utf-8"))["tasks"])
    check_rows(all_rows)
    run_of_request = check_chain(args.round, all_rows, logs)
    seeds = check_order(all_rows, registered_order(tasks), args.ended_early)

    # From here on, the block reads the grades.
    print(f"Validity checks: passed. Complete seeds: {len(seeds)} of {len(SEEDS)}.")
    rows = {arm: {(row["task"], row["seed"]): row for a, row in all_rows if a == arm and row["seed"] in seeds} for arm in ARMS}
    reference = {}
    runs = {arm: {key: run for key, run in load_arm(args.round / arm, LETTER[arm], reference).items() if key[1] in seeds}
            for arm in ARMS}

    print("\n### Count after the round\n")
    names = {f"level1/{Path(row['requests_file']).stem}": (row["task"], row["seed"])
             for arm, row in all_rows if arm == "level1"}
    undelivered = {name for name, key in names.items() if key in runs["level1"] and not runs["level1"][key].delivered}
    count = len(print_count(would_act(args.round / "replay"), {name: task for name, (task, _) in names.items()}, undelivered))
    acting = {run_of_request[line["request_id"]] for line in logs["chain"]
              if line["outcome"] in ("added", "replaced") and line["request_id"] in run_of_request}
    acted = len({task for task, seed in acting if seed in seeds})
    print(f"\nTasks in which the chain acted in the chain arm: {acted}")

    classifier, specs = load_classifier(args.classifier, args.suite)
    with_test = {task for task in tasks if classifier.starting_test_class(specs[task]) == "C2"}
    new_tasks = set(classifier.V4_FORM)
    groups = {"all": set(tasks)}
    groups |= {name: {task for task in tasks if rows["bare"][task, seeds[0]]["stratum"] == name} for name in STRATA}
    groups["session scripts"] = {task for task in tasks if rows["bare"][task, seeds[0]]["messages"] > 1}
    groups |= {"with a meaningful starting test": with_test, "the other tasks": set(tasks) - with_test,
               "older tasks": set(tasks) - new_tasks, "new tasks": new_tasks}
    print_groups(rows, runs, groups)

    above, below = print_test("level1", "chain", print_pairs("level1", "chain", runs, tasks), rows, runs, tasks, seeds)
    above_bare, _ = print_test("bare", "chain", print_pairs("bare", "chain", runs, tasks), rows, runs, tasks, seeds)
    print_pairs("bare", "level1", runs, tasks)
    print("\nThis comparison of level1 with bare is descriptive only.\n\n### Numbers (a) to (h)")
    print_chain_numbers(args.round, classifier, specs, seeds)

    print("\n### Outcome\n")
    gpu, tokens, won = {}, {}, {}
    for arm in ("level1", "chain"):
        gpu[arm] = sum(Fraction(str(row["gpu_s"])) for row in rows[arm].values())
        tokens[arm] = sum(row["generated_tokens"] for row in rows[arm].values())
        won[arm] = len({task for (task, _), run in runs[arm].items() if run.delivered})
    ratio = (gpu["chain"] / tokens["chain"]) / (gpu["level1"] / tokens["level1"])
    equal_compute = abs(ratio - 1) <= Fraction(5, 100)
    guard_met = equal_compute or won["chain"] / gpu["chain"] >= won["level1"] / gpu["level1"]
    print(f"GPU seconds for each 1,000 generated tokens, chain divided by level1: {float(ratio):.3f}. "
          f"Equal compute: {equal_compute}. Guard met: {guard_met}.")
    outcome = primary_outcome(above, below, guard_met, count, acted)
    print(f"Outcome, chain against level1: {outcome}")
    print("Permitted sentence:", permitted_sentence(outcome == "Gain", above_bare <= SIGNIFICANCE))


if __name__ == "__main__":
    main()
```

- **The exact value of the test.** `sign_test` lists the sums of the sign assignments, which needs too much memory for 60 tasks with a difference.
  `exact_p` adds up how many sign assignments give each sum. At each start, the block checks that both functions give equal values on five small examples.
- **Printed text.** The block prints counts and the task numbers 1 to 60 only. It prints no task identifier. The task number is the position in the sorted list.
- **The count after an early end.** The column "Runs" of the count after the round can include runs of a seed that is not complete.
  The undelivered runs, the tasks and the outcome use the complete seeds only.
- **The replay of other runs.** If the replay files name a run that is not in `level1`, the block stops after the validity checks. Do the replay again on the correct folder.

### Tested cases

The two blocks ran on invented rounds before this registration. Each invented round has 900 rows, and the chain acts in the tasks 1 to 10, unless the table tells a different number.
Each case gave the expected text, and no output had a task identifier.

| Case | Text of the block |
| --- | --- |
| `chain` delivers five more tasks than `level1` and `bare` | p = 0.0312. "Gain", with the sentence "more than Level 1 and more than the bare engine" |
| The same, and `bare` delivers ten more tasks than `level1` | "Gain", with the sentence "The round does not show that it delivers more than the bare engine" |
| `chain` delivers five fewer tasks than `level1` | "Harm" |
| The same, and the chain acts in three tasks | "Not tested" |
| `chain` delivers two more tasks | p = 0.25. "No difference" |
| `chain` delivers one more task than `level1` and six more than `bare` | "No difference", with the sentence "Its result above the bare engine alone is not a gain of the chain" |
| `chain` delivers five more tasks, and the chain acts in three tasks | "Not tested" |
| `chain` delivers four more tasks, with 30 % more GPU seconds | "Guard met: False", "No difference" |
| `chain` delivers 12 more tasks, with 10 % more GPU seconds | "Guard met: True", "Gain" |
| `level1` and `bare` deliver one task only, so a draw has a zero base | "undefined, a draw has no delivered run in the base arm. Rule 2 of ADR 0027 does not apply." |
| Early end after 600 runs | "Complete seeds: 3 of 5", and an outcome |
| Early end after 539 runs | "No result: the round ended early with 2 complete seeds, and it needs three" |
| 600 runs, and no early end | "The round is not complete: 600 of 900 runs. The checks of these runs passed." |
| Nine rows of a smoke check with the seed 99 | "No result: a run is missing, or the runs did not start in the registered order" |
| A row has a different context limit | "No result: bare: arm A differs in context_tokens" |
| A row has a different budget | "No result: bare: arm A differs in budget" |
| Two harness commits | "No result: level1: arm B differs in driver commit" |
| A harness that is not clean | "No result: bare: arm A has a dirty driver" |
| A row with a different arm letter | "No result: bare: arm A folder contains a row for another arm" |
| A `bare` row with the engine door | "No result: bare: a row has the wrong value of engine_door" |
| Two equal rows | "No result: two rows have the same arm, task and seed" |
| A missing row, or two runs in the wrong order | "No result: a run is missing, or the runs did not start in the registered order" |
| A run starts before the end of the run before it | "No result: two runs were active at the same time" |
| A note in the log of `level1` | "No result: the level1 log has a line of a block, a repair or a note" |
| A V3 call in a `level1` run | "No result: level1: a run has a call of V3" |
| No block in the log of `chain` | "No result: the chain log has no block" |
| A repair with no V3 call | "No result: a repair of the chain log has no V3 call in the harness records" |
| A repair with no capture record | "No result: a repair of the chain log has no record in the capture" |
| A replay of other runs | "No result: the replay names 1 runs that are not in the run folders" |

## What the results section must publish

The second part of this work adds two sections at the end of this page: "Amendment before the first scored run" and "Results". It changes no registered line.
If the amendment comes first on issue #1770, the page gets a copy. The results section gives:

- the full output of the calculation block, unchanged, and the result of each check by hand;
- the count before the round and the count after the round;
- the parts that were on, off and not built, with a link to the pipeline inventory;
- each repeated run with its written reason;
- the cost in dollars and in GPU hours;
- the outcome, the permitted sentence and the limits;
- the consequence of the outcome, by the table above.

The second part also submits the next item and writes the result on issue #1770.
It links the result from the rows of the evidence chain in the pipeline inventory.

## Limits

- **The repair has little input.** It started in 15 of 216 stored runs in one replay and in 13 of 216 in the other. A gain or a loss of the repair alone is not visible in this round.
- **The early check was "not reached".** The block did not make the model run more tests in [16 pairs of runs](evidence-chain-early-check.md). So a small effect of the block is possible.
- **The tasks are development tasks.** The parts of the chain were made with records of the 36 older tasks. The results are not a proof for other tasks.
- **One result for the whole chain.** The round does not show which part causes a gain or a loss.
- **Times on a rented card are descriptive.** Do not compare them with times of the development server or of other rounds.
- **The smoke check can have no repair.** It then does not test the path from the endpoint to V3 and to the engine door. Validity check 6 tests this path after each block of runs.
- **Scope.** The numbers apply to this model file, this client, these limits and these 60 tasks. While parts are not built, the round makes no statement about ATLAS as a whole.

## Amendment before the first scored run

This is a copy of the [comment on issue #1770](https://github.com/inferstep/ATLAS/issues/1770#issuecomment-7960144268) of 2026-12-22, 17:08 UTC. The first scored run started at 17:09:35 UTC.

Amendment before the first scored run of the integrated round of the evidence chain, 2026-12-22. The registration is `docs/reports/4.0/integrated-round-evidence-chain.md`. No scored run exists at this time. This amendment changes no task, seed, run order, setting, rule, outcome or line of the calculation block.

The harness, the endpoint and V3 run from one clean checkout of the commit `44469154e3d5a8fe22162e15ac5c5785a9f478bc`. This commit does not change during the round, also when newer code merges. The program `atlas-endpoint` was built one time from this commit with Go 1.26.2. Its SHA-256 is `0ecb812b304b32e2ee17f0d77f05b01761cabe935414f8c6f74a99be47696583`. The arms `level1` and `chain` use this one file. The switches in `main.go` of this commit are equal to the arms table of the registration.

All 900 runs use one rented virtual machine of Vast.ai: instance 67347550, host id 120071, machine id 21018. It has one NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), a power limit of 180 W and the graphics driver 580.95.05. It runs Docker 29.0.3, the kernel 6.8.0-87 and Python 3.10.12. Its automatic updates are off. The IDs of the four images and the SHA-256 of the model file are equal to those of the registration.

The price is 0.2185 dollars for each hour. The rental started on 2026-12-22 at 15:33 UTC. The planned time is 87 hours, with the setup and the smoke check. This is 19.01 dollars, and the traffic adds less than 0.10 dollars. Before this rental, all rented machines together had used 26.60 dollars of their limit of 50 dollars.

The nine smoke runs needed 45 minutes, thus about 5 minutes for each run. The 900 runs then need about 75 hours, and the rented machine finishes about 79 hours after its start. On the development server, one booking of the card has at most 120 minutes, and a new triple needs 45 minutes that are left. The round would need about 55 bookings there, thus more than 100 hours of the card. The nightly build also uses this card each day, and a booking of another test holds it now. So the rented machine finishes earlier.

The machine answered the two proof requests of the check of a rented machine at 15:52 UTC. Two replies were compared with those of the development server, and none is different.

The smoke check passed at 16:46 UTC with nine runs of the seed 99: one short, one medium and one long task in each arm. The calculation block stopped with "No result: a run is missing, or the runs did not start in the registered order", as the registration demands. The log of `chain` has 34 added blocks and 5 completion notes, and V3 did 4 repair requests. The log of `level1` has no block, no repair and no note. V3 answered its health request and imported `tree_sitter` and `tree_sitter_python`. Nobody read a grade of these runs.

A new read-only scan ran after the smoke check, from 17:01 to 17:07 UTC. It read 323 `runs.jsonl` files with 7,351 rows: 185 files in folders and 138 files in archives. No row has a seed from 80 to 84. The number of unreadable `runs.jsonl` files is 0. The same three archive files as in the registration gave a read error.

The machine has the 60 tasks with no hidden test, no reference solution and no control. The SHA-256 of `suite.json` there is `42e0d9c265a2a09ea455642558eb08d6e7621a820ab71b8a7e9e3224728e4c6e`, and only the line `suite_sha256` of the block on that machine is different. The check on the machine tests nothing and packs each work folder. The development server grades these folders after the last run. A search found no token, key or secret in the files for the machine. The two keys of the endpoint were made there.

When the engine refuses a request because it is longer than the slot, this is not a fault of the machine. The run counts.

## Results

**Outcome of the primary comparison, `chain` against `level1`: No difference.**
Permitted sentence: "The round does not show that the chain delivers more than Level 1 or more than the bare engine."

**The round does not exclude a true gain of 3 points.** The registered [power table](#power) shows this limit.

| Measure | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| Delivered runs, of 300 | 190 | 198 | 201 |
| Delivered tasks, of 60 | 48 | 49 | 50 |
| GPU seconds of the runs | 72,740 | 67,864 | 73,171 |
| Delivered tasks for each GPU hour | 2.38 | 2.60 | 2.46 |

| Comparison | p, new arm above | p, new arm below | Mean difference of the task delivery rate | 95 % interval |
| --- | ---: | ---: | ---: | --- |
| `chain` against `level1` | 0.3800 | 0.7300 | +0.0100 | -0.0333 to +0.0500 |
| `chain` against `bare` | 0.1016 | 0.9375 | +0.0367 | -0.0133 to +0.0867 |

- All 900 runs are in the calculation, with five complete seeds. The home grading and the calculation ran on 2026-12-25.
- The compute guard is met. The GPU seconds for each 1,000 generated tokens of `chain` are 1.009 times those of `level1`.
- `chain` used 7.8 % more GPU seconds than `level1` for its 300 runs.
- The repair replaced 45 changes. After one of them, the hidden check failed although it passed before.

### Count before and after the round

The rows give the tasks with an undelivered run in which the chain would act. The rule asks for four or more tasks in the last row.

| The chain would add or start | Before: 216 stored runs of 36 tasks | After: 300 `level1` runs of 60 tasks |
| --- | ---: | ---: |
| a block | 16 | 33 |
| a repair start | 1 | 9 |
| a completion note | 12 | 26 |
| **one of the three** | 16 | 33 |

`TestWorkStateReplay` and `TestEvidenceChainReplay` made the count after the round from the `level1` runs. Both passed.

### Runs that are not delivered

These numbers are the sums of the rows and the columns of the class tables in the [full output](#full-output-of-the-calculation-block). They have no test and no outcome.

| Class | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| error | 6 | 0 | 1 |
| delivered | 190 | 198 | 201 |
| correct work that a limit ended | 0 | 0 | 0 |
| false claim | 80 | 84 | 76 |
| limit on wrong work | 24 | 18 | 22 |

### Consequence

The [table of the registration](#consequences) gives the consequence of No difference:

- The chain stays off, and it stays eligible for an integrated test. No default changes.
- A [search for the cause by loss class](evidence-chain-loss-classes.md) follows ([issue #1771](https://github.com/inferstep/ATLAS/issues/1771)). It first counts how often the model started a check.

Rule 2 of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) does not permit a removal here. The upper bounds of the intervals are not below the smallest useful gains.

An exploratory page [compares `level1` directly with `bare`](level-1-against-bare.md) on the stored runs, and it changes no outcome of this round.

### Checks by hand

| Check | Result |
| --- | --- |
| GPU hours of 95 or less | Passed. The machine ran for 68.6 hours, with the setup and the smoke check. The bookings of the card in this time have 65.6 hours |
| Cost of 20 dollars or less | Passed. The cost is 15.00 dollars |
| One program file for both endpoint processes | Passed in each of the 13 blocks of runs |
| Same environment, except `ATLAS_EVIDENCE_CHAIN`, `HOME`, the key file and the port | Passed in each block |
| Two engine slots and no steering vector | Passed in each block |
| The images and the model file of the registration | Passed in each block |
| The calculation block after each block of runs | Passed. It stopped 12 times with "The round is not complete" and "The checks of these runs passed." After the last block, the round was complete, so this check did not run |
| At most one seed in a block of runs | Not met in four of the 13 blocks. See the text after this table |
| No early grade | Passed. Nobody read a grade or opened `harness.log` before the last run |
| The home grading | Passed. All 900 rows have the final grade and the SHA-256 of the registered suite |

**One rule was not followed.** The [fixed settings](#fixed-settings) say: "A block of runs has at most one seed." Blocks 3, 5, 8 and 10 each have runs of two seeds.
The program that started the runs ended a block for the time only, not at a change of the seed.

| Block | Runs of the first seed | Runs of the second seed |
| --- | --- | --- |
| 3 | 30 of seed 80 | 57 of seed 81 |
| 5 | 63 of seed 81 | 33 of seed 82 |
| 8 | 12 of seed 82 | 72 of seed 83 |
| 10 | 42 of seed 83 | 45 of seed 84 |

The rule keeps one V3 capture file under its limit of 64 MiB. The largest capture file of the round has 74,628 bytes.
The 900 runs kept their registered order. The calculation reads all the capture files together and does not use the blocks, so the outcome does not change.

The first scored run started on 2026-12-22 at 17:09:35 UTC. The last one started on 2026-12-25 at 11:47:31 UTC.
The rented machine ended on 2026-12-25 at 12:10 UTC.

### Repeated runs and client exits

**No run was repeated, and no attempt was moved.** So there is no reason to list.

In seven runs, the client ended with the exit code 1 after replies of the model. By the [fault rules](#faults), these runs count, and they are not delivered.

| Reason of the client | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| Three cut replies in sequence | 4 | 0 | 0 |
| The summary of the session reached the output limit | 1 | 0 | 1 |
| The summary did not have the form that the client needs, after the engine refused a request longer than the slot | 1 | 0 | 0 |

### Parts on, off and not built in the round

The round used the commit of the [amendment](#amendment-before-the-first-scored-run). The table of [the registration](#parts-that-are-on-off-and-not-built) names all parts, and no part changed during the round.

- On in `level1` and `chain`: the form checks, masking, the return of cut reasoning, the agent slot, the session slots, and the parts with no switch.
- On in `chain` only: the work state block, the completion note, and the V3 stages PR-CoT repair and Refinement Loop with their four helper parts.
- Off in each arm: the loop checks, the candidate step with its V3 stages, the checked facts, the connection of the score, the steering vector and the save of the engine requests.
- Not built at that commit: for example the ledger, the obligations, the compiled prompt, the text gates, the short tool view and the session index.

The [pipeline inventory](pipeline-inventory.md) gives the state of each part on `dev` now. It changed after this commit. The round tested no part that came later.

### Limits of the result

- The [limits of the registration](#limits) apply. The tasks are development tasks, and the chain has one result for all its parts.
- The round does not show which part helps or harms, and it does not show why the difference is small.
- While parts are not built, the round makes no statement about ATLAS as a whole.

### Full output of the calculation block

The block of this page ran one time after the grading, in the client image, on the processor and with no network.
This is its output, unchanged. Its SHA-256 is `857eba302f6a513e52a5cc0f2135a017fcd4df7916d66fb4b4c11afc62a92005`.

```text
Validity checks: passed. Complete seeds: 5 of 5.

### Count after the round

| The chain would add or start | Runs | Undelivered runs | Tasks with such an undelivered run |
| --- | ---: | ---: | ---: |
| a block | 298 | 101 | 33 |
| a repair start | 31 | 12 | 9 |
| a completion note | 238 | 74 | 26 |
| **one of the three** | 298 | 101 | 33 |

Tasks in which the chain acted in the chain arm: 60

### Arms, all: 60 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 300 | 300 | 300 |
| Delivered runs | 190 | 198 | 201 |
| Delivered tasks | 48 | 49 | 50 |
| GPU seconds | 72740.14 | 67864.206 | 73171.193 |
| Generated tokens | 3208308 | 2900197 | 3098376 |
| Prompt tokens | 65565029 | 66254162 | 67803197 |
| Model calls | 6854 | 6814 | 7083 |
| Wall seconds | 78024.9 | 73986.7 | 79334.1 |
| Median turn (s) | 4.373 | 4.441 | 4.772 |
| GPU s / 1,000 generated tokens | 22.67243 | 23.399861 | 23.615982 |
| Delivered runs / GPU hour | 9.403336 | 10.503328 | 9.889138 |
| Delivered tasks / GPU hour | 2.37558 | 2.599308 | 2.459984 |

### Arms, short: 8 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 40 | 40 | 40 |
| Delivered runs | 38 | 38 | 39 |
| Delivered tasks | 8 | 8 | 8 |
| GPU seconds | 6025.525 | 5850.603 | 6302.268 |
| Generated tokens | 277914 | 266914 | 284225 |
| Prompt tokens | 1840839 | 1970657 | 1725584 |
| Model calls | 267 | 285 | 302 |
| Wall seconds | 6280.3 | 6154.4 | 6585.1 |
| Median turn (s) | 11.377 | 10.49 | 10.361 |
| GPU s / 1,000 generated tokens | 21.681258 | 21.919431 | 22.173517 |
| Delivered runs / GPU hour | 22.703416 | 23.382205 | 22.277694 |
| Delivered tasks / GPU hour | 4.779667 | 4.92257 | 4.569783 |

### Arms, medium: 21 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 105 | 105 | 105 |
| Delivered runs | 70 | 74 | 75 |
| Delivered tasks | 17 | 19 | 19 |
| GPU seconds | 22212.977 | 20283.154 | 21829.858 |
| Generated tokens | 977225 | 865719 | 928052 |
| Prompt tokens | 18726103 | 17765688 | 18143798 |
| Model calls | 2006 | 1901 | 1926 |
| Wall seconds | 23678 | 21896.2 | 23480.3 |
| Median turn (s) | 4.198 | 4.501 | 4.73 |
| GPU s / 1,000 generated tokens | 22.730668 | 23.429258 | 23.522236 |
| Delivered runs / GPU hour | 11.34472 | 13.134052 | 12.368381 |
| Delivered tasks / GPU hour | 2.755146 | 3.372257 | 3.133323 |

### Arms, long: 31 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 155 | 155 | 155 |
| Delivered runs | 82 | 86 | 87 |
| Delivered tasks | 23 | 22 | 23 |
| GPU seconds | 44501.638 | 41730.449 | 45039.067 |
| Generated tokens | 1953169 | 1767564 | 1886099 |
| Prompt tokens | 44998087 | 46517817 | 47933815 |
| Model calls | 4581 | 4628 | 4855 |
| Wall seconds | 48066.6 | 45936.1 | 49268.7 |
| Median turn (s) | 4.254 | 4.283 | 4.616 |
| GPU s / 1,000 generated tokens | 22.784325 | 23.609017 | 23.879482 |
| Delivered runs / GPU hour | 6.633464 | 7.419043 | 6.953963 |
| Delivered tasks / GPU hour | 1.860606 | 1.897895 | 1.838404 |

### Arms, session scripts: 18 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 90 | 90 | 90 |
| Delivered runs | 39 | 40 | 43 |
| Delivered tasks | 12 | 10 | 11 |
| GPU seconds | 31032.23 | 29609.193 | 31961.176 |
| Generated tokens | 1366602 | 1251765 | 1341851 |
| Prompt tokens | 30826285 | 32693872 | 33453678 |
| Model calls | 3081 | 3188 | 3361 |
| Wall seconds | 33544.4 | 32598.3 | 34956.1 |
| Median turn (s) | 4.501 | 4.519 | 4.834 |
| GPU s / 1,000 generated tokens | 22.707584 | 23.653955 | 23.818722 |
| Delivered runs / GPU hour | 4.524328 | 4.863354 | 4.843376 |
| Delivered tasks / GPU hour | 1.392101 | 1.215839 | 1.239003 |

### Arms, with a meaningful starting test: 30 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 150 | 150 | 150 |
| Delivered runs | 86 | 89 | 87 |
| Delivered tasks | 22 | 23 | 23 |
| GPU seconds | 37501.02 | 34241.711 | 36532.106 |
| Generated tokens | 1638019 | 1452519 | 1535240 |
| Prompt tokens | 39707781 | 39799999 | 40167638 |
| Model calls | 4117 | 4068 | 4150 |
| Wall seconds | 40700.2 | 37919.9 | 40181 |
| Median turn (s) | 3.986 | 4.068 | 4.293 |
| GPU s / 1,000 generated tokens | 22.89413 | 23.574019 | 23.795697 |
| Delivered runs / GPU hour | 8.255775 | 9.357009 | 8.573281 |
| Delivered tasks / GPU hour | 2.111943 | 2.418103 | 2.2665 |

### Arms, the other tasks: 30 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 150 | 150 | 150 |
| Delivered runs | 104 | 109 | 114 |
| Delivered tasks | 26 | 26 | 27 |
| GPU seconds | 35239.12 | 33622.495 | 36639.087 |
| Generated tokens | 1570289 | 1447678 | 1563136 |
| Prompt tokens | 25857248 | 26454163 | 27635559 |
| Model calls | 2737 | 2746 | 2933 |
| Wall seconds | 37324.7 | 36066.8 | 39153.1 |
| Median turn (s) | 5.188 | 5.46 | 5.811 |
| GPU s / 1,000 generated tokens | 22.441168 | 23.22512 | 23.439475 |
| Delivered runs / GPU hour | 10.624556 | 11.670758 | 11.201152 |
| Delivered tasks / GPU hour | 2.656139 | 2.783851 | 2.652905 |

### Arms, older tasks: 36 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 180 | 180 | 180 |
| Delivered runs | 125 | 130 | 137 |
| Delivered tasks | 32 | 32 | 33 |
| GPU seconds | 47088.85 | 44558.295 | 47105.636 |
| Generated tokens | 2103919 | 1922092 | 2018646 |
| Prompt tokens | 34511806 | 36245330 | 36280411 |
| Model calls | 3609 | 3708 | 3834 |
| Wall seconds | 49897.4 | 47901.9 | 50439.9 |
| Median turn (s) | 5.166 | 5.203 | 5.692 |
| GPU s / 1,000 generated tokens | 22.381494 | 23.182186 | 23.335263 |
| Delivered runs / GPU hour | 9.556402 | 10.503095 | 10.470085 |
| Delivered tasks / GPU hour | 2.446439 | 2.585377 | 2.521991 |

### Arms, new tasks: 24 tasks

| Measure | bare | level1 | chain |
| --- | --- | --- | --- |
| Runs | 120 | 120 | 120 |
| Delivered runs | 65 | 68 | 64 |
| Delivered tasks | 16 | 17 | 17 |
| GPU seconds | 25651.29 | 23305.911 | 26065.557 |
| Generated tokens | 1104389 | 978105 | 1079730 |
| Prompt tokens | 31053223 | 30008832 | 31522786 |
| Model calls | 3245 | 3106 | 3249 |
| Wall seconds | 28127.5 | 26084.8 | 28894.2 |
| Median turn (s) | 3.728 | 3.914 | 4.114 |
| GPU s / 1,000 generated tokens | 23.22668 | 23.827617 | 24.14081 |
| Delivered runs / GPU hour | 9.122348 | 10.503773 | 8.839251 |
| Delivered tasks / GPU hour | 2.245501 | 2.625943 | 2.347926 |

### chain against level1

Pairs: 300. Delivered in both: 184. In no arm: 85.
Recovered, delivered in chain only: 17. Harmed, delivered in level1 only: 14.
Tasks with more delivered runs: [3, 11, 13, 18, 19, 21, 25, 26, 31, 33, 34, 39, 44]
Tasks with fewer delivered runs: [2, 14, 24, 32, 37, 41, 48, 58]

| Class in level1 (rows), in chain (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 0 | 0 | 0 | 0 |
| delivered | 1 | 184 | 0 | 10 | 3 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 9 | 0 | 64 | 11 |
| limit on wrong work | 0 | 8 | 0 | 2 | 8 |

p, chain above level1: 0.3800. p, chain below level1: 0.7300.
Mean difference of the task delivery rate: +0.0100, 95 % interval -0.0333 to +0.0500
Relative change of delivered runs for each GPU hour: -0.0585, 95 % interval -0.1371 to +0.0236
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False

### chain against bare

Pairs: 300. Delivered in both: 168. In no arm: 77.
Recovered, delivered in chain only: 33. Harmed, delivered in bare only: 22.
Tasks with more delivered runs: [1, 3, 9, 11, 13, 18, 20, 22, 24, 26, 31, 33, 35, 38, 40, 44, 58]
Tasks with fewer delivered runs: [2, 14, 19, 23, 32, 36, 37, 48, 49, 51]

| Class in bare (rows), in chain (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 3 | 0 | 1 | 2 |
| delivered | 1 | 168 | 0 | 15 | 6 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 16 | 0 | 57 | 7 |
| limit on wrong work | 0 | 14 | 0 | 3 | 7 |

p, chain above bare: 0.1016. p, chain below bare: 0.9375.
Mean difference of the task delivery rate: +0.0367, 95 % interval -0.0133 to +0.0867
Relative change of delivered runs for each GPU hour: +0.0517, 95 % interval -0.0530 to +0.1758
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False

### level1 against bare

Pairs: 300. Delivered in both: 169. In no arm: 81.
Recovered, delivered in level1 only: 29. Harmed, delivered in bare only: 21.
Tasks with more delivered runs: [1, 9, 11, 18, 20, 22, 24, 26, 32, 33, 35, 38, 40, 41, 44, 58]
Tasks with fewer delivered runs: [3, 19, 21, 23, 25, 34, 36, 39, 49, 51]

| Class in bare (rows), in level1 (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 3 | 0 | 1 | 2 |
| delivered | 0 | 169 | 0 | 14 | 7 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 14 | 0 | 61 | 5 |
| limit on wrong work | 0 | 12 | 0 | 8 | 4 |

This comparison of level1 with bare is descriptive only.

### Numbers (a) to (h)

bare
  runs: 300
  (a) runs with a meaningful result before the first claim: 162
  (b) test results: 655
  (b) test results with no collected test: 185
  test results with no class, not meaningful: 24
  (c) generated tokens of the model calls that start a test: 71715
  (d) prompt tokens that the engine read: 4417702
  (d) of these, in calls with no tools, for example for a title: 0
  (g) runs not delivered: 110
  (g) turns with a failed check in these runs: 13
  (h) delivered runs with a completion note: 0
  (h) of these, the last note says that no test was recognized: 0
  (c) generated tokens of the repairs: missing
  (c) repairs whose generated tokens are not known: missing
  (f) repairs that replaced a change: missing
  (f) of these, the hidden check passed before and failed after: missing
  (f) of these, a hidden check is not known: missing

level1
  runs: 300
  (a) runs with a meaningful result before the first claim: 161
  (b) test results: 677
  (b) test results with no collected test: 181
  test results with no class, not meaningful: 17
  (c) generated tokens of the model calls that start a test: 86126
  (d) prompt tokens that the engine read: 7631102
  (d) of these, in calls with no tools, for example for a title: 174746
  (g) runs not delivered: 102
  (g) turns with a failed check in these runs: 18
  (h) delivered runs with a completion note: 0
  (h) of these, the last note says that no test was recognized: 0
  (c) generated tokens of the repairs: 0
  (c) repairs whose generated tokens are not known: 0
  (f) repairs that replaced a change: 0
  (f) of these, the hidden check passed before and failed after: 0
  (f) of these, a hidden check is not known: 0
  log lines of a request that is in no run: 0

chain
  runs: 300
  (a) runs with a meaningful result before the first claim: 164
  (b) test results: 694
  (b) test results with no collected test: 157
  test results with no class, not meaningful: 106
  (c) generated tokens of the model calls that start a test: 75144
  (d) prompt tokens that the engine read: 9823527
  (d) of these, in calls with no tools, for example for a title: 174746
  (g) runs not delivered: 99
  (g) turns with a failed check in these runs: 26
  (h) delivered runs with a completion note: 165
  (h) of these, the last note says that no test was recognized: 46
  (c) generated tokens of the repairs: 157441
  (c) repairs whose generated tokens are not known: 0
  (f) repairs that replaced a change: 45
  (f) of these, the hidden check passed before and failed after: 1
  (f) of these, a hidden check is not known: 0
  log lines of a request that is in no run: 0
pairs of level1 and chain
  (e) pairs: 300
  (e) harmed pairs: delivered in the base arm only: 14
  (e) of these, with a block or a repair in the log: 14
  (e) opposite pairs: delivered in the chain arm only: 17
pairs of bare and chain
  (e) pairs: 300
  (e) harmed pairs: delivered in the base arm only: 22
  (e) of these, with a block or a repair in the log: 22
  (e) opposite pairs: delivered in the chain arm only: 33

### Outcome

GPU seconds for each 1,000 generated tokens, chain divided by level1: 1.009. Equal compute: True. Guard met: True.
Outcome, chain against level1: No difference
Permitted sentence: The round does not show that the chain delivers more than Level 1 or more than the bare engine.
```
