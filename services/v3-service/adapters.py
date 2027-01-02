"""Outbound service adapters for the V3 service: the llama-server chat
client and internal-auth plumbing."""

import json
import os
import re
import socket
import threading
import time
import contextlib
import dataclasses
import http.client
import urllib.request
import urllib.error
import urllib.parse
from typing import Dict, Optional, Tuple

from stages.llm_client import CALL_ATTEMPTS, chatml_to_messages

# --- Configuration -----------------------------------------------------------

INFERENCE_URL = os.environ.get("ATLAS_INFERENCE_URL", "http://localhost:8080")


def _max_inflight() -> int:
    """How many generations may be in flight against llama.cpp at once.

    Defaults to the server's slot count, since a request beyond that queues
    behind a slot rather than gaining anything — llama.cpp oversubscribed
    past its slots degrades latency sharply. ATLAS_V3_MAX_INFLIGHT overrides;
    1 serializes every generation.
    """
    for var in ("ATLAS_V3_MAX_INFLIGHT", "ATLAS_PARALLEL_SLOTS", "PARALLEL_SLOTS"):
        raw = os.environ.get(var)
        if raw and raw.strip().isdigit() and int(raw) > 0:
            return int(raw)
    return 4


def _load_service_token() -> str:
    """Read the internal-auth token (Authorization: Bearer) from the service token file.

    When the file is absent, return an empty string and disable internal-auth checks.
    When the file exists but cannot be read, stop the service. Never log the value.
    """
    path = os.environ.get("ATLAS_SERVICE_TOKEN_FILE",
                          "/run/atlas-secrets/service-token")
    try:
        with open(path) as fh:
            return fh.read().strip()
    except FileNotFoundError:
        return ""
    except OSError as error:
        # The file is there but cannot be read. Without a token the service
        # would check nothing, so it stops and says why.
        raise SystemExit(f"the service token file {path} cannot be read ({error.strerror}), so the V3 service "
                         f"stops rather than run with no check. It runs as user {os.getuid()}: make the file readable "
                         f"for that user.") from error


SERVICE_TOKEN = _load_service_token()


def _origin(url: str) -> tuple:
    """(scheme, host, port) of an address; the port is 80 or 443 when the address leaves it out."""
    parts = urllib.parse.urlsplit(url)
    return parts.scheme.lower(), (parts.hostname or "").lower(), parts.port or (443 if parts.scheme.lower() == "https" else 80)


class _TokenForTheStackOnly(urllib.request.HTTPRedirectHandler):
    """The token goes to the address of the engine (llama) and to no other.

    urllib runs http_request for each request, also for each step of a
    redirect, so a redirect to another address gets no token from here.
    A redirect to another origin also loses an Authorization that the
    caller set itself (llm_client's chat_completion does), which urllib
    would copy.
    """

    def http_request(self, request):
        if _origin(request.full_url) == _origin(INFERENCE_URL) and not request.has_header("Authorization"):
            request.add_unredirected_header("Authorization", f"Bearer {SERVICE_TOKEN}")
        return request

    https_request = http_request

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and _origin(newurl) != _origin(req.full_url):
            new.remove_header("Authorization")
        return new


def install_urllib_opener() -> None:
    """Outbound injection: one global opener covers every urllib call
    site. A request that already sets Authorization keeps its own value.
    No-op without a token."""
    if SERVICE_TOKEN:
        urllib.request.install_opener(urllib.request.build_opener(_TokenForTheStackOnly()))


install_urllib_opener()


REQUEST_ID_HEADER = "X-ATLAS-Request-ID"
INVOCATION_ID_HEADER = "X-ATLAS-V3-Invocation-ID"


@dataclasses.dataclass(frozen=True)
class RequestIdentity:
    """The identity of the request an adapter is serving.

    Frozen and owned by the request thread that builds it. It travels on the
    request-scoped adapter instance — never on a ContextVar, which a new
    thread does not inherit.
    """
    request_id: str = ""
    invocation_id: str = ""

    def headers(self) -> Dict[str, str]:
        out: Dict[str, str] = {}
        if self.request_id:
            out[REQUEST_ID_HEADER] = self.request_id
        if self.invocation_id:
            out[INVOCATION_ID_HEADER] = self.invocation_id
        return out


class RequestIdentityMissing(Exception):
    """An adapter serving a request has no identity to send.

    Raised instead of sending an unattributed inference call. A permissive
    upstream would accept that call and answer it, so the omission would
    otherwise surface only as a missing correlation ID in someone else's
    logs — or, against an upstream that enforces attribution, as candidate
    scarcity with no stated cause.
    """


