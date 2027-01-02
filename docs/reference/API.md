# ATLAS API Reference

API endpoints for each ATLAS service. All services communicate over HTTP/JSON. Streaming endpoints use Server-Sent Events (SSE).

> **Ports listed are defaults.** An install has three services, and all three ports are configurable through environment variables (see [CONFIGURATION.md](../guides/CONFIGURATION.md)). The HTTP contracts below are deployment-mode-agnostic — only the host:port differs. Quick reference:
>
> | Service | Docker Compose (host=container) | Bare metal | K3s NodePort (`atlas.conf.example`) |
> |---|---|---|---|
> | atlas-endpoint | `8090` | `ATLAS_PROXY_PORT` (default 8090) | `ATLAS_PROXY_NODEPORT` (default 30080) |
> | v3-service | `8070` | `ATLAS_V3_PORT` (default 8070) | `ATLAS_V3_NODEPORT` (default 30070) |
> | llama-server | `8080` | `ATLAS_LLAMA_PORT` (default 8080) | `ATLAS_LLAMA_NODEPORT` (default 32735) |
>
> The K3s manifests are rendered from `deploy/k3s/*.yaml.tmpl` into `$K8S_DIR/manifests/` by `scripts/install/install.sh` at install time. See [SETUP.md Method 3](../guides/SETUP.md) for the full K3s deployment.

---

## atlas-endpoint (Port 8090)

The endpoint of release 4.0. It serves the OpenAI Chat Completions interface between a coding client and llama-server.
The client owns the tools and the workspace.
[services/proxy/README.md](../../services/proxy/README.md) gives the settings of the endpoint and how it changes a request.

| Endpoint | Method | Key | Purpose |
|----------|--------|-----|---------|
| `/v1/chat/completions` | POST | Yes | A chat completion with tool calls, streamed or not |
| `/v1/models` | GET | Yes | The model of llama-server, with the slot size |
| `/events` | GET | Yes | The live stage events |
| `/health` | GET | No | 200 while the process runs, with the state of the session store |
| `/ready` | GET | No | 200 when llama-server answers its health check, otherwise 503 |
| `/version` | GET | No | The format version of the events and the saved turns |

Send the key that `atlas serve` prints as `Authorization: Bearer <key>`. A route that needs the key gets 401 without it.
An error reply uses the OpenAI error object, for example `{"error": {"message": "The engine is unavailable.", "type": "server_error"}}`.
The `type` is `authentication_error`, `invalid_request_error` or `server_error`.

