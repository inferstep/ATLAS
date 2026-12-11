# Client displays after a Level 0 stream fails

On 2026-12-10, six released clients sent “Say hello.” to the registered Chat Completions handler.
Each used the model name `test-model` and the test key `fixture`.
The engine sent one complete content frame with `Visible partial.` before each fault.

In the **error** case, the engine sent an error event with the message `Fixture engine stopped.`.
In the **cut** case, the engine ended its reply inside the next data frame.
The handler sent one error event with the message `unexpected EOF` (unexpected end of file).
Each stream ended after its error event. Each automatic retry started a new request.

**Note on wording.** The `unexpected EOF` text in this record is historical. The handler sent it on 2026-12-10. The current handler sends `The engine stopped before the reply was complete.` for the same cut. The request log keeps the original error text. This note adds no client observation. The table and the captured output show the 2026-12-10 run.

| Client | Engine error event | Cut inside a frame |
| --- | --- | --- |
| OpenCode 2.5.1 | Printed the partial text on each attempt. Reported retries through attempt 11, then `Error: Fixture engine stopped.` | Repeated the partial text and retry count. Ended with `Error: unexpected EOF`. |
| Crush 1.0.0 | Printed the partial text once. The error ended with `retry error: stream error: Fixture engine stopped..` | Printed the partial text once. The error ended with `retry error: stream error: unexpected EOF.` |
| Goose 1.62.0 | Printed the partial text, the server error, the request identifier, and an invitation to retry. Repeated the error on exit. | Displayed the same sequence with `Server error: unexpected EOF`. |
| Zed 1.32.0 | Appended the partial text again on retry. The agent panel showed `Fixture engine stopped.` and a countdown to the next attempt. | Appended the partial text again. The panel showed `unexpected EOF` and a retry countdown. |
| Qwen Code 0.29.8 | Printed three retry notices and `[API Error: Fixture engine stopped. (request_id: …)]`. The terminal omitted the partial text. | Printed three retry notices and `[API Error: unexpected EOF (request_id: …)]`. The terminal omitted the partial text. |
| Cline 3.0.76 | Printed the partial text four times on one line, then `error: Fixture engine stopped.`. | Printed the partial text four times on one line, then `error: unexpected EOF`. |

Crush and Cline each made four requests with tools per fault. The fixture log confirmed the retries.

The five command-line clients exited with status 1 in both cases.
The transcript removes terminal colors and replaces local paths and generated identifiers with placeholders. [Terminal output](terminal.txt)

The screenshots show Zed's agent panel during automatic retries. [Engine error](../../../docs/reports/4.0/data/stream-failure-zed-error.png) and [cut frame](../../../docs/reports/4.0/data/stream-failure-zed-cut.png)

## Repeat the observations

1. Start in `services/proxy`.
2. Run `go run ./internal/endpoint/streamfault/serve error`.
3. Set the client base address to the printed address, including `/v1`.
4. Configure the client as shown below in an empty test folder.
5. Send `Say hello.` in a new conversation.
6. Stop the fixture.
7. Repeat with `cut` as the fixture argument.

In the settings below, `BASE` means the address from step 3.
Each test used a fresh client configuration or a new Zed thread.

| Client | Settings and entry point |
| --- | --- |
| OpenCode | Add provider `fixture` with `npm: "@ai-sdk/openai-compatible"` and `options.baseURL: BASE`. Set `options.apiKey` to the test key. Add model `test-model` with context 32768 and output 1024. Set `permission` to `{"*":"deny"}`. Run `opencode --standalone run --model fixture/test-model --title "Stream test" "Say hello."`. |
| Crush | In `crushrc`, add the two lines below. Run `crush run --model fixture/test-model --small-model fixture/test-model "Say hello."`. |
| Goose | Set `OPENAI_HOST` to the printed origin without `/v1`. Set `OPENAI_BASE_PATH=v1/chat/completions` and `GOOSE_CONTEXT_LIMIT=32768`. Set `OPENAI_API_KEY` to the test key. Run `goose run --no-profile --no-session --provider openai --model test-model --text "Say hello."`. |
| Zed | Set `FIXTURE_API_KEY` to the test key before starting Zed. Under `language_models.openai_compatible.fixture`, set `api_url` to `BASE`. Add model `test-model` to `available_models` with `max_tokens: 32768`. Select that model in a new agent thread. |
| Qwen Code | Run `qwen --auth-type openai --openai-api-key fixture --openai-base-url BASE --model test-model -p "Say hello."`. |
| Cline | Run `cline auth openai-compatible -b BASE -m test-model -k fixture` in a fresh configuration. Run `cline --provider openai-compatible --model test-model --auto-approve false "Say hello."` with the same configuration. |

```sh
provider add fixture --type completions --base-url BASE --api-key fixture
model add fixture/test-model --name Test --context-window 32768 --default-max-tokens 1024
```

The fixture starts a local engine and the registered endpoint on separate loopback ports.
The handler tests use the same engine faults and check the exact stream termination. [Fault fixture](../../../services/proxy/internal/endpoint/streamfault/engine.go)
