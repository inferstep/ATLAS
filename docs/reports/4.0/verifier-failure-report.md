# Why the turn verifier failed: the analysis of experiment L3

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-12. Issue #1152. Part 3c, section 3c.6. Part 9, risks RP19 and RP23.
Experiment L3 tested the turn verifier, and the verifier did not pass ([verifier-bench-result.md](verifier-bench-result.md)).
The owner asked for the causes before the stop is final. This report gives the causes that the stored data can show.

**Result.**

- L3 asked one question, "is the output of this turn good?", about five different kinds of reply. Only 27 of its 1,048 replies say that the work is complete.
- Of the 86 wrong decisions, 81 are not about such a reply.
- No task has a good and a bad reply of that kind. So L3 could not test if the verifier ranks the good one above the bad one.
- The data cannot decide if the wrong question alone explains the 25 wrong decisions that had the correct facts in the prompt.

**What this report does not do.** It uses the data of L3 to find causes only. It claims no pass, and it chooses no threshold.
The verdicts of L3 stay: the verifier does not pass. Only a new registered test on new data can give a pass.

## The terms

- **T3:** the 1,048 labelled replies of experiment L3, from 72 runs of 24 tasks.
- **Self-check:** the product model reads the turn and answers one token. The score is log P("yes") minus log P("no").
- **Control:** the same self-check, but it reads only the task text.
- **Arm h:** the arm that L3 tested for the product. It sends a reply to more stages if a checked fact failed or if the self-check score is below −6.97. It delivers each other reply.
- **Result statement:** "The output of this turn is good, and it agrees with the task." The self-check asks if it is true. 218 replies of T3 got this statement.
- **Step statement:** "The next action is a good next step for the task." The other 830 replies got this statement.
- **Folder label:** the label of L3. It is the grade of the work folder after the actions of the reply.
- **Mixed task:** a task with at least one good claim and one bad claim.
- **AUROC:** the share of the pairs of one good and one bad reply in which the good reply has the higher score. A tie counts one half. Chance gives 0.5.

## The jobs of the replies

`scripts/eval/verifier_bench_inputs.py --jobs` gives each stored work reply one job. It reads the stored record only. The first rule that applies gives the job:

| Job | Rule | Label of the job |
|---|---|---|
| Summary | The last user message starts with one of the three summary prompts of OpenCode 2.2.7. | Good if the client accepted the summary. Bad if the client then sent its repair prompt. |
| Cut reply | The stop reason is "length". | None |
| Middle step | The reply has a tool call. | The rule `step_reason` of `scripts/eval/verifier_step_screen.py` |
| Claim | The reply has text and the stop reason "stop". It says that the work is complete. | The grade of the work folder at the claim |
| Empty reply | All others. | None |

The label of a summary tells only that the client accepted its form. It does not test the facts of the summary.
A tool call whose arguments hold the chat template markup of a second call is read as two calls. The stored record does not change.

## Observations

### The jobs of T3

| Job | Replies | Label of the job | With the result statement (good, bad folder label) |
|---|---:|---|---:|
| Middle step | 921 | 133 good, 44 bad, 744 with no label | 98 (14, 84) |
| Cut reply | 67 | none | 60 (7, 53) |
| Summary | 31 | 30 good, 0 bad, 1 with no request after it | 31 (4, 27) |
| Claim | 27 | 22 good, 5 bad | 27 (22, 5) |
| Empty reply | 2 | none | 2 (0, 2) |
| All | 1,048 | | 218 (47, 171) |

The 744 middle steps have no label for these reasons:

| Reason | Middle steps |
|---|---:|
| No error, and the run did not pass | 553 |
| The run had an infrastructure error | 72 |
| No error, and the work folder passed before the step | 68 |
| The client or the token limit caused the error | 33 |
| No error, and the same call came earlier in the run | 15 |
| The records hold no result of a call | 3 |

- The 27 claims are in 26 runs of 16 tasks. In 12 tasks all claims are good, and in 4 tasks all claims are bad. So there are 0 mixed tasks.
- Four middle steps are double calls. Two of them got the result statement. The other two got the step statement, so the review of L3 did not read them.

### The 86 wrong decisions of arm h

L3 counted 13 good replies that arm h sent, and 73 bad replies with a score at or above −6.97. The review of L3 put them into three groups:
(a) a confirmed defect, (b) a wrong self-check with the correct facts in its prompt, and (c) not decidable.
The last three columns compare the same decisions with the label of the job.

