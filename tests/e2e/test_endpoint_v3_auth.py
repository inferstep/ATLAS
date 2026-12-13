"""End-to-end test of service-token auth between real atlas-endpoint and real v3-service.

Boots the compiled atlas-endpoint binary and the real services/v3-service/main.py
with ATLAS_SERVICE_TOKEN_FILE enabled (mode 0600), against a local fake engine
and a minimal fake lens. Verifies:
- matching service token: v3-service accepts /v3/generate, calls the fake engine
  with Authorization: Bearer <service-token>, and atlas-endpoint delivers the V3
  replacement tool call to the client;
- mismatched or absent service token: v3-service refuses /v3/generate with HTTP
  401, the fake engine receives zero V3 requests, and atlas-endpoint fails soft
  with candidate 1;
- secret hygiene: neither the service token nor the client key appears in
  atlas-endpoint logs, v3-service logs, or client HTTP responses.
"""

import http.client
import json
import os
import subprocess
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from atlas.endpoint_key import key_path, read_key, write_key

from .conftest import REPO, free_port, wait_for_port

ENDPOINT_BINARY = os.environ.get("ATLAS_ENDPOINT_BINARY", "/tmp/test-atlas-endpoint")
RECORDED_REQUEST = REPO / "tests" / "conformance" / "opencode" / "2.2.7-failed-runs" / "17.json"

pytestmark = pytest.mark.skipif(
    not os.access(ENDPOINT_BINARY, os.X_OK),
    reason=f"atlas-endpoint binary not available at {ENDPOINT_BINARY} "
           f"— run `cd services/proxy && go build -o {ENDPOINT_BINARY} ./cmd/atlas-endpoint` first",
)

MODEL_CODE = (
    "import sys\n"
    "\n"
    "\n"
    "def read_numbers(path):\n"
    "    numbers = []\n"
    "    for line in open(path):\n"
    "        numbers.append(line)\n"
    "    return numbers\n"
    "\n"
    "\n"
    'print(sum(read_numbers("numbers.txt")))\n'
)

V3_CODE = MODEL_CODE.replace("append(line)", "append(int(line))", 1)


def _v3_llm_reply(req: dict) -> str:
    messages = req.get("messages", [])
    all_text = "\n".join(m.get("content", "") for m in messages if isinstance(m.get("content"), str))
    if "CONSTRAINTS" in all_text and "Identify" in all_text:
        return "CONSTRAINT SET 1:\n- parse each line as int\n\nCONSTRAINT SET 2:\n- sum integer values\n"
    if "Design a solution plan" in all_text:
        return "PLAN: read each line from numbers.txt, convert to int, and print the sum"
    if "test cases" in all_text:
        return "no structured cases"
    return f"```python\n{V3_CODE}```"


class _FakeEngineHandler(BaseHTTPRequestHandler):
    """Serves both atlas-endpoint (chat + masking) and v3-service (SSE completions)."""

    def log_message(self, *args):
        pass

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        elif self.path == "/props":
            self._send_json(200, {"default_generation_settings": {"n_ctx": 8192}})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        if self.path == "/apply-template":
            self._send_json(200, {"prompt": "prompt text"})
            return
        if self.path == "/tokenize":
            self._send_json(200, {"tokens": [1, 2, 3, 4, 5]})
            return
        if self.path.startswith("/v1/embeddings") or self.path.startswith("/embedding"):
            self._send_json(404, {"error": "no embeddings"})
            return
        if self.path != "/v1/chat/completions":
            self._send_json(404, {"error": "not found"})
            return

        req = json.loads(raw)
        if req.get("tools"):
            self.server.endpoint_calls.append(self.headers.get_all("Authorization") or [])
            tool_args = json.dumps({"path": "total.py", "content": MODEL_CODE})
            self._send_json(200, {
                "choices": [{
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "tool_calls": [{
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "write", "arguments": tool_args},
                        }],
                    },
                }],
                "usage": {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13},
            })
            return

        self.server.v3_calls.append(self.headers.get_all("Authorization") or [])
        reply = _v3_llm_reply(req)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        delta = json.dumps({"choices": [{"delta": {"content": reply}}]})
        usage = json.dumps({
            "choices": [],
            "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
        })
        for line in (delta, usage, "[DONE]"):
            self.wfile.write(f"data: {line}\n\n".encode())
        self.wfile.flush()


