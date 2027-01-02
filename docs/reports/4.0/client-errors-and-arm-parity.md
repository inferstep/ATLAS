# Client errors and the parity of the two arms

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.
The counts of the second calibration are [class 2, internal confirmation study](../README.md#evaluation-classes). They are not a comparison result and not a result of a confirmation study.

This page uses stored records and the code only. No run is new, and no switch, default or harness rule changed.
It explains the errors of the coding client and compares the two arms part by part. It also gives the text for the registration of the proof run ([issue #1207](https://github.com/inferstep/ATLAS/issues/1207)).
The baseline is the configuration that [Gate G3](gate-g3.md#line-3-the-release-configuration-is-frozen) froze at the commit `7b14148c`.

## Short answer

1. **The client errors have three sources: the client, the output limit of 4,096 tokens, and the old harness rule for a too long request.** No stored error comes from a broken engine or a missing token count.
   The bare arm had 27 errors in five rounds, and Level 1 had 10. All 10 are from the two rounds without the return of cut reasoning.
2. **A part of this is probably a real benefit.** With the return on, no Level 1 run of 590 stopped after three cut replies, and 10 bare runs did. The rounds are not a controlled test of this.
3. **The gain does not depend on the errors alone.** Without the pairs with an error, the efficiency gain is +10.9 % in the evidence chain round and +16.1 % in the 59-task round. With them it is +11.7 % and +22.6 %.
   The gain in the delivery rate is then +6.1 % in the 59-task round, and its interval includes zero.
4. **The two arms have equal settings.** Each difference comes from the product, and the parity table names it. No setting must change for a fair comparison.
5. **Most pairs start to differ at one newline.** This holds for 449 of 577 pairs. ATLAS removes the newline that the client adds to the returned reasoning. Its effect on the delivery is not known.
   The pairing stays valid, but an equal seed adds almost no precision.
6. **Of the net 34 more delivered runs, 8 are probably creditable to the return of cut reasoning.** Two come from the harness rule. The other 24 cannot be separated.
7. **The form repair hides the reasoning of the open turn from the model.** This is confirmed in all 21 repair calls that reached the engine, in three rounds. Its effect is not known.
8. **Masking costs 2 % to 3 % of the GPU time of Level 1, and it also removes results from client summaries that fit without it.** This was so in 212 of 249 summary requests.

## Terms

- The **bare arm** is the client with the engine alone. The **Level 1 arm** is the client with the ATLAS endpoint between the client and the engine. Level 1 is the endpoint with its checks and its changes of a request, and with no second candidate.
- The **relay** is the part of the harness between the client, the endpoint and the engine. It records each request and holds the limits of a run.
- The **GPU** is the graphics processing unit, which is the card that runs the model. **GPU time** is the time that the engine uses it.
- **JSON** (JavaScript Object Notation) is a text format for data. **HTTP** (Hypertext Transfer Protocol) is the protocol of the requests.
- **SHA-256** (Secure Hash Algorithm 256) gives a check number of a file. An equal number shows an equal file.
- A **run** is one task with one seed in one arm. A **pair** is two runs of one task with one seed.
- A run is **delivered** when it ends correctly in its limits and its final check passes.
- A **client error** is a run in which the client stopped with an error exit, so the row has the status `infra_error`. Such a run counts as not delivered.
- A **cut reply** is a reply that the output limit of 4,096 tokens stopped.
- The **open turn** is all messages after the last user message. The chat template of the model shows the reasoning of these messages only.
- **Masking** replaces old tool results with one line each. The endpoint keeps the three newest results. It starts at 16,384 prompt tokens.
- A **client summary** is the text that the client asks the model to write when its conversation is too long. After it, the client sends the summary in place of the old messages.
- A **form repair** is a second call in which the endpoint asks the model to correct a reply with a wrong form.

## Records and commands

| Round | Board item | Runs in each arm | Endpoint commit | Return of cut reasoning |
| --- | --- | ---: | --- | --- |
| [Level 1, first round](level-1-check-results.md) | GF-895 | 72 | `129674e1` | off |
| [Level 1, second round](level-1-second-round-results.md) | GF-1199 | 144 | `1db62c47` | off |
| [Context method round](integrated-round-context-method-results.md), session scripts only | GF-1498 | 54 | `e9caa69b` | on |
| [Evidence chain round](integrated-round-evidence-chain.md) | GF-1437 | 300 | `44469154` | on |
| [59-task round](integrated-round-small-parts-results.md) | GF-1587 | 236 | `c4504a69` | on |
| [Second calibration](confirmation-split-second-calibration.md), bare arm only | GF-1612 | 400 | none | none |

Three scripts give the counts of this page, and the short program in "[What the model receives](#what-the-model-receives)" gives the renders of the repair requests. They print totals only. Each script has one test file with invented records.
Two full counts of each script on the stored records gave equal outputs.

```bash
cd scripts/research
python3.13 client_errors.py GF-1437 ROUND_FOLDER
python3.13 client_errors.py GF-1612 FIRST_CALIBRATION SECOND_CALIBRATION
python3.13 pair_first_difference.py ROUND_FOLDER/bare ROUND_FOLDER/level1
python3.13 lost_context.py ROUND_FOLDER/bare
python3.13 lost_context.py ROUND_FOLDER/level1 ENDPOINT_LOG
```

The scripts are [client_errors.py](../../../scripts/research/client_errors.py), [pair_first_difference.py](../../../scripts/research/pair_first_difference.py) and
[lost_context.py](../../../scripts/research/lost_context.py), in the commit that adds this page. The record folders are private.

## Client errors

### The rule for the cause

The function `error_cause` reads the client requests of a run that got a reply. It applies these rules in this order, and the first rule that matches gives the cause:

1. No client request got a reply, or the last reply has an HTTP status of 500 or more: *infrastructure fault*.
2. The last reply is the refusal of a request that is too long for the context: *too long request*.
3. The harness stopped the run because a reply had no token count: *missing token count*.
4. The error text of the run does not say that the client exited: *not known*.
5. The last request asked for a client summary. When the output limit cut the reply: *summary at the output limit*. When the reply was complete: *wrong summary*, because the client did not accept it.
6. The last three replies, without the replies to summary requests, are cut replies: *three cut replies in sequence*.
7. All other runs: *not known*.

In rule 6, a client summary between the cut replies does not set the count of the client back to zero.

### Errors by round, task group and cause

"Other arm" is the evidence chain in GF-1437, one context method in GF-1498 and the integrated arm in GF-1587. An empty cell says that the round has no such arm.

| Round | Task group | Cause | Bare | Level 1 | Other arm |
| --- | --- | --- | ---: | ---: | ---: |
| GF-895 | short | three cut replies in sequence | 1 | 1 | |
| GF-895 | session script | three cut replies in sequence | 1 | 2 | |
| GF-1199 | short | three cut replies in sequence | 4 | 4 | |
| GF-1199 | medium | too long request | 1 | 0 | |
| GF-1199 | long, one message | three cut replies in sequence | 0 | 2 | |
| GF-1199 | long, one message | summary at the output limit | 1 | 0 | |
| GF-1199 | session script | three cut replies in sequence | 1 | 1 | |
| GF-1199 | session script | too long request | 1 | 0 | |
| GF-1498 | session script | three cut replies in sequence | 2 | 0 | 0 |
| GF-1498 | session script | summary at the output limit | 2 | 0 | 0 |
| GF-1437 | short | three cut replies in sequence | 1 | 0 | 0 |
| GF-1437 | medium | too long request | 1 | 0 | 0 |
| GF-1437 | medium | summary at the output limit | 0 | 0 | 1 |
| GF-1437 | session script | three cut replies in sequence | 3 | 0 | 0 |
| GF-1437 | session script | summary at the output limit | 1 | 0 | 0 |
| GF-1587 | short | three cut replies in sequence | 2 | 0 | 0 |
| GF-1587 | medium | too long request | 2 | 0 | 0 |
| GF-1587 | session script | three cut replies in sequence | 2 | 0 | 1 |
| GF-1587 | session script | summary at the output limit | 1 | 0 | 0 |
| GF-1612 | medium | three cut replies in sequence | 8 | | |
| GF-1612 | medium | summary at the output limit | 1 | | |
| GF-1612 | long, one message | three cut replies in sequence | 8 | | |
| GF-1612 | long, one message | summary at the output limit | 3 | | |
| GF-1612 | long, one message | wrong summary | 1 | | |
| GF-1612 | long, one message | too long request | 1 | | |
| GF-1612 | session script | summary at the output limit | 1 | | |

| Round | Errors, bare | Errors, Level 1 | Errors, other arm | Runs in each arm |
| --- | ---: | ---: | ---: | ---: |
| GF-895 | 2 | 3 | | 72 |
| GF-1199 | 8 | 7 | | 144 |
| GF-1498 | 4 | 0 | 0 | 54 |
| GF-1437 | 6 | 0 | 1 | 300 |
| GF-1587 | 7 | 0 | 1 | 236 |
| GF-1612, all rows | 23 | | | 400 |

No run has a missing token count as its only cause, and no run has an infrastructure fault. So each error comes from the client, from a limit, or from the old harness rule for a too long request.

**The two earlier Level 1 rounds had about as many errors in the Level 1 arm as in the bare arm: 3 against 2, and 7 against 8.** In the three later rounds, the Level 1 arm had none.

**The calibration.** All 400 rows have 23 errors, and the 320 main runs also have 23. Each task with an error is a main task. The 32 tasks of the regression group and the 8 tasks in neither group have no error.
The [power page](proof-run-power-final.md) gives the same 23. The calibration page names 16 runs with cut replies and 6 with no correct summary for the one-message tasks, and one session script. This is the same set.

### Cut replies that did not end the run

| Round and arm | Cut replies that the client got | Runs with none | Longest sequence 1 | Longest sequence 2 | 3 or more | 3 or more and no error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GF-895, bare | 25 | 56 | 12 | 2 | 2 | 0 |
| GF-895, Level 1 | 40 | 48 | 17 | 4 | 3 | 0 |
| GF-1199, bare | 74 | 95 | 35 | 9 | 5 | 0 |
| GF-1199, Level 1 | 71 | 103 | 28 | 6 | 7 | 0 |
| GF-1498, bare | 37 | 34 | 14 | 5 | 1 | 0 |
| GF-1498, Level 1 | 28 | 39 | 12 | 3 | 0 | 0 |
| GF-1437, bare | 144 | 219 | 62 | 13 | 6 | 2 |
| GF-1437, Level 1 | 101 | 226 | 70 | 3 | 1 | 1 |
| GF-1587, bare | 129 | 160 | 61 | 10 | 5 | 1 |
| GF-1587, Level 1 | 86 | 179 | 56 | 1 | 0 | 0 |
| GF-1612, bare | 590 | 112 | 184 | 54 | 50 | 34 |

In this table a client summary ends a sequence. So the table shows one sequence of three less than the error table in the bare arm of GF-1498.
A run with three cut replies and no error reached a limit of the run first, or the user typed a new message between them.

## The Level 1 result with and without the pairs with an error

The primary analysis keeps all pairs. The intervals are 95 % intervals from a bootstrap over tasks. The efficiency is the number of delivered runs for each GPU hour.

| Round | Pairs in the calculation | Pairs | Delivered bare | Delivered Level 1 | Difference in delivery | Change of efficiency |
| --- | --- | ---: | ---: | ---: | --- | --- |
| GF-1437 | **all pairs (primary)** | 300 | 190 | 198 | +2.7 % (-1.3 to +6.7) | +11.7 % (+3.1 to +21.6) |
| GF-1437 | without the pairs with an error | 294 | 190 | 195 | +1.7 % (-2.4 to +5.8) | +10.9 % (+2.2 to +21.0) |
| GF-1437 | without the pairs with a harness cause | 299 | 190 | 198 | +2.7 % (-1.3 to +6.7) | +12.0 % (+3.3 to +22.0) |
| GF-1437 | each bare run with an error counts as delivered | 300 | 196 | 198 | +0.7 % (-3.7 to +5.0) | +8.3 % (-0.8 to +18.5) |
| GF-1587 | **all pairs (primary)** | 236 | 153 | 174 | +8.9 % (+1.7 to +15.7) | +22.6 % (+8.3 to +38.5) |
| GF-1587 | without the pairs with an error | 229 | 153 | 167 | +6.1 % (-0.9 to +13.0) | +16.1 % (+2.9 to +31.2) |
| GF-1587 | without the pairs with a harness cause | 234 | 153 | 172 | +8.1 % (+1.3 to +14.8) | +21.3 % (+7.3 to +36.9) |
| GF-1587 | each bare run with an error counts as delivered | 236 | 160 | 174 | +5.9 % (-0.8 to +12.7) | +17.2 % (+4.4 to +31.7) |
| GF-895 | **all pairs (primary)** | 72 | 44 | 38 | -8.3 % (-16.7 to +0.0) | -19.3 % (-35.3 to -0.7) |
| GF-895 | without the pairs with an error | 69 | 44 | 38 | -8.7 % (-16.7 to +0.0) | -15.9 % (-32.5 to +2.8) |
| GF-1199 | **all pairs (primary)** | 144 | 81 | 84 | +2.1 % (-2.8 to +7.6) | +8.3 % (-3.3 to +21.7) |
| GF-1199 | without the pairs with an error | 133 | 81 | 82 | +0.8 % (-3.8 to +5.9) | +7.6 % (-3.5 to +21.4) |
| GF-1498 | **all pairs (primary)** | 54 | 20 | 25 | +9.3 % (-5.6 to +25.9) | +35.0 % (-9.7 to +115.0) |
| GF-1498 | without the pairs with an error | 50 | 20 | 21 | +2.0 % (-10.0 to +16.3) | +14.3 % (-23.2 to +71.8) |

The published totals 190 and 198 of 300, and 153 and 174 of 236, come out again.

The view by cause, for the bare runs with an error:

| Round | Cause | Pairs | Level 1 delivered |
| --- | --- | ---: | ---: |
| GF-895 | three cut replies in sequence | 2 | 0 |
| GF-1199 | three cut replies in sequence | 5 | 0 |
| GF-1199 | summary at the output limit | 1 | 1 |
| GF-1199 | too long request | 2 | 1 |
| GF-1498 | three cut replies in sequence | 2 | 2 |
| GF-1498 | summary at the output limit | 2 | 2 |
| GF-1437 | three cut replies in sequence | 4 | 2 |
| GF-1437 | summary at the output limit | 1 | 1 |
| GF-1437 | too long request | 1 | 0 |
| GF-1587 | three cut replies in sequence | 4 | 4 |
| GF-1587 | summary at the output limit | 1 | 1 |
| GF-1587 | too long request | 2 | 2 |

In the 59-task round, the 7 pairs with an error give 7 of the net 21 more delivered runs. Without them, 14 stay, and the interval of the delivery rate then includes zero.
A removal of these pairs is not neutral: it takes away only pairs that the bare arm lost. So it is a sensitivity analysis, and it is not the result.

## Which errors are a benefit for a user

| Cause | Source | What a user gets with the endpoint |
| --- | --- | --- |
| Three cut replies in sequence | The client stops after two attempts to continue. The output limit of 4,096 is also the value of the delivered [client profile](../../../services/proxy/profiles/clients/opencode.json). | **A probable real benefit.** With the return of cut reasoning on, 0 of 590 Level 1 runs and 10 of 590 bare runs ended in this way. With it off, it was 10 of 216 and 7 of 216. The rounds differ also in tasks, limits and client image, so this contrast is no controlled test. |
| Summary at the output limit | The client and the output limit | **Possible, not established.** 0 Level 1 runs and 5 bare runs of the five rounds. The endpoint has no part that repairs a summary. |
| Wrong summary | The client and the model | Not known. One run, in the calibration, with no Level 1 arm. |
| Too long request | The client sent a request above the context. **The old harness rule then ended the run.** | **A harness cause in the stored rows.** The endpoint shortens a too long request, and this is a real function of the product. But the old rule made its value too high, because the bare client got no chance to recover. |

**What the new harness rule can change.** The rule of GF-1669 (pull request [#2009](https://github.com/inferstep/ATLAS/pull/2009)) gives the error of the engine to the client, and the run continues.
It can change only runs with a too long request: 5 bare runs of the five rounds and 1 run of the calibration. In GF-1587 it is 2 of 236 pairs.
At most, the net gain of that round becomes 19 in place of 21. How the client and the model continue after this error is not measured.

**What the output limit can change.** The output limit is a part of 22 of the 27 bare errors of the five rounds.
It is also a part of 21 or 22 of the 23 errors of the calibration.
Both arms have the same limit, so it is no difference between the arms. A higher limit would remove some errors, and it would also change the tokens, the time and the fill of the context.
No stored round used another limit for the client, so this effect is not measured.

**What is not measured:** the effect on the client errors of the new harness rule with a model, of another output limit, and of the return of cut reasoning alone.

## Parity of the two arms

The table compares the bare arm and the Level 1 arm of the evidence chain round and the 59-task round. The classes are:

- **A**: an intentional improvement of the capability
- **B**: an intentional improvement of speed or resource use
- **C**: an incidental effect
- **-**: no difference, or a setting of the harness

| Part | Bare | ATLAS | State | Source | Class | Effect on delivery |
| --- | --- | --- | --- | --- | --- | --- |
| Weights | Gemma 4 12B, SHA-256 `0a270ec9…` | the same file | equal | harness | - | none |
| Engine and its settings | one llama.cpp container | the same container | equal | harness | - | none |
| Hardware | one card, one run at a time | the same card | equal | harness | - | none |
| Order of the arms | the arm that starts changes with the seed | the same rule | equal | harness | - | none |
| State of the engine at the start | each slot is erased before each run | the same | equal | harness | - | none |
| Context limit for the client | 32,768 tokens | 32,768 tokens | equal | harness | - | none |
| Output limit for the client | 4,096 tokens | 4,096 tokens | equal | harness | - | none |
| Client, its version and its settings | one client image, one configuration | the same | equal | harness | - | none |
| Tools and their text | the list of the client | the same list, compared in each first different request | equal | client | - | none |
| Task order and user messages | one task file | the same | equal | harness | - | none |
| Seed | the relay writes the seed of the run on each model call | the same, also on each extra call | equal | harness | - | none |
| Sampling | the values of the engine | the same | equal | engine | - | none |
| Grading | one grader program and image, after the run | the same | equal | harness | - | none |
| Budgets: model calls, generated tokens, time | the limits of the task group | the same limits. Each extra call of ATLAS counts. | equal | harness | - | none |
| Date in the system message | the day of the run | the day of the run, which can be the next day | equal rule | client | C | not known: 1 pair of 300, and 2 of 277 |
| Limit of the title reply | 4,096 tokens | 1,024 tokens | different | ATLAS | B | [no effect found](endpoint-differences.md#what-the-endpoint-changes) by a count |
| Slot of the title call | the engine chooses | slot 0 or 1 | different | ATLAS | B | [no effect found](endpoint-differences.md#what-the-endpoint-changes): the title replies are the same |
| Slot of the requests with tools | the engine chooses | slot 0 or 1, fixed in a session | different | ATLAS | B | **open**, not measured |
| End white space of the returned reasoning | the client sends one newline more than the model wrote | removed | different | ATLAS | C for the text, B for the reuse of the cache | **open**, not measured |
| ATLAS progress lines | none | the client gets them, and the endpoint removes them again | different for the client, equal for the engine | ATLAS | C | no effect found by a count |
| Masking of old tool results | none | from 16,384 prompt tokens | different | ATLAS | A and B | one test [showed no effect](level-1-masking-check-results.md) on 72 runs |
| Masking of the request for a client summary | none | the same masking | different | ATLAS | C | not measured |
| Too long request | the engine refuses it | the endpoint shortens it until it fits | different | ATLAS | A | not measured alone |
| Too long request in the harness | old rule: the run ended. New rule: the client gets the error. | the same rule, but no Level 1 run ended in this way | equal rule, unequal effect under the old rule | harness | C | not measured |
| Reasoning of a cut reply | the message of the client hides it | returned in the user message | different | ATLAS | A | [measured gain](cut-reasoning-return.md): 14 of 36 runs against 6 of 36 |
| Form checks and form repair | none | 0, 1 or 2 extra calls for a wrong form | different | ATLAS | A | **open**, not measured. 11 repair calls reached the engine in GF-1437 and 7 in GF-1587. No controlled comparison of their effect exists. |
| Reasoning of a reply that ATLAS did not deliver | does not exist | removed from the later requests | different | ATLAS | A | not measured |
| Extra model calls for each request | 0 | 0 with no failed form, then at most 2 | different | ATLAS | A | **open** |
| Token limit stops and total tokens | 36 stops of 300, 3,208,308 tokens | 27 stops of 300, 2,900,197 tokens | different result | both | not known | **open**: the direction changed between the rounds |
| Saved start of a slot | none | on in the release configuration, but it did not act in the stored rounds | different | ATLAS | B | not measured in a round |

Three rows need attention in the proof run:

- The **bare arm** must run with the new harness rule for a too long request, and the ATLAS arm with the same rule.
- The **saved start** acts in the release configuration. The stored rounds cannot show its effect.
- The proof run must name its **client configuration**. The harness writes its own file. The delivered client profile has the same output limit of 4,096.

**No setting must change for a fair comparison.** All settings of the harness are equal in the two arms, and each difference comes from the ATLAS product. So there is no question to Isaac.

## The rule for a repeat

**This rule is the same for the two arms. It agrees with rule 3 of the [split page](../confirmation-split.md).**

1. A run is repeated only for a fault outside the client and the model: a stopped booking, a stopped engine, a fault of Docker or a broken grader.
2. The decision uses the record of the fault only. The person or the script that decides does not look at the grade, and the arm gives no reason.
3. A client that ends with an error while the engine works is a result. It gets no repeat. A cut reply, a wrong summary and a too long request are results too.
4. Each run has at most one repeat, with the same seed. When the repeat also has a fault, the run is not verified, and it counts as not delivered.
5. Each repeat has a written reason, and the first row stays in the records.
6. All rows use one harness rule for a too long request. Rows of the old rule and the new rule never go into one comparison.

The stored rounds followed this rule for client errors: no run with a client error was repeated.

## Sensitivity analyses, fixed before the proof run

| Analysis | Pairs | Use |
| --- | --- | --- |
| S0, primary | all pairs. A client error counts as not delivered. | the result |
| S1 | without each pair in which one of the two runs has a client error | shows the part of the gain that comes from errors |
| S2 | without each pair in which one of the two runs has an error with a harness cause | shows a harness effect. With the new rule, the expected number is zero. |
| S3 | all pairs, and each bare run with a client error counts as delivered | a bound against ATLAS |
| S4 | the numbers of S0 by error cause and by task group | description only, with no test |

S1 to S4 change no conclusion of S0. The result page must give them next to S0, also when they are worse for ATLAS.

## Text for the registration of the proof run

The registration can copy this section with no change.

> **Parity.** The two arms use the same weights, engine container, engine settings, card, client image, client configuration, tools, task files, seeds, sampling, grader, context limit, output limit and budgets.
> Each slot of the engine is erased before each run. The arm that starts changes with the seed.
> Each model call that ATLAS adds counts in the calls, the tokens and the time of its run.
> The arms differ only in the ATLAS endpoint. These differences are parts of the product:
> the limit and the slot of the title call, the slot of the other requests, the removal of progress lines and of the end white space of returned reasoning,
> the masking of old results, the shortening of a too long request, the return of the reasoning of a cut reply, the form checks with at most two repair calls, and the saved start.
> The table "Parity of the two arms" of the page `client-errors-and-arm-parity.md` gives the source and the class of each difference.
>
> **Errors.** A run in which the client ends with an error counts as not delivered, in each arm and with each cause.
> The cause comes from the relay records with the script `client_errors.py`. An error with no clear cause is "not known". No error is removed from the primary analysis.
> All rows use the harness rule that gives a context error of the engine to the client.
>
> **Repeats.** A run is repeated only for a fault outside the client and the model: a stopped booking, a stopped engine, a fault of Docker or a broken grader.
> The decision does not use the grade. Each run has at most one repeat, with the same seed and a written reason, and the first row stays in the records.
> When the repeat also has a fault, the run is not verified and counts as not delivered. A client error or a context refusal gets no repeat. The rule is the same for the two arms.
>
> **Sensitivity analyses.** S0 is primary and uses all pairs. S1 leaves out each pair with a client error. S2 leaves out each pair with a harness cause.
> S3 counts each bare run with a client error as delivered. S4 gives S0 by cause and by task group. S1 to S4 cannot change the conclusion of S0.
>
> **Pairing.** A pair is the two runs of one task with one seed, one after the other on one card. The unit of the analysis is the task.
> The pairing by task removes the difficulty of the task from the comparison. The equal seed does not make the two runs equal: the prompts differ after some calls, so the replies differ.
> So the analysis does not assume a correlation between the two runs of a pair beyond their task. The bootstrap draws tasks, and it takes all pairs of a task together.

## Where the two arms start to differ

The script compares the engine requests and the engine replies of a pair in their order. It stops at the first difference.
The requests include the returned reasoning, the tool list and the sampling fields. Identifiers of tool calls are not a difference. The rounds stay apart.

Each cell gives the pairs, and then the pairs delivered in both arms / only bare / only Level 1 / in no arm. The control has two passes of one endpoint configuration.

| First difference | Evidence chain round, 300 pairs | 59-task round, 277 pairs | Control, 108 pairs |
| --- | --- | --- | --- |
| Reply, after requests that differ only in the end white space of returned reasoning | 230 (124 / 13 / 25 / 68) | 219 (121 / 19 / 35 / 44) | 0 |
| Request: text of a tool result | 29 (18 / 3 / 2 / 6) | 27 (16 / 0 / 5 / 6) | 10 (6 / 2 / 0 / 2) |
| Request: the returned reasoning of a cut reply | 16 (12 / 2 / 1 / 1) | 13 (9 / 2 / 2 / 0) | 0 |
| Request: only digits of a tool result | 11 (5 / 2 / 0 / 4) | 4 (1 / 0 / 2 / 1) | 28 (18 / 1 / 1 / 8) |
| Reply, after equal requests | 9 (6 / 1 / 1 / 1) | 3 (2 / 1 / 0 / 0) | 0 |
| Request: date in the system message | 1 (0 / 0 / 0 / 1) | 2 (1 / 0 / 0 / 1) | 0 |
| Request: another user message | 0 | 0 | 2 (0 / 0 / 0 / 2) |
| No difference in the common calls | 4 (4 / 0 / 0 / 0) | 9 (8 / 0 / 0 / 1) | 68 (53 / 0 / 0 / 15) |

In the evidence chain round, 214 of the 230 pairs differ at the third or fourth model call. In the 59-task round it is 201 of 219.
The 277 pairs include the 41 pairs of the seed 92, which the result of that round leaves out.

Other fields: each title call has the limit 1,024 only in the Level 1 arm, and each Level 1 call names slot 0 or 1. No other field and no tool text differs at the first call.

**Comparison with the published pages.**

- The evidence chain page gives 239, 41, 16 and 4 pairs. These are the same pairs: 230 + 9, 29 + 11 + 1, 16 and 4.
- The planning of this item counted 207 and 198 pairs for the first row. It compared the returned reasoning in the next request before the reply, so it put some of these pairs in another row.
- The [control page](chance-rate-and-session-reach.md) gives 4 pairs that first differ in a reply to the same messages. This script gives none.
  That page compares the reply that the *client* got. The engine replies of these 4 pairs are equal. Only one progress line of ATLAS with a time differs.

**So the engine gave equal replies to equal requests in all 108 control pairs.**

### The candidate causes

| Candidate cause | Result | Evidence |
| --- | --- | --- |
| Random variation of the engine | **Not in the control.** | 0 of 108 control pairs have a different engine reply to an equal request. |
| First requests | **Small.** 1 pair of 300 and 2 of 277 | Only the date differs. |
| Tokenization | **Established as the start of most differences.** | The prompts have the same number of tokens in all 230 and 219 pairs, but the end of the returned reasoning is another text: two newlines in the bare arm, one in Level 1. The model thus reads another last token. |
| Sampling values | **No difference.** | No sampling field differs at the first calls. |
| Seed handling | **No difference.** | The relay writes one seed on each call of both runs. |
| Cache of the prompt | **Time only, in the evidence that exists.** | The first call reuses 0 tokens in each run of the two rounds. The reuse of later calls changes the time. An effect on a reply is not known. |
| Two calls at one time | **Excluded.** | The relay sends one model call at a time. |
| Client behavior | **Established for 41 and 33 pairs.** | All earlier replies are equal, and the client or a tool gave another text, for example a time. In the control, this is the cause of each difference. |
| Endpoint processing | **Established.** | It removes the newline, returns cut reasoning (16 and 13 pairs), sets slots and limits the title. |
| Slot number | **Not known.** | 9 and 3 pairs get another first reply to an equal request. In the 9 pairs, 5 use slot 0 and 4 use slot 1. The bare records do not name their slot. |
| Another systematic difference | **None found.** | The script compares each field of the two requests. |

"Established" says only where a pair starts to differ. It does not say that this start changes the delivery.

### Pairs that differ at the first request or its reply

These pairs are 10 of 300 and 5 of 277. The removed newline cannot explain them, because no reasoning was returned before.

- 1 and 2 pairs have another date in the system message.
- 9 and 3 pairs have equal requests and a different reply. The tools, the seed, the prompt tokens and the reuse of 0 tokens are equal.
  The title reply is equal in 8 of the 9 pairs. The relay sends one model call at a time, so the calls do not overlap.
- The cause of the 9 and 3 pairs is **not known**. One hypothesis is the slot that the engine chooses in the bare arm.
- 12 of 577 pairs against 0 of 108 in the control is no clear difference. Of the 12 pairs, 2 are delivered only by bare and 1 only by Level 1, so they do not carry the gain.

### The five groups of causes

| Group | Pairs that start here, of 300 and 277 | Relation to the gain |
| --- | ---: | --- |
| Intentional improvement of the capability | 16 and 13 (return of cut reasoning). Masking and repair act later in a run. | **Enhances, probably.** See the next section. |
| Intentional saving of compute | 0 and 0. The title limit and the slots exist in each pair. | **Explains a small part of the time at most.** |
| Incidental formatting and transport | 230 and 219 (the newline) | **Not known.** It starts most differences. The direction of its effect on delivery is not measured. |
| Engine behavior and caching | 9 and 3 | **Not known for the replies.** The pairs are too few to explain the gain. |
| Client and harness behavior | 41 and 33 (tool results and date) | **Enhances a part of the delivery gain.** The client errors and the old rule are in this group. See above. |

In the 41 and 33 pairs, the tool gave another result after equal replies. The control has this in 38 of 108 pairs, so it is usual and no effect of ATLAS.

## Is the pairing valid?

**Yes, by task.** Both arms do the same tasks in equal numbers, so the difficulty of a task cancels. The bootstrap draws whole tasks.

**Yes, by seed, but the seed adds almost no precision.** The script gives the correlation of the delivery in the two runs of a pair, around the rate of the task.
It is +0.05 in the evidence chain round and +0.09 in the 59-task round.
In the control it is +0.83, because there almost all prompts stay equal.
The [power page](proof-run-power.md) says that this covariance is near zero. It means: one different token is enough to make the two runs as different as two runs with different seeds.
The comparison stays unbiased, because the two runs of a pair have the same rule for the seed and the order. Only the benefit of an equal seed is lost.

**A new draw alone gives no mean gain.** It changes which runs are delivered, in both directions. In the evidence chain round, 29 pairs are delivered only by Level 1 and 21 only by bare.
So "the replies differ" can explain the many changed pairs, and it cannot explain a mean difference. A mean difference needs a systematic effect, or chance in the finite sample.

**Can the removed newline be such a systematic effect?** It is possible, and the records cannot exclude it. It acts in almost each Level 1 run, and the bare model reads a text that it did not write: two newlines where it wrote one.
The records give no constant direction:

| Round | Newline removed | Return of cut reasoning | Delivered bare | Delivered Level 1 | Runs in each arm |
| --- | --- | --- | ---: | ---: | ---: |
| GF-895 | yes | off | 44 | 38 | 72 |
| GF-1199 | yes | off | 81 | 84 | 144 |
| **Both rounds with the return off** | yes | off | **125** | **122** | **216** |
| GF-1498 | yes | on | 20 | 25 | 54 |
| GF-1437 | yes | on | 190 | 198 | 300 |
| GF-1587 | yes | on | 153 | 174 | 236 |
| **The three rounds with the return on** | yes | on | **363** | **397** | **590** |

With the newline removed and the return off, there is no gain. This speaks against a large effect of the newline alone. It is no proof, because the rounds also differ in the tasks, the limits and the client image.

**What the newline does to the cache is established.** With two newlines, the engine reads the whole last reply again. With one, it reuses it in [588 of 591 calls](gate-g3.md).
This saves about 848 GPU seconds in the evidence chain round and 977 in the 59-task round. That is 1.2 % and 1.5 % of the GPU time of the bare arm.
It is a correct and useful behavior: the model reads its own text. This page does not recommend its removal.

**Would a controlled test settle it?** The smallest test has two Level 1 arms, and one of them keeps the second newline. 216 runs (36 tasks, 3 seeds, 2 arms) need about 14.6 GPU hours on the home card, which costs 0 dollars,
or about 8.7 hours on a rented RTX 5070 Ti for 2.0 to 2.6 dollars. It shows only a large effect.
A test that can show an efficiency change of 11.7 % needs 684 runs and 45 GPU hours, by the [power table](level-1-against-bare.md). Two bare arms with equal seeds need the same 216 runs; they can only show if the slot choice of the engine changes replies.
**No such test was started. The proof run does not need it**, because the newline is a part of the product and the claim is about the whole product.

## How much of the gain belongs to intentional mechanisms?

### Delivery

In the three rounds with the return of cut reasoning on, Level 1 delivered 34 runs more than bare (397 against 363).

| Part of the net 34 runs | Net runs | Reading |
| --- | ---: | --- |
| Pairs in which bare stopped after three cut replies | 8 | **Probably creditable** to the return of cut reasoning |
| Pairs in which bare stopped at a client summary | 4 | Not known. No part of ATLAS repairs a summary |
| Pairs in which the old harness rule stopped bare | 2 | Harness cause |
| All other pairs | 20 | **Cannot be separated**: mechanisms, the newline and chance |

The evidence for the first line is more than the count of errors. After a first cut reply, a second one followed less often:

| Rounds | Arm | Runs with a cut reply | Runs with two or more in sequence | Share |
| --- | --- | ---: | ---: | ---: |
| Return off (GF-895, GF-1199) | bare | 65 | 18 | 28 % |
| Return off | Level 1 | 65 | 20 | 31 % |
| Return on (GF-1498, GF-1437, GF-1587) | bare | 177 | 40 | 23 % |
| Return on | Level 1 | 146 | 8 | 5 % |

This agrees with the registered test of the mechanism alone: 14 delivered runs of 36 against 6 of 36.

### Efficiency

The GPU time of Level 1 was 4,876 seconds lower in the evidence chain round. The parts are:

| Part | GPU seconds | Class |
| --- | ---: | --- |
| Less generation | -6,479 | Not separated. About one third of the saved tokens are in calls that the output limit cut. See the next table |
| Reuse of the last reply (the newline) | -848 | Incidental in its origin, useful in its effect |
| Masking | +1,496 to +2,208 | The cost of an intentional mechanism |
| The rest of the prompt reading and the other calls | the difference | Not separated |

The script counts the engine calls that the output limit cut, and the generated tokens of all engine calls:

| Generated tokens | GF-1437, bare | GF-1437, Level 1 | Difference | GF-1587, bare | GF-1587, Level 1 | Difference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cut calls with tools (calls) | 492,033 (144) | 390,178 (116) | -101,855 | 439,167 (129) | 331,555 (98) | -107,612 |
| Cut title calls (calls) | 0 (0) | 11,264 (11) | +11,264 | 0 (0) | 18,432 (18) | +18,432 |
| All engine calls | 3,208,308 | 2,900,197 | -308,111 | 2,676,688 | 2,404,386 | -272,302 |

The cut calls with tools are 33 % of the saved tokens in GF-1437 and 40 % in GF-1587. Together with the cut title calls of Level 1, it is 29 % and 33 %.
The numbers of GF-1437 agree with the [comparison with the bare engine](level-1-against-bare.md#where-the-fewer-tokens-are).

- **Creditable, with good evidence:** the lower number of repeated cut replies, and with it a part of the saved tokens.
- **Could be incidental:** the reuse of the last reply. It is at most 1.5 % of the GPU time, so it cannot explain a gain of 11.7 % or 22.6 %.
- **Cannot be separated:** the other saved tokens. The evidence chain round has 131 pairs with no masking, no returned reasoning and no repair. In them, Level 1 used 21.6 % less GPU time.
  This number shows no cause: a short Level 1 run does not reach masking, so this group selects short Level 1 runs.

**Limits.** The rounds have different tasks. The groups of pairs come from the result of the runs, not from a random choice. So each number here is an association, except the two rows of prompt reading.

## The form repair

### What the model receives

The code is in [form_request.go](../../../services/proxy/internal/endpoint/form_request.go) (function `repairBody`) and [form_selection.go](../../../services/proxy/internal/endpoint/form_selection.go) (function `selectReply`).

| Part of the context | First request | Repair request |
| --- | --- | --- |
| System message, task, earlier messages | sent | sent, unchanged |
| Tool results | sent, with masking | sent, with masking |
| Reasoning of the open turn | sent and **shown** | sent and **not shown** |
| Returned reasoning of a cut reply | shown in the user message | shown: it is text of a user message |
| Reasoning of the failed reply | the model wrote it now | **not sent**: the code sets it to an empty text |
| Text and tool calls of the failed reply | the model wrote them now | sent as JSON in a new last user message |
| Reason of the failure | none | sent in the same message |
| Token limit | the limit of the client | the rest of this limit |

The reading of the code was correct in the request for this work, with one addition. The code still *sends* the reasoning of the open turn. The **chat template** hides it, because the repair adds a user message, and the template shows reasoning only after the last user message.

The records confirm this. The chat template of the model file with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` rendered each stored repair request that reached the engine, and the request before it:

| Round | Repair calls that reached the engine | Reasoning texts shown before | Shown in the repair | Tool results shown before and in the repair |
| --- | ---: | --- | --- | --- |
| GF-1498 | 3 | 7 to 11 | 0 in each call | the same number |
| GF-1437 | 11 | 3 to 45, and 0 in the one second repair | 0 in each call | the same number |
| GF-1587 | 7 | 4 to 17 | 0 in each call | the same number |

GF-895 and GF-1199 have no repair call. In 20 of the 21 calls, the repair prompt is 1,583 to 21,769 characters shorter than the prompt before it. The added message has 233 characters. The second repair adds 393 characters to a prompt that already showed no reasoning.

This program prints one line of counts for each of these calls. It needs the Python package `jinja2`, and it uses no GPU.
Run it in the main folder of the repository with `python3 - MODEL_FILE ROUND_FOLDER/level1`. For GF-1498, the folder of this arm is `graded/off`.

<details>
<summary>The program</summary>

```python
import copy, json, sys
from pathlib import Path

from jinja2.sandbox import ImmutableSandboxedEnvironment

from atlas import gguf

with open(sys.argv[1], "rb") as model:
    text = next(value for key, value in gguf.read_gguf_kv(model) if key == "tokenizer.chat_template")
template = ImmutableSandboxedEnvironment(
    trim_blocks=True, lstrip_blocks=True, extensions=["jinja2.ext.loopcontrols"]).from_string(text)


def render(body):
    """Count the reasoning texts, the tool results and the characters that the prompt shows."""
    messages = copy.deepcopy(body["messages"])
    for message in messages:
        for call in message.get("tool_calls") or []:
            call["function"]["arguments"] = json.loads(call["function"]["arguments"])
    prompt = template.render(
        messages=messages, tools=body["tools"], add_generation_prompt=True, enable_thinking=True, bos_token="")
    reasoning = [(message.get("reasoning_content") or "").strip() for message in messages]
    shown = sum(bool(part) and part in prompt for part in reasoning)
    return shown, prompt.count("<|tool_response>"), len(prompt)


print("reasoning shown before, in the repair | results before, in the repair | characters before, in the repair, added")
for path in sorted(Path(sys.argv[2], "requests").iterdir()):
    records = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    calls = [record for record in records if record["kind"] == "engine_call" and record["body"].get("tools")]
    for before, repair in zip(calls, calls[1:]):
        added = repair["body"]["messages"][-1].get("content") or ""
        if repair.get("status") == 200 and added.startswith("Correct only the failed form."):
            first, second = render(before["body"]), render(repair["body"])
            print(first[0], second[0], "|", first[1], second[1], "|", first[2], second[2], len(added))
```

</details>

**So the form repair contradicts the intended continuity of the reasoning.** The return of cut reasoning gives the model its reasoning again after a user message. The form repair, in the same endpoint, hides the reasoning of the whole open turn.
This is a confirmed behavior. Its effect on the capability is not measured.

### Counts

| Round, Level 1 arm | Repair calls (runs) | Refused at the token limit of the run | Reached the engine | Hide reasoning of the open turn | Leave out reasoning of the failed reply | Repaired reply went to the client |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GF-895, 72 runs | 0 | 0 | 0 | 0 | 0 | 0 |
| GF-1199, 144 runs | 0 | 0 | 0 | 0 | 0 | 0 |
| GF-1498, 54 runs | 7 (6) | 4 (3) | 3 (3) | 6 (5) | 6 (6) | 3 (3) |
| GF-1437, 300 runs | 42 (32) | 31 (23) | 11 (10) | 36 (28) | 32 (30) | 9 (9) |
| GF-1587, 236 runs | 31 (25) | 24 (18) | 7 (7) | 29 (23) | 25 (25) | 7 (7) |

The row "form repair" of [the comparison with the bare engine](level-1-against-bare.md) gives 32 pairs, with 19 delivered by bare and 13 by Level 1.

- **It can show** that runs with a repair are long runs that lose more often.
- **It cannot show** that the repair does harm. In 23 of the 32 runs, the relay refused a repair call because the run had no tokens left. The same end of the budget can also cause the wrong form.
  So the end of the token budget is a possible common cause of the repair and of the lost run. Of the 10 runs with a repair that reached the engine, 7 are delivered.

### The same loss in earlier experiments

| Experiment | Was the reasoning hidden? | Evidence |
| --- | --- | --- |
| Criticism, rewrite and synthesis at the second file change | **Yes, confirmed.** One added user message hides the reasoning of the open turn, and the candidates are given with no reasoning. The independent candidates kept it. | [Registration](second-change-collaboration.md), part "The reasoning of earlier turns". The [result page](second-change-collaboration-results.md) says: "The replay cannot separate this loss from the effect of the steps." |
| Integrated round of the second change | **Yes.** It uses the same steps | [Page](second-change-integrated-round.md) |
| Form repair in the loop checks, the text gates, the refinement and the evidence chain | **Yes.** The same function with the same user message | `form_request.go` under the tags `research/4.0/loop-checks`, `text-gates`, `refinement` and `evidence-chain` |
| Candidate step with the separate candidate service | **Yes, in another form.** The service gets the task, the text of the file and the failed attempts, in one user message. It gets no conversation and no reasoning. | `candidates/request.go` and `services/v3-service/stages/llm_client.py` under the tag `research/4.0/candidate-step` |
| Compiled prompt | **In part.** One message replaces the old messages. The newest steps stay with their reasoning. | `compiled_prompt.go` under the tag `research/4.0/compiled-prompt` |

**Confirmed:** in these experiments the extra steps worked without the reasoning that the plain candidate had. **Not proven:** that this loss changed a result. So a result "no gain" of these experiments is no proof against the idea of criticism or synthesis with the full context.

## Lost context

Each count has one rule in `lost_context.py`. A rule uses the exact text, so it does not say if a summary gives the fact in other words.

| Event and its rule | Bare, GF-1437 | Level 1, GF-1437 | Bare, GF-1587 | Level 1, GF-1587 |
| --- | ---: | ---: | ---: | ---: |
| Runs in the arm | 300 | 300 | 236 | 236 |
| **Requirements.** The task message is not in the first request after a client summary, and the summary has no complete line of it | 148 | 108 | 122 | 90 |
| The same, but the summary has some lines of it | 3 | 7 | 6 | 8 |
| **Results.** A tool result before a client summary is not in the next request | 151 | 115 | 128 | 98 |
| Masking removed an earlier tool result from a request | - | 139 | - | 110 |
| **Unresolved failures.** The newest result with a test outcome is a failure, and it is not in the request after a client summary | 54 | 44 | 49 | 34 |
| The same, and masking removed it | - | 38 | - | 28 |
| **Reasoning.** The message of the client after a cut reply hides reasoning of the same turn | 61 | 43 | 52 | 39 |
| The endpoint returned the cut reasoning | - | 41 | - | 38 |
| A form repair hides the reasoning of the open turn | - | 28 | - | 23 |
| The endpoint removed the reasoning of a reply that it did not deliver | - | 6 | - | 4 |
| The endpoint removed text of a system or user message | - | 0 | - | 0 |
| **Constraints**, when the summary gives them in other words | not known | not known | not known | not known |
| **Other relevant information** | not known | not known | not known | not known |

All numbers are runs.

- **Each client summary removes the original task message from the next request**, in both arms. This is the client, not ATLAS. The summary must hold the requirements in its own words.
- **The system and user messages are safe in the endpoint.** Masking, the repair and the return of reasoning removed no text from them.
- **The return of cut reasoning gives back only the last cut reply.** The reasoning of the earlier steps of the turn stays hidden. In the evidence chain round 41 of the 43 runs got their cut reasoning back.
- **The removed reasoning of an undelivered reply is intended.** The function `CleanHistory` in [history.go](../../../services/proxy/internal/openai/history.go) removes the reasoning of each reply that ATLAS did not deliver. Without this, the model reads that reply as its own earlier answer.

**Decided from these counts:** the context was removed. **Not decided:** if the run needed it. Runs with a loss are long runs, so their delivery rate shows no effect.

## Masking

### Client summaries

| Requests for a client summary in the endpoint log | GF-1437 | GF-1587 |
| --- | ---: | ---: |
| All requests (runs) | 133 (113) | 116 (99) |
| With removed tool results | 122 (105) | 99 (84) |
| **Of these, the whole request fits without masking** | **119 (103)** | **93 (81)** |

So in 98 % and 94 % of the changed summary requests, masking was not necessary for the context limit. The model wrote the summary of a conversation from which the older results were removed.
After the summary, these results cannot come back, because the client sends the summary in place of them. This is a confirmed behavior. If the summaries became worse is not known.

### The cost of masking

The published numbers, 5,806 tokens read for each masked call and 1,176 for each long bare call, are correct means. They are **not a controlled comparison**: the calls are of other runs and other positions.
The table has 662 masked calls and a mean of 5,830 in place of the published 668 and 5,806, because `lost_context.py` leaves out the repair calls.
The matched calls are a better measure. A call is matched when it only adds the results of the call before it. Then the necessary reading is the growth of the prompt.

| Group | Calls | Tokens read for each call | Necessary tokens | GPU seconds for the other tokens |
| --- | ---: | ---: | ---: | ---: |
| GF-1437, Level 1, masked, all | 662 | 5,830 | | |
| GF-1437, Level 1, masked, matched | 519 | 5,120 | 441 | **1,496** |
| GF-1437, bare, 16,384 tokens or more, all | 337 | 1,176 | | |
| GF-1437, bare, 16,384 tokens or more, matched | 150 | 893 | 759 | 32 |
| GF-1587, Level 1, masked, all | 666 | 4,680 | | |
| GF-1587, Level 1, masked, matched | 547 | 4,094 | 387 | **1,434** |
| GF-1587, bare, 16,384 tokens or more, all | 283 | 1,232 | | |
| GF-1587, bare, 16,384 tokens or more, matched | 117 | 1,018 | 941 | 25 |

- **The cause:** each new result makes an older result the fourth newest, and masking then replaces it. The prompt changes before the end, so the engine reads all that follows again.
- **The cost:** 1,496 GPU seconds for the matched calls in the evidence chain round, which is 2.2 % of the time of the arm. With all time of the other masked calls, it is 2,208 seconds (3.3 %) at most.
  In the 59-task round, it is 1,434 to 2,008 seconds (2.4 % to 3.4 %).
- **It is not the difference of the arms.** Level 1 used less time in total. The reuse of the last reply saves 848 and 977 seconds in the calls with no masking.
- Masking also makes the prompts shorter, so more steps fit before a client summary: in the evidence chain round, 115 Level 1 runs and 151 bare runs used a summary. This page does not measure the value of this.

### Where incidental behavior can suppress an intended mechanism

| Behavior | Mechanism that it can suppress | Stored runs (GF-1437, GF-1587) | State |
| --- | --- | ---: | --- |
| The form repair adds a user message, and the template hides the reasoning | The repair itself, and the continuity of the reasoning | 28, 23 | The loss is **established**. The effect on delivery is a **hypothesis** |
| The harness refuses a repair at the token limit of the run | The repair | 23, 18 | **Established**: these repairs did not run |
| The return of cut reasoning gives only the cut reply, and the other reasoning of the turn stays hidden | The return of reasoning | 43, 39 | The loss is **established**. The effect is a **hypothesis** |
| The returned reasoning is dropped when it does not fit | The return of reasoning | 2, 1 at most | The rule is **established**. The effect is a **hypothesis** |
| Masking changes a request for a client summary that fits | The client summary | 103, 81 | The change is **established**. The effect is a **hypothesis** |
| Masking removes the newest failed test result | The repair of a known failure | 38, 28 | The loss is **established**. The effect is a **hypothesis** |
| Masking changes the prompt before its end | The reuse of the prompt cache | 139, 110 | **Established**, with the cost above |
| A client summary removes the messages that the evidence chain reads | The evidence chain | 114 of 300 in its last request | The loss is [**established**](evidence-chain-loss-classes.md). The effect is a **hypothesis** |
| Removal of the last white space of the returned reasoning | None. It supports the reuse of the cache | each run | The saving is **established**. An effect on the replies is a **hypothesis** |
| The old harness rule ended a run after a context error | The recovery of the bare client, so it *raised* the gain of ATLAS | 1, 2 | **Established** |
| The harness limit for generated tokens | The return of reasoning and the repair, which both need more tokens | 27 runs of Level 1 ended at this limit in GF-1437 | The end is **established**. The effect is a **hypothesis** |

## For the capability review

This section is for the later review of the capability mechanisms. It names tests and recommends no change. No test was started.

| Suppressed mechanism | Evidence in this page | Smallest test that can settle it | Runs or calls | GPU hours | Dollars |
| --- | --- | --- | ---: | ---: | ---: |
| Form repair: the model loses the reasoning of the open turn | 21 of 21 repair calls that reached the engine | Replay the 73 stored repair requests of GF-1437 and GF-1587, with and without this reasoning, with 4 seeds. Count the replies with a correct form. | 584 calls | about 3 | 0 on the home card, less than 1 rented |
| Client summary: masking removes results that fit | 212 of 249 summary requests | Replay the 212 stored requests with and without masking. Count the exact requirements and failures that the summary names. | 424 calls | about 5 | 0, or 1 to 1.5 |
| Masking in long runs | 1,434 to 2,208 GPU seconds in each round, and 66 runs without their newest failed result | Two Level 1 arms, masking on and off | 216 runs | 14.6, or 8.7 rented | 0, or 2.0 to 2.6 |
| The newline of the returned reasoning | First difference in 449 of 577 pairs | Two Level 1 arms, newline removed and kept | 216 runs | 14.6, or 8.7 rented | 0, or 2.0 to 2.6 |
| Fixed slot | 12 of 577 pairs | Two Level 1 arms, fixed slot on and off | 216 runs | 14.6, or 8.7 rented | 0, or 2.0 to 2.6 |
| Criticism and synthesis without the earlier reasoning | The registered replay states this loss | Repeat the full collaboration on the 200 stored changes, with and without the reasoning in the added message | 1,800 calls | 15, or 9 rented | 0, or 2.0 to 2.7 |

**Basis.** One run needs 242 to 243 GPU seconds on the home card, from the 300 bare runs of the evidence chain round. 216 runs are 36 tasks with 3 seeds in 2 arms.
A rented RTX 5070 Ti needs 109.4 hours for 183.75 hours of the home card. It costs 0.23 to 0.30 dollars for each hour ([power page](proof-run-power-final.md)).
The replays use about 17 seconds for a repair call and 43 seconds for a summary call. These two values are estimates.

**Limits of these tests.** A replay shows the next reply and not the delivery of a run. A test of 216 runs shows only a large effect. For the change of 11.7 % the power table needs 684 runs.
The last line uses 134.5 GPU seconds for each change, from the [stored replay](second-change-collaboration-results.md#cost). In that replay only 1 of 22 tasks had a value that was not 0, so the same changes can again give no decision.

## What this page does not show

- It does not show the effect of one mechanism on the delivery. No run is new.
- The groups of pairs are selected by their result, so their rates are associations.
- The counts of lost context use exact text. They do not show if the model needed the text.
- The bare records do not name the slot of a call, so the slot cannot be excluded as a cause.
- The renders of the repair requests use the chat template in the model file. They show the prompt, and they do not show what the model would do with the hidden reasoning.
