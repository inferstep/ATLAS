# Agent slot of two sessions with long prompts

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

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
[The report on the switch `SessionSlots`](session-slots.md) measures the endpoint with one slot for each session.
**Result: yes. The shared slot needed about two times as long.** See [the results](#the-results).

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

## The results

**Decision: line (b) is true. A new work item builds one slot for each session at two slots or more, with a switch.**
With one slot for each session (S6), the two sessions took a median of 84,263 ms.
With both sessions on slot 0 (S5), they took a median of 165,021 ms. This is 95.8 % more.
The measurement supports the hypothesis of this work.

### The conditions

- Script and endpoint: commit `03f34f72a52462bf6b9ff969709533bfcf596d18`, which registered the rule at 01:36:33 UTC on December 17, 2026.
  The Go code of this commit is the Go code of dev at `82b6bf57`. The SHA-256 of the program `atlas-endpoint` is `ff72592aa63d62559fb3d3f385d4b6f276b8d3e10929afba5d1e6b64e94538c6`.
- Booking: `gpu-S4WYZA` (45 minutes), the only booking of this work. The driver started at 02:24:19 UTC on December 17, 2026, and the last run ended at 02:37:18 UTC.
- Order: run 1 S5 S6, run 2 S6 S5, run 3 S5 S6. One engine process served the three runs.
- `--own-chars` was 70000. No run was invalid, so no run occurred again.
- One card, an RTX 5060 Ti with 16 GB. The image and the model file are those of [the method](#the-method). The SHA-256 of the model file was read on the server before the booking.
- `/props` of the engine: `total_slots` 2, `n_ctx` 32,768 for each slot, build `b1-1579b02`.
- `/proc/1/environ` of the engine gave `LLAMA_ARG_CACHE_RAM=0`.
- The engine command line from `/proc/1/cmdline`:

```text
/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja
```

The rows of each run are in [the numeric records](data/agent-slot-long-prompts/). They hold numbers and scenario names only.

### The lines of the rule

Each run is valid. The first turns had 23,772 to 24,656 prompt tokens, and no turn had more than 26,911.

| Line | Result |
|---|---|
| (a) Slot | True: each of the 18 calls of S5 ran on slot 0. |
| (b) Loss | True: the S5 median is 95.8 % above the S6 median, and the lowest S5 total is above the highest S6 total. |
| (c) Observation | True in each run: turns 2 and 3 of the two sessions processed 86,520 tokens in S5 and 4,661 in S6. |

| Run | S5 total, ms | S6 total, ms | S5, sum of `prompt_ms` | S6, sum of `prompt_ms` | S5, sum of `predicted_ms` | S6, sum of `predicted_ms` |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 161,493 | 84,263 | 92,282 | 56,331 | 69,067 | 104,562 |
| 2 | 167,650 | 80,346 | 91,279 | 54,456 | 76,260 | 100,422 |
| 3 | 165,021 | 85,700 | 91,214 | 56,363 | 73,629 | 102,439 |

In S5 only one call runs at a time, so the two sums together are almost the total.
In S6 the calls of the two sessions overlap in time, so the two sums together are more than the total.

### Observed

- In S5, each call after the first reused only the shared start of the prompt, 4,324 to 4,328 tokens. It processed the other 19,448 to 22,583 tokens.
- In S5, a call of turn 2 or 3 used 14,507 to 16,180 ms for its prompt. In S6 it used 1,279 to 1,469 ms.
- In S5, turns 2 and 3 of the two sessions used 61,143 to 61,732 ms for their prompts in one run. In S6 they used 5,515 to 5,629 ms.
- In S5, the first turn of the second session waited 39,016 to 40,289 ms. Each later call waited 17,022 to 37,281 ms.
- In S6, no call waited more than 1,856 ms.
- Each first reply had 1,024 tokens. In S6, its decoding was slower: 28,639 to 43,531 ms, beside 23,120 to 23,387 ms in S5.
  The prompt time of the first turn of B was also longer, 31,912 to 33,406 ms. The two first turns ran at the same time.
- The engine log has the warning `failed to mlock 582074368-byte buffer`: the engine could not lock this buffer in host memory.
  The earlier slot runs had the same kind of warning.

### Established

- With two slots, the host prompt cache off and these prompts, two sessions that ask at the same time need about two times as long on slot 0 as on their own slots.
- A session that returns to slot 0 after the other session processes its own part of the prompt again. Its own slot keeps that part.

### Not established

- The share of each cause in the difference. The sums show two parts: the prompts of turns 2 and 3, and calls that cannot overlap on one slot.
  No run changed only one of them. The difference of the prompt times of turns 2 and 3 is about 56 seconds, and the difference of the medians is about 81 seconds.
- The effect of a title. A title goes to slot 1 today and can remove the prompt of the session there. The new work item must measure it.
- A gain for more sessions than slots.
- That the endpoint can select the right slot for a session. In S6 the client named the slot.

### The limits

- One card, one model and one engine build.
- Synthetic prompts from repository files.
- Three runs, two sessions and no title.
- Two slots only.
- The engine sampled with its defaults, so the length of a reply differs between runs.
- The totals are not comparable with the totals of [the measurement of two sessions](agent-slot-two-sessions.md).
  The model file, the prompt length and the cache setting are different.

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

## The tables

The times are in milliseconds. The wait is the wall time minus `prompt_ms` minus `predicted_ms`.

### Run 1, S5

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 4,326 | 19,448 | 13,737 | 1,024 | 23,209 | 77,235 | 40,289 |
| A | 2 | 0 | 4,326 | 20,660 | 14,667 | 116 | 2,613 | 39,438 | 22,159 |
| A | 3 | 0 | 4,326 | 21,846 | 15,610 | 209 | 4,765 | 44,399 | 24,024 |
| B | 1 | 0 | 0 | 24,654 | 16,813 | 1,024 | 23,387 | 40,289 | 89 |
| B | 2 | 0 | 4,326 | 21,431 | 15,275 | 312 | 7,082 | 59,131 | 36,774 |
| B | 3 | 0 | 4,326 | 22,583 | 16,180 | 348 | 8,011 | 41,213 | 17,022 |

Total wall time: 161,493 ms. Sum of `prompt_ms`: 92,282 ms. Sum of `predicted_ms`: 69,067 ms.

### Run 1, S6

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 0 | 23,775 | 17,411 | 1,024 | 42,646 | 60,244 | 187 |
| A | 2 | 0 | 23,775 | 1,212 | 1,349 | 255 | 7,962 | 9,377 | 66 |
| A | 3 | 0 | 24,982 | 1,191 | 1,447 | 190 | 6,394 | 7,948 | 108 |
| B | 1 | 1 | 0 | 24,655 | 33,406 | 1,024 | 28,639 | 62,108 | 63 |
| B | 2 | 1 | 24,655 | 1,103 | 1,279 | 359 | 10,894 | 12,249 | 76 |
| B | 3 | 1 | 25,755 | 1,155 | 1,440 | 341 | 8,027 | 9,543 | 76 |

Total wall time: 84,263 ms. Sum of `prompt_ms`: 56,331 ms. Sum of `predicted_ms`: 104,562 ms.

### Run 2, S5

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 4,328 | 19,448 | 13,564 | 1,024 | 23,242 | 76,673 | 39,866 |
| A | 2 | 0 | 4,328 | 20,660 | 14,507 | 348 | 7,971 | 45,425 | 22,947 |
| A | 3 | 0 | 4,328 | 21,846 | 15,444 | 226 | 5,132 | 45,163 | 24,587 |
| B | 1 | 0 | 0 | 24,656 | 16,547 | 1,024 | 23,265 | 39,865 | 53 |
| B | 2 | 0 | 4,328 | 21,431 | 15,124 | 352 | 7,986 | 59,722 | 36,612 |
| B | 3 | 0 | 4,328 | 22,583 | 16,092 | 381 | 8,664 | 47,064 | 22,308 |

Total wall time: 167,650 ms. Sum of `prompt_ms`: 91,279 ms. Sum of `predicted_ms`: 76,260 ms.

### Run 2, S6

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 0 | 23,775 | 16,996 | 1,024 | 43,531 | 60,589 | 62 |
| A | 2 | 0 | 23,775 | 1,212 | 1,367 | 206 | 6,763 | 8,204 | 74 |
| A | 3 | 0 | 24,982 | 1,191 | 1,452 | 206 | 6,796 | 8,319 | 71 |
| B | 1 | 1 | 0 | 24,655 | 31,912 | 1,024 | 28,722 | 62,490 | 1,856 |
| B | 2 | 1 | 24,655 | 1,103 | 1,332 | 216 | 7,144 | 8,550 | 73 |
| B | 3 | 1 | 25,755 | 1,155 | 1,397 | 298 | 7,466 | 8,934 | 72 |

Total wall time: 80,346 ms. Sum of `prompt_ms`: 54,456 ms. Sum of `predicted_ms`: 100,422 ms.

### Run 3, S5

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 0 | 23,772 | 15,835 | 1,024 | 23,120 | 39,014 | 59 |
| A | 2 | 0 | 4,324 | 20,660 | 14,536 | 222 | 5,000 | 56,817 | 37,281 |
| A | 3 | 0 | 4,324 | 21,846 | 15,485 | 204 | 4,615 | 43,494 | 23,394 |
| B | 1 | 0 | 4,324 | 20,328 | 14,236 | 1,024 | 23,241 | 76,493 | 39,016 |
| B | 2 | 0 | 4,324 | 21,431 | 15,111 | 373 | 8,438 | 42,919 | 19,370 |
| B | 3 | 0 | 4,324 | 22,583 | 16,011 | 406 | 9,215 | 45,181 | 19,955 |

Total wall time: 165,021 ms. Sum of `prompt_ms`: 91,214 ms. Sum of `predicted_ms`: 73,629 ms.

### Run 3, S6

| Session | Turn | Slot | cache_n | prompt_n | prompt_ms | predicted_n | predicted_ms | Wall time, ms | Wait, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1 | 0 | 0 | 23,775 | 17,364 | 1,024 | 42,745 | 60,289 | 180 |
| A | 2 | 0 | 23,775 | 1,212 | 1,386 | 192 | 6,376 | 7,831 | 69 |
| A | 3 | 0 | 24,982 | 1,191 | 1,469 | 165 | 4,393 | 5,927 | 64 |
| B | 1 | 1 | 0 | 24,655 | 33,370 | 1,024 | 28,717 | 62,140 | 52 |
| B | 2 | 1 | 24,655 | 1,103 | 1,386 | 395 | 11,745 | 13,190 | 59 |
| B | 3 | 1 | 25,755 | 1,155 | 1,388 | 371 | 8,463 | 9,916 | 65 |

Total wall time: 85,700 ms. Sum of `prompt_ms`: 56,363 ms. Sum of `predicted_ms`: 102,439 ms.
