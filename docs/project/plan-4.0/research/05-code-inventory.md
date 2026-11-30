# 05. ATLAS code inventory for the 4.0 endpoint split

Date: 2026-11-11. Source: `inferstep/ATLAS`, branch `dev`, commit `fca6942` (shallow clone, read only).

## 0. Summary

ATLAS 4.0 becomes an OpenAI-compatible chat-completions endpoint. The client owns the tools, the permissions and the workspace.
This report classifies each file for that split. It also names the coupling that the split must cut.

**Classes**

| Class | Meaning |
|---|---|
| ENDPOINT-KEEP | The endpoint uses the file as it is. |
| ENDPOINT-ADAPT | The endpoint needs the logic, but the file reads run state that the proxy's tool execution fills. |
| CLIENT-ONLY | The file executes tools, reads the workspace, or is the user interface. It belongs to the frozen reference client. |
| DELETE | The file has no function in 4.0 on the two sides of the boundary. |
| INFRA | Build, deploy, install, CI (continuous integration), repository tools. |

**Totals, non-test files (files / lines)**

| Class | All file types | Source code only (`.go .py .ts .kt .js .sh`) |
|---|---|---|
| ENDPOINT-KEEP | 106 / 25,126 | 93 / 24,781 |
| ENDPOINT-ADAPT | 79 / 39,476 | 78 / 39,358 |
| CLIENT-ONLY | 60 / 26,735 | 57 / 26,586 |
| DELETE | 75 / 17,394 | 42 / 8,960 |
| INFRA | 184 / 44,675 | 92 / 31,800 |
| All | 504 / 153,406 | 362 / 131,485 |

**Totals, test files and fixtures, by the class of the code under test (files / lines)**

| Class | Files / lines |
|---|---|
| ENDPOINT-KEEP | 121 / 25,581 |
| ENDPOINT-ADAPT | 139 / 56,970 |
| CLIENT-ONLY | 118 / 54,193 |
| DELETE | 49 / 8,944 |
| INFRA | 113 / 29,134 |
| All | 540 / 174,822 |

**The proxy (`services/proxy`), 112 Go files, 50,013 lines**

| Class | Files / lines | Share of lines |
|---|---|---|
| ENDPOINT-KEEP | 22 / 6,349 | 13% |
| ENDPOINT-ADAPT | 56 / 26,633 | 53% |
| CLIENT-ONLY | 34 / 17,031 | 34% |

Three facts decide the plan:

1. Only 13% of the proxy moves to the endpoint without a change. 53% needs its inputs changed.
2. The run state lives for one HTTP request today. In the endpoint, one task spans many requests, and the protocol has no session identifier.
3. The gates read facts from disk and from structured tool results. A transcript gives text and order, not bytes and exit codes.

## 1. Thread 1: classification of every file

### 1.0 Method and limits

- A temporary script, `inventory.py`, held the class of each file and computed all totals from `wc -l` style line counts. The script is not kept.
- The tables in 1.1 to 1.16 are the output of that script. No total is typed by hand.
- The class of a proxy file comes from its header comment, its function list, and its references to `AgentContext` and `runState`. I read these files in full: `loop_state.go`, `gates_exit.go`, `loop_end.go`, `gates_ledger.go`, `main.go`, `internal/taskcontract/task_contract.go`, `internal/wire/messages.go`. I did not read each of the other files in full.
- A test file takes the class of the code that it tests. The script maps a test to its code by file name stem, with a short list of exceptions.
- DELETE for `clients/extensions` (the VS Code and JetBrains extensions) is a recommendation, not a decision. They are second and third front ends of a client that 4.0 freezes. If the owner keeps them, they move to CLIENT-ONLY.
- The line count of `clients/extensions` includes `package-lock.json` (5,709 lines) and a binary `gradle-wrapper.jar` (counted as 147 lines). Table 1.3 excludes these.
- The root file `docker-compose.yml` (592 lines) is INFRA. It is outside the listed directories, so the totals do not include it.
- `services/proxy` has 112 non-test Go files: 84 in the root package and 28 in 11 `internal` packages. The count 115 in table 1.1 adds `Dockerfile`, `README.md` and `go.mod`.

### 1.1 Totals for non-test files, per directory and class

Each cell gives files / lines.

| Directory | ENDPOINT-KEEP | ENDPOINT-ADAPT | CLIENT-ONLY | DELETE | INFRA | All |
|---|---|---|---|---|---|---|
| `.github` | - | - | - | - | 31 / 4,866 | 31 / 4,866 |
| `.github/workflows` | - | - | - | 2 / 292 | 30 / 3,878 | 32 / 4,170 |
| `atlas` | 13 / 3,171 | - | 2 / 274 | - | 35 / 14,280 | 50 / 17,725 |
| `clients/extensions` | - | - | - | 73 / 17,102 | - | 73 / 17,102 |
| `clients/tui` | - | - | 22 / 8,932 | - | - | 22 / 8,932 |
| `deploy` | - | - | - | - | 10 / 826 | 10 / 826 |
| `scripts` | 3 / 575 | 16 / 4,193 | - | - | 59 / 17,347 | 78 / 22,115 |
| `services/geometric-lens` | 32 / 4,632 | - | - | - | 4 / 917 | 36 / 5,549 |
| `services/inference` | - | - | - | - | 5 / 1,073 | 5 / 1,073 |
| `services/proxy` | 22 / 6,349 | 56 / 26,633 | 34 / 17,031 | - | 3 / 136 | 115 / 50,149 |
| `services/sandbox` | 6 / 1,296 | 1 / 1,988 | - | - | 4 / 1,157 | 11 / 4,441 |
| `services/v3-service` | 30 / 9,103 | 6 / 6,662 | 2 / 498 | - | 3 / 195 | 41 / 16,458 |
| **Total** | **106 / 25,126** | **79 / 39,476** | **60 / 26,735** | **75 / 17,394** | **184 / 44,675** | **504 / 153,406** |

### 1.2 Totals for test files and fixtures, per directory and class of the code under test

Each cell gives files / lines.

| Directory | ENDPOINT-KEEP | ENDPOINT-ADAPT | CLIENT-ONLY | DELETE | INFRA | All |
|---|---|---|---|---|---|---|
| `clients/extensions` | - | - | - | 46 / 8,432 | - | 46 / 8,432 |
| `clients/tui` | - | - | 21 / 3,859 | - | - | 21 / 3,859 |
| `scripts` | - | 11 / 7,570 | - | - | - | 11 / 7,570 |
| `services/geometric-lens` | 22 / 2,714 | - | - | - | - | 22 / 2,714 |
| `services/proxy` | 16 / 5,679 | 85 / 40,812 | 59 / 26,167 | - | - | 160 / 72,658 |
| `services/v3-service` | 1 / 1,016 | - | - | - | - | 1 / 1,016 |
| `tests` | 82 / 16,172 | 43 / 8,588 | 38 / 24,167 | 3 / 512 | 113 / 29,134 | 279 / 78,573 |
| **Total** | **121 / 25,581** | **139 / 56,970** | **118 / 54,193** | **49 / 8,944** | **113 / 29,134** | **540 / 174,822** |

### 1.3 Totals for non-test source code only (.go .py .ts .kt .js .sh)

Each cell gives files / lines.

| Directory | ENDPOINT-KEEP | ENDPOINT-ADAPT | CLIENT-ONLY | DELETE | INFRA | All |
|---|---|---|---|---|---|---|
| `atlas` | 12 / 3,100 | - | 2 / 274 | - | 35 / 14,280 | 49 / 17,654 |
| `clients/extensions` | - | - | - | 42 / 8,960 | - | 42 / 8,960 |
| `clients/tui` | - | - | 19 / 8,783 | - | - | 19 / 8,783 |
| `scripts` | 3 / 575 | 15 / 4,075 | - | - | 56 / 17,275 | 74 / 21,925 |
| `services/geometric-lens` | 20 / 4,358 | - | - | - | - | 20 / 4,358 |
| `services/inference` | - | - | - | - | 1 / 245 | 1 / 245 |
| `services/proxy` | 22 / 6,349 | 56 / 26,633 | 34 / 17,031 | - | - | 112 / 50,013 |
| `services/sandbox` | 6 / 1,296 | 1 / 1,988 | - | - | - | 7 / 3,284 |
| `services/v3-service` | 30 / 9,103 | 6 / 6,662 | 2 / 498 | - | - | 38 / 16,263 |
| **Total** | **93 / 24,781** | **78 / 39,358** | **57 / 26,586** | **42 / 8,960** | **92 / 31,800** | **362 / 131,485** |

### 1.4 `services/proxy`: every non-test file

