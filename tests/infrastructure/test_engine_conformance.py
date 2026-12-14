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


def test_chat_tool_call(llama_client):
    response = llama_client.post(CHAT, json={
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
    })
    response.raise_for_status()
    reply = response.json()

    choice, = reply["choices"]
    assert choice["finish_reason"] == "tool_calls"
    call, = choice["message"]["tool_calls"]
    print("tool call", call)
    assert call["type"] == "function"
    assert call["function"]["name"] == "echo_color"
    assert json.loads(call["function"]["arguments"]) == {"color": "blue"}
    usage = reply["usage"]
    print("usage", usage)
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        assert type(usage[field]) is int, usage
    assert usage["prompt_tokens"] > 0
    assert 0 < usage["completion_tokens"] <= 256
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


def test_streamed_chat_tool_call(llama_client):
    events = []
    with llama_client.stream("POST", CHAT, json={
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
        "stream": True,
        "stream_options": {"include_usage": True},
    }) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data:"):
                events.append(line[5:].strip())
            if events[-1:] == ["[DONE]"]:
                break  # A client stops here. The test does not wait for more lines.
    assert events[-1:] == ["[DONE]"], events
    chunks = [json.loads(event) for event in events[:-1]]

    # No choice in the last chunk, which holds only the usage. Two choices in a chunk are two answers, not one.
    assert all(len(chunk["choices"]) <= 1 for chunk in chunks), chunks
    choices = [choice for chunk in chunks for choice in chunk["choices"]]
    # type(...) is int: JSON false is equal to 0 in Python, and it is not an index.
    assert all(type(choice["index"]) is int and choice["index"] == 0 for choice in choices), choices
    # The finish is in the last choice of the stream, so no part of a tool call comes after it.
    finishes = [choice.get("finish_reason") for choice in choices]
    assert finishes[-1] == "tool_calls", finishes
    assert set(finishes[:-1]) <= {None}, finishes

    # One entry in a choice at most: two entries are two calls, and the request asks for one call.
    assert all(len(choice["delta"].get("tool_calls") or []) <= 1 for choice in choices), choices
    parts = [part for choice in choices for part in choice["delta"].get("tool_calls") or []]
    print("parts of the tool call", parts)
    assert all(type(part["index"]) is int and part["index"] == 0 for part in parts), parts
    assert {part["type"] for part in parts if "type" in part} == {"function"}, parts
    # A later part of the same call can omit the id. A second id is a second call.
    assert len({part["id"] for part in parts if part.get("id")}) <= 1, parts
    functions = [part.get("function") or {} for part in parts]
    name = "".join(function.get("name") or "" for function in functions)
    arguments = "".join(function.get("arguments") or "" for function in functions)
    assert name == "echo_color"
    assert json.loads(arguments) == {"color": "blue"}
    usage = chunks[-1]["usage"]
    print("usage", usage)
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        assert type(usage[field]) is int, usage
    assert usage["prompt_tokens"] > 0
    assert 0 < usage["completion_tokens"] <= 256
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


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
        assert isinstance(tokens, list)
        assert tokens
        assert all(type(token) is int and token >= 0 for token in tokens)

    def test_token_count_of_a_chat_request(self, llama_client):
        request = {
            "model": os.environ["ATLAS_MODEL_NAME"],
            "messages": [
                {"role": "user", "content": "Read the file notes.txt."},
                {"role": "assistant", "content": None, "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "read_file", "arguments": json.dumps({"path": "notes.txt"})},
                }]},
                {"role": "tool", "tool_call_id": "call_1", "content": "The sky is blue.\nThe grass is green.\n"},
            ],
            "tools": [{
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Return the text of a file.",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string"}},
                        "required": ["path"],
                        "additionalProperties": False,
                    },
                },
            }],
            "id_slot": 0,
            "temperature": 0,
            "max_tokens": 1,
        }

        # The endpoint counts a request this way before it masks old tool results (countTokens in mask.go).
        response = llama_client.post("/apply-template", json=request)
        response.raise_for_status()
        prompt = response.json()["prompt"]
        response = llama_client.post("/tokenize", json={"content": prompt, "add_special": True, "parse_special": True})
        response.raise_for_status()
        counted = len(response.json()["tokens"])

        response = llama_client.post(CHAT, json=request)
        response.raise_for_status()
        reported = response.json()["usage"]["prompt_tokens"]

        print("counted", counted, "prompt_tokens", reported)
        assert counted > 0
        assert counted == reported

    def test_prompt_reuse_on_one_slot(self, llama_client):
        # The prefix starts with a new random value, so the slot holds no part of it before the first request.
        prefix = f"{uuid4().hex}\n" + "The sky is blue. " * 128
        prompts = [prefix + "Number 1", prefix + "Number 2"]

        # With the same number of tokens in the two prompts, only a reused prefix makes the second count smaller.
        lengths = []
        for prompt in prompts:
            response = llama_client.post("/tokenize", json={"content": prompt})
            response.raise_for_status()
            lengths.append(len(response.json()["tokens"]))
        assert lengths[0] == lengths[1], lengths

        processed = []
        for prompt in prompts:
            response = llama_client.post("/completion", json={
                "prompt": prompt, "id_slot": 0, "cache_prompt": True, "n_predict": 1,
            })
            response.raise_for_status()
            reply = response.json()
            # type(...) is int: JSON false is equal to 0 in Python, and it is not a slot number.
            assert type(reply["id_slot"]) is int, reply["id_slot"]
            assert reply["id_slot"] == 0, reply["id_slot"]
            processed.append(reply["timings"]["prompt_n"])
        first, second = processed
        print("prompt tokens", lengths, "processed on slot 0", first, second)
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
            assert type(value) in (float, int), entry
            assert math.isfinite(value), entry
            assert value <= 0, entry
