# Operations Guide

Day-2 operations for a running ATLAS install: health, logs, runbooks,
upgrades, rollback, and backup. Companion to TROUBLESHOOTING.md
(symptom→fix) — this file is procedure-oriented.

## Health

```bash
atlas doctor                         # the production contract: services,
                                     # artifacts, identity, calibration, disk
curl -s localhost:8090/health        # endpoint liveness and session store state
curl -s localhost:8090/ready         # readiness: 200 only when the engine is healthy
docker compose ps                    # container states + restarts
```

Per-service health: llama `:8080/health`, lens `:8099/health` (rich
degraded-state JSON incl. lens self-test), v3 `:8070/health`.

## Logs

```bash
docker compose logs -f llama-server  # the model server
docker compose logs -f atlas-endpoint  # the endpoint: requests and replies
docker compose logs -f v3-service    # pipeline phases
docker compose logs -f geometric-lens
docker compose logs --tail 100      # everything recent
```

TUI-side debugging: `atlas-tui --log <path>` writes a local TUI event log;
`ATLAS_TUI_LOG=<path>` does the same and `=off` disables it.

## Private diagnostics: task-contract shadow capture

**Off by default, and not an ordinary production feature.** This is
instrumentation for one open question — how often what ATLAS infers from a
request's English disagrees with the `task_contract` the client declared — and it
exists to produce evidence for that migration, nothing else. No record it writes
is read by any decision, and none reaches `/events`, the agent SSE stream, a
prompt, or a model.

Enable it only when you are deliberately acquiring evidence:

| Variable | Default | Meaning |
|----------|---------|---------|
| `ATLAS_SHADOW_CAPTURE` | unset (**off**) | Filename of the capture, relative to the diagnostic root. Unset means no file is opened, no writer runs, and no record is built. |
| `ATLAS_DIAGNOSTIC_DIR` | `/data/diagnostics` | The only directory a capture may live in. Compose bind-mounts the host's `${ATLAS_DIAGNOSTIC_HOST_DIR:-./diagnostics}` here, owned by the same user the proxy runs as. |

Containment and startup rules:

- The resolved destination must stay **inside** the diagnostic root. An absolute
  path or one that escapes via `..` is refused.
- The destination must **not already exist**. Appending to a previous capture
  would merge two acquisitions into what later reads as one, and no analysis
  could separate them afterwards.
- Both refusals, and an unwritable destination, **fail at startup** — the proxy
  does not serve with a capture it cannot own. Pick a fresh filename per
  acquisition.

### Reading a capture

One JSON object per line. Two record kinds carry the contract observation — a
request snapshot and one record per live gate evaluation — plus the
candidate records (`shadow_route_disposition`, `candidate_policy_decision`,
`candidate_authorization_decision`, `authorization_grant_event`,
`shadow_delivery_disposition`, `candidate_mutation_scope`,
`candidate_generation_bypass`, `automatic_delivery_attribution`,
`candidate_evidence_observation`, `candidate_capture_only_suppression`,
`candidate_capture_only_disposition`), and a footer written at shutdown.

An acquisition is **clean** only when all of these hold:

- the **last line is the footer** (`record_kind: task_contract_shadow_footer`);
- `dropped == 0`, `errors == 0`, `duplicate_request_ids == 0`;
- `request_tracking_overflow == false`;
- `accepted == written`, and the file holds exactly `written + 1` lines;
- every `request_id` has exactly one snapshot and a gate sequence of
  `1..n` with no gaps.

Anything else is **defective** and must be reported as such rather than quietly
analysed. In particular:

- **No footer at all.** The process died before its close hook ran, or the
  writer did not finish within the hook's deadline. Both leave a partial file,
  which is the intended outcome: the footer is written by the writer itself,
  after every record its counters describe, so a footer that exists always means
  the acquisition completed. Nothing manufactures one to make a truncated
  capture look whole. A write already inside a blocking filesystem call cannot
  be interrupted portably, so there is no safe cutoff at which a late footer
  could be added.
