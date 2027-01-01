# Collaborative reasoning at the second file change: the integrated round

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Registered on 2026-12-25 (UTC). Board item GF-1389, stage 1A. Part 3a, section 3a.4, Part 5, section 5.7 and Part 8, section 8.9 of the 4.0 plan.

**The registration below holds no count.** It fixes the rules before the first count. The counts, the power and the decisions come later as a dated addition.
This page needs no new model call, no grade and no graphics card.

## The question

[The registered replay](second-change-collaboration.md) asks if a check, a rewrite and a synthesis by the one model give more good replies than independent replies with the same generated tokens.
Its blind count found that no comparison has enough power. The largest power was 61.0 %, and the rule needs 80 %.

[The integrated round of the evidence chain](integrated-round-evidence-chain.md) then made 900 new stored runs.
This page counts the second changes in these runs. It answers one question: **do the new runs give a comparison enough power for a replay?**

## The rules that stay the same

All rules of [the registered replay](second-change-collaboration.md) stay the same: its arms, prompts, call order, selectors, verdict rule, families and levels.
The terms "second change", "visible", "meaningful", "eligible request" and "clean pair" have the same definitions.

The decision rule also stays the same. A comparison decides only when it has 4 or more distinct tasks and a simulated power of 80 % or more, at a true gain of +10 percentage points (pp) and at its level.
The +10 pp is a planning assumption. The simulation has 4,000 rounds for each value and the seed 1389.

## Input

The input is the 900 stored runs of the integrated round: 60 tasks, the seeds 80 to 84 and three arms.

| Item | Value |
| --- | --- |
| Run list of `bare` | 300 runs, SHA-256 `f35dcb9a8718abf437b37e48e16722c1c1531d6afdc14d25a0bb7d9a81c484b8` |
| Run list of `level1` | 300 runs, SHA-256 `e496e5e72aabcc57c215cf753ec57befdb9cbb042f5a990c1f12ef103db50cea` |
| Run list of `chain` | 300 runs, SHA-256 `fd0606ebf6c017eba5f98cb8586762ec6306a0f8d1802b4da4623a998e79cd0d` |
| `MANIFEST.sha256` of the records | 8,426 files, SHA-256 `e87b4f4b64b7a54b4427ee2a17ddad1c89322788efbc95ec903427f5e66b3491` |
| Suite | Private tag `phase0-development-split-v4`, commit `c2df0bdff106745223c5bd7aebc41f9c524dce22` |
| `suite.json` of this suite | SHA-256 `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc` |
| `suite.json` of split v3, for the groups only | Private tag `phase0-development-split-v3`, SHA-256 `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| Client image 17 | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Blind classifier, private | SHA-256 `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3` |

The runs come from a rented graphics card, and the engine had two slots. The registered replay uses the home card and one fixed slot.
A replay on the home card must state this difference with its result.

### Arms of the round

| Folder | Path of a request | Stored arm of the program | Use here |
| --- | --- | --- | --- |
| `bare` | client, engine | a | Deciding population |
| `level1` | client, endpoint, engine | b | Deciding population |
| `chain` | client, endpoint with the evidence chain, engine | b | Description only |

- The folder gives the arm. The field `arm` of a run row has the value "B" for both `level1` and `chain`, so the program does not use it.
- **`chain` is in no power row.** Its endpoint adds test facts to the last message of many requests, and it can replace a reply. So its requests are not the requests of the product default.

### Groups

| Group | Tasks | How the program finds them |
| --- | ---: | --- |
| 24 first tasks | 24 | The 24 lowest task numbers of split v3 |
| 12 new tasks | 12 | The 12 other tasks of split v3 |
| 24 v4 tasks | 24 | The tasks of split v4 that are not in split v3 |

Each group stays separate and has its own decision. One row has all 60 tasks together. It is a sensitivity row, and it decides nothing.

### Exclusions

- A run with fewer than two valid file changes has no second change. The page gives the number of these runs.
- **Rule for the engine request.** In `level1` and `chain`, the request of a work record is its own first engine call with tools.
  An own engine call comes after this work record and before the next work record. The program never takes a later one.
  A second change stays out when its work record has no own engine call with tools, or when the engine refused this first call.
  The page gives the number of these second changes by arm and group.
  In `bare`, the work record itself is the engine request. It stays out when the engine refused it.
- The runs of the smoke check, with seed 99, stay out.
- These counts never join the counts on client image 7, and the page does not compare the two.

## The count

The program is `scripts/research/second_change_collaboration.py`. It has a new command, `count-round`. The old command `count` stays.

**Input checks.** The program stops with a message, and prints no count, when one of these checks fails:

- the SHA-256 of each run list, the manifest, the classifier and the two `suite.json` files;
- in each arm, exactly one run for each of the 60 tasks and each of the seeds 80 to 84, thus 300 rows;
- client image 17 in each row;
- the SHA-256 of each request file against the manifest, before the program reads this file.

**Numbers for each arm and group,** with the distinct tasks of each number:

- the second-change requests;
- the requests with a visible test result of the first change;
- the eligible requests;
- the clean pairs.

**Each number is an upper bound.** The registered replay uses only runs whose first change was not good. This state needs a grade, and this count reads no grade.
When an upper bound has too little power, the true population also has too little.

**Descriptions that decide nothing:**

- The work requests where a meaningful client test result arrives for the first time, at any position of the run.
  For these requests, the hidden copy hides all test results that arrive in the same request. The clean-pair rule is the registered one.
  A request with no own engine call by the rule above has no clean pair, and the page gives the number.
- The test results with no class for each arm. This is class `C6` of the classifier: it cannot find which test ran, or no test ran.

**Power.** The deciding population of a group is all its second-change requests in `bare` and `level1` together. All requests of a task share one chance of a good reply.
The clean pairs of `bare` and `level1` are the population of the comparison of visible and hidden results.
The power table has C against D, one cell against its D, the main effect, the interaction, and visible against hidden results.
Each row has one decision: decides, descriptive only or unavailable.

## Who read what before this page

- The plan session read the format of the records on the development server. Its script parsed whole rows, with the grade fields.
  It printed only field names, numbers of rows, seeds, arms, image IDs and message roles. It counted no second change.
- The plan session also calculated the power for invented, equal counts, with 1,500 rounds. For a group of 24 tasks, C against D reached about 81 % with 5 requests for each task.
- The build session is the session of board item GF-1389 that wrote the program and this page. It also made the count of the registered replay.
  It read the format of the records with the hidden-check fields removed. It printed field names and the numbers of the record kinds and states, for example the refused requests.
  It counted no second change and no test result.
- The build session read the published page of the integrated round, with its delivered runs of each arm. No rule here uses these results.
- `count-round` removes the hidden-check fields from each line before it uses the line. It runs with no network.

## Order of the steps

1. **Commit 1:** this registration, the program and its self-check. No count comes before it.
2. The count runs two times on the development server from the program of commit 1. The two outputs must have the same bytes.
3. `power` reads the count file and gives the power and the decision of each comparison.
4. **Commit 2:** the counts, the power table and the decisions, as a dated addition.
5. If a comparison decides, the replay is a later and separate step. It first selects the runs whose first change was not good, and it calculates the power again on them.
6. If no comparison decides, the work stops there. The page then names no other input.

## Commands

```bash
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 -e PYTEST_ADDOPTS="-p no:cacheprovider" \
  -v "$CHECKOUT:/repo:ro" -v "$ROUND:/round:ro" -v "$INPUTS:/inputs:ro" -v "$OUT:/out" -w /tmp \
  --entrypoint python3 sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  -B /repo/scripts/research/second_change_collaboration.py count-round \
  --classifier /inputs/classify_blind.py --v3-list /inputs/v3-suite.json --round /round --private /out/rows.jsonl \
  > counts.json
