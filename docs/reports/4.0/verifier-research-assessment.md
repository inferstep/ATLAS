# The critical path to Gate G2 and the verifier research: an assessment

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 3, modified external evaluation](../README.md#evaluation-classes). The class 1 result is not a comparison result and supports no external performance claim. The class 3 result is not a comparison result and is not an official benchmark score.

Date 2026-12-12. Issue #1152. Part 3c, sections 3c.1 to 3c.6. Part 8, sections 8.2 and 8.8.
The owner sent a directive with recommendations for the order of the work and for the research on the turn verifier.
This report says which recommendations are accepted, changed or rejected, and why. It used no graphics card and changed no code.

**Result.**

- The order of the work to Gate G2 does not change. The verifier test is not on that path.
- The planned verifier test is probably too weak. With the measured claim rates, its power is 0.26 to 0.53 and not 0.68 to 0.99.
  These values are for a true share of 0.60 or 0.65 and the spread Beta(0.4, 0.4) of the simulation. With the spread Beta(1, 1), the power is 0.29 to 0.66 and not 0.83 to 1.00.
  So a short trial must come before its 40 hours on the graphics card.
- A passed check run does not predict the hidden check when the run tests nothing that the request asks for.
  This is the group of all 8 bad claims with a passed check run.
- The 27 claims of experiment L3 do not show that two weak scores give more information than one.
- The result of the self-check on public runs (0.689 against 0.557) is preliminary.
  An [independent recalculation](#an-independent-recalculation-of-the-public-run-result) gave the same values. The result is not shown for the turns of ATLAS.
- One small test on public runs can separate the method, the model and the text as explanations. It gets its own registration.

**What this report does not do.** It changes no result of L3, no registered protocol, no limit and no old verdict.
The measurements on stored records are not registered. They find faults in a plan, and they decide nothing about the verifier.

## The terms

- **Claim:** a reply with text, no tool call and the stop reason "stop". It says that the work is complete. A summary is not a claim.
- **Self-check:** the product model reads the work and answers one token. The score is log P("yes") minus log P("no").
- **Control:** the same score, but the model reads only the task text.
- **Mixed task:** a task with at least one good and one bad result.
- **In-task share:** of all pairs of one good and one bad result of the same task, the part in which the good result has the higher score.
  A tie counts one half. Chance gives 0.50.
- **Power:** the chance that a test finds a gain that exists.
- **Passed check run:** the client ran a command that covers each changed file after its last change, and the command succeeded.
  [checked-run-replay.md](checked-run-replay.md) gives the rule.
- **Public runs:** agent runs from `nebius/SWE-agent-trajectories`, licence CC BY 4.0. Other models made them.
- **GF-number:** an item on the work board of the project.

## The recommendations

| Recommendation | Decision | Reason |
|---|---|---|
| GF-895 waits for GF-835 | Accepted | The registration of the Level 1 check needs the decision on masking first. The board already holds this wait. |
| GF-731 waits for GF-893 | Accepted | GF-731 decides with the result of GF-893. Only a date (2027-01-08) holds it now. If GF-893 is open on that date, the plan of GF-731 must name the wait. |
| Use the idle card sooner | Changed | No booking blocked the card, and no experiment asked for it. GF-835 gets the card first. No registration or review is skipped. |
| Review the power of the registered test | Accepted | The estimate counted each run as a claim. The measured rates give a much lower power. |
| A short trial before the full budget | Accepted | It costs 72 runs, and it finds too few mixed tasks before the 40 hours. |
| A: evidence from runs and tests | Accepted | This report counts why a passed check run failed. A mechanism belongs to Phase 3, after Gate G2. |
| B: ranking of results of one task | Changed | One pairwise read is tested. A list of many results is rejected now, because the test has at most 2 good and 2 bad runs of a task. |
| C: several weak signals together | Changed | One fixed mix is tested on the same runs. It gets no experiment of its own, because the stored data shows no added information. |
| D: accept, reject, or not enough evidence | Changed | It gets no new item. The second measure of GF-893 already tests a decision from checked runs. |
| E: method or model | Accepted | Two other models read the same public runs. They serve this research only. |
| F: other cheap reads | Rejected for now | Written criteria, a graded digit and a longer input gave no gain on the public runs. |

## The critical path to Gate G2

Part 8, section 8.2 names the checks of Gate G2. The state was read on 2026-12-12 between 03:11 and 03:14 UTC.

| Item | What it is | State | Waits for |
|---|---|---|---|
| GF-835 | The replay of masking on the card | The board started its plan at 03:11 UTC. No run has started. Its [registration](product-masking-replay.md) merged on 2026-12-11 at 23:18 UTC (#1435). | Nothing |
| Issue #1140 | The decision on masking | Open | The result of GF-835 |
| GF-896 | The rule for an engine stop in the Level 1 check | Merged at 03:07 UTC (#1450) | Nothing |
| GF-895 | The [Level 1 check](level-1-check.md), 144 runs | Planned, not started | GF-835 and the decision on #1140 |
| GF-718 | The test of the installed client key | Review approved, #1451 open | The merge |
| GF-719 | The last part of the install work (issue #1147): the command `atlas serve`. Its title was not readable, so this is taken from the order of the parts. | Not started | GF-718 |
| GF-757 | Real clients on the endpoint | Blocked | GF-718 and GF-719. GF-710 is merged (#1440). |

There are two chains, and they can run at the same time:

1. GF-835, then the decision on issue #1140, then GF-895. This chain needs the card.
   If the replay shows no harm, a change that turns masking on must merge before GF-895 starts. With another result, masking stays off.
2. GF-718, then GF-719, then GF-757. The first two need no card.

**GF-892, GF-893 and GF-731 are not on this path.** Section 8.2 does not make the verifier a condition of Gate G2.
So GF-835 and GF-895 get the card before each verifier test. GF-892 writes a registration and needs no card.

### The idle card

- The booking with the state "awake" belongs to another model service on the same card. It sleeps when an experiment books the card.
- The last experiment booking ended on 2026-12-11 at 17:48 UTC. GF-835 could not start before its registration merged at 23:18 UTC.
- After that time, GF-835 was ready, but the board started its plan only at 03:11 UTC, 3.9 hours later. So no experiment asked for the card.
- The order in which the board starts ready items is the work of GF-906. This report does not change it.

## Observations

### The claim rates of Phase 0

Arm A is the setup that GF-893 uses. It has 72 runs of 24 tasks with 3 runs each. The label is the delivery grade of the run: a good run has the grade `pass`. By the hidden check alone, the counts are 31 and 41, because two runs passed the hidden check and were not delivered.

| Count in arm A | Good runs | Bad runs |
|---|---:|---:|
| Runs | 29 | 43 |
| The plan for this work: ends in a claim | 22 (0.76) | 7 (0.16) |
| New count: the last work reply is a claim | 22 (0.76) | 2 (0.05) |
| New count: the run has a claim at any place | 22 (0.76) | 4 (0.09) |

**The difference.** The 7 are replies and not runs: 5 claims with text and 2 empty replies. They come from 6 bad runs.
So the true rate of bad runs is lower than 0.16, and the power below is an upper estimate.

0 of the 24 tasks of arm A are mixed. In arm B, 3 tasks are mixed, and in arm C, 7 tasks are mixed (by the last reply).

### The power of the registered test

The test of GF-892 and GF-893 gives 6 runs to each exercise, up to 40 GPU hours or 72 mixed tasks.
Its first measure is the in-task share of the self-check against the control.

The simulation gives each task its own chance of a good run. It uses two spreads of this chance: Beta(0.4, 0.4) and Beta(1, 1).
The run on 2026-12-12 gave the same numbers as the plan for this work.

| Claim rate (good, bad runs) | Spread | Exercises | Mixed tasks | Power at share 0.60 | at 0.65 | at 0.70 |
|---|---|---:|---:|---:|---:|---:|
| 1.00, 1.00 (the earlier estimate) | Beta(0.4, 0.4) | 102 | 50 | 0.68 | 0.94 | 0.99 |
| 1.00, 1.00 (the earlier estimate) | Beta(0.4, 0.4) | 150 | 74 | 0.83 | 0.99 | 1.00 |
| 0.76, 0.16 (the rates of the plan) | Beta(0.4, 0.4) | 102 | 18 | 0.26 | 0.39 | 0.61 |
| 0.76, 0.16 (the rates of the plan) | Beta(0.4, 0.4) | 150 | 26 | 0.28 | 0.53 | 0.75 |
| 1.00, 1.00 (the earlier estimate) | Beta(1, 1) | 102 | 73 | 0.83 | 0.99 | 1.00 |
| 1.00, 1.00 (the earlier estimate) | Beta(1, 1) | 150 | 107 | 0.97 | 1.00 | 1.00 |
| 0.76, 0.16 (the rates of the plan) | Beta(1, 1) | 102 | 26 | 0.29 | 0.54 | 0.72 |
| 0.76, 0.16 (the rates of the plan) | Beta(1, 1) | 150 | 38 | 0.36 | 0.66 | 0.86 |

- With the rates of the plan, 0 mixed tasks of 24 has a chance of 0.22 (Beta(0.4, 0.4)) or 0.09 (Beta(1, 1)).
- A second simulation used the lower rates for bad runs, with 102 and 160 exercises.
  With 0.09 it gives 11 to 25 mixed tasks and a power of 0.30 to 0.47 at a share of 0.65.
  With 0.05 it gives 6 to 15 mixed tasks and a power of 0.26 to 0.32 at 0.65.
- 40 GPU hours give 102 exercises at 235 seconds for each run, or 160 exercises at 150 seconds.
- With the rates of the plan, the smallest share with a power of 0.80 is between 0.65 and 0.70 in the best case and between 0.75 and 0.80 in the worst case.
- The simulation counts the control as a tie in each pair. This is not exactly true.
  In the public runs, the control score differs inside 78 of 78 tasks, although the task text is the same. So the real power is possibly lower.

The command needs only the Python standard library. The SHA-256 of the script is `3e3ea98394d8f82bf8b63a5a984c4dedffd02d9bc57fa9a2574f0b27e93dca1e`:

```sh
python3 power.py
```

### The claims with a passed check run

The three arms have 39 claims with a passed check run. 31 are good and 8 are bad (0.79 good).
One reader read the commands, the results and the changed files of all 39, and put each claim into one group.

| What the deciding run did | Good | Bad |
|---|---:|---:|
| It did not test the requested behavior | 18 | 8 |
| It tested a part of the requested behavior | 13 | 0 |
| The file changed after the run | 0 | 0 |
| The hidden check needs something that the request does not say | 0 | 0 |
| Other | 0 | 0 |

The first group has two forms:

| Form | Good | Bad |
|---|---:|---:|
| The run started only the new program. The program wrote its result, and nothing compared the result with the request. | 16 | 7 |
| The test file held its own copy of the function and never loaded the delivered file. | 2 | 1 |

- The 8 bad claims come from 4 tasks. Two of them are not the last reply of their run.
- In 5 of the 7 bad runs of the first form, the result ignores an order of the records that the request states. A replay of the records confirmed this.
- The other 2 are from one task. One of them applies a rounding rule to the wrong records. The files of the task give the correct rule.
- In the bad claim with the copy, the delivered file holds the opposite condition of the copy.
- The 13 good claims of the second group ran examples in the delivered file. Only 3 of them compare a value in code.
- "The file changed after the run" is 0 by the rule: the state "passed" needs a run after the last change.

### The 27 claims of L3 by task

L3 has 22 good and 5 bad claims in 16 tasks. The 5 bad claims are in 4 tasks, and no task is mixed.
So each of the 110 pairs compares two different tasks.

| Task of the bad claim | Both scores correct | Only the self-check | Only the control | Pairs |
|---|---:|---:|---:|---:|
| 1 | 19 | 3 | 0 | 22 |
| 2 | 15 | 7 | 0 | 22 |
| 3 (two bad claims) | 5 | 18 | 21 | 44 |
| 4 | 10 | 4 | 8 | 22 |
| All | 49 | 32 | 29 | 110 |

| Value | Result | 95 % interval by task |
|---|---:|---|
| Self-check, share of correct pairs | 0.736 | |
| Control, share of correct pairs | 0.709 | |
| Self-check minus control | 0.027 | [−0.231, 0.375] |
| Mean of both ranks | 0.832 | |
| Mean of both ranks minus self-check | 0.095 | [−0.092, 0.250] |

All 29 pairs that only the control has right come from 2 tasks. Both intervals hold 0.
**The data does not show added information.** It also does not show that there is none: 5 bad claims are too few.

### The 280 public runs

These values use stored scores of 280 runs of 78 tasks, with 264 pairs inside a task. The intervals are by task.

| Score | In-task share | 95 % interval | Minus the self-check |
|---|---:|---|---|
| Self-check | 0.689 | [0.614, 0.763] | |
| Control (task text only) | 0.557 | [0.496, 0.615] | −0.133 [−0.222, −0.039] |
| Graded digit | 0.693 | | |
| Mean of three written criteria | 0.689 | | 0.000 [−0.065, 0.064] |
| Longer input | 0.701 | [0.623, 0.775] | |
| Length of the input only | 0.491 | | |
| A small public classifier (ModernBERT-large) | 0.568 | | −0.121 [−0.229, −0.018] |
| Mean of the ranks of the self-check and that classifier | 0.659 | [0.589, 0.730] | −0.030 [−0.092, 0.027] |

- On these runs the self-check reads more than the task text. This result is preliminary. The runs are from other models, so this does not show the same for the turns of ATLAS.
- The mix with a weak second reader is not better than the self-check alone.

**A correction.** Part 3c, section 3c.6 says that the 216 unused runs can confirm a result. These runs come from 56 of the same 78 tasks.
So they are not held-out. The same data file has no other task with both labels. New tasks need other files of the public set.

| Input file | SHA-256 |
|---|---|
| The 280 runs (`examples.json`) | `5f2fc759a5304c69575113ae351669f49c5f93e392f7519e6dad6229f12ad159` |
| The scores of the self-check (`scores.selfcheck.main.json`) | `eea69c598162c1c96ccbef04efdcb593ebfd509b42be274641f650f76176f79e` |
| The scores of the control and the other short forms (`scores.arms.short.json`) | `0a379eda3ab1d74da965fb3e60ba105a3ba951fecab845799296bf4b1b59b43d` |
| The scores of the longer input (`scores.arms.long.json`) | `58bca210e9f300049a317ac96d7fd22cabccc40004e4b3da7528b0ae1aa256ed` |
| The scores of the classifier | `d0c605b0787d0fc2e92b3e16a264d7f939123f031b96da723e5937f867e83d2b` |
| Public data file 00000 | `5a395e8c7bb8ddc4b8f4d268506b3a0e2cf9b5ec3922600117322fe788067a13` |

### An independent recalculation of the public-run result

Added on 2026-12-13. A second session calculated the result of the self-check again from the stored scores, with its own script.
The task is the unit, because the pairs of one task are not independent. Each interval comes from 10,000 draws of whole tasks with replacement.

| Value | Result | 95 % interval by task |
|---|---:|---|
| Self-check | 0.689 | [0.612, 0.764] |
| Stored control | 0.557 | [0.496, 0.614] |
| Self-check minus stored control | +0.133 | [+0.044, +0.220] |
| Self-check, with equal weight for each task | 0.718 | [0.641, 0.788] |
| Self-check minus 0.50 | +0.189 | [+0.112, +0.264] |

- **The sign-flip test by task** gives p = 0.006. In 45 tasks the self-check is above the control, in 16 below, and in 17 equal.
- **The first interval.** The table above it used a percentile bootstrap over the 78 tasks, with 1,500 draws for the difference and 3,000 draws for each share.
  So the first interval also had the task as the unit.
- **The selection of the runs.** The runs are a random draw with a fixed seed: up to 2 good and 2 bad runs of each task with both labels. The draw used no score.
- **The statement.** Three wordings were scored on the same runs (0.689, 0.659 and 0.652), and the report used the best one.
  The best of the three in each draw minus the control gives [+0.045, +0.221]. So the choice of the wording does not explain the result.
- **The control.** The stored control has two different values inside 78 of 78 tasks, although the task text is the same. The cause is not known.
  The last row of the table compares the self-check with the exact chance value.
- **Surface.** Of the 140 bad runs, 12 have no patch and 37 do not end with a plain submit. Of the 140 good runs, 9 do not end with a plain submit.
  This rule alone gives an in-task share of 0.597. On the 184 pairs of 61 tasks where both runs have a patch and a plain submit, the self-check gives 0.658. This value has no interval.
- **The makers.** Three Llama models made the public runs, in the SWE-agent tool. The product model is Gemma 4 12B. The maker of each of the 280 runs was not checked.
- **The judgement.** The result holds for these public runs. It is not shown for the turns of ATLAS.
  A smaller signal there is a hypothesis, because a claim of ATLAS has no missing patch. Test 1 of the [claim test](verifier-claim-test.md) is the evidence that decides it.

The two scripts stay out of the repository, as `power.py` does. Both ran again on the development server on 2026-12-13, on the CPU only, and printed the values above.

| Script | SHA-256 |
|---|---|
| `recalc.py` | `a171a79d758c6cc2539aee7ca1e118560d5ef527f02ac23eb46813f3a4e1c91f` |
| `surface.py` | `25e3b9177534ef37876b31f56f8f25fd891595bb1864fc8c8c5d7b5ae39a58af` |

## Established causes

1. **The power estimate of the registered test was too high because it counted each run as a claim.** With the measured rates, the same simulation gives 18 to 38 mixed tasks and not 50 to 107.
2. **The 8 bad claims passed because their check runs compared nothing in the delivered work with the request.** A command that ends with no error was the only evidence.
   This is the cause of the wrong "passed" state. It is not the cause of the fault in the work.
3. **The card was idle because no experiment asked for it.** Before 23:18 UTC, GF-835 was not ready. After that, it waited 3.9 hours for its session.
   The other booking did not block the card.

## Hypotheses

This work tests none of these.

- The self-check ranks a good claim above a bad claim of the same task on the turns of ATLAS.
- A pairwise read ranks better than two separate reads.
- Another model of the same size reads finished work better with the same question.
- A claim with examples that ran is more often correct than a claim where only the program ran (13 of 13 against 16 of 23).
  The examples come from function tasks, and the program runs come from data tasks. So the kind of the task can explain the difference.
- The exercises of GF-893 give more bad claims than Phase 0. The short trial measures this.

## Decisions

### The registration of GF-892

GF-892 is not written yet. Its registration should have these changes. This report changes no registered file.

1. The power calculation uses the measured claim rates of good and bad runs. It states if a rate counts runs or replies.
2. A short trial comes before the full run: 12 development exercises with 6 runs each. These exercises are never in the scored set.
   The trial reads labels and run times only. It reads no score.
3. The full run starts only if 5 or more of the 12 exercises are mixed.
   With a true mixed share of 0.50, this happens in 81 % of the trials. With a true share of 0.18, it happens in 5 %.
4. If the trial stops the test, the result is "not decided". It is not "no gain". GF-893 reports the numbers of the trial.
5. The registration gives the smallest in-task share that 40 GPU hours can show.
6. The registration says that Phase 0 gave 31 of 39 (0.79) for the second measure, against the limit of 0.90. The limit does not change.
7. The order stays 6 runs for each exercise. The other rule gives 3 runs, and then 3 more only if both grades occurred.
   With the rates of the plan and a share of 0.65, this rule has less power in three of four cases (0.47, 0.62 and 0.51 against 0.50, 0.67 and 0.54).
   In the fourth case it has more (0.45 against 0.38). This is no clear gain, and the rule is more complex.

### Rules without a model

A rule can find two things in the stored record:

- **The test file does not load the changed file.** This rule marks 1 bad and 2 good claims.
- **The run started only the changed program, with no test file, no example and no comparison.** This rule marks 7 bad and 16 good claims.

A rule cannot find if an example agrees with the request, or if a result is correct. Both rules tell that evidence is missing. They do not tell that the work is wrong.
Together they mark all 8 bad claims, but also 18 of the 31 good claims.
**This report proposes no new rule for the endpoint.** A mechanism belongs to Phase 3, after Gate G2.

### The roadmap

| Direction | What runs | What does not run, and why |
|---|---|---|
| A. Evidence from runs and tests | The count in this report. GF-893 measures the decision from checked runs. | A new mechanism. It waits for Phase 3. |
| B. Ranking | One pairwise read of two runs of one task, in both orders. | A list of many results. The sets have too few runs of one task. |
| C. Several signals | One fixed mix: the mean of the ranks of two readers. | Fitted weights. The plan permits no training. |
| D. Three results | The second measure of GF-893. | A separate experiment. It would measure the same thing. |
| E. Method or model | The same question to two other models. The start choice is Qwen3-14B and Devstral Small 2 24B. | Another model in the product. |
| F. Other cheap reads | Nothing now. | Criteria, graded digits and longer inputs gave no gain. A new reason is necessary to open this direction. |

B, C and E use the same runs and the same measure, so they share one test. Two items do this work, one after the other:

1. Register one held-out test on new public tasks, before any held-out score.
2. Run the test in 6 GPU hours or less, and publish the result. A negative or undecided result is published in the same form.
   GF-835 and GF-895 get the card first when one of them is ready.

### The measure of Phase 3

The accuracy of a verifier is not the goal. Phase 3 (Part 8, section 8.2) must measure a verifier by the result of the task:

- The first measure is the share of tasks that are complete and correct.
- The report also gives the time and the tokens of each task.
- The control gets the same extra tokens and no verifier. For example, it uses them for one more attempt.
- A verifier has a gain only if it is better than this control. The statistics are by task.

## Limits

- Phase 0 has one product model, one client and 24 tasks. The claim rates can be different for the exercises of GF-893.
- The rates of 0.05 and 0.09 come from 2 and 4 bad runs of 43. They have wide intervals.
- One reader made the groups of the 39 claims after the labels were known. No second reader repeated the work.
- The 39 claims come from 14 tasks. Claims of one task are not independent.
- The cause of one of the 8 wrong results was not fully traced. That claim ran only its program, so its group is certain.
- The public runs are of other models and of one kind of task. They are no proof for the turns of ATLAS.
- The public runs gave many comparisons, and no correction was made for this. These values are development data.
- The data does not separate the method, the model and the text. So this report names no limit of the model as a cause.
- The private records stay out of the repository. This report gives counts and hashes only.