class _FakeLensHandler(BaseHTTPRequestHandler):
    """Minimal fake lens that prefers V3_CODE over MODEL_CODE."""

    def log_message(self, *args):
        pass

    def _send_json(self, obj: dict):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json({
                "service": "geometric-lens",
                "status": "healthy",
                "subsystems": {
                    "llama_server": {"reachable": True},
                    "lens": {
                        "cost_field_loaded": True,
                        "gx_loaded": True,
                        "cx_calibrated": True,
                        "gx_calibrated": True,
                        "self_test_pass": True,
                        "fingerprint_ok": None,
                    },
                },
            })
        elif self.path == "/ready":
            self._send_json({"ready": True, "llama_server": True, "lens_self_test": True})
        else:
            self._send_json({"status": "ok"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length) or b"{}")
        text = req.get("text", "")
        if self.path == "/internal/lens/gx-score":
            energy, norm = (2.0, 0.20) if "int(line)" in text else (9.0, 0.15)
            self._send_json({
                "enabled": True,
                "cx_energy": energy,
                "cx_normalized": norm,
                "cx_calibrated": True,
                "gx_score": 0.9,
                "gx_available": True,
                "verdict": "likely_correct",
            })
        elif self.path == "/internal/lens/score-per-step":
            self._send_json({
                "enabled": True,
                "gx_available": True,
                "n_tokens": 12,
                "latency_ms": 1,
                "aggregate": {
                    "first_off_rails_idx": -1,
                    "gx_score_min": 0.9,
                    "gx_score_mean": 0.92,
                    "cx_norm_max": 0.3,
                    "cx_norm_mean": 0.2,
                },
                "thresholds": {"off_rails": 0.34, "low": 0.34, "severe": 0.28},
            })
        else:
            self._send_json({"status": "ok"})


@contextmanager
def _running_http_server(handler_cls):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    server.endpoint_calls = []
    server.v3_calls = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


@contextmanager
def _running_v3_service(log_path, engine_port: int, lens_port: int, token_file):
    port = free_port()
    env = {
        **os.environ,
        "ATLAS_V3_PORT": str(port),
        "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine_port}",
        "ATLAS_LENS_URL": f"http://127.0.0.1:{lens_port}",
        "ATLAS_SERVICE_TOKEN_FILE": str(token_file),
        "ATLAS_V3_TELEMETRY_DIR": "0",
    }
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(REPO / "services" / "v3-service"),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    try:
        wait_for_port(port)
        yield port
    finally:
        proc.terminate()
        proc.wait(timeout=15)


@contextmanager
def _running_endpoint(install, log_path, engine_port: int, v3_port: int, token_file):
    port = free_port()
    env = {
        "HOME": str(install),
        "ATLAS_PROXY_HOST": "127.0.0.1",
        "ATLAS_PROXY_PORT": str(port),
        "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine_port}",
        "ATLAS_ENDPOINT_KEY_FILE": str(key_path(install)),
        "ATLAS_SERVICE_TOKEN_FILE": str(token_file),
        "ATLAS_CANDIDATES": "true",
        "ATLAS_V3_URL": f"http://127.0.0.1:{v3_port}",
        "ATLAS_V3_CANDIDATES": "2",
        "ATLAS_V3_MODEL_CALLS": "10",
        "ATLAS_V3_REPAIRS": "0",
    }
    with open(log_path, "wb") as log:
        proc = subprocess.Popen([ENDPOINT_BINARY], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_for_port(port)
        yield port
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def _recorded_chat_payload() -> dict:
    data = json.loads(RECORDED_REQUEST.read_text())
    data["messages"] = data["messages"][:4]
    data["stream"] = False
    data.pop("stream_options", None)
    return data


def _post_chat(port: int, client_key: str, payload: dict) -> tuple[int, str]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload),
            {"Content-Type": "application/json", "Authorization": f"Bearer {client_key}"},
        )
        resp = conn.getresponse()
        return resp.status, resp.read().decode()
    finally:
        conn.close()


