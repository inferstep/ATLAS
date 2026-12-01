# Part 6: Code, CI and the quality standard

Read [README.md](README.md) first. It defines the terms and the evidence labels.

All numbers in this part are [RECORD] from `research/05-code-inventory.md` (the `dev` branch at commit `fca6942c`, 2026-11-10), unless a label says otherwise.

---

## 6.1 The code of today

| Area | Files (no tests) | Lines |
|---|---|---|
| Proxy (`services/proxy`, Go) | 112 | 50,013 |
| — in one root package `main` | 84 | |
| — in 11 `internal` packages | 28 | |
| Proxy tests | 160 | 72,492 |
| Check table `proxyChecks` | 188 rows in 64 phases | |
| CI workflows | 32 files | 4,170 |

One request to `/v1/agent` is one complete run. 69 of the 84 root files name the shared run state.
The executors of the tools write the same fields that the gates read. This is the main obstacle for the split.

## 6.2 The four classes

Each source file gets one class.

| Class | Meaning | Files | Lines |
|---|---|---|---|
| KEEP | The endpoint uses it as it is. | 106 | 25,126 |
| ADAPT | The endpoint uses it after a change. | 79 | 39,476 |
| CLIENT-ONLY | Only the 3.x agent loop uses it. It moves to the frozen reference client. | 60 | 26,735 |
| DELETE (not after D2: see below the table) | The editor extensions. | 75 | 17,394 |
| INFRA | Build, install, CI, scripts. Changed where needed. | 184 | 44,675 |

Inside the proxy: KEEP 22 files (13 % of the lines), ADAPT 56 files (53 %), CLIENT-ONLY 34 files (34 %).
Of the proxy tests: 16 files stay, 85 change, 59 belong to the reference client.

`research/05-code-inventory.md` has the class of each file.

After decision D2 of 2026-11-17 (section 6.3), the CLIENT-ONLY code of the loop is deleted, not frozen.
The terminal interface and the editor extensions stay, as optional clients of the endpoint (Part 2a).

## 6.3 Decision D2: the reference client and the editor extensions

**The decision: what happens to the 3.x agent loop, the terminal interface and the two editor extensions.**

**State: decided by the owner on 2026-11-17.**

1. The 3.x agent loop is sunset. Release 4.0 is the layer between a client and the model. It is not a CLI and not an agent harness.
2. The loop is deleted, not frozen. The `main` branch of release 4.0 holds no code that the release removed. A user who wants the loop uses a 3.1.x release.
3. The V3 pipeline stays in full. It is the process that makes the output of a turn better.
4. The terminal interface and the two editor extensions stay as an extra part. The first direction was: debug tools for the endpoint. Point 6 replaced it.
   Later work can build on the terminal interface.
5. The proxy becomes much smaller.
6. On the same day, the owner gave the new role of the interfaces (Part 2a, section 2a.1).
   The terminal interface is a debug tool, with a display of the very small test harness. It is a modular part.
   A user can do each task with commands only. The extensions stay mainly as harnesses, with a new design.
7. A second correction of the same day: each interface is a plugin. It is fully separate from the core, and the core does not start it.
   The setup is the commands. The interface work is auxiliary, and it is not deprecated.

**What the author decided below this decision** (the owner can correct each point).

- The time of the deletion is that of option D: one series, after the endpoint passes the acceptance of Phase 2. Until then, `dev` keeps the 3.x path.
- The freeze rule below holds only from Gate G0 to that series.
- The code of the terminal interface and of the extensions that drives the loop leaves in the same series.
- The design of the commands and of the interfaces is Part 2a. Its section 2a.11 has the points that the author decided there.

The definitions, the options and the recommendation below are the record before the decision.

**Definition: the 3.x agent loop.** It is the program inside the ATLAS proxy that does a complete task itself. One request to `/v1/agent` holds the full run.
The loop does these steps, and repeats them until its exit gates accept the end:

1. It builds the prompt.
2. It calls the model.
3. It reads the tool call in the reply.
4. It runs the tool itself on the workspace of the user. It has 16 own tools, its own permissions and its own shell policy.
5. It runs its gates on the result.

