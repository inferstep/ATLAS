# One engine slot for each session

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
The endpoint sent the agent calls of all sessions to slot 0.
[The measurement with long prompts](agent-slot-long-prompts.md) showed the cost: with two slots, two sessions that ask at the same time took a median of 165,021 ms.
With one slot for each session, they took 84,263 ms. In that measurement the client named the slot.

The switch `SessionSlots` of the endpoint now selects the slot of a session. This report measures that switch.
The design reference is Part 3, section 3.15 of the 4.0 plan: one slot for each session.

## The rule of the endpoint

An agent call is an engine call of a request with tools, or of a summary request.
The endpoint keeps a table with one entry for each engine slot: the session that used it, and the order of the uses.
The rule applies when the engine has two or more slots and `AgentSlot` is on.

- A session that holds a slot keeps it for all its agent calls.
- A session with no slot takes the least recently used slot. A slot that no session used counts as the oldest. Between equal slots, the lowest number wins.
  The session that held the slot before loses it.
- The endpoint selects the slot one time for each client request, when the request arrives. The repair calls of the request use the same slot.
- A title request takes the least recently used slot. It does not change the table.
- A request that names `id_slot` keeps it.

With the switch off, each agent call goes to slot 0 and each title goes to slot 1.

Two results of the rule are known before the measurement:

- With two slots, a title beside two sessions uses the slot of one of them. It can wait for that session, and it removes the prompt of that session from the slot.
  With the switch off, such a title has slot 1 for itself.
- When a title arrives before any session holds a slot, it takes slot 0. The first agent call then also takes slot 0.
  It waits when the title still runs. In the endpoint logs of three earlier client measurements, none of 369 titles ran at the same time as an agent request.

## The rule of the measurement

