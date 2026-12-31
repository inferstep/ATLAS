"""The Phase 0 run harness (scripts/eval/phase0.py and phase0_relay.py), on synthetic tasks.

No test calls docker, a real client or a model. Three fakes stand in:
- ScriptedModel is the engine or the endpoint: it answers each work request
  with the next step of a script.
- FakeDocker is docker. `docker exec ... opencode run` runs a scripted client
  that does the tool calls of the model in the work folder that the harness
  mounted, at the working directory that the harness set.
- The grader of a toy task passes when answer.txt holds 42.
"""
import fcntl
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import phase0
import suite as S
from grading import Grade
import driver
import report
from phase0_relay import REFUSAL_TEXT, EngineDoor, Relay, RelayServer, reply_text

GRADER_TEXT = "HIDDEN-GRADER-TEXT"
KEY = "sk-the-real-key"
# The reply of llama.cpp to a request that is too long for the context, with HTTP status 400.
TOO_LONG = ('{"error":{"code":400,"message":"request (3020 tokens) exceeds the available context size (1024 tokens), '
            'try increasing it","type":"exceed_context_size_error","n_prompt_tokens":3020,"n_ctx":1024}}')


# --- the fakes -------------------------------------------------------------------

def toy_task(task_id: str, **fields) -> str:
    """The task.json of a toy task. Each request of the scripted model uses 100
    prompt tokens and 10 generated tokens, so the default limits stop no test."""
    return json.dumps({"id": task_id, "mode": "work", "runtime": "python3.13", "network": False,
                       "grader_timeout_s": 60, "limit_calls": 10, "limit_tokens": 10000, **fields})


def make_suite(root: Path, tasks: dict) -> Path:
    """A frozen toy suite. `tasks` gives for each task id its files beyond the
    defaults, or in their place. A value can be bytes."""
    manifest = {"suite": "toy", "tasks": []}
    for task_id, extra in tasks.items():
        files = {"task.json": toy_task(task_id),
                 "prompt.md": "Write answer.txt containing 42.\n",
                 "grade": f"#!/bin/sh\n# {GRADER_TEXT}\ngrep -q 42 answer.txt\n",
                 "seed/README": "toy\n",
                 "controls/pass/answer.txt": "42", "controls/fail/answer.txt": "41", **extra}
        for rel, text in files.items():
            (root / "tasks" / task_id / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / "tasks" / task_id / rel).write_bytes(text if isinstance(text, bytes) else text.encode())
        manifest["tasks"].append({"id": task_id, "files": {
            rel: S.sha256_file(root / "tasks" / task_id / rel) for rel in files}})
    (root / "suite.json").write_text(json.dumps(manifest))
    return root


class EngineCache(BaseHTTPRequestHandler):
    """The cache routes of the engine, for ScriptedModel: /props names two
    slots, and an erase empties the cache of one slot."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.answer(200 if self.path == "/props" else 404, {"total_slots": 2})

    def do_POST(self):
        model = self.server.model
        if not self.path.startswith("/slots/"):
            self.chat()
            return
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if model.erase_status == 200:
            model.cache[int(self.path[len("/slots/")])] = 0
            assert self.path.endswith("?action=erase")
        self.answer(model.erase_status, {})

    def answer(self, status: int, body: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def stream(self, chunks: tuple, delay_s: float) -> None:
        """Send a stream reply, with a wait of `delay_s` before each chunk."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for chunk in chunks:
            time.sleep(delay_s)
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")


class ScriptedModel:
    """An OpenAI-compatible server. Each work request gets the next step of
    `steps`: {"write": text} is a tool call that writes answer.txt,
    {"say": text} is a final text, and {"error": status, "body": text} is an
    error reply. Each other reply reports 100 prompt tokens. It
    generates `tokens` tokens, or fewer when the request permits fewer. A side
    call gets a title.
    With usage=False the replies have no token count. With obeys_limit=False
    each reply generates `tokens` tokens, also when the request permits fewer.
    With side_status=400 a side call gets an error reply that counts zero tokens.
    With `reported` (a dict), each reply reports these token counts in place of the true ones.
    With `side_reported` (a dict), each reply to a side call does so.
    A side call gets its reply after `release_side_call` is set. A test that clears it holds the reply.
    The model keeps each request in the cache of slot 0, as an engine does, until the harness erases the slot.
    With erase_status=501 the engine refuses to erase a slot."""

    def __init__(self, steps: list, tokens: int = 10, delay_s: float = 0.0, usage: bool = True,
                 obeys_limit: bool = True, side_status: int = 200, reported=(), side_reported=(),
                 erase_status: int = 200):
        self.steps, self.tokens, self.delay_s, self.usage = list(steps), tokens, delay_s, usage
        self.obeys_limit, self.side_status = obeys_limit, side_status
        self.seen = []  # (headers, body) of each request
        self.erase_status = erase_status
        self.cache = [0, 0]      # the requests in the cache of each slot
        self.cache_seen = []     # what each request found in the cache of slot 0
        self.got_side_call = threading.Event()  # a side call arrived, so the relay admitted it
        self.release_side_call = threading.Event()
        self.release_side_call.set()
        model = self

        class Handler(EngineCache):
            def chat(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                model.seen.append((self.headers, body))
                model.cache_seen.append(model.cache[0])
                model.cache[0] += 1
                reported_now, status = dict(reported), 200
                if body.get("tools"):
                    step = model.steps.pop(0)
                else:
                    step, status = {"say": "A title"}, model.side_status
                    model.got_side_call.set()
                    model.release_side_call.wait(30)
                    reported_now.update(side_reported)
                if "error" in step:
                    time.sleep(model.delay_s)
                    self.send_response(step["error"])
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(step["body"].encode())
                    return
                if "write" in step:
                    delta = {"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {
                        "name": "write", "arguments": json.dumps({"path": "answer.txt", "content": step["write"]})}}]}
                else:
                    delta = {"content": step["say"]}
                if status != 200:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": {"message": "no"}, "usage": {
                        "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}).encode())
                    return
                limit = body["max_tokens"] if model.obeys_limit else model.tokens  # the relay always sets the limit
                generated = min(model.tokens, limit)
                usage = {"prompt_tokens": 100, "completion_tokens": generated, "total_tokens": 100 + generated,
                         **reported_now}
                chunks = ({"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                          {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                          {"choices": [], "usage": usage})
                self.stream(chunks[:3 if model.usage else 2], model.delay_s)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.model = self
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


class FakeDocker:
    """Stands in for subprocess.run on docker commands."""

    def __init__(self, title_call=None, grader_exit=None, broken_run: str = "", last_write: str = "",
                 late_side_call=None, client_exit: int = 0, obligations=None):
        # The client ends while a side call is in flight. The value is the
        # `got_side_call` of the model: the client ends after the side call arrived.
        self.late_side_call = late_side_call
        self.client_exit = client_exit        # the exit code of each `opencode run`
        # The client sends a title call beside its first work request. The value is the
        # `got_side_call` of the model: the work request goes out after the title call arrived.
        self.title_call = title_call
        self.grader_exit = grader_exit  # an exit code for each grader run of a run, in place of the toy grader
        self.client_started = False     # before the first client container, the grader runs are the controls
        self.obligations = obligations  # name -> text: a grader that passes when answer.txt has each text
        self.broken_run = broken_run    # docker cannot start the client container of this run
        self.last_write = last_write    # the client writes this into answer.txt after its last reply
        self.calls = []                 # each argv
        self.mounts = {}                # container path -> host path, of the client container
        self.seen_by_client = []        # each request body and each reply text of the client
        self.workspace_at_start = []    # the file names of each new work folder

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if argv[:2] == ["git", "-C"]:
            return subprocess.CompletedProcess(argv, 0, "abc123\n", "")
        if argv[:3] == ["docker", "image", "inspect"]:
            return subprocess.CompletedProcess(argv, 0, "sha256:" + argv[-1], "")
        if argv[:3] == ["docker", "run", "-d"]:
            if self.broken_run and self.broken_run in argv[argv.index("--name") + 1]:
                raise OSError("docker is gone")
            self.client_started = True
            volumes = [argv[i + 1].split(":") for i, a in enumerate(argv) if a == "-v"]
            self.mounts = {v[1]: Path(v[0]) for v in volumes}
            self.workspace_at_start.append(sorted(p.name for p in Path(volumes[0][0]).iterdir()))
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:2] == ["docker", "exec"]:
            return subprocess.CompletedProcess(argv, self.client_exit, self.client(argv), "")
        if argv[:2] == ["docker", "rm"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:3] == ["docker", "run", "--rm"]:
            return self.grader(argv)
        raise AssertionError(f"unexpected command: {argv}")

    def grader(self, argv):
        """Passes when the copy's answer.txt holds 42. It also writes into the copy."""
        copy = Path(argv[argv.index("-v") + 1].split(":")[0])
        (copy / "grader-was-here").write_text("x")
        if self.grader_exit is not None and self.client_started:
            return subprocess.CompletedProcess(argv, self.grader_exit, "the grader broke", "")
        answer = (copy / "answer.txt").read_text() if (copy / "answer.txt").is_file() else ""
        if self.obligations:  # the output form of the task specification
            unmet = [name for name, text in self.obligations.items() if text not in answer]
            lines = [f"FAIL: {unmet[0]}" if unmet else "PASS"]
            lines += [f"{name}: {'not met' if name in unmet else 'met'}" for name in self.obligations]
            return subprocess.CompletedProcess(argv, 1 if unmet else 0, "\n".join(lines) + "\n", "")
        ok = "42" in answer
        return subprocess.CompletedProcess(argv, 0 if ok else 1, f"{GRADER_TEXT}: {'found' if ok else 'no'} 42", "")

    def client(self, argv) -> str:
        """One `opencode run`: send the message, do each tool call in the working
        directory, and stop at the first reply with no tool call."""
        cwd = self.mounts[argv[argv.index("-w") + 1]]
        messages = [{"role": "user", "content": argv[-1]}]
        if self.title_call and "--continue" not in argv:
            # Like the real client: the title call states no token limit and does not wait.
            title = threading.Thread(target=self.ask, args=({"messages": messages, "stream": True},))
            title.start()
            assert self.title_call.wait(30)  # the title call arrived first; the client does not wait for its reply
        while True:
            text, calls = self.ask({"messages": messages, "stream": True, "max_tokens": 4096,
                                    "tools": [{"type": "function", "function": {"name": "write"}}]})
            if not calls:
                if self.last_write:
                    (cwd / "answer.txt").write_text(self.last_write)
                if self.late_side_call:
                    threading.Thread(target=self.ask, args=({"messages": messages, "stream": True},),
                                     daemon=True).start()
                    assert self.late_side_call.wait(30)  # the client does not wait for the reply
                return text  # the title call ended before: the relay sends one request at a time
            for call in calls:
                arguments = json.loads(call["function"]["arguments"])
                (cwd / arguments["path"]).write_text(arguments["content"])
            messages.append({"role": "tool", "content": "Wrote file successfully."})

    def ask(self, body: dict) -> tuple:
        """One request through the relay's socket. Gives (text, tool calls)."""
        _, reply = post(self.mounts["/relay"] / "sock", "/v1/chat/completions", body)
        self.seen_by_client += [json.dumps(body), reply]
        deltas = [json.loads(line[5:])["choices"][0]["delta"] for line in reply.splitlines()
                  if line.startswith("data: {") and json.loads(line[5:]).get("choices")]  # an error event has none
        text = "".join(d.get("content") or "" for d in deltas)
        return text, [call for d in deltas for call in d.get("tool_calls", [])]


def post(sock: Path, path: str, body: dict, session: str = "session-1") -> tuple:
    """One client request to the relay's socket. Gives (status, reply text)."""
    response = open_reply(sock, path, body, session)
    return response.status, response.read().decode()


def open_reply(sock: Path, path: str, body: dict, session: str = "session-1") -> http.client.HTTPResponse:
    """The reply to one client request, from its headers on. The relay sends them at once. The test reads the rest."""
    connection = http.client.HTTPConnection("localhost")
    connection.sock = socket.socket(socket.AF_UNIX)
    connection.sock.settimeout(60)  # a relay that sends nothing fails the test and does not hang it
    connection.sock.connect(str(sock))
    connection.request("POST", path, json.dumps(body), {
        "Content-Type": "application/json", "Authorization": "Bearer phase0", "User-Agent": "opencode/latest/2.2.7/cli",
        "x-opencode-session": "session-1", "x-opencode-session-id": session})
    return connection.getresponse()


def wait_for_two_lines(reply: http.client.HTTPResponse) -> None:
    """Read the two comment lines that the relay sends while the client waits. An empty line follows each one."""
    assert [reply.readline() for _ in range(4)] == [b": the model works\n", b"\n"] * 2


HELD_PORTS = []  # the sockets of free_address(): each one holds its port until pytest ends


def free_address() -> str:
    """HOST:PORT of a local port that only the engine door of the test can bind.
    The socket that holds the port sets SO_REUSEADDR and does not listen. On Linux no
    bind to port 0 and no connect gets that port, and a server that sets SO_REUSEADDR,
    as http.server does, can still bind it and listen.
    shortcut: the hold needs the port rules of Linux, give EngineDoor a bound socket if these tests must run on macOS."""
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", 0))
    HELD_PORTS.append(s)
    return f"127.0.0.1:{s.getsockname()[1]}"


def run_phase0(tmp_path, docker, model, arm="A", seeds="1", endpoint=None, tasks="", door="", options=()):
    """Run the command on the suite in tmp_path/suite. Gives (exit code, rows, out folder).
    With an endpoint, the relay opens its engine door at `door`, or at a free port."""
    out = tmp_path / "out"
    argv = [str(tmp_path / "suite"), "--arm", arm, "--seeds", seeds, "--out", str(out),
            "--grader-image", "grader", "--client-image", "client", "--engine-url", model.url, "--tasks", tasks, *options]
    if endpoint:
        argv += ["--endpoint-url", endpoint.url, "--engine-door", door or free_address()]
    code = phase0.main(argv, docker=docker)
    rows = [json.loads(line) for line in (out / "runs.jsonl").read_text().splitlines()] if code == 0 else []
    for row in rows:  # pytest shows this output when the test fails: the status line of a row has no error
        if row["error"]:
            print(f"{row['run']}: {row['error']}")
    return code, rows, out


def requests_of(out: Path, row: dict) -> list:
    return [json.loads(line) for line in (out / row["requests_file"]).read_text().splitlines()]


# --- the tests -------------------------------------------------------------------

def test_one_command_writes_one_row_for_each_run_and_each_run_has_a_new_work_folder(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    docker = FakeDocker()
    # Each of the 4 runs: one write, then the final text.
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}] * 4)

    code, rows, out = run_phase0(tmp_path, docker, model, seeds="1,2")

    assert code == 0
    assert [r["run"] for r in rows] == ["t01-A-s1", "t02-A-s1", "t01-A-s2", "t02-A-s2"]
    assert [(r["status"], r["stop"], r["grade"], r["calls"]) for r in rows] == [("ok", "client_ended", "pass", 2)] * 4
    # No run saw the answer.txt of the run before it.
    assert docker.workspace_at_start == [["README"]] * 4
    # Each row names its private request records, and the model got the seed of the run.
    assert [len(requests_of(out, r)) for r in rows] == [2, 2, 2, 2]
    # Other users cannot open the folder of the records.
    assert out.stat().st_mode & 0o077 == 0
    assert [body["seed"] for _, body in model.seen] == [1, 1, 1, 1, 2, 2, 2, 2]