In release 4.0, the client does steps 3 and 4 and owns the repeat. ATLAS keeps steps 1, 2 and the gates that need no workspace, one request at a time.
So the loop is the part of ATLAS that release 4.0 does not use.

**Definition: to freeze.** The code stays in the repository. It builds, its tests pass, and a user can start it. Nobody develops it.
The four lines of "The freeze rule for the reference client" below are the exact meaning. The frozen loop with the terminal interface is named the "reference client".
To freeze is not to delete, and it is not to archive: the code still runs.

**What the other items are.** The terminal interface (`atlas-tui`) is the user interface of the loop. The VS Code and JetBrains extensions are two more user interfaces for the same loop.

**What the inventory found.** The loop and its tools are 34 files and 17,031 lines, with 59 test files. The extensions are 73 files and 17,102 lines, with 49 test files and 2 workflows.
The endpoint uses none of this code. In 4.0, an editor reaches ATLAS through any client that speaks Chat Completions.

**Options.**

| Option | Effect |
|---|---|
| A. Freeze the loop and the terminal interface. Delete the extensions. | The demonstration stays. CI for the frozen code runs only when its files change. About 17,000 lines and 2 workflows leave the repository. |
| B. Freeze all three. | Nothing is lost. The extensions stay as code that nobody tests against a live server, and each dependency alert for them still needs work. |
| C. Delete all three. | The smallest repository. ATLAS loses its own demonstration, and the 3.x replay suites lose their subject. |
| D. Option C, in one step with the lens, after the endpoint passes the acceptance of Phase 2. The V3 service is not in this option: it stays (owner decision of 2026-11-11). | No sunset code stays in the tree. No fill in frozen code. Until that step, `dev` keeps the 3.x path and the nightly. The demonstration is then a client with the endpoint. |

**What the lens sunset changes (2026-11-11).** The owner's direction: the lens, its code and each connection are deleted from `dev` and `main`.
The 3.x loop and the V3 service stop without the lens (section 6.11). Option A and option B thus need six code changes in the frozen code, and 7 new replay recordings.
The V3 changes of release 4.0 (Part 4, section 4.3) also change the service that the frozen loop calls. A frozen loop would then need a second copy of V3.
The V3 service is 42 files and 16,381 lines, with 84 test files. The lens service is 58 files and 8,146 lines.

**Recommendation before the decision: D.** It obeys the owner's rule for sunset code with deletions only. Option A costs work in code that release 4.0 does not use, and it makes a loop that no benchmark measured.
The recommendation before 2026-11-11 was A, because the owner said that the terminal interface stays as a demonstration. The decision is thus the owner's.
The deleted code stays in the git history and in the 3.1.x tags.

**After the decision.** Step 1 of section 6.6 is not in the plan: the extension folders stay. The series of section 6.11 deletes the loop.
The freeze rule starts only in part 2 of the hand-over, after Gate G0 gives GO or NO DIFFERENCE (Part 8, section 8.6). Before that, nothing is deleted.

**The freeze rule for the reference client.**

- It gets security fixes only. No capability work, no new tool, no refactor beyond the move.
- It has its own command, its own compose profile and its own CI path filter.
- It is not in the default install.
- The rule ends with the deletion series at the end of Phase 2 (decision D2 of 2026-11-17). Release 4.0 has no frozen code.

## 6.4 The target layout

One Go module with two commands.

The layout below is the state from Gate G0 to the deletion series.
After the series, the parts with the mark "frozen" or "reference client only" are gone (decision D2 of 2026-11-17).

