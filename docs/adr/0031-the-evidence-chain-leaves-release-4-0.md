# ADR 0031: The evidence chain leaves release 4.0

Status: Accepted 2026-12, narrowed by 0032 (2026-12). RFC: #1988

## Context
The evidence chain is a part of the endpoint with one setting, `ATLAS_EVIDENCE_CHAIN`. It was off by default.
With the setting on, the endpoint did three things:

- It added a short block of facts about the changed files and the last test to a request.
- After a failed test at the client, it sent the next code change to the V3 service for a repair.
- It added a one-line note about the last test to the final reply.

The [registered round](../reports/4.0/integrated-round-evidence-chain.md#results) measured the chain in 900 runs.
The endpoint with the chain delivered 201 of 300 runs. The endpoint without it delivered 198 of 300. The result is No difference.

Rule 1 of [ADR 0027](0027-prospective-mechanism-elimination-rules.md) tells what to do with such a part: a public
tag keeps its code, and the release does not contain it. Gate G3 permits no switch in the release that is off
([line 2 of issue #1199](https://github.com/inferstep/ATLAS/issues/1199)).

## Decision
1. **The evidence chain leaves release 4.0, with its settings.** These settings are `ATLAS_EVIDENCE_CHAIN`,
   `ATLAS_V3_URL`, `ATLAS_V3_MODEL_CALLS`, `ATLAS_V3_REPAIRS` and `ATLAS_V3_STAGES_OFF`.
2. **The tag `research/4.0/evidence-chain` holds the code.** It points to the last commit of `dev` with the
   working code and its tests.
3. **No turn of release 4.0 runs the V3 pipeline.** This record narrows
   [ADR 0017](0017-one-turn-is-one-v3-run.md), and it ends decision 6 of
   [ADR 0030](0030-the-candidate-step-leaves-release-4-0.md), which kept the repair.
4. **The V3 service stays in the repository until a later change.** The endpoint does not call it, and
   `atlas serve` does not start it.
5. **The decision is not proof that the chain can never help.** The round does not exclude a true gain of
   3 points. A later test needs a new item, which restores the code from the tag.

The options that lost:

- **Keep the chain in the release, with its switch off.** The release then holds code that no measurement
  supports, and each change must keep it correct.
- **A larger round before the decision.** The machine of the last round ran for 68.6 hours, and the round did
  not show a gain.
- **Delete the code without a tag.** Later research must then search for the last working version.

[Request for comment #1988](https://github.com/inferstep/ATLAS/issues/1988)

## Consequences
- The five settings have no effect. ATLAS gives a warning for each one in `.env` and starts as before.
- The default behavior of the endpoint does not change, because the chain was off by default.
- An install that had the chain on can have a V3 container that still runs. The user stops it by hand.
- The endpoint does not recognize the version of a client, and it sends no `profile_drift` event. Only the
  repair used them.
- The reports of the earlier tests keep their results.
