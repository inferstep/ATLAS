"""The Phase 0 comparison on synthetic rows and recorded client histories."""
from __future__ import annotations

from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

import pytest

EVAL = Path(__file__).resolve().parents[2] / "scripts" / "eval"
sys.path.insert(0, str(EVAL))
import phase0_compare as compare
import phase0_relay
from grading import Grade


def test_exact_sign_changes() -> None:
    """Ties belong to the upper tail, including zero differences."""
    assert compare.sign_test([1, 1, 1]) == Fraction(1, 8)
    assert compare.sign_test([0, 0]) == 1
    assert compare.sign_test([Fraction(1, 3), Fraction(1, 3), Fraction(-1, 3), 0]) == Fraction(1, 2)


@pytest.mark.parametrize(("passing", "expected", "probabilities", "long_counts", "short_counts"), [
    ("C", "GO", "| 1/16 | 1 | 1 |", "B 0, C 9 | does not hold", "A 0, C 3 | does not hold"),
    ("A", "STOP", "| 1 | 1/16 | 1/16 |", "B 0, C 0 | holds", "A 3, C 0 | holds"),
    ("ABC", "NO DIFFERENCE", "| 1 | 1 | 1 |", "B 9, C 9 | holds", "A 3, C 3 | does not hold"),
])
def test_gate_on_paired_tasks(tmp_path: Path, passing: str, expected: str, probabilities: str,
                              long_counts: str, short_counts: str) -> None:
    """Exercise each gate result through the public command."""
    command = [sys.executable, str(EVAL / "phase0_compare.py")]
    strata = ("short", "medium", "long", "long")
    for arm in "ABC":
        folder = tmp_path / arm
        (folder / "requests").mkdir(parents=True)
        command += [f"--{arm.lower()}", str(folder)]
        grade = "pass" if arm in passing else "fail"
        work = {"kind": "work", "session": "main", "elapsed_s": 1.1, "prompt_tokens": 20,
                "observed": {"outcome": "pass"}, "body": {"messages": []}}
        records = [work, dict(work)]
        if arm == "C" and passing != "ABC":
            records[1].update(elapsed_s=1.3, observed={"outcome": "fail"})
        records.append({"kind": "work", "session": "main", "body": {"messages": []}, "unfinished": True,
                        "observed": records[1]["observed"], "grader_state": "UNCHECKED"})
        if arm != "A":
            records.append({"kind": "engine_call", "prompt_tokens": 17000})
        with (folder / "runs.jsonl").open("w") as rows:
            for (index, stratum), seed in product(enumerate(strata), (3, 4, 5)):
                request_file = f"requests/private-{index}-{seed}.jsonl"
                row = {"task": f"private-{index}", "seed": seed, "stratum": stratum,
                       "messages": 3 if index == 3 else 1, "arm": arm, "suite_sha256": "suite",
                       "model": "model", "context_tokens": 32768, "output_tokens": 4096,
                       "grader_image": {"id": "grader"}, "client_image": {"id": "client"},
                       "driver": {"commit": "clean", "dirty": False}, "status": "ok",
                       "stop": "client_ended",
                       "check": grade, "grade": grade, "obligations": 0, "obligations_met": 0, "wall_s": 8,
                       "requests_file": request_file, "grade_output": "private check output"}
                print(json.dumps(row), file=rows)
                (folder / request_file).write_text("".join(json.dumps(r) + "\n" for r in records))

    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert f"Gate G0: **{expected}**" in result.stdout
    assert probabilities in result.stdout
    assert "private" not in result.stdout + result.stderr
    assert "### Table 1, session scripts" in result.stdout
    assert f"| F1 | Medium and long delivered: {long_counts} |" in result.stdout
    assert f"| F2 | Short delivered: {short_counts} |" in result.stdout
    assert "| F4 |  | moved to Phase 3 |" in result.stdout
    assert "two persons label the failed long runs" in result.stdout
    assert "not measured: the prototype adds no completion note" in result.stdout
    arm_c = next(line for line in result.stdout.splitlines() if line.startswith("| C |"))
    if passing == "ABC":
        assert "| 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |" in arm_c
        assert "| F3 | Mean task difference 0, p = 1 | does not hold |" in result.stdout
        assert "Pooled median seconds: A 1.1, C 1.1, p = 1 | does not hold" in result.stdout
    else:
        assert "| 0 / 0 | 0 / 0 | 0 / 0 | 12 / 1 |" in arm_c
        assert "| F3 | Mean task difference 1, p = 1/16 | holds |" in result.stdout
        assert "| F6 | Pooled median seconds: A 1.1, C 1.2, p = 1/16 | holds |" in result.stdout


