"""Replay recorded requests through atlas-endpoint with the silent reply check off and on, and score them.

  silent_check_replay.py select --manifest FILE ROUND [ROUND ...]
  silent_check_replay.py run --manifest FILE --rows FILE --engine URL --off-binary BIN --on-binary BIN
                             --homes FOLDER --minutes N [--proof]
  silent_check_replay.py one-slot-check --engine URL --on-binary BIN --homes FOLDER
  silent_check_replay.py score --manifest FILE --rows FILE

docs/reports/4.0/silent-reply-check-measure.md registers the rules. The manifest and the rows hold
private request text, so the script prints only counts, hashes and the result tables.
"""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import random
import secrets
import selectors
import socket
from statistics import mean, median
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import masking_screen as screen
from phase0_silent_replies import delivered_parts, frames

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0 import clear_engine
from phase0_compare import InputError, number, read_jsonl, table_header, table_row
from phase0_relay import (
    HEALTH_ROUTE,
    MODEL_ROUTE,
    OPEN,
    PROPS_ROUTE,
    SESSION_HEADER,
    TEMPLATE_ROUTE,
    TOKENIZE_ROUTE,
    read_reply,
)

SEED = 1044  # the random draws of the healthy sample and of the bootstrap
# silentTokenLimit of services/proxy/internal/endpoint/silent_check.go
SILENT_TOKENS = 1000
HEALTHY_SAMPLE = 100
MINIMUM_SILENT = 10  # fewer silent replies in Set S with the check off: DELETE CODE
FALSE_STOP_LIMIT = 0.01
DRAWS = 10_000  # bootstrap resamples of whole tasks
THRESHOLDS = (256, 512, 1000)  # the descriptive table only
PROOF_SEED = 1  # a proof shows no reply of the scored run
REPLY_LIMIT_S = 1800  # the longest wait for the next bytes of a reply
# Two threads take the end of request A and the start of request B, a moment apart.
CLOCK_TOLERANCE_S = 0.1
ARMS = ("off", "on")
SLOTS_ROUTE = "/slots"
# The engine routes of the endpoint. The recorder sends a request only to one of these constants.
ENGINE_ROUTES = {
    route: route
    for route in (
        MODEL_ROUTE,
        SLOTS_ROUTE,
        HEALTH_ROUTE,
        PROPS_ROUTE,
        "/v1/models",
        TOKENIZE_ROUTE,
        TEMPLATE_ROUTE,
    )
}


# The sample.


def without_slot(body):
    """The client body of a recorded call. Only the endpoint names an engine slot."""
    return {name: value for name, value in body.items() if name != "id_slot"}


