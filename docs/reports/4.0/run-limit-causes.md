# Why the claim trial runs end at a limit

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 3, modified external evaluation](../README.md#evaluation-classes). The class 1 result is not a comparison result and supports no external performance claim. The class 3 result is not an official benchmark score.

Date 2026-12-17. [Issue #1152](https://github.com/inferstep/ATLAS/issues/1152).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 3c, section 3c.6).

**This page is a count on stored records, made after the results of the trials were known.**
It is not a registered test. It changes no registered rule and no published result.
One part is a registered test: [the replay with a higher output limit](#the-replay-with-a-higher-output-limit).

## The answer in short

The [claim test of the turn verifier](verifier-claim-test.md) had two trials. 50 of 72 runs and 37 of 54 runs ended at a limit before a final claim.

- **Output limit, 47 runs.** The client stopped each of these runs after three cut replies in a row. In 45 runs, all three replies were cut in the reasoning.
  The next prompt did not show the cut reasoning, so the next reply started again.
- **Token limit, 24 runs.** The harness counts the full prompt of each call again. The first prompt alone used about half of the tokens of these runs.
- **Call limit, 16 runs.** These runs used their calls to write, to check and to look at the folder. 11 of the 16 runs are runs of one exercise, `go-series`.

The loss of the cut reasoning is an established mechanism.
The [replay](#result-of-the-replay) sent 30 cut requests again with an output limit of 16,384 tokens. 26 of the 30 replies ended by themselves.
Its registered rule selects the repair: a higher output limit, with the value 12,288. [Its test](output-limit-test-results.md) gave No result, because one work request of the client asked for another output limit. The [second round](output-limit-test-second-round-results.md) also gave No result. In the endpoint log of one request, a later masking budget was not larger than the budget before it. The [third round](output-limit-test-third-round-results.md) gave No difference: arm 12,288 delivered 77 of 108 runs, and arm 4,096 delivered 80. The [second round on the 12 exercises of the claim trials](output-limit-exercises-second-round.md#result) gave No difference: arm 12,288 delivered 8 of 36 runs, and arm 4,096 delivered 7. So no test shows that this limit gives more correct work, and no test proves that the two limits are equal. A [test of returning the cut reasoning](cut-reasoning-return.md) is registered for the 12 exercises.
The [round of the return of the cut reasoning](cut-reasoning-return-results.md) gave Gain: with the return on, 14 of 36 runs were delivered, and with it off, 6 of 36.

## Terms

- A **run** is one exercise with one seed. A **claim** is a final reply with text and no tool call.
- A **work call** is a request of the client for the task. The **title call** is the request of the client for a name of the session.
- The **output limit** is 4,096 generated tokens for one reply. The **token limit** is 75,000 tokens for one run. The **call limit** is 9 calls for one run.
- A **cut reply** is a work reply that stopped at its limit of generated tokens.
- A **limit run** is a run that ended at one of the three limits.
- The **harness** is the program that does the runs and counts the calls and the tokens. The **client** is OpenCode 2.2.7.
- The **bare engine** is the model server alone. All runs of the two claim trials used it.

## The questions and their time

The questions were written on 2026-12-17 at 14:51:03 UTC, before a reply was read. The results of the trials were known at that time.
The SHA-256 of the file of questions is `82aa66c798b32afe0614fb5473fc9031a2b088158aafd3f1a37a56dd7a7ec108`. The file is private.

1. What uses the tokens of a run?
2. Is the cut reasoning repeated text?
3. Does the model get its cut reasoning back?
4. Does the model start again after a cut?
5. Which settings did the client really send?
6. How many replies are cut on other tasks with the same harness, client and model file?
7. What do the calls of the runs at the call limit and the token limit do?
8. Was the work complete when a limit stopped the run?
9. In the masking test, where do the extra tokens of the endpoint come from?

**The method.** Two programs, written apart from each other, counted the same records: the row of each run, and each stored request with its reply.
They gave the same numbers. The programs are not in the repository.

**The rule for a cause.** A cause is established only in two cases: a comparison holds all other known causes constant, or the code and the records show the mechanism directly.
All other causes are hypotheses.

## Observations: the limit of each run

### The ends of the runs

| End of the run | First trial | Second trial |
| --- | --- | --- |
| The client ended with a final reply | 22 | 17 |
| Output limit | 28 | 19 |
| Token limit | 17 | 7 |
| Call limit | 5 | 11 |
| All runs | 72 | 54 |

### What used the tokens

The five parts add up to the token count of each run. The table gives the share of the tokens in percent.

- **Title:** the title call.
- **First prompt:** the first prompt of the work. The client sends it again with each work call.
- **Growth:** the part of each later prompt above the first prompt.
- **Cut:** the generated tokens of cut replies.
- **Complete:** the generated tokens of complete replies.

| Trial | End | Runs | Tokens | Title | First prompt | Growth | Cut | Complete |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| First | Client | 22 | 857,162 | 4.2 | 55.9 | 21.9 | 7.6 | 10.3 |
| First | Output limit | 28 | 980,521 | 4.8 | 54.9 | 2.5 | 37.2 | 0.7 |
| First | Token limit | 17 | 1,407,439 | 1.9 | 49.9 | 33.3 | 7.9 | 7.0 |
| First | Call limit | 5 | 334,767 | 2.3 | 66.6 | 26.0 | 0.0 | 5.0 |
| First | All runs | 72 | 3,579,889 | 3.3 | 54.3 | 21.5 | 15.1 | 5.9 |
| Second | Client | 17 | 630,231 | 4.6 | 62.5 | 18.5 | 2.6 | 11.8 |
| Second | Output limit | 19 | 796,964 | 4.0 | 58.8 | 5.7 | 30.3 | 1.3 |
| Second | Token limit | 7 | 564,603 | 2.2 | 55.7 | 25.6 | 8.7 | 7.8 |
| Second | Call limit | 11 | 683,060 | 2.6 | 71.9 | 17.6 | 3.0 | 4.9 |
| Second | All runs | 54 | 2,674,858 | 3.4 | 62.3 | 15.9 | 12.3 | 6.1 |

The first prompt has 5,257 to 6,375 tokens. In the runs at the token limit, it used 49.9 % and 55.7 % of the tokens.
The title call uses one of the 9 calls. So a run has 8 work calls.

### Each limit run

The first prompt used the most tokens in 86 of the 87 limit runs. In `go-bowling` with seed 892004, the growth used the most.
The last column gives the part that used the second most.

First trial:

| Limit | Exercise | Seeds | Second part |
| --- | --- | --- | --- |
| Output | `go-book-store` | 892001 to 892006 | Cut |
| Output | `go-bowling` | 892001 | Cut |
| Output | `go-circular-buffer` | 892001, 892003 to 892006 | Cut |
| Output | `go-flatten-array` | 892006 | Cut |
| Output | `go-pascals-triangle` | 892005 | Cut |
| Output | `go-pig-latin` | 892001, 892004 to 892006 | Cut |
| Output | `python-book-store` | 892001, 892003 to 892005 | Cut |
| Output | `python-circular-buffer` | 892001 to 892004 | Cut |
| Output | `python-pascals-triangle` | 892001, 892003 | Cut |
| Token | `go-bowling` | 892003, 892006 | Growth |
| Token | `go-bowling` | 892004 | First prompt |
| Token | `go-circular-buffer` | 892002 | Growth |
| Token | `go-flatten-array` | 892001, 892003, 892005 | Growth |
| Token | `go-pascals-triangle` | 892001 | Cut |
| Token | `go-pascals-triangle` | 892003, 892004 | Growth |
| Token | `go-pig-latin` | 892002, 892003 | Growth |
| Token | `go-series` | 892001 | Growth |
| Token | `python-change` | 892001, 892003, 892005 | Growth |
| Token | `python-circular-buffer` | 892006 | Growth |
| Call | `go-series` | 892002 to 892006 | Growth |

Second trial:

| Limit | Exercise | Seeds | Second part |
| --- | --- | --- | --- |
| Output | `go-circular-buffer` | 1193001, 1193002, 1193004 to 1193006 | Cut |
| Output | `go-flatten-array` | 1193001, 1193006 | Cut |
| Output | `go-pig-latin` | 1193001 to 1193006 | Cut |
| Output | `python-circular-buffer` | 1193001, 1193002 | Cut |
| Output | `python-pascals-triangle` | 1193001, 1193002, 1193004, 1193005 | Cut |
| Token | `go-flatten-array` | 1193002 | Growth |
| Token | `go-pascals-triangle` | 1193006 | Growth |
| Token | `python-circular-buffer` | 1193003, 1193004 | Growth |
| Token | `python-circular-buffer` | 1193005, 1193006 | Cut |
| Token | `python-pascals-triangle` | 1193003 | Growth |
| Call | `go-change` | 1193005 | Growth |
| Call | `go-flatten-array` | 1193003 | Growth |
| Call | `go-flatten-array` | 1193004 | Cut |
| Call | `go-pascals-triangle` | 1193002 | Growth |
| Call | `go-series` | 1193001 to 1193006 | Growth |
| Call | `python-change` | 1193005 | Growth |

### The state of the work at the end

The table gives the runs in which the work folder passed the final check.

| End | First trial | Second trial |
| --- | --- | --- |
| Output limit | 0 of 28 | 0 of 19 |
| Token limit | 1 of 17 | 2 of 7 |
| Call limit | 0 of 5 | 3 of 11 |

So most of these runs did not stop with correct work that only had no claim. A higher call limit or token limit alone would probably give few more good claims.

The harness holds back the reply that goes above the token limit. It does not send this reply to the client.
In 6 runs of the first trial and 1 run of the second trial, this reply was a finished final text. These runs had a claim, but the client did not receive it.

## Observations: the cut replies

134 of 342 work replies of the first trial were cut, and 80 of 291 of the second trial. 121 and 78 of them were cut in the reasoning.

**The cut reasoning is not a repeating loop.** No cut reply ends with an exact repeated block.
In no cut reply do more than half of the groups of 8 words occur two or more times. The highest share is 42 %, and the medians are 8 % and 12 %.

**The share of cut replies depends on the exercise.** It goes from 0 of 48 in both trials to 18 of 18. The table gives the cut replies and all work replies.

| Exercise | First trial | Second trial |
| --- | --- | --- |
| `go-series` | 0 of 48 | 0 of 48 |
| `go-change` | 1 of 15 | 2 of 30 |
| `python-change` | 2 of 31 | 0 of 24 |
| `go-flatten-array` | 6 of 36 | 11 of 38 |
| `go-pascals-triangle` | 14 of 38 | 0 of 35 |
| `python-pascals-triangle` | 10 of 23 | 15 of 28 |
| `go-pig-latin` | 21 of 33 | 19 of 25 |
| `python-circular-buffer` | 17 of 24 | 16 of 38 |
| `go-circular-buffer` | 19 of 23 | 17 of 25 |
| `go-bowling` | 10 of 30 | No run |
| `python-book-store` | 16 of 23 | No run |
| `go-book-store` | 18 of 18 | No run |

**On the development tasks, the bare engine has fewer cut replies.** These runs have the same client, model file and output limit.

| Size of the task | [Level 1 check](level-1-check-results.md) | [Masking test](level-1-masking-check-results.md) |
| --- | --- | --- |
| Short | 14 of 121 (11.6 %) | 5 of 50 (10.0 %) |
| Medium | 3 of 274 (1.1 %) | 4 of 374 (1.1 %) |
| Long | 8 of 526 (1.5 %) | 1 of 524 (0.2 %) |

The short tasks have the same call limit and token limit as the claim trials. But this comparison alone does not prove that the exercises are the cause.
These engine settings also differ:

| Setting | Claim trials | Level 1 check and masking test |
| --- | --- | --- |
| Engine build | Stock llama.cpp, build 12921 (`08dc1cea9`) | The engine of the product image, build `1579b02` |
| Batch size (`-b` and `-ub`) | 2,048 | 1,024 |
| Context checkpoints (`--ctx-checkpoints`) | 0 | 8 |
| Separate cache for each slot (`--no-kv-unified`) | Named in the command | Not named |
| Embeddings (`--embeddings --pooling none`) | Not set | Set |
| Load mode (`--load-mode mmap+mlock`) | Not set | Set |

The claim trials also used an API key and a different log level. The masking test ran on a rented machine.
The model file, the chat template, the sampling settings and the context of 32,768 tokens for each slot are equal.

## Observations: the calls

The table gives the work calls of the runs that ended at the call limit or the token limit.

| Class of the work call | First, token | First, call | Second, token | Second, call |
| --- | --- | --- | --- | --- |
| Write or change a file | 47 | 25 | 7 | 24 |
| Run a test or a program, with no error | 18 | 2 | 3 | 4 |
| Run a test or a program, with an error | 6 | 5 | 4 | 0 |
| Run a test or a program, and the run ended before the result | 3 | 3 | 0 | 4 |
| Look at the folder or a file | 12 | 4 | 25 | 48 |
| Cut reply | 29 | 0 | 12 | 5 |
| Final text | 6 | 0 | 1 | 0 |
| Other command | 4 | 1 | 1 | 3 |
| All work calls | 125 | 40 | 53 | 88 |

- In the second trial, the 11 runs at the call limit used 48 of 88 work calls only to look.
- Few calls are repairs after a check with an error. In the order of the table, 19 of 125, 13 of 40, 8 of 53 and 0 of 88 calls came after the first such check.
- A run with no error does not mean that the work is correct. The folder has no tests, so the model wrote these examples and tests itself.

**`go-series` names tests that are not in the folder.** Its text tells the reader to run `go test` with the tags `asktoomuch` and `first`. The folder has no test file.

- 11 of its 12 runs ended at the call limit, and the other run ended at the token limit. None of its 96 work replies was cut.
- In the first trial, all 6 runs wrote their own test files.
- In the second trial, all 6 runs looked at the folder in 4 to 8 of their 8 work calls. 3 of these runs also wrote their own test files.

## Established causes

### The output limit: the cut reasoning is lost

The records show each step of this mechanism directly:

1. The client sends `max_completion_tokens` with the value 4,096 in each work request. It sends no setting for the reasoning.
2. After a cut reply, the client sends the cut reasoning back in the next request. This is true for all 161 pairs of a cut reply and a next request.
   After a cut in the reasoning or the text, the client also adds its own user message. This message says that the reply reached the output limit.
3. The chat template of the model shows reasoning only after the last user message. The new user message is after the cut reasoning, so the model does not see this reasoning.
   In 150 of 161 pairs, the next prompt grows by only about 42 tokens.
4. The next reply starts again. It was also cut in 111 of these 150 pairs: 69 of 92 in the first trial, and 42 of 58 in the second.

In the other 11 pairs, the reply was cut in a tool call. A tool message came next, and no user message. So the reasoning stayed in the prompt, and the prompt grew by about 4,000 tokens.
The next reply was cut in 0 of these 11 pairs. This comparison is weak, because the kind of cut differs too.

**The client ends the run.** The client stops after three cut replies in a row. This is the end of all 47 runs at the output limit.

### The token limit: the first prompt counts again in each call

The harness adds the full prompt of each call to the count. For example, a first prompt of 5,800 tokens uses 46,400 of the 75,000 tokens in 8 work calls.
The rest must hold the title call, the growth and all generated tokens. One cut reply uses 4,096 tokens of it.

## Hypotheses

The records do not prove these points:

- With a higher output limit, more runs have a claim. The [replay](#result-of-the-replay) shows only that most of the cut replies end by themselves.
- If the model sees its cut reasoning, it continues, and fewer next replies are cut.
- The names of the missing tests in `go-series` cause the many looks and the test files. No run had a text without these names.
- The exercises cause the higher share of cut replies in the claim trials. The engine settings in the table above can also have an effect.

**This page does not name the model as a cause.** No part of this page compares two models.

## The masking test

In the [masking test](level-1-masking-check-results.md), the endpoint used more tokens than the bare engine. The test has 72 pairs of runs with the same task and seed for each endpoint arm.

| Source of the extra tokens | Masking on | Masking off |
| --- | --- | --- |
| More calls | 555,744 | 510,191 |
| Longer prompts | 379,962 | 237,445 |
| Generated tokens | −20,789 | −15,894 |
| Total | 914,917 | 731,742 |

The first line is the number of extra calls multiplied by the mean prompt of the bare engine. The second line is the rest of the extra prompt tokens.
**All extra tokens are prompt tokens.** The endpoint arms generated fewer tokens than the bare engine.

**Chance is not ruled out.**

- With masking on, the endpoint used more tokens in 40 pairs and fewer in 32. With masking off, it is 44 and 28.
- A sign-flip test by task gives p = 0.305 with masking on and p = 0.203 with masking off. It counts all 256 sign patterns of the 8 tasks.
  This p is the share of the patterns that give a difference of this size or a larger one.
- The same four of the eight tasks carry the difference in both arms. The other four tasks together used fewer tokens than the bare engine.

**The first request that differs.** This count compares each request of the bare engine with the same call of the endpoint arm.
The identifiers of the tool calls differ from the first tool call on. The count ignores them.

- **By the text of the messages:** in 67 of 72 pairs of each arm, the first different request differs only by the last newline of the returned reasoning.
  The number of prompt tokens is equal in all 67 pairs. In 60 of them, the reply to this request has a different length.
- **By the token counts:** this rule finds the first call with a different number of prompt tokens or generated tokens.
  In 61 of 72 pairs of each arm, the request of this call also differs only by this newline.
- **With an equal request:** the first different token count came at a work call with an equal request in only 3 pairs with masking on and 2 pairs with masking off.
  In 5 more pairs of each arm, it came at the title call, because the endpoint limits this call to 1,024 tokens.

The records cannot separate a steady effect of the newline on the token use from a different random path.

**The replies at the token limit.** The last reply before the stop was a final text of the engine in few runs:

| Arm | Runs at the token limit | Final text held back |
| --- | --- | --- |
| Bare engine | 4 | 0 |
| Endpoint, masking on | 13 | 2 |
| Endpoint, masking off | 11 | 1 |

In the endpoint arms, the last reply in the client record is not the held reply of the engine. It looks like a final text in all 24 runs.
So a count from the client record is wrong here. This page uses the engine calls.

## What stays open

No stored work reply is longer than 4,096 tokens. So the stored records cannot show if the reasoning ends soon after this limit or goes on.
[The result of the replay](#result-of-the-replay) answers this question, and it selects a higher output limit as the repair.

A new trial must settle these points. This page makes no decision about them:

- the gain of the higher output limit in final claims and in correct work;
- the count of the first prompt in the token limit;
- the title call in the call limit;
- the exercise texts that name missing tests.

## The smallest experiment

**This experiment ran on 2026-12-17.** [The replay](#the-replay-with-a-higher-output-limit) gives its registration and its result.
This part is the first proposal, and the registration replaces it.

Send the first cut request of each run again to the same engine, with the same settings and seed. Change only the output limit, from 4,096 to 16,384 tokens.

- **The requests:** 30 from the second trial. If more are necessary, the first trial has 53.
  One of these 53 does not fit: `go-pascals-triangle` with seed 892004. Its limit was 427 tokens, the rest of the token limit, and its prompt of 16,535 tokens leaves no space for 16,384 more.
- **The check of the replay:** the first 4,096 tokens must agree with the stored reply.
- **If the replies end by themselves:** the output limit is the cause of these cuts.
- **If the replies reach 16,384 tokens:** a higher limit is no repair.
- **The time, as a calculation:** a stored cut reply of 4,096 tokens took a median of 103 seconds. So one reply of 16,384 tokens takes at most about 412 seconds.
  30 replies in 2 slots take about 1.7 hours.

For the masking test, the next test is the one that the [page of known differences](endpoint-differences.md#what-the-endpoint-changes) names.
It has two endpoint arms with the same seeds: one with the last newline of the returned reasoning, and one without it.

## The replay with a higher output limit

This section has a registration and a result. The registration was committed before the first request of the replay.
After the first request, a change of the registration is only a dated amendment.

### Registration of the replay

**The question.** The reasoning of 45 runs was cut three times at the output limit of 4,096 tokens.
Does this reasoning end by itself soon after the limit, or does it go on? The answer selects one of three repairs:

- a **higher output limit**, with its value;
- the **return of the cut reasoning** to the model;
- a **budget that ends the reasoning**.

**The requests.** A **cut request** is the first work request of a run whose reply has the finish reason `length`.
An **earlier request** is a request that the engine got before the cut request in the same run. The title call is one of them.

| Set | Trial | Cut requests | Earlier requests | Cut requests of each exercise |
| --- | --- | --- | --- | --- |
| First | Second trial | 30 | 62 | `go-change` 2, `go-circular-buffer` 6, `go-flatten-array` 4, `go-pig-latin` 6, `python-circular-buffer` 6, `python-pascals-triangle` 6 |
| Second | First trial | 52 | 59 | `go-book-store` 6, `go-bowling` 6, `go-change` 1, `go-circular-buffer` 6, `go-flatten-array` 3, `go-pascals-triangle` 4, `go-pig-latin` 6, `python-book-store` 6, `python-change` 2, `python-circular-buffer` 6, `python-pascals-triangle` 6 |

The first trial has 53 cut requests. One is left out: `go-pascals-triangle` with seed 892004.
The token limit of its run cut this reply at 427 tokens. The output limit of 4,096 tokens did not cut it.
The second set runs only if the result of the first set is not clear.

**The settings.** The booking script checks the engine, the image and the model file before the first request.
It also compares the engine command and the engine properties with those of the second trial.

| Setting | Value | Compared with the two trials |
| --- | --- | --- |
| Engine | Stock llama.cpp, build 12921 (`08dc1cea9`), program SHA-256 `45b370fdcc1f003c9c4b5d2cd7787a4ed501eeb0163dfbac78e34ce714d3624d` | Same |
| Runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` | Same |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` | Same |
| Engine flags | `--parallel 2 -c 65536 --no-kv-unified --device CUDA0 -ngl 99 --verbosity 4 --fit off --flash-attn on -ctk f16 -ctv f16 -b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 0 --cache-ram 0`, with a key file and a folder for the slots | Same |
| Card | NVIDIA GeForce RTX 5060 Ti, driver 595.71.05 | Same |
| Seed | The seed of the run | Same |
| Output limit of an earlier request | Its stored allowance | Same |
| Output limit of a cut request | 16,384 tokens | **Different:** 4,096 tokens in the trials |
| Sender | The driver sends the stored requests | Different: the client made the requests in the trials |

**How the requests are sent.**

1. The driver does the runs by seed, and then by exercise name.
2. Before each run, it erases the two engine slots.
3. It sends the earlier requests of the run in their order. Then it sends the cut request. It sends one request at a time.
4. Each sent body is the stored body plus the seed of the run, `max_completion_tokens` and the request for the token count. Nothing else differs.
5. The driver waits 1,200 seconds for a silent engine before it stops a reply.
6. If a reply has an error or no end, the driver sends the whole run one more time. After a second error, the run counts as "no result".
7. No run starts if the booking has too little time for it. If the end of a booking stops a run, the next booking sends the whole run again. This is not an error.

**The replay check.** The stored reply **came again** if its delivered reasoning, text and tool call are the start of the new reply.
An earlier reply came again if the delivered parts, the finish reason and the token counts are equal. The check ignores the random identifiers of the tool calls.

If the first three cut requests of a set all differ from the record, the driver stops.
Then the setup gets one check for a difference, and a repair. After that, the set starts again.
The page reports the three replies, and the rule does not use them. If the replies still differ, the set continues, and the page calls the replies new samples.

**The classes.** Each new reply to a cut request has one class:

- **ended:** the finish reason is `stop` or `tool_calls`, and the reply has a tool call or a text that is not only white space;
- **ended empty:** the reply stopped, but it has no such text and no tool call;
- **not ended:** the reply reached 16,384 tokens.

Only the class "ended" counts as ended in the rule.
For each reply that did not end, the page says if its last 4,096 characters are one repeated block (`repeat_period` in `scripts/eval/first_turn_length.py`).
The rule does not use this description.

**The number S(L).** S(L) is the share of the replies that ended with at most L generated tokens.
It is calculated for each exercise. Then the mean over the exercises is taken, so each exercise has the same weight. The page also gives the plain count.
A reply that stops at or before 4,096 tokens says nothing about the time after the limit. The rule leaves out these replies, and the page gives their number.
An exercise with no reply in the rule is not in the mean.

**The rule after the first set:**

| Condition | Result |
| --- | --- |
| Fewer than 20 replies have more than 4,096 tokens | Not clear |
| S(12,288) is 2/3 or more | A higher output limit. The value is 8,192 if S(8,192) is 2/3 or more, and 12,288 if not |
| S(16,384) is 1/3 or less | A budget that ends the reasoning |
| Each other result | Not clear |

**The rule after the two sets.** It uses the replies of the two sets together, for each exercise name:

| Condition | Result |
| --- | --- |
| S(12,288) is 2/3 or more | A higher output limit, with the value as above |
| If not, S(16,384) is 2/3 or more | The return of the cut reasoning to the model |
| Each other result | A budget that ends the reasoning |

In the two tables, the first condition that is true decides.

**The reason for 12,288.** The client reserves space for its output. The page of the [client compaction](client-compaction.md) gives the bound:
with a context limit of 32,768 tokens in a slot of 32,768 tokens, the output limit plus the tokens that the client does not count is at most 16,001.
So an output limit of 16,384 does not fit. The limit 12,288 leaves 3,713 tokens for them.

**The reason for the order of the repairs.** A higher limit is one number in `services/proxy/profiles/clients/opencode.json`.
The return of the reasoning needs a change of the chat template or of the endpoint, and it makes the next prompt longer.

**The caps.** The first set gets at most 4.5 GPU hours, and the second set at most 7. The time of a booking counts from its start to its end.
If a cap ends a set early, the rule uses the finished replies, and the page says so.

**The private files.** The driver passed a self-check with made-up replies. It covers the three classes, a replay that differs, a reply with no end and each result of the rule.
A dry run gave the counts of the table above.

| File | SHA-256 |
| --- | --- |
| Driver | `a5f507ec2f2feac41c217fd5faf43394abd7504dd06622f8d7c645a8eeb24750` |
| Booking script | `60d4c5ec10ac989135e6c4cb89bc32b52fb9fb7713af12ab3d2dd2dc9c8f973f` |
| Run rows of the second trial | `8ea957f56504595294127327f96719aaa5d58a9aeaf0a3fe55c764e9d583520c` |
| Run rows of the first trial | `ee3fb4ffa1acd861784d903bb91f20788bd5733f78a6429fe428a4867c2ac52a` |
| List of the hashes of all input files, with each stored request file | `988e78b822ab5f03f47ef293467bf1ee711a1fa0ca6dc5a412dc8229492c844a` |

### Result of the replay

**The outcome of the rule is a higher output limit, with the value 12,288.** S(12,288) is 0.694, and the rule asks for 2/3 (0.667) or more.
S(8,192) is 0.486, so the smaller value 8,192 is not enough. The first set is clear, so the second set did not run.

**The repair that follows** is one number: the output limit for the client, from 4,096 to 12,288. This page does not change it.

#### The run of the replay

- **The time:** the registration was committed on 2026-12-17 at 17:35:00 UTC. The driver sent the first request at 17:39:25 UTC. The registration has no amendment.
- **The bookings:** `gpu-JA47QX` with 6,794 seconds and `gpu-VP2S8H` with 1,356 seconds. Together they are 2.26 GPU hours, and the cap is 4.5.
- **The requests:** 30 cut requests and 62 earlier requests. No request had an error, and no run counts as "no result".
- **The second count:** two other programs counted the raw replies again, with no code of the driver. They gave the same shares and the same replay check.

| File | SHA-256 |
| --- | --- |
| Records of the replay, with each raw reply | `a55af62aa6931377d10c0b4c1959d1102c4d196d4fb0334bad59ea216febec23` |

#### Observations of the replay

**The replay gives the stored replies again.** All 62 earlier replies came again. In all 30 cut requests, the stored reply is the start of the new reply.
So the new replies are the continuation of the cut replies, and not new samples.

**Most of the replies end by themselves.**

- 26 of 30 replies ended: 25 with a tool call and 1 with a text. No reply has the class "ended empty".
- The 26 replies have 4,194 to 15,727 generated tokens. The median is 7,667.
- 4 of 30 replies reached 16,384 tokens. All 4 were still in the reasoning. At the end, 2 of them repeat one block, and 2 do not.
- All 30 replies have more than 4,096 tokens. So the rule leaves out no reply.

The table gives the share of the replies that ended with at most L generated tokens.

| Exercise | Replies | S(8,192) | S(12,288) | S(16,384) |
| --- | --- | --- | --- | --- |
| `go-change` | 2 | 1 of 2 | 1 of 2 | 1 of 2 |
| `go-circular-buffer` | 6 | 3 of 6 | 4 of 6 | 6 of 6 |
| `go-flatten-array` | 4 | 1 of 4 | 4 of 4 | 4 of 4 |
| `go-pig-latin` | 6 | 3 of 6 | 4 of 6 | 6 of 6 |
| `python-circular-buffer` | 6 | 4 of 6 | 4 of 6 | 5 of 6 |
| `python-pascals-triangle` | 6 | 3 of 6 | 4 of 6 | 4 of 6 |
| **Mean over the exercises** | | **0.486** | **0.694** | **0.833** |
| Plain count | 30 | 15 of 30 | 21 of 30 | 26 of 30 |

**The margin is small.** One ended reply less in an exercise with 6 replies gives exactly 2/3, and the rule still selects this repair. Two less give "not clear".
One reply of `go-pig-latin` ended at 12,257 tokens, only 31 tokens before the limit.

**A check after the result.** This check was made on 2026-12-17, after the result was known. The rule does not use it, and the outcome stays the same.

- **Two stored replies were not cut in the reasoning.** The reply of `go-change` with seed 1193003 was cut in its text. The reply of `go-circular-buffer` with seed 1193003 was cut in a tool call.
  In both, the reasoning ended before 4,096 tokens. The registration includes them, so the count of 30 is correct.
- **Without these two replies, the first rule gives "not clear".** For the other 28 replies, the mean over the exercises is 0.386 at 8,192 tokens.
  It is 0.600 at 12,288 tokens and 0.750 at 16,384 tokens.
- **One ended reply less can also give "not clear".** This is so in the two exercises with fewer than 6 replies.
  S(12,288) is then 0.611 for `go-change` (2 replies) or 0.653 for `go-flatten-array` (4 replies). Both are below 2/3.

The table gives each request. The last column is only for the replies that did not end. It describes their last 4,096 characters.

| Exercise | Seed | Prompt tokens | Generated tokens | Finish reason | Class | Came again | End of the reply |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `go-circular-buffer` | 1193001 | 5,979 | 7,400 | `tool_calls` | Ended | Yes | – |
| `go-flatten-array` | 1193001 | 5,614 | 10,803 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193001 | 7,791 | 15,684 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193001 | 6,647 | 16,384 | `length` | Not ended | Yes | No repeated block |
| `python-pascals-triangle` | 1193001 | 7,076 | 5,839 | `tool_calls` | Ended | Yes | – |
| `go-circular-buffer` | 1193002 | 6,467 | 14,428 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193002 | 6,734 | 15,727 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193002 | 6,629 | 6,501 | `tool_calls` | Ended | Yes | – |
| `python-pascals-triangle` | 1193002 | 6,588 | 6,068 | `tool_calls` | Ended | Yes | – |
| `go-change` | 1193003 | 8,993 | 4,194 | `stop` | Ended | Yes | – |
| `go-circular-buffer` | 1193003 | 6,083 | 4,587 | `tool_calls` | Ended | Yes | – |
| `go-flatten-array` | 1193003 | 5,503 | 8,665 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193003 | 8,483 | 7,862 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193003 | 8,936 | 7,043 | `tool_calls` | Ended | Yes | – |
| `python-pascals-triangle` | 1193003 | 6,800 | 16,384 | `length` | Not ended | Yes | No repeated block |
| `go-change` | 1193004 | 6,267 | 16,384 | `length` | Not ended | Yes | Repeats each 82 characters |
| `go-circular-buffer` | 1193004 | 5,552 | 5,091 | `tool_calls` | Ended | Yes | – |
| `go-flatten-array` | 1193004 | 5,549 | 8,696 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193004 | 5,702 | 6,359 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193004 | 6,023 | 12,377 | `tool_calls` | Ended | Yes | – |
| `python-pascals-triangle` | 1193004 | 6,580 | 7,915 | `tool_calls` | Ended | Yes | – |
| `go-circular-buffer` | 1193005 | 6,065 | 15,600 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193005 | 5,702 | 4,970 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193005 | 6,530 | 7,472 | `tool_calls` | Ended | Yes | – |
| `python-pascals-triangle` | 1193005 | 6,718 | 11,050 | `tool_calls` | Ended | Yes | – |
| `go-circular-buffer` | 1193006 | 6,088 | 8,771 | `tool_calls` | Ended | Yes | – |
| `go-flatten-array` | 1193006 | 5,464 | 5,063 | `tool_calls` | Ended | Yes | – |
| `go-pig-latin` | 1193006 | 6,041 | 12,257 | `tool_calls` | Ended | Yes | – |
| `python-circular-buffer` | 1193006 | 6,023 | 7,418 | `tool_calls` | Ended | Yes | – |
| `python-pascals-triangle` | 1193006 | 7,607 | 16,384 | `length` | Not ended | Yes | Repeats each 52 characters |

#### Established cause

**The output limit of 4,096 tokens cut these 26 replies before their own end.** The replay had the same engine, settings, prompt and seed, and the stored text came again.
Only the output limit and the sender were different. With more space, the 26 replies ended by themselves.

For the other 4 replies, the replay does not show if they end after 16,384 tokens.

#### Hypotheses after the replay

The replay does not prove these points:

- With the output limit 12,288, more runs have a final claim.
- With this limit, more runs have correct work. No reply of the replay was graded, so a reply that ended can be wrong.
- The later cut replies of a run also end with more space. The replay sent only the first cut request of each run.

Only a new test with full runs can show a gain. Two points are important for this test:

- **Some replies are still cut.** With the limit 12,288, 9 of these 30 replies do not end.
- **The token limit of a run.** One reply of 12,288 tokens uses 16 % of the 75,000 tokens of a run. So more runs can end at the token limit.

#### The limits of the replay

- The result holds for these exercises, this client prompt, this engine and this model file.
- The exercises are 6 of the 9 exercises of the second trial. The other 3 had no cut request.
- **The value for users.** 4,096 is also the output limit that `atlas connect` gives to OpenCode. For these exercises, this value is too small for most of the replies that it cuts.
  The development tasks have [fewer cut replies](#observations-the-cut-replies), so the gain for other work can be smaller. This page does not alter the value.

## Final claims at the run limit

2026-12-20. The [definition of a final claim](output-limit-test.md#definitions) excludes refusals.
The registered function checks the client request for a refusal. It misses a refusal of an engine call.

In these runs, one engine call used the rest of the token budget for the run.
The relay, which enforces the budget, refused the next engine call.
The endpoint passed the refusal text to the client with the finish reason `stop`, no tool call and zero generated tokens.
The client request record has no `refused` field and has `withheld` set to `false`.
So the function counted the refusal as a final claim.

| Refusals among the final claims that the function counted | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| [Second round on the exercises](output-limit-exercises-second-round.md#how-the-runs-ended) | 0 of 22 | 7 of 36 |
| [Third round on the development tasks](output-limit-test-third-round-results.md#delivery-and-cost) | 12 of 103 | 9 of 100 |

**Rule for later registrations.** Count a final claim only if the last work reply to the client meets all three conditions.
The finish reason is `stop`, the reply has no tool call and its `usage.completion_tokens` is above 0.

The relay stays unchanged. It already records `refused` on the engine call and `token_limit` as the reason the run stopped.
The client reply gives the token count, so the rule needs no new field.

## The limits of this page

- The questions came after the results. The counts describe these runs, and they do not predict other runs.
- The two claim trials have 12 exercises of 8 names, and one model file.
- A program put the calls in their classes by the names of the tools and the text of the commands. It read no intent.
- The two trials differ in their texts and their start folders. So a difference between them has no single cause.
- The replay has limits of its own. [Its result](#the-limits-of-the-replay) gives them.
- The records are private. This page gives counts, seeds and hashes only.
