# ADR 0019: The transcript of the client is the source of the session state

Status: Accepted 2026-12. RFC: #1226

## Context
The endpoint does not own the conversation ([ADR 0013](0013-atlas-is-an-endpoint.md)). The client can
send a turn again, fork a session, edit a message or compact the history. A state that ATLAS keeps
by itself can then differ from what the client sends, and ATLAS would act on a wrong state.

## Decision
1. Derive first, store second. ATLAS reads the session state from the transcript of each request.
2. The session store holds only what the transcript does not hold: the messages from before a
   compaction, the repairs inside a request, the first request and the corrections of the user when
   the client removed them, and the times and token numbers.
3. The session key comes from the header that the client profile names. Without a header, it is a
   fingerprint: a hash of the system prompt and the first user message.
4. The store is one directory for each session, with two append-only JSON Lines files: the messages
   and the events. There is no database.
5. The reconcile rules give the action for each case, and each rule has a test. Examples:
   - The transcript extends the stored path: ATLAS appends the new messages.
   - A retry of a path that has no stored reply: ATLAS works again and keeps the repair counter of
     that turn.
   - A retry of a path that has a stored reply: ATLAS works again and stores the new reply beside
     the old one. It does not send the stored reply.
   - An undo, an edit or a fork in the client: ATLAS appends a new branch.
   - A compaction that the client profile recognizes: ATLAS starts a new path and carries the first
     request, the corrections and the facts of the old path.
6. One lock for each session, for agent turns: a second agent turn of the same session waits. A side
   request, for example a title request, does not take the lock.
7. The store deletes a session after 14 days without a request. The user can set the number of days
   or turn the store off. The store has owner-only permissions.
8. The task boundary: a task starts at each message that the user typed.
9. The work state is a list of facts from the tool results: what changed, and which check ran with
   which result. ATLAS adds no turn, holds no reply and writes no tool call for it. The work state is
   GATED: it enters release 4.0 only with a measured gain
   ([ADR 0024](0024-a-mechanism-needs-a-measured-gain.md)).

The options that lost:

- ATLAS keeps the session state as the source. The state then breaks at each fork, edit or
  compaction of the client.
- A database for the store. Append-only files are enough for one user on one machine, and a person
  can read them.

Part 3, section 3.4, gives the rules for retries, forks and compaction. Part 3, section 3.11,
Part 3a, section 3a.5, and Part 3b, section 3b.7, describe the work state and its status.
Part 3b, section 3b.1, defines a session, a task and a turn.
[Request for comment #1226](https://github.com/inferstep/ATLAS/issues/1226)

## Consequences
- The session store is a new on-disk state. It holds code and prompts of the user, so it has
  owner-only permissions and a retention limit.
- A known limit: without a session header, a compaction of the client looks like a new session.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
