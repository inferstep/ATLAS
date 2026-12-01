# Part 2a: the commands and the interfaces

State: draft of 2026-11-17, after the owner's direction of the same day. Two reviewers read this part, and the author applied the findings. No reviewer read the correction of section 2a.8, the change for item 8 of section 2a.1 or section 2a.12.
The facts of section 2a.2 are from the code of the branch `dev` on 2026-11-17. Experiment E4 (Part 5, section 5.2) ran for this part.
No part of this design ran in ATLAS.

Terms of this part:

- **The endpoint**: the service of release 4.0 between a client and the model (Part 3).
- **A command**: a subcommand of the program `atlas` that a user types in a shell, for example `atlas serve`. It needs no full-screen display.
- **The terminal interface**: the full-screen program in `clients/tui` (the TUI). It is written in Go.
- **An extension**: the VS Code extension or the JetBrains plugin in `clients/extensions`.
- **An interface**: the terminal interface or an extension.
- **The core**: the endpoint and the commands. The core is the product.
- **The 3.x agent loop**: the part of release 3.x that does a complete task itself and runs the tools itself (Part 6, section 6.3). Release 4.0 deletes it.
- **A harness**: a program that sends a task to a model, runs the tool calls of the model, and repeats. OpenCode is a harness.

## 2a.1 The direction of the owner (2026-11-17)

1. The terminal interface changes from an agent harness to a tool for the endpoint. Its functions: a debug tool, a setup wizard and a configuration wizard.
2. The terminal interface can keep a very small harness. Its only purpose is a test that the installed parts work.
3. The terminal interface becomes a modular part. A user who does not want it does not install it and does not start it.
4. A user can do each task with commands only. The owner's example is `atlas --serve`, which gives the API key and the connection data for a client.
5. The setup gives a very good experience: the user connects the model, connects a client such as OpenCode, and changes settings.
6. The two extensions stay, mainly as harnesses. Their design changes so that they agree with the commands and do more than today.
   A correction of the same day: an extension is a harness for ATLAS. It does not use another AI product, such as GitHub Copilot.
7. Many architecture decision records (ADRs) document the change for external contributors (Part 8, section 8.7).
8. A second correction of the same day: each interface is fully separate from the core. The owner's word for this is a plugin.
   An interface is not necessary to run ATLAS, and nothing breaks when it is absent. No code of the core is in an interface.
   The default setup is the commands. So a wizard is not a necessary part.
   The interface work is separate, auxiliary work. The work on the extensions is not deprecated.

The product does not change: ATLAS is the layer between a harness and the model. The interfaces are an extra part.
Where item 8 does not agree with item 1, 3 or 5, item 8 applies.

## 2a.2 What the code of today shows

[MEASURED] Each fact is from a file of the branch `dev`, read on 2026-11-17.

| Fact | Source |
|---|---|
| The terminal interface is its own Go module. It imports no Go code of the proxy. | `clients/tui/go.mod` |
| It talks to the proxy with HTTP only. The chat pane uses `/v1/agent`, `/v1/permission` and `/cancel`. These are routes of the 3.x agent loop. | `clients/tui/internal/proxyclient/chat.go` |
| The pipeline pane and the events pane read `/events`. Release 4.0 keeps this route. | The same file |
| One pane ("raw demo") sends a request to `/v1/chat/completions` already. | The same file |
| Three files keep the event format by hand. A comment in each file says that the fields must agree. | `chat.go`, `atlas/events.py`, `services/proxy/server_events.go` |
| The command `atlas` with no argument starts the terminal interface. Without a terminal, it stops with an error. | `atlas/__main__.py` |
| `atlas tui` builds the terminal interface from the checkout, starts the proxy and moves the workspace bind. | `atlas/commands/tui.py` |
| The commands for the setup exist: `init` (install wizard), `onboard` (new model), `model`, `tier`, `config`, `doctor`, `upgrade`, `rollback`, `diagnostics`. | `atlas/__main__.py`, inventory section 1.12 |
| One token for each installation exists. `atlas init` makes it. The file has the mode 0600. Each service accepts it as `Authorization: Bearer`. | `atlas/token.py` |
| Each extension calls `/v1/agent`, `/cancel`, `/v1/permission`, `/ready`, `/version` and `/workspace`. The loop and the tools run in the proxy, not in the extension. | `atlasClient.ts`, `AtlasClient.kt` |
| Each extension has a chat view, an edit preview, a permission flow and a turn manager. | The file list of `clients/extensions` |

