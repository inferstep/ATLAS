# Results of the time and harm replay of the held compiled prompt

Date 2026-12-25. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184). Part 3, section 3.7, Part 5, section 5.4 and Part 8, section 8.2.
This report gives the results of the registered replays. [Registration](held-compiled-prompt-replay.md)
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Time outcome: PASS.** The median of the paired differences is −1.025 seconds, with the compiled prompt on minus off.
The registered rule needs zero or less.

**Harm outcome:** the harm replay has not started. By the registration, it starts after this PASS.

The time rule has no error range. So the PASS does not prove that the held form is faster.
The switch `CompiledPrompt` stays off. This page claims no gain, and it gives no information about delivered tasks.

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
