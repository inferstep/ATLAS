#!/usr/bin/env python3
"""Measure the length of one first agent generation of the engine, with one request field changed at a time.

The reference is the engine body of the first agent call of S1 in the first booking of the slot measurement
(docs/reports/4.0/agent-slot-choice.md): the synthetic client request of commit 1a4b3b4a, plus the slot 0 that
the endpoint added. Each trial sends one body straight to the engine, so a repair of the endpoint cannot add calls.
A title request goes to slot 1 one second after the agent call, as in the first booking.

The engine must give a call without a client limit at most CEILING tokens (llama-server -n 4096).
The script stops after MAX_GENERATIONS agent generations or after STOP_STARTING_S seconds.
It writes one JSON row for each planned trial, also for a trial that failed or that the time limit skipped.
The rows hold numbers only. The text of each channel goes to --raw-dir, outside the repository.

  first_turn_length.py --self-check
  first_turn_length.py --engine URL --engine-log FILE --out ROWS.jsonl --raw-dir DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

from slot_choice import LOG_TIMING, TITLE_DELAY_S, agent_request, erase_slots, title_request

CEILING = 4096  # The default output limit of the booked engine, for a call that has no client limit.
MAX_GENERATIONS = 16
STOP_STARTING_S = 38 * 60  # No new trial after 38 minutes. One trial takes at most about 100 s.
CHAT_URL = "/v1/chat/completions"
# The random run identifier of the first booking is lost. These two stand in for it.
REFERENCE_RUN_ID = "0992a5e1"
CHANGED_RUN_ID = "0992b7c3"
# SHA-256 of the canonical JSON of reference_body(). The report registers it before the measurement.
REFERENCE_FINGERPRINT = "50cc5066b4933e36f77656ebaa4507bd9672d9ea6c7e30d89cd3141069d687c0"

# The feedback that commit 1a4b3b4a and the current code add for an empty reply, with the reasoning cleared.
EMPTY_REPAIR_FEEDBACK = (
    "Correct only the failed form. Preserve the other calls in order. Do not add a call, file or command."
    ' The failed reply follows.\n{"role":"assistant","content":null}\n'
    'Call 0, check empty, field "": reply has no visible text or tool call.'
)

# Phase A: the reference, then one changed field for each comparison, in this order.
PHASE_A = ["reference", "automatic-slot", "seed-2", "engine-temperature", "prompt-id", "client-limit-1024"]
# The changed top-level field of each comparison.
CHANGED_FIELD = {"automatic-slot": "id_slot", "seed-2": "seed", "engine-temperature": "temperature",
                 "prompt-id": "messages", "client-limit-1024": "max_completion_tokens"}
# Phase C: slot 0 and slot 1 without title traffic, then the same pair in reverse order.
PHASE_C = ["slot-0-no-title", "slot-1-no-title", "slot-1-no-title", "slot-0-no-title"]


def reference_body(run_id=REFERENCE_RUN_ID):
    """The engine body of the first agent call of S1: the client request of commit 1a4b3b4a and the slot of the endpoint."""
    body = agent_request(run_id, "A", 0)
    del body["max_completion_tokens"]  # The script of commit 1a4b3b4a sent no output limit.
    body.update(temperature=0, seed=1, id_slot=0)
    return body


def trial_body(name):
    body = reference_body()
    if name == "automatic-slot":
        del body["id_slot"]
    elif name == "seed-2":
        body["seed"] = 2
    elif name == "engine-temperature":
        del body["temperature"]
    elif name == "prompt-id":
        body = reference_body(CHANGED_RUN_ID)
    elif name == "client-limit-1024":
        body["max_completion_tokens"] = 1024
    elif name == "slot-1-no-title":
        body["id_slot"] = 1
    elif name not in ("reference", "slot-0-no-title"):
        raise ValueError(f"unknown trial {name}")
    return body


def repair_body():
    """The first repair call of the endpoint after a reply with no visible text and no tool call (form check "empty")."""
    body = reference_body()
    body["messages"] = body["messages"] + [{"role": "user", "content": EMPTY_REPAIR_FEEDBACK}]
    return body


def title_body():
    """The engine body of the title of S1: the client request of commit 1a4b3b4a, with the limit and slot of the endpoint."""
    body = title_request("A")
    body.update(temperature=0, seed=1, max_tokens=1024, id_slot=1)
    return body


def fingerprint(body):
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def cap(body):
    return body.get("max_completion_tokens", CEILING)


def repeat_period(text, tail=4096, max_period=1365):
    """The smallest period of the last `tail` characters when they hold at least three copies of one block, else None."""
    end = text[-tail:]
    if len(end) < tail:
        return None
    for period in range(1, max_period + 1):
        if end[period:] == end[:-period]:
            return period
    return None


def outcome(row):
    """Natural stop or cutoff, and the channels whose end repeats. A failed or skipped trial has no outcome."""
    if row["status"] != "ok":
        return None
    stop = "cutoff" if row["finish_reason"] == "length" else "natural"
    repeating = tuple(channel for channel in ("reasoning", "content", "tool") if row[f"{channel}_period"])
    return stop, repeating


def discriminates(reference, variant):
    """True when the two rows differ in stop or repetition. A cutoff at a lower client limit explains only a shorter reply."""
    if outcome(reference) is None or outcome(variant) is None or outcome(reference) == outcome(variant):
        return False
    lower_cap_cut = variant["finish_reason"] == "length" and variant["cap"] < reference["cap"]
    return not lower_cap_cut


def later_trials(phase_a_rows):
    """Phase B repeats each discriminating pair in reverse order. Phase C runs when the reference reached the ceiling."""
    reference = phase_a_rows[0]
    trials = []
    for row in phase_a_rows[1:]:
        if discriminates(reference, row):
            trials += [("B", row["trial"], True), ("B", "reference", True)]
    reference_outcome = outcome(reference)
    if reference_outcome is not None and reference_outcome[0] == "cutoff":
        trials += [("C", name, False) for name in PHASE_C]
    return trials[:MAX_GENERATIONS - len(PHASE_A)]


def run_plan(run_one, clock):
    """Run phase A, then the later trials. `run_one(phase, name, with_title)` returns one row."""
    started = clock()
    rows = []

    def run_all(trials):
        for phase, name, with_title in trials:
            if clock() - started > STOP_STARTING_S:
                row = {"status": "skipped: time limit"}
            else:
                try:
                    row = run_one(phase, name, with_title)
                except Exception as error:  # The row keeps the failure; the next trial still runs.
                    row = {"status": f"failed: {type(error).__name__}: {error}"}
            rows.append({"number": len(rows) + 1, "phase": phase, "trial": name, "title": with_title,
                         "cap": cap(trial_body(name)), **row})

    run_all([("A", name, True) for name in PHASE_A])
    run_all(later_trials(rows))
    return rows


def post(url, body, timeout=600):
    with urlopen(Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}),
                 timeout=timeout) as response:
        return response.read()


def read_stream(reply):
    """The text of each channel, the finish reason and the timings of one streamed engine reply."""
    channels = {"reasoning": "", "content": "", "tool": ""}
    finish, timings, calls = None, {}, set()
    for line in reply.decode("utf-8", "replace").splitlines():
        if not line.startswith("data: {"):
            continue
        frame = json.loads(line[len("data: "):])
        timings = frame.get("timings", timings)
        for choice in frame.get("choices", []):
            delta = choice.get("delta", {})
            channels["reasoning"] += delta.get("reasoning_content") or ""
            channels["content"] += delta.get("content") or ""
            for call in delta.get("tool_calls") or []:
                calls.add(call.get("index", 0))
                function = call.get("function", {})
                channels["tool"] += (function.get("name") or "") + (function.get("arguments") or "")
            finish = choice.get("finish_reason") or finish
    return channels, finish, timings, len(calls)


def token_count(engine, text):
    """About the generated tokens of one channel: the engine tokenizes the channel text again."""
    if not text:
        return 0
    return len(json.loads(post(engine + "/tokenize", {"content": text, "add_special": False}))["tokens"])


class Trial:
    """One agent generation, and the title request beside it when the trial has one."""

    def __init__(self, engine, raw_dir):
        self.engine, self.raw_dir, self.number = engine, raw_dir, 0

    def __call__(self, phase, name, with_title):
        self.number += 1
        erase_slots(self.engine)  # The same initial cache state for each trial.
        body = trial_body(name)
        started = time.monotonic()
        agent, title = {}, {}

        def send(target, request):
            target["start_s"] = round(time.monotonic() - started, 3)
            target["reply"] = post(self.engine + CHAT_URL, request)
            target["end_s"] = round(time.monotonic() - started, 3)

        thread = threading.Thread(target=send, args=(agent, body))
        thread.start()
        try:
            if with_title:
                time.sleep(TITLE_DELAY_S)
                send(title, title_body())
        finally:
            thread.join()  # The next trial erases the slots, so this generation must end first.
        if "reply" not in agent:
            raise RuntimeError("the agent call got no reply")
        return self.row(phase, name, body, agent, title)

    def row(self, phase, name, body, agent, title):
        channels, finish, timings, calls = read_stream(agent["reply"])
        raw = self.raw_dir / f"{self.number:02d}-{phase}-{name}.json"
        raw.write_text(json.dumps(channels, ensure_ascii=False), encoding="utf-8")
        row = {"status": "ok", "fingerprint": fingerprint(body), "requested_slot": body.get("id_slot"),
               "start_s": agent["start_s"], "end_s": agent["end_s"],
               "wall_ms": round((agent["end_s"] - agent["start_s"]) * 1000),
               "finish_reason": finish, "tool_calls": calls}
        for key in ("cache_n", "prompt_n", "prompt_ms", "predicted_n", "predicted_ms"):
            row[key] = timings.get(key)
        for channel, text in channels.items():
            row[f"{channel}_chars"] = len(text)
            row[f"{channel}_tokens"] = token_count(self.engine, text)
            row[f"{channel}_period"] = repeat_period(text)
        if title:
            _, _, title_timings, _ = read_stream(title["reply"])
            row.update(title_start_s=title["start_s"], title_end_s=title["end_s"],
                       title_cache_n=title_timings.get("cache_n"), title_prompt_n=title_timings.get("prompt_n"),
                       title_prompt_ms=title_timings.get("prompt_ms"), title_predicted_n=title_timings.get("predicted_n"),
                       title_overlap_s=round(max(0.0, min(title["end_s"], agent["end_s"]) - title["start_s"]), 3))
        return row


def add_slots(rows, log_text):
    """The actual slot of each call, from the engine log line with its prompt time and prompt tokens."""
    found = {}
    for slot, prompt_ms, prompt_n in LOG_TIMING.findall(log_text):
        found.setdefault((int(prompt_n), prompt_ms), set()).add(int(slot))
    for row in rows:
        for prefix in ("", "title_"):
            if row.get(f"{prefix}prompt_ms") is not None:
                slots = found.get((row[f"{prefix}prompt_n"], f"{row[f'{prefix}prompt_ms']:.2f}"), set())
                row[f"{prefix}slot"] = next(iter(slots)) if len(slots) == 1 else None


def prompt_tokens(engine, body):
    """The prompt tokens of a body, after the chat template of the engine. No generation."""
    prompt = json.loads(post(engine + "/apply-template", {"messages": body["messages"], "tools": body["tools"]}))["prompt"]
    return len(json.loads(post(engine + "/tokenize", {"content": prompt, "add_special": True}))["tokens"])


def check_engine(engine):
    """The engine must have two slots and the ceiling as its default output limit."""
    with urlopen(engine + "/props", timeout=30) as response:
        props = json.loads(response.read())
    n_predict = props["default_generation_settings"]["params"]["n_predict"]
    if props["total_slots"] != 2 or n_predict != CEILING:
        raise SystemExit(f"the engine has {props['total_slots']} slots and n_predict {n_predict}; it needs 2 and {CEILING}")
    return props


def self_check():
    """Check the request fields, the bounds and the row accounting without an engine."""
    reference = reference_body()
    assert fingerprint(reference) == REFERENCE_FINGERPRINT, fingerprint(reference)
    assert "max_tokens" not in reference
    assert "max_completion_tokens" not in reference
    assert (reference["temperature"], reference["seed"], reference["id_slot"]) == (0, 1, 0)
    for name, field in CHANGED_FIELD.items():
        body = trial_body(name)
        changed = {key for key in reference.keys() | body.keys() if reference.get(key) != body.get(key)}
        assert changed == {field}, (name, changed)
    changed_messages = [i for i, message in enumerate(trial_body("prompt-id")["messages"]) if message != reference["messages"][i]]
    assert changed_messages == [0]
    assert trial_body("prompt-id")["messages"][0]["content"].replace(CHANGED_RUN_ID, REFERENCE_RUN_ID) == reference["messages"][0]["content"]
    assert {key for key in reference if trial_body("slot-1-no-title").get(key) != reference[key]} == {"id_slot"}
    assert repair_body()["messages"][:2] == reference["messages"]
    assert '"content":null' in repair_body()["messages"][2]["content"]
    assert title_body()["id_slot"] == 1
    assert title_body()["max_tokens"] == 1024

    assert repeat_period("abc" * 2000) == 3
    assert repeat_period("".join(chr(65 + i % 26) + str(i) for i in range(3000))) is None
    assert repeat_period("ab" * 100) is None  # Too short for a label.

    def fake_row(stop, period=None):
        return {"status": "ok", "finish_reason": stop, "reasoning_period": period, "content_period": None, "tool_period": None}

    # Each comparison discriminates. Phase B repeats the four pairs that have rows, and the bound cuts phase C.
    results = {name: fake_row("stop") for name in PHASE_A}
    results["reference"] = fake_row("length", 7)
    calls = []

    def run_one(phase, name, with_title):
        calls.append((phase, name, with_title))
        if len(calls) == 3:
            raise RuntimeError("engine gone")
        return results[name]

    rows = run_plan(run_one, clock=lambda: 0.0)
    assert len(rows) == MAX_GENERATIONS == len(calls)
    assert rows[2]["status"].startswith("failed: RuntimeError")
    assert [row["trial"] for row in rows[6:8]] == ["automatic-slot", "reference"]  # The failed seed-2 trial gives no pair.
    assert [row["phase"] for row in rows].count("C") == MAX_GENERATIONS - 6 - 8
    assert rows[5]["cap"] == 1024
    assert rows[0]["cap"] == CEILING

    # A cutoff at the lower client limit does not discriminate. A natural reference gives no phase C.
    results = {name: fake_row("stop") for name in PHASE_A}
    results["client-limit-1024"] = fake_row("length")
    rows = run_plan(lambda phase, name, with_title: results[name], clock=lambda: 0.0)
    assert [row["trial"] for row in rows] == PHASE_A

    # After the time limit, each planned trial still has a row.
    times = iter([0.0, 0.0, 0.0, STOP_STARTING_S + 1] + [STOP_STARTING_S + 1] * 20)
    rows = run_plan(lambda phase, name, with_title: results[name], clock=lambda: next(times))
    assert [row["status"] for row in rows] == ["ok", "ok"] + ["skipped: time limit"] * 4
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-check", action="store_true", help="check the request fields and bounds without an engine")
    parser.add_argument("--engine", help="URL of the engine, with two slots and no key")
    parser.add_argument("--engine-log", type=Path, help="file that follows the log of the engine")
    parser.add_argument("--out", type=Path, help="JSON Lines file for the rows")
    parser.add_argument("--raw-dir", type=Path, help="folder for the text of each channel, outside the repository")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if not (args.engine and args.engine_log and args.out and args.raw_dir):
        parser.error("--engine, --engine-log, --out and --raw-dir are required")
    engine = args.engine.rstrip("/")
    check_engine(engine)
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    # The first booking logged 4,352 prompt tokens for the first call and 4,413 for each repair call.
    repair_prompt = {"trial": "repair-prompt", "status": "ok", "reference_prompt_tokens": prompt_tokens(engine, reference_body()),
                     "repair_prompt_tokens": prompt_tokens(engine, repair_body())}
    rows = run_plan(Trial(engine, args.raw_dir), clock=time.monotonic)
    time.sleep(1)  # The file of the engine log can be behind the engine.
    add_slots(rows, args.engine_log.read_text(encoding="utf-8", errors="replace"))
    with args.out.open("w", encoding="utf-8") as out:
        for row in [repair_prompt] + rows:
            out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
