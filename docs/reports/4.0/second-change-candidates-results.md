# Results: more candidates for the second change of a run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-19 (UTC). Board item GF-1273. Part 3a, section 3a.4, and Part 5, section 5.7 of the 4.0 plan.
This page gives the result of the registered test. [Registration](second-change-candidates.md)

**Result: line 1 of the decision table, for each kind of task.**
**Recommendation: no more candidates at the second change. The third OptiLLM experiment stops with this result.**

| Kind of task | Decided requests | Headroom with three new candidates | 95% interval | Selector that works | Line of the decision table |
| --- | ---: | ---: | --- | --- | --- |
| 24 first tasks | 116 of 121 | 2.6% (3 requests) | 0.0% to 5.7% | none | 1: the headroom is below 1 in 10 |
| 12 new tasks | 30 of 32 | 10.0% (3 requests) | 0.0% to 20.7% | none | 1: the lower bound is not above the first-change value 5.6% |

These are the rules of the [registration](second-change-candidates.md#decision-table):

- **Comparison rule, 24 first tasks.** The headroom 2.6% is below 1 in 10, and its lower bound 0.0% is not above 1.4%.
  So the headroom is not larger than at the first change.
- **Comparison rule, 12 new tasks.** The headroom is 10.0%, which is 1 in 10. But its lower bound 0.0% is not above 5.6%.
  So the headroom is not larger than at the first change.
- **Baseline, 24 first tasks.** For the same generated tokens, a second full try gives +3.9%. The candidates give +1.3% (estimate) and +2.6% (upper limit).
  The baseline gives more than the candidates. So this page does not recommend candidates for this kind.
- **Baseline, 12 new tasks.** For the same generated tokens, a second full try gives +4.9%. The candidates give +6.2% (estimate) and +10.0% (upper limit).
  Here the baseline does not give more. Line 1 applies all the same, because the headroom is not larger.
- **Guard of 5%.** The candidates used more GPU seconds for each 1,000 generated tokens than the full runs: 32.6% more on the first tasks and 20.7% more on the new tasks.
  So the compute was not equal. The cause is the prompt time: see [Uncertainty](#uncertainty). The guard does not change the line.
- **Kinds.** Both kinds give the same line. So the recommendation is the same for each kind.
- **No result.** Each kind has a result. 5 of 121 and 2 of 32 requests are not decided. The limit is 1 in 10.

**Effect.** The result is evidence for a decision of Isaac. It changes no switch and no activation rule. The candidate step stays off.

The registration and [the first-change test](first-change-candidates.md) define the terms of this page: candidate, good, better, headroom, selector, not decided, works and the classes.
"Main grade" is the grade after the change and one run of the changed file. "Second grade" is the grade of the change alone.

## Gains

**Observations**

- **24 first tasks.** In 3 of 116 decided requests, a new candidate is good and candidate 0 is not (headroom 2.6%).
  The first new candidate already gives all 3. The second and the third new candidates add none.
  No selector without hidden facts took one of them. Largest group, V3 as it is and the simulated client trial each recovered 0.0%.
- **12 new tasks.** In 3 of 30 decided requests, a new candidate is better than candidate 0 (headroom 10.0%).
  The first new candidate gives 2 of them (6.7%). The second gives 1 more, and the third adds none.
  Largest group, V3 as it is and the simulated client trial each recovered 0.0% and harmed 0.0%.
- **Second grade, 24 first tasks.** The headroom of the change alone is 2.6% with three new candidates.
  Largest group recovered 2 requests (1.7%) and harmed none. It closes 66.7% of the gap, but the lower bound of its difference is +0.0%.
  So it does not work by the registered rule. The decision table uses the main grade.
- **Second grade, 12 new tasks.** It gives the same numbers as the main grade, as in the first-change test.
- **Arms b and c alone.** On 69 requests of the first tasks, the headroom is 2.9% (interval 0.0% to 6.8%). All 30 decided requests of the new tasks are from arm b.
  This number decides nothing.
- A perfect choice with the same generated tokens gives at most +2.6% delivered runs on the first tasks and at most +10.0% on the new tasks.

## Regressions

**Observations**

- **Random choice.** It harms in both kinds: difference −23.7% on the first tasks (interval −34.9% to −13.4%) and −15.0% on the new tasks (interval −26.9% to −2.1%).
  Random is a comparison value. The product cannot use a mean as a choice.
- **Simulated client trial, 24 first tasks.** It harmed 1 request (0.9%) and recovered none. Its difference is −0.9% (interval −2.1% to +0.0%).
  In the second grade, it harmed 2 requests (1.7%).
- **New candidates that are not good.** On the first tasks, 163 of 348 new candidates have no change, 3 edits do not fit the file and 3 stopped at the output limit.
  On the new tasks, 21 of 90 have no change and 3 stopped at the output limit.
- **Cost.** Three new candidates add a mean of 2,159 generated tokens and 68.9 GPU seconds to a request of the first tasks.
  A full run takes 7,684 generated tokens and 184.9 GPU seconds. On the new tasks, the candidates add 3,093 tokens and 88.1 GPU seconds, and a full run takes 10,479 tokens and 247.2 GPU seconds.
- **Delivered tasks for each GPU hour, estimate.** On the first tasks, the value falls from 10.71 (stored runs) to between 6.16 and 7.98 with candidates.
  On the new tasks, it falls from 6.07 to between 3.48 and 5.14. This is an estimate and no measurement.

## Uncertainty

- **Few requests.** The headroom rests on 3 requests in each kind of task.
- **New tasks.** The 95% interval of the headroom is 0.0% to 20.7%. Its upper bound is above 1 in 10 and above 5.6%.
  So this test cannot exclude a larger headroom on the new tasks, and it cannot show one. On the first tasks, the upper bound is 5.7%, below 1 in 10.
- **Selected set.** The input holds only runs whose first change was not good. The same runs gave the idea of this test.
  So a result of this test is no independent proof. See [the input is a selected set](second-change-candidates.md#the-input-is-a-selected-set).
- **Requests that are not decided.** In 7 requests, the edit of candidate 0 does not fit the rebuilt file: 5 on the first tasks and 2 on the new tasks.
  The cause is not known. Two causes are possible: the stored edit did not fit the stored file either, or the rebuilt folder differs from the stored folder.
  This test did not separate the two causes. These requests are not in the shares.
- **Guard of 5%: the cause.** A separate count of the engine times after `score` gives this split. It reads only the engine times of the model calls:

  | Kind of task | Calls | Prompt seconds for each 1,000 generated tokens | Generation seconds for each 1,000 generated tokens | New prompt tokens for each generated token | Cached prompt tokens for each generated token |
  | --- | --- | ---: | ---: | ---: | ---: |
  | 24 first tasks | Candidates | 9.80 | 22.12 | 15.61 | 0.00 |
  | 24 first tasks | Full runs | 2.20 | 21.87 | 2.34 | 15.00 |
  | 12 new tasks | Candidates | 6.42 | 22.05 | 10.14 | 0.00 |
  | 12 new tasks | Full runs | 1.70 | 21.89 | 1.72 | 20.28 |

  **Observation.** The generation time is equal within 1.2%. All of the difference is in the prompt time.
  **Established cause.** `run` erased the slots before each call, as the registration says. So each candidate read its full prompt with no cached token.
  The stored full runs used the cached prompt of their earlier calls.
  For the same GPU seconds, the second full try gives about +3.9% × 31.92 / 24.07 = +5.2% on the first tasks. This is still above the upper limit of the candidates, +2.6%.
  On the new tasks, it gives about +4.9% × 28.47 / 23.59 = +5.9%. This is below the estimate of the candidates, +6.2%.
  **Hypothesis, not tested.** In a product, the candidates of one request could use the cached prompt. Their prompt time would then be smaller.
- **The estimate is probably too high.** An easy task gives both a good change and a delivery. See [the first-change test](first-change-candidates.md#cost-and-baseline).
- **What the test does not show.** It does not show why a second change is good or not good. It does not test candidates at a third change, other selectors or other seeds.

## Start condition

| Item | Value |
| --- | --- |
| Commit of all steps | `e8acc73b43fdf2b4b5d490b97abd12971002ef77`, the first commit of this test. One copy of this commit on the development server ran each step |
| SHA-256 of the program | `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac`, the same at registration and after `score` |
| SHA-256 of the first-change program | `0b1e93cc9543f1c266dce5216aa98bd8952a664036ba2f840a2ba4d3efd1ba8a`, not changed |
| Counts before the first scored call | Commit `bb43c22f` at 09:32:18 UTC on 2026-12-19. The first scored call started at 10:22:50 UTC |

**Hashes.** `select`, `rebuild`, `control` and `score` checked the SHA-256 of the six inputs. All agreed.

| Input | SHA-256 of `runs.jsonl` |
| --- | --- |
| Level 1 check, arm a | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Level 1 check, arm b | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| Masking test, arm a | `9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df` |
| Masking test, arm b | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| Masking test, arm c | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |
| Count on the 12 new tasks, arm b | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

The start check of each booking compared these values before the engine started. The first check passed at 10:21:40 UTC on 2026-12-19.

| File | SHA-256 |
| --- | --- |
| Manifest of the requests | `1379af933fad8d73bae8a79e0afff4a4286a399ee1fd2a1865d6533a560edbdd` |
| Control file | `45c067c3b03d3f8591399fb0e4b6c160f4ae30367db1c0f8d73b21251c4fbc84` |
| `suite.json` | `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

| Part | Image ID |
| --- | --- |
| Engine | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Client | `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| V3 image, the container of `choose` | `sha256:e2f579c33c91785d7586c2c9d9db9e0b744d2238000580630e961f578cdd1e75`, entry 18 of the [registered artifacts](registered-artifacts.md) |

**Seed scan.** The scan ran at 09:29:56 UTC, before the first scored call. It read each `runs.jsonl` file of the development server that the test user can read: 297 files.
It found 0 lines that do not parse and 0 runs with the seed 1273001, 1273002, 1273003 or 1273999. It could not open 75 system folders. No `runs.jsonl` file was unreadable.

**Self-check.** `--self-check` passed two times before the first scored call:

| Where | Python | Parser packages | Shell step | Time (UTC) |
| --- | --- | --- | --- | --- |
| Virtual environment on the development server | 3.9.25 | tree-sitter 0.23.2, tree-sitter-python 0.23.6, tree-sitter-html 0.23.2, tree-sitter-javascript 0.23.1 | ran | 09:20:57 |
| V3 image | 3.13.18 | tree-sitter 0.26.0, tree-sitter-python 0.25.0, tree-sitter-html 0.23.2, tree-sitter-javascript 0.25.0, tree-sitter-go 0.25.0, tree-sitter-typescript 0.23.2 | skipped: no docker in the image | 09:21:05 |

The image gave only Python and the parser packages. The V3 code came from the copy of the commit of all steps.
There, `parse_check.py` and `vetoes.py` are the same as at the registered commit `46b42dfb9a155df96d7876eb41f5db3ac70b6a8a`.

**Proof calls.** Two proof calls with seed 1273999 started at 10:21:45 and 10:22:03 UTC, in a separate file. Both gave the status 200 and the engine times. They are not scored and are in no table.

**Settings.** The settings check of [the first-change test](first-change-candidates-results.md#start-condition) passed in each booking.
It compared the engine build `b1-1579b02`, the image, the flags `-c 65536`, two slots of 32,768 tokens, batch and microbatch 1,024, eight context checkpoints, slot saving on, `LLAMA_ARG_CACHE_RAM=0`, the memory limit 10 GiB, no API key, the alias `default` and no control vector.
The engine container did not reach its memory limit in either booking.

**Bookings.** Both bookings ran on the development server, with the card NVIDIA GeForce RTX 5060 Ti and the driver 595.71.05. No rented machine was used.

| Booking | Start (UTC) | End (UTC) | Booked minutes | Calls closed at its end |
| --- | --- | --- | ---: | --- |
| gpu-3W8CCC | 2026-12-19 10:21:23 | 2026-12-19 12:03:53 | 120 | 254 of 438 |
| gpu-AT4436 | 2026-12-19 15:43:44 | 2026-12-19 17:01:08 | 120 | 438 of 438 |
| Together | | | 240 | |

The booked minutes together are 240. The limit is 480. The first booking also held the checks and the two proof calls.

## Order and completeness

- The second booking printed `calls closed: 438 of 438` at 17:01:08 UTC. The last scored call started at 17:00:43 UTC. `apply` started at 17:03:26 UTC.
- There were 440 model calls: 2 proof calls and 438 scored calls. All gave the status 200. No call needed a repeat, and there was no engine error.
  Each of the 146 decided requests got one call for each of the 3 seeds. All 153 request bodies are different. `rebuild` and `control` made no model call.
- `apply` made all 584 rows and copies in one run, from 17:03:26 to 17:08:16 UTC: one row for candidate 0 and three for the new candidates of each decided request.
  It counted: change 391, no change 184, edit does not fit 3, refused path 0, output limit 6, engine error 0. No row or copy was removed by hand.
- `choose` ran in the V3 image from 17:08:30 to 17:08:34 UTC. It saved 146 choices.
  The SHA-256 of `choices.jsonl` is `cd48587e1e09e96ddb4acfefaf4479b2569476546c13d4461b2d35c0c5795719`.
- `grade` ran from 17:08:38 to 17:16:05 UTC, after the print of `choose`. It graded 782 saved states: two for each of the 391 rows with a change. No grade has a grader error.
- `score` ran one time, from 17:16:42 to 17:17:01 UTC. Its output is saved on the development server. The SHA-256 of that output is `3a55515fc7208a33f7caa2561f02cd1843e3597a84a054054145b54a800a70bd`.
- After `score`, the session counted the engine times for the [guard](#uncertainty) and made the list of the private files.
- No selector, seed set or candidate was added after the first scored call, and no candidate was repaired. The program did not change.

## Measures of the 24 first tasks

The tables are the output of `score` for this kind, with no change.

- Requests: 121. Not decided: 5.
- Control classes: agrees 116, check differs 0, met differs 0, grader error 0, no change 0, edit does not fit 5, refused path 0, output limit 0.
- New candidates: change 179, no change 163, edit does not fit 3, refused path 0, output limit 3, engine error 0.
- Model calls: 348, with no engine times: 0. Prompt tokens: 3,909,456. Wall-clock seconds: 8,008.

**Main grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 62.1% | 2.6% | 0.0% | 5.7% |
| 2 | 62.1% | 2.6% | 0.0% | 5.7% |
| 3 | 62.1% | 2.6% | 0.0% | 5.7% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 59.5% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 35.8% | 0.9% | 24.6% | -23.7% | -34.9% | -13.4% | -916.7% | no |
| largest group | 59.5% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| V3 as it is | 59.5% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 58.6% | 0.0% | 0.9% | -0.9% | -2.1% | +0.0% | -33.3% | no |

Comparison line: headroom larger than at the first change (1.4%): no.

**Second grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 43.1% | 1.7% | 0.0% | 4.2% |
| 2 | 44.0% | 2.6% | 0.0% | 6.3% |
| 3 | 44.0% | 2.6% | 0.0% | 6.3% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 41.4% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 23.7% | 1.3% | 19.0% | -17.7% | -30.8% | -7.7% | -683.3% | no |
| largest group | 43.1% | 1.7% | 0.0% | +1.7% | +0.0% | +4.2% | 66.7% | no |
| V3 as it is | 41.4% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 39.7% | 0.0% | 1.7% | -1.7% | -4.2% | +0.0% | -66.7% | no |

Arms b and c alone: 69 requests, headroom 2.9%, interval 0.0% to 6.8%.

**Cost and baseline**

| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |
| --- | ---: | ---: | ---: |
| Three new candidates, mean of a request | 2159 | 68.9 | 31.92 |
| A full run, mean | 7684 | 184.9 | 24.07 |

| Gain in delivered tasks with a perfect choice and the same generated tokens | Share of runs |
| --- | ---: |
| Candidates, estimate | +1.3% |
| Candidates, upper limit: each better candidate delivers | +2.6% |
| Second full try | +3.9% |

| Delivered tasks for each GPU hour, estimate | Value |
| --- | ---: |
| Stored runs | 10.71 |
| Second full try, perfect choice | 6.70 |
| Candidates, perfect choice | 7.98 |
| Candidates, random | 6.16 |
| Candidates, largest group | 7.80 |
| Candidates, V3 as it is | 7.80 |
| Candidates, simulated client trial | 7.74 |

**These values for each GPU hour are an estimate and no measurement.** In this table, the second full try costs one more full run. The gain table above compares at the same generated tokens.

**Decision line, 24 first tasks:** line 1. The headroom is not larger than at the first change. No more candidates at the second change.

## Measures of the 12 new tasks

The tables are the output of `score` for this kind, with no change.

- Requests: 32. Not decided: 2.
- Control classes: agrees 30, check differs 0, met differs 0, grader error 0, no change 0, edit does not fit 2, refused path 0, output limit 0.
- New candidates: change 66, no change 21, edit does not fit 0, refused path 0, output limit 3, engine error 0.
- Model calls: 90, with no engine times: 0. Prompt tokens: 940,455. Wall-clock seconds: 2,645.

**Main grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 56.7% | 6.7% | 0.0% | 16.1% |
| 2 | 56.7% | 10.0% | 0.0% | 20.7% |
| 3 | 56.7% | 10.0% | 0.0% | 20.7% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 5.0% | 5.0% | 20.0% | -15.0% | -26.9% | -2.1% | -150.0% | no |
| largest group | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| V3 as it is | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |

Comparison line: headroom larger than at the first change (5.6%): no.

**Second grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 56.7% | 6.7% | 0.0% | 16.1% |
| 2 | 56.7% | 10.0% | 0.0% | 20.7% |
| 3 | 56.7% | 10.0% | 0.0% | 20.7% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 5.0% | 5.0% | 20.0% | -15.0% | -26.9% | -2.1% | -150.0% | no |
| largest group | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| V3 as it is | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |

Arms b and c alone: 30 requests, headroom 10.0%, interval 0.0% to 20.7%.

**Cost and baseline**

| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |
| --- | ---: | ---: | ---: |
| Three new candidates, mean of a request | 3093 | 88.1 | 28.47 |
| A full run, mean | 10479 | 247.2 | 23.59 |

| Gain in delivered tasks with a perfect choice and the same generated tokens | Share of runs |
| --- | ---: |
| Candidates, estimate | +6.2% |
| Candidates, upper limit: each better candidate delivers | +10.0% |
| Second full try | +4.9% |

| Delivered tasks for each GPU hour, estimate | Value |
| --- | ---: |
| Stored runs | 6.07 |
| Second full try, perfect choice | 4.25 |
| Candidates, perfect choice | 5.14 |
| Candidates, random | 3.48 |
| Candidates, largest group | 4.47 |
| Candidates, V3 as it is | 4.47 |
| Candidates, simulated client trial | 4.47 |

**These values for each GPU hour are an estimate and no measurement.**

For the new tasks, "correct" is the share of requests where the selector took a candidate that is better than candidate 0. So the value of "first" is always 0.0%.

**Decision line, 12 new tasks:** line 1. The headroom is not larger than at the first change. No more candidates at the second change.

## Parts of ATLAS

The [pipeline inventory](pipeline-inventory.md) names all parts that are on, off and not built. In this test:

- No endpoint was in the path. The program sent each request body directly to the stock engine.
- The candidate step is off. This test did not change its switch `ATLAS_CANDIDATES`.
- The V3 checks ran only as a selector of the test program, outside the product: the parse check, the structural check and the call-graph check.
- Not built: the evidence request to the client and the trial of a candidate by the client. The simulated client trial is a selector of the test program.

## Faults

- **Cached Python files in the copies of this test.** The private folder of this test holds 643 `__pycache__` folders: 90 in the rebuilt folders and 553 in the copies.
  All their files are dated 2026-12-19. The test program itself ran with `python3 -B`.
  So the Python commands in the containers wrote them: the shell commands that `rebuild` ran again, and the runs of the changed files and the tests. Effect on the stored records: none. The stored input folders hold 197 `__pycache__` folders from 2026-12-16 and 2026-12-17.
  No file in them is newer than the copy of the commit of this test.
  Effect on the grades: probably none. Python uses a cached file only when its source has the same time and size, and each change wrote its file hours after `rebuild`.
- **Seven requests are not decided.** See [Uncertainty](#uncertainty). They are below the limit of 1 in 10, and no correction of the rebuild was made.
- The test program had no other fault in this test. There was no engine error and no grader error.

## What this session read before `score`

The build session is the Claude Code session of board item GF-1273.

- Before commit 1, it ran small count programs on the stored records to write `select`. They printed only field names, kinds, counts, token limits and tool names.
  The [registration](second-change-candidates.md#what-was-known-before) gives what they found.
- Before `choose`, it read no grade. `grade` refuses to start before all replies and all choices are saved.
- During `run`, it read the count of closed calls, the status of the calls, the count of repeated calls, the mean time of a call and the engine times of the proof calls.
- It read the printed output of `select`, `rebuild`, `control`, `apply`, `choose` and `grade`: counts and SHA-256 values.
- Before `choose`, it counted the engine times and the delivered runs of each stored input, to check that `score` could read them.
  These are facts of the stored runs, not a grade of this test. `choose` ran the fixed program, so these counts could not change a choice.
- It read no reply text, no request text, no file text and no check output.

## Limits of this test

The [registration](second-change-candidates.md#limits-of-this-test) gives the limits. In short:

- The input is a selected set, from the same runs that gave the idea.
- The test measures the second change only. It does not continue a run after the change, and it does not measure a third change.
- The simulated client trial is a simulation by the test program. ATLAS itself ran no code of the model.
- The new replies start with erased slots and no cached prompt. A stored reply could start with an earlier prompt in its slot.
- The tasks are the development tasks, and the model is one model. The result is no proof for other tasks or other models.

## Private records

The private folder of the test on the development server holds the manifest, the replies, the copies, the choices, the grades, the output of `score` and the logs of the steps.
The repository omits them, because they hold text of a private suite.

The folder holds 20,482 files. The file `files.sha256` gives the SHA-256 of each other file. Its SHA-256 is `cddde08ae4bd77b9a4bdacd8beac9436264c346e8f82509448144c0d68cb1b1e`.
The names of the files in the copies and in the rebuilt folders come from the private suite. So this page gives each of these folders as one row.
The SHA-256 of a folder row is the SHA-256 of its lines in `files.sha256`.

| File or folder | Files | SHA-256 |
| --- | ---: | --- |
| `steps.log` | 1 | `f24436e9f4c2cfaf6eae15171758f79fe1d20584b6dd5c5efed7a5f393dab0bd` |
| `select.txt` | 1 | `7f6f749a6241e8a604c5ebafbf310676a3cbc77e8af2ded4da5b9dc6e090bf41` |
| `rebuild.txt` | 1 | `f54081474e9173e6c1dc732d81e4553f817b11aeabccfed301a50022c82e84ad` |
| `control.txt` | 1 | `a30b1378a248e0eda44e88983f8f8403ada963d06df1104e7b64851d75114ef5` |
| `seed-scan.txt` | 1 | `34c1aadb27566b1a7fc62cae7fdebf3aee397057d525f7f1413efcc8db706493` |
| `apply.txt` | 1 | `ff5ed3c3e4b5da8b674606a41a98b7109b8e8fce84859e2b694ad5d3dc3bdcc7` |
| `choose.txt` | 1 | `10a8d70fe910decefecdcaf99babbd7b25c22de875bb7c21b59c8ab2aa3c3534` |
| `grade.txt` | 1 | `7108478e09c79da6eaf52bf1edb5dc34f590048be9ffa3be924aafa347a2021c` |
| `score.txt` | 1 | `3a55515fc7208a33f7caa2561f02cd1843e3597a84a054054145b54a800a70bd` |
| `engine-split.txt` | 1 | `32b99ae14a4a9d0f8ba5ff4ef4651b4194dbca8ec959979db8f5535c43645e65` |
| `rebuild.err`, `control.err`, `apply.err`, `choose.err`, `grade.err`, `score.err` (each empty) | 6 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `private/manifest.jsonl` | 1 | `1379af933fad8d73bae8a79e0afff4a4286a399ee1fd2a1865d6533a560edbdd` |
| `private/rebuilt.jsonl` | 1 | `d7c986f86259139910b9f42547c9152930647839b5706c6e3e92c8ac8ec01976` |
| `private/control.jsonl` | 1 | `45c067c3b03d3f8591399fb0e4b6c160f4ae30367db1c0f8d73b21251c4fbc84` |
| `private/proof.jsonl` | 1 | `6685afeb17c26ae4acf030d9948693cd43166468270769744e9d456c417339c7` |
| `private/replies.jsonl` | 1 | `20e9d8c7436249072ed067e1ba2da48aaf09c5602bffbfe5a2379473759f5630` |
| `private/applied.jsonl` | 1 | `26a1d73cc86387fd892b7bba809c68cd93ec149233c5b0bb0566793afe9da6ee` |
| `private/choices.jsonl` | 1 | `cd48587e1e09e96ddb4acfefaf4479b2569476546c13d4461b2d35c0c5795719` |
| `private/grades.jsonl` | 1 | `d4adf52aa9c8843ac899e2bd47231398c31c4626e11c450d8b498b801aa49bbf` |
| `bookings/b01/`, the logs of the first booking | 21 | `99158929a7fdf8e121ca5951566bb940b420c05f2a22c6732d1b74a3cadd5ad0` |
| `bookings/b02/`, the logs of the second booking | 21 | `ee148c7670efb4ef2a00ddf5ff546d06900de9fbc359da525e5c205abc42fa4b` |
| `private/rebuilt/`, the rebuilt folders | 3,067 | `cdaa0fc756fd955dfe028f7af8396ab50bb9e3eabe9d0332f3cd4170db489e56` |
| `private/copies/`, the copies of the candidates | 17,348 | `17df492ef95de4ba619c4a1f7e55a5ea97465a0fd7d0c9e18a2f1e0e83881731` |
| `files.sha256` | 1 | `cddde08ae4bd77b9a4bdacd8beac9436264c346e8f82509448144c0d68cb1b1e` |
