# The architecture of release 4.0

This page describes release 4.0 as planned; [ARCHITECTURE.md](../reference/ARCHITECTURE.md) describes release 3.x, the code of today.
Read this page first when you want to understand the change. The full 4.0 plan stays local with the
maintainers and is not in the repository (see #1085).

In release 4.0, ATLAS is an endpoint: a server with the OpenAI Chat Completions interface, between a coding
client and a local model. The client keeps its tools, its workspace and its permissions. ATLAS decides what the model sees,
checks what the model sends, and records the session. How much it does depends on the level of the request.
One turn of the user can have several requests: the client runs each tool call and sends the result in the
next request.

## The parts, and who owns what

```mermaid
flowchart TB
    client["Coding client<br/>Owns: the tools, the workspace, the permissions, undo,<br/>the user interface, the stored conversation<br/>Runs each tool call and sends the result in a new request"]

    subgraph atlas["ATLAS endpoint. Owns: what the model sees, what leaves the model, the compute of a turn, the record"]
        direction LR
        l2["Level 2: profiled<br/>needs a client profile"]
        l1["Level 1: generic<br/>needs no knowledge of the client"]
        l0["Level 0: pass-through"]
        l2 -->|"the profile does not match"| l1
        l1 -->|"internal error"| l0
    end

    store[("Session store<br/>append-only files for each session")]
    v3["V3 service<br/>repairs a file and checks each repair"]
    engine["Engine: stock llama.cpp<br/>Owns: token generation, the chat template,<br/>the prompt cache"]

    client -->|"request"| atlas
    atlas -->|"reply"| client
    atlas -->|"writes and reads"| store
    atlas -->|"chat completion"| engine
    atlas -->|"one run for one turn, in one or more requests"| v3
    v3 -->|"repairs"| engine
```

- A request holds the full transcript and the tools of the client. A reply is text or a call of a tool of
  the client.
- Level 0 sends the request to the engine without a change. Level 1 masks old tool results. Level 2 builds a
  request packet for each request.
- The endpoint does not read the workspace, does not write to it, and runs no command of the user.
- A higher level adds to the lower level. When the client profile does not match, or a level has an internal
  error, the endpoint goes down one level and records the event.
- A request can still fail. Examples: the API key is missing or wrong, or the engine is down.
- A check that did not run is reported as "not run". It is never reported as a pass.

## Level 0 streaming

The chat handler checks the engine before it sends stream headers.
A streaming agent that finds its session busy checks the engine once with `GET /health`.
If the engine returns 200, the handler flushes the headers. Its idle updates name the session wait until the agent acquires the session.
If the engine returns 404 or 405, the handler waits for the session and checks the chat response before sending headers.
Other readiness failures return a 502 error. An uncontended request checks the chat response directly.
It forwards each complete engine frame as it arrives. After 15 seconds without data, it sends the stage and elapsed silence in `reasoning_content`.
An engine failure after headers ends the stream with one error event. Clients differ in how they show it. [Client observations](../../tests/conformance/stream-failures/README.md)

When a client disconnects, the handler closes the engine response and waits for the reader to stop.
A request with tools holds its session until cleanup finishes. Other sessions and requests without tools can proceed.
The response header `X-Request-ID` identifies the request in the stage log. Each entry gives the stage, duration in milliseconds, and outcome.

## Stored conversations

The endpoint session package uses `~/.local/share/atlas/sessions/` by default.
Each conversation has a directory named with a hash. Only the owner can access the directories and files.
The `messages` file holds prompts, code and tool results. The `events` file holds turn boundaries, repairs, times and token counts.

The store removes conversations after 14 idle days. It checks for expired conversations at startup and during use.
The settings `ATLAS_SESSION_STORE` and `ATLAS_SESSION_RETENTION_DAYS` of the endpoint turn the store off and change the 14 days.
[Saved conversations](../guides/OPERATIONS.md#saved-conversations) gives the commands, also the command that deletes the conversations.

A caller of the Go package can also set `session.Options.DataDir` to use another data directory. The endpoint command has no setting for it.
The store checks each conversation directory before it removes it. A conversation directory that other accounts can access stays in place. The store still removes the other expired conversations.
A cleanup that cannot check or remove a conversation directory writes one warning to the log. The warning contains no path, key or conversation text.
The status `store_off` means that storage is disabled, the `sessions` directory cannot be used, or the latest write failed. The status contains no conversation text. A later turn that saves without error clears the status.
After a failed write, the caller can continue with the incoming transcript. The failed turn keeps the status `store_off`.
The endpoint then sends one `stage_end` event with the outcome `store_off` on `/events`.
In the Go package, a disabled store keeps the status `store_off`, but the endpoint sends no event and no warning for it.
`GET /health` of the endpoint needs no key and gives the status as `session_store`: `ok`, `disabled` or `store_off`.
`disabled` means that the user turned the store off. `store_off` means that the store cannot save.
It answers with HTTP 200 in each case, because the endpoint continues without the store. `atlas doctor` reads this value.

## The decision records

Each architecture decision record (ADR) states one decision of the plan. Each record has a request for
comment on GitHub. See [Proposals](../../.github/GOVERNANCE.md#proposals-rfc--adr--epic)
for the timing of the decision. Post comments only on open requests. Read closed
requests for the discussion and the acceptance decision.
The record files are in [docs/adr/](../adr/README.md), with their status.

The first gate of the plan (Gate G0) gave NO DIFFERENCE: see the [Gate G0 report](../reports/p0-5-first-round.md).
The 12 records are accepted. ADR 0018 was accepted after its first experiment had a written result:
see the [experiment One report](../reports/4.0/verifier-step-screen.md).
The project owner accepted ADR 0026 on 2026-12-12.
The project owner accepted ADR 0027 on 2026-12-20.
ADR 0028 was accepted on 2026-12-21, after the project owner ended its comment period early.
ADR 0029 was accepted on 2026-12-22, without a comment period, by an order of the project owner.

| Record | Title | Decision | Request for comment |
|---|---|---|---|
| [ADR 0013](../adr/0013-atlas-is-an-endpoint.md) | ATLAS is an endpoint between a client and the model | The client owns the tools and the workspace. ATLAS owns the request to the model and the reply, at three levels. | [#1104](https://github.com/inferstep/ATLAS/issues/1104) |
| [ADR 0014](../adr/0014-the-lens-is-removed.md) | The Geometric Lens is removed | The lens leaves with no return path. A check that did not run is visible as "not run". The record supersedes ADR 0011. | [#1221](https://github.com/inferstep/ATLAS/issues/1221) |
| [ADR 0015](../adr/0015-the-agent-loop-is-deleted.md) | The 3.x agent loop is deleted | The loop, its tools, its permissions and its routes leave in one series. A 3.1.x release is the way back. | [#1222](https://github.com/inferstep/ATLAS/issues/1222) |
| [ADR 0016](../adr/0016-the-engine-is-stock-llama-cpp.md) | The engine is stock llama.cpp | The default image has no patch and one pin. A research build stays apart. | [#1223](https://github.com/inferstep/ATLAS/issues/1223) |
| [ADR 0017](../adr/0017-one-turn-is-one-v3-run.md) | One turn is one run of the V3 pipeline | No turn of release 4.0 runs V3 (narrowed by ADR 0026, 0030, [0031](../adr/0031-the-evidence-chain-leaves-release-4-0.md) and [0032](../adr/0032-the-repair-stages-leave-release-4-0.md)). | [#1224](https://github.com/inferstep/ATLAS/issues/1224) |
| [ADR 0018](../adr/0018-the-turn-verifier.md) | The turn verifier gives a number from 0 to 1 | Checked facts first, then a self-check of the model. The number drives the route, the selection and the end of the turn. | [#1225](https://github.com/inferstep/ATLAS/issues/1225) |
| [ADR 0019](../adr/0019-the-transcript-is-the-session-state.md) | The transcript of the client is the source of the session state | ATLAS derives the state from each request. The session store holds only what the transcript cannot give. | [#1226](https://github.com/inferstep/ATLAS/issues/1226) |
| [ADR 0020](../adr/0020-atlas-selects-the-context.md) | ATLAS selects what the model sees in one turn | Level 0 changes nothing. Level 1 masks old tool results. Level 2 builds one request packet for each request, with recall on a miss. | [#1227](https://github.com/inferstep/ATLAS/issues/1227) |
| [ADR 0021](../adr/0021-a-client-is-a-data-file.md) | A client is a data file | A new client needs a client profile and a recorded test, not new code in the endpoint. | [#1228](https://github.com/inferstep/ATLAS/issues/1228) |
| [ADR 0022](../adr/0022-the-public-interface.md) | The public interface: the routes, the API key and the commands | A fixed list of routes, one versioned event format, and the commands. Each route needs an API key, except the three routes for the state of the server. | [#1229](https://github.com/inferstep/ATLAS/issues/1229) |
| [ADR 0023](../adr/0023-interfaces-are-optional-clients.md) | The interfaces are optional clients of the endpoint | The core builds without the folder `clients/` and does not start an interface. | [#1230](https://github.com/inferstep/ATLAS/issues/1230) |
| [ADR 0024](../adr/0024-a-mechanism-needs-a-measured-gain.md) | A mechanism enters only with a measured gain | Each mechanism has a switch and is measured alone. The turn verifier and the candidate step are measured together. After a negative result, the cause is searched first. The code is deleted when a repair brings no gain, or when no repair can change the cause. For the turn verifier and for a stage of V3, the project owner decides (narrowed prospectively by ADR 0027). | [#1231](https://github.com/inferstep/ATLAS/issues/1231) |
| [ADR 0025](../adr/0025-the-proxy-checks-tool-arguments-with-jsonschema.md) | The proxy checks tool arguments with santhosh-tekuri/jsonschema | The form gate checks each tool call against the client's schema with this library, Draft 2020-12, with external loading off. | [#1397](https://github.com/inferstep/ATLAS/issues/1397) |
| [ADR 0026](../adr/0026-atlas-runs-no-code-of-the-model.md) | ATLAS runs no code of the model | Release 4.0 keeps no scratch sandbox and removes the self-tests and the sandbox test. A parse check that runs no code takes their place, and the client runs the code and the tests. | [#1488](https://github.com/inferstep/ATLAS/issues/1488) |
| [ADR 0027](../adr/0027-prospective-mechanism-elimination-rules.md) | Prospective mechanism elimination and integrated testing rules | For tests registered after merge, `No difference` keeps a mechanism off and eligible for integrated testing. Removal requires measured Harm or 95 % task-level bootstrap upper bounds below +3.0 percentage points on delivery rate and +5.0 % on delivered runs per GPU hour. A proxy number stops a mechanism only by a rule that can also admit it. | [#1758](https://github.com/inferstep/ATLAS/issues/1758) |
| [ADR 0028](../adr/0028-runtime-token-scores.md) | The runtime asks for no token scores | ATLAS adds no request for token scores and uses no score for a decision. Tests hold this and replace row 13 of the failure table. The first runtime change that asks for scores brings back the row, its event and its test. | [#1794](https://github.com/inferstep/ATLAS/issues/1794) |
| [ADR 0029](../adr/0029-the-harness-of-an-extension.md) | Both editor extensions use one harness program, in Go | Each extension starts the same program and exchanges JSON lines with it. The program has the loop and the file tools, holds the permission rule, and uses only the public interface of ADR 0022. | [#1839](https://github.com/inferstep/ATLAS/issues/1839) |