| File | Lines | Class | What it holds / what changes |
|---|---|---|---|
| `Dockerfile` | 47 | INFRA | Build file or README. |
| `README.md` | 86 | INFRA | Build file or README. |
| `candidate_advisory_policy.go` | 327 | ENDPOINT-ADAPT | Pure rule. Its evidence inputs change to transcript and scratch-sandbox evidence. |
| `candidate_attribution.go` | 348 | ENDPOINT-ADAPT | Observe-only record. Re-key from write_file route entry to code-producing turn. |
| `candidate_authorization.go` | 602 | ENDPOINT-ADAPT | Target ownership comes from the client's tool call. The workspace-state binding has no source. |
| `candidate_automatic.go` | 156 | ENDPOINT-ADAPT | Decision stays. 'May land' becomes 'may replace the model's tool-call content in the response'. |
| `candidate_capture_only.go` | 150 | ENDPOINT-ADAPT | Invariant stays: captured candidate bytes never reach the response. |
| `candidate_contract_gate.go` | 57 | ENDPOINT-KEEP | Evidence envelope validation. No run state. |
| `candidate_feasibility.go` | 340 | ENDPOINT-ADAPT | Observe-only. Its header says nothing consults it. Delete candidate when the acquisition ends. |
| `candidate_grant.go` | 715 | CLIENT-ONLY | One-use grant that binds bytes to a workspace state for a disk write. |
| `candidate_mutation_scope.go` | 276 | ENDPOINT-ADAPT | Reads the model's tool call. Needs a map from each client's tool schema to path and content. |
| `candidate_mutation_target.go` | 92 | ENDPOINT-ADAPT | Same: one path from the parsed tool-call arguments of the client's tool. |
| `candidate_policy.go` | 136 | ENDPOINT-ADAPT | The one delivery rule. Output is a response substitution, not a disk write. |
| `candidate_provenance.go` | 80 | ENDPOINT-ADAPT | Provenance text moves from the run summary to the event stream. |
| `candidate_reachability.go` | 200 | ENDPOINT-ADAPT | Observe-only route record. Re-key to the turn. |
| `candidate_route_disposition.go` | 215 | ENDPOINT-ADAPT | Route lifecycle record. The licence half (grant) goes away. |
| `candidate_route_entry.go` | 62 | ENDPOINT-ADAPT | One entry per code-producing turn in place of one per write_file call. |
| `delivery.go` | 695 | CLIENT-ONLY | Turns an authorization into bytes on disk. |
| `delivery_edit_route.go` | 409 | CLIENT-ONLY | Candidate delivery for the proxy's four edit tools. |
| `delivery_handoff.go` | 159 | CLIENT-ONLY | Tells the model that landed bytes differ from sent bytes. The endpoint substitutes before the client sees the reply. |
| `delivery_settlement.go` | 270 | CLIENT-ONLY | Settles artifact_exists after the disk write. |
| `delivery_v3_fallback.go` | 92 | ENDPOINT-ADAPT | V3 failure passes the model's own bytes through. Drop the disk-write half. |
| `evidence_candidate_staging.go` | 350 | ENDPOINT-ADAPT | Stages candidates in the sandbox. The snapshot must come from transcript files, not the /workspace bind mount. |
| `evidence_staged_command.go` | 173 | ENDPOINT-ADAPT | Runs declared commands against candidate bytes. Same change as staging. |
| `evidence_staging_contract.go` | 388 | ENDPOINT-KEEP | Typed transport and closed vocabulary. No run state. |
| `evidence_syntax.go` | 227 | ENDPOINT-ADAPT | Proxy-produced syntax evidence. Sandbox /syntax-check needs no workspace. Drop AgentContext use. |
| `evidence_verification.go` | 293 | ENDPOINT-ADAPT | Evidence that a client-required command ran. The run now happens in the client. Only command text and result text are visible. |
| `evidence_wiring.go` | 447 | ENDPOINT-ADAPT | Call sites of the evidence producers move from the tool executor to the turn handler. |
| `gates.go` | 1295 | ENDPOINT-ADAPT | Split. Keep the structural-unresolved and syntax checks on proposed content. recordLedgerEffect (disk re-read) stays with the client. |
| `gates_background_jobs.go` | 172 | CLIENT-ONLY | Sandbox /jobs state of the session. |
| `gates_completion.go` | 129 | ENDPOINT-ADAPT | claimsUniversal is pure text. verifyCompletionClaims walks the disk and needs a transcript file set. |
| `gates_edit_requests.go` | 635 | ENDPOINT-ADAPT | Checks on an edit request before it applies. The file body must come from the transcript. |
| `gates_exit.go` | 1233 | ENDPOINT-ADAPT | Exit gates and runState. See the gate table. State is rebuilt from the transcript each request. |
| `gates_ledger.go` | 546 | ENDPOINT-ADAPT | Ledger keyed by path. Hash comes from tool-call content, not from disk. Restoration (checkpoint bytes) goes away. |
| `gates_syntax_rejection.go` | 275 | ENDPOINT-ADAPT | Rejection texts. Used for internal regeneration in place of a tool result. |
| `gates_workspace_alignment.go` | 136 | CLIENT-ONLY | Probe that the proxy and the sandbox see the same /workspace. |
| `gates_workspace_observation.go` | 217 | CLIENT-ONLY | Workspace snapshot diff after a shell command. |
| `go.mod` | 3 | INFRA | Build file or README. |
| `guardrails.go` | 1428 | ENDPOINT-ADAPT | Split. decideVerificationDemand and coverage logic go to the endpoint. Protected paths and disk checks stay. |
| `guardrails_permissions.go` | 997 | CLIENT-ONLY | Permission system. The client owns permissions. |
| `guardrails_reply.go` | 604 | ENDPOINT-ADAPT | Reply-text gates. Read set and shown spans come from the transcript. |
| `guardrails_shell.go` | 353 | CLIENT-ONLY | Command policy for run_command. The client owns execution. |
| `guardrails_summaries.go` | 319 | ENDPOINT-ADAPT | Abnormal-end summaries. deliverablesDemonstrablyValid reads the ledger. |
| `guardrails_tool_hints.go` | 113 | CLIENT-ONLY | Repair hints for the proxy's own tools. |
| `guardrails_verification_gate.go` | 423 | ENDPOINT-ADAPT | Which runs count as verification. Works on command text. Result fields need a parser per client. |
| `guardrails_write.go` | 624 | ENDPOINT-ADAPT | Content checks on a proposed write. Pure. Applied to the response before it is sent. |
| `internal/assetlint/findings.go` | 177 | ENDPOINT-ADAPT | Asset-graph lint walks the disk through workspacefs. Needs an in-memory file set. |
| `internal/assetlint/lint.go` | 349 | ENDPOINT-ADAPT | Asset-graph lint walks the disk through workspacefs. Needs an in-memory file set. |
| `internal/fencing/framing.go` | 305 | ENDPOINT-KEEP | Fenced-payload framing. Pure. |
| `internal/logsafe/filter.go` | 67 | ENDPOINT-KEEP | Log filter. |
| `internal/logsafe/logsafe.go` | 177 | ENDPOINT-KEEP | Log filter. |
| `internal/memoryenvelope/envelope.go` | 251 | ENDPOINT-KEEP | Deployment memory fit check. |
| `internal/projectcontext/sample.go` | 162 | ENDPOINT-ADAPT | Samples project files from disk for a V3 request. Needs transcript files. |
| `internal/shadowcapture/sink.go` | 290 | ENDPOINT-KEEP | Private capture sink. |
| `internal/shellcmd/command_evidence.go` | 1480 | ENDPOINT-KEEP | Reads a shell command. Holds no run state. |
| `internal/shellcmd/destructive.go` | 184 | ENDPOINT-KEEP | Reads a shell command. Holds no run state. |
| `internal/shellcmd/shell_wrapper.go` | 582 | ENDPOINT-KEEP | Reads a shell command. Holds no run state. |
| `internal/taskcontract/obligation_kinds.go` | 408 | ENDPOINT-KEEP | Contract, obligation and verification vocabulary. |
| `internal/taskcontract/task_contract.go` | 203 | ENDPOINT-KEEP | Contract, obligation and verification vocabulary. |
| `internal/taskcontract/verification_requirements.go` | 301 | ENDPOINT-KEEP | Contract, obligation and verification vocabulary. |
| `internal/v3client/client.go` | 357 | ENDPOINT-KEEP | Client for /v3/generate and /v3/plan. |
| `internal/wire/events.go` | 56 | ENDPOINT-KEEP | Event envelope. |
| `internal/wire/execution_outcome.go` | 138 | ENDPOINT-KEEP | How an untrusted command ended. |
| `internal/wire/messages.go` | 308 | ENDPOINT-ADAPT | ModelResponse and ToolResult. Add the OpenAI message and tool_calls shapes. |
| `internal/wire/tool_classification.go` | 162 | ENDPOINT-ADAPT | ToolEffect per tool. Needs a classification of each client's tools. |
| `internal/wire/tool_io.go` | 321 | CLIENT-ONLY | Argument and output shapes of the proxy's tools. RunCommandOutput is read by gates. |
| `internal/wire/v3.go` | 436 | ENDPOINT-KEEP | V3 evidence envelope transport. |
| `internal/workspacefs/confined_dir.go` | 156 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/file_kind.go` | 104 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/file_kind_other.go` | 9 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/file_kind_unix.go` | 16 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/object_handle_linux.go` | 103 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/object_handle_other.go` | 25 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `internal/workspacefs/sandbox_subdir.go` | 23 | CLIENT-ONLY | Confined directory reads and file identity on the host. |
| `lens.go` | 805 | ENDPOINT-ADAPT | Per-write scoring keys on proxy tool names. Calibration status surface stays. |
| `lens_identity.go` | 101 | ENDPOINT-KEEP | Identity header of the proxy's own lens call. |
| `lens_required.go` | 207 | ENDPOINT-ADAPT | Lens-required rule stays. The stop path changes from run end to an HTTP error. |
| `loop.go` | 1412 | ENDPOINT-ADAPT | Ordered check table. Keep the mechanism and the reply, exit and completion phases. About 60 other phases are client phases. |
| `loop_body_coverage.go` | 130 | ENDPOINT-ADAPT | BodySeen and BodyShown. Fed from read results in the transcript. |
| `loop_checks.go` | 958 | CLIENT-ONLY | Checks a tool call passes before it runs. |
| `loop_detectors.go` | 1046 | ENDPOINT-ADAPT | Repetition detectors work on the transcript. The steers that read disk (missingFileSteer, readOffendingLine) stay. |
| `loop_end.go` | 1131 | ENDPOINT-ADAPT | Completion rows and finalizer. Disk and sandbox reads (fileSHA256, settleBackgroundHazard) go away. |
| `loop_project.go` | 830 | CLIENT-ONLY | Project detection and workspace path resolution from disk. |
| `loop_recovery.go` | 1149 | CLIENT-ONLY | Recoveries inside the turn loop. |
| `loop_repair.go` | 376 | ENDPOINT-ADAPT | Open-repair state. Parse the last written content from the transcript in place of the disk file. |
| `loop_results.go` | 939 | CLIENT-ONLY | Runs a tool call and answers its result. |
| `loop_state.go` | 770 | ENDPOINT-ADAPT | AgentContext. Drop workspaceSafety, backgroundWork, deliveryGrants. Rebuild the rest from the transcript. |
| `loop_turn.go` | 876 | CLIENT-ONLY | One turn of the agent loop. |
| `main.go` | 1077 | ENDPOINT-ADAPT | Server, auth and routes. A real /v1/chat/completions handler replaces handlePassthrough. /v1/agent, /workspace, /v1/permission leave. |
| `model_call.go` | 1241 | ENDPOINT-ADAPT | llama-server call and stream. Remove AgentContext coupling. Add OpenAI stream output. |
| `model_cut_call.go` | 366 | ENDPOINT-ADAPT | A cut-off tool call is never sent on. Becomes a response gate. |
| `model_fenced_channel.go` | 549 | ENDPOINT-ADAPT | Fenced sub-call for file bodies. The endpoint encodes the body into tool_calls JSON itself. |
| `model_old_str_watch.go` | 304 | CLIENT-ONLY | Checks a streaming old_str against the file on disk. |
| `model_prompt.go` | 454 | ENDPOINT-ADAPT | System prompt and token budget. Becomes the context compiler over the client's messages. |
| `model_reply.go` | 572 | ENDPOINT-ADAPT | Parses the model reply. Output maps to an OpenAI message with tool_calls. |
| `plan_gates.go` | 558 | ENDPOINT-ADAPT | Plan adherence by tool name and target. Needs the client tool map. revisePlan samples the disk. |
| `plan_generation.go` | 135 | ENDPOINT-ADAPT | Asks V3 for a plan. Project sample and file list come from the transcript. |
| `server_agent.go` | 498 | CLIENT-ONLY | /v1/agent and /cancel. |
| `server_client_requests.go` | 44 | ENDPOINT-KEEP | Request-form filter (JSON body, no Origin header). |
| `server_events.go` | 176 | ENDPOINT-KEEP | Typed event broker for /events. |
| `server_service_answer.go` | 47 | ENDPOINT-KEEP | Size bound on answers from the services. |
| `task_intake.go` | 528 | ENDPOINT-ADAPT | Task contract validation. The contract is derived from the transcript when the client sends none. |
| `task_obligation_kinds.go` | 221 | ENDPOINT-ADAPT | Obligations derived from decisions and the ledger. Ledger input changes. |
| `task_obligations.go` | 132 | ENDPOINT-ADAPT | Source of a run's obligations. Same. |
| `task_tier.go` | 301 | ENDPOINT-KEEP | Tier classifier. Pure function of the message text. |
| `tool_args.go` | 396 | CLIENT-ONLY | Canonical reading of proxy tool arguments. |
| `tool_background.go` | 452 | CLIENT-ONLY | run_background, tail_background, stop_background. |
| `tool_edit.go` | 1356 | CLIENT-ONLY | edit_file, insert_after, replace_lines. |
| `tool_files.go` | 354 | CLIENT-ONLY | delete_file, move_file. |
| `tool_read.go` | 1105 | CLIENT-ONLY | read_file, outline_file, search_files, list_directory, find_file. |
| `tool_schema.go` | 292 | ENDPOINT-ADAPT | Output grammar and prompt section. Generated from the client's tools array, not the proxy registry. |
| `tool_structural_edit.go` | 548 | CLIENT-ONLY | structural_edit tool. |
| `tool_write.go` | 949 | CLIENT-ONLY | write_file tool and the atomic write. |
| `tool_write_v3.go` | 1396 | ENDPOINT-ADAPT | Builds the V3 request for a write. project_context comes from the transcript. The route end is a response substitution. |
| `tools.go` | 1324 | CLIENT-ONLY | Tool registry and executeToolCall. |

### 1.5 `services/proxy`: every test file, with the class of the code it tests

| Test file | Lines | Class of code under test |
|---|---|---|
| `audit_confined_dir_test.go` | 198 | CLIENT-ONLY |
| `audit_file_kind_test.go` | 662 | CLIENT-ONLY |
| `audit_fuzz_test.go` | 555 | CLIENT-ONLY |
| `audit_logsafe_test.go` | 210 | ENDPOINT-KEEP |
| `audit_removed_switches_test.go` | 72 | ENDPOINT-ADAPT |
| `candidate_advisory_bounds_test.go` | 191 | ENDPOINT-ADAPT |
| `candidate_attribution_test.go` | 719 | ENDPOINT-ADAPT |
| `candidate_authorization_test.go` | 921 | ENDPOINT-ADAPT |
| `candidate_automatic_test.go` | 573 | ENDPOINT-ADAPT |
| `candidate_capture_only_test.go` | 395 | ENDPOINT-ADAPT |
| `candidate_contract_gate_test.go` | 882 | ENDPOINT-KEEP |
| `candidate_declared_ownership_test.go` | 430 | ENDPOINT-ADAPT |
| `candidate_feasibility_corpus_test.go` | 288 | ENDPOINT-ADAPT |
| `candidate_feasibility_test.go` | 413 | ENDPOINT-ADAPT |
| `candidate_grant_test.go` | 871 | CLIENT-ONLY |
| `candidate_mutation_scope_test.go` | 411 | ENDPOINT-ADAPT |
| `candidate_mutation_target_test.go` | 401 | ENDPOINT-ADAPT |
| `candidate_observe_only_test.go` | 363 | ENDPOINT-ADAPT |
| `candidate_policy_audit_test.go` | 322 | ENDPOINT-ADAPT |
| `candidate_policy_test.go` | 475 | ENDPOINT-ADAPT |
| `candidate_reachability_matrix_test.go` | 634 | ENDPOINT-ADAPT |
| `candidate_reachability_test.go` | 813 | ENDPOINT-ADAPT |
| `candidate_route_disposition_test.go` | 467 | ENDPOINT-ADAPT |
| `candidate_route_entry_test.go` | 191 | ENDPOINT-ADAPT |
| `candidate_unavailable_evidence_test.go` | 248 | ENDPOINT-ADAPT |
| `delivery_agreement_test.go` | 487 | CLIENT-ONLY |
| `delivery_content_integrity_test.go` | 554 | CLIENT-ONLY |
| `delivery_edit_route_accounting_test.go` | 535 | CLIENT-ONLY |
| `delivery_edit_route_matrix_test.go` | 369 | CLIENT-ONLY |
| `delivery_edit_route_test.go` | 165 | CLIENT-ONLY |
| `delivery_handoff_boundary_test.go` | 459 | CLIENT-ONLY |
| `delivery_registry_test.go` | 299 | CLIENT-ONLY |
| `delivery_settlement_test.go` | 404 | CLIENT-ONLY |
| `delivery_test.go` | 840 | CLIENT-ONLY |
| `delivery_v3_fallback_test.go` | 119 | ENDPOINT-ADAPT |
| `evidence_candidate_staging_test.go` | 735 | ENDPOINT-ADAPT |
| `evidence_command_test.go` | 486 | ENDPOINT-KEEP |
| `evidence_execution_outcome_test.go` | 387 | ENDPOINT-KEEP |
| `evidence_matrix_test.go` | 459 | ENDPOINT-ADAPT |
| `evidence_separation_guards_test.go` | 243 | ENDPOINT-ADAPT |
| `evidence_separation_test.go` | 319 | ENDPOINT-ADAPT |
| `evidence_staged_command_test.go` | 234 | ENDPOINT-ADAPT |
| `evidence_staging_contract_test.go` | 466 | ENDPOINT-KEEP |
| `evidence_staging_integration_test.go` | 393 | ENDPOINT-ADAPT |
| `evidence_syntax_check_status_test.go` | 149 | ENDPOINT-ADAPT |
| `evidence_syntax_test.go` | 407 | ENDPOINT-ADAPT |
| `evidence_verification_requirements_test.go` | 293 | ENDPOINT-KEEP |
| `evidence_verification_test.go` | 558 | ENDPOINT-ADAPT |
| `evidence_wiring_test.go` | 743 | ENDPOINT-ADAPT |
| `gates_check_outcome_test.go` | 415 | ENDPOINT-ADAPT |
| `gates_completion_test.go` | 115 | ENDPOINT-ADAPT |
| `gates_edit_requests_test.go` | 464 | ENDPOINT-ADAPT |
| `gates_exit_server_start_test.go` | 80 | ENDPOINT-ADAPT |
| `gates_exit_spent_test.go` | 318 | ENDPOINT-ADAPT |
| `gates_exit_test.go` | 252 | ENDPOINT-ADAPT |
| `gates_ledger_test.go` | 367 | ENDPOINT-ADAPT |
| `gates_structural_reachability_test.go` | 169 | ENDPOINT-ADAPT |
| `gates_syntax_rejection_test.go` | 192 | ENDPOINT-ADAPT |
| `gates_test.go` | 866 | ENDPOINT-ADAPT |
| `gates_workspace_alignment_test.go` | 80 | CLIENT-ONLY |
| `gates_workspace_observation_test.go` | 345 | CLIENT-ONLY |
| `guardrails_command_names_test.go` | 77 | CLIENT-ONLY |
| `guardrails_deletion_identity_linux_test.go` | 559 | CLIENT-ONLY |
| `guardrails_grounded_guidance_test.go` | 208 | CLIENT-ONLY |
| `guardrails_object_hold_test.go` | 21 | CLIENT-ONLY |
| `guardrails_permission_refusal_test.go` | 272 | CLIENT-ONLY |
| `guardrails_permissions_test.go` | 1606 | CLIENT-ONLY |
| `guardrails_reply_test.go` | 857 | ENDPOINT-ADAPT |
| `guardrails_shell_test.go` | 490 | CLIENT-ONLY |
| `guardrails_summaries_test.go` | 138 | ENDPOINT-ADAPT |
| `guardrails_test.go` | 493 | ENDPOINT-ADAPT |
| `guardrails_tool_hints_test.go` | 142 | CLIENT-ONLY |
| `guardrails_verification_gate_test.go` | 313 | ENDPOINT-ADAPT |
| `guardrails_write_test.go` | 305 | ENDPOINT-ADAPT |
| `internal/assetlint/lint_test.go` | 181 | ENDPOINT-ADAPT |
| `internal/fencing/framing_test.go` | 276 | ENDPOINT-KEEP |
| `internal/logsafe/logsafe_test.go` | 275 | ENDPOINT-KEEP |
| `internal/memoryenvelope/envelope_test.go` | 232 | ENDPOINT-KEEP |
| `internal/projectcontext/sample_test.go` | 233 | ENDPOINT-ADAPT |
| `internal/shadowcapture/sink_test.go` | 392 | ENDPOINT-KEEP |
| `internal/shellcmd/shellcmd_test.go` | 317 | ENDPOINT-KEEP |
| `internal/taskcontract/taskcontract_test.go` | 96 | ENDPOINT-KEEP |
| `internal/v3client/client_test.go` | 406 | ENDPOINT-KEEP |
| `internal/wire/wire_test.go` | 61 | ENDPOINT-ADAPT |
| `internal/workspacefs/confined_dir_test.go` | 144 | CLIENT-ONLY |
| `internal/workspacefs/sandbox_subdir_test.go` | 34 | CLIENT-ONLY |
| `lens_identity_test.go` | 361 | ENDPOINT-KEEP |
| `lens_required_test.go` | 326 | ENDPOINT-ADAPT |
| `lens_test.go` | 490 | ENDPOINT-ADAPT |
| `loop_ban_blackbox_test.go` | 323 | CLIENT-ONLY |
| `loop_body_coverage_test.go` | 288 | ENDPOINT-ADAPT |
| `loop_detector_background_hazard_test.go` | 660 | CLIENT-ONLY |
| `loop_detector_broken_artifact_test.go` | 557 | ENDPOINT-ADAPT |
| `loop_detector_mutation_debt_test.go` | 737 | ENDPOINT-ADAPT |
| `loop_detector_write_steering_test.go` | 662 | ENDPOINT-ADAPT |
| `loop_detectors_test.go` | 2718 | ENDPOINT-ADAPT |
| `loop_project_test.go` | 494 | CLIENT-ONLY |
| `loop_repair_test.go` | 331 | ENDPOINT-ADAPT |
| `loop_repetition_allowance_test.go` | 323 | ENDPOINT-ADAPT |
| `loop_state_test.go` | 614 | ENDPOINT-ADAPT |
| `loop_test.go` | 3635 | CLIENT-ONLY |
| `main_test.go` | 4234 | ENDPOINT-ADAPT |
| `model_counted_loop_test.go` | 162 | ENDPOINT-ADAPT |
| `model_cut_call_test.go` | 311 | ENDPOINT-ADAPT |
| `model_fenced_channel_test.go` | 1452 | ENDPOINT-ADAPT |
| `model_fenced_preflight_test.go` | 258 | ENDPOINT-ADAPT |
| `model_fenced_proposal_test.go` | 976 | ENDPOINT-ADAPT |
| `model_fenced_recovery_test.go` | 696 | ENDPOINT-ADAPT |
| `model_fenced_repetition_test.go` | 533 | ENDPOINT-ADAPT |
| `model_fenced_subcall_test.go` | 331 | ENDPOINT-ADAPT |
| `model_fenced_watchdog_test.go` | 328 | ENDPOINT-ADAPT |
| `model_json_escape_test.go` | 27 | ENDPOINT-ADAPT |
| `model_old_str_watch_test.go` | 347 | CLIENT-ONLY |
| `model_prompt_progress_test.go` | 77 | ENDPOINT-ADAPT |
| `model_reply_test.go` | 115 | ENDPOINT-ADAPT |
| `model_slot_erase_test.go` | 141 | ENDPOINT-ADAPT |
| `plan_context_test.go` | 86 | ENDPOINT-ADAPT |
| `plan_gates_test.go` | 531 | ENDPOINT-ADAPT |
| `server_events_test.go` | 551 | ENDPOINT-KEEP |
| `server_service_answer_test.go` | 49 | ENDPOINT-KEEP |
| `task_exploration_budget_test.go` | 52 | CLIENT-ONLY |
| `task_obligation_kinds_test.go` | 665 | ENDPOINT-ADAPT |
| `task_obligations_test.go` | 407 | ENDPOINT-ADAPT |
| `task_readonly_enforcement_test.go` | 53 | CLIENT-ONLY |
| `testdata/captured_prefixed_edit.json` | 6 | CLIENT-ONLY |
| `testdata/flask_cut_response.json` | 1 | ENDPOINT-ADAPT |
| `testdata/lens_invocation_vectors.json` | 68 | ENDPOINT-ADAPT |
| `testdata/s_answer.txt` | 6 | CLIENT-ONLY |
| `testdata/s_fixture/cache.py` | 22 | CLIENT-ONLY |
| `testdata/s_fixture/catalog.py` | 9 | CLIENT-ONLY |
| `testdata/s_fixture/keys.py` | 11 | CLIENT-ONLY |
| `testdata/s_fixture/orders.py` | 21 | CLIENT-ONLY |
| `testdata/s_fixture/pricing.py` | 22 | CLIENT-ONLY |
| `tool_args_test.go` | 642 | CLIENT-ONLY |
| `tool_background_test.go` | 636 | CLIENT-ONLY |
| `tool_edit_contract_test.go` | 271 | CLIENT-ONLY |
| `tool_edit_own_write_staleness_test.go` | 157 | CLIENT-ONLY |
| `tool_edit_replace_lines_test.go` | 105 | CLIENT-ONLY |
| `tool_effect_deletion_test.go` | 837 | CLIENT-ONLY |
| `tool_effect_ledger_test.go` | 827 | ENDPOINT-ADAPT |
| `tool_effect_test.go` | 861 | CLIENT-ONLY |
| `tool_policy_test.go` | 188 | CLIENT-ONLY |
| `tool_read_test.go` | 190 | CLIENT-ONLY |
| `tool_result_contract_test.go` | 618 | ENDPOINT-ADAPT |
| `tool_structural_edit_settlement_test.go` | 141 | CLIENT-ONLY |
| `tool_structural_edit_test.go` | 74 | CLIENT-ONLY |
| `tool_write_debug_route_test.go` | 528 | CLIENT-ONLY |
| `tool_write_direct_route_test.go` | 305 | CLIENT-ONLY |
| `tool_write_forward_test.go` | 566 | CLIENT-ONLY |
| `tool_write_fs_failure_test.go` | 208 | CLIENT-ONLY |
| `tool_write_new_file_route_test.go` | 155 | CLIENT-ONLY |
| `tool_write_path_matrix_test.go` | 426 | CLIENT-ONLY |
| `tool_write_v3_bridge_test.go` | 673 | ENDPOINT-ADAPT |
| `tool_write_v3_fallback_test.go` | 459 | ENDPOINT-ADAPT |
| `tool_write_v3_offending_line_test.go` | 66 | ENDPOINT-ADAPT |
| `tool_write_v3_preflight_test.go` | 414 | ENDPOINT-ADAPT |
| `tool_write_v3_success_test.go` | 805 | ENDPOINT-ADAPT |
| `tool_write_validation_overlay_test.go` | 104 | CLIENT-ONLY |
| `tool_write_workspace_confined_test.go` | 134 | CLIENT-ONLY |
| `tools_test.go` | 3602 | CLIENT-ONLY |

### 1.6 `services/v3-service`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `Dockerfile` | 77 | INFRA |  |
| `adapters.py` | 1261 | ENDPOINT-ADAPT | SANDBOX_WORKSPACE_ROOT (line 27) and the /shell overlay client (line 865). |
| `candidate_records.py` | 316 | ENDPOINT-KEEP |  |
| `contract.py` | 455 | ENDPOINT-KEEP |  |
| `edit_checks.py` | 302 | CLIENT-ONLY | Refusals after a structural_edit splice. Imported by symbols.py. |
| `embedded_script.py` | 704 | ENDPOINT-KEEP |  |
| `grammars.py` | 250 | ENDPOINT-KEEP |  |
| `graph/__init__.py` | 62 | ENDPOINT-KEEP |  |
| `graph/analyses.py` | 219 | ENDPOINT-KEEP |  |
| `graph/cache.py` | 82 | ENDPOINT-KEEP |  |
| `graph/context.py` | 123 | ENDPOINT-KEEP |  |
| `graph/extract.py` | 417 | ENDPOINT-KEEP |  |
| `graph/resolve.py` | 71 | ENDPOINT-KEEP |  |
| `graph/resolve_calls.py` | 152 | ENDPOINT-KEEP |  |
| `graph/types.py` | 100 | ENDPOINT-KEEP |  |
| `main.py` | 1099 | ENDPOINT-ADAPT | Routes. /v3/generate and /v3/plan take working_dir. /internal/structural_edit serves a proxy tool only. |
| `node_splice.py` | 196 | CLIENT-ONLY | Splice for the structural_edit tool. Imported by symbols.py. |
| `pipeline.py` | 2700 | ENDPOINT-ADAPT | DEFAULT_WORKING_DIR = /workspace (line 61). Build verification passes working_dir to the sandbox. |
| `planning.py` | 659 | ENDPOINT-ADAPT | Plan prompt takes working_dir and existing_files from the proxy. |
| `private_values.py` | 69 | ENDPOINT-KEEP |  |
| `requirements-lock.txt` | 98 | INFRA |  |
| `requirements.txt` | 20 | INFRA |  |
| `runtime_verification.py` | 151 | ENDPOINT-ADAPT | Compares Python initialization in the sandbox environment under working_dir. |
| `scoring.py` | 792 | ENDPOINT-ADAPT | Build verification 'snapshots the real /workspace inside the sandbox' (line 564). |
| `stage_telemetry.py` | 109 | ENDPOINT-KEEP |  |
| `stages/__init__.py` | 4 | ENDPOINT-KEEP |  |
| `stages/budget_forcing.py` | 241 | ENDPOINT-KEEP |  |
| `stages/candidate_selection.py` | 166 | ENDPOINT-KEEP |  |
| `stages/constraint_refinement.py` | 401 | ENDPOINT-KEEP |  |
| `stages/cxgx_gate.py` | 307 | ENDPOINT-KEEP |  |
| `stages/div_sampling.py` | 287 | ENDPOINT-KEEP |  |
| `stages/embedding_store.py` | 107 | ENDPOINT-KEEP |  |
| `stages/failure_analysis.py` | 413 | ENDPOINT-KEEP |  |
| `stages/llm_client.py` | 541 | ENDPOINT-KEEP |  |
| `stages/plan_search.py` | 802 | ENDPOINT-KEEP |  |
| `stages/pr_cot.py` | 343 | ENDPOINT-KEEP |  |
| `stages/refinement_loop.py` | 480 | ENDPOINT-KEEP |  |
| `stages/self_test_gen.py` | 436 | ENDPOINT-KEEP |  |
| `structured_log.py` | 133 | ENDPOINT-KEEP |  |
| `symbols.py` | 1074 | ENDPOINT-KEEP |  |
| `vetoes.py` | 239 | ENDPOINT-KEEP |  |

### 1.7 `services/sandbox`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `Dockerfile` | 205 | INFRA |  |
| `executor_models.py` | 126 | ENDPOINT-KEEP |  |
| `executor_parsers.py` | 135 | ENDPOINT-KEEP |  |
| `executor_server.py` | 1988 | ENDPOINT-ADAPT | /execute and /syntax-check use temp dirs and stay. /shell snapshots WORKSPACE_ROOT (line 585) and must take an explicit file set. /jobs is client-only. |
| `private_values.py` | 69 | ENDPOINT-KEEP |  |
| `requirements-lock.txt` | 928 | INFRA |  |
| `requirements-runtime.txt` | 7 | INFRA |  |
| `requirements-verify.txt` | 17 | INFRA |  |
| `resource_contract.py` | 796 | ENDPOINT-KEEP |  |
| `start_up.py` | 37 | ENDPOINT-KEEP |  |
| `structured_log.py` | 133 | ENDPOINT-KEEP |  |

### 1.8 `services/geometric-lens`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `.dockerignore` | 8 | INFRA |  |
| `Dockerfile` | 41 | INFRA |  |
| `asa_calibration/README.md` | 144 | ENDPOINT-KEEP |  |
| `asa_calibration/build_cvector_prompts.py` | 172 | ENDPOINT-KEEP |  |
| `asa_calibration/build_steering_vector.py` | 237 | ENDPOINT-KEEP |  |
| `asa_calibration/generate_pairs.py` | 542 | ENDPOINT-KEEP |  |
| `config.py` | 19 | ENDPOINT-KEEP |  |
| `data/sample/embeddings.json` | 1 | ENDPOINT-KEEP |  |
| `geometric_lens/__init__.py` | 1 | ENDPOINT-KEEP |  |
| `geometric_lens/auth_token.py` | 86 | ENDPOINT-KEEP |  |
| `geometric_lens/calibration.py` | 141 | ENDPOINT-KEEP |  |
| `geometric_lens/cost_field.py` | 48 | ENDPOINT-KEEP |  |
| `geometric_lens/drift.py` | 147 | ENDPOINT-KEEP |  |
| `geometric_lens/embed_capacity.py` | 207 | ENDPOINT-KEEP |  |
| `geometric_lens/embedding_extractor.py` | 313 | ENDPOINT-KEEP |  |
| `geometric_lens/identity.py` | 99 | ENDPOINT-KEEP |  |
| `geometric_lens/model_transport.py` | 154 | ENDPOINT-KEEP |  |
| `geometric_lens/models/.gitkeep` | 0 | ENDPOINT-KEEP |  |
| `geometric_lens/models/README.md` | 62 | ENDPOINT-KEEP |  |
| `geometric_lens/models/cx_normalization.json` | 11 | ENDPOINT-KEEP |  |
| `geometric_lens/models/gx_thresholds.json` | 6 | ENDPOINT-KEEP |  |
| `geometric_lens/models/gx_train_stats.json` | 16 | ENDPOINT-KEEP |  |
| `geometric_lens/models/gx_weights.json` | 1 | ENDPOINT-KEEP |  |
| `geometric_lens/models/gx_xgboost.json` | 1 | ENDPOINT-KEEP |  |
| `geometric_lens/models/model_identity.json` | 4 | ENDPOINT-KEEP |  |
| `geometric_lens/models/phase0_stats.json` | 17 | ENDPOINT-KEEP |  |
| `geometric_lens/models/retrain_stats.json` | 11 | ENDPOINT-KEEP |  |
| `geometric_lens/private_values.py` | 69 | ENDPOINT-KEEP |  |
| `geometric_lens/provenance.py` | 108 | ENDPOINT-KEEP |  |
| `geometric_lens/service.py` | 790 | ENDPOINT-KEEP |  |
| `geometric_lens/structured_log.py` | 133 | ENDPOINT-KEEP |  |
| `geometric_lens/thresholds.py` | 66 | ENDPOINT-KEEP |  |
| `geometric_lens/training.py` | 489 | ENDPOINT-KEEP |  |
| `main.py` | 537 | ENDPOINT-KEEP |  |
| `requirements-lock.txt` | 852 | INFRA |  |
| `requirements.txt` | 16 | INFRA |  |

### 1.9 `services/inference`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `Dockerfile.rocm` | 154 | INFRA | llama-server image and hidden-states patch. |
| `Dockerfile.v31` | 180 | INFRA | llama-server image and hidden-states patch. |
| `Dockerfile.vulkan` | 190 | INFRA | llama-server image and hidden-states patch. |
| `entrypoint-v3.1.sh` | 245 | INFRA | llama-server image and hidden-states patch. |
| `patches/expose-hidden-states.patch` | 304 | INFRA | llama-server image and hidden-states patch. |

### 1.10 `clients/tui`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `go.mod` | 44 | CLIENT-ONLY |  |
| `go.sum` | 89 | CLIENT-ONLY |  |
| `internal/app/commands.go` | 869 | CLIENT-ONLY |  |
| `internal/app/demo.go` | 1190 | CLIENT-ONLY |  |
| `internal/app/demo_prompts_fallback.json` | 16 | CLIENT-ONLY |  |
| `internal/app/events.go` | 1469 | CLIENT-ONLY |  |
| `internal/app/events_lines.go` | 107 | CLIENT-ONLY |  |
| `internal/app/input.go` | 380 | CLIENT-ONLY |  |
| `internal/app/model.go` | 1291 | CLIENT-ONLY |  |
| `internal/app/panes.go` | 1451 | CLIENT-ONLY |  |
| `internal/app/run.go` | 233 | CLIENT-ONLY |  |
| `internal/app/session.go` | 70 | CLIENT-ONLY |  |
| `internal/app/state.go` | 109 | CLIENT-ONLY |  |
| `internal/debuglog/debuglog.go` | 76 | CLIENT-ONLY |  |
| `internal/pipelinestate/pipeline.go` | 178 | CLIENT-ONLY |  |
| `internal/pipelinestate/plan.go` | 128 | CLIENT-ONLY |  |
| `internal/proxyclient/chat.go` | 768 | CLIENT-ONLY |  |
| `internal/sessionstore/message.go` | 29 | CLIENT-ONLY |  |
| `internal/sessionstore/session.go` | 159 | CLIENT-ONLY |  |
| `internal/termtext/termtext.go` | 129 | CLIENT-ONLY |  |
| `internal/termtext/visible_controls.go` | 83 | CLIENT-ONLY |  |
| `main.go` | 64 | CLIENT-ONLY |  |

### 1.11 `clients/extensions`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `jetbrains/.editorconfig` | 12 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/.gitignore` | 6 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/README.md` | 415 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/build.gradle.kts` | 325 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradle.lockfile` | 155 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradle.properties` | 2 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradle/wrapper/gradle-wrapper.jar` | 148 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradle/wrapper/gradle-wrapper.properties` | 10 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradlew` | 248 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/gradlew.bat` | 112 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/scripts/check-distribution.sh` | 80 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/settings.gradle.kts` | 1 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/client/AtlasClient.kt` | 337 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/client/AtlasConnection.kt` | 98 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/client/AtlasStatus.kt` | 109 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ide/AtlasProjectService.kt` | 158 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/protocol/Sse.kt` | 189 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/protocol/Types.kt` | 614 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/ChatSession.kt` | 765 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/DoneOutcome.kt` | 50 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/EditPreview.kt` | 488 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/PermissionFlow.kt` | 256 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/ToolSummary.kt` | 89 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/TurnClient.kt` | 49 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/TurnManager.kt` | 227 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/Workspace.kt` | 174 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/session/WorkspaceMismatch.kt` | 242 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/settings/AtlasConfigurable.kt` | 136 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/settings/AtlasSettings.kt` | 134 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/settings/AtlasTokenStore.kt` | 41 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasActions.kt` | 86 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasChatPanel.kt` | 385 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasDiffViewer.kt` | 72 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasNotifier.kt` | 188 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasStatusBarWidget.kt` | 298 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/kotlin/com/inferstep/atlas/ui/AtlasToolWindowFactory.kt` | 42 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/resources/META-INF/plugin.xml` | 107 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/resources/META-INF/pluginIcon.svg` | 20 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/resources/META-INF/pluginIcon_dark.svg` | 14 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/resources/icons/toolwindow.svg` | 23 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `jetbrains/src/main/resources/icons/toolwindow_dark.svg` | 16 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.gitignore` | 9 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.vscode/extensions.json` | 5 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.vscode/launch.json` | 21 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.vscode/settings.json` | 13 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.vscode/tasks.json` | 45 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/.vscodeignore` | 13 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/README.md` | 67 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/esbuild.js` | 56 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/eslint.config.mjs` | 55 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/media/.gitkeep` | 1 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/media/ATLAS.svg` | 20 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/media/chat.css` | 373 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/media/chat.js` | 425 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/media/icon.png` | 33 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/package-lock.json` | 5709 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/package.json` | 142 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/client/atlasClient.ts` | 258 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/client/sse.ts` | 84 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/client/types.ts` | 319 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/extension.ts` | 130 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/session/doneOutcome.ts` | 34 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/session/editPreview.ts` | 423 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/session/permissionFlow.ts` | 189 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/session/toolSummary.ts` | 68 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/session/turnManager.ts` | 151 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/ui/chatView.ts` | 825 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/ui/diffProvider.ts` | 61 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/ui/statusBar.ts` | 194 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/util/errors.ts` | 119 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/workspace/alignment.ts` | 90 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/src/workspace/mismatch.ts` | 227 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |
| `vscode/tsconfig.json` | 22 | DELETE | Editor front end of the frozen agent loop. Third-party clients replace it. |

### 1.12 `atlas`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `__init__.py` | 2 | INFRA |  |
| `__main__.py` | 149 | INFRA |  |
| `artifact_manifest.py` | 139 | INFRA |  |
| `bench/README.md` | 71 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/__init__.py` | 4 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/best_of_k.py` | 156 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/config.py` | 149 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/datasets/__init__.py` | 9 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/datasets/base.py` | 178 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/datasets/livecodebench.py` | 372 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/geo_learning.py` | 73 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/models.py` | 71 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/runner.py` | 208 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `bench/v3_runner.py` | 1476 | ENDPOINT-KEEP | Benchmark harness. Drives the V3 stages directly. |
| `client.py` | 155 | ENDPOINT-KEEP | Event schema / llama-server client. |
| `commands/__init__.py` | 0 | INFRA |  |
| `commands/artifact.py` | 106 | INFRA |  |
| `commands/asa.py` | 1160 | INFRA |  |
| `commands/bench.py` | 225 | INFRA |  |
| `commands/config.py` | 146 | INFRA |  |
| `commands/diagnostics.py` | 159 | INFRA |  |
| `commands/doctor.py` | 1462 | INFRA | Changes: drop the workspace bind and TUI steps; doctor probes the new endpoint. |
| `commands/fit.py` | 510 | INFRA |  |
| `commands/init.py` | 1113 | INFRA | Changes: drop the workspace bind and TUI steps; doctor probes the new endpoint. |
| `commands/lens.py` | 1400 | INFRA |  |
| `commands/lens_card.py` | 36 | INFRA |  |
| `commands/lens_publish.py` | 316 | INFRA |  |
| `commands/lens_samples.py` | 98 | INFRA |  |
| `commands/model.py` | 1344 | INFRA |  |
| `commands/model_download.py` | 258 | INFRA |  |
| `commands/model_registry.py` | 672 | INFRA |  |
| `commands/onboard.py` | 522 | INFRA | Changes: drop the workspace bind and TUI steps; doctor probes the new endpoint. |
| `commands/publish.py` | 347 | INFRA |  |
| `commands/rollback.py` | 64 | INFRA |  |
| `commands/tier.py` | 1057 | INFRA |  |
| `commands/tui.py` | 173 | CLIENT-ONLY | Launches the TUI / moves the /workspace bind. |
| `commands/upgrade.py` | 350 | INFRA |  |
| `commands/workspace.py` | 101 | CLIENT-ONLY | Launches the TUI / moves the /workspace bind. |
| `compose.py` | 211 | INFRA | Changes: drop the workspace bind and TUI steps; doctor probes the new endpoint. |
| `config_schema.py` | 302 | INFRA |  |
| `display.py` | 145 | INFRA |  |
| `env.py` | 77 | INFRA |  |
| `events.py` | 249 | ENDPOINT-KEEP | Event schema / llama-server client. |
| `gguf.py` | 80 | INFRA |  |
| `publishing.py` | 574 | INFRA |  |
| `redact.py` | 69 | INFRA |  |
| `runtime.py` | 662 | INFRA | Changes: drop the workspace bind and TUI steps; doctor probes the new endpoint. |
| `runtime_artifacts.py` | 56 | INFRA |  |
| `token.py` | 129 | INFRA |  |
| `upgrade_engine.py` | 340 | INFRA |  |