def test_the_same_command_again_continues_after_the_last_row(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}])

    run_phase0(tmp_path, FakeDocker(), model)
    code, rows, _ = run_phase0(tmp_path, FakeDocker(), model)  # the script is empty: a new run would fail

    assert code == 0
    assert [r["run"] for r in rows] == ["t01-A-s1"]


def test_each_request_gets_the_grade_of_the_work_folder_after_its_actions(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=3)}})
    docker = FakeDocker()
    # Wrong, then correct, then wrong again. The call limit ends the run after the third write.
    model = ScriptedModel([{"write": "41"}, {"write": "42"}, {"write": "40"}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    requests = requests_of(out, row)
    assert [r.get("grade", {}).get("outcome") for r in requests] == ["fail", "pass", "fail", None]
    assert [r["grader_state"] for r in requests] == ["FAIL", "PASS", "FAIL", "UNCHECKED"]
    assert row["grader_state"] == "FAIL"
    # Each request, also the refused one, shows the state that it saw. The first saw the seed.
    assert [r["observed"]["outcome"] for r in requests] == ["fail", "fail", "pass", "fail"]
    assert [r["call"] for r in requests[:3]] == [1, 2, 3]
    # The write of the last admitted request is graded, and it is the grade of the run.
    assert (out / "workspaces" / "t01-A-s1" / "answer.txt").read_text() == "40"
    assert (row["grade"], row["stop"], row["calls"]) == ("fail", "call_limit", 3)
    # The fake grader wrote into each copy that it graded. The work folder has no such file.
    assert not (out / "workspaces" / "t01-A-s1" / "grader-was-here").exists()


def test_the_call_limit_refuses_the_next_request_and_the_model_does_not_get_it(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=2)}})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"write": "42"}, {"write": "40"}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    assert (row["stop"], row["calls"], row["refused_requests"], row["grade"]) == ("call_limit", 2, 1, "pass")
    assert len(model.seen) == 2
    assert requests_of(out, row)[2]["refused"] == "call_limit"
    assert REFUSAL_TEXT in docker.seen_by_client[-1]


def test_the_token_limit_cuts_the_last_request_and_refuses_the_next(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=225)}})
    # Each request uses 100 prompt tokens, and its reply wants 10 tokens. After
    # two requests, 5 of the 225 tokens are left.
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"write": "41"}, {"write": "42"}], tokens=10)

    _, [row], out = run_phase0(tmp_path, docker, model)

    # The client asks for 4096 each time. The relay gives the model what is left of the run.
    assert [body["max_tokens"] for _, body in model.seen] == [225, 115, 5]
    # The prompt of the third request passed the limit. The client did not get
    # the reply, so it did not write 42: the grade is of the work inside the limit.
    third = requests_of(out, row)[2]
    assert (third["withheld"], third["grade"]["outcome"]) == (True, "fail")
    assert '"42"' not in "".join(docker.seen_by_client)
    assert "No more work is possible" in docker.seen_by_client[-1]
    assert (row["stop"], row["tokens"], row["calls"], row["grade"]) == ("token_limit", 325, 3, "fail")


def test_a_run_that_passed_the_token_limit_fails_also_when_its_work_folder_passes(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=150)}})
    # The first request uses 110 tokens and writes the right answer. The second one takes the run to 220.
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert [r["grade"]["outcome"] for r in requests_of(out, row)] == ["pass", "pass"]
    assert (row["status"], row["stop"], row["tokens"], row["grade"]) == ("ok", "token_limit", 220, "fail")
    assert row["grader_state"] == "PASS"
    assert row["grade_reason"] == "the run used 220 tokens, and its limit is 150"


def client_that_exits_with(client_error: str):
    """A docker whose client exits with code 1 and `client_error` as the last line of stderr."""
    docker = FakeDocker(client_exit=1)

    def run(argv, **kwargs):
        result = docker(argv, **kwargs)
        if argv[:2] == ["docker", "exec"]:
            result.stderr = client_error
        return result

    return run


@pytest.mark.parametrize(("client_error", "status", "grade"), [
    ("Compaction summary did not match the required template", "ok", "fail"),
    ("Cannot open the session", "infra_error", "unverified"),
])
def test_a_client_exit_after_a_measured_token_overrun(tmp_path, client_error, status, grade):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=150)}})
    model = ScriptedModel([{"write": "42"}, {"say": "Summary"}])

    _, [row], out = run_phase0(tmp_path, client_that_exits_with(client_error), model)

    assert requests_of(out, row)[-1]["withheld"]
    assert (row["tokens"], row["check"], row["client_exits"]) == (220, "pass", [1])
    assert (row["status"], row["stop"], row["grade"]) == (status, "token_limit", grade)


@pytest.mark.parametrize(("client_error", "status", "stop", "grade"), [
    ("Compaction summary reached the output token limit", "ok", "token_limit", "pass"),
    ("Compaction summary did not match the required template", "ok", "token_limit", "pass"),
    ("Response still truncated after two output token limit continuations", "ok", "token_limit", "pass"),
    ("Cannot open the session", "infra_error", "client_ended", "unverified"),
])
def test_a_client_that_cannot_use_the_reply_with_the_last_token_ends_at_the_token_limit(
        tmp_path, client_error, status, stop, grade):
    # The four replies use 4,096, 4,096, 4,096 and 712 tokens, which is all of the 13,000 of the run.
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    model = ScriptedModel([{"write": "41"}, {"write": "41"}, {"write": "42"}, {"say": "Done."}], tokens=5000)

    _, [row], out = run_phase0(tmp_path, client_that_exits_with(client_error), model,
                               options=["--generated-token-budget"])

    assert [body["max_tokens"] for _, body in model.seen] == [4096, 4096, 4096, 712]
    assert not any(r.get("withheld") or r.get("refused") for r in requests_of(out, row))
    assert (row["generated_tokens"], row["status"], row["stop"], row["grade"]) == (13000, status, stop, grade)


@pytest.mark.parametrize("client_error", [
    "Compaction summary reached the output token limit",
    "Compaction summary did not match the required template",
    "Response still truncated after two output token limit continuations",
])
def test_a_client_that_cannot_use_a_reply_while_tokens_are_left_is_an_infra_error(tmp_path, client_error):
    # The two replies use 4,096 and 4,096 tokens, so 4,808 of the 13,000 are left.
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], tokens=5000)

    _, [row], _ = run_phase0(tmp_path, client_that_exits_with(client_error), model,
                             options=["--generated-token-budget"])

    assert row["generated_tokens"] == 8192
    assert (row["check"], row["status"], row["stop"], row["grade"]) == ("pass", "infra_error", "client_ended", "unverified")


def test_a_call_limit_that_refuses_the_summary_ends_at_the_call_limit(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1)}})
    model = ScriptedModel([{"write": "42"}])

    _, [row], out = run_phase0(tmp_path, client_that_exits_with("Compaction summary did not match the required template"),
                               model)

    assert requests_of(out, row)[-1]["refused"] == "call_limit"
    assert (row["status"], row["stop"], row["grade"]) == ("ok", "call_limit", "pass")


def test_a_stream_client_gets_a_line_while_the_relay_holds_a_slow_reply(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.HEARTBEAT_S", 0.05)
    model = ScriptedModel([{"write": "42"}], delay_s=0.2)  # the reply takes 0.6 s
    relay, sock = serve_relay(tmp_path, model.url)

    status, reply = post(sock, "/v1/chat/completions", {"stream": True, "tools": [{"type": "function"}]})

    assert status == 200
    assert reply.startswith(": the model works\n\n")
    # The client gets the reply of the model only after the relay counted it.
    assert reply.index("tool_calls") > reply.rindex(": the model works")
    assert relay.records[0]["withheld"] is False


def test_the_speed_of_the_model_does_not_change_the_stop_or_the_grades(tmp_path):
    steps = [{"write": "41"}, {"write": "42"}, {"write": "40"}, {"say": "Done."}]
    results = []
    for name, delay_s in (("fast", 0.0), ("slow", 0.2)):
        # The title call and three work requests use 440 tokens. The fourth work request passes the limit.
        make_suite(tmp_path / name / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=445)}})
        model = ScriptedModel(steps, delay_s=delay_s)
        _, [row], out = run_phase0(tmp_path / name, FakeDocker(title_call=model.got_side_call), model)
        grades = [r.get("grade", {}).get("outcome") for r in requests_of(out, row)]
        results.append((row["stop"], row["calls"], row["tokens"], row["grade"], grades))

    assert results[0] == results[1]
    assert results[0][:4] == ("token_limit", 5, 545, "fail")


def test_a_broken_grader_is_a_grader_error_and_has_its_own_count(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker(grader_exit=3)
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    # The grader ran when each of the two requests arrived, when the reply
    # with no tool call ended, and one time at the end.
    assert (row["status"], row["grade"], row["grader_errors"]) == ("ok", "grader_error", 4)
    assert row["grader_state"] == "INDETERMINATE"
    assert all(r["grader_state"] == "INDETERMINATE" for r in requests_of(out, row))
    assert "exited 3" in row["check_reason"]


def test_an_arrival_check_cut_off_at_shutdown_is_indeterminate_and_no_grader_error(monkeypatch):
    # The run closes while the arrival check of a work request still runs. The
    # check did not break, so the run counts no grader error.
    monkeypatch.setattr("phase0_relay.FINISH_WAIT_S", 0)
    relay = Relay(upstream_url="", api_key=KEY, seed=1, limit_calls=10, limit_tokens=10000,
                  output_tokens=4096, copy_workspace=lambda: lambda: Grade("pass", ""))
    request = relay.arrive("/v1/chat/completions", {}, {"tools": [{"name": "write"}]}, from_endpoint=False)

    final = relay.finish(client_broke=True)
    relay.observe(request)  # the check returns after the run closed, so it keeps no result

    observed = request["observed"]
    assert (observed["grader_state"], observed["check"], observed["outcome"]) == (
        "INDETERMINATE", "grader_error", "grader_error")
    assert observed["reason"] == "run closed before the arrival check returned"
    assert request["grader_state"] == "UNCHECKED"
    assert final["check"] == "pass"
    assert relay.grader_errors == 0


def test_a_grader_that_prints_bytes_that_are_not_text_does_not_stop_the_command(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    fake = FakeDocker()
    broken_grader = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\xff'); sys.exit(3)"]

    def docker(argv, **kw):
        if argv[:3] == ["docker", "run", "--rm"] and fake.client_started:  # the controls ran before
            return subprocess.run(broken_grader, **kw)  # a real process: the harness decodes its output
        return fake(argv, **kw)

    code, rows, _ = run_phase0(tmp_path, docker, ScriptedModel([{"say": "Done."}] * 2))

    assert code == 0
    # Each run: the grader ran when the one request arrived, when its reply ended, and one time at the end.
    assert [(r["run"], r["status"], r["grade"], r["grader_errors"]) for r in rows] == [
        ("t01-A-s1", "ok", "grader_error", 3), ("t02-A-s1", "ok", "grader_error", 3)]
    assert "the grader exited 3" in rows[0]["grade_reason"]


def test_a_side_call_is_a_model_call_and_gets_no_grade(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], tokens=10)

    _, [row], out = run_phase0(tmp_path, FakeDocker(title_call=model.got_side_call), model)

    requests = requests_of(out, row)
    assert [(r["kind"], r["call"]) for r in requests] == [("side", 1), ("work", 2), ("work", 3)]
    assert "grade" not in requests[0]
    assert requests[0]["grader_state"] == "UNCHECKED"
    assert requests[0]["observed"]["grader_state"] == "FAIL"
    assert [r["observed"]["outcome"] for r in requests] == ["fail", "fail", "pass"]
    assert (row["calls"], row["side_calls"], row["tokens"], row["prompt_tokens"]) == (3, 1, 330, 300)


def test_the_five_messages_of_a_task_go_into_one_session_in_order(tmp_path):
    later = {f"messages/{n}.md": f"Now make it {40 + n}.\n" for n in (2, 3, 4, 5)}
    make_suite(tmp_path / "suite", {"t01": later})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"say": "Done."}, {"write": "42"}, {"say": "Done."}, {"write": "43"},
                           {"say": "Done."}, {"write": "44"}, {"say": "Done."}, {"write": "45"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    sends = [argv for argv in docker.calls if argv[:2] == ["docker", "exec"]]
    assert [argv[-1] for argv in sends] == ["Write answer.txt containing 42.\n", *later.values()]
    # One container, and each later message continues the session of the first.
    assert ["--continue" in argv for argv in sends] == [False, True, True, True, True]
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]) == 1
    assert [r["grade"]["outcome"] for r in requests_of(out, row)] == ["fail", "fail", "pass", "pass"] + ["fail"] * 6
    assert (row["messages"], row["messages_sent"], row["grade"]) == (5, 5, "fail")


THREE_OBLIGATIONS = {"first": "1", "second": "2", "third": "3"}  # the obligation of message N is met when answer.txt has N


def three_message_task(**fields) -> dict:
    obligations = [{"name": name, "message": n} for n, name in enumerate(THREE_OBLIGATIONS, start=1)]
    return {"task.json": toy_task("t01", obligations=obligations, **fields),
            "messages/2.md": "Add 2.\n", "messages/3.md": "Add 3.\n",
            "controls/pass/answer.txt": "123", "controls/fail/answer.txt": "12"}


