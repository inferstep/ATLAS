"""Regression tests for v3-service candidate selection.

Covers:
  * _candidate_by_index — S*/lens winners are reported by the candidate's
    ORIGINAL index; the `passing` list is sorted and filtered, so positional
    indexing selected the wrong candidate (or raised IndexError).
"""

import sys
from pathlib import Path

# services/v3-service/main.py imports from project root, so we add it the same way
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import main as v3main


# --- _candidate_by_index ------------------------------------------------------

def _passing_fixture():
    # Sorted by energy and filtered (candidate 1 vetoed) — original indexes
    # no longer line up with list positions.
    return [
        {"index": 2, "code": "code-two", "energy": 0.1},
        {"index": 0, "code": "code-zero", "energy": 0.4},
    ]


def test_candidate_by_index_matches_original_index_not_position():
    passing = _passing_fixture()

    winner = v3main._candidate_by_index(passing, 0)

    assert winner is not None
    assert winner["code"] == "code-zero"


def test_candidate_by_index_returns_none_for_filtered_out_index():
    passing = _passing_fixture()

    # Candidate 1 was vetoed out of `passing`; positional indexing would have
    # silently returned candidate at slot 1 ("code-zero") instead.
    assert v3main._candidate_by_index(passing, 1) is None


def test_candidate_by_index_out_of_range_returns_none():
    passing = _passing_fixture()

    # Old code: passing[2] → IndexError (swallowed upstream, losing the win).
    assert v3main._candidate_by_index(passing, 5) is None
