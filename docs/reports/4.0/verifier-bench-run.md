# The verifier bench: the run (experiment L3)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-11. Issue #1150. Part 5, experiment L3. Part 3c, section 3c.6.
This record gives the inputs, the decisions and the scores of the registered run.
The registration is [verifier-bench-registration.md](verifier-bench-registration.md). This run changes no registered value.

## The inputs

The development server holds the private inputs. Before any score, `sha256sum` read both files.

| File | Entries | SHA-256 | Registration |
|---|---:|---|---|
| Labels of T3 | 1,048 | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` | Same |
| Manifest of the T3 inputs | 1,339 | `fc76927c776cf76d32a8770ea8d58646ae54909ceeb7e1e211555c2b0b7058b0` | Same |

`sha256sum -c` of the manifest in the folder of the round checked 1,339 entries. Each entry gave "OK". There was no failure, and the exit code was 0.

## Decisions before the scores

These decisions follow Part 8, section 8.9. The commit of this section is older than the first score of each arm.

**(a) Step B runs before any candidate.** Options: step B first; the candidates and step B together.
Part 3c, section 3c.6 puts step B before the selection, and the candidates use 20 of the 25 GPU hours (line 2).
Step B gives `route_decision` with no T4 value over the 218 outputs with the result statement, for arm h and for the self-check alone.
"Lines 1 to 3 hold" means that the decision of arm h is "no verdict" and that each line value is present.
Any other result stops the run before the candidates. Then the run makes no candidate and adds no candidate code.

**(b) The text form decides.** Options: the turn with the output text; the turn with the tool calls only; both.
The threshold −6.97 came from the turn with the output text: `turn_text` with `with_text=True`.
So the decision lines of step B and the rank of arm h use that form only (line 1).
The variant with the tool calls only is in this record, and it decides nothing.

**(c) The critic check comes before any download of the critic.** Options: download and try; compute the memory first.
The registration says that the critic has no score if vLLM 0.35.0 cannot serve it (line 1).
The check reads `config.json` of the critic at the registered revision and the free disk of the development server.
The card memory is the 16-bit weights plus the cache of one sequence of 65,536 tokens. If that is above 15,849 MiB, the critic has no score.
The critic also has no score if the vLLM 0.35.0 image and the weights do not fit the free disk. Then the run downloads nothing more.

**(d) T4 has no value in any decision.** Options: no T4 value; a replacement set.
The registration says that a missing T4 value gives "no verdict", and the issue forbids a replacement set (line 1).
So `route_decision` and `selection_decision` get no T4 value. The result can be "fail" or "no verdict", never "pass".

**(e) The checked fact needs a change in the turn.** Options: no change gives no checked fact; no change makes each shell result count.
The registration says "the last shell result after the last change of the turn". Part 3c, section 3c.6 gives a turn that reads and then answers no checked fact (line 1).
So a turn with no `write` or `edit` has no checked fact, and the gate is false. The turn is the part of the request after the last user message.
A shell result is the result of a call of the tool `shell`, the shell tool of the client. A result with no `Exit code: N` line at its end has the exit code 0.

**(f) The scorer reads only the keys of the label file.** Options: a separate file of keys; the run and the request of each label line.
The issue tells the scorer to read the label file, and it also tells the scorer not to open the label file. The aim of the second rule is that no label reaches a score.
The scorer keeps only the run and the request of each label line. A test changes the label lines and gets the same score lines.
One input file is easier to read and to check than two (line 4). Only the step that applies `route_decision` reads the labels.

**(g) The engine keeps no copy of prompts in the host memory.** Options: the flags of the round with no change; the same flags and `--cache-ram 0`.
This decision came after the first self-check score. The first booking stopped after 63 self-check reads, because the kernel stopped the engine when the dev server had no free memory.
At that time, the engine held 46 prompts (7,604 MiB of its 8,192 MiB default) as copies in the host memory. The engine used 8.4 GB of the 11.7 GB of the server.
Other work on the server used the remaining memory. With the default, the engine can stop again, and the kernel can also stop the work of another session.
The flag `--cache-ram 0` stops only these copies. The model, the context, the two slots, the batch sizes and the computation do not change.
The flags of the round are the fixed rule (line 1), but the server cannot run them now. The added flag is the smallest change that lets the run end (line 3).
The 63 saved reads stay, and the scorer continues from their keys. The next booking scores the same 63 keys again, into a separate check file, with the new flag.
The record gives the largest difference between the two values of each key. This check decides nothing.

## The critic

The check of decision (c) ran on 2026-12-11 before any other download of the critic.
`config.json` of `OpenHands/openhands-critic-4b-v1.0` at revision `80369c1468c5f0cad30f3cd8e9b8b7371e9d9b41` has the SHA-256 `3b7b068023ccb70308bac0cc15bff525db60f1f0ec4f81760abbdfae58a441a2`.
It gives 36 layers, a hidden size of 2,560, an intermediate size of 9,728, 8 key-value heads of 128, a vocabulary of 151,936 and tied embeddings.

| Item | Value |
|---|---:|
| Parameters | 4,022,468,096 |
| Weights in 16-bit brain floating point | 7,672 MiB |
| Cache of one sequence of 65,536 tokens (2 × 36 × 8 × 128 × 2 bytes for each token) | 9,216 MiB |
| Sum, before the memory that vLLM itself needs | 16,888 MiB |
| Memory of the card | 15,849 MiB |
| Free disk of the folder of the weights | 5,620,797,440 bytes |
| Weights | 8,044,936,192 bytes |
| Compressed vLLM 0.35.0 image for Linux x86-64 | 9,998,252,547 bytes |

The sum is 1,039 MiB above the card, and the weights do not fit the free disk of their folder.
**The critic has no score.** The run downloaded nothing more of the critic, and it has no score file of the critic.

## The engine

The self-check and the control ran on the stock `llama-server` of the round: llama.cpp build 12921, from the image `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6`.
The binary has the SHA-256 `45b370fdcc1f003c9c4b5d2cd7787a4ed501eeb0163dfbac78e34ce714d3624d`.
The runtime image is `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`.
The model file has the SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`, as in the registration.
The start log of each booking has the line `build 12921 (08dc1cea9) with GNU 14.2.0 for Linux x86_64`.
The flags are the flags of the round, and `--cache-ram 0` from decision (g).
Before the first score, each booking checked 2 slots of 32,768 tokens and more than 4,096 MiB of the engine on the card.
Each booking also sent one toy request with the parameters of the self-check, and got 5,000 top tokens.

