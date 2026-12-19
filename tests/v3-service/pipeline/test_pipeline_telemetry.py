"""D8: the live service writes stage telemetry.

V3PipelineService used to construct every stage without telemetry_dir, so
all documented telemetry/*.jsonl was bench-only and the live orchestrator
was unmeasurable. The service now resolves ATLAS_V3_TELEMETRY_DIR, passes
it to the stages, and pipeline.run appends one pipeline_summary.jsonl line
per task — fail-soft in every direction.
"""

import base64
import hashlib
import json
import os
import stat
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import adapters
import pipeline as v3pipeline
import pool_capture
import scoring


# Python that does not parse: the first reply of the telemetry runs.
NO_PARSE_PY = "def broken(:\n    pass\n"


class FakeLLM:
    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        return "<think>still thinking", 3, 1.0


class FakeEmbed:
    def __call__(self, text):
        return []


def _make_service(monkeypatch):
    monkeypatch.setattr(adapters, "LLMAdapter", FakeLLM)
    monkeypatch.setattr(adapters, "EmbedAdapter", FakeEmbed)
    monkeypatch.setattr(scoring, "classify_task_type", lambda p: "algorithmic")

    service = v3pipeline.V3PipelineService()
    service.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None, budget_tier="standard":
            SimpleNamespace(candidates=["def a():\n    return render_a()\n",
                                        "def b():\n    return render_b()\n",
                                        "def c():\n    return render_c()\n"],
                            total_tokens=0))
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id, max_repairs:
            SimpleNamespace(repairs=[], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=False, total_tokens=0,
                                         total_iterations=1, winning_code=""))
    return service


def test_env_dir_reaches_stages_and_summary_is_written(monkeypatch, tmp_path):
    tdir = tmp_path / "telemetry"
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", str(tdir))
    service = _make_service(monkeypatch)

    # The resolved dir is wired through to the stages the service builds.
    assert service.telemetry_dir == tdir
    fresh = v3pipeline.V3PipelineService()
    assert fresh.plan_search.telemetry_dir == tdir
    assert fresh.pr_cot.telemetry_dir == tdir
    assert fresh.refinement_loop.telemetry_dir == tdir

    result = service.run("write a real dashboard", task_id="d8-summary", file_path="app.py",
                         first_reply={"code": NO_PARSE_PY, "gates_passed": True})

    summary_file = tdir / "pipeline_summary.jsonl"
    assert summary_file.exists()
    lines = summary_file.read_text().strip().splitlines()
    assert len(lines) == 1
    line = json.loads(lines[0])
    assert line["schema"] == "v3_pipeline_summary_v1"
    assert line["task_id"] == "d8-summary"
    assert line["passed"] is False
    assert line["phase_solved"] == "no_replacement"
    # Fully mocked runs can complete inside a millisecond and round to 0.
    assert line["total_time_ms"] >= 0

    phases = {p["phase"]: p for p in line["phases"]}
    # The first reply was checked, generation ran, the structural veto took
    # each candidate that parses (each calls a name nothing defines), repair
    # ran, and the fallback closed the run.
    for expected in ("probe", "generation", "sandbox", "veto",
                     "repair_pr_cot", "fallback"):
        assert expected in phases, f"missing phase {expected}: {line['phases']}"
    # The first reply is not vetoed, and it failed the parse check.
    assert phases["fallback"]["outcome"] == "fallback_unverified"
    for p in line["phases"]:
        assert p["duration_ms"] >= 0

    # The first reply is hard, so two rounds of 3 candidates ran.
    assert len(line["veto_events"]) == 6
    assert all(v["stage"] == "structural_veto" for v in line["veto_events"])

    # And the events in the result agree with what was summarized.
    assert result["phase_solved"] == "no_replacement"


