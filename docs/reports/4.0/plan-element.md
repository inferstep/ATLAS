# The plan element of the ledger

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1185](https://github.com/inferstep/ATLAS/issues/1185).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the switch `PlanElement` left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/plan-element`.

The plan element asks the model for a short plan of the work that is left. The endpoint writes this plan at the end of the
[packet of the compiled prompt](compiled-prompt.md) (Part 3, sections 3.6 and 3.7).

**The switch `PlanElement` is off, and this page claims no gain.** The research setting `ATLAS_SWITCHES_ON` turns it on for a test.
The replay below calls no model. It tests only the form of a request and the number of plan calls.
**The gain is not measured.** The harm replay with a model has the outcome [NO HARM](plan-element-replay-results.md), for the earlier form of the packet.

## Words

- The **packet**, a **step** and the **kept part** have the meaning of the [compiled prompt](compiled-prompt.md#words).
- The **plan call** is a private call of the endpoint to the model. The client gets no part of it: no text, no thinking, no tool call and no usage numbers.
- The **active step** is the one step of the plan to do now.

## When the endpoint makes a plan

The switch acts only for a request that gets a packet. So it does nothing when the switch `CompiledPrompt` is off.

The first packet of a task causes a plan call. The session store keeps the plan, and later requests use it again.
The endpoint makes a new plan only in these cases:

1. The user typed a new message after the plan.
2. Five or more steps came after the plan.
3. The client compacted the session after the plan.

One request causes at most one plan call. A private repair of a tool call uses the same plan. After a failed plan call, the same request does not try again.

The plan belongs to the messages of its request. These are the results:

- A retry and a restart of the endpoint use the same plan and give the same body.
- A fork does not get a plan from after its start.
- When the session store is off or failed, the endpoint makes no plan call and sends the packet without a plan.

## The plan call

The body of the plan call is the body with the packet and one more message at the end. The message is a fixed instruction.
The call has the same engine slot, the same tools and the same thinking setting as the request.

| Field | Value | Reason |
| --- | --- | --- |
| `max_tokens` | 400 | The longest valid plan has approximately 960 characters. |
| `reasoning_budget_tokens` | 0 | The model writes no thinking, so the full output limit is for the plan. |
| `tool_choice` | `none` | The model cannot call a tool in this call. |
| `stream` | not sent | The endpoint reads the complete answer. |

**How the thinking setting changes the start of the prompt.** The engine uses its saved prompt again only for an equal start.
The build compared the prompt text of one small request with tools, with and without the added message.
It used the pinned engine image of the release (llama.cpp v1.1.1) and the model file of the release (SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`).
The prompt of the request had 743 characters.

| Change of the plan call | Equal characters at the start |
| --- | ---: |
| No other change | 726 |
| `tool_choice` is `none` | 726 |
| `reasoning_budget_tokens` is 0 | 726 |
| `enable_thinking` is `true` | 726 |
| `enable_thinking` is `false` | 14 |
| `reasoning_effort` is `none` | 14 |

So a plan call that turns thinking off loses almost all of the saved prompt. This is the reason for the choice: the plan call keeps the setting of the client and sets the reasoning budget to 0.
In the records of the same engine, this budget gave 0 reasoning tokens ([multi-call cost](multi-call-cost.md)).
The difference in the last 17 characters is the start of the reply, which the engine adds after the last message.

**One answer of the model.** The build sent one plan call with these fields to the same engine and model, on the processor, for a small made-up session.
The answer was valid: 4 steps, one active step and finish reason `stop`. It had 81 tokens, no thinking and no tool call.
The engine used 196 of the 277 prompt tokens again. The model put the active step on the last line, after the step that runs the tests.
One answer does not show how often an answer is valid or how good a plan is. Part 2 counts this.

## The answer

A valid answer has only step lines:

- It has 3 to 6 lines, and each line is one step.
- The line of the active step starts with `> `. Each other line starts with `- `. There is exactly one active step.
- A step has 1 to 160 characters.
- The engine ended the answer itself. The output limit did not cut it, and it has no tool call.

After each other answer, and after each fault of the engine, the endpoint sends the packet without a plan. This body is equal to the body with the switch off, byte for byte.
A failed plan call refuses no request, and it does not count as a repair. When the client left, the endpoint makes no more engine calls for that request.

## The text of the plan

The plan is the last section of the packet, and the active step is its last line. The text before this section does not change.
The reason is the prompt cache of the engine: the fields that change come last (Part 3, section 3.7).

The section says that the model wrote the plan, that it is not an instruction of the user, and that the request of the user has priority.
The steps are in a block with a fence that is longer than each fence in the text. So the text of the model cannot end its own block.
No fixed text says that a step is done, that a test passed or that the work is correct.

## The limits

- The body with the plan obeys the limits of the packet: 16,384 tokens and the slot budget. When it does not fit, the plan leaves the packet. The number of file copies does not change.
  With the switch `SessionRank` on, the [old regions](session-index.md) leave first. The log line then also has their number, `regions_dropped`.
- When the plan does not fit beside a held packet, the endpoint does not try a packet from all messages.
- The plan can be up to four steps old, so its active step can be done already. The endpoint does not check the work against the plan.
- Each new plan costs one model call before the reply starts. This page does not measure that time.

## The log line

Each request that can get a plan gives one log line with `stage=plan_element`. It has the request identifier, the time, one outcome and numbers. It has no text of the client or the model.

| Outcome | Meaning |
| --- | --- |
| `made` | The packet has a new plan. |
| `reused` | The packet has the stored plan. |
| `invalid` | The answer does not have the fixed form. |
| `too_large` | The body with the plan does not fit. |
| `store_off` | The session store is off or failed. |
| `not_repeated` | A plan call of the same request failed before. |
| `client_gone` | The client left. |
| `engine_unavailable`, `engine_rejected`, `engine_error` | The engine did not answer, refused the call or stopped in the reply. |
| `count_failed` | The engine gave no token count for the body with the plan. |

## The replay on stored records

**This section and the rules above were committed before the first replay.**

**Records.** The replay reads the 216 runs of the [replay of the compiled prompt](compiled-prompt.md#the-replay-on-stored-records). They are private and stay on the development server.
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
Before this commit, the build tried the replay program only on one made-up run.

**Method.** `TestPlanElementReplay` sends each client request through the route, in the order of its run and with its recorded headers.
It answers each model call with the recorded reply, and each plan call with a fixed answer. So it calls no model.
The engine image of the release counts the tokens on the processor. The slot has 32,768 tokens, and the output allowance is 4,096 tokens.
The switch `CompiledPrompt` is on in each position. The replay sends each request four times, each time to an endpoint with its own session store:

1. with `PlanElement` off;
2. with `PlanElement` on and a valid answer;
3. with `PlanElement` on and the same valid answer again;
4. with `PlanElement` on and an invalid answer.

The valid answer is the longest one: 6 steps with 160 characters each. So the replay shows the largest effect on the size of a request.
The invalid answer is one sentence without a step mark.

**Counts that must be 0:**

| Count | Rule |
| --- | --- |
| Panics | Each request gives a body for the engine. |
| User messages missing or changed | The rule of the compiled prompt replay. |
| Changed system texts or tools | The system messages, the tools and all fields other than the messages are equal with the switch off and on. |
| Changed texts before the plan | The packet is the packet of the switch off, and after it only the exact text of the plan section. |
| Packets above the limit | A second count gives at most 16,384 tokens, and at most the slot budget. |
| Two bodies for the same input | The positions 2 and 3 give the same bodies and the same number of plan calls. |
| Changed bodies after an invalid answer | The positions 1 and 4 give the same bodies. |
| More than one plan call in a request | Each request has 0 plan calls or 1 in each position. |
| Plan calls against the rule | A second, plain rule reads only the client messages. A plan call must occur exactly when this page asks for it. A request without a packet has no plan call. |

The replay also checks the other counts of the compiled prompt replay that must be 0: tool results without their call, copies that can be old,
changed bodies with no packet, kept parts that are not the newest five steps, and requests with another number of model calls. A plan call does not count as a model call here.

**Counts that the page also reports:** the packets, the outcomes, the plan calls for each run, and the tokens that the plan adds to a request, with the median and the maximum. These numbers have no limit.

**Stop rule.**

1. When a count that must be 0 is not 0, the build repairs the cause, adds a test and repeats the full replay. This page reports each replay.
2. After three replays with a count that is not 0, the build stops. The goal is then not reached.
3. When the replay sends fewer than 40 packets with a plan, the goal is not reached.

## The result of the replay

These counts are for the earlier form, which made each packet from all messages ([the replay with the held packet](#the-replay-with-the-held-packet-2026-12-24)).

The replay ran one time on 2026-12-22, on the code of commit `6eaba8f8`. **Each count that must be 0 is 0.** The stop rule did not act.

| Count | Result |
| --- | ---: |
| Client requests | 4,321 |
| Requests that qualify for a packet | 407 |
| Packets | 393, from 57 runs |
| Packets with a plan | 383 |
| Packets with a new plan (`made`) | 109 |
| Packets with the stored plan (`reused`) | 274 |
| Packets without a plan, because it did not fit (`too_large`) | 10 |
| Plan calls | 114 |
| Tokens that the plan adds to a request, median and maximum | 319 and 319 |
| Median tokens of a request with a packet, `PlanElement` off | 9,289 |
| Median tokens of a request with a packet, `PlanElement` on | 9,608 |

These counts are for the valid answer. Five of the 114 plan calls gave a plan that did not fit in the request.

| Plan calls in a run | Runs |
| ---: | ---: |
| 1 | 31 |
| 2 | 7 |
| 3 | 11 |
| 4 | 4 |
| 5 | 4 |

**What this result does not show.** No model read a plan, so the replay does not show harm, gain or time.
The fixed answer is always valid and has the largest size. So the replay does not show how often a real answer is valid, and a real plan adds fewer tokens.
The recorded replies come from sessions without a plan. With a plan, a session can go another way.

## The replay with the held packet: 2026-12-24

This replay ran on the code of dev commit `6a2d2c76`. It reads the same 216 runs as the replay above, and it uses the same method.
`TestPlanElementReplay` sends each request four times, with the same positions of the switch `PlanElement` and the same fixed answers.
The engine counts the tokens on the processor. **No model was called.**

| Count | Earlier form | Form with the held packet |
| --- | ---: | ---: |
| Client requests read | 4,321 | 4,321 |
| Requests that qualify for a packet | 407 | 407 |
| Packets, from 57 runs | 393 | 393 |
| Held packets | not counted | 247 |
| Packets made from all messages because of the limit | not counted | 33 |
| Packets with a plan | 383 | 376 |
| Packets with a new plan (`made`) | 109 | 110 |
| Packets with the stored plan (`reused`) | 274 | 266 |
| Packets without a plan, because it did not fit (`too_large`) | 10 | 17 |
| Plan calls | 114 | 114 |
| Tokens that the plan adds to a request, median and maximum | 319 and 319 | 319 and 319 |
| Median tokens of a request with a packet, `PlanElement` off | 9,289 | 10,535 |
| Median tokens of a request with a packet, `PlanElement` on | 9,608 | 10,854 |

**Each count that must be 0 is 0.**

**The split of the 17 packets with `too_large`.** Eight of the 17 had a held packet.
In each of these eight packets, the plan fits in a packet from all messages.
The other nine packets had no held packet.
This split came from a scratch copy of the endpoint. The scratch copy is not in the repository.

**Decision.** The code does not change, for these reasons:

- A repair can help at most 8 of the 393 packets.
- The replay uses the longest valid plan, so it shows the largest effect on the size of a request.
- A new packet makes the engine read the packet and the kept steps again. This last cost was not measured.

**When to look again.** Look again when, in a round with real plans, `too_large` is more than 5 % of the log lines with the outcome `made`, `reused` or `too_large`.

**What this result does not show.** It does not show real plans with the held packet.
It does not show the plan with the switch `SessionRank` or with the switch `SessionScope`.
It does not show harm, gain or time.
The [registered replay](plan-element-replay.md) in `plan-element-replay.md` tests the earlier form of the packet.
