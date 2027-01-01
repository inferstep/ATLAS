# Results of the harm replay of the task cards and the session rules

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-24. [Issue #1188](https://github.com/inferstep/ATLAS/issues/1188). Part 3b, section 3b.5, and Part 8, section 8.2.
This report gives the result of the registered replay. [Registration](session-scope-replay.md)

**Outcome: NO HARM.**
The estimate is -0.0050 invalid first replies for each request. The 5 % and 95 % bounds are -0.0146 and +0.0034.
The upper bound is less than the margin of 0.05. The lower bound is not more than 0.

By the registration, the switch `SessionScope` can go into an integrated round.
The switch stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

The replay measures no gain and no delivered task. The outcome does not show that the two parts make the replies better.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `SessionScope`.
The task cards and the session rules have this one switch. So the outcome is for the two parts together.

The registration permits this replay only after the replay of the compiled prompt.
That replay has the outcome [NO HARM](compiled-prompt-replay-results.md). Its result merged at 06:16:41 UTC on 2026-12-24, before the first call of this replay.

All commands ran from commit `00827abe0414800a1e6344a059b9af101467de42`. It is the last commit of the pull request of the registration ([#1873](https://github.com/inferstep/ATLAS/pull/1873)).
Before the first call, all 28 registered blobs were equal at this commit.
At the merge of that pull request into `dev`, 6 of the 28 files were different, because another change merged before it.
The registration permits a run from its own commit, so it needed no amendment.

## Inputs

Each value equals the registration. Each booking compared the two files with these values before its first call.

| File | SHA-256 |
| --- | --- |
| Manifest | `1cd0cc3b382ef418176b6ff702905efc434ccf59d1e5739639092eaec18654b7` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 150 requests from 40 recorded runs. With the seeds 12 to 15, the draw has 600 pairs.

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

| Booking | Start (UTC) | Seconds | Pairs | Exit status |
| --- | --- | ---: | ---: | ---: |
| b240701 | 2026-12-24 07:04:15 | 920 | 29 | 0 |
| b240905 | 2026-12-24 13:05:33 | 6,906 | 184 | 0 |
| b241503 | 2026-12-24 17:18:32 | 6,926 | 227 | 0 |
| b241916 | 2026-12-24 21:27:21 | 4,911 | 160 | 0 |
| Total | | 19,663 | 600 | |

The total is 5.46 GPU hours. The registered cap is 14 GPU hours, bookings included.

## Harm result

All 600 pairs are complete. The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| session-scope off | 600 | 12 |
| session-scope on | 600 | 9 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| session-scope off | 5247560 | 9861.5 |
| session-scope on | 5646720 | 9713.1 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 40 | -0.0050 | -0.0146 | +0.0034 |

NO HARM

The rows are in the registered order. All 1,200 replies have HTTP status 200 and a finish reason, and they report 0 cached prompt tokens.
So the elapsed seconds are the times of requests without a cache. They are not the times of a session.

## Post hoc: the two groups of requests

This part is post hoc. The registration does not name it, and it does not change the outcome.

| Requests | Number of requests | Position | Replies | Invalid first replies |
| --- | ---: | --- | ---: | ---: |
| With a task card | 128 | off | 512 | 3 |
| With a task card | 128 | on | 512 | 4 |
| With a session rule and no task card | 22 | off | 88 | 9 |
| With a session rule and no task card | 22 | on | 88 | 5 |

The groups are small, and no rule was registered for them. These counts give no result for one group or for one of the two parts.

- **Observation.** All 21 invalid replies stopped at the output limit of 4,096 tokens. They come from 10 of the 150 requests, in 8 of the 40 runs.
- **Cause.** This replay did not study why these replies are long.

## Limits

- The replay measures no gain, no later turn, no repair and no delivered task. It measures only the first reply to a request.
- The 150 requests come from only 40 runs. Two of the three folders of the sample use the same tasks and seeds, so their runs are not independent.
- The requests come from one client, one model file and stored sessions with the switch off. In a session with the switch on, the later requests can be different.
- The replay measures no speed, because it erases the cache before each call.
- The outcome does not separate the task cards from the session rules.
- The result is for the registered blobs. On 2026-12-24, 9 of the 28 registered files were different on `dev`, at `5df883cf`.
  One of these changes [holds the compiled prompt for a group of steps](compiled-prompt.md#the-packet-stays-the-same-for-a-group-of-steps).
  This replay did not test the two parts with that form.

## Faults and deviations

- **Faults:** none. Each started booking ended with exit status 0, and no engine ran out of memory.
- **One cancelled booking.** At 09:02:59 UTC on 2026-12-24, the builder cancelled a booking that waited for the card, so that another test could go first.
  The next request, at 09:03:07 UTC, was refused, because the cancelled booking was still open. The request at 09:05 UTC gave the booking b240905.
  The cancelled booking and the refused request made no call and used no time of the card.
- **Wait for the card.** Between the bookings, the replay waited for the card and made no call.
- **What the builder read.** Before the last pair, the builder looked only at pair counts and faults. The score ran after the last pair.
- **Deviations from the registration:** none. The replay ran one time. No request, seed, rule or limit changed after the first scored call.

## Private records

A private folder on the development server holds the manifest, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 96 files. The SHA-256 of the list is `3841b262087c923058a7a6078a603085b69ee36aff092913c6ff48a7fed04f3c`.
The check of the list passed after the replay. The SHA-256 of the file of rows is `c456f241243cebb43086599eb154ae02a194aa51d080e41f225b56ec5f30669b`.

The list does not contain the file of ordered bodies. No step of this replay used it, and the `select` command of the registration makes it again.

## Commands

Run these commands on the development server, from a checkout of `00827abe0414800a1e6344a059b9af101467de42`. The registration defines the variables.
Get this commit with `git fetch origin pull/1873/head`.

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch session-scope --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch session-scope --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```