def request_hash(body):
    """SHA-256 of a client body in canonical JSON: sorted keys, no spaces, UTF-8."""
    text = json.dumps(
        without_slot(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(text.encode()).hexdigest()


def recorded_calls(folder):
    """Each model call of one arm with tools and a token count, with the row of its run."""
    for run in read_jsonl(folder / "runs.jsonl", "run rows"):
        for record in read_jsonl(folder / run["requests_file"], "request records"):
            if (
                record["body"].get("tools")
                and record.get("completion_tokens") is not None
            ):
                yield run, record


def select(rounds, manifest):
    """Write the manifest: each distinct silent request, and a fixed sample of the healthy ones."""
    silent, healthy = {}, {}
    for folder in rounds:
        for run, record in recorded_calls(folder):
            missing = record["completion_tokens"] - len(
                list(delivered_parts(frames(record["reply"])))
            )
            group = silent if missing >= SILENT_TOKENS else healthy
            # The first record of a request gives its task and its seed.
            group.setdefault(
                request_hash(record["body"]),
                {"task": run["task"], "seed": run["seed"], "body": record["body"]},
            )
    pool = sorted(healthy.keys() - silent.keys())
    drawn = random.Random(SEED).sample(pool, HEALTHY_SAMPLE)
    entries = [
        {"request": request, "set": "S", **silent[request]} for request in silent
    ]
    entries += [
        {"request": request, "set": "H", **healthy[request]} for request in drawn
    ]
    entries.sort(key=lambda entry: entry["request"])
    with manifest.open("x", encoding="utf-8") as out:  # A manifest is never replaced.
        out.write(
            "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries)
        )
    print(f"distinct silent requests (Set S): {len(silent)}")
    print(f"distinct healthy requests: {len(pool)}")
    print(f"healthy requests drawn (Set H): {len(drawn)}")
    print(f"tasks: {len({entry['task'] for entry in entries})}")
    print(f"manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


# The recorder between the endpoint and the engine.


class RecordedSocket:
    """Gives recorded bytes to http.client.HTTPResponse, which reads from a socket."""

    def __init__(self, raw):
        self.raw = raw

    def makefile(self, _mode):
        return io.BytesIO(self.raw)


class EngineCall:
    """One model call of the endpoint, as the recorder sees it."""

    def __init__(self):
        self.arrived = time.monotonic()
        self.first_byte = self.last_byte = self.ended = None
        # The HTTP reply of the engine: status line, headers and body.
        self.raw = bytearray()
        # The endpoint closed its connection before the engine did.
        self.endpoint_left = False
        # The last token count that GET /slots gave during this reply.
        self.last_slot_decoded = None
        self.finished = threading.Event()

    def add(self, piece):
        self.last_byte = time.monotonic()
        self.first_byte = self.first_byte or self.last_byte
        self.raw += piece

    def row(self):
        """The record of the call, without its text."""
        if not self.finished.wait(60):
            raise InputError(
                "an engine call did not end after the reply of the endpoint"
            )
        response = http.client.HTTPResponse(RecordedSocket(bytes(self.raw)))
        response.begin()
        try:
            body = response.read()
        except http.client.IncompleteRead as error:
            body = error.partial
        reply = body.decode(errors="replace")
        usage, finish, _ = read_reply(reply)
        stream = frames(reply)
        timings = [frame["timings"] for frame in stream if "timings" in frame]
        # The endpoint can also close first after a complete reply or an engine error.
        cut = self.endpoint_left and response.status == 200 and not finish
        return {
            "status": response.status,
            "wall_ms": round((self.ended - self.arrived) * 1000, 1),
            "cut_by_endpoint": cut,
            "last_slot_decoded": self.last_slot_decoded,
            "usage": usage,
            "timings": timings[-1] if timings else {},
            "finish_reason": finish,
            "delivered_parts": len(list(delivered_parts(stream))),
        }


def relay_stream(endpoint, engine, call):
    """Copy the reply of the engine to the endpoint until one of the two sockets closes."""
    with selectors.DefaultSelector() as sockets:
        sockets.register(endpoint, selectors.EVENT_READ)
        sockets.register(engine, selectors.EVENT_READ)
        while True:
            ready = {key.fileobj for key, _ in sockets.select(REPLY_LIMIT_S)}
            # The endpoint sends nothing after its request, so a readable socket is a closed one.
            if endpoint in ready:
                call.endpoint_left = True
                return
            piece = engine.recv(65536) if engine in ready else b""
            if not piece:
                return
            call.add(piece)
            try:
                endpoint.sendall(piece)
            except (BrokenPipeError, ConnectionResetError):
                call.endpoint_left = True
                return


class Recorder(BaseHTTPRequestHandler):
    """Sends each request of the endpoint to the engine, and keeps the model calls and the slot polls."""

    def log_message(self, *args):
        """Keep the output free of request lines."""

    def do_GET(self):
        self.pass_on(None)

    def do_POST(self):
        self.pass_on(self.rfile.read(int(self.headers["Content-Length"])))

    def pass_on(self, body):
        route = ENGINE_ROUTES.get(self.path)
        if route is None:
            self.send_error(404)
        elif route == MODEL_ROUTE:
            self.pass_model_call(body)
        else:
            self.pass_whole_reply(route, body)

    def pass_model_call(self, body):
        call = EngineCall()
        self.server.calls.append(call)
        self.close_connection = True
        headers = {"Content-Type": "application/json", "Connection": "close"}
        address = urllib.parse.urlsplit(self.server.engine).netloc
        engine = http.client.HTTPConnection(address)
        try:
            engine.request("POST", MODEL_ROUTE, body, headers)
            relay_stream(self.connection, engine.sock, call)
        finally:
            engine.close()  # The engine stops a generation when its client is gone.
            call.ended = time.monotonic()
            call.finished.set()

    def pass_whole_reply(self, route, body):
        request = urllib.request.Request(
            self.server.engine + route,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with OPEN(request, timeout=60) as reply:
                status, data = reply.status, reply.read()
        except urllib.error.HTTPError as error:
            status, data = error.code, error.read()
        if route == SLOTS_ROUTE:
            self.keep_slot_count(status, data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def keep_slot_count(self, status, data):
        """Keep the token count that the endpoint reads now, for the newest call that got a byte."""
        self.server.slot_polls += 1
        calls = self.server.calls
        streaming = [c for c in calls if c.first_byte and not c.finished.is_set()]
        if status != 200 or not streaming:
            return
        for slot in json.loads(data):
            if slot["is_processing"] and slot["next_token"]:
                streaming[-1].last_slot_decoded = slot["next_token"][0]["n_decoded"]
                return


@contextmanager
def recorder(engine):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    server.engine, server.calls, server.slot_polls = engine, [], 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


# The endpoint and its client.


@contextmanager
def running_endpoint(binary, home, engine_port, slots):
    """Run one atlas-endpoint with its own home folder, key file and port. Give its URL and its client key."""
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = secrets.token_hex(16)
    (home / "endpoint-key").write_text(key, encoding="utf-8")
    with socket.create_server(("127.0.0.1", 0)) as probe:
        port = probe.getsockname()[1]  # The endpoint takes this free port next.
    settings = {
        "HOME": str(home),
        "ATLAS_ENDPOINT_KEY_FILE": str(home / "endpoint-key"),
        "ATLAS_SERVICE_TOKEN_FILE": str(home / "no-service-token"),
        "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine_port}",
        "ATLAS_PARALLEL_SLOTS": str(slots),
        "ATLAS_PROXY_HOST": "127.0.0.1",
        "ATLAS_PROXY_PORT": str(port),
    }
    with (home / "endpoint.log").open("a", encoding="utf-8") as log:
        environment = {**os.environ, **settings}
        process = subprocess.Popen([binary], env=environment, stdout=log, stderr=log)
    try:
        wait_for_port(port)
        yield f"http://127.0.0.1:{port}", key
    finally:
        process.terminate()
        process.wait()


def wait_for_port(port):
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.1)
    raise InputError("atlas-endpoint did not listen after 10 seconds")


def send(client, body):
    """Send one client request in a new session. Give the status, the raw reply and the time."""
    url, key = client
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        SESSION_HEADER: secrets.token_hex(16),
    }
    request = urllib.request.Request(
        url + MODEL_ROUTE,
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers=headers,
    )
    started = time.monotonic()
    try:
        with OPEN(request, timeout=REPLY_LIMIT_S) as reply:
            status, raw = reply.status, reply.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    return {
        "status": status,
        "reply": raw.decode(errors="replace"),
        "wall_ms": round((time.monotonic() - started) * 1000, 1),
    }


def replay(server, client, body):
    """Send one request with empty engine slots. Give the reply, the slot polls and the engine calls."""
    clear_engine(server.engine, "")
    server.calls, server.slot_polls = [], 0
    reply = send(client, body)
    return {
        **reply,
        "slot_polls": server.slot_polls,
        "engine_calls": [call.row() for call in server.calls],
    }


def proof_entries(entries):
    """Three requests of Set S and one of Set H, with a seed that the scored run does not use."""
    silent = [entry for entry in entries if entry["set"] == "S"]
    healthy = [entry for entry in entries if entry["set"] == "H"]
    return [{**entry, "seed": PROOF_SEED} for entry in silent[:3] + healthy[:1]]


def replay_pair(server, clients, entry, arms):
    """The two rows of one request, as JSON Lines."""
    body = {**without_slot(entry["body"]), "seed": entry["seed"]}
    lines = ""
    for arm in arms:
        row = {"request": entry["request"], "seed": entry["seed"], "arm": arm}
        row["started"] = time.time()
        row.update(replay(server, clients[arm], body))
        lines += json.dumps(row, ensure_ascii=False) + "\n"
    return lines


def run(args):
    """Replay the open pairs in the order of the manifest. Start no pair after the given minutes."""
    pairs = read_jsonl(args.manifest, "manifest")
    if args.proof:
        pairs = proof_entries(pairs)
    done = set()
    if args.rows.exists():
        done = {row["request"] for row in read_jsonl(args.rows, "replay rows")}
    stop = time.monotonic() + args.minutes * 60
    replayed = 0
    home_off, home_on = args.homes / "home-off", args.homes / "home-on"
    with (
        recorder(args.engine) as server,
        running_endpoint(args.off_binary, home_off, server.server_port, 2) as off,
        running_endpoint(args.on_binary, home_on, server.server_port, 2) as on,
        args.rows.open("a", encoding="utf-8") as out,
    ):
        for place, entry in enumerate(pairs):
            if entry["request"] in done:
                continue
            if time.monotonic() >= stop:
                break
            arms = ARMS if place % 2 == 0 else ARMS[::-1]
            # One write for the pair: both rows, or none.
            out.write(replay_pair(server, {"off": off, "on": on}, entry, arms))
            out.flush()
            replayed += 1
    print(f"pairs: {len(pairs)}")
    print(f"pairs replayed now: {replayed}")
    print(f"pairs still open: {len(pairs) - len(done) - replayed}")


# The check of two requests at the same time on an engine with one slot.


def number_list_request(last):
    """A request with public text whose reply has a known length. The tool puts it on the checked path."""
    tool = {
        "type": "function",
        "function": {
            "name": "read",
            "description": "Read one file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    }
    text = f"Write each whole number from 1 to {last}, one number on each line. Write no other text. Use no tool."
    return {
        "model": "default",
        "stream": True,
        "stream_options": {"include_usage": True},
        "seed": SEED,
        "max_completion_tokens": 4096,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": text}],
        "tools": [tool],
    }


def one_slot_check(args):
    """Request B waits in the engine queue while request A generates more than SILENT_TOKENS tokens."""
    home = args.homes / "home-one-slot"
    with (
        recorder(args.engine) as server,
        running_endpoint(args.on_binary, home, server.server_port, 1) as client,
        ThreadPoolExecutor(2) as pool,
    ):
        reply_a = pool.submit(send, client, number_list_request(600))
        time.sleep(1.5)
        reply_b = pool.submit(send, client, number_list_request(60))
        statuses = [reply_a.result()["status"], reply_b.result()["status"]]
        rows = [call.row() for call in server.calls]
    print(f"client statuses: {statuses}")
    print(f"engine calls: {len(rows)}")
    if len(rows) != 2:
        print("one-slot check: FAIL")
        return 1
    call_a, call_b = server.calls
    for name, row in zip("AB", rows):
        print(
            f"request {name}: {row['usage'].get('completion_tokens')} tokens, finish reason {row['finish_reason']}, "
            f"last slot count {row['last_slot_decoded']}, cut {row['cut_by_endpoint']}"
        )
    b_arrived = call_a.last_byte - call_b.arrived
    b_waited = call_b.first_byte - call_a.last_byte
    print(f"request B arrived {b_arrived:.3f} s before the end of request A")
    print(f"request B got its headers {b_waited:.3f} s after the end of request A")
    passed = (
        statuses == [200, 200]
        and rows[0]["usage"].get("completion_tokens", 0) > SILENT_TOKENS
        and b_arrived > 0
        and b_waited >= -CLOCK_TOLERANCE_S
        and not any(row["cut_by_endpoint"] for row in rows)
    )
    print(f"one-slot check: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


# The score.


def validity_checks(entries, rows):
    """Each validity check as (name, passed)."""
    planned = [(entry["request"], entry["seed"]) for entry in entries]
    off = [row for row in rows if row["arm"] == "off"]
    on = [row for row in rows if row["arm"] == "on"]
    return [
        (
            f"{len(entries)} pairs give {2 * len(entries)} rows",
            len(rows) == 2 * len(entries),
        ),
        (
            "OFF has one row for each request, with its seed",
            planned_rows(off) == sorted(planned),
        ),
        (
            "ON has one row for each request, with its seed",
            planned_rows(on) == sorted(planned),
        ),
        ("OFF has no slot poll", sum(row["slot_polls"] for row in off) == 0),
        ("ON has slot polls", sum(row["slot_polls"] for row in on) > 0),
    ]


def planned_rows(rows):
    return sorted((row["request"], row["seed"]) for row in rows)


def undelivered(row):
    """Generated tokens minus delivered parts of the first engine call. An engine error has no token count: 0."""
    for call in row["engine_calls"][:1]:
        return call["usage"].get("completion_tokens", 0) - call["delivered_parts"]
    return 0


def cuts(row):
    return sum(call["cut_by_endpoint"] for call in row["engine_calls"])


def generated_tokens(row):
    """A cut call has no usage, so its last slot count is its token count. Without a slot poll, the count is 0."""
    return sum(
        (call["last_slot_decoded"] or 0)
        if call["cut_by_endpoint"]
        else call["usage"].get("completion_tokens", 0)
        for call in row["engine_calls"]
    )


def valid_reply(row, tools):
    if row["status"] != 200:
        return False
    _, finish, _ = read_reply(row["reply"])
    return bool(finish) and not screen.reply_counts(row["reply"], finish, tools)[0]


def reply_facts(row, tools):
    """The facts of one row that the tables and the decision rule read."""
    statuses = [row["status"], *[call["status"] for call in row["engine_calls"]]]
    return {
        "row": row,
        "error": any(status != 200 for status in statuses),
        "silent": undelivered(row) >= SILENT_TOKENS,
        "valid": valid_reply(row, tools),
        "cuts": cuts(row),
        "tokens": generated_tokens(row),
    }


def joined_pairs(entries, rows):
    """One record for each request: its set, its task, and the facts of its OFF row and its ON row."""
    by_arm = {(row["request"], row["arm"]): row for row in rows}
    pairs = []
    for entry in entries:
        pair = {"set": entry["set"], "task": entry["task"]}
        for arm in ARMS:
            row = by_arm[entry["request"], arm]
            pair[arm] = reply_facts(row, entry["body"]["tools"])
        pairs.append(pair)
    return pairs


def false_stops(pairs, arm="on"):
    """The cuts of the requests that are not silent in OFF."""
    return sum(pair[arm]["cuts"] for pair in pairs if not pair["off"]["silent"])


def saved_tokens(pairs, arm="on"):
    return sum(pair["off"]["tokens"] - pair[arm]["tokens"] for pair in pairs)


def outcome_table(pairs):
    columns = [
        "Set",
        "Check",
        "Replies",
        "Engine errors",
        "Silent replies",
        "Valid replies",
    ]
    columns += ["Cuts", "False stops", "Generated tokens", "Net saved tokens"]
    table_header(columns)
    silent_set = [pair for pair in pairs if pair["set"] == "S"]
    healthy_set = [pair for pair in pairs if pair["set"] == "H"]
    for name, group in (("S", silent_set), ("H", healthy_set), ("S and H", pairs)):
        for arm in ARMS:
            counts = [
                sum(pair[arm][fact] for pair in group)
                for fact in ("error", "silent", "valid", "cuts")
            ]
            tokens = sum(pair[arm]["tokens"] for pair in group)
            stops, saved = false_stops(group, arm), saved_tokens(group, arm)
            table_row([name, arm.upper(), len(group), *counts, stops, tokens, saved])


def bootstrap(pairs, difference):
    """The mean difference, with its 5th and 95th percentile over 10,000 resamples of whole tasks."""
    tasks = defaultdict(list)
    for pair in pairs:
        tasks[pair["task"]].append(difference(pair))
    clusters = [tasks[task] for task in sorted(tasks)]
    draw = random.Random(SEED)
    means = sorted(
        mean_of(draw.choices(clusters, k=len(clusters))) for _ in range(DRAWS)
    )
    return mean_of(clusters), means[DRAWS * 5 // 100 - 1], means[DRAWS * 95 // 100 - 1]


def mean_of(clusters):
    return sum(map(sum, clusters)) / sum(map(len, clusters))


def token_counts(row):
    return [call["usage"].get("completion_tokens") for call in row["engine_calls"]]


def ms_per_token(row):
    timings = [call["timings"] for call in row["engine_calls"]]
    return sum(timing["predicted_ms"] for timing in timings) / sum(
        timing["predicted_n"] for timing in timings
    )


def equal_replies(pair):
    """The check polled the slots, cut nothing, and both replies have the same token counts."""
    off, on = pair["off"]["row"], pair["on"]["row"]
    counts = token_counts(off)
    polled = on["slot_polls"] > 0 and not cuts(on)
    return polled and bool(counts) and all(counts) and counts == token_counts(on)


def poll_load_table(pairs):
    """The cost of the slot polls, on the pairs where the check changed nothing."""
    equal = [pair for pair in pairs if equal_replies(pair)]
    print(f"\nPoll load: {len(equal)} pairs with equal replies and a slot poll in ON\n")
    if not equal:
        return
    table_header(["Measure", "OFF", "ON", "ON minus OFF"])
    for name, measure in (
        ("predicted_ms / predicted_n", ms_per_token),
        ("wall_ms", lambda row: row["wall_ms"]),
    ):
        off = [measure(pair["off"]["row"]) for pair in equal]
        on = [measure(pair["on"]["row"]) for pair in equal]
        for label, middle in (("mean", mean), ("median", median)):
            values = [middle(off), middle(on), middle(on) - middle(off)]
            table_row([f"{name}, {label}", *map(number, values)])


def threshold_table(pairs):
    silent, other = [], []
    for pair in pairs:
        group = silent if pair["off"]["silent"] else other
        group.append(undelivered(pair["off"]["row"]))
    print(
        "\nThreshold fit on the OFF replies (descriptive only, no part of the outcome)\n"
    )
    columns = ["Threshold", "Silent replies at or above", "Other replies at or above"]
    table_header([*columns, "Most tokens after the threshold, silent replies"])
    for threshold in THRESHOLDS:
        counts = [sum(n >= threshold for n in group) for group in (silent, other)]
        most_after = max(silent) - threshold if silent else "n/a"
        table_row([threshold, *counts, most_after])


def registered_outcome(pairs, valid_low, valid_high):
    """The decision rule of the report: the first row that applies. NO RESULT is decided before."""
    silent_set = [pair for pair in pairs if pair["set"] == "S"]
    if sum(pair["off"]["silent"] for pair in silent_set) < MINIMUM_SILENT:
        return "DELETE CODE (too few silent replies)"
    not_silent = sum(not pair["off"]["silent"] for pair in pairs)
    if valid_high < 0 or false_stops(pairs) > FALSE_STOP_LIMIT * not_silent:
        return "DELETE CODE (harm)"
    if valid_low > 0 and saved_tokens(pairs) > 0:
        return "SWITCH ON"
    return "DELETE CODE (no difference)"


def score(manifest, rows_file):
    entries = read_jsonl(manifest, "manifest")
    rows = read_jsonl(rows_file, "replay rows")
    checks = validity_checks(entries, rows)
    table_header(["Validity check", "Result"])
    for name, passed in checks:
        table_row([name, "pass" if passed else "FAIL"])
    if not all(passed for _, passed in checks):
        print("\nNO RESULT")
        return
    pairs = joined_pairs(entries, rows)
    print("\nOutcomes\n")
    outcome_table(pairs)
    tasks = len({pair["task"] for pair in pairs})
    print(f"\nBootstrap over {tasks} whole tasks, S and H\n")
    valid = bootstrap(pairs, lambda pair: pair["on"]["valid"] - pair["off"]["valid"])
    tokens = bootstrap(pairs, lambda pair: pair["off"]["tokens"] - pair["on"]["tokens"])
    table_header(["Difference", "Estimate", "5th percentile", "95th percentile"])
    table_row(["Share of valid replies, ON minus OFF", *map(number, valid)])
    table_row(["Mean generated tokens, OFF minus ON", *map(number, tokens)])
    poll_load_table(pairs)
    threshold_table(pairs)
    print(f"\n{registered_outcome(pairs, valid[1], valid[2])}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="write the manifest")
    selecting.add_argument("--manifest", type=Path, required=True, help="new file")
    selecting.add_argument(
        "rounds", type=Path, nargs="+", help="the record folder of each arm"
    )
    running = commands.add_parser("run", help="replay the open pairs")
    running.add_argument("--manifest", type=Path, required=True)
    running.add_argument("--rows", type=Path, required=True)
    running.add_argument(
        "--off-binary",
        type=Path,
        required=True,
        help="atlas-endpoint with the check off",
    )
    running.add_argument(
        "--minutes", type=float, required=True, help="start no pair after this time"
    )
    running.add_argument("--proof", action="store_true", help="4 pairs with no score")
    checking = commands.add_parser(
        "one-slot-check", help="two requests at the same time on a one-slot engine"
    )
    for command in (running, checking):
        command.add_argument(
            "--engine",
            required=True,
            help="URL of the engine, with no key and no final slash",
        )
        command.add_argument(
            "--on-binary",
            type=Path,
            required=True,
            help="atlas-endpoint with the check on",
        )
        command.add_argument(
            "--homes",
            type=Path,
            required=True,
            help="folder for the home folders of the endpoints",
        )
    scoring = commands.add_parser(
        "score", help="print the result tables and the outcome"
    )
    scoring.add_argument("--manifest", type=Path, required=True)
    scoring.add_argument("--rows", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.rounds, args.manifest)
        elif args.command == "run":
            run(args)
        elif args.command == "one-slot-check":
            return one_slot_check(args)
        else:
            score(args.manifest, args.rows)
    except InputError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        http.client.HTTPException,
    ) as error:
        print(
            f"refused: malformed or missing evidence ({type(error).__name__})",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
