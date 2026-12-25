"""The endpoint with the evidence chain on and off, through POST /v1/chat/completions.

The atlas-endpoint command of services/proxy runs on a local port. Its
model is a fake engine that answers each chat request with one write of
total.py. That file has a seeded defect: it does not parse.

The V3 service is the real Python service of test_stage_switches.py, with
its own fake engine. The last message of the request is a failed test.
With the switch on, the endpoint sends the write to the service. PR-CoT
makes a new file, the service checks it with its parse check, and the
endpoint puts it in the same tool call. With the switch off,
the client gets the write of the model and the service gets no request.

ATLAS 4.0 runs no code of the model (ADR 0026). The fixture `connections`
of test_no_run.py keeps each connection that the process of the test and of
the service opens, so the test sees that the service connects to its engine
only. The test also runs no code: it applies the write to a dict and parses
the file with `compile`.
"""
import json
import socket
import subprocess
import threading
import time
import urllib.request
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import adapters
import main
import pytest
import stage_telemetry
import test_no_run
import test_stage_switches

V3Engine = test_stage_switches.FakeEngine
# The fixtures of the two modules. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow
connections = test_no_run.connections

REPO = Path(__file__).resolve().parents[3]
# A recorded turn of OpenCode 2.2.7. Its first 8 messages end with the first failed run of total.py.
# The test puts pytest in place of that run, because only a failed test command starts a repair.
RECORDING = REPO / "tests" / "conformance" / "opencode" / "2.2.7-failed-runs" / "17.json"
CLIENT_KEY = "test-client-key"
# The reasoning of each model call of the service. It is in no file and in no reply of the two engines.
SERVICE_REASONING = "the-service-thinks-about-the-bracket"

FIXED_TOTAL = '''import sys


def read_numbers(path):
    numbers = []
    for line in open(path):
        numbers.append(int(line))
    return numbers


print(sum(read_numbers("numbers.txt")))
'''
# The seeded defect: one closing bracket is missing, so the file does not parse.
# The file has 10 lines or more, because the endpoint sends no smaller code file to the service.
DEFECT_TOTAL = FIXED_TOTAL.replace("int(line))", "int(line)")
MODEL_CALL = {"id": "call_model", "type": "function",
              "function": {"name": "write",
                           "arguments": json.dumps({"path": "total.py", "content": DEFECT_TOTAL})}}


