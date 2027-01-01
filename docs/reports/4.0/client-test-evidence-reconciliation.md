# Reconciliation of client test evidence across task sets

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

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

## Result

The grade-join program `join_grades.py` ran one time on 2026-12-20, after commit `10e252d3`.
It verified the SHA-256 of `blind_classifications.jsonl` and of all 10 `runs.jsonl` files before reading any verdict.
Its output file `joined_results.json` has SHA-256 `dcabd0d581153bd4df91e61606100c139d04dfb553cbecc8db3ab3f8faccf521`.
Across all 376 Stream B observations with a subsequent client request, `grade` of the test-calling work request agreed with `observed` of the arriving client-result request in 376 of 376 cases (0 mismatches).

**Blinding and privacy attestation.** No program in this investigation read `check_reason`, `grade_reason`, `grade_output`, `reason`, `output`, `obligations_met`, `grader_errors`, any hidden test file (`grade`, `grader/`, `controls/`) or any file of the confirmation split (per [the 17 December 2026 record](../phase0-development-split.md#names-of-hidden-checks-that-a-session-saw)).
All numbers below come strictly from verdict fields joined to the pre-committed blind classifications.

### The answer in short

The apparent conflict between **21 of 21 passed** (`client-evidence-count.md`) and **26 of 30 / 24 of 30 wrong** (`level-1-findings-reproduction.md`) does not show that clean tests fail on the 12 new tasks.
Instead, the two counts measured different units, different task sets and different hidden-check scopes:

1. **The 21 of 21 passed states** came from only **10 unique test events in 10 runs across 5 short single-message tasks** of the 24 first tasks (repeated across 21 client-result requests).
   Every one was a model-written standalone Python script (`python3 test_*.py`, class `C4`, 0 `pytest` runs), including 3 scripts with no `assert` statement.
   On short tasks of that set, the first file edit itself already passed hidden grading in 73 of 73 runs ([A second count of the Level 1 findings](level-1-findings-reproduction.md#finding-4-the-first-change)).
2. **On the 12 new tasks, 23 of the 30 Rule T runs fired before the last user message.** All 23 failed the whole-task check (`check`) by construction, yet 22 of those 23 met every active-message obligation (`outcome`). Two more passing medium-task runs (class `C1`, both stopped at the call limit and both delivered) had no later work call, so the lead report's next-reply rule counted them as wrong (turning 24 of 30 into 26 of 30). Only 2 of the 30 runs failed active-message obligations (`outcome`). Measured by `outcome`, **28 of 30 Rule T runs (93.3 %)** and **61 of 67 Rule T message periods (91.0 %)** met every obligation sent so far.
3. **High `outcome` pass rates do not prove that existing starting tests verify new functionality.**
   In the 12 new tasks, **6 of 12 starting test files already pass on the untouched starting workspace before any edit**, and **19 of 19 later session-script messages have no starting test covering their new request**.
   Accordingly, **59 of 87 (67.8 %)** clean `pytest` runs in the primary 12-new-task round and **108 of 205 (52.7 %)** in the independent third round were class `C1` (unmodified starting tests of old behaviour only).
   Class `C1` still showed 93.2 % (12-new-task count) and 98.1 % (output-limit third round) `outcome` pass rates, and even `C6` (`pip list | grep pytest`, which runs no test) passed `outcome` in 4 of 4 cases. That pattern reflects a high base rate of correct work before the test ran, not proof that an old-behaviour test catches missing new functionality.
4. **Transcript-only observability (Question 3).** On the 24 first tasks, the model wrote every test file, so the transcript held the text needed to identify the class in **100 %** of clean test observations.
   On the 12 new tasks, the endpoint saw the text needed to identify the class (`O_id`) in only **38 of 87 (43.7 %)** clean `pytest` runs in the primary round (**6 of 30 = 20.0 %** of Rule T whole-run firings) and **106 of 205 (51.7 %)** in the third round.
   For unmodified starting tests (`C1` and `C2`), the test file was shown in the transcript (`O3`) in only **18 % to 46 %** of runs across the four class-by-round cells (`O_id` had the same 18 % to 46 % range), and the model passed `-v` to `pytest` in **0 of 292** clean test-program runs across all rounds.

### Post-join check of 26 of 30 and additional private files

In `join_grades.py`, the one-shot join copied the test call's verdict when a run had no later work call, which gave 24 wrong under `one_reply_later_check`.
To verify the lead report's 26 of 30 rule directly without altering `joined_results.json`, a small post-join script (`reconcile_26_of_30.py`) ran after the one-shot join.
It used the verdict-only loaders of `join_grades.py` and read only `blind_classifications.jsonl` and the verdict fields of the 12-new-task round.
Its self-check passed, and its output (`reconcile_26_of_30.json`) confirmed 24 wrong at the test call and 26 wrong under the lead report's next-reply rule.
The 2 extra runs counted as wrong are both class `C1`, medium stratum, stopped by `call_limit` with no later work call, and 2 of 2 delivered.
The 4 runs that pass under the lead report's rule are 2 `C1` and 2 `C2` medium runs (3 stopped by `token_limit`, 1 by `client_ended`; 1 of 4 delivered; all 4 have a passing next work call).

The table below completes the SHA-256 list of all private files kept in `gf1327-reconcile` on the development server (together with the 6 files in [Blind extraction and classification](#blind-extraction-and-classification)):

| Private file | Purpose | SHA-256 |
| --- | --- | --- |
| `stream_a_summary_blind.json` | Blind Stream A per-arm totals (no grades) | `d25e9b94c58079d69a34285278b8c46173fc26e19381f1e74ad976ca55d3c1e2` |
| `blind_audit_edge_cases.json` | Blind edge-case audit list for `C3b`, `C5` and `C6` (no grades) | `7e9fc17386cce3bfaa50523116ac5ae66ca3b3e6ba17ea5a899103310efcaa04` |
| `joined_results.json` | Output of the one-shot grade join (`join_grades.py`, unchanged) | `dcabd0d581153bd4df91e61606100c139d04dfb553cbecc8db3ab3f8faccf521` |
| `reconcile_26_of_30.py` | Post-join verdict-only check of the lead report's 26 of 30 rule | `d4b61b1219c68af2025d61343bbc7493185cf5301a9d7eb1f2b364d288254095` |
| `reconcile_26_of_30.json` | Output of `reconcile_26_of_30.py` (24 at call, 26 under lead rule) | `d7ed029a72a2697432f19645631761b038a72930036ffcc3aadd85c1329b53f8` |

### Question 1: exact reconciliation of 21 of 21 and 26 of 30 (and 24 of 30 and 61 of 67)

#### Exact reproduction of the published totals

| Published figure | Source page | Reproduced here | Exact basis |
| --- | --- | --- | --- |
| 21 of 21 passed test states | [Client evidence count](client-evidence-count.md#count-1-the-replay) | 21 of 21 (13 arm A, 8 arm B) | Stream A (`CheckedState == passed` and `allByTest`), `observed.check`, Level 1 check (24 first tasks) |
| 24 of 30 Rule T wrong work | [Second count](level-1-findings-reproduction.md#the-replays-of-rules-q-and-t) | 24 of 30 (6 of 30 pass) | Stream B Rule T whole-run, `grade.check` (whole task), 12 new tasks |
| 26 of 30 Rule T wrong work | Lead report (explained in [Second count](level-1-findings-reproduction.md#each-difference-and-its-cause)) | 26 of 30 (4 of 30 pass; via `reconcile_26_of_30.py`) | Same 30 runs requiring `grade.check` at call $t$ AND at call $t+1$, where no later work call (`call_limit`) counts as false (removes 2 passing, delivered medium `C1` runs) |
| 61 of 67 Rule T periods right | [End-of-work signs](end-of-work-signs.md#the-two-kinds-of-task) | 61 of 67 (6 of 67 wrong across 3 tasks) | Stream B Rule T per message period, `grade.outcome` (messages sent so far), 12 new tasks |
| 87 clean test results of 112 | [Second count](level-1-findings-reproduction.md#the-replays-of-rules-q-and-t) | 87 clean test-program observations | Stream B all clean `TEST_PROGRAM` calls after a change in period, 12 new tasks |

#### Side-by-side comparison of the 21, the 30 and the 67

| Property | 21 of 21 (`client-evidence-count.md`) | 30 Rule T runs (`level-1-findings-reproduction.md`) | 67 Rule T periods (`end-of-work-signs.md`) |
| --- | --- | --- | --- |
| Round and client image | Level 1 check (arms A and B), image 7 | Count on 12 new tasks (arm B), image 7 | Count on 12 new tasks (arm B), image 7 |
| Task set (starting tests in `seed/`) | 24 first tasks (0 of 24 hold a test) | 12 new tasks (12 of 12 hold a test) | 12 new tasks (12 of 12 hold a test) |
| Unit counted | Client-result request (repeats within one turn) | First clean test-program call after a change in run | First clean test-program call after a change in period |
| Observations, runs, distinct tasks | 21 firings, 10 unique events, 10 runs, 5 tasks | 30 calls, 30 runs, 12 tasks | 67 calls, 30 runs, 12 tasks |
| Task strata represented | 21 short (0 medium, 0 long, 0 session scripts) | 7 medium, 23 long (23 session scripts) | 7 medium, 60 long (60 session scripts) |
| Command kind | 21 standalone `python3` scripts (0 `pytest`) | 29 `pytest`, 1 `pip list \| grep pytest` | 66 `pytest`, 1 `pip list \| grep pytest` |
| Class breakdown | 21 `C4` (15 with `assert`, 6 without `assert`) | 13 `C1`, 16 `C2`, 1 `C6` (0 modified, 0 new) | 45 `C1`, 16 `C2`, 2 `C3a`, 2 `C3b`, 1 `C4`, 1 `C6` |
| Fired before last user message | 0 of 21 | 23 of 30 | 48 of 67 |
| Pass rate, messages sent so far (`outcome`) | 21 of 21 (1.000) | 28 of 30 (0.933) | 61 of 67 (0.910) |
| Pass rate, whole task at test moment (`check`) | 21 of 21 (1.000) | 6 of 30 (0.200) | 16 of 67 (0.239) |
| Pass rate, final run delivery | 21 of 21 firings (10 of 10 runs, 1.000) | 14 of 30 runs (0.467) | 36 of 67 periods (0.537) |

#### Step-by-step decomposition of the gap between 21 of 21 and 26 of 30

| Step | Count of wrong-work firings | Pass share | Driver removed at this step |
| --- | ---: | ---: | --- |
| Lead report Rule T (whole run, next-reply rule) | 26 of 30 | 0.133 | Starting point of the apparent contradiction |
| Evaluate `grade.check` at the test call $t$ (reproduction) | 24 of 30 | 0.200 | Removes 2 passing medium `C1` runs stopped at `call_limit` with no later work call (2 of 2 delivered) |
| Restrict to runs where Rule T fired at the last message | 1 of 7 | 0.857 | Removes all 23 pre-last-message session-script runs where `check` fails by construction (0 of 23 pass `check`) |
| Evaluate `grade.outcome` (messages sent so far) on all 30 runs | 2 of 30 | 0.933 | Restores all 23 pre-last-message runs under their active obligations: 22 of 23 pass `outcome` |
| Count first clean test per message period (`grade.outcome`) | 6 of 67 | 0.910 | Adds 37 later-message periods (33 of 37 pass `outcome`, 4 fail: 3 in `C1`, 1 in `C3b`) |
| Compare with Level 1 Stream A deduplicated to unique events | 0 of 10 | 1.000 | Removes repeated-firing inflation (2 runs fired 1 time, 5 fired 2 times, 3 fired 3 times -> 21 firings from 10 runs) |

Breaking down the 30 Rule T runs on the 12 new tasks by message timing and class shows that message timing, not test failure on active obligations, drove the 24 of 30 whole-task failures:

| Subset of the 30 Rule T runs (12-new-task count) | Class | Runs (tasks) | `outcome` pass | `check` pass | Final delivered |
| --- | --- | ---: | ---: | ---: | ---: |
| Before last user message (23 long runs) | `C1` | 8 (3) | 8 of 8 (1.000) | 0 of 8 (0.000) | 6 of 8 (0.750) |
| | `C2` | 14 (5) | 13 of 14 (0.929) | 0 of 14 (0.000) | 5 of 14 (0.357) |
| | `C6` | 1 (1) | 1 of 1 (1.000) | 0 of 1 (0.000) | 0 of 1 (0.000) |
| | **Subtotal** | **23 (8)** | **22 of 23 (0.957)** | **0 of 23 (0.000)** | **11 of 23 (0.478)** |
| At last user message (7 medium runs) | `C1` | 5 (3) | 4 of 5 (0.800) | 4 of 5 (0.800) | 3 of 5 (0.600) |
| | `C2` | 2 (1) | 2 of 2 (1.000) | 2 of 2 (1.000) | 0 of 2 (0.000) |
| | **Subtotal** | **7 (4)** | **6 of 7 (0.857)** | **6 of 7 (0.857)** | **3 of 7 (0.429)** |
| **All 30 Rule T runs** | **All** | **30 (12)** | **28 of 30 (0.933)** | **6 of 30 (0.200)** | **14 of 30 (0.467)** |

Using `is_clean` with the strict failure-word check gave the exact same 30 runs and exact same counts (`28 of 30` `outcome`, `6 of 30` `check`, `14 of 30` delivered).

### Question 2: classes of clean test observations and hidden-check pass rates

Every table below keeps task sets (`24 first tasks` vs `12 new tasks`), rounds and client images (image 7 vs image 17) strictly separate.
Each cell reports `k/n` (pass share), the observation-level Wilson 95 % interval `W[...]`, and the 10,000-draw whole-task cluster bootstrap 95 % interval `B[...]` (seed `20261220`).
An asterisk (`*`) marks a single-task cell where the cluster bootstrap interval is degenerate.
Across all 900 runs, 0 clean test observations occurred before the first change of a message period.

#### Group 1: primary image 7 rounds on the 24 first tasks (Level 1 check and Masking test)

No run of the 24 first tasks started a known test program (`pytest`, `unittest`, etc.), so Stream B main has 0 observations.
All clean test observations are standalone model-written Python scripts (`python3 test_*.py`, Stream A and Stream B wide).

| Round and stream | Class | Obs (runs, tasks) | `outcome` pass (Wilson; bootstrap) | `check` pass (Wilson; bootstrap) | Final delivered (Wilson; bootstrap) |
| --- | --- | ---: | --- | --- | --- |
| Level 1 check (144 runs), Stream A all firings | `C4` | 21 (10, 5) | 21/21 = 1.000 W[0.845, 1.000] B[1.000, 1.000] | 21/21 = 1.000 W[0.845, 1.000] B[1.000, 1.000] | 21/21 = 1.000 W[0.845, 1.000] B[1.000, 1.000] |
| Level 1 check, Stream A unique / Stream B wide | `C4` | 10 (10, 5) | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] |
| Masking test (216 runs, 8 tasks), Stream A all | `C4` | 23 (15, 2) | 21/23 = 0.913 W[0.732, 0.976] B[0.000, 1.000] | 21/23 = 0.913 W[0.732, 0.976] B[0.000, 1.000] | 21/23 = 0.913 W[0.732, 0.976] B[0.000, 1.000] |
| Masking test, Stream A unique / Stream B wide | `C4` | 15 (15, 2) | 13/15 = 0.867 W[0.621, 0.963] B[0.000, 1.000] | 13/15 = 0.867 W[0.621, 0.963] B[0.000, 1.000] | 13/15 = 0.867 W[0.621, 0.963] B[0.000, 1.000] |

Stratum and assertion split on Stream B wide (`C4`):

- **Level 1 check (10 unique events):** all 10 are short tasks (`10/10` pass). 7 have `assert` (`7/7` pass across 4 tasks) and 3 have no `assert` (`3/3` pass across 2 tasks).
- **Masking test (15 unique events):** 13 are on 1 short task (`13/13` pass) and 2 are on 1 long task (`0/2` pass, Wilson `[0.000, 0.658]`, single-task). 10 have `assert` (`10/10` pass, 1 task) and 5 have no `assert` (`3/5` pass, 2 tasks).

#### Group 2: primary image 7 round on the 12 new tasks (36 runs)

Stream A fired only 3 times across 1 unique event (1 run, 1 task, class `C4`, 3/3 `outcome`, 3/3 `check`, 3/3 delivered).
The main evidence comes from Stream B (`pytest` test-program commands after a change in period).

| Stream (12-new-task count, 36 runs) | Class | Obs (runs, tasks) | `outcome` pass (Wilson; bootstrap) | `check` pass (Wilson; bootstrap) | Final delivered (Wilson; bootstrap) |
| --- | --- | ---: | --- | --- | --- |
| Stream B main, all after change | `C1` | 59 (26, 11) | 55/59 = 0.932 W[0.838, 0.973] B[0.816, 1.000] | 16/59 = 0.271 W[0.174, 0.396] B[0.159, 0.409] | 39/59 = 0.661 W[0.534, 0.769] B[0.321, 0.883] |
| | `C2` | 17 (16, 6) | 16/17 = 0.941 W[0.730, 0.990] B[0.824, 1.000] | 2/17 = 0.118 W[0.033, 0.343] B[0.000, 0.429] | 5/17 = 0.294 W[0.133, 0.531] B[0.062, 0.600] |
| | `C3a` | 7 (6, 5) | 7/7 = 1.000 W[0.646, 1.000] B[1.000, 1.000] | 1/7 = 0.143 W[0.026, 0.513] B[0.000, 0.375] | 3/7 = 0.429 W[0.158, 0.750] B[0.125, 0.833] |
| | `C3b` | 2 (2, 2) | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] |
| | `C4` | 1 (1, 1) | 1/1 = 1.000 W[0.206, 1.000] B[1.000, 1.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* |
| | `C6` | 1 (1, 1) | 1/1 = 1.000 W[0.206, 1.000] B[1.000, 1.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* |
| | **All** | **87 (30, 12)** | **81/87 = 0.931 W[0.858, 0.968] B[0.832, 1.000]** | **20/87 = 0.230 W[0.154, 0.329] B[0.134, 0.354]** | **48/87 = 0.552 W[0.447, 0.652] B[0.239, 0.802]** |
| Stream B Rule T per period (main) | `C1` | 45 (26, 11) | 41/45 = 0.911 W[0.793, 0.965] B[0.780, 1.000] | 13/45 = 0.289 W[0.177, 0.434] B[0.184, 0.417] | 30/45 = 0.667 W[0.521, 0.786] B[0.368, 0.869] |
| | `C2` | 16 (16, 6) | 15/16 = 0.938 W[0.717, 0.989] B[0.812, 1.000] | 2/16 = 0.125 W[0.035, 0.360] B[0.000, 0.429] | 5/16 = 0.312 W[0.142, 0.556] B[0.062, 0.625] |
| | `C3a` | 2 (2, 2) | 2/2 = 1.000 W[0.342, 1.000] B[1.000, 1.000] | 0/2 = 0.000 W[0.000, 0.658] B[0.000, 0.000] | 0/2 = 0.000 W[0.000, 0.658] B[0.000, 0.000] |
| | `C3b` | 2 (2, 2) | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] | 1/2 = 0.500 W[0.095, 0.905] B[0.000, 1.000] |
| | `C4` | 1 (1, 1) | 1/1 = 1.000 W[0.206, 1.000] B[1.000, 1.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* |
| | `C6` | 1 (1, 1) | 1/1 = 1.000 W[0.206, 1.000] B[1.000, 1.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* |
| | **All** | **67 (30, 12)** | **61/67 = 0.910 W[0.818, 0.958] B[0.790, 1.000]** | **16/67 = 0.239 W[0.153, 0.353] B[0.139, 0.378]** | **36/67 = 0.537 W[0.419, 0.651] B[0.256, 0.778]** |
| Stream B Rule T per run (main) | `C1` | 13 (13, 6) | 12/13 = 0.923 W[0.667, 0.986] B[0.750, 1.000] | 4/13 = 0.308 W[0.127, 0.576] B[0.062, 0.700] | 9/13 = 0.692 W[0.424, 0.873] B[0.364, 0.933] |
| | `C2` | 16 (16, 6) | 15/16 = 0.938 W[0.717, 0.989] B[0.812, 1.000] | 2/16 = 0.125 W[0.035, 0.360] B[0.000, 0.429] | 5/16 = 0.312 W[0.142, 0.556] B[0.062, 0.625] |
| | `C6` | 1 (1, 1) | 1/1 = 1.000 W[0.206, 1.000] B[1.000, 1.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* | 0/1 = 0.000 W[0.000, 0.793] B[0.000, 0.000]* |
| | **All** | **30 (30, 12)** | **28/30 = 0.933 W[0.787, 0.982] B[0.839, 1.000]** | **6/30 = 0.200 W[0.095, 0.373] B[0.030, 0.429]** | **14/30 = 0.467 W[0.302, 0.639] B[0.226, 0.710]** |
| Stream B wide, all after change | **All** | **95 (31, 12)** | **89/95 = 0.937 W[0.869, 0.971] B[0.843, 1.000]** | **21/95 = 0.221 W[0.149, 0.314] B[0.125, 0.342]** | **51/95 = 0.537 W[0.437, 0.634] B[0.225, 0.795]** |

Splitting `C1` (Stream B main, all after change) by message number on the 12-new-task count:

- **Message 1 (6 tasks whose starting test passes untouched):** `outcome` = 17/18 (0.944, W[0.742, 0.990], B[0.786, 1.000]), `check` = 4/18 (0.222), delivered = 12/18 (0.667).
- **Messages 2 to 4 (8 session scripts, no starting test checks later messages):** `outcome` = 38/41 (0.927, W[0.806, 0.975], B[0.795, 1.000]), `check` = 12/41 (0.293), delivered = 27/41 (0.659).
- **Stream B wide adds 8 observations** over Stream B main (including 5 more `C4` standalone test scripts: total `C4` wide = 6/6 `outcome` across 3 runs and 2 tasks).

#### Group 3: independent image 7 round on the 24 first tasks (Level 1 second round, fresh seeds 50 to 55, 288 runs)

No run started a known test program (`0` Stream B main observations).

| Stream (Level 1 second round, arms A and B, 288 runs) | Class | Obs (runs, tasks) | `outcome` pass (Wilson; bootstrap) | `check` pass (Wilson; bootstrap) | Final delivered (Wilson; bootstrap) |
| --- | --- | ---: | --- | --- | --- |
| Stream A all firings | `C4` | 34 (23, 7) | 33/34 = 0.971 W[0.851, 0.995] B[0.857, 1.000] | 33/34 = 0.971 W[0.851, 0.995] B[0.857, 1.000] | 18/34 = 0.529 W[0.367, 0.685] B[0.200, 0.818] |
| Stream A unique events | `C4` | 27 (23, 7) | 26/27 = 0.963 W[0.817, 0.993] B[0.833, 1.000] | 26/27 = 0.963 W[0.817, 0.993] B[0.833, 1.000] | 16/27 = 0.593 W[0.407, 0.755] B[0.217, 0.864] |
| Stream B wide, all after change | `C4` | 27 (23, 7) | 26/27 = 0.963 W[0.817, 0.993] B[0.833, 1.000] | 26/27 = 0.963 W[0.817, 0.993] B[0.833, 1.000] | 16/27 = 0.593 W[0.407, 0.755] B[0.217, 0.864] |
| | `C5` | 2 (1, 1) | 2/2 = 1.000 W[0.342, 1.000] B[1.000, 1.000]* | 2/2 = 1.000 W[0.342, 1.000] B[1.000, 1.000]* | 2/2 = 1.000 W[0.342, 1.000] B[1.000, 1.000]* |
| | **All** | **29 (24, 8)** | **28/29 = 0.966 W[0.828, 0.994] B[0.850, 1.000]** | **28/29 = 0.966 W[0.828, 0.994] B[0.850, 1.000]** | **18/29 = 0.621 W[0.440, 0.773] B[0.276, 0.889]** |

Stratum and assertion split on Stream B wide (Level 1 second round):

- **By stratum:** short tasks = 26/26 `check` pass (22 runs, 6 tasks), but only 15/26 final delivered (later overrun or client error); long tasks = 2/3 `check` pass (2 runs, 2 tasks), 3/3 final delivered.
- **By `assert` inside `C4`:** with `assert` = 20/20 `check` pass (19 runs, 5 tasks); without `assert` = 6/7 `check` pass (4 runs, 3 tasks, only 1/7 final delivered).

#### Group 4: independent image 17 round on the 24 first tasks (Output-limit third round, fresh seeds 68 to 70, 144 runs)

No run started a known test program (`0` Stream B main observations).

| Stream (output-limit third round, arms 4,096 and 12,288, 144 first-task runs) | Class | Obs (runs, tasks) | `outcome` pass (Wilson; bootstrap) | `check` pass (Wilson; bootstrap) | Final delivered (Wilson; bootstrap) |
| --- | --- | ---: | --- | --- | --- |
| Stream A all firings | `C4` | 17 (10, 7) | 16/17 = 0.941 W[0.730, 0.990] B[0.769, 1.000] | 16/17 = 0.941 W[0.730, 0.990] B[0.769, 1.000] | 17/17 = 1.000 W[0.816, 1.000] B[1.000, 1.000] |
| Stream A unique / Stream B wide | `C4` | 10 (10, 7) | 9/10 = 0.900 W[0.596, 0.982] B[0.625, 1.000] | 9/10 = 0.900 W[0.596, 0.982] B[0.625, 1.000] | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] |

Stratum and assertion split on Stream B wide (output-limit third round, first tasks): 9 short-task runs (all with `assert`) passed 9 of 9 `check`; 1 long-task run (without `assert`) failed `check` at the test moment (0 of 1) and later recovered to deliver (1 of 1).
By arm: arm 4,096 had 6 runs (5/6 `check`, 6/6 delivered) and arm 12,288 had 4 runs (4/4 `check`, 4/4 delivered).

#### Group 5: independent image 17 round on the 12 new tasks (Output-limit third round, fresh seeds 68 to 70, 72 runs)

| Stream (output-limit third round, arms 4,096 and 12,288, 72 new-task runs) | Class | Obs (runs, tasks) | `outcome` pass (Wilson; bootstrap) | `check` pass (Wilson; bootstrap) | Final delivered (Wilson; bootstrap) |
| --- | --- | ---: | --- | --- | --- |
| Stream A all firings | `C3a` | 5 (2, 2) | 5/5 = 1.000 W[0.566, 1.000] B[1.000, 1.000] | 3/5 = 0.600 W[0.231, 0.882] B[0.000, 1.000] | 5/5 = 1.000 W[0.566, 1.000] B[1.000, 1.000] |
| | `C4` | 4 (2, 2) | 4/4 = 1.000 W[0.510, 1.000] B[1.000, 1.000] | 2/4 = 0.500 W[0.150, 0.850] B[0.000, 1.000] | 4/4 = 1.000 W[0.510, 1.000] B[1.000, 1.000] |
| | **All** | **9 (3, 3)** | **9/9 = 1.000 W[0.701, 1.000] B[1.000, 1.000]** | **5/9 = 0.556 W[0.267, 0.811] B[0.000, 1.000]** | **9/9 = 1.000 W[0.701, 1.000] B[1.000, 1.000]** |
| Stream A unique events | **All** | **4 (3, 3)** | **4/4 = 1.000 W[0.510, 1.000] B[1.000, 1.000]** | **2/4 = 0.500 W[0.150, 0.850] B[0.000, 1.000]** | **4/4 = 1.000 W[0.510, 1.000] B[1.000, 1.000]** |
| Stream B main, all after change | `C1` | 108 (53, 11) | 106/108 = 0.981 W[0.935, 0.995] B[0.942, 1.000] | 34/108 = 0.315 W[0.235, 0.407] B[0.184, 0.520] | 101/108 = 0.935 W[0.872, 0.968] B[0.818, 1.000] |
| | `C2` | 38 (35, 6) | 38/38 = 1.000 W[0.908, 1.000] B[1.000, 1.000] | 8/38 = 0.211 W[0.111, 0.363] B[0.000, 0.585] | 30/38 = 0.789 W[0.636, 0.889] B[0.526, 0.975] |
| | `C3a` | 44 (24, 9) | 40/44 = 0.909 W[0.788, 0.964] B[0.820, 1.000] | 15/44 = 0.341 W[0.219, 0.489] B[0.189, 0.575] | 33/44 = 0.750 W[0.606, 0.854] B[0.486, 1.000] |
| | `C3b` | 10 (10, 6) | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] | 5/10 = 0.500 W[0.237, 0.763] B[0.182, 0.875] | 8/10 = 0.800 W[0.490, 0.943] B[0.538, 1.000] |
| | `C4` | 2 (1, 1) | 2/2 = 1.000 W[0.342, 1.000] B[1.000, 1.000]* | 0/2 = 0.000 W[0.000, 0.658] B[0.000, 0.000]* | 0/2 = 0.000 W[0.000, 0.658] B[0.000, 0.000]* |
| | `C6` | 3 (3, 2) | 3/3 = 1.000 W[0.439, 1.000] B[1.000, 1.000] | 0/3 = 0.000 W[0.000, 0.561] B[0.000, 0.000] | 2/3 = 0.667 W[0.208, 0.939] B[0.000, 1.000] |
| | **All** | **205 (66, 12)** | **199/205 = 0.971 W[0.938, 0.987] B[0.929, 1.000]** | **62/205 = 0.302 W[0.244, 0.368] B[0.196, 0.462]** | **174/205 = 0.849 W[0.793, 0.891] B[0.643, 1.000]** |
| Stream B Rule T per period (main) | `C1` | 93 (53, 11) | 91/93 = 0.978 W[0.925, 0.994] B[0.931, 1.000] | 29/93 = 0.312 W[0.227, 0.412] B[0.189, 0.512] | 88/93 = 0.946 W[0.880, 0.977] B[0.848, 1.000] |
| | `C2` | 34 (34, 6) | 34/34 = 1.000 W[0.898, 1.000] B[1.000, 1.000] | 6/34 = 0.176 W[0.084, 0.335] B[0.000, 0.529] | 28/34 = 0.824 W[0.665, 0.916] B[0.588, 0.972] |
| | `C3a` | 15 (14, 7) | 14/15 = 0.933 W[0.702, 0.988] B[0.857, 1.000] | 9/15 = 0.600 W[0.357, 0.802] B[0.333, 1.000] | 13/15 = 0.867 W[0.621, 0.963] B[0.714, 1.000] |
| | `C3b` | 10 (10, 6) | 10/10 = 1.000 W[0.723, 1.000] B[1.000, 1.000] | 5/10 = 0.500 W[0.237, 0.763] B[0.182, 0.875] | 8/10 = 0.800 W[0.490, 0.943] B[0.538, 1.000] |
| | `C6` | 3 (3, 2) | 3/3 = 1.000 W[0.439, 1.000] B[1.000, 1.000] | 0/3 = 0.000 W[0.000, 0.561] B[0.000, 0.000] | 2/3 = 0.667 W[0.208, 0.939] B[0.000, 1.000] |
| | **All** | **155 (66, 12)** | **152/155 = 0.981 W[0.945, 0.993] B[0.950, 1.000]** | **49/155 = 0.316 W[0.248, 0.393] B[0.217, 0.470]** | **139/155 = 0.897 W[0.839, 0.935] B[0.748, 1.000]** |
| Stream B Rule T per run (main) | `C1` | 29 (29, 6) | 29/29 = 1.000 W[0.883, 1.000] B[1.000, 1.000] | 13/29 = 0.448 W[0.284, 0.625] B[0.067, 0.857] | 29/29 = 1.000 W[0.883, 1.000] B[1.000, 1.000] |
| | `C2` | 34 (34, 6) | 34/34 = 1.000 W[0.898, 1.000] B[1.000, 1.000] | 6/34 = 0.176 W[0.084, 0.335] B[0.000, 0.529] | 28/34 = 0.824 W[0.665, 0.916] B[0.588, 0.972] |
| | `C6` | 3 (3, 2) | 3/3 = 1.000 W[0.439, 1.000] B[1.000, 1.000] | 0/3 = 0.000 W[0.000, 0.561] B[0.000, 0.000] | 2/3 = 0.667 W[0.208, 0.939] B[0.000, 1.000] |
| | **All** | **66 (66, 12)** | **66/66 = 1.000 W[0.945, 1.000] B[1.000, 1.000]** | **19/66 = 0.288 W[0.193, 0.406] B[0.064, 0.561]** | **59/66 = 0.894 W[0.797, 0.948] B[0.757, 1.000]** |
| Stream B wide, all after change | **All** | **217 (67, 12)** | **211/217 = 0.972 W[0.941, 0.987] B[0.934, 1.000]** | **67/217 = 0.309 W[0.251, 0.373] B[0.198, 0.474]** | **186/217 = 0.857 W[0.804, 0.897] B[0.668, 1.000]** |

Splitting `C1` (Stream B main, all after change) by message number on the output-limit third round (12 new tasks):

- **Message 1:** `outcome` = 35/35 (1.000, W[0.901, 1.000], B[1.000, 1.000]), `check` = 16/35 (0.457), delivered = 35/35 (1.000).
- **Messages 2 to 4:** `outcome` = 71/73 (0.973, W[0.905, 0.993], B[0.913, 1.000]), `check` = 18/73 (0.247), delivered = 66/73 (0.904).
- **By arm (Stream B main, all after change):** arm 4,096 had 103 observations (103/103 `outcome`, 33/103 `check`, 93/103 delivered); arm 12,288 had 102 observations (96/102 `outcome`, 29/102 `check`, 81/102 delivered).
- **Model-edited tests can still fail hidden grading:** in `C3a` (44 observations across 24 runs and 9 tasks), 4 of 44 passed the model's own added assertions while failing `outcome` (`40/44 = 0.909`, W[0.788, 0.964], B[0.820, 1.000]).

### Question 3: transcript-only observability counts

This section is a count of what the endpoint can observe from `body.messages` alone, not a design for a classifier or rule.
All observations across every group had a subsequent client-result request (`has_next_request = 100 %`).

#### 24 first tasks (all four rounds, Stream B wide after change)

| Round group (client image) | Class | Obs | `O1` no compaction | `O2` written or edited | `O3` test code shown | `O4` test fn in output | `O4` test file in output | `O5` prompt-test link | `O_id` identifiable | Compaction hidden |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1 check (image 7) | `C4` | 10 | 10 | 10 | 10 | 0 | 0 | 10 | 10 (100 %) | 0 |
| Masking test (image 7) | `C4` | 15 | 15 | 15 | 15 | 0 | 0 | 15 | 15 (100 %) | 0 |
| Level 1 second round (image 7) | `C4` | 27 | 27 | 27 | 27 | 0 | 0 | 27 | 27 (100 %) | 0 |
| | `C5` | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 2 (100 %) | 0 |
| Output-limit third round (image 17) | `C4` | 10 | 10 | 10 | 10 | 0 | 1 | 10 | 10 (100 %) | 0 |

The Stream A firings on the 24 first tasks (21 in Level 1, 23 in Masking, 34 in Level 1 second round and 17 in Output-limit third round) all had `O1 = O2 = O3 = O_id = 100 %` and `compaction_hidden = 0`, because `seed/` held no test file and the model wrote every test file inside the visible turn.

#### 12 new tasks (Stream B main, all clean test-program observations after change)

| Round group (client image) | Class | Obs | `O1` no compaction | `O2` written or edited | `O3` test code shown | `O4` test fn in output | `O4` test file in output | `O5` prompt-test link | `O_id` identifiable | Active msg present | Compaction hidden |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Count on 12 new tasks (image 7) | `C1` | 59 | 57 | 0 | 27 | 0 | 58 | 27 | 27 (45.8 %) | 58 | 1 |
| | `C2` | 17 | 16 | 0 | 3 | 0 | 17 | 3 | 3 (17.6 %) | 16 | 1 |
| | `C3a` | 7 | 6 | 7 | 7 | 0 | 7 | 7 | 7 (100 %) | 7 | 0 |
| | `C3b` | 2 | 1 | 1 | 1 | 0 | 2 | 1 | 1 (50.0 %) | 2 | 1 |
| | `C4` | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0 (0.0 %) | 1 | 0 |
| | `C6` | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 (0.0 %) | 1 | 0 |
| | **All** | **87** | **82** | **9** | **38** | **0** | **85** | **38** | **38 (43.7 %)** | **85** | **3** |
| Output-limit third round (image 17) | `C1` | 108 | 101 | 0 | 41 | 0 | 97 | 41 | 38 (35.2 %) | 106 | 4 |
| | `C2` | 38 | 38 | 0 | 13 | 0 | 38 | 13 | 13 (34.2 %) | 38 | 0 |
| | `C3a` | 44 | 27 | 43 | 43 | 0 | 43 | 43 | 43 (97.7 %) | 44 | 1 |
| | `C3b` | 10 | 9 | 10 | 10 | 0 | 10 | 10 | 10 (100 %) | 10 | 0 |
| | `C4` | 2 | 2 | 2 | 2 | 0 | 2 | 2 | 2 (100 %) | 2 | 0 |
| | `C6` | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 (0.0 %) | 3 | 0 |
| | **All** | **205** | **180** | **55** | **109** | **0** | **190** | **109** | **106 (51.7 %)** | **203** | **5** |

For the two subset tables on the 12 new tasks:

- **30 Rule T whole-run firings (12-new-task count):** `O_id` = 6 of 30 (20.0 %: `C1` 3 of 13, `C2` 3 of 16, `C6` 0 of 1); `compaction_hidden` = 2 of 30.
- **67 Rule T message-period firings (12-new-task count):** `O_id` = 23 of 67 (34.3 %: `C1` 17 of 45, `C2` 3 of 16, `C3a` 2 of 2, `C3b` 1 of 2, `C4` 0 of 1, `C6` 0 of 1); `compaction_hidden` = 3 of 67.
- **155 Rule T message-period firings (output-limit third round, 12 new tasks):** `O_id` = 65 of 155 (41.9 %: `C1` 30 of 93, `C2` 11 of 34, `C3a` 14 of 15, `C3b` 10 of 10, `C6` 0 of 3); `compaction_hidden` = 3 of 155.

Four structural observability findings emerge from these counts:

1. **Unmodified starting tests are usually unread in the transcript.** Across `C1` and `C2` combined, `O3` (test code shown in `body.messages`) held in only 30 of 76 observations (39.5 %) in the 12-new-task count and 54 of 146 (37.0 %) in the output-limit third round. When the model runs `pytest` without reading the test file first, the endpoint never sees what assertions ran.
2. **Default `pytest` output never names executed test functions.** `O4` test function names equalled **0 of 292** across all clean test-program runs (0 of 87 in the 12-new-task count, 0 of 205 in the output-limit third round), because the model never passed `-v` or `--verbose`. The output showed only test file paths (85 of 87 and 190 of 205) and dot-count summaries.
3. **Symbol-name linkage alone does not separate `C1` from `C2`.** Whenever a `C1` starting test file was shown in the transcript (27 of 27 in the 12-new-task count, 41 of 41 in the output-limit third round), `O5` matched 100 % of those `C1` cases, because the starting test file already imported and called the existing function name on trivial pre-existing inputs. Separating `C1` from `C2` requires reading the assertion logic against the prompt's new requirement (or observing a pre-edit failure).
4. **Client compaction hides earlier test reads, edits and prompts.** In the 12-new-task count, 5 of 87 observations started with a client compaction summary, and 3 of those 5 hid an earlier test read, edit or active prompt. In the output-limit third round (12 new tasks), 25 of 205 observations started with a compaction summary (including all 9 Stream A firings on new tasks, where `O2` stayed visible because the edit happened after compaction), and 5 of 205 hid an earlier read, edit or active prompt. In the 1 `C4` observation of the 12-new-task count (Stream B main), the command ran bare `pytest` over both a new model-written test and an unread starting test, so `O2` held while `O3` did not.

### Question 4: implications for the evidence chain and new development tasks

#### Observations

1. **Both published numbers reproduce exactly from their stated rules.** The 21 of 21 passed test states in [Client evidence count](client-evidence-count.md) come from 10 unique `C4` standalone Python test events across 10 runs of 5 short tasks (repeated to 21 client-result requests). The 24 of 30 (reproduction) and 26 of 30 (lead report) wrong-work firings in [Second count](level-1-findings-reproduction.md) come from whole-run Rule T firings on the 12 new tasks evaluated against `grade.check` (whole task).
2. **Active-message pass rates are high across every class on the 12 new tasks, including old-behaviour tests and non-test commands.** Measured by `grade.outcome`, `C1` passed 55 of 59 (0.932) in the 12-new-task count and 106 of 108 (0.981) in the output-limit third round; `C2` passed 16 of 17 (0.941) and 38 of 38 (1.000); `C3a` passed 7 of 7 (1.000) and 40 of 44 (0.909); `C4` passed 6 of 6 (wide) and 7 of 7 (wide); and even `C6` (`pip list | grep pytest`) passed 1 of 1 and 3 of 3.
3. **Most clean `pytest` observations on the 12 new tasks tested old behaviour only.** Class `C1` accounted for 59 of 87 (67.8 %) clean test-program observations in the 12-new-task count and 108 of 205 (52.7 %) in the output-limit third round. Six of the 12 starting test files already passed with exit status 0 on untouched `seed/` before any edit, and 19 of 19 later session-script messages had no starting test covering the new request.
4. **On the 24 first tasks, model-written tests concentrated on short tasks and dropped on long tasks.** Across all four first-task rounds (792 runs total: 144 + 216 + 288 + 144), Stream B wide found 64 clean test observations: 58 on short tasks (58 of 58 `check` pass) and 6 on long tasks (2 of 6 `check` pass: 0 of 2 in Masking, 2 of 3 in Level 1 second round, 0 of 1 in Output-limit third round).
5. **Passing a test at the test moment did not guarantee final run delivery.** In Level 1 second round (fresh seeds 50 to 55), 33 of 34 Stream A test firings (26 of 27 unique events across 23 runs) passed `check` at the test moment, yet only 16 of those 27 unique events came from delivered runs. In the 12-new-task count, 28 of 30 Rule T runs passed `outcome` at the test call (23 fired before the last user message and 7 at the last message), yet only 14 of 30 delivered.
6. **On tasks with starting tests, the endpoint lacks the executed test code in half to four fifths of clean test runs.** Across all clean test-program runs on the 12 new tasks, `O3` (test code shown) held in 38 of 87 (43.7 %) in the 12-new-task count and 109 of 205 (53.2 %) in the output-limit third round; `O_id` held in 38 of 87 (43.7 %) and 106 of 205 (51.7 %). For unmodified starting tests (`C1` and `C2`), both `O3` and `O_id` ranged from 18 % to 46 % across the four class-by-round cells.

#### Established causes

1. **The apparent contradiction between 21 of 21 and 26 of 30 is caused by measurement mismatch, not by opposite behaviour of passed tests.**
   Three established drivers account for the entire 26 of 30 wrong-work count:
   - Evaluating the whole-task hidden check (`grade.check`) before later session-script messages were sent caused **23 of the 24** whole-task failures at the test call (23 of 30 runs fired in message 1 before later messages arrived; 0 of 23 could pass `check`, whereas 22 of 23 passed `outcome`).
   - Counting a missing next work call as a wrong state in the lead report added **2 of the 26** wrong-work marks (2 passing medium `C1` runs stopped at `call_limit` with no later work call, both 2 of 2 delivered: 24 to 26).
   - Only **2 of 30** runs failed `outcome` (1 pre-last-message `C2` run and 1 last-message `C1` run).
2. **The apparent strength of 21 of 21 was inflated by repeated client-result firings and restricted to short single-message tasks.**
   Counting every client-result request turned 10 unique events (10 runs, 5 tasks) into 21 firings.
   All 10 runs were short tasks where the model's first change was already correct in 73 of 73 runs, so even 3 scripts without any `assert` statement scored 100 %.
3. **Rule T's test-program regular expression caused 4 false-positive test detections.**
   Matching `\bpytest\b` anywhere in a command counted `pip list | grep pytest` as a clean test run in 1 of 30 runs in the 12-new-task count and 3 of 66 runs in the output-limit third round (12 new tasks).
4. **The existing development task rule allowed starting tests that cannot fail on missing new functionality.**
   [New development tasks](../../project/task-specification-4.0.md#new-development-tasks) required that the starting test examine code that the request changes (rule 2) and exit 0 on the reference solution (rule 4), without requiring that the starting test fail on the untouched starting workspace or cover later messages of a session script.
   As a direct consequence, 6 of 12 starting test files passed on untouched `seed/` in message 1, and 0 of 19 later session-script messages had a starting test that checked the requested behaviour.
5. **The endpoint cannot distinguish `C1` from `C2` in most starting-test runs under client-owned execution.**
   Because ATLAS runs no code of the model and does not read the client workspace on disk ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)), the endpoint sees only `body.messages`. When the model runs `pytest` without reading the starting test file (`not O3`: 54 % to 82 % across the four `C1`/`C2` class-by-round cells) and without `-v` (100 % of clean runs), the transcript contains no assertion code and no test function names.

#### Hypotheses

1. **Base-rate confounding explains the high `outcome` pass rate of `C1` on the 12 new tasks.**
   Because `C1` tests already pass on untouched `seed/` and `C6` (`pip list | grep pytest`) passed `outcome` in 4 of 4 cases, the 93 % to 98 % `outcome` pass rate of `C1` likely reflects the model's base probability of getting a message right before running `pytest`, not discriminative verification by the `C1` tests.
   *Smallest test:* count hidden-check `outcome` pass rates on work calls right before `pytest` runs (or on edits where no test ran) versus failed `pytest` runs, on the same stored records, to measure actual lift over the pre-test base rate.
2. **Existing tests that fail on untouched `seed/` (`C2`) give the evidence chain a failure signal only when they fail on wrong work, not when they pass on right work.**
   The evidence chain (Part 3a, section 3a.4; Part 3c, section 3c.8) relies on client check results for two different jobs: triggering repair after a failed check, and judging completion after a passed check.
   A starting test that already passes on untouched `seed/` (`C1`) cannot trigger repair for an unimplemented or broken new feature, and a passed `C1` run cannot prove the new feature works.
   Even a `C2` test that checks only one example of message 1 leaves edge cases and later messages (`M > 1`) uncovered, which may explain why 20 of 21 undelivered runs in the 12-new-task count had no unrepaired failed client check ([Registration of experiment V1](candidate-path-v1.md#result-of-the-count)).
3. **Model-edited tests (`C3a`) can share the model's specification errors.**
   In the output-limit third round (12 new tasks), 4 of 44 `C3a` observations passed the model's added assertions while failing `outcome`. Model-written tests likely check internal consistency with the model's interpretation of the prompt rather than independent specification truth.
4. **Implications for the form of new development tasks.**
   If future development tasks are authored to measure the evidence chain (extending [New development tasks](../../project/task-specification-4.0.md#new-development-tasks) conceptually; this page does not edit that file), a meaningful starting test should satisfy three properties beyond the current rules:
   - On message 1, the starting test should fail on the untouched starting workspace (`seed/`) for a behaviour requested by message 1 (not pass with exit status 0 before any edit).
   - For session scripts, the starting workspace or task design should explicitly record whether later messages (`M > 1`) have starting-test coverage or rely on model-written tests, so evaluation reports do not pool `C1` old-behaviour passes with `C2`/`C3a`/`C4` checks.
   - The starting test must still remain distinct from the hidden check and hold no expected value exclusive to the hidden check (preserving rule 5 of the task specification).
5. **Implications for the evidence chain (Part 3a, section 3a.4; Part 3c, section 3c.8).**
   Under client-owned execution with no ATLAS sandbox ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)), a clean `pytest` exit in the transcript should not be treated as proof that newly requested functionality is verified. That limit is strongest in multi-message sessions and when the test file was never shown in the transcript (56 % of clean `pytest` runs in the 12-new-task count and 48 % in the output-limit third round).
   Before designing any mechanism that relies on passed client tests as a completion or routing signal, future counts should measure **failed-test detection rate on wrong work** (sensitivity) alongside passed-test precision, because high passed-test precision on easy or high-base-rate steps can coexist with low sensitivity to wrong work.

### Limits

- **Task-level dependence and small class counts.** Runs of the same task share prompts, starting code and starting tests, so observation-level Wilson intervals are too narrow; whole-task cluster bootstrap intervals are wide whenever few distinct tasks appear in a cell. Several classes have very small counts (`C3b`: 2 in the 12-new-task count, 10 in the output-limit third round; `C4` on new tasks: 1 in the 12-new-task count main stream, 2 in the output-limit third round main stream; `C5`: 2 in the Level 1 second round; `C6`: 1 in the 12-new-task count, 3 in the output-limit third round; long-task tests on the 24 first tasks: 6 across all 792 runs).
- **Single model file and single client.** All 900 runs use one model file (`gemma-4-12b-it-Q4_K_M.gguf`) and one client program (OpenCode 2.2.7, across images 7 and 17). Another client that prints verbose test names by default or reads test files before running them would change the Question 3 observability counts.
- **Post-hoc knowledge on the primary 396-run set vs unpeeked fresh rounds.** The published totals of the 396-run primary set (21 of 21, 24 of 30, 26 of 30, 61 of 67) were known before Commit 1. The class breakdown inside those runs and all results on the 504 runs of the two independent rounds (Level 1 second round, seeds 50 to 55, and output-limit third round, seeds 68 to 70) were unknown before Commit 3's one-shot join.
- **Clean test observations only.** This investigation classified clean (passing) test observations to reconcile 21 of 21 with 26 of 30. It did not classify failing test runs or measure how often each test class catches wrong work.
- **Deterministic AST classification limits.** Class assignment for `C3a`/`C3b` and `C4`/`C5` used static AST and target matching without executing model code. A model-written test that calls the requested function with a tautological or wrong assertion still counts as `C4` or `C3a`; the 4 of 44 `outcome` failures in `C3a` of the output-limit third round illustrate this limit.
- **Private records.** All scripts, blind outputs and the joined result file stay in the private folder on the development server (`gf1327-reconcile`). Temporary unpacked archive copies were removed after the join.


