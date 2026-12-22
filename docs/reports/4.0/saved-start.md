# The saved start of an engine slot

[Issue #1188](https://github.com/inferstep/ATLAS/issues/1188). This page cites the 4.0 plan by part and section only: Part 3b, section 3b.7.

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
**Part 1** is the text that the engine makes from the system messages and the tool definitions of a request.
A **saved start** is a file with the state of a slot directly after the evaluation of Part 1.

The first request of a new session finds no cache on its slot. The engine evaluates Part 1 again, although it can be the same as in the session before.
[The measurement of the session slots](session-slots.md#the-observations-with-no-line) showed the cost: about 3.2 seconds for 4,352 to 4,354 tokens.
This page measures if a saved start is faster than this evaluation, and if the engine then gives the same reply.

The gain can occur only for the same work folder on the same day, because the client writes both in its system text.
This page measures times and tokens. It claims no gain in delivery.

## The rule of the measurement

This section and [the method](#the-method) were committed before the first booking.

### The forms

| Form | State of the slot before the request |
|---|---|
| Fresh | The slot is erased. |
| Saved start, file on disk | The slot is erased. The file is not in the memory of the computer. The engine restores the file. |
| Saved start, file in memory | The same, but the file is in the memory of the computer. |
| First part alone | The slot is erased. The engine evaluates Part 1 with no output tokens. No file is used. |
| Slot holds Part 1, no restore | The slot had the first request of another session with the same Part 1. |
| Slot holds Part 1, restore | The same, and then the engine restores the file. |

Each form then gets the same request: the complete first request of a session.
There are 8 rounds. Each round makes the file again on slot 0, and then it has each form one time. The order of the forms moves by one place in each round.
The slot changes in each round, and the user text changes after two rounds. Thus half of the restores go to slot 1, which did not make the file.

**The total time** is the restore time plus the time to the first token. For a form with no restore, it is the time to the first token.

### The lines

- **(a) Reuse.** After each restore, the next request reuses all tokens of Part 1.
- **(b) Time.** With the file on disk, the median total time is at least 1 second below the median of the fresh form.
  Each total time with the file on disk is below each total time of the fresh form.
  Each of these restores must read the file from the disk. If the rows do not prove this, line (b) is not reached.
- **(c) Same reply.** With temperature 0 and one seed, the first 32 tokens after a restore are the same as in the form "first part alone" of the same round.
  This applies to both forms "saved start", thus to 16 pairs. When a reply ends before 32 tokens, the complete reply must be the same.

The limit of 1 second is a choice of the plan of this work. No measurement gave it.

Observations with no line:

- the time to save the file, and the number of new sessions that pay it back;
- the size of the file;
- the two forms in which the slot holds Part 1.

### The stop rule

- Lines (a) to (c) true: the work adds the saved start to the endpoint, behind a switch that is off.
- One line false: the work adds no switch and changes no product code. This page then gives the result.
- A run is invalid when the engine does not start, when a request or a slot call gives an error, or when the booking ends before the last row.
  An invalid run gives no result. It occurs again one time at most, in one more booking. This page names each invalid run.

## The method

| Item | Value |
|---|---|
| Image | `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, with its own entrypoint |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine flags | The flags of the product: two slots of 32,768 tokens, `-b 1024 -ub 1024`, `--ctx-checkpoints 8`, `-ctk f16 -ctv f16` and `LLAMA_ARG_CACHE_RAM=0` |
| Script | `scripts/eval/saved_start.py` of the commit that adds this section |

**The prompts.** All text comes from tracked files of this repository.
The system message is the first 8,500 characters of `.github/CONTRIBUTING.md`. In 216 recorded first requests of the client, the median system text has 8,581 characters.
The tool definitions are the 12 definitions of the recorded client request `tests/conformance/opencode/2.2.7-live-read-result.json`.
Part 1 has 5,221 tokens. The complete prompts have 5,618 and 5,708 tokens.
The two user texts have one task line each, and then 1,500 characters of `docs/guides/TROUBLESHOOTING.md` or `docs/guides/SETUP.md`.

**Part 1.** The script sends the system message and the tool definitions alone to `/apply-template`, with `add_generation_prompt` false.
It stops when the result is not the exact start of the complete prompt, in text or in tokens.
It evaluates Part 1 with `/completion` and `n_predict` 0.

**The file on disk.** The script calls `fsync` and `posix_fadvise` with DONTNEED for the file. Two readings must prove that the restore reads the disk:

- `fincore` shows 0 pages of the file in memory directly before the restore;
- `read_bytes` in `/proc/<engine>/io` grows by the size of the file or more during the restore. It counts the bytes that the engine process gets from the storage.

The computer is a virtual machine. These readings do not show if the computer below it held the file in its own memory.

**The first token.** The request is a stream. The first frame whose counts show an output token ends the time. The engine gives the reused and the evaluated tokens in the same frames.

**The tokens of line (c).** The engine gives no token numbers in a stream with tools.
For line (c), the script brings the slot into the same state again and sends the same request, not as a stream, with `logprobs`.

**The check before the booking.** On the processor, with no graphics card, a small request with one tool showed these facts:
`/apply-template` accepted the system message and the tools alone, the result was the start of the complete prompt in text and in tokens,
and `/completion` with `n_predict` 0 filled the slot. The engine evaluated, saved and restored the same number of tokens: 124.
The two readings of the disk worked for this file.

The next request reused only 119 of these 124 tokens. The [source of the engine](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/tools/server/server-slot-sched.cpp#L13-L56) explains it.
When the kept window of the attention starts at the first token of the prompt, the engine goes back to a context checkpoint, and this lies some tokens before the end.
This occurs for a Part 1 that is shorter than the window. By this source, a longer Part 1 is reused in full. Line (a) tests this with 5,221 tokens.

**The driver.** This script runs on the GPU server in one booking. Its folder holds the files of the commit in `repo`.

```bash
#!/usr/bin/env bash
# One engine with the product flags, then one run of the measurement script.
set -euo pipefail
cd "$(dirname "$0")"
image=ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7
model=/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf
engine=http://127.0.0.1:18456
free=$(df --output=avail -B1G / | tail -1)
if [ "$free" -lt 19 ]; then echo "only $free GiB free on the main disk"; exit 1; fi
mkdir -p slots out
cleanup() {
    docker logs gf1456-engine > out/engine.log 2>&1 || true
    docker rm -f gf1456-engine > /dev/null || true
    rm -f slots/saved-start-measurement.bin
}
trap cleanup EXIT
docker run -d --name gf1456-engine --gpus all -p 127.0.0.1:18456:8080 --user "$(id -u):$(id -g)" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=65536 -e PARALLEL_SLOTS=2 \
  -e SLOT_SAVE_PATH=/slots -e LLAMA_ARG_CACHE_RAM=0 \
  -v "$model:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" -v "$PWD/slots:/slots" "$image" > /dev/null
curl -fsS --retry 300 --retry-all-errors --retry-delay 1 "$engine/health" > /dev/null
curl -fsS "$engine/props" > out/props.json
docker exec gf1456-engine cat /proc/1/cmdline | tr '\0' ' ' > out/engine-command.txt
docker exec gf1456-engine cat /proc/1/environ | tr '\0' '\n' | grep '^LLAMA_ARG_CACHE_RAM=' > out/engine-cache-setting.txt
date -u +%FT%TZ > out/start.txt
python3 repo/scripts/eval/saved_start.py --engine "$engine" --engine-pid "$(docker inspect -f '{{.State.Pid}}' gf1456-engine)" \
  --slot-folder slots --out out/rows.jsonl | tee out/lines.json
date -u +%FT%TZ > out/end.txt
```
