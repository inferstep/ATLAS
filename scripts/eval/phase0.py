#!/usr/bin/env python3
"""Run a task list in one arm of the Phase 0 experiment, and write one row for each run.

  phase0.py SUITE --arm A|B|C --seeds 1,2,3 --out DIR \\
            --grader-image IMAGE --client-image IMAGE --engine-url URL \\
            [--endpoint-url URL --engine-door HOST:PORT]

One run is one task with one seed: an engine with an empty cache, a new client
container, a new work folder and the relay of phase0_relay.py between the client and the model. README.md
in this folder tells the rules of a run and the form of the records.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from driver import refused, select
from grading import FAIL, PASS, build_workspace, check_controls, grade, resolve_image
from phase0_relay import ENGINE_CALL, OPEN, EngineDoor, Relay, RelayServer
from run_context import driver_identity
from suite import SuiteError, load_suite, suite_digest

KEY_ENV = "PHASE0_API_KEY"  # the key of the engine or the endpoint, if it needs one
CLIENT_PORT = 8080          # where forward.js listens in the client container


def main(argv=None, docker=subprocess.run) -> int:
    args = parse_args(argv)
    try:
        tasks = select(load_suite(Path(args.suite)), args.tasks)
    except SuiteError as e:
        return 2 if refused([str(e)]) else 0
    context, problems = run_context(args, docker)
    # A run id is a file name and the name of a folder that the command removes.
    problems += [f"task id {t.id!r} is not one folder name" for t in tasks
                 if Path(t.id).name != t.id or t.id in ("", "..")]
    problems += [f"task {t.id} has no limit_calls or no limit_tokens in its task.json" for t in tasks
                 if t.limit_calls is None or t.limit_tokens is None]
    if len(set(args.seeds)) != len(args.seeds) or len({t.id for t in tasks}) != len(tasks):
        problems.append("a seed or a task is two times in the command: each task and seed is one run")
    if refused(problems):
        return 2
    out = Path(args.out).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)  # the private folder of the records
    folder = os.open(out, os.O_RDONLY)
    try:
        return run_all(tasks, args, context, out, folder, docker)
    finally:
        os.close(folder)  # this ends the lock


def run_all(tasks: list, args, context: dict, out: Path, folder: int, docker) -> int:
    """Do each run that has no row. The command holds a lock on the output
    folder from before it reads the rows to its last write: two commands on
    one folder would do the same run and write over each other's records."""
    try:
        fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        refused([f"another command writes into {out}: wait for it, or use a new --out"])
        return 2
    done, problems = runs_done(out, context)
    if refused(problems):
        return 2
    # The task specification: a task whose check fails a control gets no run.
    if refused([p for t in tasks for p in check_controls(t, context["grader_image"]["id"], docker)]):
        return 2
    rows = out / "runs.jsonl"
    for seed in args.seeds:
        for task in tasks:
            run_id = f"{task.id}-{args.arm}-s{seed}"
            if run_id in done:  # a command that starts again continues after the last row
                continue
            row = dict(context, **run_one(task, seed, run_id, args, context, out, docker))
            with open(rows, "a") as f:
                f.write(json.dumps(row) + "\n")
            print(f"{run_id}: {row['status']} / {row['stop']} / {row['grade']}", flush=True)
    return 0


def runs_done(out: Path, context: dict) -> tuple:
    """Give (the run ids that have a row, why the command must not write
    into this folder, if it must not)."""
    rows = out / "runs.jsonl"
    old = [json.loads(line) for line in rows.read_text().splitlines()] if rows.exists() else []
    changed = sorted({key for row in old for key in context if row.get(key) != context[key]})
    problems = []
    if out.stat().st_mode & 0o077:
        problems.append(f"{out} is open to other users, and the records are private: chmod 700 it")
    if changed:
        problems.append(f"{rows} has rows of a command with other settings ({', '.join(changed)}): use a new --out")
    if not problems:
        (out / "requests").mkdir(exist_ok=True)
    return {row["run"] for row in old}, problems


