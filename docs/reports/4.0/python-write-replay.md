# Why many recorded Python writes do not parse: replay with two model files

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-12, before any scored call. The results come after the last arm.

Many Python files that the model wrote in Phase 0 do not parse. Phase 0 is the first measured comparison of the ATLAS 4.0 plan.
This replay sends the same requests to the engine again, with one changed setting in each arm.
An **arm** is one set of settings. A **Python write** is a `write` call with a path that ends in `.py` after the removal of spaces at its ends.

## Question

Does the superseded model file of the development server, or the sampling temperature, cause most of the Python writes that do not parse?

## Recorded counts

The `count` command read the private records of the [P0-5 round](../p0-5-first-round.md) (arms A, B and C) and of the [calibration](../phase0-development-split.md).
It reads the replies of the engine or of the endpoint, as the records hold them. It used the parser of Python 3.9.

| Records | Python writes | Do not parse | Unmatched closing bracket |
| --- | ---: | ---: | ---: |
| P0-5 arm A | 183 | 112 | 83 |
| P0-5 arm B | 203 | 138 | 106 |
| P0-5 arm C | 149 | 72 | 47 |
| Calibration | 171 | 116 | 92 |
| Total | 706 | 438 | 328 |

An **unmatched closing bracket** is a bracket that the parser reports as "unmatched": no open bracket remains for it.

## Origin of the two model files

Both files are `gemma-4-12b-it-Q4_K_M.gguf` of the Hugging Face repository `unsloth/gemma-4-12b-it-GGUF`.

