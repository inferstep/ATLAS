# Security Policy

## Scope and threat model

ATLAS is a local, single-user endpoint between a coding client and a local model. All services (`atlas-endpoint`, `v3-service`, `geometric-lens`, `llama-server`) run as containers or processes on the operator's own machine. With Docker Compose, each published port binds `127.0.0.1`. There is no hosted component and no multi-tenant deployment target. The endpoint (`atlas-endpoint`) checks a per-installation client key (`secrets/endpoint-key`, read from `ATLAS_ENDPOINT_KEY_FILE`) on `POST /v1/chat/completions`, `GET /v1/models`, and `GET /events`. The state routes (`GET /health`, `GET /ready`, and `GET /version`) accept requests without a key. `atlas init` generates this key, and the client sends it as `Authorization: Bearer`. `atlas serve` prints the key in terminal text only; redirected output and JSON output show the key file path. Internal services check a per-installation service token (`secrets/service-token`, read from `ATLAS_SERVICE_TOKEN_FILE`) sent as `Authorization: Bearer`. `atlas init` or the bootstrap generates this token. Without a service token, such as in a hand-made `.env`, internal services run unauthenticated on localhost.

In release 4.0, ATLAS runs no code of the model ([ADR 0026](../docs/adr/0026-atlas-runs-no-code-of-the-model.md)). Release 4.0 has no sandbox. The coding client owns the tools and the workspace, and it runs each tool call and command ([ADR 0013](../docs/adr/0013-atlas-is-an-endpoint.md)). ATLAS sees only the request and reply transcript and cannot make the client safe.

Within that model:

- **In scope:** authentication bypass on `atlas-endpoint` or internal services; unverified downloads of model artifacts; secrets written to disk or logs; vulnerabilities in the install scripts or the endpoint service.
- **Out of scope:** attacks that require the ATLAS ports to be exposed to an untrusted network (the compose files bind to `127.0.0.1` by default); multi-tenant isolation between users on the same machine; prompt injection that makes the model output bad code or commands; vulnerabilities in the coding client's tool execution or workspace controls.

One install method is outside the localhost model today. The K3s method (Preview) publishes the services as NodePorts on the node's network addresses, and its templates do not mount the service token, so the services check no token there. Run it only on a trusted network or behind a host firewall (see SETUP.md, Method 3). A report that needs network reach to a K3s install describes this known limit; the change is tracked for 4.0.0 in [#697](https://github.com/inferstep/ATLAS/issues/697).

## Supported versions

| Version | Supported |
| ------- | --------- |
| The latest release | Yes |
| The release before it | Security and critical fixes for 90 days after the latest ships |
| Older | No |

## Private-value filtering

The listed private-value filters mask credential-shaped values (assignments with secret-like key names, bearer headers, URL passwords, private-key blocks) with `[FILTERED]` before log serialization.
The pattern spec is pinned by a synthetic fixture corpus (`tests/fixtures/private_value_fixtures.json`) that every implementation must pass:

- Go: `filterPrivateValues` in `services/proxy/internal/logsafe/filter.go`.
- Python: four byte-identical copies checked by `tests/contracts/test_private_value_filtering.py`, including `atlas/redact.py`, `services/v3-service/private_values.py`, and `services/geometric-lens/geometric_lens/private_values.py`.

Filtering is a backstop for accidents, not a guarantee against adversarial encoding.

## Reporting a vulnerability

Please report vulnerabilities privately via [GitHub Security Advisories](https://github.com/inferstep/ATLAS/security/advisories/new) rather than opening a public issue.

Include what you can of: the affected component (`atlas-endpoint`, `v3-service`, `geometric-lens`, `llama-server`, TUI, editor extensions, CLI, install scripts), reproduction steps, and the impact under the single-user local model above.

You can expect an acknowledgment within a week. Fixes for confirmed vulnerabilities land on `dev` and are promoted to a release as soon as they are validated; credit is given in the changelog unless you ask otherwise.

If GitHub advisories are unavailable to you, open a minimal public issue saying "security — need a private channel" **without details**, and the maintainer will provide one.

How the maintainers respond once a report is in (containment, fixes, communication) is in [docs/project/INCIDENT_RESPONSE.md](../docs/project/INCIDENT_RESPONSE.md).

## Severity and response targets

This is a single-maintainer project; targets are best-effort but taken seriously.

| Severity | Definition (in this trust model) | Acknowledge | Fix target |
| --- | --- | --- | --- |
| Critical | Remote code execution in an ATLAS service or via a verified artifact path; authentication bypass or credential exfiltration from a default install | 48h | Patch release ASAP, days not weeks |
| High | Same classes requiring non-default config, or integrity bypass of artifact verification | 72h | Next release, ≤30 days |
| Medium | Hardening gaps with real but bounded impact (e.g. a resource-exhaustion vector) | 1 week | Scheduled release |
| Low | Defense-in-depth improvements, doc corrections | 1 week | Backlog with issue |

## Disclosure and embargo

Confirmed Critical/High reports stay embargoed until a fixed release is published, targeted at ≤90 days from confirmation. The fix may land on `dev` with a neutral commit message during embargo. Reporters are consulted on the advisory text and credited. CVE IDs are requested through GitHub's advisory CNA flow when a report warrants one.

## Backports and releases

Security fixes are released for the current release (N) and backported to N−1 within its 90-day window (see `docs/guides/SUPPORT_MATRIX.md`). A security release follows the normal release pipeline (immutable `sha-*` images, test-gated tag promotion) plus a changelog entry marking it security-relevant and an advisory publication.

## Artifact revocation

If a published model, Lens, or ASA artifact turns out to be bad (malware, corruption, wrong calibration, license problem):

1. The artifact is removed or replaced at its HF location.
2. The registry's pinned SHA-256 for it is updated or the entry's status is downgraded in a patch release — installers verify hashes, so already-published pins stop matching the bad artifact and refuse to install it.
3. The changelog and a pinned issue name the affected hashes so users can check installed files with `atlas model verify` / `atlas doctor`.
