# Repository quality before the cleanup

This page records the quality of the repository before the cleanup of release 4.0. It has two results:
the [before measures](#before-measures) and the [cleanup list](#cleanup-list).

| | |
|---|---|
| Date | 2026-12-30 |
| Audit commit | `965eb16dbc6c5d376699e2ca3725e84e31b5c306` on `dev` |
| Workstream | [#1772](https://github.com/inferstep/ATLAS/issues/1772) |

- All measures of the repository are from the audit commit. This page itself is newer, so no count contains it.
- This is the early, read-only part of the audit. It changes no code, no test, no script and no setting.
- The cleanup waits for Gate G3 ([#1199](https://github.com/inferstep/ATLAS/issues/1199)). A short update of this page follows after that gate.
- This page cites the 4.0 plan by part and section only. The plan files are not in the repository.

## Terms

| Term | Meaning |
|---|---|
| GF-1333 | The board item that updates this page after Gate G3. |
| GF-1334 | The board item that cleans the product code and its tests: `services/`, `atlas/` and `clients/`. |
| GF-1335 | The board item that cleans the research and CI scripts, their tests, the documents, the repository organization, the developer experience and the public presentation. |
| GF-1336 | The board item that repeats the measures after the cleanup and compares them. |
| GF-1614 | The board item that removes the mechanisms that did not show a gain. It is not GitHub number 1614. |
| CI | Continuous integration: the checks that GitHub runs for a change. |
| V3 | The service `services/v3-service`, which repairs a file after a failed test. |
| TUI | The terminal interface in `clients/tui`. |
| SHA-256 | A fingerprint of the exact bytes of a file. |
| Cognitive complexity | A score for how hard a function is to follow. The limit of the repository is 15. |
| Cyclomatic complexity | A count of the paths through a function. The limit of the repository is 15. |
| Code smell | The name that SonarQube Cloud gives to a maintainability finding. |

## Assumptions

Nobody confirmed these two facts. The texts of the board items GF-1333, GF-1334 and GF-1335 were not readable for this audit.

1. The place of this page is `docs/reports/4.0/`, beside the other reports of release 4.0.
2. The division between GF-1334 and GF-1335 is the division in the table above.

## Existing work

This audit uses the results below and does not repeat them. When an issue owns a finding, the cleanup entry links the issue.

| Work | Date or commit | What this page takes from it |
|---|---|---|
| [gates.md, "Baselines on `dev`"](../../project/gates.md#baselines-on-dev) | 2026-10-06, `a413df4` | The names of the measures. The old values stay there |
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

## Before measures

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

The 11 packages are test tools and check tools: `conformance`, `conformance/managed`, `conformance/observe`, `endpoint/chatclient`,
`endpoint/clientsmoke`, `endpoint/clientsmoke/smokeserve`, `endpoint/maskingscreen`, `endpoint/streamfault`,
`endpoint/streamfault/serve`, `gates/gatestest` and `modulerules`. They are not dead code.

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
Thus a cleanup must not change these 37 files. The command leaves out 20 empty `__init__.py` files, which match the SHA-256 of an empty file by chance.

- `LICENSE`
- `docs/reports/4.0/data/`: `second-change-collaboration-counts.json`, `second-change-integrated-round-counts.json`,
  `second-change-integrated-round-power.json`, `second-change-replay-power.json`, `second-change-replay-selection.json`
- `scripts/eval/`: `driver.py`, `experiment_e1.py`, `grading.py`, `phase0.py`, `phase0_compare.py`, `phase0_relay.py`, `report.py`, `run_context.py`, `suite.py`
- `scripts/research/`: `client_fact_rules.py`, `client_results.py`, `context_method_loss_classes.py`, `evidence_chain_count.py`,
  `evidence_chain_early_check.py`, `evidence_chain_loss_classes.py`, `evidence_chain_round.py`, `level_1_against_bare.py`, `masking_replay.py`,
  `masking_screen.py`, `python_write_replay.py`, `reasoning_loop_fit.py`, `region_text_replay.py`, `repaired_index_replay.py`,
  `second_change_collaboration.py`, `second_change_replay.py`, `second_change_replies.py`, `small_parts_count.py`, `small_parts_loss_classes.py`,
  `status_line_history.py`
- `services/proxy/internal/gates/testdata/`: `cases.json`, `phase0.txt`

A registration can also name a script by its commit, without a SHA-256. Before a change to any other file in `scripts/eval` or `scripts/research`,
search its name in `docs/reports`. Treat a script that a registration names as "experiment".

## Cleanup list

The order is the value: the first entry removes the most code or the largest risk. An entry says what to do. This page does none of it.

- **Leaves**: the code leaves with GF-1614. "Yes" means: no cleanup, because the code leaves. "Possibly" means: wait for Isaac's decision.
- **Can change**: the entry can change the behaviour or the content of the release, a registered experiment, both or neither ("no").

| ID | Entry | Item | Leaves | Can change |
|---|---|---|---|---|
| [Q-01](#q-01) | Delete the sandbox of release 3.x | GF-1334 | no | both |
| [Q-02](#q-02) | Delete the V3 routes that nothing calls | GF-1334 | no | release |
| [Q-03](#q-03) | Delete the task contract and the task tier | GF-1334 | no | release |
| [Q-04](#q-04) | Delete the unused shell command code | GF-1334 | no | release |
| [Q-05](#q-05) | Delete the unused types and functions of the old agent loop | GF-1334 | no | release |
| [Q-06](#q-06) | Mark a change to the endpoint as high risk | GF-1335 | no | no |
| [Q-07](#q-07) | Show the research scripts in the coverage report | GF-1335 | no | no |
| [Q-08](#q-08) | Delete four scripts that nothing uses | GF-1335 | no | no |
| [Q-09](#q-09) | Split the rules from the old records in `gates.md` | GF-1335 | no | no |
| [Q-10](#q-10) | Give the 146 report pages an index | GF-1335 | no | no |
| [Q-11](#q-11) | Correct the API page for the V3 routes | GF-1335 | no | no |
| [Q-12](#q-12) | Make `README.md` show release 4.0 | GF-1335 | no | no |
| [Q-13](#q-13) | Give a new contributor a short check first | GF-1335 | no | no |
| [Q-14](#q-14) | Split two install functions over 100 lines | GF-1335 | no | release |
| [Q-15](#q-15) | Reduce the parameters of three endpoint functions | GF-1334 | no | release |
| [Q-16](#q-16) | Finish the findings that an issue already owns | both | no | both |
| [Q-17](#q-17) | Delete five unused display functions | GF-1334 | no | no |
| [Q-18](#q-18) | Correct the issue texts with old facts | GF-1335 | no | no |
| [Q-19](#q-19) | No work on the mechanisms that leave | GF-1334 | yes | both |
| [Q-20](#q-20) | No work on four parts before Isaac's decision | GF-1334, GF-1335 | possibly | both |

### Q-01

Delete the sandbox of release 3.x.

- **Place:** `services/sandbox/` (5,562 lines) and `tests/infrastructure/sandbox/` (2,901 lines).
- **Problem:** No install runs this service. CI still builds, scans and publishes its image, and a required job tests it for 142 seconds.
  [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) already decides the deletion.
- **Change:** Do step 6 of the [migration](scratch-sandbox-review.md). The search for an open issue that owns step 6 found none.
- **Risk:** The evaluation builds its grader image from this folder ([scripts/eval/README.md](../../../scripts/eval/README.md)). It needs an image of its own first.
  The pinned images of registered protocols stay. Isaac must first remove "sandbox tests (containerized)" from the required checks.
- **Gain:** 8,463 fewer lines, nothing more to build and publish for this service, and no finding of the rule `python:S8415` (16 now).

### Q-02

Delete the V3 routes that nothing calls.

- **Place:** `do_POST` in `services/v3-service/main.py`: `/v3/plan` and the routes `structural_edit`, `cyclomatic_complexity`, `symbol_index`, `outline`,
  `structural_check`, `embedded_script_check` and `orphaned_symbols` below `/internal/`.
- **Problem:** No program calls these eight routes. For each route, `git grep -l "<route>" -- ':!services/v3-service'` finds only tests, documents,
  old reports and comments. For `/v3/plan` it also finds `PlanStreaming` in `services/proxy/internal/v3client/client.go`. No program calls that function (entry Q-05).
- **Change:** Delete the routes and the modules that only they use: `planning.py` (658 lines), `embedded_script.py` (704), `edit_checks.py` (302),
  `node_splice.py` (196), `grammars.py` (250) and most of `symbols.py` (1,094). Delete their tests, for example `tests/v3-service/structural_edit/` (1,650 lines).
- **Risk:** `run_steps.py` uses `_failing_function_from_stderr` and `dropped_top_level_names` from `symbols.py`. Keep these two functions and what they call.
  Other files name the modules: the `Dockerfile` of the service, `deploy/compose/docker-compose.override.yml.example`, `.github/atlas-bot.yml`
  and `docs/reference/ARCHITECTURE.md` with its translations. An outside user of the service could call a route: name the deletion in the changelog.
- **Gain:** More than 2,000 fewer lines of product code. The tests of this service are the longest job of CI (251 seconds).
- **Order:** Do this after GF-1614. The only callers of `/internal/parse_check` and `/v3/generate` are the mechanisms SyntaxCheck and EvidenceChain, which leave.
  Then the complete service can be without a caller. Examine that first.

### Q-03

Delete the task contract and the task tier.

- **Place:** `services/proxy/internal/taskcontract/` (907 lines and 96 lines of tests). In `services/proxy/internal/turnpolicy/`: `task_tier.go` (301),
  `intent.go` (180), their tests (356) and `Tier.String` in `tier.go`.
- **Problem:** Only `DeclaredTier` in `task_tier.go` uses the package `taskcontract`, and no program reaches `DeclaredTier`.
  `deadcode ./...` in `services/proxy` lists 27 functions of `taskcontract` and 19 of `turnpolicy`.
  `git grep -l DeclaredTier` finds no workflow, no document and no file outside `services/proxy`.
- **Change:** Delete them. Keep `file_tier.go`: `services/proxy/internal/candidates/request.go` uses `ClassifyFileTier`.
- **Risk:** The Go compiler does not see two uses in Python. `tests/v3-service/pipeline/test_pipeline_telemetry.py` line 394 fails if the folder has no Go file.
  A comment in `services/v3-service/adapters.py` line 709 names `obligation_kinds.go`. Change both.
- **Gain:** About 1,800 fewer lines and one package less to read.

### Q-04

Delete the unused shell command code.

- **Place:** `services/proxy/internal/shellcmd/`, 30 functions: all 7 of `destructive.go` (184 lines), 22 of `shell_wrapper.go`
  and `CommandEvidenceKind.String` in `command_evidence.go`.
- **Problem:** `deadcode ./...` lists them, and no kept code calls them. They come from the guards of the deleted agent loop.
- **Change:** Delete the 30 functions and the tests that test only them. Do not delete the 19 other functions of `command_evidence.go` that `deadcode` lists.
  `CheckedState` in `services/proxy/internal/verifier/checked.go` uses them: line 121 calls `RunnerEntries`. They are part of entry Q-20.
- **Risk:** `candidates`, `verifier` and `ledger` use other functions of the package. Do this after GF-1614, because the package then loses the user `ledger`.
  More functions can become unused then, so run `deadcode` again.
- **Gain:** 30 fewer functions in code that reads the commands of a user.

### Q-05

Delete the unused types and functions of the old agent loop.

- **Place:** `services/proxy/internal/wire/`: `staging.go` (395 lines, and 475 lines of tests), `tool_classification.go`, `execution_outcome.go`, `messages.go`
  and `v3.go`, 30 functions together. `services/proxy/internal/logsafe/logsafe.go`: 6 functions. `services/proxy/internal/v3client/client.go`: 4 functions,
  `PlanStreaming` and `GenerateStreaming` among them.
- **Problem:** `deadcode ./...` lists them. Some comments still describe the agent loop as present: `internal/events/events.go` lines 5, 92 and 144,
  `internal/v3client/client.go` line 238, `internal/wire/messages.go` lines 41, 82, 101 and 280, `services/v3-service/planning.py` lines 163 and 514,
  `services/inference/entrypoint-v3.1.sh` line 182.
- **Change:** Delete the functions and correct the comments that stay.
- **Risk:** `wire` holds types that a program reads or writes as JSON. `deadcode` finds functions, not types. Search the name of each type before its deletion.
  The tests `test_pipeline_telemetry.py`, `test_event_contract.py` and `test_private_value_filtering.py` name these packages: run them.
- **Gain:** 40 fewer functions, and no comment that sends a reader to deleted code.

### Q-06

Mark a change to the endpoint as high risk.

- **Place:** `core_paths` in `.github/atlas-bot.yml`, and `tests/infrastructure/pipeline/test_pr_labels.py` line 200.
- **Problem:** The list gives the label `risk:high` to a pull request. It names `turnpolicy` as "the agent loop" and six files of the unused sandbox.
  It does not name `services/proxy/internal/endpoint/`, which is the core of release 4.0.
- **Change:** Name the packages of the endpoint. Remove the sandbox files with entry Q-01. Change the test and the text of `area/proxy` in `scripts/setup/labels.sh` line 41.
  Remove the scope `lens` of a deleted service in `.github/CONTRIBUTING.md` line 170 and `.github/workflows/pr-title.yml` line 58.
- **Risk:** More pull requests get the label, so a reviewer gets more work.
- **Gain:** The label shows the changes that can break the product.

### Q-07

Show the research scripts in the coverage report.

- **Place:** `[tool.coverage.run]` and `[tool.coverage.report]` in `pyproject.toml`.
- **Problem:** The comment says that a file without a test counts at 0 %. That is not true for `scripts/research` (44 files) and almost all of `scripts/eval` (26 files).
  These folders have no `__init__.py`, and the report leaves out such folders by default. Thus the 83.2 % is the coverage of a smaller set of files.
  Also, no test names 29 of the 70 scripts (command R2).
- **Change:** Set `include_namespace_packages = true` in the report section. A trial on the audit commit listed 114 files below `scripts` with the setting and 10 files without it.
- **Risk:** The published coverage falls, but no test became worse. Say so in the pull request. Do not change a script with a published SHA-256 to raise the number.
- **Gain:** The number is true, and it shows which measuring scripts have no test.

### Q-08

Delete four scripts that nothing uses.

- **Place:** `scripts/eval/novel-baseline.py` (174 lines), `scripts/eval/novel_tasks.py` (495), `scripts/fixtures/snake_app.py` (200) and `scripts/code_quality.py` (296).
- **Problem:** `git grep -l "<name>"` over all tracked files finds no user. Only `novel-baseline.py` and the baseline of the size check name `novel_tasks`.
  Only the changelog, one report and the script itself name `code_quality`.
- **Change:** Delete the four files, and the two rows of `novel_tasks.py` in `.github/code-health-baseline.json`.
- **Risk:** Low. No report uses their results by name, and none has a published SHA-256. Ask Isaac if someone starts one by hand.
- **Gain:** 1,165 fewer lines, and two fewer functions over the complexity limit ([#976](https://github.com/inferstep/ATLAS/issues/976)).

### Q-09

Split the rules from the old records in `gates.md`.

- **Place:** `docs/project/gates.md` (1,562 lines): "Baselines on `dev`", "What the checks found so far" and "Required now (36)".
- **Problem:** The page mixes rules of today with records of October 2026. It has "Required (34)" and "Required now (36)". The second list still has a check of the
  deleted `geometric-lens`. The page promises a review in "mid-November", which is past.
- **Change:** Move the dated records to `docs/reports/`. Keep the rules and one present list. Let the baselines point to this page.
- **Risk:** The pinned issue [#442](https://github.com/inferstep/ATLAS/issues/442) and `tests/contracts/docs/test_gates_page_rules.py` use the page. Keep its path and the heading of the rules.
- **Gain:** A contributor finds one list of the required checks.

### Q-10

Give the 146 report pages an index.

- **Place:** `docs/README.md` and `docs/reports/4.0/`.
- **Problem:** No page lists the reports of release 4.0. At the audit commit, `git grep -l public-benchmark-suite` finds no link to `docs/reports/4.0/public-benchmark-suite.md`. `docs/README.md` says "records 0001-0027" (line 72)
  and "decisions 0001 through 0024" (line 166), but the decision records go to 0030.
- **Change:** Add `docs/reports/4.0/README.md` with one line for each report: the question and the result. Remove the last number of the decision records from the text.
- **Risk:** The index can become old. Group it by subject and keep one line for each page.
- **Gain:** A reader finds the evidence for a claim of the release ([#1204](https://github.com/inferstep/ATLAS/issues/1204), [#1208](https://github.com/inferstep/ATLAS/issues/1208)).

### Q-11

Correct the API page for the V3 routes.

- **Place:** `docs/reference/API.md`, the sections from `POST /v3/plan` (line 374) to `POST /internal/embedded_script_check` (line 585).
- **Problem:** The page documents seven of the eight routes of entry Q-02. For the routes below `/internal/`, it describes tools of release 3.x as the callers.
- **Change:** Delete the sections together with the routes.
- **Risk:** None if both changes are in one pull request.
- **Gain:** The page describes only release 4.0 ([#1204](https://github.com/inferstep/ATLAS/issues/1204)).

### Q-12

Make `README.md` show release 4.0.

- **Place:** `README.md`: the image at the top, item 3 of "What ATLAS Does" and the last item of "Known Limitations".
- **Problem:** The image (5.7 MB) shows the deleted agent loop. The V3 Pipeline is one of four main parts, but only a research setting that is off uses it.
  "Compact models sometimes spend agent turns exploring" describes the agent loop.
- **Change:** Show a coding client with the endpoint. Remove the V3 item if GF-1614 removes its last caller. Write the limitation for the endpoint, or delete it.
- **Risk:** `main` shows release 3.x until release 4.0 ships. Change the page with the release.
- **Gain:** A visitor sees the product that they install, and the page loads 5.7 MB less.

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

### Q-14

Split two install functions over 100 lines.

- **Place:** `ensure_repo_and_env` in `scripts/atlas-bootstrap.sh` (114 lines) and `main` in `scripts/install/verify-install.sh` (108 lines).
- **Problem:** They are the only two functions over the limit of 100 lines in [CODE_STYLE.md](../../project/CODE_STYLE.md).
- **Change:** Split each function at its steps. Then remove its row from the baseline.
- **Risk:** Each user runs the installer. Run the install matrix on the change.
- **Gain:** No function over the limit stays ([#981](https://github.com/inferstep/ATLAS/issues/981)).

### Q-15

Reduce the parameters of three endpoint functions.

- **Place:** `forwardSession` and `forwardQueued` in `services/proxy/internal/endpoint/chat.go` (lines 217 and 255), and `serveChecked` in `form_handler.go` (line 14).
- **Problem:** Each function has 8 or more parameters. These functions are the main path of each request. The rule is `go:S107`, and [#978](https://github.com/inferstep/ATLAS/issues/978) owns the finding.
- **Change:** After GF-1614, count the parameters again. If a function still has too many, put the values of one request in one struct.
- **Risk:** This is the path of each request. Run the conformance and switch tests.
- **Gain:** The main path of the product is easier to read.

### Q-16

Finish the findings that an issue already owns. This table only assigns them; the issues have the details.

| Finding at the audit commit | Issue | Item | Can change |
|---|---|---|---|
| 29 functions over cognitive complexity 15: 3 in the TUI, 19 in scripts, 7 in tests | [#976](https://github.com/inferstep/ATLAS/issues/976), [#977](https://github.com/inferstep/ATLAS/issues/977) | GF-1334 for the TUI, GF-1335 for the others | release (TUI), no (others) |
| 347 code smells. Largest rule: `python:S8997`, 56 tests that change global state | [#978](https://github.com/inferstep/ATLAS/issues/978) | the item of the folder | both |
| 10 parameters that a function does not use (`python:S1172`) | [#978](https://github.com/inferstep/ATLAS/issues/978) | GF-1334 | release |
| 11 CodeQL alerts, 8 of them unused imports | [#979](https://github.com/inferstep/ATLAS/issues/979) | the item of the folder | both |
| 9 lint findings in `clients/tui`, 3 of them an unchecked `resp.Body.Close()` in `internal/proxyclient/chat.go` | [#976](https://github.com/inferstep/ATLAS/issues/976) for the 3 on complexity | GF-1334 | release |

- **Place:** The output of the commands in [Code quality](#code-quality) names each file.
- **Problem:** The open findings hide a new one.
- **Change:** Repair each finding, or keep it with a written reason. Do entries Q-01 to Q-05 first, because they delete some of the findings.
- **Risk:** A repair in a script with a published SHA-256 breaks a registration. Keep such a finding with that reason.
- **Gain:** Each new finding is visible.

### Q-17

Delete five unused display functions.

- **Place:** `atlas/display.py`: `separator` (line 104), `phase_label` (109), `warn` (128), `progress_bar` (134) and `progress_done` (144).
- **Problem:** `git grep -nw "<name>"` over all tracked files finds only the definition of `phase_label`, `progress_bar` and `progress_done`.
  The names `separator` and `warn` are common words. No Python file imports these two from `atlas.display`, and `git grep -nE "display\.(warn|separator)"` finds nothing.
- **Change:** Delete them.
- **Risk:** Low.
- **Gain:** Less code in a module that most commands import.

### Q-18

Correct the issue texts with old facts.

- **Place:** [#267](https://github.com/inferstep/ATLAS/issues/267), [#976](https://github.com/inferstep/ATLAS/issues/976), [#977](https://github.com/inferstep/ATLAS/issues/977),
  [#978](https://github.com/inferstep/ATLAS/issues/978), [#979](https://github.com/inferstep/ATLAS/issues/979), [#981](https://github.com/inferstep/ATLAS/issues/981) and [#445](https://github.com/inferstep/ATLAS/issues/445).
- **Problem:** #267 names the deleted `geometric-lens`. #976 and #977 name 42 and 73 functions, but 29 stay in total. #978 says 526 findings, but 347 stay. #979 says 13 alerts, but CodeQL has 11.
  #981 says that shell has no size limit, but `code_health.py` now has one. #445 has a list of 2026-10-19.
- **Change:** Write the numbers of this page in the issues. Find out why the weekly list of #445 stopped.
- **Risk:** None.
- **Gain:** A contributor who takes an issue starts from true numbers.

### Q-19

No work on the mechanisms that leave with GF-1614.

- **Place:** The fields SyntaxCheck, ApplyGate, SessionRuleGate, SessionRowRepair, LoopChecks, MaskingTuned, ShortToolView, SessionRecall, SessionRank, PlanElement,
  SessionScope, CompiledPrompt and EvidenceChain of `ChatCompletions` in `services/proxy/internal/endpoint/chat.go`, and the code behind them.
  This includes `services/proxy/internal/ledger/` (1,599 lines with tests), `compiler/` (901) and `relevance/` (546), if nothing else uses them then.
- **Problem:** They are off in the [pipeline inventory](pipeline-inventory.md).
- **Change:** No cleanup, the code leaves.
- **Risk:** A repair here is lost work, and it can disturb the removal.
- **Gain:** The time goes to code that stays.

### Q-20

No work on four parts before Isaac's decision.

- **Place:** CheckedState and FailedChecks in `services/proxy/internal/verifier/checked.go` (7 functions that no program reaches),
  with the 19 functions of `services/proxy/internal/shellcmd/command_evidence.go` that only they use. SaveEngineRequests in `chat.go`,
  the steering vector with `scripts/research/steering/`, and the V3 stages `pr_cot.py` and `refinement_loop.py` in `services/v3-service/stages/`.
- **Problem:** Nobody decided yet if they leave with GF-1614. Registered counts use CheckedState and FailedChecks
  ([evidence-chain.md](evidence-chain.md), [candidate-path-v1.md](candidate-path-v1.md)).
- **Change:** None before the decision. Then delete them, or examine them in the update of this page.
- **Risk:** Early work can be lost, and an early deletion can remove a part that Isaac wants to keep.
- **Gain:** No lost work.

## Examined, nothing found

- **Architecture:** Both import checks pass. `clients/tui` and `clients/harness` have no function that no program reaches.
- **Links:** No relative link in a Markdown page is broken.
- **Translated pages:** The pages in `docs/lang/` do not name a deleted service.
- **Copies that are correct:** `structured_log.py`, `private_values.py` and `redact.py` exist more than once. Contract tests hold them equal, because each service builds alone.
- **Files that only look unused:** `deploy/k3s/*.yaml.tmpl`, `tests/validate_tests.py`, `docs/assets/demo_prompts.json` and `scripts/star-history-chart.py` have a user.
- **New security problem:** None found. This audit was no security review.

## Measures that were not made

- Coverage of `scripts/research`: the coverage report leaves out the folder (entry Q-07).
- Coverage of the TypeScript and Kotlin extensions: no run on the audit commit has it.
- The time that a new contributor needs for the first steps: nobody did them on a clean computer for this audit.
- The install commands of `README.md`: this audit did not run them. The install matrix of CI passed on the audit commit.