@pytest.mark.parametrize(("delivered_by_b", "result", "long_differences"), [
    ((2, 1, 2, 0), "**BELOW**, B below A (p) = 1/16", "[-3, -1]"),
    ((2, 1, 3, 0), "**NOT BELOW**, B below A (p) = 1/8", "[-3, 0]"),
])
def test_two_arms_give_the_result_for_gate_g2_line_5(tmp_path: Path, delivered_by_b: tuple, result: str,
                                                     long_differences: str) -> None:
    """Arm A delivers all three seeds of each task. Arm B delivers only the first seeds of each task."""
    strata = ("short", "medium", "long", "long")
    for arm, delivered in (("a", (3, 3, 3, 3)), ("b", delivered_by_b)):
        (tmp_path / arm).mkdir()
        (tmp_path / arm / "requests").write_text(json.dumps({"kind": "side"}) + "\n")
        with (tmp_path / arm / "runs.jsonl").open("w") as rows:
            for (index, stratum), seed in product(enumerate(strata), range(3)):
                grade = "pass" if seed < delivered[index] else "fail"
                row = {"task": f"private-{index}", "arm": arm.upper(), "seed": seed, "stratum": stratum, "messages": 1,
                       "suite_sha256": "suite", "model": "model", "context_tokens": 32768, "output_tokens": 4096,
                       "grader_image": "grader", "client_image": "client",
                       "driver": {"commit": "clean", "dirty": False},
                       "status": "ok", "grade": grade, "check": grade, "obligations_met": 0, "obligations": 0,
                       "stop": "client_ended", "wall_s": 1, "requests_file": "requests"}
                print(json.dumps(row), file=rows)

    command = [sys.executable, str(EVAL / "phase0_compare.py"), "--a", str(tmp_path / "a"), "--b", str(tmp_path / "b")]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout

    assert "### Table 1, session scripts" in output
    assert f"\nGate G2, line 5: {result}\n" in output
    assert f"| short | [-1] |\n| medium | [-2] |\n| long | {long_differences} |\n" in output
    assert "Gate G0" not in output
    assert "Falsifier" not in output
    assert "private" not in output


