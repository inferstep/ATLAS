"""scripts/research/evidence_chain_round.py on made-up records. No test uses a model or a private record."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "research" / "evidence_chain_round.py"
sys.path.insert(0, str(SCRIPT.parent))

import evidence_chain_count as chain
import evidence_chain_round as chain_round

# A stand-in for the private classifier: it gives the class C2 to each shell call with the word pytest.
CLASSIFIER = '''
import json
V4_FORM = {"d99": "new form"}
class cb:
    load_json_blind = json.loads
    def build_task_specs(suite, first_tasks, new_tasks):
        return dict.fromkeys(first_tasks | new_tasks, "spec")
def test_observations(run, records, spec, any_exit_status):
    calls = {call["id"]: call for record in records for message in record["body"]["messages"]
             for call in message.get("tool_calls") or []}
    return [{"tool_call_id": name, "class": "C2"} for name, call in calls.items() if "pytest" in str(call)]
'''


def shell_call(command):
    return {"id": "c1", "index": 0, "function": {"name": "shell", "arguments": json.dumps({"command": command})}}


def reply(message, prompt_n=30):
    return json.dumps({"choices": [{"message": message}], "timings": {"prompt_n": prompt_n}})


def work(messages, message, **fields):
    """A request of the client with its reply."""
    return {"request": 1, "kind": "work", "headers": {}, "body": {"messages": messages, "tools": [{}]}, "status": 200,
            "reply": reply(message), "finish_reason": "stop", "completion_tokens": 10} | fields


def engine_call(message, **fields):
    """A request of the endpoint to the engine with its reply."""
    return {"request": 2, "kind": "engine_call", "headers": {}, "body": {"messages": [], "tools": [{}]}, "status": 200,
            "reply": reply(message), "completion_tokens": 10} | fields


def run_of(records, grade="pass", engine_door=True, task="sky", classes=None):
    """A run as the script reads it. classes gives the class of a test result by its tool call identifier."""
    row = {"run": f"{task}-1", "task": task, "seed": 1, "status": "ok", "grade": grade, "engine_door": engine_door}
    return chain_round.Run(row, records, chain.read_turns(chain_round.client_requests(records), classes or {}))


def log_of(tmp_path, *lines):
    path = tmp_path / "endpoint.log"
    path.write_text("".join(f"2026/12/22 00:12:48 INFO {line}\n" for line in lines), encoding="utf-8")
    return chain_round.read_log(path)


def test_the_model_calls_of_an_arm_with_no_endpoint_are_the_client_requests():
    typed = [{"role": "user", "content": "Make the sky blue."}]
    records = [work(typed, {"tool_calls": [shell_call("pytest -q")]}, completion_tokens=40),
               work(typed, {"content": "Done."}, completion_tokens=5)]

    counts = chain_round.count_arm([run_of(records, engine_door=False)], None)

    assert counts["(c) generated tokens of the model calls that start a test"] == 40
    assert counts["(d) prompt tokens that the engine read"] == 60


def test_the_model_calls_of_an_arm_with_the_endpoint_are_the_engine_calls():
    typed = [{"role": "user", "content": "Make the sky blue."}]
    test_reply = {"tool_calls": [shell_call("PYTHONPATH=. pytest -q")]}
    title = engine_call({"content": "Sky"}, body={"messages": []}, reply=reply({"content": "Sky"}, prompt_n=7))
    records = [work(typed, test_reply, completion_tokens=999), engine_call(test_reply, completion_tokens=40), title]

    counts = chain_round.count_arm([run_of(records)], None)

    assert counts["(c) generated tokens of the model calls that start a test"] == 40
    assert counts["(d) prompt tokens that the engine read"] == 37
    assert counts["(d) of these, in calls with no tools, for example for a title"] == 7


def test_a_call_of_v3_counts_in_the_prompt_tokens_and_only_once_in_the_generated_tokens(tmp_path):
    typed = [{"role": "user", "content": "Make the sky blue."}]
    v3_call = engine_call({"tool_calls": [shell_call("pytest -q")]}, headers={"X-ATLAS-V3-Invocation-ID": "v3-1"},
                          completion_tokens=70)
    runs = [run_of([work(typed, {"content": "Done."}, request_id="chatcmpl-A"), v3_call])]
    log = log_of(tmp_path, 'candidate request request_id=chatcmpl-A form=turn start_stage=repair outcome=kept '
                           'phase_solved="" candidates=1 model_calls=1 usage=70 duration_ms=9')

    counts = chain_round.count_arm(runs, chain_round.join_log(runs, log))

    assert counts["(c) generated tokens of the model calls that start a test"] == 0
    assert counts["(c) generated tokens of the repairs"] == 70
    assert counts["(d) prompt tokens that the engine read"] == 30


def test_a_repair_line_joins_its_request_and_shows_the_hidden_check_before_and_after(tmp_path):
    typed = [{"role": "user", "content": "Make the sky blue."}]
    harmed = work(typed, {"content": "Done."}, request_id="chatcmpl-A", observed={"outcome": "pass"}, grade={"outcome": "fail"})
    helped = work(typed, {"content": "Done."}, request_id="chatcmpl-B", observed={"outcome": "fail"}, grade={"outcome": "pass"})
    unknown = work(typed, {"content": "Done."}, request_id="chatcmpl-C", grade={"outcome": "pass"})
    runs = [run_of([harmed, helped, unknown])]
    log = log_of(tmp_path, *(
        f'candidate request request_id=chatcmpl-{name} form=turn start_stage=repair outcome=replaced '
        'phase_solved=repair candidates=2 model_calls=2 usage=50 duration_ms=9' for name in "ABC"))

    counts = chain_round.count_arm(runs, chain_round.join_log(runs, log))

    assert counts["(f) repairs that replaced a change"] == 3
    assert counts["(f) of these, the hidden check passed before and failed after"] == 1
    assert counts["(f) of these, a hidden check is not known"] == 1


def test_a_repair_with_no_result_of_v3_has_tokens_that_are_not_known(tmp_path):
    runs = [run_of([work([{"role": "user", "content": "Make the sky blue."}], {"content": "Done."}, request_id="chatcmpl-A")])]
    log = log_of(tmp_path, 'candidate request request_id=chatcmpl-A form=turn start_stage=repair outcome=service_failed '
                           'phase_solved="" candidates=0 model_calls=1 usage=0 duration_ms=9')

    counts = chain_round.count_arm(runs, chain_round.join_log(runs, log))

    assert counts["(c) repairs whose generated tokens are not known"] == 1


def test_the_numbers_of_the_log_are_missing_with_no_log_and_0_with_a_log_that_has_no_repair(tmp_path):
    runs = [run_of([work([{"role": "user", "content": "Make the sky blue."}], {"content": "Done."}, request_id="chatcmpl-A")])]
    log = log_of(tmp_path, "chat request request_id=chatcmpl-A stage=work_state outcome=added changed_files=1")

    with_no_log = chain_round.count_arm(runs, None)
    with_log = chain_round.count_arm(runs, chain_round.join_log(runs, log))

    assert with_no_log["(f) repairs that replaced a change"] == "missing"
    assert with_log["(f) repairs that replaced a change"] == 0


def test_a_missing_field_stops_the_script():
    typed = [{"role": "user", "content": "Make the sky blue."}]
    no_tokens = run_of([work(typed, {"content": "Done."}),
                        engine_call({"tool_calls": [shell_call("pytest -q")]}, completion_tokens=None)])
    no_request_id = run_of([work(typed, {"content": "Done."})])

    with pytest.raises(SystemExit, match="sky-1, request 2: the model call has no completion_tokens"):
        chain_round.count_arm([no_tokens], None)
    with pytest.raises(SystemExit, match="sky-1, request 1: the record has no request_id"):
        chain_round.join_log([no_request_id], [])


def test_the_pairs_show_harmed_runs_with_a_block_and_the_opposite_pairs(tmp_path):
    def request(name):
        return [work([{"role": "user", "content": "Make the sky blue."}], {"content": "Done."}, request_id=name)]

    base = [run_of(request("a"), "pass", task="sky"), run_of(request("b"), "pass", task="sea"), run_of(request("c"), "fail", task="sun")]
    on = [run_of(request("d"), "fail", task="sky"), run_of(request("e"), "fail", task="sea"), run_of(request("f"), "pass", task="sun")]
    log = log_of(tmp_path, "chat request request_id=d stage=work_state outcome=added changed_files=1",
                 "chat request request_id=e stage=work_state outcome=over_budget changed_files=1")

    counts = chain_round.count_pairs(base, on, chain_round.join_log(on, log))

    assert counts["(e) pairs"] == 3
    assert counts["(e) harmed pairs: delivered in the base arm only"] == 2
    assert counts["(e) of these, with a block or a repair in the log"] == 1
    assert counts["(e) opposite pairs: delivered in the chain arm only"] == 1


def test_the_failed_checks_and_the_notes_go_to_the_runs_not_delivered_and_the_runs_delivered():
    edit = {"id": "c0", "function": {"name": "edit", "arguments": json.dumps({"path": "sky.py"})}}
    failed_check = [
        {"role": "user", "content": "Make the sky blue."},
        {"role": "assistant", "tool_calls": [edit]},
        {"role": "tool", "tool_call_id": "c0", "content": "Edited sky.py (1 replacement)"},
        {"role": "assistant", "tool_calls": [shell_call("pytest -q")]},
        {"role": "tool", "tool_call_id": "c1", "content": "1 failed in 0.01s\nExit code: 1"},
    ]
    no_test_note = "Done.\n\nATLAS note: changed files: sky.py. No test command was recognized after the last change."
    test_note = "Done.\n\nATLAS note: changed files: sky.py. The last test command after the last change ended with \"Exit code: 0\"."
    first_request = work(failed_check[:1], {"tool_calls": [edit]})
    runs = [run_of([first_request, work(failed_check, {"content": "Done."})], "fail"),
            run_of([first_request, work(failed_check, {"content": test_note})], "pass"),
            run_of([first_request, work(failed_check[:3], {"content": no_test_note})], "pass")]

    counts = chain_round.count_arm(runs, None)

    assert counts["(g) runs not delivered"] == 1
    assert counts["(g) turns with a failed check in these runs"] == 1
    assert counts["(h) delivered runs with a completion note"] == 2
    assert counts["(h) of these, the last note says that no test was recognized"] == 1


def write_inputs(folder, task, grade, command="PYTHONPATH=. pytest -q"):
    """Write a classifier, a suite with the tasks sky and d99, and the folder of one run with one shell command."""
    (folder / "classifier").mkdir(parents=True)
    (folder / "classifier" / "coverage_v4.py").write_text(CLASSIFIER, encoding="utf-8")
    (folder / "suite.json").write_text(json.dumps({"tasks": [{"id": "sky"}, {"id": "d99"}]}), encoding="utf-8")
    messages = [
        {"role": "user", "content": "Make the sky blue."},
        {"role": "assistant", "tool_calls": [shell_call(command)]},
        {"role": "tool", "tool_call_id": "c1", "content": "1 passed in 0.01s"},
    ]
    records = [work(messages[:1], {"tool_calls": [shell_call(command)]}, grade={"outcome": grade}),
               work(messages, {"content": "Done."}, observed={"outcome": grade}, grade={"outcome": grade})]
    (folder / "requests.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    row = {"run": f"{task}-1", "task": task, "seed": 1, "status": "ok", "grade": grade, "engine_door": False,
           "requests_file": "requests.jsonl"}
    (folder / "runs.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")


def run_script(folder, *options):
    return subprocess.run([sys.executable, SCRIPT, folder / "classifier", folder, folder, *options], capture_output=True, text=True)


@pytest.mark.parametrize("task", ["sky", "d99"])
def test_a_test_with_a_variable_before_it_counts_with_its_class_for_an_old_and_a_new_task(tmp_path, task):
    write_inputs(tmp_path, task, "pass")

    done = run_script(tmp_path)

    assert done.returncode == 0, done.stderr
    assert "(a) runs with a meaningful result before the first claim: 1\n" in done.stdout
    assert "(b) test results: 1\n" in done.stdout
    assert "test results with no class, not meaningful: 0\n" in done.stdout


def test_a_test_result_with_no_class_is_shown_and_is_not_meaningful(tmp_path):
    write_inputs(tmp_path, "sky", "pass", command="python3 test_sky.py")

    done = run_script(tmp_path)

    assert "(a) runs with a meaningful result before the first claim: 0\n" in done.stdout
    assert "(b) test results: 1\n" in done.stdout
    assert "test results with no class, not meaningful: 1\n" in done.stdout


def test_a_run_of_a_task_with_no_class_definition_stops_the_script(tmp_path):
    write_inputs(tmp_path, "rain", "pass")

    done = run_script(tmp_path)

    assert done.returncode == 1
    assert "the task rain has no class definition" in done.stderr


def test_the_sources_show_which_fields_are_there_and_do_not_change_with_a_grade(tmp_path):
    write_inputs(tmp_path / "passed", "sky", "pass")
    write_inputs(tmp_path / "failed", "sky", "fail")

    passed = run_script(tmp_path / "passed", "--sources")
    failed = run_script(tmp_path / "failed", "--sources")

    assert passed.returncode == 0, passed.stderr
    assert "(d) model calls with timings.prompt_n: 2 of 2\n" in passed.stdout
    assert "(e), (g) and (h) runs with a status and a grade: 1 of 1\n" in passed.stdout
    assert "(c) and (f) repairs in the log, for each outcome: missing\n" in passed.stdout
    assert passed.stdout == failed.stdout
