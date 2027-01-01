# Results of the harm and time replay of the compiled prompt

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-24. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184). Part 3, section 3.7, Part 5, section 5.4 and Part 8, section 8.2.
This report gives the results of the registered replays. [Registration](compiled-prompt-replay.md)

**Outcome: NO HARM.**
The estimate is −0.0017 invalid first replies for each request. The 5 % and 95 % bounds are −0.0094 and +0.0054.
The upper bound is less than the registered margin of 0.05, and the lower bound is not more than 0.

**Time, as information only:** a request with the compiled prompt was slower. The median of the paired differences is +0.618 seconds.

By the registration, the compiled prompt stays eligible for an integrated round. The switch `CompiledPrompt` stays off.
The result does not show that the compiled prompt makes replies better. It gives no information about delivered tasks.

## Candidate

The two positions have the switch `Masking` on. They differ only in the switch `CompiledPrompt`.

| Item | Commit |
| --- | --- |
| Merge of the registration and its tools into `dev` ([#1859](https://github.com/inferstep/ATLAS/pull/1859)) | `b815ce94aa9127b5954115a6e5bd3bc26d566d15` |
| Commit of the checkout for all replay commands | `bdeb0aca7b6b805adb28557f58cdb2396245e44f` |

The second commit is on the branch of the same pull request. The registration names it for the case that `dev` changes a registered file.
Before the first call, all 25 registered blobs were equal at this commit. The registration needed no amendment.

## Inputs

Each value equals the registration. Each booking compared the four files with these values before its first call.

| File | SHA-256 |
| --- | --- |
| Manifest | `370f62dab3c2a15014658c7dfb5489f05b3e73078acfd129dad332e497530c8a` |
| Ordered bodies | `a6fe0167819c0cadc4bfd5e41b6503f0eaeefaa2fc5776a14b14b68dfac229a4` |
| Launcher | `6aa706092a694e8d53825cc28902cb7ebba96ed6a3df2654ae36421bf14441d8` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 150 requests from 51 recorded runs. With the seeds 12 to 15, the draw has 600 pairs.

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

All calls ran in a booking of the RTX 5060 Ti of the development server. No rented machine was used. The times come from the booking script.

| Booking | Start (UTC) | End (UTC) | Minutes | Work | Exit status |
| --- | --- | --- | ---: | --- | ---: |
| b230317 | 2026-12-23 06:42:28 | 2026-12-23 06:57:47 | 15.3 | 35 pairs | 0 |
| b230702 | 2026-12-23 15:12:29 | 2026-12-23 17:07:57 | 115.5 | 212 pairs | 0 |
| b231710 | 2026-12-23 19:46:12 | 2026-12-23 21:41:21 | 115.2 | 205 pairs | 0 |
| b232143 | 2026-12-23 23:44:08 | 2026-12-24 01:25:05 | 101.0 | 148 pairs, then 8 time runs | 0 |
| b240127 | 2026-12-24 03:21:57 | 2026-12-24 03:22:15 | 0.3 | None, see [the fault](#faults-and-deviations) | 2 |
| b240324 | 2026-12-24 05:22:13 | 2026-12-24 05:41:51 | 19.6 | 12 time runs | 0 |
| Total | | | 366.8 | 600 pairs and 20 time runs | |

The total is 6.11 GPU hours. The registered cap for both replays is 14 GPU hours, bookings included.

## Harm result

All 600 pairs are complete. The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| compiled-prompt off | 600 | 6 |
| compiled-prompt on | 600 | 5 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| compiled-prompt off | 8408048 | 11114.5 |
| compiled-prompt on | 5969344 | 8514.3 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 51 | -0.0017 | -0.0094 | +0.0054 |

NO HARM

The rows are in the registered order. All 1,200 replies have HTTP status 200 and a finish reason, and they report 0 cached prompt tokens.
So the elapsed seconds of this table are the times of requests without a cache. They are not the times of a session.

## Time result

The time result is information. It has no effect on the outcome.

The time replay started at 01:07:06 UTC on 2026-12-24, after the last harm pair.
All 20 drawn runs are complete, with 632 work requests and 1,264 calls. No run is incomplete.
The compiled prompt changes 141 of the 632 requests. These 141 pairs come from all 20 runs. The script printed this table:

| Position | Median seconds | Median reused tokens | Total seconds of the runs |
| --- | ---: | ---: | ---: |
| compiled-prompt off | 4.036 | 8887 | 1076.3 |
| compiled-prompt on | 3.495 | 5003 | 1145.7 |

median of the paired differences, on minus off: +0.618 seconds

The medians and the reused tokens are those of the 141 pairs. The total seconds are those of all 632 requests.
The position "on" has the lower median, but the median of the differences in the pairs is above zero. The two numbers answer different questions.
The registration uses the paired difference. It is above zero, so a new work item is about the layout of the compiled prompt (Part 5, section 5.4, rule F6).

## Post hoc: the pairs with an invalid reply

This part is post hoc. The registration does not name it, and it does not change the outcome.

| compiled-prompt off | compiled-prompt on | Pairs |
| --- | --- | ---: |
| valid | valid | 590 |
| invalid | invalid | 1 |
| invalid | valid | 5 |
| valid | invalid | 4 |

The 11 invalid replies come from 7 of the 150 requests. This replay did not study why a reply is invalid.

## Post hoc: the time after a request with a compiled prompt

This part is post hoc. The registration does not name it, and it changes no result.
It divides the 141 pairs by the request before them in the same run. "Evaluated tokens" are the prompt tokens that the engine did not reuse.

| The request before | Pairs | Slower with "on" | Median of the paired differences | Median evaluated tokens, off | Median evaluated tokens, on |
| --- | ---: | ---: | ---: | ---: | ---: |
| It also had a compiled prompt | 119 | 82 | +0.779 seconds | 3,385 | 4,494 |
| It had no compiled prompt | 22 | 8 | −1.208 seconds | 9,353.5 | 6,341.5 |

- **Observation.** The compiled prompt was slower mostly when it followed another compiled prompt. In these pairs, the engine evaluated more tokens with "on".
- **Hypothesis.** An early part of the compiled prompt changes from one request to the next, so the engine cannot reuse the text after it.
  This replay did not test the hypothesis.

## Limits

- The replays do not measure a gain, and they do not measure delivered tasks.
- All requests come from one client, one model file and one set of development tasks. The result does not apply to another client.
- The stored sessions ran with the compiled prompt off. In a session with the switch on, the later requests can be different.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- The time replay asks for one output token, so its times are not the times of a live turn.
- The result is for the registered blobs. On 2026-12-24, 8 of the 25 registered files were different on `dev`, at `6ce2be57`.
  The switches `SessionScope`, `PlanElement` and `SessionRank` can change the compiled prompt. This replay did not test them.

## Faults and deviations

- **One failed booking.** Booking b240127 stopped before any call to the engine. After the score, the builder made the file of harm rows read-only.
  The script opens this file to add rows, also when no pair is open, so it stopped. The builder made the file writable again.
  The SHA-256 of the file is the same before and after the fault. The 18 seconds of the booking are in the total.
- **Wait for the card.** Between the bookings, the replays waited for the card and made no call.
- **What the builder read.** Before the last harm pair, the builder looked only at pair counts and faults. The score ran after the last pair.
  The script printed a time table after 8 of the 20 time runs, and the builder read it. Nothing changed after that.
- **Deviations from the registration:** none. Each replay ran one time. No request, seed, rule or limit changed after the first scored call.

## Private records

A private folder on the development server holds the manifest, the bodies, the launcher, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 137 files. The SHA-256 of the list is `a9b1c347e79f406df673a49fa37e71d22590cf5f43f6ff4996b73c65f17227b6`.
The check of the list passed after both replays. The list has these two files of rows:

| File | SHA-256 |
| --- | --- |
| Harm rows | `74673a089ded89c118f4750d77d1906287deaf4878ca46d8af7a27424ecb9137` |
| Time rows | `7ad0e48462ff3014040ff0822623ef32d8c029701fb001a5ea4e9b6b6f7243e3` |

## Commands

Run these commands on the development server, from a checkout of `bdeb0aca7b6b805adb28557f58cdb2396245e44f`. The registration defines the variables.
Get this commit with `git fetch origin pull/1859/head`.

```sh
python3 scripts/research/masking_replay.py run --switch compiled-prompt --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch compiled-prompt --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
python3 scripts/research/masking_replay.py time --bodies "$OUT/bodies.jsonl" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```

All runs are complete, so the `time` command with `--minutes 0` makes no call and prints the time table again.
