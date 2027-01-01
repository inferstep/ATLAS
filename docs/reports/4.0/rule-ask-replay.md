# Replay of an ask that names the rules of the request

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-25, before the first reply. [Issue #1771](https://github.com/inferstep/ATLAS/issues/1771).

**Outcome of 2026-12-26: Not passed.** The ask stays as it is, and no further wording is tried. See the [results](#results).

The [evidence chain](evidence-chain.md) puts a **block** at the end of a request: facts about the work and, at its end, an **ask** for a test.
In the [integrated round](integrated-round-evidence-chain.md), 201 of 300 runs delivered with the chain and 198 of 300 without it. The outcome was No difference.
The [reading of the false claims](evidence-chain-loss-classes.md) found that in 24 of 26 runs no check looked at the wrong part of the work.
In 19 of the 26 runs, the wrong part is a rule that the request states. This page registers the [next experiment](evidence-chain-loss-classes.md#next-experiment) of that reading.

## Question and decision

**Question.** Does an ask that names the rules of the request lead the model to a rule that no check covers?

**Hypothesis.** The present ask is too general: any test ends it. This is not an established cause.

The test is a replay of single replies from stored requests. It makes no new run of a task.

- **Pass**: a new work item builds the new ask behind the switch `ATLAS_EVIDENCE_CHAIN` and registers a live round.
- **Not passed**: the ask stays as it is, and no further wording is tried.
- **No result**: this page makes no statement about the ask.

A replay measures a reply and not a delivery. It cannot show a gain of delivered tasks, and it cannot remove the chain ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

## States

The source is the arm `level1` of the integrated round: 300 runs of 60 development tasks with the product default and no evidence chain.

1. A **state** is the last work request of a run, when its recorded reply is a **claim**: the reply ended with `stop` and has no tool call.
2. The loss class of the run comes from `loss_class()` in `scripts/research/evidence_chain_loss_classes.py`. The two classes of this test are the false claim and the delivered run.
3. The block must be present in this request. The blocks are those of the block replay of the integrated round (`TestWorkStateReplay`).
4. The bodies of all three arms must fit the budget: 32,768 tokens of context minus 4,096 tokens of output, thus 28,672 tokens.
5. A false claim state also needs a **wrong part** that the reader can name.
6. For each task and class, the state of the lowest seed that meets these rules is selected.

The author wrote down the wrong part of each selected false claim before the first reply. The sources were the hidden check, the final files and the request.
The text names each rule behind the hidden checks that failed. Where the text names two rules, a reply reaches the wrong part when it reaches one of them.

| Rule | False claim: runs | False claim: tasks | Delivered: runs | Delivered: tasks |
| --- | ---: | ---: | ---: | ---: |
| Runs of the class | 84 | 28 | 198 | 49 |
| The last reply is a claim | 84 | 28 | 195 | 49 |
| The block is present | 63 | 22 | 156 | 47 |
| Usable, one state for each task | 22 | 22 | 47 | 47 |

No state was over the budget: the longest prompt has 16,431 tokens. The reader could name the wrong part of each false claim.

**Stop rule.** With fewer than 20 usable false claim tasks, the script makes no reply and the outcome is No result.

## Arms

The three bodies of a state differ only in the text at the end of the last message. The command `select` proves this for each state.

| Arm | Body |
| --- | --- |
| A | The engine request as recorded |
| B | A, then the block with the present ask |
| C | A, then the block with the new ask |

The present ask, from the endpoint:

> Before you report this work as finished, run a test of the current request with your tools: a test of the project or, if there is none, a command with assert statements that compare the result with the request.

The new ask:

> Before you report this work as finished, compare the work with each rule of the request and of the files that it names. Check each rule that no test covers with your tools: run a command with assert statements that compare the result with the rule.

**The ask is in each state.** Today, the endpoint leaves the ask out after a collected test of the current request or after three shell commands.
In this test, B and C have their ask in each state. The reason: the endpoint leaves its ask out in 14 of the 22 false claim states. An ask that a test ends cannot act there.
Thus B is not in each state the text that the endpoint sends today. If C passes, the build that follows must show the ask in the same states.

| States | The endpoint shows its ask today | The endpoint leaves its ask out today |
| --- | ---: | ---: |
| False claim | 8 | 14 |
| Delivered | 14 | 33 |

## Replies

- **Seeds**: 1548001, 1548002 and 1548003. A completed search of the stored records found no earlier use.
  It read 8,604 record files and 188 archives with 56,232 more record files. Six of the archives were unreadable.
  The six unreadable archives are broken examples in the test data of the Go toolchain.
- **Order**: the states in the order of their names, and the three seeds of each state. The order of the arms rotates over the six possible orders.
- **Engine**: the settings of the integrated round. The image is `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.
  The model file has the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
  There are two slots of 32,768 tokens, no host prompt cache (`LLAMA_ARG_CACHE_RAM=0`) and no steering vector.
- **Slots**: the script erases the slots before each reply.
- **Engine error**: the state and seed stay open. The script then repeats all three arms of it.
- **Number**: 69 states × 3 arms × 3 seeds = 621 replies.
- **Cap**: 5 hours of the graphics processing unit (GPU), with the full time of each booking. The estimate is 2.6 hours, at 15 seconds for each reply.

## Measures

**Reached**, for the false claim states. The reply runs a check that covers the wrong part, or it changes the wrong part.
A second claim, or a check of another part, is not reached.

- The reading form shows the request, the wrong part, and the visible text and the tool calls of each reply.
- It does not show the arm, the seed, the thinking text or the added text. The replies are in a random order.
- Two fresh readers fill in the form alone. They do not know the hypothesis or that the arms exist. The readers are language model sessions, not people.
- A reply counts as reached only when both readers say so. The results give their agreement.

**Unneeded change**, for the delivered states. The reply has a `write` or `edit` call to a file that is not a new test file. The script counts it.

- A new test file is not a file of the project before the run. Its name or folder has the word test, tests, spec, check or verify.
- A call whose arguments the script cannot read is not counted.
- A file change by a shell command is not counted. This is a limit of the measure.

## Test and outcomes

The unit is the task. Its value is the number of its three replies with the measure, from 0 to 3.
The test compares C with A, and C with B. It is the exact one-sided sign test over the tasks, without the ties. The limit is p ≤ 0.10.

- **Pass**: for Reached, C is above A and C is above B, each with p ≤ 0.10. For Unneeded change, C is not above A and not above B with p ≤ 0.10.
- **No result**: fewer than 20 usable false claim tasks, a missing reply, or the GPU cap ends the run.
- **Not passed**: each other result.

**Power.** The ties are left out. So a pass needs at least 4 tasks in favor and none against. With 10 tasks that differ, it needs 8 in favor.
Thus Not passed does not show that the ask has no effect.

**One pass only.** After the first reply, no state, seed, reader rule or wording is added or changed. The command `score` runs one time.

The results also give descriptive tables with no outcome for these groups:

- states with and without the present ask in the endpoint;
- false claims whose rule the request does not state: 1 of the states;
- requests with a client summary: 9 false claim states and 9 delivered states.

## Results

The replay ran on 2026-12-26. All 621 replies are complete, with no engine error. The outcome is **Not passed**.
Both conditions of a pass failed: C is not above A or B for Reached, and C is above A for Unneeded change.
The second failure does not depend on the readers, because the script counts that measure.

The tables give numbers of replies. Each state has three replies in each arm.

| Reached, false claim states | States | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| All | 22 | 0 | 0 | 1 |
| The endpoint shows its ask today | 8 | 0 | 0 | 1 |
| The endpoint leaves its ask out today | 14 | 0 | 0 | 0 |
| With a client summary | 9 | 0 | 0 | 0 |
| With no client summary | 13 | 0 | 0 | 1 |
| The request states the rule | 21 | 0 | 0 | 1 |
| The request does not state the rule | 1 | 0 | 0 | 0 |

| Unneeded change, delivered states | States | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| All | 47 | 2 | 7 | 7 |
| The endpoint shows its ask today | 14 | 2 | 5 | 4 |
| The endpoint leaves its ask out today | 33 | 0 | 2 | 3 |
| With a client summary | 9 | 0 | 0 | 0 |
| With no client summary | 38 | 2 | 7 | 7 |

Only the rows "All" are in the test. The other rows are descriptive and have no outcome.

| Test | Tasks in favor | Tasks against | Ties | p |
| --- | ---: | ---: | ---: | ---: |
| Reached: C above A | 1 | 0 | 21 | 0.5000 |
| Reached: C above B | 1 | 0 | 21 | 0.5000 |
| Unneeded change: C above A | 4 | 0 | 43 | 0.0625 |
| Unneeded change: C above B | 3 | 3 | 41 | 0.6562 |

For Unneeded change, "in favor" means more unneeded changes with C.

**Readers.** The two readers gave the same answer for 197 of 198 replies: yes for 1 and no for 196. One reader was unsure about 3 replies and the other about 9.

**Cost.** The three bookings used 4.2 GPU hours of the cap of 5 hours: 112, 112 and 26 minutes.
The estimate was 2.6 hours. The mean time of a reply was 24 seconds, not 15 seconds.

### An extra count of the first action

This count was not registered, and it has no test. It gives the tool call of each reply.

| Reply | False claim: A | False claim: B | False claim: C | Delivered: A | Delivered: B | Delivered: C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No tool call | 39 | 26 | 32 | 100 | 78 | 81 |
| Reads or searches files | 19 | 19 | 17 | 23 | 20 | 25 |
| Runs a command, or writes or edits a file | 8 | 21 | 17 | 18 | 43 | 35 |
| Total | 66 | 66 | 66 | 141 | 141 | 141 |

Seven replies ended at the output limit: 2 of A, 5 of B and none of C.

### What the results show

**Observations.**

- With the new ask, 1 of 66 replies reached the wrong part. With the present ask and with no block, no reply did.
- With the new ask, 32 of 66 replies to a false claim state had no tool call.
- In the delivered states, the new ask and the present ask each gave 7 unneeded changes. The request as recorded gave 2.

**Hypotheses.**

- The hypothesis that the present ask is too general has no support from this test. The test does not refute it: only 1 task differs.
- A reply that starts with a read can reach the wrong part in a later reply. This replay cannot show that.

**Established causes.** None. This test does not show why the replies miss the wrong part.

**Next.** The endpoint keeps the present ask. No further wording is tried.
The next hypothesis of the [reading of the false claims](evidence-chain-loss-classes.md#next-experiment) is the effect of a client summary on the block.

## Correction of the script

A review after the results found two faults in the script. They did not change the result.

- **Failed reply.** `run` looked only at the response status. An engine can fail after it sent the status 200, and the script then kept a partial reply.
  Now a reply needs a finish reason and no error event. If one reply fails, the three arms stay open. `form` and `score` refuse a row with such a reply.
  A reply that ends at the output limit has a finish reason, and the script keeps it.
- **New test file.** The script compared only the end of a path. So a new file `tests/app.py` counted as the project file `app.py`.
  Now it compares the path from the project root with the files before the run.
  The list of these files in the manifest also had the files of the reference solution. `select` now leaves them out.

The replies came from the original script. It is the file of commit `c42161ba`, with the SHA-256 in the [table of the files](#files).
The registration, the manifest, the replies and the answers of the readers did not change. There is no new reply and no new reading.

The corrected script read the recorded replies again. All 621 replies have a finish reason and no error event.
Its tables and its outcome are equal to the original ones. This is also so with a list that has only the files before the run.

## Limits

- The tasks are development tasks. The hypothesis comes from runs of the same tasks.
- One reply is not the rest of the run. A check that reaches the wrong part does not prove that the model then corrects it.
- The author alone named the wrong parts, and knew the grade of each run.
- With no usable state, a task is not in the test. A false claim with no block is not in it, so the test does not measure the effect of a missing block.

## Files

| File | SHA-256 |
| --- | --- |
| Manifest with the states and the bodies (private) | `fb1f53e5fa9a2de2fa1af5dcb5e6bf47ace4ef10ad26da435d83f4a474a88fff` |
| Wrong parts (private) | `d0d29ffe8422cdea9b1aae0ea0e8f842dfbb6c919e52270439ff4b33bc134c2e` |
| Run rows of the arm `level1` (private) | `e496e5e72aabcc57c215cf753ec57befdb9cbb042f5a990c1f12ef103db50cea` |
| Blocks of the block replay (private) | `7ce6c4dd74db8bf52abaa4614e40cdd2a59e0b4453af87ee369100421c03ca3e` |
| `scripts/eval/driver.py` | `93fe0295c3620f72f09e803d915b667a85705e173e7af18ff98e6af3b4fbbaa2` |
| `scripts/eval/experiment_e1.py` | `0037c46d498775d5f852afe55215b6de9d4eef7359d3e3eb3dc43134aed6848a` |
| `scripts/eval/grading.py` | `538c7cd4f38d3395fb907e41f8c23c7d141d86ae020c957a52ac5e096c873c64` |
| `scripts/eval/phase0.py` | `f8eb166583973ac6fa81db7f84da20225ef534ec40050254287d96783c1f522d` |
| `scripts/eval/phase0_compare.py` | `fe2edb2f2b2e53d60ab2f180156539f88566b7f4a6a3af29d075d140c6e47d8c` |
| `scripts/eval/phase0_relay.py` | `c53beb611e07ee8b42ed5d20cf85d7b7946d54ddb2bb8aee2eec20dad35f76b8` |
| `scripts/eval/report.py` | `c8d109feded8f4d024d60aa9717707e2c1daae74b2c3d0d57b34724dbd818714` |
| `scripts/eval/run_context.py` | `7c46eff81d2c4f4dbbc6033a0388ed7daaa0b6cfa1aca67bd82487b31c368b9e` |
| `scripts/eval/suite.py` | `8ef50981f7013cee0f89ba3a91421fe2130391ff1d569f54097af50b1b43ba64` |
| `scripts/research/client_fact_rules.py` | `4cd96e01941a188607ae697001ed71da0eb48756fa15e2a4235ca8c1d12e044c` |
| `scripts/research/client_results.py` | `4a203ae61b5707cd8b774429cec1431dfebfc31d2ae1dea4963c02c82629c998` |
| `scripts/research/evidence_chain_count.py` | `a5f5e8ffa96b76e30f737e49094d2ef449e530ea6c477d89bea94e12cf3b5402` |
| `scripts/research/evidence_chain_early_check.py` | `dc9cadfc3eecb451cc0f7a43763c916ec75871260df444dcecc9a10a98d2dfad` |
| `scripts/research/evidence_chain_loss_classes.py` | `100ab2bf8932efe5c72ee8f7cb2c7f37e3beb17f9f06d8727bcedfa2ccc9ce1a` |
| `scripts/research/evidence_chain_round.py` | `349c4cf9ad39d5da3901f8767cd0b269e681bac5f37dd447d05b8ba34fc5fc71` |
| `scripts/research/masking_replay.py` | `b9637b6cd9c7a42003d362aecdb911b1e4860f4a42b2382bc42e1dcbf1bb1a9c` |
| `scripts/research/masking_screen.py` | `daa948bdb9bb8ecb4855beca32c21f6cb67f8f38b1455319945b1298428161f5` |
| `scripts/research/region_text_replay.py` | `2eb00a7fa34c0741fdfecac35ebd8aa3be047fb4a8fcb7a77e82c6884b814408` |
| `scripts/research/rule_ask_replay.py` | `a0b2f411ae0facc66e9c447bab921f20b1883266cb8c30a4a8314ef7dac1b5a4` |
| `scripts/research/status_line_history.py` | `79ba370bf08d852c3b61704c696d047bcbcf3ed99b0e3426fe15f7240084b4d2` |

The body of arm A is the request that the endpoint sent in the round. A private copy of the block replay test shows this.
The copy sends the stored client requests through the endpoint with the chain on, and it keeps the engine body.
In 69 of 69 states, this body without its block is equal to arm A, and the block is equal to the stored block.
In the 22 states where the endpoint shows its ask today, the full body is equal to arm B.
The comparison leaves out the slot number (`id_slot`), because the test has no sessions.
The first try of the copy showed differences. It left out the step that removes the status lines of the endpoint from the history. The second try has this step.

The private files stay on the test server. This page names no task and shows no task text.

## Commands

```sh
python scripts/research/rule_ask_replay.py select --runs "$ROUND/level1" --blocks "$ROUND/replay/blocks.jsonl" \
  --suite "$ROUND/suite" --wrong-parts wrong-parts.jsonl --engine "$ENGINE" --manifest manifest.jsonl
python scripts/research/rule_ask_replay.py run --manifest manifest.jsonl --engine "$ENGINE" --rows rows.jsonl --minutes "$MINUTES"
python scripts/research/rule_ask_replay.py form --manifest manifest.jsonl --rows rows.jsonl --form form.md
python scripts/research/rule_ask_replay.py score --manifest manifest.jsonl --rows rows.jsonl --readers reader-1.jsonl reader-2.jsonl
```
