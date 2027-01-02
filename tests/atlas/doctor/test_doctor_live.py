"""atlas doctor --live against a small endpoint in the test: the time limit, a failed `atlas key` and a store that is off."""

import json
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest

from atlas import env
from atlas.commands import chat, doctor, doctor_live


class VersionOnly(BaseHTTPRequestHandler):
    """Answers GET /version. Accepts a chat request and never answers it."""
    release = Event()

    def do_GET(self):
        body = json.dumps({"format_version": 1}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.release.wait(10)


@pytest.fixture
def stalled_endpoint(monkeypatch):
    # An Event that an earlier test set would end the stall of this test at once.
    monkeypatch.setattr(VersionOnly, "release", Event())
    with ThreadingHTTPServer(("127.0.0.1", 0), VersionOnly) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        monkeypatch.setattr(env, "PROXY_URL", f"http://127.0.0.1:{server.server_port}")
        try:
            yield
        finally:
            VersionOnly.release.set()
            server.shutdown()
            thread.join()


def test_live_check_fails_soon_after_the_time_limit(stalled_endpoint, monkeypatch, capsys):
    monkeypatch.setenv("ATLAS_API_KEY", "test-client-key")
    monkeypatch.setattr(doctor_live, "TIME_LIMIT", 0.5)

    start = time.monotonic()
    code = doctor.main(["--live", "--json"])
    elapsed = time.monotonic() - start

    out, err = capsys.readouterr()
    assert code == 1
    assert elapsed < 5
    checks = {check["name"]: (check["status"], check["message"]) for check in json.loads(out)["checks"]}
    assert checks["live_connection"][0] == "pass"
    assert checks["live_key"] == ("fail", "The endpoint sent no answer within 0.5 s.")
    assert checks["live_reply"] == ("skip", "Skipped, because live_key failed.")
    for text in (out, err):
        assert "test-client-key" not in text
        assert "Authorization" not in text


def test_live_check_and_chat_show_the_error_of_atlas_key(stalled_endpoint, monkeypatch, tmp_path, capsys):
    # Outside a checkout, `atlas key` fails. It is the same command that the chat client runs.
    monkeypatch.delenv("ATLAS_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    key = subprocess.run([sys.executable, "-I", "-m", "atlas", "key"], capture_output=True, text=True,
                         stdin=subprocess.DEVNULL, check=False)
    assert key.returncode != 0
    error = " ".join(key.stderr.split())
    assert error

    doctor_code = doctor.main(["--live"])
    doctor_out, doctor_err = capsys.readouterr()
    chat_code = chat.main(["Write a file."])
    chat_out, chat_err = capsys.readouterr()

    assert doctor_code == 1
    key_line, = [line for line in doctor_out.splitlines() if line.startswith("  [FAIL] live_key")]
    assert key_line.endswith(f"`atlas key` failed: {error}")
    assert chat_code == 1
    assert chat_err == f"atlas chat: Set ATLAS_API_KEY to the endpoint client key. `atlas key` failed: {error}\n"
    for text in (doctor_out, doctor_err, chat_out, chat_err):
        assert "Authorization" not in text


def test_live_check_skips_the_saved_turn_when_the_user_turned_the_store_off(monkeypatch, capsys):
    answers = {"/version": {"format_version": 1}, "/health": {"status": "ok", "session_store": "disabled"}}
    monkeypatch.setattr(chat, "send", lambda method, path, *rest: (200, None, json.dumps(answers[path]).encode()))
    calls = [{"id": "w", "function": {"name": "write_file", "arguments": '{"path": "note", "content": "text"}'}},
             {"id": "r", "function": {"name": "read_file", "arguments": '{"path": "note"}'}}]
    messages = [{"role": "assistant", "tool_calls": calls},
                {"role": "tool", "tool_call_id": "w", "content": '{"written": true}'},
                {"role": "tool", "tool_call_id": "r", "content": '{"content": "text"}'},
                {"role": "assistant", "content": "I read the file."}]
    monkeypatch.setattr(chat, "exchange", lambda task, timeout: (messages, "turn-1"))

    code = doctor.main(["--live", "--json"])

    checks = {check["name"]: (check["status"], check["message"]) for check in json.loads(capsys.readouterr().out)["checks"]}
    assert code == 0
    assert checks["live_tool_results"][0] == "pass"
    assert checks["live_record"] == (
        "skip", "The endpoint saves no conversations, because ATLAS_SESSION_STORE is off.")
    assert checks["live_stages"] == ("skip", "Skipped, because live_record was skipped.")
    assert checks["live_verifier"] == ("skip", "Skipped, because live_record was skipped.")