This section and [the method](#the-method) were committed before the first booking.

| Scenario | Requests of the client |
|---|---|
| S1 | One session with three agent turns in sequence. The title request follows one second after the start of the first turn. |
| S2 | S1, and then a second session with the same requests. |
| S3 | One session with a title. Its third and fourth turns have the form of a session after a summary. |
| S5 | Sessions A and B start at the same time. Each session sends three agent turns in sequence. No title. |
| S7 | Session A starts. Session B starts one second later, and the title request of B follows one second after that. Each session sends three agent turns in sequence. |
| S8 | Sessions A, B and C start at the same time. Each session sends three agent turns in sequence. No title. |

### The runs

There are two endpoint programs from one commit. They differ only in the value of the switch.
One engine has two slots of 32,768 tokens and `LLAMA_ARG_CACHE_RAM=0`, with the image and the model file of [the measurement with long prompts](agent-slot-long-prompts.md#the-method).
There are three runs for each position, in the order off, on, on, off, off, on.
Each run has the scenarios S1, S2, S3, S5, S7, S8 with `--own-chars 70000`. The script erases all slots before each scenario.

The value of a scenario is its total wall time: the time from its first request to the end of its last reply.

### A valid run

- S5, S7 and S8 have 6, 6 and 9 agent calls of client turns. The report names a repair call. A repair call does not make a run invalid.
- In S5, S7 and S8, the first turn of each session has 22,000 to 28,000 prompt tokens (`cache_n` plus `prompt_n`), and no turn has more than 31,000.

An invalid run gives no result. It occurs again one time at most.
When the token range is the cause, `--own-chars` changes and all runs occur again.
The report names each invalid run.

### The lines

- (a) Slots, switch on: in S5, all calls of A ran on one slot and all calls of B ran on the other slot.
  In S1, S2 and S3, all agent calls of a session ran on one slot, and its title ran on the other slot.
- (b) Gain: the median S5 total with the switch off is more than 10 % above the median with the switch on,
  and each of the three totals with the switch off is above each of the three totals with the switch on.
- (c) Title beside a second session: the median S7 total with the switch on is not above the median with the switch off.
- (d) More sessions than slots: the median S8 total with the switch on is not more than 10 % above the median with the switch off.
- (e) One session at a time: for the sum of S1, S2 and S3 of a run, the median with the switch on is not more than 10 % above the median with the switch off.

The 10 % limits are choices of the plan of this work. No measurement gave them.

Observations with no line:

- (f) `cache_n`, `prompt_n` and `prompt_ms` of the first call of session B in S2, in both positions. This is the known cost of the rule:
  session B starts on another slot than session A, so it cannot reuse the start of the prompt that the two sessions share.
- (g) The wait of each title in S1, S2, S3 and S7: the wall time minus `prompt_ms` minus `predicted_ms`.
- (h) In S7, the tokens that A processed (`prompt_n`) in turn 2 and turn 3.

### The decision

- (a) false: the code has a defect. The work corrects it and repeats all runs, one time at most. If (a) is false again, the work deletes the mechanism.
- (a) to (e) true: the switch ships on.
- One of (b) to (e) false: the work deletes the mechanism.

## The method

| Item | Value |
|---|---|
| Image | `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, with its own entrypoint |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Context | 65,536 tokens, two slots of 32,768 tokens |
| Script | `scripts/eval/slot_choice.py` of the commit that adds this section |
| Endpoint, switch on | `services/proxy/cmd/atlas-endpoint` of the same commit, built with Go 1.26.11 and `CGO_ENABLED=0` |
| Endpoint, switch off | The same build, with `SessionSlots: false` in place of `SessionSlots: true` in `main.go` |
| `--own-chars` | 70000 |

**The prompts.** All text comes from tracked files of this repository. The system message is the same for all sessions.
In S5, S7 and S8, the first user message of each session has the task line and then the first 70,000 characters of the session's own text.
The text of A is `docs/guides/CONFIGURATION.md`. The text of B is `docs/guides/SETUP.md` and then `docs/guides/OPERATIONS.md`.
The text of C is `docs/guides/TROUBLESHOOTING.md` and then `docs/guides/SUPPORT_MATRIX.md`.
In S1, S2 and S3, the first user message has only the task line or the summary.
Each later turn adds one tool result of about 1,000 tokens. The output limit of each agent call is 1,024 tokens.

The tokenizer of the engine counted the long prompts before the first booking, on the CPU and with no generation:

| Session | Turn 1 | Turn 2 | Turn 3 |
|---|---:|---:|---:|
| A | 23,773 | 24,985 | 26,171 |
| B | 24,653 | 25,756 | 26,908 |
| C | 24,219 | 25,252 | 26,318 |

**The table in a run.** One endpoint process serves the six scenarios of a run, and each scenario has new sessions.
Thus the table keeps the sessions of the scenario before, and the first session of a scenario can get slot 1.
For this reason, the lines compare sessions and do not name slot numbers.

**The readings.** A recorder between the endpoint and the engine writes one row for each engine call.
The slot comes from the task log of the engine.

**The programs.** These commands build them in `services/proxy`:

```bash
export GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0
go build -buildvcs=false -o "$out/endpoint-on" ./cmd/atlas-endpoint
sed 's/SessionSlots:      true,/SessionSlots:      false,/' cmd/atlas-endpoint/main.go > "$out/main-off.go"
echo "{\"Replace\":{\"$PWD/cmd/atlas-endpoint/main.go\":\"$out/main-off.go\"}}" > "$out/overlay.json"
go build -buildvcs=false -overlay "$out/overlay.json" -o "$out/endpoint-off" ./cmd/atlas-endpoint
```

**The driver.** This script runs on the GPU server in one booking.
Its folder holds the two programs and, in `repo`, the files of the commit.
Each run has its own engine log, because the script finds the slot of a call by the prompt time.

```bash
#!/usr/bin/env bash
# One engine with two slots and no host prompt cache, then six runs of the measurement script.
set -euo pipefail
cd "$(dirname "$0")"
image=ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7
model=/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf
engine=http://127.0.0.1:18191
mkdir -p slots out
cleanup() {
    docker logs gf1205-engine > out/engine-full.log 2>&1 || true
    docker rm -f gf1205-engine > /dev/null || true
}
trap cleanup EXIT
docker run -d --name gf1205-engine --gpus all -p 127.0.0.1:18191:8080 --user "$(id -u):$(id -g)" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=65536 -e PARALLEL_SLOTS=2 \
  -e SLOT_SAVE_PATH=/slots -e LLAMA_ARG_CACHE_RAM=0 \
  -v "$model:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" -v "$PWD/slots:/slots" "$image" > /dev/null
curl -fsS --retry 180 --retry-all-errors --retry-delay 1 "$engine/health" > /dev/null
curl -fsS "$engine/props" > out/props.json
docker exec gf1205-engine cat /proc/1/cmdline | tr '\0' ' ' > out/engine-command.txt
docker exec gf1205-engine cat /proc/1/environ | tr '\0' '\n' | grep '^LLAMA_ARG_CACHE_RAM=' > out/engine-cache-setting.txt

measure() {  # The run number and the position of the switch.
    local run=$1 position=$2 started
    started=$(date -u +%FT%TZ)
    docker logs -f --since "$started" gf1205-engine > "out/engine-$run.log" 2>&1 &
    if python3 repo/scripts/eval/slot_choice.py --endpoint-binary "./endpoint-$position" --engine "$engine" --slots 2 \
      --engine-log "out/engine-$run.log" --out "out/run-$run-$position.jsonl" --own-chars 70000 --scenarios S1 S2 S3 S5 S7 S8
    then echo "run $run $position: complete, $started to $(date -u +%FT%TZ)" | tee -a out/runs.txt
    else echo "run $run $position: failed, $started to $(date -u +%FT%TZ)" | tee -a out/runs.txt
    fi
    kill $!  # Stop the log of this run.
}
measure 1 off
measure 2 on
measure 3 on
measure 4 off
measure 5 off
measure 6 on
```