def run_context(args, docker) -> tuple:
    """The fields that each row of this command carries, and why the command
    must not start, if it must not."""
    upstream = args.engine_url if args.arm == "A" else args.endpoint_url
    grader_id = resolve_image(args.grader_image, docker)
    client_id = resolve_image(args.client_image, docker)
    problems = []
    if args.arm != "A" and not (upstream and args.engine_door):
        problems.append("arm B or C needs --endpoint-url and --engine-door")
    if not grader_id:
        problems.append(f"docker cannot resolve the grader image {args.grader_image!r}")
    if not client_id:
        problems.append(f"docker cannot resolve the client image {args.client_image!r}")
    context = {"arm": args.arm, "upstream": upstream, "engine": args.engine_url, "model": args.model,
               "context_tokens": args.context_tokens, "output_tokens": args.output_tokens,
               "suite_sha256": suite_digest(Path(args.suite)),
               "grader_image": {"ref": args.grader_image, "id": grader_id},
               "client_image": {"ref": args.client_image, "id": client_id},
               "driver": driver_identity(docker)}
    return context, problems


def run_one(task, seed: int, run_id: str, args, context: dict, out: Path, docker) -> dict:
    """One run: a new work folder, the client in a new container, the grade.
    The row of a run that the harness could not complete has the status
    "infra_error", so each attempted run has one row."""
    workspace = out / "workspaces" / run_id
    key = os.environ.get(KEY_ENV, "")
    relay = Relay(context["upstream"], key, seed, task.limit_calls, task.limit_tokens,
                  lambda: grade(task, workspace, context["grader_image"]["id"], docker), task.obligations,
                  engine_url="" if args.arm == "A" else args.engine_url)
    started = time.time()
    exits, error = [], ""
    try:
        shutil.rmtree(workspace, ignore_errors=True)  # what a stopped command left
        if workspace.exists():
            raise OSError(f"the old work folder {workspace} cannot be removed")
        build_workspace(task, workspace)
        messages = task.messages  # read before the client starts: a message can be no UTF-8 text
        if any("\0" in message for message in messages):
            raise ValueError("a message of the task has a null character, so it cannot be a command argument")
        clear_engine(args.engine_url.rstrip("/"), key if args.arm == "A" else "")
        with tempfile.TemporaryDirectory(prefix="phase0-") as tmp:
            # The socket and the client configuration are outside `out`: the client
            # container gets only its work folder, the socket and its configuration.
            (Path(tmp) / "relay").mkdir()
            write_client_config(Path(tmp) / "config", args)
            container = f"phase0-{run_id}-{os.getpid()}"
            doors = open_doors(relay, Path(tmp) / "relay" / "sock", args)
            try:
                exits, error = run_client(messages, container, workspace, Path(tmp), relay,
                                          context["client_image"]["id"], out / "client" / f"{run_id}.log", docker)
            finally:
                for door in doors:
                    door.shutdown()
                    door.server_close()
                docker(["docker", "rm", "-f", container], capture_output=True, text=True)
    except (OSError, ValueError, subprocess.SubprocessError) as e:  # UnicodeError is a ValueError
        error = f"{type(e).__name__}: {e}"  # a local fault of one run must not stop the runs after it
    final = relay.finish(client_broke=bool(error))
    with open(out / "requests" / f"{run_id}.jsonl", "w") as f:
        for record in relay.records:
            f.write(json.dumps(dict(record, run=run_id)) + "\n")
    # A request that was in flight when the client broke is "unfinished": it has no reply fields.
    admitted = [r for r in relay.records if "refused" not in r]
    without_usage, upstream_errors, fault = count_faults(admitted)
    error = error or fault
    # "check" is what the check said of the final work folder. "grade" is a pass only for a delivered run.
    undelivered = not_delivered(relay.tokens, task, len(exits)) if final["outcome"] == PASS else ""
    return {"run": run_id, "task": task.id, "kind": task.kind, "lang": task.lang, **task.metadata, "seed": seed,
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "wall_s": round(time.time() - started, 1),
            "status": "infra_error" if error else "ok", "error": error,
            "stop": relay.stop or "client_ended",
            "limit_calls": task.limit_calls, "limit_tokens": task.limit_tokens,
            "calls": relay.calls, "tokens": relay.tokens,
            "prompt_tokens": sum(r.get("prompt_tokens") or 0 for r in admitted),
            "requests": len(relay.records), "side_calls": sum(r["kind"] == "side" for r in admitted),
            "engine_calls": sum(r["kind"] == ENGINE_CALL for r in admitted),
            "refused_requests": len(relay.records) - len(admitted),
            "requests_without_usage": without_usage, "upstream_errors": upstream_errors,
            "messages": task.message_count, "messages_sent": len(exits), "client_exits": exits,
            "check": final["outcome"], "check_reason": final["reason"],
            "grade": FAIL if undelivered else final["outcome"], "grade_reason": undelivered or final["reason"],
            "grade_output": final["output"],
            "grader_errors": relay.grader_errors,
            "requests_file": f"requests/{run_id}.jsonl"}


