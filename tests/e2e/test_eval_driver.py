"""The held-out evaluation driver (scripts/eval/), on a synthetic toy suite.

Nothing here comes from the held-out suite: the tasks are made up in each
test, the model and the sandbox are fakes, and docker is never called.
"""
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import atlas_arm
import baseline_arm as B
import driver
import grading as G
import report as R
import suite as S
from result import ArmResult
from run_context import run_context, sandbox_network


# --- a toy suite -----------------------------------------------------------------

def make_suite(root: Path, runtime="python3.13", extra=None) -> Path:
    task = root / "tasks" / "t01"
    files = {
        "task.json": json.dumps({"id": "t01", "mode": "work", "runtime": runtime,
                                 "network": False, "grader_timeout_s": 60,
                                 "kind": "cli", "lang": "python"}),
        "prompt.md": "Write answer.txt containing 42.\n",
        "grade": "#!/bin/sh\ngrep -q 42 answer.txt\n",
        "seed/README": "toy\n",
        "controls/pass/answer.txt": "42\n",
        "controls/fail/answer.txt": "41\n",
    }
    files.update(extra or {})
    for rel, text in files.items():
        (task / rel).parent.mkdir(parents=True, exist_ok=True)
        (task / rel).write_text(text)
    manifest = {"suite": "toy", "tasks": [{"id": "t01", "files": {
        rel: S.sha256_file(task / rel) for rel in files}}]}
    (root / "suite.json").write_text(json.dumps(manifest))
    return root


def fake_docker(argv, **kw):
    """Grades like the toy grader would: pass when the copy's answer.txt says 42.
    It also writes into the copy, which must never reach the original."""
    copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
    ok = (copy / "answer.txt").is_file() and "42" in (copy / "answer.txt").read_text()
    (copy / "grader-was-here").write_text("x")
    return subprocess.CompletedProcess(argv, 0 if ok else 1, "found 42" if ok else "no 42", "")


def test_a_frozen_suite_loads(tmp_path):
    tasks = S.load_suite(make_suite(tmp_path))
    assert [t.id for t in tasks] == ["t01"]
    assert tasks[0].prompt.startswith("Write answer.txt")


def test_the_check_gives_the_same_result_for_a_relative_and_an_absolute_path(tmp_path, monkeypatch):
    suite = make_suite(tmp_path / "s")
    monkeypatch.chdir(tmp_path)
    seen = []

    def recording_docker(argv, **kw):
        seen.append(next(a for a in argv if a.endswith(":/grade:ro")))
        return fake_docker(argv, **kw)

    monkeypatch.setattr(driver, "resolve_image", lambda image: "sha256:img")
    monkeypatch.setattr(driver, "check_controls",
                        lambda task, image: G.check_controls(task, image, run=recording_docker))
    # Exit 0: the controls of the toy task separate, from either path.
    assert driver.main(["check", "s", "--image", "img"]) == 0
    assert driver.main(["check", str(suite), "--image", "img"]) == 0
    # The grader is mounted by the same absolute path both times: docker
    # reads a relative host path as a volume name.
    assert len(seen) == 6  # two checks of three controls
    assert len(set(seen)) == 1
    assert Path(seen[0].split(":")[0]).is_absolute()


@pytest.mark.parametrize("tamper, want", [
    pytest.param(lambda t: (t / "prompt.md").write_text("changed\n"),
                 "changed since the freeze: prompt.md", id="a-changed-file"),
    pytest.param(lambda t: (t / "seed" / "extra.py").write_text("x\n"),
                 "added after the freeze: seed/extra.py", id="an-added-file"),
    pytest.param(lambda t: (t / "controls" / "fail" / "answer.txt").unlink(),
                 "missing: controls/fail/answer.txt", id="a-missing-file"),
])
def test_a_suite_that_changed_after_the_freeze_is_refused(tmp_path, tamper, want):
    root = make_suite(tmp_path)
    tamper(root / "tasks" / "t01")
    with pytest.raises(S.SuiteError, match=want):
        S.load_suite(root)


def test_a_runtime_the_sandbox_lacks_is_refused(tmp_path):
    suite = make_suite(tmp_path, runtime="cobol")
    with pytest.raises(S.SuiteError, match="runtime 'cobol'"):
        S.load_suite(suite)


# --- grading ---------------------------------------------------------------------

