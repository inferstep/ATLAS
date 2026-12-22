"""The masking replay of docs/reports/4.0/product-masking-replay.md, with synthetic records and a fake engine."""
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
                                    "finish_reason": "stop"}]})


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


class FakeEngine(BaseHTTPRequestHandler):
    """A prompt with "long task" has 20,000 tokens, other prompts 100. A chat gets a short final reply."""

    def log_message(self, format, *args):
        pass

    def answer(self, value):
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer({"total_slots": 1})  # /props

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        self.server.calls.append((self.path, body))
        if self.path == "/apply-template":
            self.answer({"prompt": json.dumps(body["messages"])})
        elif self.path == "/tokenize":
            self.answer({"tokens": [1] * (20000 if "long task" in body["content"] else 100)})
        elif self.path == "/v1/chat/completions":
            self.answer(json.loads(reply("Done.")))
        else:
            self.answer({})  # /slots/0?action=erase


@contextmanager
def fake_engine():
    server = HTTPServer(("127.0.0.1", 0), FakeEngine)
    server.calls = []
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
