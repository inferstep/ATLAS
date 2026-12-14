# Use ATLAS with a client

ATLAS is an endpoint with the OpenAI Chat Completions interface. A coding client sends its requests to ATLAS,
and ATLAS sends them to the local model. The client owns the tools and the workspace.

This guide goes from the install to the first task in a coding client. Each step is one command.
The example client is OpenCode. For Crush, see [Crush](#crush). For another client, see [Other clients](#other-clients).

## What you need

- A host that the [support matrix](SUPPORT_MATRIX.md) lists, with Docker and Docker Compose.
- An ATLAS installation directory with the `atlas` command. [SETUP.md](SETUP.md) shows how to get them.
- OpenCode 2.2.7 or Crush 1.0.0. These are the client versions that ATLAS is tested with.

Run each `atlas` command from the installation directory.

## Install

```bash
atlas init
```

`atlas init` finds the graphics card, selects and downloads a model and writes `.env`.
It also makes the client key in `secrets/endpoint-key`. [SETUP.md](SETUP.md) gives the details for each type of host.
When `atlas init` is complete, it prints the next steps. They are the steps of this guide.

The endpoint is in the images of release 4.0.0 and later. Before that release, the images with the tag `latest` do not contain it. On a checkout of the branch `dev`, run `atlas init --image-tag dev` instead.

## Start

```bash
atlas serve
```

`atlas serve` starts the engine and the endpoint with Docker Compose.
When the endpoint is ready, the command prints the connection data:

```text
ATLAS is ready.

Base URL:      http://127.0.0.1:8090/v1
API key:       <the client key>
Model:         <the model name>
Context limit: 32768 tokens

To connect a coding client, run `atlas connect <client>`.
```

Only a terminal shows the key. In a pipe or a log file, the line is `API key file:` with the path of the key file.
To read the key at a later time, run `atlas key`.

The command then stays and shows one line for each client request. Use a second terminal for the next steps.
To get the prompt back, run `atlas serve --detach`. The services then continue to run.

## Connect

```bash
atlas connect opencode --write
```

The command shows each change and asks for "yes". Then it changes the user configuration file of OpenCode,
`~/.config/opencode/opencode.json`:

- It adds the member `provider.atlas`: the base URL, the model name, the context limit and a reference to the key file.
  The file does not hold the key itself.
- It changes no other setting. The other bytes of the file stay as they were.
- Before the change, it copies the file to a backup beside it: `opencode.json.atlas-backup-<UTC time>`.

On a terminal, a second question asks if ATLAS becomes the default model of OpenCode.
In a script, run `atlas connect opencode --write --yes --set-default` for the two changes with no question.

To take the entry out again, run `atlas connect opencode --remove`.

## Run one task

Go to the directory of your project, then run:

```bash
opencode run "Read README.md and tell me what this project does."
```

If ATLAS is not the default model, name it: `opencode run --model atlas/<the model name> "..."`.
The terminal with `atlas serve` shows one line for each request of the client.

## Check the install

```bash
atlas doctor
```

`atlas doctor` checks the three containers, the endpoint, the client key and the model file.
For each check that fails, it gives the fix.

## When something fails

| What you see | What to do |
|---|---|
| The client shows "The API key is missing or wrong. Run `atlas key` to see the key." | Run `atlas connect opencode --write` again. It puts the reference to the key file back into the client file. For Crush, run `atlas connect crush --write` again. |
| The endpoint refuses the correct key. `atlas serve` says "The endpoint does not accept the key". | Set `ATLAS_PROXY_UID` in `.env` to the owner of the key file, then run `atlas serve` again. |
| `atlas serve` does not become ready. It says "The endpoint was not ready after 60 s." | Run `atlas compose --profile endpoint logs atlas-endpoint llama-server` to see the cause. |
| `atlas serve` says "Docker Compose could not start the endpoint". The lines above it say `exec: "atlas-endpoint": executable file not found`. | The images are older than release 4.0.0. Set `ATLAS_IMAGE_TAG=dev` in `.env`, then run `atlas serve` again. |
| The 3.x atlas-proxy container runs. `atlas serve` starts nothing. | Run `atlas compose --profile reference-client stop atlas-proxy`, then run `atlas serve` again. |
| The context limit of the engine changed, for example after a change of the model. | Run `atlas connect opencode --write` again. The client file then has the new limit. Crush reads the context limit from the endpoint automatically, so it needs no command. |

## Stop

In the terminal with `atlas serve`, press Ctrl-C. This stops the two services.
After `atlas serve --detach`, run:

```bash
atlas compose --profile endpoint stop llama-server atlas-endpoint
```

## Crush

The tested version of Crush is 1.0.0. Run each `atlas` command from the installation directory.
In this section, `<install>` is the installation directory.

### Connect Crush

```bash
atlas connect crush --write
```

The command shows each change and asks for "yes". Then it changes the configuration file of Crush:

- The file is `~/.config/crush/crush.json`. If `XDG_CONFIG_HOME` is an absolute path, the file is `$XDG_CONFIG_HOME/crush/crush.json`.
- It adds the member `providers.atlas`. The member holds the base URL and this key command: `$(cat '<install>/secrets/endpoint-key')`.
  The file does not hold the key itself.
- It changes no other setting. The other bytes of the file stay as they were.
- Before the change, it copies the file to a backup beside it: `crush.json.atlas-backup-<UTC time>`. UTC is Coordinated Universal Time.

Crush reads the model name and the context limit from the endpoint. You do not set them.

In a script, run `atlas connect crush --write --yes` for the change with no question.

To take the entry out again, run `atlas connect crush --remove`.

### Select ATLAS

ATLAS does not set the default model of Crush. To select ATLAS, press `ctrl+l` in Crush, then select the model of the provider ATLAS.

For one command, name the model: `crush run --model atlas/<model id>`. The model id is the `id` value from `GET /v1/models` on the endpoint.

### Run one task

Go to the directory of your project. Then run `crush run "Read README.md and tell me what this project does."`

For script output, add the option `--quiet`.

## Other clients

Each client that can use an OpenAI-compatible provider can use ATLAS. Give the client the four values that `atlas serve` prints:

| Value | Where the client usually wants it |
|---|---|
| Base URL | The address of the provider. It ends with `/v1`. |
| API key | The key of the provider. `atlas key` prints it. |
| Model | The model name. |
| Context limit | The context size of the model, in tokens. The client uses it to shorten a long session in time. |

The reference for these commands is [CLI.md](../reference/CLI.md#connect-a-coding-client).
