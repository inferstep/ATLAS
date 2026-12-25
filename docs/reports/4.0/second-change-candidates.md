# More candidates for the second change of a run

Registered on 2026-12-19 (UTC). Board item GF-1273. Part 3a, section 3a.4, and Part 5, section 5.7 of the 4.0 plan.

**Note of 2026-12-25:** the candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). The program of this page, `scripts/research/second_change_candidates.py`, is under the tag `research/4.0/candidate-step`.

**This page holds no result.** It registers the rules of a test before the test makes a new reply.
No model call was sent, no candidate was run and no graphics card was used for this page.

ATLAS has a candidate step: it asks the model for more answers and selects one. The step is off.
[The first-change test](first-change-candidates.md) measured more candidates at the first file change of a run.
This test uses the program of that test at a different moment: the second file change, after the client ran the code.
It is experiment 3 of 3 of the comparison with OptiLLM, an open-source proxy that makes more candidate replies and selects one.

## The question

Is the headroom of three new candidates larger at the second file change than at the first change, for the same generated tokens?

The [first-change result](first-change-candidates-results.md) gives the values to compare with:

| Kind of task | Headroom with three new candidates at the first change | Decided requests |
| --- | ---: | ---: |
| 24 first tasks | 1.4 % | 70 |
| 12 new tasks | 5.6 % | 36 |

