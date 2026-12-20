"""Measure what one reply costs on one card when the endpoint makes several model calls for it.

  multi_call_cost.py memory  --engine URL --folder FOLDER
  multi_call_cost.py speed   --engine URL --folder FOLDER
  multi_call_cost.py shared  --engine URL --folder FOLDER --engine-log LOG
  multi_call_cost.py fields  --engine URL --folder FOLDER
  multi_call_cost.py latency --engine URL --folder FOLDER --records RECORDS
  multi_call_cost.py silence --folder FOLDER
  multi_call_cost.py tables DATA
  multi_call_cost.py --self-check

docs/reports/4.0/multi-call-cost.md gives the method. Each measuring command adds rows of numbers to
FOLDER/rows and the reply texts to FOLDER/private. It prints counts only. `tables` prints the speed and
latency tables from a folder of rows. No output is graded. The prompt text of memory, speed, shared and
fields comes from tracked files of this repository. RECORDS is the private folder of the second-change
test: `latency` reads its manifest and its stored replies.
"""
from __future__ import annotations  # the development server runs Python 3.9

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import re
import secrets
import select
import socket
import socketserver
from statistics import median
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from phase0 import clear_engine, client_argv, message_argv, write_client_config

SEEDS = (1318001, 1318002, 1318003)
CLIENT_IMAGE = "phase0-client:2.2.7-ripgrep"
REASONING, VISIBLE = "reasoning", "visible"  # the two kinds of reply text; visible is text or a tool call
TIMINGS = ("cache_n", "prompt_n", "prompt_ms", "predicted_n", "predicted_ms")  # the engine times of one call

# Prompt text from tracked files. One token is about 3.5 to 4 characters, and each row gives the measured count.
GUIDES = "".join((ROOT / path).read_text(encoding="utf-8") for path in (
    ".github/CONTRIBUTING.md", "docs/guides/CONFIGURATION.md", "docs/guides/SETUP.md", "docs/guides/TROUBLESHOOTING.md"))
