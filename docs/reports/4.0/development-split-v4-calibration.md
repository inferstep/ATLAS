# Registration of calibration for development split v4

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Registered on 2026-12-21, before the first calibration run.
Part 5, section 5.5, Part 7, sections 7.4 and 7.5, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in this repository. This page cites the 4.0 plan by part and section only.
On 2026-12-25, a later tag corrected 12 requests of this split: [Correction of the requests for split v5](../phase0-development-split.md#correction-of-the-requests-for-split-v5). On 2026-12-26, one more tag corrected six requests: [Correction of the requests for split v6](../phase0-development-split.md#correction-of-the-requests-for-split-v6). On the same day, one more tag corrected one request: [Correction of a request for split v7](../phase0-development-split.md#correction-of-a-request-for-split-v7). This page stays on split v4.

This registration fixes the candidate suite, the power justification, the bare-arm calibration protocol, the replacement rules and the client-evidence coverage count for extending the development split from 36 tasks (`phase0-development-split-v3`) to 60 tasks (`phase0-development-split-v4`).
No calibration run has started at this commit.
All 36 existing tasks of `phase0-development-split-v3` keep every byte.
Tags `phase0-development-split-v1`, `phase0-development-split-v2` and `phase0-development-split-v3` do not move.
The confirmation split stays sealed: no file of `confirmation-split` or `confirmation-candidates-v1` was fetched, listed or read.
This session read no hidden-check text field (`check_reason`, `grade_reason`, `grade_output`, `reason` or `output`) of any prior stored run ([record of 17 December 2026](../phase0-development-split.md#names-of-hidden-checks-that-a-session-saw)).

## Why 24 new tasks

In `phase0-development-split-v3` (36 tasks), 0 of the 24 first tasks hold a starting test in `seed/`.
In [Reconciliation of client test evidence across task sets](client-test-evidence-reconciliation.md#blind-extraction-summary-and-blind-audit-fixes), an untouched starting-workspace audit showed that 6 of the 12 `v3` starting tests already pass with exit status 0 before any edit (`C1`, old behaviour only), and 0 of 19 later session-script messages have starting-test coverage.
Only 6 of 36 development tasks (16.7 %) currently provide a meaningful (`C2`) starting test on message 1, whereas 198 of 200 candidate tasks in the confirmation pool start with a test ([Count 6](client-evidence-count.md#count-6-starting-workspaces-with-a-test)).

Five coding forms were missing or unverified in the 36-task split: defect debugging from symptom reports, multi-file changes modifying at least three starting files, incomplete module stubs, regression prevention while adding new behaviour, and longer 4- to 5-message sessions including changed or refined requirements.

### Coverage and statistical power

Adding 24 independent Python 3.13 (`pytest`) tasks that each satisfy the `v4` meaningful starting-test rules ([Task specification](../../project/task-specification-4.0.md#meaningful-starting-tests-for-the-v4-development-tasks)) changes the development split as follows:

| Subset | `v3` (36 tasks) | `v4` (60 tasks) | Share of `v4` |
| --- | ---: | ---: | ---: |
| Total development tasks | 36 | 60 | 100.0 % |
| Tasks with any starting test in `seed/` | 12 | 36 | 60.0 % |
| Tasks with a meaningful (`C2`) message-1 starting test | 6 | 30 | 50.0 % |
| Tasks with no starting test in `seed/` | 24 | 24 | 40.0 % |

The registered test of a mechanism is the exact one-sided sign test on the task differences at level 0.10, with the count rule of four tasks.
A simulation of that test gives the smallest true delivery gain with 80 % power for each subset below.
The simulation uses these assumptions:

- Two endpoint arms run the same tasks with the same seeds. The mechanism can act in each task and acts in 60 % of the pairs. In 45 % of the other pairs, the two runs part by chance.
- A task is always delivered (33 % of tasks), never delivered (17 %), or delivered with its own chance of 10 % to 90 % for each run. The mean delivery is about 58 %. This is near the 20 % to 60 % target of the new tasks.
- Tasks are drawn again for each simulated round. Each cell uses 4,000 rounds and a bisection on the gain. Two runs of one cell differed by up to 0.4 points.

| Evaluation subset | Tasks | Smallest gain for 80 % power (3 seeds) | Smallest gain for 80 % power (6 seeds) |
| --- | ---: | ---: | ---: |
| `v3` starting-test tasks alone | 12 | +23.4 points | +15.4 points |
| `v4` new tasks alone | 24 | +13.4 points | +9.1 points |
| All meaningful (`C2`) starting-test tasks (`v3` + `v4`) | 30 | +11.6 points | +7.9 points |
| All starting-test tasks (`v3` + `v4`) | 36 | +10.2 points | +7.1 points |
| Full `v4` development split | 60 | +7.5 points | +5.3 points |

On tasks with a starting test, the smallest gain with 80 % power falls from +23.4 points (12 tasks, 3 seeds) to +10.2 points (36 tasks, 3 seeds) and +7.1 points (36 tasks, 6 seeds).
For a true gain of +5 points, the full split with 6 seeds gives the result "Gain" in 78 % of the simulated rounds. The 12-task subset with 3 seeds gives it in 12 %.

Twenty-four is the smallest number of new tasks that gives the subset of tasks with a starting test the size of the current split (36 tasks).
A round on that subset then has about the power of a round on the current split.
More new tasks need more calibration runs. The 48 runs of 24 tasks fit the cap of 12 GPU hours with room for two revision rounds.
The calibration of the 12 `v3` tasks took 2.265 GPU hours ([Twelve new tasks with a starting test](../phase0-development-split.md#twelve-new-tasks-with-a-starting-test)).

## Candidate suite composition

All 24 new tasks use `runtime: "python3.13"`, `mode: "work"`, `network: false`, and `pytest` runnable offline in client image 17 (`phase0-client:2.2.7-ripgrep`).
Every task meets sections 1 to 5, section 7 (`v4` meaningful starting-test rules) and section 9 of [Task specification](../../project/task-specification-4.0.md).
The 24 new tasks cover all five required forms and two strata (9 medium, 15 long, 0 short):

| Task form | Medium | Long (single request) | Long (session script) | Total |
| --- | ---: | ---: | ---: | ---: |
| Debugging of a defect | 3 | 2 | 0 | 5 |
| Change in several files (at least 3 `seed/` files modified) | 2 | 3 | 0 | 5 |
| Incomplete implementation to finish | 2 | 2 | 0 | 4 |
| Regression prevention while new work is added | 2 | 2 | 0 | 4 |
| Longer coding sessions (4 or 5 user messages) | 0 | 0 | 6 | 6 |
| **Total new `v4` candidates** | **9** | **9** | **6** | **24** |

- All 6 session scripts have 4 or 5 fixed user messages (`prompt.md` plus `messages/2.md` through `messages/4.md` or `messages/5.md`), a carried early fact from `docs/`, at least one unrelated message recorded in `unrelated_messages`, and cumulative final rechecks.
- Four of the 6 session scripts include a later message that refines or replaces an earlier requirement while keeping message 1's unchanged constraints enforceable.
- Each task's `text_tokens` was measured with the pinned engine `/tokenize` endpoint (`add_special=false`) on the selected model file. The largest starting file has 3,262 tokens, below the limit of 4,096 tokens.
- The same tokenizer run gave 36,028 tokens again for one `v3` long task, the value in its `task.json`.
- The starting code has no comment that names the location or the kind of a fault.
- Task files keep the stratum call and token limits (`16` / `155,000` for medium; `30` / `340,000` for long). Calibration overrides them with `--generated-token-budget` per [the registered run rules](../../../scripts/eval/README.md#registered-run-rules).

### Frozen candidate inputs and offline controls

| Input | Value |
| --- | --- |
| Unchanged `v3` private tag and commit | `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567` |
| Unchanged `v3` `suite.json` SHA-256 | `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| Candidate `v4` private tag and commit | `phase0-development-split-v4-candidates`, commit `985b34ace0f0a9fa2778f08804f3eab08c62e1b8` |
| Candidate `v4` `suite.json` SHA-256 (60 tasks) | `0c700dc1020a4288361f491f7ef0e26924d94e7c9efada16b8cea3dfd64341aa` |
| Tokenizer name recorded in `task.json` | `Gemma 4 GGUF tokenizer, llama.cpp v1.1.1 (1579b025)` |
| Tokenizer GPU booking | `gpu-AMA2SV` |

All offline controls passed on the candidate commit on 2026-12-21, on the development server, before this registration commit:

| Offline control | Scope | Container image | Required result | Observed |
| --- | ---: | --- | --- | ---: |
| `driver.py check` reference solution (`controls/pass/`) | 60 tasks | Grader image (`phase0-grader:gf551-pinned`) | `PASS` | 60 / 60 |
| `driver.py check` wrong answer (`controls/fail/`) | 60 tasks | Grader image (`phase0-grader:gf551-pinned`) | `FAIL` (first line names missed obligation) | 60 / 60 |
| `driver.py check` untouched `seed/` | 60 tasks | Grader image (`phase0-grader:gf551-pinned`) | `FAIL` | 60 / 60 |
| Numeric comparison: reference whole numbers with decimal point | 24 new tasks | Grader image (`phase0-grader:gf551-pinned`) | `PASS` | 24 / 24 |
| Numeric comparison: one number changed by one | 24 new tasks | Grader image (`phase0-grader:gf551-pinned`) | `FAIL` | 24 / 24 |
| Numeric comparison: one number written as text | 24 new tasks | Grader image (`phase0-grader:gf551-pinned`) | `FAIL` | 24 / 24 |
| Starting test (`pytest`) on untouched `seed/`, `--network none` | 24 new tasks | Client image 17 (`phase0-client:2.2.7-ripgrep`) | Exit status 1 (>=1 test failed, 0 errors) | 24 / 24 |
| Starting test (`pytest`) on `controls/pass/`, `--network none` | 24 new tasks | Client image 17 (`phase0-client:2.2.7-ripgrep`) | Exit status 0 (all collected tests pass) | 24 / 24 |
| Regression tests alone on untouched `seed/` | 4 regression tasks | Client image 17 (`phase0-client:2.2.7-ripgrep`) | Exit status 0 | 4 / 4 |
| Regression tests alone on `controls/fail/` | 4 regression tasks | Client image 17 (`phase0-client:2.2.7-ripgrep`) | Exit status 1 | 4 / 4 |

Each starting test collected 2 to 4 tests. On the untouched `seed/`, 1 to 3 tests failed, and no test had a collection error.
The private note of the suite records each command and the collected, passed and failed counts and the exit status of each task.

## Fixed calibration settings

All container images and model artifacts come from [the registered artifact list](registered-artifacts.md).
Per [the rule for the two client images](registered-artifacts.md#rule-for-the-two-client-images), this calibration uses client image 17 (`phase0-client:2.2.7-ripgrep`) and is never pooled with runs from client image 7.

| Input | Fixed setting |
| --- | --- |
| Arm | Bare arm (`--arm A`) via `scripts/eval/phase0.py` |
| Budget option | `--generated-token-budget` (medium: 16,000 generated tokens / 64 calls; long: 25,000 generated tokens / 120 calls) |
| Context and output limits | `--context-tokens 32768`, `--output-tokens 4096` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf` (`unsloth/gemma-4-12b-it-GGUF` at `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`), alias `default`, steering off |
| Engine image | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | One RTX 5060 Ti with 16 GB, stock attention, 16-bit key and value caches, batch and microbatch 1,024, two slots of 32,768 tokens, eight context checkpoints per slot, slot saving on, host prompt cache off (`LLAMA_ARG_CACHE_RAM=0`) |
| Client image | OpenCode 2.2.7 with ripgrep, `phase0-client:2.2.7-ripgrep`, `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `phase0-grader:gf551-pinned`, `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Calibration seeds | Seeds `1` and `2` on the 24 new candidate tasks (48 scored runs total) |
| Smoke check | Seed `99` on 3 candidate tasks (1 medium, 1 long single-request, 1 long session script); ungraded and unscored |
| Harness commit | Clean merge commit of this registration on `dev` |

### Selection, replacement and compute cap rules

1. **Delivery target.** The bare arm delivers **20 % to 60 %** of the 48 calibration runs (**10 through 28** deliveries).
2. **Quick-pass exclusion.** A candidate task is a quick pass if both seeds deliver and each run uses at most 25 % of both limits (`<= 4,000` generated tokens and `<= 16` calls for medium; `<= 6,250` generated tokens and `<= 30` calls for long). The frozen set accepts **0 quick passes**. Replace any quick pass with a new candidate of the same stratum and form, or revise difficulty properties across the affected group.
3. **Broken checks and validity.** The frozen set requires **0 broken checks** (`INDETERMINATE`) and **2 valid runs** (`status == "ok"`) per selected task.
4. **No retry of an `infra_error` seed.** Never retry an `infra_error` seed on an unchanged task. Disqualify that candidate and replace it with a new task of the same stratum and form, or apply a group-level difficulty revision, and calibrate only changed or replacement tasks. Keep the original valid records of unchanged tasks.
5. **No cherry-picking by client check counts.** Select or replace tasks only by validity, quick-pass status, and group-level difficulty target—never by individual failed client check counts.
6. **Compute and revision caps.** Cap calibration at **12 GPU hours** (including smoke check and any replacements) and at most **2 revision rounds**.

### Rented-card rule

Run calibration on the development server's home RTX 5060 Ti first.
If home-card queue time would materially delay the critical path, Part 2 may rent one RTX 5060 Ti machine under the 50 US dollar combined rental guard under all of these conditions:

- Commit a dated amendment on this page naming the rented machine type and confirming the stripped-suite protocol before the first scored run on the rented machine.
- Copy only a stripped suite to the rented machine: omit `grade`, `grader/` and `controls/`, replace obligation names with numbers, and pack workspace snapshots during runs.
- Keep all hidden tests and hidden grading strictly on the development server (`phase0-grader:gf551-pinned`), and place no project secret on the rented machine.
- Verify copied records on the development server and destroy the rented machine immediately when its runs finish.

## Client-evidence coverage measurement (post-calibration)

After calibration finishes and freezes `phase0-development-split-v4`, Part 2 publishes aggregate counts only (never private task IDs, task text, hidden-check names, or file/function names) in two tables, keeping client image 17 strictly separate from client image 7:

1. **Suite-level task coverage (all 60 tasks, split by `24 first`, `12 v3`, `24 v4`, stratum, form and starting-test class):**
   - Count of tasks with no starting test in `seed/`.
   - Count of tasks with a `C1` starting test (passes untouched on `seed/`).
   - Count of tasks with a meaningful `C2` message-1 starting test (exits 1 on untouched `seed/` and 0 on `controls/pass/`).
   - Session-script per-message starting-test coverage totals (`M = 1` vs `M > 1`) from the private coverage manifest.
2. **Run-level meaningful client-evidence coverage on the 48 calibrated bare runs (`24 v4` tasks x seeds 1 and 2, client image 17):**
   - Total work requests across the 48 runs.
   - Work requests carrying any client test result (Stream B wide and main test-program rules of [Reconciliation of client test evidence across task sets](client-test-evidence-reconciliation.md#definitions)).
   - Work requests carrying a **meaningful** client test result: test observations in classes `C2`, `C3a` or `C4` (both passing and failing, never pooling `C1` old-behaviour passes with `C2`/`C3a`/`C4`), plus their share of all work requests.
   - Failed client checks under definition D3 of [Client evidence in the runs of the selected model file](client-evidence-count.md#definitions).
   - Runs and distinct tasks with at least 1 failed client check.
   - Undelivered runs with an unrepaired failed client check.

## Calibration result

The calibration ran on 2026-12-21 on the home RTX 5060 Ti of the development server, with the fixed settings above.
The smoke check is the one exception. The [deviation in the smoke check](#deviation-in-the-smoke-check) describes it.
No machine was rented, so the [rented-card rule](#rented-card-rule) did not apply. The rental cost is 0 US dollars.
The frozen set meets each [selection rule](#selection-replacement-and-compute-cap-rules) after two revision rounds.

### Deviation in the smoke check

The registration says that the smoke check is ungraded and unscored. The smoke check was not ungraded.
The booking script ran the normal harness for seed 99, and that harness grades each run.
So the private records hold a grader state and a grade for each of the three smoke runs, and the booking log shows the three grades.
The registration and these records stay as they are.
A session of this item saw the three grades in the booking log. No selection, replacement or revision used them.
The first revision came from a quick pass in the seed 1 and seed 2 runs of the first round.
The second revision came from the delivery of the seed 1 and seed 2 runs of the second round.
The scored sample does not include the three smoke runs. It holds only runs of seeds 1 and 2.

### Frozen tag

| Input | Value |
| --- | --- |
| Private tag | `phase0-development-split-v4` |
| Private commit | `c2df0bdff106745223c5bd7aebc41f9c524dce22` |
| `suite.json` SHA-256 (60 tasks) | `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc` |
| SHA-256 of the private record manifest | `5b88e0027f4954f99ac4389d73f57c5de1f3a9d47cfca552c1ac881b19aebae9` |
| Harness commit | `1baaa20763f8e8b30ca40f94c28f907e6f3a81ca`, with no local change |

- `git diff phase0-development-split-v3..phase0-development-split-v4` shows 0 changed lines in the folders of the 36 `v3` tasks.
- The tags `phase0-development-split-v1`, `phase0-development-split-v2` and `phase0-development-split-v3` did not move.
- The offline controls ran again on the frozen commit, with the result below.

| Offline control | Scope | Required result | Observed |
| --- | ---: | --- | ---: |
| `driver.py check` reference solution | 60 tasks | `PASS` | 60 / 60 |
| `driver.py check` wrong answer | 60 tasks | `FAIL` | 60 / 60 |
| `driver.py check` untouched `seed/` | 60 tasks | `FAIL` | 60 / 60 |
| Numeric comparison, three controls | 24 new tasks | As in the table of the candidate controls | 24 / 24 |
| Starting test on untouched `seed/`, client image 17 | 24 new tasks | Exit status 1 | 24 / 24 |
| Starting test on `controls/pass/`, client image 17 | 24 new tasks | Exit status 0 | 24 / 24 |
| Regression tests alone on untouched `seed/` and on `controls/fail/` | 4 regression tasks | Exit status 0, then 1 | 4 / 4 |

### Blinding attestation

- The sessions of this item read no hidden-check text field: `check_reason`, `grade_reason` or `grade_output` of a run, or `reason` or `output` of a request state.
  Their scripts printed run records only through a list of allowed fields.
- A search of the three session transcripts of this item found no printed value of these fields.
- The replacement and the two revisions used only the validity, the delivery, the generated tokens and the calls of each run.
  For the runs that were not valid, the session also read the client logs and the request rows.
- No session of this item fetched, listed, checked out or read `confirmation-split` or `confirmation-candidates-v1`.
  The private clones of this item hold only the `dev-split` branch, local work branches on it, and the `v3`, `v4` candidate and `v4` tags.

### Delivery

The bare arm delivered 22 of 48 runs (45.8 %). The target was 10 through 28 deliveries.

| New tasks | Runs | Valid | Delivered | Share of valid runs |
| --- | ---: | ---: | ---: | ---: |
| Medium (9 tasks) | 18 | 18 | 13 | 72.2 % |
| Long (15 tasks) | 30 | 30 | 9 | 30.0 % |
| **All (24 tasks)** | **48** | **48** | **22** | **45.8 %** |

| Task form | Runs | Valid | Delivered | Share of valid runs |
| --- | ---: | ---: | ---: | ---: |
| Debugging of a defect | 10 | 10 | 6 | 60.0 % |
| Change in several files | 10 | 10 | 6 | 60.0 % |
| Incomplete implementation to finish | 8 | 8 | 3 | 37.5 % |
| Regression prevention while new work is added | 8 | 8 | 7 | 87.5 % |
| Session script of 4 or 5 messages | 12 | 12 | 0 | 0.0 % |

- Quick passes: 0. Broken checks (`INDETERMINATE`): 0. Valid runs: 48 of 48.
- The median run took 3.87 minutes.
- No task was selected, changed or replaced because of its number of failed client checks.

### Revision rounds

The first round ran the 48 runs of the 24 candidates. 42 runs were valid, and 27 were delivered.

- One debugging task was a quick pass.
- Six runs of four tasks ended with `infra_error`. In each, the client ended with exit status 1 while it compacted the conversation.
  Before each failure, the model had read back its own result file of 18 to 167 KB. The reference result files have 352 to 529 bytes.
  The private note gives a hypothesis for the large files. This item did not test it.

The first revision round followed:

1. **Debugging group.** The quick pass was in the debugging group. So the prompts of all five debugging tasks changed in the same way: each prompt now tells two of the three symptoms.
   The starting code, the starting tests, the documents and the hidden checks did not change.
2. **Replacement of the four tasks with an `infra_error`.** A seed of an unchanged task does not run again, so these four tasks could not enter the set.
   Four new tasks of the same stratum and form replaced them: one medium incomplete implementation, one medium regression task and two long regression tasks.
3. **Kept runs.** The 15 other new tasks did not change. Their 30 runs of the first round stay in the result.

The second round ran the 9 changed or replacement tasks with seeds 1 and 2 (18 runs). All 18 runs were valid, and 16 were delivered.
With the 30 kept runs, 35 of 48 runs were delivered. This is above the target of 28.
Three long tasks were quick passes: one debugging task and two regression tasks.

The second revision round followed. The rules permit no third.

1. **Group rule.** The change applies to each task form whose delivery was above 60 %, the top of the target:
   debugging (8 of 10), regression (7 of 8) and session script (11 of 12). These forms have 15 tasks.
   The forms "several files" (6 of 10) and "incomplete implementation" (3 of 8) did not change. Their 18 runs stay, with 9 deliveries.
2. **Correction log.** Each of the 15 tasks got a log of corrections to its data table, and its document got a section with the rule of the log.
   About 6 % of the rows have a wrong first value and a correction. For about a third of these, an earlier wrong correction comes first.
   About 3 % more rows are new rows that a correction removes. After all corrections, the rows are the rows of the earlier version.
   So no expected result changed. The task generator asserts this for each task.
3. **One more obligation in the long tasks of the forms with a quick pass.** Each long debugging task got one more defect that the prompt does not name.
   Each long regression task got one more new function that the prompt names, and one more field in the result file.
   These are 4 tasks, with their own hidden checks.
4. **Unchanged parts.** The 36 `v3` tasks and the 9 tasks of the two other forms kept every byte.

The third round ran the 15 changed tasks with seeds 1 and 2 (30 runs). All 30 runs were valid, and 13 were delivered. With the 18 kept runs, 22 of 48 runs were delivered, and no task was a quick pass.
No session script delivered in the third round. The rules select on the delivery of the whole set, so no task changed for this.

### GPU hours

| Booking | Purpose | Seconds | GPU hours |
| --- | --- | ---: | ---: |
| `gpu-YP8UFX` | Smoke check, seed 99 on 3 tasks; graded (see the [deviation](#deviation-in-the-smoke-check)) and not in the scored sample | 977 | 0.2714 |
| `gpu-4WQP9P` | First round; a wrong path stopped it before the first run | 13 | 0.0036 |
| `gpu-HN8HJ7` | First round | 6,027 | 1.6742 |
| `gpu-9V89FS` | First round | 5,070 | 1.4083 |
| `gpu-XCGEEB` | Second round | 3,245 | 0.9014 |
| `gpu-2GAR53` | Third round, 22 runs; it stopped before its reserve | 6,170 | 1.7139 |
| `gpu-MD7ZZU` | Third round, the last 8 runs | 2,576 | 0.7156 |
| **Total** | | **24,078** | **6.6883** |

The cap was 12 GPU hours. The token counts of the changed tasks ran on the processor of the development server, with no booking.

### Client-evidence coverage

Both tables count client image 17 only. No run of client image 7 is in them.

**1. Suite-level coverage of the 60 tasks.** A starting test is `C1` when it passes on the untouched `seed/`.
It is `C2` when it fails on the untouched `seed/` and passes on the reference solution.

| Group | Tasks | No starting test | `C1` at message 1 | `C2` at message 1 |
| --- | ---: | ---: | ---: | ---: |
| `24 first` | 24 | 24 | 0 | 0 |
| `12 v3` | 12 | 0 | 6 | 6 |
| `24 v4` | 24 | 0 | 0 | 24 |
| **All** | **60** | **24** | **6** | **30** |

| Stratum | Tasks | No starting test | `C1` at message 1 | `C2` at message 1 |
| --- | ---: | ---: | ---: | ---: |
| Short | 8 | 8 | 0 | 0 |
| Medium | 21 | 8 | 3 | 10 |
| Long | 31 | 8 | 3 | 20 |

| Task form | Tasks | No starting test | `C1` at message 1 | `C2` at message 1 |
| --- | ---: | ---: | ---: | ---: |
| Single request with no form label (`24 first` and `12 v3`) | 24 | 20 | 3 | 1 |
| Session script | 18 | 4 | 3 | 11 |
| Debugging of a defect | 5 | 0 | 0 | 5 |
| Change in several files | 5 | 0 | 0 | 5 |
| Incomplete implementation to finish | 4 | 0 | 0 | 4 |
| Regression prevention while new work is added | 4 | 0 | 0 | 4 |

The session scripts have this starting-test coverage by message.
No starting test checks the behaviour that a message `M > 1` asks for. 40 of these 48 messages have a starting test of class `C1`. The other 8 have no starting test.

| Group | Session scripts | Messages `M = 1` | `C2` at `M = 1` | Messages `M > 1` | `C2` at `M > 1` | `C1` at `M > 1` | No starting test at `M > 1` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `24 first` | 4 | 4 | 0 | 8 | 0 | 0 | 8 |
| `12 v3` | 8 | 8 | 5 | 19 | 0 | 19 | 0 |
| `24 v4` | 6 | 6 | 6 | 21 | 0 | 21 | 0 |
| **All** | **18** | **18** | **11** | **48** | **0** | **40** | **8** |

**2. Run-level coverage of the 48 calibrated bare runs.**
A work request carries a client test result when the result of a shell call that runs a test command first arrives in its messages.
The command rules are Rule T main and Rule T wide of the [reconciliation page](client-test-evidence-reconciliation.md#definitions).
The registered Stream B count of that page counts only clean results, with no non-zero exit status.
A second count, which is not registered, counts the results of all exit statuses.
The meaningful count uses all exit statuses, because the registration counts passing and failing results there.
The blind classifier of that page gives the class. A meaningful result has class `C2`, `C3a` or `C4`. `C1` results are counted apart.
Failed client checks follow definition D3 of [Client evidence in the runs of the selected model file](client-evidence-count.md#definitions).
The replay used `FailedChecks` of the endpoint verifier at ATLAS commit `c00ec02f`, with the compaction client rows.

| Count | Value |
| --- | ---: |
| Work requests | 1,212 |
| Work requests with a clean client test result, Rule T main (registered Stream B) | 84 |
| Work requests with a clean client test result, Rule T wide (registered Stream B) | 85 |
| Work requests with a client test result of any exit status, Rule T main | 142 |
| Work requests with a client test result of any exit status, Rule T wide | 143 |
| Work requests with a meaningful client test result (`C2`, `C3a` or `C4`), any exit status | 60 (5.0 % of all work requests) |
| Work requests with a `C1` client test result (not pooled with the line above) | 28 |
| Failed client checks (D3) | 1 |
| Runs with at least 1 failed client check | 1 |
| Distinct tasks with at least 1 failed client check | 1 |
| Undelivered runs with a failed client check that was not repaired | 0 |

Observations:

- 60 of 1,212 work requests (5.0 %) carry a meaningful client test result: 55 of class `C2`, 4 of class `C3a` and 1 of class `C4`.
- The registered Stream B count leaves out 58 of the 143 work requests under Rule T wide. Each test result of these 58 requests has a non-zero exit status.
- Across all exit statuses, 54 test results under Rule T wide collected no test (class `C6`). 1 result has class `C3b`.
- The replay found 1 failed client check, and D3 counts it as repaired.
- So 0 of the 48 runs are undelivered runs with a failed client check that was not repaired.
  In these runs, a mechanism that acts only on a failed client check that was not repaired has no run to change.
  This is a count on 48 runs, and not a measurement of such a mechanism.

The coverage script and the replay test passed their self-checks on synthetic transcripts.
The private manifest records the SHA-256 of each script and of each output.
