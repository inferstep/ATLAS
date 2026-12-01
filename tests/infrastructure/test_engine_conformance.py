"""The engine conformance suite: what the 4.0 endpoint needs from a model server.

The engine contract is in Part 3, section 3.15 of the 4.0 plan (docs/project/plan-4.0/). test_llm.py holds
the lines of the contract that it already tests: the stream, the usage numbers and the context size of /props.
This file holds the other lines: tool calls with and without a stream, /tokenize, the reuse of the prompt
cache, and the log-probability of the first token.

Each test sends its request to the model server directly and shows the reply that it expects.
"""

import json
import uuid

import pytest

# importorskip, not a plain import — see test_llm.py: keeps collection working without the integration packages.
httpx = pytest.importorskip("httpx")


def test_a_request_with_a_required_tool_gives_one_call_of_that_tool(llama_client: httpx.Client):
    response = llama_client.post("/v1/chat/completions", json={
        "messages": [{"role": "user", "content": "What is the weather in Paris?"}],
        "tools": [{"type": "function", "function": {
            "name": "get_weather",
            "description": "Get the weather of a city.",
            "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
        }}],
        "tool_choice": "required",
        "temperature": 0,
        "max_tokens": 200,
    })

    assert response.status_code == 200, response.text[:300]
    message = response.json()["choices"][0]["message"]
    assert len(message["tool_calls"]) == 1, message
    function = message["tool_calls"][0]["function"]
    assert function["name"] == "get_weather"
    assert "city" in json.loads(function["arguments"]), function["arguments"]


def test_a_stream_with_a_required_tool_gives_one_call_of_that_tool(llama_client: httpx.Client):
    names = {}      # the index of a tool call in the stream -> the name of its tool
    arguments = {}  # the index of a tool call in the stream -> its arguments, joined from the chunks
    with llama_client.stream("POST", "/v1/chat/completions", json={
        "messages": [{"role": "user", "content": "What is the weather in Paris?"}],
        "tools": [{"type": "function", "function": {
            "name": "get_weather",
            "description": "Get the weather of a city.",
            "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
        }}],
        "tool_choice": "required",
        "temperature": 0,
        "max_tokens": 200,
        "stream": True,
    }) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            for choice in json.loads(line[len("data: "):])["choices"]:
                for call in choice["delta"].get("tool_calls") or []:
                    function = call.get("function", {})
                    if function.get("name"):
                        names[call["index"]] = function["name"]
                    arguments[call["index"]] = arguments.get(call["index"], "") + function.get("arguments", "")

    assert names == {0: "get_weather"}
    assert "city" in json.loads(arguments[0]), arguments


def test_tokenize_gives_the_tokens_of_a_text(llama_client: httpx.Client):
    response = llama_client.post("/tokenize", json={"content": "def add(a, b):\n    return a + b\n"})

    assert response.status_code == 200, response.text[:300]
    tokens = response.json()["tokens"]
    assert isinstance(tokens, list)
    assert len(tokens) > 0


def test_a_second_request_with_the_same_long_prefix_reuses_the_prompt_cache(llama_client: httpx.Client):
    # The prefix starts with a new random value, so the slot holds no part of it before the first request.
    prefix = f"Session {uuid.uuid4()}. " + "The quick brown fox jumps over the lazy dog. " * 150

    first = llama_client.post("/v1/chat/completions", json={
        "messages": [{"role": "system", "content": prefix}, {"role": "user", "content": "Say yes."}],
        "cache_prompt": True,
        "id_slot": 0,
        "temperature": 0,
        "max_tokens": 1,
    })
    second = llama_client.post("/v1/chat/completions", json={
        "messages": [{"role": "system", "content": prefix}, {"role": "user", "content": "Say no."}],
        "cache_prompt": True,
        "id_slot": 0,
        "temperature": 0,
        "max_tokens": 1,
    })

    assert first.status_code == 200, first.text[:300]
    assert second.status_code == 200, second.text[:300]
    # timings.prompt_n is the number of prompt tokens that the engine had to evaluate for the request.
    evaluated_first = first.json()["timings"]["prompt_n"]
    evaluated_second = second.json()["timings"]["prompt_n"]
    assert evaluated_first > 1000, evaluated_first
    assert evaluated_second < evaluated_first, (evaluated_first, evaluated_second)


def test_a_request_for_one_token_gives_the_log_probability_of_that_token(llama_client: httpx.Client):
    response = llama_client.post("/v1/chat/completions", json={
        "messages": [{"role": "user", "content": "Is 2 + 2 equal to 4? Answer yes or no."}],
        "logprobs": True,
        "temperature": 0,
        "max_tokens": 1,
    })

    assert response.status_code == 200, response.text[:300]
    first_token = response.json()["choices"][0]["logprobs"]["content"][0]
    assert isinstance(first_token["logprob"], (int, float)), first_token
    assert first_token["logprob"] <= 0, first_token