def test_disable_value_turns_telemetry_off(monkeypatch, tmp_path):
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    service = _make_service(monkeypatch)
    assert service.telemetry_dir is None

    result = service.run("write a real dashboard", task_id="d8-off", file_path="app.py",
                         first_reply={"code": NO_PARSE_PY, "gates_passed": True})
    assert result["phase_solved"] == "no_replacement"
    assert not list(tmp_path.iterdir())


def test_unwritable_dir_disables_without_breaking_generation(monkeypatch, tmp_path, capsys):
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file, not a directory")
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", str(blocker / "telemetry"))
    service = _make_service(monkeypatch)
    assert service.telemetry_dir is None
    # One line at start says so, with the repair that keeps a volume's data.
    assert (f"docker compose run --rm --no-deps --user root v3-service chown -R {os.getuid()}:{os.getgid()} "
            f"{blocker / 'telemetry'}") in capsys.readouterr().out

    result = service.run("write a real dashboard", task_id="d8-unwritable", file_path="app.py",
                         first_reply={"code": NO_PARSE_PY, "gates_passed": True})
    assert result["phase_solved"] == "no_replacement"


# =====================================================================
# Benchmark-only candidate-pool capture.
#
# Suite A retained one number per verification -- a boolean -- so a
# candidate that scored 9/10 and one that scored 0/10 reached the contract
# record identically, and every rejected candidate's bytes were gone by the
# time the run ended. That made the measured 0/N pattern unattributable:
# nothing retained could separate a wrong candidate from a wrong answer
# key. Capture writes the pool, the per-case expected/actual pairs and the
# selection identities to one file, off unless a path is configured, and
# changes no decision on the way.
# =====================================================================

# Final newline included: the fenced body comes out of extract_code exactly
# as written, so this is the byte string the probe actually enters the
# pipeline with, and capture is required to reproduce it exactly rather than
# approximately.
CAP_ZERO = "def solve(x):\n    return x + 1\n"
CAP_ONE = "def solve(x):\n    return x + 2"
CAP_TWO = "def solve(x):\n    return x + 3"


# The caller's gates refused the first reply, so 3 candidates are the pool:
# candidate zero and the two rivals.
REFUSED_FIRST_REPLY = {"code": CAP_ZERO, "gates_passed": False}


class CaptureLLM:
    """Returns candidate zero's source for every probe attempt."""

    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        # The fence closes right after the artifact's own terminator: what is
        # inside the fence is exactly CAP_ZERO, and that is what comes out.
        return f"```python\n{CAP_ZERO}```", 5, 1.0


def _capture_service(monkeypatch):
    """A service whose pool is candidate zero plus two generated rivals."""
    monkeypatch.setattr(adapters, "LLMAdapter", CaptureLLM)
    monkeypatch.setattr(adapters, "EmbedAdapter", FakeEmbed)
    monkeypatch.setattr(scoring, "classify_task_type", lambda p: "algorithmic")
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")

    service = v3pipeline.V3PipelineService()
    service.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None,
        budget_tier="standard":
            SimpleNamespace(candidates=[CAP_ONE, CAP_TWO], total_tokens=0))
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id, max_repairs:
            SimpleNamespace(repairs=[], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=False, total_tokens=0,
                                         total_iterations=1, winning_code=""))
    return service


def _capture_records(path: Path):
    return [json.loads(line) for line in
            path.read_text().splitlines() if line.strip()]


def _of_type(records, kind):
    return [r for r in records if r.get("type") == kind]


def test_interrupted_capture_flushes_pending_lens_candidate(
        monkeypatch, tmp_path):
    """A scored candidate survives cancellation before sandbox evaluation."""
    sink = tmp_path / "pending.jsonl"
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(sink))
    capture = pool_capture._PoolCapture.from_env()
    capture.bind("pending-task")
    capture.identify("pending-request", "pending-invocation")
    capture.note_lens_candidate(
        role="generated", index=1, code=CAP_ONE,
        phase="plansearch_scored",
        lens={"energy": 1.25, "energy_norm": 0.4,
              "energy_calibrated": True,
              "token_assertion": {"input_tokens": 10},
              "per_step_token_assertion": {"input_tokens": 10}})
    capture.close(None)

    evaluations = _of_type(_capture_records(sink), "candidate_evaluation")
    assert len(evaluations) == 1
    rec = evaluations[0]
    assert rec["role"] == "generated"
    assert rec["phase"] == "plansearch_scored"
    assert rec["accepted"] is False
    assert rec["contract_record_source"] == "not_built_in_production"
    assert rec["lens"]["energy"] == 1.25


