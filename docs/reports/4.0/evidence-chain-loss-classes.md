# The evidence chain round by loss class

This page searches for the cause of the result "No difference" in the
[integrated round of the evidence chain](integrated-round-evidence-chain.md).
In that round, `chain` delivered 201 of 300 runs, `level1` 198 and `bare` 190.
The registered consequence is a search for the cause by loss class ([issue #1771](https://github.com/inferstep/ATLAS/issues/1771)).

This page uses stored records only. No run is new.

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