def _service_headers(rid: str = "", invocation_id: str = "") -> dict:
    """Headers for outbound service-to-service calls: forwards the
    current request's correlation ID and V3 invocation ID so llama
    records join the same trace. Both fall back to the request's ContextVars
    (structured_log), which the handler binds; pass them explicitly from
    background threads, which inherit neither. Attribution only: nothing
    downstream decides on these headers."""
    headers = {"Content-Type": "application/json"}
    if not rid or not invocation_id:
        try:
            from structured_log import get_invocation_id, get_request_id
            rid = rid or get_request_id()
            invocation_id = invocation_id or get_invocation_id()
        except ImportError:
            # Without structured_log there is no request context to read, so
            # the headers carry only the IDs that the caller gave.
            pass
    if rid:
        headers[REQUEST_ID_HEADER] = rid
    if invocation_id:
        headers[INVOCATION_ID_HEADER] = invocation_id
    return headers


# --- LLM Adapter (calls llama-server /v1/chat/completions) ----------------------------

class LLMAdapter:
    """Calls llama-server's /v1/chat/completions, parsing ChatML prompts into messages.

    `thinking` controls template-level reasoning when supported.
    - False (default) — `enable_thinking=False`.
      Required for grammar-constrained JSON output (the agent's tool-call
      shape) and for repeated sampling, where reasoning would 5-20× the
      output token cost.
    - True — `enable_thinking=True`. Use for
      high-reasoning-value calls (planner, verification, claim-check) where
      the output can absorb a preamble and the strip pattern in __call__
      cleans up `<think>...</think>` blocks before downstream JSON parse.

    The default is set per-instance; individual __call__ invocations can
    override via the `thinking` keyword for ad-hoc switches.
    """

    # Bounds how many generations this service has in flight at once: never
    # more than the backend has slots, so concurrent requests cannot
    # oversubscribe llama.cpp, while independent generations share the slots.
    # A class-level Lock would leave llama-server's other slots idle.
    # llama.cpp batches concurrent slots itself; serializing here would do
    # that job a second time, worse.
    _slots = threading.BoundedSemaphore(_max_inflight())

    # Counter updates are read-modify-write and run under concurrency.
    _counter_lock = threading.Lock()

    def __init__(self, progress_callback=None, thinking: bool = False):
        self.call_count = 0
        self._progress = progress_callback
        # Request-scoped cancellation. None for callers with no request
        # (bench, CLI): they are never cancelled and must not be affected.
        self.cancel_scope = None
        # Request-scoped identity, set by the request thread that builds this
        # adapter and read by every generation it opens. None carries the
        # same meaning as a None cancel_scope: no request (bench, CLI).
        self.request_identity: Optional[RequestIdentity] = None
        self.thinking = thinking

    def _emit(self, stage: str, detail: str = "", **data):
        if self._progress:
            self._progress(stage, detail, **data)

    def __call__(self, prompt: str, temperature: float,
                 max_tokens: int, seed: Optional[int],
                 thinking: Optional[bool] = None) -> Tuple[str, int, float]:
        # Resolve the per-call override against the instance default.
        thinking_resolved = self.thinking if thinking is None else thinking

        # No new inference once the caller is gone: the handler cancels the
        # scope the moment the parent goes. This is the one chokepoint every
        # V3 generation passes through, so the check belongs here rather than
        # at each of its callers. It stops a call from STARTING; cancelling
        # the scope closes a call already in flight.
        if self.cancel_scope is not None and self.cancel_scope.cancelled:
            raise Cancelled("request cancelled; refusing to start another generation")
        with LLMAdapter._counter_lock:
            self.call_count += 1
            call_no = self.call_count

        body = {
            "model": "default",
            "prompt": prompt,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,  # streaming: per-token visibility, and
                              # each read stays far below the 600s timeout.
            "stop": ["\n\n\n\n"],
            "top_k": 20,
            "top_p": 0.95,
            "_thinking": thinking_resolved,  # read by _chat_body, not sent under this name
        }
        if seed is not None:
            body["seed"] = seed

        start = time.time()
        # Marker so the TUI can frame this LLM call. Mirrors what
        # atlas-proxy emits around its own llama.cpp calls.
        self._emit("llm_start", f"call #{call_no}",
                   call=call_no, max_tokens=max_tokens,
                   temperature=temperature)
        data = self._send(body, call_no)
        # The streaming send already emitted token events; emit a
        # closing marker with totals so the TUI can replace the live
        # row with a compact summary.
        elapsed_ms = (time.time() - start) * 1000
        completion_tokens = data.get("usage", {}).get("completion_tokens", 0) \
            or data.get("usage", {}).get("total_tokens", 0)
        self._emit("llm_end", f"{completion_tokens} tok · {elapsed_ms:.0f}ms",
                   call=call_no, tokens=completion_tokens,
                   elapsed_ms=int(elapsed_ms))

        # Parse response
        content = ""
        tokens = completion_tokens
        if "choices" in data:
            content = data["choices"][0].get("text", "")

        # Strip thinking blocks
        content = re.sub(r'<think>.*?</think>\s*', '', content, flags=re.DOTALL)
        if '</think>' in content and '<think>' not in content:
            content = content[content.index('</think>') + len('</think>'):].strip()

        return content, tokens, elapsed_ms

    def _inference_headers(self) -> Dict[str, str]:
        """Headers for one inference call, resolved from the adapter's own
        request identity.

        Deliberately does NOT fall back to the request-ID ContextVar. A
        generation dispatched from a worker thread does not
        inherit the request thread's ContextVar, so a fallback here reads as
        "no request" and silently strips attribution from exactly the calls
        that are hardest to trace back. The identity is request-scoped state
        and travels on the request-scoped adapter, like cancel_scope.

        Serving a request without an identity is a wiring error, not a
        runtime condition, so it raises rather than sending the call: an
        upstream that does not enforce attribution would answer it, and the
        defect would survive as missing correlation IDs instead of an error.
        """
        if self.request_identity is None:
            if self.cancel_scope is not None:
                raise RequestIdentityMissing(
                    "adapter is serving a request (cancel_scope set) but has "
                    "no request_identity; refusing to send an unattributed "
                    "inference call")
            # No request at all (bench, CLI): nothing to attribute.
            return {"Content-Type": "application/json"}
        headers = {"Content-Type": "application/json"}
        headers.update(self.request_identity.headers())
        return headers

    @contextlib.contextmanager
    def _open_inference(self, payload: bytes):
        """One inference connection, registered with the request's scope.

        Registration is the cancellation handle. A scope already cancelled
        refuses to open at all, so no call can slip through between the
        dispatch check and the socket.
        """
        parsed = urllib.parse.urlsplit(INFERENCE_URL)
        host, port = parsed.hostname or "127.0.0.1", parsed.port
        if parsed.scheme == "https":
            conn = http.client.HTTPSConnection(host, port, timeout=600)
        else:
            conn = http.client.HTTPConnection(host, port, timeout=600)
        scope = self.cancel_scope
        if scope is not None and not scope.register(conn):
            conn.close()
            raise Cancelled("request cancelled before the connection opened")
        try:
            # After registration, so a cancelled scope is reported as
            # cancellation rather than as whatever the next check happens to
            # be. Registration is where cancellation is decided.
            headers = self._inference_headers()
            # http.client does not go through the urllib opener that adds the token.
            if SERVICE_TOKEN:
                headers["Authorization"] = f"Bearer {SERVICE_TOKEN}"
            path = (parsed.path or "") + "/v1/chat/completions"
            conn.request("POST", path, body=payload, headers=headers)
            resp = conn.getresponse()
            if resp.status != 200:
                detail = resp.read()[:200]
                raise urllib.error.HTTPError(
                    INFERENCE_URL, resp.status, detail.decode("utf-8", "replace"),
                    hdrs=None, fp=None)
            yield resp
        finally:
            if scope is not None:
                scope.unregister(conn)
            try:
                conn.close()
            except Exception:  # noqa: S110
                pass

    def _send(self, body: dict, call_no: int = 0) -> dict:
        """Send to llama-server via /v1/chat/completions.

        V3 modules generate ChatML prompts. We parse them into messages format
        for the chat endpoint. ChatML format:
            <|im_start|>system\n...\n<|im_end|>\n<|im_start|>user\n...\n<|im_end|>\n<|im_start|>assistant\n
        """
        chat_body = self._chat_body(body)

        payload = json.dumps(chat_body).encode()
        for attempt in range(CALL_ATTEMPTS):
            try:
                with LLMAdapter._slots:
                    # http.client, not urlopen: the connection object exists
                    # BEFORE the request is sent, so a cancelling thread has a
                    # handle at every point -- waiting for response headers,
                    # mid-stream, and deep inside a long generation. urlopen
                    # offers no handle until headers arrive, which is exactly
                    # the window a cancellation has to survive.
                    with self._open_inference(payload) as resp:
                        if chat_body["stream"]:
                            return self._read_stream(resp, call_no)
                        return self._read_reply(resp)
            except (urllib.error.HTTPError, OSError) as e:
                # The text of an HTTPError is the answer of the engine, and that can quote the prompt.
                reason = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else e
                print(f"  [LLM] Attempt {attempt+1} failed: {reason}", flush=True)
                if attempt < CALL_ATTEMPTS - 1:
                    time.sleep(2 * (attempt + 1))
                else:
                    raise
        # Unreachable: the for loop above always either returns inside
        # the success branch or raises on the last failure. Explicit
        # for py/mixed-returns (the implicit fall-through returns None,
        # which violates the -> dict signature).
        raise RuntimeError("unreachable: _send loop must return or raise")

    @staticmethod
    def _read_reply(resp) -> dict:
        data = json.loads(resp.read())
        if "choices" in data and len(data["choices"]) > 0:
            choice = data["choices"][0]
            if "message" in choice:
                choice["text"] = choice["message"].get("content", "")
        return data

    @staticmethod
    def _stream_chunks(resp):
        """Yield decoded data events until the server ends the stream."""
        for raw in resp:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if not line.startswith("data:"):
                continue
            event = line[5:].lstrip()
            if event == "[DONE]":
                break
            try:
                chunk = json.loads(event)
            except json.JSONDecodeError:
                continue
            yield chunk

    def _read_stream(self, resp, call_no: int) -> dict:
        content = []
        reasoning = []
        usage = {}
        first_delta_logged = False
        for chunk in self._stream_chunks(resp):
            usage = chunk.get("usage") or usage
            choices = chunk.get("choices")
            if not choices:
                continue
            delta = choices[0].get("delta")
            if not delta:
                continue
            if not first_delta_logged:
                self._log_first_delta(delta)
                first_delta_logged = True
            token = delta.get("content")
            if token:
                content.append(token)
                self._emit("token", token, call=call_no)
            reasoning_token = delta.get("reasoning_content")
            if reasoning_token:
                reasoning.append(reasoning_token)

        text = "".join(content)
        if not text and reasoning:
            # Some servers put the entire answer in the reasoning field.
            print(f"  [LLM] reasoning-only response ({len(reasoning)} chunks, "
                  f"{sum(len(r) for r in reasoning)} chars) — using as content",
                  flush=True)
            text = "".join(reasoning)
        return {"choices": [{"text": text}], "usage": usage}

    @staticmethod
    def _chat_body(body: dict) -> dict:
        """The /v1/chat/completions request for one call: the messages, the
        thinking switch and the sampling fields. Takes `prompt` and
        `_thinking` out of `body`."""
        prompt = body.pop("prompt", "")
        model_name = os.environ.get("ATLAS_MODEL_NAME", "local-model")

        # The thinking flag comes down from __call__. Default False so
        # callers get bounded generation unless they opt into reasoning.
        thinking = bool(body.pop("_thinking", False))

        chat_body = {
            "model": model_name,
            "messages": LLMAdapter._chat_messages(prompt, thinking),
            "max_tokens": body.get("max_tokens", body.pop("n_predict", 4096)),
            "temperature": body.get("temperature", 0.6),
            "stream": bool(body.get("stream", False)),
            # The chat template may honor enable_thinking; templates that do
            # not support it ignore the kwarg. Reasoning blocks are stripped
            # in __call__ before downstream JSON parsing.
            "chat_template_kwargs": {"enable_thinking": thinking},
        }
        if chat_body["stream"]:
            # Need usage in the final chunk so we can report token counts.
            chat_body["stream_options"] = {"include_usage": True}
        if "seed" in body:
            chat_body["seed"] = body["seed"]
        return chat_body

    @staticmethod
    def _chat_messages(prompt: str, thinking: bool) -> list:
        """The ChatML prompt as chat messages."""
        # Convert the internal prompt carrier into structured messages before
        # llama-server applies the selected model's own template.
        messages = chatml_to_messages(prompt)
        if "<|im_start|>" not in prompt:
            print(f"  [LLM] ChatML parse failed, using raw prompt ({len(prompt)} chars)", flush=True)
        else:
            print(f"  [LLM] Parsed {len(messages)} messages from ChatML"
                  f" (thinking={'on' if thinking else 'off'})", flush=True)
        return messages

    @staticmethod
    def _log_first_delta(delta_obj: dict) -> None:
        """Log which keys the first streamed delta carries and how many
        characters arrived, never the characters themselves."""
        # Metadata only: keys and character counts. The delta is candidate
        # source, and once ATLAS_LOG_FORMAT=json makes these records retained
        # evidence, any sample of it would be a retained content leak. The
        # diagnostic exists to say which keys a build sends and whether
        # anything arrived; request and invocation identity already join the
        # line to its call, so no sample, prefix, excerpt or encoding of the
        # content is needed.
        _c = delta_obj.get("content")
        _r = delta_obj.get("reasoning_content")
        print(f"  [LLM] first delta keys={sorted(delta_obj.keys())} "
              f"content_chars={len(_c) if isinstance(_c, str) else 0} "
              f"reasoning_chars={len(_r) if isinstance(_r, str) else 0}",
              flush=True)


