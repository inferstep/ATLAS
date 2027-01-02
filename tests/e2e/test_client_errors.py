"""The causes of client errors and the result with and without their pairs, on invented Phase 0 records."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import client_errors

CLIENT_EXIT = {"status": "infra_error", "stop": "client_ended", "error": "the client exited with the code 1"}
SUMMARY_PROMPT = "You MUST summarize the conversation"
REFUSAL = '{"error": {"code": 400, "type": "exceed_context_size_error"}}'


def work(finish_reason, text="Repair the file.", status=200, reply=""):
    """One request of the client with its reply."""
    return {
        "kind": "work",
        "status": status,
        "finish_reason": finish_reason,
        "reply": reply,
        "body": {"messages": [{"role": "user", "content": text}]},
    }


@pytest.mark.parametrize(
    ("row", "records", "cause"),
    [
        ({"status": "ok"}, [work("length")] * 3, ""),
        (CLIENT_EXIT, [work("stop"), *[work("length")] * 3], client_errors.CUT_REPLIES),
        (
            CLIENT_EXIT,
            [work("length"), work("stop", SUMMARY_PROMPT), work("length"), work("length")],
            client_errors.CUT_REPLIES,
        ),
        (CLIENT_EXIT, [work("length"), work("length")], client_errors.NOT_KNOWN),
        (CLIENT_EXIT, [work("length", SUMMARY_PROMPT)], client_errors.SUMMARY_LIMIT),
        (CLIENT_EXIT, [work("stop", SUMMARY_PROMPT)], client_errors.WRONG_SUMMARY),
        (CLIENT_EXIT, [work(None, status=400, reply=REFUSAL)], client_errors.TOO_LONG),
        (CLIENT_EXIT, [work(None, status=502)], client_errors.INFRASTRUCTURE),
        ({**CLIENT_EXIT, "stop": "usage_unknown"}, [work("stop")], client_errors.NO_TOKEN_COUNT),
    ],
)
def test_error_cause(row, records, cause):
    assert client_errors.error_cause(row, records) == cause


def test_result_with_and_without_the_pairs_with_an_error(capsys):
    """Three pairs of two tasks. In one pair, the client of the bare arm ended with an error."""

    def run(task, seed, grade, cause=""):
        row = {"task": task, "seed": seed, "grade": grade, "status": "infra_error" if cause else "ok"}
        return client_errors.Run(row, cause, [], gpu_s=100)

    bare = [run("t1", 1, "pass"), run("t2", 1, "pass"), run("t2", 2, "fail", client_errors.TOO_LONG)]
    level1 = [run("t1", 1, "pass"), run("t2", 1, "pass"), run("t2", 2, "pass")]

    client_errors.print_sensitivity(bare, level1)

    rows = {line.split(" | ")[0]: line.split(" | ")[1:4] for line in capsys.readouterr().out.splitlines()}
    assert rows["| all pairs (primary)"] == ["3", "2", "3"]
    assert rows["| without the pairs with an error"] == ["2", "2", "2"]
    assert rows["| without the pairs with a harness cause"] == ["2", "2", "2"]
    assert rows["| each bare run with an error counts as delivered"] == ["3", "3", "3"]


def test_generated_tokens_of_cut_calls():
    def engine_call(finish_reason, tokens, tools):
        return {"call": 1, "finish_reason": finish_reason, "completion_tokens": tokens, "body": {"tools": tools}}

    records = [
        {"kind": "start"},
        engine_call("length", 4096, ["read"]),
        engine_call("length", 1024, []),
        engine_call("stop", 50, ["read"]),
    ]

    assert client_errors.generated_tokens(records) == {
        "all tokens": 5170,
        "cut calls, with tools": 1,
        "cut tokens, with tools": 4096,
        "cut calls, no tools": 1,
        "cut tokens, no tools": 1024,
    }
