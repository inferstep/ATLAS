# Collaborative reasoning at the second file change

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Registered on 2026-12-21 (UTC). Board item GF-1389, stage 1A. Part 3a, section 3a.4, Part 5, section 5.7 and Part 8, section 8.9 of the 4.0 plan.

**Note of 2026-12-25:** the candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). The program of this page, `scripts/research/second_change_collaboration.py`, is under the tag `research/4.0/candidate-step`.

**Correction of 2026-12-25:** the program is on `dev` again, because a later replay uses it. The page of the [integrated round](second-change-integrated-round.md) records what changed in it. The tag keeps the version of this page.

**This page holds no result.** It registers the rules of a replay before the replay makes a new reply.
No model call was sent, no grade was read and no graphics card was used for this page.

The [second-change test](second-change-candidates.md) asked the model for more independent replies at the second file change of a run.
This replay asks if the replies work together better: one reply checks another, a reply is written again from the check, and one reply joins several.
The idea comes from the multi-agent reasoning method of OptiLLM (MARS). OptiLLM is an open-source proxy that makes more candidate replies and selects one.
This replay builds no MARS mechanism in ATLAS. `ATLAS_CANDIDATES` stays off, and no switch, activation rule or V3 code changes.

## The question

At the second file change of a run:

1. Do a check of a candidate by the model, a rewrite from that check and a synthesis of a new reply from several candidates give more good replies than independent candidates with the same generated tokens?
2. Do the check with rewrite and the synthesis gain more together than alone?
3. Does the result of the client's test of the first change, visible or hidden in the request, change the answer?

Isaac released this item on 2026-12-21 with this order: "Reassess whether the expanded 60-task benchmark provides sufficient evidence coverage to resume Stage 1A."
So the first part of the replay is a count and a power calculation. The replay makes new replies only when a comparison has enough power.

## Arms

| Arm | What it is | Where it exists |
| --- | --- | --- |
| A | The stored reply of the bare engine to the request (candidate 0) | The bare-engine sources of the second-change test, and the v4 calibration |
| B | The stored reply of the endpoint to the request (candidate 0) | **Only the endpoint sources of the second-change test.** Version 4 has arm A only |
| C | Two candidates, a check of each, rewrites, rechecks and a synthesis, with conditional steps | Each decided request |
| D | Independent replies to the unchanged request, with new seeds, at the generated tokens of the arm that it is matched to | Each decided request |
| Neither | The two base candidates of C, with no check and no synthesis | Each decided request |
| Criticism | A check and a rewrite of each base candidate, on each request | Each decided request |
| Synthesis | One synthesis of the two base candidates | Each decided request |
| Both | A check and a rewrite of each base candidate, then one synthesis of the two rewrites | Each decided request |

- Each request has arm A or arm B, from its own stored run. A and B are never compared with each other, because they are different requests.
- C and each of the four cells has its own matched D. The page never invents a missing arm and never pairs unrelated requests.
- The **evidence factor** runs C, the four cells and their D twice: on the request as sent (visible) and on a copy with the client's test results of the first change hidden.

## Inputs

### The second-change test (client image 7)

The selected requests of the [second-change test](second-change-candidates.md), with its manifest and its control classes.
The six stored sources of that test:

