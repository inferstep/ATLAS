"""The silent check replay of docs/reports/4.0/silent-reply-check-measure.md, with synthetic records and a fake engine."""

import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "silent_check_replay.py"
sys.path.insert(0, str(SCRIPT.parent))
import silent_check_replay as replay

PRIVATE = "private task text 91c4"
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    }
]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def script(*arguments):
    return subprocess.run(
        [sys.executable, SCRIPT, *arguments],
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_recorder_closes_the_engine_when_the_endpoint_leaves_an_idle_stream():
    """The engine sends one chunk and then nothing, as in a silent reply. Only its socket can show the close."""
    engine = socket.create_server(("127.0.0.1", 0))
    closed_at = []

    def idle_stream():
        connection, _ = engine.accept()
        connection.recv(65536)
        chunk = b'data: {"choices": []}\n\n'
        connection.sendall(
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n%x\r\n%s\r\n"
            % (len(chunk), chunk)
        )
        while connection.recv(65536):
            pass
        closed_at.append(time.monotonic())

    engine_thread = threading.Thread(target=idle_stream, daemon=True)
    engine_thread.start()
    with replay.recorder(f"http://127.0.0.1:{engine.getsockname()[1]}") as recorder:
        endpoint = http.client.HTTPConnection("127.0.0.1", recorder.server_port)
        endpoint.request("POST", "/v1/chat/completions", b"{}")
        reply = endpoint.getresponse()
        assert reply.readline() == b'data: {"choices": []}\n'

        left_at = time.monotonic()
        reply.close()
        endpoint.close()
        engine_thread.join(timeout=5)
        call = recorder.calls[0].row()

    assert closed_at, "the recorder kept the engine connection open"
    assert closed_at[0] - left_at < 0.5
    assert (call["status"], call["cut_by_endpoint"]) == (200, True)


def stream(tokens, parts):
    """A recorded reply with `tokens` generated tokens and `parts` delivered text parts."""
    frames = [
        {"choices": [{"index": 0, "delta": {"content": "x"}, "finish_reason": None}]}
    ] * parts
    frames.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    frames.append({"choices": [], "usage": {"completion_tokens": tokens}})
    return (
        "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
        + "data: [DONE]\n\n"
    )


def test_select_takes_each_silent_request_and_a_fixed_healthy_sample(tmp_path):
    def record(text, tokens, **fields):
        body = {
            "messages": [{"role": "user", "content": f"{PRIVATE} {text}"}],
            "tools": TOOLS,
            **fields,
        }
        return {
            "kind": "work",
            "body": body,
            "completion_tokens": tokens,
            "reply": stream(tokens, 2),
        }

    silent = [
        record("silent 0", 1002),
        record("silent 1", 4000, id_slot=0),
        record("silent 1", 4000),
    ]
    not_silent = [record("just below the limit", 1001)] + [
        record(f"healthy {n}", 50) for n in range(119)
    ]
    no_count = {**record("no token count", 4000), "completion_tokens": None}
    write_jsonl(
        tmp_path / "A" / "runs.jsonl",
        [
            {"run": "run1", "task": "task1", "seed": 9, "requests_file": "1.jsonl"},
            {"run": "run2", "task": "task2", "seed": 10, "requests_file": "2.jsonl"},
        ],
    )
    write_jsonl(tmp_path / "A" / "1.jsonl", silent + [no_count])
    write_jsonl(tmp_path / "A" / "2.jsonl", not_silent)

    first = script("select", "--manifest", tmp_path / "first.jsonl", tmp_path / "A")
    second = script("select", "--manifest", tmp_path / "second.jsonl", tmp_path / "A")
    again = script("select", "--manifest", tmp_path / "first.jsonl", tmp_path / "A")

    assert first.returncode == 0, first.stderr
    assert (
        "(Set S): 2\ndistinct healthy requests: 120\nhealthy requests drawn (Set H): 100\ntasks: 2\n"
        in first.stdout
    )
    assert first.stdout == second.stdout
    entries = [
        json.loads(line) for line in (tmp_path / "first.jsonl").read_text().splitlines()
    ]
    assert [entry["request"] for entry in entries] == sorted(
        entry["request"] for entry in entries
    )
    assert {(e["set"], e["task"], e["seed"]) for e in entries} == {
        ("S", "task1", 9),
        ("H", "task2", 10),
    }
    assert again.returncode == 2, "a manifest is never replaced"
    assert PRIVATE not in first.stdout + first.stderr + again.stdout + again.stderr


def engine_call(tokens, parts, cut=False):
    """An engine call of 10 ms for each token. A cut call has no usage."""
    usage = {"completion_tokens": tokens}
    timings = {"predicted_ms": tokens * 10, "predicted_n": tokens}
    return {
        "status": 200,
        "wall_ms": tokens * 10,
        "cut_by_endpoint": cut,
        "last_slot_decoded": tokens if cut else None,
        "usage": {} if cut else usage,
        "timings": {} if cut else timings,
        "finish_reason": "" if cut else "stop",
        "delivered_parts": parts,
    }


# The engine calls and the text of one client reply.
SILENT = ([engine_call(4000, 0)], "")
GOOD = ([engine_call(350, 50)], "Done.")
CUT_AND_REPAIRED = ([engine_call(1010, 0, cut=True), engine_call(50, 50)], "Done.")
CUT_AND_NOT_REPAIRED = ([engine_call(1010, 0, cut=True)], "")
EMPTY = ([engine_call(350, 50)], "")


def write_scored_run(folder, off, on):
    """The manifest and the rows of 20 requests of Set S and 20 of Set H, from 10 tasks."""
    entries, rows = [], []
    for n in range(40):
        request, kind = f"request{n:02}", "S" if n < 20 else "H"
        body = {"messages": [{"role": "user", "content": PRIVATE}], "tools": TOOLS}
        entries.append(
            {
                "request": request,
                "set": kind,
                "task": f"task{n % 10}",
                "seed": 9,
                "body": body,
            }
        )
        for arm, (calls, text), polls, wall_ms in (
            ("off", off[n], 0, 500),
            ("on", on[n], 1, 520),
        ):
            message = {"role": "assistant", "content": text}
            reply = json.dumps(
                {"choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}
            )
            rows.append(
                {
                    "request": request,
                    "seed": 9,
                    "arm": arm,
                    "status": 200,
                    "reply": reply,
                    "wall_ms": wall_ms,
                    "slot_polls": polls,
                    "engine_calls": calls,
                }
            )
    write_jsonl(folder / "manifest.jsonl", entries)
    write_jsonl(folder / "rows.jsonl", rows)
    return rows


def score(folder):
    result = script(
        "score",
        "--manifest",
        folder / "manifest.jsonl",
        "--rows",
        folder / "rows.jsonl",
    )
    assert result.returncode == 0, result.stderr
    assert PRIVATE not in result.stdout + result.stderr
    return result.stdout


def test_score_switches_the_check_on_for_a_gain(tmp_path):
    write_scored_run(
        tmp_path,
        off=[SILENT] * 20 + [GOOD] * 20,
        on=[CUT_AND_REPAIRED] * 20 + [GOOD] * 20,
    )

    output = score(tmp_path)

    assert output.endswith("\nSWITCH ON\n")
    assert "| S | OFF | 20 | 0 | 20 | 0 | 0 | 0 | 80000 | 0 |" in output
    assert "| S | ON | 20 | 0 | 0 | 20 | 20 | 0 | 21200 | 58800 |" in output
    assert "| H | OFF | 20 | 0 | 0 | 20 | 0 | 0 | 7000 | 0 |" in output
    assert "| H | ON | 20 | 0 | 0 | 20 | 0 | 0 | 7000 | 0 |" in output
    assert "| S and H | ON | 40 | 0 | 0 | 40 | 20 | 0 | 28200 | 58800 |" in output
    assert "| Share of valid replies, ON minus OFF | 0.5 | 0.5 | 0.5 |" in output
    assert "| Mean generated tokens, OFF minus ON | 1470 | 1470 | 1470 |" in output
    # Only the replies of Set H are equal and have no cut.
    assert "Poll load: 20 pairs" in output
    assert "| predicted_ms / predicted_n, mean | 10 | 10 | 0 |" in output
    assert "| wall_ms, median | 500 | 520 | 20 |" in output
    assert "| 256 | 20 | 20 | 3744 |" in output
    assert "| 512 | 20 | 0 | 3488 |" in output
    assert "| 1000 | 20 | 0 | 3000 |" in output


def test_score_deletes_the_check_when_silent_replies_are_rare(tmp_path):
    write_scored_run(
        tmp_path,
        off=[SILENT] * 9 + [GOOD] * 31,
        on=[CUT_AND_REPAIRED] * 9 + [GOOD] * 31,
    )

    assert score(tmp_path).endswith("\nDELETE CODE (too few silent replies)\n")


def test_score_deletes_the_check_for_one_false_stop_in_twenty(tmp_path):
    write_scored_run(
        tmp_path,
        off=[SILENT] * 20 + [GOOD] * 20,
        on=[CUT_AND_REPAIRED] * 21 + [GOOD] * 19,
    )

    output = score(tmp_path)

    assert "| H | ON | 20 | 0 | 0 | 20 | 1 | 1 | 7710 | -710 |" in output
    assert output.endswith("\nDELETE CODE (harm)\n")


def test_score_deletes_the_check_for_fewer_valid_replies(tmp_path):
    write_scored_run(
        tmp_path, off=[SILENT] * 20 + [GOOD] * 20, on=[SILENT] * 20 + [EMPTY] * 20
    )

    output = score(tmp_path)

    assert "| Share of valid replies, ON minus OFF | -0.5 | -0.5 | -0.5 |" in output
    assert output.endswith("\nDELETE CODE (harm)\n")


def test_score_deletes_the_check_for_no_difference(tmp_path):
    write_scored_run(
        tmp_path,
        off=[SILENT] * 20 + [GOOD] * 20,
        on=[CUT_AND_NOT_REPAIRED] * 20 + [GOOD] * 20,
    )

    assert score(tmp_path).endswith("\nDELETE CODE (no difference)\n")


@pytest.mark.parametrize(
    ("change", "failed_check"),
    [
        (lambda rows: rows.pop(), "40 pairs give 80 rows"),
        (
            lambda rows: rows[0].update(seed=10),
            "OFF has one row for each request, with its seed",
        ),
        (
            lambda rows: rows[1].update(request="request39"),
            "ON has one row for each request, with its seed",
        ),
        (lambda rows: rows[0].update(slot_polls=1), "OFF has no slot poll"),
        (lambda rows: [row.update(slot_polls=0) for row in rows], "ON has slot polls"),
    ],
)
def test_score_gives_no_result_for_a_failed_validity_check(
    tmp_path, change, failed_check
):
    rows = write_scored_run(
        tmp_path,
        off=[SILENT] * 20 + [GOOD] * 20,
        on=[CUT_AND_REPAIRED] * 20 + [GOOD] * 20,
    )
    change(rows)
    write_jsonl(tmp_path / "rows.jsonl", rows)

    output = score(tmp_path)

    assert f"| {failed_check} | FAIL |" in output
    assert output.endswith("\nNO RESULT\n")
    assert "Outcomes" not in output
