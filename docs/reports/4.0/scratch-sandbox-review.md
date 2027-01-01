# Review of the scratch sandbox

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-12. Issue #1151.
This review asks one question: must ATLAS 4.0 keep its own scratch sandbox, or can it use the execution evidence of the client?
The scratch sandbox is a container of ATLAS. It can run the code of a candidate before ATLAS delivers the candidate to the client.

The review compares three alternatives:

- **A. Keep.** The scratch sandbox runs a candidate before the delivery.
- **B. Client evidence only.** ATLAS has no environment that runs code. It reads the results that the client sends in later requests.
- **C. Optional client check.** ATLAS asks a client that supports it for an isolated check. ATLAS has no environment that runs code.
  The standard interface works without this check.

## Recommendation

**Choose alternative B: ATLAS 4.0 keeps no environment that runs code. A parse check that runs no code takes the place of the run.**

The reason is the registered [decision rule](#decision-rule):

- The run found a real fault in 14 of 277 files that parse. This is 5.1 %. The rule needs 10 %.
- The result is the same in the favorable and in the unfavorable reading.
- A parser found the large group of faults: 448 of 725 files do not parse. A parser does not run code.
- No valid stored result shows that a run before the delivery increases the number of complete tasks.

The decision is for the product only. The benchmark keeps its own image, because its grader must run code.
This review changes nothing. The owner of the project decides, and the [migration steps](#migration-steps) start after that.

In this report, an **observation** is a count or a fact in the code. An **established cause** has a direct proof. A **hypothesis** has no proof yet.

## Method of the replay

This section is the registration. Its commit comes before the script and before the first result.
The replay uses the central processing unit (CPU) of the development server only. Graphics processing unit (GPU) hours are 0.

### What the replay measures

The replay sends stored files of the model to the scratch sandbox. It counts the files that the sandbox refuses, and the reason for each refusal.
It compares each answer with the next hidden check of the task.
The hidden check is the test of the task. The model and the client do not see it.

### Inputs

- Arms A, B and C of the replacement round of experiment P0-5 of Phase 0, with 72 runs each.
- The calibration of Phase 0: 60 runs of arm A.

The records are on the private development split. They stay on the development server, and this report gives counts only.
The script prints a SHA-256 digest of each set.

### One unit

One unit is one `write` call in a model reply to a work request, with a path and a text. A work request is a request record of kind "work".
The end of the path gives the language: `.py` is Python, and `.js`, `.mjs` and `.cjs` are JavaScript.
The replay counts the writes of each other language, but it does not send them to the sandbox.
An `edit` call is not a unit.

### Steps for each unit

1. **Parse.** The Python of the sandbox image compiles the text and does not run it. This step applies to Python only.
2. **Syntax route.** The route `/syntax-check` gets the text and its file name.
3. **Run alone.** The route `/execute` gets the text with no other file.
4. **Run with the transcript files.** The route `/execute` gets the text and the last known text of each project file.
   The text comes from the successful `write`, `read` and `edit` results that the client sent up to this request.
   A shell command can change a file with no such result, so a text can be old. The replay then uses the old text.
5. **Grade.** The grade is the hidden check at the next work request of the run. With no next request, the grade is missing.
   The grade is also missing when the relay withheld the reply, because the client then did not get the file.
6. **Later client result.** The replay looks for the first later client result that names the base name of the file and the same error type.
   It counts the requests from the write to that result.

Steps 3 and 4 use the values of the V3 service: a time limit of 15 seconds and no standard input.
The V3 service is the part of ATLAS that makes and checks candidates.

A file **parses** when the route `/syntax-check` accepts it. This check runs no code of the file.

### Groups of refusals

A refusal is an `/execute` answer with no success for a file that parses. The script reads only the outcome and the error text.
It gives the first class of this list that applies.

| Class | Sign | Group |
|---|---|---|
| Time limit | The resource limit of time, memory, processes or output stopped the run. | Open |
| No standard input or argument | The file reads standard input, or it stops with a usage message for its arguments. | Environment |
| Missing project file | A module or a file of the project is not there. It also applies to a relative import. | Environment |
| Missing dependency | A module is not in the standard library, and no path of the run has its name. | Open |
| Wrong runtime | No screen, terminal, browser object, test runner, network, environment variable or write permission. | Environment |
| Other project file | The error is in another project file, or that file does not hold an imported name. | Open |
| Fault of the candidate | Any other error with a type. | Fault |
| No reason | The answer has no error type. | Open |

"Open" means that the error text alone does not tell if the candidate is wrong.
The client of Phase 0 ran on the same image as the sandbox. So a missing dependency was also missing at that client. At another client it can be there.

### Limits of each number

A failed hidden check does not prove that one file is wrong, because it checks the complete folder after the request.
A passed hidden check shows that the file was sufficient for the task. So each number has a lower and an upper limit.

| Number | Lower limit | Upper limit |
|---|---|---|
| Real faults | Group "fault", and the next hidden check failed | Groups "fault" and "open", and the next hidden check did not pass |
| False refusals | The next hidden check passed | The lower limit, and each other refusal of the groups "environment" and "open" |

### Decision rule

The rule applies to the Python and JavaScript files that parse, in the run with the transcript files. The four sets count together.
The report also gives the numbers for each set, for each language and for the run alone.

The execution step earns a further test only if the two conditions are true:

1. It finds a real fault in 1 or more of 10 files that parse.
2. Its real faults are more than its false refusals.

The replay applies the rule two times. The favorable reading uses the upper limit of the real faults and the lower limit of the false refusals.
The unfavorable reading uses the lower limit of the real faults and the upper limit of the false refusals.

- If the favorable reading fails, the report recommends alternative B with a parse check that runs no code.
- If the unfavorable reading passes, the report proposes one experiment: V3 experiment V1 with the execution step on and off.
- If only the favorable reading passes, the replay does not decide. The report says so, and it gives the smallest experiment that can decide.

This is the rule of the approved plan. The two readings are an addition, because a grade belongs to a folder and not to a file.

### Conduct

- One container runs the sandbox image that is on the server. Its files in `/app` must be equal to `services/sandbox` of the checked commit.
- The container has no network, no mount, no credentials, a read-only file system, no capabilities and a limit of two CPU cores.
  The script sends each text through the standard input of a process in the container.
- The replay runs only when no GPU booking and no registered run is active.
- The replay runs one time. If an error in the script makes a second run necessary, the report tells the error and the change.
- The script keeps a private result file on the server. It holds no text of a file, a message or an error.

## Results of the replay

The replay ran on 2026-12-12 from 08:12 to 08:14 UTC. No booking and no registered run was active.

- Sandbox image: `ghcr.io/inferstep/atlas-sandbox:sha-d6be513`, ID `sha256:01188b86bb84c39348da5f456d1dd2ae12fd659a0efbb215d6e2daa50ce109a1`.
  Its eight Python files are equal to `services/sandbox` at commit `d6be5137`, the base of this review.
- The private result file has the SHA-256 digest `b74d09d0e14a7821e01fc071027f25b0da5d23ddb92af175dfaa327dfac720d3`.

**The replay had two starts.** A separate program looked for GPU bookings. It found its own process and stopped the first start after 33 files.
Nobody read these 33 results before the second start. The second start was complete, with the same script and a correct search.
After the run, one line of the script changed: the tables now also give the number of runs with a real fault. The other lines of the tables stayed the same.
The code analysis of the pull request then asked for three more changes: in two text patterns and in one condition.
The old and the new script read the same 735 writes from the 276 runs, and the tables are the same. So there was no second replay.
A short third container then ran the files with a real fault again, only to put the undefined names into groups. It changed no count.

### Files

| Set | Python | JavaScript | Other, not sent | Do not parse | Parse |
|---|---|---|---|---|---|
| A | 183 | 7 | 2 | 116 | 74 |
| B | 203 | 4 | 4 | 142 | 65 |
| C | 149 | 6 | 3 | 72 | 83 |
| Calibration | 171 | 2 | 1 | 118 | 55 |
| **All** | **706** | **19** | **10** | **448** | **277** |

The plan of this review counted 706 Python writes, and 438 of them did not parse. The replay gives the same two numbers.
The plan used Python 3.9, and the sandbox image has Python 3.13. So the version of the parser is not a cause of these errors.
The other 10 files that do not parse are JavaScript. The parser and the route `/syntax-check` agreed for each Python file.

### Answers for the 277 files that parse

| Answer of the run | With the transcript files | Alone |
|---|---|---|
| Accepted, and the next hidden check passed | 91 | 87 |
| **Accepted, and the next hidden check failed** | **156** | **104** |
| Refused: real fault (the next hidden check failed) | 14 | 2 |
| Refused: fault in the error text, but the next hidden check passed | 4 | 4 |
| Refused: missing project file | 12 | 80 |
| Refused: missing dependency, wrong runtime, no standard input, time limit or other | 0 | 0 |

### The decision rule

| Reading | Real faults | False refusals | 1 of 10 files? | More real than false? | Result |
|---|---|---|---|---|---|
| Favorable | 14 of 277 (5.1 %) | 4 | No | Yes | Fails |
| Unfavorable | 14 of 277 (5.1 %) | 16 | No | No | Fails |

The favorable reading fails, so the rule gives alternative B with a parse check.

| Group | Parse | Real faults | False refusals, lower to upper |
|---|---|---|---|
| A | 74 | 3 (4.1 %) | 2 to 5 |
| B | 65 | 1 (1.5 %) | 2 to 4 |
| C | 83 | 9 (10.8 %) | 0 to 7 |
| Calibration | 55 | 1 (1.8 %) | 0 to 0 |
| Python | 268 | 7 (2.6 %) | 4 to 15 |
| JavaScript | 9 | 7 (77.8 %) | 0 to 1 |

**Set C alone passes the registered rule (9 of 83 files, and 9 real faults against 0 to 7 false refusals). JavaScript alone passes it also (7 of 9 files, and 7 against 0 to 1).** The rule was registered for the four sets together, so the result does not change.
They are small, and the faults are not independent: the 14 real faults come from 8 runs. In set C, one run wrote the same JavaScript file five times.
V3 also does not run JavaScript today. It sends JavaScript to the syntax route only (`services/v3-service/run_steps.py:1092`).
But set C uses the compiled prompt, so this is the most important uncertainty of the review. The [smallest experiment](#the-smallest-experiment) looks at it again.

### The real faults

- **Observation:** 12 of the 14 real faults are a name with no definition (5 in Python, 7 in JavaScript). The other two are one `KeyError` and one `AttributeError`.
- **Observation:** none of the 12 names is a usual name of a runtime, such as `require` or `document`. So the runtime of the sandbox is not the cause.
  For 6 of the 12, the name is in another project file. **Hypothesis:** an import is missing there.
- **Observation:** a later client result named 8 of the 14, with the file and the error type. It came after 2 requests (4 times), 3 requests (1), 4 requests (2) or 5 requests (1).
- **Observation:** a later client result also named 184 of the 448 files that do not parse. The earliest came after 2 requests (96 times).
- **Hypothesis:** a check that reads the names of a file and does not run it can find many of these 12 faults. In Python, `_structural_veto` (`services/v3-service/vetoes.py`) already finds unresolved direct calls and runs nothing, but it does not read JavaScript, and nobody measured how many of the 5 undefined Python names it finds. This report does not recommend to build a new check now.

## Question 1: which V3 stages need a run before the delivery?

V3 is the pipeline that makes, checks, selects and repairs candidates. Its service is `services/v3-service`.
The table has one row for each stage. Each "run" is an execution of the code of a candidate before the delivery.

| V3 stage | Run before the delivery | Check that runs no code | Client evidence | Semantic ranking | Code |
|---|---|---|---|---|---|
| Probe (the first reply) | Not needed. The gate can be a parse check. | Sufficient for the gate | Later: the result of the delivered reply | A score decides the early exit | `run_steps.py:135`, `run_steps.py:303` |
| Self-tests | **Needed.** The stage is a run of generated cases. | Cannot replace it | Cannot replace it | Not applicable | `run_steps.py:1197`, `candidate_cases.py:387` |
| Scoring and early exit | Not used | Uses the result of the gates | Not used | **Needed** | `run_steps.py:415` |
| Number of candidates | Not used | Not used | Can use it: the number of failed checks of the turn | Uses a score today | `run_steps.py:519`, `stages/cxgx_gate.py:251` |
| PlanSearch (different plans for one task) | Not used | Not used | Can use it: the failed code and its error go into the prompt | Not used | `stages/plan_search.py:451`, `run_steps.py:455` |
| DivSampling (different prompts for one task) | Not used | Not used | Can use it, in the same way | Not used | `stages/div_sampling.py:246`, `run_steps.py:455` |
| Sandbox test | **Used for one group only:** Python that V3 does not class as interactive | The only check today for each other language and for interactive Python | Later: the result of the delivered reply | Not used | `run_steps.py:1074` to `1109` |
| Import comparison and build command | **Needed.** The two run code of the project. | Cannot replace it | Replaces it later: the client runs the build and the tests | Not used | `run_steps.py:1131`, `runtime_verification.py` |
| Agreement of candidates | **Needed when no candidate passed and generated test cases exist.** Runs the candidates on generated inputs and can affect the selection. | Cannot replace it | Cannot replace it | Not applicable | `candidate_cases.py` (`_consensus_winners`), `run_steps.py` (`_agree_by_consensus`) |
| Vetoes | Not used | The three vetoes read the code only; `_structural_veto` already finds unresolved direct calls in Python and runs nothing | Not used | One veto uses a score | `vetoes.py:43`, `95`, `174` |
| Selection | Not used. It ranks the candidates that stay. | Not used | Cannot rank candidates that the client did not see | **Needed** | `stages/candidate_selection.py:146` |
| PR-CoT repair (analysis and repair of one failed candidate) | Not needed. It needs an error text. | Gives a text for a parse error | Gives the text of a real error | Not used | `stages/pr_cot.py:216`, `run_steps.py:447`, `962` |
| Refinement Loop | **Needs a check for each iteration.** Today this check is the run. | Can be the check, but it finds parse errors only | Gives the first errors of the loop | Not used | `stages/refinement_loop.py:255`, `365` |
| Budget Forcing (the limit of thinking tokens) | Not used | Not used | Can use the number of failed checks | Uses a score today | `stages/budget_forcing.py:129` |

The paths without a folder are in `services/v3-service`.

**Observations.**

- Four parts need a run: the self-tests, the agreement of candidates, the import comparison with the build command, and the sandbox test of one Python group.
  The Refinement Loop needs a check, and the check can be a different function.
- A run is already the exception. V3 does not run a candidate in another language, and it does not run an interactive Python candidate.
  A word such as "flask", "game" or "cli tool" in the task makes the task interactive (`scoring.py:404`).
- The self-tests cannot refuse a candidate. In one measured pool, 21 of 36 generated answers were not equal to the reference of the task (`candidate_cases.py:175`).
- The switch `sandbox_selection` controls the syntax check, the run, the vetoes and the selection together (`pipeline.py:406`).
  No switch controls the run alone.
- V3 already parses Python in its own process and does not run it (`node_splice.py:47`, `edit_checks.py:19`, `scoring.py:623`).
  Its dependencies include tree-sitter, a parser for other languages.

**Semantic ranking has no approved signal now.** The turn verifier was the planned signal. Its test did not pass
([result](verifier-bench-result.md), [cause](verifier-failure-report.md)), and only a new registered test on new data can give a pass.
The lens, the score of release 3.x, leaves with #1146.
So no alternative can rank two candidates that both pass the checks. This is not an argument for or against the sandbox.
Until a signal passes its test, the selection must use the order: the first candidate that passes the checks.

## Question 2: two different checks

These checks answer different questions. They are not equal, and one cannot stand for the other.

**A check of a candidate that ATLAS did not deliver**

- The question is: must ATLAS deliver this text?
- It occurs before the delivery. A refused candidate does not go to the workspace of the user.
- It can compare some candidates for one request.
- It sees only the files that the transcript shows. It does not know the packages, the services or the settings of the project.
- V3 runs the file with no standard input and a limit of 15 seconds (`adapters.py:759`). It does not know which command is correct for the project.
- Its answer is not visible to the model or the user, if ATLAS does not put it in a prompt.

**A check of an action that the client did**

- The question is: what occurred after the delivery?
- It occurs after the delivery. A wrong file is then already in the workspace.
- It sees only the delivered candidate. It tells nothing about the other candidates.
- It uses the real workspace, with its packages, services and settings.
- The model selects the command, and the client controls the permission.
- It costs one client step. The result comes in the next request.

**A user of release 4.0 loses nothing today if the sandbox goes.** The endpoint does not call it:
`services/proxy/cmd/atlas-endpoint/main.go` and `services/proxy/internal/endpoint` have no address of the sandbox or of V3.
`atlas serve` starts the container with the endpoint (`atlas/commands/serve.py:24`), but no request gets to it.
The loss is a future one: V3 with the endpoint (#1151) would have no run of a candidate before the delivery.
The 3.x agent loop uses a sandbox today. This review does not change it, because it leaves with #1146.

## Question 3: how ATLAS uses the feedback of each turn

ATLAS already has a reader for this feedback: `services/proxy/internal/verifier/checked.go`.
It reads only the messages of the client, and it gives one of four states: none, unchecked, passed or failed.
The words of the model never set a state. A change after the last check gives "unchecked". A command that hides its result does not count.

The rules below use two measurements on the records of Phase 0:

- **"Failed" is a usable sign.** After a failed run, the hidden check failed in 175 of 195 cases (0.897).
- **"Passed" is not a sign of completion.** After a passed run, the hidden check passed in 137 of 275 cases (0.498).
  The source of the two is [the replay of the checked run](checked-run-replay.md).

| Use | Rule |
|---|---|
| Judge an earlier output | "Failed" marks the delivered output as wrong. "Passed" gives no mark. "None" and "unchecked" give "not run". |
| Find the implementation that failed | Use the path in the client result, or the path of the write that the failed run names. If the result names no file, the failure belongs to the turn, not to a file. The rules for the path and for the success of a tool result held in 197 and 199 of 200 cases ([replay](client-result-replay.md)). |
| Change the compute budget | Use the number of failed checks in the open turn. `services/proxy/internal/candidates/turn.go` already maps this number to the start stage of V3. Six failed checks stop the turn. These values are start values. They are not measured. |
| Improve the selection and the repair | Give each failed code and its error text to the repair and to the generation (`run_steps.py:447`, `455`). Do not use a passed run to rank a candidate that the client did not run. |
| Tell a passed run from a complete task | A passed run never ends a turn, and ATLAS never reports it as "complete". The record says "the last checked run passed". |

**When the evidence is missing, incomplete or false**

| Evidence | Behavior |
|---|---|
| None: the client ran nothing, or it has no tool that runs commands | ATLAS delivers the first candidate that passes the parse check. The record says "not run". This is never a pass and never a refusal (ADR 0013, rules 4 and 5). |
| Incomplete: the output is cut, the command hides its result, or a file changed after the run | The state is "unchecked". The text of an error can still go to the repair. It does not change the budget. |
| False: the client or a file of the project prints an incorrect result | ATLAS cannot find this. A false "failed" costs compute in the limits of the turn. A false "passed" has no effect, because it ends nothing. ATLAS reads the text as data and never runs it, so the damage stays in the task of that user. |

**Limit of this evidence.** It comes late. For only 184 of all 448 files that do not parse, a later client result named the file and the error. The earliest result came after 2 requests.
So client feedback does not replace a check of the form of a file before the delivery. A parse check does that, and it needs no run.

## Question 4: how frequently does the scratch check refuse a valid candidate?

A failed hidden check does not prove that one file is wrong, because it grades the complete task. So the rate has a lower and an upper limit.

| Run | Refused files of 277 | False refusals, lower limit | False refusals, upper limit |
|---|---|---|---|
| With the transcript files | 30 | 4 (1.4 %) | 16 (5.8 %) |
| Alone | 86 | 8 (2.9 %) | 84 (30.3 %) |

| Cause | With the transcript files | Alone |
|---|---|---|
| Missing project file | 12 | 80 |
| Missing dependency | 0 | 0 |
| Wrong runtime | 0 | 0 |
| No standard input | 0 | 0 |
| Time limit | 0 | 0 |
| The file stops at its own `assert`, and the next hidden check passes | 4 | 4 |

- **Established cause:** for 59 files, the missing project files alone caused the refusal. The run refused them alone and accepted them with the transcript files.
  For 9 more files, the transcript files showed a fault that the missing file had hidden.
- **Observation:** without the transcript files, the run refuses almost one file in three. V3 sends the other files today only when its caller supplies them.
- **Limit that helps the sandbox:** the Phase 0 client ran on the same image as the sandbox, and the tasks use the standard library.
  So "missing dependency: 0" is true for these tasks only. **Hypothesis:** a project with installed packages gives more false refusals.

### What the language checks did before this review

Five board items found false answers of the route `/syntax-check`. All of them are about Rust or TypeScript.
None is about the run of a candidate.

| Item | Finding | State on 2026-12-12 |
|---|---|---|
| GF-913 | A Rust file with no `main` function was refused. The first compile in a new container took 78 seconds, and the route stops after 10 seconds. | Merged (#1462) |
| GF-930 | The check accepted files with 13 types of TypeScript syntax error. | Merged (#1464) |
| GF-914 | A syntax error in another TypeScript file of the request refuses a correct file. | Plan ready, not built |
| GF-932 | Correct TypeScript with decorators on parameters is refused. | Plan ready, not built |
| GF-933 | Type errors and errors of module settings count as syntax errors. On 13,417 files of 8 public projects, its change lowers the false refusals from 18 to 8. | Plan ready, not built |

Each plan says that nobody knows how frequently a model writes such code. The records of Phase 0 hold no TypeScript and no Rust write, so this replay does not measure it.
**Established cause:** these faults come from a compiler that checks one file without its project. Each new language adds the same type of fault.
A parse check that runs a compiler has the same cost. So alternative B must not copy these compilers.

## Question 5: do stored results show a gain that pays for the cost?

**No.** No stored result compares delivered tasks with and without the run of a candidate.

| Stored result | What it says about the run | Validity |
|---|---|---|
| This replay | 14 real faults in 277 files that parse; 4 to 16 false refusals | Valid for small Python and JavaScript tasks of one model. It counts faults, not delivered tasks. |
| [V3.0 ablation](../ablation/README.md) | It gave 74.6 % with the repair stages, against 54.9 % without V3. | **Withdrawn.** It graded only printed examples, one correct candidate of three was a pass, and the repair saw the expected output. Not usable. |
| Generated self-tests | 21 of 36 generated answers were not equal to the reference (`services/v3-service/candidate_cases.py:175`) | A measurement on one stored pool. It is the reason that a self-test refuses no candidate today. |
| Selection by differences in a run | 118 comparisons of two candidates all gave 0 to 0 (`services/v3-service/run_steps.py:811`) | A comment in the code about an earlier model. The code of this selection is not there now. |
| Refinement Loop | 453 of 487 entries completed no iteration (`services/v3-service/stages/refinement_loop.py:69`) | The same earlier model. The cause was the time budget, so it says nothing about the run. |
| [First round of P0-5](../p0-5-first-round.md) | Nothing. V3 and the scratch sandbox were not in the arms. | Valid for its own question. |
| [Replay of the checked run](checked-run-replay.md) | A failed client run is a usable sign. A passed run is not. | Valid for the same records. It is evidence for the client feedback. |

### Cost of the sandbox

| Cost | Value | Source |
|---|---|---|
| Image | 973 MB of content; 3.53 GB on the disk of the development server | `docker image inspect` and `docker images`, commit `d6be5137` |
| Service code | 3,275 lines of Python in 8 files, and a Dockerfile of 222 lines | `services/sandbox` |
| Tests of the service | 2,813 lines in 8 files | `tests/infrastructure/sandbox` |
| CI job "sandbox tests (containerized)" | 142 to 189 seconds for each run of the merge queue | 6 green runs, 2026-12-12, 06:31 to 07:35 UTC |
| CI job "Scratch isolation" | 101 to 122 seconds for each run | The same 6 runs |
| Work on it | 18 commits from 2026-11-03 to 2026-12-12. Four of them are from 2026-12-12 (#1452, #1461, #1462, #1464). | `git log -- services/sandbox` |
| Time of one check | `/syntax-check`: median 57 ms, longest 517 ms. `/execute`: median 115 ms, longest 173 ms. | This replay, files that parse for `/execute` |
| Open faults | #163, #227, #483 and the board items GF-914, GF-932 and GF-933 | [State of each open item](#state-of-each-open-item) |

The time of one check is small, so it is not a reason to remove the sandbox. The reasons are the maintenance, the surface for an attack and the small number of finds.

## Question 6: comparison of A, B and C

"Not known" means that no valid evidence is there.

| Subject | A. Keep the sandbox | B. Client evidence and a parse check | C. Optional client check |
|---|---|---|---|
| Complete task delivery | Not known. No stored result has the two arms. | Not known. The 14 real faults of the replay go to the client, and a later result named 8 of them. | Not known |
| Reliability and false refusals | 4 to 16 false refusals in 277 files with the transcript files, 8 to 84 without them | The parse check refused 448 files. The next hidden check passed for 21 of them, so a refusal must start a repair and must never block the delivery. | Not known. The client has the real packages, so the causes of question 4 are smaller (hypothesis). |
| Performance at equal compute | Not known | Not known | Not known |
| Tokens and latency | 115 ms for one run. The self-tests also need a model call. | The parse route takes 57 ms. A parser in the process of V3 is not measured. A fault that the parser does not find costs one or more client steps. | Not known. One more message to the client and back for each candidate. |
| Languages and clients | Runs Python only today. Other languages get a syntax check that needs a compiler for each language. Each client works. | Each client works. A language with no parser gets "not checked". | Only a client with this function gets the check. This review found no such client. The Chat Completions interface has no message for it. |
| Security | Code of the model runs in a container of ATLAS. The container has no mount and no port, but its network permits outgoing connections by default (`docker-compose.yml`, `ATLAS_SANDBOX_NET_INTERNAL`). | ATLAS runs no code of the model. The client controls each command. | ATLAS runs no code. The client needs an isolated environment, and ATLAS cannot prove that it is isolated. |
| Maintenance | One image with compilers, 18 commits in 40 days, two CI jobs, three open language faults | One parser for each language that has a measured need | One agreement with each client, and its tests |
| Complexity | One more service, network, token and state "sandbox is down" | The smallest | B, and one more protocol |

**Why not C now.** C needs a client that supports it, and nobody measured its gain. It does not conflict with B: it can come later as an option on top of B.
The 4.0 plan already has a later item that is near to C (Part 8, the list "After 4.0"), with its own condition.

## Question 7: does the removal let ATLAS work on tasks that are not code?

No. The removal alone changes nothing for such a task. The sandbox is not the part that stops it.

| Part | Does it stop work that is not code today? | Source |
|---|---|---|
| Endpoint | No. It sends a chat request to the engine and checks the form of a tool call against the schema of the client. It does not read the content as code. | `services/proxy/internal/endpoint`, `services/proxy/internal/gates/form.go` |
| Scratch sandbox | No. Nothing in release 4.0 calls it, and ADR 0017 (item 1) limits its test to a candidate that writes a code file. | `docs/adr/0017-one-turn-is-one-v3-run.md` |
| Check policy of V3 | **Yes, for a file.** V3 refuses each candidate in a language outside a list of 16 languages and formats. A Markdown, text or style sheet file always fails. | `services/v3-service/scoring.py:449` to `453` |
| Prompts and code reading of V3 | **Yes.** They ask for code and take a code block from the reply. | `services/v3-service/stages/llm_client.py`, `stages/plan_search.py` |
| Two of the three vetoes | No. They skip a file that is not Python. | `services/v3-service/vetoes.py:116`, `190` |
| Ranking signal | **Yes.** No approved signal can compare two texts. | Question 1 |
| Task suite and grader | **Yes, for a proof.** Each stored task has a hidden check of code. So a gain on another type of task cannot be measured today. | `scripts/eval/README.md` |

A check policy that says "not checked" in place of "failed" removes the third row. That change does not need the removal of the sandbox.
The removal helps in one indirect way: no stage then depends on a file that a computer can run.

## The directive of the external advisor

| Statement of the directive | Answer | Reason |
|---|---|---|
| The client owns the execution, the files, the runtimes, the tests and the permissions. | Accepted | ADR 0013 already says it. Release 4.0 has no tool runner. |
| The burden of proof is on the sandbox. | Accepted | A stage needs a measured gain (ADR 0024). The sandbox has none. |
| Use the execution evidence of the client. | Accepted with a limit | "Failed" is a usable sign (175 of 195). "Passed" is not (137 of 275). The evidence comes after the delivery, so it cannot select a candidate. |
| Client evidence is sufficient without another check. | **Rejected** | 448 of 725 files do not parse. A check before the delivery finds them without a run. |
| Six open items show the maintenance of language runtimes. | Changed | Five items are found, and two of them are merged. All of them are about the syntax check with compilers. None is about the run. So B must not bring compilers back. |
| Semantic ranking can take the place of the run. | **Rejected for now** | No ranking signal is approved. The test of the turn verifier did not pass. |
| The sandbox is a security exposure. | Accepted in part | The container has strong limits, no mount and no port. But outgoing connections are permitted by default, and B removes the exposure completely. |
| The sandbox stops work on tasks that are not code. | **Rejected** | Other parts stop this work ([question 7](#question-7-does-the-removal-let-atlas-work-on-tasks-that-are-not-code)). |
| The client can do an isolated check (alternative C). | Later | No client with this function is known, and its gain is not measured. |

## What is not known

- If a run before the delivery increases the number of complete tasks. No stored result compares the two.
- If the result is the same for other models, larger projects, installed packages, TypeScript or compiled languages. The records hold small Python and JavaScript tasks.
- Why 62 % of the Python files do not parse. Board item GF-938 tests one possible cause, an old model file.
  If this is the cause, more files parse with the new model file, and the share of real faults can change.
- If the 9 real faults in set C show an effect of the compiled prompt or are chance. They come from 3 runs.
- How many of the 5 undefined Python names `_structural_veto` already finds, and how many of the 7 in JavaScript a check without a run can find (`_structural_veto` does not read JavaScript).
- How many false refusals a parse check causes. The next hidden check passed for 21 of 448 refused files. The cause is not known.

## What a removal changes

This is a list, not a change. The step numbers are in [Migration steps](#migration-steps). Each path is in the repository at the checked commit.

### Decision records

| Record | Change | Step |
|---|---|---|
| `docs/adr/0001-local-single-user-trust-model.md` | Its security boundary names the sandbox container. The new boundary is the machine and the client. | 1, 5 |
| `docs/adr/0004-v3-fail-soft.md` | Its fallback checks belong to the 3.x loop. The record gets "replaced" when the loop leaves. | 5 |
| `docs/adr/0010-lens-capacity-boundary-is-typed.md` | It uses the sandbox result for a candidate with no lens score. It leaves with the lens. | 5 |
| `docs/adr/0012-repository-layout.md` | Its folder list names `sandbox`. | 6 |
| `docs/adr/0013-atlas-is-an-endpoint.md` | No change. Alternative B obeys rules 1, 2, 4 and 5 more directly: ATLAS runs no code. | None |
| `docs/adr/0017-one-turn-is-one-v3-run.md` | Item 1 names the self-tests and the sandbox test. Item 8 says that only the project owner removes a stage. Both need the decision of the owner. | 1 |
| `docs/adr/0024-a-mechanism-needs-a-measured-gain.md` | No change. Its rule applies to the sandbox test also: a stage with no measured gain goes to the owner. | None |

A new record must hold the decision. It replaces item 1 of ADR 0017 for the two stages that run code.

### Sections of the 4.0 plan

Part 3: sections 3.10 and 3.16. Part 3a: the diagrams of section 3a.2 and sections 3a.3 to 3a.5. Part 3c: section 3c.3.
Part 4: sections 4.3 and 4.5. Part 5: sections 5.7 and 5.8. Part 6: sections 6.4, 6.6 and 6.11.
Part 8: section 8.2, section 8.8 (rows 2.6, 2.7, 2.8, 2.13, 2.14 and 3.2c) and the list "After 4.0". Part 9: risks RP18, RP23, RP25 and RP33.

### Code and deployment

| Part | Paths | Step |
|---|---|---|
| Compose service of release 4.0 | `scratch-sandbox` in `docker-compose.yml`, `atlas/commands/serve.py`, `tests/atlas/install/test_serve.py`, `tests/e2e/test_serve.py`, `tests/contracts/supply/test_byo_llama_host.py`, `tests/infrastructure/bootstrap/test_compose_configuration.py` | 4 |
| CI of the scratch service | The job "Scratch isolation" in `.github/workflows/test.yml`, its entry in `.github/canary.json`, `tests/infrastructure/sandbox/test_scratch_isolation.py`, `scripts/tests_counted.py` | 4 |
| Calls of V3 | `services/v3-service/adapters.py`, `run_steps.py`, `scoring.py`, `candidate_cases.py`, `runtime_verification.py`, `pipeline.py`, `main.py`, `stages/refinement_loop.py`, `stages/self_test_gen.py`, and their tests in `tests/v3-service` | 3, 5 |
| 3.x loop | `services/proxy/internal/app/gates.go` and the 109 other files of `services/proxy/internal/app` that name the sandbox. They leave with #1146. | 5 |
| Compose service of release 3.x | `sandbox` in `docker-compose.yml`, `deploy/compose`, `.env.example` (`ATLAS_SANDBOX_*`, `ATLAS_VERIFY_IN`) | 5 |
| K3s | `deploy/k3s/sandbox-deployment.yaml.tmpl`, `deploy/k3s/atlas-proxy-deployment.yaml.tmpl`, `deploy/k3s/v3-service-deployment.yaml.tmpl` | 5 |
| Command line | `atlas/compose.py`, `atlas/env.py`, `atlas/runtime.py`, `atlas/token.py`, `atlas/config_schema.py`, `atlas/redact.py`, `atlas/upgrade_engine.py`, `atlas/__main__.py`, `atlas/bench/v3_runner.py`, and `init.py`, `doctor.py`, `diagnostics.py`, `workspace.py`, `upgrade.py`, `tier.py`, `lens.py` and `lens_samples.py` in `atlas/commands` | 5 |
| Interfaces | Status fields in `clients/tui`, `clients/extensions/vscode` and `clients/extensions/jetbrains` | 5 |
| Installation | `scripts/atlas-bootstrap.sh`, `scripts/install`, `scripts/lib/config.sh` | 5 |
| The service | `services/sandbox`, `tests/infrastructure/sandbox` | 6 |
| Image and supply checks | `.github/workflows/build-images.yml`, `.github/workflows/container-scan.yml`, `.github/workflows/release-files.yml`, `.github/workflows/test.yml` (the job "sandbox tests (containerized)"), `.github/dependabot.yml`, `.github/codecov.yml`, `.github/CODEOWNERS`, `.github/requirements/ci.in`, `scripts/nightly_images.py`, `scripts/nightly_run.py` | 6 |
| Repository checks and settings | `scripts/ci/check_min_python.py`, `scripts/ci/ci-lock.sh`, `scripts/ci/code_health.py`, `scripts/ci/integrity_check.py`, `scripts/ci/production-readiness.py`, `scripts/ci/reference_client.py`, `scripts/ci/staging-integration.py`, `scripts/ci/verify.py`, `scripts/setup/rulesets.sh`, `scripts/setup/labels.sh`, `.github/atlas-bot.yml`, `.github/workflows/pr-title.yml`, `pyproject.toml`, `sonar-project.properties`, `.dockerignore`, `atlas.conf.example` | 6 |
| Documentation | `README.md`, `.github/CONTRIBUTING.md`, `.github/GOVERNANCE.md`, `.github/SECURITY.md`, `docs/README.md`, `docs/architecture/README.md`, `docs/guides`, `docs/reference/API.md`, `docs/reference/ARCHITECTURE.md`, `docs/reference/CANDIDATE_POLICY.md`, `docs/reference/CLI.md`, `docs/project/gates.md`, `docs/project/THIRD_PARTY_NOTICES.md`, `docs/lang` | With the step that changes the behavior |
| Proxy packages (3.x only) | `services/proxy/internal/workspacefs`, `services/proxy/internal/memoryenvelope`, `services/proxy/internal/assetlint` (only the 3.x program uses them) | 5 |
| Proxy packages (kept) | `services/proxy/internal/shellcmd` (stays because `services/proxy/internal/verifier/checked.go` and `services/proxy/internal/candidates/known.go` import it; sandbox comment text changes), `services/proxy/internal/turnpolicy` (stays because `services/proxy/internal/candidates/request.go` imports it; sandbox text in `task_tier.go` changes), `services/proxy/internal/wire` (stays; 3.x tool types and the test that reads files of `services/sandbox` change before step 6 deletes those files) | 5 |
| Proxy and 3.x supporting files | `docs/reference/schemas/proxy_openapi.yaml` (health text and `sandbox_subdir`), `.github/code-health-baseline.json` (entry for `tool_background_test.go` leaves with that test), `.gitignore` (comment text only), `services/proxy/internal/modulerules/modulerules_test.go`, `services/proxy/Dockerfile`, `services/proxy/README.md`, `services/proxy/main.go`, `scripts/eval/atlas_arm.py`, `scripts/eval/run_context.py`, `docs/assets/demo_prompts.json`, files of `services/geometric-lens` (with the lens) | 5 |
| Project docs | `docs/project/CONTAINER_PACKAGING.md` (user ID settings in step 5; other text in step 6), `docs/project/RELEASE.md` (support table and staging text in step 5; list of images in step 6) | 5, 6 |
| Maintainer docs and quality script | `docs/project/MAINTAINERS.md`, `scripts/code_quality.py` (comment text only) | 6 |
| Eval scripts | `scripts/eval/grading.py`, `scripts/eval/phase0.py` (text only) | 2 |
| Unchanged records and IDE | `docs/project/baseline-4.0.md`, `CHANGELOG.md`, dated reports in `docs/reports` (records of a date); `.github/workflows/jetbrains-plugin.yml` (the word means the test IDE) | No change |

One rule covers the test files: each test changes in the same pull request as the code that it tests.

**Two required checks name the sandbox.** They are "sandbox tests (containerized)" and "e2e acceptance (proxy + sandbox + fake llama)".
If such a job leaves or gets a new name and the branch rules stay, no pull request can merge. Only the owner can change these rules, in steps 5 and 6.
"Scratch isolation" is not a required check, so step 4 needs no change of the rules.

### Evaluation harness

The benchmark uses the sandbox image in two places. It is the grader image, and it is the base of the client image
(`scripts/eval/README.md`, `scripts/eval/phase0-client/Dockerfile`). `docs/project/task-specification-4.0.md` ties the runtimes of a task to this image.
So the product service can go, but the benchmark needs its image. Step 2 gives the benchmark its own image before any product step.

The older runners of release 3.x call the running service: `scripts/eval/driver.py`, `scripts/eval/baseline_arm.py`, `scripts/eval/e2e-reliability.py`,
`scripts/eval/reliability_sandbox.py`, `scripts/eval/reliability_detectors.py` and `scripts/eval/novel-atlas.py`. They measure the 3.x loop, so they leave with it at step 5.

### Registered protocols

A removal changes no registered protocol. They use an image by its digest, not the product service.

| Protocol | What it uses | Changed by a removal? | How long the image must stay |
|---|---|---|---|
| `docs/reports/confirmation-split.md` (#1103) | The grader image (`sha256:f7282cbc`); pins no client image | No | Until the proof run has its result at Gate G4 (Part 7). Calibration has not started; if Gate G4 fails the first time, a new confirmation split gets its own registration. |
| `docs/reports/phase0-development-split.md` | The grader image and the client image | No | Until the last experiment on the development split has its result (the Level 1 check, the loop gain round, and experiment V1 are among these experiments). |
| `docs/reports/4.0/level-1-check.md` | The grader image and the client image | No | Until its 144 runs have their result. |
| `docs/reports/4.0/reasoning-loop-check-gain.md` (#1142) | The grader image and the client image | No | Until its runs have their result (no run exists; runs on the development split). |
| `docs/reports/4.0/verifier-claim-test.md` (#1152) | The grader image and the client image | No | Until the claim test has its result, or until its registration is withdrawn (no run exists; uses new public exercises, not the development split). |
| `docs/reports/4.0/product-masking-replay.md` | The client image ID (`sha256:8e7ea177`) only, as a filter on stored runs (`scripts/research/masking_replay.py`); starts no client container | No | Has its result (`product-masking-replay-results.md`); an image is necessary only to repeat the runs. |
| `docs/reports/4.0/context-replay-session-supply.md` | The grader image and the client image | No | Has its result; an image is necessary only to repeat the runs. |
| `docs/reports/4.0/client-compaction.md` | The client image | No | Has its result; an image is necessary only to repeat the runs. |
| `docs/reports/p0-5-first-round.md` | The grader image and the client image | No | Has its result; an image is necessary only to repeat the runs. |
| `docs/reports/4.0/k-and-token-budget.md` | The two images | No | Has its result; an image is necessary only to repeat the runs. |
| `docs/reports/4.0/product-masking-screen.md` | The two images | No | Has its result; an image is necessary only to repeat the runs. |
| `docs/reports/4.0/verifier-bench-registration.md` and `docs/reports/4.0/verifier-step-screen.md` | The grader image and the client image of stored runs | No | Have their results; an image is necessary only to repeat the runs. |

One condition applies on the development server for the two pinned images (`sha256:f7282cbc` for the grader, `sha256:8e7ea177` for the client):
the grader stays until the proof run and the verifier claim test (`docs/reports/4.0/verifier-claim-test.md`) have their results (or the claim test registration is withdrawn), and the client stays until the Level 1 check, the verifier claim test (or its withdrawal), and the last experiment on the development split (including the loop gain round and experiment V1) have their results.
The image of migration step 2 does not replace a pinned image, because its digest is different.
Experiment V1 has no registration yet. A removal changes its arms: see [the smallest experiment](#the-smallest-experiment).

## Migration steps

Each step is one or more pull requests, and `dev` works after each of them. No step starts before the owner accepts this review.

1. **Record the decision.** Add the new decision record. Change the text of #1151, #1196 and #1146. Code does not change.
2. **Give the benchmark its own image.** Put the Dockerfile of the grader in `scripts/eval`, and build it under its own name with a digest.
   Keep the two images of the registered protocols. The product does not change.
3. **Connect V3 with the parse check (#1151).** V3 parses Python in its own process. For another language, it reports "not checked".
   It gets the failures of the turn from the client. It makes no `/execute` call for a request of the endpoint. The 3.x loop keeps its calls.
4. **Remove the service `scratch-sandbox`.** `atlas serve` then starts the engine and the endpoint (and V3 after step 3).
   The job "Scratch isolation" leaves in the same pull request.
5. **Remove the 3.x loop (#1146).** The service `sandbox`, its settings and the K3s template leave with it.
   The calls of V3 and the checks of the command line leave in the same series.
   The job "e2e acceptance (proxy + sandbox + fake llama)" also tests the endpoint. So it stays, with a new name, and the owner changes the name in the branch rules.
6. **Delete `services/sandbox`**, its tests, its image build and its scans. The image of step 2 stays.
   Before the merge, the owner removes the required check "sandbox tests (containerized)". This job also runs one test of the nightly images, and that test moves to another job.

To go back, a person reverts the pull requests of steps 3 and 4. After step 6, the code is in the history of the repository only.

## State of each open item

The state comes from GitHub and from the board on 2026-12-12. "Closes" and "waits" are recommendations. This review changes no item.

| Item | Recommendation | Reason |
|---|---|---|
| GF-913, GF-930 | Nothing to do | Their changes are merged. |
| GF-914, GF-932, GF-933 | Waits; closes when the owner accepts B | They repair a language check that only the 3.x loop calls. No user of release 4.0 is harmed. |
| GF-915 | Cannot be found | No session folder, record, issue or pull request names it. Only the text of this review item does. |
| GF-938 | Continues | It looks for the cause of the Python files that do not parse. It does not use the sandbox. |
| #1151 (V3 connection) | Continues, with a smaller content | V3 gets the parse check and the failures from the client. The connection to the sandbox leaves its content. |
| #1187 (apply gate) | Continues in its phase | It compares text only. It needs no run. |
| #1192 (candidate step) | Waits | It needs a ranking signal, and no signal is approved. |
| #1196 (V3 stages, experiment V1) | Waits for its gate | The self-tests and the sandbox test leave its content by a decision of the owner. |
| #188 (one verdict from the sandbox and the turn verifier) | Closes when the owner accepts B | Its two inputs are then not there. The record of a turn stays in #1152. |
| #227 (C, C++ and Rust checks) | Closes when the owner accepts B | It only extends the language checks. |
| #229 (verification level, import-only check) | Closes when the owner accepts B | The import-only check is a run. "Not run" and "parses" go into #1151. |
| #234 (behavioral check for Python) | Closes when the owner accepts B | It asks for the run that B removes. |
| #163 (C and C++ programs cannot run) | Waits; closes with #1146 | Only the 3.x loop uses this function, and this loop gets security fixes only. |
| #127 (browser check) | Closes when the owner accepts B | It adds a tool to the sandbox. A client can supply this tool. |
| #314 (nightly runs) | Continues | The sandbox tests leave the nightly run at step 6. |
| #483 (fixed versions in the image) | Continues | It is security work, and the benchmark image needs it also. |
| #267 (code standards) | Continues | `services/sandbox` leaves its content at step 6. |
| #269 (one image for each task) | Continues | It makes the benchmark independent of the sandbox image. It helps step 2. |
| #1146 (the 3.x loop leaves) | Continues | Its text names the scratch sandbox in the default installation. This line changes at step 1. |
| #1152 (turn verifier) | Waits | Its test did not pass. This review does not change it. |
| #115 (ARM64 images) | Continues | The image of the sandbox leaves its list at step 6. |

## The smallest experiment

**2026-12-17:** V1 did not run, so its records do not exist, and step 6 does not wait for this check. See [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md).

The replay decides, so no experiment is necessary before the decision. Two facts can make the decision wrong later: a new model file, and the result of set C.
So this report proposes one cheap check after the decision and before step 6 of the migration.

**The check.** Run this replay again on the records of experiment V1. V1 is in Phase 3 and must keep its request records in the form of Phase 0. If it does, the check costs no GPU time.

| Part | Value |
|---|---|
| Arms | None. It reads the files that V1 stored. |
| Primary measure | Real faults and false refusals in the files that parse, with the same classes |
| Threshold | The same [decision rule](#decision-rule) |
| GPU time and booking | 0 hours, no booking. The run takes about 3 minutes of CPU time. |
| Time | After GF-835, GF-892, GF-893 and V1 |

If the rule fails again, step 6 can start. If the unfavorable reading passes, a test with two arms is necessary.

**Is V1 with the execution step on and off sufficient for that test?** Not as the code is today.
The switch `sandbox_selection` (`services/v3-service/pipeline.py:406`) stops the parse check, the run, the vetoes and the selection together.
V1 then cannot tell which of them caused a difference. One more switch is necessary: each Python candidate goes to the parse check and no candidate runs.
With that switch, V1 is sufficient: two arms of 72 runs, with delivered tasks at equal wall time as the primary measure.
This report proposes this threshold: the arm with the run delivers 5 or more runs above the other arm. The registration of V1 decides it before the first run.
One arm costs about 5 to 6.5 GPU hours. This estimate uses the time of the two rounds of P0-5 (19.48 and 15.14 hours for 216 runs each).
Each run needs its own booking, after GF-835, GF-892 and GF-893.

## Run it again

1. Start the container on the server that has the private records:

   ```bash
   docker run -d --name scratch-replay --network none --cpus 2 --read-only --cap-drop ALL \
     --security-opt no-new-privileges --user 1000:1000 --pids-limit 1024 --memory 1536m --memory-swap 1536m \
     --tmpfs /tmp:size=2G --tmpfs /home/sandbox:size=128M,uid=1000,gid=1000 \
     --tmpfs /home/sandbox/.local:size=1G,uid=1000,gid=1000 --tmpfs /home/sandbox/.cache:size=512M,uid=1000,gid=1000 \
     -e HOME=/home/sandbox -e MAX_EXECUTION_TIME=300 -e ATLAS_EXEC_MEMORY_BYTES=1073741824 \
     -e ATLAS_EXEC_MAX_PROCESSES=256 -e ATLAS_EXEC_OUTPUT_BYTES=33554432 \
     ghcr.io/inferstep/atlas-sandbox:sha-d6be513
   ```

2. Run the replay. The result file must be new and private:

   ```bash
   python3 scripts/research/scratch_check_replay.py --container scratch-replay --results <new private file> \
     A=<folder> B=<folder> C=<folder> calibration=<folder>
   ```

3. Remove the container with `docker rm -f scratch-replay`.

To print the tables of a stored result file again, use `--tables <private file>`. To check the script with invented text, use `--self-check`.

| Set | SHA-256 digest of the records |
|---|---|
| A | `129b2cfcde706448093eb2e09483ebc098795ef1e7bab963f4741bb89ea3e780` |
| B | `63d799495e81a24a29df93056fafbdeb280712b665a26f9b83f4a729bc61e2c5` |
| C | `0fddf7e9ad7a5f9f3cf013900166821b653802e0e528b31581aaff65dfc49afa` |
| Calibration | `ee3a5701fa008a3add446f97d4a36159b9707a97ade3615357da422534fdc675` |

**Limits of the script.** A file that is imported does not run its block `if __name__ == "__main__"`, so a fault there stays hidden. V3 has the same limit.
A package with the same name as a project file counts as a missing project file.
The replay runs each Python file that it reads. V3 skips the run when the task has a word such as "flask" or "game", so V3 finds fewer faults than the replay.
