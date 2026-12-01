"""Check the shared Chat Completions contract and the extra features of stock llama.cpp."""

import json
import math
import os
from uuid import uuid4

import pytest


CHAT = "/v1/chat/completions"


@pytest.fixture(autouse=True)
def needs_httpx():
    # Without httpx there is no llama_client fixture: skip each test, do not fail it at setup.
    pytest.importorskip("httpx")


def tool_request():
    return {
        "model": os.environ["ATLAS_MODEL_NAME"],
        "messages": [{"role": "user", "content": "Call echo_color once with the color blue."}],
        "tools": [{
            "type": "function",
            "function": {
                "name": "echo_color",
                "description": "Return the given color.",
                "parameters": {
                    "type": "object",
                    "properties": {"color": {"type": "string"}},
                    "required": ["color"],
                    "additionalProperties": False,
                },
            },
        }],
        "tool_choice": "required",
        "temperature": 0,
        "max_tokens": 256,
    }


def assert_usage(usage, max_tokens):
    print("usage", usage)
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        assert type(usage[field]) is int, usage
    assert usage["prompt_tokens"] > 0
    assert 0 < usage["completion_tokens"] <= max_tokens
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


def test_chat_tool_call(llama_client):
    request = tool_request()
    response = llama_client.post(CHAT, json=request)
    response.raise_for_status()
    reply = response.json()
    choice, = reply["choices"]
    assert choice["finish_reason"] == "tool_calls"
    call, = choice["message"]["tool_calls"]
    print("tool call", call)
    assert call["type"] == "function"
    assert call["function"]["name"] == "echo_color"
    assert json.loads(call["function"]["arguments"]) == {"color": "blue"}
    assert_usage(reply["usage"], request["max_tokens"])


def test_streamed_chat_tool_call(llama_client):
    request = {**tool_request(), "stream": True, "stream_options": {"include_usage": True}}
    with llama_client.stream("POST", CHAT, json=request) as response:
        response.raise_for_status()
        events = [line[5:].lstrip() for line in response.iter_lines() if line.startswith("data:")]

    # A client stops at the first [DONE] marker, so a chunk after the marker does not count.
    assert "[DONE]" in events, events
    chunks = [json.loads(event) for event in events[:events.index("[DONE]")]]
    calls = {}
    finishes = []
    for chunk in chunks:
        for choice in chunk["choices"]:
            # type(...) is int: JSON false is equal to 0 in Python, and it is not an index.
            assert type(choice["index"]) is int and choice["index"] == 0, choice
            if choice.get("finish_reason") is not None:
                finishes.append(choice["finish_reason"])
            for delta in choice["delta"].get("tool_calls") or []:
                assert type(delta["index"]) is int and delta["index"] == 0, delta
                call = calls.setdefault(delta["index"], {"name": "", "arguments": ""})
                function = delta.get("function") or {}
                call["name"] += function.get("name") or ""
                call["arguments"] += function.get("arguments") or ""

    print("tool calls", calls, "finish reasons", finishes)
    assert finishes == ["tool_calls"]
    assert set(calls) == {0}
    assert calls[0]["name"] == "echo_color"
    assert json.loads(calls[0]["arguments"]) == {"color": "blue"}
    assert_usage(chunks[-1]["usage"], request["max_tokens"])


class TestStockLlamaCpp:
    def test_context_per_slot(self, llama_client):
        total_context = int(os.environ["ATLAS_CTX_SIZE"])
        slots = int(os.environ["ATLAS_PARALLEL_SLOTS"])
        response = llama_client.get("/props")
        response.raise_for_status()
        props = response.json()
        context = props["default_generation_settings"]["n_ctx"]
        print("total_slots", props["total_slots"], "n_ctx per slot", context)
        assert props["total_slots"] == slots
        assert context == total_context // slots

    def test_tokenize(self, llama_client):
        response = llama_client.post("/tokenize", json={"content": "The sky is blue."})
        response.raise_for_status()
        tokens = response.json()["tokens"]
        print("token IDs", tokens)
        assert isinstance(tokens, list) and tokens
        assert all(type(token) is int and token >= 0 for token in tokens)

    def test_prompt_reuse_on_one_slot(self, llama_client):
        prompt = f"{uuid4().hex}\n" + "The sky is blue. " * 128
        request = {"prompt": prompt, "id_slot": 0, "cache_prompt": True, "n_predict": 1}
        processed = []
        for _ in range(2):
            response = llama_client.post("/completion", json=request)
            response.raise_for_status()
            reply = response.json()
            assert reply["id_slot"] == request["id_slot"]
            processed.append(reply["timings"]["prompt_n"])
        first, second = processed
        print("processed prompt tokens on slot 0", first, second)
        assert all(type(count) is int for count in processed)
        assert 0 <= second < first

    def test_first_token_logprobs(self, llama_client):
        request = {
            "model": os.environ["ATLAS_MODEL_NAME"],
            "messages": [{"role": "user", "content": "Name a color."}],
            "max_tokens": 1, "logprobs": True, "top_logprobs": 3, "temperature": 0,
        }
        response = llama_client.post(CHAT, json=request)
        response.raise_for_status()
        reply = response.json()
        assert reply["usage"]["completion_tokens"] == 1
        token, = reply["choices"][0]["logprobs"]["content"]
        print("first token", token)
        alternatives = token["top_logprobs"]
        assert len(alternatives) == request["top_logprobs"]
        token_ids = {entry.get("id", entry["token"]) for entry in alternatives}
        assert len(token_ids) == len(alternatives)
        for entry in [token, *alternatives]:
            assert isinstance(entry["token"], str)
            value = entry["logprob"]
            assert type(value) in (float, int) and math.isfinite(value) and value <= 0, entry
