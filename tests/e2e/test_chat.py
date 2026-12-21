"""Run the test chat through the registered handler. Set ATLAS_TEST_CLI to test an installation."""

import json
import os
import subprocess
import sys
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest

from .conftest import TOKEN_SCORE_FIELDS

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def chat_endpoint(tmp_path_factory):
    binary = tmp_path_factory.mktemp("endpoint") / "serve"
    subprocess.run(["go", "build", "-o", binary, "./internal/endpoint/chatclient"],
                   cwd=ROOT / "services/proxy", check=True, timeout=180)
    return binary


@contextmanager
def endpoint_with_engine(binary, respond, home):
    class Engine(BaseHTTPRequestHandler):
        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(request)
            reply = respond(len(requests))
            self.send_response(200 if self.path == "/v1/chat/completions" else 404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())

    requests = []
    with HTTPServer(("127.0.0.1", 0), Engine) as engine:
        thread = Thread(target=engine.serve_forever)
        thread.start()
        try:
            origin = f"http://127.0.0.1:{engine.server_port}"
            # The endpoint saves its sessions under HOME.
            with subprocess.Popen([binary, origin], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, env={"HOME": str(home)}) as server:
                try:
                    yield server.stdout.readline().strip(), requests
                finally:
                    server.stdin.close()
                    server.wait(timeout=10)
        finally:
            engine.shutdown()
            thread.join()


def atlas_command():
    # CI runs from the checkout. An installed run has no checkout on the import path.
    executable = os.environ.get("ATLAS_TEST_CLI")
    return [executable] if executable else [sys.executable, "-m", "atlas"]


def run_chat(address, scratch, flags):
    executable = os.environ.get("ATLAS_TEST_CLI")
    command = atlas_command()
    return subprocess.run(
        [*command, "chat", *flags], input="Test the files.\n", capture_output=True, text=True,
        cwd=scratch.parent, timeout=15,
        env={"PATH": "", "PYTHONPATH": "" if executable else str(ROOT), "TMPDIR": str(scratch),
             "ATLAS_PROXY_URL": address, "ATLAS_API_KEY": "test-client-key",
             "ATLAS_MODEL_NAME": "test-model"},
    )


def run_record(home, flags):
    executable = os.environ.get("ATLAS_TEST_CLI")
    return subprocess.run(
        [*atlas_command(), "record", *flags], capture_output=True, text=True, timeout=15,
        env={"PATH": "", "PYTHONPATH": "" if executable else str(ROOT), "HOME": str(home)},
    )


def run_doctor(address, home, scratch, flags, key="test-client-key"):
    executable = os.environ.get("ATLAS_TEST_CLI")
    return subprocess.run(
        [*atlas_command(), "doctor", "--live", *flags], capture_output=True, text=True,
        cwd=scratch.parent, timeout=60,
        env={"PATH": "", "PYTHONPATH": "" if executable else str(ROOT), "TMPDIR": str(scratch),
             "HOME": str(home), "ATLAS_PROXY_URL": address, "ATLAS_API_KEY": key,
             "ATLAS_MODEL_NAME": "test-model"},
    )


def tool_call(call_id, name, path, **arguments):
    return {"id": call_id, "type": "function", "function": {
        "name": name, "arguments": json.dumps({"path": str(path), **arguments})}}


def completion(message, reason):
    return {"choices": [{"message": message, "finish_reason": reason}]}


