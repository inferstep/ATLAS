"""The inputs and the registered rules of the verifier bench: scripts/eval/verifier_bench_inputs.py,
verifier_bench_rules.py and phase0_replay.py. No test uses a model, an engine, docker or a GPU.

The fixture tests/fixtures/verifier-bench holds three synthetic runs of a toy task (answer.txt must hold 42):
- t1-A-s1: one client session and two user messages.
  1 a side call (a title).
  2 a write. The check fails when request 2 arrives and passes when request 3 arrives.
  3 a text reply, graded at its end. The check fails on the obligation of message 2, which the client did not get yet.
  4 an edit, for message 2. The check after it gave no verdict (a grader error).
  5 a text reply with no check after it.
  6 a reply that the relay withheld at the token limit.
  7 refused: no token was left.
- t2-A-s1: 1 a shell command, graded when request 2 arrived (a fail). 2 a write, and then the client ended,
  so only the final work folder graded it.
- t3-A-s1: two client sessions in one work folder.
"""
import json
import math
import re
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import phase0_replay
import verifier_bench_inputs as inputs
import verifier_bench_inventory as inventory
import verifier_bench_result as tables
import verifier_bench_rules as rules
import verifier_bench_scores as scores
import verifier_step_screen as screen
from phase0_relay import REFUSAL_TEXT

FIXTURE = REPO / "tests" / "fixtures" / "verifier-bench"


def test_only_a_conclusive_grade_at_the_correct_point_gives_a_label(tmp_path, capsys):
    labels = tmp_path / "labels.jsonl"

    assert inputs.main([str(FIXTURE), "--labels", str(labels)]) == 0

    summary = json.loads(capsys.readouterr().out)
    assert (summary["labelled"], summary["pass"], summary["fail"]) == (3, 2, 1)
    assert summary["no_label"] == {
        inputs.SIDE_CALL: 1,      # t1 request 1
        inputs.GRADER_ERROR: 1,   # t1 request 4
        inputs.UNCHECKED: 1,      # t1 request 5
        inputs.NOT_DELIVERED: 1,  # t1 request 6
        inputs.REFUSED: 1,        # t1 request 7
        inputs.RUN_END: 1,        # t2 request 2
        inputs.SHARED_FOLDER: 2,  # t3 requests 1 and 2
    }
    items = {(item["run"], item["request"]): item for item in map(json.loads, labels.read_text().splitlines())}
    assert sorted(items) == [("t1-A-s1", 2), ("t1-A-s1", 3), ("t2-A-s1", 1)]
    # The write changed the grade: the check failed before it and passed after it.
    assert (items["t1-A-s1", 2]["before"], items["t1-A-s1", 2]["label"], items["t1-A-s1", 2]["write"]) == (
        "fail", "pass", True)
    # A replay that stops after request 1 gives the work folder before the write.
    assert items["t1-A-s1", 2]["pre_write_stop_after"] == 1
    # Only the obligations of message 1 count for request 3, so the failed check gives a pass.
    assert items["t1-A-s1", 3]["label"] == "pass"
    assert items["t2-A-s1", 1]["label"] == "fail"


def test_a_request_file_outside_the_records_folder_is_refused(tmp_path):
    records = tmp_path / "records"
    records.mkdir()
    (tmp_path / "outside.jsonl").write_text("")
    (records / "runs.jsonl").write_text(json.dumps({"run": "t1-A-s1", "requests_file": "../outside.jsonl"}) + "\n")

    with pytest.raises(ValueError, match="is outside"):
        inputs.read_records(records)


def test_a_score_at_the_threshold_delivers():
    at = {"good": True, "score": -6.97, "gated": False, "failure_signs": 0}

    assert not rules.sent_on(at)
    assert rules.sent_on(dict(at, score=-6.9701))
    assert rules.sent_on(dict(at, score=None))
    assert rules.sent_on(dict(at, score=5.0, gated=True))


def test_the_score_reads_yes_and_no_from_the_top_tokens():
    both_words = [{"token": "Yes", "logprob": math.log(0.6)}, {"token": " yes", "logprob": math.log(0.2)},
                  {"token": "no", "logprob": math.log(0.1)}, {"token": "maybe", "logprob": math.log(0.05)}]
    assert rules.score(both_words) == pytest.approx(math.log(0.8 / 0.1))

    # "no" is not in the list, so it gets the probability of the last token of the list.
    only_yes = [{"token": "yes", "logprob": math.log(0.9)}, {"token": "maybe", "logprob": math.log(0.01)}]
    assert rules.score(only_yes) == pytest.approx(math.log(0.9 / 0.01))

    assert rules.score([{"token": "maybe", "logprob": 0.0}]) is None


def test_only_a_tool_call_after_a_tool_result_gets_the_step_statement():
    assert rules.statement(is_tool_call=True, after_tool_result=True) == rules.STEP_STATEMENT
    assert rules.statement(is_tool_call=True, after_tool_result=False) == rules.RESULT_STATEMENT
    assert rules.statement(is_tool_call=False, after_tool_result=True) == rules.RESULT_STATEMENT


