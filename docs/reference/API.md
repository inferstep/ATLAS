# ATLAS API Reference

API endpoints for each ATLAS service. All services communicate over HTTP/JSON. Streaming endpoints use Server-Sent Events (SSE).

> **Ports listed are defaults.** Most are configurable through environment variables (see [CONFIGURATION.md](../guides/CONFIGURATION.md)); the lens port is set by uvicorn's `--port`. The HTTP contracts below are deployment-mode-agnostic — only the host:port differs. Quick reference:
>
> | Service | Docker Compose (host=container) | Bare metal | K3s NodePort (`atlas.conf.example`) |
> |---|---|---|---|
> | atlas-endpoint | `8090` | `ATLAS_PROXY_PORT` (default 8090) | not deployed yet |
> | v3-service | `8070` | `ATLAS_V3_PORT` (default 8070) | `ATLAS_V3_NODEPORT` (default 30070) |
> | geometric-lens | `8099` | uvicorn `--port` (default 8099) | `ATLAS_LENS_NODEPORT` (default 31144) |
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
| `event: result\ndata: {...}\n\n` | Right before stream end on v3-service's `/v3/generate` and `/v3/plan` | Carries the final `result` dict (pipeline result or plan). The endpoint reads it; envelope subscribers on `/events` never see it. |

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
When the first reply fails the loop check and no repair passes, the client also gets the first reply, and the saved request has the outcome `unrepaired`.
A complete first reply, for example a repeated call, goes to the client as it is.
A stream that the loop check cut goes to the client up to the cut, with the finish reason `length`. Its usage has the frame count as `completion_tokens` and the prompt count 0, because the engine sends the usage only at the end of a stream.
A lost client, or a new user message while a turn is open, ends the turn with `stopped`.
A request can end before it holds its session, for example when another request of the session runs.
The endpoint then saves that request as a turn of its own: `failed` after an engine error, `stopped` after a lost client.
This turn does not end the open turn of the session.
The file `open-turn` holds the requests of the open turn until the endpoint writes the turn.
A turn that stays open after a tool-call reply stays in `open-turn` until the session is deleted.

On the checked path, a candidate gets its gate records when its checks end without an internal error.
It gets one gate record for each check that gave a result: pass, repair or reject.
The loop check runs first. A loop failure stops the checks, so that candidate gets no form gate record.
With `LoopChecks` on, each candidate gets the loop gate record.
The last candidate of a request without an accepted repair gets reject. A reject does not stop the delivery of the first reply.
An internal error of a check moves the request to Level 0, and the turn saves one level_down event.
That candidate gets no gate record, also when the loop check passed before the error.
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
  The field is absent when a generation gives no `timings.cache_n`. The calls of the V3 service are not in the sum.

The reply to the client does not change: its usage object gets no new field.

