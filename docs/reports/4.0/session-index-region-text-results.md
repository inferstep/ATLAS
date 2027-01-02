# Results of the cause test of the session index regions

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-24. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2.
This report gives the result of the registered three-arm test. [Registration](session-index-invalid-replies.md#registration-of-the-three-arm-test)

**Outcome: CAUSE: the text of the regions.**
The **regions** are the old parts of a session that the [session index](session-index.md) puts into a long request.
With the regions, 24 of 300 replies had 2,000 or more generated tokens. With neutral text of the same length, 10 of 300 had this length. Without regions, 6 of 300 had it.

- The effect repeated on new requests. "Regions" minus "off" is +0.0600, and its lower bound is +0.0324.
- The text of the regions is a cause. "Regions" minus "neutral" is +0.0467, and its lower bound is +0.0210.
- The test does not name the longer prompt as a cause. "Neutral" minus "off" is +0.0133, and its lower bound is -0.0036.

By the registration, one new work item repairs the text: which regions the packet shows, and in which form.
The switch `SessionRank` stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

This test is a search for a cause. It is not a second harm replay, and it does not change the [outcome of the first one](session-index-replay-results.md).
It measures no gain and no delivered task.

## Inputs

All replies ran from commit `278753f134de73f5a37e1a8cf9092c3bdb233fcb`. It is the merge of the registration into `dev` ([#1893](https://github.com/inferstep/ATLAS/pull/1893)).
Before the first call, all 16 registered SHA-256 values were equal at this commit: 14 files of the repository and two private manifests.

| File | SHA-256 |
| --- | --- |
| Manifest with the three bodies of each request | `1aadeda059385d56cf9298fccc5cf39c6f699c13903fb35b851c5a64c2b62b2d` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 150 requests from 56 recorded runs. With three arms and the seeds 12 and 13, the draw has 900 replies.

## Engine and bookings

Each booking checked the manifest, the model file, the engine image and these settings before its first call. They equal the registration, with no difference.

| Setting | Value |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02` |
| Slots and context | `--parallel 2 -c 65536`: 2 slots of 32,768 tokens each |
| KV cache and batch | `-ctk f16 -ctv f16 -b 1024 -ub 1024` |
| Context checkpoints and slot saving | `--ctx-checkpoints 8 --slot-save-path /slots` |
| Processor | `-ngl 99 --flash-attn on` |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |

All 900 replies ran on one rented machine with an RTX 5060 Ti.
A dated [amendment](session-index-invalid-replies.md#amendment-before-the-first-scored-call) named the machine before the first scored call.
The machine first passed the two-request proof of the [rented machine check](rented-gpu-worker-check.md), with no difference.

A booking is one run of the booking script on this machine. No booking failed or stopped early.

| Booking | Start (UTC) | End (UTC) | Seconds | Replies | Exit status |
| --- | --- | --- | ---: | ---: | ---: |
| r01 | 2026-12-24 12:11:39 | 2026-12-24 12:24:17 | 758 | 54 | 0 |
| r02 | 2026-12-24 12:24:43 | 2026-12-24 14:16:53 | 6,730 | 492 | 0 |
| r03 | 2026-12-24 14:17:09 | 2026-12-24 16:03:19 | 6,370 | 354 | 0 |
| Total | | | 13,858 | 900 | |

The total is 3.85 GPU hours. The registered cap is 8 GPU hours, bookings included.
The two proof requests used 102 more seconds before the test. They are not replies of the test.

## Result

All 900 replies are complete. The score command ran one time after the last reply. It printed these tables and this outcome:

| Arm | Replies | 2000 or more tokens | 1000 or more tokens | Invalid | Exact loops | Prompt tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| off | 300 | 6 | 32 | 4 | 1 | 2902726 |
| regions | 300 | 24 | 48 | 8 | 0 | 4157598 |
| neutral | 300 | 10 | 27 | 6 | 0 | 4157646 |

| Difference | Estimate | Lower bound | Upper bound |
| --- | ---: | ---: | ---: |
| regions minus off | +0.0600 | +0.0324 | +0.0917 |
| regions minus neutral | +0.0467 | +0.0210 | +0.0755 |
| neutral minus off | +0.0133 | -0.0036 | +0.0336 |

CAUSE: the text of the regions

The registered rule gives these answers, in its order:

| Condition | Answer |
| --- | --- |
| A reply is open at the GPU cap | No |
| The lower bound of "regions" minus "off" is 0 or less | No. It is +0.0324, so the effect repeated. |
| The lower bound of "regions" minus "neutral" is more than 0 | Yes. It is +0.0210. CAUSE: the text of the regions |
| The lower bound of "neutral" minus "off" is more than 0 | No. It is -0.0036. |

The last answer does not show that a longer prompt has no effect. The upper bound of this difference is +0.0336.

The invalid replies, the replies with 1,000 or more tokens and the exact loops are information only. No rule uses them.
All 900 replies have HTTP status 200, and they report 0 cached prompt tokens. The rows are in the registered order.

## Post hoc: where the long replies are

We made these counts after the result. The registration does not name them, and they do not change the outcome.
A long reply has 2,000 or more generated tokens.

| Arm | Long replies | Requests | Runs | Generated tokens of all replies |
| --- | ---: | ---: | ---: | ---: |
| off | 6 | 5 | 5 | 105,993 |
| regions | 24 | 19 | 18 | 163,545 |
| neutral | 10 | 8 | 6 | 116,240 |

- **Observation.** The long replies with the regions come from 18 of the 56 runs. So one run does not make the result.
- **Observation.** In 19 of the 300 pairs of a request and a seed, only the arm "regions" has a long reply. Only "neutral" has one in 4 pairs, and only "off" in 3 pairs.
- **Not established.** The test does not show which property of the text makes the replies long.
  The content, the form as many blocks of code and command output, and old text that no longer agrees with the files are possible properties.

## Limits

These are the limits of the registration:

- **Position.** The test did not change the position of the regions in the packet. So it cannot name the position as a cause.
- **Form.** The neutral text is legal prose in one block. The regions are code and command output in many blocks, with labels and two lines of introduction.
  So "the text of the regions" includes this form, not only the content.
- **Heading.** The neutral section keeps the heading "Old parts of this session", but its text is not a part of the session. This can also have an effect on the model.
- **Earlier packet.** The bodies have the form of the packet from before the change of GF-1510, which changed when the endpoint makes the packet again.
- **Same runs.** 42 of the 56 runs also have a request in the first sample. So the draw has new requests, but not a new set of sessions.
- **First reply only.** The test measured one reply to each stored request. It measured no later turn and no delivered task, and it shows no gain.
- **One client and one model file.** The requests come from stored sessions with the switch off.

The times are from one rented machine. They are descriptive, and we do not compare them with times of the development server.

## Faults and deviations

- **Faults:** none. Each booking ended with exit status 0, and no engine ran out of memory.
- **Machine.** The test ran on a rented machine, because other tests used the card of the development server.
  The amendment gives this change. It changed no arm, sample, seed, order, measure, rule, engine setting or cap.
- **Deviations from the registration:** none other than that amendment. The test ran one time. No registered script changed.
- **What the builder read.** Before the last reply, the builder looked only at counts and faults. The builder started the score 115 seconds after the end of the last booking.
- **End of the rental.** The machine held no key or password of the project. After a check of the copied records, it was destroyed at 16:05 UTC on 2026-12-24. It cost 0.69 dollars.

## Private records

A private folder on the development server holds the manifest, the rows, the score, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 92 files. The SHA-256 of the list is `8a60b5d9d4ff4aa30738caaed3381d4cc247e7768d8eea782656117abfd37fc6`.
The list has these two files:

| File | SHA-256 |
| --- | --- |
| Rows | `9f7f8d8450c46afa5092b2bf6d4322021ce43c30cc346faf080d36c748047c4f` |
| Output of the score command | `204d79a36aaedbca31b1be1ad56c4c9d811d3e693c60bf0576495aab6c413d0a` |

## Commands

Run these commands from a checkout of `278753f134de73f5a37e1a8cf9092c3bdb233fcb`. The [registration](session-index-invalid-replies.md#commands) defines the variables.

```sh
python3 scripts/research/region_text_replay.py run --manifest "$OUT/manifest.jsonl" --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/region_text_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```

The score needs no engine and no graphics card.
