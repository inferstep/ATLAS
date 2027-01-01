# A second count of the Level 1 findings

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-17.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored records, made after the results of the runs were known.**
It is not a registered test. It changes no registered rule and no published result.

On 2026-12-17 the lead session of the project owner counted 396 stored runs and wrote a private report with six findings.
One program made each number of that report. This page makes the key numbers again with a second program.

## The answer in short

The run ends agree in each class. Most other numbers agree after a small change of a definition. Five of the six findings need a correction.

| Finding | State |
| --- | --- |
| 1. How the runs end | **Reproduced** |
| 2. The endpoint is not less correct, it uses more counted tokens | **Reproduced with a correction.** The endpoint used 7 % more GPU time in the Level 1 check. In the masking test the difference is +0.2 % and -2.4 %, not 4 % to 12 % more |
| 3. The model continues after the work is correct | **Reproduced with a correction.** The share is 38 % to 43 % on the first tasks, not 27 % to 39 %. The harm of rule Q on the new tasks depends on what the stop ends |
| 4. The first change decides most runs | **Reproduced with a correction.** The report counts the state one reply too late. Right after the first change, 73 of 355 runs are correct, not 191 |
| 5. Cut replies use much GPU time | **Reproduced with a correction.** The report counts 119 cut work replies, and 12 of them are title calls. This page counts 107 |
| 6. Runs that a limit stops on wrong work | **Reproduced with a correction.** The repeats separate the runs on the first tasks only, not on the 12 new tasks |

No finding is "not reproduced". A later item uses the corrected numbers of this page, not the numbers of the report.
These numbers describe the counted runs only. A rule that comes from them needs new seeds.
This page recommends no mechanism and no stop rule.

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

## How independent this count is

| Step | Time (UTC) or identifier |
| --- | --- |
| Commit of the definitions | `13864c771364f022d2ed243afe2703c019b9aa15`, 2026-12-17 18:22:20 |
| First run of the program on the records | 2026-12-17 18:24:34 to 18:25:25 |
| SHA-256 of the program | `35f0583f212cf905bc192638e590a50d8292e24e92900d2b99802a1ffe579c8e` |
| SHA-256 of its first output | `856123e8413bdecd6fec943e2400e9571294003cb153c374ede585cfa01f7eb6` |
| First time that the session opened a program of the lead session | 2026-12-17 18:26:35 |
| Second run of the program | 2026-12-17 18:37, the same output SHA-256 |

- The session made the program before it read a program of the lead session. The program holds no number of the report.
- The session knew the numbers of the report when it wrote the definitions. So the count is independent in its program, not in its knowledge.
- Before the definitions, the session looked at names of fields and tools in records of trial runs. Those runs are not in the 396 runs.
- The program checks the SHA-256 of the six `runs.jsonl` files before it counts. It stops when one differs.
- The program has one output. Three more programs only test the causes of the differences.
- A review then found one wrong number in that output: the cut replies with reasoning only.
  The program leaves out a tool call whose arguments the limit cut. So it counts a reply with such a call as reasoning only.
- The program did not change. A small separate program, written after the review, counts these replies and the first changes again.
  Its SHA-256 is `5bce23f0ebbca124bc44e135a4b4cc972a9337c417606a7d2ecf7e4f61a9afff`. One more program tests the cause of a median.
- The programs and their outputs are private. They stay with the records.

The text under "Definitions" did not change after its commit.

## When the state of the hidden check is taken

The test program `scripts/eval/phase0_relay.py` takes the state in this way:

1. `arrive` copies the work folder when a request of the client arrives.
2. `observe` checks that copy. The result is the `observed` of this request: the state **before** its reply.
3. `observe` also writes the same result as the `grade` of the work request before it in the same session.
   So `grade` is the state **after** the actions of that reply.
4. `complete` checks the folder immediately when the reply has no action for the client, or when the relay withholds the reply.
5. `finish` gives each other work request with no `grade` the state of the final folder. It copies `grade` into the field `grader_state`.

The records agree with the code. The 396 runs have 5,319 pairs of consecutive work requests.
In 0 pairs, the `grade` of one request differs from the `observed` of the next one. No run was correct before its first reply.

