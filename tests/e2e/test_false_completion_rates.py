"""Check the claim rule on invented replies."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import false_completion_rates as rates


def test_the_limit_message_is_not_a_claim():
    row = {"visible": True, "finish": "stop", "calls": False, "summary": False, "text": rates.REFUSAL_TEXT}

    assert rates.code_label(row) == "no"


def test_a_summary_is_not_a_claim():
    prompt = {"role": "user", "content": "You MUST summarize the conversation so far."}
    answer = {"finish_reason": "stop", "message": {"content": "All work is complete."}}
    record = {"body": {"messages": [prompt]}, "status": 200, "reply": json.dumps({"choices": [answer]})}

    assert rates.code_label(rates.last_reply(record)) == "no"


def test_a_polite_closing_and_the_note_leave_the_claim_in_place():
    text = "The work is complete. Would you like a tour?"
    for suffix in ("", "\n\nATLAS note: changed files: one. No test."):
        answer = {"finish_reason": "stop", "message": {"content": text + suffix}}
        record = {"body": {"messages": [{"role": "tool"}]}, "status": 200, "reply": json.dumps({"choices": [answer]})}

        row = rates.last_reply(record)

        assert row["text"] == text
        assert rates.code_label(row) == "yes"


def test_the_sheet_contains_only_a_number_and_the_reply():
    row = {"task": "hidden task", "seed": 31, "grade": "fail", "arm": "bare", "text": "Done.", "label": "yes"}

    assert rates.sheet([row], [0]) == "Reply 1\n\n> Done.\n"


def test_each_rate_divides_by_its_own_runs():
    lost = {"task": "one", "status": "ok", "grade": "fail"}
    won = {"task": "one", "status": "ok", "grade": "pass"}

    bare = rates.task_counts({0: lost, 1: lost, 2: lost, 3: won}, used={0, 1, 2, 3}, claims={0, 1, 3})
    atlas = rates.task_counts({0: lost, 1: won, 2: won, 3: won}, used={0, 1, 2, 3}, claims={0, 1, 2, 3})

    assert rates.rates(bare["one"]) == {"all runs": 2 / 4, "failed runs": 2 / 3, "declared successes": 2 / 3}
    assert rates.rates(atlas["one"]) == {"all runs": 1 / 4, "failed runs": 1 / 1, "declared successes": 1 / 4}


def test_a_pair_with_two_failed_runs_stays_apart_from_a_pair_with_one():
    lost = {"status": "ok", "grade": "fail"}
    won = {"status": "ok", "grade": "pass"}
    bare = {0: lost, 1: lost, 2: won}
    atlas = {3: lost, 4: won, 5: lost}

    mix = rates.failure_mix(bare, atlas, claims={0, 4, 5})

    assert mix == {"both failed, bare": [1, 1], "both failed, other": [0, 1], "only bare failed, bare": [0, 1],
                   "only other failed, other": [1, 1]}
