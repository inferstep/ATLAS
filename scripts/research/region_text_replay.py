"""Search for the cause of the longer thinking with the old regions of the session index, with three request bodies.

docs/reports/4.0/session-index-invalid-replies.md is the registration. It has the sample, the arms and the rule.

  region_text_replay.py select --first-manifest FILE --engine URL --manifest NEW.jsonl
  region_text_replay.py run --manifest FILE --engine URL --rows FILE.jsonl --minutes N
  region_text_replay.py score --manifest FILE --rows FILE

select draws requests that the first replay did not use, and writes the three bodies of each one.
run sends the open requests of the manifest to the engine. A stopped run continues with the same command.
score prints the result tables and the outcome.

The manifest and the rows hold private request text, so the script prints only counts, hashes and the result tables.
"""
import argparse
from itertools import permutations
import json
from pathlib import Path
import random
import re
import sys
import time
import urllib.request

from client_results import reply_messages
from masking_replay import (JSON_TYPE, OPEN, InputError, bootstrap_bounds, clear_engine, invalid_reply, read_manifest,
                            read_reply, registered_pairs, replay, screen, write_new)

ARMS = ("off", "regions", "neutral")
ORDERS = list(permutations(ARMS))  # The six orders of the arms. The requests and seeds take them in turn.
SAMPLE = 150              # requests of the draw
DRAW_SEED = 1515          # the random draw of the requests
ENGINE_SEEDS = (12, 13)   # the engine seeds of each request
TOKEN_LIMIT = 16          # the largest permitted difference between the prompts of "neutral" and "regions"
LONG, LESS_LONG = 2000, 1000  # generated tokens: the limit of the main measure, and the limit for information
LOOP_UNIT = 20            # the smallest unit of an exact loop, in characters
HEADING = "# Old parts of this session\n"
LICENSE_WORDS = re.findall(r"\S+\s*", (Path(__file__).resolve().parents[2] / "LICENSE").read_text(encoding="utf-8"))


def region_section(off, regions):
    """Give (message number, start, end) of the region section. Without this section, the two bodies must be equal."""
    places = [number for number, message in enumerate(regions["messages"]) if HEADING in (message["content"] or "")]
    if len(places) != 1 or regions["messages"][places[0]]["content"].count(HEADING) != 1:
        raise InputError("a request has not exactly one region section")
    number = places[0]
    text = regions["messages"][number]["content"]
    start = text.index(HEADING)
    # The section is all that "regions" has more than "off". The comparison below proves it.
    end = start + len(text) - len(off["messages"][number]["content"] or "")
    if with_content(regions, number, text[:start] + text[end:]) != off:
        raise InputError('a "regions" body without its region section is not equal to its "off" body')
    return number, start, end


def with_content(body, number, content):
    """A copy of the body with another content in one message."""
    messages = list(body["messages"])
    messages[number] = {**messages[number], "content": content}
    return {**body, "messages": messages}


def neutral_section(words):
    """The heading of the regions and one block with the first words of the LICENSE file. A long block repeats the file."""
    text = "".join(LICENSE_WORDS[n % len(LICENSE_WORDS)] for n in range(words)).rstrip()
    return f'{HEADING}The file "LICENSE" of the ATLAS repository:\n```\n{text}\n```\n\n'


def ask_engine(url, value):
    request = urllib.request.Request(url, data=json.dumps(value).encode(), headers={"Content-Type": JSON_TYPE})
    with OPEN(request, timeout=60) as reply:
        return json.load(reply)


def prompt_tokens(engine, body):
    """The prompt tokens of a body, with the template and the tokenizer of the engine. The engine writes no reply."""
    prompt = ask_engine(f"{engine}/apply-template", {"messages": body["messages"], "tools": body["tools"]})["prompt"]
    return len(ask_engine(f"{engine}/tokenize", {"content": prompt})["tokens"])


