# Check counts and baselines of October 2026

This page is a record of October 2026. It keeps the baselines and the counts of the checks as they were then.
Do not use it for the rules of today: the [gates page](../project/gates.md) has the present rules and the present
list of required checks.

The text comes from the gates page. Some names in it, for example `geometric-lens`, are of parts that ATLAS no longer has.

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

## What the checks found so far

For each check: how often its runs ended red in one week, and how many of
those reds were right. A check becomes required, or is switched off, on
these numbers.

The week of counts ran from 2026-10-07 21:26Z to 2026-10-14 21:26Z. Every
red of every run in it was judged by hand (#503). This page gets no new counts.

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
  [Docker Hub and the checks](../project/gates.md#docker-hub-and-the-checks)).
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
