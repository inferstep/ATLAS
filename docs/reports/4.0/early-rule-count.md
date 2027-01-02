# The early rule of the candidate step on stored changes

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-17. Issues #1192 and #1196. Part 3c, section 3c.8.

**Note of 2026-12-25:** the candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). Its code and its tests are under the tag `research/4.0/candidate-step`.
The program of this page, `scripts/research/early_rule_count.py`, and its test are under the tag `research/4.0/candidate-step` too.

**How often does the early rule fire? Rarely.** It fires on 8 of the 529 changes of the four inputs.
That is 1 of 138 in the Level 1 check, 2 of 135 with masking on, 1 of 126 with masking off and 4 of 130 in the new tasks.

**Is the change wrong then? Yes, in all 8 cases.** But most changes are wrong at that moment also when the rule does not fire.
Eight cases describe cases and show no rate.

**Can the early rule act on enough lost runs? No: N is 3, and the limit is 4.**
A test of the rule as it is could not show a gain. The result is one task below the limit.

No switch changes. `ATLAS_CANDIDATES` stays off, and V1 stays "Not tested". The [result](#result) has the numbers.

## Registration

This section was written before a program of this count read a private record. Its rules do not change after a total is seen.

### The question

The candidate step can act on a reply that no check at the client followed yet. The V3 service first reads that reply.
It asks the model for other candidates only when the reply is hard. This page calls that the **early rule**, and says that the rule fires.
[The candidate path](candidate-path-v1.md) defines a hard reply.

1. How often does the early rule fire on the changes of the stored runs?
2. Is the change wrong when the rule fires?
3. In how many tasks with a lost run could the early rule act?

The count makes no new run and no model call. It changes no rule, no threshold and no switch. `ATLAS_CANDIDATES` stays off.

### Inputs

The inputs are four folders with private records. A program stops when the SHA-256 of a `runs.jsonl` is different.

| Input | Name in the output | Runs | Tasks | SHA-256 of `runs.jsonl` |
| --- | --- | ---: | ---: | --- |
| [Level 1 check](level-1-check.md), endpoint arm B | `level1` | 72 | 24 | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| [Masking check](level-1-masking-check.md), arm B, masking on | `masking_on` | 72 | 8 of the 24 | `02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b` |
| [Masking check](level-1-masking-check.md), arm C, masking off | `masking_off` | 72 | the same 8 | `e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02` |
| [Count on the new tasks](candidate-path-v1.md), endpoint arm | `new_tasks` | 36 | 12 other | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |

The candidate step was off in all these runs.

### What was known before

- A replay of 2026-12-16 read the 72 endpoint runs of the Level 1 check. It made 123 V3 requests.
  Of these, 13 had a model call, and 1 of the 13 was for a first reply.
- The plan session saw the number of replies with a change: 138, 135, 126 and 130, in the order of the table.
  These numbers include the withheld replies. Of the 529 replies, 496 change a Python file.
- The plan session saw totals of the hidden-check states by request. It did not join them with the early rule.
- The build session printed the field names and the value types of one run of the Level 1 check.
  For the first four request records of that run, it also printed the fields `kind`, `withheld` and `call`.
- The build session read no value of the fields `check_reason`, `grade_reason` and `grade_output` of a run.
  It read no value of the fields `reason` and `output` of a request state.
- **The same runs gave the idea for this count and its numbers.** So the count is no independent proof.

Hypothesis before the count: the rule fires rarely, because most lost runs fail on the logic of valid code. No measurement shows this yet.

### Definitions

- **Change.** One call of the `write` or `edit` tool in a work reply that the client received.
  A refused or unfinished request has no reply, and a withheld reply did not reach the client. Both are left out, and the page gives their number.
  A reply that the stream reader of the endpoint cannot read is also left out, and the page gives its number.
- **First change.** The first change of a run. Each other change is a later change.
- **Lost run.** A run that `delivered()` in `scripts/eval/phase0_compare.py` does not count as delivered.
- **State after a change.** The field `grade` of the same work record. `scripts/eval/phase0_relay.py` writes it after the actions of the reply.
- **Wrong, main definition.** The field `outcome` of that state is not a pass. It covers only the user messages sent so far.
- **Wrong, second definition.** The field `check` of that state is not a pass. It covers all messages of the task.
- A change with no conclusive state is left out of the shares. The page gives its number.

Each change is in one group. For each input, the five groups add to its number of changes.

| Group | Meaning |
| --- | --- |
| a | The endpoint makes no V3 request |
| b | The endpoint makes a `turn` request, after a failed check at the client |
| c | The endpoint makes a `first_reply` request for a file that is not Python. The rule cannot fire |
| d | The endpoint makes a `first_reply` request for Python, and the reply is not hard |
| e | The reply is hard: **the rule fires** |

Each hard reply has one reason, the first in the order of the service:

1. **Lost top-level name.** The new text drops a top-level name that the file had.
2. **Parse check.** The new text is not valid Python.
3. **Known input or screen error.** An interactive program has a known error of its keyboard input or its screen output.
4. **Name check.** The new text uses a name that does not exist.

The service stops at the first reason. So a reply with two reasons counts only under the first one.

### How the programs count

1. `TestEarlyRuleReplay` in `services/proxy/internal/candidates/early_rule_replay_test.go` reads the stored streams with the endpoint's own code.
   It makes the V3 request of each change. It reads no state.
   The test stops when one reply holds two changes, because the endpoint has one more rule for that.
2. `scripts/research/early_rule_count.py rule` gives each `first_reply` request to the V3 service.
   Each model call is an error, so nothing reaches an engine. The rule fires when the service asks for a model call.
   The program stops when this disagrees with the reason that the service gives for its allocation.
   It runs one time. Its output is saved with its time and its SHA-256 before the next program reads a state.
3. `scripts/research/early_rule_count.py states` joins that output with the states and the ends of the runs. It prints only totals.

If a fault stops a program, this page names the fault and the commit of the correction.

### The deciding number

**N** is the number of different tasks with a lost run in which the rule fires on one or more changes.
The run must also have the status `ok`, and its hidden tests must fail at the end.
N uses the Level 1 check and the new tasks together: 108 runs of 36 tasks, with three runs for each task. The limit is 4.

- **N is less than 4.** The present early rule cannot act on enough lost runs. A test of the rule as it is could not show a gain.
- **N is 4 or more.** The early rule can act on enough lost runs. This does not show that the step repairs them.

In both cases no switch changes, no card is rented, and V1 stays "Not tested". Nothing is deleted, and no new board item follows.
The numbers go to the next plan for the first change.

Three more numbers decide nothing:

1. N over all 252 runs.
2. The tasks with any lost run in which the rule fires.
3. The tasks with a lost run in which one of the two forms, group b or group e, would ask for a model call.

### How the page shows the result

- The page shows each input apart, and first changes apart from later changes. The 24 first tasks and the 12 new tasks stay separate.
- A sum that adds a masking arm to the Level 1 check always has its parts beside it.
- The page gives three parts: what the rule finds, what it costs, and the uncertainty.
  The share of wrong changes over all changes is the baseline beside them.
- When the rule fires on fewer than 10 changes or in fewer than 4 tasks of an input, the page gives counts and no percentage for that input.
  Such counts describe cases and show no rate.

### Limits

- A wrong state after a first change can be a correct first step of a larger task.
- The count does not see a change that a shell command makes.
- The early rule reads only Python. The parse check uses the Python version that runs the count.
- N says where the step can act. It does not say what V3 would repair.
- The candidate step was off. A replaced reply would change the later requests of the run.

## Result

The registration and the two programs are commit `ca04dc8d1b6dc8435670003b65de3528b5c245e8`.
The first run of a program on a private record started later, on 2026-12-17 at 18:35:13 UTC. No fault stopped a program, and each program ran one time.

| Output, private with the records | Start (UTC) | SHA-256 |
| --- | --- | --- |
| The changes with their V3 requests | 18:35:13 | `dcf52925c2de1ba0065077281b12e294fc9c1d08419b21dc48a8d4045316a71e` |
| The groups and reasons, from `rule` | 18:35:59 | `cce1bc5b44a4b01c04a2011ac5c7edc45195e85cc1a7473228ed640cee689681` |
| The totals, from `states` | 18:36:08 | `6274186be2b043a083c1de2b071b60fb38f8397686a3420839db17fbcec6e80b` |

The count used Python 3.13.13.

### The changes and their groups

The numbers of changes are the same as those of the plan session: 138, 135, 126 and 130. No withheld reply held a change that the reader can read.

| Input | Changes | Runs with a change | Tasks | Left out: no reply | Left out: withheld | Left out: not readable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1 check | 138 | 70 of 72 | 24 | 22 | 10 | 0 |
| Masking on | 135 | 72 of 72 | 8 | 4 | 13 | 0 |
| Masking off | 126 | 71 of 72 | 8 | 6 | 11 | 0 |
| New tasks | 130 | 36 of 36 | 12 | 16 | 9 | 0 |

| Input | Changes | a, no request | b, after a failed check | c, not Python | d, not hard | e, the rule fires | Sum |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1 check | First | 7 | 0 | 0 | 63 | **0** | 70 |
| | Later | 8 | 12 | 0 | 47 | **1** | 68 |
| Masking on | First | 6 | 0 | 0 | 65 | **1** | 72 |
| | Later | 11 | 2 | 0 | 49 | **1** | 63 |
| Masking off | First | 6 | 0 | 0 | 65 | **0** | 71 |
| | Later | 10 | 1 | 0 | 43 | **1** | 55 |
| New tasks | First | 5 | 0 | 0 | 28 | **3** | 36 |
| | Later | 18 | 1 | 0 | 74 | **1** | 94 |

The 12 changes of group b and the 1 of group e agree with the replay of 2026-12-16: 13 requests with a model call, 1 of them for a first reply.

| Input | Changes | Lost top-level name | Parse check | Known input or screen error | Name check |
| --- | --- | ---: | ---: | ---: | ---: |
| Level 1 check | First | 0 | 0 | 0 | 0 |
| | Later | 1 | 0 | 0 | 0 |
| Masking on | First | 0 | 1 | 0 | 0 |
| | Later | 1 | 0 | 0 | 0 |
| Masking off | First | 0 | 0 | 0 | 0 |
| | Later | 1 | 0 | 0 | 0 |
| New tasks | First | 3 | 0 | 0 | 0 |
| | Later | 1 | 0 | 0 | 0 |

### What the rule finds

In no input does the rule fire on 10 changes or in 4 tasks. So this page gives counts and no percentage. The counts describe cases and show no rate.
A cell with two numbers gives the main definition of wrong first and the second definition after it. Each change has a conclusive state.

| Input | Changes | All | Wrong, all changes (baseline) | The rule fires | The rule fires, wrong | Wrong, and the rule does not fire |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Level 1 check | First | 70 | 48 / 48 | 0 | 0 / 0 | 48 / 48 |
| | Later | 68 | 32 / 34 | 1 | 1 / 1 | 31 / 33 |
| Masking on | First | 72 | 65 / 65 | 1 | 1 / 1 | 64 / 64 |
| | Later | 63 | 29 / 31 | 1 | 1 / 1 | 28 / 30 |
| Masking off | First | 71 | 64 / 64 | 0 | 0 / 0 | 64 / 64 |
| | Later | 55 | 21 / 25 | 1 | 1 / 1 | 20 / 24 |
| New tasks | First | 36 | 36 / 36 | 3 | 3 / 3 | 33 / 33 |
| | Later | 94 | 31 / 79 | 1 | 1 / 1 | 30 / 78 |

Each of the 36 first changes of the new tasks is wrong. So the three firings there do not show that the rule selects wrong changes.

### What it costs

The rule never fires on a change that is not wrong, by both definitions. So it would ask for no model call on correct work in these runs.
With only 8 firings, this does not show that the cost is zero in other runs.

Added on 2026-12-17, after the count: two of the 8 firings are in runs that were delivered at the end with the step off.
One is a later change with masking on, and one is a first change in the new tasks.
In these two runs, the step would use model calls, and the run succeeded without it. This is an observation and not a registered number.

### Uncertainty

| Input | The rule fires: changes | Runs | Tasks | Wrong without a firing, main definition: changes | Runs | Tasks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Level 1 check | 1 | 1 | 1 | 79 | 50 | 18 |
| Masking on | 2 | 2 | 2 | 92 | 65 | 8 |
| Masking off | 1 | 1 | 1 | 84 | 64 | 8 |
| New tasks | 4 | 4 | 2 | 63 | 35 | 12 |

Changes of the same run and runs of the same task are not independent. The masking arms use 8 of the 24 tasks of the Level 1 check again.
Three of the four firings in the new tasks are first changes of one task.

### The deciding number

| Number of different tasks | Level 1 check | Masking on | Masking off | New tasks | Level 1 check and new tasks | All four inputs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **N: a lost run with failed hidden tests in which the rule fires** | 1 | 1 | 1 | 2 | **3** | 5 |
| Any lost run in which the rule fires | 1 | 1 | 1 | 2 | 3 | 5 |
| Any lost run with a change of group b or group e | 3 | 3 | 2 | 2 | 5 | 7 |

Added on 2026-12-17, after the count: the four columns with the number of each input. They come from the saved output of `rule` and the four `runs.jsonl` files.
The masking arms use 8 of the 24 tasks of the Level 1 check again. So the four numbers of the last row do not add to 7.

The Level 1 check has 34 lost runs, and 24 of them have the status `ok` and failed hidden tests. The new tasks have 21 and 16.
Each masking arm has 35 and 25.

**Answer by the registered rule: N is less than 4.** The present early rule cannot act on enough lost runs. A test of the rule as it is could not show a gain.

### What this shows

- **Observations.** The rule fires on 8 of 529 changes: 7 for a lost top-level name and 1 for the parse check. All 8 changes are wrong.
  Most of the wrong changes get no firing.
- **Hypotheses.** The hypothesis before the count said that the rule fires rarely. The count agrees with that part.
  It does not test the reason, the logic of valid code, because it did not read why a hidden test failed.
  Some wrong first changes can be correct first steps of a larger task.
- **Established causes.** None. The count does not show why a change is wrong, and it does not show what V3 would repair.
