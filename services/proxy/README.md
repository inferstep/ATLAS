# ATLAS Proxy

Local inference proxy that hosts the structured agent endpoint
(`/v1/agent`), the typed event broker (`/events`, PC-061), and the
cancel hook (`/cancel`, PC-062) the TUI drives. Plain OpenAI traffic
on `/v1/chat/completions` and unmatched paths pass through to
llama-server unchanged.

## Two commands

This module builds two commands:

- `atlas-endpoint` (`cmd/atlas-endpoint`) is the ATLAS 4.0 endpoint. It serves the OpenAI Chat Completions
  interface between a coding client and the engine. The client owns the tools and the workspace.
- `atlas-proxy-v2` (`main.go`) is the reference client: the 3.x agent loop that the rest of this file tells about.

From the repository root, start the endpoint and its services with Compose.
Run one profile at a time because `endpoint` and `reference-client` use the same host port.

```bash
docker compose --profile endpoint up -d
```

In an installation, `atlas serve` does this and prints the data that a coding client needs.

To run the endpoint command directly:

```bash
cd services/proxy && go run ./cmd/atlas-endpoint
```

The endpoint reads these settings from the environment:

| Env Var | Default | Description |
|---------|---------|-------------|
| ATLAS_INFERENCE_URL | http://localhost:8080 | The engine |
| ATLAS_SERVICE_TOKEN_FILE | /run/atlas-secrets/service-token | The internal service token sent to both the engine and the V3 service. The endpoint reads it once at start. With no file, the endpoint sends no key. |
| ATLAS_ENDPOINT_KEY_FILE | /run/atlas-secrets/endpoint-key | The client key. The endpoint reads it on each request that needs a key. With no key, each of these requests gets 401. |
| ATLAS_PROXY_HOST | 127.0.0.1 | The listen address |
| ATLAS_PROXY_PORT | 8090 | The listen port |
| ATLAS_PARALLEL_SLOTS | 1 | The slot count of the engine. With 2 or more, the endpoint sends a title request to slot 1, and the agent turns of all sessions use slot 0. Thus two sessions that ask at the same time take turns: in [a measurement](../../docs/reports/4.0/agent-slot-two-sessions.md), the first turn of the second session waited about 25 s. With prompts of about 25,000 tokens, two such sessions took 165 s on slot 0 and 84 s with one slot for each session ([measurement](../../docs/reports/4.0/agent-slot-long-prompts.md)). Docker Compose gives the endpoint the same value as the engine. |
| ATLAS_CANDIDATES | false | The switch of the V3 candidates: `true` or `false` |
| ATLAS_V3_URL | http://localhost:8070 | The V3 service. The endpoint reads it only when the switch is on. |
| ATLAS_V3_MODEL_CALLS | 40 | The largest number of model calls of V3 for one chat request: 0 or more |
| ATLAS_V3_CANDIDATES | 6 | The largest number of candidates of one V3 request: 1 or more |
| ATLAS_V3_REPAIRS | 2 | The largest number of repairs of one V3 request: 0 or more |

With `ATLAS_CANDIDATES=true`, the endpoint sends each code file that the model writes or edits to the V3 service.
The model reply must pass the form checks first. The endpoint sends the calls of one reply in their order.
When V3 returns a different file, the endpoint puts that file in the same tool call and checks the reply again.
The client gets one reply. A failure of V3 never fails the chat request: the client then gets the reply of the model.
With no verifier score, the service makes new candidates on a first request only for a file that fails one of its checks.
For example, the file does not parse, drops a top-level name of the old file, or calls a name that nothing defines.
The endpoint sends no request to V3 for text, for other tools, for a file that is not code and for a code file
with fewer than 10 lines. It sends none for an edit when the messages do not show the text of the file.
When a reply changes one file two times or more, V3 gets only the last change.
After six failed check runs in one turn, the endpoint sends no request and the client gets the reply of the model.

While V3 works on a stream request, the client gets the reasoning of V3 as `reasoning_content`, at the time it arrives.
The client also gets one line `ATLAS: <stage> (candidate <n>)` at each new stage of V3 and at each new model call of V3.
The numbers continue after the number of the model reply. The draft text of a V3 candidate does not go to the client.
The answer comes after the selection: the content and the tool calls follow the line `ATLAS: selected`.
A request with `stream: false` gets no reasoning of V3 and no ATLAS line.

The endpoint sets no time limit for V3. The three counts are the limit, and the request ends when the client leaves.
A reply with two or more code files divides the model calls in equal parts between its V3 requests.
With the switch on, the endpoint does not start when the address or a count is wrong.
With the switch off, the endpoint does not read these four settings and sends V3 no request.

`POST /v1/chat/completions`, `GET /v1/models` and `GET /events` need the client key.
`GET /health`, `GET /ready` and `GET /version` need no key.

