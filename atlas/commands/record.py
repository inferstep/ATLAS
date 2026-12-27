"""Show the saved turns of an endpoint session.

The endpoint saves one line for each finished turn in the file "record" of the session folder
~/.local/share/atlas/sessions/<session>/. A newline ends each saved turn. A line without a
newline is still being written, so the reader skips it.

The endpoint container of an install has its home folder in a Docker volume. In the folder of
such an install, the reader copies the sessions folder out of the container and reads the copy.
"""

import argparse
import contextlib
import json
import os
import subprocess
import sys
import tempfile
from importlib.resources import files
from pathlib import Path
from typing import Iterator, Optional

from atlas import compose
from atlas.checkout import checkout_root
from atlas.events import EventError, parse_envelope

_FORMAT = json.loads(files("atlas").joinpath("debug_format.schema.json").read_text(encoding="utf-8"))
_TURN = _FORMAT["$defs"]["turn"]
_OUTCOMES = _TURN["properties"]["summary"]["properties"]["outcome"]["enum"]
_NUMBER = (int, float)
FORMAT_VERSION = 1  # The format version of the saved turns that this reader reads.
# Where the endpoint container saves the turns: HOME is /data/endpoint in docker-compose.yml.
CONTAINER_SESSIONS = "/data/endpoint/.local/share/atlas/sessions"
LIST_COMMAND = f"atlas compose --profile endpoint exec atlas-endpoint ls {CONTAINER_SESSIONS}"

# The fields that the text output reads, by record type. The reader refuses other record types.
_FIELDS = {
    "stage": {"span": dict, "outcome": str},
    "request": {"span": dict, "outcome": str},
    "candidate": {"candidate_id": str},
    "verifier_score": {"span": dict, "target_id": str, "p": _NUMBER},
    "gate": {"gate": str, "decision": str},
    "repair": {"gate": str, "attempt": int},
    "checked_fact": {"check": str, "passed": bool},
}
_TURN_FIELDS = {"session_id": str, "task_id": str, "turn_id": str, "span": dict, "events": list, "summary": dict}


class RecordError(ValueError):
    """A message for the user. It names the file and the line, and holds no saved content."""


@contextlib.contextmanager
def _sessions() -> Iterator[Path]:
    """Give the sessions folder: a copy from the running endpoint container of the install, or the home folder's."""
    root = checkout_root(os.getcwd())
    container = compose.container_id(root, "atlas-endpoint") if root else None
    if container is None:
        yield Path.home() / ".local" / "share" / "atlas" / "sessions"
        return
    with tempfile.TemporaryDirectory(prefix="atlas-record-") as copy:
        copied = subprocess.run(["docker", "cp", f"{container}:{CONTAINER_SESSIONS}", copy],
                                capture_output=True, check=False)
        if copied.returncode != 0:
            raise RecordError("Cannot copy the saved turns out of the atlas-endpoint container. The endpoint makes "
                              f"the folder when it saves its first turn. To see the cause, run `{LIST_COMMAND}`.")
        yield Path(copy) / "sessions"


def _valid_span(span: object) -> bool:
    return (isinstance(span, dict) and isinstance(span.get("started_at"), _NUMBER)
            and isinstance(span.get("ended_at"), _NUMBER))


def _check_event(blob: object, where: str) -> None:
    try:
        payload = parse_envelope(blob).payload
    except EventError:
        raise RecordError(f"{where}: the event is not valid.") from None
    fields = _FIELDS.get(payload.get("record_type"))
    if fields is None:
        raise RecordError(f"{where}: the event has an unknown record type.")
    for key, kind in fields.items():
        if not isinstance(payload.get(key), kind):
            raise RecordError(f"{where}: the event has no valid {key!r}.")
    if "span" in fields and not _valid_span(payload["span"]):
        raise RecordError(f"{where}: the event has no valid 'span'.")
    if "p" in payload and not isinstance(payload["p"], _NUMBER):
        raise RecordError(f"{where}: the event has no valid 'p'.")


def _parse_turn(line: str, where: str) -> dict:
    try:
        turn = json.loads(line)
    except json.JSONDecodeError:
        raise RecordError(f"{where}: the line is not JSON.") from None
    if not isinstance(turn, dict):
        raise RecordError(f"{where}: the line is not a JSON object.")
    version = turn.get("format_version")
    if type(version) is not int or version != FORMAT_VERSION:
        raise RecordError(f"{where}: the line is not in format version {FORMAT_VERSION}.")
    for key in _TURN["required"]:
        if key not in turn:
            raise RecordError(f"{where}: the turn has no {key!r}.")
    for key, kind in _TURN_FIELDS.items():
        if not isinstance(turn[key], kind):
            raise RecordError(f"{where}: {key!r} has the wrong type.")
    if type(turn["level"]) is not int or turn["level"] not in (0, 1, 2) or not _valid_span(turn["span"]):
        raise RecordError(f"{where}: 'level' or 'span' has the wrong type.")
    if turn["summary"].get("outcome") not in _OUTCOMES:
        raise RecordError(f"{where}: the summary has an unknown outcome.")
    for number, event in enumerate(turn["events"], 1):
        _check_event(event, f"{where}: event {number}")
    return turn


