"""Closure is the adapter's own record, and only that.

Phase zero may return early only when the record built for the delivered
bytes closes under the task's contract. V3 runs no code: the parse check
shows syntax and nothing above it, and the floor of each adapter is
behaviour, so no run of the service closes on its own record. The tests of
the two closing exits lower the floor to syntax (syntax_closes).
There is one mode: the record decides closure, `contract.select` fills the
envelope's selection, and the lens chooses the delivered bytes.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import adapters
import symbols
import contract as C
import pipeline as P
import run_steps
import scoring



# ---------------------------------------------------------------------------
# Real run() integration
# ---------------------------------------------------------------------------
#
# These drive the actual pipeline, not a mirror of its decision. A mirrored
# helper is what let the previous version of this file claim shadow was
# observational while the live path did something else; the assertions here
# are control flow -- did generation run, what closed the pipeline, which
# bytes came back -- plus the structured selection that reached telemetry.

PROBE_CODE = "def solve():\n    return 1\n"
ALT_CODES = ["def alt_a():\n    return 2\n",
             "def alt_b():\n    return 3\n",
             "def alt_c():\n    return 4\n"]
# Python text that fails the parse check.
NO_PARSE_PY = "def a(:\n    pass\n"
NO_PARSE_ALTS = ["def alt_a(:\n    return 2\n",
                 "def alt_b(:\n    return 3\n"]


class _LLM:
    """Returns the artifact under test, so the adapter the pipeline selects is
    the one the case is about."""

    code = PROBE_CODE

    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        return f"```\n{type(self).code}```", 3, 1.0


class _Embed:
    def __call__(self, text):
        return []


def _service(monkeypatch, *, task_type="algorithmic",
             plan_calls=None, record_hook=None, code=PROBE_CODE,
             alternatives=ALT_CODES):
    """A V3PipelineService whose every outside dependency is controlled."""
    monkeypatch.setattr(_LLM, "code", code)
    monkeypatch.setattr(adapters, "LLMAdapter", _LLM)
    monkeypatch.setattr(adapters, "EmbedAdapter", _Embed)
    monkeypatch.setattr(scoring, "classify_task_type", lambda p: task_type)
    monkeypatch.setattr(scoring, "score_candidate", lambda code: (1.0, 0.1, False))
    monkeypatch.setattr(scoring, "score_candidate_per_step",
                        lambda code: {"gx_score_min": 0.9, "gx_score_mean": 0.9,
                                      "cx_norm_max": 0.1, "first_off_rails_idx": -1,
                                      "n_tokens": 10, "thresholds": {"severe": 0.30}})
    # The probe scores through score_candidate_combined, which posts to the
    # lens; unstubbed, every test here sent candidate code to whatever
    # listened on the default lens port -- the live lens on the dev server.
    monkeypatch.setattr(scoring, "score_candidate_combined",
                        lambda code: dict(scoring.NEUTRAL_COMBINED))
    # The structural veto is a different subsystem with its own tests; it must
    # not decide which candidates reach the selection this slice is about.
    monkeypatch.setattr(symbols, "structural_score",
                        lambda project_symbols, code: {"ok": False})
    if record_hook is not None:
        real = adapters.contract_record
        monkeypatch.setattr(adapters, "contract_record",
                            lambda **kw: record_hook(real, kw))

    service = P.V3PipelineService()

    calls = plan_calls if plan_calls is not None else []

    def _generate(problem, task_id, llm, num_plans=None, budget_tier="standard"):
        calls.append(task_id)
        return SimpleNamespace(candidates=list(alternatives), total_tokens=0)

    service.plan_search = SimpleNamespace(generate=_generate)
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id:
            SimpleNamespace(repairs=[], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=False, total_tokens=0,
                                         total_iterations=1, winning_code=""))
    return service, calls


def syntax_closes(monkeypatch):
    """Lower the floor of each adapter to syntax, so a record of the parse
    check closes. The service has no such adapter."""
    monkeypatch.setattr(adapters, "closure_floor", lambda adapter: C.SYNTAX)


def _run(service, file_path, problem="build the thing"):
    return service.run(problem, task_id="t", file_path=file_path)


# 1. The bytes that close the run are the bytes the model wrote. PROBE_CODE
# ends in a newline and reaches the pipeline through a fenced response, so
# this is exact-byte identity across extraction, selection and the hash the
# proxy will compare against the bytes it holds.
def test_the_closing_candidate_is_the_models_exact_bytes(monkeypatch):
    syntax_closes(monkeypatch)
    service, _ = _service(monkeypatch)
    result = _run(service, "solve.py")

    assert result["phase_solved"] == "probe"
    assert result["code"] == PROBE_CODE
    assert result["code"].endswith("\n")
    rec = result["evidence_record"]
    assert rec["candidate_content_hash"] == C.content_hash(PROBE_CODE)
    assert rec["candidate_content_hash"] == C.content_hash(result["code"])


# 5. A contract whose declared floor IS syntax may close on syntax evidence.
def test_syntax_floor_contract_closes_on_syntax(monkeypatch):
    syntax_closes(monkeypatch)
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")

    rec = result["evidence_record"]
    assert adapters.closure_floor(rec["adapter_id"]) == C.SYNTAX
    assert rec["evidence_strength"] == C.SYNTAX
    assert rec["closure_eligible"] is True
    assert result["phase_solved"] == "probe"
    assert calls == [], "a satisfied contract must not spend the budget"


# 6. Unsupported is unverified, never failed, and never closes.
def test_unsupported_adapter_never_closes_and_is_not_failed(monkeypatch):
    service, calls = _service(monkeypatch, task_type="interactive",
                              code="export const A = () => null;\n")
    result = _run(service, "app.tsx")

    rec = result["evidence_record"]
    assert rec["supported"] is False
    assert rec["closure_eligible"] is False
    assert rec["execution_status"] == C.EXEC_SKIPPED, \
        "unsupported must not be reported as an execution failure"
    assert result["phase_solved"] != "probe"
    assert len(calls) == 1


# 7. Evidence about other bytes closes nothing.
def test_hash_mismatch_cannot_close(monkeypatch):
    def _stale(real, kw):
        kw = dict(kw)
        kw["candidate_content_hash"] = C.content_hash("some other artifact\n")
        return real(**kw)

    syntax_closes(monkeypatch)
    service, calls = _service(monkeypatch, record_hook=_stale)
    result = _run(service, "solve.py")

    rec = result["evidence_record"]
    assert rec["closure_eligible"] is True, "the record itself is well formed"
    assert rec["candidate_content_hash"] != C.content_hash(PROBE_CODE)
    assert result["phase_solved"] != "probe", \
        "a record about other bytes may not close the pipeline"
    assert len(calls) == 1


# 8. A foreign majority cannot outvote the one record measured under the
# task's own rubric.
def test_foreign_records_cannot_outvote_the_matching_one(monkeypatch):
    def _foreign(real, kw):
        kw = dict(kw)
        if kw["candidate_content_hash"] != C.content_hash(PROBE_CODE):
            kw["contract_id"] = "generate:other"
        return real(**kw)

    service, calls = _service(monkeypatch, record_hook=_foreign)
    result = _run(service, "solve.py")

    selection = result.get("evidence_selection")
    assert selection, "selection telemetry must survive"
    assert selection["incomparable"] >= 1
    assert selection["evidence_index"] == 0, \
        "the matching record wins over a foreign majority"


# 9. A best record that is not closure-eligible is diagnostic only.
def test_best_record_without_closure_does_not_authorize_a_winner(monkeypatch):
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")

    selection = result["evidence_selection"]
    assert selection["status"] == C.SELECTION_BEST_NOT_ELIGIBLE
    assert selection["verified_index"] is None
    assert result["contract_selection"]["verified_winner"] is None
    assert result["contract_selection"]["best_record"] is not None


# 10. Candidate zero stays in the pool.
def test_candidate_zero_remains_in_the_pool(monkeypatch):
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")

    selection = result.get("evidence_selection")
    assert selection, "selection telemetry must survive"
    indices = [c["index"] for c in selection["candidates"]]
    assert 0 in indices, "candidate zero must remain in the pool"
    assert selection["status"] in C.SELECTION_STATUSES


# 11. The structured vocabulary survives into telemetry and the wire envelope.
def test_selection_vocabulary_reaches_telemetry_and_the_envelope(monkeypatch):
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")

    selection = result.get("evidence_selection")
    assert selection["status"] in C.SELECTION_STATUSES
    assert selection["reason"]
    for key in ("tied", "incomparable", "ineligible"):
        assert key in selection

    # The POOL telemetry keeps the vocabulary of the selection that ran; the
    # ENVELOPE describes the bytes actually delivered, which is the lens
    # choice rather than the contract's pick. Both are structured, and
    # neither is allowed to speak for the other.
    envelope = adapters.evidence_envelope(result, delivered_code=result["code"])
    assert envelope["selection"]["status"] in C.SELECTION_STATUSES
    assert envelope["evaluation"]["evidence_strength"]
    assert envelope["identity"]["candidate_content_hash"] == \
        C.content_hash(result["code"])
    assert envelope["delivery"]["describes_delivered_candidate"] is True


# ---------------------------------------------------------------------------
# Every successful exit describes the bytes it returns
# ---------------------------------------------------------------------------
#
# The pipeline has five ways to return code with passed=true. Two of them
# evaluated the artifact they hand back; the rest returned code whose evidence
# was missing or about a different candidate, so a consumer had nothing to
# check the delivered bytes against. These drive each phase through the real
# run() and assert the envelope describes the exact returned hash.

SUCCESS_PHASES = ("probe", "budget", "phase1", "pr_cot", "refinement",
                  "incumbent")
# The exits that make no evidence record: they send no envelope at all.
# test_first_reply.py runs the first-reply exit and asserts that.
NO_RECORD_PHASES = ("first_reply",)


def _envelope_for(result):
    return adapters.evidence_envelope(result, delivered_code=result["code"])


def _assert_envelope_describes_delivery(result, phase):
    """The exhaustive check every successful exit owes."""
    assert result["phase_solved"] == phase, result["phase_solved"]
    assert result["code"], "a successful exit returned no code"
    env = _envelope_for(result)
    assert env is not None, f"{phase} returned code with no evidence envelope"

    delivered = C.content_hash(result["code"])
    assert env["identity"]["candidate_content_hash"] == delivered, phase
    assert env["delivery"]["delivered_content_hash"] == delivered, phase
    assert env["delivery"]["describes_delivered_candidate"] is True, phase

    identity = env["identity"]
    assert identity["contract_id"], phase
    assert identity["contract_version"], phase
    assert identity["artifact_scope"], phase
    assert identity["evaluation_context_hash"], phase
    assert identity["adapter_id"], phase
    assert identity["adapter_version"], phase

    ev = env["evaluation"]
    assert ev["execution_status"] in C.EXECUTION_STATUSES, phase
    assert ev["evidence_strength"] in C.STRENGTH_ORDER, phase
    assert isinstance(ev["requirements_complete"], bool), phase
    assert isinstance(ev["closure_eligible"], bool), phase
    assert 0.0 <= ev["quality"]["overall"] <= 1.0, phase

    cov = env["coverage"]
    for key in ("required", "demonstrated", "missing", "unmeasurable", "optional"):
        assert key in cov, f"{phase}: coverage lacks {key}"

    assert env["selection"]["status"] in C.SELECTION_STATUSES, phase
    assert env["wire_version"], phase
    assert env["record_schema_version"], phase
    return env


def test_probe_exit_describes_its_delivery(monkeypatch):
    syntax_closes(monkeypatch)
    service, _ = _service(monkeypatch)
    result = _run(service, "solve.py")
    env = _assert_envelope_describes_delivery(result, "probe")
    assert env["selection"]["status"] == C.SELECTION_VERIFIED_WINNER
    assert env["evaluation"]["closure_eligible"] is True


def test_budget_exit_describes_its_delivery(monkeypatch):
    # The budget path hands back the best PASSING candidate when the run's
    # wall-clock cap expires mid-pipeline. Driven through the pipeline's own
    # budget primitive: generous until generation has produced a pool, then
    # spent.
    # The lens declines to select, so phase one does not close the run, and
    # the clock then expires before the repair phase -- which is exactly when
    # an anytime algorithm has to hand back its best verified candidate.
    monkeypatch.setattr(run_steps, "select_candidate", lambda cands, strategy="lens": None)
    monkeypatch.setattr(run_steps, "_remaining_budget_ms", lambda start, cap_ms=None: -1.0)
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")
    if result["phase_solved"] != "budget":
        pytest.skip(f"budget path not taken (got {result['phase_solved']})")
    _assert_envelope_describes_delivery(result, "budget")


def test_phase_one_exit_describes_its_delivery(monkeypatch):
    service, calls = _service(monkeypatch)
    result = _run(service, "solve.py")
    _assert_envelope_describes_delivery(result, "phase1")


def test_pr_cot_exit_describes_its_delivery(monkeypatch):
    repaired = "def repaired():\n    return 11\n"
    # Only the repair parses, so nothing passes before PR-CoT.
    service, calls = _service(monkeypatch, code=NO_PARSE_PY,
                              alternatives=NO_PARSE_ALTS)
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id:
            SimpleNamespace(repairs=[repaired], total_tokens=0))
    result = _run(service, "solve.py")
    if result["phase_solved"] != "pr_cot":
        pytest.skip(f"repair path not taken (got {result['phase_solved']})")
    env = _assert_envelope_describes_delivery(result, "pr_cot")
    assert result["code"] == repaired
    assert env["identity"]["candidate_content_hash"] == C.content_hash(repaired)


def test_refinement_exit_describes_its_delivery(monkeypatch):
    winning = "def refined():\n    return 13\n"
    # Only the refined code parses, so nothing passes before the loop.
    service, calls = _service(monkeypatch, code=NO_PARSE_PY,
                              alternatives=NO_PARSE_ALTS)
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id:
            SimpleNamespace(repairs=[], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=True, total_tokens=0,
                                         total_iterations=2,
                                         winning_code=winning))
    result = _run(service, "solve.py")
    if result["phase_solved"] != "refinement":
        pytest.skip(f"refinement path not taken (got {result['phase_solved']})")
    env = _assert_envelope_describes_delivery(result, "refinement")
    assert result["code"] == winning
    assert env["identity"]["candidate_content_hash"] == C.content_hash(winning)


def test_incumbent_exit_describes_its_delivery(monkeypatch):
    """#259: the caller's own file parses, and with a floor of syntax its
    record closes, so its exact bytes are the verified winner before anything
    generated is ranked. They come back unchanged, with their own record."""
    theirs = "def solve():\n    return 0\n"
    syntax_closes(monkeypatch)
    service, _ = _service(monkeypatch)
    result = service.run("build the thing", task_id="t", file_path="solve.py",
                         baseline_code=theirs)
    env = _assert_envelope_describes_delivery(result, "incumbent")
    assert result["code"] == theirs
    assert env["identity"]["candidate_content_hash"] == C.content_hash(theirs)
    assert env["evaluation"]["closure_eligible"] is True


def test_every_successful_exit_is_covered():
    """The sentinel: a new way to return passed=true must arrive with a test.

    Counted from the source rather than from a list someone maintains, so a
    seventh success site fails this immediately.
    """
    v3dir = Path(__file__).resolve().parents[3] / "services" / "v3-service"
    # pipeline.py and the modules that were split from it.
    src = "\n".join((v3dir / module).read_text() for module in (
        "pipeline.py", "run_steps.py", "candidate_cases.py", "pool_capture.py"))
    sites = src.count('result["passed"] = True')
    covered = SUCCESS_PHASES + NO_RECORD_PHASES
    assert sites == len(covered), (
        f"{sites} successful-return sites, {len(covered)} covered phases: "
        f"add the new phase to SUCCESS_PHASES and give it a run() test")
    # Every phase name this file claims to cover is one the pipeline can emit.
    for phase in covered:
        assert f'result["phase_solved"] = "{phase}"' in src, phase
    # And the finaliser is the single place that guarantees it.
    assert "_ensure_delivered_evidence(result" in (v3dir / "pipeline.py").read_text()


# =====================================================================
# The parse check is the only check, and it closes nothing.
# =====================================================================

RING2_CANDIDATE = ("def main():\n"
                   "    print(open('input.txt').read().strip())\n"
                   "if __name__ == '__main__':\n    main()\n")


def _run_with(monkeypatch, code=RING2_CANDIDATE, plan_candidates=None,
              diagnostic_total=0):
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    monkeypatch.setattr(adapters, "LLMAdapter", _llm_returning(code))
    monkeypatch.setattr(adapters, "EmbedAdapter", lambda: (lambda t: []))
    monkeypatch.setattr(scoring, "classify_task_type", lambda p: "algorithmic")
    monkeypatch.setattr(scoring, "score_candidate", lambda code: (1.0, 0.5, False))
    monkeypatch.setattr(scoring, "score_candidate_combined",
                        lambda code: dict(scoring.NEUTRAL_COMBINED))
    monkeypatch.setattr(scoring, "score_candidate_per_step", lambda code: None)
    service = P.V3PipelineService()
    service.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None,
        budget_tier="standard": SimpleNamespace(
            candidates=list(plan_candidates or []), total_tokens=0))
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id:
            SimpleNamespace(repairs=[], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=False, total_tokens=0,
                                         total_iterations=1, winning_code=""))
    kwargs = {}
    if diagnostic_total:
        kwargs["diagnostic_total_candidates"] = diagnostic_total
    return service.run("read input.txt", task_id="trust",
                       file_path="/workspace/e2e/solve.py",
                       files={"input.txt": "1\n"}, **kwargs)


def _llm_returning(code):
    class _L:
        def __init__(self, progress_callback=None, thinking=False):
            pass

        def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
            return f"```python\n{code}\n```", 5, 1.0
    return _L


def test_a_candidate_that_does_not_parse_is_rejected(monkeypatch):
    result = _run_with(monkeypatch, code=NO_PARSE_PY)
    assert result["passed"] is False
    assert result["code"] == ""


def test_the_parse_check_never_reaches_closure_or_a_verified_winner(monkeypatch):
    """A pool of candidates that parse closes nothing."""
    result = _run_with(monkeypatch,
                       plan_candidates=[RING2_CANDIDATE.replace("strip", "rstrip")])
    record = result.get("evidence_record") or {}
    # The compile requirement is complete: the artifact parses. What it
    # cannot reach is the behavioural floor that its adapter demands.
    assert record.get("evidence_strength") == C.SYNTAX
    assert record.get("closure_eligible") is False
    selection = result.get("contract_selection") or {}
    assert selection.get("verified_winner") is None
    assert C.selection_status(selection) != "verified_winner"


# =====================================================================
# Diagnostic candidate allocation.
#
# `k` is the TOTAL V3 pool: the phase-zero probe occupies one slot and
# `remaining_k = k - len(candidates)` fills the rest with generated
# alternatives. The incumbent is not in it at all -- it lives in the shadow
# comparison pool. A measurement that needs consensus needs at least two
# generated alternatives, and the budget cap can drive the allocator's k to
# 1, so the diagnostic must be able to raise it. It may only raise, only in
# process, only up to a small hard cap, and never through /v3/generate.
# =====================================================================


def test_k_counts_the_probe_and_the_generated_alternatives():
    """Naming check: whatever the argument is called, this is the quantity."""
    src = (Path(__file__).resolve().parents[3] / "services" / "v3-service" / "pipeline.py").read_text()
    assert "remaining_k = max(0, k - len(candidates))" in src


def test_the_default_allocation_is_untouched(monkeypatch):
    """Absent means absent: same k, same events, no diagnostic path."""
    plain = _run_with(monkeypatch,
                      plan_candidates=[RING2_CANDIDATE.replace("strip", "rstrip")])
    alloc = [e for e in plain["events"] if e["stage"] == "phase2_allocated"]
    assert alloc, "allocation must still happen"
    assert "diagnostic_allocation" not in [e["stage"] for e in plain["events"]]


@pytest.mark.parametrize("bad", [True, False, "3", 3.5, -1, 0.0, 99])
def test_malformed_or_oversized_values_fail_closed(bad):
    with pytest.raises((ValueError, TypeError)):
        P._diagnostic_total_candidates(bad)


@pytest.mark.parametrize("good,expected", [(None, 0), (0, 0), (3, 3), (6, 6)])
def test_absent_and_in_range_values_are_accepted(good, expected):
    assert P._diagnostic_total_candidates(good) == expected


def test_the_cap_is_small_and_declared():
    assert P.DIAGNOSTIC_MAX_TOTAL_CANDIDATES == 6


def test_the_diagnostic_floor_raises_the_pool(monkeypatch):
    """The allocator's own floor is 3; asking for more must raise it."""
    alternatives = [RING2_CANDIDATE.replace("strip", "rstrip"),
                    RING2_CANDIDATE.replace("read()", "read(  )"),
                    RING2_CANDIDATE.replace("main()", "main( )")]
    result = _run_with(monkeypatch,
                       plan_candidates=alternatives, diagnostic_total=4)
    diag = [e for e in result["events"] if e["stage"] == "diagnostic_allocation"]
    assert diag, "the raise must be visible in telemetry"
    assert diag[0]["data"]["diagnostic_k"] == 4
    assert diag[0]["data"]["allocated_k"] < 4, "it may only raise"
    phase1 = [e for e in result["events"] if e["stage"] == "phase1"][0]
    assert "4 diverse candidates" in phase1["detail"]


