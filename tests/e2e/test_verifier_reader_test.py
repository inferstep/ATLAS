"""The reader test of the turn verifier: scripts/eval/verifier_reader_test.py. No test uses a model, an engine,
a data file, the parquet package or the tokenizer package.
"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import verifier_reader_test as reader


def test_a_reader_that_wins_more_pairs_in_most_tasks_is_a_gain():
    # 40 tasks with one pair each. In 30 tasks the pairwise read wins the pair and the self-check loses it.
    differences = {"b minus a": {f"task-{number}": (1.0 if number < 30 else 0.0, 1) for number in range(40)}}

    found = reader.outcomes(differences)["b minus a"]

    assert found["difference"] == 0.75
    assert found["low"] > 0
    assert found["level"] == 0.99  # the first of five steps: 1 - 0.05 / 5
    assert found["outcome"] == reader.GAIN


def test_a_reader_that_wins_as_often_as_it_loses_is_no_gain():
    # 400 tasks with one pair each: the reader is better in 10 tasks, worse in 10 tasks and equal in 380.
    by_task = {f"task-{number}": (1.0 if number < 10 else -1.0 if number < 20 else 0.0, 1) for number in range(400)}

    found = reader.outcomes({"b minus a": by_task})["b minus a"]

    assert found["difference"] == 0.0
    assert found["low"] < 0 < found["high"] < 0.10
    assert found["outcome"] == reader.NO_GAIN


def test_two_equal_scores_count_one_half():
    pairs = [("task#0", "task#1"), ("task#0", "task#2")]
    value = {"task#0": 1.5, "task#1": 1.5, "task#2": -3.0}  # the good run ties with one bad run and beats the other

    wins = reader.score_wins(pairs, value)

    assert wins == {("task#0", "task#1"): 0.5, ("task#0", "task#2"): 1.0}
    assert reader.in_task_share(wins, pairs) == 0.75


def test_the_pairwise_value_is_the_mean_of_both_orders():
    # Each value is log P("A") - log P("B"). With the good run as A the model prefers A by 2.0.
    # With the good run as B it prefers B by 1.0.
    assert reader.pair_value(2.0, -1.0) == 1.5
    # A model that answers "A" in both orders prefers no run.
    assert reader.pair_value(3.0, 3.0) == 0.0
    assert reader.win_of(0.0) == 0.5


def test_a_held_out_task_of_the_development_data_is_refused():
    development = [{"group": "project__task-1"}, {"group": "project__task-2"}]
    held_out = [{"group": "project__task-3"}, {"group": "project__task-2"}]

    with pytest.raises(ValueError, match="1 tasks of the input file are in the development data"):
        reader.refuse_shared_tasks(held_out, development)

    reader.refuse_shared_tasks([{"group": "project__task-3"}], development)  # no shared task: no error
