# Result of the reasoning budget replay

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

This page gives the result of the [registration of the reasoning budget replay](reasoning-budget-replay.md).
The registration has each definition, the rule and the two code blocks. This page changes no rule.

**The question.** With an output limit of 12,288 tokens, does a reasoning budget make more replies end with a usable tool call, for fewer generated tokens?

## The result

**Not needed.** Arm 0 has only 2 replies that are not of the class tool call, and the rule needs at least 3. So arm 1 did not run.

The output of the calculation block, with no change:

```text
arm 0: 32 runs, 32 replies without the class error, 30 of the class tool call
arm 1: 0 runs; valid pairs: 0
result: Not needed
```

- **U0 is 2.** All 32 replies of arm 0 have no error. 30 have the class tool call and 2 have the class not ended.
- **Why arm 1 cannot give Good.** If the budget changed both replies into tool calls, E1 would be at most E0 + 2. The row Good needs E0 + 3.
- **The effect.** The goal of the replay is reached, with no new work item. The budget of 8,192 is not tested further at the output limit 12,288.
  The live round of step 4 of the registration does not start.

**A replay measures no delivered task.** The driver sends one reply for each request. It runs no tool and grades nothing.
So a reply of the class tool call is a usable tool call, not a correct step of the task.

## The run

- **The registration** was committed on 2026-12-19 at 09:06:49 UTC. It has no amendment.
- **The first read of the outcomes** was at 10:22:50 UTC, for the table of step 1. The count of step 1 reads no outcome.
- **The engine check** sent its first request at 10:17:37 UTC.
- **The first replay request** of arm 0 was sent at 13:56:36 UTC. The last reply of arm 0 ended at 15:43:01 UTC.
- **Errors:** none. Each of the 32 runs was sent one time. No run was sent again, and no booking end stopped a run.

| Phase | Booking | Start and end (UTC) | Booking time | GPU seconds of the requests | Cap |
| --- | --- | --- | --- | --- | --- |
| First booking: the count and the engine check | `gpu-QK24TT` | 10:16:57 to 10:20:57 | 240 s | 198.5 (the engine check) | 1,800 s |
| Arm 0 | `gpu-RTFB5Q` | 13:55:53 to 15:43:03 | 6,430 s | 6,344.3 (277 requests); 4,124.2 of them for the 32 cut requests | 12,600 s |
| Arm 1 | none | | 0 s | 0 | 12,600 s |

Together, the two bookings are 6,670 seconds (1.85 GPU hours). The caps of the three phases are 7.5 GPU hours together.

## The engine check (step 2)

**The check passed.** The budget of 1,024 ended the reasoning of each of the three replies.

| Run | Status | Finish reason | Error | Reasoning tokens (`/tokenize`) | Limit | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| `d02-A-s20` | 200 | `tool_calls` | none | 1,018 | 1,088 | 65.9 |
| `d10-A-s20` | 200 | `tool_calls` | none | 1,023 | 1,088 | 32.6 |
| `d14-A-s20` | 200 | `tool_calls` | none | 1,023 | 1,088 | 23.4 |

- No reply had a silence of 1,200 seconds, and each reply ended in less than 30 minutes.
- After the three runs, `/health` answered with the status 200.
- The first earlier request of `d02-A-s20` was sent again after an erase of the two slots. Its stored reply came again.
- All 8 earlier requests of the three runs came again.

## The count (step 1)

The reasoning tokens of each work engine call of the two stored sets. The stored output limit was 4,096 tokens.

| Group | Calls | Median | 90th percentile | Largest | Over 4,096 | Over 8,192 | Cut inside the reasoning | Reasoning share of generated tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All | 1,775 | 86 | 1,260 | 4,096 | 0 | 0 | 37 | 79.9 % |
| First tasks | 969 | 83 | 1,439 | 4,096 | 0 | 0 | 30 | 80.1 % |
| New tasks | 806 | 90 | 972 | 4,096 | 0 | 0 | 7 | 79.7 % |
| Short | 116 | 313.5 | 4,096 | 4,096 | 0 | 0 | 14 | 82.7 % |
| Medium | 443 | 96 | 1,328 | 4,096 | 0 | 0 | 5 | 79.7 % |
| Long | 1,216 | 80 | 936 | 4,096 | 0 | 0 | 18 | 79.2 % |
| Delivered | 652 | 79 | 1,407 | 4,096 | 0 | 0 | 12 | 80.0 % |
| Not delivered | 1,123 | 88 | 1,163 | 4,096 | 0 | 0 | 25 | 79.9 % |

- Most work engine calls have a short reasoning: the median is 86 tokens. A small number of calls have a very long reasoning.
- No call has more than 4,096 reasoning tokens, because the stored output limit was 4,096.
- On the short tasks, 14 of 116 calls were cut inside the reasoning. So the 90th percentile is the stored limit.
- The calls of delivered runs and of runs that were not delivered have almost the same reasoning length. This is an observation only.
  It does not show that the reasoning length causes or does not cause the outcome.

## Arm 0 (the replay)

Arm 1 did not run, so each table has arm 0 only. All 32 runs are in the tables, because there are no pairs.