# --- connection teardown ------------------------------------------------------
#
# HONEST NOTE ON THE INTERFACE USED.
#
# Interrupting a thread already blocked in recv() requires shutdown() on the
# underlying socket. close() alone does not do it: measured over real sockets,
# a call blocked waiting for response headers took the upstream's full 5.76s
# to return, and a mid-stream cancellation never reached the upstream at all.
#
# http.client exposes that socket as HTTPConnection.sock. It is an ordinary
# instance attribute -- no leading underscore, stable across every CPython 3.x
# -- but it is NOT part of the documented http.client API. This is the one
# undocumented interface the cancellation path depends on, and it is named
# here rather than buried at the call site.
#
# The dependency is guarded, not assumed: HTTPCONNECTION_EXPOSES_SOCK records
# whether the attribute exists on this runtime, a test fails loudly if a future
# Python removes it, and teardown degrades to close() rather than raising.
# Cancellation would weaken on such a runtime, so the build must break first.

HTTPCONNECTION_EXPOSES_SOCK = "sock" in http.client.HTTPConnection("localhost").__dict__


def _abort_connection(conn) -> bool:
    """Tear a connection down hard. Returns True if the socket was shut down.

    Safe when no socket exists yet, when the connection is already closed, and
    when called twice: every failure path falls through to close(). A raise
    here would leave later connections in the same cancel() unclosed, so
    nothing is allowed to propagate.
    """
    did_shutdown = False
    try:
        sock = getattr(conn, "sock", None)
        if sock is not None:
            sock.shutdown(socket.SHUT_RDWR)
            did_shutdown = True
    except (OSError, AttributeError):
        # Already closed, never connected, or an unexpected object. close()
        # below still runs.
        pass
    try:
        conn.close()
    except Exception:  # a close that fails is still cancelled  # noqa: S110
        pass
    return did_shutdown


