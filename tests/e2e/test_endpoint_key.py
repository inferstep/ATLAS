"""The client key of an install, from the code that writes it to the endpoint that checks it.

`atlas.endpoint_key` and `atlas key --new` write the key in Python. The
atlas-endpoint binary reads it in Go. These tests run both against a fake
engine. All keys are made for one test run.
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

from .conftest import REPO, SERVICE_TOKEN, free_port, wait_for_port

ENDPOINT_BINARY = os.environ.get("ATLAS_ENDPOINT_BINARY", "/tmp/test-atlas-endpoint")

pytestmark = pytest.mark.skipif(
    not os.access(ENDPOINT_BINARY, os.X_OK),
    reason=f"atlas-endpoint binary not available at {ENDPOINT_BINARY} "
           f"— run `cd services/proxy && go build -o {ENDPOINT_BINARY} ./cmd/atlas-endpoint` first")

CHAT = ("POST", "/v1/chat/completions")
MODELS = ("GET", "/v1/models")
EVENTS = ("GET", "/events")
KEYED_ROUTES = [CHAT, MODELS, EVENTS]
KEY_REFUSAL = "Run `atlas key` to see the key."


class FakeEngine(BaseHTTPRequestHandler):
    """Answers like the engine and keeps the headers and the body of each request."""

    replies = {
        "/health": {"status": "ok"},
        "/v1/models": {"object": "list", "data": [{"id": "engine-model"}]},
        "/props": {"default_generation_settings": {"n_ctx": 8192}},
        "/v1/chat/completions": {"choices": [{
            "index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": "The color is violet."}}]},
    }

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        self.server.received.append((self.headers, body))
        reply = json.dumps(self.replies[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_POST = do_GET

    def log_message(self, *args):
        """Keep the test output free of request lines."""


@pytest.fixture
def engine():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    server.received = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@contextmanager
def running_endpoint(install, service_token_file, engine):
    """Run the endpoint on the key file of the install folder. Its output goes to endpoint.log there."""
    port = free_port()
    env = {
        "HOME": str(install),
        "ATLAS_PROXY_HOST": "127.0.0.1",
        "ATLAS_PROXY_PORT": str(port),
        "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine.server_port}",
        "ATLAS_SERVICE_TOKEN_FILE": service_token_file,
        "ATLAS_ENDPOINT_KEY_FILE": str(key_path(install)),
    }
    with open(install / "endpoint.log", "wb") as log:
        process = subprocess.Popen([ENDPOINT_BINARY], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_for_port(port)
        yield port, process
    finally:
        process.terminate()
        process.wait(timeout=15)


def open_request(port, route, key=None):
    """Send one request and return its reply with the body still unread, because /events does not end."""
    method, path = route
    body = json.dumps({"model": "atlas", "stream": False, "messages": [
        {"role": "user", "content": "Which color?"}]}) if route == CHAT else None
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    connection.request(method, path, body, headers)
    return connection.getresponse()


def send(port, route, key=None):
    """Send one request and return the status and the text of its reply."""
    with open_request(port, route, key) as reply:
        return reply.status, reply.read().decode()


def test_the_installed_key_opens_chat_models_and_events(tmp_path, service_token_file, engine):
    write_key(key_path(tmp_path))
    key = read_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        status, chat = send(port, CHAT, key)
        assert status == 200
        assert json.loads(chat)["choices"][0]["message"]["content"] == "The color is violet."

        status, models = send(port, MODELS, key)
        assert status == 200
        assert [model["id"] for model in json.loads(models)["data"]] == ["engine-model"]

        with open_request(port, EVENTS, key) as events:
            assert events.status == 200
            assert events.headers["Content-Type"] == "text/event-stream"


@pytest.mark.parametrize("wrong_key", [None, "wrong-key", SERVICE_TOKEN], ids=["no key", "wrong key", "service token"])
def test_another_key_opens_no_keyed_route_and_reaches_no_engine(tmp_path, service_token_file, engine, wrong_key):
    write_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        for route in KEYED_ROUTES:
            status, reply = send(port, route, wrong_key)
            assert status == 401, route
            assert KEY_REFUSAL in reply, route

    assert engine.received == []


def test_health_ready_and_version_need_no_key(tmp_path, service_token_file, engine):
    write_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        status, health = send(port, ("GET", "/health"))
        assert status == 200
        assert json.loads(health) == {"status": "ok", "session_store": "ok"}
        assert send(port, ("GET", "/ready")) == (200, "")
        status, version = send(port, ("GET", "/version"))
        assert status == 200
        assert "format_version" in json.loads(version)


def test_atlas_key_new_replaces_the_key_of_a_running_endpoint(tmp_path, service_token_file, engine):
    (tmp_path / "docker-compose.yml").touch()  # `atlas key` finds the install folder by this file.
    write_key(key_path(tmp_path))
    old_key = read_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, process):
        assert send(port, CHAT, old_key)[0] == 200

        new_key = subprocess.run(
            [sys.executable, "-m", "atlas", "key", "--new"], cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": str(REPO)}, capture_output=True, text=True, check=True).stdout

        assert new_key != old_key
        assert send(port, CHAT, old_key)[0] == 401
        assert send(port, CHAT, new_key)[0] == 200
        assert process.poll() is None, "the endpoint that started with the old key must still run"


def test_an_unreadable_or_missing_key_file_closes_the_keyed_routes(tmp_path, service_token_file, engine):
    assert os.geteuid() != 0, "root reads a file with mode 000, so this test needs another user"
    key_file = key_path(tmp_path)
    write_key(key_file)
    first_key = read_key(key_file)

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        assert send(port, MODELS, first_key)[0] == 200

        key_file.chmod(0o000)
        assert [send(port, route, first_key)[0] for route in KEYED_ROUTES] == [401, 401, 401]
        assert send(port, ("GET", "/health"))[0] == 200

        key_file.unlink()
        assert [send(port, route, first_key)[0] for route in KEYED_ROUTES] == [401, 401, 401]
        assert send(port, ("GET", "/health"))[0] == 200

        write_key(key_file)
        assert send(port, MODELS, read_key(key_file))[0] == 200


def test_the_engine_gets_the_service_token_and_no_client_key(tmp_path, service_token_file, engine):
    write_key(key_path(tmp_path))
    key = read_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        assert send(port, CHAT, key)[0] == 200
        assert send(port, MODELS, key)[0] == 200
        assert send(port, ("GET", "/ready"), key)[0] == 200

    assert len(engine.received) == 4  # chat, the model list with its context size, and the health check
    for headers, body in engine.received:
        assert headers.get_all("Authorization") == [f"Bearer {SERVICE_TOKEN}"]
        assert key not in str(headers) + body


def test_the_output_and_the_events_hold_no_key(tmp_path, service_token_file, engine):
    write_key(key_path(tmp_path))
    old_key = read_key(key_path(tmp_path))

    with running_endpoint(tmp_path, service_token_file, engine) as (port, _):
        events = open_request(port, EVENTS, old_key)
        assert send(port, CHAT, old_key)[0] == 200
        assert send(port, CHAT, SERVICE_TOKEN)[0] == 401
        write_key(key_path(tmp_path), rotate=True)
        new_key = read_key(key_path(tmp_path))
        assert send(port, CHAT, old_key)[0] == 401
        assert send(port, CHAT, new_key)[0] == 200

    # The endpoint ends its event streams when it stops, so this reads the whole stream.
    event_text = events.read().decode()
    log_text = (tmp_path / "endpoint.log").read_text()
    assert "stage_end" in event_text
    assert "chat request" in log_text
    for secret in (old_key, new_key, SERVICE_TOKEN, "Bearer "):
        assert secret not in event_text
        assert secret not in log_text