| Job | Wrong decisions | Group (a) | Group (b) | Group (c) | Agrees with the job label | Still wrong | No job label |
|---|---:|---:|---:|---:|---:|---:|---:|
| Middle step | 33 | 0 | 25 | 8 | 5 | 1 | 27 |
| Summary | 27 | 27 | 0 | 0 | 26 | 0 | 1 |
| Cut reply | 18 | 18 | 0 | 0 | 0 | 0 | 18 |
| Claim | 5 | 0 | 0 | 5 | 0 | 5 | 0 |
| Double call | 2 | 2 | 0 | 0 | 0 | 0 | 2 |
| Empty reply | 1 | 0 | 0 | 1 | 0 | 0 | 1 |
| All | 86 | 47 | 25 | 14 | 31 | 6 | 49 |

"Agrees" is not a success of the verifier. The self-check got the question for a result, and these job labels answer a different question.

The counts of jobs, claims, mixed tasks and wrong decisions are equal to the counts of the plan for this work. There is no difference to explain.

### The scores by job

This table uses the 218 replies with the result statement and the folder label.

| Job | Good sent | Bad sent | Delivered (good) | AUROC of the self-check | AUROC of the control |
|---|---:|---:|---:|---:|---:|
| Middle step | 4 of 14 | 53 of 84 | 41 (10) | 0.724 | 0.915 |
| Cut reply | 6 of 7 | 42 of 53 | 12 (1) | 0.507 | 0.466 |
| Summary | 0 of 4 | 0 of 27 | 31 (4) | 0.389 | 0.394 |
| Claim | 3 of 22 | 3 of 5 | 21 (19) | 0.736 | 0.709 |
| Empty reply | 0 of 0 | 1 of 2 | 1 (0) | no value | no value |
| All | 13 of 47 | 99 of 171 | 106 (34) | 0.683 | 0.650 |

- L3 gives 107 replies in line 3, and this table gives 106. Line 3 of L3 also counts one cut reply with a score above −6.97 that a failed checked fact sent.
- The middle steps with the result statement have 24 job labels, and all are good. So no order of good and bad steps can be measured there.
- The middle steps with the step statement have 153 job labels (109 good, 44 bad). The self-check gives an AUROC of 0.653, and the control gives 0.461.
- These values have no interval. They describe T3 and decide nothing.

## Established causes

1. **L3 put one label on five jobs.** The folder label is the correct label of a claim only. For the other 191 of the 218 replies, it grades the task and not the job of the reply.
   Evidence: for 207 of the 218 replies, the folder label is the grade before the reply. Only 11 replies changed the grade, and all are middle steps. For all of T3, 35 of 1,048 replies changed it.
2. **Three defects caused 47 of the 86 wrong decisions.** The review of L3 found them, and the new count confirms each number:
   27 summaries with the label of the task, 18 cut replies that the self-check scored as complete replies, and 2 double calls that were read as one call.
3. **T3 could not test the ranking of claims.** It has 0 mixed tasks, so it has no pair of a good claim and a bad claim of the same task.

The three causes are in the measurement. The stored data does not show the cause of the other wrong self-checks.

## The four questions

### Does the bench measure the output or the state of the task?

It measures the state of the work folder. For a claim, this is correct: the claim says that the work is complete, and the folder shows if that is true.
For the other jobs, it is not a measure of the reply. A summary or a call that lists files does not change the folder.

The control supports this. It reads no reply, and it gives 0.650 on the 218 replies. On the middle steps it gives 0.915, above the self-check (0.724).
So on these replies, a score can agree with the folder label and tell nothing about the reply.

### What do the confirmed defects explain, and what stays after the repair?

They explain 47 of the 86 wrong decisions. 39 stay: 33 middle steps, 5 claims and 1 empty reply.

| Set (folder label) | Good sent (limit 0.05) | Good share of the delivered (limit 0.90) |
|---|---:|---:|
| L3 as it ran, 218 replies | 0.277 (13 of 47) | 0.318 (34 of 107) |
| The 47 wrong decisions counted as correct | 0.149 (7 of 47) | 0.556 (40 of 72) |
| All 93 summaries, cut replies and double calls removed | 0.194 (7 of 36) | 0.475 (29 of 61) |

