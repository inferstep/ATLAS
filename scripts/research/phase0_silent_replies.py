"""Count the silent replies of a Phase 0 record folder, and replay one recorded request with fixed sampler seeds.

A reply is a recorded request with a count of generated tokens. A silent reply is a reply with SILENT_SECONDS
or more between two stream events. The time of a stream event is its "created" field, in full seconds.

Usage: python3 phase0_silent_replies.py --self-check
       python3 phase0_silent_replies.py --count RECORD_FOLDER
       python3 phase0_silent_replies.py --replay REQUESTS_FILE REQUEST_NUMBER OUT_FOLDER [RECORDED_SEED]

--replay reads the address of the engine from PHASE0_ENGINE_URL and its key from PHASE0_API_KEY.
For each seed it sends two requests: the recorded request (the delivered stream), and the prompt of that
request on the plain completion route (the raw output). It writes each pair to OUT_FOLDER.
The harness relay adds the seed of the run to a model call, and the record does not keep it. When the engine
got that seed, give it as RECORDED_SEED: the replay then starts with it.
"""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

# The frozen rule of a silent reply. Do not change it after a replay.
SILENT_SECONDS = 30
# The frozen seeds of a replay. The replay of a request stops at its first valid silent pair.
SEEDS = (1, 2, 3, 4, 5)
# The keys of the counts and of the report row that more than one function uses.
SILENT_REPLIES = "silent replies"
TOOL_CALL = "tool call"
VALID_PAIR = "valid pair"
# The key of the count of the raw pieces that hold only spaces.
SPACES_ONLY = "(spaces only)"


def frames(reply):
    return [json.loads(line[5:]) for line in reply.splitlines() if line.startswith("data: {")]


def longest_pause(stream):
    times = [frame["created"] for frame in stream]
    return max((later - earlier for earlier, later in zip(times, times[1:])), default=0)


def delivered_parts(stream):
    """The delivered text of a stream as (kind, text) parts, in the order of arrival."""
    for frame in stream:
        for choice in frame.get("choices", []):
            delta = choice["delta"]
            if delta.get("reasoning_content"):
                yield "reasoning", delta["reasoning_content"]
            if delta.get("content"):
                yield "text", delta["content"]
            for call in delta.get("tool_calls") or []:
                function = call.get("function", {})
                yield TOOL_CALL, function.get("name", "") + function.get("arguments", "")


def count_run(request_rows, totals):
    """Add the replies of one run to the totals of its arm."""
    silent_before = totals[SILENT_REPLIES]
    for line in request_rows:
        row = json.loads(line)
        tokens = row.get("completion_tokens")
        if tokens is None:
            continue
        silent = longest_pause(frames(row["reply"])) >= SILENT_SECONDS
        totals["replies"] += 1
        totals["generated tokens"] += tokens
        totals[SILENT_REPLIES] += silent
        totals["tokens in silent replies"] += tokens * silent
    totals["runs"] += 1
    totals["runs with a silent reply"] += totals[SILENT_REPLIES] > silent_before


def count(folder):
    """The totals of each arm of a record folder."""
    arms = {}
    with (folder / "runs.jsonl").open(encoding="utf-8") as runs:
        for line in runs:
            run = json.loads(line)
            totals = arms.setdefault(run["arm"], Counter())
            with (folder / "requests" / f"{run['run']}.jsonl").open(encoding="utf-8") as request_rows:
                count_run(request_rows, totals)
    return arms


def without_spaces(text):
    return "".join(text.split())


def undelivered(pieces, delivered):
    """Walk the raw token pieces along the delivered text, and count the pieces that the delivered text does not hold.

    The delivered text is the reasoning and the text. A tool call is delivered as JSON, but the raw output has the
    model's own form. So the walk counts each piece from "<|tool_call>" to "<tool_call|>" under "(tool call)".
    Both markers are included. It does not compare these pieces with the delivered text.

    The engine trims spaces around the parts of a reply, so the walk ignores spaces. A piece of spaces only is
    counted apart. The result is None when the walk does not use all of the delivered text: then the raw output
    is not the source of the delivered text, and the pieces cannot be put in a class.
    """
    text = without_spaces(delivered)
    position = 0
    missing = Counter()
    in_tool_call = False
    for piece in pieces:
        bare = without_spaces(piece)
        if piece == "<|tool_call>":
            in_tool_call = True
        if in_tool_call:
            missing["(tool call)"] += 1
            in_tool_call = piece != "<tool_call|>"
        elif piece and not bare:
            missing[SPACES_ONLY] += 1
        elif bare and text.startswith(bare, position):
            position += len(bare)
        else:
            missing[piece] += 1
    return missing if position == len(text) else None


def pair_row(pair):
    """The row of the report for one pair, and the pieces that were not delivered."""
    stream = frames(pair["delivered"])
    usage = next(frame["usage"] for frame in stream if "usage" in frame)
    parts = list(delivered_parts(stream))
    characters = Counter()
    for kind, text in parts:
        characters[kind] += len(text)
    pause = longest_pause(stream)
    row = {
        "seed": pair["seed"],
        "generated tokens, delivered request": usage["completion_tokens"],
        "generated tokens, raw request": len(pair["raw_tokens"]),
        "delivered characters": {kind: characters[kind] for kind in ("reasoning", "text", TOOL_CALL)},
        "longest pause, seconds": pause,
        "silent": pause >= SILENT_SECONDS,
        # A valid pair: the two requests have the same number of prompt tokens and of generated tokens.
        VALID_PAIR: (usage["prompt_tokens"], usage["completion_tokens"])
                      == (pair["raw_prompt_tokens"], len(pair["raw_tokens"])),
    }
    pieces = [pair["pieces"][str(token)] for token in pair["raw_tokens"]]
    return row, undelivered(pieces, "".join(text for kind, text in parts if kind != TOOL_CALL))


