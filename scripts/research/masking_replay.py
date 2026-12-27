"""Replay the client requests that a switch of the endpoint changes, with the switch off and on, and score them.

  masking_replay.py select --launcher BIN --engine URL --manifest FILE ROUND [ROUND ...]
  masking_replay.py run --manifest FILE --engine URL --rows FILE --minutes N
  masking_replay.py score --manifest FILE --rows FILE

The switch is Level 1 masking. With "--switch short-tool-view" it is the short tool view, with "--switch masking-tuned"
it is tuned masking, and with "--switch compiled-prompt" it is the compiled prompt. For these three, masking is on in both
positions. With "--switch session-scope" it is the task cards and the session rules, with "--switch session-rank" it is the
rank of old regions, and with "--switch plan-element" it is the plan element. These three are a part of the compiled prompt, so
masking and the compiled prompt are on in both positions. Give the same switch to all commands.

The compiled prompt uses the user messages from before a compaction, so for the last four switches select sends each stored
request of a run in order. Without the plan element, it also writes the engine bodies of these runs in their order. The time
command measures them with the prompt cache:

  masking_replay.py select --switch compiled-prompt --bodies FILE --launcher BIN --engine URL --manifest FILE ROUND [ROUND ...]
  masking_replay.py time --switch compiled-prompt --bodies FILE --engine URL --rows FILE --minutes N

The time command draws 20 runs. With "--without FILE", it makes no draw: it leaves out the runs of FILE, the rows of an
earlier time replay, and it measures all other runs.

For the plan element, select sends each plan call to the engine, so it needs the engine of the replay.
Each other model call gets the recorded reply.

These pages of docs/reports/4.0 register the rules: product-masking-replay.md, short-tool-view-replay.md,
tuned-masking-replay.md, compiled-prompt-replay.md, session-scope-replay.md, session-index-replay.md, plan-element-replay.md
and held-compiled-prompt-replay.md.
The manifest, the bodies and the rows hold private request text, so the script prints only counts, hashes and the result tables.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import random
import secrets
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

from client_results import reply_calls
import masking_screen as screen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0 import clear_engine
from phase0_compare import result_text
from phase0_relay import OPEN, read_reply, refusal_reply, whole_count

SEED = 831          # the random draws of the sample and of the bootstrap
SAMPLE = 150        # more eligible requests: a fixed sample of this many
FEW = 75            # fewer eligible requests: seeds 12 to 19, not 12 to 15
MINIMUM = 40        # fewer eligible requests: no replay, INCONCLUSIVE
DRAWS = 10_000      # bootstrap resamples of the recorded runs
MARGIN = 0.05       # NO HARM needs an upper bound below this
TIMED_RUNS = 20     # more runs with an eligible request: the time replay draws this many
TIME_SLOT, TIME_SEED = 0, 12  # the engine slot and the seed of each call of the time replay
PLAN_SEED = 12      # the engine seed of each plan call of select
PLAN_TOKENS = 400   # the output limit of a plan call, planAnswerTokens in plan_element.go
PLAN_FAULTS = ("engine_unavailable", "engine_error", "engine_rejected", "count_failed")  # outcomes that stop select
OUTPUT_LIMIT = 4096  # the output limit of the product, for each reply of a replay
KEY_ENV = "PHASE0_API_KEY"  # the client key of the launcher
MASKING, SHORT_TOOL_VIEW, MASKING_TUNED = "masking", "short-tool-view", "masking-tuned"
COMPILED_PROMPT, SESSION_SCOPE, SESSION_RANK = "compiled-prompt", "session-scope", "session-rank"
PLAN_ELEMENT = "plan-element"
# For these switches, select also writes the ordered bodies. The text names what the switch adds to an engine body.
BODIES_SWITCHES = {COMPILED_PROMPT: "a compiled prompt", SESSION_SCOPE: "a task card or a session rule", SESSION_RANK: "old regions"}
SESSION_SWITCHES = (*BODIES_SWITCHES, PLAN_ELEMENT)  # These switches need the complete recorded session.
SWITCHES = (MASKING, SHORT_TOOL_VIEW, MASKING_TUNED, *SESSION_SWITCHES)  # the switches that a replay can test
JSON_TYPE = "application/json"
COUNT_COLUMNS = "| --- | ---: | ---: |"  # the second line of a table with a name and two counts
CHECKPOINT = "<conversation-checkpoint>"  # the client starts the user message with the summary of a compaction with it
# select sets its own key, and these headers belong to the recorded connection.
NOT_SENT = {"authorization", "host", "content-length", "content-encoding", "transfer-encoding", "accept-encoding"}
WORK_REQUESTS, NO_ENGINE_CALL = "client work requests", "no engine call"  # Names of the printed counts.
InputError = screen.InputError


def request_hash(body):
    """SHA-256 of the recorded client body in canonical JSON: sorted keys, no spaces, UTF-8."""
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def run_records(folder, client_image):
    """(run, request records) of each run with the client image."""
    for row in screen.read_jsonl(folder / "runs.jsonl", "run rows"):
        if row["client_image"]["id"] == client_image:
            yield row["run"], screen.read_jsonl(folder / row["requests_file"], "request records")


def client_requests(folder, switch, client_image):
    """(run, User-Agent, body) of each client work request with tools. The masking switches also need more than 3 tool results."""
    for run, records in run_records(folder, client_image):
        for record in records:
            if record["kind"] != "work":
                continue
            body = record["body"]
            results = sum(message.get("role") == "tool" for message in body["messages"])
            if body.get("tools") and (results > 3 or switch == SHORT_TOOL_VIEW):
                yield run, record["headers"]["User-Agent"], body


class Door(BaseHTTPRequestHandler):
    """The model route of the launcher: keep each engine body and give the recorded reply, or a short final reply without one.

    A plan call goes to the engine, and its answer goes back to the launcher."""

    def log_message(self, format, *args):
        pass  # The script prints counts only.

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        request = json.loads(body)
        status, (kind, reply) = 200, refusal_reply(request.get("stream") is True)
        if is_plan_call(request):
            clear_engine(self.server.engine, "")
            answer = replay(self.server.engine, body, PLAN_SEED)
            self.server.plan_calls[-1].append(answer)
            status, kind, reply = answer["status"], JSON_TYPE, answer["reply"].encode()
        else:
            self.server.bodies.append(body)
            if self.server.recorded_reply:
                kind, reply = "text/event-stream", self.server.recorded_reply.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


def is_plan_call(request):
    """callForPlan in plan_element.go sets these fields."""
    return request.get("tool_choice") == "none" and request.get("max_tokens") == PLAN_TOKENS and "stream" not in request


def start_launcher(binary, engine, door, data, switch, on, key, log):
    """Start the launcher in one switch position. Give the process and the URL of its endpoint."""
    argv = [str(binary), "-listen", "127.0.0.1:0", "-door", door, "-engine", engine, "-data", str(data),
            f"-{switch}={str(on).lower()}"]
    if switch != MASKING:
        argv.append("-masking=true")
    if switch in SESSION_SWITCHES:  # The records hold progress text of ATLAS. The product removes it before the engine gets the request.
        argv.append("-clean-history=true")
    if switch in (SESSION_SCOPE, SESSION_RANK, PLAN_ELEMENT):  # These are a part of the compiled prompt.
        argv.append("-compiled-prompt=true")
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=log, text=True, env={**os.environ, KEY_ENV: key})
    launch = process.stdout.readline()  # The launch record. The endpoint is ready when it appears.
    if not launch:
        process.wait()
        raise InputError("the launcher stopped before it was ready")
    port = json.loads(launch)["listen"].rsplit(":", 1)[1]
    return process, f"http://127.0.0.1:{port}"


def engine_body(url, key, headers, body, bodies):
    """Send one client body to the launcher. Give the body that it sent to the model, or None."""
    bodies.clear()
    request = urllib.request.Request(f"{url}/v1/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(),
                                     headers={**headers, "Authorization": f"Bearer {key}", "Content-Type": JSON_TYPE})
    try:
        with OPEN(request, timeout=600) as reply:
            reply.read()
    except urllib.error.HTTPError as error:
        error.read()  # The launcher refused the request, so the door has no body.
    if len(bodies) > 1:
        raise InputError("the launcher made more than one model call for one request")
    return bodies[0].decode() if bodies else None


def stage_outcomes(log, stage):
    """Count the outcomes of one stage in the JSON log of the launcher: "mask", "compiled_prompt" or "plan_element"."""
    outcomes = Counter()
    for line in log.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line) if line.startswith("{") else {}
        if entry.get("stage") == stage:
            outcomes[entry["outcome"]] += 1
    return outcomes


def compare_positions(rounds, off_url, on_url, key, bodies, switch, client_image):
    """Send each distinct request to both launchers. Give the counts and the manifest entries."""
    counts, seen, eligible = Counter(), set(), []
    for folder in rounds:
        for run, user_agent, body in client_requests(folder, switch, client_image):
            request = request_hash(body)
            if request in seen:
                continue
            seen.add(request)
            counts[WORK_REQUESTS] += 1
            headers = {"User-Agent": user_agent}  # The launcher recognizes the client by it.
            off = engine_body(off_url, key, headers, body, bodies)
            on = engine_body(on_url, key, headers, body, bodies)
            if off is None or on is None:
                counts[NO_ENGINE_CALL] += 1
            elif different_bodies(off, on):
                counts["eligible"] += 1
                eligible.append({"request": request, "round": str(folder), "run": run, "off": off, "on": on})
    return counts, eligible


def different_bodies(off, on):
    """False when a position has no engine call."""
    return None not in (off, on) and json.loads(off) != json.loads(on)


def after_compaction(body):
    return any(message["role"] == "user" and result_text(message).lstrip().startswith(CHECKPOINT) for message in body["messages"])


def send_run(records, off_url, on_url, key, door, counts):
    """Send each stored client request of one run to both launchers in its order, so that they build the recorded session.

    Give its work requests with tools: (client body, engine body with the switch off, engine body with the switch on)."""
    work = []
    for record in records:
        if record["kind"] == "engine_call" or not record["body"]:  # The endpoint made an engine_call record, not the client.
            continue
        door.recorded_reply = record.get("reply") or ""
        counts["client requests sent"] += 1
        counts["with no recorded reply"] += not door.recorded_reply
        headers = {name: value for name, value in record["headers"].items() if name.lower() not in NOT_SENT}
        off = engine_body(off_url, key, headers, record["body"], door.bodies)
        on = engine_body(on_url, key, headers, record["body"], door.bodies)
        if record["kind"] == "work" and record["body"].get("tools"):
            work.append((record["body"], off, on))
    return work


def compare_sessions(rounds, off_url, on_url, key, door, client_image):
    """Give the counts, the manifest entries and, for each run with an eligible request, the engine bodies of its work requests."""
    counts, first_bodies, eligible, runs = Counter(), {}, [], []
    recorded = ((folder, run, records) for folder in rounds for run, records in run_records(folder, client_image))
    for folder, run, records in recorded:
        door.plan_calls.append([])  # The door adds the plan calls of this run.
        ordered, eligible_before = [], len(eligible)
        for body, off, on in send_run(records, off_url, on_url, key, door, counts):
            request, changed, no_call = request_hash(body), different_bodies(off, on), None in (off, on)
            compacted = changed and after_compaction(body)
            counts["work requests with different engine bodies, repeats included"] += changed
            counts["of these, after a compaction"] += compacted
            if not no_call:
                ordered.append({"request": request, "off": off, "on": on})
            if request in first_bodies:  # A repeated request counts one time, with its first engine bodies.
                counts["repeated requests with other engine bodies"] += first_bodies[request] != request_hash([off, on])
                continue
            first_bodies[request] = request_hash([off, on])
            counts[WORK_REQUESTS] += 1
            counts[NO_ENGINE_CALL] += no_call
            counts["eligible"] += changed
            counts["eligible after a compaction"] += compacted
            if changed:
                eligible.append({"request": request, "round": str(folder), "run": run, "off": off, "on": on})
        if len(eligible) > eligible_before:
            runs.append({"round": str(folder), "run": run, "requests": ordered})
    return counts, eligible, runs


def write_new(path, rows):
    """Write a private file, never over an existing one. Give its SHA-256."""
    with path.open("x", encoding="utf-8") as out:
        out.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select(rounds, launcher, engine, manifest, switch, client_image, bodies):
    if (switch in BODIES_SWITCHES) != (bodies is not None):
        raise InputError(f"--bodies and --switch {' or '.join(BODIES_SWITCHES)} go together")
    if not any(row["client_image"]["id"] == client_image
               for folder in rounds for row in screen.read_jsonl(folder / "runs.jsonl", "run rows")):
        raise InputError(f"no run of the given rounds has the client image {client_image}")
    key = secrets.token_hex(16)
    door = ThreadingHTTPServer(("127.0.0.1", 0), Door)
    door.bodies, door.recorded_reply = [], ""
    door.engine, door.plan_calls = engine, []  # one list of plan calls for each run
    threading.Thread(target=door.serve_forever, daemon=True).start()
    door_url = f"http://127.0.0.1:{door.server_port}"
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp)
        off_path, on_path = logs / "off.log", logs / "on.log"
        with off_path.open("w") as off_log, on_path.open("w") as on_log:
            off, off_url = start_launcher(launcher, engine, door_url, logs / "off", switch, False, key, off_log)
            on, on_url = start_launcher(launcher, engine, door_url, logs / "on", switch, True, key, on_log)
            try:
                if switch in SESSION_SWITCHES:
                    counts, eligible, runs = compare_sessions(rounds, off_url, on_url, key, door, client_image)
                else:
                    counts, eligible = compare_positions(rounds, off_url, on_url, key, door.bodies, switch, client_image)
            finally:
                for process in (off, on):
                    process.terminate()
                    process.wait()
                door.shutdown()
                door.server_close()
        outcomes = stage_outcomes(on_path, "mask")
        packets = stage_outcomes(on_path, "compiled_prompt")
        plans = stage_outcomes(on_path, "plan_element")
        all_outcomes = (outcomes + packets + stage_outcomes(off_path, "mask")
                        + stage_outcomes(off_path, "compiled_prompt"))
    if not_counted := all_outcomes["count_failed"] + all_outcomes["engine_unavailable"]:
        raise InputError(f"the engine did not count the tokens of {not_counted} requests")
    if faults := sum(plans[name] for name in PLAN_FAULTS):
        raise InputError(f"the engine failed in {faults} requests that need a plan")
    manifest_hash = write_new(manifest, eligible)
    for name in (WORK_REQUESTS, NO_ENGINE_CALL, "eligible"):
        print(f"{name}: {counts[name]}")
    print("masking outcomes: " + ", ".join(f"{name} {n}" for name, n in sorted(outcomes.items())))
    print(f"manifest SHA-256: {manifest_hash}")
    if switch in SESSION_SWITCHES:
        for name in ("client requests sent", "with no recorded reply",
                     "work requests with different engine bodies, repeats included", "of these, after a compaction",
                     "repeated requests with other engine bodies", "eligible after a compaction"):
            print(f"{name}: {counts[name]}")
        print("compiled_prompt outcomes: " + ", ".join(f"{name} {n}" for name, n in sorted(packets.items())))
        print(f"runs with an eligible request: {len(runs)}")
    if switch in BODIES_SWITCHES:
        print(f"bodies SHA-256: {write_new(bodies, runs)}")
    if switch == PLAN_ELEMENT:
        print("plan_element outcomes: " + ", ".join(f"{name} {n}" for name, n in sorted(plans.items())))
        print("\n".join(plan_call_counts(door.plan_calls)))


def plan_call_counts(plan_calls):
    """The number, the tokens and the time of the plan calls. No line holds text of a plan."""
    calls = [call for run_calls in plan_calls for call in run_calls]
    lines = [f"plan calls: {len(calls)}"]
    if calls:
        tokens = [read_reply(call["reply"])[0]["completion_tokens"] for call in calls]
        seconds = [call["elapsed_s"] for call in calls]
        lines += [f"generated tokens of a plan call: median {statistics.median(tokens):g}, maximum {max(tokens)}",
                  f"seconds of a plan call: median {statistics.median(seconds):.3f}, maximum {max(seconds):.3f}"]
    runs = Counter(len(run_calls) for run_calls in plan_calls)
    return lines + [f"runs with {number} plan calls: {runs[number]}" for number in sorted(runs)]


def read_manifest(path):
    return {entry["request"]: entry for entry in screen.read_jsonl(path, "manifest")}


def registered_pairs(requests):
    """The pairs of the draw rule in run order: (request, seed, switch on first). Empty below 40 requests."""
    ordered = sorted(requests)
    if len(ordered) < MINIMUM:
        return []
    if len(ordered) > SAMPLE:
        ordered = sorted(random.Random(SEED).sample(ordered, SAMPLE))
    seeds = range(12, 16) if len(ordered) >= FEW else range(12, 20)
    pairs = [(request, seed) for request in ordered for seed in seeds]
    return [(request, seed, k % 2 == 1) for k, (request, seed) in enumerate(pairs)]


def replay(engine, body, seed):
    """Send one engine body with the seed and at most the registered output limit. Give the status, the raw reply and the seconds."""
    sent = dict(json.loads(body), seed=seed)
    if "max_completion_tokens" in sent:  # The requests of one output limit round ask for 12,288 tokens.
        sent["max_completion_tokens"] = min(sent["max_completion_tokens"], OUTPUT_LIMIT)
    request = urllib.request.Request(f"{engine}/v1/chat/completions", data=json.dumps(sent, ensure_ascii=False).encode(),
                                     headers={"Content-Type": JSON_TYPE})
    started = time.monotonic()
    try:
        with OPEN(request, timeout=1800) as reply:
            status, raw = reply.status, reply.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    return {"status": status, "reply": raw.decode(errors="replace"), "elapsed_s": round(time.monotonic() - started, 3)}


def run(manifest, engine, rows, minutes, switch):
    """Replay the open pairs of the draw in order. Start no pair after the given minutes."""
    entries = read_manifest(manifest)
    pairs = registered_pairs(entries)
    done = {(row["request"], row["seed"]) for row in screen.read_jsonl(rows, "replay rows")} if rows.exists() else set()
    stop = time.monotonic() + minutes * 60
    replayed = 0
    with rows.open("a", encoding="utf-8") as out:
        for request, seed, on_first in pairs:
            if (request, seed) in done:
                continue
            if time.monotonic() >= stop:
                break
            pair = []
            for on in (on_first, not on_first):
                clear_engine(engine, "")
                body = entries[request]["on" if on else "off"]
                pair.append({"request": request, "seed": seed, switch: on, **replay(engine, body, seed)})
            out.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in pair))  # Both rows, or none.
            out.flush()
            replayed += 1
    print(f"pairs of the draw: {len(pairs)}")
    print(f"pairs replayed now: {replayed}")
    print(f"pairs still open: {len(pairs) - len(done) - replayed}")


def invalid_reply(row, tools):
    """An engine error, or a reply without a finish reason, is an invalid reply."""
    if row["status"] != 200:
        return True
    _, finish, _ = read_reply(row["reply"])
    return not finish or screen.reply_counts(row["reply"], finish, tools)[0]


def paired_invalid(entries, pairs, rows, switch):
    """Check the rows against the draw. Give the invalid flag of each (request, switch on, seed)."""
    drawn = {(request, seed) for request, seed, _ in pairs}
    invalid = {}
    for row in rows:
        key = (row["request"], row[switch], row["seed"])
        if (row["request"], row["seed"]) not in drawn:
            raise InputError("a row for a request or a seed that the draw rule does not give")
        if key in invalid:
            raise InputError("a second row for the same request, position and seed")
        invalid[key] = invalid_reply(row, json.loads(entries[row["request"]]["off"])["tools"])
    if any((request, not on, seed) not in invalid for request, on, seed in invalid):
        raise InputError("a row with no pair")
    return invalid


def bootstrap_bounds(differences, runs):
    """5th and 95th percentile of the estimate over 10,000 resamples of the recorded runs."""
    clusters = defaultdict(list)
    for request, difference in differences.items():
        clusters[runs[request]].append(difference)
    ordered = [clusters[run] for run in sorted(clusters)]
    draw = random.Random(SEED)
    means = []
    for _ in range(DRAWS):
        chosen = [difference for cluster in draw.choices(ordered, k=len(ordered)) for difference in cluster]
        means.append(sum(chosen) / len(chosen))
    means.sort()
    return means[499], means[9499]  # the 500th and the 9,500th of the 10,000 sorted means


def cost_table(rows, switch):
    """Information only: the prompt tokens and the elapsed time of each position. No rule reads them."""
    lines = ["| Position | Prompt tokens | Elapsed seconds |", COUNT_COLUMNS]
    for position, on in (("off", False), ("on", True)):
        chosen = [row for row in rows if row[switch] == on]
        tokens = sum(read_reply(row["reply"])[0].get("prompt_tokens", 0) for row in chosen)
        lines.append(f"| {switch} {position} | {tokens} | {sum(row['elapsed_s'] for row in chosen):.1f} |")
    return lines


def call_key(function):
    """The tool name and the arguments. Equal arguments can have different spaces, so they compare as JSON."""
    try:
        return function["name"], json.dumps(json.loads(function["arguments"] or "{}"), sort_keys=True)
    except ValueError:
        return function["name"], function["arguments"]


def call_table(entries, rows, switch):
    """Information only: the repeated calls and the replies without a tool call of each position. No rule reads them.

    A repeated call is equal to a tool call in the "off" body of its request. An engine error is not a reply."""
    lines = ["| Position | Repeated calls | Replies without a tool call |", COUNT_COLUMNS]
    for position, on in (("off", False), ("on", True)):
        repeated = without_call = 0
        for row in rows:
            if row[switch] != on or row["status"] != 200:
                continue
            messages = json.loads(entries[row["request"]]["off"])["messages"]
            earlier = {call_key(call["function"]) for message in messages for call in message.get("tool_calls") or []}
            calls = reply_calls(row["reply"])
            repeated += sum(call_key(call) in earlier for call in calls)
            without_call += not calls
        lines.append(f"| {switch} {position} | {repeated} | {without_call} |")
    return lines


def score(manifest, rows, switch):
    entries = read_manifest(manifest)
    pairs = registered_pairs(entries)
    if not pairs:
        return f"Eligible requests: {len(entries)}. The rule needs {MINIMUM} for a replay.\n\nINCONCLUSIVE"
    replayed = screen.read_jsonl(rows, "replay rows")
    invalid = paired_invalid(entries, pairs, replayed, switch)
    lines = ["| Position | Replies | Invalid first replies |", COUNT_COLUMNS]
    for position in (False, True):
        flags = [flag for (_, on, _), flag in invalid.items() if on == position]
        lines.append(f"| {switch} {'on' if position else 'off'} | {len(flags)} | {sum(flags)} |")
    if switch in (SHORT_TOOL_VIEW, *SESSION_SWITCHES):
        lines += ["", *cost_table(replayed, switch)]
    if switch == PLAN_ELEMENT:
        lines += ["", *call_table(entries, replayed, switch)]
    missing = len(pairs) - len(invalid) // 2
    if missing:
        return "\n".join(lines) + f"\n\n{missing} pairs of the draw have no rows. The GPU cap stopped the run.\n\nINCONCLUSIVE"
    seeds = defaultdict(list)
    for (request, on, seed), flag in invalid.items():
        if on:
            seeds[request].append(flag - invalid[request, False, seed])
    differences = {request: sum(values) / len(values) for request, values in seeds.items()}
    runs = {request: (entries[request]["round"], entries[request]["run"]) for request in differences}
    estimate = sum(differences.values()) / len(differences)
    lower, upper = bootstrap_bounds(differences, runs)
    if lower > 0:  # HARM also when the upper bound is below the margin
        outcome = "HARM"
    elif upper < MARGIN:
        outcome = "NO HARM"
    else:
        outcome = "INCONCLUSIVE"
    lines += ["", "| Requests | Runs | Estimate | Lower bound | Upper bound |", "| ---: | ---: | ---: | ---: | ---: |",
              f"| {len(differences)} | {len(set(runs.values()))} | {estimate:+.4f} | {lower:+.4f} | {upper:+.4f} |",
              "", outcome]
    return "\n".join(lines)


def time_call(engine, body):
    """Send one engine body for one output token. Give what the engine reports, with None for a value that it does not give."""
    row = replay(engine, json.dumps(dict(json.loads(body), max_completion_tokens=1, id_slot=TIME_SLOT)), TIME_SEED)
    usage = read_reply(row["reply"])[0] if row["status"] == 200 else {}
    with OPEN(f"{engine}/slots", timeout=60) as reply:
        newest = max(json.load(reply), key=lambda slot: slot.get("id_task", -1))  # The slot with the newest task did this call.
    return {"elapsed_s": row["elapsed_s"], "prompt_tokens": whole_count(usage.get("prompt_tokens")),
            "reused_tokens": whole_count((usage.get("prompt_tokens_details") or {}).get("cached_tokens")), "slot": newest["id"]}


def time_runs(bodies, engine, rows, minutes, switch, without):
    """Send the work requests of each open run of the draw in their order, one position after the other.

    With the rows file "without" of an earlier time replay, use all runs that are not in it, and make no draw.
    The prompt cache stays between the requests of one position. Start no run after the given minutes."""
    runs = {(entry["round"], entry["run"]): entry["requests"] for entry in screen.read_jsonl(bodies, "ordered bodies")}
    drawn = sorted(runs)
    if without:
        earlier = {(row["round"], row["run"]) for row in screen.read_jsonl(without, "earlier time rows")}
        drawn = [run for run in drawn if run not in earlier]
    elif len(drawn) > TIMED_RUNS:
        drawn = sorted(random.Random(SEED).sample(drawn, TIMED_RUNS))
    timed = screen.read_jsonl(rows, "time rows") if rows.exists() else []
    done = {(row["round"], row["run"]) for row in timed}
    stop = time.monotonic() + minutes * 60
    with rows.open("a", encoding="utf-8") as out:
        for k, (round_name, run_name) in enumerate(drawn):
            if (round_name, run_name) in done:
                continue
            if time.monotonic() >= stop:
                break
            requests = runs[round_name, run_name]
            row = {"round": round_name, "run": run_name,
                   # True for each request that the switch changes. The stored rows of the first time replay have this name.
                   "compiled": [different_bodies(request["off"], request["on"]) for request in requests]}
            for position in ("off", "on") if k % 2 == 0 else ("on", "off"):
                clear_engine(engine, "")
                row[position] = [time_call(engine, request[position]) for request in requests]
            out.write(json.dumps(row) + "\n")  # The complete run, or nothing.
            out.flush()
            timed.append(row)
    print(f"runs of the draw: {len(drawn)}")
    print(f"runs still open: {len(drawn) - len(timed)}")
    print("\n".join(time_table(timed, switch)))


def time_table(rows, switch):
    """Information only. A run with a missing value or with another slot is incomplete, and only the first line counts it."""
    complete = [row for row in rows if all(None not in call.values() and call["slot"] == TIME_SLOT
                                           for call in row["off"] + row["on"])]
    pairs = [(off, on) for row in complete for compiled, off, on in zip(row["compiled"], row["off"], row["on"]) if compiled]
    lines = [f"incomplete runs: {len(rows) - len(complete)}"]
    if not pairs:
        return lines
    lines += [f"pairs with {BODIES_SWITCHES[switch]}: {len(pairs)}, from {len(complete)} runs", "",
              "| Position | Median seconds | Median reused tokens | Total seconds of the runs |", "| --- | ---: | ---: | ---: |"]
    for position, calls in zip(("off", "on"), zip(*pairs)):
        seconds = statistics.median(call["elapsed_s"] for call in calls)
        reused = statistics.median(call["reused_tokens"] for call in calls)
        total = sum(call["elapsed_s"] for row in complete for call in row[position])
        lines.append(f"| {switch} {position} | {seconds:.3f} | {reused:.0f} | {total:.1f} |")
    difference = statistics.median(on["elapsed_s"] - off["elapsed_s"] for off, on in pairs)
    return lines + ["", f"median of the paired differences, on minus off: {difference:+.3f} seconds"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="find the eligible requests and write the manifest")
    selecting.add_argument("--launcher", type=Path, required=True, help="the launcher, built from the candidate")
    selecting.add_argument("--engine", required=True, help="engine URL for the token counts and the plan calls")
    selecting.add_argument("--manifest", type=Path, required=True, help="new file")
    selecting.add_argument("--bodies", type=Path, help=f"new file for the ordered bodies, only with --switch {' or '.join(BODIES_SWITCHES)}")
    selecting.add_argument("--client-image", default=screen.CLIENT, help="image ID of the client in the run rows")
    selecting.add_argument("rounds", type=Path, nargs="+", help="round folders of the sample rule")
    running = commands.add_parser("run", help="replay the open pairs of the draw")
    running.add_argument("--manifest", type=Path, required=True)
    running.add_argument("--engine", required=True)
    running.add_argument("--rows", type=Path, required=True)
    running.add_argument("--minutes", type=float, required=True,
                         help="start no pair after this time: the end of the booking or of the GPU cap, if earlier")
    scoring = commands.add_parser("score", help="print the result tables and the outcome")
    scoring.add_argument("--manifest", type=Path, required=True)
    scoring.add_argument("--rows", type=Path, required=True)
    for command in (selecting, running, scoring):
        command.add_argument("--switch", choices=SWITCHES, default=MASKING, help="the switch under test")
    timing = commands.add_parser("time", help="measure the seconds of both positions with the prompt cache")
    timing.add_argument("--switch", choices=BODIES_SWITCHES, default=COMPILED_PROMPT, help="the switch under test")
    timing.add_argument("--bodies", type=Path, required=True, help="the ordered bodies of select")
    timing.add_argument("--engine", required=True)
    timing.add_argument("--rows", type=Path, required=True)
    timing.add_argument("--minutes", type=float, required=True, help="start no run after this time")
    timing.add_argument("--without", type=Path, help="rows file of an earlier time replay: measure all runs that are not in it")
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.rounds, args.launcher, args.engine.rstrip("/"), args.manifest, args.switch, args.client_image, args.bodies)
        elif args.command == "run":
            run(args.manifest, args.engine.rstrip("/"), args.rows, args.minutes, args.switch)
        elif args.command == "time":
            time_runs(args.bodies, args.engine.rstrip("/"), args.rows, args.minutes, args.switch, args.without)
        else:
            print(score(args.manifest, args.rows, args.switch))
    except InputError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"refused: malformed or missing evidence ({type(error).__name__})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
