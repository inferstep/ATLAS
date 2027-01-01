# Results of the paired replay of tuned masking

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-23. [Issue #1183](https://github.com/inferstep/ATLAS/issues/1183). Part 3, section 3.7 and Part 8, section 8.2.
This report gives the results of the registered replay. [Registration](tuned-masking-replay.md)

**Outcome: NO HARM.**
The estimate is 0.0000 invalid first replies for each request. The 5 % and 95 % bounds are −0.0081 and +0.0078.
The upper bound is less than the registered margin of 0.05, and the lower bound is not more than 0.

By the registration, tuned masking can now go into an integrated round. The switch `MaskingTuned` stays off until such a round shows a gain.
The result does not show that tuned masking makes replies better. It gives no information about delivered tasks.

## Candidate

Each value equals the registration. The round record has these values at 15:30 UTC on 2026-12-22, before the first replay call.

| Item | Value |
| --- | --- |
| Git blob of `services/proxy/internal/endpoint/mask.go` | `2b0bf18e1c997af3426b8894f203ffb110e4d4d0` |
| Git blob of `services/proxy/profiles/clients/opencode.json` | `222dcfcc60c36487720fa7b251bc8b38ff971b0f`, with `mask_kept_steps` 5 |
| SHA-256 of the launcher | `33062ea2ec3a154bfe626ed237ddc08040f02f7b9d1f4f6afb580fe62685aba4` |
| SHA-256 of the manifest | `4e608e951f9f940338dd9e9f5d1a1b572548f6e1fc05c0bbc7d912eb882cc77c` |
| SHA-256 of the model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The checkout for the commands was `dev` at `3fa7e830a14aa76abfdc95d567d83fdc4be83f9c`.
This commit has the two blobs, the registration and the replay script.

## Selection

| Count | Value |
| --- | ---: |
| Distinct client requests with tools and more than 3 tool results | 1,562 |
| Eligible requests | 360 |
| Requests in the sample | 150 |
| Recorded runs in the sample | 44 |
| Pairs of the draw, with the seeds 12 to 15 | 600 |

These are the counts of the registration.
Part 1 of this work ran the selection again after it merged `dev` into its branch, with the final two blobs. The manifest was identical.

All 600 pairs have both rows, and no pair is missing.
The rows are in the registered order, with the registered first position in each pair.

Each booking compared the SHA-256 of the manifest with the registration before its first call.
The first check in a booking was at 16:14:10 UTC on 2026-12-22, and the replay started at 16:14:32 UTC.

## Engine and bookings

Each booking checked these items before its first call:

- The engine image: `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02`.
- The model file: the SHA-256 of the table above.
- Two slots of 32,768 tokens, slot saving, and the registered engine flags.
- The host prompt cache: off (`LLAMA_ARG_CACHE_RAM=0`).

The script erased the slot cache before each call. All 1,200 replies have HTTP status 200 and report 0 cached prompt tokens.

All bookings used the RTX 5060 Ti of the development server. No rented machine was used. The times come from the booking script.

| Booking | Start (UTC) | Seconds | Pairs | End |
| --- | --- | ---: | ---: | --- |
| 1 | 2026-12-22 16:14:09 | 953 | 27 | Too little time for the next pair |
| 2 | 2026-12-22 18:49:37 | 6,920 | 149 | Too little time for the next pair |
| 3 | 2026-12-23 00:47:18 | 6,914 | 130 | Too little time for the next pair |
| 4 | 2026-12-23 09:00:33 | 6,934 | 173 | Too little time for the next pair |
| 5 | 2026-12-23 17:29:32 | 5,377 | 121 | No open pair |
| Total | | 27,098 | 600 | |

The total is 7.53 GPU hours. The registered cap is 14 GPU hours, bookings included.

## Result

The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| masking-tuned off | 600 | 16 |
| masking-tuned on | 600 | 16 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 44 | +0.0000 | -0.0081 | +0.0078 |

NO HARM

"masking-tuned off" is the current rule. "masking-tuned on" is the tuned rule. Masking is on in both positions.

## Post-hoc: the pairs with an invalid reply

This section is post-hoc. The registration does not name it, and it does not change the outcome.

| Current rule | Tuned rule | Pairs |
| --- | --- | ---: |
| valid | valid | 577 |
| invalid | invalid | 9 |
| invalid | valid | 7 |
| valid | invalid | 7 |

- **Observation.** The 32 invalid replies come from 18 of the 150 requests. The two rules differ in 14 pairs, 7 in each direction.
- **Observation.** The engine refused no call in either position, and each reply has a finish reason. So no invalid reply is an engine error.
- **Not established.** This replay did not study why a reply is invalid.

## Limits

- The replay measures only the direct effect of the rule on the reply to the changed request.
  It does not measure the effect on later turns, on repeated reads or on delivery.
- All requests come from development tasks and from one client. The result does not apply to another client.
- The number of 5 steps comes from the experiment [K and the token budget](k-and-token-budget.md).
  It had 16 tasks, two seeds and one client. It used a prototype in front of the engine and a superseded model file, not the masking of the product.
  It showed fewer repeated reads with 5 steps. It showed no gain in delivery, and this page claims none.
- The result is for the two registered blobs. Later commits on `dev` changed both files.
  By a reading of the difference up to `20c3a6623`, these commits do not change which tool results masking keeps, and `mask_kept_steps` is still 5.
  The replay did not test these commits.

## Interruptions, faults and deviations

- **Interruptions:** none. No booking was stopped. Between the bookings, the replay waited for the card, and it made no call.
- **Faults:** none.
- **Deviations from the registration:** none. The replay ran one time.

## Private records

A private round folder on the development server holds the manifest, the launcher, the replay rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 114 files.
The SHA-256 of the list is `8c7575d461497fbbf7463ebf118f9052463b416e58a0e9b90583041994e9d62f`. The check of the list passed after the score.

## Commands

Run these commands on the development server, from a checkout of the commit above. The registration defines the variables.

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch masking-tuned --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch masking-tuned --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```