def test_counts_across_two_sessions(tmp_path: Path) -> None:
    """Count completed calls and observed grades across two sessions of one run."""
    messages = []
    for index, (name, arguments, answer) in enumerate([
        ("read", '{"path":"f"}', "first"),
        ("read", '{"path": "./f"}', "second"),
        ("edit", '{"path":"f"}', "edited"),
        ("read", '{"path":"f"}', "after edit"),
        ("shell", '{"command":"x","description":"y"}', "output\nExit code: 1"),
        ("shell", '{"description":"y", "command":"x"}', [{"text": "output\nExit code: 1"}]),
        ("other", "bad arguments", '{"error":{"message":"bad"},"content":[]}'),
        ("other", "bad arguments", '{"error":{"message":"bad"},"content":["text"]}'),
        ("shell", "{}", "Exit code: 2\nmore output"),
        ("shell", "{}", None),
    ]):
        call = {"id": str(index), "function": {"name": name, "arguments": arguments}}
        messages.append({"role": "assistant", "tool_calls": [call]})
        if answer is not None:
            messages.append({"role": "tool", "tool_call_id": str(index), "content": answer})
    first = {"kind": "work", "session": "main", "body": {"messages": messages[:4]},
             "observed": {"outcome": "pass"}, "prompt_tokens": 16384, "elapsed_s": 1}
    other = {"kind": "work", "session": "child", "body": {"messages": messages[8:10]},
             "observed": {"outcome": "grader_error"}, "elapsed_s": 2, "prompt_tokens": 16385}
    last = {"kind": "work", "session": "main", "body": {"messages": messages},
            "observed": {"outcome": "fail"}}
    records = [first, other, {"kind": "side", "prompt_tokens": 99999},
               {"kind": "engine_call", "prompt_tokens": 17500}, last]
    row = {"task": "private-counts", "arm": "A", "seed": 1, "stratum": "long", "messages": 3,
           "suite_sha256": "suite", "model": "model", "context_tokens": 32768, "output_tokens": 4096,
           "grader_image": "grader", "client_image": "client",
           "driver": {"commit": "clean", "dirty": False},
           "status": "infra_error", "grade": "unverified", "check": "fail", "obligations_met": 1, "obligations": 4,
           "stop": "client_ended", "wall_s": 8.5, "requests_file": "requests.jsonl"}
    (tmp_path / "runs.jsonl").write_text(json.dumps(row) + "\n")
    (tmp_path / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))

    runs = compare.load_arm(tmp_path, "A", {})
    assert compare.summary_row("A", list(runs.values())) == [
        "A", 1, 0, 1, "0.25", "3", 10, 4, "4 / 4", "1 / 1", "2 / 2", "1 / n/a",
        "16384.5", "16385", 1, "1.5", "8.5", 0, "0", "n/a", 1, 1, 1, 0, 1, 0, 0, 0, "0",
    ]
    assert compare.prompt_tokens(records, "C") == [17500]


@pytest.mark.parametrize(("work_folder", "absolute"), [("/app", "/app/a.py"), (None, "/workspace/a.py")])
def test_a_relative_path_and_its_absolute_path_are_the_same_file(work_folder: str | None, absolute: str) -> None:
    row = {"arm": "A", "stratum": "short", "messages": 1, "status": "ok", "grade": "pass", "check": "pass",
           "obligations_met": 0, "obligations": 0, "stop": "client_ended", "wall_s": 1, "work_folder": work_folder}
    messages = []
    for number, path in enumerate(["a.py", absolute]):
        messages += [
            {"role": "assistant", "tool_calls": [{"id": f"call-{number}", "function": {
                "name": "read", "arguments": json.dumps({"path": path})}}]},
            {"role": "tool", "tool_call_id": f"call-{number}", "content": "text"}]
    records = [{"kind": "work", "session": "main", "body": {"messages": messages}, "observed": {"outcome": "pass"}}]

    run = compare.measure(row, records)

    assert (run.calls, run.reads) == (2, 1)  # two calls, and the second one repeats the first


def test_table_1_gives_the_compute_of_the_model_calls() -> None:
    """Only a record with a call number is a model call. A run that is not delivered also uses compute."""
    row = {"arm": "B", "stratum": "short", "messages": 1, "status": "ok", "grade": "pass", "check": "pass",
           "obligations_met": 0, "obligations": 0, "stop": "client_ended", "wall_s": 1}
    client_request = {"kind": "side", "elapsed_s": 5000, "calls_before": 0}
    title_call = {"kind": "engine_call", "call": 1, "elapsed_s": 600, "completion_tokens": 100}
    work_call = {"kind": "engine_call", "call": 2, "elapsed_s": 1200, "completion_tokens": 900}
    refused_call = {"kind": "engine_call", "refused": "call_limit"}
    passed = compare.measure(row, [client_request, title_call, work_call, refused_call])
    failed = compare.measure({**row, "grade": "fail", "check": "fail"}, [title_call, *[work_call] * 4])

    cells = compare.summary_row("B", [passed, failed])

    # 1,000 and 3,700 tokens. 1,800 and 5,400 seconds are 2 hours, for one delivered run.
    assert cells[17:20] == [4700, "2", "0.5"]


