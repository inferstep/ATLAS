# The context method round by loss class

This page searches for the cause of the result in the
[integrated round of the context method](integrated-round-context-method-results.md).
In that round, `layer1` delivered 20 of 54 runs, `off` 25 and `bare` 20.
The registered consequence is a search for the cause by loss class ([issue #1195](https://github.com/inferstep/ATLAS/issues/1195)).

This page uses stored records only. No run is new.

## Rules

The rules, the script and its test were in one commit before the first count of this page.
The script is [context_method_loss_classes.py](../../../scripts/research/context_method_loss_classes.py).

### What the author knew before the rules

The author knew:

- the [registration](integrated-round-context-method.md) and the published totals of the [results page](integrated-round-context-method-results.md);
- the [method of the evidence chain page](evidence-chain-loss-classes.md), which this page follows;
- two unscored test pairs with seed 99, which are not in the 162 runs. The author used them to test the script.
  In one of them, the first difference was the clock time in a file list.

The author also read the report of the session that planned this work. That session had counted these things:

- In 2 of the 7 harmed pairs, the first difference is the packet: script 4 with seed 87, and script 9 with seed 86.
- In the other 5 harmed pairs, a tool result differs before any packet.
  In 4 of these 5, no engine call has a packet: script 6 with seed 87, script 7 with seeds 85 and 86, script 11 with seed 86.
- Of the 2 recovered pairs, script 3 with seed 87 starts to differ at the packet.
  Script 11 with seed 85 starts to differ with another first reply to an equal input.
- In all 54 pairs, the first difference is the packet in 10.
- The older scripts 1 to 12 used 13,491.969 GPU seconds in `off` and 14,569.446 in `layer1`.
  The newer scripts 13 to 18 used 3,982.73 and 5,037.184.
- All 54 runs of the scripts 13 to 18 received the rule that no run met. 51 of them wrote the result file.
  46 of these 51 files are equal to the reference without one step, which corrects the input rows.
  The other 5 files are from script 15, and their cause was not fully found.
- In the [round of the evidence chain](integrated-round-evidence-chain.md), 89 of 90 runs of the same six scripts missed the same requirement.

So the counts of these things on this page are repeated counts and not predictions.
The author had read no transcript of the 162 runs. The planning session had not read a transcript of a harmed run,
the files that the model read again, or the reason for the different tool results.

### Terms

- **`off`**: the endpoint with its Level 1 mechanisms. **`layer1`**: the same endpoint with the switches `CompiledPrompt` and `SessionScope` on.
- **Packet**: the one message that replaces the older part of a session in `layer1` ([rules of the packet](compiled-prompt.md)).
- **Pair**: the two runs of one session script with one seed in `off` and `layer1`. There are 54 pairs.
- **Harmed pair**: only `off` delivers. **Recovered pair**: only `layer1` delivers.
- **Older scripts**: 1 to 12. **Newer scripts**: 13 to 18.

The loss classes are the classes of the registration, in the same order: error, delivered, correct work that a limit ended,
false claim, limit on wrong work. The script stops when a total differs from the published one.

### The first difference of a pair

The script compares the engine calls of the two runs in their order. It uses only the calls with tools.
It compares the messages that the model read and the reply that it wrote, with no call identifiers.
Each pair gets the first kind that applies at the first call that differs:

| Kind | Rule |
| --- | --- |
| tool result | The messages after the last reply of the model differ. |
| tool result, only digits differ | The same, but the texts are equal when each number is replaced. A clock time is an example. |
| packet | An older message differs, and the call of `layer1` has a packet. |
| other | An older message differs and there is no packet, or one run has more calls. |
| reply to an equal input | The messages are equal and the replies differ. |
| never | All calls are equal. |

This value gives a place, not a cause. Two runs with the same seed can also differ by chance.
The [measured chance rate](chance-rate-and-session-reach.md) for the older session scripts is 3 changed outcomes in 36 pairs.
This page compares the changed outcomes with that rate. The comparison is descriptive and proves nothing.

### The files that the model read again

The counting rule is the rule of the registration: a `read` call for a file whose copy is in the packet of the same request.
The script compares the copy with the lines that this read gave:

- **Equal, all lines**: the copy was complete and current.
- **Equal, only some lines read**: the lines that were read are equal. The read does not show the other lines.
- **Not equal, a newer step changed the file**: the messages after the packet have a write or an edit of this file.
- **Not equal, no newer change**: the copy was not complete or not current. This is a possible defect.
- **Not known**: the read gave no lines.

### The cost

The script splits GPU seconds and generated tokens by script group, and by pairs with and without a packet in `layer1`.
When no request of a run has a packet, the packet cannot have caused its extra cost.

### The reading form

The author reads both runs of the 7 harmed and 2 recovered pairs. The author knows the arm and the grade of each run.

| Field | Permitted values |
| --- | --- |
| First difference | the kind from the script, and what differs |
| Packet | sent before the wrong part was written; sent only later; not sent |
| Fact in the packet | missing, stale or wrong, with its part of the packet; no such fact found; no packet |
| Repeated reads | the number of files read again |
| Last check before the end | none; it did not cover the wrong part; it had a wrong expected value; it showed the failure |
| Unmet requirement | a stated rule of the request; an earlier behavior that must stay; a rule that the request does not state; unfinished work; not decided |
| Class of cause | packet excluded; fault of the packet; not established |

The "wrong part" is the part of the work that fails the hidden check in the run that did not deliver.

- **Packet excluded**: no engine call of the `layer1` run has a packet. The two switches change what the model reads only with a packet.
- **Fault of the packet**: a fact in the packet is missing, stale or wrong, and the wrong part follows from it by the rule below.
- **Not established**: each other case.

### The newer scripts

A second program compares the result file of each run of the scripts 13 to 18 with two results of the reference solution:
one with the step that corrects the input rows, and one without it. It runs on the processor and starts no model.
It stays with the private records, because it reads the private tasks. This page gives its counts.

### When a cause is established

A cause is established only when one of these is true:

1. Runs from the same state, with and without only the named part, differ more than runs with no difference do.
2. The record shows each step from the part to the failure, and the program (not the model) made each step.

A different number of delivered runs in two arms is not enough. A larger share in one loss class is not enough.
Each other explanation is a hypothesis. No sentence on this page gives the size or a limit of the model as an established cause.
