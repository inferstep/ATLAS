"""Replay the client requests that a masking switch changes, with the switch off and on, and score them.

  masking_replay.py select [--tuned] [--client-image ID] --launcher BIN --engine URL --manifest FILE ROUND [ROUND ...]
  masking_replay.py run --manifest FILE --engine URL --rows FILE --minutes N
  masking_replay.py score --manifest FILE --rows FILE

docs/reports/4.0/product-masking-replay.md registers the rules for the switch Masking.
docs/reports/4.0/tuned-masking-replay.md registers them for the switch MaskingTuned (--tuned).
The manifest and the rows hold private request text, so the script prints only counts, hashes and the result tables.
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
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

import masking_screen as screen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0 import clear_engine
from phase0_relay import OPEN, read_reply, refusal_reply

SEED = 831          # the random draws of the sample and of the bootstrap
SAMPLE = 150        # more eligible requests: a fixed sample of this many
FEW = 75            # fewer eligible requests: seeds 12 to 19, not 12 to 15
MINIMUM = 40        # fewer eligible requests: no replay, INCONCLUSIVE
DRAWS = 10_000      # bootstrap resamples of the recorded runs
MARGIN = 0.05       # NO HARM needs an upper bound below this
KEY_ENV = "PHASE0_API_KEY"  # the client key of the launcher
InputError = screen.InputError


def request_hash(body):
    """SHA-256 of the recorded client body in canonical JSON: sorted keys, no spaces, UTF-8."""
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def client_requests(folder, client_image):
    """(run, User-Agent, body) of each client work request of the round with tools and more than 3 tool results."""
    for row in screen.read_jsonl(folder / "runs.jsonl", "run rows"):
        if row["client_image"]["id"] != client_image:
            continue
        for record in screen.read_jsonl(folder / row["requests_file"], "request records"):
            if record["kind"] != "work":
                continue
            body = record["body"]
            results = sum(message.get("role") == "tool" for message in body["messages"])
            if body.get("tools") and results > 3:
                yield row["run"], record["headers"]["User-Agent"], body


class Door(BaseHTTPRequestHandler):
    """The model route of the launcher: keep each engine body and end the turn with a short final reply."""

    def log_message(self, format, *args):
        pass  # The script prints counts only.

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.bodies.append(body)
        kind, reply = refusal_reply(json.loads(body).get("stream") is True)
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


def start_launcher(binary, engine, door, data, switches, key, log):
    """Start the launcher in one switch position. Give the process and the URL of its endpoint."""
    argv = [str(binary), "-listen", "127.0.0.1:0", "-door", door, "-engine", engine, "-data", str(data), *switches]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=log, text=True, env={**os.environ, KEY_ENV: key})
    launch = process.stdout.readline()  # The launch record. The endpoint is ready when it appears.
    if not launch:
        process.wait()
        raise InputError("the launcher stopped before it was ready")
    port = json.loads(launch)["listen"].rsplit(":", 1)[1]
    return process, f"http://127.0.0.1:{port}"


def engine_body(url, key, user_agent, body, bodies):
    """Send one client body to the launcher. Give the body that it sent to the model, or None."""
    bodies.clear()
    request = urllib.request.Request(f"{url}/v1/chat/completions", data=json.dumps(body, ensure_ascii=False).encode(),
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                              "User-Agent": user_agent})  # The launcher recognizes the client by it.
    try:
        with OPEN(request, timeout=600) as reply:
            reply.read()
    except urllib.error.HTTPError as error:
        error.read()  # The launcher refused the request, so the door has no body.
    if len(bodies) > 1:
        raise InputError("the launcher made more than one model call for one request")
    return bodies[0].decode() if bodies else None


def mask_outcomes(log):
    """Count the outcomes of the masking rule in the JSON log of the launcher."""
    outcomes = Counter()
    for line in log.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line) if line.startswith("{") else {}
        if entry.get("stage") == "mask":
            outcomes[entry["outcome"]] += 1
    return outcomes


def compare_positions(rounds, client_image, off_url, on_url, key, bodies):
    """Send each distinct request to both launchers. Give the counts and the manifest entries."""
    counts, seen, eligible = Counter(), set(), []
    for folder in rounds:
        for run, user_agent, body in client_requests(folder, client_image):
            request = request_hash(body)
            if request in seen:
                continue
            seen.add(request)
            counts["client work requests"] += 1
            off = engine_body(off_url, key, user_agent, body, bodies)
            on = engine_body(on_url, key, user_agent, body, bodies)
            if off is None or on is None:
                counts["no engine call"] += 1
            elif json.loads(off) != json.loads(on):
                counts["eligible"] += 1
                eligible.append({"request": request, "round": str(folder), "run": run, "off": off, "on": on})
    return counts, eligible


def select(rounds, client_image, tuned, launcher, engine, manifest):
    if not any(row["client_image"]["id"] == client_image
               for folder in rounds for row in screen.read_jsonl(folder / "runs.jsonl", "run rows")):
        raise InputError(f"no run of the given rounds has the client image {client_image}")
    off_switches, on_switches = ["-masking=false"], ["-masking=true"]
    if tuned:
        off_switches, on_switches = ["-masking=true"], ["-masking=true", "-masking-tuned=true"]
    key = secrets.token_hex(16)
    door = ThreadingHTTPServer(("127.0.0.1", 0), Door)
    door.bodies = []
    threading.Thread(target=door.serve_forever, daemon=True).start()
    door_url = f"http://127.0.0.1:{door.server_port}"
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp)
        with (logs / "off.log").open("w") as off_log, (logs / "on.log").open("w") as on_log:
            off, off_url = start_launcher(launcher, engine, door_url, logs / "off", off_switches, key, off_log)
            on, on_url = start_launcher(launcher, engine, door_url, logs / "on", on_switches, key, on_log)
            try:
                counts, eligible = compare_positions(rounds, client_image, off_url, on_url, key, door.bodies)
            finally:
                for process in (off, on):
                    process.terminate()
                    process.wait()
                door.shutdown()
                door.server_close()
        outcomes = mask_outcomes(logs / "on.log")
        both = outcomes + mask_outcomes(logs / "off.log")
    if not_counted := both["count_failed"] + both["engine_unavailable"]:
        raise InputError(f"the engine did not count the tokens of {not_counted} requests")
    with manifest.open("x", encoding="utf-8") as out:  # A manifest is never replaced.
        out.write("".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in eligible))
    for name in ("client work requests", "no engine call", "eligible"):
        print(f"{name}: {counts[name]}")
    print("masking outcomes: " + ", ".join(f"{name} {n}" for name, n in sorted(outcomes.items())))
    print(f"manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


def read_manifest(path):
    return {entry["request"]: entry for entry in screen.read_jsonl(path, "manifest")}


def registered_pairs(requests):
    """The pairs of the draw rule in run order: (request, seed, masking first). Empty below 40 requests."""
    ordered = sorted(requests)
    if len(ordered) < MINIMUM:
        return []
    if len(ordered) > SAMPLE:
        ordered = sorted(random.Random(SEED).sample(ordered, SAMPLE))
    seeds = range(12, 16) if len(ordered) >= FEW else range(12, 20)
    pairs = [(request, seed) for request in ordered for seed in seeds]
    return [(request, seed, k % 2 == 1) for k, (request, seed) in enumerate(pairs)]


def replay(engine, body, seed):
    """Send one engine body with only the seed added. Give the status, the raw reply and the seconds."""
    sent = dict(json.loads(body), seed=seed)
    request = urllib.request.Request(f"{engine}/v1/chat/completions", data=json.dumps(sent, ensure_ascii=False).encode(),
                                     headers={"Content-Type": "application/json"})
    started = time.monotonic()
    try:
        with OPEN(request, timeout=1800) as reply:
            status, raw = reply.status, reply.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    return {"status": status, "reply": raw.decode(errors="replace"), "elapsed_s": round(time.monotonic() - started, 3)}


def run(manifest, engine, rows, minutes):
    """Replay the open pairs of the draw in order. Start no pair after the given minutes."""
    entries = read_manifest(manifest)
    pairs = registered_pairs(entries)
    done = {(row["request"], row["seed"]) for row in screen.read_jsonl(rows, "replay rows")} if rows.exists() else set()
    stop = time.monotonic() + minutes * 60
    replayed = 0
    with rows.open("a", encoding="utf-8") as out:
        for request, seed, masking_first in pairs:
            if (request, seed) in done:
                continue
            if time.monotonic() >= stop:
                break
            pair = []
            for masking in (masking_first, not masking_first):
                clear_engine(engine, "")
                body = entries[request]["on" if masking else "off"]
                pair.append({"request": request, "seed": seed, "masking": masking, **replay(engine, body, seed)})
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


def paired_invalid(entries, pairs, rows):
    """Check the rows against the draw. Give the invalid flag of each (request, masking, seed)."""
    drawn = {(request, seed) for request, seed, _ in pairs}
    invalid = {}
    for row in rows:
        key = (row["request"], row["masking"], row["seed"])
        if (row["request"], row["seed"]) not in drawn:
            raise InputError("a row for a request or a seed that the draw rule does not give")
        if key in invalid:
            raise InputError("a second row for the same request, position and seed")
        invalid[key] = invalid_reply(row, json.loads(entries[row["request"]]["off"])["tools"])
    if any((request, not masking, seed) not in invalid for request, masking, seed in invalid):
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


def score(manifest, rows):
    entries = read_manifest(manifest)
    pairs = registered_pairs(entries)
    if not pairs:
        return f"Eligible requests: {len(entries)}. The rule needs {MINIMUM} for a replay.\n\nINCONCLUSIVE"
    invalid = paired_invalid(entries, pairs, screen.read_jsonl(rows, "replay rows"))
    lines = ["| Position | Replies | Invalid first replies |", "| --- | ---: | ---: |"]
    for masking in (False, True):
        flags = [flag for (_, on, _), flag in invalid.items() if on == masking]
        lines.append(f"| masking {'on' if masking else 'off'} | {len(flags)} | {sum(flags)} |")
    missing = len(pairs) - len(invalid) // 2
    if missing:
        return "\n".join(lines) + f"\n\n{missing} pairs of the draw have no rows. The GPU cap stopped the run.\n\nINCONCLUSIVE"
    seeds = defaultdict(list)
    for (request, masking, seed), flag in invalid.items():
        if masking:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="find the eligible requests and write the manifest")
    selecting.add_argument("--launcher", type=Path, required=True, help="the launcher, built from the candidate")
    selecting.add_argument("--engine", required=True, help="engine URL for the token counts")
    selecting.add_argument("--manifest", type=Path, required=True, help="new file")
    selecting.add_argument("--tuned", action="store_true",
                           help="compare MaskingTuned off and on, with Masking on in both positions")
    selecting.add_argument("--client-image", default=screen.CLIENT,
                           help="ID of the client image of the runs (default: the image of the screen registration)")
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
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.rounds, args.client_image, args.tuned, args.launcher, args.engine.rstrip("/"), args.manifest)
        elif args.command == "run":
            run(args.manifest, args.engine.rstrip("/"), args.rows, args.minutes)
        else:
            print(score(args.manifest, args.rows))
    except InputError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"refused: malformed or missing evidence ({type(error).__name__})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
