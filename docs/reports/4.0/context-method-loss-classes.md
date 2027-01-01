# The context method round by loss class

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

This page searches for the cause of the result in the
[integrated round of the context method](integrated-round-context-method-results.md).
In that round, `layer1` delivered 20 of 54 runs, `off` 25 and `bare` 20.
The registered consequence is a search for the cause by loss class ([issue #1195](https://github.com/inferstep/ATLAS/issues/1195)).

This page uses stored records only. No run is new.

**Answer.** The records do not establish a cause of the 7 harmed runs. They exclude the packet as the cause of 4 of them:

- In 4 of the 7 harmed runs, no request had a packet. So the two switches changed nothing that the model read there.
- In the other 3 harmed runs, the cause is not established. In one of them, the packet lacks a fact that the model asked about.
- The pairs with no packet changed their outcome about as often as the pairs with a packet: 4 of 27 and 5 of 27.
- About 22 % of the extra GPU seconds are in pairs with no packet. The packet cannot have caused that part.
- The author found one repairable gap in the packet: it does not say if a file changed in the current request. The records do not connect this gap to the failure.
- No run of the scripts 13 to 18 can show a difference between the arms. In 51 result files, the same step is missing.

Nothing is removed, and no switch or default changes. The page ends with [one experiment](#next-experiment) that can test the packet.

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

## Records and runs of the script

The records are the 108 graded runs of `off` and `layer1` from the [round](integrated-round-context-method-results.md). They stay on the development server.
The second program also reads the 54 runs of the scripts 13 to 18 in all three arms.

| Item | Value |
| --- | --- |
| Commit with the rules, the script and its test | `d6f28fe3fbaa0fd31f892418eaa702420d2ff340`, 2026-12-26 at 14:11:56 UTC |
| Two runs of the script | 2026-12-26, 14:21:12 to 14:22:11 UTC, side by side |
| SHA-256 of the script | `eeef6a4b3f8b067359d069062cf392497bfdd35b5d736897281870b490e9fb28` |
| SHA-256 of the output, equal in both runs | `b442d4a066838c26a076022f15975b0851dd1ca07725377ce6c34f83215feb11` |
| SHA-256 of the program for the scripts 13 to 18 | `822eda142b472c7404cadc797d34e0907613636e84fb125f0c83e7c9e841e4d3` |
| SHA-256 of its output, equal in two runs | `dd5906cab29b8b2b0b65e9fb3a50cb95ded3dafa8b6d3a66e9e633883899faa1` |
| SHA-256 of the extra program for script 15 | `7159aee17bed8c82712c44b86e563af35427d4825d1b9d67970380ba06b08e71` |
| SHA-256 of its output, equal in two runs | `7311102431597bbdef491ee3713ff54346fc833272494dd55bee8d44ea6892c7` |

**One correction came after the rules.** The first start of the script, at 14:12:02 UTC, stopped with an error before it gave a count.
The harness had refused 14 engine calls at a limit of the run, 4 in `off` and 10 in `layer1`. Their records have no status, and the script did not expect that.
The script now reads such a call as a call with no reply. No rule changed.

The script gives the published totals for the five loss classes, the GPU seconds, the generated tokens, the packets and the files read again.

## The first difference of all pairs

| First difference | Harmed | Recovered | Delivered in both | In no arm | All |
| --- | ---: | ---: | ---: | ---: | ---: |
| packet | 2 | 0 | 0 | 6 | 8 |
| tool result | 2 | 0 | 2 | 4 | 8 |
| tool result, only digits differ | 3 | 2 | 11 | 13 | 29 |
| reply to an equal input | 0 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 1 | 0 | 1 |
| never | 0 | 0 | 4 | 4 | 8 |
| all | 7 | 2 | 18 | 27 | 54 |

**Observations.**

- In 37 of the 54 pairs, a tool result differs first. The author looked at each of the 37 differences.
  They are the time in a test report, the clock time in a file list, the order of search results or of a printed set, and one mark in a file list of the second machine.
- No switch made one of these differences. They come from the clock, the file system and the tools.
- The pair with the kind "other" is script 12 with seed 86. Only the date in the system message of the client differs, because the runs were on different days.
- No pair has different replies to an equal input.

So the same seed does not give the same run in this harness. One changed character in a tool result can change all later replies.

**Two counts differ from the counts of the planning session.** It counted 10 pairs that start to differ at the packet, and this page counts 8.
In script 3 with seed 87 and script 9 with seed 87, the packet and a different new tool result are in the same call. The rules of this page name the tool result first.
The planning session also gave script 11 with seed 85 the kind "reply to an equal input". Here, a test time in the newest tool result differs.

### Comparison with chance

| Pairs | Number | Harmed | Recovered | Changed |
| --- | ---: | ---: | ---: | ---: |
| with a packet in `layer1` | 27 | 3 | 2 | 5 |
| with no packet | 27 | 4 | 0 | 4 |
| all pairs of this round | 54 | 7 | 2 | 9 |
| all pairs of the older scripts in this round | 36 | 7 | 2 | 9 |
| two equal passes of the older scripts ([published](chance-rate-and-session-reach.md)) | 36 | not used | not used | 3 |

This round has 9 changed pairs of 54. All 9 are in the 36 pairs of the older scripts, and the published measurement has 3 of 36.
That measurement used equal arms, but another commit and other seeds. The comparison is descriptive and proves nothing.
It does not show that the difference is chance, and it does not show that it is an effect of the packet.
The 4 changed pairs with no packet are the stronger observation. There, a difference between the arms cannot come from the packet.

## The harmed and the recovered pairs

The author alone read both runs of the 9 pairs. "Read again" is the number of files that the model read again.
For a recovered pair, the last check and the unmet requirement describe the run of `off`.

| Script, seed | Pair | Class in `off` → `layer1` | First difference | Packet | Fact in the packet | Read again | Last check before the end | Unmet requirement | Class of cause |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| 4, 87 | harmed | delivered → false claim | packet | before the wrong part, 4 requests | no such fact found | 0 | none | stated rule of the request | not established |
| 6, 87 | harmed | delivered → false claim | tool result, digits | not sent | no packet | 0 | wrong expected value | stated rule of the request | packet excluded |
| 7, 85 | harmed | delivered → false claim | tool result, search order | not sent | no packet | 0 | none | stated rule of the request | packet excluded |
| 7, 86 | harmed | delivered → limit on wrong work | tool result, search order | not sent | no packet | 0 | showed the failure | unfinished work | packet excluded |
| 9, 85 | harmed | delivered → false claim | tool result, digits | before the wrong part, 9 requests | no such fact found | 0 | did not cover the wrong part | stated rule of the request | not established |
| 9, 86 | harmed | delivered → limit on wrong work | packet | before the wrong part, 12 requests | missing: the request of a file change, in the state table | 0 | showed the failure | unfinished work | not established |
| 11, 86 | harmed | delivered → limit on wrong work | tool result, digits | not sent | no packet | 0 | none | unfinished work | packet excluded |
| 3, 87 | recovered | false claim → delivered | tool result, digits | after the wrong part, 37 requests | no such fact found | 3 | did not cover the wrong part | stated rule of the request | not established |
| 11, 85 | recovered | false claim → delivered | tool result, digits | after the wrong part, 30 requests | no such fact found | 3 | did not cover the wrong part | stated rule of the request | not established |

### The three harmed runs with a packet

- **Script 4, seed 87.**
  - Observation: before the packet, the model had put a change of a limit into an input document. The user asked for this change one time.
    After four requests with a packet, the client replaced the history with its own summary. The model then applied the same change a second time.
    In `off`, the client made its summary only after this work.
  - Hypothesis: the earlier summary of the client led to the second change. The record does not show why the summary came earlier.
- **Script 9, seed 85.**
  - Observation: the missed rule is in the newest message of the user, which follows the packet word for word. The model did not test this rule.
  - Hypothesis: none. The first difference is a test time before the packet.
- **Script 9, seed 86.**
  - Observation: the model wrote a file with wrong quotation marks before the first packet. The same fault is in `off`. The copy of the file in the packet was current.
    With the first packet, the model added its own test, and this test had a wrong expected value. The test then failed.
    At that time, the step that added the test was no longer in the messages. The packet showed the test file, and named it as edited.
    But the packet did not say that this edit belongs to the current request. In its thinking, the model asked if the test was there before.
    It then looked for a reason for the wrong value until the client made a summary and the tokens ended.
  - Hypothesis: the missing fact made the model trust its own wrong test. The model, not the program, made these steps, so the rule for a cause is not met.

### The two recovered runs

- **Script 3, seed 87.**
  - Observation: the wrong part was in both runs before the packet. In `off`, the summary of the client recorded this work as complete.
    In `layer1`, the client made no summary. The model read the first message of the user again in the packet and corrected two files.
  - Hypothesis: the exact words of the user in the packet helped, where a summary did not.
- **Script 11, seed 85.**
  - Observation: `layer1` corrected the wrong part at reply 18. The first packet came at reply 22. So the packet did not make this correction.
  - The form still gives "not established", because the run has a packet.

In an extra count, the client made a summary in 30 of 54 runs of `off` and in 24 of 54 runs of `layer1`. The effect of this difference is not known.

## The files that the model read again

| Copy in the packet | Reads |
| --- | ---: |
| equal, all lines | 9 |
| equal, only some lines read | 0 |
| not equal, a newer step changed the file | 4 |
| not equal, no newer change | 3 |
| not known | 0 |
| all | 16 |

The author read the 3 cases of "not equal, no newer change". All three are in script 3 with seed 87.
There, a shell command after the messages of the packet had written the files again. The script counts only the write and edit tools, so it does not see this command.
So all 16 copies were complete, and each one was current for the part of the session that the packet covers.
In 9 of the 16 reads, the model did not need the read. The records do not show why it read these files.

## The cost

`layer1` used 2,132 more GPU seconds than `off`, which is 12.2 %.

| Pairs | Number | GPU seconds, `off` | GPU seconds, `layer1` | Extra | Generated tokens, `off` | Generated tokens, `layer1` | Extra |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| older, with a packet | 21 | 7,804 | 8,776 | 972 | 329,199 | 377,707 | 48,508 |
| older, no packet | 15 | 5,688 | 5,793 | 105 | 251,091 | 259,277 | 8,186 |
| newer, with a packet | 6 | 1,561 | 2,245 | 684 | 67,040 | 97,254 | 30,214 |
| newer, no packet | 12 | 2,422 | 2,793 | 371 | 102,280 | 118,659 | 16,379 |
| all | 54 | 17,475 | 19,607 | 2,132 | 749,610 | 852,897 | 103,287 |

| Pairs | Engine calls, `off` | Engine calls, `layer1` | Seconds of generation, `off` | Seconds of generation, `layer1` | Seconds of prompt reading, `off` | Seconds of prompt reading, `layer1` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| older, with a packet | 916 | 892 | 6,913 | 7,939 | 832 | 793 |
| older, no packet | 460 | 458 | 5,299 | 5,462 | 365 | 309 |
| newer, with a packet | 220 | 263 | 1,401 | 2,039 | 148 | 191 |
| newer, no packet | 403 | 425 | 2,178 | 2,531 | 221 | 237 |

**Observations.**

- The older scripts have 1,077 of the extra seconds, and the newer scripts have 1,054. Rounding makes the sum one second less than the total.
- The pairs with a packet have about 1,656 of the extra seconds, or 78 %. The pairs with no packet have about 476, or 22 %.
- The extra time is generation. The time to read the prompts is 1,566 seconds in `off` and 1,530 in `layer1`.

**Hypothesis.** The packet leads to longer replies. The extra cost of the pairs with no packet shows that such a difference can also come without a packet.

## The scripts 13 to 18

No run of the three arms delivered one of these scripts. The second program gives these counts:

| Script | Runs | Runs that received the rule | Result files | Equal to the expected file | Equal to the reference without the correction step | Expected file after a correction of the input rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 | 9 | 9 | 9 | 0 | 9 | 9 |
| 14 | 9 | 9 | 9 | 0 | 9 | 9 |
| 15 | 9 | 9 | 8 | 0 | 3 | 3 |
| 16 | 9 | 9 | 9 | 0 | 9 | 9 |
| 17 | 9 | 9 | 9 | 0 | 9 | 9 |
| 18 | 9 | 9 | 7 | 0 | 7 | 7 |
| all | 54 | 54 | 51 | 0 | 46 | 46 |

The last column is a test of the runs' own programs. The second program corrected the input rows first and then started the program of the run.

**Established, by the second rule for a cause.**

- In 46 of the 51 files, the only fault is the missing step that corrects the input rows. With this step, the own program of the run writes exactly the expected file.
- The other 5 files, all from script 15, have the same missing step and one more difference. One sentence of the request permits two readings.
  The reference uses one reading, and one function in these 5 programs uses the other one.
  With the function of the reference and the corrected rows, all 5 programs write exactly the expected file.
- Three runs wrote no result file: one of script 15 in `layer1`, and two of script 18 in `bare`.

In 50 of the 54 runs, this requirement is the only unmet one. The other 4 runs have 2 or 3 unmet requirements.

**Observations.** The request does not say that the given program leaves out a rule of the documents, and no starting test shows it.
All 54 runs received the rule in a tool result. So the failure is not that the rule never came to the model.

**Hypothesis.** The words of the request cause the missing step. No record tests another wording.

A separate work item corrects these requests before the next integrated round. This page makes no promise about its result.
Until then, these six scripts cannot separate two arms. They used 9,020 of the 37,081 GPU seconds of `off` and `layer1`.

## Observations, hypotheses and established causes

| Statement | State |
| --- | --- |
| The packet did not cause the failure in 4 of the 7 harmed runs, because these runs had none | established |
| The missing step is the only fault in 46 result files of the scripts 13 to 18 | established |
| One sentence of script 15 permits two readings, and 5 programs use the other reading | established |
| The words of the requests 13 to 18 cause the missing step | hypothesis |
| The packet harms or helps the 27 runs that have one | hypothesis, in both directions |
| The missing fact in the state table led to the failure in script 9 with seed 86 | hypothesis |
| An early summary by the client led to the failure in script 4 with seed 87 | hypothesis |
| The exact words of the user in the packet led to the correction in script 3 with seed 87 | hypothesis |
| The packet leads to longer replies | hypothesis |

The records do not separate a limit of the model from the other explanations. This page does not name it as a cause.

## Defects

**The author found one repairable gap of `CompiledPrompt`.** The state table gives a row for each file that any task of the session changed.
The row has the newest action, but it does not say if the current request or an earlier one made this change.
The place in the code is the function `fileRows` in [compiler.go](https://github.com/inferstep/ATLAS/blob/research/4.0/compiled-prompt/services/proxy/internal/compiler/compiler.go). The rows for commands use only the current request, so they do not have this gap.
The records do not show that the gap caused a failure. This page does not repair it. It gets its own work item, for a session that did not read the hidden checks.

The author found no other defect of `CompiledPrompt` or `SessionScope` in the records that were read.
These records are the 9 changed pairs and the 16 files that the model read again. The author did not read the packets of the other 22 pairs.

The private task suite has one defect: the sentence of script 15 that permits two readings. The requests of the scripts 13 to 18 are a suspected defect.
Both belong to the separate work item for these scripts.

## No removal

Nothing is removed. Rule 2 of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) is not met, because it needs all required partner parts to be active.
`SessionRank` and `SessionRecall` were off in the round. The rule also needs a search that finds no repairable defect, and this search found a gap. So `CompiledPrompt` and `SessionScope` stay off and eligible, as the results page says.

## Next experiment

**Question.** Does the packet change the delivery of a session from the same state?

**Form.** This experiment meets the first condition of [an established cause](#when-a-cause-is-established). It needs a registration before its first reply.

- **States**: the first request with a packet in each of the 21 `layer1` runs of the older scripts that have one. The selection uses no outcome.
  The newer scripts are left out, because no arm can deliver them now.
- **First step, with no GPU**: build the workspace and the session of each state from the stored records. Compare its next request with the stored one.
- **Arms**, each to the end of the session:
  1. with the packet;
  2. without the packet;
  3. without the packet again, with the same seed. This arm gives the difference by chance.
- **Packet**: the packet of the commit that the registration names, with or without a repair of the gap above. All states use the same one.
- **Seeds**: one new seed for each state.
- **Cost**: at most about 7.3 GPU hours. This is 63 complete runs with the mean of 418 GPU seconds of these 21 runs. A continuation is shorter.

**Result that changes the decision.** The registration sets the test and its limit before the first reply.

- Arm 1 delivers less than arm 2, and the difference is larger than between arm 2 and arm 3: the packet harms. Then find the part of the packet and repair it before the next integrated round.
- Each other result: this experiment gives no reason to change the packet. The next integrated round decides, with all partner parts on.

**Stop rule.** One pass. No state, seed or arm is added after the first reply.
Stop before the first reply when fewer than 15 of the 21 states give a request that is equal to the stored one. Then there is no result, and the packet stays as it is.

Such a result cannot remove a mechanism, because the partner parts are off in these states.

## Who read the private checks

The planning session and the session that wrote this page read hidden checks, expected values and reference solutions of these scripts.
The review session can read them too. A session that read them must not:

- tune a mechanism, a selector, a stop rule or the text of the packet on these 18 scripts;
- select the states, the seeds or the limits of the next experiment after a look at more outcomes.

Another session registers the next experiment and does it.

## Limits

- The splits on this page were not registered before the round. They have no test and no p value.
- The author alone did the reading, and knew the arm and the grade of each run.
- "No such fact found" is a result of reading. It does not prove that each packet is correct.
- The place of the first difference is not a cause. In 5 of the 7 harmed pairs, a tool result differs before or without a packet.
- The round tested `CompiledPrompt` and `SessionScope` as one unit. No result on this page separates them.
- The scripts are development tasks. A rule from these runs needs fresh runs before a decision.
- The private records and the second program stay on the development server. This page names no task and shows no task text.
