"""What one pipeline run hands from step to step.

V3PipelineService.run starts one repair stage, and each step hands the next
what it found: a budget that is spent, the context a repair is given, an
event for the caller. Each test here makes one such hand-off happen and
checks what arrives on the other side. They drive the whole run with every
service adapter faked; no repair stage of the `service` fixture gives code.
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


def turn(start_stage):
    """A turn with one failed attempt, which does not parse."""
    return {"start_stage": start_stage, "failures": [{"code": "def a(:\n    pass\n", "error": "SyntaxError"}]}


@pytest.fixture
def service(monkeypatch):
    """A service whose repair stages are fakes: PR-CoT repairs nothing and
    refinement solves nothing."""
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    monkeypatch.delenv(pool_capture.CAPTURE_ENV, raising=False)
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")
    fake = v3pipeline.V3PipelineService()
    fake.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id, max_repairs: SimpleNamespace(repairs=[], total_tokens=0))
    fake.refinement_loop = SimpleNamespace(
        run=lambda **kwargs: SimpleNamespace(solved=False, total_tokens=0, total_iterations=1, winning_code=""))
    return fake


def test_every_recorded_event_reaches_the_progress_callback(service):
    streamed = []

    def progress(stage, detail, **data):
        streamed.append(stage)

    result = service.run("sum two ints", task_id="progress", progress_callback=progress, turn=turn("pr_cot"))

    assert "pr_cot" in streamed
    assert streamed == [event["stage"] for event in result["events"]]


@pytest.mark.parametrize("client_gone, request_cancelled, error", [
    pytest.param(True, False, adapters.ClientDisconnected, id="client-gone"),
    pytest.param(False, True, adapters.Cancelled, id="request-cancelled"),
])
def test_a_gone_client_or_a_cancelled_request_stops_the_run_before_the_repair(
        service, client_gone, request_cancelled, error):
    refinements = []
    service.refinement_loop = SimpleNamespace(run=lambda **kwargs: refinements.append(kwargs))

    def progress(stage, detail, **data):
        pass

    progress.disconnected = client_gone
    scope = adapters.CancelScope()
    if request_cancelled:
        scope.cancel()

    with pytest.raises(error):
        service.run("sum two ints", task_id="stop", progress_callback=progress, cancel_scope=scope,
                    turn=turn("refinement"))

    assert refinements == []


def test_a_budget_spent_before_pr_cot_ends_without_repairing(service, monkeypatch):
    """The run starts with model calls left. The step before PR-CoT, the
    call-chain context, spends the last of them."""
    def spend_the_calls(ctx, failing):
        ctx.llm.calls_left = 0
        return ""

    monkeypatch.setattr(v3pipeline, "_call_chain_context", spend_the_calls)
    repairs = []

    def repair(problem, code, error, llm_call, task_id, max_repairs):
        repairs.append(code)
        return SimpleNamespace(repairs=[], total_tokens=0)

    service.pr_cot = SimpleNamespace(repair=repair)

    result = service.run("sum two ints", task_id="budget-pr-cot", turn=turn("pr_cot"))

    assert repairs == []
    assert [e["detail"] for e in result["events"] if e["stage"] == "budget_exhausted"] == [
        "budget spent before PR-CoT repair"]
    assert result["code"] == ""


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

