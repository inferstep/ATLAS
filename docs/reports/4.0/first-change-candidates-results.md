# Results: more candidates for the first change of a run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-18 (UTC). Issues [#1192](https://github.com/inferstep/ATLAS/issues/1192) and [#1196](https://github.com/inferstep/ATLAS/issues/1196). Part 3a, section 3a.4, and Part 5, section 5.7 of the 4.0 plan.
This page gives the result of the registered test. [Registration](first-change-candidates.md)

**Result: line 1 of the decision table, for each kind of task.**
**Recommendation: no evidence request, and no more candidates at the first change.**

| Kind of task | Decided requests | Headroom with three new candidates | Selector that works | Line of the decision table | Recommendation |
| --- | ---: | ---: | --- | --- | --- |
| 24 first tasks | 70 of 70 | 1.4% (1 request) | none | 1: the headroom is below 1 in 10 in both kinds of task | No evidence request, and no more candidates at the first change |
| 12 new tasks | 36 of 36 | 5.6% (2 requests) | none | 1: the headroom is below 1 in 10 in both kinds of task | No evidence request, and no more candidates at the first change |

These are the rules under the [decision table](first-change-candidates.md#decision-table):

- **Baseline, 24 first tasks.** For the same generated tokens, a second full try gives +7.3%. The candidates give +1.0% (estimate) and +1.4% (upper limit).
  The baseline gives more than the candidates. So this page does not recommend candidates for this kind.
- **Baseline, 12 new tasks.** There is no estimate, because no stored first change of these tasks is good. The upper limit is +5.6%, and a second full try gives +5.1%.
  The upper limit is above the baseline, so the comparison is not decided.
- **Kinds.** Both kinds give the same line. So the recommendation is the same for each kind.
- **No result.** Each kind has a result: no request is "not decided".

**Effect.** The result is evidence for a decision. It changes no switch and no activation rule. The candidate step stays off.
By Part 8, section 8.9 of the plan, only line 3 needs a decision of the project owner. Line 1 keeps the current direction: ATLAS sends no evidence request to the client.

The registration defines the terms of this page: candidate, good, better, headroom, selector, not decided, works and the classes.
"Main grade" is the grade after the change and one run of the changed file. "Second grade" is the grade of the change alone.

## Gains

**Observations**

- **24 first tasks.** In 1 of 70 requests, a new candidate is good and the stored candidate 0 is not (headroom 1.4%). The first new candidate is already good there.
  No selector without hidden facts took it. Largest group, V3 as it is and the simulated client trial each recovered 0.0%.
- **12 new tasks.** In 2 of 36 requests, a new candidate is better than candidate 0 (headroom 5.6%).
  The simulated client trial took a better candidate in 1 request (recovered 2.8%) and harmed none. Its difference is +2.8%, and it closes 50.0% of the gap.
  Largest group recovered 1 request and harmed 1. V3 as it is recovered none.
- **Second grade.** On the 24 first tasks, the headroom of the change alone is 0.0%. On the 12 new tasks, the second grade gives the same numbers as the main grade.
- A perfect choice with the same generated tokens gives at most +1.4% delivered runs on the first tasks and at most +5.6% on the new tasks.

## Regressions

**Observations**

- **Random choice.** It harms in both kinds: difference −14.6% on the first tasks (interval −21.1% to −8.7%) and −30.6% on the new tasks (interval −38.2% to −23.6%).
  Random is a comparison value. The product cannot use a mean as a choice.
- **Largest group, 12 new tasks.** It harmed 1 request (2.8%), as many as it recovered.
- **New candidates that are not good.** On the first tasks, 32 of 210 new candidates have no change and 20 stopped at the output limit.
  On the new tasks, 35 of 108 have no change, 5 stopped at the output limit and 1 edit does not fit the file.
- **Cost.** Three new candidates add a mean of 116.3 GPU seconds to a request of the first tasks. A full run takes 209.2 GPU seconds.
  On the new tasks, they add 76.1 GPU seconds, and a full run takes 247.2.
- **Delivered tasks for each GPU hour, estimate.** On the first tasks, the value falls from 9.08 (stored runs) to between 4.67 and 5.95 with candidates. This is an estimate and no measurement.

## Uncertainty

- **Few requests.** The headroom rests on 1 request of the first tasks and on 2 requests of the new tasks.
- **New tasks.** The 95% interval of the headroom is 0.0% to 13.9%. Its upper bound is above the useful headroom of 1 in 10. So this test cannot exclude useful headroom on the new tasks.
  On the first tasks, the upper bound is 4.3%.
- **Simulated client trial, new tasks.** It closes exactly half of the gap, but the lower bound of its difference is +0.0% and not above 0. So it does not work by the registered rule.
  One recovered request is all of its gain.
- **No estimate on the new tasks.** No stored first change of the new tasks is good. So the value of a good first change is not known there, and the comparison with a second full try is not decided.
- **The estimate is probably too high.** An easy task gives both a good first change and a delivery (see the [registration](first-change-candidates.md#cost-and-baseline)).
- **Guard of 5%, 24 first tasks.** The candidates used 23.05 GPU seconds for each 1,000 generated tokens, and the full runs used 24.27: a difference of 5.3%.
  So the compute was not equal. Most of the difference is in the prompt time. A separate count of the engine times after `score` gives this split.
  It counts each call one time, so the sum for the candidates is 23.08 and not 23.05:

  | 24 first tasks | Prompt seconds for each 1,000 generated tokens | Generation seconds for each 1,000 generated tokens | New prompt tokens for each generated token |
  | --- | ---: | ---: | ---: |
  | Candidates | 1.20 | 21.88 | 1.75 |
  | Full runs | 2.15 | 22.12 | 2.63 |

  The full runs sent more new prompt tokens for each generated token. For the same GPU seconds, the second full try gives +7.3% × 23.05 / 24.27 = +6.9%.
  This is still above the upper limit of the candidates, +1.4%. So the guard does not change the line.
- **Guard of 5%, 12 new tasks.** 23.66 against 23.59 GPU seconds for each 1,000 generated tokens. The compute was equal.
- **What the test does not show.** It does not show why a first change is good or not good. It does not test candidates later in a run, other selectors or other seeds.
  It gives no evidence for or against a limit of the model.

## Start condition

| Item | Value |
| --- | --- |
| Commit of all steps | `2d6f0bc05c419808ecfaccc730781f92a5633e06` on `dev`. One copy of this commit on the development server ran each step |
| SHA-256 of the program | `0b1e93cc9543f1c266dce5216aa98bd8952a664036ba2f840a2ba4d3efd1ba8a`, the same as at registration and after `score` |
| Correction of 2026-12-17 | Board item GF-1234, pull request [#1674](https://github.com/inferstep/ATLAS/pull/1674), merge commit `2d6f0bc05c419808ecfaccc730781f92a5633e06`. It was on `dev` before the first scored call, so also before `apply` |

**Hashes.** The start check of each booking compared these values before the engine started.
The first check passed at 01:37:33 UTC on 2026-12-18, before the first scored call at 01:39:00 UTC.

| File | SHA-256 |
| --- | --- |
| Manifest of the requests | `de72cbd6f1056d01b0d6214fc802b6e2b637e824bd60a89643f872f5531fc987` |
| `suite.json` | `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| `runs.jsonl` of the 24 first tasks | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| `runs.jsonl` of the 12 new tasks | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

| Part | Image ID |
| --- | --- |
| Engine | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Client | `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

**Seed scan.** The scan ran at 01:34:19 UTC, before the first scored call. It read each `runs.jsonl` file of the development server that the test user can read: 226 files.
It found 0 lines that do not parse and 0 runs with the seed 41, 42 or 43. It could not open 77 system folders. No `runs.jsonl` file was unreadable.

**Self-check.** `--self-check` passed two times before the first scored call:

| Where | Python | Parser packages | Time (UTC) |
| --- | --- | --- | --- |
| Virtual environment on the development server | 3.9.25 | tree-sitter 0.23.2, tree-sitter-python 0.23.6, tree-sitter-html 0.23.2, tree-sitter-javascript 0.23.1 | 01:31:50 |
| V3 image, the container of `choose` | 3.13.18 | tree-sitter 0.26.0, tree-sitter-python 0.25.0, tree-sitter-html 0.23.2, tree-sitter-javascript 0.25.0, tree-sitter-go 0.25.0, tree-sitter-typescript 0.23.2 | 01:32:01 |

- The V3 image ID is `sha256:e2f579c33c91785d7586c2c9d9db9e0b744d2238000580630e961f578cdd1e75`, entry 18 of the [registered artifacts](registered-artifacts.md).
  The image gave only Python and the parser packages. The V3 code came from the copy of the commit of all steps.
  There, `parse_check.py` and `vetoes.py` are the same as at the registered commit `46b42dfb9a155df96d7876eb41f5db3ac70b6a8a`.
- Python 3.9 cannot install tree-sitter 0.24 or later. So the virtual environment has older parser packages than `services/v3-service/requirements.txt`.
  The V3 name checks ran in both places. `choose` used only the V3 image.

**Proof calls.** Two proof calls with seed 1 ran at 01:37:44 UTC, in a separate file. Both gave the status 200 and the engine times. They are not scored and are in no table.

**Settings.** The settings check of [the Level 1 check](level-1-check.md) passed in each booking.
It compared the engine build `b1-1579b02`, the image, the flags `-c 65536`, two slots of 32,768 tokens, batch and microbatch 1,024, eight context checkpoints, slot saving on, `LLAMA_ARG_CACHE_RAM=0`, the memory limit 10 GiB, no API key, the alias `default` and no control vector.

**Bookings.** Both bookings ran on the development server, with the card NVIDIA GeForce RTX 5060 Ti and the driver 595.71.05. No rented machine was used.

| Booking | Start (UTC) | End (UTC) | Booked minutes | Calls closed at its end |
| --- | --- | --- | ---: | --- |
| gpu-MGUXTV | 2026-12-18 01:36:58 | 2026-12-18 03:20:02 | 120 | 187 of 312 |
| gpu-GYPJTH | 2026-12-18 03:24:51 | 2026-12-18 04:40:56 | 100 | 312 of 312 |
| Together | | | 220 | |

The booked minutes together are 220. The limit is 300. The first booking also held the checks and the two proof calls.

## Order and completeness

- The last `run` printed `calls closed: 312 of 312` at 04:40:56 UTC. `apply` started at 04:44:25 UTC.
- All 312 calls gave the status 200. No call needed a repeat, and there was no engine error.
- `apply` made all 424 rows and copies in one run, from 04:44:25 to 04:49:00 UTC. No row or copy was removed by hand.
- At 04:49:33 UTC, `choose` printed the SHA-256 of `choices.jsonl`: `8cd24403592e5a3e2bdc006faee1b4bf03df4afaa6108a830ee965c40f8d8732`.
  It ran in the V3 image from 04:49:29 UTC. It printed that the early rule fires on 4 requests, as the registration says.
- `grade` ran from 04:49:39 to 04:56:09 UTC, after the print of `choose`. It graded 662 saved states.
- `score` ran one time, from 04:56:25 to 04:56:37 UTC. Its output is saved on the development server. The SHA-256 of that output is `83e952e562dfd577eac1afe18f0ca9ea1e0a6d6a7fa77f774a489cf1ecf66f01`.
- No selector, seed set or candidate was added after the first scored call, and no candidate was repaired. The program did not change.

## Measures of the 24 first tasks

The tables are the output of `score` for this kind, with no change.

- Requests: 70. Not decided: 0.
- New candidates: change 158, no change 32, edit does not fit 0, refused path 0, output limit 20, engine error 0.
- Model calls: 204, with no engine times: 0. Prompt tokens: 1,735,695. Wall-clock seconds: 7,833.
  There are 204 calls for 70 requests, because 68 request bodies are different.

**Main grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 65.7% | 1.4% | 0.0% | 4.3% |
| 2 | 65.7% | 1.4% | 0.0% | 4.3% |
| 3 | 65.7% | 1.4% | 0.0% | 4.3% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 64.3% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 49.6% | 0.7% | 15.4% | -14.6% | -21.1% | -8.7% | -1025.0% | no |
| largest group | 64.3% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| V3 as it is | 64.3% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 64.3% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |

**Second grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 32.9% | 0.0% | 0.0% | 0.0% |
| 2 | 32.9% | 0.0% | 0.0% | 0.0% |
| 3 | 32.9% | 0.0% | 0.0% | 0.0% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 32.9% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | none | no |
| random | 26.1% | 0.0% | 6.8% | -6.8% | -12.7% | -2.1% | none | no |
| largest group | 32.9% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | none | no |
| V3 as it is | 32.9% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | none | no |
| simulated client trial | 32.9% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | none | no |

**Cost**

| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |
| --- | ---: | ---: | ---: |
| Three new candidates, mean of a request | 5046 | 116.3 | 23.05 |
| The same, only when the early rule fires (0 of 70 requests) | 0 | 0.0 | |
| A full run, mean | 8617 | 209.2 | 24.27 |

| Gain in delivered tasks with a perfect choice and the same generated tokens | Share of runs |
| --- | ---: |
| Candidates, estimate | +1.0% |
| Candidates, upper limit: each better candidate delivers | +1.4% |
| Second full try | +7.3% |

| Delivered tasks for each GPU hour, estimate | Value |
| --- | ---: |
| Stored runs | 9.08 |
| Second full try, perfect choice | 5.62 |
| Candidates, perfect choice | 5.95 |
| Candidates, random | 4.67 |
| Candidates, largest group | 5.84 |
| Candidates, V3 as it is | 5.84 |
| Candidates, simulated client trial | 5.84 |

**These values for each GPU hour are an estimate and no measurement.** In this table, the second full try costs one more full run. The gain table above compares at the same generated tokens.

## Measures of the 12 new tasks

The tables are the output of `score` for this kind, with no change.

- Requests: 36. Not decided: 0.
- New candidates: change 67, no change 35, edit does not fit 1, refused path 0, output limit 5, engine error 0.
- Model calls: 108, with no engine times: 0. Prompt tokens: 900,078. Wall-clock seconds: 2,744.

**Main grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.0% | 5.6% | 0.0% | 13.9% |
| 2 | 0.0% | 5.6% | 0.0% | 13.9% |
| 3 | 0.0% | 5.6% | 0.0% | 13.9% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 2.1% | 2.1% | 32.6% | -30.6% | -38.2% | -23.6% | -550.0% | no |
| largest group | 2.8% | 2.8% | 2.8% | +0.0% | -8.3% | +8.3% | 0.0% | no |
| V3 as it is | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 2.8% | 2.8% | 0.0% | +2.8% | +0.0% | +8.3% | 50.0% | no |

**Second grade**

| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.0% | 5.6% | 0.0% | 13.9% |
| 2 | 0.0% | 5.6% | 0.0% | 13.9% |
| 3 | 0.0% | 5.6% | 0.0% | 13.9% |

| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| first | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| random | 2.1% | 2.1% | 32.6% | -30.6% | -38.2% | -23.6% | -550.0% | no |
| largest group | 2.8% | 2.8% | 2.8% | +0.0% | -8.3% | +8.3% | 0.0% | no |
| V3 as it is | 0.0% | 0.0% | 0.0% | +0.0% | +0.0% | +0.0% | 0.0% | no |
| simulated client trial | 2.8% | 2.8% | 0.0% | +2.8% | +0.0% | +8.3% | 50.0% | no |

**Cost**

| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |
| --- | ---: | ---: | ---: |
| Three new candidates, mean of a request | 3218 | 76.1 | 23.66 |
| The same, only when the early rule fires (4 of 36 requests) | 277 | 6.7 | |
| A full run, mean | 10479 | 247.2 | 23.59 |

| Gain in delivered tasks with a perfect choice and the same generated tokens | Share of runs |
| --- | ---: |
| Candidates, estimate | none |
| Candidates, upper limit: each better candidate delivers | +5.6% |
| Second full try | +5.1% |

| Delivered tasks for each GPU hour, estimate | Value |
| --- | ---: |
| Stored runs | 6.07 |
| Second full try, perfect choice | 4.25 |
| Candidates, perfect choice | none |
| Candidates, random | none |
| Candidates, largest group | none |
| Candidates, V3 as it is | none |
| Candidates, simulated client trial | none |

**These values for each GPU hour are an estimate and no measurement.** The candidates have no value, because the value of a good first change has no estimate on these tasks.

## Parts of ATLAS

The [pipeline inventory](pipeline-inventory.md) names all parts that are on, off and not built. In this test:

- No endpoint was in the path. The program sent each request body directly to the stock engine.
- The candidate step is off. This test did not change its switch `ATLAS_CANDIDATES`.
- The V3 checks ran only as a selector of the test program, outside the product: the parse check, the structural check and the call-graph check.
- Not built: the evidence request to the client and the trial of a candidate by the client. The simulated client trial is a selector of the test program.

## Faults

- **Self-check in the V3 image, first try.** The first try stopped with "Permission denied", before the first scored call.
  The files of the copy were readable only by their owner, and the container ran as another user. The second try ran the container as the owner and passed.
  Effect: none on the result. The test program did not change.
- **Parser packages for Python 3.9.** The pinned parser packages need Python 3.10 or later. The virtual environment got the newest versions for Python 3.9.
  Effect: none on the result, because `choose` ran in the V3 image with the pinned versions.
- The test program had no fault in this test. There was no engine error and no grader error.

## What this session read before `score`

The build session is the Claude Code session of board item GF-1223.

- Before `choose`, it read no grade. `grade` refuses to start before all replies and all choices are saved.
- During `run`, it read the count of closed calls, the status of the calls, the count of repeated calls and the engine times of the first two scored calls.
- It read the printed output of `apply`, `choose` and `grade`: counts and the SHA-256 of the choices.
- Before `choose`, it also counted the rows of `apply` by kind and class. For the rows with a change, it counted the exit codes of the changed file and the rows with tests that could not all run.
  These two facts are inputs of the simulated client trial, not a grade. `choose` ran the fixed program, so these counts could not change a choice.
- It read no reply text, no request text, no file text and no check output.

## Limits of this test

The [registration](first-change-candidates.md#limits-of-this-test) gives the limits. In short:

- The test measures the first change only. It does not continue a run after the change.
- The simulated client trial is a simulation by the test program. ATLAS itself ran no code of the model.
- The tasks are the development tasks. The result is no independent proof for other tasks.
- The new replies start with erased slots. A stored reply could start with an earlier prompt in its slot.
- Two pairs of requests of the first tasks have equal bodies. Their three new replies count for each request of the pair.

## Private records

The private folder of the test on the development server holds the manifest, the replies, the copies, the choices, the grades, the output of `score` and the logs of the steps.
The repository omits them, because they hold text of a private suite.