GLiDE-0.4B ran on 4 processor cores in its image `sha256:8ea938bb9bf3d1198db8310f6958a425315435169be80a82b26b305dd95900ad`, with no network and outside a booking.

## The bookings

Each booking ran under `gemba-gpu-run --on-vm`. The start is the time when the booking got the card.

| Booking | Minutes asked | Start (UTC) | End (UTC) | Work |
|---|---:|---|---|---|
| `gpu-JCD2TZ` | 120 | 11:37:27 | 11:39:22 | The engine start, the toy request and 63 reads of the self-check with the text. Then the kernel stopped the engine (decision (g)). |
| `gpu-FV7KCM` | 120 | 12:58:43 | 13:25:08 | The engine start, the toy request, the 63 keys of the check of decision (g), and the remaining reads of the three self-check files. |

The two bookings used 1,700 seconds: 0.47 GPU hours of the budget of 25 hours.
The scores used 0.47 of their 5 hours. The candidates used 0 of their 20 hours, because the run made no candidate.
After the first booking, the scorer continued from the 63 saved keys. No key has two lines in a score file.

The check of decision (g) scored the 63 keys of the first booking again with `--cache-ram 0`.
Each of the 63 values is the same as the saved value, so the largest difference is 0. The check file has the SHA-256 `a46fcf12b83c32963036eb2e421d3607033ece0d3dd9d93b2dc5aaf7fd0a2ac6`.

## The score files

