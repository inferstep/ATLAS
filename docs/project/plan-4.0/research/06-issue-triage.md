# Issue and pull request triage for ATLAS 4.0

Source: read-only triage of inferstep/ATLAS on 2026-11-10. No issue or pull request was changed.

## Part A. Summary

**Counts (112 open issues; script-checked)**

| Class | All | Milestone v3.2.0 |
|---|---|---|
| CARRY-4.0 | 11 | 3 |
| REWRITE-4.0 | 22 | 5 |
| REFERENCE-CLIENT | 12 | 5 |
| OBSOLETE | 11 | 1 |
| INDEPENDENT | 42 | 18 |
| RESEARCH | 14 | 0 |
| Total | 112 | 32 |

18 of the 32 milestone items do not depend on the split. Only #185 becomes obsolete.

**#262, #265, #982.** Worth doing: the limits for kept code (#267, #980, #976, #977, #981) and the extraction of the proxy parts that the endpoint reuses. 11 internal packages already exist. Wasted: the untangle and package work for the loop, the tools and the guardrails (about 21,300 of 42,863 proxy lines), #982 step 2 (the 86-field shared state), and #262 step 6. #982 step 1 (pull request #1052, 296 files, a move only) has value only as a freeze line.

**Lessons**

1. The harness added friction; no data shows a model limit (#242, #327, #328). Block 1: ATLAS 3/72 = 4.2%, bare model 1/72 = 1.4%; "Block 1 does not show a capability gain." 32 of 72 sessions ended on the failure breaker; 56 of 102 calls in those streaks were guard refusals. `structural_edit` on a Python method: 0 of 16.
2. "Completed" did not match the grade (#243, #329, #330, #273). False completion: 4 of 4 for ATLAS, 21 of 22 for the bare model. ATLAS reported none of its 3 passes as done.
3. Checks ran in the wrong order (#327, #328, #273). V3 generated before the syntax gate. Refusals came after the model call that they discarded.
4. Long tool-call bodies in JSON end in loops (#215, #261, #217). 1,180 streams, 25 cuts; 916 s of work lost before the loops against 291 s in them. This class stays with client tools.
5. The released lens gave no usable signal (#281, #237): G(x) 0.6142 on 5 different inputs; A/B 20/28 against 23/28, p = 0.53. Steering showed no measurable effect (#239).
6. V3 has no behavioral check, so it always uses its full budget (#234, #229). RPG planning: 0 improvements, 2 regressions, about 10 times the latency (#148).
7. Benchmark method (#28, #238): the 74.6% figure was withdrawn; the hidden tests never ran. Held-out block 2 (24 tasks) is the only unseen data.
8. The sandbox cannot run compiled candidates (#163): 22 permission-denied results.
9. Context was not the limit in the harness (#162): peak 12% of the window. A third-party client needs a new measurement.

**Pull requests (31).** Merge 22, among them #1070, #1065 (first, if it repairs `checks ran`), #1047 and #1001 (#980), #1037, #1034, #1075. Close or stop: #1069, #1046. Decide: #1052, #1068, #1074, #1073, #1040, #126. Never merge: #357 (canary).

**Items for the owner's decision**

1. Direction: the 4.0 plan cancels 3.2.0. The recorded direction of 2026-11-08 says refactor first and 3.2.0 is the full proof. The re-scope record of 2026-11-10 says "undecided".
2. Freeze line: merge #1052 and stop #982 step 2, #266 and #1069; or stop all four.
3. Held-out block 2: spend it on 4.0, or write a new suite. Both arms must be redefined.
4. Lens: keep, drop or rework (#237, #281). #102, #258 and #126 wait on this.
5. Steering under client tools: on or off (#239).
6. Which harness defects block the demos: #1072, #365, #273, #327, #328, #375.
7. Contributor work on frozen code: #35, #1068.
8. Translations: #546, #674, #1040.

Not checked: full text of #445 and #731; most comments of #35; whether #1072 still occurs on dev; whether the `checks ran` and `govulncheck` failures have one cause on dev; how much of #312 the replay job on dev covers. Risk: the classes follow the 4.0 brief, which the owner has not confirmed in the records.

---

# Part B. Full report: 06. Issue and pull request triage for ATLAS 4.0

Date: 2026-11-11. Repository: inferstep/ATLAS, branch dev at commit fca6942.
Scope: all 112 open issues and all 31 open pull requests.

## How to read this report

Version 4.0 makes ATLAS an OpenAI-compatible chat-completions endpoint under third-party coding CLIs.
The client owns the tools, the permissions and the workspace.
"Harness" means the old agent loop in `services/proxy`, with its 16 tools, its permissions and its shell policy.
"V3" means the candidate generation and selection pipeline in `services/v3-service`.
"Lens" means the Geometric Lens service, which scores model output from hidden states.

| Class | Meaning |
|---|---|
| CARRY-4.0 | The issue applies to 4.0 without a change of its text. |
| REWRITE-4.0 | The problem is real in 4.0, but the issue must be restated. The reason says how. |
| REFERENCE-CLIENT | The issue is about the frozen harness, the TUI or an extension. |
| OBSOLETE | 4.0 removes the reason for the issue. The reason says why. |
| INDEPENDENT | The issue is about CI, install, docs, security or platforms. The split does not change it. |
| RESEARCH | The issue is a measurement or a study. The reason says if 4.0 needs its answer. |

A class is a recommendation. It is not a decision to close an issue.

## 1. Counts

All open issues:

| Class | Count |
|---|---|
| CARRY-4.0 | 11 |
| REWRITE-4.0 | 22 |
| REFERENCE-CLIENT | 12 |
| OBSOLETE | 11 |
| INDEPENDENT | 42 |
| RESEARCH | 14 |
| Total | 112 |

- CARRY-4.0 (11): #163, #229, #258, #267, #270, #271, #314, #323, #363, #372, #980
- REWRITE-4.0 (22): #66, #186, #187, #188, #196, #212, #215, #217, #224, #227, #228, #234, #261, #262, #265, #269, #312, #329, #330, #976, #977, #982
- REFERENCE-CLIENT (12): #35, #235, #266, #273, #327, #328, #337, #365, #375, #679, #731, #1072
- OBSOLETE (11): #155, #156, #157, #158, #159, #160, #161, #185, #193, #268, #983
- INDEPENDENT (42): #27, #34, #102, #115, #191, #192, #195, #197, #198, #199, #202, #211, #245, #252, #313, #315, #316, #335, #336, #351, #361, #367, #368, #369, #370, #371, #373, #374, #379, #410, #412, #442, #445, #483, #517, #546, #674, #697, #726, #978, #979, #981
- RESEARCH (14): #9, #28, #127, #148, #162, #189, #190, #194, #237, #238, #239, #242, #243, #281

Milestone v3.2.0:

| Class | Count |
|---|---|
| CARRY-4.0 | 3 |
| REWRITE-4.0 | 5 |
| REFERENCE-CLIENT | 5 |
| OBSOLETE | 1 |
| INDEPENDENT | 18 |
| RESEARCH | 0 |
| Total | 32 |

- CARRY-4.0 (3): #314, #323, #372
- REWRITE-4.0 (5): #196, #212, #312, #329, #330
- REFERENCE-CLIENT (5): #273, #327, #328, #365, #375
- OBSOLETE (1): #185
- INDEPENDENT (18): #211, #252, #313, #315, #316, #361, #367, #368, #369, #370, #371, #373, #374, #379, #410, #412, #483, #697
- RESEARCH (0): none

What the milestone counts show: 18 of the 32 items do not depend on the split.
They can move to a 4.0 milestone or to no milestone without a change.
Five items are harness defects. They matter only if the TUI and extension demos must pass.

## 2. Code health issues #262, #265 and #982

Measured on dev: `services/proxy` has 42,863 product lines in one Go package.
By file-name prefix, the loop is 9,617 lines, the tools 6,848, the guardrails 4,861 and the gates 4,638.
The directory `services/proxy/internal/` already holds 11 packages.
Examples are `taskcontract` (912 lines), `wire` (1,421), `v3client` (357), `shellcmd` (2,246) and `workspacefs` (436).
Neither #262 nor #982 has a comment.

### #262 Code health: readable code with a conventional structure (epic)

- Steps 1 to 3 (standards, a stop on growth, CI checks) are done. They keep their value for all code.
- Still worth doing before the split: the limits for the code that 4.0 keeps.
  That code is the V3 service, the lens, the sandbox, the launcher and the reused proxy parts.
  The open work is #267, #980, #976, #977 and #981.
- Wasted if the harness is frozen: step 4 for the loop, the tools and the permissions.
  Step 4 untangles the proxy, makes one ordered check list and makes packages by concern.
  The frozen code needs a baseline exemption, not a rework.
- Obsolete: step 6, the re-run of the held-out suite to show that nothing changed (#268).
- On dev, 4 functions are over 100 lines and 2 files are over 1,500 lines.
  The 2 files are `pipeline.py` and `executor_server.py`. Pull requests #1047 and #1001 split them.

### #265 Proxy: split the single package into packages by concern

- Still worth doing: packages for the parts that the endpoint reuses.
  These are the model client, the V3 client, the task contract, the wire types and the reply gates.
  Part of this is done, because 11 internal packages exist.
- Wasted: packages for the agent loop, the tools, the permissions and the shell policy.
  By file-name prefix, the loop, the tools and the guardrails are about 21,300 of the 42,863 lines.
- The maintainer comment of 2026-10-01 gives the reason for the refactor.
  It says the first held-out run "showed that many of ATLAS's failures come from how the proxy is structured: checks run in the wrong order, and parts work against each other."
  4.0 removes most of these checks from the turn path. The remaining gates read the transcript.
  So the reason for the full split is weaker in 4.0. This is my reading, not a measured result.

### #982 Code health: the proxy gets the TUI's folder layout, then its shared state is untangled

- Step 1 moves the code into `internal/app` (pull request #1052: 296 files, a move only).
  It is cheap, and it marks the freeze line. But it conflicts with each other open proxy pull request.
- Step 2 untangles one shared state of 86 fields and one lock.
  The aim is that delivery, gates, loop and tools become packages.
  This is waste for the loop and the tools. The 4.0 gates read the transcript, not this state.
- Recommendation: do step 1 only if the owner wants a clean freeze line. Stop step 2.
  Replace step 2 with the extraction of the parts that the endpoint reuses (see #265).

Related: #266 (untangle `runAgentLoop`) is mostly done. `runAgentLoop` is 151 lines on dev.
Pull request #1069 would take it to about 30 lines, but it changes frozen code.

## 3. Lessons from the reliability, research, lens, V3 and sandbox issues

The quoted text and the numbers come from the issue bodies and the maintainer comments.
Where I give a cause, I say if it is an observation or a hypothesis.

### 3.1 The harness added friction, and no data shows a model limit (#242, #243, #327, #328)

- Observation (#242, block 1 of the held-out suite, 24 tasks, 3 repeats per arm, 600 s per session):
  ATLAS passed "3 / 72 = 4.2% (95% CI 1.4–11.6%)". The bare model passed "1 / 72 = 1.4% (0.3–7.5%)".
  "Difference: +2.8 points, 95% CI 0.0 to +8.3 (bootstrap over tasks). Block 1 does not show a capability gain."
- Observation: "32 of 72 sessions ended on the failure breaker. The streaks that tripped it held 102 calls".
  Of these, "56 guard refusals: fenced-content budget 26, re-sends of rejected calls 14, existing-file gate 13, argument-name case 3", then "32 syntax-gate rejections", "13 other edit failures" and "1 truncated reply".
- Observation: "`structural_edit` never succeeded on a Python method: 0 of 16. It splices the replacement without re-indenting."
- Observation: "The model server was busy 98% of session time. V3 accounted for about a third of it, including generation for writes the gates then refused."
- The issue says: "Not established: that any of this is a model limit."
- Lesson for 4.0: each gate in the turn path must show that it helps the grade. A refusal costs a full model call.

### 3.2 "Completed" did not match the external grade (#243, #329, #330, #273, #186)

- Observation (#243): false completion was "4 of 4 (95% CI 51–100%)" for ATLAS and "21 of 22 (78–99%)" for the bare model. "ATLAS's "completed" did not match the grade once in this block."
- Observation: all 4 false completions ended `deliverables_demonstrated` after one real run with exit status 0. In 3 of them, the run exercised only an ordinary or accepting path. In 1, the only evidence was the model's own tests.
- Observation: ATLAS did not report 3 of its 3 passes as done. In 2 cases, "verification coverage counts only files the session changed". In 1 case, a failing test that the model wrote held the gate.
- Observation (#273, 30 sessions): "bugfind_tiebreak: 1/10 passed", "ask_explain: 10/10".
  A phrase-list reply check matched "I will read" but not "I will try to read".
- Lesson for 4.0: an exit status of 0 is not proof of the task. A phrase list is not a reliable reply check.
  A response gate for "done" needs evidence that the transcript shows, and it needs a measured false-completion rate.

### 3.3 Checks ran in the wrong order and worked against each other (#327, #328, #273)

- Observation: V3 generates an edit before the syntax gate checks it.
- Observation: the fenced-write refusal comes after the model call that it discards. Its message contradicts the tool description.
- Observation: a fixed note told a question task to stop reading and to write a file.
- Lesson for 4.0: put the cheap checks before the costly generation. Keep one ordered list of gates.
  Test each model-facing message against the client's tool descriptions.

### 3.4 Loops and long tool-call bodies in JSON (#215, #261, #217)

- Observation (#261): "Across 1,180 recorded model streams ... the detector cut 25 streams, all real loops." "916 s of generation came before each loop began. The cut discards all of it." "291 s went to the loops themselves."
- Observation (#261): on the task smallrung_toml, "the model re-emits the whole function, 257 lines and 9–13 KB, inside one `structural_edit` call". The task passed 0 or 1 of 6 in each recent run.
- Observation (#217): "9 guard events (`swallowed_content`) in 6 sessions". The causes were a missed `\"` in a quote-heavy body, or a string that ran on past its end.
- Observation (#215 comment): "The watch made no false cuts here: 10 of 10 cuts had a real difference before the cut point." But no cut led to a matching edit in the next turn.
- Lesson for 4.0: the cost is the lost work before the loop, not the time to detect the loop.
  This failure class stays in 4.0, because the client's write and edit tools also carry code in JSON.
- Hypothesis (mine, not tested): the endpoint can generate file content outside JSON and then build the tool-call JSON itself. This would remove the escaping failures. A small test with one client tool schema can check it.

### 3.5 The released lens gave no usable signal (#281, #237, #239)

- Observation (#281): "On 5 varied inputs (correct code, buggy code, a class, plain prose, repeated stubs), G(x) was identical to the last digit (0.6142) and the normalised C(x) was about 0 for all of them."
- Observation (#281): "Per-token scoring cannot run under the default `mean` pooling", "so the V3 lens veto and the agent's lens alerts can never fire."
- Observation (#281 comment, 14 smoke tasks, 4 runs): calibrated lens "20 / 28 (71%)", uncalibrated lens "23 / 28 (82%)". "Fisher two-sided p = 0.53, so no difference is resolved." The comment adds that neither arm is the install layout.
- Observation (#239): the steering A/B "found no measurable effect on the first file-writing tool. There was no headroom, because unsteered gemma already picks the tool that the vector targets."
- Lesson for 4.0: no data shows that the lens or the steering vector improves a grade.
  The lens must pass a discrimination test on known good and known bad code before it stays in the turn path.
  The steering vector targets a tool of the old harness. Under client tools its effect is unknown.

### 3.6 V3 has no behavioral check, and one planning feature gave no gain (#234, #229, #148, #187)

- Observation (#234): "`python_compile` shows only syntax. So a Python candidate never reaches closure: the probe early exit and `verified_winner` never fire, and V3 always uses its full generation budget."
- Observation (#148, RPG planning A/B): "Task improvements 0", "Regressions 2", "Planning latency ~10x". The removal deleted 5,307 lines in 34 files.
- Lesson for 4.0: without a behavioral verifier, V3 selects between candidates on syntax only and pays full cost.
  Per-turn V3 needs a verifier that works with transcript-visible files, or a rule for when V3 does not run.
  A feature behind a default-off flag became a parallel path that nobody measured until late.

### 3.7 Benchmark method (#28, #189, #238, #271)

- Observation (#28): "The V3.0 figure (74.6%) was withdrawn in 3.1.4: the benchmark runner never ran LiveCodeBench's hidden tests."
- Observation (#238): the smoke tasks were used for tuning, so they support no claim. The held-out suite 1.0.0 has 48 frozen tasks in two blocks of 24. Block 1 is used. Block 2 is untouched.
- Lesson for 4.0: only an external grader on unseen tasks supports a claim. Block 2 is the only unseen data. One run spends it.

### 3.8 Sandbox (#163, #127)

- Observation (#163): `/tmp` is mounted `noexec`, so the one-file check compiles Go, C, C++ and Rust but cannot run them. "Measured across runs 14 to 17: 22 permission-denied results, every one of them a Go build."
- Observation (#127): a page that "serves 200" can be broken in a browser. The example is a Snake game that renders but does not move.
- Lesson for 4.0: the scratch sandbox must run compiled candidates, or V3 cannot score them. A "verified" result must say what was verified.

### 3.9 Context size (#162, #155, #156)

- Observation (#162): "Run 16, 28 sessions: peak prompt tokens median 6,294, p90 9,615, worst case 15,406, against a configured window of 131,072. Utilisation peaks at 12%."
- Observation (#155): "Measured task success is ~68% across six 28-session runs".
- Observation (#156): "Measured across 168 sessions, 23 hit an anchor refusal and 11 of those lost the task."
- Lesson for 4.0: these numbers are for the ATLAS harness on smoke tasks.
  A third-party CLI sends its own system prompt, tool schemas and history. The context compiler needs a new measurement under that client before its design is fixed.

## 4. Open pull requests (31)

Most pull requests fail the check `checks ran`, and many fail `govulncheck (proxy)` and `govulncheck (tui)`.
Hypothesis: the cause is on dev, not in each pull request. Session records name a dev ruleset change with a missing job rename, and pull request #1065 renames that check. I did not verify this.

### 4.1 Merge (the split does not change the value)

| Pull request | Subject | Note |
|---|---|---|
| #1070 | Dependabot: actions group, 7 updates | No failing check. |
| #1065 | CI: rename the code health check | Merge first if it repairs `checks ran`. |
| #1051 | Merge queue builds at most 2 pull requests | 1 file. |
| #1044 | Test jobs install nothing without a hash check | No failing check. |
| #1041 | JS syntax check reads stdin; Sonar rule skip | No failing check. |
| #1038 | Setup accepts released incident-response paths | No failing check. |
| #1037 | Service tests run on the Python of the image | Closes #245. |
| #1033 | K3s, Helm and JS tools install from hash-checked pins | |
| #1034 | Install scripts force HTTPS and check installers | Does #336. |
| #1035, #1036, #1039 | Release guide text | The process stays for 4.0. |
| #1043 | CI scripts move into `scripts/ci/` | Also fails `canary check (reads only)`. |
| #1045 | Doc link test in two tests | |
| #1053 | Sonar rules for the sandbox server | |
| #1071 | V3 test for missing tree-sitter | Kept code. |
| #1075 | Sandbox: verified Go and Node toolchains | Does #379. |
| #1047 | V3: split `pipeline.py` into four modules | Does #980. 35 files. Kept code. |
| #1001 | Sandbox: split `executor_server.py` | Does #980. Contributor divakantpandey. No failing check. |
| #1048 | Size limits for shell and Kotlin; complexity for the extension | Does #981. |
| #1064 | Nightly and queue share one lock | Fails `actionlint` and `zizmor`. Repair first. |
| #1059 | Nightly keeps the tokens of each task | 5 failing checks, with CodeQL and SonarCloud. Repair first. |

### 4.2 Close or stop, because 4.0 supersedes the work

| Pull request | Subject | Reason |
|---|---|---|
| #1069 | Proxy: split the agent loop into named steps | It reworks the frozen agent loop (#266). |
| #1046 | Proxy and TUI: rename 8 shadowed built-in names | Low value in frozen code. A merge does no harm. |

### 4.3 The owner or the 4.0 plan must decide

| Pull request | Subject | Question |
|---|---|---|
| #1052 | Proxy code moves into `internal/app` (296 files) | Is this the freeze line, or is it waste? See #982. |
| #1068 | Proxy: bound the scans at session start (#365) | Ready, from contributor Anuj-72, no failing check. Does frozen code take fixes? |
| #1074 | Proxy: host mode runs bash by absolute path (#337) | Small and done. Same question. |
| #1073 | JetBrains: record of a partial acceptance run | Does the JetBrains work continue (#35)? |
| #1040 | Docs: hardware text and 13 translations | Merge now, or wait until 4.0 rewrites the pages? |
| #126 | Qwen3.6 support (draft, base `main`, conflicts) | Blocked. It needs a lens trained for a 27B model. It waits on the lens decision. |

### 4.4 Do not merge

- #357 is the canary. It must stay red.

## 5. Items that need the owner's decision

1. Direction. The 4.0 plan cancels release 3.2.0. The recorded direction of 2026-11-08 says "refactor first" and "3.2.0 is the full proof". The re-scope record of 2026-11-10 says "undecided". The owner must confirm which one applies.
2. Freeze line for the proxy. Option A: merge #1052, then stop #982 step 2, #266 and #1069. Option B: stop all four now. Option A costs one large move and conflicts with the other open proxy pull requests.
3. Held-out block 2. It is the only unseen data (24 tasks). Spend it on 4.0, or write a new suite. Both arms must be redefined in each case (#189, #190, #238, #242, #243).
4. Lens. Keep it in the turn path, drop it or rework it (#237, #281). #102, #258 and pull request #126 wait on this.
5. Steering. Keep the steering vector on under client-defined tools, or turn it off until it is measured (#239).
6. Demo quality of the reference client. Decide which harness defects block the TUI and extension demos: #1072, #365, #273, #327, #328, #375.
7. Contributor work on frozen code: #35 (JetBrains) and pull request #1068.
8. Translations (#546, #674, pull request #1040): hold them until the 4.0 pages exist, or merge them now.

## 6. One row per open issue

| # | Title | Labels | Milestone | Class | Reason |
|---|---|---|---|---|---|
| 9 | "Reasoning with sampling" to improve efficiency and quality | research, roadmap |  | RESEARCH | Sampling idea for reasoning. 4.0 does not need its answer. |
| 27 | feat: Intel oneAPI / SYCL backend support | help wanted, platform, roadmap |  | INDEPENDENT | Inference build for Intel GPUs. The split does not change it. |
| 28 | Rerun LiveCodeBench with its hidden tests, after fixing the benchmark runner | documentation, help wanted, research |  | RESEARCH | The 4.0 design does not need it. Any public benchmark number needs it first. |
| 34 | feat: Multi-GPU support for larger models | help wanted, performance, platform, roadmap |  | INDEPENDENT | Inference build work. The split does not change it. |
| 35 | JetBrains plugin (the VS Code extension is on dev, for 3.2.0) | help wanted, roadmap, area/extensions |  | REFERENCE-CLIENT | The plugin uses the old agent API. The owner must decide if contributor work on it continues. |
| 66 | Model-agnostic backends: beyond llama.cpp, MoE hidden states, draft-model assumptions | reliability, deferred, model, roadmap |  | REWRITE-4.0 | Restate as the contract between the endpoint and the upstream model server, and what the lens needs from it. |
| 102 | PC-060 — Automated submission pipeline: ATLAS-controlled HF middleman (Phase 3) | security, artifact, roadmap |  | INDEPENDENT | Artifact submission pipeline. Hold it until the lens decision, because it publishes lens files. |
| 115 | ARM64 builds: CUDA on aarch64, the small service images, and device validation | platform, roadmap |  | INDEPENDENT | Platform builds. 4.0 has fewer service images, so the list gets shorter. |
| 127 | Behavioral verification for web and canvas apps: runtime probe and DOM assertions | reliability, research, roadmap, area/sandbox |  | RESEARCH | First 4.0 does not need it. The client runs the app; ATLAS has only a scratch sandbox. |
| 148 | RPG planning: removed for now, preserved for a deliberate second attempt | none |  | RESEARCH | 4.0 does not need it. Keep the lesson: 0 improvements, 2 regressions, about 10 times the planning latency. |
| 155 | feat: session undo via file checkpoints | deferred, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 156 | feat: detect external file changes during a session | deferred, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 157 | feat: subagents for parallel sub-tasks | deferred, performance, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 158 | feat: skills and durable memory | deferred, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 159 | feat: MCP server support | deferred, platform, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 160 | feat: web search | deferred, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 161 | feat: worktree isolation for parallel or risky work | deferred, platform, roadmap |  | OBSOLETE | The third-party client owns the workspace and this feature. |
| 162 | research: recursive context handling for large-repo tasks | deferred, research, roadmap |  | RESEARCH | 4.0 needs the prompt-size measurement under a third-party CLI. It does not need the recursive method yet. |
| 163 | Sandbox: the one-file check compiles Go, C, C++ and Rust but cannot run them (/tmp is noexec) | platform, roadmap, area/sandbox |  | CARRY-4.0 | The scratch sandbox must run compiled candidates to score them. |
| 185 | Release 3.2.0: test and ship the dev line | roadmap, status/ready | v3.2.0 | OBSOLETE | Release 3.2.0 is cancelled. A 4.0 release epic replaces it. |
| 186 | Phase 2: no "completed" without proof | reliability, roadmap |  | REWRITE-4.0 | Make it a response gate: no "done" claim in a final reply without evidence in the transcript. |
| 187 | Phase 3 follow-ups: the always-on pipeline | roadmap |  | REWRITE-4.0 | V3 runs per turn in the endpoint. Decide again when V3 runs, with latency as a limit. |
| 188 | Phase 4: deterministic and probabilistic verification together | roadmap |  | REWRITE-4.0 | One graded verdict from the scratch sandbox and the lens, inside the endpoint. Remove the TUI status parts. |
| 189 | Phase 5: measurement readiness | research, roadmap |  | RESEARCH | 4.0 needs it. Redefine the arms: a client CLI over ATLAS against the same CLI over the bare model server. |
| 190 | Phases 6 and 7: capability proof, then reliability proof | research, roadmap |  | RESEARCH | 4.0 needs it. Both proofs must run again with the new arms. |
| 191 | Docs accuracy and translations | documentation, roadmap, area/docs, status/ready |  | INDEPENDENT | Docs epic. Its page list changes with 4.0; the type of work does not. |
| 192 | Hardware and platform support | help wanted, platform, roadmap |  | INDEPENDENT | Platform epic. The split does not change it. |
| 193 | Agent features (later) | deferred, roadmap |  | OBSOLETE | Epic of agent features (#155 to #161) that the third-party client owns. |
| 194 | Research directions | research, roadmap |  | RESEARCH | Container for research items. 4.0 does not need it; sort its child items again. |
| 195 | Project operations | roadmap, area/ci |  | INDEPENDENT | Project operations epic. The split does not change it. |
| 196 | Cut the 3.2.0 release candidate and test it for at least 3 days | area/ci, release-blocker | v3.2.0 | REWRITE-4.0 | Keep the release-candidate process. Point it at the 4.0 candidate. |
| 197 | Roll out signed commits on the release branches | security, area/ci |  | INDEPENDENT | Repository security. The split does not change it. |
| 198 | Add a second maintainer who can cut releases | area/ci |  | INDEPENDENT | Project operations. The split does not change it. |
| 199 | Move the Hugging Face repositories to the inferstep organization | artifact |  | INDEPENDENT | Artifact hosting. The split does not change it. |
| 202 | OpenSSF Scorecard: pin the remaining installs and re-check after 3.2.0 | security, area/ci, status/ready |  | INDEPENDENT | Supply-chain score. The "after 3.2.0" re-check moves to after 4.0. |
| 211 | Test atlas rollback after an upgrade, on a real install | area/cli, area/install, status/ready | v3.2.0 | INDEPENDENT | Launcher rollback test. 4.0 keeps the launcher and the install. |
| 212 | Test an install that uses a service token, end to end | area/tui, area/extensions, area/install, status/ready | v3.2.0 | REWRITE-4.0 | Test the service token on the endpoint with a third-party client, not with the TUI and the extension. |
| 215 | Content loops are detected late and use more than half of a session | reliability, performance, area/proxy, status/ready |  | REWRITE-4.0 | Make loop detection a stream gate over completions and client tool-call arguments. Keep the replay fixtures. |
| 217 | Unescaped quotes cut tool calls under the loose grammar: count them and fix | reliability, area/proxy, area/inference |  | REWRITE-4.0 | Make it a validity gate for tool calls that use client-defined tool schemas. |
| 224 | How files that no checker covers can count as delivered (.css, .gitignore, .toml, .csv, .svg) | reliability, area/proxy |  | REWRITE-4.0 | Merge into the #330 policy: what a final reply may claim for file kinds with no checker. |
| 227 | Syntax-only checks for Rust, C and C++ files | area/proxy, area/sandbox |  | REWRITE-4.0 | Syntax checks for C, C++ and Rust candidates, with only the files that the transcript shows. |
| 228 | Grammar mode A/B for gemma: strict against loose | reliability, area/proxy, area/inference |  | REWRITE-4.0 | A/B of constrained against unconstrained tool-call decoding, for client tool schemas. |
| 229 | V3: a verification level per candidate, and an import-only sandbox check | reliability, area/v3, area/sandbox |  | CARRY-4.0 | V3 candidate scoring stays. The import-only check runs in the scratch sandbox. |
| 234 | Behavioral verification for Python candidates in V3 | reliability, area/v3 |  | REWRITE-4.0 | Behavioral check with the candidate and transcript-visible files only. Project test results arrive as client tool results. |
| 235 | VS Code: send the task contract with each request | reliability, area/extensions, status/ready |  | REFERENCE-CLIENT | In 4.0 the endpoint derives the task contract from the transcript. Only the demo extension sends one. |
| 237 | Lens rework: an anomaly detector with per-model thresholds and armed drift checks | research, area/lens |  | RESEARCH | 4.0 needs the answer: keep, drop or rework the lens. |
| 238 | Held-out evaluation suite: frozen tasks and graders with paired controls | reliability, research |  | RESEARCH | 4.0 needs it. Block 2 (24 tasks) is the only unseen data. |
| 239 | Measure the gemma steering vector's effect on whole tasks | research, area/inference, status/blocked |  | RESEARCH | 4.0 needs it. The vector targets the file-writing tool of ATLAS; client tools are different. |
| 242 | Capability proof: ATLAS against the bare model on the held-out suite | research, status/blocked |  | RESEARCH | 4.0 needs this proof with new arms. The block 1 result stays as the baseline lesson. |
| 243 | Reliability proof: the false-completed rate against the external grade | reliability, research, status/blocked |  | RESEARCH | 4.0 needs this proof for final replies of the endpoint. The block 1 result stays as the lesson. |
| 245 | CI: run each service's Python tests on the Python its image uses | area/ci, status/ready |  | INDEPENDENT | CI. Pull request #1037 closes it. |
| 252 | Attach signature bundles to each GitHub release | security, area/ci, status/ready | v3.2.0 | INDEPENDENT | Release signing. The split does not change it. |
| 258 | Check: does `atlas lens build` on a host reach the model server for the embedding convention? | area/cli, area/lens, status/ready |  | CARRY-4.0 | Check of the lens build tool. It is valid only if the lens stays. |
| 261 | Long single tool calls end in loops, and the work before the loop is lost | reliability, performance, area/proxy, status/ready |  | REWRITE-4.0 | The same failure can occur with client write and edit tools. Restate it for client tool calls with long arguments. |
| 262 | Code health: readable code with a conventional structure | roadmap, area/proxy |  | REWRITE-4.0 | Limit the epic to the code that 4.0 keeps. Exempt the frozen harness. Remove step 6. |
| 265 | Proxy: split the single package into packages by concern | area/proxy |  | REWRITE-4.0 | Extract only the parts that the endpoint reuses. Make no packages for the loop, the tools and the permissions. |
| 266 | Proxy: untangle it in place, starting with runAgentLoop | area/proxy |  | REFERENCE-CLIENT | It untangles the frozen agent loop. runAgentLoop is 151 lines on dev. Close it with the freeze. |
| 267 | Python services and CLI: apply the code standards | area/cli, area/v3, area/lens, area/sandbox |  | CARRY-4.0 | Standards for the Python services and the launcher, which 4.0 keeps. |
| 268 | After the rework: re-run the frozen held-out suite to show nothing changed | reliability |  | OBSOLETE | 4.0 changes behaviour on purpose, so a "nothing changed" re-run has no value. It also spends held-out runs. |
| 269 | Eval driver: run a task's session and grader in a task-supplied container image | area/sandbox, area/ci |  | REWRITE-4.0 | The driver runs the client CLI in the task image, with ATLAS as its endpoint. |
| 270 | Eval driver: a per-suite session budget, the same for both arms | area/proxy |  | CARRY-4.0 | Each 4.0 comparison needs the same budget for both arms. |
| 271 | Eval grading: ignore or reject edits to a benchmark's own test files | reliability |  | CARRY-4.0 | Grader protection does not depend on the harness. |
| 273 | A question was told to stop reading and write a file, and its unfinished reply was reported completed | reliability, area/proxy, status/ready | v3.2.0 | REFERENCE-CLIENT | Defect of the fixed notes and phrase-list checks of the frozen loop. The lesson moves to #330. |
| 281 | The released lens gives no usable signal: mismatched calibration, and per-token scoring cannot run | area/lens |  | RESEARCH | 4.0 needs it. It is the evidence for the lens decision. |
| 312 | CI: replay tests that run the proxy against recorded model replies | area/proxy, area/ci, status/ready | v3.2.0 | REWRITE-4.0 | Replay tests for the endpoint: recorded upstream replies and recorded client requests. A proxy replay job is on dev. |
| 313 | Pull requests: size and risk labels, and a limit on open pull requests for new contributors | area/ci | v3.2.0 | INDEPENDENT | Pull request process. The split does not change it. |
| 314 | Nightly runs on real hardware: a smoke run with timings, and the sandbox integration tests | reliability, area/sandbox, area/ci, status/ready | v3.2.0 | CARRY-4.0 | The nightly on real hardware stays. The smoke run becomes a third-party CLI over the endpoint. |
| 315 | Weekly jobs: a cleanup issue from the automatic fixers, and a list of rule bypasses | area/ci | v3.2.0 | INDEPENDENT | CI housekeeping. The split does not change it. |
| 316 | Dry run of the new checks over recent merged pull requests, then require them one at a time | area/ci, status/ready | v3.2.0 | INDEPENDENT | CI rollout. The split does not change it. |
| 323 | Changes to prompts and tool descriptions: mark them high-risk and smoke-test them before merge | area/proxy, area/ci | v3.2.0 | CARRY-4.0 | Model-facing text stays high-risk. The list of files changes. |
| 327 | A refusal by a guard counts as a failure, and an edit is generated by V3 before its syntax is checked | reliability, area/proxy, area/v3 | v3.2.0 | REFERENCE-CLIENT | Guard and order defects of the frozen loop. Lesson for 4.0: check syntax before V3 generates. |
| 328 | Fenced writes: the refusal comes after the model call it discards, and its message contradicts the tool description | reliability, area/proxy | v3.2.0 | REFERENCE-CLIENT | The fenced write channel belongs to the frozen loop. 4.0 uses client tool schemas. |
| 329 | Unchanged tests give no credit to the module they import, and the missing-module hint says to pip-install the project's own package | reliability, area/proxy | v3.2.0 | REWRITE-4.0 | Write the rule for what test run counts as evidence for an edit, from the transcript only. |
| 330 | Completion: close the gaps between "completed" and what was verified | reliability, area/proxy, area/v3 | v3.2.0 | REWRITE-4.0 | Make it one function that decides if a final reply may claim "done". |
| 335 | CI: install the remaining test dependencies from hashed requirements | security, area/ci, status/ready |  | INDEPENDENT | CI supply chain. The split does not change it. |
| 336 | Install scripts: force HTTPS and verify what they download | security, area/install, status/ready |  | INDEPENDENT | Install scripts. Pull request #1034 does it. |
| 337 | Proxy host mode: resolve the shell once at start, by absolute path | security, area/proxy |  | REFERENCE-CLIENT | The host-mode shell belongs to the frozen run_command tool. Pull request #1074 is ready. |
| 351 | The canary is checked on a schedule | area/ci |  | INDEPENDENT | CI canary. The split does not change it. |
| 361 | Release: check the release safety steps and add build attestations | area/ci, status/ready | v3.2.0 | INDEPENDENT | Release safety. The split does not change it. |
| 363 | Evaluation runs with Inspect AI | area/ci |  | CARRY-4.0 | Inspect AI can call an OpenAI-compatible endpoint directly, so this gets cheaper. |
| 365 | A file tool or a session start can wait without end on a file that is not a regular file | reliability, area/proxy, status/ready, release-blocker | v3.2.0 | REFERENCE-CLIENT | File tools and session start belong to the frozen harness. Pull request #1068 is ready. |
| 367 | Model install: check the hash of every file before it is used | model, area/cli | v3.2.0 | INDEPENDENT | Model install in the launcher. 4.0 keeps it. |
| 368 | Bench: pin the LiveCodeBench dataset revision and check the cached file | reliability, area/cli | v3.2.0 | INDEPENDENT | Benchmark data pin in the launcher. 4.0 keeps it. |
| 369 | Doctor: name the GPU check images by digest | docker, area/cli | v3.2.0 | INDEPENDENT | Launcher doctor command. 4.0 keeps it. |
| 370 | Artifact verify: test the signature path and show "hash only" clearly | artifact, area/cli | v3.2.0 | INDEPENDENT | Artifact verification in the launcher. 4.0 keeps it. |
| 371 | CLI: find the ATLAS root without falling back to the working folder | reliability, area/cli | v3.2.0 | INDEPENDENT | Launcher root lookup. 4.0 keeps it. |
| 372 | V3 service: limit the request size and answer every parse error in one shape | reliability, area/v3 | v3.2.0 | CARRY-4.0 | The V3 service stays. A request limit and one error shape matter more behind a public endpoint. |
| 373 | Validate values from files and service replies before they are passed on | reliability, area/cli | v3.2.0 | INDEPENDENT | Launcher input validation. 4.0 keeps it. |
| 374 | Diagnostics bundle: filter service addresses and the calibration reply | area/cli | v3.2.0 | INDEPENDENT | Launcher diagnostics bundle. 4.0 keeps it. |
| 375 | Proxy: one table test for "who is asked" by tool and permission mode | reliability, area/proxy | v3.2.0 | REFERENCE-CLIENT | Permission table of the frozen harness. The client owns permissions in 4.0. |
| 379 | Sandbox image: supported Go and Node versions, installed from verified sources | dependencies, docker, area/sandbox | v3.2.0 | INDEPENDENT | Sandbox image toolchains. The scratch sandbox uses the same image. Pull request #1075 does it. |
| 410 | First install: check the release before it runs | security, area/install | v3.2.0 | INDEPENDENT | Install security. The split does not change it. |
| 412 | Bootstrap: the last two steps run as the user who owns the install | reliability, area/install | v3.2.0 | INDEPENDENT | Install bootstrap. The split does not change it. |
| 442 | Checks on a pull request: where to read what a red check means | none |  | INDEPENDENT | Contributor help for CI checks. The split does not change it. |
| 445 | Weekly cleanup: what the fixers would change on dev | none |  | INDEPENDENT | Automatic weekly cleanup report. The split does not change it. |
| 483 | Sandbox image: fixed versions and a checksum for what the build downloads | security, area/sandbox | v3.2.0 | INDEPENDENT | Sandbox image build security. The split does not change it. |
| 517 | Image scan: CRITICAL findings that have a fix | none |  | INDEPENDENT | Automatic image scan report. The split does not change it. |
| 546 | Translated docs: resync with the English versions | documentation, help wanted, area/docs |  | INDEPENDENT | Translations. Hold the pages that 4.0 will rewrite. |
| 674 | SETUP translations (ja, ko, zh-CN): new English text to translate | documentation, area/docs |  | INDEPENDENT | Translations. Hold the pages that 4.0 will rewrite. |
| 679 | Later reads in a session: refuse a workspace file that is not a regular file | reliability, area/proxy |  | REFERENCE-CLIENT | File reads belong to the tools of the frozen harness. |
| 697 | K3s: give llama-server the service token | security | v3.2.0 | INDEPENDENT | Deployment security. The endpoint still calls llama-server. |
| 726 | ROCm on K3s / Kubernetes | help wanted, platform/rocm |  | INDEPENDENT | Platform support. The split does not change it. |
| 731 | CodeQL: answer go/path-injection for a workspace-confined path in one declared place, instead of a dismissal per PR | security, area/ci, needs-triage |  | REFERENCE-CLIENT | The path code is the workspace confinement of the frozen harness. |
| 976 | Code health: no product function over complexity 15 | help wanted |  | REWRITE-4.0 | Limit it to kept code. On dev, the V3 service has 27 such functions, the launcher 24, the TUI 13, the proxy 10. |
| 977 | Code health: no test function over complexity 15 | help wanted |  | REWRITE-4.0 | Limit it to tests of kept code. 57 of the over-limit test functions are proxy tests. |
| 978 | Code health: each Sonar maintainability finding fixed or kept with a reason | help wanted |  | INDEPENDENT | Sonar findings. Accept findings in frozen code with a reason. |
| 979 | Code health: no open CodeQL alert | help wanted |  | INDEPENDENT | CodeQL alerts. Security work stays for all code that ships. |
| 980 | Code health: split the two files over 1,500 lines outside the proxy | area/v3, area/sandbox |  | CARRY-4.0 | 4.0 keeps both files. Pull requests #1047 and #1001 do the split. |
| 981 | Code health: size and complexity limits for shell, Kotlin, TypeScript and JavaScript | area/ci |  | INDEPENDENT | CI limits for other languages. Pull request #1048 does it. |
| 982 | Code health: the proxy gets the TUI's folder layout, then its shared state is untangled | area/proxy |  | REWRITE-4.0 | Keep step 1 only, as the freeze line (pull request #1052). Replace step 2 with extraction of the reused parts. |
| 983 | Code health: trace three past failures again before capability work | none |  | OBSOLETE | It is the gate of the cancelled sequence, and it traces failures in frozen code. |
| 1072 | Work turns finish without a file write request before approval | reliability, deferred, area/proxy |  | REFERENCE-CLIENT | Possible blocker for the demo. The cause is unknown. |

## 7. What I did not check

- I read all issue bodies. For #445 and #731 I read only the first part of a long body.
- I read the 16 comments of #35 only in part.
- I did not run #1072 on current dev, so I do not know if it still occurs.
- I did not verify that the `checks ran` and `govulncheck` failures have one cause on dev.
- I did not compare the replay job on dev with the acceptance criteria of #312.
- I did not read `docs/reference/ARCHITECTURE.md`. The description of 4.0 comes from the task brief.
- The line counts by file-name prefix are approximate. A prefix is not an exact boundary of a concern.

Source data (temporary files that are not kept): `issues.json`, `prs_full.json`, `bodies.txt`, `comments_core.txt`, `comments_other.txt`, `build_report.py`. The checks used a read-only clone of the branch dev.

Skipped: the report file itself (the Write tool refused it; Part B is the full text). Risk: the classes assume the 4.0 brief is the direction, and the records still show that decision as open.