def test_the_grade_of_a_request_tests_only_the_obligations_of_the_messages_sent_so_far(tmp_path):
    make_suite(tmp_path / "suite", {"t01": three_message_task()})
    model = ScriptedModel([{"write": "1"}, {"say": "Done."}, {"write": "13"}, {"say": "Done."},
                           {"write": "123"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(obligations=THREE_OBLIGATIONS), model)

    requests = requests_of(out, row)
    # Message 1 is done although the obligations of messages 2 and 3 are not met. Message 2 is done wrong.
    assert [r["grade"]["outcome"] for r in requests] == ["pass", "pass", "fail", "fail", "pass", "pass"]
    assert requests[0]["grader_state"] == "FAIL"
    assert requests[0]["grade"]["reason"] == "each obligation of messages 1 to 1 is met"
    # The record keeps the verdict of the whole check apart: it fails until message 3 is done.
    assert [r["grade"]["check"] for r in requests] == ["fail", "fail", "fail", "fail", "pass", "pass"]
    assert requests[2]["grade"]["reason"] == "not met: second"
    # The third request came with message 2, when the work folder had only the work of message 1.
    assert requests[2]["observed"]["outcome"] == "fail"
    assert row["grade"] == "pass"


def test_a_reused_grade_is_marked_and_the_grade_of_the_run_comes_from_a_new_grader_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()

    _, [row], out = run_phase0(tmp_path, docker, ScriptedModel([{"write": "42"}, {"say": "Done."}]))

    first, second = requests_of(out, row)
    assert (first["observed"]["reused"], first["grade"]["reused"]) == (False, False)
    # The final text of request 2 changed no file after its arrival.
    assert (second["observed"]["reused"], second["grade"]["reused"]) == (False, True)
    assert second["grade"]["outcome"] == "pass"
    # The seed, the work of request 1, and the final work folder although it did not change again.
    controls = 3
    graders = [argv for argv in docker.calls if argv[:3] == ["docker", "run", "--rm"]]
    assert len(graders) - controls == row["grader_runs"] == 3
    assert row["grader_s"] >= 0


def test_a_reused_grade_gets_the_label_for_the_messages_sent_so_far(tmp_path):
    two_messages = {
        "task.json": toy_task("t01", obligations=[{"name": "first", "message": 1}, {"name": "second", "message": 2}]),
        "messages/2.md": "Add 2.\n", "controls/pass/answer.txt": "12", "controls/fail/answer.txt": "1"}
    make_suite(tmp_path / "suite", {"t01": two_messages})
    # Message 1 is done. The request with message 2, the last message, arrives before any work for it.
    model = ScriptedModel([{"write": "1"}, {"say": "Done."}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(obligations={"first": "1", "second": "2"}), model)

    assert (row["messages"], row["messages_sent"]) == (2, 2)
    end_of_message_1 = requests_of(out, row)[1]["grade"]
    start_of_message_2 = requests_of(out, row)[2]["observed"]
    assert (end_of_message_1["reused"], start_of_message_2["reused"]) == (True, True)
    assert (end_of_message_1["outcome"], start_of_message_2["outcome"]) == ("pass", "fail")
    assert start_of_message_2["reason"] == "FAIL: second"


def test_a_comparison_that_fails_keeps_the_row_and_the_next_run_starts(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})

    def out_of_memory(folder):
        raise MemoryError
    monkeypatch.setattr("grading.folder_digest", out_of_memory)

    code, rows, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"write": "42"}, {"say": "Done."}] * 2))

    assert code == 0
    # Each run: a grader for the arrival of each of its two requests, for the last reply and for the final work folder.
    assert [(r["run"], r["status"], r["grade"], r["grader_errors"], r["grader_runs"]) for r in rows] == [
        ("t01-A-s1", "ok", "pass", 0, 4), ("t02-A-s1", "ok", "pass", 0, 4)]
    assert not any(r[when]["reused"] for r in requests_of(out, rows[0]) for when in ("observed", "grade"))


def test_the_final_check_does_not_compare_the_work_folder(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}})
    compared = []
    monkeypatch.setattr("grading.folder_digest", lambda folder: compared.append(folder) or "equal")

    _, [row], out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"say": "Done."}]))

    assert len(compared) == 2  # when the one request arrived, and after its reply
    assert row["grader_runs"] == 2  # the first of them, and the final check


def test_a_grader_that_still_runs_when_the_client_broke_is_in_the_counts_of_the_row(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.FINISH_WAIT_S", 0.2)
    make_suite(tmp_path / "suite", {"t01": {}})
    fake = FakeDocker()
    arrival_check_runs, arrival_check_can_end = threading.Event(), threading.Event()

    def docker(argv, **kw):
        if argv[:2] == ["docker", "exec"]:  # the client breaks while the check of its request runs
            threading.Thread(target=fake, args=(argv,), daemon=True).start()
            assert arrival_check_runs.wait(30)
            return subprocess.CompletedProcess(argv, 1, "", "the client broke")
        if argv[:3] == ["docker", "run", "--rm"] and fake.client_started and not arrival_check_runs.is_set():
            arrival_check_runs.set()
            arrival_check_can_end.wait(30)
        return fake(argv, **kw)

    _, [row], _ = run_phase0(tmp_path, docker, ScriptedModel([]))
    arrival_check_can_end.set()

    assert row["status"] == "infra_error"
    assert row["grader_runs"] == 2  # the arrival check, which still runs, and the check of the final work folder
    assert row["grader_s"] >= 0.2   # the arrival check ran at least during the wait of the shutdown


def test_the_grade_of_the_run_tests_the_whole_task_also_when_a_limit_ended_it_early(tmp_path):
    make_suite(tmp_path / "suite", {"t01": three_message_task(limit_calls=2)})
    model = ScriptedModel([{"write": "1"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(obligations=THREE_OBLIGATIONS), model)

    assert [r["grade"]["outcome"] for r in requests_of(out, row)] == ["pass", "pass"]
    assert (row["messages_sent"], row["stop"], row["grade"], row["grade_reason"]) == (1, "call_limit", "fail", "FAIL: second")


def test_a_run_whose_client_did_not_get_each_message_is_not_delivered_also_when_the_check_passes(tmp_path):
    make_suite(tmp_path / "suite", {"t01": three_message_task(limit_calls=2)})
    # The write of message 1 meets the obligations of all three messages. The call limit then ends the run.
    model = ScriptedModel([{"write": "123"}, {"say": "Done."}])

    _, [row], _ = run_phase0(tmp_path, FakeDocker(obligations=THREE_OBLIGATIONS), model)

    assert (row["messages_sent"], row["stop"], row["check"], row["grade"]) == (1, "call_limit", "pass", "fail")
    assert row["grade_reason"] == "the client got 1 of the 3 messages of the task"


@pytest.mark.parametrize("later_messages", [
    ["messages/3.md"],                   # no message 2
    ["messages/2.md", "messages/4.md"],  # no message 3
    ["messages/2.md", "messages/notes.txt"],
])
def test_a_task_whose_later_messages_have_a_gap_does_not_start(tmp_path, capsys, later_messages):
    make_suite(tmp_path / "suite", {"t01": {name: "More.\n" for name in later_messages}})

    code, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]))

    assert code == 2
    assert "with no gap" in capsys.readouterr().err
    assert not out.exists()


def test_a_task_whose_obligation_names_a_message_that_it_does_not_have_does_not_start(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {
        "task.json": toy_task("t01", obligations=[{"name": "second", "message": 2}])}})

    code, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]))

    assert code == 2
    assert "obligations must be a list" in capsys.readouterr().err
    assert not out.exists()


def test_each_run_starts_with_an_empty_engine_cache(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}] * 2)

    _, rows, _ = run_phase0(tmp_path, FakeDocker(), model)

    # The model keeps each request in its cache. The second run found none of the first run.
    assert model.cache_seen == [0, 1, 0, 1]
    assert model.cache == [2, 0]
    assert [row["status"] for row in rows] == ["ok", "ok"]


def test_an_engine_that_does_not_erase_its_cache_gives_a_row_and_the_model_gets_no_request(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"write": "42"}], erase_status=501)

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), model)

    assert (row["status"], row["calls"], row["grade"]) == ("infra_error", 0, "unverified")
    assert "501" in row["error"]
    assert model.seen == []


def test_a_message_that_is_no_text_gives_a_row_and_the_next_task_runs(tmp_path):
    # The first prompt is Windows-1252 text: the byte 0x92 is no UTF-8.
    make_suite(tmp_path / "suite", {"t01": {"prompt.md": b"Don\x92t fail.\n"}, "t02": {}})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    code, rows, _ = run_phase0(tmp_path, docker, model)

    assert code == 0
    assert [(r["run"], r["status"], r["messages_sent"], r["grade"]) for r in rows] == [
        ("t01-A-s1", "infra_error", 0, "unverified"), ("t02-A-s1", "ok", 1, "pass")]
    assert "UnicodeDecodeError" in rows[0]["error"]
    # The first task started no client.
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]) == 1


def test_a_message_with_a_null_character_gives_a_row_and_the_next_task_runs(tmp_path):
    # The text is valid UTF-8, but no process argument can hold a null character.
    make_suite(tmp_path / "suite", {"t01": {"prompt.md": "Write\0 42.\n"}, "t02": {}})
    docker = FakeDocker()

    code, rows, _ = run_phase0(tmp_path, docker, ScriptedModel([{"write": "42"}, {"say": "Done."}]))

    assert code == 0
    assert [(r["run"], r["status"], r["messages_sent"], r["grade"]) for r in rows] == [
        ("t01-A-s1", "infra_error", 0, "unverified"), ("t02-A-s1", "ok", 1, "pass")]
    assert "null character" in rows[0]["error"]
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]) == 1


def test_no_message_is_sent_after_the_limit_of_the_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1),
                                            "messages/2.md": "Now make it 42.\n"}})
    docker = FakeDocker()
    # The first message uses the only call. The relay refused no request before the second message.
    model = ScriptedModel([{"say": "Done."}])

    _, [row], _ = run_phase0(tmp_path, docker, model)

    assert (row["messages_sent"], row["stop"], row["refused_requests"]) == (1, "call_limit", 0)



def test_a_client_label_goes_to_the_client_container_and_not_to_the_row(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()
    model = ScriptedModel([{"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, docker, model, options=("--client-label", "atlas-client-live"))

    start = next(argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"])
    assert start[start.index("--label") + 1] == "atlas-client-live"
    assert "atlas-client-live" not in (out / "runs.jsonl").read_text()

def test_the_client_works_in_the_seeded_folder_with_no_network_and_three_mounts(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()
    # The scripted client writes the relative path answer.txt at the working directory of `docker exec`.
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, _, out = run_phase0(tmp_path, docker, model)

    workspace = out / "workspaces" / "t01-A-s1"
    assert sorted(p.name for p in workspace.iterdir()) == ["README", "answer.txt"]
    start = next(argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"])
    assert start[start.index("--network") + 1] == "none"
    assert "--label" not in start
    assert sorted(docker.mounts) == ["/config", "/relay", "/workspace"]
    assert docker.mounts["/workspace"] == workspace
    send = next(argv for argv in docker.calls if argv[:2] == ["docker", "exec"])
    assert send[2:6] == ["-w", "/workspace", "-e", "PWD=/workspace"]


def test_the_grader_and_the_key_stay_out_of_what_the_client_gets(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}})
    monkeypatch.setenv(phase0.KEY_ENV, KEY)
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    # The model got the real key from the relay, and the grader ran with its hidden text.
    assert model.seen[0][0]["Authorization"] == f"Bearer {KEY}"
    # The model also got the header that names the client session.
    assert model.seen[0][0]["x-opencode-session"] == "session-1"
    assert GRADER_TEXT in requests_of(out, row)[0]["grade"]["output"]
    # The client's side: its requests and replies, its transcript, its work folder, its container.
    client_side = docker.seen_by_client + [(out / "client" / "t01-A-s1.log").read_text()]
    client_side += [p.read_text() for p in (out / "workspaces" / "t01-A-s1").iterdir()]
    client_side += [" ".join(argv) for argv in docker.calls if argv[:3] == ["docker", "run", "-d"] or argv[1] == "exec"]
    # The client container mounts no folder that holds the records or the task's grader.
    assert not any(str(host).startswith((str(out / "requests"), str(tmp_path / "suite")))
                   for host in docker.mounts.values())
    for text in client_side:
        assert GRADER_TEXT not in text
        assert KEY not in text
    # The records do not hold the key.
    assert KEY not in (out / row["requests_file"]).read_text() + (out / "runs.jsonl").read_text()


def test_arm_a_uses_the_engine_and_arm_b_or_c_uses_the_endpoint(tmp_path):
    engine = ScriptedModel([{"say": "Done."}])
    endpoint = ScriptedModel([{"say": "Done."}, {"say": "Done."}])

    for arm in ("A", "B", "C"):
        make_suite(tmp_path / arm / "suite", {"t01": {}})
        _, [row], _ = run_phase0(tmp_path / arm, FakeDocker(), engine, arm=arm, endpoint=endpoint)
        assert (row["arm"], row["upstream"]) == (arm, engine.url if arm == "A" else endpoint.url)

    assert (len(engine.seen), len(endpoint.seen)) == (1, 2)


def test_arm_b_without_an_endpoint_does_not_start(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})

    code, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), arm="B")

    assert code == 2
    assert "--endpoint-url" in capsys.readouterr().err
    assert not out.exists()


def test_a_model_that_cannot_be_reached_still_gives_a_row(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    endpoint = ScriptedModel([])
    endpoint.server.shutdown()
    endpoint.server.server_close()

    _, [row], out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), arm="B", endpoint=endpoint)

    # In arm B the model calls are those at the engine door, and the endpoint made none.
    assert (row["status"], row["upstream_errors"], row["grade"], row["calls"]) == ("infra_error", 1, "unverified", 0)
    assert requests_of(out, row)[0]["status"] == 502


def test_the_grade_of_the_run_is_the_work_folder_after_the_client_ended(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1)}})
    # The client writes 40 after the reply to its refused second request.
    docker = FakeDocker(last_write="40")
    model = ScriptedModel([{"write": "42"}, {"write": "42"}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    assert requests_of(out, row)[0]["grade"]["outcome"] == "pass"
    assert (row["grade"], row["stop"]) == ("fail", "call_limit")


def test_a_reply_with_no_token_count_stops_the_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"write": "42"}], usage=False)

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert (row["status"], row["stop"], row["requests_without_usage"]) == ("infra_error", "usage_unknown", 1)
    [request] = requests_of(out, row)
    assert (request["completion_tokens"], request["withheld"]) == (None, True)
    # The client did not get the write of a reply that the relay could not count.
    assert (row["check"], row["grade"]) == ("fail", "unverified")


