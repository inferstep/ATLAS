# ADR 0014: The Geometric Lens is removed

Status: Proposed. RFC: #1221

## Context
The Geometric Lens is the service that scores a candidate from the hidden states of the model.
[ADR 0011](0011-the-lens-is-required.md) made the lens a required part of each install. The evidence
does not support that cost.

- No valid measurement shows a gain from the lens. The one A/B run (#281) gave 20 of 28 tasks with
  the active lens and 23 of 28 with a neutral lens (p = 0.53). The difference is inside the noise.
- The review found 8 defects in the training and the test of the lens.
- A control of 2026-11-11 compared the lens signal with features that cost nothing. The measure is
  the AUROC, the area under the ROC curve: 0.5 is chance, and 1.0 is perfect. The hidden-state probe
  gave 0.733. The words of the program text gave 0.733, and free features gave 0.743.
- The "required" rule has a price. A model without lens files gets the status 503. The score has a
  limit of 2,048 tokens and needs 3 to 7 seconds for each candidate. The engine must run with the
  flags `--embeddings` and `--pooling none`.

The decision uses cost and evidence. It is not a proof that hidden states hold no signal.

## Decision
1. The lens is not in the request path of release 4.0.
2. The service `geometric-lens`, its code, its data and each connection to it are deleted from `dev`
   and from `main`. The git history and the 3.1.x tags keep the files.
3. The deletion is one series of pull requests. It starts after the endpoint passes the acceptance
   of Phase 2 (item 2.8). Nothing is deleted before Gate G0.
4. The lens has no return path. No lens code stays in the tree as an option or in a side folder. A
   later idea that needs hidden states starts as a new experiment with the entry rule of
   [ADR 0024](0024-a-mechanism-needs-a-measured-gain.md).
5. The rule "not run is not a pass" stays, and it applies to each check of the endpoint.
6. The loop detector becomes a plain text check. It needs no hidden states.
7. The jobs of a scorer go to the turn verifier ([ADR 0018](0018-the-turn-verifier.md)).
8. A CI job ("Name guard") fails when new code names the lens.

The options that lost:

- Keep the lens required. The cost stays, with no measured gain.
- Repair the lens and test it again. The selection test needs new GPU runs, and the control shows
  that free features give the same signal.
- Keep the lens as an option or in a side folder. Code that is off by default became an unmeasured
  second path in 3.x.

The plan has the evidence:
[Part 4, section 4.1](../project/plan-4.0/4-research-items.md#41-the-geometric-lens) and
[Part 6, section 6.11](../project/plan-4.0/6-code-ci-quality.md#611-the-pipeline-each-connection-each-gap-and-each-proof).
Item 2.8 is in [Part 8, section 8.8](../project/plan-4.0/8-roadmap.md#88-the-work-breakdown).

## Consequences
- This record supersedes ADR 0011 when it is accepted. Until then, ADR 0011 stays in force.
- The lens commands, the lens settings and the lens files of a model leave. A model no longer needs
  a lens bundle to be supported.
- The series removes each connection to the lens. Today 188 files outside the lens folder name the
  lens, and 7 of the 12 replay recordings hold lens calls.
- The engine no longer needs the two embedding flags
  ([ADR 0016](0016-the-engine-is-stock-llama-cpp.md)).
- This record stays Proposed until Gate G0 (#1092) gives GO or NO DIFFERENCE. A STOP result goes to
  the project owner.
