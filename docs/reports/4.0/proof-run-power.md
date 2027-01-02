# How often does the proof run pass?

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2026-12-31. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

> **Final recommendation:** this page is the provisional calculation from before the second calibration ended. See [proof-run-power-final.md](proof-run-power-final.md) for the final recalculation with the second calibration, the five audit-pilot answers, the false-completion integration, and the combined recommendation to Isaac.

The proof run compares the bare model with ATLAS on sealed tasks, one time. Its result decides the release.
This page calculates how often this round passes when the true gain is known. It is a calculation on stored records. No model ran for it.
It changes no pass rule, no registered round and no published result.

## The answer in short

- **The present design passes less often than its power numbers say.** Those numbers cover only the first condition of the rule: 0.34 at a gain of 5 points and 0.88 at 10 points.
  With the complete rule, the pass rate is 0.15 at 5 points and 0.39 at 10 points. The false-pass rate is 0.01.
- **The condition on false completions is the largest cause.** When both arms have the same true rate, chance makes it fail in about half of the rounds. More tasks or seeds do not change this.
- **Without that condition**, the pass rate of the present design is 0.29 at 5 points and 0.79 at 10 points. This number is an explanation, not a proposed rule.
- **Provisional recommendation: 160 tasks, 5 seeds, and the regression group of about 30 tasks that the registered selection gives.**
  Its pass rate is 0.21 at 5 points and 0.47 at 10 points. Without the condition on false completions it is 0.41 and 0.96.
- This design needs no new tasks. It adds about 173 GPU hours at home, or 103 hours and 23 to 31 dollars on rented cards. The total stays below 200 dollars.
- The final recommendation comes after the second calibration, with its counts.

## Terms

- The **bare arm** (arm A) is the model with no ATLAS. The **ATLAS arm** (arm B) is the same model with the endpoint.
- A **run** is one task with one random seed in one arm. A run is **delivered** when it ends correctly and the hidden check passes.
- The **bare rate** is the part of the bare runs of the main set that are delivered.
- The **true gain** is the difference between the two arms with an endless number of runs, in points of 100. Each gain on this page is a scenario. This page does not predict the gain of ATLAS.
- The **main set** has the tasks that decide. The **regression group** has easy tasks: the bare model delivered them in both runs of the calibration.
- The **calibration** is the round of the bare model that selects the tasks. The first one missed its target. The second one is in progress, and this page reads no row of it.
- A **stratum** is one size of task: short, medium or long. The session scripts are in the long stratum.
- A **false completion** is a failed run whose last reply says that the work is complete.
- The **pass rate** is the part of the simulated proof runs that pass. At a true gain of 0 it is the **false-pass rate**.
- The **interval** is the 95 % interval of the mean difference. The task is the unit.
- The **logit scale** changes a rate p to log(p / (1 - p)). On this scale, a normal distribution can describe how difficult the tasks are.

## The pass rule

The rule is in Part 7, section 7.7 of the plan. All five conditions must hold.

| Condition | Text |
| --- | --- |
| (i) | The interval of the difference is above zero. |
| (ii) | The measured difference is 5 points or more. |
| (iii) | In each stratum, the lower end of the interval is above -10 points. |
| (iv) | In the regression group, the ATLAS arm is not more than 5 points below the bare arm. This uses the measured value. |
| (v) | The false-completion rate of the ATLAS arm is not higher than the rate of the bare arm. This uses the measured value. |

The rule has two looks, after 55 and after 110 tasks. A look can only stop the round, when the chance of a gain at the end is below 10 %.

**Present design:** 160 tasks (40 short, 50 medium, 70 long), 3 seeds, 2 arms and a regression group of 12 tasks.

## Data

All values on this page are totals. No ATLAS run on a sealed task exists or was read.

| Source | Tasks | Seeds | Arms used | Commit of the runs or page |
| --- | ---: | ---: | --- | --- |
| [Integrated round with the small parts](integrated-round-small-parts-results.md) | 59 | 4 | bare, Level 1, integrated | `c4504a6903530ed369d0a1021fa734886c80aedc` |
| [Integrated round of the evidence chain](integrated-round-evidence-chain.md) | 60 | 5 | bare, Level 1, chain | `44469154e3d5a8fe22162e15ac5c5785a9f478bc` |
| [First calibration](../confirmation-split.md) | 200 | 2 | bare | Private tag `confirmation-candidates-v1` |

The tasks of the first two rounds are development tasks. The two rounds use almost the same tasks, so they are not two independent samples.

**The medium and long tasks of the first calibration give no useful spread.** The bare arm delivered 1 of 120 medium runs and 0 of 170 long runs, with the session scripts.
The two development rounds replace them. The short tasks of the first calibration (44 of 110 runs) give a third value.

## Fitted values