def test_a_reply_with_more_tokens_than_the_relay_permitted_stops_the_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    # The client asks for 4096 tokens. The model does not obey, and reports 5000 generated tokens.
    model = ScriptedModel([{"write": "41"}, {"write": "42"}], tokens=5000, obeys_limit=False)

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert len(model.seen) == 1
    assert (row["status"], row["stop"], row["tokens"]) == ("infra_error", "usage_over_allowance", 5100)
    assert [r["withheld"] for r in requests_of(out, row)] == [True]


def test_an_error_reply_that_has_a_token_count_is_in_the_status_of_the_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    # The title call gets HTTP 400 with a count of zero tokens. The work requests get 200.
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], side_status=400)

    _, [row], out = run_phase0(tmp_path, FakeDocker(title_call=model.got_side_call), model)

    assert [r["status"] for r in requests_of(out, row)] == [400, 200, 200]
    assert (row["status"], row["upstream_errors"], row["stop"], row["grade"]) == ("infra_error", 1, "client_ended", "unverified")
    assert "1 request(s)" in row["error"]


def test_the_row_waits_for_the_reply_to_a_request_that_the_client_did_not_wait_for(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    # Each reply takes 0.6 s, so the side call is in flight when the client ends.
    model = ScriptedModel([{"say": "Done."}], tokens=10, delay_s=0.2)
    docker = FakeDocker(late_side_call=model.got_side_call)

    _, [row], out = run_phase0(tmp_path, docker, model)

    side = requests_of(out, row)[1]
    assert (side["kind"], side["status"], side["completion_tokens"]) == ("side", 200, 10)
    assert (row["status"], row["tokens"], row["side_calls"]) == ("ok", 220, 1)


def test_a_late_reply_with_no_prompt_count_makes_the_run_not_valid(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=2),
                                            "messages/2.md": "More.\n"}})
    # The work request and the side call use the two calls. The side call is in
    # flight when the client ends message 1. The command waits for its reply before the second message.
    model = ScriptedModel([{"say": "Done."}], delay_s=0.1, side_reported={"prompt_tokens": None})
    docker = FakeDocker(late_side_call=model.got_side_call)

    _, [row], _ = run_phase0(tmp_path, docker, model)

    assert (row["stop"], row["status"], row["requests_without_usage"]) == ("usage_unknown", "infra_error", 1)
    assert "no valid token count" in row["error"]


def test_a_side_call_in_flight_that_uses_the_last_tokens_stops_the_next_message(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=220),
                                            "messages/2.md": "More.\n"}})
    # The work request uses 110 tokens. The side call is in flight when the client ends message 1, and uses 110 more.
    model = ScriptedModel([{"say": "Done."}], delay_s=0.1)
    docker = FakeDocker(late_side_call=model.got_side_call)

    _, [row], _ = run_phase0(tmp_path, docker, model)

    assert (row["status"], row["messages_sent"], row["stop"], row["tokens"]) == ("ok", 1, "token_limit", 220)


def test_a_request_in_flight_when_the_client_broke_is_marked_and_the_row_does_not_wait_for_ever(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}})
    monkeypatch.setattr("phase0_relay.FINISH_WAIT_S", 0.1)
    model = ScriptedModel([{"say": "Done."}], tokens=10)
    model.release_side_call.clear()  # the side call gets no reply before the row
    docker = FakeDocker(late_side_call=model.got_side_call, client_exit=1)

    _, [row], out = run_phase0(tmp_path, docker, model)

    side = requests_of(out, row)[1]
    model.release_side_call.set()  # the reply came after the row
    assert side["unfinished"] is True
    assert "status" not in side
    assert (row["status"], row["tokens"], row["upstream_errors"]) == ("infra_error", 110, 1)
    assert "the client exited 1" in row["error"]


def test_a_local_fault_of_one_run_gives_a_row_and_the_next_run_starts(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    docker = FakeDocker(broken_run="t01")
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, rows, _ = run_phase0(tmp_path, docker, model)

    assert [(r["run"], r["status"], r["grade"]) for r in rows] == [
        ("t01-A-s1", "infra_error", "unverified"), ("t02-A-s1", "ok", "pass")]
    assert "docker is gone" in rows[0]["error"]


def test_a_run_does_not_start_in_an_old_work_folder_that_cannot_be_removed(tmp_path):
    if os.getuid() == 0:
        pytest.skip("root can remove a file from a read-only folder")
    make_suite(tmp_path / "suite", {"t01": {}})
    locked = tmp_path / "out" / "workspaces" / "t01-A-s1" / "locked"
    locked.mkdir(parents=True)
    (tmp_path / "out").chmod(0o700)
    (locked / "old-answer").write_text("42")
    locked.chmod(0o500)
    docker = FakeDocker()

    _, [row], _ = run_phase0(tmp_path, docker, ScriptedModel([]))
    locked.chmod(0o700)  # so that pytest can remove tmp_path

    assert (row["status"], row["calls"]) == ("infra_error", 0)
    assert "cannot be removed" in row["error"]
    assert not [argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]


def test_the_command_refuses_a_seed_or_a_task_two_times_and_a_task_id_that_is_a_path(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    make_suite(tmp_path / "bad" / "suite", {"../t01": {}})

    seed_twice, _, _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), seeds="1,1")
    task_twice, _, _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), tasks="t01,t01")
    path, _, _ = run_phase0(tmp_path / "bad", FakeDocker(), ScriptedModel([]))

    assert (seed_twice, task_twice, path) == (2, 2, 2)
    errors = capsys.readouterr().err
    assert errors.count("a seed or a task is two times") == 2
    assert "is not one folder name" in errors
    assert not (tmp_path / "out").exists()


def test_the_command_refuses_to_continue_rows_of_other_settings(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}])

    run_phase0(tmp_path, FakeDocker(), model, arm="A")
    code, _, out = run_phase0(tmp_path, FakeDocker(), model, arm="B", endpoint=ScriptedModel([]))

    assert code == 2
    assert "other settings (arm, engine_door, upstream)" in capsys.readouterr().err
    assert len((out / "runs.jsonl").read_text().splitlines()) == 1


def test_the_command_refuses_an_output_folder_that_other_users_can_open(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    (tmp_path / "out").mkdir(mode=0o755)

    code, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]))

    assert code == 2
    assert "chmod 700" in capsys.readouterr().err
    assert list(out.iterdir()) == []


@pytest.mark.parametrize("reported", [
    {"prompt_tokens": 100, "completion_tokens": -5},
    {"prompt_tokens": 100, "completion_tokens": True},
    {"prompt_tokens": "4", "completion_tokens": 5},
    {"prompt_tokens": None, "completion_tokens": 5},
])
def test_a_token_count_that_is_no_whole_number_from_zero_stops_the_run_and_the_next_task_runs(tmp_path, reported):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    model = ScriptedModel([{"write": "42"}, {"write": "42"}], reported=reported)

    code, rows, out = run_phase0(tmp_path, FakeDocker(), model)

    assert code == 0
    assert [row["task"] for row in rows] == ["t01", "t02"]
    for row in rows:
        assert (row["status"], row["stop"], row["calls"]) == ("infra_error", "usage_unknown", 1)
        # The row counts only the count that is valid.
        assert row["tokens"] in (5, 100)
        assert row["prompt_tokens"] in (0, 100)
        assert "no valid token count" in row["error"]


def test_a_second_command_on_the_same_output_folder_is_refused_and_changes_nothing(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}, {"say": "Done."}])
    _, _, out = run_phase0(tmp_path, FakeDocker(), model, seeds="1")
    before = sorted((str(p), p.stat().st_mtime_ns) for p in out.rglob("*") if p.is_file())
    # The first command still runs: it holds the lock of the folder.
    first_command = os.open(out, os.O_RDONLY)
    fcntl.flock(first_command, fcntl.LOCK_EX)

    docker = FakeDocker()
    code, _, _ = run_phase0(tmp_path, docker, model, seeds="1,2")
    os.close(first_command)

    assert code == 2
    assert "another command" in capsys.readouterr().err
    assert sorted((str(p), p.stat().st_mtime_ns) for p in out.rglob("*") if p.is_file()) == before
    assert not [argv for argv in docker.calls if argv[:2] == ["docker", "run"]]
    # After the first command ended, the same command continues with the second seed.
    code, rows, _ = run_phase0(tmp_path, FakeDocker(), model, seeds="1,2")
    assert code == 0
    assert [row["run"] for row in rows] == ["t01-A-s1", "t01-A-s2"]


def serve_relay(tmp_path, upstream_url: str, grade=lambda: Grade("fail", "", "")) -> tuple:
    """A relay, with a grader that always fails if the test gives no other. Gives (the relay, its socket)."""
    def copy_workspace():
        at_the_copy = grade()
        return lambda: at_the_copy
    relay = Relay(upstream_url, KEY, 1, 10, 10000, 4096, copy_workspace)
    server = RelayServer(str(tmp_path / "sock"), relay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return relay, tmp_path / "sock"


def test_the_relay_serves_only_the_model_route(tmp_path):
    model = ScriptedModel([])
    relay, sock = serve_relay(tmp_path, model.url)

    status, _ = post(sock, "/v1/embeddings", {"input": "x"})

    assert status == 404
    assert (model.seen, relay.records) == ([], [])


@pytest.mark.parametrize(("method", "path", "body", "status", "reply"), [
    ("GET", "/health", "", 503, "loading the model"),  # an error status of the engine reaches the endpoint too
    ("POST", "/tokenize", '{"content": "x"}', 200, 'the engine got {"content": "x"}'),
    ("POST", "/apply-template", '{"messages": []}', 200, 'the engine got {"messages": []}'),
    ("GET", "/props", "", 503, "loading the model"),
    ("POST", "/v1/embeddings", '{"input": "x"}', 404, ""),
])
def test_the_engine_door_passes_on_four_routes_that_call_no_model(method, path, body, status, reply):
    seen = []  # (method, path) of each request to the engine

    class Engine(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            self.answer(503, "loading the model")

        def do_POST(self):
            self.answer(200, "the engine got " + self.rfile.read(int(self.headers["Content-Length"])).decode())

        def answer(self, code, text):
            seen.append((self.command, self.path))
            self.send_response(code)
            self.end_headers()
            self.wfile.write(text.encode())

    engine = ThreadingHTTPServer(("127.0.0.1", 0), Engine)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    relay = Relay("", KEY, 1, 10, 10000, 4096, copy_workspace=None, engine_url=f"http://127.0.0.1:{engine.server_port}")
    door = EngineDoor("127.0.0.1:0", relay)
    threading.Thread(target=door.serve_forever, daemon=True).start()

    connection = http.client.HTTPConnection("127.0.0.1", door.server_port)
    connection.request(method, path, body)
    answer = connection.getresponse()

    assert (answer.status, answer.read().decode()) == (status, reply)
    assert seen == ([] if status == 404 else [(method, path)])
    assert (relay.records, relay.calls) == ([], 0)


def test_the_engine_door_answers_502_when_the_engine_does_not_answer():
    engine = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    engine.server_close()  # nothing listens at the address of the engine now
    relay = Relay("", KEY, 1, 10, 10000, 4096, copy_workspace=None, engine_url=f"http://127.0.0.1:{engine.server_port}")
    door = EngineDoor("127.0.0.1:0", relay)
    threading.Thread(target=door.serve_forever, daemon=True).start()

    connection = http.client.HTTPConnection("127.0.0.1", door.server_port)
    connection.request("GET", "/health")

    assert connection.getresponse().status == 502
    assert (relay.records, relay.calls) == ([], 0)


def test_the_port_of_free_address_stays_held_for_the_engine_door():
    address = free_address()
    port = int(address.rpartition(":")[2])

    with socket.socket() as other, pytest.raises(OSError):
        other.bind(("127.0.0.1", port))  # another server of the test, or another process, cannot take the port
    door = EngineDoor(address, Relay("", KEY, 1, 10, 10000, 4096, copy_workspace=None, engine_url=""))
    door.server_close()


def test_a_request_with_no_output_limit_gets_the_output_limit_of_the_command(tmp_path):
    model = ScriptedModel([])
    # The run has 10000 tokens left, and the output limit of the command is 4096.
    relay = Relay(model.url, KEY, 1, 10, 10000, 4096, copy_workspace=lambda: lambda: Grade("fail", "", ""))
    server = RelayServer(str(tmp_path / "sock"), relay)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    # A side call, as the title call of the client: it names no max_tokens and no max_completion_tokens.
    status, _ = post(tmp_path / "sock", "/v1/chat/completions", {"messages": [{"role": "user", "content": "A title"}]})

    assert status == 200
    assert [body["max_tokens"] for _, body in model.seen] == [4096]


def test_the_relay_does_not_follow_a_redirect_with_the_key(tmp_path):
    seen = []  # (method, path, Authorization) of each request to the upstream

    class Redirects(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def answer(self):
            seen.append((self.command, self.path, self.headers["Authorization"]))
            self.send_response(302)
            self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST = answer

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Redirects)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    relay, sock = serve_relay(tmp_path, f"http://127.0.0.1:{upstream.server_port}")

    status, reply = post(sock, "/v1/chat/completions", {"messages": [], "tools": [{"type": "function"}]})

    assert (status, relay.records[0]["status"]) == (200, 302)  # the client gets the refusal
    assert REFUSAL_TEXT in reply
    assert seen == [("POST", "/v1/chat/completions", f"Bearer {KEY}")]
    assert relay.stop == "usage_unknown"


def test_a_request_of_a_parent_or_a_subagent_gets_the_grade_of_the_end_of_its_own_work(tmp_path):
    # Each step is the reply to the next work request below. A "write" reply is a tool call.
    model = ScriptedModel([{"write": "start the subagent"}, {"write": "42"}, {"say": "I wrote 42."},
                           {"write": "40"}, {"say": "Done."}])
    work_folder = ["fail"]  # what the grader finds now
    relay, sock = serve_relay(tmp_path, model.url, lambda: Grade(work_folder[0], "", ""))
    work = {"messages": [], "tools": [{"type": "function"}]}

    post(sock, "/v1/chat/completions", work, session="parent")  # the reply starts the subagent
    post(sock, "/v1/chat/completions", work, session="child")   # the reply writes 42
    work_folder[0] = "pass"
    post(sock, "/v1/chat/completions", work, session="child")   # a final text: the subagent ended
    post(sock, "/v1/chat/completions", work, session="parent")  # the reply writes 40
    work_folder[0] = "fail"
    post(sock, "/v1/chat/completions", work, session="parent")  # a final text
    final = relay.finish(client_broke=False)

    # The start of the subagent does not close request 1 with "fail". The later
    # edit of the parent does not change the grade of the subagent's last request.
    assert [(r["session"], r["grade"]["outcome"]) for r in relay.records] == [
        ("parent", "pass"), ("child", "pass"), ("child", "pass"), ("parent", "fail"), ("parent", "fail")]
    assert final["outcome"] == "fail"
    # The model got the header that a parent and its subagents share, for routing.
    assert {headers["x-opencode-session"] for headers, _ in model.seen} == {"session-1"}
    # The model side got the User-Agent of the client, by which the endpoint recognizes the client version.
    assert {headers["User-Agent"] for headers, _ in model.seen} == {"opencode/latest/2.2.7/cli"}


def test_a_reply_that_the_relay_cannot_read_is_kept_and_stops_the_run(tmp_path):
    unreadable = json.dumps({"choices": [None]}).encode()  # a null choice and no token count
    seen = []

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            seen.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(unreadable)))
            self.end_headers()
            self.wfile.write(unreadable)

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    relay, sock = serve_relay(tmp_path, f"http://127.0.0.1:{upstream.server_port}")
    work = {"messages": [], "tools": [{"type": "function"}]}

    post(sock, "/v1/chat/completions", work)
    _, second_reply = post(sock, "/v1/chat/completions", work)

    first, second = relay.records
    assert (first["status"], first["reply"], first["completion_tokens"]) == (200, unreadable.decode(), None)
    assert (relay.stop, second["refused"]) == ("usage_unknown", "usage_unknown")
    assert REFUSAL_TEXT in second_reply
    assert len(seen) == 1


