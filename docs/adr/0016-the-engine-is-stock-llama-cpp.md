# ADR 0016: The engine is stock llama.cpp

Status: Accepted 2026-12, revised 2026-12. RFC: #1223

## Context
Until 1 Dec 2026, the default image of release 3.x built llama.cpp with the patch
`expose-hidden-states.patch`. The pin was a commit of 2026-05-10.

- The Geometric Lens does not need the patch when it runs. Its default scoring uses the last layer,
  and that works on stock llama.cpp with the flags `--embeddings` and `--pooling none`.
- The patch serves the build of the steering vector and a per-layer option that nothing uses.
- With the patch in the default image, each engine upgrade had to carry it.
- [ADR 0014](0014-the-lens-is-removed.md) removes the lens. The two flags then have no user.

On 1 December 2026, the default image changed to stock llama.cpp at the same revision.
[Build change #1108](https://github.com/inferstep/ATLAS/pull/1108)

On 1 December 2026, the stock image passed all six engine tests. The test for cache reuse sent
the same prompt twice. On 2 December, that test used prompts with the same start and different
endings. Five tests passed. The engine processed the shared start again, so the cache test failed.
On 6 December, a test found the cause: the setting `--ctx-checkpoints 0`.
With `--ctx-checkpoints 8` ([#1299](https://github.com/inferstep/ATLAS/pull/1299)), the pin of
that day and two newer llama.cpp releases each passed all six tests.
[Engine test results](../reports/4.0/engine-conformance.md)

On 6 December 2026, experiment E-1 moved the pin to llama.cpp v1.1.1
([#1307](https://github.com/inferstep/ATLAS/pull/1307)).
[E-1 report](../reports/4.0/experiment-e1-llama-pin.md)

## Decision
1. The default image builds stock llama.cpp without the hidden-state patch. The flags `--embeddings`
   and `--pooling none` leave.
2. The engine contract: ATLAS needs `POST /v1/chat/completions` with tools, with a stream and
   without, and with `usage`.
3. ATLAS uses these functions when the engine has them: `cache_prompt`, `id_slot`, `timings`,
   `/tokenize` and `/props`.
4. The turn verifier ([ADR 0018](0018-the-turn-verifier.md)) needs the log-probabilities of the first
   token. On an engine without them, the verifier is off.
5. One data file for each engine (the engine profile) holds what that engine can do. An engine
   conformance suite checks the default image.
6. The image has one pin. An engine upgrade is a change of that pin.
7. Experiment E-1 decides if the pin moves to a new llama.cpp release. It compares the pin of today
   with the candidate release, with the default model. The pin moves only when each line is true:
   - The share of replies with a tool call that parses and matches the schema is not lower.
   - The reuse of the prompt cache is not lower.
   - The context-window report, the stream form and the start script pass their check.

   E-1 repeats the tool-call and cache checks for each other model in a run.
   If the candidate release fails, E-1 tests one other release. If that release fails too, the pin
   stays and the report names the defect.
8. A research build that needs a patch is a separate image. It is not in the release.
9. Release 4.0 supports no second engine.

The options that lost:

- Keep the patched build. No experiment of release 4.0 needs the patch, and each engine upgrade must
  carry it.
- Support a second engine in release 4.0. The contract permits it later, but each engine needs its
  own conformance run. Release 4.0 does not plan that work.

Part 4, section 4.4, gives the reason for using stock llama.cpp. Part 3, section 3.15, defines the
engine contract. Part 5, section 5.7, defines experiment E-1.
[Request for comment #1223](https://github.com/inferstep/ATLAS/issues/1223)

## Consequences
- The patched image and two engine flags leave the default install.
- The supported engine is stock llama.cpp at one pin.
- Experiment E-1 has a result: on 6 December 2026, the pin moved to llama.cpp v1.1.1.
  [E-1 report](../reports/4.0/experiment-e1-llama-pin.md)
- Gate G0 gave NO DIFFERENCE, and this record is accepted. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
