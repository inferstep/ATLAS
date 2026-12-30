# ADR 0020: ATLAS selects what the model sees in one turn

Status: Accepted 2026-12, revised 2026-12. RFC: #1227

## Context
The client sends the full transcript with each request. A local model has a small context window,
and a long transcript fills it. The model then loses the first request of the user and the state of
the work. The client can compact the history, but the client does not know what this model needs for
this turn.

## Decision
ATLAS selects what the model sees, by level ([ADR 0013](0013-atlas-is-an-endpoint.md)).

1. Level 0 sends the request body without a change. Level 1 only masks old tool results. At Level 2,
   with the compiled prompt on, ATLAS builds one request packet for each request.
2. The packet has 8 parts, with the most stable part first, so that the engine can reuse its prompt
   cache.
3. The packet has a token limit for the parts after the first. The limit is a field of the model
   profile. The start value is 8,096 tokens.
4. Three scopes select the content: the turn, the task and the session.
5. Three layers of recall. Layer 1 is always in the packet. Layer 2 is an index of the session, with
   a rank of regions. A region is at most 20 lines of an item, for example a file, a web page or a
   log. Layer 3 is the recall on a miss. After each output of the model, ATLAS reads the names in
   the output. A miss is a name with a row in the state table or an item in the index, while the
   packet held no fact about it. The model does not have to ask for it. The facts enter the packet
   of the next request.
6. The selection uses no model call, no database and no embedding model.
7. Masking of old tool results is the method of Level 1, and it is the fallback. The compiled packet
   is a mechanism of Level 2. It must give more delivered tasks than masking on medium and long
   tasks. If it does not, release 4.0 ships masking only. The packet can then come back one time, as
   a mechanism test of Phase 3.
8. `usage.prompt_tokens` gives the true size of the prompt that the model processed.
9. `GET /v1/models` gives the context limit that the client must assume. For a client that does not
   read it, the guide names the setting.

The options that lost:

- A summary that a model writes. It costs a model call, and it can lose or change a fact.
- A recall tool for the model. The endpoint offers the client no tool that the client did not send.
- An embedding model or a vector database. In a coding session, most links are exact names, and a
  text match found them in the replay.
- A tree search over the paths of the task. It needs a model call for each node.

Part 3b, section 3b.6, describes the regions and the recall on a miss. Section 3b.7 describes the
packet and the replay. Part 3, sections 3.2, 3.7 and 3.12,
covers the levels, the compiler and the stream to the client.
[Request for comment #1227](https://github.com/inferstep/ATLAS/issues/1227)

## Consequences
- At Level 2, with the compiled prompt on, the model sees a prompt that ATLAS built. The token
  numbers in `usage` then count the compiled prompt.
- A replay on recorded sessions with the cap of 8,096 tokens found 98.0 % of the names that the
  model needed, with a median packet of 6,068 tokens. These numbers are a fit on old sessions. They
  are not a prediction.
- The layout of the parts of the packet after the first is open. An experiment of Phase 0 decides
  it. Part 3b, section 3b.11, lists the other open questions.
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
- 2026-12-30: the condition of point 7 was not met, so release 4.0 has masking only. Two rounds with
  the packet gave No difference ([first](../reports/4.0/integrated-round-context-method-results.md),
  [second](../reports/4.0/integrated-round-small-parts-results.md)). The tag
  `research/4.0/compiled-prompt` holds the code of the packet.
