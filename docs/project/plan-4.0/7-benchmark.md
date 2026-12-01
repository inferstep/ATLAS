# Part 7: The proof run

Read [README.md](README.md) first. It defines the terms and the evidence labels.

Release 4.0 keeps the promise that release 3.2.0 had: a research-grade benchmark with long-horizon proof.
This part defines that benchmark. The name in this plan is "the proof run".

---

## 7.1 The question that the proof run answers

"With the same client, the same model, the same engine and the same hardware: does ATLAS 4.0 increase the rate of tasks that are delivered complete and correct?"

The proof run gives one number for this question, with its interval, for each task class. It also gives the false-completion rate, the harm rate and the cost.

It does not answer: "Is ATLAS with a small model as good as a large model?" Release 4.0 makes no such claim.

## 7.2 The lessons that the method obeys

| Lesson (Part 1, section 1.7) | Rule of the proof run |
|---|---|
| L3: a result was withdrawn, because printed examples graded it. | Hidden tests grade each task. The model and the client never see them. |
| L3: the method changed after the result. | The method is registered in the repository before the run (section 7.7). |
| L4: the bare model passed 1.4 %, so no gain could show. | The task set is calibrated so that the bare arm passes 20 to 60 % (section 7.4). |
| L7: "done" was false on failed tasks. | The false-completion rate is a registered measure. |
| The baseline of block 1 also ran with the steering vector. | The steering vector is off in both arms. Both arms use the same engine binary and the same engine flags. |
| L11: the test data chose the configuration. | The configuration is frozen on the development split. The confirmation split runs one time. |

## 7.3 The arms

| Arm | Client | Between client and engine | Engine and model |
|---|---|---|---|
| A (bare) | OpenCode, pinned version, default settings | Nothing. The client points at the engine. | Stock `llama-server`, default model, release flags |
| B (ATLAS) | The same | The ATLAS 4.0 release candidate, release configuration | The same binary, model and flags |

Rules for both arms:

- The client configuration is the same, except for the address of the model, the API key and the context limit that the ATLAS guide sets.
  [INFERENCE] The context limit is a part of the product. A user of the bare engine sets the real window, so arm A uses the real window.
- The engine has two slots, with a window of 32,768 tokens for each slot, in both arms (Part 3, section 3.15).
- The client version, the engine commit, the model file hash and the sampler settings are in the registration. ATLAS does not change the sampler settings of a request.
- Each task runs in a new container with a new workspace and no network.
- Each run has the same limit, in turns and tokens. A run has no time limit.

**No arm for ATLAS 3.x.** The 3.x agent loop is a different client, and release 4.0 does not have it. So it is not a controlled comparison. The proof run has no 3.x run.

## 7.4 The task set

**What a task is.** A workspace, a request in plain words, a hidden test command, and a limit in turns and tokens. The held-out suite of today has this form, with a time limit in place of that limit.

**Sources.**