**"In about one third of the cases".** The report says that the state already holds the effect of the reply in about one third of the cases.
The code and the records show that `grade` holds this effect in all cases.
The programs of the report read `grader_state` as the state before the reply. So they count each state one reply late.
The work becomes correct in 256 places. In 37 of them, the first reply makes it correct. In 54, only the reply itself has a file change, by the rule of the report.
These 91 places are 36 % of 256. This is probably the source of "one third" (hypothesis).
In most other places, the reply runs a shell command and the reply before it has the file change. The shell command then makes the result correct.

Of 5,652 work calls, 259 change the state of the hidden check. 157 of these calls have a shell command but no `write` and no `edit`.

## Results

"L1" is the Level 1 check, "M" is the masking test, and "on" and "off" are the two settings of masking. "New" is the count on the 12 new tasks.
The columns L1 and M are the 24 first tasks. The numbers of the report are in the rows "Report".

### Finding 1: how the runs end

| End of the run | Bare engine, first tasks | Endpoint, first tasks | Endpoint, new tasks |
| --- | ---: | ---: | ---: |
| Delivered | 86 | 112 | 15 |
| Correct work that a limit ended | 9 | 26 | 5 |
| False claim | 31 | 48 | 1 |
| Limit on wrong work | 15 | 26 | 15 |
| Error | 3 | 4 | 0 |
| Runs | 144 | 216 | 36 |

| Size | Arms | Runs | Delivered | Correct work, limit | False claim | Limit on wrong work | Error |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | bare | 33 | 30 | 1 | 0 | 1 | 1 |
| Short | endpoint | 42 | 39 | 1 | 0 | 1 | 1 |
| Medium | bare | 60 | 32 | 8 | 17 | 3 | 0 |
| Medium | endpoint | 96 | 38 | 23 | 30 | 4 | 1 |
| Long | bare | 51 | 24 | 0 | 14 | 11 | 2 |
| Long | endpoint | 78 | 35 | 2 | 18 | 21 | 2 |
| Medium, new tasks | endpoint | 12 | 4 | 5 | 0 | 3 | 0 |
| Long, new tasks | endpoint | 24 | 11 | 0 | 1 | 12 | 0 |

Each number that the report gives is equal. The report has no table by size for the new tasks.
One term of the report is not exact. It says that the client ends each delivered run. 12 of the 213 delivered runs stopped at the call limit, 5 of them on the new tasks.

### Finding 2: correct work, deliveries and GPU time

| | L1 bare | L1 endpoint | M bare | M on | M off | New |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Correct at the end | 50 | 45 | 45 | 47 | 46 | 20 |
| Delivered | 44 | 38 | 42 | 37 | 37 | 15 |
| GPU seconds for each run, all model calls | 195.6 | 209.2 | 174.6 | 174.9 | 170.5 | 247.2 |
| GPU seconds for each run, no title calls | 185.1 | 197.2 | 162.4 | 163.4 | 158.5 | 233.6 |
| Report | 186 | 208 | 164 | 176 | 171 | not given |
| Title calls | 72 | 74 | 72 | 72 | 73 | 38 |
| Model calls with no time record | 0 | 0 | 1 | 0 | 0 | 0 |
| Share of prompt tokens, all model calls | 93.8 % | 93.9 % | 94.6 % | 95.3 % | 95.1 % | 95.7 % |
| Prompt tokens that were not in the cache | 10.9 % | 17.3 % | 10.9 % | 17.9 % | 10.2 % | 7.8 % |

- No single rule for both arms gives the numbers of the report. Its programs leave out the title calls of the bare arms, and they keep the title calls of the endpoint arms.
- With the same rule in both arms, the endpoint used this GPU time against the bare engine of the same round:

| Endpoint arm | All model calls | No title calls | From the numbers of the report |
| --- | ---: | ---: | ---: |
| Level 1 check | +7.0 % | +6.5 % | +12 % |
| Masking test, masking on | +0.2 % | +0.6 % | +7 % |
| Masking test, masking off | -2.4 % | -2.4 % | +4 % |

- The fit over all six arms gives 0.100 seconds for 1,000 prompt tokens and 22.2 seconds for 1,000 generated tokens. With a constant it gives 0.092 and 22.2 seconds.
  In one arm, the first number is 0.067 to 0.144 and the second is 22.0 to 22.5. The report has about 0.1 and about 22.