@pytest.mark.parametrize("request_id", ["chatcmpl-SKY", ""])
def test_the_record_keeps_the_request_id_of_the_reply_when_there_is_one(tmp_path, request_id):
    upstream_reply = json.dumps({"choices": [{"message": {"content": "Done."}, "finish_reason": "stop"}],
                                 "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}})

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            if request_id:
                self.send_header("X-Request-ID", request_id)
            self.end_headers()
            self.wfile.write(upstream_reply.encode())

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    relay, sock = serve_relay(tmp_path, f"http://127.0.0.1:{upstream.server_port}")

    status, client_reply = post(sock, "/v1/chat/completions", {"messages": [], "tools": [{"type": "function"}]})

    assert (status, client_reply) == (200, upstream_reply)
    [record] = relay.records
    assert record.get("request_id") == (request_id or None)
    assert ("request_id" in record) == bool(request_id)
    assert relay.stop == ""


def test_each_task_runs_with_its_own_limits_and_its_row_shows_them(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1, limit_tokens=500)},
                                    "t02": {"task.json": toy_task("t02", limit_calls=5, limit_tokens=150)}})
    # t01 has one call. t02 has tokens for one request of 110 tokens and the start of a second.
    model = ScriptedModel([{"write": "41"}] * 3)

    _, rows, _ = run_phase0(tmp_path, FakeDocker(), model)

    assert [(r["task"], r["limit_calls"], r["limit_tokens"], r["stop"], r["calls"], r["tokens"], r["grade"])
            for r in rows] == [("t01", 1, 500, "call_limit", 1, 110, "fail"),
                               ("t02", 5, 150, "token_limit", 2, 220, "fail")]


@pytest.mark.parametrize("limits, error", [
    ({"limit_calls": 0}, "limit_calls must be a whole number from 1"),
    ({"limit_tokens": -1}, "limit_tokens must be a whole number from 1"),
    ({"limit_calls": True}, "limit_calls must be a whole number from 1"),
    ({"limit_tokens": None}, "task t01 has no limit_calls or no limit_tokens"),
])
def test_a_task_with_no_valid_limit_is_refused_before_the_command_makes_a_folder(tmp_path, capsys, limits, error):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", **limits)}})

    code, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]))

    assert code == 2
    assert error in capsys.readouterr().err
    assert not out.exists()


def test_a_client_that_goes_away_before_the_reply_does_not_lose_the_token_count(tmp_path):
    model = ScriptedModel([], tokens=10, delay_s=0.1)  # the reply starts after the client went away
    relay, sock = serve_relay(tmp_path, model.url)
    body = json.dumps({"messages": [], "stream": True}).encode()
    client = socket.socket(socket.AF_UNIX)
    client.connect(str(sock))

    client.sendall(b"POST /v1/chat/completions HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
    client.close()
    while not relay.records:  # the relay admitted the request
        time.sleep(0.01)
    relay.finish(client_broke=False)

    [record] = relay.records
    assert (record["status"], record["completion_tokens"], relay.tokens, relay.stop) == (200, 10, 110, "")


def test_a_request_that_waits_for_its_turn_keeps_the_state_of_its_arrival_and_stays_open(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.HEARTBEAT_S", 0.05)
    model = ScriptedModel([{"say": "Done."}])
    model.release_side_call.clear()  # the title call holds the turn
    work_folder = {"outcome": "fail"}
    relay, sock = serve_relay(tmp_path, model.url, grade=lambda: Grade(work_folder["outcome"], "", ""))

    title = open_reply(sock, "/v1/chat/completions", {"stream": True})
    assert model.got_side_call.wait(30)
    work = open_reply(sock, "/v1/chat/completions", {"stream": True, "tools": [{"type": "function"}]})
    while len(relay.records) < 2:  # the work request arrived
        time.sleep(0.01)
    work_folder["outcome"] = "pass"  # the work folder changes while the request waits
    wait_for_two_lines(work)
    requests_at_the_model_while_the_title_call_held_the_turn = len(model.seen)
    model.release_side_call.set()
    title.read()
    text = work.read().decode()

    assert requests_at_the_model_while_the_title_call_held_the_turn == 1
    assert relay.records[1]["observed"]["outcome"] == "fail"
    # The client got two lines while its request waited, and then the reply.
    assert work.status == 200
    assert "Done." in text


def test_an_upstream_that_runs_out_of_time_gives_one_error_record_and_no_more_lines(tmp_path, monkeypatch):
    def out_of_time(connection):
        raise TimeoutError("timed out")
    monkeypatch.setattr("http.client.HTTPConnection.connect", out_of_time)
    relay, sock = serve_relay(tmp_path, "http://127.0.0.1:1")

    status, reply = post(sock, "/v1/chat/completions", {"stream": True, "tools": [{"type": "function"}]})

    assert status == 200
    assert REFUSAL_TEXT in reply
    assert ": the model works" not in reply
    [record] = relay.records
    assert (record["status"], record["withheld"], relay.stop) == (502, True, "usage_unknown")
    assert "timed out" in record["reply"]


@pytest.mark.parametrize("total", [520, None])  # not the sum of the two other counts; no total
def test_a_reply_whose_total_is_not_the_sum_of_its_counts_stops_the_run(tmp_path, total):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=500)}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], reported={"total_tokens": total})

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert (row["status"], row["stop"], row["requests_without_usage"]) == ("infra_error", "usage_unknown", 1)
    # The client did not get the write of a reply that the relay could not count.
    assert [r["withheld"] for r in requests_of(out, row)] == [True]
    assert (row["check"], row["grade"]) == ("fail", "unverified")


class RetryingEndpoint:
    """An endpoint of arm B or C. For each request of the client it makes two
    model calls (or `calls`) at the engine door of the relay, and gives the first reply with its status."""

    def __init__(self, door: str, calls: int = 2):
        self.seen = []  # (headers, body) of each request of the client
        endpoint = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                endpoint.seen.append((dict(self.headers), body))
                replies = []
                for _ in range(calls):
                    connection = http.client.HTTPConnection(door)
                    connection.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
                    reply = connection.getresponse()
                    replies.append((reply.status, reply.headers["Content-Type"], reply.read()))
                    connection.close()
                status, content_type, data = replies[0]
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


def test_in_arm_b_the_limit_counts_the_calls_that_the_endpoint_makes_to_the_engine(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1)}})
    engine = ScriptedModel([{"write": "42"}])
    door = free_address()

    _, [row], out = run_phase0(tmp_path, FakeDocker(), engine, arm="B", endpoint=RetryingEndpoint(door), door=door)

    # The engine got the first call of the endpoint. The relay refused the second one.
    assert len(engine.seen) == 1
    assert engine.seen[0][1]["seed"] == 1
    assert (row["calls"], row["engine_calls"], row["tokens"], row["stop"]) == (1, 1, 110, "call_limit")
    kinds = [(r["kind"], r.get("refused")) for r in requests_of(out, row)]
    assert kinds == [("work", None), ("engine_call", None), ("engine_call", "call_limit"), ("work", "call_limit")]
    # The first call was inside the limit, so the client got its write.
    assert (row["status"], row["grade"]) == ("ok", "pass")


def test_in_arm_b_the_compute_of_the_row_is_the_compute_of_the_engine_calls(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=3)}})
    # The endpoint makes two calls for each client request. The relay refuses the fourth call.
    engine = ScriptedModel([{"write": "41"}, {"write": "41"}, {"write": "42"}], tokens=10, delay_s=0.05)
    door = free_address()

    _, [row], out = run_phase0(tmp_path, FakeDocker(), engine, arm="B", endpoint=RetryingEndpoint(door), door=door)

    requests = requests_of(out, row)
    engine_calls = [r for r in requests if r["kind"] == "engine_call" and "refused" not in r]
    client_requests = [r for r in requests if r["kind"] == "work" and "refused" not in r]
    assert (row["calls"], row["refused_requests"], row["generated_tokens"]) == (3, 2, 30)
    assert client_requests[0]["elapsed_s"] > 0  # it contains two engine calls, and it must not count again
    assert row["gpu_s"] == round(sum(r["elapsed_s"] for r in engine_calls), 3) > 0
    assert all("elapsed_s" not in r for r in requests if "refused" in r)


def test_a_run_goes_on_after_a_request_that_is_too_long_for_the_context(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"messages/2.md": "Go on.\n"}})
    # The engine refuses the only request of the first message. The second message writes the correct file.
    model = ScriptedModel([{"error": 400, "body": TOO_LONG}, {"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert (row["status"], row["grade"], row["stop"]) == ("ok", "pass", "client_ended")
    assert (row["context_refusals"], row["upstream_errors"], row["requests_without_usage"]) == (1, 0, 0)
    assert (row["calls"], row["tokens"]) == (3, 220)  # the refused call is a call, and it has no tokens
    refused = requests_of(out, row)[0]
    assert (refused["status"], refused["reply"], refused["call"]) == (400, TOO_LONG, 1)
    assert (refused["context_refused"], refused["withheld"], refused["usage_valid"]) == (True, False, True)
    assert (refused["prompt_tokens"], refused["completion_tokens"], refused["total_tokens"]) == (0, 0, 0)


def test_a_stream_client_gets_a_context_refusal_as_an_event_after_the_comment_lines(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.HEARTBEAT_S", 0.05)
    model = ScriptedModel([{"error": 400, "body": TOO_LONG}], delay_s=0.3)
    _, sock = serve_relay(tmp_path, model.url)

    status, reply = post(sock, "/v1/chat/completions", {"stream": True, "tools": [{"type": "function"}]})

    assert status == 200  # the headers went out before the engine replied
    *comments, event = reply.removesuffix("\n\n").split("\n\n")
    assert set(comments) == {": the model works"}
    error = json.loads(event.removeprefix("data: "))["error"]
    assert (error["type"], error["n_prompt_tokens"], error["n_ctx"]) == ("exceed_context_size_error", 3020, 1024)
    assert REFUSAL_TEXT not in reply


def test_a_client_that_asks_for_no_stream_gets_the_status_of_a_context_refusal(tmp_path):
    model = ScriptedModel([{"error": 400, "body": TOO_LONG}])
    _, sock = serve_relay(tmp_path, model.url)

    status, reply = post(sock, "/v1/chat/completions", {"tools": [{"type": "function"}]})

    assert (status, reply) == (400, TOO_LONG)


def test_the_engine_door_gives_the_status_and_the_body_of_a_context_refusal(monkeypatch):
    monkeypatch.setattr("phase0_relay.HEARTBEAT_S", 0.05)
    engine = ScriptedModel([{"error": 400, "body": TOO_LONG}], delay_s=0.3)  # slower than the comment lines
    relay = Relay("", KEY, 1, 10, 10000, 4096, copy_workspace=None, engine_url=engine.url)
    door = EngineDoor("127.0.0.1:0", relay)
    threading.Thread(target=door.serve_forever, daemon=True).start()

    connection = http.client.HTTPConnection("127.0.0.1", door.server_port)
    connection.request("POST", "/v1/chat/completions", json.dumps({"stream": True, "tools": [{"type": "function"}]}))
    answer = connection.getresponse()

    # A comment line before the status line would break this reply, and one after it would change the body.
    assert (answer.status, answer.headers["Content-Type"]) == (400, "application/json")
    assert answer.read().decode() == TOO_LONG


def test_in_arm_b_a_context_refusal_goes_through_both_doors_and_is_one_model_call(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"messages/2.md": "Go on.\n"}})
    engine = ScriptedModel([{"error": 400, "body": TOO_LONG}, {"write": "42"}, {"say": "Done."}])
    door, docker = free_address(), FakeDocker()

    _, [row], out = run_phase0(tmp_path, docker, engine, arm="B", endpoint=RetryingEndpoint(door, calls=1), door=door)

    # The endpoint got the status 400 and passed it on. The client got the error as an event.
    client_request, engine_call = requests_of(out, row)[:2]
    assert [(r["status"], r["context_refused"], r["withheld"]) for r in (client_request, engine_call)] == [
        (400, True, False)] * 2
    assert docker.seen_by_client[1] == f"data: {json.dumps(json.loads(TOO_LONG))}\n\n"
    assert (row["calls"], row["context_refusals"], row["upstream_errors"]) == (3, 1, 0)
    assert (row["status"], row["grade"]) == ("ok", "pass")


def test_in_arm_b_without_the_engine_door_a_context_refusal_is_one_model_call(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"messages/2.md": "Go on.\n"}})
    endpoint = ScriptedModel([{"error": 400, "body": TOO_LONG}, {"write": "42"}, {"say": "Done."}])

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), arm="B",
                             options=("--endpoint-url", endpoint.url, "--no-engine-door"))

    assert (row["calls"], row["context_refusals"], row["upstream_errors"]) == (3, 1, 0)
    assert (row["status"], row["grade"]) == ("ok", "pass")