- **Drops.** The queue was full and records were discarded rather than made to
  block an agent request. The count is honest; the file is incomplete.
- **Errors.** Records failed to serialise or failed to write. The run was
  unaffected; the capture is not trustworthy as a census.
- **Duplicate request IDs.** Two runs presented the same
  `X-ATLAS-Request-ID`. They are reported, never merged.
- **Overflow.** Duplicate tracking hit its bound and stopped remembering new
  ids, so later duplicates may go undetected.

### What the records do and do not tell you

- **`request_id` is a join key only.** It is the existing
  `X-ATLAS-Request-ID`, which a client may supply, so it correlates records
  within one capture and carries no authority. It is not a session id, not a
  task id, and it does not establish who sent anything. The same id, with
  the `X-ATLAS-V3-Invocation-ID` V3 mints per generation, travels on V3's
  calls to the Lens and on the Lens's own embedding and identity-probe calls
  to the model server, so an embedding request can be joined to the exact
  request and invocation it served; an acquisition relay may require that
  pair on embedding traffic and refuse calls without it.
- **Hashes are identities, not secrets.** In the request snapshot, paths and
  verification commands are stored as unsalted SHA-256, truncated to 16 hex
  characters; the user message and the `candidate_mutation_scope` target path
  are stored as a full unsalted SHA-256. They exist so two records naming the
  same thing collide and two naming different things do not. Over a small
  guessable domain — `app.py` and the like — the original is recoverable by
  enumeration. Treat a capture as revealing which paths and commands were
  involved, and do not treat hashing as a confidentiality control.
  The proxy's own direct Lens calls (per-write scoring)
  carry the same `request_id` with a proxy-owned `proxy-lens:` invocation
  derived from it in the same historical header (ARCHITECTURE, attribution
  on model-bound calls); that value is a join key too, never an authority.
- **`influences_live_decision` says whether a record's answer decided
  anything.** It is `false` on observation records. It is `true` on the
  records of an answer that decides or prevents a delivery: the authorization
  decision when the request declared its output knowledge or the target was
  grounded in the model's structured call, the delivery policy when it
  delivers, a mutation scope, and a capture-only suppression
  ([CANDIDATE_POLICY.md](../reference/CANDIDATE_POLICY.md)).

## Runbooks

| Symptom | Procedure |
|---|---|
| Service won't start | `docker compose logs <svc>`; port collision → change the `ATLAS_*_PORT` in `.env`; bad override → `docker compose config` names the offending key |
| Model load failure | llama logs name the reason (VRAM, arch, quant); `atlas tier fit --write` re-sizes; `atlas model verify` checks file integrity against the pinned hash |
| Lens degraded (`self_test_error`) | `atlas lens check` prints the exact missing artifact + fix command (`atlas lens build`); identity mismatch means the bundle belongs to another model |
| ASA inactive | llama startup log prints why (missing vector / marker mismatch); `atlas asa check`, then `atlas asa build` |
| GPU OOM | reduce `ATLAS_CTX_SIZE`/slots via `atlas tier fit --write`; check nothing else holds VRAM (`nvidia-smi`) |
| Disk full | models dir is the usual consumer; `atlas model remove <name> --yes` |
| Failed upgrade | § Rolling back (pin the previous tag, restore `.env.bak`); from 3.1.x, § What an upgrade can and cannot touch |
| Bad/revoked artifact | [SECURITY.md](../../.github/SECURITY.md) § artifact revocation; `atlas model verify` + `--force-artifacts` reinstall pins |
| Full reset (keep models) | `docker compose down -v && docker compose up -d` — **destructive**: wipes the stack's named volumes (`v3-telemetry`), keeps models/config. Last resort |

## Resource tuning

