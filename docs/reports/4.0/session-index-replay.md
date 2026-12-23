# Registration for the paired replay of the session index

Registered on 2026-12-23, before any scored call. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2.

The [compiled prompt](compiled-prompt.md) replaces the messages before the five newest steps of a long request with one message, the **packet**.
A **step** is one assistant message with tool calls and all its results.
The [session index](session-index.md) splits the old tool calls into **regions** of at most 20 lines.
A text match with the current request ranks the regions, and the packet shows the best ones word for word.

There are two replays, and each one sends stored requests to the engine with the rank of old regions off and on:

- The **harm replay** counts the invalid first replies in both positions. It has a rule and an outcome.
- The **time replay** measures the seconds of each request with the prompt cache. It is information only.

Both have the design of the [paired replay of the compiled prompt](compiled-prompt-replay.md). This page gives each value again.

## Question and decision

The question: do the old regions change the rate of invalid first replies of the engine for the same request?
The answer decides only if the regions can go into an integrated round. It does not switch them on.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `SessionRank` of the endpoint.

| Position | `Masking` | `CompiledPrompt` | `SessionRank` | Name in the tables of the script |
| --- | --- | --- | --- | --- |
| The baseline | on | on | off | session-rank off |
| The candidate | on | on | on | session-rank on |

The switches `SessionScope`, `SessionRecall` and `PlanElement` are off in both positions.

A commit with these blobs is the candidate. The files decide the engine bodies and the replay:

