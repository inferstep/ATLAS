"""The relay between the client and the model for one Phase 0 run.

The client sends each model request to the relay, on a Unix socket. The relay
keeps the request, applies the limit of the run, sends the request on to the
engine or the endpoint, and keeps the reply. It grades the work folder after
each work request, so each request gets the label "successful now: yes or no".

Two kinds of request:
- A work request has tool definitions. It is one turn of the run.
- A side call has none (the client's title call, for example). It is no turn.

The limit of a run:
- Turns: the relay admits `max_turns` work requests.
- Tokens: the generated tokens of all requests, side calls too, as the engine
  reports them. A request can generate only what is left of `max_tokens`.
After the first request that the limit refuses, the relay refuses each request.

The relay sends one request at a time to the model. The client sends its
title call while a work request is in flight. If the two ran together, the
speed of the model would decide which one gets the last tokens of the run.
"""
from __future__ import annotations

import json
import socketserver
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler

from grading import GRADER_ERROR

TURN_LIMIT, TOKEN_LIMIT = "turn_limit", "token_limit"
REFUSAL_TEXT = "The limit of this run is reached. No more work is possible."


class Relay:
    """The requests, the counts and the grades of one run."""

    def __init__(self, upstream_url: str, api_key: str, seed: int,
                 max_turns: int, max_tokens: int, grade_workspace):
        self.upstream_url = upstream_url.rstrip("/")
        self.api_key = api_key              # sent to the upstream only; never recorded
        self.seed = seed
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        self.grade_workspace = grade_workspace  # () -> grading.Grade, on a copy of the work folder
        self.one_at_a_time = threading.Lock()  # a request holds it from its arrival to its reply
        self.records = []        # one for each request, in the order of arrival
        self.turns = 0           # admitted work requests
        self.tokens = 0          # generated tokens of the completed requests
        self.stop = ""           # TURN_LIMIT or TOKEN_LIMIT, after the first refusal
        self.ungraded = None     # the last work request, until its actions are graded
        self.grader_errors = 0
        self.last_grade = None

    def admit(self, path: str, headers: dict, body: dict) -> dict:
        """The record of a new request. It has "refused" when the limit of the run
        does not admit the request, and "allowance" (generated tokens) when it does."""
        work = bool(body.get("tools"))
        if work:
            # The client sends the next work request after the actions of the
            # one before. So the work folder now shows what that request did.
            self.grade_ungraded()
        record = {"request": len(self.records) + 1, "kind": "work" if work else "side",
                  "turn": self.turns, "path": path, "headers": headers, "body": body}
        self.records.append(record)
        left = self.max_tokens - self.tokens
        if not self.stop and work and self.turns >= self.max_turns:
            self.stop = TURN_LIMIT
        if not self.stop and left <= 0:
            self.stop = TOKEN_LIMIT
        if self.stop:
            record["refused"] = self.stop
            return record
        if work:
            self.turns += 1
            record["turn"] = self.turns
            self.ungraded = record
        asked = body.get("max_completion_tokens") or body.get("max_tokens") or left
        record["allowance"] = min(asked, left)
        return record

    def complete(self, record: dict, status: int, reply: str, elapsed_s: float) -> None:
        """Keep the reply of an admitted request, and count its tokens."""
        usage, finish = read_reply(reply)
        self.tokens += usage.get("completion_tokens") or 0
        record.update(status=status, reply=reply, finish_reason=finish,
                      prompt_tokens=usage.get("prompt_tokens"),
                      completion_tokens=usage.get("completion_tokens"),
                      elapsed_s=round(elapsed_s, 3))

    def finish(self):
        """The grade of the final work folder. Call it after the client ended."""
        with self.one_at_a_time:
            self.grade_ungraded()
            if self.last_grade is None:  # the client sent no work request
                self.last_grade = self.grade_workspace()
                self.grader_errors += self.last_grade.outcome == GRADER_ERROR
            return self.last_grade

    def grade_ungraded(self) -> None:
        if self.ungraded is None:
            return
        self.last_grade = self.grade_workspace()
        self.grader_errors += self.last_grade.outcome == GRADER_ERROR
        self.ungraded["grade"] = {"outcome": self.last_grade.outcome,
                                  "reason": self.last_grade.reason,
                                  "output": self.last_grade.output}
        self.ungraded = None

    def upstream_request(self, record: dict) -> urllib.request.Request:
        """The client's request for the upstream, with the seed of the run, the
        token allowance and the key. The record keeps the body as the client sent it."""
        body = dict(record["body"], seed=self.seed)
        limit_key = "max_completion_tokens" if "max_completion_tokens" in body else "max_tokens"
        body[limit_key] = record["allowance"]
        if body.get("stream"):
            # The token count of a stream comes only when the request asks for it.
            body["stream_options"] = dict(body.get("stream_options") or {}, include_usage=True)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return urllib.request.Request(self.upstream_url + record["path"],
                                      data=json.dumps(body).encode(), headers=headers)