| | File of the development server | Replacement file |
| --- | --- | --- |
| First revision with the file | `9330eeb1288166a2113c65d3890de58804ec6c89` | `df47e33492b5a7385349287c7b54341faaab8e0c` |
| Upload time (UTC) | 2026-06-03 18:30:21 | 2026-06-04 02:13:51 |
| SHA-256 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` | `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` |
| Size in bytes | 7,121,860,000 | 7,121,860,000 |
| Metadata part (the first 15,822,752 bytes) | Same | Same |
| Weight values | Different | Different |

The test downloads the replacement file from the later revision `b2f1b1f5549253e499db75d34f94acb233d8b7ca`, which has the same file.
The repository had one earlier file with this name, from 2026-06-03 13:21:54. It has later files too. This replay tests none of them.
The metadata part holds the chat template and the sampling defaults. Thus an arm with the replacement file changes only the weight values.

**The superseded file is a confirmed defect of the test setup.** The publisher replaced it after about 8 hours, and the development server kept it.
That this file causes the additional brackets is a hypothesis. This replay tests it.

## Arms

| Arm | Name in the script | Model file | Temperature |
| --- | --- | --- | --- |
| Control | `control` | The file of the development server | Engine default, 1.0 |
| Replacement file | `replacement-file` | The replacement file | Engine default, 1.0 |
| Temperature 0 | `temperature-0` | The file of the development server | 0 |

- Each arm uses the engine image `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` and the same start command.
- The request body is the recorded body. The script adds only the seed 938, and the temperature in the third arm.
- The script erases the slots of the engine before each call. The host prompt cache is off.

### Differences from the start command of Phase 0

The control runs again because the start command is not the same. The recorded replies are not the control.

| Setting | Phase 0 (arms A, B and C, and the calibration) | This replay |
| --- | --- | --- |
| llama.cpp build | 12921, commit `08dc1cea9` | v1.1.1, commit `1579b025` |
| Logical and physical batch | 2048 and 2048 | 1024 and 1024 |
| Context checkpoints for each slot | 0 | 8 |
| Host prompt cache | Default of the engine, on | Off |
| Embeddings | Off | On, `--pooling none` |
| Model load | Default | `--load-mode mmap+mlock` |
| Key and value cache | `--no-kv-unified` | No flag. The engine log says `kv_unified = 'false'`. |
| GPU device | `--device CUDA0` | No flag. The server has one GPU. |
| Log detail | `--verbosity 4` | Default |
| Engine key | Yes | No. The engine listens on the loopback address only. |
| Container limits | None | 10 GB of memory, no limit on locked memory |
| Slot choice | A relay sends each request with tools to slot 0 | The engine selects a slot. The two slots are empty. |

These settings are the same: two slots of 32,768 tokens, all layers on the GPU, flash attention, 16-bit key and value cache, `--jinja`, `--fit off` and the model alias.
The engine also reports the same chat template and the same default sampling settings: temperature 1.0, top-k 64, top-p 0.95 and min-p 0.05.

## Sample rule

1. Use arm A of the P0-5 round and the calibration. Their requests went to the engine without the endpoint.
2. In each run, take the client request whose recorded reply has the first Python write.
3. Keep each distinct request once. The identity is the SHA-256 of the recorded body in canonical JSON.
4. The recorded parse result has no effect on the selection.

`select` found 111 runs, 101 distinct requests and 29 tasks. All 101 requests are in the sample.
The SHA-256 of the private request list is `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044`.

## Measure

- A reply **fails** if `ast.parse` refuses the content of one or more of its Python writes.
- The **primary measure** is the number of failed replies divided by the number of replies with a Python write, for each arm.
- A reply with an HTTP status other than 200, or with no finish reason, is an engine error. It has no other count.
- A call with arguments that are not valid JSON is not a Python write. The output limit can cut a call in this way.
- The report also gives the replies without a Python write, the replies with an engine error, the replies at the output limit, and the failed replies with an unmatched closing bracket.

All arms use the same parser, that of Python 3.9 on the development server.

## Decision rule

The **difference** is the share of the control minus the share of the arm.
Its 95 % interval comes from 10,000 bootstrap draws of whole tasks with seed 938: the 250th and the 9,750th of the sorted differences.
Use the first row that applies:

| Outcome | Condition |
| --- | --- |
| INCONCLUSIVE | The arm or the control has fewer than 70 replies with a Python write, or the cap stopped one of them. |
| INCONCLUSIVE | The share of the control is below 30 %. The replay did not reproduce the fault. This applies to both comparisons. |
| NO EFFECT SHOWN | The lower bound is 0 or less. The report then says which size of effect the interval cannot exclude. |
| EXPLAINS MOST | The lower bound is above 0, and the share of the arm is at most half of the share of the control. |
| EXPLAINS PART | The lower bound is above 0, and the share of the arm is more than half of the share of the control. |

With about 85 replies with a Python write in each arm, the test finds a fall from 49 % to 25 % with a power of about 90 %.
It can miss a fall of less than about 20 points. This estimate does not include the effect of requests from the same task.

## GPU cap and stopping rule

- The cap is 6 GPU hours in at most 5 bookings, with the proof of the script included.
- The order is: one short proof of two requests with seed 1, then the control, the replacement file and temperature 0. The proof has no score.
- One booking has at most 120 minutes. An arm that does not finish continues in a later booking inside the cap.
- `score` runs one time, after the last arm. There is no fourth arm.
- No later commit changes a rule of this registration. If a fault of the script makes a change necessary, the report names the change and its reason, and all arms run again inside the cap.

## Private records

The request list, the replies and the booking script stay on the development server in a folder with mode 0700. This report gives counts, hashes and settings only.

## How to run it again

`ROUND` is the folder of the P0-5 round, and `CALIBRATION` is the folder of the calibration. `ENGINE` is the address of the engine of the arm.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one call.

```sh
python3 scripts/research/python_write_replay.py --self-check
python3 scripts/research/python_write_replay.py count "$ROUND/A" "$ROUND/B" "$ROUND/C" "$CALIBRATION"
python3 scripts/research/python_write_replay.py select --manifest manifest.jsonl "$ROUND/A" "$CALIBRATION"
python3 scripts/research/python_write_replay.py run --arm control --manifest manifest.jsonl \
  --engine "$ENGINE" --rows rows.jsonl --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py score --manifest manifest.jsonl --rows rows.jsonl
