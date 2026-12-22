#!/usr/bin/env python3
"""Measure the saved start of an engine slot on an engine, with no endpoint.

Part 1 is the text that the engine makes from the system message and the tool definitions of a request.
A saved start is a file with the state of a slot directly after the evaluation of Part 1.
The script compares the first request of a new session with and without a saved start.
It writes one JSON row for each request and one for each save, and prints the lines of the report
docs/reports/4.0/saved-start.md. All prompt text comes from tracked files of this repository.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from statistics import median
from urllib.request import Request, urlopen

REPO = Path(__file__).resolve().parents[2]
TOOLS = json.loads((REPO / "tests/conformance/opencode/2.2.7-live-read-result.json").read_text(encoding="utf-8"))["tools"]
# The length of a system text of the client with its project rules is about 8,500 characters.
SYSTEM = {"role": "system", "content": (REPO / ".github/CONTRIBUTING.md").read_text(encoding="utf-8")[:8500]}
USER_TEXTS = ["Name the three most common problems of this guide.\n"
              + (REPO / "docs/guides/TROUBLESHOOTING.md").read_text(encoding="utf-8")[:1500],
              "Write a short list of the steps of this guide.\n"
              + (REPO / "docs/guides/SETUP.md").read_text(encoding="utf-8")[:1500]]
CHAT_PATH = "/v1/chat/completions"
FILE_NAME = "saved-start-measurement.bin"
FRESH, DISK, MEMORY, PART_1 = "fresh", "saved start, file on disk", "saved start, file in memory", "first part alone"
HELD, HELD_RESTORE = "slot holds Part 1, no restore", "slot holds Part 1, restore"
FORMS = [FRESH, DISK, MEMORY, PART_1, HELD, HELD_RESTORE]
RESTORED = (DISK, MEMORY, HELD_RESTORE)
COMPARED = (DISK, MEMORY, PART_1)  # The forms of line (c).
COMPARED_TOKENS = 32
MINIMUM_GAIN_MS = 1000


def chat_request(text, slot):
    return {"messages": [SYSTEM, {"role": "user", "content": USER_TEXTS[text]}], "tools": TOOLS,
            "id_slot": slot, "max_tokens": COMPARED_TOKENS, "temperature": 0, "seed": 1}


class Engine:
    def __init__(self, url, pid, slot_folder):
        self.url, self.pid, self.file = url.rstrip("/"), pid, slot_folder / FILE_NAME

    def post(self, path, body):
        """Send one request. Return the reply and the wall time in milliseconds."""
        started = time.monotonic()
        request = Request(self.url + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=600) as response:
            reply = json.load(response)
        return reply, round((time.monotonic() - started) * 1000, 1)

    def tokens(self, text):
        return self.post("/tokenize", {"content": text, "add_special": True, "parse_special": True})[0]["tokens"]

    def slot(self, slot, action):
        body = {} if action == "erase" else {"filename": FILE_NAME}
        return self.post(f"/slots/{slot}?action={action}", body)

    def evaluate(self, slot, prompt):
        """Evaluate a prompt with no output tokens. Return the wall time in milliseconds."""
        return self.post("/completion", {"prompt": prompt, "n_predict": 0, "id_slot": slot, "cache_prompt": True})[1]

    def first_request(self, slot, text):
        """Send the first request of a session as a stream. Return the time to the first token and the token counts."""
        body = {**chat_request(text, slot), "stream": True, "timings_per_token": True}
        request = Request(self.url + CHAT_PATH, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        first_token_ms, timings = None, {}
        started = time.monotonic()
        with urlopen(request, timeout=600) as response:
            for line in response:
                if not line.startswith(b"data: {"):
                    continue
                timings = json.loads(line[len(b"data: "):]).get("timings", timings)
                if first_token_ms is None and timings.get("predicted_n", 0) > 0:
                    first_token_ms = round((time.monotonic() - started) * 1000, 1)
        return {"first_token_ms": first_token_ms, "reused": timings["cache_n"], "evaluated": timings["prompt_n"]}

    def first_tokens(self, slot, text):
        """Send the first request of a session again. The engine gives its tokens only in a reply that is no stream."""
        reply, _ = self.post(CHAT_PATH, {**chat_request(text, slot), "logprobs": True})
        return {"tokens": [token["id"] for token in reply["choices"][0]["logprobs"]["content"]],
                "reused_again": reply["timings"]["cache_n"]}

    def bytes_from_disk(self):
        """The bytes that the engine process read from the storage since its start."""
        for line in Path(f"/proc/{self.pid}/io").read_text().splitlines():
            if line.startswith("read_bytes:"):
                return int(line.split()[1])
        raise ValueError("the kernel gives no read_bytes for the engine")

    def pages_in_memory(self):
        output = subprocess.run(["fincore", "--noheadings", "--output", "PAGES", str(self.file)],
                                check=True, capture_output=True, text=True).stdout
        return int(output)

    def move_file_to_disk(self):
        """Write the file to the disk and remove it from the page cache."""
        with self.file.open("rb") as file:
            os.fsync(file.fileno())
            os.posix_fadvise(file.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)

    def move_file_to_memory(self):
        with self.file.open("rb") as file:
            while file.read(1 << 24):
                pass


def part_1(engine):
    """The text and the tokens of Part 1. Stop when they are not the start of the complete prompt of each request."""
    text = engine.post("/apply-template", {"messages": [SYSTEM], "tools": TOOLS, "add_generation_prompt": False})[0]["prompt"]
    tokens = engine.tokens(text)
    for number in range(len(USER_TEXTS)):
        complete = engine.post("/apply-template", chat_request(number, 0))[0]["prompt"]
        if not complete.startswith(text) or engine.tokens(complete)[:len(tokens)] != tokens:
            raise SystemExit("Part 1 is not the start of the complete prompt")
    return text, len(tokens)


def save(engine, prompt):
    """Make the saved start again from an erased slot 0. A new save replaces the file."""
    engine.slot(0, "erase")
    evaluation_ms = engine.evaluate(0, prompt)
    reply, save_ms = engine.slot(0, "save")
    return {"form": "save", "slot": 0, "evaluation_ms": evaluation_ms, "save_ms": save_ms,
            "saved_tokens": reply["n_saved"], "file_bytes": engine.file.stat().st_size}


def prepare(engine, form, slot, text, prompt):
    """Bring the slot into the state of the form. Return what a restore shows."""
    engine.slot(slot, "erase")
    if form == PART_1:
        engine.evaluate(slot, prompt)
    if form in (HELD, HELD_RESTORE):
        engine.first_request(slot, 1 - text)  # The session before, with the other user text.
    if form not in RESTORED:
        return {}
    if form == DISK:
        engine.move_file_to_disk()
    else:
        engine.move_file_to_memory()
    pages, read_before = engine.pages_in_memory(), engine.bytes_from_disk()
    reply, restore_ms = engine.slot(slot, "restore")
    return {"restore_ms": restore_ms, "restored_tokens": reply["n_restored"], "file_pages_in_memory": pages,
            "bytes_from_disk": engine.bytes_from_disk() - read_before}


def measure(engine, form, slot, text, prompt):
    """One request in one form. The total time has only the restore and the time to the first token."""
    row = {"form": form, "slot": slot, "text": text, **prepare(engine, form, slot, text, prompt)}
    row.update(engine.first_request(slot, text))
    row["total_ms"] = round(row.get("restore_ms", 0) + row["first_token_ms"], 1)
    if form in COMPARED:
        prepare(engine, form, slot, text, prompt)
        row.update(engine.first_tokens(slot, text))
    return row


def lines(rows):
    """The lines (a) to (c) of the report."""
    def of(*forms):
        return [row for row in rows if row["form"] in forms]
    fresh, disk = [row["total_ms"] for row in of(FRESH)], [row["total_ms"] for row in of(DISK)]
    file_bytes = min(row["file_bytes"] for row in of("save"))
    from_disk = all(row["file_pages_in_memory"] == 0 and row["bytes_from_disk"] >= file_bytes for row in of(DISK))
    expected = {row["round"]: row["tokens"] for row in of(PART_1)}
    return {
        "a": all(min(row["reused"], row.get("reused_again", row["reused"])) >= row["part_1_tokens"] for row in of(*RESTORED)),
        "b": from_disk and median(fresh) - median(disk) >= MINIMUM_GAIN_MS and max(disk) < min(fresh),
        "c": all(row["tokens"] and row["tokens"] == expected[row["round"]] for row in of(DISK, MEMORY)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", required=True, help="URL of an engine with two slots and no key")
    parser.add_argument("--engine-pid", required=True, type=int, help="process of the engine, for the bytes that it reads")
    parser.add_argument("--slot-folder", required=True, type=Path, help="the folder of --slot-save-path on this computer")
    parser.add_argument("--rounds", type=int, default=8, help="requests of each form")
    parser.add_argument("--out", required=True, type=Path, help="JSON Lines file for the rows")
    args = parser.parse_args()

    engine = Engine(args.engine, args.engine_pid, args.slot_folder)
    prompt, count = part_1(engine)
    rows = []
    with args.out.open("w", encoding="utf-8") as out:
        for number in range(args.rounds):
            start = number % len(FORMS)
            # Four rounds have each combination of a slot and a user text.
            slot, text = number % 2, number // 2 % 2
            measured = [save(engine, prompt)]
            measured += [measure(engine, form, slot, text, prompt) for form in FORMS[start:] + FORMS[:start]]
            for row in measured:
                row.update(round=number, part_1_tokens=count)
                out.write(json.dumps(row) + "\n")
            out.flush()
            rows += measured
    print(json.dumps(lines(rows)))


if __name__ == "__main__":
    main()