@pytest.mark.parametrize(("status", "body"), [
    (400, '{"error":{"type":"invalid_request_error","message":"exceed_context_size_error"}}'),
    (400, '["exceed_context_size_error"]'),
    (400, "exceed_context_size_error"),  # no JSON
    (500, TOO_LONG),
])
def test_an_error_that_is_no_context_refusal_is_withheld_and_stops_the_run(tmp_path, status, body):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()

    _, [row], out = run_phase0(tmp_path, docker, ScriptedModel([{"error": status, "body": body}]))

    [record] = requests_of(out, row)
    assert (record["status"], record["withheld"], record["context_refused"]) == (status, True, False)
    assert REFUSAL_TEXT in docker.seen_by_client[-1]
    assert (row["status"], row["stop"]) == ("infra_error", "usage_unknown")
    assert (row["context_refusals"], row["upstream_errors"], row["requests_without_usage"]) == (0, 1, 1)


def test_a_client_that_repeats_a_refused_request_stops_at_the_call_limit(tmp_path):
    model = ScriptedModel([{"error": 400, "body": TOO_LONG}] * 11)
    relay, sock = serve_relay(tmp_path, model.url)  # its limit is 10 calls

    replies = [post(sock, "/v1/chat/completions", {"stream": True, "tools": [{"type": "function"}]})[1]
               for _ in range(11)]

    assert ["exceed_context_size_error" in reply for reply in replies] == [True] * 10 + [False]
    assert REFUSAL_TEXT in replies[10]
    assert (relay.calls, relay.stop, len(model.seen)) == (10, "call_limit", 10)


def test_a_task_whose_controls_do_not_separate_gets_no_run(tmp_path, capsys):
    # The untouched seed has the answer already, so a client that does nothing would pass.
    make_suite(tmp_path / "suite", {"t01": {"seed/answer.txt": "42"}})
    docker, model = FakeDocker(), ScriptedModel([{"say": "Done."}])

    code, _, out = run_phase0(tmp_path, docker, model)

    assert code == 2
    assert "t01: the untouched seed graded pass" in capsys.readouterr().err
    assert not docker.client_started
    assert not model.seen
    assert not (out / "runs.jsonl").exists()


def test_a_final_check_that_broke_stays_a_grader_error_also_when_the_run_passed_its_token_limit(tmp_path):
    # The one request uses 110 tokens, and each grader run of the run breaks.
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_tokens=90)}})

    _, [row], _ = run_phase0(tmp_path, FakeDocker(grader_exit=3), ScriptedModel([{"write": "42"}]))

    assert (row["status"], row["stop"], row["tokens"]) == ("ok", "token_limit", 110)
    assert (row["check"], row["grade"]) == ("grader_error", "grader_error")
    assert "the grader exited 3" in row["check_reason"]
    assert "the grader exited 3" in row["grade_reason"]


def test_the_row_carries_the_fields_of_the_task_specification_that_the_harness_does_not_use(tmp_path):
    fields = {"stratum": "long", "text_tokens": 900, "tokenizer": {"name": "toy", "sha256": "00"},
              "reference_files": ["notes.md"], "early_fact": None, "unrelated_messages": [2]}
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", **fields), "messages/2.md": "More.\n"}})

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"say": "Done."}] * 2))

    assert {key: row[key] for key in fields} == fields


def test_the_report_of_the_driver_gives_the_phase_0_numbers_of_a_passed_and_a_failed_run(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}, {"write": "41"}, {"say": "Done."}])
    _, _, out = run_phase0(tmp_path, FakeDocker(), model)
    capsys.readouterr()

    code = driver.main(["report", str(out / "runs.jsonl")])

    summary = json.loads(capsys.readouterr().out)
    assert code == 0
    assert (summary["runs"], summary["not_valid"], summary["final_check_errors"]) == (2, 0, 0)
    assert (summary["delivered"]["k"], summary["delivered"]["n"]) == (1, 2)
    assert summary["endings_of_runs_not_delivered"] == {"client_ended": 1}
    assert "sessions" not in summary
    assert "passed_not_completed" not in summary  # the words of the driver's own rows


def test_the_report_counts_a_broken_check_of_a_request_and_gives_the_session_scripts_and_the_obligations(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": three_message_task(stratum="long"), "t02": {}})
    # The session script does messages 1 and 3 and does not do message 2. The task of one message passes.
    model = ScriptedModel([{"write": "1"}, {"say": "Done."}, {"write": "1"}, {"say": "Done."},
                           {"write": "13"}, {"say": "Done."}, {"write": "42"}, {"say": "Done."}])
    fake = FakeDocker(obligations=THREE_OBLIGATIONS)
    checks_of_the_runs = []

    def docker(argv, **kw):
        """The first check after the client started breaks. The toy grader of t02 has no obligations."""
        if argv[:3] == ["docker", "run", "--rm"] and fake.client_started:
            checks_of_the_runs.append(argv)
            if len(checks_of_the_runs) == 1:
                return subprocess.CompletedProcess(argv, 3, "the grader broke", "")
        fake.obligations = THREE_OBLIGATIONS if any("/t01/" in a for a in argv) else None
        return fake(argv, **kw)

    _, rows, out = run_phase0(tmp_path, docker, model)
    capsys.readouterr()
    driver.main(["report", str(out / "runs.jsonl")])

    summary = json.loads(capsys.readouterr().out)
    assert [(r["check"], r["obligations_met"], r["obligations"]) for r in rows] == [("fail", 2, 3), ("pass", 0, 0)]
    assert (summary["runs"], summary["final_check_errors"], summary["check_errors_of_all_checks"]) == (2, 0, 1)
    assert (summary["delivered"]["k"], summary["delivered"]["n"]) == (1, 2)
    assert summary["obligations_met_share_of_each_long_task"] == [0.6667]
    scripts = summary["session_scripts"]
    assert (scripts["runs"], scripts["delivered"]["k"], scripts["obligations_met"]["share"]) == (1, 0, 0.6667)


def test_a_run_with_a_reply_that_has_no_token_total_is_not_delivered_also_when_its_check_passes(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    # The write is valid. The reply to the side call, which ends after the client, reports no total.
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], delay_s=0.05, side_reported={"total_tokens": None})
    docker = FakeDocker(late_side_call=model.got_side_call)

    _, [row], out = run_phase0(tmp_path, docker, model)
    capsys.readouterr()
    driver.main(["report", str(out / "runs.jsonl")])

    summary = json.loads(capsys.readouterr().out)
    assert (row["check"], row["status"], row["grade"]) == ("pass", "infra_error", "unverified")
    assert row["grader_state"] == "PASS"
    assert summary["passed"] == 1
    assert "no valid token count" in row["grade_reason"]
    assert (summary["runs"], summary["not_valid"], summary["delivered"]["k"], summary["delivered"]["n"]) == (1, 1, 0, 0)


def test_in_arm_b_an_endpoint_that_does_not_use_the_engine_door_gives_no_valid_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_calls=1)}})
    engine = ScriptedModel([])
    # This endpoint answers each request itself, as an endpoint does that calls the engine at another address.
    endpoint = ScriptedModel([{"write": "42"}, {"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(), engine, arm="B", endpoint=endpoint)

    # The relay counted no call for the first reply, so it stopped the run. The client did not get the write.
    [request] = requests_of(out, row)
    assert (request["status"], request["uncounted"], request["withheld"]) == (200, True, True)
    assert len(endpoint.seen) == 1
    assert (row["status"], row["stop"], row["calls"], row["check"], row["grade"]) == (
        "infra_error", "uncounted_reply", 0, "fail", "unverified")
    assert "--engine-door" in row["error"]


def test_in_arm_b_without_the_engine_door_the_relay_counts_each_endpoint_reply_as_one_call(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    engine = ScriptedModel([])
    engine.cache = [3, 3]  # what an earlier run left in the engine
    # This endpoint answers each request itself, as the endpoint of an install does.
    endpoint = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, FakeDocker(), engine, arm="B",
                               options=("--endpoint-url", endpoint.url, "--no-engine-door"))

    assert (row["status"], row["stop"], row["grade"]) == ("ok", "client_ended", "pass")
    assert row["calls"] == len(endpoint.seen) == 2
    assert row["prompt_tokens"] == 200  # the usage of the two endpoint replies
    assert not any(request.get("uncounted") for request in requests_of(out, row))
    assert (row["engine_door"], row["upstream"]) == (False, endpoint.url)
    # The command still erased the cache of the engine before the run, and the engine got no model call.
    assert (engine.cache, engine.seen) == ([0, 0], [])


def test_no_engine_door_with_an_engine_door_or_in_arm_a_does_not_start(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    endpoint = ScriptedModel([])

    with_door, _, _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), arm="B", endpoint=endpoint,
                                 options=("--no-engine-door",))
    in_arm_a, _, out = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]), options=("--no-engine-door",))

    assert (with_door, in_arm_a) == (2, 2)
    assert capsys.readouterr().err.count("--no-engine-door is for arm B or C, and not with --engine-door") == 2
    assert not out.exists()


def test_in_arm_b_the_engine_door_stays_open_for_a_request_that_the_client_did_not_wait_for(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    # Each reply of the engine takes 0.3 s. The client ends when the engine has the first call
    # of the side call. The endpoint makes the second call after that.
    engine = ScriptedModel([{"say": "Done."}, {"say": "Done."}], delay_s=0.1)
    door = free_address()
    docker = FakeDocker(late_side_call=engine.got_side_call)

    _, [row], out = run_phase0(tmp_path, docker, engine, arm="B", endpoint=RetryingEndpoint(door), door=door)

    kinds = [(r["kind"], r.get("status")) for r in requests_of(out, row)]
    assert kinds == [("work", 200), ("engine_call", 200), ("engine_call", 200),
                     ("side", 200), ("engine_call", 200), ("engine_call", 200)]
    assert (row["status"], row["engine_calls"], row["tokens"], row["upstream_errors"]) == ("ok", 4, 440, 0)


def test_a_launch_of_the_client_that_fails_keeps_the_messages_before_it(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"messages/2.md": "More.\n"}})
    fake = FakeDocker()

    def docker(argv, **kw):
        if argv[:2] == ["docker", "exec"] and "--continue" in argv:  # the launch of message 2
            raise OSError("docker is gone")
        return fake(argv, **kw)

    _, [row], out = run_phase0(tmp_path, docker, ScriptedModel([{"write": "42"}, {"say": "Done."}]))

    assert (row["messages_sent"], row["client_exits"], row["status"]) == (1, [0], "infra_error")
    assert row["error"] == "the client did not start on message 2: OSError: docker is gone"
    assert "[exit 0]\n[message 2 did not start: docker is gone]" in (out / "client" / "t01-A-s1.log").read_text()


def test_a_second_command_on_the_same_engine_is_refused_also_with_its_own_output_folder(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}])
    # The first command still runs: it holds the lock of the engine.
    first_command = os.open(phase0.engine_lock_file(model.url), os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(first_command, fcntl.LOCK_EX)

    code, _, _ = run_phase0(tmp_path, FakeDocker(), model)
    os.close(first_command)

    assert code == 2
    assert f"another command uses the engine {model.url}" in capsys.readouterr().err
    assert model.cache_seen == []  # the second command sent nothing to the engine
    code, rows, _ = run_phase0(tmp_path, FakeDocker(), model)
    assert code == 0
    assert len(rows) == 1


def test_the_command_continues_after_a_row_that_a_stopped_command_wrote_in_part(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}, {"say": "Done."}])
    _, [first], out = run_phase0(tmp_path, FakeDocker(), model, seeds="1")
    with open(out / "runs.jsonl", "a") as f:
        f.write('{"run": "t01-A-s2", "task": "t0')  # the command stopped in the write of the second row

    code, rows, _ = run_phase0(tmp_path, FakeDocker(), model, seeds="1,2")

    assert code == 0
    assert rows[0] == first
    assert [row["run"] for row in rows] == ["t01-A-s1", "t01-A-s2"]


def test_the_command_refuses_a_file_of_rows_with_a_damaged_line_before_its_end(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}])
    _, _, out = run_phase0(tmp_path, FakeDocker(), model, seeds="1")
    damaged = '{"run": "t01-A-s0", "ta\n' + (out / "runs.jsonl").read_text()
    (out / "runs.jsonl").write_text(damaged)

    code, _, _ = run_phase0(tmp_path, FakeDocker(), model, seeds="1,2")

    assert code == 2
    assert "has a line that is no row of a run" in capsys.readouterr().err
    assert (out / "runs.jsonl").read_text() == damaged


