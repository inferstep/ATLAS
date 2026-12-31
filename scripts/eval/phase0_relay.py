"""The relay between the client and the model for one Phase 0 run.

The client sends each model request to the relay, on a Unix socket. The relay
keeps the request, applies the limit of the run, sends the request on to the
engine or the endpoint, and keeps the reply. When a request of the client
arrives, the relay puts it in its line and copies the work folder at once.
Then it runs the check on the copy, which is slow, with no lock held. So each
record shows the state that the request saw, also when two requests arrive together.
The check can reuse the grade of an equal copy (grading.RunChecks), and the record tells it.
A work request gets its grade when the same client session sends its next
work request: the client did the actions of the first one by then. A work
request whose reply has no tool call asks for no action, so it gets its grade
when its reply ends. A subagent of the client is a session of its own.

Three kinds of request:
- A work request of the client has tool definitions. Its actions get a grade.
- A side call of the client has none (the client's title call, for example).
- An engine call comes from the endpoint of arm B or C, at the engine door.

The caller gives the limits of a run. The task specification of the 4.0
plan gives the counting rule: the limit counts the model calls, which are the
calls that an arm makes to the engine.
- Arm A: each request of the client that the relay sends on is one model call:
  a side call too, and a request that fails.
- Arm B or C: the endpoint decides how many calls one request of the client
  needs. So the endpoint must send its calls to the engine door (EngineDoor),
  and the relay counts there. A request of the client is no model call. A
  reply of the endpoint to a request that made no call at the engine door
  stops the run: the endpoint does not use the door, so the relay cannot count.
- Calls: the relay admits `limit_calls` model calls.
- Tokens: the total of each model call, as the engine reports it. With
  `generated_only`, only its generated tokens count. A call can
  generate only what is left of `limit_tokens`. A call that names no output
  limit gets the output limit of the command (`output_tokens`), or what is
  left if that is less. The relay knows the size of a
  prompt only from the reply. So it holds each reply until the reply is
  complete. If the call passed the limit, the sender gets the refusal in place
  of the reply: the client can do no work that the limit does not cover.
After the first request that the limit refuses, the relay refuses each request.
A reply with no valid token count also stops the run: the relay cannot know
what is left. The count is valid when the prompt count, the generated count
and the total are whole numbers from 0, and the total is the sum of the two
others. A reply that reports more generated tokens than the relay permitted
stops the run too. The sender gets the refusal in place of each of these
replies, so the client does no action of a reply that the relay could not count.

One error reply does not stop the run: a context refusal. The engine sends it
for a request that is too long for its context (is_context_refusal). It counts
as one model call with no tokens, and the sender gets the error of the engine.

The relay sends the reply headers of a stream request of the client at once, and
then a comment line every HEARTBEAT_S, while the check runs, while the request
waits for its turn and while the model works. A client stops waiting for a reply
that sends nothing. The status is then 200 already, so a context refusal is an
error event in the stream. Each other request gets its headers with the
complete reply, so a context refusal keeps its status 400. The endpoint needs
that: it recognizes an error of the engine by the status.

A task can name its obligations and the message that brings each one. Then the
grade of a request tests only the obligations of the messages sent so far. The
grade of the run tests the whole task.

Each door sends one request at a time, in the order of arrival. The client
sends its title call while a work request is in flight. If the two ran
together, the speed of the model would decide which one gets the last tokens
of the run.
"""
from __future__ import annotations

import concurrent.futures
import http.client
import json
import re
import socket
import socketserver
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from grading import FAIL, GRADER_ERROR, PASS, Grade, GraderState

CALL_LIMIT, TOKEN_LIMIT = "call_limit", "token_limit"
USAGE_UNKNOWN, USAGE_OVER_ALLOWANCE = "usage_unknown", "usage_over_allowance"  # the count cannot be trusted
UNCOUNTED_REPLY = "uncounted_reply"  # arm B or C: the endpoint answered with no call at the engine door
NOT_COUNTED = (USAGE_UNKNOWN, USAGE_OVER_ALLOWANCE, UNCOUNTED_REPLY)
CONTEXT_REFUSAL = "exceed_context_size_error"  # the error type of the engine for a request that is too long
ENGINE_CALL = "engine_call"  # the kind of a request that came from the endpoint
HEARTBEAT_S = 5    # between the comment lines that keep a stream reply open
FINISH_WAIT_S = 10  # how long a broken client's request in flight can hold the row
MODEL_ROUTE = "/v1/chat/completions"  # the only route that calls the model, and the only route of the client
HEALTH_ROUTE = "/health"  # GET: the endpoint asks for it before each stream
TOKENIZE_ROUTE = "/tokenize"  # POST: masking uses this route and the next one
TEMPLATE_ROUTE = "/apply-template"
PROPS_ROUTE = "/props"  # GET: masking reads the slot size of the engine there
ENGINE_WAIT_S = 60  # how long the engine can take to answer one of these routes
JSON_TYPE, TEXT_TYPE = "application/json", "text/plain"  # values of the header Content-Type
# The client names each session here, and a subagent has its own value. The
# header x-opencode-session is the same for a parent and its subagents.
SESSION_HEADER = "x-opencode-session-id"
REFUSAL_TEXT = "The limit of this run is reached. No more work is possible."


