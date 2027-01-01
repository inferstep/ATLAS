# Results of the harm and time replay of the session index

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-24. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2.
This report gives the results of the registered replays. [Registration](session-index-replay.md)

**Outcome: HARM.**
The estimate is +0.0200 invalid first replies for each request. The 5 % and 95 % bounds are +0.0067 and +0.0355.
The lower bound is more than 0. By the registered rule, this is HARM, although the upper bound is less than the margin of 0.05.

**Time, as information only:** a request with the old regions was slower. The median of the paired differences is +2.724 seconds.

By the registration, a new work item searches the invalid replies for a defect that a repair can remove.
The switch `SessionRank` stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).
The [registered round of the context method](integrated-round-context-method.md#harm-replays-before-the-round) has its own rule for this outcome: it removes the arm `full`.

The replay measures no gain, no later turn and no delivered task.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `SessionRank`.
The session index and the rank by text match have this one switch. So the outcome is for the two parts together.

All commands ran from commit `e2bbf6213a6d4da6034d237f334d3bc9220d5a1a`. It is the merge of the registration into `dev` ([#1876](https://github.com/inferstep/ATLAS/pull/1876)).
Before the first call, all 32 registered blobs were equal at this commit. The registration needed no amendment.

## Inputs

Each value equals the registration. Each booking compared the four files with these values before its first call.

| File | SHA-256 |
| --- | --- |
| Manifest | `3aab9224bd28f049e5b322855f6b807314d6d7077c7483b0ad0b816fc6c75b2d` |
| Ordered bodies | `ca9428dd7216af1499f2c8d241134e473c80f3e96cfa3c7bbb60b5bf010e5a77` |
| Launcher | `9bb45d381b57ed035b8ba7bd4c5941595da217ff8cba12273bf4b601d096c0c3` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 150 requests from 53 recorded runs. With the seeds 12 to 15, the draw has 600 pairs.

## Engine and bookings

These settings were the same in all bookings. They equal the registration.

| Setting | Value |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02` |
| Slots and context | `--parallel 2 -c 65536`: 2 slots of 32,768 tokens each |
| KV cache and batch | `-ctk f16 -ctv f16 -b 1024 -ub 1024` |
| Context checkpoints and slot saving | `--ctx-checkpoints 8 --slot-save-path /slots` |
| Processor | `-ngl 99 --flash-attn on` |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |

All scored calls ran in a booking of the graphics card of the development server. No rented machine was used. The times come from the booking script.

| Booking | Start (UTC) | End (UTC) | Seconds | Work | Exit status |
| --- | --- | --- | ---: | --- | ---: |
| b230903 | 2026-12-23 17:13:45 | 2026-12-23 17:29:03 | 918 | 44 pairs | 0 |
| b231731 | 2026-12-23 21:42:23 | 2026-12-23 23:37:33 | 6,910 | 187 pairs | 0 |
| b232339 | 2026-12-24 01:26:02 | 2026-12-24 03:21:09 | 6,907 | 183 pairs | 0 |
| b240323 | 2026-12-24 03:25:34 | 2026-12-24 05:21:15 | 6,941 | 169 pairs | 0 |
| b240523 | Not started | Not started | 0 | None, see [the cancelled booking](#faults-and-deviations) | None |
| b240604 | 2026-12-24 06:06:09 | 2026-12-24 06:59:44 | 3,215 | 17 pairs, then 20 time runs | 0 |
| Total | | | 24,891 | 600 pairs and 20 time runs | |

The total is 6.91 GPU hours. The registered cap for both replays is 14 GPU hours, bookings included.

## Harm result

All 600 pairs are complete. The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| session-rank off | 600 | 4 |
| session-rank on | 600 | 16 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| session-rank off | 5846440 | 8625.2 |
| session-rank on | 8348348 | 13353.3 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 53 | +0.0200 | +0.0067 | +0.0355 |

HARM

The rows are in the registered order. All 1,200 replies have HTTP status 200 and a finish reason, and they report 0 cached prompt tokens.
So the elapsed seconds of this table are the times of requests without a cache. They are not the times of a session.

## Time result

The time result is information. It has no effect on the outcome.

The time replay started at 06:13:31 UTC on 2026-12-24, after the last harm pair.
All 20 drawn runs are complete, with 672 work requests and 1,344 calls. The script printed this table:

incomplete runs: 0

pairs with old regions: 140, from 20 runs

| Position | Median seconds | Median reused tokens | Total seconds of the runs |
| --- | ---: | ---: | ---: |
| session-rank off | 3.437 | 5003 | 1192.4 |
| session-rank on | 7.031 | 5003 | 1571.4 |

median of the paired differences, on minus off: +2.724 seconds

The medians and the reused tokens are those of the 140 pairs. The total seconds are those of all 672 requests.

## Post hoc: the invalid replies

This part is post hoc. The registration does not name it, and it does not change the outcome.

| session-rank off | session-rank on | Pairs |
| --- | --- | ---: |
| valid | valid | 581 |
| invalid | invalid | 1 |
| invalid | valid | 3 |
| valid | invalid | 15 |

With the switch on, the 16 invalid replies come from 11 requests of 10 runs. With it off, the 4 invalid replies come from 2 requests of 2 runs.

| Form of the invalid reply | session-rank off | session-rank on |
| --- | ---: | ---: |
| Only thinking, with no text and no tool call | 3 | 14 |
| A tool call that the output limit cut | 1 | 2 |

- **Observation.** All 20 invalid replies contain thinking, and all of them stopped at the output limit of 4,096 tokens.
  No invalid reply was a complete tool call with wrong arguments.
- **Observation.** The median prompt of the 600 replies has 9,052 tokens with the switch off and 14,311 tokens with it on.
- **Not established.** This replay does not show why the model thinks to the limit more often with the regions.
  The text of the regions, the longer prompt and the position of the regions are possible causes. The new work item tests them.
  A later page [counts the forms of these replies and registers the test](session-index-invalid-replies.md).
  The [result of that test](session-index-region-text-results.md) names the text of the regions as a cause.

## Post hoc: the reused tokens

This part is post hoc. The registration does not name it, and it changes no result.

- **Observation.** In 139 of the 140 time pairs, the engine reused the same number of prompt tokens in both positions. In one pair, it reused more with the switch on.
- **Observation.** The regions added 4,342 prompt tokens at the median of the pairs. The request was slower with the switch on in 138 of the 140 pairs.
- So these pairs do not show that the regions reduce the reuse of the saved prompt. The added tokens agree with the longer time, but no test separated the causes.

## Limits

- The replays do not measure a gain, a later turn or a delivered task. The outcome does not show that the regions reduce the number of delivered tasks.
- The requests come from one client, one model file and stored sessions with the switch off. In a session with the switch on, the later requests can be different.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- The baseline is the compiled prompt. Its [own harm replay](compiled-prompt-replay-results.md) has the outcome NO HARM.
- The time replay asks for one output token. So the recorded reply is not in the cache before the next request, in both positions. The times are not the times of a live turn.
- The launcher does not have each switch of the product. For example, it does not return cut thinking. Both positions treat such a request in the same way.
- The outcome does not separate the session index from the rank.
- The result is for the registered blobs. On 2026-12-24, 3 of the 32 registered files were different on `dev`, at `d54e9491`.

## Faults and deviations

- **Faults:** none. Each started booking ended with exit status 0, and no engine ran out of memory.
- **One cancelled booking.** Booking b240523 could not start before the nightly tests. The builder cancelled it and made the shorter booking b240604.
  The cancelled booking made no call and used no time of the card.
- **What the builder read.** Before the last harm pair, the builder looked only at pair counts and faults. The builder read the score and the time table after both replays.
- **Deviations from the registration:** none. The harm replay ran one time. No request, seed, rule or limit changed after the first scored call.

## Private records

A private folder on the development server holds the manifest, the bodies, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 124 files. The SHA-256 of the list is `c30ebca2f06547c7df2e50c58f0887a96911f54539a018b450a8060c8f636803`.
The check of the list passed after both replays. The list has these two files of rows:

| File | SHA-256 |
| --- | --- |
| Harm rows | `148a2da6fd5eb0e87e266d5e21bd8615a1683499d75a5b2f4ac132c931332c2c` |
| Time rows | `f167c928f55407c8911c86f4b6c378b8f4fe92651bdbf7ebf2890babb9cca502` |

The list does not contain the launcher, because the command of the registration builds it again.

## Commands

Run these commands on the development server, from a checkout of `e2bbf6213a6d4da6034d237f334d3bc9220d5a1a`. The registration defines the variables.

```sh
python3 scripts/research/masking_replay.py run --switch session-rank --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch session-rank --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
python3 scripts/research/masking_replay.py time --switch session-rank --bodies "$OUT/bodies.jsonl" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```

All runs are complete, so the `time` command with `--minutes 0` makes no call and prints the time table again.
