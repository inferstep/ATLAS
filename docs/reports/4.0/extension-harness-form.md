# One harness program for both editor extensions

Date 2026-12-22. Issue [#1179](https://github.com/inferstep/ATLAS/issues/1179). Part 8, section 8.8, row 2.18.
Research item X1 (Part 2a, section 2a.8).

**Result: both editors pass.** One small Go program did the work of the harness in VS Code and in IntelliJ IDEA.
The same program file ran in both. In each editor it did a read, an allowed write and a denied write.

A harness is the part of a coding client that sends requests to the model, runs the tools and asks the user for
permission. Here the harness program is called the core.

[ADR 0029](../../adr/0029-the-harness-of-an-extension.md) uses this result.

## Method

The trial used a copy of `dev` at commit `3f38a9f3b0999b48759e92d9269451fd9ced639c`. The trial code is not in the repository.

| Part | What it does |
|---|---|
| The core: one Go file of 253 lines, standard library only | It has the loop, the calls to the endpoint and two file tools: read and write. It asks before each write |
| The client in the VS Code extension, 39 lines of TypeScript | It starts the core, passes its events to the chat view and passes the answer of the user back |
| The client in the JetBrains plugin, 54 lines of Kotlin | The same |

An extension and the core exchange JSON lines: one JSON object on each line, on the standard input and output of the
core. The extensions have no loop, no call to the endpoint and no file tool.

The endpoint was `services/proxy/internal/endpoint/clientsmoke/smokeserve`, without a change. It is a scripted endpoint:
it gives fixed replies and uses no model. The core called `POST /v1/chat/completions` on it with a stream and an API key.

Each run used a new container with a virtual display, a new workspace and a new start of the scripted endpoint.
The workspace held `value.txt` with the text `blue-heron-42`. The tool `xdotool` moved the pointer, typed the text and
clicked. No code answered a permission prompt.

| Run | Task in the chat view | Pass rule |
|---|---|---|
| a | "Read value.txt and tell me the value." | The chat view shows the value of the file |
| b | "Write a greeting to note.txt.", then a click on the button that allows one write | The prompt shows, and the file then has the expected content |
| c | The same task, then a click on "Deny" | The file does not exist, and the final text is "The tool result did not hold the value." |

## What ran

| Item | VS Code | JetBrains |
|---|---|---|
| Editor | Visual Studio Code 1.151.1, commit `5333c1dd678257d8b3d71cbd683e0923ad2d3d0d`, x64 | IntelliJ IDEA 2026.1.3, open-source build `IC-261.25134.95`, x64 |
| SHA-256 of the editor package | `a640c30d7111d6d0bddf9e8aa3ebec9a9a541a43d2299453eb75ad77123f7d93` | `54d7938d7d892fc738890986b74115cf4ed11d7e74bac6888e912ecd783db837` |
| Base image | `ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09` | The same |
| Trial image, made on the server | `sha256:69b9c3e705b18693b08bc97ee9f7a5ab4b9adf0d5ebea9d05e76e55cefc28e5a` | `sha256:e446d0fdb8c27823f6f40727f6be31abedd58da7fe59b9163d34745865131080` |
| Build of the extension | `npm ci --ignore-scripts`, `npm run check-types`, `node esbuild.js` | `./gradlew --no-daemon prepareSandbox` with JDK 21 |
| Start of the editor | `code --no-sandbox --disable-gpu --disable-extensions --user-data-dir=/tmp/user --extensionDevelopmentPath=/x1/vscode --wait /work/demo` | `/opt/idea/bin/idea.sh /work/demo`, with the plugin folder of `prepareSandbox` |
| SHA-256 of the core, read in each run | `fb956110d1d0c404a0dc6fea5a9e777864c3faa195b25ced00d9afc9e188042e` | `fb956110d1d0c404a0dc6fea5a9e777864c3faa195b25ced00d9afc9e188042e` |

The patch with the trial code has the SHA-256 `2b9bcf29d4ae0e90ee347e1dba13c94f421ab1f670d5e3f3df5a861ae60477c8`.
The records are in the folder `gf1405-x1` on the development server: the patch, the logs, the requests and the screenshots.

## Observations

| Run | VS Code | JetBrains |
|---|---|---|
| a. Read | Pass. The chat view shows "The value is blue-heron-42." | Pass. The chat view shows the same text |
| b. Write, allowed | Pass. Before the click, `note.txt` did not exist. After the click on "Allow Once" it held "hello from ATLAS". The final text is "The value is written." | Pass. The same, with a click on "Allow once" |
| c. Write, denied | Pass. After the click on "Deny", `note.txt` did not exist. The final text is "The tool result did not hold the value." | Pass. The same |

`smokeserve` recorded the same statuses in each of the six runs: two requests `POST /v1/chat/completions`, each with
status 200. Each request had `"stream": true`.

### Screenshots

VS Code: the ATLAS chat view before the first task.

![VS Code: the ATLAS chat view before the first task](data/extension-harness-vscode-chat-view.png)

VS Code: the result of run a.

![VS Code: the result of run a](data/extension-harness-vscode-read.png)

VS Code: the permission prompt of run b, before the click.

![VS Code: the permission prompt of run b, before the click](data/extension-harness-vscode-prompt.png)

VS Code: the result of run b.

![VS Code: the result of run b](data/extension-harness-vscode-write.png)

VS Code: the result of run c.

![VS Code: the result of run c](data/extension-harness-vscode-denied.png)

IntelliJ IDEA: the ATLAS chat view before the first task.

![IntelliJ IDEA: the ATLAS chat view before the first task](data/extension-harness-jetbrains-chat-view.png)

IntelliJ IDEA: the result of run a.

![IntelliJ IDEA: the result of run a](data/extension-harness-jetbrains-read.png)

IntelliJ IDEA: the permission prompt of run b, before the click.

![IntelliJ IDEA: the permission prompt of run b, before the click](data/extension-harness-jetbrains-prompt.png)

IntelliJ IDEA: the result of run b.

![IntelliJ IDEA: the result of run b](data/extension-harness-jetbrains-write.png)

IntelliJ IDEA: the result of run c.

![IntelliJ IDEA: the result of run c](data/extension-harness-jetbrains-denied.png)

### Attempts that do not count

The records keep these attempts.

| Editor | What occurred | What followed |
|---|---|---|
| VS Code, run c | The server was busy with a build. The clicks came before the chat view was ready, and the core sent no request | The run was repeated with no change |
| JetBrains, first start | The standard build of IntelliJ IDEA showed its user agreement | The trial used the open-source build. The project owner accepted its terms for this trial |
| JetBrains, run a | The core did its work, but the chat view stopped before the answer. The next section gives the cause | The trial copy got a correction, and the run was repeated |
| JetBrains, run c | The clicks came before the editor was open, and the core sent no request | The run was repeated with no change |

The plan named the Gradle task `runIde`. That task starts the standard build of IntelliJ IDEA with its user agreement.
So the trial used the task `prepareSandbox`, which makes the same plugin folder, and started the open-source build.

In the JetBrains runs, the notice "ATLAS needs approval" of the plugin covered a part of the permission prompt.
The run closed the notice first. The click was on the prompt in the chat view.
The address at the top of that chat view is a saved setting of the plugin. The core used the address of the scripted
endpoint.

### A defect of the JetBrains plugin

The trial found a defect that `dev` has at commit `7276e890`. The chat view of the plugin draws the text of an answer
with the Markdown component of the editor. The plugin gives this component no style. The component then throws
"No MarkdownStyling defined", and the chat view shows no more events. Users do not see this now, because no harness
gives an answer yet. The trial copy has a correction of three lines in `AtlasToolWindowFactory.kt`. The repository needs
its own correction before or with [#1180](https://github.com/inferstep/ATLAS/issues/1180).

## Conclusions

- One program can be the harness of both extensions. The program file needs no change between the editors.
- The present chat view and permission prompt of each extension are sufficient for this. The JetBrains plugin needs the
  correction above.
- JSON lines on the standard input and output are sufficient for the events and for the answer of the user.

## The size of the core

A build of the core for each platform, without debug data:

| Platform | Size in bytes | Compressed with gzip |
|---|---|---|
| Linux x64 | 6,213,758 | 2,610,124 |
| Linux arm64 | 5,767,294 | 2,347,656 |
| macOS x64 | 6,325,120 | 2,631,623 |
| macOS arm64 | 5,849,890 | 2,420,049 |
| Windows x64 | 6,388,224 | 2,663,051 |
| Windows arm64 | 5,786,112 | 2,372,051 |

Only the Linux x64 build ran. The compressed sizes together are about 15 MB.

## What the trial does not show

- The work with a real model. The replies were fixed.
- macOS and Windows.
- A remote workspace, for example over SSH or in a development container.
- The signing of the program for macOS and Windows.
- The package for a marketplace. For JetBrains this includes one question: does the program stay executable after the
  editor unpacks the plugin?
- The standard build of IntelliJ IDEA, and the other JetBrains editors.
- More than one turn, more than one session and a cancelled turn.
