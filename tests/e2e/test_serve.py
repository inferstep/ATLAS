"""atlas serve against the real endpoint binary.

The command runs as a user runs it, `python -m atlas serve`. The endpoint
already runs on a fake engine. A stub docker program starts nothing, and its
`logs` command follows the log file of that endpoint.
"""

import json
import os
import re
import signal
import subprocess
import sys
import time

import pytest

from atlas.endpoint_key import key_path, read_key, write_key

from .conftest import REPO
from .test_endpoint_key import CHAT, engine, running_endpoint, send

# It finds the end of the log before it records the call, so the test knows which lines it will show.
DOCKER = """#!/bin/sh
cd "$(dirname "$0")/.."
next_line=$(($(wc -l < endpoint.log) + 1))
echo "$*" >> calls
case "$*" in *" logs "*) exec tail -n "+$next_line" -f endpoint.log ;; esac
"""


def wait_for_call(calls, name):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if calls.exists() and f" {name} " in calls.read_text():
            return
        time.sleep(0.05)
    raise TimeoutError(f"docker compose {name} was never called")


def wait_for_request_lines(errors, count):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if errors.read_text().count("client request") >= count:
            return
        time.sleep(0.05)
    pytest.fail(f"atlas serve did not show {count} request lines in 20 s. Its standard error:\n{errors.read_text()}")


def test_serve_shows_one_line_for_each_client_request(endpoint_binary, tmp_path, service_token_file, engine):  # noqa: F811
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "docker").write_text(DOCKER)
    (tmp_path / "bin" / "docker").chmod(0o755)
    write_key(key_path(tmp_path))
    key = read_key(key_path(tmp_path))
    errors = tmp_path / "serve-errors.log"

    with running_endpoint(endpoint_binary, tmp_path, service_token_file, engine) as (port, _):
        (tmp_path / ".env").write_text(f"ATLAS_MODEL_NAME=test-model\nATLAS_PROXY_PORT={port}\n")
        # A shell background job ignores SIGINT, and a child keeps an ignored signal. A handler resets at exec.
        previous_handler = signal.signal(signal.SIGINT, signal.default_int_handler)
        with open(errors, "w") as stderr:
            command = subprocess.Popen(
                [sys.executable, "-m", "atlas", "serve", "--json"], cwd=tmp_path,
                env={"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "PYTHONPATH": str(REPO)},
                stdout=subprocess.PIPE, stderr=stderr, text=True,
                start_new_session=True)  # so that the interrupt reaches the command and its docker, as on a terminal
        signal.signal(signal.SIGINT, previous_handler)
        try:
            wait_for_call(tmp_path / "calls", "logs")
            assert send(port, CHAT, key)[0] == 200
            assert send(port, CHAT, "wrong-key")[0] == 401
            wait_for_request_lines(errors, 2)
        finally:
            os.killpg(command.pid, signal.SIGINT)
            try:
                out, _ = command.communicate(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(command.pid, signal.SIGKILL)  # leave no process of the test behind
                raise

    err = errors.read_text()
    assert json.loads(out) == {"base_url": f"http://127.0.0.1:{port}/v1", "key_file": str(key_path(tmp_path)),
                               "model": "test-model", "context_limit": 8192}
    assert err.count("client request") == 2
    assert re.findall(r"client request method=POST path=/v1/chat/completions status=(\d+)", err) == ["200", "401"]
    assert "Traceback" not in err
    assert command.returncode == 130
    assert (tmp_path / "calls").read_text().splitlines()[-1] == (
        "compose --profile endpoint stop llama-server atlas-endpoint")
    assert key not in out + err
