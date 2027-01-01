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
