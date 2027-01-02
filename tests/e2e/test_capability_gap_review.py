"""scripts/research/capability_gap_review.py on a made-up run. No test uses a model or a private record."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import capability_gap_review as review


def test_a_run_with_two_causes_gets_one_class_and_keeps_both_flags():
    typed = {"role": "user", "content": "Make the sky blue."}
    edit = {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "function": {
        "name": "edit", "arguments": '{"path": "sky.py", "oldString": "red", "newString": "blue"}'}}]}
    edited = {"role": "tool", "tool_call_id": "c1", "content": "Edited sky.py (1 replacement)"}
    test = {"role": "assistant", "content": "", "tool_calls": [{"id": "c2", "function": {
        "name": "shell", "arguments": '{"command": "pytest -q"}'}}]}
    passed = {"role": "tool", "tool_call_id": "c2", "content": "1 passed in 0.01s"}
    reply = json.dumps({"choices": [{"message": {"content": "Done."}, "finish_reason": "stop"}]})

    def request(identifier, messages, finish_reason):
        return {"kind": "work", "session": "s1", "status": 200, "request_id": identifier, "body": {"messages": messages},
                "reply": reply, "finish_reason": finish_reason}

    # The run has a cut reply and a form repair. Its test passes, but the work is wrong.
    records = [request("r1", [typed], "length"),
               request("r2", [typed, edit, edited, test, passed], "stop")]
    row = {"task": "sky", "seed": 80, "stratum": "short", "messages": 1, "arm": "level1", "status": "ok",
           "grade": "fail", "check": "fail", "stop": "client_ended", "wall_s": 1, "gpu_s": 1, "generated_tokens": 2,
           "obligations": 2, "obligations_met": 1}

    run = review.read_run(row, records, {"r2": {"form repair"}})

    assert run["class"] == "false claim, last test: passed"
    assert run["cut_replies"] == 1
    assert run["form_repairs"] == 1
    assert not run["delivered"]


def test_the_same_task_comparison_leaves_out_a_task_with_one_outcome_only():
    hard = [{"round": "parts", "task": 1, "delivered": False, "no_claim": True} for _ in range(4)]
    mixed = [{"round": "parts", "task": 2, "delivered": delivered, "no_claim": not delivered}
             for delivered in (True, True, False, False)]

    failed, delivered, _ = review.same_task_rates(hard + mixed, lambda run: run["no_claim"])

    assert (failed, delivered) == ("2/2", "0/2")
