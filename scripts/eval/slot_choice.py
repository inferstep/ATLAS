#!/usr/bin/env python3
"""Measure the engine slot of each call of a client session through atlas-endpoint.

One run starts the atlas-endpoint binary, sends the scenarios and writes one JSON row
for each engine call: the slot, the reused prompt tokens, the engine times and the wall time.
Run it once with a binary that has the agent slot switch on and once with the switch off.
The report docs/reports/4.0/agent-slot-choice.md gives the rule that reads the rows of S1 to S4,
and docs/reports/4.0/agent-slot-two-sessions.md the rule that reads the rows of S5 and S6.
docs/reports/4.0/agent-slot-long-prompts.md gives the rule for S5 and S6 with --own-chars.
docs/reports/4.0/session-slots.md gives the rule for the session slot switch, with S7 and S8.

A recorder stands between the endpoint and the engine and copies each reply. The slot of a
call is not in the reply, so the script reads it from the engine log, by the prompt time.
All prompt text comes from tracked files of this repository.
"""

import argparse
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

REPO = Path(__file__).resolve().parents[2]
PROFILES = REPO / "services/proxy/profiles/clients"
SESSION_HEADER = json.loads((PROFILES / "opencode.json").read_text(encoding="utf-8"))["session_header"]
TITLE_PROMPT = (PROFILES / "opencode-title.txt").read_text(encoding="utf-8")
# About 4,000 tokens of system prompt, the same for each session, as one client sends it.
SYSTEM_TEXT = (REPO / ".github/CONTRIBUTING.md").read_text(encoding="utf-8")[:16000]
# Each tool result is about 1,000 tokens. Each session reads its own part of these files.
RESULT_TEXT = "".join((REPO / path).read_text(encoding="utf-8")
                      for path in ("docs/guides/TROUBLESHOOTING.md", "docs/guides/OPERATIONS.md"))
RESULT_CHARS = 4000
SESSION_OFFSETS = {"A": 0, "B": 5 * RESULT_CHARS, "C": 10 * RESULT_CHARS}
# A session reads at most two results. A shorter text gives session C empty tool results.
assert len(RESULT_TEXT) >= SESSION_OFFSETS["C"] + 2 * RESULT_CHARS, "the tool result text is too short"
# --own-chars takes the first characters of these texts. The sessions then have long prompts that differ.
OWN_TEXT = {"A": (REPO / "docs/guides/CONFIGURATION.md").read_text(encoding="utf-8"),
            "B": (REPO / "docs/guides/SETUP.md").read_text(encoding="utf-8")
                 + (REPO / "docs/guides/OPERATIONS.md").read_text(encoding="utf-8"),
            "C": RESULT_TEXT + (REPO / "docs/guides/SUPPORT_MATRIX.md").read_text(encoding="utf-8")}
