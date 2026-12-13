"""Count the endpoint status lines in the reasoning that the client sends back.

When the engine is silent, the endpoint writes a line "ATLAS: <status>" into the reasoning of its reply.
The client stores the reply and sends it back, so the engine input of two equal runs can differ.
The script reads the two arm folders of a private round and prints counts only.
"""
from __future__ import annotations  # the development server runs Python 3.9

import argparse
from pathlib import Path
import re
import sys

from client_results import reply_messages
from masking_screen import request_pairs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import InputError, read_jsonl

STATUS_LINE = re.compile(r"\nATLAS: ([^\n]*)\n")  # the form in which the endpoint writes a status line
WAITING = r"waiting for engine, \d+ s"
COPIED_LINE = re.compile("ATLAS: " + WAITING)  # the engine wrote the line itself, with or without line breaks
SILENCE_SECONDS = 15  # the endpoint writes a status line after each 15 s without engine output


def reasoning(reply):
    return "".join(message.get("reasoning_content") or "" for _, message in reply_messages(reply))


def count_replies(pairs, counts):
    """Compare each reply that the endpoint sent to the client with the engine reply behind it."""
    for client, engine in pairs:
        if engine is None:  # the endpoint refused the request before the engine
            continue
        from_endpoint, from_engine = reasoning(client["reply"]), reasoning(engine["reply"])
        lines = STATUS_LINE.findall(from_endpoint)
        counts["engine replies"] += 1
        counts["status lines"] += len(lines)
        counts["status lines of the form 'waiting for engine, N s'"] += sum(
            bool(re.fullmatch(WAITING, line)) for line in lines)
        counts["engine replies that hold a status line in the reasoning of the engine"] += bool(
            COPIED_LINE.search(from_engine))
        if from_endpoint != from_engine:
            counts["client replies with reasoning that differs from the engine reasoning"] += 1
            counts["of these, with an engine time of 15 s or more"] += engine["elapsed_s"] >= SILENCE_SECONDS
            counts["of these, equal after removal of the status lines"] += (
                STATUS_LINE.sub("", from_endpoint) == from_engine)


def count_sent_back(pairs, counts):
    """Compare the assistant reasoning in the client requests with the replies that the endpoint sent."""
    endpoint_replies = {reasoning(client["reply"]) for client, _ in pairs}
    counted_places = set()  # the client sends each history message again in each later request
    for client, _ in pairs:
        for index, message in enumerate(client["body"]["messages"]):
            place = client["session"], index
            if message["role"] != "assistant" or place in counted_places:
                continue
            counted_places.add(place)
            text = message.get("reasoning_content")
            if text:
                counts["sent-back assistant reasoning texts"] += 1
                counts["of these, equal to an endpoint reply"] += text in endpoint_replies


def count_arm(folder):
    counts = {
        "engine replies": 0,
        "client replies with reasoning that differs from the engine reasoning": 0,
        "of these, with an engine time of 15 s or more": 0,
        "of these, equal after removal of the status lines": 0,
        "status lines": 0,
        "status lines of the form 'waiting for engine, N s'": 0,
        "sent-back assistant reasoning texts": 0,
        "of these, equal to an endpoint reply": 0,
        "engine replies that hold a status line in the reasoning of the engine": 0,
    }
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        records = read_jsonl(folder / row["requests_file"], "relay recording")
        pairs = list(request_pairs(records, row))
        count_replies(pairs, counts)
        count_sent_back(pairs, counts)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("off", type=Path, help="the arm folder with the mechanism off")
    parser.add_argument("on", type=Path, help="the arm folder with the mechanism on")
    args = parser.parse_args()
    try:
        arms = [("off", count_arm(args.off)), ("on", count_arm(args.on))]
    except InputError as error:
        print(f"INCONCLUSIVE: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("INCONCLUSIVE: malformed or missing evidence", file=sys.stderr)
        return 2
    for label, counts in arms:
        print(f"arm {label}")
        for name, count in counts.items():
            print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
