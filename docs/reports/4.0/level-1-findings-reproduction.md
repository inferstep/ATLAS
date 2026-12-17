# A second count of the Level 1 findings

Date 2026-12-17.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records, made after the results of the runs were known.**
It is not a registered test. It changes no registered rule and no published result.

On 2026-12-17 the lead session of the project owner counted 396 stored runs and wrote a private report with six findings.
One program made each number of that report. This page makes the key numbers again with a second program.

## Definitions

This section was committed before the second program read a record.
Its author had read the report with its numbers, but not the programs of the lead session.
Where the report has two possible readings, the first reading here is the main one. The program gives each reading.

### Inputs

| Round | Arm | Runs |
| --- | --- | ---: |
| [Level 1 check](level-1-check-results.md), 24 first tasks, 3 seeds | bare engine | 72 |
| Level 1 check | endpoint | 72 |
| [Masking test](level-1-masking-check-results.md), 8 of the first tasks, 9 seeds | bare engine | 72 |
| Masking test | endpoint, masking on | 72 |
| Masking test | endpoint, masking off | 72 |
| [Count on the 12 new tasks](candidate-path-v1.md#result-of-the-count), 3 seeds | endpoint | 36 |

The 24 first tasks and the 12 new tasks stay separate in each table.

### Terms

- A **run** is one task with one seed. The **hidden check** is the private test of a task.
- A **work request** is a request of the client that has tools. A **title request** is a request of the client that has no tools.
- A **refused request** is a request that the relay did not send on, because the run was at a limit.
- A **work call** is a work request with a reply. A **withheld reply** is a reply that the relay did not give to the client.
- A **model call** is a request to the engine with a reply. In the endpoint arms, the endpoint makes the model calls.
  The call numbers of the relay tell which model calls belong to which client request.
- The **generated tokens** of a work call are the generated tokens of its model calls.
- A **change** is a work call whose reply calls the tool `write` or `edit`. A withheld reply is not a change.
  A shell command can also change a file. The program counts the work calls where the state of the hidden check changes with no `write` and no `edit`.
- A **cut reply** is a model call of a work request that stopped at its limit of generated tokens. Second reading: only replies of 4,096 tokens or more.
- The **size** of a task is the group in the suite: short, medium or long.

### The state of the hidden check

- The state is **correct** when the whole hidden check passes.
- Second reading for the first change: the state is correct when the work meets each obligation of the messages that the client sent so far.
- Each work request has two records of the state: `observed` and `grade`. The main reading uses `grade`. The second reading uses `observed`.
  Each number that depends on the time of the state has both values.

### Finding 1: the end of a run

The program tests the five classes in this order:

1. **Error**: the test program gave the run no verified result.
2. **Delivered**: the run has the published grade "pass".
3. **Correct work that a limit ended**: the final hidden check passes, but the run is not delivered.
4. **False claim**: the client ended the run, and the final hidden check fails.
5. **Limit on wrong work**: each other run.

### Finding 2: correct work, deliveries and GPU time

- **Correct at the end**: the final hidden check passes, in a run of any class.
- **GPU seconds** of a model call: the prompt time plus the generation time that the engine reports in its reply.
  Reading 1 has all model calls. Reading 2 has no model calls of title requests. Each reading has the same rule in each arm.
- **The fit**: least squares of the GPU seconds on the prompt tokens and the generated tokens, for the model calls of work requests.
  Reading 1 has no constant. Reading 2 has a constant.
- **Share of prompt tokens**: the prompt tokens divided by the prompt tokens and the generated tokens, for all model calls.

### Finding 3: after the work is correct

- The count uses the runs whose work is wrong at the first work request and correct at the end.
- The **first correct call** is the first work call with a correct `grade`. In the second reading, it is the first work call with a correct `observed`.
- **The share**: the generated tokens of the work calls after the first correct call, divided by the generated tokens of all work calls.
  The sum over the runs comes before the division. The first correct call is not in the part after it.
  Second reading: the mean of the shares of the runs.
- A work call **loses** correct work when its `grade` is not correct and the `grade` of an earlier work call is correct.

**Rule Q.** The rule fires after the third work call with a tool that follows the last change, when no new change came.
A work call with no tool does not count, and it does not start the count again. The rule needs one change before it.

**Rule T.** The rule fires after a work call in which a test command gave a clean result, when at least one change came before the test command.
Second reading: no change is necessary before the test command.

- A **test command** is a shell command that starts a known test program, for example `pytest`, `python -m unittest`, `go test` or `npm test`.
  Second reading: also a command that runs a file with "test" in its name.
- A **clean result** is a result with no exit code other than 0. Second reading: the result also has no word of a failure.

Both rules have two readings for a run with more than one user message:

- **The stop ends the run.** The run is delivered when the state at the stop is correct and the client had sent each message.
- **The stop ends the work on that message.** The replay leaves out the other work calls of that message and continues with the next message.
  Here the rule counts the calls and the changes of each message alone.
  The records hold no folder for this case. So the program counts the runs in which a left out call changes a file. For these runs the result is not known.

For each rule and arm:

- A run in which the rule does not fire keeps its real result.
- **Recovered**: the run was not delivered, and it is delivered with the rule. **Harmed**: the opposite.
- **GPU hours**: the GPU seconds of all model calls that remain, with the title calls.

### Finding 4: the first change

- **First change correct**: the state of the first change is correct.
- **Second change**: the count uses the runs whose first change is wrong and that have a second change. The third change has the same rule.
- **Seeds of one task**: a task has all, none or some of its three seeds delivered.
- **Best of 2 and best of 3**: the chance that at least one of 2 or 3 tries is delivered, with a perfect chooser.
  Reading 1 draws each try from the three seeds again. Reading 2 draws different seeds.
- **Correct at some time**: one or more work calls of the run have a correct state, or the final state is correct.
- **Signals**: the program divides the runs of one size at the median of a number, and it gives the correct first changes of the two halves.
  The numbers are the characters of reasoning up to the first change, the characters of reasoning in the reply of the first change,
  and the number of work calls before the first change.

### Finding 5: cut replies

- **Share of replies**: the cut replies divided by the work calls. Second reading: divided by all work requests with the refused ones.
- **Share of tokens**: the generated tokens of the cut replies divided by the generated tokens of all model calls.
  Second reading: divided by the generated tokens of the model calls of work requests.

### Finding 6: what the calls do

- Each work call has one class, the first that applies: change, shell, only `read`, `glob` or `grep`, other tool, no tool.
  Second reading: a shell call whose commands only read or list files is also in the class "read or list".
- An **exact repeat** is a tool call with the same tool and the same arguments as an earlier tool call of the run, with no change between them.

### Uncertainty

The runs of one task are not independent. So each interval draws whole tasks with replacement, 10,000 times with a fixed seed.
It is the range from 2.5 % to 97.5 % of the draws.
