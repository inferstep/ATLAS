# Results of the time and harm replay of the held compiled prompt

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-25. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184). Part 3, section 3.7, Part 5, section 5.4 and Part 8, section 8.2.
This report gives the results of the registered replays. [Registration](held-compiled-prompt-replay.md)
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Time outcome: PASS.** The median of the paired differences is −1.025 seconds, with the compiled prompt on minus off.
The registered rule needs zero or less.

**Harm outcome: NO HARM.** The estimate is +0.0050 invalid first replies for each request. The 5 % and 95 % bounds are −0.0048 and +0.0155.
The upper bound is less than the margin of 0.05. The lower bound is not more than 0.

By the registration, the held form is eligible for an integrated round.
The switch `CompiledPrompt` stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

The time rule has no error range. So the PASS does not prove that the held form is faster.
The replays measure no gain and no delivered task. NO HARM does not show that the held form makes the replies better.

## Candidate

The two positions have the switch `Masking` on. They differ only in the switch `CompiledPrompt`.
The candidate is the **held form**: the message that replaces the old part of a session stays the same for a group of 5 steps.
[The rules page](compiled-prompt.md#the-packet-stays-the-same-for-a-group-of-steps) has the exact rule.

All replay commands ran from a clean checkout of commit `437a564a6d2194d3fa52f23cca42dffc7aa39d26`, which the registration names.
Before the first call, all 32 registered blobs were equal at this commit. The registration needed no amendment.

## Inputs

Each value equals the registration. Each booking compared the four files with these values before its first call.

| File | SHA-256 |
| --- | --- |
| Manifest | `bfbcb32c636fc3cbf3696b5c88ec00bfab9f2a5373629b23174b0a8e7d1b8070` |
| Ordered bodies | `a095ace781f1c3f99b628cf6bf41c103ef85580def4272ba878afdf71833b7cb` |
| Rows file of the first time replay, which names the 20 left-out runs | `7ad0e48462ff3014040ff0822623ef32d8c029701fb001a5ea4e9b6b6f7243e3` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

## Engine and bookings

These settings were the same in all bookings. They equal the registration, and the booking script checked them before the first call.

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
| b241602 | 2026-12-24 19:14:55 | 2026-12-24 19:26:49 | 11.9 | 7 time runs | 0 |
| b241929 | 2026-12-24 22:49:32 | 2026-12-24 23:58:17 | 68.8 | 44 time runs | 0 |
| b250001 | 2026-12-25 02:38:09 | 2026-12-25 04:33:46 | 115.6 | 198 harm pairs | 0 |
| b250436 | 2026-12-25 04:38:16 | 2026-12-25 06:33:45 | 115.5 | 198 harm pairs | 0 |
| b250636 | 2026-12-25 09:00:18 | 2026-12-25 10:56:56 | 116.6 | 188 harm pairs | 0 |
| b251058 | 2026-12-25 11:02:03 | 2026-12-25 11:07:52 | 5.8 | 16 harm pairs | 0 |
| Total | | | 434.2 | 51 time runs and 600 harm pairs | |

The total is 7.24 GPU hours. The registered cap is 14 GPU hours. No booking failed or stopped early.
The commit with the time outcome has the date 2026-12-25 00:01:15 UTC. The first harm booking started after it.

## Time result

All 51 runs are complete, with 1,613 turns and 3,226 calls. The rule needs 40 complete runs. The script printed this result:

```text
runs of the draw: 51
runs still open: 0
incomplete runs: 0
pairs with a compiled prompt: 296, from 51 runs

| Position | Median seconds | Median reused tokens | Total seconds of the runs |
| --- | ---: | ---: | ---: |
| compiled-prompt off | 2.938 | 9592 | 2557.9 |
| compiled-prompt on | 0.843 | 7998 | 2205.8 |

median of the paired differences, on minus off: -1.025 seconds
```

The medians and the reused tokens are those of the 296 pairs. The total seconds are those of all 1,613 turns.
The printed value is less than zero, so the outcome is **PASS**. This is the point rule of experiment P0-6 (Part 5, section 5.4).

The [first replay](compiled-prompt-replay-results.md) of the earlier form gave +0.618 seconds on 20 other runs.
The two values come from different runs, so their difference is not a measurement of the repair.

## Harm result

All 600 registered pairs are complete, and no pair is missing. The score command printed these tables and this outcome:

| Position | Replies | Invalid first replies |
| --- | ---: | ---: |
| compiled-prompt off | 600 | 6 |
| compiled-prompt on | 600 | 9 |

| Position | Prompt tokens | Elapsed seconds |
| --- | ---: | ---: |
| compiled-prompt off | 8408048 | 11214.9 |
| compiled-prompt on | 6565496 | 9905.9 |

| Requests | Runs | Estimate | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 51 | +0.0050 | -0.0048 | +0.0155 |

NO HARM

The rows are in the registered order. All 1,200 replies have HTTP status 200 and a finish reason, and they report 0 cached prompt tokens.
So the elapsed seconds of this table are the times of requests without a cache. They are not the times of a session.

## Post hoc: the pairs with an invalid reply

This part is post hoc. The registration does not name it, and it does not change the outcome.

| compiled-prompt off | compiled-prompt on | Pairs |
| --- | --- | ---: |
| valid | valid | 587 |
| invalid | invalid | 2 |
| invalid | valid | 4 |
| valid | invalid | 7 |

The 15 invalid replies come from 11 of the 150 requests. This replay did not study why a reply is invalid.

## Limits

- The replays do not measure a gain, and they do not measure delivered tasks.
- The requests come from one client, one model file and stored sessions with the compiled prompt off. In a session with the switch on, the later requests can be different.
- The time replay asks for one output token. So the recorded reply is not in the cache before the next request, in both positions. The times are not the times of a live turn.
- The time rule has no error range.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- A held packet can have an old copy of a file that a later message changes. The harm replay does not count these cases apart.
- The launcher that made the requests does not have each switch of the product. For example, it does not return cut thinking.
- The result is for the registered blobs. On 2026-12-25, 5 of the 32 registered files were different on `dev`, at `e9caa69b`.

## Faults and deviations

- **Faults:** none. Each booking ended with exit status 0, and each engine check passed.
- **Wait for the card.** Between the bookings, the replays waited for the card and made no call.
- **What the builder read.** While a time run was open, the builder read only run counts and faults.
  Before the last harm pair, the builder read only pair counts and faults. The score ran one time, after the last pair.
- **One table that had no effect.** After the last time run, the builder also calculated the paired differences for four size limits.
  The registration uses that table only after a FAIL. The outcome was PASS, so the table changed nothing.
- **Deviations from the registration:** none. Each replay ran one time. No request, run, seed, rule or limit changed after the first scored call.

## Private records

A private folder on the development server holds the manifest, the bodies, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 142 files. The SHA-256 of the list is `31948e357929d1f729319dde4042776934506db4e1902529f9e72f698c10c25f`.
The check of the list passed after both replays. The list has these two files of rows:

| File | SHA-256 |
| --- | --- |
| Time rows | `23a932f479ffcf7b1650b17869347c0cc89a94eda76dafa3b9890fdfcd22e35f` |
| Harm rows | `385fee3503ab3def93515f84cd3735a5caf8bcfbd2dfdc1eca3fe70d363aeb3f` |

## Commands

Run these commands on the development server, from a checkout of `437a564a6d2194d3fa52f23cca42dffc7aa39d26`.
The [registration](held-compiled-prompt-replay.md#commands) defines the variables. The replays used the first two commands, and the third command makes the score:

```sh
python3 scripts/research/masking_replay.py time --switch compiled-prompt --bodies "$OUT/bodies.jsonl" --without "$FIRST" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py run --switch compiled-prompt --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch compiled-prompt --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```

All runs are complete, so the `time` command with `--minutes 0` makes no call and prints the time table again.
