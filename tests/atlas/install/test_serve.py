"""Tests for atlas serve with a stub endpoint and a stub docker program.

The stub docker records each command and starts nothing. The stub endpoint
answers GET /ready and GET /v1/models. tests/e2e/test_serve.py runs the command
against the real endpoint.
"""

import json
import re
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from atlas import compose, token
from atlas.commands import connect, serve

KEY = "test-endpoint-key-0123456789"
SERVICE_TOKEN = "test-service-token"
START = "compose --profile endpoint up -d llama-server atlas-endpoint"
STOP = "compose --profile endpoint stop llama-server atlas-endpoint"
START_WITH_V3 = "compose --profile endpoint up -d llama-server atlas-endpoint v3-service"
STOP_WITH_V3 = "compose --profile endpoint stop llama-server atlas-endpoint v3-service"

# The files beside the program set its answers: the ID of a running atlas-proxy,
# the exit code of "up" and the log of the endpoint.
DOCKER = """#!/bin/sh
cd "$(dirname "$0")"
echo "$*" >> calls
case "$*" in
  *" ps -q atlas-proxy"*) cat old-proxy ;;
  *" up "*) echo "output of compose"; exit "$(cat up-exit)" ;;
  *" logs "*) cat endpoint.log ;;
esac
"""


class StubEndpoint(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.received.append((self.path, self.headers.get("Authorization")))
        status, body = self.server.answers[self.path]
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


def model_list(context_limit):
    return json.dumps({"object": "list", "data": [{"id": "engine-model", "meta": {"n_ctx": context_limit}}]})


@pytest.fixture
def endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubEndpoint)
    server.received = []
    server.answers = {"/ready": (200, ""), "/v1/models": (200, model_list(32768))}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def docker(tmp_path, monkeypatch):
    """The folder of the stub docker program, first on PATH."""
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "docker").write_text(DOCKER)
    (folder / "docker").chmod(0o755)
    (folder / "calls").touch()
    (folder / "old-proxy").touch()
    (folder / "up-exit").write_text("0")
    (folder / "endpoint.log").touch()
    monkeypatch.setenv("PATH", str(folder), prepend=":")
    return folder


@pytest.fixture
def install(tmp_path, monkeypatch, endpoint, docker):
    """A fake install on the port of the stub endpoint, made the current directory."""
    root = tmp_path / "atlas"
    root.mkdir()
    (root / "docker-compose.yml").touch()
    (root / ".env").write_text(
        f"ATLAS_MODEL_NAME=test-model\nATLAS_PROXY_PORT={endpoint.server_port}\nCOMPOSE_PROFILES=reference-client\n")
    (root / "secrets").mkdir(mode=0o700)
    (root / "secrets" / "endpoint-key").write_text(KEY)
    (root / "secrets" / "endpoint-key").chmod(0o600)
    monkeypatch.chdir(root)
    for name in ("ATLAS_PROXY_PORT", "ATLAS_BACKEND", "ATLAS_CANDIDATES"):
        monkeypatch.delenv(name, raising=False)
    return root


def calls(docker):
    return (docker / "calls").read_text().splitlines()


def check_error(capfd, *texts):
    """The command failed with each text on the standard error and reported no success."""
    out, err = capfd.readouterr()
    assert out == ""
    assert "ATLAS is ready." not in err
    assert "Traceback" not in err
    assert KEY not in err
    for text in texts:
        assert text in err


def test_detach_starts_only_the_two_services_and_prints_the_connection_data(install, docker, endpoint, capfd):
    env_before = (install / ".env").read_bytes()

    assert serve.main(["--detach"]) == 0

    out, err = capfd.readouterr()
    assert [call for call in calls(docker) if " ps " not in call] == [START]
    assert (install / ".env").read_bytes() == env_before
    assert "ATLAS is ready." in out
    assert f"http://127.0.0.1:{endpoint.server_port}/v1" in out
    assert str(install / "secrets" / "endpoint-key") in out
    assert "test-model" in out
    assert "32768" in out
    assert "atlas connect <client>" in out
    assert "output of compose" in err
    assert KEY not in out + err


@pytest.mark.parametrize("context_limit", [32768, 16384])
def test_the_context_limit_line_holds_the_served_number(install, endpoint, capfd, context_limit):
    endpoint.answers["/v1/models"] = (200, model_list(context_limit))

    assert serve.main(["--detach"]) == 0

    assert f"Context limit: {context_limit} tokens\n" in capfd.readouterr().out


