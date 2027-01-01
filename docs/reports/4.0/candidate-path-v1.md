# Registration of experiment V1: the V3 candidate path with client evidence

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Registered on 2026-12-16, before the first run. This page holds no result.
**State on 2026-12-16:** the [stop rule before a rental](#stop-rule-before-a-rental) gives a no. V1 does not start now.
**State on 2026-12-17:** the [amendment](#amendment-of-2026-12-17-a-count-on-the-12-new-tasks) registers a count on 12 new tasks.
The [result](#result-of-the-count) is 2 tasks, and the rule needs 4.
The answer is no: no machine is rented, and V1 is not tested. The numbers go to Isaac.
A later section counts [why lost runs give no failed check](#why-lost-runs-give-no-failed-check). Its answer is that no repair of the check rule follows.
[Issue #1192](https://github.com/inferstep/ATLAS/issues/1192) has the candidate step. [Issue #1196](https://github.com/inferstep/ATLAS/issues/1196) has the V3 stages and this experiment.
Part 3a, section 3a.4, Part 5, section 5.5 and Part 7, section 7.8 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**Note of 2026-12-25:** the candidate step left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). Its code and its tests are under the tag `research/4.0/candidate-step`.

**The question.** On the development split, does the endpoint deliver more tasks with the candidate step on than with the candidate step off?

The **candidate step** is a step of the endpoint. It looks at each call of a model reply that writes or edits a code file.
It can ask the V3 service for a better file before the client gets the reply. The V3 service is the Python program in `services/v3-service`.
The setting `ATLAS_CANDIDATES` is the **switch** of the step. The switch is off.

The **client evidence** is the output of a check that failed at the client, for example a test run.
The candidate step is the only path in which ATLAS uses this evidence to make a new file.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) says that a mechanism needs a measured gain. The gain of this step is not measured.

## Arms

| Arm | Endpoint | Path of a request |
| --- | --- | --- |
| OFF | `ATLAS_CANDIDATES` is not set | OpenCode, the harness relay, the endpoint, the engine door of the relay, the engine |
| ON | `ATLAS_CANDIDATES=true` | The same path. The endpoint also sends V3 requests to the V3 service, and the V3 service sends its model calls to the same engine door |

- Both arms use the same program `atlas-endpoint`, built one time from the commit of the round. Only `ATLAS_CANDIDATES` and the address of the V3 service differ.
- All arms run on one machine. Each arm has its own endpoint process, `HOME` folder, key file, port and log.
- Both arms use harness arm B of `scripts/eval/phase0.py`. All other switches are as in `services/proxy/cmd/atlas-endpoint/main.go` at the commit of the round.
- The V3 service runs from the same commit, with its default limits: 40 model calls for the V3 requests of one reply together, 6 candidates and 2 repairs.
- A [third arm](#third-arm-no-repair-after-the-first-failed-check) runs only if its condition is met.

**Masking.** Masking shortens old tool results in a request before the endpoint sends it to the engine. It is on in all arms.
A test of masking on the lost tasks of the Level 1 check runs now. If its result is published before the first scored run of V1, a dated amendment on this page uses it.
The masking position is then the same in all arms. After the first scored run, the position does not change.

## How the step works

These facts come from the code at the registration date.

### When the step asks for model calls

The step sends no V3 request for configuration, data, style and text files, for shell scripts, or for files of fewer than 10 lines.
When one reply changes a file two or more times, only the last change can give a V3 request.

A V3 request has one of two forms. The endpoint selects the form.

| Form | When | Model calls |
| --- | --- | --- |
| `turn` | One or more checks failed at the client in this turn, and the endpoint knows the text of the file before a failed check | Yes. The start stage comes from the number of failed checks |
| `first_reply` | All other writes and edits of a code file | Only when the first reply is **hard** |

A first reply is hard only when it is Python and one of these points is true:

- It fails the parse check.
- It fails a name check: a call uses a name that no known file defines.
- The new file loses a top-level name of the old file.
- The program is interactive, and it has a known input or screen error.

A first reply that is not hard costs no model call. The client gets the first reply.
**A failed check does not always give a `turn` request.** Without a known text of the file, the request has the form `first_reply`.

| Failed checks in this turn | Start stage |
| ---: | --- |
| 1 | `pr_cot`: the model examines the failure and writes a repair |
| 2 | `refinement`: the model writes new constraints and then new code |
| 3 | `candidates`: the model writes up to three new files |
| 4 | `pr_cot` |
| 5 | `refinement` |
| 6 or more | No V3 request |

### How the step chooses

1. The gates of the endpoint examine the reply first.
2. The parse check removes a Python file that does not parse. A file that is not Python gets no parse check.
3. Two name checks examine Python files. The first removes a file with a direct call to an unknown name.
   The second is the call-graph check. It removes a candidate only when one or more candidates stay.
4. The first candidate in the order of creation wins. The first reply is before all new candidates.

The code does not rank by agreement between candidates. No step runs model code ([ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md)).

### Facts that limit the reading of a result

- The share of early exits is not measured. An early exit is a V3 request that stops before all its stages run.
- Budget Forcing is not complete. This part of V3 gives each call a thinking budget, but the code does not use its wait step. V1 measures it as it is.
- The relay gives each model call the seed of the run. So the candidates of a request differ only by prompt and temperature.
- The output limit of the client is 4,096 tokens, and the V3 service can ask for more. Its general maximum is 8,192 tokens.
  The calls of the two request forms ask for 2,048 to 6,144 tokens. The relay gives each call the number that it asks for, up to the tokens that are left in the run.
- The relay serves one model call at a time. So the seconds of a stage in V1 are not the seconds of a normal installation.
- The distance filter of the refinement stage removes nothing in V1, because the relay answers its requests for embeddings with the error 404.
- After a limit, the relay answers each call with the fixed sentence "The limit of this run is reached. No more work is possible."
  V3 can take this sentence as a candidate for a file that is not Python. The result excludes it from each count of candidates.
- Two runs with the same seed can differ without the step. In the [gain round of the reasoning loop check](reasoning-loop-check-gain-results.md),
  the check did not act in 62 pairs, and the replies still differed in 14 of them.

## Rule

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` says so: its status is `ok` and its grade is `pass`.

1. For each of the 24 tasks, take the delivered runs of ON minus the delivered runs of OFF, over the three seeds.
2. Do the paired sign-change test on the 24 differences, one-sided, one time for each direction (Part 5, section 5.5).
   The probability p is the part of all sign assignments with a sum that is at least as large as the observed sum.
3. The limit is 0.10.

| Result | Condition | Meaning for the switch |
| --- | --- | --- |
| Gain | ON is above OFF, and p is 0.10 or less | The step has a measured gain. One new work item turns the switch on |
| Harm | ON is below OFF, and p is 0.10 or less | The switch stays off. Issue #1196 decides which stages it repairs or deletes. A new position needs a new registered test |
| No difference | Each other valid round | The switch stays off. This result does not show that the step has no effect. Issue #1192 uses the counts below for its next decision |
| No result | A condition for a valid round is not met | The switch stays off. The report gives the cause. A new round needs a new registration |

**Conditions for a valid round:**

- All 144 runs have a row, with the same commit and the same settings.
- Arm OFF has no V3 call and no log line of a V3 request.
- Arm ON has one log line for each V3 request, and the V3 service ran at the start of each run.

### Power

Only a task with a difference between the arms adds evidence.

| Tasks that gain by the same number of runs, with no task that loses | p | Result |
| ---: | ---: | --- |
| 3 | 1/8 | No difference |
| 4 | 1/16 | Gain |

So a gain needs four or more tasks. When the step acts in few pairs, "No difference" is the probable result.

## What the result must publish

All numbers in this section are descriptions. They are no second test, and they cannot change the result.

### The log line

The endpoint writes one line `candidate request` for each V3 request.

| Field | Value |
| --- | --- |
| `request_id` | The ID of the client request. The client gets it in the reply header `X-Request-ID` |
| `form` | `first_reply` or `turn` |
| `start_stage` | The start stage. It is empty for `first_reply` |
| `outcome` | `replaced`, `kept`, `service_failed` or `client_left` |
| `phase_solved` | The stage that made the answer. It is empty without a result |
| `candidates` | The number of candidates that V3 reports. It does not count the repairs of `pr_cot` and `refinement` |
| `model_calls` | The model calls that this V3 request started |
| `usage` | The generated tokens that V3 reports. It can be 0 after a stage that gave no replacement |
| `duration_ms` | The duration of the V3 request |

The value `phase1` with the outcome `kept` means that the first reply stayed.
The value `no_replacement` means that no stage made a file that V3 accepts. The client then also gets the reply of the model.

### Pairs where the step acted

The step **acted** in a run of ON when the run has one or more V3 requests with one or more model calls.
The result gives the number of pairs where the step acted, and the delivered runs of both arms in these pairs.

### Two counts by request form

1. The candidates from first requests: the lines with the form `first_reply` and one or more model calls, and their candidates.
2. The stages that ran because a check failed at the client: the lines with the form `turn`, for each start stage.

The request form separates these counts, not the number of failed checks. The reason is the case of the failed check with no known file text.
The result also gives the number of first replies that failed the parse check or a name check. This count stays apart from the failed checks at the client.

### Three numbers

1. **How often the step fired.** The V3 requests, those with a model call, and the runs that have them.
2. **What decided the choice.** For each request with two or more candidates: did a check remove a candidate, or did only the order decide?
3. **How often candidate 1 failed the check and candidate 2 or 3 passed.** This number is offline.

The method of the third number:

- **Source.** The candidate capture of `services/v3-service/pool_capture.py` holds the bytes of each candidate. Candidate 1 is the candidate that was made first.
- **Case.** One case is a V3 request with two or more different candidates.
- **Check.** Take the packed work folder of the run from immediately before the reply. Put one candidate at the path of the call. Run the hidden test of the task for that message.
  Do this for each candidate, each time with a new copy of the folder.
- **Place.** The grader container on the development server, after the last run. The session that runs V1 writes this code before the first scored run.
- **Not decided.** These cases have no verdict, and the result counts them apart:
  - the task needs another file that does not exist yet, so all candidates fail for the same reason;
  - the capture has no bytes of a candidate, because a limit of the capture was reached, the V3 service failed or the client left;
  - the candidate is the fixed sentence of the relay;
  - the packed folder is missing, or the grader gives an error.
- The capture stores equal candidates one time. A request with only equal candidates is no case, because the choice changes nothing.

A trial of a candidate by the client is planned only after a rate of 1 in 10 decided cases or more.
The rate counts the cases where candidate 1 failed and candidate 2 or 3 passed.

### Each delivered task of ON

For each delivered run of ON, the result gives the stage that made each delivered code file.
It also gives the model calls and the seconds of each stage.

The join of the records:

| Record | Keys |
| --- | --- |
| Log line `candidate request` | `request_id` |
| Candidate capture | `request_id` and `v3_invocation_id` |
| Engine-call record of `scripts/eval/phase0_relay.py` | The headers `X-ATLAS-Request-ID` and `X-ATLAS-V3-Invocation-ID` |

1. Join the log line to the engine-call records and to the capture by the request ID. One request ID can have two or more V3 requests.
2. Separate these V3 requests by the invocation ID. The log lines of one request ID have the same order as the invocations.
3. A V3 request with no model call has no engine-call record. Find its run by the time of the log line. One arm does only one run at a time.
4. Compare the SHA-256 of each code file in the final work folder with the `delivered` records of the capture of that run.
   For an equal SHA-256, `phase_solved` of that V3 request is the stage. With no equal SHA-256, the file came from a model reply or from a later change by the client.
5. Take the model calls, the tokens and the seconds of a stage from the engine-call records.
   Do not take them from the cost fields of the capture: those fields can put several calls into one.
   The system text, the temperature and the output limit in the recorded request identify the stage.

### Limits and other counts

- For each arm, the number of runs that the call limit stopped and the number that the token limit stopped.
  For each of these numbers, the result also gives how many of the runs are delivered.
- The delivered runs, model calls and tokens of each arm.
- The V3 requests for each outcome, with the causes of `service_failed`.
- The repeated and stopped attempts of each arm with their causes.
- The unchanged output of the calculation, the commit, the SHA-256 of the program, the GPU hours and the cost in dollars.
- The SHA-256 of the manifest of the private records. The records stay private, because the development split is private.

V1 keeps its request records in the form of Phase 0.
The [review of the scratch sandbox](scratch-sandbox-review.md) needs them for the second replay of its check.

## Fixed settings

The settings are those of the [Level 1 check](level-1-check.md#fixed-settings), the same in all arms.

| Input | Setting |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`, all 24 tasks. SHA-256 of `suite.json`: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes. SHA-256 of the file: `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | One RTX 5060 Ti with 16 GB, stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens |
| V3 service | Python 3.13 with the packages of `services/v3-service/requirements-lock.txt`, no container |
| Isolation | A new client container and a new work folder for each run. The harness erases both engine slots before each run |

| Task | Model calls | Tokens |
| --- | ---: | ---: |
| Short | 9 | 75,000 |
| Medium | 16 | 155,000 |
| Long | 30 | 340,000 |

The model calls of V3 count against these limits, the same as the calls of the endpoint.
A run over its token limit is not delivered, also when its final work folder passes the hidden tests.
After the call limit, the grade of the final work folder decides. A run that stopped before the client got each message of its task is not delivered.
So the step must gain more than the work that its calls displace.

## Stop rule before a rental

No card is rented before this rule gives a yes. Only a decision of Isaac can replace a yes.

- **Input.** The [count of the client evidence](client-evidence-count.md), for the endpoint arm of the [Level 1 check](level-1-check-results.md).
  The input is the number of tasks with one or more undelivered runs that have a failed check that was not repaired.
- A **failed check** is one result of a client command that the endpoint counts as a failure.
  It is **repaired** when each file that failed there has a later passed check in the same turn.
- **Four or more such tasks:** V1 can start.
- **Fewer than four such tasks:** no card is rented, and the numbers go to Isaac. A gain needs four tasks, so the evidence of the client could not give one.

First replies that fail the parse check or a name check are not in this number. They do not start a rental alone. V1 counts them apart.

**The rule gives a no on 2026-12-16.** The count was published after this rule was fixed and before this page was complete. It changed no number of the rule.
The endpoint arm has 1 such run of 72, thus 1 task. The rule needs 4. The endpoint arm has 8 failed checks, and the model repaired 7 of them with no help.
So no card is rented now, and the numbers go to Isaac. V1 starts only if Isaac decides it, and a dated amendment on this page then records the decision.

The count has two limits for this use. It does not show what a replaced first reply can give, or what V3 does in a run whose checks the model repaired.
None of the 24 starting folders holds a test that the model can run. On tasks that hold tests, the number can be different.

## Seeds and run order

The seeds are 35, 36 and 37. On 2026-12-16, a scan read 145 `runs.jsonl` files on the development server.
No file had a run with one of these seeds. A new scan before the first scored run must give the same answer.
The round has 24 tasks, three seeds and two arms, thus 144 runs.

Run seed 35 for all tasks in the order of the task identifier, then seed 36, then seed 37.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seed | Order in each pair |
| --- | --- |
| 35 | OFF, ON |
| 36 | ON, OFF |
| 37 | OFF, ON |

Start a new pair only when the rental has at least 30 minutes left.

### Second part: 36 further runs for each arm

The second part needs the 12 new tasks of [issue #1181](https://github.com/inferstep/ATLAS/issues/1181). It has 12 tasks, the same three seeds and two arms, thus 72 runs.

- A dated amendment on this page names the new suite and its SHA-256 before the first run of the second part.
- **The runs join the test** only under one condition: the amendment is published and all 72 runs are complete before a person reads a grade.
  There is then one test over 36 tasks, with the same rule and the same limit of 0.10. The test over 24 tasks is then a description.
- **In each other case** the test uses the 24 tasks only. Later runs on the new tasks get their own report and cannot change the result.

## Third arm: no repair after the first failed check

The third arm is ON with the stage `pr_cot` off in each V3 request. It shows what the other stages do without this repair.
With this stage off, V3 gives no replacement after the first failed check: the client gets the reply of the model.
The stage is then also off after the fourth failed check and in a first-reply request.

Its program is a scratch build of the same commit with one changed line in `services/proxy/internal/candidates/request.go`:

```go
Stages:         map[string]bool{"pr_cot": false},
```

This line replaces the line that starts with `Stages:         map[string]bool{}`. `git diff` must show one changed line.

The third arm runs only when both points are true after the 144 runs:

1. 10 or more runs of ON have a V3 request with the form `turn` and the start stage `pr_cot`.
2. The remaining hours of the cap are enough for 72 runs, at the mean time of a run of ON.

The condition uses values of the log only, so it needs no grade. The arm has the same 24 tasks and the same three seeds.
The comparison of this arm with ON is a description. It cannot change the result of the primary test.

## The rented machine and the hidden tests

The hidden tests never go to a rented card (Part 7, section 7.8).

- The rented machine gets the tasks with no hidden test and no reference solution.
  The fields of the task file that give a part of an answer are empty, and the names of the obligations are numbers.
- The check file on the machine tests nothing. At each point where the harness grades, it packs the work folder into the private record.
- After the last run, the development server opens each packed folder and runs the hidden tests on its CPU.
  It uses the suite, the grader image and the grading functions of this registration.
- The suite on the machine has its own SHA-256. The private round record holds it. The rows for the calculation have the SHA-256 of the registered suite.
- No arm gets a grade during a run, so the later grading changes no input of the model.
- No person reads a grade before the last run. If the third arm or the second part runs, the last run is the last run of that part.
- No key, token or secret of the project goes to the machine. The endpoint keys are made there.
- A checked copy of the records goes to the development server. Then the data on the machine is deleted, and the machine is destroyed.
- Before the smoke check, the machine answers the proof requests of the [check of a rented machine](rented-gpu-worker-check.md). The replies must be equal to those of the development server.

## Start condition

Do not start a scored run before all of these points are true:

1. This page is on `dev`.
2. The stop rule gives a yes, or a dated amendment records a decision of Isaac to start.
3. The private round record holds the commit, the Go version, the SHA-256 of the program and the switch positions.
   It also holds the SHA-256 of the task list and the result of the seed scan.
4. The code of the offline count is written.
5. The smoke check passed.

### Smoke check

Three tasks run in both arms with the seed 99: one short, one medium and one long task. These runs do not count, and nobody grades them.
The check passes when all of these points are true:

- The engine-call records of ON hold V3 calls, and each has both headers: `X-ATLAS-Request-ID` and `X-ATLAS-V3-Invocation-ID`.
- The log of ON has one line `candidate request` for each V3 request.
- The candidate capture has records for these request IDs.
- The engine-call records of OFF hold no call with one of the two headers, and the log of OFF has no line `candidate request`.

If the step asks for no model call in these three tasks, the check is open. Run the next three tasks in the order of the task identifier.
If a point fails, correct the setup and do the smoke check again. A change of the program needs a new commit for all arms.

## Faults, GPU cap and result

The rules are the same in all arms. They follow the [Level 1 check](level-1-check.md#faults-gpu-cap-and-result).

| Event | Rule | Repeat |
| --- | --- | --- |
| **Client exit.** The client program ends with an error after replies of the model, and its container worked | Not delivered | No |
| **Limit.** The call limit or the token limit stops the run | A run over its token limit is not delivered. After the call limit, the grade of the final work folder decides | No |
| **Harness fault.** The harness, the client container or the packing of a work folder stops the run | Run it again with the same seed. After a second fault it counts as not delivered | One time |
| **Grader fault.** The grader on the development server gives an error | Grade the packed folder again. After a second fault the run counts as not delivered. No new model run | Grading only |
| **Engine stop.** The engine stops or loses the GPU, and no evidence shows that an arm caused it. The container, its log or the GPU status must show the stop | Start the engine again, then use the rule for a harness fault | One time |
| **Engine error.** An engine that still works replies with an error, or the endpoint or V3 causes the stop | Not delivered | No |
| **Service failure.** The V3 service gives an error, reaches a limit or stops during a run | The client gets the reply of the model, and the run continues. Its grade counts for ON. Start a stopped service again before the next run | No |
| **No service at the start.** The V3 service did not run when a run of ON started | A harness fault | One time |
| **End of a rental period.** It ends before the harness writes the row | The attempt has no grade. Start that run again | Yes |
| **Lost machine** before the first scored run | Start again on a different machine, with a new smoke check | Not applicable |
| **Lost machine** after the first scored run | Stop. The round continues on a different machine only with a new dated amendment, before a person reads a grade | Not applicable |

- Keep the files of each repeated or stopped attempt.
- **End of the GPU hours.** The cap is 20 GPU hours, with setup and smoke check included. If the cap stops the round before the 144 runs are complete, there is no result.
- **No early result.** Nobody calculates a result or reads a grade before the last run. The calculation runs one time.

## Cost

The Level 1 check used 9.2 GPU hours for 144 runs, or 3.8 minutes for each run. The extra time of V3 is not measured, so the cap is higher than the sum.

| Part | GPU hours |
| --- | ---: |
| 144 runs of OFF and ON | 9 to 10 |
| 72 runs of the third arm | about 5 |
| Setup and smoke check | about 1 |
| Cap | 20 |
| 72 runs of the second part, only with the new tasks, inside the cap | about 5 |

| Money | Dollars |
| --- | ---: |
| Price of one hour | 0.17 to 0.21 |
| Expected cost of V1 | about 3 |
| Cost of V1 at the cap | 4.2 |
| Second part, inside the cap | about 1 |
| Used by earlier rentals | 3.05 |
| Plan of the masking test | at most about 4.5 |
| Limit for all rented machines together | 25 |

The sum of the earlier rentals, the masking test and V1 at the cap is below 12 dollars.

## Commands

`ROUND` is the private folder of the round, and `CHECKOUT` is the clean checkout of its commit. `DOOR` is the engine door of the harness as HOST:PORT.
Build the program one time and write down its SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint"
```

Start the V3 service. Its model calls go to the engine door, so the relay counts and records them:

```sh
(cd "$CHECKOUT/services/v3-service" && ATLAS_V3_PORT=8070 ATLAS_INFERENCE_URL="http://$DOOR" \
  ATLAS_V3_CAPTURE_POOL="$ROUND/capture.jsonl" ATLAS_V3_TELEMETRY_DIR=0 python main.py 2>> "$ROUND/v3.log")
```

The capture file has a limit of 64 MiB. Start the V3 service with a new capture file for each seed.

Start one endpoint for each arm:

```sh
HOME="$ROUND/home-off" ATLAS_PROXY_PORT=8090 ATLAS_INFERENCE_URL="http://$DOOR" \
  ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-off" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-off.log"
HOME="$ROUND/home-on" ATLAS_PROXY_PORT=8091 ATLAS_INFERENCE_URL="http://$DOOR" \
  ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-on" ATLAS_CANDIDATES=true ATLAS_V3_URL=http://127.0.0.1:8070 \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-on.log"
```

Do each run in the order of the table. `ARM` is `off` or `on`, and `ENDPOINT` is the address of that endpoint.
`PHASE0_API_KEY` holds the key of that endpoint.

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096
```

### Calculation

After all runs are complete and graded, do this calculation one time. Run it from `scripts/eval` of the checkout.
Its arguments are the folder and the harness arm of OFF, then those of ON: `"$ROUND/off" B "$ROUND/on" B`.

```python
import sys
from pathlib import Path
from phase0_compare import SIGNIFICANCE, load_arm, sign_test

off_folder, off_arm, on_folder, on_arm = sys.argv[1:]
reference = {}  # load_arm stops when a run has other settings than the first run
off = load_arm(Path(off_folder), off_arm, reference)
on = load_arm(Path(on_folder), on_arm, reference)
tasks, seeds = {task for task, _ in off}, {seed for _, seed in off}
if off.keys() != on.keys() or (len(off), len(tasks), len(seeds)) != (72, 24, 3):
    sys.exit("No result: the round is not complete")

differences = [sum(on[task, seed].delivered - off[task, seed].delivered for seed in seeds) for task in tasks]
above, below = sign_test(differences), sign_test(-d for d in differences)
result = "Gain" if above <= SIGNIFICANCE else "Harm" if below <= SIGNIFICANCE else "No difference"
print(f"OFF delivered {sum(run.delivered for run in off.values())} of {len(off)}")
print(f"ON delivered {sum(run.delivered for run in on.values())} of {len(on)}")
print(f"ON above OFF: p = {above}. ON below OFF: p = {below}. Result: {result}")
```

The block does not examine the other conditions for a valid round. Examine them first.

**Check of the block.** On 2026-12-16, the block read the stored records of the Level 1 check. The bare engine was OFF, and the endpoint was ON.
It gave the [published numbers](level-1-check-results.md): 44 and 38 delivered runs of 72, and p = 7/128 for "ON below OFF".

## Limits of this test

- The result applies to this model file, this client, these limits and these 24 tasks.
- The test measures the complete step. It does not show which stage caused a gain or a harm.
- The counts by request form are descriptions. A run can have both forms, so a delivered run does not prove which form helped.
- V3 calls use the same budget as the client. A different budget can give a different result.

## Amendment of 2026-12-17: a count on the 12 new tasks

Added on 2026-12-17, before the first run of the count and before the first run of V1.
The text above this section stays as it was registered. Only the state line of 2026-12-17 at the top is new.
The [last table of this section](#statements-that-this-amendment-replaces) names each statement that the amendment replaces.

**The decision.** On 2026-12-16, Isaac decided that the 12 new tasks come first, before Gate G2. The count on these tasks decides about V1.
Gate G2 is the gate of the plan that normally comes before the Phase 3 tests.

### What was known before this amendment

- The count on the 24 first tasks gave 1 task. The limit is 4.
- The [calibration of the new tasks](../phase0-development-split.md#twelve-new-tasks-with-a-starting-test) is public. The bare client delivered 10 of 24 runs there.
- The session that wrote this amendment did not count the failed checks of the calibration runs.

### The suite

| Input | Value |
| --- | --- |
| Private tag | `phase0-development-split-v3`, 36 tasks: the 24 first tasks and the 12 new tasks |
| Private commit | `3f149fde8dfa847a09e1bcf5a24fccbdff56c567` |
| SHA-256 of `suite.json` | `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |

All runs of V1 use this suite, also the runs of the 24 first tasks.
The reason is in `scripts/eval/phase0_compare.py`: it stops when two rows have a different `suite_sha256`.
The 24 first tasks did not change. On 2026-12-17, a comparison of their folders at the tags v2 and v3 found no difference.

### Masking

Masking is on in all arms of V1 and in the count.
The source is the [result of the masking test](level-1-masking-check-results.md). Its outcome is NOT SHOWN, and masking stays on.

### The rule of the count

| Point | Value |
| --- | --- |
| Runs | 36: the 12 new tasks, the seeds 38, 39 and 40, and arm OFF only |
| Order | Seed 38 for all 12 tasks in the order of the task identifier, then seed 39, then seed 40 |
| Place | The card of the development server. No machine is rented |
| Commit of the harness and the endpoint | `30c7bffb7cd80c027d84b9a9458ce2b80a0956eb` on `dev` |
| Cap | 6 GPU hours with setup and preflight. These hours are apart from the 20 hours of V1 |
| Preflight | One medium new task with the seed 99. It does not count |
| End of a booking | No run starts in the last 20 minutes of a booking |

- The [fixed settings](#fixed-settings) and the [fault table](#faults-gpu-cap-and-result) apply, with the suite of this amendment.
  A booking of the card has the rule of a rental period. The grader runs on the development server after each run, so no work folder is packed.
- **Input of the rule.** Count the new tasks with one or more undelivered runs that have a failed check with no repair.
  Add the 1 task of the 24 first tasks. The definitions are those of the [stop rule](#stop-rule-before-a-rental).
- **Four or more tasks in the sum:** part 3 can start. Part 3 is the rental and the runs of V1. The start conditions 3, 4 and 5 are then still open.
- **Fewer than four tasks in the sum:** no machine is rented, V1 is not tested, and the numbers go to Isaac.
- **The cap stops the count before 36 rows:** there is no count, and the answer stays no.
- Nobody reads a grade or calculates the count before the last run. The calculation runs one time, with `TestCheckedRunReplayNewTasks` in `services/proxy/internal/verifier/replay_test.go`.

**Seed scan.** On 2026-12-17 at 03:03 UTC, a scan read 203 `runs.jsonl` files on the development server. No file had a run with the seed 38, 39 or 40.
The scan could not read 77 system folders.

**V1 does not use these 36 runs.** The count selects by the failures of OFF. Arm OFF of V1 would then start with runs that have many failures, and this would favor ON.
V1 runs both arms on the new tasks with its own seeds 35, 36 and 37.

### Order and calculation of V1

The registered order stays: first the 144 runs on the 24 first tasks, then the 72 runs on the 12 new tasks.
The condition under which the 72 runs join the test does not change.
When they join, the calculation is one test over 36 tasks. The [calculation block](#calculation) then uses these numbers:

| Number for each arm | 24 tasks | 36 tasks |
| --- | ---: | ---: |
| Runs | 72 | 108 |
| Tasks | 24 | 36 |
| Seeds | 3 | 3 |

The changed condition of the block is `(len(off), len(tasks), len(seeds)) != (108, 36, 3)`. No other line changes.

The third arm does not run when its 72 runs do not fit under the cap of 20 GPU hours.
The 144 runs and the 72 runs on the new tasks come first, and their hours count before this decision.

### Money

On 2026-12-16, Isaac set the limit for all rented machines together to 50 US dollars. The earlier rentals used 5.84 dollars: 3.05 and 2.79 for the masking test.
No other threshold or cap changes, and the number of machines does not change.

### Statements that this amendment replaces

| Place | Earlier statement | Now |
| --- | --- | --- |
| [Arms](#arms), masking | A test of masking runs now, and a later amendment can use its result | The result is published. Masking is on in all arms |
| [Fixed settings](#fixed-settings), suite | `phase0-development-split-v2` with its commit and SHA-256 | `phase0-development-split-v3` with the commit and the SHA-256 above, for all runs |
| [Stop rule](#stop-rule-before-a-rental), input | The tasks of the Level 1 check only | The sum of these tasks and the new tasks of the count |
| [Stop rule](#stop-rule-before-a-rental), answer of 2026-12-16 | V1 starts only if Isaac decides it | The sum of the count decides |
| [Second part](#second-part-36-further-runs-for-each-arm) | An amendment names the new suite and its SHA-256 later | This amendment names them |
| [Third arm](#third-arm-no-repair-after-the-first-failed-check), point 2 | The hours that remain after the 144 runs | The hours that remain after the 144 runs and the 72 runs on the new tasks |
| [Cost](#cost), used by earlier rentals | 3.05 dollars, and a plan of at most about 4.5 for the masking test | 5.84 dollars with the masking test |
| [Cost](#cost), limit for all rented machines together | 25 dollars | 50 dollars |
| [Calculation](#calculation), for the test over 36 tasks | 72 runs, 24 tasks and 3 seeds for each arm | 108 runs, 36 tasks and 3 seeds for each arm |

### Result of the count

Added on 2026-12-17, after the last run. The sections above did not change after the first run, apart from the state line at the top.

| Value | 24 first tasks | 12 new tasks |
| --- | ---: | ---: |
| Runs of arm OFF | 72 | 36 |
| Delivered runs | 38 | 15 |
| Undelivered runs | 34 | 21 |
| Runs with a failed check | 5 | 2 |
| Failed checks | 8 | 2 |
| Repaired checks | 7 | 0 |
| Undelivered runs that have a failed check with no repair | 1 | 1 |
| **Tasks that count** | **1** | **1** |

The numbers of the 24 first tasks are from the endpoint arm of the Level 1 check.
The changed test read its stored records again and gave the same numbers as before.

**The sum is 2. The rule needs 4, so the answer is no.** No machine is rented, V1 is not tested, and the numbers go to Isaac.

What the number shows and does not show:

- On the new tasks, 20 of the 21 undelivered runs had no failed check. So the client evidence gave no failure that the candidate step could use in these runs.
- In the other run with a failed check with no repair, the hidden tests passed. The step could not gain a delivery there.
- In 17 of the 36 runs, a `pytest` command could not import a module, and the endpoint did not count it as a failed check.
  In each of these runs, the last `pytest` result was a pass. So these commands add no task to the count. This look at the records was not registered, and it came after the count.
- The count does not measure the candidate step. It does not show what a different source of evidence can give.

**Order of the events.** The commit of the amendment is `6be2ff4d90f55639b6c446d4b3cb76b6bad88e61`, of 2026-12-17 at 03:07:28 UTC.
The first scored run started on 2026-12-17 at 09:00:46 UTC. The last booking ended at 11:52:06 UTC, and the calculation ran one time after it.

| Booking | Start on 2026-12-17 (UTC) | Seconds | Completed runs |
| --- | --- | ---: | ---: |
| Preflight, `gpu-U5ZGPX` | 04:27:44 | 204 | 1, with seed 99 and no score |
| 1, `gpu-7S6CR7` | 09:00:19 | 6,077 | 21 |
| 2, `gpu-J4HWSF` | 10:47:18 | 3,888 | 15 |
| Total | | 10,169 | 36 scored |

The total is 2.82 GPU hours. The cap is 6 GPU hours. No machine was rented.
One more booking, `gpu-KMHVCA`, was cancelled before it started, because the program that makes the bookings had a fault. It used no GPU time.

No attempt was repeated or stopped. All 36 runs have the status `ok`: the client ended 11 runs, the call limit ended 16, and the token limit ended 9.
A check of the rows found the registered order, commit, suite, images, model file, engine settings and limits in all 36 rows.
The endpoint log has 806 lines with `stage=mask` and no line `candidate request`.

| Record | SHA-256 |
| --- | --- |
| `runs.jsonl` of the 36 runs | `e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9` |
| Manifest of the private records, 1,530 files | `2f128f2e7b9718549a6a5d009e3daf489aa1a2832f9de08db87c0d6818f7dfc8` |
| Endpoint program | `7be14a7e1b5272b0c8300719c8a935d49d0b66873e376ddd63e0347e73545eb1` |

The records stay private on the development server, because the development split is private.

## Why lost runs give no failed check

Added on 2026-12-17. The rules below were written before the program read a private record.

**The question.** The candidate step needs a failed check, and 53 of the 55 lost runs had no failed check that stayed unrepaired. Why?

This count uses no GPU time and makes no new run. It changes no rule of the endpoint. Only totals are public.

### What was known before the reading

- The [result of the count](#result-of-the-count) above, and the last check state of the 34 lost runs on the 24 first tasks:
  13 with no evidence, 5 unchecked and 16 with a passed check ([Count 2](client-evidence-count.md)).
- The totals by end, status and hidden test result. In 12 of the 55 lost runs, the hidden tests passed and the token limit took the delivery:
  7 on the first tasks and 5 on the new tasks. In 3 of the 55, the client ended with an error.
- A gap in the **check rule**, which decides if the result of a command is evidence for a changed file. Invented messages showed the gap.
  The model changes `prices.py`, and then `python3 -m pytest` reports a failed test. The endpoint gives the state "unchecked" and no failed check.
  The result is the same for `pytest tests/`, for `python3 -m unittest` and for a command that ends with `| tail`.
  When the command names the test file of `prices.py`, the endpoint gives one failed check.

It was not known if this gap caused a lost run without a failed check.

### Input

A **lost run** is a run that is not delivered, as in `scripts/eval/phase0_compare.py`.
The input is the 34 lost runs of the endpoint arm of the Level 1 check and the 21 lost runs of the count on the new tasks.
The program checks the SHA-256 of both `runs.jsonl` files before it reads them.

### Classes

Each lost run gets one class. The first rule that matches decides. A lost run with no class stops the program with an error.

| Class | Rule | Can the candidate step act? |
| --- | --- | --- |
| a. Complete | The hidden tests pass at the end. Only a limit took the delivery | No. The step uses more tokens |
| b. Client error | The status of the run is not `ok` | No |
| c. Failed check | A failed check has no repair, or the last state is "failed" | Yes, today |
| d. Missed failure | An open missed failure exists | Yes, after a repair of the check rule |
| e. Passed check | The last state is "passed", but the hidden tests fail | No. It needs a new source of evidence, and [ATLAS runs no code of the model](../../adr/0026-atlas-runs-no-code-of-the-model.md) |
| f. No check after the last change | The last state is "unchecked" | No. There is no failed result to use |
| g. No change in the last turn | The last state is "none" | No. There is no failed result to use |

A **missed failure** is a shell result with all of these properties:

- It fails by the rule `Succeeded` in `services/proxy/internal/verifier/success.go`.
- A file changed earlier in the same turn.
- The command ran the program or its tests, or the command line hides the exit status of such a run.
- The endpoint connects the result to no changed file.

A missed failure is **open** when no later command of the same turn that ran the program or its tests succeeds.
A later command that hides its exit status also closes it, when its output shows no failure.

Each missed failure has one reason:

- **Hidden exit status:** the command line hides the exit status, for example with `| tail`.
- **No changed file connected:** the exit status is visible. This reason has two parts: a test runner, or another program.

### Decision rule

**N** is the number of different tasks with a lost run in class c or d, over both inputs together. The limit stays 4.

- **N is 4 or more:** one repair of the check rule is the next work, for the reason with the most different tasks in class d.
  If two reasons have the same number of tasks, the reason with more runs decides. If these are also equal, "no changed file connected" decides.
  The repair gets a new registered count, with new seeds and the limit 4.
- **N is less than 4:** the records show no cause in the check rule that a repair can change to reach the limit. No repair follows.

In both cases, V1 stays "Not tested", the switch stays off and nothing is deleted. The deletion of a V3 stage is a decision of the project owner.

The result also gives an upper number: the different tasks with a lost run that has a failed check or a missed failure, repaired or not. It does not decide.

### Program

The class rules are in `services/proxy/internal/verifier/lost_runs_test.go`. They use the turns, the states and the success rule of the earlier replays.
Run it one time, from `services/proxy`. `LEVEL1` is the round folder of the Level 1 check, and `NEW_TASKS` is the run folder of the count on the new tasks:

```sh
ATLAS_LEVEL1_ROUND="$LEVEL1" ATLAS_NEW_TASKS_COUNT="$NEW_TASKS" \
  go test -count=1 -v -run TestLostRunClasses ./internal/verifier/
```

### If V1 runs later

Each smoke check uses its own folder, `$ROUND/smoke-1`, in place of `$ROUND` in all [commands](#commands), with the same program file.
Before the first scored run, start the V3 service and both endpoints again with the round folders.

### Result of the classes

The commit of the rules, the program and its tests is `e5d739cffa44df6ef6e318ffe5b102e555013688`, of 2026-12-17 at 13:58:47 UTC.
After it, the two earlier replays ran again on both inputs and gave the published numbers.
Then the class count ran one time on both inputs, from 13:59:07 to 13:59:12 UTC. No fault stopped it, and no rule changed after it.

Each cell gives the runs, and then the different tasks:

| Class | 24 first tasks | 12 new tasks | Both |
| --- | ---: | ---: | ---: |
| a. Complete | 7 runs, 6 tasks | 5 runs, 3 tasks | 12 runs, 9 tasks |
| b. Client error | 3 runs, 2 tasks | 0 | 3 runs, 2 tasks |
| c. Failed check | 1 run, 1 task | 1 run, 1 task | 2 runs, 2 tasks |
| d. Missed failure | 0 | 0 | 0 |
| e. Passed check | 13 runs, 8 tasks | 0 | 13 runs, 8 tasks |
| f. No check after the last change | 2 runs, 1 task | 8 runs, 6 tasks | 10 runs, 7 tasks |
| g. No change in the last turn | 8 runs, 7 tasks | 7 runs, 4 tasks | 15 runs, 11 tasks |
| **Lost runs** | **34** | **21** | **55** |

A task can have runs in more than one class, so the tasks do not add up.

What ended the runs of each class. The first number is for the first tasks, and the second number is for the new tasks:

| Class | Client | Call limit | Token limit |
| --- | ---: | ---: | ---: |
| a. Complete | 0 and 0 | 0 and 0 | 7 and 5 |
| b. Client error | 3 and 0 | 0 and 0 | 0 and 0 |
| c. Failed check | 0 and 0 | 1 and 1 | 0 and 0 |
| d. Missed failure | 0 and 0 | 0 and 0 | 0 and 0 |
| e. Passed check | 8 and 0 | 4 and 0 | 1 and 0 |
| f. No check after the last change | 0 and 0 | 2 and 6 | 0 and 2 |
| g. No change in the last turn | 1 and 1 | 5 and 4 | 2 and 2 |

Missed failures in all lost runs:

| Reason | 24 first tasks | 12 new tasks | Closed by a later run |
| --- | ---: | ---: | ---: |
| Hidden exit status | 0 | 0 | 0 |
| No changed file connected, a test runner | 0 | 9 | 9 |
| No changed file connected, another program | 0 | 3 | 3 |

**N is 2: one task of the first tasks and one of the new tasks, both in class c. The limit is 4.**
So the records show no cause in the check rule that a repair can change to reach the limit. No repair follows.
V1 stays "Not tested", the switch stays off and nothing is deleted. The deletion of a V3 stage is a decision of the project owner.

The upper number is 8 tasks: 2 of the first tasks and 6 of the new tasks. It does not decide.

**Agreement with the published table.** Each input has 1 lost run with a failed check with no repair, as in the [result of the count](#result-of-the-count).
On the new tasks, two runs have such a check. The lost run is in class c, because its hidden tests fail, so N counts it.
The other run was delivered. The sentence "the hidden tests passed" in that result is about this delivered run.

### What the classes show

**Observations.**

- The gap in the check rule occurs in the records: 12 missed failures, all on the new tasks. A later run of the same turn closed each of them.
- In 13 lost runs on 8 of the first tasks, the last check passed and the hidden tests failed. On the new tasks, no lost run is in this class.
- In 25 lost runs, the last turn has no change, or no check is connected to its last change. A limit ended 23 of them.
- In 12 lost runs, the hidden tests passed and the token limit took the delivery.

**Established.** In the stored records of these 55 runs, the gap in the check rule left no failure open at the end of a turn. So a repair of this gap adds no task to N.

**Hypotheses, not tested.**

- The checks at the client do not cover the behavior that the hidden tests examine. This can explain class e.
- The limit came before the client could check its last change. This can explain a part of class f.
- A request to run a check after the last change can give more evidence. This count does not measure it, and nothing here registers it.

The count does not establish why a run was lost.

### Limits of the class count

- When a limit ended the run, the last client result can be missing. So a last failed check can be missing too.
- A summary of the client can hide an earlier part of a turn. The program then does not see the changes and the runs of that part.
- The endpoint never connects a `.go` file to a run. So a failed run after a change of only `.go` files is a missed failure.
- Class f also holds a run whose later check passed, if the endpoint connected that check to no changed file.
- The candidate step can also act on the first reply of a turn. That form needs no failed check, and N does not count it.
  Added 2026-12-17: [the count of the early rule](early-rule-count.md) gives the numbers of that form.
- The same runs gave the idea for this count and its numbers. A later repair needs new seeds.

The log of the count stays private with the records. Its SHA-256 is `98854ff63c1f9747505413dcf55e699240520a7b0d67d714c8a44e1a67d22ae0`.
