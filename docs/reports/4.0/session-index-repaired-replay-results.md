# Results of the harm test of the repaired session index

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-25. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2.
This report gives the result of the registered harm test. [Registration](session-index-repaired-replay.md)

**Outcome: NO HARM.**
The **regions** are the old parts of a session that the [session index](session-index.md) puts into a long request.
In the **repaired form**, a request has regions only while the current request of the user [follows the packet](session-index.md#when-the-packet-gets-regions).

| Measure | Regions off, of 520 replies | Regions on, of 520 replies | Upper bound of the difference |
| --- | ---: | ---: | ---: |
| Invalid first reply | 7 | 12 | +0.0260 |
| Long reply, with 2,000 or more generated tokens | 14 | 21 | +0.0404 |

Both upper bounds are less than the registered margin of 0.05. No lower bound is more than 0.

By the registration, the switch `SessionRank` can join a later integrated round.
It stays off, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

NO HARM does not show that the regions have no effect. Both estimates are more than 0, and the bounds permit a small harm.
The test measures no gain and no delivered task. It does not change the outcome HARM of the [first replay](session-index-replay-results.md), which tested the earlier form.

## Inputs

All replies ran from commit `0f9dd2c2495de886af2353e4a052dab03c3f3f22`. It is the merge of the registration into `dev` ([#1907](https://github.com/inferstep/ATLAS/pull/1907)).
Before the first call, the 14 registered scripts and the manifest had the registered SHA-256 values.

| File | SHA-256 |
| --- | --- |
| Manifest with the two bodies of each request | `b7a269f2ee56ffb27d4711591030f6aab881b56bf22811dc1299bc34c0f5ebd6` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

The sample has 65 requests from 26 recorded runs with 24 run names. With the seeds 12 to 19 and two positions, the draw has 520 pairs and 1,040 replies.

## Machine

All 1,040 replies ran on one rented machine with an RTX 5060 Ti 16 GB, a power limit of 180 W and the graphics driver 580.95.05.
A dated [amendment](session-index-repaired-replay.md#amendment-before-the-first-scored-call) named the machine before the first scored call.
The machine first passed the two-request proof of the [rented machine check](rented-gpu-worker-check.md): 2 replies, and no difference from the reference.

## Engine and bookings

Each booking checked the manifest, the model file, the engine image and these settings before its first call. They equal the registration.

| Setting | Value |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, build `b1-1579b02` |
| Slots and context | `--parallel 2 -c 65536`: 2 slots of 32,768 tokens each |
| KV cache and batch | `-ctk f16 -ctv f16 -b 1024 -ub 1024` |
| Context checkpoints and slot saving | `--ctx-checkpoints 8 --slot-save-path /slots` |
| Processor | `-ngl 99 --flash-attn on` |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Steering vector | None |

A booking is one run of the booking script on this machine. No booking failed or stopped early.

| Booking | Start (UTC) | End (UTC) | Seconds | Replies | Exit status |
| --- | --- | --- | ---: | ---: | ---: |
| r01 | 2026-12-25 12:01:08 | 2026-12-25 12:13:25 | 737 | 74 | 0 |
| r02 | 2026-12-25 12:14:01 | 2026-12-25 14:06:08 | 6,727 | 484 | 0 |
| r03 | 2026-12-25 14:06:30 | 2026-12-25 15:58:52 | 6,742 | 366 | 0 |
| r04 | 2026-12-25 15:59:36 | 2026-12-25 16:22:45 | 1,389 | 116 | 0 |
| Total | | | 15,595 | 1,040 | |

The total is 4.33 GPU hours. The registered cap is 8 GPU hours, bookings included.
The two proof requests used 120 more seconds before the test. They are not replies of the test. The rental cost 0.65 dollars.

## Result

All 520 pairs are complete. The score command printed these tables and this outcome. A second run on the same files printed the same text:

| Position | Replies | Invalid first replies | Replies of 2000 or more tokens |
| --- | ---: | ---: | ---: |
| session-rank off | 520 | 7 | 14 |
| session-rank on | 520 | 12 | 21 |

| Measure | Estimate | Lower bound | Upper bound |
| --- | ---: | ---: | ---: |
| Invalid first reply | +0.0096 | -0.0069 | +0.0260 |
| Long reply | +0.0135 | -0.0104 | +0.0404 |

NO HARM

The registered rule gives these answers, in its order:

| Condition | Answer |
| --- | --- |
| A pair is missing, there are fewer than 40 requests, or the GPU cap stopped the test | No. There are 520 pairs and 65 requests. |
| A lower bound is more than 0 | No. They are -0.0069 and -0.0104. |
| Both upper bounds are less than 0.05 | Yes. They are +0.0260 and +0.0404. The outcome is NO HARM. |

All 1,040 replies have HTTP status 200, and they report 0 cached prompt tokens. The rows are in the registered order.

These sums are for information only. The registration does not name them, and no rule uses them:

| Position | Prompt tokens | Generated tokens |
| --- | ---: | ---: |
| session-rank off | 4,931,640 | 183,118 |
| session-rank on | 7,134,808 | 233,584 |

## Limits

- **First reply only.** The test measured one reply to each stored request. It measured no later turn and no delivered task.
- **Stored sessions.** The requests come from one client and one model file, in sessions with the switch off. With the switch on, the later requests can be different.
- **Same run names.** 16 of the 24 run names also have a request in an earlier replay of the regions. So the requests are new, but not all sessions are new.
- **Other switches.** `Masking` and `CompiledPrompt` were on in both positions. `SessionScope`, `SessionRecall` and `PlanElement` were off.
  So the outcome does not cover `SessionRecall`, or the regions together with the other two switches.
- **The baseline.** The baseline is the held compiled prompt. Its [own harm replay](held-compiled-prompt-replay-results.md) has the outcome NO HARM, against the position without a packet.
  No test compared the regions with that position directly.
- **A new packet is not tested.** In 14 of the 187 eligible requests, the regions cause a new packet. The selection left out the 5 unused ones.
- **No comparison of the two forms.** This test did not send the earlier form of the regions. So it does not show that the new rule is the reason for the better outcome.
- **Time.** The test has no rule for time. In the [time replay](session-index-replay-results.md#time-result) of the earlier form, the regions made a request 2.724 seconds slower at the median of the pairs.
  The times of the rented machine are descriptive, and we do not compare them with times of the development server.

## Faults and deviations

- **Faults in the bookings:** none. Each booking ended with exit status 0, and no engine ran out of memory.
- **First start of the score.** It stopped before it read a record, because the builder's copy of the commit did not have the file `LICENSE`. With the complete files of the commit, both runs were complete.
- **Machine.** The amendment names the rented machine, as the registration asks. It changed no sample, seed, order, measure, rule, engine setting or cap.
- **Deviations from the registration:** none. The test ran one time. No registered script changed.
- **What the builder read.** Before the last pair, the builder looked only at counts and faults. The first start of the score was 15 minutes after the end of the last booking.
- **End of the rental.** The machine held no key or password of the project. After a check of the copied records, it was destroyed at 16:32 UTC on 2026-12-25.

## Private records

A private folder on the development server holds the manifest, the rows, the score, the proof result, the engine logs and the booking records.
The repository omits them, because they contain private request text.

A private list gives the SHA-256 of 128 files. The SHA-256 of the list is `d32a3f864b963c05fae11228793832530ff607bec282de541284ad46e0f0e43f`.
The list has these two files:

| File | SHA-256 |
| --- | --- |
| Rows | `57951522f588304ed647a0e762e83ce637571b3a3958bb9cf0191daf0d138e73` |
| Output of the score command | `7a1a02bc805f13517d74baca1a16dcf43933a527a3c5bc5a1352f902fabdfe1e` |

## Commands

Run these commands from a checkout of `0f9dd2c2495de886af2353e4a052dab03c3f3f22`, with Python 3.12. The [registration](session-index-repaired-replay.md#commands) defines the variables.

```sh
python3 scripts/research/masking_replay.py run --switch session-rank --manifest "$OUT/manifest.jsonl" --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/repaired_index_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
(cd "$OUT" && sha256sum --check --quiet private-records.sha256)
```

The score needs no engine and no graphics card.
