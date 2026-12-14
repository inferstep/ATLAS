"""The fake engine of the job `Pipeline connections` gives the replies that the connection tests expect.

These tests start the engine in this process, with no Docker, and send it requests as the endpoint and the V3
service do.
"""
import http.client
import json
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

from tests.infrastructure.connections import fake_engine

TOKEN = "service-token-of-the-test"
# The system prompt of PR-CoT when it asks for a repair. The engine replies with code.
REPAIR_SYSTEM = "You are an expert programmer. Think carefully about the root cause, then write a complete corrected solution."


@pytest.fixture
def engine(tmp_path, monkeypatch):
    """The address of a running fake engine with the start config. The engine reads TOKEN as its service token."""
    (tmp_path / "service-token").write_text(TOKEN + "\n", encoding="utf-8")
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(tmp_path / "service-token"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), fake_engine.Engine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"127.0.0.1:{server.server_port}"
    send(address, "POST", "/_test/config", {"reset_v3": True})
    yield address
    send(address, "POST", "/_test/config", {"reset_v3": True})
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


def v3_body(system, user):
    """The body of a chat request of the V3 service."""
    return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "stream": True}


def v3_headers(invocation):
    return {"Authorization": f"Bearer {TOKEN}", "X-ATLAS-Request-ID": "chatcmpl-test",
            "X-ATLAS-V3-Invocation-ID": invocation}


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


def test_a_client_request_of_another_length_gets_the_write_of_the_config(engine):
    send(engine, "POST", "/_test/config", {"endpoint_write": {"path": "total.py", "content": "print(6)\n"}})

    status, stream = send(engine, "POST", "/v1/chat/completions", {"messages": [{"role": "user", "content": "hi"}] * 3})

    assert status == 200
    (first, _), (_, finish_reason) = deltas(stream)
    (call,) = first["tool_calls"]
    assert call["function"]["name"] == "write"
    assert json.loads(call["function"]["arguments"]) == {"path": "total.py", "content": "print(6)\n"}
    assert finish_reason == "tool_calls"


@pytest.mark.parametrize("method, path", [
    ("POST", "/v1/chat/completions"),
    ("POST", "/_test/config"),
    ("POST", "/_test/release"),
    ("GET", "/_test/v3-requests"),
])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer another-token"}], ids=["no token", "wrong token"])
def test_a_request_with_no_token_or_a_wrong_token_gets_401(engine, method, path, headers):
    status, _ = send(engine, method, path, {"messages": []} if method == "POST" else None, headers)

    assert status == 401


def test_each_v3_call_gets_the_reply_of_its_stage_and_is_recorded_not_printed(engine, capsys):
    send(engine, "POST", "/_test/config", {"v3_code": "print(1)\n"})

    _, constraints = send(engine, "POST", "/v1/chat/completions", v3_body(
        "You are an expert programmer. Respond directly and concisely.",
        "Read this problem carefully. Identify 2 distinct CONSTRAINTS"), v3_headers("call-1"))
    _, analysis = send(engine, "POST", "/v1/chat/completions", v3_body(
        "You are an expert code reviewer. Analyze code failures precisely.", "Code that FAILED:\nprint(0)"),
        v3_headers("call-2"))
    _, repair = send(engine, "POST", "/v1/chat/completions", v3_body(REPAIR_SYSTEM, "Write the fix."),
                     v3_headers("call-3"))
    _, recorded = send(engine, "GET", "/_test/v3-requests")

    assert deltas(constraints)[0][0]["content"] == fake_engine.CONSTRAINTS
    assert deltas(analysis)[0][0]["content"] == fake_engine.HYPOTHESIS
    assert deltas(repair)[0][0]["content"] == "```python\nprint(1)\n```\n"
    assert [(call["stage"], call["request_id"], call["invocation_id"]) for call in json.loads(recorded)] == [
        ("plansearch", "chatcmpl-test", "call-1"), ("pr_cot", "chatcmpl-test", "call-2"),
        ("pr_cot", "chatcmpl-test", "call-3")]
    assert capsys.readouterr().out == ""


def test_the_code_after_the_marker_replaces_the_code_once_a_v3_prompt_holds_the_marker(engine):
    send(engine, "POST", "/_test/config", {"v3_code": "print(1\n",
                                           "v3_code_after_marker": {"marker": "Code that FAILED:", "code": "print(1)\n"}})

    _, before = send(engine, "POST", "/v1/chat/completions", v3_body(REPAIR_SYSTEM, "Write total.py."),
                     v3_headers("call-1"))
    send(engine, "POST", "/v1/chat/completions", v3_body(REPAIR_SYSTEM, "Code that FAILED:\nprint(1\n"),
         v3_headers("call-2"))
    _, after = send(engine, "POST", "/v1/chat/completions", v3_body(REPAIR_SYSTEM, "Write total.py."),
                    v3_headers("call-3"))

    assert deltas(before)[0][0]["content"] == "```python\nprint(1\n```\n"
    assert deltas(after)[0][0]["content"] == "```python\nprint(1)\n```\n"


def test_a_held_v3_call_sends_its_reasoning_and_waits_for_the_release(engine):
    send(engine, "POST", "/_test/config", {"v3_code": "print(1)\n", "v3_reasoning": "thinking 9d2e", "hold": True})

    connection = http.client.HTTPConnection(engine, timeout=10)
    connection.request("POST", "/v1/chat/completions", body=json.dumps(v3_body(REPAIR_SYSTEM, "Write the fix.")),
                       headers=v3_headers("call-1"))
    response = connection.getresponse()
    reasoning_line = response.readline().decode()
    held = not fake_engine.RELEASED.is_set()
    send(engine, "POST", "/_test/release")
    rest = response.read().decode()
    connection.close()

    assert deltas(reasoning_line)[0][0]["reasoning_content"] == "thinking 9d2e"
    assert held
    assert deltas(rest)[0][0]["content"] == "```python\nprint(1)\n```\n"


def test_the_delay_comes_before_each_v3_reply(engine):
    send(engine, "POST", "/_test/config", {"v3_code": "print(1)\n", "delay": 0.3})

    started = time.monotonic()
    send(engine, "POST", "/v1/chat/completions", v3_body(REPAIR_SYSTEM, "Write the fix."), v3_headers("call-1"))
    took = time.monotonic() - started

    assert took >= 0.3
