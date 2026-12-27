"""Entry-point dispatch tests: subcommands, --help, `atlas compose`, and bare
`atlas`, which prints the endpoint state and the commands and starts nothing."""

import contextlib
import http.server
import os
import pty
import shutil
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

# `python -m atlas` that names on the standard error each settings file and each service token that it opens.
ATLAS_NAMES_ITS_READS = """
import runpy, sys
def name_read(event, args):
    if event == "open" and str(args[0]).endswith((".env", "service-token")):
        print("READ", args[0], file=sys.stderr)
sys.addaudithook(name_read)
runpy.run_module("atlas", run_name="__main__", alter_sys=True)
"""

# One request to the address in the first argument, as a command of the CLI sends it.
GET_WITH_THE_TOKEN = """
import sys, urllib.request
from atlas.token import install_urllib_opener
install_urllib_opener()
urllib.request.urlopen(sys.argv[1])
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


def make_checkout(folder):
    """The two paths that make a folder an ATLAS checkout, with settings and keys that a test can miss."""
    (folder / "services" / "proxy").mkdir(parents=True)
    (folder / "docker-compose.yml").write_text("services: {}\n")
    (folder / ".env").write_text("ATLAS_PROXY_PORT=1\n")
    (folder / "secrets").mkdir(mode=0o700)
    (folder / "secrets" / "service-token").write_text("a-dummy-token\n")
    (folder / "secrets" / "endpoint-key").write_text("a-dummy-key")
    return folder


def copy_package(folder):
    """The atlas package in `folder`. Outside a checkout, this is what an install that is not editable makes."""
    shutil.copytree(REPO / "atlas", folder / "atlas", ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def run_new_atlas(tmp_path, package, cwd, *args, **settings):
    """Runs `atlas *args` in a new Python without the settings of the shell.
    Returns the finished process and the calls of a stub docker program, each with its working folder."""
    programs = tmp_path / "bin"
    programs.mkdir(exist_ok=True)
    (programs / "docker").write_text(f'#!/bin/sh\necho "$(pwd -P) $*" >> {programs}/calls\n')
    (programs / "docker").chmod(0o755)
    (programs / "calls").touch()
    done = subprocess.run(
        [sys.executable, "-c", ATLAS_NAMES_ITS_READS, *args], cwd=cwd, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=30,
        env={"PATH": f"{programs}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"),
             "PYTHONPATH": str(package), **settings})
    return done, (programs / "calls").read_text().splitlines()


def files_in(folder):
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


@pytest.mark.parametrize("package, setting", [
    ("checkout", "other"),  # an editable install
    ("link", "other"),  # the same package through a symbolic link
    ("site-packages", "checkout"),  # a package outside a checkout
])
def test_atlas_uses_the_checkout_of_the_package_and_then_atlas_root(tmp_path, package, setting):
    checkout = copy_package(make_checkout(tmp_path / "checkout"))
    copy_package(tmp_path / "site-packages")
    (tmp_path / "link").mkdir()
    (tmp_path / "link" / "atlas").symlink_to(checkout / "atlas")
    other = make_checkout(tmp_path / "other")

    done, docker_calls = run_new_atlas(tmp_path, tmp_path / package, other, "compose", "ps",
                                       ATLAS_ROOT=str(tmp_path / setting))

    assert done.returncode == 0, done.stderr
    assert len(docker_calls) == 1
    assert docker_calls[0].startswith(f"{checkout} compose ")
    assert set(done.stderr.splitlines()) == {
        f"READ {checkout}/.env", f"READ {checkout}/secrets/service-token"}


def test_the_shell_wins_over_the_settings_of_the_checkout_in_atlas_root(tmp_path):
    package = copy_package(tmp_path / "site-packages")
    checkout = make_checkout(tmp_path / "checkout")
    token = tmp_path / "my-service-token"
    token.write_text("my-token\n")

    done, _ = run_new_atlas(tmp_path, package, tmp_path, ATLAS_ROOT=str(checkout), ATLAS_PROXY_PORT="2",
                            ATLAS_SERVICE_TOKEN_FILE=str(token))

    assert done.stdout.startswith("ATLAS endpoint http://localhost:2: ")
    assert f"READ {token}" in done.stderr
    assert f"READ {checkout}/secrets/service-token" not in done.stderr


@pytest.mark.parametrize("args", [["compose", "ps"], ["config", "migrate"]])
@pytest.mark.parametrize("cwd", ["compose-only", "compose-only/child", "empty", "other"])
def test_atlas_without_a_checkout_does_not_use_the_working_folder(tmp_path, cwd, args):
    package = copy_package(tmp_path / "site-packages")
    folders = tmp_path / "folders"
    other = make_checkout(folders / "other")
    compose_only = make_checkout(folders / "compose-only")
    shutil.rmtree(compose_only / "services")
    (compose_only / "child").mkdir()
    (folders / "empty").mkdir()
    for folder in (other, compose_only, compose_only / "child"):
        (folder / ".env").write_text(f"ATLAS_ROOT={other}\n")  # a settings file cannot select the checkout
    before = files_in(folders)

    done, docker_calls = run_new_atlas(tmp_path, package, folders / cwd, *args)

    assert done.returncode == 1
    assert "ATLAS_ROOT" in done.stderr
    assert "docker-compose.yml" in done.stderr
    assert "services/proxy" in done.stderr
    assert "Traceback" not in done.stderr
    assert "READ" not in done.stderr
    assert docker_calls == []
    assert files_in(folders) == before


@pytest.mark.parametrize("setting", ["", ".", "{folders}/missing", "{folders}/compose-only", "{folders}/other/services"])
def test_atlas_refuses_an_atlas_root_that_is_not_the_absolute_path_of_a_checkout(tmp_path, setting):
    package = copy_package(tmp_path / "site-packages")
    folders = tmp_path / "folders"
    other = make_checkout(folders / "other")
    shutil.rmtree(make_checkout(folders / "compose-only") / "services")
    before = files_in(folders)

    done, docker_calls = run_new_atlas(tmp_path, package, other, "compose", "ps",
                                       ATLAS_ROOT=setting.format(folders=folders))

    assert done.returncode == 1
    assert "ATLAS_ROOT" in done.stderr
    assert "Traceback" not in done.stderr
    assert "READ" not in done.stderr
    assert docker_calls == []
    assert files_in(folders) == before


def test_atlas_without_a_checkout_still_does_what_needs_none(tmp_path):
    package = copy_package(tmp_path / "site-packages")
    other = make_checkout(tmp_path / "other")
    settings_file = tmp_path / "my-settings"
    settings_file.write_text("ATLAS_MODEL_FILE=model.gguf\nATLAS_MODEL_NAME=model\n")

    usage, _ = run_new_atlas(tmp_path, package, other, "--help")
    version, _ = run_new_atlas(tmp_path, package, other, "--version")
    default_state, _ = run_new_atlas(tmp_path, package, other)
    with endpoint(200) as (url, _):
        state, _ = run_new_atlas(tmp_path, package, other, ATLAS_PROXY_URL=url)
    migrated, _ = run_new_atlas(tmp_path, package, other, "config", "migrate", str(settings_file))

    assert usage.stdout.startswith("usage: atlas")
    assert version.stdout.startswith("atlas ")
    assert default_state.stdout.startswith("ATLAS endpoint http://localhost:8090: ")
    assert state.stdout.startswith(f"ATLAS endpoint {url}: ready\n")
    assert "ATLAS_CONFIG_SCHEMA_VERSION" in settings_file.read_text()
    for done in (usage, version, default_state, state, migrated):
        assert done.returncode == 0, done.stderr
        assert done.stderr == ""


def test_an_explicit_token_reaches_the_endpoint_without_a_checkout(tmp_path):
    package = copy_package(tmp_path / "site-packages")
    token = tmp_path / "my-service-token"
    token.write_text("my-token\n")
    with endpoint(200) as (url, requests):
        done = subprocess.run(
            [sys.executable, "-c", GET_WITH_THE_TOKEN, url],
            cwd=tmp_path, capture_output=True, text=True, timeout=30,
            env={"PYTHONPATH": str(package), "ATLAS_SERVICE_TOKEN_FILE": str(token), "ATLAS_PROXY_URL": url})

    assert done.returncode == 0, done.stderr
    assert requests[0][1]["Authorization"] == "Bearer my-token"


@pytest.mark.parametrize("args, message", [
    (["init", "--yes", "--skip-download"], "no ATLAS checkout found in"),
    (["key", "--new"], "Run `atlas key` from your ATLAS installation."),
    (["serve", "--detach"], "Run `atlas serve` from your ATLAS installation."),
    (["connect", "opencode"], "Run `atlas connect` from your ATLAS installation."),
])
def test_an_installation_command_refuses_a_folder_with_only_a_compose_file(tmp_path, args, message):
    checkout = make_checkout(tmp_path / "folders" / "checkout")
    compose_only = make_checkout(tmp_path / "folders" / "compose-only")
    shutil.rmtree(compose_only / "services")
    before = files_in(tmp_path / "folders")

    done, docker_calls = run_new_atlas(tmp_path, copy_package(tmp_path / "site-packages"), compose_only, *args,
                                       ATLAS_ROOT=str(checkout))  # these commands use the working folder only

    assert done.returncode == 1
    assert message in done.stdout + done.stderr
    assert "Traceback" not in done.stderr
    assert docker_calls == []
    assert files_in(tmp_path / "folders") == before
