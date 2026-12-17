# Agent slot of two sessions with long prompts

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
The endpoint sends the agent calls of all sessions to slot 0. Slot 1 gets only the title requests.
[The measurement of two sessions](agent-slot-two-sessions.md) kept this choice.
Its prompts had about 4,000 to 6,000 tokens, and the host prompt cache of the engine was on.

The host prompt cache is a store of the engine in host memory. ATLAS now turns it off with `LLAMA_ARG_CACHE_RAM=0`.
Thus a session that returns to slot 0 after another session processes its complete prompt again:
17.5 seconds at the median for about 26,000 tokens ([the memory of the host prompt cache](host-prompt-cache-memory.md)).

The hypothesis is: two sessions with long prompts now pay this time on almost each turn, while slot 1 has no work between titles.
The question is: with two engine slots, is one slot for each session faster for these two sessions?

The design reference is Part 3, section 3.15 of the 4.0 plan: one slot for each session.
This report measures the question. It does not change the endpoint.

## The rule

This section and [the method](#the-method) were committed before the first booking.

| Scenario | Requests of the client |
|---|---|
| S5 | Sessions A and B start at the same time, each in its own thread. Each session sends three agent turns in sequence. No title. The endpoint selects the slot. |
| S6 | S5, and each request names the slot of its session in `id_slot`: slot 0 for A, slot 1 for B. |

### The runs

One engine has two slots of 32,768 tokens and `LLAMA_ARG_CACHE_RAM=0`.
One endpoint program has the default settings of the branch commit.
There are three runs of S5 and S6, in the order S5 S6, S6 S5, S5 S6. The script erases all slots before each scenario.

The value of a run is the total wall time of S5 and of S6:
the time from the first request of the scenario to the end of its last reply.

### A valid run

A run is valid when all these lines are true:

- S5 and S6 each have exactly six agent calls.
- The first turn of each session has 22,000 to 28,000 prompt tokens (`cache_n` plus `prompt_n`), and no turn has more than 31,000.
- In S6, A ran on slot 0 and B ran on slot 1.

An invalid run gives no result.
When the token range is the cause, `--own-chars` changes, the report says so, and all three runs occur again. This occurs one time at most.
When another cause makes a run invalid, that run occurs again in a new booking, with the same order of its scenarios. This occurs one time at most for each run.
The report names each invalid run.

### The lines

- (a) Slot: in S5, each call ran on slot 0.
- (b) Loss: the median total of S5 is more than 10 % above the median total of S6, and each of the three S5 totals is above each of the three S6 totals.
- (c) Observation only, for the cause: in each run, the turns 2 and 3 of the two sessions together processed (`prompt_n`) more than two times as many tokens in S5 as in S6.

### The decision

- (a) false: no decision. The done report of this work gives a new item for the defect.
- (b) true: a new work item builds one slot for each session at two slots or more, with a switch.
- (b) false: no new item. All sessions keep slot 0. The report says in plain words that the hypothesis is not supported.

The 10 % of line (b) is the line of [the measurement of two sessions](agent-slot-two-sessions.md). No measurement gave it.

The rule of that measurement gave no new item for a loss at two slots, because slot 1 is the slot of the title.
This rule gives one, for two reasons. Two slots are the release configuration, so a loss there is a loss for the user.
With the host prompt cache off, a session can no longer get its prompt back after the other session used slot 0.
The title stays a risk: it goes to slot 1 and can remove the prompt of the session there. Thus the new item must also measure a title.

## The method

| Item | Value |
|---|---|
| Image | `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, with its own entrypoint |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Context | 65,536 tokens, two slots of 32,768 tokens |
| Script | `scripts/eval/slot_choice.py` of the commit that adds this section |
| Endpoint | `services/proxy/cmd/atlas-endpoint` of the same commit, built with Go 1.26.11 and `CGO_ENABLED=0` |
| `--own-chars` | 70000 |

**The prompts.** All text comes from tracked files of this repository. The system message is the same for the two sessions.
The first user message of each session has the task line and then the first 70,000 characters of the session's own text.
The text of A is `docs/guides/CONFIGURATION.md`. The text of B is `docs/guides/SETUP.md` and then `docs/guides/OPERATIONS.md`.
Each later turn adds one tool result of about 1,000 tokens. The output limit of each call is 1,024 tokens.

The tokenizer of the engine counted these prompts before the first booking, on the CPU and with no generation:
23,773 tokens for turn 1 and 26,171 for turn 3 of A, 24,653 for turn 1 and 26,908 for turn 3 of B.

**The readings.** A recorder between the endpoint and the engine writes one row for each engine call.
The slot comes from the task log of the engine.
The wait of a call is its wall time minus `prompt_ms` minus `predicted_ms`.

**The driver.** This script runs on the GPU server in one booking.
Its folder holds `atlas-endpoint` and, in `repo`, the files of the commit.

```bash
#!/usr/bin/env bash
# One engine with two slots and no host prompt cache, then three runs of the measurement script.
set -euo pipefail
cd "$(dirname "$0")"
image=ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7
model=/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf
engine=http://127.0.0.1:18191
mkdir -p slots out
date -u +%FT%TZ > out/started.txt
cleanup() {
    docker logs gf1191-engine > out/engine-full.log 2>&1 || true
    docker rm -f gf1191-engine > /dev/null || true
}
trap cleanup EXIT
docker run -d --name gf1191-engine --gpus all -p 127.0.0.1:18191:8080 --user "$(id -u):$(id -g)" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=65536 -e PARALLEL_SLOTS=2 \
  -e SLOT_SAVE_PATH=/slots -e LLAMA_ARG_CACHE_RAM=0 \
  -v "$model:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" -v "$PWD/slots:/slots" "$image" > /dev/null
curl -fsS --retry 180 --retry-all-errors --retry-delay 1 "$engine/health" > /dev/null
curl -fsS "$engine/props" > out/props.json
docker exec gf1191-engine cat /proc/1/cmdline | tr '\0' ' ' > out/engine-command.txt
docker exec gf1191-engine cat /proc/1/environ | tr '\0' '\n' | grep '^LLAMA_ARG_CACHE_RAM=' > out/engine-cache-setting.txt
docker logs -f gf1191-engine > engine.log 2>&1 &

measure() {  # The run number, then the scenarios in their order.
    local run=$1
    shift
    python3 repo/scripts/eval/slot_choice.py --endpoint-binary ./atlas-endpoint --engine "$engine" --slots 2 \
      --engine-log engine.log --out "out/run-$run.jsonl" --own-chars 70000 --scenarios "$@"
    echo "run $run ($*): $(wc -l < "out/run-$run.jsonl") rows"
}
measure 1 S5 S6
measure 2 S6 S5
measure 3 S5 S6
```