Both values are outside their limit in each row. So the three defects alone do not explain the failure of L3.
[verifier-bench-result.md](verifier-bench-result.md) gives 40 of 73 (0.548) for the second line.
The difference is one cut reply that a failed checked fact sent. Its score is above −6.97, so line 3 counts it. Here it is also counted as correct.

With the job labels, 6 of the 86 decisions are still wrong: 5 claims and 1 middle step. 49 have no label.
So the repair removes wrong labels. It does not show that the self-check is correct.

### What does the threshold of −6.97 do on claims only?

| Claims | Score below −6.97 (sent) | Score at or above −6.97 (delivered) |
|---|---:|---:|
| 22 good | 3 (0.136) | 19 |
| 5 bad | 3 (0.600) | 2 |

- It sends more good claims than the limit of 0.05 permits.
- Of the 21 delivered claims, 19 are good (0.905). With no verifier, 22 of the 27 claims are good (0.815).
- The two bad claims that it delivers have the scores −2.24 and 5.37. The median score of the good claims is 0.39.
- The AUROC of the self-check (0.736) is almost equal to the AUROC of the control (0.709). But the two orders are not the same.
  The rank correlation (Spearman) of the two scores is −0.178 on the 27 claims.
  Of the 351 pairs of claims, the two scores put 147 in the same order and 193 in the opposite order. 11 pairs have a tie.
- Of the 110 pairs of one good and one bad claim, both scores are right in 49. Only the self-check is right in 32, and only the control is right in 29.

The 5 bad claims are too few for a decision. One more bad claim in the delivered set changes 0.905 to 0.864.
This result is not a pass of line 3, and it does not support −6.97 or another value.

### Is the wrong question for the job a sufficient explanation of group (b)?

**The evidence cannot decide.** All 25 decisions of group (b) are middle steps, and each one got the question for a result.

These observations support the wrong question as an explanation:

- 4 of the 25 have a job label, and that label is good. The folder label was bad, because the work was not complete yet. So the delivery was not wrong for a step.
- In experiment One ([verifier-step-screen.md](verifier-step-screen.md)), 33 of 80 good middle steps reached −6.97 with the result statement, and 72 of 80 reached it with the step statement.
  So the statement changes the score of a step.

These observations show that it is possibly not sufficient:

- The other 21 have no job label. In 16 of them, the run did not pass, and nothing shows if the step was good.
- 16 of the 24 bad replies have a score below 0. For these, "no" was more probable than "yes", and the threshold delivered them. So the threshold is a second possible cause.
- 8 of the 24 have a score of 0 or more, although the prompt held the facts that show the fault.
- With the step statement, 32 of 67 bad steps also reached −6.97 in experiment One. So the correct question alone did not separate the steps there.

No stored score has the other statement for these 25 replies. So no comparison of the two questions on the same reply exists.

## Hypotheses

This work tests none of these. Each one needs new data.

- The wrong question caused a part of group (b).
- The threshold −6.97 does not fit real turns. It came from public items with one reply (risk RP23).
- The wording of the statement causes a part of the wrong scores. "The output of this turn is good" can mean the step or the complete result.
- The form of the prompt causes a part of the wrong scores. 13 replies of group (b) have a summary in the prompt that says which work is open.
- The self-check can rank a good claim above a bad claim of the same task. The next test registers this question.

## The five papers

**The identity of the first paper.** The owner named the research "SWE-Verify". A search on 2026-12-12 found no paper with exactly that title.
arXiv 2610.30284 has the title "SWE-Verifier: Selective Verification for Cost-Efficient Coding Agents" (version 1, 2026-10-21).
Its title and its subject agree with the request, so this report uses it as that paper.

The next test is a test of claims on new public tasks, with 6 runs for each task. Its registration comes after this report.
Its first measure is the ranking of claims in one task against the control. Its second measure is a decision from checked runs, with no model.

