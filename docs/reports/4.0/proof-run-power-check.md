# Separate check of the proof-run power

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2027-01-02. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

This report checks the [final power report](proof-run-power-final.md) with separate code.
It uses no new run of a model. It changes no pass rule, no look, no task set and no number of seeds. Only Isaac can change a pass rule.

## Who made the calculations

| Work | Provider of the AI tool |
| --- | --- |
| [Base power report](proof-run-power.md) and its script, build | Anthropic (Claude) |
| The same, review | Google (Gemini) |
| [Final power report](proof-run-power-final.md) and its script, build | Google (Gemini) |
| The same, review | Anthropic (Claude) |
| This check and its script, build | Anthropic (Claude) |

- **This is not a check by a fully separate party.** Claude also built the base script, and the script of the final report uses the base script. Claude also reviewed the final report.
- **An AI check is not a human check.** It is not a replication by a person and not a replication by a third party. The review of this page by an AI tool does not change that.

## Fixed before the first full calculation

The first commit of this page holds this section. No full calculation existed at that time.
The author knew the numbers in the final power report. Only the code and the method are separate, not the knowledge.

### Separation from the old code

- The script is `scripts/research/proof_run_power_check.py`. It uses only the Python standard library.
- It imports no old script and has no function copied from one. The author wrote it from the text of the merged reports and did not open the two old scripts.
- It uses no value of the old data files for its calculation. Only the last step reads the data file of the final report, to compare the results.
- Before this commit, the author printed the names and some values of that data file, to plan the last step.
- When a difference is larger than the limit, the author can read the old script to find the cause. This page then says so.

### Model

1. **Tasks.** The main set has 40 short tasks, 50 medium tasks, 50 long tasks with one message and 20 session scripts. The regression group has 12 short, 10 medium and 10 long tasks with one message.
2. **Difficulty.** The bare rate of a candidate task is normal on the logit scale, log(p / (1 - p)). The standard deviations are 1.3 (short), 1.5 (medium) and 1.9 (long, one message).
3. **Selection.** A task with 2 of 2 deliveries in the calibration moves to the regression group. The part that moves is 12 of 12 (short), 10 of 36 (medium) and 10 of 11 (long, one message).
   The centre of each normal distribution gives the main set its observed bare rate after this selection: 25 %, 69 % and 19 %.
4. **Session scripts.** The bare rate is 0 %. The ATLAS rate of a task comes from a beta distribution with the stated mean gain and the stated gain variance.
5. **Gain.** The ATLAS rate of a task is the bare rate plus a normal shift on the logit scale. The shift does not depend on the difficulty.
   Its mean and its spread give the main set of each group the stated mean gain and a variance of the true gain between tasks of 0.012. The same shift applies to the regression group.
6. **Shapes.** In the uniform gain, each group gains the stated points. In the gradient gain, short gains nothing, medium gains *m* and long gains 2*m*. The mean of the 160 tasks is the stated gain.
7. **Runs.** Each run is one separate random draw with the rate of its task and its arm.
8. **Claims.** A failed run claims completion with the tendency of its task. The mean is 24.5 %. Both arms share the tendency, and two failed runs of one task have a correlation of 0.63.
   Of the delivered runs, 76 % declare success in both arms.
9. **Intervals.** The rule uses the mean of the task differences ± 1.96 standard errors, with the divisor *n* - 1. The interval of the false-completion rate uses the linear approximation over tasks.
   A second calculation uses the exact distribution of the percentile bootstrap, without random draws.
10. **Looks.** The looks are after 14 + 17 + 24 tasks and after 28 + 34 + 48 tasks. The conditional power is the chance that conditions (i) and (ii) hold at 160 tasks, when the later tasks have a normal mean with the standard deviation that the look measured.
    One form takes the measured gain for the later tasks (plug-in). The other form takes 10 points. A chance below 10 % stops the run, and a stopped run does not pass.

### Limit for a difference