What the facts mean:

- The terminal interface is not tangled with the proxy in its Go code. It is tangled in three other ways: the routes of the 3.x agent loop,
  the event format that three files keep by hand, and the start and install commands.
- The parts for a debug view and a test chat exist: two panes read `/events`, and one pane uses `/v1/chat/completions`.
- The extensions are user interfaces of the 3.x agent loop. When the loop goes, an extension has no harness. A harness for an extension is new work (section 2a.8).

## 2a.3 The design: three layers, and each dependency goes one way

```
  layer 3   the interfaces (optional)     terminal interface, VS Code extension, JetBrains plugin
               | uses only
               v
  layer 2   the commands                  atlas serve, atlas connect, atlas doctor, atlas config, atlas model, ...
               | use only
               v
  layer 1   the endpoint (the product)    /v1/chat/completions, /v1/models, /ready, /version, /events, the request record
```

1. The endpoint knows no interface. A third-party client and an ATLAS interface are the same to it.
2. A command does the work. An interface shows a command, and it has no setup logic of its own.
   So each function of an interface is also available as a command.
   One exception: the harness of an extension (section 2a.8). It is a client, and it is the only interface code with tools and turn logic.
3. An interface uses only layer 2 and the public routes of layer 1. It reads no file of the endpoint, and it uses no private route.
   It imports no code of the core. The owner said this again on 2026-11-26: no Go code of the proxy touches the terminal interface.
4. The endpoint and the commands build, install and pass their tests with the top-level folder `clients/` absent. A CI job checks this (item 2.15).
   The same job fails when a file in `clients/` imports code of the core. So a machine checks the boundary in the two directions.
5. Each interface has its own folder, its own build, its own install step and its own release. The install of the endpoint does not install it.
6. The core does not start, build or import an interface. So the command `atlas` has no subcommand for an interface.
7. The core has no plugin system. An interface is a separate program that uses the public interface, as OpenCode does.

Rule 2 is the reason that the design needs no second implementation. The Go program starts the Python command with the option `--json`, and it shows the result.
Rule 4 makes "a user who does not want it does not need it" a fact that a machine checks.
Rules 2, 3 and 6 are the answer to the tangle of release 3.x: no logic of the core is in an interface, and no code of an interface is in the core.
The folders do not move in release 4.0: `clients/tui` for the terminal interface, `clients/extensions/vscode` and `clients/extensions/jetbrains` for the extensions.
The name `clients` says what an interface is: a client of the endpoint. A folder `plugins` would name a plugin system, and the core has none.
The terminal interface does not go into `clients/extensions`: it is a program of its own, not an extension of an editor.
A repository of its own for each interface is a candidate for the time after release 4.0 (Part 8, section 8.2). So a move of the folders now would be a first move before a second one.

## 2a.4 The public interface of the endpoint

| Route | Purpose | State today |
|---|---|---|
| `/v1/chat/completions`, `/v1/models` | The work of a client. | The plan of Part 3. |
| `/ready`, `/health`, `/version` | The state of the service and the version of the interface. | Exist. |
| `/events` | The event stream of the pipeline, for a debug view. | Exists. Part 6 keeps it in the package `events`. |
| The request record | The stored record of each turn: the stages, each candidate, each p, the checked facts and the times. With an explicit debug setting, also the request that the model got. | Part 3, and item 2.14 for the verifier fields. |

- One file defines the event format and the record format, with a version number. A contract test reads the file. No file keeps the format by hand.
- An interface reads the request record through the command `atlas record --json`. It does not open the file of the record.
- `/version` gives the version of the format. An interface that does not know the version says so, and it does not guess.
- The debug data are data of the user. They stay on the machine, and the API key protects them (section 2a.5).

**The format of the request record.** The owner ordered this plan on 2026-11-26, with the recommendations of the author. [DESIGN, not tested]

