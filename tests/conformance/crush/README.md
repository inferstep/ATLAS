# Crush request recording

`1.0.0-live-read-result.json` is a request of Crush 1.0.0 from a live run on 2026-12-12. The same run made
`../opencode/2.2.7-live-read-result.json`. The report of the run has the commit, the images, the engine and the hash of
each client. [Live client run](../../../docs/reports/4.0/client-live-run.md)

The command `scripts/client_smoke.py live` started the installed endpoint with the real model. `atlas connect` wrote the
configuration of each client. Each client got the task `Read color.txt and shape.txt. Tell me the color and shape.`
The container of the client had no network. Its home was `/client`, and its working directory was `/client/workspace`.
The input files were `color.txt` with a new value for each run, and `shape.txt` with the line `square`.
Each recording is the first request that holds the result of the client's read tool with the color value.
The relay of the command kept only the bodies of the requests.

## Redactions

| Recording | Change |
|---|---|
| `1.0.0-live-read-result.json` | The system message keeps its first paragraph only. The other paragraphs hold environment details. |
| `../opencode/2.2.7-live-read-result.json` | The system message keeps its first paragraph only. The other paragraphs hold environment details. |

All other values match the captured bodies. The files use indentation for review.
Run `python -m pytest tests/infrastructure/supply/test_conformance_privacy.py` to check the public recordings.
