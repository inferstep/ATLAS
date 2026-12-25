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
| ATLAS_CANDIDATES | false | The switch of the V3 candidates: `true` or `false` |
| ATLAS_EVIDENCE_CHAIN | false | A research setting, not for daily use: `true` or `false`. With `true`, the endpoint adds a short [work state block](../../docs/reports/4.0/evidence-chain.md#the-work-state-block) to the last message of a request after a file change. After a failed test at the client, it also sends the next change of a code file to the V3 service for a [repair](../../docs/reports/4.0/evidence-chain.md#the-repair): at most two repairs for each request, and no new candidates. When V3 fails, the client gets the reply of the model. The final reply of a turn with a file change ends with a one-line [completion note](../../docs/reports/4.0/evidence-chain.md#the-end-of-the-work) for the user: the changed files, and what the client showed about the last test command. The model does not get this note. The setting does not work together with `ATLAS_CANDIDATES=true`: the endpoint then does not start. Its gain is not measured. |
| ATLAS_CONTEXT_METHOD | off | A research setting, not for daily use: `off`, `layer1` or `full`. It turns on the parts that shorten the old part of a long session. `layer1` turns on the switches `CompiledPrompt` and `SessionScope`. `full` also turns on `SessionRank` and `SessionRecall`. The text below the table describes each switch. Another value stops the start. With `layer1` or `full`, the endpoint does not start together with `ATLAS_EVIDENCE_CHAIN=true` or `ATLAS_CANDIDATES=true`. Its gain is not measured ([registration of the round](../../docs/reports/4.0/integrated-round-context-method.md)). |
| ATLAS_SWITCHES_ON | empty | A research setting, not for daily use: a comma-separated list of switches to turn on for a test. The default is empty, so the setting turns on no switch. The eight names are `PlanElement`, `SessionRuleGate`, `SessionRowRepair`, `MaskingTuned`, `ShortToolView`, `ApplyGate`, `SyntaxCheck` and `LoopChecks`. The text below the table describes each switch. Spaces around a name are allowed. An unknown or empty name stops the start. `PlanElement` needs `ATLAS_CONTEXT_METHOD` with `layer1` or `full`: with `off`, the endpoint does not start. |
| ATLAS_V3_URL | http://localhost:8070 | The V3 service. The endpoint reads this setting and the three counts below only when `ATLAS_CANDIDATES` or `ATLAS_EVIDENCE_CHAIN` is on, or when `ATLAS_SWITCHES_ON` names `SyntaxCheck`. It reads `ATLAS_V3_STAGES_OFF` below only when `ATLAS_CANDIDATES` or `ATLAS_EVIDENCE_CHAIN` is on. A wrong value of a setting that it reads stops the start. |
| ATLAS_V3_MODEL_CALLS | 40 | The largest number of model calls of V3 for one chat request: 0 or more |
| ATLAS_V3_CANDIDATES | 6 | The largest number of candidates of one V3 request: 1 or more |
| ATLAS_V3_REPAIRS | 2 | The largest number of repairs of one V3 request: 0 or more. With `ATLAS_EVIDENCE_CHAIN=true`, it is at most 2 for each chat request. |
| ATLAS_V3_STAGES_OFF | empty | A setting for measurements: a comma-separated list of V3 stage names that go to the V3 service as off. The default is empty, so no stage is off. The ten names are `probe`, `budget_forcing`, `self_tests`, `early_exit`, `allocation`, `plansearch`, `divsampling`, `sandbox_selection`, `pr_cot` and `refinement`. Spaces around a name are allowed. An unknown or empty name stops the start. The stages `probe` and `self_tests` do no work for a request of the endpoint, so to name them has no effect on the reply. |

With `ATLAS_CANDIDATES=true`, the endpoint sends each code file that the model writes or edits to the V3 service.
This step needs a client version that a client profile recognizes by the `User-Agent` header (`user_agent` in `profiles/clients`).
For each other client, the client gets the reply of the model, and the endpoint logs `profile_drift`.
It also logs `profile_drift` when a successful read, write or edit has a result form that the profile does not have.
The candidate step then continues, but the text of a file that such a write or edit changed counts as not known.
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
With the switch off, the endpoint does not read these five settings and sends V3 no request.

`POST /v1/chat/completions`, `GET /v1/models` and `GET /events` need the client key.
`GET /health`, `GET /ready` and `GET /version` need no key.

Masking is on (Level 1). For a request with tools, the endpoint replaces the bodies of old tool results with one line
before the request goes to the engine. A request that is too long for the engine slot is shortened.
For this, the endpoint reads the slot size from `GET /props` of the engine for each request that it counts.
It counts the prompt tokens with `POST /apply-template` and `POST /tokenize` of the engine.
When the read of the slot size or the count fails, the endpoint sends the request of the client unchanged (Level 0)
and logs `level_down`. The paired replay showed no harm from masking, not better replies
([results](../../docs/reports/4.0/product-masking-replay-results.md)).

The switch `MaskingTuned` is off (`false`). The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With it on, masking keeps the results of the newest steps in full.
A step is one assistant message with tool calls and all its results. The member `mask_kept_steps` of the client profile gives the number of steps.
When these steps do not fit the engine slot, or the profile does not know the client, the rule of the 3 newest results applies
([registration of its replay](../../docs/reports/4.0/tuned-masking-replay.md)).
The log line with `stage=mask` gives the number of steps that this rule kept in `kept_steps`. It is 0 when the rule did not apply.

The switch `CompiledPrompt` is off. The research setting `ATLAS_CONTEXT_METHOD` turns it on with `layer1` or `full`. With it on, the endpoint can replace the old part of a long session
with one message that it makes from the [ledger](../../docs/reports/4.0/ledger.md). The 5 to 9 newest steps stay in full.
The message stays the same for up to 5 steps, so that the engine can use its text again. A new user message always starts a new one.
This happens only for a request of a known client with tools and at least 16,384 tokens. The new request has at most 16,384 tokens.
In each other case the engine gets the masked request, byte for byte. The switch needs `Masking`.
The test program `internal/endpoint/maskingscreen` turns the switch on with the flag `-compiled-prompt`.
Its gain is not measured ([rules](../../docs/reports/4.0/compiled-prompt.md)). A paired replay of the earlier form, with a new message for almost each step,
showed no harm and a slower request at the median ([harm and time result](../../docs/reports/4.0/compiled-prompt-replay-results.md)).
The [replays of the present form](../../docs/reports/4.0/held-compiled-prompt-replay-results.md) give PASS for the time and NO HARM. They do not measure its gain.
The switch `SessionRank` is also off, and `ATLAS_CONTEXT_METHOD=full` turns it on. It acts only when `CompiledPrompt` sends that message
and the current request of the user follows it.
With it on, the message also shows the old parts of the session that match the current request best, word for word.
The flag `-session-rank` of the test program turns it on. Its gain is not measured ([rules](../../docs/reports/4.0/session-index.md)).
The paired replay with a model showed harm, and a slower request at the median ([harm and time result](../../docs/reports/4.0/session-index-replay-results.md)).
The switch `SessionRecall` is off too, and `ATLAS_CONTEXT_METHOD=full` turns it on. It acts only when `SessionRank` also acts.
With it on, the message shows an old part again when the model names something of it that the request does not show.
For a request with no name, such as "fix it", it shows a part of the files that the last task with a change wrote.
The flag `-session-recall` of the test program turns it on. Its gain is not measured
([rules and replay](../../docs/reports/4.0/session-recall.md)).

The switch `SessionScope` is off, and `ATLAS_CONTEXT_METHOD` turns it on with `layer1` or `full`. It acts only when `CompiledPrompt` sends its message.
With it on, that message also has a short card with the facts of each earlier task: its files, its commands and its last reply.
It also has the sentences of earlier user messages that can be rules for the complete session.
When the new parts do not fit, the endpoint sends the message without them.
The test program `internal/endpoint/maskingscreen` turns the switch on with the flag `-session-scope`.
Its gain is not measured ([rules and replay](../../docs/reports/4.0/session-scope.md)). A replay for harm has the outcome NO HARM ([result](../../docs/reports/4.0/session-scope-replay-results.md)).

The switch `PlanElement` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With `CompiledPrompt` on too, the endpoint asks the model for a short plan
and writes it at the end of that message ([rules and replay](../../docs/reports/4.0/plan-element.md)).
Its gain is not measured. A replay for harm with an earlier form of that message has the outcome NO HARM ([result](../../docs/reports/4.0/plan-element-replay-results.md)).

The switch `ReturnCutReasoning` is on (`true`) in `cmd/atlas-endpoint/main.go`.
A trailing output-limit pair is an assistant message with reasoning, and after it the row of the client about the output limit.
When the client sends such pairs at the end of the messages, the endpoint appends the cut reasoning to the engine request body before masking.
So the model sees the reasoning of a reply that stopped at its output limit.
When the request with the added text does not fit the mask budget after masking, the endpoint drops the added text.
The switch has no environment variable. Its registered round gave Gain ([results](../../docs/reports/4.0/cut-reasoning-return-results.md)).

The switch `ApplyGate` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test.
With it on, the endpoint compares each edit of a reply with the text of the file that the messages show.
When the client cannot apply an edit, the endpoint asks the model one time to correct the old text and the new text.
When the repair fails, the client gets the reply unchanged. The gate never blocks a call.
The switch needs `FormChecks`: with the form checks off, it does nothing ([rule and harm replay](../../docs/reports/4.0/apply-gate.md)).

The switch `SyntaxCheck` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With it on, the endpoint sends each code file that a reply writes to the V3 service, which parses it and runs no code.
When a file does not parse, the endpoint asks the model one time to correct the text of that file. `ApplyGate` and `SyntaxCheck` share this one repair.
When the repair fails, the client gets the reply unchanged. A file that V3 does not parse is not checked, and that changes nothing.
The switch needs `FormChecks` and the V3 address (`V3URL`). With `SyntaxCheck` in `ATLAS_SWITCHES_ON`, the endpoint also reads the V3 address and the V3 limits
([rule and harm replay](../../docs/reports/4.0/apply-gate.md#the-parse-check-of-a-written-file)).

The switch `SessionRuleGate` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With it on, the endpoint reads rules such as "Never change `a.py`." or "Do not run `git push`." in the messages that the user typed.
When a reply has a tool call against such a rule, the endpoint asks the model one time to select the next step again.

The switch `SessionRowRepair` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With it on, the endpoint finds a write or an edit that defines a Python function or class which the session already wrote to another file.
It then asks the model one time to select the next step again. `SessionRuleGate` and `SessionRowRepair` share this one repair.
When the repair fails, or when the model keeps its call, the client gets the reply unchanged. The two checks never block a call.
Each switch needs `FormChecks` and a client that the profile recognizes ([rules, limits and harm replay](../../docs/reports/4.0/session-gates.md)).

The switch `LoopChecks` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. With it on, the endpoint finds a reply that repeats its text or its tool calls,
and asks the model for another reply. It shares the two repairs of the form checks ([replay](../../docs/reports/4.0/loop-gate-replay.md)).

The switch `TextGates` is off, and it has no environment variable. With it on, the endpoint reads each final reply that has text and no tool call.
When the reply promises work and stops, the endpoint asks the model one time for the tool call or the complete answer.
When the new reply fails a check, the client gets the first reply unchanged.
The switch needs `FormChecks` ([rules and harm replay](../../docs/reports/4.0/text-gates.md)).

The switch `ShortToolView` is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. When it is on, the endpoint replaces the known description
texts of the client tools with the short texts of the client profile (`short_texts` in `profiles/clients/opencode.json`).
The names, types and order of the parameters stay the same. A text that the profile does not know stays unchanged.
A paired replay of 600 pairs found [no harm](../../docs/reports/4.0/short-tool-view-replay-results.md): the invalid first replies were 27 with the switch off and 27 with it on.
It does not show better replies, and the switch stays off.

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
