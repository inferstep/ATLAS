"""Count what the model did not get: results, reasoning and task text that masking, form repairs and client summaries
leave out. It also gives the prompt reading that masking and the returned reasoning cost. It prints totals only.

docs/reports/4.0/client-errors-and-arm-parity.md defines each term and holds the results.

Usage: python3 lost_context.py RUNS [LOG]
RUNS is an output folder of scripts/eval/phase0.py with the file runs.jsonl. LOG is the log of the endpoint; leave it
out for the arm with no endpoint. Run it with Python 3.13.
"""
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from client_errors import is_summary_request
from client_results import test_outcome, user_kind
from evidence_chain_round import LOG_FIELD
from level_1_against_bare import client_request_of, read_call
from pair_first_difference import CUT_REASONING, REMOVED_RESULT, is_repair, reply_of
from phase0_compare import delivered, read_jsonl, table_header, table_row
from phase0_relay import ENGINE_CALL

PROGRESS_LINE = re.compile(r"^ATLAS: .*$", re.MULTILINE)  # The client keeps these lines of ATLAS in its reasoning.
LONG_PROMPT = 16384  # Masking starts at this number of prompt tokens.


def read_log(path):
    """Give the mask line and the failed form checks of each client request."""
    masks, checks = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = dict(LOG_FIELD.findall(line))
        if fields.get("stage") == "mask":
            masks[fields["request_id"]] = fields
        elif " form check " in line:
            checks.setdefault(fields["request_id"], []).append(fields["check"])
    return masks, checks


def text_of(message):
    content = message.get("content") or ""
    return content if isinstance(content, str) else "".join(part.get("text", "") for part in content)


def open_turn(messages):
    """Give the messages after the last user message. The chat template shows the reasoning of these messages only."""
    last_user = max(index for index, message in enumerate(messages) if message["role"] == "user")
    return messages[last_user + 1:]


def has_reasoning(messages):
    return any(message.get("reasoning_content") for message in messages)


def newest_test_failed(texts):
    """Tell if the newest result with a test outcome is a failure."""
    outcomes = [outcome for outcome in map(test_outcome, texts) if outcome != "unknown"]
    return outcomes[-1:] == ["fail"]


def masking_losses(request, call):
    """Compare the messages of the client with the messages that the engine got."""
    found = Counter()
    pairs = list(zip(request["body"]["messages"], call["body"]["messages"]))
    results = [(text_of(old), text_of(new)) for old, new in pairs if old["role"] == "tool"]
    removed = [old for old, new in results if new.startswith(REMOVED_RESULT) and old != new]
    if removed:
        found["masking: an earlier result is removed"] = 1
        tests = [(old, new) for old, new in results if test_outcome(old) != "unknown"]
        if tests and test_outcome(tests[-1][0]) == "fail" and tests[-1][1].startswith(REMOVED_RESULT):
            found["masking: the newest test result is a failure, and it is removed"] = 1
    for old, new in pairs:
        if old["role"] in ("user", "system") and not text_of(new).startswith(text_of(old)):
            found[f"endpoint: a {old['role']} message lost text"] = 1
        reasoning, sent = ("".join(PROGRESS_LINE.sub("", message.get("reasoning_content") or "").split())
                           for message in (old, new))
        if reasoning != sent:
            found["endpoint: the reasoning of a reply that ATLAS did not deliver is removed"] = 1
    return found


def cut_reply_losses(messages):
    """Tell if the message of the client after a cut reply hides the reasoning before it."""
    last_user = max((index for index, message in enumerate(messages) if message["role"] == "user"), default=0)
    if user_kind(text_of(messages[last_user])) == "length recovery":
        before = max((index for index in range(last_user) if messages[index]["role"] == "user"), default=0)
        if has_reasoning(messages[before:last_user]):
            return Counter({"client: the message after a cut reply hides the reasoning before it": 1})
    return Counter()