| Stored test | Kind of task | Arm | SHA-256 of `runs.jsonl` |
| --- | --- | --- | --- |
| [Level 1 check](level-1-check-results.md) | 24 first tasks | A, bare engine | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Level 1 check | 24 first tasks | B, endpoint | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| [Masking test](level-1-masking-check-results.md) | 8 of the 24 first tasks | A, bare engine | `9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df` |
| Masking test | 8 of the 24 first tasks | B, endpoint with masking on | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| Masking test | 8 of the 24 first tasks | B, endpoint with masking off | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |
| [Count on the 12 new tasks](candidate-path-v1.md#result-of-the-count) | 12 new tasks | B, endpoint | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

- The private manifest of that test has the SHA-256 `1379af933fad8d73bae8a79e0afff4a4286a399ee1fd2a1865d6533a560edbdd`. Its control file has `45c067c3b03d3f8591399fb0e4b6c160f4ae30367db1c0f8d73b21251c4fbc84`.
- The manifest has 121 selected requests on the first tasks and 32 on the new tasks. The control decided 116 and 30.
  The 7 other requests have the control class "edit does not fit". They are counted, and they stay out.
- The suite is the private tag `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`.
  The SHA-256 of its `suite.json` is `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00`.
- These runs used client image 7, ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.

### The calibration of split v4 (client image 17)

The 48 final calibrated bare runs of the [v4 calibration](development-split-v4-calibration.md): the 24 v4 tasks, seeds 1 and 2.
Smoke runs and replaced versions stay out.

- The private record manifest of the calibration has the SHA-256 `5b88e0027f4954f99ac4389d73f57c5de1f3a9d47cfca552c1ac881b19aebae9`.
  The program checks the final run list and each request file against it.
- The suite is the private tag `phase0-development-split-v4`, commit `c2df0bdff106745223c5bd7aebc41f9c524dce22`.
  The SHA-256 of its `suite.json` is `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc`.
- These runs used client image 17, ID `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d`.

### The three groups

| Group | Tasks | Client image | Arms of candidate 0 |
| --- | ---: | --- | --- |
| 24 first tasks | 24 | 7 | A and B |
| 12 new tasks | 12 | 7 | B |
| 24 v4 tasks | 24 | 17 | A |

Each group has its own counts, power and decision. The page never pools or compares the two client images.
A row that pools the two groups of image 7 is a sensitivity row. It decides nothing.

## The input is a selected set

- The requests of the second-change test come only from runs whose first change was not good.
  So [Finding 4](level-1-findings-reproduction.md#finding-4-the-first-change-1) and the second-change test used the same runs, and a result here is no independent proof.
- For version 4, the blind count counts all second changes. It cannot know which first change was not good, because that needs a grade.
  So the version 4 count is an **upper bound** of the replay population.
  If the upper bound gives too little power, version 4 gives too little power.
- The count does not infer a failed first change from another edit or from a failed client test.

## What was known before

- The plan session counted on the development server, with counts only: three version 4 requests with a possible retained client test result, on two tasks, before classification. It found no first arrival there.
  The blind count checks this planning bound independently.
- The build session is the Claude Code session of board item GF-1389. It wrote the program and this page.
- The build session read the published pages of the [second-change test](second-change-candidates-results.md), the [v4 calibration](development-split-v4-calibration.md) and the [cost of several model calls](multi-call-cost.md).
  Two published aggregates: at the second change on the first tasks, candidate 0 is good in 59.5 % of 116 requests, and three new candidates give a headroom of 2.6 %.
  The v4 calibration publishes 60 of 1,212 work requests with a meaningful client test result.
- The build session read the lead report of this item. Its section 9 gives the MARS settings, and its section 10 gives the effect of an added message on the reasoning (see [Internal calls](#internal-calls)).
- The build session counted the decided requests of each task from the stored manifest and the control classes. It used these counts for a power estimate before this page. It read no grade.
- The build session read the keys of the stored records with the hidden-check fields removed. It printed no value of a reply, a reason or a check.
- While it checked the format of `suite.json`, the build session printed the file list of one task entry of the v4 suite: the names and the SHA-256 values.
  The list holds the names of control, grader and grade files. The build session read no content of these files.
- The prompts, the selectors and the rules of this page use no reply, no grade, no reason and no hidden check of these runs.

## Order of the steps

1. **Commit 1, this page.** It registers each rule and the program `scripts/research/second_change_collaboration.py`. No grade access and no card use come before it.
2. **Count.** `count` runs on the development server in client image 17, with no network. It reads the stored records with the hidden-check fields removed and prints counts only.
3. **Power.** `power` reads the counts and gives the power and the decision of each comparison.
4. **Commit 2.** It adds the counts, the power table and the decision of each comparison, as a dated addition. Nothing reads a grade before it.
5. **Stop rule.** If no comparison decides, the item stops after commit 2: no booking, no rental, no grade and no new reply.
6. If a comparison decides, the next steps come in a later commit, before their use:
   - an isolated program selects the version 4 runs whose first change was not good;
   - `rebuild` and `control` do for these runs what they did in the second-change test, with candidate 0;
   - a request that is not decided stays out, and a group with more than 1 in 10 requests not decided gets no result;
   - the power is calculated again on the decided requests. A comparison that falls below the rule becomes descriptive only;
   - then the proof calls, the replay calls, the apply step, the choices, the grade and the score, in this order.
7. The result page `second-change-collaboration-results.md` comes only if the replay runs.

## The blind count

The program reads each stored line through an allow-list or with these fields removed:
`observed`, `grade`, `grader_state`, `check`, `outcome`, `check_reason`, `grade_reason`, `grade_output`, `reason`, `output`, `obligations_met` and `grader_errors`.
It reads only `arm`, `client_image`, `requests_file`, `run`, `seed` and `task` from a run row. It does not run `select` of the second-change program, because that step reads stored states.

- **First and second change.** `change_positions` of the second-change program gives them: the first two work replies with a valid `write` or `edit` call.
- **Request.** The body of the second change. `sent_record` gives it: the work record in arm A, the first engine call with tools after it in arm B.
  For the second-change test, the program checks the stored reply and the request fingerprint against the manifest.
- **Test call of the first change.** A tool call after the first valid change call of the first-change reply, or a call of a work reply between the two changes.
  The call must have a result. A reply that the endpoint withheld reached no client, so its calls do not count.
- **Classifier.** The verified blind classifier of the [reconciliation page](client-test-evidence-reconciliation.md), SHA-256 `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3`.
  It reads the starting files, the active messages and the earlier tool history only. Its task input is a stripped copy of the suite: the start folder, the prompt, the messages and the stratum and runtime of `task.json`. The copy has no grader, no control and no grade file.
- **Test command.** The wide rule (Rule T wide) of that page, with passing and failing results: any exit status counts.
- **Match.** The test call and its result match by the tool-call identifier, in their order. A call identifier that occurs twice in the replies of a run is ambiguous and does not count.
- **Visible.** The result is in the exact second-change request one time, after the assistant message that made the call, with the text that the client sent and no other field. A removed, changed or repeated result is not visible.
- **Meaningful.** The classifier gives class `C2`, `C3a` or `C4`.
- **Eligible request.** A request with one or more visible, meaningful test results of the first change.
- **First arrival and retained.** A result arrives first in the request of the second change, or it arrived in an earlier request and stays visible. The count gives both, and their overlap.
- Each request counts one time. Earlier states, later actions and removed results do not count.

The count gives, for each source, group and arm: the requests, the requests with a visible test result, the eligible requests, first arrivals only, retained only, both, and the clean pairs.
It gives the same numbers as distinct tasks. It also gives the classes and the states of the results.

### The two denominators

- **Selected requests.** The 116 and 30 decided requests of the second-change test, and all 48 runs of version 4 with a second change.
- **All work requests of version 4.** The program also counts the published measure: work requests with a meaningful client test result at first arrival, of any exit status.
  It must give 60 of 1,212, as published. The two numbers differ in kind: the published number counts every work request of a run, and this replay counts one request at the second change of each run.

## Internal calls

Each internal call sends the stored request with its messages and the client's tools. Nothing of it changes, apart from the registered evidence removal.
The call appends one user message with the registered text and the candidate material, and adds the seed and the temperature.
The reply is one normal reply of the client form, with its tool calls.
The model sees no later turn, no grade and no new run of the code.

**Candidate material.** The text of the candidate and its tool calls, with no reasoning:

```text
Text of the reply:
{the content of the reply, or "(no text)"}

Tool calls of the reply, as JSON:
{a JSON list of {"name": ..., "arguments": ...}, or []}
```

**The reasoning of earlier turns.** The chat template of the model shows reasoning only after the last user message.
So the added user message hides the reasoning of the assistant messages after the user message before it.
The base candidates and D use the unchanged request, so they keep this reasoning. The check, the rewrite and the synthesis lose it.
This is a limit of the replay, and the page states it with each result.

### The check

The check call keeps the tools and sends `tool_choice` `none`. The temperature is 0.1.

```text
Another engineer proposed the reply below as the next step in this conversation. Check it.

<proposed_reply>
{candidate material}
</proposed_reply>

Check if the proposed reply is a correct next step for the task in this conversation.
Check each file change line by line against the demands of the user and the code that the conversation shows.
Give each problem that you find and how to correct it.
Do not call a tool. End your answer with one line that is exactly one of these two lines:
VERDICT: CORRECT
VERDICT: INCORRECT
```

**The strict verdict.** A check passes only when the last line of its content that is not empty is exactly `VERDICT: CORRECT`.
Each other reply fails: `VERDICT: INCORRECT`, a missing or changed line, a reply with a tool call, a reply cut at the output limit, and a call that failed.

### The rewrite

The rewrite call keeps the tools as stored. Its temperature is 0.8 times the temperature of the candidate.

```text
A first version of your next reply and a check of it are below.

<first_version>
{candidate material}
</first_version>

<check>
{the full content of the check}
</check>

Write your next reply again. Correct each problem that the check found, and keep the parts that are correct.
Answer as you answer the user, with the tool calls that are necessary.
```

### The synthesis

The synthesis call keeps the tools as stored. Its temperature is 0.3.

```text
Two versions of your next reply are below. Each one is a possible next step.

<version_1>
{candidate material}
</version_1>

<version_2>
{candidate material}
</version_2>

Compare the versions. Use the correct parts of each and leave out the errors.
Then give your next reply, as you answer the user, with the tool calls that are necessary.
```

## The calls of one request

The calls of one request and one evidence condition, in this order:

| Call | Name | Input | Temperature | Seed |
| ---: | --- | --- | ---: | ---: |
| 1 | b1 | The request | 0.3 | 1389001 |
| 2 | b2 | The request | 0.6 | 1389002 |
| 3 | c1 | Check of b1 | 0.1 | 1389003 |
| 4 | c2 | Check of b2 | 0.1 | 1389004 |
| 5 | r1 | Rewrite of b1 from c1 | 0.24 | 1389005 |
| 6 | r2 | Rewrite of b2 from c2 | 0.48 | 1389006 |
| 7 | k1 | Check of r1 (recheck) | 0.1 | 1389007 |
| 8 | k2 | Check of r2 (recheck) | 0.1 | 1389008 |
| 9 | s0 | Synthesis of b1 and b2 | 0.3 | 1389009 |
| 10 | s1 | Synthesis of r1 and r2 | 0.3 | 1389010 |
| 11 and later | d1, d2, ... | The request, unchanged | The engine default | 1389101, 1389102, ... |

- Each call runs, also when an arm does not use it. The program freezes the inputs of each call before it sends it.
- An arm uses the same call as another arm when the two need an equal call. **Each arm is charged the full cost of each call that it uses**, as if it ran alone.
- The proof calls have the seed 1389999. They are in a separate file and are not scored.
- The hidden condition uses the same seeds and settings.

### Arm C

1. b1 and b2. c1 and c2 check them. If one passes, C gives it. If both pass, C gives b1.
2. If none passes: r1 and r2, from the full content of c1 and c2. k1 and k2 check them. If one passes, C gives it. If both pass, C gives r1.
3. If none passes: C gives s1, the synthesis of r1 and r2.
4. If s1 failed, C gives the largest group of b1, b2, r1 and r2.

C has at most one check of each base candidate, one rewrite of each, one recheck of each rewrite and one synthesis: 9 calls.
C is charged only the calls on its own path.

**Changes from MARS** (section 9 of the lead report). MARS, light form: two agents at temperatures 0.3 and 0.6, one check pass, up to two check attempts and up to two improvement rounds, then a synthesis of the top three at 0.3, with a fall-back to the top check score.

- C has one rewrite round, not two, because the item gives one: check, rewrite, recheck, synthesis.
- C synthesizes the two rewrites. No check score is necessary to choose them.
- The check prompt asks for a coding check. The verdict has two values and a strict parser. The MARS parser looks for a word in the text, so "INCORRECT" also contains "CORRECT".
- The model has no "effort" setting that changes the reply. The [cost page](multi-call-cost.md#established) found that `low` and `high` change no token count. So the two agents differ only by their temperature and seed.

### The four cells

The cells use the same base candidates b1 and b2 in each evidence condition. Their steps are forced: no verdict selects in them.

| Cell | Its reply | If its call failed |
| --- | --- | --- |
| Neither | The largest group of b1 and b2 | — |
| Criticism | The largest group of r1 and r2 | A failed rewrite is replaced by its base candidate |
| Synthesis | s0 | The reply of the cell "neither" |
| Both | s1 | The reply of the cell "criticism" |

- The **interaction** is both − criticism − synthesis + neither.
- The **main effect of criticism** is ½ × ((criticism − neither) + (both − synthesis)). The **main effect of synthesis** is ½ × ((synthesis − neither) + (both − criticism)).
- The cells are not C. C stops when a check passes. The cells always do each step.

### Arm D

D sends the request with no change, apart from the seed and the output limit. The client sends no sampling values, so D uses the default sampling of the engine, as candidate 0 did.

- **Matched tokens.** For each arm X, C or a cell, D(X) has a budget equal to the generated tokens of the calls that X used on that request.
- D(X) uses d1, d2, ... in their order while budget is left. The output limit of each call is the smaller of 4,096 and the budget that is left.
  So the last call is cut at the balance. A call with an equal body, seed and limit is sent one time.
- D(X) gives the largest group of its replies.
- D does not reuse candidate 0 or another stored reply. The stored call had another slot state and another engine time, and C does not see candidate 0 either.

### The largest group and ties

- Two replies are equal when they change the same path and give the same syntax tree of the changed file. This is the rule of the [first-change test](first-change-candidates.md#selectors).
- The largest group gives its earliest reply. A tie goes to the group with the earliest reply.
- A reply with no change, a cut reply and a failed call are in no group. When no reply is in a group, the arm gives its earliest reply, and it is graded as it is.
- No selector reads a grade, a hidden check or the run of a reply.

## The evidence factor

- The **hidden copy** of a request is the request with the content of each client test result of the first change replaced by this text:
  `The result of this command is not shown.`
  The tool-call identifiers, the order, the schema, the calls and each other message stay the same.
- The program compares the two bodies. A **clean pair** differs only in the content of these tool results.
- A pair is not clean when a result is not visible one time, when the bodies differ in another place, or when a later message repeats or speaks of the result.
  - A repeat is a line of the result, with 8 or more characters and an outcome mark, in the text or reasoning of a later message.
    An outcome mark is a number followed by "passed", "failed", "error" or "errors", the word "Traceback", a word that ends in "Error", "FAILED" or "PASSED".
  - A later assistant message speaks of the result when its text or its reasoning has a form of "pass", "fail", "failure" or "error", the word "traceback", or a word that starts with "assert", in any case.
  This rule is strict: it can reject a pair that does not leak.
- In the hidden condition, b1, b2 and all later calls are made again from the hidden copy. D also uses the hidden copy.
- Only clean pairs are in the evidence comparison. A request with no clean pair runs in the visible condition only, and the count gives the reason.

## Measures

**The main outcome.** A reply is good when the state after its change and one run of the changed file meets each demand of the messages sent so far.
This is the main grade of the [second-change test](second-change-candidates.md#measures). It is the main outcome in each group.
The apply rule, the run of the changed file and the grade are those of the second-change test. The grader is `scripts/eval/grading.py`, on the development server only.

- **Value of a request** for a contrast of arm X against arm Y: good(X) − good(Y). For the interaction and the main effects, the formulas above.
- **Value of a task:** the mean of the values of its decided requests in the group. A task in several sources has all its requests in one mean.
- **Value of a group:** the mean of the task values. Each task has the same weight.
- **Absolute correctness:** the share of good replies of each arm, as the mean of the task shares and as a plain share.
- **Recovered and harmed:** against candidate 0 of the request (arm A or B). Recovered: candidate 0 is not good and the reply of the arm is good. Harmed: the opposite.
- **Interval:** a paired 95 % interval from 10,000 draws of whole tasks with the fixed seed 1389. A drawn task brings all its requests in all arms.
- **Effect of visibility:** visible − hidden for C and for each cell, on clean pairs. Also the change of the advantage over D, (X − D(X)) visible − (X − D(X)) hidden, and the change of the interaction. These two changes have intervals only.
- **Classes**, counted apart for each arm: no change, edit does not fit, refused path, cut reply, engine error and context too long. None of them is good.

### The comparison rule

- The test is the exact one-sided sign test `sign_test` of `scripts/eval/phase0_compare.py` on the task values. A task value of 0 drops out.
- It runs in each direction. **GAIN** when the probability for a gain is at or below the level. **BELOW** when the probability for a harm is at or below the level. **NO DIFFERENCE** in all other cases.
- With fewer than four tasks with a value that is not 0, the test cannot reach the level, so the outcome is NO DIFFERENCE.

### The families

Each group is a separate population with its own decisions. The page makes no claim on the groups together.

| Family | Tests in each group | Population | Level |
| --- | ---: | --- | --- |
| Primary | C against D(C) | All decided requests | 0.10 in each direction |
| Secondary | Each of the four cells against its own D, the two main effects and the interaction | All decided requests | Holm at 0.10 in each direction |
| Evidence | Visible − hidden for C and for each of the four cells | Clean pairs | Holm at 0.10 in each direction |

- **Holm.** Sort the probabilities of a family in one direction from small to large. The test at place i (from 1) passes when its probability and each smaller one are at or below 0.10 / (m − i + 1). m is the number of tests in the family.
- The power table uses 0.10 / m for a test of a family of m tests. This gives less power than Holm, so it is a lower bound.
- The recovered and harmed shares, the cost, the visibility changes and the second full try decide nothing.

### Result kinds

| Kind | When |
| --- | --- |
| Positive | GAIN in a comparison that decides |
| Negative | BELOW in a comparison that decides |
| Inconclusive | NO DIFFERENCE in a comparison that decides |
| Descriptive | The comparison has too little power. The page gives the numbers and intervals and no outcome word |
| Unavailable | The evidence comparison has no clean pair |
| Invalid | More than 1 in 10 requests of the group are not decided, or replies or grades are missing, or a rule was broken. The group gets no result |

A replay result is a proxy number in the sense of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 3. It does not admit or stop a mechanism by itself.
The result page names the parts that were on, off and not built, with a link to [the pipeline inventory](pipeline-inventory.md).

## Power and the decision to replay

The method is the simulation of the [v4 calibration](development-split-v4-calibration.md#coverage-and-statistical-power), applied to the registered test of each contrast.

- **Counts.** The actual number of decided requests of each task in the group, from the blind count. For the evidence factor, the number of clean pairs of each task.
  The suite size, the number of all requests and the number of seeds never replace the number of independent tasks.
- **Task difficulty.** A task is always good (33 %), never good (17 %), or good with its own chance from 10 % to 90 %. Each round draws the tasks again.
- **Dependence within a task.** All requests of a task share one chance, also when they come from different sources.
- **Shared candidates.** The two arms of a request depend on each other. The mechanism acts in 60 % of the requests. In 45 % of the others, the two arms part by chance. In the rest, they give the same result.
- **The cells.** Each of the three other cells parts from "neither" by the same rule, independently. A main effect lifts criticism and both. The interaction lifts both only.
- **Size of the gain.** Where the mechanism acts, the chance of a good reply rises so that the mean gain over all requests equals the true gain. A harm lowers it in the same way.
- **Rounds.** 4,000 rounds for each cell of the table, with the fixed seed 1389. Each cell starts again from the seed.
- **Shown values.** The power for a gain and for a harm at true gains of −10, 0, +5, +10, +15 and +20 percentage points (pp), the share of requests where the two arms differ, and the smallest gain with 80 % power (a bisection of 8 steps between 0 and 25 pp).
- **Sensitivity.** C against D at +10 pp with all tasks between 10 % and 90 %, with the mechanism acting in each request, and with one request for each task. Also the two groups of image 7 together.

**The decision rule.** A comparison decides only when it has 4 or more distinct tasks and a simulated power of 80 % or more for a gain at a true gain of +10 pp, at its level.

- +10 pp is a planning assumption for this one step. It changes no threshold of an earlier test, and no smallest useful gain of ADR 0027.
- A comparison with too little power is **descriptive only**. A comparison with no clean pair is **unavailable**.
- The level and the 80 % never become easier.
- **If no comparison decides, the item ends with this page, the counts, the power table, the limits and zero card use. Nothing is booked, rented or graded.**

## Budget and errors

- **Allowance.** One request and one evidence condition can use at most 98,304 generated tokens (24 calls of 4,096). The 10 internal calls can use 40,960. The D calls fill the rest.
  A call that would pass the allowance is not sent. It counts as a failed call.
- **Output limit.** 4,096 tokens for each call, as in the stored runs. D lowers it for its last call.
- **All inference counts:** each call, each repeat, each failed call and each cut reply, in the arm that uses it.
- **Engine error.** One repeat. The repeat counts. A second error is a failed call. A broken connection is an engine error.
- **Cut reply.** A reply that stops at the output limit is a cut reply. Its tokens count. A cut candidate is not applied and is not good. A cut check fails.
- **Missing usage.** A reply with no valid token count is charged its output limit. The result page gives the number of such calls.
- **Context too long.** A call that the engine refuses because the prompt is too long is a failed call, with no repeat. The result page gives the number for each call type.
- **A failed call** gives no reply. A failed base candidate or D call is in no group and is not good.
  A failed check call fails, and its rewrite is not sent: the rewrite is its base candidate.
  A cut check fails too, but its text goes to the rewrite. A failed rewrite is replaced by its base candidate. A failed synthesis gives the fall-back of its arm.
- **Missing data.** A request with a missing reply or grade after the repeats is not scored. More than 1 in 10 such requests in a group make the group invalid.
- The result page gives the actual tokens of each arm and its D, and the residual difference.

## Cost

- **Engine.** The engine, the model file and the settings of the [second-change test](second-change-candidates.md#fixed-settings), on the development card.
- **Order.** As found by the [cost of several model calls](multi-call-cost.md): the calls run one at a time on one fixed slot. The program erases the slot at the start of each request and condition, and not between its calls. The host prompt cache is off.
- **Measures.** For each arm: generated tokens, prompt tokens, calls, GPU seconds (prompt and generation time that the engine reports), latency (the sum of the call times on the path of the arm) and good replies for each 1,000 generated tokens and for each GPU hour.
- **Guard.** The GPU seconds for each 1,000 generated tokens of each arm and its D. When they differ by more than 5 %, the page says that the compute was not equal and gives the cause.
  D reuses the prompt that the slot holds, so its prompt time can be smaller.
- **Second full try.** A second full try of the task with a perfect choice, at the generated tokens of the arm, by the formula of the [first-change test](first-change-candidates.md#cost-and-baseline). It is a separate row and decides nothing.
- **Card.** The home card through `gemba-gpu-run`, at most 120 minutes for each booking. The replay never delays board item GF-1330.
  A rented card only through the rental guard, inside the shared limits of 50 US dollars and three machines. The hidden tests never go to a rented card.
- The proof calls come only after the power decision.

## Decisions under Part 8, section 8.9

**The form of an internal call.** The options were an added user message, an added system message, or a new conversation with the transcript as plain text.
The item keeps the stored messages and tools and appends the instructions. Part 4, section 4.4 of the plan says that the endpoint must not change the conversation to plain text and drop tool messages.
So each internal call appends one user message. The loss of reasoning that this causes is a stated limit.

**The check call keeps the tools.** The options were to remove the tools or to keep them with `tool_choice` `none`. The item keeps the client tools in each internal call.
So the check keeps them and sends `tool_choice` `none`, and the strict parser fails a check with a tool call.

**The strict verdict.** The MARS parser looks for a word, and "INCORRECT" contains "CORRECT". The item asks for a strict parser.
So only an exact last line passes, and each other form fails. A failure costs C a rewrite. It never makes a reply good.

**One rewrite round and the synthesis of the rewrites.** The item gives check, rewrite, recheck and synthesis, so C has one round. MARS can have two.
The synthesis uses the two rewrites. They are the latest versions, and this needs no check score. The synthesis is not checked, as in MARS.

**The fall-backs.** A failed rewrite keeps its base candidate, as MARS keeps the first solution when an improvement fails. A failed synthesis gives the reply of the arm without it.
These rules keep each arm a complete reply, and they are easy to read.

**D reuses no stored reply.** Reuse would save card time. But the stored call ran with another slot state and engine time, and C does not see candidate 0. So all D replies are new, and the cost is equal in kind.

**The families.** The item registers C against D apart from the components and the evidence. The groups are different images and kinds of task, which the item never pools.
So C against D is one test at 0.10 for each group. The seven component tests and the five evidence tests each are a Holm family at 0.10. The power uses the lower bound 0.10 / m.

**The hidden copy.** Removing only the results keeps the request otherwise equal. A repeated result can have two forms, so a pair with a repeat is not clean, and not cut. The leak rule is strict, because a wrong clean pair would bias the evidence factor.

**The version 4 upper bound.** The first-change state of version 4 needs a grade. The order of the item puts the grade after the decision. So the decision for version 4 uses all its second changes, an upper bound. If the bound gives too little power, the true population gives too little.

**The allowance and missing usage.** 98,304 tokens is above the largest use of the registered calls, so no arm runs out by design. A call with no token count is charged its limit, because the true count is not known and the charge must not be too small.

**The slot.** The cost page measured the prompt reuse on one slot. Sequential calls on one fixed slot use it. The erase at the start of each request keeps the requests apart.

**The main outcome in the new tasks.** The second-change test used "better" for the new tasks. This item names "good" as the main outcome. So "good" is the main outcome in each group.
The second-change test found 0 of 32 stored second changes passing on the new tasks. So the power of that group can be lower than the simulation shows.

## Limits of this replay

- The added user message hides the reasoning of the current turn from the check, the rewrite and the synthesis, but not from the base candidates or D.
  A result cannot separate the effect of the material from the effect of the lost reasoning.
- The replay does not run the client. A reply is graded after one run of the changed file, not after the rest of the run. A good reply here does not mean a delivered task.
- The input of the second-change test is a selected set, and the same runs gave the idea of that test.
- The base candidates use temperatures 0.3 and 0.6, and D uses the engine default. So "neither" against D also shows the effect of the temperature.
- The power simulation assumes the share of requests where a mechanism acts. The sensitivity rows show other values.
- One model, one engine, one card. The result says nothing about other models or clients.

## Commands

The count needs no booking and no grade. It runs on the development server in client image 17, with no network, because the classifier runs the tests of each start folder.

```bash
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 -e PYTEST_ADDOPTS="-p no:cacheprovider" \
  -v "$CHECKOUT:/repo:ro" -v "$INPUTS:/inputs:ro" -v "$OUT:/out" -w /tmp \
  --entrypoint python3 sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  -B /repo/scripts/research/second_change_collaboration.py count \
  --classifier /inputs/classify_blind.py --v3 /inputs/v3 --v4 /inputs/v4 \
  --calibration /inputs/calibration --gf1273 /inputs/second-change/private --private /out/rows.jsonl \
  /inputs/level1/a /inputs/level1/b /inputs/masking/a /inputs/masking/b /inputs/masking/c /inputs/count/b \
  > counts.json
python3 -B scripts/research/second_change_collaboration.py power counts.json > power.json
python3 -B scripts/research/second_change_collaboration.py --self-check
```

`power` runs anywhere, also on the published counts file. The self-check covers the blind field boundary, both source forms, first arrival and retained results, failing tests, repeated results, clean hiding and leaks, the exact test, the stop rule, the four-cell interaction and repeatability.

## Fingerprints

The program and the files that it imports, at commit 1:

| File | SHA-256 |
| --- | --- |
| `scripts/research/second_change_collaboration.py` | `76bf56a53d813cb22644cee850d0386240a0c00193d71786a6911bd2d56bad43` |
| `scripts/research/second_change_candidates.py` | `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac` |
| `scripts/research/first_change_candidates.py` | `0b1e93cc9543f1c266dce5216aa98bd8952a664036ba2f840a2ba4d3efd1ba8a` |
| `scripts/research/client_results.py` | `4a203ae61b5707cd8b774429cec1431dfebfc31d2ae1dea4963c02c82629c998` |
| `scripts/research/masking_replay.py` | `28aa5c569abbcd4b326d3579e58a1775072376d07b70846d541bf9d69bfe0e3a` |
| `scripts/eval/phase0_compare.py` | `fe2edb2f2b2e53d60ab2f180156539f88566b7f4a6a3af29d075d140c6e47d8c` |
| Blind classifier, private | `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3` |

### Seed scan

Before this page, a scan of the repository found no seed from 1389000 to 1389999.
A scan of the development server read the `seed` field of 200 `runs.jsonl` files, and searched each `.jsonl` file in the home folder for these seeds. It found none.
It did not open packed archives. Their records come from earlier items, and none of their published pages names a seed in this range.

## Addition of 2026-12-21: a correction of an input check before the count

This addition comes after commit 1 and before any count, power calculation, grade or card use.

- The first run of `count` stopped at the input check "a stored reply differs". It printed no count.
- The manifest of the second-change test stores the reply of the sent record. In an endpoint arm, this is the reply of the engine call, not the reply that reached the client. The program compared the reply of the work record.
- A probe printed only matches, counted by stored arm. Arm `a`: 49 of 49 match both replies. Arm `b`: 79 of 79, and arm `c`: 25 of 25, match the sent record only.
  Stored arm `c` is the masking test with masking off. It is an endpoint arm, so its candidate 0 is of kind B.
- The program now compares the reply of the sent record with the manifest. Nothing else changes.
- The SHA-256 of `scripts/research/second_change_collaboration.py` is now `0dbe970d071e07887de652bac9f099db5a5f94284587b70eae7153949e5af3c5`. The fingerprint table keeps the value of commit 1.

## Addition of 2026-12-21: counts, power and the decision

This addition comes before any grade access, booking, rental or new reply.

- `count` ran on the development server in client image 17 with no network. All input checks passed.
- It ran from a copy of the program with the SHA-256 `0dbe970d071e07887de652bac9f099db5a5f94284587b70eae7153949e5af3c5`.
- The count file is [`data/second-change-collaboration-counts.json`](data/second-change-collaboration-counts.json), SHA-256 `f4f01b717dc825357d9879ad8a5a29200347214639baf5e21cb9721c6dfa0b8a`. It holds counts only. A key that starts with "tasks" counts distinct tasks.
- The power file is [`data/second-change-collaboration-power.json`](data/second-change-collaboration-power.json). It is the unchanged output of `power` on the count file.
- The rows of each request, with the task names, stay in a private file on the development server.

### Checks of the count

- **Selected requests of the second-change test.** 121 on the first tasks: 116 decided and 5 "edit does not fit". 32 on the new tasks: 30 decided and 2 "edit does not fit". This agrees with the registered manifest.
- **Version 4, all work requests.** 60 of 1,212 work requests have a meaningful client test result at first arrival. This agrees with the [v4 calibration](development-split-v4-calibration.md).
- **Planning bound.** 3 version 4 requests with a visible test result of the first change, on 2 tasks, with no first arrival. This agrees with the planning count.
- Each of the 48 final v4 runs has a second change, so version 4 has 48 requests on 24 tasks.

### Counts of each source

Requests, with distinct tasks in parentheses. "Visible test" is a request with one or more visible test results of the first change. "Eligible" is a request with one or more visible results of class C2, C3a or C4.

| Source | Group | Stored arm | Decided requests | Visible test | Eligible | First arrival only | Retained only | Both | Clean pairs |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1 check, bare engine | 24 first tasks | a | 21 (15) | 0 | 0 | 0 | 0 | 0 | 0 |
| Level 1 check, endpoint | 24 first tasks | b | 17 (12) | 0 | 0 | 0 | 0 | 0 | 0 |
| Masking test, bare engine | 24 first tasks | a | 26 (7) | 0 | 0 | 0 | 0 | 0 | 0 |
| Masking test, masking on | 24 first tasks | b | 28 (7) | 1 (1) | 1 (1) | 1 (1) | 0 | 0 | 1 (1) |
| Masking test, masking off | 24 first tasks | c | 24 (6) | 1 (1) | 1 (1) | 1 (1) | 0 | 0 | 1 (1) |
| Count on the new tasks, endpoint | 12 new tasks | b | 30 (12) | 19 (7) | 13 (5) | 0 | 13 (5) | 0 | 0 |
| Calibration of split v4, bare engine | 24 v4 tasks | a | 48 (24) | 3 (2) | 3 (2) | 0 | 3 (2) | 0 | 0 |

- **Classes of the visible results**, one count for each result: new tasks C1 9, C2 16, C6 14; masking on C4 1; masking off C4 1; version 4 C2 3, C6 3.
  - **Correction of 2026-12-21.** The line above counts all test results of the first change, visible or not. On the new tasks, 2 of the 39 results are not visible: one C2 and one C6, in one request that is not eligible. So the classes of the 37 visible results of the new tasks are C1 9, C2 15, C6 13. All results of the other sources are visible, so their numbers are correct. The "class" keys of the count file also count all results. The count file, the eligible requests, the power values and the decision do not change.
- **Results that are not visible:** on the new tasks, 2 results of the first change are not in the second request.
- **Why a pair is not clean:** in all 16 eligible requests without a clean pair, a later message repeats or speaks of the result.
- **For each group:** the first tasks have 2 eligible requests on 1 task, and both are clean pairs. The new tasks have 13 eligible requests on 5 tasks, with no clean pair. Version 4 has 3 eligible requests on 2 tasks, with no clean pair.

**Why these numbers differ from the published 60 of 1,212.** The published number counts each work request of a run where a meaningful result arrives, of any change and at any position.
This count takes one request of each run, at the second change, and only the results of tests of the first change that are still visible in it.
In version 4, only 3 of the 48 second-change requests hold such a result, and each one arrived in an earlier request. So the published first arrivals are at other positions.

### Power table

4,000 rounds for each cell, seed 1389. "Gain found at 0 pp" is the share of rounds that give GAIN when there is no true gain.

| Group | Comparison | Population | Tasks | Requests | Level | Power for a gain at +10 pp | Power for a harm at −10 pp | Gain found at 0 pp | Smallest gain with 80 % power | Decision |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- |
| 24 first tasks | C against D | all decided requests | 16 | 116 | 0.10 | 61.0 % | 62.4 % | 5.8 % | 14.6 pp | descriptive only |
| 24 first tasks | cell against its D | all decided requests | 16 | 116 | 0.10 / 7 | 19.1 % | 25.6 % | 0.2 % | above 25 pp | descriptive only |
| 24 first tasks | main effect | all decided requests | 16 | 116 | 0.10 / 7 | 37.2 % | 43.4 % | 0.6 % | 20.8 pp | descriptive only |
| 24 first tasks | interaction | all decided requests | 16 | 116 | 0.10 / 7 | 14.2 % | 16.9 % | 0.6 % | above 25 pp | descriptive only |
| 24 first tasks | visible against hidden | clean pairs | 1 | 2 | 0.10 / 5 | 0.0 % | 0.0 % | 0.0 % | above 25 pp | descriptive only |
| 12 new tasks | C against D | all decided requests | 12 | 30 | 0.10 | 26.9 % | 27.9 % | 2.8 % | above 25 pp | descriptive only |
| 12 new tasks | cell against its D | all decided requests | 12 | 30 | 0.10 / 7 | 1.4 % | 1.4 % | 0.0 % | above 25 pp | descriptive only |
| 12 new tasks | main effect | all decided requests | 12 | 30 | 0.10 / 7 | 6.8 % | 8.8 % | 0.0 % | above 25 pp | descriptive only |
| 12 new tasks | interaction | all decided requests | 12 | 30 | 0.10 / 7 | 1.7 % | 2.5 % | 0.0 % | above 25 pp | descriptive only |
| 12 new tasks | visible against hidden | clean pairs | 0 | 0 | 0.10 / 5 | — | — | — | — | unavailable |
| 24 v4 tasks | C against D | all decided requests | 24 | 48 | 0.10 | 46.5 % | 45.4 % | 4.0 % | 16.7 pp | descriptive only |
| 24 v4 tasks | cell against its D | all decided requests | 24 | 48 | 0.10 / 7 | 10.3 % | 11.7 % | 0.1 % | above 25 pp | descriptive only |
| 24 v4 tasks | main effect | all decided requests | 24 | 48 | 0.10 / 7 | 30.1 % | 31.1 % | 0.4 % | 18.8 pp | descriptive only |
| 24 v4 tasks | interaction | all decided requests | 24 | 48 | 0.10 / 7 | 8.1 % | 9.4 % | 0.6 % | above 25 pp | descriptive only |
| 24 v4 tasks | visible against hidden | clean pairs | 0 | 0 | 0.10 / 5 | — | — | — | — | unavailable |

| Group | Comparison | 0 pp | +5 pp | +10 pp | +15 pp | +20 pp | Requests where the arms differ, at +10 pp |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 first tasks | C against D | 5.8 % | 32.7 % | 61.0 % | 81.5 % | 92.5 % | 20.6 % |
| 24 first tasks | cell against its D | 0.2 % | 5.5 % | 19.1 % | 38.2 % | 57.4 % | 20.6 % |
| 24 first tasks | main effect | 0.6 % | 13.0 % | 37.2 % | 60.9 % | 78.2 % | 32.8 % |
| 24 first tasks | interaction | 0.6 % | 5.0 % | 14.2 % | 26.9 % | 41.6 % | 28.9 % |
| 24 first tasks | visible against hidden | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 20.2 % |
| 12 new tasks | C against D | 2.8 % | 11.4 % | 26.9 % | 44.9 % | 63.2 % | 20.5 % |
| 12 new tasks | cell against its D | 0.0 % | 0.2 % | 1.4 % | 4.1 % | 9.5 % | 20.5 % |
| 12 new tasks | main effect | 0.0 % | 1.2 % | 6.8 % | 15.6 % | 28.0 % | 33.0 % |
| 12 new tasks | interaction | 0.0 % | 0.4 % | 1.7 % | 3.9 % | 7.8 % | 29.3 % |
| 24 v4 tasks | C against D | 4.0 % | 18.8 % | 46.5 % | 73.0 % | 89.9 % | 20.6 % |
| 24 v4 tasks | cell against its D | 0.1 % | 2.1 % | 10.3 % | 30.5 % | 55.5 % | 20.6 % |
| 24 v4 tasks | main effect | 0.4 % | 7.5 % | 30.1 % | 60.4 % | 84.5 % | 32.9 % |
| 24 v4 tasks | interaction | 0.6 % | 2.8 % | 8.1 % | 18.8 % | 33.9 % | 29.1 % |

| Group | Assumption | Power of C against D for a gain at +10 pp |
| --- | --- | ---: |
| 24 first tasks | all tasks between | 49.7 % |
| 24 first tasks | the mechanism acts in each request | 55.4 % |
| 24 first tasks | one request for each task | 12.6 % |
| 12 new tasks | all tasks between | 26.4 % |
| 12 new tasks | the mechanism acts in each request | 26.0 % |
| 12 new tasks | one request for each task | 5.9 % |
| 24 v4 tasks | all tasks between | 36.7 % |
| 24 v4 tasks | the mechanism acts in each request | 40.9 % |
| 24 v4 tasks | one request for each task | 23.1 % |
| image 7, first and new tasks together | pooled, descriptive only | 73.5 % |

- The visible against hidden comparison on the first tasks has one task, so it can never give a probability at or below its level.
- The v4 numbers use all 48 second changes, an upper bound. The true population of version 4, the runs whose first change was not good, is smaller, so its power is lower.
- The row of the two groups of image 7 together is a sensitivity row. It decides nothing, and it stays below 80 %.

### Decision

**No comparison decides.** C against D has the most power in each group: 61.0 % on the first tasks, 26.9 % on the new tasks and 46.5 % on the v4 tasks, at a true gain of +10 pp. The rule needs 80 %.
The components and the interaction have less power, because their family has seven tests. The evidence factor is descriptive only on the first tasks (1 task) and unavailable in the other two groups (no clean pair).

So, by the stop rule:

- The item ends with this page, the counts, the power table and the limits.
- No booking, no rental, no grade and no new reply. The card use is zero.
- The replay commands are not added, and the result page `second-change-collaboration-results.md` does not exist.
- No proof call ran, so seed 1389999 is not used. No seed of this page is used.

**The answer to the reassessment.** The 60-task suite adds 24 tasks at the second change. This is not enough evidence coverage to resume stage 1A at the second change with the registered rule.
- On the v4 tasks, C against D has 46.5 % power for a gain of +10 pp. A gain needs to be 16.7 pp or more for 80 % power.
- The client test result of the first change is visible and meaningful in 3 of 48 v4 second-change requests, and none of them has a clean pair.

This is not a result about collaborative reasoning. It is not a GAIN, a BELOW or a NO DIFFERENCE. By [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), no mechanism is admitted or stopped. Collaborative reasoning stays not built and eligible.

### Planning note

This note decides nothing and changes no rule. It uses the function `power` of the program, with the registered settings, for task counts that do not exist yet.

| Decided requests in each task | Tasks | Power of C against D for a gain at +10 pp |
| ---: | ---: | ---: |
| 2 | 30 | 55.7 % |
| 2 | 48 | 75.6 % |
| 2 | 60 | 82.6 % |
| 3 | 30 | 69.9 % |
| 3 | 36 | 77.5 % |
| 3 | 42 | 83.1 % |
| 3 | 48 | 87.3 % |

So C against D needs about 60 independent tasks with 2 decided second changes each, or about 42 tasks with 3 each. Each of these requests must come after a first change that was not good.
A test of the evidence factor also needs second-change requests where the client test result of the first change is visible and the model does not repeat it in a later message.

```bash
cd scripts/research && python3 -B -c 'import second_change_collaboration as m; print(m.power([3] * 42, "C against D", 0.10)[0])'
```

## Addition of 2026-12-21: a cleanup of the program after the count

SonarQube Cloud, the code scanner of the pull request, found repeated texts and three hard expressions in the program. This addition records the correction. No rule, count, power value or decision changes.

- Eight texts that the program repeats are now named constants with the same values.
- The two search patterns for an outcome mark and for a word about a result have a simpler form. They find the same texts. The old and the new patterns agree on 19,652 invented texts.
- One nested condition of the power simulation is now two statements.
- The SHA-256 of `scripts/research/second_change_collaboration.py` is now `ad531e92f1f46b48198220fd5c0f7814160912c785a982b4f3fe0faa26139bb6`. The earlier values stay in the text above.

`count` ran again on the same records with this program, and `power` ran again on the count file. The counts, the private rows and the power table are byte for byte the same as before. No grade was read, and the card use stays zero.
