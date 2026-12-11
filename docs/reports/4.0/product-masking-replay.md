# Registration for the paired replay of product masking

Registered on 2026-12-11, before any replay call. [Issue #1140](https://github.com/inferstep/ATLAS/issues/1140). Part 8, section 8.8, row 2.5a.

**Masking** is the Level 1 mechanism that replaces old tool results in a long request. The **switch** turns it on or off.
This replay sends the same request to the engine twice, once in each switch position, with the same seed.

## Question and decision

The question: does the frozen product masking change the rate of invalid first replies of the engine for the same request?
The answer decides the invalid-reply condition of row 2.5a for this candidate.

The live screen reported HARM: 22 invalid first replies with masking on, 20 with masking off. [Screen results](product-masking-results.md)
That screen cannot separate masking from run-to-run variation. Its two live positions took different paths after the first different reply.
With masking on, masking changed only 10 of the 373 requests that it checked.
An analysis after the screen found that 4 of the 5 extra invalid replies came before a masked request, or in runs where masking changed nothing.
Up to the first difference between the two live positions, 319 pairs got the same engine input. In all 319 pairs, the engine gave the same reply. [Where the arms differ](product-masking-results.md#where-the-arms-differ)
Thus a replay of the same request with the same seed removes the variation of the client path.

The screen result is an observation. "The client path, not masking, caused the extra invalid replies" is a hypothesis. This replay tests it.
We wrote this rule after the screen result and before any replay call.

## Candidate

| Item | Value |
| --- | --- |
| Candidate commit | `4975ee0024d0b5dc87f49d3193e9721da5115fd0`, the dev merge of the masking code of the screen |
| Git blob of `services/proxy/internal/endpoint/mask.go` | `617e856f5d481627a01faee15170ea1ea275f630`. The measured commit `097b15ca` of the screen has the same blob. |
| Launcher | `services/proxy/internal/endpoint/maskingscreen`, built from the candidate commit |

A later dev commit changed `mask.go` (fallback to Level 0 when the token count fails). Thus build the launcher from the candidate commit, not from dev.

The launcher runs the product chat handler with masking context 32,768 tokens and output 4,096 tokens.
It sends model calls to the "door" address, and token counts to the engine.
It makes one model call for each client work request.

## Sample rule

Use the private Phase 0 rounds on the development server whose run rows record the client image of the screen registration.
The image ID is `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`. [Screen registration](product-masking-screen.md)

| Report that published the rounds | Rounds |
| --- | --- |
| [Calibrated development split](../phase0-development-split.md) | Smoke and calibration rounds, and the attempt before the harness correction |
| [Gate G0 result of the Phase 0 context comparison](../p0-5-first-round.md) | Arms A, B and C of the round, and of the first attempt that the report sets aside |
| [Harm screen of the short tool view](short-tool-view-screen.md) | Three rounds |
| [Session supply](context-replay-session-supply.md) | Two collections of three-task sessions |
| [K and the token budget](k-and-token-budget.md) | Six rounds |
| [Product masking screen](product-masking-results.md) | Masking off, masking on, and two preflights |
| [Verifier bench run](verifier-bench-run.md) | Arm A replays, seeds 9, 10 and 11 |

Two folders are copies of earlier rounds: the selected calibration of the development split, and the round records of the session supply.
Give each copy after its source. The copies then add no requests.
The rescoring folder of the corrected number comparison has run rows but no request records. Do not give it.

A **request** is a distinct client work request with tools and more than 3 tool results.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs, in the order of the command.
On 2026-12-11, the rounds held 9,831 requests. Except in the two copies, no request occurred in two runs.

Send each request to two launchers, one with the switch off and one with the switch on.
A request is **eligible** when the two engine bodies differ as JSON.
Count a request with no engine call, and exclude it.
Refuse the selection when the switch-on launcher logs a failed token count.

The selection needs only token counts. It can use the engine image and model file of the replay on the processor, with no GPU booking.

## Draws

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use seeds 12 to 15. With fewer than 75 eligible requests, use seeds 12 to 19.
- With fewer than 40 eligible requests, do not replay. The outcome is INCONCLUSIVE.
- A **pair** is one request and one seed in both switch positions. The draw gives at most 600 pairs.

Replay the pairs in the order of the sorted sample, then of the seed.
Send masking off first in pairs 0, 2, 4 and so on. Send masking on first in pairs 1, 3, 5 and so on.

## Engine

Use the engine settings of the screen registration: the engine image, the model, two slots of 32,768 tokens and slot saving.
Switch off the host prompt cache (`LLAMA_ARG_CACHE_RAM=0`). Erase the slot cache before each call.

Send each body to the engine as the launcher sent it. Add only the `seed` field.
All 9,831 recorded bodies ask for 4,096 output tokens (`max_completion_tokens`), stream the reply and have no seed.
Thus the registered output limit of 4,096 applies. The replay has no cap on the remaining tokens of a run.

## Measure and rule

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with masking on − invalid with masking off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The margin of 0.05 (5 percentage points) comes from the exposure of the screen.
Masking changed 10 requests in 24 runs, so 5 points is 0.5 extra invalid replies in 24 runs.
That is less than one invalid reply, the resolution of the count of experiment P0-2. [P0-2 methods and results](short-tool-view-screen.md)

## Effects of the outcome

- **NO HARM** meets the invalid-reply condition of row 2.5a. Both positions of the screen delivered 7 of 24 runs. Thus masking passes row 2.5a, and a new item switches it on at Level 1.
- **HARM** keeps the switch off.
- **INCONCLUSIVE** keeps the switch off.

The replay runs one time. No other screen of this candidate follows. A changed masking rule is a new candidate and needs a new registration.

The free baseline is the switch-off position in the same run (Part 5, section 5.1, rule 3).

The GPU cap is 14 GPU hours, bookings included. If the cap stops the replay, the outcome is INCONCLUSIVE.
The replay of the screen took a median of 26.7 s for each long request. Thus the draw needs about 9 to 12 GPU hours.

## Limit

The replay measures only the direct effect of masking on the reply to the changed request.
It does not measure the effect on later turns. The delivery condition comes from the screen.

## Private records

The **manifest** has one row for each eligible request:

| Field | Value |
| --- | --- |
| `request` | The request hash |
| `round`, `run` | The round folder and the run of the first occurrence |
| `off`, `on` | The engine body of each switch position, as the launcher sent it |

The **replay rows** have one row for each call:

| Field | Value |
| --- | --- |
| `request`, `seed` | The pair |
| `masking` | The switch position |
| `status` | The HTTP status of the engine |
| `reply` | The raw reply of the engine |
| `elapsed_s` | The seconds of the call |

The run writes the two rows of a pair together, or no row. The score refuses a row with no pair, a second row for the same request, position and seed, and a row that the draw does not give.
The script prints only counts, hashes and the result tables.

## Commands

Run these commands on the development server, from a checkout of dev with this registration.
`CANDIDATE` is a checkout of the candidate commit. `OUT` is a new private folder.
`ENGINE` is the engine address. `ROUNDS` is the list of round folders in the order of the sample rule.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.
The scripts need Python 3.9 or later.

```sh
python3 -m pytest -q tests/e2e/test_masking_replay.py
(cd "$CANDIDATE/services/proxy" && go build -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
sha256sum "$OUT/maskingscreen"
python3 scripts/research/masking_replay.py select --launcher "$OUT/maskingscreen" \
  --engine "$ENGINE" --manifest "$OUT/manifest.jsonl" $ROUNDS
python3 scripts/research/masking_replay.py run --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```

The selection prints the counts, the outcomes of the masking rule and the SHA-256 of the manifest.
The selection never replaces a manifest.
Run the replay again in each booking. It continues with the open pairs. A transport failure stops it with no part of a pair written.
The score prints the table of each position, the table of the estimate and bounds, and the outcome on its last line.
