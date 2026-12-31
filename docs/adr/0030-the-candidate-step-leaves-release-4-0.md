# ADR 0030: The candidate step leaves release 4.0

Status: Accepted 2026-12, narrowed by 0031 and 0032 (2026-12). RFC: #1911

## Context
[ADR 0017](0017-one-turn-is-one-v3-run.md) makes each turn of the client one run of the V3 pipeline.
The pipeline makes several candidates for a code change and selects one. This part is the candidate step.
Its switch in the endpoint was `Candidates`, with the setting `ATLAS_CANDIDATES`. It was off by default.

The measurements of the candidate step gave these results:

- It rarely gave a better answer than the first reply of the model.
- No selection method passed its registered rule.
- The estimate of completed tasks for each hour of the graphics card falls with the step on.

The [pipeline inventory](../reports/4.0/pipeline-inventory.md) links the result of each test.
Before the release, a mechanism is on or its code is deleted.
Rule 8 of ADR 0017 says that only the project owner decides the removal of a stage.

## Decision
1. **Isaac, the project owner, decided on 2026-12-24 that the candidate step leaves release 4.0.**
   The step leaves without a live round.
2. **The decision is not proof that candidates can never help.** It is a decision about release 4.0.
3. **Candidate generation stays eligible for later research.** This applies in particular to selection
   by execution, and to other methods that need less computation.
4. **The tag `research/4.0/candidate-step` holds the code.** It points to the last commit of `dev` with
   the working code and its tests.
5. **These stages leave with the step**, because only the step uses them: the probe, Budget Forcing,
   the early exit, the number of candidates, PlanSearch, DivSampling and the selection.
6. **The repair stays.** After a failed check of the client, the endpoint sends the code change to
   PR-CoT repair or to the Refinement Loop. The setting `ATLAS_EVIDENCE_CHAIN` switches the repair on.

This record narrows ADR 0017. A turn with no failed check has no run of the V3 pipeline. Rule 1 of
ADR 0017 keeps the two repair stages and the parse check. When the V3 service fails, the endpoint
delivers the reply of the model.

The options that lost:

- **Keep the step in the release, with its switch off.** The release then holds code that no
  measurement supports, and each change must keep it correct.
- **A live round before the decision.** The stored results show few cases where the step can help.
- **Delete the code without a tag.** Later research must then search for the last working version.

[Request for comment #1911](https://github.com/inferstep/ATLAS/issues/1911)

## Consequences
- The settings `ATLAS_CANDIDATES` and `ATLAS_V3_CANDIDATES` have no effect. ATLAS gives a warning for
  each one in `.env` and starts as before.
- `atlas serve` starts the V3 service only when `ATLAS_EVIDENCE_CHAIN` is true.
- The endpoint loses the step first. The V3 service loses the stages of decision 5 in a second pull
  request.
- The reports of the earlier tests keep their results.
- The text checks of the final reply (`TextGates`) leave release 4.0 by the same decision of Isaac.
  Their final rules matched 0 of 1,128 stored final replies. The tag `research/4.0/text-gates` holds
  their code.
