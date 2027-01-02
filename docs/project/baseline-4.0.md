# The baseline before the 4.0 refactor

This page records the test counts, the CI job times and the checks of one commit of `dev`.
The 4.0 refactor (#1087) moves and deletes code and renames jobs.
Compare a later commit with this page to show that no test and no check is lost.

Coverage and lint numbers are not here. The table "Baselines on dev" in the [record of October 2026](../reports/2026-10-check-counts-and-baselines.md#baselines-on-dev) has them.

## The commit

| | |
|---|---|
| Commit | `3ef9c02a` on `dev` (the merge of #1079) |
| Date | 2026-11-30 |
| Run of the workflow `tests` | 46507965170 |
| Run of the workflow `replay` | 46507964923 |
| Event of the runs | `merge_group` (the merge queue of `dev`) |

The commit is before the merge of #1052, which moves the code of the proxy.
The result files of run 46507965170 expire on 2026-12-14.

## Test counts

Each row of this table is one result file of run 46507965170. No test failed and no test had an error.
A Go count includes subtests: each `t.Run` is one test.

| Suite | Job | Result file | Tests | Skipped |
|---|---|---|---|---|
| Go, proxy | `go test (proxy)` | `coverage-go-proxy/go-proxy.junit.xml` | 4576 | 11 |
| Go, TUI | `go test (tui)` | `coverage-go-tui/go-tui.junit.xml` | 270 | 0 |
| `tests/v3-service` | `pytest (tests/v3-service)` | `coverage-python-0/python.junit.xml` | 1471 | 0 |
| `tests/atlas` | `pytest (tests/atlas)` | `coverage-python-1/python.junit.xml` | 817 | 0 |
| `tests/infrastructure` | `pytest (tests/infrastructure)` | `coverage-python-2/python.junit.xml` | 2969 | 0 |
| `tests/contracts` | `pytest (tests/contracts)` | `coverage-python-3/python.junit.xml` | 227 | 0 |
| `tests/concurrency` | `pytest (tests/concurrency)` | `coverage-python-4/python.junit.xml` | 4 | 0 |
| `tests/perf` | `pytest (tests/perf)` | `coverage-python-5/python.junit.xml` | 7 | 0 |
| `services/geometric-lens/tests` | `pytest (geometric-lens/tests)` | `coverage-python-6/python.junit.xml` | 180 | 1 |
| Total | | | 10521 | 12 |

The folders `coverage-python-0` to `coverage-python-6` are in the order of the matrix in `.github/workflows/test.yml`.

```bash
gh run download 46507965170 -R inferstep/ATLAS -D results
for file in results/*/*.junit.xml; do
  for key in tests failures errors skipped; do
    grep -o '<testsuite\b[^>]*>' "$file" | grep -o "\b$key=\"[0-9]*\"" \
      | awk -F'"' -v name="$file $key" '{sum += $2} END {print name, sum + 0}'
  done
done
```

A result file can have more than one `<testsuite>` line: the proxy file has 12 and the TUI file has 6.
The loop adds the numbers of all the lines of one file.

### Tests that need a running service

The jobs above leave these tests out. `scripts/tests_counted.py` lists the groups and the count that each group must have.
A run fails when a test of the group is absent, fails or is skipped.

| Group | Runs in | Tests | Seen in |
|---|---|---|---|
| `sandbox` | the job `sandbox tests (containerized)` | 80 | the log of run 46507965170: `80 passed` |
| `docker` | the job `sandbox tests (containerized)` | 1 | the log of run 46507965170: `1 passed` |
| `proxy` | the job `proxy and TUI tests (no model)` | 13 | the log of run 46507965170: `13 passed` |
| `model` | the nightly run, on the development server | 30 | the expected count in the script only; no nightly log was read |

```bash
grep -n 'Group(' scripts/tests_counted.py
gh run view 46507965170 -R inferstep/ATLAS --log | grep -E '[0-9]+ passed in'
```

### Tests with no result file

These jobs upload no result file with a count for the baseline commit.

| Tests | Workflow | Count | Source |
|---|---|---|---|
| Replay, `tests/replay` | `replay.yml`, job `replay (proxy)` | 75 | collected by pytest on `3ef9c02a`; the log of run 46507964923 shows only that the job passed |
| VS Code extension | `vscode-extension.yml`, job `lint + test + build` | 274 in 17 files | the log of run 41778714651, the last successful run for a push to `dev` at the time of the baseline (commit `02264a99`, 2026-11-04) |
| JetBrains plugin | `jetbrains-plugin.yml`, job `ktlint + test + build` | 112 test functions | counted in the source on `3ef9c02a`: 85 `@Test` and 27 `@ParameterizedTest` |

The log of the JetBrains plugin job does not print a test count.
At the time of the baseline, the last successful run for a push to `dev` was 41642211304 (commit `6b57c494`, 2026-11-03).
A `@ParameterizedTest` function runs one time for each set of values, so the plugin runs more than 112 tests.

```bash
pip install --require-hashes -r .github/requirements/ci.txt
python -m pytest tests/replay --collect-only -q | tail -1
# Job 126405024121 is `lint + test + build` of run 41778714651
gh api repos/inferstep/ATLAS/actions/jobs/126405024121/logs | grep -E 'Test Files|Tests '
grep -rhoE '@(Test|ParameterizedTest)\b' clients/extensions/jetbrains/src/test | sort | uniq -c
```

## CI times

One row for each job of the 13 `merge_group` runs of the baseline commit.
A time is the seconds from the start to the end of the job. The time in which a job waits for a runner is not in it.
A job that did not run has the word "skipped", and it has no median.
The median is for the last 10 successful `merge_group` runs of the workflow on `dev`, up to and with the baseline run.
The other nine runs are from 2026-11-10: the merge queue had no run between that day and the baseline.

The full `tests` run 46507965170 took 330 seconds, from 20:36:40 to 20:42:10 UTC.
The 13 runs together took 399 seconds, from 20:36:39 to 20:43:18 UTC.
The job `checks ran` waits for the other checks. It took 394 seconds.

| Job | Run | Seconds on the baseline | Median seconds of 10 runs |
|---|---|---|---|
| `checks ran` | 46507964673 | 394 | 480 |
| `codeql (go)` | 46507965562 | 132 | 135.5 |
| `codeql (java-kotlin)` | 46507965562 | 239 | 249.5 |
| `codeql (javascript-typescript)` | 46507965562 | 74 | 66 |
| `codeql (python)` | 46507965562 | 124 | 118 |
| `dependency review` | 46507965254 | 11 | 10 |
| `golangci-lint (proxy)` | 46507964740 | 74 | 93 |
| `golangci-lint (tui)` | 46507964740 | 96 | 89.5 |
| `govulncheck (proxy)` | 46507964751 | 29 | 31.5 |
| `govulncheck (tui)` | 46507964751 | 35 | 35 |
| `hadolint (dockerfiles)` | 46507964894 | 17 | 9.5 |
| `bootstrap on debian-12` | 46507964698 | 55 | 52.5 |
| `bootstrap on rockylinux-9` | 46507964698 | 68 | 68 |
| `bootstrap on ubuntu-22.04` | 46507964698 | 69 | 62.5 |
| `bootstrap on ubuntu-24.04` | 46507964698 | 57 | 70 |
| `bootstrap via sudo for a regular user` | 46507964698 | 55 | 81.5 |
| `integrity check` | 46507964801 | 18 | 9 |
| `pr title` | 46507964754 | 3 | 3 |
| `replay (proxy)` | 46507964923 | 106 | 108.5 |
| `smoke result` | 46507964878 | 6 | 3 |
| `code health (size)` | 46507965170 | 28 | 22 |
| `coverage upload` | 46507965170 | skipped | not run |
| `docker compose config` | 46507965170 | 17 | 7 |
| `e2e acceptance (proxy + sandbox + fake llama)` | 46507965170 | 85 | 86.5 |
| `go test (proxy)` | 46507965170 | 317 | 313.5 |
| `go test (tui)` | 46507965170 | 83 | 81 |
| `llama.cpp patches apply to pinned SHA` | 46507965170 | 7 | 8 |
| `perf budget gate` | 46507965170 | 28 | 25 |
| `proxy and TUI tests (no model)` | 46507965170 | 113 | 112.5 |
| `pytest (geometric-lens/tests)` | 46507965170 | 94 | 91 |
| `pytest (tests/atlas)` | 46507965170 | 90 | 84 |
| `pytest (tests/concurrency)` | 46507965170 | 34 | 30 |
| `pytest (tests/contracts)` | 46507965170 | 38 | 35.5 |
| `pytest (tests/infrastructure)` | 46507965170 | 235 | 277 |
| `pytest (tests/perf)` | 46507965170 | 25 | 26 |
| `pytest (tests/v3-service)` | 46507965170 | 152 | 152 |
| `ruff (python lint)` | 46507965170 | 18 | 19.5 |
| `sandbox tests (containerized)` | 46507965170 | 182 | 184 |
| `shellcheck` | 46507965170 | 29 | 14.5 |
| `test results upload` | 46507965170 | skipped | not run |
| `yamllint (workflows)` | 46507965170 | 23 | 19.5 |
| `actionlint (workflows)` | 46507965287 | 14 | 6.5 |
| `zizmor (workflows)` | 46507965287 | 8 | 10 |

```bash
# The 13 runs of the baseline commit
gh api "repos/inferstep/ATLAS/actions/runs?head_sha=$(git rev-parse 3ef9c02a)&event=merge_group" \
  --jq '.workflow_runs[]|[.id,.name,.path]|@tsv'
# The job times of one run
gh api repos/inferstep/ATLAS/actions/runs/<id>/jobs \
  --jq '.jobs[]|[.name,.conclusion,((.completed_at|fromdate)-(.started_at|fromdate))]|@tsv'
# The median of each job of one workflow: the 10 runs, the time of each successful job,
# then for each job the mean of time 5 and time 6 in the sorted times
runs=$(gh api "repos/inferstep/ATLAS/actions/workflows/<file>/runs?event=merge_group&status=success&per_page=40&created=<=2026-11-30T20:36:40Z" \
  --jq '[.workflow_runs[]|select(.head_branch|startswith("gh-readonly-queue/dev/"))][:10][]|.id')
for run in $runs; do
  gh api "repos/inferstep/ATLAS/actions/runs/$run/jobs?per_page=100" \
    --jq '.jobs[]|select(.conclusion=="success")|[.name,((.completed_at|fromdate)-(.started_at|fromdate))]|@tsv'
done | sort -t "$(printf '\t')" -k1,1 -k2,2n \
  | awk -F'\t' '{count[$1]++; time[$1, count[$1]] = $2} END {for (job in count) print job "\t" (time[job, 5] + time[job, 6]) / 2}'
# The time of all 13 runs: the first start and the last end
gh api "repos/inferstep/ATLAS/actions/runs?head_sha=$(git rev-parse 3ef9c02a)&event=merge_group" \
  --jq '.workflow_runs|(map(.updated_at|fromdate)|max)-(map(.run_started_at|fromdate)|min)'
# The time of the full run
gh api repos/inferstep/ATLAS/actions/runs/46507965170 --jq '(.updated_at|fromdate)-(.run_started_at|fromdate)'
```

## Checks

One row for each job of the same 13 runs: 43 job instances, each with its own name.
The branch rule of `dev` requires 35 of them. The other 8 are not required.
`pr title` and `dependency review` also report in the merge queue, so they are in the runs.

| Check | Workflow file | Required on `dev` |
|---|---|---|
| `checks ran` | `.github/workflows/checks-ran.yml` | no |
| `codeql (go)` | `.github/workflows/codeql.yml` | yes |
| `codeql (java-kotlin)` | `.github/workflows/codeql.yml` | yes |
| `codeql (javascript-typescript)` | `.github/workflows/codeql.yml` | yes |
| `codeql (python)` | `.github/workflows/codeql.yml` | yes |
| `dependency review` | `.github/workflows/dependency-review.yml` | yes |
| `golangci-lint (proxy)` | `.github/workflows/golangci-lint.yml` | yes |
| `golangci-lint (tui)` | `.github/workflows/golangci-lint.yml` | yes |
| `govulncheck (proxy)` | `.github/workflows/govulncheck.yml` | no |
| `govulncheck (tui)` | `.github/workflows/govulncheck.yml` | no |
| `hadolint (dockerfiles)` | `.github/workflows/hadolint.yml` | yes |
| `bootstrap on debian-12` | `.github/workflows/install-test.yml` | yes |
| `bootstrap on rockylinux-9` | `.github/workflows/install-test.yml` | yes |
| `bootstrap on ubuntu-22.04` | `.github/workflows/install-test.yml` | yes |
| `bootstrap on ubuntu-24.04` | `.github/workflows/install-test.yml` | yes |
| `bootstrap via sudo for a regular user` | `.github/workflows/install-test.yml` | yes |
| `integrity check` | `.github/workflows/integrity.yml` | no |
| `pr title` | `.github/workflows/pr-title.yml` | yes |
| `replay (proxy)` | `.github/workflows/replay.yml` | no |
| `smoke result` | `.github/workflows/smoke-result.yml` | no |
| `code health (size)` | `.github/workflows/test.yml` | yes |
| `coverage upload` | `.github/workflows/test.yml` | no |
| `docker compose config` | `.github/workflows/test.yml` | yes |
| `e2e acceptance (proxy + sandbox + fake llama)` | `.github/workflows/test.yml` | yes |
| `go test (proxy)` | `.github/workflows/test.yml` | yes |
| `go test (tui)` | `.github/workflows/test.yml` | yes |
| `llama.cpp patches apply to pinned SHA` | `.github/workflows/test.yml` | yes |
| `perf budget gate` | `.github/workflows/test.yml` | yes |
| `proxy and TUI tests (no model)` | `.github/workflows/test.yml` | yes |
| `pytest (geometric-lens/tests)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/atlas)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/concurrency)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/contracts)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/infrastructure)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/perf)` | `.github/workflows/test.yml` | yes |
| `pytest (tests/v3-service)` | `.github/workflows/test.yml` | yes |
| `ruff (python lint)` | `.github/workflows/test.yml` | yes |
| `sandbox tests (containerized)` | `.github/workflows/test.yml` | yes |
| `shellcheck` | `.github/workflows/test.yml` | yes |
| `test results upload` | `.github/workflows/test.yml` | no |
| `yamllint (workflows)` | `.github/workflows/test.yml` | yes |
| `actionlint (workflows)` | `.github/workflows/workflow-lint.yml` | yes |
| `zizmor (workflows)` | `.github/workflows/workflow-lint.yml` | yes |

```bash
# The required names
gh api repos/inferstep/ATLAS/rules/branches/dev \
  --jq '.[]|select(.type=="required_status_checks")|.parameters.required_status_checks[].context' | sort
# The jobs and their workflow files: the first two commands of the section "CI times"
```