class ModelEngine(BaseHTTPRequestHandler):
    """The engine of the endpoint. Each chat request gets MODEL_CALL."""
    chat_requests = 0

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.reply("application/json", json.dumps({"default_generation_settings": {"n_ctx": 32768}}))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        # Masking counts the prompt tokens with these two routes. They are not chat requests.
        if self.path == "/apply-template":
            self.reply("application/json", json.dumps({"prompt": "the prompt"}))
            return
        if self.path == "/tokenize":
            self.reply("application/json", json.dumps({"tokens": [0] * 100}))
            return
        ModelEngine.chat_requests += 1
        if not body.get("stream"):
            message = {"role": "assistant", "content": None, "tool_calls": [MODEL_CALL]}
            self.reply("application/json", json.dumps(
                {"choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]}))
            return
        delta = {"role": "assistant", "tool_calls": [{"index": 0, **MODEL_CALL}]}
        frames = [{"choices": [{"index": 0, "delta": delta}]},
                  {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]
        self.reply("text/event-stream",
                   "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames) + "data: [DONE]\n\n")

    def reply(self, content_type, text):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(text.encode())))
        self.end_headers()
        self.wfile.write(text.encode())


@pytest.fixture(scope="module")
def endpoint_binary(tmp_path_factory):
    """The atlas-endpoint command of this checkout. The build needs `go` on the PATH."""
    binary = tmp_path_factory.mktemp("endpoint") / "atlas-endpoint"
    subprocess.run(["go", "build", "-buildvcs=false", "-o", str(binary), "./cmd/atlas-endpoint"],
                   cwd=REPO / "services" / "proxy", check=True)
    return binary


@pytest.fixture
def model_engine():
    ModelEngine.chat_requests = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), ModelEngine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def service_requests(monkeypatch):
    """Each /v3/generate body that the service accepts, in arrival order."""
    bodies = []
    read_body = main.V3Handler._generate_body

    def kept(handler):
        body = read_body(handler)
        bodies.append(body)
        return body

    monkeypatch.setattr(main.V3Handler, "_generate_body", kept)
    return bodies


def run_endpoint(binary, folder, engine, settings):
    """Start atlas-endpoint on a free local port. Returns the process and its address."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    key_file = folder / "endpoint-key"
    key_file.write_text(CLIENT_KEY)
    key_file.chmod(0o600)
    env = {"HOME": str(folder), "ATLAS_PROXY_HOST": "127.0.0.1", "ATLAS_PROXY_PORT": str(port),
           "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine.server_port}",
           "ATLAS_SERVICE_TOKEN_FILE": str(folder / "no-token"),
           "ATLAS_ENDPOINT_KEY_FILE": str(key_file), **settings}
    with open(folder / "endpoint.log", "wb") as log:
        process = subprocess.Popen([str(binary)], env=env, stdout=log, stderr=subprocess.STDOUT)
    address = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(address + "/health", timeout=1).close()
            return process, address
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise AssertionError("atlas-endpoint did not start:\n" + (folder / "endpoint.log").read_text())


def tool_calls_of(reply_text, stream):
    """The tool calls that the client got, from a complete reply or from an event stream."""
    if not stream:
        return json.loads(reply_text)["choices"][0]["message"]["tool_calls"]
    calls = {}
    for block in reply_text.split("\n\n"):
        if not block.startswith("data: {"):
            continue
        for choice in json.loads(block.removeprefix("data: "))["choices"]:
            for part in choice["delta"].get("tool_calls") or []:
                call = calls.setdefault(part["index"], {"id": "", "name": "", "arguments": ""})
                call["id"] += part.get("id") or ""
                call["name"] += (part.get("function") or {}).get("name") or ""
                call["arguments"] += (part.get("function") or {}).get("arguments") or ""
    return [{"id": call["id"], "type": "function",
             "function": {"name": call["name"], "arguments": call["arguments"]}}
            for _, call in sorted(calls.items())]


def delta_text(reply_text, field):
    """The text that an event stream gave the client in one field of its deltas."""
    text = ""
    for block in reply_text.split("\n\n"):
        if block.startswith("data: {"):
            for choice in json.loads(block.removeprefix("data: "))["choices"]:
                text += choice["delta"].get(field) or ""
    return text


@pytest.mark.parametrize("stream", [True, False], ids=["stream", "complete"])
@pytest.mark.parametrize("switch", ["true", "false", None], ids=["on", "off", "not-set"])
def test_the_switch_decides_if_the_client_gets_the_file_of_the_service(
        flow, connections, service_requests, model_engine, endpoint_binary, tmp_path, switch, stream):
    V3Engine.code = FIXED_TOTAL
    V3Engine.reasoning = SERVICE_REASONING
    service_address = flow.url.removesuffix("/v3/generate")
    settings = {"ATLAS_V3_URL": service_address}
    if switch is not None:
        settings["ATLAS_EVIDENCE_CHAIN"] = switch
    recorded = json.loads(RECORDING.read_text().replace("python3 total.py", "pytest"))
    recorded["messages"] = recorded["messages"][:8]
    recorded["stream"] = stream
    process, address = run_endpoint(endpoint_binary, tmp_path, model_engine, settings)

    try:
        request = urllib.request.Request(
            address + "/v1/chat/completions", data=json.dumps(recorded).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {CLIENT_KEY}",
                     "User-Agent": "opencode/latest/2.2.7/cli"})
        with urllib.request.urlopen(request, timeout=120) as response:
            reply_text = response.read().decode()
            calls = tool_calls_of(reply_text, stream)
    finally:
        process.terminate()
        process.wait(timeout=15)

    print(f"switch={switch} stream={stream}: model calls of the endpoint={ModelEngine.chat_requests} "
          f"service requests={len(service_requests)} model calls of the service={len(V3Engine.requests)} "
          f"connections={sorted(set(connections))}")
    # The client gets one call, at the place of the call of the model, with its ID, name and path.
    assert len(calls) == 1
    assert (calls[0]["id"], calls[0]["function"]["name"]) == ("call_model", "write")
    arguments = json.loads(calls[0]["function"]["arguments"])
    assert sorted(arguments) == ["content", "path"]
    assert arguments["path"] == "total.py"
    # The client applies the write. This is the file in its workspace after the reply.
    workspace = {"total.py": 'print(sum(map(int, open("number.txt"))))\n'}
    workspace[arguments["path"]] = arguments["content"]
    assert ModelEngine.chat_requests == 1
    # This process connects to the endpoint, and its service connects to the engine of the service.
    engine_of_the_service = urlsplit(adapters.INFERENCE_URL).netloc
    assert set(connections) <= {urlsplit(address).netloc, engine_of_the_service}

    # While the service works, a stream gets its reasoning and one ATLAS line for each stage, as thinking only.
    # A complete reply, and each reply with the switch off, gets neither.
    thinking = delta_text(reply_text, "reasoning_content") if stream else ""
    stage_lines = [line for line in thinking.splitlines()
                   if line.startswith("ATLAS: ") and line.removeprefix("ATLAS: ").split(" ")[0] in stage_telemetry.STAGES]
    if switch == "true" and stream:
        assert SERVICE_REASONING in thinking
        assert stage_lines
        assert SERVICE_REASONING not in delta_text(reply_text, "content")
        assert SERVICE_REASONING not in calls[0]["function"]["arguments"]
    else:
        assert SERVICE_REASONING not in reply_text
        assert stage_lines == []

    if switch == "true":
        assert len(service_requests) == 1
        sent = service_requests[0]
        assert sent["file_path"] == "total.py"
        assert sent["turn"]["start_stage"] == "pr_cot"
        (failure,) = sent["turn"]["failures"]
        assert failure["code"] == 'print(sum(open("numbers.txt")))\n'
        assert failure["error"] == recorded["messages"][7]["content"]
        assert "first_reply" not in sent
        assert sent["limits"] == {"model_calls": 40, "candidates": 6, "repairs": 2}
        assert sent["user_message"] == recorded["messages"][1]["content"]
        assert sent["project_context"] == {"numbers.txt": "4\n5\n6"}
        assert 1 <= len(V3Engine.requests) <= 40
        assert workspace["total.py"] == FIXED_TOTAL
        compile(workspace["total.py"], "total.py", "exec")
    else:
        assert service_requests == []
        assert V3Engine.requests == []
        assert workspace["total.py"] == DEFECT_TOTAL
        with pytest.raises(SyntaxError):
            compile(workspace["total.py"], "total.py", "exec")