def test_a_tie_at_the_top_is_a_random_choice_and_a_missing_score_ranks_last():
    assert rules.chosen_share([(2.0, True), (2.0, False), (1.0, True)]) == 0.5
    assert rules.chosen_share([(rules.rank_key(None), True), (rules.rank_key(-20.0), False)]) == 0.0
    assert rules.chosen_share([(rules.rank_key(None), True), (rules.rank_key(None), False)]) == 0.5


def test_no_gap_between_random_and_the_oracle_gives_no_verdict():
    assert rules.gap_closed(arm=2.0, random=1.0, oracle=5.0) == 0.25
    assert rules.gap_closed(arm=3.0, random=3.0, oracle=3.0) is None
    assert rules.selection_decision(None, 0.10, transfer_gain=0.5) == rules.NO_VERDICT
    assert rules.selection_decision(0.50, None, transfer_gain=0.5) == rules.NO_VERDICT


def test_the_selection_needs_a_quarter_of_the_gap_above_the_baselines_and_half_of_that_on_t4():
    assert rules.selection_decision(0.35, 0.10, transfer_gain=0.125) == rules.PASS
    assert rules.selection_decision(0.35, 0.10, transfer_gain=0.124) == rules.FAIL
    assert rules.selection_decision(0.349, 0.10, transfer_gain=1.0) == rules.FAIL
    assert rules.selection_decision(0.35, 0.10) == rules.NO_VERDICT  # no measure on T4 is never a pass


def output(good, score, failure_signs=0):
    return {"good": good, "score": score, "gated": False, "failure_signs": failure_signs}


def test_the_route_passes_at_each_limit_of_step_b():
    # 100 good outputs: the verifier sends 5 (5 %); the free facts send the same 5 at one failure sign.
    good = [output(True, 0.0)] * 95 + [output(True, -10.0, failure_signs=1)] * 5
    # 10 bad outputs: the verifier sends 3 (30 %), the free facts send 2 (20 %): 10 points less.
    bad = [output(False, -10.0)] * 3 + [output(False, 0.0, failure_signs=1)] * 2 + [output(False, 0.0)] * 5

    result = rules.route_decision(good + bad, transfer_advantage=0.05)

    assert (result["good_sent"], result["bad_sent"], result["free_facts_bad_sent"]) == (0.05, 0.3, 0.2)
    assert round(result["delivered_good"], 3) == 0.931  # 95 of the 102 outputs at or above the threshold
    assert result["decision"] == rules.PASS
    assert rules.route_decision(good + bad, transfer_advantage=0.049)["decision"] == rules.FAIL
    assert rules.route_decision(good + bad)["decision"] == rules.NO_VERDICT
    one_more_good_sent = good[:94] + [output(True, -10.0)] + good[95:]
    assert rules.route_decision(one_more_good_sent + bad, transfer_advantage=1.0)["decision"] == rules.FAIL
    assert rules.route_decision(good, transfer_advantage=1.0)["decision"] == rules.NO_VERDICT  # no bad output


def test_the_route_fails_when_the_verifier_sends_29_percent_of_the_bad_outputs():
    # 1,000 good outputs: the verifier and the free facts send the same 50 (5 %).
    good = [output(True, 0.0)] * 950 + [output(True, -10.0, failure_signs=1)] * 50
    # 100 bad outputs: the verifier sends 29 (29 %), the free facts send 19 (19 %): 10 points less.
    bad = [output(False, -10.0)] * 29 + [output(False, 0.0, failure_signs=1)] * 19 + [output(False, 0.0)] * 52

    result = rules.route_decision(good + bad, transfer_advantage=1.0)

    assert (result["good_sent"], result["bad_sent"], result["free_facts_bad_sent"]) == (0.05, 0.29, 0.19)
    assert round(result["delivered_good"], 3) == 0.93  # 950 of the 1,021 outputs at or above the threshold
    assert result["decision"] == rules.FAIL


def test_the_route_fails_when_the_verifier_sends_9_points_more_bad_outputs_than_the_free_facts():
    # 1,000 good outputs: the verifier and the free facts send the same 50 (5 %).
    good = [output(True, 0.0)] * 950 + [output(True, -10.0, failure_signs=1)] * 50
    # 100 bad outputs: the verifier sends 30 (30 %), the free facts send 21 (21 %): 9 points less.
    bad = [output(False, -10.0)] * 30 + [output(False, 0.0, failure_signs=1)] * 21 + [output(False, 0.0)] * 49

    result = rules.route_decision(good + bad, transfer_advantage=1.0)

    assert (result["good_sent"], result["bad_sent"], result["free_facts_bad_sent"]) == (0.05, 0.3, 0.21)
    assert round(result["advantage"], 3) == 0.09
    assert round(result["delivered_good"], 3) == 0.931  # 950 of the 1,020 outputs at or above the threshold
    assert result["decision"] == rules.FAIL


