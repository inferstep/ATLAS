# ADR 0023: The interfaces are optional clients of the endpoint

Status: Accepted 2026-12. RFC: #1230

## Context
In release 3.x, the terminal interface is the front of the agent loop, and the command `atlas`
starts it. The editor extensions drive the routes of the loop.
[ADR 0015](0015-the-agent-loop-is-deleted.md) deletes the loop. Without a rule, the interfaces stay
tied to the core, and each change of the core can break them.

## Decision
In release 4.0, the terminal interface and the editor extensions are optional clients of the
endpoint.

**Three layers. Each dependency goes one way.**

1. The endpoint.
2. The commands ([ADR 0022](0022-the-public-interface.md)).
3. The optional interfaces: the terminal interface and the extensions.

**The rules.**

1. An interface uses only the public interface of ADR 0022.
2. The core does not import an interface, and an interface does not import the core. A CI job checks
   both.
3. The core builds, installs and passes its tests with the folder `clients/` absent. A CI job runs
   in that state.
4. The core does not start an interface.
5. There is no plugin system. The folders do not move: the interfaces stay in `clients/` of the same
   repository.
6. No gate, no acceptance of a phase and no release of the core waits for an interface.

**The terminal interface** has two functions: a debug view of what ATLAS did on each turn, and a
test chat. Release 4.0 plans no setup wizard. The setup is the commands.

**The test chat** is the command `atlas chat` of layer 2. The terminal interface only shows it, and
holds no tool. The test chat is a check that the endpoint works, not a coding agent. It has 3 file
tools (list, read, write) and no shell tool, and it works only in a temporary directory. Code
checks each path.

**The extensions** stay. They get the functions of the commands first. An extension is a harness for
ATLAS only, and it uses no other AI product.

The options that lost:

- Delete the terminal interface and the extensions with the loop. The project owner decided on
  2026-11-17 that they continue.
- Keep the terminal interface as the default of `atlas`. The core would then need the interface to
  start.
- A plugin system. An interface is a separate program that uses the public interface, so the three
  interfaces (the terminal interface, the VS Code extension and the JetBrains plugin) do not need it.
- Move the interfaces to their own repositories now. A repository for each interface is a
  candidate after release 4.0, so a move now would be a first move before a second one.

Part 2a, section 2a.3, defines the layers and rule 7. Sections 2a.7 and 2a.8 describe the terminal
interface and the extensions, and section 2a.11 lists the decisions. Part 8, section 8.2, keeps
the move of the interfaces for after release 4.0.
[Request for comment #1230](https://github.com/inferstep/ATLAS/issues/1230)

## Consequences
- `atlas` with no argument does not start the terminal interface, and `atlas tui` leaves the core.
- The interfaces lose the functions that drive the 3.x loop.
- The form of the harness of an extension is research item X1 of the plan. It gets a record of its
  own after X1, so this record does not wait for X1.
- The share of the old display code that the two functions of the terminal interface can use is
  open.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