Masking is on (Level 1). For a request with tools, the endpoint replaces the bodies of old tool results with one line
before the request goes to the engine. A request that is too long for the engine slot is shortened.
For this, the endpoint reads the slot size from `GET /props` of the engine for each request that it counts.
It counts the prompt tokens with `POST /apply-template` and `POST /tokenize` of the engine.
When the read of the slot size or the count fails, the endpoint sends the request of the client unchanged (Level 0)
and logs `level_down`. The paired replay showed no harm from masking, not better replies
([results](../../docs/reports/4.0/product-masking-replay-results.md)).

The endpoint logs one `client request` line for each `POST /v1/chat/completions` and each `GET /v1/models`, also for a refused key.
The line holds the method, the path, the status, the duration in milliseconds and the request ID of an accepted chat.
When the client left before the reply started, the line holds `outcome=client_gone` in place of the status.
It holds no key, no header, no query and no message text. `atlas serve` shows these lines.

## Architecture

```
TUI ─┐
     ├─→ ATLAS Proxy (:8090) ──┬─→ llama-server  (:8080)
CLI ─┘                          ├─→ V3 service    (:8070)
                                ├─→ Lens          (:8099)
                                └─→ Sandbox       (:30820)
```

## Agent loop (every turn)

Each user message drives an agent loop that runs until the model emits
`{"type":"done"}` or hits the turn cap:

1. **Pre-flight plan** (PC-179 / PC-206) — `v3-service` `/v3/plan` is
   called to seed an explicit step list. 3 candidates sampled, scored
   heuristically, best plan pinned. The active step is injected into
   the system prompt every turn (`plan_gates.go`).
2. **Grammar-constrained generation** — `llama-server` is strongly steered
   toward a JSON envelope: `tool_call`, `text`, or `done`. GBNF +
   `response_format: json_object` constrains decoding, while the proxy recovers
   malformed or truncated output and treats parsing as fallible.
3. **Tool dispatch + validation** — 14 tools (`read_file`,
   `outline_file`, `search_files`, `list_directory`, `find_file`,
   `write_file`, `edit_file`, `structural_edit`, `delete_file`, `move_file`,
   `run_command`, `run_background`, `tail_background`,
   `stop_background`). Per-tool
   guardrails: read-tracking, mtime checks, default-deny patterns,
   suspicious-shrinkage guard (`guardrails_write.go`).
4. **V3 routing for T2+ writes** — when the file being written
   qualifies (≥ 10 lines with logic indicators, or a recognized
   code/markup extension — `ClassifyFileTier` in
   `internal/turnpolicy/file_tier.go`), the
   write is offloaded to `v3-service` and the bridge re-emits each
   pipeline stage onto `/events` as a `v3:<stage>` envelope.
5. **Adherence + stuck-pattern gates** — every turn is scored against
   the active plan step (`plan_gates.go`) and three stuck-pattern
   detectors (tool/reasoning repetition in `loop_detectors.go`, claim
   checking in `gates_completion.go`). Auto-revise the plan after a configurable
   threshold; bail if the loop is genuinely stuck.

## Tier Classification

| Tier | Description | Treatment |
|------|-------------|-----------|
| T0 | Conversational (hi, thanks) | Agent loop capped at 5 turns; no plan mode; text response only |
| T1 | Config/data/style/prose files, or under 10 lines | Tool calls executed directly. No V3 offload. |
| T2 | ≥ 10 lines with logic indicators, or a recognized code/markup extension | `write_file` / `edit_file` may route through V3 (PlanSearch / DivSampling / Budget Forcing / PR-CoT / Refinement, lens candidate selection). |
| T3 | Escalated from cyclomatic complexity (CC ≥ 16) | Same V3 treatment as T2. |

## Usage

```bash
# Start all services (from the ATLAS checkout)
docker compose up -d

# Or run the proxy standalone
atlas-proxy-v2                          # listens on :8090
```

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| ATLAS_INFERENCE_URL | http://localhost:8080 | llama-server inference URL |
| ATLAS_LLAMA_URL | (= ATLAS_INFERENCE_URL) | Override for llama-server target |
| ATLAS_LENS_URL | http://localhost:8099 | Geometric Lens API (C(x)+G(x) scoring) |
| ATLAS_SANDBOX_URL | http://localhost:30820 | Code execution sandbox |
| ATLAS_V3_URL | http://localhost:8070 | V3 pipeline service |
| ATLAS_PROXY_PORT | 8090 | Proxy listen port |
| ATLAS_MODEL_NAME | local-model | Neutral fallback request identifier; normal installs set the selected model |
| ATLAS_WORKSPACE_DIR | (cwd) | Workspace root for read/write tools |

## Build

```bash
cd services/proxy && go build -o ~/.local/bin/atlas-proxy-v2 .
```
