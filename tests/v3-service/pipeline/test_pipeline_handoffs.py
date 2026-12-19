"""What one pipeline run hands from step to step.

V3PipelineService.run goes through its phases in a fixed order, and each
phase hands the next what it found: a budget that is spent, an error a phase
must not swallow, the candidates a veto kept, the context repair is given, a
check's verdict. Each test here makes one such hand-off happen and checks
what arrives on the other side. They drive the whole run with every service
adapter faked; the candidate of the `service` fixture does not parse, so a
run goes through every phase unless a test changes that.
"""

import io
from types import SimpleNamespace

import pytest

import adapters
import graph
import main
import pipeline as v3pipeline
import pool_capture
import run_steps
import scoring
from graph.extract import available as graph_extraction_available


# Python that does not parse: the parse check of V3 fails it.
NO_PARSE_PY = "def a(:\n    pass\n"


class NoCodeLLM:
    """Answers with an unclosed think block, which extracts to no code: the
    probe fails, so the run goes on to generate candidates."""

    avg_call_ms = 0.0

    def __init__(self, progress_callback=None, thinking=False):
        pass

    def __call__(self, prompt, temperature, max_tokens, seed, thinking=None):
        return "<think>still thinking", 3, 1.0


class NoEmbed:
    def __call__(self, text):
        return []


@pytest.fixture
def service(monkeypatch):
    """A service whose adapters and stages are fakes. PlanSearch writes one
    candidate, the parse check fails it, PR-CoT repairs nothing and
    refinement solves nothing."""
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    monkeypatch.delenv("ATLAS_V3_TIMEOUT", raising=False)
    monkeypatch.delenv(pool_capture.CAPTURE_ENV, raising=False)
    monkeypatch.setattr(adapters, "LLMAdapter", NoCodeLLM)
    monkeypatch.setattr(adapters, "EmbedAdapter", NoEmbed)
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")
    monkeypatch.setattr(scoring, "score_candidate", lambda code: (5.0, 0.5, False))
    monkeypatch.setattr(scoring, "score_candidate_per_step", lambda code: None)
    fake = v3pipeline.V3PipelineService()
    fake.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None, budget_tier="standard":
            SimpleNamespace(candidates=[NO_PARSE_PY], total_tokens=0))
    fake.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id: SimpleNamespace(repairs=[], total_tokens=0))
    fake.refinement_loop = SimpleNamespace(
        run=lambda **kwargs: SimpleNamespace(solved=False, total_tokens=0, total_iterations=1, winning_code=""))
    return fake


def test_every_recorded_event_reaches_the_progress_callback(service):
    streamed = []

    def progress(stage, detail, **data):
        streamed.append(stage)

    result = service.run("sum two ints", task_id="progress", progress_callback=progress)

    assert streamed == [event["stage"] for event in result["events"]]


@pytest.mark.parametrize("client_gone, request_cancelled, error", [
    pytest.param(True, False, adapters.ClientDisconnected, id="client-gone"),
    pytest.param(False, True, adapters.Cancelled, id="request-cancelled"),
])
def test_a_gone_client_or_a_cancelled_request_stops_the_run_at_the_next_phase(
        service, client_gone, request_cancelled, error):
    """The probe fails, so the next phase boundary is the allocation."""
    stages = []

    def progress(stage, detail, **data):
        stages.append(stage)

    progress.disconnected = client_gone
    scope = adapters.CancelScope()
    if request_cancelled:
        scope.cancel()

    with pytest.raises(error):
        service.run("sum two ints", task_id="stop", progress_callback=progress, cancel_scope=scope)

    assert "phase2" not in stages


def test_a_budget_spent_before_pr_cot_returns_the_best_so_far_without_repairing(service, monkeypatch):
    """The repair phase starts with budget left. The step before PR-CoT, the
    call-chain context, spends the rest of the clock."""
    clock = {"spent": False}
    monkeypatch.setattr(run_steps, "_remaining_budget_ms",
                        lambda start, cap_ms=None: -1.0 if clock["spent"] else None)

    def spend_the_clock(ctx, failing):
        clock["spent"] = True
        return ""

    monkeypatch.setattr(v3pipeline, "_call_chain_context", spend_the_clock)
    repairs = []

    def repair(problem, code, error, llm_call, task_id):
        repairs.append(code)
        return SimpleNamespace(repairs=[], total_tokens=0)

    service.pr_cot = SimpleNamespace(repair=repair)

    result = service.run("sum two ints", task_id="budget-pr-cot")

    assert repairs == []
    assert [e["detail"] for e in result["events"] if e["stage"] == "budget_exhausted"] == [
        "budget spent before PR-CoT repair"]


