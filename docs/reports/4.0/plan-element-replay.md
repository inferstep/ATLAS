# Registration for the paired replay of the plan element

Registered on 2026-12-23, before any scored call. [Issue #1185](https://github.com/inferstep/ATLAS/issues/1185). Part 3, sections 3.6 and 3.7, and Part 8, section 8.2.

The [plan element](plan-element.md) asks the model for a short plan of the work that is left.
The endpoint writes this plan at the end of the **packet**, the one message of the [compiled prompt](compiled-prompt.md) that replaces the old messages of a long request.
The **plan call** is the private call to the model that asks for the plan. A **step** is one assistant message with tool calls and all its results.

The replay sends stored requests to the engine with the plan element off and on. It counts the invalid first replies in both positions.
It has the design of the [paired replay of the compiled prompt](compiled-prompt-replay.md). This page gives each value again.

**The selection made model calls before this registration.** The engine answered the plan calls of the selection, because a request needs a real plan.
The plans are inputs of the replay. The selection sent no request of the replay to the engine, and no reply was scored.

## Question and decision

The question: does the plan element change the rate of invalid first replies of the engine for the same request with a packet?
The answer decides only if the plan element can go into an integrated round. It does not switch the plan element on.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `PlanElement` of the endpoint.

| Position | `Masking` | `CompiledPrompt` | `PlanElement` | Name in the tables of the script |
| --- | --- | --- | --- | --- |
| The baseline | on | on | off | plan-element off |
| The candidate | on | on | on | plan-element on |

A commit with these blobs is the candidate. The files decide the engine bodies, the plan calls and the replay:

| File | Git blob |
| --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `4796eb53fc0d59a706ec3482a772b6a9068f6d2b` |
| `services/proxy/internal/endpoint/compaction.go` | `56e4f9704c3665c157f5f044ac710a1dc8835016` |
| `services/proxy/internal/endpoint/compiled_prompt.go` | `eca75a9609771278e36577c2a9f18b979892cb48` |
| `services/proxy/internal/endpoint/mask.go` | `9bd893da337bbade1b649f140e9ff84dfa8fe7a0` |
| `services/proxy/internal/endpoint/plan_element.go` | `99c2896927536eecd866bb3b06bb0a0fee67bfaa` |
| `services/proxy/internal/endpoint/slots.go` | `ea0ebce0a2a360688fbb7b8435fa20e9a237b38d` |
| `services/proxy/internal/endpoint/title.go` | `f85cff4a080858786508ee6f893355c30a4fe021` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `f905e36f17c9fe87911f8edc8a829dac75861889` |
| `services/proxy/internal/endpoint/profiles/profiles.go` | `01b3d169ad1f87462effc8e9e0f1b82ce81d0e6e` |
| `services/proxy/internal/compiler/compiler.go` | `cced9642c81fd7f52b87ad77bfed90b782676ac7` |
| `services/proxy/internal/ledger/ledger.go` | `4f0ea0caa1efa6a8d146ff1aac32d62cdfb84599` |
| `services/proxy/internal/ledger/user_text.go` | `3d518fa44620f805eefb0b9b8bf795aeb58f5160` |
| `services/proxy/internal/openai/history.go` | `96b805655cf2b41187579d6320405412335832e9` |
| `services/proxy/internal/session/compaction.go` | `fbb284a785e78444e7727edda5d73135dc09509e` |
| `services/proxy/internal/session/history.go` | `88d1a9ba717358507dcbe86101ad9f92be0ea2e6` |
| `services/proxy/internal/session/identity.go` | `6362771de84212038c73956f10245dd985ff6624` |
| `services/proxy/internal/session/log.go` | `46d736a8caa3629d953b493b3a2d4de3101ba401` |
| `services/proxy/internal/session/record.go` | `c5d21f1e7c10cc4e70e678b764e72705b5c535f4` |
| `services/proxy/internal/session/results.go` | `c7cae50a63e05a86bd91096a1626778325e46aac` |
| `services/proxy/internal/session/store.go` | `d29087972635c6516706478173f5f91d01a30a29` |
| `services/proxy/internal/session/turn.go` | `6a04b97d03f007285d5f5b9452506c0a2d1e4e3e` |
| `services/proxy/internal/transcript/calls.go` | `b1bfdc77fc70ca710daa26ecee33cd078c1b8ccd` |
| `services/proxy/internal/transcript/transcript.go` | `dc03c447985b8cae2af79347f5538a2e6cec4d41` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/profiles/clients/opencode.json` | `628760371d1ac1ff0bdc45142b762a686e396e37` |
| `scripts/research/client_results.py` | `159c82a0ef741c15b4e4515075ac6dfda37fe68e` |
| `scripts/research/masking_replay.py` | `157adbff7c26b979f8928b0246ae60aa20c22967` |
| `scripts/research/masking_screen.py` | `2c4668649bcb6b09d52545857ac5de58d85cc8c9` |

The selection ran from commit `0bf0f0978b7e31c255f6f9063dcc8fc0d1433372`. That commit has these same blobs, except the blob of `masking_replay.py`.
The selection used its blob `40ed5b59e515812275e3d6b79e46ed6c96ac60a0`. The newer blob only gives names to two texts that the script repeated: a content type and a line of the result tables.
A comparison of the two parsed scripts, with the texts put back in the place of the names, found no difference. So the selection stays valid, and the build did not repeat it.

If a blob on `dev` is different before the first scored call, do one of these two steps:

- Write a dated amendment on this page with the new blob and its reason.
- Run the replay script from the commit of this registration.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `5217ab47bb6d0e967444a37d34ce7eb198f9f5492069d832aaa3ecb046c26df3`.
The [commands](#commands) give its build command. It runs the product chat handler with a slot of 32,768 tokens and an output of 4,096 tokens.
The flag `-plan-element` gives the position. The flag `-clean-history` is on in both positions.
It removes the progress text of ATLAS from the returned history, [as the product does](compiled-prompt-replay.md#check-of-the-selection).

## Sample rule

Use these two round folders, in this order:

1. `pass1` of the [chance rate round](chance-rate-and-session-reach.md)
2. The position with 4,096 output tokens of the [third round of the output limit test](output-limit-test-third-round.md)

Use only the runs with the client image of the [engine table](#engine).
Send each stored client request of a run in its order to two launchers, one for each position. The endpoint keeps a plan in its session store and uses it again in later requests.
Send the recorded headers, but not the recorded authorization.

The launchers send their model calls to the script:

- For a plan call, the script erases the engine slots, adds the engine seed 12 and sends the call to the engine. It changes no other field. The launcher gets the answer of the engine.
- For each other model call, the launcher gets the recorded reply of the request. The engine does not get this call.

A **request** is a distinct client work request with tools.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs. A repeated request goes to the launchers again, but it counts one time.
A request is **eligible** when the two engine bodies differ as JSON. So a request without a valid plan is not eligible.

The selection stops with an error in these cases:

- A launcher makes more than one model call for a request. A plan call does not count here.
- The engine gives no token count.
- The engine does not answer a plan call, refuses it or stops in its reply. An answer without the fixed form of a plan is a normal outcome.
- No run has the client image.

The selection counts one time. A technical fault is the only reason to repeat it, and this page then reports each selection and its fault.
The number of eligible requests or of valid plans is never such a reason.

## Counts before the replay

The selection ran one time, on 2026-12-23. No technical fault occurred. With 392 eligible requests, the replay draws 150 of them and uses the seeds 12 to 15.

| Count | Value |
| --- | ---: |
| Client requests sent | 4,499 |
| Client requests with no recorded reply | 4 |
| Work requests | 4,141 |
| **Eligible requests** | **392** |
| Eligible requests after a compaction | 87 |
| Runs with the client image | 216 |
| Runs with an eligible request | 68 |
| Repeated requests with other engine bodies | 0 |

These are the outcomes of the compiled prompt and of the plan element in the position "on":

| Stage | Outcome | Requests |
| --- | --- | ---: |
| Compiled prompt | `sent` | 437 |
| Compiled prompt | `too_large` | 9 |
| Plan element | `made` | 120 |
| Plan element | `reused` | 272 |
| Plan element | `invalid` | 41 |
| Plan element | `too_large` | 4 |

| Plan calls | Value |
| --- | ---: |
| Plan calls | 163 |
| Valid answers | 122 (75 %) |
| Generated tokens, median and maximum | 97 and 400 |
| Seconds, median and maximum | 8.3 and 14.5 |

| Plan calls in a run | Runs |
| ---: | ---: |
| 0 | 145 |
| 1 | 34 |
| 2 | 14 |
| 3 | 9 |
| 4 | 6 |
| 5 | 2 |
| 6 | 4 |
| 7 | 1 |
| 9 | 1 |

The valid answers are the 163 plan calls without the 41 `invalid` answers. Two of the 122 valid plans did not fit in the request, so 120 have the outcome `made`.
The output limit of 400 tokens stopped at most 2 of the 41 invalid answers. The script does not keep an invalid answer, so this page gives no cause for the others.

The manifest has the SHA-256 `45774ebcac33a72593af2de5b7d2d550502c34ab1f9d72d3ed09ee48ae6e161a`.

**Comparison with the [first count of the plan element](plan-element.md#the-result-of-the-replay).** That count called no model.

| Count | First count | This selection |
| --- | ---: | ---: |
| Client requests | 4,321 | 4,499 |
| Requests that qualify for a packet | 407 | 446 |
| Packets | 393 | 437 |
| Packets with a plan | 383 | 392 |
| Plan calls | 114 | 163 |
| Largest number of plan calls in a run | 5 | 9 |

Two differences between the methods explain these numbers:

- **Other records.** Both counts have 216 runs, and both use the position with 4,096 output tokens. The first count also used the position with 12,288 output tokens. This selection uses the chance rate round in its place.
- **Real answers.** The first count used a fixed answer that was always valid. Here, 41 answers were invalid. The endpoint stores no invalid answer, so the next request with a packet causes a new plan call. This gives more plan calls in a run and more packets without a plan.

The compiled prompt sent the same 437 packets in the [selection of its own replay](compiled-prompt-replay.md), which used the same two folders.

## Draws of the replay

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use the engine seeds 12 to 15. With fewer than 75 eligible requests, use the seeds 12 to 19.
- With fewer than 40 eligible requests, make no replay. The outcome is INCONCLUSIVE.
- A **pair** is one request and one seed in both positions. The draw gives at most 600 pairs.

Replay the pairs in the order of the sorted sample, then of the seed.
Send the position "off" first in pairs 0, 2, 4 and so on. Send the position "on" first in pairs 1, 3, 5 and so on.

## Engine

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, from the [registered artifacts](registered-artifacts.md) |
| Client image of the records | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Slots | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), with slot saving |
| Context checkpoints | 8 |
| Other engine settings | The [fixed settings](chance-rate-and-session-reach.md#fixed-settings) of the chance rate round |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Output limit | 4,096 tokens in the replay, as in each recorded request. 400 tokens in a plan call. |

These are the values of the [replay of the compiled prompt](compiled-prompt-replay.md#engine). The selection used the same engine.
Check the SHA-256 of the model file before the first call of each booking.
Erase the slot cache before each call. Send each body as the launcher sent it, and add only the `seed` field.

## Measure and rule

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the plan element on − invalid with it off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 is the margin of the earlier replays. We keep it, so that the results have the same meaning.

## Information counts

No outcome reads these counts. The report of the replay gives them:

- the plan calls of the selection, with their outcomes, generated tokens and time
- the prompt tokens and the elapsed seconds of each position, and so the tokens that the plan adds
- the **repeated calls** of each position: the tool calls of a reply with the same tool name and the same arguments as a tool call in the "off" body of the same request
- the **replies without a tool call** of each position. An engine error is not a reply, so it does not count here.

The script compares the arguments as JSON. So a different order of the fields or different spaces make no difference.

## Effects of the outcome

The switch stays off in all three outcomes, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

- **NO HARM**: the plan element stays eligible for an integrated round.
- **HARM**: a new work item searches the invalid replies for a defect that a repair can remove.
- **INCONCLUSIVE**: the plan element stays eligible. The registration of an integrated round that contains it must name this outcome.

The replay runs one time. It has no second run with other seeds or another sample.

## GPU cap

The cap is 14 hours of the graphics processing unit (GPU) for the selection and the replay together, bookings included.
The selection used 0.59 GPU hours. If the cap stops the replay, its outcome is INCONCLUSIVE.

## Limits

- Only 68 runs have an eligible request, so the bounds can be wide. The first count of the plan element had 57 runs with a packet.
- The requests come from one client and one model file, and each plan comes from one engine seed.
- The stored sessions had no plan. In a session with the plan element on, the later requests can be different.
- The replay reads only the first reply to a request. It measures no repair, no later turn and no correct work, and it does not grade a plan.
- The baseline is the compiled prompt, not the product today. The [replay of the compiled prompt](compiled-prompt-replay.md) measures the harm of the baseline itself.
- The script erases the engine slots before each plan call. The product keeps the prompt cache, so a plan call in this selection takes longer than in the product.
- The "off" body holds the tool calls of only the newest steps. So a call that repeats an older step is not a repeated call here.
- This page claims no gain of the plan element.

## Private records

The manifest and the replay rows stay on the development server, because they hold private request text and the text of the plans.
This page gives only counts and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the two files.
The field `plan-element` of a row holds the switch position.

## Commands

Run these commands on the development server, from a checkout with the blobs of the candidate.
`OUT` is the private folder. `CHANCE` is the folder `pass1`, and `LIMIT` is the folder with 4,096 output tokens. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.

The selection for this page used these commands in a GPU booking:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch plan-element \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" --manifest "$OUT/manifest.jsonl" "$CHANCE" "$LIMIT"
```

The replay starts with a check of the SHA-256 value of the manifest. It continues with the open pairs in each booking. The score needs no engine:

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch plan-element --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch plan-element --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