def _run_captured(monkeypatch, tmp_path, task_id="cap"):
    sink = tmp_path / "pool.jsonl"
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(sink))
    service = _capture_service(monkeypatch)
    result = service.run("add one to the number on stdin", task_id=task_id,
                         file_path="/workspace/e2e/solve.py",
                         first_reply=REFUSED_FIRST_REPLY)
    return result, sink


def test_capture_is_inert_without_the_environment_variable(monkeypatch, tmp_path):
    """Unset means no sink is opened and no file appears, not an empty file."""
    monkeypatch.delenv(pool_capture.CAPTURE_ENV, raising=False)
    capture = pool_capture._PoolCapture.from_env()
    assert capture.enabled is False
    assert capture.path is None

    service = _capture_service(monkeypatch)
    service.run("add one", task_id="cap-off", file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)
    assert list(tmp_path.iterdir()) == []


def test_exact_candidate_bytes_round_trip_with_hash_and_length(monkeypatch, tmp_path):
    """The pool is retained as bytes, not as a summary of bytes."""
    _, sink = _run_captured(monkeypatch, tmp_path)
    evaluations = _of_type(_capture_records(sink), "candidate_evaluation")
    assert evaluations, "no candidate_evaluation records written"

    seen = set()
    for rec in evaluations:
        raw = base64.b64decode(rec["code_b64"])
        assert raw.decode("utf-8") in (CAP_ZERO, CAP_ONE, CAP_TWO)
        assert rec["code_sha256"] == hashlib.sha256(raw).hexdigest()
        assert rec["code_bytes"] == len(raw)
        seen.add(raw.decode("utf-8"))
    assert seen == {CAP_ZERO, CAP_ONE, CAP_TWO}


def test_candidate_zero_is_identified_as_such(monkeypatch, tmp_path):
    """Candidate zero is the probe, not merely index 0 of a sorted pool."""
    _, sink = _run_captured(monkeypatch, tmp_path)
    evaluations = _of_type(_capture_records(sink), "candidate_evaluation")
    zeros = [r for r in evaluations if r["role"] == "candidate_zero"]
    assert len(zeros) == 1
    assert base64.b64decode(zeros[0]["code_b64"]).decode() == CAP_ZERO
    assert {r["role"] for r in evaluations} >= {"candidate_zero", "generated"}


def test_selection_summary_names_only_captured_identities(monkeypatch, tmp_path):
    """A selection that references a hash no capture record carries cannot be
    adjudicated offline."""
    result, sink = _run_captured(monkeypatch, tmp_path)
    records = _capture_records(sink)
    summaries = _of_type(records, "selection_summary")
    assert len(summaries) == 1
    summary = summaries[0]
    known = {r["code_sha256"] for r in _of_type(records, "candidate_evaluation")}
    assert set(summary["pool"]) <= known
    assert summary["service_returned_candidate_hash"] in known
    assert summary["service_returned_candidate_hash"] == \
        hashlib.sha256(result["code"].encode()).hexdigest()
    for key in ("lens_index", "evidence_index", "verified_index",
                "selection_status", "selection_reason", "tied_count",
                "incomparable_count", "ineligible_count", "session_id",
                "phase"):
        assert key in summary, key


