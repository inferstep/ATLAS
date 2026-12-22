# ATLAS VS Code Extension

A VS Code extension for [ATLAS](https://github.com/inferstep/ATLAS). It shows the state of the ATLAS endpoint in the status bar. It can also show the saved turns of the endpoint and send one test message.

**Status: Work in progress.** Tracking [issue #35](https://github.com/inferstep/ATLAS/issues/35). The status bar, the saved turns and the test chat work with the 4.0 endpoint. The chat view, the permission flow, the diff review and the workspace-mismatch warning are in the code and wait for the harness.

> **This build has no chat.** ATLAS 4.0 removed the 3.x agent loop, so a message ends at once with a notice. The chat comes back with the harness of ATLAS 4.0 ([#1180](https://github.com/inferstep/ATLAS/issues/1180)). If you use ATLAS 3.x, keep the extension of 3.x.

## Status bar

The extension asks the endpoint for its state at a set interval, and at once after **ATLAS: Refresh Status**:

* **ready** — the endpoint and its engine answer.
* **starting** — the endpoint answers, but the engine does not answer yet.
* **not reachable** — no answer in 10 seconds, or an answer that the endpoint does not give.

The endpoint asks for no key on this route, so the extension has no key setting.

## Saved turns and test chat

Two commands show their result in the output channel **ATLAS Debug**. They run the installed `atlas` command, so [install ATLAS](https://github.com/inferstep/ATLAS#readme) on the same computer first. In a remote window, that is the remote computer.

* **ATLAS: Show Saved Turns** shows the output of `atlas record`: the turns of the session that saved a turn last.
* **ATLAS: Send Test Message** asks for one message and sends it with `atlas chat` to the endpoint of `atlas.proxyUrl`. It shows the message, each tool call, each tool result, the reply and the saved turn. The tools work in a temporary folder, not in your workspace.

Set `atlas.installationFolder` to the folder where ATLAS is installed. In that folder, `atlas` finds the key and the saved turns of the installation. When a command fails, the channel shows the reason.

The commands do not work in a window on native Windows, because `atlas chat` uses functions that Windows does not have.

## Diff review

This part has no effect until the chat comes back.

* Permission prompts for `write_file` / `edit_file` / `structural_edit` / `insert_after` offer **View Diff** — a side-by-side preview predicted client-side from the local file (`structural_edit` results carry no content, so its predictions use a best-effort selector splice and are labeled approximate; `insert_after` names a line number rather than text to match, so its preview is exact).
* After a successful edit, the tool chip offers **View change** — the exact applied diff (pre-call snapshot vs on-disk), which also compensates for approximate `structural_edit` predictions. Falls back to `edit_file`'s server-computed `diff_preview` when the file is not readable in this workspace.
* `move_file` / `delete_file` / `run_command` prompt without a diff.

## How it works

The status bar uses one route of the endpoint: `GET /ready`. It reads only the status code: 200 is ready, 503 is starting, and each other result is not reachable.

The saved turns and the test chat use no route from the extension. The extension starts `atlas record` and `atlas chat --json` and shows their output. It looks for `atlas` on `PATH` and then in `~/.local/bin`. It reads no file of the endpoint and holds no key: the `atlas` command does that work.

The chat view, the turn manager, the permission flow and the SSE parser stay for the harness of ATLAS 4.0. Until then, the chat uses a client that ends each turn with a notice and sends nothing. A deletion (`one_time_only`) is never answered automatically and offers no "Allow for Session"; a command is shown whole in the chat card.

## Settings

* `atlas.proxyUrl` — base URL of the ATLAS endpoint (default `http://127.0.0.1:8090`). IPv4 on purpose: the endpoint binds `127.0.0.1` only, so `localhost` hangs on hosts whose resolver returns `::1` first.
* `atlas.installationFolder` — absolute path of the folder where ATLAS is installed. The two commands above run `atlas` in this folder. When it is empty, they run it in your home folder.
* `atlas.permissionMode` — `default` / `accept-edits` / `yolo`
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

* There is no chat until the harness of ATLAS 4.0 is in the extension ([#1180](https://github.com/inferstep/ATLAS/issues/1180)).

## Development

```bash
npm install
npm run compile   # type-check + lint + bundle
npm test          # vitest unit tests
```

Press `F5` in VS Code to launch an Extension Development Host for testing against a live endpoint (`atlas serve`).

## Layout

```
src/
├── extension.ts      # activate(), command registration
├── client/           # client of the status route, start of the atlas command, sse parser, event types
├── session/          # turn lifecycle (session_id, history, permission flow)
├── ui/               # chat webview, status bar, debug view, diff provider
├── workspace/        # workspace-mismatch heuristic
└── util/             # error texts
media/                # webview assets, the Activity Bar glyph and the manifest icon
test/                 # vitest unit tests + mock proxy fixture
```