@pytest.mark.parametrize("code, outcome", [
    pytest.param(0, G.PASS, id="exit-0-passes"),
    pytest.param(1, G.FAIL, id="exit-1-fails"),
    pytest.param(2, G.GRADER_ERROR, id="exit-2-is-a-grader-error"),
    pytest.param(124, G.GRADER_ERROR, id="exit-124-timeout-is-a-grader-error"),
])
def test_only_exit_0_and_1_grade_the_work(code, outcome):
    assert G.outcome_of(code, "reason\n", "", 60).outcome == outcome


def test_the_grader_runs_sealed(tmp_path):
    task = S.load_suite(make_suite(tmp_path))[0]
    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")
    assert argv[:4] == ["docker", "run", "--rm", "--network"]
    assert argv[4] == "none"
    assert f"{task.grader}:/grade:ro" in argv
    assert argv[-6:] == ["sandbox:x", "-k", "5", "60", "/grade", "/w"]


def test_grading_uses_a_copy_and_leaves_the_workspace_alone(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "answer.txt").write_text("42\n")
    assert G.grade(task, ws, "img", run=fake_docker).outcome == G.PASS
    assert not (ws / "grader-was-here").exists()


def test_a_dangling_link_is_graded_as_a_link(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "answer.txt").write_text("42\n")
    (ws / "gone").symlink_to(tmp_path / "nowhere")
    seen = {}

    def docker(argv, **kw):
        copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
        seen["link"] = (copy / "gone").is_symlink()
        return fake_docker(argv, **kw)
    assert G.grade(task, ws, "img", run=docker).outcome == G.PASS
    assert seen["link"]


def test_a_workspace_that_cannot_be_copied_is_a_grader_error(tmp_path, monkeypatch):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]

    def fails(*a, **k):
        raise G.shutil.Error([("src", "dst", "unreadable")])
    monkeypatch.setattr(G.shutil, "copytree", fails)
    got = G.grade(task, tmp_path, "img", run=fake_docker)
    assert got.grader_state == "INDETERMINATE"
    assert "could not be copied" in got.reason


def test_a_grader_that_cannot_start_has_no_verdict(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "suite"))[0]

    def unavailable(argv, **kwargs):
        raise OSError("no container runtime")

    grade = G.grade(task, task.seed, "img", run=unavailable)
    assert grade.grader_state == "INDETERMINATE"
    assert "could not start" in grade.reason


