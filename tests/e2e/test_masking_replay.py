"""The replays of scripts/research/masking_replay.py, with synthetic records and a fake engine."""
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "masking_replay.py"
CLIENT_IMAGE = "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
HEADERS = {"User-Agent": "opencode/latest/2.2.7/cli"}
PRIVATE = "private task text 7f3a"
TOOLS = [{"type": "function", "function": {"name": "read", "parameters": {
    "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"],
}}}]


def reply(text):
    return json.dumps({"choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                                    "finish_reason": "stop"}],
                       "usage": {"prompt_tokens": 100, "prompt_tokens_details": {"cached_tokens": 60}}})


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


class FakeEngine(BaseHTTPRequestHandler):
    """A prompt with "long task" has 20,000 tokens, other prompts 100. Each chat gets the same reply."""

    def log_message(self, format, *args):
        pass

    def answer(self, value, status=200):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer(self.server.slots if self.path == "/slots" else {"total_slots": 1})  # or /props

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        self.server.calls.append((self.path, body))
        if self.path == "/apply-template":
            self.answer({"prompt": json.dumps(body["messages"])})
        elif self.path == "/tokenize":
            self.answer({"tokens": [1] * (20000 if "long task" in body["content"] else 100)})
        elif self.path == "/v1/chat/completions":
            self.answer(json.loads(self.server.chat_reply), self.server.chat_status)
        else:
            self.answer({})  # /slots/0?action=erase


@contextmanager
def fake_engine():
    server = HTTPServer(("127.0.0.1", 0), FakeEngine)
    server.calls = []
    server.chat_reply, server.chat_status = reply("Done."), 200
    server.slots = [{"id": 0, "id_task": 7}, {"id": 1}]  # Slot 0 did the newest task.
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def client_body(task, results=4):
    """A streamed work request with tool results of three lines, each from its own step."""
    messages = [{"role": "user", "content": task}]
    for n in range(1, results + 1):
        call = {"id": f"call{n}", "type": "function", "function": {"name": "read", "arguments": f'{{"path": "file{n}.py"}}'}}
        messages += [{"role": "assistant", "content": "", "tool_calls": [call]},
                     {"role": "tool", "tool_call_id": f"call{n}", "content": "line\n" * 3}]
    return {"model": "default", "stream": True, "max_completion_tokens": 4096, "messages": messages, "tools": TOOLS}


@pytest.fixture(scope="module")
def launcher(tmp_path_factory):
    binary = tmp_path_factory.mktemp("launcher") / "maskingscreen"
    subprocess.run(["go", "build", "-o", binary, "./internal/endpoint/maskingscreen"],
                   cwd=ROOT / "services" / "proxy", check=True, timeout=180)
    return binary


def test_select_keeps_only_requests_that_masking_changes(tmp_path, launcher):
    long_body, short_body = client_body("long task"), client_body("short task")
    round_folder = tmp_path / "round"
    (round_folder / "requests").mkdir(parents=True)
    write_jsonl(round_folder / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE},
                                               "requests_file": "requests/run1.jsonl"}])
    write_jsonl(round_folder / "requests" / "run1.jsonl", [{"kind": "work", "headers": HEADERS, "body": long_body},
                                                            {"kind": "work", "headers": HEADERS, "body": short_body}])
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--launcher", launcher, "--engine",
                                 f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, round_folder],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 2\nno engine call: 0\neligible: 1\n" in result.stdout
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    canonical = json.dumps(long_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert entry["request"] == hashlib.sha256(canonical.encode()).hexdigest()
    assert (entry["round"], entry["run"]) == (str(round_folder), "run1")
    assert json.loads(entry["off"]) == long_body
    on = json.loads(entry["on"])
    assert [m["content"] for m in on["messages"] if m["role"] == "tool"] == [
        "[result removed: read of file1.py, 3 lines]", "line\n" * 3, "line\n" * 3, "line\n" * 3]
    assert on["messages"][:2] == long_body["messages"][:2]


def test_select_compares_tuned_masking_with_masking(tmp_path, launcher):
    seven_steps, four_steps = client_body("long task", results=7), client_body("long task", results=4)
    round_folder = tmp_path / "round"
    (round_folder / "requests").mkdir(parents=True)
    write_jsonl(round_folder / "runs.jsonl", [
        {"run": "run1", "client_image": {"id": "sha256:new"}, "requests_file": "requests/run1.jsonl"},
        {"run": "run2", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "requests/run2.jsonl"}])
    write_jsonl(round_folder / "requests" / "run1.jsonl", [{"kind": "work", "headers": HEADERS, "body": seven_steps},
                                                            {"kind": "work", "headers": HEADERS, "body": four_steps}])
    write_jsonl(round_folder / "requests" / "run2.jsonl", [{"kind": "work", "headers": HEADERS, "body": client_body("long task", results=8)}])
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "masking-tuned",
                                 "--client-image", "sha256:new", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, round_folder],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 2\nno engine call: 0\neligible: 2\n" in result.stdout
    entries = [json.loads(line) for line in manifest.read_text().splitlines()]
    kept = [[[m["content"].startswith("line") for m in json.loads(entry[position])["messages"] if m["role"] == "tool"]
             for position in ("off", "on")] for entry in entries]
    assert kept == [[[False] * 4 + [True] * 3, [False] * 2 + [True] * 5],  # seven steps: 3 results, then 5 steps
                    [[False] + [True] * 3, [True] * 4]]                    # four steps: the tuned rule keeps each one