python3 -B scripts/research/second_change_collaboration.py power counts.json > power.json
python3 -B scripts/research/second_change_collaboration.py --self-check
```

## The program

The new part of the program is one function for the rows of an arm folder, the command `count-round` and its input checks.
`power` now calculates its rows in four processes. Each value starts again from the seed, so the values do not change.
On the published count file of the registered replay, the new program gives the published power file byte for byte.

| File at commit 1 | SHA-256 |
| --- | --- |
| `scripts/research/second_change_collaboration.py` | `8e9430b83e3233411fffd2ba151cc80deac3d0c13552e9d3e7f17fd9e0d0e414` |
| `scripts/research/second_change_candidates.py` | `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac` |

## Addition of 2026-12-25: counts, power and the decisions

This addition comes before any grade access, booking, rental or new reply.

- The count ran from commit `54d1137d931460e09169c542de889b0da0bce9c5`, which holds the registration. This commit is from 19:25:39 UTC. The program had the SHA-256 of the table above.
- The first count started on 2026-12-25 at 19:25:42 UTC. Two separate runs worked at the same time and ended at 19:34:54 UTC.
- The two runs gave the same bytes, for the count file and for the private rows. All input checks passed.
- The counts ran in client image 17 with no network, from read-only folders.
- The manifest check of the records passed before and after the count, for all 8,426 files.
- The count file is [`data/second-change-integrated-round-counts.json`](data/second-change-integrated-round-counts.json), SHA-256 `51253779ce56952e16351c21f3b9e8f219c0cd7d7e78e66837df3a0d5cd3aa5a`. It holds counts only. A key that starts with "tasks" counts distinct tasks.
- The power file is [`data/second-change-integrated-round-power.json`](data/second-change-integrated-round-power.json). SHA-256 `7734abd6e16964249ac36bd0ad6d54404e3bbb6dcb434fc595c60f42fa75226d`. It is the unchanged output of `power` on the count file.
- The rows of each request, with the task names, stay in a private file on the development server.

### Counts of each arm and group

The table gives requests, with distinct tasks in parentheses. "Visible test" is a request with one or more visible test results of the first change. "Eligible" is a request with one or more visible results of class C2, C3a or C4.
**Each number is an upper bound,** because this count does not know if the first change was good.

| Arm | Group | Second-change requests | Visible test | Eligible | First arrival only | Retained only | Both | Clean pairs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bare` | 24 first tasks | 59 (22) | 0 | 0 | 0 | 0 | 0 | 0 |
| `bare` | 12 new tasks | 51 (12) | 33 (9) | 21 (5) | 0 | 20 (5) | 1 (1) | 0 |
| `bare` | 24 v4 tasks | 120 (24) | 4 (2) | 4 (2) | 0 | 4 (2) | 0 | 0 |
| `level1` | 24 first tasks | 75 (22) | 1 (1) | 1 (1) | 0 | 1 (1) | 0 | 1 (1) |
| `level1` | 12 new tasks | 51 (11) | 27 (7) | 18 (5) | 1 (1) | 17 (5) | 0 | 3 (2) |
| `level1` | 24 v4 tasks | 120 (24) | 7 (3) | 7 (3) | 1 (1) | 6 (2) | 0 | 1 (1) |
| `chain`, description only | 24 first tasks | 68 (23) | 0 | 0 | 0 | 0 | 0 | 0 |
| `chain`, description only | 12 new tasks | 51 (11) | 27 (7) | 17 (5) | 0 | 17 (5) | 0 | 1 (1) |
| `chain`, description only | 24 v4 tasks | 119 (24) | 7 (2) | 7 (2) | 0 | 7 (2) | 0 | 0 |

- **The rule for the engine request excludes no second change.** The number is 0 in each arm and group.
- The other runs have fewer than two valid file changes. The next table gives their number.
- Most eligible requests have no clean pair, because a later message repeats or speaks of the result.

### Descriptions that decide nothing

"First arrivals" are the work requests where a meaningful client test result arrives for the first time, at any position of the run. The table gives requests, with distinct tasks in parentheses.

