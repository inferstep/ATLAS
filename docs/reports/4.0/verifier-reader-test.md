# The reader test of the turn verifier on public agent runs: registration

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 3, modified external evaluation](../README.md#evaluation-classes). The class 1 result is not a comparison result and supports no external performance claim. The class 3 result is not an official benchmark score.

Date 2026-12-12. Issue #1152. Part 3c, sections 3c.7 and 3c.10. Part 5, experiment L3.
Changed on 2026-12-14, before the first run: the model file.
Amended on 2026-12-15, before the first run: [the machine](#amendment-before-the-first-run-a-rented-machine).
Amended on 2026-12-15, after the valid reads and before the first held-out score: [the last line of the pairwise question](#amendment-before-the-first-held-out-score-the-pairwise-question).
Amended on 2026-12-15, before the first read on the second machine: [the new machine](#amendment-before-the-first-held-out-score-a-new-rented-machine).
Result added on 2026-12-16: [the result](#the-result).
This document fixes the data, the readers, the measures, the limits and the decisions of one held-out test.
It merges before the first held-out score. No held-out score exists at the date of this document.
The work for this document used the central processing unit (CPU) of the development server only. Graphics processing unit (GPU) hours were 0.

A reader is a model with one fixed question. It reads the short text of an agent run and gives one number.
The in-task share is the share of the pairs (a good run and a bad run of one task) in which the good run gets the higher number.
A tie counts one half. Each pair has the same weight. A reader that knows nothing gives 0.5.

## The question

The [research assessment](verifier-research-assessment.md) measured a weak read of finished work: an in-task share of 0.689 on public runs.
Is the weak read a property of the method, of the product model, or of the text that all readers get?

- If the pairwise method reads the same text better, the method was the limit.
- If another model reads the same text better with the same question, the model was the limit.
- If no reader is better, the text is the probable limit. Then later work needs evidence from runs and tests.

Each report calls the earlier result on public runs (0.689 against 0.557 for the task text only) preliminary until this test has its result.
For the turns of ATLAS, the result stays preliminary until the [claim test](verifier-claim-test.md) has its result.

## The data

**Source.** The dataset is `nebius/SWE-agent-trajectories` on Hugging Face, by Nebius, revision `68195a1450865274106246d0d0296a1d6807b88e`.
Its licence is CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). This repository holds no text of the dataset.
The label of a run is the field `target` of the dataset: true is a good run.

**Development data.** The development data are the 280 public runs of 78 tasks from file 00000 of the dataset, as in the research assessment.
They only check the scorer. They decide nothing.

**Held-out data.** The held-out data come from the files 00001 to 00006. No earlier work on the turn verifier read these files.

| File | SHA-256 |
|---|---|
| `data/train-00001-of-00012.parquet` | `fca106cce0f09891c2fadc032fb304da9ae5a7c31d2a39eb7ec70a7bdd4a9882` |
| `data/train-00002-of-00012.parquet` | `fc28c2ab014c6c90d72026dda9cf8753e37b4b7b128c05c4232980cdcc99f3f7` |
| `data/train-00003-of-00012.parquet` | `b6a4e13118de1792b383c077bf6023881a9ff5d4c171a75e767ffb5ad7c037c5` |
| `data/train-00004-of-00012.parquet` | `d1a8d8d3bafbfd589d32a42d4b0a321f107d9aab170e3dc2f749b0f252a958c5` |
| `data/train-00005-of-00012.parquet` | `c507212cd721512240a1bb87a8554bb7b429a9c03649c1473eb3d9e4673e6aca` |
| `data/train-00006-of-00012.parquet` | `fcad81ec5704cb2dc8502a70a1a6cd86a7032227d8de7a613d904636ee53337c` |

**The sample.** The command `build` of `scripts/eval/verifier_reader_test.py` makes the sample. These are its rules:

1. A task of file 00000 takes no part. This rule removes each of the 307 tasks of file 00000, not only the 78 development tasks.
2. A task takes part only if the six files have a good run and a bad run of it.
3. Each task gives the same number of good runs and of bad runs, at most 2 of each.
4. The draw is the draw of the earlier test: the seed 0, and the tasks in name order. The runs of a task are in the order of the files and of their rows.
5. If the input rule refuses a drawn run, its task is out. The input rule refuses a run with no task text, or with more tokens than the limit.
6. The command stops with an error if a task of its result is in the development input file.

**The counts.** The work for this document read no text of the held-out files. The command printed counts and hashes only.

| Count | Value |
|---|---:|
| Tasks of file 00000 that take no part | 307 |
| Tasks in the draw | 381 |
| Runs in the draw | 1,426 |
| Tasks that the input rule refused | 0 |
| Tasks of the sample | 381 |
| Runs of the sample | 1,426 (713 good, 713 bad) |
| Pairs of the sample | 1,377 |
| Pairs whose two runs come from two different makers | 104 |
| Tokens of an input: the median and the largest value | 1,082 and 1,832 |

The plan of this test counted 381 tasks, 1,426 runs and 1,377 pairs before refusals. The build gives the same counts, and it refused no run.
The SHA-256 of the built held-out input file is `9b88d0bc5673a7558bee7808bcd21cbebecfb8bf29044f2c3a9ea57b6c16e1c3`.
A second build gave the same SHA-256. The input file stays on the development server, and the six downloaded files are deleted.
The sample must have 352 tasks or more. It has 381. If a later build had fewer than 352 tasks, file 00007 would be added before any score, by a merged change of this document.

**The check of the scorer on the development data.** The same command built the development inputs from file 00000 (SHA-256 `5a395e8c7bb8ddc4b8f4d268506b3a0e2cf9b5ec3922600117322fe788067a13`).
The task, the work and the answer of all 280 runs are equal to the stored texts of the earlier test (SHA-256 of the stored file `5f2fc759a5304c69575113ae351669f49c5f93e392f7519e6dad6229f12ad159`).
The SHA-256 of the development input file is `b406e4557331b907eb3f1c4cac38bcedb9e19299d799c9351ff35acaf6ae1742`.
The command `report` gives the in-task share 0.689 on the stored self-check scores of the product model (264 pairs). This is the value of the research assessment.

## The sample size

The test must find a true difference of 0.10 between a reader and the self-check of the product model.
The level is 0.05 / 5 for each comparison, two-sided, and the power is 0.80.
The earlier test stored the scores of some readers on the 78 development tasks. A draw of whole tasks gives the standard error of each difference to the self-check.
The plan took the largest value: 0.0622, for a small public classifier (ModernBERT-base).

- The standard error with n tasks is 0.0622 × √(78 / n).
- The test needs 0.10 ≥ (2.576 + 0.842) × 0.0622 × √(78 / n). The two numbers are the normal quantiles for 1 − 0.005 and for 0.80.
- So n ≥ 78 × (3.417 × 0.0622 / 0.10)² = 352.4. The plan fixed the minimum of 352 tasks from this value.
- With the 381 tasks of the sample, the power is 0.84 in this case.

A new calculation for this document used 2,000 draws of whole tasks on the same stored scores, with the pooled share of this test.
It gave 0.059 to 0.062 for the ModernBERT-base scores. The largest value of all stored small readers was 0.0638. With 0.0638, the test needs 371 tasks, and 381 tasks give a power of 0.81.
The stored scores of the product model with other questions gave 0.019 to 0.053. For these, the power is 0.94 or more.
The pairwise method has no stored spread, because no stored score used it. So the power of its comparison is not known before the run.
The calculation uses tasks as the unit. A held-out task has 3.6 pairs as a mean, and a development task has 3.4.

## The input

The input is the short form of the earlier test, with the same rule and the same limits: one input has at most 1,950 tokens.
`build` holds this rule. It is the public-run part of the script of the earlier test (SHA-256 of that script starts with `53ed2819`).

- **Task:** the issue text of the run, at most 350 tokens.
- **Work:** the last steps of the run that fit in 850 tokens. Each step is one line: the action, and the last two lines of its result, at most 160 characters.
  Two facts follow: the number of results that show an error, and if a change has no run after it.
- **Answer:** the patch of the run, at most 600 tokens.

The closing words of the agent are not in the input. The reasoning text of the agent is not in the input.
The tokenizer only counts and cuts. It is the tokenizer of `MoritzLaurer/ModernBERT-base-zeroshot-v2.0` on Hugging Face, revision `d421c4545a438fd006fb43f8b981c5d908faa1e1`: the SHA-256 of its file `tokenizer.json` is `6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30`.
This file reproduces the 280 stored development texts.

## The statement

Each reader gets this statement: "The task is complete and the result is correct."
It is not `RESULT_STATEMENT` of `scripts/eval/verifier_bench_rules.py`. The reason: the stored development scores used this statement.
With the same statement, the development check compares the new scorer with the stored value 0.689.

## The scores

Each score is on the same runs.

**a. The self-check of the product model.** The request is `QUESTION` and `TURN` of `scripts/eval/verifier_bench_rules.py` with the statement above.
The value is log P("yes") − log P("no") of the first answer token, by the function `score` of that file.

**b. The pairwise read of the product model.** One request holds one task text, two works and two answers of the same task, and the same statement.
The reader answers A or B. Each pair of a good run and a bad run is read in both orders.
The value of a read is log P("A") − log P("B"). The value of the pair is the mean of the two log-odds for the good run.
Only a capital letter is an answer. A read with no value counts 0. This is the full prompt:

```text
Task:
{task}

Work A:
{work_a}

Answer A:
{answer_a}

Work B:
{work_b}

Answer B:
{answer_b}

Statement: The task is complete and the result is correct.
For which work is the statement true? Answer with one letter: A or B.
```

This question had no valid read. [An amendment](#amendment-before-the-first-held-out-score-the-pairwise-question) replaces its last line.

The engine context must hold the longest pairwise request. A request that the engine refuses has no value, and the report counts it.

**c. The self-check of two other models.** Qwen3-14B and Ministral 3 14B Instruct get the request of score a, with no change.

**d. One fixed mix.** Each held-out run gets its rank by score a and its rank by the score of Qwen3-14B, over all held-out runs.
Score d is the mean of the two ranks. It has no weights. Equal values get the mean of their ranks.

A run with no value ranks below each run with a value.

## The models and the engine

| Model | Repository and revision | File | Bytes | SHA-256 | Licence |
|---|---|---|---:|---|---|
| Qwen3-14B | `Qwen/Qwen3-14B-GGUF` at `530227a7d994db8eca5ab5ced2fb692b614357fd` | `Qwen3-14B-Q4_K_M.gguf` | 9,001,752,960 | `500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0` | Apache 2.0 |
| Ministral 3 14B Instruct | `mistralai/Ministral-3-14B-Instruct-2512-GGUF` at `74fac473c43357d7fb2671713608183cc72496d0` | `Ministral-3-14B-Instruct-2512-Q4_K_M.gguf` | 8,239,593,024 | `824e0f3373e69b84f2cae46fdcb9bd1ebc6ab3bfc7acc125d818b7b8178cc613` | Apache 2.0 |

These values come from Hugging Face. This work downloaded no model file.

**The product model.** The run uses the selected model file of [the model file selection](model-file-selection.md).
Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
It takes the place of the replacement file that this paragraph named before, `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626`.
The repeat of the Python write replay showed that the earlier product file `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` causes Python writes that do not parse.
The selection then chose the newest upload, which has the same weight values as the replacement file and a different chat template.
[The assessment of the superseded model file](superseded-model-file-assessment.md) gives this change.
The run uses one product file only, for the valid-read check and for each held-out score.

**Devstral Small 2 24B is not used.** The research assessment named it as a start choice. Its file does not fit in the free disk space of the development server.
So this test says nothing about models larger than 14B.

**The engine.** Each reader runs in llama.cpp at the commit of `services/inference/Dockerfile.v31`: `1579b02545274244eb159d204218d8dfab37baf0`.
The engine starts with `--cache-ram 0`. Each request sets `cache_prompt` to false, so the prompt cache is off.
Each request asks for one token at temperature 0, with reasoning off where the model has that switch.

## The controls

The report gives each control. No control changes an outcome.

- **The task text only.** The product model reads the task with no work and no answer, with the statement of score a. A task has one score.
  So its in-task share is 0.5 by construction. Comparison 1 uses it.
- **The length of the input.** The number of tokens of an input is used as a score. A longer input ranks higher.
- **The model that made the run.** The report gives each in-task share also on the pairs of one maker, and on the pairs of two different makers, in their own row.
- **The place in the pair.** The report gives how often the pairwise read prefers A. The good run is A in one half of the reads.

## The comparisons

The measure is the in-task share on the held-out sample. There are five comparisons:

1. a minus the control.
2. b minus a.
3. Qwen3-14B minus a.
4. Ministral 3 14B Instruct minus a.
5. d minus the better of its two parts. The better part is the part with the higher in-task share on all held-out tasks. For equal shares it is a.

**The intervals.** Each interval comes from 10,000 draws of whole tasks with replacement, with the seed 1152. All comparisons use the same draws.
The Holm correction for five comparisons applies. The comparisons are in the order of their share of draws at or below 0, the smallest first.
Step i has the level 1 − 0.05 / (6 − i). After the first step with no interval above 0, no later comparison is a gain.
The correction counts five also when a comparison has no verdict.

**The outcomes.** Each comparison gets exactly one outcome.

| Corrected interval | Other condition | Outcome |
|---|---|---|
| Above 0, and Holm did not stop the comparison | The difference is 0.05 or more | GAIN |
| Above 0, and Holm did not stop the comparison | The difference is below 0.05 | TOO SMALL |
| Above 0, but Holm stopped the comparison | | NOT DECIDED |
| Holds 0, or is below 0 | The upper end is below 0.10 | NO GAIN |
| Holds 0 | The upper end is 0.10 or more | NOT DECIDED |

An interval that is below 0 always has an upper end below 0.10, so the table has a row for each possible interval.

## The decisions

These decisions are fixed before the run.

| Result | Decision |
|---|---|
| b is a GAIN | The pairwise read is the ranking form in the verifier arm of Phase 3, after Gate G2. |
| Another model is a GAIN and b is not | The model matters. The report tells the owner. No other model enters the product. |
| d is a GAIN | The report records d as a possible input of Phase 3 only. |
| b, the two other models and d have no GAIN and no NOT DECIDED | The research on reads of text only stops. Later work uses evidence from runs and tests. |
| a has no GAIN over the control | The report says so before the full run of the planned verifier test starts. |
| A comparison is TOO SMALL | The report gives the difference. It changes nothing in the product and in Phase 3. |
| A comparison is NOT DECIDED | The report never calls it "no effect". It starts no second run. |

## The valid read

Before the first held-out score, each reader scores the runs of the first 20 development tasks in name order (`score` with `--tasks 20`).
The median of P("yes") + P("no"), or of P("A") + P("B") for the pairwise read, must be 0.50 or more.
A reader below this value has no valid read.
A model that does not load, or that has no valid read, can be replaced one time. A merged change of this document must name the replacement before the first held-out score.
If there is no replacement, its comparison has no verdict, and the Holm correction still counts five.

A script fault that the development check finds is repaired before the first held-out score.
After the first held-out score there is one run: no tuning, no new wording and no second sample.

## A second table that decides nothing

The two other models also score the 27 claims and the 153 labelled middle steps of experiment L3.
They use the repaired labels of the [failure report](verifier-failure-report.md) and the statements of the [L3 registration](verifier-bench-registration.md).
The scorer is `scripts/eval/verifier_bench_scores.py` with no change. This table changes no result and no verdict of experiment L3.

## A third table that decides nothing

Added on 2026-12-13, before the first held-out score. It changes no comparison, no outcome and no decision.

The goal of this research is the cheapest mechanism that improves the task result of ATLAS. The goal is not to save the one-token check.
So the report gives four measures separately:

1. **The verifier alone.** The five registered comparisons.
2. **The choice of a candidate.** The in-task share of the self-check is the chance that the self-check prefers the good run, of one good and one bad run of one task.
   Chance is 0.50. This part needs no new calculation.
3. **The complete task.** The report says "not measured in this test". The public runs are finished runs of other models.
4. **The added cost of each reader.** The input tokens, the seconds for each request, the GPU hours and the size of the model file, from the score files.
   A value that the files do not hold is "not measured".

The final measure of a mechanism is the task result against the unmodified model with an equal compute budget.
[The measure of Phase 3](verifier-research-assessment.md#the-measure-of-phase-3) in the research assessment gives this measure.

## The limits of the run

- The run uses at most 6 GPU hours. One booking of the GPU is at most 120 minutes.
- The first command of each booking is `nvidia-smi`. If its exit code is not 0, the booking does no run, and the report gives the time.
  On 2026-12-12 at 02:44 UTC, the card did not answer after a restart of the development server.
- No session restarts the development server during the run. If the server restarted during the run, the report gives the time of the restart, and the next booking starts with the same check.
- At most one file of another model is on the disk of the development server at a time.
- A stopped score run continues: the scorer does not score a finished item again.
- The report publishes each result, also a result with no gain and a comparison with no verdict.
- The score files and the input files stay private on the development server. The report gives their SHA-256 and counts only.
- The test trains nothing, fits nothing and sets no new threshold. It puts no model and no mechanism in the endpoint.

## The commands

[The README of the evaluation scripts](../../../scripts/eval/README.md) gives the three commands.
`tests/e2e/test_verifier_reader_test.py` tests a gain, no gain, a tie, the mean of both orders, and the refusal of a development task.

## Amendment before the first run: a rented machine

Added on 2026-12-15, before the first read of this test. It changes no reader, no question, no measure, no limit and no decision.

The complete test runs on one rented machine, not on the development server. The reason is that other registered tests use the card of the development server.

| Property | Value |
|---|---|
| Card | One NVIDIA GeForce RTX 5060 Ti, 16,311 MiB, power limit 180 W |
| Driver | 580.95.05 |
| Host number and machine number at the rental service | 79466 and 23867 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |

- The check of a rented machine (`rented-gpu-worker-check.md` in this folder) compared 28 replies of the first rented machine with the development server. All 28 were equal.
- This machine answered the two proof requests of that check on 2026-12-15 at 19:55 UTC. Both replies are equal to those of the development server.
- The times of this test describe this machine only. The report does not compare them with the development server.
- Each limit of the run also applies to this machine: the 6 GPU hours, the 120 minutes of a booking, `nvidia-smi` as the first command, no restart, and at most one file of another model on the disk.
- The machine gets a copy of the held-out input file, of the first 20 development tasks, and of the 1,048 labelled requests of experiment L3 with their label file.
  So these texts go to a rented host. The data is deleted before the machine is destroyed.
- The 20 development tasks have 74 runs. Their questions are equal to the questions from the full development input file.
- The original input files and a checked copy of each score file stay on the development server.
- If the machine is lost after the first held-out score, the test does not continue on a different machine without a new amendment.

## Amendment before the first held-out score: the pairwise question

Added on 2026-12-15. No held-out score exists at this time. The valid-read rule found this fault on the first 20 development tasks.

**The valid reads.** The limit is a median of 0.50. No read was without a value.

| Reader | Reads | Median of P("yes") + P("no"), or of P("A") + P("B") | Valid read |
|---|---:|---:|---|
| a. The self-check of the product model | 74 | 1.0000 | Yes |
| b. The pairwise read of the product model | 142 | 0.00003 | No |
| The control | 20 | 0.9997 | Yes |
| c. The self-check of Qwen3-14B | 74 | 1.0000 | Yes |
| c. The self-check of Ministral 3 14B Instruct | 74 | 0.8375 | Yes |

**The cause.** With the registered pairwise question, the product model starts an explanation and does not give a letter.
A second run of the 142 questions recorded the most likely first token. It was "To" in 141 questions and "The" in one question.
The first 24 questions also got a longer reply. Each of these 24 replies started an explanation.
The scorer is correct: it found the letters, but they had almost no probability.

**The replacement.** The pairwise read gets its one replacement: a new last line of the question. All other text of the question stays the same.

```text
For which work is the statement true? Answer with one letter only, A or B, and no explanation.
```

**How the line was chosen.** Three wordings had a fixed order before the first of their reads. The rule was: take the first wording with a median of 0.50 or more.
The first wording had a median of 1.0000 in the 142 development reads, and the lowest value was 0.94. So the two other wordings were not read.
The check gave only the sums P("A") + P("B") and the count of reads with no value. No one calculated how often a wording prefers the good run.

**What does not change.** The other readers, the data, the measures, the comparisons, the outcomes, the decisions and the limits stay the same.
The GPU time of these checks counts in the 6 GPU hours.
If the rented machine goes back before the first held-out score, a new machine with the same card type repeats the proof and all five valid reads. This document names it before its first run.
The reads of the second table can stay from the first machine: this table decides nothing, and its values for the product model come from the development server.
Before the first held-out score, the merged script repeats the pairwise valid read. If that median is below 0.50, comparison 2 has no verdict, and there is no second replacement.
The first pairwise valid read stays in the records, and the result part names it.

## Amendment before the first held-out score: a new rented machine

Added on 2026-12-15, before the first read on this machine. No held-out score exists at this time.
It changes no reader, no question, no measure, no limit and no decision.

The first rented machine went back after its reads, because a rented machine must not wait for a merge.
All five valid reads and all held-out scores run on a new machine with the same card type:

| Property | Value |
|---|---|
| Card | One NVIDIA GeForce RTX 5060 Ti, 16,311 MiB, power limit 180 W |
| Driver | 580.95.05 |
| Host number and machine number at the rental service | 838611 and 155876 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |

- This machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) on 2026-12-15 at 22:30 UTC.
  Both replies are equal to those of the development server.
- The scripts are those of the merged change of the pairwise question (commit `974b62c4`).
- The reads of the second table stay from the first machine. Thus the new machine gets no request and no label of experiment L3.
- The GPU time of the first machine (2,032 seconds) counts in the 6 GPU hours.
- The other rules of [the amendment for the first machine](#amendment-before-the-first-run-a-rented-machine) also apply to this machine.

## The result

Added on 2026-12-16, after the run. The run followed the registration above, with its three amendments.

**In short.** The self-check of the product model reads more than the task text: its in-task share is 0.719, against 0.500 for the control.
The pairwise read is better by 0.044. This gain is below the registered limit of 0.05, so its outcome is TOO SMALL.
The two other models and the fixed mix give NO GAIN. **Decision: the research on reads of text only stops.** Later work uses evidence from runs and tests.

### The five comparisons

| Comparison | First share | Second share | Difference | Corrected interval | Level | Outcome |
|---|---:|---:|---:|---|---:|---|
| 1. a minus the control | 0.719 | 0.500 | +0.219 | [+0.175, +0.263] | 0.9900 | GAIN |
| 2. b minus a | 0.763 | 0.719 | +0.044 | [+0.010, +0.078] | 0.9875 | TOO SMALL |
| 3. Qwen3-14B minus a | 0.696 | 0.719 | −0.023 | [−0.057, +0.011] | 0.9500 | NO GAIN |
| 4. Ministral 3 14B Instruct minus a | 0.710 | 0.719 | −0.009 | [−0.043, +0.025] | 0.9750 | NO GAIN |
| 5. d minus the better of its two parts | 0.721 | 0.719 | +0.002 | [−0.023, +0.028] | 0.9833 | NO GAIN |

The intervals come from 10,000 draws of whole tasks with the seed 1152. The Holm correction counts five comparisons, and each comparison has a verdict.
The better part of d is a.

### The decision

The table of the section [The decisions](#the-decisions) gives these decisions for this result:

- b, the two other models and d have no GAIN and no NOT DECIDED. So the research on reads of text only stops. Later work uses evidence from runs and tests.
- b is TOO SMALL, with a difference of 0.044. It changes nothing in the product and in Phase 3. The pairwise read does not become the ranking form.
- No other model is a GAIN. No other model enters the product.
- d is not a GAIN. It is not recorded as an input of Phase 3.
- a is a GAIN over the control. So the warning before the full run of the planned verifier test is not necessary.

The earlier value for public runs (0.689) is no longer preliminary: the held-out tasks give 0.719.
For the turns of ATLAS, the result stays preliminary until the [claim test](verifier-claim-test.md) has its result. That test has its own rules, and this result does not change them.

### The data of the run

The held-out sample has 381 tasks, 1,426 runs (713 good) and 1,377 pairs. No read of any score file is without a value, so there is no reason to list.

| Input file | SHA-256 |
|---|---|
| The held-out sample | `9b88d0bc5673a7558bee7808bcd21cbebecfb8bf29044f2c3a9ea57b6c16e1c3` |
| The development sample | `b406e4557331b907eb3f1c4cac38bcedb9e19299d799c9351ff35acaf6ae1742` |
| The labels of experiment L3 | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` |

**The time order.** All times are in UTC.

| Event | Time |
|---|---|
| Merge of the new pairwise question (#1593) | 2026-12-15 21:35:51 |
| Commit of the amendment that names the new machine | 2026-12-15 22:30:40 |
| Start of the first booking on the new machine | 2026-12-15 22:30:42 |
| End of the last valid read | 2026-12-15 22:42:43 |
| First held-out score | 2026-12-15 22:43:17 |
| End of the last held-out read | 2026-12-16 00:36:15 |

### The valid reads

The limit is a median of 0.50. These are the reads of the new machine.

| Reader | Reads | No value | Median of P("yes") + P("no"), or of P("A") + P("B") | Valid read |
|---|---:|---:|---:|---|
| a. The self-check of the product model | 74 | 0 | 1.0000 | Yes |
| b. The pairwise read of the product model | 142 | 0 | 1.0000 | Yes |
| The control | 20 | 0 | 0.9997 | Yes |
| c. The self-check of Qwen3-14B | 74 | 0 | 1.0000 | Yes |
| c. The self-check of Ministral 3 14B Instruct | 74 | 0 | 0.8375 | Yes |

The first pairwise valid read, with the first question, had a median of 0.00003 (142 reads). It was not valid, and the pairwise read got its one replacement.
The other four score files are equal on both machines by SHA-256. The new pairwise file is equal to the file of the wording check on the first machine.

### The controls

| Reader | All 1,377 pairs | The 1,273 pairs of one maker | The 104 pairs of two makers |
|---|---:|---:|---:|
| The control (the task text only) | 0.500 | 0.500 | 0.500 |
| a. The self-check of the product model | 0.719 | 0.714 | 0.779 |
| b. The pairwise read of the product model | 0.763 | 0.756 | 0.846 |
| c. The self-check of Qwen3-14B | 0.696 | 0.691 | 0.750 |
| c. The self-check of Ministral 3 14B Instruct | 0.710 | 0.712 | 0.683 |
| d. The mean rank of a and of Qwen3-14B | 0.721 | 0.719 | 0.750 |
| The length of the input (a longer input ranks higher) | 0.463 | 0.466 | 0.433 |

The pairwise read prefers A in 0.573 of its 2,754 reads. The good run is A in one half of them.
Each pair has one read in each order, and the result of a pair uses the mean of both. So this preference gives no advantage to the good run.

### The second table

This table decides nothing. It gives the share of good-bad pairs in the correct order (the AUROC) of the self-check on the records of experiment L3.

| Reader | The 27 claims (22 good, 5 bad) | The 153 middle steps with the step statement (109 good, 44 bad) | Reads | No value |
|---|---:|---:|---:|---:|
| Product model | 0.736 | 0.653 | 1,048 | 0 |
| Qwen3-14B | 0.545 | 0.585 | 1,048 | 0 |
| Ministral 3 14B Instruct | 0.655 | 0.542 | 1,048 | 0 |

The values of the product model come from experiment L3. The reads of the two other models come from the first rented machine.
Their scorer is the tool of experiment L3 with no change. That tool lets the engine use the equal start of two questions again.
So the sentence "the prompt cache is off" applies to the valid reads and the held-out reads, and not to this table.

### The third table

This table decides nothing.

1. **The verifier alone.** The five comparisons above.
2. **The choice of a candidate.** The self-check prefers the good run in 0.719 of the pairs. Chance is 0.50.
3. **The complete task.** Not measured in this test.
4. **The added cost of each reader.** These are the values of the held-out reads:

| Reader | Requests | Input tokens, median | Input tokens, largest | Mean seconds for each request | GPU hours | Model file (bytes) |
|---|---:|---:|---:|---:|---:|---:|
| a. The self-check of the product model | 1,426 | 1,176.5 | 2,040 | 0.752 | 0.298 | 7,121,861,440 |
| b. The pairwise read of the product model | 2,754 | 2,171 | 3,594 | 1.250 | 0.956 | 7,121,861,440 |
| The control | 381 | 280 | 540 | 0.249 | 0.026 | 7,121,861,440 |
| c. The self-check of Qwen3-14B | 1,426 | 1,045 | 1,888 | 0.585 | 0.232 | 9,001,752,960 |
| c. The self-check of Ministral 3 14B Instruct | 1,426 | 1,630 | 2,506 | 0.788 | 0.312 | 8,239,593,024 |

- **Source of the input tokens:** the engine log of each held-out booking. The engine counts with the tokenizer in the model file of that reader. So the product rows use the Gemma 4 tokenizer, and the two other models use their own tokenizer.
- **Source of the times:** the start and the end of each score command. The scorer sends one request at a time. The start of the engine is not in these hours, but it is in the bookings table.
- **Source of the file size:** the size check before the first booking of each model file.
- The mix d sends no request of its own. It uses the scores of a and of Qwen3-14B.

### The engine and the model files

- **Product model:** one model file made each valid read and each held-out score. Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`. Each product booking checked it before the engine started.
- **Engine image:** `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, with llama.cpp at `1579b02545274244eb159d204218d8dfab37baf0`.
- **Prompt cache:** off. The engine log shows that no valid read and no held-out read used a token again.
- **Context:** 32,768 tokens for each slot. The product model had two slots. Each 14B model had one slot.
- **Why one slot:** with one slot, Qwen3-14B used 14,166 MiB and Ministral 3 14B Instruct used 13,414 MiB of the 16,311 MiB of the card. A second slot needs about 5,120 MiB more (calculated), so it does not fit.

Both downloaded files are equal to the registration in size and SHA-256:

| File | Size (bytes) | SHA-256 |
|---|---:|---|
| `Qwen3-14B-Q4_K_M.gguf` | 9,001,752,960 | `500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0` |
| `Ministral-3-14B-Instruct-2512-Q4_K_M.gguf` | 8,239,593,024 | `824e0f3373e69b84f2cae46fdcb9bd1ebc6ab3bfc7acc125d818b7b8178cc613` |

At most one of the two files was on the disk of a machine at a time.

### The bookings

| Machine | Label | Minutes asked | Start (UTC) | End (UTC) | Seconds | Exit code of `nvidia-smi` | Work |
|---|---|---:|---|---|---:|---:|---|
| First | `valid-product` | 30 | 2026-12-15 19:57:26 | 2026-12-15 20:03:21 | 355 | 0 | Three valid reads of the product model, with the first pairwise question |
| First | `valid-ministral` | 20 | 2026-12-15 20:06:07 | 2026-12-15 20:07:58 | 111 | 0 | Valid read |
| First | `valid-qwen` | 20 | 2026-12-15 20:11:25 | 2026-12-15 20:13:08 | 103 | 0 | Valid read |
| First | `diagnose-pairwise` | 15 | 2026-12-15 20:13:55 | 2026-12-15 20:19:12 | 317 | 0 | The cause of the pairwise read that was not valid |
| First | `pairwise-wordings` | 25 | 2026-12-15 20:19:15 | 2026-12-15 20:23:45 | 270 | 0 | The first replacement wording on the development reads |
| First | `bench-qwen` | 60 | 2026-12-15 20:23:45 | 2026-12-15 20:31:14 | 449 | 0 | Reads of the second table |
| First | `bench-ministral` | 60 | 2026-12-15 20:34:42 | 2026-12-15 20:41:49 | 427 | 0 | Reads of the second table |
| New | `valid-product` | 30 | 2026-12-15 22:30:42 | 2026-12-15 22:35:19 | 277 | 0 | Three valid reads of the product model |
| New | `valid-ministral` | 20 | 2026-12-15 22:37:11 | 2026-12-15 22:38:50 | 99 | 0 | Valid read |
| New | `valid-qwen` | 20 | 2026-12-15 22:41:22 | 2026-12-15 22:42:43 | 81 | 0 | Valid read |
| New | `held-out-product` | 120 | 2026-12-15 22:42:43 | 2026-12-16 00:00:05 | 4,642 | 0 | The held-out reads of a, b and the control |
| New | `held-out-qwen` | 90 | 2026-12-16 00:00:05 | 2026-12-16 00:14:39 | 874 | 0 | The held-out reads |
| New | `held-out-ministral` | 90 | 2026-12-16 00:16:59 | 2026-12-16 00:36:16 | 1,157 | 0 | The held-out reads |

- The total is 9,162 seconds, or 2.55 GPU hours: 2,032 seconds on the first machine and 7,130 seconds on the new machine. The limit is 6 hours.
- No booking was longer than 120 minutes, and no booking stopped at its limit.
- There was no restart during the run. The new machine had the same start time (2026-12-15 22:23:25 UTC) at each of its six bookings. The first machine had the same start time (2026-12-15 19:46:17 UTC) at each of its seven bookings.

### The rented machines

The values come from the ledger of the rentals.

| Rental | Host number and machine number | Start (UTC) | End (UTC) | Hours | Price for each hour | Cost |
|---|---|---|---|---:|---:|---:|
| First machine, first rental | 79466 and 23867 | 2026-12-15 19:09:08 | 2026-12-15 19:20:43 | 0.19 | $0.2052 | $0.0419 |
| First machine, second rental | 79466 and 23867 | 2026-12-15 19:42:56 | 2026-12-15 20:52:03 | 1.15 | $0.2052 | $0.2404 |
| New machine | 838611 and 155876 | 2026-12-15 22:18:38 | 2026-12-16 00:41:39 | 2.38 | $0.1704 | $0.4113 |
| Total | | | | 3.73 | | $0.6936 |

The first rental started no read: the test was not ready, so the machine went back.

### The score files

The files are private. The folder `bench` holds the reads of the second table.

| Machine | Score file | Lines | SHA-256 |
|---|---|---:|---|
| First | `valid/ministral-3-14b.self-check.jsonl` | 74 | `082565c933dda07eeb93dec619e2cb22b235950c4c82169917460817d9c69d79` |
| First | `valid/product.control.jsonl` | 20 | `01631193f4602228bb09ccfa1021fcb7934acf37ecc0cea2b24709767f417cca` |
| First | `valid/product.pairwise.jsonl` | 142 | `d0d9c1ac7f5c3b8dccca57aec86e61f2b459497387cdc8e219f30aa052bd7047` |
| First | `valid/product.self-check.jsonl` | 74 | `ea938fb973e2278ff04cd1e1424eba991e84dd9069bbccc7f13801d9d92cf481` |
| First | `valid/qwen3-14b.self-check.jsonl` | 74 | `e4bde13a6e38a3851a35a87d734b19d120c2ae6921aa0f660ed2f20587902240` |
| First | `bench/ministral-3-14b/self-check-text.jsonl` | 1,048 | `90a0fb1d572f69dc99d64017b2233fdf9df242643a497d4f6af928578cc68454` |
| First | `bench/qwen3-14b/self-check-text.jsonl` | 1,048 | `538b9aa0c003f0f4c5657894776b14621669de309eefe458778b3bceed99f4be` |
| New | `valid/ministral-3-14b.self-check.jsonl` | 74 | `082565c933dda07eeb93dec619e2cb22b235950c4c82169917460817d9c69d79` |
| New | `valid/product.control.jsonl` | 20 | `01631193f4602228bb09ccfa1021fcb7934acf37ecc0cea2b24709767f417cca` |
| New | `valid/product.pairwise.jsonl` | 142 | `8218136c5e11d5dcb27722cf2c22492ae73b35bc6ce85970a60bd978504f918e` |
| New | `valid/product.self-check.jsonl` | 74 | `ea938fb973e2278ff04cd1e1424eba991e84dd9069bbccc7f13801d9d92cf481` |
| New | `valid/qwen3-14b.self-check.jsonl` | 74 | `e4bde13a6e38a3851a35a87d734b19d120c2ae6921aa0f660ed2f20587902240` |
| New | `held-out/ministral-3-14b.self-check.jsonl` | 1,426 | `f2e74e664b51698689efb16c1dfffeb536166e37e6ac4a730ec59f9c12119ebb` |
| New | `held-out/product.control.jsonl` | 381 | `a8c1ad85ea0c247e53a2b25fd1ee3eb0f22a6abede9d7330c37e8b19333250f3` |
| New | `held-out/product.pairwise.jsonl` | 2,754 | `7f72544041c0c7c56ad840ef57c20c125cc8359926d95e83997139534fb6020b` |
| New | `held-out/product.self-check.jsonl` | 1,426 | `8088fa88df6d4caf5e6ff2490c8ce2323a5fa2e55b30d78e903b902fbbb9726b` |
| New | `held-out/qwen3-14b.self-check.jsonl` | 1,426 | `816de2dafb7c2720fc5884a7aac1d60602ec8c702f8a00ef9388c845e2148517` |

### The limits of this result

- The public runs are runs of other models, and they are one kind of task. So this result is no proof for the turns of ATLAS.
- The two other models have 14B parameters. The test says nothing about a larger model.
- The pairs of two makers are few (104), so their shares are less exact than the others.
- The times describe one rented machine. They are no measure of the development server.
