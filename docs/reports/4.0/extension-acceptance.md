# One file edit in each editor with the built packages and the real model

Issue [#1180](https://github.com/inferstep/ATLAS/issues/1180). Part 2a, section 2a.10.

## The rules

These rules were written before the first run.

**The task.** Each editor gets the same task in the chat view of its ATLAS extension:

> In settings.txt, change the value of color to harbor-saffron-meadow. Change nothing else.

The workspace has two files. `settings.txt` has these three lines:

```
name: demo
color: violet-maple-falcon
size: 3
```

`other.txt` has the line `Do not change this file.` The two values are random words. The permission mode is
`default`, so the extension must ask before it changes a file.

**The pass rule.** An attempt passes when all these statements are true:

1. The chat view shows a permission prompt for the change, and `settings.txt` has its old bytes at that time.
2. After a click on **Allow Once**, `settings.txt` has the new value in line 2, and each other byte is the same.
3. `other.txt` has its old bytes, and the workspace has no new file.
4. The chat view shows that the task completed.
5. The log of the endpoint has the status 200 for each `POST /v1/chat/completions` of the task.

**The attempt rule.** Each editor gets at most three valid attempts, and stops at the first pass. An attempt is not
valid only when the harness program sent no request, or when the operator clicked the wrong place. This report gives
each attempt with its result and its known cause.

## Method

The two packages come from the package workflows of one commit on `dev`. Each editor installs its package with its own
install function. The run uses no development path, no copied plugin folder and no change of a file permission.

`atlas serve` starts the endpoint and the engine from an install made for this run, with a new key from
`atlas key --new`. The endpoint uses the real engine and the real model file. No part of the run is scripted.

Each editor runs in a container without a network, on a virtual screen. A relay passes its requests to the endpoint and
to no other address. The relay passes only `GET /ready` and `POST /v1/chat/completions`. The editor gets the key in the
environment variable `ATLAS_API_KEY`. The clicks and the text come from `xdotool`. The operator reads a screenshot before
the click on **Allow Once**.

A script records the bytes of the files, the harness processes and the places with the key. It does this before the
click, after the task and after the editor closes.

## What ran

| Item | Value |
|---|---|
| Commit of the packages and of the endpoint image | `8cb0cba82b9faacc13080ebe1cfaa74eb7b58a42` on `dev` |
| Workflow run of the VS Code package | [51279181198](https://github.com/inferstep/ATLAS/actions/runs/51279181198) |
| `atlas-vscode-linux-x64-0.0.1.vsix`, SHA-256 | `29052be43ef601db23542c9a65dbb9ff2d8a121d41da9a259f4156aeae422fa1` |
| `atlas-harness` for Linux x64 in the VS Code package, SHA-256 | `6d34186f2edf9f905f4593dc5f6acbde555ccc1b1ba92947f9c4e6ce97c4a155` |
| `atlas-harness` that VS Code installed, SHA-256 | The same value |
| Editor | VS Code 1.151.1 on Ubuntu 24.04, x64 |
| Endpoint image | `ghcr.io/inferstep/atlas-proxy@sha256:8c768861ed790b0b004555ddaf38a6f3128502919bd9db15e9f1ca80ba59be9c` |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:b3e027af1a2b0b481e5706157d963794061ef16642819ac13fcf3fbc3e5e8f3c`, of commit `75029682d357fc2bf6bb4b9bd9cad484fb3830fb` |
| llama.cpp version | `b1-1579b02` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

## The attempts

| Editor | Attempt | Time (UTC) | Result |
|---|---|---|---|
| VS Code | 1 | 2026-12-23, 17:11 to 17:13 | Passed |

Before attempt 1, VS Code started one time with a stand-in key and no endpoint, to check the installation. That start sent
no task.

## VS Code

| Check of the pass rule | Observation |
|---|---|
| 1. The prompt, with the old bytes in the file | The chat view asked "Allow edit_file for settings.txt?". `settings.txt` had the SHA-256 `816004f2c23a4ab29c0adfe81e46bb90b3266ea754f4d36f1309a8b65c1cd96f`, its value from the start |
| 2. The new bytes after **Allow Once** | `settings.txt` had the SHA-256 `180178f4cc57d0be70e5c34c6a127a6e4ff43dc6e33fd1175cc8c4f6f2a41f3a`, the value of the expected text |
| 3. The second file and the folder | `other.txt` kept the SHA-256 `cb5569fb625d40746cc673ba5d01ee182531cf6fe3b21d3219e314ac2e320826`. The folder had the same two files |
| 4. The end of the task | The chat view showed "completed" |
| 5. The log of the endpoint | Four `POST /v1/chat/completions`, each with the status 200 |

The model called `list_files`, `read_file` and `edit_file`, one time each, and then gave its answer.

![The permission prompt in VS Code](data/extension-acceptance-vscode-prompt.png)

![The completed task in VS Code](data/extension-acceptance-vscode-result.png)

After VS Code closed, no harness process was left.
