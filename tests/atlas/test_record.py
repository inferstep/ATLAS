import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from atlas.commands import record

FIXTURE = Path(__file__).resolve().parents[1] / "contracts" / "api" / "fixtures" / "debug-session.jsonl"
FIXTURE_TEXT = """\
Turn req-1 (task-1, level 2): successful, 6.500 s, 812 prompt and 96 completion tokens
  stage           session_wait  acquired, 2 ms
  candidate       generation    c1, p 0.31
  verifier_score  verifier      c1, p 0.31, 250 ms
  gate            form          repair, c1
  repair          form          attempt 1, c2
  candidate       generation    c2, p 0.93
  verifier_score  verifier      c2, p 0.93, 500 ms
  gate            form          pass, c2
  checked_fact    checks        unit_tests, passed
  checked_fact    checks        lint, failed
  request         request       complete, 6500 ms

Turn req-2 (task-2, level 1): not_verified, 3.000 s
  stage           session_wait  acquired, 1 ms
  candidate       generation    c1, no score
  gate            form          pass, c1
  request         request       complete, 1500 ms
  stage           session_wait  acquired, 0 ms
  candidate       generation    c1, no score
  gate            form          pass, c1
  request         request       complete, 1000 ms

Turn req-4 (task-3, level 0): failed, 0.250 s
  stage           session_wait  acquired, 1 ms
  stage           engine        engine_unavailable, 249 ms
  request         request       engine_unavailable, 250 ms
"""


def save_session(home: Path, name: str, text: str) -> Path:
    folder = home / ".local" / "share" / "atlas" / "sessions" / name
    folder.mkdir(parents=True)
    (folder / "record").write_text(text, encoding="utf-8")
    return folder / "record"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)  # Not in an install, so the reader does not ask Docker for a container.
    return tmp_path


def test_record_prints_each_saved_turn_as_text(home, capsys):
    shutil.copy(FIXTURE, save_session(home, "session-a", ""))

    assert record.main([]) == 0
    assert capsys.readouterr().out == FIXTURE_TEXT


def test_record_prints_the_saved_turns_unchanged_as_json(home, capsys):
    shutil.copy(FIXTURE, save_session(home, "session-a", ""))

    assert record.main(["session-a", "--json"]) == 0
    saved = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
    assert json.loads(capsys.readouterr().out) == saved


def test_record_json_keeps_the_measures_of_a_request(home, capsys):
    turn = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[0])
    request = next(event for event in turn["events"] if event["payload"]["record_type"] == "request")
    request["payload"].update(first_token_ms=840, reused_prompt_tokens=4069)
    save_session(home, "session-a", json.dumps(turn) + "\n")

    assert record.main(["session-a", "--json"]) == 0
    [printed] = json.loads(capsys.readouterr().out)
    request = next(event for event in printed["events"] if event["payload"]["record_type"] == "request")
    assert (request["payload"]["first_token_ms"], request["payload"]["reused_prompt_tokens"]) == (840, 4069)


def test_record_turn_shows_only_that_turn(home, capsys):
    save_session(home, "session-a", FIXTURE.read_text(encoding="utf-8"))
    save_session(home, "session-b", "")

    assert record.main(["--turn", "req-2"]) == 0
    text = capsys.readouterr().out
    assert record.main(["session-a", "--turn", "req-2", "--json"]) == 0
    turns = json.loads(capsys.readouterr().out)

    assert text == FIXTURE_TEXT.split("\n\n")[1] + "\n"
    assert [turn["turn_id"] for turn in turns] == ["req-2"]
    candidates = [event["payload"] for event in turns[0]["events"] if event["payload"]["record_type"] == "candidate"]
    assert candidates == [{"record_type": "candidate", "candidate_id": "c1"}] * 2


def test_record_turn_skips_a_session_that_cannot_be_read(home, capsys):
    path = save_session(home, "session-a", "private-task-text\n")
    save_session(home, "session-b", FIXTURE.read_text(encoding="utf-8"))

    assert record.main(["--turn", "req-2"]) == 0
    assert capsys.readouterr().out == FIXTURE_TEXT.split("\n\n")[1] + "\n"

    assert record.main(["--turn", "req-9"]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err == f"atlas record: {path}:1: the line is not JSON.\n"
    assert "private" not in err


def test_record_reads_the_session_that_saved_a_turn_last(home, capsys):
    lines = FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)
    older = save_session(home, "session-old", lines[0])
    save_session(home, "session-new", lines[2])
    os.utime(older, (1, 1))

    assert record.main([]) == 0
    assert capsys.readouterr().out.startswith("Turn req-4 ")


def test_record_skips_a_line_that_the_endpoint_did_not_finish(home, capsys):
    lines = FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)
    save_session(home, "session-a", lines[2] + lines[0][:40])

    assert record.main(["--json"]) == 0
    assert [turn["turn_id"] for turn in json.loads(capsys.readouterr().out)] == ["req-4"]


