# In how many tasks can each small part act

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Rules and count of 2026-12-25. The rules were in a commit before the count.
[Issue #1199](https://github.com/inferstep/ATLAS/issues/1199) holds the decision that comes after the integrated rounds.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 7, section 7.8).

**Question.** In how many tasks would each of the eight small parts act, in runs that Level 1 did not deliver?

A part that acts in too few tasks cannot show a gain in a round. The round then uses its GPU hours and says nothing about the part.
This page gives the count for each part on the same stored runs. No model answers a request for this page.

**Answer.** Five parts act in four or more tasks: `ShortToolView` (33), `MaskingTuned` (27), `PlanElement` (18), `ApplyGate` (11) and `LoopChecks` (5).
Three parts are below four: `SyntaxCheck` (3), `SessionRuleGate` (0) and `SessionRowRepair` (0).
`PlanElement` needs the compiled prompt. `MaskingTuned` acted in no request with a packet.

## Words

- The **endpoint** is the program `atlas-endpoint` between the coding client and the model server.
- **Level 1** is the endpoint with its product default.
- A **small part** is one of the eight switches in the table below. Each one is off in the product.
- A **stored request** is a request of the client from a stored run. A **stored reply** is the reply that the client got for it.
- A **model request** is the request that the endpoint sends to the model server.
- A run is **delivered** when its row has the status `ok` and the grade `pass`. Each other run is **undelivered**.
- A **packet** is the short form of a long session. The compiled prompt sends it to the model in place of the older messages.
- A **pass** is one replay of all the stored requests.

## The rules

These rules are in a commit that is older than the count. A later change of a rule is named as an amendment, with its reason.

**The source.** The runs are the arm `level1` of [the evidence chain round](integrated-round-evidence-chain.md): 300 runs of 60 tasks, with the seeds 80 to 84.
The count reads the records only. The check of the records against the manifest of the round must pass before the first pass and after the last pass.
The count does not read the records of [the context method round](integrated-round-context-method.md).

**The main number.** The main number of a part is the number of tasks with one or more undelivered runs in which the part acts.
This is the rule "Count before the round" in [the registered run rules](../../../scripts/eval/README.md#registered-run-rules).
The limit is four tasks. A part gets the class "four or more" or "below four".

**When a part acts.** A part acts in a run when it acts in one or more stored requests of that run.

| Part | It acts in a stored request when |
| --- | --- |
| `MaskingTuned` | The model request differs from the model request with the switch off. The log field `kept_steps` alone is not enough. |
| `ShortToolView` | The tool texts (the field `tools`) of the model request differ from the tool texts with the switch off. |
| `LoopChecks` | The loop check stops the stored reply. Repeated output text and a repeated tool call have separate counts. |
| `ApplyGate` | The check fails an edit of the stored reply. |
| `SyntaxCheck` | The V3 service cannot parse a file that the stored reply writes. |
| `SessionRuleGate` | The check finds a tool call of the stored reply against a rule that the stored user typed. |
| `SessionRowRepair` | The check finds that the stored reply defines a name again that another file of the session has. |
| `PlanElement` | The model request has a plan. This needs a packet. |

**The settings.** Each part is counted alone. All other switches have the Level 1 settings.
There are two exceptions:

- `PlanElement` is counted only with the settings of `ATLAS_CONTEXT_METHOD=full`, because only a packet holds a plan.
- `MaskingTuned` is counted two times: with `ATLAS_CONTEXT_METHOD=off` and with the settings of `full`. In each case, only `MaskingTuned` differs between the two compared requests.

**The plan.** No model makes a plan here. A fixed plan of three lines takes its place, so each session with a packet gets a plan.
The count of `PlanElement` is thus the count of the runs in which a plan has a place. A model can also give no plan, so the count is an upper limit.

**Repeated output or a repeated tool call.** The loop check reads the text of a reply first.
When it stops a reply and the text of that reply repeats, the act is repeated output. Each other stop is a repeated tool call.

**Rules of the user.** The count of `SessionRuleGate` uses only typed rules. No rule is planted in the stored requests.

**Faults.** A panic, a failed token count, a failed check or a failed parse request stops the count. It is never counted as "does not act".
A stored reply that the endpoint cannot read gets its own count.

**Two passes.** Two passes must give equal output files after the lines are sorted.

### A hypothesis on `MaskingTuned`

`MaskingTuned` possibly has no effect when a packet is sent, because the compiled prompt keeps the same number of steps.
This is a hypothesis. A separate row counts the requests with a packet in which `MaskingTuned` changes the model request.

## What the author knew before the rules

- **The totals of the evidence chain round.** Level 1 delivered 198 of 300 runs and 49 of 60 tasks. The bare model server delivered 190 runs and 48 tasks. The outcome was No difference. The author also knew the reasons of the 102 undelivered runs: 84 false claims of success and 18 runs that reached a limit on wrong work.
- **`MaskingTuned`.** [The harm test](tuned-masking-replay-results.md) gave NO HARM. The part was eligible in 360 of 1,562 requests with more than three tool results.
- **`ShortToolView`.** [The harm test](short-tool-view-replay-results.md) gave NO HARM. The part changed each of 4,141 different requests.
- **`PlanElement`.** [The harm test](plan-element-replay-results.md) gave NO HARM with an earlier form of the packet. The harm with the present form is not measured.
- **`ApplyGate`.** [The replay](apply-gate.md) of 426 older runs found 56 failed edits. The client refused each of them.
- **`SyntaxCheck`.** V3 could not parse 24 of 855 files in [the same 426 runs](apply-gate.md).
- **`SessionRuleGate` and `SessionRowRepair`.** [The replay](session-gates.md) found no typed rule in one of the two forms and no name that was defined again. It found each of the 1,022 calls against a planted rule.
- **`LoopChecks`.** The part is off because the loop check [failed its frozen rule](loop-gate-replay.md).
- **The packet.** [The count for the context method round](integrated-round-context-method.md) found few tasks with a packet in undelivered runs.
- **A trial of this replay.** The code ran on 24 older runs with 365 requests, which are not runs of the source. In undelivered runs, `MaskingTuned` acted in 6 tasks, `ShortToolView` in 10 and `PlanElement` in 4. No other part acted. `MaskingTuned` acted in no request with a packet.
- **A trial on made-up runs.** Six made-up runs had one planned act each: a typed rule, a name defined again, a failed edit, a file that does not parse, repeated output and a repeated tool call. A seventh run had none of them. The replay found each planned act. `ShortToolView` acted in each of the seven runs, and no other act was found. Without the V3 service, the replay failed, as the rules demand.

The author had not counted an act of a part in the runs of the source before these rules were in a commit.

## Result

| Part and case | Runs with an act | Undelivered runs with an act | Tasks with an act | Tasks with an act in an undelivered run | Class |
| --- | ---: | ---: | ---: | ---: | --- |
| `MaskingTuned`, context method off | 138 | 61 | 44 | 27 | four or more |
| `MaskingTuned`, context method full | 108 | 52 | 41 | 26 | four or more |
| `MaskingTuned`, context method full, only requests with a packet | 0 | 0 | 0 | 0 | below four |
| `ShortToolView` | 300 | 102 | 60 | 33 | four or more |
| `LoopChecks` | 6 | 5 | 6 | 5 | four or more |
| `LoopChecks`, only repeated output | 3 | 2 | 3 | 2 | below four |
| `LoopChecks`, only a repeated tool call | 3 | 3 | 3 | 3 | below four |
| `ApplyGate` | 40 | 21 | 20 | 11 | four or more |
| `SyntaxCheck` | 9 | 4 | 4 | 3 | below four |
| `SessionRuleGate`, typed rules | 0 | 0 | 0 | 0 | below four |
| `SessionRowRepair` | 0 | 0 | 0 | 0 | below four |
| `PlanElement`, context method full | 75 | 34 | 35 | 18 | four or more |

The 300 runs have 60 tasks and 6,815 stored requests. 102 runs of 33 tasks are undelivered, so 33 is the largest possible main number.

- **The hypothesis on `MaskingTuned` agrees with the count.** With the settings of `full`, 530 requests had a packet. `MaskingTuned` changed none of them. It changed 135 requests with no packet. With the context method off, it changed 665 requests.
- **`LoopChecks` is near the limit.** It has five tasks only when the two kinds of a loop are added. Each kind alone is below four.
- **`PlanElement`.** Each of the 75 runs with a packet had a plan in one or more requests. Four of the 530 requests with a packet had no plan. This page does not look for the cause, because it changes no number of the table.
- **Replies that the endpoint cannot read.** There are 12, in 11 runs. The record of each of them has no reply text, so a check of the reply had nothing to read. The checks of the requests did run.

### The parts and cases below four

The text here removes no part, and it does not say that a part has no use. It says what a task must have.
The author looked for these conditions in the same runs after the count. That look was not a part of the rules, and it changes no class.

| Part or case | A task gives it a chance when | Can the tasks of the development split v4 have this? |
| --- | --- | --- |
| `SyntaxCheck` | The model writes a full Python file that does not parse. V3 has no parser for another language. | Yes, in few tasks: 4 of 60, and 3 of them in undelivered runs. |
| `SessionRuleGate` | The user types a rule in one of [the two forms](session-gates.md#the-rule-sentences), and the model makes a call against it. | Not as they are now. No typed message of the 60 tasks has one of the two forms. In 28 tasks, a typed message has "never", "do not", "don't" or "must not" in another form. This number leaves out the messages that the client writes itself. |
| `SessionRowRepair` | The session writes a Python function or class, and a later reply defines the same name in another file. | Possibly. In 53 tasks, a run changed two or more Python files. In no run did the check find a second definition. |
| `LoopChecks`, repeated output | The model repeats the same text many times in its reply or in the argument of a tool call. | Yes, in few tasks: 3 of 60. No property of a task is known that causes it. |
| `LoopChecks`, a repeated tool call | The model sends the same call three times in sequence, and the first two results are the same. | Yes, in few tasks: 3 of 60. |
| `MaskingTuned` with a packet | The compiled prompt and the switch keep a different number of newest steps. | Probably not. The count agrees with the hypothesis that the program gives the same number for each task. |

[The typed-rule trial](typed-rule-trial.md) decides for the first three rows of the table if new tasks are worth their cost.

### What part 2 must decide

Part 2 of this work registers the integrated round. It must decide these points with the numbers above:

1. **The parts of the round.** `ShortToolView`, `MaskingTuned`, `ApplyGate` and `LoopChecks` pass the start rule on these runs. `PlanElement` passes it only when the compiled prompt is in the combination.
2. **The three parts below four.** Part 2 can add tasks or typed rules that give them a chance, or it can start the round without such tasks. Without them, the expected class of these parts is "Not tested".
3. **`MaskingTuned` together with the compiled prompt.** The part then acts only in requests with no packet. Part 2 must decide if this is enough, and it must say so in the registration.
4. **`LoopChecks`.** Its margin is one task. Part 2 must decide if the round needs more tasks for it.

The results page of the round repeats this count on its own runs. That second count decides the class of each part, and not this page.
A part with the class "Not tested" leaves release 4.0 only when Isaac approves it by name.

### Order and records

| Fact | Value |
| --- | --- |
| Commit of the rules, the replay test, the count script and its test | `aee8501f9e385833475bbee5376cf41f010e4cad`, 2026-12-25 18:39:11 UTC |
| Start of the first count on the source | 2026-12-25 18:40:01 UTC |
| Pass 1 | 18:40:01 to 19:18:36 UTC, 300 lines, no fault |
| Pass 2 | 19:18:36 to 20:08:07 UTC, 300 lines, no fault |
| Check against the manifest of the round | Passed before pass 1 and after pass 2: 8,426 files |
| SHA-256 of `small_parts_count.py` | `cba289910b9d62ebd7da2804f5f979c26f1f77f6192db55d8dcda737172ec818` |
| SHA-256 of the output of pass 1 | `e0c127a9ba4b0a0caa09053003ea31588d740fcefaa733fc88fc9fb6c23e4835` |
| SHA-256 of the output of pass 2 | `c887eeff4b92aca941b602b54203fd2b0929abab46c143b48ebfc6499409b2a6` |
| SHA-256 of each output after its lines are sorted | `d3aa4f4aff1511dbe2999e3b3d4a813c6145183ff6cf8531915f1527056f2932`, equal for the two passes |

The runs of a pass end in a different order each time, so only the sorted outputs are equal.
The two passes used the program and the V3 service of the commit of the rules. The rules have no amendment.
The records and the outputs stay private.

## How to repeat the count

The replay test is `TestSmallPartsReplay` in `services/proxy/internal/endpoint/small_parts_replay_test.go`. It writes one JSON line for each run.
It needs these settings:

| Setting | Value |
| --- | --- |
| `ATLAS_COMPILED_PROMPT_REPLAY_RUNS` | The folder of the runs |
| `ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS` | The output file of the pass |
| `ATLAS_COMPILED_PROMPT_REPLAY_ENGINE` | The address of a llama.cpp server with the model of the round. It only counts tokens. |
| `ATLAS_SYNTAX_REPLAY_V3` | The address of the V3 service, on Python 3.13. It only parses files. |

```bash
cd services/proxy
go test ./internal/endpoint/ -run '^TestSmallPartsReplay$' -parallel 4 -timeout 90m -v
python3 ../../scripts/research/small_parts_count.py REPLAY RUNS_FOLDER
```

The count script joins the lines with the rows of the runs. It prints counts only.

## Limits

- The replay shows only that a part would act on stored text. It does not show what the model does next. It is not a gain and it is not a harm.
- The replay sends the stored requests, not the requests of a new run. After the first act of a part, a real run can go another way.
- A stored reply is the reply after the form repairs of Level 1. A part can thus see a reply that the model did not write in this form.
- Rules that a user typed and planted rules are not the same evidence. This page counts only typed rules.
- The runs come from one model, one client and the 60 tasks of the development split v4. Other tasks can give other counts.
