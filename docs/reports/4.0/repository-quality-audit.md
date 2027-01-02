# Repository quality before the cleanup

This page records the quality of the repository before the cleanup of release 4.0. It has three results:
the [before measures](#before-measures), the [update after Gate G3](#update-after-gate-g3) and the [cleanup list](#cleanup-list).

| | |
|---|---|
| Date | 2026-12-30 |
| Audit commit | `965eb16dbc6c5d376699e2ca3725e84e31b5c306` on `dev` |
| Update commit | `984b269f980adc9731d1d540743c5183567f845e` on `dev`, 2027-01-02 |
| Workstream | [#1772](https://github.com/inferstep/ATLAS/issues/1772) |

- The values in "Before measures" are from the audit commit. This page itself is newer, so no count there contains it.
- The values in "Update after Gate G3" and the cleanup list are from the update commit.
- The audit and its update are read-only. They change no code, no test, no script and no setting.
- The cleanup waited for Gate G3 ([#1199](https://github.com/inferstep/ATLAS/issues/1199)). That gate passed on 2027-01-02 ([gate-g3.md](gate-g3.md)).
- This page cites the 4.0 plan by part and section only. The plan files are not in the repository.

## Terms

| Term | Meaning |
|---|---|
| GF-731 | The board item that keeps the open question on the turn verifier of [ADR 0018](../../adr/0018-the-turn-verifier.md). |
| GF-1333 | The board item that updated this page after Gate G3. |
| GF-1334 | The board item that cleans the product code and its tests: `services/`, `atlas/` and `clients/`. |
| GF-1335 | The board item that cleans the research and CI scripts, their tests, the documents, the repository organization, the developer experience and the public presentation. |
| GF-1336 | The board item that repeats the measures after the cleanup and compares them. |
| GF-1614 | The board item that removed the mechanisms that did not show a gain. It is finished. It is not GitHub number 1614. |
| CI | Continuous integration: the checks that GitHub runs for a change. |
| V3 | The service `services/v3-service`, which makes a step-by-step plan and checks code with a parser. |
| TUI | The terminal interface in `clients/tui`. |
| SHA-256 | A fingerprint of the exact bytes of a file. |
| Cognitive complexity | A score for how hard a function is to follow. The limit of the repository is 15. |
| Cyclomatic complexity | A count of the paths through a function. The limit of the repository is 15. |
| Code smell | The name that SonarQube Cloud gives to a maintainability finding. |

## Assumptions

1. The place of this page is `docs/reports/4.0/`, beside the other reports of release 4.0. Isaac confirmed the page and its place on 2027-01-01.
2. Nobody confirmed this fact. The division between GF-1334 and GF-1335 is the division in the table above.

## Existing work

This audit uses the results below and does not repeat them. When an issue owns a finding, the cleanup entry links the issue.

| Work | Date or commit | What this page takes from it |
|---|---|---|
| [Check counts and baselines, "Baselines on `dev`"](../2026-10-check-counts-and-baselines.md#baselines-on-dev) | 2026-10-06, `a413df4` | The names of the measures. The old values stay there |
| [baseline-4.0.md](../../project/baseline-4.0.md) | 2026-11-30, `3ef9c02a` | The method for test counts and job times |
| [CODE_STYLE.md](../../project/CODE_STYLE.md) | the audit commit | The limits for size, complexity and structure |
| [pipeline-inventory.md](pipeline-inventory.md) | 2026-12-20, `819ef893` | The state of each mechanism, on or off |
| [registered-artifacts.md](registered-artifacts.md) | the audit commit | The files that a registration keeps |
| [scratch-sandbox-review.md](scratch-sandbox-review.md) and [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) | 2026-12-12 | The decision to delete `services/sandbox` and its steps |
| [code-health-baseline.json](../../../.github/code-health-baseline.json) | the audit commit | The functions over a limit |
| [SonarQube Cloud](https://sonarcloud.io/project/overview?id=inferstep_ATLAS) | 2026-12-30, the audit commit | Code smells, duplication and size |
| [CodeQL alerts](https://github.com/inferstep/ATLAS/security/code-scanning) | 2026-12-30 | The number of open alerts for each rule |
| [#262](https://github.com/inferstep/ATLAS/issues/262) | opened 2026-09-29 | The list of the code health work |
| [#267](https://github.com/inferstep/ATLAS/issues/267) | opened 2026-09-29 | The code standards for the Python services and the command line |
| [#445](https://github.com/inferstep/ATLAS/issues/445) | text of 2026-10-19 | The weekly list of automatic repairs |
| [#976](https://github.com/inferstep/ATLAS/issues/976), [#977](https://github.com/inferstep/ATLAS/issues/977) | opened 2026-11-04, counts of 2026-12-07 | They own each function over complexity 15 |
| [#978](https://github.com/inferstep/ATLAS/issues/978) | opened 2026-11-04 | It owns each code smell |
| [#979](https://github.com/inferstep/ATLAS/issues/979) | opened 2026-11-04 | It owns each CodeQL alert |
| [#981](https://github.com/inferstep/ATLAS/issues/981) | opened 2026-11-04 | It owns the missing limits for shell, Kotlin, TypeScript and JavaScript |
| [#1201](https://github.com/inferstep/ATLAS/issues/1201), [#1202](https://github.com/inferstep/ATLAS/issues/1202), [#1203](https://github.com/inferstep/ATLAS/issues/1203), [#1204](https://github.com/inferstep/ATLAS/issues/1204), [#1208](https://github.com/inferstep/ATLAS/issues/1208) | opened 2026-12-01 | The quality standard of the release: code, tests, operation, documents and proof |

## Update after Gate G3

Gate G3 passes on `dev` at `7b14148c` ([gate-g3.md](gate-g3.md)). The update commit is one commit later and adds the report of that gate.
Between the audit commit and the update commit, GF-1614 removed the mechanisms without a gain. The cleanup had not started, so no difference below is a gain of the cleanup.

The names S1 to E2 are the commands in [Before measures](#before-measures). Run them on a clean checkout of the update commit.

| Measure | Command | Audit value | Update value |
|---|---|---|---|
| Files in the size and complexity report | `python3 scripts/ci/code_health.py --report` | 368 | 335 |
| Functions in that report | the same | 4,265 | 4,019 |
| Lines in that report | the same | 95,641 | 87,919 |
| Functions over cyclomatic complexity 15 | the same | 3 | 2 |
| SonarQube Cloud, lines of code | S1 with the time below | 75,037 | 69,723 |
| SonarQube Cloud, code smells | S1 | 347 | 297 |
| SonarQube Cloud, cognitive complexity | S1 | 15,990 | 14,624 |
| SonarQube Cloud, estimated repair time | S1 | 2,516 minutes | 2,158 minutes |
| Open code scanning alerts | C1, on 2027-01-02 | 16: CodeQL 11, SonarQube Cloud 5 | 12: CodeQL 7 (`py/unused-import` 6, `py/import-and-import-from` 1), SonarQube Cloud 5 |
| Python lint, the three rules that the repository leaves out | `ruff check --select F401,F841,F541 --statistics .` | 10 | 7, all `F401` |
| Go packages, all | `go list ./... \| wc -l` in `services/proxy` | 32 | 27 |
| Go packages in the endpoint program | `go list -deps ./cmd/atlas-endpoint \| grep -c '^github.com/itigges22'` in `services/proxy` | 21 | 12 |
| Go packages that the endpoint does not reach | A1 | 11 | 15 |
| Go functions that no program reaches | `deadcode ./... \| wc -l` in `services/proxy` | 145 | 224 |
| Research scripts | R1 | 44 files, 18,660 lines | 47 files, 20,119 lines |
| Evaluation scripts | R1 | 26 files, 7,281 lines | 30 files, 8,421 lines |
| Scripts that no test names | R2 | 29 of 70 | 29 of 77 |
| Scripts that no test and no product file names | R2 with `-- tests services clients atlas` | 24 of 70 | 26 of 77 |
| Scripts whose bytes match a published SHA-256 | R3 | 29 of 70 | 24 of 77 |
| Scripts that no page in `docs/reports` names | R4 | 5 of 70 | 3 of 77 |
| Tests and skipped tests, `go test (proxy)` | T1 | 1,905 and 22 | 778 and 7 |
| Tests, `pytest (tests/v3-service)` | T1 | 1,031 | 513 |
| Tests, `pytest (tests/atlas)` | T1 | 959 | 935 |
| Tests, `pytest (tests/contracts)` | T1 | 199 | 198 |
| Tests and skipped tests, total | T1 | 7,185 and 22 | 5,515 and 7 |
| Coverage, Go, proxy | T2 in `services/proxy` | 83.8 % | 78.5 % |
| Coverage, Python, six suites together | T3 | 83.2 % (15,129 of 18,191) | 81.7 % (13,245 of 16,204) |
| Coverage, `services/v3-service` | T3 | 89.6 % | 86.5 % |
| Coverage, `atlas/commands` | T3 | 87.5 % | 87.4 % |
| Job times of the suites, in the order of the table in [Tests](#tests) (seconds) | E2 | 133, 69, 66, 251, 102, 213, 30, 26, 28 | 90, 93, 61, 100, 87, 204, 34, 20, 25 |
| Time of the workflow `tests` | E1 | 405 seconds | 288 seconds |
| Longest jobs of that run (seconds) | E2 | `pytest (tests/v3-service)` 251; `e2e acceptance (proxy + sandbox + fake llama)` 215; `pytest (tests/infrastructure)` 213; `sandbox tests (containerized)` 142; `Interfaces absent` 139 | `e2e acceptance (proxy + sandbox + fake llama)` 226; `pytest (tests/infrastructure)` 204; `sandbox tests (containerized)` 174; `Interfaces absent` 108; `pytest (tests/v3-service)` 100 |
| Longest job of `golangci-lint` | E2 with [run 53260982108](https://github.com/inferstep/ATLAS/actions/runs/53260982108) | 95 seconds | 86 seconds |
| Longest job of `codeql` | E2 with [run 53260982235](https://github.com/inferstep/ATLAS/actions/runs/53260982235) | 116 seconds | 96 seconds |
| Longest job of `install matrix` | E2 with [run 53260982164](https://github.com/inferstep/ATLAS/actions/runs/53260982164) | 69 seconds | 76 seconds |
| Markdown pages | D1 | 240 pages, 79,433 lines | 289 pages, 86,620 lines |
| Pages in `docs/` | D1 with `'docs/*.md'` | 219 pages, 72,229 lines | 239 pages, 78,849 lines |
| Report pages of release 4.0 | D1 with `'docs/reports/4.0/*.md'` | 146 pages, 51,524 lines | 163 pages, 58,319 lines |
| Largest pages (bytes) | D2 | `CHANGELOG.md` 248,025; `docs/reports/p0-5-first-round.md` 117,025; `docs/project/gates.md` 115,223; `docs/reports/confirmation-split.md` 88,037; `docs/reports/4.0/chance-rate-and-session-reach.md` 84,519 | `CHANGELOG.md` 251,353; `docs/reports/p0-5-first-round.md` 117,173; `docs/project/gates.md` 116,214; `docs/reports/4.0/public-benchmark-suite.md` 91,291; `docs/reports/4.0/pipeline-inventory.md` 89,180 |
| Folder `atlas`: files, lines, bytes | O1 | 35; 10,033; 425,569 | 35; 9,982; 422,978 |
| Folder `deploy` | O1 | 8; 637; 27,310 | 8; 634; 27,155 |
| Folder `docs` | O1 | 391; 120,955; 13,076,588 | 418; 149,254; 14,219,757 |
| Folder `scripts` | O1 | 152; 52,831; 2,209,170 | 195; 63,092; 2,644,478 |
| Folder `services` | O1 | 294; 68,761; 2,820,566 | 193; 42,626; 1,702,256 |
| Folder `tests` | O1 | 322; 64,985; 3,204,768 | 299; 59,725; 2,978,804 |
| Folder `.github` | O1 | 61; 8,460; 409,172 | 61; 8,459; 409,115 |
| Files in the root | O1 | 15; 5,472; 333,271 | 15; 5,497; 335,163 |
| All tracked files | O1 | 1,437; 359,367; 23,566,025 | 1,383; 366,502; 23,799,317 |
| Largest files (bytes) | O2 | `docs/assets/herodemo.gif` 5,678,754; `CHANGELOG.md` 248,025; `clients/extensions/vscode/package-lock.json` 241,743; `docs/reports/4.0/data/managed-stream-zed.png` 137,261 | `docs/assets/herodemo.gif` 5,678,754; `CHANGELOG.md` 251,353; `scripts/eval/aider-polyglot/package-lock.json` 249,513; `clients/extensions/vscode/package-lock.json` 241,743 |

- The SonarQube Cloud analysis of 2027-01-02 06:41:46 UTC has the revision of the update commit. For S1, set `from` and `to` to `2027-01-02T06:41:46%2B0000`.
- The tests, the coverage and the job times are from [run 53260982103](https://github.com/inferstep/ATLAS/actions/runs/53260982103) of the workflow `tests`.
  The run is in the merge queue, on the update commit, and it passed. For T1, E1 and E2, use its number.
- The 224 functions that no program reaches are in `shellcmd` (121), `wire` (31), `taskcontract` (27), `turnpolicy` (19), `verifier` (11), `logsafe` (6),
  `gates/gatestest` (3), `toolmap` (3), `session` (2) and `transcript` (1). The number rose because GF-1614 deleted the code that called them.
- The coverage of the proxy and of V3 fell because well-tested code left. That is a likely cause, not a measured one.
- One result of [Public presentation](#public-presentation) changed. `README.md` (line 80) now names the "V3 service" and says that no chat request of release 4.0 uses it.
  That is correct (entry Q-12).
- These measures were made again and did not change: functions over 100 lines, files over 1,500 lines, functions over cognitive complexity 15, the other SonarQube Cloud numbers,
  the lint results of the repository rules, the import boundary, the functions that no program and no test reaches (67), the tests and the coverage of the TUI and the harness,
  the tests of `tests/infrastructure`, `tests/concurrency` and `tests/perf`, the coverage of the other Python folders, the broken links and the folder `clients`.
  `Interfaces absent` passed in the CI run; it was not run by hand for the update.

## Before measures

GF-1336 compares with the update value when the [update table](#update-after-gate-g3) has one, and with the audit value below for each other measure.

Run each command from the root of a clean checkout of the audit commit, unless the row says a folder. The letters show what a command needs:

- **I**: an install. The tool and its version are in the row.
- **S**: a sign-in to GitHub with `gh`.
- No letter: only git, Python 3.12, a POSIX shell and the internet for a web address.

Go commands use Go 1.26.12: set `GOTOOLCHAIN=go1.26.12`.

### Code quality

| Name | Value | Scope | Command or address |
|---|---|---|---|
| Size and complexity report | 368 files, 4,265 functions, 95,641 lines | Files that the check reads | `python3 scripts/ci/code_health.py --report` (I for the Go part: the check names its two tools) |
| Functions over 100 lines | 2 | the same | the same |
| Files over 1,500 lines | 0 | the same | the same |
| Functions over cognitive complexity 15 | 29 | the same, tests included | the same |
| Functions over cyclomatic complexity 15 | 3 | Go, tests included | the same |
| SonarQube Cloud, lines of code | 75,037 | `dev`, test code not counted | S1 below |
| SonarQube Cloud, code smells | 347 | the same | S1 |
| SonarQube Cloud, bugs | 0 | the same | S1 |
| SonarQube Cloud, vulnerabilities | 5: one each of `shell:S5332`, `pythonsecurity:S6549`, `python:S5443`, `python:S5332`, `python:S4502` | the same | S1 for the number, C1 for the rules |
| SonarQube Cloud, security hotspots | 0 | the same | S1 |
| SonarQube Cloud, duplicated lines | 0.3 % | the same | S1 |
| SonarQube Cloud, cognitive complexity | 15,990 | the same | S1 |
| SonarQube Cloud, estimated repair time | 2,516 minutes | the same | S1 |
| Open code scanning alerts | 16: CodeQL 11 (`py/unused-import` 8, `go/path-injection` 2, `py/import-and-import-from` 1) and the 5 vulnerabilities above | `dev` | C1 below (S) |
| Go lint, proxy | 0 | `services/proxy` | L1 below in `services/proxy` (I) |
| Go lint, TUI | 9: `errcheck` 3, `forbidigo` 3, `gocognit` 3 | `clients/tui` | L1 in `clients/tui` (I) |
| Go lint, harness | 0 | `clients/harness` | L1 in `clients/harness` (I) |
| Python lint, repository rules | 0 | all Python files | `ruff check --statistics .` (I: ruff 0.17.8) |
| Python lint, the three rules that the repository leaves out | 10, all `F401` (unused import) | all Python files | `ruff check --select F401,F841,F541 --statistics .` (I: ruff 0.17.8) |

The SonarQube Cloud analysis of 2026-12-30 14:33:06 UTC has the revision `965eb16dbc6c5d376699e2ca3725e84e31b5c306`. That is the audit commit.
This address shows the revision of each analysis: `https://sonarcloud.io/api/project_analyses/search?project=inferstep_ATLAS&branch=dev&ps=100`.

The alerts of GitHub show the present state of `dev` only. The numbers here are from 2026-12-30, on or one commit after the audit commit.
The one later commit, `d4f69a41`, changes one Go test file.

```bash
# S1: the SonarQube Cloud numbers of the audit commit
curl -s "https://sonarcloud.io/api/measures/search_history?component=inferstep_ATLAS&branch=dev&from=2026-12-30T14:33:06%2B0000&to=2026-12-30T14:33:06%2B0000&metrics=ncloc,code_smells,bugs,vulnerabilities,security_hotspots,duplicated_lines_density,cognitive_complexity,sqale_index"

# C1: the open code scanning alerts, one line for each rule
gh api --paginate "repos/inferstep/ATLAS/code-scanning/alerts?state=open&ref=refs/heads/dev&per_page=100" \
  --jq '.[] | [.tool.name, .rule.id] | @tsv' | sort | uniq -c

# L1: golangci-lint 2.14.0, with the settings of the repository
golangci-lint run --max-issues-per-linter 0 --max-same-issues 0 ./...
```

### Architecture

| Name | Value | Scope | Command |
|---|---|---|---|
| Import boundary | passes, exit 0 | the packages of the endpoint | `python3 scripts/ci/import_boundary.py` (I: Go) |
| Interfaces absent | passes, exit 0 | the core without its interfaces | `python3 scripts/ci/interfaces_absent.py` (I: Go and `.github/requirements/ci.txt`; more than 2 minutes) |
| Go packages, all | 32 | `services/proxy` | `go list ./... \| wc -l` in `services/proxy` (I: Go) |
| Go packages in the endpoint program | 21 | `services/proxy` | `go list -deps ./cmd/atlas-endpoint \| grep -c '^github.com/itigges22'` in `services/proxy` (I: Go) |
| Go packages that the endpoint does not reach | 11 | `services/proxy` | A1 below (I: Go) |
| Go functions that no program reaches | 145 | `services/proxy` | `deadcode ./... \| wc -l` in `services/proxy` (I) |
| Go functions that no program and no test reaches | 67 | `services/proxy` | `deadcode -test ./... \| wc -l` in `services/proxy` (I) |
| Go functions that no program reaches | 0 and 0 | `clients/tui`, `clients/harness` | `deadcode ./... \| wc -l` in each folder (I) |

Install `deadcode` with `go install golang.org/x/tools/cmd/deadcode@v0.50.0`.

At the audit commit, the 11 packages were test tools and check tools: `conformance`, `conformance/managed`, `conformance/observe`, `endpoint/chatclient`,
`endpoint/clientsmoke`, `endpoint/clientsmoke/smokeserve`, `endpoint/maskingscreen`, `endpoint/streamfault`,
`endpoint/streamfault/serve`, `gates/gatestest` and `modulerules`. These 11 are not dead code.
At the update commit, the endpoint also does not reach `shellcmd`, `taskcontract`, `turnpolicy` and `verifier`.
No program reaches these four packages, and they are not test tools (entries Q-03, Q-04 and Q-20).

```bash
# A1: the packages that the endpoint does not reach
cd services/proxy
go list ./... | sort > /tmp/all-packages
go list -deps ./cmd/atlas-endpoint | grep '^github.com/itigges22' | sort > /tmp/endpoint-packages
comm -23 /tmp/all-packages /tmp/endpoint-packages
```

### Research infrastructure

| Name | Value | Scope | Command |
|---|---|---|---|
| Research scripts | 44 files, 18,660 lines | `scripts/research` | R1 below |
| Evaluation scripts | 26 files, 7,281 lines | `scripts/eval` | R1 |
| Scripts that no test names | 29 of 70 | both folders | R2 below |
| Scripts that no test and no product file names | 24 of 70 | both folders | R2 with `-- tests services clients atlas` |
| Scripts whose bytes match a published SHA-256 | 29 of 70 | both folders | R3 below |
| Scripts that no page in `docs/reports` names | 5 of 70 | both folders | R4 below |

```bash
# R1: files and lines (use scripts/eval for the second row)
git ls-files 'scripts/research/*.py' | wc -l
git ls-files -z 'scripts/research/*.py' | xargs -0 cat | wc -l

# R2: scripts that no test names
for file in $(git ls-files 'scripts/eval/*.py' 'scripts/research/*.py'); do
  git grep -qwF -e "$(basename "$file" .py)" -- tests || echo "$file"
done

# R3: tracked files whose SHA-256 is in a tracked Markdown page
git grep -hoE '\b[0-9a-f]{64}\b' -- '*.md' | sort -u > /tmp/published-sha256
git ls-files -z | xargs -0 sha256sum | grep -Ff /tmp/published-sha256 | awk '{print $2}' | grep -v '__init__.py'

# R4: scripts that no report page names
for file in $(git ls-files 'scripts/eval/*.py' 'scripts/research/*.py'); do
  git grep -qwF -e "$(basename "$file")" -- docs/reports || echo "$file"
done
```

### Tests

The numbers are from one run of the workflow `tests`: [run 52769677779](https://github.com/inferstep/ATLAS/actions/runs/52769677779).
The run is in the merge queue, on the audit commit, and it passed. GitHub keeps its result files for 14 days.
Each job below runs all tests of its suite. The tests that need a running service or a container run in other jobs, and this table does not count them.

| Suite | Tests | Skipped | Job time (seconds) |
|---|---|---|---|
| `go test (proxy)` | 1,905 | 22 | 133 |
| `go test (tui)` | 137 | 0 | 69 |
| `go test (harness)` | 59 | 0 | 66 |
| `pytest (tests/v3-service)` | 1,031 | 0 | 251 |
| `pytest (tests/atlas)` | 959 | 0 | 102 |
| `pytest (tests/infrastructure)` | 2,884 | 0 | 213 |
| `pytest (tests/contracts)` | 199 | 0 | 30 |
| `pytest (tests/concurrency)` | 4 | 0 | 26 |
| `pytest (tests/perf)` | 7 | 0 | 28 |
| Total | 7,185 | 22 | |

No test failed. Do not read the difference from the 10,521 tests of [baseline-4.0.md](../../project/baseline-4.0.md) as a loss of quality.
Between the two commits, the 3.x agent loop and its tests left the repository.

| Coverage in the same run | Value | Command |
|---|---|---|
| Go, proxy | 83.8 % of statements | T2 below in `services/proxy` (S, I: Go) |
| Go, TUI | 73.3 % of statements | T2 in `clients/tui` |
| Go, harness | 92.8 % of statements | T2 in `clients/harness` |
| Python, six suites together | 83.2 % of lines (15,129 of 18,191) | T3 below (S) |
| Python, `services/v3-service` | 89.6 % of lines | T3 |
| Python, `atlas/commands` | 87.5 % of lines | T3 |
| Python, `scripts/ci` | 82.5 % of lines | T3 |
| Python, `services/sandbox` | 73.5 % of lines | T3 |
| Python, `scripts/setup` | 57.5 % of lines | T3 |
| Python, `scripts/research` | not measured: the report does not contain the folder (entry Q-07) | |
| TypeScript and Kotlin | not measured: these extensions have their own runs, and no run on the audit commit has their coverage | |

```bash
# T1: the result files, the number of tests and the number of skipped tests
gh run download 52769677779 -R inferstep/ATLAS -D results
for file in results/*/*.junit.xml; do
  for key in tests failures errors skipped; do
    grep -o '<testsuite\b[^>]*>' "$file" | grep -o "\b$key=\"[0-9]*\"" \
      | awk -F'"' -v name="$file $key" '{sum += $2} END {print name, sum + 0}'
  done
done

# T2: the coverage of one Go module; give the path of its coverage file
go tool cover -func=<coverage file in results> | tail -1

# T3: the Python coverage of the six suites together, for each folder
awk -F'[:,]' '
  /^SF:/ {file = $2}
  /^DA:/ {line = file ":" $2; if (!(line in hits) || $3 > hits[line]) hits[line] = $3}
  END {
    for (line in hits) {
      split(line, part, "/"); folder = part[1] "/" part[2]; sub(/\.py:.*/, ".py", folder)
      all[folder]++; ran[folder] += hits[line] > 0; total++; total_ran += hits[line] > 0
    }
    for (folder in all) printf "%s %d of %d = %.1f%%\n", folder, ran[folder], all[folder], 100 * ran[folder] / all[folder]
    printf "total %d of %d = %.1f%%\n", total_ran, total, 100 * total_ran / total
  }' results/coverage-python-*/python.lcov
```

### Documents

| Name | Value | Scope | Command |
|---|---|---|---|
| Markdown pages | 240 pages, 79,433 lines | all tracked files | D1 below |
| Pages in `docs/` | 219 pages, 72,229 lines | `docs/` | D1 with `'docs/*.md'` |
| Report pages of release 4.0 | 146 pages, 51,524 lines | `docs/reports/4.0/` | D1 with `'docs/reports/4.0/*.md'` |
| Broken relative links | 0 | each tracked Markdown page | `python -m pytest tests/contracts/docs/test_doc_links.py` (I: `.github/requirements/ci.txt`) |
| Largest pages (bytes) | `CHANGELOG.md` 248,025; `docs/reports/p0-5-first-round.md` 117,025; `docs/project/gates.md` 115,223; `docs/reports/confirmation-split.md` 88,037; `docs/reports/4.0/chance-rate-and-session-reach.md` 84,519 | all tracked files | D2 below |

```bash
# D1: pages and lines
git ls-files '*.md' | wc -l
git ls-files -z '*.md' | xargs -0 cat | wc -l

# D2: the five largest pages
git ls-files -z '*.md' | xargs -0 wc -c | sort -rn | sed -n 2,6p
```

### Repository organization

| Folder | Files | Lines | Bytes |
|---|---|---|---|
| `atlas` | 35 | 10,033 | 425,569 |
| `clients` | 159 | 27,233 | 1,059,611 |
| `deploy` | 8 | 637 | 27,310 |
| `docs` | 391 | 120,955 | 13,076,588 |
| `scripts` | 152 | 52,831 | 2,209,170 |
| `services` | 294 | 68,761 | 2,820,566 |
| `tests` | 322 | 64,985 | 3,204,768 |
| `.github` | 61 | 8,460 | 409,172 |
| Files in the root | 15 | 5,472 | 333,271 |
| Total | 1,437 | 359,367 | 23,566,025 |

The line count of an image is the number of its line-end bytes. The four largest files are `docs/assets/herodemo.gif` (5,678,754 bytes),
`CHANGELOG.md` (248,025), `clients/extensions/vscode/package-lock.json` (241,743) and `docs/reports/4.0/data/managed-stream-zed.png` (137,261).

```bash
# O1: files, lines and bytes of one folder; without the folder, the total; with ':(glob)*', the files in the root
git ls-files docs | wc -l
git ls-files -z docs | xargs -0 cat | wc -lc

# O2: the largest files
git ls-files -z | xargs -0 wc -c | sort -rn | sed -n 2,5p
```

### Developer experience

| Name | Value | Scope | Command |
|---|---|---|---|
| Time of the workflow `tests` | 405 seconds | run 52769677779, from the start to the end | E1 below (S) |
| Longest jobs of that run (seconds) | `pytest (tests/v3-service)` 251; `e2e acceptance (proxy + sandbox + fake llama)` 215; `pytest (tests/infrastructure)` 213; `sandbox tests (containerized)` 142; `Interfaces absent` 139 | the same run | E2 below (S) |
| Longest job of `golangci-lint` | 95 seconds | [run 52769677646](https://github.com/inferstep/ATLAS/actions/runs/52769677646) | E2 with that number (S) |
| Longest job of `codeql` | 116 seconds | [run 52769677683](https://github.com/inferstep/ATLAS/actions/runs/52769677683) | E2 with that number (S) |
| Longest job of `install matrix` | 69 seconds | [run 52769677815](https://github.com/inferstep/ATLAS/actions/runs/52769677815) | E2 with that number (S) |
| First steps of a contributor | 9 command lines, from the clone to the first gate. They need Python 3.12, Go 1.26 and git | [CONTRIBUTING.md, section 3](../../../.github/CONTRIBUTING.md#3-set-up) | read the section |

```bash
# E1: the time of a run in seconds
gh api repos/inferstep/ATLAS/actions/runs/52769677779 --jq '(.updated_at | fromdate) - (.run_started_at | fromdate)'

# E2: the time of each job in seconds, longest first
gh api "repos/inferstep/ATLAS/actions/runs/52769677779/jobs?per_page=100" \
  --jq '.jobs[] | [((.completed_at | fromdate) - (.started_at | fromdate)), .name] | @tsv' | sort -rn
```

### Public presentation

The check compares `README.md` with the audit commit. A person reads the page and the files that it names; no command gives the result.

| Part of the page | Result |
|---|---|
| Version V3.1.8 | correct |
| "ATLAS has no current benchmark result" | correct |
| Description of the endpoint and of the removed parts | correct |
| Install commands | no wrong command found; not run for this audit |
| Image at the top | shows a TUI of release 3.x with the deleted agent loop; its caption says so (entry Q-12) |
| Known Limitations | one item describes the deleted agent loop (entry Q-12) |
| V3 Pipeline as one of four main parts | true only with a research setting that is off (entry Q-12) |

## Files with a published SHA-256

Command R3 finds each tracked file whose bytes match a SHA-256 in a tracked Markdown page. A change of one byte breaks that match.
Thus a cleanup must not change these 33 files of the update commit (37 at the audit commit). The command leaves out 20 empty `__init__.py` files, which match the SHA-256 of an empty file by chance.

- `LICENSE`
- `docs/reports/4.0/data/`: `second-change-collaboration-counts.json`, `second-change-integrated-round-counts.json`,
  `second-change-integrated-round-power.json`, `second-change-replay-power.json`, `second-change-replay-selection.json`
- `scripts/eval/`: `driver.py`, `experiment_e1.py`, `report.py`, `run_context.py`
- `scripts/research/`: `client_fact_rules.py`, `client_results.py`, `context_method_loss_classes.py`, `evidence_chain_count.py`,
  `evidence_chain_early_check.py`, `evidence_chain_loss_classes.py`, `evidence_chain_round.py`, `level_1_against_bare.py`, `masking_replay.py`,
  `masking_screen.py`, `python_write_replay.py`, `reasoning_loop_fit.py`, `region_text_replay.py`, `repaired_index_replay.py`,
  `second_change_collaboration.py`, `second_change_replay.py`, `second_change_replies.py`, `small_parts_count.py`, `small_parts_loss_classes.py`,
  `status_line_history.py`
- `services/proxy/internal/gates/testdata/`: `cases.json`, `phase0.txt`
- `services/proxy/profiles/clients/opencode.json`

Five scripts in `scripts/eval` left the list: `grading.py`, `phase0.py`, `phase0_compare.py`, `phase0_relay.py` and `suite.py`.
Later changes to the evaluation tools ([#1976](https://github.com/inferstep/ATLAS/pull/1976), [#1989](https://github.com/inferstep/ATLAS/pull/1989),
[#2003](https://github.com/inferstep/ATLAS/pull/2003), [#2009](https://github.com/inferstep/ATLAS/pull/2009)) changed their bytes.
The result pages describe the files at their own commits, and the old bytes are in the git history. Registrations still name these five scripts.

A registration can also name a script by its commit, without a SHA-256. Before a change to any other file in `scripts/eval` or `scripts/research`,
search its name in `docs/reports`. Treat a script that a registration names as "experiment".

## Cleanup list

The order is the value: the first entry removes the most code or the largest risk. An entry says what to do. This page does none of it.

- **State**: the result of the update after Gate G3. "Unchanged": the entry of the audit is still correct. "Corrected": the text has the facts of the update commit.
  "Waits": no work before a decision, which the entry names. "Closed": no work is left.
  "Done": the work is finished after the update, and the line "Result" of the entry tells the change. The other lines of the entry keep the facts of the update commit.
- **Can change**: the entry can change the behaviour or the content of the release, a registered experiment, both or neither ("no").

| ID | Entry | Item | State | Can change |
|---|---|---|---|---|
| [Q-01](#q-01) | Delete the sandbox of release 3.x | GF-1334 | done | both |
| [Q-02](#q-02) | Keep the V3 routes until Isaac decides on the service | GF-1334 | corrected, waits | release |
| [Q-03](#q-03) | Delete the task contract and the task tier | GF-1334 | done | release |
| [Q-04](#q-04) | Delete the shell command code that the turn verifier does not need | GF-1334 | done | release |
| [Q-05](#q-05) | Delete the unused types and functions of the old agent loop | GF-1334 | done | release |
| [Q-06](#q-06) | Mark a change to the endpoint as high risk | GF-1335 | done | no |
| [Q-07](#q-07) | Show the research scripts in the coverage report | GF-1335 | done | no |
| [Q-08](#q-08) | Delete four scripts that nothing uses | GF-1335 | done | no |
| [Q-09](#q-09) | Split the rules from the old records in `gates.md` | GF-1335 | done | no |
| [Q-10](#q-10) | Complete the index of the report pages | GF-1335 | done | no |
| [Q-11](#q-11) | Correct the API page for the V3 routes | GF-1335 | done | no |
| [Q-12](#q-12) | Make `README.md` show release 4.0 | GF-1335 | done | no |
| [Q-13](#q-13) | Give a new contributor a short check first | GF-1335 | done | no |
| [Q-14](#q-14) | Split two install functions over 100 lines | GF-1335 | done | release |
| [Q-15](#q-15) | Reduce the parameters of three endpoint functions | GF-1334 | done | release |
| [Q-16](#q-16) | Finish the findings that an issue already owns | both | corrected | both |
| [Q-17](#q-17) | Delete five unused display functions | GF-1334 | done | no |
| [Q-18](#q-18) | Correct the issue texts with old facts | GF-1335 | done | no |
| [Q-19](#q-19) | Mechanisms that left with GF-1614 | GF-1334 | closed | no |
| [Q-20](#q-20) | No work on the checked facts before GF-731 has its answer | GF-1334 | corrected, waits | release |

On 2027-01-02, the list is closed for GF-1335: entries Q-06 to Q-14 and Q-18 are done, and its part of entry Q-16 is finished.
This sentence does not close an entry of GF-1334. The open parts of Q-16 are in that entry, with their owner.

### Q-01

Delete the sandbox of release 3.x.

- **Place:** `services/sandbox/` (5,561 lines) and `tests/infrastructure/sandbox/` (2,901 lines).
- **Problem:** No install runs this service. CI still builds, scans and publishes its image, and a required job tests it for 174 seconds.
  [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) already decides the deletion.
- **Change:** Do step 6 of the [migration](scratch-sandbox-review.md). The search for an open issue that owns step 6 found none.
- **Ready:** The grader image of the evaluation has its own folder, `scripts/eval/grader-image/` ([scripts/eval/README.md](../../../scripts/eval/README.md)).
  The test that needs a Docker engine runs in the job "e2e acceptance (proxy + sandbox + fake llama)". The deletion is still open.
- **Risk:** The pinned images of registered protocols stay. Isaac must first remove "sandbox tests (containerized)" from the required checks.
- **Gain:** 8,462 fewer lines, nothing more to build and publish for this service, and no finding of the rule `python:S8415` (16 now).
- **Result:** Done. The two folders are deleted, with nine files of `tests/infrastructure` that tested or served only this service.
  CI has no job, image build, scan, lock or dependency update for it. Thirteen Python packages left the CI lock.
  The job "e2e acceptance (proxy + sandbox + fake llama)" keeps its name, because that name is a required check on three branches.
  The complete test suite (`make verify-full`) passed on 2027-01-02 on commit `0ec2387beff612e36b57ea7ff6000479f4c4957a` of the branch of this change.

  These places still name `services/sandbox`, `tests/infrastructure/sandbox` or the image `atlas-sandbox`:

  | Place | Reason |
  |---|---|
  | `docs/adr/0026-atlas-runs-no-code-of-the-model.md` | A decision record. It decides the deletion. |
  | `CHANGELOG.md` | The history of release 3.x. |
  | `client-live-run.md`, `gate-g1.md`, `registered-artifacts.md`, `scratch-sandbox-review.md`, `superseded-model-file-assessment.md` and this page, all in `docs/reports/4.0/` | Dated reports. Some name the digest of an image that a registered protocol used. |
  | `docs/project/RELEASE.md` | It tells how to release a version 3.1.x, which still has this image. |
  | `scripts/ci/retired_names.txt` | The list of deleted names. CI refuses a new text that uses one of them. |
  | `scripts/install/uninstall.sh` | It removes the image of an earlier install. |
  | `test_memory_envelope.py` in `tests/infrastructure/bootstrap/`, and `test_docker_hub_mirror.py` in `tests/infrastructure/supply/` | They use the name only as an example of an image address. |

### Q-02

Keep the V3 routes until Isaac decides on the service.

- **Place:** `do_POST` in `services/v3-service/main.py` (line 284): `/v3/plan` and the routes `structural_edit`, `cyclomatic_complexity`, `symbol_index`, `outline`,
  `structural_check`, `embedded_script_check` and `orphaned_symbols` below `/internal/`.
- **Problem:** GF-1614 is finished, and no product code calls the V3 service. `v3client`, `run_steps.py`, `/v3/generate` and `/internal/parse_check` are deleted
  ([#1990](https://github.com/inferstep/ATLAS/pull/1990), [#1993](https://github.com/inferstep/ATLAS/pull/1993)). For each of the eight routes,
  `git grep -l "<route>" -- ':!services/v3-service'` finds no program that calls it: only tests, documents, comments and the names of old tools.
  Without these routes, the service answers only a health check. Thus their deletion is the removal of the whole service.
- **Change:** None now. The written decision of 2026-11-11 keeps the service ([ADR 0017](../../adr/0017-one-turn-is-one-v3-run.md), rule 8 and the options that lost).
  [ADR 0032](../../adr/0032-the-repair-stages-leave-release-4-0.md) keeps it until a later change. The removal of the whole service needs a new decision of Isaac.
- **Risk:** An early deletion can remove a part that Isaac wants to keep. An outside user of the service can call a route.
- **Gain:** No lost work. The decision concerns 4,717 lines of Python in the folder of the service, without its subfolders. The tests of the service take 100 seconds in CI.

### Q-03

Delete the task contract and the task tier.

- **Place:** `services/proxy/internal/taskcontract/` (907 lines and 96 lines of tests) and `services/proxy/internal/turnpolicy/`: `task_tier.go` (300),
  `intent.go` (180), `tier.go` (25) and their tests (356).
- **Problem:** Only `turnpolicy` imports `taskcontract`, in `DeclaredTier` of `task_tier.go`. No package imports `turnpolicy`.
  `deadcode ./...` in `services/proxy` lists 27 functions of `taskcontract` and 19 of `turnpolicy`.
- **Change:** Delete both packages.
- **Risk:** `core_paths` in `.github/atlas-bot.yml` (line 57) names `turnpolicy`. Without the folder, `tests/infrastructure/pipeline/test_pr_labels.py` fails.
  Change that line in the same pull request, or do entry Q-06 first.
  The change of that line also needs changes in two test files, which read the real settings and use a path in `turnpolicy` as their core path:
  `test_pr_labels.py` (lines 292 and 293) and `test_atlas_bot.py` in the same folder (lines 584, 605, 621, 655 to 657, 692, 724 and 734).
  A trial in a scratch copy built the proxy without both packages. With the old settings line, one test of these two files failed.
  With `services/proxy/internal/endpoint/` in that line, 8 tests failed: 2 in `test_pr_labels.py` and 6 in `test_atlas_bot.py`.
  The other Python tests that name the path use it only as sample text.
- **Gain:** About 1,900 fewer lines and two packages less to read.
- **Result:** Done. Both packages and their tests are deleted. `core_paths` names `services/proxy/internal/endpoint/` in place of `turnpolicy`,
  and the two test files use an endpoint path. `wire.StrengthRank` and `wire.StrongestStrength` now have no caller. They leave with entry [Q-05](#q-05).

### Q-04

Delete the shell command code that the turn verifier does not need.

- **Place:** `services/proxy/internal/shellcmd/`, 32 functions: all 7 of `destructive.go` (184 lines) and all 25 of `shell_wrapper.go` (520 lines).
- **Problem:** No program reaches the package `shellcmd`: `deadcode ./...` lists 121 of its functions. `services/proxy/internal/verifier/checked.go` is its only user
  outside tests. That file does not need these 32 functions. They come from the guards of the deleted agent loop.
- **Change:** Delete the 32 functions and the tests that test only them. Keep the other 89 functions until the question of the turn verifier (GF-731) has its answer.
  `checked.go` needs 88 of them: it calls `ClassifyCommandEvidence` (line 107), `RunnerEntries` (line 121) and `ShellFields` (line 138).
  Only tests need the last one, `CommandEvidenceKind.String` in `command_evidence.go` (line 43): `shellcmd_test.go` prints the kind in lines 144 and 459.
  Without that method, the tests of the package do not build. The 89 functions are part of entry Q-20.
- **Risk:** `command_evidence.go` line 801 uses the variable `headOnlyProbeRe` of `destructive.go`. Move the variable before you delete that file.
  The other functions still have tests. Run them after the change.
- **Gain:** 32 fewer functions, and about 700 fewer lines of product code.
- **Result:** Done. `destructive.go`, `shell_wrapper.go` and the two tests of their functions are deleted. `headOnlyProbeRe` is in `command_evidence.go`.
  The other 89 functions stay.

### Q-05

Delete the unused types and functions of the old agent loop.

- **Place:** `services/proxy/internal/wire/`: `staging.go` (395 lines, and 475 lines of tests), `tool_classification.go`, `execution_outcome.go`, `messages.go`
  and `v3.go`, 31 functions together. `services/proxy/internal/logsafe/logsafe.go`: 6 functions.
- **Problem:** `deadcode ./...` lists them. Some comments still describe the agent loop as present: `internal/events/events.go` lines 5, 92 and 144,
  `internal/wire/messages.go` lines 37, 78 and 97, `services/v3-service/planning.py` lines 163 and 514,
  `services/inference/entrypoint-v3.1.sh` line 182.
- **Change:** Delete the functions and correct the comments that stay.
- **Risk:** `wire` holds types that a program reads or writes as JSON. `deadcode` finds functions, not types. Search the name of each type before its deletion.
  The tests `test_event_contract.py` and `test_private_value_filtering.py` in `tests/contracts` name these packages: run them.
- **Gain:** 37 fewer functions, and no comment that sends a reader to deleted code.
- **Result:** Done. `wire` has only `events.go`, and `logsafe.go` has only `escapeControls`. `tool_io.go` left also. It had no functions.
  The tests of the deleted code left with it, and the comments describe the endpoint.

### Q-06

Mark a change to the endpoint as high risk.

- **Place:** `core_paths` in `.github/atlas-bot.yml`, and the tests `test_pr_labels.py` (lines 200, 264 and 291 to 295) and `test_atlas_bot.py` in `tests/infrastructure/pipeline/`.
- **Problem:** The list gives the label `risk:high` to a pull request. It names `turnpolicy` as "the agent loop" and six files of the unused sandbox.
  It does not name `services/proxy/internal/endpoint/`, which is the core of release 4.0.
- **Change:** Name the packages of the endpoint. Remove the sandbox files with entry Q-01. Change the tests and the text of `area/proxy` in `scripts/setup/labels.sh` line 41.
  Remove the scope `lens` of a deleted service in `.github/CONTRIBUTING.md` line 170 and `.github/workflows/pr-title.yml` line 58.
- **Risk:** More pull requests get the label, so a reviewer gets more work. With the endpoint beside `turnpolicy` in the list, 2 tests of `test_pr_labels.py` fail.
  With the endpoint in place of `turnpolicy`, 8 tests fail (entry [Q-03](#q-03)).
- **Gain:** The label shows the changes that can break the product.
- **Result:** `core_paths` names the three folders of the endpoint. A change to only a test or a document in a core folder does not get the label.
  The scope `lens` is gone, and `area/proxy` describes the endpoint. The row of `turnpolicy` left with entry Q-03. The rows of the sandbox left with entry Q-01.

### Q-07

Show the research scripts in the coverage report.

- **Place:** `[tool.coverage.run]` and `[tool.coverage.report]` in `pyproject.toml`.
- **Problem:** The comment says that a file without a test counts at 0 %. That is not true for `scripts/research` (47 files) and almost all of `scripts/eval` (30 files).
  These folders have no `__init__.py`, and the report leaves out such folders by default. Thus the 81.7 % is the coverage of a smaller set of files.
  Also, no test names 29 of the 77 scripts (command R2).
- **Change:** Set `include_namespace_packages = true` in the report section. A trial on the audit commit listed 114 files below `scripts` with the setting and 10 files without it.
- **Risk:** The published coverage falls, but no test became worse. Say so in the pull request. Do not change a script with a published SHA-256 to raise the number.
- **Gain:** The number is true, and it shows which measuring scripts have no test.
- **Result:** Done. The report lists each tracked Python file below `scripts`. The setting alone was not enough: most tests of these scripts are in `tests/e2e`,
  and the job for that folder measured no coverage. Thus 77 of the 78 files in the two folders showed 0 %, also those with a test. The job now measures coverage.
  For GF-1336: the old total (81.7 %) and the new total (about 58 % in a trial) measure different sets of files. Do not read the difference as a loss of tests.

### Q-08

Delete four scripts that nothing uses.

- **Place:** `scripts/eval/novel-baseline.py` (174 lines), `scripts/eval/novel_tasks.py` (495), `scripts/fixtures/snake_app.py` (200) and `scripts/code_quality.py` (296).
- **Problem:** `git grep -l "<name>"` over all tracked files finds no user. Only `novel-baseline.py` and the baseline of the size check name `novel_tasks`.
  Only the changelog, one report and the script itself name `code_quality`.
- **Change:** Delete the four files, and the two rows of `novel_tasks.py` in `.github/code-health-baseline.json`.
- **Risk:** Low. No report uses their results by name, and none has a published SHA-256. Ask Isaac if someone starts one by hand.
- **Gain:** 1,165 fewer lines, and two fewer functions over the complexity limit ([#976](https://github.com/inferstep/ATLAS/issues/976)).
- **Result:** Done. The four files and the two rows are deleted. The folder `scripts/fixtures/aoc` stays.

### Q-09

Split the rules from the old records in `gates.md`.

- **Place:** `docs/project/gates.md` (1,585 lines): "Baselines on `dev`", "What the checks found so far" and "Required now (36)".
- **Problem:** The page mixes rules of today with records of October 2026. It has "Required (34)" and "Required now (36)". The second list still has a check of the
  deleted `geometric-lens`. The page promises a review in "mid-November", which is past.
- **Change:** Move the dated records to `docs/reports/`. Keep the rules and one present list. Let the baselines point to this page.
- **Risk:** The pinned issue [#442](https://github.com/inferstep/ATLAS/issues/442) and `tests/contracts/docs/test_gates_page_rules.py` use the page. Keep its path and the heading of the rules.
- **Gain:** A contributor finds one list of the required checks.
- **Result:** Done. The dated records are in [Check counts and baselines of October 2026](../2026-10-check-counts-and-baselines.md). The gates page has one list of the
  34 required checks. The list agrees with the rules of `dev` on 2027-01-02.

### Q-10

Complete the index of the report pages.

- **Place:** `docs/reports/README.md` and `docs/README.md`.
- **Problem:** Since [#2012](https://github.com/inferstep/ATLAS/pull/2012), `docs/reports/README.md` is the index of the evaluation reports. It names 155 of the 163 pages in `docs/reports/4.0/`.
  It does not name `client-live-run.md`, `engine-conformance.md`, `extension-acceptance.md`, `extension-harness-form.md`, `installed-live-check.md`,
  `nightly-pause-check.md`, `registered-artifacts.md` and this page. `docs/README.md` says "records 0001-0027" (line 73)
  and "decisions 0001 through 0024" (line 162), but the decision records go to 0032.
- **Change:** Add the eight pages to the index that exists. Do not make a second index. Remove the last number of the decision records from the text.
- **Risk:** Low. These pages are checks and records, not benchmark results, so put them in a list of their own, without an evaluation class.
- **Gain:** A reader finds the evidence for a claim of the release ([#1204](https://github.com/inferstep/ATLAS/issues/1204), [#1208](https://github.com/inferstep/ATLAS/issues/1208)).
- **Result:** Done. The [index](../README.md#checks-and-records) has a list of checks and records without an evaluation class.
  It names each page of `docs/reports/4.0/` that had no link. `docs/README.md` gives no last number for the decision records.

### Q-11

Correct the API page for the V3 routes.

- **Place:** `docs/reference/API.md`, the sections from `POST /v3/plan` (line 275) to `POST /internal/embedded_script_check` (line 468).
- **Problem:** The start of the V3 part says correctly that the endpoint does not call the service. But five sections still describe the proxy
  or its tools of release 3.x as a present caller (lines 325, 365, 417, 448 and 470). The page documents seven of the eight routes: `/internal/orphaned_symbols` is not there.
- **Change:** Correct the five sections and add the missing route. If Isaac decides to remove the service (entry Q-02), delete the sections together with the routes.
- **Risk:** Low.
- **Gain:** The page describes only release 4.0 ([#1204](https://github.com/inferstep/ATLAS/issues/1204)).
- **Result:** Done. The five sections say that no caller in release 4.0 uses the route, and they give the limits of the code.
  The page has a section for each of the eight routes.

### Q-12

Make `README.md` show release 4.0.

- **Place:** `README.md`: the image at the top and the last item of "Known Limitations" (line 130).
- **Problem:** The image (5.7 MB) shows the deleted agent loop.
  "Compact models sometimes spend agent turns exploring" describes the agent loop. The V3 item is correct now: it says that no chat request of release 4.0 uses the service.
- **Change:** Show a coding client with the endpoint. Write the limitation for the endpoint, or delete it. Remove the V3 item only if the service leaves (entry Q-02).
- **Risk:** `main` shows release 3.x until release 4.0 ships. Change the page with the release.
- **Gain:** A visitor sees the product that they install, and the page loads 5.7 MB less.
- **Result:** Done on 2027-01-02. A small diagram is in place of the image: the coding client, the endpoint and the engine with the local model.
  The last item of "Known Limitations" is deleted. "Get Started" now ends with the connection of a coding client.
  The file `docs/assets/herodemo.gif` stays ([#1040](https://github.com/inferstep/ATLAS/issues/1040)), and the V3 item stays for entry [Q-02](#q-02).
  Two agents that did not write the steps followed "Get Started" on empty Ubuntu 24.04 containers.
  The first install stopped because the variable `USER` was not set. A real login sets it. With the variable, the install passed, with the download and the check of the model.
  The text now also names `sudo`, a new run after an error, the requirements before the install, and the release and the endpoint that the client commands need.
  The corrected steps then passed on a new empty container.
  Limits: the machines had no graphics card and no running Docker service. The start of the services and the step for the graphics card did not run there.
  A stand-in took the place of the endpoint for the client step. The CI job [Pipeline connections](https://github.com/inferstep/ATLAS/actions/runs/53304609063/job/165077890704)
  starts the real services and connects a client, but with a fake engine and a stand-in for the card.
  Thus no walk proves the complete install on a machine with a graphics card.

### Q-13

Give a new contributor a short check first.

- **Place:** `.github/CONTRIBUTING.md` (585 lines), section 3 (line 61) and "Development workflow" (line 456).
- **Problem:** The last set-up step is the complete gate, `python scripts/ci/production-readiness.py`. It runs the Python and Go test suites before the contributor changes a line.
  "This page documents the opt-in dev iteration mode" is a sentence of an older page.
- **Change:** In section 3, run a few short gates that need no change:
  `python scripts/ci/production-readiness.py --only mypy-typed --only go-proxy-vet --only go-tui-vet --only go-harness-vet`.
  They use the installed Python packages and Go. In section 4, name the check for the first change: `python scripts/ci/verify.py --base upstream/dev`. Correct the old sentence.
- **Risk:** The short gates run no test, so they show less of a broken set-up. Do not put `make verify` in section 3, for two reasons.
  It compares with `origin/dev`, and a fork that has only `main` does not have that branch: the command stops with an error.
  With the base `upstream/dev`, a new clone has no changed file, so the command runs no gate. Do not move the page: the pinned issue #442 links it.
- **Gain:** A shorter wait before the first contribution, and a check command that also works in a fork with only `main`.
- **Result:** Section 3 ends with the short gates, and section 4 names the check for the first change. The old sentence is corrected.
  On 2027-01-02, two agents that did not write the steps followed sections 3 and 4 on an empty Ubuntu 24.04 machine.
  The first one found that git did not ignore the `.venv` folder of the guide, so the check read 3,555 changed files. `.gitignore` now names the folder.
  The guide now also names `python3.12-venv`, the normal user account, the git identity and the time of the first check.
  The second one finished the set-up in 157 seconds, and its check passed.

### Q-14

Split two install functions over 100 lines.

- **Place:** `ensure_repo_and_env` in `scripts/atlas-bootstrap.sh` (114 lines) and `main` in `scripts/install/verify-install.sh` (108 lines).
- **Problem:** They are the only two functions over the limit of 100 lines in [CODE_STYLE.md](../../project/CODE_STYLE.md).
- **Change:** Split each function at its steps. Then remove its row from the baseline.
- **Risk:** Each user runs the installer. Run the install matrix on the change.
- **Gain:** No function over the limit stays ([#981](https://github.com/inferstep/ATLAS/issues/981)).
- **Result:** `clone_or_update_checkout` now holds the clone and the update of the checkout, and `check_cluster` holds the two checks of the cluster.
  Each function has fewer than 100 lines, and the two rows are gone from the baseline. New tests in `tests/infrastructure/bootstrap/test_install_folder.py` run both parts.

### Q-15

Reduce the parameters of three endpoint functions.

- **Place:** `forwardSession` and `forwardQueued` in `services/proxy/internal/endpoint/chat.go` (lines 158 and 195), and `serveChecked` in `form_handler.go` (line 14).
- **Problem:** Each function has 8 parameters, also after GF-1614. These functions are the main path of each request. The rule is `go:S107`, and [#978](https://github.com/inferstep/ATLAS/issues/978) owns the finding.
- **Change:** Put the values of one request in one struct.
- **Risk:** This is the path of each request. Run the conformance and switch tests.
- **Gain:** The main path of the product is easier to read.
- **Result:** Done. `turnRequest` holds the values of one request, and `forwardSession`, `forwardQueued`, `serveChecked` and `formRun.unavailable` take it.

### Q-16

Finish the findings that an issue already owns. This table only assigns them; the issues have the details.

| Finding at the update commit | Issue | Item | Can change |
|---|---|---|---|
| 29 functions over cognitive complexity 15: 3 in the TUI, 19 in scripts, 7 in tests | [#976](https://github.com/inferstep/ATLAS/issues/976), [#977](https://github.com/inferstep/ATLAS/issues/977) | GF-1334 for the TUI, GF-1335 for the others | release (TUI), no (others) |
| 297 code smells. Largest rules: `python:S1192` and `python:S8997`, 28 each | [#978](https://github.com/inferstep/ATLAS/issues/978) | the item of the folder | both |
| 8 parameters that a function does not use (`python:S1172`), all in `atlas/commands` | [#978](https://github.com/inferstep/ATLAS/issues/978) | GF-1334 | release |
| 7 CodeQL alerts, 6 of them unused imports | [#979](https://github.com/inferstep/ATLAS/issues/979) | the item of the folder | both |
| 9 lint findings in `clients/tui`, 3 of them an unchecked `resp.Body.Close()` in `internal/proxyclient/chat.go` | [#976](https://github.com/inferstep/ATLAS/issues/976) for the 3 on complexity | GF-1334 | release |

- **Place:** The output of the commands in [Code quality](#code-quality) names each file.
- **Problem:** The open findings hide a new one.
- **Change:** Repair each finding, or keep it with a written reason. Do entries Q-01 and Q-03 to Q-05 first, because they delete some of the findings.
- **Risk:** A repair in a script with a published SHA-256 breaks a registration. Keep such a finding with that reason.
- **Gain:** Each new finding is visible.
- **Result for `atlas/` and `tests/atlas`:** The code of 26 of the 28 SonarQube Cloud findings and of the 5 unused imports of CodeQL is repaired.
  The repair of `python:S5869` in the private-value filter is also in its two copies under `services/`. The rollback now copies a saved `.env` only from the restore folder.
  Two findings of `python:S1192` stay. One is for `"Apache-2.0"` in `atlas/commands/model_registry.py`. The table of models is data, and each row shows its own license.
  The other is for the replacement text in `atlas/redact.py`. A contract test holds the copies of this file equal, so SonarQube Cloud counts each changed line as duplicated.
  A trial with a named constant gave 14.6 % duplicated new lines, and the limit is 3 %.
- **Result for `clients/tui`:** The 9 lint findings are repaired, with the 3 functions over cognitive complexity 15 among them. `.github/code-health-baseline.json` has no row for this folder now.
  The repairs also cover two SonarQube Cloud findings: a variable with the name `max` (`go:S978`) and a function with 8 parameters (`go:S107`).
  One finding stays: `go:S8242`, for the context that `demoModel` in `internal/app/demo.go` holds.
  Bubble Tea calls `Init` without arguments, so the model must hold the context of its one request.
  The findings in `clients/harness` and `clients/extensions` (24 on 2027-01-02) wait with [#978](https://github.com/inferstep/ATLAS/issues/978).
  The editor extensions are a separate line of work, and a repair there needs the builds and the tests of the two extensions.
- **Result for `services/` and `tests/v3-service`:** 72 SonarQube Cloud findings and the unused import of CodeQL are repaired. Four findings stay:
  - `shell:S7677` in `services/inference/entrypoint-v3.1.sh`. The line is part of the start banner that explains a later failure. It is not an error.
    The banner must stay together on one stream.
  - `python:S6019` in `services/v3-service/stages/llm_client.py`. The short match ends at the end mark or at the end of the text, and that is correct.
    A pattern without it is more difficult to read.
  - `python:S5332` in `services/v3-service/main.py`. The service speaks HTTP in the private container network, and `docker-compose.yml` publishes its port on 127.0.0.1 only.
  - `go:S8242` in `services/proxy/internal/openai/stream.go`. The writer lives only for one call that gives it the context.
    Without the field, 11 small methods must pass the context on.

  The 32 findings in `services/sandbox` left with the folder (entry [Q-01](#q-01)).
- **Result for the shell scripts in `scripts/`:** This part is finished: 15 of the 18 findings of SonarQube Cloud are repaired. These three stay:

  | Finding | Reason |
  |---|---|
  | `shell:S1192` in `detect_gpu` of `scripts/atlas-bootstrap.sh`: the text `nvidia` repeats | The code compares this value. A constant would not help the reader. |
  | `shell:S131` in `install_nvidia_toolkit` of `scripts/atlas-bootstrap.sh`: a `case` has no default | The system family is only `debian` or `rhel`. The installer stops earlier on each other system. |
  | `shell:S5332` in `main` of `scripts/install/install.sh`: an address starts with `http://` | The line prints the address of the user's own cluster node, and that service speaks HTTP only. |

- **Result for the Python scripts and their tests:** Done for `scripts/` without the shell files, and for `tests/` without `tests/atlas/` and `tests/v3-service/`.
  Six functions over cognitive complexity 15 are split: `Bot.stale`, `run_python`, `run_go`, the `main` of `flow_review.py`, the `main` of `project.py` and `validate_tests`.
  20 code smells and the double import in `loop_gate_replay.py` (CodeQL alert 1533) are repaired.
  18 functions and 70 code smells stay. The two tables below give the reasons. The numbers are the live findings of `dev` at commit `a5104b60`, without the repaired ones.
  Entry [Q-08](#q-08) deleted four scripts with 2 functions over the limit and 7 other findings. The tables do not count them.
- **Parts that stay open:** Only the findings in `clients/harness` and `clients/extensions`. They wait with [#978](https://github.com/inferstep/ATLAS/issues/978), for the reason in the result for `clients/tui`.

These 18 functions stay over the limit, with their row in `.github/code-health-baseline.json`:

| Function | File | Reason |
|---|---|---|
| `Bot._claim`, `Bot.rfc_dedupe`, `parse_config` | `scripts/bot/atlas_bot.py` | A list of steps that reads from top to bottom |
| `changed_lines` | `scripts/ci/fix_tests.py` | The same |
| `more_left_out`, `new_markers`, `skip_helpers` | `scripts/ci/integrity_check.py` | The same |
| `sync_views` | `scripts/setup/project.py` | The same |
| `imports_of`, `tests_and_marks`, `top_level` | `scripts/ci/integrity_check.py` | A read of a syntax tree that calls itself or walks the tree in one place |
| `wait_for_the_lock` | `scripts/server/atlas_queue.py` | A wait loop with shared state |
| `GitHub.take`, `Night.did` | `tests/infrastructure/nightly/test_nightly_run.py` | A test or a test helper where a split hides the check |
| `asked_by` | `tests/infrastructure/pipeline/test_atlas_bot.py` | The same |
| `test_every_check_required_on_dev_is_reported_by_a_job` | `tests/infrastructure/pipeline/test_branch_rules_setup.py` | The same |
| `not_from_the_own_commit` | `tests/infrastructure/pipeline/test_workflow_local_actions.py` | The same |
| `_pip_packages` | `tests/infrastructure/supply/test_dependency_pinning.py` | The same |

These 70 code smells of SonarQube Cloud stay. "Registered" means that the file has a [published SHA-256](#files-with-a-published-sha-256):

| Files | Rule and number | Reason |
|---|---|---|
| Registered, in `scripts/research/`: `client_fact_rules.py` (2), `evidence_chain_early_check.py` (1), `evidence_chain_round.py` (1), `python_write_replay.py` (1), `second_change_replies.py` (4) | `S8786` 2, `S7492` 1, `S5843` 1, `S7519` 1, `S8520` 3, `S3358` 1 | The scripts measured published results. A change of one byte breaks the match |
| Not registered, in `scripts/research/`: `context_replay.py` (3), `false_completion_rates.py` (3), `lost_context.py` (2), `phase0_recall_events.py` (1), `reasoning_loop_count.py` (1), `reasoning_loop_gain.py` (1) | `S6353` 4, `S6019` 1, `S5843` 1, `S3358` 3, `S7517` 2 | The scripts measured published results. A change of style can break the match between the script and the result |
| Not registered, in `scripts/eval/`: `grading.py` (1), `phase0_relay.py` (1), `saved_start.py` (2), `terminal_bench_check.py` (1), `verifier_reader_test.py` (3) | `S5886` 1, `S3358` 2, `S7494` 2, `S7517` 2, `S8786` 1 | The same. `terminal_bench_check.py` wrote the data files of [public-benchmark-suite.md](public-benchmark-suite.md) |
| `scripts/eval/saved_start.py` | `S1515` 11 | Each inner function runs in its own pass of the loop, so it reads the correct values |
| `scripts/eval/aider-polyglot/Dockerfile` (2), `scripts/eval/aider-polyglot/Dockerfile.official` (1), `scripts/eval/grader-image/Dockerfile` (1) | `S7026` 2, `S7020` 1, `S7031` 1 (Docker rules) | The files build the images of the measurements. A change makes a different image |
| `atlas_bot.py` (1), `canary.py` (1), `fix_tests.py` (3), `integrity_check.py` (4), `nightly_run.py` (4), `atlas_queue.py` (1), `audit.py` (1), `weekly_cleanup.py` (3) | `S1192` 18 | The repeated text is a file name, a step name, a fixed phrase or a word of a table. It is clearer in its place than behind a constant |
| `scripts/ci/fix_tests.py` (1), `scripts/ci/integrity_check.py` (1) | `S8786` 2 | The input of the pattern is one short line, so the run time stays small |
| `scripts/ci/integrity_check.py` | `S6395` 1 | The group shows that `^` belongs to the first alternative only. Without the group, rule `S5850` asks for it again |
| `scripts/ci/interfaces_absent.py` | `S5843` 1 | The pattern has one alternative for each kind of string and comment. Smaller patterns cannot take a string whole |
| `scripts/ci/repeated_text.py` | `S7494` 1 | `dict()` takes the pairs of `split` directly. A comprehension must first name the two parts |
| `scripts/nightly_clients.py` | `S1940` 1 | `not value >= 0` also refuses a value that is not a number (NaN). `value < 0` does not |
| `scripts/server/atlas_queue.py` | `S7504` 1 | The loop deletes files of the folder that it reads, so it needs the full list first |
| `scripts/star-history-chart.py` | `S9454` 1 | Each `append` adds one element of the picture, in the order of the drawing |
| `tests/infrastructure/nightly/test_nightly_run.py` | `S5778` 1 | The wait must be inside the time limit that the test checks |

### Q-17

Delete five unused display functions.

- **Place:** `atlas/display.py`: `separator` (line 104), `phase_label` (109), `warn` (128), `progress_bar` (134) and `progress_done` (144).
- **Problem:** `git grep -nw "<name>"` over all tracked files finds only the definition of `phase_label`, `progress_bar` and `progress_done`.
  The names `separator` and `warn` are common words. No Python file imports these two from `atlas.display`, and `git grep -nE "display\.(warn|separator)"` finds nothing.
- **Change:** Delete them.
- **Risk:** Low.
- **Gain:** Less code in a module that most commands import.
- **Result:** Done. Eight functions are deleted: `separator`, `phase_label`, `warn`, `progress_bar`, `progress_done`, `info`, `success` and `error`.
  The last three were not in this entry. They also had no caller. The helpers and the constants that only these functions used are deleted too.

### Q-18

Correct the issue texts with old facts.

- **Place:** [#267](https://github.com/inferstep/ATLAS/issues/267), [#976](https://github.com/inferstep/ATLAS/issues/976), [#977](https://github.com/inferstep/ATLAS/issues/977),
  [#978](https://github.com/inferstep/ATLAS/issues/978), [#979](https://github.com/inferstep/ATLAS/issues/979), [#981](https://github.com/inferstep/ATLAS/issues/981) and [#445](https://github.com/inferstep/ATLAS/issues/445).
- **Problem:** #267 names the deleted `geometric-lens`. #976 and #977 name 42 and 73 functions, but 29 stay in total. #978 says 526 findings, but 297 stay. #979 says 13 alerts, but CodeQL has 7.
  #981 says that shell has no size limit, but `code_health.py` now has one. #445 has a list of 2026-10-19.
- **Change:** Write the numbers of the update commit in the issues. Find out why the weekly list of #445 stopped.
- **Risk:** None.
- **Gain:** A contributor who takes an issue starts from true numbers.
- **Result:** Done. The six issues have the numbers of 2027-01-02 with their commit. The link to the gates page in
  [#442](https://github.com/inferstep/ATLAS/issues/442) opens again.
- **Why the weekly list stopped:** GitHub starts the weekly job from the workflow file on `main`. That file installs Go 1.26.6.
  Since the run of 2026-10-26, `dev` needs a newer Go version, so `go vet` fails and the job stops before it writes the issue.
  The workflow file on `dev` has the correct version. A run by hand on `dev` passed on 2027-01-02
  ([run 53277086637](https://github.com/inferstep/ATLAS/actions/runs/53277086637)) and wrote a new list in #445.
  The repair on `main` comes with the release. Until then, each run on the schedule fails.

### Q-19

Closed. This entry asked for no work on the mechanisms that leave with GF-1614.

- **Reason:** The mechanisms and their code are deleted, with the packages `ledger`, `compiler` and `relevance`. No work is left.
- **Pull requests:** [#1979](https://github.com/inferstep/ATLAS/pull/1979), [#1982](https://github.com/inferstep/ATLAS/pull/1982), [#1984](https://github.com/inferstep/ATLAS/pull/1984),
  [#1987](https://github.com/inferstep/ATLAS/pull/1987), [#1990](https://github.com/inferstep/ATLAS/pull/1990) and [#1993](https://github.com/inferstep/ATLAS/pull/1993).

### Q-20

No work on the checked facts before GF-731 has its answer.

- **Place:** `CheckedState` and `FailedChecks` in `services/proxy/internal/verifier/` (11 functions in `checked.go` and `success.go` that no program reaches),
  with the 89 functions of `services/proxy/internal/shellcmd/` that stay for them and their tests (entry Q-04).
- **Problem:** The question of the turn verifier is open. Registered counts use both functions
  ([evidence-chain.md](evidence-chain.md), [candidate-path-v1.md](candidate-path-v1.md)).
- **Change:** None before the answer. Then the endpoint uses them, or they leave.
- **Risk:** Early work can be lost, and an early deletion can remove a part that the turn verifier needs.
- **Gain:** No lost work.

The other parts of this entry have their answer. The V3 stages left with [#1993](https://github.com/inferstep/ATLAS/pull/1993).
`SaveEngineRequests` and the steering vector stay ([pipeline-inventory.md](pipeline-inventory.md#the-parts-that-stay-off)).

## Keep list

These things look like a finding, but they stay.

| Keep | Reason |
|---|---|
| The V3 service | The decision of 2026-11-11 (entry [Q-02](#q-02)) |
| The files with a published SHA-256 | A change breaks the match ([the list](#files-with-a-published-sha-256)) |
| Registrations and result pages | They are the evidence of a result ([registered-artifacts.md](registered-artifacts.md)) |
| `atlas/redact.py` and `services/v3-service/private_values.py`, two copies of one filter | A contract test holds the copies equal ([the reason](#examined-nothing-found)) |
| `SaveEngineRequests` | A debug switch ([pipeline-inventory.md](pipeline-inventory.md#the-parts-that-stay-off)) |
| The steering vector | A setting of the engine ([pipeline-inventory.md](pipeline-inventory.md#the-parts-that-stay-off)) |
| `CheckedState` and `FailedChecks` with the functions that they need | They stay until GF-731 has its answer (entry [Q-20](#q-20)) |

## Examined, nothing found

- **Architecture:** Both import checks pass. `clients/tui` and `clients/harness` have no function that no program reaches.
- **Links:** No relative link in a Markdown page is broken.
- **Translated pages:** The pages in `docs/lang/` do not name a deleted service.
- **Copies that are correct:** `atlas/redact.py` and `services/v3-service/private_values.py` hold the same filter. A contract test holds them equal, because the service builds alone.
- **Files that only look unused:** `deploy/k3s/*.yaml.tmpl`, `tests/validate_tests.py`, `docs/assets/demo_prompts.json` and `scripts/star-history-chart.py` have a user.
- **New security problem:** None found. This audit was no security review.

## Measures that were not made

- Coverage of `scripts/research`: the coverage report leaves out the folder (entry Q-07).
- Coverage of the TypeScript and Kotlin extensions: no run on the audit commit has it.
- The time that a new contributor needs for the first steps: nobody did them on a clean computer for this audit.
- The install commands of `README.md`: this audit did not run them. The install matrix of CI passed on the audit commit.
