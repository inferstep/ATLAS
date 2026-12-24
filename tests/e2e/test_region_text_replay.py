"""The three-arm replay of scripts/research/region_text_replay.py, with synthetic records and a fake engine."""
from contextlib import contextmanager
from http.server import HTTPServer
import json
from pathlib import Path
import random
import subprocess
import sys
import threading

import pytest

from tests.e2e.test_masking_replay import FakeEngine

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "region_text_replay.py"
PRIVATE = "private task text 7f3a"
BEFORE = f"# Rules\n{PRIVATE}\n\n"
REGIONS = "# Old parts of this session\nTask 1, request 1:\n```\n" + "old code line\n" * 40 + "```\n\n"
AFTER = "# The current request of the user\nRepair the parser.\n"


class WordEngine(FakeEngine):
    """Each word of a prompt is one token. Each chat gets the same reply."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path == "/apply-template":
            self.answer({"prompt": "\n".join(message["content"] for message in body["messages"])})
        elif self.path == "/tokenize":
            wrong = self.server.wrong_neutral_count and "LICENSE" in body["content"]
            self.answer({"tokens": [1] * (9999 if wrong else len(body["content"].split()))})
        elif self.path == "/v1/chat/completions":
            self.server.chats.append(body)
            self.answer(reply(tokens=10), 500 if len(self.server.chats) == self.server.failing_chat else 200)
        else:
            self.server.erased += 1
            self.answer({})  # /slots/0?action=erase


@contextmanager
def fake_engine():
    server = HTTPServer(("127.0.0.1", 0), WordEngine)
    server.chats, server.erased, server.failing_chat, server.wrong_neutral_count = [], 0, None, False
    server.url = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def reply(tokens, thinking="", finish="stop"):
    message = {"role": "assistant", "content": "Done.", "reasoning_content": thinking}
    return {"choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": tokens}}


def body(packet):
    return {"messages": [{"role": "system", "content": "Be exact."}, {"role": "user", "content": packet}], "tools": []}


def script(*arguments):
    return subprocess.run([sys.executable, SCRIPT, *arguments], capture_output=True, text=True, timeout=120)


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def first_manifest(tmp_path, off=BEFORE + AFTER, on=BEFORE + REGIONS + AFTER):
    """310 eligible requests from 31 runs. The first replay used 150 of them."""
    return write_jsonl(tmp_path / "first.jsonl", [
        {"request": f"request{n:03}", "round": "round", "run": f"run{n % 31}", "off": json.dumps(body(off)), "on": json.dumps(body(on))}
        for n in range(310)])


def three_arm_manifest(tmp_path, requests):
    return write_jsonl(tmp_path / "manifest.jsonl", [
        {"request": f"request{n}", "round": "round", "run": f"run{n}",
         **{arm: json.dumps(body(f"request{n} {arm}")) for arm in ("off", "regions", "neutral")}} for n in range(requests)])


def test_select_replaces_only_the_region_section(tmp_path):
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        result = script("select", "--first-manifest", first_manifest(tmp_path), "--engine", engine.url, "--manifest", manifest)

    assert result.returncode == 0, result.stderr
    assert "eligible requests: 310\nrequests that the first replay did not use: 160\nrequests of the draw: 150, from " in result.stdout
    assert PRIVATE not in result.stdout + result.stderr
    entries = read_jsonl(manifest)
    drawn = {entry["request"] for entry in entries}
    first_draw = random.Random(831).sample([f"request{n:03}" for n in range(310)], 150)  # The registered draw of the first replay.
    assert len(drawn) == 150
    assert not drawn & set(first_draw)
    for entry in entries:
        assert json.loads(entry["off"]) == body(BEFORE + AFTER)
        assert json.loads(entry["regions"]) == body(BEFORE + REGIONS + AFTER)
        neutral = json.loads(entry["neutral"])
        packet = neutral["messages"][1]["content"]
        assert neutral == body(packet)
        assert packet.startswith(BEFORE + '# Old parts of this session\nThe file "LICENSE" of the ATLAS repository:\n```\n'
                                 "GNU AFFERO GENERAL PUBLIC LICENSE\n")
        assert packet.endswith("\n```\n\n" + AFTER)
        assert "old code line" not in packet
        assert abs(len(packet.split()) - len((BEFORE + REGIONS + AFTER).split())) <= 16


@pytest.mark.parametrize("off, on, wrong_count, reason", [
    (BEFORE + "Another rule.\n" + AFTER, BEFORE + REGIONS + AFTER, False,
     'a "regions" body without its region section is not equal to its "off" body'),
    (BEFORE + AFTER, BEFORE + "More text.\n" + AFTER, False, "a request has not exactly one region section"),
    (BEFORE + AFTER, BEFORE + REGIONS + REGIONS + AFTER, False, "a request has not exactly one region section"),
    (BEFORE + AFTER, BEFORE + REGIONS + AFTER, True, 'the prompts of "neutral" and "regions" differ by more than 16 tokens'),
], ids=["other text", "no section", "two sections", "token difference"])
def test_select_stops_when_the_arms_are_not_comparable(tmp_path, off, on, wrong_count, reason):
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        engine.wrong_neutral_count = wrong_count
        result = script("select", "--first-manifest", first_manifest(tmp_path, off, on), "--engine", engine.url, "--manifest", manifest)

    assert result.returncode == 2
    assert result.stderr == f"refused: {reason}\n"
    assert not manifest.exists()


def test_run_continues_after_a_stop_with_three_rows_or_none(tmp_path):
    manifest, rows = three_arm_manifest(tmp_path, requests=3), tmp_path / "rows.jsonl"

    with fake_engine() as engine:
        engine.failing_chat = 5  # The second reply for request0 with seed 13.
        command = ["run", "--manifest", manifest, "--engine", engine.url, "--rows", rows, "--minutes"]
        stopped = script(*command, "10")
        rows_after_stop = read_jsonl(rows)
        no_time = script(*command, "0")
        engine.chats.clear()
        engine.failing_chat = None
        finished = script(*command, "10")

    assert stopped.returncode == 2
    assert stopped.stderr == "refused: the engine gave an error, so this request and seed stay open\n"
    assert [(row["request"], row["seed"], row["arm"]) for row in rows_after_stop] == [
        ("request0", 12, "off"), ("request0", 12, "regions"), ("request0", 12, "neutral")]
    assert no_time.stdout == "requests and seeds of the draw: 6\nreplayed now: 0\nstill open: 5\n"
    assert finished.stdout == "requests and seeds of the draw: 6\nreplayed now: 5\nstill open: 0\n"
    assert [(chat["messages"][1]["content"], chat["seed"]) for chat in engine.chats] == [
        ("request0 off", 13), ("request0 neutral", 13), ("request0 regions", 13),
        ("request1 regions", 12), ("request1 off", 12), ("request1 neutral", 12),
        ("request1 regions", 13), ("request1 neutral", 13), ("request1 off", 13),
        ("request2 neutral", 12), ("request2 off", 12), ("request2 regions", 12),
        ("request2 neutral", 13), ("request2 regions", 13), ("request2 off", 13)]
    assert len(read_jsonl(rows)) == 18
    assert engine.erased == 21  # One erase before each call: 6 before the stop and 15 after it.


@pytest.mark.parametrize("long_arms, outcome", [
    ([], "NOT REPEATED: the test names no cause"),
    (["neutral"], "NOT REPEATED: the test names no cause"),
    (["regions"], "CAUSE: the text of the regions"),
    (["regions", "neutral"], "CAUSE: the longer prompt"),
])
def test_score_names_the_cause_of_the_registered_rule(tmp_path, long_arms, outcome):
    manifest = three_arm_manifest(tmp_path, requests=10)
    rows = write_jsonl(tmp_path / "rows.jsonl", [
        {"request": f"request{n}", "seed": seed, "arm": arm, "status": 200,
         "reply": json.dumps(reply(tokens=2000 if arm in long_arms else 1999))}
        for n in range(10) for seed in (12, 13) for arm in ("off", "regions", "neutral")])

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == outcome


@pytest.mark.parametrize("long_requests, outcome", [
    # The number of requests with a long reply, of 40. A difference of 2 requests has a lower bound of 0.
    ({"off": 0, "neutral": 10, "regions": 20}, "CAUSE: the text of the regions and the longer prompt"),
    ({"off": 0, "neutral": 1, "regions": 4}, "CAUSE: the text of the regions"),
    ({"off": 0, "neutral": 2, "regions": 4}, "NOT SEPARATED: the test does not separate the causes"),
])
def test_score_can_name_two_causes_or_no_cause(tmp_path, long_requests, outcome):
    manifest = three_arm_manifest(tmp_path, requests=40)
    rows = write_jsonl(tmp_path / "rows.jsonl", [
        {"request": f"request{n}", "seed": seed, "arm": arm, "status": 200,
         "reply": json.dumps(reply(tokens=3000 if n < long_requests[arm] else 50))}
        for n in range(40) for seed in (12, 13) for arm in ("off", "regions", "neutral")])

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == outcome


def test_score_counts_the_replies_and_gives_no_result_with_an_open_reply(tmp_path):
    manifest = three_arm_manifest(tmp_path, requests=1)
    loop = reply(tokens=4096, thinking="Start. " + "I check the test again. " * 3, finish="length")
    loop["choices"][0]["message"]["content"] = ""
    replies = {("off", 12): reply(tokens=999), ("regions", 12): loop, ("neutral", 12): reply(tokens=1000), ("off", 13): reply(tokens=5)}
    rows = write_jsonl(tmp_path / "rows.jsonl", [{"request": "request0", "seed": seed, "arm": arm, "status": 200, "reply": json.dumps(text)}
                                                 for (arm, seed), text in replies.items()])

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "| Arm | Replies | 2000 or more tokens | 1000 or more tokens | Invalid | Exact loops | Prompt tokens |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n"
        "| off | 2 | 0 | 0 | 0 | 0 | 200 |\n"
        "| regions | 1 | 1 | 1 | 1 | 1 | 100 |\n"
        "| neutral | 1 | 0 | 1 | 0 | 0 | 100 |\n"
        "\n2 replies of the draw are open.\n\nNO RESULT\n")


@pytest.mark.parametrize("changed", [{}, {"seed": 14}])
def test_score_refuses_a_repeated_row_and_a_row_outside_the_draw(tmp_path, changed):
    manifest = three_arm_manifest(tmp_path, requests=1)
    row = {"request": "request0", "seed": 12, "arm": "off", "status": 200, "reply": json.dumps(reply(tokens=5))}
    rows = write_jsonl(tmp_path / "rows.jsonl", [row, {**row, **changed}])

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 2
    assert result.stderr == "refused: a second row for the same call, or a row that the draw does not give\n"
