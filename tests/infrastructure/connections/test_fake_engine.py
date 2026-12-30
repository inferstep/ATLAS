"""The fake engine of the job `Pipeline connections` gives the replies that the connection tests expect.

These tests start the engine in this process, with no Docker, and send it requests as the endpoint does.
"""
import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from tests.infrastructure.connections import fake_engine

TOKEN = "service-token-of-the-test"


@pytest.fixture
def engine(tmp_path, monkeypatch):
    """The address of a running fake engine. The engine reads TOKEN as its service token."""
    (tmp_path / "service-token").write_text(TOKEN + "\n", encoding="utf-8")
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(tmp_path / "service-token"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), fake_engine.Engine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"127.0.0.1:{server.server_port}"
    yield address
    server.shutdown()
    server.server_close()


def send(address, method, path, body=None, headers=None):
    """Send one request with the service token, or with the given headers. Returns the status and the body text."""
    connection = http.client.HTTPConnection(address, timeout=10)
    connection.request(method, path, body=None if body is None else json.dumps(body),
                       headers={"Authorization": f"Bearer {TOKEN}"} if headers is None else headers)
    response = connection.getresponse()
    text = response.read().decode()
    connection.close()
    return response.status, text


def deltas(stream):
    """The deltas and the finish reasons in the text of an event stream, in their order."""
    chunks = [json.loads(line.removeprefix("data: ")) for line in stream.splitlines() if line.startswith("data: {")]
    return [(choice["delta"], choice.get("finish_reason")) for chunk in chunks for choice in chunk["choices"]]


@pytest.mark.parametrize("message_count, delta, finish_reason", [
    (2, {"tool_calls": fake_engine.READ_CALLS}, "tool_calls"),
    (5, {"content": "The color is"}, "length"),
    (7, {"content": "The color is violet. The shape is square."}, "stop"),
    (9, {"content": "Your last response hit the output token limit"}, "stop"),
])
def test_a_recorded_client_request_gets_its_reply_and_its_body_is_printed(engine, capsys, message_count, delta,
                                                                          finish_reason):
    body = {"messages": [{"role": "user", "content": "hi"}] * message_count, "stream": True}

    status, stream = send(engine, "POST", "/v1/chat/completions", body)

    assert status == 200
    assert deltas(stream) == [({"role": "assistant", **delta}, None), ({}, finish_reason)]
    assert stream.endswith("data: [DONE]\n\n")
    assert [json.loads(line) for line in capsys.readouterr().out.splitlines()] == [body]


@pytest.mark.parametrize("method, path", [
    ("POST", "/v1/chat/completions"),
    ("POST", "/tokenize"),
    ("GET", "/props"),
])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer another-token"}], ids=["no token", "wrong token"])
def test_a_request_with_no_token_or_a_wrong_token_gets_401(engine, method, path, headers):
    status, _ = send(engine, method, path, {"messages": []} if method == "POST" else None, headers)

    assert status == 401