| Arm | Group | Runs | Runs with fewer than two changes | Test results | Test results with no class | First arrivals | First arrivals, clean pairs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bare` | 24 first tasks | 120 | 61 | 29 | 0 | 27 (7) | 27 (7) |
| `bare` | 12 new tasks | 60 | 9 | 238 | 57 | 88 (11) | 88 (11) |
| `bare` | 24 v4 tasks | 120 | 0 | 365 | 129 | 170 (24) | 170 (24) |
| `level1` | 24 first tasks | 120 | 45 | 27 | 0 | 27 (8) | 27 (8) |
| `level1` | 12 new tasks | 60 | 9 | 252 | 51 | 112 (9) | 112 (9) |
| `level1` | 24 v4 tasks | 120 | 0 | 384 | 133 | 178 (24) | 178 (24) |
| `chain` | 24 first tasks | 120 | 52 | 24 | 0 | 24 (9) | 0 |
| `chain` | 12 new tasks | 60 | 9 | 186 | 31 | 87 (9) | 1 (1) |
| `chain` | 24 v4 tasks | 120 | 1 | 378 | 126 | 210 (24) | 16 (12) |

- The test results with no class are 186 of 632 in `bare`, 184 of 663 in `level1` and 157 of 588 in `chain`.
- Each first arrival has its own engine request.
- In `bare` and `level1`, each first arrival has a clean pair. In `chain`, 17 of 321 have one. A possible cause is the test facts that the chain adds to the request. This page did not test this cause.

### Power table

The population is `bare` and `level1` together. Each cell has 4,000 rounds, with the seed 1389. "Gain found at 0 pp" is the share of rounds that give GAIN when there is no true gain.

| Group | Comparison | Population | Tasks | Requests | Level | Power for a gain at +10 pp | Power for a harm at −10 pp | Gain found at 0 pp | Smallest gain with 80 % power | Decision |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- |
| 24 first tasks | C against D | all decided requests | 24 | 134 | 0.10 | 77.5 % | 77.0 % | 9.5 % | 10.5 pp | descriptive only |
| 24 first tasks | cell against its D | all decided requests | 24 | 134 | 0.10 / 7 | 44.6 % | 45.0 % | 1.0 % | 16.8 pp | descriptive only |
| 24 first tasks | main effect | all decided requests | 24 | 134 | 0.10 / 7 | 66.0 % | 67.1 % | 1.1 % | 12.5 pp | descriptive only |
| 24 first tasks | interaction | all decided requests | 24 | 134 | 0.10 / 7 | 26.1 % | 27.6 % | 0.9 % | 23.6 pp | descriptive only |
| 24 first tasks | visible against hidden | clean pairs | 1 | 1 | 0.10 / 5 | 0.0 % | 0.0 % | 0.0 % | above 25 pp | descriptive only |
| 12 new tasks | C against D | all decided requests | 12 | 102 | 0.10 | 65.7 % | 68.2 % | 5.4 % | 14.0 pp | descriptive only |
| 12 new tasks | cell against its D | all decided requests | 12 | 102 | 0.10 / 7 | 16.3 % | 24.2 % | 0.1 % | above 25 pp | descriptive only |
| 12 new tasks | main effect | all decided requests | 12 | 102 | 0.10 / 7 | 30.6 % | 45.6 % | 0.1 % | above 25 pp | descriptive only |
| 12 new tasks | interaction | all decided requests | 12 | 102 | 0.10 / 7 | 10.6 % | 17.2 % | 0.1 % | above 25 pp | descriptive only |
| 12 new tasks | visible against hidden | clean pairs | 2 | 3 | 0.10 / 5 | 0.0 % | 0.0 % | 0.0 % | above 25 pp | descriptive only |
| 24 v4 tasks | C against D | all decided requests | 24 | 240 | 0.10 | 95.4 % | 95.7 % | 7.3 % | 6.9 pp | decides |
| 24 v4 tasks | cell against its D | all decided requests | 24 | 240 | 0.10 / 7 | 71.9 % | 75.2 % | 0.7 % | 11.1 pp | descriptive only |
| 24 v4 tasks | main effect | all decided requests | 24 | 240 | 0.10 / 7 | 91.8 % | 93.0 % | 0.9 % | 7.9 pp | decides |
| 24 v4 tasks | interaction | all decided requests | 24 | 240 | 0.10 / 7 | 46.6 % | 50.7 % | 1.0 % | 15.6 pp | descriptive only |
| 24 v4 tasks | visible against hidden | clean pairs | 1 | 1 | 0.10 / 5 | 0.0 % | 0.0 % | 0.0 % | above 25 pp | descriptive only |

In the next table, each percentage below a gain is the power at this true gain.

| Group | Comparison | 0 pp | +5 pp | +10 pp | +15 pp | +20 pp | Requests where the arms differ, at +10 pp |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 first tasks | C against D | 9.5 % | 44.4 % | 77.5 % | 94.2 % | 98.9 % | 20.6 % |
| 24 first tasks | cell against its D | 1.0 % | 14.7 % | 44.6 % | 73.0 % | 90.1 % | 20.6 % |
| 24 first tasks | main effect | 1.1 % | 24.3 % | 66.0 % | 90.1 % | 97.8 % | 33.1 % |
| 24 first tasks | interaction | 0.9 % | 8.8 % | 26.1 % | 48.9 % | 69.2 % | 29.2 % |
| 24 first tasks | visible against hidden | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 21.0 % |
| 12 new tasks | C against D | 5.4 % | 35.0 % | 65.7 % | 82.8 % | 92.0 % | 20.5 % |
| 12 new tasks | cell against its D | 0.1 % | 3.8 % | 16.3 % | 31.2 % | 45.9 % | 20.5 % |
| 12 new tasks | main effect | 0.1 % | 11.1 % | 30.6 % | 49.5 % | 62.4 % | 33.3 % |
| 12 new tasks | interaction | 0.1 % | 3.3 % | 10.6 % | 21.4 % | 33.1 % | 29.3 % |
| 12 new tasks | visible against hidden | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 20.5 % |
| 24 v4 tasks | C against D | 7.3 % | 61.2 % | 95.4 % | 99.8 % | 100.0 % | 20.6 % |
| 24 v4 tasks | cell against its D | 0.7 % | 25.8 % | 71.9 % | 95.8 % | 99.2 % | 20.6 % |
| 24 v4 tasks | main effect | 0.9 % | 45.6 % | 91.8 % | 99.2 % | 99.9 % | 33.0 % |
| 24 v4 tasks | interaction | 1.0 % | 13.9 % | 46.6 % | 77.8 % | 92.3 % | 29.2 % |
| 24 v4 tasks | visible against hidden | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 21.0 % |

The next table is a sensitivity table. It decides nothing.

| Group | Assumption | Power of C against D for a gain at +10 pp |
| --- | --- | ---: |
| 24 first tasks | all tasks between | 64.9 % |
| 24 first tasks | the mechanism acts in each request | 72.4 % |
| 24 first tasks | one request for each task | 23.1 % |
| 12 new tasks | all tasks between | 56.3 % |
| 12 new tasks | the mechanism acts in each request | 59.8 % |
| 12 new tasks | one request for each task | 5.9 % |
| 24 v4 tasks | all tasks between | 89.2 % |
| 24 v4 tasks | the mechanism acts in each request | 92.2 % |
| 24 v4 tasks | one request for each task | 23.1 % |
| client image 17, all 60 tasks together | pooled, descriptive only | 99.2 % |

### Decision

**Two comparisons decide, both on the 24 v4 tasks:**

- C against D has 95.4 % power for a true gain of +10 pp. A gain of 6.9 pp gives 80 % power.
- The main effect has 91.8 % power for a true gain of +10 pp. A gain of 7.9 pp gives 80 % power.

**All other comparisons are descriptive only:**

- On the 24 v4 tasks, one cell against its D has 71.9 % power, and the interaction has 46.6 %.
- On the 24 first tasks, C against D has the most power, with 77.5 %. This is below the limit of 80 %, so it does not decide.
- On the 12 new tasks, C against D has the most power, with 65.7 %.
- Visible against hidden results has one or two tasks in each group. The rule needs 4 or more. So the runs cannot test the effect of the client test result at the second change.

The row of all 60 tasks together has 99.2 % power. It is a sensitivity row, and it changes no decision.

**What this permits.** The registered replay can go on as a later and separate step, for the two comparisons on the 24 v4 tasks.
That step first selects the runs whose first change was not good, in isolation. Then it rebuilds the requests, does the control and calculates the power again on the selected requests.
A comparison that does not reach the rule in this second power check is descriptive only.

**What this does not show.**

- This is not a result about collaborative reasoning. No reply was made and no grade was read.
- The power is an upper bound. The 240 requests on the v4 tasks include runs whose first change was good. The replay does not use these runs, so its power is lower.
- The runs come from a rented card with two engine slots. A replay on the home card must state this.

No replay started. The card use of this page is zero.

## Addition of 2026-12-25: the program after the removal of the candidate step

The candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). Its research scripts left `dev` on 2026-12-25 at 19:18 UTC. The commit of the registration came seven minutes later, from a branch that did not have this change yet.
The program of this page imported two of these scripts. This addition records what changed after the count. No rule, count, power value or decision changes.

- `scripts/research/second_change_collaboration.py` stays on `dev`, because the later replay uses it.
- It now holds the input table of `count` and three small functions that it imported before. `second_change_candidates.py` and `first_change_candidates.py` are under the tag `research/4.0/candidate-step`.
- The sensitivity rows of `power` now also run in four processes.
- Five texts that the program repeated are now constants.
- The SHA-256 of the program is now `cb45fd5bc5e8fa7aebca92bec122334733b3c243b8d4230fa29dfcc71bfb288e`. The earlier value stays in the text above.

The new program ran again on the same inputs:

- `count-round` gave the same count file and the same private rows, byte for byte.
- `power` gave the power file of this page and the published power file of the registered replay, byte for byte.
- The manifest check of the records passed again after this count.

The old command `count` did not run again. Its input table and its functions have the same rules as before, and the self-check covers them.

The decision record says that candidate generation stays eligible for later research. So the decisions of this page stay valid.

## Addition of 2026-12-25 (UTC) for GF-1566

### Registration before selection

This step tests whether enough requests remain for the [registered replay](second-change-collaboration.md).
It ends with a second power check. It makes no model call and uses no graphics card.

**Population.** Use only the second changes of `bare` and `level1` on the 24 tasks new in split v4.
Use the private rows of GF-1389 in run-list order, with client image 17 and seeds 80 to 84.
Stop unless each arm has 120 second-change requests on these 24 tasks.
Exclude `chain`, the other 36 tasks and all records of client image 7.
The stored runs used a rented card with two engine slots. A later replay on the home card has one fixed slot.

**Frozen inputs.** The table gives the SHA-256 of each input. The two pack values agree with `audit/packs.sha256`.

| Input | SHA-256 or full identifier |
| --- | --- |
| Private rows of GF-1389, `rows-4.jsonl` | `b8ec3427321f6ac38da0042581c75f94de240ac8825e35e7c81e173c752a04ae` |
| `bare/runs.jsonl` | `f35dcb9a8718abf437b37e48e16722c1c1531d6afdc14d25a0bb7d9a81c484b8` |
| `level1/runs.jsonl` | `e496e5e72aabcc57c215cf753ec57befdb9cbb042f5a990c1f12ef103db50cea` |
| `MANIFEST.sha256` | `e87b4f4b64b7a54b4427ee2a17ddad1c89322788efbc95ec903427f5e66b3491` |
| `bare.tar.gz` | `7a783809dab87bca8821b81d54aa07364d9eca02cbabab7e72729fd0db26551a` |
| `level1.tar.gz` | `3196a9c8e5cc5cf286931a4950f79a68e0cdc31276101ebaba23a495a2b4fbed` |
| Split v4, `suite.json` | `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

