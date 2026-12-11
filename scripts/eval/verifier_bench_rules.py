"""The registered rules of the verifier bench (experiment L3). They are fixed before any comparative score.

Part 3c (sections 3c.6 and 3c.10) and Part 5 (experiment L3) of the ATLAS 4.0 plan set these rules.
docs/reports/4.0/verifier-bench-registration.md gives the reasons. No value or wording here is fit to the
stored Phase 0 requests (T3) or to the sessions of the owner (T4).
"""
from __future__ import annotations

import json
import math

# The self-check: Gemma 4 12B reads one turn and answers one word. Its score is log P("yes") - log P("no")
# of the first answer token, read from the TOP_TOKENS most likely tokens.
RESULT_STATEMENT = "The output of this turn is good, and it agrees with the task."
STEP_STATEMENT = "The next action is a good next step for the task."
QUESTION = "{turn}\n\nStatement: {statement}\nIs the statement true? Answer with one word: yes or no."
TURN = "Task:\n{task}\n\n{work}\n\nAnswer:\n{answer}"
NO_WORK = "The assistant gave one reply. It did no other work."  # as in the test that set THRESHOLD
SHOWN_STEPS = 12   # the earlier steps that the turn shows
TOP_TOKENS = 5000
THRESHOLD = -6.97  # the deliver threshold, for the result statement only: a score at or above it delivers

# The route (Part 3c, section 3c.6, Step B), on the outputs with the result statement.
GOOD_SENT_MAX = 0.05       # line 1: at most this share of the good outputs goes to more stages
BAD_SENT_MIN = 0.30        # line 1: and at least this share of the bad outputs does
ADVANTAGE_MIN = 0.10       # line 2: the bad outputs sent, above the free facts at the same limit
DELIVERED_GOOD_MIN = 0.90  # line 3: the good share of the outputs with a score at or above THRESHOLD
# The selection (Part 5, experiment L3).
GAP_CLOSED_MIN = 0.25      # the share of the gap between random and the oracle that h closes above the best baseline
TRANSFER_KEPT_MIN = 0.5    # both decisions: the share of the gain on T3 that T4 keeps

PASS, FAIL, NO_VERDICT = "pass", "fail", "no verdict"


def statement(is_tool_call: bool, after_tool_result: bool) -> str:
    """A tool call in a request that holds a tool result is a middle step. Each other output is a result."""
    return STEP_STATEMENT if is_tool_call and after_tool_result else RESULT_STATEMENT


def score(top_logprobs: list):
    """log P("yes") - log P("no") of the first answer token, from its TOP_TOKENS most likely tokens: the entries
    {"token", "logprob"} of the chat interface. "Yes", " yes" and "yes" are one word. A word that is not in the
    list gets the probability of the last token of the list, its upper bound, as in experiment Two of Part 3c,
    section 3c.10. None if neither word is in the list: the model did not answer in the form."""
    probability = {"yes": 0.0, "no": 0.0}
    for entry in top_logprobs:
        word = entry["token"].strip().lower()
        if word in probability:
            probability[word] += math.exp(entry["logprob"])
    if not any(probability.values()):
        return None
    smallest = math.exp(min(entry["logprob"] for entry in top_logprobs))
    return math.log(probability["yes"] or smallest) - math.log(probability["no"] or smallest)


def rank_key(value) -> float:
    """A missing score ranks below each score."""
    return -math.inf if value is None else value


def chosen_share(candidates: list) -> float:
    """The expected label of the candidate that an arm takes. candidates: (key, good) pairs, and a
    higher key is better. A tie at the top is a random choice, so it gives the good share of the tied ones."""
    top = max(key for key, _ in candidates)
    tied = [good for key, good in candidates if key == top]
    return sum(tied) / len(tied)


def gap_closed(arm: float, random: float, oracle: float):
    """The share of the gap between the random choice and the oracle that an arm closes, or None if there is no gap."""
    return None if oracle == random else (arm - random) / (oracle - random)


def selection_decision(gap_h, best_baseline_gap, transfer_gain=None) -> str:
    """h passes if it closes GAP_CLOSED_MIN or more of the gap above the best of b, c and d, and T4 keeps
    TRANSFER_KEPT_MIN of that gain. transfer_gain is the same gain on T4, or None if T4 has no measure."""
    if gap_h is None or best_baseline_gap is None:
        return NO_VERDICT
    gain = gap_h - best_baseline_gap
    if not at_least(gain, GAP_CLOSED_MIN):
        return FAIL
    if transfer_gain is None:
        return NO_VERDICT
    return PASS if at_least(transfer_gain, TRANSFER_KEPT_MIN * gain) else FAIL


