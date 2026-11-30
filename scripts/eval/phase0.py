#!/usr/bin/env python3
"""Run a task list in one arm of the Phase 0 experiment, and write one row for each run.

  phase0.py SUITE --arm A|B|C --seeds 1,2,3 --out DIR --max-turns N --max-tokens N \\
            --grader-image IMAGE --client-image IMAGE --engine-url URL [--endpoint-url URL]

One run is one task with one seed: a new client container, a new work folder
and the relay of phase0_relay.py between the client and the model. README.md
in this folder tells the rules of a run and the form of the records.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from driver import refused, select
from grading import build_workspace, grade, resolve_image
from phase0_relay import Relay, RelayServer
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
    if refused(problems):
        return 2
    out = Path(args.out).resolve()
    (out / "requests").mkdir(parents=True, exist_ok=True)
    rows = out / "runs.jsonl"
    done = {json.loads(line)["run"] for line in rows.read_text().splitlines()} if rows.exists() else set()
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


def run_context(args, docker) -> tuple:
    """The fields that each row of this command carries, and why the command
    must not start, if it must not."""
    upstream = args.engine_url if args.arm == "A" else args.endpoint_url
    grader_id = resolve_image(args.grader_image, docker)
    client_id = resolve_image(args.client_image, docker)
    problems = []
    if not upstream:
        problems.append("arm A needs --engine-url (the bare engine); arm B or C needs --endpoint-url")
    if not grader_id:
        problems.append(f"docker cannot resolve the grader image {args.grader_image!r}")
    if not client_id:
        problems.append(f"docker cannot resolve the client image {args.client_image!r}")
    context = {"arm": args.arm, "upstream": upstream, "model": args.model,
               "max_turns": args.max_turns, "max_tokens": args.max_tokens,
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
    shutil.rmtree(workspace, ignore_errors=True)  # what a stopped command left
    build_workspace(task, workspace)
    relay = Relay(context["upstream"], os.environ.get(KEY_ENV, ""), seed, args.max_turns, args.max_tokens,
                  lambda: grade(task, workspace, context["grader_image"]["id"], docker))
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="phase0-") as tmp:
        # The socket and the client configuration are outside `out`: the client
        # container gets only its work folder, the socket and its configuration.
        (Path(tmp) / "relay").mkdir()
        write_client_config(Path(tmp) / "config", args)
        server = RelayServer(str(Path(tmp) / "relay" / "sock"), relay)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        container = f"phase0-{run_id}-{os.getpid()}"
        try:
            exits, error = run_client(task.messages, container, workspace, Path(tmp), relay,
                                      context["client_image"]["id"], out / "client" / f"{run_id}.log", docker)
        finally:
            docker(["docker", "rm", "-f", container], capture_output=True, text=True)
            server.shutdown()
            server.server_close()
    final = relay.finish()
    with open(out / "requests" / f"{run_id}.jsonl", "w") as f:
        for record in relay.records:
            f.write(json.dumps(dict(record, run=run_id)) + "\n")
    admitted = [r for r in relay.records if "refused" not in r]
    upstream_errors = sum(r["status"] != 200 for r in admitted)
    if upstream_errors and not error:
        error = f"{upstream_errors} request(s) got an error of the upstream"
    return {"run": run_id, "task": task.id, "kind": task.kind, "lang": task.lang, "seed": seed,
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "wall_s": round(time.time() - started, 1),
            "status": "infra_error" if error else "ok", "error": error,
            "stop": relay.stop or "client_ended",
            "turns": relay.turns, "tokens": relay.tokens,
            "prompt_tokens": sum(r["prompt_tokens"] or 0 for r in admitted),
            "requests": len(relay.records), "side_calls": sum(r["kind"] == "side" for r in admitted),
            "refused_requests": len(relay.records) - len(admitted),
            "requests_without_usage": sum(r["completion_tokens"] is None for r in admitted),
            "messages_sent": len(exits), "client_exits": exits,
            "grade": final.outcome, "grade_reason": final.reason, "grade_output": final.output,
            "grader_errors": relay.grader_errors,
            "requests_file": f"requests/{run_id}.jsonl"}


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
            if relay.stop:  # the limit of the run is reached: no more work
                break
            p = docker(message_argv(container, message, first=not exits), capture_output=True, text=True)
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
    ap.add_argument("--max-turns", type=int, required=True, help="work requests of one run")
    ap.add_argument("--max-tokens", type=int, required=True, help="generated tokens of one run")
    ap.add_argument("--grader-image", required=True, help="the sandbox image that graders run in")
    ap.add_argument("--client-image", required=True, help="built from scripts/eval/phase0-client")
    ap.add_argument("--engine-url", default="", help="the bare engine, for arm A")
    ap.add_argument("--endpoint-url", default="", help="the endpoint under test, for arm B or C")
    ap.add_argument("--tasks", default="", help="comma-separated task ids; default all")
    ap.add_argument("--model", default="default", help="the model name that the client sends")
    ap.add_argument("--context-tokens", type=int, default=32768, help="the context limit in the client configuration")
    ap.add_argument("--output-tokens", type=int, default=4096, help="the output limit in the client configuration")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
