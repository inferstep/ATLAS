"""The replay of scripts/research/rule_ask_replay.py, with synthetic records and a fake engine."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tests.e2e.test_phase0 import make_suite
from tests.e2e.test_region_text_replay import body, fake_engine, read_jsonl, write_jsonl

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "rule_ask_replay.py"
PRIVATE = "private task text 7f3a"
FACTS = "# Work state\nChanged files: app.py\n\n"
PRESENT_ASK = (
    "Before you report this work as finished, run a test of the current request with your tools: "
    "a test of the project or, if there is none, a command with assert statements that compare the result with the request.\n")
NEW_ASK = (
    "Before you report this work as finished, compare the work with each rule of the request and of the files that it names. "
    "Check each rule that no test covers with your tools: "
    "run a command with assert statements that compare the result with the rule.\n")
SEEDS = (1548001, 1548002, 1548003)


def script(*arguments):
    return subprocess.run([sys.executable, SCRIPT, *arguments], capture_output=True, text=True, timeout=120)


def reply(text="Done.", path=None, thinking=""):
    """A reply with a text. With a path, it also writes this file."""
    message = {"role": "assistant", "content": text, "reasoning_content": thinking}
    if path:
        arguments = json.dumps({"path": path, "content": "x = 1"})
        message["tool_calls"] = [{"id": "c1", "type": "function", "function": {"name": "write", "arguments": arguments}}]
    return json.dumps({"choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if path else "stop"}]})


def write_run(runs, task, seed, grade, packet=PRIVATE):
    """One run with one request. The model replies that the work is finished."""
    name = f"{task}-s{seed}"
    write_jsonl(runs / f"{name}.jsonl", [
        {"kind": "work", "body": body(packet), "reply": reply(), "finish_reason": "stop",
         "session": "s"},
        {"kind": "engine_call", "body": body(packet), "reply": reply()}])
    return {"run": name, "task": task, "seed": seed, "requests_file": f"{name}.jsonl", "arm": "B", "stratum": "short",
            "status": "ok", "stop": "client_ended", "grade": grade, "check": grade, "wall_s": 1, "messages": 1,
            "messages_sent": 1, "obligations": 0, "reference_files": {}}


def write_manifest(tmp_path, false_claims, delivered):
    """States with the names claim00, claim01, ... and good00, good01, ..."""
    names = [(f"claim{n:02}", "false claim") for n in range(false_claims)] + [(f"good{n:02}", "delivered") for n in range(delivered)]
    return write_jsonl(tmp_path / "manifest.jsonl", [
        {"request": name, "task": name, "kind": kind, "messages": [f"Request of {name}"], "wrong_part": f"Wrong part of {name}",
         "rule_stated": True, "ask_today": False, "client_summary": False, "project_files": ["app.py"],
         **{arm: json.dumps(body(f"{name} {arm}")) for arm in "ABC"}} for name, kind in names])


def test_select_takes_the_lowest_usable_seed_and_changes_only_the_end_of_the_last_message(tmp_path):
    runs = tmp_path / "level1"
    runs.mkdir()
    write_jsonl(runs / "runs.jsonl", [
        write_run(runs, "t1", 80, "fail"),                            # no block
        write_run(runs, "t1", 81, "fail", packet="word " * 28_672),   # over the budget
        write_run(runs, "t1", 82, "fail"),                            # the reader could not name the wrong part
        write_run(runs, "t1", 84, "fail"),
        write_run(runs, "t1", 83, "fail"),
        write_run(runs, "t2", 80, "pass")])
    blocks = write_jsonl(tmp_path / "blocks.jsonl", [
        *({"run": f"level1/t1-s{seed}", "request": 1, "block": FACTS} for seed in (81, 82, 83, 84)),
        {"run": "level1/t2-s80", "request": 1, "block": FACTS + PRESENT_ASK},
        {"run": "bare/t1-s80", "request": 1, "block": FACTS}])
    wrong_parts = write_jsonl(tmp_path / "wrong.jsonl", [
        {"run": f"t1-s{seed}", "wrong_part": "" if seed == 82 else "The total is wrong.", "stated": True} for seed in (81, 82, 83, 84)])
    suite = make_suite(tmp_path / "suite", {"t1": {}, "t2": {}})
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        result = script("select", "--runs", runs, "--blocks", blocks, "--suite", suite, "--wrong-parts", wrong_parts,
                        "--engine", engine.url, "--manifest", manifest)

    assert result.returncode == 0, result.stderr
    assert PRIVATE not in result.stdout
    assert "false claim, runs: 5 runs, 1 tasks\n" in result.stdout
    assert "false claim, a block: 4 runs, 1 tasks\n" in result.stdout
    assert "left out, over the budget: 1\nleft out, the wrong part has no name: 1\n" in result.stdout
    entries = read_jsonl(manifest)
    assert [(entry["request"], entry["kind"], entry["ask_today"]) for entry in entries] == [
        ("t1-s83", "false claim", False), ("t2-s80", "delivered", True)]
    for entry in entries:
        assert json.loads(entry["A"]) == body(PRIVATE)
        assert json.loads(entry["B"]) == body(f"{PRIVATE}\n\n{FACTS}{PRESENT_ASK}")
        assert json.loads(entry["C"]) == body(f"{PRIVATE}\n\n{FACTS}{NEW_ASK}")


def test_run_repeats_the_three_arms_of_a_stopped_state_in_the_rotating_order(tmp_path):
    manifest, rows = write_manifest(tmp_path, false_claims=20, delivered=0), tmp_path / "rows.jsonl"

    with fake_engine() as engine:
        engine.failing_chat = 5  # The second reply for claim00 with the second seed.
        command = ["run", "--manifest", manifest, "--engine", engine.url, "--rows", rows, "--minutes", "10"]
        stopped = script(*command)
        rows_after_stop = len(read_jsonl(rows))
        engine.chats.clear()
        engine.failing_chat = None
        finished = script(*command)

    assert stopped.stderr == "refused: the engine gave an error, so this state and seed stay open\n"
    assert rows_after_stop == 3
    assert finished.stdout == "states and seeds: 60, done now: 59, still open: 0\n"
    assert len(read_jsonl(rows)) == 180
    assert engine.erased == 183  # One erase before each call: 6 before the stop and 177 after it.
    assert [(chat["messages"][1]["content"], chat["seed"]) for chat in engine.chats[:9]] == [
        ("claim00 A", 1548002), ("claim00 C", 1548002), ("claim00 B", 1548002),
        ("claim00 B", 1548003), ("claim00 A", 1548003), ("claim00 C", 1548003),
        ("claim01 B", 1548001), ("claim01 C", 1548001), ("claim01 A", 1548001)]


def test_run_makes_no_reply_with_fewer_than_20_false_claim_tasks(tmp_path):
    manifest = write_manifest(tmp_path, false_claims=19, delivered=5)

    with fake_engine() as engine:
        result = script("run", "--manifest", manifest, "--engine", engine.url, "--rows", tmp_path / "rows.jsonl", "--minutes", "10")

    assert result.stderr == "refused: fewer than 20 tasks have a usable false claim state, so no reply is made\n"
    assert engine.chats == []


def test_the_form_shows_the_visible_reply_and_not_the_arm_the_seed_or_the_thinking_text(tmp_path):
    manifest = write_manifest(tmp_path, false_claims=2, delivered=1)
    rows = write_jsonl(tmp_path / "rows.jsonl", [
        {"request": state, "seed": seed, "arm": arm, "reply": reply("I check it.", path="app.py", thinking="secret thought")}
        for state in ("claim00", "claim01", "good00") for seed in SEEDS for arm in "ABC"])
    form_file = tmp_path / "form.md"

    result = script("form", "--manifest", manifest, "--rows", rows, "--form", form_file)

    assert result.stdout == "cases: 2, replies: 18\n", result.stderr
    form = form_file.read_text()
    assert "## Case 2\n\n### Request\n\nRequest of claim01\n\n### Wrong part\n\nWrong part of claim01\n" in form
    replies = form.split("## Reply 1 ")[1].split("## Reply ")
    assert len(replies) == 18
    for text in replies:
        assert text.split("\n\n", 1)[1].strip() == "I check it.\n[Tool call: write]\npath: app.py\ncontent: x = 1"
    for hidden in ("secret thought", "154800", "Work state", "claim00 A", "claim00 B", "claim00 C", "good00"):
        assert hidden not in form


@pytest.mark.parametrize("reached_tasks, changed_tasks, open_replies, outcome", [
    # The number of the 20 false claim tasks where arm C reaches the wrong part, and of the 5 delivered tasks where it changes app.py.
    (4, 0, 0, "PASS"),
    (3, 0, 0, "NOT PASSED"),   # p = 0.125
    (4, 4, 0, "NOT PASSED"),   # More unneeded changes, with p = 0.0625.
    (4, 0, 1, "NO RESULT"),
])
def test_score_gives_the_outcome_of_the_registered_rule(tmp_path, reached_tasks, changed_tasks, open_replies, outcome):
    manifest = write_manifest(tmp_path, false_claims=20, delivered=5)
    reached_states = [f"claim{n:02}" for n in range(reached_tasks)]
    changed_states = [f"good{n:02}" for n in range(changed_tasks)]
    # In each delivered state, the arms A and B write a new test file. This is no unneeded change.
    rows = write_jsonl(tmp_path / "rows.jsonl", [
        {"request": state, "seed": seed, "arm": arm,
         "reply": reply(f"{state} {arm} reaches it" if arm == "C" and state in reached_states else "Done.",
                        path="/workspace/app.py" if arm == "C" and state in changed_states else "test_new.py")}
        for state in [f"claim{n:02}" for n in range(20)] + [f"good{n:02}" for n in range(5)]
        for seed in SEEDS for arm in "ABC"][open_replies:])
    form_file = tmp_path / "form.md"
    readers = [tmp_path / "reader1.jsonl", tmp_path / "reader2.jsonl"]
    if not open_replies:
        script("form", "--manifest", manifest, "--rows", rows, "--form", form_file)
        texts = form_file.read_text().split("\n## Reply ")[1:]
        answers = [{"reply": number, "reached": "reaches it" in text} for number, text in enumerate(texts, 1)]
        write_jsonl(readers[0], answers)
        # The second reader also says yes to one reply that the first reader refuses. This reply does not count.
        extra = next(answer["reply"] for answer in answers if not answer["reached"])
        write_jsonl(readers[1], [{**answer, "reached": answer["reached"] or answer["reply"] == extra} for answer in answers])

    result = script("score", "--manifest", manifest, "--rows", rows, "--readers", *readers)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == outcome
    if not open_replies:
        assert f"| All | 20 | 0 | 0 | {3 * reached_tasks} |" in result.stdout
        assert f"| All | 5 | 0 | 0 | {3 * changed_tasks} |" in result.stdout
        assert f"both yes {3 * reached_tasks}, both no {179 - 3 * reached_tasks}, not the same 1" in result.stdout
