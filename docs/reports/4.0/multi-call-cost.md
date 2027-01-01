# The cost of a reply with several model calls

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Some methods make several model calls for one reply to the client.
Examples are: several candidate replies in parallel, a criticism call for each candidate, and one synthesis call that writes the final reply.
On one card, each such call uses engine slots, card memory and time. During these calls the client gets no visible text.

An engine slot is one of the parallel places where the engine holds a prompt and its cache.

The question is: what does such a reply cost on our card and our engine?
This report measures five things:

1. **The parallel speed.** How many tokens per second does the engine generate with 1, 2, 3 and 4 streams at the same time?
2. **The shared prompt.** Can one request give several completions that share one prompt (`n_cmpl`)? What does a later request reuse of a stored prompt?
3. **The request fields.** What does the engine do with the reasoning fields of a request, and with two temperatures at the same time?
4. **The latency.** How long are a candidate call, a criticism call and a synthesis call on stored requests of real tasks?
5. **The silence.** Does the OpenCode client wait when the server sends no visible text for 1, 3 or 5 minutes?

This report gives the values for a cost model. It gives no verdict on a method or a mechanism, and it starts no later stage.
It does not change the endpoint, and it makes no statement about the correctness of a reply.

## The method

This section was committed before the first measured row, in the commit `97ab332ab25ba21fd6fdf62ecebe0ee73d1add34` of 2026-12-20, 09:31:21 UTC.
Each measured row has a time after that commit (`saved_utc`).
A change of the method after the first row is in [the changes of the method](#the-changes-of-the-method), with its date and its cause.

Before the commit, a pilot ran each command for a short time in a separate folder. The pilot proved that the script reads the replies of the engine and of the client.
This report uses no row of the pilot.

### The engine, the model file and the card

- The engine is the registered engine: `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.
- The model file is `gemma-4-12b-it-Q4_K_M.gguf` with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`. The driver checks the SHA-256 before each engine start.
- The card is the home card, an RTX 5060 Ti with 16 GB.
- The driver starts the engine with `docker run`, as the driver of [the measurement with long prompts](agent-slot-long-prompts.md#the-method) does. It does not use `atlas serve` or Compose.
  The settings are those of the registered test: f16 key-value caches, batch and microbatch 1,024, eight context checkpoints, slot saving on, and `LLAMA_ARG_CACHE_RAM=0`.
- One engine has 4 slots and a context of 131,072 tokens. One engine has 2 slots and a context of 65,536 tokens. Each slot has 32,768 tokens.

The script is `scripts/research/multi_call_cost.py`. Each request names its slot in `id_slot`, if the text below does not say a different thing.
"Erase" means: the script erases all slots of the engine.
The script saves rows of numbers. It saves the reply texts only in a private folder on the development server. No person reads them.

### The card memory (`memory`)

The command runs first after each engine start. It reads the used memory of the card from `nvidia-smi`:
one time after the engine start, and one time after each slot got a prompt of 16,000 tokens or more.

### The parallel speed (`speed`)

- The prompt is the start of tracked guide texts of this repository, about 4,000 tokens. A random run number at its start makes it new for the engine.
- The task tells the model to write the guide again. Each stream generates 1,024 tokens (`max_completion_tokens`). The table gives the count of streams that ended earlier.
- N streams use the slots 0 to N-1. The engine with 4 slots has runs with 1, 2, 3 and 4 streams. The engine with 2 slots has runs with 1 and 2 streams.
- There are three runs of each count of streams. An erase comes before each run of each count.

The values:

- Generated tokens per second of a stream: `predicted_n` by `predicted_ms` of the engine.
- Generated tokens per second in total: all generated tokens by the wall time of the generation phase. This phase goes from the first token of the first stream to the end of the last stream.
  This definition was wrong. [The changes of the method](#the-changes-of-the-method) give the corrected definition.
- Prompt tokens per second of a stream: `prompt_n` by `prompt_ms`. In total: all prompt tokens by the time from the send to the first token of the last stream.
- The gain `s` of N streams: the total rate of a run by the median total rate of one stream on the same engine.

Non-neighbour slots are not measured here. [The measurement of two sessions](agent-slot-two-sessions.md) measured them before:
at four slots, the slot pairs 0 and 3, and 1 and 3, decoded at about half the speed of neighbour pairs.

### The shared prompt (`shared`)

One prompt of 8,000 tokens or more, with one tool, temperature 0, seed 1318001 and an output limit of 256 tokens. An erase comes before each scenario.
The requests go to `/v1/chat/completions`.

| Scenario | Requests |
|---|---|
| N separate calls | N equal requests at the same time on slots 0 to N-1, for N from 1 to the count of slots. The reply for N = 1 is "the single reply". |
| `n_cmpl` N | One request with `n_cmpl` N and no `id_slot`, for N from 2 to the count of slots. One time with `stream` and one time without. |
| `n` 2 | One request with the alias `n` 2, without `stream`. |
| `n_cmpl` 2 with a temperature | One request with `n_cmpl` 2 and temperature 0.8: one time with the seed and one time with no seed. |

For each scenario the row gives the HTTP status, the count of choices and the wall time.
From the engine log, it gives the prompt tokens and the generated tokens of each slot.
It gives how many replies are byte-equal to the single reply, and how many different replies there are.
A request has one sampling setting. Thus the children of one `n_cmpl` request cannot have different temperatures.
A function that fails is a result: the row gives the status and the class of the error text.

**The reuse of a stored prompt.** Request A has the long prompt and generates 1,024 tokens on slot 0. Request B is request A with one added sentence at the end of its last message.
There are three cases, with two runs each on each engine:

| Case | Request B goes to |
|---|---|
| Same slot | Slot 0, immediately after A. |
| Other slot | Slot 1, immediately after A. |
| Same slot after an erase | Slot 0, after an erase. |

The row gives `cache_n`, `prompt_n` and `prompt_ms` of B.
It also gives the counts of two engine log lines during B: `restored context checkpoint` and `forcing full prompt re-processing`.

### The request fields (`fields`)

One prompt of about 4,000 tokens, temperature 0, seed 1318001, slot 0, an output limit of 2,048 tokens. An erase comes before each request. The engine has 4 slots.

- The control has no reasoning field.
- `reasoning` as `{"effort": "low"}` and as `{"effort": "high"}`.
- `reasoning_effort` as `none`, `low` and `high`.
- `reasoning_budget_tokens` as 0, 256 and 1,024.

The row gives the HTTP status, the reasoning tokens and the generated tokens. The engine counts the reasoning tokens: the script sends the reasoning text to `/tokenize`.
The script also saves `reasoning_effort_levels` and `reasoning_effort_rejected` of the chat template, if `/props` shows them.

**Two temperatures.** Two requests with the prompt and the seed of the control go at the same time.
One has temperature 0 on slot 0. One has temperature 1.5 on slot 1.
During the calls the script reads `GET /slots` each 0.2 seconds and keeps the temperature of each slot that works.
The row tells if the temperature 0 reply is byte-equal to the reply of the control.

### The latency (`latency`)

**The requests.** They come from the private manifest of [the second-change test](second-change-candidates.md), sorted by the request hash.
The script takes the first 4 requests of each kind of task that have 2 stored candidate replies with status 200. An equal request counts one time.
There are two kinds of task, thus 8 requests. This report gives only the count for each kind.

Each call keeps the messages and the tools of the stored request. The output limit is 4,096 tokens.
The seeds are 1318001 for a call on slot 0, 1318002 for a call on slot 1 and 1318003 for a synthesis call. The engine has 2 slots.

A criticism call is the request and one more user message: a stand-in instruction and the visible part of one stored candidate.
A synthesis call is the request and one more user message: a stand-in instruction and the visible parts of the two stored candidates.
The visible part of a candidate is its text and its tool calls, without its reasoning.
The stand-in instructions measure the size of a call only. A later stage fixes its own wording. No output was graded, and no person read an output.

The groups of calls for each request, in the order of the run:

| Group | Calls | Before the group |
|---|---|---|
| a1 | One new candidate on slot 0. | An erase. |
| a2 | Two new candidates at the same time on slots 0 and 1, with temperature 0.3 and 0.6. | An erase. |
| b2 | Two criticism calls at the same time on slots 0 and 1, one for each stored candidate. | No erase: immediately after a2. |
| c2 | One synthesis call on slot 0. | No erase: immediately after b2. |
| b1 | One criticism call on slot 0. | An erase. |
| c1 | One synthesis call on slot 0. | An erase. |

For each group and kind of task the table gives the median, the lowest and the highest value of these numbers:

- The prompt tokens that the engine read, and the prompt tokens that it reused.
- The generated tokens and the reasoning tokens.
- The seconds of the group.
- The seconds to the first reasoning token and the seconds to the first visible token.

A visible token is a token of text or of a tool call.

One derived line gives the seconds to the first visible token of a reply with these calls:
two parallel candidates, then two parallel criticism calls, then one synthesis call.
It is a sum of three medians: the seconds of a2, the seconds of b2, and the seconds to the first visible token of c2.

### The silence (`silence`)

A stub server on the development server answers the OpenCode client 2.2.7 (the image `phase0-client:2.2.7-ripgrep`). The run needs no engine and no booking.
The client gets one message. The first request with tools gets the HTTP headers of a stream. Then the stub is silent for 1, 3 or 5 minutes. Then it sends a short text reply.
Each other request, for example the title request, gets the short reply immediately.

| Form of the silence | The stub sends during the silence |
|---|---|
| No bytes | Nothing. |
| Comment line | One comment line of the stream (`: keepalive`) each 15 seconds. |
| Status line as reasoning | The status line of the endpoint (`ATLAS: waiting for engine, N s`) as reasoning text each 15 seconds. |

There are 9 runs: three forms and three times. They run at the same time, each with its own stub and its own client container.
The row of a run tells if the client waited to the end, and at which second it closed the connection.
It also gives the seconds of each new request with tools, the exit status and the second of the exit.
Only this client was measured.

### The commands

**The driver.** This script runs on the development server in a booking of the card. Its folder holds the files of the commit in `repo`.
`LIMIT_S` was set only in the pilot.

```bash
#!/usr/bin/env bash
# One engine with SLOTS slots and no host prompt cache, then the given commands of the measurement script.
# usage: engine.sh SLOTS COMMAND...   Run it in a booking of the card. LIMIT_S limits each command (the pilot uses it).
set -euo pipefail
cd "$(dirname "$0")"
slots=$1; shift
image=ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033
model=/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf
engine=http://127.0.0.1:18318
name=gf1318-engine
out=out-$slots
mkdir -p "$out" slots
echo "0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42  $model" | sha256sum -c - > "$out/model-check.txt"
cleanup() {
  docker logs "$name" > "$out/engine-$(date -u +%H%M%S).log" 2>&1 || true
  docker rm -f "$name" > /dev/null 2>&1 || true
  rm -f slots/*
}
trap cleanup EXIT
docker run -d --name "$name" --gpus all -p 127.0.0.1:18318:8080 --user "$(id -u):$(id -g)" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=$((32768 * slots)) -e PARALLEL_SLOTS="$slots" \
  -e SLOT_SAVE_PATH=/slots -e LLAMA_ARG_CACHE_RAM=0 \
  -v "$model:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" -v "$PWD/slots:/slots" "$image" > /dev/null
curl -fsS --retry 180 --retry-all-errors --retry-delay 1 "$engine/health" > /dev/null
curl -fsS "$engine/props" > "$out/props.json"
docker exec "$name" cat /proc/1/cmdline | tr '\0' ' ' > "$out/engine-command.txt"
docker exec "$name" cat /proc/1/environ | tr '\0' '\n' | grep '^LLAMA_ARG_CACHE_RAM=' > "$out/engine-cache-setting.txt"
docker logs -f "$name" > "$out/engine-live.log" 2>&1 &
for command in "$@"; do
  extra=()
  [ "$command" = shared ] && extra=(--engine-log "$out/engine-live.log")
  [ "$command" = latency ] && extra=(--records "$HOME/gf1273-second-change/private")
  date -u +"%FT%TZ start $command on $slots slots" | tee -a commands.log
  timeout "${LIMIT_S:-7000}" python3 repo/scripts/research/multi_call_cost.py "$command" --engine "$engine" --folder "$PWD" "${extra[@]}" \
    2>&1 | tee -a commands.log || echo "$command ended with status $?" | tee -a commands.log
done
```

The planned commands are below. The results give each command that ran, each booking with its minutes, the build line of the engine and its command line.

```bash
python3 repo/scripts/research/multi_call_cost.py silence --folder "$PWD"   # no booking
./engine.sh 4 memory speed shared fields                                    # in a booking
./engine.sh 2 memory speed shared latency                                   # in a booking
```

## The changes of the method

**2026-12-20, after the first review of the results: the wall time of the generation phase.**

- The cause: the first definition started the phase at the first text that the client got. That text comes after the generation start of the engine.
  Thus the phase was too short, and the total rates and the gains were too high.
  In all 18 runs, the phase was shorter than the generation time of the longest stream.
- The corrected definition: the generation start of a call is its end less its generation time (`end_s` less `predicted_ms`).
  The phase goes from the earliest generation start to the latest end.
- The check: the review compared this estimate with the time stamps of the engine log for all 18 runs. The largest difference was below 0.005 seconds.
- The effect: the median gains on the engine with 4 slots changed from 1.74, 2.06 and 2.12 to 1.66, 1.94 and 2.02. No row changed. The script calculates the tables again from the same rows.
- The total prompt rate keeps the first received text as its end. Its column now says so.
- The speed table now has one line for each slot, and the derived line gives four digits.
- The latency values keep the arrival times at the client.

**2026-12-20, after the code scan of the pull request: no change of the method.**
The script now refuses an engine that reports fewer than 1 or more than 8 slots. Four other edits changed the form of the code only.

The measuring commands of the script did not change in another way. To run the measurement again, use the method commit: the guide texts of the prompts changed later.

## The results

All rows are of 2026-12-20. The numeric rows are in [`data/multi-call-cost`](data/multi-call-cost).
Each table gives the lowest, the median and the highest value as `lowest / median / highest`, if it does not say a different thing.

### The runs

| Run | Booking | Minutes booked | Rows (UTC) |
|---|---|---:|---|
| `silence` | None | - | 09:31:41 (the start of the 9 runs; the last run ended at 09:36:49) |
| Engine with 4 slots: `memory`, `speed`, `shared`, `fields` | `gpu-X543S8` | 40 | 09:36:01 to 09:57 |
| Engine with 2 slots: `memory`, `speed`, `shared`, `latency` | `gpu-UCK57B` | 75 | 10:01:33 to 10:37:52 |
| Pilot, 4 slots (no row used) | `gpu-UZG7TT` | 25 | Before the commit |
| Pilot, 2 slots (no row used) | `gpu-QEKM98` | 18 | Before the commit |

The commands that ran, from the agent host and on the development server. The folder `gf1318-multi-call` held the driver and the files of the commit:

```bash
python3 repo/scripts/research/multi_call_cost.py silence --folder "$PWD"
gemba-gpu-run --minutes 40 --on-vm -- gf1318-multi-call/engine.sh 4 memory speed shared fields
gemba-gpu-run --minutes 75 --on-vm -- gf1318-multi-call/engine.sh 2 memory speed shared latency
python3 scripts/research/multi_call_cost.py tables docs/reports/4.0/data/multi-call-cost
```

The engine, read from the container of each run:

- The build line of `/props` (`build_info`): `b1-1579b02`, on the two engines.
- The model check gave `OK` before each engine start.
- `/proc/1/environ` gave `LLAMA_ARG_CACHE_RAM=0` on the two engines.
- The command line of the engine with 4 slots, from `/proc/1/cmdline`:
  `/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 131072 -ctk f16 -ctv f16 --parallel 4 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja`
- The command line of the engine with 2 slots is the same, but with `-c 65536` and `--parallel 2`.

### The card memory

The prompt of a slot had 19,743 to 19,745 tokens.

| Engine | After the engine start | After a prompt in each slot |
|---|---:|---:|
| 2 slots | 10,393 MiB | 10,411 MiB |
| 4 slots | 12,697 MiB | 12,715 MiB |

The engine with 4 slots uses 2,304 MiB more than the engine with 2 slots. That is 1,152 MiB for each slot of 32,768 tokens.
The prompts added 18 MiB on each engine. The value was the same after the first prompt and after the last prompt.

### The parallel speed

The prompt had about 4,330 tokens. Each stream generated 1,024 tokens.
The total rate of generation and the gain use the corrected generation phase.
The total prompt rate ends at the first text that the client got from the last stream.

The engine with 4 slots:

| Streams | Runs | Generated tokens per second, each stream | In total | Gain `s` | Prompt tokens per second, each stream | In total, to the first received text | Streams below 1,024 tokens |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 45.5 / 45.5 / 45.5 | 45.5 / 45.5 / 45.5 | 1.00 / 1.00 / 1.00 | 1522 / 1543 / 1550 | 1475 / 1499 / 1499 | 0 |
| 2 | 3 | 37.7 / 38.8 / 40.0 | 75.2 / 75.7 / 75.9 | 1.65 / 1.66 / 1.67 | 941 / 967 / 988 | 1465 / 1473 / 1483 | 0 |
| 3 | 3 | 29.5 / 32.2 / 34.0 | 88.0 / 88.2 / 89.0 | 1.93 / 1.94 / 1.96 | 715 / 981 / 991 | 1454 / 1457 / 1464 | 0 |
| 4 | 3 | 23.1 / 25.6 / 27.8 | 91.8 / 91.9 / 92.4 | 2.02 / 2.02 / 2.03 | 709 / 837 / 980 | 1425 / 1429 / 1439 | 0 |

Each slot of the engine with 4 slots, three runs for each line:

| Streams | Slot | Generated tokens per second of the slot in the runs |
| ---: | ---: | ---: |
| 1 | 0 | 45.5 / 45.5 / 45.5 |
| 2 | 0 | 37.7 / 38.0 / 38.1 |
| 2 | 1 | 39.6 / 39.9 / 40.0 |
| 3 | 0 | 29.5 / 29.6 / 29.8 |
| 3 | 1 | 32.1 / 32.2 / 32.4 |
| 3 | 2 | 33.6 / 33.6 / 34.0 |
| 4 | 0 | 23.1 / 23.1 / 23.3 |
| 4 | 1 | 24.7 / 24.7 / 24.8 |
| 4 | 2 | 26.4 / 26.5 / 26.6 |
| 4 | 3 | 27.7 / 27.7 / 27.8 |

The engine with 2 slots:

| Streams | Runs | Generated tokens per second, each stream | In total | Gain `s` | Prompt tokens per second, each stream | In total, to the first received text | Streams below 1,024 tokens |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 44.5 / 45.2 / 45.5 | 44.5 / 45.2 / 45.5 | 0.98 / 1.00 / 1.01 | 1508 / 1535 / 1545 | 1460 / 1491 / 1501 | 0 |
| 2 | 3 | 36.4 / 38.2 / 40.0 | 72.5 / 75.6 / 76.0 | 1.60 / 1.67 / 1.68 | 913 / 962 / 987 | 1424 / 1481 / 1487 | 0 |

Each slot of the engine with 2 slots:

| Streams | Slot | Generated tokens per second of the slot in the runs |
| ---: | ---: | ---: |
| 1 | 0 | 44.5 / 45.2 / 45.5 |
| 2 | 0 | 36.4 / 37.9 / 38.1 |
| 2 | 1 | 38.2 / 39.8 / 40.0 |

In each run with 2 or more streams, a slot with a higher number had a higher rate.

### The shared prompt

The prompt had 9,905 or 9,906 tokens. Each request got the HTTP status 200. No function failed or was absent.
Each reply generated 256 tokens, which is the output limit, and each reply had reasoning text only.
Thus the byte comparison is a comparison of the first 256 tokens of the reasoning.
"Equal" is the count of replies that are byte-equal to the single reply. The wall time of separate calls is the end of the last call.
The alias `n` ran only without `stream`. Only `n_cmpl` ran with and without `stream`.

| Engine | Scenario | `stream` | Choices | Slots that worked | Prompt tokens of each slot in the final timing line | Wall time, s | Equal | Different replies |
|---|---|---|---:|---|---:|---:|---|---:|
| 4 slots | 1 separate call | yes | 1 | 0 | 9,906 | 11.9 | the single reply | 1 |
| 4 slots | 2 separate calls | yes | 1 each | 0, 1 | 9,906 | 19.2 | 0 of 2 | 1 |
| 4 slots | 3 separate calls | yes | 1 each | 0, 1, 2 | 9,906 | 27.0 | 0 of 3 | 2 |
| 4 slots | 4 separate calls | yes | 1 each | 0, 1, 2, 3 | 9,906 | 35.1 | 0 of 4 | 3 |
| 4 slots | `n_cmpl` 2 | yes | 2 | 0, 1 | 9,906 | 12.7 | 0 of 2 | 1 |
| 4 slots | `n_cmpl` 2 | no | 2 | 2, 3 | 9,906 | 12.7 | 0 of 2 | 1 |
| 4 slots | `n_cmpl` 3 | yes | 3 | 0, 1, 2 | 9,906 | 14.0 | 0 of 3 | 1 |
| 4 slots | `n_cmpl` 3 | no | 3 | 3, 0, 1 | 9,906 | 18.9 | 1 of 3 | 2 |
| 4 slots | `n_cmpl` 4 | yes | 4 | 2, 0, 1, 3 | 9,906 | 20.0 | 0 of 4 | 1 |
| 4 slots | `n_cmpl` 4 | no | 4 | 2, 0, 1, 3 | 9,906 | 19.8 | 0 of 4 | 1 |
| 4 slots | `n` 2 | no | 2 | 2, 0 | 9,906 | 18.1 | 2 of 2 | 1 |
| 4 slots | `n_cmpl` 2, temperature 0.8, one seed | yes | 2 | 1, 3 | 9,906 | 18.2 | - | 2 |
| 4 slots | `n_cmpl` 2, temperature 0.8, no seed | yes | 2 | 2, 0 | 9,906 | 18.1 | - | 2 |
| 2 slots | 1 separate call | yes | 1 | 0 | 9,905 | 12.1 | the single reply | 1 |
| 2 slots | 2 separate calls | yes | 1 each | 0, 1 | 9,905 | 19.8 | 0 of 2 | 2 |
| 2 slots | `n_cmpl` 2 | yes | 2 | 0, 1 | 9,905 | 13.0 | 0 of 2 | 1 |
| 2 slots | `n_cmpl` 2 | no | 2 | 0, 1 | 9,905 | 13.0 | 0 of 2 | 1 |
| 2 slots | `n` 2 | no | 2 | 0, 1 | 9,905 | 13.1 | 0 of 2 | 1 |
| 2 slots | `n_cmpl` 2, temperature 0.8, one seed | yes | 2 | 0, 1 | 9,905 | 13.1 | - | 2 |
| 2 slots | `n_cmpl` 2, temperature 0.8, no seed | yes | 2 | 0, 1 | 9,905 | 13.2 | - | 2 |

**The byte comparison at temperature 0.** Of the 11 replies of separate parallel calls, 0 were equal to the single reply.
Of the 26 children of `n_cmpl` and `n` requests, 3 were equal and 23 were not.

**The prompt read of an `n_cmpl` request.** The final timing line of the engine log gives the full prompt count for the parent slot and for each child slot.
This count is not proof that each slot processed the prompt.
The engine log has lines of prompt progress. There are 14 parent requests and 20 children in the two logs.
Each parent has five progress lines. Each child has zero.
The script keeps one prompt time for a request, thus the reply cannot prove one prompt read alone.
That time was 6.12 to 6.27 seconds. The single call had 6.14 and 6.24 seconds.
With separate calls, each call gave a prompt time of 7.5 to 10.1 seconds.

**The reuse of a stored prompt.** Request A read 9,909 to 9,911 prompt tokens in 6.13 to 6.23 seconds. The values of request B, four runs for each case (two on each engine):

| Case | `cache_n` | `prompt_n` | `prompt_ms` | Lines `restored context checkpoint` | Lines `forcing full prompt re-processing` |
|---|---:|---:|---:|---:|---:|
| Same slot | 9,904 to 9,906 | 17 | 326 to 419 | 0 | 0 |
| Other slot | 0 | 9,921 to 9,922 | 6,140 to 6,190 | 0 | 0 |
| Same slot after an erase | 0 | 9,922 | 6,134 to 6,178 | 0 | 0 |

On the same slot, the effective rate was 23,639 / 29,330 / 30,347 reused tokens per second: `cache_n` by the prompt seconds of B.
The prompt seconds include the 17 new tokens.
In one row (`shared-2.jsonl`, the first run on the same slot), the log window of B also holds the timing line of request A. The entry with 17 prompt tokens is B.

### The request fields

The prompt had 4,328 tokens. Each request got the HTTP status 200.

| Request | Prompt tokens | Reasoning tokens | Generated tokens | Seconds to the first visible token |
|---|---:|---:|---:|---:|
| Control | 4,328 | 1,048 | 1,461 | 26.0 |
| `reasoning` `{"effort": "low"}` | 4,328 | 1,048 | 1,461 | 26.0 |
| `reasoning` `{"effort": "high"}` | 4,328 | 1,048 | 1,461 | 25.9 |
| `reasoning_effort` `none` | 4,330 | 0 | 308 | 2.8 |
| `reasoning_effort` `low` | 4,328 | 1,048 | 1,461 | 26.0 |
| `reasoning_effort` `high` | 4,328 | 1,048 | 1,461 | 26.0 |
| `reasoning_budget_tokens` 0 | 4,328 | 0 | 431 | 2.9 |
| `reasoning_budget_tokens` 256 | 4,328 | 255 | 675 | 8.5 |
| `reasoning_budget_tokens` 1,024 | 4,328 | 1,023 | 1,426 | 25.5 |

`/props` showed the two lists of the chat template. `reasoning_effort_levels` is empty and `reasoning_effort_rejected` is empty.

**Two temperatures.** `GET /slots` gave temperature 0.0 for slot 0 and 1.5 for slot 1 during the calls.
The temperature 0 reply was not byte-equal to the reply of the control: it had 1,439 generated tokens, and the control had 1,461.
The two replies were different.

### The latency

The selection gave 4 requests of the kind "12 new tasks" and 4 requests of the kind "24 first tasks".
Each of the 64 calls got the HTTP status 200. Three calls ended at the output limit of 4,096 tokens: two of b2 and one of b1.
Three calls gave no visible token: one of a2, one of b2 and one of b1. The seconds to the first visible token are of the other calls.
Ten calls gave no reasoning token: four of b1 and six of b2. The seconds to the first reasoning token are of the other calls.
"Seconds of the group" is the time from the send to the end of the last call of the group.

| Group | Kind of task | Calls | Status 200 | Prompt tokens read | Reused | Generated tokens | Reasoning tokens | Seconds of the group | To the first reasoning token | To the first visible token |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| a1 | 12 new tasks | 4 | 4 | 7768 / 10694 / 12056 | 0 / 0 / 0 | 62 / 600 / 865 | 43 / 350 / 602 | 6.3 / 20.6 / 25.9 | 5.0 / 6.8 / 7.8 | 6.0 / 15.2 / 20.0 |
| a1 | 24 first tasks | 4 | 4 | 5955 / 9804 / 12215 | 0 / 0 / 0 | 97 / 388 / 888 | 63 / 294 / 386 | 9.8 / 14.1 / 24.8 | 3.9 / 6.2 / 7.7 | 9.2 / 12.5 / 13.2 |
| a1 | all | 8 | 8 | 5955 / 10694 / 12215 | 0 / 0 / 0 | 62 / 506 / 888 | 43 / 310 / 602 | 6.3 / 17.8 / 25.9 | 3.9 / 6.8 / 7.8 | 6.0 / 12.9 / 20.0 |
| a2 | 12 new tasks | 8 | 8 | 7768 / 10694 / 12056 | 0 / 0 / 0 | 79 / 480 / 1271 | 27 / 190 / 1250 | 13.3 / 31.2 / 42.9 | 5.7 / 9.6 / 16.0 | 11.0 / 18.2 / 26.1 |
| a2 | 24 first tasks | 8 | 8 | 5955 / 9804 / 12215 | 0 / 0 / 0 | 57 / 380 / 1692 | 29 / 154 / 1669 | 11.8 / 26.6 / 57.1 | 5.7 / 8.9 / 15.6 | 10.3 / 16.4 / 56.8 |
| a2 | all | 16 | 16 | 5955 / 10694 / 12215 | 0 / 0 / 0 | 57 / 480 / 1692 | 27 / 154 / 1669 | 11.8 / 29.4 / 57.1 | 5.7 / 9.3 / 16.0 | 10.3 / 18.2 / 56.8 |
| b1 | 12 new tasks | 4 | 4 | 7921 / 11010 / 12488 | 0 / 0 / 0 | 389 / 1144 / 2056 | 0 / 808 / 1927 | 16.6 / 31.4 / 52.7 | 5.2 / 6.1 / 7.0 | 7.2 / 24.5 / 50.0 |
| b1 | 24 first tasks | 4 | 4 | 6016 / 10476 / 12792 | 0 / 0 / 0 | 746 / 1968 / 4096 | 0 / 866 / 4093 | 22.1 / 49.5 / 99.7 | 4.0 / 6.1 / 8.2 | 5.7 / 7.9 / 42.2 |
| b1 | all | 8 | 8 | 6016 / 11010 / 12792 | 0 / 0 / 0 | 389 / 1836 / 4096 | 0 / 808 / 4093 | 16.6 / 45.0 / 99.7 | 4.0 / 6.1 / 8.2 | 5.7 / 8.1 / 50.0 |
| b2 | 12 new tasks | 8 | 8 | 54 / 250 / 435 | 7765 / 10690 / 12053 | 196 / 748 / 4096 | 0 / 226 / 4093 | 26.0 / 54.4 / 94.3 | 1.2 / 1.6 / 1.6 | 1.4 / 5.2 / 38.6 |
| b2 | 24 first tasks | 8 | 8 | 61 / 278 / 849 | 5952 / 9802 / 12210 | 446 / 1326 / 4096 | 0 / 659 / 2217 | 16.8 / 51.1 / 99.0 | 1.0 / 1.5 / 1.6 | 1.6 / 18.0 / 53.9 |
| b2 | all | 16 | 16 | 54 / 250 / 849 | 5952 / 10690 / 12210 | 196 / 952 / 4096 | 0 / 447 / 4093 | 16.8 / 51.1 / 99.0 | 1.0 / 1.5 / 1.6 | 1.4 / 9.1 / 53.9 |
| c1 | 12 new tasks | 4 | 4 | 8024 / 11113 / 12835 | 0 / 0 / 0 | 253 / 744 / 1911 | 196 / 383 / 1723 | 10.8 / 24.1 / 49.8 | 5.2 / 7.2 / 8.3 | 10.1 / 16.0 / 45.8 |
| c1 | 24 first tasks | 4 | 4 | 6027 / 10699 / 12799 | 0 / 0 / 0 | 137 / 1256 / 2434 | 107 / 386 / 1651 | 7.0 / 35.0 / 62.0 | 4.0 / 6.9 / 8.3 | 6.5 / 15.8 / 44.8 |
| c1 | all | 8 | 8 | 6027 / 11113 / 12835 | 0 / 0 / 0 | 137 / 744 / 2434 | 107 / 386 / 1723 | 7.0 / 24.1 / 62.0 | 4.0 / 7.2 / 8.3 | 6.5 / 15.8 / 45.8 |
| c2 | 12 new tasks | 4 | 4 | 258 / 422 / 777 | 7766 / 10692 / 12058 | 584 / 1036 / 2280 | 476 / 664 / 2092 | 13.4 / 23.9 / 51.6 | 0.7 / 0.9 / 1.0 | 11.2 / 15.8 / 47.6 |
| c2 | 24 first tasks | 4 | 4 | 70 / 721 / 933 | 5957 / 9804 / 12213 | 153 / 1282 / 1935 | 123 / 978 / 1666 | 3.7 / 29.5 / 43.8 | 0.4 / 1.0 / 1.1 | 3.2 / 22.9 / 38.2 |
| c2 | all | 8 | 8 | 70 / 516 / 933 | 5957 / 10692 / 12213 | 153 / 1036 / 2280 | 123 / 664 / 2092 | 3.7 / 23.9 / 51.6 | 0.4 / 1.0 / 1.1 | 3.2 / 15.8 / 47.6 |

Derived, not measured as one reply. It is the sum of three medians:
the seconds of a2, the seconds of b2, and the seconds to the first visible token of c2.
29.4245 + 51.1345 + 15.8010 = 96.36 seconds. The table shows these medians with one digit.
The median to the first visible token of one candidate call (a1) is 12.9 seconds.

### The silence

| Form of the silence | Silent minutes | Did the client wait to the end | Second of the close | New requests | Exit status | Second of the exit |
|---|---:|---|---|---:|---:|---:|
| No bytes | 1 | yes | no close | 0 | 0 | 69.3 |
| No bytes | 3 | yes | no close | 0 | 0 | 185.6 |
| No bytes | 5 | yes | no close | 0 | 0 | 306.0 |
| Comment line | 1 | yes | no close | 0 | 0 | 69.5 |
| Comment line | 3 | yes | no close | 0 | 0 | 185.7 |
| Comment line | 5 | yes | no close | 0 | 0 | 305.8 |
| Status line as reasoning | 1 | yes | no close | 0 | 0 | 69.2 |
| Status line as reasoning | 3 | yes | no close | 0 | 0 | 186.0 |
| Status line as reasoning | 5 | yes | no close | 0 | 0 | 305.4 |

Each run had 2 requests: the title request and the request with tools. Only OpenCode 2.2.7 was measured.

## The values for a cost model

| Value | Meaning | Measured |
|---|---|---|
| `p`, read | Prompt tokens per second that one stream reads | 1,543 (median, about 4,330 tokens); 1,613 (9,906 tokens in 6.14 s) |
| `p`, from cache | Effective rate of reused prompt tokens on the same slot. The time includes 17 new tokens. | 23,639 / 29,330 / 30,347 tokens per second (0.33 to 0.42 s for 9,905 tokens) |
| `r` | Generated tokens per second of one stream | 45.5 (4 slots), 45.2 (2 slots) |
| `s` for 2 streams | Total rate by the rate of one stream | 1.66 (4 slots), 1.67 (2 slots) |
| `s` for 3 streams | The same | 1.94 |
| `s` for 4 streams | The same | 2.02 |
| Card memory for each slot | A slot of 32,768 tokens with f16 caches | 1,152 MiB |
| Time to the first visible token, one candidate call | Group a1, median of 8 requests | 12.9 s (6.0 to 20.0) |
| Time to the first visible token, two candidates, two criticism calls, one synthesis call | Derived from medians | 96.4 s |

## Observed

- The total rate of generation grew with each stream, but less each time. The median gain was 1.66, 1.94 and 2.02 for 2, 3 and 4 streams.
- The rate of a stream fell from 45.5 tokens per second with one stream to 23.1 to 27.7 with four streams. The slots were not equal: slot 0 was the slowest.
- The total rate of prompt reading stayed between 1,424 and 1,501 tokens per second for 1 to 4 streams.
- `n_cmpl` gave the asked count of choices with and without `stream`, with tools, on the two engines. The alias `n` gave 2 choices without `stream`.
- An `n_cmpl` 2 request on neighbour slots took 12.7 to 13.2 seconds. Two separate calls took 19.2 and 19.8 seconds. The single call took 11.9 and 12.1 seconds.
- On the engine with 4 slots, the two `n_cmpl` 2 requests on the slot pairs 0, 1 and 2, 3 took 12.7 seconds.
  Three requests of two choices used the pairs 2, 0 and 1, 3: two `n_cmpl` requests and the `n` request. They took 18.1 to 18.2 seconds.
  The request did not name the slots: the engine selected them.
- At temperature 0 with one seed, 3 of 37 parallel replies were byte-equal to the single reply, in their first 256 reasoning tokens.
  The 3 equal replies were children: 3 of 26. Of the separate parallel calls, 0 of 11 were equal.
- The children of one `n_cmpl` or `n` request at temperature 0 were equal to each other in 9 of 10 requests.
- At temperature 0.8, the two children of an `n_cmpl` request were different, with one seed and with no seed.
- A request with an added end reused the prompt only on the same slot with no erase between. On a different slot, the engine read the full prompt again.
- The `reasoning` object and `reasoning_effort` `low` and `high` gave the same token counts as the control.
- `reasoning_effort` `none` changed the request: 4,330 prompt tokens against 4,328, 0 reasoning tokens against 1,048, and 308 generated tokens against 1,461.
- `reasoning_budget_tokens` 0, 256 and 1,024 gave 0, 255 and 1,023 reasoning tokens.
- Each slot kept its own temperature when two requests ran at the same time.
- In groups b2 and c2, the calls reused 5,952 to 12,213 prompt tokens of the call before them on the same slot.
  The first reasoning token came after 0.4 to 1.6 seconds. In the groups after an erase, it came after 3.9 to 8.3 seconds. Ten calls with no reasoning token are not in these times.
- The OpenCode client 2.2.7 waited to the end in 9 of 9 runs, also with no bytes for 5 minutes.

## Established

- The engine at this pin has the function `n_cmpl`: one request gives N completions.
- An `n_cmpl` request processes the prompt on the parent slot only. The evidence is the engine log: five progress lines for each of 14 parents and zero for each of 20 children.
  The wall time agrees with it: it is near the time of the single call.
- A slot of 32,768 tokens costs 1,152 MiB of card memory with these settings. The memory is reserved at the engine start: a prompt of about 19,744 tokens in each slot added 18 MiB in total.
- The effort values `low` and `high` change no token count, in the two field forms. `/props` shows empty lists of effort levels for this chat template.
- `reasoning_effort` `none` and `reasoning_budget_tokens` 0 stop the reasoning. `reasoning_budget_tokens` limits the reasoning tokens.
- Parallel work on the engine changes the bytes of a temperature 0 reply. Thus a byte comparison of a parallel reply with a single reply is not a valid check on this engine.
- The prompt cache is for each slot. An erase removes it.

## Not established

- The cause of the smaller gain for 3 and 4 streams, and the cause of the different rates of the slots. This report measured the rates, not the causes.
- The cause of the longer time on the slot pairs 2, 0 and 1, 3. It agrees with the earlier measurement of non-neighbour slots.
  But this report has only three such requests of two choices, and it did not control the slot pair.
- Why 3 of 37 parallel replies were byte-equal to the single reply and the others were not.
- If the visible text of parallel replies at temperature 0 is different. The compared replies had reasoning text only.
- The cost of a full reply with several calls as one run. The 96.4 seconds are a sum of medians of groups.
- If a different client, or a different version of OpenCode, waits during a silence.
- If the engine log lines of context checkpoints occur with other prompts. They did not occur in these 12 reuse runs.

## The limits

- One card, one engine build, one model file, one day. Three runs for each speed value, 8 stored requests for the latency.
- The latency calls have stand-in instructions. They measure the size of a call only. A later stage fixes its own wording.
- No output was graded, and no person read a reply text. This report makes no statement about the correctness of a reply.
- The times of generation depend on how many tokens the model generates. The generated tokens of a group went from 57 to 4,096.
- The reasoning tokens are of the first choice of a reply.
- The generation start of a call is an estimate from the times of the engine, not a time stamp.
- The private reply texts and the engine logs stay in the folder `gf1318-multi-call` on the development server.
- This report gives no verdict on a method or a mechanism, and it starts no later stage.

## What was not measured

| Thing | Cause |
|---|---|
| Non-neighbour slots in the `speed` command | [The measurement of two sessions](agent-slot-two-sessions.md) measured them before. |
| The alias `n` with `stream` | The method ran the alias one time on each engine, without `stream`. |
| The newest llama.cpp | The item measures only the registered engine. |
| A client other than OpenCode 2.2.7 | The item measures only this client. |
| `reasoning_effort_levels` with values | The lists of `/props` are empty for this template. |
| The quality of a candidate, a criticism or a synthesis | The item measures the cost only. |