1. Each session has one record file in the data directory of the user, with owner-only permissions (Part 3, section 3.14).
2. Each turn adds one line to the file. Each line is one JSON object. This form has the name JSON Lines.
3. The line holds: the version of the format, the ids of the session, the task and the turn, the level, and how the turn ended.
   It holds each request of the turn, each stage that ran, each candidate with its p, each score of the turn verifier, each gate result, each repair and the checked facts.
4. Each timed part (the turn, a request, a stage, a score) has an id, the id of its parent, a start time and an end time.
5. An event of `/events` and a part of the line use the same field names. The line of a turn is the events of that turn and the summary of the turn.
6. The request that the model got is large, and it holds code of the user. The record stores it only with the explicit debug setting, in a second file of the session. The line holds its reference.
7. The first test is the contract test of item 2.15. Step T2 of section 2a.7 is the test with the debug view.

**An open trace format.** A trace is the record of the steps of one piece of work, with the time of each step. OpenTelemetry is an open standard for traces, and many tools can show its data.
[LIT, web sources read on 2026-11-26, no test] The names of OpenTelemetry for the work of a model (the "GenAI semantic conventions") have the status "Development". They are not stable.
[LIT, the same sources] The file form of OpenTelemetry also has the status "Development". Its form is JSON Lines. The network form is stable.

The recommendation of the author:

1. The request record of ATLAS is the stored format. Release 4.0 adds no OpenTelemetry library and no collector service to the core.
   The reasons: the fields that the benchmark and the debug view need have no standard name, and the standard names can change.
   A user installs nothing more, and the data stay on the machine.
2. Item 4 above gives each timed part the structure of an OpenTelemetry span. So a later export changes only names, and it needs no new measurement.
3. An export of the record to OpenTelemetry tools is a candidate after release 4.0 (Part 8, section 8.2). It is one command that reads the record.

## 2a.5 The commands

A user who wants no interface uses only this section.

| Command | What it does | Base in the code of today |
|---|---|---|
| `atlas init` | The first install: the hardware check, the model, the services, the API key. Each question has an option, so that a script can run it. | `commands/init.py`, `tier.py`, `model.py` |
| `atlas serve` | Starts the engine and the endpoint. Waits until `/ready` passes. Prints the connection data. | `compose.py`, `runtime.py` |
| `atlas connect <client>` | Prints the configuration block for a client. With `--write`, it writes the block (section 2a.6). | New. The block comes from the client profile. |
| `atlas doctor` | Checks the install. With `--live`, it runs the test task of section 2a.7 against the endpoint. | `commands/doctor.py` |
| `atlas config` | Shows, checks and changes the settings. | `commands/config.py`, `config_schema.py` |
| `atlas model`, `atlas onboard` | Lists, installs and changes the model. | `commands/model.py`, `onboard.py` |
| `atlas key` | Shows the API key. With `--new`, it makes a new key. The endpoint reads the key file on each request. A client that runs possibly needs a restart (not measured). | `token.py` |
| `atlas record` | Shows the request record of a session or of a turn. | New. It reads the request record. |
| `atlas chat` | The very small test harness of section 2a.7, as text in the shell. | New. |

**The output of `atlas serve`.** It prints four values, and then the command that connects a client:

```
ATLAS is ready.
  Base URL        http://127.0.0.1:<port>/v1
  API key         <the key>
  Model           <the model id>
  Context limit   <tokens>
Connect a client:   atlas connect <client>
```

With `--json`, the values come as one JSON object, with the path of the key file in the place of the key. A script and the terminal interface read this form.
`atlas serve` stays in the foreground and shows one line for each request. With `--detach`, it gives the shell back when the endpoint is ready.

**The API key.**

- The key for clients is a new, second secret. It is not the service token of today, because that token also opens the engine and the V3 service.
  A client gets access to the public routes of the endpoint only.
- The endpoint checks the key on each request, also on `127.0.0.1`. A page in a browser can send a request to a local port, and the key stops it.
  This changes Part 3, section 3.14, which had a key only for other addresses.