@pytest.mark.parametrize("flags", [[], ["--json"]], ids=["text", "json"])
def test_chat_returns_each_file_result_to_the_endpoint(chat_endpoint, tmp_path, flags):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    calls = [
        tool_call("w", "write_file", "note", content="first\r\nsecond"),
        tool_call("r", "read_file", "note"),
        tool_call("l", "list_directory", "."),
    ]
    assistant = {"role": "assistant", "content": None, "tool_calls": calls}
    final = {"role": "assistant", "content": "I read the note."}
    replies = [completion(assistant, "tool_calls"), completion(final, "stop")]
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], tmp_path) as (address, requests):
        run = run_chat(address, scratch, flags)

    assert run.returncode == 0, run.stderr
    assert list(scratch.iterdir()) == []
    first, second = requests
    # The engine gave no token scores, and the command asks for none (ADR 0028).
    assert first.keys().isdisjoint(TOKEN_SCORE_FIELDS), sorted(first)
    assert second.keys().isdisjoint(TOKEN_SCORE_FIELDS), sorted(second)
    assert first["model"] == "test-model"
    assert first["messages"] == [{"role": "user", "content": "Test the files."}]
    functions = [tool["function"] for tool in first["tools"] if tool["type"] == "function"]
    assert len(first["tools"]) == 3
    assert {f["name"]: f["parameters"]["required"] for f in functions} == {
        "list_directory": ["path"], "read_file": ["path"], "write_file": ["path", "content"]}
    assert second["tools"] == first["tools"]
    assert second["messages"][:2] == [*first["messages"], assistant]
    results = second["messages"][2:]
    assert [(r["role"], r["tool_call_id"]) for r in results] == [
        ("tool", "w"), ("tool", "r"), ("tool", "l")]
    assert [json.loads(r["content"]) for r in results] == [
        {"written": True}, {"content": "first\r\nsecond"}, {"entries": ["note"]}]
    if flags:
        output = json.loads(run.stdout)
        turn_id = output.pop("turn_id")
        assert turn_id
        assert output == {"messages": [*second["messages"], final], "reply": final["content"]}
    else:
        assert run.stdout == final["content"] + "\n"


def test_endpoint_forwards_the_token_score_fields_of_the_client(chat_endpoint, tmp_path):
    # A client can ask for token scores itself. The endpoint keeps the fields of the client (ADR 0028).
    tools = [{"type": "function", "function": {
        "name": "read_file", "parameters": {"type": "object", "properties": {}}}}]
    body = {"model": "test-model", "messages": [{"role": "user", "content": "Say hello."}],
            "tools": tools, "logprobs": True, "top_logprobs": 2, "n_probs": 2}
    final = {"role": "assistant", "content": "Hello."}
    with endpoint_with_engine(chat_endpoint, lambda n: completion(final, "stop"), tmp_path) as (address, requests):
        post = urllib.request.Request(f"{address}/v1/chat/completions", data=json.dumps(body).encode(),
                                      headers={"Authorization": "Bearer test-client-key",
                                               "Content-Type": "application/json"})
        with urllib.request.urlopen(post, timeout=15) as response:
            reply = json.load(response)

    assert reply["choices"][0]["message"]["content"] == "Hello."
    [sent] = requests
    assert (sent["logprobs"], sent["top_logprobs"], sent["n_probs"]) == (True, 2, 2)