@pytest.mark.parametrize("work_check", [
    {"observed": {"outcome": "grader_error"}},
    {"status": 200, "observed": {"outcome": "pass"}, "grader_state": "UNCHECKED"},
    {"status": 200, "observed": {"outcome": "pass"}},  # A completed work request in an older relay record.
])
def test_gate_keeps_all_pairs_when_workspace_grades_are_missing(tmp_path: Path, capsys, work_check) -> None:
    passed = {"check": "pass", "grade": "pass"}
    failed = {"check": "fail", "grade": "fail", "obligations": 1}
    unchecked = {"grader_state": "UNCHECKED", "grade": "unverified"}
    broken = {"check": "grader_error", "grade": "grader_error", "obligations": 1}
    unknown = {"status": "infra_error", "grade": "unverified"}
    arms = {"A": [passed, failed, unchecked, broken], "B": [unknown, unknown, unchecked, broken], "C": [passed] * 4}

    for arm, outcomes in arms.items():
        folder = tmp_path / arm
        folder.mkdir()
        row = {"arm": arm, "seed": 1, "stratum": "short", "messages": 1, "stop": "client_ended", "status": "ok",
               "suite_sha256": "suite", "model": "model", "context_tokens": 32768, "output_tokens": 4096,
               "grader_image": "grader", "client_image": "client", "driver": {"commit": "clean", "dirty": False},
               "obligations_met": 0, "obligations": 0, "wall_s": 1, "requests_file": "requests"}
        work = dict(kind="work", body={"messages": []}, **work_check)
        (folder / "requests").write_text(json.dumps(work) + "\n")
        with (folder / "runs.jsonl").open("w") as out:
            for task, fields in enumerate(outcomes):
                print(json.dumps({**row, **fields, "task": f"private-{task}"}), file=out)

    assert compare.main(["--a", str(tmp_path / "A"), "--b", str(tmp_path / "B"), "--c", str(tmp_path / "C")]) == 0
    output = capsys.readouterr().out
    arm_a, arm_b = [line for line in output.splitlines() if line.startswith(("| A |", "| B |"))][:2]
    assert arm_a.startswith("| A | 4 | 1 | 1 | 0.5 |")
    assert arm_a.endswith("| 4 | 1 | 2 | 1 | 1 | 1 | 1 | 0 | 0.5 |")
    assert arm_b.startswith("| B | 4 | 0 | 3 | n/a |")
    assert arm_b.endswith("| 0 | 0 | 0 | 0 | 1 | 1 | 2 | n/a |")
    assert "| F3 |  | not measurable: a work observation has no verdict |" in output
    assert "Gate G0: **NO DIFFERENCE**" in output
    assert "| 1/8 | 1 | 1/2 |" in output
    assert "private" not in output


def test_repeated_actions_after_compaction() -> None:
    """A checkpoint drops old messages from the client history during a run."""
    work = []
    for prefix in ("before", "after"):
        messages = []
        if prefix == "after":
            messages.append({"role": "user", "content": "<conversation-checkpoint>summary"})
        for name, arguments, result in [("read", {"path": "f"}, "text"),
                                        ("shell", {"command": "x"}, "Exit code: 1")]:
            call_id = f"{prefix}-{name}"
            call = {"id": call_id, "function": {"name": name, "arguments": json.dumps(arguments)}}
            messages.append({"role": "assistant", "tool_calls": [call]})
            messages.append({"role": "tool", "tool_call_id": call_id, "content": result})
        work.append({"kind": "work", "session": "main", "body": {"messages": messages}})

    calls = compare.tool_calls([work[0], work[0], work[1]])
    assert len(calls) == 4
    assert compare.repeated_calls(calls) == 2
    assert compare.repeated_reads(calls) == 1
    assert compare.repeated_failures(calls) == 1