def test_select_refuses_rounds_without_the_client_image(tmp_path):
    round_folder = tmp_path / "round"
    round_folder.mkdir()
    write_jsonl(round_folder / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "requests/run1.jsonl"}])
    manifest = tmp_path / "manifest.jsonl"

    result = subprocess.run([sys.executable, SCRIPT, "select", "--client-image", "sha256:new", "--launcher", "unused",
                             "--engine", "http://127.0.0.1:1", "--manifest", manifest, round_folder],
                            capture_output=True, text=True, timeout=120)

    assert result.returncode == 2
    assert result.stderr == "refused: no run of the given rounds has the client image sha256:new\n"
    assert not manifest.exists()


def test_select_finds_the_requests_that_the_short_tool_view_changes(tmp_path, launcher):
    # The profile of the client has a short text for this parameter. The request has no tool result.
    tools = json.loads(json.dumps(TOOLS))
    tools[0]["function"]["parameters"]["properties"]["path"]["description"] = "File or directory to read"
    first_request = {**client_body("long task"), "messages": [{"role": "user", "content": "long task"}], "tools": tools}
    without_texts = {**first_request, "tools": TOOLS}
    other_client = {**first_request, "messages": [{"role": "user", "content": "other task"}]}
    round_folder = tmp_path / "round"
    round_folder.mkdir()
    write_jsonl(round_folder / "runs.jsonl", [
        {"run": "run1", "client_image": {"id": "sha256:new"}, "requests_file": "run1.jsonl"},
        {"run": "run2", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run2.jsonl"}])
    write_jsonl(round_folder / "run1.jsonl", [{"kind": "work", "headers": HEADERS, "body": first_request},
                                              {"kind": "work", "headers": HEADERS, "body": without_texts}])
    write_jsonl(round_folder / "run2.jsonl", [{"kind": "work", "headers": HEADERS, "body": other_client}])
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "short-tool-view",
                                 "--client-image", "sha256:new", "--launcher", launcher, "--engine",
                                 f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, round_folder],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 2\nno engine call: 0\neligible: 1\n" in result.stdout
    assert "masking outcomes: unchanged 2\n" in result.stdout  # Masking is on, and these requests need none.
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    off, on = json.loads(entry["off"]), json.loads(entry["on"])
    assert off["tools"] == tools
    path = on["tools"][0]["function"]["parameters"]["properties"]["path"]
    assert path["description"] == "File or folder"
    path["description"] = "File or directory to read"
    assert on == off


def test_select_rebuilds_the_session_for_the_compiled_prompt(tmp_path, launcher):
    # The user types a rule. The client then summarizes the session, and its later requests do not hold the rule.
    headers = {**HEADERS, "x-opencode-session-id": "ses_1", "Host": "recorded.invalid", "Accept-Encoding": "gzip"}
    first = client_body("Keep the old flag.", results=1)
    summary = {**first, "messages": first["messages"] + [{"role": "user", "content": "You MUST summarize the conversation now."}]}
    summary_reply = ('data: {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "A flag."}, "finish_reason": null}]}\n\n'
                     'data: {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}\n\ndata: [DONE]\n\n')
    later = client_body("<conversation-checkpoint>\n<summary>\nA flag.\n</summary>\n</conversation-checkpoint>", results=6)
    later["messages"][2]["content"] = "long task\n"  # Only this result is older than the five newest steps.
    later["messages"][-2]["reasoning_content"] = (
        "ATLAS: generating (candidate 1)\nThe draft.\nATLAS: generating (candidate 2)\nThe answer.\nATLAS: selected (candidate 2)\n")
    title = {"model": "default", "stream": True, "messages": [{"role": "user", "content": "Name this session."}]}
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [
        {"kind": "side", "headers": headers, "body": title, "reply": summary_reply},
        {"kind": "work", "headers": headers, "body": first, "reply": summary_reply},
        {"kind": "engine_call", "headers": {}, "body": first, "reply": summary_reply},
        {"kind": "work", "headers": headers, "body": None},
        {"kind": "work", "headers": headers, "body": summary, "reply": summary_reply},
        {"kind": "work", "headers": headers, "body": later}])
    manifest, bodies = tmp_path / "manifest.jsonl", tmp_path / "bodies.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "compiled-prompt", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest,
                                 "--bodies", bodies, tmp_path], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 3\nno engine call: 0\neligible: 1\n" in result.stdout
    assert "client requests sent: 4\nwith no recorded reply: 1\n" in result.stdout
    assert "eligible after a compaction: 1\ncompiled_prompt outcomes: sent 1\n" in result.stdout
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    off, on = json.loads(entry["off"]), json.loads(entry["on"])
    assert off["messages"][0] == later["messages"][0]  # Masking is on, and the switch is off.
    assert off["messages"][2]["content"] == "[result removed: read of file1.py, 1 lines]"
    assert "Keep the old flag." in on["messages"][0]["content"]
    later["messages"][-2]["reasoning_content"] = "The answer."  # As in the product, the engine gets no progress text.
    assert off["messages"][-2] == later["messages"][-2]
    assert on["messages"][1:] == later["messages"][3:]
    ordered, = [json.loads(line) for line in bodies.read_text().splitlines()]
    assert ordered["run"] == "run1"
    assert [json.loads(request["off"])["messages"][0] for request in ordered["requests"]] == [
        first["messages"][0], first["messages"][0], later["messages"][0]]


