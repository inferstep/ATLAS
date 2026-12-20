"""Run the slot measurement script with the real atlas-endpoint binary and a fake engine."""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tests.e2e.conftest import REPO


class FakeEngine(BaseHTTPRequestHandler):
    """Answers as an engine. It runs a call on the slot that the request asks for, or on slot 0."""

    def do_GET(self):
        self.reply({"total_slots": 2, "default_generation_settings": {"n_ctx": 32768}})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/apply-template":
            self.reply({"prompt": "prompt"})
            return
        if self.path == "/tokenize":
            self.reply({"tokens": [1, 2, 3]})
            return
        if self.path != "/v1/chat/completions":
            self.server.erased.append(self.path)
            self.reply({})
            return
        with self.server.lock:
            self.server.calls += 1
            self.server.requests.append(json.loads(body))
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


@pytest.mark.parametrize("slots", [2, 4])
def test_rows_of_the_eight_scenarios(endpoint_binary, tmp_path, slots):
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    engine.lock, engine.calls, engine.erased, engine.requests = threading.Lock(), 0, [], []
    engine.log = (tmp_path / "engine.log").open("w")
    threading.Thread(target=engine.serve_forever, daemon=True).start()

    subprocess.run(
        [sys.executable, "scripts/eval/slot_choice.py", "--endpoint-binary", endpoint_binary,
         "--engine", f"http://127.0.0.1:{engine.server_address[1]}",
         "--engine-log", str(tmp_path / "engine.log"), "--out", str(tmp_path / "rows.jsonl"), "--slots", str(slots)],
        cwd=REPO, check=True, timeout=120)
    engine.shutdown()

    rows = [json.loads(line) for line in (tmp_path / "rows.jsonl").read_text().splitlines()]
    calls = [(row["scenario"], row["call"], row["session"]) for row in rows if row["call"] != "total"]
    assert sorted(calls) == sorted(
        [("S1", "agent", "A")] * 3 + [("S1", "title", "A")]
        + [("S2", "agent", "A")] * 3 + [("S2", "title", "A")] + [("S2", "agent", "B")] * 3 + [("S2", "title", "B")]
        + [("S3", "agent", "A")] * 4 + [("S3", "title", "A")]
        + [("S4", "agent", "A")] * 3 + [("S4", "agent", "B")] * 3
        + [("S5", "agent", "A")] * 3 + [("S5", "agent", "B")] * 3
        + [("S6", "agent", "A")] * 3 + [("S6", "agent", "B")] * 3
        + [("S7", "agent", "A")] * 3 + [("S7", "agent", "B")] * 3 + [("S7", "title", "B")]
        + [("S8", "agent", "A")] * 3 + [("S8", "agent", "B")] * 3 + [("S8", "agent", "C")] * 3)

    agent_slots, title_slots = {}, {}  # The slots of each session, by scenario and session.
    for row in rows:
        if row["call"] != "total":
            slots_of_call = agent_slots if row["call"] == "agent" else title_slots
            slots_of_call.setdefault((row["scenario"], row["session"]), set()).add(row["slot"])
    # Each session stays on one slot, and its title uses another slot. S8 has more sessions than an engine with two slots.
    for (scenario, session), used in agent_slots.items():
        if scenario != "S8" or slots == 4:
            assert len(used) == 1, f"session {session} of {scenario} used the slots {used}"
            assert not used & title_slots.get((scenario, session), set())
    # Sessions that run in turns or at the same time have different slots.
    for scenario in ("S4", "S5", "S6", "S7"):
        assert agent_slots[scenario, "A"] != agent_slots[scenario, "B"]
    s8_slots = agent_slots["S8", "A"] | agent_slots["S8", "B"] | agent_slots["S8", "C"]
    assert len(s8_slots) == min(slots, 3)
    # S6 names the slot of each session: slot 0 for A and the last slot for B.
    s6 = [(row["session"], row["requested_slot"], row["slot"]) for row in rows if row["scenario"] == "S6" and row["call"] == "agent"]
    assert sorted(s6) == [("A", 0, 0)] * 3 + [("B", slots - 1, slots - 1)] * 3
    assert {row["cache_n"] for row in rows if row["call"] != "total"} == {10}
    assert [row["scenario"] for row in rows if row["call"] == "total"] == ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
    assert engine.erased == [f"/slots/{slot}?action=erase" for slot in range(slots)] * 8


def test_selected_scenarios_with_long_prompts(endpoint_binary, tmp_path):
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    engine.lock, engine.calls, engine.erased, engine.requests = threading.Lock(), 0, [], []
    engine.log = (tmp_path / "engine.log").open("w")
    threading.Thread(target=engine.serve_forever, daemon=True).start()

    subprocess.run(
        [sys.executable, "scripts/eval/slot_choice.py", "--endpoint-binary", endpoint_binary,
         "--engine", f"http://127.0.0.1:{engine.server_address[1]}",
         "--engine-log", str(tmp_path / "engine.log"), "--out", str(tmp_path / "rows.jsonl"), "--slots", "2",
         "--scenarios", "S6", "S5", "--own-chars", "30000"],
        cwd=REPO, check=True, timeout=120)
    engine.shutdown()

    rows = [json.loads(line) for line in (tmp_path / "rows.jsonl").read_text().splitlines()]
    assert [row["scenario"] for row in rows if row["call"] == "total"] == ["S6", "S5"]
    assert {row["scenario"] for row in rows} == {"S5", "S6"}

    # S6 runs first, so the first request of each session is a request of S6.
    assert len(engine.requests) == 12
    request_a = next(request for request in engine.requests if "Task A:" in request["messages"][1]["content"])
    request_b = next(request for request in engine.requests if "Task B:" in request["messages"][1]["content"])
    assert request_a["messages"][0] == request_b["messages"][0]  # The same system message.
    first_user_a, first_user_b = request_a["messages"][1]["content"], request_b["messages"][1]["content"]
    assert len(first_user_a) > 30000
    assert len(first_user_b) > 30000
    # The long text follows the task line. Each session has its own text.
    assert first_user_a.split("\n", 1)[1] != first_user_b.split("\n", 1)[1]
