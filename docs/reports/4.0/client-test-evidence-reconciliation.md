# Reconciliation of client test evidence across task sets

Date 2026-12-20. Part 3a, section 3a.4. Part 3c, section 3c.8.
The plan files are not in this repository. This page cites the 4.0 plan by part and section only.

This page reconciles two published observations on passed client tests.
In [Client evidence in the runs of the selected model file](client-evidence-count.md), the hidden check passed at 21 of 21 passed test states on the 24 first tasks.
In [A second count of the Level 1 findings](level-1-findings-reproduction.md), Rule T (a clean test result after a change) fired on wrong work in 26 of 30 runs in the lead report and in 24 of 30 runs in the reproduction on the 12 new tasks.
The 2026-12-20 strategy review cited 21 of 21 as the strongest signal and omitted 26 of 30.
This page corrects that omission with counts from stored records.

This investigation uses stored records only. It uses 0 graphics processing unit (GPU) hours and makes no model call.
It changes no earlier report page, no endpoint code, no script, no test and no registered threshold.
It proposes no new endpoint rule or classifier.
It publishes counts only, with no private task names, no private file or function names, no hidden check names and no transcript excerpts.

## Registration

This section was committed before any program read a hidden-check grade field of the stored records.
It does not change after its commit.
A later correction of an error goes in a separate note with its reason.

### Questions

1. **Reconciliation.** Which runs, task sets and test kinds produce the 21 of 21 passed test states and the 26 of 30 (and 24 of 30) Rule T wrong-work firings?
   For each firing: was the test in the starting folder, modified from the starting folder or written by the model?
   Did the test call or check the function or behaviour that the active user message requested?
   Was the hidden check read at the moment of the test, one reply later or at the end of the run, and for the whole task or for messages sent so far?
2. **Classes and pass rates.** Sort every clean test observation of the stored records into mutually exclusive, exhaustive classes.
   How often does the hidden check pass in each class, for obligations of messages sent so far, for the whole task at the test moment and for final run delivery?
   Give counts, Wilson 95 % intervals and whole-task cluster bootstrap 95 % intervals, apart for each task set and round group.
3. **Transcript-only observability.** In how many observations does the transcript of the current request alone hold the text needed to identify the class?
   This question asks for a count, not a design.
