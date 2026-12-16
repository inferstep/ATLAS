# Registration of the gain round of the reasoning loop check

Registered on 2026-12-13, before the first run. The rule on this page is frozen before the first run. This page holds no result.
Changed on 2026-12-15, before the first run with a grade: the model file, then the machine.
[Issue #1142](https://github.com/inferstep/ATLAS/issues/1142). Part 8, section 8.8, row 2.5c of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the development split, does the reasoning loop check save generated tokens, with a delivery that is not below?

The reasoning loop check reads the reasoning text of a streamed reply. The reasoning text is the thinking text that the engine sends as `reasoning_content`.
The engine is the server that runs the local model. When the tail of the reasoning text repeats, the check fires.
The endpoint then stops the reply (a **cut**) and asks the engine for a new reply (a **loop repair**).
The Go field `ReasoningLoops` in `services/proxy/cmd/atlas-endpoint/main.go` is the **switch** of the check. The switch is off.

[The fit report](reasoning-loop-check-fit.md) fitted the setting of the check, and [the port check](reasoning-loop-check-port.md) passed.
Both reports replay recorded replies. A replay cannot show what follows a cut: the repairs, the delivered tasks and the tokens.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) says that no mechanism ships in the off position.
So this round decides: the switch goes on, or one pull request deletes the check.

## Arms

| Arm | Program `atlas-endpoint` |
| --- | --- |
| OFF | Built from the commit of the round, with no change |
| ON | Built from a scratch copy of the same commit with one changed line: `ReasoningLoops` is `true` in `services/proxy/cmd/atlas-endpoint/main.go` |

The path of a request is the same in both arms: OpenCode, the harness relay, the program `atlas-endpoint`, the engine door of the relay, the same engine.
Both arms use harness arm B of `scripts/eval/phase0.py`. All other switches are as in `main.go` at the commit of the round.

- In the scratch copy, `git diff` must show one changed line.
- Write the commit of the round and the SHA-256 of both programs in the private round record.
- Each program has its own `HOME` folder, because the endpoint saves its turns there. So each arm has its own saved turns.

## Rule

A run is **delivered** when its status is `ok`, its grade is `pass` and its final check passed.

### 1. Delivery

1. For each of the 24 tasks, take the delivered runs of ON minus the delivered runs of OFF, over the three seeds.
2. Do the paired sign-change test of Part 5, section 5.5 on the 24 differences, one-sided.
   The probability is the part of all sign assignments whose loss of ON is at least as large as the observed loss.
3. Delivery is **BELOW** when the probability that ON is below OFF is 0.10 or less.

### 2. Primary measure: net saved tokens

- A **cut call** is an engine call of the ON arm on whose reasoning text the check fires.
- The **saved tokens** of a cut call are the completion tokens of the full reply in the harness record minus the tokens before the cut.
- A **loop repair call** is an engine call that the endpoint makes after a cut for the same client request.
- The **net saved tokens** of a task are the saved tokens of its cut calls minus the completion tokens of its loop repair calls, over the three seeds.

Do the same sign-change test on the 24 values, one-sided.
The primary measure passes when the probability that the net saving is above zero by chance is 0.10 or less.

**Why this measure.** ADR 0024 asks for one primary measure and for a delivery that is not below.
The purpose of the check is to stop the generation of text that repeats. So the primary measure is the tokens that the check saves, minus the tokens that its repairs cost.

### 3. Results

| Result | Condition | Effect |
| --- | --- | --- |
| Harm | Delivery is BELOW. | One pull request deletes the check. |
| Gain | Delivery is not BELOW, and the primary measure passes. | One pull request sets the switch on in `main.go`. |
| No difference | Each other case. | One pull request deletes the check. |
| No result | The GPU cap stops the round, a run is missing, or a validity check fails. | The switch stays as it is. The item returns to the board with the cause. |

### 4. Validity checks

