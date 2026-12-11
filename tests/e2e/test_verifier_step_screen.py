"""Experiment One of the turn verifier: scripts/eval/verifier_step_screen.py. No test uses a model, an engine,
docker or a GPU. The known cases cover the reading of the two probabilities, a missing word, the registered rule
and each label of a step.
"""
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import verifier_step_screen as screen


def test_the_reading_adds_the_forms_of_a_word_and_gives_the_score():
    top = [{"token": "Yes", "logprob": math.log(0.6)}, {"token": " yes", "logprob": math.log(0.1)},
           {"token": "no", "logprob": math.log(0.2)}, {"token": "maybe", "logprob": math.log(0.05)}]

    yes, no = screen.reading(top)

    assert math.isclose(yes, 0.7)
    assert math.isclose(no, 0.2)
    assert math.isclose(screen.score(yes, no), math.log(3.5))


def test_a_word_that_is_not_in_the_list_has_no_reading_and_no_score():
    top = [{"token": "Yes", "logprob": math.log(0.9)}, {"token": "maybe", "logprob": math.log(0.01)}]

    yes, no = screen.reading(top)

    assert math.isclose(yes, 0.9)
    assert no is None  # not the probability of the last listed token: no floor
    assert screen.score(yes, no) is None


def test_the_rule_needs_60_scorable_steps_of_each_class_and_both_shares():
    threshold = screen.THRESHOLD
    good = [threshold] * 48 + [threshold - 1] * 12  # 80 % reach: a score equal to the threshold reaches it
    bad = [threshold + 1] * 12 + [threshold - 1] * 48  # 20 % reach

    assert screen.decision(good, bad) == screen.PASS
    assert screen.decision(good[1:], bad) == screen.NO_VERDICT
    assert screen.decision(good, bad[1:]) == screen.NO_VERDICT
    assert screen.decision([threshold - 1] + good[1:], bad) == screen.FAIL  # 47 of 60 good steps reach
    assert screen.decision(good, bad[:-1] + [threshold]) == screen.FAIL  # 13 of 60 bad steps reach


def test_the_report_counts_missing_readings_and_never_names_a_task():
    steps = [{"id": "s1", "task": "secret-task-a", "label": screen.GOOD, "tools": ["read"]},
             {"id": "s2", "task": "secret-task-a", "label": screen.BAD, "tools": ["edit"]},
             {"id": "s3", "task": "secret-task-b", "label": screen.BAD, "tools": ["read"]}]
    scores = [{"id": "s1", "arm": "result", "yes": 0.9, "no": 0.1}, {"id": "s1", "arm": "step", "yes": 0.9, "no": 0.1},
              {"id": "s2", "arm": "result", "yes": 0.0005, "no": 0.9995}, {"id": "s2", "arm": "step", "yes": 0.6, "no": 0.4},
              {"id": "s3", "arm": "result", "yes": None, "no": 0.9}, {"id": "s3", "arm": "step", "yes": 1e-5, "no": 0.99}]

    report = screen.summary(steps, scores)

    assert report["arms"]["result"]["bad"] == {"steps": 2, "missing": 1, "reach": 0, "share": 0.0,
                                               "interval_by_task": [0.0, 0.0], "tasks": 1}
    assert report["arms"]["step"]["bad"]["reach"] == 1  # s2; s3 scores log(1e-5 / 0.99), below the threshold
    assert report["decision"] == screen.NO_VERDICT  # far fewer than 60 steps of each class
    assert report["by_task"] == [[1, 1, 1, 1], [0, 0, 1, 0]]
    assert report["by_tool"] == {"read": [1, 1, 1, 0], "edit": [0, 0, 1, 1]}
    assert "secret-task" not in json.dumps(report)


def test_the_labels_of_the_steps_of_one_run(tmp_path):
    def reply(*calls):
        """A stream of the engine with one tool call in each chunk: (id, name, arguments)."""
        chunks = [{"choices": [{"delta": {"tool_calls": [
            {"index": index, "id": call_id, "function": {"name": name, "arguments": arguments}}]}}]}
            for index, (call_id, name, arguments) in enumerate(calls)]
        return "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"

    task = {"role": "user", "content": "Write the total to total.txt."}
    history = [task]
    results = {
        "c1": "data.csv\nnotes.txt",
        "c2": '{"error":{"type":"tool.execution","message":"Could not find oldString in example_module.py."}}',
        "c3": '{"error":{"type":"unknown","message":"ripgrep execution failed"},"content":[]}',
        "c4": "a,b\n1,2",
        "c5": "a,b\n1,2",
        "c6": "Wrote file successfully.",
        "c7": "Wrote file successfully.",
    }
    calls = [("c1", "glob", '{"pattern":"*"}'), ("c2", "edit", '{"filePath":"example_module.py"}'),
             ("c3", "grep", '{"pattern":"total"}'), ("c4", "read", '{"filePath":"data.csv"}'),
             ("c5", "read", '{"filePath":"data.csv"}'), ("c6", "write", '{"filePath":"total.txt"}'),
             ("c7", "write", '{"filePath":"total.txt","content":"3"}')]
    requests = []
    for number, call in enumerate(calls, 1):
        observed = {"outcome": "pass" if number == 7 else "fail"}  # the write of request 6 made the check pass
        requests.append({"request": number, "kind": "work", "status": 200, "observed": observed,
                         "body": {"messages": list(history)}, "reply": reply(call)})
        history += [{"role": "assistant", "tool_calls": [{"id": call[0], "function": {"name": call[1], "arguments": call[2]}}]},
                    {"role": "tool", "tool_call_id": call[0], "content": results[call[0]]}]
    requests.append({"request": 8, "kind": "work", "status": 200, "observed": {"outcome": "pass"},
                     "body": {"messages": list(history)}, "reply": reply()})
    (tmp_path / "requests").mkdir()
    (tmp_path / "requests" / "r1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in requests))
    run = {"run": "r1", "task": "t1", "status": "ok", "grade": "pass", "grader_errors": 0,
           "requests_file": "requests/r1.jsonl"}
    (tmp_path / "runs.jsonl").write_text(json.dumps(run) + "\n")
    out = tmp_path / "sample.json"

    counts = screen.write_sample([tmp_path], out)

    labels = {step["id"].rsplit(":", 1)[1]: step["label"] for step in json.loads(out.read_text())}
    # Request 1 is the first step. Request 8 has no tool call.
    assert labels == {"2": screen.BAD, "4": screen.GOOD, "6": screen.GOOD}
    assert counts["no_label"] == {screen.CLIENT: 1, screen.REPEAT: 1, screen.AFTER_PASS: 1}
    assert counts["files"] == 2
