"""The relay between the client and the model for one Phase 0 run.

The client sends each model request to the relay, on a Unix socket. The relay
keeps the request, applies the limit of the run, sends the request on to the
engine or the endpoint, and keeps the reply. It grades the work folder when
each request arrives, so each record shows the state that the request saw.
A work request gets its grade when the same client session sends its next
work request: the client did the actions of the first one by then. A work
request whose reply has no tool call asks for no action, so it gets its grade
when its reply ends. A subagent of the client is a session of its own.

Two kinds of request:
- A work request has tool definitions. Its actions get a grade.
- A side call has none (the client's title call, for example).

The limit of a run comes from the task. The task specification of the 4.0
plan gives the counting rule:
- Calls: the relay admits `limit_calls` requests. Each request that the relay
  sends on is one model call: a side call too, and a request that fails.
- Tokens: the prompt tokens and the generated tokens of all requests, as the
  engine reports them. A request can generate only what is left of
  `limit_tokens`. The relay knows the size of a prompt only from the reply.
  So it holds each reply until the reply is complete. If the request passed
  the limit, the client gets the refusal in place of the reply: the client
  can do no work that the limit does not cover.
After the first request that the limit refuses, the relay refuses each request.
A reply with no token counts also stops the run: the relay cannot know what is left.
So does a count that is no whole number from 0, and a reply that reports more
generated tokens than the relay permitted. The client gets the refusal in
place of each of these replies too, so it does no action of a reply that the
relay could not count.

The relay sends the reply headers of a stream request at once, and then a
comment line every HEARTBEAT_S while the model works. A client stops waiting
for a reply that sends nothing.

A task can name its obligations and the message that brings each one. Then the
grade of a request tests only the obligations of the messages sent so far. The
grade of the run tests the whole task.

The relay sends one request at a time to the model. The client sends its
title call while a work request is in flight. If the two ran together, the
speed of the model would decide which one gets the last tokens of the run.
"""
from __future__ import annotations

import concurrent.futures
import http.client
import json
import socketserver
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler

from grading import FAIL, GRADER_ERROR, PASS

CALL_LIMIT, TOKEN_LIMIT = "call_limit", "token_limit"
USAGE_UNKNOWN, USAGE_OVER_ALLOWANCE = "usage_unknown", "usage_over_allowance"  # the count cannot be trusted
HEARTBEAT_S = 5    # between the comment lines that keep a stream reply open
FINISH_WAIT_S = 10  # how long a broken client's request in flight can hold the row
MODEL_ROUTE = "/v1/chat/completions"  # the only route that the relay serves
# The client names each session here, and a subagent has its own value. The
# header x-opencode-session is the same for a parent and its subagents.
SESSION_HEADER = "x-opencode-session-id"
REFUSAL_TEXT = "The limit of this run is reached. No more work is possible."


