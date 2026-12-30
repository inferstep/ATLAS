# ADR 0032: The two repair stages leave release 4.0

Status: Accepted 2026-12. RFC: #1992

## Context
The V3 service had two stages that repair code after a failed test:

- PR-CoT repair asks the model to examine the code from four views, and then to repair it.
- The Refinement Loop analyses the failures and asks for a new version, again and again.

Only the evidence chain started these stages. [ADR 0031](0031-the-evidence-chain-leaves-release-4-0.md) removed
the chain, so no product code calls the V3 service now.

The [registered round](../reports/4.0/integrated-round-evidence-chain.md#results) measured the stages only as a
part of the chain. The endpoint with the chain delivered 201 of 300 runs, and the endpoint without it delivered
198 of 300. The result is No difference. The gain of each stage alone is not measured.

Only the project owner removes a V3 stage ([ADR 0017](0017-one-turn-is-one-v3-run.md), rule 8, and
[ADR 0024](0024-a-mechanism-needs-a-measured-gain.md)). The project owner approved the removal of PR-CoT repair
and of the Refinement Loop by name on 2026-12-30.

## Decision
1. **PR-CoT repair and the Refinement Loop leave release 4.0.** The parts that only they use leave with them:
   the parse check of a repair, the failure analysis, the scoring, the stage records and the setting
   `ATLAS_V3_TELEMETRY_DIR`.
2. **The routes `/v3/generate` and `/internal/parse_check` leave too.** They get the reply of an unknown route.
3. **Two tags hold the code: `research/4.0/pr-cot` and `research/4.0/refinement`.** Both point to commit
   `ccfe715431af782be624864d69a67446f1a350a7`, the last commit of `dev` with the working code and its tests.
4. **The V3 service stays in the repository until a later change.** It makes a plan and it checks code with a
   parser. This record does not decide about these parts.
5. **The decision is not proof that a stage can never help.** A later test needs a new item, which restores the
   code from the tag and registers the test before the first run.

This record ends the part of [ADR 0026](0026-atlas-runs-no-code-of-the-model.md) about the parse check of a V3
candidate: decisions 3 to 5 and decision 7. ATLAS still runs no code of the model.

The options that lost:

- **Keep the stages in the service.** Each change must then keep correct a code path that no product code starts.
- **Measure each stage alone before the decision.** The round of the whole chain ran for 68.6 hours and did not
  show a gain.
- **Delete the code without a tag.** Later research must then search for the last working version.

[Request for comment #1992](https://github.com/inferstep/ATLAS/issues/1992)

## Consequences
- The behavior of the endpoint does not change, because it does not call the V3 service.
- A program that calls one of the two removed routes directly gets status 404.
- `ATLAS_V3_TELEMETRY_DIR` has no effect. ATLAS gives a warning for it in `.env` and starts as before.
- ATLAS does not delete the volume with the old stage records. The user can delete it by hand.
- The reports of the earlier tests keep their results.
