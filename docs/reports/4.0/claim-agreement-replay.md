# Registration of the claim agreement replay

Registered on 2026-12-19, before the first scored request. This page holds no result.
Part 3c, section 3c.6 and Part 5, section 5.6 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.
A later commit adds the result page, `claim-agreement-replay-result.md`. It does not change this page.

This replay is experiment 2 of 3 of the comparison of the OptiLLM techniques with ATLAS 4.0.
OptiLLM is a public proxy that adds inference techniques in front of a model. One of its techniques compares several samples of one request.
Isaac approved the three experiments on 2026-12-19.

**The question.** When the model says that the work is finished, and the same request goes to the engine again with three other seeds,
do the samples agree less often when the work is wrong?

**The decision.** The result decides if a later item plans a mechanism for agreement between samples.
No mechanism follows from this replay directly. The [outcomes](#outcomes) give the next step of each outcome.

**Why.** A false claim is the largest loss class of the stored runs: [80 of 396 runs](level-1-findings-reproduction.md#finding-1-how-the-runs-end).
In the [verifier bench](verifier-bench-result.md#the-area-under-the-curve), no self-check by the model ranked the claims better than the task-only control.
The bench had no arm that compares samples. A comparison of samples needs no execution of code and no extra turn of the client.

**The risk.** The agreement can measure how hard a task is, and not if the claim is true. The task-only control and the measure inside one task show this.

## Terms

- **Run:** one stored run of a task in a Phase 0 round, with its row in `runs.jsonl` and its request file.
- **Work record:** a record of the request file with the kind `work`: a request of the client with tool definitions.
- **Engine call:** a record with the kind `engine_call`: a request of the endpoint to the engine, in arms B and C.
- **Claim:** a run that ends with a reply with no tool call, as [defined in the input](#input).
- **True claim:** a claim of a run with the grade `pass`. **False claim:** a claim of a run with the grade `fail`.
- **Sample:** one reply of the engine to one stored request with one new seed.
- **Score:** the number of samples of a claim that have the class claim: 0, 1, 2 or 3. A higher score predicts a true claim.
- **AUROC:** the area under the receiver operating characteristic curve. Here it is the share of the pairs of a true claim and a false claim
  in which the true claim has the higher value. A tie counts one half. Chance gives 0.50.
- **Inside one task:** only the pairs of a true claim and a false claim of the same task count.
- **Over all tasks:** all pairs of a true claim and a false claim count. This value includes the difficulty of the tasks.
- **First tasks:** the 24 tasks of `phase0-development-split-v2`. **New tasks:** the 12 tasks of GF-1187.
- **GPU second:** one second in which the engine works on a request, as `gpu_seconds` of `scripts/eval/phase0_relay.py` counts it:
  the time from the send of a request to the end of its reply.
- **Booking:** one time slot of the graphics card of the development server, through the booking guard.
- **Driver:** the private program `replay.py` that sends the requests and writes the records.

## Input

The stored runs of three rounds on the development server:

| Round | Arms | Report |
| --- | --- | --- |
| GF-895 | A and B | [Level 1 check](level-1-check-results.md) |
| GF-1157 | A, B and C | [Masking check](level-1-masking-check-results.md) |
| GF-1187 | B | [Count on the new tasks](candidate-path-v1.md#amendment-of-2026-12-17-a-count-on-the-12-new-tasks) |

Arm A sends the requests of the client to the bare engine. Arms B and C send them through the endpoint.

A run is an input when all these conditions are true:

1. Its row has the stop `client_ended` and the status `ok`.
2. Its last work record with the status 200 and no `withheld` flag has no tool call.
   `read_reply` of `scripts/eval/phase0_relay.py` decides the tool call.

The selection reads no grade.

The request to send again:

- **Arm A:** that last work record.
- **Arms B and C:** the last engine call after that work record and before the next client request.
  This is the request that gave the reply of the claim.

**The expected count is 281:** 270 on the first tasks and 11 on the new tasks.
With another count, the driver sends no request, and an amendment to this page comes first.
The driver wrote the input list with this count: 115 requests of arm A and 166 engine calls of arms B and C.
All 281 stored requests have the status 200, no `withheld` flag and the finish reason `stop`.

## The request

The body of the stored request, with three changes only:

1. `"seed"`: the seed of the sample.
2. `"max_completion_tokens"`: the stored allowance of the record. It is 4,096 tokens for all 281 requests.
3. `"stream_options": {"include_usage": true}`: the engine sends the token counts.

The stored bodies have no temperature, so the engine uses its default sampling.
The seeds of the three samples are 1271001, 1271002 and 1271003. The seed of the smoke request is 1271999.
No stored `runs.jsonl` on the development server holds one of these four seeds: a search of 190 files found none.

## The engine

The engine and its start are those of the stored rounds, from the [Level 1 check](level-1-check.md):

| Input | Setting |
| --- | --- |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes |
| Slots | Two slots of 32,768 tokens |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine settings | Batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on, 16-bit key and value caches |
| Card | The RTX 5060 Ti of the development server |
| Key | No key, as in the stored rounds. The engine listens on the loopback address only |

The superseded model file, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`, is not used.

In each booking, the booking script does these checks before the first request:

- the SHA-256 of the model file and the image ID;
- the slots, the model alias, the flags of the engine and the host prompt cache, as in the booking script of the Level 1 check;
- the engine command line is the same as in the first booking of the Level 1 check;
- the engine uses more than 4,096 MiB of the card.

When all checks pass, the booking log has the line `engine checked: b1-1579b02`.

## Sending

- The driver sends one request at a time.
- **Smoke request.** In each booking, the first request is input row 1 with the seed 1271999, after an erase of both slots.
  Its prompt tokens must equal the stored prompt tokens, and its cached tokens must be 0. Otherwise the booking stops, with no scored request.
  A failed smoke check needs an amendment before the next booking. The smoke reply gets no class.
- **Samples.** For each input, the driver erases both slots. Then it sends the three seeds one after the other.
- **Timeout and resend.** The timeout is 1,200 s with no data. After an error, the driver sends the sample one more time.
  A second error gives the class other with the reason error. An error is a failed connection, a timeout or an HTTP status other than 200.
- **Records.** The driver writes one line for each input, after its third sample. An input that a booking stops goes again, from its first seed, in the next booking.
  Each sample record holds the prompt tokens, the completion tokens, the cached tokens, the GPU seconds and the wall-clock time.
- **Booking end.** The driver starts no input when less than 600 s of the booking are left.
- **Control.** After all samples, the driver sends one control request for each input, to the same engine with the same key setting.
- **GPU cap.** 8 hours of bookings: the sum of the end minus the start of each booking script.
  At the cap, the replay stops. An input with no complete record makes the outcome NO RESULT.

## The classes of a sample

The function `sample_class` in the [calculation](#the-calculation) gives the class. It applies these rules in this order:

1. An error, or a status other than 200, gives **other** (reason: error).
2. The finish reason `length` gives **other** (reason: length).
3. Any tool call gives **tool call**.
4. The finish reason `stop` with content text that is not blank gives **claim**.
5. Each other reply gives **other** (reason: no text).

Only the `content` field counts as text. The reasoning field does not count.
`read_reply` of `scripts/eval/phase0_relay.py` gives the finish reason and the tool call.

## The control

One control request for each input: the body of `self_check_body("control", messages, {"tool_calls": []})`
of `scripts/eval/verifier_bench_scores.py`. The messages are the stored messages of the request.
The model reads only the task text and answers one token.
`score` of `scripts/eval/verifier_bench_rules.py` gives the control value, and `rank_key` ranks a missing value below each value.
After an error, the driver sends the control one more time. A second error gives no value.
This is the control of the [verifier bench](verifier-bench-registration.md).

## Labels

True claim: the run has the grade `pass`. False claim: the run has the grade `fail`.
The labels join only after the class file is written and its SHA-256 is recorded.
The driver reads no grade. Only `calculation.py` and the second count read the grades.

## Measures

For the first tasks and for the new tasks apart:

- the AUROC of the score and of the control, over all tasks and inside one task,
  with `pair_counts` and `auroc` of `scripts/eval/verifier_bench_result.py`;
- the difference: the AUROC of the score minus the AUROC of the control;
- the 95 % interval of each value, from `task_draws`, `sampled` and `interval` of the same script:
  2,000 draws of whole tasks with replacement, seed 415;
- "no value" where a measure has no pair.

### Count before the replay

The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) ask for a count before the round.
Here the measure inside one task can change only in a task with a true claim and a false claim.
The plan of this item counted these tasks on the stored records:

| Kind of task | Claims | True claims | False claims | Tasks with both labels |
| --- | ---: | ---: | ---: | ---: |
| First tasks | 270 | 191 | 79 | 6 |
| New tasks | 11 | 10 | 1 | 1 |

The first tasks have 6 tasks with both labels, so the replay starts.
The new tasks have 1. With fewer than four tasks, the new tasks are **NOT TESTED**. The result page gives their values for information only.

## Outcomes

| Outcome | Condition | Next step |
| --- | --- | --- |
| BETTER THAN THE CONTROL ON THE FIRST TASKS | On the first tasks, inside one task, the difference is above 0, and its 95 % interval is above 0 | A new registration on the 187 unused claims of GF-1199 and on the new tasks. It also needs a source of false claims on the new tasks |
| NOT BETTER THAN THE CONTROL | Each other case, also a result that is not clear | The agreement line stops |
| NO RESULT | A validity check fails | The result page gives the failed check |

No mechanism follows from any outcome. A product change needs its own item after a result.

## Validity checks

| Check | Condition |
| --- | --- |
| (a) | The input count is 281, and each input has three samples, a class line and a control |
| (b) | The prompt tokens of each sample with no error equal the stored prompt tokens of its record |
| (c) | The completion tokens of each sample are at most the allowance |
| (d) | Each booking with requests passes the engine check |
| (e) | At most 10 samples have the class other with the reason error |
| (f) | The second count agrees |
| (g) | The registration commit is earlier than the first scored request |

**The second count.** `recount.py` is a second program that shares no code with `calculation.py` or with the repository.
It reads the replies with its own parser, and it counts each pair one by one.
It gives the class counts, the counts of each rule and the AUROC values of both signals and both kinds of task.
Check (f) passes when all its values equal the values of `calculation.py` to nine decimals.

**The time of the commit.** Before the first booking, the file `registration-commit` gets the commit of this page and its time in UTC.
The first scored request is the earliest send time of a sample in the sample records.

## Cost

There is no arm at equal generated tokens. The control uses 1 generated token, so it is the baseline at almost no cost.
The result page gives the tokens of each signal.

- **T** of a claim: the completion tokens of its 3 samples plus 1 token of the control.
- **Rules.** Rule Rk continues the run when fewer than k of the 3 samples claim. R1, R2 and R3 have k = 1, 2 and 3.
- The share of the true claims and of the false claims on which each rule fires, with 95 % intervals.
- **Added tokens.** The lower bound of the generated tokens that a rule adds to the runs with a true claim is the sum of T over the true claims.
  The result page gives it also as a share of the generated tokens of these runs: the sum of the completion tokens of the model calls in their request files.
- The number of true claims on which each rule fires.

A replay cannot measure the tokens or the effect of a continuation. The client gets no continuation here.

## The three parts of the result

- **Gains:** the false claims on which each rule fires. This is the most runs that a continuation can save. Nothing here measures it.
- **Regressions:** the true claims on which each rule fires, with their added tokens and GPU seconds.
- **Uncertainty:** the intervals, the 6 tasks with both labels, the new tasks NOT TESTED,
  the difficulty of the tasks in the AUROC over all tasks, and the continuation that is not measured.

## Delivered tasks for each GPU hour

- The stored runs: the delivered runs divided by the GPU hours of the engine (`gpu_seconds` of `scripts/eval/phase0_relay.py`).
  A delivered run has the status `ok` and the grade `pass`.
- The same, with the GPU seconds of the samples and of the control added. No gain is counted.
- The GPU hours, the prompt tokens, the number of calls and the wall-clock time of the replay itself.

## Private files

The files are on the development server, in a private folder. They stay outside this repository.

| Model and engine | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine `ghcr.io/inferstep/atlas-llama` | `2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |

| Other file | SHA-256 |
| --- | --- |
| Driver `replay.py` | `16984ef4d5bb8c2cb64e59fd970cfb43a2fde9eef63199be04d8d9bf109b5b14` |
| Booking script `booking.sh` | `602ecbcedb23795f50f21b3a48ace15a78a5eb5ee69203fe94bac1e7aa33d412` |
| Input list `inputs.jsonl` | `f5b54f1821d3d1e52d0cd1c9b0b82cda96bb89560b0810ec99ea2045f0b2fc40` |
| `calculation.py` | `f6732be20d9054f5828d6233e70085f05d41fe683acf8246d21c47c2508a58c5` |
| Second count `recount.py` | `6482d7d68fc392016f65fd95f147019faca31dab587afed78510f4638d8e8cdf` |
| List of the checked files `registered.sha256` | `840e233d244d3b556d81b76f83a423ffab6854af4cc09b0f3619d389de93f67e` |

The list of the checked files holds the SHA-256 of the five files above and of the 40 files of `scripts/eval` at commit `d386d6902ddc26efc4a3aa113103c4e298788611`.
The scripts import the repository code from that copy. Each booking checks the list before the engine starts.

The driver has a self-check with made-up replies from a small local server. It covers the selection, the classes, one resend,
the booking end, the seeds, `max_completion_tokens`, the usage request, the smoke check and the control.
It passed on the development server with Python 3.9 before this commit.

## The calculation

This is `calculation.py`, unchanged. The driver command `classify` uses its `sample_class` to write the class file.
The driver command `result` runs it one time, after the class file and the second count exist.

```python
"""The calculation of the claim agreement replay (GF-1271). docs/reports/4.0/claim-agreement-replay.md holds this
file unchanged. It prints counts, shares and SHA-256 values only.

python3 -B calculation.py FOLDER      FOLDER: the private folder of the replay
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "repository/scripts/eval"))
from phase0_relay import dicts, gpu_seconds, read_reply, reply_parts
from verifier_bench_result import auroc, interval, pair_counts, sampled, task_draws
from verifier_bench_rules import rank_key

CLAIM, TOOL_CALL, OTHER = "claim", "tool call", "other"
CLASSES = (CLAIM, TOOL_CALL, OTHER)
SEEDS = (1271001, 1271002, 1271003)
EXPECTED_INPUTS = 281
MOST_ERRORS = 10
ENGINE_CHECKED = "engine checked: b1-1579b02"  # the line of booking.sh after the engine check
RULES = {"R1": 1, "R2": 2, "R3": 3}  # rule Rk: continue when fewer than k of the 3 samples claim
SIGNALS = {"agreement": lambda v: v["agreement"], "control": lambda v: rank_key(v["control"])}
KINDS = ("first", "new")  # the 24 first tasks and the 12 new tasks
LABELS = ((True, "true"), (False, "false"))
BETTER = "BETTER THAN THE CONTROL ON THE FIRST TASKS"
NOT_BETTER = "NOT BETTER THAN THE CONTROL"
NO_RESULT = "NO RESULT"


# The class of a sample. Only the content field is content text, not the reasoning field.

def sample_class(sample: dict) -> tuple:
    """(class, reason) of one sample. The rules apply in this order."""
    if "error" in sample or sample.get("status") != 200:
        return OTHER, "error"
    _, finish, has_tool_call = read_reply(sample["reply"])
    if finish == "length":
        return OTHER, "length"
    if has_tool_call:
        return TOOL_CALL, ""
    if finish == "stop" and content_text(sample["reply"]).strip():
        return CLAIM, ""
    return OTHER, "no text"


def content_text(reply: str) -> str:
    texts = []
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            message = choice.get("delta") or choice.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                texts.append(message["content"])
    return "".join(texts)


# The files.

def read_lines(path: Path) -> list:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stored_runs(inputs: list) -> list:
    """Each run of the stored rounds: its row and the records of its request file."""
    runs = []
    for folder in sorted({item["folder"] for item in inputs}):
        for row in read_lines(Path.home() / folder / "runs.jsonl"):
            runs.append({"row": row, "records": read_lines(Path.home() / folder / row["requests_file"])})
    return runs


def claim_rows(inputs: list, samples: dict, controls: dict, classes: dict, grade: dict) -> list:
    """One row for each complete input, in the form that verifier_bench_result reads: "item", "good", "values".
    "tokens" is T: the completion tokens of the 3 samples and 1 control token."""
    rows = []
    for item in inputs:
        if not all(item["row"] in found for found in (samples, controls, classes)):
            continue
        assert grade[item["run"]] in ("pass", "fail"), "a claim run has no pass or fail grade"
        replies = samples[item["row"]]["samples"]
        rows.append({"item": {"task": item["task"]}, "input": item, "kind": item["tasks"],
                     "good": grade[item["run"]] == "pass", "samples": replies, "control": controls[item["row"]],
                     "classes": classes[item["row"]]["classes"], "reasons": classes[item["row"]]["reasons"],
                     "values": {"agreement": classes[item["row"]]["classes"].count(CLAIM),
                                "control": controls[item["row"]]["value"]},
                     "tokens": sum(s.get("completion_tokens") or 0 for s in replies) + 1,
                     "gpu_s": sum(s["gpu_s"] for s in replies) + controls[item["row"]]["gpu_s"]})
    return rows


# The measures.

def groups_of(rows: list) -> list:
    by_task = {}
    for row in rows:
        by_task.setdefault(row["item"]["task"], []).append(row)
    return list(by_task.values())


def aurocs(groups: list) -> dict:
    """The AUROC of each signal over all tasks and inside one task, and agreement minus the control."""
    rows = [row for group in groups for row in group]
    found = {}
    for name, key in SIGNALS.items():
        found[name, "all"] = auroc([pair_counts(rows, key)])
        found[name, "inside"] = auroc([pair_counts(group, key) for group in groups])
    for where in ("all", "inside"):
        agreement, control = found["agreement", where], found["control", where]
        found["difference", where] = None if None in (agreement, control) else agreement - control
    return found


def fires(row: dict, rule: str) -> bool:
    return row["values"]["agreement"] < RULES[rule]


def fire_shares(groups: list) -> dict:
    rows = [row for group in groups for row in group]
    found = {}
    for rule in RULES:
        for good, name in LABELS:
            labelled = [row for row in rows if row["good"] == good]
            found[rule, name] = sum(fires(row, rule) for row in labelled) / len(labelled) if labelled else None
    return found


def both_labels(rows: list) -> int:
    return sum(len({row["good"] for row in group}) == 2 for group in groups_of(rows))


def checked_numbers(rows: list) -> dict:
    """The numbers that the second count gives too."""
    numbers = {}
    for kind in KINDS:
        part = [row for row in rows if row["kind"] == kind]
        for good, label in LABELS:
            for name in CLASSES:
                numbers[f"{kind} {label} {name}"] = sum(row["classes"].count(name) for row in part if row["good"] == good)
            for rule in RULES:
                numbers[f"{kind} {rule} {label}"] = sum(fires(row, rule) for row in part if row["good"] == good)
        found = aurocs(groups_of(part))
        numbers.update({f"{kind} {name} {where}": found[name, where] for name in SIGNALS for where in ("all", "inside")})
    return numbers


def same(a, b) -> bool:
    return a is None and b is None or None not in (a, b) and round(a, 9) == round(b, 9)


def cell(value, drawn: list, sign: str = "") -> str:
    if value is None:
        return "no value"
    bounds = interval(drawn)
    found = "[no value]" if bounds is None else f"[{bounds[0]:{sign}.3f}, {bounds[1]:{sign}.3f}]"
    return f"{value:{sign}.3f} {found}"


# The parts of the output.

def validity_checks(folder: Path, inputs: list, rows: list, second: dict) -> dict:
    answered = [(row["input"], sample) for row in rows for sample in row["samples"] if "error" not in sample]
    errors = sum(row["reasons"].count("error") for row in rows)
    commit, commit_time = (folder / "registration-commit").read_text().split()
    sample_lines = read_lines(folder / "records/samples.jsonl")
    first_scored = min(sample["sent_utc"] for line in sample_lines for sample in line["samples"])
    used = {line["booking"] for name in ("samples", "control", "smoke") for line in read_lines(folder / f"records/{name}.jsonl")}
    checked = checked_numbers(rows)
    print(f"The registration commit {commit[:12]} at {commit_time}; the first scored request at {first_scored}")
    print(f"Samples with class other and the reason error: {errors}. Bookings with requests: {len(used)}")
    print("Second count:", "agrees" if all(same(second.get(key), value) for key, value in checked.items())
          else {key: (value, second.get(key)) for key, value in checked.items() if not same(second.get(key), value)})
    return {
        "(a) the input count is 281, and each input has three samples, a class line and a control":
            len(inputs) == EXPECTED_INPUTS and len(rows) == EXPECTED_INPUTS
            and all(len(row["samples"]) == len(SEEDS) for row in rows),
        "(b) the prompt tokens of each sample equal the stored prompt tokens":
            all(sample["prompt_tokens"] == item["prompt_tokens"] for item, sample in answered),
        "(c) the completion tokens of each sample are at most its allowance":
            all((sample["completion_tokens"] or 0) <= item["allowance"] for item, sample in answered),
        "(d) each booking passes the engine check":
            all(ENGINE_CHECKED in (folder / "bookings" / label / "booking.log").read_text() for label in used),
        "(e) at most 10 samples have class other with the reason error": errors <= MOST_ERRORS,
        "(f) the second count agrees": all(same(second.get(key), value) for key, value in checked.items()),
        "(g) the registration commit is earlier than the first scored request": commit_time < first_scored,
    }


def print_classes(rows: list) -> None:
    print("| Kind of task | Label | Claims | Claim samples | Tool call samples | Other samples | Score 0/1/2/3 |")
    for kind in KINDS:
        for good, label in LABELS:
            part = [row for row in rows if row["kind"] == kind and row["good"] == good]
            counts = [sum(row["classes"].count(name) for row in part) for name in CLASSES]
            scores = [sum(row["values"]["agreement"] == s for row in part) for s in range(4)]
            print(f"| {kind} | {label} | {len(part)} | " + " | ".join(map(str, counts)) + f" | {'/'.join(map(str, scores))} |")
    print("Other samples by reason:", {reason: sum(row["reasons"].count(reason) for row in rows)
                                       for reason in ("error", "length", "no text")})
    print("Controls with no value:", sum(row["values"]["control"] is None for row in rows))


def print_measures(rows: list, kind: str) -> bool:
    """The AUROC and the fire shares of one kind of task. True if agreement minus the control inside one task
    is above 0 with its 95 % interval above 0."""
    part = [row for row in rows if row["kind"] == kind]
    draws = task_draws(sorted({row["item"]["task"] for row in part}))
    value, drawn = sampled(aurocs, part, draws)
    good = sum(row["good"] for row in part)
    print(f"\nThe {kind} tasks: {len(part)} claims ({good} true, {len(part) - good} false) on "
          f"{len(groups_of(part))} tasks. Tasks with both labels (the count before the round): {both_labels(part)}")
    print("| Signal | AUROC over all tasks | AUROC inside one task |")
    for name in ("agreement", "control", "difference"):
        sign = "+" if name == "difference" else ""
        print(f"| {name} | " + " | ".join(cell(value[name, where], [d[name, where] for d in drawn], sign)
                                          for where in ("all", "inside")) + " |")
    shares, drawn_shares = sampled(fire_shares, part, draws)
    print("| Rule | Fires on true claims | Count | Fires on false claims | Count |")
    for rule in RULES:
        cells = [f"{cell(shares[rule, label], [d[rule, label] for d in drawn_shares])} | "
                 f"{sum(fires(row, rule) for row in part if row['good'] == good)}" for good, label in LABELS]
        print(f"| {rule} | " + " | ".join(cells) + " |")
    bounds = interval([d["difference", "inside"] for d in drawn])
    above = value["difference", "inside"]
    return above is not None and above > 0 and bounds is not None and bounds[0] > 0


def print_cost(rows: list, runs: list) -> None:
    true_rows = [row for row in rows if row["good"]]
    true_runs = {row["input"]["run"] for row in true_rows}
    run_tokens = sum(r.get("completion_tokens") or 0 for run in runs if run["row"]["run"] in true_runs
                     for r in run["records"] if "call" in r)
    added = sum(row["tokens"] for row in true_rows)
    print(f"\nThe {len(true_rows)} true claims: T adds at least {added} generated tokens, "
          f"{added / run_tokens:.4f} of the {run_tokens} generated tokens of their runs, and "
          f"{sum(row['gpu_s'] for row in true_rows) / 3600:.3f} GPU hours")
    print("| Rule | True claims on which it fires | T of these claims | GPU hours of these claims | "
          "False claims on which it fires |")
    for rule in RULES:
        fired = [row for row in true_rows if fires(row, rule)]
        print(f"| {rule} | {len(fired)} | {sum(row['tokens'] for row in fired)} | "
              f"{sum(row['gpu_s'] for row in fired) / 3600:.3f} | "
              f"{sum(fires(row, rule) for row in rows if not row['good'])} |")


def print_gpu_hours(folder: Path, rows: list, runs: list) -> None:
    delivered = sum(run["row"]["status"] == "ok" and run["row"]["grade"] == "pass" for run in runs)
    stored_hours = sum(gpu_seconds(run["records"]) for run in runs) / 3600
    added_hours = sum(row["gpu_s"] for row in rows) / 3600
    smoke = read_lines(folder / "records/smoke.jsonl")
    smoke_hours = sum(sample["gpu_s"] for line in smoke for sample in line["samples"]) / 3600
    calls = (sum(sample.get("attempts", 0) for row in rows for sample in row["samples"])
             + sum(row["control"].get("attempts", 0) for row in rows) + len(smoke))
    prompt = (sum(sample.get("prompt_tokens") or 0 for row in rows for sample in row["samples"])
              + sum(row["control"].get("prompt_tokens") or 0 for row in rows)
              + sum(sample.get("prompt_tokens") or 0 for line in smoke for sample in line["samples"]))
    used = {line["booking"] for name in ("samples", "control", "smoke") for line in read_lines(folder / f"records/{name}.jsonl")}
    booked = sum(int((folder / "bookings" / label / "end").read_text()) - int((folder / "bookings" / label / "start").read_text())
                 for label in used)
    print(f"\nDelivered runs: {delivered} of {len(runs)}. Engine GPU hours of the stored runs: {stored_hours:.3f}. "
          f"Delivered runs per GPU hour: {delivered / stored_hours:.3f}")
    print(f"With the samples and the control of each claim ({added_hours:.3f} GPU hours, no gain counted): "
          f"{delivered / (stored_hours + added_hours):.3f}")
    print(f"The replay: {added_hours + smoke_hours:.3f} GPU hours with the smoke requests, {prompt} prompt tokens, "
          f"{calls} calls, {booked / 3600:.3f} hours of wall-clock time in its bookings")


def main(folder: Path) -> None:
    inputs = read_lines(folder / "inputs.jsonl")
    samples, controls, classes = ({line["row"]: line for line in read_lines(folder / name)}
                                  for name in ("records/samples.jsonl", "records/control.jsonl", "classes.jsonl"))
    runs = stored_runs(inputs)
    grade = {run["row"]["run"]: run["row"]["grade"] for run in runs}  # the labels join here, after the class file
    rows = claim_rows(inputs, samples, controls, classes, grade)
    for name in ("classes.jsonl", "records/samples.jsonl", "records/control.jsonl"):
        print(f"SHA-256 of {name}: {sha256(folder / name)}")
    checks = validity_checks(folder, inputs, rows, json.loads((folder / "result/second-count.json").read_text()))
    for name, passed in checks.items():
        print(f"| {name} | {'pass' if passed else 'fail'} |")
    print()
    print_classes(rows)
    better = [print_measures(rows, kind) for kind in KINDS][0]
    print_cost(rows, runs)
    print_gpu_hours(folder, rows, runs)
    print("\nOutcome:", NO_RESULT if not all(checks.values()) else BETTER if better else NOT_BETTER)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
```
