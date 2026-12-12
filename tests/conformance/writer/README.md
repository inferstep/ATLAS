# Chat Completions protocol replay

From `services/proxy`, run `go test -race -count=1 -v ./internal/conformance`.
The Protocol conformance job runs this command on pull requests and merge groups.
It uses local HTTP connections and committed fixtures. It needs only Go and its race detector.

## Recorded requests and expected replies

The recording list pairs each client body with its expected direct reply. [Recordings](recordings.json) and [expected frames](replies.json)

The test posts each file's bytes to the registered chat handler. The substitute engine checks the bytes it receives.
Each case expects status 200 and content type `text/event-stream`.
The engine sends the listed frames in order. The client must receive the same bytes, including the comment, extension field, and final event.
The test finishes within five seconds. The writer's first idle update is due after 15 seconds.

The four numbered OpenCode 2.2.7 requests cover two read calls, a token limit, and a second task.
The OpenCode 2.5.1 read-result request carries the tool identifier, name, arguments, and result.
The existing capture notes document both sessions and their redactions. [Two tasks](../opencode/2.2.7-two-tasks/README.md) and [read result](../opencode/README.md)
The two live read-result requests come from OpenCode 2.2.7 and Crush 1.0.0 with the real model. [Live recordings](../crush/README.md)

The direct engine frames are hand-authored expectations. The new greeting recordings all expect `Hello from the selected reply.`
The managed tests use the production writer with two drafts and a repair. They check each event before allowing selection.
The tool request, nonstreaming request, and engine faults are hand-authored cases. [Tool request without a usage option](edge-tools.json)

## Released client observations

On 2026-12-11, each client sent `Say hello.` from its own empty workspace.
Each client received one continuous managed stream per request. Each displayed the selected greeting.
The five command-line clients exited with status 0. Zed completed the conversation without a request error.

| Client | Provider | What the reader displayed |
| --- | --- | --- |
| OpenCode 2.5.1 | OpenAI-compatible adapter | Printed the model heading and the greeting. The terminal omitted the reasoning. |
| Crush 1.0.0 | Completions | Printed the greeting alone. |
| Goose 1.62.0 | OpenAI | Printed the session banner and the greeting. |
| Zed 1.32.0 | OpenAI-compatible | Showed a collapsed **Thinking** section above the greeting. Before the first chat request, Zed showed **Failed to Update**. Its update log identified the missing `rsync` program. |
| Qwen Code 0.29.8 | OpenAI | Printed the greeting alone. |
| Cline 3.0.76 | OpenAI-compatible | Printed a thinking label, both draft stages, their reasoning, the repair, the selection marker, and the greeting. |

The terminal transcript omits color codes and replaces Goose's session identifier. The integer after each transcript is the exit status. [Terminal output](terminal.txt)

Zed sent both drafts, the repair, and the selection marker back to request a title. Its assistant message has separate reasoning and answer text blocks.
The screenshot from a second run shows the full update warning and the selected greeting. [Zed agent panel](../../../docs/reports/4.0/data/managed-stream-zed.png) and [title request](zed-title.json)

## Repeat a capture

1. Create an empty workspace and a fresh client configuration.
2. Create a separate private folder for the recorded bodies.
3. From `services/proxy`, run `go run ./internal/conformance/observe RECORDING_FOLDER`.
4. Use the printed loopback address and the settings for the client in the [client configuration table](../stream-failures/README.md#repeat-the-observations).
5. Start the client with the command in that table. In Zed, open a new agent thread.
6. Send `Say hello.` once.
7. Save the terminal output or inspect the Zed agent panel.
8. Stop the recorder with Ctrl+C.
9. Select the request with the user's greeting. Some clients also send title or maintenance requests.
10. From the repository root, run `python -m pytest -q tests/infrastructure/supply/test_conformance_privacy.py` after redaction.

The capture used the released Linux programs in a disposable Debian container. Each client used the model `test-model` and the test key `fixture`.
The recorder saves request bodies only. The new OpenCode, Crush, Goose, Cline, and Zed title recordings retain every input byte.
Qwen Code's recording replaces two home directory prefixes with `/fixture`.
The main Zed recording replaces home directory examples in tool descriptions with fixture paths on Linux and Windows.
Each replacement changes only the path bytes. Both recordings retain the original JSON formatting.
All workspace names, filenames, and session context in these captures came from the toy workspaces.