def test_a_grader_container_that_outlives_its_time_limit_is_removed_by_its_name(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    calls = []
    run_timeouts = []

    def docker(argv, **kw):
        calls.append(argv)
        if argv[:2] == ["docker", "run"]:
            run_timeouts.append(kw["timeout"])
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return subprocess.CompletedProcess(argv, 0, "", "")

    got = G.grade(task, task.seed, "img", run=docker)

    assert got.grader_state == "INDETERMINATE"
    assert got.reason
    assert run_timeouts == [365]
    run, remove = calls
    assert remove == ["docker", "rm", "-f", run[run.index("--name") + 1]]


def test_a_grader_container_that_docker_cannot_remove_is_named_in_the_grade(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]

    def docker(argv, **kw):
        if argv[:2] == ["docker", "run"]:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return subprocess.CompletedProcess(argv, 1, "", "permission denied")

    got = G.grade(task, task.seed, "img", run=docker)

    assert got.outcome == G.GRADER_ERROR
    assert "outlived 60 s; docker did not remove the container eval-grade-" in got.reason
    assert got.reason.endswith("permission denied")


def test_a_grader_that_does_not_stop_at_its_time_limit_gets_a_kill_signal(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")

    # `timeout -k 5 60` sends the kill signal 5 s after the time limit, and then exits 137.
    assert argv[argv.index("timeout"):] == ["timeout", "sandbox:x", "-k", "5", "60", "/grade", "/w"]
    assert G.outcome_of(137, "", "", 60).outcome == G.GRADER_ERROR


def test_controls_that_do_not_separate_are_named(tmp_path):
    root = make_suite(tmp_path, extra={"controls/fail/answer.txt": "42\n"})
    task = S.load_suite(root)[0]
    assert G.check_controls(task, "img", run=fake_docker) == [
        "t01: controls/fail graded pass (found 42)"]


def test_a_grader_that_passes_the_untouched_seed_is_named(tmp_path):
    # The seed has the answer already. The two overlays still separate.
    root = make_suite(tmp_path, extra={"seed/answer.txt": "42\n"})
    task = S.load_suite(root)[0]
    assert G.check_controls(task, "img", run=fake_docker) == [
        "t01: the untouched seed graded pass (found 42)"]


# --- the ATLAS arm ---------------------------------------------------------------

@pytest.mark.parametrize("events, status, reason, turns, tokens", [
    pytest.param([{"type": "turn_start"}, {"type": "llm_call_end", "data": {"total_tokens": 900}},
                  {"type": "turn_start"},
                  {"type": "done", "data": {"status": "stopped", "reason": "repeat_detector"}}],
                 "stopped", "repeat_detector", 2, 900, id="the-sessions-own-done"),
    pytest.param([{"type": "done", "data": {}}],
                 "incomplete", "", 0, 0, id="a-done-without-status-is-incomplete"),
    pytest.param([{"type": "error", "data": {"error": "stream failed: reset"}}],
                 "no_terminal", "stream failed: reset", 0, 0, id="no-done-is-its-own-outcome"),
])
def test_the_atlas_arm_reports_how_the_session_ended(events, status, reason, turns, tokens):
    r = atlas_arm.result_of(events, 12.3)
    assert (r.status, r.reason, r.turns, r.tokens) == (status, reason, turns, tokens)


def test_the_atlas_arm_sends_what_the_tui_sends(tmp_path):
    task = S.load_suite(make_suite(tmp_path))[0]
    sent = {}

    class Resp:
        def __enter__(self):
            return iter([b'data: {"type":"done","data":{"status":"completed","reason":"x"}}\n',
                         b"data: [DONE]\n"])

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout):
        sent.update(json.loads(req.data))
        return Resp()
    r = atlas_arm.run_atlas(task, "http://proxy", "sub1", "sess1", 60, urlopen=urlopen)
    assert r.status == "completed"
    assert sent == {"message": task.prompt, "mode": "yolo", "sandbox_subdir": "sub1",
                    "session_id": "sess1", "task_contract": {"task_mode": "work"}}


# --- the baseline arm ------------------------------------------------------------

def test_the_first_tool_object_is_found_among_prose():
    reply = 'Sure. {"note": 1} then {"tool": "write_file", "path": "a", "content": "{x}"} done'
    assert B.first_json_object(reply) == {"tool": "write_file", "path": "a", "content": "{x}"}
    assert B.first_json_object("no json here") is None


def test_paths_stay_inside_the_workspace(tmp_path):
    ws = B.Workspace(tmp_path, "/workspace/run1")
    assert ws.resolve("a/b.py") == (tmp_path / "a" / "b.py").resolve()
    assert ws.resolve("/workspace/run1/c.py") == (tmp_path / "c.py").resolve()
    assert ws.resolve("../escape.py") is None
    assert ws.resolve("/etc/passwd") is None


class FakeServers:
    """The model replies from a script; the sandbox records each command."""

    def __init__(self, replies):
        self.replies, self.bodies, self.commands = list(replies), [], []

    def __call__(self, url, body, timeout):
        if url.endswith("/shell"):
            self.commands.append(body)
            return {"exit_code": 0, "stdout": "ok\n", "stderr": ""}
        self.bodies.append(body)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {"choices": [{"message": {"content": reply}}], "usage": {"total_tokens": 100}}


def _run_baseline(tmp_path, replies, budget=600):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    ws_dir = tmp_path / "ws"
    ws_dir.mkdir()
    fake = FakeServers(replies)
    r = B.run_baseline(task, B.Workspace(ws_dir, "/workspace/run1"), "http://llama",
                       "http://sandbox", budget, 32768, post=fake)
    return r, fake, ws_dir


def test_the_baseline_writes_runs_and_finishes(tmp_path):
    r, fake, ws = _run_baseline(tmp_path, [
        '{"tool": "write_file", "path": "answer.txt", "content": "42\\n"}',
        '{"tool": "run_command", "command": "cat answer.txt"}',
        '{"tool": "done", "summary": "wrote it"}'])
    assert (r.status, r.turns, r.tokens) == ("completed", 3, 300)
    assert (ws / "answer.txt").read_text() == "42\n"
    assert fake.commands == [{"command": "cat answer.txt", "cwd": "/workspace/run1", "timeout": 30}]


def test_the_baseline_samples_as_atlas_does_with_no_grammar(tmp_path):
    _, fake, _ = _run_baseline(tmp_path, ['{"tool": "done", "summary": "."}'])
    body = fake.bodies[0]
    assert body["samplers"] == ["top_k"]
    assert body["top_k"] == 1
    assert body["max_tokens"] == 8192
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert "grammar" not in body
    assert "response_format" not in body
    assert body["messages"][0]["content"] == B.SYSTEM_PROMPT


def test_a_reply_without_a_tool_object_is_answered_and_costs_a_turn(tmp_path):
    r, fake, _ = _run_baseline(tmp_path, ["I will now think about it.", '{"tool": "done", "summary": "."}'])
    assert r.turns == 2
    assert fake.bodies[1]["messages"][-1]["content"] == B.NO_JSON_REPLY


def test_the_budget_ends_the_run(tmp_path):
    r, _, _ = _run_baseline(tmp_path, [socket.timeout("slow")])
    assert (r.status, r.turns) == ("timed_out", 0)
    r, _, _ = _run_baseline(tmp_path / "b", ['{"tool": "done", "summary": "."}'], budget=0)
    assert r.status == "timed_out"


def test_a_command_timeout_is_capped_as_atlas_caps_it(tmp_path):
    _, fake, _ = _run_baseline(tmp_path, ['{"tool": "run_command", "command": "sleep 1", "timeout": 900}',
                                          '{"tool": "done", "summary": "."}'])
    assert fake.commands[0]["timeout"] == 300


def test_the_oldest_results_give_way_when_the_context_is_full():
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "task"},
            {"role": "assistant", "content": "a1"}, {"role": "user", "content": "x" * 90000},
            {"role": "assistant", "content": "a2"}, {"role": "user", "content": "recent"}]
    fitted = B.fit_context(msgs, 8192 + 20000)
    assert fitted[3]["content"] == "[result omitted: 90000 characters]"
    assert fitted[:2] == msgs[:2]
    assert fitted[5]["content"] == "recent"