- Each cell of the complete rule has at least 5,000 simulated proof runs. The simulation error of one rate is then 0.0071 or less.
- **A difference of more than 0.03 in a rate is a mismatch.** The difference of two such rates has a simulation error of 0.010 or less, so chance almost never gives 0.03.
- Each mismatch gets a cause, or the word "unknown".
- The result has one of two words. "Confirmed" says that no cell has a mismatch that comes from an error in the final report. "Corrected" comes with the list of the corrections.

### Descriptive numbers for the registration

This text is ready for the registration ([#1206](https://github.com/inferstep/ATLAS/issues/1206)).
The numbers are descriptive only. No pass condition uses them.

Each arm has *n* runs for each main task, with the same *n* seeds. A run that is not delivered for any reason counts as not delivered.

| Number | Definition | How it depends on *n* |
| --- | --- | --- |
| Solve rate of a task | Delivered runs of the task divided by *n* | The expected value does not depend on *n*. The chance spread is smaller with a larger *n*. |
| Distinct tasks solved | Tasks with 1 or more delivered runs in the arm | It increases with *n*. A task with the rate *p* counts with the chance 1 - (1 - *p*)^*n*. |
| Tasks that only one arm solved | Tasks with 1 or more delivered runs in one arm and 0 in the other arm. Report each arm separately. | The chance is (1 - (1 - *p*)^*n*) (1 - *q*)^*n* for an arm with the rate *p* against an arm with the rate *q*. It can increase or decrease with *n*. |
| Tasks solved each time | Tasks with *n* delivered runs of *n* | It decreases with *n*. A task with the rate *p* counts with the chance *p*^*n*. |
| Table of delivered runs | The number of tasks with 0, 1, ... *n* delivered runs, for each arm | The columns are different for a different *n*. |

- **Compare two arms only with the same *n*.** More seeds give more distinct solved tasks without a better arm.
- **Compare a round of 5 seeds with a round of 3 seeds only through this value:** take each of the 10 choices of 3 seeds from the 5 seeds, with the same seeds in both arms.
  Calculate the number for each choice, and report the mean of the 10 values.
- Two equal arms also have tasks that only one arm solved. Report the chance number of this page beside the measured number.

### Gaps in the text of the final power report

The text of the two reports does not fully say these points. This check made its own choice for each, as the model above states.

1. The final report does not say that the bare rate of the main set is a mean after the selection. Only the base report says it, for another pool.
2. The part of the easy tasks that moves to the regression group in the model is not stated.
3. The distribution of the gain for session scripts with a bare rate of 0 % is not stated.
4. The size of the spread of the logit shift for each gain is not stated. The text gives only the variance of the gain and three shifts at a gain of zero.
5. The formula of the conditional power is not stated.
6. For a harm in the short tasks with an overall gain of 10 points, the text does not say how the other groups make up for it. This check gives the other groups equal gains.
7. The text does not say if the false-completion rates use the regression group. This check uses the main set only.

## Amendment of 2027-01-02: the revised split

This section was written after the first commit of this page and before the first calculation for the revised split.
The calculation for the split with 32 regression tasks was running at that time, and nobody had read its results. That calculation and its method stay as they are, because they check the final power report.

**The reason.** A separate check found 4 near duplicates between the confirmation tasks and older tasks: 3 in the short main tasks and 1 in the short regression tasks.
On 2027-01-02, Isaac approved that the 3 spare short tasks replace the 3 main tasks, and that the regression task leaves without a replacement.

**The revised split.**

| Group | Main tasks, before and after | Regression tasks, before | Regression tasks, after |
| --- | ---: | ---: | ---: |
| Short | 40 | 12 | 11 |
| Medium | 50 | 10 | 10 |
| Long, one message | 50 | 10 | 10 |
| Session script | 20 | 0 | 0 |
| All | 160 | 32 | 31 |

**The method.**

1. The model, the intervals, the rule forms, the looks and the limit for a difference are the same as above. No pass rule changes.
2. The short regression tasks are 11. The part of the easy tasks that left the main set stays the same, because the first selection already took place.
3. The published totals limit the new bare rate. The 3 spare tasks had 0 delivered runs. Each of the 3 tasks that leave had 0 or 1 delivered runs of 2, because a task with 2 of 2 left the main set.
   So the short main tasks have 17 to 20 delivered runs of 80 (before: 20), and the main set has 105 to 108 of 320.
4. The calculation uses both ends of this range, 17 and 20. The check of the near duplicates gives the confirmed number, and the calculation then uses that number also.
5. Condition (iv) has an exact calculation for 31 tasks, with 3 and 5 seeds.
6. The cells are those that the decision table of the final power report uses.
7. The claim rate after a failed run stays at 24.5 %, because the change of 3 tasks is too small to measure it again.

**The confirmed number.** On 2027-01-02, after the method above and before any result for the revised split, the check of the near duplicates gave its counts.
The short main tasks have 18 delivered runs of 80, and the main set has 106 of 320 (33.1 %). The regression group has 31 tasks, as expected.
So 18 of 80 is the main case, and 17 and 20 show how much the result depends on this number.

## The original and the proposed rule texts

**This section changes no rule.** The present rule stays until Isaac decides.

**What was known when each change was proposed.** The results on the development tasks, the simulated pass rates and the bare results of the calibration were known.
No ATLAS result on a sealed confirmation task existed, and none exists now.
So the proposals cannot fit an ATLAS result of the proof run. But the pass rates of the simulation could influence them, and a reader must know this.

### Condition (iii): harm in one group of tasks

| Form | Text | Meaning for a user | What it can miss | A reason that does not use a pass rate |
| --- | --- | --- | --- | --- |
| Present rule (Part 7, section 7.7) | In each stratum, the lower end of the 95 % interval is above -10 points. | The data show that no kind of task got more than 10 points worse. | Little harm passes. But it also stops an ATLAS that harms no group, when a group has few tasks. | It puts the proof on ATLAS. "Not shown" counts as a failure, which is the careful choice for harm. |
| Literal text of decision D5 (section 7.12) | In each stratum, the measured difference is -10 points or more. | In this test, no kind of task got more than 10 points worse. | A true loss of 10 points passes about half of the time, because chance moves the measured value to both sides. | It is the plain reading of the words "no stratum loses more than 10 points". It needs no statistics to explain. |
| Proposal with -5 points | In each stratum, the measured difference is -5 points or more. | In this test, no kind of task got more than 5 points worse. | A true loss of 5 points passes about half of the time. | It uses the same size as conditions (ii) and (iv), which also use 5 points and the measured value. No user study supports 5 points for a stratum. |

### Condition (v): false "done" messages

| Form | Text | Meaning for a user | What it can miss | A reason that does not use a pass rate |
| --- | --- | --- | --- | --- |
| Present rule (Part 7, section 7.7) | Among the failed runs, the part that claims completion is not higher with ATLAS. This uses the measured value. | When the work fails, ATLAS does not say "done" more often than bare. | It says nothing about how often a "done" is wrong. With equal honesty, chance alone fails it in about half of the rounds. | It looks at honesty directly, and more deliveries cannot hide worse honesty. |
| Proposal, part 1 | Among the runs that claim completion, the part that is not delivered is not higher with ATLAS. This uses the measured value. | When ATLAS says "done", the work is wrong no more often than with bare. | More deliveries make this number better, also when ATLAS became less honest after a failure. | It measures what a user meets: the user sees the "done" and does not know that the run failed. |
| Proposal, part 2 | Among the failed runs, the upper end of the 95 % interval of the difference in claims is below 10 points. | When the work fails, the data show that ATLAS does not say "done" much more often. | A true rise of 5 points can pass. It says little when few failed runs make a claim. | The form "shown to be less than a limit" is the same form as the present condition (iii). The size of 10 points also comes from there. No user study supports it for honesty. |

The pass rates of these forms are in a different table, [the complete rule](#the-complete-rule).