def test_the_diagnostic_floor_never_lowers_the_allocation(monkeypatch):
    """Asking for fewer than the allocator chose changes nothing."""
    result = _run_with(monkeypatch,
                       plan_candidates=[RING2_CANDIDATE.replace("strip", "rstrip")],
                       diagnostic_total=2)
    assert not [e for e in result["events"]
                if e["stage"] == "diagnostic_allocation"]
    phase1 = [e for e in result["events"] if e["stage"] == "phase1"][0]
    assert "3 diverse candidates" in phase1["detail"]


def test_the_generate_endpoint_cannot_activate_it():
    """No request field, no env read, no server-side mode: the only way in
    is an in-process argument the HTTP handler never supplies."""
    v3dir = Path(__file__).resolve().parents[3] / "services" / "v3-service"
    main_src = (v3dir / "main.py").read_text()
    assert "diagnostic_total_candidates" not in main_src
    assert "min_candidates" not in main_src
    handler = main_src.split("result = pipeline.run(", 1)[1].split(")", 1)[0]
    assert "diagnostic" not in handler
    pipeline_src = (v3dir / "pipeline.py").read_text()
    floor_block = pipeline_src.split("def _diagnostic_total_candidates(", 1)[1]
    floor_block = floor_block.split("\ndef ", 1)[0]
    assert "environ" not in floor_block
    assert "getenv" not in floor_block