class Relay:
    """The requests, the counts and the grades of one run."""

    def __init__(self, upstream_url: str, api_key: str, seed: int,
                 limit_calls: int, limit_tokens: int, grade_workspace, obligations=()):
        self.upstream_url = upstream_url.rstrip("/")
        self.api_key = api_key              # sent to the upstream only; never recorded
        self.seed = seed
        self.limit_calls = limit_calls
        self.limit_tokens = limit_tokens
        self.grade_workspace = grade_workspace  # () -> grading.Grade, on a copy of the work folder
        self.obligations = obligations      # of the task: {"name": ..., "message": N}
        self.message = 1                    # the number of the last message that the client got
        self.one_at_a_time = threading.Lock()  # a request holds it from its arrival to its reply
        self.state = threading.Lock()          # held for each change of the fields below
        self.closed = False      # after finish(): the records do not change
        self.records = []        # one for each request, in the order of arrival
        self.calls = 0           # admitted requests
        self.tokens = 0          # prompt tokens and generated tokens of the completed requests
        self.stop = ""           # one of the four constants above: why the relay admits no more
        self.ungraded = {}       # session -> its last work request, until its actions are graded
        self.grader_errors = 0

    def admit(self, path: str, headers: dict, body: dict) -> dict:
        """The record of a new request. It has "refused" when the limit of the run
        does not admit the request, and "allowance" (generated tokens) when it does."""
        with self.state:
            if self.closed:  # the run ended while this request waited: it is in no record
                return {"refused": "run_ended"}
            return self._admit(path, headers, body)

    def _admit(self, path: str, headers: dict, body: dict) -> dict:
        work = bool(body.get("tools"))
        session = next((v for k, v in headers.items() if k.lower() == SESSION_HEADER), "")
        observed = self.grade_now()
        if work and session in self.ungraded:
            # A session sends its next work request after the actions of the
            # one before. So the work folder now shows what that request did.
            self.ungraded.pop(session)["grade"] = observed
        record = {"request": len(self.records) + 1, "kind": "work" if work else "side",
                  "session": session, "observed": observed,
                  "path": path, "headers": headers, "body": body}
        self.records.append(record)
        left = self.limit_tokens - self.tokens
        self.stop = self.stop or self.limit_reached()
        if self.stop:
            record["refused"] = self.stop
            return record
        self.calls += 1
        record["call"] = self.calls
        if work:
            self.ungraded[session] = record
        asked = whole_count(body.get("max_completion_tokens")) or whole_count(body.get("max_tokens")) or left
        record["allowance"] = min(asked, left)
        return record

    def limit_reached(self) -> str:
        """Which limit refuses a new request, or "" if none does."""
        if self.calls >= self.limit_calls:
            return CALL_LIMIT
        return TOKEN_LIMIT if self.tokens >= self.limit_tokens else ""

    def complete(self, record: dict, status: int, reply: str, elapsed_s: float) -> bool:
        """Keep the reply of an admitted request, and count its tokens. Give
        False if the client must not get the reply: the request passed the token
        limit, its count is not known or not valid, or it is an error reply."""
        usage, finish, tool_calls = read_reply(reply)
        generated = whole_count(usage.get("completion_tokens"))
        prompt = whole_count(usage.get("prompt_tokens"))
        with self.state:
            if self.closed:
                return True
            # No count: an error reply, a model that does not count, or a count that is not valid.
            unknown = generated is None or prompt is None
            over = not unknown and generated > record["allowance"]  # the model did not obey the output limit
            self.tokens += (prompt or 0) + (generated or 0)
            passed = self.tokens > self.limit_tokens
            self.stop = self.stop or stop_after_reply(unknown, over, passed)
            withheld = unknown or over or passed or status != 200  # the client gets only a counted reply of the model
            record.update(status=status, reply=reply, finish_reason=finish,
                          prompt_tokens=prompt, completion_tokens=generated,
                          elapsed_s=round(elapsed_s, 3), withheld=withheld)
            if (withheld or not tool_calls) and self.ungraded.get(record["session"]) is record:
                # The client gets no action to do, so the work of this request ends here.
                del self.ungraded[record["session"]]
                record["grade"] = self.grade_now()
            return not withheld

    def finish(self, client_broke: bool) -> dict:
        """Close the records and give the grade of the final work folder. Call it
        after the client ended. A client can end while a request is in flight (a
        title call, for example). finish() waits for that reply, so its tokens
        count. If the client broke, finish() waits FINISH_WAIT_S only, and then
        marks the request "unfinished"."""
        waited = self.one_at_a_time.acquire(timeout=FINISH_WAIT_S if client_broke else -1)
        with self.state:
            self.closed = True
            for record in self.records:
                if "refused" not in record and "status" not in record:
                    record["unfinished"] = True
            final = self.grade_workspace()
            self.grader_errors += final.outcome == GRADER_ERROR
            for record in self.ungraded.values():
                record["grade"] = self.label(final)
            final = self.label(final, whole_task=True)
        if waited:
            self.one_at_a_time.release()  # a request that waited now gets "run_ended"
        return final

    def grade_now(self) -> dict:
        """The grade of the work folder now, for a request."""
        grade = self.grade_workspace()
        self.grader_errors += grade.outcome == GRADER_ERROR
        return self.label(grade)

    def label(self, grade, whole_task: bool = False) -> dict:
        """A grade for the records. The check prints `<name>: met` for each
        obligation that the work folder meets. The grade of a request is a pass
        when no obligation of the messages sent so far is unmet, also if an
        obligation of a later message makes the check fail."""
        outcome, reason = grade.outcome, grade.reason
        later = [o for o in self.obligations if o["message"] > self.message]
        if outcome == FAIL and later and not whole_task:
            met = {line.strip() for line in grade.output.splitlines()}
            unmet = [o["name"] for o in self.obligations
                     if o["message"] <= self.message and f"{o['name']}: met" not in met]
            if unmet:
                reason = f"not met: {unmet[0]}"
            else:
                outcome, reason = PASS, f"each obligation of messages 1 to {self.message} is met"
        return {"outcome": outcome, "reason": reason, "output": grade.output}

    def upstream_request(self, record: dict) -> urllib.request.Request:
        """The client's request for the upstream, with the seed of the run, the
        token allowance and the key. The record keeps the body as the client sent it."""
        body = dict(record["body"], seed=self.seed)
        limit_key = "max_completion_tokens" if "max_completion_tokens" in body else "max_tokens"
        body[limit_key] = record["allowance"]
        if body.get("stream"):
            # The token count of a stream comes only when the request asks for it.
            body["stream_options"] = dict(body.get("stream_options") or {}, include_usage=True)
        # The x- headers name the client session. The key comes from the relay only.
        headers = {k: v for k, v in record["headers"].items() if k.lower().startswith("x-")}
        headers["Content-Type"] = "application/json"
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        # The relay admits only MODEL_ROUTE, so no path of the client reaches the address.
        return urllib.request.Request(self.upstream_url + MODEL_ROUTE,
                                      data=json.dumps(body).encode(), headers=headers)