class Relay:
    """The requests, the counts and the grades of one run."""

    def __init__(self, upstream_url: str, api_key: str, seed: int, limit_calls: int, limit_tokens: int,
                 output_tokens: int, copy_workspace, obligations=(), engine_url: str = "",
                 generated_only: bool = False):
        self.upstream_url = upstream_url.rstrip("/")  # where the requests of the client go
        self.engine_url = engine_url.rstrip("/")      # arm B or C: where the calls of the endpoint go
        self.api_key = api_key              # sent to the upstream only; never recorded
        self.seed = seed
        self.limit_calls = limit_calls
        self.limit_tokens = limit_tokens
        self.generated_only = generated_only  # the token limit does not count the prompt tokens
        self.output_tokens = output_tokens  # the output limit of a model call that names none
        # () -> (() -> grading.Grade): copies the work folder now. The function that it gives checks the copy.
        self.copy_workspace = copy_workspace
        self.obligations = obligations      # of the task: {"name": ..., "message": N}
        self.message = 1                    # the number of the last message that the client got
        self.turn = threading.Condition()   # held for each change of the two lines
        self.client_line = []    # the requests of the client with no reply yet; the first one has the turn
        self.engine_line = []    # the same for the calls of the endpoint
        self.state = threading.Lock()  # held for each change of the fields below
        self.closed = False      # after finish(): the records do not change
        self.records = []        # one for each request, in the order of arrival
        self.calls = 0           # admitted model calls
        self.tokens = 0          # prompt tokens and generated tokens of the completed model calls
        self.budget_tokens = 0   # the part of `tokens` that counts for `limit_tokens`
        self.stop = ""           # one of the constants above: why the relay admits no more
        self.unchecked = {}      # request number -> the check of the copy that arrive() made
        self.ungraded = {}       # session -> its last work request, until its actions are graded
        self.in_flight = []      # the connections to the upstream that wait for a reply
        self.grader_errors = 0

    def arrive(self, path: str, headers: dict, body: dict, from_endpoint: bool) -> dict:
        """The record of a new request, in the line of its door. For a request of
        the client, the relay copies the work folder now: the folder can change
        while the request waits. observe() checks the copy."""
        with self.state:
            if self.closed:  # the run ended: the request is in no record
                return {"refused": "run_ended"}
            kind = ENGINE_CALL if from_endpoint else "work" if body.get("tools") else "side"
            record = {"request": len(self.records) + 1, "kind": kind}
            if not from_endpoint:
                record["session"] = next((v for k, v in headers.items() if k.lower() == SESSION_HEADER), "")
                self.unchecked[record["request"]] = self.copy_workspace()
            record.update(path=path, headers=headers, body=body)
            self.records.append(record)
            with self.turn:
                self.line_of(record).append(record)
            return record

    def observe(self, record: dict) -> None:
        """Check the copy that arrive() made, and keep the result as "observed".
        The check is slow, so no lock is held while it runs."""
        check = self.unchecked.pop(record["request"], None)
        if check is None:  # a call of the endpoint: it has no session and no grade
            return
        grade = check()
        with self.state:
            if self.closed:
                return
            record["observed"] = self.keep(grade)
            if record["kind"] == "work" and record["session"] in self.ungraded:
                # A session sends its next work request after the actions of the
                # one before. So the copy shows what that request did.
                self.ungraded.pop(record["session"])["grade"] = record["observed"]

    def line_of(self, record: dict) -> list:
        return self.engine_line if record["kind"] == ENGINE_CALL else self.client_line

    def has_turn(self, record: dict, wait_s: float) -> bool:
        """Wait at most `wait_s` until the request is the first of its line, or the run ended."""
        with self.turn:
            return self.turn.wait_for(lambda: self.closed or self.line_of(record)[0] is record, wait_s)

    def end_turn(self, record: dict) -> None:
        with self.turn:
            self.line_of(record).remove(record)
            self.turn.notify_all()

    def wait_until_idle(self, wait_s=None) -> bool:
        """Wait until no request waits or is in flight. So the tokens of each reply count before the next step."""
        with self.turn:
            return self.turn.wait_for(lambda: not self.client_line and not self.engine_line, wait_s)

    def admit(self, record: dict) -> bool:
        """At the turn of a request: True if the relay sends it on. If the limit
        of the run does not admit it, the record gets "refused". A model call
        gets its number ("call") and its "allowance" of generated tokens."""
        with self.state:
            if self.closed:  # finish() marked it "unfinished": it got no reply
                return False
            model_call = record["kind"] == ENGINE_CALL or not self.engine_url
            # Also for a client request in arm B or C: the endpoint can make no call for it at a limit.
            self.stop = self.stop or self.limit_reached()
            if self.stop:
                record["refused"] = self.stop
                return False
            if record["kind"] == "work":
                self.ungraded[record["session"]] = record
            if model_call:
                self.calls += 1
                record["call"] = self.calls
                left = self.limit_tokens - self.budget_tokens
                body = record["body"]
                asked = (whole_count(body.get("max_completion_tokens")) or whole_count(body.get("max_tokens"))
                         or self.output_tokens)
                record["allowance"] = min(asked, left)
            else:  # arm B or C: complete() tests that the endpoint made a call for this request
                record["calls_before"] = self.calls
            return True

    def limit_reached(self) -> str:
        """Which limit refuses a new model call, or "" if none does."""
        if self.calls >= self.limit_calls:
            return CALL_LIMIT
        return TOKEN_LIMIT if self.budget_tokens >= self.limit_tokens else ""

    def complete(self, record: dict, status: int, reply: str, elapsed_s: float, request_id: str = "") -> bool:
        """Keep the reply of an admitted request, and count the tokens of a model
        call. Give False if the sender must not get the reply: the run stopped
        (a call passed the token limit, or the relay could not count), the run
        ended before the reply, or it is an error reply that is no context refusal."""
        usage, finish, tool_calls = read_reply(reply)
        context_refused = is_context_refusal(status, reply)
        answered = status == 200 or context_refused
        with self.state:
            if self.closed:  # close() marked the request "unfinished": no sender acts on a late reply
                return False
            record["context_refused"] = context_refused
            if "call" in record:
                self.count(record, usage)
            elif answered and self.calls == record.get("calls_before"):
                record["uncounted"] = True  # the endpoint made its model calls at another address
                self.stop = self.stop or UNCOUNTED_REPLY
            # The sender gets only a reply that the relay counted, of a run inside its token limit.
            # A refused call stops the run too, but what the endpoint made before it is inside the limits.
            withheld = (not answered or self.budget_tokens > self.limit_tokens or self.stop in NOT_COUNTED
                        or bool(record.get("uncounted")))
            record.update(status=status, reply=reply, finish_reason=finish,
                          elapsed_s=round(elapsed_s, 3), withheld=withheld)
            if request_id:  # the endpoint names the request by this value in its log
                record["request_id"] = request_id
            # With no action for the client to do, the work of this request ends here.
            ends_work = (withheld or not tool_calls) and self.ungraded.get(record.get("session")) is record
            check = self.copy_workspace() if ends_work else None
        if check:
            grade = check()  # slow: no lock is held
            with self.state:
                # After close(), finish() gives the grade of the final work folder.
                # A request of the same session that arrived during the check gave the grade first.
                if not self.closed and self.ungraded.get(record["session"]) is record:
                    del self.ungraded[record["session"]]
                    record["grade"] = self.keep(grade)
        return not withheld

    def count(self, record: dict, usage: dict) -> None:
        """Add the tokens of a model call to the run. The task specification
        counts the total that the call reports. With `generated_only`, only the
        generated tokens count for the limit. The relay trusts a total only
        if it is the sum of the two other counts of the same reply. A context refusal
        reports no count: the engine generated nothing, so its counts are 0."""
        if record["context_refused"]:
            usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        prompt, generated, total = (whole_count(usage.get(name))
                                    for name in ("prompt_tokens", "completion_tokens", "total_tokens"))
        valid = None not in (prompt, generated, total) and total == prompt + generated
        over = valid and generated > record["allowance"]  # the model did not obey the output limit
        self.tokens += (prompt or 0) + (generated or 0)
        self.budget_tokens += (generated or 0) if self.generated_only else (prompt or 0) + (generated or 0)
        self.stop = self.stop or stop_after_reply(not valid, over, self.budget_tokens > self.limit_tokens)
        record.update(prompt_tokens=prompt, completion_tokens=generated, total_tokens=total, usage_valid=valid)

    def close(self, client_broke: bool) -> None:
        """End the run: the records get no more replies. Call it after the client
        ended, while the doors are open. A client can end while a request is in
        flight (a title call, for example). close() waits for that reply, so its
        tokens count. If the client broke, close() waits FINISH_WAIT_S only. Then
        it marks each request with no reply "unfinished" and cuts its connection
        to the upstream, so that the engine does not work for a run that ended."""
        self.wait_until_idle(FINISH_WAIT_S if client_broke else None)
        with self.state:
            self.closed = True
            for record in self.records:
                if "refused" not in record and "status" not in record:
                    record["unfinished"] = True
            for connection in self.in_flight:
                try:
                    if connection.sock is not None:  # None: the connection closed itself after an error
                        connection.sock.shutdown(socket.SHUT_RDWR)  # the read of send_upstream() ends with an error
                except OSError:
                    pass  # the upstream closed it first
        with self.turn:
            self.turn.notify_all()  # a request that still waits now gets the refusal

    def finish(self, client_broke: bool) -> dict:
        """The grade of the final work folder. It closes the run first, if close() did not."""
        if not self.closed:
            self.close(client_broke)
        final = self.copy_workspace()()
        with self.state:
            self.grader_errors += final.outcome == GRADER_ERROR
            for record in self.ungraded.values():
                record["grade"] = self.label(final)
            for record in self.records:
                if record["kind"] != ENGINE_CALL and "observed" not in record:
                    # The check did not break: the run closed first. So it is not a grader error.
                    record["observed"] = self.label(Grade(GRADER_ERROR, "run closed before the arrival check returned"))
                record["grader_state"] = record.get("grade", {}).get("grader_state", GraderState.UNCHECKED)
            return self.label(final, whole_task=True)

    def keep(self, grade) -> dict:
        """The grade of a request for its record. A broken check has its own count."""
        self.grader_errors += grade.outcome == GRADER_ERROR
        return self.label(grade)

    def label(self, grade, whole_task: bool = False) -> dict:
        """A grade for the records. "check" is the verdict of the whole check.
        "outcome" is the progress: the check prints `<name>: met` for each
        obligation that the work folder meets, and the outcome of a request is
        a pass when no obligation of the messages sent so far is unmet, also if
        an obligation of a later message makes the check fail."""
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
        return {"outcome": outcome, "reason": reason, "check": grade.outcome,
                "grader_state": grade.grader_state, "output": grade.output, "reused": grade.reused}

    def upstream_request(self, record: dict) -> tuple:
        """(URL, headers, body) of the request for the upstream. A model call gets the seed of the run
        and its token allowance. The record keeps the body as the sender sent it."""
        body = record["body"]
        if "call" in record:
            body = dict(body, seed=self.seed)
            limit_key = "max_completion_tokens" if "max_completion_tokens" in body else "max_tokens"
            body[limit_key] = record["allowance"]
            if body.get("stream"):
                # The token count of a stream comes only when the request asks for it.
                body["stream_options"] = dict(body.get("stream_options") or {}, include_usage=True)
        # The x- headers name the client session. The endpoint recognizes the client version by its User-Agent,
        # and without it the candidate step does not run. The key comes from the relay only.
        headers = {k: v for k, v in record["headers"].items() if k.lower().startswith("x-") or k.lower() == "user-agent"}
        headers["Content-Type"] = JSON_TYPE
        to_engine = record["kind"] == ENGINE_CALL
        # shortcut: in arm B or C the key is the endpoint's, so the engine gets none; add an engine key if it needs one.
        if self.api_key and not to_engine:
            headers["Authorization"] = f"Bearer {self.api_key}"
        # The relay admits only MODEL_ROUTE, so no path of the sender reaches the address.
        return (self.engine_url if to_engine else self.upstream_url) + MODEL_ROUTE, headers, json.dumps(body).encode()

    def send_upstream(self, record: dict) -> tuple:
        """(status, body, X-Request-ID or "") of the upstream's full reply to an admitted request.
        There is no time limit: a run has none. The connection is in
        `in_flight` meanwhile, so that close() can cut it. http.client follows
        no redirect: a redirect would send the key to an address that the command did not name."""
        url, headers, body = self.upstream_request(record)
        address = urllib.parse.urlsplit(url)
        secure = address.scheme == "https"
        connection = (http.client.HTTPSConnection if secure else http.client.HTTPConnection)(address.netloc)
        connection.connect()
        with self.state:
            self.in_flight.append(connection)
        try:
            if self.closed:
                raise OSError("the run ended before the request")
            connection.request("POST", address.path, body, headers)
            answer = connection.getresponse()
            # An error reply has no token count, so complete() stops the run if it is no context refusal.
            return answer.status, answer.read(), answer.getheader("X-Request-ID", "")
        finally:
            with self.state:
                self.in_flight.remove(connection)
            connection.close()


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


