# Results of the paired replay of product masking

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-12. [Issue #1140](https://github.com/inferstep/ATLAS/issues/1140). Part 8, section 8.8, row 2.5a.
This report gives the results of the registered replay. [Registration](product-masking-replay.md)

**Outcome: NO HARM.**
The estimate is −0.0433 invalid first replies for each request. The 5 % and 95 % bounds are −0.0833 and −0.0082.
The upper bound is less than the registered margin of 0.05.

By the registration, this outcome meets the invalid-reply condition of row 2.5a. Thus masking passes row 2.5a for this candidate.
A new item switches masking on at Level 1. This change does not move the switch.

The result does not show that masking makes replies better.
All of the decrease comes from 7 requests that were too long for the engine with masking off. See "Refused requests".

## Candidate

| Item | Value |
| --- | --- |
| Candidate commit | `4975ee0024d0b5dc87f49d3193e9721da5115fd0` |
| Git blob of `services/proxy/internal/endpoint/mask.go` | `617e856f5d481627a01faee15170ea1ea275f630`, the blob of the registration |
| Launcher SHA-256 | `fa6123ab22f48a4a88259b98842d4a45f3207846736db723783ea9ec9149d3a9`, built from the candidate commit with Go 1.26.2 |
| Commit of the replay script | `960bdb0a0cbc3083f516e6740a0f3b38fa62a470` |
| Checkout of dev for the commands | `7dc7e338423469f03dea1eaaeb32f6cc671e1c98` |

## Selection

| Count | Value |
| --- | ---: |
| Distinct client work requests | 9,831 |
| Requests with no engine call | 0 |
| Eligible requests | 1,083 |
| Requests in the sample | 150 |
| Recorded runs in the sample | 108 |

The number of distinct requests is the number of the registration.

| Outcome of the masking rule | Requests |
| --- | ---: |
| `unchanged` | 8,748 |
| `masked` | 1,019 |
| `overflow_cut` | 49 |
| `overflow_masked` | 15 |
| `count_failed` | 0 |

More than 150 requests were eligible. Thus the draw rule gave the fixed sample of 150 requests and the seeds 12 to 15.
The draw has 600 pairs. All 600 pairs have both rows, and no pair is missing.
The rows are in the registered order, with the registered first position in each pair.

The selection used the registered engine image and model file on the processor, with no GPU booking.
Before the selection, 20 recorded requests were counted again. All 20 counts were equal to the recorded sizes.

The SHA-256 of the manifest is `9ca38177ce5d95aa169f73c3eec41e03c3c1d8e766ad59494e406698de334d89`.
The round record has this value at 04:39:50 UTC. The first replay call came after 04:57:48 UTC.
Each booking compared the manifest with this value before its first call.

## Engine and bookings

Each booking checked these items before its first call:

- The engine image: `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02`.
- The model file: SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.
- Two slots of 32,768 tokens, slot saving, and the engine flags of the screen registration.
- The host prompt cache: off (`LLAMA_ARG_CACHE_RAM=0`).

The script erased the slot cache before each call. All 1,172 replies with HTTP status 200 report 0 cached prompt tokens.

All bookings used the development RTX 5060 Ti on 2026-12-12. The times come from the booking script.

| Booking | Start (UTC) | Seconds | Pairs | End |
| --- | --- | ---: | ---: | --- |
| 1 | 04:57:09 | 932 | 20 | Too little time for the next pair |
| 2 | 05:34:23 | 6,063 | 138 | Too little time for the next pair |
| 3 | 09:05:21 | 6,963 | 135 | Too little time for the next pair |
| 4 | 11:09:47 | 6,961 | 128 | Too little time for the next pair |
| 5 | 14:22:29 | 6,929 | 116 | Too little time for the next pair |
| 6 | 16:47:11 | 4,137 | 63 | No open pair |
| Total | | 31,985 | 600 | |

The total is 8.88 GPU hours. The registered cap is 14 GPU hours.

## Result

The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| masking off | 600 | 47 |
| masking on | 600 | 21 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 108 | -0.0433 | -0.0833 | -0.0082 |

NO HARM

## Refused requests

This section is not part of the registered rule. It was written after the score, and it does not change the outcome.

- **Observation.** With masking off, the engine refused 28 of the 600 calls with HTTP status 400 (`exceed_context_size_error`).
  These calls are 7 requests from 6 runs, each with all four seeds. With masking on, the engine refused no call.
- **Established.** The registration counts an engine error as an invalid reply. Thus 28 of the 47 invalid replies with masking off are refusals.
- **Observation.** The table gives the same calculation without the 7 requests.

| Requests | Runs | Invalid, off | Invalid, on | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 143 | 102 | 19 | 21 | +0.0035 | -0.0153 | +0.0217 |

Without the refused requests, the upper bound is also less than 0.05. The estimate is then near zero, and its bounds include zero.
This replay did not study why a reply is invalid.

## Limits

- The replay measures only the direct effect of masking on the reply to the changed request.
  It does not measure the effect on later turns. The delivery condition comes from the [screen](product-masking-results.md), where both positions delivered 7 of 24 runs.
- The result is for the candidate commit. Later commits on dev changed `mask.go`.
  They changed what happens when a token count fails, and the log fields and events. The replay did not test these changes.
- The result is for one model file, one engine image and the recorded requests of one client image.

## Interruptions, faults and deviations

- **Before any replay call, 03:57 UTC.** The engine of the selection used more memory than its limit allowed without swapping.
  It was stopped before it counted a token, and started again at 03:57:30 UTC with `--no-repack`. The selection then ran one time, to its end at 04:40:32 UTC.
- **Between bookings 2 and 3, 07:17 UTC.** The scheduler refused a request for a booking, because booking 2 was still open in its records.
  The next request was accepted. No replay call was made in this time.
- **Stopped bookings:** none.
- **Protocol faults:** none. No transport failure stopped the replay. The 28 refusals are engine replies, and the script wrote them as rows.
- **Deviations from the registration:** none. The replay ran one time.

## Private records

A private round folder on the development server holds the manifest, the replay rows, the selection records, the engine logs and the booking records.
The repository omits them, because they contain request text of a private split.

A private list gives the SHA-256 of 140 files.
The SHA-256 of the list is `4c3d6767e84fe271373dd4b60d250d099898ffb89d70ac3f19dd108898b31371`. The check of the list passed before the score.

## Commands

Run these commands on the development server, from a checkout of dev with the registration. The registration defines the variables.

```sh
python3 -m pytest -q tests/e2e/test_masking_replay.py
(cd "$CANDIDATE/services/proxy" && go build -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
sha256sum "$OUT/maskingscreen"
python3 scripts/research/masking_replay.py select --launcher "$OUT/maskingscreen" \
  --engine "$ENGINE" --manifest "$OUT/manifest.jsonl" $ROUNDS
python3 scripts/research/masking_replay.py run --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
(cd "$OUT" && sha256sum --check --quiet manifest.sha256)
python3 scripts/research/masking_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