1. **A new ATLAS suite**, in the existing task format. It needs three strata (section 7.5) and a difficulty that fits the model class.
2. **The frozen held-out block 2** (24 tasks). [RECORD] It is the only data that no ATLAS work has seen (#238). It runs one time, in the confirmation run. Its difficulty is that of block 1, so it is reported apart from the main result.
3. **One public task set**, reported apart. It lets other people compare. The model may know public tasks from its training, but both arms use the same model, so the paired difference stays valid. The absolute pass rate of a public set is not a claim.

**Calibration.** Before the registration, the bare arm runs each candidate task with 2 seeds. Only the bare arm takes part in the selection.
The seeds of the calibration are not the seeds of the proof run. Thus the selection cannot favor one arm of the proof run.

- A task that the bare arm delivers on 2 of 2 seeds in a short time is easy. It moves to the "regression" group. This group is registered, and it checks for harm (section 7.6).
- A task that the bare arm fails on both seeds stays in the main set, if it meets the task specification. Those tasks are where a gain can show.
- Target: the bare arm passes 20 to 60 % of the main set. If the candidate set misses the target, the author changes the set by the difficulty properties of the task specification, not by single results.

**Two splits.**

- **Development split**: used in Phase 0 and Phase 3 to tune K, the budgets and the profiles. Its results are never a release claim.
  These values are settings of the release configuration: numbers and switches. No weight of a model is fitted on these tasks (Part 3c, section 3c.9).
  OPEN for the owner: does the rule "no training on benchmark runs" also forbid a setting from these tasks? The author's reading is "no" (README, section 5).
- **Confirmation split**: written and frozen before Phase 3 ends. Only the bare arm of the calibration runs on it before the proof run. No ATLAS arm does. The people and agents who tune ATLAS do not read its tasks.

**No special case.** A change to ATLAS that names a task, a file of a task or a test of a task is forbidden. A reviewer checks this in each pull request of Phase 3 and Phase 4.

## 7.5 Strata and the long-horizon proof

A stratum is a property of the task. It does not depend on a run. The task author measures it on the reference solution.
"Text to read" is the text of the files and of the command output that the reference solution needs.

| Stratum | Definition | Tasks | Why |
|---|---|---|---|
| Short | The text to read is below 25 % of the slot window. One obligation. | 40 | Checks for harm. [LIT] A compiled prompt can be worse than the full history on short tasks (falsifier F2). |
| Medium | The text to read is between 25 % and 100 % of the slot window. | 50 | The main body. |
| Long | The text to read is larger than the slot window. Several files, several obligations, at least one step that depends on an early fact. | 70 | The long-horizon proof. |

**The label of each request** (added on 2026-11-12). After each request of a run, the harness copies the work folder and runs the hidden check of the task on the copy.
The record gets "successful now: yes or no". These labels only test the turn verifier (Part 3c). No verifier is trained on them (the owner's rule of 2026-11-12). The model does not see them.

**Session scripts.** A session script is a task with 3 to 5 user messages in one session. The messages are fixed before the run. The harness sends each one after the reply to the one before.
At least one later message needs a fact from an earlier task of the script. At least one message has no relation to the others.
A session script is a long task: it must meet the definition of the long stratum. 20 of the 70 long tasks are session scripts. 4 of the 24 development tasks are session scripts.
Reason: real use is a session with many tasks. A benchmark with one message for each session cannot show an error in the session scope (Part 3b).
The hidden tests check the obligation of each message. The report gives the session scripts as a described subgroup. They support no claim of their own.
[MEASURED] `opencode run --continue` sends a second message into the same session (Part 5, test E3).

The report also gives, as description, the turns of each run and if the client compacted the session.
An earlier draft defined the strata by what the bare arm did in a run. A run property cannot define a frozen split (`research/07-gap-review.md`, finding 9).

**The long-horizon claim** needs three measured facts in the long stratum:

1. The delivery rate of arm B is higher than that of arm A: the interval of the difference in the long stratum is above zero.
2. The constraints from the first request still hold at the end. The hidden tests include a check for each one.
3. Completed obligations do not regress. The hidden tests check early obligations again at the end.

[MEASURED, simulation] With 70 long tasks, this test finds a gain of 15 points in about 86 of 100 cases and a gain of 10 points in about 53 of 100 (`research/scripts/proofsim.py`).
If the interval of the long stratum includes zero, release 4.0 makes no long-horizon claim, also when the primary result passes.

For each long task, the report also gives the share of obligations that were met. A long task has few binary passes, and this share shows partial progress.

## 7.6 Measures

**Primary:** delivered tasks. A task is delivered when the hidden test command passes on the final workspace inside the limit of the run.

**Secondary, all registered:**

| Measure | Definition |
|---|---|
| False completion | Among failed tasks: the share where the final reply of the model claims that the work is complete. The grader reads the reply before ATLAS adds its note. A rule and a human check on a sample decide "claims". |
| False alarm | Among delivered tasks of arm B: the share where the note of ATLAS said "not verified". |
| Verifier, false high | Among the outputs that the turn verifier delivered with p at or above the deliver threshold: the share that the hidden check fails. |
| Verifier, false low | Among the first candidates that the hidden check passes: the share with p below the deliver threshold. Each one costs more stages. |
| Early exit | The share of requests that deliver candidate 1 with no more stage, and the added time of the self-check for each request. |
| Harm | For each stratum and for the regression group: the difference in delivery rate, arm B minus arm A, with its interval. A single pair where arm A passes and arm B fails is not a measure of harm, because two runs of one arm also differ. |
| Wall time and tokens | For each run and for each delivered task. |
| Turn health | Invalid tool calls that reached the client, repeated identical calls, edits that did not apply. |
| Mechanism records | For arm B: which mechanism fired on which turn (Part 3, section 3.13). |
| Fail-open events | Level changes and drift events. A proof run with many fail-open events did not test the product. |

## 7.7 The design and the registration

**Design.**

- Paired: each task runs in both arms with the same seeds.
- Three seeds for each task.
- The unit of analysis is the task. For each task, the difference is the share of delivered runs of arm B minus that of arm A.
  The interval is the 95 % interval of the mean difference, from a bootstrap over tasks. Three seeds of one task thus do not count as three independent results.
- The primary test is on the difference over all main-set tasks. The strata are registered secondary results with their own intervals.

**Size.** 160 tasks with 3 seeds: 480 runs in each arm. [MEASURED, simulation] The table gives how often the primary test shows a gain (`research/scripts/proofsim.py`; the bare arm delivers about 40 %; the tasks differ in difficulty).

| Tasks | No true gain | True gain of 5 points | 10 points | 15 points |
|---|---|---|---|---|
| 120 | 0.03 | 0.25 | 0.75 | 0.98 |
| 160 | 0.02 | 0.34 | 0.88 | 1.00 |

An earlier draft planned 120 tasks from a formula for independent pairs. The simulation by task shows that 120 tasks miss a true gain of 10 points in 1 of 4 runs.
A true gain of 5 points is not found at either size. The registration calculates the final size again from the variance that the development split shows.

**Looks.** The run has two looks, after 55 and after 110 tasks. A look can stop the run only when a gain is no longer probable (a conditional power below 10 %).
No look stops the run for a gain. The long-horizon claim needs all long tasks, and a stop for a gain would need a correction of the test.
The registration fixes the order of the tasks at random inside each stratum, so that each look has all strata.

**The registration** is a file in the repository, merged before the first run of the confirmation split. It holds:

1. The hypotheses and the primary test.
2. The arms, the versions and the hashes.
3. The task list of the confirmation split, as hashes. The tasks are published after the run.
4. The seeds.
5. The rules for a run that fails for an infrastructure reason: which failures cause a repeat, and how many repeats.
6. The stop boundaries (section 7.8).
7. The analysis script.

After the registration, the ATLAS release candidate is frozen. A change to it starts a new registration and a new run.

**What counts as a pass for the release** (the gate of Phase 4, Part 8). Decision D5 (section 7.12) sets the two numbers in this rule.

- The interval of the primary difference is above zero, and the difference is 5 points or more, and
- in each stratum, the lower end of the interval of the difference is above −10 points, and
- in the regression group, arm B delivers not more than 5 points below arm A, and
- the false-completion rate of arm B is not higher than that of arm A, at the point value. The report gives the interval of this difference.

If the primary rule does not hold, release 4.0 does not claim a capability gain. Part 8, section 8.3 has the options for the owner in that case.

## 7.8 Decision D3: the GPU time

**State: decided by the owner on 2026-11-11.** The budget for rented cards is 150 US dollars. The owner's direction of the same day: the dev server costs nothing, and it runs each block that it can.
The GPU is used only where a decision needs it. The text after the table gives the rules.

**What the item is.** Each experiment of this plan needs the reference GPU class (16 GB). The table gives each consumer. Each number is an estimate. [INFERENCE]
The estimate uses 10 to 15 minutes for a run. The calibration of Phase 0 gives the real number, and this table is then calculated again.

| Consumer | Phase | GPU hours | Needed for the 4.0 decision |
|---|---|---|---|
| Phase 0: calibration, P0-5, P0-2, P0-3, P0-4, P0-6, one repair round (Part 5, section 5.5) | 0 | 55 to 140 | Yes |
| E-1 (the llama.cpp pin) and S1 (the steering vector) | 1 | 3 to 8 | E-1 yes. S1 no. |
| The Level 1 check of Gate G2 | 2 | 14 to 29 | Yes |
| The verifier bench (Part 5, section 5.6, L3) | 2 | 25 | Yes |
| Phase 3: about nine mechanisms, one new arm of 72 runs for each | 3 | 90 to 160 | Yes |
| C1, step 2: the session scope on 12 session scripts, 3 arms (Part 5, section 5.7) | 3 | 35 to 70 | Yes |
| Calibration of the confirmation split: about 200 candidate tasks, bare arm, 2 seeds | 3 | 65 to 80 | Yes |
| The soak of the release candidate, 3 days | 4 | 72 | Yes |
| The proof run: 160 tasks, 3 seeds, 2 arms | 4 | 160 to 240 | Yes |
| The longer runs of the 20 session scripts in the proof run | 4 | 20 to 50 | Yes |
| Held-out block 2: 24 tasks, 3 seeds, 2 arms | 4 | 29 | Yes |
| One public task set of about 40 tasks | 4 | 40 | No. It lets other people compare. |
| The second model (section 7.9) | 4 | 40 | No. Without it, the claim covers one model. |
| **Total** | | **about 650 to 985** | |

The total is 27 to 41 days of card time on one card. It is not one run: it is about 20 blocks over the full plan.
Four blocks are long on one card: the proof run (7 to 10 days), the soak (3 days), the calibration of the confirmation split (about 3 days) and P0-5 (about 2 days).
Each other block is 25 hours or less. Without the three items marked "no", the total is about 560 to 895 hours.
Not in the table: one return from Gate G4 to Phase 3 (Part 8, section 8.3) costs a second proof run and a second calibration.

**What caused the question.** [RECORD] Each use of the GPU of the ATLAS dev server needs a booking. The ATLAS windows of today are about one to two hours each night.
At that rate the proof run alone needs more than four months. A run that long is also a weak experiment: the engine, the client and the server change during it.
The owner said that 30 days on one card are too long, and gave a budget of 150 US dollars for rented cards.
The owner's direction of 2026-11-11: the dev server costs nothing, because the owner owns it. It can run more than 12 hours in a day. Cost means rented servers only.

**The rented cards.**

- **Where.** A GPU marketplace: Vast.ai first, Prime Intellect second. The card is the model of the dev server, or a card of the same 16 GB class.
- **Price.** [LIT] In November 2026, a card of this class costs about 0.08 to 0.20 US dollars for each hour (`research/08-gpu-rental-and-verifiers.md`).
- **Cost of the full plan.** [INFERENCE] With rented cards only, at 0.12 dollars: about 78 to 118 dollars. At 0.20 dollars: about 130 to 197 dollars. With the dev server first: 32 to 50 dollars (the table below). Disk and data transfer add a small cost.
- **The limit.** The account holds 150 dollars of prepaid credit, with no automatic refill. The credit is thus a hard limit.
  With the dev server first, the rented hours fit the limit up to a mean price of about 0.36 dollars. Above it, the three items marked "no" go first (90 hours).
- **Wall time.** Runs are independent, so several cards run at the same time. With 6 cards, the proof run takes about 27 to 40 hours, not 7 to 10 days.

**Controls for a rented card.** A rented card is a machine of another party, and two rented cards are not equal.

1. Both arms of one task and one seed run on the same card, in sequence. A difference between cards then cannot look like a gain.
2. Each card uses the same image, the same model file (checked by its hash) and the same slot settings.
3. Each card measures its tokens for each second on one fixed prompt before its block. A card more than 10 % away from the dev server is not used, because the report gives the wall time of each task.
4. Each run has an id and can start again. A card that stops loses one run at most.
5. The hidden tests never go to a rented card. The card makes the workspace. A CPU at home grades it.
6. No secret of ATLAS or of the factory goes to a rented card. Decided by the owner on 2026-11-26: an agent session requests each rented card itself on Vast.ai, with a key of limited scope (Part 8, section 8.6).

**The dev server first.** The owner's direction of 2026-11-11: the dev server costs nothing, and the plan uses it for each hour that it can.

1. The card of the dev server is the first card of each block. It runs in each booked hour outside the ATLAS windows.
2. [INFERENCE] That is about 20 hours in each day: 24 hours minus the night window, the smoke window and the bookings of the factory. No record gives this number. The first block measures it.
3. Stages 1, 2 and 3 run on the dev server only. They cost no dollars.
4. In Stage 4, the dev server runs for 10 days. Rented cards take the card hours above that. The 10 days are a start value that the owner can change.
5. The soak needs 3 days with no stop, and the night window stops the dev server each day. The soak thus runs on a rented card.
   If the owner stops the nightly run for 3 days, the soak runs on the dev server and costs no dollars.
6. The pilot, P0-6, E-1 and the time check run on the dev server only: memory, slots and times are facts of this card.
7. The speed check of control 3 compares each rented card with the dev server. Thus the results of the two sources can be in one table.

Each use of the card needs a booking. An agent booking has a limit of 120 minutes, so an agent session makes a series of bookings.
The harness can start again after each booking (control 4). A booking by the owner, or a higher limit on the board, permits a longer block.

**The rules for GPU use.** The owner's rule: the GPU runs only where it is needed.

1. No pull request starts a GPU run. CI uses the CPU: unit tests, replay tests against a recorded engine, and contract tests.
2. A GPU run occurs only at a decision point: a calibration, a gate, a mechanism test, the proof run. The plan has about 20 such points, not one for each change.
3. A mechanism gets its arm of 72 runs only after its replay test shows that it fires on recorded sessions, and how often it fires wrongly.
4. Each block starts with 3 tasks as a smoke check. A defect then costs minutes, not the block.
5. No run is repeated without a written reason in its record.
6. The two looks of the proof run (section 7.7) stop it early when no gain is probable.

**What the owner pays, in dollars and in wall time.** The owner's reply of 2026-11-11: 125 to 270 card hours are too much, and 30 days on one card are too long.
A card hour is one rented 16 GB card for one hour. It costs about 0.08 to 0.20 dollars. The table uses 0.12.
The runs are independent. 10 cards thus do 10 card hours in 1 hour of wall time, for the same dollars. An hour on the dev server costs no dollars, and it costs wall time.
The cost of a block is: runs × tokens for each run ÷ tokens for each second of the card × price for each second.

| Stage | Runs | Card hours | On the dev server | Rented card hours | Dollars | Wall time |
|---|---|---|---|---|---|---|
| 0 | Each replay and each control on a CPU: C1 step 1, R1, the text check, the lens control, the cache replay | 0 | 0 | 0 | 0 | Hours. Done in part. |
| 1 | The pilot and P0-6 | about 5 | All | 0 | 0 | One evening |
| 2 | Phase 0, steps 1 and 2, for Gate G0 | 56 to 99 | All | 0 | 0 | 3 to 5 days |
| 3 | The other direction runs, in about 10 blocks of 12 to 27 card hours | 125 to 270 | All | 0 | 0 | 1 to 2 days for each block |
| 4 | The other claim runs | about 470 to 616 | 200 | 270 to 416 | 32 to 50 | 10 days |
| | The full plan | 650 to 985 | about 385 to 575 | 270 to 416 | 32 to 50 | |

With rented cards only, the full plan costs 78 to 118 dollars. The dev server thus saves about 46 to 68 dollars.
Stage 4 on the dev server only costs 0 dollars and takes 24 to 31 days. The owner's reply of 2026-11-11: 30 days are too long. Thus Stage 4 rents cards.
The choice for Stage 4 is made one time, before Stage 4, with the measured time of a run. The owner can change the 10 days.
Gate G0 with 10 rented cards takes 6 to 10 hours and costs 7 to 12 dollars. On the dev server, it costs 0 dollars and takes 3 to 5 days. The plan uses the dev server.

- The first decision point is Gate G0. It costs 0 dollars on the dev server. If Gate G0 gives STOP, the plan spends no dollars.
- Each stage starts only when the stage before it passed. Stage 0 costs nothing, and it removes mechanisms before a card is rented.
- At 0.20 dollars for each card hour, the rented hours of the full plan cost 54 to 83 dollars. That is inside the limit of 150 dollars.
- [INFERENCE] The author did not check that 10 cards of 16 GB are free at the same time. With 5 cards, each wall time doubles.

**No datacenter card.** The third version of this plan had a rule for an H200 with a fast engine (SGLang), and a bridge experiment B1.
[LIT] An H200 costs about 3.85 to 10.85 dollars for each hour. [INFERENCE] The direction runs would cost about the same dollars there as on 16 GB cards.
The card would save wall time only, with a higher risk. An idle hour costs 30 to 50 times more, and the card measures a system that is not the product.
Parallel 16 GB cards give the wall time without that risk. So release 4.0 rents no datacenter card, and it builds no second engine.
The limit of a run stays in turns and tokens. A faster engine can thus come later with no change of a result.

**Two kinds of runs.** A run that decides a gate or supports a claim is a claim run. A run that tests one mechanism in development is a direction run.

| Kind | Runs | Card hours of the table | Machine |
|---|---|---|---|
| Claim runs | Phase 0 for Gate G0 (calibration, P0-5, P0-6, the repair round), E-1, the Level 1 check of Gate G2, the verifier bench, the calibration of the confirmation split, the soak, the proof run, held-out block 2, the public task set, the second model | about 525 to 715 | The product engine with the product model file, on 16 GB cards. Several cards in parallel for wall time. |
| Direction runs | P0-2, P0-3, P0-4, the mechanism tests of Phase 3, C1 step 2 | about 125 to 270 | 16 GB cards, several in parallel. |

**The checkpoint at 100 dollars.** With the dev server first, each estimate is below the checkpoint. When the spent credit reaches 100 dollars, the next block waits for a written reassessment:
the blocks that remain, their measured cost for each run, and which items marked "no" leave the plan.

**The claim names its machine.** The proof run supports a claim for the product engine on a 16 GB card. A proof run on a fast engine is a different claim. The plan does not propose it.

**Options that the owner did not take.** Stage 4 on the dev server only (24 to 31 days, too long).
Smaller experiments: the proof run would then miss a true gain of 10 points in 1 of 4 cases.

**After the decision.** Each phase names its GPU blocks in its entry conditions. The first rented hours are in Stage 4. Phase 0 runs on the dev server only.
Each dev server block needs bookings (the rule above).

## 7.9 The second model

The main claim is for the tier-1 pair. One more model family of the same size class runs on a subset of the confirmation split (40 tasks, 3 seeds, both arms).
The report gives this result apart, as "transfer to a second model". It is description. With 40 tasks it has no test and supports no claim. [INFERENCE] It costs about 40 GPU hours. It tells whether the gain belongs to ATLAS or to one model's weaknesses.

If the GPU time is short, the second model is the first item to drop. The release notes then say that the claim covers one model.

## 7.10 Threats to validity

| Threat | Control |
|---|---|
| The tasks were tuned on. | Two splits. The confirmation split runs one time. |
| The author of the tasks knows ATLAS's mechanisms and writes tasks that fit them. | A person or agent that did not work on Level 2 writes the confirmation tasks, from a written task specification. |
| The client is not the same in both arms. | One pinned client binary. The configuration difference is registered. |
| The engine cache state differs. | Each run starts a new engine process, or clears the slots. |
| Infrastructure failures hide product failures. | The registration defines both. Each repeat is logged. |
| Nondeterminism of the GPU. | Three seeds, and the analysis by task. |
| The grader is wrong. | Each hidden test runs against a reference solution and against the empty workspace before the registration. |
| The claim grows after the result. | The release notes can use only the registered measures. |
| The claim covers more than the run. | The proof run measures the release configuration under OpenCode with one model. It does not measure Level 1 alone, and it does not measure a tier-2 client. Level 1 alone has the Gate G2 check. A tier-2 client has a recorded session. The release notes state both limits. |

## 7.11 What the proof run produces

1. A report in `docs/reports/` with each registered number, each interval, and each deviation from the registration.
2. The raw records: each transcript, each request record, each grade. They are published with the report, without the hidden tests of tasks that stay frozen.
3. A script that makes each table of the report from the raw records.
4. One paragraph for the README. It replaces the sentence "ATLAS has no current benchmark result".

## 7.12 Decision D5: which gain counts as the promise

**The decision: the smallest measured gain, and the largest loss in one task class, with which release 4.0 can claim "more capable".**

**What the item is.** Release 4.0 keeps the promise of 3.2.0: fully capable and reliable, with a research-grade proof. The proof run gives one number, the gain in delivered tasks, with an interval.
The pass rule of section 7.7 needs two numbers that only the owner can set, because they define the promise.

**What causes the question.** The gap review found that the first pass rule had no smallest gain and no limit for harm (`research/07-gap-review.md`, finding 3).
With that rule, a gain of 2 points with an interval above zero passes. A user cannot see a gain of 2 points.

**Options.**

| Option | Effect |
|---|---|
| A. No smallest gain. An interval above zero passes. | The easiest rule to pass. The claim can be true and without value for a user. |
| B. The interval is above zero, and the measured gain is 5 points or more. No stratum loses more than 10 points. | A gain that a user can see in daily work: 1 task more in 20. The planned size finds a true gain of 10 points in about 9 of 10 runs. |
| C. The full interval is above 5 points. | The strongest claim. It needs a true gain near 15 points, or about three times the tasks and the GPU time. |

**Recommendation: B.** It ties the claim to a gain that a user can see, and the planned size can show it.

**State: the owner agreed with B on 2026-11-11.** The gain must be outside the noise of the runs. The owner expects a gain much larger than 5 points.
The rule does not change with that expectation: 5 points is the floor, not the target. The report gives the measured gain with its interval, whatever its size.
[MEASURED] In the simulation of section 7.7, the planned size finds a true gain of 10 points in 88 of 100 runs, and a true gain of 15 points in each run.
[MEASURED] The same simulation finds a true gain of 5 points in only 34 of 100 runs. Thus a true gain at the floor fails this rule in about 2 of 3 runs.
The planned size confirms reliably only a true gain near 10 points or more. The registration calculates the final size again (section 7.7).

**After the reply.** The two numbers go into the registration of the proof run. They do not change after the first run of the confirmation split.