```
services/proxy/
  cmd/
    atlas-endpoint/           /v1/chat/completions, /v1/models, /health, /ready, /events, /version
    atlas-reference-client/   frozen: /v1/agent, /cancel, /v1/permission, /workspace
  internal/
    openai/        request and response types, the stream writer            (new)
    transcript/    messages -> facts                                        (new)
    toolmap/       client profiles: tool classes and result parsers         (new)
    session/       the session store and the reconcile rules                (new)
    turnpolicy/    the kind of the task, the kind of a write, the escalation (from task_tier.go and classifyFileTier)
    relevance/     session index, rank of regions, recall on a miss, classes of targets (new)
    candidates/    the candidate step: make 3, select by p, store; no trial (new, small, GATED)
    verifier/      the turn verifier: checked facts of the ledger, the one-token self-check, p (new, small, GATED)
    ledger/        the task ledger, the state table, the file copies        (from deliverable ledger code)
    compiler/      masking and the compiled prompt                          (new, with existing prompt parts)
    gates/         response gates                                           (from the check table)
    taskcontract/  obligations from the user messages                       (from task intake code)
    modelio/       the engine client                                        (from the model exchange code)
    events/        the request record and the event stream                     (from the server events code)
    wire/, fencing/, logsafe/, shellcmd/, ...   shared leaf packages        (exist)
    agentloop/     the frozen 3.x loop, tools, permissions                  (moved)
    workspacefs/, assetlint/, projectcontext/   disk readers                (reference client only)
  profiles/
    clients/opencode.*        the client profile as data
    models/*                  the model profiles as data
tests/
  conformance/   recorded client requests and expected endpoint behavior    (new)
  replay/        3.x replay suites                                          (reference client only)
```

The plan removes two packages from the inventory's proposal: `lens` and `route`. Part 4 takes the lens out of the request path. The V3 pipeline stays, and the package `candidates` connects it to the endpoint (Part 4, section 4.3).
The package `candidates` of this layout is new and small. It is not the 15 `candidate_*.go` files of release 3.x, which authorize a write through the sandbox.
It makes 3 candidates, and it stores the candidates that are not delivered in the request record. The package `verifier` gives p for each candidate (Part 3c). It runs no trial. If experiment V1 gives no gain, the author gives the numbers to the owner (Part 4, section 4.3, rule 5).
The package `ledger` writes the work state (Part 3a, section 3a.5). No package decides a check, because the model starts each check.
The package `turnpolicy` keeps two rule functions of 3.x: `classifyAgentTier` and `classifyFileTier`. It does not keep `TierMaxTurns`, because the client owns the count of turns.
[Part 3a](3a-turn-flow.md), section 3a.3 has the table of the packages with their sources.

**Name of the frozen package.** The inventory recommends `internal/agentloop`. Pull request #1052 moves the code to `internal/app`.
If #1052 is merged when the owner approves this plan, the name `internal/app` stays. A second move for a name has no value.

## 6.5 The import rule

No package that `cmd/atlas-endpoint` uses can import `agentloop`, `workspacefs`, `assetlint` or `projectcontext`.

A CI job checks this with `go list -deps`. The rule makes rule 1 of the architecture ("the endpoint does not read the workspace") a fact that a machine checks.

A second rule is for the interfaces (Part 2a, section 2a.3). The endpoint and the commands build and pass their tests with the top-level folder `clients/` absent.
A CI job checks this. The rule makes "the interfaces are optional" a fact that a machine checks.

## 6.6 The order of the work

Steps 0, 2, 3 and 4 are refactor. They agree with the direction "refactor and organization first", and they are useful even if Phase 0 stops the endpoint. They are in Phase 1.
The other steps start only when Gate G0 and Gate G1 pass (Part 8).