def test_a_request_that_arrives_while_a_check_runs_is_in_the_line_and_keeps_the_state_of_its_arrival(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.HEARTBEAT_S", 0.05)
    model = ScriptedModel([{"say": "Done."}, {"say": "Done."}])
    work_folder = {"outcome": "fail"}
    checks_can_end = threading.Event()

    def copy_workspace():
        at_the_copy = work_folder["outcome"]

        def slow_check():
            checks_can_end.wait(30)
            return Grade(at_the_copy, "", "")
        return slow_check
    relay = Relay(model.url, KEY, 1, 10, 10000, 4096, copy_workspace)
    server = RelayServer(str(tmp_path / "sock"), relay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    work = {"stream": True, "tools": [{"type": "function"}]}

    first = open_reply(tmp_path / "sock", "/v1/chat/completions", work, session="one")
    while len(relay.records) < 1:
        time.sleep(0.01)
    # the check of the first request still runs
    second = open_reply(tmp_path / "sock", "/v1/chat/completions", work, session="two")
    while len(relay.records) < 2:
        time.sleep(0.01)
    work_folder["outcome"] = "pass"  # the work folder changes after both requests arrived
    wait_for_two_lines(first)
    wait_for_two_lines(second)
    idle_while_the_checks_run = relay.wait_until_idle(0)
    checks_can_end.set()
    texts = [first.read().decode(), second.read().decode()]

    assert idle_while_the_checks_run is False
    assert [r["observed"]["outcome"] for r in relay.records] == ["fail", "fail"]
    # Each client got two lines while its check ran, and then the reply of the model.
    assert ["Done." in text for text in texts] == [True, True]


def test_a_broken_client_does_not_hold_the_command_until_the_model_replies(tmp_path, monkeypatch):
    monkeypatch.setattr("phase0_relay.FINISH_WAIT_S", 0.1)
    model = ScriptedModel([])
    model.release_side_call.clear()  # the model gives no reply
    relay, sock = serve_relay(tmp_path, model.url)
    replies = []
    request = threading.Thread(target=lambda: replies.append(post(sock, "/v1/chat/completions", {"stream": True})))
    request.start()
    assert model.got_side_call.wait(30)

    relay.close(client_broke=True)
    request.join(10)  # the relay cut the connection to the model, so the request ends
    the_request_ended_before_the_model_replied = not request.is_alive() and not model.release_side_call.is_set()
    model.release_side_call.set()

    assert the_request_ended_before_the_model_replied
    [(_, reply)] = replies
    assert REFUSAL_TEXT in reply
    assert relay.records[0]["unfinished"] is True
    assert "status" not in relay.records[0]


@pytest.mark.parametrize("limit, stop", [({"limit_calls": 1}, "call_limit"), ({"limit_tokens": 110}, "token_limit")])
def test_in_arm_b_a_run_that_reaches_its_limit_with_one_call_for_each_request_is_valid(tmp_path, limit, stop):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", **limit)}})
    engine = ScriptedModel([{"write": "42"}])  # the one call uses 110 tokens
    door = free_address()

    _, [row], out = run_phase0(tmp_path, FakeDocker(), engine, arm="B", endpoint=RetryingEndpoint(door, calls=1), door=door)

    # The relay refused the second request of the client itself. The endpoint did not get it.
    kinds = [(r["kind"], r.get("refused"), r.get("uncounted")) for r in requests_of(out, row)]
    assert kinds == [("work", None, None), ("engine_call", None, None), ("work", stop, None)]
    assert (row["status"], row["stop"], row["calls"], row["tokens"], row["grade"]) == ("ok", stop, 1, 110, "pass")


# completion_note_test.go of the endpoint expects the same text.
NOTE = "ATLAS note: changed files: a.py. No test command was recognized after the last change."


@pytest.mark.parametrize("sent, text", [
    ("Ready.\n\n" + NOTE, "Ready."),
    ("Ready.\n\n\n" + NOTE, "Ready.\n"),
    (NOTE, ""),
    ("Ready.\n\nThe tests ran.\n", "Ready.\n\nThe tests ran.\n"),
    ("The line is: " + NOTE, "The line is: " + NOTE),
])
def test_the_text_of_a_reply_has_no_completion_note(sent, text):
    complete = json.dumps({"choices": [{"message": {"role": "assistant", "content": sent}, "finish_reason": "stop"}]})
    deltas = [{"role": "assistant", "content": sent[:9]}, {"content": sent[9:]}, {}]
    stream = "".join("data: " + json.dumps({"choices": [{"delta": delta}]}) + "\n\n" for delta in deltas) + "data: [DONE]\n\n"

    assert reply_text(complete) == text
    assert reply_text(stream) == text


def phase0_row(task: str, **fields) -> dict:
    """A row of phase0.py with the fields that the report reads."""
    return dict({"run": f"{task}-A-s1", "task": task, "status": "ok", "stop": "client_ended", "check": "fail",
                 "grade": "fail", "grader_errors": 0, "messages": 1, "obligations": 0, "obligations_met": 0}, **fields)


def test_phase0_report_measures_only_conclusive_workspace_checks(tmp_path, capsys):
    rows = [phase0_row("private-pass", check="pass", grade="pass"), phase0_row("private-fail"),
            phase0_row("private-unchecked", check=None, grader_state="UNCHECKED", grade="unverified"),
            phase0_row("private-error", check="grader_error", grade="grader_error", grader_errors=1)]
    path = tmp_path / "runs.jsonl"
    for sample, expected_passes in [(rows, 1), (rows[2:], 0)]:
        path.write_text("".join(json.dumps(r) + "\n" for r in sample))
        assert driver.main(["report", str(path)]) == 0
        output = capsys.readouterr().out
        assert "private" not in output
        summary = json.loads(output)
        assert summary["runs"] == len(sample)
        assert (summary["unchecked"], summary["indeterminate"]) == (1, 1)
        assert summary["passed"] == summary["failed"] == summary["false_completed"] == expected_passes
        assert summary["graded"] == len(sample) - 2
        assert summary["pass_rate"] == summary["delivered"]
        assert summary["pass_rate"]["rate"] == (0.5 if expected_passes else None)
    assert summary["pass_rate"]["ci95"] is None


def test_the_report_gives_the_compute_of_all_runs_and_null_for_rows_from_before_gpu_s():
    rows = [phase0_row("t01", check="pass", grade="pass", generated_tokens=1000, gpu_s=1200.0),
            phase0_row("t02", generated_tokens=500, gpu_s=600.0)]

    summary = report.phase0_summary(rows)
    old_summary = report.phase0_summary([rows[0], phase0_row("t02")])

    # One delivered run in half an hour. The run that is not delivered also used compute.
    assert (summary["generated_tokens"], summary["gpu_hours"], summary["delivered_per_gpu_hour"]) == (1500, 0.5, 2.0)
    assert old_summary["generated_tokens"] is None
    assert old_summary["gpu_hours"] is None
    assert old_summary["delivered_per_gpu_hour"] is None


def test_the_share_of_a_long_task_leaves_out_a_broken_final_check_and_a_task_with_no_obligations():
    rows = [phase0_row("t01", stratum="long", obligations=4, obligations_met=1),
            phase0_row("t02", stratum="long", obligations=4, obligations_met=4, check="grader_error", grade="grader_error"),
            phase0_row("t03", stratum="long")]

    summary = report.phase0_summary(rows)

    assert summary["obligations_met_share_of_each_long_task"] == [0.25]
    assert (summary["final_check_errors"], summary["obligations_met"]) == (1, {"met": 1, "of": 4, "share": 0.25})


@pytest.mark.parametrize("phase0_side", ["results", "against"])
def test_the_report_refuses_to_compare_rows_of_phase_0_on_each_side(tmp_path, capsys, phase0_side):
    driver_rows, phase0_rows = tmp_path / "driver.jsonl", tmp_path / "phase0.jsonl"
    driver_rows.write_text(json.dumps({"status": "completed", "grade": "pass", "task": "t01", "kind": "bugfix"}) + "\n")
    phase0_rows.write_text(json.dumps(phase0_row("t01", status="infra_error", grade="unverified")) + "\n")
    results, against = (phase0_rows, driver_rows) if phase0_side == "results" else (driver_rows, phase0_rows)

    code = driver.main(["report", str(results), "--against", str(against)])

    printed = capsys.readouterr()
    assert code == 2
    assert printed.out == ""
    assert "--against is not for rows of phase0.py" in printed.err


@pytest.mark.parametrize("part", [b'{"run": "t01-A-s2", "task": "t0', b'{"run": "t01-A-s2", "task": "\xe2\x80'])
def test_the_command_changes_no_file_of_rows_that_it_refuses(tmp_path, capsys, part):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}, {"say": "Done."}])
    _, _, out = run_phase0(tmp_path, FakeDocker(), model, seeds="1")
    row = (out / "runs.jsonl").read_bytes()
    # The part of a row at the end has no line end. The second part ends inside a character of three bytes.
    damaged_before_the_end = b'{"run": "t01-A-s0", "ta\n' + row + part
    rows_of_arm_a = row + part

    (out / "runs.jsonl").write_bytes(damaged_before_the_end)
    code_damaged, _, _ = run_phase0(tmp_path, FakeDocker(), model, seeds="1,2")
    file_after_damaged = (out / "runs.jsonl").read_bytes()
    (out / "runs.jsonl").write_bytes(rows_of_arm_a)
    code_settings, _, _ = run_phase0(tmp_path, FakeDocker(), model, arm="B", endpoint=ScriptedModel([]), seeds="1,2")
    file_after_settings = (out / "runs.jsonl").read_bytes()
    code_same, rows, _ = run_phase0(tmp_path, FakeDocker(), model, seeds="1,2")

    assert (code_damaged, file_after_damaged) == (2, damaged_before_the_end)
    assert (code_settings, file_after_settings) == (2, rows_of_arm_a)
    # The command with the same settings removes the part and does that run again.
    assert code_same == 0
    assert [r["run"] for r in rows] == ["t01-A-s1", "t01-A-s2"]


def test_a_file_of_rows_with_bytes_that_are_no_text_in_a_complete_line_is_refused(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    (tmp_path / "out").mkdir(mode=0o700)
    (tmp_path / "out" / "runs.jsonl").write_bytes(b'{"run": "\xff"}\n')

    code, _, _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([]))

    assert code == 2
    assert "has a line that is no row of a run" in capsys.readouterr().err


def test_an_engine_whose_reply_is_no_http_gives_a_row_and_the_next_run_starts(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}})
    replies = [http.client.BadStatusLine("no http"), None]  # the erase of the cache: run 1 fails, run 2 works

    def clear_engine(engine_url, key):
        reply = replies.pop(0)
        if reply:
            raise reply
    monkeypatch.setattr(phase0, "clear_engine", clear_engine)

    code, rows, _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"write": "42"}, {"say": "Done."}]), seeds="1,2")

    assert code == 0
    assert [(r["status"], r["grade"]) for r in rows] == [("infra_error", "unverified"), ("ok", "pass")]
    assert "BadStatusLine" in rows[0]["error"]


# --- the limit of generated tokens: --generated-token-budget -----------------------

def test_without_the_option_the_limits_are_those_of_the_task_file(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"say": "Done."}]))

    assert (row["budget"], row["limit_calls"], row["limit_tokens"]) == ("all_tokens", 10, 10000)


@pytest.mark.parametrize(("stratum", "limit_calls", "limit_tokens"), [
    ("short", 36, 13000), ("medium", 64, 16000), ("long", 120, 25000)])
def test_prompt_tokens_have_no_limit_and_the_size_group_gives_the_limits(tmp_path, stratum, limit_calls, limit_tokens):
    # The limits in the task file would stop the run after its first call.
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum=stratum, limit_calls=1, limit_tokens=1)}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], tokens=10,
                          reported={"prompt_tokens": 50000, "total_tokens": 50010})

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), model, options=["--generated-token-budget"])

    assert (row["status"], row["stop"], row["grade"]) == ("ok", "client_ended", "pass")
    assert (row["budget"], row["limit_calls"], row["limit_tokens"]) == ("generated_tokens", limit_calls, limit_tokens)
    assert (row["tokens"], row["prompt_tokens"], row["generated_tokens"]) == (100020, 100000, 20)


def test_the_last_call_generates_what_is_left_and_the_final_work_folder_gives_the_grade(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    # Each reply uses all the tokens that its request permits. The client asks for 4096 each time.
    model = ScriptedModel([{"write": "41"}, {"write": "41"}, {"write": "41"}, {"write": "42"}], tokens=5000)

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model, options=["--generated-token-budget"])

    assert [body["max_tokens"] for _, body in model.seen] == [4096, 4096, 4096, 712]
    # The client got the reply of the fourth call and wrote 42. The relay refused the fifth request.
    requests = requests_of(out, row)
    assert (requests[3]["withheld"], requests[4]["refused"]) == (False, "token_limit")
    assert (row["status"], row["stop"], row["generated_tokens"], row["grade"]) == ("ok", "token_limit", 13000, "pass")


def test_a_run_that_the_limit_stopped_before_the_last_message_is_not_delivered(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short"), "messages/2.md": "More.\n"}})
    model = ScriptedModel([{"write": "42"}] * 4, tokens=5000)

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), model, options=["--generated-token-budget"])

    assert (row["stop"], row["messages_sent"], row["check"], row["grade"]) == ("token_limit", 1, "pass", "fail")
    assert row["grade_reason"] == "the client got 1 of the 2 messages of the task"


@pytest.mark.parametrize("arm", ["B", "C"])
def test_the_generated_tokens_of_each_engine_call_count_also_with_no_tool_definitions(tmp_path, arm):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    # The endpoint makes two calls for the title request, which has no tools, and two for the work request.
    engine = ScriptedModel([{"write": "42"}] * 2, tokens=5000)
    door = free_address()

    _, [row], _ = run_phase0(tmp_path, FakeDocker(title_call=engine.got_side_call), engine, arm=arm,
                             endpoint=RetryingEndpoint(door), door=door, options=["--generated-token-budget"])

    assert [("tools" in body, body["max_tokens"]) for _, body in engine.seen] == [
        (False, 4096), (False, 4096), (True, 4096), (True, 712)]
    assert (row["engine_calls"], row["generated_tokens"], row["stop"]) == (4, 13000, "token_limit")
    assert (row["status"], row["grade"]) == ("ok", "pass")


def test_the_call_limit_of_the_size_group_stops_a_run_of_small_calls(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    model = ScriptedModel([{"write": "42"}] * 37, tokens=10)

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), model, options=["--generated-token-budget"])

    assert len(model.seen) == 36
    assert (row["stop"], row["calls"], row["generated_tokens"], row["grade"]) == ("call_limit", 36, 360, "pass")


@pytest.mark.parametrize("fields", [{}, {"stratum": "huge"}])
def test_a_task_with_no_known_size_group_is_refused_before_any_run(tmp_path, capsys, fields):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")},
                                    "t02": {"task.json": toy_task("t02", **fields)}})
    model = ScriptedModel([])

    code, _, out = run_phase0(tmp_path, FakeDocker(), model, options=["--generated-token-budget"])

    assert code == 2
    assert "task t02 has the stratum" in capsys.readouterr().err
    assert model.seen == []
    assert not out.exists()


@pytest.mark.parametrize(("first", "second"), [([], ["--generated-token-budget"]), (["--generated-token-budget"], [])])
def test_the_command_refuses_to_continue_rows_of_the_other_budget(tmp_path, capsys, first, second):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", stratum="short")}})
    model = ScriptedModel([{"say": "Done."}])

    run_phase0(tmp_path, FakeDocker(), model, options=first)
    code, _, out = run_phase0(tmp_path, FakeDocker(), model, seeds="2", options=second)

    assert code == 2
    assert "other settings (budget)" in capsys.readouterr().err
    assert len((out / "runs.jsonl").read_text().splitlines()) == 1


# --- a task that brings its own image and its own limits ---------------------------

IMAGE_1, IMAGE_2 = "sha256:" + "1" * 64, "sha256:" + "2" * 64


