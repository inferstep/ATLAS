# ADR 0022: The public interface: the routes, the API key and the commands

Status: Proposed. RFC: #1229

## Context
The interface of release 3.x serves the agent loop: `/v1/agent`, the permission route and the
workspace route. [ADR 0015](0015-the-agent-loop-is-deleted.md) deletes them. Clients, the terminal
interface, the extensions and the benchmark need one stable interface that they can build on. Today
the event format is written in more than one place.

## Decision
**The routes.**

| Route | Purpose | API key |
|---|---|---|
| `POST /v1/chat/completions` | The work of the endpoint. | Yes |
| `GET /v1/models` | The model, with the context limit that the client must assume. | Yes |
| `GET /events` | The event stream of the pipeline, for a debug view. | Yes |
| `GET /health`, `GET /ready`, `GET /version` | The state of the server. | No |

**The record.** Each turn writes one line of JSON to the request record, one file for each session.
`atlas record --json` reads it. One file in the repository defines the format of the events and of
the record, with a version. A contract test reads that file, and `/version` gives the version of the
format. Release 4.0 adds no OpenTelemetry library.

**The API key.**

1. The key for clients is a new secret. It is not the service token.
2. Each request needs the key, also on `127.0.0.1`. The three state routes are the exception.
3. The key file has the mode 0600. `atlas key` shows the key, and `atlas key --new` makes a new one.
4. A request with no key or a wrong key gets the status 401, with a text that names `atlas key`.
5. The endpoint listens on `127.0.0.1` by default.

**The commands.** `atlas init`, `atlas serve`, `atlas connect <client>`, `atlas doctor`,
`atlas config`, `atlas model`, `atlas onboard`, `atlas key`, `atlas record` and `atlas chat`.

- `atlas serve` starts the endpoint.
- `atlas connect <client>` prints the settings that the client needs. With `--write`, it shows the
  lines that change. It writes only its own provider entry in the configuration of the client, and
  only after a "yes". It sets the default model of the client only after a second "yes".
- `atlas connect --remove` deletes that entry. If ATLAS set the default model, it also puts back the
  value from before, but only while the default model is still the model of ATLAS.
- `atlas` with no argument prints the state and the commands. It does not start the terminal
  interface ([ADR 0023](0023-interfaces-are-optional-clients.md)).

The options that lost:

- No key on `127.0.0.1`. A page in a browser can send a request to a local port. The key stops it.
- The service token as the key for clients. That token also opens the engine and the V3 service. A
  client must get access to the public routes only.
- `atlas --serve` as a flag. Each other function of `atlas` is a subcommand.
- OpenTelemetry as the stored format. An export to such tools is a candidate after release 4.0.

The plan has the full text:
[Part 2a, sections 2a.4 to 2a.6](../project/plan-4.0/2a-commands-and-interfaces.md#2a4-the-public-interface-of-the-endpoint)
and [Part 3, section 3.14](../project/plan-4.0/3-architecture.md#314-security-and-privacy).

## Consequences
- The routes and the commands change, and `atlas` no longer starts the terminal interface.
- Each request needs a key, except on `/health`, `/ready` and `/version`. The security model changes.
- The second client and the third client that `atlas connect` has settings for are open. The tier-1
  client of [ADR 0021](0021-a-client-is-a-data-file.md) is the first.
- This record stays Proposed until Gate G0 (#1092) gives GO or NO DIFFERENCE. A STOP result goes to
  the project owner.
