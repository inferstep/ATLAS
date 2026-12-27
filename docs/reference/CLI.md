# ATLAS CLI Guide

The `atlas` command sets up, checks and operates the ATLAS endpoint. With no
arguments, it prints the state of the endpoint and the command list, and exits 0.
It needs no terminal and starts no other program.

The terminal interface, `atlas-tui`, is a separate client of the endpoint.
You build it and start it yourself ([The terminal interface](#the-terminal-interface)).

---

## Bare `atlas`

```bash
atlas
```

`atlas` sends one GET request to `/ready` of the endpoint at `ATLAS_PROXY_URL`
(default `http://localhost:8090`). It sends no key, waits 3 seconds at most and
does not try again. The first line gives the endpoint address and its state:

| State | Meaning |
|---|---|
| `ready` | The endpoint answered `/ready` with HTTP 200. |
| `not ready (HTTP <code>)` | The endpoint answered with another status, such as 503. |
| `not reachable` | The endpoint gave no HTTP answer in 3 seconds: the port is closed, the address is wrong or the service hangs. |

When the state is not `ready`, the next line tells you to run `atlas doctor`.
The command list comes after it. The exit status is 0 in each case, with a
terminal, with a pipe and with no input.

## The ATLAS checkout

A folder is an ATLAS checkout when it holds these two paths:

- the file `docker-compose.yml`
- the folder `services/proxy`

`atlas compose`, `doctor`, `tier fit`, `model`, `onboard`, `upgrade`, `rollback`, `diagnostics` and `config` find the checkout automatically.
The bare `atlas` command and the default service token use the same checkout. The search has two steps:

1. The checkout that holds the installed `atlas` package. An editable install (`pip install -e .`) always uses its own checkout, and `ATLAS_ROOT` cannot change it.
2. The checkout that `ATLAS_ROOT` names. Use it when the package is installed outside a checkout.

```bash
export ATLAS_ROOT="$HOME/ATLAS"
atlas compose ps
```

Set `ATLAS_ROOT` in the shell to the absolute path of the checkout. ATLAS does not search the parent folders of this path, and a value in `.env` has no effect.
The working folder has no effect on this search. If both steps find no checkout, a command that needs one stops with exit status 1.
`atlas --help`, `atlas --version`, the bare `atlas` command and commands with an explicit file still work.

`atlas init`, `key`, `serve` and `connect` do not use this search. Run them in the checkout or in a folder below it.
`atlas record` also uses the working folder. Outside a checkout, it reads the saved turns in your home folder.

## The terminal interface

`atlas-tui` is an optional debug tool for the endpoint. It shows the stages
and the events that the endpoint publishes on `/events`. It can send one
raw request to the model, and one test message with `/chat`
([Send a test message in the terminal interface](#send-a-test-message-in-the-terminal-interface)).
For work with the model, connect a coding client with `atlas connect`
([Connect a coding client](#connect-a-coding-client)).

The installers do not build `atlas-tui`. To build it and start it by hand:

1. Install Go 1.26.12 or later. An older Go fetches the version that
   `clients/tui/go.mod` needs.
2. Build the binary in the ATLAS checkout:

   ```bash
   cd clients/tui
   go build -o ~/.local/bin/atlas-tui .
   ```

3. Start it with the client key of the endpoint:

   ```bash
   ATLAS_API_KEY="$(atlas key)" atlas-tui
   ```

When `ATLAS_API_KEY` is not set, `atlas-tui` prints one line with the command
of step 3 and exits with status 2. It sends the key in the `Authorization`
header of each request. It does not show the key and does not write it to the
debug log.

`atlas-tui` connects to `ATLAS_PROXY_URL`, or to `http://localhost:8090` when
that variable is not set. It sends requests only to `/events`, `/v1/models`
and `/v1/chat/completions`.

```bash
atlas-tui --proxy http://other-host:8090  # use another endpoint
atlas-tui --log /tmp/atlas-tui.log        # write a debug log
atlas-tui --mouse off                     # start with mouse capture off
atlas-tui --demo short                    # start the raw demo directly
                                          # (short|medium|long), same as /demo
```

### Read the saved turns in the terminal interface

Type `/record` in `atlas-tui` to see the saved turns of the session that saved
a turn last. Type `/record SESSION` to see the turns of one session. The notes
pane shows the same data as `atlas record`
([Read the saved turns](#read-the-saved-turns)): a head line for each turn and
a line for each stage, candidate, verifier score, gate, repair and checked fact.

`/record` runs the installed `atlas record --json`, so the `atlas` command must
be on `PATH`. `atlas-tui` does not read the sessions folder itself. When
`atlas` is not on `PATH`, the notes pane tells you to install it. When
`atlas record` fails, the notes pane shows its error line. `/record` waits at
most 10 seconds for an answer.

Type `/hide all` to give the notes pane the full screen. PgUp and PgDn then
scroll it.

### Send a test message in the terminal interface

Type `/chat MESSAGE` in `atlas-tui` to send MESSAGE to the test chat of the
endpoint that the screen shows. `/chat` runs the installed `atlas chat --json`
([Test the Chat Completions endpoint](#test-the-chat-completions-endpoint)) with `ATLAS_PROXY_URL` set to
that endpoint, so the `atlas` command must be on `PATH`. The message goes to
its standard input. While the chat runs, the pipeline and events panes show
its events. Then the notes pane shows the message, each tool call and tool
result, the reply, and the saved turn of the chat with the same lines as
`/record`. `/chat` gets the saved turn from `atlas record --json --turn=ID`.

`/chat` waits at most 10 minutes for `atlas chat`. The endpoint saves the turn
after it sends the reply, so `/chat` then tries `atlas record` again for at
most 10 seconds. When `atlas chat` fails, the notes pane shows its error line
and no turn.

`/record` and `/chat` read the saved turns of this computer. When you start
`atlas-tui` with `--proxy` to an endpoint on another host, that host saves
the turn, and `/chat` shows the reply and a line that the turn is not saved.

### Sessions of an earlier version

An earlier `atlas-tui` was a chat client of the 3.x agent loop. It saved each
chat session as a JSON file in `~/.cache/atlas-tui/sessions/` on Linux and in
`~/Library/Caches/atlas-tui/sessions/` on macOS. This version does not read
these files and does not delete them. The `--continue` and `--resume` flags
are gone. To remove the old sessions, delete the folder.

The `atlas` subcommands:

| Subcommand | Purpose |
|---|---|
| `atlas init` | Checks hardware, selects a model and writes the settings and keys. |
| `atlas serve [--detach] [--json]` | Starts the endpoint, waits until it is ready and prints the data that a coding client needs (see [Start the endpoint](#start-the-endpoint)). |
| `atlas key` | Shows the endpoint client key. Use `atlas key --new` to replace it. |
| `atlas connect <client>` | Prints the ATLAS entry for the configuration file of a coding client. `--write` puts it into the file. |
| `atlas tier` | Hardware probe + tier classification (NVIDIA / AMD / Apple Silicon detection). `atlas tier list` shows the full tier table; `atlas tier fit` sizes the runtime (context / KV type / ubatch) for the configured model + GPU (see below). |
| `atlas chat [--json] [message]` | Send a test message. The client runs three file tools in a temporary directory. |
| `atlas record [SESSION] [--turn TURN_ID] [--json]` | Show the saved turns of an endpoint session (see [Read the saved turns](#read-the-saved-turns)). |
| `atlas doctor` | Install diagnostic. The checks depend on the install (see [Check the install](#check-the-install)). Prints each result as it completes; `--json` buffers into one machine-readable document. `--live` does only one test chat against the endpoint (see [Test the Chat Completions endpoint](#test-the-chat-completions-endpoint)). |
| `atlas model list \| recommend \| install \| verify \| remove` | Model registry operations. `recommend` names the best registry model for this hardware; `install --url <hf>` fetches an **unregistered** model (drop-in / BYO). |
| `atlas onboard` | Guided drop-in for a new model: arch check and rebuild gate (see below). |
| `atlas compose <args...>` | `docker compose` passthrough with ATLAS's compose file set (base file + the backend overlay resolved from `ATLAS_BACKEND`). E.g. `atlas compose ps`, `atlas compose logs -f atlas-endpoint`. |
| `atlas upgrade [--to TAG] [--dry-run] [--skip-smoke] [--yes]` | Staged upgrade: records a restore point (current tag + image digests + `.env` backup), stages the target images, starts them, waits for readiness, runs a quick-doctor smoke check, and finalizes. **Any failure automatically restores the previous release.** An upgrade from 3.1.x is different: a failure puts `.env` back and starts no service (see OPERATIONS.md § An upgrade from 3.1.x). Default target is `latest`. `--dry-run` previews the plan without applying. Cosign signature verification of the target images is best-effort: it is skipped when `cosign` isn't installed or `ATLAS_UPGRADE_SKIP_VERIFY=1` is set, and a signature that fails verification aborts the upgrade and restores the previous release. |
| `atlas diagnostics collect [--output FILE] [--log-lines N]` | Write a shareable JSON diagnostic bundle: versions, platform, filtered config (secret-ish values masked, service token dropped), per-service health and addresses (private-value-filtered) plus endpoint readiness, `docker compose images` output, recent logs (private-value-filtered), and the doctor report. Source code is excluded; safe to attach to an issue after review. |
| `atlas config validate \| migrate [.env] [--dry-run]` | Typed `.env` validation (type/range/enum checks, unknown-key + deprecated-key warnings) so misconfiguration fails before startup; `migrate` forward-migrates to the current config schema version (drops deprecated keys, stamps `ATLAS_CONFIG_SCHEMA_VERSION`, backs up `.env.bak`). `migrate --dry-run` previews the changes without writing. |
| `atlas rollback [--to TAG] [--yes]` | Return the deployment to a working release. With no argument, restores the last upgrade's previous release from the recorded restore point; `--to <tag>` points at a specific immutable tag. Either way the target images' signatures are verified first, as `atlas upgrade` does. See OPERATIONS.md § Rolling back. |

`atlas --help` (or `-h`) prints the subcommand list. `atlas --version` (or `-V`) prints the CLI version. An unknown subcommand prints the same usage to stderr and exits 2.

---

## Test the Chat Completions endpoint

Set `ATLAS_PROXY_URL` to the endpoint address, such as `http://localhost:8090`.
Set `ATLAS_MODEL_NAME` to the model identifier.
The chat reads the client key from `ATLAS_API_KEY` or from the installed `atlas key` command.

```bash
atlas chat "Write a file, then read it."
printf '%s\n' "List the temporary directory." | atlas chat --json
```

The text output shows the final reply. The JSON output includes the reply and the messages, with each tool call and result.
The JSON output also gives `turn_id`: the request ID of the first reply.
Give this value to `atlas record --turn` to show the saved turn of the chat.
The client removes its temporary directory when the exchange ends.

### Check the endpoint with one live chat

`atlas doctor --live` sends the task "Write a file, then read it." with the same client as `atlas chat`.
It uses the same endpoint address, model and client key.
Then it reads the saved turn of that chat, as `atlas record` does.
It does not do the other doctor checks, so you cannot use it with `--quick`.

```bash
atlas doctor --live
atlas doctor --live --json
```

The doctor shows these steps in this order. Each step has the status pass, fail or skip, and a message.

| Step | It passes when |
|---|---|
| `live_connection` | `GET /version` gives format version 1, the version that `atlas record` reads. |
| `live_key` | The endpoint accepts the client key on the first request. |
| `live_reply` | The model gives a final reply. The message shows the start of the reply. |
| `live_tool_calls` | The model calls `write_file`, then `read_file` on the same path. |
| `live_tool_results` | The write gives `{"written": true}`, and the read gives the same text. |
| `live_record` | The endpoint saved the turn with the request ID of the first reply. The doctor waits up to 10 s for it. |
| `live_stages` | The saved turn has a stage event, and the turn outcome is `successful` or `not_verified`. The doctor shows each stage event as `atlas record` does. |
| `live_verifier` | The saved turn has a verifier score. The message shows each score. |

A saved turn with no verifier score shows `live_verifier` as skip, with the message "The saved turn has no verifier score."
When a step fails, each later step that needs its result is skip, and the message names the failed step.
Each request has a time limit of 120 s. When the endpoint sends no answer within the limit, the step fails.

The doctor exits with 1 when a step fails, and with 0 when no step fails.
The JSON output has `summary` and `checks`, as for the other doctor checks.
It also has `turn_id`, `messages` (in the order that the client sent and received them) and `turn` (the saved turn, or `null`).
The output never shows the client key.

## Read the saved turns

When the session store is on, the endpoint saves each finished turn in `~/.local/share/atlas/sessions/<session>/record`.
`atlas record` reads these files. It finds the home folder from `HOME`.

An install that `atlas serve` started saves its turns in the Docker volume of the endpoint container, not in your home folder.
Run `atlas record` from the installation folder while the endpoint runs.
The command then copies the saved turns out of the container into a temporary folder and reads the copy.
It removes the copy when it ends, so a message about a damaged record names a file that is no longer there.
With no running endpoint container, or outside an install, the command reads the home folder.

```bash
atlas record                         # the session that saved a turn last
atlas record 3f9a…                   # all turns of one session folder
atlas record --turn <turn_id>        # one turn, from any session
atlas record --turn <turn_id> --json
```

With `--turn` and no session, the command skips a session that it cannot read. When no session has the turn, the command names the session that it could not read.

The text output gives one block for each turn: the turn ID, the task, the level, the outcome, the duration and the tokens.
Below it, each line is one saved event in its saved order: the record type, the stage and the details.
A candidate without a verifier score shows "no score".
The JSON output is an array of the saved turns, unchanged. With `--turn`, the array holds one turn.

The command refuses a damaged record. It prints the file and the line number on stderr and exits 1.
It does not print the content of the line.

---

## Layout

```
┌──────────────────────────────────────────────────────────────────┐
│ ATLAS TUI                  <endpoint URL> · events: <state>      │
├──────────────────────────────────────────────────────────────────┤
│ Pipeline   the stages of the endpoint, from /events              │
├──────────────────────────────────────────────────────────────────┤
│ Notes      the answers to your commands                          │
├──────────────────────────────────────────────────────────────────┤
│ Events     one line for each event from /events                  │
├──────────────────────────────────────────────────────────────────┤
│ Command    / command · ? help                                    │
└──────────────────────────────────────────────────────────────────┘
```

The header shows the state of the event stream: `connecting`, `connected`,
or the reason why the stream stopped. When the stream stops, `atlas-tui`
connects again after a short wait. `/hide` and `/show` hide and show the
**Pipeline** and **Events** panes.

The **Events** pane gets most of the free rows. The **Notes** pane grows
with its text, up to a third of those rows.

The command box takes only commands. When you type text that is not a
command, the Notes pane tells you to connect a coding client with
`atlas connect`.

---

## Keyboard shortcuts

| Key | Action |
|---|---|
| `Enter` | Run the command |
| `PgUp` / `PgDn` | Scroll the pane whose title shows `PgUp/PgDn` by 10 rows |
| `Tab` | Move `PgUp` / `PgDn` between the Events and the Notes panes |
| `Mouse wheel` | Scroll the pane under the pointer by 3 rows |
| `Ctrl+C` / `Ctrl+D` | Exit |

### Copying text from the TUI

Mouse capture is on by default. Drag-highlight inside a pane; on release,
the highlighted text goes to your clipboard and a toast
(`✓ copied N chars from <pane> pane`) shows in the header for about 2.5 s.
OSC52 covers SSH sessions.

If your terminal handles selection itself, you can also:

1. **Hold Shift (Linux/Windows) or Option (macOS)** while you drag.
2. **`/mouse off`** to turn capture off; wheel scroll stops and native
   terminal select returns. `/mouse on` turns it on again.

`/copy [N]` copies the last N lines of the Events pane (default 1).

---

## Slash commands

| Command | Description |
|---|---|
| `/help` (or `?`) | Show the commands and the keys in the Notes pane |
| `/hide <pane>` | Hide a pane: `pipeline`, `events` or `all` |
| `/show <pane>` | Show a pane: `pipeline`, `events` or `all` |
| `/copy [N]` | Copy the last N lines of the Events pane (default 1) to the clipboard: a native clipboard tool first (`wl-copy`/`xclip`/`xsel`/`pbcopy`), the OSC52 escape when there is none (covers SSH) |
| `/mouse on\|off` | Turn mouse capture on or off (off lets the terminal select text) |
| `/demo [short\|medium\|long]` | Leave the main screen for the raw demo (default `medium`). The demo reads the model name from `/v1/models`, sends one prompt to `/v1/chat/completions` and shows the reply in one pane. `PgUp`/`PgDn` and the mouse wheel scroll it; `q`, `Esc` or `Ctrl+C` exits. |
| `/record [SESSION]` | Show the saved turns of the newest session, or of SESSION, in the Notes pane (see [Read the saved turns in the terminal interface](#read-the-saved-turns-in-the-terminal-interface)). It runs `atlas record --json`, so the `atlas` command must be on `PATH`. It waits at most 10 s for an answer. |
| `/chat MESSAGE` | Send MESSAGE to the test chat, and show the reply and its saved turn in the Notes pane (see [Send a test message in the terminal interface](#send-a-test-message-in-the-terminal-interface)). It runs `atlas chat --json` and `atlas record --json`, so the `atlas` command must be on `PATH`. It waits at most 10 minutes for the reply and 10 s for the saved turn. |
| `/quit` (or `/exit`) | Exit |

---

## Panes

### Pipeline

A live table of the stages that the endpoint publishes on `/events`. Each
row shows an icon (⚙ running, ✓ done, ✗ failed), the stage name, its status,
its duration and a one-line detail.

### Notes

The answers to your commands: the help, the saved turns of `/record`, the
test chat of `/chat` with its saved turn, the answers of `/hide`, `/show`,
`/mouse` and `/demo`, an unknown command, and the note about `/chat` and
`atlas connect`. `/copy` shows its result in the header.

### Events

A compact log of the raw `/events` envelope stream: one line for each event
with its time, type, stage and a short summary. Use it to debug the
events of the endpoint.

---

## Debug log

When you give it a log path, the TUI writes each event that it receives to
an append-only log, so that you can read it later. The log is off by default.

```bash
atlas-tui --log ~/.cache/atlas-tui/debug.log
tail -f ~/.cache/atlas-tui/debug.log
```

Each line is a record with a full UTC ISO timestamp:
`2026-05-02T17:03:21.123Z category:subject {fields}`. The categories are
`user` (the text that you enter), `event` (each typed envelope), `conn`
(a disconnect of the event stream) and `mouse` (the press and the release of
a drag).

Set the path with `--log <path>` or `$ATLAS_TUI_LOG`. `ATLAS_TUI_LOG=off`
turns the log off.

---

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `ATLAS_TUI_LOG` | _(unset — logging off)_ | TUI debug log path; set `off` to disable. Also exposed as the `--log` flag. |
| `ATLAS_API_KEY` | _(unset)_ | The client key of the endpoint, which `atlas key` prints. `atlas-tui` does not start without it. |
| `ATLAS_TUI_STARTUP_NOTE` | _(unset)_ | The first note in the Notes pane at startup |
| `ATLAS_TUI_MOUSE` | `on` | Mouse capture at startup; `off` skips `WithMouseCellMotion` so native terminal select works without modifiers. Mid-session toggle via `/mouse on\|off`. Also exposed as the `--mouse` flag. |

This table lists only TUI-scoped variables. The proxy endpoint
(`ATLAS_PROXY_URL`) is documented in
[CONFIGURATION.md § 7](../guides/CONFIGURATION.md#7-python-cli); every variable that
affects the proxy and inference stack is in [CONFIGURATION.md](../guides/CONFIGURATION.md).

---

## Start the endpoint

Run `atlas serve` from the installation directory. By default, it starts two services with Docker Compose:
the engine (`llama-server`) and the endpoint (`atlas-endpoint`).
When the research setting `ATLAS_EVIDENCE_CHAIN` is `true` in `.env` or the shell environment, `atlas serve` also starts and stops `v3-service`.
It does not change `.env`. It also removes a container of a 3.x service, because such a container can hold the port of the endpoint.

When the endpoint is ready, the command prints the base URL, the client key, the model name and the context limit.
The context limit is the value that the endpoint serves in `GET /v1/models`.

| Output | What it shows |
|--------|---------------|
| On a terminal | The connection data with the client key. |
| Not on a terminal | The same data with the path of the key file in place of the key. |
| With `--json` | One JSON object with `base_url`, `key_file`, `model` and `context_limit`. It never holds the key. |

Without `--detach`, the command stays and shows one line on stderr for each client request.
Ctrl-C stops the started services. When the endpoint stops, the command says so and exits with code 1.

With `--detach`, the command returns when the endpoint is ready, and the services continue to run. To stop them, run:

```bash
atlas compose --profile endpoint stop llama-server atlas-endpoint
```

When `ATLAS_EVIDENCE_CHAIN=true`, add `v3-service` to the stop command:

```bash
atlas compose --profile endpoint stop llama-server atlas-endpoint v3-service
```

A request line shows the method, the path, the HTTP status, the duration in milliseconds and the request ID of an accepted chat:

```text
2026/12/12 10:00:00 INFO client request method=POST path=/v1/chat/completions status=200 duration_ms=1840 request_id=chatcmpl-...
```

When the client left before the reply started, the line shows `outcome=client_gone` in place of the status.

A request line holds no key, no query and no message text. The endpoint sends the status before the text of a streamed reply,
so a streamed reply can fail after status 200. To find the other log lines of a request, search for its request ID in the output of:

```bash
atlas compose --profile endpoint logs atlas-endpoint
```

## Endpoint client key

Run `atlas init --yes` in the installation directory for unattended setup.
When the model does not fit the graphics memory by estimate, `atlas init --yes` stops with exit code 1 before the download. Add `--skip-download` to write the settings without the download.
Use `--gpu-position 2` to select the second graphics processor on a host with several processors.
Use `--json` to get a setup summary. The `endpoint_key_path` field gives the key file location.

On an older installation with a service token, run `atlas init` to add the client key and keep the existing settings.
Setup stores the key in `secrets/endpoint-key`. Only the owner can read or write it.
When `ATLAS_SECRETS_DIR` names another folder, the commands and the services use `endpoint-key` and `service-token` in that folder.
Then read `secrets/` in this section and the next one as that folder. [Configuration](../guides/CONFIGURATION.md) gives the path forms that work.
Run `atlas key` from the installation directory to read the key.
Run `atlas key --new` to replace it. Update clients that store a copy of the old key.
A client that `atlas connect` set up reads the new key from the file. A running OpenCode keeps the old key until you run `opencode reload`.
`atlas init --rotate-token` replaces the service token and keeps the other settings. Then restart the endpoint with `atlas compose --profile endpoint restart`. On macOS with the native engine, stop it with Ctrl-C, then start it again with `./scripts/install/atlas-llama-macos.sh`.

## Connect a coding client

`atlas connect <client>` gives the data that a coding client needs to use the ATLAS endpoint.
The guide [Use ATLAS with a client](../guides/USE_WITH_A_CLIENT.md) shows the steps from the install to the first task.
Start ATLAS with `atlas serve` first, because the command reads the context limit that the endpoint serves. Only `--remove` works without the endpoint.
Run the command from the installation directory. The client name selects a profile in `services/proxy/profiles/clients/`.
An unknown name gives the list of the known clients. The clients now are `opencode` (OpenCode 2.2.7) and `crush` (Crush 1.0.0).
The table shows `opencode`. The commands for `crush` are the same.

| Command | What it does |
|---------|--------------|
| `atlas connect opencode` | Prints the path of the client configuration file and the ATLAS entry for it. Writes nothing. |
| `atlas connect opencode --write` | Shows the changes, asks for "yes", then puts the ATLAS entry into the file. |
| `atlas connect opencode --remove` | Shows the changes, asks for "yes", then takes the ATLAS entry out of the file. |

Options:

- `--yes` makes the change without a question. Without `--yes` and without a terminal, the command shows the changes and writes nothing.
- `--set-default` with `--write --yes` also makes ATLAS the default model of the client. On a terminal, the command asks a second question for this change.
  When the command does not change the default model, it says so and names `--set-default`.
  A client can have no such setting. Then the command writes the entry and tells you to select the ATLAS model in the client.
- `--json` prints one JSON object. With `--write` and no `--yes`, the object holds the changes and `"written": false`.
  Each change has its own `written` flag.

The configuration file of OpenCode is `$XDG_CONFIG_HOME/opencode/opencode.json` when `XDG_CONFIG_HOME` is an absolute path.
Else it is `~/.config/opencode/opencode.json`.
The entry is the member `provider.atlas`. It holds the endpoint address `http://127.0.0.1:<proxy port>/v1`,
the model name `ATLAS_MODEL_NAME` from `.env` and the key as a file reference `{file:<install>/secrets/endpoint-key}`.
The `limit` of the model is the context limit that `atlas serve` prints, and an output limit of 4,096 tokens.
OpenCode uses the context limit to compact a long session before the engine refuses it.
When the context limit of the engine changes, run `atlas connect opencode --write` again.
The file and the output never hold the key itself.
The optional default model is the top-level member `model` with the value `atlas/<model name>`.

The configuration file of Crush is `$XDG_CONFIG_HOME/crush/crush.json`, or `~/.config/crush/crush.json`, by the same rule.
The entry is the member `providers.atlas`. It holds the same address, and the key as the command `$(cat '<install>/secrets/endpoint-key')`.
Crush runs this command to read the key. It reads the model name and the context limit from the endpoint.
ATLAS does not set the default model of Crush. Crush keeps the selected model in a state file of its own, and ATLAS edits one file only.
To select ATLAS, press `ctrl+l` in Crush and select the model of the provider ATLAS.
For one command, give the model: `crush run --model atlas/<model id>`. The model id is the `id` that `GET /v1/models` of the endpoint gives.

How the command writes:

- It changes only the bytes of the ATLAS members. The other settings stay byte for byte.
- Before it changes a file, it copies the file to a new backup beside it: `opencode.json.atlas-backup-<UTC time>`, with mode 0600.
- It writes a temporary file in the same directory, then renames it over the file. The file keeps its mode. A new file gets mode 0600.
- When the entry is already current, it writes nothing and makes no backup.
- Before it sets the default model, it records the old value in `secrets/connect-<client>-default-model.json` (mode 0600).
  `--remove` puts the old value back only when this record shows that ATLAS set the current value.
  When the default model names ATLAS and no record matches, `--remove` changes nothing and stops with exit code 1.
- When a write fails, the file and the record stay as they were.

The command refuses to edit a file, writes nothing and prints the entry for a change by hand when:

- the file has comments, trailing commas or other text that is not plain JSON (also `NaN` and `Infinity`), or it is not UTF-8;
- the top level is not an object, or a key repeats in one object;
- the ATLAS entry, a member above it or the default model has a type that the edit cannot use;
- the path is a symbolic link or not a regular file;
- the same directory has another configuration file that the profile names (`opencode.jsonc`);
- the edited text does not parse to the old data plus the ATLAS change.

## Check the install

`atlas doctor` reads the list of containers from Docker Compose.
`--quick`, `--json` and `-v` work for each install.

The checks are the host checks (Docker, Compose, CPU architecture, GPU) and then these checks, in this order:

| Check | It passes when |
|---|---|
| `container/llama-server`, `container/atlas-endpoint` | The container runs and is healthy. When the container does not run, run `atlas serve`. When it runs and is unhealthy, the message gives the command that shows its logs. |
| `container/v3-service` | Checked only when `ATLAS_EVIDENCE_CHAIN=true`. The container runs and is healthy. When the container does not run, run `atlas serve`. When it runs and is unhealthy, the message gives the command that shows its logs. |
| `health/llama` | The engine answers `GET /health`. |
| `health/v3` | Checked only when `ATLAS_EVIDENCE_CHAIN=true`, right after `health/llama`. The V3 service answers `GET /health` with HTTP 200. |
| `endpoint_ready` | The endpoint answers `GET /ready` with HTTP 200. |
| `endpoint_key` | The key file is private and valid, and the endpoint accepts its key on `GET /v1/models`. |
| `session_store` | The endpoint answers `GET /health` with `"session_store": "ok"`. When the endpoint cannot save conversations, the check warns with `store_off` and gives the command that shows the logs. The endpoint still answers chat requests, so the warning does not change the exit code. When the endpoint does not answer, the check shows skip. |
| `model_file` | The model file of `.env` is in the models folder. |
| `image_skew` | The ATLAS images have the same tag. |

If `ATLAS_EVIDENCE_CHAIN` has an invalid value, the doctor records a failing `evidence_chain_config` check and checks only the base containers.

The checks do not include the checks of parts that the endpoint does not use.
They send no chat request. To test a chat, run `atlas doctor --live`.

When `endpoint_key` fails, the message gives the fix:

| Fault | Fix |
|---|---|
| There is no key file. | Run `atlas key --new`. |
| Other users can read the key file or its folder. | Run the `chmod` command that the message shows. |
| Another user owns the key file or its folder. | Run the `sudo chown` command that the message shows. |
| The key file holds an invalid key. | Run `atlas key --new`. |
| The endpoint refuses the key (HTTP 401). | Set `ATLAS_PROXY_UID` in `.env` to the owner of the key file, then run `atlas serve` again. |

When `endpoint_ready` fails, `endpoint_key` checks only the key file and shows skip when the file is correct.
The doctor exits with 1 when a check fails, and with 0 when no check fails.
The output shows the path of the key file. It never shows the key.

## atlas model

Registry-aware model management.

```bash
atlas model list                        # known models + install status
atlas model recommend                   # best registry model for this hardware (tier probe + registry)
atlas model install <name>              # download a registry model (SHA-256 verified)
atlas model install --url <hf-gguf-url> # download an unregistered GGUF (drop-in / BYO)
atlas model install --url <hf-gguf-url> --sha256 <hash> # the same, and check the file against its hash
atlas model verify <name>               # re-hash an installed model against the registry
atlas model remove <name>               # delete a model file from the models dir
```

Notes:

- **Models dir resolution:** `--models-dir` flag → `ATLAS_MODELS_DIR` shell env → `ATLAS_MODELS_DIR` in the checkout's Docker `.env` → `<atlas_root>/models`. Relative `ATLAS_MODELS_DIR` values resolve against the ATLAS root (the compose deployment's frame of reference), not your cwd; a relative `--models-dir` resolves against your cwd.
- **Interrupted downloads resume.** A partial `.part` file continues from where it stopped (HTTP Range). If the server reports the range is already complete (HTTP 416), the `.part` is checked and moved into place. With an expected SHA-256, only the hash decides. Without one, a size within 5 % of the reported total is enough. A size match shows a complete download, not correct bytes, so the result is `not verified`. A `.part` that fails the check is deleted with retry guidance.
- **Hash results.** `verified (sha256)` means that the hash of the whole file matches the expected hash. `not verified` means that no such comparison passed. `atlas model list` marks each model that has `[no expected SHA256]`.
- **`install --url <url> --sha256 <hash>`** takes the expected hash of an unregistered file: 64 hexadecimal digits, in either case. A download with another hash is removed, and the command exits with `1`. A registry model always uses its registry hash, so `--sha256` is refused with a model name.
- **Existing files.** Without `--yes`, `install` compares an existing file with its expected hash, shows the result, leaves the file and exits with `1`. With `--yes`, it replaces the file only after the download passes its checks. `atlas init` and the one-command install check a model file before they use it again. They stop when the hash is wrong or the file cannot be read, and they leave the file as it is.
- **`install <name> --require-fit`** stops before the download with exit code `1` when the model does not fit the graphics memory by estimate. It prints the memory that the model needs and the budget of the GPU. Both figures are estimates, not measurements. When no GPU memory is detected, the install continues. The one-command install uses this option.
- **File name of `install --url`.** The name comes from the link or from `--file`. It can have letters, digits, spaces and the signs `. _ - + ( )`. It starts with a letter, a digit or an underscore, and it ends in `.gguf`. ATLAS refuses another name before the download, with exit code `1`.

---

## atlas tier fit

Sizes the llama-server runtime for a specific model on *your* GPU. Reads the
GGUF header (layer count, per-layer KV-head geometry, sliding-window layout)
and the GPU's VRAM, then solves for the largest context that keeps inference
**fully on-GPU**:

```bash
atlas tier fit                          # fit the model configured in .env
atlas tier fit models/other.gguf        # fit a specific GGUF
atlas tier fit --write                  # apply the result to .env
atlas tier fit --slots 4                # size for 4 parallel slots instead of 2
atlas tier fit --json                   # machine-readable ({model, meta, fit, env})
```

Example:

```
atlas tier fit — selected-model-Q4_K_M.gguf
  arch modelarch | 48 layers | 3840-dim | head_dim 512 | window 1024, per-layer mask (40/48 sliding)
  GPU: NVIDIA GeForce RTX 5060 Ti (15.9 GiB)
  budget: weights 6.77 + KV 2.25 + compute 2.05 + reserve 1.9 GiB of 15.93 GiB
  fit: ctx 65536 (32768/slot × 2), KV f16, ubatch 2048
```

With `--write` it updates `ATLAS_CTX_SIZE`, `ATLAS_PARALLEL_SLOTS`,
`ATLAS_KV_TYPE_K/V`, `ATLAS_UBATCH`, and `ATLAS_BATCH` in the **ATLAS
install's** `.env` (path printed as `wrote …`, resolved the same way as
`atlas doctor`); apply with
`atlas compose up -d llama-server --no-deps --force-recreate`. If the model
can't fit at even the minimum acceptable context (8k per slot, q8_0), it names
the largest quant file size that *would* fit and exits 1. The server runs with
`--fit off`, so an oversized config refuses to start rather than demoting
layers to CPU.

In a hybrid model such as Qwen3.5, only some layers have a KV cache. The fit
counts the KV cache only for those layers.

On a Mac, the GPU shares the memory with macOS. The budget is two thirds of the
memory: 10.67 GiB on a 16 GB Mac. The GPU line of the report shows the full memory.
With the Metal backend, stop the native llama-server with Ctrl-C. Then start
it again with `./scripts/install/atlas-llama-macos.sh`.

Run it whenever `ATLAS_MODEL_FILE` or the GPU changes; `atlas onboard` prints
the recommendation and flags a stale `.env`. For the full VRAM-budget
derivation see [ARCHITECTURE.md](ARCHITECTURE.md); for pre-download sizing see
[TROUBLESHOOTING.md § What fits on my GPU?](../guides/TROUBLESHOOTING.md#what-fits-on-my-gpu).

---

## atlas onboard

Guided drop-in for a new (often unregistered) model. Automates the *safe* parts
of bringing up a model and stops at the one step only the operator can do — the
inference-image rebuild with a newer llama.cpp commit.

```bash
atlas onboard                       # onboard the model already pointed at in .env
atlas onboard --url <hf-gguf-url>   # download an unregistered model first
atlas onboard --url <url> --apply   # ...and write ATLAS_MODEL_FILE/NAME into .env without prompting
atlas onboard --no-start            # inspect current state; don't (re)start llama-server
```

What it does:

1. **Resolve** the model from `.env` (`ATLAS_MODEL_FILE`). With `--url`, fetches
   it first via `atlas model install --url`, then offers to write
   `ATLAS_MODEL_FILE` + `ATLAS_MODEL_NAME` into `.env` (interactive prompt;
   `--apply` writes without asking) — re-run `atlas onboard` afterwards to
   continue with the arch check. Also
   prints the runtime-fit recommendation for this model + GPU (`atlas tier fit`)
   and flags when `.env` sizing differs.
2. **Arch gate** — reads the GGUF architecture and confirms llama-server actually
   loaded it (starts it if needed). If the bundled llama.cpp doesn't know the
   architecture, it prints the rebuild command **and stops** — it never rebuilds
   for you. The message links to the TROUBLESHOOTING.md procedure for the rebuild.

| Exit | Meaning |
|---|---|
| 0 | Engine ready (model loads). |
| 1 | Model file missing / not configured — wire `.env` or use `--url`. |
| 2 | **Rebuild required** — the image can't load this architecture; rebuild yourself, then re-run. |

Full walkthrough: [CONFIGURATION.md § Adding your own model](../guides/CONFIGURATION.md#adding-your-own-model-drop-in--unregistered).

---

## Troubleshooting

TUI-specific symptoms are below. For stack-wide issues (llama-server won't
start, GPU sizing) see
[TROUBLESHOOTING.md](../guides/TROUBLESHOOTING.md).

### Wheel scroll doesn't work in tmux

tmux intercepts mouse events. Either enable mouse passthrough in tmux
(`set -g mouse on`) or use `PgUp`/`PgDn` instead. Press `Tab` to scroll the other pane with them.