- The file rules of the service token stay: mode 0600, never in a log, never in the diagnostics. The key file has no line end.
- [MEASURED, experiment E4] OpenCode 2.2.7 sends the key of its configuration as `Authorization: Bearer` with each request.
  With a wrong key or no key, the client shows the error text of the endpoint and stops in about 1 second. It does not try again.
  [MEASURED, experiment E4] The client shows the text of our endpoint, not a text of its own.
  So the error text of the endpoint tells the user the fix. It names no client: "The API key is missing or wrong. Run `atlas key` to see the key."
- `/health`, `/ready` and `/version` need no key. They give no data of the user. A health check and `atlas serve` use them. Each other route needs the key.
- `atlas serve` prints the key only when its output is a terminal. In each other case, and with `--json`, it gives the path of the key file.
  The line for each request never has the key. So the key does not go into the log of a service manager.
- An interface gets the key from `atlas key`. It does not read the key file.
- `atlas connect` prints a block that holds the key only to a terminal. In each other case, it prints the reference form, or it stops with a message.
- `atlas doctor` reports the result of the key check, never the key. The request record never holds the `Authorization` header.

**The command `atlas record`.** It is the debug tool of each user and each contributor. It is not a tool of one team.
[INFERENCE] The pattern is usual for a server: the server stores a record of each request, and a command shows it.
A user reads why a turn was slow or wrong. A contributor reads what each stage did. A bug report can hold the record of one turn.

**The command `atlas` with no argument.** It prints the state of the service and the list of the commands. It needs no terminal, and it gives no error.
It does not start the terminal interface, as it does in release 3.x. The subcommand `atlas tui` leaves the core (rule 6 of section 2a.3).
The terminal interface starts with its own program name, `atlas-tui`.

## 2a.6 The configuration of the client

The rule of Part 2, section 2.8 was: ATLAS never edits the configuration of the client. The owner wants a smooth connection. The design keeps the two.

1. The default is as before: `atlas connect <client>` prints the block, and the user puts it into the file.
2. With `--write`, ATLAS writes the block. It does these steps in this order:
   it shows the file name and the lines that change, it asks for a "yes", it makes a copy of the file, and it writes.
   The file is the configuration file of the client for the user, not a file of a project. The client profile names its path.
   The copy has mode 0600, because the file of the client can hold other keys of the user.
   Each copy has a new name with the time. So a second write does not replace the copy of the first file.
   If the file does not exist, ATLAS makes it with mode 0600 after the "yes".
   ATLAS writes to a temporary file in the same directory, and then it renames that file. So a stop in the middle leaves no broken file.
   With `--json` and without `--yes`, the command gives the file name and the changed lines, and it writes nothing. With `--yes`, it writes.
   An interface that shows this step shows the first result, and it sends the second after the "yes" of the user.
3. ATLAS writes only its own provider entry. It changes no other key, and it does not set the default model of the client without a second "yes".
4. If ATLAS cannot read the file as data without a loss, it does not write. Examples: a file with comments, a file with an error. It prints the block.
5. `atlas connect <client> --remove` deletes the entry of ATLAS. If ATLAS set the default model of the client, it puts back the value from before.
   It changes nothing else.
   `--remove` obeys items 2 and 4. It puts back the default model only if the present value is still the model of ATLAS.
   ATLAS keeps the value from before in its own data directory.
6. The block puts a reference to the key into the file, not the key, when the client can read a reference.
   [MEASURED, experiment E4] OpenCode 2.2.7 reads `{file:<path>}` and `{env:NAME}`. The block for OpenCode uses `{file:<path of the key file>}`.
   So the user sets no variable in the shell, and a new key needs no change of the client configuration.
   For a client that reads only a variable, the block also prints the line that sets the variable.
   For a client that reads no reference, the block holds the key. ATLAS says this before the "yes".
7. The block is data of the client profile. The form of the block for an installed client version is a fact that the nightly drift watch checks (item 2.10).
   [MEASURED] The form that works with OpenCode 2.2.7 is `provider`, `npm`, `options`.
   Not tested: the documentation of the development branch has a different form (`providers`, `package`, `settings`).

## 2a.7 The terminal interface

The terminal interface is a plugin (section 2a.1, item 8). Release 4.0 plans two functions for it. Each function is a face on layer 2 or on the public routes.

