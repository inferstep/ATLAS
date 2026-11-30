"""The Phase 0 run harness (scripts/eval/phase0.py and phase0_relay.py), on synthetic tasks.

No test calls docker, a real client or a model. Three fakes stand in:
- ScriptedModel is the engine or the endpoint: it answers each work request
  with the next step of a script.
- FakeDocker is docker. `docker exec ... opencode run` runs a scripted client
  that does the tool calls of the model in the work folder that the harness
  mounted, at the working directory that the harness set.
- The grader of a toy task passes when answer.txt holds 42.
"""
import http.client
import json
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import phase0
import suite as S
from phase0_relay import REFUSAL_TEXT

GRADER_TEXT = "HIDDEN-GRADER-TEXT"
KEY = "sk-the-real-key"


# --- the fakes -------------------------------------------------------------------

def make_suite(root: Path, tasks: dict) -> Path:
    """A frozen toy suite. `tasks` gives for each task id its files beyond the defaults."""
    manifest = {"suite": "toy", "tasks": []}
    for task_id, extra in tasks.items():
        files = {"task.json": json.dumps({"id": task_id, "mode": "work", "runtime": "python3.13",
                                          "network": False, "grader_timeout_s": 60}),
                 "prompt.md": "Write answer.txt containing 42.\n",
                 "grade": f"#!/bin/sh\n# {GRADER_TEXT}\ngrep -q 42 answer.txt\n",
                 "seed/README": "toy\n", **extra}
        for rel, text in files.items():
            (root / "tasks" / task_id / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / "tasks" / task_id / rel).write_text(text)
        manifest["tasks"].append({"id": task_id, "files": {
            rel: S.sha256_file(root / "tasks" / task_id / rel) for rel in files}})
    (root / "suite.json").write_text(json.dumps(manifest))
    return root


class ScriptedModel:
    """An OpenAI-compatible server. Each work request gets the next step of
    `steps`: {"write": text} is a tool call that writes answer.txt, and
    {"say": text} is a final text. Each reply generates `tokens` tokens, or
    fewer when the request permits fewer. A side call gets a title."""

    def __init__(self, steps: list, tokens: int = 10, delay_s: float = 0.0):
        self.steps, self.tokens, self.delay_s = list(steps), tokens, delay_s
        self.seen = []  # (headers, body) of each request
        model = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                model.seen.append((dict(self.headers), body))
                step = model.steps.pop(0) if body.get("tools") else {"say": "A title"}
                if "write" in step:
                    delta = {"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {
                        "name": "write", "arguments": json.dumps({"filePath": "answer.txt", "content": step["write"]})}}]}
                else:
                    delta = {"content": step["say"]}
                usage = {"prompt_tokens": 100, "completion_tokens": min(model.tokens, body["max_tokens"])}  # the relay always sets the limit
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for chunk in ({"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                              {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                              {"choices": [], "usage": usage}):
                    time.sleep(model.delay_s)
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


class FakeDocker:
    """Stands in for subprocess.run on docker commands."""

    def __init__(self, title_call: bool = False, grader_exit=None):
        self.title_call = title_call    # the client sends a side call that runs beside its first work request
        self.grader_exit = grader_exit  # an exit code for each grader run, in place of the toy grader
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
            volumes = [argv[i + 1].split(":") for i, a in enumerate(argv) if a == "-v"]
            self.mounts = {v[1]: Path(v[0]) for v in volumes}
            self.workspace_at_start.append(sorted(p.name for p in self.mounts["/workspace"].iterdir()))
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:2] == ["docker", "exec"]:
            return subprocess.CompletedProcess(argv, 0, self.client(argv), "")
        if argv[:2] == ["docker", "rm"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:3] == ["docker", "run", "--rm"]:
            return self.grader(argv)
        raise AssertionError(f"unexpected command: {argv}")

    def grader(self, argv):
        """Passes when the copy's answer.txt holds 42. It also writes into the copy."""
        copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
        (copy / "grader-was-here").write_text("x")
        if self.grader_exit is not None:
            return subprocess.CompletedProcess(argv, self.grader_exit, "the grader broke", "")
        ok = (copy / "answer.txt").is_file() and "42" in (copy / "answer.txt").read_text()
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
            time.sleep(0.05)  # the title call arrives first; a slow model has not answered it yet
        while True:
            text, calls = self.ask({"messages": messages, "stream": True, "max_tokens": 4096,
                                    "tools": [{"type": "function", "function": {"name": "write"}}]})
            if not calls:
                return text  # the title call ended before: the relay sends one request at a time
            for call in calls:
                arguments = json.loads(call["function"]["arguments"])
                (cwd / arguments["filePath"]).write_text(arguments["content"])
            messages.append({"role": "tool", "content": "Wrote file successfully."})

    def ask(self, body: dict) -> tuple:
        """One request through the relay's socket. Gives (text, tool calls)."""
        connection = http.client.HTTPConnection("localhost")
        connection.sock = socket.socket(socket.AF_UNIX)
        connection.sock.connect(str(self.mounts["/relay"] / "sock"))
        connection.request("POST", "/v1/chat/completions", json.dumps(body),
                           {"Content-Type": "application/json", "Authorization": "Bearer phase0"})
        reply = connection.getresponse().read().decode()
        connection.close()
        self.seen_by_client += [json.dumps(body), reply]
        deltas = [json.loads(line[5:])["choices"][0]["delta"] for line in reply.splitlines()
                  if line.startswith("data: {") and json.loads(line[5:])["choices"]]
        text = "".join(d.get("content") or "" for d in deltas)
        return text, [call for d in deltas for call in d.get("tool_calls", [])]


def run_phase0(tmp_path, docker, model, arm="A", seeds="1", max_turns=10, max_tokens=1000, endpoint=None):
    """Run the command on the suite in tmp_path/suite. Gives (exit code, rows, out folder)."""
    out = tmp_path / "out"
    argv = [str(tmp_path / "suite"), "--arm", arm, "--seeds", seeds, "--out", str(out),
            "--max-turns", str(max_turns), "--max-tokens", str(max_tokens),
            "--grader-image", "grader", "--client-image", "client", "--engine-url", model.url]
    code = phase0.main(argv + (["--endpoint-url", endpoint.url] if endpoint else []), docker=docker)
    rows = [json.loads(line) for line in (out / "runs.jsonl").read_text().splitlines()] if code == 0 else []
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
    assert [(r["status"], r["stop"], r["grade"], r["turns"]) for r in rows] == [("ok", "client_ended", "pass", 2)] * 4
    # No run saw the answer.txt of the run before it.
    assert docker.workspace_at_start == [["README"]] * 4
    # Each row names its private request records, and the model got the seed of the run.
    assert [len(requests_of(out, r)) for r in rows] == [2, 2, 2, 2]
    assert [body["seed"] for _, body in model.seen] == [1, 1, 1, 1, 2, 2, 2, 2]


def test_the_same_command_again_continues_after_the_last_row(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"say": "Done."}])

    run_phase0(tmp_path, FakeDocker(), model)
    code, rows, _ = run_phase0(tmp_path, FakeDocker(), model)  # the script is empty: a new run would fail

    assert code == 0
    assert [r["run"] for r in rows] == ["t01-A-s1"]


