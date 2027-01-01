# Known differences between the bare engine and the endpoint

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**This page has 10 known differences. None is repaired, 6 are tested with no effect, and 4 are open.**

The open differences are:

- the last newline of the returned thinking text;
- the extra model calls;
- the engine slot number of the requests with tools;
- the stops at the token limit, with the higher number of tokens.

The page uses three rounds of live runs: the [Level 1 check](level-1-check-results.md), the [masking test](level-1-masking-check-results.md)
and the [second round](level-1-second-round-results.md) of the Level 1 check.
In the first two rounds, the endpoint delivered fewer runs than the bare engine. In the second round, it delivered 84 of 144 runs, and the bare engine delivered 81 of 144.
No difference on this page is an established cause of a lost run.
[Issue #1143](https://github.com/inferstep/ATLAS/issues/1143). The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

## Terms

- The **endpoint** is the ATLAS server between the coding client and the model server. The **bare engine** is the model server alone.
- **Arm A** is the bare engine. **Arm B** is the endpoint with masking on. **Arm C** is the endpoint with masking off. Only the masking test has arm C. The second round has arms A and B.
- **Masking** shortens old tool results in a request before the endpoint sends it to the engine.
- A **run** is one task with one seed in one arm. A run is **delivered** when it ends correctly in its limits and its final check passes.
- A **limit reply** is a reply of the engine that stopped at the output limit of 4,096 tokens. The request can be with or without tools.
- A **cut tool call** is a tool call in a limit reply. The call can be incomplete. One limit reply can have more than one.
- A **title call** is the request of the client for a name of the session.
- The **slot number** is the field `id_slot` of an engine request. It names the engine slot that does the request.

Each difference has one of three states:

| State | Meaning |
| --- | --- |
| Cause found and repaired | The records show the cause, and a merged change repairs it. |
| Tested with no effect | A registered test or a count on the records showed no effect. The row tells which of the two it is, and gives the limit of the evidence. |
| Open | The effect or the cause is not known. |

## What the endpoint changes

The request counts of this table compare each client request with its first engine call. They do not include the [extra model calls](#extra-model-calls).

| Difference | Count | State | Evidence and its limit | Step that can settle it |
| --- | --- | --- | --- | --- |
| Masked tool results | Level 1 check: 106 of 969 requests with tools. Masking test: 151 of 1,008 with masking on, and 0 of 1,001 with masking off. Second round: 221 of 1,877. | Tested with no effect | A registered test. The outcome is [NOT SHOWN](level-1-masking-check-results.md#what-the-outcome-means): 37 of 72 runs delivered with masking on, and 37 of 72 with masking off. The test used 8 selected tasks. It does not prove that masking does no harm. | None is necessary now |
| Last newline of the returned thinking text | The thinking text is the only difference in 767 of 969 requests in the Level 1 check. In the masking test it is 764 of 1,008 with masking on, and 896 of 1,001 with masking off. In the second round it is 1,466 of 1,877. | Open for delivery | The form is correct: the chat template of the model writes the newline again. A [test](https://github.com/inferstep/ATLAS/pull/1625) keeps this form. See the [count of the returned reasoning](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16). No test measured the effect on delivery. | A registered test of two endpoint arms with the same seeds. One arm removes the newline, and the other arm keeps it. |
| Handling of replies at the output limit | 24 limit replies are identical in an endpoint arm and the bare arm in the first two rounds: 14 in the Level 1 check, and 5 for each endpoint arm of the masking test. In 23 of the 24 pairs, both runs had a next reply, and it ended in the same way in all 23. In the other pair, both runs ended at the limit reply. The delivery was the same for 23 of the 24 pairs. In the second round, 36 limit replies are identical. In 32 of the 36 pairs, both runs had a next reply, and it ended in the same way in all 32. The delivery was the same for 34 of the 36 pairs. | Tested with no effect | The endpoint makes no repair call after a limit reply. A [count](#output-of-the-script), not a registered test. It covers only the identical replies: 60 of the 132 limit replies of the endpoint arms. | None is necessary now |
| Extra model calls | Level 1 check: 0. Masking test: 1 in one run with masking on, and 2 in one run with masking off. Second round: 0. | Open | A [count](#output-of-the-script). The endpoint delivered neither of these 2 runs. The bare engine delivered both at the same tasks and seeds. [Two runs](#extra-model-calls) cannot show an effect. The calls do not explain the Level 1 check, because it has none. The second round also has none. | A registered test with the form checks on and off, on tasks where the engine gives faulty replies |
| Title limit of 1,024 tokens | Level 1 check: 1 of 72 title calls ended at the limit. Masking test: 5 of 72 in each endpoint arm. Second round: 6 of 144. | Tested with no effect | A [count](#output-of-the-script), not a registered test. In the masking test, the endpoint delivered 3 of the 5 runs, the same as the bare engine. In the second round, the endpoint delivered 5 of the 6 runs, the same as the bare engine. In the Level 1 check, only the bare engine delivered the 1 run. One run cannot show a cause. The client does not send the title call in its requests with tools. | None is necessary now |
| ATLAS progress lines in the thinking text | The client sent back a progress line in 873 of 969 requests in the Level 1 check. In the masking test it was 915 of 1,008 with masking on, and 896 of 1,001 with masking off. In the second round it was 1,687 of 1,877. In all three rounds, the engine received a progress line in 0 requests. | Tested with no effect | A [count](#output-of-the-script), not a registered test. The endpoint removes its lines before the engine (Part 3, section 3.12), so the model does not see them. The removal also takes away the last newline, which has its own row. | None is necessary now |
| Slot number of the title calls | The endpoint adds a slot number to each title call: slot 0 to 72 of 72 in the Level 1 check, slot 0 to 72 of 72 in each endpoint arm of the masking test, and slot 1 to 144 of 144 in the second round. The title replies that ended before the limit are identical to the reply of the bare engine at the same task and seed: 71 of 71 in the Level 1 check, 67 of 67 in each endpoint arm of the masking test, and 138 of 138 in the second round. | Tested with no effect | A [count](#output-of-the-script), not a registered test. Identical means the same thinking text, answer text and tool calls. The count does not cover the time or the prompt cache. The replies at the limit have their own row, the title limit of 1,024 tokens. | None is necessary now |
| Slot number of the requests with tools | The endpoint added a slot number to 0 of the requests with tools in the first two rounds. In the second round, it added slot 0 to 1,877 of 1,877 requests with tools. | Open for delivery | A [count](#output-of-the-script). The [agent slot choice](agent-slot-choice.md) measured the prompt cache and the time. No test measured the effect of this change alone on delivery. | A registered test with the switch `AgentSlot` on and off |

In all three rounds, the script found no other difference between a client request with tools and its first engine call.
In the second round, the endpoint also added the slot number to each request with tools. The script counts it on its own line, and it ignores the slot number in the other lines.
An extra model call has two more changes: one added message, and a lower value of `max_completion_tokens`.

The script does not compare the requests without tools. A separate count shows two changes in each title call: the endpoint adds the limit of 1,024 tokens and a slot number.
The slot number is 0 in the first two rounds and 1 in the second round. See the rows [title limit of 1,024 tokens](#what-the-endpoint-changes) and [slot number of the title calls](#what-the-endpoint-changes).
The 3 other requests without tools did not change. The second round has no other request without tools.

## What differs in the runs, with no known cause

| Difference | Count | State | Evidence and its limit | Step that can settle it |
| --- | --- | --- | --- | --- |
| Cut tool calls | Level 1 check: 9 runs of the endpoint, and 2 runs of the bare engine. Masking test: 4 runs of the bare engine, 4 with masking on, and 3 with masking off. Second round: 13 runs of the bare engine, and 10 runs of the endpoint. The endpoint had more such runs on 3 of the 24 tasks, and fewer on 3. | Tested with no effect | A [count](#output-of-the-script), not a registered test. By the [rule for the second round](#the-rule-for-the-second-round), the difference of the Level 1 check did not repeat: the endpoint had fewer such runs, and as many tasks with more such runs as tasks with fewer. This does not prove that the two arms are equal. | None is necessary now |
| Token limit stops and total tokens | Token limit stops in the Level 1 check: 7 for the bare engine, and 10 for the endpoint. In the masking test: 4 for the bare engine, 13 with masking on, and 11 with masking off. The endpoint arms used 6.0 %, 9.3 % and 7.4 % more tokens. In the second round: 15 for the bare engine, and 24 for the endpoint. The endpoint had more stops on 7 of the 24 tasks, and fewer on 1. It used 1.9 % more tokens. | Open | A [count](#output-of-the-script) that was made after the results of the first two rounds were known. No registration names it. In the masking test, all extra tokens are prompt tokens, from more calls and longer prompts. See the [count of the sources](run-limit-causes.md#the-masking-test). By the [rule for the second round](#the-rule-for-the-second-round), the difference repeats. The cause is not known. | The registered test of the last newline can show if the newline is a cause. |

### The rule for the second round

This rule gives the state of the two rows of this table. It looks at the runs with a cut tool call, and at the runs with a token limit stop, in the second round:

- The endpoint has more such runs than the bare engine, and the tasks with more such runs are more than the tasks with fewer: the difference repeats. The state stays Open.
- Neither of the two is true: the difference does not repeat. The state is Tested with no effect, by a count. This does not prove that the two arms are equal.
- Only one of the two is true: the state stays Open, and the row gives both facts.

| Event in the second round | Runs of the bare engine | Runs of the endpoint | Tasks with more runs | Tasks with fewer runs | Result of the rule |
| --- | ---: | ---: | ---: | ---: | --- |
| Cut tool call | 13 | 10 | 3 | 3 | Neither is true |
| Token limit stop | 15 | 24 | 7 | 1 | Both are true |

These counts are descriptions. They change no outcome of a round.

## The joint effect of all differences except masking

Arm C has masking off, so it shows all other differences together.

- The endpoint with masking off delivered 37 of 72 runs. The bare engine delivered 42 of 72 runs.
- The [registered p-value](level-1-masking-check-results.md#output-of-the-registered-calculation) is 3/16 (0.1875) for the endpoint with masking on against the bare engine. The limit is 0.10.
- The [comparison command](level-1-masking-check-results.md#output-of-the-comparison-command) gives the same value, 3/16, for masking off. That value is description only.

This is no proof of a loss, and no proof of equality. The result applies only to the 8 selected tasks.

In arm C, the thinking text is the only part that changed between a client request and its first engine call.
The two extra model calls of arm C also have one added message and a changed `max_completion_tokens`. Both are in one run.

## The stops at the token limit

A run that stops at its token limit counts as not delivered, also when its files pass the final check.

| Round and arm | Delivered | Token limit stops | Stops that pass the final check | Runs that pass the final check |
| --- | ---: | ---: | ---: | ---: |
| Level 1 check, bare engine | 44 | 7 | 6 | 50 |
| Level 1 check, endpoint | 38 | 10 | 7 | 45 |
| Masking test, bare engine | 42 | 4 | 3 | 45 |
| Masking test, masking on | 37 | 13 | 10 | 47 |
| Masking test, masking off | 37 | 11 | 9 | 46 |
| Second round, bare engine | 81 | 15 | 10 | 92 |
| Second round, endpoint | 84 | 24 | 14 | 99 |

- In the masking test, the final check alone gives 45, 47 and 46 runs. So the stops can explain the gap of 5 delivered runs.
- In the Level 1 check, the final check alone gives 50 and 45 runs. So the stops do not explain the whole loss: 5 of the 6 runs stay.
- In the masking test, each endpoint arm had more stops than the bare engine on 4 of the 8 tasks, and fewer on 0.
- In the Level 1 check, the endpoint had more stops on 5 of the 24 tasks, and fewer on 3.
- In the second round, the final check alone gives 92 and 99 runs. The endpoint delivered 3 runs more than the bare engine, and it had 9 stops more.
- In the second round, the endpoint had more stops on 7 of the 24 tasks, and fewer on 1.

The token limit is a part of the test. These counts change no outcome.

## Extra model calls

The endpoint makes an extra model call when it repairs a faulty reply. The Level 1 check and the second round have no extra model call.
Each of the 3 extra calls differs from the first engine call of its request in two fields only:

- `messages` has one more message at its end, with the role `user`.
- `max_completion_tokens` is lower: 3,639 with masking on, and 3,644 and 3,254 with masking off. The first calls have 4,096.

- **Masking on, 1 extra call.** The first reply had thinking text only, with no answer and no tool call. The extra call gave an answer. The run later stopped at its token limit, and its final check failed.
- **Masking off, 2 extra calls.** The history had filled the context, and 452 tokens were left for the first reply. The two extra calls had 390 tokens each and failed in the same way. The run ended with no delivery.

## Corrected counts

These numbers replace earlier private counts:

- Each arm of the Level 1 check has 72 title calls, one for each run. The endpoint arm also has 2 other requests without tools, and they are not title calls.
- The masking test has extra model calls: 1 with masking on, and 2 with masking off.
- In the Level 1 check, 13 of the 14 identical limit replies have a next reply in both runs, and all 13 end in the same way. The earlier count was 14, because it counted two absent replies as an equal ending.

The log of the endpoint in the masking test has 152 lines with a changed request. The records have 151 changed requests.
The reason is the extra model call: the endpoint masked that request again for the second call, and wrote a second line.

## Parts of the endpoint in the three rounds

| Part | Level 1 check | Masking test | Second round |
| --- | --- | --- | --- |
| Form checks (`FormChecks`) | on | on | on |
| Masking (`Masking`) | on | on in arm B, off in arm C | on |
| Agent slot (`AgentSlot`) | on, with no effect on the requests with tools, because the endpoint had the setting for one slot | the same as in the Level 1 check | on, with the setting for two slots: each request with tools names slot 0, and each title call names slot 1 |
| Loop checks, reasoning loop check, silent reply check and candidate step (`LoopChecks`, `ReasoningLoops`, `SilentChecks`, `Candidates`) | off | off | off |

The parts of the later phases were not built, for example the ledger, the compiled prompt and the completion note.
The [pipeline inventory](pipeline-inventory.md#the-table) lists each part with its state. Its table is newer than the first two rounds.
The agent slot had an effect on the requests with tools in the second round only.
This page describes only these three configurations. It makes no statement about ATLAS as a whole.

## The records and the command

| Round | Commit of the endpoint | SHA-256 of the record list |
| --- | --- | --- |
| Level 1 check | `129674e17fa5586328253e2d492fc9074db1fa02` | `33c2115037c9e7c1bf6bfab91bbd06937904e9c140e799b51ca3332ee27a14da` |
| Masking test | `129674e17fa5586328253e2d492fc9074db1fa02` | `3773d6eb1fc1d6c64eb4938e9bdc14a3e7b273aecfc85139afb29ee474557783` |
| Second round | `1db62c47f503fa6c0e9ccf269f3c144f95c42aff` | `804b1c9d9349624aba9b8f38a87a897b6e3d1024ea50dd910ac6585260990614` |

The records are private, because the development split is private. The check of all three lists passed before the count.
`$LEVEL_1`, `$MASKING` and `$SECOND_ROUND` are the record folders of the three rounds.

```sh
python3 scripts/research/endpoint_differences.py "$LEVEL_1/a" "$LEVEL_1/b"
python3 scripts/research/endpoint_differences.py "$MASKING/a" "$MASKING/b" "$MASKING/c"
python3 scripts/research/endpoint_differences.py "$SECOND_ROUND/a" "$SECOND_ROUND/b"
```

The script does not count six facts of this page:

- the text of the replies before and after an extra model call, and the changed fields of that call;
- the other requests without tools: 2 in the Level 1 check, 1 in arm C of the masking test, and 0 in the second round;
- the changed fields of the requests without tools;
- the slot number of the requests with tools in the second round, which is 0 in each request;
- the title calls in the requests with tools (0 in each arm);
- the lines of the endpoint log.

Separate counts on the same records gave them.

## Output of the script

### Level 1 check

#### Counts for each arm

| Count | Arm A | Arm B |
| --- | --- | --- |
| Runs | 72 | 72 |
| Delivered runs | 44 | 38 |
| Runs that pass the final check | 50 | 45 |
| Client requests with tools | 921 | 969 |
| Engine calls for these requests | 921 | 969 |
| Limit replies | 25 | 40 |
| Runs with a limit reply | 16 | 24 |
| Cut tool calls | 2 | 10 |
| Runs with a cut tool call | 2 | 9 |
| Title calls | 72 | 72 |
| Title calls at the limit | 0 | 1 |
| Generated title tokens | 34,424 | 34,072 |
| Token limit stops | 7 | 10 |
| Token limit stops that pass the final check | 6 | 7 |
| Model calls | 993 | 1,043 |
| Total tokens | 9,523,996 | 10,095,694 |

#### Client requests with tools, against the first engine call for each request

| Count | Arm B |
| --- | --- |
| Unchanged apart from the engine slot number | 96 |
| Different only in the returned thinking text | 767 |
| With a changed tool result | 106 |
| With another difference | 0 |
| Without an engine call | 0 |
| With an engine slot number that the client did not send | 0 |
| Sent by the client with a progress line | 873 |
| Received by the engine with a progress line | 0 |

#### Tasks by the number of runs with an event, against the bare arm

| Arm | Event | Tasks with more runs | Tasks with fewer runs | Tasks with equally many runs |
| --- | --- | --- | --- | --- |
| B | limit reply | 8 | 2 | 14 |
| B | cut tool call | 7 | 1 | 16 |
| B | token limit stop | 5 | 3 | 16 |

#### Limit replies that are identical in the bare arm at the same task and seed

| Arm | Identical replies | Both runs have a next reply | Next reply ends in the same way | Both runs have the same delivery |
| --- | --- | --- | --- | --- |
| B | 14 | 13 | 13 | 13 |

#### Title replies, against the bare arm at the same task and seed

| Arm | Title replies | Title calls with slot 0 | Title calls with slot 1 | Replies that ended before the limit | Identical replies among these |
| --- | --- | --- | --- | --- | --- |
| B | 72 | 72 | 0 | 71 | 71 |

#### Delivery of the runs with an event that the endpoint causes

| Arm | Event | Runs | Delivered | Delivered by the bare arm at the same tasks and seeds |
| --- | --- | --- | --- | --- |
| B | extra engine call | 0 | 0 | 0 |
| B | title call at the limit | 1 | 0 | 1 |

### Masking test

#### Counts for each arm

| Count | Arm A | Arm B | Arm C |
| --- | --- | --- | --- |
| Runs | 72 | 72 | 72 |
| Delivered runs | 42 | 37 | 37 |
| Runs that pass the final check | 45 | 47 | 46 |
| Client requests with tools | 949 | 1,008 | 1,001 |
| Engine calls for these requests | 949 | 1,009 | 1,003 |
| Limit replies | 10 | 9 | 11 |
| Runs with a limit reply | 9 | 8 | 9 |
| Cut tool calls | 4 | 4 | 3 |
| Runs with a cut tool call | 4 | 4 | 3 |
| Title calls | 72 | 72 | 72 |
| Title calls at the limit | 0 | 5 | 5 |
| Generated title tokens | 40,912 | 38,569 | 38,569 |
| Token limit stops | 4 | 13 | 11 |
| Token limit stops that pass the final check | 3 | 10 | 9 |
| Model calls | 1,021 | 1,081 | 1,076 |
| Total tokens | 9,822,049 | 10,736,966 | 10,553,791 |

#### Client requests with tools, against the first engine call for each request

| Count | Arm B | Arm C |
| --- | --- | --- |
| Unchanged apart from the engine slot number | 93 | 105 |
| Different only in the returned thinking text | 764 | 896 |
| With a changed tool result | 151 | 0 |
| With another difference | 0 | 0 |
| Without an engine call | 0 | 0 |
| With an engine slot number that the client did not send | 0 | 0 |
| Sent by the client with a progress line | 915 | 896 |
| Received by the engine with a progress line | 0 | 0 |

#### Tasks by the number of runs with an event, against the bare arm

| Arm | Event | Tasks with more runs | Tasks with fewer runs | Tasks with equally many runs |
| --- | --- | --- | --- | --- |
| B | limit reply | 2 | 4 | 2 |
| B | cut tool call | 2 | 2 | 4 |
| B | token limit stop | 4 | 0 | 4 |
| C | limit reply | 2 | 4 | 2 |
| C | cut tool call | 1 | 2 | 5 |
| C | token limit stop | 4 | 0 | 4 |

#### Limit replies that are identical in the bare arm at the same task and seed

| Arm | Identical replies | Both runs have a next reply | Next reply ends in the same way | Both runs have the same delivery |
| --- | --- | --- | --- | --- |
| B | 5 | 5 | 5 | 5 |
| C | 5 | 5 | 5 | 5 |

#### Title replies, against the bare arm at the same task and seed

| Arm | Title replies | Title calls with slot 0 | Title calls with slot 1 | Replies that ended before the limit | Identical replies among these |
| --- | --- | --- | --- | --- | --- |
| B | 72 | 72 | 0 | 67 | 67 |
| C | 72 | 72 | 0 | 67 | 67 |

#### Delivery of the runs with an event that the endpoint causes

| Arm | Event | Runs | Delivered | Delivered by the bare arm at the same tasks and seeds |
| --- | --- | --- | --- | --- |
| B | extra engine call | 1 | 0 | 1 |
| B | title call at the limit | 5 | 3 | 3 |
| C | extra engine call | 1 | 0 | 1 |
| C | title call at the limit | 5 | 3 | 3 |

### Second round

#### Counts for each arm

| Count | Arm A | Arm B |
| --- | --- | --- |
| Runs | 144 | 144 |
| Delivered runs | 81 | 84 |
| Runs that pass the final check | 92 | 99 |
| Client requests with tools | 1,865 | 1,877 |
| Engine calls for these requests | 1,865 | 1,877 |
| Limit replies | 73 | 72 |
| Runs with a limit reply | 48 | 41 |
| Cut tool calls | 13 | 10 |
| Runs with a cut tool call | 13 | 10 |
| Title calls | 144 | 144 |
| Title calls at the limit | 0 | 6 |
| Generated title tokens | 69,590 | 68,912 |
| Token limit stops | 15 | 24 |
| Token limit stops that pass the final check | 10 | 14 |
| Model calls | 2,009 | 2,021 |
| Total tokens | 19,521,536 | 19,886,625 |

#### Client requests with tools, against the first engine call for each request

| Count | Arm B |
| --- | --- |
| Unchanged apart from the engine slot number | 190 |
| Different only in the returned thinking text | 1,466 |
| With a changed tool result | 221 |
| With another difference | 0 |
| Without an engine call | 0 |
| With an engine slot number that the client did not send | 1,877 |
| Sent by the client with a progress line | 1,687 |
| Received by the engine with a progress line | 0 |

#### Tasks by the number of runs with an event, against the bare arm

| Arm | Event | Tasks with more runs | Tasks with fewer runs | Tasks with equally many runs |
| --- | --- | --- | --- | --- |
| B | limit reply | 3 | 7 | 14 |
| B | cut tool call | 3 | 3 | 18 |
| B | token limit stop | 7 | 1 | 16 |

#### Limit replies that are identical in the bare arm at the same task and seed

| Arm | Identical replies | Both runs have a next reply | Next reply ends in the same way | Both runs have the same delivery |
| --- | --- | --- | --- | --- |
| B | 36 | 32 | 32 | 34 |

#### Title replies, against the bare arm at the same task and seed

| Arm | Title replies | Title calls with slot 0 | Title calls with slot 1 | Replies that ended before the limit | Identical replies among these |
| --- | --- | --- | --- | --- | --- |
| B | 144 | 0 | 144 | 138 | 138 |

#### Delivery of the runs with an event that the endpoint causes

| Arm | Event | Runs | Delivered | Delivered by the bare arm at the same tasks and seeds |
| --- | --- | --- | --- | --- |
| B | extra engine call | 0 | 0 | 0 |
| B | title call at the limit | 6 | 5 | 5 |