def route_decision(outputs: list, transfer_advantage=None) -> dict:
    """The four lines of Step B. outputs: dicts with "good" (bool), "score" (or None), "gated" (the checked
    facts failed) and "failure_signs" (the count of the free facts). A share with no outputs is None."""
    good = [o for o in outputs if o["good"]]
    bad = [o for o in outputs if not o["good"]]
    good_sent = share([sent_on(o) for o in good])
    bad_sent = share([sent_on(o) for o in bad])
    free_facts_bad_sent = best_cut(good, bad)
    delivered_good = share([o["good"] for o in outputs if rank_key(o["score"]) >= THRESHOLD])
    lines = {"good_sent": good_sent, "bad_sent": bad_sent, "free_facts_bad_sent": free_facts_bad_sent,
             "delivered_good": delivered_good}
    if None in lines.values():
        return dict(lines, decision=NO_VERDICT)
    advantage = bad_sent - free_facts_bad_sent
    lines = dict(lines, advantage=advantage)
    if not all(lines_hold(lines).values()):
        decision = FAIL
    elif transfer_advantage is None:
        decision = NO_VERDICT
    else:
        decision = PASS if at_least(transfer_advantage, TRANSFER_KEPT_MIN * advantage) else FAIL
    return dict(lines, decision=decision)


def lines_hold(lines: dict) -> dict:
    """Lines 1 to 3 of Step B, each True if it holds. lines: the shares and the advantage of route_decision."""
    return {1: lines["good_sent"] <= GOOD_SENT_MAX and at_least(lines["bad_sent"], BAD_SENT_MIN),
            2: at_least(lines["advantage"], ADVANTAGE_MIN),
            3: at_least(lines["delivered_good"], DELIVERED_GOOD_MIN)}


def sent_on(output: dict) -> bool:
    """True if the turn verifier sends the output to more stages: the checked facts failed, or the score is
    missing or below THRESHOLD."""
    return output["gated"] or rank_key(output["score"]) < THRESHOLD


def best_cut(good: list, bad: list):
    """The free facts at the limit of line 1: the share of the bad outputs that free_facts_cut sends."""
    if not good or not bad:
        return None
    cut = free_facts_cut(good, bad)
    return share([o["failure_signs"] >= cut for o in bad])


def free_facts_cut(good: list, bad: list) -> float:
    """The smallest count of failure signs that sends at most GOOD_SENT_MAX of the good outputs. good is not empty."""
    cuts = sorted({o["failure_signs"] for o in good + bad} | {math.inf})  # the cut math.inf sends no output
    return next(c for c in cuts if share([o["failure_signs"] >= c for o in good]) <= GOOD_SENT_MAX)


def share(flags: list):
    return sum(flags) / len(flags) if flags else None


def at_least(value: float, limit: float) -> bool:
    return round(value, 9) >= limit  # so that 0.35 - 0.10 counts as 0.25


def turn_text(messages: list, output: dict, with_text: bool = True) -> str:
    """The turn that the self-check reads: the messages of a stored request (OpenAI chat form) and one output
    of the model ({"content": ..., "tool_calls": [...]}). The task is the user messages so far. The work is
    the last SHOWN_STEPS tool calls with the last two lines of their results. The answer is the text of the
    output, then its tool calls. Each model arm runs also with with_text=False: the tool calls only."""
    task = "\n\n".join(text_of(m) for m in messages if m.get("role") == "user")
    results = {m.get("tool_call_id"): text_of(m) for m in messages if m.get("role") == "tool"}
    steps = [(call, results.get(call.get("id"), "")) for m in messages if m.get("role") == "assistant"
             for call in m.get("tool_calls") or []]
    lines = [f"{number}. {action_of(call)} -> {' | '.join(result.strip().splitlines()[-2:])[:160]}"
             for number, (call, result) in enumerate(steps, 1)][-SHOWN_STEPS:]
    work = (f"Actions and results so far (the last {len(lines)} of {len(steps)} steps):\n" + "\n".join(lines)
            if steps else NO_WORK)
    text = [output.get("content") or ""] if with_text else []
    calls = [f"The assistant calls a tool: {json.dumps(call_of(c))}" for c in output.get("tool_calls") or []]
    return TURN.format(task=task, work=work, answer="\n".join(part for part in text + calls if part))


def text_of(message: dict) -> str:
    content = message.get("content") or ""
    if isinstance(content, list):  # content parts
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content


def call_of(call: dict) -> dict:
    """The name and the arguments of a tool call. The arguments are a JSON text; a text that is no JSON stays as it is."""
    function = call.get("function") or {}
    arguments = function.get("arguments")
    try:
        arguments = json.loads(arguments)
    except (TypeError, ValueError):
        pass  # no JSON text: the arguments stay as they are
    return {"name": function.get("name"), "arguments": arguments}


def action_of(call: dict) -> str:
    return json.dumps(call_of(call))[:100]
