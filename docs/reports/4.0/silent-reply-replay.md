# Phase 0 silent reply replay

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

A silent reply is a reply with 30 seconds or more between two stream events, while the engine generates tokens.
The Phase 0 records have 35 silent replies in 2,069 replies. 28 of them are in arm C of the comparison P0-5.
This experiment sent two recorded requests again to the stock engine, each with the sampler seeds 1 to 5.
For each seed it made the delivered stream and the raw output.

Result: no silent reply came in 10 replays. Not reproduced: 0 of 5 for each request. No cause is established.
The cause of attempt 9 of the C1 collection stays "not decidable from the record".

A second replay reproduced the two silent replies and established their cause.
See [Second replay](#second-replay-the-seed-of-the-run-the-cache-state-and-the-token-lines).

The design reference is Part 5, sections 5.1 and 5.7.
The C1 collection is in the [session supply report](context-replay-session-supply.md).

A third experiment replayed the title request of script 3 with seed 11. It reached the output limit in 3 of 3 replays.
See [Title request replay](#title-request-replay-script-3-with-seed-11).
The endpoint later preserved both control titles and stopped seed 11 at 1,024 tokens. [Phase 2 title limit](#phase-2-title-limit)

## The rule and the script

The script is `scripts/research/phase0_silent_replies.py`.

- A reply is a recorded request with a count of generated tokens.
- The time of a stream event is its `created` field, in full seconds.
- A silent reply has 30 seconds or more between two stream events.
- The replay uses the seeds 1 to 5 and stops a request at its first valid silent pair.
- A valid pair has the same number of prompt tokens and of generated tokens in its two requests.

The rule and the seeds were frozen in commit `7114875f`, dated 2026-12-06 12:56:45 UTC.
The booking started at 13:57:34 UTC and ran the script of that commit.
A later commit added an optional recorded seed to the command. It did not change the rule, and the booking did not use it.

The valid-pair rule is stricter than the plan: the plan compares only the generated tokens.
All 10 pairs have the same number of prompt tokens, so the two rules give the same result here.

## Observed

### Silent replies in the records

Each command runs in the folder of the C1 collection on the evaluation server. The records are private.

| Record set | Command | Arm | Replies | Silent replies | Runs | Runs with a silent reply | Generated tokens | Tokens in silent replies |
|---|---|---|---:|---:|---:|---:|---:|---:|
| C1 collection | `--count records` | A | 73 | 2 | 9 | 2 | 23,364 | 7,045 |
| P0-5 snapshot | `--count p0-5-records/A` | A | 664 | 2 | 55 | 2 | 421,898 | 8,192 |
| P0-5 snapshot | `--count p0-5-records/B` | B | 740 | 3 | 56 | 3 | 406,731 | 12,162 |
| P0-5 snapshot | `--count p0-5-records/C` | C | 592 | 28 | 55 | 14 | 470,974 | 112,215 |

The P0-5 snapshot has 166 runs. In arm C the silent replies hold 24 % of the generated tokens of the arm.
These numbers are the same as the numbers of the plan.

### The seed of the recorded requests

The plan of this experiment says that the recorded requests have no sampler seed and that the engine used a random seed.
The first part is correct for the record. The second part is not correct for the C1 request.

- The request record keeps the body that the client sent. That body has no sampler seed.
- The harness relay adds the seed of the run to each model call (`scripts/eval/phase0_relay.py`, function `upstream_request`).
  The harness commits of the C1 collection and of P0-5 both have this line.
- Attempt 9 of the C1 collection used script 4 with seed 10 as the seed of the run. The relay sent seed 10 to the engine with request 7.
- The arm C request is a call of the prototype to the engine. Its recorded body has no seed.
- No engine log records the seed that the engine applied.

The replay did not use seed 10: the booking started before this was found.
The replay is therefore a new sample with a fixed seed. It is not a copy of attempt 9.
A copy also needs the same state of the prompt cache as the recorded request. No record holds that state.

### The replayed pairs

The delivered request is the recorded request, and the only change is the seed.
The raw request sends the rendered prompt of the recorded request to the plain completion route, with the same seed
and the same limit of 4,096 tokens. The template route of the engine renders the prompt.
The plain completion route returns the token identifiers. The detokenize route gives the text of each token.
The engine document at build b12921 gives these three routes.

Request 1 is request 7 of attempt 9 of the C1 collection (script 4, seed 10). Request 2 is request 4 of one run of P0-5 arm C (seed 4).
The rows are in the order of the run.

| Request | Seed | Generated tokens, delivered request | Generated tokens, raw request | Delivered characters: reasoning | text | tool call | Longest pause | Silent | Pair |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1 | 125 | 128 | 308 | 0 | 67 | 1 s | no | not a valid pair |
| 1 | 2 | 255 | 255 | 770 | 0 | 67 | 1 s | no | valid |
| 1 | 3 | 169 | 169 | 495 | 0 | 67 | 1 s | no | valid |
| 1 | 4 | 126 | 126 | 331 | 0 | 61 | 1 s | no | valid |
| 1 | 5 | 125 | 125 | 321 | 0 | 67 | 1 s | no | valid |
| 2 | 1 | 3,528 | 3,528 | 7,432 | 0 | 1,420 | 1 s | no | valid |
| 2 | 2 | 287 | 517 | 0 | 0 | 780 | 1 s | no | not a valid pair |
| 2 | 3 | 4,096 | 161 | 10,571 | 0 | 0 | 1 s | no | not a valid pair |
| 2 | 4 | 1,672 | 482 | 3,896 | 0 | 322 | 1 s | no | not a valid pair |
| 2 | 5 | 533 | 533 | 0 | 0 | 1,303 | 1 s | no | valid |

- Request 1: not reproduced: 0 of 5.
- Request 2: not reproduced: 0 of 5.
- No pair is silent, so no pair has tokens to put in a class.
- 4 of 10 pairs are not valid pairs. All 10 pairs have the same number of prompt tokens in their two requests.
- 9 of 10 delivered streams end with a tool call. The delivered stream of request 2 with seed 3 ends at the limit of 4,096 tokens, with reasoning text only and no silent pause.
- Each raw output has one opening and one closing marker of the thinking part (`<|channel>`, `<channel|>`), or two of each.
  Each raw output has one `<|tool_call>` and one `<tool_call|>`. No raw output has a repeated marker and no raw output has a token that renders as empty text.

## Hypotheses

No hypothesis is established. The replay tested none of them, because no silent reply came.

1. The model repeats the marker of the thinking part and a line of hyphens, and the parser of the engine does not deliver this text.
   The records agree with this: the delivered end of attempt 9 has a line of 11 hyphens,
   and one arm C reply delivered the marker of the thinking part and the hyphen line many times after a pause of 71 seconds.
2. The tokens render as empty text.
3. The silent reply needs the state of the recorded request: the seed of the run and the prompt cache of the session before it.
   The replay used other seeds and a new engine with an empty cache.
4. The plain completion route does not sample as the chat route does. 4 of 10 pairs have different token counts with the same prompt tokens and the same seed.
   The chat route adds sampler settings of its own to a request with tools. The plain completion route does not get them.
   This hypothesis is about the method, not about the silent replies.

## Established causes

None.

- Attempt 9 of the C1 collection: the cause stays "not decidable from the record".
- P0-5 arm C: no class was seen on the arm C request, because the request gave no silent reply in 5 seeds.

## What the result does and does not show

- It shows that the two requests do not give a silent reply each time. 0 of 10 replays were silent.
- It does not show how frequently a silent reply occurs. Five seeds for each request are too few for a rate.
- It does not show that the system is free of a defect, and it does not show a defect.
- The method has a limit: a raw output from a second request is the source of the delivered stream only for a valid pair.
  A later experiment gets a better raw output from the same generation as the delivered stream.

## Engine and booking

| Item | Value | Compared with the C1 collection |
|---|---|---|
| Engine build | b12921-08dc1cea9 | same |
| Runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` | same |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` | same |
| Engine flags | `--parallel 2 -c 65536 --no-kv-unified --device CUDA0 -ngl 99 --verbosity 4 --fit off --flash-attn on -ctk f16 -ctv f16 -b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 0 --slot-save-path` | same |
| Container name, port, log folder | new for this booking | different |
| Engine properties | equal to the C1 collection in each field but the random media marker | same |
| Path to the engine | direct | Request 2 went through the slot relay of the prototype in P0-5. Request 1 went through the harness relay in C1. |
| Booking | `gpu-P5FJN9`, 60 minutes requested, 2026-12-06 13:57:34 to 14:04:54 UTC, 7.3 minutes used, exit status 0 | one booking |

SHA-256 of the private pair files:

| Request | Seed | SHA-256 |
|---|---:|---|
| 1 | 1 | `918e1a3cbe20e895c4df3e5d4a24646c5223308e02bf5c86c496d81c88d79547` |
| 1 | 2 | `fbf4ddfff49721284ae9ed1664d8b8e4dc9e18721a5cd3a9655a9960a6286ea9` |
| 1 | 3 | `e7b8f5d62e874aca76b4ddaaa60a0beca03ddff278c4fcfeaef8605d2a77e1e7` |
| 1 | 4 | `668bf3b456c81c94b6b3dcd5b3e70a15402ab285eea23576c1bff0be08cbf21f` |
| 1 | 5 | `d761710923087b5baec9c223005d7287f27e42c985f83c3e37c0fdd16d4651b0` |
| 2 | 1 | `28634abe44610358cd01e1f8a64d05a0a22b8138707176196307ab2ced212ec5` |
| 2 | 2 | `ce25ee78fca570e0245cdf14afe60b840309e3cadceb08abf9bca55fef4394b6` |
| 2 | 3 | `99a2fd628a485ccf12f86d34d4493594cb2bebd515b6d6d1b55d6a95ffbc32c1` |
| 2 | 4 | `0e0bd06c2f4a24a34fb32273b6859ff891144c78a477c50da45f67f2bf1ae3f0` |
| 2 | 5 | `c87d4051b873f686e07ffec3ef9a81f9731cac481e8521f51a6a257e82f6d161` |

The script that ran in the booking has SHA-256 `7adb8950e8ba68381252a9e70b37436e1df5aaf4bf9c94be1e0f674cce56a0ab`.
This is the file of commit `7114875f`.

## Second replay: the seed of the run, the cache state and the token lines

This part reports a second booking. It replaces the result of the first replay for the two requests.

Result: the two silent replies came again in each repeat.
The engine generated thinking parts with no text in them, many hundreds of times, and the stream has no event for such a part.
This is the established cause of the two silent replies. Why the model generates these parts is not established.

### Method

- The replay sends the full recorded session, not one request. Before each repeat it erases the two engine slots, as the harness does before a run.
- Each sent body is the recorded body plus three things: the seed of the run, the recorded allowance as the output limit,
  and the request for the token count of the stream. This is what `upstream_request` of the harness relay sends.
- The raw output of a request is the set of "next token" lines of the engine log for that request.
  The engine writes one such line for each generated token at `--verbosity 5` (public engine source, `tools/server/server-context.cpp`).
  So the raw output and the delivered stream come from one generation. The plain completion route is not used.
- The detokenize route gives the text of each token identifier.
- The requests go one at a time. The tasks with token lines in the engine log are thus the sent requests, in the order of sending.
- The comparison of token text and delivered text uses the reasoning and the text of the stream.
  The engine parses a tool call and writes it again as JSON, so the token text of a tool call is not equal to its delivered text.
- A private driver did this. It imports `frames`, `longest_pause`, `delivered_parts` and `undelivered` from the script.
  It used the script of commit `3b1fd459`, SHA-256 `455dc856581cf31b2a8aef7690aea3475d80f782bfc95ae1248dbda18279e55a`.

CPU test before the booking: the same engine binary ran on the CPU with a small model (Qwen3.5 0.8B, Q4_K_M) and `--verbosity 5`.
One request with a tool, seed 10, sent two times on erased slots:

| Repeat | Generated tokens (`completion_tokens`) | Token lines | Delivered text equal to the first request |
|---:|---:|---:|---|
| 1 | 95 | 95 | yes |
| 2 | 95 | 95 | yes |

The pieces of the token lines hold the delivered reasoning in full. They hold the name and the argument of the delivered tool call in the tool format of the model.

### Setup

| Item | Value | Compared with `suite/collect.sh` of the C1 collection |
|---|---|---|
| Engine build | b12921-08dc1cea9 | same |
| Runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` | same |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf` | same |
| Engine flags | `--parallel 2 -c 65536 --no-kv-unified --device CUDA0 -ngl 99 --verbosity 5 --fit off --flash-attn on -ctk f16 -ctv f16 -b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 0 --slot-save-path` | different: `--verbosity 5` in place of `--verbosity 4` |
| Size limit of the container log | `max-size=500m` | different: the collection had `max-size=12m` |
| Container name, port, log folder | new for this booking | different |
| Engine properties | equal to the C1 collection in each field but the random media marker | same |
| Booking | `gpu-3NG229`, 30 minutes requested, 2026-12-06 15:21:34 to 15:34:00 UTC, 12.4 minutes used, exit status 0 | one booking |

| Private file | SHA-256 | Last change (UTC) |
|---|---|---|
| Replay script | `c592632893ba3d0a7cb348ded4985ed9f6bb246fe90fb3d4f8b85e11f3827d9c` | 2026-12-06 15:08:21 |
| Driver | `bb373bbb84e9baab519589b10109cce94f06d258a57ad7c380f7baf761082faf` | 2026-12-06 15:07:55 |
| Engine log of the booking | `06049a361505707ede838281d801fa5453537644f251e51bc03d6f3604cb31e1` | written by the booking |

The two files are older than the start of the booking. The engine log has 29,145 token lines. This is the sum of the generated tokens of all 27 requests.

### Observed: the seed

- The recorded body of the prototype has no seed.
- The harness relay adds the seed of the run to each model call at the engine door (`scripts/eval/phase0_relay.py`, functions `admit` and `upstream_request`).
  `admit` gives a call number to each call of the prototype to the engine. `upstream_request` adds the seed to each request with a call number.
- The slot relay of the prototype is between the engine door and the engine. It adds the slot number to the body and keeps each other field, also the seed.
- So the prototype of arm C sends no seed, and the engine gets the seed of the run from the harness: seed 4 for this run.
- No engine log of the recorded runs shows the applied seed: the logs of the C1 collection, of the first replay and of the 18 bookings of P0-5 have no line with a seed.
  The log of this booking, at `--verbosity 5`, shows the seed in the slot parameters: seed 10 and seed 4.
- In the first replay, the pair for request 2 with seed 4 had 5,219 cached tokens and 1,672 generated tokens. The record had 0 cached tokens and 4,096 generated tokens.
  So seed 4 with a full prompt cache gave another reply than seed 4 with an empty slot.

### Observed: control, the C1 session

Three repeats of attempt 9 of the C1 collection (script 4, seed 10), each on erased slots. Requests 1 to 6:

| Repeat | Request | Generated tokens | Token lines | Recorded generated tokens | Cached tokens | Recorded cached tokens | Delivered text equal to the record |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 1 | 1,692 | 1,692 | 1,692 | 0 | 0 | yes |
| 1 | 2 | 87 | 87 | 87 | 0 | 0 | yes |
| 1 | 3 | 129 | 129 | 129 | 5,113 | 5,113 | yes |
| 1 | 4 | 127 | 127 | 127 | 5,043 | 5,043 | yes |
| 1 | 5 | 154 | 154 | 154 | 5,262 | 5,262 | yes |
| 1 | 6 | 68 | 68 | 68 | 5,442 | 5,442 | yes |
| 2 | 1 | 1,692 | 1,692 | 1,692 | 0 | 0 | yes |
| 2 | 2 | 87 | 87 | 87 | 0 | 0 | yes |
| 2 | 3 | 129 | 129 | 129 | 5,113 | 5,113 | yes |
| 2 | 4 | 127 | 127 | 127 | 5,043 | 5,043 | yes |
| 2 | 5 | 154 | 154 | 154 | 5,262 | 5,262 | yes |
| 2 | 6 | 68 | 68 | 68 | 5,442 | 5,442 | yes |
| 3 | 1 | 1,692 | 1,692 | 1,692 | 0 | 0 | yes |
| 3 | 2 | 87 | 87 | 87 | 0 | 0 | yes |
| 3 | 3 | 129 | 129 | 129 | 5,113 | 5,113 | yes |
| 3 | 4 | 127 | 127 | 127 | 5,043 | 5,043 | yes |
| 3 | 5 | 154 | 154 | 154 | 5,262 | 5,262 | yes |
| 3 | 6 | 68 | 68 | 68 | 5,442 | 5,442 | yes |

The replay is equal to the record up to request 7: each of the 18 rows has the recorded numbers and the recorded text. No row has a difference between token lines and generated tokens.

### Observed: request 7 of the C1 session

The rows are in the order of the run. No row is replaced or left out. The record has 2,949 generated tokens and 5,155 cached tokens.

| Repeat | Generated tokens | Token lines | Cached tokens | Finish reason | Delivered characters: reasoning | text | tool call | Longest pause | Silent | Delivered text equal to the record |
|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|
| 1 | 2,949 | 2,949 | 5,155 | stop | 374 | 0 | 0 | 71 s | yes | yes |
| 2 | 2,949 | 2,949 | 5,155 | stop | 374 | 0 | 0 | 70 s | yes | yes |
| 3 | 2,949 | 2,949 | 5,155 | stop | 374 | 0 | 0 | 71 s | yes | yes |

Request 7: reproduced: 3 of 3. The recorded pause is 69 seconds. The three repeats have the same token identifiers.

### Observed: the arm C session

Three repeats of the replayed run of P0-5 arm C (seed 4), each on erased slots. The requests are the two calls of the prototype to the engine, with the recorded slot number: request 3 on slot 1, request 4 on slot 0.
The record of request 3 has 413 generated tokens. The record of request 4 has 4,096 generated tokens and 0 cached tokens.

| Repeat | Request | Generated tokens | Token lines | Cached tokens | Finish reason | Delivered characters: reasoning | text | tool call | Longest pause | Silent | Delivered text equal to the record |
|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|
| 1 | 3 | 413 | 413 | 0 | stop | 1,526 | 28 | 0 | 1 s | no | yes |
| 1 | 4 | 4,096 | 4,096 | 0 | length | 0 | 9 | 0 | 52 s | yes | yes |
| 2 | 3 | 413 | 413 | 0 | stop | 1,526 | 28 | 0 | 1 s | no | yes |
| 2 | 4 | 4,096 | 4,096 | 0 | length | 0 | 9 | 0 | 53 s | yes | yes |
| 3 | 3 | 413 | 413 | 0 | stop | 1,526 | 28 | 0 | 1 s | no | yes |
| 3 | 4 | 4,096 | 4,096 | 0 | length | 0 | 9 | 0 | 52 s | yes | yes |

Request 4 of arm C: reproduced: 3 of 3. The recorded pause is 51 seconds. The three repeats have the same token identifiers.

The control was equal to the record, and the two silent replies came again in each repeat.
So the recorded session on erased slots with the seed of the run is sufficient to get the silent reply.
The first replay did not get it, because it had other seeds or another cache state.

### Observed: the tokens that the stream did not deliver

Each of the six silent replies has a complete set of token lines. No token renders as empty text. Each of the six is class (a): text that the stream does not hold.
The marker `<|channel>` opens a thinking part and the marker `<channel|>` closes it.
An empty thinking part is these four tokens: `<|channel>`, the word `thought`, a line break, `<channel|>`.

| Reply | Kind of the text | Starts at token | Thinking part closed before it | Tokens not delivered | Share of the generated tokens |
|---|---|---:|---|---:|---:|
| Request 7 of the C1 session | 710 empty thinking parts, one after the other, and the start of one more | 91 | yes, at token 90 | 2,843 of 2,949 (tokens 91 to 2,933) | 96.4 % |
| Request 4 of arm C | empty thinking parts from the first token; later the start of a thinking part and a line of 11 hyphens, 364 times, up to the output limit | 1 | no thinking part with text came before it | 4,093 of 4,096 | 99.9 % |

- Request 7 of the C1 session: tokens 1 to 89 are one thinking part with text, and the stream delivered it as reasoning.
  Then the stream had no event for 70 or 71 seconds. Tokens 2,934 to 2,948 are a line of 11 hyphens and a short text in a thinking part that does not close.
  The stream delivered them as reasoning. Token 2,949 ends the turn. The reply has no answer text and no tool call.
- Request 4 of arm C: tokens 1 to 2,000 are 500 empty thinking parts. The stream had no event for 49 or 50 seconds.
  Token 2,001 is one sign that is not a marker. The stream delivered it and the two tokens after it as 9 characters of text.
  Tokens 2,004 to 4,096 are more empty thinking parts, some signs, and from token 2,275 the hyphen line in a thinking part that does not close.
  The stream had no other event for 52 or 53 seconds, up to the output limit.
- The count of not delivered tokens includes the markers and the word `thought`: the engine does not deliver them in a normal reply either.

### Hypotheses of the second replay

The replay tested none of these.

1. The rendered prompt of the two requests makes a new thinking part the most probable next text after a closed one. No experiment changed the prompt.
2. The sampler settings permit the loop: the engine log shows the sampler of each of the 27 requests with a repeat penalty of 1.000 and no other penalty for repeated tokens.
3. The state of the prompt cache changes the sampled tokens with the same seed.
   The first replay agrees with this (1,672 tokens with a full cache, 4,096 with an empty slot), but one pair does not establish it.
4. The other 33 silent replies of the records have the same cause. No other reply was replayed.

### Established causes of the second replay

- Attempt 9 of the C1 collection: the cause of the silent reply is established.
  The engine generated 710 empty thinking parts after the first thinking part, and the stream of the engine has no event for an empty thinking part.
  The client thus got no event for about 70 seconds while the engine generated 2,843 tokens.
- Request 4 of the replayed run of P0-5 arm C (seed 4): the cause of the silent reply is established. It is the same: empty thinking parts from the first token up to the output limit.
- Established for the two requests: the reply is a function of the session, the seed of the run and the erased slots. It came 3 of 3 times with the same token identifiers.
  So the load, the time and the path through the relays are not necessary for it.
- Not established: why the model generates empty thinking parts at these two points. See the hypotheses.
- Not established: the cause of the other 33 silent replies.

## Title request replay: script 3 with seed 11

A title request is the side call with which the client asks the model for a session title.
In attempt 4 of the second C1 collection (script 3, seed 11), two requests with a prompt of 501 tokens did not end.
The run has no record. See "Second collection" in the [session supply report](context-replay-session-supply.md).
This experiment sent the recorded title request of script 3 to the stock engine again, with the seeds 9, 10 and 11.

Result: reproduced: 3 of 3. Each of the three replays with seed 11 reached the limit of 4,096 tokens.
The three replays have the same 4,096 tokens. The thinking part repeats one unit and does not close.
The reply is not a silent reply: the stream delivered the repeated text as reasoning text, and the longest pause is 1 second.

### Setup

The body is the recorded body of script 3, request 1, of the first C1 collection.
The record of seed 9 and the record of seed 10 hold the same body: the two have one SHA-256.
The body has 501 prompt tokens. The replay added an output limit of 4,096 tokens to it.

The replay has two differences from the request of attempt 4:

- The output limit is 4,096 tokens. The relay of the harness had sent `max_tokens` 340,000.
- The slots do not hold the sessions of attempts 1 to 3. The driver erased the two slots before each pair.
  The engine log of attempt 4 shows that the slot of the first title request was also empty.

| Item | Value | Compared with `suite/collect2.sh` |
|---|---|---|
| Engine build | b12921-08dc1cea9 | same |
| Runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` | same |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` | same |
| Engine flags | `--parallel 2 -c 65536 --no-kv-unified --device CUDA0 -ngl 99 --verbosity 4 --fit off --flash-attn on -ctk f16 -ctv f16 -b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 0 --slot-save-path` | same |
| Container name, port, log folder | new for this booking | different |
| Engine properties | equal to the second collection in each field but the random media marker | same |
| Path to the engine | direct | The request of attempt 4 went through the harness relay. |
| Script | `scripts/research/phase0_silent_replies.py`, SHA-256 `455dc856581cf31b2a8aef7690aea3475d80f782bfc95ae1248dbda18279e55a` (commit `3b1fd459`) | |
| Booking | `gpu-UG9D65`, 20 minutes requested, 2026-12-06 15:10:04 to 15:20:50 UTC, 10.8 minutes used, exit status 0 | one booking |

The private suite commit `7c273052` holds the body file, the driver and the engine command.
Its date is 2026-12-06 15:00:22 UTC, 9.7 minutes before the start of the booking.
The driver imports `replay_pair` and `pair_row` from the script and writes each pair to its own file.
The order of the seeds was frozen in the driver: 9, 10, 11, 11, 11. The stopping rule was three replays with seed 11.

### Observed

#### Control: seeds 9 and 10

| Seed | Generated tokens, delivered request | Generated tokens, raw request | Recorded generated tokens | Finish reason | Pair |
|---:|---:|---:|---:|---|---|
| 9 | 574 | 574 | 574 | stop | valid |
| 10 | 765 | 765 | 765 | stop | valid |

The replay equals the record: each control gave the recorded number of generated tokens.
In each control the thinking part opened one time and closed one time, and the reply has visible text (21 and 25 characters).

#### Seed 11

The rows are in the order of the run. No row is replaced or left out.

| Replay | Generated tokens, delivered request | Generated tokens, raw request | Finish reason | Delivered characters: reasoning | text | tool call | Longest pause | Pair |
|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 4,096 | 4,096 | length | 14,640 | 0 | 0 | 1 s | valid |
| 2 | 4,096 | 4,096 | length | 14,640 | 0 | 0 | 1 s | valid |
| 3 | 4,096 | 4,096 | length | 14,640 | 0 | 0 | 1 s | valid |

- Reproduced: 3 of 3.
- The raw requests of the three replays have the same 4,096 token identifiers.
- For each pair, the walk of the raw tokens along the delivered text used all of the delivered text.
  So the raw output is the source of the delivered text, also where the two counts are equal only because of the limit.
- Each of the 10 requests of the booking started with no cached prompt tokens (engine log of the booking).

SHA-256 of the private pair files:

| Pair | Seed | SHA-256 |
|---:|---:|---|
| 1 | 9 | `3d59993fdef941373e9b7a0add9ba4790752f73ecf0a06ddc8ebec6740ef0602` |
| 2 | 10 | `65fa1cb2c4a7d9d99262e470408c609f33f7c104d7efdb959fde88bb9f4fce14` |
| 3 | 11 | `4b3dc748a29a75c865336cf4268b0879e6771fc44f6ca52349719b70582ace96` |
| 4 | 11 | `758b5c2ad920a6521d66832a7ed57d471780f6b95e3d885841077e3dba78327d` |
| 5 | 11 | `03cf08fd872c2d743c308d12573fd1c77afe5fcf749d385c430fd91fd0feb8c0` |

#### The class of the generated tokens of seed 11

The three valid pairs are in class (a), text that repeats. The numbers are the same for each of the three pairs.

- Kind of the unit: lines of reasoning text with words in quotation marks. The unit is not a template marker and not a line of signs.
- Length of the unit: 22 tokens (79 characters).
- Start: the exact repetition starts at token 2,390 and continues to the limit: 77.6 units in 1,707 tokens.
  The unit occurs for the first time at token 2,279. The 4,096 tokens have only 241 different token identifiers.
- The thinking part did not close. The raw output has one opening marker (`<|channel>`) at token 1 and no closing marker (`<channel|>`).
- Tokens that the stream did not deliver: 2 of 4,096 (0.05 %), the opening marker and the word `thought` after it.
  673 more tokens (16.4 %) are spaces only. The walk ignores spaces, so it cannot tell if the stream delivered them.

#### The engine log of attempt 4

- Task 7566 had a prompt of 501 tokens and started in an empty slot with no cached prompt tokens.
  It generated 32,267 tokens in 787 seconds, until the window of the slot was full.
- Four work requests came after it. The fourth ended at log time 19:29.695.
- Task 40073 came at log time 19:31.999, 2.3 seconds after the fourth work request.
  Its slot check gives 501 of 501 tokens equal to the start of the slot of task 7566. So its prompt is the prompt of task 7566.
  The engine processed the full prompt again, with no cached prompt tokens. The task generated 27,212 tokens until the booking ended.
- The relay sends each request to the engine one time (`scripts/eval/phase0_relay.py`, function `send_upstream`).
  It adds the seed of the run to each model call (function `upstream_request`).
- The first collection has one title request in each run of script 3 (seeds 9 and 10), not two.
- The delivered stream of each replay with seed 11 holds 0 characters of text. So the client got no title text from this reply.

### Hypotheses

- (a) "The same class as the silent replies": not correct in one part. The thinking text repeats, as in hypothesis 1 of the first replay.
  But the stream delivered the repeated text, and no pause is longer than 1 second. The replay does not explain a silent reply.
- The repetition continued after token 4,096 in attempt 4, until the window was full. The replay stopped at 4,096 tokens, so it did not observe this.
  The engine log agrees with it: task 7566 ended only when the window was full.
- (b) The reason why the client sent the title request again is that the first reply gave no title. This stays a hypothesis.
  The build did not read the rule in the source of the client (OpenCode 2.2.7).
- Why seed 11 starts the repetition and seeds 9 and 10 do not is not known. No test of this was made.

### Established causes

A cause is established here only with a valid pair.

- The title request of script 3 with seed 11 gives thinking text that repeats and does not close, on this engine build with this model file.
  Three valid pairs with the same tokens show it. The request has no output limit in the harness, so nothing stopped the reply before the window was full.
- The first 4,096 tokens of task 7566 and of task 40073 are this text. The same body, the same seed and a slot with no cached prompt tokens
  gave the same tokens in 3 of 3 replays, and the controls gave the recorded token counts.
- The client sent the same title request again. The engine log (the same 501 prompt tokens), the relay (one send for each request)
  and the delivered stream (no title text) agree.
- Attempt 4 moves from "not decidable from the record" to this cause for its two requests that did not end.
  The group of attempt 4 by Part 5, section 5.1, rule 5 stays with the session supply report.

### What the result does and does not show

- It shows one request and one seed. It does not show how frequently a title request repeats its thinking text.
- It does not show the tokens of attempt 4 after token 4,096.
- It does not show a defect of the engine: the engine delivered what the model generated.
- A repair is not part of this experiment.

## Open work

The second replay did the three points of the first replay: the replay with seed 10, the raw output from the same generation, and the seed of arm C.

- Find why the model generates empty thinking parts at the two replayed points.
- Replay the other 27 silent replies of P0-5 arm C and the 6 of the other record sets, or find a rule that decides the cause from the recorded stream.

The endpoint had a check for silent replies, with the switch `SilentChecks`. The switch was always off in the product.
The check stopped a streamed reply when the engine had generated 1,000 tokens more than it delivered, and repaired it as a loop.
The [measurement of 2026-12-15](silent-reply-check-measure.md#results) gave the result DELETE CODE:
only 1 of 113 recorded silent requests gave a silent reply again with the newest model file. Thus the code of the check is deleted.
Its last version is `services/proxy/internal/endpoint/silent_check.go` at the commit `0d3bf932012491dfb063db4e344bcde0267766aa`.

The check read the token count of the slot. It did not read which request the slot held. With one slot this was correct at the engine commit `1579b025`, for two reasons from the engine source (`tools/server/server-context.cpp`):

- For a streamed request, the engine sends the status and the headers only when the slot starts this request. The endpoint started the check after the headers.
- The engine sets the count to 0 when it releases a slot.

One run on 2026-12-12 agrees (booking `gpu-PEJ8VE`, build `b1-1579b02`, four slots, the two requests named slot 0).
Request A generated 1,499 tokens in 31.7 seconds. Request B was sent 1.4 seconds after the start of the run and waited for slot 0.
During the wait, `GET /slots` showed the count of A, up to 1,490. The headers of B came 0.16 seconds after the end of A.
The next `GET /slots` showed a new task with a count of 3.

The measurement also sent two requests at the same time to an engine that was started with one slot. The [check passed](silent-reply-check-measure.md#validity-checks-before-score):
the second request got its headers after the end of the first one, and no reply was cut.

## Phase 2 title limit

The endpoint preserved both control titles. It stopped seed 11 at 1,024 generated tokens, saving 3,072 tokens against each archived replay.

### Three seeds on an empty cache

The client was OpenCode 2.2.7. We sent script 3, request 1, through the registered `POST /v1/chat/completions` route.
The original client bodies for seeds 9 and 10 were identical. Both requested streaming and usage counts. Neither supplied tools or an output limit.
We added only the sampler seed. The endpoint supplied the output limit and requested slot 1.

The engine used build `b12921-08dc1cea9` and the archived two-slot configuration.
The runtime image digest was `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`.
We verified the Gemma 4 12B Q4_K_M model file against SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.
Before each seed, we erased both engine slots. Every reply reported 501 prompt tokens and zero cached tokens.
The endpoint log gave the requested slot. The engine task log gave the actual slot. Elapsed time includes the full streamed reply.

| Seed | Archived output tokens | Endpoint output tokens | Elapsed seconds | Endpoint finish | Actual slot | Visible title |
| ---: | ---: | ---: | ---: | --- | ---: | --- |
| 9 | 574 | 574 | 13.016 | `stop` | 1 | 21 characters, same as archived |
| 10 | 765 | 765 | 17.244 | `stop` | 1 | 25 characters, same as archived |
| 11 | 4,096 | 1,024 | 23.224 | `length` | 1 | Empty |

The archived controls stopped normally with the same titles. The original collection took 13.294 seconds for seed 9 and 17.549 seconds for seed 10.
The archived seed 11 hit the 4,096-token limit three times. Each stream had an empty title.
Its exact repetition started at token 2,390. The new limit stopped generation before that point. [Archived replay and engine settings](#title-request-replay-script-3-with-seed-11)

### Work cache

We replayed the two work requests from the published cache probe through the endpoint.
Each sequence began with an empty cache. All probe requests enabled prompt caching and generated one token.
The one-slot run used 32,768 context tokens and disabled the host prompt cache, as in the reference probe.
The work requests selected slot 0. The endpoint selected the slot for the inserted title.
The last two columns give the engine's reported cached tokens on the next work request. [Reference probe](prompt-cache-replay.md)

| Configured slots | Requested title slot | Actual title slot | Without title | With title |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 5,094 | 0 |
| 2 | 1 | 1 | 5,094 | 5,094 |

The title request record flags possible displacement when it uses slot 0.
The separate `cached_prompt_tokens` field records the title's own `timings.cache_n`. Only the comparison on the next work request measures lost reuse.
For complete replies of 1 MiB or more, the endpoint skips the timing record and forwards the entire reply.

The first booking (`gpu-VD8R5R`) reproduced all three title outcomes.
Its synthetic next-work request reused zero tokens both with and without an inserted title.
That comparison could not measure displacement. The table uses the reference work requests from the confirmation booking (`gpu-KNCE2R`).

### Verification

After the measurements, the work branch added progress messages for queued streams.
We compared the measured and integrated handlers with a recording engine.
For each of the three original requests, both handlers sent identical bytes to the engine and forwarded the archived stream in full.
This comparison checked transport behavior. The elapsed times above come from the model booking.

The private confirmation driver reads request 1 from the original `c03-A-s9.jsonl` and `c03-A-s10.jsonl` recordings.
The comparison driver at private suite commit `7c273052` supplies the archived controls. Its prepared replay body already contains a 4,096-token limit.
The private evidence has these SHA-256 fingerprints.

| File | SHA-256 |
| --- | --- |
| Confirmation script (`confirm.sh`) | `f008fe82ec52426551200ddbcda854bce98e74a26e3f4f5a216394527f55b4da` |
| Comparison driver (`confirm.py`) | `f07a4babad78cef1c73630861eb26fc341efba31c41cd670ae684071692a255d` |
| One-slot results | `1668acea4eba18f89a99e4a1b6b11cb88b82d19d40e35ba99d4946a23a45ef64` |
| Two-slot results | `16a9d6ab687b5cb08b70274402aef593a66ecd3c2730e30af0fc4e1d40f05512` |

Set `REPLAY_DRIVER` to the confirmation script on the evaluation machine.

```sh
gemba-gpu-run --minutes 10 --on-vm -- bash "$REPLAY_DRIVER"
```

The public fixture keeps the exact recorded system prompt and replaces the user conversation. Run these checks from the repository root.

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.12 go test -race -count=1 -run 'Test(RecordedTitle|Title|LargeTitle)' ./internal/endpoint)
(cd services/proxy && GOTOOLCHAIN=go1.26.12 go test -race -count=1 ./...)
python3 -m pytest -q tests/infrastructure/supply/test_conformance_privacy.py
make verify
```
