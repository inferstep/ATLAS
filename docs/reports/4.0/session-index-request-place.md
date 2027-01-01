# The long replies and the place of the current request

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-24. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, section 3b.4, and Part 8, section 8.2.

The [session index](session-index.md) puts old parts of a session, the **regions**, into the packet of a long request.
The [packet](compiled-prompt.md) is one message that replaces the older messages.
The [harm replay](session-index-replay-results.md) of the regions had the outcome HARM.
A [second replay](session-index-region-text-results.md) named the text of the regions as a cause of long replies.

This page counts where these long replies are. The count gives the reason for one rule of the endpoint:
**the packet has regions only while the current request of the user follows the packet.**

**This count is descriptive.** It was made after the results of both replays were known, and no registration names it.
It does not change the outcome of a replay, and it does not prove a cause.

## The rule of the count

- **The records** are the stored replies of the two replays, in the positions "regions off" and "regions on". The count makes no new model call.
  It leaves out the neutral text of the second replay. Each request is in one replay only.
- **A long reply** has 2,000 or more generated tokens. The number comes from the usage that the engine reports.
- **The place** comes from the stored request with the regions on:
  - **In the packet:** the section with the current request comes after the regions, in the same message.
  - **After the packet:** the packet does not have that section. The current request is one of the newest messages, which follow the packet in full.
- **The difference** of one request is its share of long replies with the regions on, minus its share with the regions off.
  The estimate is the mean of these differences.
- **The bounds** are the 5th and the 95th percentile of a bootstrap. It draws complete runs, 10,000 times, with the seed 831.

## The result

| Place of the current request | Replay | Long replies, regions off | Long replies, regions on |
| --- | --- | ---: | ---: |
| In the packet | first | 7 of 436 | 39 of 436 |
| In the packet | second | 6 of 218 | 23 of 218 |
| After the packet | first | 5 of 164 | 6 of 164 |
| After the packet | second | 0 of 82 | 1 of 82 |

Both replays together:

| Place of the current request | Estimate | Lower bound | Upper bound | Requests | Runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| In the packet | +0.0757 | +0.0526 | +0.1005 | 218 | 61 |
| After the packet | +0.0091 | -0.0037 | +0.0235 | 82 | 22 |

## What is known

- **Observation.** Almost all added long replies are in requests with the current request in the packet. Both replays show this, on different requests.
- **Hypothesis.** Old regions beside a request that the model already works on make it check finished work again.
- **Not established.** Three things change together in these records: the place of the request, the progress of the task and the content of the regions.
  The count cannot separate them.

## The rule of the endpoint

With `SessionRank` on, the endpoint adds regions only while the newest message that the user typed follows the packet.
In each other case, the engine gets the same request as with `SessionRank` off, byte for byte. The [session recall](session-recall.md) follows the same rule.

The count supports this rule, but it is not a test of it. A registered [harm test of the rule](session-index-repaired-replay-results.md) used requests of no earlier replay.
Its outcome is NO HARM. No test shows a gain of the rule, and `SessionRank` stays off.

## Limits

- **Earlier packet.** The stored requests have the form of the packet from before the held packet ([#1892](https://github.com/inferstep/ATLAS/pull/1892)).
  Now the endpoint makes the packet again only after some steps, so the share of requests in each place can be different.
- **Few requests after the packet.** That group has 82 requests of 22 runs. Its upper bound does not exclude a small harm.
- **Same runs.** Some runs have requests in both replays. The bootstrap draws such a run as one unit.
- **First reply only.** Each replay measured one reply to a stored request. It measured no delivered task.
- **One client and one model file**, as in the two replays.

## Private records

The records and the script are private, because the records contain private request text. The script prints only numbers.
A second run of the script on 2026-12-24 gave the same numbers.

| File | Private folder | SHA-256 |
| --- | --- | --- |
| Script of the count | none | `2b2d357fcb6219e7cc688ed5dcd566ed4a2a8ef0bf27b564a94e945951b1b29b` |
| Requests of the selection | `gf1453-session-index-replay` | `3aab9224bd28f049e5b322855f6b807314d6d7077c7483b0ad0b816fc6c75b2d` |
| Replies of the first replay | `gf1453-session-index-replay` | `148a2da6fd5eb0e87e266d5e21bd8615a1683499d75a5b2f4ac132c931332c2c` |
| Replies of the second replay | `gf1515-region-text` | `9f7f8d8450c46afa5092b2bf6d4322021ce43c30cc346faf080d36c748047c4f` |