### 1.13 `scripts`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `atlas-bootstrap.sh` | 1908 | INFRA |  |
| `bot/atlas_bot.py` | 703 | INFRA |  |
| `bot/pr_labels.py` | 134 | INFRA |  |
| `canary.py` | 625 | INFRA |  |
| `change_base.py` | 83 | INFRA |  |
| `checks_ran.py` | 537 | INFRA |  |
| `ci/check_dockerfile_sources.py` | 152 | INFRA |  |
| `ci/check_min_python.py` | 175 | INFRA |  |
| `ci/ci-lock.sh` | 40 | INFRA |  |
| `ci/code_health.py` | 429 | INFRA |  |
| `ci/cognitive_complexity/LICENSE` | 21 | INFRA |  |
| `ci/cognitive_complexity/__init__.py` | 13 | INFRA |  |
| `ci/cognitive_complexity/api.py` | 44 | INFRA |  |
| `ci/cognitive_complexity/common_types.py` | 5 | INFRA |  |
| `ci/cognitive_complexity/utils/__init__.py` | 0 | INFRA |  |
| `ci/cognitive_complexity/utils/ast.py` | 90 | INFRA |  |
| `ci/docker_hub_mirror.py` | 95 | INFRA |  |
| `ci/dockerfile_lint.py` | 162 | INFRA |  |
| `ci/go_test_build.py` | 75 | INFRA |  |
| `ci/production-readiness.py` | 652 | INFRA |  |
| `ci/queue_run.py` | 160 | INFRA |  |
| `ci/staging-integration.py` | 157 | INFRA | Changes: probes /v1/agent today. |
| `ci/verify.py` | 249 | INFRA | Changes: probes /v1/agent today. |
| `code_quality.py` | 296 | INFRA |  |
| `eval/README.md` | 118 | ENDPOINT-ADAPT | Drives POST /v1/agent. Must drive the endpoint through a chat-completions client. |
| `eval/atlas_arm.py` | 63 | ENDPOINT-ADAPT | Drives POST /v1/agent. Must drive the endpoint through a chat-completions client. |
| `eval/baseline-vs-atlas.py` | 205 | ENDPOINT-KEEP | Baseline arm. Already speaks /v1/chat/completions. |
| `eval/baseline_arm.py` | 196 | ENDPOINT-KEEP | Baseline arm. Already speaks /v1/chat/completions. |
| `eval/driver.py` | 217 | ENDPOINT-ADAPT | Drives POST /v1/agent. Must drive the endpoint through a chat-completions client. |
| `eval/e2e-reliability.py` | 1444 | ENDPOINT-ADAPT | Drives POST /v1/agent. Must drive the endpoint through a chat-completions client. |
| `eval/grading.py` | 119 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/novel-atlas.py` | 405 | ENDPOINT-ADAPT | Drives POST /v1/agent. Must drive the endpoint through a chat-completions client. |
| `eval/novel-baseline.py` | 174 | ENDPOINT-KEEP | Baseline arm. Already speaks /v1/chat/completions. |
| `eval/novel_tasks.py` | 495 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/reliability_detectors.py` | 418 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/reliability_records.py` | 121 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/reliability_report.py` | 181 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/reliability_sandbox.py` | 228 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/reliability_stream.py` | 79 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/report.py` | 87 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/result.py` | 15 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/run_context.py` | 84 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `eval/suite.py` | 119 | ENDPOINT-ADAPT | Evaluation support for the agent arm. Event names and stream shape change. |
| `fix_tests.py` | 599 | INFRA |  |
| `install/atlas-llama-macos.sh` | 257 | INFRA |  |
| `install/atlas-setup-macos.sh` | 413 | INFRA |  |
| `install/build-containers.sh` | 137 | INFRA |  |
| `install/deploy-gated.sh` | 221 | INFRA |  |
| `install/download-models.sh` | 185 | INFRA |  |
| `install/generate-manifests.sh` | 78 | INFRA |  |
| `install/install.sh` | 584 | INFRA |  |
| `install/uninstall.sh` | 290 | INFRA |  |
| `install/verify-deployed.sh` | 106 | INFRA |  |
| `install/verify-install.sh` | 270 | INFRA | Changes: probes /v1/agent today. |
| `integrity_check.py` | 1299 | INFRA |  |
| `lib/config.sh` | 155 | INFRA |  |
| `licence_names.py` | 85 | INFRA |  |
| `nightly_images.py` | 274 | INFRA |  |
| `nightly_run.py` | 1361 | INFRA |  |
| `nightly_statuses.py` | 237 | INFRA |  |
| `release/release-tag.sh` | 68 | INFRA |  |
| `release/release_changelog.py` | 395 | INFRA |  |
| `server/atlas-nightly.service` | 39 | INFRA |  |
| `server/atlas-nightly.timer` | 12 | INFRA |  |
| `server/atlas_queue.py` | 245 | INFRA |  |
| `server/nightly_look.sh` | 110 | INFRA |  |
| `setup/audit.py` | 298 | INFRA |  |
| `setup/environments.sh` | 118 | INFRA |  |
| `setup/flow_review.py` | 193 | INFRA |  |
| `setup/labels.sh` | 146 | INFRA |  |
| `setup/project.py` | 285 | INFRA |  |
| `setup/release_step.py` | 297 | INFRA |  |
| `setup/ruleset_diff.py` | 112 | INFRA |  |
| `setup/rulesets.sh` | 350 | INFRA |  |
| `smoke_result.py` | 267 | INFRA |  |
| `star-history-chart.py` | 227 | INFRA |  |
| `tests_counted.py` | 151 | INFRA |  |
| `weekly_cleanup.py` | 678 | INFRA |  |

### 1.14 `deploy`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `compose/docker-compose.cpu.yml` | 29 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `compose/docker-compose.macos.yml` | 99 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `compose/docker-compose.override.yml.example` | 50 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `compose/docker-compose.rocm.yml` | 92 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `compose/docker-compose.vulkan.yml` | 97 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `k3s/atlas-proxy-deployment.yaml.tmpl` | 110 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `k3s/geometric-lens-deployment.yaml.tmpl` | 64 | INFRA |  |
| `k3s/llama-deployment.yaml.tmpl` | 103 | INFRA |  |
| `k3s/sandbox-deployment.yaml.tmpl` | 111 | INFRA | Changes: remove the /workspace bind from the endpoint services. |
| `k3s/v3-service-deployment.yaml.tmpl` | 71 | INFRA |  |

### 1.15 `.github/workflows`: every non-test file

| File | Lines | Class | Note |
|---|---|---|---|
| `bot-claim.yml` | 50 | INFRA |  |
| `bot-new-issue.yml` | 43 | INFRA |  |
| `bot-stale-claims.yml` | 50 | INFRA |  |
| `bot-sync.yml` | 58 | INFRA |  |
| `build-images.yml` | 545 | INFRA |  |
| `canary-check.yml` | 71 | INFRA |  |
| `checks-ran.yml` | 80 | INFRA |  |
| `codeql.yml` | 203 | INFRA |  |
| `container-scan.yml` | 252 | INFRA |  |
| `dependency-review.yml` | 78 | INFRA |  |
| `dev-results-check.yml` | 102 | INFRA |  |
| `dev-results.yml` | 163 | INFRA |  |
| `fix-tests.yml` | 91 | INFRA |  |
| `golangci-lint.yml` | 90 | INFRA |  |
| `govulncheck.yml` | 57 | INFRA |  |
| `hadolint.yml` | 84 | INFRA |  |
| `install-test.yml` | 237 | INFRA |  |
| `integrity.yml` | 69 | INFRA |  |
| `jetbrains-plugin.yml` | 124 | DELETE | Builds and tests an editor extension. |
| `pr-title.yml` | 53 | INFRA |  |
| `release-files.yml` | 80 | INFRA |  |
| `replay.yml` | 53 | INFRA |  |
| `scorecard.yml` | 41 | INFRA |  |
| `smoke-result.yml` | 99 | INFRA |  |
| `sonar.yml` | 47 | INFRA |  |
| `staging-promotion.yml` | 22 | INFRA |  |
| `star-chart.yml` | 56 | INFRA |  |
| `test.yml` | 836 | INFRA |  |
| `verify-tags.yml` | 39 | INFRA |  |
| `vscode-extension.yml` | 168 | DELETE | Builds and tests an editor extension. |
| `weekly-cleanup.yml` | 110 | INFRA |  |
| `workflow-lint.yml` | 119 | INFRA |  |

### 1.16 Test files outside `services/proxy`, per folder

| Folder | Class of code under test | Files | Lines |
|---|---|---|---|
| `clients/extensions/jetbrains (tests)` | DELETE | 27 | 5,405 |
| `clients/extensions/vscode (tests)` | DELETE | 19 | 3,027 |
| `clients/tui (tests)` | CLIENT-ONLY | 21 | 3,859 |
| `scripts (tests)` | ENDPOINT-ADAPT | 11 | 7,570 |
| `services/geometric-lens (tests)` | ENDPOINT-KEEP | 22 | 2,714 |
| `services/v3-service (tests)` | ENDPOINT-KEEP | 1 | 1,016 |
| `tests/__init__.py` | INFRA | 1 | 1 |
| `tests/atlas` | ENDPOINT-KEEP | 3 | 354 |
| `tests/atlas` | INFRA | 4 | 302 |
| `tests/atlas/bench` | ENDPOINT-KEEP | 6 | 764 |
| `tests/atlas/doctor` | INFRA | 4 | 845 |
| `tests/atlas/install` | CLIENT-ONLY | 1 | 99 |
| `tests/atlas/install` | INFRA | 10 | 2,296 |
| `tests/atlas/model` | INFRA | 9 | 4,690 |
| `tests/concurrency` | ENDPOINT-ADAPT | 2 | 124 |
| `tests/conftest.py` | INFRA | 1 | 339 |
| `tests/contracts` | ENDPOINT-ADAPT | 2 | 271 |
| `tests/contracts` | INFRA | 6 | 848 |
| `tests/contracts/api` | ENDPOINT-KEEP | 1 | 98 |
| `tests/contracts/api` | ENDPOINT-ADAPT | 7 | 471 |
| `tests/contracts/api` | CLIENT-ONLY | 1 | 213 |
| `tests/contracts/api` | DELETE | 1 | 93 |
| `tests/contracts/docs` | INFRA | 4 | 232 |
| `tests/contracts/supply` | INFRA | 9 | 598 |
| `tests/e2e` | ENDPOINT-ADAPT | 6 | 2,206 |
| `tests/e2e` | CLIENT-ONLY | 6 | 734 |
| `tests/fixtures` | INFRA | 2 | 272 |
| `tests/infrastructure` | ENDPOINT-KEEP | 1 | 507 |
| `tests/infrastructure` | ENDPOINT-ADAPT | 8 | 1,115 |
| `tests/infrastructure` | CLIENT-ONLY | 4 | 404 |
| `tests/infrastructure` | DELETE | 1 | 8 |
| `tests/infrastructure` | INFRA | 2 | 70 |
| `tests/infrastructure/bootstrap` | INFRA | 10 | 1,619 |
| `tests/infrastructure/nightly` | INFRA | 11 | 6,633 |
| `tests/infrastructure/pipeline` | INFRA | 23 | 7,909 |
| `tests/infrastructure/release` | INFRA | 4 | 687 |
| `tests/infrastructure/sandbox` | ENDPOINT-ADAPT | 8 | 2,546 |
| `tests/infrastructure/supply` | DELETE | 1 | 411 |
| `tests/infrastructure/supply` | INFRA | 12 | 1,739 |
| `tests/perf` | ENDPOINT-ADAPT | 4 | 206 |
| `tests/replay` | CLIENT-ONLY | 7 | 1,268 |
| `tests/replay/recordings` | CLIENT-ONLY | 12 | 19,914 |
| `tests/v3-service` | ENDPOINT-KEEP | 3 | 737 |
| `tests/v3-service` | ENDPOINT-ADAPT | 2 | 861 |
| `tests/v3-service/cancellation` | ENDPOINT-KEEP | 4 | 1,031 |
| `tests/v3-service/graph` | ENDPOINT-KEEP | 7 | 859 |
| `tests/v3-service/lens` | ENDPOINT-KEEP | 6 | 927 |
| `tests/v3-service/pipeline` | ENDPOINT-KEEP | 19 | 5,292 |
| `tests/v3-service/pipeline` | ENDPOINT-ADAPT | 1 | 291 |
| `tests/v3-service/sandbox` | ENDPOINT-ADAPT | 3 | 497 |
| `tests/v3-service/self_test` | ENDPOINT-KEEP | 3 | 605 |
| `tests/v3-service/service` | ENDPOINT-KEEP | 6 | 522 |
| `tests/v3-service/stages` | ENDPOINT-KEEP | 16 | 3,030 |
| `tests/v3-service/structural_edit` | CLIENT-ONLY | 7 | 1,535 |
| `tests/v3-service/telemetry` | ENDPOINT-KEEP | 7 | 1,446 |
| `tests/validate_tests.py` | INFRA | 1 | 54 |


## 2. Thread 2: the real coupling of the ENDPOINT-ADAPT code

All paths in this section are relative to `services/proxy` unless the text gives a different root.

### 2.1 The unit of state changes

- Today one `POST /v1/agent` request is one run. `handleAgent` (`server_agent.go:45`) makes a new `AgentContext` and `runAgentLoop` (`loop.go:778`) runs all model turns and all tools inside that request.
- No run state survives the request. The client sends back only text history. `seedPriorHistory` (`server_agent.go:225`) keeps the last 40 user and assistant rows.
- The only state across requests is three package-level maps: `activeSessions` (`server_agent.go:32`, for `/cancel`), `pendingPermissions` (`guardrails_permissions.go:245`) and `notAllowedReasons` (`guardrails_permissions.go:370`).
- In the endpoint, each model turn is one HTTP request. One task spans many requests. The chat-completions protocol has no session identifier.
- Result: the endpoint must build its state again from the transcript on each request, or it must keep a cache with a key that it derives from the conversation. This is a design decision for the 4.0 plan. The code has no part that does this today.

### 2.2 State groups: who feeds them, and what a transcript gives

`AgentContext` (`loop_state.go:75`) embeds 14 structs. My count is 89 fields. Issue #982 says 86. `runState` (`gates_exit.go:39`) has 52 fields.

| State group (line in `loop_state.go`) | Main fields | Fed today by | Recoverable from an OpenAI-style transcript? |
|---|---|---|---|
| `runSetup` (95) | `Tier`, `WorkingDir`, `HostWorkingDir`, `PermissionMode`, `YoloMode`, `AllowedTools`, `TaskContract`, `Project`, `PriorHistory`, `HumanTask`, `LiteralBlocks`, service URLs, `StreamFn`, `PermissionFn` | The request body and disk. `Project` comes from `loop_project.go`, which reads config files in the workspace. | Partly. `Tier` yes: `classifyAgentTier` (`task_tier.go:34`) is a pure function of the message. `HumanTask`, `LiteralBlocks` yes. `TaskContract` only if the endpoint infers it from the user message; no client sends it. `Project` (language, framework, build and test commands) no, unless tool results or the client's system prompt show it. Permission fields have no function in the endpoint. |
| `modelExchange` (202) | `Messages`, `TotalTokens`, `LastStreamCut`, `LastOldStrCut` | The model call. | Yes. The client transcript replaces `Messages`. |
| `planProgress` (224) | `Plan`, `PlanStepsSatisfied`, `PlanOffStreak`, `PlanRevisions` | `plan_generation.go:51-56` sends a project sample and `listWorkspaceFiles(ctx.WorkingDir, 400)` to `/v3/plan`. `recordPlanAdherence` (`plan_gates.go:262`) matches each tool call to a step. | Progress yes: the match uses tool name and target. The plan inputs no: the file list and the project sample come from disk. The plan itself must persist across requests, or the endpoint must make it again. |
| `fileHistory` (250) | `FilesRead`, `FileReadTimes`, `OriginalContent`, `BodySeen`, `BodyShown`, `SessionWrites`, `AppliedEdits` | The executors in `tool_read.go`, `tool_write.go`, `tool_edit.go`. | Partly. `FilesRead`, `SessionWrites`, `AppliedEdits` yes for structured file tools, with a tool-name map for each client. `OriginalContent` only when the transcript holds a full read before the first write. `BodyShown` is approximate: the endpoint cannot tell if the client cut a tool result. |
| `loopWatch` (318) | `RecentToolCalls`, `FailedToolCalls`, `LastTurnReasoning`, `ConsecutiveReasoningRepeats`, `RecentFailurePaths`, `LensScoreHistory` | `recordToolCall` (`loop_detectors.go:108`), `recordReasoning` (:380), `recordFailedToolCall` (:923). | Yes for call signatures and reasoning repeats. A failed call is visible only if the endpoint can read an error in the client's tool result text. `LensScoreHistory` is the endpoint's own data and must persist or be computed again. |
| `fencedChannel` (370) | `FencedCalls`, `FencedTokens`, `FencedFailures`, `FencedStalls` | The model exchange only. | Yes. It stays inside the endpoint. The server can put the raw file body into `tool_calls` JSON itself. |
| `checkRecords` (403) | `VerificationEvidence`, `StagedCommands`, `AssetLint` | `run_command` results with exit code, plus file hashes (`taskcontract.VerificationRecord.Covered`: path to sha256). | Partly. The command text yes. Pass or fail only if the client result format shows it. The hashes no. |
| `deliverableLedger` (427) | `Ledger` (path to `taskcontract.DeliverableState`), `LedgerMu` | `recordLedgerEffect` (`gates.go:1065`) after each tool. `observePathFromDisk` (`gates.go:1040`). `applyShellChanges` (`gates_workspace_observation.go:133`). | Partly. See 2.3. |
| `deliveryGrants` (444) | `grants`, `grantSeq`, `settlements` | The V3 candidate route and the proxy's own write. | Changes meaning. A grant becomes "the endpoint sent this tool call". Settlement becomes "the next request holds a success result for that tool call id". |
| `workspaceSafety` (467) | `InitialWorkspace`, `ShellEffectsUnobserved`, `WorkspaceHazards`, `approvedDelete`, `fulfilledDeletions` | `snapshotWorkspace` (`gates_workspace_observation.go:78`) and the permission flow. | No. Client-only. |
| `backgroundWork` (513) | `BackgroundJobs`, `BackgroundJobStarted`, `BackgroundBaseline` | The sandbox `/jobs/*` routes. | No. Client-only. |
| `serviceHealth` (535) | `lensDown`, `v3Unchecked`, `CheckServiceFailures` | Calls to the lens and to v3-service. | Yes. It stays inside the endpoint. |
| `routeEntries` (552) | `routeEntrySeq` | The candidate route. | Yes. Internal. |
| `runOutcome` (561) | `TerminalStatus`, `TerminalReason`, `TerminalUnresolved` | `finalizeCompletion` (`loop_end.go:865`). | The protocol has no field for it. It can go to the event stream only. |
| `runState` reply flags | `replyOutstanding`, `replyDeclaredIncomplete`, `replyAwaitsUser`, `replyHandedBack`, `replyScopeUnmet` | The reply text. | Yes. |
| `runState` work flags | `toolsRun`, `madeProductiveChange`, `inspectedWorkspace`, `mutationDebt`, `expectedOutputs` | The tool dispatch. | Yes, with a tool-name map for each client. |
| `runState` verification flags | `verifiedThisLoop`, `verifiedHashes`, `verifiedByRedirect`, `verifiedStandalone`, `sawFailedVerification`, `serverStartBlocked`, `redRunStreak`, `lastVerifyWasLocalProbe` | `wire.RunCommandOutput` (`ExitCode`, `TimedOut`, `Outcome`) and `fileSHA256` (`guardrails.go:73`). | Partly. Command classes yes (`shellcmd.ClassifyCommandEvidence`). Outcomes depend on the client format. Hashes no. |
| `runState` budgets | `gateBounces`, `correctives`, `steerRepeats`, `contentLoopRecoveries`, `debtRecoveryCount`, `fencedRecoverySpent` | The proxy's own corrective messages. | No. See 2.4, item 10. |

### 2.3 The ledger (`taskcontract.DeliverableState`, `internal/taskcontract/task_contract.go:15`)

| Field | Source today | From a transcript |
|---|---|---|
| `Path` | Tool arguments, made canonical against the workspace root. | Yes for structured tools. The workspace root is unknown, so relative and absolute forms of one path can differ. |
| `CurrentHash`, `CurrentSize` | A read of the file after the tool ran. | Only for a whole-file write that the endpoint sent, and only if the result reports success. Not for edits to a file that the transcript never showed in full. Not for shell effects. |
| `Generation` | Each observed change. | A count of write calls. Changes outside the transcript are not counted. |
| `ValidationKind`, `ValidationStatus`, `ValidatedHash` | Syntax checks through the sandbox `/syntax-check` and v3-service `/internal/structural_check`. | Yes when the endpoint holds the bytes. These two routes need no workspace. |
| `CheckpointHash`, `CheckpointBytes`, `Recovered`, `RestoreProhibited` | The bytes before the first write. | No. The endpoint also cannot restore a file, so these fields lose their function. |
| `Tombstoned`, `TombstoneReason` | The delete and move tools. | Only for a structured delete or move tool. A shell `rm` is command text only. |

### 2.4 Facts that the endpoint cannot recover from a transcript

1. **File bytes after a tool call.** The ledger hash, `verifiedHashes`, `driftedSinceVerification` (`guardrails.go:685`) and `workspaceIdentity` (`evidence_syntax.go:178`) all read disk.
2. **Files that a shell command changed, made or removed.** `snapshotWorkspace` and `applyShellChanges` compare two disk snapshots.
3. **Structured command results.** `wire.RunCommandOutput` gives `ExitCode`, `TimedOut`, `OutputTruncated` and `Outcome`. A client sends free text. `blockedServerStart` (`gates_exit.go:511`) reads `TimedOut`.
4. **The status of a write.** `MutationStatus` and `ValidationStatus` (landed, refused, partly landed) come only from the proxy's executor.
5. **If the client cut a tool result.** Line spans in `BodyShown` become approximate.
6. **Background jobs.** If a job is alive, and when it started (`BackgroundJobs`, `WorkspaceHazards`).
7. **Permission decisions.** What the user approved or refused (`approvedDelete`, `fulfilledDeletions`).
8. **The workspace listing and file existence.** `handoffGate`, `claimCheckGate`, `routeContractGate`, `outputGate`, the plan's `ExistingFiles` and project detection use them.
9. **Context that the client removed.** A client can trim or compact earlier turns before it sends the request. A read that was real can be absent.
10. **The endpoint's own corrective history.** A corrective message that the endpoint adds inside one request is not in the client's transcript. Bounce counts start at zero on each request unless the endpoint keeps them.
11. **Checkpoint bytes and original content** of files that the transcript never showed in full.

### 2.5 Facts that the endpoint can recover

- Tool call signatures and repeats, and reasoning repeats.
- The class of a command from its text (`internal/shellcmd`).
- Files read and written through structured file tools. This needs a map from each client's tool names to the ATLAS tool classes.
- The order of events: a write after the last passing command is visible as order.
- All gates that read only the reply text.
- Plan step matches by tool name and target.
- The tier, and the task contract if the endpoint infers it from the user message (`task_intake.go`, `task_obligations.go`).
- The bytes of a whole-file write that the endpoint itself sent.

### 2.6 Tool names are part of the coupling

The gates name the proxy's own tools in code. Examples: `mutationScopeTools` (`candidate_mutation_scope.go:34`), `wholeFileTools` (:68), `writeToolNames` (`model_cut_call.go:183`), `repairEditTools` (`loop_repair.go:67`), `editToolFamily` (`plan_gates.go:182`), `executorNames` (`guardrails_verification_gate.go:142`), `extractScorableContent(toolName, args)` (`lens.go:202`). A third-party client has other tool names and argument shapes. The endpoint needs one tool-class map for each supported client. This map does not exist.

## 3. Thread 3: each `exit` and `completion` gate as a response gate

The `exit` phase has 22 rows in `proxyChecks.exit` (`loop.go`). 21 are gates and 1 (`exit.prepareContract`) prepares data. The `completion` phase has 11 rows.

A gate "bounce" today adds a corrective message and calls the model again inside the same request. Each gate has at most 3 bounces (`maxGateBounces`). The endpoint can do the same inside one HTTP request, before it sends the reply. With streaming, the endpoint must hold the reply until the gates pass, or it cannot gate the reply. That is a cost in time to the first token.

Verdicts:

- **TEXT**: works from the reply text. Keep.
- **TRANSCRIPT**: works from transcript facts. Keep. It needs the tool-class map.
- **PARTIAL**: works only for bytes that the endpoint holds, or only as event order. Keep in a weaker form.
- **NONE**: needs disk, a process, or the proxy's reply grammar. It does not work as a response gate.

### 3.1 `exit` rows (methods in `gates_exit.go`)

| Row | Line | What it checks | Verdict |
|---|---|---|---|
| `exit.repairGate` | 616 | A file that this run wrote does not parse. `refreshRepairs` parses the file from disk. | PARTIAL. Works for content that the endpoint sent as a whole-file write. Not for edits to unseen bytes. |
| `exit.promisedContentGate` | 636 | The reply promises content and stops. | TEXT. |
| `exit.announcedToolGate` | 648 | The reply describes a tool call but the run made no tool call. | TEXT. `toolsRun` comes from the transcript. |
| `exit.deferredReplyGate` | 660 | The reply ends with work that it will do later. A reply that says it cannot do the work passes as incomplete. | TEXT. |
| `exit.handoffGate` | 685 | The reply asks the user, but the run opened no file and the workspace holds files. | PARTIAL. "Opened no file" comes from the transcript. "The workspace holds files" is unknown; the endpoint must assume it. |
| `exit.unreadCitationGate` | 709 | The reply cites a file that the run never read. | TRANSCRIPT. Risk: the client removed the read from the context, or the client put the file into the prompt without a tool call. |
| `exit.unshownSymbolGate` | 729 | The reply describes a symbol that no read showed. | TRANSCRIPT, approximate. The endpoint sees the result text but not if the client cut it. |
| `exit.scopeGate` | 745 | A read-only investigation: the request named several files, and the reply accounts for fewer than the run read. | TRANSCRIPT. |
| `exit.runFirstGateAtExit` | 767 | A file has a parse warning and was never run. | PARTIAL. The warning needs the bytes. "Never run" comes from command text in the transcript. |
| `exit.routeContractGate` | 792 | A page that this run wrote submits to a route that the server code does not define. `assetlint.RouteContractFindings(ctx.WorkingDir)` reads the disk. | NONE in general. It works only if the transcript holds all the files of interest. |
| `exit.prepareContract` | 1229 | Not a gate. It computes what the task contract owes. | TRANSCRIPT. |
| `exit.backgroundGate` | 819 | A job that this run started is alive. | NONE. The client owns processes. |
| `exit.redirectGate` | 850 | Each verification piped a file into stdin; the program never ran standalone. | TRANSCRIPT. It reads command text only. |
| `exit.artifactGate` | 867 | A file changed after the run that verified it. It hashes the files again. | PARTIAL. As order only: a write call after the last passing command. Changes outside the transcript are not visible. |
| `exit.verificationGate` | 894 | The user asked for verification, or a verification failed, and no verification passed after that. | TRANSCRIPT, if the endpoint can read pass or fail in the client's result text. The endpoint cannot run the check. It can send a tool call that asks the client to run it. |
| `exit.staleProbeGate` | 911 | The probe that verified the run reached a job that started before the last file change. | NONE. Job start times are client data. |
| `exit.contractVerificationGate` | 937 | The task contract owes evidence, and no current evidence shows it. | TRANSCRIPT, same condition as `verificationGate`. |
| `exit.orphanGate` | 951 | Code that this run added is never called (`orphanedAdditions`, `gates.go:846`). | PARTIAL. Only for files whose full content the endpoint holds. |
| `exit.planGate` | 967 | Plan steps that no tool call satisfied. | TRANSCRIPT. The plan must persist across requests. |
| `exit.actionGate` | 986 | The request asked for a change, and no write succeeded. | TRANSCRIPT. |
| `exit.outputGate` | 999 | A deliverable that the request named is not on disk (`missingExpectedOutputs`, `guardrails.go:968`). Fires one time. | PARTIAL. "A successful write to that path is in the transcript" replaces the disk check. Outputs that a shell command made are not visible. |
| `exit.claimCheckGate` | 1011 | The reply claims that all is complete; `verifyCompletionClaims(ctx.WorkingDir)` (`gates_completion.go:106`) checks the files on disk. | NONE. The text trigger works, the evidence needs disk. |

Count: TEXT 3, TRANSCRIPT 9 (with `prepareContract`), PARTIAL 6, NONE 4. Two of the TRANSCRIPT rows (`verificationGate`, `contractVerificationGate`) work only if the client's result text shows pass or fail.

### 3.2 `completion` rows (methods in `loop_end.go:994-1131`)

These rows do not bounce. They set the terminal status of the run and the reason. The chat-completions protocol has no field for a terminal status. In the endpoint, the result can go to the event stream, or the endpoint can add a caveat to the reply text.

| Row | Line | What it checks (reason code) | Verdict |
|---|---|---|---|
| `completion.repairs` | 994 | A file that this run wrote does not parse (`repair_unfinished`). | PARTIAL, as `repairGate`. |
| `completion.deliverables` | 1007 | `terminalCompletionAllowed` (`loop_end.go:114`): the ledger shows each deliverable as demonstrated; a delete has an established intent (`deliverables_not_demonstrated`, `delete_intent_unestablished`). | PARTIAL. It needs the ledger from the transcript (2.3). |
| `completion.action` | 1018 | The request asked for a change and the run made none (`action_demanded_unmet`). | TRANSCRIPT. |
| `completion.verification` | 1028 | Verification was demanded and did not pass (`verification_demanded_unmet`). | TRANSCRIPT, if results show pass or fail. |
| `completion.contract` | 1036 | `decideVerificationDemand` (`guardrails.go:557`): a work request has a passing verification that is bound to the current bytes. | PARTIAL. The binding by hash is lost. A binding by order is possible. |
| `completion.deliverySettlement` | 1049 | A candidate that the run authorized and delivered is on disk with the authorized bytes (`post_delivery_settlement_pending`). | PARTIAL. It becomes "the tool result for the sent tool call reports success". |
| `completion.declaredCompletion` | 1066 | A work task ended with a `text` reply after a change, not with `done` (`work_not_declared_complete`). | NONE. It depends on the proxy's `done` or `text` grammar. The OpenAI protocol has one way to end. |
| `completion.reply` | 1080 | The reply flags from the exit gates (`reply_left_work_outstanding`, `reply_declared_incomplete`, `investigation_handed_back`, `investigation_scope_unmet`, `clarification_requested`). | TEXT. |
| `completion.background` | 1088 | A job is alive or the workspace is hazardous (`background_work_unresolved`). | NONE. |
| `completion.mutationDebt` | 1100 | A write that the run asked for and that never reached a state that a check could confirm (`unresolved_mutation_debt`). | TRANSCRIPT. It becomes "a sent tool call has no success result". |
| `completion.unresolvedGates` | 1119 | A gate used all its bounces and its finding is still true (`claim_check_unresolved`, `warned_file_never_run`, `unread_citation`). | TEXT or TRANSCRIPT. It is a mechanism; it follows the gates that stay. |

### 3.3 An option that the code does not have today

A gate that needs execution has one more possible form in the endpoint. The endpoint can replace a final reply with a tool call that asks the client to run a command (for example the test command). This is a hypothesis for the plan, not a fact from the code. It depends on the client: the client must have a shell tool, and its permission rules must let the call run.

## 4. Thread 4: coupling that blocks a clean split

### 4.1 Blockers inside the proxy

| # | Blocker | Evidence |
|---|---|---|
| 1 | One Go package holds all concerns. | `services/proxy` root: 84 non-test files in `package main`. Go lets each file call each function in the package, so no compiler rule separates the endpoint side from the client side. |
| 2 | One shared mutable state. | 69 of the 84 root files name `AgentContext` or `runState`. `AgentContext` has about 89 fields in 14 embedded structs and several locks (`loop_state.go:119, 252, 439, 452, 505, 543, 547, 556`). |
| 3 | The gates read facts and the executors write them through the same fields. | Example: `fileHistory.SessionWrites` is named in 13 root files. The executors `tool_write.go`, `tool_edit.go` and `tool_files.go` name it, and so do the gate files `gates.go`, `gates_edit_requests.go` and `guardrails.go`. No interface sits between "the source of facts" and "the user of facts". |
| 4 | Some gates call disk functions directly. | `driftedSinceVerification` (`guardrails.go:685`), `missingExpectedOutputs` (:968), `verifyCompletionClaims(workingDir)` (`gates_completion.go:106`), `assetlint.RouteContractFindings(ctx.WorkingDir)` (`gates_exit.go:804`), `refreshRepairs` (`loop_repair.go:121`). |
| 5 | One check table mixes the two sides. | `proxyChecks` in `loop.go`: 188 rows in 64 phases. Phases from `request` to `settlement` belong to tool execution. `modelReply`, `exit` and `completion` hold the response gates. All rows share one input style and one state. |
| 6 | `wire.ToolResult` is the executor's output and the gate's input. | `executeToolCall(name, args, ctx) *wire.ToolResult` (`tools.go:123`). The gates read typed fields of that struct. A client's tool message is text. |
| 7 | Tool names are constants in gate code. | See 2.6. |
| 8 | Package-level variables. | Service URLs in `main.go:50-54`; `pendingPermissions`, `notAllowedReasons`, `activeSessions`, `wsAlignMu` (`gates_workspace_alignment.go:24`), `toolRegistry` (`tools.go:64`). |
| 9 | The run lives in one request. | See 2.1. |
| 10 | Two `internal` packages that the gates use read disk. | `assetlint` and `projectcontext` import `workspacefs`. |
| 11 | The model grammar is the proxy's own. | `wire.ModelResponse` has the types `tool_call`, `text`, `done`. The endpoint must translate this to OpenAI `tool_calls` and `finish_reason`. `completion.declaredCompletion` depends on `done`. |

### 4.2 Workspace assumptions outside the proxy

| Service | Assumption | Evidence | Effect on the endpoint |
|---|---|---|---|
| sandbox | The real workspace is mounted at `/workspace`. | `services/sandbox/executor_server.py:325` (`WORKSPACE_ROOT`), `_snapshot_workspace_with_overlay` (585), `/shell` (961), `/jobs/*` (780-878), `_workspace_digest` (555). | `/shell` and `/jobs/*` are client-only. `/execute` (1042) and `/syntax-check` (1108) use temporary directories under `/tmp/sandbox` (192) and need no workspace. They are the scratch sandbox. |
| v3-service | Build verification runs against a snapshot of the real workspace in the sandbox. | `services/v3-service/pipeline.py:61` (`DEFAULT_WORKING_DIR = "/workspace"`), `scoring.py:564`, `adapters.py:27` and `:865`, `runtime_verification.py:25`. | The endpoint must send the files that a build needs as a payload, or it must turn build verification off. Generation itself takes `baseline_code` and `project_context` as request fields and needs no workspace. |
| v3-service | `/v3/plan` takes `working_dir` and `existing_files` from the proxy. | `services/v3-service/planning.py:208`, proxy `plan_generation.go:51-56`. | The endpoint must build `existing_files` from the transcript, or the plan has less input. |
| v3-service | Routes for the proxy's edit tool. | `/internal/structural_edit` with `node_splice.py` and `edit_checks.py`. | Client-only. |
| geometric-lens | None found. | The three scoring routes in `services/geometric-lens/main.py` (423, 464, 484) take text. | No change. |
| compose | The project directory is a bind mount in two services. | `docker-compose.yml:385` (sandbox), `:547` (proxy), `ATLAS_WORKSPACE_DIR=/workspace` (542), `working_dir: /workspace` (560). | The endpoint deployment removes both binds. |
| Python services | Two files are byte-identical copies in three services. | `structured_log.py`, `private_values.py`. | Not a split blocker. It is a code-health item for #262. |

### 4.3 Relation to the open issues

| Issue | What it plans | Relation to the split |
|---|---|---|
| #262 "Code health: readable code with a conventional structure" | Step 4: untangle the proxy in place, put its checks in one ordered list, then move it into packages by concern. | The ordered list exists (`proxyChecks`). The split gives "packages by concern" a first cut: the side of the boundary. |
| #265 "Proxy: split the single package into packages by concern" | Leaf packages first, one area for each pull request, no behaviour change, tests move with the code. Done when imports go one way. | This is a prerequisite of the split. The split adds one import rule: endpoint packages must not import tool execution or `workspacefs`. |
| #982 "the proxy gets the TUI's folder layout, then its shared state is untangled" | Step 1: move the main package whole into `services/proxy/internal/app`. Step 2: untangle the shared state by concern. | Step 2 removes blockers 2 and 3 and is a prerequisite. Step 1 is neutral for the split. It moves 84 code files and 138 test files that the split moves again. |

Recommendation for #982 step 1: move the package to the name of the frozen client (for example `internal/agentloop`), not to `internal/app`. Then each later pull request extracts an endpoint package out of it, and the remainder is already in its final place. Each file moves one time less. This changes one name in an agreed plan, so the owner of #982 must agree.

All work in this section is refactor and organization. It agrees with the product direction "refactor and organization first".

## 5. Thread 5: CI/CD

### 5.1 Facts

- `.github/workflows` holds 32 workflow files, 4,170 lines.
- Each job declares `runs-on: ubuntu-24.04`, a GitHub-hosted runner. No job uses a GPU or a real model. `test.yml` says this in a comment.
- The repository holds no run-time data. "Cost" below is the count of job instances and the declared timeouts. I did not measure run time.
- A pull request to `dev` that changes the proxy starts about 45 job instances. `test.yml` gives 21 of them, `build-images.yml` gives 4. I did not read each path filter, so this count is an estimate.

### 5.2 Workflows, jobs and verdict

| Workflow (lines) | Triggers | Jobs (timeout in minutes, if declared) | What it covers | 4.0 verdict |
|---|---|---|---|---|
| `test.yml` (836) | push, pull request, merge queue, manual | `go-tests` (matrix: proxy, tui), `python-tests` (matrix of 7 folders), `perf-gate`, `ruff`, `shellcheck`, `compose-validate`, `yamllint`, `code-health`, `e2e-acceptance`, `llama-patches-apply`, `sandbox-tests` (20), `proxy-tui-tests` (15), `coverage-upload`, `test-results-upload` | Unit tests, lint, a no-model end-to-end test with a fake llama server, container tests of the sandbox | MUST CHANGE. Add the endpoint binary to `go-tests`. Split `sandbox-tests` into scratch routes and workspace routes. `proxy-tui-tests` becomes a reference-client job with a path filter. `e2e-acceptance` gets an endpoint variant. `code-health` reads `GO_DIRS` and `MAIN_PACKAGE` in `scripts/ci/code_health.py`; they change with the layout. |
| `build-images.yml` (545) | push, pull request, manual | `pr-build` (matrix: proxy, v3, lens, sandbox), `build` (adds llama, llama-vulkan; signs with cosign), `promote`, `alias` | Container images, signatures, moving tags | MUST CHANGE. The image list gets the endpoint image. The reference-client image is optional. |
| `replay.yml` (53) | pull request on `services/proxy/**` and `tests/replay/**`, merge queue | `replay` (15) | Replays recorded `/v1/agent` sessions against the built proxy with stand-in services | REFERENCE CLIENT ONLY. Narrow the path filter to the frozen code. The endpoint gets its own replay suite (5.3, item 1). |
| `codeql.yml` (203) | push, pull request, merge queue, weekly | `analyze` (matrix) | Static security analysis; builds proxy, tui, jetbrains | MUST CHANGE. Remove the JetBrains build. Update paths. |
| `golangci-lint.yml` (90), `govulncheck.yml` (57) | pull request, merge queue | one job each, matrix: proxy, tui | Go lint, known vulnerabilities | UNCHANGED if the endpoint stays in the same Go module. |
| `install-test.yml` (237) | push, pull request, merge queue | `bootstrap-dry-run`, `bootstrap-sudo-user` | The install script | CHECK. The install path changes if 4.0 installs no TUI and no workspace mount. I did not read the body. |
| `container-scan.yml` (252) | weekly, manual | `release`, `trivy`, `rocm`, `report`, `attestations` | Image vulnerability scan | MUST CHANGE (image list). |
| `checks-ran.yml` (80), `dev-results.yml` (163), `dev-results-check.yml` (102), `smoke-result.yml` (99) | pull request, merge queue, push | `checks-ran` (75), `queue-results` (45), `go-cache`, `lookup`, `smoke-result` | They confirm that other checks ran and report results | CHECK. Each new or renamed job name must match these lists and the branch rules. I did not read the bodies. |
| `fix-tests.yml` (91), `canary-check.yml` (71), `integrity.yml` (69), `hadolint.yml` (84), `dependency-review.yml` (78), `workflow-lint.yml` (119), `pr-title.yml` (53), `sonar.yml` (47), `scorecard.yml` (41) | mostly pull request | one or two jobs each (`fix-tests` 45, `check` 15) | Repository rules, Dockerfile lint, dependency review, workflow lint | UNCHANGED. |
| `release-files.yml` (80), `verify-tags.yml` (39), `staging-promotion.yml` (22) | release, push | one job each | Release signing and tag checks | UNCHANGED. |
| `weekly-cleanup.yml` (110), `star-chart.yml` (56), `bot-claim.yml` (50), `bot-new-issue.yml` (43), `bot-stale-claims.yml` (50), `bot-sync.yml` (58) | schedule, issues | one or two jobs each (`text` 90, `issue` 10) | Repository housekeeping | UNCHANGED. |
| `jetbrains-plugin.yml` (124) | push, pull request with path filter | `build-and-test`, `verify-plugin` (45) | The JetBrains extension | UNNECESSARY if the extensions go. |
| `vscode-extension.yml` (168) | push, pull request with path filter | `build-and-test`, `coverage-upload`, `test-results-upload` | The VS Code extension | UNNECESSARY if the extensions go. |

Other CI files that name these paths: `.github/dependabot.yml` (lines 41, 50, 88, 107), `codeql.yml` (lines 71-162), `scripts/ci/code_health.py`, `scripts/ci/production-readiness.py`.

One known risk from the board work, not verified in this inventory: the `dev` branch rules require a check with an exact name. A job rename without a rule change blocks the merge queue. Each step in 6.2 that renames a job must change the rule in the same step.

### 5.3 New workflows or jobs that the endpoint needs

All of these run without a GPU, against the fake llama server that `e2e-acceptance` already uses.

| # | Job | What it proves | Rough cost |
|---|---|---|---|
| 1 | Protocol conformance | Recorded chat-completions requests from each supported client (OpenCode and others) get a valid response: streaming and non-streaming, `tool_calls` shape, `finish_reason`, `usage`, error shapes. | One job, minutes. Fixtures are recorded request files. |
| 2 | Transcript derivation | Recorded transcripts give the expected facts: read set, write set, verification records, task contract, tier. | Part of `go-tests`. Table tests. |
| 3 | Import boundary | The endpoint binary does not depend on tool execution, `workspacefs` or the permission code. One `go list -deps` call and one text check. | Seconds. Add it to `code-health`. |
| 4 | Scratch sandbox isolation | The endpoint deployment has no `/workspace` bind, and the workspace routes of the sandbox are absent. | Part of `compose-validate` and `sandbox-tests`. |
| 5 | Client smoke test | A real client binary runs one task against the endpoint and the fake model. | One job, nightly, because client releases change. |
| 6 | Reference-client freeze | The frozen client's tests run only when its paths change. | Reduces cost: about 59 proxy test files (26,167 lines) and the 21 TUI test files leave the default path. |

## 6. Thread 6: proposed 4.0 layout and deletion order

### 6.1 Target layout

The plain form is one Go module with two commands. Go's `internal` rule lets the two commands share leaf packages only inside one module. A second module is possible later, when the reference client leaves the repository.

```
services/proxy/                      Go module (a rename to services/endpoint is optional and last)
  cmd/
    atlas-endpoint/                  /v1/chat/completions, /v1/models, /health, /ready, /events, /version
    atlas-reference-client/          /v1/agent, /cancel, /v1/permission, /workspace  (frozen)
  internal/
    openai/        chat-completions wire shapes: request, messages, tool_calls, SSE chunks, usage (new)
    transcript/    facts from messages: read set, write set, commands, outcomes, call signatures (new)
    toolmap/       one map for each client: client tool name -> ATLAS tool class (new)
    taskcontract/  exists; add contract inference from the user message (task_intake, task_obligations)
    ledger/        deliverable ledger; takes observations, does not read disk (from gates_ledger.go)
    route/         tier (task_tier.go) and the V3 route decision (candidate_route_*)
    candidates/    candidate policy, authorization, attribution, provenance (candidate_*, without grants)
    lens/          lens client and rules (lens.go, lens_identity.go, lens_required.go)
    gates/         response gates: reply text, evidence, plan, verification (from gates_exit.go, guardrails_reply.go, gates_completion.go)
    compiler/      context compiler: prompt, trim, pin (from model_prompt.go)
    modelio/       model call, reply parse, fenced channel, cut-call (model_*.go)
    events/        event stream (server_events.go, wire/events.go)
    v3client/ wire/ fencing/ logsafe/ shellcmd/ memoryenvelope/ shadowcapture/    exist; shared leaves
    agentloop/     FROZEN: loop*, tools*, tool_*, delivery*, permission and shell guardrails,
                   workspace observation, background jobs
    workspacefs/ assetlint/ projectcontext/    exist; disk readers; reference client only
clients/tui/                         FROZEN: the reference client's user interface
services/v3-service/                 kept; build verification takes files as a payload, not working_dir
services/geometric-lens/             kept, no change
services/sandbox/                    kept; scratch routes (/execute, /syntax-check) apart from workspace routes (/shell, /jobs)
deploy/, docker-compose.yml          two profiles: endpoint (default, no /workspace bind) and reference-client
tests/conformance/                   recorded client requests and expected response shapes (new)
tests/replay/                        reference client only
```

Import rule: `agentloop` can import each package. No package that `cmd/atlas-endpoint` uses can import `agentloop`, `workspacefs`, `assetlint` or `projectcontext`. Job 3 in 5.3 checks this rule.

### 6.2 Order of work that keeps the build green

Steps 1 to 6 are refactor and organization (#262, #265, #982). They change no behaviour. Steps 7 to 11 add the endpoint. They wait for the owner's decision on the 4.0 direction.

| Step | Change | Why the build stays green |
|---|---|---|
| 0 | Record the baseline on `dev`: all suites and `replay` pass. | Reference for each later step. |
| 1 | Delete `clients/extensions`, `jetbrains-plugin.yml`, `vscode-extension.yml`, their entries in `dependabot.yml` and `codeql.yml`, and their tests under `tests/`. Only if the owner agrees. | A leaf: no other code imports it. 73 files, 17,102 lines, plus 49 test files. |
| 2 | Delete observe-only code whose result no code reads. Candidate: `candidate_feasibility.go` (its header says "observe-only" and "consulted by nothing"). `observeInvocationFeasibility` has two call sites, in `delivery_edit_route.go` and `tool_write_v3.go`; remove them in the same change. Its telemetry record goes away, so the owner of that record must agree. | The compiler confirms it: the build fails if another reader exists. |
| 3 | #982 step 1: move the root package into one `internal` package (see the name recommendation in 4.3). Update `Dockerfile`, `scripts/ci/code_health.py`, lint config. | A move only. Tests move with the code. |
| 4 | #265: extract the files that use no run state into leaf packages: `task_tier.go`, `lens_identity.go`, `server_events.go`, `evidence_staging_contract.go`, `candidate_contract_gate.go`. One area for each pull request. | Each is a move with an export of names. |
| 5 | #982 step 2: put a plain facts struct between the executors and the gates. Executors write it. Gates read it. The disk functions of blocker 4 become inputs that the caller computes. | No behaviour change: the reference client fills the facts from disk as before. `replay` proves it. |
| 6 | Split `proxyChecks`: the phases `modelReply`, `exit` and `completion` move to `gates` with the facts struct as input. The other phases stay in `agentloop`. | Same rows, same order. `replay` proves it. |
| 7 | Add `openai`, `transcript` and `toolmap`, and a `/v1/chat/completions` handler that uses them. Today that route is `handlePassthrough` (`main.go:339`). Add the conformance and derivation tests. | Additive. A flag selects passthrough or the new handler until the suite passes. |
| 8 | Add the second command. Move the client routes to `cmd/atlas-reference-client`. Add the compose profiles. | Two binaries from one module. Each has its own job. |
| 9 | Sandbox and v3-service: build verification takes a files payload. The endpoint profile drops the `/workspace` bind. | The reference-client profile keeps the old path until it is frozen. |
| 10 | Evaluation scripts: `scripts/eval` gets an arm that drives the endpoint through a client. The `/v1/agent` arm stays for the reference client. Update `atlas doctor`, `scripts/install/verify-install.sh`, `scripts/ci/verify.py`. | Additive. |
| 11 | Freeze: put the reference client's suites behind path filters. Change the required checks in the same step. | The checks that remain required still run on each pull request. |

Stopping rule: after step 6, measure how many gate rows pass their tests with facts that come only from a transcript. If most PARTIAL and TRANSCRIPT rows in section 3 fail on recorded client transcripts, reassess the gate set before step 7.

## 7. What this inventory did not check

- Most files were classified from the header comment, the function list and the state references, not from a full read. A file can be in the wrong class. The 56 ENDPOINT-ADAPT proxy files have the highest risk.
- `docs/reference/ARCHITECTURE.md` after line 356 is unread.
- Most workflow bodies are unread. Triggers, jobs and timeouts come from a script that read the YAML keys.
- CI cost has no run-time data.
- The count of `AgentContext` fields (89) is my count. Issue #982 says 86.
- No real third-party client transcript was used. Each statement about what a client sends (tool result text, context trimming, tool names) is a property of the protocol, not a measured fact about OpenCode.
- `candidate_feasibility.go`: a reference search found two callers of `observeInvocationFeasibility` and no reader of its result. I did not check who uses the telemetry record that it writes.
