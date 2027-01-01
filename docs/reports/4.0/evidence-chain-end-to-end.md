# The end-to-end run of the evidence chain

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

[Issue #1769](https://github.com/inferstep/ATLAS/issues/1769), part 5. The [design](evidence-chain.md) defines each term and each rule.

The evidence chain has three parts: the work state block, the repair after a failed check, and the completion note.
The switch `EvidenceChain` controls all three, and it is off. This page answers two questions about them:

1. Do the three parts and the V3 service run together with the real client, and does the switch turn all of them off?
2. Is each number that [the integrated round](evidence-chain.md#what-the-integrated-round-reports) reports really in the records?

**This run is no measurement of a gain.** The page gives no number of delivered runs, no grade and no comparison of the two positions.
The result for users is "not measured".

## The rules of the run

These rules were fixed before the first run that counts.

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
| Endpoint program, built after the commit with go1.26.2 | `db29ac5bf06fd8b996979979d8f884d939a40fc38a3549eeb7d7fd0d22924d9d` |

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

## Result

**Both answers are yes.** The three parts and the V3 service ran together with the real client, and the switch turned all of them off.
Each number of the integrated round has its field in the records.

The run was on 2026-12-22, with the commit [`659af10b`](https://github.com/inferstep/ATLAS/commit/659af10b8d34bacfca4188858c5cae0fbea3c580).
That commit is from 09:42 UTC, and the first run that counts started after 10:56 UTC.

- The setup check passed on the first try.
- The first set has 16 of 16 complete runs, all with the status `ok`. Each task ran in each position with the seed 1418001.
- No run stopped, and no run was done again.
- The first set has replaced repairs. So, by the stop rule, there was no second set.

### The switch

| Count of machine events | Off | On |
| --- | ---: | ---: |
| Log lines with the stage `work_state` (blocks) | 0 | 67, all `added` |
| Log lines `candidate request` (repairs) | 0 | 4, all `replaced` |
| Log lines with the stage `completion_note` | 0 | 13 |
| Client replies that hold a note | 0 | 13 |
| Engine calls with the header `X-ATLAS-V3-Invocation-ID` | 0 | 16 |

**A repair that replaces the reply was seen live**, four times. This page does not say if a repair was right.

**The calls of V3 are in the records of the harness.** The 16 calls belong to 4 requests, with 4 calls for each request.
Each call has the headers `X-ATLAS-Request-ID` and `X-ATLAS-V3-Invocation-ID`. The candidate capture has 5 records for each of the same 4 requests, and the log names the same 4 requests.

### The source of each number

The letters are those of [the table of the round](evidence-chain.md#what-the-integrated-round-reports). A cell tells how many runs or requests have the field.
The cells of the two positions are no comparison: they count different requests.

| Number | Off | On |
| --- | --- | --- |
| (a) Meaningful result before the first claim | 8 of 8 runs have a client request and a turn | 8 of 8 runs |
| (b) Test results with no collected test | 19 of 23 test results have a class | 15 of 17 test results have a class |
| (c) Generated tokens of the checks | 166 of 166 model calls have `completion_tokens`. No repair occurred. | 158 of 158 model calls. 4 of 4 repairs have `usage`. |
| (d) Prompt tokens that the engine read | 166 of 166 model calls have `timings.prompt_n`. V3 made no call. | 158 of 158 model calls, 16 of them from V3 |
| (e) Harmed pairs | 8 of 8 runs have a status and a grade. No block or repair occurred. | 8 of 8 runs. 67 of 67 blocks and 4 of 4 repairs belong to a run. |
| (f) Repairs that made correct work wrong | No repair occurred. 156 of 156 client requests have a `request_id`. | 4 of 4 replaced repairs have the hidden check before and after. 134 of 134 client requests have a `request_id`. |
| (g) Failed checks on wrong work | 8 of 8 runs have a status and a grade | 8 of 8 runs |
| (h) Delivered work with no recognized test | 8 of 8 runs have a status and a grade. No note occurred. | 8 of 8 runs have a status and a grade. 7 of 8 runs have a note. |

**Six test results have no class**, four in the position off and two in the position on. The frozen rule reads more commands as a test than the classifier does.
In five results, the command is a program whose own output reports test cases. In one, it is a `python3 -c` command with `assert` lines.
The script never counts such a result as meaningful, and it prints their number beside (a) and (b). [The stored runs](evidence-chain.md#a-second-look-after-the-count) show the first form too.

The harness refused 1 request in the position off and 7 in the position on, because the run had used its generated tokens. These requests never reached the engine, so they have no fields.

### What the integrated round must do

- **Turn on the candidate capture:** set `ATLAS_V3_CAPTURE_POOL` for the V3 service. Without it, no record tells which candidates a repair had. Its limit is 64 MiB for one file, so use a new file for each set.
- **Point V3 at the engine door of the harness**, not at the engine. Else the harness has no record of the calls of V3, and number (d) is too low.
- **Use a harness of the tested commit or newer.** An older harness does not record the `request_id`, so number (f) has no source.

### Limits

- Eight tasks and one seed show that the parts run and that the fields exist. They show nothing about a gain. The result for users is not measured.
- The tasks were chosen because a repair can start in them. So the number of repairs tells nothing about other tasks.
- No repair had an outcome other than `replaced`. The fields of the other outcomes were tested only with made-up records.

### Private records

The records are in the private folder `gf1418-end-to-end` on the development server. They hold the requests, the logs, the capture and the output of the commands on this page.
A manifest lists the SHA-256 of each file, without the key files and the home folders of the endpoint. The manifest itself has the SHA-256 `8033a5111ecd7852b2cad6b78139a64d9fd70d428deb86881a50a4e77d64ae94`.
