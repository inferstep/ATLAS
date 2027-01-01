# Results of the paired replay of the short tool view

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-23. [Issue #1186](https://github.com/inferstep/ATLAS/issues/1186). Part 3, section 3.8 and Part 8, section 8.2.
This report gives the results of the registered replay. [Registration](short-tool-view-replay.md)

**Outcome: NO HARM.**
The estimate is 0.0000 invalid first replies for each request. The 5 % and 95 % bounds are −0.0123 and +0.0122.
The upper bound is less than the registered margin of 0.05, and the lower bound is not more than 0.

By the registration, the short tool view stays eligible for an integrated round. This replay gives no reason against it.
The switch `ShortToolView` stays off.
The result does not show that the short tool view makes replies better. It gives no information about delivered tasks.

## Candidate

The candidate commit is `7276e89078fa86f8cc70ee7c9057d3781e4c8391`. Each blob equals the registration with its two amendments.

| File | Git blob |
| --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `e6fe7a8f62d576c51970dfed4705e7c8a07f503d` |
| `services/proxy/internal/endpoint/mask.go` | `2b0bf18e1c997af3426b8894f203ffb110e4d4d0` |
| `services/proxy/internal/endpoint/tool_view.go` | `7b33b0973761fab947ebe436f91ca9494d98e7dc` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `40ec5f630f33466e4132851ed1a132719f21a95d` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/profiles/clients/opencode.json` | `aca35a12a39e4b46e9a7e24b325871776af7d49a` |
| `scripts/research/masking_replay.py` | `1549c6deb7c54c598117218200b7fa9bcb36e214` |

| Item | Value |
| --- | --- |
| Commit of the replay script | `3fa7e830a14aa76abfdc95d567d83fdc4be83f9c` |
| SHA-256 of the launcher | `946c13cc7b01d91a6e95c5bf89781e1ff4cb2af90deedf14d5e973324d17445e`, built from the candidate commit with Go 1.26.2 |
| SHA-256 of the manifest | `7021a1e0cfe5faa9677c64f81e9a8f0f0c0ba2321b9ecc4eb01ed0cad11c2d16` |
| SHA-256 of the model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The round record has these three SHA-256 values at 16:22:28 UTC on 2026-12-22. The first replay call came after 18:34:38 UTC on that day.
All commands ran from a checkout of the candidate commit.

## Selection

| Count | Value |
| --- | ---: |
| Distinct client requests | 4,141 |
| Requests with no engine call | 0 |
| Eligible requests | 4,141 |
| Requests in the sample | 150 |
| Recorded runs in the sample | 101 |
| Pairs of the draw, with the seeds 12 to 15 | 600 |

The number of distinct requests is the number of the registration.
All 600 pairs have both rows, and no pair is missing.

The selection used the registered engine image and model file on the processor, with no GPU booking.

## Engine and bookings

Each booking checked these items before its first call:

- The engine image: `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02`.
- The SHA-256 of the model file and of the manifest.
- Two slots of 32,768 tokens and slot saving.
- The host prompt cache: off (`LLAMA_ARG_CACHE_RAM=0`).

The script erased the slot cache before each call. All 1,200 replies have the HTTP status 200 and report 0 cached prompt tokens.

All bookings used the RTX 5060 Ti of the development server. No rented machine was used.

| Booking | Start (UTC) | Seconds | Pairs | End |
| --- | --- | ---: | ---: | --- |
| 1 | 2026-12-22 18:32:29 | 952 | 19 | Too little time for the next pair |
| 2 | 2026-12-22 22:50:40 | 6,947 | 184 | Too little time for the next pair |
| 3 | 2026-12-23 04:46:19 | 6,921 | 167 | Too little time for the next pair |
| 4 | 2026-12-23 13:16:43 | 6,921 | 168 | Too little time for the next pair |
| 5 | 2026-12-23 19:00:04 | 2,694 | 62 | No open pair |
| Total | | 24,435 | 600 | |

The total is 6.79 GPU hours. The registered cap is 14 GPU hours, bookings included.

## Result

The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| short-tool-view off | 600 | 27 |
| short-tool-view on | 600 | 27 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| short-tool-view off | 6268616 | 11975.4 |
| short-tool-view on | 5388900 | 11850.5 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 101 | +0.0000 | -0.0123 | +0.0122 |

NO HARM

The prompt tokens and the elapsed seconds are information. By the registration, they decide nothing.
The replay erases the slot cache before each call, so its times are not the times of a session.

## Post-hoc: the pairs with an invalid reply

This section is post-hoc. The registration does not name it, and it does not change the outcome.

| Short tool view off | Short tool view on | Pairs |
| --- | --- | ---: |
| valid | valid | 562 |
| invalid | invalid | 16 |
| invalid | valid | 11 |
| valid | invalid | 11 |

- **Observation.** The 54 invalid replies come from 24 of the 150 requests. The two positions differ in 22 pairs, 11 in each direction.
- **Observation.** The engine refused no call in either position. So no invalid reply is a refusal of the engine.
- **Not established.** This replay did not study why a reply is invalid.

## Limits

- The replay measures first replies only. It measures no repair, no later turn and no delivered task.
- The recorded requests come from sessions with the long texts. So the replay does not show the path of a session with the short texts.
- The short texts leave more room in the slot. Thus the masking of a long request can be different in the two positions. The result contains this effect.
- The launcher does not have each switch of the product. It has no return of cut reasoning (`ReturnCutReasoning`) and no agent slot (`AgentSlot`), and it makes no repair call.
- The replay does not test the changed text of the parameter `agent` for users with their own agents. All recorded requests have the same subagent tool.
- The result is for one model file, one engine image and one client version.
- The result is for the candidate commit. Later commits on `dev` changed `chat.go`, `mask.go` and other parts of the client profile.
  Up to `f172bb12`, `tool_view.go`, `toolmap.go` and the short texts did not change. The replay did not test the later commits.

## Interruptions, faults and deviations

- **Interruptions of the replay:** none. No booking was stopped after its start. Between the bookings, the replay waited for the card, and it made no call.
- **Faults of the replay:** none.
- **Before the first replay call, until 18:33 UTC on 2026-12-22.** An attempt to rent a machine failed, because the offer was not available. No machine started, and it had no cost.
- **Between bookings 4 and 5, 15:15 UTC on 2026-12-23.** A waiting booking of 120 minutes was cancelled before its start, because the open pairs needed less time.
  The scheduler refused the next request, because the cancelled booking was still open in its records. It accepted the request of 15:17 UTC. No replay call was made in this time.
- **Deviations from the registration with its two amendments:** none. The replay and the score ran one time.

## Private records

A private round folder on the development server holds the manifest, the launcher, the replay rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 113 files.
The SHA-256 of the list is `86b50954b133b69943685a378361122a19beac79d444e54ca944cad8267fb248`. The check of the list passed before the score.

## Commands

The [registration](short-tool-view-replay.md#commands) gives the commands and defines the variables. This command gives the result again from the private records:

```sh
python3 scripts/research/masking_replay.py score --switch short-tool-view --manifest "$OUT/manifest.jsonl" \
  --rows "$OUT/rows.jsonl"
```
