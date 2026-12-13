#!/usr/bin/env python3
"""The live client check of a night: OpenCode and Crush use the endpoint of the night's commit with the real model.

The file beside this one, scripts/nightly_run.py, loads it and calls `check` after the stack of the night has
stopped, while the night still holds the lock of the card. The check itself is `scripts/client_smoke.py live`. It
has a stack, a time limit and a status of its own. No fault here changes the result of the night or its status.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

# The compose project of the check, as scripts/client_smoke.py names it.
PROJECT = "atlas-client-live"
LIMIT_SECONDS = 25 * 60


def check(args, report: dict, folder: Path, command, images: str, name: str, stopped: type[BaseException]) -> None:
    """Run the check on the tree and the images of the night. Its result and its status are the part `clients`.

    `command` runs a command with a time limit, `images` is the name of the images with {} for each image,
    `name` is the name of the status, and `stopped` is the exception class of a stop of the night run.
    """
    result = {"outcome": "not run: the commit has no live client check"}
    if (args.dir / "tree" / "scripts" / "client_smoke.py").is_file():
        result = {"outcome": "not run: the night was stopped, or its stack still runs"}
        if report["stack_stopped"] == "yes" and "told to stop" not in report["result"]:
            result = run(args, folder / "clients", command, images, stopped)
    report["clients"] = {**result, "status": status_of(report, result, name)}


def run(args, out: Path, command, images: str, stopped: type[BaseException]) -> dict:
    """The result file of the check, or why there is none."""
    own = args.dir / "clients"
    temporary = own / "tmp"
    argv = [args.python, "scripts/client_smoke.py", "live", "--settings", str(args.dir / "nightly.env"),
            "--images", images, "--cache", str(own / "cache"), "--out", str(out)]
    try:
        # A check that was killed leaves its install here.
        shutil.rmtree(temporary, ignore_errors=True)
        temporary.mkdir(parents=True)
        done = command(argv, LIMIT_SECONDS, cwd=args.dir / "tree", env={**os.environ, "TMPDIR": str(temporary)})
        if not (out / "result.json").is_file():
            return {"outcome": "failed", "why": done.stdout[-2000:]}
        return json.loads((out / "result.json").read_text(encoding="utf-8"))
    except stopped:  # the run was told to stop: the check did not run to its end, so it has no status
        return {"outcome": "not run: the night was stopped during the check", "stack_stopped": stop_stack(own, command)}
    except Exception as error:  # the time limit: the check did not end, so it is a failure
        return {"outcome": "failed", "why": repr(error), "stack_stopped": stop_stack(own, command)}


def stop_stack(folder: Path, command) -> str:
    """Stop the stack of a check that did not end. Compose finds it by the name of its project."""
    try:
        done = command(["docker", "compose", "-p", PROJECT, "down", "--volumes", "--remove-orphans"], 300, cwd=folder)
        return "yes" if done.returncode == 0 else f"no: {done.stdout[-300:]}"
    except Exception as error:
        return f"no: {error!r}"


def status_of(report: dict, result: dict, name: str) -> dict | None:
    """The status for the commit of the night, or None when the check did not run. The text has fixed words only."""
    commit = str(report.get("commit", ""))
    if result["outcome"] not in ("passed", "failed") or not re.fullmatch(r"[0-9a-f]{40}", commit):
        return None
    said = [result["outcome"], f"started {report['started']}"]
    said += [f"{client}: {facts['outcome']}" for client, facts in result.get("clients", {}).items()]
    return {"context": name, "sha": commit, "state": "success" if result["outcome"] == "passed" else "failure",
            "description": "; ".join(said)}
