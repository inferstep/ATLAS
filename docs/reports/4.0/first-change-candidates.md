# More candidates for the first change of a run

Registered on 2026-12-17 (UTC). Issues #1192 and #1196. Part 3a, section 3a.4, and Part 5, section 5.7.

**Note of 2026-12-25:** the candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). The program of this page, `scripts/research/first_change_candidates.py`, is under the tag `research/4.0/candidate-step`.

**This page holds no result.** It registers the rules of a test before the test makes a new reply.
No model call was sent, no candidate was run and no graphics card was used for this page.

ATLAS has a candidate step: it asks the model for more answers and selects one. The step is off.
No record shows its value at the first change of a run, because no stored request has more than one answer.

## The question

1. Can more than one candidate for the first change of a run gain a delivery?
2. Can a selector that uses no hidden fact find the good candidate?

The result is evidence for one decision of Isaac: must ATLAS ask the client for more execution evidence?
The test changes no switch, no activation rule and no V3 code. `ATLAS_CANDIDATES` stays off.

## What was known before

- The plan session knew these totals. Directly after the first change, about 65 of 355 stored runs pass. One reply later, 191 of 355 pass.
  Of the 36 first changes on the new tasks, 0 meet all demands and 35 meet one or more.
- The session that built this page read these totals in its plan.
  It also read the published [count of the early rule](early-rule-count.md), which gives the wrong first changes: 48 of 70 and 36 of 36.
- The build session is the Claude Code session of board item GF-1219. It wrote the selectors, the program and this page.
  It read no grade, no reason and no check output of a run or a request.
- The build session read the paths, the tool names and the form of the stored first changes. It also counted the test files of the start folders.
  It used these facts to write `select` and `apply`. It ran no stored change.