# --- the report ------------------------------------------------------------------

def test_wilson_matches_a_known_interval():
    lo, hi = R.wilson(71, 84)
    assert (round(lo, 3), round(hi, 3)) == (0.753, 0.907)


def _rec(task, rep, status, grade, reason="x"):
    return {"task": task, "rep": rep, "status": status, "reason": reason, "grade": grade}


def test_the_summary_counts_false_completions_and_keeps_no_task_text():
    recs = [_rec("t1", 1, "completed", G.PASS), _rec("t1", 2, "completed", G.FAIL),
            _rec("t2", 1, "stopped", G.PASS), _rec("t3", 1, "completed", G.GRADER_ERROR)]
    s = R.arm_summary(recs)
    assert (s["graded"], s["passed"], s["grader_errors"]) == (3, 2, 1)
    assert (s["completed"], s["false_completed"], s["passed_not_completed"]) == (2, 1, 1)
    assert s["tasks_whose_repeats_disagree"] == 1
    assert "t1" not in json.dumps(s)
    assert "t2" not in json.dumps(s)


def test_report_excludes_non_verdicts_from_rates_and_comparisons(tmp_path, capsys):
    row = {"task": "private task", "status": "completed", "reason": "private ending", "grade_output": "private output"}
    rows = [dict(row, grade="pass"), dict(row, grade="fail"), dict(row, grader_state="UNCHECKED"),
            dict(row, grade="grader_error", grader_state="INDETERMINATE")]
    mixed, excluded = tmp_path / "mixed", tmp_path / "excluded"
    mixed.write_text("".join(json.dumps(r) + "\n" for r in rows))
    excluded.write_text("".join(json.dumps(r) + "\n" for r in rows[2:]))

    assert driver.main(["report", str(mixed), "--against", str(excluded)]) == 0
    output = capsys.readouterr().out
    assert "private" not in output
    comparison = json.loads(output)
    arm = comparison["atlas"]
    assert (arm["sessions"], arm["graded"], arm["passed"], arm["failed"]) == (4, 2, 1, 1)
    assert (arm["unchecked"], arm["indeterminate"], arm["pass_rate"]["rate"]) == (1, 1, 0.5)
    assert arm["false_completed_rate"] == arm["pass_rate"]
    assert arm["false_completed"] == 1
    other = comparison["baseline"]
    assert (other["sessions"], other["unchecked"], other["indeterminate"]) == (2, 1, 1)
    assert other["pass_rate"] == {"n": 0, "k": 0, "rate": None, "ci95": None}
    assert other["false_completed"] == 0
    assert "pass_rate_difference" not in comparison


