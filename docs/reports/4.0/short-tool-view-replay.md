# Registration for the harm replay of the short tool view

Registered on 2026-12-22, before any replay call. [Issue #1186](https://github.com/inferstep/ATLAS/issues/1186). Part 8, section 8.8, row 3.2.

The **short tool view** replaces the known description texts of the client tools with short texts from the client profile.
The names, types, parameter order and required lists of the tools stay the same. The switch `ShortToolView` turns it on or off, and it is off.
This replay sends the same request to the engine twice, once in each switch position, with the same seed.

## Question and decision

The question: does the short tool view increase the rate of invalid first replies of the engine for the same request?

The replay decides only about harm. It measures no gain.
No outcome of this replay turns the switch on, and no outcome deletes the mechanism ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rules 2 and 3).

The live [screen of the prototype](short-tool-view-screen.md) gave "do not keep": 33 invalid tool calls with the short view, and 30 without it.
That screen used a superseded model file, and its rule had no margin for the variation between runs. This replay is new evidence. It does not change that result.

## Candidate

The candidate commit is `7276e89078fa86f8cc70ee7c9057d3781e4c8391`, the dev merge of the pull request that adds the [first amendment](#amendment-before-the-first-replay-call).
The [second amendment](#second-amendment-before-the-first-replay-call) gives one changed blob.
At that commit, `git ls-tree` must give these blobs:

| File | Git blob |
| --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `e6fe7a8f62d576c51970dfed4705e7c8a07f503d` |
| `services/proxy/internal/endpoint/mask.go` | `2b0bf18e1c997af3426b8894f203ffb110e4d4d0` |
| `services/proxy/internal/endpoint/tool_view.go` | `7b33b0973761fab947ebe436f91ca9494d98e7dc` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `40ec5f630f33466e4132851ed1a132719f21a95d` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/profiles/clients/opencode.json` | `aca35a12a39e4b46e9a7e24b325871776af7d49a` |
| `scripts/research/masking_replay.py` | `1549c6deb7c54c598117218200b7fa9bcb36e214` |

If a blob is different, make no replay call. First, write a dated amendment on this page with the new blob and its reason.

The short texts are 44 texts of the prototype and one changed text. A changed text is a new candidate and needs a new registration.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, built from the candidate commit.
It runs the product chat handler with a context of 32,768 tokens and an output of 4,096 tokens.
Masking is on in both positions, as in the product. The flag `-short-tool-view` gives the position.

## Sample rule

Use these two round folders on the development server, in this order:

1. `~/chance-rate-baseline/pass1`, from the [chance rate round](chance-rate-and-session-reach.md)
2. `~/gf1268-output-limit/4096`, from the [third round of the output limit test](output-limit-test-third-round.md)

Use only the runs with the client image `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` (OpenCode 2.2.7).

A **request** is a distinct client work request with tools. It can have no tool result.
Its identity is the SHA-256 of the recorded body in canonical JSON (sorted keys, no spaces, UTF-8).
A request belongs to the first run where it occurs, in the order of the folders.
On 2026-12-22, the two folders held 4,141 requests from 216 runs. Each request has the same 12 tools.

Send each request to two launchers, one with the short tool view off and one with it on.
A request is **eligible** when the two engine bodies differ as JSON.
Count a request with no engine call, and exclude it. Refuse the selection when a launcher logs a failed token count.

The selection needs only token counts. Run it with the engine image and model file of this page on the processor, with no booking of the graphics processing unit (GPU).

## Draws

- Draw 150 requests from the sorted hashes of the eligible requests with `random.Random(831)`.
- Use the engine seeds 12, 13, 14 and 15.
- A **pair** is one request and one seed in both switch positions. The draw gives at most 600 pairs.
- The script also has the rules of the [masking replay](product-masking-replay.md#draws) for a small sample: with fewer than 75 eligible requests, seeds 12 to 19. With fewer than 40, there is no replay, and the outcome is INCONCLUSIVE.

Replay the pairs in the order of the sorted sample, then of the seed.
Send the position "off" first in pairs 0, 2, 4 and so on. Send the position "on" first in pairs 1, 3, 5 and so on.

## Engine

| Item | Value |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine settings | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), f16 KV caches, batch and microbatch 1,024, 8 context checkpoints, slot saving on, `LLAMA_ARG_CACHE_RAM=0` |

These are the values of the [chance rate round](chance-rate-and-session-reach.md#fixed-settings). Erase the slot cache before each call.
Send each body to the engine as the launcher sent it. Add only the `seed` field.
All 4,141 recorded bodies ask for 4,096 output tokens, stream the reply and have no seed.

## Measure and rule

An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`, with the tool definitions of the client.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the short tool view on − invalid with it off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

The reason for the margin of 0.05 (5 percentage points): the short tool view changes each work request, and a recorded run has about 19 work requests.
So 5 points is about one more invalid first reply in each run. The form checks ask the engine for a repair of such a reply, so a smaller increase costs less than one repair call for each run.
The masking replay had the same margin.

## Effects of the outcome

The switch stays off in all three outcomes.

- **NO HARM**: the short tool view stays eligible for an integrated round. This replay gives no reason against it.
- **HARM**: a new work item searches the invalid replies for a defect that a repair can remove. A replay number alone does not stop the mechanism (ADR 0027, rule 3).
- **INCONCLUSIVE**: the short tool view stays eligible. The registration of an integrated round that contains it must name this outcome.

The replay runs one time. It has no second run with other seeds or another sample.

## Information with no rule

The score also prints the sum of the prompt tokens and the sum of the elapsed seconds in each position.
The result page gives these numbers as information. They decide nothing. The replay erases the slot cache before each call, so its times are not the times of a session.

## GPU cap

The cap is 14 GPU hours, bookings included. If the cap stops the replay, the outcome is INCONCLUSIVE.
The masking replay used 8.88 GPU hours for 600 pairs.

## Limits

- The replay measures first replies only. It measures no repair, no later turn and no delivered task.
- The recorded requests come from sessions with the long texts. So the replay does not show the path of a session with the short texts.
- The short texts leave more room in the slot. Thus the masking of a long request can be different in the two positions. The result contains this effect.
- The launcher does not have each switch of the product. It has no return of cut reasoning (`ReturnCutReasoning`) and no agent slot (`AgentSlot`), and it makes no repair call.
- The result is for one model file, one engine image and one client version.

## Private records

The manifest and the replay rows have the fields of the [masking replay](product-masking-replay.md#private-records), with one difference: the field `short-tool-view` holds the switch position.
Both files hold private request text, and they stay on the development server. The script prints only counts, hashes and the result tables.

## Commands

Run these commands on the development server, from a checkout of dev with this registration.
`CANDIDATE` is a checkout of the candidate commit. `OUT` is a new private folder. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.

```sh
git -C "$CANDIDATE" ls-tree HEAD services/proxy/internal/endpoint/ services/proxy/internal/endpoint/maskingscreen/ \
  services/proxy/internal/toolmap/ services/proxy/profiles/clients/ scripts/research/masking_replay.py
python3 -m pytest -q tests/e2e/test_masking_replay.py
(cd "$CANDIDATE/services/proxy" && go build -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
sha256sum "$OUT/maskingscreen"
python3 scripts/research/masking_replay.py select --switch short-tool-view --launcher "$OUT/maskingscreen" \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --engine "$ENGINE" --manifest "$OUT/manifest.jsonl" ~/chance-rate-baseline/pass1 ~/gf1268-output-limit/4096
python3 scripts/research/masking_replay.py run --switch short-tool-view --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/masking_replay.py score --switch short-tool-view --manifest "$OUT/manifest.jsonl" \
  --rows "$OUT/rows.jsonl"
```

Write the printed SHA-256 of the launcher and of the manifest in the private round record before the first replay call.
Run the `run` command again in each booking. It continues with the open pairs. A transport failure stops it with no part of a pair written.
Run the `score` command one time, after the last pair or the stop by the cap.

## Amendment before the first replay call

Added on 2026-12-22. No replay call was made before this amendment.
The amendment is the new registration of the changed candidate.

**Changed text.** The old short text of the parameter `agent` was `explore or general`.
The new short text is `Name of an agent from the tool description`.
The client makes the list of agents at run time.
So a fixed list in the parameter text is false when a user adds an agent.
It is also false when a user removes an agent.

**Candidate commit and blobs.** The candidate commit is the dev merge of the pull request that adds this amendment.
The new blob of `services/proxy/profiles/clients/opencode.json` is `aca35a12a39e4b46e9a7e24b325871776af7d49a`.
The old blob was `e2ef01fda054c96c68dae7a678824d4a3dc22f19`.
Pull request #1832 also adds `mask_kept_steps` to the profile.

Pull request #1832 merged before this amendment. It adds the tuned masking behind a switch.
So these other files of the Candidate table have a different blob on this branch:

| File | Old blob | New blob | Reason |
| --- | --- | --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `0ac40bfdf5b32ede693517942a22c1ba108eca63` | `83fc9776a2d6ec1af097d4b28a12e275c24b9eb5` | Pull request #1832 adds the tuned masking behind a switch. |
| `services/proxy/internal/endpoint/mask.go` | `818af10aaacde369946457469c75a6af8452bb56` | `2b0bf18e1c997af3426b8894f203ffb110e4d4d0` | Pull request #1832 adds the tuned masking behind a switch. |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `783a206a45201b614979a25a5bcb0db22ccf0184` | `40ec5f630f33466e4132851ed1a132719f21a95d` | Pull request #1832 adds the tuned masking behind a switch. |
| `services/proxy/internal/toolmap/toolmap.go` | `5bc3c77ed4ed27859778eb94db0b1b719a49697c` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` | Pull request #1832 adds the tuned masking behind a switch. |
| `scripts/research/masking_replay.py` | `72577feb4cc363894ef12be3b09b52f3b1574adf` | `1549c6deb7c54c598117218200b7fa9bcb36e214` | Pull request #1832 adds the tuned masking behind a switch. |

The blob of `services/proxy/internal/endpoint/tool_view.go` does not change.

**Limit.** The replay does not test this change of text for users with their own agents.
All recorded requests have the same subagent tool.

**Unchanged.** The sample, the draws, the seeds, the engine, the measure, the margin, the outcomes and the cap do not change.

## Second amendment before the first replay call

Added on 2026-12-22. No replay call was made before this amendment.

**Candidate commit.** The candidate commit is `7276e89078fa86f8cc70ee7c9057d3781e4c8391`, the dev merge of pull request #1836.

**Changed blob.** One file of the Candidate table has a different blob at this commit:

| File | Old blob | New blob | Reason |
| --- | --- | --- | --- |
| `services/proxy/internal/endpoint/chat.go` | `83fc9776a2d6ec1af097d4b28a12e275c24b9eb5` | `e6fe7a8f62d576c51970dfed4705e7c8a07f503d` | Pull request #1834 adds the switch `ApplyGate`. |

Pull request #1834 merged before pull request #1836, and the first amendment did not name this change.
The launcher does not set `ApplyGate`, so the gate is off in both switch positions.
The other six blobs of the Candidate table do not change.

**Unchanged.** This amendment changes no sample, draw, seed, engine setting, measure, margin, outcome or cap.