def test_the_start_uses_the_compose_overlay_of_the_backend(install, docker, monkeypatch):
    overlay = install / "deploy" / "compose" / "docker-compose.rocm.yml"
    overlay.parent.mkdir(parents=True)
    overlay.touch()
    monkeypatch.setenv("ATLAS_BACKEND", "rocm")

    assert serve.main(["--detach"]) == 0

    files = "-f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml"
    assert calls(docker)[-1] == START.replace("compose ", f"compose {files} ", 1)


def test_the_start_for_metal_uses_the_compose_overlay_of_macos(install, docker, monkeypatch):
    overlay = install / "deploy" / "compose" / "docker-compose.macos.yml"
    overlay.parent.mkdir(parents=True)
    overlay.touch()
    monkeypatch.setenv("ATLAS_BACKEND", "metal")

    assert serve.main(["--detach"]) == 0

    files = "-f docker-compose.yml -f deploy/compose/docker-compose.macos.yml"
    assert calls(docker)[-1] == START.replace("compose ", f"compose {files} ", 1)


def test_only_a_terminal_shows_the_key(install, monkeypatch, capfd):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)

    assert serve.main(["--detach"]) == 0

    out, err = capfd.readouterr()
    assert KEY in out
    assert KEY not in err


@pytest.mark.parametrize("context_limit", [32768, 16384])
def test_json_is_one_object_also_on_a_terminal(install, endpoint, monkeypatch, capfd, context_limit):
    endpoint.answers["/v1/models"] = (200, model_list(context_limit))
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)

    assert serve.main(["--detach", "--json"]) == 0

    out, err = capfd.readouterr()
    assert json.loads(out) == {
        "base_url": f"http://127.0.0.1:{endpoint.server_port}/v1",
        "key_file": str(install / "secrets" / "endpoint-key"),
        "model": "test-model",
        "context_limit": context_limit,
    }
    assert KEY not in out + err


def test_the_requests_send_the_client_key_and_no_service_token(install, endpoint, monkeypatch):
    (install / "secrets" / "service-token").write_text(SERVICE_TOKEN)
    monkeypatch.setattr(urllib.request, "_opener", None)
    token.install_urllib_opener(str(install))  # as the atlas command does before each subcommand
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")  # A request through this proxy fails.

    assert serve.main(["--detach"]) == 0

    assert endpoint.received == [("/ready", None), ("/v1/models", f"Bearer {KEY}")]


def test_foreground_shows_the_request_lines_until_the_endpoint_stops(install, docker, capfd):
    request_line = "2026/12/12 10:00:00 INFO client request method=POST path=/v1/chat/completions status=200\n"
    (docker / "endpoint.log").write_text(
        "2026/12/12 10:00:00 INFO chat request request_id=chatcmpl-1 stage=engine\n" + request_line)

    assert serve.main(["--json"]) == 1

    out, err = capfd.readouterr()
    assert re.fullmatch(r"compose --profile endpoint logs --follow --no-log-prefix --since \d+\.\d{6} atlas-endpoint",
                        calls(docker)[-1])
    assert json.loads(out)["context_limit"] == 32768
    assert request_line in err
    assert "chat request" not in err
    assert "the endpoint stopped" in err


def test_the_log_starts_before_the_connection_data_is_printed(install, docker, monkeypatch):
    printed_at = []
    monkeypatch.setattr(serve, "_print_connection", lambda *args: printed_at.append(time.time()))

    assert serve.main([]) == 1

    since = float(re.search(r" --since (\S+) ", calls(docker)[-1])[1])
    assert since <= round(printed_at[0], 6)  # --since has six decimals


@pytest.mark.parametrize("module, check", [(connect, "connection_values"), (compose, "container_id")])
def test_ctrl_c_in_the_first_checks_starts_and_stops_nothing(install, docker, monkeypatch, capfd, module, check):
    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(module, check, interrupt)

    assert serve.main([]) == 130

    assert calls(docker) == []
    assert "Traceback" not in capfd.readouterr().err


@pytest.mark.parametrize("step", ["_wait_until_ready", "_show_requests"])
def test_ctrl_c_stops_the_two_services(install, docker, monkeypatch, capfd, step):
    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(serve, step, interrupt)

    assert serve.main([]) == 130

    assert calls(docker)[-1] == STOP
    assert "Traceback" not in capfd.readouterr().err


