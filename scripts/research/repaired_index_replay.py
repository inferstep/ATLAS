"""Select the unused requests for the harm test of the repaired session index, and score that test with two measures.

docs/reports/4.0/session-index-repaired-replay.md is the registration. It has the sample, the measures and the rule.

  repaired_index_replay.py select --first-manifest FILE --used-rows FILE [FILE ...] --held-manifest FILE --manifest NEW.jsonl
  repaired_index_replay.py score --manifest FILE --rows FILE

"masking_replay.py select --switch session-rank" writes the first manifest, and "masking_replay.py run" makes the calls.
select leaves out each request that an earlier replay used, and each copy of another request.
It also leaves out each request where the switch changes the number of messages, not only the text of the packet.
score prints the table of the replies, the two estimates with their bounds and the outcome.

The manifests and the rows hold private request text, so the script prints only counts, hashes and the result tables.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from masking_replay import (MARGIN, MINIMUM, InputError, bootstrap_bounds, paired_invalid, read_manifest, read_reply,
                            registered_pairs, request_hash, screen, write_new)
from region_text_replay import LONG, region_section

SWITCH = "session-rank"  # the name of the switch in the rows of masking_replay.py
CURRENT_REQUEST = "# The current request of the user\n"  # compiler.go writes this heading when the packet holds the request


def without_call_ids(messages):
    """The client messages without the identifiers of the tool calls. Two runs with the same text have other identifiers."""
    plain = []
    for message in messages:
        message = {name: value for name, value in message.items() if name != "tool_call_id"}
        if message.get("tool_calls"):
            message["tool_calls"] = [{name: value for name, value in call.items() if name != "id"} for call in message["tool_calls"]]
        plain.append(message)
    return plain


def message_hashes(rounds):
    """For each stored work request of the round folders: the hash of its body, and the hash of its messages without identifiers."""
    hashes = {}
    for folder in rounds:
        for row in screen.read_jsonl(folder / "runs.jsonl", "run rows"):
            for record in screen.read_jsonl(folder / row["requests_file"], "request records"):
                if record["kind"] == "work":
                    body = record["body"]
                    hashes[request_hash(body)] = request_hash(without_call_ids(body["messages"]))
    return hashes


def check_bodies(off, regions):
    """Stop when the two bodies differ in more than one region section, or when the packet holds the current request."""
    packet, _, _ = region_section(off, regions)
    if CURRENT_REQUEST in off["messages"][packet]["content"]:
        raise InputError("the packet of a request holds the current request of the user")


def select(first_manifest, used_rows, held_manifest, manifest):
    eligible = read_manifest(first_manifest)
    used = {row["request"] for path in used_rows for row in screen.read_jsonl(path, "rows of an earlier replay")}
    rounds = list(dict.fromkeys(entry["round"] for entry in eligible.values()))
    messages = message_hashes([Path(name) for name in rounds])
    if not used <= set(messages):
        raise InputError("a used request is not in the round folders, so no comparison with its messages is possible")

    used_messages = {messages[request] for request in used}
    kept, kept_messages, left_out = [], set(), Counter()
    for request, entry in eligible.items():  # The order of the first manifest: the round folders, then their runs.
        off, regions = json.loads(entry["off"]), json.loads(entry["on"])
        if request in used:
            left_out["used"] += 1
        elif messages[request] in used_messages:
            left_out["copy of a used request"] += 1
        elif messages[request] in kept_messages:
            left_out["copy of a kept request"] += 1
        elif len(off["messages"]) != len(regions["messages"]):
            # With the regions, the held packet did not fit, so the endpoint made a new packet from more messages.
            left_out["new packet"] += 1
        else:
            check_bodies(off, regions)
            kept.append(entry)
            kept_messages.add(messages[request])

    kept_by_round = Counter(entry["round"] for entry in kept)
    run_names = {entry["run"] for entry in kept}
    used_names = {entry["run"] for request, entry in eligible.items() if request in used}
    held_draw = {request for request, _, _ in registered_pairs(read_manifest(held_manifest))}
    print(f"eligible requests: {len(eligible)}")
    print(f"used requests left out: {left_out['used']}")
    print(f"copies of a used request left out: {left_out['copy of a used request']}")
    print(f"copies of a kept request left out: {left_out['copy of a kept request']}")
    print(f"requests with a new packet left out: {left_out['new packet']}")
    print(f"kept requests: {len(kept)}")
    for name in rounds:
        print(f"kept requests of {Path(name).parent.name}/{Path(name).name}: {kept_by_round[name]}")
    print(f"runs: {len({(entry['round'], entry['run']) for entry in kept})}")
    print(f"run names: {len(run_names)}")
    print(f"run names that also have a used request: {len(run_names & used_names)}")
    print(f"kept requests in the draw of the held manifest: {sum(entry['request'] in held_draw for entry in kept)}")
    print(f"pairs of the draw: {len(registered_pairs(entry['request'] for entry in kept))}")
    print(f"manifest SHA-256: {write_new(manifest, kept)}")


def long_reply(row):
    """The engine reports the generated tokens. An engine error, or a reply without a finish reason, is not a long reply."""
    if row["status"] != 200:
        return False
    usage, finish, _ = read_reply(row["reply"])
    return bool(finish) and usage["completion_tokens"] >= LONG


def request_differences(flags, pairs):
    """For each request, the mean over its seeds of the flag with the switch on minus the flag with the switch off."""
    seeds = {}
    for request, seed, _ in pairs:
        seeds.setdefault(request, []).append(flags[request, True, seed] - flags[request, False, seed])
    return {request: sum(values) / len(values) for request, values in seeds.items()}


def outcome(bounds):
    """The registered rule for the (lower, upper) bounds of the two measures. HARM comes first."""
    if any(lower > 0 for lower, _ in bounds):
        return "HARM"
    return "NO HARM" if all(upper < MARGIN for _, upper in bounds) else "INCONCLUSIVE"


def score(manifest, rows):
    entries = read_manifest(manifest)
    pairs = registered_pairs(entries)
    if not pairs:
        return f"Kept requests: {len(entries)}. The rule needs {MINIMUM} for a replay.\n\nINCONCLUSIVE"
    replayed = screen.read_jsonl(rows, "replay rows")
    invalid = paired_invalid(entries, pairs, replayed, SWITCH)  # It refuses a second row, a row with no pair and a row outside the draw.
    long = {(row["request"], row[SWITCH], row["seed"]): long_reply(row) for row in replayed}
    lines = [f"| Position | Replies | Invalid first replies | Replies of {LONG} or more tokens |", "| --- | ---: | ---: | ---: |"]
    for name, position in (("off", False), ("on", True)):
        calls = [call for call in invalid if call[1] == position]
        lines.append(f"| {SWITCH} {name} | {len(calls)} | {sum(invalid[call] for call in calls)} | {sum(long[call] for call in calls)} |")
    if missing := len(pairs) - len(invalid) // 2:
        return "\n".join(lines) + f"\n\n{missing} pairs of the draw have no rows.\n\nINCONCLUSIVE"

    run_names = {request: entry["run"] for request, entry in entries.items()}  # One name in two folders is one unit of the bootstrap.
    lines += ["", "| Measure | Estimate | Lower bound | Upper bound |", "| --- | ---: | ---: | ---: |"]
    bounds = []
    for name, flags in (("Invalid first reply", invalid), ("Long reply", long)):
        differences = request_differences(flags, pairs)
        lower, upper = bootstrap_bounds(differences, run_names)
        lines.append(f"| {name} | {sum(differences.values()) / len(differences):+.4f} | {lower:+.4f} | {upper:+.4f} |")
        bounds.append((lower, upper))
    return "\n".join([*lines, "", outcome(bounds)])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="leave out the used requests and the copies")
    selecting.add_argument("--first-manifest", type=Path, required=True, help='the manifest of "masking_replay.py select"')
    selecting.add_argument("--used-rows", type=Path, nargs="+", required=True, help="the rows files of the earlier replays")
    selecting.add_argument("--held-manifest", type=Path, required=True,
                           help="the manifest of the held compiled prompt, only to count the requests that its draw also has")
    scoring = commands.add_parser("score", help="print the result tables and the outcome")
    scoring.add_argument("--rows", type=Path, required=True, help='the rows of "masking_replay.py run"')
    for command in (selecting, scoring):
        command.add_argument("--manifest", type=Path, required=True, help="the kept requests. select writes a new file.")
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.first_manifest, args.used_rows, args.held_manifest, args.manifest)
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