| Step | Work | Size | Phase | Depends on |
|---|---|---|---|---|
| 0 | Record the baseline: test counts, CI times, the check table. | Small | 1 | — |
| 2 | Delete code that only observes and has no consumer: `candidate_feasibility.go` and its two call sites. | Small | 1 | — |
| 3 | The move of the loop into one package (#982 step 1, pull request #1052). The freeze rule for this package starts after Gate G0. | 296 files moved, no logic change | 1 | — |
| 4 | Extract the leaf code that the endpoint reuses (#265): `task_tier.go`, `server_events.go`, `evidence_staging_contract.go`. | Medium | 1 | 3 |
| — | **The paper check.** See below. | Small | 1 | The captures of Phase 0 |
| 1 | Not in the plan after decision D2 of 2026-11-17: the extensions stay (section 6.3, Part 2a). | — | — | — |
| 7 | Add `openai`, `transcript`, `session` and the new handler, with the conformance tests. Level 0 and Level 1. | Large | 2 | Gate G0, Gate G1 |
| 8 | The second command and the two compose profiles. The endpoint profile has no workspace bind. | Medium | 2 | 7 |
| 9 | The scratch sandbox route takes a files payload. | Small | 2 | 7 |
| 11 | Update `atlas doctor`, `verify-install.sh`, `scripts/ci/verify.py`, the install and the documents. | Medium | 2 | 8 |
| 12 | The reference-client suites go behind path filters. | Small | 2 | 8 |
| 10 | `toolmap`, then Level 2, one GATED mechanism at a time, each with its switch and its measurement. | Large | 3 | 7, the Phase 0 results |
| 6 | Move the three text gates that 4.0 ports into `gates`, each with the first mechanism that uses it. | Small | 3 | 10 |
| 5 | The facts structure between the executors and the gates (#982 step 2). | — | Not in 4.0 | — |

**What changed from the first draft** (`research/07-gap-review.md`, findings 8, 21 and 35).

- Step 4 no longer extracts `lens_identity.go` and `candidate_contract_gate.go`. No code of the endpoint calls them.
- Step 5 is not in 4.0. The facts structure serves the gates that need transcript facts, and those gates are LATER.
  The triage called #982 step 2 wasted work for a loop that 4.0 freezes. Without a consumer in 4.0, the plan agrees.
- Step 6 was a split of the full check table before any consumer existed. Now only the three text gates move, each together with the mechanism that uses it.
- The evaluation scripts are not in step 11. The run harness and the grader are work item 0.0 of Phase 0 (Part 8, section 8.8), because Phase 0 needs them first.

**The paper check** replaces the stop rule of the first draft. That rule ran moved gates on transcripts, but the gates could not run before step 7 existed.
The check: `research/05-code-inventory.md`, section 3 lists 15 exit rows that need transcript facts (9 fully, 6 partly).
For each row, a reviewer reads 20 recorded sessions of the Phase 0 calibration and writes if the needed fact is in the request.
If the fact is there for 8 or more of the 15 rows, the transcript gates stay candidates for 4.1. If not, they leave the plan.
The check does not block release 4.0. Level 1 and the text gates need no transcript fact.

**Pull requests that are open today** (`research/06-issue-triage.md`, section 4): 22 can merge as they are. #1069 and #1046 stop, because 4.0 supersedes them.
#1052 is step 3. #357 does not merge. The plan decides the others in Part 8, section 8.5.

## 6.7 What happens to the run state

| State group of 3.x | In the endpoint |
|---|---|
| Call signatures, repeats, the event order, reply flags | Derived from the transcript on each request. |
| Task tier, the user's task text, literal blocks, the inferred task contract | Derived from the user messages. |
| Plan progress | GATED. Derived if the client has a plan tool. Persisted in the session store. |
| File history, check records, the deliverable ledger, verification flags | Derived in part. The ledger marks what it does not know. |
| Delivery grants | New meaning: a grant is "the endpoint sent this tool call". It is settled when the next request holds a success result for that call. |
| Workspace safety, background work, file hashes, checkpoints | Not in the endpoint. The client owns them. |
| Budgets (gate bounces and others) | Counted inside one request. The repair counter of a turn is kept in the session store for a retry. |

## 6.8 CI

**Today.** 32 workflow files. About 45 job instances run for each pull request that changes the proxy.

**Workflows that must change:** `test.yml`, `build-images.yml`, `codeql.yml`, `container-scan.yml`. `replay.yml` becomes reference-client only.
**Workflows to check:** `install-test.yml`, `checks-ran.yml`, `dev-results*.yml`, `smoke-result.yml`.
**Workflows that go with the extensions:** `jetbrains-plugin.yml`, `vscode-extension.yml`.

**Risk.** The rules of the `dev` branch require checks by their exact names. [RECORD] On 2026-11-10 a change of the branch rule without the matching job rename blocked the merge queue.
Rule for this plan: each job rename changes the branch rule in the same step, and the step is verified on one test pull request before the next.

**Ten new jobs.**

| Job | What it proves |
|---|---|
| Protocol conformance | Recorded requests of real clients get replies in the correct form: stream chunks, `finish_reason`, `usage`, tool-call form. |
| Transcript derivation | For each recorded transcript, the derived facts are equal to a reviewed table. |
| Import boundary | The rule of section 6.5. |
| Interfaces absent | The endpoint and the commands build and pass their tests with the top-level folder `clients/` absent (Part 2a, section 2a.3). |
| Scratch isolation | The endpoint profile has no workspace bind, and the scratch route cannot reach a host path. |
| Client smoke test (nightly) | The real client binary, pinned and newest, completes one task against the endpoint with a fake engine. It is also the drift watch. |
| Switch matrix | The replay and conformance suites pass with each GATED switch on and off. |
| Pipeline connections | The default install starts with a fake engine. One recorded session passes each connection. With each service stopped in turn, the endpoint gives the row of the failure table (section 6.11). |
| Name guard | No file names a deleted part (for example `geometric-lens`, `ATLAS_LENS_URL`, `/internal/lens/`). No code of the endpoint outside the profile files names a client. |
| Verifier flow | With a fake engine: a high p delivers with no model call after the self-check. A low p reaches the next stage in the same request. No log-probabilities gives the event `verifier_off` and candidate 1. With a fake engine at two speeds, the number of model calls is the same. |

**Cost rule.** The reference-client suites run only when files of the reference client change. The endpoint suites must be faster than the suites of today for a proxy change.

## 6.9 The quality standard for release 4.0

The release ships only when each line is true. Part 8 has the gate that checks this list.

**Code.**

1. The CI limits hold for all endpoint code with no exception list: complexity 15 or less, function 100 lines or less, file 1,500 lines or less.
2. The import rule holds.
3. No switch is in the off position in the release configuration. A mechanism is on, or its code is deleted.
   A V3 stage is the exception: no V3 stage is deleted without a decision of the owner (Part 4, section 4.3, rule 5). Experiment V1 sets only its default position.
4. No tool name of any client appears in gate, ledger or compiler code. Tool names are in profile data only.
5. Each text that the model reads (system text, corrective lines, tool descriptions, the completion note) is in one reviewed place (#323).

**Tests.**

6. Each gate has a replay test from recorded sessions and a recorded count of wrong firings.
7. Each rule of the reconcile table (Part 3, section 3.4) has a test: next turn, retry, fork, compaction, new session.
8. Each row of the failure table (Part 3, section 3.16) has a test that causes the failure and checks the behavior.
9. The conformance suite passes for the tier-1 client at the pinned version and at the newest version.
10. A test shows its setup, its action and its expectation in its own body.

**Operation.**

11. The endpoint listens on loopback by default. Each request needs the API key, also on loopback, except `/health`, `/ready` and `/version` (Part 2a, section 2a.5).
12. The session store has owner-only permissions, a retention limit, and a documented way to turn it off and to delete it.
13. Logs hold no prompt text and no code of the user without an explicit debug setting.
14. A release candidate runs for at least 3 days of real use without a blocking defect (#196).
15. The release artifacts are signed (#252, #361).

**Proof.**

16. The proof run of Part 7 is complete, and its report is in the repository.
17. Each claim in the README and the release notes points to a number in that report.

**Documents.**

18. The documents describe 4.0 only. Each document that names 3.2.0 or the old architecture is updated or removed (Part 8, section 8.4).
19. The guide "Use ATLAS with a client" works from an empty machine. The install test runs it.
20. Each record of Part 8, section 8.7 is accepted. ADR 0011 is marked superseded.

## 6.10 Code that leaves

| What | When | Why |
|---|---|---|
| The code of the terminal interface and of the extensions that drives the 3.x loop | The deletion series, after the acceptance of Phase 2 | Decision D2. The interfaces stay, with the design of Part 2a. |
| Observe-only code | Step 2 | No consumer. |
| The hidden-states patch in the default image | Phase 1 | Part 4, section 4.4. |
| The lens: the service, its code, its data and each connection | Phase 2 | Part 4, section 4.1, and section 6.11. It is deleted. |
| The steering vector in the default image | Phase 2, or after experiment S1 | Part 4, section 4.2. |
| The V3 service | Not sunset | Owner decision of 2026-11-11: V3 stays as the pipeline of a turn. Part 4, section 4.3 has the change of its input, of its output and of each stage. |
| Each GATED mechanism that shows no gain | Before the release | Rule 3 of section 6.9. |
| The 3.x agent loop, its tools, its permissions and its replay suites | The deletion series, after the acceptance of Phase 2 | Decision D2 (section 6.3). Release 4.0 has no frozen code. |

Each removal is one pull request with one purpose. A removal never shares a pull request with a behavior change.

**The rule for sunset code** (the owner, 2026-11-11): a sunset part is deleted from `dev` and `main`, with its code and each connection.
No sunset code moves to a side folder. The git history and the release tags keep it.

## 6.11 The pipeline: each connection, each gap and each proof

The owner's direction of 2026-11-11: a sunset part is deleted from `dev` and `main`, with its code and each connection. No sunset code stays in the tree.
The owner also asked how the whole pipeline connects, and for a proof that it works. This section answers both.
The git history and the 3.1.x tags keep each deleted file.

### The pipeline of release 3.x

[RECORD] Code reading at commit `fca6942` of `dev`.

| From | To | The call | What it does |
|---|---|---|---|
| Terminal interface, editor extension | Proxy | `POST /v1/agent` | One request holds the complete run. |
| Proxy | Lens | A check before each request | Without the lens, the request does not start (ADR 0011). |
| Proxy, the loop | Model server | Chat completion | Each model call of the run. |
| Proxy, the loop | Lens | `/internal/lens/score-per-step` | It scores each write and each edit before the tool runs. A low score adds a correction to the next turn. No score ends the run. |
| Proxy, the loop | V3 service | One call for one file write | V3 makes the candidates for the file. A session has a median of 7 such calls. |
| V3 service | Model server | Generation | The probe and each candidate. |
| V3 service | Lens | `/internal/lens/gx-score` | The score sets the number of candidates (`stages/cxgx_gate.py`) and the rank of the candidates (`scoring.py`). No score ends the call with `lens_unavailable`. |
| V3 service | Sandbox | A run of each candidate | The check of each candidate. |
| Lens | Model server | `/embedding` | The hidden states for the score. The flags `--embeddings` and `--pooling none` exist for this call. |
| Proxy | Terminal interface, `atlas doctor` | `/v1/calibration/status` | The status rows of the lens and of the steering vector. |
| `atlas` command | Lens | `score-text`, `gx-score` | The doctor check, the bench, and the commands `atlas lens`. |

**What the records show about these connections.** [RECORD] Part 4, section 4.3 has the source of each line.

- The early exit after the probe never fires for Python.
- The self-test gate was wrong for 21 of 36 tests.
- The sandbox has no check of the behavior for Python.
- The refinement stage ran zero rounds in 453 of 487 entries.
- The lens score gave no gain as the selector of the number of candidates.

[INFERENCE] The connections exist, and the services answer. Five of them carry no signal that works. A test "the services start and answer" does not find this.
Thus each connection of release 4.0 gets a test of its signal, not only of its answer (below).

**The lens is a hard dependency.** [MEASURED] 188 files outside the lens folder name the lens. 106 of them are not tests or documents. 7 of the 12 replay recordings hold lens calls.
The proxy, the V3 service and the `atlas` command stop without the lens. A deletion of the lens thus breaks the 3.x loop in the places below.

### What the deletion of the lens leaves, and what fills it

| Connection | The gap after the deletion | In the endpoint of 4.0 | In the 3.x loop, if it stays (D2, option A) |
|---|---|---|---|
| The check before each request | None. | The endpoint has no such check. | Delete the check. |
| The score of each write and each edit | No detector of degenerate output. | The text check (Part 4, section 4.1, item 5). | Put the text check at the same place. |
| The number of candidates from the score | No number. [MEASURED] V3 then makes 1 candidate each time. | The difficulty route: candidate 1 fails a check, the file is new, the change is large (Part 4, section 4.3). | A fixed number from the configuration. |
| The rank of the candidates | No rank. | The sources of Part 3a, section 3a.4. The self-check of the main model is the core of the turn verifier, after the checked facts (Part 3c). No other signal replaces it. Another signal can enter only as an input, with a measured gain on turns of our model and a decision of the owner. GLiDE-0.4B was tested and is a weak candidate only (Part 3c, section 3c.7). | The order of the sandbox results. |
| The result `lens_unavailable` | [MEASURED] V3 stops at the first score call. | Deleted from V3 with the score calls. | Delete the result and its handling in the proxy. |
| The status rows | The terminal interface and the doctor read rows that are gone. | `atlas doctor` checks the engine and the endpoint. | Delete the rows. |
| `/embedding` and its two flags | None. | The flags leave the engine image. | The same. |
| The commands `atlas lens`, and the lens bench | None. | Deleted. | Deleted. |
| Compose, k3s, the installers, the image list of the nightly, 6 workflows, the contract tests, the documents | Each names a service that is gone. | Deleted or changed in the same series of pull requests. | The same. |

[INFERENCE] Each fill in the last column changes code that the freeze rule of section 6.3 protects. The result is a 3.x loop that no benchmark measured.
The 7 replay recordings with lens calls need new recordings. This is the reason for option D of decision D2.
After decision D2 of 2026-11-17, the loop does not stay. The last column of the table does not apply.

### The order of the deletion

1. The endpoint passes the acceptance of Phase 2 (Part 8). Before that, `dev` needs the 3.x path for the nightly.
2. One series of pull requests deletes the lens. The same series deletes the 3.x loop (decision D2 of 2026-11-17). The terminal interface and the extensions stay (Part 2a). Their code that drives the loop leaves in this series. The V3 service stays, and this series removes its lens calls.
3. The job "Name guard" (section 6.8) then fails for each file that names a deleted part. It stays in CI.
4. ADR 0014 records the result and the reason. ADR 0015 records the deletion of the 3.x agent loop, which leaves in the same series. ADR 0011 gets the state "superseded".

### The pipeline of release 4.0, and the proof of each connection

| From | To | The call | The proof |
|---|---|---|---|
| Client | Endpoint | `POST /v1/chat/completions` | Protocol conformance, with recorded requests of each client of tier 1 and tier 2. |
| Endpoint | Engine | Chat completion, `/tokenize`, `/props` | The engine conformance suite. The job "Pipeline connections". |
| Endpoint | Scratch sandbox | `/syntax-check` | Scratch isolation. The job "Pipeline connections". |
| Endpoint | V3 service | `POST /v3/generate`, with the first reply as the probe | The flow test with a fake engine, in the job "Pipeline connections" (`research/11-v3-turn-flow-test.md`). One seeded defect for each stage. |
| V3 service | Engine | The candidates and the repairs | The same flow test. The engine conformance suite. |
| V3 service | Scratch sandbox | A run of each candidate, with the files that the transcript shows | Scratch isolation. A seeded test for each kind of candidate. |
| Endpoint | Session store | A file on the disk | A test for each reconcile rule. |
| Endpoint | Client | The stream, with `tool_calls` | Protocol conformance. The client smoke test. |

**Three levels of proof.**

1. **For each pull request, on a CPU.** The job "Pipeline connections" starts the default install with a fake engine. It sends one recorded session through each connection.
   Then it stops each service in turn. The endpoint must give the row of the failure table (Part 3, section 3.16) for that service.
2. **Each night, on a CPU.** The client smoke test: the real client, pinned and newest, completes one task against the endpoint with a fake engine.
3. **Each night, on the GPU of the dev server, in the ATLAS window.** The real client, the real engine and the default model complete one task of each stratum.
   The record holds the delivered result, the time to the first token and the reused prompt tokens. A change of the engine pin must pass this run.
   [MEASURED] The engine image of today does not start without the GPU runtime (`libcuda.so.1`). Level 3 is thus the only proof with the real engine.

**The test of a signal.** A gate or a check enters the default path only with a replay number: how often it fires on recorded sessions, and how often it fires wrongly (Part 7, section 7.8, rule 3).
This rule exists because five connections of release 3.x answered and carried no signal.