Each file has one line for each key of the label file. "Missing", "other" and "repeated" count the keys that are not in the file, the keys that are not in the label file and the keys with more than one line.
No file has a missing, other or repeated key, and no line has the value null.

| File | Arm | Lines | Missing | Other | Repeated | Null | SHA-256 | First score (UTC) |
|---|---|---:|---:|---:|---:|---:|---|---|
| `free-facts.jsonl` | The free facts | 1,048 | 0 | 0 | 0 | 0 | `a32f51b84e6d3c5e6305a3d6b7000b08d477e404574ad99412d76e2110683ca0` | 10:51:05 |
| `gate.jsonl` | The checked-fact gate | 1,048 | 0 | 0 | 0 | 0 | `90cf5eb52cc284a26475466409677954ddfa976ab9ef878226fde496876a23e3` | 10:51:12 |
| `self-check-text.jsonl` | The self-check with the text | 1,048 | 0 | 0 | 0 | 0 | `e55ed2310528ebb2084f6675a598dca3de6e6a3dadb534efc117dc0a442b0a08` | 11:38:38 |
| `self-check-calls.jsonl` | The self-check with the tool calls only | 1,048 | 0 | 0 | 0 | 0 | `fe9691f894c8fc37b737bb3279ba65f6bf2152af85ad14e8acf79c312e85e29a` | 13:14:18 |
| `control.jsonl` | The control (the task text only) | 1,048 | 0 | 0 | 0 | 0 | `7d4bb65ed17e5b2db915a32b9f502735a4b38f17aac0e39ff62b979deb8f6389` | 13:09:11 |
| `glide-text.jsonl` | GLiDE-0.4B with the text | 1,048 | 0 | 0 | 0 | 0 | `2c8aa73536fad8a49e1d34011769267c5a428d49698c7901765e018c3e2d2532` | 10:56:46 |
| `glide-calls.jsonl` | GLiDE-0.4B with the tool calls only | 1,048 | 0 | 0 | 0 | 0 | `5cc59ece07ae916c92e4be246972be196fd3cd2c9a4fe7e12e89570d88b9703e` | 13:20:43 |

The critic has no score file (see "The critic").

| Registered count | Self-check with the text | Self-check with the tool calls only | Control |
|---|---:|---:|---:|
| Reads with "yes" or "no" not in the 20 top tokens | 0 | 0 | 49 |
| Mean of P(yes) + P(no) | 0.9992 | 0.9708 | 0.6005 |

The GLiDE inputs with more than 7,999 tokens: 0 with the text, 0 with the tool calls only.

## Step B

`route_decision` ran with no T4 value over the 218 outputs with the result statement: 47 good and 171 bad.
Arm h is the self-check with the text, the gate and the free facts. The self-check alone has no gate.
The free facts at the limit of line 1 send 17 of the 171 bad outputs (0.099).
Each value and each count in the table below comes from the output of the command `decide`.

| Line | Limit | Arm h | Self-check alone | Arm h, tool calls only (decides nothing) |
|---|---|---:|---:|---:|
| 1: good outputs sent | at most 0.05 | 0.277 (13 of 47) | 0.277 (13 of 47) | 0.553 (26 of 47) |
| 1: bad outputs sent | at least 0.30 | 0.579 (99 of 171) | 0.573 (98 of 171) | 0.579 (99 of 171) |
| 2: bad outputs sent above the free facts | at least 0.10 | 0.480 | 0.474 | 0.480 |
| 3: good share of the delivered outputs | at least 0.90 | 0.318 (34 of 107) | 0.318 (34 of 107) | 0.226 (21 of 93) |
| Decision | | fail | fail | fail |

**Selection: not run: arm h failed step B on T3.**
Line 1 failed: arm h sends 0.277 of the good outputs to more stages, and the limit is 0.05. Line 3 failed: 0.318 of the delivered outputs are good, and the limit is 0.90.
Line 2 holds, and the bad-output part of line 1 holds. Line 4 has no value: T4 has 0 of 49 eligible requests.
The run made no candidate, used no GPU hour for candidates and added no candidate code. This record gives no analysis after the decision lines.
