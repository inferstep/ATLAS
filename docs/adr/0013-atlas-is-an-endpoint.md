# ADR 0013: ATLAS is an endpoint between a client and the model

Status: Proposed. RFC: #1104

## Context
In release 3.x, ATLAS is a coding agent. It owns the tools, the workspace and the agent loop.

- A user must give up the coding client that the user likes.
- A large part of the proxy code serves only the tools, the permissions, the shell policy and the
  terminal interface.
- In the recorded runs, most failures came from the guards of ATLAS itself.
- No measurement shows today that ATLAS improves a small model. The gain is a goal, not a result.

[Part 1](../project/plan-4.0/1-evidence.md) of the 4.0 plan has the records.
[Part 2, section 2.9](../project/plan-4.0/2-product.md#29-the-two-directions-compared) compares the
two directions.

## Decision
In release 4.0, ATLAS is an endpoint: a server with the OpenAI Chat Completions interface, between a
coding client and a local model.

| Owner | Owns |
|---|---|
| Client | The tools, the workspace, the permissions, undo, the user interface, the stored conversation. The client runs each tool call and owns the repeat. |
| ATLAS endpoint | What the model sees on each turn. What leaves the model toward the client. How much compute a turn gets. The record of the session. |
| Engine | Token generation, the chat template, the prompt cache. |

The endpoint obeys these rules without exception:

1. The endpoint does not read the workspace and does not write to it.
2. The endpoint does not run a command of the user.
3. The endpoint does not offer the client a tool that the client did not send.
4. The endpoint does not refuse a request because an optional part is down.
5. A check that did not run is reported as "not run". It is never reported as a pass.
6. The endpoint does not refuse a model reply that has a valid form.

The endpoint selects one of three levels for each request. A higher level adds to the lower level.

| Level | Name | What the endpoint does |
|---|---|---|
| 0 | Pass-through | It forwards the request to the engine without a change, with a keepalive. |
| 1 | Generic | It masks old tool results, checks each tool call against the tool schemas of the request, detects repeated calls, and repairs a failed check with the exact error. It needs no knowledge of the client. |
| 2 | Profiled | It needs a client profile that matches the request. Each mechanism of this level enters only with a measured gain. |

When a profile does not match, the endpoint goes down to Level 1. When Level 1 has an internal
error, the endpoint goes down to Level 0. It records each such event.

The option that lost is to continue the 3.x harness. ATLAS then sees the file bytes, the exit codes
and the disk. But ATLAS must build and maintain the tools, the permissions, the shell policy and the
terminal interface, and the harness itself caused failures.

The plan has the full text: [Part 2](../project/plan-4.0/2-product.md) and
[Part 3, sections 3.1 and 3.2](../project/plan-4.0/3-architecture.md#31-the-boundary).

## Consequences
- This record decides only the boundary and the levels. ADR 0014 to ADR 0024 decide the parts.
- The client owns the permissions and runs each command. The security model changes.
- The endpoint sees only the transcript, and it controls only its own reply. The main risk is that
  the transcript does not hold enough for the checks that matter. Phase 0 tests that risk with a
  throwaway prototype before the product is built.
- The routes and the commands of release 3.x change ([ADR 0022](0022-the-public-interface.md)).
- This record stays Proposed until Gate G0 (#1092) gives GO or NO DIFFERENCE. A STOP result goes to
  the project owner.