def open_doors(relay: Relay, sock: Path, args) -> list:
    """The servers of one run, started: in arm B or C the engine door, where the
    endpoint sends its model calls, and then the socket of the client."""
    doors = [] if args.arm == "A" else [EngineDoor(args.engine_door, relay)]
    doors.append(RelayServer(str(sock), relay))
    for door in doors:
        threading.Thread(target=door.serve_forever, daemon=True).start()
    return doors


def not_delivered(tokens: int, task, messages_sent: int) -> str:
    """Why a run whose final work folder passes the check is not delivered, or
    "". These are the rules of the task specification: a run outside its limits
    is not delivered, and the obligations of a message that the client did not
    get count as not met."""
    if tokens > task.limit_tokens:
        return f"the run used {tokens} tokens, and its limit is {task.limit_tokens}"
    if messages_sent < task.message_count:
        return f"the client got {messages_sent} of the {task.message_count} messages of the task"
    return ""


def count_faults(admitted: list) -> tuple:
    """(the model calls with no valid token count, the requests with no reply or an
    error reply, what makes the run not valid or ""). The records decide this:
    relay.stop can name a limit that stopped the run before."""
    model_calls = [r for r in admitted if "call" in r]
    without_usage = sum(not r.get("usage_valid") for r in model_calls)
    over_allowance = sum((r.get("completion_tokens") or 0) > r["allowance"] for r in model_calls)
    upstream_errors = sum(r.get("status") != 200 for r in admitted)
    fault = ""
    if without_usage:
        fault = "a reply of the model had no valid token count, so the token limit could not be applied"
    elif over_allowance:
        fault = "a reply of the model reported more tokens than the relay permitted"
    elif upstream_errors:
        fault = f"{upstream_errors} request(s) got no reply or an error reply from the model"
    return without_usage, upstream_errors, fault


def clear_engine(engine_url: str, key: str) -> None:
    """Erase the cache of each slot of the engine (llama-server), so that no run
    starts with the cache of the run before. The engine permits this only when
    it was started with --slot-save-path. A failure raises OSError or ValueError."""
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    with OPEN(urllib.request.Request(f"{engine_url}/props", headers=headers), timeout=60) as reply:
        props = json.load(reply)
    slots = props.get("total_slots") if isinstance(props, dict) else None
    if type(slots) is not int or slots < 1:
        raise ValueError(f"the engine names no slots in /props, so their cache cannot be erased: {slots!r}")
    for slot in range(slots):
        erase = urllib.request.Request(f"{engine_url}/slots/{slot}?action=erase", data=b"", headers=headers)
        with OPEN(erase, timeout=60):
            pass  # A status that is not 2xx raises. The body of the reply has no use.