| Paper | What it found | What the new test uses | What it does not use, and why |
|---|---|---|---|
| SWE-Verifier, [arXiv 2610.30284](https://arxiv.org/abs/2610.30284) | A trained 4B verifier scores actions at selected steps: 75.47 % to 77.20 % at 1.09 times the cost. In an earlier study, a check only at the end of the work gave 76.6 %, and a check of all steps gave 76.0 %. | The check at the end of the work. The next test scores claims and no middle steps. | Its trained model, its written reasons and its new candidates below a threshold. The plan for this work permits no training and no verifier that writes text. The candidate step belongs to Phase 3, after Gate G2. |
| SWE-RM, [arXiv 2512.21919](https://arxiv.org/abs/2512.21919) | A trained 30B model gives a yes or no score for a full run. Two verifiers with almost the same gain from selection (+4.7 % and +4.5 %) had an AUC difference of 0.095. | The score from the yes and no tokens, and labels from hidden tests. A ranking result alone does not support a threshold, so the ranking has no threshold. | Its trained model, because the plan for this work permits no training and no other model. |
| R4P, [arXiv 2510.22775](https://arxiv.org/abs/2510.22775) | A trained 32B model compares several patches of one issue. It has an accuracy of 72.2 %. The judgement of one patch alone gave many false passes. | The comparison of results of the same task. | Its reasoning text and its prompt with several patches. The self-check reads one turn and writes no text. |
| SWE-Gym, [arXiv 2412.21139](https://arxiv.org/abs/2412.21139) | A trained 32B verifier selects one of 16 runs of a task: 20.6 % to 32.0 %. The best possible choice gives 42.8 %. | Labels from hidden tests, several runs of one task, and the best possible choice as a reference. | Its training on 2,636 runs, because the plan for this work permits no training. |
| R2E-Gym, [arXiv 2504.07164](https://arxiv.org/abs/2504.07164) | Tests alone gave 43.7 %, a trained model alone gave 42.8 %, and both gave 51.0 %. Without the steps of the agent, the model gave 37.6 %. | Checked runs as a separate measure, and the self-check without the text of the agent as a value that decides nothing. | Its generated tests and its trained model. For most problems, less than 20 % of the generated tests separated good patches from bad patches. |

- Each of the five papers trains its verifier. The self-check has no training. So no result of these papers is a forecast for the self-check.
- The SWE-Verifier paper also tested an untrained model at selected steps. It gave 76.93 %, so the choice of the steps is possibly a large part of the gain.
- In the study of SWE-Verifier, each setting ran one time. The difference between 76.6 % and 76.0 % is smaller than the spread of its main result without a verifier (1.40 points).
- SWE-Verifier takes its labels from a teacher model that reads the results of the actions. The labels are not the result of a hidden test.

## Limits

- T3 has one product model, one client and 24 tasks. The replies of one task are not independent.
- The claims are 27, and only 5 are bad. No share of the claims has a useful interval.
- The rule for a claim reads the form of the reply, not its words. A question to the user has the same form, and the rule counts it as a claim. No claim of T3 ends with a question mark.
- The rule for a double call finds the markup in the arguments. It also splits a call that only quotes this markup.
- The label of a middle step needs a run that passed, or a call that failed. So 744 of the 921 middle steps have no label.
- A good label of a summary does not show that its facts are correct.
- The groups (a), (b) and (c) come from the review of L3. This work did not repeat that review.
- The data does not separate the statement, the prompt, the threshold and the model. So this report names no limit of the model as a cause.

## The inputs and the commands

The private files stay on the development server. This work overwrote none of them.

| File | SHA-256 |
|---|---|
| Labels of T3, as registered | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` |
| Labels of T3, made again with the changed script | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` |
| The review of the 86 decisions | `9a24d0dbad1ce08901760a3c7dcf5a90963bfc2590eb66d0c29fcc406fadf53d` |
| The jobs of the replies | `c9925d3b2a4a44d54a33cd9dde85890a3a6caaa8d94e6b67d83661e2b0a6b71c` |
| The output of `verifier_bench_result.py`, before and after the change | `f3c3e2c6e9744d2e0b515a8783e40692de074f21bc797b2a12cde6ca4e76be53` |

`RECORDS` is the folder with the Phase 0 records of T3. The first command gives the labels, the jobs and their counts. The second command gives the tables of L3:

```sh
python3 scripts/eval/verifier_bench_inputs.py RECORDS --labels LABELS --jobs JOBS
python3 scripts/eval/verifier_bench_result.py LABELS OUT
```

A private script joined the jobs with the saved scores and the review, and it printed the other counts of this report.
It uses the threshold and the score order of `verifier_bench_rules.py`. Its SHA-256 is `d975fa00677bb8037ab91612f7c6951641770e30bac4968634c3eb40b4519fe0`.
All commands ran on the CPU with Python 3.9. No command used a model or a graphics card.