SPEED_CHARS = 16000    # about 4,000 tokens
SHARED_CHARS = 36000   # 8,000 tokens or more
MEMORY_CHARS = 70000   # 16,000 tokens or more, below the 32,768 tokens of a slot
COPY_TASK = "Write the text of the guide above again, word for word, from its first line. Do not stop before its end."
QUESTION_TASK = "Which three rules of the guide above cost a new contributor the most time? Give a reason for each."
ADDED_TEXT = "\nBefore you answer, name the title of the guide."
READ_TOOL = {"type": "function", "function": {
    "name": "read", "description": "Read one file of the project.",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}

# Stand-in instructions. They give the size of a call only. A later stage fixes its own wording.
CRITIC_TEXT = ("Stop the task for one reply. Below is one candidate for your next reply. Find its faults."
               " Write your criticism as text and call no tool.")
SYNTHESIS_TEXT = "Below are two candidates for your next reply. Write one better next reply from them."

FIELD_CASES = (  # (scenario, the fields that the request adds to the control)
    ("control", {}),
    ("reasoning, effort low", {"reasoning": {"effort": "low"}}),
    ("reasoning, effort high", {"reasoning": {"effort": "high"}}),
    ("reasoning_effort none", {"reasoning_effort": "none"}),
    ("reasoning_effort low", {"reasoning_effort": "low"}),
    ("reasoning_effort high", {"reasoning_effort": "high"}),
    ("reasoning_budget_tokens 0", {"reasoning_budget_tokens": 0}),
    ("reasoning_budget_tokens 256", {"reasoning_budget_tokens": 256}),
    ("reasoning_budget_tokens 1024", {"reasoning_budget_tokens": 1024}),
)

# One call in the engine log: the slot, the prompt tokens that it read and the tokens that it generated.
LOG_CALL = re.compile(r"print_timing: id +(\d+) \| task \d+ \| prompt eval time = +[0-9.]+ ms / +(\d+) tokens"
                      r".*\n.*\| +eval time = +[0-9.]+ ms / +(\d+) tokens")
LOG_COUNTS = {"restored_checkpoint": "restored context checkpoint", "full_reprocess": "forcing full prompt re-processing"}

SILENT_MINUTES = (1, 3, 5)
KEEPALIVE_S = 15  # the endpoint writes its status line after each 15 s without engine output
COMMENT_LINE = "comment line"
SILENCE_FORMS = ("no bytes", COMMENT_LINE, "status line as reasoning")


# --- One call -----------------------------------------------------------------


def get_json(url):
    with urlopen(url, timeout=60) as reply:
        return json.load(reply)


def slot_count(engine):
    """The count of slots of the engine, 1 to 8. The returned number comes from this loop and not from the reply,
    so a wrong reply of the engine cannot set the length of a later loop."""
    reported = get_json(f"{engine}/props")["total_slots"]
    for count in range(1, 9):
        if count == reported:
            return count
    raise SystemExit(f"the engine reports {reported!r} slots; this script accepts 1 to 8")


def chat_body(run_id, chars, task, **fields):
    """A chat request with a guide text of `chars` characters. The run id makes the prompt new for the engine."""
    messages = [{"role": "system", "content": f"Run {run_id}.\n{GUIDES[:chars]}"}, {"role": "user", "content": task}]
    return {"model": "default", "messages": messages, "stream": True, "stream_options": {"include_usage": True}, **fields}


def part_texts(part):
    """(choice number, kind, text) of each text in one JSON part of a reply."""
    for choice in part.get("choices") or []:
        message = choice.get("delta") or choice.get("message") or {}
        number = choice.get("index", 0)
        if message.get("reasoning_content"):
            yield number, REASONING, message["reasoning_content"]
        if message.get("content"):
            yield number, VISIBLE, message["content"]
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            yield number, VISIBLE, (function.get("name") or "") + (function.get("arguments") or "")


def read_lines(lines, start):
    """Read the lines of a reply as they arrive: a stream of `data:` lines, or one JSON object.
    Give the numbers of the call and its texts, {choice number: {kind: text}}. The seconds count from `start`."""
    numbers = {"first_reasoning_s": None, "first_visible_s": None}
    texts = defaultdict(lambda: {REASONING: "", VISIBLE: ""})
    for line in lines:
        line = line.decode(errors="replace").strip()
        try:
            part = json.loads(line[5:] if line.startswith("data:") else line)
        except ValueError:  # a blank line, a comment line or "[DONE]"
            continue
        now = round(time.monotonic() - start, 3)
        for choice, kind, text in part_texts(part):
            if numbers[f"first_{kind}_s"] is None:
                numbers[f"first_{kind}_s"] = now
            texts[choice][kind] += text
        if part.get("timings"):
            numbers.update({name: part["timings"].get(name) for name in TIMINGS})
    numbers["choices"] = len(texts)
    return numbers, [texts[choice] for choice in sorted(texts)]


def send(engine, body, start=None):
    """One chat call. Give (numbers, texts of each choice). An error reply gives its status and its error type."""
    start = start or time.monotonic()
    request = Request(f"{engine}/v1/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=1800) as reply:
            numbers, texts = read_lines(reply if body.get("stream") else [reply.read()], start)
            numbers["status"] = reply.status
    except HTTPError as error:
        text = error.read().decode(errors="replace")
        numbers, texts = {"status": error.code, "error_type": error_type(text), "choices": 0}, [{"error": text}]
    numbers.update(slot=body.get("id_slot"), end_s=round(time.monotonic() - start, 3))
    return numbers, texts


def error_type(text):
    """The class of an engine error: the field `type` of its JSON body."""
    try:
        return json.loads(text)["error"]["type"]
    except (ValueError, KeyError, TypeError):
        return "not JSON"


def send_together(engine, bodies):
    """Send these bodies at the same time. Give the result of each, in their order. The seconds count from one start."""
    start = time.monotonic()
    with ThreadPoolExecutor(len(bodies)) as pool:
        return list(pool.map(lambda body: send(engine, body, start), bodies))


def reasoning_tokens(engine, texts):
    """The tokens of the reasoning text of the first choice, counted by the engine."""
    reasoning = texts[0].get(REASONING) if texts else ""
    if not reasoning:
        return 0
    request = Request(f"{engine}/tokenize", data=json.dumps({"content": reasoning, "add_special": False}).encode(),
                      headers={"Content-Type": "application/json"})
    return len(get_json(request)["tokens"])


def save(folder, engine, command, row, results):
    """Add one row of numbers to FOLDER/rows and the texts of its calls to FOLDER/private."""
    slots = slot_count(engine)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    calls = [dict(numbers, reasoning_tokens=reasoning_tokens(engine, texts)) for numbers, texts in results]
    for name, content in (("rows", calls), ("private", [texts for _, texts in results])):
        (folder / name).mkdir(parents=True, exist_ok=True)
        with (folder / name / f"{command}-{slots}.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps({"saved_utc": started, **row, "calls": content}, ensure_ascii=False) + "\n")


def whole_text(texts):
    return texts[REASONING] + "\n" + texts[VISIBLE]


# --- memory -------------------------------------------------------------------


def card_memory():
    """The used memory of the card in MiB."""
    shown = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, check=True).stdout
    return int(shown.split()[0])


def memory(engine, folder):
    """The card memory after the engine start, and after each slot got a prompt of 16,000 tokens or more.
    Run this command first after an engine start."""
    slots = slot_count(engine)
    save(folder, engine, "memory", {"scenario": "after the engine start", "used_mib": card_memory()}, [])
    for slot in range(slots):
        body = chat_body(secrets.token_hex(4), MEMORY_CHARS, QUESTION_TASK, max_completion_tokens=1, id_slot=slot)
        result = send(engine, body)
        save(folder, engine, "memory", {"scenario": "after a prompt in the slot", "used_mib": card_memory()}, [result])
    print(f"memory rows: {slots + 1}")


# --- speed --------------------------------------------------------------------


def speed(engine, folder):
    """1 to N streams at the same time on the slots 0 to N-1, three runs. Each stream generates 1,024 tokens."""
    slots = slot_count(engine)
    for run in (1, 2, 3):
        for streams in range(1, slots + 1):
            clear_engine(engine, "")
            run_id = secrets.token_hex(4)
            bodies = [chat_body(f"{run_id}-{slot}", SPEED_CHARS, COPY_TASK, max_completion_tokens=1024, id_slot=slot)
                      for slot in range(streams)]
            save(folder, engine, "speed", {"scenario": f"{streams} streams", "run": run}, send_together(engine, bodies))
    print(f"speed rows: {3 * slots}")


# --- shared -------------------------------------------------------------------


def log_facts(log, offset):
    """What the engine log got after `offset`: the calls [slot, prompt tokens read, generated tokens], and the
    counts of the checkpoint lines."""
    time.sleep(2)  # shortcut: a fixed wait for the log lines of the last call, lengthen it when a row has no calls
    with log.open(encoding="utf-8", errors="replace") as file:
        file.seek(offset)
        text = file.read()
    calls = [[int(value) for value in found] for found in LOG_CALL.findall(text)]
    return {"log_calls": calls, **{name: text.count(line) for name, line in LOG_COUNTS.items()}}


def shared(engine, folder, log):
    """Several completions of one request (`n_cmpl`), beside the same count of separate calls. Then the reuse of
    a stored prompt by a request with added text."""
    slots = slot_count(engine)
    base = chat_body(secrets.token_hex(4), SHARED_CHARS, QUESTION_TASK, tools=[READ_TOOL], temperature=0,
                     seed=SEEDS[0], max_completion_tokens=256)
    single = []  # the text of the single call: each other reply at temperature 0 is compared with it

    def measure(scenario, bodies):
        clear_engine(engine, "")
        offset = log.stat().st_size
        results = send_together(engine, bodies)
        replies = [whole_text(texts) for _, choices in results for texts in choices if "error" not in texts]
        single.extend(replies[:1 - len(single)])
        row = {"scenario": scenario, "stream": bodies[0]["stream"], "equal_to_single": [reply == single[0] for reply in replies],
               "different_replies": len(set(replies)), **log_facts(log, offset)}
        save(folder, engine, "shared", row, results)

    for count in range(1, slots + 1):
        measure(f"{count} separate calls", [dict(base, id_slot=slot) for slot in range(count)])
    for count in range(2, slots + 1):
        measure(f"n_cmpl {count}", [dict(base, n_cmpl=count)])
        measure(f"n_cmpl {count}", [dict(base, n_cmpl=count, stream=False)])
    measure("n 2", [dict(base, n=2, stream=False)])
    measure("n_cmpl 2, temperature 0.8, one seed", [dict(base, n_cmpl=2, temperature=0.8)])
    no_seed = {name: value for name, value in base.items() if name != "seed"}
    measure("n_cmpl 2, temperature 0.8, no seed", [dict(no_seed, n_cmpl=2, temperature=0.8)])

    for run in (1, 2):
        for case, erase, slot_b in (("same slot", False, 0), ("other slot", False, 1), ("same slot after an erase", True, 0)):
            clear_engine(engine, "")
            first = chat_body(secrets.token_hex(4), SHARED_CHARS, COPY_TASK, tools=[READ_TOOL], max_completion_tokens=1024)
            result_a = send(engine, dict(first, id_slot=0))
            if erase:
                clear_engine(engine, "")
            messages = [first["messages"][0], {"role": "user", "content": COPY_TASK + ADDED_TEXT}]
            offset = log.stat().st_size
            result_b = send(engine, dict(first, messages=messages, id_slot=slot_b, max_completion_tokens=64))
            row = {"scenario": f"reuse, {case}", "run": run, **log_facts(log, offset)}
            save(folder, engine, "shared", row, [result_a, result_b])  # the calls of the row are A and B
    print("shared rows saved")


# --- fields -------------------------------------------------------------------


def find_key(value, name):
    """The first value of the key `name` in a JSON value, at any depth, or None."""
    if isinstance(value, dict):
        if name in value:
            return value[name]
        value = list(value.values())
    for item in value if isinstance(value, list) else []:
        found = find_key(item, name)
        if found is not None:
            return found
    return None


def watch_temperatures(engine, stop, seen):
    """While the calls run, read `GET /slots` and keep the temperature of each slot that works."""
    while not stop.wait(0.2):
        for slot in get_json(f"{engine}/slots"):
            if slot.get("is_processing"):
                seen[slot["id"]].add(find_key(slot, "temperature"))


def fields(engine, folder):
    """What the engine does with each reasoning field, and with two temperatures at the same time."""
    base = chat_body(secrets.token_hex(4), SPEED_CHARS, QUESTION_TASK, temperature=0, seed=SEEDS[0],
                     max_completion_tokens=2048, id_slot=0)
    for scenario, added in FIELD_CASES:
        clear_engine(engine, "")
        result = send(engine, {**base, **added})
        if scenario == "control":
            control = whole_text(result[1][0])
        save(folder, engine, "fields", {"scenario": scenario}, [result])

    clear_engine(engine, "")
    stop, seen = threading.Event(), defaultdict(set)
    watcher = threading.Thread(target=watch_temperatures, args=(engine, stop, seen))
    watcher.start()
    results = send_together(engine, [dict(base, id_slot=0, temperature=0), dict(base, id_slot=1, temperature=1.5)])
    stop.set()
    watcher.join()
    row = {"scenario": "temperature 0 on slot 0 and 1.5 on slot 1",
           "slot_temperatures": {str(slot): sorted(values) for slot, values in sorted(seen.items())},
           "equal_to_single": [whole_text(results[0][1][0]) == control],
           "different_replies": len({whole_text(texts[0]) for _, texts in results})}
    save(folder, engine, "fields", row, results)

    props = get_json(f"{engine}/props")
    row = {"scenario": "props", **{name: find_key(props, name) for name in ("reasoning_effort_levels", "reasoning_effort_rejected")}}
    save(folder, engine, "fields", row, [])
    print(f"fields rows: {len(FIELD_CASES) + 2}")


# --- latency ------------------------------------------------------------------


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def candidate_text(raw_reply):
    """The visible part of a stored reply: its text and its tool calls."""
    _, texts = read_lines(raw_reply.encode().splitlines(), time.monotonic())
    return texts[0][VISIBLE] if texts else ""


def selected_requests(records):
    """{kind of task: [(request body, two stored candidates)]}: in the order of the request hash, the first 4
    requests of each kind that have 2 stored candidate replies with status 200. An equal request counts one time."""
    stored = defaultdict(dict)  # request hash -> seed -> the last reply with status 200
    for row in read_jsonl(records / "replies.jsonl"):
        if row["status"] == 200:
            stored[row["request"]][row["seed"]] = row["reply"]
    chosen, seen = defaultdict(list), set()
    for entry in sorted(read_jsonl(records / "manifest.jsonl"), key=lambda entry: entry["request"]):
        replies = [stored[entry["request"]][seed] for seed in sorted(stored[entry["request"]])][:2]
        if entry["request"] not in seen and len(replies) == 2 and len(chosen[entry["kind"]]) < 4:
            seen.add(entry["request"])
            chosen[entry["kind"]].append((entry["body"], [candidate_text(reply) for reply in replies]))
    return chosen


def with_candidates(body, instruction, candidates):
    """The request, and one more user message with the instruction and the candidates."""
    text = instruction + "".join(f"\n\nCandidate {number}:\n{candidate}" for number, candidate in enumerate(candidates, 1))
    return dict(body, messages=body["messages"] + [{"role": "user", "content": text}])


def latency(engine, folder, records):
    """The six call groups of each selected request. The call on slot 0 has the first seed, the call on slot 1
    the second seed, and a synthesis call the third seed."""
    chosen = selected_requests(records)
    for kind, requests in sorted(chosen.items()):
        for number, (stored_body, candidates) in enumerate(requests):
            body = dict(stored_body, max_completion_tokens=4096)
            on_slot = [{"id_slot": 0, "seed": SEEDS[0]}, {"id_slot": 1, "seed": SEEDS[1]}]
            critic = [dict(with_candidates(body, CRITIC_TEXT, [candidate]), **on_slot[slot])
                      for slot, candidate in enumerate(candidates)]
            synthesis = dict(with_candidates(body, SYNTHESIS_TEXT, candidates), id_slot=0, seed=SEEDS[2])
            groups = (  # (group, erase all slots before it, the calls at the same time)
                ("a1", True, [dict(body, **on_slot[0])]),
                ("a2", True, [dict(body, temperature=0.3, **on_slot[0]), dict(body, temperature=0.6, **on_slot[1])]),
                ("b2", False, critic),
                ("c2", False, [synthesis]),
                ("b1", True, critic[:1]),
                ("c1", True, [synthesis]),
            )
            for group, erase, bodies in groups:
                if erase:
                    clear_engine(engine, "")
                save(folder, engine, "latency", {"scenario": group, "kind": kind, "request": number},
                     send_together(engine, bodies))
    print("latency requests: " + ", ".join(f"{kind}: {len(requests)}" for kind, requests in sorted(chosen.items())))


# --- silence ------------------------------------------------------------------


def chunk(delta, finish=None):
    part = {"object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    return f"data: {json.dumps(part)}\n\n".encode()


SHORT_REPLY = chunk({"role": "assistant", "content": "Done."}) + chunk({}, "stop") + b"data: [DONE]\n\n"


def keepalive(form, waited_s):
    """What the stub sends after each 15 s of silence, in each form."""
    if form == COMMENT_LINE:
        return b": keepalive\n\n"
    if form == "status line as reasoning":
        return chunk({"reasoning_content": f"\nATLAS: waiting for engine, {waited_s} s\n"})
    return b""


class StubServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """A model server on a Unix socket. The client container has no network and reaches only this socket."""
    daemon_threads = True

    def __init__(self, path, form, silent_s, keepalive_s=KEEPALIVE_S):
        self.form, self.silent_s, self.keepalive_s = form, silent_s, keepalive_s
        self.started, self.requests = time.monotonic(), []  # one record for each request
        super().__init__(path, SilentStub)


class SilentStub(BaseHTTPRequestHandler):
    """The first request with tools gets the headers, then the silence, then a short text reply.
    Each other request, for example the title request, gets the short reply at once."""

    def log_message(self, format, *args):
        pass  # no request log: the rows hold all that the report needs

    def seconds(self):
        return round(time.monotonic() - self.server.started, 1)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        record = {"arrived_s": self.seconds(), "tools": bool(body.get("tools")), "reply_sent": False, "closed_s": None}
        silent = record["tools"] and not any(earlier["tools"] for earlier in self.server.requests)
        self.server.requests.append(record)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.flush()
            if silent:
                self.stay_silent()
            self.wfile.write(SHORT_REPLY)
            self.wfile.flush()
            record["reply_sent"] = True
        except OSError:  # the client closed the connection
            record["closed_s"] = self.seconds()

    def stay_silent(self):
        """Wait for the silent time and send the keepalive of the form. Raise when the client closes the connection."""
        start = time.monotonic()
        next_keepalive = self.server.keepalive_s
        while time.monotonic() - start < self.server.silent_s:
            readable, _, _ = select.select([self.connection], [], [], 0.1)
            if readable and not self.connection.recv(1, socket.MSG_PEEK):
                raise ConnectionError
            if time.monotonic() - start >= next_keepalive:
                self.wfile.write(keepalive(self.server.form, round(next_keepalive)))
                self.wfile.flush()
                next_keepalive += self.server.keepalive_s


def silent_run(folder, form, minutes):
    """One client run against a stub. Give the row of numbers."""
    container = f"gf1318-silence-{SILENCE_FORMS.index(form)}-{minutes}"
    with tempfile.TemporaryDirectory(prefix="gf1318-silence-") as tmp:
        tmp = Path(tmp)
        (tmp / "relay").mkdir()
        (tmp / "workspace").mkdir()
        write_client_config(tmp / "config", argparse.Namespace(model="default", context_tokens=32768, output_tokens=4096))
        server = StubServer(str(tmp / "relay" / "sock"), form, minutes * 60)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        subprocess.run(client_argv(container, tmp / "workspace", tmp, CLIENT_IMAGE), check=True, capture_output=True)
        try:
            server.started = time.monotonic()
            client = subprocess.run(message_argv(container, "Answer with the word done.", first=True),
                                    capture_output=True, text=True, errors="replace", timeout=minutes * 60 + 600)
            exit_status, exit_s, shown = client.returncode, round(time.monotonic() - server.started, 1), client.stderr
        except subprocess.TimeoutExpired:
            exit_status, exit_s, shown = None, None, "the client did not end 10 minutes after the silence"
        finally:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
            server.shutdown()
        work = [record for record in server.requests if record["tools"]]
    (folder / "private").mkdir(parents=True, exist_ok=True)
    (folder / "private" / f"{container}.txt").write_text(shown, encoding="utf-8")
    return {"scenario": form, "silent_minutes": minutes, "requests": len(server.requests),
            "waited_to_the_end": bool(work) and work[0]["reply_sent"], "closed_s": work[0]["closed_s"] if work else None,
            "new_requests": [record["arrived_s"] for record in work[1:]], "exit_status": exit_status, "exit_s": exit_s}


def silence(folder):
    """Nine client runs at the same time: three forms of silence, for 1, 3 and 5 minutes. No engine."""
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cases = [(form, minutes) for form in SILENCE_FORMS for minutes in SILENT_MINUTES]
    with ThreadPoolExecutor(len(cases)) as pool:
        rows = list(pool.map(lambda case: silent_run(folder, *case), cases))
    (folder / "rows").mkdir(parents=True, exist_ok=True)
    with (folder / "rows" / "silence.jsonl").open("a", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps({"saved_utc": started, **row}) + "\n")
    print(f"silence rows: {len(rows)}")


# --- tables -------------------------------------------------------------------


def spread(values, digits=1):
    """`lowest / median / highest` of the values that are numbers, or `none`."""
    values = [value for value in values if value is not None]
    if not values:
        return "none"
    return " / ".join(f"{value:.{digits}f}" for value in (min(values), median(values), max(values)))


def first_token_s(call):
    return min(value for value in (call["first_reasoning_s"], call["first_visible_s"]) if value is not None)


def total_rate(row):
    """All generated tokens by the wall time of the generation phase: from the first generation start to the last end.
    The generation start of a call is its end less the generation time of the engine. The first text that the client
    gets comes later than that start, so it is not the start of the phase."""
    calls = row["calls"]
    start = min(call["end_s"] - call["predicted_ms"] / 1000 for call in calls)
    return sum(call["predicted_n"] for call in calls) / (max(call["end_s"] for call in calls) - start)


def prompt_rate(row):
    """All prompt tokens by the time from the send to the first text that the client gets of the last stream."""
    return sum(call["prompt_n"] for call in row["calls"]) / max(map(first_token_s, row["calls"]))


def speed_table(rows):
    one_stream = median(total_rate(row) for row in rows if len(row["calls"]) == 1)
    print("| Streams | Runs | Generated tokens per second, each stream | In total | Gain `s` | Prompt tokens per second,"
          " each stream | In total, to the first received text | Streams below 1,024 tokens |")
    print("| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for streams in sorted({len(row["calls"]) for row in rows}):
        runs = [row for row in rows if len(row["calls"]) == streams]
        calls = [call for row in runs for call in row["calls"]]
        print(f"| {streams} | {len(runs)} | {spread(call['predicted_n'] / call['predicted_ms'] * 1000 for call in calls)}"
              f" | {spread(map(total_rate, runs))} | {spread((total_rate(row) / one_stream for row in runs), 2)}"
              f" | {spread((call['prompt_n'] / call['prompt_ms'] * 1000 for call in calls), 0)}"
              f" | {spread(map(prompt_rate, runs), 0)} | {sum(call['predicted_n'] < 1024 for call in calls)} |")
    print("\n| Streams | Slot | Generated tokens per second of the slot in the runs |\n| ---: | ---: | ---: |")
    for streams in sorted({len(row["calls"]) for row in rows}):
        for slot in range(streams):
            calls = [call for row in rows if len(row["calls"]) == streams for call in row["calls"] if call["slot"] == slot]
            print(f"| {streams} | {slot} | {spread(call['predicted_n'] / call['predicted_ms'] * 1000 for call in calls)} |")


def latency_table(rows):
    """One line for each call group and kind of task. Give {group: (median seconds, median first visible second)}."""
    medians = {}
    print("| Group | Kind of task | Calls | Status 200 | Prompt tokens read | Reused | Generated tokens | Reasoning tokens"
          " | Seconds of the group | To the first reasoning token | To the first visible token |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for group in sorted({row["scenario"] for row in rows}):
        for kind in sorted({row["kind"] for row in rows}) + ["all"]:
            chosen = [row for row in rows if row["scenario"] == group and kind in (row["kind"], "all")]
            calls = [call for row in chosen for call in row["calls"]]
            seconds = [max(call["end_s"] for call in row["calls"]) for row in chosen]
            print(f"| {group} | {kind} | {len(calls)} | {sum(call['status'] == 200 for call in calls)}"
                  f" | {spread((call.get('prompt_n') for call in calls), 0)} | {spread((call.get('cache_n') for call in calls), 0)}"
                  f" | {spread((call.get('predicted_n') for call in calls), 0)}"
                  f" | {spread((call['reasoning_tokens'] for call in calls), 0)} | {spread(seconds)}"
                  f" | {spread(call.get('first_reasoning_s') for call in calls)}"
                  f" | {spread(call.get('first_visible_s') for call in calls)} |")
        visible = [call["first_visible_s"] for row in chosen for call in row["calls"] if call.get("first_visible_s") is not None]
        medians[group] = (median(seconds), median(visible) if visible else None)
    return medians


def tables(data):
    for path in sorted(data.glob("speed-*.jsonl")):
        print(f"\n{path.name}\n")
        speed_table(read_jsonl(path))
    for path in sorted(data.glob("latency-*.jsonl")):
        print(f"\n{path.name}\n")
        medians = latency_table(read_jsonl(path))
        if medians.get("c2", (0, None))[1] is not None:
            derived = medians["a2"][0] + medians["b2"][0] + medians["c2"][1]
            print(f"\nderived: seconds to the first visible token of a2, then b2, then c2: {medians['a2'][0]:.4f}"
                  f" + {medians['b2'][0]:.4f} + {medians['c2'][1]:.4f} = {derived:.4f}")


# --- The self-check, with invented data ---------------------------------------


def check_read_lines():
    """A stream with two choices: reasoning, text, a tool call and the times. Then one JSON object."""
    stream = [b'data: {"choices": [{"index": 0, "delta": {"reasoning_content": "think"}}]}', b"", b": comment",
              b'data: {"choices": [{"index": 1, "delta": {"content": "text"}}]}',
              b'data: {"choices": [{"index": 0, "delta": {"tool_calls": [{"function": {"name": "read", "arguments": "{}"}}]}}]}',
              b'data: {"choices": [], "timings": {"cache_n": 1, "prompt_n": 2, "prompt_ms": 3.0, "predicted_n": 4, "predicted_ms": 5.0}}',
              b"data: [DONE]"]
    numbers, texts = read_lines(stream, time.monotonic())
    assert texts == [{REASONING: "think", VISIBLE: "read{}"}, {REASONING: "", VISIBLE: "text"}], texts
    assert numbers["choices"] == 2
    assert numbers["prompt_n"] == 2
    assert numbers["predicted_n"] == 4
    assert numbers["first_reasoning_s"] is not None
    assert numbers["first_visible_s"] is not None
    numbers, texts = read_lines([b'{"choices": [{"message": {"content": "a"}}, {"index": 1, "message": {"content": "b"}}]}'], 0)
    assert [one[VISIBLE] for one in texts] == ["a", "b"]
    assert numbers["first_reasoning_s"] is None
    assert error_type('{"error": {"type": "invalid_request_error"}}') == "invalid_request_error"
    assert error_type("<html>") == "not JSON"


def check_tables():
    """Two streams of 100 tokens that generate from second 1 to second 5 give 50 tokens per second in total.
    The first text comes at second 2, later than the generation start: it does not change the rate."""
    call = {"first_reasoning_s": 2.0, "first_visible_s": 3.0, "end_s": 5.0, "predicted_n": 100, "predicted_ms": 4000.0,
            "prompt_n": 500, "prompt_ms": 1000.0}
    assert total_rate({"calls": [call]}) == 25
    assert total_rate({"calls": [call, call]}) == 50
    assert prompt_rate({"calls": [call, call]}) == 500
    assert spread([3, None, 1, 2]) == "1.0 / 2.0 / 3.0"
    assert spread([None]) == "none"
    assert find_key({"a": [{"b": {"temperature": 2}}]}, "temperature") == 2
    assert find_key({"a": 1}, "b") is None


def check_log():
    text = ("0.16.699 I slot print_timing: id  1 | task 7 | prompt eval time =   10.00 ms /   900 tokens (  0.01 ms per token)\n"
            "0.16.699 I slot print_timing: id  1 | task 7 |        eval time =   20.00 ms /    64 tokens (  0.31 ms per token)\n"
            "0.16.700 I slot update_slots: id  1 | task 8 | restored context checkpoint (pos_min = 1)\n")
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "engine.log"
        log.write_text("an earlier line\n" + text, encoding="utf-8")
        facts = log_facts(log, len("an earlier line\n"))
    assert facts == {"log_calls": [[1, 900, 64]], "restored_checkpoint": 1, "full_reprocess": 0}, facts


def check_selection():
    """Five requests of one kind: one has one stored candidate, one comes two times. The first 4 others are chosen."""
    stored = 'data: {"choices": [{"delta": {"content": "candidate"}}]}\n'
    manifest = [{"request": name, "kind": "kind", "body": {"messages": [name]}} for name in "feadcbb"]
    replies = [{"request": name, "seed": seed, "status": 200, "reply": stored} for name in "bcdef" for seed in (2, 1)]
    replies += [{"request": "a", "seed": 1, "status": 200, "reply": stored}, {"request": "a", "seed": 2, "status": 500, "reply": ""}]
    with tempfile.TemporaryDirectory() as tmp:
        for name, rows in (("manifest.jsonl", manifest), ("replies.jsonl", replies)):
            (Path(tmp) / name).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        chosen = selected_requests(Path(tmp))
    assert [body["messages"] for body, _ in chosen["kind"]] == [["b"], ["c"], ["d"], ["e"]]
    assert chosen["kind"][0][1] == ["candidate", "candidate"]
    body = with_candidates({"messages": ["m"]}, "Do it.", ["one", "two"])
    assert body["messages"][1]["content"] == "Do it.\n\nCandidate 1:\none\n\nCandidate 2:\ntwo"


def check_stub():
    """A client that waits gets one keepalive and the reply. A client that closes in the silence gives a closed time."""
    request = b'POST /v1/chat/completions HTTP/1.1\r\nContent-Length: 14\r\n\r\n{"tools": [1]}'
    for waits, form in ((True, COMMENT_LINE), (False, "no bytes")):
        with tempfile.TemporaryDirectory() as tmp:
            server = StubServer(str(Path(tmp) / "sock"), form, silent_s=0.5, keepalive_s=0.2)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            with socket.socket(socket.AF_UNIX) as client:
                client.connect(str(Path(tmp) / "sock"))
                client.sendall(request)
                received = b"".join(iter(partial(client.recv, 4096), b"")) if waits else b""
            time.sleep(0.5)
            server.shutdown()
            server.server_close()
        record = server.requests[0]
        assert record["reply_sent"] == waits, record
        assert (record["closed_s"] is None) == waits, record
        assert not waits or (b": keepalive" in received and received.endswith(b"data: [DONE]\n\n")), received


def self_check():
    check_read_lines()
    check_tables()
    check_log()
    check_selection()
    check_stub()
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name in ("memory", "speed", "shared", "fields", "latency", "silence"):
        command = commands.add_parser(name)
        command.add_argument("--folder", type=Path, required=True, help="gets the rows and the private texts")
        if name != "silence":
            command.add_argument("--engine", required=True, type=lambda url: url.rstrip("/"))
        if name == "shared":
            command.add_argument("--engine-log", type=Path, required=True, help="the file that follows the engine log")
        if name == "latency":
            command.add_argument("--records", type=Path, required=True, help="the private folder of the second-change test")
    commands.add_parser("tables").add_argument("data", type=Path, help="a folder of rows")
    args = parser.parse_args()
    runs = {
        "memory": lambda: memory(args.engine, args.folder),
        "speed": lambda: speed(args.engine, args.folder),
        "shared": lambda: shared(args.engine, args.folder, args.engine_log),
        "fields": lambda: fields(args.engine, args.folder),
        "latency": lambda: latency(args.engine, args.folder, args.records),
        "silence": lambda: silence(args.folder),
        "tables": lambda: tables(args.data),
    }
    if args.self_check:
        self_check()
    elif args.command:
        runs[args.command]()
    else:
        parser.error("give a command or --self-check")


if __name__ == "__main__":
    main()
