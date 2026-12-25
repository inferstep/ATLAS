#!/usr/bin/env python3
"""Measure the saved start of an engine slot on an engine, with no endpoint.

Part 1 is the text that the engine makes from the system message and the tool definitions of a request.
A saved start is a file with the state of a slot directly after the evaluation of Part 1.
The parts of the script give the rows of the report docs/reports/4.0/saved-start-repair.md:

  cause   the replies of one request after different paths to the same prompt
  state   if a save directly after a restore gives the same bytes again
  times   the time to save and to restore each form of the file
  score   complete sessions with and without a saved start
  replay  the replies to stored first requests of the client, as counts only
  lines   the lines of the report, from the rows of "score" and "replay"

All prompt text of "cause", "state", "times" and "score" comes from tracked files of this repository.
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import sys
import time
from math import comb
from pathlib import Path
from statistics import median
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment_e1 import valid_call

REPO = Path(__file__).resolve().parents[2]
TOOLS = json.loads((REPO / "tests/conformance/opencode/2.2.7-live-read-result.json").read_text(encoding="utf-8"))["tools"]
# The length of a system text of the client with its project rules is about 8,500 characters.
SYSTEM = {"role": "system", "content": (REPO / ".github/CONTRIBUTING.md").read_text(encoding="utf-8")[:8500]}
CAUSE_GUIDES = ["TROUBLESHOOTING.md", "SETUP.md", "OPERATIONS.md", "SUPPORT_MATRIX.md"]
SCORE_GUIDE = "CONFIGURATION.md"  # The scored run uses a text that the search for the cause does not use.
CHAT_PATH = "/v1/chat/completions"

# The paths to the state of the slot directly before a request.
ERASED, ALONE, HELD, RESTORED = "erased slot", "Part 1 alone", "slot holds Part 1", "restored slot"
# The engine writes its context checkpoints after the state of the slot. They start with these 8 bytes.
CHECKPOINTS_START = b"SCKP\x01\x00\x00\x00"

MINIMUM_GAIN_MS = 1000
MAXIMUM_SHARE_ABOVE_NORMAL = 0.10
SIGN_TEST_LEVEL = 0.10
SAVED_FILES = 2  # The number of files that the endpoint keeps at one time.
MAXIMUM_BYTES_OF_ALL_FILES = 1 << 30
MINIMUM_AVAILABLE_MIB = 2048
QUIET_CPU_PERCENT = 40
QUIET_DISK_MB_PER_S = 20


def first_request(user_text, system=SYSTEM, tools=TOOLS):
    return {"messages": [system, {"role": "user", "content": user_text}], "tools": tools}


def guide_text(name, start=0):
    text = (REPO / "docs/guides" / name).read_text(encoding="utf-8")[start:start + 1500]
    return "Write a short list of the steps of this guide.\n" + text


class Engine:
    def __init__(self, url, pid, slot_folder):
        self.url, self.pid, self.slot_folder = url.rstrip("/"), pid, slot_folder

    def send(self, path, body):
        request = Request(self.url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        return urlopen(request, timeout=900)

    def post(self, path, body):
        """Send one request. Return the reply and the wall time in milliseconds."""
        started = time.monotonic()
        with self.send(path, body) as response:
            reply = json.load(response)
        return reply, milliseconds_since(started)

    def tokens(self, text):
        return self.post("/tokenize", {"content": text, "add_special": True, "parse_special": True})[0]["tokens"]

    def erase(self, slot):
        self.post(f"/slots/{slot}?action=erase", {})

    def save(self, slot, name):
        return self.post(f"/slots/{slot}?action=save", {"filename": name})[1]

    def restore(self, slot, name):
        return self.post(f"/slots/{slot}?action=restore", {"filename": name})[1]

    def evaluate(self, slot, prompt):
        """Evaluate a prompt with no output tokens. Return the wall time in milliseconds."""
        return self.post("/completion", {"prompt": prompt, "n_predict": 0, "id_slot": slot, "cache_prompt": True})[1]

    def reply(self, slot, request, max_tokens):
        """Send a request with temperature 0 and one seed. Return the choice and the number of reused tokens."""
        body = {**request, "id_slot": slot, "max_tokens": max_tokens, "temperature": 0, "seed": 1, "logprobs": True}
        reply, _ = self.post(CHAT_PATH, body)
        return reply["choices"][0], reply["timings"]["cache_n"]

    def first_token(self, slot, request):
        """Send a request as a stream. Return the time to the first token and the number of reused tokens."""
        body = {**request, "id_slot": slot, "max_tokens": 8, "temperature": 0, "seed": 1,
                "stream": True, "timings_per_token": True}
        first_token_ms, timings = None, {}
        started = time.monotonic()
        with self.send(CHAT_PATH, body) as response:
            for line in response:
                if not line.startswith(b"data: {"):
                    continue
                timings = json.loads(line[len(b"data: "):]).get("timings", timings)
                if first_token_ms is None and timings.get("predicted_n", 0) > 0:
                    first_token_ms = milliseconds_since(started)
        return first_token_ms, timings["cache_n"]


def milliseconds_since(started):
    return round((time.monotonic() - started) * 1000, 1)


def part_1(engine, request):
    """The text and the tokens of Part 1. Stop when they are not the start of the complete prompt."""
    alone = {"messages": request["messages"][:1], "tools": request["tools"], "add_generation_prompt": False}
    text = engine.post("/apply-template", alone)[0]["prompt"]
    complete = engine.post("/apply-template", request)[0]["prompt"]
    tokens = engine.tokens(text)
    if not complete.startswith(text) or engine.tokens(complete)[:len(tokens)] != tokens:
        raise SystemExit("Part 1 is not the start of the complete prompt")
    return text, len(tokens)


def remove_checkpoints(file):
    """Cut the file where the checkpoints of the engine start. The engine loads the state before them."""
    place, end_of_last = 0, b""
    with file.open("rb") as state:
        while chunk := state.read(1 << 24):
            found = (end_of_last + chunk).find(CHECKPOINTS_START)
            if found >= 0:
                os.truncate(file, place - len(end_of_last) + found)
                return
            place += len(chunk)
            end_of_last = chunk[-len(CHECKPOINTS_START) + 1:]


# The load of the server


def counters(pid):
    """The work of the server since its start: all CPU ticks, the CPU ticks and the disk bytes of other programs."""
    ticks = [int(value) for value in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    idle = ticks[3] + ticks[4]
    engine_times = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    own_ticks = int(engine_times[11]) + int(engine_times[12]) + sum(os.times()[:2]) * os.sysconf("SC_CLK_TCK")
    engine_io = dict(line.split(": ") for line in Path(f"/proc/{pid}/io").read_text().splitlines())
    disks = [line.split() for line in Path("/proc/diskstats").read_text().splitlines()]
    sectors = sum(int(disk[5]) + int(disk[9]) for disk in disks if Path(f"/sys/block/{disk[2]}/device").exists())
    own_bytes = int(engine_io["read_bytes"]) + int(engine_io["write_bytes"])
    return sum(ticks), sum(ticks) - idle - own_ticks, sectors * 512 - own_bytes


def with_load(engine, work):
    """Do the work that gives a row. Add the load of the server by other programs during this work."""
    started, (ticks, other_ticks, other_bytes) = time.monotonic(), counters(engine.pid)
    row = work()
    seconds, (ticks_after, other_after, bytes_after) = time.monotonic() - started, counters(engine.pid)
    memory = dict(line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())
    row["other_cpu_percent"] = round(max(0, other_after - other_ticks) / max(1, ticks_after - ticks) * 100, 1)
    row["other_disk_mb_per_s"] = round(max(0, bytes_after - other_bytes) / seconds / 1e6, 1)
    row["available_mib"] = int(memory["MemAvailable"].split()[0]) // 1024
    return row


# The parts of the script


def prepare_slot(engine, slot, path, prompt, session_before, file):
    """Bring the slot to the state that the path has directly before the request."""
    engine.erase(slot)
    if path == ALONE:
        engine.evaluate(slot, prompt)
    if path == HELD:
        engine.reply(slot, session_before, 64)
    if path == RESTORED:
        engine.restore(slot, file)


def cause(engine, args):
    """One request on each path. A second row of a path shows if the path itself always gives the same reply."""
    system, tools = SYSTEM, TOOLS
    if args.short:  # Part 1 is then shorter than the sliding window of the attention.
        system, tools = {"role": "system", "content": SYSTEM["content"][:2000]}, TOOLS[:1]
    requests = [first_request(guide_text(name), system, tools) for name in CAUSE_GUIDES]
    prompt, count = part_1(engine, requests[0])
    engine.erase(0)
    engine.evaluate(0, prompt)
    complete, cut = "complete.bin", "cut.bin"
    engine.save(0, complete)
    engine.save(0, cut)
    remove_checkpoints(engine.slot_folder / cut)

    paths = [(ERASED, None), (ERASED, None), (ALONE, None), (HELD, None), (RESTORED, complete),
             (RESTORED, complete), (RESTORED, cut)]
    for text, request in enumerate(requests):
        for slot in (0, 1):
            for path, file in paths:
                prepare_slot(engine, slot, path, prompt, requests[text - 1], file)
                choice, reused = engine.reply(slot, request, 128)
                content = choice["logprobs"]["content"]
                yield {"text": text, "slot": slot, "path": path, "file": file, "part_1_tokens": count, "reused": reused,
                       "tokens": [token["id"] for token in content], "logprobs": [round(token["logprob"], 6) for token in content]}


def state(engine, args):
    """Save Part 1, restore the file to the same slot and save it again. The same bytes show an exact copy."""
    prompt, _ = part_1(engine, first_request(guide_text(CAUSE_GUIDES[0])))
    first, second = engine.slot_folder / "first.bin", engine.slot_folder / "second.bin"
    engine.erase(0)
    engine.evaluate(0, prompt)
    engine.save(0, first.name)
    engine.erase(0)
    engine.restore(0, first.name)
    engine.save(0, second.name)
    yield {"file_bytes": first.stat().st_size, "same_bytes": filecmp.cmp(first, second, shallow=False)}


def compare(row, other):
    """The place of the first different token, and the largest difference of a log probability before it."""
    pairs = list(zip(row["tokens"], other["tokens"]))
    place = next((number for number, (one, two) in enumerate(pairs) if one != two), len(pairs))
    same = place == len(row["tokens"]) == len(other["tokens"])
    differences = [abs(one - two) for one, two in zip(row["logprobs"][:place], other["logprobs"][:place])]
    return {"first_different_token": None if same else place, "largest_difference": round(max(differences, default=0), 6)}


def times(engine, args):
    """Save and restore each form of the file. The form on disk is not in the memory of the computer before a restore."""
    request = first_request(guide_text(CAUSE_GUIDES[0]))
    prompt, _ = part_1(engine, request)
    on_disk = engine.slot_folder / "disk.bin"
    on_disk.symlink_to(args.disk_folder / on_disk.name)  # The engine opens files only in its slot folder.

    def one_form(name, checkpoints):
        file = engine.slot_folder / name
        file.resolve().unlink(missing_ok=True)
        engine.erase(0)
        engine.evaluate(0, prompt)
        started = time.monotonic()
        engine.save(0, name)
        if not checkpoints:
            remove_checkpoints(file)
        save_ms = milliseconds_since(started)
        if name == on_disk.name:
            with file.open("rb") as state:
                os.fsync(state.fileno())
                os.posix_fadvise(state.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        engine.erase(0)
        restore_ms = engine.restore(0, name)
        first_token_ms, reused = engine.first_token(0, request)
        return {"file": name, "checkpoints": checkpoints, "file_bytes": file.stat().st_size, "save_ms": save_ms,
                "restore_ms": restore_ms, "first_token_ms": first_token_ms, "reused": reused}

    for _ in range(args.rounds):
        for name in (on_disk.name, "memory.bin"):
            for checkpoints in (True, False):
                yield with_load(engine, lambda: one_form(name, checkpoints))


def score(engine, args):
    """Sessions of three requests, with a user text that no other round has."""
    for number in range(args.rounds):
        request = first_request(guide_text(SCORE_GUIDE, start=1500 * number))
        prompt, count = part_1(engine, request)
        file, slot = "score.bin", number % 2

        def next_requests():
            """The second and the third request of the session. Return their reused tokens."""
            messages, reused = request["messages"], []
            for place in (1, 2):
                messages = [*messages, {"role": "assistant", "content": "The list has three steps."},
                            {"role": "user", "content": guide_text(SCORE_GUIDE, start=1500 * (number + place * args.rounds))}]
                reused.append(engine.first_token(slot, {**request, "messages": messages})[1])
            return reused

        def erased_session():
            engine.erase(slot)
            first_token_ms, reused = engine.first_token(slot, request)
            return {"form": "erased", "total_ms": first_token_ms, "reused": [reused, *next_requests()]}

        def file_making_session():
            """Evaluate Part 1, make the file and restore it, so that this session starts from the state of the file."""
            engine.erase(slot)
            started = time.monotonic()
            engine.evaluate(slot, prompt)
            engine.save(slot, file)
            remove_checkpoints(engine.slot_folder / file)
            engine.erase(slot)
            engine.restore(slot, file)
            before_request_ms = milliseconds_since(started)
            first_token_ms, reused = engine.first_token(slot, request)
            return {"form": "maker", "total_ms": round(before_request_ms + first_token_ms, 1), "reused": [reused],
                    "file_bytes": (engine.slot_folder / file).stat().st_size}

        def later_session():
            engine.erase(slot)
            restore_ms = engine.restore(slot, file)
            first_token_ms, reused = engine.first_token(slot, request)
            return {"form": "saved", "restore_ms": restore_ms, "total_ms": round(restore_ms + first_token_ms, 1),
                    "reused": [reused, *next_requests()]}

        # The erased session is first in one half of the rounds, and last in the other half.
        sessions = [erased_session, file_making_session, later_session]
        if number // 2 % 2:
            sessions = [file_making_session, later_session, erased_session]
        for session in sessions:
            yield {"round": number, "slot": slot, "part_1_tokens": count, **with_load(engine, session)}


def is_good(choice, tools):
    """The reply ends normally and has a tool call, and each tool call parses and matches its schema."""
    schemas = {tool["function"]["name"]: tool["function"]["parameters"] for tool in tools}
    calls = choice["message"].get("tool_calls") or []
    return choice["finish_reason"] in ("stop", "tool_calls") and bool(calls) and all(valid_call(call, schemas) for call in calls)


def replay(engine, args):
    """Replay stored first requests on three paths. The rows have no text of a request or of a reply."""
    requests = [json.loads(line) for line in args.requests.read_text(encoding="utf-8").splitlines()]
    requests = [{"messages": request["messages"], "tools": request["tools"]} for request in requests]
    file = "replay.bin"
    saved_prompt = None
    for number, request in enumerate(requests):
        slot, choices = number % 2, {}
        prompt, count = part_1(engine, request)
        if prompt != saved_prompt:
            engine.erase(slot)
            engine.evaluate(slot, prompt)
            engine.save(slot, file)
            remove_checkpoints(engine.slot_folder / file)
            saved_prompt = prompt
        # The session before has the same Part 1 and the user text of another request.
        session_before = {**request, "messages": [request["messages"][0], requests[number - 1]["messages"][1]]}
        for path in (ERASED, HELD, RESTORED):
            prepare_slot(engine, slot, path, prompt, session_before, file)
            choice, reused = engine.reply(slot, request, 4096)
            content = choice["logprobs"]["content"]
            choices[path] = {"tokens": [token["id"] for token in content], "logprobs": [token["logprob"] for token in content]}
            yield {"request": number, "path": path, "part_1_tokens": count, "reused": reused, "finish": choice["finish_reason"],
                   "output_tokens": len(content), "good": is_good(choice, request["tools"]),
                   **compare(choices[path], choices[ERASED])}


# The lines of the report


def not_fewer_good(replies):
    """The paired one-sided sign test: the restored slot does not have significantly fewer good replies than the erased slot."""
    good = {path: {row["request"] for row in replies if row["path"] == path and row["good"]} for path in (ERASED, RESTORED)}
    lost, won = len(good[ERASED] - good[RESTORED]), len(good[RESTORED] - good[ERASED])
    chance = sum(comb(lost + won, count) for count in range(lost, lost + won + 1)) / 2 ** (lost + won)
    return chance > SIGN_TEST_LEVEL


def lines(sessions, replies):
    """The lines (a) to (e) of the report, and "quiet": the load of the server makes no row invalid."""
    of = {form: [row for row in sessions if row["form"] == form] for form in ("erased", "maker", "saved")}
    totals = {form: [row["total_ms"] for row in rows] for form, rows in of.items()}
    erased = {row["round"]: row for row in of["erased"]}
    gain_ms = median(totals["erased"]) - median(totals["saved"])
    changed = {path: [row["first_different_token"] is not None for row in replies if row["path"] == path] for path in (HELD, RESTORED)}
    share = {path: sum(values) / len(values) for path, values in changed.items()}
    return {
        "a": all(row["reused"][0] >= row["part_1_tokens"] for row in of["maker"] + of["saved"])
             and all(row["reused"][place] >= erased[row["round"]]["reused"][place] for row in of["saved"] for place in (1, 2)),
        "b": gain_ms >= MINIMUM_GAIN_MS and max(totals["saved"]) < min(totals["erased"]),
        "c": share[RESTORED] == 0 or (share[HELD] > 0 and share[RESTORED] - share[HELD] <= MAXIMUM_SHARE_ABOVE_NORMAL
                                      and not_fewer_good(replies)),
        "d": median(row["total_ms"] - erased[row["round"]]["total_ms"] for row in of["maker"]) <= gain_ms,
        "e": SAVED_FILES * max(row["file_bytes"] for row in of["maker"]) <= MAXIMUM_BYTES_OF_ALL_FILES
             and min(row["available_mib"] for row in sessions) >= MINIMUM_AVAILABLE_MIB,
        "quiet": all(row["other_cpu_percent"] <= QUIET_CPU_PERCENT and row["other_disk_mb_per_s"] <= QUIET_DISK_MB_PER_S
                     for row in sessions),
    }


def read_rows(file):
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="part", required=True)
    parts = {"cause": cause, "state": state, "times": times, "score": score, "replay": replay}
    for name in parts:
        command = commands.add_parser(name)
        command.add_argument("--engine", required=True, help="URL of an engine with two slots and no key")
        command.add_argument("--engine-pid", required=True, type=int, help="process of the engine, for its CPU time and its disk bytes")
        command.add_argument("--slot-folder", required=True, type=Path, help="the folder of --slot-save-path, in memory")
        command.add_argument("--out", required=True, type=Path, help="JSON Lines file for the rows")
    commands.choices["cause"].add_argument("--short", action="store_true", help="use a Part 1 that is shorter than the sliding window")
    commands.choices["times"].add_argument("--disk-folder", required=True, type=Path,
                                           help="a folder on the disk, with the same path for the engine")
    commands.choices["times"].add_argument("--rounds", type=int, default=6)
    commands.choices["score"].add_argument("--rounds", type=int, default=9)
    commands.choices["replay"].add_argument("--requests", required=True, type=Path, help="JSON Lines file with one first request in each line")
    command = commands.add_parser("lines")
    command.add_argument("sessions", type=Path, help="the rows of score")
    command.add_argument("replies", type=Path, help="the rows of replay")
    args = parser.parse_args()

    if args.part == "lines":
        print(json.dumps(lines(read_rows(args.sessions), read_rows(args.replies))))
        return
    engine = Engine(args.engine, args.engine_pid, args.slot_folder)
    with args.out.open("w", encoding="utf-8") as out:
        for row in parts[args.part](engine, args):
            out.write(json.dumps(row) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
