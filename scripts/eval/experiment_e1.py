#!/usr/bin/env python3
"""Replay the E-1 calibration against llama-server, or render its numeric records."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.request import Request, urlopen


DATA = Path(__file__).resolve().parents[2] / "docs/reports/4.0/data/experiment-e1"
VALID, MALFORMED, TEXT_ONLY = 1, 2, 3


def read_sessions(folder):
    manifest = (folder / "runs.jsonl").read_bytes()
    print("Calibration manifest SHA-256:", hashlib.sha256(manifest).hexdigest(), flush=True)
    sessions = []
    for line in manifest.splitlines():
        run = json.loads(line)
        name = Path(run["requests_file"])
        if name.parent != Path("requests") or name.stem != run["run"] or name.suffix != ".jsonl":
            raise ValueError("Invalid request file in the calibration manifest")
        with (folder / name).open(encoding="utf-8") as stream:
            rows = map(json.loads, stream)
            sessions.append([row["body"] for row in rows if row["kind"] == "work"])
    return sessions


def strided(rows, count):
    if len(rows) < count:
        raise ValueError("Too few calibration records for the sample")
    return [rows[i * len(rows) // count] for i in range(count)]


def select(sessions):
    requests = [body for session in sessions for body in session]
    eligible = [session[:10] for session in sessions if len(session) >= 10]
    return strided(requests, 200), strided(eligible, 5)


# The recorded tools use this subset of JSON Schema. Reject other constraints
# before replay so that a new schema cannot silently inflate the parse rate.
KEYWORDS = {
    "type", "description", "properties", "required", "additionalProperties", "items",
    "enum", "minimum", "maximum", "exclusiveMinimum", "minLength", "pattern", "minItems",
}
TYPES = {
    "boolean": (bool,), "string": (str,), "object": (dict,), "array": (list,),
    "integer": (int, float), "number": (int, float),
}


def check_schema(schema):
    if schema.keys() - KEYWORDS or schema.get("type") not in TYPES:
        raise ValueError("Unsupported tool schema in the calibration")
    if type(schema.get("additionalProperties", True)) is not bool:
        raise ValueError("Unsupported additionalProperties schema")
    for child in schema.get("properties", {}).values():
        check_schema(child)
    if "items" in schema:
        check_schema(schema["items"])


def matches_object(value, schema):
    props = schema.get("properties", {})
    if not set(schema.get("required", [])) <= value.keys():
        return False
    if not schema.get("additionalProperties", True) and value.keys() - props.keys():
        return False
    return all(matches(value[k], props[k]) for k in value.keys() & props.keys())


def matches_number(value, schema):
    if type(value) is float and not math.isfinite(value):
        return False
    if schema["type"] == "integer" and type(value) is float and not value.is_integer():
        return False
    return schema.get("minimum", -math.inf) <= value <= schema.get("maximum", math.inf) and (
        value > schema.get("exclusiveMinimum", -math.inf))


def matches(value, schema):
    kind = schema["type"]
    if type(value) not in TYPES[kind]:
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if kind == "object":
        return matches_object(value, schema)
    if kind == "array":
        return len(value) >= schema.get("minItems", 0) and (
            "items" not in schema or all(matches(v, schema["items"]) for v in value))
    if kind == "string":
        return len(value) >= schema.get("minLength", 0) and re.search(schema.get("pattern", ""), value) is not None
    if kind == "boolean":
        return True
    return matches_number(value, schema)


def reject_constant(_):
    raise ValueError("Non-JSON number")


def valid_call(call, schemas):
    if not isinstance(call, dict) or call.get("type") != "function":
        return False
    function = call.get("function")
    if not isinstance(function, dict) or not isinstance(function.get("name"), str):
        return False
    schema = schemas.get(function["name"])
    arguments = function.get("arguments")
    if schema is None or not isinstance(arguments, str):
        return False
    try:
        value = json.loads(arguments, parse_constant=reject_constant)
    except ValueError:
        return False
    return matches(value, schema)


def classify(reply, schemas):
    choice, = reply["choices"]
    calls = choice["message"].get("tool_calls")
    if calls is None or calls == []:
        return TEXT_ONLY
    if isinstance(calls, list) and any(valid_call(call, schemas) for call in calls):
        return VALID
    return MALFORMED


def cache_counts(reply):
    total = reply["usage"]["prompt_tokens"]
    timings = reply["timings"]
    processed = timings["prompt_n"]
    counts = {"prompt_tokens": total, "prompt_n": processed}
    if "cache_n" in timings:
        counts["cache_n"] = timings["cache_n"]
    if any(type(n) is not int or n < 0 for n in counts.values()) or total == 0:
        raise ValueError("Invalid engine token counts")
    counts["reused"] = counts.get("cache_n", max(0, total - processed))
    if counts["reused"] > total:
        raise ValueError("Cached token count exceeds the prompt length")
    return counts


def complete(url, body):
    request = Request(url.rstrip("/") + "/v1/chat/completions", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request) as response:
        return json.load(response)


def replay(sessions, send, step=None, workers=1):
    requests, sample = select(sessions)
    if step != 2:
        yield from parse_records(requests, send, workers)
    if step != 1:
        yield from cache_records(sample, send)


def parse_records(requests, send, workers):
    for body in requests:
        for tool in body["tools"]:
            check_schema(tool["function"]["parameters"])

    def parse(body):
        schemas = {t["function"]["name"]: t["function"]["parameters"] for t in body["tools"]}
        request = dict(body, stream=False, temperature=0, seed=1)
        request.pop("stream_options", None)
        return classify(send(request), schemas)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, outcome in enumerate(pool.map(parse, requests), 1):
            yield {"step": 1, "sample": i, "outcome": outcome}


def cache_records(sample, send):
    for i, session in enumerate(sample, 1):
        for turn, body in enumerate(session, 1):
            request = dict(body, stream=False, temperature=0, seed=1, id_slot=0, cache_prompt=True, max_tokens=1)
            request.pop("max_completion_tokens", None)
            request.pop("stream_options", None)
            yield {"step": 2, "session": i, "turn": turn, **cache_counts(send(request))}


def read_results(path):
    with path.open(encoding="utf-8") as stream:
        rows = list(map(json.loads, stream))
    if any(not isinstance(row, dict) or any(type(v) is not int for v in row.values()) for row in rows):
        raise ValueError("Expected numeric E-1 records")
    replies = 200
    if rows and rows[-1].keys() == {"unmeasured"}:
        missing = rows.pop()["unmeasured"]
        if not 1 <= missing <= 200:
            raise ValueError("Invalid number of unmeasured replies")
        replies -= missing
    if len(rows) != replies + 50:
        raise ValueError("Expected 200 replies and 50 cache records with integer fields")
    parse_rows, cache_rows = rows[:replies], rows[replies:]
    for i, row in enumerate(parse_rows, 1):
        if row != {"step": 1, "sample": i, "outcome": row["outcome"]} or row["outcome"] not in (1, 2, 3):
            raise ValueError("Invalid parse record")
    for i, row in enumerate(cache_rows):
        session, turn = divmod(i, 10)
        counts = cache_counts({"usage": row, "timings": row})
        if row != {"step": 2, "session": session + 1, "turn": turn + 1, **counts}:
            raise ValueError("Invalid cache record")
    return parse_rows, cache_rows


def cache_summary(pin, session, turns):
    total = sum(r["prompt_tokens"] for r in turns)
    processed = sum(r["prompt_n"] for r in turns)
    measured = [r["cache_n"] for r in turns if "cache_n" in r]
    native = str(sum(measured)) if measured else "—"
    reused = sum(r["reused"] for r in turns)
    return (f"| {pin} | {session} | {total} | {processed} | {native} | {len(measured)}/{len(turns)} "
            f"| {reused} | {reused / total:.4%} |")


def render(paths):
    if not paths:
        raise ValueError("No E-1 result files")
    rates = ["| Pin | Valid | Malformed | Text only | Unmeasured | Valid / recorded replies |",
             "|---|---:|---:|---:|---:|---:|"]
    cache = ["| Pin | Session | Prompt tokens | prompt_n | cache_n | Turns with cache_n | Reused | Reuse ratio |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for path in sorted(paths):
        parse_rows, cache_rows = read_results(path)
        counts = Counter(row["outcome"] for row in parse_rows)
        n = len(parse_rows)
        rate = f"{counts[VALID]}/{n} ({counts[VALID] / n:.1%})" if n else "—"
        rates.append(f"| {path.stem} | {counts[VALID]} | {counts[MALFORMED]} | {counts[TEXT_ONLY]} "
                     f"| {200 - n} | {rate} |")
        turns = [row for row in cache_rows if row["turn"] > 1]
        for session in range(1, 6):
            cache.append(cache_summary(path.stem, session, [r for r in turns if r["session"] == session]))
        cache.append(cache_summary(path.stem, "All", turns))
    return "\n".join([*rates, "", *cache])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--render", action="store_true", help="render the result tables from --data")
    mode.add_argument("--calibration", type=Path, help="private directory containing runs.jsonl and requests/")
    parser.add_argument("--data", type=Path, default=DATA, help="directory of sanitized JSONL files to render")
    parser.add_argument("--url", help="base URL of the running llama-server")
    parser.add_argument("--step", type=int, choices=(1, 2), help="run only the parse (1) or cache (2) sample")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1, help="concurrent parse requests")
    parser.add_argument("--output", type=Path, help="new numeric JSONL file for one pin")
    args = parser.parse_args()
    if args.render:
        print(render(sorted(args.data.glob("*.jsonl"))))
        return
    if not args.url or not args.output:
        parser.error("replay requires --url and --output")
    sessions = read_sessions(args.calibration)
    with args.output.open("x", encoding="utf-8") as stream:
        for row in replay(sessions, lambda body: complete(args.url, body), args.step, args.workers):
            print(json.dumps(row, separators=(",", ":")), file=stream, flush=True)


if __name__ == "__main__":
    main()