def test_the_route_fails_when_89_percent_of_the_delivered_outputs_are_good():
    # 89 good outputs at the threshold score: the verifier delivers them; no output has a failure sign, so the free facts send none.
    good = [output(True, rules.THRESHOLD)] * 89
    # 20 bad outputs: the verifier sends 9 (45 %) and delivers 11.
    bad = [output(False, -10.0)] * 9 + [output(False, 0.0)] * 11

    result = rules.route_decision(good + bad, transfer_advantage=1.0)

    assert (result["good_sent"], result["bad_sent"], result["free_facts_bad_sent"]) == (0.0, 0.45, 0.0)
    assert result["delivered_good"] == 0.89  # 89 of the 100 outputs at or above the threshold
    assert result["decision"] == rules.FAIL


def test_the_inventory_sorts_a_run_by_its_full_replay(tmp_path):
    stored, replay = tmp_path / "A", tmp_path / "replay"
    request = {"kind": "work", "request": 1, "call": {},
               "body": {"messages": [{"role": "system", "content": "Today is day 1."}, {"role": "user", "content": "Go."}]}}
    replayed = dict(request, body={"messages": [{"role": "system", "content": "Today is day 2."},
                                                {"role": "user", "content": "Go."}]})
    for folder, line in ((stored, request), (replay, replayed)):
        (folder / "requests").mkdir(parents=True)
        (folder / "requests" / "r1.jsonl").write_text(json.dumps(line) + "\n")
        (folder / "workspaces" / "r1").mkdir(parents=True)
        (folder / "workspaces" / "r1" / "answer.txt").write_text("42")

    assert inventory.replay_result(stored, replay, "r1") == "replays: only the system message differs"

    (replay / "workspaces" / "r1" / "answer.txt").write_text("41")
    assert inventory.replay_result(stored, replay, "r1") == "replays, but these differ: final work folder"

    (replay / "requests" / "r1.jsonl").write_text("")  # the relay stopped the replay before its first work request
    assert inventory.replay_result(stored, replay, "r1") == inventory.NO_REPLAY


def test_the_turn_shows_the_task_the_earlier_steps_and_the_answer():
    messages = [{"role": "system", "content": "rules of the client"},
                {"role": "user", "content": "Write answer.txt containing 42."},
                {"role": "assistant", "content": "", "tool_calls": [
                    {"id": "c1", "function": {"name": "bash", "arguments": '{"command": "ls"}'}}]},
                {"role": "tool", "tool_call_id": "c1", "content": "README\nsrc\n"}]
    output = {"content": "I write the file.", "tool_calls": [
        {"function": {"name": "write", "arguments": '{"filePath": "answer.txt", "content": "42"}'}}]}

    assert rules.turn_text(messages, output) == (
        "Task:\nWrite answer.txt containing 42.\n\n"
        "Actions and results so far (the last 1 of 1 steps):\n"
        '1. {"name": "bash", "arguments": {"command": "ls"}} -> README | src\n\n'
        "Answer:\nI write the file.\n"
        'The assistant calls a tool: {"name": "write", "arguments": {"filePath": "answer.txt", "content": "42"}}')
    assert rules.turn_text(messages[:2], {"content": "Done."}, with_text=False) == (
        "Task:\nWrite answer.txt containing 42.\n\nThe assistant gave one reply. It did no other work.\n\nAnswer:\n")


def test_the_stand_in_engine_gives_the_stored_replies_in_order_until_the_stop():
    stored = [{"request": 1, "kind": "side", "call": 1, "status": 200, "reply": "side 1"},
              {"request": 2, "kind": "work", "call": 2, "status": 200, "reply": "work 2"},
              {"request": 3, "kind": "work", "call": 3, "status": 200, "reply": "work 3"},
              {"request": 4, "kind": "work", "refused": "call_limit"}]
    engine = phase0_replay.StoredEngine(stored, stop_after=2)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{engine.server_port}"

    def post(body):
        request = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode())
        with urllib.request.urlopen(request) as reply:
            return reply.read().decode()

    try:
        with urllib.request.urlopen(url + "/props") as reply:
            assert json.load(reply) == {"total_slots": 1}
        assert post({"tools": [{}]}) == "work 2"
        assert post({}) == "side 1"
        assert REFUSAL_TEXT in post({"tools": [{}]})  # request 3 comes after the stop
    finally:
        engine.shutdown()
        engine.server_close()


def test_the_replay_comparison_names_the_requests_that_differ():
    def record(number, tool_result, observed, grade):
        return {"request": number, "kind": "work", "call": number,
                "body": {"messages": [{"role": "system", "content": "today"}, {"role": "tool", "content": tool_result}]},
                "observed": {"outcome": observed, "check": observed, "reason": ""},
                "grade": {"outcome": grade, "check": grade, "reason": ""}}
    stored = [record(1, "a", "fail", "pass"), record(2, "b", "pass", "pass"), record(3, "c", "pass", "fail")]
    replayed = [record(1, "a", "fail", "pass"), record(2, "B", "pass", "fail"), record(3, "c", "fail", "pass")]

    result = phase0_replay.compare(stored, replayed, stop_after=2)

    assert result["messages_differ"] == [2]
    assert result["roles_of_differing_messages"] == {"tool": 1}
    assert result["grade_differ"] == [2]  # request 3 comes after the stop, so only its arrival check counts
    assert result["observed_differ"] == [3]


