# The evidence chain: design and baseline count

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-21. [Issue #1769](https://github.com/inferstep/ATLAS/issues/1769).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the evidence chain left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1, and [ADR 0031](../../adr/0031-the-evidence-chain-leaves-release-4-0.md)). Its code and its tests are under the tag `research/4.0/evidence-chain`.

The evidence chain is a research configuration of the endpoint. The model runs its tests with the tools of the client, and ATLAS uses only the results that the client sends.
This page was part 1 of 5: the design, and a baseline count on stored runs. The endpoint now also has part 2 (the work state block), part 3 (the repair) and part 4 (the completion note).
One switch controls them, and it is off.

**The answer in short.** The model already starts tests: 54 of 88 completion claims follow a collected test, and 32 follow a meaningful one.
Only 2 of 48 runs have a failed test after a change, so a repair has little input.
Thus part 2 first checked if a short block of facts gives more relevant tests. That check gave "not reached". [The note of 2026-12-22](#note-of-2026-12-22-the-check-sets-the-priority) tells why the repair is built.

## Definitions of the baseline count

This section was committed before the count ran. It does not change after that commit.

The count reads the 48 final bare runs of the [v4 calibration](development-split-v4-calibration.md): the 24 v4 tasks, seeds 1 and 2.
A bare run has the client and the engine, and no ATLAS between them. The count reads no grade and no field of a hidden check.

**What the build saw before this commit.** The build saw the published totals of the v4 calibration: 60 of 1,212 work requests carry a meaningful result.
It also saw the totals of the 143 test results behind that number: 54 collected no test, and 58 had a non-zero exit status.
It read no command, no result text and no reply of these runs. It did not see a number that this page defines.

| Term | Definition |
| --- | --- |
| Typed message | A user row that the client did not write itself. The client writes the output-limit row, the row after an interrupted reply, the system update, the summary requests and the checkpoint. |
| Turn | It starts when a new typed message is at the end of the messages of a work request. It ends before the next typed message, or at the end of the run. |
| Applied file change | A result of the client tool `write` or `edit` that is not an error. A file that a shell command writes does not count, because the endpoint cannot see it with certainty. |
| Completion claim | The last reply of a turn with at least one applied file change, when the reply has no tool call and the finish reason `stop`. A reply to a summary request is not a claim. |
| Test result | The first arrival of the result of a shell command that is a test by the frozen [fact 1 rule](client-fact-rules.md#the-signs-of-each-rule). |
| Result with no collected test | A test result that says that no test was found, that the runner is missing, or that the collection stopped with an error. A result of class C6 is also in this group. |
| Meaningful test result | A test result of class C2, C3a or C4 by the [blind classifier](client-test-evidence-reconciliation.md#classes-of-clean-test-observations). The classifier gives a class for each exit status here, as in the v4 calibration. |
| Result that follows the work | A test result after the last applied file change of the turn and before the claim. For a turn with no claim, the limit is the end of the turn. |
| Hidden exit status | The exit status of a command line is the status of its last command. The status is hidden when the part after the last `;`, <code>&#124;</code>, <code>&#124;&#124;</code>, `&` or new line is not a test by the fact 1 rule. Text in quotes and in a here-document does not split the line. |
| Failed check of the chain | A test result after an applied file change of the same turn, with at least one collected test, a last line `Exit code: N` with N above 0, and a status that is not hidden. |

A test result outside the test rule of the classifier has no class. It counts as "not meaningful", and the count gives the number of such results.
A run with no claim has no "first claim". A meaningful result at any place of that run counts as "before the first claim", and the count gives the number of such runs.

The count gives these numbers, each with its numerator and its denominator:

1. runs with at least one meaningful test result before the first completion claim;
2. completion claims that follow a meaningful test result;
3. completion claims that follow a test result of any class with at least one collected test;
4. turns with a change that have no test command after the last change;
5. turns with a change that have a result with at least one collected test after the last change (the measure of the early sign);
6. turns with a failed check of the chain, and runs with at least one.

## Result of the count

The count ran on 2026-12-21, after the commit of the definitions. A second run gave the same output.

| Number | Count | Share |
| --- | ---: | ---: |
| 1. Runs with a meaningful test result before the first completion claim | 32 of 48 runs | 66.7 % |
| 2. Completion claims that follow a meaningful test result | 32 of 88 claims | 36.4 % |
| 3. Completion claims that follow a result of any class with a collected test | 54 of 88 claims | 61.4 % |
| 4. Turns with a change and no test command after the last change | 20 of 90 turns | 22.2 % |
| 5. Turns with a change and a collected test after the last change | 55 of 90 turns | 61.1 % |
| 6. Turns with a failed check of the chain | 2 of 90 turns | 2.2 % |
| 6. Runs with a failed check of the chain | 2 of 48 runs | 4.2 % |

These totals check the count:

- The number of turns is equal to the number of sent messages in each of the 48 runs. Each of the 90 turns has a change.
- 1 of 48 runs has no completion claim. No test result is without a class.
- The fact 1 rule finds 118 test results. The classifier finds 143. In 54 of them, no test was collected.
- No exit status of a test with an error was hidden by another command.

Input and script:

```text
9074385eb50c351078a37dd2d4c71597e9bb78ce0121fa98003e378cf40992bf  runs.jsonl
a5f5e8ffa96b76e30f737e49094d2ef449e530ea6c477d89bea94e12cf3b5402  evidence_chain_count.py
```

The script is [`scripts/research/evidence_chain_count.py`](../../../scripts/research/evidence_chain_count.py) of the commit `32d0d3d9`.
Run it in client image 17. Its arguments are the folder of the final runs, the coverage folder of the v4 calibration and the suite of `phase0-development-split-v4`.
The output and the script of the second look are in the private folder `gf1329-count` on the development server.

### A second look, after the count

This part was made after the numbers above were known. It is not a registered count, and it does not replace a number of the table.

**The fact 1 rule misses a command that starts with a variable.** The classifier sees 25 results that the rule does not see.
Each of these commands has the form `PYTHONPATH=. pytest`. The rule looks for the name of the test program at the start of the command.

The same count, with such variables removed before the rule reads the command:

| Number | Frozen rule | Variables removed |
| --- | ---: | ---: |
| Test results | 118 | 143 |
| 1. Runs with a meaningful result before the first claim | 32 of 48 | 48 of 48 |
| 2. Claims that follow a meaningful result | 32 of 88 | 48 of 88 |
| 3. Claims that follow a collected test | 54 of 88 | 75 of 88 |
| 4. Turns with a change and no test command after the last change | 20 of 90 | 14 of 90 |
| 5. Turns with a change and a collected test after the last change | 55 of 90 | 76 of 90 |
| 6. Runs with a failed check of the chain | 2 of 48 | 4 of 48 |

The change is safe on the [reference rows](client-fact-rules.md#e-row-units-and-counts) of the frozen rule: it changes the answer of 0 of 2,323 shell rows.

**All 54 results with no collected test have one cause.** The command was `pytest` with no `python3 -m` and no `PYTHONPATH`.
The import of a module of the workspace then failed. Each of the 48 runs has at least one such result.
The model usually repaired the command itself: each run had a meaningful result before its first claim, with the variables removed.

**The script of the round gives the same two numbers.** `evidence_chain_round.py` counts 143 test results in these 48 runs, and 48 of 48 runs with a meaningful result before the first claim.
The table of the frozen rule has 118 results and 32 of 48 runs, because the frozen rule misses the 25 commands with a variable.
Each of the 143 results has a class.

**On the 36 older tasks, 16 of 303 test results have no class.** The records are the 216 stored runs of the [third output-limit round](output-limit-test-third-round-results.md).
All 16 have one cause. The command is a program whose own output reports test cases, and only the frozen rule reads such a program as a test.
The classifier gives a class only to a command with a test program or a test file. The script counts these results as not meaningful, and it prints their number.

### What the numbers mean for the design

- **The repair part has little input in the bare arm.** Fewer than 5 of 48 runs have a failed check, by both readings.
  So [the early sign](#the-early-sign-a-gate-of-part-2) sets the priority of the repair.
- The bare arm delivered 22 of 48 runs ([calibration](development-split-v4-calibration.md#delivery)). So 26 runs were not delivered, and at most 4 of them can have a failed check.
  At least 22 failed runs show the endpoint no failed test. More repair stages cannot reach these runs. A better test can.
- The model already starts tests. By the second look, 75 of 88 claims follow a collected test, but only 48 follow a meaningful one.
  Of the other 27 claims, 26 follow only a test of the old behaviour (class C1), and 1 follows only a changed starting test that does not check the request (class C3b).
  The request in the block therefore asks for a test of the current request, not for "a test".
- The published 5.0 % (60 of 1,212 work requests) is the wrong measure for this chain. One run has about 25 work requests, and one good test for each claim is enough.
- The work state must not say that no test ran when the rule only missed it. By the frozen rule, 6 of 90 turns get this wrong statement.
  So the chain removes the variables first, and the block says "recognized".

These are observations on one model, one client and 24 tasks that each start with a failing test. They do not show a cause of a failed run.

## Design: the parts

The evidence chain has five parts. Each one uses facts that the client already sent. The client runs each test, with its own tools and permissions.

| Part | In or out | Reason |
| --- | --- | --- |
| Work state block | In | The model gets the facts of its own turn in one place (Part 3a, 3a.5). |
| Request for a relevant test | In | By the second look, 26 of 88 claims follow only a test of the old behaviour, and 13 follow no collected test. |
| Checked fact of the chain | In | It is the only input of the repair. The registered rule finds almost no failure. |
| Repair by PR-CoT and Refinement | In | It uses the real error of the client (Part 4, 4.3). |
| Completion note | In | The user sees if a test ran after the last change (Part 3, 3.11). |
| Scored round and ablation | Out | [#1770](https://github.com/inferstep/ATLAS/issues/1770) and [#1771](https://github.com/inferstep/ATLAS/issues/1771) do them after part 5. |
| Change of a product default | Out | Only a measured gain changes a default ([ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md)). |
| First-reply candidates, self-check score and check sub-turn | Out | They act before the client gives a result, so they use no evidence of the client. |
| A tool call that ATLAS writes | Out | The client owns the tools. |
| A second model call that asks for evidence, and a held final reply | Out | The project owner removed both on 2026-11-11. |
| A forced end of a turn on a clean test | Out | A clean exit is no proof, and [no sign of finished work](end-of-work-signs.md#result) was found. |
| A MARS or CePO system | Out | Only the link is recorded, in [the repair](#the-repair). |
| A change of `CheckedState`, `FailedChecks` or a registered threshold | Out | Earlier results depend on them. |

## The switch

**Note of 2026-12-25:** `ATLAS_CANDIDATES` is removed ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)), and its code is under the tag `research/4.0/candidate-step`.
The Compose file and the guides now name `ATLAS_EVIDENCE_CHAIN`. The text below is from before that change.

One switch controls the full chain: the field `EvidenceChain` of `ChatCompletions`.
The endpoint command reads it from `ATLAS_EVIDENCE_CHAIN`, with the default `false`, in the same way as `ATLAS_CANDIDATES`.
Only `services/proxy/README.md` documents it, as a research setting. The Compose file and the installation guides do not name it.

- **Off:** each engine request and each client reply has the same bytes as today. A test proves it.
- **On:** the block, the repair and the completion note are active. With `ATLAS_CANDIDATES` off, V3 gets no request before a failed test at the client.
- **On, together with `ATLAS_CANDIDATES`:** the endpoint does not start and names the two settings. No arm measures this pair.
- From part 3, the switch also makes the endpoint read the address and the limits of V3. A wrong value is then an error at the start.
- Continuous integration tests both positions.
- The base in both positions is the product default of today, with `ReturnCutReasoning` on.

## The work state block

The endpoint adds the block to the last message of the engine request, by the pattern of `services/proxy/internal/endpoint/cut_reasoning.go`.
The client history, the session store and the records do not change. Each request gets a new block, so blocks do not accumulate.

The form of the block:

```text
Work state of this turn (facts from the messages):
- Changed files: <names>
- Test command after the last change: <none recognized | recognized>
- Last test command: <exit line of the client | the client gave no exit line | the exit status is hidden by a later command>
- First error line of that test: <text>
- That test command collected no test.
<the request for a relevant test>
```

Rules of the block:

1. It appears only in a turn with at least one applied file change.
2. It does not appear in a compaction request, in a title request or at Level 0.
3. A line with no fact is left out. The two last facts appear only when the result shows them.
4. The exit line and the error line are the exact text of the client. The error line stops at 200 characters.
   It is the first line of the result that starts with `E ` or that holds a name that ends with `Error` or `Exception`.
5. The block names at most 10 files, the latest first, and then the number of other files.
6. The text of ATLAS in the block never says "passed", "verified", "complete" or a word with that meaning. A test holds the list of these words.
7. The facts come from the messages of the client before masking. After a compaction, the block uses only the messages that the client still sends.
8. The cut reasoning comes first and the block after it. When the request does not fit the token budget (Part 3, 3.7), the endpoint sends the request without the block and logs that.
   The rule for the cut reasoning then applies as today.

The block changes the end of the prompt. The next request has no block at that place, so the engine reads the last message and the reply again.
The early check measures this cost.

## The request for a relevant test

The request is one sentence, the last line of the block. The text after the one change of the wording is:

```text
Before you report this work as finished, run a test of the current request with your tools: a test of the project or, if there is none, a command with assert statements that compare the result with the request.
```

- It appears while no test command with at least one collected test ran after the last change.
- It is left out after three shell commands since the last change. A workspace with no possible test then causes no loop.
- It is in a function of its own, so the ablation can remove it alone.

**The difference from the deleted evidence request.** The project owner removed the evidence request on 2026-11-11. That tool made a second model call and held the final reply.
This sentence makes no second model call, holds no reply, adds no turn and writes no tool call. The model can ignore it, and the client then gets the reply as it is.
The client runs the test, so [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) stays true: ATLAS runs no code of the model.
On 2026-12-21, the project owner asked if ATLAS should encourage relevant verification through the client, with its execution and permissions unchanged. This part tests that.

The sentence is an instruction in the sense of [ADR 0008](../../adr/0008-harness-mechanisms-over-model-instructions.md), not a mechanism.
A model can fail to follow it. No correctness property depends on it.

## The checked fact of the chain

**Which command is a test.** The frozen [fact 1 rule](client-fact-rules.md#the-signs-of-each-rule) decides.
Part 2 ports it to `services/proxy/internal/shellcmd` and shows that the port agrees with the frozen rule on the 2,323 reference rows.
The chain gives the rule a command without the variables before a program name. [The second look](#a-second-look-after-the-count) gives the reason.
This is a step before the rule. The frozen rule and its script do not change.

**What is a failed check.** All of these are true:

- The test command ran after an applied file change in the open turn.
- The client gave an exit line with a number above 0.
- The status belongs to the test. A part after `;`, a pipe, `||`, `&` or a new line hides it.
- The test collected at least one test. A Python run that stopped at an import error or a syntax error of a file also counts as no collected test.

A hidden status, a result that the endpoint cannot read and a test run that stopped in the collection are not failures.
So an import error in the collection starts no repair. The block still shows its error line to the model.
The rule for the import error and the syntax error is only in the repair. The block and the counts of this page do not use it.

**Why a rule of its own.** The registered rule in `services/proxy/internal/verifier/checked.go` needs the name of a changed file or of its test in the command.
It found a failure in 1 of 48 runs, although 58 of 143 test results had a non-zero exit status.
`CheckedState` and `FailedChecks` do not change, because earlier results use them.

Fact 2 (pass or fail) and fact 3 (does an edit apply) stay [dropped](client-fact-rules.md#fact-2-dropped). The chain states an exit line. It does not say that a test passed.

## The repair

The repair starts only at a code write or a code edit, in a turn with at least one failed check of the chain.
The endpoint sends V3 a turn request (`wire.V3Turn`) with these data for each failure:

- the code of the same file before the failure, from the messages of the client;
- the real result text of the client.

When the messages do not show that code, the endpoint sends no request.
The limits of the candidate step also apply: the profile must recognize the client version, and the file must be a code file with 10 lines or more.

The list `stages` in `services/proxy/internal/candidates/turn.go` stays as it is for `ATLAS_CANDIDATES`. The chain uses its own list:

| Failed checks in the turn | List of today | List of the chain |
| ---: | --- | --- |
| 0 | first reply path | no request |
| 1 | `pr_cot` | `pr_cot` |
| 2 | `refinement` | `refinement` |
| 3 | `candidates` | `pr_cot` |
| 4 | `pr_cot` | `refinement` |
| 5 | `refinement` | `pr_cot` |
| 6 or more | stop | stop |

- The stage that makes three new candidates and the first-reply path are out.
- The repair stops after six failed checks in a turn (Part 3c, 3c.4). One request has at most two repairs, also when `ATLAS_V3_REPAIRS` is higher.
  The code changes of one reply share these two repairs.
- When V3 does not answer or gives no valid code, the client gets the reply of the model.
- ATLAS does not run the repaired code. The next test at the client shows if the repair helped.

**The link to MARS and CePO.** Stage 1A of that investigation is on hold. Its criticism part can later be tested as this repair step, with the real error of the client as the criticism.
No such system is built here, and this page registers no test of it.

## The end of the work

The chain never ends a turn and never holds a reply. [The count of signs](end-of-work-signs.md#result) found no sign that the work is finished.
For example, the sign "checked" was correct in 0.631 of its periods on the first tasks, and it had 1 period on the new tasks.

The completion note is for the user. Rules write it, not the model. The endpoint adds it to the final reply of a turn with a change:

```text
ATLAS note: changed files: <names>. <the second sentence>
```

The note is one line, after an empty line. The second sentence is one of these:

- `No test command was recognized after the last change.`
- `The last test command after the last change ended with "<exit line>".`
- `The client gave no exit line for the last test command after the last change.`
- `The exit status of the last test command after the last change is hidden by a later command.`

When that test collected no test, the note also says `That command collected no test.` It never says that a test passed.
The names follow the rules of [the block](#the-work-state-block): at most 10 files, the latest first, and then `and N more`. A new line in a file name becomes a space.

**Replies with no note:**

- a reply in a turn with no change, and a reply with a tool call;
- a reply with a finish reason other than `stop`, for example a reply that the output limit cut;
- a reply to a summary request or to a title request;
- a reply for which the endpoint sent the unchanged body of the client (Level 0, or after a fault of the endpoint).

**The model does not see the note.** The client sends the note back in its history. The endpoint removes it from the assistant rows and from the checkpoint row, on each path to the engine.
A user row that quotes the note does not change. The session store saves the reply without the note, so it finds the turn again.

**The grader reads the reply before the note.** The function `reply_text` in `scripts/eval/phase0_relay.py` removes the note. A test uses the same text as the test of the endpoint.

**Limits:**

- The note uses only the messages that the client still sends. After a compaction, a change from before it is not visible.
  Then the note does not name that file. When no other change is visible, the reply gets no note. [The harm replay](#result-of-the-harm-replay-of-part-4) counts both.
- The endpoint does not remove a note from a tool result. So the reply of a subagent can carry its note to the main model. The 264 stored runs have no subagent session.
- The note names each file that `write` or `edit` changed, also when a shell command removed it later. It does not name a file that only a shell command changed.

## How the earlier findings enter the design

The findings are from the [reconciliation of client test evidence](client-test-evidence-reconciliation.md).

| Finding | What the design does |
| --- | --- |
| A clean exit is no proof. Clean runs of old tests had correct work in 93.2 % and 98.1 % of cases, and commands that test nothing had it in 4 of 4. | No part acts on a clean exit. The block and the note give the exit line only. |
| The class of a test is not visible to the endpoint. It could identify 43.7 % and 51.7 % of the runs. | No rule of the chain reads a class. Only the private count after a round uses classes. |
| Many clean tests check the old behaviour: 67.8 % and 52.7 %. | The sentence asks for a test of the current request. A result of an old test starts no repair when it is clean, and it proves no completion. |
| 0 of 19 later messages had a starting test of the new behaviour. | The state starts again at each typed message. A test of an earlier turn does not count. |
| Model-written tests can share the mistake of the model: 4 of 44 were clean on wrong work. | A new test of the model is evidence for the model, not a verdict of ATLAS. |
| `pip list` with a search for `pytest` counted as a test in 4 cases. | The chain uses the frozen fact 1 rule, not a search for a word. |
| 21 of 21 clean results came from 10 events, because each request counted again. | A result counts one time, at its first arrival. |
| 20 of 21 undelivered runs had no unrepaired failed check. | The early check counts the start of tests first. The round reports the failed checks on wrong work. |

One limit stays. An old test that fails after a change starts a repair, because the endpoint cannot see the class.
This can be correct (the change broke old behaviour) or wrong (the request changed that behaviour). The harm replay of part 3 counts both.

## The early sign, a gate of part 2

**The check is no measurement of a gain.** It reads no grade and gives no scored result.
The [page of the check](evidence-chain-early-check.md) has its rules, the harm replay and the result.
**Result on 2026-12-22: "not reached".** The two checks failed. The list below is the recorded rule, and [the note after it](#note-of-2026-12-22-the-check-sets-the-priority) changes its effect on part 3.

- **Tasks:** 8 of the 36 tasks that `phase0-development-split-v4` took from the split before it. The 24 new tasks stay unseen for the wording.
- **Draw:** sort the 36 task names by the SHA-256 of the text `1329:<task name>`, in lower-case hexadecimal. The first 8 are for the first check, and the next 8 for the second. The draw uses no grade.
- **Runs:** seed 1329001, both positions of the switch, 16 runs.
- **Measure:** the share of the turns with a file change that have a collected test after the last change and before the final reply. The rule of [the checked fact](#the-checked-fact-of-the-chain) reads the commands.
- **Continue to part 3** when the share with the switch on is at least 50 %. It must also not be lower than the share with the switch off.
- **If not:** change the wording one time. Repeat with seed 1329002 on the second 8 tasks.
- **If the second check also fails:** part 2 reports "not reached", and part 3 does not start.

The check also reports these numbers for both positions. They have no limit:

- the generated tokens for each run;
- the prompt tokens that the engine read again for each request;
- the turns and the runs with a failed check, because the repair needs them;
- the test calls that collected no test.

The bare arm of this page has 61.1 % for the same measure, and 84.4 % with the variables removed. So 50 % is a low limit when tasks start with a test.
Most of the 36 tasks start with no test. Thus the comparison with the switch off is the important half of the rule. With 8 pairs, only a large effect is visible.

### Note of 2026-12-22: the check sets the priority

The result "not reached" stays, and so do the rules and the counts. The result does not stop part 3. It sets the priority of part 3: low.

- By [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 3, a proxy number cannot stop a mechanism whose entry rule is a live test of delivery or efficiency. The share of turns with a test is a proxy number.
- The repair enters the product only after a measured gain in live runs. The integrated round ([#1770](https://github.com/inferstep/ATLAS/issues/1770)) does that test, and it needs the repair as a part of its configuration.
- So part 3 is built behind the switch, and the switch stays off.

**The input of the repair.** The early check and [the harm replay](#result-of-the-harm-replay-of-part-3) give these counts:

| Records | Turns with a failed check | Runs with a failed check | Runs with a repair start | Tasks with a repair start |
| --- | ---: | ---: | ---: | ---: |
| Early check, switch on | 2 of 26 | 2 of 16 | not counted | not counted |
| Early check, switch off | 0 of 26 | 0 of 16 | not counted | not counted |
| The 216 runs of the harm replay | not counted | not counted | 15 of 216 | 8 of 36 |

This input is enough for a test in the integrated round: ADR 0027, rule 2, needs a mechanism that acts in four tasks or more.
A gain from the repair alone is not expected, because the repair can act in about 7 % of the runs.

## The harm replay

Each replay reads stored records on the processor. It sends no request to a model.

| Part | Records | Counts | What stops the part |
| --- | --- | --- | --- |
| 2, block | The 216 runs of the third [output-limit round](output-limit-test-third-round-results.md), which use the 36 tasks. Also the 48 bare runs of this page, for machine counts only. | Requests with a block, blocks in a turn with no change, wrong statements in the sample, requests over the budget, forbidden words, and the added characters. | One block in a turn with no change, one wrong statement, one request over the budget or one forbidden word. |
| 3, repair | The same records. | Code changes after a failed check, the stage of each one, repairs with no failure of that turn, and failures of an old test that the request made wrong. | One repair with no failed check of the open turn, or from a hidden status, or from a run with no collected test. |
| 4, note | The final replies of the same records. | Final replies with a note, notes in a turn with no change, wrong statements in the sample, and replies that differ after the harness removes the note. | One note in a turn with no change, one wrong statement or one reply that differs. |

- **Sample:** 100 blocks (part 2), all repair starts up to 100 (part 3) and 100 notes (part 4) from the 216 runs. The order is the SHA-256 of `1329:<run>:<request number>`.
- A person or a second reader compares each statement of the sample with the messages. The second reader does not see the code of the rule.
- A stop holds the part until its cause is repaired. Then the full replay runs again with the next 100 of the order.

### Result of the harm replay of part 3

The replay ran on 2026-12-22. **The final replay has no stop.** `TestEvidenceChainReplay` sends each stored client request through the route of the endpoint, with the switch on.
The test answers the calls to the engine and to V3 itself. The model reply is the stored reply, so the repairs do not run here.
A second rule in the test, written apart from the product rule, finds the failed checks for the comparison.

```sh
cd services/proxy
ATLAS_REPAIR_REPLAY_RUNS="$RUNS" ATLAS_REPAIR_REPLAY_STARTS="$STARTS" \
  go test ./internal/endpoint -run TestEvidenceChainReplay -v -timeout 100m
```

| Count | 216 runs | 48 bare runs |
| --- | ---: | ---: |
| Requests with a reply | 4,312 | 1,259 |
| Code changes after a failed check | 18 | 5 |
| Of these, at the stage `pr_cot` | 17 | 5 |
| Of these, at the stage `refinement` | 1 | 0 |
| Repair starts | 18 | 2 |
| Runs with a repair start | 15 | 2 |
| Tasks with a repair start | 8 | 2 |
| Repairs with no failed check of the open turn | 0 | 0 |
| Repairs from a hidden status | 0 | 0 |
| Repairs from a run with no collected test | 0 | 0 |
| Failures of an old test that the request made wrong | 0 | not read |

Three code changes of the bare runs started no repair, because the limits of [the repair](#the-repair) left them out. The replay does not record which limit it was.

**The first replay had 6 stops in 21 repair starts, and both rules changed after it.**

- 5 of the 6 stops were mistakes of the second rule, not wrong starts. A program ended with a failed assert (`AssertionError`), and its command has no test name.
  The frozen fact 1 rule counts such a program as a test. The second rule did not, so it was made wider: it now also counts `AssertionError` in the result as a test.
- 1 of the 6 stops was a wrong start. A Python test file stopped at an import error or a syntax error before its first test, and the text of such a stop is not in the rule for "no collected test".
- A comparison of the lists of starts showed two more wrong starts with this cause, which the second rule had not marked. So the first replay had three wrong starts, in two runs. Both rules now know these stops.

Then the full replay ran again. The three wrong starts are gone, and the 5 starts are in the final 18.
The second rule changed after its first result, so the 0 stops of the final replay are not an independent proof. The second reader checked all 18 starts without the two rules.
The 216 runs have only 18 starts, so there is no next group of 100.

**The second reader.** A model session compared all 18 repair starts of the 216 runs with the messages. It had the conditions in words, and it did not see the code of the rules.

| Question for the 18 starts | Answer |
| --- | ---: |
| Each named failure is a failed check of the open turn | 18 |
| A failed check is missing | 0 |
| The code before each failure and the result text agree with the messages | 18 |
| The failed test is an old test, and the request made it wrong | 0 |
| The change is in a test file | 11 |
| The change is in a product file | 7 |

For two starts, the open turn shows only an edit of the file. A read of the file in an earlier turn of the same request gives the rest.

**What the reader saw about the use of the repair:**

- In 13 starts, the cause was a mistake in a test that the model wrote. In 2 starts, it was a defect of the product code. In 3 starts, the test file did not import the new function.
- In 5 of the 7 starts with a product file, the wrong part was the self-test at the end of that file.
- In 1 start, a later run of the changed file had already ended without an error. The design counts each failed check of the turn, so the repair still starts.
- The starts are not independent cases. Two pairs of runs have the same or almost the same messages.

So most repairs would work on a test, not on the product code. This is one more reason to expect no gain from the repair alone.

### Result of the harm replay of part 4

The replay ran on 2026-12-22. **The first replay had no stop, so it is the final one.** It uses the same test as part 3, with the stored reply as the model reply.
The test writes each final reply to a private file. `reply_text` then removes the note and compares the text with the stored reply.
The outputs are in the private folder `gf1417-note` on the development server.

| Count | 216 runs | 48 bare runs |
| --- | ---: | ---: |
| Final replies | 352 | 88 |
| Final replies with a note | 291 | 68 |
| Notes in a turn with no change | 0 | 0 |
| Replies that differ after the harness removes the note | 0 | 0 |

A final reply here is a reply to a work request, with the finish reason `stop` and no tool call.
A second rule in the test finds the changes for the comparison. It is written apart from the product rule, but it reads the same messages.

| Second sentence of the note | 216 runs | 48 bare runs |
| --- | ---: | ---: |
| No test command was recognized | 125 | 8 |
| The client gave no exit line | 164 | 60 |
| An exit line | 2 | 0 |
| A hidden status, or a command that collected no test | 0 | 0 |

So the user almost never sees an exit line with this client. In the sample, clean test runs had no exit line.

**The effect of a compaction.** A count over all requests of a run also finds the changes from before a compaction.
The turns are those of [the baseline count](#definitions-of-the-baseline-count).

| Count | 216 runs | 48 bare runs |
| --- | ---: | ---: |
| Final replies of a turn with a change | 343 | 88 |
| Of these, with no note, because only messages from before the compaction show the change | 52 | 20 |
| Notes that do not name a file from before the compaction | 3 | 5 |

This limit comes from rule 7 of [the block](#the-work-state-block). The second sentence stays correct, because the last change is visible in each turn with a note.

**The second reader.** Model sessions compared the first 100 notes of the 216 runs with the messages that the endpoint got.
Four sessions read 25 notes each. They had the conditions in words, and they did not see the code of the rule.

| Statement of the 100 notes | Correct | Wrong | Unclear |
| --- | ---: | ---: | ---: |
| The changed files | 100 | 0 | 0 |
| The second sentence | 99 | 0 | 1 |

- **The unclear case:** after the last change, the model ran a short program that looked for double rows in the input data. It had no assert. The reader preferred "correct".
- The sample has only two forms of the second sentence: no recognized test, and no exit line. The Go tests cover the other forms.
- Some notes name a helper file that the model removed later with a shell command. This follows the rule, but it can confuse a user.
- The notes are not independent cases. Some pairs of runs have the same messages.

This result shows that the note is correct for the messages that the endpoint gets. It does not show that the note helps a user.

## What the integrated round reports

The round reports these numbers for each arm. [`scripts/research/evidence_chain_round.py`](../../../scripts/research/evidence_chain_round.py) reads all of them.
It removes the variables before a program name first, so a command with the form `PYTHONPATH=. pytest` is a test. No log field has "token" in its name, because the log filter masks such a field.

A **model call record** is a request record of the harness with the kind `engine_call`. An arm with no endpoint has none, so there it is a record with the kind `work`.

| Number | Log field or record |
| --- | --- |
| (a) Share of runs with a meaningful test result at the client before the first completion claim | The request records of the harness and the classes of the blind classifier. |
| (b) Share of test results with no collected test | The same records: "test results with no collected test" divided by "test results". The script also prints the test results with no class. |
| (c) Generated tokens of the checks, in two parts | `completion_tokens` of the model call records whose reply starts a test command. For a repair: the field `usage` of the log line `candidate request`. The first part leaves out the calls of V3, so no call counts two times. |
| (d) Prompt tokens that the engine read | `timings.prompt_n` in the reply of the model call records, with the calls of V3. The script also prints the part of the calls with no tools, such as the call for a title, because an arm with no endpoint has no model call record for them. |
| (e) Runs that the checks harmed | The pairs of task and seed that are delivered in the base arm and not with the chain, from the status and the grade in `runs.jsonl`. Of these, the runs with a block or a repair in the log. Beside them, the opposite pairs. |
| (f) Repairs that made correct work wrong | The log lines `candidate request` with the outcome `replaced`. The `request_id` of the line is the `request_id` of a `work` record. In this record, `observed` is the hidden check before the reply, and `grade` is the check after it. |
| (g) Failed checks on wrong work | The turns with a failed check of the chain in the runs that were not delivered, from the request records. |
| (h) Delivered work with no recognized test | The delivered runs whose last completion note says that no test command was recognized after the last change. Beside them, all delivered runs with a note. The note is in the reply of the `work` record. |

The script stops when a record has no field that a number needs. It prints "missing" for the numbers of the log when an arm has no log.
The relay of the harness records the `request_id` since part 5, so older records give no number (f).

[The end-to-end run](evidence-chain-end-to-end.md) shows that each field is there. It also gives the setting of V3 that the round must turn on: `ATLAS_V3_CAPTURE_POOL`.

Part 2 adds one log line `chat request` with the stage `work_state` and these fields:
`outcome` (`added`, `over_budget`), `changed_files`, `checks_after_change`, `none_collected`, `asked` and `added_chars`.
It holds no file name, no command and no result text.

Two runs of the same task and seed can also differ with no change of the system. So the number of harmed runs is only a gross count.
The round must give the opposite pairs beside it.

**Number (a) in a later round.** The classifier gives no class to an inline command with `assert`.
It also gives no class to a test program with no 'test' in its name.
So number (a) of the integrated round is [too low, most of all for `chain`](evidence-chain-loss-classes.md#no-class).
The published numbers and the files of the classifier do not change, because published pages name the files by SHA-256.
A later round that reports number (a) also gives two more values for each arm.
These are the count when the classifier selects each test, and the number of test results with no class.
[`scripts/research/evidence_chain_round.py`](../../../scripts/research/evidence_chain_round.py) prints the number of test results with no class.
The count with each test selected comes from `summarize()` in [`scripts/research/evidence_chain_loss_classes.py`](../../../scripts/research/evidence_chain_loss_classes.py), in the field `meaningful_with_all`.
The script of the later round imports this function. It does not run the file as a program, because that program stops when a total differs from the totals of the integrated round.
The count with each test selected is a lower limit, so a later round does not compare the arms by number (a).
A round that must compare the arms by this number first makes a corrected copy of the classifier.
The copy has a new version and a new SHA-256, and the registration of the round names it before the first scored run.

## The parts and their acceptance

Each part gets its own plan, which starts from this page.

**Part 1: this page and the baseline count.** No product code.

**Part 2: the switch, the block and the early check.**

1. With the switch off, a test shows equal bytes of the engine request and of the client reply.
2. Tests show each rule of [the block](#the-work-state-block) and of [the request](#the-request-for-a-relevant-test).
3. The port of the fact 1 rule agrees with the frozen rule on all 2,323 reference rows, with the variables kept and removed.
4. The harm replay of part 2 has no stop.
5. The early check gives its numbers, and the report says "continue" or "not reached".

**Part 3: the checked fact and the repair.** The first rule was that it starts only after "continue". [The note of 2026-12-22](#note-of-2026-12-22-the-check-sets-the-priority) replaces that rule.

1. Its plan gives the number of failed checks in the early check, and says if the repair has enough input.
2. Tests show each condition of a failed check, and that `CheckedState` and `FailedChecks` give the same answers as before.
3. V3 gets no request before a failed check, no request at six failed checks and no stage with new candidates.
4. When V3 fails or gives no valid code, the client gets the reply of the model.
5. The harm replay of part 3 has no stop. A smoke check runs with the V3 service beside the endpoint.

**Part 4: the completion note.**

1. The note is in each final reply of a turn with a change, and in no other reply, for stream and non-stream requests.
2. The grader gets the reply before the note. The engine request holds no note.
3. The session store finds the turn when the client sends the note back.
4. The harm replay of part 4 has no stop.

**Part 5: the end-to-end run with the switch on and off.**

[The end-to-end run](evidence-chain-end-to-end.md) has the rules and the result.

1. One small set of runs has both positions of the switch, with no scored result.
2. Each number of [the round](#what-the-integrated-round-reports) is found in the named field or record, in both arms.
3. With the switch off, the runs have no block, no repair and no note.
4. The switch stays off in the product. The integrated round decides about it by [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md).
