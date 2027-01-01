# The evidence chain round by loss class

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

This page searches for the cause of the result "No difference" in the
[integrated round of the evidence chain](integrated-round-evidence-chain.md).
In that round, `chain` delivered 201 of 300 runs, `level1` 198 and `bare` 190.
The registered consequence is a search for the cause by loss class ([issue #1771](https://github.com/inferstep/ATLAS/issues/1771)).

This page uses stored records only. No run is new.

**Answer.** The records do not establish a cause. They show where the chain does not reach:

- The chain acted in 299 of its 300 runs. But a check before the first claim is in 209 of its runs, and in 202 runs of `level1`.
- In 54 of the 76 false claims of `chain`, the last check was a test that passed.
- In 24 of 26 false claims that the author read, no check looked at the wrong part of the work.
- The ask of the chain stops after any test that ran, or after three shell commands since the last change. It does not ask which rule of the request the test covers.

The last point is a fact about the program. That it causes the lost runs is a hypothesis.
The page ends with [one experiment](#next-experiment) that can test it.

## Rules

The rules, the script and its test were in one commit before the first count by loss class.
The script is [evidence_chain_loss_classes.py](../../../scripts/research/evidence_chain_loss_classes.py).

### What the author knew before the rules

The author knew:

- the published totals of the round, and its table of the loss classes of `level1` against `chain`;
- the [design page](evidence-chain.md) with its earlier counts and replays;
- the code of the chain at the commit of the round (`44469154`), and the code of the private classifier;
- the text of the work item, which names the loss classes, the task groups and the 106 test results with no class;
- three unscored test pairs with seed 99, which are not in the 900 runs. The author used them to test the script.

The author had made no count by loss class of a check, an action or a repair.
The author had read no transcript of the 900 runs.

From the code, the author expected one reason for the results with no class.
The classifier reads a command only when it names a test program or a file with "test" in its name.
The rule for a test result also accepts other commands with an `assert` statement.

### Terms

The [design page](evidence-chain.md) defines a turn, an applied file change, a completion claim, a test result,
a collected test and a meaningful result. This page adds these terms:

- **Started check**: a test result in the transcript. A command whose result never came back does not count.
- **Before the first claim**: the test results of the run up to its first completion claim.
  A run with no claim has all its test results here. The column "No claim" counts these runs.
- **After the last change**: the test results after the last applied file change of the run.
  Only runs with an applied file change are in the denominator.
  A change that a shell command makes is not seen, as on the design page.
- **Failed test**: a test result with an exit status other than 0 that belongs to the test.
  Each other collected test counts as passed. So a hidden exit status counts as passed.
- **Action of the chain**: a block that the endpoint added, a repair that replaced a change, or a completion note.
  The model does not read the note. So the place of the first difference uses only the block and the replaced change.

### Loss classes and task groups

The loss classes are the classes of the registered calculation, in the same order. The first class that fits applies:

1. error: the harness or the grader has no result;
2. delivered;
3. correct work that a limit ended;
4. false claim: the client ended the run, and the hidden check fails;
5. limit on wrong work.

The task groups are the groups of the round: short, medium, long, session scripts,
tasks with a meaningful starting test and the others, older tasks and new tasks. A task can be in more than one group.

### The first difference of a pair

The script compares the two runs of a pair request by request. It compares the messages that the model read
and the reply that it wrote. It leaves out call identifiers, completion notes and the status lines of the endpoint.

- **At an action of the chain**: the first different reply answers a request with a block or a replaced change.
- **Before each action**: the first difference comes before the first request with a block or a replaced change.
- **Not decided**: the first difference comes after an action, but not in the reply to a request with an action.

This value gives a place, not a cause. Two runs with the same seed can also differ by chance.

### The reading form

The author reads each run of the 14 harmed and 17 recovered pairs of `chain` against `level1`.
The author also reads a sample of the false claims of `chain`: for each task with one, the run with the lowest seed.
The author knows the arm and the grade of each run during the reading. The form has these fields:

| Field | For | Permitted values |
| --- | --- | --- |
| Wrong part | each run that is not delivered | a stated rule of the request; an earlier behavior that must stay; a rule that the request does not state; unfinished work; not decided |
| Checks of the wrong part | each run that is not delivered | no check of it; a check with a wrong expected value; a check that showed the failure; not decided |
| Role of a replaced change | each run of `chain` | none replaced; it made the wrong part; it corrected the wrong part; it did neither; not decided |
| Link to an action | each pair | the deciding change follows from the text of a block or from a replaced change; it does not; not decided |

The deciding change is the change that makes the hidden check differ between the two runs.
"Follows from the text of a block" needs a sign in the record: the model names the block,
or its next action does what the block asks and `level1` did not do this action.

### When a cause is established

A cause is established only when one of these is true:

1. Runs from the same state, with and without only the named part, differ more than runs with no difference do.
2. The record shows each step from the part to the failure, and the program (not the model) made each step.

Two runs that differ between two arms are not enough. A larger share in one loss class is not enough.
The outcome of the hidden check can put a run in its class and also change what the run did.
Each other explanation is a hypothesis.

### Results with no class

The script gives the sign of the frozen test rule and the place of the test code for each test result with no class.
It then lets the classifier select each of these commands too, and counts the meaningful results again.
The classifier can read inline code, but it cannot find the code of a here-document or of a program with no test name.
So the second count is a lower limit. This page compares the meaningful results of the arms only when both counts agree.

## Records and runs of the script

- **Rules commit**: `8d96faed5cbc00da1eb8267741790be7aef85415`, 2026-12-25 at 18:12:06 UTC.
- **Amendment**: `38211c4cb55d813ad258d329b7f953fbf7e0fdc2`, 2026-12-25 at 18:13:41 UTC. It is the only change of the rules.
  The comparison of two runs now also leaves out the status lines of the endpoint. A status line can hold a time, so it can give a false first difference.
  The author had started the script at 18:12:10 UTC and stopped it after about one minute. It had written no output, so the author had seen no number.
- **First count**: from 18:13:43 to 18:28:56 UTC on 2026-12-25.
- **Script of the first count**: SHA-256 `bdf06abbc742dbdc3bc228a6a9f735afb8187d125a1b3087f64ee78cd432111c`.
- **Present script**: SHA-256 `100ab2bf8932efe5c72ee8f7cb2c7f37e3beb17f9f06d8727bcedfa2ccc9ce1a`, from commit `747f93e54e8e38df34f31e3e7545ad6b1e0c19d7`.
  After the count, the author gave each loss class one name in the code, because a code check asked for it. No rule changed.
- **Output**: SHA-256 `e3d3d35617711df1ae4d7985f4eea6781e8de46ff94ba8efec5dd5dd87d1df73`. A second run of the first script and a run of the present script gave the same output.
- **Records**: the check of all 8,426 files against the list of SHA-256 values of the round passed.
  This list has the SHA-256 `e87b4f4b64b7a54b4427ee2a17ddad1c89322788efbc95ec903427f5e66b3491`.
- **Classifier**: `coverage_v4.py` has the SHA-256 `7b93c78c77497360cd8e47ea3279d4fdaef2c9e3cad8f86a1dae28bf488ef371`.
  `classify_blind.py` has the SHA-256 `d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3`.

The script gives each published total that it compares: the five loss classes of each arm, the runs with a meaningful result,
the results with no class, the harmed and recovered pairs, and the 45 replaced repairs.

Some counts on this page are not in the committed script. The author wrote them after the first count. The text names each one as an extra count.

## Checks by loss class

Each arm has 300 runs.

| Loss class | `bare`: runs | no claim | `level1`: runs | no claim | `chain`: runs | no claim |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| error | 6 | 3 | 0 | 0 | 1 | 1 |
| delivered | 190 | 9 | 198 | 1 | 201 | 6 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 | 0 |
| false claim | 80 | 0 | 84 | 0 | 76 | 0 |
| limit on wrong work | 24 | 16 | 18 | 6 | 22 | 6 |
| all | 300 | 28 | 300 | 7 | 300 | 13 |

In the tables below, "before" is before the first claim, and "after" is after the last change.
The denominator of "after" is the number of runs with an applied file change.

**Runs with a started check.** The number of runs with a collected test is the same in each cell.

| Loss class | before: `bare` | `level1` | `chain` | after: `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| error | 3 of 6 | no run | 0 of 1 | 3 of 4 | no run | 0 of 1 |
| delivered | 140 of 190 | 138 of 198 | 147 of 201 | 126 of 190 | 128 of 198 | 134 of 201 |
| correct work that a limit ended | no run | no run | no run | no run | no run | no run |
| false claim | 52 of 80 | 55 of 84 | 54 of 76 | 48 of 80 | 49 of 84 | 52 of 76 |
| limit on wrong work | 8 of 24 | 9 of 18 | 8 of 22 | 5 of 21 | 5 of 18 | 6 of 22 |
| all | 203 of 300 | 202 of 300 | 209 of 300 | 182 of 295 | 182 of 300 | 192 of 300 |

**Runs with a meaningful result.** Do not compare the arms in this table. The chapter on [results with no class](#no-class) gives the reason.

| Loss class | before: `bare` | `level1` | `chain` | after: `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| error | 3 of 6 | no run | 0 of 1 | 1 of 4 | no run | 0 of 1 |
| delivered | 101 of 190 | 101 of 198 | 103 of 201 | 99 of 190 | 99 of 198 | 91 of 201 |
| correct work that a limit ended | no run | no run | no run | no run | no run | no run |
| false claim | 50 of 80 | 55 of 84 | 54 of 76 | 25 of 80 | 27 of 84 | 34 of 76 |
| limit on wrong work | 8 of 24 | 5 of 18 | 7 of 22 | 4 of 21 | 3 of 18 | 3 of 22 |
| all | 162 of 300 | 161 of 300 | 164 of 300 | 129 of 295 | 129 of 300 | 128 of 300 |

The model started a check before the first claim in 209 runs of `chain` and in 202 runs of `level1`. After the last change the numbers are 192 and 182.
These differences are small. They are a description, not a test.

## Checks by task group

A task can be in more than one group.

**Runs with a started check.** The number of runs with a collected test is the same in each cell.

| Task group | before: `bare` | `level1` | `chain` | after: `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| short | 28 of 40 | 25 of 40 | 34 of 40 | 24 of 38 | 17 of 40 | 31 of 40 |
| medium | 59 of 105 | 61 of 105 | 58 of 105 | 55 of 103 | 61 of 105 | 57 of 105 |
| long | 116 of 155 | 116 of 155 | 117 of 155 | 103 of 154 | 104 of 155 | 104 of 155 |
| session scripts | 70 of 90 | 71 of 90 | 72 of 90 | 58 of 89 | 59 of 90 | 61 of 90 |
| with a meaningful starting test | 147 of 150 | 148 of 150 | 147 of 150 | 131 of 149 | 138 of 150 | 139 of 150 |
| the others | 56 of 150 | 54 of 150 | 62 of 150 | 51 of 146 | 44 of 150 | 53 of 150 |
| older | 85 of 180 | 84 of 180 | 92 of 180 | 73 of 175 | 68 of 180 | 80 of 180 |
| new | 118 of 120 | 118 of 120 | 117 of 120 | 109 of 120 | 114 of 120 | 112 of 120 |

**Runs with a meaningful result.** Do not compare the arms in this table.

| Task group | before: `bare` | `level1` | `chain` | after: `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| short | 14 of 40 | 11 of 40 | 16 of 40 | 14 of 38 | 9 of 40 | 14 of 40 |
| medium | 49 of 105 | 48 of 105 | 47 of 105 | 46 of 103 | 48 of 105 | 46 of 105 |
| long | 99 of 155 | 102 of 155 | 101 of 155 | 69 of 154 | 72 of 155 | 68 of 155 |
| session scripts | 54 of 90 | 57 of 90 | 56 of 90 | 24 of 89 | 27 of 90 | 25 of 90 |
| with a meaningful starting test | 146 of 150 | 148 of 150 | 147 of 150 | 105 of 149 | 112 of 150 | 110 of 150 |
| the others | 16 of 150 | 13 of 150 | 17 of 150 | 24 of 146 | 17 of 150 | 18 of 150 |
| older | 45 of 180 | 43 of 180 | 47 of 180 | 40 of 175 | 34 of 180 | 33 of 180 |
| new | 117 of 120 | 118 of 120 | 117 of 120 | 89 of 120 | 95 of 120 | 95 of 120 |

Most of the extra checks of `chain` are in the short tasks: 31 of 40 runs after the last change, against 17 of 40 for `level1`.
In the tasks with a meaningful starting test, almost each run of each arm starts a check without the chain.

## Test results without a class

### No collected test

The published numbers are 185, 181 and 157 test results for `bare`, `level1` and `chain`. An extra count reads their text:

| Reason in the result text | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| a module was not found, so the tests did not load | 169 | 169 | 154 |
| another error during the load | 3 | 3 | 0 |
| no test found | 13 | 9 | 3 |

The usual command is `pytest` with no path to the project folder.
Each run with such a result has a collected test later: 153, 151 and 142 runs. So these results do not explain a lost run.

### No class

The classifier gave no class to 24, 17 and 106 test results. The script gives their forms:

| Sign of a test, and place of the test code | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| test command or `assert` in the command, inline code | 8 | 3 | 55 |
| report of a test in the output, file or program | 13 | 12 | 47 |
| expected value in the command, inline code | 1 | 2 | 2 |
| test command, file or program | 1 | 0 | 2 |
| report of a test in the output, inline code | 1 | 0 | 0 |

The reason is in the classifier. It reads a command only when the command names a test program or a file with "test" in its name.
It does not read `python3 -c` with `assert` statements, or a program that prints that its tests passed.

The chain makes this form more frequent. Its ask names "a command with assert statements that compare the result with the request".
In an extra count, 103 of the 106 results of `chain` come from a request with this ask. But the ask was also there for 515 of all 537 collected tests of `chain`.
So the difference between the arms, not the share of 103, is the sign that the ask causes the form.

**The meaningful count of `chain` is too low.** When the classifier selects each test, these are the runs with a meaningful result before the first claim:

| Count | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| published | 162 | 161 | 164 |
| the classifier selects each test | 162 | 163 | 171 |

The second count is a lower limit, because the classifier cannot find the code of each program.
The two counts do not agree. By the rule above, this page does not compare the meaningful results of the arms.

## Actions of the chain

A run can have more than one action.

| Runs of `chain` | Number | Block | Repair started | Replaced change | Completion note | None |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| error | 1 | 1 | 0 | 0 | 0 | 0 |
| delivered | 201 | 201 | 23 | 21 | 165 | 0 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 | 0 |
| false claim | 76 | 75 | 9 | 8 | 66 | 1 |
| limit on wrong work | 22 | 22 | 6 | 5 | 10 | 0 |

The hidden check before and after each of the 45 replaced repairs:

| Hidden check | Repairs |
| --- | ---: |
| failed before, passed after | 6 |
| passed before, failed after | 1 |
| passed both times | 23 |
| failed both times | 15 |
| not known | 0 |

The records hold one state before a request and one state after its actions. Two repairs of one request thus share the same two states.
Here the 45 repairs are in 45 different requests, so no two of them share a state.
But the state after a request also holds the other actions of that request.

## Last check before a false claim

This is the last test result of the run, also when a file change comes after it.

| Last check | `bare` | `level1` | `chain` |
| --- | ---: | ---: | ---: |
| no test command in the whole run | 27 | 29 | 22 |
| a test command with no collected test | 0 | 0 | 0 |
| a failed test | 1 | 0 | 0 |
| a passed test with no class | 2 | 0 | 6 |
| a passed test with a meaningful class | 29 | 31 | 35 |
| a passed test with another class | 21 | 24 | 13 |
| all | 80 | 84 | 76 |

A passed test came last in 52 of 80 false claims of `bare`, 55 of 84 of `level1` and 54 of 76 of `chain`.
So in most false claims, the model had run a test and the test had not shown the failure.
In 2 of these 54 runs of `chain`, no collected test came after the last change.

## The harmed and recovered pairs

### The first difference

| Pairs of `level1` and `chain` | At an action of the chain | Before each action | Not decided |
| --- | ---: | ---: | ---: |
| harmed (14) | 11 | 3 | 0 |
| recovered (17) | 14 | 3 | 0 |
| delivered in both arms (184) | 156 | 27 | 1 |
| delivered in no arm (85) | 74 | 10 | 1 |

This place shows no cause. The chain acted in almost all its runs, so most first differences are at an action.
The share is about the same in the pairs with the same outcome: 156 of 184 and 74 of 85.

Compare the number of different pairs too. `chain` against `level1` has 14 harmed and 17 recovered pairs.
`level1` against `bare` has 21 harmed and 29 recovered pairs, and no chain acts there.
In [an earlier measurement of chance](chance-rate-and-session-reach.md), 4 of 108 pairs of two equal passes had different outcomes.
That measurement used other tasks and equal arms, so its rate is not a limit for this round.
These records cannot tell how many of the 31 pairs differ by chance.

### The reading

The author alone read the 31 pairs and the sample of 26 false claims. Five runs of the sample are also harmed runs.
For a recovered pair, the first two fields describe the run of `level1`, because the run of `chain` is delivered.

| Field and value | Harmed (14) | Recovered (17) | Sample (26) |
| --- | ---: | ---: | ---: |
| **Wrong part**: a stated rule of the request | 5 | 9 | 19 |
| an earlier behavior that must stay | 3 | 2 | 1 |
| a rule that the request does not state | 0 | 0 | 4 |
| unfinished work | 5 | 6 | 2 |
| not decided | 1 | 0 | 0 |
| **Checks**: no check of the wrong part | 9 | 13 | 24 |
| a check with a wrong expected value | 4 | 2 | 2 |
| a check that showed the failure | 0 | 0 | 0 |
| not decided | 1 | 2 | 0 |
| **Replaced change**: none replaced | 10 | 14 | 23 |
| it made the wrong part | 1 | 0 | 0 |
| it corrected the wrong part | 0 | 1 | 0 |
| it did neither | 3 | 2 | 3 |
| **Link**: follows from an action of the chain | 4 | 0 | not used |
| does not follow | 8 | 12 | not used |
| not decided | 2 | 5 | not used |

The four harmed pairs with a link have two forms:

- In one pair, the model wrote a test with a wrong expected value. A repair then changed correct work to agree with that test.
- In three pairs of one task, the model wrote its own test, and it passed. This test ended the ask of the chain. The model did not run a failing test of the project.

In no recovered pair does the record show that the deciding change follows from the chain.
In one of them, a replaced change corrected the wrong part. But the hidden check still failed after that request, so the link is not decided.

## What the records show for each loss class

The classes are in the order of their size in `chain`.

### False claim: 76 runs

**Observations.**

- The last check was a passed test in 54 runs. The other 22 runs have no test command.
- In an extra count, 21 of these 22 runs had the ask at least one time. At the last request, 11 had the ask, 5 had a block with no ask, and 6 had no block.
- In the 5 runs with no ask, the log shows no test command after the last change. So the limit of three shell commands had ended the ask.
- In the 6 runs with no block, the last request holds a summary by the client.
- 75 runs had a block, 9 had a repair start and 66 had a completion note.
- In 24 of the 26 runs of the sample, no check looked at the wrong part. In 19, the wrong part is a stated rule of the request.
- Six runs of the sample miss the same kind of rule, which is in a file of the project. In all six, the model had read that file in its second or third request.
- In 3 runs of the sample, an output file was old: the model corrected the program and did not make the file again.
- In 4 runs of the sample, the request does not state the form of a value that the hidden check needs.

**Hypotheses.**

- The ask is too general. Any test ends it, so it does not lead the model to the rule that no check covers.
- The block is not there when it is needed. After a summary by the client, the block uses only the messages that the client still sends.
  This is [rule 7 of the block](evidence-chain.md#the-work-state-block). In an extra count, the last request of 114 of the 300 runs holds a summary.
  In 67 of them, no file change comes after the last user message, so the block has no change to report.
- The block names changed files, but it does not say that an output file is older than the program that makes it.
- The missed rule was no longer in the messages at the end of the run. The records of this page do not test this.

**Established causes.** None. The records do not show a cause for this class.
Three facts about the program are established, but not their effect on the outcome: any collected test ends the ask, [three shell commands since the last change](evidence-chain.md#the-request-for-a-relevant-test) also end it, and a summary can remove the facts of the block.

### Limit on wrong work: 22 runs

**Observations.**

- 8 runs started a check before the first claim, and 6 had one after the last change. Six runs made no claim.
- All 22 runs had a block, 6 had a repair start and 10 had a completion note.
- Three harmed pairs end in this class. In eight recovered pairs, the run of `level1` ends in this class.

**Hypotheses.** The work was not complete when the limit came, so an ask about a check at the end of the work comes too late.
The author did not read this class as a sample, so this hypothesis has little support.

**Established causes.** None. The records do not show a cause for this class.

### Error: 1 run

**Observations.** One run has no result of the grader or the harness. It had a block and made no claim.

**Hypotheses.** None. One run is too few.

**Established causes.** None. The records do not show a cause for this class.

### Correct work that a limit ended: 0 runs

There is no run in this class, so there is nothing to explain.

### The limit of the model

The records do not separate a limit of the model from the other explanations. This page does not name it as a cause.
In the six runs with the same missed rule, the model had received the rule. This excludes only one explanation: that the rule never came to the model.

## Defects

The author found no defect of the chain that the records connect to a lost run. The effect of a summary on the block is a documented limit of the design.

Two defects are outside the chain:

- The classifier does not read inline `assert` commands and test programs without "test" in their name. This makes the meaningful count too low, most of all for `chain`.
- Four requests of the private task suite do not state the form of a value that the hidden check needs. A correct reading of the request can then fail.

This item repairs neither of them. Each one gets its own work item.

## Next experiment

The page [Replay of an ask that names the rules of the request](rule-ask-replay.md) registers this experiment and gives its results. The outcome is Not passed, so the ask stays as it is.

**Question.** Does an ask that names the rules of the request lead the model to a rule that no check covers?

**Form.** A replay of single replies from the same stored states. This meets the first condition of [an established cause](#when-a-cause-is-established). It needs no new live round.

- **States**: the request before the last claim in stored runs of `level1`. For each task, one state of a false claim and one state of a delivered run, where the task has them. The registration sets the rule for this selection.
- **Before the replies**: a reader writes down the wrong part of each false claim.
- **Arms**, which differ only in the last message:
  1. the request as recorded;
  2. the request with the present block and its ask;
  3. the request with the block and a changed ask: compare the work with each rule of the request and of the files that it names, and check each rule that no test covers.
- **Seeds**: 1548001, 1548002 and 1548003. The author found no use of them in the repository. The author's search of the stored records did not end, so the registration must do it again.
- **Reading**: a reader who does not know the arm says if the reply checks or corrects the wrong part, or claims again. For a delivered state, the reader says if the reply starts a file change that is not needed.

**Result that changes the decision.** The unit is the task, and the registration sets the test and its limits before the first reply.

- Arm 3 reaches the wrong part in more tasks than arm 1 and arm 2, with no more unneeded changes: build the changed ask behind the switch of the chain, and register a live round.
- Each other result: do not change the ask. Do not try a further wording. Then the hypothesis about the ask has no support, and the effect of a summary is the next one to test.

**Stop rule.** One pass over the states with the three seeds. No state, seed or wording is added after the first reply.
Stop with no result when fewer than 20 tasks have a usable state of a false claim. In an extra count, `level1` has a false claim in 28 tasks.

A replay measures a reply, not a delivery. Its result cannot remove the chain under [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md).
This page gives no cost, because no record has the cost of the same kind of replay.

## Limits

- The splits on this page were not registered before the round. They have no test and no p value.
- The tasks are development tasks. A rule from these runs needs fresh runs before a decision.
- The author alone did the reading, and knew the arm and the grade of each run.
- The sample has the lowest seed of each task, so it does not have the weight of the 76 false claims.
- A hidden exit status counts as passed, so the number of failed tests can be too low.
- The private records stay on the test server. This page names no task and shows no task text.
