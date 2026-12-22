# The end-to-end run of the evidence chain

[Issue #1769](https://github.com/inferstep/ATLAS/issues/1769), part 5. The [design](evidence-chain.md) defines each term and each rule.

The evidence chain has three parts: the work state block, the repair after a failed check, and the completion note.
The switch `EvidenceChain` controls all three, and it is off. This page answers two questions about them:

1. Do the three parts and the V3 service run together with the real client, and does the switch turn all of them off?
2. Is each number that [the integrated round](evidence-chain.md#what-the-integrated-round-reports) reports really in the records?

**This run is no measurement of a gain.** The page gives no number of delivered runs, no grade and no comparison of the two positions.
The result for users is "not measured".

## The rules of the run

These rules are fixed before the first run that counts.

- **Tasks:** d01, d02, d04, d05, d07, d33, d35 and d38 of the suite `phase0-development-split-v4`.
  A replay of 216 stored runs shows a repair start in 15 runs, and all 15 are runs of these tasks. No grade was used for this choice.
  No run uses one of the 24 new tasks.
- **Seeds:** 1418001 for the first set.
- **Runs:** one run of each task in each position of the switch, so 16 runs for a set. The first pair runs off and then on. Each next pair changes this order.
- **Second set:** if no repair of the first set has the outcome `replaced`, the same 16 runs are done with the seed 1418002.
- **Stop:** the run ends after the first set with a replaced repair, or after the second set, with or without one. There is no third set.
- **Setup check:** before the first set, one run of d01 in each position with the seed 1418000. It checks the setup, and it does not count.
- **Programs:** one endpoint program, built from the commit of this page. Each position has its own process, `HOME` folder and key file.
  The two processes differ only in `ATLAS_EVIDENCE_CHAIN`. Both have the address of the same V3 service, which runs the code of the same commit.
- **A run that counts:** the harness gives the status `ok`, or the client exits with 1 after a reply of the model. A run with a fault of the machine is done again, and this page names it.
- **Grades:** the harness writes the grades to a private file. Nobody opens it. The script of the round prints only the [sources](#commands) of the numbers.

| Part | Value |
| --- | --- |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, two slots of 32,768 tokens, no host prompt cache, no steering vector |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| V3 image | `sha256:e2f579c33c91785d7586c2c9d9db9e0b744d2238000580630e961f578cdd1e75` for Python and its packages. The V3 code of the tested commit is mounted over the code of the image. |
| V3 settings | `ATLAS_INFERENCE_URL` is the engine door of the harness, `ATLAS_PARALLEL_SLOTS=2`, `ATLAS_V3_CAPTURE_POOL` is a private file, `ATLAS_V3_TELEMETRY_DIR=0` |
| Limits | context 32,768 tokens, output 4,096 tokens, `--generated-token-budget` |

| File | SHA-256 |
| --- | --- |
| Model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

## Commands

`CHECKOUT` is a clean checkout of the tested commit, `ROUND` is the private folder of the runs, and `DOOR` is the engine door of the harness as HOST:PORT.

The V3 service and the endpoint of one position. `POSITION` is `off` or `on`, and `VALUE` is `false` or `true`:

```sh
docker run -d --network host -v "$CHECKOUT/services/v3-service:/app:ro" -v "$ROUND/v3:/private" -e ATLAS_V3_PORT="$V3_PORT" \
  -e ATLAS_INFERENCE_URL="http://$DOOR" -e ATLAS_MODEL_NAME=default -e ATLAS_PARALLEL_SLOTS=2 \
  -e ATLAS_V3_CAPTURE_POOL=/private/capture.jsonl -e ATLAS_V3_TELEMETRY_DIR=0 -e ATLAS_LOG_FORMAT=json "$V3_IMAGE"

(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
env -i PATH="$PATH" HOME="$ROUND/home-$POSITION" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/key-$POSITION" \
  ATLAS_PARALLEL_SLOTS=2 ATLAS_PROXY_PORT="$PORT" ATLAS_V3_URL="http://127.0.0.1:$V3_PORT" ATLAS_EVIDENCE_CHAIN="$VALUE" \
  "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-$POSITION.log"
```

One run:

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$POSITION" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget >> "$ROUND/harness.log" 2>&1
```

The sources of the numbers, in the client image, on the processor and with no network. `CLASSIFIER` is the private classifier of the test results:

```sh
python3 scripts/research/evidence_chain_round.py "$CLASSIFIER" "$SUITE" "$ROUND/off" --base-log "$ROUND/endpoint-off.log" \
  --chain-folder "$ROUND/on" --chain-log "$ROUND/endpoint-on.log" --sources
```
