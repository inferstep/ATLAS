# Registration of calibration for development split v4

Registered on 2026-12-21, before the first calibration run.
Part 5, section 5.5, Part 7, sections 7.4 and 7.5, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in this repository. This page cites the 4.0 plan by part and section only.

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

*Pending Part 2 execution after this registration merges to `dev`.*
