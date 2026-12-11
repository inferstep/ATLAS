"""Entry-point dispatch tests: subcommands, --help, `atlas compose`, and bare
`atlas`, which prints the endpoint state and the commands and starts nothing."""

import contextlib
import http.server
import os
import pty
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from atlas import __main__ as main_mod
from atlas import env as cli_env

REPO = Path(__file__).resolve().parents[2]

# Bare `atlas` in a new Python, where a start of a program fails.
BARE_ATLAS = """
import os, subprocess, sys
def refuse(*args, **kwargs):
    raise AssertionError("bare atlas started a program")
subprocess.run = subprocess.Popen = os.execv = refuse
sys.argv = ["atlas"]
from atlas.__main__ import main
main()
"""


@contextlib.contextmanager
def endpoint(status):
    """A local server that answers each GET with `status`. Yields its address and the requests it got."""
    requests = []

    class Answer(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.path, self.headers))
            self.send_response(status)
            self.end_headers()

        def log_message(self, format, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()


def run_atlas(monkeypatch, *args):
    """Runs `atlas *args` in this process and returns the exit code. A start of a program fails the test."""
    def refuse(*args, **kwargs):
        raise AssertionError("atlas started a program")

    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(os, "execv", refuse)
    monkeypatch.setattr(sys, "argv", ["atlas", *args])
    with pytest.raises(SystemExit) as exc:
        main_mod.main()
    return exc.value.code


def test_unknown_subcommand_prints_usage_and_exits_2(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["atlas", "bogus-subcommand"])
    with pytest.raises(SystemExit) as exc:
        main_mod.main()
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "unknown subcommand" in err
    # usage list
    assert "doctor" in err
    assert "compose" in err


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_flag_prints_usage_and_exits_0(monkeypatch, capsys, flag):
    monkeypatch.setattr(sys, "argv", ["atlas", flag])
    with pytest.raises(SystemExit) as exc:
        main_mod.main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "usage: atlas" in out
    for name, _ in main_mod._SUBCOMMAND_HELP:
        assert f"  {name} " in out
    for gone in ("tui", "--continue", "--resume", "interactive"):
        assert gone not in out


def test_compose_subcommand_passes_through_to_docker_compose(
        monkeypatch, tmp_path):
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    (tmp_path / "deploy" / "compose").mkdir(parents=True)
    (tmp_path / "deploy/compose/docker-compose.macos.yml").write_text("services: {}\n")
    (tmp_path / ".env").write_text("ATLAS_BACKEND=metal\n")
    calls = []

    monkeypatch.setattr(cli_env, "atlas_root", lambda: str(tmp_path))
    monkeypatch.setattr(subprocess, "call",
                        lambda cmd, **kwargs: calls.append(cmd) or 0)
    monkeypatch.setattr(sys, "argv", ["atlas", "compose", "ps"])
    with pytest.raises(SystemExit) as exc:
        main_mod.main()
    assert exc.value.code == 0
    assert calls[0][:2] == ["docker", "compose"]
    # The metal backend's overlay set is honored, args pass through.
    assert "deploy/compose/docker-compose.macos.yml" in calls[0]
    assert calls[0][-1] == "ps"


def test_compose_subcommand_requires_checkout(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli_env, "atlas_root", lambda: str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["atlas", "compose", "ps"])
    with pytest.raises(SystemExit) as exc:
        main_mod.main()
    assert exc.value.code == 1
    assert "docker-compose.yml" in capsys.readouterr().err


def test_bare_atlas_without_a_terminal_prints_the_state_and_the_commands(tmp_path):
    token = tmp_path / "service-token"
    token.write_text("a-service-token\n")
    with endpoint(200) as (url, requests):
        done = subprocess.run([sys.executable, "-c", BARE_ATLAS], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=30, cwd=REPO,
                              env={**os.environ, "ATLAS_PROXY_URL": url, "ATLAS_SERVICE_TOKEN_FILE": str(token)})

    assert done.returncode == 0, done.stderr
    assert done.stderr == ""
    assert done.stdout.splitlines()[0] == f"ATLAS endpoint {url}: ready"
    assert "subcommands:" in done.stdout
    # One GET of /ready, without the service token that the CLI has.
    assert [path for path, _ in requests] == ["/ready"]
    assert "Authorization" not in requests[0][1]


def test_bare_atlas_on_a_terminal_prints_the_same():
    controller, terminal = pty.openpty()
    with endpoint(200) as (url, _):
        child = subprocess.Popen([sys.executable, "-c", BARE_ATLAS], stdin=terminal, stdout=terminal,
                                 stderr=terminal, cwd=REPO, env={**os.environ, "ATLAS_PROXY_URL": url})
        os.close(terminal)
        shown = b""
        with contextlib.suppress(OSError):  # Linux ends the read of a closed terminal with EIO
            while chunk := os.read(controller, 4096):
                shown += chunk
        child.wait(timeout=30)
    os.close(controller)

    text = shown.decode().replace("\r\n", "\n")
    assert child.returncode == 0, text
    assert text.splitlines()[0] == f"ATLAS endpoint {url}: ready"
    assert "subcommands:" in text


@pytest.mark.parametrize("status, state", [(200, "ready"), (503, "not ready (HTTP 503)")])
def test_bare_atlas_reports_the_answer_of_ready(monkeypatch, capsys, status, state):
    with endpoint(status) as (url, requests):
        monkeypatch.setattr(cli_env, "PROXY_URL", url)
        code = run_atlas(monkeypatch)

    assert code == 0
    assert capsys.readouterr().out.startswith(f"ATLAS endpoint {url}: {state}\n")
    assert len(requests) == 1  # no retry


def test_bare_atlas_reports_a_closed_port_as_not_reachable(monkeypatch, capsys):
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{closed.getsockname()[1]}"
    monkeypatch.setattr(cli_env, "PROXY_URL", url)

    assert run_atlas(monkeypatch) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f"ATLAS endpoint {url}: not reachable"
    assert "atlas doctor" in lines[1]


def test_bare_atlas_gives_up_on_an_endpoint_that_never_answers(monkeypatch, capsys):
    with socket.create_server(("127.0.0.1", 0)) as silent:  # the kernel accepts the connection; nobody answers
        url = f"http://127.0.0.1:{silent.getsockname()[1]}"
        monkeypatch.setattr(cli_env, "PROXY_URL", url)
        started = time.monotonic()
        code = run_atlas(monkeypatch)
        elapsed = time.monotonic() - started

    assert code == 0
    assert capsys.readouterr().out.startswith(f"ATLAS endpoint {url}: not reachable\n")
    assert elapsed < 4  # the timeout of 3 s, and 1 s more


@pytest.mark.parametrize("args", ["tui", "--continue", "--resume", "--resume abc", "--mouse off",
                                  "--demo short", "--proxy http://x", "--log f"])
def test_the_old_terminal_command_and_flags_are_usage_errors(monkeypatch, capsys, args):
    code = run_atlas(monkeypatch, *args.split())

    assert code == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "usage: atlas" in err
