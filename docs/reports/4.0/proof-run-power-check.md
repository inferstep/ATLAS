# Separate check of the proof-run power

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2027-01-02. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

This report checks the [final power report](proof-run-power-final.md) with separate code.
It uses no new run of a model. It changes no pass rule, no look, no task set and no number of seeds. Only Isaac can change a pass rule.

## The answer in short

- **Result: corrected in 4 single rates.** All pass rates of the complete rule are confirmed, and no recommendation changes.
  Of 720 compared rates, 716 agree within 0.03. The 4 others are in [the list of mismatches](#the-four-mismatches).
- **The cause is mainly the model of the gain, and not an arithmetic error.**
  The old script uses one spread of the gain for all groups, and the text of the report does not say this.
- **The revised split changes no conclusion of the decision table.** It has 31 regression tasks and 106 of 320 delivered runs.
  With 5 seeds and the two-part condition (v), a uniform gain of 8 points passes 0.930 of the rounds (before: 0.927).
  A gradient gain of 10 points passes 0.675 (before: 0.650).
- **Condition (iv) is a little stricter with 5 seeds.** The allowed net loss falls from 8 of 160 runs to 7 of 155. With 3 seeds it stays at 4.
  An ATLAS with no gain then holds condition (iv) in 0.712 of the rounds (before: 0.751).
- **The complete rule can pass while the easy tasks get worse.** With a total gain of 10 points and a loss of 20 points on each easy task, 5 seeds and the two-part condition (v):
  the rule passes 0.190 of the rounds with (iii) of section 7.7, 0.434 with the limit of -5 points and 0.630 with decision D5.
- **Fewer client errors can make an equally honest ATLAS fail condition (v).** A run that ends with an error makes no claim. When ATLAS has no such errors, more of its failed runs can claim completion.
  At a gain of 10 points and 5 seeds, the present rule then passes 0.096 of the rounds, and the two-part rule passes 0.853.
- **The registration needs the stratified bootstrap.** The choice changes little: the stratified interval is 1 % to 4 % narrower.

Isaac decided on 2027-01-02 that all decisions on the design and the pass rules wait for this check. This page changes no rule.

## Terms

The [terms of the final power report](proof-run-power-final.md#terms) apply here. This page also uses these terms:

- **Conditions (i) to (v):** the five conditions of the pass rule (Part 7, section 7.7). All five must hold.
  - **(i)** The 95 % interval of the gain is above 0.
  - **(ii)** The measured gain is 5 points or more.
  - **(iii)** No stratum gets much worse. See the three forms in [condition (iii)](#condition-iii-harm-in-one-group-of-tasks).
  - **(iv)** On the regression tasks, ATLAS is not more than 5 points below bare.
  - **(v)** False completions are not more frequent. See the forms in [condition (v)](#condition-v-false-done-messages).
- **Present rule:** the conditions as section 7.7 states them. The looks take a future gain of 10 points, if the text does not say "plug-in looks".
- **Rate:** the part of the simulated proof runs (rounds) in which a condition holds or the rule passes, from 0 to 1.
- **Uniform and gradient gain:** see point 6 of [the model](#model).
- **Easy task:** a task that bare solves in 80 % or more of its runs.
- **Client error:** a run that ends with an error before its last reply.
- **Infrastructure fault:** a fault of the server, the network or the computer, which has no relation to the arm.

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

## The complete rule

Each rate comes from 5,000 rounds. The largest simulation error of a rate is 0.0071.
The columns "two-part" use the two-part condition (v) and looks at 10 points.

| Setting | (i) | (iii) of 7.7 | (iv) | Present rule, plug-in looks | Present rule | Without (v) | Two-part (v), (iii) of 7.7 | Two-part (v), -5 | Two-part (v), -10 (D5) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 seeds, no gain | 0.028 | 0.248 | 0.688 | 0.004 | 0.006 | 0.013 | 0.012 | 0.013 | 0.013 |
| 3 seeds, uniform +3 | 0.246 | 0.522 | 0.848 | 0.065 | 0.080 | 0.158 | 0.153 | 0.171 | 0.172 |
| 3 seeds, uniform +5 | 0.534 | 0.708 | 0.926 | 0.179 | 0.203 | 0.413 | 0.399 | 0.443 | 0.444 |
| 3 seeds, uniform +8 | 0.903 | 0.875 | 0.982 | 0.367 | 0.394 | 0.799 | 0.774 | 0.843 | 0.845 |
| 3 seeds, uniform +10 | 0.986 | 0.943 | 0.991 | 0.453 | 0.468 | 0.926 | 0.895 | 0.940 | 0.942 |
| 3 seeds, uniform +15 | 1.000 | 0.995 | 1.000 | 0.501 | 0.501 | 0.994 | 0.944 | 0.949 | 0.949 |
| 3 seeds, gradient +3 | 0.237 | 0.358 | 0.838 | 0.055 | 0.066 | 0.134 | 0.130 | 0.165 | 0.170 |
| 3 seeds, gradient +5 | 0.539 | 0.424 | 0.901 | 0.126 | 0.141 | 0.285 | 0.278 | 0.422 | 0.442 |
| 3 seeds, gradient +8 | 0.891 | 0.457 | 0.949 | 0.203 | 0.211 | 0.425 | 0.411 | 0.710 | 0.794 |
| 3 seeds, gradient +10 | 0.982 | 0.470 | 0.971 | 0.230 | 0.232 | 0.455 | 0.437 | 0.792 | 0.902 |
| 3 seeds, gradient +15 | 1.000 | 0.471 | 0.994 | 0.240 | 0.240 | 0.468 | 0.447 | 0.796 | 0.920 |
| 5 seeds, no gain | 0.029 | 0.494 | 0.755 | 0.002 | 0.002 | 0.004 | 0.004 | 0.004 | 0.004 |
| 5 seeds, uniform +3 | 0.326 | 0.794 | 0.916 | 0.058 | 0.070 | 0.144 | 0.144 | 0.145 | 0.145 |
| 5 seeds, uniform +5 | 0.723 | 0.917 | 0.972 | 0.211 | 0.244 | 0.496 | 0.494 | 0.504 | 0.504 |
| 5 seeds, uniform +8 | 0.982 | 0.986 | 0.997 | 0.429 | 0.456 | 0.930 | 0.927 | 0.934 | 0.935 |
| 5 seeds, uniform +10 | 0.999 | 0.995 | 0.999 | 0.479 | 0.487 | 0.991 | 0.989 | 0.993 | 0.993 |
| 5 seeds, uniform +15 | 1.000 | 1.000 | 1.000 | 0.505 | 0.505 | 1.000 | 0.993 | 0.993 | 0.993 |
| 5 seeds, gradient +3 | 0.338 | 0.607 | 0.905 | 0.057 | 0.072 | 0.138 | 0.138 | 0.148 | 0.150 |
| 5 seeds, gradient +5 | 0.707 | 0.641 | 0.957 | 0.178 | 0.203 | 0.398 | 0.397 | 0.472 | 0.488 |
| 5 seeds, gradient +8 | 0.978 | 0.657 | 0.986 | 0.305 | 0.318 | 0.635 | 0.633 | 0.847 | 0.921 |
| 5 seeds, gradient +10 | 0.999 | 0.656 | 0.996 | 0.326 | 0.330 | 0.652 | 0.650 | 0.871 | 0.979 |
| 5 seeds, gradient +15 | 1.000 | 0.663 | 0.998 | 0.330 | 0.330 | 0.661 | 0.656 | 0.889 | 0.982 |

- **An impossible gain does not occur.** The model moves each task on the logit scale, so no rate is above 100 %. The mean over the main tasks is still the stated gain.
- **A rate near 0.5 is the upper limit of the present rule.** Two arms with the same honesty fail the present condition (v) in about half of the rounds.
- **In the gradient gain, (iii) of section 7.7 is the limit.** The short tasks have no gain, and chance alone puts the lower end of their interval below -10 points in many rounds.

## Comparison with the final power report

Each field has three values: the final power report, this check, and the difference.
The [data file](data/proof-run-power-check.json) has all 720 compared rates.

| Setting | Present rule, plug-in looks | Present rule | Two-part (v), (iii) of 7.7 | Two-part (v), -5 | Two-part (v), -10 (D5) |
| --- | ---: | ---: | ---: | ---: | ---: |
| uniform 0, 3 seeds | 0.004 / 0.004 / +0.001 | 0.005 / 0.006 / +0.001 | 0.010 / 0.012 / +0.002 | 0.011 / 0.013 / +0.002 | 0.011 / 0.013 / +0.001 |
| uniform 5, 3 seeds | 0.183 / 0.179 / -0.004 | 0.210 / 0.203 / -0.007 | 0.405 / 0.399 / -0.007 | 0.449 / 0.443 / -0.006 | 0.451 / 0.444 / -0.007 |
| gradient 5, 3 seeds | 0.126 / 0.126 / +0.000 | 0.146 / 0.141 / -0.005 | 0.276 / 0.278 / +0.002 | 0.417 / 0.422 / +0.005 | 0.439 / 0.442 / +0.003 |
| uniform 8, 3 seeds | 0.355 / 0.367 / +0.013 | 0.381 / 0.394 / +0.013 | 0.773 / 0.774 / +0.000 | 0.832 / 0.843 / +0.011 | 0.835 / 0.845 / +0.010 |
| gradient 8, 3 seeds | 0.197 / 0.203 / +0.005 | 0.207 / 0.211 / +0.004 | 0.407 / 0.411 / +0.003 | 0.712 / 0.710 / -0.002 | 0.795 / 0.794 / -0.001 |
| uniform 10, 3 seeds | 0.451 / 0.453 / +0.003 | 0.468 / 0.468 / -0.000 | 0.889 / 0.895 / +0.006 | 0.934 / 0.940 / +0.006 | 0.935 / 0.942 / +0.007 |
| gradient 10, 3 seeds | 0.224 / 0.230 / +0.005 | 0.230 / 0.232 / +0.002 | 0.443 / 0.437 / -0.006 | 0.779 / 0.792 / +0.013 | 0.892 / 0.902 / +0.010 |
| session stays 0, others 10, 3 seeds | 0.435 / 0.417 / -0.018 | 0.461 / 0.438 / -0.023 | 0.866 / 0.861 / -0.005 | 0.906 / 0.900 / -0.006 | 0.907 / 0.902 / -0.005 |
| short loses 5, 3 seeds | 0.080 / 0.074 / -0.006 | 0.081 / 0.075 / -0.006 | 0.162 / 0.157 / -0.005 | 0.483 / 0.483 / +0.000 | 0.773 / 0.767 / -0.006 |
| short loses 10, 3 seeds | 0.016 / 0.014 / -0.003 | 0.016 / 0.014 / -0.003 | 0.027 / 0.026 / -0.001 | 0.147 / 0.152 / +0.006 | 0.447 / 0.460 / +0.013 |
| short loses 12, 3 seeds | 0.005 / 0.005 / -0.000 | 0.005 / 0.005 / -0.000 | 0.009 / 0.010 / +0.000 | 0.068 / 0.067 / -0.002 | 0.298 / 0.301 / +0.003 |
| variance 0.0, uniform 10, 3 seeds | 0.469 / 0.445 / -0.024 | 0.482 / 0.460 / -0.022 | 0.919 / 0.911 / -0.008 | 0.951 / 0.945 / -0.006 | 0.952 / 0.946 / -0.006 |
| variance 0.048, uniform 10, 3 seeds | 0.374 / 0.381 / +0.007 | 0.390 / 0.398 / +0.008 | 0.730 / 0.755 / +0.026 | 0.810 / 0.832 / +0.022 | 0.813 / 0.835 / +0.022 |
| variance 0.0, gradient 10, 3 seeds | 0.249 / 0.241 / -0.007 | 0.251 / 0.246 / -0.006 | 0.476 / 0.481 / +0.005 | 0.806 / 0.809 / +0.003 | 0.913 / 0.923 / +0.010 |
| variance 0.048, gradient 10, 3 seeds | 0.152 / 0.157 / +0.005 | 0.157 / 0.160 / +0.003 | 0.286 / 0.305 / +0.019 | 0.620 / 0.634 / +0.014 | 0.719 / 0.735 / +0.017 |
| ATLAS claims 10 more, uniform 0, 3 seeds | 0.000 / 0.000 / +0.000 | 0.000 / 0.000 / +0.000 | 0.001 / 0.001 / +0.000 | 0.001 / 0.001 / +0.000 | 0.001 / 0.001 / +0.000 |
| ATLAS claims 10 more, uniform 10, 3 seeds | 0.000 / 0.001 / +0.000 | 0.000 / 0.001 / +0.000 | 0.032 / 0.024 / -0.008 | 0.033 / 0.025 / -0.008 | 0.033 / 0.025 / -0.008 |
| uniform 0, 5 seeds | 0.001 / 0.002 / +0.001 | 0.002 / 0.002 / +0.001 | 0.003 / 0.004 / +0.001 | 0.003 / 0.004 / +0.001 | 0.003 / 0.004 / +0.001 |
| uniform 5, 5 seeds | 0.210 / 0.211 / +0.000 | 0.244 / 0.244 / +0.000 | 0.491 / 0.494 / +0.003 | 0.497 / 0.504 / +0.006 | 0.497 / 0.504 / +0.006 |
| gradient 5, 5 seeds | 0.182 / 0.178 / -0.004 | 0.210 / 0.203 / -0.007 | 0.417 / 0.397 / -0.020 | 0.485 / 0.472 / -0.013 | 0.499 / 0.488 / -0.011 |
| uniform 8, 5 seeds | 0.433 / 0.429 / -0.004 | 0.459 / 0.456 / -0.003 | 0.919 / 0.927 / +0.008 | 0.929 / 0.934 / +0.005 | 0.930 / 0.935 / +0.005 |
| gradient 8, 5 seeds | 0.304 / 0.305 / +0.001 | 0.318 / 0.318 / +0.001 | 0.647 / 0.633 / -0.014 | 0.839 / 0.847 / +0.008 | 0.916 / 0.921 / +0.005 |
| uniform 10, 5 seeds | 0.490 / 0.479 / -0.012 | 0.499 / 0.487 / -0.012 | 0.986 / 0.989 / +0.003 | 0.990 / 0.993 / +0.003 | 0.991 / 0.993 / +0.002 |
| gradient 10, 5 seeds | 0.336 / 0.326 / -0.010 | 0.339 / 0.330 / -0.009 | 0.677 / 0.650 / -0.027 | 0.889 / 0.871 / -0.018 | 0.979 / 0.979 / -0.000 |
| session stays 0, others 10, 5 seeds | 0.476 / 0.478 / +0.003 | 0.494 / 0.492 / -0.002 | 0.962 / 0.967 / +0.005 | 0.967 / 0.970 / +0.003 | 0.967 / 0.970 / +0.004 |
| short loses 5, 5 seeds | 0.120 / 0.124 / +0.003 | 0.122 / 0.124 / +0.002 | 0.246 / 0.234 / -0.013 | 0.515 / 0.512 / -0.003 | 0.879 / 0.879 / +0.000 |
| short loses 10, 5 seeds | 0.016 / 0.014 / -0.001 | 0.016 / 0.014 / -0.001 | 0.029 / 0.033 / +0.004 | 0.107 / 0.112 / +0.005 | 0.508 / 0.493 / -0.015 |
| short loses 12, 5 seeds | 0.003 / 0.004 / +0.001 | 0.003 / 0.004 / +0.001 | 0.008 / 0.009 / +0.000 | 0.031 / 0.034 / +0.003 | 0.294 / 0.313 / +0.019 |
| variance 0.0, uniform 10, 5 seeds | 0.477 / 0.482 / +0.004 | 0.485 / 0.488 / +0.003 | 0.994 / 0.994 / -0.000 | 0.995 / 0.995 / -0.001 | 0.995 / 0.995 / -0.000 |
| variance 0.048, uniform 10, 5 seeds | 0.437 / 0.441 / +0.004 | 0.451 / 0.455 / +0.004 | 0.893 / 0.908 / +0.015 | 0.926 / 0.933 / +0.007 | 0.927 / 0.934 / +0.006 |
| variance 0.0, gradient 10, 5 seeds | 0.357 / 0.349 / -0.008 | 0.362 / 0.351 / -0.011 | 0.726 / 0.708 / -0.018 | 0.904 / 0.900 / -0.005 | 0.988 / 0.987 / -0.001 |
| variance 0.048, gradient 10, 5 seeds | 0.228 / 0.214 / -0.014 | 0.233 / 0.218 / -0.015 | 0.430 / 0.435 / +0.004 | 0.735 / 0.759 / +0.024 | 0.845 / 0.869 / +0.024 |
| ATLAS claims 10 more, uniform 0, 5 seeds | 0.000 / 0.000 / +0.000 | 0.000 / 0.000 / +0.000 | 0.000 / 0.000 / -0.000 | 0.000 / 0.000 / -0.000 | 0.000 / 0.000 / -0.000 |
| ATLAS claims 10 more, uniform 10, 5 seeds | 0.000 / 0.000 / +0.000 | 0.000 / 0.000 / +0.000 | 0.029 / 0.030 / +0.001 | 0.029 / 0.031 / +0.002 | 0.029 / 0.031 / +0.002 |
| mix shift from 24.5, uniform 10, 5 seeds | 0.270 / 0.271 / +0.002 | 0.276 / 0.275 / -0.001 | 0.973 / 0.974 / +0.001 | 0.977 / 0.977 / -0.000 | 0.977 / 0.977 / -0.000 |
| mix shift from 65.0, uniform 10, 5 seeds | 0.072 / 0.071 / -0.001 | 0.073 / 0.073 / +0.001 | 0.836 / 0.850 / +0.014 | 0.838 / 0.854 / +0.015 | 0.838 / 0.854 / +0.015 |

### The four mismatches

The author opened the two old scripts only after the first complete calculation of this check, to find the causes.
The last column uses the model of the old script in the separate code. These settings are an addition after the comparison.
For the second row, the two extra columns use the setting with equal claims, because condition (iv) does not use the claims.

| Setting | Rate | Final report | Final report, other random numbers | This check | This check with the model of the old script |
| --- | ---: | ---: | ---: | ---: | ---: |
| uniform 0, 5 seeds | (iv) holds | 0.789 | 0.794 | 0.755 | 0.796 |
| ATLAS claims 10 more, uniform 0, 5 seeds | (iv) holds | 0.791 | 0.794 | 0.749 | 0.796 |
| uniform 0, 5 seeds | a look stops the run | 0.647 | 0.643 | 0.616 | 0.627 |
| uniform 5, 5 seeds | interval of the long stratum is above 0 | 0.526 | 0.528 | 0.482 | 0.520 |

- **Condition (iv) at no gain.** The old script uses one spread of the gain on the logit scale for all groups. It takes this spread from an older round on development tasks, with a gain near 11 points.
  This check fits the spread in each group, so that the variance of the gain is 0.012 there. With the old model, the separate code gives the old value.
  So the cause is a different reading of "gain variance 0.012", and not a wrong calculation. Condition (iv) at no gain is about 0.04 less favorable in the reading of this check.
- **A look stops the run at no gain.** The formula and the sizes of the looks are the same in both scripts. The old model explains a part of the difference.
  The rest is within the limit of 0.03. Chance can cause it, but this check does not prove that.
- **The long stratum at a gain of 5 points.** The old script also uses the one spread for the session scripts. At a small gain, it makes the gain nearly equal in all session scripts.
  This check gives them the stated variance of 0.012, so the interval is wider. With the old model, the separate code gives the old value within the simulation error.
- **Effect on the decisions.** No mismatch is in a pass rate of the complete rule. One mismatch is in the decision table: row 5 says that the looks stop 64.7 % of the rounds with no gain.
  This check gives 61.6 %, and 63.2 % for the revised split. The recommendation for the looks stays, because they still lose no pass.

### Gaps in the documentation

These points are only in the old scripts, and the text of the reports does not state them. They add to the [list above](#gaps-in-the-text-of-the-final-power-report).

1. One spread of the gain applies to all groups. It comes from an older development round. So "gain variance 0.012" is not the variance in each group of the confirmation tasks.
2. The gain of the session scripts has the same spread on the logit scale. Its variance is then much smaller than 0.012 at a small gain.

### Selection bias

The bare arm selected the regression tasks. So the main set favors ATLAS a little, and the regression group favors bare, when the two arms are equal over all candidates.

| Gain variance | Main set, final report | Main set, this check | Regression group, final report | Regression group, this check | Main set, only ATLAS varies | Regression group, only ATLAS varies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.012 | +0.41 | +0.43 | -2.19 | -2.20 | +0.21 | -1.07 |
| 0.048 | +1.63 | +1.71 | -8.73 | -8.79 | +0.83 | -4.22 |

- The values are in points. The two calculations agree.
- A first version of this check had too large values (+2.15 and -11.05 points at a variance of 0.048). Its spread did not fit the symmetric model. The comparison showed this error of this check, and a test now covers it.
- When only ATLAS varies between tasks and bare stays at its fitted difficulty, the bias is about half as large. The calibration cannot tell which case is true.

## The regression condition

This calculation is exact and uses no random draws.

| Seeds, gain variance, uniform gain in the main set | Allowed net loss, 32 tasks | (iv) holds, 32 tasks | Allowed net loss, 31 tasks | (iv) holds, 31 tasks | Change |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 seeds, variance 0.012, +0 | 4 of 96 | 0.673 | 4 of 93 | 0.675 | +0.001 |
| 3 seeds, variance 0.012, +5 | 4 of 96 | 0.927 | 4 of 93 | 0.929 | +0.002 |
| 3 seeds, variance 0.012, +10 | 4 of 96 | 0.992 | 4 of 93 | 0.992 | +0.001 |
| 3 seeds, variance 0.048, +0 | 4 of 96 | 0.352 | 4 of 93 | 0.348 | -0.004 |
| 3 seeds, variance 0.048, +5 | 4 of 96 | 0.714 | 4 of 93 | 0.714 | -0.001 |
| 3 seeds, variance 0.048, +10 | 4 of 96 | 0.926 | 4 of 93 | 0.927 | +0.001 |
| 5 seeds, variance 0.012, +0 | 8 of 160 | 0.751 | 7 of 155 | 0.712 | -0.039 |
| 5 seeds, variance 0.012, +5 | 8 of 160 | 0.974 | 7 of 155 | 0.966 | -0.008 |
| 5 seeds, variance 0.012, +10 | 8 of 160 | 0.999 | 7 of 155 | 0.999 | 0.000 |
| 5 seeds, variance 0.048, +0 | 8 of 160 | 0.369 | 7 of 155 | 0.328 | -0.041 |
| 5 seeds, variance 0.048, +5 | 8 of 160 | 0.777 | 7 of 155 | 0.743 | -0.033 |
| 5 seeds, variance 0.048, +10 | 8 of 160 | 0.964 | 7 of 155 | 0.955 | -0.009 |

The allowed net loss with 31 tasks and 5 seeds is 7 of 155 runs, which is 4.5 %. With 32 tasks it was 8 of 160, which is 5.0 %. The expected values, 7 with 5 seeds and 4 with 3 seeds, are correct.

## The revised split

The main case has 18 delivered runs of 80 in the short main tasks, as the [check of the near duplicates](confirmation-split-similarity.md) confirmed.

| Setting, 32 tasks / revised split | Present rule | Two-part (v), (iii) of 7.7 | Two-part (v), -5 | Two-part (v), -10 (D5) | Two-part (v), (iii) of 7.7, with 17 / 20 of 80 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 seeds, uniform 0 | 0.006 / 0.007 | 0.012 / 0.015 | 0.013 / 0.015 | 0.013 / 0.015 | 0.008 / 0.011 |
| 3 seeds, uniform 5 | 0.203 / 0.213 | 0.399 / 0.412 | 0.443 / 0.451 | 0.444 / 0.453 | 0.427 / 0.400 |
| 3 seeds, uniform 8 | 0.394 / 0.400 | 0.774 / 0.790 | 0.843 / 0.846 | 0.845 / 0.850 | 0.794 / 0.775 |
| 3 seeds, uniform 10 | 0.468 / 0.464 | 0.895 / 0.900 | 0.940 / 0.940 | 0.942 / 0.941 | 0.910 / 0.890 |
| 3 seeds, gradient 10 | 0.232 / 0.237 | 0.437 / 0.467 | 0.792 / 0.791 | 0.902 / 0.906 | 0.475 / 0.443 |
| 5 seeds, uniform 0 | 0.002 / 0.001 | 0.004 / 0.002 | 0.004 / 0.002 | 0.004 / 0.002 | 0.003 / 0.004 |
| 5 seeds, uniform 5 | 0.244 / 0.242 | 0.494 / 0.487 | 0.504 / 0.495 | 0.504 / 0.495 | 0.471 / 0.484 |
| 5 seeds, uniform 8 | 0.456 / 0.465 | 0.927 / 0.930 | 0.934 / 0.936 | 0.935 / 0.937 | 0.927 / 0.918 |
| 5 seeds, uniform 10 | 0.487 / 0.481 | 0.989 / 0.988 | 0.993 / 0.990 | 0.993 / 0.990 | 0.991 / 0.985 |
| 5 seeds, gradient 10 | 0.330 / 0.345 | 0.650 / 0.675 | 0.871 / 0.893 | 0.979 / 0.979 | 0.692 / 0.658 |

- **The short group.** Its bare rate falls from 25.0 % to 22.5 %. The mean bare rate of the main set falls from 33.8 % to 33.1 %.
  A lower rate gives a little less chance spread in the short group, so (iii) of section 7.7 holds a little more often.
- **The complete pass rate.** With a true gain, the main case changes no rate in this table by more than 0.030. With 17 or 20 of 80, the largest change is 0.042. The order of the options stays the same.
- **The cost.** One regression task fewer means 10 runs fewer with 5 seeds and 6 runs fewer with 3 seeds.
  This is 1.0 hours and 0.6 hours less on the home card, of 280.3 and 168.2 hours. The price of 38.00 to 50.05 dollars for rented cards falls by less than 0.5 %.
  The run time of the 3 new short tasks was not compared.

### The numbers behind the decision table

The rows use 5 seeds, when the text names no other number. The row numbers are those of the [decision table](proof-run-power-final.md#one-combined-decision-for-isaac).

| Row of the decision table | Number | Final report, 32 tasks | This check, 32 tasks | This check, revised split |
| ---: | --- | ---: | ---: | ---: |
| 1 | 3 seeds, uniform +8, two-part (v), (iii) of 7.7 | 0.773 | 0.774 | 0.790 |
| 1 | 3 seeds, gradient +10, two-part (v), (iii) of 7.7 | 0.443 | 0.437 | 0.467 |
| 1 | 3 seeds, gradient +10, two-part (v), -10 (D5) | 0.892 | 0.902 | 0.906 |
| 1 | 3 seeds, long claim when session scripts stay at 0 | 0.633 | 0.633 | 0.628 |
| 1 | 5 seeds, uniform +8, two-part (v), (iii) of 7.7 | 0.919 | 0.927 | 0.930 |
| 1 | 5 seeds, gradient +10, two-part (v), (iii) of 7.7 | 0.677 | 0.650 | 0.675 |
| 1 | 5 seeds, gradient +10, two-part (v), -10 (D5) | 0.979 | 0.979 | 0.979 |
| 1 | 5 seeds, long claim when session scripts stay at 0 | 0.809 | 0.824 | 0.820 |
| 2 | Present rule, claims move from 65 % | 0.073 | 0.073 | 0.075 |
| 2 | Two-part (v), claims move from 65 % | 0.836 | 0.850 | 0.846 |
| 2 | Present rule, claims move from 24.5 % | 0.276 | 0.275 | 0.278 |
| 2 | Two-part (v), claims move from 24.5 % | 0.973 | 0.974 | 0.976 |
| 2 | (v) two-part form, ATLAS claims 10 points more | 0.029 | 0.031 | 0.034 |
| 3 | Gradient +10, (iii) of 7.7 | 0.677 | 0.650 | 0.675 |
| 3 | Gradient +10, -5 | 0.889 | 0.871 | 0.893 |
| 3 | Gradient +10, -10 (D5) | 0.979 | 0.979 | 0.979 |
| 3 | Gradient +10, gain variance 0.048, (iii) of 7.7 | 0.430 | 0.435 | 0.462 |
| 3 | Short loses 10 points, (iii) of 7.7 | 0.029 | 0.033 | 0.032 |
| 3 | Short loses 10 points, -5 | 0.107 | 0.112 | 0.102 |
| 3 | Short loses 10 points, -10 (D5) | 0.508 | 0.493 | 0.504 |
| 3 | Short loses 12 points, (iii) of 7.7 | 0.008 | 0.009 | 0.008 |
| 3 | Short loses 12 points, -5 | 0.031 | 0.034 | 0.033 |
| 3 | Short loses 12 points, -10 (D5) | 0.294 | 0.313 | 0.294 |
| 4 | No gain: (i) or the long claim holds, 5 seeds | 0.051 | 0.048 | 0.047 |
| 5 | No gain: a look at 10 points stops the run | 0.647 | 0.616 | 0.632 |
| 5 | Uniform +5: plug-in looks lose a pass | 0.072 | 0.066 | 0.065 |
| 5 | Uniform +8: plug-in looks lose a pass | 0.050 | 0.054 | 0.049 |
| 5 | Uniform +8: looks at 10 points lose a pass | 0.000 | 0.000 | 0.000 |

**Some numbers change a little, but none changes a recommendation of that table.** The largest change is in row 5: the looks stop fewer rounds with no gain. Row 6 (budget) changes only by the hours above.
For row 4, the final report calculated the same setting several times with other random numbers. It states 0.051, and its data file also has 0.040. The values of this check are between them. The numbers for a gradient gain and (iii) of section 7.7 are the most sensitive ones.
The final report calculated that setting two times, with 0.677 and 0.655. So 0.68 is at the high end, and 0.65 to 0.66 is the better value for 32 tasks.

## Runs that end with an error

**The proposal for the registration.** It changes no pass rule.

| Class | Delivered? | Claim? | Repeat |
| --- | --- | --- | --- |
| Delivered | Yes | As its last reply says | No |
| Failed, normal end | No | As its last reply says | No |
| Ended by a client error | No. It is a result of the arm. | No claim | No |
| Lost by an infrastructure fault | No, if the repeat is also lost. The report then calls it unverified. | No claim | One time, with the same seed |

The base rates come from the calibration: 23 of the 320 bare runs in the main set ended with an error (short 0, medium 9, long with one message 13, session script 1).
These runs already count as not delivered, so the bare rate does not change. The scenario "faults" uses the same rates for faults in both arms.

| Scenario and gain of the runs that end normally | Measured gain, points | Part from errors, points | Present rule, 3 / 5 seeds | Two-part (v), (iii) of 7.7, 3 / 5 seeds | Claims of failed runs, bare / ATLAS | Claims not delivered, bare / ATLAS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| equal errors, +0 | 0.0 | +0.0 | 0.005 / 0.002 | 0.013 / 0.005 | 0.246 / 0.246 | 0.388 / 0.388 |
| ATLAS has half the errors, +0 | +1.5 | +1.6 | 0.012 / 0.006 | 0.043 / 0.031 | 0.246 / 0.261 | 0.387 / 0.385 |
| ATLAS has no errors, +0 | +3.0 | +3.1 | 0.017 / 0.011 | 0.109 / 0.128 | 0.245 / 0.275 | 0.386 / 0.382 |
| ATLAS has twice the errors, +0 | -3.0 | -2.9 | 0.000 / 0.000 | 0.000 / 0.000 | 0.245 / 0.218 | 0.386 / 0.391 |
| faults, one repeat, +0 | -0.1 | 0.0 | 0.006 / 0.003 | 0.011 / 0.005 | 0.242 / 0.243 | 0.388 / 0.388 |
| faults, no repeat, +0 | -0.1 | 0.0 | 0.005 / 0.001 | 0.011 / 0.004 | 0.211 / 0.210 | 0.387 / 0.388 |
| equal errors, +10 | +10.0 | +0.0 | 0.527 / 0.593 | 0.885 / 0.983 | 0.245 / 0.240 | 0.387 / 0.288 |
| ATLAS has half the errors, +10 | +11.9 | +1.9 | 0.320 / 0.294 | 0.840 / 0.973 | 0.246 / 0.258 | 0.387 / 0.287 |
| ATLAS has no errors, +10 | +13.8 | +3.9 | 0.132 / 0.096 | 0.670 / 0.853 | 0.244 / 0.275 | 0.386 / 0.284 |
| ATLAS has twice the errors, +10 | +6.2 | -3.8 | 0.414 / 0.621 | 0.456 / 0.644 | 0.246 / 0.209 | 0.387 / 0.292 |
| faults, one repeat, +10 | +9.9 | -0.1 | 0.530 / 0.593 | 0.879 / 0.984 | 0.242 / 0.236 | 0.388 / 0.289 |
| faults, no repeat, +10 | +9.0 | -0.9 | 0.536 / 0.657 | 0.819 / 0.966 | 0.210 / 0.201 | 0.387 / 0.288 |

What this means for a user:

- **Equal errors:** the gain comes from better work only.
- **ATLAS has fewer errors:** a part of the gain comes from runs that do not break. This is a real advantage for a user, but not better code. The report of the proof run must show this part separately.
- **ATLAS has more errors:** breaks hide a part of the better work. A user meets these breaks, so they must count.
- **Faults in both arms:** with one repeat, they change almost nothing. Without a repeat, they make the gain about 1 point smaller.
- **False completions:** an error makes no claim. So an arm with fewer errors has more claims after a failure, also with the same honesty. The part of wrong claims among all claims changes much less.
  The registration must show the claim rates with and without the error runs.

## A gain in few tasks, with a loss on easy tasks

In this model, each easy task loses the stated points. A random part of the other tasks goes up to a rate of 95 %, and the rest does not change. About 22.5 main tasks and 11.6 regression tasks are easy.

| Setting | Other tasks with the full gain | (iii) of 7.7 | (iii), -5 | (iii), -10 | (iv) | Present rule | Two-part (v), (iii) of 7.7 | Two-part (v), -5 | Two-part (v), -10 (D5) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| +5 in total, easy tasks lose 10, 3 seeds | 10.6 % | 0.324 | 0.729 | 0.957 | 0.730 | 0.090 | 0.166 | 0.264 | 0.286 |
| +5 in total, easy tasks lose 10, 5 seeds | 10.6 % | 0.502 | 0.780 | 0.982 | 0.806 | 0.133 | 0.267 | 0.349 | 0.381 |
| +5 in total, easy tasks lose 20, 3 seeds | 12.9 % | 0.108 | 0.466 | 0.814 | 0.545 | 0.025 | 0.047 | 0.140 | 0.184 |
| +5 in total, easy tasks lose 20, 5 seeds | 12.9 % | 0.153 | 0.454 | 0.855 | 0.603 | 0.034 | 0.071 | 0.175 | 0.254 |
| +10 in total, easy tasks lose 10, 3 seeds | 18.8 % | 0.473 | 0.830 | 0.975 | 0.821 | 0.195 | 0.362 | 0.604 | 0.682 |
| +10 in total, easy tasks lose 10, 5 seeds | 18.8 % | 0.673 | 0.889 | 0.994 | 0.890 | 0.299 | 0.585 | 0.760 | 0.841 |
| +10 in total, easy tasks lose 20, 3 seeds | 21.1 % | 0.203 | 0.609 | 0.896 | 0.671 | 0.066 | 0.125 | 0.359 | 0.502 |
| +10 in total, easy tasks lose 20, 5 seeds | 21.1 % | 0.270 | 0.617 | 0.932 | 0.726 | 0.097 | 0.190 | 0.434 | 0.630 |

- **Conditions (iii) and (iv) find the loss.** Conditions (i) and (ii) see only the total gain. With decision D5, condition (iv) does most of this work.
- **The complete rule can pass.** A loss of 10 points on all easy tasks passes in more than half of the rounds, with 5 seeds, a total gain of 10 points and the two-part condition (v).
- So the report of the proof run must show the easy tasks as a separate descriptive row. This adds no condition.

## Checks of the statistics

### Coverage of the 95 % interval

The value is the part of 2,000 rounds in which the interval contains the true gain. The simulation error is about 0.005. The value in parentheses is the mean width of the interval, as a part of 1.

| Setting | Stratified bootstrap | Bootstrap, not stratified | Normal interval |
| --- | ---: | ---: | ---: |
| uniform 0, 3 seeds | 0.948 (0.092) | 0.950 (0.092) | 0.946 (0.093) |
| uniform 5, 3 seeds | 0.950 (0.094) | 0.951 (0.095) | 0.949 (0.095) |
| uniform 10, 3 seeds | 0.949 (0.096) | 0.950 (0.096) | 0.948 (0.097) |
| gradient 10, 3 seeds | 0.958 (0.096) | 0.966 (0.099) | 0.963 (0.100) |
| uniform 0, 5 seeds | 0.950 (0.074) | 0.952 (0.074) | 0.950 (0.075) |
| uniform 5, 5 seeds | 0.949 (0.076) | 0.950 (0.076) | 0.948 (0.077) |
| uniform 10, 5 seeds | 0.947 (0.077) | 0.949 (0.077) | 0.946 (0.078) |
| gradient 10, 5 seeds | 0.942 (0.078) | 0.952 (0.081) | 0.950 (0.082) |

| Setting | Short, bootstrap / normal | Medium, bootstrap / normal | Long, bootstrap / normal |
| --- | ---: | ---: | ---: |
| uniform 0, 3 seeds | 0.935 / 0.931 | 0.950 / 0.946 | 0.947 / 0.946 |
| uniform 5, 3 seeds | 0.943 / 0.939 | 0.935 / 0.940 | 0.936 / 0.940 |
| uniform 10, 3 seeds | 0.954 / 0.947 | 0.957 / 0.951 | 0.951 / 0.943 |
| gradient 10, 3 seeds | 0.949 / 0.943 | 0.938 / 0.944 | 0.938 / 0.939 |
| uniform 0, 5 seeds | 0.947 / 0.944 | 0.946 / 0.945 | 0.946 / 0.947 |
| uniform 5, 5 seeds | 0.949 / 0.946 | 0.937 / 0.940 | 0.934 / 0.940 |
| uniform 10, 5 seeds | 0.950 / 0.946 | 0.944 / 0.940 | 0.943 / 0.940 |
| gradient 10, 5 seeds | 0.942 / 0.939 | 0.929 / 0.935 | 0.941 / 0.942 |

- All three methods are near 0.95. In one stratum the coverage is a little lower, because a stratum has only 40 to 70 tasks.
- **The script and the checklist of the final report differ.** The script uses a normal interval that is not stratified. The checklist asks for the stratified percentile bootstrap.
- **The registration needs the stratified bootstrap.** The design fixes the number of tasks in each stratum, and the looks use the same strata. The pass rates on this page are then slightly careful, because the stratified interval is narrower.

### Wrong decisions

| Wrong decision, 3 / 5 seeds | Present rule | Two-part (v), (iii) of 7.7 | Two-part (v), -5 | Two-part (v), -10 (D5) |
| --- | ---: | ---: | ---: | ---: |
| Passes with no gain | 0.006 / 0.002 | 0.012 / 0.004 | 0.013 / 0.004 | 0.013 / 0.004 |
| Passes with a true gain of 3 points | 0.080 / 0.070 | 0.153 / 0.144 | 0.171 / 0.145 | 0.172 / 0.145 |
| Passes when short loses 12 points | 0.005 / 0.004 | 0.010 / 0.009 | 0.067 / 0.034 | 0.301 / 0.313 |
| Passes when ATLAS claims 10 points more, no gain | 0.000 / 0.000 | 0.001 / 0.000 | 0.001 / 0.000 | 0.001 / 0.000 |
| The same, gain of 10 points | 0.001 / 0.000 | 0.024 / 0.030 | 0.025 / 0.031 | 0.025 / 0.031 |
| Fails with a uniform gain of 5 points | 0.797 / 0.756 | 0.601 / 0.506 | 0.557 / 0.496 | 0.556 / 0.496 |
| Fails with a uniform gain of 8 points | 0.606 / 0.544 | 0.226 / 0.073 | 0.157 / 0.066 | 0.155 / 0.065 |
| Fails with a uniform gain of 10 points | 0.532 / 0.513 | 0.105 / 0.011 | 0.060 / 0.007 | 0.058 / 0.007 |
| Fails with a uniform gain of 15 points | 0.499 / 0.495 | 0.056 / 0.007 | 0.051 / 0.007 | 0.051 / 0.007 |
| Fails with a gradient gain of 5 points | 0.859 / 0.797 | 0.722 / 0.603 | 0.578 / 0.528 | 0.558 / 0.512 |
| Fails with a gradient gain of 8 points | 0.789 / 0.682 | 0.589 / 0.367 | 0.290 / 0.153 | 0.206 / 0.079 |
| Fails with a gradient gain of 10 points | 0.768 / 0.670 | 0.563 / 0.350 | 0.208 / 0.129 | 0.098 / 0.021 |
| Fails with a gradient gain of 15 points | 0.760 / 0.670 | 0.553 / 0.344 | 0.204 / 0.111 | 0.080 / 0.018 |

A true gain of 3 points is a real gain, but it is below the 5 points of condition (ii).

### One row for each check

| Check | Number (gain 0, 3 / 5 seeds, when the row names no other setting) | Result |
| --- | --- | --- |
| Runs of one task belong together | Above 0 by chance: 0.028 / 0.029 with the task as the unit, 0.031 / 0.039 with each run as a unit | The task must be the unit. More seeds make the other method worse. |
| Both arms have the same tasks | Half width of the interval: 4.6 / 3.7 points with pairs, 8.3 / 7.9 without pairs | Keep the pairs. Without them, the interval is about two times as wide. |
| Two looks | (i) holds: 0.028 / 0.029 without looks, 0.028 / 0.029 with looks at 10 points, 0.022 / 0.015 with plug-in looks | A look can only stop a run. It never adds a false pass, so the interval needs no correction. |
| Separate claim for the long stratum | (i) or the long claim holds: 0.049 / 0.048 | The claim must wait for a pass of the complete rule. |
| A claim for each stratum | One or more of three strata is above 0: 0.082 / 0.081 | Strata results are descriptive. They need a correction before a claim. |
| 5 % of the runs are missing by chance | Two-part rule, gain 10, 5 seeds: 0.981. Measured gain +9.5 points | Small effect, because a missing run counts as not delivered in both arms. |
| 5 % are missing only in bare | No gain: the two-part rule passes 0.056 / 0.041. Measured gain +1.7 points | This is a false advantage for ATLAS. Report the missing runs of each arm. |
| 5 % are missing only in ATLAS | Two-part rule, gain 10, 5 seeds: 0.901. Measured gain +7.8 points | This hides a part of the gain. |
| Ways to combine the tasks | Gradient gain of 10 points: 10.0 as the mean over tasks, 8.4 as the mean of the strata. Bare rate: 33.8 % and 35.9 % | The rule must say "mean over tasks". The mean over all runs is the same value when each task has the same number of runs. |

## Expected descriptive numbers

These are the expected numbers for the [definitions above](#descriptive-numbers-for-the-registration), for the 160 main tasks. They use the bare rates of the split with 32 regression tasks.

| Setting, bare / ATLAS | Distinct tasks solved | Tasks that only this arm solved | Tasks solved each time |
| --- | ---: | ---: | ---: |
| 3 seeds, equal arms | 84.5 / 84.5 | 17.0 / 17.0 | 26.0 / 26.0 |
| 3 seeds, no mean gain, but tasks differ | 84.5 / 82.9 | 18.6 / 17.0 | 26.0 / 27.3 |
| 3 seeds, +5 | 84.5 / 93.1 | 14.4 / 23.0 | 26.0 / 32.8 |
| 3 seeds, +10 | 84.5 / 103.0 | 10.8 / 29.3 | 26.0 / 38.7 |
| 5 seeds, equal arms | 97.3 / 97.3 | 14.7 / 14.7 | 17.9 / 17.9 |
| 5 seeds, no mean gain, but tasks differ | 97.3 / 95.0 | 16.9 / 14.5 | 17.9 / 19.3 |
| 5 seeds, +5 | 97.3 / 105.7 | 12.4 / 20.8 | 17.9 / 23.7 |
| 5 seeds, +10 | 97.3 / 116.2 | 8.9 / 27.7 | 17.9 / 28.7 |

| Expected tasks, equal arms | 0 delivered runs | 1 delivered run | 2 delivered runs | 3 delivered runs | 4 delivered runs | 5 delivered runs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 seeds | 75.5 | 33.0 | 25.5 | 26.0 | - | - |
| 5 seeds | 62.7 | 27.1 | 19.7 | 16.5 | 16.2 | 17.9 |

**Two equal arms still differ.** With 3 seeds, each arm alone solves about 17 tasks by chance. With 5 seeds, it is about 15 tasks. So "ATLAS solved 17 tasks that bare did not solve" shows no advantage by itself.

Text for the registration: "We report these numbers as a description. They are not a pass condition. We compare two arms only with the same number of seeds.
For two equal arms, we expect about 17 tasks with 3 seeds, or about 15 tasks with 5 seeds, that only one arm solved."

## Limitations

- **The model is the same as in the final power report in its main assumptions.** Both use a normal spread of the difficulty and the same scenarios for the variance of the gain. So the agreement checks the calculation and not these assumptions.
- **The author knew the old numbers** before the first calculation, and opened the old scripts after it. The knowledge is not separate.
- **Claude built this check and the base script.** See [who made the calculations](#who-made-the-calculations).
- No ATLAS result on a sealed task exists. The gain, its variance and the error scenarios are assumptions.
- The bare rates come from 2 runs for each task, and the simulation uses them as exact values.
- The error scenarios use the recorded error class of the calibration. A separate study must find out which of these errors come from the client and which come from a fault.
- The claim rates of the calibration come from rules for the text of the last reply, and not from a human reader.

## Repeat the calculation

```sh
python3 scripts/research/proof_run_power_check.py docs/reports/4.0/data/proof-run-power-check.json
```

The script needs Python 3.12 or later and uses only the standard library. It uses four processes.
It took about 30 minutes on a busy computer with four processor cores. Two runs gave the same bytes.