| Function | What the user sees | What it uses | What of today it can use |
|---|---|---|---|
| The debug view | For each turn: the stages that ran, each candidate, each p of the turn verifier, the checked facts, the times and, with an explicit debug setting, the request that the model got. | `/events`, `atlas record --json` | The pipeline pane and the events pane. |
| The test chat | A small chat that sends a message to the endpoint and shows the reply with its debug view. | `atlas chat --json` | The display of the "raw demo" pane. |

**The wizards.** The first direction of the owner named a setup wizard and a configuration wizard. Item 8 of section 2a.1 makes the commands the default setup.
So release 4.0 plans no wizard. `atlas init` asks its questions in the shell, and `atlas connect` connects the client (section 2a.5).
A wizard is a possible later function of the terminal interface. Each step of the setup is a command with `--json`, so a wizard needs no change of the core.

**The plan for the terminal interface.** Release 4.0 changes the proxy much. The facts of section 2a.2 tell what that does to the terminal interface.
The chat pane stops, because its three routes leave. The pipeline pane, the events pane and the "raw demo" pane use routes that stay.
[DESIGN, not tested] No run of the terminal interface against an endpoint of release 4.0 exists.

| Step | When | Work | Pass |
|---|---|---|---|
| T1 | In the deletion series (item 2.8) | The chat pane and the start through `atlas` leave. The terminal interface gets its own start. | The terminal interface builds and starts, and it shows the events of one request against the endpoint of release 4.0. |
| T2 | Item 2.17 | The debug view. | For one recorded session, the view shows the data of `atlas record`. |
| T3 | Item 2.17 | The display of the test chat. | One message gets a reply, with its debug view. |
| T4 | After release 4.0 | The setup wizard and the configuration wizard. Each step starts a command with `--json`. | On a new machine, the wizard gets a user from the install to one reply in a client. Each step writes the same files as its command. |

Step T1 is the answer to one risk: the terminal interface does not work at all after the change of the proxy.
It is work of the deletion series, so the series does not leave an interface that does not build.

**The test chat is a very small harness.** Its purpose is the answer to one question: does the installed chain work, from the request to a tool call and back?

- It has a fixed list of 3 tools: list a directory, read a file, write a file. It has no shell tool.
- The harness is code of layer 2, and it is there one time: the command `atlas chat`. The Go program shows it, and it holds no tool and no turn logic.
- Its tools work only in a temporary directory that the harness makes. Each tool resolves the path, with each symbolic link, and it refuses a path out of that directory.
  The check is code. A rule in a prompt is not the protection. A test tries `..`, an absolute path and a symbolic link.
- The endpoint runs no tool for the test chat. The test chat is a client, and it runs its own tools, as each client does.
- It has no permission system, no undo, no project context and no stored session. A user who wants these uses a real client.
- `atlas doctor --live` runs the same harness with one fixed task: "Write a file, then read it." It reports each step:
  the connection, the result of the key check, the reply of the model, the tool call, the tool result, the stages of the pipeline, p of the verifier.
- The test chat has its own client profile file. So it also tests goal 4 of Part 2: a new client needs a data file, not new gate code.

**What leaves the terminal interface.** The chat pane of the 3.x agent loop, the permission prompts, the cancel call, the session store of the loop and the workspace bind.
They leave in the deletion series (Part 6, section 6.11).

## 2a.8 The extensions

**The direction.** The extensions stay, mainly as harnesses. Their design changes so that they agree with the commands.
The work on the extensions is not deprecated. Release 4.0 gives it more to do than release 3.x: a new harness, and the functions of the commands.

**The problem.** The harness of an extension is the 3.x agent loop in the proxy (section 2a.2). Release 4.0 deletes that loop.
So each extension needs a new harness.

**The correction of the owner (2026-11-17).** The first draft of this section had a second way for the harness.
In that way, the agent that the editor has (for example GitHub Copilot Chat) used the ATLAS endpoint as its model.
The owner removed this way. An extension is a harness for ATLAS. It needs no other AI product, no account for one and no plan for one.
The model of an extension is always the ATLAS endpoint.

**The design.**

