"""atlas doctor in an install that `atlas serve` started, with a stub endpoint and a stub docker program.

The stub docker answers `docker compose ps` with the text of the file ps.json beside it. The stub endpoint
answers GET /ready and GET /v1/models, and GET /health in place of the engine.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from atlas.commands import doctor

KEY = "test-endpoint-key-0123456789"

DOCKER = """#!/bin/sh
case "$*" in
  *" ps --all "*) cat "$(dirname "$0")/ps.json" ;;
  *) echo 1.0 ;;
esac
"""


class StubEndpoint(BaseHTTPRequestHandler):
    def do_GET(self):
        status, body = self.server.answers[self.path]
        if status == 200 and self.path == "/v1/models" and self.headers.get("Authorization") != f"Bearer {KEY}":
            status = 401
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


def containers(*names, state="running", health="healthy"):
    """The answer of `docker compose ps` with one container for each name."""
    return "\n".join(json.dumps({"Service": name, "State": state, "Health": health, "Status": "",
                                 "Image": f"ghcr.io/inferstep/{name}:1.0"}) for name in names)


@pytest.fixture
def endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubEndpoint)
    models = json.dumps({"object": "list", "data": [{"id": "engine-model", "meta": {"n_ctx": 32768}}]})
    server.answers = {"/ready": (200, ""), "/v1/models": (200, models), "/health": (200, '{"status": "ok"}')}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def docker(tmp_path, monkeypatch):
    """The folder of the stub docker program, first on PATH. It lists the three services as running and healthy."""
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "docker").write_text(DOCKER)
    (folder / "docker").chmod(0o755)
    (folder / "ps.json").write_text(containers("llama-server", "atlas-endpoint", "scratch-sandbox"))
    monkeypatch.setenv("PATH", str(folder), prepend=":")
    return folder


@pytest.fixture
def install(tmp_path, monkeypatch, endpoint, docker):
    """A healthy endpoint install: the stub endpoint, a private key file and a model file."""
    root = tmp_path / "atlas"
    root.mkdir()
    (root / "docker-compose.yml").touch()
    (root / ".env").write_text(f"ATLAS_MODEL_NAME=test-model\nATLAS_PROXY_PORT={endpoint.server_port}\n")
    (root / "secrets").mkdir(mode=0o700)
    (root / "secrets" / "endpoint-key").write_text(KEY)
    (root / "secrets" / "endpoint-key").chmod(0o600)
    with open(root / "model.gguf", "wb") as model:
        model.truncate(200 * 1024 * 1024)  # No data on the disk. A smaller model file gives a warning.
    for name in ("ATLAS_PROXY_PORT", "ATLAS_BACKEND"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(doctor, "_find_atlas_root", lambda: str(root))
    monkeypatch.setattr(doctor, "LLAMA_URL", f"http://127.0.0.1:{endpoint.server_port}")
    monkeypatch.setattr(doctor, "MODEL_DIR", str(root))
    monkeypatch.setattr(doctor, "MODEL_FILE", "model.gguf")
    # The GPU check reads the hardware of the host. Each host gives the same result with no GPU.
    monkeypatch.setattr(doctor.tier, "detect_gpu", lambda: [])
    return root


def run_doctor(capfd, *flags):
    """Run atlas doctor with --json and as text. Return the exit code, the JSON checks by name and the text.

    Assert that the two runs give the same exit code and that no output holds the key.
    """
    json_code = doctor.main([*flags, "--json"])
    json_out, json_err = capfd.readouterr()
    text_code = doctor.main([*flags])
    text_out, text_err = capfd.readouterr()
    assert json_code == text_code
    assert KEY not in json_out + json_err + text_out + text_err
    return json_code, {check["name"]: check for check in json.loads(json_out)["checks"]}, text_out


# ---------------------------------------------------------------------------
# Which install gets which checks
# ---------------------------------------------------------------------------

def test_an_endpoint_container_and_no_proxy_container_gives_the_endpoint_checks(install, docker, capfd):
    (docker / "ps.json").write_text(containers("atlas-endpoint", state="exited"))

    _, checks, _ = run_doctor(capfd, "--quick")

    assert "endpoint_key" in checks
    assert "container/atlas-proxy" not in checks


@pytest.mark.parametrize("listed, present_check", [
    (containers("atlas-endpoint", "atlas-proxy", state="exited"), "container/atlas-proxy"),
    ("", "containers"),
])
def test_a_proxy_container_or_no_container_gives_the_present_checks(install, docker, capfd, listed, present_check):
    (docker / "ps.json").write_text(listed)

    _, checks, _ = run_doctor(capfd, "--quick")

    assert present_check in checks
    assert "lens_weights" in checks
    assert "endpoint_ready" not in checks
    assert "endpoint_key" not in checks


# ---------------------------------------------------------------------------
# A healthy install
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("flags", [(), ("--quick",)])
def test_a_healthy_endpoint_install_passes_each_endpoint_check(install, capfd, flags):
    code, checks, text = run_doctor(capfd, *flags)

    assert code == 0
    assert list(checks) == [
        "docker", "compose", "arch", "gpu", "container/llama-server", "container/atlas-endpoint",
        "container/scratch-sandbox", "health/llama", "endpoint_ready", "endpoint_key", "model_file", "image_skew"]
    for name in ("container/llama-server", "container/atlas-endpoint", "container/scratch-sandbox",
                 "health/llama", "endpoint_ready", "endpoint_key", "model_file"):
        assert checks[name]["status"] == "pass", checks[name]
    assert str(install / "secrets" / "endpoint-key") in checks["endpoint_key"]["message"]
    assert "failed" not in text


# ---------------------------------------------------------------------------
# A broken key setup
# ---------------------------------------------------------------------------

def test_without_a_key_file_the_doctor_names_the_command_that_makes_one(install, capfd):
    (install / "secrets" / "endpoint-key").unlink()

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_key"]["status"] == "fail"
    assert "atlas key --new" in checks["endpoint_key"]["message"]
    assert "atlas key --new" in text


def test_a_key_file_that_others_can_read_gets_the_chmod_command(install, capfd):
    key_file = install / "secrets" / "endpoint-key"
    key_file.chmod(0o644)

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_key"]["status"] == "fail"
    assert f"{key_file} must be a regular file with mode 0600" in text
    assert f"chmod 600 {key_file}" in text


def test_a_key_folder_that_others_can_read_gets_the_chmod_command(install, capfd):
    folder = install / "secrets"
    folder.chmod(0o755)

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_key"]["status"] == "fail"
    assert f"{folder} must be a private directory with mode 0700" in text
    assert f"chmod 700 {folder}" in text


def test_a_key_that_the_endpoint_refuses_names_the_user_setting(install, endpoint, capfd):
    endpoint.answers["/v1/models"] = (401, "")

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_ready"]["status"] == "pass"
    assert checks["endpoint_key"]["status"] == "fail"
    assert "ATLAS_PROXY_UID" in text
    assert "atlas serve" in text


# ---------------------------------------------------------------------------
# Other faults
# ---------------------------------------------------------------------------

def test_a_stopped_endpoint_container_names_atlas_serve(install, docker, capfd):
    (docker / "ps.json").write_text(
        containers("llama-server", "scratch-sandbox") + "\n" + containers("atlas-endpoint", state="exited", health=""))

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["container/atlas-endpoint"]["status"] == "fail"
    assert "atlas serve" in checks["container/atlas-endpoint"]["detail"]
    assert "atlas serve" in text


def test_an_endpoint_that_is_not_ready_fails_the_ready_check_and_not_the_key_check(install, endpoint, capfd):
    endpoint.answers["/ready"] = (503, "")

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_ready"]["status"] == "fail"
    assert "HTTP 503" in checks["endpoint_ready"]["message"]
    assert checks["endpoint_key"]["status"] == "skip"


def test_an_endpoint_that_does_not_answer_is_not_a_fault_of_the_key(install, endpoint, capfd):
    endpoint.shutdown()
    endpoint.server_close()

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_ready"]["status"] == "fail"
    assert "atlas serve" in checks["endpoint_ready"]["detail"]
    assert checks["endpoint_key"]["status"] == "skip"
    assert "endpoint_ready" in checks["endpoint_key"]["message"]


def test_an_endpoint_that_does_not_answer_still_shows_a_fault_of_the_key_file(install, endpoint, capfd):
    endpoint.shutdown()
    endpoint.server_close()
    (install / "secrets" / "endpoint-key").unlink()

    code, checks, text = run_doctor(capfd)

    assert code == 1
    assert checks["endpoint_key"]["status"] == "fail"
    assert "atlas key --new" in text
