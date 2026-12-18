# Quality gates

What runs on every change, which checks can stop a merge, how the outside
tools are set, and where the numbers stood when this page was last measured.

A number on this page is a starting point, not a target. When a setting of a
tool changes, change this page too, so that a difference between the page and
the tool is a mistake and not a mystery.

The rules that reviews and failures have taught us are in one section of
this page: [Rules learned from review and from failures](#rules-learned-from-review-and-from-failures).

## How a change reaches `dev`

- Every change is a pull request. A direct push to `dev`, `staging` or `main`
  is refused for every account, and no account can skip a required check.
  The one exception is the
  [release step](RELEASE.md#the-release-step), which moves `main`
  forward and merges it back into `dev`, each time with the owner's
  approval.
- A pull request merges through the merge queue, which runs the required
  checks again on the merged result and then squashes it into one commit.
- After two red CI rounds on the same pull request, stop and rethink the
  change before a third push. A third round that only tries again costs the
  runners of every other pull request, and two reds say that the cause is
  not yet known.
- The push of that commit to `dev` runs no test again. The workflow
  `dev results` takes the coverage reports and the test results that the
  queue's run of the commit kept, and sends them for the commit. It also
  fills the Go build cache that pull request jobs read. It waits until the
  queue's run has ended: the queue merges when the required checks passed,
  and other jobs of the run may go on.
- The image workflow moves the `dev` tags only when the `tests` run of the
  commit ended as a success. On `dev` that run is the queue's. When a job
  that is not a required check failed in it, the commit merged all the same,
  and the tags do not move: a maintainer reads the failed job, runs it again
  when its fault is not in the change, and then runs the job
  `promote moving tags` again.
- A commit that reaches `dev` without the queue, as the release step's
  merge-back does, has no such run. `dev results` fails for it and says
  "this commit did not come through the merge queue; start `tests` for it by
  hand". Started by hand on `dev`, the `tests` workflow does what a push run
  does: the tests, both uploads and the cache.
- `main` and `staging` require the same checks as `dev`, except the ones
  marked (`dev` only) in the table below.
- On a pull request from a fork, GitHub holds every run until a maintainer
  approves it ("Approve and run"). Until then the checks have no result, and
  nothing is wrong with the change; the contributor has nothing to do. If
  `checks ran` runs while a run still waits, it says "waiting for a
  maintainer's approval", names the workflow and gives no verdict: it does
  not pass, and it does not call the waiting jobs missing. A maintainer
  approves the runs and starts it again.

### What `checks ran` judges

`checks ran` looks at the jobs of each workflow that had to start.

- A job with no condition must have run. That holds for every job definition
  in the workflow files that has no `if:` of its own.
- 19 job definitions have an `if:` of their own, so they may be skipped by
  design, and `checks ran` does not report one of them as missing. Every
  other job is judged for absence. The table below names the 19. On a pull
  request five of them count: Sonar's scan, the `PR build check`, `coverage upload`,
  `test results upload` and `test results upload (extension)`. If one of
  these does not start at all, nothing says so. The rest run only on other
  events: the four bot jobs, the three image jobs of a push, the release
  file job, the scorecard, the staging record, the star chart, the job that
  writes the weekly cleanup's issue, the job that writes the image scan's
  issue and the job that writes the client smoke test's issues.
- For a job with a matrix, one reported leg is enough. The required checks
  cover the required legs by name. A leg that is not required can be missing
  unseen.
- A job that was skipped because a job it needs failed repeats that failure.
  It is a note that names the failed job, and no finding. One case stays a
  finding: a required check that was skipped behind a failed job that is not
  required. The rules count a skipped required check as passed, and a job
  that is not required holds no merge.
- A job whose name is an expression alone is known only by the name GitHub
  gives it when it is skipped.

The job definitions with an `if:` of their own, by workflow file and job id. A
job on this list that does not start gives no red:

| Workflow file | Jobs with a condition |
|---|---|
| `bot-claim.yml` | `claim` |
| `bot-new-issue.yml` | `new-issue` |
| `bot-stale-claims.yml` | `stale` |
| `bot-sync.yml` | `sync` |
| `build-images.yml` | `pr-build`, `alias`, `build`, `promote` |
| `client-smoke.yml` | `issue` |
| `container-scan.yml` | `report` |
| `release-files.yml` | `sign` |
| `scorecard.yml` | `analysis` |
| `sonar.yml` | `scan` |
| `staging-promotion.yml` | `record` |
| `star-chart.yml` | `render` |
| `test.yml` | `coverage-upload`, `test-results-upload` |
| `vscode-extension.yml` | `test-results-upload` |
| `weekly-cleanup.yml` | `issue` |

## Checks on a pull request

### Required (35)

| Check | What it does |
|---|---|
| `go test (proxy)`, `go test (tui)` | The Go suites, with the race detector. A gate that ran no test fails, and so does one that took a result from Go's test cache. The jobs keep a module and build cache; a run in the merge queue takes no part in it |
| `pytest (tests/v3-service)`, `pytest (tests/atlas)`, `pytest (tests/contracts)`, `pytest (tests/infrastructure)`, `pytest (geometric-lens/tests)` | The Python suites |
| `e2e acceptance (proxy + sandbox + fake llama)` | The real proxy and sandbox against a stand-in model server |
| `ruff (python lint)`, `shellcheck`, `yamllint (workflows)` | Lint for Python, shell and workflow files |
| `docker compose config` | Every compose file and overlay parses |
| `code health (size)` | No new Go, Python or shell function over 100 lines, no new Go or Python function over complexity 15 (cognitive for Go and Python, cyclomatic for Go), no new Go, Python, shell, Kotlin, TypeScript or JavaScript file over 1,500 lines, and nothing on the baseline grows (`dev` only) |
| `llama.cpp patches apply to pinned SHA` | The llama.cpp Dockerfiles agree on the pinned upstream commit, and the research patch applies to it |
| `bootstrap on debian-12`, `bootstrap on rockylinux-9`, `bootstrap on ubuntu-22.04`, `bootstrap on ubuntu-24.04`, `bootstrap via sudo for a regular user` | The installer's dry run on each system. The same workflow runs the optional `K3s and Helm from the pins` job below. |
| `codeql (go)`, `codeql (python)` | CodeQL analysis ran to its end |
| `codeql (javascript-typescript)`, `codeql (java-kotlin)` | CodeQL analysis of the VS Code extension and of the JetBrains plugin ran to its end (`dev` only). In the merge queue, `codeql (java-kotlin)` builds and scans the plugin only when the change has a file in `clients/extensions/jetbrains/` or changes `.github/workflows/codeql.yml`. For each other change it does not build or scan, and it reports success. The run on the pull request does the full scan |
| `zizmor (workflows)`, `actionlint (workflows)` | The workflow files themselves: security mistakes and mistakes GitHub shows only at run time. A finding fails the job (`dev` only) |
| `golangci-lint (proxy)`, `golangci-lint (tui)` | Go lint on the code a change adds (`dev` only) |
| `hadolint (dockerfiles)` | Lint of every Dockerfile. A finding does not fail it; it fails when it could not lint (`dev` only) |
| `pytest (tests/perf)`, `pytest (tests/concurrency)`, `perf budget gate` | Performance and concurrency suites (`dev` only) |
| `sandbox tests (containerized)`, `proxy and TUI tests (no model)` | The tests that need a running service and no model: 83 against the sandbox image of the change, 12 against the TUI and the endpoint built from the change, and 5 against the 3.x proxy built from the change. A job fails when one of its tests fails, is skipped or is not collected. See [below](#tests-that-the-plain-jobs-leave-out) (`dev` only) |
| `dependency review` | No new dependency with a known advisory |
| `pr title` | The title is a conventional commit; it becomes the commit on `dev` |

### Not required (they report, and a red one is a reason to look)

| Check | What it does | Why it reports and does not block |
|---|---|---|
| `Protocol conformance` | Replays six clients’ recorded chat requests and checks streamed replies, complete replies, and errors. [Recordings and local command](../../tests/conformance/writer/README.md) | The branch rules do not require this job. |
| `Name guard` | Reports client names in endpoint source files and their local dependencies. Reports retired component names in tracked files. | The branch rules do not require this job. |
| `Import boundary` | Fails when the endpoint command uses the 3.x agent loop, or a package of its tools or its workspace. | The branch rules do not require this job. |
| `Interfaces absent` | Fails when a file in `clients/` imports core code. Also fails when the endpoint or the commands do not build, install, pass their tests or run from a tree without `clients/`. | The branch rules do not require this job. |
| `Pipeline connections` | Builds the endpoint and the V3 service from the change, starts them with `atlas serve`, `ATLAS_CANDIDATES=true` and a fake engine, and runs [18 tests](#tests-that-the-plain-jobs-leave-out). They prove these connections: the client to the endpoint through the published port with the client key, the endpoint to the engine with the service token, the context limit of the engine to the client, the token count of masking at the engine, and the endpoint to the session record in its volume. They also prove the reply when the engine is down and when the session record cannot be written, that `atlas doctor` passes the endpoint checks of this install, and that `atlas record` shows the turns that the endpoint container saved. With a code write of the engine, they prove that the endpoint sends it to the V3 service, that each recorded number of failed runs starts its V3 stage, that the client sees the stage lines and the live reasoning, that the client gets the first reply when the V3 service is down, and that the speed of the engine does not change the number of V3 model calls. The pinned OpenCode client, connected with `atlas connect opencode --write`, runs one task and one run with a wrong key. | The branch rules do not require this job. |
| `Transcript derivation` | Runs `go test -race` on `services/proxy/internal/transcript` and compares the derived facts with the reviewed tables under `tests/conformance`. | The branch rules do not require this job. |
| `K3s and Helm from the pins` | Checks that a wrong checksum stops the K3s install. Installs both pinned releases on Ubuntu 24.04 and checks both versions and the node's Ready status. | The branch rules do not require this job. |
| `govulncheck (proxy)`, `govulncheck (tui)` | Known vulnerabilities that the module's code can reach, judged with the Go of the test jobs. One whose vulnerable function the code calls fails it; one only in a package the code imports is listed | It is new, and it reads the Go vulnerability database online: whether it blocks a merge is a maintainer's step on the branch rules. |
| `checks ran` | Fails when a workflow did not start, a job with no condition was skipped or cancelled, or a required check was skipped | It waits for every other job, so as a required check it would be the last job of every merge, and a fault in GitHub's own answers would hold a merge (seen on 2026-10-13). |
| `replay (proxy)` | The proxy, built from the change, does on each recorded session what the recording says. The test step runs only when the change touches the reference client. See "The reference-client suites" | The branch rules do not require this job. |
| `smoke result` | For a pull request that changes text that every request to the model carries: red until the development server wrote the green status `server/smoke` on the head commit. See [below](#a-change-to-text-that-the-model-reads) | It reads a status that the development server writes, and that server is best effort: a merge must not wait on it. |
| `fix tests (fail without the fix)` | For a pull request with the type `fix`: runs the tests it adds or changes on the base's code and on the pull request, and names each test that passes without the fix | It runs only on a pull request of the type `fix`, and does not start in the merge queue. |
| `integrity check` | Reads the change for weakened checks: removed or skipped tests, new suppressions, changes to the files that configure checks, new documents | What it finds are things for a maintainer to confirm, not faults; a form that fails only on "needs action" is not built. |
| `sonar scan`, `SonarCloud Code Analysis` | The SonarQube Cloud analysis, and Sonar's verdict on the new code | Report only, by the maintainers' decision of 2026-10-06. |
| `canary check (reads only)` | Once a week, and on a pull request that changes its workflow file or `scripts/canary.py`: the checks of the canary pull request against the list. It only reads. See "The canary" | It runs once a week, and on a pull request only when its own files change. |
| `weekly cleanup (make the text)` | Once a week, and on a pull request that changes its workflow file or `scripts/weekly_cleanup.py`: what the fixers would change, as a text on the page of the run. It changes nothing. See "The weekly cleanup" | The same: once a week, and when its own files change. |
| `client smoke (pinned)`, `client smoke (newest)` | Each night, and on a pull request that changes its own files: one task with the real client through the chat handler, and the drift watch. See "The client smoke test" | It runs each night, and on a pull request only when its own files change. A new client release can change the request with no change in this repository. |
| `dev results lookup (sends nothing)` | On a pull request that changes the `dev results` workflow, the upload actions or the lookup script: the lookup and the download for the newest commit of `dev` that came through the merge queue. It sends nothing | It starts only when its own files change. |
| `coverage upload`, `coverage upload (extension)`, `codecov/patch`, `codecov/project` | Coverage reports sent to Codecov, and Codecov's two statuses. `coverage upload` and `test results upload` have the head commit of a pull request in their workspace, because Codecov files a report under that commit. They take the upload action from a second checkout, the commit that the workflow file comes from, in the folder `workflow-commit`: a branch that left `dev` before an action was added does not have it. A test holds this for every job that uses an action of this repository | They send numbers to Codecov; a refused upload says nothing about the change, and Codecov's statuses show numbers and fail nothing. |
| `test results upload`, `test results upload (extension)` | The result of each test sent to Codecov, also when a test job failed. A refused upload turns only this job red. When a job stopped before its tests ran there is no file of results; the upload job then says so and is not red for it | The same: a report to Codecov; a refused upload turns only this job red. |
| `lint + test + build` | Build of the VS Code extension | It starts only when the VS Code extension's files change. |
| `ktlint + test + build` | Build of the JetBrains plugin | It starts only when the JetBrains plugin's files change. |
| `verifier (idea)`, `verifier (pycharm)`, `verifier (webstorm)`, `verifier (goland)` | Plugin Verifier reads the built JetBrains plugin ZIP against each product on the 2026.1 and 2026.2 lines, and uploads the report | Each job downloads two IDE distributions, so it starts only when the plugin's files change, one product per job to fit a runner's disk. |
| the `PR build check` jobs | Each service image builds. The ROCm and Vulkan builds also start `llama-server --version` in the image, without a graphics card. The three llama images (CUDA, ROCm, Vulkan) build only when the pull request changes `services/inference/`; on other pull requests their jobs pass without a build. | They do not start in the merge queue. |

A check that compares a change with its base compares with the base branch
as it is now: the first parent of the merge commit that the job checks out.
`scripts/ci/change_base.py` gives that commit to the integrity check, `checks
ran`, golangci-lint and hadolint, and each takes its script from there. The
base commit that the event names is the branch as it was when the event was
made; compared with that one, everything the base branch got since would read
as part of the pull request. When the checkout is not that merge, the step
stops and says so. It takes no other base in its place. The base branch's
copy of the script gives the answer, so a change cannot choose its own base.
The step also stops when the parent commit is not in the checkout, as in a
checkout of one commit: without the parent it cannot read the base branch's
copy, and it does not run the change's copy in its place.

`fix tests` gives one line for the fix as a whole, the strongest that holds:

| The line | What it means |
|---|---|
| Guarded | At least one test fails on the base and passes with the fix |
| Not shown | Tests of the fix ran on the base and none failed. This is a finding about the fix |
| Cannot tell | No test could run on the base: each needs code or a file the fix adds. This is the limit of the check, not a finding about the fix |
| No test | The fix adds or changes no test |

Below it, each new or changed test is in one of three classes that are not
added together: "fails on the base" (it fails there for what the code does),
"needs the fix's code" (on the base it cannot run as written: it does not
build or import, names something that is not there yet, or calls a function
in a way the base's function does not take), and "passes on the base too".

- A test the fix adds that passes on the base too is a finding when no test
  of the fix fails on the base. Beside a test that does, it is most likely a
  control that holds what the fix must not change, and it is listed for
  information. For a test the fix only changes it is information.
- A test that fails on the base and with the fix reads "not judged here",
  with the first line of its failure. The cause is often the place it runs
  in: a test that needs docker gives another result where there is none.
- A failure says where it was raised: in the test, in product code, or in
  the standard library or an installed package, with the file of the
  repository that called it.

Its reach, measured on 16 fixes that are merged, each against its parent,
with the script of commit `c461b30`: guarded 10, cannot tell 4, not
shown 1, no test 1. Of the 6 proxy fixes among them 3 are guarded and 3 read
"cannot tell", by the Go limit below.

It cannot judge these, and says so when it meets one:
- Go builds the tests of a package together. When a changed test file uses
  code the fix adds, no test of the package builds on the base. Each changed
  test file is then tried alone (up to six); a file that still does not
  build reads "needs the fix's code" for all its tests.
- A TypeScript or JavaScript test file, and a test under `services/geometric-lens/`,
  whose packages the job does not install.
- A test that is skipped where the job runs, and a run that does not end in
  its time limit.
- A fix whose guard is a changed recording or data file and no test
  function. A fix with no new or changed test gets its own line.

## Tool settings

| Tool | Where the setting is | Setting |
|---|---|---|
| Size check | `scripts/ci/code_health.py`, `.github/code-health-baseline.json` | 100 lines per function in Go, Python and shell. 1,500 lines per file in those, in Kotlin (`clients/extensions/jetbrains/src`), and in the VS Code extension's TypeScript (`src`) and JavaScript (`media`). Test files and test folders are not measured for size. A shell function runs from `name() {` at column 0 to the `}` at column 0. Shell has no complexity limit. Kotlin function length and complexity are not measured yet (#981). Complexity 15 per function: cognitive for Go (gocognit v1.2.1) and Python (cognitive_complexity 1.3.0, a copy in `scripts/ci/cognitive_complexity/`), and cyclomatic for Go (gocyclo v0.6.0), the Go tools at the versions golangci-lint v2.14.0 bundles, which the job installs in a step of its own, tried three times; tests are measured for complexity too, in Go and in Python. The Python copy and SonarQube Cloud (Sonar below) do not always give a function the same score. Sonar's rule S3776 measures cognitive complexity. On 2026-12-01, Sonar showed 33 open S3776 findings for Python on `dev`. The copy gave the same score for 16 of them. It gave a lower score for 10 and a higher score for 7. Three of the 10 lower scores pass the check. Sonar does not count test code. Outside test code, one function that the check scores over 15 has no open Sonar finding. Two causes are known. First, an `else:` block holds only one `if`. Python's syntax tree shows this as an `elif`. The copy then counts the pair as one `elif`. Sonar counts the `else` as 1, and it counts the `if` as a nested `if`. Second, an `if` has an `elif`. The copy keeps the nesting level of the code around that `if`. It adds no nesting level for the body of the `if`. Sonar counts the `if` as 1 plus the nesting level, and it adds one more nesting level for its body. Sonar counts the `elif` as 1. Inside two loops, the copy counts the `if` as 2, and Sonar counts it as 3. For example, `run_go` in `scripts/fix_tests.py` has an `if` with two `elif` clauses inside two loops. The copy counts the `if` and the two `elif` keywords as 2, 2 and 3. Sonar counts them as 3, 1 and 1. The check's score is the one that counts. Issue #978 tracks the open Sonar findings. A machine without Go or the two tools skips Go's measure and says what to install; CI never skips it. Entries on the baseline may shrink and may not grow, and the proxy's package `app` (`services/proxy/internal/app`) may not gain a file (`proxy_main`); its line count is printed as a trend. A folder over 25 entries gets a note and never a failure |
| Workflow lint | `.github/workflows/workflow-lint.yml` | zizmor v1.30.1 at its default level, with lookups on GitHub by the job's read-only token; actionlint 1.7.12 without its shellcheck and pyflakes passes, which would use whatever version the runner has. Both are release binaries held against the checksums the workflow records. A step that must stay as it is carries `# zizmor: ignore[<rule>]` with its reason. Five lines carry one today: the checkout of `star-chart.yml`, whose job pushes with the token; and the four lines of `test.yml` and `dev-results.yml` that use the two upload actions of this repository (`ignore[self-repository]`). zizmor asks for the form `$/...` on those four, and actionlint 1.7.12, its newest release, does not read that form yet (its issues 711 and 732). When actionlint reads it, the four lines take the new form and their marks go |
| Go vulnerabilities | `.github/workflows/govulncheck.yml` | govulncheck v1.9.0, built with `go install` at that version, on the Go of the test jobs (a test holds the two the same). A finding the code calls fails the job |
| Go lint | `.golangci.yml` | errcheck, nilerr, unused, gocognit (15), forbidigo for `os.Getenv`, nolintlint. Judges new code only; the size check holds the complexity of the old functions |
| Extension lint | `clients/extensions/vscode/eslint.config.mjs` | For the TypeScript in `src` and `test` and the JavaScript in `media`: 100 lines per function, 15 decision points per function, where a switch counts once, and cognitive complexity 15 per function (eslint-plugin-sonarjs 4.2.2). The line limit does not cover `test`. A file that holds a larger function is listed with that function's size, and the limit holds for the whole file. A listed number may go down and may not go up |
| Coverage | `pyproject.toml` (`[tool.coverage.run]`), `scripts/ci/production-readiness.py` | Go statement coverage per module; Python line coverage over `atlas`, `v3-service`, `geometric-lens`, `sandbox`, `scripts`; TypeScript line coverage of the extension |
| Codecov | `.github/codecov.yml`; default branch set to `dev` on Codecov | No comment on pull requests, no notes on diff lines. Two statuses that show numbers and always pass. One flag per report (`go-proxy`, `go-reference-client`, `go-tui`, `python`, `typescript`); a flag that a commit does not upload keeps its parent's result. The result of each test goes there too, under the same five flags: the Go and pytest gates and the extension's tests write JUnit files in CI. The report is the "Tests" tab of the repository on Codecov (https://app.codecov.io/gh/inferstep/ATLAS/tests); it names failed tests and tests that pass only sometimes, and it blocks nothing |
| SonarQube Cloud | `sonar-project.properties`, `.github/workflows/sonar.yml`; rule sets and gate on SonarQube Cloud | Analysis runs from CI on `dev`, `main` and pull requests. Test code is named as test code. Coverage is left out. Rule sets: "Sonar way comprehensive", with `pythonsecurity:S8705` and `pythonsecurity:S8707` off for Python (488 of 490 rules active) and `githubactions:S8545` and `githubactions:S8541` off for workflows (32 of 34); each raised mostly false alarms on this repository's own scripts and workflows. `pythonsecurity:S8707` reported 71 findings, all in the `atlas` command-line tool, in `scripts/` and in one calibration tool, where the path comes from the person who runs the command. `docker:S8431` is ignored on Dockerfiles, in `sonar-project.properties`: a Dockerfile that pins a base image by both tag and digest does so on purpose. `text:S8565` is ignored on `pyproject.toml`, in the same file: the command-line tool has no base dependencies, the `train` extra keeps lower bounds on purpose, and CI installs from the hashed locks in `.github/requirements/`. `pythonsecurity:S6350` and `pythonsecurity:S6549` are ignored on `services/sandbox/executor_server.py`, in the same file: the sandbox runs the caller's command by design, and a caller that can run any command can also read any path that the cwd check could reveal. `python:S1192` is ignored on `scripts/research/client_fact_rules.py`, because the script is frozen: an edit would change its published checksum (see the [Freeze section](../reports/4.0/client-fact-rules.md#freeze)). `python:S1192` and `python:S5754` are ignored on `scripts/research/reasoning_loop_fit.py` for the same reason (see the [Fit run section](../reports/4.0/reasoning-loop-check-fit.md#fit-run)). |
| SonarQube Cloud, gate | on SonarQube Cloud | The built-in "Sonar way" gate, on new code: reliability, security and maintainability rating A, duplicated lines at most 3%, security hotspots reviewed 100%. Its coverage condition has nothing to judge, because coverage is left out of the analysis. The gate reports and is not a required check |
| CodeScene | on CodeScene | Analyses `dev` |
| Dockerfile lint | `.github/workflows/hadolint.yml`, `scripts/ci/dockerfile_lint.py` | hadolint v2.15.1, its release binary held against the checksum the workflow records. Dependabot does not update this version; a maintainer moves it. Every rule is on. The findings in a Dockerfile a change touches are annotations; all counts are in the job summary |
| Hashed installs | `.github/requirements/ci.in`, `ci.txt`, `lens.in`, `lens.txt`, `scripts/ci/ci-lock.sh` | The pytest jobs, the lint jobs and the e2e job install from one lock that has a hash for every file, with `pip install --require-hashes`: pip refuses a file whose hash is not in the lock. The lock holds the tools and the packages of the product that the tests need. It is made by pip-compile under Python 3.12, and its header says so; Dependabot reads the header and makes the lock again the same way. Thirteen pins of `ci.in` are copies of pins in `services/sandbox/requirements-runtime.txt`, `services/sandbox/requirements-verify.txt` and `services/v3-service/requirements.txt`; a contract test holds each copy the same as its product file, and every line of `ci.in` against the lock. The lens job installs the lens image's own hashed lock, `services/geometric-lens/requirements-lock.txt`, on the image's Python. The `tests/atlas` job also installs a second lock, `lens.txt` (the CPU-only torch, the lens packages, and huggingface_hub for the CLI's publish commands, made by the same script with uv for the Linux runners), and a contract test holds it to `services/geometric-lens/requirements.txt`. The extension's job runs `npm ci --ignore-scripts`. |
| Image scan | `.github/workflows/container-scan.yml` | Trivy scans images weekly and by hand. It scans six published images: proxy, v3, lens, sandbox, llama (CUDA) and llama-vulkan, each with `dev` and the newest release tag. The job also builds and scans the ROCm image for AMD graphics processors without publishing it. A CRITICAL finding that has a fix turns the run red and opens or updates one issue. HIGH findings that have a fix appear in the scan log |
| Integrity check | `scripts/ci/integrity_check.py` | Suppression markers are read by kind of file: Go, Python, TypeScript and JavaScript, shell, workflow files, Dockerfiles. In a workflow file `continue-on-error: true` and `persist-credentials: true` are named. The script holds the lists of files that need a maintainer's approval: the files that decide what a check accepts, and the scripts a workflow runs with a credential that can write. A skip with its reason asks for approval; a size baseline that only goes down and a test renamed in place are listed for information. The forms by which a test stops running are one table for each runner (pytest, unittest, Go, vitest). A form that stops more than one test says how far it reaches: the class, the group, the file, every other test of the file, whole test files, or the number of uses of a skip marker that has a name of its own. Such a name is one that the file sets at its top level or takes from a module by an import; a reason that is given by a name is shown as the text of that name |

## Baselines on `dev`

Measured 2026-10-06 on commit `a413df4`, unless a row says otherwise.

| Measure | Value |
|---|---|
| Coverage, Go proxy | 86.7% of statements (12,187 of 14,052) |
| Coverage, Go tui | 51.7% of statements (1,466 of 2,837) |
| Coverage, Python, the 8 suites together | 59.8% of lines (12,553 of 20,996). By folder: `v3-service` 84.0%, `sandbox` 68.1%, `geometric-lens` 67.2%, `atlas` 49.5%, `scripts` 30.0% |
| Coverage, TypeScript (VS Code extension) | 51.5% of lines (943 of 1,831), from the extension's last run |
| Coverage on Codecov | 67.91% of lines, all flags together (30,948 of 45,567). `go-proxy` 83.07%, `go-tui` 47.13%, `python` 59.78%, `typescript` 50.3% |
| Workflow lint, on commit `e46a72a` | zizmor: none, with one written exception in `star-chart.yml`. actionlint: none (#377) |
| Python lint markers, on commit `f603072` | 65 findings carry a `# noqa`: C901 37, S110 25, S112 3 (#435) |
| Size baseline, on commit `415b51e` | 4 functions over 100 lines (longest: `runAgentLoop`, 151); 2 files over 1,500 lines (longest: `services/v3-service/pipeline.py`, 2,700) |
| Extension size rules, on commit `f65e01b` | 2 files listed: `src/ui/chatView.ts` for `dispatch` (188 lines, 33 decision points) and `src/session/editPreview.ts` for `predictEdit` (17 decision points). No other function is over a limit; the next longest has 94 lines |
| Go lint, all code, with the repository's settings | proxy 220 (gocognit 121, errcheck 52, forbidigo 23, nilerr 22, gofmt 2); tui 48 (gocognit 21, errcheck 16, forbidigo 9, nilerr 2) |
| SonarQube Cloud, 2026-10-06 on commit `be88079` | 72,603 lines of code in 277 files, test code not counted. As the tool reports them, not as confirmed defects: 133 security findings, 7 bugs, 1,384 code smells. Duplication 0.9%. Cognitive complexity 19,913. The gate passes (#347) |
| CodeScene, analysis of `dev`, 2026-10-05 | 165,035 lines of code. Hotspot code health 2.8, average code health 6.6 (scale 1 to 10) (#311) |
| Dockerfile lint, on commit `f65e01b` | 37 findings in 8 Dockerfiles: no error, 32 warnings, 5 notes. By rule: DL3008 12, DL3003 11, DL4006 5, DL3066 4, DL3041 2, DL3016 1, SC2046 1, SC2086 1 |

How to read the coverage rows:

- In: `go test` for the proxy and the tui, the eight pytest jobs, and the
  extension's tests. Out: the end-to-end job, the sandbox tests, the
  installer tests and the performance gate. So the proxy number is unit-test
  coverage only.
- The Python number merges the eight suites by file and line: a line counts
  when any suite ran it.
- Codecov counts lines and counts a partly covered line as not covered.
  `go tool cover` counts statements. The two Go numbers differ for that
  reason alone. For Python the two agree exactly.

## Keeping the baselines honest

- The size and lint counts may go down and may not go up. The code-health
  check fails on a stale baseline entry whose size, complexity score or
  `proxy_main` file count is larger than the code or gone. Run
  `python scripts/ci/code_health.py --update` and commit the baseline with the
  change, or lower or delete the entry by hand if you do not have the Go
  tools.
- When a listed function of the extension shrinks, lower its number in
  `clients/extensions/vscode/eslint.config.mjs`. The extension's test
  `test/sizeRules.test.ts` fails while a listed number is larger than the
  file needs.
- Measure the table again when a group of changes has landed, and write the
  date and the commit above it.
- A check that raises mostly false alarms is switched off or changed, and the
  change is written in the tool settings table with its reason.
- The coverage and the result of each test are there for every commit of
  `dev`: `dev results` sends them from the merge queue's run, and no push
  cancels the run of another. The same holds for a push to `main` (`tests`)
  and for the `vscode-extension` workflow. On a pull request a newer commit
  still cancels the run of the older one.
- Dependabot updates the actions and the package files. It does not update a
  tool that a workflow installs with a command: golangci-lint, govulncheck,
  hadolint, zizmor and actionlint. The settings table names the version of each. Look for a new
  release of each when the canary is renewed, and move the version and its
  checksum in one pull request.
- Dependabot does not update the pins inside `.github/actions/` either. With
  the directory `/` it reads `.github/workflows` and an `action.yml` at the
  root, and no other folder. The two upload actions there pin the Codecov
  action: when Dependabot moves that pin in a workflow file, move it in the
  two action files in the same pull request.
- Dependabot updates the Gradle wrapper of the JetBrains plugin, and the jar of
  the wrapper is a binary file. `tests/infrastructure/supply/test_gradle_wrapper.py`
  holds the jar against the sum that Gradle published for its version. The
  sums stand in `tests/infrastructure/gradle_wrapper_jar_sums.txt`, and a
  wrapper of a version with no line there is red. Add the line first, in a
  pull request of its own, with the "Wrapper JAR Checksum" of that version
  from https://gradle.org/release-checksums/ . Then have Dependabot rebase its
  pull request (`@dependabot rebase`).

## What the checks found so far

For each check: how often its runs ended red in one week, and how many of
those reds were right. A check becomes required, or is switched off, on
these numbers.

The week of counts ran from 2026-10-07 21:26Z to 2026-10-14 21:26Z. Every
red of every run in it was judged by hand (#503). The next state of these tables
comes at the monthly review (mid-November).

- **Runs:** the runs of the job that ended passed or failed: on pull
  requests, in the merge queue, on pushes and on other events.
- **Right:** red, and the change had the fault.
- **False alarm:** red, and the change had no such fault.
- **Outside:** a cause outside the change, mostly a newer push that
  cancelled the run.
- A red on the canary pull request is red on purpose, and is not counted.
- The rule, fixed before the week: under 10 false alarms per 100 runs.

### Required now (36)

The counts are of the week, whatever a check's state was then.

| Check | Runs | Right | False alarm | Outside | False alarms per 100 runs |
|---|---|---|---|---|---|
| `go test (proxy)` | 191 | 0 | 0 | 11 | 0.0 |
| `go test (tui)` | 199 | 0 | 0 | 3 | 0.0 |
| `pytest (tests/v3)` | 199 | 0 | 1 | 3 | 0.5 |
| `pytest (tests/cli)` | 197 | 0 | 0 | 5 | 0.0 |
| `shellcheck` | 200 | 0 | 0 | 2 | 0.0 |
| `docker compose config` | 200 | 0 | 0 | 2 | 0.0 |
| `yamllint (workflows)` | 199 | 0 | 0 | 3 | 0.0 |
| `bootstrap on ubuntu-22.04` | 235 | 0 | 8 | 7 | 3.4 |
| `bootstrap on ubuntu-24.04` | 234 | 0 | 8 | 8 | 3.4 |
| `bootstrap on debian-12` | 236 | 0 | 8 | 6 | 3.4 |
| `bootstrap on rockylinux-9` | 230 | 0 | 1 | 12 | 0.4 |
| `ruff (python lint)` | 199 | 0 | 0 | 3 | 0.0 |
| `codeql (python)` | 232 | 0 | 0 | 19 | 0.0 |
| `codeql (go)` | 235 | 0 | 0 | 15 | 0.0 |
| `pytest (tests/v3-service)` | 199 | 0 | 0 | 3 | 0.0 |
| `pytest (tests/contracts)` | 199 | 1 | 0 | 3 | 0.0 |
| `pytest (tests/infrastructure)` | 197 | 3 | 0 | 5 | 0.0 |
| `pytest (geometric-lens/tests)` | 198 | 0 | 0 | 4 | 0.0 |
| `llama.cpp patches apply to pinned SHA` | 200 | 0 | 0 | 2 | 0.0 |
| `e2e acceptance (proxy + sandbox + fake llama)` | 199 | 0 | 0 | 3 | 0.0 |
| `bootstrap via sudo for a regular user` | 235 | 0 | 8 | 7 | 3.4 |
| `dependency review` | 195 | 0 | 0 | 0 | 0.0 |
| `pr title` | 275 | 1 | 0 | 0 | 0.0 |
| `code health (size)` | 191 | 0 | 0 | 3 | 0.0 |
| `golangci-lint (proxy)` | 189 | 0 | 0 | 1 | 0.0 |
| `golangci-lint (tui)` | 189 | 0 | 0 | 1 | 0.0 |
| `hadolint (dockerfiles)` | 190 | 0 | 0 | 0 | 0.0 |
| `actionlint (workflows)` | 190 | 0 | 0 | 0 | 0.0 |
| `zizmor (workflows)` | 188 | 0 | 0 | 2 | 0.0 |
| `codeql (javascript-typescript)` | 228 | 0 | 0 | 15 | 0.0 |
| `perf budget gate` | 200 | 0 | 0 | 2 | 0.0 |
| `pytest (tests/concurrency)` | 197 | 0 | 0 | 5 | 0.0 |
| `pytest (tests/perf)` | 197 | 0 | 0 | 5 | 0.0 |
| `sandbox tests (containerized)` | 98 | 0 | 4 | 0 | 4.1 |
| `proxy and TUI tests (no model)` | 98 | 0 | 1 | 0 | 1.0 |
| `codeql (java-kotlin)` | 124 | 0 | 1 | 15 | 0.8 |

### Not required

| Check | Runs | Right | False alarm | Outside | False alarms per 100 runs |
|---|---|---|---|---|---|
| `checks ran` | 176 | 0 | 2 | 14 | 1.1 |
| `replay (proxy)` | 75 | 1 | 0 | 0 | 0.0 |
| `smoke result` | 126 | 0 | 1 | 0 | 0.8 |
| `fix tests (fail without the fix)` | 108 | 0 | 0 | 2 | 0.0 |
| `integrity check` | 190 | 0 | 0 | 0 | 0.0 |
| `sonar scan` | 144 | 0 | 0 | 7 | 0.0 |
| `canary check (reads only)` | 9 | 1 | 0 | 0 | 0.0 |
| `dev results lookup (sends nothing)` | 6 | 0 | 0 | 0 | 0.0 |
| `coverage upload` | 110 | 0 | 0 | 13 | 0.0 |
| `coverage upload (extension)` | 2 | 0 | 0 | 0 | 0.0 |
| `test results upload` | 119 | 0 | 1 | 13 | 0.8 |
| `test results upload (extension)` | 7 | 0 | 0 | 0 | 0.0 |
| `lint + test + build` | 7 | 0 | 0 | 0 | 0.0 |
| `ktlint + test + build` | 11 | 0 | 0 | 1 | 0.0 |
| `PR build check (lens)` | 131 | 0 | 0 | 1 | 0.0 |
| `PR build check (proxy)` | 131 | 0 | 0 | 1 | 0.0 |
| `PR build check (sandbox)` | 131 | 0 | 0 | 1 | 0.0 |
| `PR build check (v3)` | 132 | 0 | 0 | 0 | 0.0 |

- Checks that a service writes, counted on the pull-request runs of its
  scan: SonarCloud Code Analysis, 8 right, 2 false alarms and 6 repeats of
  another red; GitHub code scanning of SonarCloud, 1 right, 2 false alarms
  and 1 repeat; GitHub code scanning of CodeQL, 1 right and 2 false alarms.
- The week in one line: 3,144 runs. A job did not pass 809 times: 17 right,
  83 false alarms, 320 outside, 172 on the canary, 210 waiting for a
  maintainer's approval, and 7 repeats. 68 of the 83 false alarms came from
  one outage of Docker Hub; the jobs that pull from Docker Hub ask a mirror
  first (`.github/actions/docker-hub-mirror`, see
  [Docker Hub and the checks](#docker-hub-and-the-checks)).
- No check was over the rule.
- `weekly cleanup (make the text)` is not in the tables: the count left the
  weekly jobs out.

### The dry run before the pipeline (2026-10-05 to 2026-10-07)

What six checks found when they were first tried on the work before the
pipeline, before the week of counts. Here a finding is right when a change
was the right answer to it, and a false alarm when no change was needed.

| Check | Mode | Counted on | Reds or findings | Right | False alarm | Outside |
|---|---|---|---|---|---|---|
| Sonar's security findings that opened a review thread | blocks: every thread must be resolved | the trial of 2026-10-05 and 2026-10-06 | 8 threads | 1 | 7 | 0 |
| Code scanning (CodeQL) alerts on a pull request | blocks: every thread must be resolved | 2026-10-07 | 3 alerts | 0 | 3 | 0 |
| `integrity check`, lines that ask for action or approval | reports | the 30 commits of ordinary work before the pipeline | 8 lines in 7 commits | 8 | 0 | 0 |
| golangci-lint on new Go code | reports | the 12 commits that touch Go among the last 50 before the pipeline | 3 findings in 2 commits | 2 | 1 | 0 |
| zizmor | reports | every workflow file, at the first sorting | 25 findings | 25 | 0 | 0 |
| actionlint | reports | every workflow file | 0 with the pinned version | 0 | 0 | 0 |

- Before five repairs of the `integrity check` the same 30 commits gave 29
  lines, 23 of them false alarms.
- The older version of actionlint gave 4 findings, all false; the pinned
  version reads the same files with none.

## Rules learned from review and from failures

One line for each rule that a review or a failure has taught us, with the
pull request or issue it came from. The same finding should not have to be
made twice.

- "Held by" names the check or the test that holds the rule. A rule with no
  check there is held by review: a reviewer looks for it.
- A rule that is written here can become a check. When it does, name the
  check in its line.
- To add a rule: one line, in plain words, with the number of the pull
  request or issue that showed the need for it. A rule that the
  [contributor guide](../../.github/CONTRIBUTING.md) states already is not written
  again: its line points to the guide.

### Tests

| Rule | From | Held by |
|---|---|---|
| The guide's rule for a test of a limit: it is harmless when the limit fails ([Testing](../../.github/CONTRIBUTING.md#testing)) | #393 | `tests/infrastructure/test_bounded_commands.py` |
| The guide's rule for a skip: it has its reason ([Testing](../../.github/CONTRIBUTING.md#testing)) | #389, #353 | `integrity check` names each new skip with its reason, for approval |
| A test that stops running in the plain jobs (a skip, a mark, a move to another folder) is named in the change that does it | #391, #397, #404 | `integrity check` |
| The guide's rule for a test gate that ran no test ([section 4](../../.github/CONTRIBUTING.md#4-run-the-quality-gate)) | #304 | `scripts/ci/production-readiness.py`, `tests/infrastructure/pipeline/test_production_readiness_tests_ran.py` |
| A Go test gate does not take a result from the cache | #382 | `scripts/ci/production-readiness.py` |
| A test writes under the test runner's own folder, never into a folder of the user | #305 | review |
| A test claims only what the code under test promises | #355 | review |
| A test of a list of the repository uses an entry made for the test, so that it holds when the real list is empty | #403 | review |

### Checks and workflows

| Rule | From | Held by |
|---|---|---|
| A check that stops checking must be seen ([The canary](#the-canary)) | #350, #396 | `scripts/canary.py check` |
| A change whose checks did not run fails. A job that was skipped behind a failed job is not counted twice | #303, #403 | `checks ran` |
| The script that judges a change is the base branch's copy, so a change cannot rewrite its own judge | #390 | review |
| The evaluation task names that judge reads come from the base branch's runner, run in a child process in a copy of the base's tree, so nothing in a change runs while it is judged, except while the base has no runner. The runner is a file that configures the checks | #864 | `tests/infrastructure/pipeline/test_integrity_check.py` |
| A check that compares with the base uses the base branch as it is now, and stops when the base is not in the checkout | #390, #392 | `scripts/ci/change_base.py`, `tests/infrastructure/pipeline/test_change_base.py` |
| Every job names its runner image, so the image changes in a pull request and not on the day the label moves | #299 | review |
| The guide's rule for a checkout step and for a value from the event ([Code style](../../.github/CONTRIBUTING.md#code-style), Workflows). The one exception has its reason on its line | #377 | `workflow lint` (zizmor), `tests/infrastructure/pipeline/test_workflow_lint.py` |
| A workflow that starts on a push to `dev` or `main` is on a list that says whether a newer push may cancel its run | #394 | `tests/infrastructure/pipeline/test_workflow_concurrency.py` |
| A push to `dev` runs no test again: it sends what the merge queue's run of the commit kept | #402 | `tests/infrastructure/pipeline/test_dev_results.py` |
| The message of a check says what failed, why it matters, and how to fix it | #300 | review |
| A red that the change did not cause is counted apart, and its cause is repaired where the user meets it too: a failed download is tried again | #406 | `tests/infrastructure/bootstrap/test_bootstrap_download_retry.py` |
| A job that checks out another commit than the one its workflow file comes from takes no action from that checkout | #415 | `tests/infrastructure/pipeline/test_workflow_local_actions.py` |
| A word that ends an issue counts only where it starts a line, outside a fenced block. A sentence that quotes such a line ends nothing | #416 | `tests/infrastructure/pipeline/test_atlas_bot.py` |
| A test job installs every package from a lock file with hashes, the product's packages too | #407 | `tests/contracts/test_ci_lock.py` |

### Scripts

| Rule | From | Held by |
|---|---|---|
| Every shell script is read by shellcheck at warning level, and no line switches a warning off | #342 | `shellcheck` |
| A script keeps the downloads and logs of a run in a temporary folder that it makes for that run, and says where they are when the run fails | #409 | `tests/infrastructure/bootstrap/test_bootstrap_run_folder.py` |
| A script that removes a folder names it first, and refuses a setting that is empty, is not a full path, or is or holds the home folder or the repository | #414 | `tests/infrastructure/bootstrap/test_uninstall_script.py` |
| A research file that a report freezes keeps the bytes whose SHA-256 the report publishes | #1366 | `tests/contracts/docs/test_frozen_research_files.py` |

### Product code

| Rule | From | Held by |
|---|---|---|
| A path is judged by where it leads, not by its text: a read inside the workspace goes through the confined reader | #309, #338, #348 | the tests of #339 and of those changes |
| A refusal gives its true reason | #353, #354 | the tests of those changes |

### Documents

| Rule | From | Held by |
|---|---|---|
| Every document is on the docs index | #345 | review |
| Content goes into the document that owns the topic, so that nobody misses a rule because it stands elsewhere. A new documentation file needs a maintainer's approval | #300, #362 | `integrity check` |
| A number on a quality page is measured, and the page says on what and when | #311, #347 | review |

## The reference-client suites

The 3.x agent loop and its terminal client are the reference client of the
4.0 endpoint. Their tests take the most time of a change to the proxy, so
they run only when a change touches them. `scripts/ci/reference_client.py`
holds the one list of their files. When no changed file is on the list:

- `go test (proxy)` does not run the gate `go-reference-client-test`.
- `e2e acceptance (proxy + sandbox + fake llama)` leaves out the files that
  start the 3.x proxy.
- `proxy and TUI tests (no model)` runs only the TUI tests, and `replay (proxy)`
  runs no test.

Each of these jobs still starts and reports, so a required check never waits.
A push to `main` and a run started by hand always run all of them.

`go test (proxy)` also runs `scripts/ci/reference_client.py --check`. It fails
when a Go file that the 3.x proxy is built from is not on the list.

## The replay tests

The proxy is tested from outside on recorded sessions (`tests/replay`). It
runs as a binary built from the change. Its four services (the model, the
sandbox, V3 and the lens) are stand-ins that play a recording. Each request
the proxy sends to one of them is compared, whole, with the next recorded
request. The events the proxy sends to the client and the files it leaves are
compared too.

- A recording is one JSON file in `tests/replay/recordings/`. It says where
  it came from: the task, the set the task belongs to (e2e, smoke or
  development, and no other), the commit, whether the model replies were
  written by hand or captured from a model, and what the case is for.
- The proxy makes its calls one after another, so the order is held across
  all four services: a call to the sandbox where the recording has a call to
  V3 fails the case. A recording of a session in which the proxy calls two
  services at the same time says `"order": "per service"`.
- Left out of the comparison, by name, are the fields of an event that
  differ from run to run: six times and one estimate that depends on how
  long the path of the workspace is (`VARIES_IN_EVENTS` in
  `tests/replay/recording.py`). A field that is added later is compared.
- One event is left out whole: `llm_prompt_progress`. The proxy sends it on
  a clock of its own, every 100 ms while the model has given no first piece
  of its reply, so how many there are follows the speed of the model. No
  replay holds how many of them come, or when. It is the same rule as for
  the requests that the proxy sends on its own clock.
- A test here does not know how the proxy is built inside, so a change that
  only moves code does not touch it. A change in what the proxy sends, says
  or writes on a recorded session fails it, at the first place the run
  differs.
- A green replay means the same behaviour on these recorded sessions. It
  does not mean correct. It cannot show how a real model reacts to a changed
  message, because the replies are fixed.

The cases: a normal session; a tool call that is not well formed; a reply
that is cut off; the same call again and again until the proxy stops the
session; an edit that would leave the file unparseable; a write of a whole
existing file, which is refused and redirected; and a `done` before anything
was run. In these seven the replies of the model are written by hand.

The recording tool can also take the replies from a real model server
(`--model-at`). A session that is recorded so holds the proxy to the real
form of a reply: a stream in many small pieces, with the mistakes that this
model makes. It is one sample. The model answers in another way the next
time, and the replay says nothing about that. The tasks for it are the e2e
task of the seven cases and the three tasks of the nightly's smoke run, and
no other.

- The reply is given on to the proxy piece by piece, as the model server
  sends it. So the proxy waits as in a live session.
- With a real model the commands of a session are the model's own choice,
  and each prompt is answered with yes. Record such a session in a
  container, not as a plain process of a person's machine.
- No recording holds a path of the machine that it was made on. The sandbox
  of a recording gets a small fixed environment. And the tool does not
  write a recording whose text holds the home folder of the user who
  records, or the folder of the model's file. The bare name of that user
  is not looked for: it can be an ordinary word, and the text of every
  session holds ordinary words. A bare name that a command prints is kept
  out by the container: the user of the recording has no name there.

| Command | What it does |
|---|---|
| `python -m pytest tests/replay` | Replays every recording. The tests build the proxy themselves and need Go. `make verify` runs them when a file of the proxy changed |
| `python -m tests.replay.record <case>` | Makes a recording from a scripted case, with the real sandbox executor of the checkout. Needs the packages of `services/sandbox/requirements-runtime.txt` |
| `python -m tests.replay.record <case> --model-at <port>` | Records a session that a real model answers, for a case named `real_model_...`. The model server answers at that port of the machine that records (127.0.0.1). The recording keeps what the model said, the name of the model's file and the build of its server. Needs the same packages |
| `python -m tests.replay.rewrite <case>` | Writes the expected side of a recording again from the proxy of the checkout: the text of each request, the events, the end files. The recorded answers stay |
| `python -m tests.replay.reach [--checks]` | Says how much of the proxy the recordings run through, by file, and which check functions no case reaches |

A recording is an expected value. When a change is meant to alter what the
proxy does on a recorded session (a text the model reads, a field of a
request), the expected side is written again in the same pull request with
the rewrite command, so the diff of the recording shows exactly what changed.
The pull request says which behaviour changed and why, and a maintainer
approves it. When the change alters which calls the proxy makes or their
order, the recorded answers no longer fit and the session is recorded again.

How far the cases reach today: they run the handlers of 4 of the 16 tools
(read_file, edit_file, structural_edit, run_command). The other 12 are
registered at start and never run; their code is not covered by a replay.
The reach command counts a function as reached when one statement of it ran,
and a tool's handler sits inside the function that registers the tool, so a
tool that no case uses still shows 1 to 8%.

What a replay cannot reach today: at a replay no command really runs, so a
file that a command would make does not exist. Every check that reads such a
file (a deliverable written by a script, the output of a build) is outside
the replays, and a session whose command changes a file that the proxy reads
later cannot be recorded; the recording step refuses it. The way to lift
this: the recording keeps, for each call to the sandbox, the files that call
changed, and the stand-in puts them into the workspace at a replay.

## A change to text that the model reads

The replay job compares each request that the proxy sends with a recorded
one, in full. So a change to a prompt, a tool description, the grammar or
the schema turns `replay (proxy)` red until the recordings are made again,
and a changed recording marks such a pull request. Two things follow:

- **Text that every request carries** (the system prompt with the tool
  descriptions, the grammar, the schema of the reply): the job
  `smoke result` is red until the development server wrote the green
  status `server/smoke` on the head commit. The job sees such a
  change from the recordings themselves: the part has other values than
  on the base, and none that the base's recordings had. A part that no
  request carries any more counts, and so does a part that is new in every
  request. The recordings it reads are those of what would land, the
  merge of the pull request into its base, against those of the base as
  GitHub made that merge on it: a branch made on an older base (or on
  `main`, which has no recordings) is judged by its own change only. The
  status is read on the pull request's head commit, where the server
  writes it.
- **Any other text** (a note, a refusal or a steer that the proxy writes in
  one situation): the pull request adds or changes a recording that shows
  the text in its situation. The recording is the proof, and no smoke run is
  asked for.

The smoke run is three fixed tasks of the driver, once each, with a real
model, on the development server. A maintainer reads the whole change and
pushes the head commit to a branch `smoke/<name>`; nothing on GitHub starts
the run. The server finds the branch, makes the run, and writes its result
on that commit as the status `server/smoke`.

- The job is green when the newest `server/smoke` status of the server on
  the head commit is green.
- It counts only a status that the server's own account wrote, and it
  compares the id of that account, not a name. A status of that name by
  another account counts for nothing, and the output of the job names it.
- A red status of the server is red. The line for a server that is not
  available does not set it aside: the change was tried.
- A line in the text of the pull request that says a smoke run passed is
  not read.
- The status is for one commit. A new commit of the pull request needs a
  new smoke run.
- A status that comes later does not start the job again. To read it,
  start the job again by hand ("Re-run jobs"), or edit the text of the
  pull request.
- The job has a token that can read the statuses of a commit, and nothing
  more than it had before.

What the result says, and what it does not say:

- The smoke result says that a session still runs with the new text: it
  starts, the model's replies are read, the tool calls run, it ends. It is a
  yes or a no, with the seconds. It is not a score.
- A pass does not show that the model behaves as well as before. A claim
  about behaviour needs a measurement of its own: two builds, enough
  sessions, the affected sessions shown from the diff, and the rule written
  down before the run.
- The three tasks are fixed and are the driver's own. They are never taken
  from held-out data, and no product text names them.
- No text is changed to make the smoke pass. After two red smoke runs the
  change stops and is thought over.
- When the server is not available, the pull request says so in one line.
  The change is then not tried with a real model before it merges; the
  first nightly run after the server is back covers it. The replay tests
  are no check of such a change: its recordings are written again from the
  new text, so they pass. The line, with the mark of the text:
  `No smoke run: the server is not available. Not tried with a real model; the first nightly run after the server is back covers this text (text <mark>).`
  The mark is made from the text that every request carries
  (`scripts/ci/smoke_result.py --mark <commit>` prints it). The line counts
  only while the server wrote no status for the head commit.

The limits of the job:

- It holds that the server's own account wrote a green status on the head
  commit. What the run did is in the report on the server.
- It is not a required check. A red `smoke result` is for the maintainer
  who merges.
- Anybody who can edit the text of the pull request can write the line for
  a server that is not available. A maintainer reads the text before the
  merge. If the job is ever made a required check, that line needs a sign
  that only a maintainer can give.
- v3-service builds prompts of its own, and no recording looks inside it.
  For a change to one of them no smoke run is asked for: nothing can show
  today that the three tasks send the changed text.

## Tests that the plain jobs leave out

The pytest jobs run with `-m 'not integration'` (`addopts` in
`pyproject.toml`). A test that carries the `integration` mark is not run by
them. Such a test needs a running stack: the model server, the sandbox
service, the built TUI, or a running 3.x proxy.

A test gets the mark in two ways: from a mark in its own file, or from the
hook `pytest_collection_modifyitems` in `tests/conftest.py`. The hook gives
the mark to every test of the files it lists.

The marked files are in six groups, by what they need. Each group is run
in one place.

| File | Tests | What it needs | The job that runs it |
|---|---|---|---|
| `tests/infrastructure/sandbox/test_sandbox.py` | 41 | a running sandbox service | the job `sandbox tests (containerized)` |
| `tests/infrastructure/sandbox/test_sandbox_java_kotlin.py` | 24 | a running sandbox service | the job `sandbox tests (containerized)` |
| `tests/infrastructure/sandbox/test_sandbox_ruby_php.py` | 18 | a running sandbox service | the job `sandbox tests (containerized)` |
| `tests/infrastructure/test_tui_render.py` | 8 | the built TUI | the job `proxy and TUI tests (no model)` |
| `tests/infrastructure/test_tui_commands.py` | 4 | the built TUI | the job `proxy and TUI tests (no model)` |
| `tests/infrastructure/test_control_plane.py` | 5 | a running 3.x proxy | the job `proxy and TUI tests (no model)` |
| `tests/infrastructure/test_llm.py` | 30 | a running model server | the nightly run, on the development server |
| `tests/infrastructure/test_engine_conformance.py` | 7 | a running model server | the nightly run, on the development server |
| `tests/infrastructure/test_nightly_images_docker.py` | 1 | a Docker engine and the network | the job `sandbox tests (containerized)` |
| `tests/infrastructure/test_pipeline_connections.py` | 5 | the endpoint profile with a fake engine | the job `Pipeline connections` |
| `tests/infrastructure/test_v3_connections.py` | 10 | the endpoint profile with a fake engine | the job `Pipeline connections` |
| `tests/infrastructure/test_guide_with_a_client.py` | 3 | the endpoint profile with a fake engine | the job `Pipeline connections` |

- That is 156 tests in 12 files: 83 for the sandbox, 12 for the TUI, 5 for
  the 3.x proxy, 37 for the model, 18 for the connections of the endpoint profile,
  and 1 that asks a real Docker engine
  what it removes with an image's name by digest.
- GitHub's runner has Docker 28.0.4 with the storage driver overlay2, not
  the image store of containerd. So on GitHub that one test proves that
  the guard keeps the name by digest: with the guard taken out it fails on
  the answer of the code itself, on any store. What Docker itself does on
  the store of containerd, the kind that the development server has, was
  shown by tries on a developer's machine.
- The groups, their files and their numbers are in one place:
  `scripts/tests_counted.py`. A test in the test suite holds that list, the
  hook's list, this table, the jobs and the number of test functions in
  the files the same.
- A run of a group holds only when every one of its tests was collected,
  none failed and none was skipped. pytest ends with status 0 for a run in
  which tests were skipped, and a missing package skips a whole file with
  no other sign: the five sandbox and model files import `httpx` with
  `importorskip`, and `test_engine_conformance.py` skips each of its tests
  when `httpx` is absent. So no job reads the status of pytest here.
  `scripts/tests_counted.py` reads the result file that pytest writes, and
  the nightly run uses the same judge.
- `sandbox tests (containerized)` builds the sandbox image from the change
  and starts it as the stack starts it: by the `sandbox` service of the
  compose file, with its read-only base, its tmpfs mounts, its dropped
  capabilities and its limits. The job gives none of these itself, so a
  change of the stack's settings is under test by itself. The build
  downloads tools from servers outside GitHub, so a build that fails is
  tried once more. It waits for the service's own health answer, and runs
  the 83 against it. The languages are in the image. No test asks the
  runner for `javac`, `kotlinc`, `ruby` or `php`: a sandbox that cannot run
  a language fails its tests.
- `proxy and TUI tests (no model)` builds the TUI from the change. The 12
  TUI tests read the TUI's own screen in a terminal. The test without a key
  and the test of `/record` start no endpoint. The other TUI tests build the
  endpoint from the change and start it with a fake engine. The test of
  `/record` runs the real `atlas record` of the change on one saved turn. The test of `/chat` runs the
  real `atlas chat` and `atlas record` of the change against the endpoint. When the change touches the
  reference client, the job also builds the 3.x proxy, starts it with no
  service behind it and runs the 5 that ask its own answers. None needs a
  model.
- The nightly run supplies a real model server for the 37 model tests.
  Two conformance cases check tool calls and token counts on the chat interface.
  The five cases in `TestStockLlamaCpp` check stock llama.cpp features,
  among them the token count of a chat request.
- The jobs `sandbox tests (containerized)` and `proxy and TUI tests (no model)`
  are required checks on a pull request into `dev`. They are not required on
  `staging` or `main`. `Pipeline connections` is not required.
- Among the 83, a program of each of Java, Kotlin, Ruby and PHP is run and
  is checked for its syntax. Four `sandbox smoke` jobs did that before, each
  with a build of the same image. They are gone.
- To run a group by hand:
  `pytest -m integration $(python scripts/tests_counted.py --files sandbox)`
  with `SANDBOX_URL` set to a running sandbox; `tui` after
  `cd clients/tui && go build -o atlas-tui .`; `proxy` with
  `ATLAS_PROXY_URL`; `model` on a host with the stack up.
  For the model group, set `LLAMA_URL` and `ATLAS_MODEL_NAME` to the server address and model name.
  Set `ATLAS_CTX_SIZE` to the total context size and `ATLAS_PARALLEL_SLOTS` to the slot count used at launch.
  The nightly run reads both sizes from the running container.

## Docker Hub and the checks

15 jobs build or run an image of Docker Hub.
They are the five install jobs, `sandbox tests (containerized)`,
`Pipeline connections`, the seven
`PR build check` jobs, and `rocm` in `container-scan.yml`. When Docker Hub refuses a pull for its limit, or its
token service does not answer, such a job is red and the change is not at
fault. Five of them are required checks, so that red also takes a pull
request out of the merge queue.

So each of these jobs has a second source for its images, the mirror
`mirror.gcr.io`, through one step: `.github/actions/docker-hub-mirror`, which
runs `scripts/ci/docker_hub_mirror.py`. The step does two things.

- It sets the one key `registry-mirrors` in the settings file of the Docker
  service and starts the service again. Every other setting stays as it is.
  A build then asks the mirror first and Docker Hub second. When the service
  does not come back, or does not name the mirror, the step is red and no
  later step runs.
- It pulls the images that the job runs with `docker run` by the mirror's own
  name and gives them the name of Docker Hub. A runner is logged in to Docker
  Hub, and for `docker run` the service sends that login to the mirror too,
  which refuses it; with the mirror's own name no login goes. When the mirror
  does not give an image, the step says so and the job pulls it from Docker
  Hub, as it did before.

What follows from it:

- The install matrix runs `ubuntu:22.04`, `ubuntu:24.04`, `debian:12` and
  `rockylinux/rockylinux:9` by tag. Those five jobs run the mirror's copy of
  each tag, which can be older than the one of Docker Hub. The step prints
  the digest of each image that it took from the mirror.
- An image that a Dockerfile pins by its digest is the same image from the
  mirror: Docker checks the digest.
- The four `PR build check` jobs have a builder of their own. It pulls the
  base images itself, so it has the mirror in its own settings. Its own
  image comes from the mirror by the mirror's name; when that setup step
  fails, a second one sets the builder up from Docker Hub.
- GitHub pulls the image of a job's `container:` or `services:` before the
  first step, so the step cannot help there. A test refuses such an image of
  Docker Hub.
- A test reads the workflow files: every job that builds or runs an image for
  a pull request or in the merge queue has the step after its checkout and
  before its first docker command, and the step is given the very images
  that the job runs. The test lists jobs without the step and checks why
  each cannot run for a pull request.
- The step does not help on a day when the mirror and Docker Hub both give no
  answer.

## Ubuntu mirrors and the install matrix

The Ubuntu hostnames are served by several servers. For a few hours, those
servers can hold different package versions. Then an install job fails with
a 404 or with an index of the wrong size, and the change is not at fault.

So the Ubuntu install jobs ask the Azure mirror first, then `archive.ubuntu.com`.
The list file `/etc/apt/ubuntu-mirrors.txt` names both. The retry delay is off,
so apt does not wait for minutes on a mirror that is down.

The limit: both sources can fail on the same day, and then the job is red
again. The Debian job keeps its own sources. The Rocky Linux job is not changed.

## The nightly run

`scripts/nightly_run.py` is one run for the development server, in a folder
of its own. A timer on the server starts it (see "The timer" below). It is
not a CI job: a check on a pull request cannot see a real model that got
slower, and it has no model server for the 37 tests above that need one.

The nightly run is best effort. The server is one machine, and it is not
always on. A night with no run is not a failure: the server was off, the
card was in use, or the images were not of the head yet. No check and no
rule of this repository waits for the nightly run, and one command switches
it off (the timer is disabled).

Each night it:

1. takes the head of `dev`. When that changes the script itself or one of
   the six files it loads (`scripts/tests_counted.py`, the judge,
   `scripts/nightly_images.py`, the images, `scripts/nightly_statuses.py`,
   the sending of the statuses, `scripts/nightly_trend.py`, the
   comparison of the nights, `scripts/nightly_clients.py`, the live client
   check, and `scripts/server/atlas_queue.py`, the queue whose lock is the
   lock of the card), the new copy does the run, so a repair of one of them
   acts in the night after its merge;
2. stops a stack of its own name that an earlier run left: a run that was
   killed leaves its stack, and Docker starts that stack again. Then it
   reads the settings of the server (the name of the model, the folder of
   the lens's files, and no token file). A wrong one ends the night here,
   before any image, with the line to fix. The stop of a left stack comes
   first, as it needs only the name of the model;
3. takes the `dev` images of the registry under names of its own. It reads
   the digest of each `<image>:dev` from the registry with no pull, pulls
   the image by that digest, and names it
   `localhost/atlas-nightly/<image>:night`. No tag of the server moves, so a
   usual stack on the same machine keeps its own `:dev` images. Then the run
   compares the commit that each image was built from
   with the head. The images of a push come some minutes after it, so the
   run looks again every two minutes, for up to twenty, and takes the head
   again each time;
4. takes the lock of the graphics card, and reads what the card holds;
5. starts a stack under the name `atlas-nightly`, on loopback ports of its
   own, so that it stands beside a stack on the usual ports, and asks the
   services whether they are whole;
6. runs the driver `scripts/eval/e2e-reliability.py` with three fixed small
   tasks, once each, and keeps the seconds and the tokens of each. Before
   each task, the driver waits up to 60 s for the stack to say that it is
   ready, and keeps the wait in its result (`ready_wait_s`);
7. runs the tests that need a real model, and judges pytest's result file
   with the judge of such runs: all 37 of them are to be collected and to
   pass, and none is to be skipped;
8. asks the services again, and writes one report: the commit, the digest
   of each image, what the services said, the seconds and the tokens of
   each task, the tests collected, passed, failed and skipped, and the
   trend (see "The trend" below);
9. keeps the last 200 lines of each service's log in its report folder
   (`<service>.log`), and stops its stack; both also when a step failed or
   the time ran out. A log that cannot be had is one line of the report
   (`logs_not_saved`) and changes neither the result nor the exit status;
10. runs the live client check under the same lock (see "The live client
    check" below).

Steps 1 to 3 need no card. They come before the lock, and the time limit of
60 minutes does not count them. Step 10 has a time limit of its own. A task of
step 6 has a time limit of 11 minutes, longer than the 10 minutes after which
the stack ends a session itself, so the stack ends a slow session and the
driver does not cut it.

The first line of the report is its result:

| Result | When |
|---|---|
| `passed` | No fault below was found |
| `failed: ...` | A step did not end, the time limit was reached, a service was not whole after the start or at the end, the driver found a defect of the harness, a test failed, a test was skipped, the tests collected were not 37 (a missing package skips whole files without another sign), the stack could not be stopped, or none of the three tasks was done (`failed: none of the three tasks was done`) |
| `not run: the card was in use` | Another run held the lock of the graphics card, for a night also after the wait for it to give way; then the result names that run, and a later look of the night's hour starts the night again. Or a process computed on the card; then the result gives how many processes and how much memory |
| `not run: the images are not of the head of the branch yet` | After the wait an image was still not built from the head of `dev`. Nothing more is done: the numbers would be those of another commit |
| `not run: too little room for ...` | Before a pull or a build, Docker's disk had less free room than that step needs with the reserve after it. Nothing more is pulled or built, and no stack is started |

- A task whose change did not land is in the report and does not fail the
  run. A run fails when none of the three tasks was done; one or two failed
  tasks do not fail it. That number moves with the model and with chance;
  one night says little.
- A skipped test fails the night, and the result gives the reasons. A
  skipped test counts as collected, so the number 37 does not show it. One
  of the tests compares the served model with the name in
  `ATLAS_MODEL_NAME` and skips without it: the run reads that name from
  `nightly.env` and gives it to the tests. A comment after the value is not
  part of the name, as compose reads the file.
- A failed test is named in the result.
- Counting nights, for a number such as "passed in 9 of 10 nights": a night
  counts as passed only with the result `passed`, which needs every one of
  the 37 tests collected, none failed and none skipped. A night that is
  `not run`, and a night with no report (the server was off), counts
  neither as passed nor as failed. At most one run counts for a night: the
  first one whose result is not `not run`. The trend (see "The trend"
  below) counts nights in the same way.
- Whole: the health check of the lens in the compose file asks whether the
  process serves, so a stack can be healthy for Docker with a lens that
  cannot score. The run asks the proxy's `/ready` (the model server, the
  lens, the sandbox, v3-service) and the lens's own `/ready`, each inside
  its container. The lens's `/health` goes into the report for the reader:
  whether its self test passed and whether it has its calibration. A lens
  with no calibration scores, and does not fail the run.
- The run takes a lock file before it uses the graphics card: the lock of
  the server's queue of heavy runs, `~/atlas-queue/lock`
  (`scripts/server/atlas_queue.py`). So a queued job and the run never hold
  it at once. A night that finds the lock held asks the queue for it, as the
  queue's own nightly does: a job that yields stops. The night's request
  keeps back development jobs only. A development job that sees the request
  waits before it tries the lock. These runs do not read the night's
  request: a queued smoke run, a smoke run of one commit, and a run that
  takes the lock with flock. Any of them can take a freed lock first. The
  night waits for the lock until one deadline. The `--yield-wait-minutes`
  option sets the wait limit. Its default is 20 minutes. The deadline counts
  from the start of the original wait. If another run takes the lock first,
  the night keeps waiting until that deadline. The night never stops a job
  itself; after the wait it is not run, and the result names the holder from
  the queue's note. The next
  look of the night's hour starts the night again. A smoke run of one
  commit does not wait. A run of another kind that needs the card goes
  through that queue, or takes the same file:
  `flock ~/atlas-queue/lock <command>`. The timer starts the run directly,
  not through the queue. A night or a smoke run of one commit that is itself
  the command of the queued job that holds the lock uses the card under that
  lock: it asks no job to yield, and its report has the line `card_lock`
  with the job's name from the note. The run checks this with the queue's
  note: the note has to name the run's own process group, and the leader of
  that group has to run the noted command.
  A stack that simply runs takes no lock, so
  the run also asks `nvidia-smi` which processes compute on the card. Where
  that tool is missing, the report says that the card was not read.
- To start a night by hand, book the card on the development server, and
  give the night as the booked command. The booking runs its command as a
  development job of the queue, so the night runs under the booking's lock.
  Without a booking tool, start the same job of the queue yourself:
  `python3 ~/atlas-nightly/tree/scripts/server/atlas_queue.py dev --
  ~/atlas-nightly/venv/bin/python ~/atlas-nightly/tree/scripts/nightly_run.py
  --dir ~/atlas-nightly --python ~/atlas-nightly/venv/bin/python`.
- Only one run of a folder goes at a time.
- The stack of the run has no service token: the driver and the tests above
  send none. A user's install has a token when `atlas init` was run.
- The run writes only inside its own folder, and it stops and removes only
  the containers of its own compose project.

What a run keeps on disk:

- On Docker's disk: one set of the five images, under the run's own names.
  When the registry has another image for a service, the run removes its
  last one before it pulls the new one. It removes by the two names that
  the run itself gave that image, its own name and the name by digest that
  its pull left, by no other name, and it never prunes. Docker deletes a
  layer only when no other image uses it, so an image of another name
  keeps every layer.
- With a name by digest Docker also removes every tag of the same
  repository that names the same image (seen with Docker 29 and the image
  store of containerd). Such a tag, like `<image>:dev` or `<image>:eval`,
  is not the run's own. So the run first asks Docker which names the image
  has, and leaves the name by digest alone while a tag of the same
  repository is among them. The name stays written down, and a later run
  removes it when no such tag names the image any more.
- An image that a smoke run builds is removed at the end of that run. The
  build cache that such a build leaves is not removed: it cannot be told
  from the cache of another build on the machine. `docker builder prune`
  removes it, by hand.
- In the folder of the run: one folder for each run under `reports/`, one
  small file for each status, and the workspace of the last session. A
  smoke run that builds keeps its copy of the commit's build folders in its
  report folder. Nothing removes an old report folder.

### The result on GitHub

A run puts its result on GitHub as a status of the commit that ran:
`server/nightly` on the head of `dev` that the night ran, and `server/smoke`
on the commit of a smoke run. A night also puts two more statuses on the
same commit: its trend as `server/trend` (see "The trend" below), and the
live client check as `server/clients` (see "The live client check" below).

| Result of the run | Status |
|---|---|
| `passed`, with no harness defect in the three sessions and, for a night, each of its 37 tests passed, none failed and none skipped | Green |
| `failed: ...` | Red |
| `not run: ...` | None |

- The text of a status has fixed words and numbers only: `passed` or
  `failed`; `started` with the start time of the run in UTC, in the form
  `2026-10-08T08:00:03Z`; the number of sessions with no harness defect;
  and the numbers of the tests, or the mark of the text. It has no path, no
  name of a machine, and nothing that a tool, a test or the model wrote. It
  has no link.
- No required check has a name that starts with `server/`. The server is
  one machine that is not always on, so a night with no status counts
  neither way.
- The status is written with the key of a GitHub App of its own. The app
  has one right, "Commit statuses", on this one repository. For each send
  the run makes a token that is limited to this repository and to statuses.
- The key is a file on the server, outside the folder of the run, that only
  the user of the run can read (`--status-key`). `openssl` signs with it and
  gets it as the path of that file: the script never reads the key. The key
  is in no container, in no environment of a command, in no log, in no
  report and in no status. A key file that the group or others can reach,
  or that lies in the folder of the run, is not used: the report says so,
  and the run goes on.
- The script calls one fixed address, GitHub's own. It has no argument and
  reads no variable for another one, it uses no proxy that the environment
  names, and it does not follow an answer that points to another place.
- Sending changes neither the result nor the exit status of a run. A status
  that cannot go out (GitHub cannot be reached, or the key is refused or
  not there) waits in the folder `to-send` of the run's folder. Each later
  run and each look of the timer tries it once. After 14 days it is set
  aside into `not-sent`. A status that went out lies in `sent`. A status
  that is sent twice does no harm.
- The folder `to-send` is checked like the key: it is a folder of the user
  of the run, and nobody else can write into it. A file in it is sent only
  then, and only when the file itself is the run's own.

### The trend

A night also compares the seconds and the tokens of each task with the
nights before it (`scripts/nightly_trend.py`). One slow night says little,
because the model and chance move these numbers. So only a change that
stays counts.

- The tokens of a task are the proxy's count for its session: the largest
  `total_tokens` of the session's `llm_call_end` events. That number grows
  over a turn, and each task is one turn. The tokens of v3-service are not
  in this count.
- The nights are counted as "Counting nights" above says. A task whose
  session had a harness defect gives no value for that night. A value of 0
  counts: a session with no call of the model has 0 tokens.
- For each task and each measure, the run takes the median of the 7
  counted nights before the last 3 nights. Then it divides the value of
  each of the last 3 nights by that median, to 2 decimals.
- A change stayed when all 3 values are more than 1.5 times the median,
  or all 3 are less than the median divided by 1.5. This rule uses the
  values, not the rounded ratios. With a median of 0, each value above 0 is
  a rise, and the report gives no ratios.
- A median needs the values of at least 5 nights. With fewer, the report
  says `too few nights` for that task and measure.
- The report of each night has a part `trend` with the median and the
  ratios of each task and measure. These limits are a start: the reports
  keep the ratios, so that the limits can be set from the data later.

The night puts its trend on its commit as a second status, `server/trend`:

| Trend | Status |
|---|---|
| A change stayed for a task and a measure | Red |
| No change stayed | Green |
| Too few nights for each task and measure, or the run is not the counted run of its night | None |

- The first `server/trend` can come on the 8th counted night: 5 nights for
  the median, then the last 3.
- The text of the status has fixed words, the start time of the night,
  and the first change that stayed with the ratio of this night, as in
  `a change stayed; started 2026-10-08T08:00:03Z; offbyone seconds: 3 times
  the median`. After a median of 0, the text says `more than a median of
  0` in place of the ratio. The report has the others.
- The trend changes neither the result of the night, nor its exit status,
  nor its `server/nightly` status. A smoke run gets no trend.
- The status is kept and sent as the other statuses are.

### The timer

A timer on the server starts the script with `--tick`, every 15 minutes.
A look that comes due while the one before still runs does not start beside
it: it starts as soon as that one ends, and the times that passed meanwhile
give that one look, not several. The server only calls out: it has no open port, no tunnel and no runner for
this. One look:

1. sends each status that waits;
2. starts nothing when Docker's disk has too little free room, and no
   smoke run when the graphics card is in use;
3. runs the night, when the hour of the night has come (`--night-hour`, in
   UTC) and no night was started that day. A night whose lock of the card
   stayed held does not count: a later look of the hour starts it again;
4. or else runs the tip of one branch `smoke/<name>` that has no result
   yet;
5. or else does nothing, and leaves no report.

- The room: a look that would start a run first reads the free room of
  Docker's disk, at Docker's own folder and at the folder of containerd.
  With too little it starts nothing and says `nothing is started: too
  little room on Docker's disk (<n> GB free, <m> GB needed)`. The usual
  stack is then not stopped, and no status is written. `--docker-folder`
  names another folder to read.
- The look wants two numbers, and each is a setting:
  - `--reserve-gb`, 5 GB when it is not given, before every run. It is for
    what the containers of the stack write and for an image that grew. It
    is a choice, not a measure.
  - `--first-set-gb`, 17 GB when it is not given, on top of the reserve,
    while Docker has not an image under each of the run's five own names.
    The look asks Docker that with one question. The measure: the five
    images were 4.18 GB compressed in the registry and 12.9 GB unpacked
    when this was written, and the image store of containerd keeps both. A
    server that has some of their layers already needs less. Compare the
    layers of the registry's images with the layers of the images on the
    server, and give the smaller number as `--first-set-gb` in the
    server's copy of the unit.
- The run reads the free room again before each pull, and before each
  build of a smoke run. When the room of that step and the reserve after it
  are not there, the run ends `not run: too little room for <the step>
  (<n> GB free, <m> GB needed)`. Nothing more is pulled or built, and no
  stack is started. The usual stack is started again as after any run.
  - The room of a pull: the run reads the layers of the image from the
    registry, with no pull, and counts those that no image on the server
    has yet. A layer counts as there only together with every layer under
    it. The registry gives the compressed size only. On disk a layer is
    given 4.1 times that, for the compressed and the unpacked layer
    together. The measure: the five images took 17.1 GB on disk for 4.18 GB
    compressed when this was written. One image alone took between 3.3 and
    6.3 times its compressed size; the reserve is for that difference.
  - The room of a build: that of the finished image as the registry has
    it for the service, with no layer counted as there. What a build
    writes cannot be known before it. It can be more than its finished
    image: the images that the build starts from, and its cache. The
    reserve is for that.
  - The room is read after the last image of the service was removed: the
    removal frees room, and it can take away layers that the new image
    has too. So when a pull is refused, that last image is gone, and the
    next look wants the room of a first set again.
- The report of a run says the free room on Docker's disk before the run
  and after it, in GB (`free_gb_before`, `free_gb_after`).
- A tip has a result when the app wrote a `server/smoke` status on it. The
  look compares the id of the account that wrote the status
  (`--status-writer`), not a name: a status of that name by another account
  changes nothing. A tip also has a result when the folder of the run holds
  a run for it that made a status, or that did not take place for a reason
  of the commit itself.
- Before a tip runs, the look asks GitHub which account moved the branch to
  that commit. The tip runs only when that is a person on the list of the
  server (`--smoke-by`). Else nothing runs, one line says so, and no status
  is written. This guard does not rest on the rules of the repository.
- The timer runs only the repository's own code by itself. The look knows
  who pushed a branch, not whose code the commit is. So it also asks GitHub
  for the pull requests of the commit, and the tip runs only when it is the
  head of an open pull request from a branch of this repository. A pull
  request from a `smoke/` branch does not count: a person can push
  another's commit there. The head of a pull request from another
  repository, a commit with no pull request and the head of a closed one
  are not run by the timer; one line says so, and no status is written.
- The timer starts a smoke run only in the hours for smoke runs
  (`--smoke-hours`, in UTC, as in `22-23,0-5`). With no such hours given it
  starts none. Outside them the look does not look for a smoke branch, and
  says so; a branch that is there waits. The
  night has its own hour. The unit names the hours 6 and 7. The hours are
  in UTC, so against a local clock they move by one hour when that clock
  changes between summer time and winter time; the setting is one argument
  of the unit.
- A look that finds the lock of the card held starts no smoke run. It
  starts a night all the same: the night's run asks the holder to give way.
- A look that finds a process on the card that holds no lock starts
  nothing, and the looks of the 60 minutes after it start nothing either.
  So the usual stack is not stopped and started at every look while
  something else holds the card. A look for a night does not read the
  card: the night's run does, after the images, and a process there leaves
  the night not run.
- The name after `smoke/` is one part of letters, digits, `.`, `_` and `-`.
- `--smokes-a-day` bounds how many smoke runs the looks start in one day.
  Without it the bound is 6.
- The looks at GitHub need no key. GitHub answers 60 such calls an hour from
  one address. A look that gets no answer starts no smoke run.
- `--tick --look` says what is due and starts nothing. Its status is 0 when
  a run is due and 3 when none is. A server whose usual stack holds the card
  asks this first, and stops that stack only when a run is due.
- A look decides with the script that the last run left in the tree: only
  a run moves the tree to the head of `dev`. So a change to what a look
  decides does not reach a server whose looks start nothing. Move the tree
  by hand then: `git -C ~/atlas-nightly/tree fetch origin dev`, then
  `git -C ~/atlas-nightly/tree checkout --detach FETCH_HEAD`.
- The files of the timer are in `scripts/server/`. `atlas-nightly.timer`
  starts `atlas-nightly.service` every 15 minutes. The unit starts
  `nightly_look.sh`, which asks with `--look`. Only status 3 is "nothing
  due"; every other status than 0 fails the unit, so a look whose settings
  cannot be used is seen. When a run is due, the script stops the
  containers of the usual stack that run (the compose project `atlas`),
  starts the run, and starts those containers again, also when the run
  failed. The unit calls the same script once more after every look, so a
  look that was stopped in its middle leaves no stack down. That holds for
  a restart of the server too: the file that names what was stopped lies in
  the folder of the run, on disk. Docker does not start a container again
  that was stopped by hand, so the first look after the restart finds the
  file, starts the usual stack before anything else, and says so.
- The unit has no condition and gives nothing through the environment. The
  path of the key is an argument of the script.

### The smoke run of one commit

`scripts/nightly_run.py --dir <folder> --commit <full id>` runs the three
sessions for one commit of a branch, with a real model, and nothing else. It
is for a pull request that changes text which every request carries. A look
of the timer starts it for the tip of a `smoke/` branch, or a maintainer
starts it by hand on the development server. It takes the same locks as a
night and gives the same "not run" answers, each with status 0.

- It takes only what a maintainer has pushed under the name `smoke/`: the
  commit has to be the tip of a branch `smoke/<name>` of this repository.
  To try a commit, a maintainer reads the whole change and pushes exactly
  that commit: `git push origin <commit>:refs/heads/smoke/<name>`. For the
  head of an open pull request from a branch of this repository, the timer
  then makes the run. The head of a pull request from outside is not run by
  the timer: a maintainer who has read the whole change starts that run by
  hand, with `--commit`. The run fetches the `smoke/` branches and no other
  name.
- Why not any commit of the repository: the run builds and starts what the
  commit holds, with Docker, and a user that can use Docker can do on that
  machine what its administrator can. The address of the repository gives
  the head of a pull request from outside to a fetch by its id, so a fetch
  that works shows nothing. And a branch of another name can be one that a
  program pushes, with a change that no maintainer has read.
- A rule of the repository holds the names under `smoke/` too: only the
  organization's admins and the `maintainers` team create, push or delete
  such a branch, and no app is on its list (`scripts/setup/rulesets.sh`).
  The look's own guard stays as it is and does not rest on that rule.
- The tip, and not a commit further down the branch: one push stands for
  one commit. No workflow starts on a push to a `smoke/` branch, and a test
  holds that. The run deletes nothing on GitHub; its output gives the
  command that removes the branch.
- The commit has to stand on the head of `dev`. Then what differs from `dev`
  is what the pull request changes. Else the answer is "not run", and the
  way is to update the branch.
- No file of the commit runs on the server itself. The tree of the run stays
  at the head of `dev`. The script of the run, the driver and its modules,
  the compose files, the script that makes the mark, the model server's
  folder and the files that the stack mounts are those of `dev`. A commit
  that changes one of them is "not run", and the result names the file: the
  run would use the copy of `dev` under the name of the commit.
- It builds the image of each service whose build folder the commit changes,
  from a copy of that folder, and pulls the other images as built from the
  head of `dev`. An image that it builds has a name of this run's own
  (`localhost/atlas-nightly/...`, with the start time and the commit) and
  never the tag `dev`. Each build has a time limit. When no build folder
  differs, it builds nothing and says so.
- It runs no tests. Its result goes to GitHub as the status `server/smoke`
  on the commit.
- At its end it removes the images that it built, by their own names, and
  nothing else, also when a step failed. The copy of the commit's build
  folders (`commit.tar` and `commit/`) stays in the folder of the run, with
  its report.
- It prints one line that starts with "Smoke run on", for the person who
  started it. A run with a harness defect prints its line too, with the
  number of sessions that had none. A run that failed for another reason
  prints no line.
- The line names the text by a mark that is made from the commit's
  recordings, and the proxy sends that text. So when the commit's mark is
  not the one of `dev`, the proxy has to be built from the commit. Else the
  answer is "not run": no session would carry the text that the line names.
  The way is to put the change of the text into the same commit as its
  recordings.

What it needs on the server:

- a folder for the run, and Docker for the user that runs it, with its
  `buildx` plugin: the run reads the digest of an image from the registry
  with it;
- free room on Docker's disk: 5 GB before every run, and before the first
  one also the room of the first set of the images (17 GB when the server
  has no layer of them);
- a Python with `pytest` and `httpx`, and `git` and `openssl`;
- the file `nightly.env` in the folder, with the settings of the model for
  that server, the folder of the model files and the folder of the lens's
  files, each folder as a full path, and nothing else. The key is not in it.
  A run with no lens folder, or with one that is not a full path, fails
  before it pulls an image, and says which line to add;
- the key file of the app, outside that folder, owned by that user, with
  mode 600;
- a timer that starts the script with `--tick` every 15 minutes, with the
  client id of the app (`--status-app`), the id of the account that writes
  the app's statuses (`--status-writer`) and each person whose push to a
  `smoke/` branch counts (`--smoke-by`);
- the graphics card free for the run, which has a time limit of 60 minutes.

The server needs no `javac`, `kotlinc`, `ruby` or `php`, no Go and no built
TUI: the tests that needed them run in jobs on GitHub.

When a look with `--look` finds a run due, the timer stops the stack of the
usual install when that stack runs. After the run it starts again only what
it stopped, also when the run failed. It stops nothing else: when something
else holds the card, nothing is started.

### The steps on the server

Each step is typed by the user that runs the nightly run, on the server. The
places are fixed, each under the home folder of that user, so that the unit
needs no change.

1. The folder of the run and its copy of the repository:
   `git clone --branch dev https://github.com/inferstep/ATLAS.git ~/atlas-nightly/tree`
2. Its Python: `python3 -m venv ~/atlas-nightly/venv`, then
   `~/atlas-nightly/venv/bin/pip install pytest httpx`.
3. The settings of the model: the file `~/atlas-nightly/nightly.env`, as
   above. No key and no token goes into it. From the `.env` of the usual
   install, which takes the settings of the model by their names and
   nothing else:
   `grep -E '^(ATLAS_MODEL_FILE|ATLAS_MODEL_NAME|ATLAS_CTX_SIZE|ATLAS_PARALLEL_SLOTS|ATLAS_KV_TYPE_[KV]|ATLAS_UBATCH|ATLAS_BATCH|ATLAS_GRAMMAR_MODE|ATLAS_GPU_INDEX|ATLAS_LLAMA_MEM|ATLAS_EMBED_POOLING|ATLAS_CONTROL_VECTOR[A-Z_]*|PARALLEL_SLOTS|KV_CACHE_TYPE_[KV])=' <the usual install>/.env > ~/atlas-nightly/nightly.env`
   Then the folder of the model files, as a full path. With none, or with
   `./models`, the stack of the run looks inside its own copy of the
   repository, where no model is. Docker says where the usual model server
   takes its models from:
   `echo "ATLAS_MODELS_DIR=$(docker inspect atlas-llama-server-1 --format '{{range .Mounts}}{{if eq .Destination "/models"}}{{.Source}}{{end}}{{end}}')" >> ~/atlas-nightly/nightly.env`
   On the development server the nightly does not take the folder of the usual
   install. Its ATLAS_MODELS_DIR is `/srv/atlas-models`, which holds the model
   file that the 4.0 tests selected (see
   [model-file-selection.md](../reports/4.0/model-file-selection.md)). That
   folder has no steering vector, so the model server of the nightly runs
   without one.
   Then the folder of the lens's files, as a full path, for the same
   reason: the run's own copy of the repository has no `cost_field.pt`
   (git leaves it out), so a lens that reads that copy cannot score. Docker
   says where the usual lens takes its files from:
   `echo "ATLAS_LENS_MODELS=$(docker inspect atlas-geometric-lens-1 --format '{{range .Mounts}}{{if eq .Destination "/app/geometric_lens/models"}}{{.Source}}{{end}}{{end}}')" >> ~/atlas-nightly/nightly.env`
   Then `cat ~/atlas-nightly/nightly.env`: it has to show the file of the
   model, its name, and two folders that start with `/`.
4. The key of the app: `mkdir -p ~/.config/atlas-nightly`, then the key as
   the file `~/.config/atlas-nightly/status-app.pem`, then
   `chmod 600 ~/.config/atlas-nightly/status-app.pem`. The file lies outside
   the folder of the run, and its owner is the user that types this.
5. The unit and the timer: `mkdir -p ~/.config/systemd/user`, then
   `cp ~/atlas-nightly/tree/scripts/server/atlas-nightly.service ~/atlas-nightly/tree/scripts/server/atlas-nightly.timer ~/.config/systemd/user/`
   The unit names the app by its client id (`--status-app`), the account
   that writes its statuses (`--status-writer`), and the hours for smoke
   runs (`--smoke-hours 6-7`).
6. One look that starts nothing, to try the folder and the Python:
   `~/atlas-nightly/venv/bin/python ~/atlas-nightly/tree/scripts/nightly_run.py --dir ~/atlas-nightly --tick --look`
   It prints what is due and ends with status 0 or 3. Status 2 says which
   setting cannot be used.
7. The timer: `systemctl --user daemon-reload`, then
   `systemctl --user enable --now atlas-nightly.timer`. So that it runs
   when nobody is logged in: `loginctl enable-linger`.
8. To see what a look did: `journalctl --user-unit atlas-nightly.service`.
   The last lines are also in `systemctl --user status atlas-nightly.service`.
   The form `journalctl --user -u atlas-nightly.service` prints "No journal
   files were found" on a server that keeps no journal of the user's own
   (seen on RHEL 9).
   To switch the nightly run off:
   `systemctl --user disable --now atlas-nightly.timer`.

What a look needs on its path: `docker`, `git` and `openssl`. Docker needs
its `buildx` plugin (`docker buildx version` shows it). The Python is
named by its full path. The path of a look is the user unit's own, not the
path of a login shell; `systemctl --user show-environment` shows it.

The integrity check names a change that takes a test out of the plain jobs
this way: the mark on a test or a file that was there before, a file added to
the hook's list, or a test file moved under a folder the hook names. A test
that is new with the mark is listed for information. A test in the test
suite keeps this table and the hook's list the same.

- A name that a file gives to the mark (`live = pytest.mark.integration`,
  then `@live`) counts as the mark, also when the name comes from another
  file by an import.
- When the settings leave out one more mark, the check names the mark and
  counts the tests that leave the plain jobs through it, in how many files.
  A test that an older mark had taken out already is not counted again. A
  mark that comes back gives no finding.
- A mark is read from code. The same words in a text, as in the cases of a
  parametrized test, are not a mark.

## The canary

A check that silently stops checking looks the same as a check that passes.
The canary shows the difference. It is one draft pull request that is never
merged. Its branch is a copy of `dev` plus one harmless violation for each
check: a failing test in each test job, a lint error, a function that is too
long, a line that stops the installer. Every listed check must be red on it,
and red for its own violation.

- The list is `.github/canary.json`: each violation, the checks it must turn
  red, and the text that the log of each such check shows when it is red for
  that violation (`shows`).
- A check that is red for another cause shows nothing: a network fault makes
  a job red too. So the color is not enough. The script reads the log of each
  red check and looks for the text.
- Every check that runs on the canary is in the list: with a violation, or
  under `not_covered` (a job of a workflow) or `other_checks` (the check of
  a service) with the reason why it has none.
- Every required check has a violation that turns it red, or is under
  `not_covered` with the reason. A check that reports its findings as notes
  and does not fail for them, as `golangci-lint` and `hadolint` do, is under
  `not_covered`: no violation can turn it red. Its violation still shows
  that it reports. A test of `scripts/setup/rulesets.sh` holds this for each
  check that the script requires, so a change of the rules cannot leave one
  out before it is applied.
- A check with no violation of its own that is red through the violation of
  another check is under `side_effects`, with the path. A check with no
  violation that is red and is not there is named: a red with no cause on the
  list can hide a fault.
- `python3 scripts/canary.py check` reads the checks of the canary pull
  request and names each thing that is not as the list says: a
  listed check that passed, did not run, was skipped or has not finished; a
  check that is red but not for its violation; a check with no violation
  that is red where the list does not say why; a check that ran and that the
  list does not know; a required check the list does not know; no open
  canary pull request, or more than one; and a canary that is old. It needs
  the packages of `.github/requirements/ci.txt` and a GitHub token
  (`GITHUB_TOKEN`, or a `gh` sign-in). It changes nothing. With `--pr
  <number>` it reads that pull request; without, the one open pull request
  of the canary branch.
- The canary is old when `dev` has had a commit that the canary does not
  have for more than 14 days. The date of the commit that the canary stands
  on does not count. A canary on the head of `dev` is not old, whatever the
  age of its runs: they ran on the files that `dev` has today. What such a
  canary does not show is a runner or a service that changed since its runs.
- The check also reads two things that no run of the canary shows. Each
  required check of `dev`, `staging` and `main` has to be bound to the app
  that it comes from: a required check that is bound to no source would
  count a status of that name by any account that can write statuses. The
  three branches are in the list (`ruled_branches`). A branch of that list
  for which GitHub gives no required check at all is a finding: its ruleset
  is gone or not active. And no required check may have a name that starts
  with `server/`: those are the statuses of the development server, which
  is one machine that is not always on.
- It reads how old the newest night of the development server is: the
  newest `server/nightly` status that the server's own account wrote on a
  commit of `dev`. When the newest night started 3 or more days ago, or
  there is none in the last 15 days, one line of notes says for how many
  nights there was none; it is never a finding, as the nightly run is best
  effort. While no account is set as the writer
  (`server.writer` in the list), one line says that nothing was looked for.
  The list names the account of the app that writes the server's statuses,
  `atlas-server-results[bot]`, so the nights are looked for.

A maintainer renews the canary once a week, and after a change to a workflow
or to a file that configures a check:

```bash
git fetch origin
git checkout -B canary/must-stay-red origin/dev
python3 scripts/canary.py plant
git commit -m "canary: planted violations, never merge"
git push --force-with-lease origin canary/must-stay-red
```

When the checks of the canary pull request have ended, run the check. A check
that it names has stopped catching its violation: repair the check, not the
list. Change the list only when a job is renamed, a required check is added,
or a file that a violation edits has moved.

### The check once a week

The workflow `canary check` runs `scripts/canary.py check` each Monday at
02:47 UTC. It only reads: it renews nothing, opens no pull request and no
issue, and writes no comment. Its job has a token that can read the
contents, the pull request, the check runs, the logs of the jobs and the
statuses of a commit, and nothing else.

- A red run is the report. No issue appears. GitHub sends its mail for a
  failed scheduled run to the account that last changed the `cron` line of
  the workflow file on the default branch.
- The page of the run starts with one of three lines. "As listed": every
  listed check is red for its violation. "A finding": the lines below name
  each thing and its fix. "Not judged": GitHub could not be read, so nothing
  is known. "A finding" and "Not judged" both fail the job. "Not judged" is
  never a pass. A read of a job's log that fails is tried once more before
  the check gives up; its words then say that the log could not be read in
  two tries, and give the error.
- While the canary is as listed, that first line also says by which day it
  has to be renewed. The renew above is a step by hand, once a week, so that
  the Monday run is not red for age.
- GitHub starts a scheduled run from the workflow file of the default branch
  only. So the weekly run starts when `main` has the file. That copy is only
  the starter: the job checks out `dev` and runs the script and the list of
  `dev`. Before `main` has the file, a run can be started by hand.
- On a pull request that changes the workflow file or `scripts/canary.py`,
  the job runs with the pull request's copy of both. A pull request that
  also changes the list can be red there until the canary is renewed.

Checks with no violation, and why:

| Check | Why it has none |
|---|---|
| the four `codeql` jobs, `CodeQL`, `sonar scan`, `SonarCloud`, `SonarCloud Code Analysis` | They report findings. A finding in the planted files does not turn them red |
| `smoke result` | It turns red only for a pull request that changes text which every request to the model carries. No planted file is such text |
| `.github/dependabot.yml` | GitHub's own check of the Dependabot settings file. No planted file changes that file |
| `codecov/patch` | The service's own check of the coverage of the change. It is not there when no coverage report was sent, as on the canary |
| `dependency review` | It turns red only for a dependency with a published advisory, and none is planted |
| `K3s and Helm from the pins` | No canary fault changes `scripts/install/install.sh`. Each run checks that a wrong checksum stops the K3s installer. |
| the six `PR build check` jobs (`lens`, `proxy`, `sandbox`, `v3`, `llama`, `llama-rocm`) | A build that fails makes other jobs red for the wrong reason, so none is planted. On the canary `llama` and `llama-rocm` build, because the plant of `llama.cpp patches apply to pinned SHA` changes a file in `services/inference/` |
| `integrity check` | It reports and does not fail |
| `checks ran` | Its violation is a job that had to run and reported nothing. A plant for that takes a job out of the run, and then the red of that job is missing on the canary. It passes there, with a note: `coverage upload (extension)` is skipped behind the failed job `lint + test + build` |
| `coverage upload`, `coverage upload (extension)`, `test results upload`, `test results upload (extension)` | They send numbers to Codecov and judge nothing. On the canary the extension's coverage upload is skipped, because the job it needs is red, and the extension's results upload has nothing to send and says so |
| `dev results lookup (sends nothing)` | It reads what the merge queue's run of a commit of `dev` kept. No planted file changes that. It runs only on a pull request that changes the files of the push-to-dev results |
| the image jobs of a push (`alias image tag`, `promote moving tags`) | They are skipped on a pull request |

No check with no violation of its own is red on the canary today, except
`PR build check (llama-vulkan)`. It is red through the plant of
`llama.cpp patches apply to pinned SHA`: the plant sets the llama.cpp revision
in `services/inference/Dockerfile.vulkan` to forty zeros, and this job builds
that file, so the fetch of that revision fails. When one is red through the
violation of another check, it stands under `side_effects` in the list with
the path, and this page names it here.

A violation must fail every time. The time measures of the performance gate
have none for that reason: a planted slowdown fails only on some runs. The
gate's violation is a budget of 1 byte for the proxy binary, which every
build is over.

## The client smoke test

The workflow `client smoke` runs `scripts/client_smoke.py` each night at 04:43
UTC. It runs one task with the real OpenCode client, two times: with the
pinned release of `scripts/eval/phase0-client` and with the newest release of
the npm registry. Each run records the release that it installed.

- The client talks to the registered chat handler, in a test server on the
  loopback address. Behind the handler is a scripted engine
  (`services/proxy/internal/endpoint/clientsmoke`), not a model. The
  engine asks for one file with the read tool. It gives its answer only when
  the tool result holds the value of that file. The client must show the
  final sentence of the engine, `The value is <value>.`, or the run fails.
  The engine answers `GET /health` with 200. Only POST bodies are recorded.
- Before the task, one request without the key must get 401, with the
  message that names `atlas key`. This expected refusal opens no issue.
- The drift watch compares the first request of the client with the reviewed
  recording of the pinned release in `tests/conformance/opencode`, and its
  tool names with `tests/conformance/opencode/smoke-profile.json`. Only the
  text of the system message after its first paragraph is not compared: it
  holds the date and the folder of the run.
- A difference opens one issue that names the release and the expected and
  observed tool names. Each 401 reply to the client opens its own issue,
  under #212. An open issue with the same title is not opened again.
- A run fails (red) when the client does not install, does not start or does
  not finish the task. Drift and 401 replies are issues, and the run passes.
- Two jobs. The jobs that run the client have a token that can only read. The
  job that writes the issues runs no client, and takes the issues as data.
  It does not run for a pull request. On a pull request the issues are on
  the page of the run, in the files `client-smoke-pinned` and
  `client-smoke-newest`.
- The files of a run hold no key: the key of a run is random, and the
  recorded request has no headers.

To run it on a checkout, with Go and Node.js:
`python3 scripts/client_smoke.py run --release pinned --out <folder>`.

GitHub starts a scheduled run from the workflow file of the default branch
only, so the nightly run starts when `main` has the file. That copy is only
the starter: both jobs check out `dev` and run the script of `dev`.

### The live client check

`scripts/client_smoke.py live` runs the pinned OpenCode and the pinned Crush
with the real model. Each client reads two files and tells their values.

- The check makes an install of its own from the checkout: a new key
  (`atlas key --new`), the endpoint (`atlas serve`) and the configuration of
  each client (`atlas connect`). It removes the install at the end.
- Each client is pinned by the hash of its archive. A client runs in a
  container with no network. The container starts from a public Node.js
  image that is pinned by its digest, and not from an ATLAS image. A relay
  passes its requests to the endpoint.
  The relay keeps the bodies of the requests, and no header and no key.
- A client passes when one of its requests holds a result of its read tool
  with the color value, and its final answer holds both values. The color
  value is three random words, new in each run.
- A request without a key must get 401, with the message that names
  `atlas key`.
- The last step of the nightly run starts the check
  (`scripts/nightly_clients.py`) with the images of the night. The stack of
  the night has stopped then, and the night still holds the lock of the
  card. The check has a time limit of 25 minutes.
- The result is the status `server/clients` on the commit of the night:
  green when all of it passed, red when a part failed, and none when the
  check did not run. A night that was stopped during the check also gives no
  status. It changes neither the result of the night nor
  `server/nightly`. No required check waits for it.
- The report of the night has the result in its part `clients`. The recorded
  requests are in the folder `clients` beside that report.

To run it on a machine with Docker and a free card, with a settings file
that names the model: `python3 scripts/client_smoke.py live --settings <file>
--images '<registry>/{}:<tag>' --out <folder>`. The report of the first
runs is [client-live-run.md](../reports/4.0/client-live-run.md).

## The weekly cleanup

The workflow `weekly cleanup` runs `scripts/weekly_cleanup.py` each Monday at
03:17 UTC. It shows what the fixers would change on `dev`, as the text of
one issue. It changes nothing in the repository: it pushes nothing and opens
no pull request. A person applies a piece.

A piece is one fixer on one part of the repository, for example
`go/proxy/rangeint` or `python/W291`. Each piece is a patch that applies
alone to the commit that the text names.

- Two jobs. The first runs the fixers, the builds and the tests on a copy,
  with a token that can only read the contents. The second has `issues:
  write`, runs no fixer, no build and no test, and takes the text that the
  first made as data. It does not run for a pull request.
- One issue. The job finds it among the issues that its own account
  (`github-actions[bot]`) made, by a mark in the first line of the text, and
  replaces the text. It makes the issue when there is none and there is
  something to clean. It changes nothing else: not the state, the title or
  the labels, and it writes no comment.
- Closing the issue stops the weekly text: the job writes nothing to a
  closed issue, and says so on the page of its run. To start it again, open
  the issue. More than one open issue with the mark fails the job, and
  nothing is written.
- A week with nothing to clean: the text of the issue says so, with the
  date. With no issue, none is made.
- The issue is not for a claim. A maintainer applies a piece, one at a time,
  as a normal pull request through every check. To make one piece on a
  checkout: `python3 scripts/weekly_cleanup.py make --piece <piece> --out
  <folder>`, then `git apply <folder>/pieces/<piece, with - for each
  />.patch`. With `--piece` the tests of a Go module run with that piece
  alone.
- In the text, everything that comes from a file or from a tool stands in
  code marks or in a fenced block, so nothing in it is read as a mention or
  as a link to an issue. The job that writes checks that once more.
- The text of an issue has a size limit. Whole patches go in, as many as
  fit; each other piece is named, and its patch is in the files of the run
  (`weekly-cleanup`). Nothing is cut with no word. Of a test run that
  failed, the text holds the lines that name the failed tests; the whole
  output is in a file of the run (`tests-<module>.txt`).
- When the job fails, the run is red and the issue is not touched. The text
  carries its date, so a text older than 8 days shows that the job did not
  end or that the issue was closed.

The fixers, by name. A fixer runs only when it is on the list in the script:

| Part | Fixers | How a piece is checked before it is offered |
|---|---|---|
| Go: `proxy`, `tui` | `go fix` with `any`, `fmtappendf`, `forvar`, `inline`, `mapsloop`, `minmax`, `newexpr`, `plusbuild`, `rangeint`, `reflecttypefor`, `slicescontains`, `slicessort`, `stditerators`, `stringsbuilder`, `stringscut`, `stringscutprefix`, `stringsseq`, `testingcontext`, `waitgroup` | `gofmt` names no file that it did not name before; `go build` and `go vet` pass; the tests of the module pass with its pieces together, run with the flags of the Go test jobs. One failed test run leaves no piece out: the pieces are left out when the tests pass on the files as they are and fail twice with the pieces, with the same tests both times. A piece that fails one of them is left out and named, with what the tool said |
| Python | `ruff --fix` (safe fixes) for `W291`, `W292`, `W293`, `W391`, `F401` | In each file the syntax tree is the same as before, and so are the comments. A file where one of the two differs is left out and named |

- The checks of a Go piece are a test result. They are no proof that the
  code does what it did before. The pull request that applies a piece goes
  through every check.
- When the two test runs with the pieces do not agree (one passes, or other
  tests fail), nothing is judged: the job fails as "not judged" and names
  the tests. A test that fails only sometimes is a fault of the module's
  tests, also for its test job.
- When the tests fail with the pieces of a module together, the job does
  not look for the piece that is the cause: each look is one more test run.
  The text names the failed tests, and `--piece` runs the tests with one
  piece alone.
- Not run, with the reason: `omitzero` changes what is encoded; `hostport`
  changes the address that is dialed; `buildtag` checks and rewrites
  nothing.
- `go fix` comes with the Go version that the job pins, the version of the
  Go test jobs. The list of fixers is read again when that version changes.
  A fixer that a newer Go brings is named in the text and is not run until
  it is on the list. `ruff` comes from the hashed lock.
- A fix of `F401` (an import that is not used) changes the syntax tree, so
  those files are named and not patched. Taking an import away can change
  what a program does.
- A language can be held: its pieces are listed with their numbers and
  checks and are not offered as a patch, and the text gives the reason. The
  list `HELD` in the script says which.
- Left out for now, each a later step: `knip` for the VS Code extension (it
  is not in the extension's lock, and its fixes take exports and files
  away, which no cheap check holds), and the report of unused Go code
  (`deadcode`, one more tool to pin).

GitHub starts a scheduled run from the workflow file of the default branch
only, so the weekly run starts when `main` has the file. That copy is only
the starter: both jobs check out `dev` and run the script of `dev`. On a
pull request that changes the workflow file or the script, the first job
runs with the pull request's copy and shows the text on the page of its run.

### Weekly maintainer checklist

A maintainer completes this checklist each Monday after the cleanup run ends.
Record the results in a dated comment on [issue #315](https://github.com/inferstep/ATLAS/issues/315).
Use the [record template](#weekly-review-record) below.

#### Check the cleanup

1. Open the [weekly cleanup runs](https://github.com/inferstep/ATLAS/actions/workflows/weekly-cleanup.yml).
   Select the latest scheduled run from `main`.
   Record its link, date, source branch, and the `dev` commit named in its generated text.
2. Inspect both `weekly cleanup (make the text)` and `weekly cleanup (write the issue)`.
   Record each job's conclusion and the issue job's message.
   A successful generation alone does not prove that the issue was updated.
3. Open [cleanup issue #445](https://github.com/inferstep/ATLAS/issues/445).
   Compare its `Made on` date and commit with the generated text.
   Use that date for the eight-day freshness warning, rather than the issue's last activity date.
   Text older than eight days requires investigation of the run and the issue state.
4. Classify the result with this table.
   Keep held Go pieces held until a maintainer removes the hold through a reviewed change.

| Result | Evidence and action |
|---|---|
| Text generated and issue updated | Both jobs succeed. The issue job reports replacement of #445. Its date and commit match the generated text. |
| Nothing to clean | The generated text explicitly says that nothing needs cleaning. An open issue receives that dated text. Without an existing issue, none is created. |
| Issue closed | The issue job reports that it wrote nothing because the marked issue is closed. Reopen #445 when weekly updates should resume. |
| Failed or not judged | Read the failed step and its error. Record the cause only when the evidence establishes it. Do not treat unchanged issue text as a clean result. |
| Skipped, cancelled, missing, or still running | Record the incomplete check. A pull request deliberately skips the issue job, so it cannot prove that weekly publication works. |

No offered patch does not mean nothing needs cleaning: pieces can be held or left out.
A `not judged` result means the script could not assess the run.
Neither failure nor `not judged` counts as successful generation or publication.

Keep the two jobs separate.
The `text` job runs fixers with `contents: read` only.
The `issue` job has `issues: write` and consumes the generated text as data.
It runs no fixer, build, or test.
Do not grant write permission to the fixer job.

#### Correct the schedule's Go version

The scheduled workflow comes from `main`, although both jobs check out `dev`.
On 2026-11-08, `main` still selects Go `1.26.6` in `.github/workflows/weekly-cleanup.yml`.
The `dev` copy and the test workflows select `1.26.12`.
The terminal module, `clients/tui/go.mod`, requires `1.26.12`.
The [November 2 run](https://github.com/inferstep/ATLAS/actions/runs/41433225661)
failed at `go vet` for that module with this version mismatch.
The issue job did not run.

The nightly `client smoke` workflow, `.github/workflows/client-smoke.yml`, has the same risk and the same procedure.

The November 8 procedure gave this instruction before the Go update on `dev`.

> In `.github/workflows/weekly-cleanup.yml`, change `go-version: '1.26.6'` to `go-version: '1.26.10'`.

1. Prepare a separate, reviewed change based on `main`.
   In `.github/workflows/weekly-cleanup.yml` or `.github/workflows/client-smoke.yml`, set `go-version` to the version that `dev` selects.
   Keep this correction limited to that workflow line.
   Do not promote the complete `dev` branch for this maintenance task.
2. Compare the selected version with `.github/workflows/test.yml` and the module requirements on `dev`.
   Check both `services/proxy/go.mod` and `clients/tui/go.mod`.
   Repeat this comparison after each Go upgrade, including the workflow copy on `main`.
3. Use a temporary `dev` checkout for the Go-version check.
   Replace its copy of the workflow with the corrected `main` file.
   Run these checks from that checkout:

   ```bash
   python -m pytest tests/infrastructure/nightly/test_weekly_workflows.py -k go_of_a_scheduled_workflow
   actionlint -shellcheck= -pyflakes= .github/workflows/<corrected workflow file>
   zizmor .github/workflows/<corrected workflow file>
   ```

   The focused test compares the Go versions without requiring matching action pins.
4. Obtain the release owner's approval for [the release step](RELEASE.md#the-release-step) into `main`.
   This workflow correction does not require a runtime release.
   A push to `main` starts `build-images.yml` and waits for `production` approval before moving `:latest`.
   The release owner decides whether to approve that waiting deployment.
5. Merge `main` back into `dev` with step 3 of the [Hotfixes procedure](RELEASE.md#hotfixes).
   This keeps the next promotion a fast-forward.
6. After publication, start `weekly cleanup` manually with `main` selected.
   Confirm that setup selects the same Go version as `dev` and both jobs succeed.
   Confirm that #445 receives the new date and commit.
7. Check the next Monday scheduled run in the same way.
   Record both run links in #315.

#### Review the branch rules

Review `dev` and `main` separately for the preceding complete week.
Use Monday 00:00 to Monday 00:00 in Coordinated Universal Time (UTC).
Include the start and exclude the end.
Record both timestamps before the review.
Review any missed weeks separately, without gaps.

1. Open **Settings → Rules → Insights** with repository administration read access.
   Select one branch and a time range that includes the full review period.
   List every ruleset and rule that applied during the period.
   Include all actors, all rulesets, and all results, including failed and bypassed events.
2. Inspect every event in the period, across every page.
   Expand each event's rulesets to inspect every individual rule result.
   Record every failed or bypassed rule, even when the overall event passed.
   Record whether each rule was active or in evaluation mode.
   An evaluation-mode failure alone does not establish an enforced-rule bypass.
3. Separate rejected updates from accepted updates that bypassed a rule.
   Compare release exceptions with the pull request and the release owner's approval.
   Use [the release-step procedure](RELEASE.md#the-release-step) to check which rules the step can temporarily open.
   Inspect the ruleset history for changes during the period, including rules temporarily removed for release steps.
   Do not assume that a release owner's action is an approved exception.
4. Repeat the review for the other branch.
   Record the coverage and results with the template below.
   Record an empty bypass list only after both branches and every rule have been reviewed for the full period.
   Record missing access, expired evidence, or incomplete pages as unavailable evidence.

[GitHub's Rule Insights guide](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository#viewing-insights-for-rulesets)
describes the event details.
For command-line evidence, use the GitHub command-line tool (`gh`) and the JavaScript Object Notation (JSON) processor `jq`.
Replace the example timestamps with the review period.
Run these commands in an empty evidence folder:

```bash
set -euo pipefail
review_start='2026-10-26T00:00:00Z'
review_end='2026-11-02T00:00:00Z'
for branch in dev main; do
  gh api --method GET --paginate \
    repos/inferstep/ATLAS/rulesets/rule-suites \
    -f ref="refs/heads/$branch" -f time_period=month \
    -f rule_suite_result=all -f evaluate_status=all -F per_page=100 -F page=1 \
    > "$branch-pages.json"
  jq -s --arg start "$review_start" --arg end "$review_end" \
    '[.[][] | select(.pushed_at >= $start and .pushed_at < $end)]' \
    "$branch-pages.json" > "$branch-suites.json"
  jq -r '.[].id' "$branch-suites.json" | while read -r suite; do
    gh api "repos/inferstep/ATLAS/rulesets/rule-suites/$suite" \
      > "$branch-$suite.json"
  done
done
```

The [rule-suite interface](https://docs.github.com/en/rest/repos/rule-suites)
returns event summaries and individual rule evaluations.
The month query includes the preceding complete week; the local filter selects the recorded period.
Check that the requested period remains within the available history.
The [pagination option](https://cli.github.com/manual/gh_api) retrieves all pages; `jq -s` collects them into one array.
The explicit `page=1` prevents the first page from appearing twice.
Read each suite's event-level `result` before classifying its rule results.
`fail` means the update was rejected; `bypass` means the update was accepted through a bypass.
`pass` means the update passed the enforced rules.
An accepted bypass can contain individual rule evaluations with `result: fail`.
Inspect every saved suite's `rule_evaluations`, including its rule source, type, enforcement, result, and details.
A failed request or missing detail means incomplete evidence, even if a partial file exists.
The commands collect evidence only; the maintainer still reviews each result and the ruleset history.

#### Weekly review record

Copy this template into a dated comment on #315.
Replace each placeholder with evidence or an explicit coverage gap.
Use one event row per rule that failed or required a bypass.
For an event link, use the Rule Insights detail or its rule-suite interface address.

```markdown
Weekly review: <date>
Reviewer: <name>
Period: <start UTC, inclusive> to <end UTC, exclusive>
Cleanup: <run link; source branch; generated date and commit; both job conclusions>
Issue #445: <open/closed; Made on date and commit; update/no changes/closed/failed/not judged/incomplete>
Go correction: <review and merge-back links; deployment decision; manual run result; next scheduled run result; or pending>

| Branch | Rulesets and rules reviewed | Pages and event details complete? | Ruleset history checked? | Coverage gaps |
|---|---|---|---|---|
| dev | <list> | <yes/no, evidence> | <evidence> | <none or details> |
| main | <list> | <yes/no, evidence> | <evidence> | <none or details> |

| Classification | Branch | Rule and enforcement | Event time and link | Actor | Commit | Explanation | Release approval |
|---|---|---|---|---|---|---|---|
| <failed attempt / release exception / unexplained bypass / other explained bypass / evaluation-only failure> | <branch> | <rule> | <time; link> | <account> | <commit> | <accepted or rejected; reason> | <link or not applicable> |

Empty results: <branch and rule scope; complete period checked; or not established>
Unavailable evidence: <access failure, missing pages, missing details, or expired history; or none>
Follow-up: <owner, action, and issue link for each unexplained bypass or coverage gap>
```

Keep #315 open until the corrected `main` workflow completes both jobs and updates #445.
Also require the next scheduled run to succeed and one complete weekly rule review to be recorded.
Documentation checks alone do not satisfy these operational checks.