All knobs in CONFIGURATION.md; the load-bearing ones: `ATLAS_CTX_SIZE`
+ `ATLAS_PARALLEL_SLOTS` (VRAM), `ATLAS_V3_TIMEOUT` (interactive cap).

## The memory envelope

These numbers are not independent. Every process can be inside its own bounds
while their sum exceeds the machine, and the kernel then kills the largest
resident process, usually the model. The limits need a total that fits the
machine.

Every container's hard maximum has to fit the host, with room left for the
kernel and the container daemon. The shipped defaults assume a 16 GiB machine running a 12B Q4 model:

| Component | Variable | Default | Basis |
| --- | --- | --- | --- |
| inference | `ATLAS_LLAMA_MEM` | **unset** | see below — a limit below its peak is a certain kill |
| geometric lens | `ATLAS_LENS_MEM` | 1.75 GiB | — |
| v3-service | `ATLAS_V3_MEM` | 0.5 GiB | — |
| endpoint | `ATLAS_PROXY_MEM` | 0.25 GiB | — |

**Why the inference service has no limit.** A hard limit under its peak
resident set yields a kill, not reclaim, so `ATLAS_LLAMA_MEM` ships unset.
Setting `ATLAS_LLAMA_MEM` enforces whatever you put in it: never set
it below the observed peak.