**Selection.** Run the selection twice in isolation, without a network connection. Compare the hashes of the two private manifests.

1. Find the first two valid changes and the second engine request by the rules above.
2. Read the stored home grade after the first change. Count only the demands of messages the client had sent by then.
3. A passing check is good. A failed check is also good if later messages have demands and the folder meets every demand so far.
4. Count each unknown grade separately. Select only a known grade that is not good.

**Control.** The packed folder replaces the rebuild in the registered next steps.
The `observed` field of the second work request with a valid change holds the actual folder when that request arrived.
This avoids running any old shell command again.

1. Stream each pack once. Compare the stored replies with the graded records.
   Stop on a different hash or reply, a missing request file or a missing packed folder.
2. For each selected request, unpack that folder with a path filter. Make a temporary copy.
3. Apply candidate 0, the stored reply to the engine request, to the copy. Grade the change alone with `scripts/eval/grading.py`.
4. Compare the check result and the number of demands met with the stored grade after the second change.
   Use the messages sent through that work request. Remove both temporary folders.
5. Only the class `agrees` decides a request. If more than 1 in 10 selected requests remain undecided across both arms, the group is **Invalid**.
   An invalid group gets no result and no replay.

**Power.** Combine the decided requests of each task across both arms. Use the decided clean pairs for visible against hidden results.
Only C against D and the main effect can decide. Each needs at least 4 distinct tasks and at least 80 % power.
Keep the planning gain of +10 percentage points, 4,000 rounds, seed 1389 and the registered levels.
The other comparisons stay descriptive. A comparison without requests is unavailable.
The arms, prompts, call order, selectors and all other replay rules stay the same.
Start a later replay only for a comparison that decides. Stop if neither decides.

**Who read what.** The plan session parsed whole records and printed only field names, counts and the language field.
Before selection, the build session read the public reports, the programs and the input hashes.
It checked the record manifest and the form of paths in both packs. It used invented records for the self-check.
The selection reads the first grade. The control reads the second grade and runs the grader on the development server.
Only counts leave that server. The selection manifest and the control rows stay private with file mode `0600`.

**Program.** `scripts/research/second_change_replay.py` uses the row functions and the power simulation of `second_change_collaboration.py`.
It takes the change, demand and control rules and their required helpers from the tag `research/4.0/candidate-step`,
commit `34d0eb358bb4bd4a51929a76f82264abeff60592`.
It uses the existing valid-change parser. It omits the rebuild and command replay.

| Source in `scripts/research/` at the tag | SHA-256 |
| --- | --- |
| `first_change_candidates.py` | `0b1e93cc9543f1c266dce5216aa98bd8952a664036ba2f840a2ba4d3efd1ba8a` |
| `second_change_candidates.py` | `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac` |

The first two commands need the frozen inputs. Give `select` a new private folder. Give `control` the same folder.

```bash
program=scripts/research/second_change_replay.py
python3 -B "$program" select --round "$ROUND" --rows "$ROWS" --packs "$PACKS" --private "$PRIVATE"
python3 -B "$program" control --round "$ROUND" --rows "$ROWS" --packs "$PACKS" --private "$PRIVATE" > selection.json
python3 -B "$program" power selection.json > power.json
python3 -B "$program" --self-check
```

### Selection and control on 2026-12-25 (UTC)

Commit `bb38e0d08b01523e1394cb5abb1e22fb568d9f71` registered the rules and the program at 23:12:09.
The first selection started at 23:12:23. The second started at 23:13:12. Both finished by 23:13:51.
Each ran in client image 17 without a network connection and with read-only inputs.
The private manifests and the selection counts matched byte for byte.
The manifest has SHA-256 `01e352a8cfc8feefc13720257e491ea9e3d7cdbf56921d116673f922fe3a6ed0`.

The table gives requests with distinct tasks in parentheses. A task can occur in more than one column.

| Arm | Before selection | Good first change | Unknown grade | Selected |
| --- | ---: | ---: | ---: | ---: |
| `bare` | 120 (24) | 12 (3) | 0 (0) | 108 (22) |
| `level1` | 120 (24) | 12 (3) | 0 (0) | 108 (22) |

The control ran from 23:14:00 to 23:23:08 on the development server.
The program parsed whole records. Only the first grade affected selection.
All stored replies in the 240 request files matched between the packs and the graded records.
The manifest check passed for all 8,426 files before and after the control. Both packs kept their registered hashes.

| Control class or count | `bare` | `level1` |
| --- | ---: | ---: |
| Agrees | 100 | 100 |
| Check differs | 0 | 0 |
| Number of demands met differs | 0 | 0 |
| Grader error | 0 | 0 |
| No change | 0 | 0 |
| Edit does not fit | 8 | 8 |
| Refused path | 0 | 0 |
| Output limit | 0 | 0 |
| Decided requests | 100 | 100 |
| Distinct tasks with a decided request | 22 | 22 |

The control could not apply 16 edits. These requests stay out.
The undecided share was 16 of 216 (7.4 %). The group passes the 10 % limit.
The private control file has SHA-256 `ceebeadd4e7d5c425a0ae6a98a6690f4000f743e129d14775b0f0cf001389a43`.

