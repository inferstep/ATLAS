# Part 3: Architecture of the ATLAS 4.0 endpoint

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part tells what the endpoint does on each request, and what it does when a part fails.
Each mechanism has a status:

- **BASE**: part of the first working endpoint. It needs no experiment to exist, only tests.
- **GATED**: built as a prototype first. It enters the product only if its experiment in [Part 5](5-experiments.md) passes.
- **LATER**: not in release 4.0 unless a measurement asks for it.

---

## 3.1 The boundary

| Owner | Owns |
|---|---|
| Client (for example OpenCode) | Tools, the workspace, permissions, undo, the user interface, the stored conversation. |
| ATLAS endpoint | What the model sees on each turn. What leaves the model toward the client. How much compute a turn gets. The record of the session. |
| Engine (for example llama.cpp `llama-server`) | Token generation, the chat template, the prompt cache. |

Rules that the endpoint obeys without exception:

1. The endpoint does not read the workspace and does not write to it.
2. The endpoint does not run a command of the user.
3. The endpoint does not offer the client a tool that the client did not send.
4. The endpoint does not refuse a request because an optional part is down.
5. A check that did not run is reported as "not run". It is never reported as a pass. (This rule comes from ADR 0011 and stays.)
6. The endpoint does not refuse a model reply that has a valid form. (Lesson of issue #328.)

## 3.2 Three levels of work

The endpoint selects one level for each request. A higher level adds to the lower level.

| Level | Name | What the endpoint does | What it needs | Status |
|---|---|---|---|---|
| 0 | Pass-through | It forwards the request body to the engine without change. It adds only the keepalive (3.12). | Nothing. | BASE |
| 1 | Generic | It masks old tool results (3.7). It checks each tool call against the tool schemas in the request (3.10). It detects repeated calls (3.10). It repairs a failed check with the exact error (3.9). | A Chat Completions request with tools. No knowledge of the client. | BASE |
| 2 | Profiled | It shows the model a short tool view (3.8). It parses tool results into the ledger (3.6). It builds the compiled prompt (3.7). It checks that an edit applies (3.10). It adds the completion note (3.11). It runs the turn verifier (Part 3c). | A client profile that matches the request (3.8). | GATED, one mechanism at a time |

Why three levels: Level 1 has no dependency on a client version, so a client update cannot break it.
When a profile does not match, the endpoint goes down to Level 1 and records the event.
When Level 1 has an internal error, the endpoint goes down to Level 0 and records the event.

**The turn verifier is a Level 2 mechanism** (added on 2026-11-17). It reads the checked facts of the ledger, so it needs a profile.
Below Level 2, the verifier is off: ATLAS delivers candidate 1 with the response gates of that level.
The verifier is GATED like each Level 2 mechanism, with one difference: it gives V3 its route signal.
So a result "no difference" or "harm" in its Phase 3 arm goes to the owner. No rule archives it (Part 3c, section 3c.6, step B).

A user can set the highest permitted level (`off`, `generic`, `profiled`). The default is the level that passed the proof run ([Part 7](7-benchmark.md)).

## 3.3 The path of one request

1. **Receive.** Check the API key (3.14). Send the HTTP response headers at once (3.12).
2. **Classify.** Decide the request kind by rule (3.5): agent turn, side call, or unknown.
3. **Identify.** Find the client profile and the session (3.4).
4. **Read the transcript.** Package `transcript` turns the messages into facts: user requests, tool calls, tool results, file views, writes, commands, repeats (3.6).
   Each fact gets a task number and a request number. A message that the user typed starts a new task ([Part 3b](3b-session-task-turn.md), section 3b.4).
5. **Reconcile.** Compare the transcript with the session store. Detect a retry, a fork, or a compaction by the client (3.4).
   The session store is not a copy of the session, and ATLAS never sends it to the model. It holds only what the transcript cannot give.
6. **Select the level** (3.2) and the turn policy (3.9). Package `turnpolicy` does this. It comes from two functions of release 3.x:
   `classifyAgentTier` (`task_tier.go`) gives the kind of the task. `classifyFileTier` (`tools.go`) tells if a write is a code file.
   [Part 3a](3a-turn-flow.md), section 3a.3 lists each 3.x component for the level and the compute, and tells which one stays.
7. **Build the request packet** (3.7) and the tool view (3.8). The request packet is the prompt for this one turn. It has parts from three scopes: the turn, the task and the session (Part 3b).
8. **Call the engine.**
9. **Parse the reply** into text and tool calls. Check each tool call against the schema that the client sent, and write it into the `tool_calls` field of the reply (3.8).
   ATLAS runs no tool. The client reads the field, asks the user for permission, runs the tool, and sends the result in the next request.
10. **Run the response gates** (3.10), cheapest first.
11. **Repair, route or deliver.** If a gate fails and budget remains, call the engine again with the exact error (3.9).
    If the gates pass, the turn verifier gives p for the answer (Level 2; Part 3c, section 3c.3). An answer with p at or above the deliver threshold is delivered.
    Each other answer goes through the stages of V3 in the same request. The stages have a limit of counts, not of time (3.9). Then ATLAS delivers the candidate with the highest p.
    ATLAS writes no tool call of its own. The model starts each check ([Part 3a](3a-turn-flow.md), section 3a.5).
12. **Send** the reply as a stream, with `finish_reason` and `usage` (3.12).
13. **Record** the turn in the session store and in the event log (3.13).

If a step from 3 to 7 has an internal error, the endpoint goes down one level and continues (3.16).
If a step from 9 to 11 has an internal error, the endpoint delivers the reply of the engine without the gates.
If it cannot map that reply to the tools of the client, it calls the engine again with the original request body (Level 0).

## 3.4 Session identity and the session store

**The problem.** [RECORD] Today one `/v1/agent` request holds the full run (`server_agent.go:45`, `loop.go:778`).
In the endpoint, one task is many requests. The Chat Completions protocol has no session field.

**Design decision: derive first, store second.**

- The endpoint derives each fact that the transcript can give, again on each request. A restart of ATLAS loses none of these facts.
- The session store holds only what the transcript cannot give:
  1. The messages from before a compaction by the client.
  2. The repairs that ATLAS did inside a request. The client never sees them.
  3. The pinned first request and the corrections of the user, when the client removed them.
  4. Timing and token numbers for each turn.

**Session key.**

- From a header, when the profile names one. [MEASURED] OpenCode 2.2.7 sends `x-opencode-session`, `x-session-id` and `x-session-affinity` on each request. [LIT, code reading] It also sends `x-opencode-session-id`, and a subagent sends `x-opencode-parent-session-id`.
- The profile names exactly one header as the key. The OpenCode profile uses `x-opencode-session`.
  It does not use `x-session-affinity`. [LIT, code reading] A subagent sends the id of its parent there (`research/07-gap-review.md`, finding 13). Phase 2 records a subagent session to confirm this.
- If no header exists: a fingerprint. The fingerprint is a hash of the system prompt and of the first user message.
- [LIT, code reading] Crush and Goose send a session header. Cline, Roo Code, Continue, Zed, Aider and Qwen Code send none by default. They get the fingerprint.

**Store form.** One directory for each session, with two append-only JSON-lines files: `messages` and `events`.
Each message record has a hash of its content and the hash of its parent message. The records thus form a tree.
An incoming transcript is one path in that tree. No database is necessary.

**The hash form.** The hash of a message covers its role, its text, and for each tool call the name and the arguments as JSON with sorted keys.
It does not cover ids, `reasoning_content`, cache marks or white space at the end. A client can change those between two requests.

**Reconcile rules.**

| The incoming transcript… | Meaning | Action |
|---|---|---|
| extends the newest stored path | The next request. | Append the new messages. |
| is equal to a stored path that has no stored reply | A retry after a timeout or a disconnect. | Work again. Keep the repair counter of that turn. |
| is equal to a stored path that has a stored reply | The user asked for a new reply, or the client lost the reply. | Work again. Store the new reply beside the old one. Do not send the stored reply. |
| has the calls of a stored path, with some tool results shorter or removed | The client removed old tool output. | Continue the path. Keep the facts from the removed results, with the mark "from the store". |
| leaves a stored path at some message | Undo, edit, or fork in the client. | Append a new branch. Derived facts come from the incoming path only. |
| has the same session key and a different start, and the profile recognizes the summary message of the client | Compaction by the client. | Start a new path. Carry the pinned request, the corrections and the ledger from the old path. Mark carried facts as "from before compaction". |
| has the same session key and a different start, without that summary message | The user changed the first message. | Start a new path. Carry nothing. |
| names a different model than the turn before | The user changed the model. | Continue the path. Use the model profile of the new model. Record the event. |
| has a fingerprint key and no stored match | A new session. Or a compaction that ATLAS cannot recognize. | Start a new session. |

The last row is a known limit: without a session header, a compaction by the client looks like a new session.
The pinned request is then lost. Two things decrease this risk.
First, ATLAS reports the token count of the compiled prompt (3.12), so the client seldom starts a compaction.
Second, the tier-1 client sends a header.

**Concurrency.** One lock for each session, for agent turns. A second agent turn for the same session waits, and the keepalive of 3.12 runs while it waits.
Side calls, such as the title call, do not take the lock. Requests of different sessions run in parallel, up to the engine slots (3.15).

**Retention.** The store deletes a session after 14 days without a request. The user can set the number of days, or turn the store off. With the store off, the endpoint still works; it loses only the four items above.

## 3.5 Request kinds

| Kind | How the endpoint knows | Action |
|---|---|---|
| Agent turn | The request has `tools`. | Level 1 or 2. |
| Chat turn | No `tools`, and no profile rule matches. | Level 0. |
| Title call | [MEASURED] OpenCode sends one request with no tools for each new session, to make a title. The profile recognizes its system prompt. | Level 0, with a small token limit, on a side slot (3.15). |
| Compaction call | [LIT, code reading] OpenCode sends the full conversation plus summary instructions. The profile recognizes the instructions. | Level 1 (masking), so that the request fits the window. Record the event. |
| Subagent turn | A parent-session header. | Its own session. Same rules as an agent turn. |
| Unknown | None of the above. | Level 0. |

LATER: ATLAS can answer a compaction call from its own ledger, without a model call. This needs a measurement first.

## 3.6 The ledger

The ledger is the rule-built record of the work. The endpoint builds it from the transcript on each request.
Each entry carries a task number and a request number. The entries of the current task are the task ledger; only they go into the prompt in full.
The ledger also holds the state table and the file copies (Part 3b, section 3b.5). A task card is a view of the ledger entries of one task. [Part 3b](3b-session-task-turn.md) has the rules for earlier tasks.

**Design rules** (each has a source in `research/01-context-management.md`):

- R2. Rules build the ledger, item by item. A model never rewrites it. [LIT] One model rewrite collapsed a context from 18,282 to 122 tokens (ACE).
- R3. The first request, the constraints and each later user message stay word for word. [LIT] A consolidated request keeps 87 to 99 % of single-turn quality for 8 to 14 B models; a request in pieces keeps 50 to 63 % ("Lost in Multi-Turn").
- R4. Failures and their error text stay. [LIT] A removed error makes the model repeat the failure.
- R6. One file copy for each file: the newest complete copy, with each later edit applied. A command that moves or deletes the file makes the copy void.
  A shell command that can change the file marks the copy stale.
- R8. An obligation that was met stays in the ledger with its evidence. A later edit to the same file sets it back to "not verified".

**Fields.**

| Field | Source | Level |
|---|---|---|
| The request of each task, word for word. Session rules, word for word. | User messages in the transcript, plus the store after a compaction. | 1 |
| Tool calls: name, arguments, signature, count of repeats | Assistant messages. | 1 |
| Failures: the last error texts, word for word | Tool results. Level 1 keeps the newest results. Level 2 recognizes an error by the profile. | 1 and 2 |
| File views: path, line span, the message that holds the text, stale mark | Tool results of the read class, through the profile's result parser. | 2 |
| Writes: path, what ATLAS sent, whether the result reported success | Tool calls of the write class and their results. | 2 |
| Known file content | A full view, or a whole-file write that succeeded, plus edits that succeeded after it. | 2 |
| Commands: text, class, outcome when the result shows it | Shell tool calls. The class comes from the existing `internal/shellcmd` package. | 2 |
| Obligations: named output files, a demand for tests, each with a status | The existing rules in `task_intake.go` and `task_obligations.go`, applied to the user messages. | 2, GATED |
| Plan and active step | A plan call. | GATED (a mechanism test of Phase 3 decides) |

**What the ledger cannot know.** [RECORD] `research/05-code-inventory.md` section 2.4 lists eleven facts that no transcript gives. The important ones:
the bytes of a file after a tool call, the effect of a shell command on files, a structured exit code, and whether the client cut a result.
The design accepts this limit. Where 3.x used a hash of the file, 4.0 uses the order of events: "a write came after the last passing run".

## 3.7 The context compiler

**Why.** [LIT] Long input decreases the quality of small models. NoLiMa: Gemma 3 12B falls from 87.4 to 39.9 at 4,000 tokens and to 7.3 at 32,000 tokens.
[MEASURED] The first OpenCode request already holds a system prompt of 23,239 characters and tool definitions of 14,042 characters.

**Two forms. The simple form is the baseline and the fallback.**

1. **Masking** (BASE, Level 1). Keep the system prompt, the tools, each user message, and the last K tool results in full.
   Replace each older tool result with one line, for example `[result removed: read of src/app.py, 120 lines]`.
   Each tool call keeps its paired tool message, so the sequence stays valid for the chat template.
   [LIT] Masking is equal to a model-made summary at about half the cost ("The Complexity Trap"). K = 10 was best in SWE-agent and K = 58 in OpenHands, so K is tuned for each client.
2. **Compiled prompt** (GATED, Level 2), also named the request packet. The order of the parts is fixed, with the most stable part first:
   1. System text and tool view.
   2. Session rules, word for word.
   3. Session map: each user message of the session, word for word.
   4. Selected cards and regions: the regions of earlier tasks and of old turns that the rank chose for this turn.
   5. The request of the current task, word for word.
   6. State table and task ledger: the entries of the current task, append-only. The fields that change come last: stale marks, the active step.
   7. File content: the file copies of the working set.
   8. The last K turns, word for word.

   Parts 2 to 4 are the session scope. Parts 5 to 7 are the task scope. Part 8 is the turn scope.
   An earlier task does not put its turns into the prompt. It puts in its user message, and the regions that the rank chose for this turn.
   A session index holds each old item. It needs no model, no database and no embeddings.
   If the output of the model uses a name that has no fact in the packet, the facts for that name enter the next packet (recall on a miss).
   [Part 3b](3b-session-task-turn.md), sections 3b.4 to 3b.7 have the rules, the rank, the start budgets and the first measurement on real sessions.

   The key order inside each part is fixed. No timestamp appears in the prompt. A stable start lets the engine reuse its prompt cache.

**Rule for the compiled prompt to enter the product** (falsifier F1 in Part 5): it must beat masking on medium and long tasks. If it does not, 4.0 ships masking only.

**Removed content.** The one-line mark names the file, so the model can read the file again through the client. Release 4.0 has no other way back.
[LIT] A recall tool that the model must call gave no gain (arXiv:2609.20804), so 4.0 has no such tool.
LATER: a rule that puts a removed result back when the model names its file again. It needs its own experiment.

**Token budget.** The endpoint estimates tokens from characters, with a ratio that it corrects from the `usage` numbers of the engine. The target size for each model is a field of the model profile. Phase 0 sets the first value.

**Overflow.** The rule depends on the level.

- Level 0: the endpoint returns the context error of the engine in the OpenAI form. It changes nothing. [LIT, code reading] OpenCode then compacts the session and sends the request one more time. P0-7 tests this.
- Level 1 and 2: masking keeps the request below the window. If one tool result alone is too large, the endpoint keeps its first part and its last part and puts the mark `[N lines removed by ATLAS]` between them. The event is `overflow_cut`.

## 3.8 The tool surface and client profiles

**A client profile is a data file.** It has:

- how to recognize the client and its version (header, user agent, the set of tool names);
- the session header;
- a map from each client tool to an ATLAS tool class (`read`, `search`, `write`, `edit`, `shell`, `other`);
- a short description for each tool, for the model;
- a parser for each tool result that the ledger reads (read result, edit result, shell result, error form);
- the text blocks of the client's system prompt that ATLAS can replace with its own short text;
- the system prompts of the side calls (title, compaction).

The gate and ledger code names tool classes only. [RECORD] Today the proxy names its own tools as constants in gate code (`research/05-code-inventory.md` section 2.6). That coupling ends.

**Rules.**

- ATLAS replaces only the text blocks that the profile recognizes exactly. All other text reaches the model word for word. This covers the rule files of the user (for example `AGENTS.md`) and the `<env>` block.
- A tool that the profile does not know (for example a tool of the user's MCP server) reaches the model without change.
- [MEASURED] 15,251 of the 23,239 characters of the system prompt are the `<available_skills>` block. It lists the skills that this user installed. The model needs the block only while the `skill` tool is in the tool view.
- Hiding a tool is GATED. The first step is short descriptions for all tools. A tool is hidden only when a measurement shows a gain, and the user can turn the hide list off.
- **Drift.** When a recognizer or a parser does not match, the endpoint uses the original text for that part, records a `profile_drift` event, and continues. When the tool set itself does not match the profile, the request runs at Level 1.
- **Drift watch.** A scheduled CI job installs the newest version of each tier-1 client and runs it against a mock engine. It compares the request with the recorded request. A difference opens an issue. [MEASURED] The capture method works: the author recorded complete OpenCode requests with a mock endpoint.

**Plain-text file bodies** (GATED). [RECORD] The proxy has a "fenced channel" because a 12B model fails to write dense code inside a JSON string.
In the endpoint, the model writes a file body as plain text in a marked block, and ATLAS builds the client's `write` or `edit` tool call from it.

- The model sees one way to write a file. The `write` tool is not in its tool view at the same time.
- A small file is a whole-file body. A large file is one or more search-and-replace blocks.
- The fence adapts to the body: it is longer than the longest run of backticks in the body. The prototype of the author does not do this yet; that is a known defect of the prototype.
- If ATLAS cannot parse the block, it asks the model one time with the exact error. If that fails, it sends the text to the client as a normal reply. It does not refuse.
- The history must agree with the instruction. The client sends each converted call back as a `write` call, which the model cannot see in its tool view.
  ATLAS thus stores the reply of the model as the model wrote it. In the prompt, each old converted call appears in that form, with its result as one line after it.
  The engine conformance suite checks that the chat template accepts this sequence. P0-6 measures its cost. If the template rejects it, the channel is not built.
  With the session store off, the channel is off.
- A body that the length limit cut is not asked for again in the same form. The repair names the limit and asks for a smaller step.
- Entry rule: the Phase 0 baseline must show the problem (invalid JSON arguments, or replies cut by the length limit) and the plain-text arm must decrease it.

**Model profile.** A second data file, for each model: the token budget of the compiled prompt, thinking on or off, and which GATED mechanisms passed for this model.
ATLAS does not change the sampler settings of a request in 4.0. The proof run can thus use the same sampler settings in both arms.
Release 4.0 has one tier-1 pair: OpenCode with the default model. Each other pair runs at Level 1 until someone measures it.

## 3.9 Compute for one turn

[LIT] `research/02-test-time-compute-and-selection.md`: the value of extra samples depends on the verifier. Without a real check, more candidates give no gain.
[RECORD] V3 used about one third of model-server time in held-out block 1 and showed no valid gain.

**Policy.**

1. The model makes one answer to the request of the client. ATLAS does not send it yet. This answer is candidate 1 (V3 calls it the probe).
   Only this answer shows if the turn writes a code file. An answer that passes its checks and has a p at or above the deliver threshold is delivered. For such an answer, the one-token self-check of the turn verifier is the only added model call (Part 3c, section 3c.3).
2. Static checks run before delivery (3.10).
3. If a check fails: repair inside the request. The model gets its reply and the exact error. At most 2 repairs.
   For a write of a code file, the repair is the PR-CoT stage of V3.
4. If the repairs fail: deliver the best candidate. The client then runs the tool and returns a real error. The next request has real feedback.
5. Across turns, the ledger counts failures for each file and each call signature. After 3 failures of one kind, a rule adds one short corrective line to the next prompt, for example "The edit did not match 3 times. Read the file again." [LIT] Harness-side loop regulation raised a 4B model from 27.9 to 59.5 on AgentBench (Life-Harness, arXiv:2605.22166). Those rules were made for specific environments, so each rule here needs its own test.
6. A turn goes through the V3 pipeline (owner decision of 2026-11-11; [Part 4](4-research-items.md), section 4.3).
   One turn is one pipeline run, and it can have several requests. ATLAS delivers the most probable answer: text, or a call of any tool.
   The difficulty route is p of the turn verifier (Part 3c, section 3c.3). An answer with p at or above the deliver threshold keeps candidate 1. Each other answer gets 3 candidates.
   A failure at the client comes back in a later request. It moves the turn to its next stage. The sandbox stage applies to a write of a code file only.
   [Part 3a](3a-turn-flow.md), section 3a.4 has the full rule and the five sources that can verify a candidate.
   ATLAS has no tool runner of its own. Release 4.0 has no trial of a candidate by the client (LATER).
   V3 selects the candidate with the highest p, and it repairs when no candidate passes its checks. The endpoint delivers one answer: text, or a tool call. The other candidates go into the request record.
   If the V3 service is down or gives an error, the endpoint delivers the candidate with the highest p, or the first reply when no candidate has a p. A failure of V3 never fails a request.

**No time limit (the owner, 2026-11-17).** ATLAS has no deadline for a request. No part of the request path has a time limit.
The owner's reason: a time limit gives a different result on a slower machine, and the cause of such a failure is very hard to find.
The work of one request has a limit of counts: 6 candidates in 2 rounds, and 2 repairs (start values, fields of the configuration).
So one request gives the same number of steps on each machine. The request record holds each stage with its time, so a long request shows its cause.
The cost: a request with a low p can take many minutes. [RECORD] 3 candidates cost about 162 seconds in release 3.x.
The user sees the work in the stream (3.12), and the user can stop the request in the client. Risk RP33 has this cost.
A request with `stream: false` has no stream. It has no time limit also. [LIT, code reading] The strictest client that sends such requests cuts the request after 120 seconds.
ATLAS then records `client_gone` with the stage.

**Removed from the turn path:** the Geometric Lens only. The stages of V3 stay: the self-generated tests, PlanSearch, DivSampling, Budget Forcing, PR-CoT and the Refinement Loop.
[Part 4](4-research-items.md), section 4.3 gives the defect and the change of each stage.
The Geometric Lens does not return (Part 4, section 4.1). The turn verifier of Part 3c gives the score for the route and for the selection: the checked facts, then the self-check of the main model.

## 3.10 Response gates

A gate checks the reply of the model before delivery. Gates run in order of cost, cheapest first. All gates run before delivery; none runs after.
[RECORD] In block 1, V3 generated candidates before the syntax gate, and a refusal came after the model call. 56 of 102 failure-streak calls were refusals by ATLAS's own guards.

| Family | Gate | Needs | Status |
|---|---|---|---|
| Form | The tool name is in the request's tool list. | Level 1 | BASE |
| Form | The arguments are valid JSON and match the tool's schema (required fields, types). | Level 1 | BASE |
| Form | The reply is not empty and was not cut by the length limit in the middle of a tool call. | Level 1 | BASE |
| Loop | The same call signature came N times with the same result. | Level 1 | BASE |
| Loop | The output stream repeats itself (a text check, for example repeated n-grams). [MEASURED] A replay on 2,145 recorded streams found 24 of 26 loops on the test runs, with false alarms on 0.68 % of the streams with no loop (`research/14-loop-text-check-replay.md`). The 1,180 streams of #261 were not found. | Level 1 | BASE |
| Apply | An `edit` call: the old text is in the known content of the file exactly one time. Only when the content is known and not stale. | Level 2 | GATED |
| Apply | A whole-file body parses. ATLAS uses the scratch route `/syntax-check` of the sandbox, which needs no workspace. | Level 2 | GATED |
| Text | The reply promises work and stops (`promisedContentGate`, `deferredReplyGate`, `announcedToolGate`). [RECORD] 3 of the 22 exit gates of 3.x work from reply text alone. | Level 1 | GATED: port one at a time, each with replay tests |
| Transcript | The 9 exit gates of 3.x that work from transcript facts, for example `unreadCitationGate` and `actionGate`. | Level 2 | LATER |

Gates that 3.x has and 4.0 does not port: the 4 exit gates and 2 completion rows that need the disk or a process
(`routeContractGate`, `backgroundGate`, `staleProbeGate`, `claimCheckGate`, `declaredCompletion`, `background`).
The client owns those facts.

**Rule for the apply gates:** an apply gate never blocks a call. A failed check starts one repair with the reason. If the repair fails, the call goes to the client, and the client's real result decides.
The gate is built only if its prediction agrees with the client's result in 98 % or more of the cases of P0-1.
A reply with several tool calls is checked call by call, in order. The known file text after call n is the input of the check for call n + 1.

**Rule for each ported gate:** it comes with a replay test from recorded sessions, and with a count of how often it fired wrongly. [RECORD] The phrase-list reply check of #273 is the example of a gate that fires wrongly.

## 3.11 Completion

[RECORD] False completion is the largest recorded defect: 4 of 4 for ATLAS and 21 of 22 for the bare model in block 1.

ATLAS cannot stop the client. Release 4.0 has two tools for this. Each one gives facts. No tool forces an action:

1. **The work state** (GATED). A block of the state table in each request packet. It shows the request, each file that this task changed, and the last result of each command.
   A change with no command after it has the line "No command ran after this change". The package `ledger` writes the block from the tool results. It gives no instruction.
   The model then selects the check itself, as a normal tool call. [Part 3a](3a-turn-flow.md), section 3a.5 has the design, the measure and the risks.
2. **The completion note** (GATED). When the model sends a final reply, a rule compares the ledger with the obligations. ATLAS adds one short block to the reply: what a command verified, and what no command verified. A rule writes the note; the model does not. The note is for the user.

The owner's direction of 2026-11-11 removed two tools of the third version. The evidence request is deleted. The check sub-turn is LATER.
Both needed a rule set: a trigger, limits and an entry condition. ATLAS now adds no turn, holds no reply and writes no tool call.

The measure is the false-completion rate in the benchmark. The grader reads the reply of the model before ATLAS adds the note, so the note cannot improve its own measure.
The benchmark also counts false alarms: delivered tasks where the note said "not verified".

LATER: a tool call that ATLAS composes without a model call, for example a `read` of a stale file. It saves a model turn. It also puts a call into the conversation that the model did not make, so it needs its own experiment.

## 3.12 The stream toward the client

[MEASURED] OpenCode waited 603 seconds for the first content of a turn and then completed normally. This was true with no keepalive, with SSE comment lines, and with `reasoning_content` chunks. In each case the response headers had arrived at once.
[LIT, code reading] OpenCode permits 300 seconds until the response headers and 900 seconds between chunks. Other clients are stricter: Crush 120 seconds between chunks, Qwen Code 120 seconds to the first response and 15 minutes for one stream, Codex 300 seconds between events.
[LIT, code reading] Crush, Qwen Code and Codex CLI do not count an SSE comment line as stream activity. They count a data chunk. (SSE is the server-sent events form of a stream.)

**Rules.**

1. Send the response headers at once.
2. Send the thinking of the model as it comes (the owner, 2026-11-17). Each thinking token of each candidate and of each repair goes out at once, as a `reasoning_content` delta.
   At each change of stage, ATLAS adds one plain line, for example "ATLAS: candidate 2 of 3". [MEASURED] OpenCode shows `reasoning_content` as "Thinking". [LIT, code reading] All ten clients read `reasoning_content` or `reasoning`.
   When no token came for 15 seconds, ATLAS sends one status line with the stage and the time, for example "ATLAS: the engine reads the prompt, 30 s". This is the keepalive.
   It covers a silent gap only. [LIT, code reading] The strictest client cuts a stream after 120 seconds with no data chunk.
3. On an agent turn, hold the answer until ATLAS selected it: the `content` and the `tool_calls`. Then send it. The thinking is not held.
   A gate cannot check an answer that already left, and the client would run a tool call that ATLAS did not select.
4. On a Level 0 request, pass the stream of the engine through as it comes. The keepalive of rule 2 is the only addition.
5. Always send `finish_reason`. [LIT, code reading] OpenCode treats a stream without it as an error.
6. Send `usage` when the client asks (`stream_options.include_usage`). `prompt_tokens` is the size of the prompt that the model processed. This is the true number. It also keeps the client's own compaction away, because the compiled prompt is small.
7. When the client disconnects, cancel the engine call. [LIT, code reading] Clients send a timed-out request again, 3 to 5 times. The cancel makes sure that the repeat does not run beside the old call on one GPU.
8. Remove the ATLAS lines, and the thinking of each candidate that ATLAS did not deliver, from the `reasoning_content` in the history that comes back.
   [LIT, code reading] Crush, Zed and Qwen Code can send earlier reasoning text back. Each ATLAS line starts with a fixed mark and names its candidate, so a rule can find each block.
9. Accept `stream: false`. [LIT, code reading] Goose, Qwen Code and Aider can send it. The gates are the same; only the reply form changes. Such a request has no stream, so it has no thinking text and no keepalive (3.9).
10. Serve `GET /v1/models` with the context limit that the client must assume (`meta.n_ctx`). [LIT, code reading] Goose reads this value. For each other client, the guide names the configuration key.

Cost of rule 3: the answer text comes as one block at the end of the request. The user sees the thinking live before it. Live answer text is LATER.

[DESIGN, not tested] Three points of rule 2 are open:

- No test sent a continuous thinking stream of several candidates to a client. The conformance suite of Phase 2 does this for each tier-1 and tier-2 client.
- The V3 service must pass the tokens of each stage to the endpoint as they come (Part 8, item 2.13). In release 3.x it returns one result at the end.
- A model profile with thinking off gives only the ATLAS lines. OPEN: if the draft of a candidate then goes out as thinking text.

## 3.13 The record of each turn

Each turn writes one record: the level, each mechanism that changed something, each gate result, each repair, token numbers and times.
It also holds the p of each output that the turn verifier scored, the time of each score, and how the turn ended (Part 3c, section 3c.4).

- The benchmark reads these records. They make each mechanism measurable alone (rule R13 of `research/01-context-management.md`).
- The existing event stream route (`/events`) shows them live.
- One command prints what ATLAS did on a turn, in plain text.

**Switches.** Each GATED mechanism has a switch, so that an experiment can remove it.
[RECORD] A default-off flag became an unmeasured parallel path in 3.x (#148). Thus two rules:

1. CI runs the replay suite with each switch in both positions.
2. Before the release, each mechanism is either on in the release configuration or deleted from the code. No mechanism ships in the off position.
   Exception: the stages of V3. No stage of V3 is deleted without a decision of the owner (Part 4, section 4.3). Experiment V1 sets only the default position of its flag.

## 3.14 Security and privacy

- The endpoint listens on `127.0.0.1` by default. Each request needs the API key, also on `127.0.0.1` (Part 2a, section 2a.5). `/health`, `/ready` and `/version` need no key. The key for clients is not the service token. The existing service-token code is the base.
- A tool result is data. No text inside a tool result changes what ATLAS does. Rules read structure (paths, exit status, error forms) and nothing else.
- ATLAS never composes a command. If it later composes a read call (3.11, LATER), the path must be inside the working directory that the client named.
- A repair changes only the call that failed. It adds no new file and no new command.
- The session store holds the user's code and prompts. It stays in the user's data directory with owner-only permissions. Logs go through the existing `logsafe` and `private_values` code.
- The client keeps its permission questions and its undo. ATLAS does not try to go around them.
- The compose file binds each port as `127.0.0.1:port:port`. A port without an address is open to the network, also when the server inside listens on `127.0.0.1`.
- A recorded request is test data only when it comes from a clean client configuration in a container. [MEASURED] A request of a real user holds the list of the user's skills and paths.
  A CI check searches the fixture folder and each published transcript for home paths, user names and key patterns, and fails on a match.

## 3.15 The engine contract

**Required from an engine:** `POST /v1/chat/completions` with tools, with and without a stream, and `usage` numbers.

**Used when present (llama.cpp):** `cache_prompt` and `id_slot` (prompt cache and slot selection), `timings`, `/tokenize`, `/props` (context size).

**Required for the turn verifier:** the log-probabilities of the first output token, for a request with a limit of one token.
[MEASURED] Stock `llama-server` gives them. They are also in the standard interface of vLLM and SGLang.
With an engine that does not give them, the verifier is off (3.16). The other parts of Level 2 still work.
An engine profile is one data file for each engine: the chat template, the tool-call parser, the sampling parameters, the cache behavior and the log-probabilities (Part 4, section 4.4).

**Consequences.**

- The default image uses stock llama.cpp at a pinned recent release. It has no hidden-states patch.
  [RECORD] The patch is not a runtime need of the lens. It serves the steering-vector build and one unused option, and it holds llama.cpp at a commit of 2026-05-10 (`research/04-lens-and-v3-audit.md` section 1.7).
- An engine upgrade becomes a change of one pin, plus the engine conformance suite: tool-call parsing for the default model, prompt-cache reuse, and the context-window report.
- The form gate (3.10) is necessary with each engine version. [LIT] For Gemma 4, the tool grammar of llama.cpp does not enforce the argument schema of a tool (llama.cpp pull request 31915, open on 2026-11-08).
- [LIT] New llama.cpp reports the cached tokens of each request (`timings.cache_n`). The request record stores this number when the engine gives it.
- Slots and window: the release configuration has two slots, with a window of 32,768 tokens for each slot. Phase 0 and the proof run use the same two numbers. P0-6 measures if a second slot is worth its memory.
- Slots: one session uses one slot for all its agent turns, so its cache stays warm. Side calls use another slot when one exists. With one slot, the title call still runs, and the record shows the cache loss.
- Steering vector: off in the default image ([Part 4](4-research-items.md)).
- The flags `--embeddings` and `--pooling none` leave the default image. They exist for the lens only.
- Another engine can serve the endpoint when it meets the required contract. Release 4.0 tests llama.cpp only. Part 4 has the notes on other engines.

OPEN (needs one GPU booking): the prompt-evaluation time of the compiled prompt against the growing transcript on the reference GPU; and whether Gemma 4 needs `--swa-full` for cache reuse. Experiment P0-6 measures both (Part 5).
[Part 3b](3b-session-task-turn.md), section 3b.7 has the replay numbers of the prompt cache, and the plan for the cold start of a session.

## 3.16 What happens when a part fails

| Failure | Behavior | Visible as |
|---|---|---|
| No API key, or a wrong key | HTTP 401 with an error body in the OpenAI form. The message has the fix, and it names no client (Part 2a, section 2a.5). | Client error. |
| Engine is down when the request arrives | The endpoint checks the engine before it sends the response headers. HTTP 502 with an error body in the OpenAI form. | Client error. |
| Engine fails after the response headers left | One error chunk in the OpenAI form. Then the stream ends without `finish_reason`. | Client error. Phase 2 records how each client shows it. |
| Internal error at Level 2 | Run the request at Level 1. | Event `level_down`. |
| Internal error at Level 1 | Run the request at Level 0. | Event `level_down`. |
| Profile does not match | Level 1. | Event `profile_drift`. |
| Session store cannot be written | Continue without the store. | Event `store_off`, and `atlas doctor`. |
| Scratch sandbox is down | Skip the syntax gate. | The record says "syntax: not run". |
| The count limit of the stages is reached | Start no new candidate and no new repair. Deliver the candidate with the highest p. | The record says which checks did not pass. |
| Request larger than the window, Level 0 | The context error of the engine, without a change. | Client error. The client can compact. |
| Request larger than the window, Level 1 and 2 | Masking. Then a cut of one result that is too large (3.7). | Event `overflow_masked` or `overflow_cut`. |
| Client disconnects | Cancel the engine call. | Event `client_gone`. |
| The engine gives no token log-probabilities | The turn verifier is off. ATLAS delivers candidate 1 with the response gates only. V3 makes 1 candidate. | Event `verifier_off`. The record says "not verified". |
| The engine gives no token for a long time | ATLAS waits, and it cuts nothing. The keepalive shows the stage and the time (3.12). The user can stop the request in the client. | The request record holds the time of each stage. |

No row ends with ATLAS holding a request that the bare engine could answer.

## 3.17 What this design deliberately does not have

- No embedding retrieval. [LIT] None of eleven production harnesses uses it for code.
- No model-written summary of the context.
- No recall tool for the model.
- No long plan protocol in the prompt. [LIT] A plan/execute/submit prompt decreased every small model by 5 to 33 points (AgentFloor, arXiv:2605.00334).
- No Geometric Lens: it is removed and has no return path. No activation steering in the default path.
- No Responses API in 4.0. Codex CLI needs it and is thus not a 4.0 client.
- No second path that is off by default.

## 3.18 Open design questions (each has an experiment in Part 5)

1. Does the default model need the plain-text body channel under OpenCode? (P0-3)
2. Which K and which token budget are best for the default model? (P0-4)
3. Does the compiled prompt beat masking? (P0-5)
4. Does the short tool view help, and can a tool be hidden without harm? (P0-2)
5. How does OpenCode write a read result, an edit result and a shell result? The profile parsers depend on it. (P0-1)
6. Does the prompt cache survive the compiled prompt on the reference GPU? (P0-6)
7. Does the endpoint see each time that OpenCode compacts the session, and does the ledger stay correct after it? (P0-7)
8. Does the route by p of the turn verifier give more good outputs, and which share of the good outputs leaves by the early exit? (Part 3c, section 3c.10; then V1)
9. Does the self-check make the engine evaluate the prompt of the next request again? (P0-6)