def test_capture_status_closes_the_file(monkeypatch, tmp_path):
    _, sink = _run_captured(monkeypatch, tmp_path)
    status = _of_type(_capture_records(sink), "capture_status")
    assert len(status) == 1
    assert status[0]["limit_reached"] is False
    assert status[0]["write_error"] == ""
    assert status[0]["records_written"] > 0
    assert status[0]["bytes_written"] > 0
    assert status[0]["max_bytes"] == pool_capture.CAPTURE_DEFAULT_MAX_BYTES


def test_capture_changes_no_decision_and_no_public_surface(monkeypatch, tmp_path):
    """Off versus on must be indistinguishable to every caller."""
    monkeypatch.delenv(pool_capture.CAPTURE_ENV, raising=False)
    off = _capture_service(monkeypatch).run(
        "add one", task_id="cap-cmp", file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)
    _, sink = _run_captured(monkeypatch, tmp_path, task_id="cap-cmp")
    on = _capture_service(monkeypatch).run(
        "add one", task_id="cap-cmp", file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)

    def comparable(r):
        return {k: v for k, v in r.items()
                if k not in ("total_time_ms", "events")}

    assert comparable(off) == comparable(on)
    assert [(e.get("stage"), e.get("detail")) for e in off["events"]] == \
        [(e.get("stage"), e.get("detail")) for e in on["events"]]

    # No candidate's source may ride out on an event, and the two rejected
    # candidates must not appear anywhere outside the sink.
    blob = json.dumps(on["events"])
    for code in (CAP_ZERO, CAP_TWO):
        assert code not in blob
        assert code[:20] not in blob
    assert sink.exists()


def test_a_capture_failure_never_changes_the_result(monkeypatch, tmp_path):
    """An unwritable sink degrades the diagnostic, never the pipeline."""
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file, not a directory")
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(blocker / "pool.jsonl"))
    broken = _capture_service(monkeypatch).run(
        "add one", task_id="cap-fail", file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)

    monkeypatch.delenv(pool_capture.CAPTURE_ENV, raising=False)
    clean = _capture_service(monkeypatch).run(
        "add one", task_id="cap-fail", file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)
    assert broken["passed"] == clean["passed"]
    assert broken["code"] == clean["code"]
    assert broken["phase_solved"] == clean["phase_solved"]


def test_a_relative_path_or_missing_parent_disables_capture(monkeypatch, tmp_path):
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, "pool.jsonl")
    assert pool_capture._PoolCapture.from_env().enabled is False

    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(tmp_path / "gone" / "p.jsonl"))
    assert pool_capture._PoolCapture.from_env().enabled is False


def test_capture_refuses_to_follow_a_pre_existing_symlink(monkeypatch, tmp_path):
    target = tmp_path / "target.jsonl"
    target.write_text("")
    link = tmp_path / "pool.jsonl"
    link.symlink_to(target)
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(link))
    capture = pool_capture._PoolCapture.from_env()
    assert capture.enabled is False
    assert target.read_text() == ""


def test_the_sink_is_owner_only(monkeypatch, tmp_path):
    _, sink = _run_captured(monkeypatch, tmp_path)
    mode = stat.S_IMODE(sink.stat().st_mode)
    assert mode == 0o600, oct(mode)


def test_the_byte_cap_never_emits_a_partial_line(monkeypatch, tmp_path):
    """A record that will not fit is not written at all."""
    sink = tmp_path / "pool.jsonl"
    monkeypatch.setenv(pool_capture.CAPTURE_ENV, str(sink))
    monkeypatch.setattr(pool_capture, "CAPTURE_DEFAULT_MAX_BYTES", 900)
    service = _capture_service(monkeypatch)
    service.run("add one", task_id="cap-limit",
                file_path="/workspace/e2e/solve.py",
        first_reply=REFUSED_FIRST_REPLY)

    text = sink.read_text()
    assert text.endswith("\n")
    records = _capture_records(sink)
    for line in text.splitlines():
        json.loads(line)          # every line is a complete record
    assert len(sink.read_bytes()) <= 900
    marker = _of_type(records, "capture_status")
    assert marker
    assert marker[-1]["limit_reached"] is True