@pytest.mark.parametrize(("fields", "error"), [
    ({"grade": "fail", "grader_state": "private value"}, "unknown grader_state"),
    ({"grade": "fail", "grader_state": "PASS"}, "disagrees"),
    ({"grade": "private value"}, "unknown check outcome"),
])
def test_report_rejects_bad_state_without_quoting_the_record(tmp_path, capsys, fields, error):
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(fields) + "\n")
    assert driver.main(["report", str(path)]) == 2
    printed = capsys.readouterr()
    assert error in printed.err
    assert "private" not in printed.err
    assert not printed.out


def test_the_report_gives_pass_rates_by_kind():
    recs = [dict(_rec("t1", 1, "completed", G.PASS), kind="cli"),
            dict(_rec("t2", 1, "completed", G.FAIL), kind="cli"),
            dict(_rec("t3", 1, "completed", G.PASS), kind="web"),
            _rec("t4", 1, "completed", G.PASS)]
    by_kind = R.arm_summary(recs)["pass_rate_by_kind"]
    assert {k: (v["k"], v["n"]) for k, v in by_kind.items()} == {
        "cli": (1, 2), "web": (1, 1), "unlabelled": (1, 1)}
    assert "t1" not in json.dumps(by_kind)


def test_the_arms_are_compared_with_an_interval():
    # Newcombe (1998), Statistics in Medicine 17:873, example (a), method 10:
    # 56/70 against 48/80 has the interval 0.0524 to 0.3339.
    a = [_rec(f"t{i}", 1, "completed", G.PASS if i < 56 else G.FAIL) for i in range(70)]
    b = [_rec(f"t{i}", 1, "completed", G.PASS if i < 48 else G.FAIL) for i in range(80)]
    d = R.compare(a, b)["pass_rate_difference"]
    assert d["estimate"] == 0.2
    assert d["ci95"] == [0.0524, 0.3339]


# --- the driver ------------------------------------------------------------------

def test_the_reliability_runner_loads():
    """stack_identity reaches the #241 checks through this loader; the other
    driver tests replace stack_identity, so none of them load the module."""
    rel = driver._reliability_runner()
    assert callable(rel.deployed_identity)
    assert callable(rel.stack_identity)


def test_the_development_stack_is_never_measured(tmp_path):
    args = driver.parse_args(["run", str(tmp_path), "--arm", "atlas", "--out", "o",
                              "--image", "i", "--compose-project", "atlas",
                              "--workspace-root", str(tmp_path), "--commit", "b0e6013"])
    _, problems = driver.stack_identity(args)
    assert problems
    assert "development stack" in problems[0]


class FakeHost:
    """docker, git and HTTP answers for a stack that is up: the grader image
    resolves, the sandbox is on one network, and the proxy and model server
    answer. Nothing here starts a container or reaches a network."""

    def __init__(self, internal="false", timeout=600):
        self.internal, self.timeout = internal, timeout

    def run(self, argv, **kw):
        joined = " ".join(argv)
        out = {"docker image inspect": "sha256:" + "ab" * 32,
               "rev-parse HEAD": "0123456789abcdef0123456789abcdef01234567",
               "status --porcelain": "",
               "docker ps": "cid1",
               "docker inspect": "atlaseval_sandbox-net",
               "docker network inspect": self.internal}
        text = next((v for k, v in out.items() if k in joined), "")
        return subprocess.CompletedProcess(argv, 0, text + "\n", "")

    def get(self, url, timeout):
        if url.endswith("/version"):
            return {"api_version": "1.0.0", "session_timeout_s": self.timeout}
        return {"default_generation_settings": {"n_ctx": 32768, "model": "gemma"},
                "model_path": "/models/gemma.gguf", "build_info": "b6000"}


def _run_driver(monkeypatch, tmp_path, host, arm="baseline"):
    suite = make_suite(tmp_path / "s")
    out = tmp_path / "records.jsonl"
    monkeypatch.setattr(driver, "stack_identity", lambda args: ({"commit": "b0e6013"}, []))
    monkeypatch.setattr(driver, "run_context",
                        lambda args, root: run_context(args, root, run=host.run, get=host.get))
    monkeypatch.setattr(driver, "run_baseline",
                        lambda *a, **k: ArmResult("completed", "done", 9.0, 3, 500))
    monkeypatch.setattr(driver, "run_atlas",
                        lambda *a, **k: ArmResult("completed", "deliverables_demonstrated", 9.0, 3, 500))
    monkeypatch.setattr(driver, "grade",
                        lambda task, ws, image: G.Grade(G.PASS, "ok", f"ok\ngraded with {image}\n"))
    code = driver.main(["run", str(suite), "--arm", arm, "--out", str(out), "--image", "sandbox:eval",
                        "--compose-project", "atlaseval", "--workspace-root", str(tmp_path / "w"),
                        "--repeats", "2", "--commit", "b0e6013"])
    recs = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    return code, recs, suite


