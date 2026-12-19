# Release Contract & Verification

This page defines what ATLAS supports, how each capability is gated, and the
verification levels a capability must clear before it is called Supported.
Roadmap items are tracked in GitHub and are not release claims.

## Status definitions

Status terms follow the support-level taxonomy defined in
[SUPPORT_MATRIX.md](../guides/SUPPORT_MATRIX.md) (Supported, Preview, Experimental,
Community-tested, Research-only, Unsupported, Roadmap). One term used here
marks *audience* rather than maturity and composes with a level:

- **Internal:** service-to-service contract, not a public client API.

## User-facing capabilities

| Capability | Status | Minimum verification level |
|---|---|---|
| Python CLI installation and command dispatch | Supported | Hermetic and install matrix |
| TUI chat, file view, pipeline view, and cancellation | Supported | Hermetic Go race tests and local integration |
| Proxy `/v1/agent`, `/events`, `/cancel`, health, readiness, and model listing | Supported | Hermetic Go race tests and local integration |
| Proxy OpenAI chat-completions passthrough | Supported | Local integration |
| Workspace file tools and sandboxed command verification | Removed (#1146): no install runs the 3.x services atlas-proxy and sandbox, and the client owns the tools | None |
| V3 candidate generation and selection for Python | Supported — release-blocked (see below) | Hermetic unit tests and hardware integration |
| V3 verification for non-Python syntax/toolchain checks | Supported | Hermetic unit tests and sandbox integration |
| V3 project build-command verification | Experimental | Hermetic overlay tests plus container integration |
| Model registry list, recommend, install, remove, and verify | Supported | Hermetic CLI tests and hardware integration for inference |
| Lens compatibility check and build (rebuild with `atlas lens build --force`) | Supported for registry entries with compatible artifacts | Hermetic tests and hardware integration |
| Lens and ASA artifact publishing | Experimental | Hermetic CLI tests plus maintainer review workflow |
| ASA compatibility check and build | Experimental | Hermetic tests and hardware integration |
| CUDA backend | Supported | Hardware integration (maintainer hardware) |
| ROCm backend | Community-tested | Community hardware validation (SUPPORT_MATRIX § inference backends) |
| Apple Metal backend | Supported | Maintainer hardware (macOS hybrid) |
| Vulkan backend | Preview | Smoke-tested (lavapipe boot path); no real-GPU validation yet |
| Intel SYCL and multi-GPU backends | Roadmap | None until implemented |
| Browser or visual verification | Roadmap | None until implemented |

**Release-blocked:** V3 candidate generation and selection. Its automated
check is the V3-selection assertions of `tests/e2e`, and no release is
qualified against this row until that check passes. V3 runs for every work
request whose file clears the cost rules
([CANDIDATE_POLICY.md](../reference/CANDIDATE_POLICY.md#when-the-producer-is-not-consulted-at-all)).

## Service contracts

| Service surface | Status | Notes |
|---|---|---|
| Sandbox health, languages, execute, syntax-check, shell, and background jobs | Internal | Called by proxy and V3; direct host use is a developer workflow |
| V3 generate, plan, and health | Internal | `/v3/generate` is the proxy integration path |
| V3 structural edit, symbol index, and complexity endpoints | Experimental (Internal) | Tree-sitter availability determines capability |
| Geometric Lens `/health`, `/ready` and `/internal/*` endpoints | Internal | Every lens route is internal to the stack; the proxy and v3-service are the only callers |
| llama-server inference, completion, embedding, and health | Internal (upstream llama.cpp contract, qualified against the pinned revision) | — |

A feature is Supported once it has been validated on representative hardware
(maintainer-recorded or automated) and, where an automated check exists, that
check passes; the SUPPORT_MATRIX levels govern. Hardware rows cite their
recorded evidence in the SUPPORT_MATRIX.

## Verification

ATLAS separates checks by whether they run on a normal development machine or
require containers, a model, or specific hardware.

### Developer gate

Run the default gate from the repository root:

```bash
python scripts/ci/production-readiness.py
```

The required checks cover test integrity, Python compilation and unit tests,
Go race tests and vet for the proxy and TUI, staticcheck for both, mypy, and a
Dockerfile-source check — 13 gates in all. `min-python` sits alongside
`python-compile`: compilation proves the tree parses on whichever interpreter
is running, while `min-python` compares it against the `requires-python` floor
in `pyproject.toml`. The distinction matters for syntax that parses on every
version but is only *evaluated* correctly on newer ones — a PEP 604 annotation
(`str | None`) is valid syntax on 3.9 and raises `TypeError` at import, which
`compileall` cannot see and the CI test matrix misses because it never runs
3.9: it runs the tests of each container on that container's Python (3.13),
the other tests on 3.12, and the separate perf-gate job on 3.11. Adding `from __future__ import annotations` to the file clears it. They do not require a GPU, model
download, or running ATLAS services. The developer gate also includes contract
tests for V3 language-aware syntax verification and sandbox overlay behavior.
Full project build-command qualification still belongs to the container and
release levels because it depends on the selected project's dependencies and
toolchain state.

Candidate staging is verified against a **real executor process**, not a stub,
by the optional `staging-executor` gate. Isolation, `finally` teardown, and the
before/after workspace observation are properties of the running executor, and
a stub can only assert the contract was honoured rather than that it is:

```bash
python scripts/ci/production-readiness.py --only staging-executor
python scripts/ci/staging-integration.py          # the same thing, directly
python scripts/ci/staging-integration.py --keep   # leave the executor running
```

The runner starts `services/sandbox/executor_server.py` on a free port against a
throwaway workspace, points the proxy at the same directory (the alignment
production requires), runs `services/proxy/internal/app/evidence_staging_integration_test.go`, and tears it
down. Without `ATLAS_STAGING_SANDBOX_URL` and `ATLAS_STAGING_SANDBOX_WORKSPACE`
those Go tests skip with a reason naming what to set — they never pass silently.

Optional checks run when their tools are installed. Missing optional tools are
reported as `unavailable`, not as successful checks. A missing tool becomes a
failure when its gate is selected explicitly:

```bash
python scripts/ci/production-readiness.py --only ruff
python scripts/ci/production-readiness.py --only compose
```

Use `--list` to see the available gates and `--json` for machine-readable
results. CI runs the same named gates after installing their dependencies.

### Verification levels

| Level | Purpose | Hardware or services |
|---|---|---|
| Hermetic | Unit, static, race, and configuration checks | No GPU, model, or running services |
| Local integration | HTTP, SSE, cancellation, and process lifecycle | Locally built binaries; no model where possible |
| Container integration | Compose networking, health, filesystem mounts, and sandbox behavior | Docker |
| Hardware integration | Real inference, embeddings, Lens compatibility, and accelerator behavior | Supported accelerator and registry model |
| Release qualification | Clean install plus all applicable levels and artifact checks | Declared release hardware matrix |

Hardware-dependent checks must name the model and accelerator used. For the
canonical Apple Silicon path, use the registry entry selected by `atlas model
recommend`; release qualification should record the exact registry name, GGUF
hash status, backend, context size, and service image digests.

### Skip policy

- A required dependency missing from a selected gate is a failure.
- An optional dependency missing from the default developer gate is
  `unavailable`.
- A hardware test skipped because the required hardware is absent is
  `unavailable`; it does not count as a pass.
- A supported release cannot be qualified while a required release gate is
  failed or unavailable.

### Checks for 4.0.0 on ROCm, Vulkan and K3s

llama-server runs as a set account since this cycle, and this has not run on an
AMD or a Vulkan GPU or on K3s. Before 4.0.0, on a host of each kind:

- `atlas init` writes `ATLAS_VIDEO_GID`, `ATLAS_RENDER_GID` and
  `ATLAS_LLAMA_USER`, and llama-server, as the installing user, reaches the GPU
  through them.
- An install upgraded from 3.1.7, by `git pull` then `atlas upgrade`, keeps the
  GPU as root, and still reaches it as the installing user after `atlas init
  --reconfigure`.
- On ROCm, the bootstrap's steering build writes its vector to the models
  folder as the installing user.
- On K3s, llama-server starts as uid 1001 from the template's `securityContext`
  and reaches the GPU.

### Rollback check for 4.0.0

`atlas rollback` returns an install to the release that ran before the last
`atlas upgrade`. It has not run on a real install since the images moved to
`ghcr.io/inferstep` in 3.1.4. Its tests mock every Docker step.

The restore point keeps a copy of `.env`. In the 3.1.7 command line (run 1),
and in the 4.0 command line for a restore point of a 4.x install, `atlas
rollback` with no argument does not use it. The command reads `previous_tag`
from the restore point and then does what `atlas rollback --to <tag>` does
(`run_rollback` in `atlas/upgrade_engine.py`):

1. It checks the image signatures for the owner that `.env` names.
2. It changes `ATLAS_IMAGE_TAG` in `.env`.
3. It runs `docker compose pull`, with a timeout of 3600 s
   (`ATLAS_UPGRADE_PULL_TIMEOUT`). Then it runs `docker compose up -d`, with
   a timeout of 600 s.
4. It waits for the proxy's `/ready`.

For a restore point of a 3.x install, the 4.0 command line does not do these
steps. It copies the `.env` backup back byte for byte, starts and stops no
service, prints the checkout text and exits 1 (`env_backup_of_3x_install` and
`run_rollback` in `atlas/upgrade_engine.py`). `atlas rollback --to` a tag that
starts with `3.` changes nothing. The way back is then the checkout of
[OPERATIONS.md](../guides/OPERATIONS.md#an-upgrade-from-31x).

The code leaves these questions, which only a real run answers:

- The upgrade moves a legacy `ATLAS_GHCR_OWNER=itigges22` to `inferstep`.
  The rollback does not move it back, and `inferstep` has no 3.1.3 images.
  Run 1 shows what the pull does then.
- Every service has a `build:` section. When the pull fails, Compose may build
  the images from the checkout under the previous release's tag.
- The rollback moves neither the checkout nor the CLI, so in run 1 the 3.1.3
  images run under the 3.1.7 compose file.

The pass conditions below describe a correct rollback. Do not change them to
fit the current code: the run records each difference as a failure.

The conditions of run 2 differ for another reason: release 4.0 cannot start a
3.1.x release ([#1146](https://github.com/inferstep/ATLAS/issues/1146)). So the
correct way back from 4.0 to 3.1.x is the checkout of
[OPERATIONS.md](../guides/OPERATIONS.md#an-upgrade-from-31x), section "An
upgrade from 3.1.x". Run 2 checks that way back. Run 1 keeps its conditions.

Run the check twice, on a Linux CUDA host. Start run 1 only after the
code-health work ([#262](https://github.com/inferstep/ATLAS/issues/262)) and
its follow-ups are finished:

| Run | When | `PREV` | `PREV_OWNER` | `NEXT` |
|---|---|---|---|---|
| 1 | After the code-health work | `3.1.3` | `itigges22` | `3.1.7` |
| 2 | Once the candidate is tagged (release process, step 2) | `3.1.7` | `inferstep` | `4.0.0-rc.N` |

Each run has two cases:

- **Case A:** the previous images stay on the host.
- **Case B:** the previous images are removed before the upgrade, so the
  restore point holds no image (`previous_digests` in
  `.atlas-upgrade/restore-point.json` is `{}`) and the rollback has to pull
  them.

Each upgrade names its target with `atlas upgrade --to <release>`, not the
default `latest`. After a refresh of a mutable tag, `atlas rollback` cannot
return to the earlier images
([OPERATIONS.md](../guides/OPERATIONS.md#automated-upgrade-atlas-upgrade)),
and `latest` never points at a candidate.

The host needs git, Python 3.9 or newer with `venv`, Docker with the Compose
and Buildx plugins, `jq`, `curl` and cosign 3. The upgrade and the rollback
check the image signatures with cosign 3; without it, set `ATLAS_UPGRADE_SKIP_VERIFY=1` and say
so in the record. Stop any other ATLAS stack on the host first, since this one
uses the same ports. Keep one shell for the whole run: every step reads its
variables.

**1. Install the previous release**, once per run. The folder name
`atlas-rollback` is also the Compose project name, so this stack cannot touch
the containers of another install:

```bash
PREV=3.1.3 PREV_OWNER=itigges22 NEXT=3.1.7   # run 2: PREV=3.1.7 PREV_OWNER=inferstep NEXT=4.0.0-rc.N
CHECK=~/rollback-check/$NEXT
export PYTHONUNBUFFERED=1   # keeps the CLI's lines in order with Docker's in the logs
git clone https://github.com/inferstep/ATLAS.git "$CHECK/atlas-rollback"
cd "$CHECK/atlas-rollback"
python3 -m venv "$CHECK/venv" && . "$CHECK/venv/bin/activate"
git checkout "v$PREV" && pip install -e .
atlas init --yes --image-tag "$PREV" --ghcr-owner "$PREV_OWNER"
grep -E '^ATLAS_(GHCR_OWNER|IMAGE_TAG)=' .env
```

The `grep` shows `ATLAS_GHCR_OWNER=$PREV_OWNER` and `ATLAS_IMAGE_TAG=$PREV`.
`atlas init --models-dir <dir>` reuses a models folder you already have.

**2. Start each case on the previous release**, case A first. The CLI comes
from the checkout, so `pip install -e .` follows every `git checkout`. If case
A failed, copy `$CHECK/case-A/env-before` back to `.env` before case B.
`--remove-orphans` removes the containers that the compose file of `v$PREV`
does not name: a failed case A of run 2 can leave 4.0 containers that hold the
port 8090. The list of image IDs is for step 4 and for case A of run 2. Run 2
takes the doctor baseline here, from the `v$PREV` command line (see step 3).

```bash
CASE=A   # then CASE=B
OUT=$CHECK/case-$CASE && mkdir -p "$OUT"
git checkout "v$PREV" && pip install -e .
docker compose pull && docker compose up -d --remove-orphans && echo "started"
deadline=$((SECONDS + 600))
until curl -fsS -m 5 -o /dev/null http://localhost:${ATLAS_PROXY_PORT:-8090}/ready; do
  if [ "$SECONDS" -ge "$deadline" ]; then echo "not ready after 600 s"; break; fi
  sleep 5
done
docker compose images | tee "$OUT/images-before.txt"
docker compose images --format json | jq -r '.[].ID' | sort -u > "$OUT/prev-image-ids.txt"
atlas doctor --json > "$OUT/doctor-before.json"   # run 2 only
```

If `started` does not appear, or the wait prints `not ready after 600 s`, the
previous release did not start. Save the diagnostics with these commands.
Then stop the case and record it as a failure.

```bash
docker compose ps -a > "$OUT/start-ps.txt"
docker compose logs --no-color > "$OUT/start-logs.txt"
```

**3. Move the checkout to the new release and take the baseline.** An
operator updates the checkout before `atlas upgrade`
([OPERATIONS.md](../guides/OPERATIONS.md#what-an-upgrade-can-and-cannot-touch)). The baseline runs
`atlas doctor` from the same command line as the check after the rollback: in
run 1 the `v$NEXT` command line, in run 2 the `v$PREV` one. So run 1 takes it
here, and run 2 took it in step 2:

```bash
git checkout "v$NEXT" && pip install -e .
atlas doctor --json > "$OUT/doctor-before.json"   # run 1 only
cp .env "$OUT/env-before"
```

**4. Case B only: remove the previous images.** Removing them by ID removes
every tag they have, so the rollback or the way back has to download them
again. No `atlas` command runs between the two checkouts, so they need no
`pip install -e .`:

```bash
git checkout "v$PREV"   # the compose file of v$PREV names each service that runs
docker compose down
git checkout "v$NEXT"
xargs docker image rm -f < "$OUT/prev-image-ids.txt"
```

**5. Upgrade:**

```bash
atlas upgrade --to "$NEXT" --yes 2>&1 | tee "$OUT/upgrade.txt"
cp .atlas-upgrade/restore-point.json "$OUT/"
jq '{previous_tag, target_tag, previous_digests, env_backup}' "$OUT/restore-point.json"
```

Run 1: the upgrade ends with `Upgraded to $NEXT.` In the restore point,
`previous_tag` is `$PREV`, `target_tag` is `$NEXT`, `env_backup` names a file
in `.atlas-upgrade/`, and `previous_digests` holds the five image IDs in case
A and `{}` in case B. An upgrade that fails restores the previous release by
itself; that is a failure of the run, and the rollback was not tested.

Run 2: `upgrade.txt` holds `Release 4.0 cannot start a 3.1.x release.` and ends
with `Upgraded to $NEXT.` `previous_tag`, `target_tag` and `env_backup` are as
in run 1. Run 2 sets no condition on `previous_digests`, because the rollback
of a 3.x restore point does not read it. An upgrade that fails puts `.env`
back and starts no service; that is a failure of the run.

**6. Roll back:**

```bash
git describe | tee "$OUT/git-describe.txt"
time atlas rollback --yes 2>&1 | tee "$OUT/rollback.txt"
echo "exit ${PIPESTATUS[0]}"
```

`git describe` prints `v$NEXT`: the rollback runs from the new release's
checkout and does not move it.

Run 1: the command prints `Rolled back to $PREV.` and `exit 0`. Run 2: it
prints `exit 1`. `rollback.txt` holds `put .env back from the restore point of
the 3.x install` and `Release 4.0 cannot start a 3.1.x release.`, and it does
not hold `Rolled back to`.

**7. Run 2 only: go back by the checkout.** These are the commands of
[OPERATIONS.md](../guides/OPERATIONS.md#an-upgrade-from-31x), section "An
upgrade from 3.1.x", with the variables of the check. The `grep` prints
`ATLAS_IMAGE_TAG=$PREV`. The last line, `pip install -e .`, is for the check
only, so that step 8 runs the `v$PREV` command line. It is not part of the way
back:

```bash
grep ^ATLAS_IMAGE_TAG= .env
git checkout "v$PREV"
{ time docker compose up -d --remove-orphans; } 2>&1 | tee "$OUT/way-back.txt"
deadline=$((SECONDS + 600))
until curl -fsS -m 5 -o /dev/null http://localhost:${ATLAS_PROXY_PORT:-8090}/ready; do
  if [ "$SECONDS" -ge "$deadline" ]; then echo "not ready after 600 s"; break; fi
  sleep 5
done
pip install -e .
```

**8. Check.** `docker ps` lists each container of the project, also a
container that the current compose file does not name:

```bash
cmp "$OUT/env-before" .env && echo ".env is as before the upgrade"
docker ps --filter label=com.docker.compose.project=atlas-rollback --format '{{.Names}} {{.Image}}'
curl -sS -m 10 -o /dev/null -w '%{http_code}\n' http://localhost:${ATLAS_PROXY_PORT:-8090}/ready
docker compose images | tee "$OUT/images-after.txt"
atlas doctor --json > "$OUT/doctor-after.json"
diff <(jq -r '.checks[] | "\(.name): \(.status)"' "$OUT/doctor-before.json") \
     <(jq -r '.checks[] | "\(.name): \(.status)"' "$OUT/doctor-after.json")
```

Case A, the images are the ones that ran before the upgrade. Run 1 compares
them with the restore point's `previous_digests`. Run 2 compares them with
`prev-image-ids.txt` of step 2:

```bash
jq -r '.previous_digests[]' "$OUT/restore-point.json" | sort -u > "$OUT/ids-before.txt"   # run 2: cp "$OUT/prev-image-ids.txt" "$OUT/ids-before.txt"
docker compose images --format json | jq -r '.[].ID' | sort -u > "$OUT/ids-after.txt"
diff "$OUT/ids-before.txt" "$OUT/ids-after.txt" && echo "same images as before the upgrade"
```

Case B, each image that a container runs came from the registry and was not
built from the checkout:

```bash
docker compose images --format json | jq -r '.[] | "\(.Repository) \(.Tag)"' | sort -u |
while read -r repo tag; do
  digest=$(docker buildx imagetools inspect "$repo:$tag" --format '{{.Manifest.Digest}}')
  if docker image inspect "$repo:$tag" --format '{{join .RepoDigests "\n"}}' | grep -qxF "$repo@$digest"
  then echo "pulled: $repo:$tag"; else echo "NOT the registry's image: $repo:$tag"; fi
done
```

Run 1: the case passes when all of these hold:

- `atlas rollback --yes` prints `Rolled back to $PREV.` and `exit 0`.
- `cmp` finds no difference: `.env` is byte-identical to the copy taken before
  the upgrade, so the owner and the tag are back.
- Each container runs `ghcr.io/$PREV_OWNER/atlas-<name>:$PREV`.
- Case A: the image IDs are the restore point's `previous_digests`.
- Case B: every image prints `pulled:`, so it has a `RepoDigests` entry equal
  to the registry's digest for the tag. An image built on the host has none.
- `/ready` returns `200`.
- The doctor `diff` prints nothing, or only checks that got better (from fail
  to warn or pass, from warn to pass). A check that got worse, or that skips,
  appears or is missing only after the rollback, fails the case.

Run 2: the case passes when all of these hold:

- `upgrade.txt` holds `Release 4.0 cannot start a 3.1.x release.` and
  `Upgraded to $NEXT.`
- `atlas rollback --yes` gives `exit 1`. It prints `put .env back from the
  restore point of the 3.x install` and `Release 4.0 cannot start a 3.1.x
  release.`, and it does not print `Rolled back to`.
- Step 7 does not print `not ready after 600 s`.
- `cmp` finds no difference: `.env` is byte-identical to the copy taken before
  the upgrade, so the owner and the tag are back.
- Each container of the project runs `ghcr.io/$PREV_OWNER/atlas-<name>:$PREV`.
  There are five containers, and no container runs a `$NEXT` image.
- Case A: the image IDs are the IDs in `prev-image-ids.txt`.
- Case B: every image prints `pulled:`, so it has a `RepoDigests` entry equal
  to the registry's digest for the tag. An image built on the host has none.
- `/ready` returns `200`.
- The doctor `diff` prints nothing, or only checks that got better (from fail
  to warn or pass, from warn to pass). A check that got worse, or that skips,
  appears or is missing only after the rollback, fails the case. Both sides
  come from the `v$PREV` command line.

Record for each case, besides pass or fail:

- The rollback's wall time, the `real` line of `time`.
- Run 2: the wall time of the way back, the `real` line in `way-back.txt`.
- Case B: the size of the pulled images, the `SIZE` column of
  `images-after.txt`. In run 1, the rollback's pull has a timeout of 3600 s.
- `git describe` of the checkout during the rollback.
- The GPU, the model (`ATLAS_MODEL_FILE` in `.env`), `docker compose version`,
  and whether the signatures were checked or skipped.

Post the record of each run on
[#211](https://github.com/inferstep/ATLAS/issues/211). Each failure gets its
own GitHub issue that links #211 and includes the command output (the files in
`$OUT`). #211 closes only when both runs pass, or when every problem has its
own issue.

## Branches and versions

`dev` is the 4.0 development line.
Until 4.0.0 ships, `main` stays on 3.1.x and receives security fixes only.
Release 3.2.0 will not ship. Release 4.0.0 will deliver a fully capable and reliable ATLAS.
The release requires a full research-grade benchmark and proof that ATLAS can complete long tasks reliably.

The 3.x agent loop receives security fixes only until its removal.
[Architecture decision 0015](../adr/0015-the-agent-loop-is-deleted.md) schedules removal after the endpoint passes Phase 2 acceptance.

| Branch | Job | Gets code by | Artifacts |
|---|---|---|---|
| `dev` | Integration | Pull requests, merged by the merge queue | `:dev` and a `:sha-<commit>` image per push |
| `staging` | Release candidate | Fast-forward from `dev`, by the release step | `vX.Y.Z-rc.N` tag, RC images |
| `main` | Released | Fast-forward from `staging` after qualification, by the release step | Signed `vX.Y.Z` tag, `:latest`, version images |

Contributors always target `dev`. Commits get no version: each one gets a
`sha-*` image and moves `:dev`. A version is decided at release
time by what the release contains (semantic versioning):

- any breaking change → **MAJOR**
- otherwise any `feat` → **MINOR**
- only fixes → **PATCH**

**Breaking** means a change to a CLI flag, a config key, the API or SSE
contract, or on-disk state, or dropping a supported backend. Breaking
changes need an RFC (see [GOVERNANCE](../../.github/GOVERNANCE.md#proposals-rfc--adr--epic)).

Image tags drop the `v`: the git tag `v4.0.0` publishes `:4.0.0`,
`:v4.0.0` and `:4.0`. A release candidate `v4.0.0-rc.1` publishes
`:4.0.0-rc.1` and `:v4.0.0-rc.1` only, never `:4.0` or `:latest`.

The changelog section of a release comes from the "What users will
notice" part of each pull request since the last tag, through
`python3 scripts/release/release_changelog.py --version X.Y.Z`. The type in
the title of each pull request gives the first word of its entry. The
`pr title` check runs the same rules on each pull request, so a part that
the release cannot use fails before the merge.

## Release rhythm

Minor releases ship **when `dev` is ready**; there's no fixed calendar.
Patch and security releases ship whenever they're needed. A release
candidate stays on `staging` for **at least 3 days** before it becomes a
release.

## The release step

No account can push to `dev`, `staging` or `main`, and no account can skip
a required check ([GOVERNANCE](../../.github/GOVERNANCE.md#change-flow)). The merge
button of a pull request squashes or rebases, so it makes new commits. A
release needs the commit itself to land in two cases:

- `staging` and `main` move forward by fast-forward, so that the released
  commit is the one that was tested and built;
- after a hotfix, `main` is merged back into `dev` with a merge commit.

`scripts/setup/release_step.py` does both. It makes one push:

1. Open a pull request from the commit's branch into the target branch.
   Do not use its merge button. The pull request ties the push to a
   reviewable change, and on `main` and `dev` it runs the required checks.
2. Wait until every required check is green on the head commit.
3. Check, changing nothing:
   `python scripts/setup/release_step.py main <full commit id>`.
   It stops unless the commit is the head of an open pull request to that
   branch, the pull request is not a draft, every required check is green on
   it, the push is a fast-forward, and the rulesets are in their normal state.
   If it reports a draft, mark the pull request as ready for review, because
   GitHub refuses the push of a draft. Then do the check again.
4. Push: the same command with `--apply`. It opens the rules that stop the
   push, pushes the commit, and closes the rules again, also when the push
   fails. GitHub then shows the pull request as merged.

What the step opens: on `staging` and `main` the review rule, because
nobody can approve the release owner's own pull request, and the
linear-history rule when the range holds a merge commit. On `dev` the rule
that holds the merge queue. The required checks are never opened: GitHub
refuses a commit that has not passed them, even while the step runs.

The step needs admin rights on the repository, and each use needs the
release owner's approval. Hold other merges into the target branch until
it is done, so that the pull request's head stays the commit that was
checked. Every use is on record under **Settings → Rules** (the ruleset
history and the rule insights).

Follow the [weekly maintainer checklist](gates.md#weekly-maintainer-checklist)
to review the rule results for `dev` and `main`.
Record each release exception with its release approval and event evidence.

**Status:** on this repository the step has fast-forwarded `main` to the
release commit of 3.1.7 ([#615](https://github.com/inferstep/ATLAS/pull/615)),
and merged `main` back into `dev`
([#626](https://github.com/inferstep/ATLAS/pull/626)).

## Release process

Publishing is gated by the `production` environment
(`scripts/setup/environments.sh`). Only after the release owner approves
the waiting deployment does the pipeline move `:latest` or a version tag.
`dev` pushes deploy to `dev` and release-candidate tags to `staging`,
without approval. Each promotion leaves a timestamped deployment record.
[Release safety steps](#release-safety-steps) tells what the workflows do
for the approval, the digests and the attestations.

**Before the 4.0.0 candidate.** The live rules of `staging` and `main`
may still require `pytest (tests/v3)` and `pytest (tests/cli)`. These are
the names that the test jobs had before their folders were renamed on
`dev`. A `dev` commit reports `pytest (tests/v3-service)` and
`pytest (tests/atlas)` instead. With the old names, step 2 stops, because
the release step finds no green check under them.
`scripts/setup/rulesets.sh` on `dev` already writes the new names for all
three branches. The release owner applies it before step 2. First, from a
checkout of `dev`, run `scripts/setup/rulesets.sh --dry-run`. Make sure
that only "Release branches: required checks" changes, and only by those
check names. Find the cause of any other difference before you continue.
Then run `scripts/setup/rulesets.sh`. Last, run the dry run again: it must
say that 10 of 10 are the same as the live rulesets.

1. **Notes.** On `dev`, bump the "Applies to" line at the top of
   [SUPPORT_MATRIX.md](../guides/SUPPORT_MATRIX.md). Then make the
   `CHANGELOG.md` section in this order. First, run
   `python3 scripts/release/release_changelog.py --version X.Y.Z` and read
   the section that it prints and the list beside it. Next, run it again
   with `--write`. Then, for each pull request under "TO DECIDE BY HAND",
   write its entry in the section or leave it out.
2. **Candidate.** Fast-forward `staging` to that `dev` commit with
   [the release step](#the-release-step): open a pull request from `dev`
   into `staging`, then run `release_step.py staging <commit>`. No
   workflow runs for a pull request into `staging`. The checks are the
   ones the commit passed in the merge queue on `dev`. Check out
   `staging` and run `scripts/release/release-tag.sh vX.Y.Z-rc.1`. It warns that
   you're not on `main`; answer `y`, since candidates are tagged on
   `staging`. Push the tag. See
   [Signed release tags](#signed-release-tags).
   Only after the tag build's `promote moving tags` job is green, publish
   a GitHub pre-release for the tag:

   ```bash
   gh release create vX.Y.Z-rc.N --verify-tag --prerelease \
     --title vX.Y.Z-rc.N --notes "Release candidate of vX.Y.Z."
   ```

   When you publish the pre-release, GitHub runs `release-files.yml`.
   This workflow attaches the image list `atlas-X.Y.Z-rc.N-images.txt`
   and its keyless cosign bundle `atlas-X.Y.Z-rc.N-images.txt.sigstore.json`.
   If `release-files.yml` fails with `no image`, run it again when the
   `promote moving tags` job is green.
3. **Test.** Keep the candidate on `staging` for at least 3 days. Qualify
   it per the verification levels above, on release hardware. Make sure
   that the pre-release shows the image list and its bundle. Download the
   two files. Make sure that `cosign verify-blob` passes on them with the
   candidate tag (see [Signed release tags](#signed-release-tags)). A fix
   found now lands on `dev` and is promoted again as `-rc.2`.
4. **Release.** Fast-forward `main` to `staging` with the release step:
   open a pull request from `staging` into `main`, wait for its checks,
   then run `release_step.py main <commit>`. In the build run for that
   push, approve the waiting `production` deployment: **Actions → the
   run → Review deployments → production → Approve**. This moves
   `:latest`.
5. **Tag.** Check out `main`, cut and push the signed `vX.Y.Z` tag, then
   approve the tag build's `production` deployment the same way. This
   publishes `:X.Y.Z`, `:vX.Y.Z` and `:X.Y`, and `verify-tags` checks the
   signature. Then check the attestation of each of the six images of the
   new version tag:

   ```bash
   failed=""
   for svc in proxy v3 lens sandbox llama llama-vulkan; do
     gh attestation verify "oci://ghcr.io/inferstep/atlas-${svc}:X.Y.Z" --repo inferstep/ATLAS ||
       failed="$failed atlas-$svc"
   done
   if [ -n "$failed" ]; then echo "Attestation check failed for:$failed"; false; fi
   ```

   The commands check all six images, then name each image that failed.
   A failed check stops the release before step 6, the announcement. Find
   the cause first ([Build attestation](#build-attestation)).
6. **Announce** the release (GitHub release, Discussions Announcements).
   Publishing the GitHub release runs `release-files.yml`, which attaches
   `atlas-X.Y.Z-images.txt` (every image digest of the release) and its
   keyless cosign bundle `atlas-X.Y.Z-images.txt.sigstore.json`.

**Rolling back images.** The `alias` option of `build-images` (run it
manually from `main`; it also needs `production` approval) repoints every
service's tag at an earlier one, e.g. `alias_tag: 4.0.0=latest` puts
`:latest` back on 4.0.0. Nothing is rebuilt.
From 4.0.0, also give `alias_digests`: the six lines of the release's
`atlas-X.Y.Z-images.txt`, separated by spaces. Then no tag moves unless
each source tag points at the digest in the file. With an empty
`alias_digests`, the job does not compare digests. For example, the
commands below check the file's signature, as
[Signed release tags](#signed-release-tags) shows. Each command runs only
when the command before it passed:

```bash
gh release download v4.0.0 --pattern 'atlas-4.0.0-images.txt*' &&
cosign verify-blob --bundle atlas-4.0.0-images.txt.sigstore.json \
  --certificate-identity https://github.com/inferstep/ATLAS/.github/workflows/release-files.yml@refs/tags/v4.0.0 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  atlas-4.0.0-images.txt &&
digests=$(tr '\n' ' ' < atlas-4.0.0-images.txt) &&
[ -n "$digests" ] &&
gh workflow run build-images.yml --ref main -f alias_tag=4.0.0=latest \
  -f alias_digests="$digests"
```

## Release safety steps

Issue [#361](https://github.com/inferstep/ATLAS/issues/361) asks for three
safety steps for a release. This section tells what the workflows do today
for each step. The jobs named here are in
`.github/workflows/build-images.yml`.

### Approval

`scripts/setup/environments.sh` makes the `production` environment. Its
required reviewer is the release owner. `production` accepts runs only from
the branch `main` and from `v*` tags.

- The `promote` job waits in `production` for a push to `main` and for a
  `vX.Y.Z` tag.
- The `alias` job always waits in `production`.
- A push to `dev` deploys to `dev`, and a release-candidate tag
  (`vX.Y.Z-rc.N`) deploys to `staging`. Neither needs approval.

### Promotion and rollback by digest

The `build` job pushes each image as `:sha-<commit>`, with the first 7
characters of the commit. The `promote` job then copies the manifest that
`:sha-<commit>` points at to the moving tags. It copies the tag, not the
digest that the `build` job pushed. The `promote` job builds no image.

A push of a `vX.Y.Z` tag builds the release commit again, and pushes
`:sha-<commit>` again. Thus `:latest` and `:X.Y.Z` are two builds of the
same commit, with different digests. For example, for 3.1.7:

- `atlas-proxy:latest` is `sha256:0bc6c091…`, and `atlas-proxy:3.1.7` is
  `sha256:2c21e26a…`. Both images carry the label of commit `d57d259`.
- `atlas-proxy:sha-d57d259` now points at the `:3.1.7` digest.
- Each of the other five images also has two digests.

The `alias` job moves a tag by digest. It reads the digest of each of the
six source tags, then copies those digests. With `alias_digests`, it moves
no tag unless each source tag points at the digest given for its image.
These two checks are in the `dev` copy of the workflow. Because `alias` runs
from `main`, they apply from the 4.0.0 release. Until then, `alias` on
`main` copies the source tag.

### Build attestation

The `build` job has the step "Attest where the image was built"
(`actions/attest`). After each push, the step makes a signed SLSA (Supply-chain
Levels for Software Artifacts) provenance attestation for the pushed digest.
The attestation names the repository, the workflow, the commit and the
digest. GitHub keeps the attestation, and the step also pushes it beside the
image. A pull request makes no attestation, because it pushes no image.

The step uses three permissions of the `build` job:

- `id-token: write`, to sign the attestation as this workflow. The cosign
  signature also uses it.
- `attestations: write`, to keep the attestation at GitHub.
- `packages: write`, to push the attestation beside the image. The image
  push also uses it.

Check an image:

```bash
gh attestation verify oci://ghcr.io/inferstep/atlas-<svc>@<digest> --repo inferstep/ATLAS
```

Images up to 3.1.7 have no attestation. `dev` images since
[#475](https://github.com/inferstep/ATLAS/pull/475) have one. Release images
have one from 4.0.0, when the step gets to `main`.

## Hotfixes

When `dev` isn't releasable and a released version needs a fix:

1. A maintainer branches `hotfix/X.Y.Z` from `main` (only maintainers can
   create branches), puts the fix on it, and opens a pull request from it
   into `main`.
2. When the pull request's checks are green, fast-forward `main` to the
   hotfix commit with [the release step](#the-release-step), approve
   `production`, and tag `vX.Y.Z` (a patch).
3. Merge `main` back into `dev` so the next promotion stays a
   fast-forward: make the merge commit on a branch, open a pull request
   from it into `dev`, and when its checks are green run
   `release_step.py dev <commit>`. This is the one merge commit `dev`
   accepts.

Besides `dev`, `staging` and `main`, the repository holds only short-lived
branches: a maintainer's pull request, a hotfix, a merge-back.

## Signed release tags

Release tags (`vX.Y.Z`) are SSH-signed so their provenance is
verifiable, complementing the keyless **cosign** signatures on the
published image digests (build-images.yml). The two cover different
artifacts: cosign signs the container images, tag signing signs the
git release point.

Cut a release tag with the helper (it signs, verifies, and prints the
push command — it never pushes):

```bash
scripts/release/release-tag.sh v1.2.0 "release notes"
git push origin v1.2.0        # the deliberate release step
```

On push, `.github/workflows/verify-tags.yml` re-verifies the signature
against `.github/allowed_signers` and fails the tag if it is unsigned or
signed by an unlisted key.

### One-time signing setup (per maintainer machine)

```bash
ssh-keygen -t ed25519 -f ~/.ssh/atlas_release_signing -C "you@example"
# Give the key a passphrase when ssh-keygen asks for one. To add a
# passphrase to a key that has none: ssh-keygen -p -f ~/.ssh/atlas_release_signing
git config gpg.format ssh
git config user.signingkey ~/.ssh/atlas_release_signing.pub
git config gpg.ssh.allowedSignersFile .github/allowed_signers
# append "<your-git-email> <contents of atlas_release_signing.pub>" to
# .github/allowed_signers and commit it, then register the key so GitHub
# shows tags as Verified:
gh ssh-key add ~/.ssh/atlas_release_signing.pub --type signing \
    --title "atlas release signing"
```

With a passphrase, a person must type it to sign a tag. A passphrase does
not change the public key. So `.github/allowed_signers` and the key on
GitHub stay valid when you add one.

Verify any release tag locally:

```bash
git config gpg.ssh.allowedSignersFile .github/allowed_signers
git verify-tag v1.2.0
```

Verify a release's image list (from 4.0.0; download both files from the
release page), then check any image against it:

```bash
cosign verify-blob --bundle atlas-4.0.0-images.txt.sigstore.json \
  --certificate-identity https://github.com/inferstep/ATLAS/.github/workflows/release-files.yml@refs/tags/v4.0.0 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  atlas-4.0.0-images.txt
```

The tag at the end of `--certificate-identity` is the tag of the release
that you check: `vX.Y.Z`, or `vX.Y.Z-rc.N` for a candidate. For the
candidate `v4.0.0-rc.1`, the identity ends in
`.../release-files.yml@refs/tags/v4.0.0-rc.1`, and the files are
`atlas-4.0.0-rc.1-images.txt` and its bundle.

Release tags from [`v3.1.3`](https://github.com/inferstep/ATLAS/releases/tag/v3.1.3)
on are signed with the key in `.github/allowed_signers`, so `git verify-tag`
passes on them and GitHub shows them as **Verified**.
