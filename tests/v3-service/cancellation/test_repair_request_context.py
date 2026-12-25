"""The identity of the request on each model call of a repair.

Each outbound inference call carries the request ID and the invocation ID of
the request that it works for. The engine side can enforce that: a call with
an unknown identity gets an HTTP 403. The identity lives on the adapter of
the request, and not in a ContextVar.

These tests use a real enforcing upstream over real sockets, because an
in-process double does not show which headers arrive.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

import adapters
import pipeline
from structured_log import set_request_id

START_STAGES = ("pr_cot", "refinement")


@pytest.fixture
def relay(monkeypatch):
    """An upstream that refuses each request ID that is not in `allowed`. It
    answers the others with Python that does not parse, so a repair uses each
    of its model calls. `calls` holds the identity and the text of each call."""
    state = SimpleNamespace(allowed=set(), calls=[])

    class Relay(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            text = self.rfile.read(int(self.headers["Content-Length"])).decode()
            request_id = self.headers.get(adapters.REQUEST_ID_HEADER, "")
            state.calls.append((request_id, self.headers.get(adapters.INVOCATION_ID_HEADER, ""), text))
            if request_id not in state.allowed:
                self.send_error(403)
                return
            delta = {"choices": [{"delta": {"content": "```python\ntotal = = 1\n```"}}]}
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(f"data: {json.dumps(delta)}\n\ndata: [DONE]\n\n".encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Relay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(adapters, "INFERENCE_URL", f"http://127.0.0.1:{server.server_address[1]}")
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    yield state
    server.shutdown()
    server.server_close()


def repair(start_stage, tag):
    """One repair turn of the request req-<tag>, whose problem names the tag."""
    return pipeline.V3PipelineService().run(
        f"sum the file of {tag}", task_id=f"task-{tag}", file_path="total.py",
        turn={"start_stage": start_stage, "failures": [{"code": "total = 1\n", "error": "wrong total"}]},
        trace_request_id=f"req-{tag}", v3_invocation_id=f"inv-{tag}")


@pytest.mark.parametrize("start_stage", START_STAGES)
def test_each_model_call_carries_the_request_and_the_invocation(relay, start_stage):
    relay.allowed = {"req-A"}

    repair(start_stage, "A")

    assert len(relay.calls) > 1
    assert {(request, invocation) for request, invocation, _ in relay.calls} == {("req-A", "inv-A")}


def test_two_concurrent_requests_never_exchange_ids(relay):
    relay.allowed = {"req-A", "req-B"}

    threads = [threading.Thread(target=repair, args=("pr_cot", tag)) for tag in ("A", "B")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    named = [call for call in relay.calls if "sum the file of" in call[2]]
    assert {request for request, _, _ in named} == {"req-A", "req-B"}
    for request, invocation, text in named:
        tag = request.removeprefix("req-")
        assert invocation == f"inv-{tag}"
        assert f"sum the file of {tag}" in text


@pytest.mark.parametrize("start_stage", START_STAGES)
def test_a_refused_call_is_an_error_of_the_stage_and_not_a_repair_with_no_result(relay, start_stage):
    """The upstream refuses the request. The run ends with no code, and the
    event of the stage names the refusal. The event of a stage that ran and
    found no repair is not sent."""
    result = repair(start_stage, "A")

    details = {event["stage"]: event["detail"] for event in result["events"]}
    assert "403" in details[f"{start_stage}_error"]
    assert f"{start_stage}_failed" not in details
    assert result["phase_solved"] == "no_replacement"


def test_the_identity_does_not_come_from_the_contextvar(relay):
    relay.allowed = {"req-A"}
    set_request_id("req-CONTEXTVAR")
    try:
        repair("pr_cot", "A")
    finally:
        set_request_id("")

    assert {request for request, _, _ in relay.calls} == {"req-A"}


def test_no_request_means_no_identity_and_no_header():
    """A caller with no scope and no identity sends the call with no
    attribution, because there is nothing to attribute it to."""
    headers = adapters.LLMAdapter()._inference_headers()

    assert adapters.REQUEST_ID_HEADER not in headers
    assert headers["Content-Type"] == "application/json"