class CancelScope:
    """Request-scoped cancellation for one V3 invocation.

    V3 is a synchronous server, so there is no task tree to cancel. What it
    does have is a set of live outbound connections, and closing those is what
    actually stops work: a blocked read returns, and the upstream sees its
    client go away.

    Waiting for a broken SSE write to notice cannot do that: while a call is
    in flight nothing is being written, so it would run to completion after
    the agent request had returned, with its client still connected.

    Cancellation is idempotent, scoped to one invocation, and never reaches
    another request's connections.
    """

    def __init__(self, invocation_id: str = ""):
        self.invocation_id = invocation_id
        self._lock = threading.Lock()
        self._cancelled = False
        self._live = set()
        self.closed_on_cancel = 0

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def register(self, conn) -> bool:
        """Track a live connection. Returns False if already cancelled, in
        which case the caller must not proceed."""
        with self._lock:
            if self._cancelled:
                return False
            self._live.add(conn)
            return True

    def unregister(self, conn) -> None:
        with self._lock:
            self._live.discard(conn)

    def cancel(self) -> int:
        """Close every live connection. Safe to call repeatedly."""
        with self._lock:
            self._cancelled = True
            live, self._live = list(self._live), set()
        for conn in live:
            _abort_connection(conn)
        with self._lock:
            self.closed_on_cancel += len(live)
        return len(live)


class Cancelled(Exception):
    """Raised where a cancelled scope stops work, so callers can tell an
    intentional stop from a transport failure."""
