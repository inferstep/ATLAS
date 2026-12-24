# ATLAS VS Code Extension

A VS Code extension for [ATLAS](https://github.com/inferstep/ATLAS). In its chat, the model reads and changes the files of your workspace through the ATLAS endpoint. The extension also shows the state of the endpoint in the status bar, shows its saved turns and sends a test message.

**Status: Work in progress.** Tracking [issue #35](https://github.com/inferstep/ATLAS/issues/35). The chat, the status bar, the saved turns and the test message work with the 4.0 endpoint.

## Packages

There is one package for each platform. Choose the package of your computer:

| Computer | Package |
|---|---|
| Linux, x64 | `atlas-vscode-linux-x64-<version>.vsix` |
| Linux, arm64 | `atlas-vscode-linux-arm64-<version>.vsix` |
| macOS, Intel | `atlas-vscode-darwin-x64-<version>.vsix` |
| macOS, Apple silicon | `atlas-vscode-darwin-arm64-<version>.vsix` |
| Windows, x64 | `atlas-vscode-win32-x64-<version>.vsix` |
| Windows, arm64 | `atlas-vscode-win32-arm64-<version>.vsix` |

**A remote window needs the package of the remote computer.** The extension runs there, for example in WSL, in a container or on a computer that you reach through SSH. VS Code can install the package of a different platform with no error, but then the chat does not work.

To install a package, run **Extensions: Install from VSIX...** in VS Code. The packages are not on a marketplace. [Development](#development) tells how to build them.

**The programs have no signing certificate.** macOS can block the program, or tell you that it cannot check the developer. Windows can show a SmartScreen warning, or an antivirus program can stop the program. Then the chat shows that the program did not start. Nobody has tested the packages in VS Code on macOS or Windows yet.

**One test with the real model.** The package for Linux x64 changed one file in VS Code 1.151.1, with the 4.0 endpoint and the real model. [The report](https://github.com/inferstep/ATLAS/blob/main/docs/reports/4.0/extension-acceptance.md) gives the steps and the limits of this test.

## Chat

The chat needs three things:

* **The harness program.** The extension starts `bin/atlas-harness` in its own folder, one time for each message. Each [package](#packages) has the program for one platform. Without the program, the chat tells you that this build does not contain it.
* **The key of the endpoint.** The extension uses the environment variable `ATLAS_API_KEY`. When VS Code does not have this variable, the extension runs `atlas key` in the folder of the setting `atlas.installationFolder`. It gives the key only to the program and does not save it.
* **An open folder on disk.** The first folder of the window is the workspace. The program changes no file outside it.

The model has five tools: `list_files`, `read_file`, `write_file`, `edit_file` and `delete_file`. There is no tool that runs a command.

The setting `atlas.permissionMode` tells when a tool asks you first:

| Tool | `default` | `accept-edits` | `yolo` |
|---|---|---|---|
| `list_files`, `read_file` | No | No | No |
| `write_file`, `edit_file` | Yes | No | No |
| `delete_file` | Yes, each time | Yes, each time | No |

**Allow for Session** permits the tool until you start a new conversation. A deletion does not offer it.

**Stop** ends the task. A change that a tool made before the stop stays.

## Status bar

The extension asks the endpoint for its state at a set interval, and at once after **ATLAS: Refresh Status**:

* **ready** — the endpoint and its engine answer.
* **starting** — the endpoint answers, but the engine does not answer yet.
* **not reachable** — no answer in 10 seconds, or an answer that the endpoint does not give.

The endpoint asks for no key on this route.

## Saved turns and test message

Two commands show their result in the output channel **ATLAS Debug**. They run the installed `atlas` command, so [install ATLAS](https://github.com/inferstep/ATLAS#readme) on the same computer first. In a remote window, that is the remote computer.

* **ATLAS: Show Saved Turns** shows the output of `atlas record`: the turns of the session that saved a turn last.
* **ATLAS: Send Test Message** asks for one message and sends it with `atlas chat` to the endpoint of `atlas.proxyUrl`. It shows the message, each tool call, each tool result, the reply and the saved turn. The tools work in a temporary folder, not in your workspace.

Set `atlas.installationFolder` to the folder where ATLAS is installed. In that folder, `atlas` finds the key and the saved turns of the installation. When a command fails, the channel shows the reason.

The commands do not work in a window on native Windows, because `atlas chat` uses functions that Windows does not have.

## Diff review

* A permission prompt for `write_file` or `edit_file` offers **View Diff**. It shows the change that the extension expects from the file on disk.
* After a successful change, the tool chip offers **View change**. It shows the exact text of the file before the call and after it, in each permission mode.
* There is no **View change** when the old file is larger than 1 MiB (1,048,576 bytes), is not UTF-8 text or cannot be read. The change of the file itself still succeeds. A deletion also has no **View change**.
* A prompt for `delete_file` has no diff.

## How it works

The status bar uses one route of the endpoint: `GET /ready`. It reads only the status code: 200 is ready, 503 is starting, and each other result is not reachable.

The chat sends no request itself. The harness program sends the requests to the endpoint and runs the tools. The extension gives it the task and your answers, and shows its events. The two exchange JSON lines on the standard input and output. [The README of the program](https://github.com/inferstep/ATLAS/blob/main/clients/harness/README.md) describes them. The address and the key go to the program in its environment, because other users of the computer can read the arguments of a program.

The saved turns and the test message use `atlas record` and `atlas chat --json`. The extension looks for `atlas` on `PATH` and then in `~/.local/bin`.

## Settings

* `atlas.proxyUrl` — base URL of the ATLAS endpoint (default `http://127.0.0.1:8090`). IPv4 on purpose: the endpoint binds `127.0.0.1` only, so `localhost` hangs on hosts whose resolver returns `::1` first.
* `atlas.installationFolder` — absolute path of the folder where ATLAS is installed. The chat and the two commands above run `atlas` in this folder. When it is empty, `atlas` runs in your home folder.
* `atlas.permissionMode` — `default` / `accept-edits` / `yolo`, see [Chat](#chat). A change starts with the next message.
* `atlas.statusBar.enabled`, `atlas.statusBar.pollIntervalSec` — the status bar and its poll interval

`atlas.proxyUrl`, `atlas.installationFolder` and `atlas.permissionMode` are machine-wide: a workspace or folder setting cannot change them. The JetBrains plugin also keeps the address, the installation folder and the permission mode at the application level. So every folder uses the same endpoint address.

## Commands

* `ATLAS: Open Chat`
* `ATLAS: Cancel Current Turn`
* `ATLAS: New Conversation`
* `ATLAS: Refresh Status`
* `ATLAS: Status Menu`
* `ATLAS: Show Saved Turns`
* `ATLAS: Send Test Message`

## Known limitations

* There is no package for Alpine Linux or for a 32-bit computer.
* The chat uses only the first folder of the window.

## Development

The commands need Node.js 22 or later and Go 1.26.12.

```bash
npm ci --ignore-scripts
npm run compile   # type-check + lint + bundle
npm test          # vitest unit tests
```

This command builds the six packages in `build/packages/` and checks them:

```bash
bash scripts/package.sh
```

It also builds the harness program for each platform in `build/programs/<target>/`. To use the chat from the source files, copy the program of your computer into `bin/`. The command removes the folder `bin/`, so copy the program after it. Git ignores `bin/` and `build/`.

Press `F5` in VS Code to launch an Extension Development Host for testing against a live endpoint (`atlas serve`).

## Layout

```
src/
├── extension.ts      # activate(), command registration
├── client/           # client of the status route, start of the atlas command and the harness program, line types
├── session/          # the running task, history, permission flow
├── ui/               # chat webview, status bar, debug view, diff provider
└── util/             # error text for the log
scripts/              # build and check of the packages
media/                # webview assets, the Activity Bar glyph and the manifest icon
test/                 # vitest unit tests + mock proxy fixture
```