def test_matching_service_token_reaches_v3_and_delivers_replacement(tmp_path):
    service_token = "atlas-st-e2e-matching-v3-auth-secret"
    token_file = tmp_path / "service-token"
    token_file.write_text(service_token + "\n")
    token_file.chmod(0o600)

    write_key(key_path(tmp_path))
    client_key = read_key(key_path(tmp_path))
    endpoint_log = tmp_path / "endpoint.log"
    v3_log = tmp_path / "v3.log"

    with (
        _running_http_server(_FakeEngineHandler) as engine,
        _running_http_server(_FakeLensHandler) as lens,
        _running_v3_service(v3_log, engine.server_port, lens.server_port, token_file) as v3_port,
        _running_endpoint(tmp_path, endpoint_log, engine.server_port, v3_port, token_file) as ep_port,
    ):
        status, body = _post_chat(ep_port, client_key, _recorded_chat_payload())

    assert status == 200, body
    reply = json.loads(body)
    tool_calls = reply["choices"][0]["message"]["tool_calls"]
    assert len(tool_calls) == 1
    args = json.loads(tool_calls[0]["function"]["arguments"])
    assert args["path"] == "total.py"
    assert args["content"] == V3_CODE

    assert len(engine.v3_calls) >= 1, "expected real v3-service to call the fake engine"
    for auth_headers in engine.v3_calls:
        assert auth_headers == [f"Bearer {service_token}"]

    ep_log_text = endpoint_log.read_text()
    v3_log_text = v3_log.read_text()
    assert "outcome=replaced" in ep_log_text
    for secret in (service_token, client_key):
        assert secret not in ep_log_text
        assert secret not in v3_log_text
        assert secret not in body


@pytest.mark.parametrize("endpoint_token_mode", ["mismatched", "absent"])
def test_mismatched_or_absent_service_token_gets_401_and_fails_soft(tmp_path, endpoint_token_mode):
    v3_token = "atlas-st-e2e-v3-enforced-secret"
    v3_token_file = tmp_path / "v3-service-token"
    v3_token_file.write_text(v3_token + "\n")
    v3_token_file.chmod(0o600)

    wrong_token = "atlas-st-e2e-wrong-endpoint-secret"
    if endpoint_token_mode == "mismatched":
        endpoint_token_file = tmp_path / "endpoint-service-token"
        endpoint_token_file.write_text(wrong_token + "\n")
        endpoint_token_file.chmod(0o600)
    else:
        endpoint_token_file = tmp_path / "nonexistent-service-token"

    write_key(key_path(tmp_path))
    client_key = read_key(key_path(tmp_path))
    endpoint_log = tmp_path / "endpoint.log"
    v3_log = tmp_path / "v3.log"

    with (
        _running_http_server(_FakeEngineHandler) as engine,
        _running_http_server(_FakeLensHandler) as lens,
        _running_v3_service(v3_log, engine.server_port, lens.server_port, v3_token_file) as v3_port,
        _running_endpoint(tmp_path, endpoint_log, engine.server_port, v3_port, endpoint_token_file) as ep_port,
    ):
        status, body = _post_chat(ep_port, client_key, _recorded_chat_payload())

    assert status == 200, body
    reply = json.loads(body)
    tool_calls = reply["choices"][0]["message"]["tool_calls"]
    assert len(tool_calls) == 1
    args = json.loads(tool_calls[0]["function"]["arguments"])
    assert args["path"] == "total.py"
    assert args["content"] == MODEL_CODE

    assert engine.v3_calls == [], f"v3-service must reject 401 before calling engine, got {engine.v3_calls}"

    ep_log_text = endpoint_log.read_text()
    v3_log_text = v3_log.read_text()
    assert "401" in ep_log_text
    assert "level_down" in ep_log_text
    for secret in (v3_token, wrong_token, client_key):
        assert secret not in ep_log_text
        assert secret not in v3_log_text
        assert secret not in body
