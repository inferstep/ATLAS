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
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import phase0_replay
import verifier_bench_inputs as inputs
import verifier_bench_inventory as inventory
import verifier_bench_rules as rules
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

    with pytest.raises(ValueError, match="is not requests/t1-A-s1.jsonl"):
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
