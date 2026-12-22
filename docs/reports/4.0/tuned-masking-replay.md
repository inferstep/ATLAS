# Registration for the paired replay of tuned masking

Registered on 2026-12-22, before any replay call. [Issue #1183](https://github.com/inferstep/ATLAS/issues/1183). Part 3, section 3.7 and Part 8, section 8.2.

**Masking** replaces old tool results in a long request with one line each. It keeps the 3 newest results in full.
**Tuned masking** keeps the results of the 5 newest steps in full. A **step** is one assistant message with tool calls and all its results.
This replay sends the same request to the engine twice, one time with each rule, with the same seed.

The design is the design of the [paired replay of product masking](product-masking-replay.md). This page gives each value again, and it gives the reason for each change.

## Question and decision

The question: does tuned masking change the rate of invalid first replies of the engine for the same request, compared with the masking of the product?
The answer decides only if tuned masking can go into an integrated round. It does not switch tuned masking on.

## Candidate

The two positions have the switch `Masking` on. They differ only in the switch `MaskingTuned` of the endpoint.

| Position | `Masking` | `MaskingTuned` | Name in the tables of the script |
| --- | --- | --- | --- |
| Current rule, the baseline | on | off | masking-tuned off |
| Tuned rule, the candidate | on | on | masking-tuned on |

| Item | Value |
| --- | --- |
| Git blob of `services/proxy/internal/endpoint/mask.go` | `2b0bf18e1c997af3426b8894f203ffb110e4d4d0` |
| Git blob of `services/proxy/profiles/clients/opencode.json` | `222dcfcc60c36487720fa7b251bc8b38ff971b0f`. Its member `mask_kept_steps` is 5. |
| Launcher | `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `33062ea2ec3a154bfe626ed237ddc08040f02f7b9d1f4f6afb580fe62685aba4` |
| Build of the launcher | `GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false` |

A commit with these two blobs is the candidate. A changed masking rule or a changed number of steps is a new candidate and needs a new registration.

## Sample rule

Use `pass1` of the round [chance rate and session reach](chance-rate-and-session-reach.md). It has 108 runs: 36 development tasks with the seeds 74, 75 and 76.
The runs talked to the endpoint, and the harness recorded each request before the endpoint changed it. Thus the records hold the full tool results.

The replay of product masking used rounds with an older client image and a superseded model file. This round has the current client image and the selected model file.
The engine records of all bookings of the round give the SHA-256 of the selected model file.

Do not use `pass2`. It repeats the tasks and the seeds of `pass1`, and many of its requests are near-copies.
The bootstrap would count these runs as independent runs, and the bounds would be too narrow.

A **request** is a distinct client work request with tools and more than 3 tool results.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs.

Send each request to two launchers, one for each position, with the recorded `User-Agent` header. The launcher recognizes the client by this header.
A request is **eligible** when the two engine bodies differ as JSON.
Count a request with no engine call, and exclude it.
Refuse the selection when a launcher logs a failed token count or an engine that is not available.

The selection needs only token counts. It ran on the processor with the engine image and the model file of this page. It used no graphics card, and the engine wrote no reply.

## Counts before the replay

The selection ran on 2026-12-22. These counts use no reply of the model:

| Count | Value |
| --- | --- |
| Distinct client requests with tools and more than 3 tool results | 1,562 |
| Requests with no engine call | 0 |
| Eligible requests | 360, from 63 of the 108 runs |
| Requests in the sample | 150, from 44 runs |
| Pairs of the draw | 600, with the seeds 12 to 15 |
| SHA-256 of the manifest | `4e608e951f9f940338dd9e9f5d1a1b572548f6e1fc05c0bbc7d912eb882cc77c` |

In each of the 360 eligible requests, the tuned rule keeps more tool results in full than the current rule.
The number of eligible requests is more than the minimum of 40, so the replay can run.

The outcomes of the tuned rule for the 1,562 requests:

| Outcome in the log | Requests |
| --- | --- |
| `unchanged`: the request fits, and it is below the start size of 16,384 tokens or has no older result | 1,204 |
| `masked`: the request fits, and its older results have one line each | 349 |
| `overflow_masked`: the full request does not fit, and the masked request fits | 8 |
| `overflow_cut`: the masked request does not fit, and the cut of the largest result makes it fit | 1 |

## Draws

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use seeds 12 to 15. With fewer than 75 eligible requests, use seeds 12 to 19.
- With fewer than 40 eligible requests, do not replay. The outcome is INCONCLUSIVE.
- A **pair** is one request and one seed in both positions. The draw gives at most 600 pairs.

Replay the pairs in the order of the sorted sample, then of the seed.
Send the current rule first in pairs 0, 2, 4 and so on. Send the tuned rule first in pairs 1, 3, 5 and so on.

## Engine

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, from the [registered artifacts](registered-artifacts.md) |
| Client image of the records | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Slots | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), with slot saving |
| Other engine settings | The [fixed settings](chance-rate-and-session-reach.md#fixed-settings) of the round that gives the requests |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`). Erase the slot cache before each call. |
| Output limit | 4,096 tokens, as in each recorded request |

Check the SHA-256 of the model file before the first call of each booking.
Send each body to the engine as the launcher sent it. Add only the `seed` field.

## Measure and rule

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the tuned rule − invalid with the current rule).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 is the margin of the first replay. We keep it, so that the two results have the same meaning.

## Effects of the outcome

- **NO HARM** lets tuned masking go into an integrated round. The switch stays off until such a round shows a gain.
- **HARM** and **INCONCLUSIVE** keep the switch off. They do not delete the code. [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) gives the rules for a deletion.

The replay runs one time. The GPU cap is 14 GPU hours, bookings included. If the cap stops the replay, the outcome is INCONCLUSIVE.

## Limit

The number of 5 steps comes from the experiment [K and the token budget](k-and-token-budget.md), with these limits:

- It had 16 tasks, two seeds and one client.
- It used arm C, a prototype in front of the engine, and a superseded model file. It did not use the masking of the product.
- It showed fewer repeated reads with 5 steps. It showed no gain in delivery, and this page claims none.

The replay measures only the direct effect of the rule on the reply to the changed request. It does not measure the effect on later turns, on repeated reads or on delivery.
All requests come from development tasks and from one client. The result does not apply to another client.

## Private records

The manifest and the replay rows stay on the development server, because they hold private request text. This page gives only counts and SHA-256 values.
[The first replay](product-masking-replay.md#private-records) describes their fields, with one difference: the field `masking-tuned` of a row holds the switch position.

## Commands

Run these commands on the development server, from a checkout of `dev` with this registration.
`OUT` is the private folder with the manifest. `ROUND` is the unpacked folder `pass1`. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.

The selection ran one time, for this page:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch masking-tuned \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" --manifest "$OUT/manifest.jsonl" "$ROUND"
```

The replay checks the SHA-256 of the manifest first. It continues with the open pairs in each booking:

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch masking-tuned --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch masking-tuned --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
