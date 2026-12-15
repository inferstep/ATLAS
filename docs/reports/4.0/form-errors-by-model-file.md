# Form errors by model file: a count of stored replies

Registered on 2026-12-15, before any reply was put in a class. The results come after the count.

The model file that the development server used for all earlier 4.0 reports is a superseded upload.
The [repeat of the Python write replay](python-write-replay-repeat.md) established that it causes most of the Python writes that do not parse.
The [assessment of the superseded file](superseded-model-file-assessment.md) asks for one more count: how often each model file gives a tool call with an invalid form.
This report counts that in replies that exist already. It sends no request to a model.

## Terms

| Term | Meaning |
| --- | --- |
| Superseded file | The model file with the SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Replacement file | The model file with the SHA-256 `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` |
| Selected file | The model file with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`. [model-file-selection.md](model-file-selection.md) selected it for the next registered tests. |
| H1 | The hypothesis that this count tests: a correct model file leaves less basic error for ATLAS to repair. |
| Arm | The stored replies of one model file |
| Reply | The answer of the engine to one request with one seed |
| Output limit | The largest number of tokens that a request allows for its reply. A reply that stops there has the finish reason `length`. |
| Engine error | A reply with an HTTP status other than 200, or with no finish reason |
| Invalid form | A reply is an engine error, or it is in one or more of the four classes below. |

The four classes of a reply with the status 200 and a finish reason:

| Class | Condition |
| --- | --- |
| Empty reply | The reply has no tool call, and its text is empty or only spaces and line ends. |
| Call at the output limit | The reply has a tool call, and it stopped at the output limit. |
| Invalid call | The reply calls a tool of the request, but the arguments are not valid JSON or do not agree with the schema of the tool. Absent arguments count as an empty object. |
| Unknown tool | The reply calls a tool that the request does not have. |

A reply can be in more than one class. The count of the invalid form counts each reply once.
These are the conditions of an invalid reply in the [masking replay](product-masking-replay.md).

## Question

On the same 101 requests and the same two seeds, does the selected file give fewer replies with an invalid tool-call form than the superseded file?

## Fixed inputs

The replies come from the [repeat of the Python write replay](python-write-replay-repeat.md) and from the [selection of the model file](model-file-selection.md).

| Arm | Name in the script | Source of the replies |
| --- | --- | --- |
| Superseded file | `control` | The repeat |
| Replacement file | `replacement-file` | The repeat |
| Selected file | `newest-file` | The selection |

- The private request list has the SHA-256 `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044`.
  It has 101 requests from 29 tasks. All 101 requests have the same set of 12 tools.
- The private joined rows have the SHA-256 `4f14bb55645ebadf7abf8d3cbf06d484faf1398efc4db0abf1158302bc421465`.
  They are 606 replies: 101 requests with the seeds 1040 and 1041 in 3 arms. Each reply has the status 200.
- All arms used the engine image `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` and the start command of the repeat.

## What was known before this registration

- These counts of each arm are published: 202 replies, 0 engine errors, the replies at the output limit, and the Python writes.
  The replies at the output limit are 20 for the superseded file, 20 for the replacement file and 24 for the selected file.
  They are description only. They enter no outcome as a count of their own.
- Before this registration, these facts were read from the private files: the SHA-256 values, the number of rows for each arm, seed and status, the keys of the request list, the number of tasks, and that the schema check accepts the 12 tools.
- No reply was put in a class before this registration.

## Decision rule

The **share** of an arm is its replies with an invalid form divided by its replies.
The **difference** is the share of the superseded file minus the share of the other arm.
Its 95 % interval comes from 10,000 bootstrap draws of whole tasks with seed 938: the 250th and the 9,750th of the sorted differences.
A task sums its replies of both seeds. This is the method of the repeat.
Use the first row that applies:

| Row | Outcome | Condition |
| ---: | --- | --- |
| 1 | TOO FEW TO DECIDE | The two arms together have fewer than 20 replies with an invalid form. |
| 2 | LESS FORM ERROR WITH THE ARM | The lower bound is above 0. |
| 3 | MORE FORM ERROR WITH THE ARM | The upper bound is below 0. |
| 4 | NO DIFFERENCE SHOWN | Each other case. |

- The **primary line** is the selected file against the superseded file. Only this line answers the question.
- The line of the replacement file is description only. That file has other weight values than the superseded file, and the same metadata.
- The counts of the classes are description only.

### Why the floor is 20

Small counts decide nothing. With few invalid replies, a few tasks decide the interval.
With 29 tasks and seed 938, 4 invalid replies in 4 different tasks against none already give a lower bound above 0.
Without a floor, the rule would then report an effect from 4 replies.

## What follows from each outcome

With each outcome, no switch, no default and no other registration changes. No test with the graphics card is added before Gate G2, the gate at the end of Phase 2 of the ATLAS 4.0 plan.

| Outcome of the primary line | Result |
| --- | --- |
| LESS FORM ERROR WITH THE ARM | H1 is supported for this measure on these requests. The share of the selected file is the base rate that later tests with this file can cite. |
| MORE FORM ERROR WITH THE ARM | H1 is contradicted for this measure on these requests. |
| NO DIFFERENCE SHOWN | The report gives the size of effect that the interval cannot exclude. |
| TOO FEW TO DECIDE | This measure cannot test H1 with these replies. |

The no-harm margin of the masking replay (0.05) and the gain of the form checks of the endpoint were measured with the superseded file.
This count does not measure them again with the selected file.

## Limits

- Each request is the request before the first Python write of a Phase 0 run. That run used the superseded file on another engine build.
  This selection can favour valid calls of the superseded file.
- The engine build and the start command are not those of Phase 0. The [first replay](python-write-replay.md#differences-from-the-start-command-of-phase-0) lists the differences.
- The form checks of the endpoint have failure classes of their own. Thus this count does not tell how often those checks act.
- The replies of the selected file come from a later booking of the graphics card. A drift of the server between the bookings is not controlled.
- A reply with text and no call is not invalid by these classes. This is also so when the text holds a call that the engine did not read.

## Cost and private records

The count uses 0 GPU hours. It runs on the CPU of the development server.
The request list and the replies stay there in folders with mode 0700. This report gives counts, hashes and settings only.

## Script

The script is `scripts/research/python_write_replay.py`. The commit of this registration adds the command `forms` to it.
The invalid form comes from the function `invalid_reply` of `scripts/research/masking_replay.py`.
The command stops with an error if the four classes disagree with that measure for one reply.
The bootstrap moved into a function that `score` and `forms` both use. The rules and the printed text of `score` have no change.

## How to run it again

`manifest.jsonl` is the private request list, and `rows.jsonl` is the file of the joined rows.

```sh
python3 scripts/research/python_write_replay.py --self-check
python3 scripts/research/python_write_replay.py score --seeds 1040 1041 --manifest manifest.jsonl --rows rows.jsonl
python3 scripts/research/python_write_replay.py forms --seeds 1040 1041 --manifest manifest.jsonl --rows rows.jsonl
```

`score` must print the tables that the two source reports give. This shows that the rows are the published rows.

No later commit changes a rule of this registration. If a fault of the script makes a change necessary, the report names the change and its reason, and the count runs again.
