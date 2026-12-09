# Stock llama.cpp conformance, December 2026

**With eight context checkpoints, the stock image passes all six cases.** On December 6, 2026, the model tests passed
five times in sequence with `--ctx-checkpoints 8`, the setting that this change ships. The section
"Eight checkpoints, 2026-12-06" records it. Before that, with `--ctx-checkpoints 0`, the prompt reuse case failed
in each run of December 2. On December 4, two experimental settings passed all six cases.
The stock-image condition of Gate G1 stays open until a nightly run passes on the image that the `dev` branch publishes.
On December 6, the shipped revision and two newer llama.cpp versions each passed all six cases with `--ctx-checkpoints 8`.
Board item GF-608 then moved the images to llama.cpp v1.1.1 (`1579b02545274244eb159d204218d8dfab37baf0`). The image that it built from the branch passed the 36 model tests; the [E-1 report](experiment-e1-llama-pin.md#move-to-v111-2026-12-06) records that run. The sections below keep the results of the earlier revision `2e97c5f9`.

The pass of December 1, 2026 is a historical result: all six cases passed in 4.70 seconds, but the prompt reuse case
of that day sent two identical prompts. The section "Run" records it.
Experiment E-1 covers the engine revision decision (4.0 plan: Part 8, `8-roadmap.md`, Phase 1; Part 5, `5-experiments.md`, Experiment E-1).

## Eight checkpoints, 2026-12-06

Board item GF-294 changed both launchers from `--ctx-checkpoints 0` to `--ctx-checkpoints 8` (4.0 plan, Part 8, Phase 1, row 1.8).
The [prompt cache replay report](prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget) gives the measurement behind the value 8.

| Item | Value |
|---|---|
| Tested ATLAS branch revision | `963045018013967be4a002570cbe29d0a1c86f1c` |
| CUDA image | `ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`, the image of [Run](#run) |
| Entrypoint | The file `services/inference/entrypoint-v3.1.sh` of the tested revision (SHA-256 `00b7a669df95133deca5d10dca02726cd8432ac3a161440d04a4e7769d14d771`), mounted over the entrypoint of the image |
| Stock llama.cpp revision | `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1`. The server logged `b1-2e97c5f`. |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Launch settings | 65,536 context tokens, two slots, the default cache types and batch sizes of the entrypoint |
| Host memory limit | 10 GiB on the container, with no swap (`--memory 10g --memory-swap 10g`) |
| Graphics card | NVIDIA GeForce RTX 5060 Ti, 16,311 MiB, driver 595.71.05. The server loaded all 49 layers on the card. |
| Booking | `gpu-HX2J4B`, 30-minute limit. The command ran from 10:23:14 to 10:26:02 UTC: 0.047 card hours. |

The image was not built again. No file in `services/inference` changed between the image build revision and the tested
revision, except the one argument in the entrypoint. The run mounted the entrypoint of the branch, so the image and the
branch differ in no other file of the image.

The running server reported this command, and `/props` reported two slots of 32,768 tokens:

```text
/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2
--cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --mlock -b 1024 -ub 1024
--slot-save-path /tmp/slots --ctx-checkpoints 8 --embeddings --pooling none --jinja
--control-vector-scaled /models/ast_edit_steering.gguf:0.5
```

The entrypoint added the control vector because the mounted model folder holds one for this model.
The runs of December 2 mounted the same folder.

Each run is the full model group: the 30 tests of `tests/infrastructure/test_llm.py` and the six conformance cases.
`scripts/tests_counted.py model` accepted each result file.

| Run | Collected | Passed | Skipped | Processed prompt tokens on slot 0, first / second request |
|---|---:|---:|---:|---|
| 1 | 36 | 36 | 0 | 674 / 5 |
| 2 | 36 | 36 | 0 | 674 / 5 |
| 3 | 36 | 36 | 0 | 670 / 5 |
| 4 | 36 | 36 | 0 | 671 / 5 |
| 5 | 36 | 36 | 0 | 671 / 5 |

**Memory.** The peak memory of the container was 6,547,529,728 bytes (6,244 MiB) of the 10,240 MiB limit.
The kernel counted no memory limit event and no kill. These five runs use short prompts.
They do not show the memory of long sessions; the replay report measures that.

**Engine log.** Across the five runs the engine logged 6 checkpoint creations and 14 restorations.
It also logged `forcing full prompt re-processing due to lack of cache data` 140 times.
This run did not find which requests cause these lines. The second request of each prompt reuse pair is not one of them:
it processed 5 tokens.

**Commands.** On the graphics card machine, inside the booking:

```bash
docker run -d --name engine --gpus all -p 127.0.0.1:18294:8080 \
  --memory 10g --memory-swap 10g --ulimit memlock=-1 \
  -v "$ENTRYPOINT:/entrypoint.sh:ro" -v "$MODELS:/models:ro" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=65536 -e PARALLEL_SLOTS=2 "$IMAGE"
docker exec engine cat /proc/1/cmdline | tr '\0' ' '
docker exec engine cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
```

In the tested checkout, with pytest 9.1.1 and httpx 0.28.1, five times with `n` from 1 to 5:

```bash
export LLAMA_URL=http://127.0.0.1:18294 ATLAS_MODEL_NAME=gemma-4-12b-it-Q4_K_M ATLAS_CTX_SIZE=65536 ATLAS_PARALLEL_SLOTS=2
python -m pytest -q -rA -m integration $(python scripts/tests_counted.py --files model) --junitxml="r$n.xml"
python scripts/tests_counted.py model "r$n.xml"
```

## Defect with checkpoints off: the cache is not reused for a shared start, 2026-12-02

**The stock image fails the prompt reuse case since the case sends two different ends.**
The run of December 1, 2026 sent two identical prompts. An engine that reuses only an identical prompt passes that.
The case now sends two prompts with the same long start and different ends of equal token length.

- Booking `gpu-3MSCU8` ran the model tests five times on the same CUDA image, with 16,384 context tokens in two slots.
  In each run 35 tests passed and `test_prompt_reuse_on_one_slot` failed.
- The processed prompt tokens of the first and the second request were 674/674, 674/674, 670/670, 675/675 and 675/675.
- Booking `gpu-THF9PG` repeated the five runs, with the same result.
  The processed prompt tokens were 674/674, 670/670, 672/672, 675/675 and 673/673.
- Booking `gpu-X4FUGY` repeated the five runs on the final test revision, with the same result.
  The processed prompt tokens were 674/674, 676/676, 675/675, 674/674 and 674/674.
- For each such request the engine logged `forcing full prompt re-processing due to lack of cache data (likely due to
  SWA or hybrid/recurrent memory ...)`, with `n_swa = 1024`.

With `--ctx-checkpoints 0`, the stock image does not pass this case. The section "Eight checkpoints, 2026-12-06" records the repair.

## Cache setting comparison, 2026-12-04

Board item GF-534 compares the shipped setting with two candidates for the prompt-cache experiment
(4.0 plan, Part 5, experiment P0-6). The comparison uses the image, engine revision and model file
listed in [Run](#run). It uses the smaller slots from December 2.

| Item | Value |
|---|---|
| Test checkout | `1b8eb6780a04baf4403ce031a6c7fc78c16537e9` |
| Booking | `gpu-HDCREJ`, 30-minute limit. The command ran from 20:15:49 to 20:16:29 UTC. |
| Context | 16,384 tokens in two slots of 8,192 tokens each |
| Graphics card | NVIDIA GeForce RTX 5060 Ti, 16,311 MiB, driver 595.71.05. Each server loaded all 49 layers on the card. |

The running servers reported two slots of 8,192 tokens in `/props`.

**Common launch arguments**

```text
/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 16384
-ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0
--port 8080 --flash-attn on --mlock -b 1024 -ub 1024 --slot-save-path /tmp/slots
--embeddings --pooling none --jinja
```

| Setting | Cache arguments |
|---|---|
| Shipped | Normal sliding-window attention, `--ctx-checkpoints 0` |
| Full sliding-window cache | `--ctx-checkpoints 0 --swa-full` |
| Context checkpoints | Normal sliding-window attention, `--ctx-checkpoints 32` |

The engine help reports a default maximum of 32 checkpoints per slot and a checkpoint interval of 8,192 processed tokens.
The shipped entrypoint sets the maximum to zero. The checkpoint candidate restores the default maximum and uses the default
interval. For each candidate, the run changed only the cache arguments in a temporary copy of the entrypoint.

Each setting starts a new server. Each pair runs the nightly prompt reuse case on slot 0 with a fresh
prefix and two different endings of equal token length. A smaller second `timings.prompt_n` passes.
A candidate must pass all five pairs and all six engine conformance cases without skips to qualify
for wider testing.

Booking `gpu-3HF5KR` ended before any of the three settings started. The version probe lacked access
to the CUDA driver library. The booking service refused a second request while it was closing the first booking.
The probe ran with card access in the next booking.

All three settings started in `gpu-HDCREJ`. The run logged no launch or memory failure in that booking.
The table gives the first and second processed-token counts for each completed pair.

| Run | Shipped | Full sliding-window cache | Context checkpoints |
|---|---|---|---|
| Pair 1 | 674 / 674 | 672 / 1 | 675 / 5 |
| Pair 2 | 673 / 673 | 673 / 1 | 668 / 5 |
| Pair 3 | 673 / 673 | 673 / 1 | 672 / 5 |
| Pair 4 | 674 / 674 | 674 / 1 | 672 / 5 |
| Pair 5 | 674 / 674 | 673 / 1 | 673 / 5 |
| Pairs passed | 0 of 5 | 5 of 5 | 5 of 5 |
| Conformance suite | Not run | 6 passed, 0 skipped | 6 passed, 0 skipped |
| Pair in the conformance suite | No measurement | 671 / 1 | 671 / 5 |

The shipped setting logged full prompt reprocessing on five second requests and four first requests. The engine reported
`n_swa = 1024`, the sliding-window size. The logs for the shipped setting and the full sliding-window cache showed no
checkpoint creation or restoration. The checkpoint candidate logged 8 creations and 13 restorations across the five pairs
and the suite. It restored a checkpoint on the second request of every pair.

**Both experimental settings qualify for wider testing.** Experiment P0-6 owns the ten-session replay, the time and
memory measurements, and the release setting decision.

## Shared-prefix test on three engine versions, 2026-12-06

Board item GF-579 ran the prompt reuse case on the shipped engine revision and on llama.cpp v1.1.1 and v1.1.0.
Each version ran with `--ctx-checkpoints 0` and with `--ctx-checkpoints 8`, at 65,536 context tokens in two slots.

| Version | `--ctx-checkpoints 0` | `--ctx-checkpoints 8` | Conformance suite with 8 |
|---|---|---|---|
| Shipped revision `2e97c5f9` | 0 of 5 pairs | 5 of 5 pairs | 6 passed, 0 skipped |
| v1.1.1 | 0 of 5 pairs | 5 of 5 pairs | 6 passed, 0 skipped |
| v1.1.0 | 0 of 5 pairs | 5 of 5 pairs | 6 passed, 0 skipped |

**The setting `--ctx-checkpoints 0` causes the failure of the prompt reuse case, on each version.**
With eight checkpoints, the second request of each pair processed 5 tokens.
The [E-1 report](experiment-e1-llama-pin.md#shared-prefix-cause-test-2026-12-06) gives the method, the token counts, the engine log lines and the bookings.

**Decision on the shipped setting.** The setting to ship is `--ctx-checkpoints 8` on the current engine revision.
At the time of this test, dev at `770e9e5678e5832654a0785633bac2f30a8e06a7` had `--ctx-checkpoints 0`. The change of board item GF-294 sets 8 in both launchers, and the section "Eight checkpoints, 2026-12-06" records it.
The stock-image condition of Gate G1 stays open until a nightly run passes on the new image.

## Run

| Item | Value |
|---|---|
| Tested ATLAS branch revision | `cb4a38ba5b0cb040d337c586f03d38a73d7d18c9` |
| Image build revision | `01b9f5dd360a2634efeb3c618606542251afe7eb` ([published build](https://github.com/inferstep/ATLAS/actions/runs/46743255620)) |
| Stock llama.cpp revision | `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1` ([build file](https://github.com/inferstep/ATLAS/blob/01b9f5dd360a2634efeb3c618606542251afe7eb/services/inference/Dockerfile.v31#L69)). The server logged `b1-2e97c5f`. |
| CUDA image | `ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9` |
| Linux x86-64 image manifest | `sha256:eaf9acc9afc34d4f371c3084290e9c7040bd5ac798d4ec5ccb4c06e908147d8e` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Launch settings | 65,536 context tokens, two slots of 32,768 tokens each. Both cache types were `f16`. Batch and microbatch sizes were 1,024. |
| Graphics card | One NVIDIA GeForce RTX 5060 Ti, 16,311 MiB, driver 595.71.05. The server loaded all 49 layers on the card. |
| Booking | `gpu-PDYD2W`, 30-minute limit |
| Measured card time | 0.0033 card hours. The booked command ran from 21:18:12 to 21:18:24 UTC, including startup and container removal. |

## Observations

| Case | Observed result |
|---|---|
| Complete tool reply | One `echo_color` call with `{"color":"blue"}`. The finish reason was `tool_calls`. Usage was 68 prompt, 89 completion, and 157 total tokens. |
| Streamed tool reply | Call index 0 reconstructed to `echo_color` with `{"color":"blue"}`. The finish reason was `tool_calls`. Usage was 68 prompt, 89 completion, and 157 total tokens. The stream ended with `[DONE]`. |
| Slot context | `/props` reported `total_slots=2` and `default_generation_settings.n_ctx=32768`. |
| Token IDs | For `The sky is blue.`, `/tokenize` returned `[818, 7217, 563, 3730, 236761]`. |
| Prompt reuse | With `cache_prompt=true`, slot 0 processed 672 prompt tokens on the first request and 1 on the repeat (`timings.prompt_n`). |
| First-token log probability | The reply contained one token, ID 100, with log probability `-3.099446303167497e-06`. The server returned all three requested alternatives, listed below. |

| Alternative token ID | Log probability |
|---|---:|
| 100 | -3.099446303167497e-06 |
| 101 | -13.81830883026123 |
| 236820 | -14.482624053955078 |

## Reproduce the runs

On the graphics card machine, use the tested checkout and a Python environment with pytest and httpx.
The recorded run used pytest 8.4.2 and httpx 0.28.1. Save this script as `/tmp/engine-check.sh` on that machine.

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$1"
model_file=$2
python=$3
export ATLAS_MODEL_NAME=gemma-4-12b-it-Q4_K_M
export ATLAS_CTX_SIZE="${4:-65536}" ATLAS_PARALLEL_SLOTS=2
image=ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9
setting=${5:-stock}
case "$setting" in
  stock) cache_flags='--ctx-checkpoints 0' ;;
  swa-full) cache_flags='--ctx-checkpoints 0 --swa-full' ;;
  checkpoints) cache_flags='--ctx-checkpoints 32' ;;
  *) exit 2 ;;
esac
container=
entrypoint=
cleanup() {
  if [[ -n "$container" ]]; then
    docker logs "$container" || true
    docker rm -f "$container" >/dev/null
  fi
  if [[ -n "$entrypoint" ]]; then
    rm -f "$entrypoint"
  fi
}
trap cleanup EXIT
entrypoint_args=()
if [[ "$setting" != stock ]]; then
  entrypoint=$(mktemp)
  docker run --rm --entrypoint cat "$image" /entrypoint.sh |
    sed "s/--ctx-checkpoints 0 /$cache_flags /" >"$entrypoint"
  chmod 755 "$entrypoint"
  entrypoint_args=(-v "$entrypoint:/entrypoint.sh:ro")
fi
container=$(docker run -d --gpus all -p 127.0.0.1::8080 \
  -v "$model_file:/models/$ATLAS_MODEL_NAME.gguf:ro" \
  -e "MODEL_PATH=/models/$ATLAS_MODEL_NAME.gguf" \
  -e CONTEXT_LENGTH="$ATLAS_CTX_SIZE" -e PARALLEL_SLOTS="$ATLAS_PARALLEL_SLOTS" \
  -e KV_CACHE_TYPE_K=f16 -e KV_CACHE_TYPE_V=f16 -e BATCH_SIZE=1024 -e UBATCH_SIZE=1024 \
  "${entrypoint_args[@]}" "$image")
LLAMA_URL="http://$(docker port "$container" 8080/tcp)"
export LLAMA_URL
curl -fsS --retry 120 --retry-delay 1 --retry-connrefused --max-time 3 "$LLAMA_URL/health"
test_file=tests/infrastructure/test_engine_conformance.py
if [[ "$ATLAS_CTX_SIZE" == 65536 ]]; then
  "$python" -m pytest -m integration -v -rA "$test_file"
else
  docker exec "$container" cat /proc/1/cmdline | tr '\0' ' '
  printf '\n'
  curl -fsS "$LLAMA_URL/props"
  reuse_case="$test_file::TestStockLlamaCpp::test_prompt_reuse_on_one_slot"
  passes=0
  for pair in 1 2 3 4 5; do
    echo "$setting pair $pair"
    if output=$("$python" -m pytest -m integration -s "$reuse_case" 2>&1) &&
      grep -Eq '= 1 passed in .* =' <<<"$output"; then
      passes=$((passes + 1))
    fi
    printf '%s\n' "$output"
  done
  if [[ "$setting" != stock && "$passes" == 5 ]]; then
    "$python" -m pytest -m integration -rA "$test_file"
  fi
fi
```

Set `CHECKOUT`, `MODEL_FILE`, and `PYTHON` to absolute paths on the graphics card machine.
Start the script through the booking service.

```bash
gemba-gpu-run --minutes 30 --on-vm -- bash /tmp/engine-check.sh "$CHECKOUT" "$MODEL_FILE" "$PYTHON"
```

For the cache comparison, use the December 4 checkout and run the three settings in one booking.

```bash
gemba-gpu-run --minutes 30 --on-vm -- bash -c '
  for setting in stock swa-full checkpoints; do
    bash /tmp/engine-check.sh "$@" 16384 "$setting"
  done
' bash "$CHECKOUT" "$MODEL_FILE" "$PYTHON"
```

Each prompt reuse case starts with a fresh random prefix. The first token count can vary between runs.