def test_each_task_runs_and_is_graded_in_its_own_image_in_both_arms(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", image=IMAGE_1)},
                                    "t02": {"task.json": toy_task("t02", image=IMAGE_2)}})
    engine = ScriptedModel([{"say": "Done."}] * 4)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    docker = FakeDocker()
    out = tmp_path / "out"

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door], docker=docker)

    assert code == 0
    # The program of the client container is the Node of the client image, which is mounted in the task image.
    starts = [argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]
    assert [argv[-8:] for argv in starts] == [
        ["--mount", "type=image,source=sha256:client,target=/phase0-client",
         "--mount", "type=image,source=sha256:client,target=/usr/local/bin/rg,image-subpath=usr/local/bin/rg",
         "--entrypoint", "/phase0-client/usr/local/bin/node", image, "/phase0-client/forward.js"]
        for image in (IMAGE_1, IMAGE_1, IMAGE_2, IMAGE_2)]
    for argv in starts:
        assert argv[argv.index("--network") + 1] == "none"
        assert argv[argv.index("--user") + 1] == f"{os.getuid()}:{os.getgid()}"
    sends = [argv for argv in docker.calls if argv[:2] == ["docker", "exec"]]
    assert [argv[7:9] for argv in sends] == [
        ["/phase0-client/opt/phase0-client/node_modules/.bin/opencode", "run"]] * 4
    # The controls, the grade of each request and the final grade use the image of the task.
    grader_images = [argv[argv.index("timeout") + 1] for argv in docker.calls if argv[:3] == ["docker", "run", "--rm"]]
    assert grader_images[:6] == [IMAGE_1] * 3 + [IMAGE_2] * 3
    assert set(grader_images[6:]) == {IMAGE_1, IMAGE_2}
    rows = [json.loads(line) for arm in "AB" for line in (out / arm / "runs.jsonl").read_text().splitlines()]
    assert [(r["run"], r["task_image"]) for r in rows] == [
        ("t01-A-s1", IMAGE_1), ("t02-A-s1", IMAGE_2), ("t01-B-s1", IMAGE_1), ("t02-B-s1", IMAGE_2)]


def test_a_task_with_a_work_folder_and_a_grader_image_uses_them(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task(
        "t01", image=IMAGE_1, grader_image=IMAGE_2, work_folder="/app")}})
    docker = FakeDocker()

    _, [row], _ = run_phase0(tmp_path, docker, ScriptedModel([{"write": "42"}, {"say": "Done."}]))

    [start] = [argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]
    [message] = [argv for argv in docker.calls if argv[:2] == ["docker", "exec"]]
    graders = [argv for argv in docker.calls if argv[:3] == ["docker", "run", "--rm"]]
    assert "/app" in docker.mounts
    assert "/workspace" not in docker.mounts
    assert message[2:6] == ["-w", "/app", "-e", "PWD=/app"]
    # The client never starts from the grader image, and each grade does.
    assert IMAGE_1 in start
    assert IMAGE_2 not in start
    assert {argv[argv.index("timeout") + 1] for argv in graders} == {IMAGE_2}
    assert {argv[-1] for argv in graders} == {"/app"}
    assert (row["grade"], row["work_folder"]) == ("pass", "/app")


def test_a_task_with_no_image_runs_in_the_client_image_and_its_row_says_so(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()

    _, [row], _ = run_phase0(tmp_path, docker, ScriptedModel([{"say": "Done."}]))

    start = next(argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"])
    assert start[-1] == "sha256:client"
    assert "--mount" not in start
    assert row["task_image"] is None
    assert row["work_folder"] is None


@pytest.mark.parametrize("field", ["image", "grader_image"])
def test_an_image_that_docker_does_not_have_stops_the_command_before_the_first_run(tmp_path, capsys, field):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {"task.json": toy_task("t02", **{field: IMAGE_2})}})
    fake = FakeDocker()

    def docker(argv, **kw):
        if argv[:3] == ["docker", "image", "inspect"] and argv[-1] == IMAGE_2:
            return subprocess.CompletedProcess(argv, 1, "", "No such image")
        return fake(argv, **kw)

    code, _, out = run_phase0(tmp_path, docker, ScriptedModel([]))

    assert code == 2
    assert f"docker does not have the image {IMAGE_2} of task t02" in capsys.readouterr().err
    assert not fake.client_started
    assert not out.exists()


def test_the_generated_token_limit_of_the_task_goes_before_the_table_in_both_arms(tmp_path):
    # The table gives 36 calls and 13000 tokens for the stratum short.
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task(
        "t01", stratum="short", limit_calls=7, limit_generated_tokens=6000)}})
    engine = ScriptedModel([{"write": "42"}] * 4, tokens=5000)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    out = tmp_path / "out"

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door, "--generated-token-budget"],
                       docker=FakeDocker())

    assert code == 0
    rows = [json.loads(line) for arm in "AB" for line in (out / arm / "runs.jsonl").read_text().splitlines()]
    assert [(r["arm"], r["limit_calls"], r["limit_tokens"], r["generated_tokens"], r["stop"]) for r in rows] == [
        ("A", 7, 6000, 6000, "token_limit"), ("B", 7, 6000, 6000, "token_limit")]


def test_without_the_option_the_generated_token_limit_of_the_task_has_no_effect(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"task.json": toy_task("t01", limit_generated_tokens=5)}})

    _, [row], _ = run_phase0(tmp_path, FakeDocker(), ScriptedModel([{"say": "Done."}]))

    assert (row["budget"], row["limit_calls"], row["limit_tokens"], row["stop"]) == (
        "all_tokens", 10, 10000, "client_ended")


# --- arm both: one command runs arm A and arm B --------------------------------

def test_both_runs_two_tasks_and_two_seeds_in_alternating_order_with_the_key_only_in_arm_b(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    monkeypatch.setenv(phase0.KEY_ENV, KEY)
    engine = ScriptedModel([{"say": "Done."}] * 8)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    docker = FakeDocker()
    out = tmp_path / "out"

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1,2", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door], docker=docker)

    assert code == 0
    # The order comes from the sequence of the client containers, not from timestamps.
    started = [argv[argv.index("--name") + 1].removeprefix("phase0-").rsplit("-", 1)[0]
               for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]
    assert started == ["t01-A-s1", "t01-B-s1", "t02-A-s1", "t02-B-s1",
                       "t01-B-s2", "t01-A-s2", "t02-B-s2", "t02-A-s2"]
    rows_a = [json.loads(line) for line in (out / "A" / "runs.jsonl").read_text().splitlines()]
    rows_b = [json.loads(line) for line in (out / "B" / "runs.jsonl").read_text().splitlines()]
    assert [r["run"] for r in rows_a] == ["t01-A-s1", "t02-A-s1", "t01-A-s2", "t02-A-s2"]
    assert [r["arm"] for r in rows_a] == ["A"] * 4
    assert [r["run"] for r in rows_b] == ["t01-B-s1", "t02-B-s1", "t01-B-s2", "t02-B-s2"]
    assert [r["arm"] for r in rows_b] == ["B"] * 4
    assert not (out / "runs.jsonl").exists()
    assert (out / "A" / "requests" / "t01-A-s1.jsonl").is_file()
    assert (out / "B" / "requests" / "t01-B-s1.jsonl").is_file()
    # Only arm B sent the key, and it sent it to the endpoint. The bare engine got no key in arm A.
    assert [headers.get("Authorization") for headers, _ in endpoint.seen] == [f"Bearer {KEY}"] * 4
    assert [engine.seen[i][0].get("Authorization") for i in (0, 2, 5, 7)] == [None] * 4


def test_both_after_one_row_is_removed_runs_only_that_run_and_a_finished_command_sends_no_request(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}})
    monkeypatch.setenv(phase0.KEY_ENV, KEY)
    engine = ScriptedModel([{"say": "Done."}] * 5)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    docker = FakeDocker()
    out = tmp_path / "out"
    argv = [str(tmp_path / "suite"), "--arm", "both", "--seeds", "1,2", "--out", str(out),
            "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
            "--endpoint-url", endpoint.url, "--engine-door", door]

    assert phase0.main(argv, docker=docker) == 0
    rows_b = (out / "B" / "runs.jsonl").read_text().splitlines()
    (out / "B" / "runs.jsonl").write_text(
        "".join(line + "\n" for line in rows_b if json.loads(line)["run"] != "t01-B-s1"))

    assert phase0.main(argv, docker=docker) == 0

    started = [argv_ for argv_ in docker.calls if argv_[:3] == ["docker", "run", "-d"]]
    assert len(started) == 5
    assert started[-1][started[-1].index("--name") + 1].startswith("phase0-t01-B-s1-")
    assert len(engine.seen) == 5
    rows_a = [json.loads(line) for line in (out / "A" / "runs.jsonl").read_text().splitlines()]
    rows_b = [json.loads(line) for line in (out / "B" / "runs.jsonl").read_text().splitlines()]
    assert [r["run"] for r in rows_a] == ["t01-A-s1", "t01-A-s2"]
    assert [r["run"] for r in rows_b] == ["t01-B-s2", "t01-B-s1"]

    assert phase0.main(argv, docker=docker) == 0

    assert len(engine.seen) == 5
    assert len([argv_ for argv_ in docker.calls if argv_[:3] == ["docker", "run", "-d"]]) == 5


def test_both_refuses_changed_settings_also_when_the_first_arm_has_a_row(tmp_path, monkeypatch, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    monkeypatch.setenv(phase0.KEY_ENV, KEY)
    engine = ScriptedModel([{"say": "Done."}] * 2)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    docker = FakeDocker()
    out = tmp_path / "out"

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door], docker=docker)

    assert code == 0
    rows_a = (out / "A" / "runs.jsonl").read_text()
    rows_b = (out / "B" / "runs.jsonl").read_text()
    capsys.readouterr()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door, "--output-tokens", "2048"],
                       docker=docker)

    assert code == 2
    assert "other settings (output_tokens)" in capsys.readouterr().err
    assert len(engine.seen) == 2
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]) == 2
    assert (out / "A" / "runs.jsonl").read_text() == rows_a
    assert (out / "B" / "runs.jsonl").read_text() == rows_b


def test_both_without_the_endpoint_or_the_engine_door_or_with_no_engine_door_does_not_start(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    engine = ScriptedModel([])
    endpoint = ScriptedModel([])
    door = free_address()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1",
                        "--out", str(tmp_path / "out-no-endpoint"),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--engine-door", door], docker=FakeDocker())
    assert code == 2
    assert "both" in capsys.readouterr().err
    assert not (tmp_path / "out-no-endpoint").exists()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1",
                        "--out", str(tmp_path / "out-no-door"),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url], docker=FakeDocker())
    assert code == 2
    assert "both" in capsys.readouterr().err
    assert not (tmp_path / "out-no-door").exists()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1",
                        "--out", str(tmp_path / "out-no-engine-door"),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--no-engine-door"], docker=FakeDocker())
    assert code == 2
    assert "both" in capsys.readouterr().err
    assert not (tmp_path / "out-no-engine-door").exists()
    assert engine.seen == []


def test_a_command_that_continues_checks_controls_only_of_tasks_with_a_run_to_do(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {"seed/answer.txt": "42"}})
    model = ScriptedModel([{"say": "Done."}])
    out = tmp_path / "out"

    code = phase0.main([str(tmp_path / "suite"), "--arm", "A", "--seeds", "1", "--tasks", "t01",
                        "--out", str(out), "--grader-image", "grader", "--client-image", "client",
                        "--engine-url", model.url], docker=FakeDocker())

    assert code == 0
    capsys.readouterr()
    docker = FakeDocker()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "A", "--seeds", "1", "--tasks", "t01,t02",
                        "--out", str(out), "--grader-image", "grader", "--client-image", "client",
                        "--engine-url", model.url], docker=docker)

    assert code == 2
    assert "t02: the untouched seed graded pass" in capsys.readouterr().err
    # Only the three controls of t02 ran. The finished task t01 had no check.
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "--rm"]]) == 3
    assert not docker.client_started
    assert len(model.seen) == 1
    assert len((out / "runs.jsonl").read_text().splitlines()) == 1


def test_both_with_a_bad_control_of_the_second_task_starts_no_run_of_the_first_task(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {"seed/answer.txt": "42"}})
    engine = ScriptedModel([])
    endpoint = ScriptedModel([])
    docker = FakeDocker()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1,2,3", "--out", str(tmp_path / "out"),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", free_address()], docker=docker)

    assert code == 2
    assert "t02: the untouched seed graded pass" in capsys.readouterr().err
    # Three controls for each of the two tasks. The three seeds and two arms add no check.
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "--rm"]]) == 6
    assert not docker.client_started
    assert (engine.seen, endpoint.seen) == ([], [])


def test_both_checks_the_controls_of_each_task_one_time_before_the_first_run(tmp_path, monkeypatch):
    make_suite(tmp_path / "suite", {"t01": {}, "t02": {}})
    engine = ScriptedModel([{"say": "Done."}] * 8)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    docker = FakeDocker()
    checks = []  # (the task, whether a client container started before the check)
    check_controls = phase0.check_controls

    def recorded_check(task, image, run):
        checks.append((task.id, docker.client_started))
        return check_controls(task, image, run)

    monkeypatch.setattr(phase0, "check_controls", recorded_check)

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1,2", "--out", str(tmp_path / "out"),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door], docker=docker)

    assert code == 0
    assert checks == [("t01", False), ("t02", False)]
    containers = [argv[2] for argv in docker.calls if argv[:2] == ["docker", "run"]]
    assert containers.index("-d") == 6  # three grader containers for each task, and then the first client
    assert containers.count("-d") == 8


def test_both_holds_the_locks_of_the_engine_and_of_the_two_folders_until_it_ends(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    engine = ScriptedModel([{"say": "Done."}] * 4)
    door = free_address()
    endpoint = RetryingEndpoint(door, calls=1)
    fake = FakeDocker()
    out = tmp_path / "out"
    (out / "A").mkdir(mode=0o700, parents=True)
    (out / "B").mkdir(mode=0o700)
    locked_paths = [phase0.engine_lock_file(engine.url), out / "A", out / "B"]
    tries = []  # for each try of another command: whether it got the lock

    def docker(argv, **kw):
        if fake.client_started:
            for path in locked_paths:
                other_command = os.open(path, os.O_RDONLY)
                tries.append(phase0.lock(other_command))
                os.close(other_command)
        return fake(argv, **kw)

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1,2", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", endpoint.url, "--engine-door", door], docker=docker)

    assert code == 0
    assert len(tries) > 0
    assert not any(tries)


def test_both_refuses_other_settings_in_the_folder_of_arm_b_before_a_run_of_arm_a(tmp_path, capsys):
    make_suite(tmp_path / "suite", {"t01": {}})
    out = tmp_path / "out"
    (out / "B").mkdir(mode=0o700, parents=True)
    (out / "B" / "runs.jsonl").write_text('{"run": "t01-B-s1", "arm": "B", "output_tokens": 2048}\n')
    engine = ScriptedModel([{"say": "Done."}])
    docker = FakeDocker()

    code = phase0.main([str(tmp_path / "suite"), "--arm", "both", "--seeds", "1", "--out", str(out),
                        "--grader-image", "grader", "--client-image", "client", "--engine-url", engine.url,
                        "--endpoint-url", ScriptedModel([]).url, "--engine-door", free_address()], docker=docker)

    assert code == 2
    assert f"{out / 'B' / 'runs.jsonl'} has rows of a command with other settings" in capsys.readouterr().err
    assert not docker.client_started
    assert engine.seen == []
