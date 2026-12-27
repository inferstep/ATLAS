"""scripts/research/small_parts_count.py on made-up runs. No test uses a model or a private record."""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import small_parts_count as small_parts


def test_one_task_with_two_undelivered_runs_counts_one_time():
    rows = [{"task": "A", "status": "ok", "grade": "fail"}, {"task": "A", "status": "limit", "grade": "pass"}]
    lines = [{"run": "level1-1", "apply_gate": 1}, {"run": "level1-0", "apply_gate": 3}]

    runs = small_parts.join_runs(lines, rows, "level1")

    assert small_parts.count_case(runs, "apply_gate") == (2, 2, 1, 1)


def test_a_delivered_run_does_not_count_for_the_limit():
    rows = [{"task": "A", "status": "ok", "grade": "pass"}, {"task": "B", "status": "ok", "grade": "fail"}]
    lines = [{"run": "level1-0", "apply_gate": 1}, {"run": "level1-1", "apply_gate": 0}]

    runs = small_parts.join_runs(lines, rows, "level1")

    assert small_parts.count_case(runs, "apply_gate") == (1, 0, 1, 0)


@pytest.mark.parametrize("names", [["level1-0"], ["level1-0", "level1-1", "level1-1"]], ids=["no line", "two lines"])
def test_a_run_without_exactly_one_line_is_an_error(names):
    rows = [{"task": "A", "status": "ok", "grade": "fail"}, {"task": "B", "status": "ok", "grade": "fail"}]
    lines = [{"run": name, "apply_gate": 1} for name in names]

    with pytest.raises(ValueError, match="one line for each run"):
        small_parts.join_runs(lines, rows, "level1")
