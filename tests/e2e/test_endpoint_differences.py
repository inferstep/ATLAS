"""The counts of the differences between the bare engine and the endpoint, on invented Phase 0 records."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import endpoint_differences

TITLE_PROMPT = endpoint_differences.TITLE_PROMPT_FILE.read_text(encoding="utf-8")


def body(*messages):
    """A request with tools."""
    return {"messages": list(messages), "tools": [{"type": "function"}]}


def reply(finish, tokens, delta):
    """The record fields of a streamed model reply with one part."""
    chunk = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    return {
        "finish_reason": finish,
        "completion_tokens": tokens,
        "reply": f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n",
    }


def write_arm(folder, arm, runs):
    """Write one arm folder. `runs` gives the changed row fields and the request records for each task."""
    (folder / "requests").mkdir(parents=True)
    rows = []
    for task, (changes, records) in runs.items():
        request_file = f"requests/{task}.jsonl"
        row = {
            "task": task,
            "seed": 1,
            "arm": arm,
            "status": "ok",
            "grade": "pass",
            "check": "pass",
            "stop": "client_ended",
            "calls": 1,
            "tokens": 1000,
            "requests_file": request_file,
            "suite_sha256": "suite",
            "model": "default",
            "context_tokens": 32768,
            "output_tokens": 4096,
            "client_image": {"id": "client"},
            "grader_image": {"id": "grader"},
            "driver": {"commit": "a" * 40, "dirty": False},
        }
        rows.append({**row, **changes})
        (folder / request_file).write_text("".join(json.dumps(record) + "\n" for record in records))
    (folder / "runs.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    return str(folder)


def test_request_differences(tmp_path, capsys):
    """Three client requests: one unchanged, one with other thinking text only, one with a masked tool result."""
    question = {"role": "user", "content": "Read the file."}
    thinking_sent = {"role": "assistant", "content": "", "reasoning_content": "I read it.\nATLAS: waiting\n"}
    thinking_received = {"role": "assistant", "content": "", "reasoning_content": "I read it."}
    result_sent = {"role": "tool", "content": "the full text of the file"}
    result_received = {"role": "tool", "content": "[masked]"}
    answer = reply("stop", 10, {"content": "Done."})
    bare = write_arm(
        tmp_path / "bare", "A", {"t1": ({}, [{"kind": "work", "call": 1, "body": body(question), **answer}])}
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {},
                [
                    {"kind": "work", "calls_before": 0, "body": body(question)},
                    {"kind": "engine_call", "call": 1, "body": body(question), **answer},
                    {"kind": "work", "calls_before": 1, "body": body(question, thinking_sent, result_sent)},
                    {
                        "kind": "engine_call",
                        "call": 2,
                        "body": body(question, thinking_received, result_sent),
                        **answer,
                    },
                    {"kind": "work", "calls_before": 2, "body": body(question, thinking_sent, result_sent)},
                    {
                        "kind": "engine_call",
                        "call": 3,
                        "body": body(question, thinking_received, result_received),
                        **answer,
                    },
                ],
            )
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Client requests with tools | 1 | 3 |" in output
    assert "| Unchanged apart from the engine slot number | 1 |" in output
    assert "| Different only in the returned thinking text | 1 |" in output
    assert "| With a changed tool result | 1 |" in output
    assert "| With another difference | 0 |" in output
    assert "| Sent by the client with a progress line | 2 |" in output
    assert "| Received by the engine with a progress line | 0 |" in output


def test_limit_replies_and_cut_tool_calls(tmp_path, capsys):
    """Both arms have the same limit reply in t1. Only the endpoint has a limit reply with tool calls, in t2."""
    question = {"role": "user", "content": "Write the file."}
    long_thinking = reply("length", 4096, {"reasoning_content": "I think for a long time."})
    two_calls = [
        {"index": 0, "function": {"name": "read", "arguments": "{}"}},
        {"index": 1, "function": {"name": "write", "arguments": '{"pa'}},
    ]
    cut_calls = reply("length", 4096, {"tool_calls": two_calls})
    answer = reply("stop", 10, {"content": "Done."})
    bare = write_arm(
        tmp_path / "bare",
        "A",
        {
            "t1": (
                {},
                [
                    {"kind": "work", "call": 1, "body": body(question), **long_thinking},
                    {"kind": "work", "call": 2, "body": body(question), **answer},
                ],
            ),
            "t2": ({}, [{"kind": "work", "call": 1, "body": body(question), **answer}]),
        },
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {},
                [
                    {"kind": "work", "calls_before": 0, "body": body(question)},
                    {"kind": "engine_call", "call": 1, "body": body(question), **long_thinking},
                    {"kind": "work", "calls_before": 1, "body": body(question)},
                    {"kind": "engine_call", "call": 2, "body": body(question), **answer},
                ],
            ),
            "t2": (
                {"grade": "fail", "check": "fail"},
                [
                    {"kind": "work", "calls_before": 0, "body": body(question)},
                    {"kind": "engine_call", "call": 1, "body": body(question), **cut_calls},
                    {"kind": "engine_call", "call": 2, "body": body(question), **answer},
                ],
            ),
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Limit replies | 1 | 2 |" in output
    assert "| Runs with a limit reply | 1 | 2 |" in output
    assert "| Cut tool calls | 0 | 2 |" in output
    assert "| Runs with a cut tool call | 0 | 1 |" in output
    # By task: t2 has more runs with the event, and t1 has equally many.
    assert "| B | limit reply | 1 | 0 | 1 |" in output
    assert "| B | cut tool call | 1 | 0 | 1 |" in output
    # The limit reply of t1 is identical. The next reply ends with "stop" in both arms, and both runs are delivered.
    assert "| B | 1 | 1 | 1 | 1 |" in output
    # The second engine call of t2 is an extra call. The endpoint did not deliver that run, and the bare arm did.
    assert "| B | extra engine call | 1 | 0 | 1 |" in output


def test_repeated_limit_replies_are_paired_in_order(tmp_path, capsys):
    """Both arms give the same limit reply three times. The next replies end with "stop", with "tool_calls", and not
    at all, because the run ends at the third limit reply."""
    question = {"role": "user", "content": "Write the file."}
    long_thinking = reply("length", 4096, {"reasoning_content": "I think for a long time."})
    answer = reply("stop", 10, {"content": "Done."})
    tool_call = reply("tool_calls", 10, {"tool_calls": [{"index": 0, "function": {"name": "read", "arguments": "{}"}}]})
    replies = [long_thinking, answer, long_thinking, tool_call, long_thinking]
    bare_records = [
        {"kind": "work", "call": number, "body": body(question), **fields} for number, fields in enumerate(replies, 1)
    ]
    endpoint_records = [
        {"kind": "work", "calls_before": 0, "body": body(question)},
        *({**record, "kind": "engine_call"} for record in bare_records),
    ]
    bare = write_arm(tmp_path / "bare", "A", {"t1": ({}, bare_records)})
    endpoint = write_arm(tmp_path / "endpoint", "B", {"t1": ({}, endpoint_records)})

    assert endpoint_differences.main([bare, endpoint]) == 0

    # Three identical replies, two with a next reply in both runs, two equal endings, and three with equal delivery.
    assert "| B | 3 | 2 | 2 | 3 |" in capsys.readouterr().out


def test_limit_reply_to_a_request_without_tools(tmp_path, capsys):
    question = {"role": "user", "content": "Write the file."}
    side_request = {"messages": [{"role": "user", "content": "Summarize the session."}]}
    long_thinking = reply("length", 4096, {"reasoning_content": "I think for a long time."})
    answer = reply("stop", 10, {"content": "Done."})
    bare = write_arm(
        tmp_path / "bare",
        "A",
        {
            "t1": (
                {},
                [
                    {"kind": "side", "call": 1, "body": side_request, **long_thinking},
                    {"kind": "work", "call": 2, "body": body(question), **answer},
                ],
            )
        },
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {},
                [
                    {"kind": "side", "calls_before": 0, "body": side_request},
                    {"kind": "engine_call", "call": 1, "body": side_request, **long_thinking},
                    {"kind": "work", "calls_before": 1, "body": body(question)},
                    {"kind": "engine_call", "call": 2, "body": body(question), **answer},
                ],
            )
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Limit replies | 1 | 1 |" in output
    assert "| B | 1 | 1 | 1 | 1 |" in output


def test_request_that_never_reached_the_engine(tmp_path, capsys):
    """The endpoint answered the request with an error and made no engine call."""
    question = {"role": "user", "content": "Read the file."}
    bare = write_arm(tmp_path / "bare", "A", {"t1": ({}, [])})
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {"t1": ({}, [{"kind": "work", "calls_before": 0, "body": body(question), "status": 502, "reply": "error"}])},
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Client requests with tools | 0 | 1 |" in output
    assert "| Engine calls for these requests | 0 | 0 |" in output
    assert "| Without an engine call | 1 |" in output
    assert "| Unchanged apart from the engine slot number | 0 |" in output
    assert "| With another difference | 0 |" in output


def test_title_at_the_limit_and_token_limit_stop_with_a_passed_check(tmp_path, capsys):
    """The endpoint cuts the title. Its run passes the final check, but it is not delivered: it used too many tokens."""
    title_request = {"messages": [{"role": "system", "content": TITLE_PROMPT}]}
    full_title = reply("stop", 1500, {"content": "Read a file"})
    cut_title = reply("length", 1024, {"reasoning_content": "A title must"})
    bare = write_arm(
        tmp_path / "bare", "A", {"t1": ({}, [{"kind": "side", "call": 1, "body": title_request, **full_title}])}
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {"grade": "fail", "check": "pass", "stop": "token_limit", "tokens": 250000},
                [
                    {"kind": "side", "calls_before": 0, "body": title_request},
                    {"kind": "engine_call", "call": 1, "body": title_request, **cut_title},
                ],
            )
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Title calls | 1 | 1 |" in output
    assert "| Title calls at the limit | 0 | 1 |" in output
    assert "| Generated title tokens | 1,500 | 1,024 |" in output
    assert "| Delivered runs | 1 | 0 |" in output
    assert "| Runs that pass the final check | 1 | 1 |" in output
    assert "| Token limit stops | 0 | 1 |" in output
    assert "| Token limit stops that pass the final check | 0 | 1 |" in output
    assert "| Total tokens | 1,000 | 250,000 |" in output
    assert "| B | token limit stop | 1 | 0 | 0 |" in output
    assert "| B | title call at the limit | 1 | 0 | 1 |" in output


def test_added_slot_number_is_counted_and_is_no_other_difference(tmp_path, capsys):
    """The endpoint adds a slot number to a request with tools, and changes nothing else."""
    question = {"role": "user", "content": "Read the file."}
    answer = reply("stop", 10, {"content": "Done."})
    bare = write_arm(
        tmp_path / "bare", "A", {"t1": ({}, [{"kind": "work", "call": 1, "body": body(question), **answer}])}
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {},
                [
                    {"kind": "work", "calls_before": 0, "body": body(question)},
                    {"kind": "engine_call", "call": 1, "body": {**body(question), "id_slot": 0}, **answer},
                ],
            )
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    output = capsys.readouterr().out
    assert "| Unchanged apart from the engine slot number | 1 |" in output
    assert "| With an engine slot number that the client did not send | 1 |" in output
    assert "| With another difference | 0 |" in output


def test_title_replies_are_compared_with_the_bare_arm(tmp_path, capsys):
    """Two titles end before the limit. The title of t1 is identical in both arms, and the title of t2 is different."""
    title_request = {"messages": [{"role": "system", "content": TITLE_PROMPT}]}
    read_title = reply("stop", 10, {"content": "Read a file"})
    write_title = reply("stop", 10, {"content": "Write a file"})
    bare = write_arm(
        tmp_path / "bare",
        "A",
        {
            "t1": ({}, [{"kind": "side", "call": 1, "body": title_request, **read_title}]),
            "t2": ({}, [{"kind": "side", "call": 1, "body": title_request, **read_title}]),
        },
    )
    endpoint = write_arm(
        tmp_path / "endpoint",
        "B",
        {
            "t1": (
                {},
                [
                    {"kind": "side", "calls_before": 0, "body": title_request},
                    {"kind": "engine_call", "call": 1, "body": {**title_request, "id_slot": 1}, **read_title},
                ],
            ),
            "t2": (
                {},
                [
                    {"kind": "side", "calls_before": 0, "body": title_request},
                    {"kind": "engine_call", "call": 1, "body": {**title_request, "id_slot": 1}, **write_title},
                ],
            ),
        },
    )

    assert endpoint_differences.main([bare, endpoint]) == 0

    # Two title replies, none with slot 0, two with slot 1, two that ended before the limit, and one identical.
    assert "| B | 2 | 0 | 2 | 2 | 1 |" in capsys.readouterr().out


def test_folders_with_different_runs_give_no_result(tmp_path, capsys):
    bare = write_arm(tmp_path / "bare", "A", {"t1": ({}, []), "t2": ({}, [])})
    endpoint = write_arm(tmp_path / "endpoint", "B", {"t1": ({}, [])})

    assert endpoint_differences.main([bare, endpoint]) == 2

    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err == "NO RESULT: arm B does not have the same tasks and seeds as arm A\n"


def test_an_endpoint_folder_in_the_place_of_the_bare_folder_gives_no_result(tmp_path, capsys):
    endpoint = write_arm(tmp_path / "endpoint", "B", {"t1": ({}, [])})

    assert endpoint_differences.main([endpoint, endpoint]) == 2

    assert "the first folder must have the bare arm A" in capsys.readouterr().err


def test_an_unknown_arm_label_is_not_printed(tmp_path, capsys):
    bare = write_arm(tmp_path / "bare", "A", {"t1": ({}, [])})
    endpoint = write_arm(tmp_path / "endpoint", "/home/private/records", {"t1": ({}, [])})

    assert endpoint_differences.main([bare, endpoint]) == 2

    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err == "NO RESULT: a runs file has an arm that is not A, B or C\n"
