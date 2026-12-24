# ADR 0029: Both editor extensions use one harness program, in Go

Status: Accepted 2026-12, revised 2026-12. RFC: #1839

## Context
A harness is the part of a coding client that sends requests to the model, runs the tools and asks
the user for permission. The editor extensions got these functions from the 3.x agent loop, and
[ADR 0015](0015-the-agent-loop-is-deleted.md) deletes that loop. So each extension needs a harness
of its own ([ADR 0023](0023-interfaces-are-optional-clients.md)).

There are two extensions: one for VS Code in TypeScript, and one for the JetBrains editors in Kotlin.
Research item X1 of the plan (Part 2a, section 2a.8) asks if one program can be the harness of both.
Two harnesses are two copies of the loop, of the path checks and of the permission rule. A defect in
one copy must be found and repaired two times.

The [trial report](../reports/4.0/extension-harness-form.md) gives the evidence. One small Go program
held the loop and two file tools. The same program file did a read, an allowed write and a denied
write in both editors, with a scripted endpoint. The user answered on the permission prompt of
each extension.

## Decision
1. **VS Code uses the shared harness program.** The extension starts the program and holds no loop,
   no endpoint call and no file tool.
2. **JetBrains uses the same program, in the same way.**
3. **The program is in Go.** It uses the standard library where possible, and it is one file with no
   runtime to install.
4. **The extension and the program exchange JSON lines.** Each message is one JSON object on one
   line. The extension writes to the standard input of the program: first the task, then each
   answer of the user. The program writes events to its standard output: a tool call, a permission
   request, a tool result, text, an error and the end of the turn. The program opens no port.
5. **The program holds the permission rule.** With each task, the extension passes the permission
   mode (`default`, `accept-edits` or `yolo`) and the tools that the user allowed for the session.
   The program asks before each write that these choices do not permit, and it waits for the answer.
   The extension only shows the prompt and passes the answer of the user. It never answers a prompt
   by itself. A permission for the session never covers a deletion. The mode of a task does not
   change while the task runs. A new mode starts with the next task. To use a stricter mode at
   once, the user stops the task.
6. **The program is a client of the endpoint.** It uses only the public interface of
   [ADR 0022](0022-the-public-interface.md), with an API key. It imports no code of the core, and
   the core does not import it. The extension gives the address and the key in the environment of the
   program, not in its arguments, because other users of the computer can read the arguments.
   An extension stores no API key. For each task, it takes the key from `ATLAS_API_KEY` in its own
   environment. When this variable is not set, it takes the key from the command `atlas key`.
7. **The program is in the folder `clients/`.** Rules 2 and 3 of ADR 0023 apply to it: the core builds
   and passes its tests without it.
8. **The program does the path checks.** An extension does not need a copy of them. They hold in
   each mode, also in `yolo`:
   - The workspace is the folder of the task, after the symlinks in the path of that folder are resolved.
   - Each path is relative to the workspace. An absolute path fails.
   - A read, a list, a write, an edit and a deletion fail for a path that leaves the workspace,
     through `..` or through a symlink.
   - A read and a list can go through a symlink that stays in the workspace. The target of the
     symlink must be a relative path. A symlink with an absolute target fails.
   - A write, an edit and a deletion fail for each path that goes through a symlink, and for a path
     with a part named `.git` or `git~1`.

The four languages compare as follows. "Six builds" means Linux, macOS and Windows, each for x64 and
arm64.

| Language | What the user must install | How the program gets into each extension | What the maintainers must keep |
|---|---|---|---|
| Go | Nothing | VS Code: one package for each platform, with one build in it. JetBrains: one plugin archive with the six builds, about 15 MB compressed | Six builds in the release, the signing for macOS and Windows, and one Go module. The endpoint and the terminal interface are in Go now |
| TypeScript | VS Code: nothing, because the editor brings a Node.js runtime. JetBrains: Node.js, or the plugin brings it | VS Code: in the extension bundle. JetBrains: as a script, with a Node.js runtime for each platform | One bundle, and a Node.js runtime for the JetBrains plugin with its security updates |
| Python | Python 3.9 or later on the computer of the editor | A source archive in both extensions | Tests on each Python version of the users, and a search for the correct Python on each platform |
| Kotlin | VS Code: a Java runtime. JetBrains: nothing, because the editor brings a Java runtime | VS Code: a Java archive, with a Java runtime for each platform. JetBrains: in the plugin | One Java archive, and a Java runtime for the VS Code extension with its security updates |

The options that lost:

- **A harness in the language of each extension.** Each extension then needs no extra program. But the
  loop, the path checks and the permission rule exist two times, in two languages.
- **The shared program in TypeScript.** It is the easiest form for VS Code. A JetBrains editor has no
  Node.js runtime, so the plugin must bring one.
- **The shared program in Kotlin.** It is the easiest form for JetBrains. VS Code has no Java runtime,
  so the extension must bring one.
- **The shared program in Python.** The command `atlas` is in Python, but it can be on a different
  computer than the editor. A Windows computer frequently has no Python.
- **A local HTTP port between the extension and the program.** Other programs on the computer can
  reach a port, so it needs a key of its own. Standard input and output need none.
- **The secret store of each editor for the API key** (SecretStorage in VS Code, PasswordSafe in
  JetBrains). A stored key is a second copy, and it becomes wrong after `atlas key --new`. Examine
  this option again when a user has the editor and ATLAS on different computers and cannot set
  `ATLAS_API_KEY`.
- **An input line for a new mode during a task.** It adds a message to the program and to both
  extensions. The user does not need it: "Allow for Session" gives fewer prompts for a tool, and a stop
  of the task makes a stricter mode possible at once.

[Request for comment #1839](https://github.com/inferstep/ATLAS/issues/1839)

## Consequences
- [#1180](https://github.com/inferstep/ATLAS/issues/1180) builds the harness in this form. The trial
  program is evidence only. It is not in the repository, and it is not the start of that code.
- A release of an extension must build, sign and test six programs. The present workflows of the
  extensions do not do this.
- The JetBrains plugin must keep the program executable after the editor unpacks the plugin. The trial
  did not examine this, so #1180 must do it first.
- The chat view of the JetBrains plugin fails on the first answer text today. The trial copy had a correction. The
  repository needs its own before the harness is of use there.
- A change of the JSON lines is a change in two extensions. Each package holds its own copy of the
  program, so an extension and its program always have the same version.
- The trial used Linux, one version of each editor, the default permission mode and no real model.
  The report lists what stays open.