- The first number is low because the engine has 82 % to 92 % of the prompt tokens in its cache.

### Finding 3: after the work is correct

| | L1 bare | L1 endpoint | M bare | M on | M off | New |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Runs that start wrong and end correct | 50 | 45 | 45 | 47 | 46 | 20 |
| Report | 37 | 33 | 41 | 43 | 42 | 20 |
| Generated tokens after the first correct call, with `grade` | 39.6 % | 40.1 % | 38.0 % | 39.4 % | 42.9 % | 7.0 % |
| The same, with `observed` | 34.5 % | 33.5 % | 35.3 % | 36.8 % | 40.3 % | 6.2 % |
| Report | 35 % | 27 % | 38 % | 36 % | 39 % | 5 % |
| Mean of the shares of the runs, with `grade` | 39.5 % | 39.4 % | 37.2 % | 39.0 % | 42.4 % | 6.5 % |
| Number of the first correct call, median | 4 | 4 | 5 | 5 | 5 | 15.5 |
| Work calls after it, median | 4 | 4 | 4 | 6 | 6 | 4 |

- With both times of the state, the range is 33.5 % to 42.9 % on the first tasks. On the new tasks it is 6.2 % to 7.0 %.
- On the first tasks, 37 % of the calls after the first correct call are shell commands and 29 % read. 23 % use no tool, 11 % change a file and 1 % use another tool.
- In the Level 1 check, 1 bare run and 2 endpoint runs lost correct work at some time. One run in each arm also ended wrong. No other run lost correct work.

