# Signs that the work is finished

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-17. Issue #1191. Part 3a, section 3a.5. Part 3, section 3.11.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records of the development split. It was made after the totals of rules Q and T were known.**
It is not a registered test. It changes no registered rule and no published result.

The question: can the endpoint see in the messages of the client that the work is finished, on both kinds of task?
If it can, a short block of facts could tell the model so, and a later test could measure the gain.

**The answer: no sign found on these records.** Three signs almost never fire on the new tasks. The fourth fires too often on wrong work.
No live test follows. [The result](#result) has the numbers.

## The rules

This section was committed before a program of this count read a record. It does not change after that commit.

### Why a new count

[The second count of the Level 1 findings](level-1-findings-reproduction.md) replayed two simple rules, Q and T, on 396 stored runs.
Both rules often act on wrong work, and they do not hold on both kinds of task.
That page counts a stop of the run or of the work on a message. A block of facts stops nothing. So this page counts other measures, for each user message.

### The work state and the completion note

Part 3, section 3.11 of the plan has two tools. They are not the same:

- The **completion note** is a block in the final reply. It is for the user.
- The **work state** is a block of facts in the request to the model. It is for the model. It gives no instruction.

This page is about the work state. A sign that passes would be one more fact in it.
ATLAS ends no turn, holds no reply and adds no turn. That is true for this count and for each later test of it.

### Who wrote the rules, and what was known

- The plan session of this work wrote the signs, the measures and the pass rule. It knew the published totals of rules Q and T. It read no state of the hidden check.
- The build session wrote the programs. Before this commit, it read the page of the second count and the page of the [client evidence count](client-evidence-count.md).
  Thus it knew this published total of the Level 1 check: the hidden check passed at 281 of 541 requests with the state "passed", and at 21 of 21 after a test.
  Signs E1 and E3 use this state. So their result is partly known before the count.
- The build session read the program of the second count and the code that writes the records. It read no record.

### Inputs

Each program stops when the SHA-256 of a `runs.jsonl` file is different.

| Round | Arm | Kind of task | Runs | SHA-256 of `runs.jsonl` |
| --- | --- | --- | ---: | --- |
| [Level 1 check](level-1-check-results.md) | bare engine | first | 72 | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Level 1 check | endpoint | first | 72 | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| [Masking test](level-1-masking-check-results.md), arm a | bare engine | first | 72 | `9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df` |
| Masking test, arm b | endpoint | first | 72 | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| Masking test, arm c | endpoint | first | 72 | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |
| [Count on the new tasks](candidate-path-v1.md#result-of-the-count) | endpoint | new | 36 | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

The **first tasks** are the 24 first tasks of the development split. The **new tasks** are the 12 later tasks, which hold tests.

### Terms

The terms "run", "work request", "work call", "change", "withheld reply", "refused request" and "GPU seconds" have the meaning of [the second count](level-1-findings-reproduction.md#terms).

- A **message period** is the part of one client session from one typed user message to the next. A user row that the client writes itself starts no new period.
- A **quiet call** is a work call with a tool that is not a change.
- The **checked state** is the result of `CheckedState` in `services/proxy/internal/verifier/checked.go`. It reads only client messages.
- The **deciding run** of a changed file is the last check run that covers the file after its last change.

### The signs

The program `signs` reads each work request in its order, also a refused one. It uses only the messages that the endpoint sees in that request.
A sign **fires** at the first request of a period at which its condition is true. Only this first firing of the period counts.
The call that completes the sign is the last work call before that request.

| Sign | Name | Condition |
| --- | --- | --- |
| E1 | Checked | The checked state is "passed": each changed file has a passed run after its last change |
| E2 | Checked and quiet | E1 is true, and three or more quiet calls came after the last change |
| E3 | Strong check | E1 is true. Also, for each changed file, the deciding run is a test, or an earlier deciding run of that file failed in the same period |
| E4 | Adaptive quiet | Three or more quiet calls came after the last change. Their number is also larger than each earlier gap between two changes of the period |

- For E2 and E4, the program counts assistant rows with a tool call in the messages of the period. A call whose arguments are not a JSON object does not count.
  A row is a change when it calls `write` or `edit` with a path, also when the client reports an error for it.
- A **gap** is the number of quiet calls between two changes that follow each other. The calls before the first change are no gap.

The baselines are rules Q and T of the [second count](level-1-findings-reproduction.md#finding-3-after-the-work-is-correct), with their main reading.
They count the calls and the changes of each message period alone. Their code is the code of that count, with no change.

### Known limits of the checked state

- A Go file counts only when the command names the file. `go test ./...` covers no Go file.
- A client summary removes the earlier messages. After it, the program sees only the later changes, calls and results.
- "Passed" often means only that the program ran with no error.

### The measures

Each measure is given for each sign and each baseline, for each arm, and apart for the two kinds of task.
The **state** is the state of the hidden check after the call that completes the sign. A state with no verdict counts as not correct, and the page gives the number.

1. **Firings**: the number of periods, runs and different tasks in which the sign fires.
2. **Correct share**: the share of the firings at which the work meets each obligation of the messages sent so far. The number of firings on wrong work is beside it.
   The 95 % interval draws whole tasks with replacement, 10,000 times with a fixed seed, from the tasks in which the sign fires.
3. **Recoverable run**: the run was not delivered, the call limit or the token limit ended it, and the client had sent each message.
   The sign fires in the last period, before the last work call, and the whole hidden check passes at that time. The page splits these runs by the two limits.
4. **Run at risk**: the run was delivered, the sign fired in a period on work that was not correct by measure 2, and a later work call of that period is a change.
5. **Work after a correct firing**: the generated tokens and the GPU seconds of the later work calls of the same period, for the firings that are correct by measure 2.
   GPU seconds are the prompt time and the generation time that the engine reports.

Measures 3 to 5 are upper limits. A block of facts does not force the model to stop.

### The pass rule

A sign passes only if each line is true on both kinds of task. "First tasks" has the five arms together.

1. It fires in 10 or more periods, from four or more different tasks. If not, the verdict is "not decided: too few firings".
2. Its correct share is 0.80 or more, and it is higher than the share of rule Q and of rule T. A baseline that does not fire on a kind of task has no share there.
3. It has more recoverable runs than runs at risk.
4. In the endpoint arms, its recoverable runs come from four or more different tasks in total, with two or more tasks of each kind.
   This is the [count rule](../../../scripts/eval/README.md#registered-run-rules) for a live test.

The value 0.80 is a choice, not a measurement. The block gives the model a fact, so the fact must be true much more often than with the baselines.
If more than one sign passes, the page selects the sign with the largest difference between recoverable runs and runs at risk. A tie goes to the lower number.
If no sign passes, the result is "no sign found on these records", and no live test follows.
No sign and no threshold is added or changed after the comparison.

### The order of the work

1. This commit has the rules.
2. The program `signs` reads the records and writes one private file of firings. It does not read the fields
   `observed`, `grade`, `grader_state`, `check`, `outcome`, `check_reason`, `grade_reason`, `grade_output`, `reason`, `output`, `obligations_met` and `grader_errors`.
   Of a run it reads only the name and the request file. Of a request it reads only the number, the kind, the session, the messages and the existence of a reply.
3. A second commit has the SHA-256 of the programs and of the file of firings.
4. The program `compare` then joins the firings with the state of the hidden check, one time. It prints totals only.

## The run of the program `signs`

This section was committed before the program `compare` ran. Only the column with the SHA-256 of `signs` for each run was added after it.
The programs and the files of firings are private. They are in the folder `gf1221-end-of-work` on the development server.

| File | Contents | SHA-256 |
| --- | --- | --- |
| `signs` | The program that writes the firings of signs E1 to E4 | `a43100717d31ed3168a796fd38a31135c21f2b4b325f09026f6d9741bc6e85a4` |
| `signs_test.go` | Its source, a scratch test of the package `verifier` at commit `442cbb05` | `03129a4908f3963d63c7ae6e038ce135564e04dc53218da5ef7033a24a90888e` |
| `firings.jsonl` | Its output: 932 firings | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |
| `compare.py` | The program that joins the firings with the hidden check | `107a91623c94192dbeb259b78c7593ec8f104722e5746e6529363b67304c43d9` |
| `count.py` | The program of the second count, with no change. It has rules Q and T | `35f0583f212cf905bc192638e590a50d8292e24e92900d2b99802a1ffe579c8e` |

The program `signs` ran three times on 2026-12-17. Only the last file of firings goes into the comparison.

| Run | Start and end, UTC | Periods found | SHA-256 of `signs` | SHA-256 of the file of firings |
| --- | --- | ---: | --- | --- |
| 1 | 21:56:11 to 21:56:54 | 830 | `3023688ea3cdfd7463d10a517b25082a2c8b49a392b5c3b5deb6058877507a35` | `0c401e9188078ed96bf846360b46053869919ebe53566dd68c1ca35ee2b1dc17` |
| 2 | 21:58:14 to 21:58:57 | 521 | `dfa718c91afd2b623f7dbc3571e90439fdfe5a368dc0d3a749f8a98a091451af` | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |
| 3 | 21:59:28 to 22:00:12 | 506 | `a43100717d31ed3168a796fd38a31135c21f2b4b325f09026f6d9741bc6e85a4` | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |

- **Why three runs.** The client sent 506 messages in the 396 runs, so 506 periods is the correct number.
  Run 1 started a false period at each row of a client summary. Run 2 did so at the client's retry of a summary.
  That was an error against the rule that a row of the client starts no new period. No sign and no threshold changed.
- **How the error was found.** The number of periods was larger than the number of sent messages. No state of the hidden check was read.
  Run 3 stops if the number of periods of a run is not its number of sent messages. For this it also reads the field `messages_sent`.
- **The rows of the client.** The program gives `CheckedState` the three client rows of the present profile and four starts of summary rows.
  The second count uses the same rows. The code of `CheckedState` has no change.
- The self-checks of both programs pass on invented records. One record has two user messages, one has a row that the client wrote, and one has a client summary.

## Result

**No sign found on these records.** No sign passes on both kinds of task. So no live test follows, and no new work item.

The program `compare` ran one time, on 2026-12-17 from 22:00:29 to 22:01:39 UTC, after the commit `be880c9b`.
Its output has the SHA-256 `b564d9c1a893ddb64678f63065a628d0648f341780b0ad6da224721f4b94df93`.

| Sign | 1. Enough firings | 2. Correct share | 3. More recoverable runs than runs at risk | 4. Tasks for a live test | Verdict |
| --- | --- | --- | --- | --- | --- |
| E1, checked | no: 1 period on the new tasks | no: 0.631 on the first tasks | no: 0 and 0 on the new tasks | no: 7 first, 0 new | not decided: too few firings |
| E2, checked and quiet | no: 1 period on the new tasks | no: 0.629 on the first tasks | no: 0 and 0 on the new tasks | no: 5 first, 0 new | not decided: too few firings |
| E3, strong check | no: 1 period on the new tasks | yes, but from 1 firing on the new tasks | no: 0 recoverable runs | no: 0 and 0 | not decided: too few firings |
| E4, adaptive quiet | yes | no: 0.624 and 0.783 | yes | yes: 5 first, 3 new | does not pass |

### The two kinds of task

| Tasks | Sign | Periods (runs, tasks) | Correct share (95 % interval) | Firings on wrong work (tasks) | Recoverable runs (tasks) | Runs at risk (tasks) | Generated tokens after a correct firing | GPU seconds after a correct firing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | E1 | 328 (315, 24) | 0.631 (0.44 to 0.81) | 121 (14) | 31 (8) | 10 (6) | 589,408 (21.3 %) | 14,407 (21.6 %) |
| First | E2 | 256 (250, 19) | 0.629 (0.41 to 0.82) | 95 (12) | 26 (6) | 3 (2) | 452,711 (16.4 %) | 11,168 (16.8 %) |
| First | E3 | 36 (36, 11) | 0.833 (0.48 to 1.00) | 6 (3) | 0 (0) | 0 (0) | 18,157 (0.7 %) | 476 (0.7 %) |
| First | E4 | 263 (257, 19) | 0.624 (0.42 to 0.80) | 99 (12) | 26 (6) | 4 (3) | 458,235 (16.6 %) | 11,293 (17.0 %) |
| First | Q | 275 (267, 19) | 0.596 (0.39 to 0.77) | 111 (12) | 25 (6) | 5 (4) | 458,956 (16.6 %) | 11,310 (17.0 %) |
| First | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
| New | E1 | 1 (1, 1) | 1.000 (1.00 to 1.00) | 0 (0) | 0 (0) | 0 (0) | 314 (0.1 %) | 8 (0.1 %) |
| New | E2 | 1 (1, 1) | 1.000 (1.00 to 1.00) | 0 (0) | 0 (0) | 0 (0) | 249 (0.1 %) | 6 (0.1 %) |
| New | E3 | 1 (1, 1) | 1.000 (1.00 to 1.00) | 0 (0) | 0 (0) | 0 (0) | 314 (0.1 %) | 8 (0.1 %) |
| New | E4 | 46 (33, 12) | 0.783 (0.62 to 0.91) | 10 (7) | 5 (3) | 2 (2) | 51,284 (13.6 %) | 1,226 (13.8 %) |
| New | Q | 47 (34, 12) | 0.787 (0.62 to 0.91) | 10 (7) | 5 (3) | 2 (2) | 52,956 (14.0 %) | 1,264 (14.2 %) |
| New | T | 67 (30, 12) | 0.910 (0.79 to 1.00) | 6 (3) | 3 (2) | 0 (0) | 65,908 (17.5 %) | 1,565 (17.6 %) |

- The percentages are parts of all generated tokens and of all GPU seconds of the same runs.
- The token limit ended each recoverable run. The call limit ended none of them.
- Each state of the hidden check had a verdict.

### Gains

- E1 has recoverable runs in 31 of the 360 runs on the first tasks. E2 and E4 have 26. Rule Q has 25.
- E4 has 5 recoverable runs on the new tasks, the same number as rule Q.
- E3 is the most correct sign on the first tasks: 30 of 36 firings. It has no recoverable run.
- After a correct firing of E4, the model generated 16.6 % of all tokens on the first tasks and 13.6 % on the new tasks.

These numbers are upper limits. A block of facts does not force the model to stop.

### Regressions

- On the first tasks, E1, E2 and E4 fire on wrong work in more than one of three firings. A note that says "finished" would then be false.
- E1 has 10 runs at risk on the first tasks, E4 has 4 and E2 has 3. On the new tasks, E4 has 2.
- E4 is not better than rule Q on the new tasks: its share is 0.783, and the share of rule Q is 0.787. Rule T has 0.910 there.

### Uncertainty

- The intervals are wide, because the firings come from few tasks. On the first tasks, the interval of E4 is 0.42 to 0.80, and that of E3 is 0.48 to 1.00.
- The masking test has 8 tasks, and these tasks are also in the Level 1 check. So the five arms are not five independent samples.
- The verdict "not decided" of E1, E2 and E3 is about the new tasks. It does not say that these signs are wrong there.
- The rules were written after the totals of rules Q and T were known. A sign that passed here would still need a live test.
- The runs had no such block. This count cannot say what a model does when it reads one.

### Why the checked state seldom passes on the new tasks

The client of these 36 runs changed only Python files. After the first change, the runs had 106 commands with `pytest`. Only 6 of them name a changed file.
The checked state connects a run to a file by the name in the command. It does not connect a run of the whole test folder to the changed files.
At the end of the 84 periods, the checked state was "unchecked" in 72, "none" in 10, "failed" in 1 and "passed" in 1.
So the cause of the few firings is a missing connection, not a failed test. This small count was made after the comparison. It read no state of the hidden check.
The page does not test a different connection, because the rules permit no fifth sign after the comparison.

Rule T has no such connection. It fires in 67 periods on the new tasks. It never fires on the first tasks, because [those runs start no known test program](level-1-findings-reproduction.md).

### Rules Q and T, and the message of the firing

With the reading of the second count, the program gives its published totals again: rule Q fires in 268 runs on the first tasks and in 35 on the new tasks, and rule T in 0 and 30.
The firings on wrong work are also equal: 136 and 28 for rule Q, and 24 for rule T.

Many of these firings came before the client sent its last message. The whole check also tests the later messages, and it failed at each of these early firings.

| Rule | Tasks | Firings, whole run | On wrong work, whole check | Firings before the last user message | Of these, the work met each message sent so far |
| --- | --- | ---: | ---: | ---: | ---: |
| Q | first | 268 | 136 | 50 | 27 |
| Q | new | 35 | 28 | 24 | 18 |
| T | new | 30 | 24 | 23 | 22 |

The reading for each message changes two things: a rule can fire once for each message, and the work is compared only with the messages sent so far.
With it, the correct share of rule Q goes from 0.493 to 0.596 on the first tasks, and from 0.200 to 0.787 on the new tasks. The share of rule T goes from 0.200 to 0.910.
So most of the firings of rules Q and T on wrong work on the new tasks came from the reading, not from wrong work on the message.
This does not change the result of the second count. A stop of the whole run at these firings still loses the later messages.

### Each arm

The arm of the new tasks is the second part of the first table.

| Arm | Sign | Periods (runs, tasks) | Correct share (95 % interval) | Firings on wrong work (tasks) | Recoverable runs (tasks) | Runs at risk (tasks) | Generated tokens after a correct firing | GPU seconds after a correct firing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1, bare | E1 | 59 (57, 23) | 0.627 (0.46 to 0.79) | 22 (12) | 4 (4) | 4 (4) | 101,069 (17.0 %) | 2,403 (17.1 %) |
| Level 1, bare | E2 | 44 (43, 18) | 0.659 (0.45 to 0.85) | 15 (7) | 4 (4) | 1 (1) | 80,990 (13.6 %) | 1,940 (13.8 %) |
| Level 1, bare | E3 | 8 (8, 7) | 0.875 (0.57 to 1.00) | 1 (1) | 0 (0) | 0 (0) | 2,539 (0.4 %) | 62 (0.4 %) |
| Level 1, bare | E4 | 45 (44, 18) | 0.644 (0.43 to 0.85) | 16 (7) | 4 (4) | 1 (1) | 80,990 (13.6 %) | 1,940 (13.8 %) |
| Level 1, bare | Q | 49 (47, 19) | 0.592 (0.38 to 0.82) | 20 (8) | 4 (4) | 1 (1) | 80,990 (13.6 %) | 1,940 (13.8 %) |
| Level 1, bare | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
| Level 1, endpoint | E1 | 60 (59, 24) | 0.650 (0.48 to 0.82) | 21 (10) | 6 (5) | 0 (0) | 100,384 (16.2 %) | 2,536 (16.8 %) |
| Level 1, endpoint | E2 | 44 (44, 16) | 0.568 (0.37 to 0.77) | 19 (10) | 5 (4) | 0 (0) | 66,953 (10.8 %) | 1,763 (11.7 %) |
| Level 1, endpoint | E3 | 9 (9, 8) | 0.889 (0.62 to 1.00) | 1 (1) | 0 (0) | 0 (0) | 4,104 (0.7 %) | 95 (0.6 %) |
| Level 1, endpoint | E4 | 44 (44, 16) | 0.568 (0.37 to 0.77) | 19 (10) | 5 (4) | 0 (0) | 66,953 (10.8 %) | 1,763 (11.7 %) |
| Level 1, endpoint | Q | 45 (45, 16) | 0.533 (0.33 to 0.73) | 21 (10) | 5 (4) | 1 (1) | 66,953 (10.8 %) | 1,763 (11.7 %) |
| Level 1, endpoint | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
| Masking, bare | E1 | 68 (67, 8) | 0.647 (0.35 to 0.91) | 24 (5) | 3 (2) | 1 (1) | 122,933 (23.2 %) | 2,889 (23.0 %) |
| Masking, bare | E2 | 53 (52, 8) | 0.679 (0.38 to 1.00) | 17 (3) | 3 (2) | 0 (0) | 89,523 (16.9 %) | 2,106 (16.8 %) |
| Masking, bare | E3 | 6 (6, 2) | 1.000 (1.00 to 1.00) | 0 (0) | 0 (0) | 0 (0) | 5,796 (1.1 %) | 139 (1.1 %) |
| Masking, bare | E4 | 55 (54, 8) | 0.673 (0.38 to 0.93) | 18 (4) | 3 (2) | 0 (0) | 89,899 (17.0 %) | 2,117 (16.8 %) |
| Masking, bare | Q | 59 (58, 8) | 0.627 (0.34 to 0.89) | 22 (5) | 2 (2) | 0 (0) | 89,614 (16.9 %) | 2,111 (16.8 %) |
| Masking, bare | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
| Masking, on | E1 | 71 (67, 8) | 0.620 (0.39 to 0.82) | 27 (7) | 9 (5) | 3 (2) | 126,073 (24.8 %) | 3,250 (25.8 %) |
| Masking, on | E2 | 57 (56, 7) | 0.596 (0.38 to 0.80) | 23 (7) | 6 (3) | 1 (1) | 101,901 (20.0 %) | 2,647 (21.0 %) |
| Masking, on | E3 | 7 (7, 3) | 0.714 (0.00 to 1.00) | 2 (1) | 0 (0) | 0 (0) | 4,191 (0.8 %) | 142 (1.1 %) |
| Masking, on | E4 | 59 (58, 8) | 0.593 (0.38 to 0.78) | 24 (7) | 6 (3) | 1 (1) | 104,475 (20.6 %) | 2,704 (21.5 %) |
| Masking, on | Q | 60 (59, 8) | 0.600 (0.39 to 0.79) | 24 (7) | 6 (3) | 1 (1) | 105,481 (20.7 %) | 2,727 (21.6 %) |
| Masking, on | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
| Masking, off | E1 | 70 (65, 8) | 0.614 (0.38 to 0.82) | 27 (7) | 9 (4) | 2 (1) | 138,949 (27.1 %) | 3,330 (27.1 %) |
| Masking, off | E2 | 58 (55, 7) | 0.638 (0.40 to 0.85) | 21 (6) | 8 (3) | 1 (1) | 113,344 (22.1 %) | 2,712 (22.1 %) |
| Masking, off | E3 | 6 (6, 2) | 0.667 (0.00 to 1.00) | 2 (1) | 0 (0) | 0 (0) | 1,527 (0.3 %) | 38 (0.3 %) |
| Masking, off | E4 | 60 (57, 8) | 0.633 (0.40 to 0.84) | 22 (6) | 8 (3) | 2 (2) | 115,918 (22.6 %) | 2,769 (22.6 %) |
| Masking, off | Q | 62 (58, 8) | 0.613 (0.40 to 0.80) | 24 (7) | 8 (3) | 2 (2) | 115,918 (22.6 %) | 2,769 (22.6 %) |
| Masking, off | T | 0 | no share | 0 | 0 | 0 | 0 | 0 |