def summary_losses(requests):
    """Compare the last request before each client summary with the first request after it."""
    found = Counter()
    task = text_of(next(message for message in requests[0]["body"]["messages"] if message["role"] == "user"))
    task_lines = {line.strip() for line in task.splitlines() if len(line.split()) >= 4}
    for place, request in enumerate(requests[:-1]):
        before, after = request["body"]["messages"], requests[place + 1]["body"]["messages"]
        summaries = [text_of(message) for message in after if user_kind(text_of(message)) == "checkpoint"]
        if not is_summary_request(request) or is_summary_request(requests[place + 1]) or not summaries:
            continue
        found["summary: client summaries in use"] += 1
        found["summary: the limit of the run stopped the summary request"] += "refused" in request
        kept = {text_of(message) for message in after}
        results = [text_of(message) for message in before if message["role"] == "tool"]
        found["summary: an earlier result is not in the next request"] += any(text not in kept for text in results)
        tests = [text for text in results if test_outcome(text) != "unknown"]
        found["summary: the newest test result is a failure, and it is not in the next request"] += (
            newest_test_failed(tests) and tests[-1] not in kept)
        if task not in kept:
            lines = sum(any(line in summary for summary in summaries) for line in task_lines)
            part = "each line" if lines == len(task_lines) else "some lines" if lines else "no line"
            found[f"summary: the task message is not in the next request, and the summary has {part} of it"] += 1
    return found


def repair_counts(request, calls, checks):
    """Count the repair calls of one client request, and the reasoning that the model does not see in them."""
    found = Counter()
    for first, call in zip(calls, calls[1:]):
        if not is_repair(call):
            continue
        reached = call.get("status") == 200
        found["repair: calls"] += 1
        found["repair: refused at the token limit of the run"] += call.get("refused") == "token_limit"
        found["repair: reached the engine"] += reached
        hidden = has_reasoning(open_turn(calls[0]["body"]["messages"]))
        found["repair: hides the reasoning of the open turn"] += hidden
        found["repair: reached the engine and hides the reasoning of the open turn"] += reached and hidden
        found["repair: leaves out the reasoning of the failed reply"] += bool(reply_of(first)[0])
        # The reasoning of the client's reply also holds progress lines of ATLAS, so compare the text and the tool calls.
        found["repair: the client got the repaired reply"] += reached and reply_of(call)[1:] == reply_of(request)[1:]
    if found:
        found.update(f"repair: failed check {check}" for check in checks)
    return found


def full_prompt(prompt, mask):
    """Give the group of a call, and its prompt tokens before masking."""
    if int(mask.get("masked_results", 0)) > 0:
        return "masked", int(mask["original"])
    return "not masked, long" if prompt >= LONG_PROMPT else "not masked, short", prompt


def reading_costs(calls, masks):
    """Compare the prompt tokens that the engine read with the new tokens since the call before.

    calls holds (client request, engine call) in order. A call is matched when it returns the results of the call
    before it, because then the new tokens are the growth of the prompt without the tokens of the last reply.
    """
    found = Counter()
    before = None
    for request, call in calls:
        now = read_call(call, ())
        kind, full = full_prompt(now.prompt, masks.get(request.get("request_id"), {}))
        matched = before and before[1] == "tool_calls" and call["body"]["messages"][-1]["role"] == "tool"
        if call.get("status") == 200:
            groups = [f"{kind}: all"]
            new = full - before[0] if matched else 0
            if new > 0:
                groups.append(f"{kind}: matched")
                found[f"{kind}: matched", "new"] += new
                found[f"{kind}: matched", "extra_ms"] += (now.read - new) * 1000 * now.read_s / max(now.read, 1)
            for group in groups:
                found[group, "calls"] += 1
                found[group, "read"] += now.read
                found[group, "ms"] += 1000 * now.read_s
        before = (full + now.generated, call.get("finish_reason"))
    return found