def read_reply(reply: str) -> tuple:
    """(usage, finish reason) of a reply: one JSON object, or a stream of `data:` lines."""
    usage, finish = {}, ""
    lines = [line[5:] for line in reply.splitlines() if line.startswith("data:")] or [reply]
    for line in lines:
        try:
            part = json.loads(line)
        except ValueError:  # "[DONE]", or an error page that is not JSON
            continue
        if not isinstance(part, dict):
            continue
        usage = part.get("usage") or usage
        for choice in part.get("choices") or []:
            finish = choice.get("finish_reason") or finish
    return usage, finish


def refusal_reply(stream: bool) -> tuple:
    """(content type, body) of the reply to a refused request: a short final
    text with no tool call, so that the client ends its turn."""
    message = {"role": "assistant", "content": REFUSAL_TEXT}
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    if not stream:
        body = {"object": "chat.completion", "usage": usage,
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}
        return "application/json", json.dumps(body).encode()
    chunks = [{"choices": [{"index": 0, "delta": message, "finish_reason": None}]},
              {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
              {"choices": [], "usage": usage}]
    text = "".join(f"data: {json.dumps(dict(c, object='chat.completion.chunk'))}\n\n" for c in chunks)
    return "text/event-stream", (text + "data: [DONE]\n\n").encode()


class Handler(BaseHTTPRequestHandler):
    """One request of the client. The server holds the Relay of the run."""

    def log_message(self, format, *args):
        pass

    def do_POST(self):
        relay = self.server.relay
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        headers = {k: v for k, v in self.headers.items() if k.lower() != "authorization"}
        with relay.one_at_a_time:
            record = relay.admit(self.path, headers, body)
            if "refused" in record:
                content_type, reply = refusal_reply(bool(body.get("stream")))
                self.start_reply(200, content_type)
                self.wfile.write(reply)
                return
            started = time.monotonic()
            status, reply = self.forward(relay.upstream_request(record))
            relay.complete(record, status, reply, time.monotonic() - started)

    def forward(self, request) -> tuple:
        """Send the upstream's reply to the client while it arrives. Give (status, text)."""
        try:
            answer = urllib.request.urlopen(request)  # no time limit: a run has none
        except urllib.error.HTTPError as e:
            answer = e  # the client gets the error of the upstream as it is
        except OSError as e:
            self.start_reply(502, "text/plain")
            self.wfile.write(b"the relay cannot reach the model\n")
            return 502, f"the upstream cannot be reached: {e}"
        collected = b""
        with answer:
            self.start_reply(answer.status, answer.headers.get("Content-Type", "application/json"))
            while piece := answer.read1(65536):
                collected += piece
                try:
                    self.wfile.write(piece)
                    self.wfile.flush()
                except OSError:
                    pass  # the client went away; the record still gets the full reply
        return answer.status, collected.decode(errors="replace")

    def start_reply(self, status: int, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Connection", "close")
        self.end_headers()


class RelayServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """The relay on a Unix socket: a client container with no network reaches
    only this socket."""
    daemon_threads = True

    def __init__(self, socket_path: str, relay: Relay):
        self.relay = relay
        super().__init__(socket_path, Handler)