def post(route, body):
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["PHASE0_API_KEY"]}
    request = Request(os.environ["PHASE0_ENGINE_URL"] + route, json.dumps(body).encode(), headers)
    with urlopen(request, timeout=900) as response:
        return response.read().decode()


def replay_pair(body, seed):
    """Send the recorded request and its raw request with one seed. The only change of the recorded request is the seed."""
    delivered = post("/v1/chat/completions", dict(body, seed=seed))
    prompt = json.loads(post("/apply-template", body))["prompt"]
    raw_body = {"prompt": prompt, "seed": seed, "n_predict": body["max_completion_tokens"], "return_tokens": True}
    if "id_slot" in body:
        raw_body["id_slot"] = body["id_slot"]
    raw = json.loads(post("/completion", raw_body))
    # The plain completion route renders a marker token as empty text. The detokenize route gives its text.
    # The keys are text, as in the pair file.
    pieces = {str(token): json.loads(post("/detokenize", {"tokens": [token]}))["content"] for token in set(raw["tokens"])}
    return {"seed": seed, "delivered": delivered, "raw_text": raw["content"], "raw_tokens": raw["tokens"],
            "raw_prompt_tokens": raw["tokens_evaluated"], "raw_stop": raw.get("stop_type"), "pieces": pieces}


def replay(requests_file, number, out_folder, seeds):
    with requests_file.open(encoding="utf-8") as rows:
        bodies = [row["body"] for line in rows if (row := json.loads(line))["request"] == number]
    if len(bodies) != 1:
        raise ValueError("Expected one recorded request with this number")
    for seed in seeds:
        pair = replay_pair(bodies[0], seed)
        (out_folder / f"pair-seed-{seed}.json").write_text(json.dumps(pair), encoding="utf-8")
        row, missing = pair_row(pair)
        print(json.dumps(row))
        print("not delivered:", "not decidable" if missing is None else missing.most_common(12))
        if row["silent"] and row[VALID_PAIR]:
            break


def self_check():
    def event(second, delta):
        return "data: " + json.dumps({"created": second, "choices": [{"delta": delta}]})

    usage = "data: " + json.dumps({"created": 40, "choices": [], "usage": {"prompt_tokens": 9, "completion_tokens": 6}})
    silent = "\n".join([event(0, {"reasoning_content": "Plan"}), event(40, {"reasoning_content": " ok"}), usage])
    steady = "\n".join([event(0, {"content": "Plan"}), event(29, {"content": " ok"}), "data: [DONE]"])
    assert longest_pause(frames(silent)) == 40
    assert longest_pause(frames(steady)) == 29

    # One run with one silent reply of 6 tokens, one reply with no silent pause, and one request with no token count.
    request_rows = [json.dumps({"completion_tokens": 6, "reply": silent}),
                    json.dumps({"completion_tokens": 2, "reply": steady}),
                    json.dumps({"reply": ""})]
    totals = Counter()
    count_run(request_rows, totals)
    assert totals == {"replies": 2, SILENT_REPLIES: 1, "generated tokens": 8, "tokens in silent replies": 6,
                      "runs": 1, "runs with a silent reply": 1}

    # The raw output has 6 tokens. The stream delivered 2 of them; a marker came 3 times and a line break 1 time.
    pair = {"seed": 1, "delivered": silent, "raw_tokens": [5, 7, 7, 7, 8, 6], "raw_prompt_tokens": 9,
            "pieces": {"5": "Plan", "6": " ok", "7": "<marker>", "8": "\n"}}
    row, missing = pair_row(pair)
    assert row == {"seed": 1, "generated tokens, delivered request": 6, "generated tokens, raw request": 6,
                   "delivered characters": {"reasoning": 7, "text": 0, TOOL_CALL: 0},
                   "longest pause, seconds": 40, "silent": True, VALID_PAIR: True}
    assert missing == {"<marker>": 3, SPACES_ONLY: 1}
    # A tool call is delivered as JSON, and the raw output has the model's own form: its pieces are counted apart.
    tool_stream = "\n".join([event(0, {"reasoning_content": "Plan"}),
                             event(1, {"tool_calls": [{"function": {"name": "read", "arguments": '{"path": "a"}'}}]}),
                             usage])
    tool_pair = {"seed": 1, "delivered": tool_stream, "raw_tokens": [11, 12, 13, 14, 15, 16], "raw_prompt_tokens": 9,
                 "pieces": {"11": "Plan", "12": "<|tool_call>", "13": "call:read", "14": "{path:a}",
                            "15": "<tool_call|>", "16": "\n"}}
    row, missing = pair_row(tool_pair)
    assert row[VALID_PAIR]
    assert missing == {"(tool call)": 4, SPACES_ONLY: 1}
    # A raw output with one token less is not a valid pair, and it is not the source of the delivered text.
    row, missing = pair_row(dict(pair, raw_tokens=[5, 7, 7, 7, 8]))
    assert not row[VALID_PAIR]
    assert missing is None


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
        print("Phase 0 silent reply self-check passed")
    elif len(sys.argv) == 3 and sys.argv[1] == "--count":
        for arm, totals in sorted(count(Path(sys.argv[2])).items()):
            print(f"arm {arm}: " + ", ".join(f"{name} {number}" for name, number in totals.items()))
    elif len(sys.argv) in (5, 6) and sys.argv[1] == "--replay":
        recorded_seed = tuple(int(seed) for seed in sys.argv[5:])
        # dict.fromkeys drops the repeated seeds and keeps the order, so the recorded seed runs first.
        replay(Path(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]), tuple(dict.fromkeys(recorded_seed + SEEDS)))
    else:
        sys.exit(__doc__)