- The two folders hold 144 rows: 24 tasks, three seeds and two arms.
- The settings are equal in both folders.
- The runs started in the order of the part [Seeds and run order](#seeds-and-run-order).
- The saved turns of ON hold loop gate records, and the saved turns of OFF hold none.

The script does the first three checks. The build does the last check with the command in the part [Commands](#commands).

### 5. How the script reads the records

`scripts/research/reasoning_loop_gain.py` calculates the result from the harness records. These points are part of the frozen rule.

- The script applies the check only to the engine calls of client requests with tools, because the endpoint checks only these requests.
- An engine call belongs to the last client request that the relay admitted before it.
- The script finds the fire with the Python check of `scripts/research/loop_text_check.py` and the setting of the endpoint: tail 1,000 characters, ratio 4.75, repeats 56.
- One chunk counts as one token, as in the endpoint. The tokens before the cut are the chunks with reasoning text or visible output, up to the chunk where the check fires.
- The client got the cut text when its reply has the finish reason `length` and no prompt count. The endpoint sends a cut reply in this form.
- The order check reads the start time of each row. The seeds must be in their order. The two runs of each pair must start one after the other, in the order of the table below.

## Fixed settings

The settings are those of the table in the [registration of the Level 1 check](level-1-check.md#fixed-settings), with the host prompt cache off.

| Input | Setting for both arms |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`, all 24 tasks. SHA-256 of `suite.json`: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes. SHA-256 of the file: `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | RTX 5060 Ti with 16 GB in the rented machine of the [machine note](#machine), stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens |
| Short task | 9 model calls and 75,000 tokens |
| Medium task | 16 model calls and 155,000 tokens |
| Long task | 30 model calls and 340,000 tokens |
| Isolation | A new client container and a new work folder for each run. The harness erases both engine slots before each run |

Note of 2026-12-15: the Model row now names the selected file.
Before this date the row named the superseded file, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.

- The [second replay of the Python writes](python-write-replay-repeat.md) has the outcome EXPLAINS MOST.
  The superseded file is an established cause of Python writes that do not parse.
- The [model file selection](model-file-selection.md) selected the new file for the next registered tests.

### Machine

Note of 2026-12-15: the full round, with both arms, runs on one rented machine and not on the development server.
The reason is time: other registered tests use the card of the development server.

| Item | Value |
| --- | --- |
| Machine | Rented virtual machine at Vast.ai, host id 721705, machine id 154320 |
| Card | One RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |

- The [check of the rented machine](rented-gpu-worker-check.md) gave the result IDENTICAL.
  It compared 28 replies with those of the development server, and 0 replies were different.
- The times of this round are descriptive. Do not compare them with times of the development server.
- A booking on this machine is one start of the booking script with a fixed number of minutes. All bookings count against the GPU cap.
- One attempt started on the development server on 2026-12-15 and was stopped after 3 minutes, before the harness wrote its row.
  It has no grade. It is a stopped attempt, and its time counts against the GPU cap.
- If the machine is lost after the first run with a grade, the round does not continue on a different machine without a new dated note.

No other fixed setting, rule, seed or run order changes.

In each booking, compare the engine build, the image, the flags and the slots with this table before the first run.

## Start condition

Do not start a scored run before all of these points are true:

1. The commit of the round contains the change that delivers the first reply after the loop repairs fail ([#1498](https://github.com/inferstep/ATLAS/pull/1498)).
2. The commit of the round contains this page. The harness runs from the same clean commit.
3. The commit and the SHA-256 of both programs are written in the private round record.
4. A new scan of the development server finds no `runs.jsonl` file with a run of seed 23, 24 or 25.

All runs of an arm use the one program of that arm.

## Seeds and run order

The seeds are 23, 24 and 25. On 2026-12-13, no `runs.jsonl` file on the development server had a run with one of these seeds.
The scan read 117 files. The round has 24 tasks, three seeds and two arms, thus 144 runs.

Run seed 23 for all tasks in the order of the task identifier, then seed 24, then seed 25.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seed | Order in each pair |
| --- | --- |
| 23 | OFF, ON |
| 24 | ON, OFF |
| 25 | OFF, ON |

Start a new pair only when the booking has at least 30 minutes left.

## Faults, GPU cap and result

The fault rules are those of the [Level 1 check](level-1-check.md#faults-gpu-cap-and-result). Each rule is the same for both arms.

- **Harness fault.** This is a fault of the harness, the client container or the grader that stops a run.
  Run it again one time with the same seed. After a second fault, the run counts as not delivered.
- **Engine stop.** This is an engine that stops or loses the GPU, when no evidence shows that the endpoint caused it.
  Start the engine again, then use the rule for a harness fault.
  The engine container, its log or the GPU status must show the stop.
- **Not a harness fault.** An engine error that the endpoint causes is a failure of its arm. Do not run it again.
  A run also counts as not delivered when an engine that still works replies with an error. Do not run that run again.
- **Stopped attempt.** When a booking ends before the harness writes the row of a run, the attempt has no grade. Start that run again.
- Keep the files of each repeated or stopped attempt. The results report gives the number of these attempts for each arm and the causes.
- **GPU cap.** The cap is 24 GPU hours, bookings and checks included. If the cap stops the round, there is no result.
- **No early result.** Nobody calculates the result before all 144 runs are complete. The round runs one time.

## Commands

`ROUND` is the private round folder. `CHECKOUT` is a clean checkout of the commit of the round. Build the two programs and write down their SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint-off" ./cmd/atlas-endpoint)
git -C "$CHECKOUT" worktree add --detach "$ROUND/on-source" HEAD
sed -i 's/ReasoningLoops:    false/ReasoningLoops:    true/' "$ROUND/on-source/services/proxy/cmd/atlas-endpoint/main.go"
git -C "$ROUND/on-source" diff --numstat   # must print one line: 1 1 services/proxy/cmd/atlas-endpoint/main.go
(cd "$ROUND/on-source/services/proxy" && go build -o "$ROUND/atlas-endpoint-on" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint-off" "$ROUND/atlas-endpoint-on"
```

Start each program with its own home folder, key file and port. `DOOR` is the engine door of the harness as HOST:PORT.

```sh
HOME="$ROUND/home-off" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-off" \
  ATLAS_PROXY_PORT=8090 "$ROUND/atlas-endpoint-off"
HOME="$ROUND/home-on" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-on" \
  ATLAS_PROXY_PORT=8091 "$ROUND/atlas-endpoint-on"
```

Do one run of each arm for each pair, in the order of the table. `ARM` is `off` or `on`.
`ENDPOINT` is the address of the program of that arm, and `PHASE0_API_KEY` holds its key.

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096
```

After all runs are complete, count the loop gate records in the saved turns of each arm.
The count for `home-off` must be zero. The count for `home-on` must be above zero.
The records with `repair` or `reject` are the cuts that the endpoint made.

```sh
for home in "$ROUND/home-off" "$ROUND/home-on"; do
  cat "$home"/.local/share/atlas/sessions/*/record "$home"/.local/share/atlas/sessions/*/open-turn \
    | grep -oE '\{[^{}]*"gate":"loop"[^{}]*\}' | grep -oE '"decision":"[a-z]+"' | sort | uniq -c
done
```

Then calculate the result:

```sh
python3 scripts/research/reasoning_loop_gain.py "$ROUND/off" "$ROUND/on"
```

The script prints counts only. It prints `NO RESULT` and the cause when a validity check fails.

## What the results report must publish

The results report is `docs/reports/4.0/reasoning-loop-check-gain-results.md`. It must publish:

- the output of the script, both program hashes, the harness commit and the GPU hours;
- the delivered runs of each arm and size group, and both probabilities of the delivery test;
- the number of cut calls, and for each cut the end of the full reply: it ended by itself (finish reason `stop` or `tool_calls`) or at the output limit;
- the result of each loop repair: delivered, second cut, or all repairs failed and the client got the cut text;
- the same check done offline on the replies of the OFF arm: the fires and how those replies ended;
- the generated tokens of each arm as the harness counted them, and for ON also without the tokens after each cut;
- the time of each task in each arm (`wall_s` of `runs.jsonl`);
- the runs of ON that stopped at the token limit and hold a cut;
- the number of cuts in the saved turns of ON (loop gate records with `repair` or `reject`) beside the number that the script found;
- the limits that the fit report found: the check finds 4 of 14 read loops and fires early on 12 of 37 visible loops;
- the SHA-256 of the manifest of the private records. The records stay private, because the development split is private.

The script prints each count that comes from the harness records. The tasks have numbers in the output, not their identifiers.

## Limits

- The engine door of the harness holds each reply until it is complete. So a cut does not stop the engine in a harness run.
  The saved tokens are calculated, not measured live. The time of ON holds the full generation.
  The token limit of a run counts the full reply, so the delivery of ON can be slightly too low.
- The script finds the cut position with the Python check. The endpoint uses the Go check.
  The port report shows a different first fire in 14 of 2,845 rows.
- One chunk counts as one token, as in the endpoint.
- A delivery that is not BELOW does not prove that the arms are equal (Part 5, section 5.5). A test with 24 tasks can miss a true loss.
- The fit report gives the limits of the check itself: it fires on 0.87 % of the healthy replies, and 4 of these 24 fires were loops that the reply left later.
