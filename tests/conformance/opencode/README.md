# OpenCode request recording

OpenCode 2.5.1 sent two requests to a local Chat Completions test server.
The server selected the client's `read` tool. OpenCode read a file containing one line, `violet`.
`2.5.1-read-result.json` records the second request, which includes the tool call and its result.

The recording keeps only the first paragraph of the system message to remove local environment details.
The fixture uses indentation for review. All other values come from the request body.