**Headroom** is the share of requests where candidate 0, the stored reply, is not good and a new candidate is good.
On the new tasks, it is the share where a new candidate is better. The section [Measures](#measures) defines good and better.

The test also asks the second question of the first-change test: can a selector that uses no hidden fact find the good candidate?
The result is evidence for a decision of Isaac. The test changes no switch, no activation rule and no V3 code. `ATLAS_CANDIDATES` stays off.

## The input is a selected set

- The set holds only runs whose first change was not good. It holds no run whose first change was good.
- The same stored runs gave the idea of this test: [Finding 4](level-1-findings-reproduction.md#finding-4-the-first-change-1) of the second count of the Level 1 findings.
  After a wrong first change, that count gives a correct second change in 38 of 120 runs on the first tasks and in 0 of 32 on the new tasks.
- So a result of this test is no independent proof. A confirmation on runs that this test does not use must come before any mechanism.
  An example is the [second round of the Level 1 check](level-1-second-round-results.md), with seeds 50 to 55. This test does not read its records.

## What was known before

- The plan session counted the requests on the development server, with counts only: 121 on the first tasks and 32 on the new tasks.
- The build session is the Claude Code session of board item GF-1273. It wrote the program and this page.
- The build session read the published result of the first-change test, and Finding 4 of the second count of the Level 1 findings.
- Before it wrote `select`, the build session ran the selection rule below on the stored records and printed counts only.
  It got the counts of the plan: 22, 18, 27, 29 and 25 requests on the first tasks, and 32 on the new tasks.
- That count also gave the stored check result of these second changes, as counts for each stored test.
  On the first tasks, 39 of 121 pass. On the new tasks, 0 of 32 pass. No stored grade of these second changes has a grader error.
- The build session also counted the tool names before the second change, and the keys of their arguments. It read no reason, no check output and no text of a reply.
- The build session found that the first engine call with tools after the work record of the second change holds the same tool call as the work reply.
  This is true in each run of arms b and c.
- The plan registered the five selectors of the first-change test. The build session added no selector.

## Inputs

The six inputs are the runs of three stored tests on the development tasks. No request is selected by hand.

| Stored test | Kind of task | Arm | Stored seeds | SHA-256 of `runs.jsonl` |
| --- | --- | --- | --- | --- |
| [Level 1 check](level-1-check-results.md) | 24 first tasks | a, bare engine | 20 to 22 | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Level 1 check | 24 first tasks | b, endpoint | 20 to 22 | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| [Masking test](level-1-masking-check-results.md) | 8 of the 24 first tasks | a, bare engine | 26 to 34 | `9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df` |
| Masking test | 8 of the 24 first tasks | b, endpoint with masking on | 26 to 34 | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| Masking test | 8 of the 24 first tasks | c, endpoint with masking off | 26 to 34 | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |
| [Count on the 12 new tasks](candidate-path-v1.md#result-of-the-count) | 12 new tasks | b, endpoint | 38 to 40 | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

The program checks each SHA-256 before `select`, `rebuild`, `control` and `score`. It stops when one differs.

The suite is the private tag `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`.
The SHA-256 of its `suite.json` is `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00`, as in [the first-change test](first-change-candidates.md).

### Selection rule

- The **first change** of a run is its first work reply with a valid `write` or `edit` call, by the rule of the first-change program.
  A call is valid when its arguments parse and hold a path and a text.
- The run is in the set when the stored state after its first change is not good, and a later work reply has a valid `write` or `edit` call.
  That later reply is the **second change**.
- **Good** has its registered meaning: the state meets each demand of the messages sent so far.
- The page expects about 121 requests on the first tasks and 32 on the new tasks. `select` gives the final counts.
  The second commit of this test gives them, and explains a difference.

### Request to send

- In arm a, the body is the body of the work record of the second change.
- In arms b and c, the body is the body of the first engine call with `tools` after that work record.
  A call that makes a title has no `tools` and can come first.
- The program adds only the seed. `select` stops when a body already has a seed, or has no output limit of 4,096 tokens or fewer.
- **Candidate 0** is the stored reply to that body. **Candidates 1, 2 and 3** have the seeds 1273001, 1273002 and 1273003.
- Two proof calls with the seed 1273999 come first, in a separate file. They are not scored.
- **Equal requests.** The program sends an equal body one time. Its three replies count for each request with this body.

### Rebuild rule

The test needs the work folder directly before the second change. The stored records do not hold this folder, so `rebuild` makes it again.

- The folder starts as the start folder of the task.
- Then each work reply of the run before the second change acts on the folder, in order:
  - a valid `write` or `edit` changes the folder by the rule of the first-change program;
  - an edit that does not fit changes nothing, and a refused path changes nothing;
  - a shell command runs in the client image, with no network, as a user that is not root, for at most 60 seconds;
  - each other tool changes nothing.
- Each candidate is applied to its own copy of the rebuilt folder. The rebuilt folder itself does not change after `rebuild`.

### Control before the graphics card

- `control` applies candidate 0 to a copy of the rebuilt folder and grades the change alone.
- It compares the check result and the number of demands met with the stored grade of the work record of the second change.
- A request that does not agree is **not decided**. A request with a grader error is not decided either. Each class is counted apart.
  A request that is not decided gets no new candidate and is not in the shares.
- When more than 1 in 10 requests of a kind of task are not decided, that kind gets no scored call and no result.
- `control` prints only counts by kind of task, arm and class.
- One correction of the rebuild is permitted. It goes in the second commit with its date, its cause and the new control counts.
  After that commit, no rule changes.

The second commit of this test is earlier than the first scored call. It gives the counts of `select`, the SHA-256 of the manifest, the counts of `control` and the result of a new seed scan.

## Fixed settings

These are the settings of [the first-change test](first-change-candidates.md#fixed-settings), with one difference:
this test erases all slots before each call. The first-change test erased them before the three calls of a request.
So each new candidate starts with no prompt in a slot.

| Part | Image and settings |
| --- | --- |
| Engine | Stock llama.cpp build `b1-1579b02`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | Development RTX 5060 Ti, stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens for each reply |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`. The test uses its shell, Python and pytest |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

| Part | File |
| --- | --- |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf`, 7,121,861,440 bytes, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| V3 checks | `services/v3-service/parse_check.py` and `services/v3-service/vetoes.py` at commit `46b42dfb9a155df96d7876eb41f5db3ac70b6a8a`, as in the first-change test. The two files did not change after it |

All steps run on the development server. The hidden tests stay there.
The limit is 8 booked GPU hours, checks included, and at most 120 minutes for each booking.
Each booking starts with the settings check of the first-change test.

## Order of the steps

The program is `scripts/research/second_change_candidates.py`. Each command reads the files of the command before it.
It imports from the first-change program only functions that use no seed, no input hash and no input file of that test.

1. **`select`** writes the manifest of the requests. It reads the stored states up to the second change only.
2. **`rebuild`** makes the folder before each second change.
3. **`control`** grades candidate 0 in each rebuilt folder. It sends no engine request.
4. **`run`** sends the requests of the decided entries, one at a time, in the order of the request hash.
   It erases all slots before each call. Then it sends one seed.
   An engine error gets one repeat, and the repeat counts. A broken connection is an engine error too. A second error counts as a candidate that is not good.
   The file of the replies only grows, and a stopped run continues.
5. **`apply`** puts each candidate into a new copy of the rebuilt folder and saves the copy.
   Then it runs the changed Python file one time in the client image, and saves the copy again.
   The container has no network, a limit of 60 seconds and a user that is not root.
   The tests of the start folder run in a separate copy. The program saves the number of failed tests.
6. **`choose`** saves the choice of each selector for each request. It reads no grade. It runs in the V3 image.
7. **`grade`** starts only when all replies and all choices are saved. It grades each saved copy, on the development server only.
8. **`score`** runs one time and prints only totals.

A change follows the rules of [the first-change test](first-change-candidates.md#how-apply-makes-a-change): the client rule for an edit, and the refused paths.

## Selectors

The five selectors of the first-change test:

| Selector | Its choice |
| --- | --- |
| First | Candidate 0 |
| Random | The mean over the four candidates, with no draw |
| Largest group | The largest group of equal answers. A tie goes to the group with the earliest candidate |
| V3 as it is | The parse check, the structural check and the call-graph check, in this order. Then the earliest candidate that stays. When no candidate stays, candidate 0 |
| Simulated client trial | The candidate with the fewest failed tests of the start folder. Then exit code 0 of the changed file. Then the earliest |

- For V3, the project files are the other Python files of the rebuilt folder.
- For the simulated client trial, the tests are the tests of the start folder. They are put back before they run, so a candidate cannot change them.
- No selector reads the output of a run of the client.

## Measures

The measures are the measures of [the first-change test](first-change-candidates.md#measures), at the second change in place of the first change.

- **Main grade.** The state after the change and one run of the changed file. The grade of the change alone is a second table.
- **Good and better.** A candidate is good when it meets each demand of the messages sent so far.
  It is better when it meets more of these demands than candidate 0.
  The main measure is good for the 24 first tasks and better for the 12 new tasks.
- **Measures of a selector.** Correct share, recovered, harmed, difference and closed gap, as in the first-change test.
- The page gives the headroom for one, two and three new candidates, for each kind of task. A sum of both kinds is never the only number.
- **Interval.** 95 %, from 10,000 draws of whole tasks with the fixed seed 938.
- **Classes.** These classes of new candidates are counted apart. None of them is a good candidate:
  no change in the reply, an edit that does not fit the file, a refused path, a reply at the output limit, and an engine error.

### Comparison rule

For one kind of task, the headroom is **larger than at the first change** when both points are true:

- The headroom with three new candidates is 1 in 10 or more.
- The lower bound of its interval is above the first-change value of that kind: 1.4 % (1 of 70) or 5.6 % (2 of 36).

The two sets of requests are different, and they are not paired. So the rule compares the interval of this test with a fixed value.

The page also gives the headroom of arms b and c alone, because the first-change input was the endpoint arm only. That number decides nothing.

### Cost and baseline

The rules are the rules of [the first-change test](first-change-candidates.md#cost-and-baseline).

- **Budget.** A request can use at most 12,288 generated tokens for its three candidates. All model calls count, also a repeat.
- **Baseline.** A second full try of the task with a perfect choice, from the stored runs of the same six files, for the generated tokens of three candidates.
- **What a good second change is worth.** The delivered share after a good stored second change minus the share after one that is not good.
- **Guard.** The page gives the GPU seconds for each 1,000 generated tokens of the candidates and of the full runs.
  When the values differ by more than 5 %, the page says that the compute was not equal and gives the cause.
  The erase before each call adds prompt time to each candidate.
- **Delivered tasks for each GPU hour.** **It is an estimate and no measurement.**
- **No row of the early rule.** The [early rule](early-rule-count.md) of V3 applies only to the first change. So the cost table has no row of it.

## Decision table

The table uses the main grade and three new candidates.
A selector **works** when it closes half of the gap or more, and the lower bound of its difference is above 0.

| Result | Recommendation |
| --- | --- |
| The headroom is not larger than at the first change, in either kind of task | No more candidates at the second change. The third OptiLLM experiment stops |
| The headroom is larger, and largest group or V3 as it is works | A later item can test that selector at the second change |
| The headroom is larger, and only the simulated client trial works | The next question is an evidence request of ATLAS to the client |
| The headroom is larger, and no selector works | None of them now. The page says what is not known |

- When the baseline gives more than the candidates for the same generated tokens, the page says so and does not recommend candidates.
- When the two kinds of task give different lines, the recommendation names the kind.
- A kind with no result gives no line.
- The result is evidence for a decision of Isaac. It changes no switch.

After the first grade, the test gets no new selector and no second set of seeds.

## The result page

The result page is `second-change-candidates-results.md`. It has three separate parts: gains, regressions and uncertainty.
It names the parts of ATLAS that were on, off and not built, with a link to [the pipeline inventory](pipeline-inventory.md).

## Limits of this test

- The input is a selected set, from the same runs that gave the idea. See [the input is a selected set](#the-input-is-a-selected-set).
- The candidates change the rebuilt folder and not the stored folder of the run. A shell command ran again with no network.
  The control measures how well the rebuilt folder gives the stored state again.
- The test measures the second change only. It does not continue a run after the change, and it does not measure a third change.
- The simulated client trial is a simulation by the test program. ATLAS itself runs no code of the model, and the product gets no evidence request.
- The tasks are the development tasks, and the model is one model. The result is no proof for other tasks or other models.

## Commands

`PRIVATE` is the private folder of the test, and `SUITE` is the private suite.
`INPUTS` holds the six folders of the stored tests, in the order of the table [Inputs](#inputs).
`choose` and `--self-check` need the packages of `services/v3-service`. Without the parser package, V3 removes nothing and gives no error. Both commands then stop.
The shell step of `--self-check` needs docker and the client image.

```bash
P=scripts/research/second_change_candidates.py
python3 -B $P --self-check
python3 -B $P select --folder "$PRIVATE" --suite "$SUITE" $INPUTS
python3 -B $P rebuild --folder "$PRIVATE" --suite "$SUITE" $INPUTS
python3 -B $P control --folder "$PRIVATE" --suite "$SUITE" $INPUTS
python3 -B $P run --folder "$PRIVATE" --engine "$ENGINE" --minutes 5 --proof
python3 -B $P run --folder "$PRIVATE" --engine "$ENGINE" --minutes 100
python3 -B $P apply --folder "$PRIVATE" --suite "$SUITE"
python3 -B $P choose --folder "$PRIVATE"      # in the V3 image
python3 -B $P grade --folder "$PRIVATE" --suite "$SUITE"
python3 -B $P score --folder "$PRIVATE" $INPUTS
```

## Counts before the first scored call

Added on 2026-12-19 (UTC), before the first scored call. The program is the program of the first commit of this test, with the SHA-256 `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac`.
All six input hashes agreed. `select`, `rebuild` and `control` ran on the development server. They sent no engine request. No rule changed.

### Requests that `select` found

| Stored test | Kind of task | Arm | Runs | First change | Not good after it | Requests | Tasks |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Level 1 check | 24 first tasks | a | 72 | 70 | 47 | 22 | 15 |
| Level 1 check | 24 first tasks | b | 72 | 70 | 47 | 18 | 12 |
| Masking test | 24 first tasks | a | 72 | 72 | 63 | 27 | 7 |
| Masking test | 24 first tasks | b | 72 | 72 | 63 | 29 | 7 |
| Masking test | 24 first tasks | c | 72 | 71 | 62 | 25 | 6 |
| Count on the 12 new tasks | 12 new tasks | b | 36 | 36 | 36 | 32 | 12 |

- 24 first tasks: 121 requests on 16 tasks. 105 of them come after the first message only.
- 12 new tasks: 32 requests on 12 tasks. 13 of them come after the first message only.
- All 153 requests are different. These are the counts that the page expected, so no difference needs an explanation.
- The SHA-256 of the manifest is `1379af933fad8d73bae8a79e0afff4a4286a399ee1fd2a1865d6533a560edbdd`.

### What `rebuild` did

| Kind of task | Change made | Edit does not fit | Refused path | Shell command | Shell command at the time limit | Other tool |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 first tasks | 121 | 0 | 0 | 537 | 0 | 603 |
| 12 new tasks | 32 | 0 | 0 | 126 | 0 | 196 |

Each rebuilt folder has exactly one change before the second change: the first change. No rebuilt folder holds a link.

### Result of `control`

| Kind of task | Arm | Requests | Agrees | Check differs | Met differs | Grader error | Edit does not fit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 first tasks | a | 49 | 47 | 0 | 0 | 0 | 2 |
| 24 first tasks | b | 47 | 45 | 0 | 0 | 0 | 2 |
| 24 first tasks | c | 25 | 24 | 0 | 0 | 0 | 1 |
| 12 new tasks | b | 32 | 30 | 0 | 0 | 0 | 2 |

- No request had no change, a refused path or a reply at the output limit.
- 24 first tasks: 5 of 121 requests are not decided. 12 new tasks: 2 of 32. Both are fewer than 1 in 10, so both kinds get scored calls.
- The scored calls are for 116 requests on the first tasks and 30 on the new tasks: 438 calls, and the 2 proof calls.
- In each of the 7 requests that are not decided, the stored edit of the second change does not fit the rebuilt folder.
  The cause is not known. The edit possibly did not fit in the stored run either, or the rebuilt folder differs from the stored folder.
  The rule puts these requests apart, so this page makes no correction of the rebuild.
- The SHA-256 of the control file is `45c067c3b03d3f8591399fb0e4b6c160f4ae30367db1c0f8d73b21251c4fbc84`.

### Seed scan

On 2026-12-19 at 09:29:56 UTC, a scan of the development server read 297 `runs.jsonl` files.
None of them holds a run with one of the seeds 1273001, 1273002, 1273003 or 1273999.
