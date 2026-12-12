"""Run the slot measurement script with the real atlas-endpoint binary and a fake engine."""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tests.e2e.conftest import REPO

ENDPOINT_BINARY = os.environ.get("ATLAS_ENDPOINT_BINARY", "/tmp/test-atlas-endpoint")
pytestmark = pytest.mark.skipif(not os.path.exists(ENDPOINT_BINARY), reason="the atlas-endpoint binary is not built")


class FakeEngine(BaseHTTPRequestHandler):
    """Answers as an engine with two slots. It runs a call on the slot that the request asks for, or on slot 0."""

    def do_GET(self):
        self.reply({"total_slots": 2})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path != "/v1/chat/completions":
            self.server.erased.append(self.path)
            self.reply({})
            return
        with self.server.lock:
            self.server.calls += 1
            prompt_ms = self.server.calls + 0.25  # A different prompt time for each call, as the script needs.
            slot = json.loads(body).get("id_slot", 0)
            self.server.log.write(
                f"slot print_timing: id  {slot} | task 7 | \nprompt eval time = {prompt_ms:10.2f} ms /    40 tokens\n")
            self.server.log.flush()
        timings = {"cache_n": 10, "prompt_n": 40, "prompt_ms": prompt_ms, "predicted_n": 1, "predicted_ms": 2.0}
        delta = {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "ok"}, "finish_reason": None}]}
        stop = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "timings": timings}
        frames = "".join(f"data: {json.dumps(frame)}\n\n" for frame in (delta, stop)) + "data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(frames.encode())

    def reply(self, value):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


def test_rows_of_the_four_scenarios(tmp_path):
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    engine.lock, engine.calls, engine.erased = threading.Lock(), 0, []
    engine.log = (tmp_path / "engine.log").open("w")
    threading.Thread(target=engine.serve_forever, daemon=True).start()

    subprocess.run(
        [sys.executable, "scripts/eval/slot_choice.py", "--endpoint-binary", ENDPOINT_BINARY,
         "--engine", f"http://127.0.0.1:{engine.server_address[1]}",
         "--engine-log", str(tmp_path / "engine.log"), "--out", str(tmp_path / "rows.jsonl")],
        cwd=REPO, check=True, timeout=120)
    engine.shutdown()

    rows = [json.loads(line) for line in (tmp_path / "rows.jsonl").read_text().splitlines()]
    calls = [(row["scenario"], row["call"], row["session"]) for row in rows if row["call"] != "total"]
    assert sorted(calls) == sorted(
        [("S1", "agent", "A")] * 3 + [("S1", "title", "A")]
        + [("S2", "agent", "A")] * 3 + [("S2", "title", "A")] + [("S2", "agent", "B")] * 3 + [("S2", "title", "B")]
        + [("S3", "agent", "A")] * 4 + [("S3", "title", "A")]
        + [("S4", "agent", "A")] * 3 + [("S4", "agent", "B")] * 3)
    assert {row["slot"] for row in rows if row["call"] == "title"} == {1}
    assert {row["slot"] for row in rows if row["call"] == "agent"} == {0}
    assert {row["cache_n"] for row in rows if row["call"] != "total"} == {10}
    assert [row["scenario"] for row in rows if row["call"] == "total"] == ["S1", "S2", "S3", "S4"]
    assert engine.erased == ["/slots/0?action=erase", "/slots/1?action=erase"] * 4