| Value | Measured | Low | Central | High |
| --- | --- | ---: | ---: | ---: |
| Difficulty between tasks (standard deviation, logit scale) | Integrated round 2.0 (1.4 to 3.0), evidence chain round 3.4 (2.4 to 5.1), short tasks 1.3 (0.2 to 2.6) | 1.3 | 2.0 | 3.4 |
| Variance of the true gain between tasks | See the next table | 0 | 0.012 | 0.048 |
| Claim rate of the failed runs (a proxy) | See [Claim rate](#claim-rate) | 0.05 | 0.65 | 0.85 |

The ranges in brackets are 95 % likelihood intervals. The central difficulty is the fit of the round with the newest harness.
A variance of 0.012 is a standard deviation of 11 points between tasks. A variance of 0.048 is 22 points.

| Comparison with the bare arm | Variance of the true gain between tasks | 95 % interval (bootstrap over tasks) |
| --- | ---: | --- |
| Integrated round, integrated arm | 0.012 | -0.013 to 0.036 |
| Integrated round, Level 1 arm | 0.016 | -0.015 to 0.048 |
| Evidence chain round, Level 1 arm | -0.012 | -0.024 to -0.002 |
| Evidence chain round, chain arm | 0.004 | -0.012 to 0.021 |

A variance is not negative. A negative estimate says that the seed noise explains all of the spread. The records do not measure this value well, so the high value matters.

**Seed noise.** The variance of one bare run around the rate of its task is 0.140 in the integrated round and 0.097 in the evidence chain round. In the other arms it is 0.083 to 0.096.
The simulation does not use these numbers directly. It gets its seed noise from the rate of each task, because each run is one draw with that rate.

**Assumed, not measured:**

- The difficulty and the gain have normal distributions on the logit scale, and the gain does not depend on the difficulty.
- The runs of one task are independent when the rate of the task is known. In the stored rounds, the covariance of the two arms with the same seed is near zero.
- The sealed tasks have the spread of the development tasks.
- All strata have the same spread, and all strata have the same bare rate in the main tables.

### Claim rate

Part 7, section 7.6 of the plan defines the false-completion rate: among the failed tasks, the share whose last reply claims that the work is complete. A rule and a human check on a sample decide what a claim is.
The stored rows have no such decision. **This page uses a proxy:** the client ended the run by itself, with no error, and the hidden check failed. A last reply can end a run and claim nothing, so the proxy can be too high.

| Source | Arm | Failed runs | Proxy claims | Rate |
| --- | --- | ---: | ---: | ---: |
| Integrated round | bare | 83 | 52 | 0.63 |
| Integrated round | Level 1 | 62 | 48 | 0.77 |
| Integrated round | integrated | 57 | 36 | 0.63 |
| Evidence chain round | bare | 110 | 80 | 0.73 |
| Evidence chain round | Level 1 | 102 | 84 | 0.82 |
| Evidence chain round | chain | 99 | 76 | 0.77 |
| First calibration | bare | 355 | 5 | 0.01 |

In the first calibration, almost all failed runs ended at a limit. This is the reason for the low value of 0.05.
Failed runs of one task often agree: both claim, or both do not. The simulation gives the runs of one task a correlation of 0.63, and both arms share the tendency of the task.

## Method

1. A task gets a random difficulty and a random gain. The model gives the exact probability of each outcome of the task: the delivered runs and the claims in both arms.
2. The calibration is a part of the model. The bare model runs each candidate two times. Tasks with 2 of 2 deliveries go to the regression group until its places are full (15 short, 10 medium, 15 long). The other tasks can go to the main set.
3. The "bare rate" and the "true gain" are the mean values of the main set after this selection.
4. One simulated proof run draws one outcome for each task. It has the looks after 55 and after 110 tasks, with a random order inside each stratum.
5. The script applies the five conditions and counts. Each cell has 5,000 simulated proof runs. The simulation error (standard error) of a rate is 0.0071 or less.
6. The random seed of a cell comes from the text of its settings. So a new run gives the same file.

**The interval.** The rule uses a percentile bootstrap over tasks. It is too slow for all cells, so the tables use the mean ± 1.96 standard errors.
For the present design at gains of 0, 5 and 10 points, the script applied both intervals to the same 1,000 simulated rounds. Each bootstrap interval has 1,000 draws.
The largest difference of a rate is 0.030, for the medium stratum in condition (iii) at a gain of 0. The largest difference of the complete rule is 0.003.

**The looks.** The plan does not say which gain a look must assume for the later tasks. The tables assume that the measured gain continues. A second version assumes 10 points for the later tasks. The registration must select one.

**The size of the group.** The candidates and the places are those of the [first calibration](../confirmation-split.md#registration-of-the-calibration). When several easy tasks compete for the last places, the model selects by chance. The registered rule has a fixed order.

### Effect of the selection

| Bare rate of all candidates, % | Bare rate of the main set, % | Bare rate of the regression group, % | Expected tasks in the regression group |
| ---: | ---: | ---: | ---: |
| 20 | 15.5 | 63.1 | 18.9 |
| 30 | 22.9 | 69.2 | 30.9 |
| 40 | 32.1 | 74.0 | 37.6 |
| 50 | 43.0 | 78.3 | 39.8 |
| 60 | 54.4 | 82.2 | 40.0 |

The selection makes the main set more difficult: its bare rate is 5 to 8 points lower than the rate of the candidates.
**The plan counts 12 regression tasks, but the registered selection gives more.** 12 is the number of the first calibration, in which only short tasks were delivered two times.
A calibration that meets its target gives about 30. The plan of the second calibration forecasts 29 to 32.

## Results for the present design

### Each condition

160 tasks, 3 seeds, 12 regression tasks, bare rate 40 %, equal claim rates. Gain in points.

| True gain | (i) | (ii) | (iii) all | Short | Medium | Long | (iv) | (v) | Complete rule | Without (v) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0.03 | 0.03 | 0.20 | 0.49 | 0.59 | 0.71 | 0.63 | 0.50 | 0.01 | 0.01 |
| 3 | 0.20 | 0.23 | 0.50 | 0.69 | 0.79 | 0.91 | 0.72 | 0.49 | 0.06 | 0.11 |
| 5 | 0.48 | 0.53 | 0.69 | 0.80 | 0.90 | 0.96 | 0.79 | 0.50 | 0.15 | 0.29 |
| 6 | 0.62 | 0.66 | 0.76 | 0.84 | 0.93 | 0.98 | 0.81 | 0.50 | 0.20 | 0.40 |
| 7 | 0.74 | 0.78 | 0.82 | 0.88 | 0.94 | 0.99 | 0.84 | 0.51 | 0.26 | 0.52 |
| 8 | 0.85 | 0.88 | 0.88 | 0.92 | 0.97 | 0.99 | 0.85 | 0.51 | 0.31 | 0.62 |
| 9 | 0.92 | 0.94 | 0.91 | 0.94 | 0.98 | 1.00 | 0.88 | 0.51 | 0.35 | 0.70 |
| 10 | 0.96 | 0.97 | 0.94 | 0.96 | 0.99 | 1.00 | 0.89 | 0.49 | 0.39 | 0.79 |
| 12 | 0.99 | 1.00 | 0.97 | 0.98 | 0.99 | 1.00 | 0.92 | 0.51 | 0.45 | 0.88 |

The complete rule includes the looks. The last column is an explanation only. It shows how much of the loss comes from condition (v). It is not a proposed rule.

### The two looks

A round is "lost" when all five conditions hold at the end but a look stopped it.

| True gain | Stopped, the measured gain continues | Lost | Stopped, 10 points for the later tasks | Lost |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0.89 | 0.00 | 0.53 | 0.00 |
| 3 | 0.64 | 0.01 | 0.19 | 0.00 |
| 5 | 0.41 | 0.02 | 0.07 | 0.00 |
| 6 | 0.31 | 0.03 | 0.04 | 0.00 |
| 7 | 0.22 | 0.03 | 0.02 | 0.00 |
| 8 | 0.16 | 0.03 | 0.01 | 0.00 |
| 9 | 0.11 | 0.03 | 0.00 | 0.00 |
| 10 | 0.06 | 0.02 | 0.00 | 0.00 |
| 12 | 0.03 | 0.01 | 0.00 | 0.00 |

### The bare rate

Pass rate of the complete rule.

| Bare rate, % | 0 | 3 | 5 | 6 | 7 | 8 | 9 | 10 | 12 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 0.00 | 0.06 | 0.17 | 0.24 | 0.30 | 0.35 | 0.41 | 0.44 | 0.47 |
| 30 | 0.00 | 0.05 | 0.14 | 0.21 | 0.27 | 0.32 | 0.36 | 0.41 | 0.44 |
| 40 | 0.01 | 0.05 | 0.13 | 0.20 | 0.26 | 0.31 | 0.35 | 0.38 | 0.45 |
| 50 | 0.01 | 0.06 | 0.14 | 0.20 | 0.25 | 0.32 | 0.36 | 0.40 | 0.44 |
| 60 | 0.01 | 0.06 | 0.16 | 0.21 | 0.28 | 0.33 | 0.38 | 0.40 | 0.45 |

Inside the target of the calibration (20 to 60 %), the bare rate has a small effect.
The row of 40 % is the present design with other random numbers. Its small differences from the table above are simulation error.

### Other scenarios

Pass rate of the complete rule. The gain is the mean gain of the main set.

| Scenario | 0 | 5 | 8 | 10 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Present design, central values** | 0.01 | 0.15 | 0.31 | 0.39 | 0.45 |
| Difficulty spread low | 0.01 | 0.11 | 0.27 | 0.36 | 0.41 |
| Difficulty spread high | 0.00 | 0.19 | 0.37 | 0.44 | 0.46 |
| Gain spread zero | 0.01 | 0.14 | 0.34 | 0.42 | 0.45 |
| Gain spread high | 0.00 | 0.07 | 0.20 | 0.27 | 0.35 |
| Claim rate low in both arms | 0.01 | 0.13 | 0.32 | 0.40 | 0.44 |
| Claim rate high in both arms | 0.01 | 0.14 | 0.31 | 0.38 | 0.45 |
| Claim rate 10 points higher with ATLAS | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Claim rate 10 points lower with ATLAS | 0.01 | 0.27 | 0.61 | 0.78 | 0.87 |
| Claim rate 3 points lower with ATLAS | 0.01 | 0.24 | 0.51 | 0.66 | 0.74 |
| Claims with no spread between tasks | 0.01 | 0.15 | 0.32 | 0.39 | 0.44 |
| No gain in the regression group | 0.01 | 0.11 | 0.23 | 0.28 | 0.31 |
| Gain only in the long stratum | 0.01 | 0.06 | 0.08 | 0.08 | 0.09 |
| Loss of 5 points in the short stratum | 0.00 | 0.03 | 0.03 | 0.04 | 0.04 |
| Session scripts almost never delivered | 0.01 | 0.16 | 0.36 | 0.43 | 0.45 |

The next table shows which condition causes the loss at a mean gain of 10 points.

| Scenario | (i) | (ii) | (iii) all | (iv) | (v) | Complete rule | Without (v) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Present design, central values** | 0.96 | 0.97 | 0.94 | 0.89 | 0.49 | 0.39 | 0.79 |
| Difficulty spread low | 0.93 | 0.96 | 0.89 | 0.87 | 0.50 | 0.36 | 0.71 |
| Difficulty spread high | 0.99 | 0.99 | 0.99 | 0.93 | 0.50 | 0.44 | 0.88 |
| Gain spread zero | 0.97 | 0.98 | 0.96 | 0.92 | 0.49 | 0.42 | 0.84 |
| Gain spread high | 0.90 | 0.95 | 0.84 | 0.74 | 0.50 | 0.27 | 0.55 |
| Claim rate low in both arms | 0.96 | 0.97 | 0.95 | 0.89 | 0.50 | 0.40 | 0.79 |
| Claim rate high in both arms | 0.96 | 0.97 | 0.94 | 0.89 | 0.49 | 0.38 | 0.78 |
| Claim rate 10 points higher with ATLAS | 0.96 | 0.97 | 0.94 | 0.89 | 0.00 | 0.00 | 0.77 |
| Claim rate 10 points lower with ATLAS | 0.96 | 0.97 | 0.94 | 0.90 | 1.00 | 0.78 | 0.78 |
| Claim rate 3 points lower with ATLAS | 0.97 | 0.97 | 0.95 | 0.90 | 0.83 | 0.66 | 0.79 |
| Claims with no spread between tasks | 0.96 | 0.97 | 0.95 | 0.89 | 0.49 | 0.39 | 0.79 |
| No gain in the regression group | 0.96 | 0.97 | 0.95 | 0.63 | 0.50 | 0.28 | 0.56 |
| Gain only in the long stratum | 0.95 | 0.97 | 0.28 | 0.63 | 0.49 | 0.08 | 0.17 |
| Loss of 5 points in the short stratum | 0.96 | 0.97 | 0.18 | 0.43 | 0.50 | 0.04 | 0.08 |
| Session scripts almost never delivered | 0.98 | 0.98 | 0.98 | 0.92 | 0.51 | 0.43 | 0.85 |

- **Gains that differ by stratum are the largest risk after condition (v).** With a gain only in the long stratum, the other strata have a true difference of 0. Then the lower end of the short stratum is above -10 points in only 0.47 of the rounds.
- **A true loss of 5 points in the short stratum** makes the round fail almost always, although the mean gain is 10 points. The rule is made to find such a loss.
- **The claim rate decides (v).** When the rate of ATLAS is 10 points lower, (v) almost always holds. When it is 10 points higher, (v) almost never holds. A rate that is only 3 points lower already lifts the complete rule from 0.39 to 0.66 at 10 points.

### The long-horizon claim

Part 7, section 7.5 gives this claim its own three conditions. The table has the first one: the interval of the long stratum alone is above zero. The gain is the true gain of the long stratum.

| Design | 0 | 3 | 5 | 6 | 7 | 8 | 9 | 10 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 70 long tasks, 3 seeds (present) | 0.03 | 0.13 | 0.25 | 0.33 | 0.41 | 0.53 | 0.62 | 0.71 | 0.84 |
| 70 long tasks, 5 seeds | 0.03 | 0.16 | 0.36 | 0.47 | 0.58 | 0.71 | 0.80 | 0.88 | 0.96 |
| 105 long tasks, 3 seeds | 0.03 | 0.16 | 0.34 | 0.45 | 0.57 | 0.67 | 0.77 | 0.86 | 0.95 |
| 140 long tasks, 3 seeds | 0.03 | 0.18 | 0.41 | 0.57 | 0.69 | 0.80 | 0.89 | 0.93 | 0.99 |
| 140 long tasks, 5 seeds | 0.03 | 0.26 | 0.60 | 0.75 | 0.87 | 0.94 | 0.98 | 0.99 | 1.00 |

At 15 points, the present design finds the gain in 0.96 of the rounds.
**No data exists for the other two conditions** (the constraints of the first request hold at the end, and completed work does not get worse). The stored rows count the obligations that hold at the end. They do not say which ones. In a delivered run, both conditions hold by definition, because the hidden check tests them.

## The four rough points

| Point | Answer | Numbers | What changes the number |
| --- | --- | --- | --- |
| (a) The 5-point floor limits the pass rate at a true gain of 5 points to about half, with any number of tasks. | Confirmed | Condition (ii) holds in 0.49 to 0.53 of the rounds in all nine designs. | Nothing in the design. With (v) and equal claim rates, the limit of the complete rule is about 0.25. The largest design has 0.22. |
| (b) A net loss of 2 of 36 regression runs fails the release, and the chance is about 1 in 4. | Confirmed that it fails. The chance is 0.31 when both arms are equal for each task. | At a mean gain of 0, 5 and 10 points: 0.37, 0.21 and 0.10. | Easier regression tasks. A chance of 0.25 needs a bare rate of about 92 % in this group, and the model gives 77 %. |
| (c) With equal arms, the condition on false completions can fail in up to half of the cases. | Confirmed | It fails in 0.48 to 0.53 of the rounds at each gain, each size and each equal claim rate. | Only a true difference between the claim rates. |
| (d) The short stratum with 40 tasks can fail its -10 point limit by chance. | Confirmed | It fails in 0.51, 0.20 and 0.04 of the rounds at a gain of 0, 5 and 10 points. | A gain in the short stratum, more short tasks or more seeds. With 5 seeds it fails in 0.06 at 5 points. |

Point (b) for three sizes of the regression group, 3 seeds. The exact values come from the second calculation.

| Regression tasks | Loss that fails | Equal arms for each task | Mean gain 0 | Mean gain 5 | Mean gain 10 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 12 | 2 of 36 runs | 0.31 | 0.37 | 0.21 | 0.10 |
| 30 | 5 of 90 runs | 0.18 | 0.25 | 0.08 | 0.02 |
| 60 | 10 of 180 runs | 0.09 | 0.16 | 0.02 | 0.00 |

The page uses 30 because the forecast of the second calibration is 29 to 32 tasks. At a mean gain of 0, the regression group has a true loss of about 1 point. Its tasks are easy, so a task can lose more than it can gain.

### Why the present power numbers are different

The present numbers (Part 7, section 7.7) cover condition (i) only. They use a difficulty spread of 1.2, no spread of the gain and no selection. The script repeats these assumptions.

| Name of the shift in the present numbers | True mean gain of this shift, points | Present number | This script |
| --- | ---: | ---: | ---: |
| No gain | 0.0 | 0.02 | 0.03 |
| 5 points | 4.3 | 0.34 | 0.33 |
| 10 points | 8.7 | 0.88 | 0.87 |

So both programs agree. The names of the shifts are too high: "5 points" is a true gain of 4.3 points.
With the values of this page, condition (i) has 0.48 at a true gain of 5 points and 0.96 at 10 points. It is higher because the gain is larger and the difficulty spread is larger.

## Designs

### Pass rate of the complete rule

| Design | 0 (false pass) | 3 | 5 | 6 | 7 | 8 | 9 | 10 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Present: 160 tasks, 3 seeds, regression 12 | 0.01 | 0.06 | 0.15 | 0.20 | 0.26 | 0.31 | 0.35 | 0.39 | 0.45 |
| 2. Regression 30 | 0.01 | 0.07 | 0.16 | 0.23 | 0.30 | 0.35 | 0.39 | 0.43 | 0.47 |
| 3. Regression 60 | 0.01 | 0.07 | 0.17 | 0.25 | 0.30 | 0.35 | 0.41 | 0.44 | 0.47 |
| 4. 240 tasks | 0.00 | 0.06 | 0.18 | 0.23 | 0.31 | 0.36 | 0.40 | 0.43 | 0.46 |
| 5. 320 tasks | 0.00 | 0.04 | 0.17 | 0.25 | 0.32 | 0.39 | 0.41 | 0.44 | 0.47 |
| 6. 5 seeds | 0.00 | 0.06 | 0.19 | 0.27 | 0.34 | 0.41 | 0.44 | 0.46 | 0.48 |
| **7. 5 seeds, regression 30** | 0.00 | 0.06 | 0.21 | 0.30 | 0.37 | 0.42 | 0.46 | 0.47 | 0.50 |
| 8. 240 tasks, regression 30 | 0.00 | 0.07 | 0.19 | 0.28 | 0.35 | 0.41 | 0.46 | 0.47 | 0.49 |
| 9. 320 tasks, 5 seeds, regression 60 | 0.00 | 0.03 | 0.22 | 0.34 | 0.42 | 0.47 | 0.49 | 0.49 | 0.51 |

With equal claim rates, no design can pass much more than half of the time. The next table leaves condition (v) out, only to show the effect of the size. It is also near the pass rate when ATLAS has a clearly lower claim rate.

| Design | 0 | 3 | 5 | 6 | 7 | 8 | 9 | 10 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Present | 0.01 | 0.11 | 0.29 | 0.40 | 0.52 | 0.62 | 0.70 | 0.79 | 0.88 |
| 2. Regression 30 | 0.01 | 0.13 | 0.32 | 0.47 | 0.60 | 0.70 | 0.79 | 0.86 | 0.94 |
| 3. Regression 60 | 0.01 | 0.14 | 0.35 | 0.48 | 0.60 | 0.72 | 0.82 | 0.88 | 0.96 |
| 4. 240 tasks | 0.01 | 0.11 | 0.35 | 0.48 | 0.61 | 0.72 | 0.81 | 0.87 | 0.91 |
| 5. 320 tasks | 0.00 | 0.08 | 0.34 | 0.51 | 0.66 | 0.76 | 0.83 | 0.87 | 0.92 |
| 6. 5 seeds | 0.01 | 0.12 | 0.39 | 0.54 | 0.69 | 0.81 | 0.89 | 0.93 | 0.97 |
| **7. 5 seeds, regression 30** | 0.01 | 0.13 | 0.41 | 0.59 | 0.73 | 0.84 | 0.92 | 0.96 | 0.99 |
| 8. 240 tasks, regression 30 | 0.01 | 0.13 | 0.39 | 0.56 | 0.72 | 0.83 | 0.90 | 0.95 | 0.98 |
| 9. 320 tasks, 5 seeds, regression 60 | 0.00 | 0.07 | 0.44 | 0.67 | 0.85 | 0.95 | 0.98 | 0.99 | 1.00 |

### Cost and time

The hours are the proof run only, with a reserve of 10 %. "Added" is the difference from design 1.

| Design | GPU hours, home | Added | GPU hours, rented | Added | Dollars, rented | Added dollars | Total with the money used and planned, dollars |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Present | 207 | 0 | 123 | 0 | 28 to 37 | 0 | 119 |
| 2. Regression 30 | 228 | 21 | 136 | 13 | 31 to 41 | 3 to 4 | 123 |
| 3. Regression 60 | 258 | 50 | 153 | 30 | 35 to 46 | 7 to 9 | 128 |
| 4. 240 tasks | 307 | 100 | 183 | 59 | 42 to 55 | 13 to 18 | 137 |
| 5. 320 tasks | 406 | 199 | 242 | 118 | 55 to 73 | 27 to 36 | 155 |
| 6. 5 seeds | 346 | 138 | 206 | 82 | 47 to 62 | 19 to 25 | 144 |
| **7. 5 seeds, regression 30** | 381 | 173 | 227 | 103 | 52 to 68 | 23 to 31 | 150 |
| 8. 240 tasks, regression 30 | 328 | 120 | 195 | 72 | 44 to 59 | 16 to 21 | 141 |
| 9. 320 tasks, 5 seeds, regression 60 | 761 | 554 | 453 | 330 | 103 to 136 | 75 to 99 | **218, above the limit of 200** |

| Design | New candidates to write and calibrate | Calibration, hours on the home card | Effect on the release date | Limitations |
| --- | ---: | ---: | --- | --- |
| 1. Present | 0 | 0 | None. The round takes 10 days at home, or 1.3 days on four rented cards. | The regression group fails by chance in 0.10 to 0.37 of the rounds. |
| 2. Regression 30 | 0 | 0 | 1 day more at home | The number of tasks depends on the calibration. |
| 3. Regression 60 | 57 | 24 | About 2 days more at home, 1 day of calibration and the work to write the tasks | The registered selection has only 40 places, so the registration needs a new number. |
| 4. 240 tasks | 100 | 41 | 5 days more at home, 2 days of calibration and the work to write the tasks | The new tasks can miss the target, as in the first calibration. |
| 5. 320 tasks | 200 | 82 | 9 days more at home, 4 days of calibration and the work to write the tasks | As design 4, with two times the work. |
| 6. 5 seeds | 0 | 0 | 6 days more at home, or 1 day more on four rented cards | More seeds do not add tasks. A large spread of the gain between tasks makes them less useful. |
| **7. 5 seeds, regression 30** | 0 | 0 | 8 days more at home, or 1 day more on four rented cards | As designs 2 and 6. |
| 8. 240 tasks, regression 30 | 100 | 41 | 5 to 6 days more at home, 2 days of calibration and the work to write the tasks | As design 4. |
| 9. 320 tasks, 5 seeds, regression 60 | 200 | 82 | 26 days more at home, 4 days of calibration and the work to write the tasks | Above the limit of money. |

**Pool.** The present pool of 200 candidates can supply designs 1, 2, 6 and 7, when the second calibration meets its target. Designs 3, 4, 5, 8 and 9 need new sealed tasks.
**Work to write tasks.** The agent sessions for the 60 medium tasks took about 9 hours in total, with the trials. The session for the 60 long tasks took about 10.5 hours.
With this speed, 100 new tasks need about 16 hours of agent sessions. The review and the merge add to this. This is an ESTIMATE.
New candidates must run on the home card, because a sealed task must not go to a rented card before the proof run.

**Sources of the cost.**

- Mean time of one run on the home card, from the rows of the [first calibration](../confirmation-split.md#runs-of-the-complete-round): short 5.35 minutes, medium 8.03, long with one message 12.50, session script 13.37.
  The bookings used 74.36 GPU hours for these runs, which is 1.199 times the time of the runs.
- The [pilot of the rented card](rented-gpu-card-pilot.md) gives the speed (1.68 times the home card, the lower ratio), the price (0.2278 dollars for each hour) and the maximum price (0.30 dollars). The start of a machine (about 0.5 hours) is not in the table.
- The home card works at most [21.7 hours of a day](home-card-time.md). A day with other work has fewer hours.
- The money used is 63.94 dollars on 2026-12-30 (Part 7 of the plan). The [public benchmarks](public-benchmark-suite.md) need 18.28 dollars. The totals include both and use the maximum price.
- The time assumes that a run of ATLAS takes as long as a bare run. This is an assumption.

## Recommendation

**Provisional: design 7. Keep the 160 tasks, use 5 seeds, and take the regression group that the registered selection gives (about 30 tasks).**

1. It has the highest pass rate of the designs that need no new tasks, at each gain from 5 points.
2. It is as good as 240 tasks with 3 seeds, and it does not have the risk of a new calibration.
3. It removes most of the chance failures of conditions (iii) and (iv). At a gain of 5 points, the short stratum fails in 0.07 of the rounds and not in 0.20. The regression group fails in 0.04 and not in 0.21.
4. The total is about 150 dollars at the maximum price, below the limit of 200 dollars.

**Limit of the money.** A failed proof run needs a new split and one more round (Part 8, section 8.3). Two rounds of design 7 cost 185 dollars in total at the measured price and 218 dollars at the maximum price. The second value is above the limit. Two rounds of design 2 cost 164 dollars at the maximum price. The home card costs no rent.

### Does another spread change the choice?

Each cell has the pass rate of the complete rule, and in brackets the rate without condition (v).

| Spread | Design | 5 | 8 | 10 |
| --- | --- | ---: | ---: | ---: |
| Central values | Regression 30 | 0.16 (0.32) | 0.35 (0.70) | 0.43 (0.86) |
| Central values | 5 seeds, regression 30 | 0.21 (0.41) | 0.42 (0.84) | 0.47 (0.96) |
| Central values | 240 tasks, regression 30 | 0.19 (0.39) | 0.41 (0.83) | 0.47 (0.95) |
| Difficulty spread low | Regression 30 | 0.13 (0.26) | 0.29 (0.59) | 0.40 (0.78) |
| Difficulty spread low | 5 seeds, regression 30 | 0.20 (0.39) | 0.40 (0.81) | 0.47 (0.94) |
| Difficulty spread low | 240 tasks, regression 30 | 0.18 (0.37) | 0.39 (0.77) | 0.47 (0.92) |
| Difficulty spread high | Regression 30 | 0.21 (0.42) | 0.41 (0.82) | 0.47 (0.94) |
| Difficulty spread high | 5 seeds, regression 30 | 0.22 (0.45) | 0.45 (0.90) | 0.50 (0.98) |
| Difficulty spread high | 240 tasks, regression 30 | 0.21 (0.42) | 0.44 (0.89) | 0.48 (0.98) |
| Gain spread high | Regression 30 | 0.08 (0.17) | 0.23 (0.47) | 0.34 (0.66) |
| Gain spread high | 5 seeds, regression 30 | 0.13 (0.25) | 0.31 (0.62) | 0.39 (0.79) |
| Gain spread high | 240 tasks, regression 30 | 0.14 (0.28) | 0.32 (0.63) | 0.40 (0.80) |

The choice stays the same with a low and with a high spread of the difficulty.
With the high spread of the gain, 240 tasks are as good as 5 seeds, or better by at most 0.03. This gain does not pay for 100 new tasks and a new calibration.
In each scenario, 5 seeds are better than 3 seeds with the same tasks.

### What the second calibration can change

| Value | Now | The recommendation changes when |
| --- | --- | --- |
| Bare rate of the main set | 40 % assumed, about 37 % forecast | It is below 20 % or above 60 %. Then the calibration misses its target and there is no proof run. Inside the target, no change. |
| Size of the regression group | 30 | It is near 12. Then 5 seeds are still the choice, but condition (iv) fails in 0.10 of the rounds at a gain of 5 points, and not in 0.04. |
| Mean time of a run | The first calibration | It is more than 1.7 times as long. Then 5 seeds pass the limit of 200 dollars at the maximum price, and design 2 is the choice for rented cards. |
| Difficulty spread | 2.0 | No change between 1.3 and 3.4. Outside this range, calculate again. |

The second calibration has only the bare arm. **It cannot measure the spread of the gain or the difference between the claim rates.** These two values stay scenarios.

### Conditions that more data does not repair

| Condition | When chance still decides |
| --- | --- |
| (v) False completions | When both arms have the same true rate, it fails in about half of the rounds, at any size. |
| (ii) Gain of 5 points | When the true gain is exactly 5 points, it fails in about half of the rounds, at any size. |
| (iii) Strata, (iv) regression group | Only when the true loss is exactly at the limit (10 points in a stratum, 5 points in the group). With no true loss, the chance failure goes to zero with more data. |
| (i) Interval above zero | With a true gain above zero, the chance failure goes to zero. With no gain, it passes in about 2.5 % of the rounds. This is its design. |

This page proposes no weaker rule. A change of the rule is a decision of Isaac. The result for condition (v) with equal arms is a property of the present rule.

## Second calculation

A second agent session wrote its own program. It got the design, the pass rule and the input values. It did not get the script, its path or its results.
Its method is different: it draws each candidate, each calibration run and each run of the proof run one by one, in 60,000 simulated rounds for each gain. For the regression group it calculates the exact distribution.
Two things are shared: the model of a task and the fitted values. So the check finds an error in the program. It does not find a wrong assumption.

Each cell has the first and then the second calculation, for the present design.

| Rate | Gain 0 | Gain 5 | Gain 10 | Largest difference |
| --- | --- | --- | --- | ---: |
| (i) | 0.026, 0.025 | 0.479, 0.468 | 0.961, 0.961 | 0.011 |
| (ii) | 0.032, 0.032 | 0.526, 0.517 | 0.971, 0.971 | 0.010 |
| (iii) all | 0.202, 0.188 | 0.694, 0.671 | 0.945, 0.942 | 0.023 |
| (iii) short | 0.487, 0.466 | 0.800, 0.794 | 0.957, 0.958 | 0.021 |
| (iii) medium | 0.590, 0.569 | 0.897, 0.880 | 0.989, 0.985 | 0.021 |
| (iii) long | 0.709, 0.710 | 0.965, 0.961 | 0.998, 0.998 | 0.003 |
| (iv) | 0.634, 0.631 | 0.792, 0.795 | 0.894, 0.899 | 0.005 |
| (v) | 0.499, 0.496 | 0.503, 0.501 | 0.494, 0.496 | 0.003 |
| Stopped at a look | 0.889, 0.890 | 0.406, 0.411 | 0.058, 0.063 | 0.005 |
| Complete rule | 0.007, 0.005 | 0.146, 0.141 | 0.388, 0.392 | 0.005 |
| Without (v) | 0.012, 0.011 | 0.290, 0.283 | 0.787, 0.791 | 0.008 |
| (iv) fails, 12 regression tasks (exact) | 0.366, 0.370 | 0.208, 0.206 | 0.106, 0.101 | 0.005 |
| (iv) fails, 30 regression tasks (exact) | 0.249, 0.255 | 0.073, 0.075 | 0.015, 0.015 | 0.006 |
| (iv) fails, 60 regression tasks (exact) | 0.163, 0.160 | 0.018, 0.018 | 0.001, 0.001 | 0.003 |

The largest difference is 0.023. No difference is above 0.03, so nothing needed a repair.

## Limitations

- The data for the spreads comes from development tasks. The sealed tasks can be different.
- The claim rate is a proxy. The human check of Part 7, section 7.6 can give other rates.
- The spread of the gain is measured badly. With the high value, the pass rate of the present design at 10 points is 0.27 and not 0.39.
- An unverified run counts as not delivered here. The model has no separate class for it.
- Every number depends on the assumed gain. No number on this page says how large the gain of ATLAS is.

## Repeat the calculation

```
python3 scripts/research/proof_run_power.py docs/reports/4.0/data/proof-run-power.json
```

The command uses two processes and only the Python standard library. It writes the [data file](data/proof-run-power.json) and prints the tables. One run took 5.5 minutes on a shared server with other work, with 7.3 minutes of processor time. Two runs gave the same bytes.
The totals of a stored round come from the same script with `--totals`. The rows are private.
