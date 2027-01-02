# The second calibration of the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

**Result:** the calibration met its target. The bare arm delivered 108 of the 320 runs of the main set, and the split is frozen. The section [Result](#result) gives the counts.

Registered on 2026-12-31, before the first scored run.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.8.

The confirmation split needs 160 sealed tasks that the bare arm delivers in 20 % to 60 % of its runs.
The [first calibration](../confirmation-split.md#result-of-the-calibration) missed this target: the bare arm delivered 21 of 320 runs. It delivered almost no medium task and no long task.
New work items then wrote 60 new [medium tasks](confirmation-split-medium-form.md) and 60 new [long tasks](confirmation-split-long-tasks.md).
This page registers the calibration of these 120 tasks. The short tasks and the session scripts did not change, so their stored rows stay valid and they do not run again.

## Terms

- **Bare arm:** the coding client sends its requests directly to the model server. No part of ATLAS runs.
- **Candidate:** a sealed task that can enter the split. The **pool** is the 200 candidates.
- **Main set:** the 160 tasks that the split selects for its comparison. **Regression group:** easy tasks that the split keeps apart. The proof run also uses them, to find tasks that ATLAS makes worse.
- **Delivered**, **unverified**, **repeat** and **second grade** have the meaning of the [first calibration](../confirmation-split.md#result-of-a-run).
- **Block time:** the time from the start to the end of a booking on the card.
- **Stored rows:** the results of the first calibration.

## Pool

| Group | Candidates | Source |
| --- | ---: | --- |
| Short | 55 | First pool, no change |
| Medium | 60 | New tasks |
| Long, one message | 60 | New tasks |
| Session script | 25 | First pool, no change |
| **All** | **200** | |

The pool is on a private branch. The new annotated tag `confirmation-candidates-v2` marks it. The tag `confirmation-candidates-v1` does not move.
The medium tasks are written, but their work item is not finished at this registration. So the tag does not exist yet.
A dated addition to this page gives the tag, its commit, the SHA-256 of its `suite.json` and the SHA-256 of the medium tasks. The commit of that addition is older than the first medium run.
A script then compares the files of the long tasks in the tag with the files that ran.

**Controls.** `scripts/eval/driver.py check` passed for the 60 new long tasks in the grading image: 60 reference solutions passed, and 60 wrong answers and 60 untouched starting folders failed.
The same command passed for the 60 medium tasks in their state on 2026-12-31: 60 passed, and 60 and 60 failed. If a medium task changes before the tag, its controls run again before the first medium run.

**Subjects.** The pool has 19,900 pairs of tasks, and 16,740 of them have one or two new tasks. A script ranked these 16,740 pairs by the words of their requests and documents.
One reader then judged the 45 nearest pairs. No task repeats the work of another task.
Added on 2027-01-02: a later check compared the selected tasks with the [development tasks](confirmation-split-similarity.md).

## Stored rows

A script compared the 110 rows of the short tasks and the 50 rows of the session scripts with the new pool and with a new booking. **All parts are equal**, so no stored row needs a new run.

| Part | Compared with | Result |
| --- | --- | --- |
| 3,013 files of the 80 tasks | The files in the new pool | Equal |
| Limits of each run | The registered limits of its group | Equal |
| Harness commit, client image, grading image, arm, budget, context and output | The rows of the new booking | Equal |
| Model file, engine image and engine settings of all 43 bookings | The records of the new booking | Equal |
| Card (RTX 5060 Ti with 16 GB, power limit of 150 W) and driver (595.71.05) of all 43 bookings | The records of the new booking | Equal |

The adapted selection script gives the old result again on the 400 rows of the first calibration: 21 delivered runs in the main set, and 12 regression tasks.
A second count script, which shares no code with it, gives the same numbers.

## Registration

No rule and no limit of this section changes after the first scored run.

### Runs

| Item | Value |
| --- | --- |
| Arm | The bare arm only (`--arm A`). No ATLAS arm runs on a candidate |
| Runs | 240: one run for each new task and seed |
| Seeds | 1612001 and 1612002. No stored row of the development server had these seeds on 2026-12-31. The proof run uses other seeds |
| Long tasks | SHA-256 of their private `suite.json`: `4fca6726e63c5adde9017b9d32c93fa89b97396532b2a1ac310e633a526bf4db` |
| Medium tasks | The dated addition gives the SHA-256 |
| Order in a seed | The order of `suite.json` |

The order of the seeds is:

1. Long tasks with seed 1612001.
2. Medium tasks with seed 1612001.
3. The look.
4. Long tasks with seed 1612002.
5. Medium tasks with seed 1612002.

If the medium tasks are not final after step 1, step 4 comes next, and it runs to its end. The look always comes directly after the first medium seed.
All runs use the card of the development server. No sealed task goes to a rented machine.

### Fixed settings

These are the settings of the [first calibration](../confirmation-split.md#fixed-settings).

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with no local change |
| Budget | `--generated-token-budget`: only the generated tokens count for the token limit |
| Limits of a medium run | 64 calls and 16,000 generated tokens |
| Limits of a long run | 120 calls and 25,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, alias `default`, steering off |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` (stock llama.cpp v1.1.1) |
| Engine settings | One RTX 5060 Ti with 16 GB, 16-bit key and value caches, batch and microbatch 1,024, two slots of 32,768 tokens, eight context checkpoints for each slot, slot saving on, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

### Rules of the first calibration that stay

These rules apply without a change:

- the [result of a run](../confirmation-split.md#result-of-a-run): delivered, unverified, repeat and second grade
- the [selection](../confirmation-split.md#selection) of the regression group and the main set
- the [target](../confirmation-split.md#target)
- the rule for [a repeat that is cut too](../confirmation-split.md#amendment-of-the-registration-for-the-last-185-runs): the run is unverified.

One thing is different: no medium candidate is left out, because the old medium candidates are not in the new pool.

| Group | Candidates | Spare places | Places in the main set | Rows |
| --- | ---: | ---: | ---: | --- |
| Short | 55 | 15 | 40 | 110 stored rows |
| Medium | 60 | 10 | 50 | 120 new runs |
| Long, one message | 60 | 10 | 50 | 120 new runs |
| Session script | 25 | 5 | 20 | 50 stored rows |
| **All** | **200** | **40** | **160** | **400** |

The target is met when these three points are true:

- The main set has 160 tasks.
- The regression group is not empty.
- The bare arm delivers 64 to 192 of the 320 runs of the main set.

If the target is met, a new annotated private tag freezes the two lists. If it is missed, nothing is frozen, and no third calibration follows from this page.

### The look

The look is an early stop rule. It saves about half of the card time when the target is clearly out of reach.

- It runs one time, directly after the last run of the first medium seed and the second grades of the runs until then.
- It counts the delivered runs of the first seed of both new groups. These are 120 runs.
- 24 or fewer delivered runs stop the round: the tasks are too hard.
- 111 or more delivered runs stop the round: the tasks are too easy.
- The script prints only "stop" or "continue". The number stays in a private file until the round ends.
- A stop selects nothing and freezes nothing. The page then gives the state.

Except for this script, no person and no session reads a grade, a task name or an output of a check during the round. The session counts only the rows.
No result of the long group and no result of the look goes to the authors of the medium tasks before their tasks are final.

### Time

| Group | Runs | Forecast of the block time | Cap | No run starts with less time left |
| --- | ---: | ---: | ---: | ---: |
| Long, one message | 120 | 21.5 hours | 34 hours | 50 minutes |
| Medium | 120 | 13.0 hours | 23 hours | 30 minutes |

- The forecast comes from the block time of the two trials: 4,700 seconds for 8 long runs, and 4,250 seconds for 12 medium runs. It has a reserve of 10 %.
- The caps come from the longer runs of the first calibration. The smoke check counts in the cap of the long group.
- `scripts/eval/round_budget.py check` checks the forecast before the first scored run of a group. `round_budget.py next` checks the time that is left before each block.
- The first check ran on 2026-12-31, after the smoke check and before the first scored run. Both groups fit their caps:

  ```text
  long:   the round fits its cap: 120 runs x 588 block seconds x 1.1 + 0.26 used hours = 21.80 hours, and the cap is 34 hours
  medium: the round fits its cap: 120 runs x 354 block seconds x 1.1 + 0.00 used hours = 12.99 hours, and the cap is 23 hours
  ```

- **Rule for an ALERT of this script.** The round continues to its cap, and no limit changes. A dated note on [#1103](https://github.com/inferstep/ATLAS/issues/1103) tells it before the next seed starts.
- If a cap stops the round, no selection is made, and this page gives the state.
- A booking has at most 120 minutes. No booking is in the night window of the server, 07:50 to 09:00 UTC.
- The harness checks the controls of a task before it starts the run. So the recorded start of a run can be some seconds inside the reserve. Such a run is valid when it ends inside its booking.

### Scripts

The scripts are private, because they stay beside the sealed tasks.

| Script | SHA-256 |
| --- | --- |
| Booking script | `32e82bd238f412f94f569843e58f6d221c0db1cc095f0aa49fbbc3f5d932cb42` |
| Block script: it checks the blocks before, the night window and the budget | `d82925ef5724a0041c294ed21e4ec65a69dcde4a8834933fb64b29ae2471a321` |
| Order of the steps | `a0ce14e5979e7cb99b4cb04e4eb12dec8ffacc08256db9c7be31fae211b66916` |
| Night window | `604a1fe06d443215671fc9121837057e8f80a0f6d06e7fb98aa929a0be066dfd` |
| Look | `cbec252331df79edf66f298b087dcdead8f56208eee519168d0eaa73dfbcb906` |
| Second grades | `b2c2519ad0e0d86e01e5d20acf84556b6ee8e93fd8a3182952b10cb4a2e11953` |
| Selection | `ede3ff6aafbba901477d34cf9301e2fa8bc933754ec7a2dd4e72dfcff1ae42d6` |
| Places, seeds and limits, used by the three scripts above | `5df0d88f9f9e68795eccf7e61cb7dd9a6fe883f2082542bb7e2717e3ae4d44fc` |
| Rules of the first calibration, imported without a change | `e198cf697e42b946051d96e41e034278562c26051121ba773f096d6f2a4d33ca` |
| Second count | `af53a1f235029de2d2871994d2315c72947a344b02e306bda3bb1387426e4a85` |
| Loop that starts each block and stops at a fault | `54c98762ca5d5bb608548ad1e66815e7622fe0025e7a989f20fe710fb33d1a8e` |
| Comparison of the tasks that ran with the tasks in the tag | `60929e91952709a579e06282e7b62b4f52accd3b1f8849caca3ee5b5ee94b187` |
| Comparison of the stored rows | `1952a22d9fe2c2ff1423990deac0350c57b78052b678d8e7b3460badeacc55cb` |

**Smoke check.** Before this registration, one booking ran three development tasks with seed 99: one short task, one medium task and one long task of the private tag `phase0-development-split-v4`.
It used the registered scripts and settings. The three runs ended without an error of the engine or the harness. The booking used 924 seconds. These runs have no score here, because the check only shows that the settings work.

## Addition of 2026-12-31: the tag of the pool and the medium tasks

This addition is older than the first medium run. The first long block was running when it was written. No rule and no limit changed.
The [work on the medium tasks](confirmation-split-medium-form.md) is finished, and its result is on the branch `dev`. The medium tasks are the same as at the registration, so the controls and the comparison of the subjects above stay valid.

| Item | Value |
| --- | --- |
| Private tag | `confirmation-candidates-v2`, annotated |
| Commit of the tag | `1ccc6540a4a82c9df072fd6e466614b7a72fc4fe` |
| SHA-256 of the `suite.json` of the tag, with 200 candidates | `283cd7e90263c31b037360872cf7aa68feb3681cf6017951762f13e0d581dd4d` |
| SHA-256 of the private `suite.json` of the 60 medium tasks | `16ed943fb3f0f3c68a2cead3a2516522a7240cae7bd81ee55d1cafdb0e3399d7` |

A script compared an export of the pushed tag with the task files on the server. All 60 long tasks (2,619 files) and all 60 medium tasks (1,345 files) are equal.

## Forecast

| Quantity of the 320 runs of the main set | Value |
| --- | ---: |
| Median of the delivered runs | 119 |
| 80 % range | 88 to 152 |
| 95 % range | 73 to 168 |
| Chance of fewer than 64 | about 1 % |
| Chance of more than 192 | below 0.1 % |

The simulation uses the stored rows of the short tasks and the session scripts, 4 delivered of 8 runs for the long tasks, and 8 of 12 for the medium tasks.
These two trials are small, so the real range can be wider.

## Result

The calibration is complete, and it met its target. The main set has 160 tasks, and the regression group has 32 tasks.
The bare arm delivered 108 of the 320 runs of the main set. That is 33.8 %, and the target is 20 % to 60 %, or 64 to 192 runs.

| Point of the target | Required | Result |
| --- | ---: | ---: |
| Tasks in the main set | 160 | 160 |
| Tasks in the regression group | 1 or more | 32 |
| Delivered runs of the main set | 64 to 192 | 108 |

### Order of the events

| Event | Time (UTC) |
| --- | --- |
| Commit of the registration, `38a06959ae3064c45919538862181f550c5d9d07` | 2026-12-31 18:05:44 |
| Start of the first scored run | 2026-12-31 18:09:25 |
| Commit of the addition with the medium tasks, `d8ef1841a976e62763d9811229c8a5b81193341f` | 2026-12-31 18:26:46 |
| Start of the first medium run | 2027-01-01 05:04:17 |
| Last run of the first medium seed | 2027-01-01 12:58:21 |
| Look | 2027-01-01 13:02:50 |
| End of the last booking | 2027-01-02 05:00:29 |
| Selection | 2027-01-02 05:04:25 |
| Freeze tag | 2027-01-02 05:05:22 |

**The look** ran one time and gave the answer "continue". It counted 65 delivered runs of 120, and the limits for a stop are 24 and 111.
A stop selects nothing. No session read this number before the round ended.

### Runs by group and seed

The rows of the short tasks and the session scripts are the stored rows of the first calibration. The other 240 rows are new.

| Group | Seed | Runs | Delivered | Unverified | Repeats | Second grades | Median time, minutes | Median generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short, stored | 1 | 55 | 24 | 0 | 0 | 2 | 5.43 | 13,000 |
| Short, stored | 2 | 55 | 20 | 0 | 0 | 4 | 5.26 | 13,000 |
| Medium | 1612001 | 60 | 41 | 7 | 0 | 3 | 5.06 | 10,918 |
| Medium | 1612002 | 60 | 48 | 2 | 0 | 5 | 6.38 | 11,441 |
| Long, one message | 1612001 | 60 | 24 | 7 | 0 | 10 | 9.71 | 19,028 |
| Long, one message | 1612002 | 60 | 15 | 6 | 0 | 7 | 9.36 | 18,596 |
| Session script, stored | 1 | 25 | 0 | 1 | 0 | 4 | 14.29 | 25,000 |
| Session script, stored | 2 | 25 | 0 | 0 | 0 | 4 | 12.44 | 25,000 |
| **All** | | **400** | **172** | **23** | **0** | **39** | | |

**Unverified runs.** In all 22 new ones, the client ended with exit code 1 on the first message while the engine continued to work. By rule 3 of the first calibration, each one is a result and has no repeat.
In 16 of them, the output limit still cut the reply after two continuations. In 6 of them, the client could not make a correct summary of its context.
In one of the 22 runs, a request was also larger than the context of the engine, and the engine refused it. The first calibration had the same case and used the same rule.

**Repeats.** No new run has a repeat, because no booking, engine, container or grader failed.

**Second grades.** All 25 new second grades are valid, and none changed the result of a run. The largest write value in their records is 4,476 KiB/s, and the limit is 76,403 KiB/s.

**Equal settings.** The 240 new rows have one arm, one harness commit, one client image, one grading image and one budget. Each row has the registered limits of its group.
All 24 bookings have the same model file, engine image, engine command, card and driver.

### Selection

| Group | Candidates | Delivered with both seeds | Regression group | Main set | Delivered runs of the main set |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 55 | 12 | 12 | 40 | 20 of 80 |
| Medium | 60 | 36 | 10 | 50 | 69 of 100 |
| Long, one message | 60 | 11 | 10 | 50 | 19 of 100 |
| Session script | 25 | 0 | 0 | 20 | 0 of 40 |
| **All** | **200** | **59** | **32** | **160** | **108 of 320** |

The registered script made the selection. A second run of it gave the same bytes for the two lists and the counts.
The second count shares no code with it. It gives the same totals: 172 delivered runs of 400, 160 main tasks, 108 delivered main runs and 32 regression tasks.
Eight candidates are in no list: 3 short tasks and 5 session scripts.

### Forecast and result

| Quantity | Forecast | Result |
| --- | --- | ---: |
| Delivered runs of the main set | Median 119, 80 % range 88 to 152 | 108 |
| Delivered share of all long runs | 50 %, from 4 of 8 trial runs | 32.5 % (39 of 120) |
| Delivered share of all medium runs | 67 %, from 8 of 12 trial runs | 74.2 % (89 of 120) |
| Block time of the long group | 21.80 hours, with the smoke check | 18.88 hours |
| Block time of the medium group | 12.99 hours | 11.49 hours |

### Freeze

The target is met, so a new annotated private tag freezes the two lists. The tags `confirmation-candidates-v1` and `confirmation-candidates-v2` did not move.

| Item | Value |
| --- | --- |
| Private tag | `confirmation-split-v1`, annotated |
| Commit of the tag | `3e2642650522c1f360961c2693a7399f107bd87d` |
| SHA-256 of the list of the main set, 160 tasks | `d4c5391ae06c7166cf1a90ad080ed802d8dbc8462cc2212194556b31be396b0e` |
| SHA-256 of the list of the regression group, 32 tasks | `4bff996128d9f6be981b97777125df4111c90f5db79e6f0f19c64f1dbfb1df15` |

The commit adds only the two lists to the commit of `confirmation-candidates-v2`. No task changed.

Added on 2027-01-02: the tag [`confirmation-split-v2`](confirmation-split-similarity.md#version-2-of-the-split) replaces these lists for the proof run.
It has 3 other short tasks in the main set and 31 regression tasks. Its main set has 106 of 320 delivered runs. This page keeps the counts of version 1.

### Time and compute

Both groups stayed inside their caps, and the budget script gave no ALERT.

| Quantity | Long, one message | Medium |
| --- | ---: | ---: |
| Bookings | 16 | 8 |
| Block time, hours | 18.62, and 0.26 for the smoke check | 11.49 |
| Cap, hours | 34 | 23 |
| Delivered runs | 39 of 120 | 89 of 120 |
| Prompt tokens | 33,891,405 | 18,886,778 |
| Generated tokens | 2,274,936 | 1,360,518 |
| Calls | 3,410 | 2,085 |
| GPU seconds | 54,158 | 32,379 |
| Wall-clock seconds of the runs | 65,388 | 40,015 |
| Delivered runs for each GPU hour | 2.59 | 9.90 |
| GPU seconds for each 1,000 generated tokens | 23.81 | 23.80 |
| Runs that stopped at the token limit | 44 | 19 |
| Runs that stopped at the call limit | 0 | 1 |

- **Starts inside the reserve.** One long run started with 49.72 minutes left, and the rule asks for 50. One medium run started with 29.73 minutes left, and the rule asks for 30.
  The registration names this case. Both runs ended inside their bookings, so they are valid.
- **Night window.** No run and no engine was active from 07:50 to 09:00 UTC. One booking waited for the card and got it inside the window on 2027-01-01. Its block saw the time and ended at once.
- **One stop of the loop.** The loop stopped on 2027-01-01 at 06:36 UTC, because 5 runs of one block had a fault status. This is its registered behavior.
  The client logs showed known errors of the client, and the engine had no fault. So these rows stay as results.
  Two new private scripts then continued the loop: one checks that each fault is a known client error, and one starts the loop again. The registered scripts did not change.
- **One missing count.** The refused request above has no token count. So the tokens of that run are a lower bound.

### Effect on the proof run

The regression group has 32 tasks, and the first calibration gave 12. The 20 added tasks are 10 medium tasks and 10 long tasks.
The hours use the block time of this calibration: 345 seconds for a medium run and 559 seconds for a long run.

| Seeds of the proof run | Added runs, both arms | Added hours on the home card |
| --- | ---: | ---: |
| 3, as in the present design | 120 | 15.1 |
| 5, the [provisional recommendation](proof-run-power.md) | 200 | 25.1 |

The hours have no reserve. They assume that a run with ATLAS takes as long as a run of the bare arm. This calibration did not measure that.

### What the result does not show

- **No part of ATLAS ran.** In the [pipeline inventory](pipeline-inventory.md), each part was off in these runs. This page makes no statement about ATLAS as a whole.
- The result shows that the new pool meets the target at these limits. It does not show which change of the tasks caused the difference from the first calibration.
- The share of 33.8 % belongs to the runs that also made the selection. Another run of the same tasks can give a different share.
- The groups are not equally difficult. The bare arm delivered 69 of 100 medium runs of the main set, 19 of 100 long runs and no session script.
- All sealed runs used the card of the development server. No result of the long group went to the authors of the medium tasks before their tasks were final.

**Next step.** The registration of the proof run uses the tag `confirmation-split-v1`. This page does not register it. Changed on 2027-01-02: it uses [`confirmation-split-v2`](confirmation-split-similarity.md#version-2-of-the-split).