# ---------------------------------------------------------------------------
# Errors before the start
# ---------------------------------------------------------------------------

def test_outside_an_install_nothing_starts(install, docker, tmp_path, monkeypatch, capfd):
    monkeypatch.chdir(tmp_path)

    assert serve.main([]) == 1

    check_error(capfd, "atlas init")
    assert calls(docker) == []


def test_without_a_key_file_nothing_starts(install, docker, capfd):
    (install / "secrets" / "endpoint-key").unlink()

    assert serve.main([]) == 1

    check_error(capfd, "atlas key --new")
    assert calls(docker) == []


def test_with_a_bad_key_file_nothing_starts(install, docker, capfd):
    (install / "secrets" / "endpoint-key").chmod(0o644)

    assert serve.main([]) == 1

    check_error(capfd, "mode 0600")
    assert calls(docker) == []


def test_without_a_model_name_nothing_starts(install, docker, capfd):
    (install / ".env").write_text("")

    assert serve.main([]) == 1

    check_error(capfd, "ATLAS_MODEL_NAME", "atlas init")
    assert calls(docker) == []


def test_without_docker_nothing_starts(install, tmp_path, monkeypatch, capfd):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    assert serve.main([]) == 1

    check_error(capfd, "docker is not installed")


def test_with_the_old_proxy_running_nothing_starts(install, docker, capfd):
    (docker / "old-proxy").write_text("0123456789ab\n")

    assert serve.main([]) == 1

    check_error(capfd, "atlas compose --profile reference-client stop atlas-proxy")
    assert not any(" up " in call for call in calls(docker))


# ---------------------------------------------------------------------------
# Errors after the start
# ---------------------------------------------------------------------------

def test_a_compose_failure_keeps_its_output_visible(install, docker, endpoint, capfd):
    (docker / "up-exit").write_text("1")

    assert serve.main([]) == 1

    check_error(capfd, "output of compose", "Docker Compose could not start the endpoint")
    assert endpoint.received == []


def test_an_endpoint_that_is_not_ready_names_the_logs_command(install, endpoint, monkeypatch, capfd):
    endpoint.answers["/ready"] = (503, "")
    monkeypatch.setattr(serve, "READY_TIMEOUT_S", 1)

    assert serve.main([]) == 1

    check_error(capfd, "not ready after 1 s", "atlas compose --profile endpoint logs atlas-endpoint llama-server")
    assert ("/v1/models", f"Bearer {KEY}") not in endpoint.received


@pytest.mark.parametrize("status, body, text", [
    (401, "", "ATLAS_PROXY_UID"),
    (502, "", "HTTP 502"),
    (200, "no JSON", "no valid context limit"),
    (200, '{"data": []}', "no valid context limit"),
    (200, '{"data": [{"id": "engine-model"}]}', "no valid context limit"),
    (200, model_list(0), "no valid context limit"),
    (200, model_list("32768"), "no valid context limit"),
    (200, model_list(True), "no valid context limit"),
])
def test_a_model_list_that_no_client_can_use_is_an_error(install, endpoint, capfd, status, body, text):
    endpoint.answers["/v1/models"] = (status, body)

    assert serve.main(["--detach"]) == 1

    check_error(capfd, text)


def test_connect_writes_the_same_address_and_model(install, endpoint, capfd):
    assert serve.main(["--detach", "--json"]) == 0
    served = json.loads(capfd.readouterr().out)

    values = connect.connection_values(str(install))

    assert (served["base_url"], served["key_file"], served["model"]) == (
        values[connect.BASE_URL], values[connect.KEY_PATH], values[connect.MODEL_ID])


# ---------------------------------------------------------------------------
# ATLAS_CANDIDATES switch
# ---------------------------------------------------------------------------

def test_explicit_false_in_env_starts_only_the_two_services(install, docker):
    (install / ".env").write_text((install / ".env").read_text() + "ATLAS_CANDIDATES=false\n")

    assert serve.main(["--detach"]) == 0

    assert [call for call in calls(docker) if " ps " not in call] == [START]