def _read_turns(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").split("\n")
    # The last part has no newline: it is empty, or a turn that the endpoint did not finish writing.
    return [_parse_turn(line, f"{path}:{number}") for number, line in enumerate(lines[:-1], 1)]


def _find_turn(paths: list[Path], turn_id: str) -> list[dict]:
    """Find one turn. Skip a session that cannot be read; report it only when no session has the turn."""
    unreadable = None
    for path in paths:
        try:
            turns = _read_turns(path)
        except (RecordError, OSError, UnicodeDecodeError) as error:
            unreadable = unreadable or error
            continue
        for turn in turns:
            if turn["turn_id"] == turn_id:
                return [turn]
    if unreadable is not None:
        raise unreadable
    raise RecordError(f"There is no saved turn {turn_id!r}.")


def select_turns(session: Optional[str], turn_id: Optional[str]) -> list[dict]:
    """Read the saved turns of one session, of the session that saved a turn last, or the one turn turn_id."""
    with _sessions() as root:
        if session is not None:
            path = root / session / "record"
            if Path(session).name != session or session in (".", "..") or not path.is_file():
                raise RecordError(f"There is no saved session {session!r} in {root}.")
            paths = [path]
        else:
            paths = sorted(root.glob("*/record"))
            if not paths:
                raise RecordError(f"There are no saved sessions in {root}.")
            if turn_id is None:
                paths = [max(paths, key=lambda p: p.stat().st_mtime_ns)]
        if turn_id is None:
            return [turn for path in paths for turn in _read_turns(path)]
        return _find_turn(paths, turn_id)


def _milliseconds(span: dict) -> str:
    return f"{round((span['ended_at'] - span['started_at']) * 1000)} ms"


def event_text(event: dict) -> str:
    """One line of the text output: the record type, the stage and the details of one saved event."""
    p = event["payload"]
    kind = p["record_type"]
    if kind in ("stage", "request"):
        details = f"{p['outcome']}, {_milliseconds(p['span'])}"
    elif kind == "candidate":
        details = f"{p['candidate_id']}, " + (f"p {p['p']}" if "p" in p else "no score")
    elif kind == "verifier_score":
        details = f"{p['target_id']}, p {p['p']}, {_milliseconds(p['span'])}"
    elif kind == "gate":
        details = p["decision"] + (f", {p['candidate_id']}" if "candidate_id" in p else "")
    elif kind == "repair":
        details = f"attempt {p['attempt']}" + (f", {p['candidate_id']}" if "candidate_id" in p else "")
    else:
        details = f"{p['check']}, " + ("passed" if p["passed"] else "failed")
    return f"  {kind:<15} {event['stage']:<13} {details}"


def _turn_text(turn: dict) -> str:
    span, summary = turn["span"], turn["summary"]
    seconds = span["ended_at"] - span["started_at"]
    head = (f"Turn {turn['turn_id']} ({turn['task_id']}, level {turn['level']}): "
            f"{summary['outcome']}, {seconds:.3f} s")
    if "prompt_tokens" in summary and "completion_tokens" in summary:
        head += f", {summary['prompt_tokens']} prompt and {summary['completion_tokens']} completion tokens"
    return "\n".join([head, *(event_text(event) for event in turn["events"])])


def main(argv: Optional[list[str]] = None) -> int:
    """Print the saved turns of one session, or one saved turn."""
    parser = argparse.ArgumentParser(prog="atlas record", description=__doc__)
    parser.add_argument("session", nargs="?",
                        help="session folder name (default: the session that saved a turn last)")
    parser.add_argument("--turn", help="show only this turn; without SESSION, search each session")
    parser.add_argument("--json", action="store_true", help="print the saved turns as a JSON array")
    args = parser.parse_args(argv)
    try:
        turns = select_turns(args.session, args.turn)
    except (OSError, UnicodeDecodeError) as error:
        print(f"atlas record: cannot read the saved turns: {type(error).__name__}", file=sys.stderr)
        return 1
    except RecordError as error:
        print(f"atlas record: {error}", file=sys.stderr)
        return 1
    print(json.dumps(turns) if args.json else "\n\n".join(_turn_text(turn) for turn in turns))
    return 0
