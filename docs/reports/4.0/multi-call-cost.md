# The cost of a reply with several model calls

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

This section was committed before the first measured row. Each measured row has a save time after that commit.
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
- The engine with 4 slots: 1 stream on slot 0, 2 streams on slots 0 and 1, 3 streams on slots 0 to 2, 4 streams on slots 0 to 3. The engine with 2 slots: 1 stream and 2 streams.
- There are three runs of each count of streams. An erase comes before each run of each count.

The values:

- Generated tokens per second of a stream: `predicted_n` by `predicted_ms` of the engine.
- Generated tokens per second in total: all generated tokens by the wall time of the generation phase. This phase goes from the first token of the first stream to the end of the last stream.
- Prompt tokens per second of a stream: `prompt_n` by `prompt_ms`. In total: all prompt tokens by the time from the send to the first token of the last stream.
- The gain `s` of N streams: the total rate of a run by the median total rate of one stream on the same engine.

Non-neighbour slots are not measured here. [The measurement of two sessions](agent-slot-two-sessions.md) measured them before:
at four slots, the slot pairs 0 and 3, and 1 and 3, decoded at about half the speed of the pairs 0 and 1, and 1 and 2.

### The shared prompt (`shared`)

One prompt of 8,000 tokens or more, with one tool, temperature 0, seed 1318001 and an output limit of 256 tokens. An erase comes before each scenario.
The requests go to `/v1/chat/completions`.

| Scenario | Requests |
|---|---|
| N separate calls | N equal requests at the same time on slots 0 to N-1, for N from 1 to the count of slots. The reply for N = 1 is "the single reply". |
| `n_cmpl` N | One request with `n_cmpl` N and no `id_slot`, for N from 2 to the count of slots. One time with `stream` and one time without. |
| `n` 2 | One request with the alias `n` 2, without `stream`. |
| `n_cmpl` 2 with a temperature | One request with `n_cmpl` 2 and temperature 0.8: one time with the seed and one time with no seed. |

For each scenario the row gives: the HTTP status, the count of choices, the wall time, and from the engine log the prompt tokens that each slot read and the tokens that it generated.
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

The row gives `cache_n`, `prompt_n` and `prompt_ms` of B, and the counts of the engine log lines `restored context checkpoint` and `forcing full prompt re-processing` during B.

### The request fields (`fields`)

One prompt of about 4,000 tokens, temperature 0, seed 1318001, slot 0, an output limit of 2,048 tokens. An erase comes before each request. The engine has 4 slots.

- The control has no reasoning field.
- `reasoning` as `{"effort": "low"}` and as `{"effort": "high"}`.
- `reasoning_effort` as `none`, `low` and `high`.
- `reasoning_budget_tokens` as 0, 256 and 1,024.

The row gives the HTTP status, the reasoning tokens and the generated tokens. The engine counts the reasoning tokens: the script sends the reasoning text to `/tokenize`.
The script also saves `reasoning_effort_levels` and `reasoning_effort_rejected` of the chat template, if `/props` shows them.

**Two temperatures.** Two requests with the prompt and the seed of the control go at the same time: temperature 0 on slot 0 and temperature 1.5 on slot 1.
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

For each group and kind of task the table gives the median, the lowest and the highest value of:
the prompt tokens that the engine read, the prompt tokens that it reused, the generated tokens, the reasoning tokens, the seconds of the group,
the seconds to the first reasoning token and the seconds to the first visible token. A visible token is a token of text or of a tool call.

One derived line gives the seconds to the first visible token of a reply with two parallel candidates, then two parallel criticism calls, then one synthesis call:
the median seconds of a2, plus the median seconds of b2, plus the median seconds to the first visible token of c2.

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
The row of a run gives: did the client wait to the end, at which second it closed the connection, the seconds of each new request with tools, the exit status and the second of the exit.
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

None.