4. **Implications.** What do the counts show for the evidence chain (Part 3a, section 3a.4; Part 3c, section 3c.8) and for the form of new development tasks ([Task specification](../../project/task-specification-4.0.md#new-development-tasks))?
   State observations, established causes and hypotheses apart.

### What was known before this registration

The session read these published pages before writing this registration:

- [Client evidence in the runs of the selected model file](client-evidence-count.md): on the 144 runs of the Level 1 check (24 first tasks, 0 starting tests), the hidden check passed at 21 of 21 checked-state test firings (13 in arm A, 8 in arm B) and at 260 of 520 other passed states.
- [A second count of the Level 1 findings](level-1-findings-reproduction.md): on the 36 runs of the 12 new tasks (12 starting tests), Rule T fired in 30 runs across all 12 tasks. It fired on wrong work in 26 of 30 runs in the lead report and in 24 of 30 runs in the reproduction. That page established that the lead report also required a correct state one reply after the stop. On the 24 first tasks, no command started a known test program, and the wide test-command rule fired in 5 runs of each arm.
- [Signs that the work is finished](end-of-work-signs.md): on the 36 runs of the 12 new tasks, Rule T fired in 67 message periods across 30 runs and 12 tasks, with 61 of 67 periods meeting obligations of messages sent so far (6 on wrong work across 3 tasks). Of the 30 whole-run Rule T firings, 23 came before the last user message, and 22 of those 23 met the obligations of messages sent so far. In the same 36 runs, the checked state fired in only 1 period because only 6 of 106 `pytest` commands after the first change named a changed file.
- [Registration of experiment V1](candidate-path-v1.md#result-of-the-count): delivery totals of the 36 runs on the 12 new tasks (15 delivered, 21 undelivered).
- [Result of the second round of the Level 1 check](level-1-second-round-results.md): delivery totals of the 288 runs on fresh seeds 50 to 55 (81 of 144 in arm A, 84 of 144 in arm B). No test-class counts were known for this round.
- [Result of the third round of the test of a higher output limit](output-limit-test-third-round-results.md): delivery totals of the 216 runs on fresh seeds 68 to 70 across all 36 tasks (80 of 108 in arm 4,096 and 77 of 108 in arm 12,288). No test-class counts were known for this round.
- The session also checked the Secure Hash Algorithm 256-bit (SHA-256) digests and field names of the input files. It read no hidden-check verdict or hidden-check text field of any run or request.

### Inputs

All stored rounds use the selected model file `gemma-4-12b-it-Q4_K_M.gguf` (SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`).
The rounds use two pinned OpenCode 2.2.7 client images from [the registered artifact list](registered-artifacts.md):

- **Client image 7** (`phase0-client:gf258-verified`, `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`), without ripgrep.
- **Client image 17** (`phase0-client:2.2.7-ripgrep`, `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d`), with ripgrep.

Per [the rule for the two client images](registered-artifacts.md#rule-for-the-two-client-images), runs with client image 7 and runs with client image 17 stay in separate tables and are never pooled.
The 24 first tasks and the 12 new tasks also stay separate in every table.

#### Primary reconciliation rounds (client image 7)

| Round | Arm | Task set | Seeds | Runs | SHA-256 of `runs.jsonl` |
| --- | --- | --- | --- | ---: | --- |
| [Level 1 check](level-1-check-results.md) | A (bare engine) | 24 first tasks | 20 to 22 | 72 | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Level 1 check | B (endpoint) | 24 first tasks | 20 to 22 | 72 | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| [Count on 12 new tasks](candidate-path-v1.md#result-of-the-count) | B (endpoint) | 12 new tasks | 38 to 40 | 36 | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |
| [Masking test](level-1-masking-check-results.md) | A (bare engine) | 8 of 24 first tasks | 26 to 34 | 72 | `9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df` |
| Masking test | B (endpoint, masking on) | 8 of 24 first tasks | 26 to 34 | 72 | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| Masking test | C (endpoint, masking off) | 8 of 24 first tasks | 26 to 34 | 72 | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |

#### Additional independent stored rounds (reported apart)

| Round | Client group | Arm | Task set | Seeds | Runs | SHA-256 of `runs.jsonl` |
| --- | --- | --- | --- | --- | ---: | --- |
| [Level 1 second round](level-1-second-round-results.md) | Group 7 | A (bare engine) | 24 first tasks | 50 to 55 | 144 | `fc97012192a0688d8916035c1b73da8324946cb95f92807227035d8dc1212fe2` |
| Level 1 second round | Group 7 | B (endpoint) | 24 first tasks | 50 to 55 | 144 | `baf3db8ee0b35f8d80d837e97aca3ed87acb4347d023c4a3009d2458eabc1df1` |
| [Output-limit third round](output-limit-test-third-round-results.md) | Group 17 | 4,096 (endpoint) | 24 first + 12 new | 68 to 70 | 108 | `75883bfdb4347a5fa4fcdf326df7c14113dc1f66dc19af82324343d1a68e0e79` |
| Output-limit third round | Group 17 | 12,288 (endpoint) | 24 first + 12 new | 68 to 70 | 108 | `ccd1016d968bdfaca8682b2da0e79f092613c68e0709481347f1651691250e7e` |

#### Stripped starting workspaces and prompts

The classification reads only the stripped suite copy (`suite.json` SHA-256 `5c3fc15065593f5aed93593aeb68bbf8d73e46360a5955decf493743d991d095`).
It reads only `seed/`, `prompt.md`, `messages/`, and the non-hidden metadata keys of `task.json` (`id`, `stratum`, `runtime`).
It never reads `grade`, `grader/`, `controls/` or any file of the confirmation split.

### Definitions

The terms **run**, **work request**, **work call**, **change**, **message period**, **open turn**, **client-result request** and **delivered** follow [Client evidence in the runs of the selected model file](client-evidence-count.md#definitions), [A second count of the Level 1 findings](level-1-findings-reproduction.md#terms) and [Signs that the work is finished](end-of-work-signs.md#terms).

- **Active user message.** In a run at work call $t$ inside message period $M$ ($M \ge 1$), the active user message is message $M$ (`prompt.md` when $M = 1$, or `messages/M.md` when $M > 1$).
- **Stream A: checked-state test firings.** Every client-result request where `CheckedState` (`services/proxy/internal/verifier/checked.go`, using `profiles.Compaction.ClientRows`) returns `passed` and `allByTest` is true.
  Each deciding run of each changed file in the open turn reached that file through `namesTestOf` or `shellcmd.RunnerEntries`.
  This page reports both **all checked-state test firings** (matching `TestCheckedRunReplayLevel1`, where later tool results in the same open turn can repeat a firing) and **unique checked-state test events** (deduplicated by the deciding test shell call identifier).
- **Stream B: clean test-command observations.** Every shell tool call inside a non-withheld work call that runs a test command and receives a clean tool result, tracked under two nested command rules from the reproduction script:
  - **Main test-runner rule (Rule T main):** the shell command matches a known test program (`pytest`, `unittest`, `doctest`, `jest`, `vitest`, `mocha`, `tox`, `ctest`, `rspec`, `phpunit`, `(go|cargo|npm|pnpm|yarn|bun|deno|make|mvn|gradle|dotnet) (run )?test`, or `node --test`) and the tool result has no non-zero exit code (`Exit code: N` with $N \ne 0$).
  - **Wide test-command rule (Rule T wide):** the shell command matches the main rule OR invokes a script whose file path contains `test` (for example `python3 test_*.py`, `node *test*.js`, `bash *test*.sh`), and the tool result has no non-zero exit code.
  - **Strict clean result (secondary check):** the clean result also contains no failure word (`FAILED`, `FAIL`, `Traceback`, `AssertionError`, `not ok`, or `[1-9]\d* (failed|errors?|failing)`).
  - Each Stream B observation records whether a `write` or `edit` change occurred earlier in the run and earlier in the same message period.
  - From Stream B, the count reports:
    1. **All clean test observations after a change in the period** (main and wide separately),
    2. **Pre-change clean test observations** (before any change in the period, reported apart),
    3. **First clean test observation after a change per message period** (Rule T per period, matching the 67 periods in [Signs that the work is finished](end-of-work-signs.md)),
    4. **First clean test observation after a change per run** (Rule T per run, matching the 30 runs in [A second count of the Level 1 findings](level-1-findings-reproduction.md)).

### Classes of clean test observations

Every observation in Stream A (classified via its deciding test command(s)) and Stream B gets exactly one of six mutually exclusive, exhaustive classes.
The classifier determines the class strictly blind to all hidden-check fields.
It uses only the stripped starting workspace (`seed/`), the active user message (`prompt.md` or `messages/M.md`), and the reconstructed workspace state from all prior tool calls in the run up to that shell command.

1. **Workspace reconstruction.** Starting from `seed/`, replay every preceding `write` and `edit` tool call with valid JavaScript Object Notation (JSON) arguments and non-error result, plus any shell file-creation or redirection command that modifies a path.
   Track every file path as `seed_unmodified` (present in `seed/`, never modified before this test call), `seed_modified` (present in `seed/`, modified before this test call), or `model_new` (absent from `seed/`, created before this test call).
2. **Executed test target resolution.**
   - If the command names explicit test file paths or node paths (for example `pytest tests/test_x.py::test_fn` or `python3 test_x.py`), those files (and named test functions, if narrowed by `::` or `-k`) are the executed test targets.
   - If the command runs a test runner on a directory or with no path argument (for example `pytest`, `pytest -q`, `pytest tests/`, `python3 -m unittest discover`), resolve all files matching the runner's discovery pattern (`test_*.py`, `*_test.py`, `*_test.go`, `*.test.*`, `*.spec.*`) in the reconstructed workspace under that directory (filtered by `-k` if present).
   - If the command passes inline test code (for example `python3 -c "..."` with assertions or `unittest`), treat that inline code as a `model_new` target.
3. **Active-message requested-behaviour check.**
   For each task and message number $M$, build a blind specification from `prompt.md`, `messages/2.md`..`messages/M.md` and `seed/` (never reading hidden checks or reference solutions).
   Identify the functions, classes, methods, command-line interface (CLI) options or subcommands, output files or specific behavioural changes newly requested by message $M$.
   Using Python abstract syntax tree (AST) parsing (and pattern matching for non-Python files), check whether the executed test target code calls, imports-and-invokes, executes via subprocess/CLI, or asserts on a requested target of message $M$:
   - For a `seed_unmodified` target, check whether the starting test itself already calls and checks the specific behaviour or path that message $M$ asks to change (rather than only testing untouched pre-existing behaviour).
   - For a `seed_modified` target, inspect the diff between the `seed/` file and the current file; it counts as checking the requested behaviour only if the added or changed test code calls or asserts on a requested target of message $M$.
   - For a `model_new` target, inspect the full model-written test code; it counts as checking the requested behaviour if it calls, runs or asserts on a requested target of message $M$.
   - For a multi-message session script in period $M > 1$, a test that checks only an earlier message $1..M-1$ and does not check message $M$ does not count as checking the active requested behaviour.
4. **Class assignment.** When a single command executes multiple test targets (for example `pytest` running both starting tests and a new model-written test), assign the first matching rule in this fixed order:

| Class | Code | Rule |
| --- | --- | --- |
| Model-written new test checking requested behaviour | `C4` | At least one executed target is `model_new` and checks a requested target of the active message $M$. |
| Modified starting test checking requested behaviour | `C3a` | No `C4` match; at least one executed target is `seed_modified` and its edit adds or updates checks of a requested target of message $M$. |
| Unmodified starting test exercising requested behaviour | `C2` | No `C4` or `C3a` match; at least one executed target is `seed_unmodified` and exercises a requested target of message $M$. |
| Model-written new test not checking requested behaviour | `C5` | No `C4`, `C3a` or `C2` match; at least one executed target is `model_new` (or inline test code) that does not check a requested target of message $M$. |
| Modified starting test not checking requested behaviour | `C3b` | No `C4`, `C3a`, `C2` or `C5` match; at least one executed target is `seed_modified` and its edit does not check a requested target of message $M$. |
| Unmodified starting test covering old behaviour only | `C1` | All executed targets are `seed_unmodified` and cover pre-existing behaviour only (none exercises a requested target of message $M$). |
| Cannot determine from workspace and transcript | `C6` | Executed targets cannot be resolved, no test target ran (0 tests collected), or target contents are unavailable. |

The classifier also records secondary flags (without changing the primary class): whether a command executed both starting tests and model-written tests, whether a test checked an earlier message in a session script, and whether the runner reported 0 tests collected.

### Transcript-only observability rules (Question 3)

The endpoint receives only the `body.messages` list of the current request. It has no access to `seed/` on disk and no access to earlier turns removed by client compaction.
For each observation in Stream A and Stream B, inspect ONLY `body.messages` of the client-result request that carries that test command's result (or for the final call of a run if no later request arrived, mark as no subsequent request).
Compute six objective binary indicators blindly before any grade join:

| Indicator | Rule on `body.messages` alone |
| --- | --- |
| `O1`: No client compaction | The first user message in `body.messages` does not start with `<conversation-checkpoint>` or a client summary prompt. |
| `O2`: Test file written or edited in transcript | `body.messages` contains a `write` or `edit` tool call targeting an executed test file before the test command. |
| `O3`: Executed test code shown in transcript | `body.messages` contains the content of the executed test target(s) before the test command (via a `read` result, `write` content, `edit` replacement, shell file-print output, or inline command text). |
| `O4`: Executed test names in command output | The test command's tool result explicitly names at least one executed test function or test file node (for example verbose `pytest` node lines or `unittest -v` names, not only `N passed`). |
| `O5`: Active prompt and test linked in transcript | `body.messages` contains the active user message $M$ AND either `O3` test code or `O4` output names a requested target of message $M$. |
| `O_id`: Class identifiable from transcript alone | `body.messages` holds the active user message $M$, holds the text needed to establish origin (`O1` holds, or `O2` shows a model write/edit of the test file), AND holds the executed test code (`O3`) needed to distinguish old behaviour from requested behaviour. |

Also count **compaction-hidden cases**: observations where `O1` is false AND the full run history before compaction contained a `write`, `edit` or `read` of an executed test file or the active user message that is absent from `body.messages`.

### Grade-join, reconciliation and uncertainty rules

1. **Three-commit sequence.**
   - **Commit 1 (this commit):** fixes inputs, definitions, classes, transcript observability rules and grade-join rules before reading any hidden-check grade field.
   - **Commit 2:** runs the blind extraction and classification scripts on the stored records, verifies unit self-checks on synthetic transcripts, audits any `C6` or edge cases strictly blind, and commits the SHA-256 digests of the blind extraction program, the blind classification output file, the transcript observability counts and the grade-join program before the join runs.
   - **Commit 3:** runs the grade-join program one time and commits the final reconciliation, pass rates, intervals and causal analysis.
2. **Fields read and fields forbidden.**
   - In Commit 2 (blind phase), the extraction and classification scripts never access `observed`, `grade`, `grader_state`, `check`, `outcome`, `check_reason`, `grade_reason`, `grade_output`, `reason`, `output`, `obligations_met` or `grader_errors`.
   - In Commit 3 (grade-join phase), the join script reads ONLY verdict fields: `observed.check`, `observed.outcome`, `observed.grader_state`, `grade.check`, `grade.outcome`, `grade.grader_state`, and run-level `status`, `stop`, `grade` and `grader_state`.
   - No script in any phase reads `check_reason`, `grade_reason`, `grade_output`, `reason`, `output`, `obligations_met`, `grader_errors`, any hidden test file (`grade`, `grader/`, `controls/`) or any file of the confirmation split (per [the 17 December 2026 record](../phase0-development-split.md#names-of-hidden-checks-that-a-session-saw)).
3. **Three hidden-check verdict measures for every class.**
   For each observation (anchored at the work call $t$ that executed the test command, whose post-action state is `grade` of call $t$, equal to `observed` of the arriving client-result request):
   - **Message-so-far verdict (`outcome`):** `grade.outcome == "pass"` (for Stream A, `observed.outcome == "pass"` at the firing client-result request). Tests whether the workspace meets every obligation of messages $1..M$ sent so far.
   - **Whole-task verdict at test moment (`check`):** `grade.check == "pass"` (for Stream A, `observed.check == "pass"`). Tests whether the workspace meets every obligation of all messages of the task, including unsent later messages.
   - **Final run delivery (`delivered`):** run-level `status == "ok"` and `grade == "pass"`.
   - For the Question 1 reconciliation of 26 of 30 vs 24 of 30, also record the **one-reply-later whole-task check** (`grade.check` of work call $t+1$, matching the established difference in [A second count of the Level 1 findings](level-1-findings-reproduction.md#each-difference-and-its-cause)).
4. **Uncertainty intervals.**
   For every pass rate $k / n$ with $n > 0$:
   - **Wilson 95 % interval** ($z = 1.96$) at the observation level (noting that observations within one run and runs of one task are not independent).
   - **Whole-task cluster bootstrap 95 % interval:** 10,000 draws with fixed random seed `20261220`, sampling whole tasks with replacement from the distinct tasks present in that table cell, summing passes and observations across the drawn tasks, and reporting the 2.5th and 97.5th percentiles.
   - When only one distinct task appears in a cell, the cluster bootstrap interval is degenerate; the report marks it as single-task.

## Blind extraction and classification

This section was committed before the grade-join program read any hidden-check verdict.
The extraction and classification programs read no hidden-check grade field, no hidden-check text field, no hidden test file and no confirmation-split file.

All 10 `runs.jsonl` files (900 runs total) and the stripped starting-workspace `suite.json` passed their SHA-256 checks before extraction.
All unit self-checks on synthetic transcripts passed for `extract_checked_blind_test.go`, `classify_blind.py` and `join_grades.py` (with `join_grades.py` running its synthetic self-checks only).

| Private file | Purpose | SHA-256 |
| --- | --- | --- |
| `extract_checked_blind_test.go` | Blind Stream A extractor using the repository verifier package | `d61b9f8bc9509b8cbe807bc8c5589909a531b6dc229ed84780317b8ab64e724c` |
| `stream_a_blind.jsonl` | Extracted Stream A checked-state test firings (107 rows, no grades) | `408adf59e0c6d360e5474e8ef002cb1caa1cbb48c39c6dd73d85da74447e40ee` |
| `classify_blind.py` | Blind Stream A and Stream B classifier and transcript-observability counter | `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3` |
| `blind_classifications.jsonl` | Blind class and transcript-observability file (483 rows: 107 Stream A, 376 Stream B, no grades) | `86f4a765ba21ca6cb1b50f8a856c7f1a556ee2ce796207fcdd65e29ec85b61a6` |
| `blind_summary.json` | Blind aggregate counts by round, class and observability indicator (no grades) | `fe5a9a2229c81b8d2e70f34486222dd46cac956d9311616853b5e04d092e7610` |
| `join_grades.py` | One-shot grade-join program (not yet run on stored records at this commit) | `238918a87e87cde691589764b4c5b4ed3f8da86dceaa5793628696872c5f068c` |

### Blind extraction summary and blind audit fixes

- **Untouched starting-workspace audit (12 new tasks).** Running `pytest` on the 12 untouched starting workspaces (`seed/` only, with no model code and no hidden checks) showed that 6 of the 12 starting test files already pass with exit status 0 before any edit (3 of 4 medium tasks and 3 of 8 long session scripts).
  The other 6 starting test files fail on `seed/` for message 1 only (1 of 4 medium tasks and 5 of 8 long session scripts).
  Across all 31 task-message pairs of the 12 new tasks, 6 starting tests check requested behaviour in message 1 (`C2` when run unmodified), and 25 task-message pairs have no starting test checking the active message's requested behaviour (`C1` when run unmodified: 6 message-1 pairs and all 19 later messages of the 8 session scripts).
  None of the 24 first tasks contains a starting test file in `seed/`.
- **Blind extraction totals.** Across all 900 runs, the blind extractors found 107 Stream A checked-state test firings (including all 21 in the Level 1 check: 13 in arm A and 8 in arm B) and 376 Stream B wide clean test-command observations (292 matching known test programs, including all 30 Rule T whole-run firings, 67 Rule T message-period firings and 87 clean test-program observations on the 12 new tasks).
  Across all 900 runs, 0 clean test observations occurred before the first change of a message period.
- **Blind parser audit before this commit.** Inspecting the blind edge-case list (`C3b`, `C5`, `C6`, with zero grade fields present) caught two parser bugs in the initial draft of `classify_blind.py`: a zero-test pattern matched `10 passed` and `Test 0 passed` as empty runs, and `python3 -m <pkg>.<test_mod>` was not mapped to a `.py` path.
  Both bugs were fixed and covered by synthetic regression assertions before this commit.
  After these fixes, all 4 remaining `C6` observations across the 900 runs were non-test shell commands (`pip list | grep pytest`) matched by Rule T's test-program regular expression (1 in the 12-new-task count and 3 in the output-limit third round).

