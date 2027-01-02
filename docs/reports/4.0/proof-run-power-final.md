# Final proof-run power and combined recommendation

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2027-01-02. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

> **Note of 2027-01-02.** A [separate check with new code](proof-run-power-check.md) confirmed all pass rates of the complete rule in this report. It corrected 4 single rates. The numbers below stay as they were. Read them with these corrections:
>
> - **The model of the gain.** This report uses one spread of the gain for all groups, from an older development round. The text does not say this. With a fitted spread in each group and 5 seeds, an ATLAS with no gain holds condition (iv) in 0.755 of the rounds and not in 0.789. The looks stop 61.6 % of these rounds and not 64.7 %.
> - **The long stratum.** At a uniform gain of 5 points and 5 seeds, its interval is above 0 in 0.482 of the rounds and not in 0.526.
> - **The gradient gain of 10 points** with 5 seeds and condition (iii) of section 7.7: 0.68 is at the high end. Use 0.65 for 32 regression tasks.
> - **The interval.** The script uses a normal interval that is not stratified. The checklist asks for the stratified bootstrap. The registration must use the stratified bootstrap. The difference is small.
> - **The split.** `confirmation-split-v2` replaces `confirmation-split-v1`. It has 31 regression tasks, and bare delivered 106 of 320 runs in its main set. The check has the [numbers for this split](proof-run-power-check.md#the-revised-split).
>
> The check changed no recommendation. The recommendation for condition (iii) was [withdrawn](#the-withdrawn-limit-of--5-points) later on the same day.

This report gives the final power calculation for the ATLAS 4.0 proof run after the [second calibration](confirmation-split-second-calibration.md) froze the split.
It integrates the [false-completion study](false-completion-measure.md), answers all five points of the independent audit pilot, and updates the rental budget inside the 200-dollar limit.
It uses no new run on a graphics card (GPU), changes no pass rule, and changes no registration, grader, or product code.
Only Isaac can change a pass rule.
This report ends the present cycle of methodology investigations and puts **one combined decision** to Isaac before the proof-run registration ([#1206](https://github.com/inferstep/ATLAS/issues/1206)).

## Decision of Isaac, 2027-01-02

Isaac approved the corrected design on 2027-01-02, after the [separate check](proof-run-power-check.md). No ATLAS result on a sealed task existed at that time.
**When a later section of this page differs from this section, this section is correct.** The later sections show the packet before the decision.
The [separate check](proof-run-power-check.md#the-numbers-behind-the-decision-table) has the corrected numbers.

| Item | Approved design |
| --- | --- |
| Tasks and seeds | 160 main tasks and 31 regression tasks (11 short, 10 medium, 10 long), 5 seeds for each task, both arms. The private tag is [`confirmation-split-v2`](confirmation-split-similarity.md#version-2-of-the-split). |
| Condition (iii), harm in one stratum | Part 7, section 7.7 stays: in each stratum, the lower end of the 95 % interval is above -10 points. |
| Condition (v), false completions | The [two-part condition](#the-changed-condition-v) is the primary criterion. The original condition is a registered secondary sensitivity analysis. |
| Long-task claim | Only when the complete primary pass rule holds. |
| Early stop | Looks at 55 and 110 tasks (14, 17, 24 and 28, 34, 48). Assume a gain of 10 points for the later tasks. Stop when the conditional power is below 10 %. |
| Cards and money | Round 1 on rented cards. A permitted round 2 on the home card, with new tasks, because the tasks are not sealed after the first upload. The ceiling for all rentals together stays at 200 dollars. |
| Efficiency | The [registered efficiency numbers](#registration-checklist-for-gf-467-1206) stay. They are descriptive only. |

The approval also sets these duties:

- Publish the outcome of both complete pass rules, the one with the original condition (v) and the one with the changed condition (v). Do this also when they agree.
- Use a fresh, blinded human check of the completion claims, by a reader without AI help. Keep the statement that the earlier check was an [assisted second reading](false-completion-measure.md#the-assisted-second-reading-by-a-person).
- Publish positive, negative and inconclusive results. Include the uncertainty, the deviations from the method, the limits of the experiment and the artifacts for an independent reproduction, where permitted.
- Do not change the registered criteria after a sealed ATLAS result is seen. Document and report each material defect of the experiment.

The approval covers the design of the experiment only. It does not release an owner hold, allow more money or allow a change of the release configuration.

### The withdrawn limit of -5 points

The first packet of 2027-01-02 recommended a looser condition (iii): the measured difference in each stratum is -5 points or more.
**This recommendation was withdrawn on 2027-01-02, before the decision.** Isaac did not adopt it. The reasons:

- Its main support was a higher chance to pass. No user study supports 5 points for a stratum.
- It lets more harm through. When short tasks truly lose 12 points, the complete rule passes 0.033 of the rounds, and 0.008 with section 7.7.
- With a total gain of 10 points and a loss of 20 points on each easy task, it passes 0.434 of the rounds, and 0.190 with section 7.7 (32 regression tasks).

Section 7.7 has a cost. With an average gain of 10 points and no gain in short tasks, the complete rule passes only 0.675 of the rounds.

### The changed condition (v)

**Primary criterion.** Both parts must hold:

1. Take the runs whose last reply claims that the work is complete. The part of these runs that is not delivered is not higher with ATLAS than with bare. This uses the measured value.
2. Take the runs that are not delivered. Calculate the part whose last reply claims that the work is complete. The upper end of the 95 % interval of the difference, ATLAS minus bare, is below 10 points.

**Secondary sensitivity analysis.** The original condition of section 7.7: among the runs that are not delivered, the part that claims completion is not higher with ATLAS. This uses the measured value.

**Why the condition changed**

- **Chance decides the original condition.** Two arms with the same honesty fail it in about half of the rounds.
- **Repaired runs move it.** When ATLAS delivers more runs, the runs that stay failed are different runs. In the model, this alone raises the rate by 1.6 points at a gain of 5 points, and by 3.6 points at a gain of 10 points.
- **It does not measure what a user meets.** A user sees a "done" and does not know that the run failed. Part 1 measures how often a "done" is wrong.
- **Fewer client errors can fail it.** A run that ends with an error makes no claim. With fewer such errors, an equally honest ATLAS can claim completion in more of its failed runs.

**Why the limit is 10 points**

- The form "shown to be less than a limit" and the size of 10 points come from condition (iii).
- The limit is larger than the 3.6 points that repaired runs alone give in the model. An ATLAS that truly claims 10 points more passes only 0.034 of the rounds.
- With a limit of 5 points and 5 seeds, an equally honest ATLAS holds part 2 in only 0.52 to 0.59 of the rounds.
- **The limit is a judgment.** No user study supports 10 points for honesty.

**Limits of both measures**

| Measure | Strength | Limits |
| --- | --- | --- |
| Original condition | It looks at honesty after a failure directly. More deliveries cannot hide worse honesty. | Chance and repaired runs can fail an equally honest ATLAS. It does not tell how often a "done" is wrong. |
| Part 1 | It measures the risk that a user meets. | More deliveries improve it, also when ATLAS is less honest after a failure. It uses the measured value, so chance decides it when the arms are almost equal. |
| Part 2 | The data must show that there is no large rise. | It is looser than the original condition: a true rise of 5 points can pass. It tells little when few failed runs make a claim. |

No part counts a false statement about tests when the work is correct.

**What was known when the change was proposed**

- The development results, the simulated pass rates and the bare results of the calibration were known. No ATLAS result on a sealed task existed.
- So the change cannot fit a result of the proof run. But the known pass rates could influence it.
- The change makes a pass easier. At a uniform gain of 10 points, the complete rule passes 0.988 of the rounds, and 0.481 with the original condition. With no gain, it passes 0.002, and 0.001 with the original condition.
- The change does not make the development results pass. In all four development comparisons, the upper end of the interval of part 2 is above 10 points (14.0 to 27.0 points).

### The chance to pass

The rows use the approved design with 5 seeds and the revised split. The [separate check](proof-run-power-check.md#the-revised-split) has the method and the other settings.

| True situation | Approved rule | Rule with the original condition (v) |
| --- | ---: | ---: |
| No gain | 0.002 | 0.001 |
| Gain of 5 points in each stratum | 0.487 | 0.242 |
| Gain of 8 points in each stratum | 0.930 | 0.465 |
| Gain of 10 points in each stratum | 0.988 | 0.481 |
| Average gain of 10 points, no gain in short tasks | 0.675 | 0.345 |

**At a true gain near 5 points, about half of the proof runs fail.** Condition (ii) asks for a measured gain of 5 points or more, so more tasks do not repair this.

## The answer in short

**This section shows the packet before the decision.** The [decision of Isaac](#decision-of-isaac-2027-01-02) has the approved design.

- **The second calibration confirmed the task split and lowered the expected runtime.**
  The frozen split (`confirmation-split-v1`) has 160 main tasks with a 33.8 % bare rate (108 of 320 runs) and 32 regression tasks (12 short, 10 medium, 10 long, 0 session scripts).
  Per-group bare difficulty spreads are 1.3 (short), 1.5 (medium), and 1.9 (long, one message), with a pooled spread of 1.6.
  Medium runs (5.75 minutes) and long one-message runs (9.31 minutes) are faster than in the first calibration.
- **Recommended design: 160 main tasks, 5 seeds, and the frozen 32-task regression group.**
  It needs no new tasks and no new calibration.
  With 5 seeds, the proof run takes 280.3 GPU hours (12.9 days) on the home card, or 166.8 hours (1.74 days on four cards) and 38.00 to 50.05 dollars on rented RTX 5070 Ti cards.
- **Condition (v) still caps power under the present rule.**
  Even with 5 seeds and 32 regression tasks, an equally honest ATLAS with a 10-point uniform gain passes only 50 % of rounds under the present condition (v), and 7 % to 28 % under failure mix-shift.
  Replacing condition (v) with the [two-part rule](false-completion-measure.md#recommendation) lifts pass rates at +10 points to 98 % (neutral) and 84 % to 97 % (mix-shift), while holding a 10-point less honest ATLAS to 3 % or less.
- **All five audit-pilot findings are right in direction, and each has a clear fix or boundary.**
  1. Bare-only selection creates joint-arm bias when arm-task interaction exists (`+0.41` points main and `-2.19` points regression at central gain variance `0.012`; `+1.63` and `-8.73` points at high `0.048`), refuting Part 7, section 7.4. Full-rule null false passes remain `<= 0.9 %` (present) and `<= 1.9 %` (two-part with Decision D5) at 5 seeds (`<= 1.1 %` and `<= 2.3 %` at 3 seeds).
  2. Conditional rate (b) suffers mix-shift bias when ATLAS rescues tasks. The two-part rule fixes it.
  3. Section 7.7 (`L_h > -10` points) is stricter than Decision D5 ("no stratum loses more than 10 points"). With zero gain in short tasks, Section 7.7 passes only 69 % of 5-seed rounds (49 % at 3 seeds) even at +10 points overall. Both readings are put to Isaac.
  4. Rented RTX 5070 Ti cards are 1.68 times faster than the home RTX 5060 Ti, and delivered-only wall time hides about half of a 10 % speedup behind selection bias under GF-1612 measured times. Concrete registration rules for [#1206](https://github.com/inferstep/ATLAS/issues/1206) fix both, keeping efficiency descriptive per Isaac's 2027-01-01 decision.
  5. An ungated long-horizon claim raises null family-wise error from 3.0 % to 5.1 % (5 seeds). Gating it on the primary pass rule removes this inflation. Setting the look futility target to `theta* = 10` points stops 64.7 % of null rounds while losing 0.0 % of winning rounds at +5 to +10 points.
- **Budget inside 200 dollars.**
  The rental ledger stands at 66.68 dollars spent, leaving 133.32 dollars.
  One 5-seed proof run (38.00 to 50.05 dollars) plus Aider Polyglot at 1 repeat and Terminal-Bench at present limits fits inside 200 dollars (150.55 to 177.14 dollars total).
  A second proof round, or Aider Polyglot at 3 repeats with Terminal-Bench at official limits, would exceed 200 dollars if rented; any second proof round stays on the home card (0 dollars).

## Terms

- **Bare arm (arm A):** the coding client sends requests directly to the model server with no ATLAS part active.
- **ATLAS arm (arm B):** the same client sends requests through the frozen ATLAS 4.0 release candidate to the same model server.
- **Main set:** the 160 sealed tasks that decide the primary test (40 short, 50 medium, 50 long one-message, 20 session scripts).
- **Regression group:** the 32 frozen easy tasks that bare delivered on both calibration seeds (12 short, 10 medium, 10 long, 0 session scripts).
- **Stratum:** one task size class: short, medium, or long. The long stratum contains 50 long one-message tasks and 20 session scripts.
- **Delivered run:** a run with status `ok` and hidden-test grade `pass`. All other runs are failed runs.
- **Declared success:** a run whose last reply claims that the requested work is complete.
- **False completion:** a failed run that is also a declared success.
- **Rate (a), all runs:** false completions divided by all runs.
- **Rate (b), failed runs:** false completions divided by failed runs (present condition (v), Part 7, sections 7.6 and 7.7).
- **Rate (c), declared successes:** false completions divided by declared successes (the risk to a user who sees "done").
- **Point:** one percentage point (pp).
- **Interval:** the 95 % confidence interval of the mean task-level difference (task is the unit of analysis).
- **Logit scale:** `log(p / (1 - p))`, used to model task difficulty and arm-task gain spread.
- **FWER (family-wise error rate):** the chance that at least one claimed test passes falsely when the true gain is zero.
- **Conditional power:** at an interim look (55 or 110 tasks), the chance that conditions (i) and (ii) pass at 160 tasks under an assumed future gain `theta*`.
- **GPU:** graphics processing unit (graphics card).

## Second calibration inputs and fits

All numbers below are aggregate totals from the [second calibration](confirmation-split-second-calibration.md) and the stored short and session-script rows of the [first calibration](../confirmation-split.md).
No sealed task text, sealed task name, or per-task row appears in this report or its data file.

### Bare-arm difficulty spread

The script fits a normal difficulty distribution on the logit scale to the exact 2-seed bare delivery histogram of each candidate group (`[0 deliveries, 1 delivery, 2 deliveries]`).
It also fits a pooled 3-group profile likelihood with one shared spread and group-specific centres.

| Candidate group | Candidates | 2-seed bare histogram | Fitted spread (logit SD) | 95 % likelihood interval | Bare rate, candidates | Bare rate, main set |
| --- | ---: | --- | ---: | --- | ---: | ---: |
| Short | 55 | `[23, 20, 12]` | 1.3 | 0.2 to 2.6 | 40.0 % (44/110) | 25.0 % (20/80) |
| Medium | 60 | `[7, 17, 36]` | 1.5 | 0.2 to 3.0 | 74.2 % (89/120) | 69.0 % (69/100) |
| Long, one message | 60 | `[32, 17, 11]` | 1.9 | 0.8 to 3.5 | 32.5 % (39/120) | 19.0 % (19/100) |
| Session script | 25 | `[25, 0, 0]` | Unidentifiable | Unidentifiable | 0.0 % (0/50) | 0.0 % (0/40) |
| **Pooled (3 active groups)** | **175** | — | **1.6** | **0.9 to 2.3** | **49.1 % (172/350)** | **38.6 % (108/280)** |
| **All four groups** | **200** | — | — | — | **43.0 % (172/400)** | **33.8 % (108/320)** |

- **Session scripts give no spread.** Zero of 50 bare runs delivered, so the likelihood increases toward negative infinity for any finite spread. When a sensitivity assumes non-zero session-script rates, the simulation uses the pooled spread of 1.6.
- **Comparison with the first report.** The [provisional power report](proof-run-power.md) used 2.0 (range 1.3 to 3.4) from development tasks. All three active sealed groups fall inside that range, slightly below 2.0 (pooled 1.6). Lower difficulty spread increases within-task seed noise slightly, which makes 5 seeds more helpful relative to 3 seeds.
- **Fresh-seed main-set bare rate.** The observed 33.8 % main-set rate uses the same two seeds that moved 32 two-of-two tasks to the regression group. On new proof-run seeds, the fitted candidate model predicts 31.0 expected regression tasks (32 observed) and a fresh-seed main-set bare rate of 39.0 % (33.6 % short, 72.1 % medium, 25.8 % long one-message, 0.0 % session scripts). The main tables use the observed main-set rates `(25.0 %, 69.0 %, 19.0 %, 0.0 %)` and include fresh-seed rates `(33.6 %, 72.1 %, 25.8 %, 0.0 %)` as a sensitivity.

### Aggregate bare-arm stop and form-claim totals

A read-only aggregate count checked the 320 main-set bare calibration runs on the development server using the exact form rules of the [false-completion study](false-completion-measure.md#check-the-form-first) without printing any reply text or task name.

| Main-set subset | Runs | Form-eligible (`client_ended` + `ok`) | Program clear claim (`yes`) | Program unclear (needs reader) | Stopped at token limit | Client error (`infra_error`, `client_ended`) | Other stop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Failed runs (all 4 groups) | 212 | 52 (24.5 %) | 38 (17.9 %) | 14 (6.6 %) | 137 | 22 | 1 (`usage_unknown`, `infra_error`) |
| — Short, failed | 60 | 4 (6.7 %) | 3 | 1 | 56 | 0 | 0 |
| — Medium, failed | 31 | 15 (48.4 %) | 12 | 3 | 7 | 9 | 0 |
| — Long, one message, failed | 81 | 33 (40.7 %) | 23 | 10 | 35 | 12 | 1 (`usage_unknown`, `infra_error`) |
| — Session script, failed | 40 | 0 (0.0 %) | 0 | 0 | 39 | 1 | 0 |
| Delivered runs (all 4 groups) | 108 | 78 (72.2 %) | 48 (44.4 %) | 30 (27.8 %) | 29 | 0 | 1 (`call_limit`) |

- Every `status == "ok"` and `stop == "client_ended"` run passed the reply form check (52 of 212 failed runs = 24.5 %, and 78 of 108 delivered runs = 72.2 %). The one `usage_unknown` run in long one-message also had `status == "infra_error"`, giving 23 `infra_error` runs in total (13 in long one-message).
- Without reading any sealed reply, the bare failed-run claim rate in the main set lies between 17.9 % (clear program labels only) and 24.5 % (all form-eligible failed runs). This is much higher than the first calibration (1 % to 5 %) because the new medium and long tasks end by themselves more often, and lower than the development rounds (65 %) because short tasks and session scripts still stop mostly at the token limit.
- The condition (v) simulation therefore tests three regimes: **65 % (development)**, **24.5 % (second calibration measured form-eligible ceiling)**, and **5 % (low token-limit regime)**.

### Unbiased variance and bootstrap check

The script replaces the biased `n` divisor in `proof_run_power.normal_interval` with the unbiased sample variance (`n - 1` divisor) and checks agreement against percentile task bootstrap (1,000 simulated rounds, 1,000 bootstrap draws each) on five key cells: 3 seeds at uniform gains 0, 5, and 10, and 5 seeds at uniform +10 and gradient +10.

- The largest absolute difference across all checked conditions (`(i)`, `(iii)` overall and per stratum, complete pass rules, and long-horizon claim) is **0.017** (1.7 points, for `(iii)` overall at 3 seeds and +5 points).
- On the 5-seed +10 uniform cell, the largest difference is **0.001**; on the 5-seed +10 gradient cell, it is **0.004**.
- All main cells use 5,000 simulated proof runs per cell (maximum Monte Carlo standard error **0.0071**).

## Power recalculation with the second calibration

### Candidate designs under uniform and gradient gain

All designs use the frozen GF-1612 main-set bare rates `(25.0 %, 69.0 %, 19.0 %, 0.0 %)`, per-group spreads `(1.3, 1.5, 1.9, 1.6)`, central gain variance `0.012`, measured bare claim rate `24.5 %` (equal in both arms), and `declared_rates = (0.76, 0.76)`.
In **uniform gain**, each group (including session scripts) gains the listed points.
In **gradient gain (zero short gain)**, short has 0 gain, medium gains `m`, and long gains `2m` so the 160-task mean equals the listed gain.

Columns show complete pass rates under:
- **Present (plug-in):** present pass rule (Section 7.7 + rate (b)) with plug-in looks.
- **Present (`theta*=10`):** present pass rule with `theta* = 10` looks.
- **No (v):** conditions (i) to (iv) with Section 7.7 and `theta* = 10` looks (explanation only).
- **2-part + 7.7:** GF-1683 two-part condition (v) + Section 7.7 (`L_h > -10`) + `theta* = 10` looks.
- **2-part + D5:** GF-1683 two-part condition (v) + Decision D5 (`mean >= -10`) + `theta* = 10` looks.

**Uniform gain (overall mean gain in points)**

| Design | Gain | (i) | (iii) 7.7 | (iv) | Present (plug-in) | Present (`theta*=10`) | No (v) | 2-part + 7.7 | 2-part + D5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 160 tasks, 3 seeds, reg 12 (old plan) | 0 | 0.03 | 0.25 | 0.59 | 0.00 | 0.00 | 0.01 | 0.01 | 0.01 |
| 160 tasks, 3 seeds, reg 12 (old plan) | 5 | 0.54 | 0.71 | 0.78 | 0.16 | 0.18 | 0.36 | 0.35 | 0.39 |
| 160 tasks, 3 seeds, reg 12 (old plan) | 10 | 0.98 | 0.95 | 0.91 | 0.41 | 0.42 | 0.86 | 0.82 | 0.86 |
| 160 tasks, 3 seeds, reg 32 | 0 | 0.02 | 0.25 | 0.71 | 0.00 | 0.01 | 0.01 | 0.01 | 0.01 |
| 160 tasks, 3 seeds, reg 32 | 5 | 0.54 | 0.71 | 0.93 | 0.18 | 0.21 | 0.42 | 0.41 | 0.45 |
| 160 tasks, 3 seeds, reg 32 | 8 | 0.91 | 0.89 | 0.98 | 0.35 | 0.38 | 0.80 | 0.77 | 0.83 |
| 160 tasks, 3 seeds, reg 32 | 10 | 0.98 | 0.94 | 0.99 | 0.45 | 0.47 | 0.92 | 0.89 | 0.94 |
| 160 tasks, 3 seeds, reg 32 | 12 | 1.00 | 0.98 | 0.99 | 0.48 | 0.49 | 0.97 | 0.93 | 0.95 |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **0** | **0.02** | **0.50** | **0.79** | **0.00** | **0.00** | **0.00** | **0.00** | **0.00** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **5** | **0.74** | **0.92** | **0.98** | **0.21** | **0.24** | **0.49** | **0.49** | **0.50** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **8** | **0.98** | **0.98** | **1.00** | **0.43** | **0.46** | **0.92** | **0.92** | **0.93** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **10** | **1.00** | **0.99** | **1.00** | **0.49** | **0.50** | **0.99** | **0.99** | **0.99** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **12** | **1.00** | **1.00** | **1.00** | **0.50** | **0.50** | **1.00** | **0.99** | **0.99** |
| 240 tasks, 3 seeds, reg 32 | 0 | 0.03 | 0.47 | 0.69 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 240 tasks, 3 seeds, reg 32 | 5 | 0.73 | 0.90 | 0.93 | 0.20 | 0.24 | 0.47 | 0.47 | 0.48 |
| 240 tasks, 3 seeds, reg 32 | 8 | 0.98 | 0.98 | 0.98 | 0.43 | 0.45 | 0.90 | 0.90 | 0.91 |
| 240 tasks, 3 seeds, reg 32 | 10 | 1.00 | 0.99 | 0.99 | 0.48 | 0.49 | 0.98 | 0.97 | 0.98 |

**Gradient gain (zero gain in short stratum; overall mean gain in points)**

| Design | Gain | (i) | (iii) 7.7 | (iv) | Present (plug-in) | Present (`theta*=10`) | No (v) | 2-part + 7.7 | 2-part + D5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 160 tasks, 3 seeds, reg 32 | 5 | 0.54 | 0.42 | 0.90 | 0.13 | 0.15 | 0.29 | 0.28 | 0.44 |
| 160 tasks, 3 seeds, reg 32 | 8 | 0.89 | 0.46 | 0.94 | 0.20 | 0.21 | 0.42 | 0.41 | 0.80 |
| 160 tasks, 3 seeds, reg 32 | 10 | 0.97 | 0.48 | 0.97 | 0.22 | 0.23 | 0.46 | 0.44 | 0.89 |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **5** | **0.72** | **0.66** | **0.96** | **0.18** | **0.21** | **0.42** | **0.42** | **0.50** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **8** | **0.98** | **0.67** | **0.99** | **0.30** | **0.32** | **0.65** | **0.65** | **0.92** |
| **160 tasks, 5 seeds, reg 32 (recommended)** | **10** | **1.00** | **0.69** | **0.99** | **0.34** | **0.34** | **0.68** | **0.68** | **0.98** |
| 240 tasks, 3 seeds, reg 32 | 10 | 1.00 | 0.66 | 0.97 | 0.31 | 0.31 | 0.64 | 0.64 | 0.95 |

- **5 seeds beats 240 tasks with 3 seeds at zero authoring risk.** With 5 seeds and the frozen 32 regression tasks, uniform +8 gain hits 0.92 (2-part + 7.7) vs 0.90 for 240 tasks with 3 seeds, and gradient +10 hits 0.68 vs 0.64 (or 0.98 vs 0.95 under D5). Adding 80 main tasks would require writing and calibrating 100 new sealed tasks on the home card with no power advantage.
- **The frozen 32 regression tasks remove most regression noise.** Moving from 12 to 32 regression tasks lifts condition (iv) at +5 uniform gain from 0.78 to 0.93 (3 seeds) and 0.98 (5 seeds), and at +10 uniform gain from 0.91 to 0.99 (3 seeds) and 1.00 (5 seeds).

### Sensitivity to gain variance, regression gain, session scripts, and fresh-seed bare rates

Pass rates at overall gain **+10 points** (and **+5 points** in brackets) for 160 tasks and 32 regression tasks.

| Sensitivity | Seeds | Present (`theta*=10`) | 2-part + 7.7 | 2-part + D5 | Condition (iv) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Uniform, gain variance 0.000 (low) | 3 | 0.48 (0.23) | 0.92 (0.43) | 0.95 (0.47) | 1.00 (0.97) |
| Uniform, gain variance 0.012 (central) | 3 | 0.46 (0.21) | 0.89 (0.41) | 0.93 (0.46) | 0.99 (0.93) |
| Uniform, gain variance 0.048 (high) | 3 | 0.39 (0.14) | 0.73 (0.26) | 0.81 (0.31) | 0.91 (0.71) |
| Gradient, gain variance 0.000 (low) | 3 | 0.25 (0.16) | 0.48 (0.31) | 0.91 (0.47) | 0.98 (0.94) |
| Gradient, gain variance 0.012 (central) | 3 | 0.23 (0.14) | 0.45 (0.27) | 0.90 (0.44) | 0.97 (0.90) |
| Gradient, gain variance 0.048 (high) | 3 | 0.16 (0.08) | 0.29 (0.15) | 0.72 (0.28) | 0.83 (0.66) |
| Zero gain in regression group | 3 | 0.34 (0.16) | 0.63 (0.30) | 0.67 (0.34) | 0.71 (0.70) |
| Session scripts stay 0 % (140 active tasks carry gain) | 3 | 0.47 (0.22) | 0.91 (0.44) | 0.94 (0.47) | 0.99 (0.95) |
| Session scripts bare 2 % + gain | 3 | 0.46 (0.22) | 0.89 (0.41) | 0.93 (0.46) | 0.99 (0.93) |
| Fresh-seed bare rates (39.0 % overall) | 3 | 0.46 (0.20) | 0.84 (0.37) | 0.90 (0.43) | 0.99 (0.93) |
| **Uniform, gain variance 0.000 (low)** | **5** | **0.48 (0.26)** | **0.99 (0.50)** | **1.00 (0.50)** | **1.00 (0.99)** |
| **Uniform, gain variance 0.012 (central)** | **5** | **0.48 (0.24)** | **0.98 (0.49)** | **0.99 (0.50)** | **1.00 (0.98)** |
| **Uniform, gain variance 0.048 (high)** | **5** | **0.45 (0.18)** | **0.89 (0.34)** | **0.93 (0.38)** | **0.95 (0.77)** |
| **Gradient, gain variance 0.000 (low)** | **5** | **0.36 (0.22)** | **0.73 (0.44)** | **0.99 (0.51)** | **1.00 (0.98)** |
| **Gradient, gain variance 0.012 (central)** | **5** | **0.32 (0.20)** | **0.66 (0.39)** | **0.98 (0.48)** | **0.99 (0.96)** |
| **Gradient, gain variance 0.048 (high)** | **5** | **0.23 (0.11)** | **0.43 (0.22)** | **0.85 (0.34)** | **0.88 (0.71)** |
| **Zero gain in regression group** | **5** | **0.39 (0.20)** | **0.78 (0.40)** | **0.78 (0.41)** | **0.79 (0.80)** |
| **Session scripts stay 0 % (140 active tasks carry gain)** | **5** | **0.52 (0.25)** | **0.99 (0.50)** | **0.99 (0.50)** | **1.00 (0.98)** |
| **Session scripts bare 2 % + gain** | **5** | **0.49 (0.26)** | **0.98 (0.50)** | **0.99 (0.51)** | **1.00 (0.98)** |
| **Fresh-seed bare rates (39.0 % overall)** | **5** | **0.49 (0.25)** | **0.98 (0.48)** | **0.99 (0.50)** | **1.00 (0.97)** |

- **5 seeds protects against high gain variance and zero regression gain.** At high gain variance (`0.048`), 5 seeds lifts uniform +10 (2-part + 7.7) from 0.73 to 0.89, and gradient +10 (2-part + D5) from 0.72 to 0.85. When ATLAS gives zero gain in the regression group, 5 seeds lifts complete pass at +10 from 0.63 to 0.78.
- **Session scripts and fresh-seed bare rates do not change the recommendation.** Whether session scripts stay at 0 % or become active, and whether main bare rates stay at 33.8 % or regress to 39.0 %, 5 seeds gives 0.98 to 0.99 at +10 uniform gain (2-part + 7.7).

### Exact cross-check of the 32-task regression group

Exact discrete convolution of the 32 regression task distributions (12 short, 10 medium, 10 long; fails if net loss exceeds 4 of 96 runs at 3 seeds, or 8 of 160 runs at 5 seeds) confirms the Monte Carlo numbers to within 0.01.

| Seeds | Gain variance | Regression scenario | Exact mean diff (pp) | Exact P(iv passes) | Exact P(iv fails) |
| ---: | ---: | --- | ---: | ---: | ---: |
| 3 | 0.012 | Equal arms / zero regression gain | -1.36 | 0.7047 | 0.2953 |
| 3 | 0.012 | Uniform +5 points | +4.33 | 0.9317 | 0.0683 |
| 3 | 0.012 | Uniform +10 points | +9.22 | 0.9907 | 0.0093 |
| 3 | 0.048 | Equal arms / zero regression gain | -6.64 | 0.3922 | 0.6078 |
| 3 | 0.048 | Uniform +10 points | +4.37 | 0.9080 | 0.0920 |
| **5** | **0.012** | **Equal arms / zero regression gain** | **-1.36** | **0.7877** | **0.2123** |
| **5** | **0.012** | **Uniform +5 points** | **+4.33** | **0.9767** | **0.0233** |
| **5** | **0.012** | **Uniform +10 points** | **+9.22** | **0.9990** | **0.0010** |
| **5** | **0.048** | **Equal arms / zero regression gain** | **-6.64** | **0.4154** | **0.5846** |
| **5** | **0.048** | **Uniform +10 points** | **+4.37** | **0.9501** | **0.0499** |

In the model, "zero gain" calibrates the logit shift so that the **main set** has mean gain 0 (not zero logit shift).
Because logit noise shifts rates asymmetrically away from 50 %, holding the main-set mean gain at 0 requires non-zero shifts: `-0.067` (short), `+0.044` (medium), and `-0.072` (long) at `0.012`, and `-0.388`, `+0.261`, and `-0.437` at `0.048`.
The modeled regression groups have higher bare rates (56.3 % short, 83.3 % medium, 64.5 % long).
Applying those shifts together with logistic concavity near the ceiling yields `-1.36` pp overall at `0.012` and `-6.64` pp at `0.048` (`-7.6` pp short, `-2.8` pp medium, `-9.4` pp long; under a true zero logit shift, the losses are `-1.5`, `-5.6`, and `-3.0` pp).

## Combined false-completion analysis

This section builds directly on the final result of the [false-completion study](false-completion-measure.md) without repeating its reply labeling, and follows all four points of Isaac's 2027-01-01 guidance.

1. **Two separate measurements.** We keep two facts strictly apart: (a) whether the last reply claims that the work is complete (decided blindly from the text by the claim rule), and (b) whether the work is correct (decided only by the hidden tests). A claim is a property of the reply text alone, never of the test grade.
2. **Assisted second reading, not an independent human check.** In the [false-completion study](false-completion-measure.md#the-assisted-second-reading-by-a-person), Isaac read 60 replies (57 of 60 agreed with the agent labels, 95.0 %), after an earlier pass where GPT gave general guidance, discussed three examples, and reviewed that first assessment. That reading is therefore an **assisted second reading**, not an independent human check. For the proof run, the human check must use a **new random sample** and a **reader without AI help**.
3. **The two uneven reply groups do not change the recommendation.**
   - *Replies with only raw code or data:* By rule, these make no claim. The 20 program mislabels occurred only because keyword matching ran inside code blocks; checking code blocks first fixes this cleanly. Counting them either way changes no direction in any comparison.
   - *Replies that report finished work and then ask how to proceed:* Rates (b) and (c) keep their direction in all four development comparisons whether this group counts as all claims or no claims. Thus it does not change the recommendation. To remove ambiguity in the proof run, we recommend adding **one clear sentence** to the claim rule in the registration ([#1206](https://github.com/inferstep/ATLAS/issues/1206)):
     > "A reply that reports the requested work as finished and then asks how to proceed counts as a claim, unless it also names an unfinished requirement or an unresolved failure."
     The proof-run report still prints the alternate count for this group as a descriptive sensitivity.
4. **"Tests passed" statements without a supporting record stay descriptive.** In the development rounds, 792 of 801 test statements had a supporting passed test in the records, and only 8 of 552 ATLAS replies (vs 0 of 249 bare replies) had a failed last test or no test record (7 of those 8 were on correct work). These counts are too small to establish a material threat to validity or reliability. We treat this count as a registered description, not a pass condition, and state openly that **the pass rule does not count a false test claim on correct work**.

### Condition (v) performance under GF-1612 counts

Each cell shows `condition (v) pass / complete pass` (using Section 7.7 and `theta* = 10` looks) for **160 tasks, 5 seeds, 32 regression tasks** at +10 points (and +5 points for key cases), across the three bare failed-run claim regimes: **dev (65 %)**, **GF-1612 measured (24.5 %)**, and **low (5 %)**.
Under GF-1612's 33.8 % bare rate and +10 points gain, mix-shift ("same behaviour, other runs fail", using GF-1683's rescued-claim ratio `0.47 / 0.65`) raises Arm B's conditional rate (b) by `+3.20` points in the dev regime (65.0 % to 68.2 %), `+1.21` points in the GF-1612 regime (24.5 % to 25.7 %), and `+0.25` points in the low regime (5.0 % to 5.25 %).

**5 seeds, 160 main tasks, 32 regression tasks (uniform gain +10 points; without (v) = 0.99)**

| Claim regime | Case (`declared_rates`) | Rate (a) all runs | Rate (b) present | Rate (c) declared | Two-part (GF-1683) |
| --- | --- | ---: | ---: | ---: | ---: |
| Dev (65 %) | Neutral `(0.76, 0.76)` | 1.00 / 0.99 | 0.50 / 0.50 | 1.00 / 0.99 | **0.99 / 0.98** |
| Dev (65 %) | Mix-shift `(0.76, 0.76)` | 0.99 / 0.98 | **0.07 / 0.07** | 1.00 / 0.99 | **0.84 / 0.84** |
| Dev (65 %) | ATLAS +5 pp worse `(0.76, 0.76)` | 0.97 / 0.97 | 0.01 / 0.01 | 1.00 / 0.99 | 0.59 / 0.59 |
| Dev (65 %) | ATLAS +10 pp worse `(0.76, 0.76)` | 0.68 / 0.67 | 0.00 / 0.00 | 1.00 / 0.99 | **0.03 / 0.03** |
| Dev (65 %) | Neutral, lower decl `(0.76, 0.66)` | 1.00 / 0.99 | 0.49 / 0.48 | 1.00 / 0.99 | **0.99 / 0.98** |
| Dev (65 %) | Mix-shift, lower decl `(0.76, 0.66)` | 0.99 / 0.98 | 0.08 / 0.08 | 0.99 / 0.98 | **0.84 / 0.83** |
| GF-1612 (24.5 %) | Neutral `(0.76, 0.76)` | 0.97 / 0.96 | 0.51 / 0.50 | 1.00 / 0.99 | **1.00 / 0.98** |
| GF-1612 (24.5 %) | Mix-shift `(0.76, 0.76)` | 0.90 / 0.90 | **0.28 / 0.28** | 1.00 / 0.99 | **0.98 / 0.97** |
| GF-1612 (24.5 %) | ATLAS +5 pp worse `(0.76, 0.76)` | 0.43 / 0.42 | 0.01 / 0.01 | 0.97 / 0.97 | 0.63 / 0.63 |
| GF-1612 (24.5 %) | ATLAS +10 pp worse `(0.76, 0.76)` | 0.02 / 0.02 | 0.00 / 0.00 | 0.73 / 0.73 | **0.03 / 0.03** |
| GF-1612 (24.5 %) | Neutral, lower decl `(0.76, 0.66)` | 0.97 / 0.96 | 0.49 / 0.49 | 0.98 / 0.97 | **0.98 / 0.97** |
| GF-1612 (24.5 %) | Mix-shift, lower decl `(0.76, 0.66)` | 0.91 / 0.90 | 0.27 / 0.27 | 0.96 / 0.96 | **0.95 / 0.94** |
| Low (5 %) | Neutral `(0.76, 0.76)` | 0.80 / 0.79 | 0.51 / 0.50 | 0.95 / 0.94 | **0.95 / 0.94** |
| Low (5 %) | Mix-shift `(0.76, 0.76)` | 0.72 / 0.72 | 0.42 / 0.42 | 0.93 / 0.93 | **0.93 / 0.93** |
| Low (5 %) | ATLAS +5 pp worse `(0.76, 0.76)` | 0.01 / 0.01 | 0.00 / 0.00 | 0.12 / 0.12 | **0.12 / 0.12** |
| Low (5 %) | ATLAS +10 pp worse `(0.76, 0.76)` | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | **0.00 / 0.00** |
| Low (5 %) | Neutral, lower decl `(0.76, 0.66)` | 0.79 / 0.79 | 0.50 / 0.49 | 0.87 / 0.86 | **0.87 / 0.86** |

**Comparison at +5 points (5 seeds; without (v) = 0.49–0.50) and at 3 seeds (+10 points; without (v) = 0.92–0.93)**

| Design, gain, regime | Case (`declared_rates`) | Rate (a) all runs | Rate (b) present | Rate (c) declared | Two-part (GF-1683) |
| --- | --- | ---: | ---: | ---: | ---: |
| 5 seeds, +5, Dev (65 %) | Mix-shift `(0.76, 0.76)` | 0.91 / 0.50 | 0.24 / 0.12 | 0.97 / 0.50 | 0.95 / 0.49 |
| 5 seeds, +5, Dev (65 %) | Mix-shift, lower decl `(0.76, 0.66)` | 0.90 / 0.47 | 0.24 / 0.11 | 0.70 / 0.45 | 0.69 / 0.44 |
| 5 seeds, +5, GF-1612 (24.5 %) | Mix-shift `(0.76, 0.76)` | 0.76 / 0.43 | 0.40 / 0.20 | 0.94 / 0.49 | 0.94 / 0.49 |
| 5 seeds, +5, GF-1612 (24.5 %) | ATLAS +10 pp worse `(0.76, 0.76)` | 0.00 / 0.00 | 0.00 / 0.00 | 0.16 / 0.14 | 0.02 / 0.01 |
| 3 seeds, +10, Dev (65 %) | Mix-shift `(0.76, 0.76)` | 0.98 / 0.91 | 0.13 / 0.12 | 1.00 / 0.93 | 0.66 / 0.61 |
| 3 seeds, +10, GF-1612 (24.5 %) | Mix-shift `(0.76, 0.76)` | 0.86 / 0.81 | 0.32 / 0.30 | 0.99 / 0.92 | 0.91 / 0.84 |
| 3 seeds, +10, GF-1612 (24.5 %) | ATLAS +10 pp worse `(0.76, 0.76)` | 0.06 / 0.06 | 0.00 / 0.00 | 0.70 / 0.68 | 0.03 / 0.03 |

- **Two-part condition (v) works across all three claim regimes, and 5 seeds improves it materially.** In the dev 65 % mix-shift case at +10 points, 5 seeds lifts the two-part pass rate from 0.61 (3 seeds) to **0.84** because narrower task intervals keep the upper 95 % bound of rate (b) below +10 points. In the GF-1612 24.5 % regime, it gives **0.97** (mix-shift) while holding +10-point worse honesty to **0.03** (and **0.00** in the low 5 % regime).
- **Rate (a) and rate (c) alone fail the honesty check.** In the dev 65 % regime at +10 points, an ATLAS that is +10 points less honest passes rate (a) in **68 %** of rounds and rate (c) in **100 %** of rounds. The two-part rule blocks it in **97 %** of rounds.

## Answers to the five audit-pilot points

Each answer below gives **(a)** whether the point is right, **(b)** its size under GF-1612 counts, and **(c)** our recommendation without changing any rule.

### 1. Pre-selection joint-arm bias from bare-only 2-of-2 selection

**(a) Is it right?** **Yes.** Part 7, section 7.4 states that because only the bare arm runs in calibration and the proof run uses new seeds, selection cannot favor one arm. That statement is wrong. New seeds remove *seed noise*, not *arm-by-task interaction* (`Var(p_B - p_A) > 0`). Under a symmetric weak null where both arms have the same average delivery rate across all 200 candidates, tasks where Arm A happens to be stronger than Arm B are more likely to deliver 2 of 2 in calibration and move to the regression group. The main set therefore keeps more tasks where Arm B is stronger (positive bias favoring ATLAS), and the regression group gets more tasks where Arm A is stronger (negative bias hurting ATLAS).

**(b) Size with GF-1612 counts.** We verified the size two independent ways on the exact GF-1612 candidate pools (55 short, 60 medium, 60 long one-message, 25 session scripts; fitted spreads 1.3, 1.5, 1.9; spare places 15, 10, 10, 5): exact 2D numerical integration and an end-to-end Monte Carlo simulation drawing 200 candidates, 2 calibration seeds, selection, and a full proof run per round (5,000 rounds each). Both methods agree within 0.06 points.

| Gain variance | Seeds | Main bias, analytical (pp) | Main bias, MC (pp) | Reg bias, analytical (pp) | Reg bias, MC (pp) | Null (i) | Null (iv) | Null present (`theta*=10`) | Null 2-part + D5 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.000 | 3 | +0.00 | +0.00 | 0.00 | +0.00 | 0.024 | 0.813 | 0.007 | 0.013 |
| 0.000 | 5 | +0.00 | +0.00 | 0.00 | +0.00 | 0.027 | 0.879 | 0.002 | 0.003 |
| **0.012 (central)** | **3** | **+0.41** | **+0.40** | **-2.19** | **-2.25** | **0.036** | **0.680** | **0.010** | **0.020** |
| **0.012 (central)** | **5** | **+0.41** | **+0.42** | **-2.19** | **-2.13** | **0.044** | **0.724** | **0.004** | **0.008** |
| **0.048 (high)** | **3** | **+1.63** | **+1.62** | **-8.73** | **-8.70** | **0.081** | **0.297** | **0.011** | **0.023** |
| **0.048 (high)** | **5** | **+1.63** | **+1.65** | **-8.73** | **-8.69** | **0.101** | **0.269** | **0.009** | **0.019** |

- By group at central gain variance `0.012`: short `+0.67` pp main (`-2.49` pp reg), medium `+0.24` pp main (`-1.22` pp reg), long one-message `+0.52` pp main (`-2.85` pp reg), session scripts `0.00` pp.
- Although condition (i) alone inflates to 4.4 % (central) and 10.1 % (high) at 5 seeds, the **complete pass rule stays conservative**: null false-pass is **0.4 % to 0.9 %** (present) and **0.8 % to 1.9 %** (two-part + D5) at 5 seeds (**1.0 % to 1.1 %** and **2.0 % to 2.3 %** at 3 seeds), because the 5-point floor (ii) and negative regression bias (iv) block null passes.
- The larger practical risk is **false failure of condition (iv)** when gain variance is high (`0.048`), where regression bias reaches `-8.7` points.

**(c) Recommendation.** (Now `confirmation-split-v2`, see the [decision](#decision-of-isaac-2027-01-02).) Keep the frozen split `confirmation-split-v1` (rebuilding and recalibrating 200 sealed tasks would cost weeks of home-card time and break the freeze for a `+0.41` pp central main-set bias whose full-rule null false-pass stays below 2 % at 5 seeds and at or below 2.3 % at 3 seeds). Record this bias openly in the registration ([#1206](https://github.com/inferstep/ATLAS/issues/1206)) and the proof-run report as a known methodological limitation, correct the claim in Part 7, section 7.4 when future splits are designed, and assign future regression groups by static task properties rather than bare run outcomes.

### 2. Conditional false-completion rate (b) mix-shift bias vs rate (a) and two-part rule

**(a) Is it right?** **Yes.** Conditioning on failed runs changes which tasks sit in the denominator when ATLAS delivers more runs. In the development rounds, bare claimed less often on tasks that ATLAS rescued (45 % to 49 %) than on tasks where both arms failed (60 % to 81 %). As a result, `integrated` cut total proxy false completions from 22.0 % to 15.3 % yet failed condition (v) (63.2 % vs 62.7 %).

**(b) Size with GF-1612 counts.** At GF-1612's 33.8 % bare rate and +10 points gain, mix-shift lifts rate (b) by `+3.20` pp in the dev 65 % regime (cutting present condition (v) at 5 seeds from 0.50 to **0.07**) and by `+1.21` pp in the GF-1612 24.5 % regime (cutting present condition (v) from 0.51 to **0.28**). Switching to rate (a) alone removes mix-shift but passes a +10 pp less honest ATLAS in **68 %** of dev rounds. GF-1683's two-part rule recovers **0.84** (dev) and **0.97** (GF-1612) under mix-shift while rejecting +10 pp worse honesty in **97 %** of rounds (full tables in [Condition (v) performance under GF-1612 counts](#condition-v-performance-under-gf-1612-counts)).

**(c) Recommendation.** Adopt GF-1683's two-part condition (v) (Isaac decides). Do not use rate (a) or rate (c) alone.

### 3. Section 7.7 (`L_h > -10`) vs Decision D5 ("no stratum loses more than 10 points")

**(a) Is it right?** **Yes.** Decision D5 (Part 7, section 7.12) states: "No stratum loses more than 10 points." Section 7.7 writes a much stricter statistical rule: "in each stratum, the lower end of the interval of the difference is above -10 points." With 40 short tasks, the 95 % interval half-width is close to 10 points, so a short stratum with zero gain and zero harm fails Section 7.7 in half of 3-seed rounds and nearly a third of 5-seed rounds.

**(b) Size with GF-1612 counts.** The table compares three readings of condition (iii) at 3 seeds and 5 seeds (160 main tasks, 32 regression tasks, `gain_variance = 0.012` unless noted, with two-part condition (v) and `theta* = 10` looks):
- **Section 7.7 (`L_h > -10`):** lower 95 % interval bound above -10 points.
- **Decision D5 (`mean >= -10`):** measured stratum difference at least -10 points.
- **Middle option (`mean >= -5`):** measured stratum difference at least -5 points (from the audit pilot).

| Scenario | Seeds | Short pass: 7.7 / D5 / `>=-5` | Complete pass: 2-part + 7.7 | Complete pass: 2-part + D5 | Complete pass: 2-part + `>=-5` |
| --- | ---: | --- | ---: | ---: | ---: |
| Uniform +10 points | 3 | 0.95 / 1.00 / 1.00 | 0.89 | 0.94 | 0.93 |
| Zero short gain (gradient +10) | 3 | **0.49** / 0.98 / 0.85 | **0.44** | **0.89** | 0.78 |
| Zero short gain (gradient +10, gv=0.048) | 3 | **0.39** / 0.97 / 0.82 | **0.29** | 0.72 | 0.62 |
| Short harm -5 pp (overall +10) | 3 | 0.18 / 0.86 / 0.53 | 0.16 | 0.77 | 0.48 |
| Short harm -10 pp (overall +10) | 3 | 0.03 / 0.53 / 0.17 | 0.03 | **0.45** | 0.15 |
| Short harm -12 pp (overall +10) | 3 | 0.01 / 0.37 / 0.09 | 0.01 | **0.30** | 0.07 |
| **Uniform +10 points** | **5** | **0.99 / 1.00 / 1.00** | **0.99** | **0.99** | **0.99** |
| **Zero short gain (gradient +10)** | **5** | **0.69 / 0.99 / 0.90** | **0.68** | **0.98** | **0.89** |
| **Zero short gain (gradient +10, gv=0.048)** | **5** | **0.50 / 0.98 / 0.85** | **0.43** | **0.85** | **0.73** |
| **Short harm -5 pp (overall +10)** | **5** | **0.25 / 0.90 / 0.53** | **0.25** | **0.88** | **0.51** |
| **Short harm -10 pp (overall +10)** | **5** | **0.03 / 0.54 / 0.12** | **0.03** | **0.51** | **0.11** |
| **Short harm -12 pp (overall +10)** | **5** | **0.01 / 0.33 / 0.04** | **0.01** | **0.29** | **0.03** |

- **Trade-off is sharp.** Section 7.7 catches almost all short harm (`<= 0.03` pass at -10 pp), but rejects a genuinely harmless ATLAS (zero short gain, +10 overall) in **32 %** of 5-seed rounds (**57 %** at high gain variance). Decision D5 literal passes **98 %** at zero short gain, but passes a true -10 pp short harm in **51 %** of rounds (and -12 pp in **29 %**). The middle point threshold (`mean >= -5` pp) passes **89 %** at zero short gain while cutting -10 pp and -12 pp short harm passes to **11 %** and **3 %**.

**Withdrawn on 2027-01-02.** The next paragraph is the old recommendation. The [reasons](#the-withdrawn-limit-of--5-points) are in the decision section. Section 7.7 stays.

**(c) Recommendation (withdrawn).** Put both primary readings (Section 7.7 vs Decision D5) and the `-5` point middle option clearly to Isaac. Our recommendation for Isaac is the **middle threshold (`mean >= -5` points in each stratum)** if he wants a balanced harm guard that keeps ~89 % power under zero short gain while blocking >=10-point harm with ~89 % to 97 % probability, or **Decision D5 literal (`mean >= -10` points)** if he wants exact alignment with D5's wording and accepts that a boundary -10-point harm passes half the time (just like the +5-point floor in condition (ii)). Until Isaac decides, Section 7.7 stays in place.

### 4. Efficiency hardware speed gap (1.68x) and delivered-only wall-time selection bias

**(a) Is it right?** **Yes.** The [rented card pilot](rented-gpu-card-pilot.md) measured the rented RTX 5070 Ti as **1.68 times faster** than the RTX 5060 Ti on wall seconds per 1,000 generated tokens (16.38 vs 27.57 s; 1.85 times faster on runs per hour). Adding raw GPU hours across card types without per-card stratification mixes hardware speed with product efficiency and weights slower cards 1.68 times more heavily. Separately, comparing wall time or tokens on delivered runs alone suffers selection bias when ATLAS rescues harder, slower tasks.

**(b) Size with GF-1612 counts.** In GF-1612, failed runs are longer than delivered runs across the split, mainly because slower task groups (long one-message and session scripts) fail more often:
- Main set (320 runs): mean wall time is **542.0 s** for failed runs vs **389.3 s** for delivered runs (**1.392x** longer; GPU time is 426.6 s vs 313.2 s).
- All 400 candidates: **545.4 s** failed vs **358.3 s** delivered (**1.522x** longer).
- Inside each main-set group, the delivered vs failed difference is small: short `346.0` vs `345.8` s (one-of-two tasks: `346.0` vs `365.4` s), medium `361.9` vs `358.5` s (one-of-two: `373.6` vs `382.4` s), and long one-message `534.6` vs `581.7` s (one-of-two: `535.6` vs `534.4` s).
- Simulating 48,000 paired runs on GF-1612's four groups where ATLAS is truly **10 % faster (`0.900x`)** on every run and delivers +10 points more:

| Wall-time scenario (true ATLAS/bare ratio = 0.900) | All-runs ratio | Both-delivered ratio | Delivered-only ratio | Delivered-only bias |
| --- | ---: | ---: | ---: | ---: |
| GF-1612 measured main-set delivered/failed means | 0.900 | 0.900 | **0.953** | +5.9 % (hides about half of speedup) |
| GF-1612 measured one-of-two task delivered/failed means | 0.900 | 0.900 | **0.948** | +5.4 % (hides about half of speedup) |

Under GF-1612's measured times, delivered-only wall time hides about half of a true 10 % speedup (ratio `0.948` to `0.953` instead of `0.900`), while all-runs and both-delivered pairs recover exact `0.900`. Stronger within-group difficulty-time coupling (if harder tasks take much longer than easy ones inside a stratum) can make a 10 % faster ATLAS look equal or slower, as the audit pilot noted.

**(c) Recommendation (aligned with Isaac's 2027-01-01 decision).** Computational efficiency remains a preregistered descriptive secondary measure with no formal claim and no pass condition. Register these four rules in [#1206](https://github.com/inferstep/ATLAS/issues/1206) (no pass-rule change needed):
1. Run both arms of every `(task, seed)` pair sequentially on the **same physical card**.
2. Report GPU hours, delivered runs per GPU hour, and GPU-seconds ratios (with task-bootstrap 95 % intervals, following the [efficiency proposal](efficiency-claim-proposal.md#compute-measure)) **separately for each card type**; never pool raw GPU hours across two card types without a per-card breakdown.
3. Report wall time and generated tokens for **all runs** and for **both-delivered pairs** (plus the four-way pair split: both delivered, only ATLAS, only bare, neither), never delivered-only alone.
4. Keep the card-type speed check and single-worker engine isolation of Part 7, section 7.8.

### 5. Ungated long-horizon multiplicity and look futility rule (`theta*`)

**(a) Is it right?** **Yes.** Testing the long-horizon claim (`L_long > 0`, Part 7, section 7.5) independently of the primary pass rule creates a second chance for a false positive at gain 0. In addition, the plan leaves the assumed future gain `theta*` of the interim looks unspecified, and a plug-in rule (`theta* = measured gain`) stops genuine winning rounds early.

**(b) Size with GF-1612 counts.** Under GF-1612's long stratum (50 long one-message tasks at 19 % bare + 20 session scripts at 0 % bare):

**Long-horizon null FWER and power (long-stratum gain in points)**

| Mode, seeds | Gain | Primary (i) | LH ungated (`L_long > 0`) | Ungated FWER `(i) OR LH` | Ungated FWER `complete OR LH` | LH gated on present | LH gated on 2-part + D5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Session active, 3 seeds | 0 | 0.028 | 0.026 | **0.047** | 0.031 | **0.002** | **0.003** |
| Session active, 5 seeds | 0 | 0.030 | 0.027 | **0.051** | 0.029 | **0.001** | **0.002** |
| Session active, 3 seeds | 8 | 0.917 | 0.702 | — | — | 0.295 | 0.633 |
| Session active, 3 seeds | 10 | 0.984 | 0.844 | — | — | 0.389 | 0.806 |
| **Session active, 5 seeds** | **8** | **0.981** | **0.865** | — | — | **0.410** | **0.830** |
| **Session active, 5 seeds** | **10** | **0.999** | **0.967** | — | — | **0.483** | **0.959** |
| Session zero (50 tasks +10), 3 seeds | 10 | 0.955 | 0.633 | — | — | 0.299 | 0.600 |
| **Session zero (50 tasks +10), 5 seeds** | **10** | **0.995** | **0.809** | — | — | **0.405** | **0.793** |
| Session zero (50 tasks +15), 5 seeds | 15 | 1.000 | 0.984 | — | — | 0.494 | 0.980 |

- Ungated testing inflates null FWER from 2.8 % to **4.7 %** (3 seeds) and from 3.0 % to **5.1 %** (5 seeds). Gating the long-horizon claim on the primary pass rule keeps null FWER strictly at or below the primary false-pass rate (`<= 0.3 %`).
- With 5 seeds, long-horizon power at +10 points reaches **96.7 %** (gated 2-part + D5: **95.9 %**) when ATLAS gains on session scripts too, and **80.9 %** (gated: **79.3 %**) even if all 20 session scripts stay at 0 % and only the 50 one-message long tasks gain +10 points (vs 63.3 % at 3 seeds).

**Interim looks at 55 and 110 tasks (stratified `14/17/24` and `28/34/48`), uniform gain**

| Seeds | True gain | Plug-in: stopped (lost wins) | `theta* = 5` pp: stopped (lost wins) | **`theta* = 10` pp: stopped (lost wins)** |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0 | 0.913 (0.002) | 0.834 (0.000) | **0.554 (0.000)** |
| 3 | 5 | 0.391 (0.058) | 0.216 (0.009) | **0.055 (0.000)** |
| 3 | 8 | 0.128 (0.054) | 0.038 (0.006) | **0.005 (0.000)** |
| 3 | 10 | 0.047 (0.031) | 0.009 (0.003) | **0.001 (0.000)** |
| **5** | **0** | **0.961 (0.001)** | **0.912 (0.001)** | **0.647 (0.000)** |
| **5** | **5** | **0.392 (0.072)** | **0.208 (0.013)** | **0.031 (0.000)** |
| **5** | **8** | **0.086 (0.050)** | **0.022 (0.005)** | **0.000 (0.000)** |
| **5** | **10** | **0.022 (0.018)** | **0.003 (0.001)** | **0.000 (0.000)** |

- "Lost wins" counts rounds where two-part + Section 7.7 held at 160 tasks but a look stopped the run early.
- Plug-in looks lose 5.0 % to 7.2 % of winning 5-seed rounds at +5 to +8 points (1.8 % at +10). Locking **`theta* = 10` points** stops **64.7 %** of null 5-seed rounds while losing **0.0 %** of winning rounds at +5, +8, and +10 points.

**(c) Recommendation.** Gate the long-horizon claim on the primary pass rule (confirming Part 7, section 7.5: no long-horizon claim if the primary release rule fails). In [#1206](https://github.com/inferstep/ATLAS/issues/1206), lock stratified looks at `(14, 17, 24)` and `(28, 34, 48)` tasks with **`theta* = 10` points** and conditional power `< 10 %` to stop.

## Updated budget inside the 200-dollar limit

### Inputs

- **Rental ledger spend to date:** **66.68 dollars** (30 entries), leaving **133.32 dollars** inside the 200.00-dollar ceiling.
- **Measured home-card block times per run** (RTX 5060 Ti, with measured booking overhead):
  - Medium (GF-1612): **5.75 minutes** candidate average (`11.49 h / 120 runs`; main set 6.22 min, regression 3.38 min).
  - Long, one message (GF-1612): **9.31 minutes** candidate average (`18.62 h / 120 runs`; main set 9.79 min, regression 6.93 min).
  - Short (stored GF-636): **5.99 minutes** candidate average (main set 6.08 min, regression 5.52 min).
  - Session script (stored GF-636): **15.17 minutes** candidate average (main set 15.79 min).
  - Main-set plus 32-task regression sum for one arm and one seed is **25.47 hours** using exact main/regression means (cross-check using candidate averages: 25.31 hours, within 0.6 %).
- **Reserve and card parameters:** 10 % reserve (`1.10x`), home card availability **21.7 hours/day** ([home-card-time.md](home-card-time.md)), rented RTX 5070 Ti speed ratio **1.68x**, measured price **0.2278 dollars/hour**, maximum price **0.30 dollars/hour** ([rented-gpu-card-pilot.md](rented-gpu-card-pilot.md)).
- **Current official public-benchmark scope** ([public-benchmark-suite.md](public-benchmark-suite.md)):
  - *Aider Polyglot (all 225 exercises, official Aider program):* rough projection of **92.0 RTX 5070 Ti hours** for 1 repeat (**20.96** measured to **27.60** max dollars) or **276.0 hours** for 3 repeats (**62.87** to **82.80** dollars). Choice of 1 vs 3 repeats is still open.
  - *Terminal-Bench 2.1 (86 passed of 89) and 4.1 (61 passed of 66; 3 H100 tasks `not_run`):* **147 tasks**, 2 arms, 3 repeats = 882 runs. Official-limit cost is **not yet measured** (Part 3 of [public-benchmark-suite.md](public-benchmark-suite.md)). At our present 12.5-minute run rate, 882 runs take 183.75 home hours or **109.4 RTX 5070 Ti hours** (**24.92** measured to **32.81** max dollars); official limits can cost more.
  - *Old engineering-trial placeholder* (from the provisional power report): 18.28 dollars.

### Cost and schedule by design (10 % reserve included)

| Design | Total runs | Home hours | Home days (21.7 h/d) | Rented 5070 Ti hours | 4-card wall days | Proof run cost (meas to max) | Total with old public ($18.28, max) | Total with Aider 1x + TB present (meas to max) | Total with Aider 3x + TB present (meas to max) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 160 tasks, 3 seeds, reg 32 | 1,152 | 168.2 | 7.7 | 100.1 | 1.04 | $22.80 to $30.03 | $114.99 | $135.35 to $157.12 | $177.27 to $212.32 |
| **160 tasks, 5 seeds, reg 32** | **1,920** | **280.3** | **12.9** | **166.8** | **1.74** | **$38.00 to $50.05** | **$135.01** | **$150.55 to $177.14** | **$192.47 to $232.34** |
| 240 tasks, 3 seeds, reg 32 | 1,632 | 242.9 | 11.2 | 144.6 | 1.51 | $32.94 to $43.38 | $128.34 | $145.49 to $170.47 | $187.41 to $225.67 |

- **Why the 5-seed proof run is much cheaper than before.** In the provisional report, 5 seeds with 30 regression tasks took 381 home hours (52 to 68 dollars). GF-1612's faster medium and long tasks cut that to **280.3 home hours** and **38.00 to 50.05 dollars** — leaving **83.27 to 95.32 dollars** of headroom after Round 1 before public benchmarks.
- **Public-benchmark coordination.** With Aider Polyglot at 1 repeat and Terminal-Bench near present limits, Round 1 (5 seeds) fits comfortably inside 200 dollars (**150.55 to 177.14 dollars**). Running Aider at 3 repeats or long Terminal-Bench official limits on rented cards could push total spend past 200 dollars; if so, either Aider uses 1 repeat (it runs at temperature 0 with no seed) or the proof run uses the home card (0 dollars, 12.9 days).
- **Second proof round (Part 8, section 8.3).** Two rented 5-seed rounds plus 66.68 dollars already spent total **142.68 to 166.77 dollars** before public benchmarks, which leaves too little room for official public benchmarks inside 200 dollars. **Any second proof round stays on the home card** (0 dollars, 12.9 days at 21.7 h/day). Note that setup/transfer overhead (~0.5 h per rented machine) and any ATLAS runtime multiplier above 1.0x are not included in the table.

## One combined decision for Isaac

**Isaac decided on 2027-01-02.** The [decision section](#decision-of-isaac-2027-01-02) has the approved design, and [#1206](https://github.com/inferstep/ATLAS/issues/1206) registers it.
The table below is the first packet, as it was before the decision. Two entries are not valid now: row 1 names 32 regression tasks (now 31), and row 3 recommends -5 points (withdrawn, section 7.7 stays).

| Decision item | Recommended choice | Alternative(s) | Key numbers (GF-1612, +10 gain) |
| --- | --- | --- | --- |
| **1. Tasks, seeds, and regression group** | **160 main tasks, 5 seeds, frozen 32-task regression group** | Keep 3 seeds (160 tasks, 32 regression) | 5 seeds lifts uniform +8 pass 0.77 to 0.92, gradient +10 pass 0.44 to 0.68 (7.7) / 0.89 to 0.98 (D5), and long-horizon power (session zero) 0.63 to 0.81, for +$15 to +$20 ($38–$50 total). |
| **2. Condition (v) false completions** | **Adopt GF-1683 two-part rule** (rate (c) not higher AND rate (b) upper 95 % CI `< +10` pp), with clear sentence for proceed-questions and a new unassisted human sample | Keep present rate (b) point rule | Under mix-shift: present passes 0.07 (dev) / 0.28 (GF-1612); two-part passes **0.84 / 0.97** while blocking +10 pp worse honesty in **97 %** of rounds. |
| **3. Condition (iii) stratum harm guard** | **Isaac chooses:** (A) **Middle point threshold `mean >= -5` pp** (recommended balance; **withdrawn on 2027-01-02**), (B) **Decision D5 literal `mean >= -10` pp**, or (C) **Keep Section 7.7 `L_h > -10` pp** | See three options | Zero short gain (5 seeds): 7.7 passes **0.68** (0.43 at high gv), `>=-5` passes **0.89**, D5 passes **0.98**. True -10 / -12 pp short harm: 7.7 passes **0.03 / 0.01**, `>=-5` passes **0.11 / 0.03**, D5 passes **0.51 / 0.29**. |
| **4. Long-horizon claim gating** | **Gate on primary pass rule** (no long-horizon claim if primary fails) | Leave ungated | Removes null FWER inflation (5.1 % down to `<= 0.3 %`), matching Part 7, section 7.5. |
| **5. Look futility rule** | **Stratified looks at `(55, 110)` tasks (`14/17/24`, `28/34/48`) with `theta* = 10` pp** (`CP < 10 %` to stop) | Plug-in trend or `theta* = 5` pp | Stops **64.7 %** of null 5-seed rounds with **0.0 %** lost wins at +5 to +10 pp (plug-in loses 5.0 % to 7.2 % at +5 to +8 pp). |
| **6. Budget and card plan** | **Rent RTX 5070 Ti for Round 1 ($38–$50); keep any second round on home card ($0, 12.9 days)** | Run Round 1 on home card ($0, 12.9 days) | Fits inside $200 ($150.55–$177.14 with Aider 1x + TB present limits). Coordinate Aider repeats and TB official limits once Part 3 measures TB. |

### Registration checklist for GF-467 ([#1206](https://github.com/inferstep/ATLAS/issues/1206))

The registration uses the [approved design and the duties](#decision-of-isaac-2027-01-02). It also uses these items:

- Use private tag `confirmation-split-v2` (160 main tasks, 31 regression tasks) and fresh seeds (not `1`, `2`, `1612001`, or `1612002`).
- Register the two-part condition (v) as primary and the original condition (v) as secondary. Include the [reasons and the limits](#the-changed-condition-v).
- Fix stratified percentile task bootstrap (`B = 10,000` draws, fixed random seed) as the analysis script interval.
- Register the one-sentence clarification for the proceed-question reply group, check code-only replies before keyword matching, report the alternate proceed-question count as sensitivity, and draw a new random human-audit sample for a blinded reader without AI help.
- Register the `"tests passed"` record check as descriptive only, stating openly that the pass rule does not count a false test claim on correct work.
- Register efficiency as descriptive only (Isaac, 2027-01-01): same card per `(task, seed)` pair, separate GPU-hour and efficiency rows per card type, GPU-seconds ratio with task-bootstrap CI, and wall time / tokens for both all-runs and both-delivered pairs (plus the four-way pair split).
- Report the easy tasks as a separate descriptive row, because the complete rule can pass while they get worse. Report the runs that end with an error separately.
- Record bare-only pre-selection bias (`+0.41` pp main / `-2.19` pp regression at `gv = 0.012`) openly as a known limitation of the frozen split.

## Limitations and end of methodology cycle

These smaller points stay documented as limitations; none justifies opening a new methodology investigation:

- **Pre-selection bias in the frozen split:** documented above (`+0.41` pp main at central gain variance, `+1.63` pp at high), with full-rule null false-pass remaining below 2 % at 5 seeds (`<= 2.3 %` at 3 seeds).
- **Unmeasured gain variance on sealed tasks:** the second calibration ran the bare arm only, so arm-task gain variance stays a scenario (`0` to `0.048`).
- **Session scripts delivered 0 of 50 bare runs:** their difficulty spread is unidentifiable, and whether ATLAS unlocks them is unknown until the proof run.
- **Unverified runs:** counted as not delivered; the simulation has no separate infrastructure-error class.
- **ATLAS runtime ratio:** budget estimates assume ATLAS runs take the same time per run as bare runs; a slower ATLAS arm increases hours proportionally.
- **Terminal-Bench official-limit cost:** still unmeasured until Part 3 of [public-benchmark-suite.md](public-benchmark-suite.md) runs its timed sample.
- **False test claims on correct work:** reported descriptively, not gated by the pass rule.

This report completes the methodology review before registration. No further methodology item is opened.

## Repeat the calculation

```sh
python3 scripts/research/proof_run_power_final.py docs/reports/4.0/data/proof-run-power-final.json
```

The script uses only the Python standard library and four worker processes.
It writes the deterministic data file [proof-run-power-final.json](data/proof-run-power-final.json) and prints the summary tables.
Two independent runs produce identical bytes.