### Second power check and decision on 2026-12-25 (UTC)

**The replay can start for C against D and the main effect only.**
Both comparisons exceed 80 % power on the 200 decided requests across 22 tasks.
The simulation used 4,000 rounds with seed 1389 and a true gain of +10 percentage points.
Fourteen tasks have 10 requests each, four have 9 each, two have 8 each and two have 4 each.

| Comparison | Tasks | Requests | Level | Rounds with a gain | Power | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| C against D | 22 | 200 | 0.10 | 3,701 | 92.525 % | decides |
| Cell against its D | 22 | 200 | 0.10 / 7 | 2,635 | 65.875 % | descriptive only |
| Main effect | 22 | 200 | 0.10 / 7 | 3,444 | 86.1 % | decides |
| Interaction | 22 | 200 | 0.10 / 7 | 1,648 | 41.2 % | descriptive only |
| Visible against hidden | 1 | 1 | 0.10 / 5 | 0 | 0 % | descriptive only |

Only one clean pair remained. It cannot meet the minimum of four tasks.
The power check measures the chance of detecting the assumed gain. It gives no evidence that collaborative reasoning improves replies.
This step made no booking, rental or model call. The replay remains a separate step.

| Public file | SHA-256 |
| --- | --- |
| [Selection and control counts](data/second-change-replay-selection.json) | `0a2b9ad7bf57a95fa00edc3765856784f7ee68acbe4c72173e39351793fe9c0e` |
| [Power and decisions](data/second-change-replay-power.json) | `cba67535dc7c9eec71f36088d2456d00a960bc55bc3c57ac08f16690c70ec86c` |

## Addition of 2026-12-26 (UTC) for GF-1569

This addition fixes the open points of the replay of the 200 decided requests. It registers the program.
It is in one commit with the program, before the first model call. A later addition gives this commit and the times.

The [registration](second-change-collaboration.md) gives the arms, prompts, seeds, temperatures, selectors, tests, levels and result kinds.
This addition changes none of them.
**Only C against D(C), the main effect of criticism and the main effect of synthesis decide.**
Each other comparison is descriptive only and gets no outcome word. The Holm family keeps its seven tests.

### The open points

**Input.** The manifest and the control are the files of the first selection of GF-1566, in its private folder.

| Private file of GF-1566 | SHA-256 |
| --- | --- |
| `manifest.jsonl` | `01e352a8cfc8feefc13720257e491ea9e3d7cdbf56921d116673f922fe3a6ed0` |
| `control.jsonl` | `ceebeadd4e7d5c425a0ae6a98a6690f4000f743e129d14775b0f0cf001389a43` |

Only the 200 requests of the class `agrees` run. The other frozen inputs are those of the table of GF-1566 above.

**Order.** The requests run in the order of their request hash. Each request runs in the visible condition.
The one decided clean pair also runs in the hidden condition, directly after its visible condition. It is descriptive only.

