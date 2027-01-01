# Results of the harm replay of the plan element

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-25. [Issue #1185](https://github.com/inferstep/ATLAS/issues/1185). Part 3, sections 3.6 and 3.7, and Part 8, section 8.2.
This report gives the result of the registered replay. [Registration](plan-element-replay.md)

**Outcome: NO HARM.**
The estimate is −0.0050 invalid first replies for each request. The 5 % and 95 % bounds are −0.0117 and +0.0000.
The upper bound is less than the registered margin of 0.05. The lower bound is not more than 0, so the outcome is not HARM.

By the registration, the plan element stays eligible for an integrated round.
The switch `PlanElement` stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

**The result is for the earlier form of the packet.** The packet is the one message of the compiled prompt that replaces the old messages.
After the first scored call, `dev` got a [packet that stays the same for a group of steps](compiled-prompt.md#the-packet-stays-the-same-for-a-group-of-steps).
The harm of the plan element with that form is not measured.

The replay measures no gain, no later turn and no delivered task.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. They differ only in the switch `PlanElement`.
So the baseline is the compiled prompt, not the product today. The [harm replay of the compiled prompt](compiled-prompt-replay-results.md) has the outcome NO HARM.

All replay commands ran from commit `d7a7aedfb5219e0741776f2943398e2c9bc1ec5a`. It is the merge of the registration into `dev` ([#1881](https://github.com/inferstep/ATLAS/pull/1881)).
Before the first call, all 28 registered blobs were equal at this commit. The registration needed no amendment.

## Inputs

Each value equals the registration. Each booking compared the two files with these values before its first call.

| File | SHA-256 |
| --- | --- |
| Manifest | `45774ebcac33a72593af2de5b7d2d550502c34ab1f9d72d3ed09ee48ae6e161a` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 150 requests from 57 recorded runs. With the seeds 12 to 15, the draw has 600 pairs.

## Engine and bookings

These settings were the same in all bookings of the replay. They equal the registration.

| Setting | Value |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02` |
| Slots and context | `--parallel 2 -c 65536`: 2 slots of 32,768 tokens each |
| KV cache and batch | `-ctk f16 -ctv f16 -b 1024 -ub 1024` |
| Context checkpoints and slot saving | `--ctx-checkpoints 8 --slot-save-path /slots` |
| Processor | `-ngl 99 --flash-attn on` |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |

All calls ran in a booking of the graphics card of the development server. No rented machine was used. The times come from the booking script.

| Booking | Start (UTC) | End (UTC) | Seconds | Work | Exit status |
| --- | --- | --- | ---: | --- | ---: |
| b230439 | 2026-12-23 10:57:00 | 2026-12-23 11:32:22 | 2,122 | The selection, before the registration | 0 |
| b240701 | 2026-12-24 07:19:59 | 2026-12-24 07:35:18 | 919 | 41 pairs | 0 |
| b240737 | Not started | Not started | 0 | None, see [the cancelled bookings](#faults-and-deviations) | None |
| b240904 | 2026-12-24 11:08:37 | 2026-12-24 13:04:22 | 6,945 | 239 pairs | 0 |
| b241307 | Not started | Not started | 0 | None, see [the cancelled bookings](#faults-and-deviations) | None |
| b241606 | 2026-12-24 19:28:01 | 2026-12-24 21:23:28 | 6,927 | 221 pairs | 0 |
| b242125 | 2026-12-25 01:46:01 | 2026-12-25 02:37:09 | 3,068 | 99 pairs | 0 |
| Total | | | 19,981 | The selection and 600 pairs | |

The total is 5.55 GPU hours, with the 0.59 GPU hours of the selection. The registered cap is 14 GPU hours, bookings included.

## Harm result

All 600 pairs are complete. The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| plan-element off | 600 | 10 |
| plan-element on | 600 | 7 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| plan-element off | 5808832 | 9052.5 |
| plan-element on | 5901804 | 8686.9 |

| Position | Repeated calls | Replies without a tool call |
| --- | ---: | ---: |
| plan-element off | 83 | 103 |
| plan-element on | 80 | 89 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 57 | -0.0050 | -0.0117 | +0.0000 |

NO HARM

The rows are in the registered order. All 1,200 replies have HTTP status 200 and a finish reason, and they report 0 cached prompt tokens.
So the elapsed seconds are the times of requests without a cache. They are not the times of a session, and they do not contain the plan calls.

## Information counts

No outcome reads the prompt tokens, the elapsed seconds, the repeated calls, the replies without a tool call or the counts of this section.

The plan added 155 prompt tokens to a request at the median of the 600 pairs. The smallest number was 95 and the largest was 222.

The replay made no plan call. The [selection](plan-element-replay.md#counts-before-the-replay) made them before the registration, with these counts:

| Plan calls of the selection | Value |
| --- | ---: |
| Plan calls | 163 |
| Valid answers | 122 (75 %) |
| Invalid answers | 41 |
| Generated tokens, median and maximum | 97 and 400 |
| Seconds, median and maximum | 8.3 and 14.5 |

| Outcome of the plan element in the selection | Requests |
| --- | ---: |
| `made` | 120 |
| `reused` | 272 |
| `invalid` | 41 |
| `too_large` | 4 |

## Post hoc: the invalid replies

This part is post hoc. The registration does not name it, and it does not change the outcome.

| plan-element off | plan-element on | Pairs |
| --- | --- | ---: |
| valid | valid | 587 |
| invalid | invalid | 4 |
| invalid | valid | 6 |
| valid | invalid | 3 |

| Form of the invalid reply | plan-element off | plan-element on |
| --- | ---: | ---: |
| Only thinking, with no text and no tool call | 6 | 7 |
| A tool call that the output limit cut | 4 | 0 |

- **Observation.** All 17 invalid replies stopped at the output limit of 4,096 tokens. They come from 7 of the 150 requests.
- **Cause.** This replay did not study why these replies are long. The counts are small, so they do not show that the plan prevents an invalid reply.

## Limits

- The replay measures no gain, no repair, no later turn, no correct work and no delivered task. It measures only the first reply to a request, and it does not grade a plan.
- The result is for the registered blobs. On 2026-12-25, 5 of the 28 registered files were different on `dev`, at `909ed174`.
- The [replay of the plan element with the held packet](plan-element.md#the-replay-with-the-held-packet-2026-12-24) called no model. So it does not measure harm.
- Only 68 runs have an eligible request, and the 150 requests come from 57 of them.
- The requests come from one client and one model file, and each plan comes from one engine seed.
- The stored sessions had no plan. In a session with the plan element on, the later requests can be different.
- The selection erased the engine slots before each plan call. The product keeps the prompt cache, so a plan call of the selection took longer than in the product.
- The "off" body holds the tool calls of only the newest steps. So a call that repeats an older step is not a repeated call here.

## Faults and deviations

- **Faults:** none. Each started booking ended with exit status 0, and no engine ran out of memory. No booking was interrupted, and no pair was repeated.
- **Two cancelled bookings.** The builder cancelled the bookings b240737 and b241307 while they waited, so that other work could use the card first.
  They made no call and used no time of the card. The same loop then asked for a new booking.
- **What the builder read.** Before the last pair, the builder looked only at pair counts and faults. The builder read the score after the last pair.
- **Deviations from the registration:** none. The replay ran one time. No request, seed, rule or limit changed after the first scored call.

## Private records

A private folder on the development server holds the manifest, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text and the text of the plans.

A private list gives the SHA-256 of 108 files. The SHA-256 of the list is `0c58f167707b59e2c3192f86a2b8df997935b8a846cf74557f55991bb3a3c342`.
The check of the list passed after the replay. The rows have the SHA-256 `0b1a8658aac3b6f8c37d9b78717ec9e1fd2c43597393bd247edf9c75e1709337`.

## Commands

Run these commands on the development server, from a checkout of `d7a7aedfb5219e0741776f2943398e2c9bc1ec5a`. The registration defines the variables.

```sh
python3 scripts/research/masking_replay.py run --switch plan-element --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch plan-element --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```
