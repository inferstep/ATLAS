"""The turns that the connections tests read come out of the session store oldest first.

The store has one record file for each session, and `cat` prints the lines of all of them in the order of the
folder names. So a turn of a newer session can come before a turn of an older one. These tests give the text
that `cat` prints, with no Docker, and check the order that recorded_turns() returns.
"""
import json

from tests.infrastructure import test_pipeline_connections


def test_turns_of_an_older_session_that_cat_prints_last_come_first(monkeypatch):
    # The newer session has the lower folder name, so cat prints its turn first.
    newer = {"span": {"started_at": 18, "ended_at": 20}, "events": [
        {"payload": {"record_type": "request", "span": {"id": "newer-1"}, "outcome": "complete"}},
    ]}
    older = {"span": {"started_at": 5, "ended_at": 10}, "events": [
        {"payload": {"record_type": "request", "span": {"id": "older-1"}, "outcome": "complete"}},
        {"payload": {"record_type": "stage", "name": "mask"}},
        {"payload": {"record_type": "request", "span": {"id": "older-2"}, "outcome": "complete"}},
    ]}
    cat_output = "\n".join(json.dumps(turn) for turn in (newer, older)) + "\n"
    monkeypatch.setattr(test_pipeline_connections, "compose", lambda *_: cat_output)

    assert test_pipeline_connections.recorded_turns() == [
        {"older-1": "complete", "older-2": "complete"},
        {"newer-1": "complete"},
    ]


def test_turns_that_end_at_the_same_time_come_in_the_order_they_started(monkeypatch):
    later_start = {"span": {"started_at": 15, "ended_at": 20}, "events": [
        {"payload": {"record_type": "request", "span": {"id": "later-start"}, "outcome": "complete"}},
    ]}
    earlier_start = {"span": {"started_at": 5, "ended_at": 20}, "events": [
        {"payload": {"record_type": "request", "span": {"id": "earlier-start"}, "outcome": "complete"}},
    ]}
    cat_output = "\n".join(json.dumps(turn) for turn in (later_start, earlier_start)) + "\n"
    monkeypatch.setattr(test_pipeline_connections, "compose", lambda *_: cat_output)

    assert test_pipeline_connections.recorded_turns() == [
        {"earlier-start": "complete"},
        {"later-start": "complete"},
    ]
