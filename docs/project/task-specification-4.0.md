# Task specification for the 4.0 evaluation

This guide sets the rules for each task of the 4.0 evaluation. It holds no task.

Citations follow these rules. A citation such as 7.4, line 57 means line 57 of `7-benchmark.md`, the Part 7 file. A citation such as 8.9 names a section of `8-roadmap.md`. A citation such as Part 3c, section 3c.5 names `3c-turn-verifier.md`. A citation to code names a file under `scripts/eval/`, unless it gives another folder. A citation to the harness README links the section that holds the fact. A link to code names the function or the constant: search for that name in the file. The harness contract is in [scripts/eval/README.md](../../scripts/eval/README.md). This guide calls that file the harness README. It calls the README of the plan the plan README. A rule with no citation comes from this guide.

## Status

- This guide is row 0.1 of the work breakdown (8.8). Its issue is #1089.
- Both authoring items wait for this guide to merge into dev. They are the development tasks (issue #1090) and the confirmation split (issue #1103).
- The development tasks also wait for the harness (row 0.0, issue #1088).
- The confirmation split also waits for Gate G0 to give GO or NO DIFFERENCE (8.2). A STOP result goes to the owner first (8.9, item 3).
- The plan files are not in the repository. This guide cites them by part, file and line.
- This guide sets rules only. It does not write tasks, run calibration or change the harness.

## Terms

The plan uses some words in other senses. This guide uses the words below.

- **ATLAS**: the product under test.
- **Owner**: the person who owns the plan. The owner decides the owner items of section 8.9.
- **Endpoint**: the ATLAS 4.0 server. It speaks the OpenAI Chat Completions interface toward the client (plan README, section 4).
- **Client**: the program that owns the tools and the workspace (plan README, section 4). Both arms use the OpenCode program at a pinned version (7.3, lines 33 and 34).
- **Engine**: the program that runs the model. It is `llama-server`, from the llama.cpp project (7.3, line 33).
- **Slot window**: the 32,768 tokens of one engine slot. Each arm has two slots (7.3, line 40).
- **Bare arm**: arm A of the plan. The client talks to the engine, with nothing between them (7.3, line 33).
  The measured Phase 0 runs use a relay between the client and the engine (gap A19).
- **ATLAS arm**: arm B of the plan. The ATLAS 4.0 release candidate runs between the client and the engine (7.3, line 34).
- **3.x arms**: the 3.x baseline arm (`baseline_arm.py`) and the 3.x ATLAS arm (`atlas_arm.py`), both in `scripts/eval/`. Neither uses OpenCode, and neither is arm A or arm B. The plan gives ATLAS 3.x no arm, because its agent loop is a different client (7.3, line 45).
- **Arm C**: the arm that Gate G0 names (8.2, line 82).
- **Gate G0**: the gate that follows Phases 0 and 1 (8.2, line 56). It has three results: GO, NO DIFFERENCE and STOP (8-roadmap.md, lines 80 to 84).
- **Gate G3**: the gate that follows Phase 3 (8.2, line 60).
- **Token**: one unit that the engine's tokenizer counts (section 4).
- **Request**: one `POST /v1/chat/completions` from the client to the endpoint (plan README, section 4).
- **Model call**: one call that an arm makes to the engine. Section 3 counts model calls.
- **Side call**: a request that is not part of the main work. For example, the request that makes a session title (plan README, section 4). Section 3 counts side calls too.
- **Turn**: the plan README's word for one pipeline run, from start to finish (plan README, section 4). This guide does not use it for a limit.
- **Sub-turn**: a tool call that ATLAS writes without the model. Release 4.0 has none (plan README, section 4; Part 3a, section 3a.5).
- **Message**: one text that the user sends. Message 1 is the file `prompt.md`.
- **Session**: one conversation in the client (plan README, section 4). The harness README calls a run a session. This guide does not.
- **Task**: one benchmark task. It has a starting workspace, a message, a check and limits (7.4, line 49). The plan README uses task for one user message. This guide does not.
- **Suite**: the set of tasks that the harness runs. Its file is `suite.json`.
- **Run**: one attempt at one task by one arm, with one run seed.
- **Run seed**: the random seed of a run (7.7, line 132).
- **Record**: the line that the harness appends for each run (harness README, [The records](../../scripts/eval/README.md#the-records)). That section says session. It means run.
- **Starting workspace**: the files that a run starts with. They are in the folder `seed/`.
- **Workspace**: the folder that the client changes during a run.
- **Check**: the hidden test of a task. It is the file `grade`, and it decides pass or fail. The harness README calls it the grader.
- **Broken check**: a check that gives no verdict on the work. The records call it a grader error.
- **Grading copy**: a copy of a workspace. The check runs on the copy.
- **Overlay**: a folder whose files add to, or replace, the files of another folder.
- **Reference solution**: an overlay that makes the check pass.
- **Control**: a test input for the check. Section 2 lists the three controls.
- **Obligation**: one requirement that the check tests (7.5, line 91).
- **Constraint**: an obligation from message 1 that must still hold at the end of a run (7.5, line 100).
- **Text to read**: the text of the files and command output that the reference solution needs (7.5, line 76).
- **Stratum**: the size class of a task: short, medium or long (section 4).
- **Candidate task**: a task that calibration has not placed yet (section 6).
- **Calibration**: the bare-arm runs that place each candidate task (section 6).
- **Development split** and **confirmation split**: the two task sets (section 7).
- **Suite file**: the file `suite.json`. It lists the SHA-256 value of each file of each task (harness README, [The suite](../../scripts/eval/README.md#the-suite)).
- **Candidate pool**: the candidate tasks of the confirmation split (section 7).
- **Frozen by hash**: fixed, so that any change shows in the SHA-256 values (section 7).
- **Registration**: the file in the repository that fixes the proof run (7.7, lines 151 to 159).
- **Main set**: the tasks that the proof run measures.
- **Regression group**: the tasks that the bare arm delivers quickly. It checks for harm (7.4, line 60; 7.6).
- **Delivered**: a task is delivered when the check passes on the final workspace, inside the limits of the run (7.6, line 110).
- **Proof run**: the run of both arms on the confirmation split, after the registration (7.7, line 151).
- **Tuners**: the people and agents who tune ATLAS (7.4, line 69).
- **Label**: the result that the harness records after a request: "successful now: yes" or "successful now: no" (7.5, lines 84 and 85).
- **Turn verifier**: the ATLAS part that Part 3c, section 3c.2 defines (3c-turn-verifier.md, line 50). This guide does not define it.
- **Roadmap**: the plan file `8-roadmap.md`. Row 0.0 means one row of its work breakdown (8.8).
- **Row**: one item of the work breakdown (8.8).
- **Phase 0**: the hypothesis test (8.2, line 66).
- **Phase 1**: the organization for the split (8.2, line 88).
- **Phase 3**: the phase that builds Level 2 (8.2, line 59).
- **Phase 4**: the phase of hardening and the proof run (8.2, line 61).
- **Level 2**: the profiled ATLAS level (plan README, section 4).
- **E3**: the experiment of the plan that sends two messages into one session (5-experiments.md, line 64).
- **Harness**: the code that runs the tasks and writes the records (harness README).
- **JSON**: a text format for named values. The file `task.json` uses it.
- **SHA-256**: a fingerprint of a file's content. A changed file gets another SHA-256 value.

## 1. Form of a task

A task is one folder under `tasks/`. Its layout follows the harness README, [The suite](../../scripts/eval/README.md#the-suite). For a session script, Phase 0 also reads later messages from `messages/` (harness README, [Phase 0 runs](../../scripts/eval/README.md#phase-0-runs)).

```text
tasks/<task name>/
  task.json        settings and properties, in the form below
  prompt.md        message 1, sent word for word
  messages/        session scripts only: messages 2 to 5, one file each
  seed/            starting workspace; may be empty
  grade            the check: an executable file
  grader/          optional: read-only data for the check
  controls/pass/   reference solution, as an overlay on seed/
  controls/fail/   wrong-answer control, as an overlay on seed/
```

The blank form below is the first JSON block of this guide. Each `null` in it marks a value that the author sets before any run. `early_fact` stays `null` for a task that is not long.

```json
{
  "id": null,
  "mode": "work",
  "runtime": null,
  "network": false,
  "grader_timeout_s": null,
  "limit_calls": null,
  "limit_tokens": null,
  "stratum": null,
  "text_tokens": null,
  "tokenizer": {"name": null, "sha256": null},
  "obligations": [],
  "reference_files": [],
  "early_fact": null,
  "unrelated_messages": [],
  "kind": "",
  "lang": ""
}
```

| Key | What the author gives | Status |
|---|---|---|
| `id` | The task name. It is also the folder name. It is unique in the suite. | Read by the harness |
| `mode` | `work`. No other value is allowed (decision 2). | Read by the harness. The loader also accepts `question` ([`MODES`](../../scripts/eval/suite.py); harness README, [The suite](../../scripts/eval/README.md#the-suite)). |
| `runtime` | `python3.13`, `go` or `node`: a runtime that the [grader image](../../scripts/eval/grader-image/Dockerfile) has (harness README, [The suite](../../scripts/eval/README.md#the-suite)). | Read by the harness |
| `network` | `false`. Each task runs with no network (7.3, line 42). | Read and recorded. The harness does not apply it (driver.py, line 110). |
| `grader_timeout_s` | Whole seconds, above zero. It is the time limit of the check only. A run has no time limit (7.3, line 43). | Read by the harness. The loader sets 120 when it is missing ([`_load_task`](../../scripts/eval/suite.py)). This guide allows no default. |
| `limit_calls` | A whole number above zero. The most model calls that a run may make (decision 1). | Required by Phase 0 |
| `limit_tokens` | A whole number above zero. The most tokens that a run may use (section 3). | Required by Phase 0 |
| `stratum` | `short`, `medium` or `long` (section 4). | Copied into the Phase 0 run record |
| `text_tokens` | The number of tokens in the text to read (section 4). | Copied into the Phase 0 run record |
| `tokenizer` | An object with two keys. `name` is the name of the tokenizer that counted `text_tokens`. `sha256` is the SHA-256 value of its file (decision 12). | Copied into the Phase 0 run record |
| `obligations` | One entry for each obligation. Each entry has a `name` and a `message` number. A short task has one entry. | Used by Phase 0 when present |
| `reference_files` | The path of each file that the reference solution reads or changes. | Copied into the Phase 0 run record |
| `early_fact` | Long tasks only: an object with `fact`, `early_step` and `later_step` (section 4). Otherwise `null`. | Copied into the Phase 0 run record |
| `unrelated_messages` | Session scripts only: a list with the number of each unrelated message (section 5). Otherwise `[]`. | Copied into the Phase 0 run record |
| `kind` | Optional. A category that several tasks may share. The report gives pass rates by kind (harness README, [The suite](../../scripts/eval/README.md#the-suite)). Use `""` or omit the key. Never `null`. | Read by the harness |
| `lang` | Optional. A label for the language of the task (harness README, [The suite](../../scripts/eval/README.md#the-suite)). Use `""` or omit the key. Never `null`. | Read by the harness |

The author requirements apply even to fields that Phase 0 only copies into the run record (section 8, item 13 and gap B6).

| Path | What the author gives |
|---|---|
| `prompt.md` | Message 1: the request, in plain words. The harness sends it word for word (harness README, [The suite](../../scripts/eval/README.md#the-suite)). It states the constraints of the task. It does not say how the check tests them. |
| `messages/` | Session scripts only. One file for each later message: `messages/2.md`, then `messages/3.md`, and so on. |
| `seed/` | The starting workspace. The folder may be empty (harness README, [The suite](../../scripts/eval/README.md#the-suite)). |
| `controls/pass/` | The reference solution, as an overlay on `seed/`. |
| `controls/fail/` | The wrong-answer control, as an overlay on `seed/`. |
| `grade` | The check: an executable file. Its first line is a `#!` line that names an interpreter in the grader image. |
| `grader/` | Optional. Read-only data for the check. The harness mounts it at `/grader`. |
| `suite.json` | Not a task file. It lists the SHA-256 value of each file of each task (harness README, [The suite](../../scripts/eval/README.md#the-suite)). |

## 2. Outcomes and controls

### How the check runs

- The harness copies the workspace to a grading copy. Links stay links (harness README, [The grader](../../scripts/eval/README.md#the-grader); grading.py, lines 104 to 106).
- The harness runs the check in a new container with no network (harness README, [The grader](../../scripts/eval/README.md#the-grader)). The container runs as the user who runs the harness.
- The harness reads the content ID of the grader image once. It uses that ID for every grade (harness README, [The grader](../../scripts/eval/README.md#the-grader)).
- The harness mounts the grading copy at `/w`. It makes `/w` the working directory. The check reads `/w` (the copy), `/grade` and, when present, `/grader` (harness README, [The grader](../../scripts/eval/README.md#the-grader); grading.py, lines 171 to 178).
- The harness mounts the check file at `/grade`, read-only. It mounts `grader/` at `/grader`, read-only, when that folder exists (grading.py, lines 173 to 176).
- The check sees the grading copy and its data. It does not see the messages, the controls or the records.
- The check, its data and the controls stay outside the workspace that the client sees.
- The harness runs the check under the `timeout` command. The time limit is `grader_timeout_s` (grading.py, lines 177 and 178).
- After the check reaches its limit, the harness allows five seconds before the kill signal and another 300 seconds for the container to exit. A timeout gives `INDETERMINATE` (grading.py, lines 16, 18 and 124 to 128).
- The harness removes the grading copy after the grader returns or raises an error (grading.py, lines 113 to 117).
- After a timeout, the harness requests forced removal of the named container. It records the reason if removal fails (grading.py, lines 126 to 128 and 135 to 144).

### Outcomes

| Result of the check | Recorded grader state |
|---|---|
| The harness requested no check for this result | `UNCHECKED` |
| The copy or launch failed, the check timed out, or the check returned an exit code other than 0 or 1 | `INDETERMINATE`, with a reason |
| The check returned exit code 1 | `FAIL` |
| The check returned exit code 0 | `PASS` |

The measured pass rate divides passes by conclusive grades (`PASS` plus `FAIL`).
Count both non-verdicts separately. With no conclusive grades, report no rate or interval.
Only a confirmed final failure counts toward false completions when the client ends a run.
A side request has no post-action check. Its arrival observation can still have a verdict.
A suite refusal produces no run.

The final workspace grade survives a missed budget or an infrastructure error.
Gate G0 counts deliveries across every scheduled task and seed in each arm. An unverified attempt earns zero delivery credit.

### Writing the check

- Start `grade` with a `#!` line that names an interpreter in the grader image.
- Print the result as the first line of standard output. Print nothing before it.
- The result is `PASS`, or `FAIL:` and the name of the first unmet obligation.
- Print one line for each obligation: `<name>: met` or `<name>: not met`.
- Exit 0 only when every obligation is met.
- Exit 1 only when the work misses an obligation.
- Catch each error inside the check. Print what failed, and exit 2. An uncaught error makes some runtimes exit 1, which reads as a failed task.
- If the check compares the work with its own data, make it check that each path resolves inside `/w` (harness README, [The grader](../../scripts/eval/README.md#the-grader)).
- Compare numbers by value, not by their written form: `5.0` equals `5`. Apply a rule for the written form only when the request gives one. For each task with a whole number in its expected data, run a positive control that writes the number with a decimal point.
- The request, or a document that it names, states the form of each value that the check compares. Examples of a form are one number, a list, or an object with named keys. A correct reading of the request must not fail because of the form.
- The request asks for the work of each obligation. If a file of the starting workspace needs a change that a document states, the request asks for that change, or asks that the result follows all rules of that document.
- The request, or a document that it names, permits one reading of each value that the check compares. When two correct readings give different values, the request says which one holds.
- Make `grade` executable. Otherwise the harness records a broken check.

For a pass or failure, the harness keeps the first non-blank line of standard output as the reason. If standard output has none, it keeps the first non-blank line of standard error (grading.py, line 183). It keeps up to 200 characters from that line (grading.py, lines 214 to 218). The harness keeps up to 1,000,000 characters of output in the private record (grading.py, lines 17 and 147 to 152; harness README, [The records](../../scripts/eval/README.md#the-records)).

### Controls

| Control | Starting workspace changed by | Required result |
|---|---|---|
| Reference solution | Overlay `controls/pass/` | Pass |
| Empty workspace control | Nothing. The starting workspace runs as it is. | Failed task |
| Wrong-answer control | Overlay `controls/fail/` | Failed task |

- The plan requires the reference solution and the empty workspace control before the registration (7.10, line 313). The harness README also requires the wrong-answer control (harness README, [The grader](../../scripts/eval/README.md#the-grader)).
- The first line of the wrong-answer control's result names the obligation that it misses.
- If a control gives another result, repair the check or the control. Then run all three controls again.
- An overlay adds or replaces files. It cannot delete a file of `seed/`, because the harness has no deletion step (grading.py, lines 83 to 88).
- Run all three controls on the check before any run of the task (section 8, item 12). Phase 0 runs all three controls before the first task (harness README, [One working example](../../scripts/eval/README.md#one-working-example)).

## 3. Limits and counting

- Each task has a call limit and a token limit. Both arms use the same two limits for each task (7.3, line 43).
- The call limit counts model calls. The plan sets the limit "in turns" (7.3, line 43). Decision 1 explains the choice.
- Count every forwarded model call, including work calls, side calls and failed calls.
  Requests refused before forwarding use no model call.
  In Phase 0, the relay supplies the call and token counts for arm A (gap B15).
- The tokens of a run are the sum of the total tokens of each model call (decision 17; gap A8). Each total is the one that the call reports. The 3.x baseline arm reads it at baseline_arm.py, line 86.
- Missing or invalid usage is a measurement error (section 8, item 4 and gaps B7 and B15).
- The limits cover the whole run. In a session script, they cover all messages.
- Before each model call, the harness checks both limits (section 8, item 5; gap B8). It ends the run before the call when the calls so far reach the call limit. It also ends the run when the tokens so far reach or pass the token limit.
- A run stays inside a limit when its total is at or below that limit. A call that starts inside both limits can end above the token limit. Such a run is outside the limits, and its workspace is not delivered (decision 11).
- A run ends when the client stops after the final reply of the last message, or when a limit ends it. The final reply is the last text of the model in the task (3b-session-task-turn.md, line 172). Row 0.0 must confirm the stop signal of the pinned client (gap A7). The check then grades the final workspace (decision 18).
- The 3.x driver applies one time budget to each suite (harness README, [The runs](../../scripts/eval/README.md#the-runs), and gaps B1 and B2).
  Phase 0 applies the call and token limits of each task (harness README, [The two counting rules](../../scripts/eval/README.md#the-two-counting-rules)).
  A Phase 0 run has no time limit (7.3, line 43, and harness README, [The two counting rules](../../scripts/eval/README.md#the-two-counting-rules)).
  The check has its own timeout, `grader_timeout_s` (harness README, [The two counting rules](../../scripts/eval/README.md#the-two-counting-rules)).
- A task is delivered when the check passes on the final workspace, and the run stays inside both limits (7.6, line 110).
- The budget of a new experiment follows [the registered run rules](../../scripts/eval/README.md#registered-run-rules) of the harness README.
- A new Phase 0 round takes both limits from the harness, by the size group of the task, and only generated tokens count (harness README, [The two counting rules](../../scripts/eval/README.md#the-two-counting-rules)). The limits in the task files apply to the other rounds.

## 4. Strata

### Counting

- A stratum is a property of the task. No run result sets it. The author measures it on the reference solution (7.5, line 75).
- The text to read is the text of the files and command output that the reference solution needs (7.5, line 76). This guide counts each file and each command output once.
- For a session script, count the files and command output that the reference solution needs for all of its messages. Count each one once.
- Count tokens with the engine's tokenizer. Record the tokenizer name and its file hash (decision 12; gap A9).
- Record the token count, the tokenizer and the other properties in `task.json` before any run.

### Strata

| Stratum | Text to read | Other conditions | Tasks in the main set |
|---|---|---|---|
| Short | Below 8,192 tokens | Exactly one obligation | 40 |
| Medium | From 8,192 to 32,768 tokens, both ends included | None | 50 |
| Long | Above 32,768 tokens | The long-task conditions below | 70 |

- The main-set counts are the plan's (7.5, lines 80 to 82). The plan sets the short limit at 25 % of the slot window, which is 8,192 tokens.
- The plan says "between 25 % and 100 %" for medium (7.5, line 81). It does not say whether the ends count. This guide counts both ends.
- A task of 8,191 tokens is short when it has one obligation. A task of 8,192 tokens is medium, and so is a task of 32,768 tokens. A task of 32,769 tokens is long only when it meets every long-task condition.
- A task that fits no stratum is not admitted (decision 5; gap A16). For example, a task with fewer than 8,192 tokens and two obligations fits no stratum.
- The author changes the set by the difficulty properties of the task specification, not by single results (7.4, line 62).

### Long tasks

A long task meets every condition below. "Several" means three or more (decision 4; gap A12).

- Its text to read is above 32,768 tokens.
- It reads or changes at least three files. Its `reference_files` key lists them.
- It has at least three obligations.
- It has an early-fact step. An early step gives a fact, and a later step depends on that fact (7.5, line 82).

The `early_fact` key has three parts. Its `fact` key states the fact in one sentence. Its `early_step` key names the file or output that gives it. Its `later_step` key names the obligation that needs it.

For each long task:

- Message 1 does not state the early fact. The model must find the fact in the files (decision 16).
- Each constraint of message 1 has its own obligation.
- The check tests every obligation at the end, including the early ones (7.5, line 101). It tests each constraint of message 1 at the end (7.5, line 100).
- The check prints one line for each obligation. The report uses these lines for the share of obligations met (section 8, item 15; 7.5, line 106).

## 5. Session scripts and labels

### Session scripts

A session script is a long task with three to five messages in one session. It meets every long-task condition (7.5, lines 87 and 89).

- Message 1 is `prompt.md`. Message 2 is `messages/2.md`, message 3 is `messages/3.md`, and so on, up to message 5.
- The messages are fixed before the run. No message is built from a reply (7.5, line 87).
- The harness sends each message after the reply to the message before it (7.5, line 87; section 8, item 6).
- All messages go into one client session. The client sends a second message into the same session (7.5, line 92; test E3 in 5-experiments.md, line 64).
- At least one later message needs a fact from an earlier message (7.5, line 88). That later message does not restate the fact.
- At least one message is unrelated to the others (7.5, line 88). Its number goes in `unrelated_messages`. No later message needs a fact from it, and it needs no fact from another message (decision 19).
- Each message has its own obligations. The `obligations` key gives the message number of each one.
- The check tests every obligation of every message at the end (7.5, line 91). It also tests each constraint of message 1 at the end (7.5, line 100). It also tests each obligation of an early step at the end (7.5, line 101). These are the final rechecks.
- If a limit ends the run, the harness sends no more messages. The obligations of the messages not sent count as not met (decision 14).
- The report shows session scripts as their own subgroup (section 8, item 15). Session scripts support no claim of their own (7.5, line 91).
- The plan has 20 session scripts among the 70 long main tasks, and 4 among the 24 development tasks (7.5, line 89; roadmap row 0.2).

### Labels

- After each request of a run, the harness copies the workspace and runs the check on the copy. It records "successful now: yes" or "successful now: no" (7.5, lines 84 and 85; roadmap row 0.0).
- The label follows each request, not each model call (decision 10).
- A broken check records neither label, because it gives no verdict.
- In a session script, the check tests the obligations of every message. So a label after message N can read "no" because of an obligation of a later message.
- Labels only test the turn verifier (7.5, line 85). Roadmap row 0.0 names them as set T3, the set of our runs in Part 3c, section 3c.5. No verifier is trained on them (7.5, line 85). The model never sees a label (7.5, line 85).

## 6. Calibration

Calibration places each candidate task. Only the bare arm runs in calibration (7.4, line 57).

- The bare arm runs each candidate task with two calibration seeds (7.4, line 57).
- The calibration seeds are not the seeds of the proof run. So the selection cannot favor one arm of the proof run (7.4, line 58). The proof run uses three seeds for each task (7.7, line 132).
- A quick pass is a task that the bare arm delivers with both calibration seeds and that has one of the lowest shares of its limits in its size group. The spare places of the group are the largest number of quick passes (decision 3; gap A17). A quick pass moves to the regression group (7.4, line 60).
- A task that the bare arm fails with both seeds can go to the main set when it meets this guide (7.4, line 61; gap A15).
- A task that the bare arm delivers with one seed and fails with the other can go to the main set. It must still meet this guide (decision 13).
- A task that the bare arm delivers with both seeds, but is not a quick pass, can go to the main set (decision 3).
- The main set of each size group takes these tasks in the order of `suite.json` until its places are full. When a group has fewer quick passes than spare places, some tasks are left. A left task is in no group.
- An unverified run counts as not delivered, and its task stays a candidate (decision 20).
- The target: the bare arm passes 20 % to 60 % of the main set (7.4, line 62). Decision 6 counts runs. Row 0.2 sets the same target for the development split.
- If the set misses the target, the author changes the set by the difficulty properties of the tasks. The author does not change it by single results (7.4, line 62).
- A changed task is calibrated again. Its earlier calibration describes the old task.

## 7. Splits, visibility and registration

| | Development split | Confirmation split |
|---|---|---|
| Size | 24 tasks, four of them session scripts (roadmap row 0.2). Row 0.2 names three strata and gives no count for each (gap C2). | About 200 candidate tasks. Then 160 main tasks and a regression group (roadmap row 1.12). |
| Use | Tuning in Phase 0 and Phase 3: numbers and switches of the release configuration (7.4, lines 66 and 67). | The proof run, after calibration (7.4, line 69). |
| Who writes the tasks | The authoring item is issue #1090. The plan does not name the writers (7.4, lines 66 to 69). | A person or agent that did not work on Level 2 (7.10, line 308). The authors of issue #1103. |
| Who may see the task text | The authors and the evaluation side. Tuners see only the report aggregates, not the task text (harness README, [The held-out evaluation interface](../../scripts/eval/README.md#the-held-out-evaluation-interface) and [Commands](../../scripts/eval/README.md#commands); gap A4). | The authors and the evaluation side. Tuners do not read its tasks (7.4, line 69). |
| Runs before the proof run | The bare arm, for calibration. The ATLAS arm, for tuning. | The bare arm, for calibration only. No ATLAS arm runs (7.4, line 69). |
| What the results show | Aggregates per arm from the harness report. Never a release claim (7.4, line 66). | Aggregates per arm from the harness report. The proof run gives the release claim (7.7, lines 163 to 170). |
| Freeze | No freeze date in the plan (gap A11). The suite file lists a SHA-256 value for each file. The driver refuses any change (harness README, [The suite](../../scripts/eval/README.md#the-suite)). | Frozen by hash before the first calibration run, or before Phase 3 ends, whichever comes first (decision 8). |

Rules for both splits:

- The task text of both splits stays in the private suite repository. It never enters this repository (harness README, [The suite](../../scripts/eval/README.md#the-suite)).
- No change to ATLAS may name a task, a file of a task or a test of a task. A reviewer checks each pull request of Phase 3 and Phase 4 for this (7.4, line 71).
- Tuning uses only the development split, and only for numbers and switches (decision 7; 7.4, line 67). No weight of a model is fitted on these tasks (7.4, line 67; Part 3c, section 3c.9).
- Tuners see only the aggregates of the harness report, not task text (harness README, [The held-out evaluation interface](../../scripts/eval/README.md#the-held-out-evaluation-interface) and [Commands](../../scripts/eval/README.md#commands); gap A4).
- A session that designs a mechanism, a selector or a stop rule does not read the fields that name a failed hidden check. In a run, these are `check_reason`, `grade_reason` and `grade_output`. In a request state, these are `reason` and `output` ([record of 17 December 2026](../reports/phase0-development-split.md#names-of-hidden-checks-that-a-session-saw)).

Freeze and registration:

- The candidate pool is frozen by hash before the first calibration run, or before Phase 3 ends, whichever comes first (decision 8).
- Roadmap row 1.12 gives a later date, before Gate G3. This guide uses the earlier date.
- Calibration selects the main set and the regression group from the pool (section 6).
- Calibration comes before the registration (7.4, line 57). The registration is a file in the repository. It is merged before the proof run (decision 9; gap A3).
- The registration holds the seven items of 7.7, lines 153 to 159, including the task hashes.
- The plan's publication rules are unclear (gap A5). This guide adds no rule for publication.
- After the freeze, a task changes only to repair a broken check or a defect of form. The change gives the task a new hash. The task then needs calibration again before the registration.
- A candidate task enters the main set only if it meets sections 1 to 5 and is in the frozen pool. Calibration must not make it a quick pass.

### New development tasks

The task rules of this subsection apply to the 12 new development tasks of [issue #1181](https://github.com/inferstep/ATLAS/issues/1181). The 24 first development tasks and the candidate pool of the confirmation split do not change.

The 24 first development tasks cannot show the gain of a mechanism that uses client check results. None of them starts with a test that the model can run. In the candidate pool of the confirmation split, 198 of the 200 candidate tasks do. Both numbers come from [Count 6 of the client evidence count](../reports/4.0/client-evidence-count.md#count-6-starting-workspaces-with-a-test).

Each of the 12 new tasks must meet these rules:

1. The starting workspace holds a test that the model can run. The test meets both parts of definition D6 in the count page: by name and by reading.
2. The test examines code that the request changes.
3. The test runs in the client image, with the runtime of the task and no network. The count page found pytest, the Python test runner, version 9.1.1, in the client image and in the grading image.
4. The test exits with status 0 on the reference solution. The author runs it once there. The author records the command and the exit status in the private note of the suite. A test that fails on correct work would start a repair of correct work.
5. The test is not the check. It holds no expected value that only the check has.
6. The authors do not read a task of the confirmation split. They use this guide and the published counts only.

A report on a mechanism that uses client check results follows these rules. Two such mechanisms are known: the candidate step (issues [#1192](https://github.com/inferstep/ATLAS/issues/1192) and [#1196](https://github.com/inferstep/ATLAS/issues/1196), experiment V1) and the turn verifier (issue [#1152](https://github.com/inferstep/ATLAS/issues/1152)). A failed client check is a failed check of definition D3 in the [count page](../reports/4.0/client-evidence-count.md#definitions). It is not the check of a task.

1. The report gives these numbers apart for the 24 first tasks and for the 12 new tasks. For each arm, it gives:
   - the delivered runs;
   - the runs with a failed client check;
   - the undelivered runs with a failed client check that was not repaired.

   These numbers describe the runs. They are not a second test.
2. A result of "No difference" on the 24 first tasks alone does not decide such a mechanism. Those tasks start with no test that the model can run.

This subsection changes no Phase 3 test, level, number of runs or result name. It changes no registration.

#### Meaningful starting tests for the v4 development tasks

The rules below extend the rules above for the 24 new development tasks of tag `phase0-development-split-v4` (36 tasks become 60 tasks).
The 24 first development tasks, the 12 `v3` development tasks and the confirmation split do not change.

[Reconciliation of client test evidence across task sets](../reports/4.0/client-test-evidence-reconciliation.md#question-4-implications-for-the-evidence-chain-and-new-development-tasks) showed a gap in the `v3` task rules.
Six of the 12 `v3` starting tests already pass with exit status 0 on untouched `seed/`, and 0 of 19 later session-script messages have starting-test coverage.
A starting test that already passes on untouched `seed/` checks only old behaviour (`C1` in that report) and cannot catch a missing or broken new requirement.

Each of the 24 `v4` development tasks must meet all rules of [New development tasks](#new-development-tasks) and these three rules:

1. **Message-1 meaningfulness.** Run the starting test in the pinned client image with no network on untouched `seed/`.
   The test must fail with exit status 1 for a behaviour requested by message 1.
   Exit status 1 means at least one test was collected and failed an assertion or check.
   A syntax error, import error or collection error (exit status 2 or above) does not meet this rule.
   On the reference solution (`controls/pass/`), the same starting test command must exit with status 0.
2. **Session-script per-message coverage manifest.** For each session script (messages `M = 1..k`), record a per-message coverage manifest in the private note of the suite.
   For each message `M`, state whether the starting tests cover `M` (`C2` at start, mandatory for `M = 1`) or rely on regression tests plus model-written tests (`C1` at start for `M > 1`).
   Do not place tests for later messages (`M > 1`) in `seed/`, because that would disclose later requests before they arrive.
   Reports that use this manifest must never pool `C1` old-behaviour passes with meaningful test passes (`C2`, `C3a` or `C4`).
3. **Separation from the hidden check.** Keep the starting test distinct from `grade` and `grader/`.
   The starting test must hold no expected value that exists only in `grade` or `grader/`.
   The hidden check `grade` must test obligations and edge cases beyond the visible starting test.

For a task that prevents regressions while new work is added, `seed/` holds both existing passing regression tests and failing starting tests for the new behaviour.
Running only the regression tests on untouched `seed/` must exit with status 0.
Running the full starting test suite on untouched `seed/` must exit with status 1 because the new-behaviour test fails.
Breaking the old behaviour must fail a visible regression test and must fail `grade`.

## 8. Harness requirements

Row 0.0 must do each of these before any task enters a split. Each item names the gap that it closes, if any.

1. Read `limit_calls` and `limit_tokens` for each task. Do not give the suite one shared limit (gap B1).
2. Give no run a time limit. Apply `grader_timeout_s` to the check only (gap B2; 7.3, line 43).
3. Count every model call of each arm, including failed calls (decision 1). Use the Phase 0 relay for the call and token counts of arm A (gap B15). [Phase 0 counting rules](../../scripts/eval/README.md#the-two-counting-rules).
4. Sum the total tokens of each model call of a run. Treat a call with no total as a measurement error (gap B7; decision 17).
5. Check both accumulated counts against the task limits before forwarding a model call. Refuse the call when either count has reached its limit. A reply to an admitted call can take the run above the token limit (gap B8).
6. Read message 1 from `prompt.md` and later messages from consecutively numbered files in `messages/`, starting at 2. Wait for the client to finish each message. Send the next message in the same session while the run limits permit (gap B5; 7.5, line 87).
7. Start a new engine process, or clear the engine's slots, before each run (7.10, line 310).
8. Copy the workspace when each client request arrives. Run the check on that copy and record its result as `observed`. Record a separate grade for work requests after their actions when the result can be checked (gap B9; 7.5, line 84).
9. Run the check on the final workspace at the end of each run, to decide delivery (7.6, line 110).
10. Name each check container. Stop it when its time limit ends (gap B3).
11. Keep broken checks apart from failed tasks in the records and the report (harness README, [The grader](../../scripts/eval/README.md#the-grader) and [Commands](../../scripts/eval/README.md#commands)).
12. Run all three controls before any run of a task. Refuse a task whose controls give another result (gap B4; 7.10, line 313).
13. Read every key in section 1 and the folder `messages/`. Require both run limits. Use `obligations` when present. Copy the six fields marked for the run record into that record (gaps B5 and B6).
14. Take a run seed as an input for each run (7.7, line 132).
15. Report aggregates per arm. Also report the share of obligations met for each long task, and session scripts as a subgroup (gap B10; 7.5, lines 91 and 106).
16. Run arm A with the pinned OpenCode client and default settings. Register the client version, the engine commit, the model file hash and the sampler settings (7.3, line 41). Register each allowed client difference (7.3, line 38). The allowed differences are the model address, the API (application programming interface) key and the context limit.
17. End each run after the final reply of its last message, or at a limit (decision 18; gap B12).

## 9. Pre-entry checklist

Before a task enters a split, its author confirms each item:

- Every key in section 1 has a value of the type that section 1 gives. Only `early_fact` stays `null`, and only for a task that is not a long task. The keys `kind` and `lang` are `""` or omitted.
- The text to read matches the token count and the tokenizer in the form (section 4).
- The stratum and each property match sections 4 and 5.
- The limits are set. The author records how they were chosen (gap A14).
- The three controls gave the required results (section 2). If the harness does not run the empty workspace control, the author ran it by hand (decision 15).
- The first line of the wrong-answer control's result names the obligation that it misses.
- Each obligation has a line in the check output.
- The check compares numbers by value (section 2). For each task with a whole number in its expected data, the reference answer with a decimal point passed.
- The request, or a document that it names, states the form of each value that the check compares (section 2).
- The request asks for the work of each obligation, also for a change of a starting file that only a document states (section 2).
- The request, or a document that it names, permits one reading of each value that the check compares (section 2).
- The task is ready for calibration (section 6).

## 10. Decisions

Section 8.9 of the plan sets how each open point is decided (8.9, lines 503 to 507). Rule 1 of 8.9 is a fixed rule or an owner decision. Rule 2 takes the plan's recommendation or the author's reading. Rules 3 and 4 apply when neither exists. Rule 3 chooses the option that is best for users and contributors. Rule 4 chooses the option that is easiest to read and undo. Each decision gives its options, its choice, its reason and its reversal cost.

1. **The call limit counts model calls.** Options: model calls, or pipeline runs (turns). The choice is model calls. The plan sets the limit "in turns" (7.3, line 43). The bare arm has no pipeline, because the client talks to the engine directly (7.3, line 33). Reversal cost: the counting, the records and the calibration change. Gap A1 records the plan's wording.
2. **Only work tasks.** Options: work tasks only, or also question tasks, which the harness README lists as a mode (harness README, [The suite](../../scripts/eval/README.md#the-suite)). The choice is work tasks only. The plan's task definition names no mode (7.4, line 49). Reversal cost: a new form and new calibration for question tasks.
3. **A quick pass is ranked by the share of its limits.** Options: at most a quarter of both limits, or the lowest shares of the limits in each size group. The choice is the lowest shares. In each size group, take the tasks that the bare arm delivers with both seeds. Rank them by the largest share of a limit that one of the runs used, lowest first. Move them until the spare places of the group are full or no such task is left. The main set then takes the other tasks in the order of `suite.json` until its places are full. A task that is left is in no group. The candidate pool has 40 spare places: 15 short, 10 medium, 10 long with one message and 5 session scripts. One medium candidate was [left out of the selection](../reports/confirmation-split.md#candidate-left-out-of-the-selection) later, so 9 medium places and 39 places in all remain. The plan says "in a short time" and gives no number (7.4, line 60). An earlier version of this guide used a quarter of both limits. With the present limits, that rule selects 1 of 24, 1 of 24 and 0 of 24 tasks in three stored sets of the bare arm. The regression group would then be almost empty, and the pass rule needs it (7.7). Reversal cost: the regression group and the main set change, but no run is made again. Gap A17 records the missing number.
4. **"Several" means three or more.** Options: two or more, or three or more. The choice is three or more, for files and for obligations. The plan gives no number (7.5, line 82). Reversal cost: the set of long tasks changes.
5. **A task that fits no stratum is not admitted.** Options: admit it to the nearest stratum, or reject it. The choice is to reject it. The plan defines three strata (7.5, lines 80 to 82), and a rule for other tasks would be a guess. Reversal cost: the plan adds a stratum or a rule for such tasks.
6. **The calibration target counts runs.** Options: the share of runs that deliver, or the share of tasks with one delivered run. The choice is runs, because the harness writes one record for each run (harness README, [The records](../../scripts/eval/README.md#the-records)). Reversal cost: the target changes, and calibration runs again. Gap A10 records the plan's wording.
7. **Tuning uses the development split for numbers and switches only.** Options: the development split only, the public set too, or no tuning at all. The choice is the development split only, for numbers and switches (7.4, lines 66 and 67). 7.4, line 68 asks whether the rule against training on benchmark runs also forbids such settings. The plan marks that point "OPEN for the owner". The author's reading is no, and rule 2 of 8.9 (lines 504 and 505) applies that reading. The point is not one of the owner items of section 8.9 (lines 515 to 524). Part 3c has the same open point (3c-turn-verifier.md, lines 401 and 897). Its line 897 calls it a decision of the owner, but this guide follows section 8.9. Reversal cost: if the owner forbids such settings, the tuned settings change.
8. **The candidate pool freezes early.** Options: before Phase 3 ends (7.4, line 69), or before Gate G3 (roadmap row 1.12). The choice is the earlier date: before the first calibration run, or before Phase 3 ends, whichever comes first. Calibration selects from the pool, so the pool must stay fixed while calibration runs. Reversal cost: a later freeze lets the pool change during Phase 3.
9. **The registration merges before the proof run.** Options: before the first run of the confirmation split (7.7, line 151), or before the proof run. Calibration runs on the split before the registration (7.4, line 57). The registration lists the tasks that calibration selects. So this guide reads the "first run" in 7.7 as the first proof run. Reversal cost: the dates of the registration and of the calibration records change. Gap A3 records the conflict.
10. **Labels follow each request.** Options: after each model call, or after each request of the client (7.5, line 84). The choice is each request. Release 4.0 has no sub-turn tool calls (plan README, section 4; Part 3a, section 3a.5). So only the client's tool calls change the workspace. A label taken after a request sees the calls before it. Reversal cost: the record format and the inputs of the turn verifier change. Gap A6 records the open timing point.
11. **A call that crosses the token limit ends the run outside the limit.** Options: stop before any call that might cross the limit, or let the call finish and count the run as outside. The first option needs a known cap on the size of each reply. The 3.x baseline arm caps each reply at 8,192 tokens (baseline_arm.py, line 29). The plan names no reply cap for arm A (7.3, line 33). The choice is the second option. Reversal cost: the delivery rule changes for every run.
12. **The engine's tokenizer counts tokens.** Options: the engine's tokenizer, or another tokenizer. The choice is the engine's, because the strata are fractions of the engine's slot window (7.5, lines 80 to 82; 7.3, line 40). The task form names the tokenizer and its file hash (section 1). Reversal cost: every token count is made again. Gap A9 records that the plan names no tokenizer.
13. **A task with one pass and one failure is not a quick pass.** Options: let it go to the main set, or move it to the regression group. The choice is the main set, when the size group has a place for it (decision 3). The plan names only the two-pass and the two-failure cases (7.4, lines 60 and 61). Reversal cost: the membership of both groups changes.
14. **A limit that ends a run also ends its session script.** Options: stop at the limit, or send the messages that remain. The choice is to stop, because the limit ends the run. The obligations of the messages not sent count as not met. Reversal cost: the results of session scripts change.
15. **The author runs the empty workspace control by hand until the harness runs it.** Options: hold every task until the harness runs the control, or let the author run it by hand. The choice is by hand. The plan requires the control before registration (7.10, line 313). Phase 0 now runs it (gap B4). Reversal cost: one manual step for each task, then none.
16. **Message 1 of a long task does not state its early fact.** Options: state the fact in message 1, or leave the model to find it in the files. The choice is to leave it out. A stated fact removes the early step that the long-task rule requires (section 4). Reversal cost: the long tasks are written again.
17. **The tokens of a run are the sum of the per-call totals.** Options: the sum of the total tokens of each call, or the largest total that the 3.x ATLAS arm reads (atlas_arm.py, lines 54 and 55). The 3.x baseline arm already reads one total for each reply (baseline_arm.py, line 86). The token limit bounds the tokens that a run uses, so the run total must add each call's tokens. The choice is the sum. Reversal cost: the token count of both arms changes, and every record's total changes. Gap A8 asks how the endpoint reports totals.
18. **A run ends after the final reply of its last message, or at a limit.** Options: stop after a reply with no tool call that follows the last message, or add a done tool that the model must call. The choice is the first option, because a done tool would change the client. The plan allows only three client differences between the arms (7.3, lines 33 and 38). The 3.x arms end a run on a done call or a done event (baseline_arm.py, lines 72 and 73; atlas_arm.py, line 52). Reversal cost: the end rule of both arms and the records of their runs change. Gap A7 records that the plan gives no end signal.
19. **At least one message is unrelated.** Options: exactly one, or at least one (7.5, line 88). The choice is at least one, because Part 7 sets that rule. An earlier draft of this rule said exactly one. The field `unrelated_messages` is a list, so it holds any number of unrelated messages. Reversal cost: the form and the check of session scripts change. Gap A13 records the conflict.
20. **An unverified calibration run counts as not delivered.** Options: remove the task from the pool, run it again until it is valid, or count the run as not delivered. The choice is to count it as not delivered, and the task stays a candidate. A removal selects tasks by single results, and a free repeat gives some tasks more tries than others. A run is repeated one time only for a fault outside the client and the model: a stopped booking, a stopped engine, a Docker fault or a broken grader. Reversal cost: the counts of the calibration and the two groups change, but no run is made again.

## 11. Known gaps

### Group A: plan readings and conflicts

- **A1, turn unit.** The plan sets the run limit "in turns" (7.3, line 43). The plan README defines a turn as one pipeline run. Decision 1 counts model calls.
- **A2, labels and the turn verifier.** The plan takes a label after each request (7.5, line 84). This guide does not settle whether the turn verifier needs one label for each model call. Decision 10 labels each request.
- **A3, registration date.** Calibration comes before the registration (7.4, line 57). The registration comes before the first run of the confirmation split (7.7, line 151). Decision 9 reads that run as the first proof run.
- **A4, readers of the development split.** The harness README says the development side never sees the tasks ([The held-out evaluation interface](../../scripts/eval/README.md#the-held-out-evaluation-interface)). The plan lets tuners use the development split (7.4, lines 66 and 67). Section 7 lets tuners see only the report aggregates.
- **A5, publication.** The plan says tasks are published after the run (7.7, line 155). It says the published records leave out the hidden tests of frozen tasks (7.11, line 320). It does not say whether a published task keeps its hidden test. This guide adds no rule for publication.
- **A6, label point.** The plan takes a label after each request (7.5, line 84). It does not say when the copy is taken relative to the tool calls of that request's reply.
- **A7, run end.** The plan gives no signal that ends a run. Decision 18 uses the client's stop after the final reply. Row 0.0 must confirm the stop signal of the pinned client.
- **A8, endpoint totals.** Three points need a check. The proxy files sit in `services/proxy/internal/app/` on dev. First, the endpoint may report a running total, not a total for each call (loop_turn.go, lines 475 and 480). The 3.x ATLAS arm reads the largest total (atlas_arm.py, lines 54 and 55). Second, the turn-start event (loop_turn.go, line 407) may not mark one model call. Third, model_fenced_channel.go adds tokens at line 283, and its tokens may not reach the same total.
- **A9, tokenizer.** The plan names no tokenizer. Decision 12 uses the engine's tokenizer.
- **A10, target unit.** The plan's target of 20 % to 60 % counts the main set (7.4, line 62). It does not say whether it counts runs or tasks. Decision 6 counts runs.
- **A11, development freeze.** The plan gives no freeze date for the development split (section 7).
- **A12, "several".** The plan says "several" files and obligations, with no number (7.5, line 82). Decision 4 uses three.
- **A13, unrelated messages.** The plan says at least one message is unrelated (7.5, line 88). An earlier draft said exactly one. Decision 19 uses at least one.
- **A14, limit values.** The plan gives no number for a call or token limit (7.3, line 43). This guide sets no number. Each author records the limits and the rule that gives them.
- **A15, eligible.** The plan keeps a two-failure task in the main set when it "meets the task specification" (7.4, line 61). This guide applies that test. The plan gives no other test. It does not say what occurs when a size group has more eligible tasks than places. Decision 3 takes them in the order of `suite.json`.
- **A16, a task with no stratum.** Some tasks fit no stratum. Decision 5 rejects them. For example, a task with fewer than 8,192 tokens and two obligations.
- **A17, quick.** The plan says "in a short time" (7.4, line 60) and gives no number. Decision 3 ranks the tasks by the share of their limits that they used, and the spare places of each size group give the largest number.
- **A18, time limits.** The plan says the held-out suite of today has a time limit in place of the call and token limits (7.4, line 49). Its block 2 has 24 held-out tasks (7.4, line 54). The plan also gives each run no time limit (7.3, line 43). This guide gives block 2 no status.
- **A19, relay in the Phase 0 arms.** For the proof run, arm A connects the client directly to the engine (Part 7, section 7.3, line 33).
  In Phase 0 arm A, the relay sits between them and counts the calls it sends to the engine.
  For the proof run, only the ATLAS release candidate sits between the client and the engine in arm B (Part 7, section 7.3, line 34).
  The plan requires ATLAS to leave the sampler settings of a request as sent (Part 7, section 7.3, line 41).

  Phase 0 adds arm C. In Phase 0 arms B and C, the relay forwards the client request body to the endpoint as sent.
  The relay also sits between the endpoint and the engine, where it counts admitted calls from the endpoint as model calls.
  [`open_doors`](../../scripts/eval/phase0.py) and [`Relay.admit`](../../scripts/eval/phase0_relay.py).

  The Phase 0 relay changes only the bodies of admitted model calls. It sets the run seed and replaces any seed from the sender.
  It caps the requested output limit at the remaining token budget. If the sender omits the limit, the relay uses the configured default with the same cap.
  The relay sets `stream_options.include_usage` to `true` only for streaming calls.
  [`Relay.upstream_request`](../../scripts/eval/phase0_relay.py).

  The frozen relay in the first round used the remaining token budget when the sender omitted the output limit.
  [Tasks and run limits in the first-round report](../reports/p0-5-first-round.md#tasks-and-run-limits).
  If an endpoint used different candidate seeds, the engine would receive the same run seed for each candidate, which could affect benchmark results.

### Group B: harness gaps (row 0.0 closes them)

This list records gaps in the 3.x harness. The Phase 0 updates below name the changes that closed a gap.

- **B1, budget.** The 3.x driver applies one time budget per suite (harness README, [The runs](../../scripts/eval/README.md#the-runs)). Its default is 600 seconds (driver.py, lines 203 and 204). Phase 0 reads call and token limits for each task (harness README, [Phase 0 runs](../../scripts/eval/README.md#phase-0-runs)).
- **B2, time.** The 3.x baseline arm's time budget can end a run (baseline_arm.py, lines 60 to 62). The 3.x ATLAS arm's timeout adds 180 seconds (driver.py, lines 102 and 103). The plan gives no run a time limit (7.3, line 43).
- **B3, container.** The harness now names each check container (grading.py, line 171). It requests forced removal after a timeout (grading.py, lines 126 to 128 and 135 to 144).
- **B4, controls.** The harness now tests the reference solution, the wrong answer and the untouched seed (grading.py, lines 195 to 210).
- **B5, messages.** The 3.x harness sent only the user message in `prompt.md`.
  **Phase 0 update.** Message 1 comes from `prompt.md`. Later messages come from `messages/2.md`, `messages/3.md` and so on, with no gaps.
  The client finishes each message before it continues the same session with the next one, while the run limits permit.
  [`Task.messages`](../../scripts/eval/suite.py) and [`run_client`](../../scripts/eval/phase0.py).
- **B6, keys.** The 3.x loader read seven keys. These excluded the run limits, obligations and the six task properties below.
  **Phase 0 update.** Phase 0 requires `limit_calls` and `limit_tokens`. It uses `obligations` when present.
  It copies `stratum`, `text_tokens`, `tokenizer`, `reference_files`, `early_fact` and `unrelated_messages` into the run record.
  [Phase 0 task fields](../../scripts/eval/README.md#phase-0-runs), [`_load_task`](../../scripts/eval/suite.py) and [`run_one`](../../scripts/eval/phase0.py).
- **B7, token totals.** The 3.x baseline arm counts a missing total as zero (baseline_arm.py, line 86). The 3.x ATLAS arm takes the largest total (atlas_arm.py, lines 54 and 55). Section 3 requires a sum.
- **B8, limits before calls.** The 3.x harness did not enforce call or token limits. The 3.x baseline arm added each call's tokens after the call (baseline_arm.py, line 69).
  **Phase 0 update.** Before forwarding another model call, the relay compares the accumulated call and token counts with the task limits.
  It refuses the call if either count has reached its limit. A call admitted within budget can take the run above the token limit when its reply arrives.
  [`Relay.admit`](../../scripts/eval/phase0_relay.py) and [`Relay.limit_reached`](../../scripts/eval/phase0_relay.py).
- **B9, labels.** The 3.x harness graded one copy of the final workspace.
  For individual requests, it made no grading copy and recorded no label.
  **Phase 0 update.** The relay copies the workspace when a client request arrives. It checks that copy and records the result as `observed`.
  A side call can have an arrival observation. The relay makes no workspace copy for a call at the engine door.
  Work requests get a separate post-action grade when the relay can check the result. The relay can use the final workspace for work that ends with the run.
  A check can give no verdict.
  [`Relay.arrive`](../../scripts/eval/phase0_relay.py), [`Relay.observe`](../../scripts/eval/phase0_relay.py) and [`Relay.finish`](../../scripts/eval/phase0_relay.py).
- **B10, report.** The generic driver reports aggregates per arm (harness README, [Commands](../../scripts/eval/README.md#commands)). The Phase 0 report also gives long-task obligation shares and a session-script subgroup (harness README, [The records of Phase 0](../../scripts/eval/README.md#the-records-1)).
- **B11, reply cap.** The 3.x baseline arm caps each reply at 8,192 tokens (baseline_arm.py, lines 29 and 81). The plan registers the sampler settings (7.3, line 41), not this cap.
- **B12, end rule.** The 3.x baseline arm ends a run only on a `done` call (baseline_arm.py, lines 72 and 73). Row 0.0 must set the end rule of arm A and arm B to decision 18.
- **B13, 3.x settings.** The 3.x baseline arm turns off thinking and sets top-k sampling to 1 (baseline_arm.py, lines 81 to 83). Top-k 1 always picks the most likely token. Arm A uses default settings (7.3, line 33).
- **B14, 3.x loop.** The 3.x baseline arm runs its own loop, not OpenCode. It also fits old messages to the context with its own function, `fit_context` (baseline_arm.py, lines 157 to 167). Arm A uses OpenCode (7.3, line 33).
- **B15, counts in arm A.** Row 0.0 needed a source for the call and token counts on the planned direct connection (section 3 and decisions 1 and 17).
  **Phase 0 update.** The relay supplies the call and token counts for arm A (gap A19).
  It counts every model call it forwards, including work calls, side calls and failed calls.
  Requests that the relay refuses before forwarding use no model call.
  For each call, the relay checks that the total the engine reports equals the sum of the prompt and generated tokens.
  Missing or invalid usage is a measurement error.
  The counting method for the direct connection in the proof run remains open.
  [Phase 0 counting rules](../../scripts/eval/README.md#the-two-counting-rules) and [`Relay.count`](../../scripts/eval/phase0_relay.py).

### Group C: outside this item, or waiting for data

- **C1, candidate counts.** The plan gives no count of candidate tasks by stratum, and no size for the regression group (7.4). Roadmap row 1.12 gives about 200 candidate tasks. The [candidate pool](../reports/confirmation-split.md#selection) has 200 tasks, and one of them is left out of the selection. The main set has 160 places, so the regression group has at most 39 tasks (decision 3). The calibration gave 12 quick passes, all of them short tasks. They are not frozen, because the calibration missed its target (gap C5). The [second calibration](../reports/4.0/confirmation-split-second-calibration.md#selection) has a new pool of 200 tasks, and none is left out. Its regression group has 32 tasks: 12 short, 10 medium and 10 long. It is frozen.
- **C2, development counts.** Roadmap row 0.2 gives 24 development tasks and names three strata. It gives no count for each stratum.
- **C3, arm C.** Gate G0 names arm C (8.2, line 82). Section 7.3 does not name it. 7.3, line 43 says each run has the same limit. This guide applies that rule to arm C as well.
- **C4, public task set.** The plan mentions one public task set, and does not name it (7.4, line 55).
  The [claim test of the turn verifier](../reports/4.0/verifier-claim-test.md) uses the public exercises of exercism/python and exercism/go, so the public set of Phase 4 must be a different one.
- **C5, results.** The calibration is [complete](../reports/confirmation-split.md#result-of-the-calibration) with 400 runs, and it missed its target. The bare arm delivered 21 of the 320 runs of the main set, and the target is 64 to 192. So that calibration froze no main set and no regression group. New medium and long tasks then replaced the old ones. The [second calibration](../reports/4.0/confirmation-split-second-calibration.md#result) met the target with 108 of 320 runs. The private tag `confirmation-split-v1` freezes its main set and its regression group. The tag [`confirmation-split-v2`](../reports/4.0/confirmation-split-similarity.md#version-2-of-the-split) then replaced 3 main tasks and removed 1 regression task, because they repeated older tasks. The proof run uses version 2, with 106 of 320 runs.