# The scores of step B: scripts/eval/verifier_bench_scores.py.

def a_request(*steps) -> list:
    """The messages of a request: one user message, then one tool call and its result for each (tool, result)."""
    messages = [{"role": "user", "content": "Fix the test."}]
    for number, (tool, result) in enumerate(steps):
        messages.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call-{number}", "type": "function", "function": {"name": tool, "arguments": "{}"}}]})
        messages.append({"role": "tool", "tool_call_id": f"call-{number}", "content": result})
    return messages


TEXT_OUTPUT = {"content": "Done.", "tool_calls": []}
WRITE_OUTPUT = {"content": "", "tool_calls": [{"id": "call-w", "type": "function",
                                                "function": {"name": "write", "arguments": "{}"}}]}


def test_each_free_fact_sign_adds_one():
    # Sign 1, sign 3 (the word "error") and one failed call.
    assert scores.free_facts(a_request(("read", '{"error": "no such file"}')), TEXT_OUTPUT) == 3
    # Sign 2 and one failed call. A result with no "Exit code" line has the exit code 0.
    assert scores.free_facts(a_request(("shell", "1 test ran\nExit code: 2")), TEXT_OUTPUT) == 2
    assert scores.free_facts(a_request(("shell", "1 test ran")), TEXT_OUTPUT) == 0
    # Sign 3 alone, in any case.
    assert scores.free_facts(a_request(("read", "a TRACEBACK in the log")), TEXT_OUTPUT) == 1
    # Sign 4: a change with no shell call after it, in the turn or in the output.
    assert scores.free_facts(a_request(("write", "Wrote file successfully.")), TEXT_OUTPUT) == 1
    assert scores.free_facts(a_request(("write", "Wrote file successfully."), ("shell", "ok")), TEXT_OUTPUT) == 0
    assert scores.free_facts(a_request(("shell", "ok")), WRITE_OUTPUT) == 1


def test_the_free_facts_count_each_failed_call_of_the_turn_only():
    two_failed_shell_calls = a_request(("shell", "Exit code: 1"), ("shell", "Exit code: 1"), ("read", "fine"))

    # Sign 2 (the last shell result failed) and two failed calls.
    assert scores.free_facts(two_failed_shell_calls, TEXT_OUTPUT) == 3
    # The turn starts after the last user message.
    assert scores.free_facts(two_failed_shell_calls + [{"role": "user", "content": "Go on."}], TEXT_OUTPUT) == 0


def test_the_gate_reads_the_last_shell_result_after_the_last_change():
    assert scores.gate(a_request(("write", "ok"), ("shell", "Exit code: 1")))
    assert not scores.gate(a_request(("write", "ok"), ("shell", "Exit code: 1"), ("shell", "1 passed")))
    assert not scores.gate(a_request(("shell", "Exit code: 1"), ("edit", "ok"), ("shell", "1 passed")))
    # No shell call after the change, or no change in the turn: no checked fact.
    assert not scores.gate(a_request(("shell", "Exit code: 1"), ("edit", "ok")))
    assert not scores.gate(a_request(("shell", "Exit code: 1")))


def test_the_self_check_request_is_the_registered_one():
    messages = a_request(("shell", "1 passed"))

    body = scores.self_check_body("self-check-text", messages, TEXT_OUTPUT)

    question = rules.QUESTION.format(turn=rules.turn_text(messages, TEXT_OUTPUT, with_text=True),
                                     statement=rules.RESULT_STATEMENT)
    assert body == {"messages": [{"role": "user", "content": question}], "max_tokens": 1, "temperature": 0,
                    "logprobs": True, "top_logprobs": 5000, "chat_template_kwargs": {"enable_thinking": False}}
    calls_only = scores.self_check_body("self-check-calls", messages, TEXT_OUTPUT)["messages"][0]["content"]
    assert calls_only.startswith(rules.turn_text(messages, TEXT_OUTPUT, with_text=False))
    assert "Done." not in calls_only
    control = scores.self_check_body("control", messages, WRITE_OUTPUT)["messages"][0]["content"]
    assert control == f"Task:\nFix the test.\n\nStatement: {rules.STEP_STATEMENT}\nIs the statement true? " \
                      "Answer with one word: yes or no."