def summary_request_counts(mask):
    """Count what masking did to one request for a client summary. mask is the mask line of a client request."""
    if mask.get("compaction") != "true":
        return Counter()
    removed = int(mask["masked_results"]) > 0
    fits = int(mask["original"]) <= int(mask["budget"])
    return Counter({"requests": 1, mask["outcome"]: 1, "with removed results": removed,
                    "with removed results, and the whole request fits": removed and fits})


def read_run(folder, masks, checks, row):
    records = read_jsonl(folder / row["requests_file"], "request file")
    requests = [record for record in records if record["kind"] == "work" and "body" in record]
    sent = [record for record in records if record["kind"] == ENGINE_CALL and record["body"].get("tools")]
    lost = summary_losses(requests)
    if not sent:
        for request in requests:
            lost += cut_reply_losses(request["body"]["messages"])
        pairs = [(request, request) for request in requests]
        return delivered(row), lost, Counter(), reading_costs(pairs, {})
    with_engine = [record for record in records if "calls_before" in record]
    pairs = []
    for call in sent:
        # A call that the relay refused has no number. It is a repair, so it belongs to the same request as the call before.
        pairs.append((client_request_of(call, with_engine) if "call" in call else pairs[-1][0], call))
    summaries = Counter()
    for request in requests:
        calls = [call for owner, call in pairs if owner is request]
        if not calls:
            continue
        lost += cut_reply_losses(calls[0]["body"]["messages"])
        lost += masking_losses(request, calls[0])
        lost += repair_counts(request, calls, checks.get(request.get("request_id"), ()))
        lost["endpoint: the cut reasoning is returned"] += CUT_REASONING in json.dumps(calls[0]["body"]["messages"])
        summaries += summary_request_counts(masks.get(request.get("request_id"), {}))
    return delivered(row), lost, summaries, reading_costs([pair for pair in pairs if not is_repair(pair[1])], masks)


def main():
    folder = Path(sys.argv[1])
    masks, checks = read_log(Path(sys.argv[2])) if len(sys.argv) > 2 else ({}, {})
    # The runs of the 59-task round with the seed 92 were not in its result.
    rows = [row for row in read_jsonl(folder / "runs.jsonl", "runs file") if row["seed"] != 92]
    with ProcessPoolExecutor(3, mp_context=get_context("fork")) as pool:
        results = list(pool.map(partial(read_run, folder, masks, checks), rows, chunksize=4))

    print(f"### What the model did not get, {len(rows)} runs\n")
    table_header(["Event", "Number", "Runs", "Runs delivered"])
    for event in sorted({event for _, lost, _, _ in results for event, number in lost.items() if number}):
        runs = [is_delivered for is_delivered, lost, _, _ in results if lost[event]]
        table_row([event, sum(lost[event] for _, lost, _, _ in results), len(runs), sum(runs)])

    print("\n### Summary requests of the client in the log of the endpoint\n")
    table_header(["Event", "Requests", "Runs"])
    for event, number in sum((summaries for *_, summaries, _ in results), Counter()).items():
        table_row([event, number, sum(bool(summaries[event]) for *_, summaries, _ in results)])

    print("\n### Prompt reading\n")
    table_header(["Calls", "Number", "Tokens read", "Tokens read for each call", "GPU seconds", "New tokens",
                  "GPU seconds for more than the new tokens"])
    costs = Counter()
    for *_, cost in results:
        costs.update(cost)
    for group in sorted({group for group, _ in costs}):
        calls, read = costs[group, "calls"], costs[group, "read"]
        new, extra = (costs[group, "new"], f"{costs[group, 'extra_ms'] / 1000:,.1f}") if "matched" in group else ("", "")
        table_row([group, calls, read, f"{read / calls:,.0f}", f"{costs[group, 'ms'] / 1000:,.1f}", new, extra])


if __name__ == "__main__":
    main()
