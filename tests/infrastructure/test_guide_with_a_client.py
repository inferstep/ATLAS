"""The guide "Use ATLAS with a client" works with the real client program.

The job `Pipeline connections` installs the `atlas` command, runs `atlas init` and `atlas serve`, and puts the
pinned OpenCode client on the PATH. These tests run the next commands of docs/guides/USE_WITH_A_CLIENT.md against
that install. The graphics card and the engine are stand-ins: see the job and tests/infrastructure/connections.
No command gets a terminal.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

from atlas import endpoint_key
from tests.infrastructure.test_pipeline_connections import compose, engine_bodies

ROOT = Path(__file__).resolve().parents[2]
CONNECT = ["atlas", "connect", "opencode", "--write", "--yes", "--set-default"]
# The first typed message of the recording in tests/conformance/opencode/2.2.7-two-tasks.
RUN_ONE_TASK = ["opencode", "run", "--standalone", "--auto", "--title", "Toy notes", "--",
                "Read color.txt and shape.txt. Tell me the color and shape."]
WRONG_KEY_TEXT = "The API key is missing or wrong. Run `atlas key` to see the key."


def refused_requests():
    """Each request line in the log of the endpoint that has the status 401."""
    log = compose("logs", "--no-log-prefix", "atlas-endpoint").splitlines()
    return [line for line in log if "client request" in line and "status=401" in line]


def test_the_client_that_atlas_connect_configured_runs_one_task(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "color.txt").write_text("violet\n", encoding="utf-8")
    (workspace / "shape.txt").write_text("square\n", encoding="utf-8")
    (tmp_path / "home").mkdir()
    user = {**os.environ, "HOME": str(tmp_path / "home"), "XDG_CONFIG_HOME": str(tmp_path / "config")}
    bodies_before = engine_bodies()

    connected = subprocess.run(CONNECT, cwd=ROOT, env=user, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=60, check=False)
    task = subprocess.run(RUN_ONE_TASK, cwd=workspace, env={**user, "PWD": str(workspace)}, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=300, check=False)

    assert connected.returncode == 0, connected.stderr
    assert task.returncode == 0, task.stderr
    assert "violet" in task.stdout
    assert "square" in task.stdout
    key = endpoint_key.read_key(endpoint_key.key_path(str(ROOT)))
    client_file = (tmp_path / "config" / "opencode" / "opencode.json").read_text(encoding="utf-8")
    assert key not in client_file + connected.stdout + connected.stderr + task.stdout + task.stderr
    assert len(engine_bodies()) > len(bodies_before)


def test_with_a_wrong_key_the_client_shows_the_recovery_text(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "home").mkdir()
    user = {**os.environ, "HOME": str(tmp_path / "home"), "XDG_CONFIG_HOME": str(tmp_path / "config")}
    connected = subprocess.run(CONNECT, cwd=ROOT, env=user, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=60, check=False)
    assert connected.returncode == 0, connected.stderr
    shutil.copytree(tmp_path / "config", tmp_path / "wrong-config")
    wrong_file = tmp_path / "wrong-config" / "opencode" / "opencode.json"
    settings = json.loads(wrong_file.read_text(encoding="utf-8"))
    settings["provider"]["atlas"]["options"]["apiKey"] = "wrong-key"
    wrong_file.write_text(json.dumps(settings), encoding="utf-8")
    bodies_before = engine_bodies()
    refusals_before = refused_requests()

    task = subprocess.run(RUN_ONE_TASK, cwd=workspace,
                          env={**user, "XDG_CONFIG_HOME": str(tmp_path / "wrong-config"), "PWD": str(workspace)},
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300, check=False)

    # The exit code of the client is not asserted: no measurement gives it.
    assert WRONG_KEY_TEXT in task.stdout + task.stderr
    assert engine_bodies() == bodies_before
    assert len(refused_requests()) > len(refusals_before)


def test_the_guide_gives_the_commands_that_these_tests_run():
    guide = (ROOT / "docs" / "guides" / "USE_WITH_A_CLIENT.md").read_text(encoding="utf-8")

    for command in ("atlas serve", "atlas connect opencode --write", "opencode run", "atlas doctor", "atlas key",
                    "atlas connect crush --write", "crush run"):
        assert f"`{command}" in guide, command
    assert "```bash\natlas init\n```" in guide
    assert WRONG_KEY_TEXT in guide
