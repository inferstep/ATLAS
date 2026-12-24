# ATLAS JetBrains Plugin

A JetBrains IDE client for the [ATLAS](https://github.com/inferstep/ATLAS) endpoint. You chat in the IDE, and the model reads and changes the files of your project. The plugin also shows the state of the endpoint in the status bar, shows the saved turns of the endpoint and sends one test message.

The work on the plugin is tracked in [issue #35](https://github.com/inferstep/ATLAS/issues/35) and [issue #1180](https://github.com/inferstep/ATLAS/issues/1180).

## Chat

The chat is in the tab **Chat** of the ATLAS tool window. For each message, the plugin starts the harness program ([`clients/harness`](../../harness/README.md)). The program talks to the endpoint and runs the tools.

**The workspace is the project folder.** The program reads and changes files only in this folder. A project that has no folder on the disk cannot chat.

**The model has five tools:** `list_files`, `read_file`, `write_file`, `edit_file` and `delete_file`. It cannot run commands.

**The permission mode tells when the program asks you.** Set it above the chat or in **Settings > Tools > ATLAS**. A change starts with the next message.

| Mode | What asks |
|---|---|
| `default` | Each write, edit and deletion asks. |
| `accept-edits` | Writes and edits do not ask. Each deletion still asks. |
| `yolo` | Nothing asks. |

**Allow for session** allows more calls of the same tool until you start a new chat. It never covers a deletion.

**The key** comes from the environment variable `ATLAS_API_KEY` of the IDE. When the variable is not set, the plugin runs `atlas key` in the **Installation folder** of the settings. The plugin gives the address and the key to the program only in its environment, and it saves the key nowhere.

**The program is part of the plugin package.** There is one package for all platforms. It has the program for Linux, macOS and Windows, each for x64 and arm64, and the plugin starts the program of your computer. On another platform, the chat tells you that there is no program for it. [Building and running](#building-and-running) tells how to build the package.

**The programs have no signing certificate.** macOS can block the program, or tell you that it cannot check the developer. Windows can show a SmartScreen warning, or an antivirus program can stop the program. Then the chat shows that the program did not start. Nobody has tested the plugin in an IDE on macOS or Windows yet.

## Saved turns and test chat

Two actions in the Tools menu show their result in the tab **Debug** of the ATLAS tool window. They run the installed `atlas` command, so [install ATLAS](https://github.com/inferstep/ATLAS#readme) on the same computer first.

* **ATLAS: Show Saved Turns** shows the output of `atlas record`: the turns of the session that saved a turn last.
* **ATLAS: Send Test Message** asks for one message and sends it with `atlas chat` to the endpoint address of the settings. It shows the message, each tool call, each tool result, the reply and the saved turn. The tools work in a temporary folder, not in your project.

Set **Settings > Tools > ATLAS > Installation folder** to the absolute path of the folder where ATLAS is installed. In that folder, `atlas` finds the key and the saved turns of the installation. The chat uses the same folder to get the key. When the setting is empty, `atlas` runs in your home folder. When a command fails, the tab shows the reason.

The actions do not work on native Windows, because `atlas chat` uses functions that Windows does not have.

## Compose and Jewel in the tool window

The chat panel is a Jewel Compose panel in a Swing tool window (`src/main/kotlin/com/inferstep/atlas/ui/AtlasToolWindowFactory.kt`). It follows the IDE theme through `SwingBridgeTheme`, and it renders the assistant's text with Jewel's Markdown renderer (`src/main/kotlin/com/inferstep/atlas/ui/AtlasChatPanel.kt`).

`SwingBridgeTheme` gives no Markdown styling. `ProvideMarkdownStyling(project)` gives it, in the `transcript` function of the chat panel. Without that call, the first assistant entry throws `IllegalStateException: No MarkdownStyling defined`, and the panel shows no more updates.

`composeUI()` only adds a *compile-time* dependency. Without the matching `<depends>com.intellij.modules.compose</depends>` in the descriptor the tool window throws `NoClassDefFoundError: androidx/compose/ui/awt/ComposePanel` on a product that does not enable Compose for other plugins, PyCharm 2026.1 among them, even though the class is in its distribution.

Jewel's Markdown renderer is reached by **module name, not by plugin id.** The `intellij.platform.jewel.markdown.*` modules ship in every 2026.1 product, but a `<depends>` takes a plugin id and these are content modules: `<depends>intellij.platform.jewel.markdown.core</depends>` names nothing and makes the platform refuse to load the plugin. The platform's own descriptor declares `intellij.platform.compose.markdown` with `visibility="public"` (in `lib/product-backend.jar` as `META-INF/plugin.xml` on IDEA 2026.1.3 and `META-INF/PythonPlugin.xml` on PyCharm 2026.1), and that one module pulls in Compose plus every Jewel Markdown module. So the descriptor says `<dependencies><module name="intellij.platform.compose.markdown"/></dependencies>`.

The build side names the modules too, because `bundledModule` attaches the jar of the module it is given and not that module's declared dependencies: the aggregator `intellij.platform.compose.markdown` carries no classes of its own, so `intellij.platform.jewel.markdown.core` and `intellij.platform.jewel.markdown.ideLafBridgeStyling` are declared for the compiler.

`AtlasToolWindowFactoryTest` guards the descriptor: it fails when the `<depends>` on `com.intellij.modules.compose` is missing, and when a `<depends>` names an `intellij.platform.jewel` module, which disables the plugin.

## How it works

The plugin asks the endpoint for its state with `GET /ready` (see `docs/reference/API.md`) and shows the answer in the status bar. It sends no other request itself: the harness program sends the requests of the chat.

The saved turns and the test chat use no route from the plugin. The plugin starts `atlas record` and `atlas chat --json` and shows their output. It looks for `atlas` on `PATH` and then in `~/.local/bin`. It reads no file of the endpoint: the `atlas` command does that work.

The layout mirrors `clients/extensions/vscode/`, which is the reference IDE client.

## The protocol and client layer

Two packages, both deliberately free of any `com.intellij` import, so they compile and run on a plain JVM and are tested with plain JUnit:

```
src/main/kotlin/com/inferstep/atlas/protocol/Types.kt      # the JSON lines of the harness program
src/main/kotlin/com/inferstep/atlas/client/AtlasClient.kt  # Ktor client for /ready
```

`ProtocolIsolationTest` enforces the no-IntelliJ rule mechanically: the plugin module compiles the platform onto the same classpath, so a stray `import com.intellij.…` would build, pass review, and quietly take the layer hostage.

**Events are decoded on demand.** An event is `{"type":"<name>","data":{…}}`, and `data` stays a raw `JsonElement` until a caller asks for a payload shape with `event.payloadOrNull<TextPayload>()`. An unknown event type changes nothing in the chat and does not stop the task. Every payload field has a default, so a new field does not break the plugin.

### Why Ktor is pinned to 3.4.3

**Ktor must not be bumped past 3.4.3 while the plugin targets IntelliJ Platform 2026.1.** Ktor 3.5.0 moved to kotlinx-coroutines 1.11.0, which hoisted `Job.invokeOnCompletion$default` onto the `Job` interface (JVM default methods). IntelliJ Platform 2026.1 bundles kotlinx-coroutines 1.10.2 (as `1.10.2-intellij-1`), where that synthetic lives in `Job$DefaultImpls` — so the first request Ktor issues against the platform's coroutines fails with `NoSuchMethodError: 'kotlinx.coroutines.DisposableHandle kotlinx.coroutines.Job.invokeOnCompletion$default(...)'`.

The plugin must use the platform's coroutines: shipping a second copy inside the plugin jar would shadow the platform's and is exactly the two-runtime hazard the build excludes against. 3.4.3 is the newest Ktor built against coroutines 1.10.2, so it is the newest one that runs here. `.github/dependabot.yml` ignores `io.ktor:*` at `>= 3.5.0` for this tree, and the mock-proxy tests below fail loudly if the pin is ever moved.

That same incompatibility is why the tests declare no coroutines dependency of their own: the `test` task runs against the platform's coroutines, exactly as the plugin does in the IDE. A second, newer copy on the test classpath would have hidden the bug above instead of catching it.

## The chat code

```
src/main/kotlin/com/inferstep/atlas/session/HarnessClient.kt   # starts the harness program and speaks its line format
src/main/kotlin/com/inferstep/atlas/session/TurnManager.kt     # one turn: history, allowlist, cancel
src/main/kotlin/com/inferstep/atlas/session/PermissionFlow.kt  # the open prompts and their answers
src/main/kotlin/com/inferstep/atlas/session/ChatSession.kt     # the transcript and the controls
src/main/kotlin/com/inferstep/atlas/session/TurnClient.kt      # the client interface, which a test can fake
src/main/kotlin/com/inferstep/atlas/session/DoneOutcome.kt     # done.status and done.reason, as the banner shows them
src/main/kotlin/com/inferstep/atlas/session/ToolSummary.kt     # the one-line answer a tool chip shows
src/main/kotlin/com/inferstep/atlas/ui/AtlasChatPanel.kt       # the panel: a renderer of ChatSession's state
```

None of `session/` imports `com.intellij` or Compose, so the whole conversation is exercised under plain JUnit and the panel only lays it out. `ProtocolIsolationTest` enforces that for this package too.

**One process runs one task.** `HarnessClient` starts the program with no shell and no arguments. It sends the task as one line and keeps the input open for the permission answers. [`clients/harness/README.md`](../../harness/README.md) is the source of truth for the format.

**History and the session allowlist live in the plugin**, because the program ends with its task. Each task carries the most recent 40 messages as plain text and the tools that the user allowed for the session.

**Only the user answers a prompt.** The program decides when to ask, and the plugin opens a prompt for each request.

**Cancel closes the input of the program.** The program then changes no more files and ends with the status `stopped`. When it does not end in 5 seconds, the plugin ends the process. While the plugin still reads the key, Cancel ends `atlas key` at once and the program does not start. When the project closes, the plugin ends the process at once. A cancelled turn keeps the text that it had produced in the history.

**The connection is a setting with an environment fallback.** Settings → Tools → ATLAS holds the endpoint URL, permission mode and status-bar interval. A blank URL falls back to `ATLAS_PROXY_URL`, the variable the TUI and `atlas doctor` use.

## The diffs and the workspace

```
src/main/kotlin/com/inferstep/atlas/session/EditPreview.kt        # the change of a call, before and after it
src/main/kotlin/com/inferstep/atlas/session/Workspace.kt          # reads inside the root, for a prompt
src/main/kotlin/com/inferstep/atlas/ui/AtlasDiffViewer.kt         # the IDE's own side-by-side diff
```

Everything that decides what to show is in `session/`, so it runs under plain
JUnit; `ui/AtlasDiffViewer.kt` only opens the window.

**A prompt offers the predicted change.** Before a write is approved, the card can
offer the *predicted* change: `predictEdit` computes it from the file as it is
now — `write_file` exactly, and `edit_file` exactly when `old_str` matches once.

**View change shows the exact change, in each permission mode.** After a
`write_file` or `edit_file` call succeeds, the tool row offers **View change**. The
result of the program holds the text before the change, and `predictEdit` computes
the new text from it. The plugin does not read the file for this view.

**Some changes have no View change.** The program gives no old text when the old
file is larger than 1 MiB (1,048,576 bytes), is not UTF-8 text or cannot be read. The
change of the file itself still succeeds. A deletion also has no **View change**.

**The diff itself is the platform's.** `AtlasDiffViewer` builds a
`SimpleDiffRequest` from the two texts and hands it to `DiffManager`, so the
panes are the IDE's own diff viewer, with its theme and its whitespace and
collapse actions. The target's file name picks the `FileType`, so both sides get
the IDE's syntax highlighting; an extension the IDE does not know degrades to
plain text rather than failing.

**The program's changes reach the IDE's VFS.** The plugin refreshes the changed
path after every successful write, edit and deletion, so the project view and an
open editor show the new state without a manual refresh.

**The diff window has no test.** The session suites cover the predictions and
the changes, and `AtlasWorkspaceRefreshTest` covers the VFS refresh. The
diff window (`AtlasDiffViewer`) was checked by hand
([Smoke-test status](#smoke-test-status)).

## The IDE integration

```
src/main/kotlin/com/inferstep/atlas/ide/AtlasProjectService.kt      # one session, one connection, one status refresh signal
src/main/kotlin/com/inferstep/atlas/ide/AtlasCommand.kt             # runs the installed `atlas` command
src/main/kotlin/com/inferstep/atlas/settings/AtlasSettings.kt      # persisted URL, installation folder, permission mode and poll interval
src/main/kotlin/com/inferstep/atlas/settings/AtlasConfigurable.kt  # Settings → Tools → ATLAS
src/main/kotlin/com/inferstep/atlas/ui/AtlasStatusBarWidget.kt     # /ready polling and the click menu
src/main/kotlin/com/inferstep/atlas/ui/AtlasNotifier.kt            # permission and error notifications
src/main/kotlin/com/inferstep/atlas/ui/AtlasActions.kt             # commands registered in plugin.xml
src/main/kotlin/com/inferstep/atlas/ui/AtlasDebugView.kt           # the saved turns and the test chat in the tab "Debug"
```

**One session per project.** `AtlasProjectService` owns the `ChatSession` and the workspace view. The panel, the status bar and the actions all use that one session, so closing the tool window does not forget a conversation, and Cancel or New Conversation works from the Tools menu even when the panel is closed. A turn is launched on the service scope rather than the Compose scope, which is why closing the panel does not abort it.

**Settings are the source of the connection.** `AtlasSettings` persists the endpoint URL, the installation folder, the permission mode and the status-bar poll interval in `atlas.xml`. A blank URL follows `ATLAS_PROXY_URL`. Applying settings publishes a message-bus event; each project service publishes the new connection, and the panel's header and the status bar observe it. The permission-mode chips in the panel write the same setting rather than a second, panel-local mode.

**The status bar polls `/ready`.** Only the status code counts, because the endpoint sends no body. 200 shows `ATLAS`. 503 shows `ATLAS · starting`: the endpoint runs, but its engine does not answer yet. Each other status, a time-out or no answer shows `ATLAS · offline`. The time limit is 10 seconds, because the endpoint itself waits up to 5 seconds for its engine before it answers 503. Polling pauses while a turn streams and refreshes when it ends; the interval is settable from 5 to 3600 seconds. **ATLAS: Refresh Status** polls at once. Clicking the item opens the common actions in a popup.

**Notifications mirror the two things that can wait for the user.** A `permission_request` opens the inline card. It also opens a native notification, but not when the chat is in front: the tab **Chat** shows in the tool window, and the IDE window of the project is active. The notification would then cover the card. The plugin decides this when the prompt arrives, so to hide the chat later gives no notification. The notification has **View Diff** (when a prediction exists), **Allow Once**, **Allow for Session** (not for a deletion) and **Deny**; the first answer wins. A new error notice opens an error notification with **Open Chat** and **Settings**. The notifier observes `ChatSession.state`, not the panel, so a closed tool window does not silence a prompt.

**Actions are the VS Code commands, with JetBrains names.** **ATLAS: Open Chat**, **New Conversation**, **Cancel Current Turn**, **Refresh Status**, **Show Saved Turns**, **Send Test Message** and **Settings** are in the Tools menu; Cancel, New Conversation and Settings are also tool-window title actions, and the status-bar menu carries the useful subset. Each delegates to `AtlasProjectService`, so it operates the same session the panel shows.

**The tool window draws its own icon.** `plugin.xml`'s `<toolWindow>` names `icons/toolwindow.svg`, a 13 x 13 mark — the size the platform draws a stripe button at — with a `_dark` file beside it that the platform selects by suffix, the same light/dark split as the 40 x 40 plugin icons. `AtlasToolWindowIconTest` holds the descriptor entry, both files at 13 x 13 with the mark's four steps, stem and dot, and the pair's shared geometry, so an edit to one theme cannot leave the other drawing a different mark. `scripts/check-distribution.sh` audits only the two `META-INF` plugin icons, so this test is what stands between a renamed file and the platform's default square.

**What the tests do not cover.** The descriptor test checks that the settings page, the status bar factory, the notification group and the actions are registered; `AtlasClientTest` covers the `/ready` rules, and `AtlasConfigurableTest` and `AtlasProjectServiceTest` exercise the settings/service wiring under the platform test framework. The status bar's polling loop, the popup menus, the notification actions and the appearance of each surface have no test in a running IDE. [Smoke-test status](#smoke-test-status) tells which of them were checked by hand.

## Hardening and release (Stage 6)

Stage 6 turns "works here" into a release candidate. The built ZIP is checked
against every target product's binary surface, the archive itself is audited,
and the same checks run in CI.

### Plugin Verifier across the products

[JetBrains' Plugin Verifier](https://github.com/JetBrains/intellij-plugin-verifier)
reads the built ZIP and checks every class, method and extension point the
plugin names against each product build, without launching the IDE:

```bash
./gradlew verifyPlugin                                  # all four products, both lines
./gradlew verifyPlugin -PatlasVerifyProducts=pycharm     # one product, for a small runner
```

The property exists because the verifier downloads a full IDE distribution per
product and line, and a standard CI runner's disk cannot hold eight of them. CI
runs a matrix of four jobs, one product each, so every job is two downloads; a
local release run leaves the property unset and checks all eight.

| Product | 2026.1.5 | 2026.2.3 |
|---|---|---|
| IntelliJ IDEA | IU-261.27258.48 | IU-262.10968.63 |
| PyCharm | PY-261.27258.51 | PY-262.10968.92 |
| WebStorm | WS-261.27258.45 | WS-262.10968.77 |
| GoLand | GO-261.27258.47 | GO-262.10968.67 |

All eight reports say **Compatible**. The 2026.1 reports carry three
experimental-API usages (`Markdown`, `ProvideMarkdownStyling` and
`SwingBridgeTheme`); the 2026.2 reports add one deprecated usage (`Markdown`)
and carry the same three experimental ones.

The plugin compiles against 2026.1.3 and declares `sinceBuild = 261`, so the
2026.1 line is the supported baseline and 2026.2 is the current stable line
whose removals matter. The compile platform is deliberately **not** moved to
2026.2: building against it would let a 2026.1 IDE meet bytecode that names a
newer API. Verifying against a newer build is the forward-compatibility check.

### What the verifier found, and the fixes

- **`statusBarWidgetFactory` had no `id`,** so it did not match the string
  `AtlasStatusBarWidgetFactory.getId()` returns. The descriptor now sets
  `id="AtlasStatus"`, and the verifier's plugin-structure warning is gone.
- **`SimpleListCellRenderer.create(…)` is deprecated in 2026.2,** the
  `Customizer` overload as well as the `String` one. The permission-mode box
  now uses a small subclass of the renderer and overrides `customize()`,
  which is the class's own abstraction and not deprecated on either line.
- **Kotlin's compatibility mode generated delegating methods** in
  `AtlasToolWindowFactory` for `ToolWindowFactory`'s default methods, and the
  verifier read each copy as the plugin's own experimental or deprecated API
  usage. Compiling with `-jvm-default=no-compatibility` lets the platform's
  implementation be the only one; the six delegating methods, each reported as
  an override and an invocation, disappeared from both reports.
- **Jewel's Markdown composable, `ProvideMarkdownStyling` and
  `SwingBridgeTheme` remain reported.** All three are experimental API in
  2026.2 and the Markdown composable is deprecated
  there too. No plugin-visible replacement exists (see
  [Compose and Jewel in the tool window](#compose-and-jewel-in-the-tool-window)), so they stay, are reported, and are read at release rather than
  muted.

The task fails on compatibility warnings and problems,
internal/override-only/non-extendable API, scheduled-for-removal API,
plugin-structure warnings, missing dependencies and an invalid plugin. Deprecated and experimental reports do not fail it: a new
deprecation should not block a release, while a structural defect or an API the
next line removes should.

### Packaging audit

`scripts/check-distribution.sh` reads the built ZIP the way a user installs it
and fails when it contains the wrong id, no numeric version, a missing plugin
icon or one that is not 40 x 40, a bundled coroutine or Kotlin stdlib jar, a
missing transport jar, a duplicate jar name, a test class, a harness program that
is missing, not executable or there twice, no license text, or a checkout file such as `.env`, `secrets/` or a key. It is a script rather than a Gradle task so
it can also be pointed at a downloaded CI artifact:

```bash
bash scripts/check-distribution.sh
bash scripts/check-distribution.sh build/distributions/jetbrains-plugin-0.1.0.zip
```

### CI

`.github/workflows/jetbrains-plugin.yml` keeps the gate and lock jobs and adds:

- a `verify-plugin` matrix of four jobs, one product each (two IDE downloads
  per runner), with the verifier report uploaded whether it passed or failed;
- a step that builds the six harness programs before the gate;
- a distribution-contents step after the gate, and the built ZIP uploaded as
  an artifact.

The gate job, the verifier jobs and the CodeQL Kotlin job share one Gradle
cache, with one key. CodeQL runs on almost each pull request and each push
to `dev`, so the cache stays in use. Its Kotlin build also downloads the
files that only the gate and the verifier need, so with the cache the gate
and verifier jobs send no request to Maven Central. The verifier jobs still
wait for the gate job (`build-and-test`) and restore the shared cache
without saving one of their own.

### Dependency verification

The lock file fixes the version of every dependency; it does not prove that the
bytes behind a version are the bytes that were reviewed. A verification file was
not adopted because Dependabot does not maintain it, so every dependency or
platform bump would need a hand regeneration and review.

### What Stage 6 does not prove

Four-way binary compatibility is checked (Plugin Verifier, in
`.github/workflows/jetbrains-plugin.yml`). No CI check launches an IDE. The chat
was checked on screen by hand in IntelliJ IDEA on Linux only
([Smoke-test status](#smoke-test-status)). Windows and macOS are untried.

## Tests

`./gradlew test` runs the suites in one JUnit Platform run: the `BasePlatformTestCase` suites (via the vintage engine) and the JVM suites (Jupiter). The platform suites — the tool window, the settings page and the project service — need the test framework but no IDE window; none of the suites needs an endpoint or the harness program:

| Class | What it covers |
|---|---|
| `TypesTest` | wire names and modes, unknown fields and unknown event types, and the documented `done.status` rule |
| `ProtocolIsolationTest` | the three IDE-free packages (`protocol`, `client`, `session`) import nothing from `com.intellij` |
| `AtlasClientTest` | the client against an in-process HTTP fixture: the state for 200, 503 and 404 with an empty body, a closed port, a server that never answers, and a `/ready` request with no `Authorization` header |
| `AtlasConnectionTest` | the documented default URL, the environment variable, and URL normalization |
| `AtlasNotifierTest` | notification content escapes markup while keeping the command or path text intact |
| `AtlasPromptNotificationTest` | a prompt gives no notification and stays open when the chat is in front, and gives one notification when it is not |
| `AtlasStatusBarTooltipTest` | the status-bar tooltip says that the engine does not answer yet, and escapes markup |
| `HarnessClientTest` | the client with a small script in place of the program: the task line, the environment, the events, a permission answer, a stop, a program that ignores the stop, and each way in which a program can fail |
| `TurnManagerTest` | the request shape, the 40-entry cap and the plain-text history, the allowlist on each turn, the busy guard, and cancel |
| `PermissionFlowTest` | a prompt for each request, also for a tool allowed for the session, allow-once/session/deny, first-answer-wins, a remote deny, turn-end cleanup, one-file-at-a-time deletions, and an answer that does not arrive |
| `ChatSessionTest` | streaming text into one entry, tool chips with their summaries, the done banner, live prompts, each permission mode, a project with no folder, cancellation, a reset during a turn, the exact change of a write and of two edits, a new file, a result without the old text, a deletion, a denied write, and the prediction a prompt carries |
| `EditPreviewTest` | the tools that name a path, then one table per tool: write_file and edit_file (exact, approximate, replace_all as a boolean, literal `$`), and every case that is not previewable |
| `WorkspaceTest` | reads inside the root, an absolute path or a `..` escape refused, and a missing or empty root reading nothing |
| `AtlasSettingsTest` | the URL precedence, the trimmed installation folder, the stored permission-mode wire names, and the poll-interval bounds |
| `AtlasConfigurableTest` | the settings page builds against the real application service, and Apply keeps the installation folder |
| `AtlasProjectServiceTest` | one service and one session per project, and a permission-mode write reaching both the setting and the session |
| `AtlasCommandTest` | where the `atlas` command comes from, the folder, arguments, input and output of a run, the time limit, and the text for each failure |
| `AtlasDebugViewTest` | the text of the tab "Debug" for the saved turns and the test chat, an action that does not block the UI thread, and a closed project that ends its command |
| `AtlasWorkspaceRefreshTest` | a new file and a deleted file outside the IDE are seen in the VFS after `refreshWorkspacePath` |
| `AtlasToolWindowFactoryTest` | the Compose panel mounts in a registered tool window, recreation keeps the project session, every action is registered, the transcript draws an assistant entry off screen with its Markdown styling, and the descriptor keeps the Compose module and the Stage 5 extensions |
| `AtlasToolWindowIconTest` | the descriptor gives the tool window an icon, both theme files are 13 x 13 with the mark's six shapes, and the pair differ only in fill |
| `DoneOutcomeTest` | the status/reason rules, including an absent status and a stream with no `done` at all |
| `ToolSummaryTest` | directory listings, capped listings, match counts, the generic fallbacks, and a shape it does not know |

The fixture (`MockProxy`) is a real server on `com.sun.net.httpserver`, so the transport is exercised for real — which is also what makes a Ktor bump past the pin fail here rather than in an IDE.

## Requirements

* JDK 21 (the Gradle toolchain pins 21; nothing else is installed for you)
* IntelliJ Platform 2026.1 or newer (`sinceBuild = 261`)
* Go 1.26.12, only to build the harness programs

The plugin is written in Kotlin 2.3.20 against the IntelliJ Platform 2026.1.3 SDK. Kotlin language and API levels are pinned to 2.3 because the IDE bundles the 2.3.x standard library; compiling against a newer level produces bytecode the platform cannot load.

The plugin uses the Compose runtime and Jewel modules bundled with IntelliJ Platform 2026.1.3: Compose Multiplatform 1.10.0 and Jewel 0.37. `composeUI()` supplies the Compose modules (including the runtime split) and, transitively, the Jewel widgets the plugin uses, and `bundledModule(...)` supplies Jewel's Markdown modules; nothing is packaged into the plugin. The build-side declaration is only half of it, though: `plugin.xml` depends on `com.intellij.modules.compose` and names `intellij.platform.compose.markdown` as a module, and that is what puts the classes on the plugin's classloader at runtime. `SwingBridgeTheme` maps the active Swing Look and Feel into the Compose content (`build.gradle.kts`, `src/main/resources/META-INF/plugin.xml`).

## Building and running

All commands run from `clients/extensions/jetbrains/`.

Build the harness program for the six platforms and copy the licence first. Gradle puts these files in the package, but does not make them. Without them, the plugin compiles and its tests pass, but the chat does not work:

```bash
bash ../../harness/build-programs.sh bin
cp ../../../LICENSE bin/LICENSE
```

Then use Gradle:

```bash
./gradlew build            # compile and assemble
./gradlew runIde           # launch a sandboxed IntelliJ IDEA with the plugin
./gradlew runPyCharm       # launch sandboxed PyCharm
./gradlew runWebStorm      # launch sandboxed WebStorm
./gradlew runGoLand        # launch sandboxed GoLand
./gradlew test             # the platform tool-window test and the protocol/client suite
./gradlew ktlintCheck      # Kotlin formatting and lint gate
./gradlew ktlintFormat     # apply the same rules
./gradlew buildPlugin      # build the distributable ZIP
./gradlew verifyPlugin     # Plugin Verifier, all four products on both lines
bash scripts/check-distribution.sh   # audit the built ZIP
```

`verifyPlugin` downloads two IDE distributions per product; pass
`-PatlasVerifyProducts=idea` (or `pycharm`, `webstorm`, `goland`) to check one
product, as the CI matrix does.

The ZIP in `build/distributions/` is installed with **Settings → Plugins →
Install Plugin from Disk**. It is not signed or published to JetBrains
Marketplace; publishing is a separate decision from this release check.

The four run tasks download a full IDE on first use, which is large and slow. They exist so the plugin can be smoke-tested against each product rather than assuming IDEA compatibility.

## Dependency locking

Every version the plugin is built and tested against is fixed in `gradle.lockfile`.
`build.gradle.kts` turns locking on, in strict mode, for the 26 configurations the gate
resolves — 26 of the 101 resolvable configurations of this build — so a version that moves
without a change to the lock file fails the build instead of being resolved quietly.

**The scope is those 26 configurations and no others, and that is deliberate.** Strict mode
fails a locked configuration that has no lock state, so a wider scope breaks tasks this gate
does not run. Measured on this tree with every resolvable configuration locked, resolving
`annotationProcessor` or `intellijPlatformLocal` — neither is resolved here, both are
resolved by other tasks — fails with `Locking strict mode: Configuration ':annotationProcessor'
is locked but does not have lock state.` Anything that makes the gate resolve one more
configuration has to name it in `gatedConfigurations` in `build.gradle.kts`; left out of that
list, it is left out of the lock.

**Five modules are ignored rather than locked:** `kotlinx-coroutines-bom`, `-core`,
`-core-jvm`, `-jdk8` and `-slf4j`. The build excludes them from every Ktor delivery (see [Why
Ktor is pinned to 3.4.3](#why-ktor-is-pinned-to-343)), and resolving a configuration's files
still resolves them, so the strict check demands a lock line for each — a line `--write-locks`
never writes, because the modules are not in the dependency graph. Without the ignore, one
`--write-locks` produces a lock the next strict build rejects with `Resolved
'org.jetbrains.kotlinx:kotlinx-coroutines-…' which is not part of the dependency lock state`.
The excluded Kotlin stdlib modules are not ignored: they are in the graph, so they are locked
like everything else.

**To renew the lock, run the gate form:**

```bash
./gradlew --no-daemon --write-locks ktlintCheck test verifyPluginProjectConfiguration buildPlugin
```

That resolves every locked configuration and writes `gradle.lockfile` without pulling the four
IDE distributions, which is why it is also the form the CI step runs: it renews the lock and
then holds the result against the committed file. The header inside the lock file itself names
`:dependencies --write-locks` instead — that resolves every resolvable configuration of the
build, including the four IDE downloads, and writes the same lock for everything the gate
builds.

A version that moves in `build.gradle.kts` has to carry the renewed lock with it. GitHub's
changelog of 24 June 2025 is that Dependabot can read and update `gradle.lockfile` in addition
to `build.gradle`, by default and with no command named; when one of its version bumps arrives
without the renewed lock, the CI lock step is what says so.

**What is not locked.** The configurations of the `runIde`-family tasks are outside the lock,
so which IDE build a sandbox run downloads is not fixed by it; the OS-specific installer never
reaches the lock file in any case, which records the OS-less line `idea:idea:2026.1.3`.
`verifyPlugin` and publishing have configurations of their own that are not locked either.
Locking has been built and renewed on Linux and on macOS 15.5 (arm64, OpenJDK 21), where the
strict gate passes and `--write-locks` writes the same lock file byte for byte. Windows is still
untried: no Windows build has been made. The IDE distributions Plugin Verifier downloads are
outside the lock entirely, so a verifier run resolves those from the platform's own repository.

## Smoke-test status

Each `runIde`-family task launches a sandboxed IDE with the built plugin, so the tool window can be checked in that product by hand. These are manual runs, not tests, and none of them is wired into CI.

The chat was checked by hand in IntelliJ IDEA 2026.1.3 on Linux. The plugin was installed from the built ZIP, with the real harness program and a scripted endpoint in place of a model. The check covered the panel, a file read, a write with "Allow Once", "Deny" and "Allow for session", the diff window, the notification, Cancel at an open prompt, and a project that closes at an open prompt.

One task ran with the real model. The plugin from the built ZIP changed one file in IntelliJ IDEA 2026.1.3 on Linux x64, with the 4.0 endpoint and "Allow Once". [The report](../../../docs/reports/4.0/extension-acceptance.md) gives the steps and the limits of this test.

These parts are not checked on screen: PyCharm, WebStorm and GoLand, Windows and macOS, the settings page and the debug view. The rule that a prompt gives no notification when the chat is in front is also not checked on screen. Plugin Verifier checks the **binary** compatibility with all four products.

## Kotlin style

`ktlint` is the Kotlin gate, and `clients/extensions/jetbrains/.editorconfig` is the single source of the rules it applies — there is no baseline file and no rule configuration in the Gradle build. Lines are limited to 100 characters, matching the other languages in this repository.

`scripts/ci/code_health.py` fails a new Kotlin file over 1,500 lines, and it does not read the files in `src/test/`. Kotlin function length and complexity are not measured yet (#981). Formatting is ktlint's concern.

## Layout

```
build.gradle.kts        # plugin module: IPGP, bundled Compose/Jewel, Ktor, Kotlin toolchain, ktlint
settings.gradle.kts     # root project
src/main/kotlin/        # Compose chat panel, the protocol layer, the endpoint client, the session layer
                        # with the harness client, the diff prediction, the project service,
                        # the settings, the status bar, notifications, actions and the debug view
src/main/resources/     # META-INF/plugin.xml, the light/dark plugin icons and the tool window's pair
src/test/kotlin/        # tool-window and icon tests, protocol/client suite, session and workspace suites,
                        # the atlas command and debug view tests, mock proxy
bin/                    # the harness programs that you build, one folder for each platform; git ignores it
scripts/                # the release ZIP audit
.editorconfig           # ktlint rules (single source)
```
