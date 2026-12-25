# Collaborative reasoning at the second file change: the integrated round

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
