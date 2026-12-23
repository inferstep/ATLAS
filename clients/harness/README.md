# The harness of the editor extensions

`atlas-harness` runs one task for an editor extension, and then it ends. It sends the requests to the ATLAS
endpoint, runs the file tools in the workspace and asks the user for permission. The extension starts the
program, shows its events and sends the answers of the user.

The chat of the [VS Code extension](../extensions/vscode/README.md) and of the
[JetBrains extension](../extensions/jetbrains/README.md) uses this program.
[ADR 0029](../../docs/adr/0029-the-harness-of-an-extension.md) gives the reasons for this form.

Test it with `go test -race ./...`. It uses only the standard library of Go. It opens no port.

## Platforms

This command builds the program for the six platforms and prints the SHA-256 of each program:

```bash
bash clients/harness/build-programs.sh <folder>
```

| Target | Platform | Program |
|---|---|---|
| `linux-x64` | Linux, x64 | `<folder>/linux-x64/atlas-harness` |
| `linux-arm64` | Linux, arm64 | `<folder>/linux-arm64/atlas-harness` |
| `darwin-x64` | macOS, Intel | `<folder>/darwin-x64/atlas-harness` |
| `darwin-arm64` | macOS, Apple silicon | `<folder>/darwin-arm64/atlas-harness` |
| `win32-x64` | Windows, x64 | `<folder>/win32-x64/atlas-harness.exe` |
| `win32-arm64` | Windows, arm64 | `<folder>/win32-arm64/atlas-harness.exe` |

The packages of both extensions use this script. The same source files give the same SHA-256 on each run.
The workflow `harness-programs.yml` runs the tests on all six platforms when a file of this folder changes.
It also starts the program there.

## Start

| Variable | Value |
|---|---|
| `ATLAS_PROXY_URL` | The address of the endpoint, without `/v1`, for example `http://127.0.0.1:8090` |
| `ATLAS_API_KEY` | The API key of the endpoint |

Both variables are necessary. The program takes no arguments, because other users of the computer can read
the arguments of a program. The program itself puts the key in no event by itself.
When the model reads a file that holds the key, the `content` of a read shows `[key]` in place of the key.
The model gets the exact text, because a marker could get into a file that the model writes.
The key can still show in `before`, in the arguments of a call and in the text or the thinking of the model.

## Input

The program reads JSON lines from the standard input. The first line is the task:

| Field | Value |
|---|---|
| `message` | The text of the user |
| `working_dir` | The absolute path of the workspace |
| `mode` | `default`, `accept-edits` or `yolo`. Another value acts as `default`. The mode stays the same until the task ends |
| `session_allowed_tools` | The names of the tools that the user allowed for the session. Optional |
| `history` | The earlier messages, as `{"role": ..., "content": ...}` with plain text. Optional |

Each later line is the answer to a permission request:

| Field | Value |
|---|---|
| `tool_call_id` | The `tool_call_id` of the request. The program drops an answer with a different ID |
| `decision` | `allow` permits the call. Each other value denies it |
| `scope` | `session` permits the tool for the rest of the task. Each other value permits one call |

The program ignores each other field. An answer line that the program cannot read, for example
invalid JSON or a `decision` that is not text, ends the task in the same way as a closed input.
Keep the input open while the task runs. When the input closes, the program stops the request,
changes no more files and ends.

## Events

The program writes JSON lines to the standard output. Each line is `{"type": ..., "data": {...}}`.

| Type | Data |
|---|---|
| `text` | `content`: a piece of the answer |
| `reasoning_token` | `text`: a piece of the thinking |
| `tool_call` | `name`, `args`, and `turn`, the number of the request in the task |
| `permission_request` | `tool_name`, `args`, `message`, `tool_call_id`. A deletion also has `one_time_only`, which is true, and `canonical_path`, the absolute path |
| `permission_denied` | `tool`. A failed `tool_result` follows |
| `tool_result` | `tool` and `success`. A call that succeeded has `data`, and a call that failed has `error` |
| `error` | `error`: why the task failed |
| `done` | `status`, `summary`, which is always empty, and sometimes `reason` |

The last event is always one `done` event. The program always ends with the exit status 0. The status in `done`
tells the result:

| Status | Meaning |
|---|---|
| `completed` | The model gave a reply with no tool call |
| `incomplete` | A reply reached the token limit, or the task reached the limit of requests. `reason` tells which |
| `failed` | An `error` event came before |
| `stopped` | The input closed, or the program could not read an answer line |

## Tools

Each path is relative to the workspace. An absolute path fails.

| Tool | Arguments | `data` of the result |
|---|---|---|
| `list_files` | `path`, one folder. The default is the workspace | `entries`, each with `name` and `type` (`dir` or `file`) |
| `read_file` | `path` | `content` |
| `write_file` | `path`, `content` | `summary`, `before` |
| `edit_file` | `path`, `old_str`, `new_str`, `replace_all` | `summary`, `before` |
| `delete_file` | `path`, one file | `summary` |

- No tool reads or changes a file outside the workspace.
- A write, an edit and a deletion fail, in each mode, for a path that goes through a symlink and for a path with
  a part named `.git` or `git~1`.
- An edit fails when `old_str` is absent. It also fails when `old_str` occurs more than once and `replace_all` is
  not true.
- A file that exists keeps its mode.
- `before` is the exact text of the file before the change. For a new file, it is an empty text. It is absent when the
  old file is larger than `maxBeforeBytes`, is not valid UTF-8 or cannot be read. The change still occurs then.
  Only the event holds `before`. The model does not get it.

There is no tool that runs a command. A command can change each file of the user, so the rules above cannot
hold for it. Such a tool needs its own security decision.

## Limits

| Constant | Limit |
|---|---|
| `maxRequests` | 50 requests in one task |
| `maxReadBytes` | `read_file` gives the first 65,536 bytes of a file. The model cannot read the rest |
| `maxListEntries` | `list_files` gives the first 500 entries of a folder |
| `maxBeforeBytes` | `write_file` and `edit_file` give the old text of a file of at most 1,048,576 bytes |
| `maxStreamLine` | 16 MiB for one line of a streamed reply. A longer line is an error |
| `maxErrorBody` | The program reads the first 65,536 bytes of an error reply |

When a tool cuts its result, the text tells this to the model.

## Permission

This table shows when the program asks the user before a tool runs.

| Tool | `default` | `accept-edits` | `yolo` |
|---|---|---|---|
| `list_files`, `read_file` | No | No | No |
| `write_file`, `edit_file` | Yes | No | No |
| `delete_file` | Yes, each time | Yes, each time | No |

A permission for the session covers `write_file` or `edit_file`. It never covers a deletion.