SUMMARY_TEXT = (REPO / "README.md").read_text(encoding="utf-8")[:2000]
READ_TOOL = {"type": "function", "function": {
    "name": "read", "description": "Read one file of the project.",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}
TITLE_DELAY_S = 1.0  # The client asks for the title while the first agent turn runs.
SECOND_SESSION_DELAY_S = 1.0  # In S7, session B starts while the first agent turn of session A runs.
# One line of the engine log for each call: the slot, the prompt time and the prompt tokens.
LOG_TIMING = re.compile(r"print_timing: id +(\d+) \| task \d+ \|\s+prompt eval time = +([0-9.]+) ms / +(\d+) tokens")


def first_user_text(session, compacted):
    task = f"Task {session}: read the parts of the guide and name the three most common problems."
    if not compacted:
        return task
    # The client replaces the start of a compacted session with a checkpoint row.
    return f"<conversation-checkpoint>\n<summary>\n{task}\n{SUMMARY_TEXT}\n</summary>\n</conversation-checkpoint>"


def agent_request(run_id, session, results, compacted=False, own_chars=0):
    """An agent turn that follows `results` tool results. The run id makes the prompt new for the engine.
    With `own_chars`, the first user message also has that many characters of the session's own text."""
    user_text = first_user_text(session, compacted)
    if own_chars:
        user_text += "\n" + OWN_TEXT[session][:own_chars]
    messages = [{"role": "system", "content": f"Run {run_id}.\n{SYSTEM_TEXT}"},
                {"role": "user", "content": user_text}]
    for part in range(results):
        start = SESSION_OFFSETS[session] + part * RESULT_CHARS
        call = {"id": f"call_{part}", "type": "function",
                "function": {"name": "read", "arguments": json.dumps({"path": f"guide-part-{part}.md"})}}
        messages.append({"role": "assistant", "content": "", "tool_calls": [call]})
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": RESULT_TEXT[start:start + RESULT_CHARS]})
    # The fields and the output limit of the recorded client request tests/conformance/opencode/2.5.1-read-result.json.
    # The limit also stops a reply that repeats until the slot is full.
    return {"model": "default", "messages": messages, "tools": [READ_TOOL], "stream": True,
            "stream_options": {"include_usage": True}, "max_completion_tokens": 1024}


def title_request(session):
    messages = [{"role": "system", "content": TITLE_PROMPT}, {"role": "user", "content": first_user_text(session, False)}]
    return {"model": "default", "messages": messages, "stream": True, "stream_options": {"include_usage": True}}


def last_timings(reply):
    """The timings object of a complete engine reply, or of the last frame of a stream that has one."""
    timings = {}
    for line in reply.decode("utf-8", "replace").splitlines():
        line = line[len("data: "):] if line.startswith("data: ") else line
        if '"timings"' in line:
            timings = json.loads(line)["timings"]
    return timings


CHAT_PATH = "/v1/chat/completions"
# The engine paths that the endpoint uses. The recorder sends a request only to one of these constants.
ENGINE_PATHS = {path: path for path in ("/health", "/props", "/v1/models", "/tokenize", "/apply-template", CHAT_PATH)}


class Recorder(BaseHTTPRequestHandler):
    """Sends each request of the endpoint to the engine and keeps one row for each chat call."""

    def do_GET(self):
        self.pass_on(None)

    def do_POST(self):
        self.pass_on(self.rfile.read(int(self.headers.get("Content-Length", 0))))

    def pass_on(self, body):
        path = ENGINE_PATHS.get(self.path)
        if path is None:
            self.send_error(404)
            return
        headers = {name: self.headers[name] for name in ("Authorization", "Content-Type") if self.headers[name]}
        started = time.monotonic()
        reply = b""
        with urlopen(Request(self.server.engine + path, data=body, headers=headers), timeout=600) as response:
            self.send_response(response.status)
            self.send_header("Content-Type", response.headers.get("Content-Type", "application/json"))
            self.end_headers()  # HTTP/1.0: the reply ends when the connection closes, so a stream passes as it comes.
            while chunk := response.read1(65536):
                reply += chunk
                self.wfile.write(chunk)
                self.wfile.flush()
        if path == CHAT_PATH:
            self.server.rows.append(self.row(json.loads(body), last_timings(reply), started, time.monotonic()))

    def row(self, request, timings, started, ended):
        first_user = request["messages"][1]["content"]
        return {
            "scenario": self.server.scenario,
            "call": "agent" if request.get("tools") else "title",
            "session": re.search(r"Task (\w+):", first_user).group(1),
            "messages": len(request["messages"]),
            "requested_slot": request.get("id_slot"),
            "start_s": round(started - self.server.scenario_started, 3),
            "end_s": round(ended - self.server.scenario_started, 3),
            "wall_ms": round((ended - started) * 1000, 1),
            "cache_n": timings["cache_n"], "prompt_n": timings["prompt_n"], "prompt_ms": timings["prompt_ms"],
            "predicted_n": timings["predicted_n"], "predicted_ms": timings["predicted_ms"],
        }

    def log_message(self, *args):
        """Keep the output free of request lines."""


class Client:
    """Sends the requests of a coding client to the endpoint."""

    def __init__(self, endpoint_url, key, slots, own_chars):
        self.endpoint_url, self.key, self.slots, self.own_chars = endpoint_url, key, slots, own_chars
        self.run_id = ""

    def send(self, session, body):
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                   SESSION_HEADER: f"{self.run_id}-{session}"}
        request = Request(self.endpoint_url + CHAT_PATH, data=json.dumps(body).encode(), headers=headers)
        with urlopen(request, timeout=600) as response:
            response.read()

    def turn(self, session, results, compacted=False, with_title=False):
        agent = threading.Thread(target=self.send, args=(session, agent_request(self.run_id, session, results, compacted)))
        agent.start()
        if with_title:
            time.sleep(TITLE_DELAY_S)
            self.send(session, title_request(session))
        agent.join()


def one_session(client):
    client.turn("A", 0, with_title=True)
    client.turn("A", 1)
    client.turn("A", 2)


def second_session(client):
    one_session(client)
    client.turn("B", 0, with_title=True)
    client.turn("B", 1)
    client.turn("B", 2)


def compacted_session(client):
    client.turn("A", 0, with_title=True)
    client.turn("A", 1)
    client.turn("A", 1, compacted=True)
    client.turn("A", 2, compacted=True)


def alternating_sessions(client):
    for results in range(3):
        client.turn("A", results)
        client.turn("B", results)


def three_agent_turns(client, session, named_slot=None):
    """Three agent turns in sequence, with no title. A named slot goes into id_slot of each request."""
    for results in range(3):
        body = agent_request(client.run_id, session, results, own_chars=client.own_chars)
        if named_slot is not None:
            body["id_slot"] = named_slot
        client.send(session, body)


def same_time_sessions(client, slot_a=None, slot_b=None):
    """Sessions A and B start at the same time, each in its own thread."""
    with ThreadPoolExecutor(2) as pool:
        turns = [pool.submit(three_agent_turns, client, "A", slot_a), pool.submit(three_agent_turns, client, "B", slot_b)]
        for done in turns:
            done.result()  # Stop the run when a session failed.


def same_time_own_slots(client):
    same_time_sessions(client, slot_a=0, slot_b=client.slots - 1)


