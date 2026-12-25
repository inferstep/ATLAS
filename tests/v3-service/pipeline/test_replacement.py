"""A turn gets a replacement from V3.

The real V3 service and the fake engine of test_stage_switches.py.
"""
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import adapters
import main
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate

TASK = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}
FIXED_PY = "import sys\nprint(sum(int(x) for x in sys.stdin.read().split()))\n"
FAILURE = {"code": "import sys\nprint(totl)\n", "error": "NameError: name 'totl' is not defined\n"}


@pytest.fixture
def service(monkeypatch):
    """The real V3 service and the fake engine, on local ports."""
    FakeEngine.requests = []
    FakeEngine.code = FIXED_PY
    FakeEngine.delay = 0.0
    FakeEngine.refuse_number = None
    FakeEngine.reasoning = ""
    FakeEngine.hold = None
    servers = [ThreadingHTTPServer(("127.0.0.1", 0), handler)
               for handler in (FakeEngine, main.V3Handler)]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    engine_port, service_port = (server.server_address[1] for server in servers)
    monkeypatch.setattr(adapters, "INFERENCE_URL", f"http://127.0.0.1:{engine_port}")
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "")
    yield SimpleNamespace(url=f"http://127.0.0.1:{service_port}/v3/generate")
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("start_stage", ["pr_cot", "refinement"])
def test_a_repair_turn_with_pool_capture_gets_a_replacement(
        service, monkeypatch, tmp_path, start_stage):
    capture_file = tmp_path / "pool.jsonl"
    monkeypatch.setenv("ATLAS_V3_CAPTURE_POOL", str(capture_file))
    body = {**TASK, "turn": {"start_stage": start_stage, "failures": [FAILURE]}}

    kind, response = post_generate(service.url, body)[-1]

    assert kind == "result"
    assert response["passed"] is True
    assert response["code"] == FIXED_PY
    assert response["phase_solved"] == start_stage
    assert capture_file.read_text().strip()
