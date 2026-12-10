# Gate G1 of the 4.0 plan, December 2026

**Result: Gate G1 passes on `dev` at `a5c8f298` (D), on 2026-12-10.** All six lines of the gate are true.
Gate G0 gave NO DIFFERENCE ([#1308](https://github.com/inferstep/ATLAS/pull/1308)). So Phase 2 can start.

The gate is in Part 8, section 8.2, Phase 1, of the 4.0 plan. The plan files are not in the repository.
This page cites the plan by part and section only.
Issue: [#1132](https://github.com/inferstep/ATLAS/issues/1132). Epic: [#1087](https://github.com/inferstep/ATLAS/issues/1087).

D is `a5c8f298650714f4c96231c1647ba5da2e6d67a7`, the newest `dev` commit on 2026-12-10 (committed at 04:56 UTC).
Each check run on D finished before this page was written.
Each section below gives the gate line in our own words, the result, the evidence and the command with a summary of its output.

## Line 1: the refactor steps are merged, and CI is green with the same required checks

**The line.** Steps 0, 2, 3 and 4 of Part 6, section 6.6 are merged into `dev`.
CI is green, and the branch rule of `dev` holds the new name of each check that got a new name.

**Result: true.**

| Step of Part 6, section 6.6 | Pull request | Merged |
|---|---|---|
| 0: record the baseline | [#1105](https://github.com/inferstep/ATLAS/pull/1105) | 2026-11-30 |
| 2: delete the observe-only feasibility code | [#1106](https://github.com/inferstep/ATLAS/pull/1106) | 2026-11-30 |
| 3: move the loop into one package | [#1119](https://github.com/inferstep/ATLAS/pull/1119) | 2026-12-01 |
| 4: extract the leaf code (event stream) | [#1121](https://github.com/inferstep/ATLAS/pull/1121) | 2026-12-01 |
| 4: extract the leaf code (staging contract) | [#1215](https://github.com/inferstep/ATLAS/pull/1215) | 2026-12-01 |
| 4: extract the leaf code (tier classifier) | [#1219](https://github.com/inferstep/ATLAS/pull/1219) | 2026-12-01 |

The issues of the steps are closed: #1094, #1095, #1096 and #1097.

**The required checks.** This command lists the required checks of the branch rule of `dev`:

```bash
gh api repos/inferstep/ATLAS/rules/branches/dev \
  --jq '.[]|select(.type=="required_status_checks")|.parameters.required_status_checks[].context' | sort
```

The command printed 35 names. The [Checks table](../../project/baseline-4.0.md#checks) of the baseline has 35 rows with `yes`.
The two lists are the same, name for name. No required check got a new name, so no new name is missing from the rule.

**The check runs on D.** This command lists the check runs on D:

```bash
gh api repos/inferstep/ATLAS/commits/a5c8f298650714f4c96231c1647ba5da2e6d67a7/check-runs --paginate \
  --jq '.check_runs[]|[.name,.status,.conclusion]|@tsv'
```

The command printed 68 runs. All 68 have the status `completed`. 64 runs have `success` and 4 runs have `skipped`:
`alias image tag`, `PR build check`, `coverage upload` and `test results upload`. None of the 4 is a required check.
Each of the 35 required checks has at least one run on D, and each of its runs has `success`.

## Line 2: the paper check has a written result

**The line.** The paper check of Part 6, section 6.6 has a written result.

**Result: true.**

- The record: [Which facts survive in the last work request?](transcript-fact-paper-check.md), merged by [#1267](https://github.com/inferstep/ATLAS/pull/1267) on 2026-12-04.
- The issue [#1098](https://github.com/inferstep/ATLAS/issues/1098) is closed.
- The result: 12 of the 15 exit rows get `yes`. A row gets `yes` when the last work request holds its facts in at least 10 of 20 sessions.
- The consequence by Part 6, section 6.6: 12 is 8 or more, so the transcript gates stay candidates for release 4.1.
  The paper check does not block release 4.0.

The command: `grep -n '12 of 15' docs/reports/4.0/transcript-fact-paper-check.md`. It prints the bold result line of the record.

## Line 3: the default image runs stock llama.cpp and passes the conformance suite; E-1 has a result

**The line.** The default image builds llama.cpp without the hidden-state patch, and it passes the engine conformance suite.
Experiment E-1 has a written result: a new llama.cpp pin, or the pin of today with its named defect.

**Result: true.**

**Stock build.** [#1108](https://github.com/inferstep/ATLAS/pull/1108) made the default build stock.
On D, `services/inference/Dockerfile.v31` has `ARG HIDDEN_STATES_PATCH=0`.
Its patch step runs `git apply` only when the value is `1` (the research build).
`Dockerfile.rocm` and `Dockerfile.vulkan` apply no patch.

**Pin and launch setting.** [#1307](https://github.com/inferstep/ATLAS/pull/1307) moved the pin to llama.cpp v1.1.1.
On D, each of the three Dockerfiles has `LLAMA_CPP_REV=1579b02545274244eb159d204218d8dfab37baf0`.
[#1299](https://github.com/inferstep/ATLAS/pull/1299) set `--ctx-checkpoints 8`.
On D, the engine start lines in `services/inference/entrypoint-v3.1.sh` and `scripts/install/atlas-llama-macos.sh` have `--ctx-checkpoints 8`.

The command:

```bash
grep -n -E 'HIDDEN_STATES_PATCH|LLAMA_CPP_REV=|git apply' \
  services/inference/Dockerfile.v31 services/inference/Dockerfile.rocm services/inference/Dockerfile.vulkan
grep -n -- '--ctx-checkpoints' services/inference/entrypoint-v3.1.sh scripts/install/atlas-llama-macos.sh
```

The output has the pin in the three files, the argument and the two `git apply` lines only in `Dockerfile.v31`, and the value 8 in both start lines.

**Conformance on the image of `dev`.** The newest nightly run on the development server started on 2026-12-09 at 08:00 UTC.

| Item | Value |
|---|---|
| Report folder | `20261209T080009Z` of the nightly reports |
| Tested `dev` commit | `ec5866b3d83b50aa1fe1f64f876084a4fdfe4637`. It holds #1108, #1299 and #1307. |
| Engine image | `ghcr.io/inferstep/atlas-llama:dev`, digest `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Test result | 36 tests, 0 failures, 0 errors, 0 skipped. Status `server/nightly`: `success`. |

The six tests of `tests/infrastructure/test_engine_conformance.py` are in the 36, and each one passed:
`test_chat_tool_call`, `test_streamed_chat_tool_call`, `test_context_per_slot`, `test_tokenize`,
`test_prompt_reuse_on_one_slot` and `test_first_token_logprobs`.
This page reads only the files `tests.xml` and `report.json` of that folder.
The runs of 2026-12-07 and 2026-12-08 also passed.

The record of the suite: [Stock llama.cpp conformance](engine-conformance.md), with [#1307](https://github.com/inferstep/ATLAS/pull/1307).

**E-1.** The record: [E-1 engine version decision](experiment-e1-llama-pin.md).
The decision of 2026-12-06: move to llama.cpp v1.1.1 (`1579b025`).
With `--ctx-checkpoints 8`, v1.1.1 passed the six conformance tests and the replay inside the 10 GiB memory limit.

The issue [#1099](https://github.com/inferstep/ATLAS/issues/1099) is still open. Its done-when lines are the same as this gate line, so the pull request of this page closes it.

## Line 4: the replay of the text check has its result

**The line.** The replay of the text check for the loop detector has a written result.

**Result: true.**

- The record: [The replay of the text check for the loop detector](loop-text-check-replay.md), merged by [#1233](https://github.com/inferstep/ATLAS/pull/1233) on 2026-12-02.
- The result: on the test runs, the check finds 24 of 26 loops, with 7 false alarms in 1,023 streams (0.68 %).
  It fires a median of 169 tokens after the start of a loop. The detector of that time cut after a median of 667 tokens.
  On the 215 test streams with a new text, the false-alarm rate is 2.36 %, which is above 1 %. The record names this limit.
- The issue [#1100](https://github.com/inferstep/ATLAS/issues/1100) is closed.

The command: `gh api repos/inferstep/ATLAS/issues/1100 --jq .state`. It prints `closed`.

## Line 5: the code-health exception lists are empty for the kept code

**The line.** The exception lists of the code-health limits (`.github/code-health-baseline.json`) have no entry for the code that release 4.0 keeps.

**Result: true.**

**Kept code.** Kept code is each path that matches the first pattern and does not match the second pattern:

- In: `services/v3-service/`, `services/sandbox/`, `tests/v3-service/`, `tests/atlas/`, `atlas/` and `services/proxy/internal/`.
- Out: `atlas/commands/lens.py`, `services/proxy/internal/app/` and `services/proxy/internal/workspacefs/`.

The plan of board item GF-269 set this filter. The pull request [#1273](https://github.com/inferstep/ATLAS/pull/1273) closed [#1101](https://github.com/inferstep/ATLAS/issues/1101) and lists each group of entries that stays.

| Path that is not kept code | Reason | Source |
|---|---|---|
| `services/proxy/internal/app/` | The 3.x agent loop. It gets security fixes only, and a later series deletes it. A split there is lost work. | ADR 0015; Part 6, section 6.6, step 3 |
| `services/proxy/internal/workspacefs/` | Class CLIENT-ONLY: only the 3.x agent loop reads the disk through it. The endpoint must not import it. | Part 6, sections 6.2, 6.4 and 6.5 |
| `atlas/commands/lens.py`, `services/geometric-lens/` | The Geometric Lens leaves release 4.0. | ADR 0014; Part 4, section 4.1 |
| `clients/tui/` | The terminal interface is an optional client, not a service of the endpoint. Its entries stay under [#976](https://github.com/inferstep/ATLAS/issues/976) and [#977](https://github.com/inferstep/ATLAS/issues/977). | ADR 0023; Part 2a |
| `scripts/` and the other folders of `tests/` | Repository scripts and CI tests are not services. Their entries stay under #976 and #977. | Part 8, section 8.8, row 1.10 |

**The gate command:**

```bash
jq -r '(.functions,.files,.cognitive,.cyclomatic)|keys[]' .github/code-health-baseline.json \
  | grep -E '^(services/v3-service/|services/sandbox/|tests/v3-service/|tests/atlas/|atlas/|services/proxy/internal/)' \
  | grep -v -E '^(atlas/commands/lens\.py|services/proxy/internal/app/|services/proxy/internal/workspacefs/)'
```

On D, the command prints nothing.

**The live check.** On D, `python3 scripts/ci/code_health.py` printed:

```text
code health ok: no new, grown or stale items (4 functions and 0 files on the size baseline, 115 cognitive and 40 cyclomatic)
```

A run of `python3 scripts/ci/code_health.py --update` in a copy of D wrote a baseline equal to the baseline of D.
So the live code adds no entry, for kept code or for other code.

## Line 6: the comment period of ADR 0013 is complete

**The line.** The comment period of ADR 0013 (ATLAS is an endpoint) is complete.

**Result: true.**

- Isaac wrote on [#1104](https://github.com/inferstep/ATLAS/issues/1104#issuecomment-7537146204) on 2026-12-09:
  the comment period ran for 7 days, to 7 December, and nobody asked for a change.
- [#1321](https://github.com/inferstep/ATLAS/pull/1321) accepted the record after Gate G0.
  The status line of [ADR 0013](../../adr/0013-atlas-is-an-endpoint.md) on D is:

  ```text
  Status: Accepted 2026-12. RFC: #1104
  ```

- The request issues #1104 and #1221 to #1231 are still open.
  A separate board item posts the decision on each issue and closes or changes it, by `.github/GOVERNANCE.md`.
- The gate does not wait for these issues. The gate line needs only the end of the comment period, and that end is on record.
  The close of the issues adds no evidence, and a wait would delay Phase 2.

The command: `grep -n '^Status' docs/adr/0013-*.md`. It prints the status line above.

## Decisions since the plan

Each decision below changed the evidence from the text of the plan. The factory made each one by Part 8, section 8.9.

| Decision | Effect on the evidence | Link |
|---|---|---|
| The written results go into `docs/reports/4.0/`. The plan folder is not on `dev`. | Each record of this page is in this folder, and each record cites the plan by part and section. | [Isaac on #1099](https://github.com/inferstep/ATLAS/issues/1099#issuecomment-7328529600) |
| E-1 first kept the old pin. Then a test found the cause: `--ctx-checkpoints 0`. E-1 then moved the pin to v1.1.1. | The pin of line 3 is v1.1.1, not the pin of the plan's time. | [#1280](https://github.com/inferstep/ATLAS/pull/1280), [#1296](https://github.com/inferstep/ATLAS/pull/1296), [#1307](https://github.com/inferstep/ATLAS/pull/1307) |
| The engine keeps eight context checkpoints for each slot. | The prompt reuse test of the conformance suite passes. | [#1299](https://github.com/inferstep/ATLAS/pull/1299) |
| The paper check counts a row as `yes` when it passes in at least 10 of 20 sessions. | The plan gave no count of sessions for each row. The record fixed 10 of 20 before the first count, and line 2 rests on it. | [#1267](https://github.com/inferstep/ATLAS/pull/1267) |
| Kept code is the path filter of line 5. | The loop package, the lens, the terminal interface and the scripts keep their entries. | [#1273](https://github.com/inferstep/ATLAS/pull/1273) |
| The gate does not wait for the close of the request issues (Part 8, section 8.9, rule 3). | Line 6 rests on the end of the comment period and on the Accepted status. | [#1104](https://github.com/inferstep/ATLAS/issues/1104#issuecomment-7537146204), [#1321](https://github.com/inferstep/ATLAS/pull/1321) |

## Verdict and next step

**Gate G1 passes.** All six lines are true on D.
Gate G0 gave NO DIFFERENCE ([#1308](https://github.com/inferstep/ATLAS/pull/1308), [the record](../p0-5-first-round.md)).
Phase 2 needs Gate G0 and Gate G1, so Phase 2 can start.

The next step is the work of Phase 2 in Part 8, section 8.8, from row 2.0 on.
