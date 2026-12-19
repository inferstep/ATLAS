# Registration of the reasoning budget replay

Registered on 2026-12-19, before the first replay request and before the read of any outcome of step 1. This page holds no result.
The result page will be `reasoning-budget-replay-result.md` in this folder.

This replay is experiment 1 of 3 of the OptiLLM comparison. Isaac approved the three experiments on 2026-12-19.
It follows Part 3, section 3.8 and Part 5, section 5.1 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** With an output limit of 12,288 tokens, does a reasoning budget make more replies end with a usable tool call, for fewer generated tokens?

## Why there is a replay

The **output limit** is the largest number of generated tokens for one reply. A **reasoning budget** is the request field `reasoning_budget_tokens` of the engine.
When the reasoning of a reply reaches the budget, the engine adds the end mark of the reasoning. Then the model writes its text or its tool call.

- The [replay of the cut requests](run-limit-causes.md#result-of-the-replay) of 2026-12-17 selected the output limit 12,288. With 12,288, 9 of its 30 replies were still cut.
- A cut reply that stops inside its reasoning gives no action. The [reproduction of the Level 1 findings](level-1-findings-reproduction.md#finding-5-cut-replies)
  counts 71 of 97 cut work calls with reasoning only on the first tasks, and 7 of 8 on the new tasks.
- The [test of a higher output limit](output-limit-test.md) measures the limit of the whole reply. This replay measures a limit on the reasoning inside that output limit.
- Part 3, section 3.8 of the plan says that ATLAS does not change the sampler settings of a request in 4.0. This replay changes no product code and no setting.
  If a later live round shows a gain, the plan decides who sends the field.

**The risk.** A forced end of the reasoning can give a worse tool call. This replay sends one reply for each request. It runs no tool and grades nothing.
So it can show more usable tool calls, but not more delivered tasks.

## Steps

1. **The count**, with no generation: the reasoning tokens of each stored work engine call, by task kind, size and outcome.
2. **The engine check**: the pinned engine accepts a budget for each request and does not hang.
3. **The replay**: the 32 stored cut requests, without the budget (arm 0) and with it (arm 1), by the method of the replay of 2026-12-17.
4. **Not in this replay:** a live round with two arms. It can start only after the result Good, and after the result of the third round of the [output limit test](output-limit-test-third-round.md).

## Input

The input is the stored records of two sets of endpoint runs. Both sets ran in arm B (through the program `atlas-endpoint`).

| Task kind | Stored set | Cut requests | Earlier requests | Generated tokens of the earlier requests | Short | Medium | Long |
| --- | --- | --- | --- | --- | --- | --- | --- |
| First tasks | [Level 1 check](level-1-check.md), arm B | 24 | 139 | 49,580 | 10 | 4 | 10 |
| New tasks | [Count on the 12 new tasks](candidate-path-v1.md#result-of-the-count), arm B | 8 | 106 | 43,430 | 0 | 2 | 6 |
| Both | | 32 | 245 | 93,010 | 10 | 6 | 16 |

The terms:

- A **model call record** is a stored request record with a call number. In the two sets, its kind is `engine_call`. In arm A of the Level 1 check, its kind is `work` or `side`.
- A **work engine call** is a model call record with the status 200 whose body has tools. A title call has no tools.
- A **cut request** is the first work engine call of a run with the finish reason `length` and 4,096 completion tokens.
  The output limit of 4,096 cut it. The token limit of the run did not cut it.
- The **earlier requests** of a cut request are the model call records of the same run with the status 200 before the cut request, in their order.
  The title calls are earlier requests.
- A **run** of the replay is one cut request with its earlier requests. The size of a run is the size of its task (short, medium or long).

The selection reads only five fields of each run row: the run name, the task, the seed, the size and the name of the request file. It reads no grade and no check.
The dry run of the driver gave the counts of the table above.

## Fixed settings

The booking script checks the image, the model file and the private files before the engine starts.
After the start, it compares the engine command, the engine settings and the engine properties with those of the first booking of the Level 1 check.
Only the random media marker of the properties can differ.

| Setting | Value | Compared with the two stored sets |
| --- | --- | --- |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` | Same |
| Model | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, alias `default` | Same |
| Engine settings | Two slots of 32,768 tokens, 16-bit key and value caches, stock attention, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on | Same |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) | Same |
| Engine command | The product entrypoint of the image, started as in the booking scripts of the two stored sets: `/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja` | Same |
| Engine container | Memory limit 10 GiB, no limit on locked memory | Same |
| Card | The RTX 5060 Ti of the development server | Same |
| Seed | The seed of the run | Same |
| Output limit of an earlier request | Its stored allowance | Same |
| Output limit of a cut request | 12,288 tokens | **Different:** 4,096 tokens in the stored runs |
| Sender | The driver sends the stored requests to the engine, one at a time | Different: the client made the requests in the stored runs |

The replay does not use the superseded model file, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.

## Arms

Each arm sends each of the 32 cut requests with the output limit 12,288.

| Arm | Body of the cut request |
| --- | --- |
| 0 | The stored body, plus `"seed"` (the seed of the run), the limit key set to 12,288 and `"stream_options": {"include_usage": true}`. This is the form of `upstream_request` in `scripts/eval/phase0_relay.py` |
| 1 | The body of arm 0, plus `"reasoning_budget_tokens": 8192`. Nothing else differs |

In both arms, each earlier request gets its stored allowance as the limit and no budget field.
The limit key is `max_completion_tokens` when the stored body has it, and `max_tokens` if not.

**The reason for 8,192.** The budget leaves 4,096 tokens of the output limit for the text and the tool call.
Each stored reply that ended had all its parts in 4,096 tokens. The value was fixed before any count. The replay tests no other value.

**What the replay does not send.** No budget message, no `reasoning_control` field and no added "Wait" text.

## The engine check (step 2)

The engine check is in the first booking, before the first replay request.

1. It uses the first three runs of arm A of the Level 1 check, in the order of the run rows, whose stored cut reply has reasoning only (no text, no tool call).
   These runs are `d02-A-s20`, `d10-A-s20` and `d14-A-s20`. They are not replay input.
2. For each run, the driver erases the two slots, sends the earlier requests, and then sends the cut request with the limit 12,288 and `"reasoning_budget_tokens": 1024`.
3. Each of the three replies must pass all these points:
   - the status is 200;
   - the finish reason is `stop` or `tool_calls`;
   - the engine was not silent for 1,200 seconds;
   - the reply ended in 30 minutes or less;
   - the reasoning has at most 1,088 tokens (1,024 plus 64), by the `/tokenize` count of the engine.
4. After the three runs, `/health` must answer with the status 200.
5. Then the driver erases the two slots and sends the first earlier request of the first run again. Its stored reply must come again.

The check passes only when each point passes. If the check fails, the driver sends no replay request.
Then the result is **No result**, with the cause "the pinned engine does not give a working budget".
The result page reports each point and the GPU seconds of the check.

## The count (step 1)

The count uses no generation. The engine counts tokens only (`/tokenize`).

1. It takes each work engine call of the two stored sets.
2. The **reasoning tokens** of a call are its completion tokens when the output limit cut the reply inside the reasoning (finish reason `length`, no text, no tool call).
   In each other case, they are the `/tokenize` count of the delivered reasoning text, with `add_special` false.
   The count uses `read_stream` and `token_count` of `scripts/eval/first_turn_length.py`.
3. The table has one row for each task kind (first, new), each size (short, medium, long) and each outcome (delivered, not delivered).
   A run is **delivered** as on the page of the [Level 1 check](level-1-check.md): its status is `ok`, its grade is `pass` and its final check passed.
4. The columns: calls, median, 90th percentile (nearest rank), largest value, calls over 4,096 reasoning tokens, calls over 8,192, calls cut inside the reasoning,
   and the share of the generated tokens that are reasoning tokens.

The stored output limit was 4,096. So the two columns over 4,096 and over 8,192 can show only a small difference of the `/tokenize` count.
The column "cut inside the reasoning" gives the calls whose reasoning did not end.

The driver reads the outcomes of the runs only after the commit of this page. It writes the time of that read in its records. The table changes no rule.
The program prints counts only. It prints no reasoning, no output and no text of a check.

## How the requests are sent (step 3)

1. The driver sends one request at a time.
2. It sends arm 0 for all 32 runs, and then arm 1.
3. Inside an arm, the order is: the first tasks, then the new tasks; then by seed; then by task name.
4. Before each run of each arm, it erases the two engine slots. Then it sends the earlier requests in their order, and then the cut request.
5. A reply is an **error** when:
   - the status is not 200;
   - the engine is silent for 1,200 seconds;
   - the reply has not ended after 30 minutes;
   - the reply has no finish reason or no token count;
   - the reply stops with the finish reason `length` before its limit.
6. After an error, the driver sends the whole run of that arm one more time. After a second error, the run has the class **error**.
7. No run starts if the booking has too little time for it.
   The time for a run is the stored time of its earlier requests, three times the stored time of its cut request, and one minute. The booking keeps two minutes for its clean-up.
   If the end of a booking stops a run, the next booking sends the whole run again. This is not an error.
8. Each reply record holds the prompt tokens, the completion tokens, the GPU seconds and the wall-clock time of the send and of the end.
   The **GPU seconds** of a request are the time from the send to the end of the reply. The engine works on one request at a time, so the times do not overlap.

The stored prompts of the cut requests have 5,065 to 16,304 tokens. So each cut request has space for 12,288 generated tokens in a slot of 32,768.

## The replay check

The check is the same as in the replay of 2026-12-17.

- An earlier reply **came again** if its delivered parts (reasoning, text and tool calls), its finish reason and its token counts are equal to the record.
- The stored cut reply came again in arm 0 if its delivered reasoning, text and tool call are the start of the new reply.
- The check ignores the random identifiers of the tool calls.

If the first three cut requests of arm 0 all differ from the record, the driver stops.
Then the setup gets one check for a difference, and one repair. After that, arm 0 starts again with its first run.
The rows of the stopped start move to their own file. The page reports the three replies, and the rule does not use them.
If the replies still differ, arm 0 continues, and the result page calls the replies new samples.

## The classes

Each cut reply of each arm has one class. The first class that applies is the class of the reply:

1. **error:** the run had two errors (see step 6 of the sending);
2. **not ended:** the finish reason is `length`;
3. **tool call:** the reply has a tool call, each tool call has the name of a tool of the request, and the arguments of each tool call parse as a JSON object;
4. **bad tool call:** the reply has a tool call that is not of the class tool call;
5. **text:** the reply has text that is not only white space;
6. **empty:** each other reply.

A **usable tool call** is a reply of the class tool call. The class block below is the exact program.
It uses `read_reply`, `reply_parts` and `dicts` of `scripts/eval/phase0_relay.py` with no change.
The function `pair_is_valid` is the pair rule of the next section.

```python
"""The class of a cut reply and the pair rule of the reasoning budget replay.

The registration is docs/reports/4.0/reasoning-budget-replay.md. read_reply, reply_parts and dicts are the unchanged
functions of scripts/eval/phase0_relay.py.
"""
from __future__ import annotations

import json

from phase0_relay import dicts, read_reply, reply_parts

ERROR, NOT_ENDED, TOOL_CALL, BAD_TOOL_CALL, TEXT, EMPTY = (
    "error", "not ended", "tool call", "bad tool call", "text", "empty")
LEAST_CUT_REASONING = 8128  # the budget of 8,192 tokens less 64: the second count of a text can differ a little


def deltas(reply: str) -> list:
    """The delta of each choice of a streamed reply, in their order."""
    return [choice.get("delta") or {} for part in reply_parts(reply) for choice in dicts(part.get("choices"))]


def tool_calls(reply: str) -> list:
    """(name, arguments) of each tool call of a reply, in the order of their index."""
    calls = {}
    for delta in deltas(reply):
        for call in dicts(delta.get("tool_calls")):
            function = call.get("function") or {}
            name, arguments = calls.get(call.get("index", 0), ("", ""))
            calls[call.get("index", 0)] = (name + (function.get("name") or ""),
                                           arguments + (function.get("arguments") or ""))
    return [calls[index] for index in sorted(calls)]


def is_json_object(text: str) -> bool:
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        return False


def reply_class(error: str, reply: str, tool_names: list) -> str:
    """The first class that applies. `error` is the error of the second send of the run, or "" when a send ended."""
    if error:
        return ERROR
    _, finish, has_tool_call = read_reply(reply)
    if finish == "length":
        return NOT_ENDED
    if has_tool_call:
        calls = tool_calls(reply)
        usable = all(name in tool_names and is_json_object(arguments) for name, arguments in calls)
        return TOOL_CALL if usable else BAD_TOOL_CALL
    text = "".join(delta.get("content") or "" for delta in deltas(reply))
    return TEXT if text.strip() else EMPTY


def delivered(reply: str) -> dict:
    """The delivered parts of a reply, its finish reason and its completion tokens. The random identifiers of the
    tool calls are left out: "tool" is the name and the arguments of each tool call, one after the other."""
    usage, finish, _ = read_reply(reply)
    return {"reasoning": "".join(delta.get("reasoning_content") or "" for delta in deltas(reply)),
            "text": "".join(delta.get("content") or "" for delta in deltas(reply)),
            "tool": "".join(name + arguments for name, arguments in tool_calls(reply)),
            "finish": finish, "completion tokens": usage.get("completion_tokens")}


def pair_is_valid(class_0: str, reply_0: str, class_1: str, reply_1: str, reasoning_tokens_1) -> bool:
    """A pair is valid when neither reply has the class error and (a) the two replies are equal, or (b) the reasoning
    of arm 1 is the start of the reasoning of arm 0 and has at least 8,128 tokens by the /tokenize count of the engine."""
    if ERROR in (class_0, class_1):
        return False
    parts_0, parts_1 = delivered(reply_0), delivered(reply_1)
    if parts_0 == parts_1:
        return True
    return parts_0["reasoning"].startswith(parts_1["reasoning"]) and reasoning_tokens_1 >= LEAST_CUT_REASONING
```

## The pair rule

A **pair** is the reply of arm 0 and the reply of arm 1 to the same cut request. A pair is **valid** when neither reply has the class error, and:

- (a) the two replies are equal: the delivered parts, the finish reason and the completion tokens; or
- (b) the reasoning of arm 1 is the start of the reasoning of arm 0, and it has at least 8,128 tokens by the `/tokenize` count of the engine.

Case (b) is a reply whose budget ended the reasoning. Up to the budget, the two arms generate the same tokens with the same seed:
with tools in the request, the engine also uses its reasoning budget sampler in arm 0, with no limit.
The value 8,128 is the budget less 64, because a second count of a text can differ a little from the generated tokens.
A pair that is not valid shows a replay that is not exact. The measures leave it out.

## Measures

All measures use the valid pairs only.

- **E0** and **E1:** the replies of the class tool call in arm 0 and in arm 1.
- **G0** and **G1:** the sum of the completion tokens of the cut replies in arm 0 and in arm 1.
- **U0:** the replies of arm 0 that are not of the class tool call.

The row "Not needed" decides before arm 1 runs. There are no pairs then.
So for this row only, U0 counts all replies of arm 0 that do not have the class error.

## The rule

The first row that applies gives the result.

| Row | Condition | Effect |
| --- | --- | --- |
| No result | The engine check failed; or a cap stopped an arm before all 32 runs; or there are fewer than 28 valid pairs; or arm 0 alone has fewer than 28 replies without the class error | The goal is not reached. The result page names the cause. If the cause is a defect, a new work item repairs it |
| Not needed | U0 is less than 3. Then arm 1 does not run, because the result Good needs 3 more replies of the class tool call | The goal is reached, with no new work item. The result page says that the budget is not tested further at this limit |
| Harm | E1 is less than E0 | The goal is reached, with no new work item. The result page says that the budget is not tested further at this limit |
| Good | E1 is at least E0 + 3; E1 is not less than E0 for the first tasks alone and for the new tasks alone; and G1 is at most G0 | The goal is reached. A new work item gets the live round of step 4 (see below) |
| No gain | Each other case | The goal is reached, with no new work item. The result page says that the budget is not tested further at this limit |

The row "No result" for arm 1 (fewer than 32 runs or fewer than 28 valid pairs) applies only after the row "Not needed". Arm 1 does not run when the result is Not needed.

**The live round after Good.** It has two arms at the output limit 12,288, with and without the budget 8,192, and both task kinds.
It waits for the result of the third round of the output limit test. It keeps Part 3, section 3.8 of the plan: ATLAS does not change the sampler settings.
So the plan decides who sends the field, for example a client profile through the transparent endpoint.
It needs its own registration with delivered tasks, and the guard of 5 % in `scripts/eval/README.md`.

## The caps

| Phase | Cap |
| --- | --- |
| First booking: the count and the engine check | 0.5 GPU hours |
| Arm 0 | 3.5 GPU hours |
| Arm 1 | 3.5 GPU hours |

The time of a booking counts from its start to its end. Before each booking, the booking script adds the requested time to the time of the earlier bookings of the same phase.
It does not start the booking if the sum is more than the cap. The bookings of a stopped start of arm 0 count in the cap of arm 0.
By the stored times, one arm needs about 11,130 seconds of requests when each cut reply reaches 12,288 tokens.

## The calculation

The calculation block reads only the class file and the token counts. It prints the measures and the result row.
The first line of the class file gives the result of the engine check. Each other line gives one run of one arm.
The result page gives its output with no change.

```python
"""The measures and the result row of the reasoning budget replay.

python3 calculate.py records/classes.jsonl

The registration is docs/reports/4.0/reasoning-budget-replay.md. The program reads only the class file: its first line
gives the result of the engine check, and each other line gives one run of one arm: the task kind, the class of the
reply, its completion tokens and, for arm 1, the pair rule.
"""
import json
import sys

RUNS, LEAST, MORE_TOOL_CALLS = 32, 28, 3

lines = [json.loads(line) for line in open(sys.argv[1])]
engine_check_passed = lines[0]["engine check passed"]
arm = {n: {line["run"]: line for line in lines[1:] if line["arm"] == n} for n in (0, 1)}
replies_0 = [run for run, line in arm[0].items() if line["class"] != "error"]
valid = [run for run, line in arm[1].items() if line["pair valid"]]


def tool_call_replies(n: int, runs: list) -> int:
    return sum(arm[n][run]["class"] == "tool call" for run in runs)


def generated(n: int, runs: list) -> int:
    return sum(arm[n][run]["completion tokens"] for run in runs)


def of_kind(kind: str) -> list:
    return [run for run in valid if arm[0][run]["kind"] == kind]


def result() -> str:
    if not engine_check_passed:
        return "No result: the engine check failed"
    if len(arm[0]) < RUNS or len(replies_0) < LEAST:
        return f"No result: arm 0 has {len(arm[0])} of {RUNS} runs and {len(replies_0)} replies without the class error"
    # Arm 1 has not run yet when the rule decides this row. So U0 counts here all replies of arm 0 without an error.
    if len(replies_0) - tool_call_replies(0, replies_0) < MORE_TOOL_CALLS:
        return "Not needed"
    if len(arm[1]) < RUNS or len(valid) < LEAST:
        return f"No result: arm 1 has {len(arm[1])} of {RUNS} runs, and there are {len(valid)} valid pairs"
    e0, e1 = tool_call_replies(0, valid), tool_call_replies(1, valid)
    if e1 < e0:
        return "Harm"
    each_kind = all(tool_call_replies(1, of_kind(kind)) >= tool_call_replies(0, of_kind(kind))
                    for kind in ("first", "new"))
    if e1 >= e0 + MORE_TOOL_CALLS and each_kind and generated(1, valid) <= generated(0, valid):
        return "Good"
    return "No gain"


print(f"arm 0: {len(arm[0])} runs, {len(replies_0)} replies without the class error,",
      f"{tool_call_replies(0, replies_0)} of the class tool call")
print(f"arm 1: {len(arm[1])} runs; valid pairs: {len(valid)}")
if valid:
    print(f"E0 = {tool_call_replies(0, valid)}, E1 = {tool_call_replies(1, valid)},",
          f"G0 = {generated(0, valid)}, G1 = {generated(1, valid)},",
          f"U0 = {len(valid) - tool_call_replies(0, valid)}")
    for kind in ("first", "new"):
        print(f"{kind} tasks: {len(of_kind(kind))} valid pairs, E0 = {tool_call_replies(0, of_kind(kind))},",
              f"E1 = {tool_call_replies(1, of_kind(kind))}")
print("result:", result())
```

## The private files

The private files are in a folder of the development server. The driver writes only in that folder. It does not write in the folders of the stored sets.
The folders of the two stored sets keep their manifests: both passed `sha256sum --check` before this registration.

The driver passed a self-check with made-up replies from a small local server.
It covers each class, the pair rule, the replay check, a silent engine, one second send, the time for a run, the caps, each row of the rule and the request bodies of both arms.

| Private file | SHA-256 |
| --- | --- |
| Driver `budget.py` | `476fdc8430fa0d155b2325d8c63caf3143ee2eb62a7ac7be2a4686d55c250717` |
| Class block `classes.py` | `c5e0de1bc5f4a966871f274b988f03760f206081c88c33bb06070f6e9fc7231c` |
| Calculation block `calculate.py` | `8673ece2c811b9fff808fd6082b2a2381e3cc151c03dc1e95ed916ec74fcfd99` |
| Booking script `booking.sh` | `a69d9f1d20e4c2d8f63dfa9faf590015637cc8b6aea9330c5d7e8eec9fbd42fe` |
| Input list `inputs.jsonl`, with the SHA-256 of each stored request file | `b1d150d8842563abd536892b4f2ad69ff23920c1b479c4fe792adf4a2c469196` |
| List of the hashes of all input files `inputs.sha256` | `55ea1c9321116370e3a88655509f4b55f14671ec375fc462912aab72eedbe7de` |

The booking script tests the list of hashes before its first request. The list holds the driver, the two blocks, the booking script, the input list,
the unchanged files of `scripts/eval` at the commit `d386d6902ddc26efc4a3aa113103c4e298788611`, and the run rows and request files of the three stored sets.

**The commands of the driver.**

| Command | What it does |
| --- | --- |
| `python3 budget.py self-check` | The self-check with made-up replies |
| `python3 budget.py list` | Writes the input list and sends no request |
| `python3 budget.py count` | Step 1, `/tokenize` only |
| `python3 budget.py table` | Step 1: the table by task kind, size and outcome |
| `python3 budget.py check LABEL` | Step 2 |
| `python3 budget.py run ARM LABEL MINUTES` | Step 3: the runs of one arm in one booking |
| `python3 budget.py classify` | Writes the class file with the class block |
| `python3 calculate.py records/classes.jsonl` | The calculation block |
| `python3 budget.py result` | The tables of the result page |
