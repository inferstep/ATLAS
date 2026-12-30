# ATLAS Proxy

This module builds `atlas-endpoint` (`cmd/atlas-endpoint`), the ATLAS 4.0 endpoint. It serves the OpenAI Chat
Completions interface between a coding client and the engine. The client owns the tools and the workspace.

From the repository root, start the endpoint and its services with Compose.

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
| ATLAS_PARALLEL_SLOTS | 1 | The slot count of the engine. With 2 or more, each session keeps one slot for its agent turns, and a new session takes the least recently used slot. A title request also uses the least recently used slot. Thus as many sessions as slots can ask at the same time. One more session takes the slot of another session, which then processes its complete prompt again ([rule and measurement](../../docs/reports/4.0/session-slots.md)). Docker Compose gives the endpoint the same value as the engine. |
| ATLAS_SAVED_START | true | The switch of the [saved start](#the-saved-start-of-a-new-session): `true` or `false`. Another value stops the start. |
| ATLAS_SAVED_START_FOLDER | empty | The folder with the saved starts. It must be the slot folder of the engine (`--slot-save-path`). Docker Compose sets it to `/run/atlas-slots`. With no folder, there is no saved start. |
| ATLAS_EVIDENCE_CHAIN | false | A research setting, not for daily use: `true` or `false`. With `true`, the endpoint adds a short [work state block](../../docs/reports/4.0/evidence-chain.md#the-work-state-block) to the last message of a request after a file change. After a failed test at the client, it also sends the next change of a code file to the V3 service for a [repair](../../docs/reports/4.0/evidence-chain.md#the-repair): at most two repairs for each request, and no new candidates. When V3 fails, the client gets the reply of the model. The final reply of a turn with a file change ends with a one-line [completion note](../../docs/reports/4.0/evidence-chain.md#the-end-of-the-work) for the user: the changed files, and what the client showed about the last test command. The model does not get this note. Its [measured round](../../docs/reports/4.0/integrated-round-evidence-chain.md#results) gave No difference, so it stays off. |
| ATLAS_V3_URL | http://localhost:8070 | The V3 service. The endpoint reads this setting and the three V3 settings below only when `ATLAS_EVIDENCE_CHAIN` is on. A wrong value of a setting that it reads stops the start. |
| ATLAS_V3_MODEL_CALLS | 40 | The largest number of model calls of V3 for one chat request: 0 or more |
| ATLAS_V3_REPAIRS | 2 | The largest number of repairs of one V3 request: 0 or more. With `ATLAS_EVIDENCE_CHAIN=true`, it is at most 2 for each chat request. |
| ATLAS_V3_STAGES_OFF | empty | A setting for measurements: a comma-separated list of V3 stage names that go to the V3 service as off. The default is empty, so no stage is off. The two names are `pr_cot` and `refinement`. Spaces around a name are allowed. An unknown or empty name stops the start. |

With `ATLAS_EVIDENCE_CHAIN=true`, the endpoint sends a code file that the model writes or edits after a failed test to the V3 service.
This step needs a client version that a client profile recognizes by the `User-Agent` header (`user_agent` in `profiles/clients`).
For each other client, the client gets the reply of the model, and the endpoint logs `profile_drift`.
It also logs `profile_drift` when a successful read, write or edit has a result form that the profile does not have.
The repair then continues, but the text of a file that such a write or edit changed counts as not known.
The model reply must pass the form checks first. The endpoint sends the calls of one reply in their order.
When V3 returns a different file, the endpoint puts that file in the same tool call and checks the reply again.
The client gets one reply. A failure of V3 never fails the chat request: the client then gets the reply of the model.
The endpoint sends no request to V3 for text, for other tools, for a file that is not code and for a code file
with fewer than 10 lines. It sends none for an edit when the messages do not show the text of the file.
When a reply changes one file two times or more, V3 gets only the last change.
After six failed check runs in one turn, the endpoint sends no request and the client gets the reply of the model.

While V3 works on a stream request, the client gets the reasoning of V3 as `reasoning_content`, at the time it arrives.
The client also gets one line `ATLAS: <stage> (candidate <n>)` at each new stage of V3 and at each new model call of V3.
The numbers continue after the number of the model reply. The draft text of a V3 repair does not go to the client.
The answer comes after the selection: the content and the tool calls follow the line `ATLAS: selected`.
A request with `stream: false` gets no reasoning of V3 and no ATLAS line.

The endpoint sets no time limit for V3. The counts are the limit, and the request ends when the client leaves.
A reply with two or more code files divides the model calls in equal parts between its V3 requests.
With the switch on, the endpoint does not start when the address or a count is wrong.
With the switch off, the endpoint does not read these four settings and sends V3 no repair request.

`POST /v1/chat/completions`, `GET /v1/models` and `GET /events` need the client key.
`GET /health`, `GET /ready` and `GET /version` need no key.

Masking is on (Level 1). For a request with tools, the endpoint replaces the bodies of old tool results with one line
before the request goes to the engine. A request that is too long for the engine slot is shortened.
For this, the endpoint reads the slot size from `GET /props` of the engine for each request that it counts.
It counts the prompt tokens with `POST /apply-template` and `POST /tokenize` of the engine.
When the read of the slot size or the count fails, the endpoint sends the request of the client unchanged (Level 0)
and logs `level_down`. The paired replay showed no harm from masking, not better replies
([results](../../docs/reports/4.0/product-masking-replay-results.md)).

The old research settings `ATLAS_CONTEXT_METHOD` and `ATLAS_SWITCHES_ON` have no effect. The endpoint logs one warning for each one that has a value.

The switch `ReturnCutReasoning` is on (`true`) in `cmd/atlas-endpoint/main.go`.
A trailing output-limit pair is an assistant message with reasoning, and after it the row of the client about the output limit.
When the client sends such pairs at the end of the messages, the endpoint appends the cut reasoning to the engine request body before masking.
So the model sees the reasoning of a reply that stopped at its output limit.
When the request with the added text does not fit the mask budget after masking, the endpoint drops the added text.
The switch has no environment variable. Its registered round gave Gain ([results](../../docs/reports/4.0/cut-reasoning-return-results.md)).

The endpoint logs one `client request` line for each `POST /v1/chat/completions` and each `GET /v1/models`, also for a refused key.
The line holds the method, the path, the status, the duration in milliseconds and the request ID of an accepted chat.
When the client left before the reply started, the line holds `outcome=client_gone` in place of the status.
It holds no key, no header, no query and no message text. `atlas serve` shows these lines.

### The saved start of a new session

The switch `SavedStart` is on, and `ATLAS_SAVED_START=false` turns it off. The first request of a session starts with the system text and the tool definitions of the client.
The engine evaluates this text one time, and the endpoint saves the state of the engine in a file.
A later session with the same text restores the file, so the engine does not evaluate the text again.
In the measurement, the median wait for the first token was 0.7 seconds in place of 3.6 seconds, for a start of 5,221 tokens.
The session that makes the file waits longer: 1.2 seconds in the measurement ([results and limits](../../docs/reports/4.0/saved-start-repair.md)).

- It acts only for a new session, only with two or more engine slots, and only when the slot does not hold the same text already.
- Another system text, tool definition, model file or engine build gives another file. The endpoint keeps the two newest files.
- The files hold the system text of the client. Docker Compose keeps them in a memory volume that only the ATLAS user can read, and an engine that runs as root can also read the files. Two files of the measured model have 842 MB. While the endpoint makes a file, the volume needs about 1.5 GB, and its limit is 2 GiB. The system can move pages of this memory to its swap space.
- The start of the engine empties the folder.
- After a failed save, the endpoint stops making new files until the next start of the endpoint. A file that already exists still restores.
- A missing, damaged or refused file never fails a request: the engine then evaluates the complete text. An engine that does not share the folder also evaluates the complete text: an engine outside Docker, for example on macOS, and the K3s install.
- The request log has the stage `saved_start_file` when the endpoint makes a file, and `saved_start` with the restore time when it restores one.

## Build

```bash
cd services/proxy && go build -o ~/.local/bin/atlas-endpoint ./cmd/atlas-endpoint
```