**Rules Q and T** have their own section: [The replays of rules Q and T](#the-replays-of-rules-q-and-t).

### Finding 4: the first change

The table gives the state of the hidden check at three times. The last column is the definition of the report.

| | Before the reply (`observed`) | After the reply (`grade`) | One reply later, as in the report |
| --- | ---: | ---: | ---: |
| **First tasks: first change correct** | 0 of 355 | 73 of 355 | 191 of 355 |
| Short | 0 of 73 | 73 of 73 | 73 of 73 |
| Medium | 0 of 155 | 0 of 155 | 86 of 155 |
| Long | 0 of 127 | 0 of 127 | 32 of 127 |
| Bare engine | 0 of 142 | 32 of 142 | not in the report |
| Endpoint | 0 of 213 | 41 of 213 | not in the report |
| Delivered after a correct first change | 0 of 0 | 69 of 73 | 160 of 191 |
| Delivered after a wrong first change | 198 of 355 | 129 of 282 | 38 of 164 |
| Second change correct | 80 of 162 | 38 of 120 | 15 of 87 |
| Third change correct | 4 of 51 | 13 of 51 | 17 of 50 |
| **New tasks: first change correct** | 0 of 36 | 0 of 36 | 3 of 36 |
| Delivered after a correct first change | 0 of 0 | 0 of 0 | 2 of 3 |
| Delivered after a wrong first change | 15 of 36 | 15 of 36 | 13 of 33 |
| Second change correct | 0 of 32 | 0 of 32 | 2 of 32 |
| Third change correct | 0 of 25 | 5 of 25 | 6 of 25 |

- On the first tasks, 121 more first changes become correct by the reply after the first change. That reply is a shell command in all 121 runs.
  With this program, 194 of 355 runs are correct then (55 %). The interval over whole tasks is 35 % to 75 %, and 19 of the 24 tasks have one or more such runs.
  On the new tasks, 3 of 36 runs in 2 tasks are correct then. The interval is 0 % to 22 %.
- So the hidden check does not pass on a medium or long task before the client runs something after the first change.
  A check of the folder at the first change alone gives no correct work on these tasks. That does not show that the code is wrong.
- The second reading of the state, with only the obligations of the messages sent so far, gives the same first changes: 73 of 355 and 0 of 36.
  Later changes differ. On the first tasks, the second and third change are correct in 51 of 120 and 5 of 39 runs.
  On the new tasks, these numbers are 16 of 32 and 2 of 9.
- The program has a rule that the definitions do not give. A call whose arguments the limit cut is not a change, because the client did not run it.
  In 15 of the 355 runs, the first call of `write` or `edit` was cut: 8 short, 2 medium and 5 long runs.
  With the written definition, 65 of 355 first changes are correct. With the rule of the program, 73 are correct, as in the table.
  On the new tasks, no first call was cut.

The three seeds of one task:

| Set and arm | Tasks: all, none, some | Delivered | Best of 2 | Best of 3 | Correct at some time |
| --- | --- | ---: | ---: | ---: | ---: |
| Level 1, bare engine | 9, 5, 10 | 61 % | 70 % | 74 % | 71 % |
| Level 1, endpoint | 8, 7, 9 | 53 % | 61 % | 65 % | 64 % |
| New tasks, endpoint | 3, 3, 6 | 42 % | 53 % | 60 % | 56 % |

Each number is equal to the report. They are for tries that draw each time from the three seeds.
Two or three different seeds give 75 % and 79 % (bare engine), 65 % and 71 % (endpoint), and 58 % and 75 % (new tasks).

**Signals at the first change.**

- The size of the task separates the runs at each time of the state after the reply: 73 of 73, 0 of 155 and 0 of 127 with `grade`.
- With `grade`, no medium or long first change is correct. So no signal can separate the runs inside these sizes, also on the new tasks.
- One reply later, the halves by the length of the reasoning differ on long tasks: 4 of 64 against 29 of 63. On medium tasks they are 43 of 78 and 45 of 77.
  The report has 3 of 65 against 29 of 62, and 53 % against 58 %. The half with little reasoning holds runs of 8 long tasks, and the other half also. So the task can be the cause.
- The halves by the number of work calls before the first change are 21 of 73 and 12 of 54 on long tasks, one reply later.
  On medium tasks they are 45 of 79 and 43 of 76.
- The state of a check at a claim comes from the [client evidence count](client-evidence-count.md). This page does not count it again.

### Finding 5: cut replies

| | L1 bare | L1 endpoint | M, three arms | New |
| --- | ---: | ---: | ---: | ---: |
| Cut replies | 25 | 40 | 34 | 8 |
| Report | 25 | 41 | 42 | 11 |
| Work calls (requests with a reply) | 921 | 969 | 2,958 | 804 |
| All work requests with the refused ones (report) | 933 | 991 | 2,974 | 820 |
| Share of the work calls | 2.7 % | 4.1 % | 1.1 % | 1.0 % |
| Share of the generated tokens, all model calls | 17 % | 26 % | 7 % to 9 % | 9 % |
| Share of the generated tokens, no title calls | 18 % | 28 % | 8 % to 10 % | 9 % |
| Report | 18 % | 28 % | 8 % to 11 % | 10 % |
| Delivered, runs with a cut | 10 of 16 | 8 of 24 | 18 of 28 | 4 of 8 |
| Report | 10 of 16 | 8 of 25 | 24 of 38 | 6 of 10 |
| Delivered, runs with no cut | 34 of 56 | 30 of 48 | 98 of 188 | 11 of 28 |
| Report | 34 of 56 | 30 of 47 | 92 of 178 | 9 of 26 |

- Four cut replies of the arm with masking off are shorter than 4,096 tokens, because the token limit of the run left less room.
- The table counts cut model calls. On the first tasks, the 99 cut model calls are in 97 work calls.
  71 of these work calls hold reasoning only. 23 hold a tool call that the limit cut: 20 `write`, 2 `edit` and 1 `shell`. 3 hold text.
- On the new tasks, the 8 cut model calls are in 8 work calls. 7 hold reasoning only, and 1 holds a cut `write` call.
- The separate program of the review gives these numbers. The program of the report also gives 71 and 7 with reasoning only.

### Finding 6: runs that a limit ended on wrong work

| | L1 bare | L1 endpoint | M bare | M on | M off | New |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Runs | 10 | 15 | 5 | 5 | 6 | 15 |
| Work calls for each run, mean | 24.0 | 25.3 | 26.2 | 25.0 | 26.7 | 25.6 |
| Calls with a change | 10 % | 9 % | 11 % | 11 % | 10 % | 17 % |
| Calls that only read or list, by the tool | 53 % | 40 % | 44 % | 40 % | 44 % | 38 % |
| The same, with shell commands that only read or list | 67 % | 67 % | 66 % | 59 % | 62 % | 50 % |
| Exact repeats | 30 of 215 | 40 of 348 | 13 of 118 | 12 of 113 | 15 of 141 | 18 of 344 |
| Exact repeats, share | 14.0 % | 11.5 % | 11.0 % | 10.6 % | 10.6 % | 5.2 % |
| Exact repeats in delivered runs, share | 0.9 % | 3.6 % | 1.3 % | 4.3 % | 3.0 % | 6.6 % |

- The report gives about 25 calls, 10 % with a change and 39 % to 51 % that only read. It gives 10 % to 16 % repeats against 1 % to 5 %. These ranges are for the first tasks only.
- On the new tasks, delivered runs have as many repeats as the runs that a limit ended. There, a repeat is no sign of a lost run.
- The 41 runs of the first tasks come from 13 tasks, and the 15 runs of the new tasks come from 7 tasks.

## The replays of rules Q and T

A replay cannot show what the client does after a real stop. Each number has the state `grade`. A number in brackets is the number of different tasks behind it.

**Rule Q, the stop ends the run:**

| Arm | Delivered, real | With the rule | Recovered | Harmed | Fired | Fired on wrong work | GPU hours, real | With the rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| L1 bare | 44 | 45 | 4 (4) | 3 (2) | 47 (19) | 21 | 3.91 | 2.96 |
| L1 endpoint | 38 | 41 | 5 (4) | 2 (2) | 45 (16) | 25 | 4.18 | 3.14 |
| M bare | 42 | 39 | 2 (2) | 5 (1) | 58 (8) | 30 | 3.49 | 2.53 |
| M on | 37 | 39 | 6 (3) | 4 (2) | 60 (8) | 31 | 3.50 | 2.17 |
| M off | 37 | 40 | 8 (3) | 5 (2) | 58 (8) | 29 | 3.41 | 2.12 |
| New | 15 | 8 | 5 (3) | 12 (6) | 35 (12) | 28 | 2.47 | 1.22 |

**Rule Q, the stop ends only the work on that message:**

| Arm | Delivered, real | With the rule | Recovered | Harmed | Result not known | GPU hours, real | With the rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| L1 bare | 44 | 47 | 4 (4) | 1 (1) | 6 | 3.91 | 3.12 |
| L1 endpoint | 38 | 42 | 5 (4) | 1 (1) | 11 | 4.18 | 3.18 |
| M bare | 42 | 44 | 2 (2) | 0 | 3 | 3.49 | 2.62 |
| M on | 37 | 42 | 6 (3) | 1 (1) | 3 | 3.50 | 2.31 |
| M off | 37 | 44 | 8 (3) | 1 (1) | 4 | 3.41 | 2.22 |
| New | 15 | 19 | 5 (3) | 1 (1) | 5 | 2.47 | 2.00 |

**Rule T.** On the first tasks, no command starts a known test program, so the rule never fires.
With the second reading of a test command, it fires in 5 runs of each arm and changes no delivery.
On the new tasks, 112 commands start a test program and 87 of them give a clean result.

| New tasks | Delivered, real | With the rule | Recovered | Harmed | Fired | Fired on wrong work | Result not known | GPU hours, real | With the rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| The stop ends the run | 15 | 7 | 3 (2) | 11 (5) | 30 (12) | 24 | 0 | 2.47 | 1.33 |
| The stop ends the work on the message | 15 | 18 | 3 (2) | 0 | 30 (12) | 24 | 9 | 2.47 | 2.00 |

With `observed`, only these numbers change. On the new tasks, rule Q recovers 4 runs in place of 5.
So it gives 7 deliveries when the stop ends the run, and 18 when it ends the work on the message. It fires on wrong work one time more.

### Gains

- Rule Q recovers 25 runs of the first tasks, from 6 tasks. Their work was correct, and the run then ended with no delivery.
- Rule Q recovers 5 runs of the new tasks, from 3 tasks. Rule T recovers 3 of them, from 2 tasks.
- On the first tasks, rule Q uses 30 % less GPU time when the stop ends the run. It uses 27 % less when the stop ends the work on the message.
- On the new tasks, rule Q uses 51 % and 19 % less GPU time. Rule T uses 46 % and 19 % less.

### Regressions

- When the stop ends the run, rule Q harms 19 runs of the first tasks (4 tasks) and 12 runs of the new tasks (6 tasks).
  Rule T harms 11 runs of the new tasks, from 5 tasks.
- When the stop ends only the work on the message, rule Q harms 4 runs of the first tasks (3 tasks) and 1 run of the new tasks. Rule T harms no run.
- When the stop ends the run, rule Q fires on wrong work in 136 of 268 runs of the first tasks and in 28 of 35 runs of the new tasks.
  When it ends the work on the message, these numbers are 135 of 267 and 26 of 34. Rule T fires on wrong work in 24 of 30 runs.

### Uncertainty

| Rule and reading | Set | Change of the deliveries | Interval | Change of the GPU time, interval | Result not known |
| --- | --- | ---: | --- | --- | ---: |
| Q, ends the run | bare, first tasks, 144 runs | -2 | -19 to +10 | -32 % to -19 % | 0 |
| Q, ends the run | endpoint, first tasks, 216 runs | +8 | -18 to +34 | -41 % to -23 % | 0 |
| Q, ends the run | new tasks, 36 runs | -7 | -19 to +5 | -62 % to -37 % | 0 |
| Q, ends the message | bare, first tasks, 144 runs | +5 | 0 to +11 | -28 % to -16 % | 9 |
| Q, ends the message | endpoint, first tasks, 216 runs | +16 | -1 to +38 | -36 % to -22 % | 18 |
| Q, ends the message | new tasks, 36 runs | +4 | -1 to +10 | -25 % to -13 % | 5 |
| T, ends the run | new tasks, 36 runs | -8 | -19 to +2 | -61 % to -30 % | 0 |
| T, ends the message | new tasks, 36 runs | +3 | 0 to +8 | -26 % to -13 % | 9 |

- For the runs "result not known", the replay leaves out a call that changes a file. The table counts them with the states of the records, so the numbers of the second reading can be too high.
- Few tasks carry each number. The five arms of the first tasks share 24 tasks. The masking test uses 8 of them, selected because the endpoint lost on them.
- The intervals do not include the effect of a stop on the next steps of the client and the model.

## Each difference and its cause

A cause is **established** when the changed definition gives the number of the report exactly. Each other cause is a hypothesis.

| Number | Report | This page | Cause |
| --- | --- | --- | --- |
| GPU seconds for each run | 186, 208, 164, 176, 171 | 195.6, 209.2, 174.6, 174.9, 170.5 | **Established.** The report uses the time at the relay. It leaves out the title calls of the bare arms. In the endpoint arms, it adds each engine call to the request before it in the file, so 215 of 219 title calls stay in |
| GPU time of the endpoint | 4 % to 12 % more | +7.0 %, +0.2 %, -2.4 % | **Established.** The row above |
| Runs that start wrong and end correct | 37, 33, 41, 43, 42 | 50, 45, 45, 47, 46 | **Established.** The report takes the state after the first reply as the start. So 37 runs are missing in this column. Its shares do include them |
| Share after the first correct call | 35, 27, 38, 36, 39 and 5 % | 39.6, 40.1, 38.0, 39.4, 42.9 and 7.0 % | **Established.** A refused last request has no state. In 18 runs that end correct, this sets the share to zero. The join of the engine calls in the file order gives the rest |
| Calls after the first correct call | 45 % run, 22 % read, 12 % write | 37 %, 29 %, 11 % | Hypothesis. The report has only the bare arm of the masking test and includes the first correct call. That gives 45 %, 23 % and 12 % |
| Median number of the first correct call, new tasks | 16 | 15.5 | **Established.** The report counts the calls from zero. In 5 of the 20 runs, a refused last request has no state, and the report then takes the end of the run. The choice between the two middle values is not the cause: its rule gives 16 with each choice |
| Runs that lost correct work, Level 1 check | 1 and 1 | 1 and 2 | **Established.** The report counts only the runs that also end wrong |
| Rule Q, Level 1 endpoint | 40 delivered, 3 harmed | 41 delivered, 2 harmed | **Established.** The report also needs a correct state one reply after the stop. It lets the rule act only in runs with a verified result |
| Rule Q, GPU hours, real | 3.71, 4.16, 3.27, 3.52, 3.42, 2.48 | 3.91, 4.18, 3.49, 3.50, 3.41, 2.47 | **Established.** The cause of the GPU seconds |
| Rule Q, GPU hours with the rule | 2.76, 3.24, 2.30, 2.18, 2.12, 1.21 | 2.96, 3.14, 2.53, 2.17, 2.12, 1.22 | **Established** for five arms, by the cause of the GPU seconds. For the Level 1 endpoint it gives 3.29, not 3.24. Hypothesis: the report counts tool calls that a limit cut |
| Rule Q, less GPU time on the first tasks | 22 % to 38 % | 24 % to 38 % | Hypothesis. The 22 % is the Level 1 endpoint, see the row above |
| Rule T, clean results | 85 of 112 | 87 of 112 | **Established.** The report needs a word of success in the result. This page uses the exit code |
| Rule T, new tasks | 5 delivered, 26 of 30 on wrong work | 7 delivered, 24 of 30 | **Established.** The report also needs a correct state one reply after the stop |
| First change correct, first tasks | 191 of 355: 73, 86, 32 | 73 of 355: 73, 0, 0 | **Established.** The state one reply too late, and a file change that a limit cut counts as a change |
| Delivered after a correct and a wrong first change | 160 of 191, 38 of 164 | 69 of 73, 129 of 282 | **Established.** The row above |
| Second and third change, first tasks | 15 of 87, 17 of 50 | 38 of 120, 13 of 51 | **Established.** The same cause. The report also leaves out the 37 runs that are correct after the first reply |
| First to fifth change, new tasks | 3, 2, 6, 5, 1 | 0, 0, 5, 5, 1 | **Established.** The state one reply too late |
| Reasoning at the first change, long and medium tasks | 3 of 65 and 29 of 62; 53 % and 58 % | 0 of 64 and 0 of 63; 0 % and 0 % | **Established.** The state one reply too late |
| Cut replies | 41, 42, 11 | 40, 34, 8 | **Established.** The report adds an engine call to the request before it in the file. So cut title calls count as work replies |
| Deliveries of the runs with a cut | 8 of 25, 24 of 38, 6 of 10 | 8 of 24, 18 of 28, 4 of 8 | **Established.** The row above |
| Deliveries of the runs with no cut | 30 of 47, 92 of 178, 9 of 26 | 30 of 48, 98 of 188, 11 of 28 | **Established.** The same cause |
| Share of the replies, masking test and new tasks | 1.4 % and 1.3 % | 1.1 % and 1.0 % | **Established.** The same cause. It gives 42 of 2,974 and 11 of 820 |
| Share of the generated tokens, masking test and new tasks | 8 % to 11 % and 10 % | 8 % to 10 % and 9 % | **Established.** The same cause. It gives 8.39 %, 9.12 %, 10.92 % and 9.56 % |
| Calls that only read or list, first tasks | 51, 39, 39, 39 and 43 % | 53, 40, 44, 40 and 44 % | **Established.** The report also counts the refused requests. In the bare arm of the masking test, it has 6 runs in place of 5: it includes the run that ended with an error |
| Exact repeats | 10 % to 16 % against 1 % to 5 % | 10.6 % to 14.0 % against 0.9 % to 4.3 % | **Established.** The report leaves `write` and `edit` out of the tool calls, and it counts tool calls that a limit cut |
| Repeats on the new tasks | not given | 5.2 % against 6.6 % | The report leaves them out. Its own program gives 6 % against 8 % |
| Time of the state | "about one third" | all cases | Hypothesis, see [the section on the state](#when-the-state-of-the-hidden-check-is-taken) |

The published pages of the three rounds and this count agree: the deliveries, the final checks that pass, the model calls, the title calls and the tokens.

## Limits

- The count was made after the results were known. The runs describe themselves only. A rule that comes from them needs new seeds.
- The two programs read the same records. An error of the test program or of a hidden check is in both counts.
- The runs of one task are not independent. Compare the arms of different rounds with care: their tasks and seeds differ.
- All runs have one model file and one client. The candidate step was off in all runs.
- This page does not count these statements of the report again, because they come from published pages:
  the open failed checks, the state of a check at a claim, and the cut replies of the answer checker test.
- The session made the definitions with the report in view. So a wrong idea of the report can also be in the definitions.