def test_each_request_gets_the_grade_of_the_work_folder_after_its_actions(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()
    # Wrong, then correct, then wrong again. The turn limit ends the run after the third write.
    model = ScriptedModel([{"write": "41"}, {"write": "42"}, {"write": "40"}])

    _, [row], out = run_phase0(tmp_path, docker, model, max_turns=3)

    requests = requests_of(out, row)
    assert [r.get("grade", {}).get("outcome") for r in requests] == ["fail", "pass", "fail", None]
    assert [r["turn"] for r in requests[:3]] == [1, 2, 3]
    # The write of the last admitted request is graded, and it is the grade of the run.
    assert (out / "workspaces" / "t01-A-s1" / "answer.txt").read_text() == "40"
    assert (row["grade"], row["stop"], row["turns"]) == ("fail", "turn_limit", 3)
    # The fake grader wrote into each copy that it graded. The work folder has no such file.
    assert not (out / "workspaces" / "t01-A-s1" / "grader-was-here").exists()


def test_the_turn_limit_refuses_the_next_work_request_and_the_model_does_not_get_it(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"write": "42"}, {"write": "40"}])

    _, [row], out = run_phase0(tmp_path, docker, model, max_turns=2)

    assert (row["stop"], row["turns"], row["refused_requests"], row["grade"]) == ("turn_limit", 2, 1, "pass")
    assert len(model.seen) == 2
    assert requests_of(out, row)[2]["refused"] == "turn_limit"
    assert REFUSAL_TEXT in docker.seen_by_client[-1]


