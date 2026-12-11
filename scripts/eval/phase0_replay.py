#!/usr/bin/env python3
"""Replay one stored Phase 0 run with no model: the stored replies come again, in their order.

  phase0_replay.py RECORDS RUN SUITE --out DIR --grader-image IMAGE --client-image IMAGE [--stop-after N]

RECORDS is the output folder of phase0.py that holds the run RUN of arm A. SUITE is the
suite of that run. The replay is a new run of phase0.py with the same task, seed, limits and
images. Its engine is a stand-in on 127.0.0.1: the k-th work request (with tools) gets the
reply of the k-th stored work request that reached the model, and the k-th side request
gets the k-th stored side reply. With --stop-after N, the work requests after the stored
request N get a final text reply with no tool call, so the client stops after the actions
of N. The arrival check of the next work request is then the grade of N. The work folder
before a stored write N is the final work folder of a replay with --stop-after N-1.
Each replay starts from the seed folder of the task, as each run does, and never from a
final work folder. It needs docker for the client and the grader, and no GPU.

The command prints counts and request numbers only, never a message, a file or a check
output: the records are private. It compares, for each stored work request up to the stop:
- "messages": the messages that the client sent. They hold the results of its tools.
- "observed" and "grade": the outcome, the check and the reason of the arrival check and of the grade.
With no --stop-after, it also compares the files of the final work folders.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
from collections import Counter
from itertools import zip_longest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase0
from phase0_relay import refusal_reply

GRADE_FIELDS = ("outcome", "check", "reason")  # the grade fields that do not depend on the version of the driver


def main(argv=None) -> int:
    args = parse_args(argv)
    records, out = Path(args.records), Path(args.out)
    row = next((json.loads(line) for line in (records / "runs.jsonl").read_text().splitlines()
                if json.loads(line)["run"] == args.run), None)
    if row is None:
        raise SystemExit(f"no run {args.run} in {records / 'runs.jsonl'}")
    if row["arm"] != "A":
        raise SystemExit("only a run of arm A has each model reply in its records")
    # The row is file content. normpath reads no disk, so the name is checked before any file access.
    folder = os.path.abspath(records)
    path = os.path.normpath(os.path.join(folder, row["requests_file"]))
    if not path.startswith(folder + os.sep):
        raise SystemExit(f"run {args.run}: the request file is outside {records}")
    stored = read_lines(Path(path))
    engine = StoredEngine(stored, args.stop_after)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    try:
        code = phase0.main([args.suite, "--arm", "A", "--seeds", str(row["seed"]), "--tasks", row["task"],
                            "--out", str(out), "--grader-image", args.grader_image,
                            "--client-image", args.client_image,
                            "--engine-url", f"http://127.0.0.1:{engine.server_port}", "--model", row["model"],
                            "--context-tokens", str(row["context_tokens"]),
                            "--output-tokens", str(row["output_tokens"])])
    finally:
        engine.shutdown()
        engine.server_close()
    if code != 0:
        return code
    replayed = read_lines(out / "requests" / f"{args.run}.jsonl")
    result = compare(stored, replayed, args.stop_after)
    if args.stop_after is None:
        result["final_folder"] = compare_folders(records / "workspaces" / args.run, out / "workspaces" / args.run)
    print(json.dumps(result, indent=1))
    return 0


class StoredEngine(ThreadingHTTPServer):
    """The stand-in engine: it gives the stored replies of each kind of request in their order."""

    def __init__(self, stored: list, stop_after=None):
        super().__init__(("127.0.0.1", 0), StandIn)
        reached_model = [r for r in stored if "call" in r]
        self.replies = {
            "work": [(r["status"], r["reply"]) for r in reached_model
                     if r["kind"] == "work" and (stop_after is None or r["request"] <= stop_after)],
            "side": [(r["status"], r["reply"]) for r in reached_model if r["kind"] == "side"],
        }
        self.lock = threading.Lock()


class StandIn(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        """No log line for each request: the replay prints counts only."""

    def do_GET(self):  # /props: phase0.py erases the cache of each slot before a run
        self.answer(200, "application/json", json.dumps({"total_slots": 1}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path.startswith("/slots/"):
            self.answer(200, "application/json", b"{}")
            return
        with self.server.lock:
            replies = self.server.replies["work" if body.get("tools") else "side"]
            stored = replies.pop(0) if replies else None
        if stored is None:  # after the stop, or after the stored run ended: the client ends its turn
            self.answer(200, *refusal_reply(stream=True))
        else:
            self.answer(stored[0], "text/event-stream", stored[1].encode())

    def answer(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def compare(stored: list, replayed: list, stop_after=None) -> dict:
    """The stored request numbers where the replay differs. A work request after the stop
    is compared only up to its arrival: its own reply was the stop."""
    stored_work = [r for r in stored if r["kind"] == "work" and "call" in r]
    replayed_work = [r for r in replayed if r["kind"] == "work" and "call" in r]
    if stop_after is not None:
        after = [r for r in stored_work if r["request"] > stop_after]
        stored_work = [r for r in stored_work if r["request"] <= stop_after] + after[:1]
    result = {"stored_work_requests": len(stored_work), "replayed_work_requests": len(replayed_work),
              "messages_differ": [], "roles_of_differing_messages": Counter(),
              "observed_differ": [], "grade_differ": []}
    for old, new in zip(stored_work, replayed_work):
        number = old["request"]
        pairs = zip_longest(old["body"]["messages"], new["body"]["messages"], fillvalue={})
        roles = [(m or n).get("role") for m, n in pairs if m != n]
        if roles:
            result["messages_differ"].append(number)
            result["roles_of_differing_messages"].update(str(role) for role in roles)
        if fields(old.get("observed")) != fields(new.get("observed")):
            result["observed_differ"].append(number)
        if (stop_after is None or number <= stop_after) and fields(old.get("grade")) != fields(new.get("grade")):
            result["grade_differ"].append(number)
    return result


def fields(grade) -> tuple:
    return tuple((grade or {}).get(name) for name in GRADE_FIELDS)


def compare_folders(old: Path, new: Path) -> dict:
    old_files, new_files = file_hashes(old), file_hashes(new)
    return {"files": len(old_files), "same": sum(old_files.get(p) == h for p, h in new_files.items()),
            "differ": sum(p in old_files and old_files[p] != h for p, h in new_files.items()),
            "only_stored": len(old_files.keys() - new_files.keys()),
            "only_replayed": len(new_files.keys() - old_files.keys())}


def file_hashes(folder: Path) -> dict:
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file() and not p.is_symlink()}


def read_lines(path: Path) -> list:
    return [json.loads(line) for line in path.read_text().splitlines()]


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("records", help="the output folder of phase0.py with the stored run")
    ap.add_argument("run", help="the run id, for example t01-A-s9")
    ap.add_argument("suite", help="the suite of the stored run")
    ap.add_argument("--out", required=True, help="a new private folder for the records of the replay")
    ap.add_argument("--grader-image", required=True)
    ap.add_argument("--client-image", required=True)
    ap.add_argument("--stop-after", type=int, help="the stored request number after which the replay stops; "
                    "0 stops before the first work reply")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
