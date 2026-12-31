"""LLM generation and response post-processing for the V3 service.

`chat_completion()` calls llama-server's /v1/chat/completions endpoint with
structured messages, so the model's embedded chat template is applied
(llama-server runs with `--jinja`). Reasoning is controlled with the
`enable_thinking` chat-template kwarg (default off); templates that don't define
it ignore it. If a model returns its answer in `reasoning_content`, or leaves a
`<think>` block in `content`, that output is recovered/stripped so callers always
receive plain text. Any GGUF's own prompt format is honored without per-model
handling.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def _service_token() -> str:
    """Internal-auth token (empty = auth disabled). Resolution: explicit
    ATLAS_SERVICE_TOKEN_FILE, the container secret mount, then the repo
    checkout's secrets/ file (stages/ lives under services/v3-service/, so
    parents[3] is the repo root)."""
    explicit = os.environ.get("ATLAS_SERVICE_TOKEN_FILE")
    candidates = [explicit] if explicit else [
        "/run/atlas-secrets/service-token",
        str(Path(__file__).resolve().parents[3] / "secrets" / "service-token"),
    ]
    for path in candidates:
        try:
            with open(path) as fh:
                return fh.read().strip()
        except FileNotFoundError:
            continue
        except OSError as error:
            # The file is there but cannot be read. Without a token every
            # call would be refused, so it stops and says why.
            raise SystemExit(f"the service token file {path} cannot be read ({error.strerror}), so this stops rather "
                             f"than run with no token. It runs as user {os.getuid()}: make the file readable for that "
                             f"user.") from error
    return ""


def _auth_headers() -> dict:
    tok = _service_token()
    return {"Authorization": f"Bearer {tok}"} if tok else {}


# This module installs no global opener: the process that imports it does.
# The V3 service's is in adapters.py; the bench's is the CLI's
# (atlas/token.py). Each sends the token only to its own stack's addresses.

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

# HTTP attempts of one model call of the V3 service, the first included
# (adapters.LLMAdapter._send).
CALL_ATTEMPTS = 5

# Plain-English system prompt — no model-specific directives (no `/nothink`).
DEFAULT_SYSTEM_PROMPT = "You are an expert programmer. Respond directly and concisely."

_THINK_BLOCK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
_CHATML_TURN = re.compile(
    r"<\|im_start\|>(system|user|assistant)\s*\n(.*?)(?:<\|im_end\|>|\Z)",
    re.DOTALL,
)


def strip_reasoning_leak(text: str) -> str:
    """Remove a leaked reasoning block from model output. With
    `enable_thinking: false` reasoning lands in a separate field, but a model
    that emits a `<think>` block into the content anyway is handled here.
    Covers all three shapes: a closed `<think>...</think>` pair, an orphan
    closing tag (`...</think>answer` — keep the answer), and an orphan opening
    tag (`answer<think>truncated...` — keep the answer, drop the unclosed
    reasoning to end-of-text).

    Leading whitespace left behind by a removed block is framing and goes.
    Trailing bytes stay: when the content is an artifact, its final newline is
    part of the artifact, and this helper runs on every completion before any
    extractor sees it."""
    if not text:
        return text
    out = _THINK_BLOCK.sub("", text)
    # Orphan closing tag (text before the open was lost / pre-fill artifact):
    # the real content follows the close.
    if "</think>" in out and "<think>" not in out:
        out = out.split("</think>", 1)[1]
    # Orphan opening tag (reasoning truncated mid-thought, no close): the real
    # content, if any, precedes the open; everything after is reasoning.
    if "<think>" in out:
        out = out.split("<think>", 1)[0]
    return out.lstrip()


def chatml_to_messages(prompt: str) -> List[Dict[str, str]]:
    """Convert a ChatML-formatted string into structured chat messages. Callers
    that assemble a ChatML prompt can pass it straight to `chat_completion`. A
    string with no ChatML markers becomes a single user message."""
    turns = _CHATML_TURN.findall(prompt or "")
    if not turns:
        return [{"role": "user", "content": (prompt or "").strip()}]
    messages = []
    for role, content in turns:
        content = content.strip()
        # Drop a trailing empty `assistant` turn (the generation cue).
        if role == "assistant" and not content:
            continue
        messages.append({"role": role, "content": content})
    return messages or [{"role": "user", "content": (prompt or "").strip()}]


def _parse_logprobs(data: dict) -> List[float]:
    """Parse per-token logprobs from an OpenAI-style chat-completions response
    (`choices[0].logprobs.content[].logprob`). Returns [] if absent."""
    try:
        lp = data["choices"][0].get("logprobs") or {}
        toks = lp.get("content") or []
        return [t["logprob"] for t in toks if "logprob" in t]
    except (KeyError, IndexError, TypeError):
        return []


def _chat_messages(user: Optional[str], system: Optional[str]) -> List[Dict[str, str]]:
    """The system prompt, when there is one, and the user's message."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user or ""})
    return messages


def _reply_text(data: dict) -> Tuple[str, str]:
    """(content, reasoning) of the answer's first choice. The content is the
    reasoning when it is empty, and leaked reasoning is removed from it."""
    msg = (data.get("choices") or [{}])[0].get("message", {}) or {}
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    # Universal fallback: a reasoning model that ignored enable_thinking and put
    # its answer in reasoning_content still yields usable output.
    if not content.strip() and reasoning.strip():
        content = reasoning
    return strip_reasoning_leak(content), reasoning


def chat_completion(
    llm_url: str,
    user: Optional[str] = None,
    system: Optional[str] = DEFAULT_SYSTEM_PROMPT,
    messages: Optional[List[Dict[str, str]]] = None,
    temperature: float = 0.0,
    max_tokens: int = 16384,
    seed: Optional[int] = None,
    enable_thinking: bool = False,
    want_logprobs: bool = False,
    timeout: float = 600.0,
    extra_body: Optional[dict] = None,
) -> Dict:
    """Generate a completion model-agnostically via /v1/chat/completions.

    Provide EITHER `user` (+ optional `system`) OR a pre-built `messages` list
    (e.g. from `chatml_to_messages()`). Returns dict:
    {content, reasoning, tokens, time_ms, logprobs, raw}. `content` is cleaned
    (reasoning-leak stripped); if `content` is empty but the model emitted
    `reasoning_content`, that is used as the content fallback.
    """
    if messages is None:
        messages = _chat_messages(user, system)

    body = {
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
        # The model's OWN jinja template decides how to honor this; templates
        # without the kwarg ignore it harmlessly.
        "chat_template_kwargs": {"enable_thinking": enable_thinking},
    }
    if seed is not None:
        body["seed"] = seed
    if want_logprobs:
        body["logprobs"] = True
        body["top_logprobs"] = 1
    if extra_body:
        body.update(extra_body)

    endpoint = f"{llm_url}/v1/chat/completions"
    payload = json.dumps(body).encode("utf-8")
    start = time.time()
    if HAS_HTTPX:
        resp = httpx.post(endpoint, json=body, timeout=timeout,
                          headers=_auth_headers())
        resp.raise_for_status()
        data = resp.json()
    else:
        req = urllib.request.Request(
            endpoint, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    time_ms = (time.time() - start) * 1000

    content, reasoning = _reply_text(data)

    usage = data.get("usage", {}) or {}
    tokens = usage.get("completion_tokens", 0)
    return {
        "content": content,
        "reasoning": reasoning,
        "tokens": tokens,
        "time_ms": time_ms,
        "logprobs": _parse_logprobs(data) if want_logprobs else [],
        "raw": data,
    }