def test_chat_refuses_outside_paths_and_cleans_up_on_failure(chat_endpoint, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    private = outside / "private-name"
    private.write_text("private contents")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    calls = []

    def respond(number):
        if number == 2:
            return {"choices": []}  # Fail after receiving every tool result.
        root, = scratch.iterdir()
        (root / "dir-link").symlink_to(outside, target_is_directory=True)
        (root / "file-link").symlink_to(private)
        for label, directory, file in [
            ("parent", "../../outside", "../../outside/private-name"),
            ("absolute", outside, private),
            ("link", "dir-link", "file-link"),
        ]:
            calls.extend([
                tool_call("list-" + label, "list_directory", directory),
                tool_call("read-" + label, "read_file", file),
                tool_call("write-" + label, "write_file", file, content="changed"),
            ])
        calls.append(tool_call("new", "write_file", "dir-link/new-file", content="new"))
        return completion({"role": "assistant", "content": None, "tool_calls": calls}, "tool_calls")

    with endpoint_with_engine(chat_endpoint, respond, tmp_path) as (address, requests):
        run = run_chat(address, scratch, ["--json"])

    assert run.returncode != 0
    assert "Invalid chat completion" in run.stderr
    assert list(scratch.iterdir()) == []
    _, followup = requests
    results = followup["messages"][2:]
    assert [result["tool_call_id"] for result in results] == [call["id"] for call in calls]
    for result in results:
        assert json.loads(result["content"]) == {"error": "Path outside the temporary directory."}
    assert list(outside.iterdir()) == [private]
    assert private.read_text() == "private contents"


def test_record_shows_the_saved_turn_of_a_chat(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    home = tmp_path / "home"
    calls = [tool_call("l", "list_directory", ".")]
    replies = [completion({"role": "assistant", "content": None, "tool_calls": calls}, "tool_calls"),
               completion({"role": "assistant", "content": "The directory is empty."}, "stop")]
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], home) as (address, _):
        chat = run_chat(address, scratch, ["--json"])
    assert chat.returncode == 0, chat.stderr
    turn_id = json.loads(chat.stdout)["turn_id"]

    text = run_record(home, ["--turn", turn_id])
    saved = run_record(home, ["--turn", turn_id, "--json"])

    assert text.returncode == 0, text.stderr
    assert saved.returncode == 0, saved.stderr
    turn, = json.loads(saved.stdout)
    assert turn["turn_id"] == turn_id
    assert turn["summary"] == {"outcome": "not_verified"}
    events = [(event["payload"]["record_type"], event["stage"], event["payload"]["outcome"])
              for event in turn["events"]]
    assert events == [("stage", "session_wait", "acquired"), ("stage", "engine", "complete"),
                      ("request", "request", "complete")] * 2
    first_request = turn["events"][2]["payload"]
    assert first_request["span"]["id"] == turn_id
    lines = text.stdout.splitlines()
    assert lines[0].startswith(f"Turn {turn_id} (task-1, level 0): not_verified, ")
    # Each event line starts with the record type, the stage and the outcome: "stage  engine  complete, 1 ms".
    assert [line.split(",")[0].split() for line in lines[1:]] == [list(event) for event in events]
    record_folder, = (home / ".local/share/atlas/sessions").iterdir()
    for content in [(record_folder / "record").read_text(), (record_folder / "requests").read_text(),
                    text.stdout, saved.stdout]:
        assert "test-client-key" not in content
        assert "Authorization" not in content


def write_then_read_replies(path):
    return [
        completion({"role": "assistant", "content": None,
                    "tool_calls": [tool_call("w", "write_file", path, content="live check")]}, "tool_calls"),
        completion({"role": "assistant", "content": None,
                    "tool_calls": [tool_call("r", "read_file", path)]}, "tool_calls"),
        completion({"role": "assistant", "content": "I wrote the file and read it."}, "stop"),
    ]


def test_doctor_live_shows_the_stages_that_atlas_record_shows(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    home = tmp_path / "home"
    replies = write_then_read_replies("note")
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], home) as (address, requests):
        doctor = run_doctor(address, home, scratch, [])
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    assert len(requests) == 3
    lines = doctor.stdout.splitlines()
    record_line, = [line for line in lines if "live_record" in line]
    turn_id = record_line.split("saved turn ")[1].rstrip(".")

    record = run_record(home, ["--turn", turn_id])

    assert record.returncode == 0, record.stderr
    assert [line.split()[:2] for line in lines if line.startswith("  [")] == [["[OK]", name] for name in [
        "live_connection", "live_key", "live_reply", "live_tool_calls", "live_tool_results", "live_record",
        "live_stages"]] + [["[SKIP]", "live_verifier"]]
    assert lines[3].endswith("The endpoint accepted the client key.")
    assert lines[4].endswith("The model replied: I wrote the file and read it.")
    assert lines[5].endswith("write_file, then read_file on 'note'.")
    assert lines[8].endswith("live_stages                       The turn outcome is not_verified, after 9 stage events.")
    assert lines[-3].endswith("live_verifier                     The saved turn has no verifier score.")
    # The lines between live_stages and live_verifier are the event lines of `atlas record`.
    assert [line.strip() for line in lines[9:-3]] == [line.strip() for line in record.stdout.splitlines()[1:]]
    assert lines[-1] == "  7 passed, 1 skipped"
    for text in (doctor.stdout, doctor.stderr):
        assert "test-client-key" not in text
        assert "Authorization" not in text