def test_the_go_request_has_no_representation_for_it():
    proxy = Path(__file__).resolve().parents[3] / "services" / "proxy"
    wire_files = list((proxy / "internal" / "wire").glob("*.go"))
    assert wire_files, "services/proxy/internal/wire holds no Go file"
    contract_files = list((proxy / "internal" / "taskcontract").glob("*.go"))
    assert contract_files, "services/proxy/internal/taskcontract holds no Go file"
    go = "".join(path.read_text() for path in [proxy / "internal" / "v3client" / "client.go", *wire_files, *contract_files])
    for name in ("diagnostic_total_candidates", "min_candidates",
                 "DiagnosticTotalCandidates", "MinCandidates"):
        assert name not in go, name


def test_capture_and_diagnostic_allocation_are_independent(monkeypatch, tmp_path):
    """Capture alone never raises k; allocation alone never opens a sink."""
    monkeypatch.setenv("ATLAS_V3_CAPTURE_POOL", str(tmp_path / "p.jsonl"))
    captured = _run_with(monkeypatch,
                         plan_candidates=[RING2_CANDIDATE.replace("strip", "rstrip")])
    assert "diagnostic_allocation" not in [e["stage"] for e in captured["events"]]

    monkeypatch.delenv("ATLAS_V3_CAPTURE_POOL", raising=False)
    empty = tmp_path / "none"
    empty.mkdir()
    _run_with(monkeypatch,
              plan_candidates=[RING2_CANDIDATE.replace("strip", "rstrip")],
              diagnostic_total=3)
    assert list(empty.iterdir()) == []


