"""The V3 service's parse check route. It parses a Python file, runs none of it, and does not check another language.
What the service prints holds nothing of the request."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import adapters
import main

SERVICE = Path(__file__).resolve().parents[3] / "services" / "v3-service"


@pytest.fixture
def service(monkeypatch):
    """The address of the real handler, with no token configured."""
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "")
    server = ThreadingHTTPServer(("127.0.0.1", 0), main.V3Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def post(address, body):
    """POST a body to the route; gives (status, answer)."""
    request = urllib.request.Request(f"{address}/internal/parse_check", data=body)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


@pytest.mark.parametrize("path, source, answer", [
    pytest.param("src/app.py", "def f():\n    return 1\n", {"status": "passed", "error": ""}, id="python that parses"),
    pytest.param("src/app.py", "\ufeffx = 1\n", {"status": "passed", "error": ""}, id="python that starts with a byte order mark"),
    pytest.param("src/app.py", "\ufeffx = (\n",
                 {"status": "failed", "error": 'File "app.py", line 1\nSyntaxError: \'(\' was never closed'}, id="a byte order mark with a real syntax error"),
    pytest.param("src/app.py", "x = 1\ndef f()\n    return x\n",
                 {"status": "failed", "error": 'File "app.py", line 2\nSyntaxError: expected \':\''}, id="python that does not parse"),
    pytest.param("src/app.js", "function f( {\n", {"status": "not_checked", "error": ""}, id="another language"),
])
def test_the_answer_gives_the_result_of_the_parse_check(service, path, source, answer):
    assert post(service, json.dumps({"path": path, "source": source}).encode()) == (200, answer)


@pytest.mark.parametrize("body", [
    pytest.param(b"{not json", id="not json"),
    pytest.param(b'{"source": "x = 1"}', id="no path"),
    pytest.param(b'{"path": "", "source": "x = 1"}', id="an empty path"),
    pytest.param(b'{"path": "app.py"}', id="no source"),
    pytest.param(b'{"path": "app.py", "source": 5}', id="a source that is no text"),
])
def test_a_body_without_a_path_and_a_source_is_refused(service, body):
    status, _ = post(service, body)
    assert status == 400


def test_a_request_without_the_token_is_refused(service, monkeypatch):
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "a-stand-in-token")
    status, _ = post(service, b'{"path": "app.py", "source": "x = 1"}')
    assert status == 401


def test_the_route_runs_no_code_of_the_body(service, tmp_path):
    marker = tmp_path / "marker"
    source = f"open({str(marker)!r}, 'w').close()\n"
    status, answer = post(service, json.dumps({"path": "app.py", "source": source}).encode())
    assert (status, answer["status"]) == (200, "passed")
    assert not marker.exists()


def test_the_service_prints_nothing_of_the_request(tmp_path):
    # The service runs as its own process, because pytest catches the warnings of Python in this one.
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    output = tmp_path / "output"
    environment = {**os.environ, "ATLAS_V3_PORT": str(port), "PYTHONWARNINGS": "default"}
    with output.open("wb") as log:
        process = subprocess.Popen([sys.executable, "main.py"], cwd=SERVICE, env=environment, stdout=log, stderr=log)
    try:
        deadline = time.monotonic() + 30
        with socket.socket() as probe:
            while probe.connect_ex(("127.0.0.1", port)) != 0 and time.monotonic() < deadline:
                time.sleep(0.1)
        # Python warns about the escape "\d", with the file name and the line of the source.
        warned = post(f"http://127.0.0.1:{port}", json.dumps({"path": "private_name.py", "source": 'private_text = "\\d"\n'}).encode())
        failed = post(f"http://127.0.0.1:{port}", json.dumps({"path": "private_name.py", "source": "private_text = (\n"}).encode())
    finally:
        process.terminate()
        process.wait(timeout=10)
    assert (warned[1]["status"], failed[1]["status"]) == ("passed", "failed")
    printed = output.read_text()
    assert "starting on" in printed
    assert "private" not in printed