@pytest.mark.parametrize("stage, call", [
    pytest.param("div_sampling", "apply", id="divsampling"),
    pytest.param("pr_cot", "repair", id="pr-cot"),
    pytest.param("refinement_loop", "run", id="refinement"),
])
def test_a_lens_that_cannot_score_stops_the_run_from_any_phase(service, stage, call):
    """PlanSearch leaves two of the three slots to DivSampling, and its one
    candidate fails, so both repair strategies run."""
    def lens_down(*args, **kwargs):
        raise scoring.LensUnavailable("lens_unreachable: URLError")

    setattr(service, stage, SimpleNamespace(**{call: lens_down}))

    with pytest.raises(scoring.LensUnavailable):
        service.run("sum two ints", task_id="lens-down")


def test_a_budget_exhausted_mid_pipeline_returns_the_best_so_far(service, monkeypatch):
    """Every generation in phases 1 to 3 sits inside its phase's own except,
    so the stub raises BudgetExhausted from the check of a candidate: the
    first call of phase one that nothing else catches."""
    def out_of_time(file_path, code):
        raise adapters.BudgetExhausted("2s left decodes ~0 tokens at 20 tok/s")

    monkeypatch.setattr(run_steps.parse_check, "evidence", out_of_time)

    result = service.run("sum two ints", task_id="budget-mid-run")

    assert [e["detail"] for e in result["events"] if e["stage"] == "budget_exhausted"] == [
        "budget exhausted mid-pipeline (2s left decodes ~0 tokens at 20 tok/s)"]
    assert result["code"] == ""


@pytest.mark.skipif(not graph_extraction_available(), reason="tree-sitter Python grammar not installed")
def test_the_call_graph_veto_takes_a_candidate_out_of_selection(service, monkeypatch):
    """Both candidates parse. The first calls a project function it never
    imports, which the structural veto credits and the call graph does not."""
    project = {"utils.py": "def helper():\n    return 1\n"}
    unimported = "def solve():\n    return helper()\n"
    imported = "from utils import helper\n\ndef solve():\n    return helper()\n"
    service.plan_search = SimpleNamespace(
        generate=lambda problem, task_id, llm, num_plans=None, budget_tier="standard":
            SimpleNamespace(candidates=[unimported, imported], total_tokens=0))

    result = service.run("write solve()", task_id="call-graph", file_path="main.py", files=project)

    assert [e["data"]["index"] for e in result["events"] if e["stage"] == "call_graph_veto"] == [0]
    assert [c["index"] for c in result["evidence_selection"]["candidates"]] == [1]
    assert result["code"] == imported


@pytest.mark.skipif(not graph_extraction_available(), reason="tree-sitter Python grammar not installed")
def test_the_call_chain_of_the_failing_function_reaches_both_repair_strategies(service):
    """V3 runs no code, so a traceback comes only from the caller: the last
    failed attempt of a turn. Each repair stage gets it with the call chain."""
    project = {"svc.py": ("def read():\n    return []\n\n"
                          "def load(data):\n    return clean(data)\n\n"
                          "def clean(data):\n    return data\n")}
    traceback = ("Traceback (most recent call last):\n"
                 '  File "svc.py", line 5, in load\n'
                 "    return clean(data)\n"
                 "NameError: name 'clean' is not defined")
    failure = {"code": project["svc.py"], "error": traceback}
    pr_cot_errors = []
    refinement_errors = []

    def repair(problem, code, error, llm_call, task_id, **limit):
        pr_cot_errors.append(error)
        return SimpleNamespace(repairs=[], total_tokens=0)

    def refine(**kwargs):
        refinement_errors.extend(c.error_output for c in kwargs["failing_candidates"])
        return SimpleNamespace(solved=False, total_tokens=0, total_iterations=1, winning_code="")

    service.pr_cot = SimpleNamespace(repair=repair)
    service.refinement_loop = SimpleNamespace(run=refine)

    for start_stage in ("pr_cot", "refinement"):
        service.run("fix load()", task_id="call-chain", file_path="svc.py", files=project,
                    turn={"start_stage": start_stage, "failures": [failure]},
                    limits=dict(run_steps.START_LIMITS))

    enriched = traceback + "\n\n" + graph.repair_context(project, "load", transitive=True)
    assert pr_cot_errors == [enriched]
    assert refinement_errors == [enriched]


class _OpenStream:
    """What the two stream openers need from a handler."""
    send_response = send_header = end_headers = staticmethod(lambda *_: None)

    def __init__(self):
        self.wfile = io.BytesIO()


@pytest.mark.parametrize("opener", ["_open_generate_stream", "_open_plan_stream"])
def test_a_progress_value_json_cannot_say_does_not_stop_the_run(opener):
    stream = _OpenStream()
    emit = getattr(main.V3Handler, opener)(stream)

    emit("phase", "lost", unserializable=object())
    emit("phase", "next")

    written = stream.wfile.getvalue().decode()
    assert "next" in written
    assert "lost" not in written

