# Search for the cause of No difference in the third output limit round

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

This page is a count on stored records. It was made after the result of the third round was known.
It is not a registered test. It changes no registered rule and no published outcome.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

The [registration of the third round](output-limit-test-third-round.md) gives the question, the rules and the terms.
The [result page](output-limit-test-third-round-results.md) gives the outcome No difference: arm 4,096 delivered 80 of 108 runs and arm 12,288 delivered 77.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) says that a negative result needs a search for the cause in the records.
This page is that search.

## Terms

- An **arm** is one of the two output limits of the client: 4,096 or 12,288 generated tokens for each reply.
- A **pair** is the two runs of one task with one seed, one run in each arm. The round has 108 pairs: 36 tasks and the seeds 68, 69 and 70.
- A pair is **recovered** when only the run of 12,288 is delivered. A pair is **harmed** when only the run of 4,096 is delivered.
- A **step** is one work request of the client and its reply.
- The **first difference** of a pair is the first step at which the two runs differ.
  The script compares the request of the client, then the prompt that the engine got after masking, then the reply.
  It ignores the identifiers of the tool calls, because each reply gets new identifiers.
- A 4,096 run is **acting** when it has a reply that the limit of 4,096 cut. A task is acting when one of its 4,096 runs is acting.
- A task has the number of its place in the sorted task list. A pair with different delivery has a letter.

## Summary

- **43 of the 108 pairs have no difference.** The two runs have the same requests and the same replies in each step.
  The higher limit did nothing in these pairs. In 36 of them both runs are delivered, in 7 neither.
- **In 28 pairs the first difference is a reply that the limit of 4,096 cut.** Here the limit acts directly.
  Arm 4,096 delivered 18 of these pairs and arm 12,288 delivered 19: 3 recovered, 2 harmed.
- **In 37 pairs the first difference is not a cut reply.** In 29 of them the request of the client differs after equal steps: a tool result in 28, the system message of the first request in 1.
  In 5 the engine gave another reply to the same prompt. In 2 the client sent a compaction request in one arm only. In 1 masking changed the prompt.
  Arm 4,096 delivered 26 of these pairs and arm 12,288 delivered 22: 1 recovered, 5 harmed.
- The gain of the higher limit is real but small: three runs of 4,096 ended with a client error after three cut replies, and 12,288 delivered all three.
- The cost of the higher limit is also real: 42 replies of more than 4,096 tokens used 268,501 tokens of run budgets that did not grow.
  Arm 12,288 stopped at the token limit in 17 runs, arm 4,096 in 14. In 5 of the 7 harmed pairs the 12,288 run used its full budget.
