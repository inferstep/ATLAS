# Registration of the baseline measurement: the chance rate and the reach of the session scripts

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-20, before the first run. This page holds no result.
Part 5, section 5.5, Part 7, sections 7.4, 7.5 and 7.8, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**Question 1, the chance rate.** One configuration runs two times, with the same tasks and the same seeds.
In how many pairs of runs does the delivery differ, and how often does the registered test then give a false "Gain"?

**Question 2, the reach of the session scripts.** With the run limits of 17 December (the option `--generated-token-budget` of the harness), how many runs of the 12 session scripts reach the second, the third and the fourth user message?

The **endpoint** is the program `atlas-endpoint` between the coding client and the model server (the engine).
A **pass** is one full set of 108 runs of the one configuration: 36 tasks with three seeds. The round has two passes, `pass1` and `pass2`.
A **pair** is the run of `pass1` and the run of `pass2` of one task and one seed. The round has 108 pairs.
A pair is **discordant** when exactly one of its two runs is delivered. A run is delivered when its row has the status `ok` and the grade `pass`.
The **chance disagreement rate** is the number of discordant pairs divided by 108.
A **session script** is a task with more than one user message. The harness sends the next message when the client ended its work on the message before.
A **false "Gain"** is a result of the registered test that says one pass delivers more than the other pass. The two passes are one configuration, so each such result is false.
The **registered test** is the exact sign test `sign_test` of `scripts/eval/phase0_compare.py` on the task differences, with the limit 1/10, and the [compute guard](../../../scripts/eval/README.md#registered-run-rules).

## Why there is a measurement

- No registered round ran one configuration two times. So no page can tell if a difference of a few runs between two arms is larger than chance.
- No report gives the reach of the session scripts with the run limits of 17 December. A mechanism for sessions can show no effect in runs that end in the first message.
- The size of a later round on the whole product, and the smallest gain that is useful, need these two numbers.
- [The measurement of the cost of several model calls](multi-call-cost.md) established that parallel work on the engine changes the bytes of a reply at temperature 0. This round records which slot each engine call asks and gets. It does not measure the engine facts of that page again.

This round gives numbers only. It gives no verdict on a mechanism, and it changes no limit and no product code.

## Passes

Both passes are the same configuration. Each pass is arm B of the harness `scripts/eval/phase0.py`: the client talks to the endpoint, and the endpoint talks to the engine.

| Property | `pass1` and `pass2` |
| --- | --- |
| Program | One file `atlas-endpoint`, built one time from the clean commit of `dev` that contains this registration. Both passes run this same file |
| Switches of the program | The values of `services/proxy/cmd/atlas-endpoint/main.go` in that commit: `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot` and `SessionSlots` on; `LoopChecks` and `Candidates` off |
| Environment of the program | `ATLAS_PARALLEL_SLOTS=2` and `ATLAS_CANDIDATES=false` |
| Harness options | `--arm B --context-tokens 32768 --output-tokens 4096 --generated-token-budget` |
| Limits of a run | Short 36 calls and 13,000 generated tokens, medium 64 calls and 16,000, long 120 calls and 25,000 |
| Steering vector | None. The engine loads no control vector |

Each pass has its own process of the program, its own `HOME` folder, its own key file, its own port and its own endpoint log.
The two processes use the same engine. Only one run is active at a time, so the two passes never use the engine at the same time.

The configuration is the product default of the registration commit. [The pipeline inventory](pipeline-inventory.md) names the parts of the product.

## Tasks

All 36 tasks of the private suite tag `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`. The SHA-256 of its `suite.json` is `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00`.
[The page of the development split](../phase0-development-split.md) describes the suite.

The 36 tasks include all 12 session scripts: the 4 session scripts of the first selection and the 8 session scripts that the third version added.
So the two passes give 72 runs of session scripts, and question 2 needs no runs of its own.

## Seeds and run order

The seeds are 74, 75 and 76. The round has 36 tasks, three seeds and two passes, thus 216 scored runs.

| Seeds | Use |
| --- | --- |
| 20 to 73 | Used or reserved by other rounds |
| 99 | Smoke checks, with no score |

On 2026-12-20 at 20:52 UTC, a scan read 299 `runs.jsonl` files on the development server: 175 files in folders and 124 files in the 89 packed record archives.
The files hold 6,183 rows. No file was unreadable. No row had the seed 74, 75 or 76.
A new scan before the first scored run must find no run with one of these seeds.

Run seed 74 for all 36 tasks in the sorted order of the task identifiers, then seed 75, then seed 76.
Finish both runs of a task and seed (one pair) before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 74, 76 | `pass1`, `pass2` |
| 75 | `pass2`, `pass1` |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Fixed settings

The model file, the engine and the engine settings are those of the [second round of the reasoning loop check](reasoning-loop-check-second-round.md#fixed-settings) and of the [registered artifacts](registered-artifacts.md).
The suite, the client, the grader and the limits of a task are those of the [first round of the output limit test](output-limit-test.md#fixed-settings).

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine settings | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), f16 KV caches, batch and microbatch 1,024, 8 context checkpoints, slot saving on, `LLAMA_ARG_CACHE_RAM=0` |
| Client | Image ID `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Context limit of the client | 32,768 tokens |
| Output limit of the client | 4,096 tokens |
| Limits of a task | `--generated-token-budget`, see [the limits of a run](generated-token-budget.md#the-limits-of-a-run) |

Compare the engine image, the flags, the slots and the SHA-256 of the model file with these tables before the first run of each booking or block.
The rows of the harness do not hold these values. So this step by hand, with the [record of the engine](#record-of-the-engine), is their only check.
Give the client image and the grader image to the harness by the image IDs of this table, not by a tag, for the reason in the [first round of the output limit test](output-limit-test.md#fixed-settings).

## Machine, GPU cap and faults

**Machine.** All 216 runs are on one machine. The card of the development server comes first.
A rented Vast.ai machine is permitted only when the queue for the card of the development server makes the rented machine finish the round earlier.
The rental stays inside the limit of 50 dollars for all rented machines together. On 2026-12-20, 20.81 dollars of this limit were used.

A dated amendment on this page names the machine before the first scored run. On a rented machine, the amendment also gives:

- the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) and their comparison with the development server;
- the SHA-256 of `suite.json` on the machine;
- the statement that the machine has no hidden test, no reference solution and no key, token or secret of the project.

The hidden tests never go to a rented machine. The rules for [the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply.
The development server then grades the packed work folders, as in the [amendment of the first round of the output limit test](output-limit-test.md#amendment-before-the-first-scored-run).

**GPU cap.** The round stops when it has used 30 GPU hours. An estimate from earlier rounds on these 36 tasks is 14 to 17 GPU hours for 216 runs.
A round that the cap stopped has the result No result.

**Faults.** The rules for faults of the [first round of the output limit test](output-limit-test.md#faults-gpu-cap-and-result) apply: no early result, a client exit, a repeated run and a lost machine.
A run is repeated only for a fault of the machine or of the harness, and never for its grade. The rule for the [row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) applies, as in the [third round of the output limit test](output-limit-test-third-round.md).

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program, the 36 identifiers and the result of the seed scan.
3. A new seed scan found none of the seeds 74, 75 and 76.
4. A dated amendment on this page names the commit, the SHA-256 of the program and the machine.
5. The [record of the engine](#record-of-the-engine) of the booking or block shows `--parallel 2` and `LLAMA_ARG_CACHE_RAM=0`.
6. The smoke check passed.

**Smoke check.** Run one short task, one medium task and one long task in both passes with the seed 99. These runs do not count, and nobody reads their grades.
The smoke check has a folder of its own in `ROUND`, with its own endpoint logs. The check passes when all of these points are true:

- Points 1, 2, 3 and 5 of the [validity checks](#validity-checks) pass on the rows and the logs of the smoke check.
  Run the [calculation block](#calculation) on the folders and the logs of the smoke check. The checks passed when the block stops with "No result: a run is missing, or the runs did not start in the registered order".
- The row of each task has the limits of its group: 36 calls and 13,000 tokens, 64 and 16,000, or 120 and 25,000.
- The log of each endpoint has lines with `stage=mask`.
- One or more engine calls of each pass have the field `id_slot` in their body.

On a rented machine, the smoke check compares the rows with the SHA-256 of `suite.json` on that machine. The block then has that value in `registered`.
Before the first scored run, stop both processes of the program. Start them again with `$ROUND/home-pass1` and `$ROUND/home-pass2`, and with new logs.

## Validity checks

The calculation block does these checks before it reads a grade. It stops with "No result" when one of these checks fails:

1. **Settings and order.** `check_settings(row, "B", registered())` passes for each row: the row has the registered suite, model, context limit (32,768), output limit (4,096), images and budget (`generated_tokens`), and a clean harness.
   Both passes have the same commit of the harness. The two folders hold 216 rows, one for each task, seed and pass, and the runs started in the registered order.
2. **The work requests.** The first work request of each run asks for 4,096 tokens.
   Each later work request asks for 4,096 tokens, or for a smaller limit L with `1024 <= L < 4096` and `L <= max(1024, 32768 - T)`, as in [point 2 of the third round of the output limit test](output-limit-test-third-round.md#validity-checks).
   T is `prompt_tokens` plus `completion_tokens` in the usage of the reply to the previous work request of the same run. T is 0 when that reply has no usage.
3. **The mask budgets.** The block reads `endpoint-pass1.log` and `endpoint-pass2.log`.
   For each `request_id`, it takes the `stage=mask` lines with a budget other than 0, in the order of the log, as in [point 3 of the third round of the output limit test](output-limit-test-third-round.md#validity-checks).
   - The first budget is 32,768 minus the limit that the client request with that reply id asked.
   - Each later budget is equal to or larger than the budget before it, and 32,768 or less.
   - A `request_id` with no client record fails the check.
4. **Pair consistency.** The number of pairs in which only `pass2` delivers, minus the number in which only `pass1` delivers, is equal to the delivered runs of `pass2` minus the delivered runs of `pass1`.
   This check needs the grades. So the block does it after points 1, 2, 3 and 5.
5. **Slots and times.** The body of each engine call asks for slot 0 or slot 1 in the field `id_slot`, or has no such field. The block counts the calls with no field and prints the count.
   No two scored runs of the round overlap in time. The time of a run is from `started_utc` to `started_utc` plus `wall_s`.
   A start time has a resolution of 1 second. So the block finds an overlap when a run starts 1 second or more before the end of the run before it.

These checks are done by hand, before the calculation:

- The GPU cap of 30 hours did not stop the round.
- Both passes ran the same file `atlas-endpoint`: one SHA-256 in the private round record. Each process had `ATLAS_PARALLEL_SLOTS=2` in its environment.
- The engine loaded no steering vector: the [record of the engine](#record-of-the-engine) of each booking or block shows no control vector option.

## Early stop

After each booking or block of runs, run the calculation block on the rows, the endpoint logs and the engine logs of the round until then.
While the round has fewer than 216 runs, the block must stop with "No result: a run is missing, or the runs did not start in the registered order".
Any other text stops the round, and the result is No result. For example, a failed check of point 1, 2, 3 or 5 gives another text.
The block does these checks before it reads a grade, so the check after a block reads no grade.

## Commands

`ROUND` is the private folder of the round, and `CHECKOUT` is the clean checkout of its commit. Build the program one time and write down its SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint"
```

Start one process of the program for each pass. `DOOR` is the engine door of the harness as HOST:PORT.

```sh
HOME="$ROUND/home-pass1" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-pass1" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_CANDIDATES=false ATLAS_PROXY_PORT=8090 "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-pass1.log"
HOME="$ROUND/home-pass2" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-pass2" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_CANDIDATES=false ATLAS_PROXY_PORT=8091 "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-pass2.log"
```

Do one run of each pass for each pair, in the order of the table. `PASS` is `pass1` or `pass2`.
`ENDPOINT` is the address of the process of that pass, and `PHASE0_API_KEY` holds its key. `CLIENT` and `GRADER` are the image IDs of the [fixed settings](#fixed-settings).

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$PASS" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log"
```

The harness prints the grade of each run on its standard output. Nobody reads `harness.log` before all 216 runs are complete.

### Record of the engine

`NAME` is the name of the engine container, and `N` is the number of the booking or block, from 1.
Run the first three commands before the first run of each booking or block. Run the last command after its last run, before the container stops.

```sh
docker exec "$NAME" cat /proc/1/cmdline | tr '\0' ' ' > "$ROUND/engine-$N.cmdline"
docker exec "$NAME" cat /proc/1/environ | tr '\0' '\n' | grep '^LLAMA_ARG' > "$ROUND/engine-$N.environ"
grep -c -e '--parallel 2' "$ROUND/engine-$N.cmdline"; grep -c '^LLAMA_ARG_CACHE_RAM=0$' "$ROUND/engine-$N.environ"
docker logs "$NAME" > "$ROUND/engine-$N.log" 2>&1
```

Each of the two counts of the third command must be 1. If the engine gets a setting from its environment and not from its command line, the record shows it in `engine-N.environ`, and the private round record names the line that sets the 2 slots.
The engine writes one line with `print_timing: id <slot>` in its log for each call. The calculation block reads these lines, with the same pattern as `scripts/eval/slot_choice.py`.
These commands only record the slot use. They measure no speed, no memory and no reply bytes, so they do not repeat [the measurement of the cost of several model calls](multi-call-cost.md).

### Calculation

After all 216 runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`.
The file `tasks.txt` in `ROUND` holds the 36 task identifiers, one on each line. Give each engine log of the round at the end of the command. Run the block from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/pass1" "$ROUND/pass2" "$ROUND/tasks.txt" \
  "$ROUND/endpoint-pass1.log" "$ROUND/endpoint-pass2.log" "$ROUND"/engine-*.log
```

```python
import hashlib
import itertools
import json
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
from math import comb
from pathlib import Path
from client_compaction import SUMMARY, marks
from phase0_compare import (SIGNIFICANCE, STRATA, InputError, check_settings, delivered, measure, read_jsonl,
                            sign_test, table_header, table_row)
from phase0_relay import CALL_LIMIT, ENGINE_CALL, TOKEN_LIMIT, dicts, read_reply, reply_parts
from reasoning_loop_gain import read_run

PASSES = ("pass1", "pass2")
SEEDS, PASS1_FIRST = (74, 75, 76), (74, 76)
LIMIT, FLOOR, WINDOW, HALF_WINDOW = 4096, 1024, 32768, 16384
RANDOM_SEED, BOOTSTRAP_DRAWS, EXACT_PAIRS, RELABEL_DRAWS = 1325, 10_000, 18, 100_000
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
MASK_LINE = re.compile(r"request_id=(\S+) stage=mask .*outcome=(\S+) .*budget=(\d+)")
CUT_REASONING_LINE = re.compile(r"request_id=(\S+) stage=cut_reasoning\b")
# One line of the engine log for each call, as in scripts/eval/slot_choice.py: the slot, the prompt time, the prompt tokens.
LOG_TIMING = re.compile(r"print_timing: id +(\d+) \| task \d+ \|\s+prompt eval time = +([0-9.]+) ms / +(\d+) tokens")
CLASSES = ("no difference", "same engine prompt, different engine reply", "different requested id_slot",
           "different client request", "compaction in one pass only",
           "masking or cut_reasoning changed engine prompt", "one run ended first")
OUTCOMES = ("both", "neither", "pass1_only", "pass2_only")
folders = dict(zip(PASSES, (Path(sys.argv[1]), Path(sys.argv[2]))))
tasks = sorted(Path(sys.argv[3]).read_text().split())
logs = dict(zip(PASSES, (Path(sys.argv[4]), Path(sys.argv[5]))))
engine_logs = [Path(name) for name in sys.argv[6:]]
if len(tasks) != 36 or not engine_logs:
    sys.exit("No result: the task list does not have 36 tasks, or the command names no engine log")


def registered():
    """The registered settings of a pass: check_settings stops when a row has another value."""
    return {
        "suite_sha256": "daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00",
        "model": "default",
        "context_tokens": WINDOW,
        "output_tokens": LIMIT,
        "client_image": {"ref": CLIENT, "id": CLIENT},
        "grader_image": {"ref": GRADER, "id": GRADER},
        "budget": "generated_tokens",
    }


def asked_limit(record):
    return record["body"].get("max_completion_tokens", record["body"].get("max_tokens"))


def smaller_limits(run_records):
    """Point 2: stop when a work request asks for a limit that the rule does not allow.
    Give the number of work requests that ask for a smaller limit than the registered limit."""
    work = sorted((r for r in run_records if r["kind"] == "work"), key=lambda r: r["request"])
    if work and asked_limit(work[0]) != LIMIT:
        sys.exit("No result: the first work request of a run does not ask for the registered output limit")
    smaller = 0
    for previous, record in zip(work, work[1:]):
        limit = asked_limit(record)
        if limit == LIMIT:
            continue
        usage, _, _ = read_reply(previous.get("reply", ""))
        used = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
        if not (isinstance(limit, int) and FLOOR <= limit < LIMIT and limit <= max(FLOOR, WINDOW - used)):
            sys.exit("No result: a work request asks for an output limit that the rule does not allow")
        smaller += 1
    return smaller


def reply_id(record):
    """The id of the first part of the reply. The endpoint uses it as the request_id of its log."""
    return next((part["id"] for part in reply_parts(record.get("reply", "")) if "id" in part), None)


def read_endpoint_log(name):
    """For each request_id of one endpoint log: the (outcome, budget) of each stage=mask line with a budget
    other than 0, in the order of the log, and the number of stage=cut_reasoning lines."""
    masks, cut_lines = {}, Counter()
    with open(logs[name], encoding="utf-8") as lines:
        for line in lines:
            mask, cut = MASK_LINE.search(line), CUT_REASONING_LINE.search(line)
            if mask and int(mask[3]) != 0:
                masks.setdefault(mask[1], []).append((mask[2], int(mask[3])))
            if cut:
                cut_lines[cut[1]] += 1
    return masks, cut_lines


def check_mask_budgets(name):
    """Point 3: stop when a mask budget does not follow from the limit of its client request."""
    client = [r for key in rows if key[0] == name for r in records[key] if r["kind"] != ENGINE_CALL]
    asked = {reply_id(r): asked_limit(r) for r in client}
    for request_id, lines in masks[name].items():
        budgets = [budget for _, budget in lines]
        if request_id not in asked:
            sys.exit("No result: a mask line has no client record")
        if asked[request_id] is None or budgets[0] != WINDOW - asked[request_id]:
            sys.exit("No result: the first mask budget of a request does not follow from its limit")
        if any(not before <= after <= WINDOW for before, after in zip(budgets, budgets[1:])):
            sys.exit("No result: a later mask budget of a request is smaller than the budget before it")


def requested_slot(record):
    """The id_slot of the body of one engine call: 0, 1 or "omitted"."""
    return record["body"].get("id_slot", "omitted")


def check_slots_and_times():
    """Point 5: stop when an engine call asks for a slot that the engine does not have, or when two runs overlap.
    A start time has a resolution of 1 second. So a run overlaps when it starts 1 second or more before the end
    of the run before it."""
    for key in rows:
        if any(requested_slot(r) not in (0, 1, "omitted") for r in records[key] if r["kind"] == ENGINE_CALL):
            sys.exit("No result: an engine call asks for a slot other than 0 or 1")
    times = []
    for row in rows.values():
        start = datetime.strptime(row["started_utc"], "%Y-%m-%dT%H:%M:%SZ")
        times.append((start, start + timedelta(seconds=row["wall_s"])))
    times.sort()
    if any(start + timedelta(seconds=1) <= end_before for (_, end_before), (start, _) in zip(times, times[1:])):
        sys.exit("No result: two scored runs overlap in time")


# The validity checks. No line above the comment "The grades" reads a grade.
rows, records, starts, references, masks, cut_lines = {}, {}, [], {}, {}, {}
smaller = dict.fromkeys(PASSES, 0)
for name, folder in folders.items():
    references[name] = registered()
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        try:
            check_settings(row, "B", references[name])
        except InputError as error:
            sys.exit(f"No result: {error}")
        if row["task"] not in tasks or row["stratum"] not in STRATA:
            sys.exit("No result: a row has a task or a stratum that is not registered")
        key = name, row["task"], row["seed"]
        rows[key] = row
        records[key] = read_jsonl(folder / row["requests_file"], "request file")
        starts.append((row["started_utc"], key))
        smaller[name] += smaller_limits(records[key])
    masks[name], cut_lines[name] = read_endpoint_log(name)
    check_mask_budgets(name)
check_slots_and_times()
order = {seed: PASSES if seed in PASS1_FIRST else PASSES[::-1] for seed in SEEDS}
planned = [(name, task, seed) for seed in SEEDS for task in tasks for name in order[seed]]
if len(starts) != len(planned) or [key for _, key in sorted(starts)] != planned:
    sys.exit("No result: a run is missing, or the runs did not start in the registered order")
if references["pass1"].get("driver commit") != references["pass2"].get("driver commit"):
    sys.exit("No result: the two passes have different commits of the harness")


@dataclass
class Step:
    """One work request of the client and its reply. A request that the relay refused has no engine call."""

    summary: bool  # the request is a compaction request of the client
    request: str  # digest of the messages of the client, without the call identifiers
    slot: object  # the id_slot that its first engine call asks: 0, 1, "omitted", or None with no engine call
    engine_prompt: str  # digest of the messages of its first engine call
    reply: str  # digest of the reasoning, the text and the tool calls of the reply
    calls: list  # (generated tokens, finish reason) of each of its engine calls


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def without_call_ids(messages):
    """The messages of a request without the identifiers of the tool calls: each reply gets new identifiers."""
    cleaned = []
    for message in messages:
        message = {key: value for key, value in message.items() if key != "tool_call_id"}
        if message.get("tool_calls"):
            message["tool_calls"] = [{k: v for k, v in call.items() if k != "id"} for call in message["tool_calls"]]
        cleaned.append(message)
    return cleaned


def reply_content(reply):
    """The reasoning, the text and the tool calls that a reply holds, without its identifiers."""
    reasoning, text, calls = "", "", {}
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            delta = choice.get("delta") or choice.get("message") or {}
            reasoning += delta.get("reasoning_content") or ""
            text += delta.get("content") or ""
            for call in dicts(delta.get("tool_calls")):
                function = call.get("function") or {}
                name_and_arguments = calls.setdefault(call.get("index", 0), ["", ""])
                name_and_arguments[0] += function.get("name") or ""
                name_and_arguments[1] += function.get("arguments") or ""
    return reasoning, text, sorted(calls.items())


def client_records(key):
    return [r for r in records[key] if r["kind"] != ENGINE_CALL]


def compactions(key):
    return sum(label == SUMMARY for label in marks(client_records(key)).values())


def steps_of(key):
    """Each work request of one run, in its order."""
    engine = sorted((r for r in records[key] if r["kind"] == ENGINE_CALL and "call" in r), key=lambda r: r["call"])
    clients = client_records(key)
    labels = marks(clients)  # by the place of the request in the client records, from 1
    sent = iter(read_run(rows[key], records[key]).requests)  # the work requests that the relay sent on, in order
    steps = []
    for record in sorted((r for r in clients if r["kind"] == "work"), key=lambda r: r["request"]):
        calls = next(sent).calls if "calls_before" in record else []
        first_call = engine[record["calls_before"]] if calls else None
        steps.append(Step(
            summary=labels[clients.index(record) + 1] == SUMMARY,
            request=digest(without_call_ids(record["body"]["messages"])),
            slot=requested_slot(first_call) if first_call else None,
            engine_prompt=digest(without_call_ids(first_call["body"]["messages"])) if first_call else "",
            reply=digest(reply_content(record.get("reply", ""))),
            calls=[(call.generated, call.finish) for call in calls],
        ))
    return steps


def first_difference(first, second):
    """The class of the first step at which the two runs of a pair differ."""
    for a, b in zip(first, second):
        if a.request != b.request:
            return "compaction in one pass only" if a.summary != b.summary else "different client request"
        if a.slot != b.slot:
            return "different requested id_slot"
        if a.engine_prompt != b.engine_prompt:
            return "masking or cut_reasoning changed engine prompt"
        if a.reply != b.reply:
            return "same engine prompt, different engine reply"
    return "one run ended first" if len(first) != len(second) else "no difference"


def final_claim(key):
    """The last work request got a reply that ended by itself with no tool call and generated tokens."""
    work = [r for r in records[key] if r["kind"] == "work"]
    last = max(work, key=lambda r: r["request"], default={})
    if "refused" in last or last.get("withheld", True):
        return False  # the client got the refusal text of the harness, or no reply
    usage, finish, tool_call = read_reply(last["reply"])
    return finish == "stop" and not tool_call and usage.get("completion_tokens", 0) > 0


def stopped_after_three_cuts(key):
    """The client ended with an error, and each of the last three work requests ends at the output limit."""
    last_three = [step.calls for step in steps[key][-3:]]
    exits = rows[key]["client_exits"]
    return (bool(exits) and exits[-1] != 0 and len(last_three) == 3
            and all(calls[-1:] == [(LIMIT, "length")] for calls in last_three))


def log_counts(keys):
    """(mask outcomes with a budget other than 0, stage=cut_reasoning lines) of the client requests of these runs."""
    outcomes, cuts = Counter(), 0
    for key in keys:
        for request_id in map(reply_id, client_records(key)):
            outcomes.update(outcome for outcome, _ in masks[key[0]].get(request_id, []))
            cuts += cut_lines[key[0]][request_id]
    return ", ".join(f"{name} {count}" for name, count in sorted(outcomes.items())) or "none", cuts


def share(count, total):
    return f"{count} of {total} ({count / total:.3f})" if total else "0 of 0"


def binomial_interval(count, total):
    """The exact (Clopper-Pearson) 95 % interval of a share. Each limit puts 2.5 % in one tail of the binomial."""
    def tail(least, p):
        """The chance of `least` or more discordant pairs when the rate is p. It rises with p."""
        return sum(comb(total, i) * p ** i * (1 - p) ** (total - i) for i in range(least, total + 1))

    def rate_at(least, chance):
        """The rate at which tail(least, rate) is equal to the chance, by 60 halvings."""
        low, high = 0.0, 1.0
        for _ in range(60):
            middle = (low + high) / 2
            low, high = (middle, high) if tail(least, middle) < chance else (low, middle)
        return (low + high) / 2

    lower = 0.0 if count == 0 else rate_at(count, 0.025)
    upper = 1.0 if count == total else rate_at(count + 1, 0.975)
    return lower, upper


def bootstrap_interval(discordant_of_task, runs_of_task):
    """The 95 % interval of the chance disagreement rate when the draw unit is the task: BOOTSTRAP_DRAWS draws of
    36 tasks with replacement, and the values at 2.5 % and 97.5 % of the sorted rates."""
    draw = random.Random(RANDOM_SEED)
    rates = sorted(sum(draw.choices(discordant_of_task, k=len(tasks))) / (len(tasks) * runs_of_task)
                   for _ in range(BOOTSTRAP_DRAWS))
    return rates[int(0.025 * BOOTSTRAP_DRAWS)], rates[int(0.975 * BOOTSTRAP_DRAWS) - 1]


def relabel_rate(discordant):
    """(a) The share of the relabelings in which the registered test gives p <= 1/10 for pass2 above pass1.
    A relabeling swaps the names pass1 and pass2 in each discordant pair or leaves them. `discordant` holds
    (task number from 0, +1 for pass2_only or -1 for pass1_only). Give (the share, "exact" or the draws)."""
    p_of = {}  # the test reads only the task differences, so equal differences give an equal p

    def gain(swaps):
        task_differences = [0] * len(tasks)
        for (task, sign), swap in zip(discordant, swaps):
            task_differences[task] += sign * swap
        values = tuple(sorted(task_differences))
        if values not in p_of:
            p_of[values] = sign_test(values)
        return p_of[values] <= SIGNIFICANCE

    if len(discordant) <= EXACT_PAIRS:
        gains = sum(gain(swaps) for swaps in itertools.product((1, -1), repeat=len(discordant)))
        return Fraction(gains, 2 ** len(discordant)), "exact"
    draw = random.Random(RANDOM_SEED)
    gains = sum(gain(draw.choices((1, -1), k=len(discordant))) for _ in range(RELABEL_DRAWS))
    return Fraction(gains, RELABEL_DRAWS), f"{RELABEL_DRAWS} draws"


def sign_flip_rate(sizes):
    """(b) The share of all 2^m sign assignments of the m task differences other than 0 in which the registered
    test gives p <= 1/10. The p of an assignment is the share of the assignments with the same sum or a larger
    sum. So the block counts the assignments of each sum, and does not make each assignment."""
    assignments = Counter({0: 1})
    for size in sizes:
        longer = Counter()
        for total, count in assignments.items():
            longer[total + size] += count
            longer[total - size] += count
        assignments = longer
    gains = at_or_above = 0
    for total in sorted(assignments, reverse=True):
        at_or_above += assignments[total]
        if Fraction(at_or_above, 2 ** len(sizes)) <= SIGNIFICANCE:
            gains += assignments[total]
    return Fraction(gains, 2 ** len(sizes))


# The grades.
runs = {key: measure(rows[key], records[key]) for key in rows}
steps = {key: steps_of(key) for key in rows}
won = {key for key in rows if delivered(rows[key])}
pairs = [(task, seed) for task in tasks for seed in SEEDS]


def outcome(pair):
    first, second = ("pass1", *pair) in won, ("pass2", *pair) in won
    return "both" if first and second else "pass1_only" if first else "pass2_only" if second else "neither"


def discordant(pair):
    return outcome(pair) in ("pass1_only", "pass2_only")


found = Counter(map(outcome, pairs))
if found["pass2_only"] - found["pass1_only"] != sum(k[0] == "pass2" for k in won) - sum(k[0] == "pass1" for k in won):
    sys.exit("No result: the pairs do not agree with the delivered runs")
stratum = {task: rows["pass1", task, SEEDS[0]]["stratum"] for task in tasks}
messages = {task: rows["pass1", task, SEEDS[0]]["messages"] for task in tasks}
differences = [sum((("pass2", task, seed) in won) - (("pass1", task, seed) in won) for seed in SEEDS) for task in tasks]

print("### Delivery of each task\n")
table_header(["Task", "Stratum", "Messages", "Delivered pass1", "Delivered pass2", "d2 - d1", "Discordant pairs"])
for number, task in enumerate(tasks, 1):
    table_row([number, stratum[task], messages[task],
               *(sum((name, task, seed) in won for seed in SEEDS) for name in PASSES),
               differences[number - 1], sum(discordant((task, seed)) for seed in SEEDS)])

print("\n### Pairs by outcome\n")
table_header(["Group", "Pairs", *OUTCOMES, "discordant", "Chance disagreement rate"])
groups = [("all pairs", pairs)]
groups += [(f"stratum {name}", [p for p in pairs if stratum[p[0]] == name]) for name in STRATA]
groups += [("single message", [p for p in pairs if messages[p[0]] == 1]),
           ("session scripts", [p for p in pairs if messages[p[0]] > 1])]
groups += [(f"seed {seed}", [p for p in pairs if p[1] == seed]) for seed in SEEDS]
groups += [("pass1 ran first", [p for p in pairs if p[1] in PASS1_FIRST]),
           ("pass2 ran first", [p for p in pairs if p[1] not in PASS1_FIRST])]
for group, members in groups:
    count = Counter(map(outcome, members))
    differ = count["pass1_only"] + count["pass2_only"]
    table_row([group, len(members), *(count[name] for name in OUTCOMES), differ, share(differ, len(members))])
differ = found["pass1_only"] + found["pass2_only"]
low, high = binomial_interval(differ, len(pairs))
print(f"\nChance disagreement rate: {share(differ, len(pairs))}")
print(f"Exact binomial 95 % interval: {low:.3f} to {high:.3f}")
low, high = bootstrap_interval([sum(discordant((task, seed)) for seed in SEEDS) for task in tasks], len(SEEDS))
print(f"Task bootstrap 95 % interval ({BOOTSTRAP_DRAWS} draws, seed {RANDOM_SEED}): {low:.3f} to {high:.3f}")

print("\n### First difference of each pair\n")
table_header(["Class", "Pairs", *OUTCOMES])
first = {pair: first_difference(steps["pass1", *pair], steps["pass2", *pair]) for pair in pairs}
for name in CLASSES:
    count = Counter(outcome(pair) for pair in pairs if first[pair] == name)
    table_row([name, sum(count.values()), *(count[o] for o in OUTCOMES)])

totals = {}
for name in PASSES:
    keys = [key for key in rows if key[0] == name]
    calls = [call for key in keys for step in steps[key] for call in step.calls]
    gpu_s = sum(runs[key].gpu_s for key in keys)
    generated = sum(runs[key].generated_tokens for key in keys)
    delivered_tasks = len({key[1] for key in keys if key in won})
    mask_outcomes, cut_reasoning = log_counts(keys)
    totals[name] = {"cost": Fraction(gpu_s) * 1000 / generated,
                    "per_hour": Fraction(delivered_tasks) * 3600 / Fraction(gpu_s)}
    print(f"\n### Totals of {name}\n")
    print(f"Work requests that ask for a smaller output limit than 4,096: {smaller[name]}")
    print(f"Runs with a final claim: {sum(final_claim(key) for key in keys)}")
    print(f"Delivered runs: {sum(key in won for key in keys)}")
    print(f"Delivered tasks: {delivered_tasks}")
    print(f"Delivered tasks for each GPU hour: {float(totals[name]['per_hour']):.3f}")
    print(f"Replies cut at the output limit: {sum(call == (LIMIT, 'length') for call in calls)}")
    print(f"Replies cut by the rest of the run budget: {sum(c[1] == 'length' and c[0] != LIMIT for c in calls)}")
    print(f"Runs in which the client stopped after three cut replies: {sum(stopped_after_three_cuts(k) for k in keys)}")
    print(f"Compaction requests of the client: {sum(compactions(key) for key in keys)}")
    print(f"Mask lines with a budget other than 0, by outcome: {mask_outcomes}")
    print(f"Cut-reasoning log lines: {cut_reasoning}")
    print(f"Prompt tokens: {sum(sum(runs[key].tokens) for key in keys)}")
    print(f"Generated tokens: {generated}")
    print(f"Model calls: {sum(rows[key]['calls'] for key in keys)}")
    print(f"GPU seconds: {gpu_s:.1f}")
    print(f"Wall-clock seconds: {sum(runs[key].wall_s for key in keys):.1f}")
    print(f"GPU seconds for each 1,000 generated tokens: {float(totals[name]['cost']):.3f}")

print("\n### Registered test on the two passes\n")
cost_ratio = totals["pass2"]["cost"] / totals["pass1"]["cost"]
equal_compute = abs(cost_ratio - 1) <= Fraction(5, 100)
print(f"GPU seconds for each 1,000 generated tokens, pass2 divided by pass1: {float(cost_ratio):.3f}. "
      f"Equal compute: {equal_compute}")
for above, below, sign in (("pass2", "pass1", 1), ("pass1", "pass2", -1)):
    p = sign_test([sign * d for d in differences])
    guard_met = equal_compute or totals[above]["per_hour"] >= totals[below]["per_hour"]
    print(f"p_{above}_above = {p}. Guard met: {guard_met}. "
          f'The registered test gives a false "Gain" for {above}: {p <= SIGNIFICANCE and guard_met}')
signed_pairs = [(tasks.index(pair[0]), 1 if outcome(pair) == "pass2_only" else -1) for pair in pairs if discordant(pair)]
rate, method = relabel_rate(signed_pairs)
print(f'(a) False "Gain" rate by pair relabeling ({len(signed_pairs)} discordant pairs, {method}): '
      f"{rate} = {float(rate):.4f}")
sizes = [abs(d) for d in differences if d]
rate = sign_flip_rate(sizes)
print(f'(b) False "Gain" rate by task sign flips ({len(sizes)} tasks with a difference, exact): '
      f"{rate} = {float(rate):.4f}")

print("\n### Reach of the session scripts\n")
scripts = [task for task in tasks if messages[task] > 1]
columns = ["Group", "Runs", "Message 2", "Message 3", "Message 4", "Message 4, 4-message scripts", "All messages",
           CALL_LIMIT, TOKEN_LIMIT, "client_ended", "Client exit other than 0", "Delivered", "All obligations met"]
table_header(columns)


def reach_row(group, keys):
    found_rows = [rows[key] for key in keys]
    four = [row for row in found_rows if row["messages"] == 4]
    stops = Counter(row["stop"] for row in found_rows)
    table_row([group, len(found_rows),
               *(share(sum(row["messages_sent"] >= n for row in found_rows), len(found_rows)) for n in (2, 3, 4)),
               share(sum(row["messages_sent"] >= 4 for row in four), len(four)),
               share(sum(row["messages_sent"] == row["messages"] for row in found_rows), len(found_rows)),
               stops[CALL_LIMIT], stops[TOKEN_LIMIT], stops["client_ended"],
               sum(any(code != 0 for code in row["client_exits"]) for row in found_rows),
               sum(key in won for key in keys),
               sum(row["obligations_met"] == row["obligations"] for row in found_rows)])


session_keys = [key for key in rows if key[1] in scripts]
for name in PASSES:
    reach_row(name, [key for key in session_keys if key[0] == name])
reach_row("both passes", session_keys)
for count in (3, 4):
    reach_row(f"{count}-message scripts, both passes", [key for key in session_keys if messages[key[1]] == count])
for number, task in enumerate(scripts, 1):
    reach_row(f"script {number} ({messages[task]} messages)", [key for key in session_keys if key[1] == task])

print("\n### Session exposure\n")
table_header(["Pass", "Model calls", "Generated tokens", f"Engine calls with more than {HALF_WINDOW} prompt tokens",
              "Compaction requests", "Mask lines by outcome", "Cut-reasoning log lines"])
for name in PASSES:
    keys = [key for key in session_keys if key[0] == name]
    mask_outcomes, cut_reasoning = log_counts(keys)
    table_row([name, sum(rows[key]["calls"] for key in keys), sum(runs[key].generated_tokens for key in keys),
               sum(tokens > HALF_WINDOW for key in keys for tokens in runs[key].tokens),
               sum(compactions(key) for key in keys), mask_outcomes, cut_reasoning])

print("\n### Slot use\n")
slots_of_call = {}  # (prompt tokens, prompt time) of a line of the engine log -> the slots of the lines with these values
log_lines = Counter()
for engine_log in engine_logs:
    for slot, prompt_ms, prompt_n in LOG_TIMING.findall(engine_log.read_text(encoding="utf-8", errors="replace")):
        slots_of_call.setdefault((int(prompt_n), prompt_ms), set()).add(int(slot))
        log_lines[int(slot)] += 1
print(f"Lines of the engine logs, all calls and also the smoke check: slot 0: {log_lines[0]}, slot 1: {log_lines[1]}")
table_header(["Pass", "Asked slot 0", "Asked slot 1", "Asked no slot", "Engine used slot 0", "Engine used slot 1",
              "No one slot in the engine log", "Engine used another slot than asked"])
for name in PASSES:
    asked, used, other = Counter(), Counter(), 0
    for key in rows:
        for record in records[key]:
            if key[0] != name or record["kind"] != ENGINE_CALL or "call" not in record:
                continue
            asked[requested_slot(record)] += 1
            timings = next((part["timings"] for part in reply_parts(record.get("reply", ""))
                            if isinstance(part.get("timings"), dict)), {})
            slots = slots_of_call.get((timings.get("prompt_n"), f"{timings.get('prompt_ms', 0):.2f}"), set())
            slot = next(iter(slots)) if len(slots) == 1 else "none"
            used[slot] += 1
            other += slot != "none" and requested_slot(record) != "omitted" and slot != requested_slot(record)
    table_row([name, asked[0], asked[1], asked["omitted"], used[0], used[1], used["none"], other])
slot_pairs = [list(zip(steps["pass1", *pair], steps["pass2", *pair])) for pair in pairs]
print(f"Pairs with another asked slot in step 1: {sum(bool(p) and p[0][0].slot != p[0][1].slot for p in slot_pairs)}")
print(f"Pairs with another asked slot in one or more steps: {sum(any(a.slot != b.slot for a, b in p) for p in slot_pairs)}")
print("Scored runs that overlap in time: 0")
```

The block prints counts and task numbers from 1 to 36 only. A task number is the place of the task in the sorted list of the identifiers. The block prints no identifier and no text of a record.

**What the block calculates.**

- **Delivery of each task.** For each task: the stratum, the number of messages, the delivered runs of each pass (0 to 3), the task difference `d2 - d1` and the discordant pairs.
- **Pairs by outcome.** The pairs with the outcomes `both`, `neither`, `pass1_only` and `pass2_only`, and the chance disagreement rate: for all 108 pairs, for each stratum, for the tasks with one message and for the session scripts, for each seed, and by the pass that ran first.
  For all pairs, the block gives two 95 % intervals. The exact binomial (Clopper-Pearson) interval takes the 108 pairs as independent. The task bootstrap does not: it draws 36 tasks with replacement 10,000 times with the seed 1325, and it gives the values at 2.5 % and 97.5 % of the sorted rates.
- **First difference of each pair.** The comparison is that of the [causes of the third round of the output limit test](output-limit-test-third-round-causes.md), with one more class for the slot. The block compares the work requests of the two runs in their order, and names the first difference:
  - `different client request` or `compaction in one pass only`: the messages of the client differ. It is the second class when exactly one of the two requests is a compaction request of the client.
  - `different requested id_slot`: the first engine call of the request asks for another slot.
  - `masking or cut_reasoning changed engine prompt`: the client request is equal, but the messages of its first engine call differ.
  - `same engine prompt, different engine reply`: the engine got the same messages and gave another reply.
  - `one run ended first`: all compared requests are equal, and one run has more work requests.
  - `no difference`: none of these.
- **Totals of each pass.** The counts of the [third round of the output limit test](output-limit-test-third-round.md#calculation), and the mask lines and the `stage=cut_reasoning` lines of the endpoint log.
  A run has a final claim when the reply to its last work request has the finish reason `stop`, no tool call, and more than 0 generated tokens in its usage, by the [rule for later registrations](run-limit-causes.md#final-claims-at-the-run-limit).
- **Registered test.** The p-value of `sign_test` on the 36 task differences in both directions (`p_pass2_above`, `p_pass1_above`), with the limit 1/10.
  The guard: the compute is equal when the GPU seconds for each 1,000 generated tokens of the two passes differ by 5 % or less. If not, a "Gain" also needs at least as many delivered tasks for each GPU hour.
- **(a) False "Gain" rate by pair relabeling.** Each discordant pair keeps or swaps the names `pass1` and `pass2`, independently. The rate is the share of these relabelings in which `sign_test` gives 1/10 or less for `pass2` above `pass1`.
  With 18 discordant pairs or fewer, the block uses all `2^k` relabelings. With more, it uses 100,000 draws with the seed 1325.
- **(b) False "Gain" rate by task sign flips.** Each task difference other than 0 keeps its size and gets each sign. The rate is the share of all `2^m` sign assignments in which `sign_test` gives 1/10 or less. The rate is exact.
  Rates (a) and (b) are for one direction, and they do not use the guard. By symmetry, the rate for the other direction is equal.
- **Reach of the session scripts.** For the runs of the tasks with more than one message: the runs that reach message 2, 3 and 4 (`messages_sent >= 2`, `>= 3`, `>= 4`), the runs that got all messages (`messages_sent == messages`), the stop reasons, the runs in which the client exited with a status other than 0, the delivered runs and the runs with all obligations met.
  Message 4 has two denominators: all runs of the group, and the runs of the scripts with 4 messages.
  The rows are: each pass, both passes (72 runs), the scripts with 3 messages, the scripts with 4 messages, and each of the 12 scripts by its place among the session scripts in the sorted list.
- **Session exposure.** For the runs of the session scripts of each pass: the model calls, the generated tokens, the engine calls with more than 16,384 prompt tokens, the compaction requests of the client by `scripts/research/client_compaction.py`, the mask lines by outcome and the `stage=cut_reasoning` lines.
- **Slot use.** For each pass: the engine calls that ask for slot 0, for slot 1 and for no slot; the slot that the engine used, from the `print_timing` line with the same prompt tokens and prompt time as the `timings` of the reply; and the calls for which the engine used another slot than the call asked.
  Also the pairs in which the two runs ask for another slot in step 1 or in any step, and the scored runs that overlap in time. The last count is always 0 in a valid round, because point 5 stops the block.

A `stage=mask` line counts only with a budget other than 0. The endpoint writes one `stage=mask` line and one `stage=cut_reasoning` line for each engine body, so these counts are counts of engine bodies.

Before the commit of this registration, the block was copied out of this page and ran on invented rows. The functions for the intervals and for rate (b) also ran alone.

| Case | Output |
| --- | --- |
| Valid round of 216 runs: 8 session scripts with 3 messages and 4 with 4 messages, 5 pairs `pass2_only` and 1 pair `pass1_only` in 6 tasks | Rate 6 of 108, exact interval 0.021 to 0.117, `p_pass2_above` = 7/64, no false "Gain", rates (a) and (b) 1/64 |
| The same round: one reply cut at 4,096 with a `stage=cut_reasoning` line in each pass | Replies cut at the output limit: 1. Cut-reasoning log lines: 1 |
| The same round: in one run of each pass, the last work request got the refusal text of the harness with `completion_tokens` 0 | Runs with a final claim: 107 of 108 |
| The same round: one valid smaller limit (2,000 after a reply with 30,050 tokens), and a second mask line with an equal budget | The checks pass. Smaller limits: 1 |
| The same round: one pair asks slot 1 in `pass2` and slot 0 in `pass1`; one engine call of each pass has no `id_slot` | Class `different requested id_slot`: 1 pair. Asked no slot: 1 for each pass. Each `print_timing` line found: used another slot than asked 0 |
| The same round: session scripts sent 2 messages or all messages | Message 2: 72 of 72. Message 3: 36 of 72. Message 4: 12 of 72 and 12 of 24 |
| 6 pairs `pass2_only` in 6 tasks | `p_pass2_above` = 1/64, the registered test gives a false "Gain" for `pass2` |
| No discordant pair | Rate 0 of 108, interval 0.000 to 0.034, both p-values 1, rates (a) and (b) 0 |
| 20 discordant pairs | Rate (a) uses 100,000 draws |
| One run is missing | "No result: a run is missing, or the runs did not start in the registered order" |
| One row has the output limit 2,048 | "No result: arm B differs in output_tokens" |
| The first work request of a run asks for 2,048 | "No result: the first work request of a run does not ask for the registered output limit" |
| A later work request asks for 512 | "No result: a work request asks for an output limit that the rule does not allow" |
| A later mask budget is smaller than the budget before it | "No result: a later mask budget of a request is smaller than the budget before it" |
| One run starts 15 seconds before the end of the run before it | "No result: two scored runs overlap in time" |
| The interval function alone, for 0 of 10, 5 of 10 and 10 of 10 | 0 to 0.3085, 0.1871 to 0.8129, 0.6915 to 1 |
| Rate (b) alone, for six sets of task differences | Equal to the count over each sign assignment with `sign_test` |

## What the results section must publish

The second part of this work runs the round from the merged commit of this registration. It adds two sections to this same page, `docs/reports/4.0/chance-rate-and-session-reach.md`, and makes no second page.
It changes no registered rule, no seed, no task, no setting, no validity check and no line of the calculation block.

1. **The amendment before the first scored run**, with its date and time: the commit, the Go version, the SHA-256 of the program, the machine, the result of the new seed scan, the smoke check, and on a rented machine the proof requests, the SHA-256 of `suite.json` there, the money used and the rules for the hidden tests.
2. **The results**, after the round:
   - the result of each validity check and of each check by hand, and the GPU hours used against the cap of 30 hours;
   - the full output of the calculation block, unchanged;
   - the SHA-256 of the saved `calculation.py`, and the statement that it is equal to the block of this page;
   - the record of the engine of each booking or block: the two counts and the name of each engine log file;
   - each repeated run, with its cause, by the rule for the row of a repeated run;
   - the parts that were on, off and not built, with a link to [the pipeline inventory](pipeline-inventory.md);
   - separate lists of what was observed, what is established and what is not established;
   - the name of the private folder of the records on the development server.
3. If a validity check fails, the results section gives the text "No result" and the failed check, and no rate.

## What is not measured

- **The bare engine.** This round does not run the client against the engine with no endpoint. The chance rate of this page is the rate of the product default only.
- **The engine facts of stage 0.** The card memory, the parallel speed, the shared prompt, the request fields, the latency and the silence are in [the measurement of the cost of several model calls](multi-call-cost.md). This round does not measure them again.
- **The confirmation split.** It stays sealed. This round reads no file of it and takes no task from its pool.
- **A verdict on a mechanism.** Both passes are one configuration. No switch has two positions in this round.
- **Other models, other model files, other clients and other limits.**
- **More than two passes.** Two passes give one set of 108 pairs. The round does not show how the rate changes from one set to the next.

## Known risks and limits

- **Few pairs.** With 108 pairs in 36 tasks, the interval of the rate is wide. For example, 14 discordant pairs of 108 give an exact interval of about 0.07 to 0.21.
- **The pairs of one task are not independent.** The task bootstrap is the interval to use for a task-level statement. The exact binomial interval is too narrow if the discordant pairs are in few tasks.
- **Rates (a) and (b) come from one data set.** They tell how often the registered test gives a false "Gain" on differences like the observed ones. They are not the rate of a new round with other tasks.
- **Run order.** The pass that runs second in a pair can find a warm prompt cache in its slot. The order changes with the seed, and the pair table gives the rate by the pass that ran first.
- **The slot record depends on the engine reply.** The block finds the used slot only when the reply of an engine call has `timings` and one log line matches. The table gives the number of calls with no match.
- **Reach is not delivery.** A run that reaches message 4 can fail each obligation. The reach table gives both.
- **Scope.** The numbers apply to this model file, this client, these limits and these 36 tasks.

## Amendment before the first scored run

Added on 2026-12-21 at 02:51 UTC. No scored run of this round exists at this time.
It changes no registered rule, seed, task, setting, validity check, fault rule, GPU cap or line of the calculation block.

**Commit.** The harness and the program use the commit `092ebc059e85227092bd43204a7f1ce714bc983d` of `dev`. This commit contains this page.
The harness runs from a clean checkout of this commit. The commit does not change after this amendment, also when newer code merges.
The program `atlas-endpoint` was built one time from this commit with Go 1.26.2. Both passes run this one file.

| Program | SHA-256 |
| --- | --- |
| `atlas-endpoint` | `b8dd6f521eafc2f752fb4b86ed644c44c6845740a0639d2eac5eb3da6ff4951a` |

**Machine.** All 216 runs are on one rented machine.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 67048204, host id 120071, machine id 21018 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.2185 dollars for each hour |

At 00:21 UTC, the card of the development server ran a booking of a different test for 110 minutes. The nightly test also uses this card each day.
A booking on this card is at most 120 minutes, and the round needs about 15 to 19 GPU hours.
The rented machine runs the blocks one after the other with no queue, so it finishes the round earlier.
The cheapest offer was on the physical machine of a different test that runs now, so the first rental took the next offer.
That machine did not start in 38 minutes and did not answer, so it was destroyed. It received no file and ran no run.
The second rental took the host of the third round of the output limit test, where the proof requests gave 0 different replies.
No two machines of this round existed at the same time.

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) between 01:43 and 01:46 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The SHA-256 of `suite.json` on the machine is `5c3fc15065593f5aed93593aeb68bbf8d73e46360a5955decf493743d991d095`.
- The machine has no hidden test, no reference solution and no key, token or secret of the project.
  A search of the folders for the machine found no token, key or credential before they went to the machine.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 21.61 dollars before this rental.
This sum includes 0.16 dollars for the machine that did not start, and the cost until then of the machine of a different test.

**The hidden tests stay on the development server.** The rules of the [amendment of the first round of the output limit test](output-limit-test.md#amendment-before-the-first-scored-run)
for the hidden tests and for the grading at home apply. The calculation reads the rows that the development server graded. These rows have the SHA-256 of the registered suite.

**Seed scan.** The new seed scan ran from 02:44 to 02:51 UTC on the development server.
It read 290 `runs.jsonl` files: 164 files in folders and 126 files in packed archives. No file had a run with the seed 74, 75 or 76.
No `runs.jsonl` file was unreadable. Three other archive files could not be read: two empty demo files, and one archive of source files that ends early.
The readable part of that archive has no `runs.jsonl` file, and the archive is older than this registration. So none of the three can hold a run of this round.

**Smoke check.** The [smoke check](#start-conditions) ran on this machine from 01:59 to 02:34 UTC, in a folder of its own and with its own endpoint logs.

- The 6 runs have the status ok. The rows agree with the registration, and each row has the limits of its group.
- The log of `pass1` has 77 `stage=mask` lines, and the log of `pass2` has 66. Each engine call of both passes has the field `id_slot`.
- The record of the engine gives the two counts 1 and 1. Each process of the program had `ATLAS_PARALLEL_SLOTS=2` in its environment.
- The smoke check had no moved attempt, so `cmp` found each check copy equal to its log.
  With Python 3.12, `calculation-machine.py` on the check copies stopped with "No result: a run is missing, or the runs did not start in the registered order".
- Both processes of the program stopped after the smoke check. The scored blocks start them again with `$ROUND/home-pass1` and `$ROUND/home-pass2`, and with new logs.
- The grading at home graded the 6 rows of the smoke check again. Each grade agreed with the rules of the grade. The check printed no grade.

**Four points of the review of this registration.**

1. *Python.* The calculation block needs Python 3.11 or later. Python 3.12 runs the block for the smoke check, after each block and for the final calculation.
2. *Check copies of the endpoint logs.* Before the harness starts an attempt, the round script writes the start mark of the attempt: the byte size of `endpoint-pass1.log` and of `endpoint-pass2.log`.
   A moved attempt is an attempt that a fault of the machine or of the harness stopped, and that a new attempt repeats.
   The lines of a moved attempt stay in the endpoint logs, and point 3 of the validity checks finds a `request_id` with no client record.
   So the block reads check copies of the two logs. A copy leaves out the byte range of each moved attempt, from its start mark to the start mark of its repeat.
   This command makes the copies. `check_logs.py` is in the private records.

   ```sh
   python3 -B check_logs.py "$ROUND" "$ROUND/check-logs"
   ```

   For one moved attempt, S is the size of a log in the start mark of the moved attempt, and R is its size in the start mark of the repeat.
   The copy of that log is then equal to the output of this command:

   ```sh
   { head -c "$S" endpoint-pass1.log; tail -c +"$((R + 1))" endpoint-pass1.log; } > check-logs/endpoint-pass1.log
   ```

   With no moved attempt, `cmp` finds each copy equal to its log.
3. *The block on the machine.* `calculation-machine.py` differs from the block in one line: the value of `suite_sha256` in `registered()`. It holds the SHA-256 of `suite.json` on the machine.
   The smoke check and the check after each block use `calculation-machine.py`.
   The final calculation uses the block unchanged, on the rows that the development server graded.
4. *Wording.* The endpoint writes at most one `stage=mask` line and at most one `stage=cut_reasoning` line for each engine body.
   It writes the `stage=cut_reasoning` line only when the body has one or more trailing pairs (`pairs` > 0).
   The registered sentence "The endpoint writes one `stage=mask` line and one `stage=cut_reasoning` line for each engine body" stays. The counts are still counts of engine bodies.

## Results

Added on 2026-12-21, after all 216 runs and the grading. All validity checks passed.

- **Question 1.** The delivery differs in 4 of 108 pairs. The chance disagreement rate is 0.037, with a task bootstrap 95 % interval of 0.009 to 0.074.
  The registered test gives no false "Gain" in this round. On differences like these, 1 of 16 relabelings gives a false "Gain" for each direction.
- **Question 2.** Of the 72 runs of the session scripts, 70 reach message 2 and 70 reach message 3. Of the 18 runs with four messages, 16 reach message 4.

The rate applies to two passes with the same seeds and the same configuration.
It is not an upper limit for the chance differences between two arms that are not equal (see [what is not established](#what-is-not-established)).

### The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `092ebc059e85227092bd43204a7f1ce714bc983d`, 2026-12-20 |
| SHA-256 of the program `atlas-endpoint`, for both passes | `b8dd6f521eafc2f752fb4b86ed644c44c6845740a0639d2eac5eb3da6ff4951a`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots` |
| Switches that are off | `LoopChecks`, `Candidates` (the start command sets `ATLAS_CANDIDATES=false`) |
| Steering vector | The engine loaded no steering vector |
| Machine | The rented machine of the [amendment](#amendment-before-the-first-scored-run) |
| First scored run | Started on 2026-12-21 at 02:54:08 UTC |
| End of the last block | 2026-12-21 at 19:59:06 UTC |
| Runs | 216 of 216: 36 tasks, the seeds 74, 75 and 76, two passes, in the registered order |

- The amendment was committed at 02:52:14 UTC and posted on issue #1152 at 02:52:57 UTC. The first scored run started after both.
- The machine got the tasks with no hidden test. After the round, the development server graded each packed work folder with the registered suite.

### Checks before the calculation

The first five rows are the [validity checks](#validity-checks) of the calculation block. The other rows were done apart from the block.

| Check | Result |
| --- | --- |
| 1. Settings and order | Passed: 216 different runs, 108 in each pass, with the registered settings and in the registered order |
| 2. The work requests | Passed. No work request asks for a smaller output limit than 4,096 |
| 3. The mask budgets | Passed |
| 4. Pair consistency | Passed: 1 minus 3 is -2, and 78 minus 80 is -2 |
| 5. Slots and times | Passed: each engine call asks for slot 0 or slot 1, and no two scored runs overlap in time |
| By hand: the GPU cap did not stop the round | Passed: 62,189 of 108,000 GPU seconds |
| By hand: one program and its environment | Passed: each block checked the SHA-256 of `atlas-endpoint` before its first run, and it was the value of the table above. Each process had `ATLAS_PARALLEL_SLOTS=2` in its environment |
| By hand: no steering vector | Passed: no record of the engine shows a control vector option |
| Grading at home | Passed: the grade of each of the 216 rows agrees with the rules of the grade |
| Check after each block | Passed: after the blocks 1 to 10, the block stopped with "No result: a run is missing, or the runs did not start in the registered order". After block 11 the round had 216 rows, so the next run of the block was the final calculation |
| Check copies of the endpoint logs | Each copy is equal to its log |

**One reading of the harness log before the end.** The registration says that nobody reads `harness.log` before all 216 runs are complete.
At 05:07 UTC, a command for the progress printed the last two lines of this log. They gave the status, the stop reason and the grade on the machine of two runs.
The machine had no hidden test, so its check gives "fail" for each scored run. These two grades hold no information on delivery.
The development server had graded no scored run at that time. No setting, run or rule changed after this reading.
After it, the progress came from the number of rows only. Nobody read a grade of the development server before the final calculation.

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each block. All blocks started on 2026-12-21 (UTC).

| Block | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Proof requests | 01:43 | 109 | 2 requests, with no score |
| Smoke check | 01:59 | 2,028 | 6, with no score |
| 1 | 02:53 | 5,961 | 34 |
| 2 | 04:33 | 5,477 | 18 |
| 3 | 06:07 | 5,748 | 12 |
| 4 | 07:44 | 6,087 | 30 |
| 5 | 09:27 | 5,554 | 18 |
| 6 | 11:02 | 6,199 | 18 |
| 7 | 12:48 | 5,804 | 20 |
| 8 | 14:28 | 5,608 | 28 |
| 9 | 16:04 | 5,803 | 14 |
| 10 | 17:44 | 5,407 | 16 |
| 11 | 19:18 | 2,404 | 8 |
| Total | | 62,189 | 216 scored |

The total is 17.27 GPU hours. The cap of the round is 30 GPU hours.

The rented machine cost 4.10 dollars, at 0.2185 dollars for each hour. It ran from 01:29 UTC to 20:14 UTC on 2026-12-21.
The machine that did not start cost 0.16 dollars. So this round used 4.26 dollars.
All rented machines together used 26.60 dollars of the limit of 50 dollars.

### Output of the calculation block

The block ran one time on the graded rows, from 21:01 to 21:06 UTC, with Python 3.12 and the check copies of the endpoint logs. Its exit status was 0.
It ran from the clean checkout of the commit of the round.
The SHA-256 of the saved `calculation.py` is `45006e1a74e95b104cdfbd527ca5241d4a11e3f7e032f5353d91a0f7fec71bb0`. The file is equal to the block of this page at that commit.
This is the full output, unchanged:

```text
### Delivery of each task

| Task | Stratum | Messages | Delivered pass1 | Delivered pass2 | d2 - d1 | Discordant pairs |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | short | 1 | 3 | 3 | 0 | 0 |
| 2 | short | 1 | 3 | 3 | 0 | 0 |
| 3 | short | 1 | 3 | 3 | 0 | 0 |
| 4 | short | 1 | 3 | 3 | 0 | 0 |
| 5 | short | 1 | 3 | 3 | 0 | 0 |
| 6 | short | 1 | 3 | 3 | 0 | 0 |
| 7 | short | 1 | 3 | 3 | 0 | 0 |
| 8 | short | 1 | 3 | 3 | 0 | 0 |
| 9 | medium | 1 | 3 | 3 | 0 | 0 |
| 10 | medium | 1 | 3 | 3 | 0 | 0 |
| 11 | medium | 1 | 1 | 1 | 0 | 0 |
| 12 | medium | 1 | 3 | 3 | 0 | 0 |
| 13 | medium | 1 | 1 | 1 | 0 | 0 |
| 14 | medium | 1 | 3 | 3 | 0 | 0 |
| 15 | medium | 1 | 0 | 0 | 0 | 0 |
| 16 | medium | 1 | 2 | 2 | 0 | 0 |
| 17 | long | 3 | 0 | 0 | 0 | 0 |
| 18 | long | 3 | 1 | 0 | -1 | 1 |
| 19 | long | 3 | 1 | 1 | 0 | 0 |
| 20 | long | 3 | 1 | 1 | 0 | 0 |
| 21 | long | 1 | 3 | 3 | 0 | 0 |
| 22 | long | 1 | 3 | 3 | 0 | 0 |
| 23 | long | 1 | 0 | 0 | 0 | 0 |
| 24 | long | 1 | 1 | 1 | 0 | 0 |
| 25 | long | 3 | 3 | 3 | 0 | 0 |
| 26 | long | 3 | 3 | 2 | -1 | 1 |
| 27 | long | 4 | 2 | 2 | 0 | 0 |
| 28 | long | 3 | 3 | 3 | 0 | 0 |
| 29 | long | 4 | 3 | 3 | 0 | 0 |
| 30 | long | 3 | 3 | 3 | 0 | 0 |
| 31 | long | 4 | 2 | 3 | 1 | 1 |
| 32 | long | 3 | 3 | 3 | 0 | 0 |
| 33 | medium | 1 | 2 | 2 | 0 | 0 |
| 34 | medium | 1 | 2 | 1 | -1 | 1 |
| 35 | medium | 1 | 3 | 3 | 0 | 0 |
| 36 | medium | 1 | 1 | 1 | 0 | 0 |

### Pairs by outcome

| Group | Pairs | both | neither | pass1_only | pass2_only | discordant | Chance disagreement rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all pairs | 108 | 77 | 27 | 3 | 1 | 4 | 4 of 108 (0.037) |
| stratum short | 24 | 24 | 0 | 0 | 0 | 0 | 0 of 24 (0.000) |
| stratum medium | 36 | 23 | 12 | 1 | 0 | 1 | 1 of 36 (0.028) |
| stratum long | 48 | 30 | 15 | 2 | 1 | 3 | 3 of 48 (0.062) |
| single message | 72 | 54 | 17 | 1 | 0 | 1 | 1 of 72 (0.014) |
| session scripts | 36 | 23 | 10 | 2 | 1 | 3 | 3 of 36 (0.083) |
| seed 74 | 36 | 25 | 9 | 1 | 1 | 2 | 2 of 36 (0.056) |
| seed 75 | 36 | 25 | 9 | 2 | 0 | 2 | 2 of 36 (0.056) |
| seed 76 | 36 | 27 | 9 | 0 | 0 | 0 | 0 of 36 (0.000) |
| pass1 ran first | 72 | 52 | 18 | 1 | 1 | 2 | 2 of 72 (0.028) |
| pass2 ran first | 36 | 25 | 9 | 2 | 0 | 2 | 2 of 36 (0.056) |

Chance disagreement rate: 4 of 108 (0.037)
Exact binomial 95 % interval: 0.010 to 0.092
Task bootstrap 95 % interval (10000 draws, seed 1325): 0.009 to 0.074

### First difference of each pair

| Class | Pairs | both | neither | pass1_only | pass2_only |
| --- | --- | --- | --- | --- | --- |
| no difference | 67 | 51 | 16 | 0 | 0 |
| same engine prompt, different engine reply | 4 | 2 | 2 | 0 | 0 |
| different requested id_slot | 0 | 0 | 0 | 0 | 0 |
| different client request | 37 | 24 | 9 | 3 | 1 |
| compaction in one pass only | 0 | 0 | 0 | 0 | 0 |
| masking or cut_reasoning changed engine prompt | 0 | 0 | 0 | 0 | 0 |
| one run ended first | 0 | 0 | 0 | 0 | 0 |

### Totals of pass1

Work requests that ask for a smaller output limit than 4,096: 0
Runs with a final claim: 95
Delivered runs: 80
Delivered tasks: 33
Delivered tasks for each GPU hour: 4.276
Replies cut at the output limit: 41
Replies cut by the rest of the run budget: 13
Runs in which the client stopped after three cut replies: 0
Compaction requests of the client: 59
Mask lines with a budget other than 0, by outcome: masked 319, overflow_cut 1, overflow_masked 3, unchanged 1704
Cut-reasoning log lines: 28
Prompt tokens: 23010567
Generated tokens: 1193986
Model calls: 2308
GPU seconds: 27784.0
Wall-clock seconds: 29860.3
GPU seconds for each 1,000 generated tokens: 23.270

### Totals of pass2

Work requests that ask for a smaller output limit than 4,096: 0
Runs with a final claim: 93
Delivered runs: 78
Delivered tasks: 32
Delivered tasks for each GPU hour: 4.195
Replies cut at the output limit: 42
Replies cut by the rest of the run budget: 15
Runs in which the client stopped after three cut replies: 0
Compaction requests of the client: 57
Mask lines with a budget other than 0, by outcome: masked 270, overflow_cut 1, overflow_masked 16, unchanged 1675
Cut-reasoning log lines: 26
Prompt tokens: 22114148
Generated tokens: 1186666
Model calls: 2236
GPU seconds: 27460.5
Wall-clock seconds: 29478.1
GPU seconds for each 1,000 generated tokens: 23.141

### Registered test on the two passes

GPU seconds for each 1,000 generated tokens, pass2 divided by pass1: 0.994. Equal compute: True
p_pass2_above = 15/16. Guard met: True. The registered test gives a false "Gain" for pass2: False
p_pass1_above = 5/16. Guard met: True. The registered test gives a false "Gain" for pass1: False
(a) False "Gain" rate by pair relabeling (4 discordant pairs, exact): 1/16 = 0.0625
(b) False "Gain" rate by task sign flips (4 tasks with a difference, exact): 1/16 = 0.0625

### Reach of the session scripts

| Group | Runs | Message 2 | Message 3 | Message 4 | Message 4, 4-message scripts | All messages | call_limit | token_limit | client_ended | Client exit other than 0 | Delivered | All obligations met |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pass1 | 36 | 35 of 36 (0.972) | 35 of 36 (0.972) | 8 of 36 (0.222) | 8 of 9 (0.889) | 34 of 36 (0.944) | 0 | 4 | 32 | 0 | 25 | 25 |
| pass2 | 36 | 35 of 36 (0.972) | 35 of 36 (0.972) | 8 of 36 (0.222) | 8 of 9 (0.889) | 34 of 36 (0.944) | 0 | 6 | 30 | 1 | 24 | 24 |
| both passes | 72 | 70 of 72 (0.972) | 70 of 72 (0.972) | 16 of 72 (0.222) | 16 of 18 (0.889) | 68 of 72 (0.944) | 0 | 10 | 62 | 1 | 49 | 49 |
| 3-message scripts, both passes | 54 | 52 of 54 (0.963) | 52 of 54 (0.963) | 0 of 54 (0.000) | 0 of 0 | 52 of 54 (0.963) | 0 | 7 | 47 | 1 | 34 | 34 |
| 4-message scripts, both passes | 18 | 18 of 18 (1.000) | 18 of 18 (1.000) | 16 of 18 (0.889) | 16 of 18 (0.889) | 16 of 18 (0.889) | 0 | 3 | 15 | 0 | 15 | 15 |
| script 1 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 1 | 5 | 1 | 0 | 0 |
| script 2 (3 messages) | 6 | 5 of 6 (0.833) | 5 of 6 (0.833) | 0 of 6 (0.000) | 0 of 0 | 5 of 6 (0.833) | 0 | 3 | 3 | 0 | 1 | 1 |
| script 3 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 0 | 6 | 0 | 2 | 2 |
| script 4 (3 messages) | 6 | 5 of 6 (0.833) | 5 of 6 (0.833) | 0 of 6 (0.000) | 0 of 0 | 5 of 6 (0.833) | 0 | 1 | 5 | 0 | 2 | 2 |
| script 5 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 0 | 6 | 0 | 6 | 6 |
| script 6 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 1 | 5 | 0 | 5 | 5 |
| script 7 (4 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 4 of 6 (0.667) | 4 of 6 (0.667) | 4 of 6 (0.667) | 0 | 2 | 4 | 0 | 4 | 4 |
| script 8 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 1 | 5 | 0 | 6 | 6 |
| script 9 (4 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 | 1 | 5 | 0 | 6 | 6 |
| script 10 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 0 | 6 | 0 | 6 | 6 |
| script 11 (4 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 | 0 | 6 | 0 | 5 | 5 |
| script 12 (3 messages) | 6 | 6 of 6 (1.000) | 6 of 6 (1.000) | 0 of 6 (0.000) | 0 of 0 | 6 of 6 (1.000) | 0 | 0 | 6 | 0 | 6 | 6 |

### Session exposure

| Pass | Model calls | Generated tokens | Engine calls with more than 16384 prompt tokens | Compaction requests | Mask lines by outcome | Cut-reasoning log lines |
| --- | --- | --- | --- | --- | --- | --- |
| pass1 | 1303 | 575324 | 34 | 32 | masked 232, overflow_masked 3, unchanged 959 | 11 |
| pass2 | 1238 | 565853 | 27 | 31 | masked 186, overflow_masked 16, unchanged 931 | 8 |

### Slot use

Lines of the engine logs, all calls and also the smoke check: slot 0: 2584, slot 1: 1960
| Pass | Asked slot 0 | Asked slot 1 | Asked no slot | Engine used slot 0 | Engine used slot 1 | No one slot in the engine log | Engine used another slot than asked |
| --- | --- | --- | --- | --- | --- | --- | --- |
| pass1 | 1304 | 1004 | 0 | 1296 | 996 | 16 | 0 |
| pass2 | 1280 | 956 | 0 | 1275 | 952 | 9 | 0 |
Pairs with another asked slot in step 1: 0
Pairs with another asked slot in one or more steps: 2
Scored runs that overlap in time: 0
```

### Record of the engine for each block

Count 1 is the count of `--parallel 2` in the command line. Count 2 is the count of `LLAMA_ARG_CACHE_RAM=0` in the environment. Each count must be 1.

| Block | Count 1 | Count 2 | Control vector options | Engine log |
| --- | ---: | ---: | ---: | --- |
| 1 | 1 | 1 | 0 | `engine-1.log` |
| 2 | 1 | 1 | 0 | `engine-2.log` |
| 3 | 1 | 1 | 0 | `engine-3.log` |
| 4 | 1 | 1 | 0 | `engine-4.log` |
| 5 | 1 | 1 | 0 | `engine-5.log` |
| 6 | 1 | 1 | 0 | `engine-6.log` |
| 7 | 1 | 1 | 0 | `engine-7.log` |
| 8 | 1 | 1 | 0 | `engine-8.log` |
| 9 | 1 | 1 | 0 | `engine-9.log` |
| 10 | 1 | 1 | 0 | `engine-10.log` |
| 11 | 1 | 1 | 0 | `engine-11.log` |

The command line of the engine is the same in all 11 blocks.

### Repeated and stopped attempts

No run was repeated, and no attempt was stopped. Each of the 11 blocks ended with no fault. The 216 rows are 216 different runs, each with one attempt.
So each check copy of an endpoint log is equal to its log.

### Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 17 mechanisms that are on, 18 that are off, 44 that are not built and 13 that are deleted.

- On: the form checks with the private form repair, masking, the return of cut reasoning, the agent slot and one slot for each session.
  11 mechanisms with no switch of their own are also on, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the candidate step, the V3 stages and other mechanisms, for example the steering vector.
- Not built: for example the ledger, the obligations and the completion note.

### What was observed

These points are counts of the output above, if the point does not say something different.

- 77 pairs are delivered in both passes and 27 in neither pass. 3 pairs are delivered only in `pass1`, and 1 only in `pass2`.
- `pass1` delivered 80 of 108 runs, and `pass2` delivered 78.
- The 4 discordant pairs are in 4 different tasks: 1 medium task and 3 long tasks. Three of these tasks are session scripts.
- 67 pairs have no difference in any request, slot or reply that the block compares. Each of them has the same delivery in both passes.
- In 37 pairs, the first difference is a request of the client. All 4 discordant pairs are in this class.
- In 4 pairs, the first difference is a reply of the engine to the same messages.
- No pair has a different slot, masking or the return of cut reasoning as its first difference.
- The seed changes the delivery in more tasks than the second pass does. In `pass1`, 12 of 36 tasks have both delivered and undelivered runs. In `pass2`, 11 tasks have both.
- The two passes used about the same compute: 23.270 and 23.141 GPU seconds for each 1,000 generated tokens.
- 68 of the 72 session script runs got all messages. The other 4 stopped at the token limit: 2 after message 1 of 3, and 2 after message 3 of 4. The rows of the harness show this stop.
- No session script run stopped at the call limit. 10 stopped at the token limit.
- 49 of the 72 session script runs are delivered.
- In 2 runs of `pass2`, the client exited with a status other than 0. The rows show that both runs also stopped at the token limit. By the fault rules, a client exit is not a reason to repeat a run.
- The engine used the slot that the call asked for in each call with one matching log line. 25 calls have no one matching slot in the engine logs: 16 of `pass1` and 9 of `pass2`.

### What is established

- **Two passes of one configuration can give a different delivery, also with the same seed, the same program and the same machine.** The 4 discordant pairs show it, and all validity checks passed.
- **For this configuration, these tasks and these seeds, the chance disagreement rate is 4 of 108.** The exact binomial interval is 0.010 to 0.092. The task bootstrap interval is 0.009 to 0.074.
- **The same messages and the same asked slot do not always give the same reply of the engine.** In 4 pairs, this is the first difference.
- **In the 4 discordant pairs, the runs were equal until the client sent a different request.** The block compares each step in order: the client request, the slot, the messages to the engine and the reply.
- **The registered test gave no false "Gain" on these two passes.** Its p-values are 15/16 and 5/16, and its limit is 1/10.
- **With these 4 discordant pairs, a false "Gain" for one pass needs all 4 pairs in the same direction.** Rates (a) and (b) are both 1/16 for one direction.
- **With the run limits of this round, most runs of the session scripts reach their last message.** 68 of 72 runs got all messages.

### What is not established

- **Why the client sent a different request after equal steps.** The block names the class of the first difference only. Nobody read the text of these requests for this page.
- **Why the engine gave a different reply to the same messages in 4 pairs.**
- **The size of the chance differences between two arms that are not equal.** Both runs of a pair have the same seed, and 67 pairs have no difference at all.
  A mechanism that changes the requests can make more pairs differ, and then chance can change the delivery in more pairs. This round does not measure that rate.
- **A higher rate for long tasks or for session scripts.** The rates are 0 of 24, 1 of 36 and 3 of 48 for the three strata, and 3 of 36 for the session scripts. These counts are too small for a conclusion.
- **An effect of the pass that ran first.** The rates are 2 of 72 and 2 of 36.
- **A difference between the two passes.** The passes are one configuration, so 80 against 78 delivered runs is chance.
- **Why the client exited with a status other than 0 in 2 runs.** The rows have no error text.
- **The value of a mechanism.** No switch had two positions in this round, so it gives no verdict on a mechanism.
- **The same rate in a new round.** Two passes give one set of 108 pairs, on one machine, with one model file and one client.

### Private records

The records are in the private folder `chance-rate-baseline` on the development server. They stay private, because the suite is private.
The manifest of the private records has 7,557 files. SHA-256 of the manifest of the private records: `d8e0dfd5ded215852ac448066a1b5f4affe792c7054faef372bb00b45b5acbce`.
