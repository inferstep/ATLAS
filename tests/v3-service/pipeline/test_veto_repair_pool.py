"""D1: a vetoed candidate is a failing candidate.

The structural and call-graph vetoes remove candidates that passed the check
from selection. Before the fix they left ``passed=True`` on the candidate
dict, so the phase-3 pool (``not c.get("passed")``) excluded them, selection
excluded them, and the final energy fallback could return the vetoed
candidate itself — the exact stub the veto existed to block.

These tests drive the full ``V3PipelineService.run`` orchestration with all
service adapters faked, reproduce the all-passing-candidates-vetoed scenario
with a turn request that starts at the candidates stage, and assert:
  * vetoed candidates are marked (``passed=False`` + ``vetoed_by``) and enter
    phase-3 repair like any failing candidate (PR-CoT sees the veto reason);
  * the energy fallback never returns a vetoed candidate — a non-vetoed
    sandbox-failing candidate wins even at higher energy, and an all-vetoed
    set returns no code at all.
"""

import sys
from pathlib import Path
from types import SimpleNamespace


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import adapters
import pipeline as v3pipeline
import scoring

# Each stub parses and calls a name that nothing defines: the structural
# veto removes it.
STUB_CODES = [
    "def stub_a():\n    return render_a()\n",
    "def stub_b():\n    return render_b()\n",
    "def stub_c():\n    return render_c()\n",
]
# Python that does not parse: the parse check of V3 fails it.
FAILING_CODE = "def broken(:  # FAILS\n    pass\n"
REPAIRED_CODE = "def repaired():\n    return 42\n"


class FakeLLM:
    """Never produces code, so only PlanSearch adds candidates."""

    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        # An unclosed <think> block extracts to no code at all.
        return "<think>still thinking", 3, 1.0


class FakeEmbed:
    def __call__(self, text):
        return []


class RecordingPRCoT:
    def __init__(self, repairs):
        self.repairs = repairs
        self.calls = []

    def repair(self, problem, code, error, llm_call, task_id, max_repairs):
        self.calls.append({"code": code, "error": error})
        return SimpleNamespace(repairs=list(self.repairs), total_tokens=7)


class RecordingRefinement:
    def __init__(self):
        self.calls = []

    def run(self, problem, failing_candidates, original_constraints,
            llm_call, sandbox_run, embed_call, task_id, max_iterations):
        self.calls.append(list(failing_candidates))
        return SimpleNamespace(solved=False, total_tokens=0,
                               total_iterations=2, winning_code="")


def _make_service(monkeypatch, plan_codes, pr_cot):
    # Keep the test hermetic: never probe the host's /data/telemetry.
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    monkeypatch.setattr(adapters, "LLMAdapter", FakeLLM)
    monkeypatch.setattr(adapters, "EmbedAdapter", FakeEmbed)
    monkeypatch.setattr(scoring, "classify_task_type", lambda p: "algorithmic")

    service = v3pipeline.V3PipelineService()
    service.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None, budget_tier="standard":
            SimpleNamespace(candidates=list(plan_codes), total_tokens=0))
    service.pr_cot = pr_cot
    service.refinement_loop = RecordingRefinement()
    return service


def test_all_passing_candidates_vetoed_enters_repair_and_repair_wins(monkeypatch):
    """Every sandbox-passing candidate is vetoed → phase-3 repair must
    run over the vetoed pool and its verified repair must win."""
    pr_cot = RecordingPRCoT(repairs=[REPAIRED_CODE])
    service = _make_service(monkeypatch, STUB_CODES, pr_cot)

    result = service.run(
        "write a real dashboard", task_id="d1-repair", file_path="app.py",
        turn={"start_stage": "candidates", "failures": [{"code": FAILING_CODE, "error": "SyntaxError"}]})

    stages = [e["stage"] for e in result["events"]]
    # All three candidates were vetoed...
    assert stages.count("structural_veto") == 3
    # ...and the pipeline entered phase-3 repair with all of them in the pool
    # (the veto log's "falling through to phase-3 repair" is now true).
    phase3 = next(e for e in result["events"] if e["stage"] == "phase3")
    assert phase3["data"]["failing"] == 3
    # PR-CoT ran against a vetoed candidate and saw the veto reason as error.
    assert pr_cot.calls, "PR-CoT repair never ran on the vetoed pool"
    assert pr_cot.calls[0]["code"] in STUB_CODES
    assert "structural veto" in pr_cot.calls[0]["error"]
    # The verified repair — not any vetoed stub — is the returned solution.
    assert result["passed"] is True
    assert result["phase_solved"] == "pr_cot"
    assert result["code"] == REPAIRED_CODE