def test_regression_on_a_session_script() -> None:
    """Introducing a new obligation preserves the credit for earlier work."""
    work = [
        {"observed": {"grader_state": "FAIL", "outcome": "pass", "check": "fail", "output": "first: met"}},
        {"observed": {"grader_state": "UNCHECKED"}},
        {"observed": {"outcome": "grader_error", "check": "grader_error", "output": ""}},
        {"observed": {"outcome": "fail", "check": "fail", "output": "first: met\nsecond: not met"}},
    ]
    assert compare.regressions(work) == (0, 2)

    work.append({"observed": {"outcome": "fail", "check": "fail", "output": "first: not met"}})
    assert compare.regressions(work) == (1, 2)


def test_overlapping_work_requests_keep_the_unchecked_action_separate_from_its_arrival() -> None:
    checks = iter([Grade("pass", ""), Grade("fail", ""), Grade("fail", ""), Grade("fail", "")])

    def copy_workspace():
        snapshot = next(checks)
        return lambda: snapshot

    relay = phase0_relay.Relay("", "", 1, 10, 100, 10, copy_workspace)
    headers = {phase0_relay.SESSION_HEADER: "same"}
    body = {"messages": [], "tools": [{"type": "function"}]}
    first = relay.arrive(phase0_relay.MODEL_ROUTE, headers, body, False)
    second = relay.arrive(phase0_relay.MODEL_ROUTE, headers, body, False)
    relay.observe(first)
    relay.observe(second)

    usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
    for record, message in [(first, {"tool_calls": [{"id": "1"}]}), (second, {"content": "done"})]:
        assert relay.admit(record)
        reply = json.dumps({"choices": [{"message": message}], "usage": usage})
        assert relay.complete(record, 200, reply, 1)
        relay.end_turn(record)
    relay.finish(client_broke=False)

    assert first["observed"]["grader_state"] == "PASS"
    assert first["grader_state"] == "UNCHECKED"
    assert "grade" not in first
    assert second["grader_state"] == "FAIL"
    for record in relay.records:
        compare.validate_request(record)
    assert compare.regressions(relay.records) == (0, 1)


@pytest.mark.parametrize(("outcome", "expected"), [
    ("pass", (0, 0)), ("fail", (1, 0)), ("grader_error", (0, 1)),
])
def test_client_breaks_before_the_relay_admits_the_next_request(monkeypatch, outcome: str, expected: tuple) -> None:
    monkeypatch.setattr(phase0_relay, "FINISH_WAIT_S", 0)
    checks = iter([Grade("pass", ""), Grade(outcome, ""), Grade(outcome, "")])

    def copy_workspace():
        snapshot = next(checks)
        return lambda: snapshot

    relay = phase0_relay.Relay("", "", 1, 10, 100, 10, copy_workspace)
    headers = {phase0_relay.SESSION_HEADER: "same"}
    body = {"messages": [], "tools": [{"type": "function"}]}
    first = relay.arrive(phase0_relay.MODEL_ROUTE, headers, body, False)
    relay.observe(first)
    assert relay.admit(first)
    usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
    reply = json.dumps({"choices": [{"message": {"tool_calls": [{"id": "1"}]}}], "usage": usage})
    assert relay.complete(first, 200, reply, 1)
    relay.end_turn(first)

    second = relay.arrive(phase0_relay.MODEL_ROUTE, headers, body, False)
    relay.observe(second)
    relay.finish(client_broke=True)

    assert second["unfinished"] is True
    assert "call" not in second
    assert "calls_before" not in second
    assert second["grader_state"] == "UNCHECKED"
    assert "grade" not in second
    assert first["grade"] is second["observed"]
    for record in relay.records:
        compare.validate_request(record)
    assert compare.regressions(relay.records) == expected
    for record in relay.records:
        del record["grader_state"]
    assert compare.regressions(relay.records) == expected


@pytest.mark.parametrize(("marker", "value"), [("call", 1), ("calls_before", 0)])
def test_unfinished_admitted_request_still_needs_an_action_grade(marker: str, value: int) -> None:
    work = {"kind": "work", "unfinished": True, "grader_state": "UNCHECKED",
            "observed": {"outcome": "pass"}, marker: value}
    assert compare.regressions([work]) == (0, 1)


