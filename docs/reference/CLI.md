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
| `atlas doctor` | Install diagnostic. The checks depend on the install (see [Check the install](#check-the-install)). For the 3.x reference client: GPU runtime, container health, endpoint reachability, workspace-mount alignment (proxy and sandbox must bind the same host dir as `/workspace` — a silent split sends file tools and `run_command` to different filesystems). Prints each result as it completes; `--json` buffers into one machine-readable document. `--live` does only one test chat against the endpoint (see [Test the Chat Completions endpoint](#test-the-chat-completions-endpoint)). |
| `atlas model list \| recommend \| install \| install-artifacts \| verify \| remove` | Model registry operations. `recommend` names the best registry model for this hardware; `install --url <hf>` fetches an **unregistered** model (drop-in / BYO); `install-artifacts <name>` fetches a registered model's published lens + ASA artifacts. |
| `atlas workspace [show \| align] [--dir DIR]` | Show the proxy and sandbox `/workspace` binds against this directory, or move them here (see [`atlas workspace`](#atlas-workspace)). |
| `atlas onboard` | Guided drop-in for a new model: arch check, rebuild gate, lens-retrain guidance (see below). |
| `atlas bench` | Generate + self-label candidates for the loaded model (baseline benchmark). Feeds `atlas lens build --from-results` (see below). |
| `atlas lens check \| build \| publish` | Geometric Lens compat probe + per-model training (see below). |
| `atlas asa check \| build \| publish` | ASA control-vector compat probe + per-model training + publish (see below). |
| `atlas publish` | One-step publish: lens artifacts + ASA vector to HF, one registry PR covering both. `--lens-only` / `--asa-only` delegate to the per-component flows. |
| `atlas compose <args...>` | `docker compose` passthrough with ATLAS's compose file set (base file + the backend overlay resolved from `ATLAS_BACKEND`). E.g. `atlas compose ps`, `atlas compose logs -f atlas-proxy`. |
| `atlas upgrade [--to TAG] [--dry-run] [--skip-smoke] [--yes]` | Staged upgrade: records a restore point (current tag + image digests + `.env` backup), stages the target images, starts them, waits for readiness, runs a quick-doctor smoke check, and finalizes. **Any failure automatically restores the previous release.** Default target is `latest`. `--dry-run` previews the plan without applying. Cosign signature verification of the target images is best-effort: it is skipped when `cosign` isn't installed or `ATLAS_UPGRADE_SKIP_VERIFY=1` is set, and a signature that fails verification aborts the upgrade and restores the previous release. |
| `atlas diagnostics collect [--output FILE] [--log-lines N]` | Write a shareable JSON diagnostic bundle: versions, platform, filtered config (secret-ish values masked, service token dropped), per-service health plus proxy readiness and calibration status, `docker compose images` output, recent logs (private-value-filtered), and the doctor report. Source code is excluded; safe to attach to an issue after review. |
| `atlas config validate \| migrate [.env] [--dry-run]` | Typed `.env` validation (type/range/enum checks, unknown-key + deprecated-key warnings) so misconfiguration fails before startup; `migrate` forward-migrates to the current config schema version (drops deprecated keys, stamps `ATLAS_CONFIG_SCHEMA_VERSION`, backs up `.env.bak`). `migrate --dry-run` previews the changes without writing. |
| `atlas artifact verify \| snapshot \| rollback [DIR]` | Verify a lens/ASA bundle's per-file SHA-256 and, when the bundle is signed, its manifest signature (an unsigned bundle passes with a note), keep a previous-bundle snapshot before activating a new one, or restore it. Default DIR is the lens models dir. |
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

## Workspace alignment

The proxy executes file operations against `/workspace` inside its
container, which is bind-mounted to a directory on host disk (set in
`docker-compose.yml`). For tool calls to land in your project, that
mount has to point at the directory you're working in.

Run `atlas workspace align` in your project folder before you start
a client of the 3.x agent loop there:

1. It checks whether the proxy's and the sandbox's existing `/workspace`
   mounts cover the folder.
2. If not, it recreates the `atlas-proxy` and `sandbox` containers with
   `ATLAS_PROJECT_DIR` set to the folder, so the bind mount points at it.
3. The proxy itself overrides any `working_dir` field in `/v1/agent`
   requests with the container-internal `/workspace` path, so the
   agent's `read_file`/`write_file` calls always resolve correctly.

If you start the client in another folder, run `atlas workspace align`
there first.

### `atlas workspace`

Each client uses this command to move the workspace: the
VS Code extension or a script. It also shows where ATLAS points.

```bash
atlas workspace              # report the binds vs this directory
atlas workspace align        # move them here (recreates the containers)
atlas workspace align --dir /path/to/project
```

`show` prints the proxy and sandbox binds and says whether this directory
is covered. A directory *inside* the bind counts as aligned, so one broad
mount can serve many projects without a recreate.

`align` recreates **both** `atlas-proxy` and `sandbox` together. They must share a
host path: the agent reads files through the proxy and runs commands
through the sandbox, so if the two binds drift it can read `app.py` while
`python app.py` reports it missing, with every health check still green.
`atlas doctor`'s `workspace_mounts` check reports that split; this command
fixes it.

Aligning restarts containers, so it drops an in-flight turn. It is a no-op
when the directory is already covered, and when the proxy is running
locally rather than in Docker (there is no bind to move).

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
When `ATLAS_CANDIDATES=true` is set in `.env` or the shell environment, `atlas serve` also starts and stops `v3-service`.
It does not change `.env`. When the 3.x `atlas-proxy` container runs, the command starts nothing and gives the command that stops it.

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

When `ATLAS_CANDIDATES=true`, add `v3-service` to the stop command:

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
`atlas init --rotate-token` replaces the service token and keeps the other settings. Then restart the endpoint with `atlas compose --profile endpoint restart`. If you use the 3.x reference client, also run `atlas compose --profile reference-client restart`. On macOS with the native engine, stop it with Ctrl-C, then start it again with `./scripts/install/atlas-llama-macos.sh`.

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

`atlas doctor` reads the list of containers from Docker Compose and selects the checks from it.
`--quick`, `--json` and `-v` work for each install.

| The list of containers has | The doctor does |
|---|---|
| an `atlas-endpoint` container and no `atlas-proxy` container | the endpoint checks. This is an install that `atlas serve` started. |
| an `atlas-endpoint` container that runs and an `atlas-proxy` container that does not run | the endpoint checks. This is an install that changed from the 3.x reference client: `atlas serve` tells you to stop `atlas-proxy`, and a stopped container stays in the list. |
| an `atlas-proxy` container that runs, two stopped containers, or no container | the checks of the 3.x reference client, as before. |

The endpoint checks are the host checks (Docker, Compose, CPU architecture, GPU) and then these checks, in this order:

| Check | It passes when |
|---|---|
| `container/llama-server`, `container/atlas-endpoint` | The container runs and is healthy. When the container does not run, run `atlas serve`. When it runs and is unhealthy, the message gives the command that shows its logs. |
| `container/v3-service` | Checked only when `ATLAS_CANDIDATES=true`. The container runs and is healthy. When the container does not run, run `atlas serve`. When it runs and is unhealthy, the message gives the command that shows its logs. |
| `health/llama` | The engine answers `GET /health`. |
| `health/v3` | Checked only when `ATLAS_CANDIDATES=true`, right after `health/llama`. The V3 service answers `GET /health` with HTTP 200. |
| `endpoint_ready` | The endpoint answers `GET /ready` with HTTP 200. |
| `endpoint_key` | The key file is private and valid, and the endpoint accepts its key on `GET /v1/models`. |
| `session_store` | The endpoint answers `GET /health` with `"session_store": "ok"`. When the endpoint cannot save conversations, the check warns with `store_off` and gives the command that shows the logs. The endpoint still answers chat requests, so the warning does not change the exit code. When the endpoint does not answer, the check shows skip. |
| `model_file` | The model file of `.env` is in the models folder. |
| `image_skew` | The ATLAS images have the same tag. |

If `ATLAS_CANDIDATES` has an invalid value, the doctor records a failing `candidates_config` check and checks only the base containers.

The endpoint checks do not include the checks of parts that the endpoint does not use, such as the Lens weights and the workspace mounts.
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
atlas model list                        # known models + install/lens/asa status
atlas model recommend                   # best registry model for this hardware (tier probe + registry)
atlas model install <name>              # download a registry model (SHA-256 verified)
atlas model install --url <hf-gguf-url> # download an unregistered GGUF (drop-in / BYO)
atlas model install-artifacts <name>    # fetch a registered model's published lens + ASA artifacts
atlas model verify <name>               # re-hash an installed model against the registry
atlas model remove <name>               # delete a model file from the models dir
```

Notes:

- **Models dir resolution:** `--models-dir` flag → `ATLAS_MODELS_DIR` shell env → `ATLAS_MODELS_DIR` in the checkout's Docker `.env` → `<atlas_root>/models`. Relative `ATLAS_MODELS_DIR` values resolve against the ATLAS root (the compose deployment's frame of reference), not your cwd; a relative `--models-dir` resolves against your cwd.
- **Interrupted downloads resume.** A partial `.part` file continues from where it stopped (HTTP Range). If the server reports the range is already complete (HTTP 416), the `.part` is verified (SHA-256 when registered, size otherwise) and promoted in place; a `.part` that fails verification is deleted with retry guidance.
- **`install <name> --require-fit`** stops before the download with exit code `1` when the model does not fit the graphics memory by estimate. It prints the memory that the model needs and the budget of the GPU. Both figures are estimates, not measurements. When no GPU memory is detected, the install continues. The one-command install uses this option.
- **`install-artifacts` exit codes:** `0` success, `1` error, `3` when the registry has no artifacts registered for direct download for that model — the command prints where they are published (HF repo) or how to train them locally (`atlas lens build` / `atlas asa build`).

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
`atlas doctor` and `atlas bench`); apply with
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
   continue with the arch and lens checks. Also
   prints the runtime-fit recommendation for this model + GPU (`atlas tier fit`)
   and flags when `.env` sizing differs.
2. **Arch gate** — reads the GGUF architecture and confirms llama-server actually
   loaded it (starts it if needed). If the bundled llama.cpp doesn't know the
   architecture, it prints the rebuild command **and stops** — it never rebuilds
   for you. The message links to the TROUBLESHOOTING.md procedure for the rebuild.
3. **Lens check** — reports the model's embedding dim and whether `C(x)` needs
   retraining.
4. **Next steps** — prints the operator-driven `bench → retrain → asa build`
   sequence (bench is hours on a large model, so onboard guides rather than runs it).

| Exit | Meaning |
|---|---|
| 0 | Engine ready (model loads). Lens retrain is the remaining manual step. |
| 1 | Model file missing / not configured — wire `.env` or use `--url`. |
| 2 | **Rebuild required** — the image can't load this architecture; rebuild yourself, then re-run. |

Full walkthrough: [CONFIGURATION.md § Adding your own model](../guides/CONFIGURATION.md#adding-your-own-model-drop-in--unregistered).

---

## atlas bench

Generates and self-labels candidates for whatever model llama-server has
loaded: one candidate per task, executed in a local subprocess, written as
per-task results with `code` + `passed` labels. This is first and foremost the
candidate-build step of model onboarding — its output feeds
`atlas lens build --from-results`; the pass@1 summary it prints at the end is
the secondary product. Connectivity (llama/lens
URLs) resolves from the deployment's config (`.env` on Docker, `atlas.conf` on
K3s); explicit `LLAMA_URL`/`LENS_URL` env vars override.

```bash
atlas bench --tasks 15                       # quick sanity subset
atlas bench --run-id mymodel_lens --tasks 200   # named run for the lens build
atlas bench                                  # full dataset (hours on a local model)
```

| Flag | Default | Meaning |
|---|---|---|
| `--tasks N` | `0` (all) | how many tasks to run |
| `--run-id NAME` | `bench_livecodebench_<ts>` | names the run; results land in `benchmark/results/<run-id>/` |
| `--strategy` | `random` | candidate selection (`lens`/`random`/`logprob`/`oracle`), recorded in the run metadata. The run is always the runner's **baseline path** (V3 phases off), which generates one candidate per task — selection has nothing to choose between, so all four values produce the same run. The strategies diverge only on multi-candidate runs: `python -m atlas.bench.v3_runner --selection-strategy … ` *without* `--baseline`. |

On completion it prints the matching `atlas lens build --force --from-results …` command.

**Interrupted runs resume.** Each task's result is written atomically as it
completes; re-running with the same `--run-id` skips finished tasks
(`Resuming: N/total complete, M remaining`). Nothing is lost to an OOM kill,
reboot, or closed session. If the run reports fewer tasks than `--tasks`
requested, the dataset cache is a partial download — see
[TROUBLESHOOTING.md § Benchmark Issues](../guides/TROUBLESHOOTING.md#benchmark-issues).

### Why the bench keeps a neutral lens score

The product path requires the lens: a lens that cannot score stops the run
([ADR 0011](../adr/0011-the-lens-is-required.md)). `atlas bench` does not follow
that rule on purpose. Its own lens client (`atlas/bench/best_of_k.py`) answers
a lens with no model loaded with `NEUTRAL_COMBINED`: C(x) energy `0.0`,
normalized `0.5`, G(x) `0.5`, verdict `"unavailable"`. The runner
(`atlas/bench/v3_runner.py`) starts each probe from the same value. The CxGx
allocation gate reads it as "no signal" and keeps its k=3 floor.

This is what lets the bench run for a model that has no lens bundle yet, which
is exactly the model you are building one for (`atlas lens build
--from-results`). A lens that is reachable but did not score a text is a
different case: the bench returns `UNSCORED_COMBINED`, with no numbers, never a
neutral pair.

The neutral path is never part of the product. If you see `NEUTRAL_COMBINED`
in `atlas/bench/` and think it breaks "the lens is required", this is why it
isn't a bug. The product's scorer in `services/v3-service/scoring.py` raises
`LensUnavailable` instead.

---

## atlas lens

Geometric Lens compat probe + per-model training. Lets you bring a non-default GGUF and either verify it'll score with the existing C(x) artifacts or train fresh ones for it.

### `atlas lens check`

Cheap pre-flight against the running llama-server. No training, no model download — just probes `/embedding` and `/props` to confirm the model is Lens-compatible.

```bash
atlas lens check                       # probe whatever llama-server has loaded
atlas lens check <registry-name>        # check that registry entry (it must be the loaded model)
atlas lens check /path/to/model.gguf   # the same, named by file
atlas lens check --json                # machine-readable for scripts / CI
```

Verdict + exit code:

| Verdict | Exit | Meaning |
|---|---|---|
| `compat` | 0 | Artifacts exist and accept this model's embedding dim. Ready to score. |
| `needs-build` | 1 | Model loads but no cost_field.pt at the right dim. The reason offers `atlas model install-artifacts <name>` when the registry has published artifacts for the loaded model; otherwise run `atlas lens build`. |
| `incompatible` | 2 | Can't probe — llama-server unreachable, `/embedding` silent, etc. |

Reports the model's embedding dim, layer count, the artifact dir it checked, and the artifact's own input dim. JSON mode produces a stable shape (`verdict`, `reason`, `probe.*`, `artifact_dir`, `artifact_dim`, `matched_model`, `exit_code`).

### `atlas lens build`

Trains fresh lens artifacts — **both halves** — for whichever model llama-server has loaded:

1. `cost_field.pt` — C(x), contrastive ranking loss (`train_cost_field`). Test AUC is evaluated every epoch; the best checkpoint is kept and training stops early once it plateaus.
2. `gx_xgboost.json` + `gx_weights.json` — G(x), a PCA(→128) + XGBoost correctness classifier (`train_gx`), fit on the same embeddings with stratified-CV AUC reporting. G(x)'s PCA is dimension-coupled to the model just like C(x), so both retrain together.

```bash
atlas lens build --from-results benchmark/results/<run-id>/v3_lcb/per_task
                                                   # train on THIS model's own candidates
                                                   # (the per-task output of `atlas bench`)
atlas lens build --samples path/to/labeled.json    # or: a hand-labeled training file
atlas lens build --samples ... --epochs 400        # tune training
atlas lens build --samples ... --force             # retrain even if compat artifact exists
atlas lens build --samples ... --dry-run           # extract embeddings, skip training + save
```

**`--from-results`** points at a benchmark results directory (the `per_task/` dir written by `atlas bench`); each task's `code` + `passed` becomes a training sample. This is the recommended path when onboarding a new model — C(x) learns the model's *own* pass/fail geometry. Tasks without generated code are skipped.

When the run directory also holds `telemetry/embeddings.emb`, the build
merges it in automatically: v3_runner banks every sandbox-tested
candidate's embedding + PASS/FAIL label as the bench runs, so a V3-mode
run contributes several labeled samples per task (probe + PlanSearch
fan-out + repair iterations) — the cheapest way to grow the training set.
Banked copies of the already-extracted samples are deduped numerically;
`--no-telemetry` trains on the results dir alone. (A baseline-mode bench
banks one candidate per task, so the merge adds little there.)

**`--samples` format** — JSON array (or JSONL) of `{"text": "...", "label": 0|1}` where `label=1` means the snippet represents *passing* / correct code and `label=0` means *failing*. ATLAS publishes no file in this format. The recommended source is `--from-results` on your own `atlas bench` run.

Minimums: at least 50 samples with both classes present (build refuses below this — a too-small C(x) actively mis-ranks). Test AUC below 0.70 emits a warning suggesting more samples or epochs.

Training runs host-side and needs PyTorch plus XGBoost/scikit-learn
(`pip install torch --index-url https://download.pytorch.org/whl/cpu`,
`pip install xgboost scikit-learn` — CPU builds are enough). Samples longer
than the server's micro-batch are embedded in line-boundary chunks and
mean-pooled rather than dropped; the build log notes each chunked sample.
That is a training-time convention: the serving path scores a whole
sequence or reports it unscored, and a chunked score has not been measured
against a whole-sequence one ([ADR 0010](../adr/0010-lens-capacity-boundary-is-typed.md)).

Extracted embeddings are cached (keyed by text hash and dim), so re-running a
build only embeds the new samples. The cache sits beside its input:
`<run>/v3_lcb/embeddings_cache.jsonl` for `--from-results`,
`file.json.embcache.jsonl` for `--samples`. A model switch changes the
embedding dim and invalidates the cache automatically.

After a successful build:
1. `cost_field.pt` (+ `cost_field.safetensors`), `gx_xgboost.json`, `gx_weights.json`, both calibration files, `model_identity.json`, `drift_fingerprint.json`, and a `provenance.json` manifest (dataset, sample counts, metrics, hyperparameters, per-file hashes — consumed by `atlas artifact verify/snapshot/rollback`) land in the artifact dir (default `services/geometric-lens/geometric_lens/models/`, override with `--artifact-dir`). The identity file prevents a same-width artifact from being reused with a different model.
2. Restart the lens service so it loads them: `docker compose restart geometric-lens`.
3. Re-run `atlas lens check` — should now report `compat`.
4. Run `atlas lens publish` (below) to upload to HuggingFace + open a registry PR. Or, for private/manual flows, hand-edit `atlas/commands/model_registry.py` to set `lens_status="supported"`.

### `atlas lens publish`

Uploads trained artifacts to a HuggingFace repo and generates a maintainer-reviewable PR body that adds the model to the ATLAS registry.

> **New to publishing?** See [docs/project/PUBLISHING.md](../project/PUBLISHING.md) for the end-to-end walkthrough — HF account setup, token generation, what happens after submission, and troubleshooting. The reference below assumes you've already got `HF_TOKEN` set.

```bash
atlas lens publish <registry-name> --repo alice/atlas-lens-my-model
atlas lens publish <model> --repo <user>/<repo> --license mit
atlas lens publish <model> --dry-run            # hash + render PR body, don't upload
atlas lens publish <model> --skip-pr            # upload to HF, print PR body for manual paste
```

**Pipeline:**
1. SHA-256 + size of `cost_field.pt` for the PR's verification checklist.
2. `huggingface_hub` `create_repo` (idempotent) + uploads the full artifact bundle: `cost_field.pt`, `model_identity.json`, `cx_normalization.json`, `cost_field.safetensors` (when at least as fresh as the `.pt`), `gx_xgboost.json`, `gx_weights.json`, `gx_thresholds.json` and `drift_fingerprint.json` (when present), and an auto-generated `README.md` model card.
3. Renders a registry-PR markdown body with a verification checklist + suggested Python diff for `atlas/commands/model_registry.py`.
4. Opens the registry PR through the GitHub API (`gh api` — resolve base branch, fork if needed, branch, commit, open PR; no local git checkout) if `gh` is installed + authenticated; otherwise prints the body for manual paste.

**Requirements:**
- `HF_TOKEN` env var (write-scope) — get one at https://huggingface.co/settings/tokens.
- `pip install huggingface_hub` on the host.
- License must be permissive for redistribution (apache-2.0 default; mit / bsd-3-clause also fine).

**`--dry-run` is the no-upload mode** — runs the SHA + PR-body rendering pipeline without touching HF or `gh`. Useful for previewing the PR body before committing to a public upload, or for private deployments that don't want to share artifacts.

---

## atlas asa

ASA control-vector compat probe + per-model training + publish. Same shape as `atlas lens`, different mechanics. Wraps `services/geometric-lens/asa_calibration/build_steering_vector.py` end-to-end so swap-in models can be calibrated without learning the underlying scripts.

### `atlas asa check`

Probes the running llama-server + the configured `ATLAS_CONTROL_VECTOR` to verify the vector's residual dim matches the model's embedding dim.

```bash
atlas asa check                 # probe whatever's loaded
atlas asa check --json          # machine-readable for CI / monitoring
```

Verdict + exit code:

| Verdict | Exit | Meaning |
|---|---|---|
| `compat` | 0 | Vector present + dim matches model. Ready for `--control-vector-scaled`. |
| `needs-build` | 1 | No vector, missing/mismatched `.model` marker, or dim mismatch. The reason offers `atlas model install-artifacts <name>` when the registry has a published vector for the loaded model; otherwise run `atlas asa build`. |
| `incompatible` | 2 | llama-server unreachable. |

Reports the vector's dim, layer count (from GGUF metadata), and the `model_hint` baked in by `build_steering_vector.py`. Resolves container-relative paths (`/models/x.gguf` on llama-server) to host-visible paths by trying `$ATLAS_MODELS_DIR` (shell env, then the Docker `.env`) and then `<atlas_root>/models/` — running `atlas asa check` on the host needs no manual path translation.

Requires the `gguf` Python pkg on the host (`pip install gguf`) for the dim probe. Without it the verdict falls back to `compat: unverified` rather than failing — llama-server will refuse to load an incompatible vector at boot anyway, so the worst case is a clear error in container logs.

### `atlas asa build`

Trains a fresh ASA vector by running `build_steering_vector.py` inside the lens container (which has the hidden-states client + numpy + the gguf writer). It needs the research build of llama-server (`services/inference/Dockerfile.v31` with `--build-arg HIDDEN_STATES_PATCH=1`): the default image builds stock llama.cpp and gives no per-layer hidden states, so `atlas asa build` stops there with a message that names this build argument. The research build exists only for NVIDIA: the AMD (ROCm), Vulkan and macOS builds have none. The script + contrast pairs are docker-cp'd in, the run executes there, and the output `.gguf` is copied back to the host.

```bash
atlas asa build                                  # train w/ generated contrast_pairs.jsonl (1000 pairs, made on first run)
atlas asa build --pairs custom.jsonl             # custom pairs (same {label, user, assistant_prefix} schema)
atlas asa build                                  # layer defaults to 75% of loaded model depth
atlas asa build --layer <index>                  # explicit extraction-layer override
atlas asa build --limit 50                       # smoke test (50 pairs)
atlas asa build --container atlas-geometric-lens-1   # override container name
atlas asa build --dry-run                        # stage but don't run
```

Model depth comes from llama-server's `/props` (`n_layer`); llama-server builds that omit it fall back to `<arch>.block_count` read from the model GGUF's header on the host. `--layer` is only needed when neither source is available (e.g. the model file isn't host-visible).

Smoke-test (`--limit 50`) is the fast path for validating the build pipeline works end-to-end before committing to the full run.

After build:
1. The `.gguf` lands at `<artifact-dir>/ast_edit_steering.gguf` (default: dirname of `ATLAS_CONTROL_VECTOR`).
2. Restart llama-server so it picks up the new vector: `docker compose restart llama-server` (the vector lives on the bind-mounted models dir — no image rebuild involved).
3. Verify with `atlas asa check`.

### `atlas asa publish`

Same shape as `atlas lens publish` — uploads the trained `.gguf` to a HuggingFace repo and generates a maintainer-reviewable registry PR. Full contributor walkthrough lives in [docs/project/PUBLISHING.md](../project/PUBLISHING.md).

```bash
atlas asa publish <registry-name> --repo alice/atlas-asa-my-model
atlas asa publish --dry-run                      # render PR body, no upload
atlas asa publish --vector path/to/v.gguf        # custom vector path
```

Required: `HF_TOKEN` env var (same as `atlas lens publish`). PR body documents the residual dim, the layer the vector was trained at, the vector's SHA-256, and the suggested registry diff for adding `asa_status="unverified"` to the model entry (promote it to `"supported"` by hand, citing an A/B result).

### Prereqs

Both subcommands require a running `llama-server`. `atlas lens check` reuses the same URL resolution as the lens service (`ATLAS_LLAMA_URL` → `LLAMA_EMBED_URL` → `LLAMA_URL` → the compose deployment's llama service URL resolved from the Docker `.env`). The default images build stock llama.cpp, and `atlas lens check`, lens training and scoring need no more than that. Only `atlas asa build` needs the research build, which gives per-layer hidden states.

---

## Troubleshooting

TUI-specific symptoms are below. For stack-wide issues (llama-server won't
start, benchmark failures, GPU sizing) see
[TROUBLESHOOTING.md](../guides/TROUBLESHOOTING.md).

### Wheel scroll doesn't work in tmux

tmux intercepts mouse events. Either enable mouse passthrough in tmux
(`set -g mouse on`) or use `PgUp`/`PgDn` instead. Press `Tab` to scroll the other pane with them.