def test_energy_fallback_returns_no_unverified_candidate(monkeypatch):
    """Repair exhausted and nothing passed: no code is returned at all.

    This used to hand back the honest sandbox failure — a
    non-vetoed candidate — on the reasoning that it beat a vetoed stub. It
    does not beat the caller's baseline, which is the model's own
    syntax-gated write. Measured across one 28-session run: 0 of 44
    candidates passed the sandbox and this path returned a failing one 11
    times, each written over the model's own content.

    The vetoed candidates must still reach repair's failing pool, which is
    what the rest of this asserts.
    """
    pr_cot = RecordingPRCoT(repairs=[])  # repair produces nothing
    service = _make_service(
        monkeypatch, [STUB_CODES[0], STUB_CODES[1], FAILING_CODE], pr_cot)

    # 6 repairs: PR-CoT takes 4, so the refinement loop also runs.
    result = service.run(
        "write a real dashboard", task_id="d1-fallback-mixed", file_path="app.py",
        turn={"start_stage": "candidates", "failures": [{"code": FAILING_CODE, "error": "SyntaxError"}]},
        limits={"repairs": 6})

    stages = [e["stage"] for e in result["events"]]
    assert stages.count("structural_veto") == 2
    assert result["passed"] is False
    assert not result.get("code"), "an unverified candidate must not be returned"
    assert "fallback_unverified" in stages
    # Refinement still saw the vetoed candidates in its failing pool.
    assert service.refinement_loop.calls
    pool_codes = {c.code for c in service.refinement_loop.calls[0]}
    assert STUB_CODES[0] in pool_codes
    assert STUB_CODES[1] in pool_codes


def test_energy_fallback_returns_nothing_when_all_candidates_vetoed(monkeypatch):
    """All candidates vetoed and repair exhausted → no code is returned
    (the caller substitutes its baseline), never a vetoed stub."""
    pr_cot = RecordingPRCoT(repairs=[])
    service = _make_service(monkeypatch, STUB_CODES, pr_cot)

    result = service.run(
        "write a real dashboard", task_id="d1-fallback-all", file_path="app.py",
        turn={"start_stage": "candidates", "failures": [{"code": FAILING_CODE, "error": "SyntaxError"}]})

    stages = [e["stage"] for e in result["events"]]
    assert stages.count("structural_veto") == 3
    assert "fallback_all_vetoed" in stages
    assert result["passed"] is False
    assert result["code"] == ""
    # Repair still ran before the empty fallback.
    assert pr_cot.calls


HTML_TEMPLATE = (
    "<!DOCTYPE html>\n<html><head><style>th { color: rgba(0,0,0,0.5); }</style></head>\n"
    "<body><table><tr><th> Time (mins) </th><th> Distance (km) </th></tr></table>\n"
    "</body></html>\n"
)


def test_structural_veto_is_skipped_for_non_python_targets(monkeypatch):
    """A sandbox-passing HTML template must not be vetoed for 'calls' the
    Python grammar reads out of its text (2026-09-14: `Time (mins)` and
    `rgba(...)` sent a valid template into five minutes of repair)."""
    pr_cot = RecordingPRCoT(repairs=[])
    service = _make_service(monkeypatch, [HTML_TEMPLATE], pr_cot)

    result = service.run(
        "write the leaderboard page", task_id="html-veto", file_path="templates/index.html",
        turn={"start_stage": "candidates", "failures": [{"code": "<html>", "error": "no table"}]})

    stages = [e["stage"] for e in result["events"]]
    assert "structural_veto" not in stages, stages
    assert not pr_cot.calls, "repair ran on a template that had nothing to repair"
    assert result["passed"] is True
    assert result["code"] == HTML_TEMPLATE


def test_structural_veto_still_applies_to_python_targets(monkeypatch):
    """The control: the same pipeline still vetoes a Python candidate whose
    direct call resolves to nothing."""
    unresolved = "def index():\n    return render_template('index.html')\n"
    pr_cot = RecordingPRCoT(repairs=[])
    service = _make_service(monkeypatch, [unresolved], pr_cot)

    result = service.run(
        "write the index view", task_id="py-veto", file_path="app.py",
        turn={"start_stage": "candidates", "failures": [{"code": FAILING_CODE, "error": "SyntaxError"}]})

    stages = [e["stage"] for e in result["events"]]
    assert "structural_veto" in stages, stages


PAGE_WITH_SCRIPT = (
    "<!DOCTYPE html>\n<html><body><canvas id='c'></canvas>\n"
    "<script>function draw() {}\nsetInterval(draw, 100);</script>\n"
    "</body></html>\n"
)
STATIC_PAGE = "<!DOCTYPE html>\n<html><body><p>Hello</p></body></html>\n"


def test_call_graph_veto_is_skipped_for_non_python_targets(monkeypatch):
    """Two sandbox-passing pages, one with working JavaScript. The call-graph
    resolver parses with the Python grammar, so it once read setInterval as an
    unresolved call and vetoed the page with the script, keeping the static
    one. Both must survive now, with no call_graph_veto."""
    pr_cot = RecordingPRCoT(repairs=[])
    service = _make_service(monkeypatch, [PAGE_WITH_SCRIPT, STATIC_PAGE], pr_cot)

    result = service.run(
        "draw on the canvas", task_id="html-cg",
        files={"app.py": "def index():\n    return 'ok'\n"}, file_path="templates/index.html",
        turn={"start_stage": "candidates", "failures": [{"code": "<html>", "error": "no canvas"}]})

    stages = [e["stage"] for e in result["events"]]
    assert "call_graph_veto" not in stages, stages
    assert "structural_veto" not in stages, stages
    assert result["passed"] is True
    assert result["code"] in (PAGE_WITH_SCRIPT, STATIC_PAGE)
