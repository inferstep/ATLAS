# ADR 0017: One turn is one run of the V3 pipeline

Status: Accepted 2026-12, narrowed by 0026, 0030, 0031 and 0032 (2026-12). RFC: #1224

## Context
V3 is the pipeline that makes several candidates, tests them and repairs them. In release 3.x, the
agent loop calls V3 when it writes a file. V3 then authorizes a write through the sandbox.
[ADR 0013](0013-atlas-is-an-endpoint.md) and [ADR 0015](0015-the-agent-loop-is-deleted.md) remove the
loop, and the endpoint does not write files. V3 needs a new place, or it leaves the request path.

## Decision
In release 4.0, one turn of the client is one run of the V3 pipeline.

1. V3 stays with the probe, the number of candidates, PlanSearch, DivSampling, Budget Forcing,
   selection, the PR-CoT repair and the Refinement Loop. The self-tests and the sandbox test leave
   by [ADR 0026](0026-atlas-runs-no-code-of-the-model.md). A parse check that runs no code applies in
   place of the sandbox test.
2. The input of a run is the transcript, the tool list of the client and the first reply of the
   model. The first reply is candidate 1.
3. The output is one assistant message. It is text, or a tool call in the schema of the client.
4. The endpoint calls the V3 service through one small package. V3 runs no tool of the client, and
   ATLAS has no tool runner.
5. The tools of the client are the verification of the work. One turn of the user can have several
   requests.
6. V3 has no time budget. Its limits are counts.
7. A failure of V3 never makes a request fail. When the V3 service is down or gives an error, the
   endpoint delivers the candidate with the highest score of the turn verifier
   ([ADR 0018](0018-the-turn-verifier.md)). It delivers candidate 1 only when no candidate has a
   score.
8. The removal of a stage is a decision of the project owner only. A stage with no gain after its
   repair goes to the project owner with the numbers. An experiment sets only the default position
   of the flag of a stage.

The options that lost:

- Take V3 out of the request path and keep it as research code. An earlier version of the plan did
  this. The project owner decided on 2026-11-11 that V3 stays in full.
- Keep V3 as the gate of a file write, as in 3.x. The endpoint does not write files, so this gate
  has no place.

Part 3a, sections 3a.3 to 3a.5, describes a turn. Part 4, section 4.3, gives the rules for V3.
[Request for comment #1224](https://github.com/inferstep/ATLAS/issues/1224)

## Consequences
- The input and the output of the V3 service change. The service is internal, but its contract is
  documented.
- The start value of the stop rule is 6 deliveries with failed checks. An experiment can change it.
- Experiment V1 measures the gain of the candidate step. If it shows no gain, the numbers go to the
  project owner.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
