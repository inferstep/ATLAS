"""The timed sample and the forecast of Terminal-Bench 2.1 (scripts/eval/terminal_bench_forecast.py).

All records here are invented. They have the form of Harbor 0.32.0 and of the engine log.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "eval"))

import terminal_bench_forecast as forecast

CLIENT_LOG = """\
[2027-01-01 10:01:00 - openai._base_client:2585 - DEBUG] Sending HTTP Request: POST
[2027-01-01 10:01:40 - openai._base_client:2628 - DEBUG] HTTP Response: POST 200
[2027-01-01 10:02:00 - openai._base_client:2585 - DEBUG] Sending HTTP Request: POST
[2027-01-01 10:02:00 - openai._base_client:2628 - DEBUG] HTTP Response: POST 400
[2027-01-01 10:02:10 - openai._base_client:2585 - DEBUG] Sending HTTP Request: POST
[2027-01-01 10:03:50 - openai._base_client:2628 - DEBUG] HTTP Response: POST 200
"""
ENGINE_LOG = """\
2027-01-01T10:01:00.500000000Z 0.1 I slot launch_slot_: id  0 | task 1 | processing task, is_child = 0
2027-01-01T10:01:40.500000000Z 0.1 I slot print_timing: id  0 | task 1 | prompt eval time = 10.00 ms / 400 tokens
2027-01-01T10:01:40.500000000Z 0.1 I slot print_timing: id  0 | task 1 |        eval time = 40000.00 ms / 5000 tokens
2027-01-01T10:01:40.500000000Z 0.1 I slot      release: id  0 | task 1 | stop processing: n_tokens = 5399, truncated = 0
2027-01-01T10:02:00.500000000Z 0.1 I slot launch_slot_: id  0 | task 8 | processing task, is_child = 0
2027-01-01T10:02:00.500000000Z 0.1 E srv    send_error: task id = 8, error: request (32840 tokens) exceeds the available context size (32768 tokens), try increasing it
2027-01-01T10:02:00.500000000Z 0.1 I slot      release: id  0 | task 8 | stop processing: n_tokens = 32767, truncated = 0
2027-01-01T10:02:10.500000000Z 0.1 I slot launch_slot_: id  0 | task 9 | processing task, is_child = 0
2027-01-01T10:03:50.500000000Z 0.1 I slot print_timing: id  0 | task 9 |        eval time = 99000.00 ms / 25000 tokens
2027-01-01T10:03:50.500000000Z 0.1 I slot      release: id  0 | task 9 | stop processing: n_tokens = 30999, truncated = 0
"""


def test_a_row_has_the_times_and_the_tokens_of_a_run_and_no_reward(tmp_path, capsys):
    def step(start, end):
        return {"started_at": f"2027-01-01T{start}Z", "finished_at": f"2027-01-01T{end}Z"}

    trial = tmp_path / "records" / "jobs" / "sort-lines.bare" / "sort-lines__abc"
    trial.mkdir(parents=True)
    (trial / "result.json").write_text(json.dumps({
        **step("10:00:00", "10:05:00"),
        "environment_setup": step("10:00:00", "10:00:20"),
        "agent_setup": step("10:00:20", "10:00:30"),
        "agent_execution": step("10:00:30", "10:04:00"),
        "verifier": step("10:04:00", "10:04:40"),
        "agent_result": {"metadata": {"n_episodes": 2}},
        "exception_info": None,
        "verifier_result": {"rewards": {"reward": 1.0}},
    }))
    (tmp_path / "records" / "logs").mkdir()
    (tmp_path / "records" / "logs" / "sort-lines.bare.log").write_text(CLIENT_LOG)
    (tmp_path / "records" / "engine.log").write_text(ENGINE_LOG)
    (tmp_path / "records" / "notes.json").write_text(json.dumps({"rental": {}, "budget": {}, "faults": {}}))
    (tmp_path / "checkout" / "tasks" / "sort-lines").mkdir(parents=True)
    (tmp_path / "checkout" / "tasks" / "sort-lines" / "task.toml").write_text("[agent]\ntimeout_sec = 900\n")
    out = tmp_path / "out.json"

    forecast.main(["data", str(tmp_path / "records"), str(tmp_path / "checkout"), str(out)])

    # The engine refused the second call, so this call has no work and no tokens.
    assert capsys.readouterr().out == "1 runs, 0 engine requests belong to no run\n"
    data = json.loads(out.read_text())
    assert data["full_set"] == {"tasks": 1, "agent_limit_seconds": 7200}
    # 5,000 tokens come from the first call. The limit of 25,000 is 80 % through the second call, at 10:03:30.5.
    assert data["runs"] == [{
        "task": "sort-lines", "arm": "bare", "started_at": "2027-01-01T10:00:00Z", "total_seconds": 300.0,
        "setup_seconds": 30.0, "agent_seconds": 210.0, "agent_seconds_at_trial_limits": 180.5, "grading_seconds": 40.0,
        "model_calls": 3, "refused_calls": 1, "input_tokens": 400 + 6000, "generated_tokens": 30000, "end": "client finished",
        "fault": None, "task_limit_seconds": 900}]


def test_the_trial_limits_stop_a_run_at_120_model_calls():
    requests = [{"start": second, "end": second + 1, "generated_tokens": 10} for second in range(200)]

    assert forecast.trial_limit_time(requests) == 120


def test_a_model_call_without_an_engine_request_stops_the_command():
    requests = [{"start": 100.0, "end": 200.0}]

    with pytest.raises(SystemExit, match="no request for the model call"):
        forecast.take_request([150.0, 200.0, 200], requests)


def test_the_forecast_follows_the_formula_of_the_page(capsys):
    # Each of the 12 tasks has a pair of 3,600 seconds: in each arm 1,500 seconds of the agent and 300 seconds around it.
    runs = [{"task": f"task-{number}", "arm": arm, "total_seconds": 1800, "agent_seconds": 1500,
             "agent_seconds_at_trial_limits": 600, "task_limit_seconds": 900}
            for number in range(12) for arm in ("bare", "atlas")]
    data = {"runs": runs, "full_set": {"tasks": 89, "agent_limit_seconds": 89 * 7200},
            "rental": {"setup_hours": 1.0, "dollars_per_hour": 0.2},
            "budget": {"limit_dollars": 200, "spent_dollars": 100, "proof_run_dollars": {"3": [28, 37], "5": [68, 75]}}}

    forecast.print_forecast(data)

    lines = capsys.readouterr().out.splitlines()
    # 89 tasks x 3 seeds x 1 hour / 2 slots = 133.5 hours, and (133.5 x 1.1 + 1) x 0.2 = 29.57 dollars.
    assert "case b, central: 133.5 h of runs, 13.4 h reserve, 1.00 h setup, 29.57 dollars" in lines
    assert "case a, central: 66.8 h of runs, 6.7 h reserve, 1.00 h setup, 14.89 dollars" in lines
    assert "case b2, central: 89.0 h of runs, 8.9 h reserve, 1.00 h setup, 19.78 dollars" in lines
    assert "upper limit: 556.2 h of runs, 55.6 h reserve, 1.00 h setup, 122.58 dollars" in lines
    assert lines[-2].endswith("the full run fits")
    assert lines[-1].endswith("the full run not certain")


def test_the_answer_uses_the_rule_of_the_page():
    assert forecast.answer(low_cost=50, high_cost=63, money=100, proof_run=[28, 37]) == "fits"
    assert forecast.answer(low_cost=50, high_cost=64, money=100, proof_run=[28, 37]) == "not certain"
    assert forecast.answer(low_cost=73, high_cost=90, money=100, proof_run=[28, 37]) == "does not fit"