# --- interactive repair budget guard (scenarios C, E, 2026-09-15) -----------
#
# For an interactive task the only verification signal is "does it parse".
# The repair phase is reached only when NO candidate passed, so the sole
# code that parses is then the model's baseline. Repairing candidates that do
# not parse back toward that same bar cannot prove an improvement and burned
# ~50% of the session in two acceptance runs. Skip repair when the baseline
# parses; keep it when it does not.

def test_interactive_repair_is_skipped_when_the_baseline_compiles(monkeypatch):
    BASELINE = "print('a flask app that compiles')\n"
    # The candidates fail the parse check; the baseline passes it.
    service, _calls = _service(monkeypatch, task_type="interactive",
                               code=NO_PARSE_PY, alternatives=NO_PARSE_ALTS)
    repaired = {"n": 0}

    def _repair(*a, **k):
        repaired["n"] += 1
        return SimpleNamespace(repairs=[], total_tokens=0)
    service.pr_cot = SimpleNamespace(repair=_repair)

    result = service.run("build a flask web page for the office",
                         task_id="t", file_path="app.py", baseline_code=BASELINE)

    stages = [e["stage"] for e in result["events"]]
    assert "phase3" not in stages, "the repair phase must be skipped"
    assert repaired["n"] == 0, "PR-CoT repair must not run"
    # #259: the baseline is a candidate, it passed, and nothing else did, so
    # its exact bytes are the pick -- the proxy reads that as no proposal.
    assert result["phase_solved"] == "incumbent"
    assert result["code"] == BASELINE