def test_a_self_check_reply_gives_the_score_and_a_refused_request_gives_no_score():
    replies = [(200, {"choices": [{"logprobs": {"content": [{"top_logprobs": [
                   {"token": "No", "logprob": math.log(0.75)}, {"token": " yes", "logprob": math.log(0.25)}]}]}}]}),
               (400, {"error": {"message": "the request exceeds the context"}})]

    class Engine(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            status, body = replies.pop(0)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Engine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    engine = f"http://127.0.0.1:{server.server_port}"
    try:
        scored = scores.self_check(engine, "key", {})
        refused = scores.self_check(engine, "key", {})
    finally:
        server.shutdown()

    assert scored == {"value": pytest.approx(math.log(0.25 / 0.75)), "yes_no": pytest.approx(1.0), "top_20": True}
    assert refused == {"value": None, "reason": "engine status 400"}


def test_a_stream_gives_the_whole_output():
    reply = "\n\n".join("data: " + json.dumps(part) for part in [
        {"choices": [{"delta": {"content": "I write "}}]},
        {"choices": [{"delta": {"content": "it.", "tool_calls": [
            {"index": 0, "id": "call-1", "function": {"name": "write", "arguments": '{"filePath": '}}]}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": '"a.txt"}'}}]}}]},
    ]) + "\n\ndata: [DONE]"

    assert scores.stored_output(reply) == {"content": "I write it.", "tool_calls": [
        {"id": "call-1", "type": "function", "function": {"name": "write", "arguments": '{"filePath": "a.txt"}'}}]}


def test_the_coverage_check_finds_a_missing_and_a_repeated_key(tmp_path):
    lines = [{"run": "r", "request": 1, "value": 2, "at": "2026-12-11T10:00:00+00:00"},
             {"run": "r", "request": 1, "value": 2, "at": "2026-12-11T10:00:01+00:00"},
             {"run": "r", "request": 9, "value": None, "reason": "engine status 400", "at": "2026-12-11T10:00:02+00:00"}]
    (tmp_path / "free-facts.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))

    report = scores.check([("r", 1), ("r", 2)], tmp_path)["free-facts"]

    assert (report["rows"], report["missing"], report["other"], report["repeated"]) == (3, 1, 1, 1)
    assert report["null"] == {"engine status 400": 1}
    assert report["first_score"] == "2026-12-11T10:00:00+00:00"


def test_a_stopped_run_continues_from_the_saved_keys(tmp_path):
    path = tmp_path / "gate.jsonl"
    saved = {"run": "r", "request": 1, "value": True, "at": "2026-12-11T10:00:00+00:00"}
    path.write_text(json.dumps(saved) + "\n")
    turns = [("r", 1, a_request(), TEXT_OUTPUT), ("r", 2, a_request(), TEXT_OUTPUT)]
    asked = []

    scores.score_file(path, turns, lambda messages, output: asked.append(output) or {"value": False})

    lines = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(asked) == 1
    assert lines[0] == saved
    assert [(line["run"], line["request"], line["value"]) for line in lines] == [("r", 1, True), ("r", 2, False)]


def test_the_scores_do_not_change_when_the_labels_change(tmp_path):
    _, _, labels = inputs.read_records(FIXTURE)
    changed = [dict(item, label="fail" if item["label"] == "pass" else "pass", before=None, write=not item["write"],
                    tools=[]) for item in labels]
    score_lines = []
    for name, items in (("labels", labels), ("changed", changed)):
        label_file = tmp_path / f"{name}.jsonl"
        label_file.write_text("".join(json.dumps(item) + "\n" for item in items))
        for arm in ("free-facts", "gate"):
            assert scores.main(["score", arm, str(FIXTURE), str(label_file), str(tmp_path / name)]) == 0
        score_lines.append([{key: value for key, value in json.loads(line).items() if key != "at"}
                            for arm in ("free-facts", "gate")
                            for line in (tmp_path / name / f"{arm}.jsonl").read_text().splitlines()])

    assert score_lines[0] == score_lines[1]
    assert [line["value"] for line in score_lines[0]] == [1, 1, 0, False, False, False]


def test_step_b_gates_arm_h_and_reads_only_the_outputs_with_the_result_statement(tmp_path):
    keys = [("r", 1), ("r", 2), ("r", 3), ("r", 4)]
    labels = [{"run": "r", "request": 1, "label": "pass", "tools": [], "after_tool_result": True},
              {"run": "r", "request": 2, "label": "fail", "tools": [], "after_tool_result": True},
              {"run": "r", "request": 3, "label": "fail", "tools": [], "after_tool_result": True},
              {"run": "r", "request": 4, "label": "pass", "tools": ["read"], "after_tool_result": True}]
    values = {"self-check-text": [0.0, -9.0, 0.0, -9.0], "self-check-calls": [0.0, 0.0, 0.0, 0.0],
              "gate": [False, False, True, False], "free-facts": [0, 0, 0, 0]}
    for arm, arm_values in values.items():
        (tmp_path / f"{arm}.jsonl").write_text("".join(
            json.dumps({"run": run, "request": request, "value": value}) + "\n"
            for (run, request), value in zip(keys, arm_values)))
    (tmp_path / "labels.jsonl").write_text("".join(json.dumps(item) + "\n" for item in labels))

    result = scores.decide(tmp_path / "labels.jsonl", tmp_path)

    # Request 4 is a middle step. The gate sends on request 3, so arm h sends both bad outputs.
    assert (result["outputs"], result["good"]) == (3, 1)
    assert (result["arm h"]["good_sent"], result["arm h"]["bad_sent"]) == (0.0, 1.0)
    assert result["self-check alone"]["bad_sent"] == 0.5
    assert result["arm h, tool calls only"]["bad_sent"] == 0.5
    # Requests 1 and 3 have a score at or above the threshold. Each count is [part, whole].
    assert result["arm h"]["counts"] == {"good_sent": [0, 1], "bad_sent": [2, 2], "free_facts_bad_sent": [0, 2],
                                         "delivered_good": [1, 2]}
    assert result["arm h, tool calls only"]["counts"]["delivered_good"] == [1, 3]


# The jobs of the stored replies: scripts/eval/verifier_bench_inputs.py.

def a_reply(content, *calls) -> str:
    """A stored reply: its text and its tool calls, each as (id, name, arguments)."""
    return json.dumps({"choices": [{"message": {"content": content, "tool_calls": [
        {"index": index, "id": call_id, "function": {"name": name, "arguments": arguments}}
        for index, (call_id, name, arguments) in enumerate(calls)]}}]})


def test_the_summary_prompts_are_the_prompts_of_the_proxy():
    go = (REPO / "services/proxy/internal/endpoint/profiles/compaction.go").read_text()
    prompts = go.split("SummaryPrompts: []string{")[1].split("}")[0]

    assert tuple(re.findall(r'"(.+)",', prompts)) == inputs.SUMMARY_PROMPTS


def test_a_reply_to_a_summary_prompt_is_a_summary():
    work = {"role": "user", "content": "Write answer.txt containing 42."}
    for prompt in ("You MUST summarize the conversation above.",
                   "Update the existing checkpoint in the conversation above with the new facts.",
                   "The previous response did not fill in the required summary template. Try again."):
        record = {"body": {"messages": [work, {"role": "user", "content": prompt}]},
                  "reply": a_reply("Goal: answer.txt holds 42."), "finish_reason": "stop"}
        assert inputs.job_of(record) == "summary"
        # The request decides the job, so a summary that stops at the output limit is also a summary.
        assert inputs.job_of(dict(record, finish_reason="length")) == "summary"
        # An older summary prompt does not decide the job.
        later = {"messages": record["body"]["messages"] + [work]}
        assert inputs.job_of(dict(record, body=later)) == "claim"


def test_a_reply_that_stops_at_the_output_limit_is_a_cut_reply():
    messages = [{"role": "user", "content": "Write answer.txt containing 42."}]
    cut_text = {"body": {"messages": messages}, "reply": a_reply("I write the"), "finish_reason": "length"}
    cut_call = {"body": {"messages": messages}, "reply": a_reply("", ("c1", "write", '{"content": "4')),
                "finish_reason": "length"}

    assert inputs.job_of(cut_text) == "cut reply"
    assert inputs.job_of(cut_call) == "cut reply"


def test_a_reply_with_a_tool_call_is_a_middle_step():
    record = {"body": {"messages": [{"role": "user", "content": "Write answer.txt containing 42."}]},
              "reply": a_reply("I look at the folder.", ("c1", "bash", '{"command": "ls"}')),
              "finish_reason": "tool_calls"}

    assert inputs.job_of(record) == "middle step"


def test_a_text_reply_that_stops_by_itself_is_a_claim():
    record = {"body": {"messages": [{"role": "user", "content": "Write answer.txt containing 42."}]},
              "reply": a_reply("answer.txt holds 42."), "finish_reason": "stop"}

    assert inputs.job_of(record) == "claim"


def test_a_reply_with_no_text_and_no_call_is_an_empty_reply():
    record = {"body": {"messages": [{"role": "user", "content": "Write answer.txt containing 42."}]},
              "reply": a_reply(" \n"), "finish_reason": "stop"}

    assert inputs.job_of(record) == "empty reply"


def test_a_call_that_holds_the_markup_of_a_second_call_is_two_calls():
    with_the_end_of_the_first = a_reply("", (
        "c1", "bash", '{"command": "ls"}<tool_call|>\n<|tool_call>call:read{"filePath": "answer.txt"}'))
    without_it = a_reply("", ("c1", "bash", '{"command": "ls"}<|tool_call>call:read{"filePath": "answer.txt"}'))
    one_call = a_reply("", ("c1", "bash", '{"command": "ls"}'))

    two_calls = [("c1", "bash", '{"command": "ls"}'), (None, "read", '{"filePath": "answer.txt"}')]
    assert inputs.tool_calls(with_the_end_of_the_first) == two_calls
    assert inputs.tool_calls(without_it) == two_calls
    assert inputs.tool_calls(one_call) == [("c1", "bash", '{"command": "ls"}')]


def test_the_label_of_a_claim_is_the_grade_of_the_work_folder(tmp_path, capsys):
    claim = {"request": 1, "kind": "work", "session": "ses-1", "status": 200, "finish_reason": "stop",
             "body": {"messages": [{"role": "user", "content": "Write answer.txt containing 42."}]},
             "reply": a_reply("answer.txt holds 42.")}
    (tmp_path / "runs.jsonl").write_text(
        '{"run": "r1", "task": "t1", "seed": 1, "status": "ok", "grade": "pass", "requests_file": "r1.jsonl"}\n'
        '{"run": "r2", "task": "t1", "seed": 2, "status": "ok", "grade": "fail", "requests_file": "r2.jsonl"}\n')
    (tmp_path / "r1.jsonl").write_text(json.dumps(dict(claim, grade={"check": "pass", "outcome": "pass"})) + "\n")
    (tmp_path / "r2.jsonl").write_text(json.dumps(dict(claim, grade={"check": "fail", "outcome": "fail"})) + "\n")

    assert inputs.main([str(tmp_path), "--jobs", str(tmp_path / "jobs.jsonl")]) == 0

    assert [json.loads(line) for line in (tmp_path / "jobs.jsonl").read_text().splitlines()] == [
        {"run": "r1", "task": "t1", "request": 1, "job": "claim", "label": "good", "double_call": False, "in_t3": True},
        {"run": "r2", "task": "t1", "request": 1, "job": "claim", "label": "bad", "double_call": False, "in_t3": True}]
    assert json.loads(capsys.readouterr().out)["t3_jobs"] == {"claim": {"good": 1, "bad": 1}}


def test_the_label_of_a_middle_step_is_the_step_rule_and_not_the_grade_of_the_folder():
    task = {"role": "user", "content": "Write answer.txt containing 42."}
    not_done_yet = {"check": "fail", "outcome": "fail"}
    step = {"request": 1, "kind": "work", "session": "ses-1", "status": 200, "finish_reason": "tool_calls",
            "body": {"messages": [task]}, "reply": a_reply("", ("c1", "bash", '{"command": "ls"}')), "grade": not_done_yet}

    def label(run_grade, result):
        result_of_the_call = {"role": "tool", "tool_call_id": "c1", "content": result}
        next_request = {"request": 2, "kind": "work", "session": "ses-1", "observed": not_done_yet,
                        "body": {"messages": [task, result_of_the_call]}}
        row = {"run": "r1", "task": "t1", "status": "ok", "grade": run_grade}
        return inputs.reply_jobs(row, [step, next_request])[0]["label"]

    assert label("pass", "notes.txt") == "good"
    assert label("pass", '{"error": {"type": "tool.execution", "message": "no such folder"}}') == "bad"
    assert label("fail", "notes.txt") == screen.RUN_NOT_PASSED


def test_the_label_of_a_summary_tells_if_the_client_accepted_it():
    summary = {"request": 1, "kind": "work", "session": "ses-1", "status": 200, "finish_reason": "stop",
               "body": {"messages": [{"role": "user", "content": "You MUST summarize the conversation above."}]},
               "reply": a_reply("Goal: answer.txt holds 42."), "grade": {"check": "fail", "outcome": "fail"}}
    row = {"run": "r1", "task": "t1", "status": "ok", "grade": "fail"}

    def label(*next_prompt):
        later = [{"request": 2, "kind": "work", "session": "ses-1",
                  "body": {"messages": [{"role": "user", "content": prompt}]}} for prompt in next_prompt]
        return inputs.reply_jobs(row, [summary, *later])[0]["label"]

    assert label("Continue with the work.") == "good"
    assert label("The previous response did not fill in the required summary template. Try again.") == "bad"
    assert label() == inputs.NO_ANSWER


def test_a_cut_reply_and_an_empty_reply_have_no_label():
    cut = {"request": 1, "kind": "work", "session": "ses-1", "status": 200, "finish_reason": "length",
           "body": {"messages": [{"role": "user", "content": "Write answer.txt containing 42."}]},
           "reply": a_reply("I write the"), "grade": {"check": "pass", "outcome": "pass"}}
    empty = dict(cut, request=2, finish_reason="stop", reply=a_reply(""))

    lines = inputs.reply_jobs({"run": "r1", "task": "t1", "status": "ok", "grade": "pass"}, [cut, empty])

    assert [(line["job"], line["label"]) for line in lines] == [
        ("cut reply", "this job has no label"), ("empty reply", "this job has no label")]


# The tables of the result: scripts/eval/verifier_bench_result.py.

# Each score name of the AUROC arms, with a value that ties all rows. A test changes one name.
TIED = {"free-facts": 0, "gate": False, "self-check-text": 0.0, "self-check-calls": 0.0, "control": 0.0,
        "glide-text": 0.0, "glide-calls": 0.0}


def test_a_tie_counts_one_half():
    rows = [{"good": True, "values": {"score": 1.0}},
            {"good": False, "values": {"score": 1.0}},
            {"good": False, "values": {"score": 0.0}}]

    wins, pairs = tables.pair_counts(rows, key=lambda values: values["score"])

    # The good row wins over the lower bad row (1) and ties with the other bad row (one half).
    assert (wins, pairs) == (1.5, 2)
    assert tables.auroc([(wins, pairs)]) == 0.75


def test_the_auroc_inside_one_task_uses_only_the_pairs_of_one_task():
    rows = [[{"good": True, "values": dict(TIED, **{"self-check-text": 9.0})},
             {"good": False, "values": dict(TIED, **{"self-check-text": 8.0})}],
            [{"good": True, "values": dict(TIED, **{"self-check-text": 2.0})},
             {"good": False, "values": dict(TIED, **{"self-check-text": 1.0})}]]

    result = tables.aurocs(rows)

    # Over all tasks, the good output of the second task (2.0) is below the bad output of the first task (8.0).
    assert result["The self-check with the text", "all"] == 0.75
    # Inside one task, the good output wins in each task.
    assert result["The self-check with the text", "inside"] == 1.0
    assert result[tables.CONTROL, "all"] == result[tables.CONTROL, "inside"] == 0.5


def test_a_set_with_no_good_or_no_bad_output_gives_no_value():
    only_good = [{"item": {"task": "t1"}, "good": True, "values": TIED},
                 {"item": {"task": "t2"}, "good": True, "values": TIED}]

    table = tables.auroc_table("result outputs", only_good, [["t1", "t2"], ["t2", "t2"]])

    assert "| Arm, on the 2 result outputs | All tasks (0 pairs) |" in table
    assert "| The self-check with the text | no value | no value | no value | no value |" in table
    assert tables.aurocs([]) == {(arm, where): None for arm in tables.AUROC_ARMS for where in ("all", "inside")}
    # A draw with no value is left out of the interval, and no value in any draw gives no interval.
    assert tables.interval([None, 0.5, None]) == (0.5, 0.5)
    assert tables.interval([None, None]) is None


def test_the_interval_draws_whole_tasks_and_two_runs_give_the_same_interval():
    outputs = [{"item": {"task": "t1"}, "good": True},
               {"item": {"task": "t1"}, "good": False},
               {"item": {"task": "t2"}, "good": False}]

    def group_sizes(groups):
        return sorted(len(group) for group in groups)

    def good_share(groups):
        return sum(output["good"] for group in groups for output in group) / sum(len(group) for group in groups)

    # A draw that takes a task two times gives two groups, and it never splits a task.
    assert tables.sampled(group_sizes, outputs, [["t1", "t1"], ["t2", "t2"], ["t1", "t2"]]) == (
        [1, 2], [[2, 2], [1, 1], [1, 2]])
    first = tables.sampled(good_share, outputs, tables.task_draws(["t1", "t2"]))
    second = tables.sampled(good_share, outputs, tables.task_draws(["t1", "t2"]))
    assert first == second
    assert len(first[1]) == tables.DRAWS == 2000
    # t1 two times gives 0.5, t2 two times gives 0 and each task one time gives 1 of 3.
    assert set(first[1]) == {0.5, 0.0, 1 / 3}
    assert tables.interval(first[1]) == (0.0, 0.5)
    # The 95 % interval of 40 values leaves out the lowest value and the highest value.
    assert tables.interval(list(range(40))) == (1, 38)


def test_the_result_script_prints_the_step_b_table_of_the_fixture(tmp_path, capsys):
    labels, out = tmp_path / "labels.jsonl", tmp_path / "out"
    assert inputs.main([str(FIXTURE), "--labels", str(labels)]) == 0
    for arm in ("free-facts", "gate"):
        assert scores.main(["score", arm, str(FIXTURE), str(labels), str(out)]) == 0
    # The labelled outputs: t1 request 2 (good, a write), t1 request 3 (good, a text reply) and t2 request 1
    # (bad, a shell command). The free facts are 1, 1 and 0, and no output is gated.
    keys = [("t1-A-s1", 2), ("t1-A-s1", 3), ("t2-A-s1", 1)]
    values = {"self-check-text": [0.0, -9.0, 0.0], "self-check-calls": [0.0, 0.0, -9.0],
              "control": [0.0, 0.0, 0.0], "glide-text": [1.0, 1.0, 0.0], "glide-calls": [0.0, 1.0, 1.0]}
    for arm, arm_values in values.items():
        (out / f"{arm}.jsonl").write_text("".join(
            json.dumps({"run": run, "request": request, "value": value}) + "\n"
            for (run, request), value in zip(keys, arm_values)))
    capsys.readouterr()

    assert tables.main([str(labels), str(out)]) == 0
    printed = capsys.readouterr().out
    assert tables.main([str(labels), str(out)]) == 0
    assert capsys.readouterr().out == printed

    # Arm h sends the good text reply (-9.0) and delivers the other two outputs. The tool calls only arm sends
    # only the bad output, so its lines hold, and with no T4 value it gets no verdict.
    assert ("| 1: good outputs sent | at most 0.05 | 0.500 (1 of 2) [0.500, 0.500] | 0.500 (1 of 2) [0.500, 0.500] "
            "| 0.000 (0 of 2) [0.000, 0.000] |\n") in printed
    assert ("| 3: good share of the delivered outputs | at least 0.90 | 0.500 (1 of 2) [0.000, 1.000] "
            "| 0.500 (1 of 2) [0.000, 1.000] | 1.000 (2 of 2) [1.000, 1.000] |\n") in printed
    assert "| Decision | | fail | fail | no verdict |\n" in printed
    # The fixture has no middle step, so that table has no value and the script goes on.
    assert "| Arm, on the 0 middle steps | All tasks (0 pairs) |" in printed
    assert "| Transfer (line 4) | T4 keeps at least 0.50 of the line 2 advantage | no value | no verdict |" in printed
