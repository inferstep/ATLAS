# In how many tasks can each small part act

Rules written on 2026-12-25, before the count. This page has no result yet.
[Issue #1199](https://github.com/inferstep/ATLAS/issues/1199) holds the decision that comes after the integrated rounds.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 7, section 7.8).

**Question.** In how many tasks would each of the eight small parts act, in runs that Level 1 did not deliver?

A part that acts in too few tasks cannot show a gain in a round. The round then uses its GPU hours and says nothing about the part.
This page gives the count for each part on the same stored runs. No model answers a request for this page.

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

## How to repeat the count

The replay test is `TestSmallPartsReplay` in `services/proxy/internal/endpoint/small_parts_replay_test.go`. It writes one JSON line for each run.
It needs these settings:

| Setting | Value |
| --- | --- |
| `ATLAS_COMPILED_PROMPT_REPLAY_RUNS` | The folder of the runs |
| `ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS` | The output file of the pass |
| `ATLAS_COMPILED_PROMPT_REPLAY_ENGINE` | The address of a llama.cpp server with the model of the round. It only counts tokens. |
| `ATLAS_SYNTAX_REPLAY_V3` | The address of the V3 service of this commit, on Python 3.13. It only parses files. |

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
