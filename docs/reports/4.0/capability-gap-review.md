# Capability gap before the proof run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2027-01-02.
This page asks why Level 1 does not deliver more, and which part of the gap a change of ATLAS can close.
It uses stored development records only. No model runs for this page.

## Rules

The rules, the script and its test are in one commit before the first count.
The script is [capability_gap_review.py](../../../scripts/research/capability_gap_review.py).
Its test is [test_capability_gap_review.py](../../../tests/e2e/test_capability_gap_review.py).
The script stops with an error when a total differs from the published results.

### What the author knew before the rules

The author knew these facts:

- all published totals of the two rounds: the delivered runs, the loss classes, the tokens and the GPU seconds;
- the pages on the [evidence round](evidence-chain-loss-classes.md), the [small-parts round](small-parts-loss-classes.md),
  the [context method round](context-method-loss-classes.md), [Level 1 against the bare engine](level-1-against-bare.md)
  and [Gate G3](gate-g3.md);
- the published form sums of the 43 changed pairs, and the last checks before a false claim in the evidence round;
- the code of masking and of form repair;
- the names and the sizes of the files in the stored records, the fields of the run rows, and a few log lines.

The author had read no transcript, no stored reading form and no hidden check before the rules.

### Terms

- **Evidence round**: the [integrated round of the evidence chain](integrated-round-evidence-chain.md), seeds 80 to 84, 60 tasks, 300 runs in each arm.
- **Small-parts round**: the [integrated round with the small parts](integrated-round-small-parts-results.md), seeds 88 to 91, 59 tasks, 236 runs in each arm. Seed 92 is partial and does not count.
- **`bare`**: the model server with no endpoint. **`level1`**: the endpoint with its product default settings.
- **`chain`**: Level 1 with the evidence chain. **`integrated`**: Level 1 with the nine small parts.
- **Delivered run**: a run with correct final work and a normal end. **Failed run**: each other run.
- **Claim**: a last reply of a turn with no tool call, after the client applied a change in that turn.
- **Last test**: the last shell test of a run that started at least one test case.
- **Task number**: the place of the task in the sorted task names of its round. The two rounds have separate numbers.
- **Pair**: the `level1` run and the `integrated` run of one task and one seed. In a **harmed** pair only `level1` delivers. In a **recovered** pair only `integrated` delivers.

### Classes

Each run gets the first loss class that fits. The order is the registered order of the two rounds:

1. error;
2. delivered;
3. correct work that a limit ended;
4. false claim: the client ended the run and the work is wrong;
5. limit on wrong work.

This page divides two classes:

- a false claim by the last test: passed, failed, not known, or no record;
- a limit on wrong work by an earlier claim: a claim before, or no claim.

The class tells how a run ended. It does not tell the cause.

### Overlap flags

One run can have many flags. A flag changes no class and no total.
The flags are: no claim, token limit, last test passed, last test failed, no test, no test after the last change,
cut reply, two or more cut replies in sequence, repeated call, repeated failure, client summary, masked client summary,
masking, return of cut reasoning, and form repair.
The endpoint log gives the flags for masking, masked client summary, return of cut reasoning and form repair. The requests give the others.

### Comparison of failed and delivered runs

A flag can be frequent in failed runs only because the task is hard.
So the script also compares failed and delivered `level1` runs of the same tasks.
Only a task with both outcomes counts. The script deals the outcomes of each task to its runs again, 2,000 times.
"Chance" is the share of these shuffles that are at least as far from the expected number.

- Chance below 0.05: the flag goes with failure beyond the task. This is still a correlation.
- Chance of 0.05 or more: not decided.
- Fifteen flags give about one value below 0.05 by chance alone. The page says so for each such value.

### Causes

A cause is established only by one of the two rules of the [context method page](context-method-loss-classes.md):

1. Runs from the same state, with and without only the named part, differ more than chance.
2. The record shows each step from the part to the failure, and the program and not the model made each step.

A different number of delivered runs, or a larger class, is not enough.

### Headroom

- **Theoretical headroom** of a class: all its runs. It is an upper limit and not a forecast.
- **Realistic headroom**: the runs of the class that a stored test of a remedy changed, as a rate with its interval.
  Without such a test the page says "not known".

### Reading samples

- **Both-failed pairs**: all pairs of the small-parts round that fail in both arms, with a false claim in one arm and a limit on wrong work in the other.
  The published class table gives 14 of them. The reading uses the fixed form of the [small-parts page](small-parts-loss-classes.md).
- **Verification sample**: for each round and each task, the `level1` run with the lowest seed that failed after its last test passed.
  Each run gets one answer: the tests missed the behavior, tested it wrongly, could not show it, or not decided.
  An existing reading of the same run counts first.
- **Challenge sample**: five harmed and five recovered pairs of the small-parts round. The script draws them with the seed 1711 from the pairs in the order of task number and seed.

A session that read hidden checks for this page writes no prompt text and chooses no task, seed or limit of a later test.
