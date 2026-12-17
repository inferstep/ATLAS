# Signs that the work is finished

Date 2026-12-17. Issue #1191. Part 3a, section 3a.5. Part 3, section 3.11.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records of the development split. It was made after the totals of rules Q and T were known.**
It is not a registered test. It changes no registered rule and no published result.

The question: can the endpoint see in the messages of the client that the work is finished, on both kinds of task?
If it can, a short block of facts could tell the model so, and a later test could measure the gain.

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

This section was committed before the program `compare` ran.
The programs and the files of firings are private. They are in the folder `gf1221-end-of-work` on the development server.

| File | Contents | SHA-256 |
| --- | --- | --- |
| `signs` | The program that writes the firings of signs E1 to E4 | `a43100717d31ed3168a796fd38a31135c21f2b4b325f09026f6d9741bc6e85a4` |
| `signs_test.go` | Its source, a scratch test of the package `verifier` at commit `442cbb05` | `03129a4908f3963d63c7ae6e038ce135564e04dc53218da5ef7033a24a90888e` |
| `firings.jsonl` | Its output: 932 firings | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |
| `compare.py` | The program that joins the firings with the hidden check | `107a91623c94192dbeb259b78c7593ec8f104722e5746e6529363b67304c43d9` |
| `count.py` | The program of the second count, with no change. It has rules Q and T | `35f0583f212cf905bc192638e590a50d8292e24e92900d2b99802a1ffe579c8e` |

The program `signs` ran three times on 2026-12-17. Only the last file of firings goes into the comparison.

| Run | Start and end, UTC | Periods found | SHA-256 of the file of firings |
| --- | --- | ---: | --- |
| 1 | 21:56:11 to 21:56:54 | 830 | `0c401e9188078ed96bf846360b46053869919ebe53566dd68c1ca35ee2b1dc17` |
| 2 | 21:58:14 to 21:58:57 | 521 | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |
| 3 | 21:59:28 to 22:00:12 | 506 | `add33e55893f738d8b5d9f0c3ea88cd334a0260cb1bd68a46934e407f0b76af4` |

- **Why three runs.** The client sent 506 messages in the 396 runs, so 506 periods is the correct number.
  Run 1 started a false period at each row of a client summary. Run 2 did so at the client's retry of a summary.
  That was an error against the rule that a row of the client starts no new period. No sign and no threshold changed.
- **How the error was found.** The number of periods was larger than the number of sent messages. No state of the hidden check was read.
  Run 3 stops if the number of periods of a run is not its number of sent messages. For this it also reads the field `messages_sent`.
- **The rows of the client.** The program gives `CheckedState` the three client rows of the present profile and four starts of summary rows.
  The second count uses the same rows. The code of `CheckedState` has no change.
- The self-checks of both programs pass on invented records. One record has two user messages, one has a row that the client wrote, and one has a client summary.
