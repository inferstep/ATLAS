"""scripts/research/small_parts_loss_classes.py on made-up records. No test uses a model, private record or network."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import small_parts_loss_classes as splc
from context_method_loss_classes import PACKET_START
from evidence_chain_loss_classes import DELIVERED, FALSE_CLAIM


def make_turn(request_id, messages, engine_reply=1, work_reply=1, work_messages=None):
    return splc.Turn(request_id=request_id, messages=messages, engine_reply=engine_reply,
                     work_reply=work_reply, work_messages=work_messages or [])


def test_first_difference_classifies_kinds_and_timing_before_other_acts():
    user = ("user", "Fix the bug.", [])
    call = ("assistant", "", [{"name": "shell", "arguments": "{}"}])
    tool_a = ("tool", "file.py 10:01", [])
    tool_b = ("tool", "file.py 10:02", [])
    tool_c = ("tool", "error: missing", [])
    masked = ("tool", "[result removed: read of a.py, 20 lines]", [])
    full = ("tool", "x = 1\ny = 2", [])
    packet = ("user", PACKET_START + "\nstate", [])

    off = [make_turn("r1", [user]), make_turn("r2", [user, call, tool_a])]
    log_none = {}
    log_packet_r2 = {"r2": [{"stage": "compiled_prompt", "outcome": "sent"}]}
    log_apply_r1 = {"r1": [{"check": "apply"}]}

    assert splc.first_difference_pair(off, off, log_none) == ("never", None, True)
    assert splc.first_difference_pair(off, [make_turn("r1", [user]), make_turn("r2", [user, call, tool_b])],
                                      log_packet_r2) == ("tool result, only digits differ", 1, True)
    assert splc.first_difference_pair(off, [make_turn("r1", [user]), make_turn("r2", [user, call, tool_c])],
                                      log_none) == ("tool result", 1, True)
    assert splc.first_difference_pair(off, [make_turn("r1", [user]), make_turn("r2", [packet, call, tool_a])],
                                      log_packet_r2) == ("packet", 1, False)
    assert splc.first_difference_pair(
        [make_turn("r1", [user, call, masked, call, tool_a])],
        [make_turn("r1", [user, call, full, call, tool_a])],
        log_none,
    ) == ("masking", 0, False)
    assert splc.first_difference_pair(
        [make_turn("r1", [user], engine_reply=1, work_reply=1)],
        [make_turn("r1", [user], engine_reply=2, work_reply=2)],
        log_apply_r1,
    ) == ("reply to an equal input", 0, True)
    assert splc.first_difference_pair(
        [make_turn("r1", [user], engine_reply=1, work_reply=1)],
        [make_turn("r1", [user], engine_reply=1, work_reply=2)],
        log_apply_r1,
    ) == ("repair of reply", 0, False)
    assert splc.first_difference_pair(
        off,
        [make_turn("r1", [user]), make_turn("r2", [user, call, tool_b])],
        log_apply_r1,
    ) == ("tool result, only digits differ", 1, False)


def test_answered_turns_skips_plan_element_and_refused_calls():
    work = {"kind": "work", "request_id": "req-1", "status": 200,
            "body": {"messages": [{"role": "user", "content": "Go."}]},
            "reply": json.dumps({"choices": [{"message": {"content": "final"}}]})}
    plan_call = {"kind": "engine_call", "call": 1, "status": 200,
                 "body": {"tools": [{"name": "read"}], "tool_choice": "none",
                          "messages": [{"role": "user", "content": splc.PLAN_QUESTION_START + " ..."}]},
                 "reply": json.dumps({"choices": [{"message": {"content": "> Step 1\n- Step 2\n- Step 3"}}]})}
    main_call = {"kind": "engine_call", "call": 2, "status": 200,
                 "body": {"tools": [{"name": "read"}],
                          "messages": [{"role": "user", "content": "Go."}]},
                 "reply": json.dumps({"choices": [{"message": {"content": "main"}}]})}
    work_refused = {"kind": "work", "request_id": "req-2", "status": 200,
                    "body": {"messages": [{"role": "user", "content": "More."}]},
                    "reply": json.dumps({"choices": [{"message": {"content": "stopped"}}]})}
    refused_call = {"kind": "engine_call", "refused": "token_limit",
                    "body": {"tools": [{"name": "read"}],
                             "messages": [{"role": "user", "content": "More."}]}}

    turns = splc.answered_turns([work, plan_call, main_call, work_refused, refused_call])

    assert len(turns) == 1
    assert turns[0].request_id == "req-1"
    assert turns[0].messages == [("user", "Go.", [])]
    assert splc.is_plan_call(plan_call)
    assert not splc.is_plan_call(main_call)
    assert not splc.is_plan_call({"body": {"tool_choice": "none", "messages": []}})
    assert not splc.is_plan_call({"body": {"tool_choice": "none", "messages": None}})


def test_read_run_excludes_refused_engine_calls_and_cleans_commands_for_measure():
    row = {"task": "t1", "seed": 88, "requests_file": "req.jsonl", "stratum": "short", "messages": 1,
           "status": "ok", "grade": "pass", "stop": "token_limit", "arm": "B",
           "wall_s": 2.0, "gpu_s": 1.0, "generated_tokens": 10, "obligations": 0, "obligations_met": 0}
    call_with_var = {"id": "c1", "type": "function",
                     "function": {"name": "bash", "arguments": json.dumps({"command": "PYTHONPATH=. pytest -q"})}}
    call_plain = {"id": "c2", "type": "function",
                  "function": {"name": "bash", "arguments": json.dumps({"command": "pytest -q"})}}
    work_msgs = [
        {"role": "user", "content": "Run tests."},
        {"role": "assistant", "content": "", "tool_calls": [call_with_var]},
        {"role": "tool", "tool_call_id": "c1", "content": "1 passed in 0.1s"},
        {"role": "assistant", "content": "", "tool_calls": [call_plain]},
        {"role": "tool", "tool_call_id": "c2", "content": "1 passed in 0.1s"},
    ]
    records = [
        {"kind": "work", "session": "s1", "request_id": "req-1", "status": 200, "elapsed_s": 1.0,
         "body": {"tools": [{"name": "bash"}], "messages": work_msgs},
         "reply": json.dumps({"choices": [{"message": {"content": "done"}}]})},
        {"kind": "engine_call", "call": 1, "status": 200, "elapsed_s": 1.0,
         "prompt_tokens": 10, "completion_tokens": 5, "finish_reason": "stop",
         "body": {"tools": [{"name": "bash"}], "messages": work_msgs},
         "reply": json.dumps({"choices": [{"message": {"content": "done"}}],
                              "timings": {"predicted_ms": 500, "prompt_ms": 200, "prompt_n": 10}})},
        {"kind": "engine_call", "refused": "token_limit",
         "body": {"tools": [{"name": "bash"}], "messages": work_msgs}},
    ]

    run = splc.read_run(row, records)

    assert len(run.costs) == 1
    assert run.refused_engine_calls == 1
    # After remove_variables strips PYTHONPATH=., both shell calls match as a repeat in measure().
    assert run.measured.repeats == 1
    # Original messages in turns preserve the variable prefix for input comparison.
    assert "PYTHONPATH=. pytest -q" in run.turns[0].messages[1][2][0]["arguments"]


def test_masking_tuned_changed_request_matches_mask_rule():
    # Four tool results across four steps: Level 1 keeps 3 results (masks 1), MaskingTuned keeps 5 steps (masks 0).
    messages = [{"role": "user", "content": "Start"}]
    for step in range(4):
        messages.append({"role": "assistant", "content": "", "tool_calls": [{"id": f"c{step}"}]})
        messages.append({"role": "tool", "tool_call_id": f"c{step}", "content": f"out {step}"})

    over_threshold = {"stage": "mask", "original": "17000", "budget": "28672", "kept_steps": "0"}
    below_threshold = {"stage": "mask", "original": "12000", "budget": "28672", "kept_steps": "0"}
    overflow_fallback = {"stage": "mask", "original": "30000", "budget": "28672", "kept_steps": "0"}

    assert splc.masking_tuned_changed_request(messages, over_threshold, sent_packet=False)
    assert not splc.masking_tuned_changed_request(messages, over_threshold, sent_packet=True)
    assert not splc.masking_tuned_changed_request(messages, below_threshold, sent_packet=False)
    assert not splc.masking_tuned_changed_request(messages, overflow_fallback, sent_packet=False)


def test_rule_b_requires_all_four_conditions():
    def fake_pair(outcome, task):
        run = splc.RunData(row={"task": task, "seed": 88}, measured=None, loss=DELIVERED if outcome == "recovered" else FALSE_CLAIM,
                           turns=[], costs=[], request_ids=set(), plan_engine_calls=[], refused_engine_calls=0)
        return (outcome, run, run)

    with_four_tasks = [fake_pair("harmed", f"t{i}") for i in range(4)] + [fake_pair("recovered", "t9")]
    without_more_rec = [fake_pair("recovered", "t10"), fake_pair("recovered", "t11"), fake_pair("harmed", "t12")]
    holds, tasks = splc.rule_b_holds(with_four_tasks, without_more_rec)
    assert holds
    assert tasks == 4

    # Fails point 2: fewer than 4 distinct harmed tasks.
    with_three_tasks = [fake_pair("harmed", "t0"), fake_pair("harmed", "t0"),
                        fake_pair("harmed", "t1"), fake_pair("harmed", "t2")]
    assert splc.rule_b_holds(with_three_tasks, without_more_rec) == (False, 3)

    # Fails point 3: other pairs do not have more recovered than harmed.
    without_tied = [fake_pair("recovered", "t10"), fake_pair("harmed", "t12")]
    assert splc.rule_b_holds(with_four_tasks, without_tied) == (False, 4)

    # Fails point 4: on in all pairs (without_pairs empty).
    assert splc.rule_b_holds(with_four_tasks, []) == (False, 4)


def test_acts_from_log_lines_and_check_published_stops_on_mismatch():
    lines = [
        {"request_id": "r1", "stage": "tool_view", "outcome": "short"},
        {"request_id": "r1", "stage": "compiled_prompt", "outcome": "sent",
         "cards": "1", "rules": "0", "regions": "2", "regions_recalled": "0"},
        {"request_id": "r1", "stage": "plan_element", "outcome": "made", "calls": "1", "generated": "50"},
        {"request_id": "r1", "check": "apply"},
        {"request_id": "r1", "check": "loop"},
    ]
    assert splc.acts_from_log_lines(lines) == {
        "ShortToolView", "a packet", "SessionScope", "SessionRank", "PlanElement", "ApplyGate", "LoopChecks",
    }

    with pytest.raises(SystemExit, match="differs from the published one"):
        splc.check_published({"bare": [], "level1": [], "integrated": []}, {})


def test_seed_92_is_excluded_when_loading_arm(tmp_path):
    arm_dir = tmp_path / "level1"
    arm_dir.mkdir()
    req_file = arm_dir / "req.jsonl"
    req_file.write_text("", encoding="utf-8")
    base_row = {"task": "t1", "requests_file": "req.jsonl", "stratum": "short", "messages": 1,
                "status": "ok", "grade": "pass", "stop": "client_ended", "arm": "B",
                "wall_s": 1.0, "gpu_s": 1.0, "generated_tokens": 10, "obligations": 0, "obligations_met": 0}
    rows = [base_row | {"seed": 88}, base_row | {"seed": 92}]
    (arm_dir / "runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    loaded = splc.load_arm_runs(tmp_path, "level1")

    assert [run.row["seed"] for run in loaded] == [88]