1. The harness of an extension is code of ATLAS: a loop and a tool set for the files of the workspace. It calls `/v1/chat/completions` as a client.
2. The extension is a client of the public interface, as each other client. It has a client profile file. It uses no private route.
3. The parts that each extension has today stay: the chat view, the edit preview, the permission flow and the turn manager.
   They use the new harness in the place of the routes of the 3.x agent loop.
4. The decision of the author [DESIGN, not tested]: the loop and the tool set are written one time, not one time in TypeScript and one time in Kotlin.
   This part is the harness core: one program in the folder `clients/`. Each extension starts it and shows its work.
   The reason: one loop to read and to keep. In release 3.x, the loop also runs out of the extension, so the views of the extension have this form already.
5. The harness core is new code in the client layer. It is not the 3.x agent loop: it is not in the endpoint, the endpoint does not import it, and it runs no stage of the pipeline.
6. Each extension gets the functions of the commands first: the connection, the state of the service, the debug view of a turn and the test chat (step 1).
   These need no harness of the extension, because the test chat is the command `atlas chat`. They agree with the terminal interface.
7. The code of an extension that calls `/v1/agent`, `/v1/permission`, `/cancel` and `/workspace` leaves in the deletion series. No removed code stays on `main`.
8. The release of the core does not wait for an extension. Until its harness passes its acceptance, an extension has a release with step 1 only, or no release for 4.0.
   A user of ATLAS 3.x keeps the extension of release 3.x.

**Who does the work.** The extension track is items 2.18 and 2.19 and research item X1 (Part 8, section 8.8).
The author recommends that the maintainer of the extensions leads this track. The owner decides who does the work.
The harness core of item 4 is the recommendation of the author. The maintainer of the extensions knows that code best, so the maintainer does X1 or reviews its result.
X1 needs only the mock endpoint of experiment E1. So it can start after Gate G0, before the endpoint exists.

**Research item X1.** Question: can one harness core give the harness to the VS Code extension and to the JetBrains extension?
Method: read the code of the two extensions. Then start a small core from each editor, against the mock endpoint of experiment E1. One read task and one write task.
Pass: the two tasks are complete in each editor, with the permission flow of the extension, and with no loop code in the extension.
The item also selects the language of the core.
Stop rule: 2 days for each editor. After a fail for one editor, that editor gets the loop in its own language.

## 2a.9 The tests for this part

- **Experiment E4** (Part 5, section 5.2) ran on 2026-11-17: the API key with OpenCode 2.2.7. It gave its answer: the client sends the key.
  A second run, after a review, showed two more facts: the client prints an error text of our own, and it reads the key from a file reference.
- **The modular rule** needs no experiment. The CI job of rule 4 (section 2a.3) is its test.
- **Not tested:** `atlas serve`, `atlas connect --write`, the debug view, the test chat and research item X1. They need code of ATLAS.
- **Not read:** the code of the commands `init`, `onboard`, `config` and `doctor`. The author read their names, their sizes and the entry file.
  So "each question has an option" (section 2a.5) is a requirement, not a fact of today.

## 2a.10 The work

Part 8, section 8.8 has the items. They are in two tracks.

**The core track, in Phase 2.**

1. Items 2.9 and 2.16: the commands `atlas serve`, `atlas connect`, `atlas key`, `atlas record` and `atlas chat`, and the live check of `atlas doctor`. This is the setup of each user.
2. Item 2.15: the modular rule and the one format file. A user or a contributor reads the pipeline with `atlas record` and `/events`. No interface is necessary for this.

**The interface track. It is auxiliary work.**

3. Item 2.17: the terminal interface as a plugin, with the debug view and the display of the test chat.
4. Item 2.18: step 1 of the extensions, and research item X1.
5. Item 2.19: the harness of each extension, by the result of X1.

No gate, no acceptance of a phase and no release of the core waits for an item of the interface track.
An item of the interface track starts after item 2.15, because it needs the format file. Research item X1 can start after Gate G0.
One touch stays. The deletion series (item 2.8) removes from each interface the code that calls a deleted route.
Decision D2 is the reason: the `main` branch of release 4.0 holds no removed code.
After the series, each interface builds, and the terminal interface passes step T1 (section 2a.7).
The maintainer of an interface gets the notice of section 2a.12 before this.

