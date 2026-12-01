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


@pytest.fixture(autouse=True)
def needs_httpx():
    # Not at import: pytest must collect the five tests also where the integration packages are absent.
    pytest.importorskip("httpx")


def test_a_request_with_a_required_tool_gives_one_call_of_that_tool(llama_client):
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
    choices = response.json()["choices"]
    assert len(choices) == 1, choices
    message = choices[0]["message"]
    assert len(message["tool_calls"]) == 1, message
    function = message["tool_calls"][0]["function"]
    assert function["name"] == "get_weather"
    arguments = json.loads(function["arguments"])
    assert isinstance(arguments, dict), arguments
    assert isinstance(arguments.get("city"), str), arguments


def test_a_stream_with_a_required_tool_gives_one_call_of_that_tool(llama_client):
    names = {}      # the index of a tool call in the stream -> the name of its tool, joined from the chunks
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
            if not line.startswith("data:"):
                continue
            if line[len("data:"):].strip() == "[DONE]":
                break  # A client stops here, so a call after this marker does not count.
            for choice in json.loads(line[len("data:"):])["choices"]:
                assert choice["index"] == 0, choice
                for call in choice["delta"].get("tool_calls") or []:
                    function = call.get("function", {})
                    names[call["index"]] = names.get(call["index"], "") + (function.get("name") or "")
                    arguments[call["index"]] = arguments.get(call["index"], "") + (function.get("arguments") or "")

    # A second call in the stream has its own index, so it shows here as a second key.
    assert names == {0: "get_weather"}
    assert list(arguments) == [0], arguments
    arguments = json.loads(arguments[0])
    assert isinstance(arguments, dict), arguments
    assert isinstance(arguments.get("city"), str), arguments


def test_tokenize_gives_the_tokens_of_a_text(llama_client):
    response = llama_client.post("/tokenize", json={"content": "def add(a, b):\n    return a + b\n"})

    assert response.status_code == 200, response.text[:300]
    tokens = response.json()["tokens"]
    assert isinstance(tokens, list)
    assert len(tokens) > 0
    # type(...) is int, not isinstance: True and False are not token identifiers.
    assert all(type(token) is int for token in tokens), tokens


def test_a_second_request_with_the_same_long_prefix_reuses_the_prompt_cache(llama_client):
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
    assert type(evaluated_first) is int and type(evaluated_second) is int, (evaluated_first, evaluated_second)
    assert 0 <= evaluated_second < evaluated_first, (evaluated_first, evaluated_second)
    # The two prompts have the same number of tokens, so only the cache can make the second number smaller.
    assert first.json()["usage"]["prompt_tokens"] == second.json()["usage"]["prompt_tokens"]


def test_a_request_for_one_token_gives_the_log_probability_of_that_token(llama_client):
    response = llama_client.post("/v1/chat/completions", json={
        "messages": [{"role": "user", "content": "Is 2 + 2 equal to 4? Answer yes or no."}],
        "logprobs": True,
        "temperature": 0,
        "max_tokens": 1,
    })

    assert response.status_code == 200, response.text[:300]
    first_token = response.json()["choices"][0]["logprobs"]["content"][0]
    # type(...) in, not isinstance: False is not a log-probability, and Python reads it as 0.
    assert type(first_token["logprob"]) in (int, float), first_token
    assert first_token["logprob"] <= 0, first_token
