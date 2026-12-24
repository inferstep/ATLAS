"""The transport swap must not change uncancelled generation semantics.

c98184c and 7124bb5 replaced urlopen with http.client so cancellation could
reach a blocked read. That is a change to the one path every V3 generation
uses, and "the suite still passes" is not the same claim as "the request on
the wire is the same request". These compare both transports against the same
recording server, field by field.
"""
import io
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

V3 = os.path.join(os.path.dirname(__file__), "..", "..", "services", "v3-service")
sys.path.insert(0, V3)
import adapters


class Recorder(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen = []
    lock = threading.Lock()
    mode = "ok"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        with Recorder.lock:
            Recorder.seen.append({
                "method": self.command, "path": self.path,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": body, "len": n})
        if Recorder.mode == "500":
            self.send_response(500)
            self.send_header("Content-Length", "11")
            self.end_headers()
            self.wfile.write(b"upstream ko")
            return
        if Recorder.mode == "empty":
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        payload = {"choices": [{"text": "```python\nx = 1\n```"}],
                   "usage": {"total_tokens": 7, "completion_tokens": 7}}
        if Recorder.mode == "large":
            payload["choices"][0]["text"] = "```python\n" + ("y = 1\n" * 20000) + "```"
        if Recorder.mode == "malformed":
            data = b"data: {not json}\n\ndata: [DONE]\n\n"
        else:
            data = (f"data: {json.dumps(payload)}\n\n" "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def rec():
    Recorder.seen = []
    Recorder.mode = "ok"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    old = adapters.INFERENCE_URL
    adapters.INFERENCE_URL = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        yield srv
    finally:
        adapters.INFERENCE_URL = old
        srv.shutdown()
        srv.server_close()


def via_urlopen(payload):
    """The pre-c98184c transport, reconstructed for comparison only."""
    req = urllib.request.Request(
        f"{adapters.INFERENCE_URL}/v1/chat/completions",
        data=payload, headers=adapters._service_headers())
    with urllib.request.urlopen(req, timeout=600) as resp:
        return resp.status, resp.read()


def via_httpclient(payload):
    a = adapters.LLMAdapter(progress_callback=None)
    with a._open_inference(payload) as resp:
        return resp.status, resp.read()


PAYLOAD = json.dumps({"model": "default", "messages": [{"role": "user", "content": "hi"}],
                      "stream": False}).encode()


def test_request_on_the_wire_is_identical(rec):
    via_urlopen(PAYLOAD)
    via_httpclient(PAYLOAD)
    with Recorder.lock:
        old, new = Recorder.seen[0], Recorder.seen[1]
    assert old["method"] == new["method"] == "POST"
    assert old["path"] == new["path"] == "/v1/chat/completions"
    assert old["body"] == new["body"] == PAYLOAD
    assert old["len"] == new["len"] == len(PAYLOAD)
    # Framing: both must declare Content-Length, never chunk the request.
    assert old["headers"].get("content-length") == new["headers"].get("content-length")
    assert "transfer-encoding" not in new["headers"], "the request was chunked"
    for h in adapters._service_headers():
        assert new["headers"].get(h.lower()) == old["headers"].get(h.lower()), h


def test_the_service_token_goes_out_on_the_inference_call(rec, monkeypatch):
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "the-token")

    via_httpclient(PAYLOAD)

    with Recorder.lock:
        assert Recorder.seen[0]["headers"]["authorization"] == "Bearer the-token"


def test_no_service_token_sends_no_authorization(rec, monkeypatch):
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "")

    via_httpclient(PAYLOAD)

    with Recorder.lock:
        assert "authorization" not in Recorder.seen[0]["headers"]


def test_successful_response_parses_identically(rec):
    so, bo = via_urlopen(PAYLOAD)
    sn, bn = via_httpclient(PAYLOAD)
    assert so == sn == 200
    assert bo == bn


def test_large_response_is_identical(rec):
    Recorder.mode = "large"
    so, bo = via_urlopen(PAYLOAD)
    sn, bn = via_httpclient(PAYLOAD)
    assert so == sn
    assert bo == bn
    assert len(bn) > 100_000


def test_empty_response_is_identical(rec):
    Recorder.mode = "empty"
    so, bo = via_urlopen(PAYLOAD)
    sn, bn = via_httpclient(PAYLOAD)
    assert so == sn == 200
    assert bo == bn == b""


def test_non_200_raises_the_same_class(rec):
    Recorder.mode = "500"
    with pytest.raises(urllib.error.HTTPError) as old:
        via_urlopen(PAYLOAD)
    with pytest.raises(urllib.error.HTTPError) as new:
        via_httpclient(PAYLOAD)
    assert old.value.code == new.value.code == 500


def test_connection_refusal_is_an_oserror_either_way():
    old = adapters.INFERENCE_URL
    adapters.INFERENCE_URL = "http://127.0.0.1:9"
    try:
        with pytest.raises(OSError):
            via_urlopen(PAYLOAD)
        with pytest.raises(OSError):
            via_httpclient(PAYLOAD)
    finally:
        adapters.INFERENCE_URL = old


def test_malformed_stream_body_reaches_the_parser_unchanged(rec):
    Recorder.mode = "malformed"
    so, bo = via_urlopen(PAYLOAD)
    sn, bn = via_httpclient(PAYLOAD)
    assert bo == bn, "the parser would see different bytes"


def test_call_count_and_cleanup(rec):
    for _ in range(5):
        via_httpclient(PAYLOAD)
    with Recorder.lock:
        assert len(Recorder.seen) == 5
    assert threading.active_count() < 20


def test_timeout_value_is_preserved():
    import inspect
    src = inspect.getsource(adapters.LLMAdapter._open_inference)
    assert "timeout=600" in src, "the transport swap changed the timeout"


def test_a_retry_after_a_dropped_stream_sends_the_same_request(monkeypatch):
    """A stream that breaks mid-way is retried, and the retry carries the request body, not the last line read."""
    sent = []

    class Stream:
        """A response that yields its lines, then breaks like a reset connection when `breaks` is set."""

        def __init__(self, lines, breaks):
            self.lines, self.breaks = lines, breaks

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            yield from self.lines
            if self.breaks:
                raise OSError("connection reset mid-stream")

    chunk = b'data: {"choices": [{"delta": {"content": "x = 1"}}]}\n'
    answers = [Stream([chunk], breaks=True), Stream([chunk, b"data: [DONE]\n"], breaks=False)]

    def open_inference(payload):
        sent.append(payload)
        return answers[len(sent) - 1]

    a = adapters.LLMAdapter(progress_callback=None)
    monkeypatch.setattr(a, "_open_inference", open_inference)
    monkeypatch.setattr(adapters.time, "sleep", lambda seconds: None)

    out = a._send({"prompt": "<|im_start|>user\nwrite x<|im_end|>\n", "stream": True})

    assert len(sent) == 2
    assert sent[1] == sent[0], "the retry did not send the original request body"
    assert json.loads(sent[0])["stream"] is True
    assert out["choices"][0]["text"] == "x = 1"


@pytest.mark.parametrize("reply, choices", [
    ({}, None),
    ({"choices": []}, []),
    ({"choices": [{"text": "legacy"}]}, [{"text": "legacy"}]),
    ({"choices": [{"message": {}}, {"text": "second"}]},
     [{"message": {}, "text": ""}, {"text": "second"}]),
    ({"choices": [{"message": {"content": "answer"}}]},
     [{"message": {"content": "answer"}, "text": "answer"}]),
])
def test_ordinary_reply_copies_the_first_message_content(monkeypatch, reply, choices):
    adapter = adapters.LLMAdapter()
    reply["usage"] = {"total_tokens": 7}
    monkeypatch.setattr(adapter, "_open_inference", lambda payload: io.BytesIO(json.dumps(reply).encode()))

    result = adapter._send({"stream": False})

    expected = {"usage": {"total_tokens": 7}}
    if choices is not None:
        expected["choices"] = choices
    assert result == expected


def test_stream_emits_content_in_order_and_keeps_the_last_usage(monkeypatch):
    stream = (
        b'skip: {"choices":[{"delta":{"content":"ignore"}}]}\n'
        b'data: invalid\n'
        b'data: {"choices":[{"delta":null}]}\n'
        b'data: {"choices":[{"delta":{"reasoning_content":"why"}}]}\n'
        b'data: {"choices":[{"delta":{"content":"one"}}],"usage":{"total_tokens":1}}\n'
        b'data: {"choices":[{"delta":{"content":"two"}}]}\n'
        b'data: {"usage":{"total_tokens":3}}\n'
        b'data: {"usage":{}}\n'
        b'data: [DONE]\n'
        b'data: {"choices":[{"delta":{"content":"late"}}]}\n'
    )
    events = []
    logged = []
    adapter = adapters.LLMAdapter(lambda stage, text, **data: events.append((stage, text, data)))
    monkeypatch.setattr(adapter, "_open_inference", lambda payload: io.BytesIO(stream))
    monkeypatch.setattr(adapter, "_log_first_delta", logged.append)

    result = adapter._send({"stream": True}, call_no=7)

    assert result == {"choices": [{"text": "onetwo"}], "usage": {"total_tokens": 3},
                      "thinking": "why", "thinking_tokens": 1}
    assert events == [("token", "one", {"call": 7}), ("token", "two", {"call": 7})]
    assert logged == [{"reasoning_content": "why"}]


@pytest.mark.parametrize("stream, expected, thinking_tokens", [
    (b'data: {"choices":[{"delta":{"reasoning_content":"one"}}]}\n'
     b'data: {"choices":[{"delta":{"reasoning_content":"two"}}]}\n', "onetwo", 2),
    (b'data: [DONE]\n', "", 0),
])
def test_stream_with_no_content_uses_available_reasoning(monkeypatch, capsys, stream, expected, thinking_tokens):
    adapter = adapters.LLMAdapter()
    monkeypatch.setattr(adapter, "_open_inference", lambda payload: io.BytesIO(stream))

    assert adapter._send({"stream": True}) == {"choices": [{"text": expected}], "usage": {},
                                               "thinking": expected, "thinking_tokens": thinking_tokens}
    assert ("reasoning-only response" in capsys.readouterr().out) == bool(expected)


def test_the_fifth_failed_attempt_raises_after_four_delays(monkeypatch):
    adapter = adapters.LLMAdapter()
    sent = []
    delays = []

    def unavailable(payload):
        sent.append(payload)
        raise OSError("connection refused")

    monkeypatch.setattr(adapter, "_open_inference", unavailable)
    monkeypatch.setattr(adapters.time, "sleep", delays.append)

    with pytest.raises(OSError, match="connection refused"):
        adapter._send({"stream": True})
    assert len(sent) == 5
    assert delays == [2, 4, 6, 8]
