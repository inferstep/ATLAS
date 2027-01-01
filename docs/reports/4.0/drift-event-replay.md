# Drift event replay (experiment R1)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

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

The count ran on 2026-12-07 with Python 3.9, on the script of commit `7b887f3b`. It read 72, 72 and 72 runs.
4 calls have no recorded result.

**Decision: the drift event stays a count in the event log.** No code acts on it, and the corrective line gets no mechanism test in Phase 3.
Condition 1 is true and condition 2 is false. The rule needs the two conditions.

**Number 1.** 5 runs have a drift event, and 0 of them are delivered. 211 runs have no drift event, and 79 of them are delivered.
The difference of the delivery shares is 79 / 211 minus 0 / 5 = +0.374.
The lower bound of the two-sided 90 % Newcombe interval is +0.019. It is above zero, so condition 1 is true.
The lower bound of the 80 % interval is +0.124.

**Number 2.** 137 runs are not delivered, and 5 of them have a drift event. The share is 5 / 137 = 3.6 %.
It is below 10 %, so condition 2 is false.

**False alarms.** 0 delivered runs have a drift event.

The decision follows from the row "all runs" only. The rows for each arm and the row with path targets only do not decide.
"90 % lower" and "80 % lower" are the lower bounds of the difference. "Share" is the share of the not delivered runs that have a drift event.

| Runs | All | With event | Delivered | No event | Delivered | Difference | 90 % lower | 80 % lower | Not delivered | With event | Share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all runs | 216 | 5 | 0 | 211 | 79 | +0.374 | +0.019 | +0.124 | 137 | 5 | 0.036 |
| arm A | 72 | 1 | 0 | 71 | 29 | +0.408 | -0.327 | -0.217 | 43 | 1 | 0.023 |
| arm B | 72 | 1 | 0 | 71 | 23 | +0.324 | -0.411 | -0.301 | 49 | 1 | 0.020 |
| arm C | 72 | 3 | 0 | 69 | 27 | +0.391 | -0.092 | +0.030 | 45 | 3 | 0.067 |
| all runs, path targets only | 216 | 1 | 0 | 215 | 79 | +0.367 | -0.365 | -0.255 | 137 | 1 | 0.007 |

The tool calls in each class, for all runs and all targets:

| Count | Number |
|---|---|
| in task | 998 |
| in session | 1102 |
| discovered | 274 |
| new | 303 |
| no target | 40 |
| calls with no recorded result | 4 |
| drift events | 5 |

The 2,717 tool calls are the sum of the first five rows. Each of the 5 runs with a drift event has one event.
A call with no recorded result is in its class row too. The count has each call with no tool row in the next work request, and each call of the last request of a run.

What the numbers show, and what they do not show:

- Observed: the drift event is rare in these records. 5 of 216 runs have one.
- Observed: each run with a drift event failed. But with 5 runs, the lower bound is near zero, and the three arm rows do not show it alone.
- Not established: a cause. The limits below apply.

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
