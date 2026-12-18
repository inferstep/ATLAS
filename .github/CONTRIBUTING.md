# Contributing to ATLAS

This page takes you from wanting to help to a change of yours in a release.
If something here is unclear or wrong, that's a bug. Open a Documentation
issue.

**Quick links:** [Start Here](https://github.com/orgs/inferstep/projects/1/views/1) (issues ready for newcomers) ·
[Roadmap board](https://github.com/orgs/inferstep/projects/1) ·
[ARCHITECTURE](../docs/reference/ARCHITECTURE.md) ·
[Release 4.0 architecture](../docs/architecture/README.md) · [MAP](../docs/README.md#repository-map) ·
[Development workflow](#development-workflow) · [GOVERNANCE](GOVERNANCE.md) ·
[Security reports](SECURITY.md)

## 1. How ATLAS is organized

ATLAS is a local coding agent made of a few services: the Go agent loop
(`services/proxy/`), the terminal client (`clients/tui/`), the Python CLI (`atlas/`), the V3
candidate pipeline (`services/v3-service/`), the Geometric Lens (`services/geometric-lens/`),
the sandbox (`services/sandbox/`) and the llama.cpp images (`services/inference/`).
[The repository map](../docs/README.md#repository-map) says what every directory owns, and
[ARCHITECTURE.md](../docs/reference/ARCHITECTURE.md) explains how the pieces work
together.

Every change lands on `dev`. `dev` is promoted to `staging` as a release
candidate, and `staging` to `main` as a release. See
[section 10](#10-after-your-change-merges).

## 2. Ways to help without writing code

- **Triage.** Try to reproduce a bug report, ask for what's missing, or
  point out a duplicate.
- **Docs.** Anything wrong, missing or unclear: open a Documentation
  issue, or send a pull request.
- **Hardware reports.** Run ATLAS on your GPU and report what happened,
  with your `atlas doctor` output. AMD (ROCm), Apple Silicon (Metal) and
  Vulkan reports help most; see [SUPPORT_MATRIX](../docs/guides/SUPPORT_MATRIX.md).
- **Trained artifacts** for a new model (see below).
- **Questions** go to [Discussions Q&A](https://github.com/inferstep/ATLAS/discussions/categories/q-a).

### Contributing trained artifacts (Lens / ASA)

ATLAS needs a Geometric Lens (`cost_field.pt`) and an ASA control vector
(`*.gguf`) for each base model, because both are coupled to the model they
were trained against. If you've trained them with `atlas lens build` /
`atlas asa build`, publish them with `atlas lens publish` /
`atlas asa publish`. That uploads to a Hugging Face repo you own and opens
a registry pull request. You don't need write access here, just a Hugging
Face account and write token. The walkthrough is in
[PUBLISHING.md](../docs/project/PUBLISHING.md).

## 3. Set up

**Without a GPU.** Most of ATLAS can be built and tested without a GPU or a
model: the quality gate, the unit tests, and the end-to-end tests, which use
a scripted fake llama-server. You need Python 3.12, Go 1.26 and git. The
tests install CI's own lock, which is made for Python 3.12; ATLAS itself
runs on Python 3.9 or newer.

Fork the repo first. The fork page copies only `main` unless you untick
**Copy the `main` branch only**. Either way works: the commands below take
`dev` from this repository.

```bash
git clone https://github.com/<you>/ATLAS.git
cd ATLAS
git remote add upstream https://github.com/inferstep/ATLAS.git
git fetch upstream
git checkout -b dev upstream/dev
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r .github/requirements/ci.txt
pip install --require-hashes -r .github/requirements/lens.txt
pip install --no-deps -e .
python scripts/ci/production-readiness.py
```

The lens lock, `.github/requirements/lens.txt`, gives the CPU-only torch that the lens tests need. The install downloads about 270 MB and uses about 1.1 GB of disk space. Without it, the required gate python-tests-lens reports unavailable, and `scripts/ci/production-readiness.py` exits 1. The lock is made for Python 3.12 on x86-64 Linux. On another system, install `services/geometric-lens/requirements.txt` instead.

**With a GPU.** Install the full stack with [SETUP.md](../docs/guides/SETUP.md). Then
use the dev mode in [Development workflow](#development-workflow), which runs your
working tree in the containers without a rebuild after every edit.

## 4. Run the quality gate

Before you push, run the checks your change needs:

```bash
make verify        # fast: the gates that cover the files you changed
make verify-full   # the same, plus the slow suites CI runs
```

It prints only what failed, each with how to fix it. To run it on every
push, install the hook in `.pre-commit-config.yaml` with
[prek](https://github.com/j178/prek) or pre-commit. The whole gate is:

```bash
python scripts/ci/production-readiness.py            # everything
python scripts/ci/production-readiness.py --list     # the gates
python scripts/ci/production-readiness.py --only ruff
```

CI runs the same gates, so a green run here usually means a green pull
request. An optional tool you haven't installed shows as `unavailable`,
not as a pass. A test gate that ran no test fails, also when its command
exited 0: every test skipped, a Go package with no test files, or a `-run`
pattern that matches nothing. More on tests is in [Testing](#testing).

To measure test coverage as CI does, name a directory for the reports
(the pytest gates need `pytest-cov`):

```bash
ATLAS_COVERAGE_DIR=coverage python scripts/ci/production-readiness.py --only python-tests
```

CI sends its coverage reports to [Codecov](https://app.codecov.io/gh/inferstep/ATLAS).
On a pull request it adds two statuses: the coverage of the whole project,
and of the lines you changed. They show numbers and do not fail the pull
request. Codecov does not comment. A branch that does not have `.github/codecov.yml`
yet uploads nothing; update it from `dev`.

CI also runs the SonarQube Cloud analysis (`sonar-project.properties`), and
Sonar adds its result to the pull request as a check of its own. A pull
request from a fork gets none ([When a check is red](#when-a-check-is-red)).

## 5. Find an issue

Open [Start Here](https://github.com/orgs/inferstep/projects/1/views/1).
It lists issues that are **Ready**, sized for newcomers, and unclaimed. The
[Help Wanted](https://github.com/orgs/inferstep/projects/1/views/2) view
shows every Ready issue. The board's fields mean:

| Field | Meaning |
|---|---|
| Status | Triage → Needs Design → Backlog → **Ready** → In Progress → In Review → Done, and Blocked at any step. Only Ready issues can be claimed. |
| Priority | P0 is most urgent, P3 least |
| Size | XS (under an hour) to XL (more than a week) |
| Contributor Level | Starter, Intermediate, Advanced, Maintainer-only |
| Hardware Needed | None means you don't need a GPU |
| Shepherd | The maintainer who answers your questions on that issue |

Ready means a maintainer wants the change and has written acceptance
criteria. Meet them and pass CI, and it merges.

**No Ready issue fits?** Small fixes under about 50 lines are welcome
without an issue. For anything bigger, open an issue first. A large pull
request without one may be closed with a pointer to do that.

## 6. Claim it

Comment `/claim` (alone, as the first line) on a Ready issue. The bot
assigns you, moves the card to In Progress, and replies with your Shepherd.
With more words on that line the bot claims nothing and tells you so: put
them on the lines below.

- One person per issue. You can hold **2** open claims, or **1** before
  your first merged pull request.
- Open a pull request within **10 days**, as a draft if it is not ready,
  and put `Closes #<issue>` on a line of its own in its description
  (`Refs #<issue>` when the issue must stay open). Without one the bot
  reminds you. After **14 days** without one, the claim is released and the
  issue is Ready again.
- Comment `/unclaim` any time to let it go. No hard feelings.

These numbers live in [.github/atlas-bot.yml](atlas-bot.yml).

## 7. Branches, commits and pull request titles

Fork the repo, then branch from `dev` in your fork, e.g. `fix/retry-loop`.

Pull request titles are
[conventional commits](https://www.conventionalcommits.org/) with the
component as scope. CI checks this, because the title becomes the commit
message on `dev` and the line in the release notes:

```
type(scope): summary
```

- **type**: `feat`, `fix`, `docs`, `chore`, `refactor`, `perf`, `test`,
  `build`, `ci`, `revert`, `style`
- **scope**: the component: `proxy`, `tui`, `cli`, `v3`, `lens`, `sandbox`,
  `inference`, `extensions`, `install`, `ci`, `docs`, `deps`, …
- **breaking change**: a `!` before the colon, e.g. `feat(proxy)!: …`, plus
  a `BREAKING CHANGE:` line in the description

Examples: `fix(proxy): stop the retry loop on a closed stream`,
`feat(tui): show the V3 candidate count`, `docs(setup): add the ROCm driver step`.

Use the same format for your commit messages where you can. The PR title
is what's kept.

## 8. Open a draft pull request early

Open a **draft** pull request against `dev` as soon as you have something.
It links you to the issue, lets your Shepherd help early, and keeps your
claim. Fill in the template: what changed, why, how you verified it, and
the hardware you ran it on (or "untested on hardware").

Under **What users will notice**, say what a user of ATLAS sees differently
after your change, in plain sentences or a list. If users notice nothing,
write only "Nothing." The changelog of a release is made from that part, and
the `pr title` check fails with the reason when the release cannot use it. A pull
request edits `CHANGELOG.md` only for a note a user must act on when upgrading,
under `[Unreleased]`.

GitHub sets **base** to `main` on a new pull request. Change it to `dev`
before you click **Create pull request**.

CI for a pull request from outside the org waits until a maintainer
approves the run. CI on a fork never gets the repository's secrets.

One check, **checks ran**, tests nothing itself. It waits for the other
workflows of your commit and fails when one of them did not start, when a
job that has no `if:` condition was skipped or cancelled, or when a required
check was skipped. Each of these would otherwise look like a pass. Its
output names what did not run and how to fix it; after you re-run a
cancelled workflow, re-run this check too.

### When a check is red

A required check stops the merge while it is red. The other checks report:
a red one is a reason to look, and a maintainer decides what it means for
the merge. The [quality gates page](../docs/project/gates.md) keeps the list
of both kinds.

| You see | What it means | What to do |
|---|---|---|
| `pr title` is red | The title is not in the form of [section 7](#7-branches-commits-and-pull-request-titles), or its summary has more than 100 characters | Edit the title. The check starts again by itself |
| A test job is red | A test failed with your change | Open the job and read the first failure. `make verify` ([section 4](#4-run-the-quality-gate)) runs the same gates on your machine |
| `code health (size)` is red | A Go, Python or shell function has more than 100 lines, a Go or Python function has a complexity over 15, or a Go, Python, shell, Kotlin, TypeScript or JavaScript file has more than 1,500 lines, and is not on the baseline; or one on the baseline grew | Split it into named steps. For a Go test table of one form, follow [the table complexity rule](../docs/project/CODE_STYLE.md#go-table-complexity). |
| `checks ran` is red | What the paragraph above says. On a pull request from a fork it can say "waiting for a maintainer's approval" | Nothing for that one: a maintainer approves the run. For the rest, its output says what to do |
| `integrity check` has a report | It is the check that reads your change, not the code ([Testing](#testing)) | Give each skip its reason. A maintainer reads the rest |
| There is no Sonar result | On a pull request from a fork the Sonar check does not run; the change is analysed after the merge. | Nothing |
| `codecov/patch` and `codecov/project` | They are the two coverage statuses of [section 4](#4-run-the-quality-gate) | Nothing. If your new lines have no test, add one |
| Red crosses appear at the moment your pull request merges | Runs that still waited for approval were closed as failed. They have no job in them and never started | Nothing |
| Runs of an older commit that were never approved | They never start and do not count | Nothing. The checks of the newest commit are the ones that count |
| No check starts, and GitHub says the branch has conflicts | No workflow runs while the branch conflicts with `dev` | Merge `dev` into your branch and resolve the conflict. Then the runs start, and wait for approval |
| `CodeQL` is red with a new alert | Code scanning marked a line of your change and opened a thread on it | Change the line, or say in the thread why it is no fault. Only a maintainer can dismiss an alert |

**When a red check is not from your change.** A check can be red because of
a network fault, or because of a mistake in the check. You cannot run a job
again on this repository; a maintainer can. Write in your pull request that
you think the red is not from your change, and say which check. A maintainer
looks and runs it again. A mistake in a check is ours to fix.

## 9. Review

- A maintainer reviews your pull request, and responds within
  **5 business days**.
- To merge, a pull request needs:
  - all required checks green
  - every conversation resolved
  - no conflict with `dev`
- A maintainer may ask you to click **Update branch** when the results are
  from an older `dev`. That button does not work while the branch conflicts
  with `dev`; for a conflict see [When a check is red](#when-a-check-is-red).
- A maintainer adds the pull request to the merge queue. The queue runs the
  required checks again, on your change merged with `dev` as it is at that
  moment, and squashes it into one commit. Your title becomes that commit.
  History on `dev` stays linear.

**Definition of done:** linked issue, tests for new behavior, docs updated
for behavior changes, conventional title, CI green, and hardware tested (or
stated as untested).

### The labels the bot puts on your pull request

Several times a day the bot gives every open pull request two kinds of
label, beside the `area/*` ones. Both are computed from the change, and
computed again when it changes; a label that is set or removed by hand is put
back.

| Label | When |
|---|---|
| `size/S`, `size/M`, `size/L`, `size/XL` | By the lines the pull request adds and removes: under 100, from 100, from 400, from 1,000. The lines of lock files, tests and documents do not count |
| `risk:high` | The pull request changes a core path (the agent loop, the tool handlers, the guards); or it changes a file of v3-service that holds a prompt or shapes the request to the model; or it has 400 counted lines or more; or it is the author's first pull request here |

`risk:high` says where a mistake would cost most, so that review time goes
there first. It is not a mark against you or your change. A change to a
workflow does not get it: the integrity check names such a change on the
pull request, for a maintainer's approval. A change to a prompt of
v3-service gets it because no other check can name such a change: no
recorded request shows that text. Each label says in its own description
what it is computed from. The numbers, the list of core paths and the list
of those files of v3-service are in
[.github/atlas-bot.yml](atlas-bot.yml). The bot reads the label settings from
each pull request's target commit in this repository. This keeps the labels
aligned with that branch's file layout. It never reads settings from the
contribution branch or a fork. A settings read failure skips labels only for
the affected pull requests. The bot finishes other work, including issue
closure, before it reports failure. Each error names the pull request,
repository, and commit. The bot reads each distinct target commit once per
sync, including commits whose settings cannot be read.

## 10. After your change merges

| Branch | What it is | When your change gets there |
|---|---|---|
| `dev` | Integration | At merge. `:dev` images and an immutable `:sha-<commit>` image are built. |
| `staging` | Release candidate (`vX.Y.Z-rc.N`) | When a maintainer promotes `dev`. It stays at least 3 days. |
| `main` | Released (`vX.Y.Z`, `:latest`) | When the candidate passes and the release owner approves |

Your issue: GitHub's `Closes #N` acts only on `main`, and your pull request
goes into `dev`. So the bot closes the issue for you
at its next scheduled run, usually within a day of the merge. The board
marks it Done. Its milestone shows the release that ships your change. If
the issue should stay open after your change lands (it still needs a check
after a deploy), write `Refs #N` instead.

The maintainer responsible for the merge checks linked issues after each board or contributor pull request merges.
To catch up, start at the cutoff in the [last issue review](../docs/reports/2026-12-02-linked-issues.md).
Page through later merges on every target branch, including merges at the cutoff second.
Check each link against the issue, its requirements, and later maintainer decisions.
Check the issue's milestone and any owner hold before changing its state.
Compare each requirement with the merged change and any required test, deployment, release, or approval.
Close a complete issue as completed and link the evidence in an issue comment.
Keep an incomplete or held issue open and record the outstanding requirement.
Reuse an accurate reason on a repeat check. Record the new cutoff after checking every merge in the interval.

Minor releases ship when `dev` is ready; there's no fixed calendar. Fixes
and security releases can ship any time. [RELEASE.md](../docs/project/RELEASE.md) has
the details.

## 11. Proposing something big

Use the **RFC** issue form for architecture changes, new dependencies,
security-model changes, release-policy or support-matrix changes, and any
breaking change. An RFC gets a 7-day comment period and then a decision:
Accepted, Revise, or Declined. An accepted RFC usually becomes an Epic with
sub-issues. The whole flow is in [GOVERNANCE](GOVERNANCE.md#proposals-rfc--adr--epic).
[The architecture of release 4.0](../docs/architecture/README.md) lists each decision record and its request for comment.

## 12. Getting help

Ask your **Shepherd**: the bot names them when you claim, and they're on
the issue's card. You can also comment on the issue or ask in
[Discussions Q&A](https://github.com/inferstep/ATLAS/discussions/categories/q-a).
Report security problems privately, never in an issue (see
[SECURITY.md](SECURITY.md)).

## 13. Growing into Triager, Reviewer, Maintainer

Access follows trust built over time, not a count of pull requests. The
path is Contributor → Triager → Reviewer → Maintainer. Each rung has a
minimum time, a nomination, and hard technical limits. See the
[trust ladder](GOVERNANCE.md#trust-ladder).

## Code style

How code should read (size, structure, abstractions, comments) is in
[CODE_STYLE.md](../docs/project/CODE_STYLE.md). The rules per language:

**Python.** PEP 8, type hints on function signatures, docstrings on public
functions, lines up to 100 characters. `ruff` runs in the gate; it does not check line length.

**Go.** Format with `gofmt`. `go vet` and `staticcheck` run in the gate
for `services/proxy/` and `clients/tui/`.

New Go code is also linted with [golangci-lint](https://golangci-lint.run)
(settings in `.golangci.yml`):

```bash
cd services/proxy    # or tui
golangci-lint run ./... --new-from-merge-base=origin/dev
```

| It reports | What to do |
|---|---|
| An error that is returned and not checked, or checked and dropped | Handle it or return it. If ignoring it is right, assign it to `_` and say why in a comment |
| A new function with a cognitive complexity over 15 | Split it into steps that each do one thing |
| `os.Getenv` in new code | Read the setting through `envOr`, `envIntOr` or `envDurationSec`, and say in the pull request why a new switch is needed |
| A `//nolint` with no linter name or no reason | Write `//nolint:<linter> // <reason>` |
| Code nothing calls | Remove it |

**Dockerfiles.** [hadolint](https://github.com/hadolint/hadolint) reads every
Dockerfile. It reports and does not fail for a finding. With hadolint
installed, `python scripts/ci/dockerfile_lint.py` prints what CI prints. Do not
add a finding in a Dockerfile you change; if a rule is wrong for a line, say
why in the pull request and do not switch the rule off in the file.

**Bash.** Must pass `shellcheck`. The command `shellcheck` comes with
`.github/requirements/ci.txt`, in the version that CI runs. On a Mac with Apple silicon, this version is the
Intel program, so it needs Rosetta (`softwareupdate --install-rosetta`).
Start with `set -euo pipefail`, quote
variables (`"$var"`), use `[[` for conditionals, and comment non-obvious
logic. `scripts/ci/code_health.py` fails a new shell function over 100
lines and a new script over 1,500 lines. It reads a function from
`name() {` at column 0 to the `}` at column 0, so write functions in that
form. Shell has no complexity limit.

**Workflows.** [zizmor](https://docs.zizmor.sh) and
[actionlint](https://github.com/rhysd/actionlint) read every file in
`.github/workflows/`, and a finding fails the job. To run them yourself:
`zizmor .github/workflows/*.yml` and
`actionlint -shellcheck= -pyflakes= .github/workflows/*.yml`. Every
`actions/checkout` step sets `persist-credentials: false`, and a value from
`${{ }}` reaches a script through `env`, not pasted into the script. If a step
must stay as zizmor names it, write `# zizmor: ignore[<rule>]` on its line with
the reason beside it, and say so in the pull request.

**Kotlin** (the JetBrains plugin, `clients/extensions/jetbrains/`). `ktlint` is the
gate, and `clients/extensions/jetbrains/.editorconfig` is the single source of the
rules it applies — no baseline and no rule configuration in the Gradle
build. Lines up to 100 characters. Run `./gradlew ktlintCheck` from
`clients/extensions/jetbrains/`, or `ktlintFormat` to apply the same rules.
`scripts/ci/code_health.py` fails a new Kotlin file over 1,500 lines, and
it does not read the files in `src/test/`. Kotlin function length and
complexity are not measured yet (#981).

**YAML and Kubernetes.** 2-space indentation, resource limits on every
container, meaningful names and labels.

**Docs.** Markdown, with examples where they help. Keep the matching
`docs/*.md` in step with any behavior change.

## Testing

```bash
# The gate's Python test gates cover the suites CI runs:
# tests/v3-service, tests/atlas, tests/infrastructure, tests/concurrency,
# tests/perf, tests/contracts and tests/e2e; services/geometric-lens/tests runs in
# its own process (CPU torch is enough).
python scripts/ci/production-readiness.py

# One file
pytest tests/v3-service/stages/test_plan_search.py -v

# End-to-end acceptance: real proxy + sandbox executor + fake
# llama-server. No GPU or model needed. Build the proxy first. The tests
# build atlas-endpoint themselves, so Go must be installed.
cd services/proxy && go build -o /tmp/test-atlas-proxy . && cd ../..
pip install -r services/sandbox/requirements-runtime.txt
pytest tests/e2e -v
```

- Put tests in `tests/`, name files `test_*.py`, and name tests after the
  behavior they check.
- New behavior needs a test. A bug fix needs a regression test.
- Keep tests hermetic. Never depend on a repo-root `.env`: CI runs on a
  clean checkout without one. Create your own `tmp_path / ".env"` or pass
  values through the subprocess environment.
- `tests/validate_tests.py` (the `test-integrity` gate) rejects weakened
  tests, e.g. `assert True` or a swallowed exception.
- A test of a limit must be harmless when the limit fails. A command that
  the limit has to stop ends by itself a little above that limit: build it
  with `tests/infrastructure/bounded_commands.py`.
- More rules that a review or a failure has taught us, each with the check
  or test that holds it:
  [the gates page](../docs/project/gates.md#rules-learned-from-review-and-from-failures).

One more check reads your change, not the code. It looks for removed or
skipped tests, history in new comments, new documents, new suppression
markers, and changes to the files that configure the checks. It says what it
found, why it matters and what to do, and it does not fail. Two things keep
its report short:
- A skip needs its reason: the message of the skip, or a comment on its line
  or the line directly above. Then a maintainer approves the reason and you
  have nothing else to do. A skip with no reason asks you for one. A form
  that stops more than one test (`pytestmark`, a skip on a class, `.only`, a
  build tag on a Go test file) is named with how far it reaches.
- A test you rename in place is listed, not questioned. So is a test whose
  body becomes a helper that your tests call.

```bash
python scripts/ci/integrity_check.py                 # your branch against origin/dev
python scripts/ci/integrity_check.py --base <commit>
```

## Development workflow

Guide for contributors actively editing ATLAS source. The default
`docker compose up -d` flow is geared at end users — it COPYs source
into images at build time, so every code change requires a rebuild.
This page documents the opt-in dev iteration mode that skips the
rebuild loop.

### When to use dev mode

Use it when you are actively editing Python in `services/geometric-lens/` or
`services/v3-service/`, or Go in `services/proxy/`. Skip it for one-off
contributions where a single rebuild is acceptable.

Dev mode does not change image behavior in production-like ways —
it only short-circuits the COPY step in the Dockerfile by
bind-mounting your working tree into the container.

### Enabling dev mode (Python services)

Compose merges `docker-compose.override.yml` automatically if the
file exists. The repo ships `deploy/compose/docker-compose.override.yml.example` as
a template:

```bash
cp deploy/compose/docker-compose.override.yml.example docker-compose.override.yml
docker compose up -d
```

To turn dev mode off, delete the override file (or rename it) and
re-run `docker compose up -d`. The override is git-ignored; commit
changes to the `.example` file instead.

#### geometric-lens

The override bind-mounts `./services/geometric-lens` over `/app` and switches
the command to `uvicorn ... --reload`. Editing any `.py` file under
`services/geometric-lens/` reloads the worker within ~1 second; you do not
need to restart the container.

Verify the reloader is active:

```bash
docker compose logs geometric-lens | grep -i reload
# expect: "Started reloader process ... using StatReload"
```

#### v3-service

The override bind-mounts the `./services/v3-service/*.py` modules
into the container (edit `services/v3-service/stages/` with a targeted rebuild —
the stage package is COPY'd, not mounted). The service runs on Python's stdlib
`http.server`, which has no built-in reloader, so after editing you
need to restart the container — but no rebuild:

```bash
docker compose restart v3-service
```

Restart is ~1 second vs ~30 seconds for a rebuild.

### atlas-proxy (Go)

The proxy is **not** in the compose override. Its runtime image is
alpine-based with no Go toolchain, so bind-mounting source would not
recompile inside the container. Two viable options for iteration:

#### Option A — run on host against the compose stack (recommended)

Bring up the dependencies in compose, then stop only the proxy:

```bash
docker compose up -d
docker compose stop atlas-proxy
```

Then run the proxy on the host, pointing it at the compose-exposed
ports (the defaults work because each upstream service publishes its
port to localhost):

```bash
cd services/proxy
ATLAS_SERVICE_TOKEN_FILE=$(pwd)/../../secrets/service-token \
  ATLAS_PROXY_PORT=8090 \
ATLAS_INFERENCE_URL=http://localhost:8080 \
ATLAS_LLAMA_URL=http://localhost:8080 \
ATLAS_LENS_URL=http://localhost:8099 \
ATLAS_SANDBOX_URL=http://localhost:30820 \
ATLAS_V3_URL=http://localhost:8070 \
ATLAS_MODEL_NAME=local-model \
ATLAS_WORKSPACE_DIR=$(pwd)/.. \
go run .
```

The TUI (and any OpenAI-compat client) pointed at
`http://localhost:8090` will hit the host process. Edits become live
with a `Ctrl-C` + re-run. For auto-rebuild on save, install `air`
(`go install github.com/air-verse/air@latest`) and run `air` in the
same directory.

When done, restart the container version:

```bash
docker compose up -d atlas-proxy
```

#### Option B — full container rebuild on each change

If you only have a handful of Go edits, the targeted rebuild is
fine:

```bash
docker compose up -d --build atlas-proxy
```

This is what users on `main` get, ~30-60s per cycle.

### Other services

`llama-server` and `sandbox` are not bind-mounted.

- llama-server is a third-party binary — changes there are
  Dockerfile / model-config changes, which need a rebuild anyway.
- sandbox runs read-only on purpose; the override should not
  weaken that. If you're editing the sandbox harness itself, do a
  targeted rebuild: `docker compose up -d --build sandbox`.

### Targeted rebuilds (no override needed)

Even without dev mode, you can rebuild a single service rather than
the full stack:

```bash
docker compose up -d --build geometric-lens
docker compose up -d --build v3-service
docker compose up -d --build atlas-proxy
```

This is the fallback whenever dev mode is off or doesn't apply
(Dockerfile/dependency changes, requirements.txt edits, etc.).

### Cross-references

- `docs/guides/SETUP.md` — first-time install.
- `docs/guides/CONFIGURATION.md` — env vars used by each service.
- `docs/guides/TROUBLESHOOTING.md` — runtime symptoms and fixes.

## License

This project is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)** (see [LICENSE](../LICENSE)).

By submitting a contribution (pull request, patch, or any other form), you agree to the following terms:

- Your contributions are accepted under the same license as the project: AGPL-3.0.
- You retain copyright of your contributions.
- You grant the project maintainer (Isaac Tigges) a perpetual, irrevocable, worldwide, royalty-free license to use, modify, and distribute your contributions under the project license.
- You represent that you have the legal right to grant this license and that your contributions do not infringe on any third-party rights.