def fit_neutral(engine, off, regions):
    """Give the "neutral" body, its prompt tokens and the prompt tokens of "regions"."""
    number, start, end = region_section(off, regions)
    text = regions["messages"][number]["content"]
    wanted = prompt_tokens(engine, regions)
    fewest, most = 0, wanted  # A word has one token or more.
    while fewest <= most:
        words = (fewest + most) // 2
        neutral = with_content(regions, number, text[:start] + neutral_section(words) + text[end:])
        tokens = prompt_tokens(engine, neutral)
        if abs(tokens - wanted) <= TOKEN_LIMIT:
            return neutral, tokens, wanted
        if tokens < wanted:
            fewest = words + 1
        else:
            most = words - 1
    raise InputError(f'the prompts of "neutral" and "regions" differ by more than {TOKEN_LIMIT} tokens')


def select(first_manifest, engine, manifest):
    eligible = read_manifest(first_manifest)
    first_sample = {request for request, _, _ in registered_pairs(eligible)}
    unused = sorted(set(eligible) - first_sample)
    drawn = sorted(random.Random(DRAW_SEED).sample(unused, SAMPLE))
    rows, differences, prompts = [], [], []
    for request in drawn:
        entry = eligible[request]
        neutral, tokens, wanted = fit_neutral(engine, json.loads(entry["off"]), json.loads(entry["on"]))
        rows.append({"request": request, "round": entry["round"], "run": entry["run"],
                     "off": entry["off"], "regions": entry["on"], "neutral": json.dumps(neutral, ensure_ascii=False)})
        differences.append(abs(tokens - wanted))
        prompts += [tokens, wanted]
    runs = {(row["round"], row["run"]) for row in rows}
    first_runs = {(eligible[request]["round"], eligible[request]["run"]) for request in first_sample}
    print(f"eligible requests: {len(eligible)}")
    print(f"requests that the first replay did not use: {len(unused)}")
    print(f"requests of the draw: {len(rows)}, from {len(runs)} runs")
    print(f"runs that also have a request in the first sample: {len(runs & first_runs)}")
    print(f'largest difference between the prompts of "neutral" and "regions": {max(differences)} tokens')
    print(f"longest prompt: {max(prompts)} tokens")
    print(f"manifest SHA-256: {write_new(manifest, rows)}")


def registered_calls(entries):
    """The calls in their order: (request, seed, order of the three arms)."""
    pairs = [(request, seed) for request in sorted(entries) for seed in ENGINE_SEEDS]
    return [(request, seed, ORDERS[n % len(ORDERS)]) for n, (request, seed) in enumerate(pairs)]


def run(manifest, engine, rows, minutes):
    """Replay the open requests and seeds in order. Start none after the given minutes."""
    entries = read_manifest(manifest)
    calls = registered_calls(entries)
    done = {(row["request"], row["seed"]) for row in screen.read_jsonl(rows, "replay rows")} if rows.exists() else set()
    stop = time.monotonic() + minutes * 60
    replayed = 0
    with rows.open("a", encoding="utf-8") as out:
        for request, seed, arms in calls:
            if (request, seed) in done:
                continue
            if time.monotonic() >= stop:
                break
            replies = []
            for arm in arms:
                clear_engine(engine, "")
                replies.append({"request": request, "seed": seed, "arm": arm, **replay(engine, entries[request][arm], seed)})
            if any(row["status"] != 200 for row in replies):  # An engine error has no generated tokens to count.
                raise InputError("the engine gave an error, so this request and seed stay open")
            out.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in replies))  # All three rows, or none.
            out.flush()
            replayed += 1
    print(f"requests and seeds of the draw: {len(calls)}")
    print(f"replayed now: {replayed}")
    print(f"still open: {len(calls) - len(done) - replayed}")


