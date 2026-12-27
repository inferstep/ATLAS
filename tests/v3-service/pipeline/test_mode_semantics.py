"""Each successful exit describes the bytes that it returns, and the parse
check closes nothing.

V3 runs no code: the parse check shows syntax and nothing above it, and the
floor of each adapter is behaviour. So no run of the service gives a
verified winner. These tests drive the real run() with the two repair stages
faked, and read the evidence that the run sends with its code.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import adapters
import contract as C
import pipeline as P
import scoring

# Python text that fails the parse check.
NO_PARSE_PY = "def a(:\n    pass\n"
REPAIRED_PY = "def repaired():\n    return 11\n"


def _run(start_stage, repaired, file_path="solve.py"):
    """One turn whose repair stage hands back `repaired`."""
    service = P.V3PipelineService()
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id, max_repairs:
            SimpleNamespace(repairs=[repaired], total_tokens=0))
    service.refinement_loop = SimpleNamespace(
        run=lambda **kw: SimpleNamespace(solved=True, total_tokens=0, total_iterations=1,
                                         winning_code=repaired))
    return service.run("build the thing", task_id="t", file_path=file_path,
                       turn={"start_stage": start_stage,
                             "failures": [{"code": NO_PARSE_PY, "error": "SyntaxError"}]})


# ---------------------------------------------------------------------------
# Every successful exit describes the bytes it returns
# ---------------------------------------------------------------------------

SUCCESS_PHASES = ("pr_cot", "refinement")


def _assert_envelope_describes_delivery(result, phase):
    """The exhaustive check every successful exit owes."""
    assert result["phase_solved"] == phase, result["phase_solved"]
    assert result["code"], "a successful exit returned no code"
    env = adapters.evidence_envelope(result, delivered_code=result["code"])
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


@pytest.mark.parametrize("phase", SUCCESS_PHASES)
def test_a_successful_exit_describes_its_delivery(monkeypatch, phase):
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")

    result = _run(phase, REPAIRED_PY)

    _assert_envelope_describes_delivery(result, phase)
    # The exact bytes of the repair, with the newline at the end.
    assert result["code"] == REPAIRED_PY


def test_every_successful_exit_is_covered():
    """The sentinel: a new way to return passed=true must arrive with a test.

    Counted from the source rather than from a list someone maintains, so a
    third success site fails this immediately.
    """
    v3dir = PROJECT_ROOT / "services" / "v3-service"
    # pipeline.py and the modules that were split from it.
    src = "\n".join((v3dir / module).read_text() for module in (
        "pipeline.py", "run_steps.py", "candidate_cases.py", "pool_capture.py"))
    sites = src.count('result["passed"] = True')
    assert sites == len(SUCCESS_PHASES), (
        f"{sites} successful-return sites, {len(SUCCESS_PHASES)} covered phases: "
        f"add the new phase to SUCCESS_PHASES and give it a run() test")
    # Every phase name this file claims to cover is one the pipeline can emit.
    for phase in SUCCESS_PHASES:
        assert f'result["phase_solved"] = "{phase}"' in src, phase
    # And the finaliser is the single place that guarantees it.
    assert "_ensure_delivered_evidence(result" in (v3dir / "pipeline.py").read_text()


# ---------------------------------------------------------------------------
# The parse check is the only check, and it closes nothing
# ---------------------------------------------------------------------------

def test_the_parse_check_never_reaches_closure_or_a_verified_winner(monkeypatch):
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")

    result = _run("pr_cot", REPAIRED_PY)

    record = result["evidence_record"]
    # The compile requirement is complete: the artifact parses. What it
    # cannot reach is the behavioural floor that its adapter demands.
    assert record["evidence_strength"] == C.SYNTAX
    assert record["closure_eligible"] is False
    envelope = adapters.evidence_envelope(result, delivered_code=result["code"])
    assert envelope["selection"]["status"] != C.SELECTION_VERIFIED_WINNER


def test_a_language_with_no_check_is_unsupported_and_not_failed(monkeypatch):
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "interactive")

    result = _run("pr_cot", "export const A = () => null;\n", file_path="app.tsx")

    record = result["evidence_record"]
    assert record["supported"] is False
    assert record["closure_eligible"] is False
    assert record["execution_status"] == C.EXEC_SKIPPED


def test_interactive_lint_gives_the_same_result_with_a_byte_order_mark():
    code = "import sys\nwhile True:\n    sys.stdin.read(1)\n"
    expected = scoring.interactive_lint(code)

    assert expected[0] is False
    assert scoring.interactive_lint("\ufeff" + code) == expected
