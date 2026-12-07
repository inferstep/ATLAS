# Drift event replay (experiment R1)

Experiment R1 asks: does a drift event predict a run that is not delivered?
A drift event is three requests in sequence that touch only targets with no relation to the task and to the session.
The ATLAS 4.0 plan keeps a corrective line after a drift event behind this experiment (Part 3b, section 3b.8).
The replay reads the recorded runs of the Phase 0 comparison P0-5 on a CPU. It uses no GPU and starts no model.

The design reference is Part 5, section 5.7. The issue is #1194.

## The decision rule

Part 5, section 5.7 gives the rule. This is its text, word for word:

> The corrective line after a drift event gets a mechanism test in Phase 3 only if two conditions are true:
> the runs with a drift event deliver less (the lower bound of the difference is above zero at level 0.10), and 10 % or more of the failed runs have a drift event.
> In each other case, the drift event stays a count in the event log, and no code acts on it.

The rule has two numbers:

- Number 1: the delivery share of the runs without a drift event minus the delivery share of the runs with one.
  The condition is true when the lower bound of the two-sided 90 % Newcombe interval of this difference is above zero.
- Number 2: the share of the not delivered runs that have a drift event. The condition is true at 10 % or more.

The report also gives the lower bound of the two-sided 80 % interval. That bound is the one-sided reading of "level 0.10".
The decision uses the 90 % bound.

## The definitions

The script is `scripts/research/drift_events.py`. This report and the script were committed with these definitions before the count.
The definitions did not change after the count.

**Run.** One row of `runs.jsonl` with its request file. A run is delivered when its status is `ok` and its grade is `pass`.
A run with the grade `unverified` counts as not delivered.

**Request.** One work request of the run for which the client got a reply. The script leaves out a refused request and a withheld reply,
as the shared loader of the Phase 0 records does. A request that is left out does not add to a sequence and does not end one.

**Task.** A user message starts a task. A row that the client wrote itself (a checkpoint, a summary request, a length notice) is no user message.

**Targets of a tool call.**

| Tool | Targets |
|---|---|
| `read`, `write`, `edit` | The `path`. |
| `grep`, `glob` | The `pattern`, the `include` and the `path`. |
| `shell` | Each word of the `command` that is no option and no shell operator. Python's `shlex` splits the command. An option is a word that starts with `-`. |
| `execute`, plain text | No target. |

A tool call with arguments that are not a JSON object has no target.

**Class of a target.** The first class that matches:

| Class | The target is in |
|---|---|
| In task | The user message of this task. |
| In session | The text of an earlier task: its user message, the targets of its calls and its tool results. Or the targets of an earlier call of this task. |
| Discovered | A tool result of an earlier call of this task. |
| New | None of the above. |

The Phase 0 runs have no task cards and no state table. Part 3b, section 3b.8 puts "a selected card or a row of the state table" in the class "in session".
The replay uses the text of the earlier tasks and the earlier targets of this task as a substitute.

**Match rule.** A path (the `path` of a tool) matches by its normalised form or by its last part.
Each other target is a word and matches as it is. A match is a whole-word match: the character before it and the character after it are not a letter, a digit or `_`.

**Class of a tool call.** The first class in the order of the table that one of its targets has. A call is `new` only when each of its targets is `new`.

**Drift event.** Three requests in sequence, each with one target or more and with only `new` targets.
A request with no target ends the sequence: a plain-text reply, an `execute` call, or a call with arguments that the script cannot read. A user message ends the sequence.
After an event the count starts again, so six such requests in sequence are two events.

**Result of a call.** The tool row with the identifier of the call in the next work request.
A call with no such row has an empty result. The script counts these calls and continues.

**Interval.** The Newcombe hybrid score interval of a difference of two shares, from the Wilson interval of each share.
The script uses `wilson` of `scripts/eval/report.py` with z = 1.645 for 90 % and z = 1.282 for 80 %.

**Path targets only.** A second count uses only the `path` targets. A `shell` call then has no target. This count does not decide.

## The data

The replay reads the 216 runs that the [report of the first round of P0-5](../p0-5-first-round.md) compares: 72 runs for each arm.
It leaves out the abandoned attempt. The private manifest of that report has the SHA-256 fingerprint
`acc4021baf1a240efef3c1d11ccfc0506db2f25142aa65816cd11dfd39ce7e11`.
The records stay private. This report gives counts only.

## The result

Not counted yet. A later commit adds the result.

## How to reproduce

Copy the folders `scripts/research` and `scripts/eval` of the repository to a temporary folder `SCRIPTS` on the evaluation server.
Use Python 3.9. The self-check needs no records:

```sh
python3.9 SCRIPTS/research/drift_events.py --self-check
```

Run the tables from the private evaluation folder, which has the three arm folders `A`, `B` and `C`:

```sh
python3.9 SCRIPTS/research/drift_events.py A B C
```

## Limits

- The replay shows a relation, not a cause (Part 5, section 5.7). A hard task can cause the drift and the failure.
  So R1 only decides if the Phase 3 test is worth its GPU time.
- The class "in session" uses a substitute for the task cards and the state table. The product can give a different class to a target.
- The runs are not independent. Each of the 24 tasks has three seeds and three arms. The interval reads the 216 runs as independent, so it is too narrow.
- A run with the grade `unverified` counts as not delivered. Its client, its model server or a local step broke.
- The use of relatedness as a rank among candidates has no test here.
- A word of a command is a loose target. A common word, for example the name of a program, is `new` only at its first use in a session.
