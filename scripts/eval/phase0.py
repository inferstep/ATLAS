#!/usr/bin/env python3
"""Run a task list in one arm of the Phase 0 experiment, and write one row for each run.

  phase0.py SUITE --arm A|B|C|both --seeds 1,2,3 --out DIR \\
            --grader-image IMAGE --client-image IMAGE --engine-url URL \\
            [--endpoint-url URL (--engine-door HOST:PORT | --no-engine-door)] \\
            [--client-label LABEL]

With --arm both, the command runs arm A and arm B of each task and seed, one
directly after the other, and writes the records of arm A into DIR/A and of
arm B into DIR/B. The first, third and each later odd seed in --seeds starts
with arm A. The second, fourth and each later even seed starts with arm B.

One run is one task with one seed: an engine with an empty cache, a new client
container, a new work folder and the relay of phase0_relay.py between the client and the model. README.md
in this folder tells the rules of a run and the form of the records.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import fcntl
import hashlib
import http.client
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
from grading import FAIL, PASS, RunChecks, build_workspace, check_controls, copy_to_grade, resolve_image
from phase0_relay import CALL_LIMIT, ENGINE_CALL, OPEN, TOKEN_LIMIT, EngineDoor, Relay, RelayServer, gpu_seconds
from run_context import driver_identity
from suite import SuiteError, load_suite, suite_digest

KEY_ENV = "PHASE0_API_KEY"  # the key of the engine or the endpoint, if it needs one
CLIENT_PORT = 8080          # where forward.js listens in the client container
CLIENT_MOUNT = "/phase0-client"  # where the container of a task with its own image has the files of --client-image
WORK_FOLDER = "/workspace"  # where the client works, for a task with no work_folder
UNVERIFIED = "unverified"   # the grade of a run that the harness could not measure
# --generated-token-budget: size group -> the limits of a run. docs/reports/4.0/generated-token-budget.md
# gives the rule for these values.
GENERATED_TOKEN_LIMITS = {
    "short": {"limit_calls": 36, "limit_tokens": 13_000},
    "medium": {"limit_calls": 64, "limit_tokens": 16_000},
    "long": {"limit_calls": 120, "limit_tokens": 25_000},
}


@dataclasses.dataclass
class Arm:
    """One arm of the command."""
    args: argparse.Namespace  # the arguments of a command for this arm alone, and its key
    context: dict             # the fields that each row of the arm carries
    out: Path                 # the private folder of its rows and records


def main(argv=None, docker=subprocess.run) -> int:
    args = parse_args(argv)
    try:
        tasks = select(load_suite(Path(args.suite)), args.tasks)
    except SuiteError as e:
        return 2 if refused([str(e)]) else 0
    arms, problems = [], []
    for arm_args in arguments_of_arms(args):
        context, arm_problems = run_context(arm_args, docker)
        arms.append(Arm(arm_args, context, Path(arm_args.out).resolve()))
        problems += [p for p in arm_problems if p not in problems]  # both arms can have the same problem
    if args.generated_token_budget:
        problems += [f"task {t.id} has the stratum {t.metadata['stratum']!r}, and --generated-token-budget needs one of "
                     f"{', '.join(GENERATED_TOKEN_LIMITS)}, or limit_generated_tokens in its task.json" for t in tasks
                     if t.limit_generated_tokens is None and t.metadata["stratum"] not in GENERATED_TOKEN_LIMITS]
        tasks = [dataclasses.replace(t, **generated_token_limits(t)) for t in tasks]
    problems += [f"docker does not have the image {image} of task {t.id}" for t in tasks
                 for image in (t.image, t.grader_image) if image and not resolve_image(image, docker)]
    # A run id is a file name and the name of a folder that the command removes.
    problems += [f"task id {t.id!r} is not one folder name" for t in tasks
                 if Path(t.id).name != t.id or t.id in ("", "..")]
    problems += [f"task {t.id} has no limit_calls or no limit_tokens in its task.json" for t in tasks
                 if t.limit_calls is None or t.limit_tokens is None]
    if len(set(args.seeds)) != len(args.seeds) or len({t.id for t in tasks}) != len(tasks):
        problems.append("a seed or a task is two times in the command: each task and seed is one run")
    if refused(problems):
        return 2
    for arm in arms:
        arm.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with contextlib.ExitStack() as files:
        folders = [files.enter_context(LockFile(arm.out, os.O_RDONLY)) for arm in arms]
        engine = files.enter_context(LockFile(engine_lock_file(args.engine_url), os.O_RDWR | os.O_CREAT))
        return run_all(tasks, arms, folders, engine, docker)


def generated_token_limits(task) -> dict:
    """The limits of a run with --generated-token-budget. The limit in task.json goes
    before the table, and limit_calls of the task then stays."""
    if task.limit_generated_tokens is not None:
        return {"limit_tokens": task.limit_generated_tokens}
    return GENERATED_TOKEN_LIMITS.get(task.metadata["stratum"], {})


class LockFile:
    """An open file or folder for a lock. The close at the end of the command ends the lock."""

    def __init__(self, path: Path, flags: int):
        self.file = os.open(path, flags, 0o600)

    def __enter__(self) -> int:
        return self.file

    def __exit__(self, *_error):
        os.close(self.file)


def arguments_of_arms(args) -> list:
    """The arguments of each arm that the command runs. With --arm both, the key is
    for the endpoint of arm B, so the bare engine of arm A gets no key."""
    key = os.environ.get(KEY_ENV, "")
    if args.arm != "both":
        return [argparse.Namespace(**{**vars(args), "key": key})]
    return [argparse.Namespace(**{**vars(args), "arm": "A", "out": Path(args.out) / "A", "key": ""}),
            argparse.Namespace(**{**vars(args), "arm": "B", "out": Path(args.out) / "B", "key": key})]


def engine_lock_file(engine_url: str) -> Path:
    """The file whose lock says that a command uses this engine. Each run must
    start with an empty engine cache, and a second command would fill it or erase it.
    shortcut: the lock holds for the commands of one user on one host and for one spelling of the URL,
    upgrade to a lock at the engine if commands run from two hosts."""
    name = hashlib.sha256(engine_url.rstrip("/").encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"phase0-engine-{name}.lock"


def lock(file: int) -> bool:
    """Take the lock of an open file or folder. False: another command holds it."""
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def run_all(tasks: list, arms: list, folders: list, engine: int, docker) -> int:
    """Do each run that has no row. The command holds a lock on each output
    folder from before it reads the rows to its last write: two commands on
    one folder would do the same run and write over each other's records. It
    holds a lock on the engine for the same time."""
    problems = [f"another command writes into {arm.out}: wait for it, or use a new --out"
                for arm, folder in zip(arms, folders) if not lock(folder)]
    if not problems and not lock(engine):
        problems = [f"another command uses the engine {arms[0].args.engine_url}: wait for it, or use another engine"]
    if refused(problems):
        return 2
    done = set()
    for arm in arms:
        arm_done, arm_problems = runs_done(arm.out, arm.context)
        done |= arm_done
        problems += arm_problems
    if refused(problems):
        return 2
    runs = runs_to_do(tasks, arms, done)
    # The task specification: a task whose check fails a control gets no run.
    # A command that continues checks the controls only of the tasks that still
    # have a run with no row.
    waiting = {task.id for _, task, _, _ in runs}
    if refused([p for t in tasks if t.id in waiting
                for p in check_controls(t, arms[0].context["grader_image"]["id"], docker)]):
        return 2
    for run_id, task, seed, arm in runs:
        row = dict(arm.context, **run_one(task, seed, run_id, arm.args, arm.context, arm.out, docker))
        with open(arm.out / "runs.jsonl", "a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{run_id}: {row['status']} / {row['stop']} / {row['grade']}", flush=True)
    return 0


def runs_to_do(tasks: list, arms: list, done: set) -> list:
    """The runs with no row, in order: (run id, task, seed, arm). The second seed
    starts with the last arm, the third with the first arm, and so on, so that a
    slow change of the machine meets both arms."""
    runs = []
    for place, seed in enumerate(arms[0].args.seeds):
        arms_in_order = arms if place % 2 == 0 else arms[::-1]
        runs += [(f"{task.id}-{arm.args.arm}-s{seed}", task, seed, arm) for task in tasks for arm in arms_in_order]
    return [run for run in runs if run[0] not in done]


def runs_done(out: Path, context: dict) -> tuple:
    """Give (the run ids that have a row, why the command must not write
    into this folder, if it must not)."""
    rows = out / "runs.jsonl"
    # A command that was stopped can leave a part of a row at the end, with no line end.
    complete, _, part = (rows.read_bytes() if rows.exists() else b"").rpartition(b"\n")
    old, problems = complete_rows(rows, complete)
    changed = sorted({key for row in old for key in context if row.get(key) != context[key]})
    if out.stat().st_mode & 0o077:
        problems.append(f"{out} is open to other users, and the records are private: chmod 700 it")
    if changed:
        problems.append(f"{rows} has rows of a command with other settings ({', '.join(changed)}): use a new --out")
    if problems:  # a refused folder does not change
        return set(), problems
    if part:
        print(f"{rows}: removed the part of a row that a stopped command left; its run starts again", file=sys.stderr)
        os.truncate(rows, rows.stat().st_size - len(part))
    (out / "requests").mkdir(exist_ok=True)
    return {row["run"] for row in old}, problems


def complete_rows(rows: Path, complete: bytes) -> tuple:
    """Give (the rows of the complete lines of the file, the problems of the
    file). A line that is no row is a damaged file: the command must not continue it."""
    try:
        old = [json.loads(line) for line in complete.decode().splitlines()]
    except ValueError:  # also bytes that are no UTF-8 text
        old = [None]
    if all(isinstance(row, dict) and "run" in row for row in old):
        return old, []
    return [], [f"{rows} has a line that is no row of a run: repair the file, or use a new --out"]


def run_context(args, docker) -> tuple:
    """The fields that each row of this command carries, and why the command
    must not start, if it must not."""
    upstream = args.engine_url if args.arm == "A" else args.endpoint_url
    grader_id = resolve_image(args.grader_image, docker)
    client_id = resolve_image(args.client_image, docker)
    problems = []
    if args.no_engine_door and (args.arm == "A" or args.engine_door):
        problems.append("--no-engine-door is for arm B or C, and not with --engine-door or for both")
    elif args.arm != "A" and not (upstream and (args.engine_door or args.no_engine_door)):
        problems.append("arm B, C or both needs --endpoint-url and --engine-door, or --endpoint-url and --no-engine-door")
    if not grader_id:
        problems.append(f"docker cannot resolve the grader image {args.grader_image!r}")
    if not client_id:
        problems.append(f"docker cannot resolve the client image {args.client_image!r}")
    context = {"arm": args.arm, "upstream": upstream, "engine": args.engine_url, "engine_door": engine_door(args),
               "model": args.model,
               "context_tokens": args.context_tokens, "output_tokens": args.output_tokens,
               "budget": "generated_tokens" if args.generated_token_budget else "all_tokens",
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
    checks = RunChecks()
    relay = Relay(context["upstream"], args.key, seed, task.limit_calls, task.limit_tokens, args.output_tokens,
                  lambda: copy_to_grade(task, workspace, context["grader_image"]["id"], docker, checks),
                  task.obligations,
                  engine_url=args.engine_url if engine_door(args) else "",
                  generated_only=args.generated_token_budget)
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
        clear_engine(args.engine_url.rstrip("/"), args.key if args.arm == "A" else "")
        with tempfile.TemporaryDirectory(prefix="phase0-") as tmp:
            # The socket and the client configuration are outside `out`: the client
            # container gets only its work folder, the socket and its configuration.
            (Path(tmp) / "relay").mkdir()
            write_client_config(Path(tmp) / "config", args)
            container = f"phase0-{run_id}-{os.getpid()}"
            doors = open_doors(relay, Path(tmp) / "relay" / "sock", args)
            try:
                error = run_client(messages, exits, container, workspace, Path(tmp), relay,
                                   context["client_image"]["id"], out / "client" / f"{run_id}.log", docker,
                                   args.client_label, task.image, task.work_folder or WORK_FOLDER)
                # The doors stay open until each request has its reply: in arm B
                # or C, the endpoint still makes calls at the engine door for it.
                relay.close(client_broke=bool(error))
            finally:
                for door in doors:
                    door.shutdown()
                    door.server_close()
                docker(["docker", "rm", "-f", container], capture_output=True, text=True)
    # UnicodeError is a ValueError. HTTPException: the engine gave a reply that is no HTTP.
    except (OSError, ValueError, subprocess.SubprocessError, http.client.HTTPException) as e:
        error = f"{type(e).__name__}: {e}"  # a local fault of one run must not stop the runs after it
    checks.reuse = False  # the grade of the run always comes from a grader that ran on the final work folder
    final = relay.finish(client_broke=True)  # it closes the run only if a fault came before close()
    with open(out / "requests" / f"{run_id}.jsonl", "w") as f:
        for record in relay.records:
            f.write(json.dumps(dict(record, run=run_id)) + "\n")
    # A request that was in flight when the client broke is "unfinished": it has no reply fields.
    admitted = [r for r in relay.records if "refused" not in r]
    without_usage, upstream_errors, fault = count_faults(admitted)
    error = error or fault
    # "check" is what the check said of the final work folder. "grade" is a pass only for a delivered run.
    grade, grade_reason = delivery(final, error, relay.budget_tokens, task, len(exits))
    return {"run": run_id, "task": task.id, "kind": task.kind, "lang": task.lang, **task.metadata, "seed": seed,
            "task_image": task.image, "work_folder": task.work_folder,
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "wall_s": round(time.time() - started, 1),
            "status": "infra_error" if error else "ok", "error": error,
            "stop": relay.stop or "client_ended",
            "limit_calls": task.limit_calls, "limit_tokens": task.limit_tokens,
            "calls": relay.calls, "tokens": relay.tokens,
            "prompt_tokens": sum(r.get("prompt_tokens") or 0 for r in admitted),
            "generated_tokens": sum(r.get("completion_tokens") or 0 for r in admitted),
            "gpu_s": gpu_seconds(admitted),
            "requests": len(relay.records), "side_calls": sum(r["kind"] == "side" for r in admitted),
            "engine_calls": sum(r["kind"] == ENGINE_CALL for r in admitted),
            "refused_requests": len(relay.records) - len(admitted),
            "requests_without_usage": without_usage, "upstream_errors": upstream_errors,
            "context_refusals": sum("call" in r and r.get("context_refused", False) for r in admitted),
            "messages": task.message_count, "messages_sent": len(exits), "client_exits": exits,
            "grader_state": final["grader_state"], "check": final["check"], "check_reason": final["reason"],
            "grade": grade, "grade_reason": grade_reason, "grade_output": final["output"],
            "obligations": len(task.obligations),
            "obligations_met": obligations_met(task, final["output"], len(exits)),
            "grader_errors": relay.grader_errors,
            **checks.totals(),
            "requests_file": f"requests/{run_id}.jsonl"}


def engine_door(args) -> bool:
    """True when the endpoint of arm B, C or both makes its model calls at the engine door of the relay.
    Without the door, the relay counts each client request as one model call, as in arm A."""
    return args.arm != "A" and not args.no_engine_door


def open_doors(relay: Relay, sock: Path, args) -> list:
    """The servers of one run, started: the engine door, where the endpoint
    sends its model calls, if the run has one, and then the socket of the client."""
    doors = [EngineDoor(args.engine_door, relay)] if engine_door(args) else []
    doors.append(RelayServer(str(sock), relay))
    for door in doors:
        threading.Thread(target=door.serve_forever, daemon=True).start()
    return doors


def delivery(final: dict, error: str, tokens: int, task, messages_sent: int) -> tuple:
    """(the grade of the run, its reason). The check of the final work folder
    gives the grade, with two exceptions. A run that the harness could not
    measure is "unverified": the check alone cannot say that it is delivered.
    A run whose check passes is not delivered by the rules of the task
    specification when it is outside its token limit, or when the client did
    not get each message: the obligations of that message count as not met."""
    if error:
        return UNVERIFIED, error
    if final["outcome"] != PASS:
        return final["outcome"], final["reason"]
    if tokens > task.limit_tokens:
        return FAIL, f"the run used {tokens} tokens, and its limit is {task.limit_tokens}"
    if messages_sent < task.message_count:
        return FAIL, f"the client got {messages_sent} of the {task.message_count} messages of the task"
    return PASS, final["reason"]


def obligations_met(task, check_output: str, messages_sent: int) -> int:
    """How many obligations of the task the final work folder meets, by the
    lines of the check. An obligation of a message that the client did not get counts as not met."""
    lines = {line.strip() for line in check_output.splitlines()}
    return sum(o["message"] <= messages_sent and f"{o['name']}: met" in lines for o in task.obligations)


def count_faults(admitted: list) -> tuple:
    """(the model calls with no valid token count, the requests with no reply or an
    error reply that is no context refusal, what makes the run not valid or ""). The records decide this:
    relay.stop can name a limit that stopped the run before."""
    model_calls = [r for r in admitted if "call" in r]
    without_usage = sum(not r.get("usage_valid") for r in model_calls)
    over_allowance = sum((r.get("completion_tokens") or 0) > r["allowance"] for r in model_calls)
    upstream_errors = sum(r.get("status") != 200 and not r.get("context_refused") for r in admitted)
    fault = ""
    if any(r.get("uncounted") for r in admitted):
        fault = ("the endpoint answered a request with no call at the engine door, so the relay could not count: "
                 "set --engine-door as the engine of the endpoint")
    elif without_usage:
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


# The last line of OpenCode 2.2.7 when it stops because it cannot use a reply.
UNUSABLE_REPLY_ERRORS = (
    "Compaction summary did not match the required template",
    "Compaction summary reached the output token limit",
    "Response still truncated after two output token limit continuations",
)


def run_client(messages: list, exits: list, container: str, workspace: Path, tmp: Path, relay: Relay,
               image: str, log: Path, docker, label: str | None = None, task_image: str | None = None,
               work_folder: str = WORK_FOLDER) -> str:
    """Send the messages of the task into one client session, each one after the
    reply to the one before. Add the exit code of each message to `exits` when
    the message ends, so a later fault does not lose it. Give an error or ""."""
    started = docker(client_argv(container, workspace, tmp, image, label, task_image, work_folder),
                     capture_output=True, text=True)
    if started.returncode != 0:
        return f"the client container did not start: {(started.stderr or '').strip()[:300]}"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as transcript:
        for number, message in enumerate(messages, 1):
            relay.wait_until_idle()  # a side call in flight can use the last tokens of the run
            relay.stop = relay.stop or relay.limit_reached()
            if relay.stop:  # no call or no token is left: no more work
                break
            relay.message = number  # the grade of a request tests the obligations up to this message
            try:
                p = docker(message_argv(container, message, first=number == 1, task_image=task_image,
                                        work_folder=work_folder),
                           capture_output=True, text=True, errors="replace")
            except (OSError, subprocess.SubprocessError) as e:
                transcript.write(f"[message {number} did not start: {e}]\n")
                return f"the client did not start on message {number}: {type(e).__name__}: {e}"
            transcript.write(f"{p.stdout or ''}\n[stderr]\n{p.stderr or ''}\n[exit {p.returncode}]\n")
            exits.append(p.returncode)
            if p.returncode != 0:
                if limit_ended_client(p, relay):
                    break
                return f"the client exited {p.returncode} on message {number}"
    return ""


def limit_ended_client(result, relay: Relay) -> bool:
    """OpenCode exits with an error when the limit of the run refuses or cuts a reply that it needs.
    With tokens left, the output limit of one request cut the reply. That is no limit of the run."""
    if result.returncode != 1 or not (result.stderr or "").rstrip().endswith(UNUSABLE_REPLY_ERRORS):
        return False
    if relay.stop in ("", TOKEN_LIMIT) and relay.budget_tokens >= relay.limit_tokens:
        relay.stop = TOKEN_LIMIT  # the reply with the last token came before a refusal could set it
        return True
    last_work = next((r for r in reversed(relay.records) if r["kind"] == "work"), {})
    return relay.stop == CALL_LIMIT and (last_work.get("refused") == CALL_LIMIT or bool(last_work.get("withheld")))


def client_argv(container: str, workspace: Path, tmp: Path, image: str, label: str | None = None,
                task_image: str | None = None, work_folder: str = WORK_FOLDER) -> list:
    """A new container for one run: no network, the caller's uid, and three
    mounts only. Its main process is forward.js: the door to the relay's socket.
    A caller that gives a label can find and remove the container after a stop.
    A task with its own image runs in that image, and the client image `image` is then
    one more mount, with its rg at a place that each PATH has. Docker mounts an image read-only."""
    program = [image]
    if task_image:
        program = ["--mount", f"type=image,source={image},target={CLIENT_MOUNT}",
                   "--mount", f"type=image,source={image},target=/usr/local/bin/rg,image-subpath=usr/local/bin/rg",
                   "--entrypoint", f"{CLIENT_MOUNT}/usr/local/bin/node", task_image, f"{CLIENT_MOUNT}/forward.js"]
    return ["docker", "run", "-d", "--name", container, *(["--label", label] if label else []), "--network", "none",
            "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{workspace}:{work_folder}", "-v", f"{tmp / 'relay'}:/relay",
            "-v", f"{tmp / 'config'}:/config:ro",
            "-e", "HOME=/tmp", "-e", "XDG_CONFIG_HOME=/config", *program]


def message_argv(container: str, message: str, first: bool, task_image: str | None = None,
                 work_folder: str = WORK_FOLDER) -> list:
    """One user message to the client, in the work folder. PWD is set too: a
    process that docker starts has no shell that sets it."""
    opencode = f"{CLIENT_MOUNT}/opt/phase0-client/node_modules/.bin/opencode" if task_image else "opencode"
    return (["docker", "exec", "-w", work_folder, "-e", f"PWD={work_folder}", container,
             opencode, "run", "--standalone", "--auto"]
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
    ap.add_argument("--arm", choices=("A", "B", "C", "both"), required=True)
    ap.add_argument("--seeds", required=True, type=lambda s: [int(x) for x in s.split(",")],
                    help="comma-separated; one run for each task and seed")
    ap.add_argument("--out", required=True, help="the folder of the rows and the private records")
    ap.add_argument("--grader-image", required=True, help="the sandbox image that graders run in")
    ap.add_argument("--client-image", required=True, help="built from scripts/eval/phase0-client")
    ap.add_argument("--engine-url", required=True,
                    help="the bare engine: the model of arm A, and the cache that each run starts empty in each arm")
    ap.add_argument("--endpoint-url", default="", help="the endpoint under test, for arm B, C or both")
    ap.add_argument("--engine-door", default="",
                    help="arm B, C or both: HOST:PORT where the relay listens; the endpoint must use it as its engine")
    ap.add_argument("--no-engine-door", action="store_true",
                    help="arm B or C, not both: no engine door; the relay counts each client request as one model call "
                         "with the usage of the endpoint reply, as in arm A")
    ap.add_argument("--generated-token-budget", action="store_true",
                    help="limit only the generated tokens, with limit_generated_tokens and limit_calls of the task, "
                         "or else with the limits of GENERATED_TOKEN_LIMITS for its stratum")
    ap.add_argument("--client-label", default=None,
                    help="a Docker label for each client container, so that the caller can remove the containers "
                         "that a stopped command leaves")
    ap.add_argument("--tasks", default="", help="comma-separated task ids; default all")
    ap.add_argument("--model", default="default", help="the model name that the client sends")
    ap.add_argument("--context-tokens", type=int, default=32768, help="the context limit in the client configuration")
    ap.add_argument("--output-tokens", type=int, default=4096, help="the output limit in the client configuration")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