def title_beside_two_sessions(client):
    """Session A starts. Session B starts one second later, and the title request of B follows one second after that."""
    with ThreadPoolExecutor(2) as pool:
        turns = [pool.submit(three_agent_turns, client, "A")]
        time.sleep(SECOND_SESSION_DELAY_S)
        turns.append(pool.submit(three_agent_turns, client, "B"))
        time.sleep(TITLE_DELAY_S)
        client.send("B", title_request("B"))
        for done in turns:
            done.result()  # Stop the run when a session failed.


def three_same_time_sessions(client):
    with ThreadPoolExecutor(3) as pool:
        turns = [pool.submit(three_agent_turns, client, session) for session in "ABC"]
        for done in turns:
            done.result()  # Stop the run when a session failed.


SCENARIOS = {"S1": one_session, "S2": second_session, "S3": compacted_session, "S4": alternating_sessions,
             "S5": same_time_sessions, "S6": same_time_own_slots,
             "S7": title_beside_two_sessions, "S8": three_same_time_sessions}


def erase_slots(engine, slots=2):
    """Erase the prompt cache of each slot. The engine permits this only with --slot-save-path.
    first_turn_length.py uses the default of two slots."""
    for slot in range(slots):
        urlopen(Request(f"{engine}/slots/{slot}?action=erase", data=b""), timeout=60).close()


def start_endpoint(binary, engine_url, slots, folder):
    """Start atlas-endpoint for an engine with `slots` slots. Return the process, its URL and the client key."""
    key = secrets.token_urlsafe(24)
    (folder / "endpoint-key").write_text(key, encoding="utf-8")
    with ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as probe:
        port = probe.server_address[1]  # A free port. The probe closes before the endpoint takes it.
    env = dict(os.environ, HOME=str(folder), ATLAS_INFERENCE_URL=engine_url, ATLAS_PARALLEL_SLOTS=str(slots),
               ATLAS_ENDPOINT_KEY_FILE=str(folder / "endpoint-key"), ATLAS_SERVICE_TOKEN_FILE=str(folder / "no-token"),
               ATLAS_PROXY_HOST="127.0.0.1", ATLAS_PROXY_PORT=str(port))
    with (folder / "endpoint.log").open("w") as log:
        process = subprocess.Popen([binary], env=env, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            with urlopen(url + "/health", timeout=1):
                return process, url, key
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise RuntimeError("atlas-endpoint did not answer /health in 10 seconds")


def add_slots(rows, log_text):
    """Add the slot from the engine log to each row. The prompt time and the prompt tokens name the call."""
    slots = {}
    for slot, prompt_ms, prompt_n in LOG_TIMING.findall(log_text):
        slots.setdefault((int(prompt_n), prompt_ms), set()).add(int(slot))
    for row in rows:
        found = slots.get((row["prompt_n"], f"{row['prompt_ms']:.2f}"), set())
        if len(found) != 1:
            raise ValueError(f"the engine log names {len(found)} slots for the call {row}")
        row["slot"] = next(iter(found))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--endpoint-binary", required=True)
    parser.add_argument("--engine", required=True, help="URL of the engine, with no key")
    parser.add_argument("--slots", type=int, default=2, help="slot count of the engine")
    parser.add_argument("--engine-log", required=True, type=Path, help="file that follows the log of the engine")
    parser.add_argument("--out", required=True, type=Path, help="JSON Lines file for the rows")
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=list(SCENARIOS),
                        help="scenarios to run, in this order (default: all)")
    parser.add_argument("--own-chars", type=int, default=0,
                        help="characters of its own text in the first user message of each session, in S5 to S8 only")
    args = parser.parse_args()
    longest = min(len(text) for text in OWN_TEXT.values())
    if not 0 <= args.own_chars <= longest:
        parser.error(f"--own-chars must be between 0 and {longest}, the length of the shortest text")

    recorder = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    recorder.engine, recorder.rows = args.engine.rstrip("/"), []
    threading.Thread(target=recorder.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as folder:
        endpoint, endpoint_url, key = start_endpoint(
            args.endpoint_binary, f"http://127.0.0.1:{recorder.server_address[1]}", args.slots, Path(folder))
        try:
            client = Client(endpoint_url, key, args.slots, args.own_chars)
            totals = []
            for name in args.scenarios:
                erase_slots(recorder.engine, args.slots)
                client.run_id = secrets.token_hex(4)
                recorder.scenario, recorder.scenario_started = name, time.monotonic()
                SCENARIOS[name](client)
                wall_ms = round((time.monotonic() - recorder.scenario_started) * 1000, 1)
                totals.append({"scenario": name, "call": "total", "wall_ms": wall_ms})
        finally:
            endpoint.terminate()
            endpoint.wait()
    time.sleep(1)  # The file of the engine log can be behind the engine.
    add_slots(recorder.rows, args.engine_log.read_text(encoding="utf-8", errors="replace"))
    with args.out.open("w", encoding="utf-8") as out:
        for row in recorder.rows + totals:
            out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