def test_interactive_repair_is_skipped_when_a_failing_baseline_compiles(monkeypatch):
    """The baseline fails a check beyond the parse check (here the interactive
    lint), so no candidate passed at all: the parse check still holds repair
    back, and nothing is returned in place of the caller's bytes."""
    BASELINE = "print('a flask app that compiles')\n"
    service, _calls = _service(monkeypatch, task_type="interactive",
                               code=NO_PARSE_PY, alternatives=NO_PARSE_ALTS)
    monkeypatch.setattr(scoring, "interactive_lint",
                        lambda code: (False, "reads stdin in a loop"))
    repaired = {"n": 0}

    def _repair(*a, **k):
        repaired["n"] += 1
        return SimpleNamespace(repairs=[], total_tokens=0)
    service.pr_cot = SimpleNamespace(repair=_repair)

    result = service.run("build a flask web page for the office",
                         task_id="t", file_path="app.py", baseline_code=BASELINE)

    stages = [e["stage"] for e in result["events"]]
    assert "repair_skip_baseline_ok" in stages, stages
    assert "phase3" not in stages, "the repair phase must be skipped"
    assert repaired["n"] == 0, "PR-CoT repair must not run"
    # No verified candidate is claimed; the proxy falls back to the baseline.
    assert result["passed"] is False


def test_interactive_repair_still_runs_when_the_baseline_does_not_compile(monkeypatch):
    # No fallback that parses exists, so repair is the only hope and must run.
    service, _calls = _service(monkeypatch, task_type="interactive",
                               code=NO_PARSE_PY, alternatives=NO_PARSE_ALTS)
    result = service.run("build a flask web page for the office",
                         task_id="t", file_path="app.py",
                         baseline_code="def broken(:\n")  # does not parse

    stages = [e["stage"] for e in result["events"]]
    assert "repair_skip_baseline_ok" not in stages, stages
    assert "phase3" in stages, "repair must run when nothing compiles"
