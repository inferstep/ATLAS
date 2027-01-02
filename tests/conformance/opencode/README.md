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

OpenCode 2.2.7 sent the streaming request in `2.2.7-title.json` to name a conversation.
The fixture keeps the recorded system message and replaces the user message with a question about mint.
The client asked for usage counts and omitted tools and both output limits.

`2.2.7-live-read-result.json` is a request of OpenCode 2.2.7 from a live run with the real model.
The notes of the Crush recording describe that run and the redaction of both files. [Live recordings](../crush/README.md)

`2.2.7-smoke.json` is the first request of one pinned client smoke run.
The command was `python3 scripts/client_smoke.py run --release pinned --out <scratch>/pinned`.
The run was on branch `gf-1359` at commit `092ebc059e85227092bd43204a7f1ce714bc983d`, in the session's agent container, on 2026-12-21.
The client configuration has no `permission` setting. OpenCode therefore uses its default permissions.
The script cuts the system message to its first paragraph in `request.json`. This file is that `request.json`, copied without a change.

`2.7.0-smoke.json` is the first request of the client smoke run of the newest version. OpenCode 2.7.0 was the newest version on 2027-01-02.
The command was `python3 scripts/client_smoke.py run --release newest --out <folder>`.
The run was on branch `dev` at commit `984b269f980adc9731d1d540743c5183567f845e`, on 2027-01-02. [Workflow run 53261518579](https://github.com/inferstep/ATLAS/actions/runs/53261518579)
The configuration and the cut of the system message are the same as for `2.2.7-smoke.json`. This file is the `request.json` of the run, copied without a change.
