# Registration for the paired replay of the compiled prompt

Registered on 2026-12-22, before any replay call. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184). Part 3, section 3.7 and Part 8, section 8.2.

The [compiled prompt](compiled-prompt.md) replaces the messages before the five newest steps of a long request with one message, the **packet**.
The **ledger** gives the facts of the packet. It is a list of facts that ATLAS reads from the messages of the session.
A **step** is one assistant message with tool calls and all its results.

There are two replays, and each one sends stored requests to the engine with the compiled prompt off and on:

- The **harm replay** counts the invalid first replies in both positions. It has a rule and an outcome.
- The **time replay** measures the seconds of each request with the prompt cache. It is information only.

The harm replay has the design of the [paired replay of product masking](product-masking-replay.md). This page gives each value again.

## Question and decision

The question: does the compiled prompt change the rate of invalid first replies of the engine for the same request?
The answer decides only if the compiled prompt can go into an integrated round. It does not switch the compiled prompt on.

## Candidate

The two positions have the switch `Masking` on. They differ only in the switch `CompiledPrompt` of the endpoint.

| Position | `Masking` | `CompiledPrompt` | Name in the tables of the script |
| --- | --- | --- | --- |
| The baseline | on | off | compiled-prompt off |
| The candidate | on | on | compiled-prompt on |

A commit with these blobs is the candidate. The files decide the engine bodies and the replay:

| File | Git blob |
| --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `3d72f0342fc710c50e5f55c13f702a56ea6cc9b6` |
| `services/proxy/internal/endpoint/compaction.go` | `56e4f9704c3665c157f5f044ac710a1dc8835016` |
| `services/proxy/internal/endpoint/compiled_prompt.go` | `7867bc6e18e715bcfef74b1f2a180acc148baeba` |
| `services/proxy/internal/endpoint/mask.go` | `9bd893da337bbade1b649f140e9ff84dfa8fe7a0` |
| `services/proxy/internal/endpoint/plan_element.go` | `61735607c132397f9222c532901efe78e873afec` |
| `services/proxy/internal/endpoint/slots.go` | `ea0ebce0a2a360688fbb7b8435fa20e9a237b38d` |
| `services/proxy/internal/endpoint/title.go` | `f85cff4a080858786508ee6f893355c30a4fe021` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `e901dadcadb41883b36a448cf361d5eeea47c75d` |
| `services/proxy/internal/endpoint/profiles/profiles.go` | `01b3d169ad1f87462effc8e9e0f1b82ce81d0e6e` |
| `services/proxy/internal/compiler/compiler.go` | `823749f50299ec737725087dfc98d08dd7ab22f6` |
| `services/proxy/internal/ledger/ledger.go` | `aceb2f0dd61f9e6a00930e139892b22ca17fe3e9` |
| `services/proxy/internal/ledger/user_text.go` | `e2f12eb8811aa71ef93fc451e34fb178a11d4411` |
| `services/proxy/internal/openai/history.go` | `96b805655cf2b41187579d6320405412335832e9` |
| `services/proxy/internal/session/compaction.go` | `fbb284a785e78444e7727edda5d73135dc09509e` |
| `services/proxy/internal/session/history.go` | `88d1a9ba717358507dcbe86101ad9f92be0ea2e6` |
| `services/proxy/internal/session/identity.go` | `6362771de84212038c73956f10245dd985ff6624` |
| `services/proxy/internal/session/results.go` | `c7cae50a63e05a86bd91096a1626778325e46aac` |
| `services/proxy/internal/session/store.go` | `d29087972635c6516706478173f5f91d01a30a29` |
| `services/proxy/internal/session/turn.go` | `6a04b97d03f007285d5f5b9452506c0a2d1e4e3e` |
| `services/proxy/internal/transcript/calls.go` | `b1bfdc77fc70ca710daa26ecee33cd078c1b8ccd` |
| `services/proxy/internal/transcript/transcript.go` | `dc03c447985b8cae2af79347f5538a2e6cec4d41` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/profiles/clients/opencode.json` | `628760371d1ac1ff0bdc45142b762a686e396e37` |
| `scripts/research/masking_replay.py` | `4edb739dab19bba514c1992b4a50d19887f11943` |
| `scripts/research/masking_screen.py` | `2c4668649bcb6b09d52545857ac5de58d85cc8c9` |

If a blob on `dev` is different before the first scored call, do one of these two steps:

- Write a dated amendment on this page with the new blob and its reason.
- Build the launcher and run the replay script from the commit of this registration.

On 2026-12-23, a merge of `dev` changed some of these files after the registration. The replay uses the second step: it builds from commit `bdeb0aca7b6b805adb28557f58cdb2396245e44f`.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `6aa706092a694e8d53825cc28902cb7ebba96ed6a3df2654ae36421bf14441d8`.
It runs the product chat handler with a slot of 32,768 tokens and an output of 4,096 tokens. The flag `-compiled-prompt` gives the position.
The flag `-clean-history` is on in both positions. It removes the progress text of ATLAS from the returned history, as the product does (see [the check](#check-of-the-selection)).

## Sample rule

Use these two round folders, in this order:

1. `pass1` of the [chance rate round](chance-rate-and-session-reach.md)
2. The position with 4,096 output tokens of the [third round of the output limit test](output-limit-test-third-round.md)

Do not use the position with 12,288 output tokens of that round. Its output limit is not the limit of the product, 4,096 tokens.

The replay [on stored records](compiled-prompt.md#the-replay-on-stored-records) of 2026-12-22 already used the second folder to check the form of the compiled prompt.
It made no model call. So no reply of a model to a compiled prompt had an effect on this sample.

Use only the runs with the client image of the [engine table](#engine).
Send each stored client request of a run in its order to two launchers, one for each position.
These are the title requests, the summary requests and the work requests. The compiled prompt needs them: after a **compaction** (the client replaces the old messages with a summary),
it uses the user messages from before the compaction, and the session store of the endpoint holds them.
Send the recorded headers, but not the recorded authorization. Give each launcher the recorded reply of the request.

A **request** is a distinct client work request with tools.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs. A repeated request goes to the launchers again, but it counts one time.
A request is **eligible** when the two engine bodies differ as JSON.

The selection stops with an error in these cases:

- A launcher makes more than one model call for a request.
- The engine gives no token count.
- No run has the client image.

The selection needs only token counts. It ran on the processor with the engine image and the model file of this page. It used no graphics processing unit (GPU), and the engine wrote no reply.

## Check of the selection

Before the selection, the same script read the two positions of the third round, 4,096 and 12,288 output tokens.
The earlier replay on stored records read the same records with a Go test. This table compares the counts, with repeated requests included:

| Count | Earlier replay | This script, first version | This script, final version |
| --- | --- | --- | --- |
| Client requests read | 4,321 | 4,321 | 4,321 |
| Requests that qualify for a compiled prompt | 407 | 491 | 407 |
| Compiled prompts sent | 393 | 476 | 393 |
| Compiled prompts too large | 14 | 15 | 14 |
| Compiled prompts sent after a compaction | 146 | 162 | 146 |
| Runs with a compiled prompt | 57 | 72 | 57 |

The first version was different for one reason. The recorded messages hold progress text of ATLAS and the thinking of rejected drafts.
About 92 % of the recorded work requests hold such text (3,785 of 4,099). The product removes it before it counts the tokens, but the launcher did not remove it.
So the requests were longer than in the product, and more of them reached the start size of the compiled prompt.

This was a fault of the tool. The final version of the launcher has the flag `-clean-history`, which calls the cleanup function of the product.
The launcher still has no form checks. They answer an invalid recorded reply with a repair call, and the replay needs one model call for each request.
On 12 runs, the engine bodies with this flag and with the form checks were equal as JSON: 648 of 648.
After the repair, no difference is left.

The check used a launcher from before three merges of `dev`. The merges added the switches `TextGates`, `SessionScope` and `PlanElement`, and all three are off in this replay.
The selection with the registered launcher shows that the last two merges changed no engine body (see [the counts](#counts-before-the-replay)).

## Counts before the replay

The selection ran on 2026-12-22, and again on 2026-12-23 with the registered files. These counts use no reply of the model:

| Count | Value |
| --- | --- |
| Distinct work requests | 4,141 |
| Requests with no engine call | 0 |
| Eligible requests | 437, from 71 runs |
| Eligible requests after a compaction | 94 |
| Requests in the sample | 150, from 51 runs |
| Pairs of the draw | 600, with the seeds 12 to 15 |
| Records with no stored reply, which got the short fixed reply | 4 |
| Repeated requests with other engine bodies | 0 |
| SHA-256 of the manifest | `370f62dab3c2a15014658c7dfb5489f05b3e73078acfd129dad332e497530c8a` |
| SHA-256 of the file of ordered bodies | `a6fe0167819c0cadc4bfd5e41b6503f0eaeefaa2fc5776a14b14b68dfac229a4` |

The number of eligible requests is more than the minimum of 40, so the replay can run.
The selection ran four times. The first two runs used the launcher from before the switch `SessionScope`, and the third run used the launcher from before the switch `PlanElement`.
The fourth run used the registered launcher and script. All four runs gave the same two SHA-256 values.

The outcomes of the log stage `compiled_prompt` for the work requests:

| Outcome in the log | Requests |
| --- | --- |
| `sent`: the engine gets the compiled prompt | 437 |
| `too_large`: the compiled prompt does not fit, and the engine gets the request of the position "off" | 9 |

The number of `sent` outcomes is equal to the number of requests with different engine bodies.

## Draws of the harm replay

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use the engine seeds 12 to 15. With fewer than 75 eligible requests, use the seeds 12 to 19.
- With fewer than 40 eligible requests, make no harm replay. The outcome is INCONCLUSIVE, and only the time replay runs.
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
| Output limit | 4,096 tokens in the harm replay, as in each recorded request. One token in the time replay. |

These are the values of the [replay of tuned masking](tuned-masking-replay.md#engine).
Check the SHA-256 of the model file before the first call of each booking.
In the harm replay, erase the slot cache before each call. Send each body as the launcher sent it, and add only the `seed` field.

## Measure and rule of the harm replay

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the compiled prompt on − invalid with it off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 is the margin of the masking replay. We keep it, so that the results have the same meaning.

## Time replay

The harm replay erases the cache before each call, so its times are not the times of a session. The time replay keeps the cache in a run.

- The file of ordered bodies holds the engine bodies of each work request, in both positions, for each run with an eligible request.
- Draw 20 of these 71 runs with `random.Random(831)` from the sorted run names.
- For each run and position, erase the slot one time. Then send the bodies in their order to the same slot, with no erase between them.
- Send the position "off" first in runs 0, 2, 4 and so on. Send the position "on" first in runs 1, 3, 5 and so on.
- Ask for one output token, with the engine seed 12.
- Keep the elapsed seconds, the prompt tokens and the reused prompt tokens of each call.
- A missing value, another slot or an engine error makes the run incomplete. The table counts the incomplete runs and leaves them out of the times.
- When the time of a booking ends inside a run, the next booking starts that run again. No table uses a part of a run.

A **pair** of the time replay is one work request in both positions, when the compiled prompt changes its engine body.
The table gives the number of pairs and of runs, the median seconds and the median reused tokens of each position, and the median of the paired differences.
It also gives the total seconds of all work requests of the complete runs in each position.

These numbers change no outcome. When the median of the paired differences is above zero, the report of the replay adds a new work item.
That item is about the layout of the compiled prompt (Part 5, section 5.4, rule F6).

## Effects of the outcome

The switch stays off in all three outcomes, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

- **NO HARM**: the compiled prompt stays eligible for an integrated round.
- **HARM**: a new work item searches the invalid replies for a defect that a repair can remove.
- **INCONCLUSIVE**: the compiled prompt stays eligible. The registration of an integrated round that contains it must name this outcome.

The harm replay runs one time. It has no second run with other seeds or another sample.

## GPU cap

The cap is 14 GPU hours for both replays together, bookings included.
The harm replay runs first. The time replay starts only after the last pair of the harm replay.

- If the cap stops the harm replay, its outcome is INCONCLUSIVE.
- If the cap stops the time replay, the outcome of the harm replay stays, and the time result is "not complete".

## Limits

- The requests come from one client, one model file and stored sessions with the compiled prompt off. In a session with the switch on, the later requests can be different.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- The time replay asks for one output token. So the recorded reply is not in the cache before the next request, in both positions. The times are not the times of a live turn.
- The launcher does not have each switch of the product. For example, it does not return cut thinking. One of the 437 eligible requests ends with cut thinking. It is not in the sample of 150, and both positions treat it in the same way.
- This page claims no gain of the compiled prompt.

## Private records

The manifest, the ordered bodies and the replay rows stay on the development server, because they hold private request text.
This page gives only counts and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the manifest and of the harm rows.
The field `compiled-prompt` of a row holds the switch position.

## Commands

Run these commands on the development server, from a checkout with this registration.
`OUT` is the private folder. `CHANCE` is the folder `pass1`, and `LIMIT` is the folder with 4,096 output tokens. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair or one run.

Each selection for this page wrote a new set of files:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch compiled-prompt \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" \
  --manifest "$OUT/manifest.jsonl" --bodies "$OUT/bodies.jsonl" "$CHANCE" "$LIMIT"
```

The harm replay starts with a check of the two SHA-256 values. It continues with the open pairs in each booking:

```sh
sha256sum "$OUT/manifest.jsonl" "$OUT/bodies.jsonl"
python3 scripts/research/masking_replay.py run --switch compiled-prompt --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

After the last pair, the time replay runs. Start the same command again in the next booking when runs are still open. It prints the time table:

```sh
python3 scripts/research/masking_replay.py time --bodies "$OUT/bodies.jsonl" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/masking_replay.py score --switch compiled-prompt --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
