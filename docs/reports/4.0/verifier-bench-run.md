# The verifier bench: the run (experiment L3)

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