def exact_loop(reply, finish):
    """At the output limit, the thinking ends with one unit three or more times, one directly after the other."""
    thinking = "".join(message.get("reasoning_content") or "" for _, message in reply_messages(reply))
    return finish == "length" and any(thinking.endswith(thinking[-unit:] * 3)
                                      for unit in range(LOOP_UNIT, len(thinking) // 3 + 1))


def measure(row, tools):
    usage, finish, _ = read_reply(row["reply"])
    tokens = usage["completion_tokens"]
    return {"long": tokens >= LONG, "less long": tokens >= LESS_LONG, "invalid": invalid_reply(row, tools),
            "loop": exact_loop(row["reply"], finish), "prompt tokens": usage["prompt_tokens"]}


def outcome(repeated, text, length):
    """The registered rule. Each value tells if the lower bound of one difference is more than 0."""
    if not repeated:
        return "NOT REPEATED: the test names no cause"
    causes = [name for name, shown in (("the text of the regions", text), ("the longer prompt", length)) if shown]
    return f"CAUSE: {' and '.join(causes)}" if causes else "NOT SEPARATED: the test does not separate the causes"


def score(manifest, rows):
    entries = read_manifest(manifest)
    drawn = {(request, seed, arm) for request, seed, arms in registered_calls(entries) for arm in arms}
    replayed = screen.read_jsonl(rows, "replay rows")
    measures = {(row["request"], row["seed"], row["arm"]): measure(row, json.loads(entries[row["request"]]["off"])["tools"])
                for row in replayed}
    if len(measures) != len(replayed) or not set(measures) <= drawn:
        raise InputError("a second row for the same call, or a row that the draw does not give")
    columns = ("long", "less long", "invalid", "loop", "prompt tokens")
    lines = [f"| Arm | Replies | {LONG} or more tokens | {LESS_LONG} or more tokens | Invalid | Exact loops | Prompt tokens |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm in ARMS:
        chosen = [values for (_, _, name), values in measures.items() if name == arm]
        totals = [str(sum(values[column] for values in chosen)) for column in columns]
        lines.append(f"| {arm} | {len(chosen)} | {' | '.join(totals)} |")
    if missing := len(drawn) - len(measures):
        return "\n".join(lines) + f"\n\n{missing} replies of the draw are open.\n\nNO RESULT"

    runs = {request: (entry["round"], entry["run"]) for request, entry in entries.items()}
    lines += ["", "| Difference | Estimate | Lower bound | Upper bound |", "| --- | ---: | ---: | ---: |"]
    above_zero = []
    for arm, other in (("regions", "off"), ("regions", "neutral"), ("neutral", "off")):
        differences = {request: sum(measures[request, seed, arm]["long"] - measures[request, seed, other]["long"]
                                    for seed in ENGINE_SEEDS) / len(ENGINE_SEEDS) for request in entries}
        lower, upper = bootstrap_bounds(differences, runs)
        lines.append(f"| {arm} minus {other} | {sum(differences.values()) / len(differences):+.4f} | {lower:+.4f} | {upper:+.4f} |")
        above_zero.append(lower > 0)
    return "\n".join([*lines, "", outcome(*above_zero)])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="draw the requests and write the three bodies of each one")
    selecting.add_argument("--first-manifest", type=Path, required=True, help="the manifest of the first replay")
    running = commands.add_parser("run", help="replay the open requests and seeds")
    running.add_argument("--minutes", type=float, required=True, help="start no request and seed after this time")
    scoring = commands.add_parser("score", help="print the result tables and the outcome")
    for command in (selecting, running, scoring):
        command.add_argument("--manifest", type=Path, required=True, help="the three bodies. select writes a new file.")
    for command in (selecting, running):
        command.add_argument("--engine", required=True, help="engine URL")
    for command in (running, scoring):
        command.add_argument("--rows", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.first_manifest, args.engine.rstrip("/"), args.manifest)
        elif args.command == "run":
            run(args.manifest, args.engine.rstrip("/"), args.rows, args.minutes)
        else:
            print(score(args.manifest, args.rows))
    except InputError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, LookupError, TypeError) as error:
        print(f"refused: malformed or missing evidence ({type(error).__name__})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
