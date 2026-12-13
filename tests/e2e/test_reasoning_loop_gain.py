"""The registered result of the reasoning loop gain round, on invented Phase 0 records."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import reasoning_loop_gain as gain

TASK_IDS = [f"task{n:02}" for n in range(24)]
HEALTHY = ["I read the file first."]
LOOP = [
    "I must read the file again. "
] * 300  # the check fires at fragment 8, the first with 200 characters
LOOP_FIRE = 8


def stream(fragments, finish, prompt_tokens, completion_tokens):
    """The text of a streamed reply with one chunk for each reasoning fragment."""
    chunks = [
        {"choices": [{"index": 0, "delta": {"reasoning_content": fragment}}]}
        for fragment in fragments
    ]
    chunks.append({"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]})
    chunks.append(
        {
            "choices": [],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        }
    )
    return (
        "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks)
        + "data: [DONE]\n\n"
    )


def engine_call(call, fragments, generated, finish="tool_calls"):
    return {
        "kind": "engine_call",
        "call": call,
        "status": 200,
        "finish_reason": finish,
        "completion_tokens": generated,
        "reply": stream(fragments, finish, 500, generated),
    }


def client_request(calls_before, reply):
    return {
        "kind": "work",
        "calls_before": calls_before,
        "body": {"tools": [{"type": "function"}]},
        "reply": reply,
    }


def healthy_records():
    """One client request with tools and one engine call of 40 tokens. The check does not fire."""
    return [
        client_request(0, stream(HEALTHY, "tool_calls", 500, 40)),
        engine_call(1, HEALTHY, 40),
    ]


def repaired_records():
    """The check cuts the first engine reply of 900 tokens. One repair call of 120 tokens is delivered."""
    return [
        client_request(0, stream(HEALTHY, "tool_calls", 500, 120)),
        engine_call(1, LOOP, 900, finish="length"),
        engine_call(2, HEALTHY, 120),
    ]


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def write_round(tmp_path, changes=None, records=None, skip=()):
    """Write both arms in the registered order, one minute between starts. All runs are delivered.

    `changes` gives other row fields and `records` gives other request records, both for (arm, task, seed).
    """
    slot = 0
    rows = {"off": [], "on": []}
    for arm in rows:
        (tmp_path / arm / "requests").mkdir(parents=True)
    for seed in gain.SEEDS:
        for task in TASK_IDS:
            for arm in gain.PAIR_ORDER[seed]:
                slot += 1
                if (arm, task, seed) in skip:
                    continue
                name = f"requests/{task}-B-s{seed}.jsonl"
                row = {
                    "task": task,
                    "seed": seed,
                    "arm": "B",
                    "stratum": ("short", "medium", "long")[int(task[4:]) % 3],
                    "started_utc": f"2026-12-20T{slot // 60:02}:{slot % 60:02}:00Z",
                    "wall_s": 60.0,
                    "status": "ok",
                    "grade": "pass",
                    "stop": "client_ended",
                    "requests_file": name,
                    "suite_sha256": gain.SUITE,
                    "model": "default",
                    "context_tokens": 32768,
                    "output_tokens": 4096,
                    "client_image": {"id": "client"},
                    "grader_image": {"id": "grader"},
                    "driver": {"commit": "a" * 40, "dirty": False},
                }
                row.update((changes or {}).get((arm, task, seed), {}))
                rows[arm].append(row)
                write_rows(
                    tmp_path / arm / name,
                    (records or {}).get((arm, task, seed)) or healthy_records(),
                )
    for arm, arm_rows in rows.items():
        write_rows(tmp_path / arm / "runs.jsonl", arm_rows)
    return tmp_path / "off", tmp_path / "on"


def test_loop_text_fires_at_the_fragment_that_the_tests_use():
    assert gain.read_call(engine_call(1, LOOP, 900)).before_cut == LOOP_FIRE
    assert gain.read_call(engine_call(1, HEALTHY, 40)).before_cut is None


def test_saved_tokens_of_one_cut_with_one_repair(tmp_path, capsys):
    off, on = write_round(tmp_path, records={("on", "task00", 23): repaired_records()})

    gain.compare(off, on)

    output = capsys.readouterr().out
    # The cut saves 900 - 8 = 892 tokens. The repair costs 120 tokens. The net saving is 772 tokens.
    assert "| 1 | short | 180.0 | 180.0 | 0 | 772 |" in output
    assert "| 2 | medium | 180.0 | 180.0 | 0 | 0 |" in output
    # Generated: 71 runs of 40 tokens and one run of 900 + 120 tokens. Without the tokens after the cut: 3860 - 892.
    assert "| off | 72 | 72 | 24 | 24 | 24 | 2880 | n/a | n/a |" in output
    assert "| on | 72 | 72 | 24 | 24 | 24 | 3860 | 2968 | 0 |" in output
    # Fires: one cut call in the on arm. Its full reply ended at the output limit.
    assert "| off | 72 | 0 | 0 | 0 | 0 |" in output
    assert "| on | 73 | 1 | 0 | 1 | 0 |" in output
    # Repairs: one request with a cut, one repair call, and that repair was delivered.
    assert "| 1 | 1 | 1 | 0 | 0 | 0 |" in output


def test_second_cut_and_cut_text_for_the_client(tmp_path, capsys):
    cut_reply = stream(
        LOOP[:LOOP_FIRE], "length", 0, LOOP_FIRE
    )  # a cut reply has no prompt count
    records = [
        client_request(0, cut_reply),
        engine_call(1, LOOP, 900, finish="length"),
        engine_call(2, LOOP, 500, finish="length"),
        engine_call(3, HEALTHY, 60, finish="stop"),
    ]
    off, on = write_round(
        tmp_path,
        records={("on", "task00", 23): records},
        changes={("on", "task00", 23): {"stop": "token_limit"}},
    )

    gain.compare(off, on)

    output = capsys.readouterr().out
    # Saved: (900 - 8) + (500 - 8) = 1384. Repair calls: 500 + 60 = 560. Net: 824.
    assert "| 1 | short | 180.0 | 180.0 | 0 | 824 |" in output
    # Two repair calls: one second cut, and one that the client did not get. The client got the cut text.
    assert "| 1 | 2 | 0 | 1 | 1 | 1 |" in output
    # The run stopped at the token limit and holds a cut.
    assert "| on | 72 | 72 | 24 | 24 | 24 | 4300 | 2916 | 1 |" in output


def test_gain_when_delivery_is_equal_and_five_tasks_save_tokens(tmp_path, capsys):
    records = {("on", task, 23): repaired_records() for task in TASK_IDS[:5]}
    off, on = write_round(tmp_path, records=records)

    assert gain.compare(off, on) == "GAIN"
    # Five tasks save 772 tokens each and no task loses: 1 of the 32 sign assignments is as high.
    assert (
        "Net saved tokens: sum 3860, above zero by chance (p) = 1/32"
        in capsys.readouterr().out
    )


def test_harm_when_four_tasks_lose_a_delivery_also_with_saved_tokens(tmp_path, capsys):
    records = {("on", task, 23): repaired_records() for task in TASK_IDS[:5]}
    changes = {("on", task, 24): {"grade": "fail"} for task in TASK_IDS[:4]}
    off, on = write_round(tmp_path, changes=changes, records=records)

    assert gain.compare(off, on) == "HARM"
    assert (
        "Delivery: on below off (p) = 1/16, on above off (p) = 1"
        in capsys.readouterr().out
    )


def test_no_difference_when_the_check_never_fires(tmp_path, capsys):
    off, on = write_round(tmp_path)

    assert gain.compare(off, on) == "NO DIFFERENCE"
    assert (
        "Net saved tokens: sum 0, above zero by chance (p) = 1"
        in capsys.readouterr().out
    )


def test_no_result_when_a_run_is_missing(tmp_path, capsys):
    off, on = write_round(tmp_path, skip={("on", "task07", 25)})

    assert gain.main([str(off), str(on)]) == 2
    captured = capsys.readouterr()
    assert (
        captured.err
        == "NO RESULT: a run is missing: each arm needs 24 tasks with the seeds 23, 24 and 25\n"
    )
    assert "|" not in captured.out


def test_no_result_when_a_pair_ran_in_the_other_order(tmp_path, capsys):
    # Seed 24 runs on, then off. Here the two runs of the first pair of seed 24 have exchanged start times.
    changes = {
        ("on", "task00", 24): {"started_utc": "2026-12-20T00:50:00Z"},
        ("off", "task00", 24): {"started_utc": "2026-12-20T00:49:00Z"},
    }
    off, on = write_round(tmp_path, changes=changes)

    assert gain.main([str(off), str(on)]) == 2
    assert (
        capsys.readouterr().err
        == "NO RESULT: the runs did not start in the registered order of the pairs\n"
    )
