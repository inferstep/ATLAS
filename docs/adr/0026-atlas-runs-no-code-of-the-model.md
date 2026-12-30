# ADR 0026: ATLAS runs no code of the model

Status: Accepted 2026-12, revised 2026-12, narrowed by 0032 (2026-12): decisions 3 to 5 and 7. RFC: #1488

## Context
In release 3.x, ATLAS runs candidate code in a scratch sandbox container. V3 is the pipeline that
makes, checks, selects and repairs candidates. On 2026-12-12, the project owner decided to release
ATLAS 4.0 without its own environment that runs code of the model, and without the two V3 stages
that run code. The decision follows the
[review of the scratch sandbox](../reports/4.0/scratch-sandbox-review.md).

[ADR 0017](0017-one-turn-is-one-v3-run.md) (item 8) and
[ADR 0024](0024-a-mechanism-needs-a-measured-gain.md) give the removal of a V3 stage to the project
owner only. So the 7-day comment period of this record comes after the decision. Comments can change
the wording and the results. A change of the decision needs a later record.

In the replay of the review, the run found a real fault in 14 of 277 files that parse (5.1 %). The
registered decision rule needed 10 %. A parser found the large group of faults without a run: 448 of
725 files did not parse. No valid stored result shows that a run before the delivery increases the
number of complete tasks.

## Decision
In release 4.0, ATLAS runs no code of the model.

1. Release 4.0 has no environment of its own that runs code of the model. The client runs the code
   and the tests ([ADR 0013](0013-atlas-is-an-endpoint.md)).
2. The V3 stages "self-tests" and "sandbox test" leave. This record replaces item 1 of
   [ADR 0017](0017-one-turn-is-one-v3-run.md) for these two stages. Each other V3 stage stays.
3. A parse check takes their place. A parse check is a syntax check that parses code and runs no
   code. V3 parses Python in its own process. The parse check runs no compiler.
4. A language with no parser gets the result "not checked". The result "not checked" means that no
   parser checked the file. This result is never a pass and never a refusal.
5. A refusal of the parse check starts a repair. It never blocks the delivery.
6. The import comparison, the build command and the agreement of candidates make no run for a
   request of the endpoint. They leave with the run.
7. The Refinement Loop keeps one check for each iteration. This check is the parse check.
8. This decision is for the product only. The benchmark keeps its own image. The two pinned images
   of the registered protocols stay, and no registered protocol changes.
9. The removal follows the migration steps of the
   [review of the scratch sandbox](../reports/4.0/scratch-sandbox-review.md), in their order. The
   3.x agent loop keeps its sandbox until it leaves (#1146).

The options that lost:

- Keep the sandbox (alternative A in the review). The replay found 5.1 % real faults against the
  10 % rule, and no stored result shows a gain on delivered tasks.
- An optional check by the client (alternative C in the review). No client supports this check
  today, and nobody measured its gain. It stays possible later on top of this decision.

Part 4, section 4.3, gives the rules for V3. Part 3a, sections 3a.3 to 3a.5, describes a turn.
[Request for comment #1488](https://github.com/inferstep/ATLAS/issues/1488)

## Consequences
- For the endpoint of release 4.0, the security boundary becomes the machine and the client from
  migration step 4, when the compose service `scratch-sandbox` leaves
  ([ADR 0001](0001-local-single-user-trust-model.md)).
- The way back is to revert the pull requests of migration steps 3 and 4. After step 6, the sandbox
  code stays in git history only.
- Migration step 6 deletes `services/sandbox` without a second replay. The plan was a replay on the
  records of [experiment V1](../reports/4.0/candidate-path-v1.md). V1 did not run, so its records do
  not exist, and step 6 does not wait for them.
- No code, compose file, workflow or registered protocol changes in migration step 1. Later steps
  remove the scratch sandbox and update the other documents.
