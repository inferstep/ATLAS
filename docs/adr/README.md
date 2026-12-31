# Architecture Decision Records

An ADR records a significant decision: its context, the decision, and its
consequences. Significant means what [GOVERNANCE](../../.github/GOVERNANCE.md#proposals-rfc--adr--epic)
lists: architecture changes, new dependencies, security-model changes,
release policy, support-matrix changes, and any breaking change. Each one
starts as an **RFC issue**.

## Status

The line under the title gives the status, the date, and the RFC issue:

```
Status: Proposed. RFC: #123
Status: Accepted 2026-10. RFC: #123
Status: Superseded by 0012 (2026-11)
```

| Status | Meaning |
|---|---|
| Proposed | Under discussion. The ADR is in a pull request. |
| Accepted | Decided. The repository shows the ADR as Accepted. The RFC issue usually becomes an Epic. |
| Superseded by NNNN | Replaced by a later ADR, which names this one. |

An ADR states its decision as it stands. A later decision gets a new ADR
that references it; a smaller change is made in the text and named on the
status line with a date: *narrowed by NNNN* (a later ADR limits part of it),
*revised* (a correction, now part of the text), or *retired* (the thing it
governs was removed). Git keeps the earlier wording.

Each of the twelve 4.0 records first merged with status Proposed.
Maintainers then accepted the record with a later one-line change. They
closed its request for comment as completed. The 4.0 milestone tracks the
work separately.

## Writing one

1. Open the **RFC** issue form. See
   [Proposals](../../.github/GOVERNANCE.md#proposals-rfc--adr--epic) for the
   timing of the decision.
2. For line-by-line review, open a pull request adding
   `docs/adr/NNNN-short-title.md`, with the next free number and status
   Proposed.
3. Use three sections: **Context**, **Decision**, **Consequences**.
4. After a maintainer accepts the RFC, set the status to Accepted with the
   month and merge.

## Index

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-local-single-user-trust-model.md) | Local single-user trust model | Accepted, narrowed by 0026 |
| [0002](0002-keep-redis.md) | Keep Redis as the lens-service state store | Superseded by 0007 |
| [0003](0003-per-model-bundles.md) | Direct mode model-agnostic; V3/Lens/ASA per-model bundles | Accepted, retired 2026-12 |
| [0004](0004-v3-fail-soft.md) | V3 failures fall back to the model's own content | Accepted, narrowed by 0011, revised 2026-09 and 2026-12 |
| [0005](0005-lens-optionality.md) | Lens is optional and calibration-gated | Superseded by 0011 |
| [0006](0006-release-strategy.md) | Two-phase, test-gated, signed image releases | Accepted |
| [0007](0007-sqlite-state-store.md) | SQLite as the lens-service state store | Accepted, retired 2026-09 |
| [0008](0008-harness-mechanisms-over-model-instructions.md) | Harness mechanisms over model instructions | Accepted, revised 2026-09 |
| [0009](0009-embedding-convention-owned-client-side.md) | The lens owns its embedding convention | Accepted, retired 2026-12 |
| [0010](0010-lens-capacity-boundary-is-typed.md) | The embedding capacity limit is a typed boundary, not a score | Accepted, retired 2026-12 |
| [0011](0011-the-lens-is-required.md) | The lens is required | Superseded by 0014 |
| [0012](0012-repository-layout.md) | The repository is laid out like a library | Accepted, revised 2026-12 |
| [0013](0013-atlas-is-an-endpoint.md) | ATLAS is an endpoint between a client and the model | Accepted |
| [0014](0014-the-lens-is-removed.md) | The Geometric Lens is removed | Accepted, revised 2026-12 |
| [0015](0015-the-agent-loop-is-deleted.md) | The 3.x agent loop is deleted | Accepted, revised 2026-12 |
| [0016](0016-the-engine-is-stock-llama-cpp.md) | The engine is stock llama.cpp | Accepted, revised 2026-12 |
| [0017](0017-one-turn-is-one-v3-run.md) | One turn is one run of the V3 pipeline | Accepted, narrowed by 0026, 0030, 0031 and 0032 |
| [0018](0018-the-turn-verifier.md) | The turn verifier gives a number from 0 to 1 | Accepted |
| [0019](0019-the-transcript-is-the-session-state.md) | The transcript of the client is the source of the session state | Accepted |
| [0020](0020-atlas-selects-the-context.md) | ATLAS selects what the model sees in one turn | Accepted, revised 2026-12 |
| [0021](0021-a-client-is-a-data-file.md) | A client is a data file | Accepted, revised 2026-12 |
| [0022](0022-the-public-interface.md) | The public interface: the routes, the API key and the commands | Accepted |
| [0023](0023-interfaces-are-optional-clients.md) | The interfaces are optional clients of the endpoint | Accepted |
| [0024](0024-a-mechanism-needs-a-measured-gain.md) | A mechanism enters only with a measured gain | Accepted, revised 2026-12, narrowed by 0027 |
| [0025](0025-the-proxy-checks-tool-arguments-with-jsonschema.md) | The proxy checks tool arguments with santhosh-tekuri/jsonschema | Accepted |
| [0026](0026-atlas-runs-no-code-of-the-model.md) | ATLAS runs no code of the model | Accepted, revised 2026-12, narrowed by 0032 |
| [0027](0027-prospective-mechanism-elimination-rules.md) | Prospective mechanism elimination and integrated testing rules | Accepted |
| [0028](0028-runtime-token-scores.md) | The runtime asks for no token scores | Accepted |
| [0029](0029-the-harness-of-an-extension.md) | Both editor extensions use one harness program, in Go | Accepted, revised 2026-12 |
| [0030](0030-the-candidate-step-leaves-release-4-0.md) | The candidate step leaves release 4.0 | Accepted, narrowed by 0031 and 0032 |
| [0031](0031-the-evidence-chain-leaves-release-4-0.md) | The evidence chain leaves release 4.0 | Accepted, narrowed by 0032 |
| [0032](0032-the-repair-stages-leave-release-4-0.md) | The two repair stages leave release 4.0 | Accepted |
