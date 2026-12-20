# ADR 0024: A mechanism enters only with a measured gain

Status: Accepted 2026-12, revised 2026-12, narrowed by 0027 (2026-12). RFC: #1231

## Context
Release 3.x holds mechanisms that no run measured alone.

- A flag that was off by default became a second path that no test measured (#148).
- A mechanism was judged by a proxy number, for example a score of how well a classifier separates
  pass from fail, and not by delivered tasks.
- No measurement shows today that ATLAS improves a small model. The gain is a goal, not a result.

## Decision
*Prospective note (2026-12):* For tests registered after
[ADR 0027](0027-prospective-mechanism-elimination-rules.md) merges on `dev`, ADR 0027 narrows this
record prospectively. Under ADR 0027, `No difference` keeps a mechanism off and eligible for an
integrated test, removal requires measured Harm or exclusion of both smallest useful gains, a proxy
number stops a mechanism only by a rule that could also admit it, and a separate work item measures
the chance rate. Earlier registrations keep their registered rules and consequences.

**The entry rule for research.** A research idea enters the endpoint only through these four steps:

1. An experiment with a decision rule that was written before the run.
2. A baseline that costs nothing, measured in the same run.
3. A switch, and CI with the switch in both positions.
4. A measured gain on delivered tasks, not on a proxy number.

**The status of a mechanism.** BASE: part of Level 0 or Level 1. It needs no experiment, only tests,
and Gate G2 checks it. GATED: part of Level 2, and it needs its own written result with a gain.
LATER: not in release 4.0 unless a measurement asks for it.

**The acceptance in Phase 3.** Each GATED mechanism is tested alone. The exception is the turn
verifier with the candidate step: the two are one arm, because the candidate step needs the score of
the verifier.

1. Before the run, the item registers one primary measure and its threshold.
2. One new arm runs the accepted configuration with the mechanism on. The comparison is against the
   accepted configuration, not against the bare engine.
3. The written result is one of four:
   - Gain: the primary measure passes its test, and delivery is not below. The mechanism joins the
     accepted configuration. When the compute of the two arms is not equal, the outcome Gain also
     has the condition in
     [the registered run rules](../../scripts/eval/README.md#registered-run-rules).
   - Harm: delivery is below by the registered test, and the mechanism acted in four or more tasks,
     in delivered or undelivered runs. This is a negative result. Its cause is searched, as
     described below.
   - No difference: each other case. This is a negative result. Its cause
     is searched, as described below.
   - Not tested: the count of the registered run rules gives fewer than four tasks. The outcome is
     not Harm by those rules. The count rule is in
     [the registered run rules](../../scripts/eval/README.md#registered-run-rules). Nothing is
     deleted.
4. A mechanism that only counts events needs a replay test on recorded sessions, not a run.

**The search for a cause.** A negative result is an observation, not a final cause. First, the
cause is searched in the records. If a repair can change the cause, the repair is made, and the
mechanism is tested again with new seeds. The code is deleted when the repaired mechanism gives no
gain, or when the records show no cause that a repair can change.

The result is kept in the repository. No mechanism ships in the off position: it is on in the
release configuration, or its code is deleted. The flag of a V3 stage is the exception. Gate G3
permits that flag to be off in the release configuration.

**Two exceptions go to the project owner.**

- The turn verifier ([ADR 0018](0018-the-turn-verifier.md)). V3 gets its route signal from the
  verifier. So a result "harm" or "no difference" goes to the project owner, and no rule deletes
  the verifier.
- A stage of the V3 pipeline ([ADR 0017](0017-one-turn-is-one-v3-run.md)). The removal of a stage is
  a decision of the project owner only.

**The gates.** Gate G0 screens the hypothesis with a throwaway prototype. Gate G2 checks that
Level 1 is not below the bare engine. Gate G3 checks that each GATED mechanism in the release
configuration has a written result with a gain. Gate G4 is the proof run. Only the proof run
supports a claim in the README or the release notes.

The options that lost:

- Ship a mechanism that looks useful and measure it later. This is how the unmeasured paths of 3.x
  came to be.
- Keep a mechanism with no measured gain behind a switch that is off. Code that is off is not tested
  as the product, and it stays a cost.
- Accept a gain on a proxy number. A proxy number can improve while delivery does not.

Part 4, section 4.5, defines the entry rule. Part 5, sections 5.1 and 5.5, gives the rules for an
experiment and for Gate G0. The introduction of Part 3 gives the statuses, and Part 3, section 3.13,
gives the rules for a switch.
Part 8, sections 8.2 and 8.3, gives the gate conditions and the rules for a failed gate.
[Request for comment #1231](https://github.com/inferstep/ATLAS/issues/1231)

## Consequences
- A release holds no GATED mechanism without a written result with a gain. Each claim of a release
  points to a number of the proof run.
- Each result is a file in the repository, with the raw records and the script that makes the
  tables.
- About nine mechanisms are tested on the same development tasks, so some "gain" results will be
  chance. The plan limits this with new tasks for Phase 3 and with the proof run on tasks that were
  never run.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