| Group | Runs | E | G | Tokens for each tool call reply | Tool call | Bad tool call | Text | Empty | Not ended | Error | GPU s | GPU s for each 1,000 tokens | Tool call replies for each GPU hour |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All | 32 | 30 | 182,250 | 6,075 | 30 | 0 | 0 | 0 | 2 | 0 | 4,124.2 | 22.63 | 26.2 |
| First tasks | 24 | 22 | 134,700 | 6,123 | 22 | 0 | 0 | 0 | 2 | 0 | 3,056.2 | 22.69 | 25.9 |
| New tasks | 8 | 8 | 47,550 | 5,944 | 8 | 0 | 0 | 0 | 0 | 0 | 1,068.0 | 22.46 | 27.0 |
| Short | 10 | 9 | 56,505 | 6,278 | 9 | 0 | 0 | 0 | 1 | 0 | 1,292.9 | 22.88 | 25.1 |
| Medium | 6 | 5 | 37,814 | 7,563 | 5 | 0 | 0 | 0 | 1 | 0 | 848.4 | 22.44 | 21.2 |
| Long | 16 | 16 | 87,931 | 5,496 | 16 | 0 | 0 | 0 | 0 | 0 | 1,982.9 | 22.55 | 29.0 |

- E is the number of replies of the class tool call. G is the sum of the completion tokens of the cut replies.
- The "tokens for each tool call reply" column divides G by E, so the tokens of the replies that did not end are in it.
- The 30 replies that ended have 2,791 to 9,433 generated tokens. The median is 4,906. Two of them have more than 8,192 tokens.
- The 2 replies of the class not ended are `d02-B-s20` (short) and `d19-B-s22` (medium). Both reached 12,288 tokens inside the reasoning, with no text and no tool call.
- The GPU seconds for each 1,000 tokens are 22.44 to 22.88 in all groups. There is no second arm, so there is no comparison of the two arms.

## The replay check

- **Earlier replies:** 245 of 245 came again.
- **Stored cut replies:** 31 of 32 came again. In these 31 runs, the stored reply of 4,096 tokens is the start of the new reply.
- **The first three cut requests of arm 0:** the stored reply of `d02-B-s20` came again, that of `d04-B-s20` did not, and that of `d10-B-s20` came again.
  They did not all differ, so the driver did not stop. There was no stopped start.
- **The reply that did not come again:** `d04-B-s20` is a new sample. It ended with a tool call after 2,791 tokens.
- **Valid pairs:** 0, because arm 1 did not run.

## Gains

None was measured. Arm 1 did not run, so the replay has no reply with the budget.

## Regressions

None was measured, for the same reason.

## Uncertainty

- **One reply for each request.** With other seeds, the number of replies that do not end can be different. U0 is 2, and the limit of the rule is 3.
- **The rule decides before arm 1.** The two replies that did not end were cut inside the reasoning. A budget can end such a reasoning.
  But even a gain on both replies is less than the gain of 3 that the row Good needs.
- **Other input gives other shares.** In the [replay of 2026-12-17](run-limit-causes.md#result-of-the-replay), more replies were still cut at 12,288 tokens.
  That replay used the cut requests of the output limit exercises. This replay uses the cut requests of the endpoint runs of the Level 1 check and of the count on the 12 new tasks.
- **One output limit.** The result is for the output limit 12,288 only. The [third round of the output limit test](output-limit-test-third-round.md) runs with live tasks.
  This replay does not tell which limit is best for delivered tasks.
- **No delivered task.** A usable tool call can still be a wrong step. Only a live round measures delivered tasks.

## The second count

The program `second_count.py` counted arm 0 again. It uses no code of the driver, of the class block, of the calculation block or of the repository.
It reads the input list, the records of arm 0 and the stored cut requests (for the tool names). It reads the streamed replies with its own code.

It gives the same numbers as the driver: 30 replies of the class tool call and 2 of the class not ended; for each group the same E, G and GPU seconds; U0 = 2; and the row Not needed.

## The files

The six private files of the registration have the same SHA-256 after the run. The folders of the two stored sets passed `sha256sum --check` of their manifests after the run.

| Private file | SHA-256 |
| --- | --- |
| Records of arm 0 `arm0.jsonl`, with each raw reply | `3a01bc081289a1fb7737341098637ac4dcfc45d71f2a42c2eb57c8c3e547aa93` |
| Records of the engine check `check.jsonl` | `cbdd9ec21e3ad5cb43db56de6405f24d4a9a99cea0ae0fdd25a0bf9d25aa1bfa` |
| Records of the count `count.jsonl` | `3cbdaaa0a2716e1419202adedd432f4d5567b78b71bf8d1705244bde856f72f1` |
| Class file `classes.jsonl` | `54ce15883a61f1c7d39a272a9fb45fa57de49550deb3d5a0b2c045c1ce092373` |
| Output of the calculation block | `3d80dbf9c0ec9b1f3419cb7e8b60b15f3a510957aa4325973dc31efe01301313` |
| Output of `python3 budget.py result` (the tables of this page) | `3ce84c8c0bf1ee0baf76c9cbc31bd00ff237070acca34522631c9d3d680436f7` |
| Second count `second_count.py` | `62a7ead04c71c09dd1c806a195023f88d4abd7b4692dc72fd09e40d257e4090c` |
| Output of the second count | `a03be28b61789df70a2ec88d451e40b01e4bd773e0208c12b9c44d9766e714dc` |