def test_concurrent_writers_append_complete_unique_records(tmp_path):
    """Two V3 worker processes share one sink; flock is the only reason the
    lines do not interleave."""
    sink = tmp_path / "pool.jsonl"
    writer = textwrap.dedent(f"""
        import os, sys
        sys.path.insert(0, {str(PROJECT_ROOT / "services" / "v3-service")!r})
        os.environ["ATLAS_V3_CAPTURE_POOL"] = {str(sink)!r}
        import pool_capture
        cap = pool_capture._PoolCapture.from_env()
        assert cap.enabled
        tag = sys.argv[1]
        for i in range(200):
            cap.write({{"type": "candidate_evaluation", "session_id": tag,
                       "candidate_index": i, "code_b64": "A" * 400}})
        cap.close()
    """)
    script = tmp_path / "writer.py"
    script.write_text(writer)
    procs = [subprocess.Popen([sys.executable, str(script), f"w{i}"])
             for i in range(4)]
    for p in procs:
        assert p.wait() == 0

    lines = [line for line in sink.read_text().splitlines() if line.strip()]
    parsed = [json.loads(line) for line in lines]
    evaluations = [r for r in parsed if r["type"] == "candidate_evaluation"]
    assert len(evaluations) == 800
    assert len({(r["session_id"], r["candidate_index"])
                for r in evaluations}) == 800


def test_capture_output_is_excluded_from_git():
    """The sink is a benchmark artifact; a committed pool is a code leak."""
    check = subprocess.run(
        ["git", "check-ignore", "-q",
         "redteam/runs/diagnostic/pool.jsonl"],
        cwd=str(PROJECT_ROOT))
    assert check.returncode == 0, "the capture location is not gitignored"


def test_candidate_bytes_reach_no_serialiser_or_emitter():
    """Source sentinel: the writer is referenced only where the pool exists.
    A capture call inside an emitter, a response builder or a log formatter is
    how benchmark-only bytes become production output."""
    v3dir = PROJECT_ROOT / "services" / "v3-service"
    owners = sorted(p.name for p in v3dir.glob("*.py")
                    if "_PoolCapture" in p.read_text()
                    or "CAPTURE_ENV" in p.read_text())
    assert owners == ["pipeline.py", "pool_capture.py"], owners

    source = (v3dir / "pool_capture.py").read_text()
    assert "code_b64" in source
    for module in ("main.py", "adapters.py", "contract.py", "scoring.py",
                   "structured_log.py"):
        text = (v3dir / module).read_text()
        assert "code_b64" not in text, module
        assert "ATLAS_V3_CAPTURE_POOL" not in text, module


def test_no_new_field_reaches_any_public_surface():
    """The shadow pool is a file. It is not a response, an envelope or a
    wire type, and no Go field exists for it."""
    v3dir = PROJECT_ROOT / "services" / "v3-service"
    response_block = (v3dir / "main.py").read_text().split(
        "response = {", 1)[1].split("}", 1)[0]
    for leaked in ("incumbent", "shadow", "consensus", "cluster"):
        assert leaked not in response_block, leaked
    for module in ("contract.py", "adapters.py"):
        text = (v3dir / module).read_text()
        assert "incumbent" not in text, module
    proxy = PROJECT_ROOT / "services" / "proxy"
    wire_files = list((proxy / "internal" / "wire").glob("*.go"))
    assert wire_files, "services/proxy/internal/wire holds no Go file"
    contract_files = list((proxy / "internal" / "taskcontract").glob("*.go"))
    assert contract_files, "services/proxy/internal/taskcontract holds no Go file"
    go = "".join(path.read_text() for path in [proxy / "internal" / "v3client" / "client.go", *wire_files, *contract_files])
    for leaked in ("incumbent", "Incumbent", "shadow_comparison"):
        assert leaked not in go, leaked
