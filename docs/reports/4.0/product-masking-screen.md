# Registration for the product masking screen

Registered on 2026-12-10, before collecting product results. The question is whether replacing old tool results saves input tokens within the registered harm margin. [Issue #1140](https://github.com/inferstep/ATLAS/issues/1140)

Corrected on 2026-12-11, after collection started. The long-task selection sentence in "Tasks, order and settings" now states the rule of experiment P0-2. Both wordings select the same 12 tasks. The frozen development split has four long tasks with one message and four with three messages. [Frozen development split](../phase0-development-split.md)

Part 8, section 8.8, row 2.5a calls for repeating experiment P0-2. That experiment shortened tool descriptions. The short descriptions produced 33 invalid first replies against 30 with the original descriptions. The experiment rejected shortening and tool hiding. This comparison uses the harm rule from Part 5, section 5.4 on the masking mechanism from Part 3, section 3.7. Both arms keep every client tool and its full schema. [P0-2 methods and results](short-tool-view-screen.md)

## Arms and exposure

Use the same product endpoint for both arms. Switch masking off for the control and on for the treatment. Keep all other mechanisms off, including reply repair. Run both arms through the Phase 0 harness in mode B. This mode records the client request and each call from the endpoint to the engine.

Freeze the retention count at three **tool results**. A single assistant message can produce several results. The Phase 0 prototype counted assistant steps. Only tool result content can change. Keep message order, call identifiers, system and user text, tool descriptions, and schemas.

Apply the same eligibility rule to the original client input in both arms. Work turns and recognized compaction requests qualify when the masking rule has result content to replace. Keep ordinary chat and title calls intact. For in-budget requests, require an older result and at least 16,384 original prompt tokens. Reserve room for the requested output in the 32,768-token slot. For managed overflow, apply masking before cutting an oversized result under Part 3, section 3.7.

Record the eligible request numbers, including requests in the control that would qualify with masking on. Derive them from the original request, the product's request classification and its window and output budget. Evaluate the control rule offline if necessary. Keep this evidence with the turn records specified in Part 3, section 3.13.

Count an actual change only when a result body differs in the request received by the engine. Count each request once, regardless of how many results changed. Report eligible and changed request counts for each arm. Zero changed requests in the treatment makes the screen inconclusive.

## Tasks, order and settings

Use the corrected private development split. Sort each size group by task identifier. Select the first four short tasks and the first four medium tasks. Among long tasks, select the first two session scripts and the first two other tasks. A session script is a task with three messages. Use the same 12 tasks in both arms. [Frozen development split](../phase0-development-split.md)

Visit the selected tasks in identifier order. For each task, run seed 12 with masking off, then on. Run seed 13 with masking on, then off. Finish each pair before starting another. This gives 24 runs per arm and 48 total. Keep every attempted run in the evidence. Record interruptions and protocol faults before any further collection.

| Input | Fixed setting for both arms |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`. Suite SHA-256 fingerprint `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Phase 0 harness | Clean checkout at `cf10a5b95d4796dd8b36967ad7e1befe73b96d08`. Use its relay, output allowance and grading rules. |
| Product | Freeze one clean candidate commit and executable fingerprint before the first run. Record them with each arm's launch settings. Use the same executable for all 48 runs. |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`. Use the harness configuration and the client's sampling settings. The relay sets the registered seed. |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`. Model and tokenizer file SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`. Steering off. |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`. Gate G1 image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`. |
| Engine settings | Book the development RTX 5060 Ti. Use stock attention, 16-bit key and value caches, batch and microbatch 1,024, and eight context checkpoints per slot. Enable slot saving. |
| Slots and limits | Two slots of 32,768 tokens each. Let the engine choose the slot under the same settings in both arms. Record each call's assigned slot from the engine log. Set the output limit to 4,096. Keep the harness's remaining-token cap. |
| Per-run limits | Short, 9 calls and 75,000 tokens. Medium, 16 and 155,000. Long, 30 and 340,000. Count side calls and output tokens against these limits. |
| Grading | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`. Run the suite controls and hidden obligation checks through the harness. |
| Isolation | Start each run in a fresh client container with a fresh workspace, client configuration and endpoint session store. Disable client network access. Erase both engine slots before each run. |

Capture the engine build, image digest, actual flags, slot properties and booking receipt. Check them against this table before scoring. The earlier P0-2 engine and checkpoint settings differ from the product pin. [Gate G1 engine evidence](gate-g1.md)

## Measures and decisions

- **Invalid first replies.** Score the first engine reply to each admitted work request, including a reply the relay withheld. Count at most one invalid reply per request. Count empty visible output without a call, a tool call cut at the output limit, an unknown name, or arguments that violate the client schema. Reasoning alone is empty. Visible text cut at the limit counts only if another invalid condition holds.
- **Unknown calls.** Count each call to a name absent from that request's client tool list. Inspect every engine reply, including side calls. Join streamed call fragments by choice and call index. Both arms use the same scorer. Expect one engine call per request that reaches inference. A recorded rejection before inference contributes no model reply or prompt tokens.
- **Completion and delivery.** Count completed runs by harness status `ok`. Count a delivery only with status `ok` and grade `pass`. Count unverified runs as undelivered, including runs with a passing final workspace. Review every undelivered run. Record the cause when the evidence establishes it. Use “unknown” when it does not.
- **Engine refusals.** Keep a reviewed, unverified run in the undelivered count when the engine returns an error. Require the recorded error status and error body. A refusal contributes no first reply, unknown calls or prompt tokens. Keep measurements from other calls in that run. Report the number of affected runs in each arm and the counts by status and error type. Group unrecognized error types under “other engine error” and keep the details in the private review. Each run counts once in the arm total and once per observed cause. A missing response or an engine error in a verified run makes the screen inconclusive.
- **Cost.** Report the total and median engine prompt tokens over work calls. Report the median elapsed seconds over all 24 runs in each arm. Keep the run times, engine usage and task-seed pairs for the reviewer.
- **No-harm rule.** More invalid first replies with masking fails the screen. A loss of two deliveries in 24 is within the margin. A loss of three or more fails. Compare absolute counts and report deliveries in both arms, each arm alone, and neither arm. Missing evidence or a grading fault makes the result inconclusive.

The no-harm screen cannot establish a delivery improvement. The product decision also requires a verified saving on matched, affected inputs. Replay the same original requests in both switch positions on the product pin. Measure engine prompt tokens, cached tokens and total elapsed time per turn. Keep the session order and cache conditions matched. Report the size range, matched request count and distinct session count.

Apply the P0-6 timing rule in the proposed size range. The median masked turn must take at most the median control time. Follow the registered layout repair and crossover rule if timing fails. The earlier 16,384-token crossover came from four turns in two sessions after a layout repair. Validate it on the product pin. The live arms can take different actions, so their token medians alone cannot verify a saving. [P0-6 cache and timing results](prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget)

Require actual exposure, a measured token saving, the timing check and both no-harm conditions before accepting masking. Record harm or an inconclusive result and reassess. Issue #1140 stays open pending the product evidence.

## Collection and repeat commands

From the pinned harness checkout, run this command once per task, seed and switch position in the registered order. Set `SUITE` to the private suite. Set `ARM_DIR` to the private output directory for that switch position. Set `CLIENT` and `GRADER` to the image IDs above.

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" \
  --out "$ARM_DIR" --client-image "$CLIENT" --grader-image "$GRADER" \
  --engine-url "$ENGINE" --endpoint-url "$PRODUCT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096
```

`ENGINE` is the bare engine address. `PRODUCT` is the product endpoint address for the selected switch position. `DOOR` is the harness listener in host:port form. Configure the product to send model calls through this listener. Verify the masking switch in the launch record. Match the engine log to the numbered calls, including side calls. If the engine refused a call before assigning a slot, record that outcome.

Keep each arm's `runs.jsonl` and its `requests/` directory. Create a private `masking.jsonl` index from the product records and failure reviews. Write one object per run, including runs with zero eligible requests. Each object contains these fields.

| Field | Evidence |
| --- | --- |
| `run` | Exact harness run identifier |
| `product_commit` | Full revision of the executable in the launch record |
| `masking` | Boolean switch value from that launch |
| `eligible_requests` | List of eligible client request numbers from the harness recording for that run |
| `review` | Required for an unverified run. Give the established cause or “unknown” and the evidence reference. |

The scorer pairs client admissions with numbered engine calls. The relay records the number of earlier calls when it admits each client request. This pairing also works when a side request arrives while a work request waits. The scorer checks tool definitions and compares the recorded message bodies for actual changes.

Keep task text, raw transcripts, workspaces, launch evidence and reviews in owner-only storage. Fingerprint the private inputs and outputs with SHA-256. Publish aggregate results, the evidence manifest fingerprint and the repeat commands. From this report's checkout, run the synthetic scoring check and reproduce the private table as follows.

```sh
python3 -m pytest -q tests/e2e/test_masking_screen.py
(cd "$ROUND" && sha256sum --check --quiet manifest.sha256 && sha256sum manifest.sha256)
python3 scripts/research/masking_screen.py "$SUITE" "$ROUND/off" "$ROUND/on"
```

The synthetic boundary case has 12 invalid first replies and 24 unknown calls per arm. Each arm completes 23 runs and records one unverified run. With deliveries of 23 against 21, the screen stays within the margin. With 23 against 20, it reports harm.
