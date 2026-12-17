# Known differences between the bare engine and the endpoint

**This page has 8 known differences. None is repaired, 4 are tested with no effect, and 4 are open.**

The open differences are:

- the last newline of the returned thinking text;
- the extra model calls;
- the cut tool calls;
- the stops at the token limit, with the higher number of tokens.

The page uses two rounds of live runs: the [Level 1 check](level-1-check-results.md) and the [masking test](level-1-masking-check-results.md).
In both rounds, the endpoint delivered fewer runs than the bare engine. No difference on this page is an established cause of that.
[Issue #1143](https://github.com/inferstep/ATLAS/issues/1143). The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

## Terms

- The **endpoint** is the ATLAS server between the coding client and the model server. The **bare engine** is the model server alone.
- **Arm A** is the bare engine. **Arm B** is the endpoint with masking on. **Arm C** is the endpoint with masking off. Only the masking test has arm C.
- **Masking** shortens old tool results in a request before the endpoint sends it to the engine.
- A **run** is one task with one seed in one arm. A run is **delivered** when it ends correctly in its limits and its final check passes.
- A **limit reply** is a reply of the engine that stopped at the output limit of 4,096 tokens. The request can be with or without tools.
- A **cut tool call** is a tool call in a limit reply. The call can be incomplete. One limit reply can have more than one.
- A **title call** is the request of the client for a name of the session.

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
| Masked tool results | Level 1 check: 106 of 969 requests with tools. Masking test: 151 of 1,008 with masking on, and 0 of 1,001 with masking off. | Tested with no effect | A registered test. The outcome is [NOT SHOWN](level-1-masking-check-results.md#what-the-outcome-means): 37 of 72 runs delivered with masking on, and 37 of 72 with masking off. The test used 8 selected tasks. It does not prove that masking does no harm. | None is necessary now |
| Last newline of the returned thinking text | The thinking text is the only difference in 767 of 969 requests in the Level 1 check. In the masking test it is 764 of 1,008 with masking on, and 896 of 1,001 with masking off. | Open for delivery | The form is correct: the chat template of the model writes the newline again. A [test](https://github.com/inferstep/ATLAS/pull/1625) keeps this form. See the [count of the returned reasoning](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16). No test measured the effect on delivery. | A registered test of two endpoint arms with the same seeds. One arm removes the newline, and the other arm keeps it. |
| Handling of replies at the output limit | 24 limit replies are identical in an endpoint arm and the bare arm: 14 in the Level 1 check, and 5 for each endpoint arm of the masking test. In 23 of the 24 pairs, both runs had a next reply, and it ended in the same way in all 23. In the other pair, both runs ended at the limit reply. The delivery was the same for 23 of the 24 pairs. | Tested with no effect | The endpoint makes no repair call after a limit reply. A [count](#output-of-the-script), not a registered test. It covers only the identical replies: 24 of the 60 limit replies of the endpoint arms. | None is necessary now |
| Extra model calls | Level 1 check: 0. Masking test: 1 in one run with masking on, and 2 in one run with masking off. | Open | A [count](#output-of-the-script). The endpoint delivered neither of these 2 runs. The bare engine delivered both at the same tasks and seeds. [Two runs](#extra-model-calls) cannot show an effect. The calls do not explain the Level 1 check, because it has none. | A registered test with the form checks on and off, on tasks where the engine gives faulty replies |
| Title limit of 1,024 tokens | Level 1 check: 1 of 72 title calls ended at the limit. Masking test: 5 of 72 in each endpoint arm. | Tested with no effect | A [count](#output-of-the-script), not a registered test. In the masking test, the endpoint delivered 3 of the 5 runs, the same as the bare engine. In the Level 1 check, only the bare engine delivered the 1 run. One run cannot show a cause. The client does not send the title call in its requests with tools. | None is necessary now |
| ATLAS progress lines in the thinking text | The client sent back a progress line in 873 of 969 requests in the Level 1 check. In the masking test it was 915 of 1,008 with masking on, and 896 of 1,001 with masking off. The engine received a progress line in 0 requests. | Tested with no effect | A [count](#output-of-the-script), not a registered test. The endpoint removes its lines before the engine (Part 3, section 3.12), so the model does not see them. The removal also takes away the last newline, which has its own row. | None is necessary now |

In both rounds, the script found no other difference between a client request with tools and its first engine call.
An extra model call has two more changes: one added message, and a lower value of `max_completion_tokens`.

The script does not compare the requests without tools. A separate count shows two changes in each title call: the endpoint adds the limit of 1,024 tokens and the number of engine slot 0.
The 3 other requests without tools did not change.

## What differs in the runs, with no known cause

| Difference | Count | State | Evidence and its limit | Step that can settle it |
| --- | --- | --- | --- | --- |
| Cut tool calls | Level 1 check: 9 runs of the endpoint, and 2 runs of the bare engine. Masking test: 4 runs of the bare engine, 4 with masking on, and 3 with masking off. | Open | A [count](#output-of-the-script). The difference of the Level 1 check did not repeat in the masking test. The masking test has only 8 of the 24 tasks, so it does not show that the difference was chance. | The second Level 1 round on all 24 tasks with new seeds, which is the [next step of the masking test](level-1-masking-check-results.md#what-the-outcome-means) |
| Token limit stops and total tokens | Token limit stops in the Level 1 check: 7 for the bare engine, and 10 for the endpoint. In the masking test: 4 for the bare engine, 13 with masking on, and 11 with masking off. The endpoint arms used 6.0 %, 9.3 % and 7.4 % more tokens. | Open | A [count](#output-of-the-script) that was made after the results were known. No registration names it. In the masking test, all extra tokens are prompt tokens, from more calls and longer prompts. See the [count of the sources](run-limit-causes.md#the-masking-test). The cause is not known. | First, the second Level 1 round shows if the difference repeats. Then the test of the last newline can show if the newline is a cause. |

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

- In the masking test, the final check alone gives 45, 47 and 46 runs. So the stops can explain the gap of 5 delivered runs.
- In the Level 1 check, the final check alone gives 50 and 45 runs. So the stops do not explain the whole loss: 5 of the 6 runs stay.
- In the masking test, each endpoint arm had more stops than the bare engine on 4 of the 8 tasks, and fewer on 0.
- In the Level 1 check, the endpoint had more stops on 5 of the 24 tasks, and fewer on 3.

The token limit is a part of the test. These counts change no outcome.

## Extra model calls

The endpoint makes an extra model call when it repairs a faulty reply.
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

## Parts of the endpoint in the two rounds

| Part | Level 1 check | Masking test |
| --- | --- | --- |
| Form checks (`FormChecks`) | on | on |
| Masking (`Masking`) | on | on in arm B, off in arm C |
| Agent slot (`AgentSlot`) | on, with no effect on the requests with tools, because the endpoint had the setting for one slot | the same as in the Level 1 check |
| Loop checks, reasoning loop check, silent reply check and candidate step (`LoopChecks`, `ReasoningLoops`, `SilentChecks`, `Candidates`) | off | off |

The parts of the later phases were not built, for example the ledger, the compiled prompt and the completion note.
The [pipeline inventory](pipeline-inventory.md#the-table) lists each part with its state. Its table is newer than the two rounds.
This page describes only these two configurations. It makes no statement about ATLAS as a whole.

## The records and the command

| Round | Commit of the endpoint | SHA-256 of the record list |
| --- | --- | --- |
| Level 1 check | `129674e17fa5586328253e2d492fc9074db1fa02` | `33c2115037c9e7c1bf6bfab91bbd06937904e9c140e799b51ca3332ee27a14da` |
| Masking test | `129674e17fa5586328253e2d492fc9074db1fa02` | `3773d6eb1fc1d6c64eb4938e9bdc14a3e7b273aecfc85139afb29ee474557783` |

The records are private, because the development split is private. The check of both lists passed before the count.
`$LEVEL_1` and `$MASKING` are the record folders of the two rounds.

```sh
python3 scripts/research/endpoint_differences.py "$LEVEL_1/a" "$LEVEL_1/b"
python3 scripts/research/endpoint_differences.py "$MASKING/a" "$MASKING/b" "$MASKING/c"
```

The script does not count five facts of this page:

- the text of the replies before and after an extra model call, and the changed fields of that call;
- the other requests without tools: 2 in the Level 1 check, and 1 in arm C of the masking test;
- the changed fields of the requests without tools;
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
| Unchanged | 96 |
| Different only in the returned thinking text | 767 |
| With a changed tool result | 106 |
| With another difference | 0 |
| Without an engine call | 0 |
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
| Unchanged | 93 | 105 |
| Different only in the returned thinking text | 764 | 896 |
| With a changed tool result | 151 | 0 |
| With another difference | 0 | 0 |
| Without an engine call | 0 | 0 |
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

#### Delivery of the runs with an event that the endpoint causes

| Arm | Event | Runs | Delivered | Delivered by the bare arm at the same tasks and seeds |
| --- | --- | --- | --- | --- |
| B | extra engine call | 1 | 0 | 1 |
| B | title call at the limit | 5 | 3 | 3 |
| C | extra engine call | 1 | 0 | 1 |
| C | title call at the limit | 5 | 3 | 3 |
