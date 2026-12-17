# The early rule of the candidate step on stored changes

Date 2026-12-17. Issues #1192 and #1196. Part 3c, section 3c.8.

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
