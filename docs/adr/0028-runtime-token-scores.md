# ADR 0028: The runtime asks for no token scores

Status: Accepted 2026-12. RFC: #1794

## Context
A token score is the log-probability of a token that the engine gives with a reply. The OpenAI
fields `logprobs` and `top_logprobs` ask for token scores. The field `n_probs` of llama.cpp also asks
for them.

Row 13 of the failure table (Part 3, section 3.16) is "the engine gives no token log-probabilities".
Its behavior is: the turn verifier is off, ATLAS delivers candidate 1 with the response gates only,
and V3 makes 1 candidate. Its event is `verifier_off`, and the record of the turn says "not
verified". Line 2 of Gate G2 (Part 8, section 8.2;
[#1177](https://github.com/inferstep/ATLAS/issues/1177)) needs a passing test for each row. The
[report of the gate](../reports/4.0/gate-g2.md) also accepts a record that replaces a row, as
[ADR 0026](0026-atlas-runs-no-code-of-the-model.md) did for row 8.

The turn verifier ([ADR 0018](0018-the-turn-verifier.md)) is the only planned user of token scores.
Its self-check reads the score of the first token. The verifier did not pass its bench
([verifier bench result](../reports/4.0/verifier-bench-result.md)). The route and the end of a turn
failed. The selection had no verdict. So the verifier work stopped, and its connection to the
endpoint stays on hold (Part 3c, section 3c.6; Part 8, section 8.9, item 4;
[#1152](https://github.com/inferstep/ATLAS/issues/1152)).

The switch policy of the project owner keeps a mechanism that is not validated out of the
production runtime at release ([ADR 0027](0027-prospective-mechanism-elimination-rules.md), rule 1;
Part 8, sections 8.2 and 8.4). That is a rule for the release. The research status of the
self-check is a different thing: the self-check stays eligible for an integrated test.

A search of `dev` at `c555c5f378b515a226dfa0a410fbed2e742e0274` found no runtime code that asks the
engine for token scores or reads them:

- The endpoint (`services/proxy`) adds no score field. It passes the fields of the client to the
  engine. Its hook for a verifier score is empty outside the tests.
- The request of `atlas chat` (`atlas`) holds only the model, the messages and the tools.
- The V3 service (`services/v3-service`) builds its engine requests without a score field. Its
  optional helper `chat_completion` asks for scores only when a caller sets `want_logprobs`, and
  no runtime code calls the helper. The field `logprobs` of `CandidateInfo` is never set or read.

So row 13 has no cause in the runtime. A test of its event now would test an event with no cause.

## Decision
This record replaces row 13 of the failure table for the runtime of release 4.0. The engine
conformance test (`test_first_token_logprobs`) and the research scripts of the verifier stay. They
are not runtime code.

1. **An engine without token scores still supplies the reply.** ATLAS adds no request for token
   scores, and it uses no score for a decision. A score field that the client sends goes to the
   engine unchanged.
2. **Tests in continuous integration (CI) hold item 1.** They fail on a score field that ATLAS adds,
   and they require at least one request from each sender:
   - `tests/e2e/test_endpoint_v3_auth.py::test_matching_service_token_reaches_v3_and_delivers_replacement`
     runs the real endpoint and the real V3 service with the candidate switch on. The fake engine
     gives no scores, and the replacement of V3 arrives. The test checks each chat request of both
     senders.
   - `tests/e2e/test_chat.py::test_chat_returns_each_file_result_to_the_endpoint` runs `atlas chat`
     through the registered handler with the candidate switch off. The fake engine gives no scores,
     and the reply arrives. The test checks both requests of the command.
   - `tests/e2e/test_chat.py::test_endpoint_forwards_the_token_score_fields_of_the_client` sends
     score fields as a client, and the engine gets them unchanged.
   - `tests/contracts/test_token_logprobs.py` reads the source of the three runtime trees. It finds
     a new score field, a reader of scores and an opt-in of the helper on the code paths that the
     other tests do not run. It skips only the two dormant definitions, the helper and the unused
     field.
3. **The first runtime change that asks for token scores or uses them restores row 13.** That
   change brings back the row, its event `verifier_off` and its passing test, in the same pull
   request. The conditional rules of [ADR 0016](0016-the-engine-is-stock-llama-cpp.md), item 4, and
   [ADR 0018](0018-the-turn-verifier.md), items 8 and 9, stay in force. On an engine without token
   scores:
   - the turn verifier is off, and ATLAS sends the event `verifier_off`;
   - the record of the turn says "not verified", and it never records a pass for an output with no
     score;
   - V3 makes 1 candidate, and ATLAS delivers candidate 1 with the response gates only.

   The test of that change runs each of these through the registered handler.

The options that lost:

- **Build the event `verifier_off` now, without the verifier.** With no score path, the event has
  no cause. It fires for each turn or for no turn. A test of it shows nothing about a real path, so
  it gives poor evidence.
- **Wait for the connection of the verifier.** The verifier did not pass its bench, and the switch
  policy keeps it out of the release runtime until a registered result validates it. Gate G2 would
  wait for a path that may never ship. The test would come only with that path, so no evidence
  would exist until then.
- **Remove the score fields of the client at the endpoint.** Level 0 keeps the bytes of the
  client. This option changes what clients see, and the tests above need no such change.

[Request for comment #1794](https://github.com/inferstep/ATLAS/issues/1794)

## Consequences
- Gate G2, line 2, counts row 13 as replaced by this record. The historical report of Gate G2
  stays as it is.
- The verifier stays on hold. This record does not decide the next step of the verifier, and the
  self-check stays eligible for an integrated test.
- The helper `chat_completion` and the field `CandidateInfo.logprobs` stay as dormant definitions.
  `tests/contracts/test_token_logprobs.py` names them, so a new use of them fails in CI.
- The source check reads the names in the code. It does not find a field name that the code builds
  at run time. The end-to-end tests read the real requests, so they find such a field on the paths
  that they run.
- No product behavior changes. No gate line, threshold or registered result changes.