- The build session used the early rule on the 106 stored first changes. The section [Cost](#cost-and-baseline) gives the count.
- The plan registered the five selectors. The build session added no selector.

## Inputs

The **first change** of a run is in its first reply with a `write` or `edit` call that is valid.
A call is valid when its arguments parse and hold a path and a text.
The inputs are all first changes of the endpoint arm of two stored tests. No request is selected by hand.

| Kind of task | Stored test | Runs | Requests | Different requests | Tasks | SHA-256 of `runs.jsonl` |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 24 first tasks | [Level 1 check](level-1-check.md), endpoint arm | 72 | 70 | 68 | 24 | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| 12 new tasks | [Count on the new tasks](candidate-path-v1.md), endpoint arm | 36 | 36 | 36 | 12 | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

The sum is 106 requests, as expected. Two runs of the first tasks have no valid call, so they have no request.
The private manifest holds the requests. Two runs of `select` gave the same file:
SHA-256 `de72cbd6f1056d01b0d6214fc802b6e2b637e824bd60a89643f872f5531fc987`.

- **The body to send** is the body of the first engine call with `tools` after the client request.
  A call that makes a title has no `tools` and can come first. The program adds only the seed to the body.
- **Equal requests.** Two pairs of requests have equal bodies. The program sends an equal body one time.
  Its three replies count for each request with this body. So there are 104 different bodies and 312 scored replies, not 318.
- **Messages sent.** Each of the 106 first changes comes after message 1 of its task and before message 2.
- **Candidate 0** is the stored reply. **Candidates 1, 2 and 3** have the seeds 41, 42 and 43.
- **Seed scan.** On 2026-12-17, a scan read 173 `runs.jsonl` files on the development server. No file had a run with one of these seeds.
  A new scan before the first scored call must give the same answer.

The suite is the private tag `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`.
The SHA-256 of its `suite.json` is `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00`, as in [the candidate path](candidate-path-v1.md).

## Fixed settings

These are the settings of [the Level 1 check](level-1-check.md).

| Part | Image and settings |
| --- | --- |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | Development RTX 5060 Ti, stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens for each reply |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`. The test uses only its Python and pytest |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

| Part | File |
| --- | --- |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| V3 checks | `services/v3-service/parse_check.py` and `services/v3-service/vetoes.py` at commit `46b42dfb9a155df96d7876eb41f5db3ac70b6a8a` |

A rented machine needs a dated amendment of this page before the first scored call.
The hidden tests stay on the development server in each case. The limit is 5 GPU hours, checks included.

## Order of the steps

The program is `scripts/research/first_change_candidates.py`. Each command reads the files of the command before it.

1. **`run`** sends one request at a time, in the order of the request hash. It erases all slots before each request.
   Then it sends the three seeds one after the other.
   An engine error gets one repeat. A broken connection is an engine error too. A second error counts as a candidate that is not good.
   The file of the replies only grows, and a stopped run continues.
   Two proof calls with seed 1 come first, in a separate file. They are not scored.
2. **`apply`** puts each candidate into a new copy of the start folder of the task and saves the copy.
   Then it runs the changed Python file one time in the client image, and saves the copy again with the exit code and the time.
   The container has no network, a limit of 60 seconds and a user that is not root.
   When the start folder holds tests, these tests run in a separate copy. The program saves the number of failed tests.
3. **`choose`** saves the choice of each selector for each request. It reads no grade.
   The result page gives the SHA-256 of this file and its UTC time.
4. **`grade`** starts only when all replies and all choices are saved. It refuses to start in all other cases.
   It grades each saved copy with the functions of `scripts/eval/grading.py`, on the development server only.
5. **`score`** runs one time and prints only totals.

If a fault stops a program, the result page names the fault and the commit of the correction.

Correction of 2026-12-17, before the first candidate: when pytest exited with code 1 and its last line held no failure count, `apply` saved 0 failed tests. Now it saves that the tests could not all run, as the selector rules ask. The result page names this correction and its commit.

### How `apply` makes a change

- A change is the first valid `write` or `edit` call of the reply. Each of the 106 stored replies holds one call only.
- An edit follows the rule of the OpenCode 2.2.7 client. The program looks for the exact text first.
  Then it ignores the form of quotes, dashes and spaces. Then it also ignores white space at the end of a line.
- The text must be in one place, or the call must ask for all places.
- The program refuses an absolute path outside the client folder, a path with `..` and a path through a link.
- The tests of the start folder are put back before they run. So a candidate cannot change them.
- None of the 24 first tasks has tests in its start folder. Each of the 12 new tasks has one test file.

## Selectors

| Selector | Its choice |
| --- | --- |
| First | Candidate 0 |
| Random | The mean over the four candidates, with no draw |
| Largest group | The largest group of equal answers. A tie goes to the group with the earliest candidate |
| V3 as it is | The parse check, the structural check and the call-graph check, in this order. Then the earliest candidate that stays. When no candidate stays, candidate 0 |
| Simulated client trial | The candidate with the fewest failed tests of the start folder. Then exit code 0 of the changed file. Then the earliest |

The first four selectors use no execution. The last one uses only facts that a client can see.

- Two answers are equal when they give the same path and the same Python syntax tree.
  Text that does not parse is compared without white space.
- A selector takes only a candidate that made a change. When there is none, it takes candidate 0.
- V3 checks one file at a time. So the program groups the candidates by path before the checks.
- The other Python files of the start folder are the project files for V3.
  In the product, V3 gets only the files whose text the endpoint knows from the messages. This test can thus help V3.
- Tests that cannot run are the worst result for the simulated client trial.
- On the 24 first tasks, the simulated client trial has no tests. There it uses only the exit code and the order.

First and random are comparison values. The product cannot use a mean as a choice.

## Measures

**Main grade.** The main grade is the state after the change and one run of the changed file. The grade of the change alone is a second table.
The reason: about 65 of 355 stored runs pass after the change, and 191 of 355 pass one reply later.
Most of this difference comes from the client, which ran the new file. A grade of the change alone would hide good candidates.

**Good and better.** A candidate is **good** when it meets each demand of the messages sent so far.
It is **better** when it meets more of these demands than candidate 0.
The main measure is good for the 24 first tasks and better for the 12 new tasks.
The reason: 0 of 36 stored first changes on the new tasks are good.

| Measure | Definition |
| --- | --- |
| Headroom | The share of requests where candidate 0 is not good and one of the new candidates is. On the new tasks: where one of the new candidates is better |
| Correct share | The share of requests where the selector takes a good candidate. On the new tasks: a better one |
| Recovered | The share of requests where the choice is good and candidate 0 is not. On the new tasks: where the choice is better |
| Harmed | The share of requests where candidate 0 is good and the choice is not. On the new tasks: where the choice meets fewer demands |
| Difference | Recovered minus harmed |
| Closed gap | The difference divided by the headroom with three new candidates |

- The page gives the headroom, and the share of requests with one or more good candidates, for one, two and three new candidates.
- Each number is given for the 24 first tasks and for the 12 new tasks. A sum of both is never the only number.
- **Interval.** 95 %, from 10,000 draws of whole tasks with the fixed seed 938. The requests of one task are not independent.
  So the program draws tasks and not requests.

**Control.** Candidate 0 after the change must give the stored state of that moment: the same check result and the same number of demands met.
A request that does not agree is **not decided**. It is counted apart and is not in the shares.
A request with a grader error is not decided either.
When more than 1 in 10 requests of a kind of task are not decided, that kind has no result.

**Classes.** These classes of new candidates are counted apart. None of them is a good candidate:
no change in the reply, an edit that does not fit the file, a refused path, a reply at the output limit, and an engine error.

### Cost and baseline

The budget is the number of generated tokens, by the [rules for registered runs](../../../scripts/eval/README.md#registered-run-rules).
A request can use at most 12,288 generated tokens for its three candidates. An engine error can add one repeat for each candidate.
The GPU seconds are the prompt time and the generation time that the engine reports. No two calls run at the same time.
All model calls count, also a repeat. The result page also gives the prompt tokens, the number of calls and the wall-clock time.

- **Cost with the early rule.** The page also gives the cost when V3 makes new candidates only after its early rule fires.
  In this test the rule fires on 0 of 70 stored first changes of the first tasks and on 4 of 36 of the new tasks.
  [The count of the early rule](early-rule-count.md) gives 0 of 70 and 3 of 36.
  The fourth change is one for which the endpoint sends no request to V3. That count puts it in group a. This test gives each change to the rule.
- **Baseline with the same compute.** The baseline is a second full try of the task, with a perfect choice. Its gain comes from the stored seeds:
  the share of lost runs where another stored run of the task delivers, as a mean over the other runs.
  This gain is multiplied by the generated tokens of three candidates divided by the generated tokens of a full run.
  The candidates are also compared with a perfect choice, so that the comparison is fair.
- **What a good first change is worth.** The estimate is the stored share of delivered runs after a good first change minus the share after a first change that is not good.
  The gain of the candidates is the headroom multiplied by this value.
- **Delivered tasks for each GPU hour.** This number uses the same estimate. **It is an estimate and no measurement.**
  An easy task gives both a good first change and a delivery. So the estimate is probably too high.
- **No estimate.** When one of the two groups is empty, the page gives no estimate. This is possible on the new tasks.
  It then gives an upper limit: each better candidate delivers.
- **Guard.** The page gives the GPU seconds for each 1,000 generated tokens of the candidates and of the full runs.
  When the values differ by more than 5 %, the page says that the compute was not equal and gives the cause.

## Decision table

The table uses the main grade and three new candidates. The useful headroom is 1 in 10 decided requests or more, as in [the candidate path](candidate-path-v1.md).
A selector **works** when both points are true:

- It closes half of the gap or more.
- The lower bound of its difference is above 0.

| Result | Recommendation |
| --- | --- |
| The headroom is below 1 in 10 in both kinds of task | No evidence request, and no more candidates at the first change |
| The headroom is useful, and largest group or V3 as it is works | An experiment with that selector. No evidence request is necessary |
| The headroom is useful, and only the simulated client trial works | ATLAS asks the client for evidence. Compare two forms: a check call that ATLAS writes, and a trial of a candidate by the client |
| The headroom is useful, and no selector works | None of them now. The page says what is not known |

- When the baseline gives more than the candidates for the same generated tokens, the recommendation says so and does not recommend candidates.
  With no estimate, the upper limit is used. When the upper limit is above the baseline, the page says that the comparison is not decided.
- When the two kinds of task give different lines, the recommendation names the kind.
- A kind with no result gives no line.
- The result is evidence for a decision of Isaac. It changes no switch and no activation rule.

After the first grade, the test gets no new selector and no second set of seeds.

## The result page

The result has three separate parts: gains, regressions and uncertainty.
It names the parts of ATLAS that were on, off and not built, with a link to [the pipeline inventory](pipeline-inventory.md).

## Limits of this test

- The test measures the first change only. It does not continue a run after the change.
- The simulated client trial is a simulation by the test program. ATLAS itself runs no code of the model, and the product gets no evidence request.
- The tasks are the development tasks. The result is no independent proof for other tasks.
- The stored replies ran with the settings above, but a slot could hold an earlier prompt. The new replies start with erased slots.

## Commands

`PRIVATE` is the private folder of the test, and `SUITE` is the private suite. `LEVEL1` and `NEW_TASKS` are the folders of the two stored tests.
`choose` and `--self-check` need the packages of `services/v3-service`. Without the parser package, V3 removes nothing and gives no error. Both commands then stop.

```bash
P=scripts/research/first_change_candidates.py
python3 $P --self-check
python3 $P select --folder "$PRIVATE" --suite "$SUITE" "$LEVEL1" "$NEW_TASKS"   # done for this page
python3 $P run --folder "$PRIVATE" --engine "$ENGINE" --minutes 5 --proof
python3 $P run --folder "$PRIVATE" --engine "$ENGINE" --minutes 110
python3 $P apply --folder "$PRIVATE" --suite "$SUITE"
python3 $P choose --folder "$PRIVATE" --suite "$SUITE"
python3 $P grade --folder "$PRIVATE" --suite "$SUITE" "$LEVEL1" "$NEW_TASKS"
python3 $P score --folder "$PRIVATE" "$LEVEL1" "$NEW_TASKS"
```