def test_select_adds_the_task_cards_and_the_session_rules_to_the_compiled_prompt(tmp_path, launcher):
    # The first task ended with a reply. Its user message has the marker word "never". The second task is the current one.
    earlier_task = [{"role": "user", "content": "Never rename a public function. Repair the parser."},
                    {"role": "assistant", "content": "The parser accepts an empty line now."}]
    body = client_body("Write the guide.", results=6)
    body["messages"][2]["content"] = "long task\n"  # Only this result is older than the five newest steps.
    body["messages"] = earlier_task + body["messages"]
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [{"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body}])
    manifest, bodies = tmp_path / "manifest.jsonl", tmp_path / "bodies.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "session-scope", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest,
                                 "--bodies", bodies, tmp_path], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 1\nno engine call: 0\neligible: 1\n" in result.stdout
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    off, on = json.loads(entry["off"]), json.loads(entry["on"])
    assert off["messages"][1:] == on["messages"][1:] == body["messages"][5:]  # Both have the packet and the five newest steps.
    off_packet, on_packet = off["messages"][0]["content"], on["messages"][0]["content"]
    assert "Never rename a public function. Repair the parser." in off_packet
    assert "Never rename a public function. Repair the parser." in on_packet
    card, rules = "The work for that message, as the messages of the session show it:", "# Sentences of earlier user messages"
    assert card not in off_packet
    assert rules not in off_packet
    assert card in on_packet
    assert "The parser accepts an empty line now." in on_packet
    assert rules in on_packet
    assert "\nNever rename a public function\n" in on_packet


def test_select_sends_a_repeated_request_again_and_counts_it_one_time(tmp_path, launcher):
    body = client_body("Repair the parser.", results=6)
    body["messages"][2]["content"] = "long task\n"
    record = {"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body}
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [record, record])
    manifest, bodies = tmp_path / "manifest.jsonl", tmp_path / "bodies.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "compiled-prompt", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest,
                                 "--bodies", bodies, tmp_path], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 1\nno engine call: 0\neligible: 1\n" in result.stdout
    assert "work requests with different engine bodies, repeats included: 2\n" in result.stdout
    assert "repeated requests with other engine bodies: 0\n" in result.stdout
    assert len(manifest.read_text().splitlines()) == 1
    ordered, = [json.loads(line) for line in bodies.read_text().splitlines()]
    assert len(ordered["requests"]) == 2


