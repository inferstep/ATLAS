# Review of the scratch sandbox

Date 2026-12-12. Issue #1151.
This review asks one question: must ATLAS 4.0 keep its own scratch sandbox, or can it use the execution evidence of the client?
The scratch sandbox is a container of ATLAS. It can run the code of a candidate before ATLAS delivers the candidate to the client.

The review compares three alternatives:

- **A. Keep.** The scratch sandbox runs a candidate before the delivery.
- **B. Client evidence only.** ATLAS has no environment that runs code. It reads the results that the client sends in later requests.
- **C. Optional client check.** ATLAS asks a client that supports it for an isolated check. ATLAS has no environment that runs code.
  The standard interface works without this check.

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