def test_the_token_limit_cuts_the_last_request_and_refuses_the_next(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    # Each reply wants 10 tokens. 25 tokens permit 10, 10 and then only 5.
    model = ScriptedModel([{"write": "41"}, {"write": "41"}, {"write": "42"}, {"write": "40"}], tokens=10)

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model, max_tokens=25)

    # The client asks for 4096 each time. The relay gives the model what is left of the run.
    assert [body["max_tokens"] for _, body in model.seen] == [25, 15, 5]
    assert (row["stop"], row["tokens"], row["turns"], row["grade"]) == ("token_limit", 25, 3, "pass")
    assert requests_of(out, row)[3]["refused"] == "token_limit"


def test_the_speed_of_the_model_does_not_change_the_stop_or_the_grades(tmp_path):
    steps = [{"write": "41"}, {"write": "42"}, {"write": "40"}, {"say": "Done."}]
    results = []
    for name, delay_s in (("fast", 0.0), ("slow", 0.2)):
        make_suite(tmp_path / name / "suite", {"t01": {}})
        _, [row], out = run_phase0(tmp_path / name, FakeDocker(title_call=True), ScriptedModel(steps, delay_s=delay_s),
                                   max_tokens=35)
        grades = [r.get("grade", {}).get("outcome") for r in requests_of(out, row)]
        results.append((row["stop"], row["turns"], row["tokens"], row["grade"], grades))

    assert results[0] == results[1]
    assert results[0][:4] == ("token_limit", 3, 35, "fail")


def test_a_broken_grader_is_a_grader_error_and_has_its_own_count(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    docker = FakeDocker(grader_exit=3)
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    assert (row["status"], row["grade"], row["grader_errors"]) == ("ok", "grader_error", 2)
    assert [r["grade"]["outcome"] for r in requests_of(out, row)] == ["grader_error", "grader_error"]


def test_a_side_call_is_no_turn_but_its_tokens_count(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {}})
    model = ScriptedModel([{"write": "42"}, {"say": "Done."}], tokens=10)

    _, [row], out = run_phase0(tmp_path, FakeDocker(title_call=True), model)

    requests = requests_of(out, row)
    assert [(r["kind"], r["turn"]) for r in requests] == [("side", 0), ("work", 1), ("work", 2)]
    assert "grade" not in requests[0]
    assert (row["turns"], row["side_calls"], row["tokens"], row["prompt_tokens"]) == (2, 1, 30, 300)


def test_the_messages_of_a_task_go_into_one_session_in_order(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"prompt-2.md": "Now make it 42.\n"}})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"say": "Done."}, {"write": "42"}, {"say": "Done again."}])

    _, [row], out = run_phase0(tmp_path, docker, model)

    sends = [argv for argv in docker.calls if argv[:2] == ["docker", "exec"]]
    assert [argv[-1] for argv in sends] == ["Write answer.txt containing 42.\n", "Now make it 42.\n"]
    assert ["--continue" in argv for argv in sends] == [False, True]
    assert len([argv for argv in docker.calls if argv[:3] == ["docker", "run", "-d"]]) == 1
    assert [r["grade"]["outcome"] for r in requests_of(out, row)] == ["fail", "fail", "pass", "pass"]
    assert (row["messages_sent"], row["grade"]) == (2, "pass")


def test_no_message_is_sent_after_the_limit_of_the_run(tmp_path):
    make_suite(tmp_path / "suite", {"t01": {"prompt-2.md": "Now make it 42.\n"}})
    docker = FakeDocker()
    model = ScriptedModel([{"write": "41"}, {"write": "41"}])

    _, [row], _ = run_phase0(tmp_path, docker, model, max_turns=1)

    assert (row["messages_sent"], row["stop"], row["grade"]) == (1, "turn_limit", "fail")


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
    assert GRADER_TEXT in requests_of(out, row)[0]["grade"]["output"]
    # The client's side: its requests and replies, its transcript, its work folder, its container.
    client_side = docker.seen_by_client + [(out / "client" / "t01-A-s1.log").read_text()]
    client_side += [p.read_text() for p in (out / "workspaces" / "t01-A-s1").iterdir()]
    client_side += [" ".join(argv) for argv in docker.calls if argv[:3] == ["docker", "run", "-d"] or argv[1] == "exec"]
    # The client container mounts no folder that holds the records or the task's grader.
    assert not any(str(host).startswith((str(out / "requests"), str(tmp_path / "suite")))
                   for host in docker.mounts.values())
    for text in client_side:
        assert GRADER_TEXT not in text and KEY not in text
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
    model = ScriptedModel([])
    model.server.shutdown()
    model.server.server_close()

    _, [row], out = run_phase0(tmp_path, FakeDocker(), model)

    assert (row["status"], row["grade"], row["turns"]) == ("infra_error", "fail", 1)
    assert "upstream" in row["error"]
    assert requests_of(out, row)[0]["status"] == 502
