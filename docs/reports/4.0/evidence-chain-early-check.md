# The harm replay and the early check of the evidence chain

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

[Issue #1769](https://github.com/inferstep/ATLAS/issues/1769), part 2. The [design](evidence-chain.md) defines each term and each rule.

The endpoint can add a **work state block** to the last message of an engine request. The switch `EvidenceChain` controls it, and it is off.
This page asks two questions about the block:

1. Does the block say only true things, and does it keep the token budget? The harm replay answers this on stored requests.
2. With the block, does the model run a test after its last change? The early check answers this with 16 or 32 live runs.

**The result is "not reached".** The harm replay has no stop, but [the first check](#the-first-check) and [the second check](#the-second-check) fail.
This result does not stop part 3, the repair. [The note of 2026-12-22](#note-of-2026-12-22) gives the reason.

**The early check is no measurement of a gain.** Nobody read a grade for this page, and it gives no scored result.

## The test-command rule in Go

`shellcmd.TestSign` is the port of `test_sign` in `scripts/research/client_fact_rules.py`. The two rules read the same 2,323 shell rows of private records.

| Commands of the rows | Rows | Equal sign | Rows with a test sign |
| --- | ---: | ---: | ---: |
| As the client recorded them | 2,323 | 2,323 | 36 |
| With the variables before a program name removed | 2,323 | 2,323 | 36 |

`shellcmd.LastCommand` also gives the same last command as `evidence_chain_count.py` on all 2,323 rows.

`TestFrozenRule` does the comparison. `ANSWERS` is a private file with one JSON line for each row: the command, the result and the answers of the frozen rule.

```sh
cd services/proxy
ATLAS_FROZEN_RULE_ANSWERS="$ANSWERS" go test ./internal/shellcmd -run TestFrozenRule -v
```

## The harm replay

`TestWorkStateReplay` sends each stored client request through the route of the endpoint. The switches are those of the product, with `EvidenceChain` on.
The test answers each model call itself, so no model runs. The registered engine image counts the tokens on the processor.
The output limit is 4,096 tokens and the context limit is 32,768 tokens, also for the runs that were recorded with an output limit of 12,288 tokens.

```sh
cd services/proxy
ATLAS_WORK_STATE_REPLAY_RUNS="$RUNS" ATLAS_WORK_STATE_REPLAY_ENGINE="$ENGINE" ATLAS_WORK_STATE_REPLAY_BLOCKS="$BLOCKS" \
  go test ./internal/endpoint -run TestWorkStateReplay -v -timeout 100m
```

| Count | 216 runs | 48 bare runs |
| --- | ---: | ---: |
| Requests read | 4,321 | 1,260 |
| Requests with a block | 2,034 | 635 |
| Blocks in a turn with no file change | 0 | 0 |
| Requests sent with a block over the budget | 0 | 0 |
| Blocks left out for the budget | 0 | 0 |
| Blocks with a forbidden word | 0 | 0 |
| Added characters, first wording | 461,433 | 161,505 |
| Added characters, second wording | 629,342 | 215,769 |

The replay ran two times: with the first wording, and again with the second wording that [the second check](#the-second-check) uses.
All other counts are equal in the two replays. No replay had a stop, so no cause needed a repair. The second replay is the final one.

**The reading of 100 blocks.** The sample is the first 100 blocks of the 216 runs, in the order of the SHA-256 of `1329:<run>:<request number>`.
Four readers, each a model session with 25 blocks, compared each block with the messages of its turn.
They had the meaning of each line in words. They did not see the code of the rule.
The blocks had the first wording. The blocks of the two replays differ only in the sentence that asks for a test.

| Result | Blocks |
| --- | ---: |
| No wrong statement and no doubt | 96 |
| A doubt, but no wrong statement | 4 |
| A wrong statement | 0 |

- Two doubts: the block names a changed file that a later shell command removed. The block lists only edits and writes of the client tools.
- Two doubts: the block says "none recognized", but a command after the last change did check the work without an assert. The frozen rule does not count such a command.

The sample has no block with a hidden exit status, and none with more than 10 files. Only the Go tests check these two lines.
The blocks are not 100 independent cases, because some are from the same turn.

## The rules of the early check

These rules are fixed before the first run.

- **Tasks:** the 36 tasks that `phase0-development-split-v4` took from the split before it. The suite at that tag, without its 24 new tasks, holds the same 36 names. No run uses one of the 24 new tasks.
- **Draw:** sort the 36 names by the SHA-256 of the text `1329:<task name>`, in lower-case hexadecimal.
  - The first check uses d37, d26, d42, d05, d14, d32, d27 and d36.
  - The second check uses d22, d18, d43, d11, d34, d07, d19 and d23.
- **Seeds:** 1329001 for the first check, and 1329002 for the second check.
- **Runs:** one run of each task in each position of the switch, so 16 runs for a check. The first pair runs off and then on. Each next pair changes this order.
- **Programs:** one endpoint program, built from the commit of the check. Each position has its own process, `HOME` folder and key file. The two processes differ only in `ATLAS_EVIDENCE_CHAIN`.
- **Measure:** the share of the turns with a file change that have a collected test after the last change and before the final reply.
  `scripts/research/evidence_chain_early_check.py` counts it. It removes the variables before a program name, and then the frozen fact 1 rule reads each command.
- **The check passes** when the share with the switch on is 50 % or more, and not lower than the share with the switch off. The result is then "continue".
- **When the first check fails:** change the wording one time, do the tests and the harm replay again, and do the second check.
- **When the second check also fails:** the result is "not reached", and part 3 does not start. There is no third check.
- **A run that counts:** the harness gives the status `ok`, or the client exits with 1 after a reply of the model. A run with a fault of the machine is done again.
- **Grades:** the harness writes the grades to a private file. Nobody opens it.

The commit [`32beaeda`](https://github.com/inferstep/ATLAS/commit/32beaeda5c2520fb28dd6f1c76fba0fcd1bdc568) has these rules and the code of the first check. It is older than the first run.
The commit [`90993f9b`](https://github.com/inferstep/ATLAS/commit/90993f9bda93cf9346e329b858671d5bfd39a998) has the code of the second check and the result of the first one. It is older than the first run of the second check.

The settings of the runs:

| Part | Value |
| --- | --- |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, two slots of 32,768 tokens, no host prompt cache, no steering vector |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Limits | context 32,768 tokens, output 4,096 tokens, `--generated-token-budget` |

| File | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

`POSITION` is `off` or `on`. The command of one run:

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$POSITION" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log" 2>&1
```

The command of the count:

```sh
python3 scripts/research/evidence_chain_early_check.py "$ROUND/off" "$ROUND/on"
```

## The first check

The first check **fails**. The share with the switch on is 73 % (11 of 15), and with the switch off it is 80 % (12 of 15). All 16 runs have the status `ok`.

| Count, seed 1329001 | Off | On |
| --- | ---: | ---: |
| Runs | 8 | 8 |
| Turns with a file change | 15 | 15 |
| Turns with a file change and a collected test after the last change | 12 | 11 |
| Turns with a failed check | 0 | 2 |
| Runs with a failed check | 0 | 2 |
| Test results | 61 | 19 |
| Test results with no collected test | 2 | 2 |
| Generated tokens | 59,367 | 62,782 |
| Generated tokens for each run, mean | 7,421 | 7,848 |
| Engine requests | 179 | 148 |
| Prompt tokens that the engine read and did not take from its cache | 109,685 | 143,667 |
| The same for each request, mean | 613 | 971 |

One turn with the switch off has 44 of the 61 test results.

**The four turns with the switch on and no test after the last change.** A person can read them in the private records.

- In three turns, the model ran its own program, read the files that it wrote, and replied. The rule does not count that as a test.
- In one turn, a test failed and the model changed a file. Then the client compacted its messages. The next request held no file change, so it got no block, and the model replied.

**The change of the wording.** The first text asked for "a test", and it did not say what to do when the project has none. The new text says that:

| Check | Text of the request |
| --- | --- |
| First | Before you report this work as finished, run a test of the current request with your tools. |
| Second | Before you report this work as finished, run a test of the current request with your tools: a test of the project or, if there is none, a command with assert statements that compare the result with the request. |

The frozen rule counts a command with an assert as a test. So the new text also asks for a form that the measure can see. That is a limit of this check.
The new text cannot help the turn after the compaction. No other rule of the block changed.

Before the second check, the branch also took the newer changes of `dev`. The endpoint now reads the tool arguments, the title request and the compaction texts from the client profile.

## The second check

The second check **fails**. The share with the switch on is 36 % (4 of 11), and with the switch off it is 27 % (3 of 11). The limit is 50 %. All 16 runs have the status `ok`.

| Count, seed 1329002 | Off | On |
| --- | ---: | ---: |
| Runs | 8 | 8 |
| Turns with a file change | 11 | 11 |
| Turns with a file change and a collected test after the last change | 3 | 4 |
| Turns with a failed check | 0 | 0 |
| Runs with a failed check | 0 | 0 |
| Test results | 4 | 6 |
| Test results with no collected test | 1 | 1 |
| Generated tokens | 106,083 | 98,570 |
| Generated tokens for each run, mean | 13,260 | 12,321 |
| Engine requests | 171 | 171 |
| Prompt tokens that the engine read and did not take from its cache | 235,385 | 261,872 |
| The same for each request, mean | 1,377 | 1,531 |

**What the records show.** In all seven turns with the switch on and no test, the model got the sentence that asks for a test.
In six of the seven, the model ran its own program, and in five of these six it also read the output file. No tool call of the seven turns holds an assert.

**What the check does not show.**

- The two draws are very different. With the switch off, the share is 80 % on the first 8 tasks and 27 % on the second 8.
  So a difference between the two checks says nothing about the change of the wording.
- The check has one run for each task and position. The difference of one turn between the positions can be chance.
- The check does not tell why the model did not follow the sentence. The place, the length and the words of the block are possible causes, and so is the model.

**The decision.** The result is "not reached", and there is no third check. The switch `EvidenceChain` stays off.

## Note of 2026-12-22

The rules, the counts and the result "not reached" of this page stay as they are. One effect of the result changes.
The recorded rule says that part 3 does not start after a second failed check. By [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 3, a proxy number cannot stop a mechanism whose entry rule is a live test.
The share of this page is a proxy number. So the result sets the priority of part 3, and part 3 is built with its switch off.
The [design page](evidence-chain.md#note-of-2026-12-22-the-check-sets-the-priority) has the full reason and the input of the repair.
