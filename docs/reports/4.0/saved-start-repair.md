# The repair of the saved start

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

[Issue #1188](https://github.com/inferstep/ATLAS/issues/1188). This page cites the 4.0 plan by part and section only: Part 3b, section 3b.7.

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
**Part 1** is the text that the engine makes from the system message and the tool definitions of a request.
A **saved start** is a file with the state of a slot directly after the evaluation of Part 1.
A new session can restore this file, so that the engine does not evaluate Part 1 again.

[The first measurement](saved-start.md) did not build the saved start, for two reasons. The restore from the disk was slow, and each reply after a restore was different.
This page looks for the cause of the different replies, tries a repair, and measures again.
It measures times, tokens and the form of the replies. It claims a shorter wait only, and no gain in delivery.

**The result: the saved start passes its rules, and the endpoint has it.** The median wait for the first token of a new session was 0.7 seconds in place of 3.6 seconds.
The replies after a restore are not the same as the replies of an empty slot. They change as often as on a normal path that the product already has, and the number of good replies was the same.
The slow restore had two repairs: the file is in memory, and it does not have the parts that a new session does not use.

## The paths

The same request can find its slot in different states. This page calls each way to such a state a path.

| Path | State of the slot before the request |
|---|---|
| Erased slot | Empty. The engine evaluates the complete prompt. This is a normal path. |
| Slot holds Part 1 | The slot had the first request of another session with the same Part 1. This is a normal path of the product today. |
| Part 1 alone | The engine evaluated Part 1 with no output token. The product has no such path. |
| Restored slot, complete file | Empty, and then the engine restored the file as it saved it. |
| Restored slot, cut file | The same, but the file ends before the context checkpoints. |

A **context checkpoint** is an older state of the slot. The engine goes back to it when a new prompt differs from the old one before the end.
The engine writes the checkpoints after the state of the slot, behind a mark of 8 bytes. The script cuts the file at this mark.
The engine accepts a file with no checkpoints.

## Why the replies change

The script sent one request on two paths and compared the two replies, at temperature 0 and with one seed.
It did this for the text of four guides of this repository, in each of the two slots. Each reply has 128 tokens at most.
Both slots gave the same values for each text, so each number below counts texts, not slots.

A cell gives the texts with a changed reply, then the number of equal tokens before the first change.
The last number is the largest difference of the log probability of a token before the first change.

| Pair | Product flags, Part 1 of 5,221 tokens | Part 1 of 910 tokens | Full-size window cache, two slots of 8,192 tokens |
|---|---|---|---|
| (a) Erased slot, and Part 1 alone | 1 of 4 (21); 0.092 | 2 of 4 (5, 71); 0.148 | 3 of 4 (72, 21, 11); 0.136 |
| (b) Erased slot, and slot holds Part 1 | 3 of 4 (72, 40, 26); 0.176 | 2 of 4 (43, 71); 0.249 | 3 of 4 (95, 21, 117); 0.086 |
| (c) Part 1 alone, and restored slot | 2 of 4 (21, 26); 0.105 | 0 of 4; 0 | 2 of 4 (72, 11); 0.212 |
| (d) Two restores of one file | 0 of 4; 0 | 0 of 4; 0 | 0 of 4; 0 |
| (e) Restore of the complete file, and of the cut file | 0 of 4; 0 | 2 of 4 (5, 71); 0.148 | 0 of 4; 0 |
| Erased slot two times | 0 of 4; 0 | 0 of 4; 0 | 0 of 4; 0 |
| Erased slot, and restored slot | 2 of 4 (93, 26); 0.127 | 2 of 4 (5, 71); 0.148 | 2 of 4 (95, 21); 0.101 |

The second column is pair (f), and the third column is pair (g), of the plan of this work.
Part 1 of 910 tokens is shorter than the window of the attention. This window has 1,024 tokens in this model.
The third column has the engine option `--swa-full`: the cache then has room for each token, and not for the window only.
The rows are in [the data folder](data/saved-start-repair/): `cause.jsonl`, `cause-short.jsonl` and `cause-swa-full.jsonl`.

### Observations

1. One path always gives the same reply. The changes are not random.
2. The two normal paths of the product give different replies to the same request, for 3 of 4 texts.
   The user sees this today, with no saved start.
3. A restored slot differs from an erased slot for 2 of 4 texts. The differences of the probabilities have the same size as between the normal paths.
4. A restored slot gives exactly the values of Part 1 alone when Part 1 is shorter than the window.
5. The short Part 1 with the cut file reused 0 tokens. The engine then evaluated the complete prompt, and the reply is the reply of the erased slot.

### Hypotheses

| Hypothesis | State | Evidence |
|---|---|---|
| The engine is random at temperature 0. | Ruled out | Pair (d), and the erased slot two times: all values are the same. |
| The context checkpoints in the file change the reply. | Ruled out for a Part 1 longer than the window | Pair (e): all values are the same with and without the checkpoints. |
| The split of the prompt into parts changes the reply. | Established | Pair (a) has no file and no restore. Its two paths differ only in the place where the engine splits the evaluation. |
| The file loses a part of the state or changes a value. | Ruled out | The state check of booking 2: the script saved a slot, erased it, restored it and saved it again. The two files of 1,092,297,544 bytes are the same in each byte. Pair (f) also gives exactly the same values. |
| The restore puts the tokens of the window at other places of the cache, and this changes the reply. | Open. It is the most probable cause of pair (c). | Pairs (c), (f) and (g), and the source of the engine. No pair changes only the places. |

**The split of the prompt.** The engine evaluates a prompt in parts of 1,024 tokens at most.
A calculation with other parts rounds the numbers in another way. A small difference can change a token when two tokens have almost the same probability.
Each start from a filled slot has another split than an erased slot. Thus a saved start cannot give all replies of an erased slot, and the normal path with a filled slot also does not give them.

**The places in the cache.** The save writes only the tokens inside the window, for the layers with a window
([source](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/src/llama-kv-cache.cpp#L2367-L2412)). It also leaves out the other tokens when the cache has the full size.
The restore puts them into the first free places
([source](https://github.com/ggml-org/llama.cpp/blob/1579b02545274244eb159d204218d8dfab37baf0/src/llama-kv-cache.cpp#L2740)). Before the save, the tokens of a long Part 1 were at other places.
A Part 1 shorter than the window loses no token and keeps its places. This agrees with the exact 0 of pair (f), and with the differences of pairs (c) and (g).
The state check shows that the restore changes no saved value. Two differences to Part 1 alone stay: the places, and the tokens outside the window that the file does not have.
By the source, the layers with a window do not read the tokens outside it. Thus the places are the most probable cause, but no pair separates these two differences.

## The form of the file and the time to load it

The script measured each form six times, with Part 1 of 5,221 tokens. The table gives the median, and the smallest and the largest value.
The file on disk was not in the memory of the server before the restore.

| File | Place | Size in bytes | Save time (ms) | Restore time (ms) | First token after the restore (ms) |
|---|---|---:|---:|---:|---:|
| Complete | Disk | 1,092,297,544 | 516 (506 to 554) | 892 (717 to 1,069) | 540 (525 to 568) |
| Cut | Disk | 421,182,244 | 3,597 (998 to 9,345) | 364 (257 to 412) | 542 (532 to 548) |
| Complete | Memory | 1,092,297,544 | 526 (502 to 555) | 329 (300 to 369) | 536 (531 to 554) |
| Cut | Memory | 421,182,244 | 807 (749 to 1,017) | 137 (116 to 219) | 543 (534 to 606) |

The save time of a cut file includes the cut. The next request reused all 5,221 tokens in each of the 24 rows.
Each row of `times.jsonl` has the load of the server by other programs: at most 1.8 % of the processor time and 0.6 MB/s of disk traffic.

The checkpoints are 61 % of the file. A cut file in memory loads in 137 ms. The first measurement needed 892 ms for the complete file in memory, and 4,084 ms from the disk.
That run did not record the load of the server. Thus the load of other programs is a possible cause of its slow restore, but not an established one.

## The repairs

No repair changes the engine.

1. **The cut file.** The file loses its context checkpoints. This makes the restore faster. It changes no reply, because the checkpoints are not the cause.
   A cut file has a limit: Part 1 must be longer than the window of 1,024 tokens. With a shorter Part 1 the engine reuses nothing.
2. **The session that makes the file also restores it.** The engine evaluates Part 1, saves the slot, erases it and restores the file. Then it gets the request.
   All sessions with this Part 1 then start from the same state. The session that makes the file waits longer, and line (d) limits this extra wait.

The scored run measured both repairs together, and they passed. Its median restore was 147 ms (115 to 154).
No repair makes the replies equal to the replies of an erased slot. The second repair makes the start of each session with one file the same: pair (d) has no change.

## The rules of the scored run

This section was committed before the scored booking started. The script calculates each line from the rows.

The scored run uses the user text of another guide than the search for the cause, and the quality replay uses 48 stored first requests of the client. No earlier part of this page used them.
The stored requests are private. The rows have counts and marks only: no text of a request or of a reply, and no name of a task.

- **(a) Reuse.** After each restore, the next request reuses all tokens of Part 1.
  The second and the third request of the session reuse at least as many tokens as in the session with the erased slot of the same round.
- **(b) Time.** The total time is the restore time plus the time to the first token.
  Its median is at least 1 second below the median of the erased slot. Each total time is also below each total time of the erased slot.
- **(c) Replies.** All replies after a restore are the same as the replies of the erased slot. Or all three of these statements are true:
  - The two normal paths also give different replies: the slot that holds Part 1 changes one reply or more against the erased slot.
  - The share of changed replies after a restore is at most 10 percentage points above the share of the slot that holds Part 1. The erased slot is the base of both shares.
  - The restored slot does not give significantly fewer good replies than the erased slot, by the paired one-sided sign test at the level 0.10.
- **(d) Cost.** The session that makes the file waits longer than a session with an erased slot. The median of this extra wait is not above the median gain of one later session.
- **(e) Memory.** Two saved files together have at most 1 GiB. At least 2 GiB of the memory of the server stay available.
  The endpoint keeps two files at most. The line counts the files after the cut. During a save, the complete file of 1,092,297,544 bytes is also in the memory for a short time.
- **Quiet server.** In each row of the timed sessions, other programs use at most 40 % of the processor time and at most 20 MB/s of disk traffic.
  With 40 %, more than four of the eight processors are free, and the engine needs fewer. In the first booking the largest values were 1.8 % and 0.6 MB/s. At other times of this day the processor use was 10 to 37 %.

A **good reply** ends normally and has a tool call. Each of its tool calls parses and matches the schema of its tool.

All lines true: the endpoint gets the saved start behind a switch that is on.
One line false: the work changes no product code.
A run is invalid when the engine does not start, when a request or a slot call gives an error, when the booking ends before the last row, or when the server is not quiet.
An invalid run occurs again one time at most. This page names each invalid run.

## The result

The scored run is booking 2. It is valid, and all lines are true. The test `test_the_lines_of_the_scored_run_are_true` calculates the lines from the committed rows.

| Line | Result | Values |
|---|---|---|
| (a) Reuse | Pass | Each of the 18 restores gave 5,221 of 5,221 tokens. The second and the third request reused as many tokens as with the erased slot. |
| (b) Time | Pass | Median 724 ms (648 to 742) in place of 3,624 ms (3,559 to 3,716). The gain is 2.9 seconds. |
| (c) Replies | Pass by the three statements | See the next table. The replies are not all the same. |
| (d) Cost | Pass | The session that makes the file had a median of 4,814 ms (4,654 to 5,027). This is about 1.2 seconds longer than with the erased slot. |
| (e) Memory | Pass | Two cut files have 842,364,488 bytes. At least 7,478 MiB stayed available. |
| Quiet server | Pass | Other programs used at most 3.2 % of the processor time and 0.3 MB/s of disk traffic. |

**The replies.** Each path got the same 48 requests.

| Path | Good replies | Replies that differ from the erased slot | Of these, in the first 128 tokens | Largest difference of the log probability |
|---|---:|---:|---:|---:|
| Erased slot | 47 of 48 | | | |
| Slot holds Part 1 | 48 of 48 | 31 (64.6 %) | 22 | 0.292 |
| Restored slot | 47 of 48 | 32 (66.7 %) | 22 | 0.289 |

| Pair of paths | Good only on the first | Good only on the second |
|---|---:|---:|
| Erased slot, and restored slot | 1 | 1 |
| Erased slot, and slot holds Part 1 | 0 | 1 |
| Restored slot, and slot holds Part 1 | 0 | 1 |

The two replies that are not good came to the limit of 4,096 tokens. Each reply that ended normally had a valid tool call.
The restored slot is **not worse** than the erased slot by the registered test. 48 requests can show a large harm only. They do not prove that the quality is equal.

## The saved start in the endpoint

The switch `SavedStart` is on, and `ATLAS_SAVED_START=false` turns it off. The [README of the endpoint](../../../services/proxy/README.md#the-saved-start-of-a-new-session) describes the behavior and the settings.

**The live check.** Booking 3 started the engine and the endpoint with `docker-compose.yml` of this change, and sent two new sessions with the same Part 1 one after the other. It did this for five different texts of Part 1, each of 3,330 tokens.
The table gives the time to the first token at the client in milliseconds: the median, and the smallest and the largest value. The rows are in `live.jsonl`.

| Switch | First session with this Part 1 | Second session with this Part 1 |
|---|---:|---:|
| On | 3,631 (3,498 to 3,775) | 695 (648 to 715) |
| Off | 2,429 (2,397 to 2,451) | 2,451 (2,413 to 2,525) |

- The check passes: the second session waited 0.7 seconds with the switch on, and 2.5 seconds with the switch off. The engine evaluated 17 tokens in place of 3,347.
- The first session waited about 1.2 seconds longer with the switch on, because it makes the file. A person who starts only one session with a Part 1 loses this time.
- The request log had `saved_start_file` for each first session and `saved_start` for each of the ten sessions. The restore took 131 to 183 ms. With the switch off, the log had no such stage.
- After five texts, the folder had two files of 390,169,844 bytes. Only the ATLAS user could open the folder, and it was in memory. After a new start of the engine, the folder was empty.

## How often a saved start can act

A new session gains only when an earlier session had the same Part 1 and no slot still holds it.
The stored experiment rounds on the GPU server have the time and the first request of each session. A small count gave each new session the least recently used of two slots, as the endpoint does.

The count read 1,414 new sessions of 19 stored rounds:

| Result for the new session | Sessions |
|---|---:|
| A slot still held the same Part 1. A saved start does nothing. | 1,356 |
| No slot held it, and an earlier session had the same Part 1. A saved start can act. | 29 |
| The first session with this Part 1. It would make the file. | 29 |

These are experiment rounds with one kind of session after the other. They are not the use of a person.
The records of real use on this server do not exist, so this page cannot tell how often a user gains.
A person who changes between work folders, or who has more than two sessions, can gain more often.

## The limits

- One card (NVIDIA), one server, one model and one engine build. No measurement on AMD or Vulkan cards.
- The macOS launcher, the K3s install and an engine outside Docker get no saved start.
- With one engine slot there is no saved start, because the endpoint then keeps no slot for a session.
- The engine does not find a changed value in the middle of a file. The files are in memory, and only the ATLAS user can write them.
- The system can move pages of the memory volume to its swap space. A computer with no encrypted swap space then has a part of the system text on its disk.
- While the endpoint makes a file, the complete file is in the memory volume. With one other file, this is about 1.5 GB. The volume stops at 2 GiB. A model with a larger state gets no saved start when its file does not fit.
- The work changes no engine code, no context size and no number type of the cache.
- Temperature 0 and one seed. With another temperature, two replies to one request differ also with no saved start.

## The method

| Item | Value |
|---|---|
| Image | `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, with its own entrypoint |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine flags | The flags of the product: two slots of 32,768 tokens, `-b 1024 -ub 1024`, `--ctx-checkpoints 8`, `-ctk f16 -ctv f16` and `LLAMA_ARG_CACHE_RAM=0` |
| Script | `scripts/eval/saved_start.py`: `cause`, `state` and `times` for the cause, `score` and `replay` for the scored run, `lines` for the rules |
| Script version | Booking 2 ran the script of commit `4fb7c59c`, SHA-256 `cd1f0fdff7769ea388e59740a9f18298573025be97edd1bdd90537184dc1dcae`. Booking 1 ran an earlier version that is in no commit, SHA-256 `5b8c645e9709cc15e4cb80ab4ec9d864452c66793aa81c7f742bbc291cea2a63` |

**The changes of the script.** After booking 1, the script got the state check, the final memory line and one function that prepares a slot. The steps of `cause` and `times` stayed the same.
After booking 2, only the names of the files moved into variables, for a rule of the code scanner.

**The bookings of the graphics card.** The limit of this work is 4 hours in total.

| Booking | Start and end (UTC, 2026-12-24) | Length | Use |
|---|---|---:|---|
| 1 | 10:44:53 to 11:07:41 | 23 min | The pairs and the load times. Valid. |
| 2 | 16:42:50 to 17:17:56 | 35 min | The state check and the scored run. Valid. |
| 3 | 21:23:50 to 21:26:23 | 3 min | The live check through the endpoint. Valid. |

The three bookings together used 61 minutes.

**The prompts of the search for the cause.** All text comes from tracked files of this repository, as in the first measurement.
The four user texts have one task line each, and then 1,500 characters of one of four guides: `TROUBLESHOOTING.md`, `SETUP.md`, `OPERATIONS.md` and `SUPPORT_MATRIX.md`.
The short Part 1 has 2,000 characters of the system message and one tool definition.

**The timed sessions of the scored run.** Nine rounds, each with other text of `CONFIGURATION.md`. A round has a session with an erased slot, a session that makes the file, and a later session that restores it.
The erased slot is first in one half of the rounds and last in the other half. The rounds change between the two slots.

**The quality replay.** The replay sends 48 different stored first requests of the client on three paths: the erased slot, the slot that holds Part 1, and the restored slot.
24 requests have one Part 1, and 24 have another. Each reply has 4,096 tokens at most.
For the slot that holds Part 1, the script first sends the user text of the request before, and the engine writes 64 tokens at most.

**The load of other programs.** The script reads the processor time and the disk bytes of the server before and after each row. It subtracts the use of the engine process.

**The live check.** The request is a recorded first request of the client with 13 tools: `tests/conformance/opencode/2.2.7-smoke.json`. Each of the five pairs has another line in the system message, and each session has another user text.
The two sessions of a pair go to two different engine slots. The clock starts when the client sends the request and stops at the first text of the model. The switch was on for the first five pairs and off for the next five.
The program of the endpoint is the code of commit `7fd04a8a`. The later merge of `dev` brought other parts of the endpoint, and the check did not run again after it.

**The check before the first booking.** On the processor, with a small model and no graphics card, the script did each part with small numbers. The pairs gave the same picture: erased slot and Part 1 alone differ, Part 1 alone and the restored slot differ, and the cut file gives the values of the complete file.

**The driver.** This script runs on the GPU server in each booking, with the word `cause` or `score`.

```bash
#!/usr/bin/env bash
# One booking of GF-1513: bash booking.sh LABEL cause|score
set -euo pipefail
umask 077
label=${1:?label}
plan=${2:?cause or score}
root=$HOME/gf1513-saved-start
out=$root/$label
script=/tmp/gf-1513/repo/scripts/eval/saved_start.py
slots=/dev/shm/gf-1513
disk=/tmp/gf-1513/disk
image=ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7
model=/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf
engine=http://127.0.0.1:18514
container=gf1513-engine
free=$(df --output=avail -B1G / | tail -1)
if [ "$free" -lt 19 ]; then echo "only $free GiB free on the main disk"; exit 1; fi
mkdir "$out"
mkdir -p "$slots" "$disk"
exec > "$out/booking.log" 2>&1
stop_engine() {
    docker logs "$container" > "$out/engine-$1.log" 2>&1 || true
    docker rm -f "$container" > /dev/null 2>&1 || true
    rm -f "$slots"/* "$disk"/*
}
finish() { stop_engine last; date -u +%FT%TZ > "$out/end"; }
trap finish EXIT
start_engine() {  # CONTEXT NAME [docker options]
    local context=$1 name=$2; shift 2
    docker run -d --name "$container" --gpus all -p 127.0.0.1:18514:8080 --user "$(id -u):$(id -g)" \
        -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH="$context" -e PARALLEL_SLOTS=2 \
        -e SLOT_SAVE_PATH="$slots" -e LLAMA_ARG_CACHE_RAM=0 "$@" \
        -v "$model:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" -v "$slots:$slots" -v "$disk:$disk" "$image" > /dev/null
    curl -fsS --retry 300 --retry-all-errors --retry-delay 1 "$engine/health" > /dev/null 2>&1
    docker exec "$container" cat /proc/1/cmdline | tr '\0' ' ' > "$out/command-$name.txt"
    curl -fsS "$engine/props" > "$out/props-$name.json"
}
measure() {  # PART ROWS [options]
    local part=$1 rows=$2; shift 2
    date -u "+%FT%TZ $part $rows"
    python3 "$script" "$part" --engine "$engine" --engine-pid "$(docker inspect -f '{{.State.Pid}}' "$container")" \
        --slot-folder "$slots" --out "$out/$rows.jsonl" "$@"
    rm -f "$slots"/* "$disk"/*
}
date -u +%FT%TZ > "$out/start"
sha256sum "$model" "$script"
if [ "$plan" = cause ]; then
    start_engine 65536 product
    measure cause cause
    measure cause cause-short --short
    measure times times --disk-folder "$disk"
    stop_engine product
    start_engine 16384 swa-full -e LLAMA_ARG_SWA_FULL=1
    measure cause cause-swa-full
else
    start_engine 65536 product
    measure state state
    measure score sessions
    measure replay replies --requests "$root/requests.jsonl"
fi
date -u "+%FT%TZ complete"
```
