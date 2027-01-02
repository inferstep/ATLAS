"""Find where the two runs of a pair first differ, in the exact requests that the engine got. It prints totals only.

A pair is two runs of one task with one seed. docs/reports/4.0/client-errors-and-arm-parity.md defines each term and
holds the result.

Usage: python3 pair_first_difference.py BASE NEW
BASE and NEW are output folders of scripts/eval/phase0.py with the file runs.jsonl. Run it with Python 3.13.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from statistics import mean

from endpoint_differences import reply_content  # It also makes the modules of scripts/eval available.
from level_1_against_bare import read_call
from phase0_compare import delivered, read_jsonl, table_header, table_row
from phase0_relay import ENGINE_CALL

# These texts are in services/proxy/internal/modeltext/modeltext.go.
REPAIR_START = "Correct only the failed form."
REMOVED_RESULT = "[result removed: "
CUT_REASONING = "Reasoning of the cut reply (continue from where it stopped):"


def model_calls(records):
    """Give the calls of the engine with tools. An endpoint arm has its own record for each of them."""
    has_endpoint = any(record["kind"] == ENGINE_CALL for record in records)
    return [record for record in records
            if record["body"].get("tools") and (record["kind"] == ENGINE_CALL if has_endpoint else "call" in record)]


def is_repair(call):
    return (call["body"]["messages"][-1].get("content") or "").startswith(REPAIR_START)


def without_call_ids(message):
    """Leave out the call identifiers: the client makes them, and the chat template does not show them to the model."""
    message = {name: value for name, value in message.items() if name != "tool_call_id"}
    if message.get("tool_calls"):
        message["tool_calls"] = [call["function"] for call in message["tool_calls"]]
    return message


def reply_of(call):
    """Give what the model wrote, or why there is no reply."""
    return reply_content(call["reply"]) if call.get("status") == 200 else (call.get("status"), call.get("refused"))


def text_difference(old, new):
    """Name the difference of two messages without their reasoning."""
    if old["role"] != new["role"]:
        return "another order of messages"
    if REMOVED_RESULT in json.dumps(new) and REMOVED_RESULT not in json.dumps(old):
        return "old result removed by masking"
    if CUT_REASONING in json.dumps(new) and CUT_REASONING not in json.dumps(old):
        return "returned reasoning of a cut reply"
    if old["role"] != "tool":
        return f"{old['role']} message"
    only_digits = without_digits(old["content"]) == without_digits(new["content"])
    return "tool result, only digits differ" if only_digits else "tool result"


def message_difference(base, new):
    """Name the first difference of two message lists, or give None. An end white space of returned reasoning is the
    weakest difference, so it has the name only when nothing else differs."""
    only_white_space = False
    for old, other in zip(base, new):
        old, other = without_call_ids(old), without_call_ids(other)
        if old == other:
            continue
        reasoning, other_reasoning = (message.pop("reasoning_content", None) or "" for message in (old, other))
        if old != other:
            return text_difference(old, other)
        if reasoning.rstrip() != other_reasoning.rstrip():
            return "returned reasoning"
        only_white_space = True
    if len(base) != len(new):
        return "number of messages"
    return "end white space of returned reasoning" if only_white_space else None


def without_digits(content):
    return "".join(character for character in json.dumps(content) if not character.isdigit())


def first_difference(base, new):
    """Give (kind, position of the call) of the first difference of two lists of model calls."""
    for position, (old, other) in enumerate(zip(base, new)):
        if is_repair(old) != is_repair(other):
            return "form repair in one run only", position
        difference = message_difference(old["body"]["messages"], other["body"]["messages"])
        if difference and difference != "end white space of returned reasoning":
            return f"request: {difference}", position
        if reply_of(old) != reply_of(other):
            if old.get("status") != other.get("status"):
                return "reply: one call has no reply", position
            return f"reply, the requests differ in: {difference or 'nothing'}", position
    return ("no difference" if len(base) == len(new) else "one run ended first"), min(len(base), len(new))


def other_fields(call):
    return {name: json.dumps(value) for name, value in call["body"].items() if name != "messages"}


def title_call(records):
    return next((record for record in records if "call" in record and not record["body"].get("tools")), None)


def reused_tokens(call):
    """Give the prompt tokens that the engine took from its cache."""
    found = read_call(call, ())
    return found.prompt - found.read


def compare(paths):
    """Compare one pair of request files."""
    base, new = (read_jsonl(path, "request file") for path in paths)
    fields = Counter()
    for name, old, other in (("first call", model_calls(base)[0], model_calls(new)[0]),
                             ("title call", title_call(base), title_call(new))):
        if old and other:
            old, other = other_fields(old), other_fields(other)
            fields.update((name, field, old.get(field, "none")[:40], other.get(field, "none")[:40])
                          for field in old | other if old.get(field) != other.get(field))
    first, other_first = model_calls(base)[0], model_calls(new)[0]
    fields["first call", "reused prompt tokens", reused_tokens(first), reused_tokens(other_first)] += 1
    kind, position = first_difference(model_calls(base), model_calls(new))
    if kind.startswith("reply, "):
        tokens = [model_calls(records)[position].get("prompt_tokens") for records in (base, new)]
        fields[kind, "prompt tokens", "", f"{tokens[1] - tokens[0]:+d}"] += 1
    if kind == "reply, the requests differ in: nothing":
        slot, other_slot = (model_calls(records)[position]["body"].get("id_slot", "none") for records in (base, new))
        fields[kind, "slot", slot, other_slot] += 1
        title, other_title = title_call(base), title_call(new)
        same_title = title and other_title and reply_of(title) == reply_of(other_title)
        fields[kind, "title reply", "", "equal" if same_title else "different"] += 1
    return (kind, position), fields


def read_rows(folder):
    return {(row["task"], row["seed"]): row for row in read_jsonl(folder / "runs.jsonl", "runs file")}


def seed_correlation(outcomes):
    """Give the correlation of the delivery in the two runs of a pair, around the delivery rate of the task in each arm.

    outcomes holds (task, delivered in the base run, delivered in the new run). Zero says that an equal seed makes the
    two runs no more alike than two runs of this task with different seeds.
    """
    tasks = {}
    for task, *pair in outcomes:
        tasks.setdefault(task, []).append(pair)
    both = base_square = new_square = 0
    for pairs in tasks.values():
        base_mean, new_mean = (mean(values) for values in zip(*pairs))
        for base, new in pairs:
            both += (base - base_mean) * (new - new_mean)
            base_square += (base - base_mean) ** 2
            new_square += (new - new_mean) ** 2
    return both / (base_square * new_square) ** 0.5


def main():
    folders = [Path(folder) for folder in sys.argv[1:3]]
    base, new = map(read_rows, folders)
    keys = sorted(base.keys() & new.keys())
    files = [(folders[0] / base[key]["requests_file"], folders[1] / new[key]["requests_file"]) for key in keys]
    with ProcessPoolExecutor(3, mp_context=get_context("fork")) as pool:
        results = list(pool.map(compare, files))

    print(f"### First difference of {len(keys)} pairs\n")
    table_header(["First difference", "Pairs", "Delivered in both", "Base only", "New only", "In no run",
                  "Position of the model call: pairs"])
    for kind, _ in Counter(kind for (kind, _), _ in results).most_common():
        chosen = [(key, position) for key, ((name, position), _) in zip(keys, results) if name == kind]
        outcomes = Counter((delivered(base[key]), delivered(new[key])) for key, _ in chosen)
        positions = Counter(position + 1 for _, position in chosen)
        table_row([kind, len(chosen), *(outcomes[pair] for pair in ((True, True), (True, False), (False, True),
                                                                   (False, False))),
                   ", ".join(f"{position}: {number}" for position, number in sorted(positions.items()))])

    correlation = seed_correlation([(key[0], delivered(base[key]), delivered(new[key])) for key in keys])
    print(f"\nCorrelation of the delivery in the two runs of a pair, around the rate of the task: {correlation:+.3f}")

    print("\n### Other fields of the first calls, and prompt tokens at the first different reply\n")
    table_header(["Call", "Field", "Base", "New", "Pairs"])
    for names, number in sum((fields for _, fields in results), Counter()).most_common():
        table_row([*names, number])


if __name__ == "__main__":
    main()
