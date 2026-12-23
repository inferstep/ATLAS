# Registration for the paired replay of the task cards and the session rules

Registered on 2026-12-23, before any scored call of the replay. [Issue #1188](https://github.com/inferstep/ATLAS/issues/1188). Part 3b, section 3b.5 and Part 8, section 8.2.

The [compiled prompt](compiled-prompt.md) replaces the messages before the five newest steps of a long request with one message, the **packet**.
The switch `SessionScope` adds two parts to the packet. [Task cards and session rules](session-scope.md) gives their rules:

- A **task card** is the note on one earlier task: its files, its commands, its open failure and its final reply.
- A **session rule** is a sentence of an earlier user message that has a marker word, for example "never".

The replay sends stored requests to the engine with the two parts off and on. It counts the invalid first replies in both positions.
It has the harm rule of the [replay of the compiled prompt](compiled-prompt-replay.md). This page gives each value again.

## Question and decision

The question: do the task cards and the session rules change the rate of invalid first replies of the engine for the same request?
The answer decides only if the switch `SessionScope` can go into an integrated round. It does not switch the two parts on.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `SessionScope` of the endpoint.

| Position | `Masking` | `CompiledPrompt` | `SessionScope` | Name in the tables of the script |
| --- | --- | --- | --- | --- |
| The baseline | on | on | off | session-scope off |
| The candidate | on | on | on | session-scope on |

A commit with these blobs is the candidate. The files decide the engine bodies and the replay:

| File | Git blob |
| --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `96ac46bc41bf660d666835249715f26f58ac45fa` |
| `services/proxy/internal/endpoint/compaction.go` | `56e4f9704c3665c157f5f044ac710a1dc8835016` |
| `services/proxy/internal/endpoint/compiled_prompt.go` | `2a7f3b5ded8460bfc31221b25ae064d136a6ff8d` |
| `services/proxy/internal/endpoint/mask.go` | `9bd893da337bbade1b649f140e9ff84dfa8fe7a0` |
| `services/proxy/internal/endpoint/plan_element.go` | `99c2896927536eecd866bb3b06bb0a0fee67bfaa` |
| `services/proxy/internal/endpoint/slots.go` | `ea0ebce0a2a360688fbb7b8435fa20e9a237b38d` |
| `services/proxy/internal/endpoint/title.go` | `f85cff4a080858786508ee6f893355c30a4fe021` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `07e08b1296457b0d2bb955882bd1bb803652be99` |
| `services/proxy/internal/endpoint/profiles/profiles.go` | `01b3d169ad1f87462effc8e9e0f1b82ce81d0e6e` |
| `services/proxy/internal/compiler/compiler.go` | `cced9642c81fd7f52b87ad77bfed90b782676ac7` |
| `services/proxy/internal/compiler/session_scope.go` | `b76565d7add938a614188abf564282809a8344f6` |
| `services/proxy/internal/ledger/defined_names.go` | `069d5b72b0029340e473017ca8893cfc3b301468` |
| `services/proxy/internal/ledger/ledger.go` | `6f897ac917a5aa95a150fc1fc9e17b49e8d05e0b` |
| `services/proxy/internal/ledger/session_rules.go` | `45e24861f59a993304047e575cea52c722aee9a0` |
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
| `scripts/research/masking_replay.py` | `7e874933691a14f5de41322e80113eeb31f86df1` |
| `scripts/research/masking_screen.py` | `2c4668649bcb6b09d52545857ac5de58d85cc8c9` |

If a blob on `dev` is different before the first scored call, do one of these two steps:

- Write a dated amendment on this page with the new blob and its reason.
- Build the launcher and run the replay script from the commit of this registration.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `087899e8cc9f7fcdaf4250389ad8e25fedd6e4afa5282438eedcb90f80a5e884`.
The [commands](#commands) give its build command.
It runs the product chat handler with a slot of 32,768 tokens and an output of 4,096 tokens. The flag `-session-scope` gives the position.
The flag `-clean-history` is on in both positions. It removes the progress text of ATLAS from the returned history, as the product does.

## Sample rule

Use these three round folders, in this order. Each one has 108 runs:

1. `pass1` of the [chance rate round](chance-rate-and-session-reach.md)
2. The position with 4,096 output tokens of the [third round of the output limit test](output-limit-test-third-round.md)
3. The position with 12,288 output tokens of the same round

The replay of the compiled prompt uses only the first two folders. This replay needs the third one, because few runs have a task card, and the bootstrap draws runs.
The folders 2 and 3 use the same tasks and the same engine seeds, so their runs are not independent.
The replay itself uses the output limit of the product, 4,096 tokens, for each request.

The [replay on stored records](session-scope.md#the-replay-on-stored-records) already used the folders 2 and 3 to check the form and the facts of the two parts.
It made no model call. So no reply of a model to a card or a rule had an effect on this sample.

Use only the runs with the client image of the [engine table](#engine).
Send each stored client request of a run in its order to two launchers, one for each position.
These are the title requests, the summary requests and the work requests. The packet needs them: after a **compaction** (the client replaces the old messages with a summary),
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

## Counts before the replay

The selection ran two times on 2026-12-23, each time into new files. Both runs gave the same two SHA-256 values. These counts use no reply of the model:

| Count | Value |
| --- | --- |
| Client requests sent to each launcher | 6,631 |
| Distinct work requests | 6,093 |
| Requests with no engine call | 0 |
| Eligible requests | 246 |
| Eligible requests after a compaction | 51 |
| Runs with an eligible request | 46 of 324 |
| Eligible requests with a task card | 211 |
| Eligible requests with a session rule | 159 |
| Eligible requests with a session rule and no task card | 35 |
| Requests in the sample | 150, from 40 runs |
| Pairs of the draw | 600, with the seeds 12 to 15 |
| Records with no stored reply, which got the short fixed reply | 12 |
| Repeated requests with other engine bodies | 0 |
| SHA-256 of the manifest | `1cd0cc3b382ef418176b6ff702905efc434ccf59d1e5739639092eaec18654b7` |
| SHA-256 of the file of ordered bodies | `54c5feebd551cabb7d1c38fe2a8e7c827c76698e2d1fde16af06b5d8bb322184` |

The number of eligible requests is more than the minimum of 40, so the replay can run.
Each eligible request has a card or a rule in the position "on". No request has one of them in the position "off".

The outcomes of the log stage `compiled_prompt` in the position "on", for the work requests:

| Outcome in the log | Requests |
| --- | --- |
| `sent`: the engine gets the packet | 655 |
| `too_large`: the packet does not fit, and the engine gets the request without a packet | 19 |

The other 409 packets have no card and no rule, so their engine bodies are equal in both positions.

The three folders give these eligible requests:

| Folder | Eligible requests | With a card | With a rule | Runs with an eligible request |
| --- | --- | --- | --- | --- |
| 1. `pass1` | 106 | 103 | 74 | 21 |
| 2. 4,096 output tokens | 76 | 66 | 44 | 17 |
| 3. 12,288 output tokens | 64 | 42 | 41 | 8 |

**Comparison with the replay on stored records.** The [earlier replay](session-scope.md#the-results-2026-12-22) read the folders 2 and 3 with a Go test. The counts are equal, so there is no difference to explain:

| Count for the folders 2 and 3 | Earlier replay | This selection |
| --- | --- | --- |
| Packets with a card | 108 | 108 |
| Packets with a session rule | 85 | 85 |
| Cards | 166 | 166 |
| Runs with a card | 19 | 19 |

**The output limit.** The 64 eligible requests of folder 3 ask for 12,288 output tokens. The other 182 ask for 4,096 tokens.
The `run` command lowers the limit of folder 3 to 4,096 tokens. This changes no message of an eligible request: a packet has at most 16,384 tokens,
and with each of the two limits the slot has more space than that (20,480 or 28,672 tokens).

**Two files changed after the selection.** The two selections used an earlier form of these files. The changes have no effect on the manifest, so we did not select again:

- `scripts/research/masking_replay.py`: only the `run` command changed. It now lowers the output limit. The code of the selection is the same.
- `services/proxy/internal/ledger/session_rules.go`: [pull request #1866](https://github.com/inferstep/ATLAS/pull/1866) changed the rules of the [session rule gate](session-gates.md).
  Only that gate uses this code. The gate has its own switch, `SessionRuleGate`, and the launcher does not switch it on. The session rules of the packet use other code.

The launcher of the two selections had the SHA-256 `a757bf1d1f62ba3c6febb2cc5ba88eb3d8c33c75b16d74d63b3577563c89634f`.

## Draws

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
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`). Erase the slot cache before each call. |
| Output limit | 4,096 tokens for each request, also for the requests of folder 3 |

These are the values of the [replay of tuned masking](tuned-masking-replay.md#engine).
Check the SHA-256 of the model file before the first call of each booking.
Send each body as the launcher sent it. Add the `seed` field, and lower `max_completion_tokens` to 4,096 when it is more. Change nothing else.

## Measure and rule

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with `SessionScope` on − invalid with it off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 is the margin of the earlier replays. We keep it, so that the results have the same meaning.

**Few runs can give wide bounds.** The bootstrap draws runs, not requests. The 150 requests of the sample come from only 40 runs, and one run gives 1 to 9 requests.
The folders 2 and 3 also use the same tasks and seeds. So INCONCLUSIVE is a possible outcome also when the switch causes no harm. We accept this before the run.

## Effects of the outcome

The switch stays off in all three outcomes, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

- **NO HARM**: the switch can go into an integrated round.
- **HARM** or **INCONCLUSIVE**: the switch cannot go into an integrated round on this evidence.

The [amendment](#amendment-of-2026-12-23-the-effect-of-inconclusive) replaces the effect of INCONCLUSIVE.

The replay runs one time. It has no second run with other seeds or another sample.

**The condition for the run.** `SessionScope` acts only in the packet. So this replay starts only after the scored [replay of the compiled prompt](compiled-prompt-replay.md) has its outcome.
If that outcome is HARM, this replay makes no GPU run.

## GPU cap

The cap is 14 GPU hours, bookings included. If the cap stops the replay, or a pair is missing, the outcome is INCONCLUSIVE.

## Limits

- The requests come from one client, one model file and stored sessions with the switch off. In a session with the switch on, the later requests can be different.
- The replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- The replay measures no speed. It erases the cache before each call.
- The replay measures the task cards and the session rules together. It does not separate them.
- The replay measures no gain, and this page claims no gain of the two parts.

## Private records

The manifest, the ordered bodies and the replay rows stay on the development server, because they hold private request text.
This page gives only counts and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the manifest and of the rows.
The field `session-scope` of a row holds the switch position. No step of this replay uses the file of ordered bodies.

## Commands

Run these commands on the development server, from a checkout with this registration.
`OUT` is the private folder. `CHANCE` is the folder `pass1`. `LIMIT_4096` and `LIMIT_12288` are the two folders of the output limit test. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.

Each selection for this page wrote a new set of files:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch session-scope \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" \
  --manifest "$OUT/manifest.jsonl" --bodies "$OUT/bodies.jsonl" "$CHANCE" "$LIMIT_4096" "$LIMIT_12288"
```

The replay starts with a check of the SHA-256 of the manifest. It continues with the open pairs in each booking:

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch session-scope --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/masking_replay.py score --switch session-scope --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```

## Amendment of 2026-12-23: the effect of INCONCLUSIVE

Added before the first scored call of the replay. No result of the replay was known.

- **INCONCLUSIVE**: the switch `SessionScope` stays eligible for an integrated round. The registration of an integrated round that contains it must name this outcome.
- The effects of **NO HARM** and **HARM** do not change. After **HARM**, the switch cannot go into an integrated round on this evidence. The switch stays off in all three outcomes.

[ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rules 1 and 3, keep an inconclusive mechanism eligible for an integrated test.
The [replay of the compiled prompt](compiled-prompt-replay.md) and the [replay of the short tool view](short-tool-view-replay.md) use the same rule for **INCONCLUSIVE**.
This amendment changes no request, seed, measure, margin, outcome condition or GPU cap.
