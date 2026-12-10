# OpenCode request recording

OpenCode 2.5.1 sent two requests to a local Chat Completions test server.
The OpenCode configuration set `permission` to `{"*":"deny","read":"allow"}`, so the request listed only the `read` tool.
The configuration set the model name to `test-model` and the output limit to 1024 tokens.
OpenCode sent that limit as `max_completion_tokens`.

The server selected the `read` tool and supplied the call identifier `call_read_note` and the arguments `{"path":"note.txt"}`.
OpenCode read a file containing one line, `violet`.
`2.5.1-read-result.json` records the second request, which includes the tool call and its result.

The recording keeps only the first paragraph of the system message to remove local environment details.
The fixture uses indentation for review. All other values come from the request body.
