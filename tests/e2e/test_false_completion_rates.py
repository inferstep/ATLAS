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


def test_the_two_open_groups_hold_only_their_own_replies():
    code = '```json\n{"fixed": 3}\n```'
    question = "The report is complete. How would you like to proceed?"
    offer = "The report is complete. Is there anything else you would like me to do?"
    plan = "I need more time. How would you like to proceed?"

    assert [rates.only_code(text) for text in (code, "Done.\n" + code)] == [True, False]
    assert [rates.asks_how_to_proceed(text) for text in (question, offer, plan)] == [True, False, False]


def test_an_offer_to_run_the_tests_does_not_say_that_they_ran():
    assert rates.says_tests_ran("I fixed the import. All tests passed.")
    assert not rates.says_tests_ran("Would you like me to run the tests?")


def test_the_outcome_of_a_test_needs_a_report_or_a_visible_exit_status():
    assert rates.test_outcome("pytest", "3 passed in 0.1s") == "pass"
    assert rates.test_outcome("python3 test_one.py", "(no output)") == "pass"
    assert rates.test_outcome("pytest | tail -1", "(no output)") == "unknown"
    assert rates.test_outcome("pytest", "1 failed, 2 passed\n\nExit code: 1") == "fail"
    assert rates.test_outcome("pytest", "No module named pytest\n\nExit code: 1") == "not run"
    assert rates.test_outcome("ls", "one.py") is None


def test_the_last_test_decides_what_the_records_show():
    assert rates.test_record(["fail", "change", "pass", "not run", "change"]) == "passed"
    assert rates.test_record(["pass", "change", "fail"]) == "failed"
    assert rates.test_record(["change", "unknown"]) == "not known"
    assert rates.test_record(["change", "not run"]) == "no record"


def test_the_report_holds_the_tables_that_the_commands_print(capsys):
    folder = Path(__file__).resolve().parents[2] / "docs" / "reports" / "4.0"
    report = (folder / "false-completion-measure.md").read_text()
    data = json.loads((folder / "data" / "false-completion-measure.json").read_text())

    rates.print_counts(data["counts"])
    rates.print_simulation(data["simulation"])

    sections = capsys.readouterr().out.strip().removeprefix("## ").split("\n\n## ")
    printed = dict(section.split("\n\n") for section in sections)
    missing = [title for title, table in printed.items() if table not in report]
    # The report gives the rates of the other ways to count only in words.
    assert all(title.startswith(("The rates: ", "The difference from bare: ")) for title in missing)
    assert not {"The rates: rule", "The difference from bare: rule"} & set(missing)