def run_client(messages: list, container: str, workspace: Path, tmp: Path, relay: Relay,
               image: str, log: Path, docker) -> tuple:
    """Send the messages of the task into one client session, each one after the
    reply to the one before. Give (the exit code of each message, an error or "")."""
    started = docker(client_argv(container, workspace, tmp, image), capture_output=True, text=True)
    if started.returncode != 0:
        return [], f"the client container did not start: {(started.stderr or '').strip()[:300]}"
    log.parent.mkdir(parents=True, exist_ok=True)
    exits = []
    with open(log, "w") as transcript:
        for message in messages:
            relay.wait_until_idle()  # a side call in flight can use the last tokens of the run
            relay.stop = relay.stop or relay.limit_reached()
            if relay.stop:  # no call or no token is left: no more work
                break
            relay.message = len(exits) + 1  # the grade of a request tests the obligations up to this message
            p = docker(message_argv(container, message, first=not exits),
                       capture_output=True, text=True, errors="replace")
            transcript.write(f"{p.stdout or ''}\n[stderr]\n{p.stderr or ''}\n[exit {p.returncode}]\n")
            exits.append(p.returncode)
            if p.returncode != 0:
                return exits, f"the client exited {p.returncode} on message {len(exits)}"
    return exits, ""


def client_argv(container: str, workspace: Path, tmp: Path, image: str) -> list:
    """A new container for one run: no network, the caller's uid, and three
    mounts only. Its main process is forward.js: the door to the relay's socket."""
    return ["docker", "run", "-d", "--name", container, "--network", "none",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{workspace}:/workspace", "-v", f"{tmp / 'relay'}:/relay",
            "-v", f"{tmp / 'config'}:/config:ro",
            "-e", "HOME=/tmp", "-e", "XDG_CONFIG_HOME=/config", image]


def message_argv(container: str, message: str, first: bool) -> list:
    """One user message to the client, in the work folder. PWD is set too: a
    process that docker starts has no shell that sets it."""
    return (["docker", "exec", "-w", "/workspace", "-e", "PWD=/workspace", container,
             "opencode", "run", "--standalone", "--auto"]
            + ([] if first else ["--continue"]) + ["--", message])


def write_client_config(config_home: Path, args) -> None:
    """The client configuration is the same in each arm: the model is at the
    relay. The key in it is a placeholder; the relay holds the real key."""
    config = {"$schema": "https://opencode.ai/config.json", "model": f"phase0/{args.model}",
              "provider": {"phase0": {
                  "npm": "@ai-sdk/openai-compatible", "name": "Phase 0",
                  "options": {"baseURL": f"http://127.0.0.1:{CLIENT_PORT}/v1", "apiKey": "phase0"},
                  "models": {args.model: {"name": args.model, "limit": {
                      "context": args.context_tokens, "output": args.output_tokens}}}}}}
    (config_home / "opencode").mkdir(parents=True)
    (config_home / "opencode" / "opencode.json").write_text(json.dumps(config, indent=1))


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("suite")
    ap.add_argument("--arm", choices=("A", "B", "C"), required=True)
    ap.add_argument("--seeds", required=True, type=lambda s: [int(x) for x in s.split(",")],
                    help="comma-separated; one run for each task and seed")
    ap.add_argument("--out", required=True, help="the folder of the rows and the private records")
    ap.add_argument("--grader-image", required=True, help="the sandbox image that graders run in")
    ap.add_argument("--client-image", required=True, help="built from scripts/eval/phase0-client")
    ap.add_argument("--engine-url", required=True,
                    help="the bare engine: the model of arm A, and the cache that each run starts empty in each arm")
    ap.add_argument("--endpoint-url", default="", help="the endpoint under test, for arm B or C")
    ap.add_argument("--engine-door", default="",
                    help="arm B or C: HOST:PORT where the relay listens; the endpoint must use it as its engine")
    ap.add_argument("--tasks", default="", help="comma-separated task ids; default all")
    ap.add_argument("--model", default="default", help="the model name that the client sends")
    ap.add_argument("--context-tokens", type=int, default=32768, help="the context limit in the client configuration")
    ap.add_argument("--output-tokens", type=int, default=4096, help="the output limit in the client configuration")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