| File | Git blob |
| --- | --- |
| `scripts/research/masking_replay.py` | `225468b02cdc287309af4c5ad68642abad11a2e9` |
| `scripts/research/masking_screen.py` | `2c4668649bcb6b09d52545857ac5de58d85cc8c9` |
| `services/proxy/internal/compiler/compiler.go` | `cced9642c81fd7f52b87ad77bfed90b782676ac7` |
| `services/proxy/internal/compiler/session_scope.go` | `b76565d7add938a614188abf564282809a8344f6` |
| `services/proxy/internal/endpoint/chat.go` | `4796eb53fc0d59a706ec3482a772b6a9068f6d2b` |
| `services/proxy/internal/endpoint/compaction.go` | `56e4f9704c3665c157f5f044ac710a1dc8835016` |
| `services/proxy/internal/endpoint/compiled_prompt.go` | `eca75a9609771278e36577c2a9f18b979892cb48` |
| `services/proxy/internal/endpoint/mask.go` | `9bd893da337bbade1b649f140e9ff84dfa8fe7a0` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `32bf281e49bd4c412da85167af7dd0339737bef5` |
| `services/proxy/internal/endpoint/plan_element.go` | `99c2896927536eecd866bb3b06bb0a0fee67bfaa` |
| `services/proxy/internal/endpoint/profiles/profiles.go` | `01b3d169ad1f87462effc8e9e0f1b82ce81d0e6e` |
| `services/proxy/internal/endpoint/session_recall.go` | `a7c50749d33ebc777f0ca4c27bccf97835011ffe` |
| `services/proxy/internal/endpoint/slots.go` | `ea0ebce0a2a360688fbb7b8435fa20e9a237b38d` |
| `services/proxy/internal/endpoint/title.go` | `f85cff4a080858786508ee6f893355c30a4fe021` |
| `services/proxy/internal/ledger/defined_names.go` | `069d5b72b0029340e473017ca8893cfc3b301468` |
| `services/proxy/internal/ledger/ledger.go` | `4f0ea0caa1efa6a8d146ff1aac32d62cdfb84599` |
| `services/proxy/internal/ledger/session_rules.go` | `94c16fedeeb946ef97276caa32f83a902b70b6c9` |
| `services/proxy/internal/ledger/user_text.go` | `3d518fa44620f805eefb0b9b8bf795aeb58f5160` |
| `services/proxy/internal/openai/history.go` | `96b805655cf2b41187579d6320405412335832e9` |
| `services/proxy/internal/relevance/rank.go` | `690395be71d7384577333433ac2298d43ba51d8a` |
| `services/proxy/internal/relevance/recall.go` | `2b49d385fc6b7fa41c4042f5c58519cc59796ddb` |
| `services/proxy/internal/relevance/relevance.go` | `62f5c2a668a2f4a93bda38d8cc7d355872d49a7e` |
| `services/proxy/internal/session/compaction.go` | `fbb284a785e78444e7727edda5d73135dc09509e` |
| `services/proxy/internal/session/history.go` | `88d1a9ba717358507dcbe86101ad9f92be0ea2e6` |
| `services/proxy/internal/session/identity.go` | `6362771de84212038c73956f10245dd985ff6624` |
| `services/proxy/internal/session/results.go` | `c7cae50a63e05a86bd91096a1626778325e46aac` |
| `services/proxy/internal/session/store.go` | `d29087972635c6516706478173f5f91d01a30a29` |
| `services/proxy/internal/session/turn.go` | `6a04b97d03f007285d5f5b9452506c0a2d1e4e3e` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/internal/transcript/calls.go` | `b1bfdc77fc70ca710daa26ecee33cd078c1b8ccd` |
| `services/proxy/internal/transcript/transcript.go` | `dc03c447985b8cae2af79347f5538a2e6cec4d41` |
| `services/proxy/profiles/clients/opencode.json` | `628760371d1ac1ff0bdc45142b762a686e396e37` |

If a blob on `dev` is different before the first scored call, do one of these two steps:

- Write a dated amendment on this page with the new blob and its reason.
- Build the launcher and run the replay script from the commit of this registration.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `9bb45d381b57ed035b8ba7bd4c5941595da217ff8cba12273bf4b601d096c0c3`. The [commands](#commands) give the build.
It runs the product chat handler with a slot of 32,768 tokens and an output of 4,096 tokens. The flag `-session-rank` gives the position.
The flags `-masking`, `-compiled-prompt` and `-clean-history` are on in both positions.
The flag `-clean-history` removes the progress text of ATLAS from the returned history, as the product does.

## Sample rule

Use these two round folders, in this order:

1. `pass1` of the [chance rate round](chance-rate-and-session-reach.md)
2. The position with 4,096 output tokens of the [third round of the output limit test](output-limit-test-third-round.md)

These are the folders of the replay of the compiled prompt. Their output limit is the limit of the product, 4,096 tokens.
The replay of the [session index](session-index.md#the-replay-on-stored-records) already used the second folder to check the form of the regions.
It made no model call. So no reply of a model to a region had an effect on this sample.

Use only the runs with the client image of the [engine table](#engine).
Send each stored client request of a run in its order to two launchers, one for each position.
These are the title requests, the summary requests and the work requests.
Send the recorded headers, but not the recorded authorization. Give each launcher the recorded reply of the request.

A **request** is a distinct client work request with tools.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs. A repeated request goes to the launchers again, but it counts one time.
A request is **eligible** when the two engine bodies differ as JSON.

The selection stops with an error in these cases:

- A launcher makes more than one model call for a request.
- The engine gives no token count for a request or for its packet.
- No run has the client image.

A failed token count for a region is not in this list. The endpoint then sends the packet without regions and logs the usual outcome.
The equal selections and the [comparison with the earlier replay](#comparison-with-the-replay-of-the-session-index) are the check for this case.

The selection needs only token counts. It ran on the processor with the engine image and the model file of this page. It used no graphics processing unit (GPU), and the engine wrote no reply.

## Counts before the replay

The selection ran three times on 2026-12-23, each time into new files. These counts use no reply of the model:

| Count | Value |
| --- | --- |
| Client requests sent | 4,499 |
| Distinct work requests | 4,141 |
| Requests with no engine call | 0 |
| Eligible requests | 435, from 70 runs |
| Eligible requests after a **compaction** (the client replaces the old messages with a summary) | 92 |
| Requests in the sample | 150, from 53 runs |
| Pairs of the draw | 600, with the seeds 12 to 15 |
| Records with no stored reply, which got the short fixed reply | 4 |
| Repeated requests with other engine bodies | 0 |
| SHA-256 of the manifest | `3aab9224bd28f049e5b322855f6b807314d6d7077c7483b0ad0b816fc6c75b2d` |
| SHA-256 of the file of ordered bodies | `ca9428dd7216af1499f2c8d241134e473c80f3e96cfa3c7bbb60b5bf010e5a77` |

All three runs gave the same two SHA-256 values.
The first two runs used the launcher before a merge of `dev`, with the SHA-256 `a757bf1d1f62ba3c6febb2cc5ba88eb3d8c33c75b16d74d63b3577563c89634f`.
That merge changed the code that chooses the regions. So the third run used the merged launcher, with the SHA-256 `dd7e4c06d3f6a3550faa8c46ff4dfa4b426ae24a33da9eafa200660642e9cba2`.

The candidate is newer than the third run. Three files are different, and no difference can change a body of this replay:

- `masking_replay.py`: the path of one log file has a name. The third run used the blob `4d06b224c6ee48f5d0b8b74cf952e8d33304293a`.
- `compiled_prompt.go`: only a comment changed.
- `recall.go`: the function `Names` gives a file name one time. Only `SessionRecall` calls it, and that switch is off in both positions.

The number of eligible requests is more than the minimum of 40, so the replay can run.

The outcomes of the log stage `compiled_prompt` for the work requests, in the position "on":

| Outcome in the log | Requests |
| --- | --- |
| `sent`: the engine gets the packet | 437 |
| `too_large`: the packet does not fit, and the engine gets the request without a packet | 9 |

The other 2 packets have no region, so their engine bodies are equal in both positions.

## Comparison with the replay of the session index

The [earlier replay](session-index.md#the-results-of-the-replay-2026-12-22) found 393 packets, and 386 of them had a region. It read other folders, so its counts are not the counts of this sample:

| Folder | In this sample | In the earlier replay | Packets | Packets with a region |
| --- | --- | --- | ---: | ---: |
| `pass1` of the chance rate round | yes | no | 262 | 262 |
| 4,096 output tokens | yes | yes | 175 | 173 |
| 12,288 output tokens | no | yes | 218 | 213 |

To check the tool, we also ran the `select` command on the two folders of the earlier replay. This control run used the same launcher as the first two runs. It is not a part of the sample:

| Count | Earlier replay | Control run |
| --- | ---: | ---: |
| Client requests | 4,321 | 4,321 |
| Packets | 393 | 393 |
| Packets with a region | 386 | 386 |

The counts are equal. So the different folders explain the complete difference between 435 and 386.

## Draws of the harm replay

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use the engine seeds 12 to 15. With fewer than 75 eligible requests, use the seeds 12 to 19.
- With fewer than 40 eligible requests, make no harm replay. The outcome is INCONCLUSIVE, and only the time replay runs.
- A **pair** is one request and one seed in both positions. The draw gives at most 600 pairs.

Replay the pairs in the order of the sorted sample, then of the seed.
Send the position "off" first in pairs 0, 2, 4 and so on. Send the position "on" first in pairs 1, 3, 5 and so on.
Do not use the replies of the compiled prompt replay as the baseline. This replay makes the calls of both positions.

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

Check the SHA-256 of the model file before the first call of each booking.
In the harm replay, erase the slot cache before each call. Send each body as the launcher sent it, and add only the `seed` field.

## Measure and rule of the harm replay

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the regions on − invalid with them off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 is the margin of the earlier replays. We keep it, so that the results have the same meaning.

## Time replay

The harm replay erases the cache before each call, so its times are not the times of a session. The time replay keeps the cache in a run.
The regions can change with each request. Then the text of the packet changes, and the engine can use less of its saved prompt again.

- The file of ordered bodies holds the engine bodies of each work request, in both positions, for each run with an eligible request.
- Draw 20 of these 70 runs with `random.Random(831)` from the sorted run names.
- For each run and position, erase the slot one time. Then send the bodies in their order to the same slot, with no erase between them.
- Send the position "off" first in runs 0, 2, 4 and so on. Send the position "on" first in runs 1, 3, 5 and so on.
- Ask for one output token, with the engine seed 12.
- Keep the elapsed seconds, the prompt tokens and the reused prompt tokens of each call.
- A missing value, another slot or an engine error makes the run incomplete. The table counts the incomplete runs and leaves them out of the times.
- When the time of a booking ends inside a run, the next booking starts that run again. No table uses a part of a run.

A **pair** of the time replay is one work request in both positions, when the regions change its engine body.
The table gives the number of pairs and of runs, the median seconds and the median reused tokens of each position, and the median of the paired differences.
It also gives the total seconds of all work requests of the complete runs in each position.

These numbers are information only. They change no outcome.

## Effects of the outcome

The switch stays off in all three outcomes, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

- **NO HARM**: the regions stay eligible for an integrated round.
- **HARM**: a new work item searches the invalid replies for a defect that a repair can remove.
- **INCONCLUSIVE**: the regions stay eligible. The registration of an integrated round that contains them must name this outcome.

The harm replay runs one time. It has no second run with other seeds or another sample.

## GPU cap

The cap is 14 GPU hours for both replays together, bookings included.
The harm replay runs first. The time replay starts only after the last pair of the harm replay.

- If the cap stops the harm replay, its outcome is INCONCLUSIVE.
- If the cap stops the time replay, the outcome of the harm replay stays, and the time result is "not complete".

## Limits

- The requests come from one client, one model file and stored sessions with the switch off. In a session with the switch on, the later requests can be different.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- The baseline is the compiled prompt, and its [own harm replay](compiled-prompt-replay.md) has no published result on the date of this page.
  A result of HARM there does not stop this replay. The result page must then name it as a limit: this replay compares the regions with a baseline that does harm.
- The time replay asks for one output token. So the recorded reply is not in the cache before the next request, in both positions. The times are not the times of a live turn.
- The launcher does not have each switch of the product. For example, it does not return cut thinking. Both positions treat such a request in the same way.
- This page claims no gain of the session index or of the rank.

## Private records

The manifest, the ordered bodies and the replay rows stay on the development server, because they hold private request text.
This page gives only counts and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the manifest and of the harm rows.
The field `session-rank` of a row holds the switch position.

## Commands

Run these commands on the development server, from a checkout with this registration.
`OUT` is the private folder. `CHANCE` is the folder `pass1`, and `LIMIT` is the folder with 4,096 output tokens. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair or one run.

Each selection for this page wrote a new set of files:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch session-rank \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" \
  --manifest "$OUT/manifest.jsonl" --bodies "$OUT/bodies.jsonl" "$CHANCE" "$LIMIT"
```

The harm replay starts with a check of the two SHA-256 values. It continues with the open pairs in each booking:

```sh
sha256sum "$OUT/manifest.jsonl" "$OUT/bodies.jsonl"
python3 scripts/research/masking_replay.py run --switch session-rank --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

After the last pair, the time replay runs. Start the same command again in the next booking when runs are still open. It prints the time table:

```sh
python3 scripts/research/masking_replay.py time --switch session-rank --bodies "$OUT/bodies.jsonl" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/masking_replay.py score --switch session-rank --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