def test_a_record_ties_its_result_to_suite_image_session_and_model(tmp_path, monkeypatch):
    """#275: every field that ties a result to the frozen suite, the grader
    image, the session, the driver and the model."""
    code, recs, suite = _run_driver(monkeypatch, tmp_path, FakeHost())
    assert code == 0
    assert len(recs) == 2
    r = recs[0]
    assert r["suite_sha256"] == S.sha256_file(suite / "suite.json")
    assert (r["kind"], r["lang"], r["task_network"]) == ("cli", "python", False)
    assert r["grader_image"] == {"ref": "sandbox:eval", "id": "sha256:" + "ab" * 32}
    assert r["grader_state"] == "PASS"
    assert "graded with sha256:" in r["grade_output"]     # graded by ID, whole output kept
    assert r["subdir"].startswith("eval-baseline-")
    assert r["subdir"] != recs[1]["subdir"]
    assert r["started_utc"].endswith("Z")
    assert "T" in r["started_utc"]
    assert r["sandbox_network"] == {"egress": True, "networks": {"atlaseval_sandbox-net": False}}
    assert r["driver"] == {"commit": "0123456789abcdef0123456789abcdef01234567", "dirty": False}
    assert r["context_tokens"] == 32768
    assert r["model"] == {"n_ctx": 32768, "model": "gemma",
                          "model_path": "/models/gemma.gguf", "build_info": "b6000"}
    assert r["session_timeout_s"] == 600
    assert r["stack"] == {"commit": "b0e6013"}
    assert (tmp_path / "w").is_dir()
    assert len(list((tmp_path / "w").iterdir())) == 2


def test_a_budget_that_is_not_the_stacks_is_refused(tmp_path, monkeypatch):
    code, recs, _ = _run_driver(monkeypatch, tmp_path, FakeHost(timeout=900))
    assert code == 2
    assert recs == []


def test_an_older_proxy_that_reports_no_timeout_is_recorded_as_such(tmp_path, monkeypatch):
    code, recs, _ = _run_driver(monkeypatch, tmp_path, FakeHost(timeout=None), arm="atlas")
    assert code == 0
    assert recs[0]["session_timeout_s"] is None
    assert "model" not in recs[0]


def test_an_internal_sandbox_network_has_no_egress():
    # A sandbox on a network that is not internal has egress: the record test
    # above checks that case.
    host = FakeHost(internal="true")
    assert sandbox_network("atlaseval", run=host.run) == {
        "egress": False, "networks": {"atlaseval_sandbox-net": True}}

    def network_mode_none(argv, **kw):
        return subprocess.CompletedProcess(argv, 0, "cid1\n" if argv[1] == "ps" else "none\n", "")
    assert sandbox_network("atlaseval", run=network_mode_none) == {
        "egress": False, "networks": {"none": True}}


def test_a_grader_image_docker_does_not_know_is_refused_before_any_check(tmp_path, monkeypatch):
    def unknown(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, "", "No such image")
    assert G.resolve_image("sandbox:gone", run=unknown) == ""
    graded = []
    monkeypatch.setattr(driver, "resolve_image", lambda image: "")
    monkeypatch.setattr(driver, "check_controls", lambda t, image: graded.append(image) or [])
    assert driver.main(["check", str(make_suite(tmp_path)), "--image", "sandbox:gone"]) == 2
    assert graded == []


def test_the_grader_output_is_kept_whole_up_to_the_cap():
    assert G.full_output("a\nb\n", "warn\n") == "a\nb\n\n[stderr]\nwarn\n"
    big = G.full_output("x" * (G.OUTPUT_CAP + 5), "")
    assert big.startswith("x" * 10)
    assert big.endswith(f"[cut: the grader wrote {G.OUTPUT_CAP + 5} characters]")


def test_an_unknown_task_id_is_refused(tmp_path):
    tasks = S.load_suite(make_suite(tmp_path))
    with pytest.raises(S.SuiteError, match="not in the suite: t99"):
        driver.select(tasks, "t01,t99")