def test_select_compares_the_old_regions_with_the_compiled_prompt(tmp_path, launcher):
    # Two results are older than the five newest steps. Only the second one matches the newest request.
    body = client_body("Repair the shop.", results=7)
    body["messages"][2]["content"] = "long task\n"  # From this size, the endpoint makes a packet.
    old_result = "def cart_total(cart):\n    return cart.sum - 1\n"
    body["messages"][4]["content"] = old_result
    body["messages"][-2]["reasoning_content"] = (
        "ATLAS: generating (candidate 1)\nThe draft.\nATLAS: generating (candidate 2)\nThe answer.\nATLAS: selected (candidate 2)\n")
    # The endpoint adds old regions only while the newest request follows the packet.
    body["messages"].append({"role": "user", "content": "Repair cart_total."})
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [{"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body}])
    manifest, bodies = tmp_path / "manifest.jsonl", tmp_path / "bodies.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "session-rank", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest,
                                 "--bodies", bodies, tmp_path], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 1\nno engine call: 0\neligible: 1\n" in result.stdout
    assert "compiled_prompt outcomes: sent 1\n" in result.stdout
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    off, on = json.loads(entry["off"]), json.loads(entry["on"])
    off_packet, on_packet = off["messages"][0]["content"], on["messages"][0]["content"]
    assert "# Earlier messages, the oldest first" in off_packet  # The compiled prompt is on in both positions.
    assert "# Earlier messages, the oldest first" in on_packet
    assert old_result not in off_packet
    assert old_result in on_packet
    kept = body["messages"][5:]
    kept[-3]["reasoning_content"] = "The answer."  # As in the product, the engine gets no progress text.
    assert off["messages"][1:] == on["messages"][1:] == kept


def test_select_sends_the_plan_call_to_the_engine_and_the_plan_reaches_only_the_on_body(tmp_path, launcher):
    body = client_body("Repair the parser.", results=6)
    body["messages"][2]["content"] = "long task\n"  # The fake engine counts enough tokens for a packet.
    recorded_reply = ('data: {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Fine."}, "finish_reason": null}]}\n\n'
                      'data: {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}\n\ndata: [DONE]\n\n')
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [{"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body,
                                           "reply": recorded_reply}])
    manifest = tmp_path / "manifest.jsonl"
    plan = json.loads(reply("- Read the parser\n> Correct the empty case\n- Run the tests"))
    plan["usage"]["completion_tokens"] = 21

    with fake_engine() as engine:
        engine.chat_reply = json.dumps(plan)
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "plan-element", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, tmp_path],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 1\nno engine call: 0\neligible: 1\n" in result.stdout
    assert "plan_element outcomes: made 1\nplan calls: 1\ngenerated tokens of a plan call: median 21, maximum 21\n" in result.stdout
    assert "runs with 1 plan calls: 1\n" in result.stdout
    assert "Correct the empty case" not in result.stdout + result.stderr
    entry, = [json.loads(line) for line in manifest.read_text().splitlines()]
    off_packet, on_packet = (json.loads(entry[position])["messages"][0]["content"] for position in ("off", "on"))
    assert "Repair the parser." in off_packet
    assert off_packet != "Repair the parser."
    assert on_packet.startswith(off_packet.rstrip())
    assert "Correct the empty case" in on_packet
    assert "Correct the empty case" not in off_packet
    # Only the plan call reached the engine. Each other model call got the recorded reply.
    plan_call, = [sent for path, sent in engine.calls if path == "/v1/chat/completions"]
    assert (plan_call["tool_choice"], plan_call["max_tokens"], plan_call["seed"]) == ("none", 400, 12)
    paths = [path for path, _ in engine.calls]
    assert paths[paths.index("/v1/chat/completions") - 1] == "/slots/0?action=erase"