Release 3.x served more routes on this port: `/v1/agent`, `/cancel`, `/v1/permission`, `/v1/calibration/status` and `/workspace`.
[#1146](https://github.com/inferstep/ATLAS/issues/1146) removed them.

---

### POST /v1/chat/completions

The OpenAI Chat Completions request. The client sends its messages and its tools. The endpoint sends the request to llama-server.
It checks the form of the reply before the reply goes to the client. The client runs each tool call and sends the result in its next request.

```bash
curl -H "Authorization: Bearer <key>" -H "Content-Type: application/json" \
  -d '{"model": "local-model", "messages": [{"role": "user", "content": "Say hello."}], "stream": true}' \
  http://localhost:8090/v1/chat/completions
```

**Response:** the OpenAI shape: `chat.completion.chunk` SSE deltas when `stream: true`, otherwise one `chat.completion` object.
A request that the endpoint cannot read gets 400. When llama-server is unavailable, the request gets 502.

---

### GET /events

Subscribe to the **global typed-envelope broker**. `/events` is a long-lived pub/sub feed of structured envelopes: the stages of each chat request and the records of its checks. Multiple clients can subscribe simultaneously; slow consumers drop events rather than blocking producers.

**Example:**
```bash
curl -N -H "Authorization: Bearer <key>" http://localhost:8090/events
```

Use `/events` when you want a global observability feed (a TUI pipeline pane, a metrics scraper, a debug log viewer).

One file defines the event envelope and the saved turn. See the [debug format](../../services/proxy/internal/events/debug_format.schema.json).
The Python package includes the same file as `atlas/debug_format.schema.json`.

#### Transport

**Server-Sent Events (SSE)** — `text/event-stream`, server-push only. A client stops a chat request when it closes the connection of that request.

Each event arrives as one SSE frame:

```
data: {"event_id":"evt_aabb1122",...}

```

(Two newlines terminate the frame.) The Python test helper `iter_sse_lines` (`tests/atlas/event_harness.py`) handles the framing.

##### SSE control frames (server → client only)

The protocol uses three SSE comment / control patterns. None are envelope events; consumers must skip them via the lines parser:

| Frame | When | Why |
|---|---|---|
| `: connected\n\n` | First body byte after a successful `/events` connection (atlas-endpoint only) | Forces the response headers + first body chunk to leave the server immediately. Without it, Go buffers the response until the first envelope or 15s heartbeat fires, and clients with short connect timeouts see "no response received". |
| `: heartbeat\n\n` | Every 15s during quiet stretches (atlas-endpoint only) | Keeps proxies / load balancers from idling out the connection. |
| `event: result\ndata: {...}\n\n` | Right before stream end on v3-service's `/v3/plan` | Carries the final `result` dict (the plan). Envelope subscribers on `/events` never see it. |

The Python `iter_sse_lines` helper already filters comment lines (any line starting with `:`) automatically. Named-event lines (`event: result`) come through prefixed (`result: <data>`) so the caller can distinguish them.

#### Single-session broadcast model (current limitation)

atlas-endpoint's `/events` route broadcasts every envelope from every concurrent session to every connected subscriber — there is no `session_id` field in the envelope and no `?session_id=X` filter on the endpoint. With one ATLAS running at a time, a subscriber sees only its own session. v3-service's SSE endpoints are per-request streaming, so no interleaving occurs there.

#### Saved turns

The 4.0 endpoint reports `format_version` on `GET /version`. Check this value before reading the live stream.
Each saved turn carries the version on its own line in a JSON Lines file.

The turn identifies its session, task, turn and level. Its summary gives the outcome.
The level of a turn is the level of its first request. A request that falls from Level 1 to Level 0 saves level 0 and one level_down event.
Requests, stages and verifier scores use the same timing fields as the turn.
A saved event uses the live envelope with a measured activity in its payload.
An ordinary record contains only the fields that the format permits.
With explicit debug capture, the turn can name a separate request file in the session directory.

The endpoint writes saved turns only when its session store is on.
Each session has the folder `<data folder>/sessions/<session key>/`. The default data folder is `~/.local/share/atlas`.
The folder permits only its owner (mode 0700), and each file has mode 0600.
The endpoint appends each finished turn as one line to the file `record`. Requests without tools get no record.

A turn starts with a request when no turn is open.
A reply with tool calls keeps the turn open, and the next request of the same task joins the turn.
A reply without tool calls ends the turn with the outcome `not_verified`.
An engine error ends the turn with `failed`.
When a reply fails a form check and no repair passes, the client gets the first reply of the engine, as with the checks off.
The saved request then has the outcome `unrepaired`, and the turn continues as after each delivered reply.
A lost client, or a new user message while a turn is open, ends the turn with `stopped`.
A request can end before it holds its session, for example when another request of the session runs.
The endpoint then saves that request as a turn of its own: `failed` after an engine error, `stopped` after a lost client.
This turn does not end the open turn of the session.
The file `open-turn` holds the requests of the open turn until the endpoint writes the turn.
A turn that stays open after a tool-call reply stays in `open-turn` until the session is deleted.

On the checked path, a candidate gets its gate records when its checks end without an internal error.
It gets one gate record for each check that gave a result: pass, repair or reject.
The last candidate of a request without an accepted repair gets reject. A reject does not stop the delivery of the first reply.
An internal error of a check moves the request to Level 0, and the turn saves one level_down event.
That candidate gets no gate record.
When the error comes on the first candidate, the endpoint delivers that candidate.
When the error comes on a repaired candidate, the engine answers the client request again without checks.
The endpoint delivers this new candidate, which gets no gate record.

A saved request event (`record_type` `request`) can carry two optional measures. They hold numbers only, and `format_version` stays 1.

- `first_token_ms` is a count of milliseconds. It starts at `started_at` of the request span.
  It ends when the endpoint passes the first chunk with model text to the client stream: non-empty `content`, `reasoning_content` or `tool_calls`.
  A role-only chunk, an empty content string, a keepalive comment and a progress label do not count.
  On the checked path, the first delta of the selected reply counts, so the live reasoning of the candidates does not count.
  The field is absent when the reply is not streamed or has no such chunk.
- `reused_prompt_tokens` is a count of prompt tokens that the engine read from its cache.
  Its source is the engine's `timings.cache_n`, summed over the engine generations of the request, candidates and repairs included.
  The field is absent when a generation gives no `timings.cache_n`.

The reply to the client does not change: its usage object gets no new field.

The debug capture is off by default. The Go field `SaveEngineRequests` of the endpoint turns it on.
When it is on, the endpoint appends each request body that it sends to the engine to the file `requests`.
The turn then names this file in `debug.request_file`.
The `requests` file holds the full messages. The `record` file never holds them.
Use [`atlas record`](CLI.md#read-the-saved-turns) to read the saved turns.

#### Event types

The endpoint sends two event types: `stage_end` and `metric`. Release 3.x also sent `stage_start`, `tool_call`, `tool_result`, `error` and `done`.

##### `stage_end`

A logical stage finished. The endpoint sends records of the debug format, version 1. The payload has `record_type` `stage` or `request`, an `outcome` and a `span`, and no `success`. The outcomes `acquired` (the request got its session) and `complete` mean that the stage succeeded. Each other outcome, for example `client_gone`, `engine_unavailable`, `engine_rejected` or `engine_error`, means that it did not. The request outcome `unrepaired` means that the client got the first reply after a failed form check and no accepted repair. A reader treats an unknown outcome, a missing outcome or an unknown `record_type` as not successful, and ignores a `success` key in a record.

Three stages of the endpoint report a fallback. By the rule above, a reader reads each of their outcomes as not successful. The stage `mask` has the outcome `overflow_masked`, `overflow_cut` or `overflow_unfitted` when a request does not fit the window. It has the outcome `count_failed` when masking cannot count the tokens. When the engine is unavailable during the count, masking sends no `mask` stage and no `level_down`. The engine then gets the request without masking, and the request ends as it does with masking off. A normal masking run sends no `mask` stage. The stage `level` has the outcome `level_down` when an internal error moves the request from Level 1 to Level 0. The stage `session_store` has the outcome `store_off` when the session store cannot save the request. A session store that is turned off sends no `session_store` stage.

```json
{
  "type": "stage_end",
  "stage": "engine",
  "duration_ms": 812,
  "payload": {
    "record_type": "stage",
    "outcome": "complete",
    "span": {"id": "chatcmpl-abc/engine", "parent_id": "chatcmpl-abc",
             "started_at": 1714617823.412, "ended_at": 1714617824.224}
  }
}
```

##### `metric`

A measured value. The endpoint sends records of the debug format, version 1, as `metric` events. Such a payload has `record_type` (`candidate`, `verifier_score`, `gate`, `repair` or `checked_fact`) and the fields of that record, and no `name` or `value`. A reader checks `record_type` first.

#### Producer endpoints

| Service | Endpoint | Notes |
|---|---|---|
| atlas-endpoint | `GET /events` | Broadcasts all envelope events from any active session to every connected subscriber. Heartbeat every 15s to defeat proxy idle timeouts. |
| v3-service | `POST /v3/plan` | Emits legacy `{stage, detail}` frames plus a terminal `event: result` control frame — no envelopes (see below). |

#### v3-service streams and typed events

v3-service's endpoints emit the legacy `{stage, detail}` shape (with an optional `data` key when structured data rides along). The endpoint does not call this service, so `GET /events` sends no envelope for them.

Consumers reading a mixed stream must filter the non-envelope frames — the Python test helper `iter_events()` (`tests/atlas/event_harness.py`) does this automatically: `{stage, detail}` frames (with or without `data`) raise `LegacyEventError` and are skipped, and `result:`/`done:` control frames are skipped as stream control rather than parsed as envelopes.

#### Python implementation: `atlas/events.py`

`atlas/events.py` provides the Python event reader and producer.
The reader raises `LegacyEventError` for a v3-service stage/detail frame.
It raises `SchemaError` for a malformed envelope.

```python
from atlas.events import parse_envelope

ev = parse_envelope(blob)      # one frame → Event
print(ev.type, ev.stage, ev.payload)
```

The streaming consumer helpers (`iter_sse_lines`, `iter_events`) live in the test harness, `tests/atlas/event_harness.py` — they are tooling for the suite, not part of the shipped package.

#### Contract test

From `services/proxy`, run `go test ./internal/events ./internal/endpoint -run TestDebugFormat`.
This checks the broker frame, a live engine stage, a saved turn and the version route.
Run `python -m pytest tests/atlas/test_events.py` from the repository root to check the Python reader.

---

### GET /v1/models

The model that llama-server serves, in the OpenAI list shape. `meta.n_ctx` is the token count of one engine slot.

```bash
curl -H "Authorization: Bearer <key>" http://localhost:8090/v1/models
```

```json
{"object": "list", "data": [{"id": "local-model", "object": "model", "owned_by": "atlas", "meta": {"n_ctx": 32768}}]}
```

When llama-server does not answer, the request gets 502.

### GET /health

```bash
curl http://localhost:8090/health
```

```json
{"status": "ok", "session_store": "ok"}
```

Always returns 200 while the process runs. When the session store cannot save, `status` is `degraded` and `session_store` is `store_off`.
When `ATLAS_SESSION_STORE=false` turns the store off, `status` is `ok` and `session_store` is `disabled`.
In both cases, the endpoint serves requests without saved turns.

### GET /ready

```bash
curl -i http://localhost:8090/ready
```

Returns 200 with no body when llama-server answers its own health check with 200. Otherwise it returns 503.

### GET /version

```bash
curl http://localhost:8090/version
```

```json
{"format_version": 1}
```

`format_version` is the version of the debug format: the events on `GET /events` and the saved turns.

---

## V3 Service (Port 8070)

Makes a step-by-step plan and checks code with a parser. The endpoint does not call it ([ADR 0031](../adr/0031-the-evidence-chain-leaves-release-4-0.md)). The HTTP surface is stable for direct use. Release 4.0 has no `/v3/generate` and no `/internal/parse_check` ([ADR 0032](../adr/0032-the-repair-stages-leave-release-4-0.md)): a request to them gets status 404, as for each unknown route.

A request body can have at most 64 MiB. A larger body gets status 413. A body that is not a JSON object gets status 400.

### POST /v3/plan

Generates a step-by-step plan for a coding task using diverse LLM sampling and heuristic scoring. The endpoint does not call it. Release 3.x used it to seed each turn with explicit step guidance; see [ARCHITECTURE.md § Plan Mode of release 3.x](https://github.com/inferstep/ATLAS/blob/8c373d81416d8ac8f4f968f21427f9ee92496eb4/docs/reference/ARCHITECTURE.md#plan-mode-per-turn-pre-flight) for the consumer side.

**Request:**
```json
{
  "user_message": "fix the broken index.html template",
  "working_dir": "/workspace",
  "project_context": {
    "app.py": "from flask import Flask...",
    "templates/index.html": "<!DOCTYPE html>..."
  },
  "n_candidates": 3
}
```

| Field | Required | Notes |
|---|---|---|
| `user_message` | yes | The original user request the planner must address. |
| `working_dir` | optional | Used in the planner prompt for path-context. Defaults to `""` (empty). |
| `project_context` | optional | Map of `relative_path → file_content`. Files are truncated to ~200 chars in the planner prompt. |
| `n_candidates` | optional | How many candidate plans to sample, at most 3. Defaults to 3. Each is sampled at a different temperature (0.3 / 0.5 / 0.7) for diversity. |

**Response:** SSE stream of `{stage, detail, data}` events ending with `event: result\ndata: <plan-json>` and `data: [DONE]`.

Plan-pipeline stages: `plan_start`, `plan_candidate`, `plan_candidate_unparseable`, `plan_candidate_error`, `plan_candidate_scored`, `plan_verify_stripped`, `plan_selected`, `plan_failed`. Per-candidate token streaming flows under `token` / `llm_start` / `llm_end`.

The final `event: result` payload has the shape:

```json
{
  "steps": [
    {"id": "s1", "action": "read_file", "target": "templates/index.html", "why": "inspect"},
    {"id": "s2", "action": "edit_file", "target": "templates/index.html", "why": "fix structural HTML"},
    {"id": "s3", "action": "run_command", "target": "curl http://localhost:5000/", "why": "verify"}
  ],
  "verify_step": "s3",
  "rationale": "investigate, change, verify.",
  "candidates_tested": 3,
  "winning_score": 1.0,
  "winning_index": 0,
  "reasons": ["step count 3 in range", "verify_step=s3", ...]
}
```

If all candidates fail to parse, the endpoint returns a single-step fallback (`{steps:[{action:"investigate the request and act"}], verify_step:null, winning_index:-1}`) rather than 5xx — callers can detect the fallback by `winning_index<0` or `reasons` containing "all candidates failed".

### POST /internal/structural_edit

Friendly-selector named-node replacement. Stateless transform: caller provides the file's source text, server parses with tree-sitter, finds the named node, returns the new full file content. The service reads and writes no file. No caller in release 4.0 uses this route.

**Request:**
```json
{
  "path": "app.py",
  "source": "<full current file content>",
  "selector": "function:dashboard",
  "content": "@app.route('/dashboard')\ndef dashboard():\n    return render_template('dashboard.html')"
}
```

**Selectors:**
- Python: `function:NAME`, `class:NAME` — decorator-aware (replaces the `decorated_definition` wrapper when present so `@app.route(...)` lines get included in the swap)
- Go: `function:NAME` (a func or a method), `type:NAME`
- JavaScript, TypeScript: `function:NAME` (declaration, arrow, expression or method), `class:NAME`
- HTML: `<tag>` — tag-name match at any depth (e.g. `<body>`, `<head>`, `<h1>`, `<script>`, `<style>`)

**Response (success):**
```json
{
  "success": true,
  "language": "python",
  "selector": "function:dashboard",
  "new_content": "<full new file>",
  "byte_range": [662, 881],
  "old_size": 960,
  "new_size": 852
}
```

**Response (failure):**
```json
{"success": false, "error": "selector 'function:item' matched 2 nodes in app.py. structural_edit requires exactly one match — use a more specific selector."}
```

Hard rule: selector must match exactly one node. Ambiguous selectors fail with a clear error so the caller can be more specific instead of silently rewriting the wrong function.

The route also refuses, for example, these edits, with status 200 and `success: false`:
- The `content` is empty.
- The file type has no grammar. The grammars are for `.py`, `.html`, `.htm`, `.go`, `.ts`, `.mts`, `.cts`, `.tsx`, `.js`, `.mjs`, `.cjs` and `.jsx`.
- The `content` has at least 30 more lines than the node and at least five times as many. In addition, the file has a large string constant, or most of these lines are already in a different part of the file.
- The new Python file does not compile, defines a top-level name twice, or differs only in comments or format.

A request without `path`, `source` or `selector` gets status 400. Some error texts name edit tools of release 3.x. Release 4.0 does not have these tools.

### POST /internal/symbol_index

Find the definitions of the named symbols in the Python files of the request. Server tree-sitter-walks each file for `function_definition` and `class_definition` nodes, returns snippets for the symbols that the files define. No caller in release 4.0 uses this route.

**Request:**
```json
{
  "file_map": {"app.py": "<file source>", "utils.py": "..."},
  "symbols": ["dashboard", "UserModel", "validate"],
  "max_snippets": 3,
  "max_lines_per_snippet": 200
}
```

**Response:**
```json
{
  "matched": [
    {"name": "dashboard", "kind": "function", "file": "app.py", "snippet": "@app.route('/dashboard')\ndef dashboard():\n    return ...", "n_lines": 5, "truncated": false}
  ],
  "skipped": [
    {"name": "UserModel", "reason": "not defined in scanned project files"},
    {"name": "validate", "reason": "ambiguous (3 definitions)"}
  ]
}
```

Decorator-aware (matches `structural_edit`'s behavior): a function with `@app.route(...)` returns the byte range of the wrapping `decorated_definition`, so the snippet includes the decorator line. Skips nested functions and methods inside classes — top-level definitions only in v1.

`max_snippets` is 3 and `max_lines_per_snippet` is 200 when the request does not give them. A symbol after the last permitted snippet is in `skipped` with the reason `snippet cap reached`.

A `graph` array is added when a matched symbol has neighbors in the call graph. Each entry has `symbol`, `defined_in`, `callers`, `callees` and `impact`. The last three lists have at most 10 names each.

Stateless: each call rebuilds the index from the file_map. No caching.

### POST /internal/cyclomatic_complexity

McCabe cyclomatic complexity from tree-sitter syntax-tree traversal. No caller in release 4.0 uses this route.

**Request:**
```json
{"path": "app.py", "source": "<full file content>"}
```

**Response (success):**
```json
{"ok": true, "language": "python", "cyclomatic_complexity": 12}
```

**Response (unsupported / parse failed):**
```json
{"ok": false, "error": "cyclomatic_complexity v1 supports .py only (got index.html)"}
```

v1 supports Python only. Decision points counted: `if`/`elif`, `for`, `while`, `except`, `and`/`or` (short-circuit), ternary `x if cond else y`, `case` (match), and `if` filter clauses inside comprehensions.

### POST /internal/outline

Top-level function/class listing for a file. No caller in release 4.0 uses this route. It uses the same decorator-aware tree-sitter walk as `structural_edit`, so any symbol the outline names is selectable by `structural_edit` with the same name. Bodies are not returned. `.py` only: for each other file type, `symbols` is empty and `supported` is `false`.

**Request:**
```json
{"path": "app.py", "source": "<full file content>"}
```

**Response:**
```json
{
  "symbols": [
    {"name": "dashboard", "kind": "function", "start_line": 12, "end_line": 24}
  ],
  "supported": true
}
```

A symbol also carries its intra-file call-graph neighborhood: the string arrays `calls` and `called_by`, with at most 10 names each. An empty array is left out.

An `embedded_regions` array is added when the file holds code in another language — `<script>` / `<style>` blocks in HTML, and the same inside Python string literals (the `render_template_string` shape). The host grammar cannot see into a string literal, so without this array the outline of a Flask app whose whole UI is one template reports `function:index` and nothing else. No `structural_edit` selector can reach the symbols in these regions. Each entry carries `where`, `kind`, `start_line`, `end_line`, and for JavaScript the `symbols` declared inside it.

```json
{"embedded_regions": [
  {"where": "the <script> block inside the Python string HTML_TEMPLATE",
   "kind": "javascript", "start_line": 77, "end_line": 202,
   "symbols": ["draw", "spawnFood", "collision", "gameOver"]}
]}
```

### POST /internal/structural_check

Resolve every direct-identifier call in a Python source against its local defs, imports, bound names, builtins, and (optionally) supplied project symbols — without executing it. It finds a call that gives a `NameError`: a call to a name the file never binds parses fine but fails when it runs. Calls of methods are not checked. No caller in release 4.0 uses this route.

**Request:**
```json
{
  "path": "app.py",
  "source": "<composed post-edit file text>",
  "project_context": {"other.py": "..."}
}
```

`project_context` is optional additive leniency: top-level defs from those files are credited so a cross-file symbol is not flagged. Leave the old text of the checked file out of it: the symbols of that file come from `source`.

**Response:**
```json
{"ok": true, "unresolved": ["render_template"], "n_unresolved": 1, "wildcard_imports": false}
```

`ok: false` means the check could not run (tree-sitter unavailable, non-UTF-8 source). It does not mean that the source is wrong. Malformed Python does not produce `ok: false` — tree-sitter parses tolerantly. `unresolved` is the complete list (no cap), so that a caller can compare the lists of two versions of a file. `wildcard_imports: true` reports that the source contains `from x import *`; unresolved reporting is suppressed in that case (the wildcard may supply any name), so it always accompanies an empty `unresolved`.

### POST /internal/embedded_script_check

Syntax-check the JavaScript (and brace-balance the CSS) *embedded* in a file — what the sandbox's `/syntax-check` is blind to, because it sees the host language only. Two carriers are handled: `<script>`/`<style>` blocks in `.html`/`.htm`/`.jinja`/`.jinja2` files, and HTML held in a **Python string literal** (the `render_template_string` shape). No caller in release 4.0 uses this route.

Given the optional `previous` (the pre-edit file) it also reports a **stopped render loop**: a function a repeating timer used to drive that the edit left scheduled exactly once, never re-arming. That finding carries `"defect": "stopped_loop"` and needs both versions, because one version alone cannot tell a dead loop from a deliberate delayed one-shot. A finding for a missing closing token also carries `opened_line` / `opened_text`, the block that was left unclosed: tree-sitter reports the absence at the point the parser gave up, which is generally a line the edit never touched. A `let`/`const` declaring the same name twice in one scope is reported from the edited file alone as `"defect": "redeclaration"` — the spec makes that an unconditional early error, so the browser refuses the whole script. Same blind spot as the syntax check, one level up — the JavaScript parses, the server starts and the page returns 200, and the page freezes after one frame.

**Request:**
```json
{"path": "app.py", "source": "<full file content>", "previous": "<pre-edit content, optional>"}
```

**Response:**
```json
{
  "ok": true,
  "findings": [
    {
      "line": 121,
      "column": 86,
      "kind": "javascript",
      "defect": "",
      "where": "the <script> block inside the Python string HTML_TEMPLATE",
      "message": "unexpected `)`",
      "hint": "Nothing opened a `(` for it to close — delete the stray `)`, or add the `(` it was meant to close.",
      "text": "else if(key === 'ArrowDown' && direction !== 'UP') nextDirection = 'DOWN');"
    }
  ]
}
```

`line`/`column` are positions in the **file**, not in the extracted block. `kind` is `javascript` or `css`. `defect` is empty for a syntax error. At most 3 findings are returned, sorted by line.

`ok: false` means the check could not run (tree-sitter-javascript missing from the build, non-UTF-8 source). It does not mean that the source is wrong. An unsupported extension is `ok: true` with no findings. A source over 400,000 bytes is not checked: the answer is `ok: true` with no findings, and the field `skipped` gives the reason.

The check is conservative by construction: every ambiguous block reports nothing rather than guessing. No finding is produced when the `<script>`/`<style>` tag counts don't balance (a `</script>` inside a JS string truncates the raw text), for `<script src=...>` with no body, for a non-JS `type` (`text/template`, `application/json`, `importmap`, …), for a block still carrying template tags after `{{ }}` placeholder masking (`{% %}`, `<% %>`, multi-line placeholders), when masking those placeholders makes the block parse (the error was the template syntax), or when the Python string literal is an f-string, part of a concatenation, or contains a backslash escape (what Python renders then differs from the source bytes being parsed). Placeholder masking is length- and newline-preserving and runs only *after* the raw parse already failed, so it can only ever remove findings.

### POST /internal/orphaned_symbols

List the top-level functions that a change added to a Python file and that no other line of the file names. No caller in release 4.0 uses this route.

**Request:**
```json
{"path": "todo.py", "previous": "<file content before the change>", "source": "<file content now>"}
```

An empty or missing `previous` makes each function of `source` a new function.

**Response:**
```json
{"orphans": [{"name": "done_task", "line": 38}]}
```

`line` is the line in `source` where the function starts.

Limits:
- Python files only. For a path that does not end in `.py`, `orphans` is empty.
- Names that start with `_` (private) or `test_` are left out. Classes, methods and nested functions are left out too.
- The name on any line other than the first line of the function counts as a use, also in a comment, in a string or in a longer name. Thus a function with a decorator is never in the list.
- `orphans` is also empty when the check cannot run because tree-sitter is not installed.

### GET /health

```bash
curl http://localhost:8070/health
# {"status": "ok", "service": "v3-pipeline"}
```

---

## Sandbox (Port 30820 → container 8020)

Isolated code execution with compilation, testing, and linting support. The container is read-only with `/workspace` bind-mounted (rw) from `ATLAS_PROJECT_DIR` — the same path the proxy sees, so paths the agent learned via `read_file`/`list_directory` work verbatim in `/shell` calls.

### POST /jobs/start

Spawn a background process and return a `job_id` immediately. Used by the proxy's `run_background` tool for long-running things like `python app.py` or `npm run dev`. The process runs in a new session group so `/jobs/{id}/stop` can kill the whole tree.

**Request:**
```json
{
  "command": "python app.py",
  "cwd": "/workspace",
  "env": {"FLASK_ENV": "development"}
}
```

**Response:**
```json
{"job_id": "a1b2c3d4e5f6", "pid": 4711, "started_at": 1714617823.4}
```

**Errors:** 400 on empty command; 429 when the sandbox already holds `BG_MAX_JOBS` (32) jobs, exited jobs not yet cleared included.

### GET /jobs

Every job the sandbox is holding, whoever started it. The registry is process-wide and has no session concept, so a server left running by an earlier session keeps its port while `/jobs/{job_id}` needs an id the new session never saw. The proxy's port-conflict hint falls back to this list and names the offending job so the model can `stop_background` it.

**Response:**
```json
{"jobs": [{"job_id": "a1b2c3d4e5f6", "command": "python app.py", "started_at": 1714617823.4, "running": true}]}
```

Ordered oldest first. Exited jobs stay listed with `"running": false` until the reaper clears them, so a just-finished job is distinguishable from one still holding a port.

### GET /jobs/{job_id}/output

Snapshot of recent stdout/stderr plus run state. Used by the proxy's `tail_background` tool. Each stream is a ring buffer capped at `BG_MAX_LINES`; pass `?lines=N` (default 50) for the tail length.

**Response:**
```json
{
  "job_id": "a1b2c3d4e5f6",
  "running": true,
  "exit_code": null,
  "stdout": ["Listening on :5000\n", "..."],
  "stderr": [],
  "elapsed_sec": 12.4,
  "command": "python app.py"
}
```

`exit_code` is null while running, integer once exited. **404** when `job_id` is unknown.

### POST /jobs/{job_id}/stop

SIGTERM the process group, wait briefly, SIGKILL if still alive. Used by the proxy's `stop_background` tool. Returns the final stdout/stderr buffer. **404** when `job_id` is unknown.

### POST /shell

Run a shell command against the bind-mounted workspace. The proxy's `run_command` tool routes here so the agent's verification commands (`pytest`, `python app.py`, `npm test`, `curl -sf`, etc.) execute against the user's actual files with the full language matrix the proxy lacks.

**Request:**
```json
{
  "command": "cd flask_app && pip install -q -r requirements.txt && python app.py",
  "cwd": "/workspace",
  "timeout": 30,
  "env": {"FLASK_ENV": "development"}
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `command` | string | (required) | Shell command run via `bash -c`. |
| `cwd` | string | `/workspace` | Absolute path inside the container. **Must be under `/workspace`** — `/etc`, `/`, etc. are rejected with HTTP 400. The path must already exist (no auto-mkdir). |
| `timeout` | int | 30 | Max execution time in seconds. Capped at `MAX_EXECUTION_TIME` (60s in-code default; the Compose stack sets it to 300 via `ATLAS_SANDBOX_MAX_EXECUTION_TIME`, matching the proxy's `run_command` cap). |
| `env` | object | null | Extra env vars merged on top of the container's environment. |
| `files` | object | null | Optional map of `relative-path → content`. When present, `/shell` copies a bounded snapshot of the workspace into `/tmp`, overlays these files, runs the command there, then deletes the snapshot. Used by V3 build verification to test a candidate without writing it into the real bind-mounted project. |
| `observe_paths` | array | null | Optional list of workspace-relative paths to hash before and after the command. When present, the response carries an `observation`. Opt-in: existing callers pay nothing. An empty list still reports the workspace digest. |

**Response:**
```json
{
  "success": true,
  "stdout": "Hello World\n",
  "stderr": "",
  "exit_code": 0,
  "elapsed_ms": 78,
  "outcome": "completed",
  "timed_out": false,
  "limits_enforced": true,
  "resource_limits": "enforced"
}
```

`success` is `exit_code == 0` with `outcome` `completed`. `timed_out` states the timeout structurally so a
caller does not have to recognise it from prose. `limits_enforced` and `resource_limits` report whether process supervision and memory/process limits are enforced.

**Observation** (present only when `observe_paths` was sent):

```json
{
  "observation": {
    "target_before": {"solve.py": "e3b0c442…"},
    "target_after":  {"solve.py": "e3b0c442…"},
    "workspace_before": "9f86d081…",
    "workspace_after":  "9f86d081…",
    "workspace_files": 42,
    "digest_truncated": false
  }
}
```

The snapshot is deleted before the response returns, so nothing outside the
executor can look at it afterwards — this is the only way a caller can learn
whether a command changed what it was testing. It reports **facts and no
conclusions**: an absent path is `""` rather than omitted, and
`digest_truncated` is `true` when the tree exceeded
`ATLAS_SHELL_OBSERVE_MAX_FILES` (5000) rather than a partial digest being
passed off as a complete one. Whether any observed change was *permitted* is
the caller's question; the executor has no way to know.

Stdout is truncated to its last 4000 chars and stderr to its last 2000 server-side; the proxy's `run_command` bridge applies its own caps (stdout 8000 / stderr 4000) on top. State is **not** persistent between calls — each call is its own subprocess. To preserve state (e.g. an installed pip package) chain commands with `&&` in a single call, or rely on a project venv that survives across calls because it lives on the bind-mounted workspace.

The proxy's destructive-verb gate (`validateShellCommand`) blocks catastrophic commands — fork bombs, `rm -rf /`-class whole-project wipes, `find … -delete` / `-exec rm` from a search root, `dd`/`mkfs`/`wipefs` against block devices — and unwraps `bash -c "…"` / `eval "…"` wrappers, up to 16 layers, and refuses a wrapper it cannot check so the inner command is checked too, *before* the call ever reaches `/shell`. Ordinary `mv`, `cp`, and targeted `rm` of specific files are allowed. This endpoint is the executor, not the gate.

#### How a command ends

A command stopped at a ceiling exits non-zero exactly like a failing test. Read as an exit code alone, a verification that never completed becomes a behavioural failure of the code under test.

So the executor reports **how** the command ended, in `outcome`, from a closed set: `completed`, `timed_out`, `memory_exhausted`, `process_limit_exceeded`, `output_limit_exceeded`, `cancelled`, `spawn_failed`, and the fail-closed `internal_unclassified`. Only `completed` means the command reached its own end, and only then does its exit code mean anything.

A stopped command cannot mint a candidate authorization, consume a grant, settle mutation debt or claim completion. In candidate staging it becomes `resource_exhausted`, which reports as `evidence_resource_exhausted` — the obligation is unmet for want of an observation, not because an observation went against the candidate.

The model is told what happened in words it can act on ("the command was stopped because it used too much memory to finish. It did NOT fail"), with no host limits, pids, cgroup paths or deployment detail in the message.

**Cancelling by going away.** A caller that stops waiting for an answer cancels the command. The `/shell` handler watches the request's own connection through Starlette's `is_disconnected`, and tells the bounded runner to stop through the same cancellation callback every other stop uses — a reset connection, a closed one, an explicitly aborted request and a graceful shutdown all arrive the same way. The runner kills the process tree the same way a timeout does, including descendants that left the process group.

`cancelled` is a different outcome from `timed_out` and from `memory_exhausted`, `process_limit_exceeded` and `output_limit_exceeded`, so a stopped command is never mistaken for a finished one. A cancelled command produces no verification evidence and mints no candidate grant. Cancelling twice is the same as cancelling once, a neighbouring command is unaffected, and the watcher is per-request, so a reused file descriptor cannot cancel a later one.

The executor's middlewares are pure ASGI rather than `BaseHTTPMiddleware`, which interposes on the receive channel, so `http.disconnect` would never reach the endpoint and `Request.is_disconnected()` would return False forever.

Under compose the sandbox sets no `stop_grace_period`, so a shutdown is bounded by Docker's default stop timeout, not by `MAX_EXECUTION_TIME`. Nothing survives it.

### POST /execute

Execute code in an isolated environment.

**Request:**
```json
{
  "code": "from utils import greet\nprint(greet('world'))",
  "language": "python",
  "test_code": null,
  "requirements": null,
  "timeout": 30,
  "files": {"utils.py": "def greet(name): return f'hi {name}'"}
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `code` | string | (required) | Code to execute |
| `language` | string | `"python"` | Target language (see supported list below) |
| `test_code` | string | null | Optional test code (e.g. pytest assertions) |
| `requirements` | string[] | null | Python packages to pip install before execution |
| `timeout` | int | 30 | Max execution time in seconds (capped at `MAX_EXECUTION_TIME`) |
| `files` | object | null | Map of `relative-path → file-content` written into the workspace before execution. Use to ship multi-file project context (e.g. modules the candidate imports). Path traversal (`..`, absolute paths, symlink components) is rejected. |
| `stdin` | string | null | Optional standard input piped to the run step. When null the process inherits the server's stdin. |

**Response:**
```json
{
  "success": true,
  "compile_success": true,
  "tests_run": 1,
  "tests_passed": 1,
  "lint_score": 8.5,
  "stdout": "hello from sandbox\n",
  "stderr": "",
  "error_type": null,
  "error_message": null,
  "execution_time_ms": 45,
  "timed_out": false,
  "outcome": "completed",
  "limits_enforced": true,
  "resource_limits": "enforced"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `success` | bool | Overall pass/fail |
| `compile_success` | bool | Whether compilation (for interpreted languages, the syntax check) succeeded |
| `tests_run` | int | Number of tests executed |
| `tests_passed` | int | Number of tests that passed |
| `lint_score` | float? | Pylint score 0–10 (Python only, null for other languages) |
| `stdout` | string | Stdout output (truncated to last 4000 chars) |
| `stderr` | string | Stderr output (truncated to last 2000 chars). It is what the program itself wrote: a program that is stopped at a limit writes nothing about it |
| `error_type` | string? | Error classification (e.g. `SyntaxError`, `CompileError`, `ImportError`). For a run that was stopped at a limit it is `Timeout`, `MemoryLimit`, `ProcessLimit` or `OutputLimit`, taken from `outcome` |
| `error_message` | string? | First 500 chars of error details. For a run that was stopped at a limit its first line names the limit, as in `Execution timed out after 5s` |
| `execution_time_ms` | int | Execution time in milliseconds |
| `timed_out` | bool | Whether the run was stopped at its time limit |
| `outcome` | string | How the run ended. `completed`: it reached its own end, and `success` says whether it passed. Any other value means that it was stopped: `timed_out`, `memory_exhausted`, `process_limit_exceeded`, `output_limit_exceeded`, `cancelled`, `spawn_failed`, `internal_unclassified` |
| `limits_enforced` | bool | Whether process supervision and resource limits are active |
| `resource_limits` | string? | `"enforced"` when supervision is active, `"resource limits not enforced"` otherwise |

### POST /syntax-check

Check syntax without executing code.

**Request:**
```json
{
  "code": "def foo(:\n    pass",
  "language": "python",
  "filename": "main.py"
}
```

**Response:**
```json
{
  "valid": false,
  "errors": ["SyntaxError: invalid syntax (line 1)"],
  "language": "python",
  "check_time_ms": 12,
  "status": "checked",
  "outcome": "completed"
}
```

`files` is optional: sibling files, as an object from relative path to content. They are written next to the code before the check, so `#include "util.h"` or `mod util;` finds its file. An unsafe path gives HTTP 400 and a file over the size limit gives HTTP 413; then no checker runs.

The verdict is about syntax only, for the one file in `code`. A Rust file is checked as a library, so it needs no `main` function. `status` is `checked` when the checker ran to its own conclusion, and `not_run` when the resource contract stopped it or it never started; then `valid` is `false`, `outcome` says how it ended (`timed_out`, `memory_exhausted`, `spawn_failed`, ...), and `errors` holds one `syntax verification unavailable` line rather than a syntax error.

### GET /languages

List supported languages with installed runtime versions.

```bash
curl http://localhost:30820/languages
```

```json
{
  "languages": {
    "python": "Python 3.13.18",
    "javascript": "v24.22.2",
    "typescript": "Version 7.0.2",
    "go": "go version go1.27.4 linux/amd64",
    "java": "javac 21.0.13",
    "kotlin": "",
    "ruby": "ruby 3.3.13 (2026-10-23 revision af48f08f21) [x86_64-linux-gnu]",
    "php": "PHP 8.4.27 (cli) (built: Oct 21 2026 07:53:46) (NTS)",
    "rust": "rustc 1.99.1 (58cf8f9c3 2026-10-13)",
    "c": "gcc (Debian 14.2.0-19) 14.2.0",
    "cpp": "g++ (Debian 14.2.0-19) 14.2.0",
    "bash": "GNU bash, version 5.2.37(1)-release (x86_64-pc-linux-gnu)"
  }
}
```

Each value is the first line the tool's version command prints on stdout within 5 seconds. Kotlin's is empty: `kotlinc -version` printed no such line.

**Supported languages:** `python` (aliases: `py`, `python3`), `javascript` (`js`, `node`), `typescript` (`ts`), `go` (`golang`), `java`, `kotlin` (`kt`, `kts`), `rust` (`rs`), `c`, `cpp` (`c++`), `ruby` (`rb`), `php`, `bash` (`sh`, `shell`)

### GET /health

```bash
curl http://localhost:30820/health
# {"status": "healthy", "limits_enforced": true, "resource_limits": "enforced"}
```

On a host where the sandbox cannot govern child processes, `limits_enforced` is `false`, `resource_limits` is `"resource limits not enforced"`, and `resource_limits_reason` says why.

---

## llama-server (Port 8080)

Standard llama.cpp server API. See [llama.cpp documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

### POST /v1/chat/completions

OpenAI-compatible chat completions with `response_format` support for grammar-constrained JSON output.

**Example:**
```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Authorization: Bearer $(cat secrets/service-token)" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "local-model",
    "messages": [{"role":"user","content":"Say hello"}],
    "max_tokens": 50,
    "response_format": {"type": "json_object"}
  }'
```

### POST /completion

Raw completion endpoint (no chat template). Used internally by the benchmark runner.

### POST /embedding (not served)

The engine serves no embeddings: no start script passes `--embeddings`, which the route needs ([#1754](https://github.com/inferstep/ATLAS/pull/1754)).
No service of ATLAS calls the route.

### GET /health

```bash
curl http://localhost:8080/health
# {"status":"ok"}
```

> llama-server exposes many more endpoints. See the [llama.cpp server docs](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) for the full API reference.

---

## Building a client

A client of the endpoint is an OpenAI Chat Completions client:

1. Read the address and the key that `atlas serve` prints.
2. Send `Authorization: Bearer <key>` on each request to `/v1/chat/completions`, `/v1/models` and `/events`.
3. Send `POST /v1/chat/completions` with the messages and the tools of the client.
4. Run each tool call in the workspace of the client, and send the result in the next request.
5. *(Optional)* Read `GET /events` for a live view of the stages.

[USE_WITH_A_CLIENT.md](../guides/USE_WITH_A_CLIENT.md) tells how to connect a coding client.