def test_doctor_live_json_holds_the_turn_that_atlas_record_reads(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    home = tmp_path / "home"
    replies = write_then_read_replies("note")
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], home) as (address, requests):
        doctor = run_doctor(address, home, scratch, ["--json"])
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    output = json.loads(doctor.stdout)

    record = run_record(home, ["--turn", output["turn_id"], "--json"])

    assert record.returncode == 0, record.stderr
    saved, = json.loads(record.stdout)
    assert output["turn"] == saved
    first_request = next(event for event in saved["events"] if event["payload"]["record_type"] == "request")
    assert output["turn_id"] == first_request["payload"]["span"]["id"]
    assert output["summary"] == {"pass": 7, "warn": 0, "fail": 0, "skip": 1}
    assert [check["name"] for check in output["checks"]] == [
        "live_connection", "live_key", "live_reply", "live_tool_calls", "live_tool_results", "live_record",
        "live_stages", "live_verifier"]
    assert output["checks"][-1] == {"name": "live_verifier", "status": "skip",
                                    "message": "The saved turn has no verifier score.", "detail": None}
    assert requests[0]["messages"] == [{"role": "user", "content": "Write a file, then read it."}]
    assert output["messages"] == [*requests[2]["messages"], replies[2]["choices"][0]["message"]]
    assert [json.loads(m["content"]) for m in output["messages"] if m["role"] == "tool"] == [
        {"written": True}, {"content": "live check"}]
    for text in (doctor.stdout, doctor.stderr):
        assert "test-client-key" not in text
        assert "Authorization" not in text


def test_doctor_live_fails_when_the_endpoint_rejects_the_key(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    home = tmp_path / "home"
    replies = write_then_read_replies("note")
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], home) as (address, requests):
        doctor = run_doctor(address, home, scratch, ["--json"], key="wrong-client-key")

    assert doctor.returncode == 1
    assert requests == []
    output = json.loads(doctor.stdout)
    assert [(check["name"], check["status"], check["message"]) for check in output["checks"]] == [
        ("live_connection", "pass", "GET /version gives format version 1, which atlas record reads."),
        ("live_key", "fail", "The endpoint rejected the client key."),
        *[(name, "skip", "Skipped, because live_key failed.") for name in [
            "live_reply", "live_tool_calls", "live_tool_results", "live_record", "live_stages", "live_verifier"]],
    ]
    assert output["turn_id"] is None
    assert output["turn"] is None
    assert output["messages"] == [{"role": "user", "content": "Write a file, then read it."}]
    for text in (doctor.stdout, doctor.stderr):
        assert "wrong-client-key" not in text
        assert "Authorization" not in text


def test_doctor_live_fails_on_a_failed_tool_result(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    home = tmp_path / "home"
    # The folder "missing" does not exist, so the write fails and the read finds no file.
    replies = write_then_read_replies("missing/note")
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], home) as (address, _):
        doctor = run_doctor(address, home, scratch, [])

    assert doctor.returncode == 1
    lines = doctor.stdout.splitlines()
    assert lines[5].endswith("write_file, then read_file on 'missing/note'.")
    assert lines[6].startswith("  [FAIL] live_tool_results")
    assert lines[6].endswith("gave the error: Could not complete the file operation.")
    assert "[OK]   live_record" in doctor.stdout
    for text in (doctor.stdout, doctor.stderr):
        assert "test-client-key" not in text
        assert "Authorization" not in text


def test_doctor_live_fails_when_it_finds_no_saved_turn(chat_endpoint, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    replies = write_then_read_replies("note")
    # The endpoint saves the turn under one HOME. The doctor reads another.
    with endpoint_with_engine(chat_endpoint, lambda n: replies[n - 1], tmp_path / "endpoint") as (address, _):
        doctor = run_doctor(address, tmp_path / "doctor", scratch, [])

    assert doctor.returncode == 1
    lines = doctor.stdout.splitlines()
    assert lines[7].startswith("  [FAIL] live_record")
    assert lines[7].endswith("The doctor waited 10 s.")
    assert lines[8].endswith("live_stages                       Skipped, because live_record failed.")
    assert lines[9].endswith("live_verifier                     Skipped, because live_record failed.")
    assert lines[-1] == "  5 passed, 1 failed, 2 skipped"
    for text in (doctor.stdout, doctor.stderr):
        assert "test-client-key" not in text
        assert "Authorization" not in text