The debug capture is off by default. The Go field `SaveEngineRequests` of the endpoint turns it on.
When it is on, the endpoint appends each request body that it sends to the engine to the file `requests`.
The turn then names this file in `debug.request_file`.
The `requests` file holds the full messages. The `record` file never holds them.
Use [`atlas record`](CLI.md#read-the-saved-turns) to read the saved turns.

#### Event types

The endpoint sends two event types: `stage_end` and `metric`. Release 3.x also sent `stage_start`, `tool_call`, `tool_result`, `error` and `done`.

##### `stage_end`

A logical stage finished. The endpoint sends records of the debug format, version 1. The payload has `record_type` `stage` or `request`, an `outcome` and a `span`, and no `success`. The outcomes `acquired` (the request got its session) and `complete` mean that the stage succeeded. Each other outcome, for example `client_gone`, `engine_unavailable`, `engine_rejected` or `engine_error`, means that it did not. The request outcome `unrepaired` means that the client got the first reply after a failed form check or loop check and no accepted repair. A reader treats an unknown outcome, a missing outcome or an unknown `record_type` as not successful, and ignores a `success` key in a record.

Three stages of the endpoint report a fallback. By the rule above, a reader reads each of their outcomes as not successful. The stage `mask` has the outcome `overflow_masked`, `overflow_cut` or `overflow_unfitted` when a request does not fit the window. It has the outcome `count_failed` when masking cannot count the tokens. When the engine is unavailable during the count, masking sends no `mask` stage and no `level_down`. The engine then gets the request without masking, and the request ends as it does with masking off. A normal masking run sends no `mask` stage. The stage `level` has the outcome `level_down` when an internal error moves the request from Level 1 to Level 0. It also has this outcome when a failure of the candidate service moves the request from Level 2 to Level 1; the stage `candidates` then has the outcome `service_failed`. The stage `session_store` has the outcome `store_off` when the session store cannot save the request. A session store that is turned off sends no `session_store` stage.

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
| v3-service | `POST /v3/generate`, `POST /v3/plan` | Emit legacy `{stage, detail}` frames plus a terminal `event: result` control frame — no envelopes (see below). |

#### v3-service streams and typed events

v3-service's endpoints emit the legacy `{stage, detail}` shape (with an optional `data` key when structured data rides along). The endpoint reads these frames itself and sends no envelope for them to `GET /events`.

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
The endpoint then serves requests without saved turns.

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

## V3 Pipeline Service (Port 8070)

Runs the full V3 code generation pipeline: probe, PlanSearch, DivSampling, Budget Forcing, Lens scoring, sandbox testing, and Phase 3 repair. Normally invoked indirectly through the proxy's `edit_file`/`write_file` tools, but the HTTP surface is stable for direct use.

### POST /v3/generate

Run the V3 pipeline for a file generation task. Streams progress events as SSE.

**Request:**
```json
{
  "file_path": "app/page.tsx",
  "baseline_code": "export default function Page() { ... }",
  "project_context": {"package.json": "{...}", "tsconfig.json": "{...}"},
  "framework": "nextjs",
  "build_command": "npx next build",
  "constraints": ["Must use Tailwind CSS", "Must be a client component"],
  "tier": 2,
  "working_dir": "/path/to/project",
  "budget_ms": 150000
}
```

All fields are optional, but a request without `file_path` and `baseline_code` gets HTTP 400. `tier` defaults to 2. `budget_ms` is the wall-clock cap the caller applies to this call; when it is a positive number the pipeline plans every phase against it, and otherwise it reads `ATLAS_V3_TIMEOUT`. The proxy always sends the cap it applies. Neither one applies to a request with `first_reply` or `turn`: see `limits`.

`stages` is an optional object that turns pipeline stages on (`true`) or off (`false`), for example `{"plansearch": false}`. The stage names are `probe`, `budget_forcing`, `self_tests`, `early_exit`, `allocation`, `plansearch`, `divsampling`, `sandbox_selection`, `pr_cot` and `refinement`. A stage that the object does not name stays on. With `sandbox_selection` off, the generated candidates are not checked, so the pipeline does not repair or deliver them. Repair uses only the probe or the submitted file, and only when its check failed. An unknown name or a value that is not `true` or `false` gets HTTP 400. When the request has `stages`, the stream also has one `stage_ran` or `stage_skipped` event for each stage. A `stage_skipped` event gives the reason in `data.reason`, for example `switched off` or `no open slots`. The `pipeline_summary.jsonl` line of each run has the same records under `stages`, also when the request has no `stages`.

`first_reply` is an optional object that gives the model's own first reply to V3, for example `{"code": "print(1)\n", "gates_passed": true, "score": -1.5, "deliver_threshold": -1.5}`. `code` is the file text after the model's call, and `gates_passed` is the result of the caller's response gates. `score` is the turn verifier score of the reply, and `deliver_threshold` is the score that a reply needs. Both are plain numbers in the same unit, and they can be negative. A request with `score` must also have `deliver_threshold`. A value that is not of this shape gets HTTP 400, also an unknown key, a boolean, `NaN` or `Infinity` as a number. When `gates_passed` is true, `score` is at or above `deliver_threshold` and the `early_exit` stage is on, the run stops before any model call. A Python reply must also parse for the run to stop. A Python reply has a `file_path` that ends in `.py`, `.pyw` or `.pyi`, or it has no `file_path`. The response then has `code` byte for byte, `passed` true, `phase_solved` `first_reply` and `candidates_tested` 1. V3 parses a Python reply and checks nothing else, so `evidence` is null and `evidence_unavailable_reason` says why. Any other reply, including a Python reply that does not parse, is the first candidate in place of V3's own probe, and the run continues as usual. The pipeline does not deliver a candidate that does not parse. V3 makes more candidates for this reply only when one of these is true: its `score` is below `deliver_threshold`, `gates_passed` is false, or the reply fails a check of V3. These checks are the parse check, the role check, the check of interactive Python, and the two name checks. The role check refuses a reply that drops a top-level name that `baseline_code` binds. An import counts only when its module is a `.py` file in `project_context`. The name checks read Python only. The structural check refuses a direct call to a name that has no definition in the file or in `project_context`. With `project_context`, the call-graph check also refuses a direct call to a name that the file does not define or import. Such a hard reply gets k 3: the `phase2_allocated` event has k 3 and the reason `the first reply is hard`. Each other reply gets no generation call. The `phase2_allocated` event then has k 1 and the reason `the first reply is not hard`, and the reply comes back as the selection, with `phase_solved` `phase1`. The result is `no_replacement` instead when the reply is equal to `baseline_code` or the `sandbox_selection` stage is off. With the `allocation` stage off, this rule does not apply, and V3 makes the floor of 3 candidates. With `first_reply`, the `probe` stage record says `the first reply was supplied`, unless the request switched the stage off.

A request with `first_reply` never gets the old file back. `baseline_code` is the file before the requested change, so V3 does not check it as a candidate, and the repair stage runs when no candidate passes. When the run ends with no code, or with code that is byte for byte equal to `baseline_code`, the response has `phase_solved` `no_replacement`, `passed` false and an empty `code`. `evidence` is then null, and `evidence_unavailable_reason` names the `no_replacement` result. A change of white space only is a real change, so it is not this result.

`turn` is an optional object for a later request of the same client turn, after one or more failed check runs. For example: `{"start_stage": "refinement", "failures": [{"code": "print(totl)\n", "error": "NameError: name 'totl' is not defined"}]}`. `failures` lists the failed attempts of the turn, oldest first. Each failure has the `code` of the attempt and the exact `error` of its check run. V3 keeps no state between requests, so the caller sends all failures each time. The request gets HTTP 400 with a message that starts with `invalid turn: ` in these cases: `turn` is not an object; `turn` or a failure has an unknown key; `start_stage` is missing or is not `pr_cot`, `refinement` or `candidates`; `failures` is missing, empty or not a list; a failure is not an object; `code` or `error` is missing, empty or not a string; or the request also has `first_reply`.

A `turn` request runs no probe, no first-reply exit, no incumbent check, no probe evaluation and no allocation. The task classification runs as usual. `start_stage` selects the stages that run:

- `pr_cot`: PR-CoT repairs the `code` of the last failure with its `error`. No other stage makes candidates.
- `refinement`: the Refinement Loop gets one failing candidate for each failure, oldest first. No other stage makes candidates.
- `candidates`: PlanSearch and DivSampling make 3 new candidates. Their problem text also has the code and the error of each failure in turn order, and the line `Use a different approach than the failed attempts`. Selection, and repair when no candidate passes, run as in a first request.

The record of each stage that the start stage does not run says `not the stage of the turn`, unless the request switched the stage off. A `turn` request never gets the old file back, as with `first_reply`: `baseline_code` is never a candidate, and a run that ends with no code or with the bytes of `baseline_code` gets `no_replacement`.

V3 runs no code for a request with `first_reply` or `turn`, and it sends no request to the sandbox. Its check of a candidate is a parse check in the V3 process:

- A Python file (`.py`, `.pyw`, `.pyi`), or a request with no `file_path`: V3 parses the candidate with the built-in `compile`, which runs nothing. A candidate that does not parse is not delivered, and the repair stages get the error text. The entry in `verification_evidence` is `{"verifier": "parse_check", "status": "passed", "executed": false, "stderr": ""}`, or `"status": "failed"` with the error text in `stderr`. The contract record in `evidence` has the strength `syntax`. For a `.py` file, its adapter is `python_compile`. When the check accepts the candidate, `supported` is true and the execution status is `ok`. For a `.py` file whose text contains `import pygame`, `from pygame`, `import tkinter`, `from tkinter`, `import curses`, `from curses`, `import PySide`, `import PyQt`, `Flask(`, `FastAPI(` or `QApplication`, its adapter is `interactive_python_unsupported`. The match ignores case. It allows any whitespace, also a line break, between `import` or `from` and the name, and before a `(`. Each listed text must begin a word, so `MyFlask(` does not match. The match also finds text in comments and strings. For a `.pyw` file, a `.pyi` file and a request with no `file_path`, its adapter is `unsupported`, although the parse check still runs. With these two adapters, `supported` is false, and the execution status is `skipped` when the check accepts the candidate. When the check rejects the candidate, `supported` is false and the execution status is `error` in every case. The check rejects a candidate when the role check, the parse or the check of interactive Python fails. The role check runs only for a `.py`, `.pyw` or `.pyi` file when the request has `baseline_code`. It fails when the candidate drops a top-level name that `baseline_code` binds. An import counts only when its module is a `.py` file in `project_context`. The candidate must then import the name from the same module. The check of interactive Python runs only after the parse passes, and only when the problem text calls the task interactive.
- A file in another language: V3 has no check, so it can deliver the candidate with no check. The entry in `verification_evidence` has `"status": "not_checked"`. The contract record in `evidence` has the adapter `unsupported`, `supported` false and the execution status `skipped`.

V3 makes no self-tests for such a request: the `self_tests` stage sends no model call, and its record says `no code runs for a request with first_reply or turn`. V3 does not compare imports, does not run the agreement check and does not run `build_command`. When the request has a `build_command`, `verification_evidence` has an entry with the verifier `build_command` and the status `not_run`. The role check, the structural check and the check of interactive Python still apply, because they run no code. With `sandbox_selection` off, V3 makes no parse check of the generated candidates. The Refinement Loop uses the parse check as its check of each iteration. A request with no `first_reply` and no `turn` uses the sandbox as before.

V3 does not call the Geometric Lens for a request with `first_reply` or `turn` ([ADR 0014](../adr/0014-the-lens-is-removed.md)). No candidate has a lens score: the `probe_scored` event has `scored: false` and the verdict `unscored`, the `selected` event has `lens_scored: false`, `energy: null` and `lens_failure: null`, and the lens rejects no candidate. The candidates that pass are ranked by their index, lowest first, so the same pool always gives the same selection. Such a request never returns `lens_unavailable`. A request with no `first_reply` and no `turn` keeps lens scoring as before, and returns `lens_unavailable` when the lens cannot score.

A request with `first_reply` or `turn` is a counted request. Three counts bound it in place of a clock, so a slow engine gets the same model calls as a fast engine. `budget_ms` and `ATLAS_V3_TIMEOUT` do not apply to it. The run still stops when the caller closes the connection. `limits` is an optional object that sets the counts, for example `{"model_calls": 40, "candidates": 6, "repairs": 2}`. The example gives the start values. A key that the object does not have keeps its start value.

- `model_calls`, 0 or more: the model calls that V3 can send. One HTTP request to the chat route of the engine is one model call. Each retry also counts. An embeddings request does not count. Thus a counted request sends at most `model_calls` model calls, 40 by default. The caller's own call for the first reply is not in this number.
- `candidates`, 1 or more: the candidates of all rounds. With `first_reply`, the supplied reply is candidate 1.
- `repairs`, 0 or more: the repairs of all rounds. One PR-CoT perspective or one iteration of the Refinement Loop is one repair, and it counts when it starts. PR-CoT takes the repairs first, and the Refinement Loop gets the repairs that are left.

The request gets HTTP 400 with a message that starts with `invalid limits: ` in these cases: `limits` is not an object; `limits` has an unknown key; a value is not a whole number, is a boolean or is below its minimum; or the request has neither `first_reply` nor `turn`.

One round has at most 3 candidates. When round 1 of a `first_reply` request and its repairs give no passing candidate, round 2 makes up to 3 more. The problem text of round 2 has the code and the error of each failed candidate, and the line `Use a different approach than the failed attempts`. Round 2 makes no new self-tests and does not test the candidates of round 1 again. It does not run when `sandbox_selection` is off. A `turn` request has one round.

When no model call is left, the run ends with the best result that it has, and not with an error. The record of a stage that did not start can then give one of two more reasons: `no model call left` or `no repair left`.

**Response (SSE stream):**
```
data: {"stage": "probe", "detail": "Generating probe candidate..."}
data: {"stage": "probe_scored", "detail": "C(x)=0.72 norm=0.68 G(x)=0.81 (likely_correct)", "data": {"gx_score": 0.81, "gx_available": true, "verdict": "likely_correct"}}
data: {"stage": "phase2_allocated", "detail": "k=3 tier=standard", "data": {"k": 3, "tier": "standard", "base_tier": "standard", "gx_escalation": 0, "capped_from": "", "reason": "gated"}}
data: {"stage": "plansearch", "detail": "Generating 2 plans...", "data": {"plans": 2}}
data: {"stage": "sandbox_test", "detail": "Testing 3 candidates...", "data": {"candidates": 3}}
data: {"stage": "sandbox_pass", "detail": "Candidate 1 passed", "data": {"index": 1, "elapsed_ms": 420, "energy": 0.34}}
data: {"stage": "sandbox_done", "detail": "1/3 passed", "data": {"passed": 1, "total": 3}}
data: {"stage": "llm_start", "detail": "call #4", "data": {"call": 4, "max_tokens": 4096, "temperature": 0.7}}
data: {"stage": "token", "detail": "def "}
data: {"stage": "token", "detail": "merge_sort("}
data: {"stage": "llm_end", "detail": "245 tok · 1820ms", "data": {"call": 4, "tokens": 245, "elapsed_ms": 1820}}

event: result
data: {"code": "...", "passed": true, "phase_solved": "phase1", "candidates_tested": 3, "winning_score": 0.85, "total_tokens": 12500, "total_time_ms": 4200.0, "verification_evidence": []}

data: [DONE]
```

`phase_solved` says how `code` was chosen: `probe`, `phase1`, `pr_cot`, `refinement` or `budget` after a check it passed; `consensus` by agreement alone; `incumbent` when the caller's own `baseline_code` held (`code` is then those exact bytes); `first_reply` when the caller's `first_reply` left on the first-reply exit (V3 only parses a Python reply first); `no_replacement` when a request with `first_reply` or `turn` found no candidate other than the old file (`code` is then empty); `baseline` when nothing was chosen and the caller's bytes are sent back; `lens_unavailable` when the lens could not score (`code` is empty and `lens_unavailable` gives the reason); `none` otherwise.

Each progress event has the shape `{"stage": "<name>", "detail": "<human-readable>", "data": {...}}`. The `data` object carries structured fields specific to that stage (counts, indices, timings, strategy labels).

The endpoint reads this stream in `services/proxy/internal/v3client/client.go`. On a streamed chat request, it shows the reasoning of V3 and one `ATLAS:` line for each new stage ([services/proxy/README.md](../../services/proxy/README.md)). Direct callers see the raw V3 stages.

<details>
<summary><b>All SSE stage values</b></summary>

The pipeline emits stages as it progresses. Not all stages appear in every run — the pipeline exits early when a candidate passes.

| Phase | Stages |
|-------|--------|
| **Setup / classification** | `task_type` (interactive/batch classification of the request) |
| **Probe (Phase 0)** | `probe`, `probe_light`, `probe_error`, `probe_retry`, `probe_failed`, `self_test_gen`, `self_test_done`, `self_test_error`, `self_test_skip` (interactive task — compile smoke-test instead), `self_test_verify`, `smoke_check`, `interactive_lint`, `probe_scored`, `probe_sandbox`, `probe_pass`, `incumbent` (the caller's `baseline_code` checked as a candidate), `incumbent_holds` (it passed and its record closes, so it is returned unchanged), `probe_evidence` (what the probe's own check showed), `self_test_untrusted` (results against model-generated tests; a diagnostic only) |
| **Generation (Phase 1)** | `phase1` (for a counted request, `data.round` is 1 or 2), `phase2` (allocation), `phase2_allocated`, `plansearch`, `plansearch_done`, `plansearch_error`, `divsampling`, `divsampling_done`, `divsampling_error`, `diagnostic_allocation` (k raised for a measurement), `divsampling_stop` (budget spent) |
| **Testing / selection (Phase 2)** | `sandbox_test`, `sandbox_pass`, `sandbox_fail`, `sandbox_done`, `role_check` (a candidate dropped a top-level name of the caller's file; it fails), `lens_per_step`, `lens_veto`, `structural_veto`, `call_graph_veto`, `retyping_dropped` (candidates that only re-typed the caller's file leave the pool), `selected`, `lens_unscored` (the lens did not score a candidate), `consensus` (candidates whose outputs agree) |
| **Repair (Phase 3)** | `phase3`, `pr_cot`, `pr_cot_pass`, `pr_cot_failed`, `pr_cot_error`, `refinement`, `refinement_pass`, `refinement_failed`, `refinement_error`, `refinement_verify_failed`, `refinement_skip` (remaining `ATLAS_V3_TIMEOUT` budget cannot afford one iteration — straight to fallback), `call_chain_context`, `fallback_unverified` (no candidate passed; the caller's baseline is kept), `fallback_all_vetoed` (every candidate was vetoed — no code returned), `budget_exhausted`, `budget_no_verified_candidate`, `repair_skip_baseline_ok` |
| **Verification** | `build_verify` (build command OK or FAIL), `build_verify_unavailable` (build-command verification skipped — runner unreachable or command not allowed by policy), `runtime_compare` (the candidate's import compared with the caller's Python file) |
| **LLM streaming** | `llm_start`, `token`, `reasoning_token`, `llm_end` (one bracketed group per internal LLM call — planner, candidate generation, repair, etc.). `reasoning_token` carries one reasoning delta of the model as `detail`. Only a request with `first_reply` or `turn` gets it. |

</details>

### POST /v3/plan

Generates a step-by-step plan for a coding task using diverse LLM sampling and heuristic scoring. Used by the proxy's agent loop to seed each turn with explicit step guidance — see [ARCHITECTURE.md § Plan Mode of release 3.x](https://github.com/inferstep/ATLAS/blob/8c373d81416d8ac8f4f968f21427f9ee92496eb4/docs/reference/ARCHITECTURE.md#plan-mode-per-turn-pre-flight) for the consumer side.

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

Friendly-selector named-node replacement. Stateless transform: caller provides the file's source bytes, server parses with tree-sitter, finds the named node, returns the new full file content. The proxy reads + writes; this endpoint never touches the filesystem.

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
{"success": false, "error": "selector 'function:foo' matched 0 nodes in app.py — that symbol does not exist in this file. This file defines: function:dashboard, class:UserModel. Use one of these exact selectors, or read the file to confirm."}
```

Hard rule: selector must match exactly one node. Ambiguous selectors fail with a clear error so the caller can be more specific instead of silently rewriting the wrong function.

### POST /internal/symbol_index

Resolve user-message symbol references against project source. The proxy extracts candidate symbols from the user message via regex (backticked identifiers, "the X function" patterns, dotted-path leaves), walks the working directory for `.py` files (capped at 50 files / 500 KB total), and POSTs to this endpoint. Server tree-sitter-walks each file for `function_definition` and `class_definition` nodes, returns snippets for the symbols defined in the project. Matched snippets are auto-injected into the agent's first turn so the model doesn't burn turns on `read_file`-spelunking.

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

Stateless: each call rebuilds the index from the file_map. No caching.

### POST /internal/cyclomatic_complexity

McCabe cyclomatic complexity from tree-sitter syntax-tree traversal. Used by the proxy's `ClassifyFileTier` to *escalate* (never downgrade) the regex-based tier verdict when real branching complexity warrants the V3 pipeline.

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

Top-level function/class listing for a file — the backend of the proxy's `outline_file` tool. Uses the same decorator-aware tree-sitter walk as `structural_edit`, so any symbol the outline names is selectable by `structural_edit` with the same name. Bodies are not returned. `.py` only (`supported: false` otherwise — the proxy falls back to a regex outline).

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

Each symbol also carries its intra-file call-graph neighborhood (`calls` / `called_by` string arrays).

An `embedded_regions` array is added when the file holds code in another language — `<script>` / `<style>` blocks in HTML, and the same inside Python string literals (the `render_template_string` shape). The host grammar cannot see into a string literal, so without it the outline of a Flask app whose whole UI is one template reports `function:index` and nothing else, and a model looking for the game loop reaches for `structural_edit selector="function:draw"` — a symbol no selector can reach. Each entry carries `where`, `kind`, `start_line`, `end_line`, and for JavaScript the `symbols` declared inside it.

```json
{"embedded_regions": [
  {"where": "the <script> block inside the Python string HTML_TEMPLATE",
   "kind": "javascript", "start_line": 77, "end_line": 202,
   "symbols": ["draw", "spawnFood", "collision", "gameOver"]}
]}
```

### POST /internal/structural_check

Resolve every direct-identifier call in a Python source against its local defs, imports, bound names, builtins, and (optionally) supplied project symbols — without executing it. Used by the proxy's structural gate (#147) on the `.py` write paths (`edit_file`, `structural_edit`, `insert_after`, `replace_lines`, and the `write_file` branches) to refuse content that introduces a `NameError`: a call to a name the file never binds parses fine but 500s at request time.

**Request:**
```json
{
  "path": "app.py",
  "source": "<composed post-edit file text>",
  "project_context": {"other.py": "..."}
}
```

`project_context` is optional additive leniency: top-level defs from those files are credited so a cross-file symbol is not flagged. The caller excludes the edited file's own pre-edit body (its current symbols come from `source`).

**Response:**
```json
{"ok": true, "unresolved": ["render_template"], "n_unresolved": 1, "wildcard_imports": false}
```

`ok: false` means the check could not run (tree-sitter unavailable, non-UTF-8 source) and the caller fails open. Malformed Python does not produce `ok: false` — tree-sitter parses tolerantly. `unresolved` is the complete list (no cap): the caller diffs original-vs-edited lists, and a truncated list would make that comparison unsound. `wildcard_imports: true` reports that the source contains `from x import *`; unresolved reporting is suppressed in that case (the wildcard may supply any name), so it always accompanies an empty `unresolved`.

### POST /internal/embedded_script_check

Syntax-check the JavaScript (and brace-balance the CSS) *embedded* in a file — what the sandbox's `/syntax-check` is blind to, because it sees the host language only. Two carriers are handled: `<script>`/`<style>` blocks in `.html`/`.htm`/`.jinja`/`.jinja2` files, and HTML held in a **Python string literal** (the `render_template_string` shape). Backs the proxy's embedded-script gate on `edit_file`, `insert_after`, `replace_lines`, `structural_edit` and the `write_file` branches.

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
      "where": "the <script> block inside the Python string HTML_TEMPLATE",
      "message": "unexpected `)`",
      "hint": "Nothing opened a `(` for it to close — delete the stray `)`, or add the `(` it was meant to close.",
      "text": "else if(key === 'ArrowDown' && direction !== 'UP') nextDirection = 'DOWN');"
    }
  ]
}
```

`line`/`column` are positions in the **file**, not in the extracted block, so the model can go straight to them. `kind` is `javascript` or `css`. At most 3 findings are returned, sorted by line; the caller reports the first.

`ok: false` means the check could not run (tree-sitter-javascript missing from the build, non-UTF-8 source) and the caller fails open. An unsupported extension is `ok: true` with no findings — nothing was wrong with it.

It backs a write-blocking gate, so it is conservative by construction: every ambiguous block reports nothing rather than guessing. No finding is produced when the `<script>`/`<style>` tag counts don't balance (a `</script>` inside a JS string truncates the raw text), for `<script src=...>` with no body, for a non-JS `type` (`text/template`, `application/json`, `importmap`, …), for a block still carrying template tags after `{{ }}` placeholder masking (`{% %}`, `<% %>`, multi-line placeholders), when masking those placeholders makes the block parse (the error was the template syntax), or when the Python string literal is an f-string, part of a concatenation, or contains a backslash escape (what Python renders then differs from the source bytes being parsed). Placeholder masking is length- and newline-preserving and runs only *after* the raw parse already failed, so it can only ever remove findings.

### GET /health

```bash
curl http://localhost:8070/health
# {"status": "ok", "service": "v3-pipeline"}
```

---

## Geometric Lens (Port 8099)

Energy-based code scoring using C(x) cost field and G(x) quality prediction. Every route is internal to the stack — its callers are the proxy, v3-service, the CLI's benchmark runner and `atlas doctor`.

> **Internal port:** The container binds uvicorn to **8099** (`services/geometric-lens/Dockerfile`, `EXPOSE 8099`). Docker Compose maps host 8099 → container 8099. Bare-metal launches with the same `--port 8099` default. K3s deployments expose `ATLAS_LENS_NODEPORT` (default 31144) externally.

### POST /internal/lens/gx-score

Score code using combined C(x) + G(x) energy. Single embedding extraction serves both models.

**Request:**
```json
{"text": "def merge_sort(arr):\n    if len(arr) <= 1:\n        return arr\n    ..."}
```

**Response:**
```json
{
  "scored": true,
  "cx_energy": 5.2,
  "cx_normalized": 0.32,
  "cx_calibrated": true,
  "gx_score": 0.85,
  "verdict": "likely_correct",
  "gx_available": true,
  "enabled": true,
  "latency_ms": 26.4
}
```

| Field | Type | Description |
|-------|------|-------------|
| `scored` | bool | Whether a score was computed. `false` means every score field is `null` and `failure` says why |
| `cx_energy` | float or null | Raw cost field energy (lower = more likely correct) |
| `cx_normalized` | float or null | 0–1 normalized energy |
| `cx_calibrated` | bool | Whether the model's C(x) normalization calibration (`cx_normalization.json`) is loaded |
| `gx_score` | float or null | 0–1 probability of correctness (G(x) model) |
| `verdict` | string | `"likely_correct"`, `"uncertain"`, or `"likely_incorrect"` when thresholds are calibrated; `"uncalibrated"` when the model's `gx_thresholds.json` is missing; `"unavailable"` when no lens model or no G(x) model is loaded; `"unscored"` when no score was computed (payload carries `failure` and `error`) |
| `gx_available` | bool | Whether the G(x) model was loaded |
| `enabled` | bool | `false` only when no lens model is loaded |
| `latency_ms` | float | Execution time in milliseconds |
| `failure` | object | Present only when `scored` is `false`: `kind` plus its detail (below) |

When no lens model is loaded, returns `enabled: false` with neutral defaults (`cx_energy: 0.0`, `gx_score: 0.5`), not a score.

When the Lens could not score the text, the response is not a score: `scored: false`, `verdict: "unscored"`, `null` in every score field, and a `failure` object. `kind` is one of:

| `failure.kind` | Meaning | Extra fields |
|---|---|---|
| `embed_capacity` | The input exceeds llama-server's physical batch (`ATLAS_UBATCH`), which processes one embedding request whole. The counts are the server's own. | `input_tokens`, `capacity_tokens`, `detail` |
| `model_server_error` | llama-server answered an HTTP error that was not the capacity refusal | `status`, `detail` |
| `model_server_unreachable` | No answer from llama-server (refused, reset, timed out) | `detail` (exception type) |
| `embedding_contract` | The answer violated the artifact's embedding convention | `detail` |
| `nonfinite_score` | A score came out NaN or infinite (a degenerate forward or calibration); reported as unscored, never serialized as a number | `field` (`cx_energy`, `cx_normalized`, `gx_score`), `detail` |
| `internal` | Anything else; the service log has the traceback | `detail` |

Nothing in such a response is truncated, split or substituted: the whole sequence is what the calibrated score is computed from ([ADR 0010](../adr/0010-lens-capacity-boundary-is-typed.md)). v3-service records the failure on the candidate, ranks it after every scored candidate, and delivers it only as the last verified candidate standing; the proxy applies no threshold to an unscored write.

**Example:**
```bash
curl http://localhost:8099/internal/lens/gx-score \
  -H "Authorization: Bearer $(cat secrets/service-token)" \
  -H "Content-Type: application/json" \
  -d '{"text": "print(\"hello world\")"}'
```

### GET /health

```bash
curl http://localhost:8099/health
# {"service": "geometric-lens", "status": "healthy", "subsystems": {"llama_server": {...}, "lens": {...}}}
```

Always returns 200 — the endpoint is informational. `status` is `"healthy"` or `"degraded"`; the `subsystems.lens` block carries `cost_field_loaded`, `cost_field_dim`, `embed_dim`, `gx_loaded`, `cx_calibrated`, `gx_calibrated`, and the self-test result the proxy's `/v1/calibration/status` verdict is derived from.

It also carries the embedding capacity contract: `embed_capacity_tokens` (the longest input one score can be computed from, llama-server's physical batch; `null` until known), `embed_capacity_source` (`"declared"` from `LLAMA_EMBED_CAPACITY_TOKENS`, `"observed"` once the server has refused an input, which is authoritative), `embed_capacity_rejections` and `embed_capacity_max_rejected_tokens`. Information only: an input past the capacity is reported `unscored` per request, never gated here.

### GET /ready

```bash
curl http://localhost:8099/ready
```

Readiness probe (`services/geometric-lens/main.py`). Flips to 503 when scoring is degraded (lens weights missing, embedding-dim mismatch). It answers 200 for a lens with no G(x) model, so the atlas-proxy asks this and then the lens `/health` before it accepts a request ([ADR 0011](../adr/0011-the-lens-is-required.md)); its `/health` and `/ready` report the result as `lens_ready`. The payload repeats `embed_capacity_tokens`; the capacity never changes the verdict.

### Additional endpoints

These are not part of the public API — every row is consumed by other ATLAS services in-stack. They require the service token when one is configured (`secrets/service-token`, see CONFIGURATION.md `ATLAS_SERVICE_TOKEN_FILE`) and are open otherwise.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/internal/lens/score-text` | POST | Score text (C(x) only). `scored: false` with `energy`/`normalized` `null` and a `failure` when no score was computed (same kinds as `gx-score`, plus `models_not_loaded`) |
| `/internal/lens/score-per-step` | POST | Per-token C(x)+G(x) scoring (one forward pass over the prompt; returns per-step verdicts plus `first_off_rails_idx` and aggregates). Pass `layer: int` to score a specific intermediate residual layer (requires the research build of llama-server; the default image returns an error for `layer`). `scored: false` with an empty `per_step`/`aggregate`, `n_tokens: 0` and a `failure` when no score was computed (same kinds as `gx-score`, plus `empty_input`). |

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

The proxy uses this for candidate staging — see
[CANDIDATE_POLICY.md](CANDIDATE_POLICY.md). Stdout is truncated to its last 4000 chars and stderr to its last 2000 server-side; the proxy's `run_command` bridge applies its own caps (stdout 8000 / stderr 4000) on top. State is **not** persistent between calls — each call is its own subprocess. To preserve state (e.g. an installed pip package) chain commands with `&&` in a single call, or rely on a project venv that survives across calls because it lives on the bind-mounted workspace.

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

### POST /embedding

Generate embeddings for input text. Used by Geometric Lens for C(x)/G(x) scoring.

#### Research build only: per-layer residual hidden states

The default image builds stock llama.cpp and does not have this extension:
it ignores `layers` and returns the standard response. The extension is in
the research build only (`services/inference/Dockerfile.v31` with
`--build-arg HIDDEN_STATES_PATCH=1`).

In the research build, `/embedding` and `/embeddings` (the native paths — *not* `/v1/embeddings`)
accept an optional `layers` parameter that returns the post-block residual
stream at the requested transformer layers, in addition to the standard
final-layer embedding. Available to the Geometric Lens's `score-per-step`
when a request sets `layer`.

**Request:**

```json
{
  "content": "...",
  "layers": [8, 16, 24]
}
```

- `layers` (optional): array of transformer block indices. Each must be
  in `[0, n_layer)`. Maximum 8 entries per request (memory bound).
  Omit for back-compat (response shape is unchanged).
- Rejected on `/v1/embeddings` — the OAI-compat path doesn't expose this
  extension. Use `/embedding` or `/embeddings` instead.

**Response (when `layers` is set):**

```json
[{
  "index": 0,
  "embedding": [...],
  "hidden_states": {
    "8":  "<base64 float32, row-major n_tokens × hidden_dim>",
    "16": "...",
    "24": "..."
  },
  "hidden_states_n_tokens": 84,
  "hidden_states_dim":      4096,
  "hidden_states_dtype":    "float32",
  "hidden_states_encoding": "base64"
}]
```

The base64-decoded buffer is float32 little-endian, row-major
`[n_tokens][hidden_dim]`. A client decodes with
`np.frombuffer(b64decode(s), dtype='<f4').reshape(n_tokens, hidden_dim)`.

**Decode example (Python):**

```python
import base64, numpy as np, requests
r = requests.post("http://llama-server:8080/embedding", json={
    "content": "def fib(n): return n if n<2 else fib(n-1)+fib(n-2)",
    "layers":  [8, 16, 24],
}).json()[0]
n, d = r["hidden_states_n_tokens"], r["hidden_states_dim"]
hs = {int(k): np.frombuffer(base64.b64decode(v), dtype="<f4").reshape(n, d)
      for k, v in r["hidden_states"].items()}
# hs[16].shape == (n_tokens, 4096)
```

**Tap point:** post-block residual stream (`l_out-{N}` in llama.cpp's
ggml graph). Same tensor name regardless of whether the block is
attention-based or DeltaNet/SSM-based.

**Wire format rationale:** base64 over JSON arrays. A single layer of
84 tokens × 4096 dims is 1.31 MiB as raw float32 and 1.75 MiB as base64.
A JSON array of the same floats is several times larger; base64 keeps it
manageable.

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