def test_a_side_call_cannot_use_its_arrival_grade_as_its_post_action_state() -> None:
    side = {"kind": "side", "grader_state": "UNCHECKED", "observed": {"check": "pass", "grader_state": "PASS"}}
    compare.validate_request(side)
    with pytest.raises(compare.GradeRecordError, match="post-action"):
        compare.validate_request(dict(side, grader_state="PASS"))


@pytest.mark.parametrize(("change", "missing", "message"), [
    ({"model": "other"}, "", "differs in model"),
    ({"grader_state": "UNCHECKED"}, "", "disagrees with the recorded check"),
    ({"check": "fail"}, "", "passing delivery lacks a passing final check"),
    ({"driver": {"commit": "other", "dirty": False}}, "", "differs in driver commit"),
    ({}, "run", "different sets of tasks and seeds"),
    ({"seed": 3}, "", "duplicate task and seed"),
    ({"driver": {"commit": "clean", "dirty": True}}, "", "dirty driver"),
    ({"arm": "A"}, "", "another arm"),
    ({}, "file", "missing or unreadable arm C request file"),
])
def test_refuses_incomparable_folders(tmp_path: Path, capsys: pytest.CaptureFixture, change: dict,
                                      missing: str, message: str) -> None:
    """Each refusal identifies the problem without exposing private inputs."""
    args = []
    for arm in "ABC":
        folder = tmp_path / arm
        folder.mkdir()
        args += [f"--{arm.lower()}", str(folder)]
        row = {"task": "private-id", "arm": arm, "seed": 3, "stratum": "short", "messages": 1,
               "suite_sha256": "suite", "model": "model", "context_tokens": 32768, "output_tokens": 4096,
               "grader_image": "grader", "client_image": "client",
               "driver": {"commit": "clean", "dirty": False},
               "status": "ok", "grade": "pass", "check": "pass", "obligations_met": 0, "obligations": 0,
               "stop": "client_ended", "wall_s": 1, "requests_file": "private-requests"}
        rows = [row, dict(row, seed=4)]
        if arm == "C":
            rows[1].update(change)
            if missing == "run":
                rows.pop()
        (folder / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        if arm != "C" or missing != "file":
            (folder / "private-requests").write_text(json.dumps({"kind": "side"}) + "\n")

    assert compare.main(args) != 0
    captured = capsys.readouterr()
    assert message in captured.err
    assert captured.out == ""
    assert "private" not in captured.err


@pytest.mark.parametrize(("budget", "code", "error"), [
    ("all_tokens", 0, ""),
    ("generated_tokens", 2, "arm B differs in budget\n"),
])
def test_a_row_with_no_budget_field_matches_only_the_limit_of_all_tokens(tmp_path: Path, capsys: pytest.CaptureFixture,
                                                                         budget: str, code: int, error: str) -> None:
    """Arm A has an older row with no budget field. Arm B names its budget."""
    old_row = {"task": "private-id", "arm": "A", "seed": 3, "stratum": "short", "messages": 1,
               "suite_sha256": "suite", "model": "model", "context_tokens": 32768, "output_tokens": 4096,
               "grader_image": "grader", "client_image": "client", "driver": {"commit": "clean", "dirty": False},
               "status": "ok", "grade": "pass", "check": "pass", "obligations_met": 0, "obligations": 0,
               "stop": "client_ended", "wall_s": 1, "requests_file": "requests"}
    for folder, row in (("a", old_row), ("b", dict(old_row, arm="B", budget=budget))):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "runs.jsonl").write_text(json.dumps(row) + "\n")
        (tmp_path / folder / "requests").write_text(json.dumps({"kind": "side"}) + "\n")

    assert compare.main(["--a", str(tmp_path / "a"), "--b", str(tmp_path / "b")]) == code
    assert capsys.readouterr().err == error