def damaged(change):
    turn = json.loads(FIXTURE.read_text(encoding="utf-8").splitlines()[2])
    turn["task_id"] = "private-task-text"
    change(turn)
    return json.dumps(turn) + "\n"


@pytest.mark.parametrize("line, message", [
    ("private-task-text\n", "2: the line is not JSON."),
    (damaged(lambda turn: turn.pop("summary")), "2: the turn has no 'summary'."),
    (damaged(lambda turn: turn.update(events={})), "2: 'events' has the wrong type."),
    (damaged(lambda turn: turn["events"][1]["payload"].update(record_type="private")),
     "2: event 2: the event has an unknown record type."),
    (damaged(lambda turn: turn["events"][0].pop("event_id")), "2: event 1: the event is not valid."),
    (damaged(lambda turn: turn["summary"].update(outcome="private")), "2: the summary has an unknown outcome."),
    (damaged(lambda turn: turn.update(format_version=2)), "2: the line is not in format version 1."),
], ids=["not json", "missing key", "wrong type", "unknown record type", "invalid event", "unknown outcome",
        "format version"])
def test_record_refuses_a_damaged_line(home, capsys, line, message):
    path = save_session(home, "session-a", FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)[0] + line)

    assert record.main(["session-a"]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err == f"atlas record: {path}:{message}\n"
    assert "private" not in err


@pytest.mark.parametrize("args, message", [
    (["session-b"], "There is no saved session 'session-b' in {sessions}."),
    (["../session-a"], "There is no saved session '../session-a' in {sessions}."),
    (["--turn", "req-9"], "There is no saved turn 'req-9'."),
    (["session-a", "--turn", "req-9"], "There is no saved turn 'req-9'."),
])
def test_record_names_a_missing_session_or_turn(home, capsys, args, message):
    save_session(home, "session-a", FIXTURE.read_text(encoding="utf-8"))
    sessions = home / ".local" / "share" / "atlas" / "sessions"

    assert record.main(args) == 1
    assert capsys.readouterr().err == "atlas record: " + message.format(sessions=sessions) + "\n"


def test_record_without_saved_sessions(home, capsys):
    assert record.main([]) == 1
    sessions = home / ".local" / "share" / "atlas" / "sessions"
    assert capsys.readouterr().err == f"atlas record: There are no saved sessions in {sessions}.\n"


def test_record_in_an_install_reads_the_saved_turns_of_the_endpoint_container(home, monkeypatch, capsys):
    save_session(home, "session-of-the-host", FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)[2])
    (home / "docker-compose.yml").touch()
    (home / "services" / "proxy").mkdir(parents=True)
    commands = []

    def docker_cp(command, **options):
        commands.append(command[:3])
        shutil.copy(FIXTURE, save_session(Path(command[3]).parent / "container", "session-a", ""))
        shutil.move(Path(command[3]).parent / "container" / ".local" / "share" / "atlas" / "sessions", command[3])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(record.compose, "container_id", lambda root, service: "container-1")
    monkeypatch.setattr(record.subprocess, "run", docker_cp)

    assert record.main(["--json"]) == 0
    turns = json.loads(capsys.readouterr().out)

    assert [turn["turn_id"] for turn in turns] == ["req-1", "req-2", "req-4"]
    assert commands == [["docker", "cp", "container-1:/data/endpoint/.local/share/atlas/sessions"]]


def test_record_in_an_install_without_an_endpoint_container_reads_the_home_folder(home, monkeypatch, capsys):
    save_session(home, "session-of-the-host", FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)[2])
    (home / "docker-compose.yml").touch()
    (home / "services" / "proxy").mkdir(parents=True)
    monkeypatch.setattr(record.compose, "container_id", lambda root, service: None)

    assert record.main(["--json"]) == 0
    assert [turn["turn_id"] for turn in json.loads(capsys.readouterr().out)] == ["req-4"]


def test_record_names_the_command_to_run_when_the_copy_from_the_container_fails(home, monkeypatch, capsys):
    (home / "docker-compose.yml").touch()
    (home / "services" / "proxy").mkdir(parents=True)
    monkeypatch.setattr(record.compose, "container_id", lambda root, service: "container-1")
    monkeypatch.setattr(record.subprocess, "run", lambda command, **options: subprocess.CompletedProcess(command, 1))

    assert record.main([]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ("atlas record: Cannot copy the saved turns out of the atlas-endpoint container. The endpoint makes "
                   "the folder when it saves its first turn. To see the cause, run `atlas compose --profile endpoint "
                   "exec atlas-endpoint ls /data/endpoint/.local/share/atlas/sessions`.\n")