def test_candidates_on_in_env_starts_v3_service_and_names_it_in_stop_hint(install, docker, capfd):
    (install / ".env").write_text((install / ".env").read_text() + "ATLAS_CANDIDATES=true\n")

    assert serve.main([]) == 1

    err = capfd.readouterr().err
    assert [call for call in calls(docker) if " up " in call] == [START_WITH_V3]
    assert "atlas compose --profile endpoint stop llama-server atlas-endpoint v3-service" in err


def test_candidates_in_process_env_overrides_env_file_and_empty_falls_through(install, docker, monkeypatch):
    (install / ".env").write_text((install / ".env").read_text() + "ATLAS_CANDIDATES=false\n")
    monkeypatch.setenv("ATLAS_CANDIDATES", "true")

    assert serve.main(["--detach"]) == 0

    assert [call for call in calls(docker) if " up " in call] == [START_WITH_V3]

    (docker / "calls").write_text("")
    (install / ".env").write_text((install / ".env").read_text().replace("ATLAS_CANDIDATES=false", "ATLAS_CANDIDATES=1"))
    monkeypatch.setenv("ATLAS_CANDIDATES", "")

    assert serve.main(["--detach"]) == 0

    assert [call for call in calls(docker) if " up " in call] == [START_WITH_V3]


@pytest.mark.parametrize("raw, expected", [
    ("1", True), ("t", True), ("T", True), ("true", True), ("TRUE", True), ("True", True),
    ("0", False), ("f", False), ("F", False), ("false", False), ("FALSE", False), ("False", False),
    ("", False),
])
def test_candidates_enabled_matches_go_parse_bool(install, raw, expected):
    assert serve.candidates_enabled(str(install), environ={"ATLAS_CANDIDATES": raw}) is expected


@pytest.mark.parametrize("step", ["_wait_until_ready", "_show_requests"])
def test_ctrl_c_with_candidates_on_stops_all_three_services(install, docker, monkeypatch, capfd, step):
    (install / ".env").write_text((install / ".env").read_text() + "ATLAS_CANDIDATES=true\n")

    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(serve, step, interrupt)

    assert serve.main([]) == 130

    assert calls(docker)[-1] == STOP_WITH_V3
    assert "Traceback" not in capfd.readouterr().err


@pytest.mark.parametrize("bad_value", ["yes", "no", "maybe", "2"])
def test_invalid_candidates_value_starts_nothing_and_names_the_variable(install, docker, capfd, bad_value):
    (install / ".env").write_text((install / ".env").read_text() + f"ATLAS_CANDIDATES={bad_value}\n")

    assert serve.main(["--detach"]) == 1

    check_error(capfd, "ATLAS_CANDIDATES")
    assert calls(docker) == []


def test_invalid_candidates_value_omits_rejected_value_such_as_endpoint_key(install, docker, capfd):
    (install / ".env").write_text((install / ".env").read_text() + f"ATLAS_CANDIDATES={KEY}\n")

    assert serve.main(["--detach"]) == 1

    check_error(capfd, "ATLAS_CANDIDATES", "true", "false")
    assert calls(docker) == []


def test_compose_startup_environment_drops_empty_atlas_shell_values(install, docker, monkeypatch):
    (docker / "docker").write_text(
        "#!/bin/sh\n"
        'cd "$(dirname "$0")"\n'
        'echo "$*" >> calls\n'
        'case "$*" in\n'
        '  *" up "*) env > up-env; echo "output of compose"; exit 0 ;;\n'
        "esac\n"
    )
    (docker / "docker").chmod(0o755)
    (install / ".env").write_text((install / ".env").read_text() + "ATLAS_CANDIDATES=true\nATLAS_V3_PORT=18070\n")
    empty_keys = (
        "ATLAS_CANDIDATES",
        "ATLAS_V3_PORT",
        "ATLAS_V3_URL",
        "ATLAS_V3_MODEL_CALLS",
        "ATLAS_V3_CANDIDATES",
        "ATLAS_V3_REPAIRS",
    )
    for key in empty_keys:
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("ATLAS_IMAGE_TAG", "dev")

    assert serve.main(["--detach"]) == 0

    child_env = dict(line.split("=", 1) for line in (docker / "up-env").read_text().splitlines() if "=" in line)
    for key in empty_keys:
        assert key not in child_env
    assert child_env["ATLAS_IMAGE_TAG"] == "dev"
    assert [call for call in calls(docker) if " up " in call] == [START_WITH_V3]