```

## Results

Added on 2026-12-13, after the last arm. No registered rule changed.

| Event | Time (UTC) |
| --- | --- |
| Registration commit `60572c0e` | 2026-12-12 07:21:05 |
| First scored call | 2026-12-12 19:18:04 |
| Last scored call | 2026-12-12 23:35:30 |

The replay used 4 bookings and 3.9 GPU hours: the proof, then one booking for each arm. Each arm finished all 101 requests.
`score` ran after the last arm. A second run of `score` on the same rows gave the same tables.
The SHA-256 of the private rows is `c8162a13bcfab56b60281293292817dcab2d15767ee8d7d0278da6aa00bf8a2c`.

After the score, one commit gave names to four repeated text values of the script, because the code scanner of the repository requires this.
No rule and no count changed. `score` with the changed script gives the same tables on the same rows.

| Arm | Replies | Engine error | Output limit | No Python write | Python write | Failed | Share failed | Unmatched closing bracket |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 101 | 0 | 15 | 35 | 66 | 34 | 51.5 % | 22 |
| Replacement file | 101 | 0 | 18 | 39 | 62 | 0 | 0.0 % | 0 |
| Temperature 0 | 101 | 0 | 20 | 42 | 59 | 21 | 35.6 % | 17 |

| Comparison with the control | Difference | Lower bound | Upper bound | Outcome |
| --- | ---: | ---: | ---: | --- |
| Replacement file | none | none | none | INCONCLUSIVE |
| Temperature 0 | none | none | none | INCONCLUSIVE |

Each arm has fewer than 70 replies with a Python write. Thus the first row of the decision rule applies, and the script gives no interval.
The registration expected about 85 such replies in each arm. With seed 938, 35 to 42 replies of each arm had no Python write.

### Observations

- The control reproduced the fault: 34 of 66 replies with a Python write failed. The recorded share for all writes was 438 of 706.
- With the replacement file, 0 of 62 replies with a Python write failed.
- With temperature 0, 21 of 59 replies with a Python write failed.
- No arm had an engine error. 15 to 20 replies of each arm stopped at the output limit.

### Hypotheses

- The superseded model file causes most of the Python writes that do not parse. The counts agree with this, but the registered rule gives no outcome.
- The sampling temperature has a smaller effect or none. This replay cannot tell these two apart.
- This replay did not test the quantization, the engine build or the tool-call format.

### Established causes

- None for the Python writes that do not parse. Both registered outcomes are INCONCLUSIVE.
- The superseded model file is a confirmed defect of the test setup. This comes from the origin of the file, not from the replay.

### Next step

A repeat can decide. It needs a new registration, the control and the replacement file only, and two new seeds for each.
With about 64 replies with a Python write for each seed, each arm then gets about 128. It needs about 5.3 GPU hours.
The registered tests that come next must not start a scored run with the superseded file before this repeat has a result.
The repeat and its result are in [python-write-replay-repeat.md](python-write-replay-repeat.md).

### Published reports that used the superseded file

These reports name the SHA-256 of the superseded file. Their numbers stay as they are. Each number is a measurement with that file.
[confirmation-split.md](../confirmation-split.md) used the file only as a tokenizer. The tokenizer is in the metadata part, which is the same in both files.

- [p0-5-first-round.md](../p0-5-first-round.md), [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md),
  [phase0-development-split.md](../phase0-development-split.md), [confirmation-split.md](../confirmation-split.md)
- [client-live-run.md](client-live-run.md), [context-replay-session-supply.md](context-replay-session-supply.md),
  [engine-conformance.md](engine-conformance.md), [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md),
  [level-1-check.md](level-1-check.md), [product-masking-replay-results.md](product-masking-replay-results.md),
  [product-masking-screen.md](product-masking-screen.md), [prompt-cache-replay.md](prompt-cache-replay.md),
  [silent-reply-replay.md](silent-reply-replay.md)
- [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-bench-run.md](verifier-bench-run.md),
  [verifier-claim-test.md](verifier-claim-test.md), [verifier-reader-test.md](verifier-reader-test.md),
  [verifier-step-screen.md](verifier-step-screen.md)
