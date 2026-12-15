# Registration of the Level 1 check

Registered on 2026-12-12, before the first run. This page holds no result.
Changed on 2026-12-12, before the first run: the rules for an engine that stops and for an engine error reply.
Changed on 2026-12-12, before the first run: start condition 4.
Changed on 2026-12-15, before the first run: the model file, the next step of each outcome, and the report of the masking in arm B.
[Issue #1143](https://github.com/inferstep/ATLAS/issues/1143). Part 8, section 8.8, row 2.5d of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the development split, does the ATLAS endpoint at Level 1 deliver fewer tasks than the bare engine?
This is line 5 of Gate G2 (Part 8, section 8.2).

Level 1 means that the endpoint checks the form of each reply and can ask the engine for a repair.
At Level 0 the endpoint sends the request of the client to the engine and checks nothing.

## Arms

| Arm | Path of a request |
| --- | --- |
| A | OpenCode, the harness relay, the bare engine |
| B | OpenCode, the harness relay, the program `atlas-endpoint`, the engine door of the relay, the same engine |

Arm B uses the switch positions of `services/proxy/cmd/atlas-endpoint/main.go` with no change.
On the registration date the form checks are on, and the loop checks and the masking are off.
The loop checks stay off for this check. Only the decision of issue #1140 can change the masking position before the first run.

Note of 2026-12-13: masking is on by the decision of issue #1140 ([results of the paired replay](product-masking-replay-results.md)).
The door also passes `GET /props`, because masking reads the slot size of the engine there.

Both arms use the same engine start settings and the same clean commit of the harness.
The harness commit must contain this page and the door routes `GET /health`, `POST /tokenize` and `POST /apply-template`.

## Rule

A run is **delivered** when its status is `ok`, its grade is `pass` and its final check passed.

1. For each of the 24 tasks, take the share of delivered runs over the three seeds in arm B minus the share in arm A.
2. Do a paired sign-change test on the 24 differences, one-sided (Part 5, section 5.5).
   The probability is the part of all sign assignments whose loss of arm B is at least as large as the observed loss.
3. The result is **BELOW** when the probability that B is below A is 0.10 or less. In all other cases the result is **NOT BELOW**.

`scripts/eval/phase0_compare.py` uses the number of delivered runs of each task. Each task has three seeds, so the probability is the same.

| Outcome | Meaning | Next step |
| --- | --- | --- |
| NOT BELOW (positive result) | Line 5 of Gate G2 is met. | The result goes to the Gate G2 report ([issue #1177](https://github.com/inferstep/ATLAS/issues/1177)). No follow-up for masking starts before Phase 3. |
| BELOW (negative result) | Line 5 of Gate G2 is not met. The result decides only this configuration at this budget: the endpoint commit with its switch positions, the selected model file, the engine settings and the limits of the tasks. | The first follow-up is one new work item. It runs only the tasks where arm B lost, with masking off. It is registered before its first call. No other switch changes before that result. |
| No result (inconclusive) | Line 5 of Gate G2 stays open. The GPU cap or an incomplete set of runs gives this outcome. The report gives the cause. | One new work item registers a new round before its first call. |

**Limit.** NOT BELOW does not prove that the two arms are equal (Part 5, section 5.5).
A test with 24 tasks can miss a true loss. NOT BELOW also does not show that Level 1 is better.

## Fixed settings

The settings are those of the [masking screen](product-masking-screen.md) with the host prompt cache off, as in its [results](product-masking-results.md).

| Input | Setting for both arms |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`, all 24 tasks. SHA-256 of `suite.json`: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes. SHA-256 of the file: `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | Development RTX 5060 Ti, stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens |
| Short task | 9 model calls and 75,000 tokens |
| Medium task | 16 model calls and 155,000 tokens |
| Long task | 30 model calls and 340,000 tokens |
| Isolation | A new client container and a new work folder for each run. The harness erases both engine slots before each run |

Note of 2026-12-15: the Model row now names the selected file. No other fixed setting changes.
Before this date the row named the superseded file, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.

- The [second replay of the Python writes](python-write-replay-repeat.md) has the outcome EXPLAINS MOST.
  The superseded file is an established cause of Python writes that do not parse.
- The [model file selection](model-file-selection.md) selected the new file for the next registered tests.
- The [assessment of the superseded file](superseded-model-file-assessment.md) asks for this correction.

In each booking, compare the engine build, the image, the flags and the slots with this table before the first run.

`HOME` of the endpoint is a private folder of the round, because the endpoint saves its turns there.

## Start condition

Do not start a scored run before all of these points are true:

1. The decision on masking is recorded in [issue #1140](https://github.com/inferstep/ATLAS/issues/1140).
2. The commit and the SHA-256 of the endpoint program are written in the private round record, with its switch positions.
3. The harness commit is written in the same record.
4. The endpoint commit contains the change that delivers the first reply after the form repairs fail.

All runs of arm B use this one program.

## Seeds and run order

The seeds are 20, 21 and 22. On 2026-12-12, no `runs.jsonl` file on the development server had a run with one of these seeds.
The scan read 107 files. The round has 24 tasks, three seeds and two arms, thus 144 runs.

Run seed 20 for all tasks in the order of the task identifier, then seed 21, then seed 22.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seed | Order in each pair |
| --- | --- |
| 20 | A, B |
| 21 | B, A |
| 22 | A, B |

Start a new pair only when the booking has at least 30 minutes left.

## Faults, GPU cap and result

- **Harness fault.** This is a fault of the harness, the client container or the grader that stops a run.
  Run it again one time with the same seed. After a second fault, the run counts as not delivered.
- **Engine stop.** This is an engine that stops or loses the GPU, when no evidence shows that the endpoint caused it.
  The rule is the same in both arms. Start the engine again, then use the rule for a harness fault.
  The engine container, its log or the GPU status must show the stop.
- **Not a harness fault.** An engine error that the endpoint causes is a failure of arm B. Do not run it again.
  In both arms, a run also counts as not delivered when an engine that still works replies with an error.
  Do not run that run again.
- **Stopped attempt.** When a booking ends before the harness writes the row of a run, the attempt has no grade. Start that run again.
- Keep the files of each repeated or stopped attempt. The result report gives the number of these attempts for each arm and the causes.
- **GPU cap.** The cap is 29 GPU hours, bookings and checks included (Part 5, section 5.8). If the cap stops the check, there is no result.
- **No early result.** Nobody calculates the result before all 144 runs are complete. The check runs one time.

## Commands

Build the endpoint, write down its SHA-256 and start it. `DOOR` is the engine door of the harness as HOST:PORT.

```sh
(cd services/proxy && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint"
HOME="$ROUND/home" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint.log"
```

The file `endpoint.log` keeps the log of the endpoint. The masking lines of the result report come from this file.

Do one run of each arm for each pair, in the order of the table. `PHASE0_API_KEY` holds the key of the endpoint in arm B only.

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm A --tasks "$TASK" --seeds "$SEED" --out "$ROUND/a" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --model default --context-tokens 32768 --output-tokens 4096
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/b" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096
```

After all runs are complete, calculate the result:

```sh
python3 scripts/eval/phase0_compare.py --a "$ROUND/a" --b "$ROUND/b"
```

## What the result report must publish

- The output of the last command, the endpoint commit and SHA-256, the harness commit and the GPU hours.
- The exposure of arm B. Without exposure, a result says little about the form checks. The counts come from the saved turns of the endpoint:
  - the number of form repairs: the `repair` records with the gate `form`;
  - the number of replies at Level 0: requests with tools that have a `level_down` record;
  - the number of replies at Level 1: all other requests with tools that have a reply.
- Added on 2026-12-15: the exposure of masking in arm B. The reason (Isaac, 2026-12-14): masking is on in arm B, and its no-harm result used the superseded model file.
  - From the saved turns: the number of requests with a `mask` stage record.
  - From the log of the endpoint: the number of requests with each masking outcome. A normal masking run writes no saved-turn record ([`stage_end`](../../reference/API.md#stage_end)).
    The endpoint writes one log line with `stage=mask` and the outcome for each request that masking examines.
  - For each of these two counts: the number of runs with at least one such request, delivered and not delivered.
- The SHA-256 of the manifest of the private records. The records stay private, because the development split is private.

The files `record` and `open-turn` of each session hold the saved turns. [Saved turns](../../reference/API.md#saved-turns)