**Engine.** The engine, the model file and the settings are those of the [fixed settings](second-change-candidates.md#fixed-settings).
The host prompt cache is off. Each call goes to slot 0. One call runs at a time.
The program erases all slots at the start of each request and condition, and not between its calls.

**Stop and continue.** The program saves each try of a call as one row at once.
After a stop, it continues at the first missing try. The slots are then empty for that one call. The result page gives the number of such calls.
Before each call the program asks the engine for its health. When the engine does not answer, the program stops and sends nothing.

**Shared calls.** A call with an equal body, seed and output limit is sent one time in a request and condition.
Each arm that uses it is charged its full cost.

**Card.** The replay uses the home card only, with at most 120 minutes for each booking.
The 50-dollar text of the registration is out of date. This replay rents nothing.

**Limit.** The scored calls can use at most 40 booked card hours.
When the estimate from the proof calls is above 40 hours, a later addition says so. The next part then decides before its first scored call.

**A difference to the stored requests.** The stored requests come from a rented card, where the engine had two slots in use.
The replay uses the home card and one fixed slot. Candidate 0 keeps its stored reply.

**Grades.** No grade is read before all replies and choices are saved and their hashes are recorded.
Candidate 0 gets the same apply step, the same run of the changed file and the same grader as each other reply.

### Cases that the registration leaves open

- A call that needs the reply of a failed call is not sent. It is a failed call and costs nothing.
- After a failed rewrite, the recheck and the synthesis get its base candidate as this version. If this recheck passes, C gives the base candidate.
- In the last fall-back of C, each reply of b1, b2, r1 and r2 counts one time. A failed rewrite adds nothing.
- A cut reply is not a failed call. A cut rewrite or synthesis stays the reply of its arm, and it is not good.
- A reply with an edit that does not fit or a refused path is in no group, because it gives no changed file.
- A prompt that is too long costs no generated tokens. Each other try with no valid token count is charged its output limit.
- D stops when a call is not sent or its prompt is too long, because the next call would end in the same way.
- In the candidate material, the arguments of a tool call are a JSON object. Text that does not parse stays as it is.
- A try that gives no engine times counts zero GPU seconds. The result page gives the number of tries with no token count.
- The validity rule counts the 16 requests that the control did not decide. The base is the 216 selected requests.
- A second full try uses the generated tokens and results in the run lists of the round, apart for `bare` and `level1`.

### Seed scan of 2026-12-26 (UTC)

The scan read each `.jsonl` file in the home folder of the development server, 3,631 files, from 00:45:32 to 00:46:21.
It searched each `seed` field, also inside quoted text, for the seeds 1389001 to 1389999. **It found 0 hits.** An earlier scan at 00:35:31 also found 0.
The scan did not open packed archives. A hit in a stored model call would stop the replay until an addition gives other seeds.

### Who read which records before this registration

The build session read the public reports, the programs, the list of names and sizes in the private folders, and the hashes of the inputs.
It counted the arms, control classes, clean pairs and message numbers of the manifest, and it read the field names of the run lists.
Its program parsed whole request records, with their grade fields, to write the 201 request bodies. It printed only counts and hashes.
The seed scan matched text in stored records and printed only counts.
The build session read no reply text, no grade, no task text and no hidden test. The public counts of delivered runs were known. No rule here uses them.

### The program

`scripts/research/second_change_replies.py` has the commands `prepare`, `run`, `apply`, `choose`, `grade`, `score` and `--self-check`.

- `prepare` writes the 200 visible bodies and the one hidden body to a private file. With this file, `run` needs only an engine address.
- `run` sends the calls. With `--proof`, it sends only the first two requests, with the seed 1389999, and saves them in a separate file.
- `apply` makes each change in a copy of the folder before the second change. It runs the changed Python file one time in client image 17.
  The container has no network, a limit of 60 seconds and a limit of 2 GiB of memory. No old shell command runs again.
- `choose` saves the reply of each arm by the registered rules and prints the SHA-256 of the choices. It opens no grade.
- `grade` starts only when the saved choices agree with a full set of saved replies.
- `score` prints the tables of the registration.

`apply` and `grade` continue after a stop. Each private file has mode `0600`.
The commands `select`, `control` and `power` of `second_change_replay.py` do not change.

The program has its own copy of small functions from the tag `research/4.0/candidate-step`, at commit `34d0eb358bb4bd4a51929a76f82264abeff60592`.
They read the engine times, run the changed file, compare two answers, find the largest group and compute the second full try.

| Source in `scripts/research/` at the tag | SHA-256 |
| --- | --- |
| `first_change_candidates.py` | `0b1e93cc9543f1c266dce5216aa98bd8952a664036ba2f840a2ba4d3efd1ba8a` |
| `second_change_candidates.py` | `2ebc7db6d541eb54fb9cfc30d70dee39c074d758df5cf5bec55f603030822aac` |

The program and the files that it uses, at the registration commit:

| File | SHA-256 |
| --- | --- |
| `scripts/research/second_change_replies.py` | `6afd8935baf49ab4f3361ee0a0bc91332f08ffbb210427ea9d48de4ad716c7e7` |
| `scripts/research/second_change_replay.py` | `e64055bb9090cbca4942b60cc621618b8e5763f7dce0fe45778148ed693942d4` |
| `scripts/research/second_change_collaboration.py` | `cb45fd5bc5e8fa7aebca92bec122334733b3c243b8d4230fa29dfcc71bfb288e` |
| `scripts/research/masking_replay.py` | `b9637b6cd9c7a42003d362aecdb911b1e4860f4a42b2382bc42e1dcbf1bb1a9c` |
| `scripts/research/client_results.py` | `4a203ae61b5707cd8b774429cec1431dfebfc31d2ae1dea4963c02c82629c998` |
| `scripts/eval/grading.py` | `538c7cd4f38d3395fb907e41f8c23c7d141d86ae020c957a52ac5e096c873c64` |
| `scripts/eval/phase0_compare.py` | `fe2edb2f2b2e53d60ab2f180156539f88566b7f4a6a3af29d075d140c6e47d8c` |
| `scripts/eval/phase0_relay.py` | `c53beb611e07ee8b42ed5d20cf85d7b7946d54ddb2bb8aee2eec20dad35f76b8` |

```bash
program=scripts/research/second_change_replies.py
python3 -B "$program" --self-check
python3 -B "$program" prepare --folder "$OUT" --first "$FIRST" --round "$ROUND" --rows "$ROWS"
python3 -B "$program" run --folder "$OUT" --engine "$ENGINE" --minutes "$MINUTES" --proof
python3 -B "$program" run --folder "$OUT" --engine "$ENGINE" --minutes "$MINUTES"
python3 -B "$program" apply --folder "$OUT" --first "$FIRST" --packs "$PACKS"
python3 -B "$program" choose --folder "$OUT"
python3 -B "$program" grade --folder "$OUT" --first "$FIRST" --round "$ROUND" --rows "$ROWS"
python3 -B "$program" score --folder "$OUT" --first "$FIRST" --round "$ROUND"
```

### The method of the estimate

The proof sends the ten internal calls and the D calls of the first two requests. All have the seed 1389999.
In the proof, D calls with equal limits are equal, so the program sends them one time.
With the scored seeds they differ. So the estimate counts the time of the proof call for each D call that a scored run sends.
The estimate is the mean time of the two requests, multiplied by 201 requests and conditions. Two requests give a rough estimate only.
The proof replies are not applied, chosen or graded.

### The proof calls on 2026-12-26 (UTC)

| Step | Commit or time (UTC) |
| --- | --- |
| Registration commit, with this addition and the program | `2d50a09309612f6b8265437faaaf758302c1c427` |
| Time of the registration commit | 2026-12-26 00:50:06 |
| Start of the first proof call | 2026-12-26 04:45:40 |
| End of the proof command | 2026-12-26 05:10:34 |

The program did not change between the registration commit and the end of the proof. The [correction](#correction-of-the-program-on-2026-12-26-utc) came later. The proof used one booking of the home card for 25.5 minutes.
It used the first two requests in the visible condition and only the seed 1389999. It sent no scored seed.
No proof reply was applied, chosen or graded.

| Call type | Calls | HTTP status 200 | Finish reasons | With a tool call | Generated tokens | Prompt tokens | Reused prompt tokens | Seconds |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Base | 4 | 4 | `tool_calls`: 4 | 4 | 1,464 | 29,646 | 14,821 | 42.5 |
| Check | 4 | 4 | `length`: 4 | 0 | 16,384 | 31,235 | 29,636 | 372.1 |
| Rewrite | 4 | 4 | `tool_calls`: 4 | 4 | 4,205 | 31,067 | 29,638 | 97.0 |
| Recheck | 3 | 3 | `length`: 2, `stop`: 1 | 0 | 10,543 | 23,495 | 22,330 | 238.5 |
| Synthesis | 4 | 4 | `tool_calls`: 4 | 4 | 3,966 | 32,216 | 29,646 | 91.8 |
| D | 79 | 79 | `length`: 10, `tool_calls`: 69 | 75 | 28,846 | 585,780 | 585,695 | 646.0 |

No call needed a repeat, and each call had a token count. The ten internal calls of each request ran.
In the second request, one recheck had the same body as its first check, because the proof uses one seed. So the program sent it one time.

**The reuse is correct.** The first call after each of the two erases reused 0 prompt tokens. Each of the 96 later calls reused a part of its prompt.

**Six of the seven checks and rechecks stopped at the output limit, with no text.** They used all 4,096 tokens for reasoning.
By the registered rules, a cut check fails and its text goes to the rewrite. This text was empty, so the four rewrites of the proof got no criticism.
No check and no recheck passed. So C used its nine calls in both requests.
Two requests cannot give the rate for the 200 requests. If the rate is high, the replay does not test criticism, because the rewrites see none.

### The estimate of the card hours

| Request of the proof | Internal calls, s | D calls with the scored seeds | D calls, s | Total, s |
| --- | ---: | ---: | ---: | ---: |
| 1 | 452 | 90 | 645 | 1,097 |
| 2 | 483 | 75 | 683 | 1,166 |

The mean of the two totals, multiplied by 201 requests and conditions, gives **63.2 card hours**.
The two requests alone give 61 and 65 hours. The start of the engine and the end of each booking are not in this number.

**The estimate is above the limit of 40 booked card hours.** The next part decides before its first scored call.
It must also decide on the cut checks before that call. This addition changes no prompt, output limit, seed or rule.

The private folder of the replay keeps the proof rows, the engine log and these hashes. It has 26 MB.

| Private file | SHA-256 |
| --- | --- |
| `requests.jsonl` | `c594dd67ec7104292c616a9922cf9d10223f589a24eedb1c8afb54266af2c901` |
| `proof.jsonl` | `447fe3237d4427b481cad1725545628fef740953e03b947bbbe98b3c8c733946` |

### Correction of the program on 2026-12-26 (UTC)

A review after the proof found seven faults in the program. This correction came before the first scored call, apply step, choice or grade.
It changes no arm, prompt, seed, temperature, output limit, test, level or result kind. The registration commit stays.

- **Request list.** Each command that reads `requests.jsonl` first checks its registered SHA-256. A list with a missing or a second row stops the command.
- **Archives.** `apply` checks the SHA-256 of both archives before it runs a file or saves a row.
- **Private states.** Only the owner can read a file of a saved state. The archives gave other users this right.
  The right of the owner to run a file stays.
- **Budget of D.** Each try is charged before the next try gets its limit. So the repeat after an engine error gets only the budget that is left.
  With no budget left, the repeat is not sent. The second correction below changes the key of a repeat.
- **Empty results.** The new class "not sent" is for a call that no budget or allowance permits.
  When both base prompts are too long, their D has no call. Each of these arms then has the class "context too long".
  A rate with a zero base is "unavailable". The table of the calls gives the number of prompts that are too long for each call type.
- **Second full try.** It uses only the runs of the 24 tasks of split v4. These are 120 of the 300 runs in each run list.
- **Visible against hidden.** The program now gives the five tests of C and the four cells, with their intervals.
  It also gives intervals for the change of each advantage over D and for the change of the interaction. All are descriptive only.
- **Shares and totals.** The tables give the shares of the recovered and the harmed requests.
  For each arm and its D, they give the generated tokens and the remaining difference.
- **Compute guard.** The program compares the exact rates. A difference of exactly 5 % is inside the guard.

The last command needs one more input:

```bash
python3 -B "$program" score --folder "$OUT" --first "$FIRST" --round "$ROUND" --rows "$ROWS"
```

| File | SHA-256 after the first correction |
| --- | --- |
| `scripts/research/second_change_replies.py` | `f7065a5cb8a403bcfcdb2fff7d8cd9e9f9bd2520066f94319472e243f31b9ebe` |

The other files of the table of the program did not change. The scored calls use the program of the last correction below.

**The proof stays valid.** The corrected program read the 98 saved proof rows again and sent nothing.
It asked for exactly these 98 calls, with the same body hashes. The estimate stays 63.2 card hours.
The proof had no engine error, so it does not show a repeat. The self-check tests the repeat with invented replies.

### Second correction of the program on 2026-12-26 (UTC)

A second review found three more faults. This correction also came before the first scored call, apply step, choice or grade.
It changes no arm, prompt, seed, temperature, output limit, test, level or result kind.

- **Python 3.9.** `score` stopped on the home server, because it used a function of Python 3.10. Now it compares the number of choices and requests itself.
  The self-check now runs the command line of `score` with invented visible and hidden records. It passed on the home server with Python 3.9.25.
- **Equal tries.** A repeat with a lower output limit and the first try of another arm can have an equal body. The program sent this body two times.
  Now it sends the body one time, in either order and also after a restart. Each arm is still charged its own tries.
  Only a repeat with the same body as the failed try is sent again.
- **Stop of D.** When the repeat finds that the prompt is too long, D now stops. The charge of the failed first try stays.

| File | SHA-256 after the second correction |
| --- | --- |
| `scripts/research/second_change_replies.py` | `05930488982fc776dc6f6570769b7ed161a56a81c47338afb3d148aedbc5a1bd` |

The other files did not change. This program also asked for exactly the 98 saved proof calls and sent nothing. The estimate stays 63.2 card hours.

### Third correction of the program on 2026-12-26 (UTC)

A code scan found an import that the program does not use. This correction removes it and changes nothing else in the program.
It also came before the first scored call, apply step, choice or grade.

| File | SHA-256 after the third correction |
| --- | --- |
| `scripts/research/second_change_replies.py` | `6eb2333a5f3c4c5fa8e3485d60f15aa77ad04c26c79714ba4d4780e42cc55dd7` |

## Addition of 2026-12-26 (UTC) for GF-1574

This amendment limits the reasoning of the checks and registers a trial of this setting. It also replaces the limit of card hours and the rule for the card.
It is in one commit with the changed program, before the first trial call. A later addition gives this commit and both times.
It changes no prompt, seed, temperature, output limit, allowance, arm, test, level or result kind.

### The reason

In [the proof of GF-1569](#the-proof-calls-on-2026-12-26-utc), six of the seven checks and rechecks used all 4,096 tokens for reasoning and gave no text.
So the rewrites got no criticism, and the replay would not measure criticism. The estimate was also 63.2 card hours, above the limit of 40.
**No grade was read or used for this decision.** It uses only the finish reasons, the token counts and the times of the proof.

### The setting of the checks

The calls c1, c2, k1 and k2 send `reasoning_budget_tokens` with the value **2,048**. No other call sends this field.
The output limit of these calls stays 4,096 tokens. So a check has about 2,048 tokens for its text after the reasoning.
There is one fall-back value, **1,024**. No third value is tried.

### The trial

The trial sends the ten internal calls and the D calls of the first six requests in the visible condition. All have the seed 1389999.
It runs on the home card through bookings, with the engine and the settings of GF-1569, in a new private folder.
The proof rows of GF-1569 do not change. No trial reply is applied, chosen or graded, and no scored seed is sent.

A setting passes when both conditions are true:

1. At least 90 % of the different check and recheck calls of the trial end with a verdict line, and not with the finish reason `length`.
   A verdict line is the last line with text, and it is exactly `VERDICT: CORRECT` or `VERDICT: INCORRECT`. A reply with a tool call does not count.
2. The estimate for 201 requests and conditions is at most 60 card hours. [The method](#the-method-of-the-estimate) stays, with the mean of six requests.

The program prints the number of both verdicts together. It does not print how many checks give each verdict.

If 2,048 fails a condition, a second dated amendment sets 1,024 before one more trial with the same rule.
If 1,024 also fails, no scored call starts. The trials use at most 8 booked card hours together.

### The new rules for the scored calls

**Limit.** The scored calls can use at most **60** card hours. This replaces the limit of 40.
The repeat of trial requests on a rented machine is inside the 60 hours.

**Card.** This rule replaces the rule "home card only":

- Before the first scored call, a dated addition gives both end times, for the home card and for a rented machine, with the queue of that day.
- The scored calls use a rented machine only when it ends the work at least 24 hours earlier.
- A rented machine first repeats the first two trial requests. Each reply must be equal to the home reply, by the [comparison of the rented machines](rented-gpu-worker-check.md#comparison).
  A machine with a different reply is not used.
- All scored calls stay on one machine. The hidden tests, the grades and all secrets stay on the home server.

### What the result can show

The result of the replay is true only for checks with this reasoning limit.
The stored requests come from a rented card with two slots in use. The replay uses one fixed slot.

### The program of this amendment

| File | SHA-256 |
| --- | --- |
| `scripts/research/second_change_replies.py` | `f4175f98caf280be5b36c6fccbfbf883f1cec78bb14440f5524da61649346c9c` |

The other files of [the table of the program](#the-program-1) did not change. With `--proof`, `run` now sends the first six requests.
The table of the calls has a new column: the number of replies that end with a verdict line.

### The result of the trial on 2026-12-26 (UTC)

**The setting 2,048 passes. The scored calls can start with this setting.** The fall-back value 1,024 was not tried, so there was one trial.

| Condition | Result | Limit | Passes |
| --- | ---: | ---: | --- |
| Checks and rechecks that end with a verdict line | 14 of 15 (93.3 %) | at least 90 % | yes |
| Estimate for 201 requests and conditions | 37.4 card hours | at most 60 | yes |

| Step | Commit or time (UTC) |
| --- | --- |
| Amendment commit, with the changed program | `33d7220bbcb786c29c58b52cb365ab449ddfabc0` |
| Time of the amendment commit | 2026-12-26 06:58:44 |
| Start of the first trial call | 2026-12-26 09:01:25 |
| End of the trial command | 2026-12-26 09:54:43 |

The trial used one booking of the home card for 53.9 minutes, thus 0.9 of the 8 permitted card hours.
The program did not change between the amendment commit and the end of the trial.

| Call type | Calls | HTTP status 200 | Finish reasons | With a tool call | With a verdict line | Generated tokens | Prompt tokens | Reused prompt tokens | Seconds |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Base | 12 | 12 | `tool_calls`: 12 | 12 | 0 | 6,232 | 106,852 | 53,416 | 176.7 |
| Check | 10 | 10 | `stop`: 10 | 0 | 9 | 16,934 | 91,943 | 88,611 | 389.7 |
| Rewrite | 12 | 12 | `length`: 1, `tool_calls`: 11 | 11 | 0 | 11,590 | 111,975 | 107,754 | 273.1 |
| Recheck | 5 | 5 | `stop`: 5 | 0 | 5 | 7,495 | 46,885 | 45,324 | 173.6 |
| Synthesis | 11 | 11 | `tool_calls`: 11 | 11 | 0 | 10,584 | 104,426 | 98,753 | 249.9 |
| D | 251 | 251 | `length`: 28, `tool_calls`: 223 | 234 | 0 | 83,824 | 2,324,442 | 2,324,164 | 1,912.8 |

No call needed a repeat, and each call had a token count. The ten internal calls of each request had a reply.
The first call after each of the six erases reused 0 prompt tokens. Each of the 295 later calls reused a part of its prompt.

| Request of the trial | Internal calls, s | D calls with the scored seeds | D calls, s | Total, s |
| --- | ---: | ---: | ---: | ---: |
| 1 | 341 | 65 | 480 | 821 |
| 2 | 304 | 45 | 400 | 704 |
| 3 | 267 | 124 | 364 | 631 |
| 4 | 120 | 14 | 229 | 349 |
| 5 | 399 | 29 | 608 | 1,007 |
| 6 | 191 | 28 | 317 | 508 |

The start of the engine and the end of each booking are not in the estimate.

**What the counts do not show.**

- The margin is small. With one more check without a verdict line, the share is 86.7 % and the setting fails.
  Six requests with one seed give a rough rate only. The result page must give this rate for all requests.
- The six requests have 24 places for a check or a recheck. Equal bodies are sent one time, so only 15 different calls ran. Of the 24 places, 22 have a verdict line.
- Ten of the 15 calls generated more than 2,048 tokens, from 2,069 to 2,300. The five others generated 330 to 555 tokens.
  So the text of the ten longer calls is short. The trial does not show if a check is correct or useful.
- The one call without a verdict line has text and generated 2,069 tokens.

The private folder of the trial keeps these files and the engine log. It has 46 MB.

| Private file | SHA-256 |
| --- | --- |
| `requests.jsonl` | `c594dd67ec7104292c616a9922cf9d10223f589a24eedb1c8afb54266af2c901` |
| `proof.jsonl` of this trial | `bbf3ce93824009e17c37e89650ef6435bdbf807ac2eee3eb8c0d769c94065db9` |
| `booking.sh` | `6ba4a829e3907707a3b485925c043143ef8faa5071d21ecad7e01ff6bb9243f7` |
| `engine.log` | `a8d286d8fead6e8ab2451e4fcec2dd487b43a35c49e7eb6bac46e9d1bd043a09` |

The program is the file of [the amendment](#the-program-of-this-amendment), with the same SHA-256. It read the saved rows again, sent nothing and gave the same table.
The proof rows of GF-1569 did not change. Their SHA-256 is still `447fe3237d4427b481cad1725545628fef740953e03b947bbbe98b3c8c733946`.

**Who read which records.** The build session read the counts and times that the program prints, the field names and settings of the requests, and the hashes.
It also counted the generated tokens, the places and the verdict lines in the saved trial rows. It saw no count of each verdict.
It read no reply text, no task text, no grade, no task state and no hidden test.
No scored seed was sent. No trial reply was applied, chosen or graded.

## Addition of 2026-12-26 (UTC) for GF-1578

This addition selects the card for the scored calls, before the first scored call.
It changes no prompt, seed, temperature, output limit, allowance, arm, test, level, result kind or program.

**The home card is selected.** A rented machine ends the work about 11 to 20 hours earlier. [The rule](#the-new-rules-for-the-scored-calls) asks for at least 24 hours.

### The state on 2026-12-26 at 10:39 UTC

| Fact | Value |
| --- | --- |
| Estimate for the scored calls | 37.4 card hours |
| Active booking of the home card | The calibration round of [the confirmation split](../confirmation-split.md) (GF-636), since about 10:24 UTC |
| Open card hours of that round | At most 10.3 hours with the active booking. It used 34.7 hours before. Its registration, on the open branch `gf-636`, stops it at 45 hours. |
| Waiting booking | The last runs of the context method round (GF-1498), at most 2 hours |
| Nightly test | It holds the home card from about 07:50 to 09:00 UTC each day |
| Money used for rented machines, all sessions | About 46 of 100 dollars. No machine is live. |
| Credit | 5.51 dollars |

### Both end times

| Part | Home card, hours | Rented machine, hours |
| --- | ---: | ---: |
| Setup and the repeat of two trial requests | 0 | 3.5 |
| Scored calls | 40.8 to 42 | 37.4 to 40.8 |
| Other bookings | 12.3 | 0 |
| Two nightly tests | 2.4 to 6.4 | 0 |
| Sum | 55.5 to 60.7 | 40.9 to 44.3 |
| Start of the count, 2026-12-26 UTC | 10:24 | 10:39 |
| End, 2026-12-28 UTC | 17:54 to 23:06 | 03:33 to 06:57 |

- A booking of 120 minutes has about 110 minutes for calls. So 37.4 hours of calls need 40.8 hours, or 42 hours in 21 full bookings.
- The larger value of a nightly test includes 2 hours before it, in which no full booking fits.
- The smallest difference of the end times is 11 hours. The largest is 19.6 hours.

**What the calculation leaves out.** Two later works can also need many hours of a card: the next integrated round (GF-1552), and the rest of the calibration round after its stop.
Neither has a booking, a registration or a fixed number of hours, so they are not in the queue of this day.
If one of them uses the home card before the scored calls end, the scored calls end later. The card does not change after the first scored call.

### The run

The scored calls run in bookings of 120 minutes, in a new private folder, with the engine and the settings of the trial.
The booking script stops the calls at 60 card hours. A stopped run continues at the first missing try.
The program is that of [the amendment of GF-1574](#the-program-of-this-amendment), from the `dev` commit `59bcffc2d0119ff3f87273840eef29b17338cf61`.

**Who read which records.** Before this addition, the build session read the times of the bookings, the reports of the other sessions, the spend, the credit and the hashes.
It read no reply text, no task text, no grade, no task state and no hidden test. It sent no scored seed.

### The result

The scored calls ended on 2026-12-30 (UTC). [The result page](second-change-collaboration-results.md) gives the outcome, the tables, the times, the hashes and the limits.