Release 3.x also had a per-command executor and a host memory check in the
3.x services. Release 4.0 does not run them (#1146): the client runs the
commands of a task.

## Building for verification without claiming the deployable tag

`docker compose build atlas-endpoint` writes
`ghcr.io/inferstep/atlas-proxy:<ATLAS_IMAGE_TAG>` (`:latest` unless `.env` sets
another tag) —
the same tag the running stack was started from. Nothing restarts, so the
running container keeps its image; but the deployable **name** now points at
the new build, and the previous image becomes untagged. If it is later pruned,
the tag cannot be put back: the image the container is running no longer exists
in the local store, and its identity is recoverable only from
`docker inspect <container>` and the compose labels.

For a build you only want to test, use a throwaway tag and leave the deployable
name alone:

```bash
docker build -t ghcr.io/inferstep/atlas-proxy:my-slice-check ./services/proxy   # never :dev
ATLAS_IMAGE_TAG=my-slice-check docker compose config    # check it resolves
```

**A tag is not an identity.** The image ID is. A tag can be rewritten under a
running container, and once the old image is pruned the tag cannot be put back
— the deployable name then points at something the running container is not,
and nothing about inspecting the tag reveals it.

Before any build, record what is actually running, so the tag can be restored:

```bash
docker inspect -f '{{.Image}}' atlas-atlas-endpoint-1
docker inspect -f '{{index .Config.Labels "com.docker.compose.image"}}' atlas-atlas-endpoint-1
```

## Deploying a checkout, gated

`scripts/install/deploy-gated.sh` deploys the checked-out commit to the local Compose
stack and records what "deployed" means. In order, it:

- refuses a checkout with uncommitted changes;
- runs `go test ./...` in `services/proxy/` and `pytest tests/v3-service tests/atlas`,
  and stops on a failure;
- tags each image it replaces as `atlas-prev:<service>-<stamp>`, the rollback
  target;
- rebuilds geometric-lens, v3-service and atlas-endpoint, and
  llama-server when `services/inference/` changed since the last deploy or the running
  model server was not put there by the script (a recreate reloads the model);
- recreates them one at a time, each healthy before the next;
- checks that every container runs the image its tag names, and pins it as
  `atlas-built:<service>-<sha>`;
- checks the running stack: the endpoint is healthy, v3-service is healthy,
  and the lens serves no pattern-cache routes;
- writes `DEPLOYED_SHA` only when all of that passed.

Records go to `ATLAS_DEPLOY_DIR` (default `~/atlas-ralph`). To roll one
service back, tag its `atlas-prev:*` image with the service's image name and
recreate that service with `docker compose up -d --force-recreate --no-deps`.

---

# Upgrading

Applies to the Docker Compose deployment (the supported path).

## Standard upgrade

```bash
cd /opt/atlas            # your checkout
cp .env .env.bak         # config backup (one file holds all your settings)
git pull
docker compose pull      # fetch the target images
docker compose up -d     # recreate changed services
atlas doctor             # verify: services healthy, model/artifacts intact
```

Pin instead of tracking `latest` for production use: set
`ATLAS_IMAGE_TAG=3.1.3` (or an exact `sha-<commit>`) in `.env` before
`docker compose pull`. Every published digest is immutable and cosign-
signed; `sha-*` tags never move.

## What an upgrade can and cannot touch

- **Config:** an upgrade changes `ATLAS_IMAGE_TAG` in `.env`. `atlas upgrade`
  also moves a legacy `ATLAS_GHCR_OWNER=itigges22` to `inferstep`. New keys are
  additive with safe defaults; removed keys are ignored (see
  CONFIGURATION.md § removed variables). Run `atlas init --reconfigure` when you
  want re-detected hardware sizing, and on ROCm or Vulkan after an upgrade from
  3.1.7, so llama-server stops running as root (`ATLAS_LLAMA_USER`).
- **Compose files and the CLI:** these come from your checkout, so only
  `git pull` changes them. `atlas upgrade` replaces images only: run `git pull`
  first, or the new images run under the old compose files.
- **Containers:** `atlas upgrade`, `atlas rollback` and the bootstrap script
  remove the containers of the profile that `COMPOSE_PROFILES` in `.env` does
  not select, before they start ATLAS. Volumes and files stay.
- **Models and artifacts:** never modified by image upgrades. Lens/ASA
  bundles are per-model and identity-checked at load; an upgrade that
  changes bundle requirements surfaces as a doctor warning with the
  exact rebuild command, not a silent break.
- **Telemetry:** the `v3-telemetry` volume persists across upgrades.

### An upgrade from 3.1.x

Release 4.0 does not run the 3.x services (#1146). An `.env` is the `.env` of a
3.1.x install when it selects no Compose profile, or when it selects the profile
of the 3.x services. `COMPOSE_PROFILES` in the shell comes first, as in Compose.

On such an `.env`, `atlas upgrade` prints this text before the plan and before
the prompt, also with `--yes` and `--dry-run`:

> Release 4.0 cannot start a 3.1.x release. If the upgrade fails, atlas upgrade puts .env
> back and starts no service. To go back to 3.1.x, run `git checkout v<tag>` in this folder.
> For <tag>, use the ATLAS_IMAGE_TAG value of .env when it is a 3.x release tag. Otherwise,
> use a 3.1.x release tag, for example 3.1.8. Then run `docker compose up -d --remove-orphans`.

Then `atlas upgrade` writes the restore point, so the `.env` backup keeps the
3.1.x content. It sets `COMPOSE_PROFILES=endpoint` in `.env` and continues.

If a step fails, `atlas upgrade` copies the `.env` backup back and starts no
service. The error gives the cause and the same text. `atlas rollback` with no
argument does the same for such a restore point. `atlas rollback --to` a tag
that starts with `3.` changes nothing and prints the text.

To go back to 3.1.x by hand, in the ATLAS folder:

```bash
grep ^ATLAS_IMAGE_TAG= .env      # for example ATLAS_IMAGE_TAG=3.1.8
git checkout v3.1.8              # the tag of .env, or a 3.1.x release tag
docker compose up -d --remove-orphans
```

## Version compatibility

N-1 configs are supported: a `.env` written by the previous release
boots the current one. From 3.1.7 to 4.0.0, on ROCm and Vulkan, that `.env` keeps
llama-server as root, as in 3.1.7, until `atlas init --reconfigure`. Registry/artifact schema changes are additive
within a minor version (SUPPORT_MATRIX.md § compatibility policy).

## Automated upgrade (`atlas upgrade`)

```bash
atlas upgrade --to 3.1.3       # or --to latest (default); a leading v is accepted and stripped
```

This records a restore point (current tag + image digests + a `.env`
backup) before staging the target images, starts them, waits for
readiness, runs a quick-doctor smoke check, and finalizes. On the `.env`
of a 3.1.x install, it first prints the text of
§ [An upgrade from 3.1.x](#an-upgrade-from-31x), and a failure starts no
service. **If any step
fails — a bad pull, a service that never becomes ready, or a failed
smoke check — it automatically restores the previous release** (your
`.env`, including `ATLAS_IMAGE_TAG`, and brings the old images back up on
the locally cached layers — the restore never re-pulls, since a mutable
previous tag could have moved). `--skip-smoke` skips only the final
check; the restore-on-failure guarantee still holds for the earlier
steps.

Re-running with the tag already deployed: a release tag (`X.Y.Z`) is a
no-op — those tags never move. A mutable tag (`latest`, `dev`) runs the
full staged flow anyway ("refresh"), because the registry may point the
same tag at newer images; the pull is cheap when nothing changed. Note
that a refresh replaces the locally cached images under the same tag, so
`atlas rollback` after a successful refresh cannot return to the
pre-refresh build — pin release tags for reversible upgrades. Images not
published in the registry for your backend (e.g. the locally-built ROCm
llama image) are skipped by signature verification, and a slow pull gets
up to `ATLAS_UPGRADE_PULL_TIMEOUT` (default 3600 s) to finish.

The manual sequence above remains valid. `atlas upgrade` automates its
last three steps; `git pull` stays yours, and comes first. To undo a *successful* upgrade later, `atlas rollback`
(§ Rolling back) returns to the restore point's previous tag (it pulls that
tag again and does not restore the `.env` backup).

`atlas upgrade` verifies each target image's keyless cosign signature
before applying (best-effort: if cosign isn't installed it logs and
continues; a signature that *fails* aborts the upgrade and the previous
release stays in place). It needs cosign 3 or newer: the images are signed
in the bundle form that cosign 3 reads, and an older cosign finds no
signature. Override with `ATLAS_UPGRADE_SKIP_VERIFY=1`.

`atlas upgrade --to <tag> --dry-run` previews the plan (current tag +
image digests → target, and the ordered steps) without changing
anything.

---

# Rolling back

## Automated (`atlas rollback`)

```bash
atlas rollback              # restore the last upgrade's previous release
atlas rollback --to sha-abc1234   # or target a specific immutable tag; a leading v is accepted and stripped
```

With no argument it reads the restore point written by `atlas upgrade`
(`.atlas-upgrade/restore-point.json`) and brings the previous release
back up. With `--to TAG`, a pull/start failure (e.g. a typo'd tag that
doesn't exist) restores `.env` to the tag that was deployed before the
attempt. Either way it first verifies the target images' signatures, as
`atlas upgrade` does; a signature that fails ends the rollback before
anything changes. The manual procedures below are the equivalent by hand
and the fallback when no restore point exists.

Release 4.0 cannot start a 3.1.x release. When the restore point holds the
`.env` of a 3.1.x install, `atlas rollback` puts that `.env` back, starts no
service and prints the text of § [An upgrade from 3.1.x](#an-upgrade-from-31x).
`atlas rollback --to 3.1.8` (any tag that starts with `3.`) refuses before any
change and prints the same text. Then go back with `git checkout v<tag>` and
`docker compose up -d --remove-orphans`, as that section shows.

## Images

Every push publishes immutable `sha-<commit>` tags and releases publish
`X.Y.Z` tags, which the build never moves. The moving tags are `:latest` (each
push to main), `:dev` (each push to dev) and `:X.Y` (each stable release); the
maintainer-approved alias job can also point a tag at other images. To roll back
to an earlier 4.x image (for 3.1.x, see § [An upgrade from 3.1.x](#an-upgrade-from-31x)):

```bash
# 1. Find the last-good tag (release tag, or a sha-* from
#    `docker compose images` / the GHCR package page)
# 2. Pin it:
sed -i 's/^ATLAS_IMAGE_TAG=.*/ATLAS_IMAGE_TAG=4.0.0/' .env   # or sha-abc1234 — a release publishes both 4.0.0 and v4.0.0
docker compose pull
docker compose up -d
atlas doctor
```

Signatures verify against any historical digest (`cosign verify`, see
build-images.yml for the identity flags).

## Configuration

`.env` is a single flat file — restore the `.env.bak` you took before
upgrading (§ Standard upgrade, step 1), then `docker compose up -d`.

## Code (checkout)

```bash
git log --oneline          # find the last-good commit
git checkout <tag-or-sha>  # or: git reset --hard <sha> on your branch
pip install -e . --no-deps # refresh the CLI entry point
```

## Lens/ASA artifacts

`atlas artifact snapshot` (run before activating a new bundle) keeps
one previous-bundle copy; `atlas artifact rollback` restores it and
`atlas artifact verify` checks signature + file hashes. Without a
snapshot, re-download the pinned published bundle
(`atlas model install-artifacts <model> --force-artifacts` — hashes are
pinned in the registry, so you get exactly the published bytes) or
restore your own backup of the lens models dir (§ Backup and restore).

---

# Backup and restore

What actually holds state, where it lives, and what losing it costs.

| State | Location | Loss impact | Backup |
|---|---|---|---|
| Configuration | `.env` (+ `atlas.conf` for K3s) | Re-run `atlas init` | copy the file |
| Models | `ATLAS_MODELS_DIR` (default `./models`) | Re-download (hash-verified) | optional — large, re-fetchable |
| Lens/ASA bundles | `services/geometric-lens/geometric_lens/models/` + `models/*.gguf(.model)` | Published bundles re-download; **locally-trained calibration does not** | copy the dir after any `atlas lens build` |
| Lens training data | `benchmark/results/` | Lose the ability to rebuild calibration from your own bench runs | copy before pruning |
| TUI sessions | `<user cache dir>/atlas-tui/sessions/` (`~/.cache/atlas-tui/sessions/` on Linux, `~/Library/Caches/atlas-tui/sessions/` on macOS) | Lose the chat sessions of an earlier `atlas-tui`; the present version does not read them | copy the dir |
| Secrets | `secrets/` (`service-token`), and `secrets/endpoint-key` on installations with an endpoint client key. When `ATLAS_SECRETS_DIR` names another folder, the commands and the services use `service-token` and `endpoint-key` in that folder | Clients need new API keys. If you lose `secrets/endpoint-key` and cannot restore it, run `atlas key --new`. A client that `atlas connect` set up reads the new key from the file. A running OpenCode keeps the old key until you run `opencode reload`. Give the new key to each client that stores a copy of the old key. | copy the dir, and the folder of `ATLAS_SECRETS_DIR` when you set it (`atlas init` makes new ones) |
| V3 telemetry | the `v3-telemetry` volume | Lose the pipeline's stage records | copy the volume's contents |
| Upgrade restore points | `.atlas-upgrade/` | Lose `atlas rollback`'s target and the `.env` backups | copy the dir |
| Diagnostic captures | `diagnostics/` (`ATLAS_DIAGNOSTIC_HOST_DIR`) | Lose captures taken with `ATLAS_SHADOW_CAPTURE` | copy the dir |
| Project files | your repo | — | your VCS |

## Restore

Config/models/bundles/bench results: copy back into place, `docker compose up
-d`, `atlas doctor` (it re-checks artifact presence and identity; `atlas model verify`
and `atlas artifact verify` check hashes).

## Honest gaps

Backups are manual copies — there is no `atlas backup` command. The
state table at the top of this section is the complete state inventory;
nothing else on the machine is ATLAS state.