def stop_after_reply(unknown: bool, over: bool, passed: bool) -> str:
    """Why a counted reply ends the run, or "" if the run continues."""
    if unknown:
        return USAGE_UNKNOWN
    if over:
        return USAGE_OVER_ALLOWANCE
    return TOKEN_LIMIT if passed else ""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would send the key to an address that the command did not name."""

    def redirect_request(self, *args, **kwargs):
        return None


OPEN = urllib.request.build_opener(NoRedirect).open


def whole_count(value):
    """A token count as it was sent, or None if it is no whole number from 0."""
    return value if type(value) is int and value >= 0 else None


def read_reply(reply: str) -> tuple:
    """(usage, finish reason, has a tool call) of a reply: one JSON object, or a
    stream of `data:` lines. A part of a form that is not known gives nothing."""
    usage, finish, tool_calls = {}, "", False
    for part in reply_parts(reply):
        if isinstance(part.get("usage"), dict):
            usage = part["usage"] or usage
        for choice in dicts(part.get("choices")):
            finish = choice.get("finish_reason") or finish
            message = choice.get("delta") or choice.get("message")
            if isinstance(message, dict) and message.get("tool_calls"):
                tool_calls = True
    return usage, finish, tool_calls


def reply_parts(reply: str) -> list:
    """The JSON objects of a reply."""
    lines = [line[5:] for line in reply.splitlines() if line.startswith("data:")] or [reply]
    parts = []
    for line in lines:
        try:
            parts.append(json.loads(line))
        except ValueError:  # "[DONE]", or an error page that is not JSON
            continue
    return dicts(parts)


def dicts(value) -> list:
    """The JSON objects in a list. A model can send null or another value in their place."""
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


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
        pass  # The records of the relay are the log. The server prints no line for each request.

    def do_POST(self):
        relay = self.server.relay
        sent = self.rfile.read(int(self.headers.get("Content-Length", "0")))  # also of a request that gets 404
        if self.path != MODEL_ROUTE:
            self.start_reply("text/plain", 404)
            return
        body = json.loads(sent)
        headers = {k: v for k, v in self.headers.items() if k.lower() != "authorization"}
        with relay.one_at_a_time:
            record = relay.admit(self.path, headers, body)
            stream = bool(body.get("stream"))
            content_type, data = refusal_reply(stream)
            self.start_reply(content_type)  # at once: the client waits a limited time for the headers
            if "refused" not in record:
                started = time.monotonic()
                try:
                    status, reply = self.held_reply(relay.upstream_request(record), stream)
                except (OSError, http.client.HTTPException) as e:
                    # The count of this reply is lost, so complete() stops the run.
                    status, reply = 502, f"the upstream gave no full reply: {e}".encode()
                if relay.complete(record, status, reply.decode(errors="replace"), time.monotonic() - started):
                    data = reply
            self.to_client(data)

    def held_reply(self, request, stream: bool) -> tuple:
        """(status, body) of the upstream's reply, when it is complete. Until
        then, a stream client gets a comment line every HEARTBEAT_S.
        shortcut: a client that asks for no stream gets no byte while the model generates, upgrade if a client needs it."""
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            reply = pool.submit(self.full_reply, request)
            while True:
                try:
                    return reply.result(timeout=HEARTBEAT_S)
                except concurrent.futures.TimeoutError:
                    if stream:
                        self.to_client(b": the model works\n\n")

    @staticmethod
    def full_reply(request) -> tuple:
        try:
            answer = OPEN(request)  # no time limit: a run has none
        except urllib.error.HTTPError as e:
            answer = e  # an error reply has no token count, so complete() stops the run
        with answer:
            return answer.status, answer.read()

    def start_reply(self, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Connection", "close")
        try:
            self.end_headers()
        except OSError:
            pass  # see to_client()

    def to_client(self, data: bytes) -> None:
        """The client can go away before its reply. The tokens of that reply
        count: the relay read the full reply of the model before."""
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except OSError:
            pass  # The client went away. The record of the request is complete without it.


class RelayServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """The relay on a Unix socket: a client container with no network reaches
    only this socket."""
    daemon_threads = True

    def __init__(self, socket_path: str, relay: Relay):
        self.relay = relay
        super().__init__(socket_path, Handler)
