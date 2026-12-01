"""Flow test: one write turn of a client goes through the real V3 pipeline code of ATLAS 3.x (checkout ../atlas-dev).

The turn is the input: the transcript of the client and the first reply of the model.
A tool call in the schema of the client is the output.
The model and the sandbox are scripted, so the test runs on a CPU. It shows the flow. It does not show a gain.

Run: ATLAS_CHECKOUT=<checkout of inferstep/ATLAS, commit fca6942> python3 v3_turn.py
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.environ.get("ATLAS_CHECKOUT", "../atlas-dev") + "/services/v3-service")
os.environ["ATLAS_V3_TELEMETRY_DIR"] = "off"
import adapters      # noqa: E402  (the V3 service)
import pipeline      # noqa: E402
import scoring       # noqa: E402

import flow          # noqa: E402  (the gates and the known file text, from the transcript)
from flow import PROFILE  # noqa: E402


class ScriptedModel:
    """Gives the scripted file bodies in order, then repeats the last body. Keeps the start of each prompt."""
    script, prompts = [], []
    avg_call_ms = 0.0

    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        type(self).prompts.append(" ".join(prompt.split())[:70])
        body = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        return f"```python\n{body}```", 20, 1.0


class LocalSandbox:
    """Runs a Python candidate in a child process. It has no project files, as the scratch sandbox of 4.0."""

    def __init__(self, project_files=None):
        pass

    def syntax_check(self, code, language, filename=""):
        try:
            compile(code, filename or "candidate.py", "exec")
        except SyntaxError as error:
            return False, "", str(error)
        return True, "", ""

    def __call__(self, code, test_input="", **_):
        run = subprocess.run([sys.executable, "-I", "-c", code], input=test_input, capture_output=True, text=True, timeout=10)
        return run.returncode == 0, run.stdout, run.stderr

    def run_command(self, command, files=None, cwd="/workspace", timeout=60):
        return False, "", "no project", {"exit_code": 1, "elapsed_ms": 1, "outcome": "unavailable"}


def service():
    adapters.LLMAdapter, adapters.SandboxAdapter = ScriptedModel, LocalSandbox
    adapters.EmbedAdapter = lambda: (lambda text: [])
    for name in ("INFERENCE_URL", "LENS_URL", "SANDBOX_URL"):
        setattr(adapters, name, "http://127.0.0.1:9")      # no live service
    # The lens is deleted in 4.0. A neutral score takes its place. Without these three lines the run stops (see the end).
    scoring.score_candidate = lambda code: (5.0, 0.5, False)
    scoring.score_candidate_combined = lambda code: dict(scoring.NEUTRAL_COMBINED)
    scoring.score_candidate_per_step = lambda code: None
    return pipeline.V3PipelineService()


def turn_to_v3(request, answer):
    """The input of V3 from one turn, or None when the reply does not write one code file."""
    calls = answer["choices"][0]["message"].get("tool_calls") or []
    if len(calls) != 1 or calls[0]["function"]["name"] not in (PROFILE["write"], PROFILE["edit"]):
        return None       # shortcut: one write call for each reply; a reply with more calls passes through
    arguments, error = flow.arguments_of(calls[0])
    files = flow.known_files(request["messages"])
    if error:
        return None
    candidate, error = flow.text_after(calls[0]["function"]["name"], arguments, files)
    path = arguments[PROFILE["path"]]
    if candidate is None or not path.endswith(".py"):
        return None
    task = next(m["content"] for m in reversed(request["messages"]) if m["role"] == "user")
    return {"call": calls[0], "candidate": candidate, "problem": task, "file_path": path,
            "baseline_code": files.get(path, ""), "files": files}


def edit_arguments(old_text, new_text):
    """The smallest block of lines that changed, made wider until the old block occurs one time."""
    old, new = old_text.splitlines(keepends=True), new_text.splitlines(keepends=True)
    start = end = 0
    while start < min(len(old), len(new)) and old[start] == new[start]:
        start += 1
    while end < min(len(old), len(new)) - start and old[-1 - end] == new[-1 - end]:
        end += 1
    while old_text.count("".join(old[start:len(old) - end])) != 1 and (start or end):
        start, end = max(start - 1, 0), max(end - 1, 0)
    return "".join(old[start:len(old) - end]), "".join(new[start:len(new) - end])


def v3_to_reply(turn, code):
    """The file body that V3 selected, as one tool call of the client: the same tool and the same call id."""
    name, path = turn["call"]["function"]["name"], turn["file_path"]
    if name == PROFILE["write"] or not turn["baseline_code"]:
        name, arguments = PROFILE["write"], {PROFILE["path"]: path, PROFILE["content"]: code}
    else:
        old, new = edit_arguments(turn["baseline_code"], code)
        arguments = {PROFILE["path"]: path, PROFILE["old"]: old, PROFILE["new"]: new}
    call = {"id": turn["call"]["id"], "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
    return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [call]}}]}


def run_write_turn(request, answer, later_bodies, budget_ms=60000, candidates=None):
    """One turn through V3. `later_bodies` are the file bodies that the scripted model gives after the first reply."""
    turn = turn_to_v3(request, answer)
    if turn is None:
        return answer, {"v3": "not used"}
    # V3 makes its own first candidate ("probe"). It has no input for the reply that the model already gave.
    ScriptedModel.script, ScriptedModel.prompts = [turn["candidate"]] + later_bodies, []
    stages = []
    result = service().run(turn["problem"], task_id="turn", file_path=turn["file_path"], files=turn["files"],
                           baseline_code=turn["baseline_code"], budget_ms=budget_ms, diagnostic_total_candidates=candidates,
                           progress_callback=lambda stage, detail, **data: stages.append(stage))
    record = {"v3": "passed" if result["passed"] else "failed", "phase": result.get("phase_solved"),
              "stages": stages, "model_calls": len(ScriptedModel.prompts), "prompts": list(ScriptedModel.prompts)}
    if result["passed"] and result["code"] == turn["baseline_code"]:
        record["v3"] = "no replacement"             # V3 selected the file as it is now ("incumbent")
    if record["v3"] != "passed" or result["code"] == turn["candidate"]:
        return answer, record                       # deliver the reply of the model as it is
    reply = v3_to_reply(turn, result["code"])
    assert flow.check_reply(reply, request["tools"], turn["files"]) == [], "the call from V3 must pass the gates"
    return reply, record


if __name__ == "__main__":
    from flow_check import REQUEST, call, reply

    GOOD = "def add(a, b):\n    return a + b\n"
    CRASH = "def add(a, b):\n    return a + b\nprint(total)\n"
    edit_good = reply(call("e", "edit", path="a.py", oldString="a - b", newString="a + b"))
    edit_crash = reply(call("e", "edit", path="a.py", oldString="    return a - b", newString="    return a + b\nprint(total)"))

    def show(label, delivered, record):
        print(f"\n{label}\n  V3: {record['v3']}, phase {record.get('phase')}, model calls in V3: {record.get('model_calls')}")
        print("  stages:", " > ".join(record.get("stages", [])))
        for prompt in record.get("prompts", []):
            print("  prompt:", prompt)
        message = delivered["choices"][0]["message"]
        print("  delivered:", [(c["function"]["name"], c["function"]["arguments"]) for c in message.get("tool_calls") or []])

    new_crash = reply(call("w", "write", path="new.py", content=CRASH))
    cases = {
        "1. The file exists. The first reply is correct.": run_write_turn(REQUEST, edit_good, []),
        "2. The file exists. The first reply crashes.": run_write_turn(REQUEST, edit_crash, [GOOD]),
        "3. The same as 2, with a budget of 1 millisecond.": run_write_turn(REQUEST, edit_crash, [GOOD], budget_ms=1),
        "4. A new file. The first reply crashes. 3 candidates, the last 2 are correct.":
            run_write_turn(REQUEST, new_crash, [CRASH, GOOD], candidates=3),
        "5. A new file. Each candidate crashes. 3 candidates.": run_write_turn(REQUEST, new_crash, [], candidates=3),
        "6. A reply that reads a file.": run_write_turn(REQUEST, reply(call("r", "read", path="b.py")), []),
    }
    for label, (delivered, record) in cases.items():
        show(label, delivered, record)

    # The signals of 2026-11-11. An assert that fails after a change of V3 shows which defect the change removed.
    delivered, records = zip(*cases.values())
    assert delivered[0] is edit_good and records[0]["model_calls"] == 2            # a correct reply costs 2 more model calls
    assert "plansearch" not in records[1]["stages"]                                # no lens score: 1 candidate each time
    assert records[1]["v3"] == "no replacement" and delivered[1] is edit_crash     # the old file "passes": no repair stage runs
    assert records[2]["model_calls"] == 2                                          # the budget did not stop a model call
    assert {"plansearch", "divsampling", "sandbox_pass", "selected"} <= set(records[3]["stages"])
    assert json.loads(delivered[3]["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"])["content"] == GOOD
    assert {"pr_cot", "refinement_skip"} <= set(records[4]["stages"]) and records[4]["model_calls"] == 15
    assert delivered[4] is new_crash and records[5] == {"v3": "not used"}

    # The output side: a file body from V3 becomes an edit call that passes the gates of the client profile.
    files = flow.known_files(REQUEST["messages"])
    turn = turn_to_v3(REQUEST, edit_crash)
    as_edit = v3_to_reply(turn, files["a.py"].replace("a - b", "a + b"))
    assert json.loads(as_edit["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]) == {
        "path": "a.py", "oldString": "    return a - b", "newString": "    return a + b"}
    assert flow.check_reply(as_edit, REQUEST["tools"], files) == []

    # Without a score in place of the lens, the first score call stops the run.
    import importlib
    importlib.reload(scoring)
    pipeline.scoring = scoring
    ScriptedModel.script = [GOOD]
    try:
        pipeline.V3PipelineService().run("task", file_path="a.py", baseline_code=GOOD, budget_ms=60000)
        raise AssertionError("the run must stop without the lens")
    except scoring.LensUnavailable:
        pass
    print("\nv3_turn: each signal is as recorded")