No item of this part is before Gate G0. No item of this part is a condition of Gate G0, G1 or G3. Those gates test the hypothesis with OpenCode.

## 2a.11 What the author decided, and what is open

The owner gave the direction of section 2a.1. The author decided these points below it. The owner can correct each point.

1. The name of the command is `atlas serve`, not `atlas --serve`. Each other function of `atlas` is a subcommand already.
2. The API key is always necessary, also on `127.0.0.1` (section 2a.5).
3. ATLAS writes the configuration of a client only after a "yes", and only its own entry (section 2a.6).
4. The test chat has 3 file tools in a temporary directory and no shell tool (section 2a.7).
5. The extensions get the functions of the commands first. Their harness is the harness core of ATLAS, written one time. It uses no other AI product (section 2a.8).
6. The interface work is a track of its own. No gate and no release of the core waits for it (section 2a.10).
7. The command `atlas` with no argument does not start the terminal interface, and `atlas tui` leaves the core (section 2a.5).
8. Release 4.0 plans no wizard. The setup is the commands (section 2a.7).
9. The interfaces stay in the folder `clients/` of the same repository (section 2a.3).
10. The author recommends that the maintainer of the extensions leads the extension track (section 2a.8).
11. The request record is one JSON line for each turn, in one file for each session (section 2a.4). The owner ordered this plan on 2026-11-26.
12. The request record of ATLAS is the stored format. An export to OpenTelemetry tools is a candidate after release 4.0 (section 2a.4).
13. The test chat and the harness core share no code. The boundary decides this (section 2a.3).
    The test chat is code of the core, and the harness core is in the folder `clients/`. The core does not import an interface, and an interface does not import the core.
    Each of the two is a client of the endpoint, and each uses only the public interface.

OPEN for the factory:

- The share of the old display code of the terminal interface that its two new functions can use.
  This is a question about the work in the folder `clients/tui` only. It does not touch the boundary: the terminal interface uses no code of the proxy (section 2a.3).
  The inventory gave each file of the terminal interface the class "user interface of the loop".
- The second client and the third client that `atlas connect` has a block for. OpenCode is the first.
  `atlas connect <client>` prints the settings that a client needs to use ATLAS as its model. Each client has its own form of settings.
  The candidates are the clients of tier 2 (Part 2, section 2.7). The factory selects the second client in item 2.10, for the live task with a second client.

## 2a.12 The notice for the maintainer of an interface

The owner ordered this notice on 2026-11-17. The owner gives it to the maintainer of the extensions before the plan is public in the repository (Part 8, section 8.6).
The change starts only if Gate G0 gives GO or NO DIFFERENCE.

**What changes in the core.**

1. ATLAS 4.0 is an endpoint with the OpenAI Chat Completions interface. It runs no tool, and it has no workspace.
2. The routes `/v1/agent`, `/v1/permission`, `/cancel` and `/workspace` leave.
   The routes `/v1/chat/completions`, `/v1/models`, `/ready`, `/health`, `/version` and `/events` stay.
3. Each route needs the API key, except `/ready`, `/health` and `/version`. An interface gets the key from the command `atlas key`.
4. One file defines the event format, with a version number.
5. The core does not start, build or install an interface.

**What that does to each interface.**

| Interface | What stops | What stays in release 4.0 | What is new | Later |
|---|---|---|---|---|
| The terminal interface | The chat pane, the permission prompts, the cancel call, the session store, the workspace bind, and the start through `atlas`. | The pipeline pane and the events pane, as the debug view. The "raw demo" pane, as the display of the test chat. | Its own start, its own build and its own install step. | The wizards. More functions. |
| The VS Code extension | The chat of today, because its loop and its tools run in the proxy. | The chat view, the edit preview, the permission flow and the turn manager. | Step 1: the connection, the state, the debug view and the test chat. Then a harness of its own, by research item X1. | More functions. |
| The JetBrains extension | The same as the VS Code extension. | The same. | The same. | The same. |

**Later.** After release 4.0, each interface possibly gets a repository of its own. The rules of section 2a.3 permit that move with no change of the core.
