# Stock llama.cpp conformance, 2026-12-01 and 2026-12-02

**The stock image does not pass the engine suite.** On December 2, 2026, five of the six cases passed and the prompt
reuse case failed in each run. The stock-image condition of Gate G1 is not met.

The pass of December 1, 2026 is a historical result: all six cases passed in 4.70 seconds, but the prompt reuse case
of that day sent two identical prompts. The section "Run" records it.
Experiment E-1 covers the engine revision decision (4.0 plan: Part 8, `8-roadmap.md`, Phase 1; Part 5, `5-experiments.md`, Experiment E-1).

## Open defect for Gate G1: the cache is not reused for a shared start, 2026-12-02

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
- Not verified: the effect of other engine settings. Board item GF-534 holds the investigation.

The stock-image condition of Gate G1 is not met until this case passes.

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

## Reproduce the run

On the graphics card machine, use the tested checkout and a Python environment with pytest and httpx.
The recorded run used pytest 8.4.2 and httpx 0.28.1. Save this script as `/tmp/engine-check.sh` on that machine.

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$1"
model_file=$2
python=$3
export ATLAS_MODEL_NAME=gemma-4-12b-it-Q4_K_M
export ATLAS_CTX_SIZE=65536 ATLAS_PARALLEL_SLOTS=2
image=ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9
container=$(docker run -d --gpus all -p 127.0.0.1::8080 \
  -v "$model_file:/models/$ATLAS_MODEL_NAME.gguf:ro" \
  -e "MODEL_PATH=/models/$ATLAS_MODEL_NAME.gguf" \
  -e CONTEXT_LENGTH="$ATLAS_CTX_SIZE" -e PARALLEL_SLOTS="$ATLAS_PARALLEL_SLOTS" \
  -e KV_CACHE_TYPE_K=f16 -e KV_CACHE_TYPE_V=f16 -e BATCH_SIZE=1024 -e UBATCH_SIZE=1024 "$image")
trap 'docker rm -f "$container" >/dev/null' EXIT
LLAMA_URL="http://$(docker port "$container" 8080/tcp)"
export LLAMA_URL
curl -fsS --retry 120 --retry-delay 1 --retry-connrefused --max-time 3 "$LLAMA_URL/health"
"$python" -m pytest -m integration -v -rA tests/infrastructure/test_engine_conformance.py
```

Set `CHECKOUT`, `MODEL_FILE`, and `PYTHON` to absolute paths on the graphics card machine.
Start the script through the booking service.

```bash
gemba-gpu-run --minutes 30 --on-vm -- bash /tmp/engine-check.sh "$CHECKOUT" "$MODEL_FILE" "$PYTHON"
```

The prompt reuse case starts with a fresh random prefix. Its first token count can vary between runs.