def test_select_gives_equal_bodies_after_an_invalid_plan(tmp_path, launcher):
    body = client_body("Repair the parser.", results=6)
    body["messages"][2]["content"] = "long task\n"
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [{"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body}])
    manifest = tmp_path / "manifest.jsonl"
    no_plan = json.loads(reply("I will correct the parser."))
    no_plan["usage"]["completion_tokens"] = 7

    with fake_engine() as engine:
        engine.chat_reply = json.dumps(no_plan)
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "plan-element", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, tmp_path],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "client work requests: 1\nno engine call: 0\neligible: 0\n" in result.stdout
    assert "compiled_prompt outcomes: sent 1\n" in result.stdout
    assert "plan_element outcomes: invalid 1\nplan calls: 1\n" in result.stdout
    assert manifest.read_text() == ""


def test_select_stops_when_the_engine_refuses_a_plan_call(tmp_path, launcher):
    body = client_body("Repair the parser.", results=6)
    body["messages"][2]["content"] = "long task\n"
    write_jsonl(tmp_path / "runs.jsonl", [{"run": "run1", "client_image": {"id": CLIENT_IMAGE}, "requests_file": "run1.jsonl"}])
    write_jsonl(tmp_path / "run1.jsonl", [{"kind": "work", "headers": {**HEADERS, "x-opencode-session-id": "ses_1"}, "body": body}])
    manifest = tmp_path / "manifest.jsonl"

    with fake_engine() as engine:
        engine.chat_status = 500
        result = subprocess.run([sys.executable, SCRIPT, "select", "--switch", "plan-element", "--launcher", launcher,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--manifest", manifest, tmp_path],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 2
    assert result.stderr == "refused: the engine failed in 1 requests that need a plan\n"
    assert not manifest.exists()


def ordered_bodies(tmp_path):
    """Two runs with two work requests each. The compiled prompt changes only the second request."""
    runs = []
    for run in ("run1", "run2"):
        first = json.dumps({"messages": [{"role": "user", "content": f"{run} first {PRIVATE}"}], "max_completion_tokens": 4096})
        off = json.dumps({"messages": [{"role": "user", "content": f"{run} second off"}], "max_completion_tokens": 4096})
        on = json.dumps({"messages": [{"role": "user", "content": f"{run} second on"}], "max_completion_tokens": 4096})
        runs.append({"round": "round", "run": run, "requests": [{"request": "a", "off": first, "on": first},
                                                                {"request": "b", "off": off, "on": on}]})
    write_jsonl(tmp_path / "bodies.jsonl", runs)
    return tmp_path / "bodies.jsonl"


def test_time_sends_one_position_of_a_run_in_order_after_one_slot_erase(tmp_path):
    bodies, rows = ordered_bodies(tmp_path), tmp_path / "times.jsonl"

    with fake_engine() as engine:
        command = [sys.executable, SCRIPT, "time", "--bodies", bodies, "--rows", rows,
                   "--engine", f"http://127.0.0.1:{engine.server_port}", "--minutes"]
        stopped = subprocess.run([*command, "0"], capture_output=True, text=True, timeout=120)
        result = subprocess.run([*command, "10"], capture_output=True, text=True, timeout=120)

    assert stopped.stdout == "runs of the draw: 2\nruns still open: 2\nincomplete runs: 0\n"
    assert result.returncode == 0, result.stderr
    calls = [body["messages"][0]["content"].replace(f" {PRIVATE}", "") if path == "/v1/chat/completions" else path
             for path, body in engine.calls]
    erase = "/slots/0?action=erase"
    assert calls == [erase, "run1 first", "run1 second off", erase, "run1 first", "run1 second on",
                     erase, "run2 first", "run2 second on", erase, "run2 first", "run2 second off"]
    chats = [body for path, body in engine.calls if path == "/v1/chat/completions"]
    assert {(body["id_slot"], body["max_completion_tokens"], body["seed"]) for body in chats} == {(0, 1, 12)}
    assert "runs still open: 0\nincomplete runs: 0\npairs with a compiled prompt: 2, from 2 runs\n" in result.stdout
    assert PRIVATE not in result.stdout + rows.read_text()


def test_time_leaves_out_the_runs_of_an_earlier_replay_and_makes_no_draw(tmp_path):
    bodies, earlier, rows = tmp_path / "bodies.jsonl", tmp_path / "earlier.jsonl", tmp_path / "times.jsonl"
    names = [f"run{n:02}" for n in range(23)]
    write_jsonl(bodies, [{"round": "round", "run": name, "requests": [
        {"request": name, "off": json.dumps({"messages": [{"role": "user", "content": f"{name} off"}]}),
         "on": json.dumps({"messages": [{"role": "user", "content": f"{name} on"}]})}]} for name in names])
    # The second row has the name of a run, but it is from another round. So run05 stays.
    write_jsonl(earlier, [{"round": "round", "run": "run01"}, {"round": "other round", "run": "run05"}])

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "time", "--without", earlier, "--bodies", bodies, "--rows", rows,
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--minutes", "10"],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    calls = [body["messages"][0]["content"] for path, body in engine.calls if path == "/v1/chat/completions"]
    assert calls[:4] == ["run00 off", "run00 on", "run02 on", "run02 off"]
    remaining = [name for name in names if name != "run01"]  # 22 runs, more than the 20 runs of a draw
    assert sorted(calls) == sorted(f"{name} {position}" for name in remaining for position in ("off", "on"))
    assert result.stdout.startswith("runs of the draw: 22\nruns still open: 0\nincomplete runs: 0\n")


def test_time_refuses_a_missing_file_of_earlier_runs_before_the_first_call(tmp_path):
    bodies, rows = ordered_bodies(tmp_path), tmp_path / "times.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "time", "--without", tmp_path / "missing.jsonl", "--bodies", bodies,
                                 "--rows", rows, "--engine", f"http://127.0.0.1:{engine.server_port}", "--minutes", "10"],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 2
    assert result.stderr == "refused: missing or unreadable earlier time rows\n"
    assert engine.calls == []


def test_time_table_gives_the_medians_and_counts_an_incomplete_run(tmp_path):
    bodies, rows = ordered_bodies(tmp_path), tmp_path / "times.jsonl"
    first = {"elapsed_s": 1.0, "prompt_tokens": 100, "reused_tokens": 0, "slot": 0}
    off = {"elapsed_s": 2.0, "prompt_tokens": 200, "reused_tokens": 90, "slot": 0}
    on = {"elapsed_s": 5.5, "prompt_tokens": 150, "reused_tokens": 40, "slot": 0}
    write_jsonl(rows, [
        {"round": "round", "run": "run1", "compiled": [False, True], "off": [first, off], "on": [first, on]},
        {"round": "round", "run": "run2", "compiled": [False, True], "off": [first, off], "on": [first, {**on, "slot": 1}]}])

    result = subprocess.run([sys.executable, SCRIPT, "time", "--bodies", bodies, "--rows", rows,
                             "--engine", "http://127.0.0.1:1", "--minutes", "10"], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "incomplete runs: 1\npairs with a compiled prompt: 1, from 1 runs\n" in result.stdout
    assert "| compiled-prompt off | 2.000 | 90 | 3.0 |\n| compiled-prompt on | 5.500 | 40 | 6.5 |\n" in result.stdout
    assert "median of the paired differences, on minus off: +3.500 seconds\n" in result.stdout


def eligible_manifest(tmp_path, count):
    """count eligible requests, each from its own run. The bodies hold private text."""
    entries = []
    for n in range(count):
        off = {"messages": [{"role": "user", "content": f"request{n:02} {PRIVATE}"},
                            {"role": "tool", "content": "full result"}], "tools": TOOLS}
        on = {**off, "messages": [off["messages"][0], {"role": "tool", "content": "[result removed]"}]}
        entries.append({"request": f"request{n:02}", "round": "round", "run": f"run{n:02}",
                        "off": json.dumps(off), "on": json.dumps(on)})
    write_jsonl(tmp_path / "manifest.jsonl", entries)
    return tmp_path / "manifest.jsonl", entries


def test_run_sends_both_positions_with_one_seed_after_a_slot_erase(tmp_path):
    manifest, entries = eligible_manifest(tmp_path, 40)
    rows = tmp_path / "rows.jsonl"

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "run", "--manifest", manifest, "--engine",
                                 f"http://127.0.0.1:{engine.server_port}", "--rows", rows, "--minutes", "10"],
                                capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "pairs of the draw: 320\npairs replayed now: 320\npairs still open: 0\n"
    paths = [path for path, _ in engine.calls]
    assert paths == ["/slots/0?action=erase", "/v1/chat/completions"] * 640  # 40 requests, seeds 12 to 19
    chats = [body for path, body in engine.calls if path == "/v1/chat/completions"]
    by_request = {entry["request"]: entry for entry in entries}
    masking_first = []
    for first, second in zip(chats[0::2], chats[1::2]):
        assert first["seed"] == second["seed"]
        assert 12 <= first["seed"] <= 19
        entry = by_request[first["messages"][0]["content"].split()[0]]
        sent = [{k: v for k, v in body.items() if k != "seed"} for body in (first, second)]
        assert sorted(map(json.dumps, sent)) == sorted([entry["off"], entry["on"]])
        masking_first.append(sent[0] == json.loads(entry["on"]))
    assert masking_first == [False, True] * 160
    assert len(rows.read_text().splitlines()) == 640


def test_run_lowers_a_larger_output_limit_to_the_limit_of_the_product(tmp_path):
    body = json.dumps({"messages": [{"role": "user", "content": "request"}], "max_completion_tokens": 12288})
    write_jsonl(tmp_path / "manifest.jsonl", [{"request": f"request{n:02}", "round": "round", "run": "run1", "off": body, "on": body}
                                              for n in range(40)])

    with fake_engine() as engine:
        result = subprocess.run([sys.executable, SCRIPT, "run", "--switch", "session-scope", "--manifest", tmp_path / "manifest.jsonl",
                                 "--engine", f"http://127.0.0.1:{engine.server_port}", "--rows", tmp_path / "rows.jsonl",
                                 "--minutes", "10"], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert {body["max_completion_tokens"] for path, body in engine.calls if path == "/v1/chat/completions"} == {4096}


@pytest.mark.parametrize("on_invalid, off_invalid, outcome", [
    (range(0), range(0), "NO HARM"),
    (range(10), range(0), "HARM"),
    (range(10), range(10, 20), "INCONCLUSIVE"),
])
def test_score_gives_the_registered_outcome(tmp_path, on_invalid, off_invalid, outcome):
    manifest, _ = eligible_manifest(tmp_path, 40)
    rows = tmp_path / "rows.jsonl"
    write_jsonl(rows, [{"request": f"request{n:02}", "seed": seed, "masking": masking, "status": 200,
                        "reply": reply("" if n in (on_invalid if masking else off_invalid) else f"Done. {PRIVATE}")}
                       for n in range(40) for seed in range(12, 20) for masking in (False, True)])

    result = subprocess.run([sys.executable, SCRIPT, "score", "--manifest", manifest, "--rows", rows],
                            capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == outcome
    assert f"| masking on | 320 | {8 * len(on_invalid)} |" in result.stdout
    assert PRIVATE not in result.stdout + result.stderr


def test_run_and_score_name_the_short_tool_view(tmp_path):
    manifest, _ = eligible_manifest(tmp_path, 40)
    rows = tmp_path / "rows.jsonl"

    with fake_engine() as engine:
        ran = subprocess.run([sys.executable, SCRIPT, "run", "--switch", "short-tool-view", "--manifest", manifest,
                              "--engine", f"http://127.0.0.1:{engine.server_port}", "--rows", rows, "--minutes", "10"],
                             capture_output=True, text=True, timeout=120)
    assert ran.returncode == 0, ran.stderr
    replayed = [json.loads(line) for line in rows.read_text().splitlines()]
    assert [row["short-tool-view"] for row in replayed] == [False, True, True, False] * 160
    for row in replayed:  # The fake engine gives no token counts and has no fixed speed.
        row["reply"] = json.dumps({**json.loads(row["reply"]),
                                   "usage": {"prompt_tokens": 60 if row["short-tool-view"] else 100}})
        row["elapsed_s"] = 0.5 if row["short-tool-view"] else 1.0
    write_jsonl(rows, replayed)

    scored = subprocess.run([sys.executable, SCRIPT, "score", "--switch", "short-tool-view", "--manifest", manifest,
                             "--rows", rows], capture_output=True, text=True, timeout=120)

    assert scored.returncode == 0, scored.stderr
    assert "| short-tool-view off | 320 | 0 |\n| short-tool-view on | 320 | 0 |\n" in scored.stdout
    assert "| short-tool-view off | 32000 | 320.0 |\n| short-tool-view on | 19200 | 160.0 |\n" in scored.stdout
    assert scored.stdout.splitlines()[-1] == "NO HARM"
    assert PRIVATE not in ran.stdout + scored.stdout


def test_time_and_score_name_the_old_regions(tmp_path):
    first = {"elapsed_s": 1.0, "prompt_tokens": 100, "reused_tokens": 0, "slot": 0}
    off = {"elapsed_s": 2.0, "prompt_tokens": 200, "reused_tokens": 90, "slot": 0}
    on = {"elapsed_s": 5.5, "prompt_tokens": 350, "reused_tokens": 40, "slot": 0}
    bodies, times = ordered_bodies(tmp_path), tmp_path / "times.jsonl"
    write_jsonl(times, [{"round": "round", "run": run, "compiled": [False, True], "off": [first, off], "on": [first, on]}
                        for run in ("run1", "run2")])
    manifest, _ = eligible_manifest(tmp_path, 40)
    rows = tmp_path / "rows.jsonl"
    write_jsonl(rows, [{"request": f"request{n:02}", "seed": seed, "session-rank": position, "status": 200, "elapsed_s": 0.5,
                        "reply": reply("Done.")} for n in range(40) for seed in range(12, 20) for position in (False, True)])

    timed = subprocess.run([sys.executable, SCRIPT, "time", "--switch", "session-rank", "--bodies", bodies, "--rows", times,
                            "--engine", "http://127.0.0.1:1", "--minutes", "10"], capture_output=True, text=True, timeout=120)
    scored = subprocess.run([sys.executable, SCRIPT, "score", "--switch", "session-rank", "--manifest", manifest, "--rows", rows],
                            capture_output=True, text=True, timeout=120)

    assert timed.returncode == 0, timed.stderr
    assert "pairs with old regions: 2, from 2 runs\n" in timed.stdout
    assert "| session-rank off | 2.000 | 90 | 6.0 |\n| session-rank on | 5.500 | 40 | 13.0 |\n" in timed.stdout
    assert scored.returncode == 0, scored.stderr
    assert "| session-rank off | 320 | 0 |\n| session-rank on | 320 | 0 |\n" in scored.stdout
    assert "| session-rank off | 32000 | 160.0 |\n| session-rank on | 32000 | 160.0 |\n" in scored.stdout
    assert "compiled" not in timed.stdout + scored.stdout


def test_score_counts_the_repeated_calls_and_the_replies_without_a_call(tmp_path):
    def call(name, arguments):
        return {"id": "call1", "type": "function", "function": {"name": name, "arguments": arguments}}

    entries = []
    for n in range(40):
        messages = [{"role": "user", "content": f"request{n:02}"},
                    {"role": "assistant", "content": "", "tool_calls": [call("read", '{"path":"file1.py"}')]},
                    {"role": "tool", "tool_call_id": "call1", "content": "text"}]
        body = json.dumps({"messages": messages, "tools": TOOLS})
        entries.append({"request": f"request{n:02}", "round": "round", "run": f"run{n:02}", "off": body, "on": body})
    write_jsonl(tmp_path / "manifest.jsonl", entries)

    def call_reply(path):
        message = {"role": "assistant", "content": None, "tool_calls": [call("read", json.dumps({"path": path}))]}
        return json.dumps({"choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 100}})

    # With seed 12, the reply has no call when the switch is off, and it repeats the call of the request when it is on.
    # With each other seed, both replies read another file.
    first_replies = {False: reply("Done."), True: call_reply("file1.py")}
    write_jsonl(tmp_path / "rows.jsonl", [
        {"request": f"request{n:02}", "seed": seed, "plan-element": on, "status": 200, "elapsed_s": 1.0,
         "reply": first_replies[on] if seed == 12 else call_reply("file2.py")}
        for n in range(40) for seed in range(12, 20) for on in (False, True)])

    result = subprocess.run([sys.executable, SCRIPT, "score", "--switch", "plan-element", "--manifest", tmp_path / "manifest.jsonl",
                             "--rows", tmp_path / "rows.jsonl"], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "| plan-element off | 32000 | 320.0 |\n| plan-element on | 32000 | 320.0 |\n" in result.stdout
    assert "| plan-element off | 0 | 40 |\n| plan-element on | 40 | 0 |\n" in result.stdout
    assert result.stdout.splitlines()[-1] == "NO HARM"


@pytest.mark.parametrize("change, reason", [
    (lambda rows: rows[:-1], "a row with no pair"),
    (lambda rows: rows + rows[:1], "a second row for the same request, position and seed"),
    (lambda rows: rows + [{**row, "seed": 20} for row in rows[:2]],
     "a row for a request or a seed that the draw rule does not give"),
])
def test_score_refuses_a_bad_row(tmp_path, change, reason):
    manifest, _ = eligible_manifest(tmp_path, 40)
    rows = tmp_path / "rows.jsonl"
    write_jsonl(rows, change([{"request": f"request{n:02}", "seed": seed, "masking": masking, "status": 200,
                               "reply": reply(f"Done. {PRIVATE}")}
                              for n in range(40) for seed in range(12, 20) for masking in (False, True)]))

    result = subprocess.run([sys.executable, SCRIPT, "score", "--manifest", manifest, "--rows", rows],
                            capture_output=True, text=True, timeout=120)

    assert result.returncode == 2
    assert result.stderr == f"refused: {reason}\n"
    assert result.stdout == ""