- The records cannot tell how much of the deficit of three runs comes from the higher limit and how much from the variation between two runs.
- **ADR 0024 disposition:** the default stays 4,096. No repairable cause justifies a fourth round. See [ADR 0024 disposition](#adr-0024-disposition).

## Method and integrity

- The records are those of the round commit `18095c770929929300398e1cffbd2538a1fb0dca`, in the round folder `gf1268-output-limit` on the development server.
- The manifest `records.sha256` has the SHA-256 `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
- The manifest check passed before the first read and again after the last read.
  The paths in the manifest start with the name of the round folder. Thus the command ran in the folder above the round folder:
  `sha256sum --check --quiet gf1268-output-limit/records.sha256`.
- The search wrote no file in the round folder. It read `4096/`, `12288/`, `endpoint-4096.log`, `endpoint-12288.log`, `records.sha256`, `audit/` and `tasks.txt` only.
- The search ran no model and used no graphics card. It used no new seed.
- The [script](#script) of this page made each table of this page. It prints numbers only: no task identifier, no test name and no text of a record.
- A second script made the main counts again. It was written apart from the first script, it imports no module of the repository and it reads the files directly.
  It groups the engine calls by the order of the records, and it finds a compaction request by the first words of the last user message.
  It counted: the pairs by outcome, by stratum, by seed, by first arm and by acting run and acting task; the task differences; the acting tasks and runs;
  the token limit stops and the client errors; the steps; the cut calls; the compaction requests; the smaller limits; the mask outcomes; the later mask lines;
  and the first difference of each pair with its class. **The two scripts agreed on every count.** The second script is not in the repository.
- The counts of the script agree with the registered calculation block of the round where they overlap:
  delivered 80 and 77, cut at the limit 48 and 4, cut by the rest of the budget 16 and 16, compactions 50 and 56, smaller limits 0 and 9, later mask lines 19 and 16,
  acting tasks 21, tasks with an undelivered acting run 9.

## Observations

Each number in this section is from the [output of the script](#output-of-the-script).

### The pairs

- 73 pairs are delivered in both arms and 24 in neither. 7 are harmed and 4 are recovered.
- By stratum: short has 1 harmed and 2 recovered, medium has none, long has 6 harmed and 2 recovered.
- By seed: seed 68 has 1 harmed and 2 recovered, seed 69 has 3 and 2, seed 70 has 3 and 0.
- By pair order: the 72 pairs that ran 4,096 first have 4 harmed and 2 recovered. The 36 pairs that ran 12,288 first have 3 and 2.
- By task: 26 of the 36 tasks have the same number of delivered runs in both arms. 4 tasks have one more with 12,288, 5 have one fewer and 1 has two fewer.

### Acting and not acting

- 36 runs of 4,096 are acting, in 21 tasks. In these 36 pairs arm 4,096 delivered 24 and arm 12,288 delivered 23.
- In the 72 pairs with a 4,096 run that is not acting, arm 4,096 delivered 56 and arm 12,288 delivered 54.
- 12 acting 4,096 runs are not delivered, in 9 tasks. Arm 12,288 delivered 3 of these 12 pairs. The other 9 are delivered in neither arm.

### The first difference

- The first reply is equal in most pairs, because the engine got the same prompt with the same seed. Thus the first difference has a meaning.
- A first difference is not a cause. After it, the two runs are two different histories, and each later count mixes the limit with that history.
- Where the first difference is a cut reply (28 pairs), the reply of 12,288 to the same prompt is complete in 26 pairs and cut in 2.
- Before the first difference, the mask outcome `overflow_masked` occurred in arm 12,288 in 1 pair, and that pair is delivered in neither arm.
  No smaller limit of the client occurred before a first difference.

### Each candidate cause

**Recovery of cut replies.** Arm 4,096 has 48 replies cut at the limit in 36 runs. Arm 12,288 has 4 in 4 runs.
After a cut reply of 4,096, the next reply is cut again in 9 cases and not cut in 36. In 3 cases the run has no next step.
Three runs of 4,096 ended with a client error after three cut replies. They are the pairs A, B and D, and 12,288 delivered each of them.

**Use of the run budget.** The run budget of generated tokens is the same in both arms.
Arm 12,288 has 42 engine calls of more than 4,096 tokens, with 268,501 tokens. The cut calls of arm 4,096 hold 196,608 tokens.
The sums of all generated tokens are almost equal: 1,179,117 and 1,170,584.
Arm 12,288 stopped at the token limit in 17 runs and arm 4,096 in 14. In each arm, 5 of these runs are delivered.
In the 22 runs of 12,288 that put one third or more of their budget in long replies, 10 stopped at the token limit. The 4,096 runs of the same pairs stopped there in 6 cases.
In 5 of the 7 harmed pairs (E, F, H, J and K) the 12,288 run used its full budget. In pair H, two long replies used 23,039 of the 25,000 tokens.

**How the runs ended.** In each arm, 91 runs end with a claim of the model: 75 of them are delivered in arm 4,096 and 72 in arm 12,288.
12 runs of 4,096 and 9 runs of 12,288 end with the refusal text of the harness, after the token limit. The registered count `final_claim` holds both kinds: 103 and 100.
This is a known limit of that count. This page does not change the registered block.

**Smaller masking budget.** The budget is 28,672 prompt tokens in arm 4,096 and 20,480 in arm 12,288.
The outcome `overflow_masked` occurred 81 times in 14 runs of 12,288 and once in arm 4,096. `overflow_cut` occurred twice in each arm. `masked` occurred 222 and 193 times.
In no harmed pair did `overflow_masked` occur before the first difference. Of the harmed pairs, F, I and K have it later in the 12,288 run: 1, 1 and 7 times.
The recovered pair C has it 17 times in the 12,288 run.

**Compaction and smaller limits of the client.** The client sent 50 compaction requests in arm 4,096 and 56 in arm 12,288.
In arm 12,288, 9 work requests asked for a smaller limit than 12,288. Two of them are in harmed pairs (F and H), after the first difference.
In 2 pairs the first difference is a compaction request in one arm only. Neither of these pairs has different delivery.

**Form repairs.** The endpoint logs have 67 failed form checks in arm 4,096 and 22 in arm 12,288.
A request has a later mask line 19 times in arm 4,096 and 16 times in arm 12,288. Thus the higher limit did not add engine calls for repairs.

**The same prompt and no cut.** In 5 pairs the engine gave two different replies to the same prompt, with no cut. 4 of them are at step 1.
None of these pairs has different delivery.

**Another tool result.** In 29 pairs the first difference is a request of the client. A separate look at these requests found one changed message in each:
a tool result in 28 pairs and the system message of the first request in 1 pair. The script of this page does not print this split.
5 of the 7 harmed pairs and 1 of the 4 recovered pairs are in this class.

## Differing pairs (anonymized)

The table [The pairs with different delivery](#the-pairs-with-different-delivery) gives two rows for each of the 11 pairs.

| Pair | Outcome | First difference | What the records show |
| --- | --- | --- | --- |
| A | recovered | reply cut at 4,096, step 1 | 4,096: three cut replies, then the client error. 12,288: one reply of 6,833 tokens, then a claim. |
| B | recovered | reply cut at 4,096, step 1 | 4,096: three cut replies, then the client error. 12,288: one reply of 5,392 tokens, then a claim. |
| C | recovered | another tool result, step 29 | 4,096 stopped at the token limit. 12,288 has no long reply and 17 `overflow_masked` outcomes, and it ended with a claim. |
| D | recovered | reply cut at 4,096, step 3 | 4,096: three cut replies, then the client error. 12,288: one reply of 4,859 tokens, then a claim. |
| E | harmed | reply cut at 4,096, step 1 | 4,096: one cut reply, then a claim. 12,288: one reply of 7,428 tokens of a budget of 13,000, then the token limit. |
| F | harmed | another tool result, step 11 | 12,288: one reply of 5,296 tokens, three compactions, then the token limit. |
| G | harmed | another tool result, step 17 | Both runs end with a claim. The 12,288 run has no long reply, no `overflow_masked` outcome and no smaller limit. |
| H | harmed | another tool result, step 6 | 12,288: two long replies with 23,039 of 25,000 tokens, then the token limit. |
| I | harmed | another tool result, step 10 | Both runs end with a claim. 12,288 has one reply of 4,893 tokens and one `overflow_masked` outcome. |
| J | harmed | another tool result, step 4 | 12,288: one reply cut at 12,288 tokens, then the token limit. |
| K | harmed | reply cut at 4,096, step 3 | 4,096: one cut reply, then a claim. 12,288: one reply of 4,100 tokens, seven `overflow_masked` outcomes, then the token limit. |

## Established causes

A cause is in this section only when the code and the records prove it directly.

1. **The limit of 4,096 ended three runs with a client error, and 12,288 did not.**
   The client stops a run after three cut replies in a row. [The causes of the run limits](run-limit-causes.md) proves this from the code of the client.
   In the pairs A, B and D the two runs are equal up to the first cut reply. With 12,288 the engine completed that reply, and the run is delivered.
   This is the full measured gain of the higher limit in this round: three runs.
2. **A longer reply uses more of a run budget that is the same in both arms.**
   The registration keeps the run budgets of the second round. A reply of more than 4,096 tokens is possible only in arm 12,288.
   These replies used 268,501 tokens. In pair H they used 92 % of the budget of the run, and the run stopped at the token limit without a delivery.
3. **The higher limit gives masking a smaller prompt budget, and masking then removes more.**
   The endpoint computes the budget as the slot of 32,768 tokens minus the output limit (`services/proxy/internal/endpoint/mask.go`).
   The outcome `overflow_masked` occurred 81 times with 12,288 and once with 4,096.
   The records prove that it occurred. They do not prove an effect on a delivery.
4. **Masking, compaction and the smaller limits of the client did not start the difference in a pair with different delivery.**
   Each of the 11 pairs differs first by a cut reply or by a tool result.

## Hypotheses

The records do not decide these.

1. **Most of the deficit of three runs is variation between two runs, not an effect of the limit.**
   For: in 34 pairs the first difference is a request of the client or a reply to the same prompt, and the limit is not an input of either.
   These pairs hold 5 of the 7 harmed pairs. Pair G is harmed with no recorded effect of the higher limit.
   Against: after the first difference the higher limit can still act. In F, H and J the 12,288 run has long replies and stops at the token limit.
   The round has no two runs of one task with one seed in one arm. Thus the records give no size for the variation.
2. **The use of the run budget by long replies caused some of the harmed pairs.**
   For: the pairs E, H and J, and the higher count of token limit stops where long replies used one third or more of the budget (10 against 6).
   Against: in the same 22 pairs the delivered runs are 15 and 16, and no run shows what the model does with the tokens that it did not spend.
3. **The smaller masking budget harmed late steps of long runs.**
   For: pair K has seven `overflow_masked` outcomes and is harmed. Against: pair C has 17 and is recovered. The records give no direction.
4. **The loss of cut reasoning lowers the delivery of arm 4,096.** [The causes of the run limits](run-limit-causes.md) established this loss.
   In this round the next reply after a cut is not cut in 36 of 48 cases, and 24 of the 36 acting runs are delivered.
   A separate board item tests the return of the cut reasoning at the default limit. This page does not repeat it.

This page gives no failure to a limit of the model. No count of this page can tell a limit of the model from the causes above.

## ADR 0024 disposition

- **The default stays 4,096.** The limit of 12,288 was a setting of the test client only. It never entered `dev`. Thus there is no code to change and no code to delete.
- **No repairable cause justifies a fourth round.** The reasons:
  1. The gain is established and small: three runs with a client error. The cut reply is the cause, and the item that returns the cut reasoning tests a repair for it at the default limit.
  2. The two established costs are properties of the higher limit itself. The slot has 32,768 tokens, and each run has a declared budget.
     A larger slot or a larger budget is a different test with different declared resources, not a repair of this mechanism.
  3. Where the limit acts first, the arms differ by one run (19 against 18). The rest of the difference is in pairs in which another thing differs first.
     A fourth round with new seeds would measure the same mix.
- Three registered rounds gave No result, No result and No difference. By ADR 0024 the mechanism ends here.
- This page names no follow-up experiment. The existing items for the return of the cut reasoning and for the count of refusal replies stay as they are.

## Limits

- This page is post-hoc. The classes of the first difference were chosen after the result was known.
- A first difference is the place where two runs part. It is not a proof of a cause for the delivery.
- The page does not say why a tool result differs between two runs with equal steps. Nobody read the text of these results for this page.
- The round has no repeat of a run in one arm. The variation between two equal runs has no measured size here.
- 11 pairs with different delivery are few. No count on them has statistical weight.
- The script reads the mask outcomes and the form checks from the endpoint logs by the identifier of the reply. A request without a reply has no log lines in the counts.
- The second script is not in the repository. Its counts cannot be made again from this page.
- The full test of the repository and the documentation tests check the form of this page only, not its counts.

## Script

Run the script from a checkout of the repository, on the server that holds the round folder:

```
PYTHONPATH=scripts/research:scripts/eval python3 causes.py ROUND
```

`ROUND` is the round folder. The script takes about four minutes. It reuses `scripts/eval/phase0_compare.py`, `scripts/eval/phase0_relay.py`,
`scripts/research/client_compaction.py` and `scripts/research/reasoning_loop_gain.py`.

```python
"""Count how the two arms of each pair of the third output limit round differ. Post-hoc: no registered test.

Usage, from a checkout: PYTHONPATH=scripts/research:scripts/eval python3 causes.py ROUND
ROUND holds 4096/, 12288/, tasks.txt, endpoint-4096.log and endpoint-12288.log.
The output has numbers only: no task identifier, no test name and no text of a record.
A task has the number of its place in the sorted task list. A step is one work request of the client.
"""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

from client_compaction import SUMMARY, marks
from phase0_compare import STRATA, delivered, read_jsonl, table_header, table_row
from phase0_relay import ENGINE_CALL, REFUSAL_TEXT, dicts, read_reply, reply_parts
from reasoning_loop_gain import read_run

LOW, HIGH = "4096", "12288"
ARMS = (LOW, HIGH)
SEEDS, LOW_FIRST = (68, 69, 70), (68, 70)
MASK_LINE = re.compile(r"request_id=(\S+) stage=mask .*outcome=(\S+) .*budget=(\d+)")
CHECK_LINE = re.compile(r"request_id=(\S+) check=(\S+)")
REPAIR_LINE = re.compile(r"form repair request_id=(\S+)")
ROUND = Path(sys.argv[1])
TASKS = sorted((ROUND / "tasks.txt").read_text().split())
OUTCOMES = ("both delivered", "only 4,096 delivered (harmed)", "only 12,288 delivered (recovered)", "neither delivered")
HARMED, RECOVERED = OUTCOMES[1], OUTCOMES[2]


@dataclass
class Step:
    """One work request of the client and its reply. A request that the relay refused has no engine call."""

    asked: int  # the output limit that the client asked
    summary: bool  # the request is a compaction request of the client
    request: str  # digest of the messages of the client, without the call identifiers
    engine_prompt: str  # digest of the messages of its first engine call, after masking
    reply: str  # digest of the reasoning, the text and the tool calls of the reply
    calls: list  # (generated tokens, finish reason) of each of its engine calls
    masks: list  # the outcome of each of its mask lines with a budget other than 0
    checks: list  # the name of each failed form check
    repairs: int  # its form repair lines: each one is one more engine call


@dataclass
class Run:
    task: int
    seed: int
    stratum: str
    delivered: bool
    stop: str
    client_error: bool  # the row has the status infra_error: the client exited with status 1 after three cut replies
    refused_calls: int  # the engine calls that the relay refused at the token limit
    compactions: int  # the compaction requests of the client, work requests and side requests
    budget: int  # the generated-token budget of the run
    generated: int
    ends_with: str  # "claim", "refusal" or "other": see last_reply
    steps: list


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def without_call_ids(messages):
    """The messages of a request without the identifiers of the tool calls: each reply gets new identifiers."""
    cleaned = []
    for message in messages:
        message = {key: value for key, value in message.items() if key != "tool_call_id"}
        if message.get("tool_calls"):
            message["tool_calls"] = [{k: v for k, v in call.items() if k != "id"} for call in message["tool_calls"]]
        cleaned.append(message)
    return cleaned


def reply_content(reply):
    """The reasoning, the text and the tool calls that a reply holds, without its identifiers."""
    reasoning, text, calls = "", "", {}
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            delta = choice.get("delta") or choice.get("message") or {}
            reasoning += delta.get("reasoning_content") or ""
            text += delta.get("content") or ""
            for call in dicts(delta.get("tool_calls")):
                function = call.get("function") or {}
                name_and_arguments = calls.setdefault(call.get("index", 0), ["", ""])
                name_and_arguments[0] += function.get("name") or ""
                name_and_arguments[1] += function.get("arguments") or ""
    return reasoning, text, sorted(calls.items())


def reply_id(record):
    """The id of the first part of the reply. The endpoint uses it as the request_id of its log."""
    return next((part["id"] for part in reply_parts(record.get("reply", "")) if "id" in part), None)


def read_log(arm):
    """The mask outcomes (budget other than 0), the failed form checks and the form repair lines of each request_id."""
    masks, checks, repairs = {}, {}, Counter()
    with open(ROUND / f"endpoint-{arm}.log", encoding="utf-8") as lines:
        for line in lines:
            mask, check, repair = MASK_LINE.search(line), CHECK_LINE.search(line), REPAIR_LINE.search(line)
            if mask and int(mask[3]) != 0:
                masks.setdefault(mask[1], []).append(mask[2])
            if check:
                checks.setdefault(check[1], []).append(check[2])
            if repair:
                repairs[repair[1]] += 1
    return masks, checks, repairs


def last_reply(records):
    """How the last work request ended. The registered final_claim counts "claim" and "refusal" together."""
    last = max((r for r in records if r["kind"] == "work"), key=lambda r: r["request"])
    if "refused" in last or last.get("withheld", True):
        return "other"  # the relay refused the client request itself, or the client got no reply
    _, finish, tool_call = read_reply(last["reply"])
    if finish != "stop" or tool_call:
        return "other"
    return "refusal" if reply_content(last["reply"])[1] == REFUSAL_TEXT else "claim"


def read_arm(arm):
    """Each run of one arm, by (task number, seed)."""
    masks, checks, repairs = read_log(arm)
    runs = {}
    for row in read_jsonl(ROUND / arm / "runs.jsonl", "runs file"):
        records = read_jsonl(ROUND / arm / row["requests_file"], "request file")
        engine = sorted((r for r in records if r["kind"] == ENGINE_CALL and "call" in r), key=lambda r: r["call"])
        clients = [r for r in records if r["kind"] != ENGINE_CALL]
        labels = marks(clients)  # by the place of the request in the client records, from 1
        work = sorted((r for r in clients if r["kind"] == "work"), key=lambda r: r["request"])
        sent = iter(read_run(row, records).requests)  # the work requests that the relay sent on, in their order
        steps = []
        for record in work:
            calls = next(sent).calls if "calls_before" in record else []
            first_call = engine[record["calls_before"]] if calls else None
            steps.append(Step(
                asked=record["body"].get("max_completion_tokens"),
                summary=labels[clients.index(record) + 1] == SUMMARY,
                request=digest(without_call_ids(record["body"]["messages"])),
                engine_prompt=digest(without_call_ids(first_call["body"]["messages"])) if first_call else "",
                reply=digest(reply_content(record.get("reply", ""))),
                calls=[(call.generated, call.finish) for call in calls],
                masks=masks.get(reply_id(record), []),
                checks=checks.get(reply_id(record), []),
                repairs=repairs[reply_id(record)],
            ))
        task = TASKS.index(row["task"]) + 1
        runs[task, row["seed"]] = Run(
            task=task, seed=row["seed"], stratum=row["stratum"], delivered=delivered(row), stop=row["stop"],
            client_error=row["status"] != "ok",
            refused_calls=sum(1 for r in records if r["kind"] == ENGINE_CALL and "refused" in r),
            compactions=sum(1 for label in labels.values() if label == SUMMARY),
            budget=row["limit_tokens"], generated=row["generated_tokens"],
            ends_with=last_reply(records), steps=steps)
    return runs


def cut_at_limit(step, arm):
    return (int(arm), "length") in step.calls


def divergence(low, high):
    """(step number, class) of the first step at which the two runs of a pair differ."""
    for number, (a, b) in enumerate(zip(low.steps, high.steps), 1):
        if a.request != b.request:
            return number, "compaction request in one arm only" if a.summary != b.summary else "other client request"
        if a.engine_prompt != b.engine_prompt:
            return number, "masking changed the engine prompt"
        if a.reply != b.reply:
            return number, "reply cut at 4,096" if cut_at_limit(a, LOW) else "same engine prompt, no cut"
    if len(low.steps) != len(high.steps):
        return min(len(low.steps), len(high.steps)) + 1, "one run ended first"
    return None, "no difference"


def outcome(pair):
    low, high = (pair[arm].delivered for arm in ARMS)
    return OUTCOMES[0] if low and high else HARMED if low else RECOVERED if high else OUTCOMES[3]


def count_table(title, column, groups, pairs_of):
    """One row for each group: its pairs by outcome."""
    print(f"\n### {title}\n")
    table_header([column, "Pairs", *OUTCOMES, "Delivered 4,096", "Delivered 12,288"])
    for group in groups:
        found = Counter(outcome(pair) for pair in pairs_of(group))
        low = found[OUTCOMES[0]] + found[HARMED]
        high = found[OUTCOMES[0]] + found[RECOVERED]
        table_row([group, sum(found.values()), *(found[name] for name in OUTCOMES), low, high])


def run_count(runs, test):
    return sum(1 for run in runs if test(run))


def step_count(runs, test):
    return sum(1 for run in runs for step in run.steps if test(step))


arms = {arm: read_arm(arm) for arm in ARMS}
keys = sorted(arms[LOW])
pairs = {key: {arm: arms[arm][key] for arm in ARMS} for key in keys}
first = {key: divergence(pairs[key][LOW], pairs[key][HIGH]) for key in keys}
acting = {key for key in keys if any(cut_at_limit(step, LOW) for step in pairs[key][LOW].steps)}
acting_tasks = {task for task, _ in acting}

count_table("Pairs by outcome", "Group", ["all"], lambda _: pairs.values())
count_table("By stratum", "Stratum", STRATA, lambda s: [p for p in pairs.values() if p[LOW].stratum == s])
count_table("By seed", "Seed", SEEDS, lambda s: [pairs[key] for key in keys if key[1] == s])
count_table("By the arm that ran first", "First arm", ARMS,
            lambda arm: [pairs[key] for key in keys if (key[1] in LOW_FIRST) == (arm == LOW)])
count_table("By a cut reply in the 4,096 run", "4,096 run", ["acting", "not acting"],
            lambda g: [pairs[key] for key in keys if (key in acting) == (g == "acting")])
count_table("By a cut reply in a 4,096 run of the task", "Task", ["acting", "not acting"],
            lambda g: [pairs[key] for key in keys if (key[0] in acting_tasks) == (g == "acting")])

print("\n### Tasks by the difference in delivered runs\n")
difference = Counter(sum(pairs[task, seed][HIGH].delivered - pairs[task, seed][LOW].delivered for seed in SEEDS)
                     for task in range(1, len(TASKS) + 1))
table_header(["Delivered runs of 12,288 minus 4,096", "Tasks"])
for value in sorted(difference):
    table_row([value, difference[value]])
undelivered_acting = {key for key in acting if not pairs[key][LOW].delivered}
print(f"\nTasks: {len(TASKS)}. Acting tasks: {len(acting_tasks)}. Acting 4,096 runs: {len(acting)}.")
print(f"Undelivered acting 4,096 runs: {len(undelivered_acting)}, in {len({task for task, _ in undelivered_acting})} tasks.")
print(f"Of these pairs, 12,288 delivered: {run_count((pairs[key][HIGH] for key in undelivered_acting), lambda r: r.delivered)}.")

print("\n### How the runs ended and what acted\n")
table_header(["Count", "4,096", "12,288"])
measures = {
    "Delivered runs": lambda runs, arm: run_count(runs, lambda r: r.delivered),
    "Runs that stopped at the token limit": lambda runs, arm: run_count(runs, lambda r: r.stop == "token_limit"),
    "Token limit runs that are delivered": lambda runs, arm: run_count(runs, lambda r: r.stop == "token_limit" and r.delivered),
    "Runs that the client ended with an error after three cut replies": lambda runs, arm: run_count(runs, lambda r: r.client_error),
    "Runs that end with a claim of the model": lambda runs, arm: run_count(runs, lambda r: r.ends_with == "claim"),
    "Claim runs that are delivered": lambda runs, arm: run_count(runs, lambda r: r.ends_with == "claim" and r.delivered),
    "Runs that end with the refusal text of the harness": lambda runs, arm: run_count(runs, lambda r: r.ends_with == "refusal"),
    "Runs that end in another way": lambda runs, arm: run_count(runs, lambda r: r.ends_with == "other"),
    "Steps": lambda runs, arm: step_count(runs, lambda s: True),
    "Steps with a reply cut at the output limit": lambda runs, arm: step_count(runs, lambda s: cut_at_limit(s, arm)),
    "Engine calls cut at the output limit": lambda runs, arm: sum(s.calls.count((int(arm), "length")) for r in runs for s in r.steps),
    "Runs with a reply cut at the output limit": lambda runs, arm: run_count(runs, lambda r: any(cut_at_limit(s, arm) for s in r.steps)),
    "Engine calls with more than 4,096 generated tokens": lambda runs, arm: sum(g > 4096 for r in runs for s in r.steps for g, _ in s.calls),
    "Generated tokens of these calls": lambda runs, arm: sum(g for r in runs for s in r.steps for g, _ in s.calls if g > 4096),
    "Generated tokens of the engine calls cut at the output limit": lambda runs, arm: sum(g for r in runs for s in r.steps for g, f in s.calls if (g, f) == (int(arm), "length")),
    "Generated tokens of all runs": lambda runs, arm: sum(r.generated for r in runs),
    "Compaction requests of the client": lambda runs, arm: sum(r.compactions for r in runs),
    "Of these, work requests": lambda runs, arm: step_count(runs, lambda s: s.summary),
    "Runs with a compaction request": lambda runs, arm: run_count(runs, lambda r: r.compactions > 0),
    "Steps that ask for a smaller output limit than the arm": lambda runs, arm: step_count(runs, lambda s: s.asked != int(arm)),
    "Mask outcome masked": lambda runs, arm: sum(s.masks.count("masked") for r in runs for s in r.steps),
    "Mask outcome overflow_masked": lambda runs, arm: sum(s.masks.count("overflow_masked") for r in runs for s in r.steps),
    "Mask outcome overflow_cut": lambda runs, arm: sum(s.masks.count("overflow_cut") for r in runs for s in r.steps),
    "Runs with the mask outcome overflow_masked": lambda runs, arm: run_count(runs, lambda r: any("overflow_masked" in s.masks for s in r.steps)),
    "Mask lines after the first line of a request": lambda runs, arm: sum(max(len(s.masks) - 1, 0) for r in runs for s in r.steps),
    "Failed form checks": lambda runs, arm: sum(len(s.checks) for r in runs for s in r.steps),
    "Form repair lines": lambda runs, arm: sum(s.repairs for r in runs for s in r.steps),
    "Engine calls that the relay refused at the token limit": lambda runs, arm: sum(r.refused_calls for r in runs),
    "Engine calls cut by the rest of the run budget": lambda runs, arm: sum(f == "length" and g != int(arm) for r in runs for s in r.steps for g, f in s.calls),
}
for name, measure in measures.items():
    table_row([name, *(measure(list(arms[arm].values()), arm) for arm in ARMS)])

print("\n### The step after a reply cut at 4,096, arm 4,096\n")
after_cut = Counter()
for run in arms[LOW].values():
    for step, following in zip(run.steps, run.steps[1:] + [None]):
        if cut_at_limit(step, LOW):
            after_cut["no next step" if following is None else "cut again" if cut_at_limit(following, LOW) else "not cut"] += 1
table_header(["Next step", "Cut replies"])
for name in ("cut again", "not cut", "no next step"):
    table_row([name, after_cut[name]])

print("\n### Token limit stops by the tokens of long replies, arm 12,288\n")
table_header(["Share of the run budget in calls over 4,096 tokens", "Pairs", "12,288 stopped at the token limit", "12,288 delivered",
              "4,096 stopped at the token limit", "4,096 delivered"])
shares = {"none": [], "under one third": [], "one third or more": []}
for run in arms[HIGH].values():
    long_tokens = sum(g for s in run.steps for g, _ in s.calls if g > 4096)
    shares["none" if not long_tokens else "under one third" if 3 * long_tokens < run.budget else "one third or more"].append(run)
for name, group in shares.items():
    same_pairs = [arms[LOW][run.task, run.seed] for run in group]
    table_row([name, len(group), run_count(group, lambda r: r.stop == "token_limit"), run_count(group, lambda r: r.delivered),
               run_count(same_pairs, lambda r: r.stop == "token_limit"), run_count(same_pairs, lambda r: r.delivered)])

print("\n### First difference of all pairs\n")
classes = sorted({kind for _, kind in first.values()})
table_header(["First difference", "Pairs", *OUTCOMES, "At step 1", "Median step"])
for kind in classes:
    found = [key for key in keys if first[key][1] == kind]
    by_outcome = Counter(outcome(pairs[key]) for key in found)
    numbers = sorted(first[key][0] for key in found if first[key][0])
    table_row([kind, len(found), *(by_outcome[name] for name in OUTCOMES), numbers.count(1),
               numbers[len(numbers) // 2] if numbers else "n/a"])

print("\n### The pairs with different delivery\n")
table_header(["Pair", "Task", "Seed", "Stratum", "First arm", "Outcome", "First difference", "At step",
              "Steps", "Stop", "Ends with", "Cut replies", "Calls over 4,096", "Tokens of these calls", "Generated of budget",
              "Compactions", "overflow_masked", "Smaller limits", "Failed checks"])
differing = [key for key in keys if outcome(pairs[key]) in (HARMED, RECOVERED)]
for letter, key in zip("ABCDEFGHIJKLMNOP", sorted(differing, key=lambda key: (outcome(pairs[key]), key))):
    step, kind = first[key]
    for arm in ARMS:
        run = pairs[key][arm]
        calls = [call for s in run.steps for call in s.calls]
        table_row([
            f"{letter} {arm}", run.task, run.seed, run.stratum, LOW if run.seed in LOW_FIRST else HIGH,
            "recovered" if outcome(pairs[key]) == RECOVERED else "harmed", kind, step,
            len(run.steps), "client error" if run.client_error else run.stop, run.ends_with,
            calls.count((int(arm), "length")), sum(g > 4096 for g, _ in calls), sum(g for g, _ in calls if g > 4096),
            f"{run.generated} of {run.budget}", run.compactions,
            sum(s.masks.count("overflow_masked") for s in run.steps), sum(s.asked != int(arm) for s in run.steps),
            sum(len(s.checks) for s in run.steps)])

print("\n### What acted in arm 12,288 before the first difference, by outcome\n")
table_header(["Outcome", "Pairs", "overflow_masked", "masked", "Compaction request", "Smaller limit", "Failed check"])
for name in OUTCOMES:
    found = [key for key in keys if outcome(pairs[key]) == name]
    before = [pairs[key][HIGH].steps[:(first[key][0] or 1) - 1] for key in found]
    table_row([name, len(found),
               sum(any("overflow_masked" in s.masks for s in steps) for steps in before),
               sum(any("masked" in s.masks for s in steps) for steps in before),
               sum(any(s.summary for s in steps) for steps in before),
               sum(any(s.asked != int(HIGH) for s in steps) for steps in before),
               sum(any(s.checks for s in steps) for steps in before)])

print("\n### The first difference when the engine prompt is the same\n")
ends = Counter()
for key in keys:
    step, kind = first[key]
    if kind in ("reply cut at 4,096", "same engine prompt, no cut"):
        tokens, finish = pairs[key][HIGH].steps[step - 1].calls[0]
        ends[kind, "the reply of 12,288 is " + ("cut at 12,288" if (tokens, finish) == (int(HIGH), "length") else
                                                "cut by the rest of the run budget" if finish == "length" else
                                                "complete, over 4,096 tokens" if tokens > 4096 else "complete, 4,096 tokens or fewer")] += 1
table_header(["First difference", "The reply of 12,288 at that step", "Pairs"])
for (kind, end), count in sorted(ends.items()):
    table_row([kind, end, count])
```

### Output of the script

The headings below have one more `#` than the output of the script.

#### Pairs by outcome

| Group | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all | 108 | 73 | 7 | 4 | 24 | 80 | 77 |

#### By stratum

| Stratum | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| short | 24 | 21 | 1 | 2 | 0 | 22 | 23 |
| medium | 36 | 28 | 0 | 0 | 8 | 28 | 28 |
| long | 48 | 24 | 6 | 2 | 16 | 30 | 26 |

#### By seed

| Seed | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 68 | 36 | 25 | 1 | 2 | 8 | 26 | 27 |
| 69 | 36 | 25 | 3 | 2 | 6 | 28 | 27 |
| 70 | 36 | 23 | 3 | 0 | 10 | 26 | 23 |

#### By the arm that ran first

| First arm | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4096 | 72 | 48 | 4 | 2 | 18 | 52 | 50 |
| 12288 | 36 | 25 | 3 | 2 | 6 | 28 | 27 |

#### By a cut reply in the 4,096 run

| 4,096 run | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| acting | 36 | 20 | 4 | 3 | 9 | 24 | 23 |
| not acting | 72 | 53 | 3 | 1 | 15 | 56 | 54 |

#### By a cut reply in a 4,096 run of the task

| Task | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | Delivered 4,096 | Delivered 12,288 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| acting | 63 | 42 | 6 | 3 | 12 | 48 | 45 |
| not acting | 45 | 31 | 1 | 1 | 12 | 32 | 32 |

#### Tasks by the difference in delivered runs

| Delivered runs of 12,288 minus 4,096 | Tasks |
| --- | --- |
| -2 | 1 |
| -1 | 5 |
| 0 | 26 |
| 1 | 4 |

Tasks: 36. Acting tasks: 21. Acting 4,096 runs: 36.
Undelivered acting 4,096 runs: 12, in 9 tasks.
Of these pairs, 12,288 delivered: 3.

#### How the runs ended and what acted

| Count | 4,096 | 12,288 |
| --- | --- | --- |
| Delivered runs | 80 | 77 |
| Runs that stopped at the token limit | 14 | 17 |
| Token limit runs that are delivered | 5 | 5 |
| Runs that the client ended with an error after three cut replies | 3 | 0 |
| Runs that end with a claim of the model | 91 | 91 |
| Claim runs that are delivered | 75 | 72 |
| Runs that end with the refusal text of the harness | 12 | 9 |
| Runs that end in another way | 5 | 8 |
| Steps | 2081 | 2018 |
| Steps with a reply cut at the output limit | 48 | 4 |
| Engine calls cut at the output limit | 48 | 4 |
| Runs with a reply cut at the output limit | 36 | 4 |
| Engine calls with more than 4,096 generated tokens | 0 | 42 |
| Generated tokens of these calls | 0 | 268501 |
| Generated tokens of the engine calls cut at the output limit | 196608 | 49152 |
| Generated tokens of all runs | 1179117 | 1170584 |
| Compaction requests of the client | 50 | 56 |
| Of these, work requests | 50 | 50 |
| Runs with a compaction request | 38 | 43 |
| Steps that ask for a smaller output limit than the arm | 0 | 9 |
| Mask outcome masked | 222 | 193 |
| Mask outcome overflow_masked | 1 | 81 |
| Mask outcome overflow_cut | 2 | 2 |
| Runs with the mask outcome overflow_masked | 1 | 14 |
| Mask lines after the first line of a request | 19 | 16 |
| Failed form checks | 67 | 22 |
| Form repair lines | 19 | 17 |
| Engine calls that the relay refused at the token limit | 13 | 15 |
| Engine calls cut by the rest of the run budget | 16 | 16 |

#### The step after a reply cut at 4,096, arm 4,096

| Next step | Cut replies |
| --- | --- |
| cut again | 9 |
| not cut | 36 |
| no next step | 3 |

#### Token limit stops by the tokens of long replies, arm 12,288

| Share of the run budget in calls over 4,096 tokens | Pairs | 12,288 stopped at the token limit | 12,288 delivered | 4,096 stopped at the token limit | 4,096 delivered |
| --- | --- | --- | --- | --- | --- |
| none | 70 | 3 | 55 | 5 | 55 |
| under one third | 16 | 4 | 7 | 3 | 9 |
| one third or more | 22 | 10 | 15 | 6 | 16 |

#### First difference of all pairs

| First difference | Pairs | both delivered | only 4,096 delivered (harmed) | only 12,288 delivered (recovered) | neither delivered | At step 1 | Median step |
| --- | --- | --- | --- | --- | --- | --- | --- |
| compaction request in one arm only | 2 | 1 | 0 | 0 | 1 | 0 | 12 |
| masking changed the engine prompt | 1 | 0 | 0 | 0 | 1 | 0 | 26 |
| no difference | 43 | 36 | 0 | 0 | 7 | 0 | n/a |
| other client request | 29 | 16 | 5 | 1 | 7 | 1 | 11 |
| reply cut at 4,096 | 28 | 16 | 2 | 3 | 7 | 10 | 3 |
| same engine prompt, no cut | 5 | 4 | 0 | 0 | 1 | 4 | 1 |

#### The pairs with different delivery

| Pair | Task | Seed | Stratum | First arm | Outcome | First difference | At step | Steps | Stop | Ends with | Cut replies | Calls over 4,096 | Tokens of these calls | Generated of budget | Compactions | overflow_masked | Smaller limits | Failed checks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A 4096 | 2 | 68 | short | 4096 | recovered | reply cut at 4,096 | 1 | 3 | client error | other | 3 | 0 | 0 | 12998 of 13000 | 0 | 0 | 0 | 3 |
| A 12288 | 2 | 68 | short | 4096 | recovered | reply cut at 4,096 | 1 | 3 | client_ended | claim | 0 | 1 | 6833 | 11794 of 13000 | 0 | 0 | 0 | 0 |
| B 4096 | 4 | 68 | short | 4096 | recovered | reply cut at 4,096 | 1 | 3 | client error | other | 3 | 0 | 0 | 12629 of 13000 | 0 | 0 | 0 | 3 |
| B 12288 | 4 | 68 | short | 4096 | recovered | reply cut at 4,096 | 1 | 5 | client_ended | claim | 0 | 1 | 5392 | 6434 of 13000 | 0 | 0 | 0 | 0 |
| C 4096 | 20 | 69 | long | 12288 | recovered | other client request | 29 | 50 | token_limit | other | 0 | 0 | 0 | 25000 of 25000 | 3 | 1 | 0 | 1 |
| C 12288 | 20 | 69 | long | 12288 | recovered | other client request | 29 | 66 | client_ended | claim | 0 | 0 | 0 | 23512 of 25000 | 3 | 17 | 0 | 0 |
| D 4096 | 26 | 69 | long | 12288 | recovered | reply cut at 4,096 | 3 | 5 | client error | other | 3 | 0 | 0 | 12690 of 25000 | 0 | 0 | 0 | 3 |
| D 12288 | 26 | 69 | long | 12288 | recovered | reply cut at 4,096 | 3 | 17 | client_ended | claim | 0 | 1 | 4859 | 8585 of 25000 | 0 | 0 | 0 | 0 |
| E 4096 | 3 | 70 | short | 4096 | harmed | reply cut at 4,096 | 1 | 9 | client_ended | claim | 1 | 0 | 0 | 10624 of 13000 | 0 | 0 | 0 | 1 |
| E 12288 | 3 | 70 | short | 4096 | harmed | reply cut at 4,096 | 1 | 9 | token_limit | other | 0 | 1 | 7428 | 13000 of 13000 | 1 | 0 | 0 | 0 |
| F 4096 | 18 | 70 | long | 4096 | harmed | other client request | 11 | 26 | client_ended | claim | 1 | 0 | 0 | 14965 of 25000 | 1 | 0 | 0 | 1 |
| F 12288 | 18 | 70 | long | 4096 | harmed | other client request | 11 | 25 | token_limit | refusal | 0 | 1 | 5296 | 25000 of 25000 | 3 | 1 | 1 | 1 |
| G 4096 | 19 | 70 | long | 4096 | harmed | other client request | 17 | 51 | client_ended | claim | 0 | 0 | 0 | 21860 of 25000 | 1 | 0 | 0 | 0 |
| G 12288 | 19 | 70 | long | 4096 | harmed | other client request | 17 | 34 | client_ended | claim | 0 | 0 | 0 | 13403 of 25000 | 1 | 0 | 0 | 0 |
| H 4096 | 22 | 69 | long | 12288 | harmed | other client request | 6 | 21 | client_ended | claim | 0 | 0 | 0 | 6968 of 25000 | 0 | 0 | 0 | 0 |
| H 12288 | 22 | 69 | long | 12288 | harmed | other client request | 6 | 15 | token_limit | refusal | 1 | 2 | 23039 | 25000 of 25000 | 1 | 0 | 1 | 2 |
| I 4096 | 27 | 68 | long | 4096 | harmed | other client request | 10 | 45 | client_ended | claim | 1 | 0 | 0 | 22871 of 25000 | 1 | 0 | 0 | 1 |
| I 12288 | 27 | 68 | long | 4096 | harmed | other client request | 10 | 54 | client_ended | claim | 0 | 1 | 4893 | 18642 of 25000 | 1 | 1 | 0 | 0 |
| J 4096 | 27 | 69 | long | 12288 | harmed | other client request | 4 | 47 | client_ended | claim | 0 | 0 | 0 | 19475 of 25000 | 1 | 0 | 0 | 0 |
| J 12288 | 27 | 69 | long | 12288 | harmed | other client request | 4 | 27 | token_limit | refusal | 1 | 1 | 12288 | 25000 of 25000 | 1 | 0 | 0 | 2 |
| K 4096 | 32 | 69 | long | 12288 | harmed | reply cut at 4,096 | 3 | 32 | client_ended | claim | 1 | 0 | 0 | 19483 of 25000 | 1 | 0 | 0 | 1 |
| K 12288 | 32 | 69 | long | 12288 | harmed | reply cut at 4,096 | 3 | 48 | token_limit | refusal | 0 | 1 | 4100 | 25000 of 25000 | 2 | 7 | 0 | 1 |

#### What acted in arm 12,288 before the first difference, by outcome

| Outcome | Pairs | overflow_masked | masked | Compaction request | Smaller limit | Failed check |
| --- | --- | --- | --- | --- | --- | --- |
| both delivered | 73 | 0 | 3 | 2 | 0 | 1 |
| only 4,096 delivered (harmed) | 7 | 0 | 1 | 1 | 0 | 0 |
| only 12,288 delivered (recovered) | 4 | 0 | 1 | 1 | 0 | 0 |
| neither delivered | 24 | 1 | 4 | 1 | 0 | 0 |

#### The first difference when the engine prompt is the same

| First difference | The reply of 12,288 at that step | Pairs |
| --- | --- | --- |
| reply cut at 4,096 | the reply of 12,288 is complete, over 4,096 tokens | 26 |
| reply cut at 4,096 | the reply of 12,288 is cut at 12,288 | 1 |
| reply cut at 4,096 | the reply of 12,288 is cut by the rest of the run budget | 1 |
| same engine prompt, no cut | the reply of 12,288 is complete, 4,096 tokens or fewer | 4 |
| same engine prompt, no cut | the reply of 12,288 is cut by the rest of the run budget | 1 |
