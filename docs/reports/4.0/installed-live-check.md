# The installed commands with the real model

Date 2026-12-13. Issue [#1154](https://github.com/inferstep/ATLAS/issues/1154). Acceptance 6 of the plan of
[#1150](https://github.com/inferstep/ATLAS/issues/1150).

**Result: the installed commands pass.** `atlas chat`, `atlas doctor --live` and `atlas record` ran as installed
commands against the endpoint container of an install and a real model. One live run on the corrected code was
necessary, and it passed.

Before the correction, `atlas doctor --live` and `atlas record` failed in an install. They read the saved turns in the
home folder of the user. An install saves its turns in the Docker volume of the endpoint container.

## Method

The install was a folder on the development server. It held a checkout of `dev` and a virtual environment (venv).
`pip install` put the `atlas` command into the venv. Each command below ran as `<install>/venv/bin/atlas`, from the
checkout folder. `<install>` replaces the path of the install folder, and `<home>` replaces the home folder.

`atlas init --yes` wrote the configuration. The model file was on the server already. The ports were 18080 for the
engine and 18090 for the endpoint, because other work used the default ports.

A script ran the commands in this order, in one booking of the graphics card:

1. `atlas serve --detach`
2. `atlas doctor`
3. `atlas chat "Write the word violet to the file color.txt, then read the file."`
4. `atlas doctor --live --no-color`
5. `atlas doctor --live --json`
6. `atlas record`, then `atlas record --json`
7. `atlas record --turn <turn_id>`, then the same command with `--json`. The turn is the turn of step 5.
8. `docker compose ps` for the install and `docker ps` for the server

The script kept the exit status, the standard output and the error output of each command.

The first run used the commit of `dev` with no change. It is the reproduction. Then the install got the commit of the
branch, and the script ran again. That is live run 1. The plan permitted three live runs at most.

## What ran

| Item | Value |
|---|---|
| Commit of `dev` (reproduction) | `949be32def9152b0d140cd7d322fb003411e7d85` |
| Commit of the branch (live run 1) | `56d74b9e09380951f6f82a90bb89000878cd86a6`. Its parent is the commit of `dev` above |
| Endpoint image | `ghcr.io/inferstep/atlas-proxy:sha-949be32`, `ghcr.io/inferstep/atlas-proxy@sha256:17d54e1cedf176db1625cc47b745877e41964f6daf3d4a6e3823b70fd2886d69` |
| Engine image | `ghcr.io/inferstep/atlas-llama:sha-949be32`, `ghcr.io/inferstep/atlas-llama@sha256:a49c17877f3cd8be11fb8a5513f367f1425323bdb8c4c5a93bff7496ded96535` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,860,000 bytes) |
| Model SHA-256 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Graphics card | NVIDIA GeForce RTX 5060 Ti, in a booking for each run |
| Start of the reproduction | 2026-12-13T14:43:27Z |
| Start of live run 1 | 2026-12-13T15:54:17Z |

The registry has no engine image with the tag `sha-949be32`. The server had the image with this digest from the
nightly build, and the registry served the same digest as `atlas-llama:dev` at that time. The tag `sha-949be32` was a
local tag for that image.

The correction changes only the Python command `atlas record`. The endpoint image is the same in the two runs.

## Containers

The install started two containers. The command of step 8 gave these lines in the two runs:

```text
gf847-atlas-endpoint-1 atlas-endpoint ghcr.io/inferstep/atlas-proxy:sha-949be32 running healthy
gf847-llama-server-1 llama-server ghcr.io/inferstep/atlas-llama:sha-949be32 running healthy
```

`atlas-endpoint` is the service of the Compose profile `endpoint`. `llama-server` is the engine with the model file.

No optional client ran. The server had no container of the 3.x `atlas-proxy` service. No terminal interface and no
editor extension ran. In the reproduction, `docker ps` showed one more container, the grader of a different task. In
live run 1, `docker ps` showed only the two containers of the install:

```text
gf847-atlas-endpoint-1 ghcr.io/inferstep/atlas-proxy:sha-949be32
gf847-llama-server-1 ghcr.io/inferstep/atlas-llama:sha-949be32
```

## The reproduction

The installed command was `<install>/venv/bin/atlas`.

| Command | Exit status |
|---|---|
| `atlas serve --detach` | 0 |
| `atlas doctor` | 0 |
| `atlas chat` with one prompt | 0 |
| `atlas doctor --live --no-color` | 1 |
| `atlas doctor --live --json` | 1 |
| `atlas record` | 1 |
| `atlas record --json` | 1 |
| `atlas record --turn <turn_id>` | 1 |
| `atlas record --turn <turn_id> --json` | 1 |

`atlas doctor` gave 11 passed checks. `atlas chat` gave this answer:

```text
The word "violet" was written to `color.txt`, and reading the file returned "violet".
```

`atlas doctor --live --no-color` gave this text:

```text
ATLAS doctor — live check of the endpoint at http://localhost:18090

  [OK]   live_connection                   GET /version gives format version 1, which atlas record reads.
  [OK]   live_key                          The endpoint accepted the client key.
  [OK]   live_reply                        The model replied: I wrote the file "test.txt" with the content "Hello, World!" and then success...
  [OK]   live_tool_calls                   write_file, then read_file on 'test.txt'.
  [OK]   live_tool_results                 write_file gave {"written": true}, and read_file returned the same text.
  [FAIL] live_record                       There are no saved sessions in <home>/.local/share/atlas/sessions. The doctor waited 10 s.
  [SKIP] live_stages                       Skipped, because live_record failed.
  [SKIP] live_verifier                     Skipped, because live_record failed.

  5 passed, 1 failed, 2 skipped
```

Each of the four `atlas record` commands gave this error text:

```text
atlas record: There are no saved sessions in <home>/.local/share/atlas/sessions.
```

The endpoint did save the turns. Live run 1 used the same volume, and its `atlas record` output shows the turn
`chatcmpl-XY6VBN4U3IRKJ6UFMQFGB2M67M`. That is the turn of step 5 of the reproduction.

## Live run 1

The installed command was `<install>/venv/bin/atlas`. The install had the commit of the branch.

| Command | Exit status | Failed step |
|---|---|---|
| `atlas serve --detach` | 0 | none |
| `atlas doctor` | 0 | none |
| `atlas chat` with one prompt | 0 | none |
| `atlas doctor --live --no-color` | 0 | none |
| `atlas doctor --live --json` | 0 | none |
| `atlas record` | 0 | none |
| `atlas record --json` | 0 | none |
| `atlas record --turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA` | 0 | none |
| `atlas record --turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA --json` | 0 | none |

No more live run was necessary.

### `atlas serve --detach` and `atlas doctor`

```text
ATLAS is ready.

Base URL:      http://127.0.0.1:18090/v1
API key file:  <install>/checkout/secrets/endpoint-key
Model:         gemma-4-12b-it-Q4_K_M
Context limit: 32768 tokens

To connect a coding client, run `atlas connect <client>`.
```

```text
ATLAS doctor — checking install health (root: <install>/checkout)

  [OK]   docker                            daemon reachable (v29.4.1)
  [OK]   compose                           v5.1.3
  [OK]   arch                              x86_64
  [OK]   gpu                               [nvidia] 1 GPU(s): NVIDIA GeForce RTX 5060 Ti
  [OK]   container/llama-server            running
  [OK]   container/atlas-endpoint          running
  [OK]   health/llama                      ok
  [OK]   endpoint_ready                    GET http://127.0.0.1:18090/ready gave HTTP 200.
  [OK]   endpoint_key                      The endpoint accepts the key in <install>/checkout/secrets/endpoint-key.
  [OK]   model_file                        gemma-4-12b-it-Q4_K_M.gguf (6.6 GB)
  [OK]   image_skew                        all atlas-* images on tag :sha-949be32

  11 passed
  ATLAS install is healthy.
```

### `atlas chat`

The prompt was "Write the word violet to the file color.txt, then read the file." The command gave this answer:

```text
I have written "violet" to `color.txt` and confirmed its content by reading the file back.
```

### `atlas doctor --live`

The text output:

```text
ATLAS doctor — live check of the endpoint at http://localhost:18090

  [OK]   live_connection                   GET /version gives format version 1, which atlas record reads.
  [OK]   live_key                          The endpoint accepted the client key.
  [OK]   live_reply                        The model replied: I have written the file `test.txt` with the content "Hello, this is a test fi...
  [OK]   live_tool_calls                   write_file, then read_file on 'test.txt'.
  [OK]   live_tool_results                 write_file gave {"written": true}, and read_file returned the same text.
  [OK]   live_record                       The endpoint saved turn chatcmpl-R3FX57SJ6QQWQORMRVJL6S7IKB.
  [OK]   live_stages                       The turn outcome is not_verified, after 6 stage events.
        stage           session_wait  acquired, 1991 ms
        request         request       complete, 13910 ms
        stage           session_wait  acquired, 181 ms
        request         request       complete, 2235 ms
        stage           session_wait  acquired, 278 ms
        request         request       complete, 7482 ms
  [SKIP] live_verifier                     The saved turn has no verifier score.

  7 passed, 1 skipped
```

The JSON output. The line breaks are different from the output, and the field `turn` is not repeated:

```json
{"summary": {"pass": 7, "warn": 0, "fail": 0, "skip": 1},
 "checks": [
  {"name": "live_connection", "status": "pass", "message": "GET /version gives format version 1, which atlas record reads.", "detail": null},
  {"name": "live_key", "status": "pass", "message": "The endpoint accepted the client key.", "detail": null},
  {"name": "live_reply", "status": "pass", "message": "The model replied: I have successfully written the file `test.txt` with the content \"Hello, Worl...", "detail": null},
  {"name": "live_tool_calls", "status": "pass", "message": "write_file, then read_file on 'test.txt'.", "detail": null},
  {"name": "live_tool_results", "status": "pass", "message": "write_file gave {\"written\": true}, and read_file returned the same text.", "detail": null},
  {"name": "live_record", "status": "pass", "message": "The endpoint saved turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA.", "detail": null},
  {"name": "live_stages", "status": "pass", "message": "The turn outcome is not_verified, after 6 stage events.", "detail": "  stage           session_wait  acquired, 2353 ms\n  request         request       complete, 7199 ms\n  stage           session_wait  acquired, 6 ms\n  request         request       complete, 3623 ms\n  stage           session_wait  acquired, 7 ms\n  request         request       complete, 2232 ms"},
  {"name": "live_verifier", "status": "skip", "message": "The saved turn has no verifier score.", "detail": null}
 ],
 "turn_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA",
 "messages": [
  {"role": "user", "content": "Write a file, then read it."},
  {"role": "assistant", "content": "", "reasoning_content": "The user wants me to write a file and then read it back.\nI should first use the `write_file` tool to create a file, and then use the `read_file` tool to read that same file.\n\n1. **Write a file**: Choose a filename (e.g., `test.txt`) and some content (e.g., \"Hello, World!\").\n2. **Read the file**: Use the same filename (`test.txt`) to read the content.", "tool_calls": [{"type": "function", "function": {"name": "write_file", "arguments": "{\"content\":\"Hello, World!\",\"path\":\"test.txt\"}"}, "id": "YeN4XZjeQd07h89f5MwV1NEJYsHcrT1k"}]},
  {"role": "tool", "tool_call_id": "YeN4XZjeQd07h89f5MwV1NEJYsHcrT1k", "content": "{\"written\": true}"},
  {"role": "assistant", "content": "", "reasoning_content": "Now that I have written the file, I will read it.\n", "tool_calls": [{"type": "function", "function": {"name": "read_file", "arguments": "{\"path\":\"test.txt\"}"}, "id": "wOTBwGQEGKn3O3Y6WOoPFmxGjidmG0zX"}]},
  {"role": "tool", "tool_call_id": "wOTBwGQEGKn3O3Y6WOoPFmxGjidmG0zX", "content": "{\"content\": \"Hello, World!\"}"},
  {"role": "assistant", "content": "I have successfully written the file `test.txt` with the content \"Hello, World!\" and then read it back, which returned the same content.", "reasoning_content": "I have successfully written the file and read it back. I should inform the user.\n"}
 ],
 "turn": (the same object as in the JSON output of `atlas record --turn` below)}
```

The seven steps `live_connection`, `live_key`, `live_reply`, `live_tool_calls`, `live_tool_results`, `live_record` and
`live_stages` are at `pass` in the two outputs. `live_verifier` is at `skip` with the text "The saved turn has no
verifier score.", because `dev` has no active verifier
([#1152](https://github.com/inferstep/ATLAS/issues/1152)). This report claims no scored turn.

Each `atlas doctor --live` command makes a turn of its own. The text output shows the turn of step 4. The JSON output
shows the turn of step 5.

### `atlas record`

`atlas record` showed the four turns of one session: the two doctor turns of the reproduction and the two doctor turns
of this run. That is the session that saved a turn last. `atlas record --json` gave the same four turns.

`atlas record --turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA` gave this text:

```text
Turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA (task-1, level 1): not_verified, 20.144 s, 921 prompt and 223 completion tokens
  stage           session_wait  acquired, 2353 ms
  candidate       generation    c1, no score
  gate            form          pass, c1
  request         request       complete, 7199 ms
  stage           session_wait  acquired, 6 ms
  candidate       generation    c1, no score
  gate            form          pass, c1
  request         request       complete, 3623 ms
  stage           session_wait  acquired, 7 ms
  candidate       generation    c1, no score
  gate            form          pass, c1
  request         request       complete, 2232 ms
```

`atlas record --turn chatcmpl-243HWV43FB7VPFARPMLFBTMSKA --json` gave this output. The line breaks are different from the output:

```json
[{"format_version": 1, "session_id": "84c3662617a5870f5e696b58df100d09debeff1a434b9bfa81f81c24cf0d0ab6", "task_id": "task-1", "turn_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA", "level": 1, "span": {"id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA/turn", "parent_id": "task-1", "started_at": 1797177524.950415, "ended_at": 1797177545.0940945}, "events": [
  {"event_id": "evt_16307166", "timestamp": 1797177527.3035471, "type": "stage_end", "stage": "session_wait", "payload": {"outcome": "acquired", "record_type": "stage", "span": {"ended_at": 1797177527.3035471, "id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA/session_wait", "parent_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA", "started_at": 1797177524.9504275}}, "duration_ms": 2353},
  {"event_id": "evt_5f59d699", "timestamp": 1797177530.3353949, "type": "metric", "stage": "generation", "payload": {"candidate_id": "c1", "record_type": "candidate"}},
  {"event_id": "evt_ab175e79", "timestamp": 1797177530.3354278, "type": "metric", "stage": "form", "payload": {"candidate_id": "c1", "decision": "pass", "gate": "form", "record_type": "gate"}},
  {"event_id": "evt_f8bfae9b", "timestamp": 1797177532.149469, "type": "stage_end", "stage": "request", "payload": {"outcome": "complete", "record_type": "request", "span": {"id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA", "parent_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA/turn", "started_at": 1797177524.950415, "ended_at": 1797177532.149469}}, "duration_ms": 7199},
  {"event_id": "evt_dab0d0ec", "timestamp": 1797177538.7747061, "type": "stage_end", "stage": "session_wait", "payload": {"outcome": "acquired", "record_type": "stage", "span": {"ended_at": 1797177538.7747061, "id": "chatcmpl-MNYV7E2SPAF7GNMMNEKJWCBMUG/session_wait", "parent_id": "chatcmpl-MNYV7E2SPAF7GNMMNEKJWCBMUG", "started_at": 1797177538.7689247}}, "duration_ms": 5},
  {"event_id": "evt_4dd56a3a", "timestamp": 1797177539.6858025, "type": "metric", "stage": "generation", "payload": {"candidate_id": "c1", "record_type": "candidate"}},
  {"event_id": "evt_1bf0f3df", "timestamp": 1797177539.6858249, "type": "metric", "stage": "form", "payload": {"candidate_id": "c1", "decision": "pass", "gate": "form", "record_type": "gate"}},
  {"event_id": "evt_4f2f4596", "timestamp": 1797177542.3918238, "type": "stage_end", "stage": "request", "payload": {"outcome": "complete", "record_type": "request", "span": {"id": "chatcmpl-MNYV7E2SPAF7GNMMNEKJWCBMUG", "parent_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA/turn", "started_at": 1797177538.768914, "ended_at": 1797177542.3918238}}, "duration_ms": 3622},
  {"event_id": "evt_889bcf64", "timestamp": 1797177542.8683815, "type": "stage_end", "stage": "session_wait", "payload": {"outcome": "acquired", "record_type": "stage", "span": {"ended_at": 1797177542.8683815, "id": "chatcmpl-GVRNN3I2QKM6C7ZNRL2M2DCZQE/session_wait", "parent_id": "chatcmpl-GVRNN3I2QKM6C7ZNRL2M2DCZQE", "started_at": 1797177542.8618104}}, "duration_ms": 6},
  {"event_id": "evt_170faf18", "timestamp": 1797177544.1904528, "type": "metric", "stage": "generation", "payload": {"candidate_id": "c1", "record_type": "candidate"}},
  {"event_id": "evt_83bbde4e", "timestamp": 1797177544.1904576, "type": "metric", "stage": "form", "payload": {"candidate_id": "c1", "decision": "pass", "gate": "form", "record_type": "gate"}},
  {"event_id": "evt_1bbaf22c", "timestamp": 1797177545.0940945, "type": "stage_end", "stage": "request", "payload": {"outcome": "complete", "record_type": "request", "span": {"id": "chatcmpl-GVRNN3I2QKM6C7ZNRL2M2DCZQE", "parent_id": "chatcmpl-243HWV43FB7VPFARPMLFBTMSKA/turn", "started_at": 1797177542.8618, "ended_at": 1797177545.0940945}}, "duration_ms": 2232}
 ], "summary": {"outcome": "not_verified", "prompt_tokens": 921, "completion_tokens": 223}}]
```

## Comparison of the two commands

- The `turn_id` is `chatcmpl-243HWV43FB7VPFARPMLFBTMSKA` in the JSON output of `atlas doctor --live` and in the two outputs of
  `atlas record --turn`.
- A program compared the field `turn` of the doctor output with the JSON output of `atlas record --turn`. They are
  equal.
- The stage names and the outcomes are the same in the doctor output and in the record output: three times
  `session_wait` with `acquired`, then `request` with `complete`. The turn outcome is `not_verified` in each output.
- The record output also shows the candidate and the gate of each request. The doctor shows only the stage events.
- Observation: two times in the text output are 1 ms more than `duration_ms` in the JSON output (6 ms and 5 ms,
  3623 ms and 3622 ms). The cause was not examined.

## Limits

- This is one install on one server with one model file. It is not a benchmark.
- The model file is the early upload of this model. [registered-artifacts.md](registered-artifacts.md) names the
  replacement file.
- `atlas record` reads the container only while the endpoint container runs. With a stopped container, the command
  reads the home folder.
- The turns have no verifier score. This run does not show the step `live_verifier` at `pass`.
- The test of the install in `tests/infrastructure/test_pipeline_connections.py` ran on the development server with
  the fake engine of that test, not with the real model: 5 tests passed.
