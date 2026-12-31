# ADR 0021: A client is a data file

Status: Accepted 2026-12, revised 2026-12. RFC: #1228

## Context
ATLAS must work with more than one coding client. Each client has its own tool names, its own system
prompt and its own form of a tool result. If the endpoint code knows these, each new client and each
new client version needs a code change, and the gates of one client can break a different client.

## Decision
In release 4.0, a client is a data file: the client profile.

1. The endpoint is client-neutral. Each difference between clients is data in a client profile. A CI
   job ("Name guard") fails when endpoint code outside the profile files names a client. The gate
   code names tool classes only, not the tools of a client.
2. A client profile holds: how to recognize the client, the session header, the map from each tool
   to a tool class (`read`, `search`, `write`, `edit`, `shell`, `other`), the parsers of
   the tool results, the blocks of the system prompt that ATLAS can replace, and the prompts of the
   side calls.
3. The client tiers:

   | Tier | Clients | What the release tests | Level |
   |---|---|---|---|
   | 1 | The one client that Part 2, section 2.7 names, at a pinned version and at the newest version | The proof run, the conformance suite, the drift watch. | Up to 2 |
   | 2 | Clients with native tool calls on Chat Completions. Part 2, section 2.7 has the list. | A recorded request of each client passes the generic conformance test. | 1 |
   | 3 | Any other Chat Completions client | Pass-through works. | 0 |

4. A client that needs a different API than Chat Completions is not supported in release 4.0.
5. Drift has two cases.
   - A recognizer or a parser of the profile does not match: ATLAS uses the original text of the
     client for that part, records the event `profile_drift` and continues.
   - The tool set of the request does not match the profile: the request runs at Level 1.
   - 2026-12-30: release 4.0 does not recognize the version of a client, and it sends no
     `profile_drift` event. Only the evidence chain used them, and it left release 4.0
     ([ADR 0031](0031-the-evidence-chain-leaves-release-4-0.md)).
6. The drift watch is a scheduled CI job. It runs the newest version of each tier-1 client against a
   mock engine and compares the request with the recorded request. A difference opens an issue.
7. A new client needs a profile and a recorded test, not new gate code. The acceptance of Phase 2
   includes one live task with a second client of tier 2, with only a new profile file. If that task
   needs a code change in the endpoint, the profile format is wrong and changes before the release.
8. A tier-2 client becomes tier-1 when it has a profile, a recorded conformance set and a measured
   gain.

The options that lost:

- Code for each client in the endpoint. Each client then adds code to each gate, and the import rule
  cannot keep the clients apart.
- Support one client only. The project owner decided on 2026-11-11 that ATLAS is not exclusive to
  one client.

Part 2, section 2.7, defines the client tiers. Part 3, section 3.8, defines the client profile and
the rule for tool classes. Part 6, section 6.8, defines the Name guard.
[Request for comment #1228](https://github.com/inferstep/ATLAS/issues/1228)

## Consequences
- The client tiers are a new part of the support matrix.
- The tier-2 list comes from the source code of the clients. No tier-2 client ran against ATLAS yet.
- The second client for the live task is not selected yet (item 2.10 of
  Part 8, section 8.8).
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
