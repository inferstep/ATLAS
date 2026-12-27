"""Run the measurement script of the saved start with a fake engine, and check how it reads its lines."""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts.eval import saved_start
from scripts.eval.saved_start import ERASED, HELD, RESTORED
from tests.e2e.conftest import REPO

STATE = b"the state of a slot"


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
            frame = {"choices": [{"index": 0, "delta": {"content": "ok"}}], "timings": {"cache_n": 1, "predicted_n": 1}}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(f": wait\n\ndata: {json.dumps(frame)}\n\ndata: [DONE]\n\n".encode())
        elif self.path == "/v1/chat/completions":
            call = {"type": "function", "function": {"name": "read", "arguments": '{"path": "private.txt"}'}}
            self.reply({"choices": [{"finish_reason": "tool_calls", "message": {"tool_calls": [call]},
                                     "logprobs": {"content": [{"id": 7, "logprob": -0.5}, {"id": 8, "logprob": -0.25}]}}],
                        "timings": {"cache_n": 1}})
        else:
            if self.path.endswith("action=save"):
                (self.server.slot_folder / body["filename"]).write_bytes(STATE + saved_start.CHECKPOINTS_START + b"checkpoints")
            self.reply({})

    def reply(self, value):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


@pytest.fixture
def engine(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    server.calls, server.slot_folder = [], tmp_path / "slots"
    server.slot_folder.mkdir()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


def run(engine, part, *options):
    """Run one part of the script. Return its rows."""
    out = engine.slot_folder.parent / "rows.jsonl"
    subprocess.run(
        [sys.executable, "scripts/eval/saved_start.py", part, "--engine", f"http://127.0.0.1:{engine.server_address[1]}",
         "--engine-pid", str(os.getpid()), "--slot-folder", str(engine.slot_folder), "--out", str(out), *options],
        cwd=REPO, check=True, timeout=60)
    return saved_start.read_rows(out)


def test_cause_sends_each_request_on_each_path(engine):
    rows = run(engine, "cause")
    assert len(rows) == 4 * 2 * 7  # Texts, slots and paths.
    assert [(row["path"], row["file"]) for row in rows[:7]] == [
        (ERASED, None), (ERASED, None), (saved_start.ALONE, None), (HELD, None),
        (RESTORED, "complete.bin"), (RESTORED, "complete.bin"), (RESTORED, "cut.bin")]
    assert (rows[0]["tokens"], rows[0]["logprobs"]) == ([7, 8], [-0.5, -0.25])
    assert (engine.slot_folder / "cut.bin").read_bytes() == STATE


def test_state_compares_two_saves_with_a_restore_between_them(engine):
    [row] = run(engine, "state")
    assert row["same_bytes"]


def test_times_measures_each_form_of_the_file(engine, tmp_path):
    (tmp_path / "disk").mkdir()
    rows = run(engine, "times", "--rounds", "1", "--disk-folder", str(tmp_path / "disk"))
    complete = len(STATE + saved_start.CHECKPOINTS_START + b"checkpoints")
    assert [(row["file"], row["checkpoints"], row["file_bytes"]) for row in rows] == [
        ("disk.bin", True, complete), ("disk.bin", False, len(STATE)),
        ("memory.bin", True, complete), ("memory.bin", False, len(STATE))]
    assert (tmp_path / "disk/disk.bin").read_bytes() == STATE


def test_score_restores_the_cut_file_directly_before_the_request(engine):
    rows = run(engine, "score", "--rounds", "3")
    assert [row["form"] for row in rows] == ["erased", "maker", "saved"] * 2 + ["maker", "saved", "erased"]
    assert {row["file_bytes"] for row in rows if row["form"] == "maker"} == {len(STATE)}
    paths = [path for path, _ in engine.calls]
    after_restore = [paths[place + 1] for place, path in enumerate(paths) if path.endswith("action=restore")]
    assert after_restore == ["/v1/chat/completions"] * 6
    # An evaluation of Part 1 asks for no output token.
    assert {body["n_predict"] for path, body in engine.calls if path == "/completion"} == {0}


def test_replay_writes_no_text_of_a_request_or_a_reply(engine, tmp_path):
    tool = {"type": "function", "function": {"name": "read", "parameters": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}
    requests = [{"messages": [{"role": "system", "content": "private system"}, {"role": "user", "content": f"private task {number}"}],
                 "tools": [tool]} for number in range(2)]
    (tmp_path / "requests.jsonl").write_text("".join(json.dumps(request) + "\n" for request in requests))
    rows = run(engine, "replay", "--requests", str(tmp_path / "requests.jsonl"))
    assert [(row["request"], row["path"]) for row in rows] == [(number, path) for number in (0, 1) for path in (ERASED, HELD, RESTORED)]
    assert all(row["good"] and row["first_different_token"] is None for row in rows)
    assert "private" not in json.dumps(rows)


@pytest.mark.parametrize("finish, arguments, good", [
    ("tool_calls", '{"path": "a"}', True),
    ("length", '{"path": "a"}', False),
    ("tool_calls", '{"path": 1}', False),
    ("tool_calls", '{"path": ', False),
])
def test_a_good_reply_ends_normally_with_a_valid_tool_call(finish, arguments, good):
    tools = [{"function": {"name": "read", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}}}]
    choice = {"finish_reason": finish, "message": {"tool_calls": [
        {"type": "function", "function": {"name": "read", "arguments": arguments}}]}}
    assert saved_start.is_good(choice, tools) is good


def test_a_reply_with_no_tool_call_is_not_good():
    assert not saved_start.is_good({"finish_reason": "stop", "message": {"content": "Done."}}, [])


def test_the_cut_finds_checkpoints_across_two_reads(tmp_path):
    state = b"s" * ((1 << 24) - 3)  # The mark of the checkpoints starts 3 bytes before the end of the first read.
    (tmp_path / "file").write_bytes(state + saved_start.CHECKPOINTS_START + b"checkpoints")
    saved_start.remove_checkpoints(tmp_path / "file")
    assert (tmp_path / "file").read_bytes() == state


@pytest.mark.parametrize("tokens, logprobs, first_different_token, largest_difference", [
    ([1, 2, 3], [-1, -2, -3], None, 0),
    ([1, 2, 4], [-1, -2.5, -9], 2, 0.5),
    ([1, 2], [-1, -2], 2, 0),
])
def test_compare_reads_only_the_tokens_before_the_first_different_one(tokens, logprobs, first_different_token, largest_difference):
    row = {"tokens": tokens, "logprobs": logprobs}
    assert saved_start.compare(row, {"tokens": [1, 2, 3], "logprobs": [-1, -2, -3]}) == {
        "first_different_token": first_different_token, "largest_difference": largest_difference}


LOAD = {"other_cpu_percent": 10, "other_disk_mb_per_s": 1, "available_mib": 9000}
ERASED_ROW = {"form": "erased", "round": 0, "part_1_tokens": 50, "total_ms": 4000, "reused": [0, 70, 90], **LOAD}
MAKER_ROW = {"form": "maker", "round": 0, "part_1_tokens": 50, "total_ms": 5000, "reused": [50], "file_bytes": 100, **LOAD}
SAVED_ROW = {"form": "saved", "round": 0, "part_1_tokens": 50, "total_ms": 1500, "reused": [50, 70, 90], **LOAD}
ALL_TRUE = {"a": True, "b": True, "c": True, "d": True, "e": True, "quiet": True}


def replies(held_changed, restored_changed, erased_good=20, restored_good=20):
    """The rows of 20 requests: the number of changed replies on two paths, and of good replies on two paths."""
    rows = []
    for number in range(20):
        rows += [
            {"request": number, "path": ERASED, "good": number < erased_good, "first_different_token": None},
            {"request": number, "path": HELD, "good": True, "first_different_token": 5 if number < held_changed else None},
            {"request": number, "path": RESTORED, "good": number < restored_good,
             "first_different_token": 5 if number < restored_changed else None}]
    return rows


@pytest.mark.parametrize("rows, passes", [
    (replies(held_changed=0, restored_changed=0), True),
    (replies(held_changed=0, restored_changed=1), False),  # The normal paths give the same replies.
    (replies(held_changed=10, restored_changed=12), True),
    (replies(held_changed=10, restored_changed=13), False),  # 15 percentage points above the normal paths.
    (replies(held_changed=10, restored_changed=10, restored_good=17), True),  # The chance of 3 to 0 is 0.125.
    (replies(held_changed=10, restored_changed=10, restored_good=16), False),  # The chance of 4 to 0 is 0.0625.
])
def test_line_c(rows, passes):
    assert saved_start.lines([ERASED_ROW, MAKER_ROW, SAVED_ROW], rows) == ALL_TRUE | {"c": passes}


def test_the_lines_of_the_scored_run_are_true():
    rows = REPO / "docs/reports/4.0/data/saved-start-repair"
    sessions = saved_start.read_rows(rows / "sessions.jsonl")
    all_replies = saved_start.read_rows(rows / "replies.jsonl")
    assert (len(sessions), len(all_replies)) == (27, 3 * 48)
    assert saved_start.lines(sessions, all_replies) == ALL_TRUE


@pytest.mark.parametrize("line, maker_change, saved_change", [
    ("a", {"reused": [49]}, {}),
    ("a", {}, {"reused": [49, 70, 90]}),
    ("a", {}, {"reused": [50, 69, 90]}),
    ("a", {}, {"reused": [50, 70, 89]}),
    ("b", {"total_ms": 4500}, {"total_ms": 3001}),
    ("d", {"total_ms": 6501}, {}),
    ("e", {"file_bytes": (1 << 29) + 1}, {}),
    ("e", {}, {"available_mib": 2047}),
    ("quiet", {"other_cpu_percent": 41}, {}),
    ("quiet", {}, {"other_disk_mb_per_s": 21}),
])
def test_one_changed_value_makes_its_line_false(line, maker_change, saved_change):
    sessions = [ERASED_ROW, MAKER_ROW | maker_change, SAVED_ROW | saved_change]
    assert saved_start.lines(sessions, replies(held_changed=0, restored_changed=0)) == ALL_TRUE | {line: False}
