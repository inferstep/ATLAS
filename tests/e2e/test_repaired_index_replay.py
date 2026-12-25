"""The selection and the score of scripts/research/repaired_index_replay.py, with synthetic records only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tests.e2e.test_region_text_replay import AFTER, BEFORE, PRIVATE, REGIONS, body, read_jsonl, reply, write_jsonl

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "repaired_index_replay.py"
CURRENT_REQUEST = AFTER  # In the text of AFTER, the packet holds the current request.


def script(*arguments):
    return subprocess.run([sys.executable, SCRIPT, *arguments], capture_output=True, text=True, timeout=120)


def client_request(task, call_id, output_limit=4096):
    """A recorded client request with one tool call and its result."""
    return {"max_tokens": output_limit, "messages": [
        {"role": "user", "content": f"{PRIVATE} {task}"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": "read", "arguments": '{"path": "a.py"}'}}]},
        {"role": "tool", "tool_call_id": call_id, "content": "text of a.py"}]}


def request_hash(request):
    """The registered identity of a client request: SHA-256 of its canonical JSON."""
    return hashlib.sha256(json.dumps(request, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def round_folder(folder, requests_of_runs):
    """A round folder with the work requests of each run."""
    folder.mkdir(parents=True)
    for run, requests in requests_of_runs.items():
        write_jsonl(folder / f"{run}.jsonl", [{"kind": "work", "body": request} for request in requests])
    write_jsonl(folder / "runs.jsonl", [{"run": run, "requests_file": f"{run}.jsonl"} for run in requests_of_runs])
    return folder


def eligible(folder, run, request, off=BEFORE, on=BEFORE + REGIONS):
    """A row of the first manifest."""
    return {"request": request_hash(request), "round": str(folder), "run": run, "off": json.dumps(body(off)), "on": json.dumps(body(on))}


def test_select_leaves_out_used_requests_copies_and_new_packets(tmp_path):
    used = client_request("used task", "call_1")
    copy_of_used = client_request("used task", "call_2")
    first = client_request("new task", "call_3")
    copy_of_first = client_request("new task", "call_4", output_limit=12288)
    other = client_request("other task", "call_5")
    with_new_packet = client_request("long task", "call_6")
    shorter = body(BEFORE + REGIONS)
    shorter["messages"].pop()  # The new packet holds one more message, so the body has one message less.
    small = round_folder(tmp_path / "round" / "4096", {"run1": [used, first], "run2": [copy_of_used]})
    large = round_folder(tmp_path / "round" / "12288", {"run1": [copy_of_first, other, with_new_packet]})
    first_manifest = write_jsonl(tmp_path / "first.jsonl", [
        eligible(small, "run1", used), eligible(small, "run1", first), eligible(small, "run2", copy_of_used),
        eligible(large, "run1", copy_of_first), eligible(large, "run1", other),
        eligible(large, "run1", with_new_packet) | {"on": json.dumps(shorter)}])
    used_rows = write_jsonl(tmp_path / "used.jsonl", [{"request": request_hash(used)}])
    held_manifest = write_jsonl(tmp_path / "held.jsonl", [eligible(small, "run1", first)] + [
        {"request": f"held{n}"} for n in range(39)])  # The rule draws all of these 40 requests.
    manifest = tmp_path / "manifest.jsonl"

    result = script("select", "--first-manifest", first_manifest, "--used-rows", used_rows, "--held-manifest", held_manifest,
                    "--manifest", manifest)

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(
        "eligible requests: 6\n"
        "used requests left out: 1\n"
        "copies of a used request left out: 1\n"
        "copies of a kept request left out: 1\n"
        "requests with a new packet left out: 1\n"
        "kept requests: 2\n"
        "kept requests of round/4096: 1\n"
        "kept requests of round/12288: 1\n"
        "runs: 2\n"
        "run names: 1\n"
        "run names that also have a used request: 1\n"
        "kept requests in the draw of the held manifest: 1\n"
        "pairs of the draw: 0\n"
        "manifest SHA-256: ")
    assert PRIVATE not in result.stdout + result.stderr
    assert read_jsonl(manifest) == [eligible(small, "run1", first), eligible(large, "run1", other)]


@pytest.mark.parametrize("off, on, used_request, reason", [
    (BEFORE + CURRENT_REQUEST, BEFORE + REGIONS + CURRENT_REQUEST, "known", "the packet of a request holds the current request of the user"),
    (BEFORE, BEFORE, "known", "a request has not exactly one region section"),
    (BEFORE + "Another rule.\n", BEFORE + REGIONS, "known",
     'a "regions" body without its region section is not equal to its "off" body'),
    (BEFORE, BEFORE + REGIONS, "unknown",
     "a used request is not in the round folders, so no comparison with its messages is possible"),
], ids=["current request in the packet", "no region section", "other text", "unknown used request"])
def test_select_stops_when_a_request_breaks_a_registered_point(tmp_path, off, on, used_request, reason):
    used, new = client_request("used task", "call_1"), client_request("new task", "call_2")
    folder = round_folder(tmp_path / "round" / "4096", {"run1": [used, new]})
    first_manifest = write_jsonl(tmp_path / "first.jsonl", [eligible(folder, "run1", new, off, on)])
    used_rows = write_jsonl(tmp_path / "used.jsonl", [{"request": request_hash(used) if used_request == "known" else "unknown"}])
    manifest = tmp_path / "manifest.jsonl"

    result = script("select", "--first-manifest", first_manifest, "--used-rows", used_rows, "--held-manifest", first_manifest,
                    "--manifest", manifest)

    assert result.returncode == 2
    assert result.stderr == f"refused: {reason}\n"
    assert not manifest.exists()


def kept_manifest(tmp_path, run_names):
    """One kept request for each run name. The even requests are in one folder, the odd requests in the other one."""
    return write_jsonl(tmp_path / "manifest.jsonl", [
        {"request": f"request{n:02}", "round": "4096" if n % 2 == 0 else "12288", "run": run, "off": json.dumps(body("off")), "on": json.dumps(body("on"))}
        for n, run in enumerate(run_names)])


def replay_rows(requests, changed_requests, changed_reply, status=200):
    """The rows of both positions for the seeds 12 to 19. Only the changed requests have another reply with the switch on."""
    rows = []
    for n in range(requests):
        for seed in range(12, 20):
            changed = n < changed_requests
            rows.append({"request": f"request{n:02}", "seed": seed, "session-rank": False, "status": 200, "reply": json.dumps(reply(tokens=1999))})
            rows.append({"request": f"request{n:02}", "seed": seed, "session-rank": True, "status": status if changed else 200,
                         "reply": json.dumps(changed_reply if changed else reply(tokens=1999))})
    return rows


LONG_REPLY = reply(tokens=2000)
INVALID_REPLY = reply(tokens=10, finish="")
ONE_RUN_EACH = [f"run{n}" for n in range(40)]


@pytest.mark.parametrize("changed_requests, changed_reply, invalid_on, long_on, outcome", [
    (0, LONG_REPLY, 0, 0, "NO HARM"),
    (2, LONG_REPLY, 0, 16, "INCONCLUSIVE"),  # The lower bound is 0, and the upper bound is more than 0.05.
    (4, LONG_REPLY, 0, 32, "HARM"),
    (4, INVALID_REPLY, 32, 0, "HARM"),
])
def test_score_gives_the_outcome_of_the_registered_rule(tmp_path, changed_requests, changed_reply, invalid_on, long_on, outcome):
    manifest = kept_manifest(tmp_path, ONE_RUN_EACH)
    rows = write_jsonl(tmp_path / "rows.jsonl", replay_rows(40, changed_requests, changed_reply))

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(
        "| Position | Replies | Invalid first replies | Replies of 2000 or more tokens |\n"
        "| --- | ---: | ---: | ---: |\n"
        "| session-rank off | 320 | 0 | 0 |\n"
        f"| session-rank on | 320 | {invalid_on} | {long_on} |\n"
        "\n"
        "| Measure | Estimate | Lower bound | Upper bound |\n"
        "| --- | ---: | ---: | ---: |\n"
        f"| Invalid first reply | {invalid_on / 320:+.4f} | ")
    assert f"\n| Long reply | {long_on / 320:+.4f} | " in result.stdout
    assert result.stdout.splitlines()[-1] == outcome


def test_score_draws_two_runs_with_one_name_as_one_unit(tmp_path):
    # The same four changed requests give HARM with 40 run names. Here each name is in both folders, so they are only two units.
    manifest = kept_manifest(tmp_path, [f"run{n // 2}" for n in range(40)])
    rows = write_jsonl(tmp_path / "rows.jsonl", replay_rows(40, 4, LONG_REPLY))

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert "| Long reply | +0.1000 | +0.0000 | " in result.stdout
    assert result.stdout.splitlines()[-1] == "INCONCLUSIVE"


def test_score_counts_an_engine_error_as_an_invalid_reply_and_not_as_a_long_reply(tmp_path):
    manifest = kept_manifest(tmp_path, ONE_RUN_EACH)
    rows = write_jsonl(tmp_path / "rows.jsonl", replay_rows(40, 1, {"error": {"message": "failed"}}, status=500))

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 0, result.stderr
    assert "| session-rank on | 320 | 8 | 0 |" in result.stdout


def test_score_is_inconclusive_with_a_missing_pair_or_with_few_requests(tmp_path):
    manifest = kept_manifest(tmp_path, ONE_RUN_EACH)
    rows = write_jsonl(tmp_path / "rows.jsonl", replay_rows(40, 40, LONG_REPLY)[:-2])

    missing_pair = script("score", "--manifest", manifest, "--rows", rows)
    kept_manifest(tmp_path, ONE_RUN_EACH[:39])
    few_requests = script("score", "--manifest", manifest, "--rows", rows)

    assert missing_pair.stdout.endswith("| session-rank on | 319 | 0 | 319 |\n\n1 pairs of the draw have no rows.\n\nINCONCLUSIVE\n")
    assert few_requests.stdout == "Kept requests: 39. The rule needs 40 for a replay.\n\nINCONCLUSIVE\n"


@pytest.mark.parametrize("last_rows, reason", [
    ([("request00", 12, True), ("request00", 12, True)], "a second row for the same request, position and seed"),
    ([("request00", 12, True)], "a row with no pair"),
    ([("request00", 20, True)], "a row for a request or a seed that the draw rule does not give"),
])
def test_score_refuses_rows_that_do_not_agree_with_the_draw(tmp_path, last_rows, reason):
    manifest = kept_manifest(tmp_path, ONE_RUN_EACH)
    rows = write_jsonl(tmp_path / "rows.jsonl", [
        {"request": request, "seed": seed, "session-rank": on, "status": 200, "reply": json.dumps(reply(tokens=5))}
        for request, seed, on in last_rows])

    result = script("score", "--manifest", manifest, "--rows", rows)

    assert result.returncode == 2
    assert result.stderr == f"refused: {reason}\n"