def is_context_refusal(status: int, reply: str) -> bool:
    """True if the engine refused the request because it is too long for the context."""
    if status != 400:
        return False
    try:
        body = json.loads(reply)
    except ValueError:
        return False
    error = body.get("error") if isinstance(body, dict) else None
    return isinstance(error, dict) and error.get("type") == CONTEXT_REFUSAL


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


def reply_text(reply: str) -> str:
    """The text of a reply for the user, without the completion note that the endpoint adds at its end
    (docs/reports/4.0/evidence-chain.md)."""
    text = ""
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            message = choice.get("delta") or choice.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                text += message["content"]
    return re.sub(r"(?:^|\n\n)ATLAS note: changed files: [^\n]*\Z", "", text)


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


def gpu_seconds(records: list) -> float:
    """The seconds in which the engine worked on the model calls of a run. Only a model call has a
    "call" number, so a client request that contains model calls does not count again.
    A door sends one model call at a time, so these times do not overlap."""
    return round(sum(r.get("elapsed_s", 0) for r in records if "call" in r), 3)


def refusal_reply(stream: bool) -> tuple:
    """(content type, body) of the reply to a refused request: a short final
    text with no tool call, so that the client ends its turn."""
    message = {"role": "assistant", "content": REFUSAL_TEXT}
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    if not stream:
        body = {"object": "chat.completion", "usage": usage,
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}
        return JSON_TYPE, json.dumps(body).encode()
    chunks = [{"choices": [{"index": 0, "delta": message, "finish_reason": None}]},
              {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
              {"choices": [], "usage": usage}]
    text = "".join(f"data: {json.dumps(dict(c, object='chat.completion.chunk'))}\n\n" for c in chunks)
    return "text/event-stream", (text + "data: [DONE]\n\n").encode()


class Handler(BaseHTTPRequestHandler):
    """One request at a door of the relay. The server holds the Relay of the run."""

    def log_message(self, format, *args):
        pass  # The records of the relay are the log. The server prints no line for each request.

    def do_POST(self):
        relay = self.server.relay
        sent = self.rfile.read(int(self.headers.get("Content-Length", "0")))  # also of a request that gets 404
        if self.path != MODEL_ROUTE:
            self.start_reply(TEXT_TYPE, 404)
            return
        body = json.loads(sent)
        headers = {k: v for k, v in self.headers.items() if k.lower() != "authorization"}
        stream = bool(body.get("stream"))
        content_type, data = refusal_reply(stream)
        # At once, because the client waits a limited time for the headers. The endpoint has no such
        # limit, and it needs the status of the complete reply.
        early = stream and not self.server.from_endpoint
        if early:
            self.start_reply(content_type)
        record = relay.arrive(self.path, headers, body, self.server.from_endpoint)
        if "refused" in record:  # the run ended
            self.end_reply(content_type, data, early)
            return
        try:
            self.kept_open(lambda: relay.observe(record), early)
            while not relay.has_turn(record, HEARTBEAT_S):
                self.keep_open(early)
            reply = self.counted_reply(record, early) if relay.admit(record) else b""
            if not reply:
                self.end_reply(content_type, data, early)
            elif not record.get("context_refused"):
                self.end_reply(content_type, reply, early)
            elif early:  # the status 200 is sent, so the client gets the error as an event
                self.to_client(f"data: {json.dumps(json.loads(record['reply']))}\n\n".encode())
            else:
                self.start_reply(JSON_TYPE, 400)
                self.to_client(reply)
        finally:
            relay.end_turn(record)

    def end_reply(self, content_type: str, data: bytes, early: bool) -> None:
        """Send the body with the status 200. The headers go out now if they did not go out early."""
        if not early:
            self.start_reply(content_type)
        self.to_client(data)

    def counted_reply(self, record: dict, early: bool) -> bytes:
        """The reply of the upstream to an admitted request, or b"" if the sender must not get it."""
        relay = self.server.relay
        started = time.monotonic()
        try:
            status, reply, request_id = self.kept_open(lambda: relay.send_upstream(record), early)
        except (OSError, http.client.HTTPException) as e:  # a time limit of the upstream is an OSError
            # The count of this reply is lost, so complete() stops the run.
            status, reply, request_id = 502, f"the upstream gave no full reply: {e}".encode(), ""
        elapsed_s = time.monotonic() - started
        passed_on = self.kept_open(
            lambda: relay.complete(record, status, reply.decode(errors="replace"), elapsed_s, request_id), early)
        return reply if passed_on else b""

    def kept_open(self, work, early: bool):
        """The result of work(), which can be slow: a check, or the reply of the
        model. Until it ends, a reply with early headers gets a comment line every HEARTBEAT_S.
        shortcut: a client that asks for no stream gets no byte meanwhile, upgrade if a client needs it."""
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            result = pool.submit(work)
            while not concurrent.futures.wait([result], timeout=HEARTBEAT_S).done:
                self.keep_open(early)
            return result.result()  # after the wait: an error of the work is not read as "not ready"

    def start_reply(self, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Connection", "close")
        try:
            self.end_headers()
        except OSError:
            pass  # see to_client()

    def keep_open(self, early: bool) -> None:
        if early:  # a comment line cannot go out before the headers
            self.to_client(b": the model works\n\n")

    def to_client(self, data: bytes) -> None:
        """The client can go away before its reply. The tokens of that reply
        count: the relay read the full reply of the model before."""
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except OSError:
            pass  # The client went away. The record of the request is complete without it.


class RelayServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """The door of the client, on a Unix socket: a client container with no
    network reaches only this socket."""
    daemon_threads = True
    from_endpoint = False

    def __init__(self, socket_path: str, relay: Relay):
        self.relay = relay
        super().__init__(socket_path, Handler)


class EngineDoorHandler(Handler):
    """One request of the endpoint. A request that calls no model goes to the engine with no record and no count."""

    def do_GET(self):
        if self.path == HEALTH_ROUTE:
            self.pass_on("GET", HEALTH_ROUTE)
        elif self.path == PROPS_ROUTE:
            self.pass_on("GET", PROPS_ROUTE)
        else:
            self.start_reply(TEXT_TYPE, 404)

    def do_POST(self):
        if self.path == TOKENIZE_ROUTE:
            self.pass_on("POST", TOKENIZE_ROUTE)
        elif self.path == TEMPLATE_ROUTE:
            self.pass_on("POST", TEMPLATE_ROUTE)
        else:
            super().do_POST()

    def pass_on(self, method: str, route: str) -> None:
        """Give the status and the body of the engine's reply, or 502 if the engine gives no reply."""
        sent = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        address = urllib.parse.urlsplit(self.server.relay.engine_url + route)
        secure = address.scheme == "https"
        connection = (http.client.HTTPSConnection if secure else http.client.HTTPConnection)(
            address.netloc, timeout=ENGINE_WAIT_S)
        try:
            connection.request(method, address.path, sent, {"Content-Type": JSON_TYPE})
            answer = connection.getresponse()
            status, content_type, data = answer.status, answer.getheader("Content-Type", TEXT_TYPE), answer.read()
        except (OSError, http.client.HTTPException) as e:
            status, content_type, data = 502, TEXT_TYPE, f"the engine gave no full reply: {e}".encode()
        finally:
            connection.close()
        self.start_reply(content_type, status)
        self.to_client(data)


class EngineDoor(ThreadingHTTPServer):
    """The door of the endpoint in arm B or C, at HOST:PORT. The endpoint must
    use this address as its engine, so that the relay counts each model call.
    shortcut: the door serves no other route of the engine, add a route when the endpoint needs one
    (GET /v1/models, for example)."""
    from_endpoint = True

    def __init__(self, address: str, relay: Relay):
        self.relay = relay
        host, _, port = address.rpartition(":")
        super().__init__((host, int(port)), EngineDoorHandler)
