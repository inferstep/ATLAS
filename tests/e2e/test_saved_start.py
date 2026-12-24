"""Run the measurement script of the saved start with a fake engine, and check how it reads its lines."""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts.eval import saved_start
from tests.e2e.conftest import REPO


class FakeEngine(BaseHTTPRequestHandler):
    """Answers as an engine whose template gives one letter for Part 1 and whose tokens are the bytes of the text."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, body))
        if self.path == "/apply-template":
            self.reply({"prompt": "P" if body.get("add_generation_prompt") is False else "P and the user text"})
        elif self.path == "/tokenize":
            self.reply({"tokens": list(body["content"].encode())})
        elif self.path == "/v1/chat/completions" and body.get("stream"):
            frame = {"choices": [{"index": 0, "delta": {"content": "ok"}}],
                     "timings": {"cache_n": 1, "prompt_n": 18, "predicted_n": 1}}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(f": wait\n\ndata: {json.dumps(frame)}\n\ndata: [DONE]\n\n".encode())
        elif self.path == "/v1/chat/completions":
            self.reply({"choices": [{"logprobs": {"content": [{"id": 7}, {"id": 8}]}}], "timings": {"cache_n": 1}})
        else:
            if self.path.endswith("action=save"):
                (self.server.slot_folder / body["filename"]).write_bytes(b"the state of a slot")
            self.reply({"n_saved": 1, "n_restored": 1})

    def reply(self, value):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


def test_each_form_has_one_row_in_each_round(tmp_path):
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    engine.calls, engine.slot_folder = [], tmp_path
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    page_counter = tmp_path / "fincore"  # Not each computer has this program.
    page_counter.write_text("#!/bin/sh\necho 0\n")
    page_counter.chmod(0o755)

    subprocess.run(
        [sys.executable, "scripts/eval/saved_start.py", "--engine", f"http://127.0.0.1:{engine.server_address[1]}",
         "--engine-pid", str(os.getpid()), "--slot-folder", str(tmp_path), "--rounds", "2",
         "--out", str(tmp_path / "rows.jsonl")],
        cwd=REPO, check=True, timeout=60, env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"})
    engine.shutdown()

    rows = [json.loads(line) for line in (tmp_path / "rows.jsonl").read_text().splitlines()]
    assert [row["form"] for row in rows[:7]] == ["save", *saved_start.FORMS]
    assert [row["form"] for row in rows[7:]] == ["save", *saved_start.FORMS[1:], saved_start.FORMS[0]]
    restored = [row for row in rows if "restore_ms" in row]
    assert {row["form"] for row in restored} == set(saved_start.RESTORED)
    assert {row["slot"] for row in restored} == {0, 1}
    assert [row["file_bytes"] for row in rows if row["form"] == "save"] == [19, 19]
    # Each request with a saved start follows the restore directly.
    paths = [path for path, _ in engine.calls]
    after_restore = [paths[place + 1] for place, path in enumerate(paths) if path.endswith("action=restore")]
    assert after_restore == ["/v1/chat/completions"] * 10  # In each round 3 times for the time and 2 times for the tokens.
    assert [row["tokens"] for row in rows if "tokens" in row] == [[7, 8]] * 6
    assert {(row["reused"], row["evaluated"]) for row in rows if row["form"] != "save"} == {(1, 18)}
    # An evaluation of Part 1 asks for no output token.
    assert {body["n_predict"] for path, body in engine.calls if path == "/completion"} == {0}


GOOD_ROWS = [
    {"form": "save", "round": 0, "file_bytes": 100},
    {"form": saved_start.FRESH, "round": 0, "total_ms": 3000},
    {"form": saved_start.PART_1, "round": 0, "tokens": [5] * 32},
    {"form": saved_start.DISK, "round": 0, "total_ms": 900, "reused": 50, "reused_again": 50, "part_1_tokens": 50,
     "tokens": [5] * 32, "file_pages_in_memory": 0, "bytes_from_disk": 100},
]


def test_the_lines_are_true():
    assert saved_start.lines(GOOD_ROWS) == {"a": True, "b": True, "c": True}


@pytest.mark.parametrize("line, change", [
    ("a", {"reused": 49}),
    ("a", {"reused_again": 49}),
    ("b", {"total_ms": 2001}),
    ("b", {"file_pages_in_memory": 1}),
    ("b", {"bytes_from_disk": 99}),
    ("c", {"tokens": [5] * 31 + [6]}),
    ("c", {"tokens": [5] * 31}),
])
def test_one_changed_value_makes_its_line_false(line, change):
    rows = [*GOOD_ROWS[:3], GOOD_ROWS[3] | change]
    assert saved_start.lines(rows) == {"a": True, "b": True, "c": True} | {line: False}
