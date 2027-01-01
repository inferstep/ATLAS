# E-1 engine version decision

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**Decision of December 6, 2026: move to llama.cpp v1.1.1 (`1579b02545274244eb159d204218d8dfab37baf0`).** The first two paragraphs below are the earlier record. With eight checkpoints, v1.1.1 passed the 36 model tests and a ten-session replay inside the 10 GiB limit. [Move to v1.1.1](#move-to-v111-2026-12-06)

**Keep llama.cpp at `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1`.** Both v1.1.1 and v1.1.0 processed the entire prompt again in the required shared-prefix test. Each candidate passed the other five conformance tests. The stock-engine condition for Gate G1 remains open. [Issue #1099](https://github.com/inferstep/ATLAS/issues/1099)

**Update of December 6, 2026.** The cache setting `--ctx-checkpoints 0` caused that failure on all three versions. With `--ctx-checkpoints 8`, each version passed the shared-prefix test five times and all six conformance tests. This change keeps the version. [Shared-prefix cause test](#shared-prefix-cause-test-2026-12-06)

## Decision rule

Part 4, section 4.4 and Part 5, section 5.7 require four results before the default version can change.

1. The candidate returns at least as many replies with a valid tool call as the baseline in the 200-request sample.
2. The candidate reuses at least the baseline share of prompt tokens across the five recorded sessions.
3. The start script works with the candidate. The server reports the expected context and streams a complete tool call.
4. All six engine conformance tests pass.

A failure on v1.1.1 triggers one test of v1.1.0. A failure on both releases ends the comparison.

## Replay results

| Pin | Valid | Malformed | Text only | Unmeasured | Valid / recorded replies |
|---|---:|---:|---:|---:|---:|
| 0-baseline | 164 | 10 | 26 | 0 | 164/200 (82.0%) |
| 1-v1.1.1 | 175 | 1 | 24 | 0 | 175/200 (87.5%) |
| 2-v1.1.0 | 156 | 1 | 18 | 25 | 156/175 (89.1%) |

| Pin | Session | Prompt tokens | prompt_n | cache_n | Turns with cache_n | Reused | Reuse ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| 0-baseline | 1 | 84212 | 5775 | 78437 | 9/9 | 78437 | 93.1423% |
| 0-baseline | 2 | 83360 | 16150 | 67210 | 9/9 | 67210 | 80.6262% |
| 0-baseline | 3 | 59283 | 2097 | 57186 | 9/9 | 57186 | 96.4627% |
| 0-baseline | 4 | 52501 | 1183 | 51318 | 9/9 | 51318 | 97.7467% |
| 0-baseline | 5 | 66590 | 5721 | 60869 | 9/9 | 60869 | 91.4086% |
| 0-baseline | All | 345946 | 30926 | 315020 | 45/45 | 315020 | 91.0605% |
| 1-v1.1.1 | 1 | 84212 | 5775 | 78437 | 9/9 | 78437 | 93.1423% |
| 1-v1.1.1 | 2 | 83360 | 16150 | 67210 | 9/9 | 67210 | 80.6262% |
| 1-v1.1.1 | 3 | 59283 | 2097 | 57186 | 9/9 | 57186 | 96.4627% |
| 1-v1.1.1 | 4 | 52501 | 1183 | 51318 | 9/9 | 51318 | 97.7467% |
| 1-v1.1.1 | 5 | 66590 | 5721 | 60869 | 9/9 | 60869 | 91.4086% |
| 1-v1.1.1 | All | 345946 | 30926 | 315020 | 45/45 | 315020 | 91.0605% |
| 2-v1.1.0 | 1 | 84212 | 5775 | 78437 | 9/9 | 78437 | 93.1423% |
| 2-v1.1.0 | 2 | 83360 | 16150 | 67210 | 9/9 | 67210 | 80.6262% |
| 2-v1.1.0 | 3 | 59283 | 2097 | 57186 | 9/9 | 57186 | 96.4627% |
| 2-v1.1.0 | 4 | 52501 | 1183 | 51318 | 9/9 | 51318 | 97.7467% |
| 2-v1.1.0 | 5 | 66590 | 5721 | 60869 | 9/9 | 60869 | 91.4086% |
| 2-v1.1.0 | All | 345946 | 30926 | 315020 | 45/45 | 315020 | 91.0605% |

The private calibration contains 790 work requests from 48 runs. The replay samples evenly spaced indices in manifest order and keeps the request order within each run. A reply counts as valid when at least one structured call names an offered tool and its arguments match the schema. A reply with calls but no valid call counts as malformed. A reply without a structured call counts as text only.

The parse requests use temperature zero, seed one, a single non-streamed reply, and the recorded limit of 4,096 output tokens.
The baseline and v1.1.1 sent one parse request at a time. The fallback used both slots for independent requests to fit the remaining card time. This change in scheduling can affect the generated replies.

The fallback recorded 175 of the planned 200 replies before the deadline. On those same 175 requests, the baseline returned 141 valid replies, v1.1.1 returned 151, and v1.1.0 returned 156. The 25 unmeasured replies leave the fallback's full-sample valid count between 156 and 181. Its conformance failure decides the pin independently of that count.

Each cache replay sends the first ten work turns of five eligible sessions, one at a time on slot zero. It sets `cache_prompt=true` and generates one token per request. Each table entry sums turns 2 through 10. All three engines reported the same token counts on each of the 45 measured turns.

`prompt_n` counts processed tokens. `cache_n` counts tokens reused from the cache. The reuse ratio divides the number of reused tokens by the total prompt tokens. When the engine omits `cache_n`, the script subtracts processed tokens from total prompt tokens, with a minimum of zero.

## Conformance and startup

The baseline used the shipped start script. For each candidate, the test copy removed `--mlock` and used the upstream executable at `/app/llama-server`. All three servers reported two slots of 32,768 tokens in `/props`.

These five tests passed on all three versions.

- `test_chat_tool_call` checked a complete tool call and its token counts.
- `test_streamed_chat_tool_call` reconstructed one tool call, checked the final usage counts, and received the stream terminator.
- `test_context_per_slot` checked the slot count and context reported by the engine.
- `test_tokenize` checked the tokenizer response.
- `test_first_token_logprobs` checked the first token and its alternatives.

Only `TestStockLlamaCpp::test_prompt_reuse_on_one_slot` failed. It sends two prompts with the same long prefix and different endings to slot zero. The second request must process fewer tokens.

**Baseline.** Five passed and one failed in 4.96 seconds. The engine processed 671 tokens on both requests. It logged this line on the second request.

```text
slot update_slots: id  0 | task 182 | forcing full prompt re-processing due to lack of cache data (likely due to SWA or hybrid/recurrent memory, see https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
```

**v1.1.1.** Five passed and one failed in 5.27 seconds. The engine processed 675 tokens on both requests. The second request produced this timing.

```text
0.40.378.499 I slot print_timing: id  0 | task 182 | prompt eval time =     388.10 ms /   675 tokens (    0.57 ms per token,  1739.26 tokens per second)
```

**v1.1.0.** Five passed and one failed in 5.04 seconds. The engine processed 675 tokens on both requests. The second request produced this timing.

```text
0.19.472.327 I slot print_timing: id  0 | task 182 | prompt eval time =     387.01 ms /   675 tokens (    0.57 ms per token,  1744.12 tokens per second)
```

The cache replay measures how many tokens the engine reuses over recorded turns. The conformance test specifically requires reuse when only the prompt ending changes. The engines reused 91.06% of measured tokens across the recorded turns and still failed that test.

E-1 held the Gemma 4 sliding-window attention setting and `--ctx-checkpoints 0` fixed across all three versions. The baseline log reported missing cache data and a sliding-window size of 1,024. In GF-534, enabling the full sliding-window cache or restoring 32 checkpoints repaired the baseline test at 8,192 tokens per slot. E-1 did not vary these settings on either candidate. The [shared-prefix cause test](#shared-prefix-cause-test-2026-12-06) of December 6 varied the checkpoint count on each version. [GF-534 cache comparison](engine-conformance.md#cache-setting-comparison-2026-12-04)

P0-6 found that full sliding-window caches exceeded card memory at 32,768 tokens per slot. Its later 32-checkpoint run reached the container's host memory limit in the sixth session with a batch size of 2,048. The release cache setting remains open. [P0-6 measurements](prompt-cache-replay.md#context-checkpoints-on)

## Shared-prefix cause test, 2026-12-06

**Result: the setting `--ctx-checkpoints 0` caused the shared-prefix failure on all three versions.** No version has a defect of its own in this test. Board item GF-579 ran the test for [issue #1099](https://github.com/inferstep/ATLAS/issues/1099) (Part 4, section 4.4 and Part 5, section 5.7).

### Method

The test used the three images and the model file listed in [Versions and input](#versions-and-input). Before each candidate run, the image label `org.opencontainers.image.revision` matched the commit.

Each version ran two times, and only the checkpoint count changed: `--ctx-checkpoints 0` (control) and `--ctx-checkpoints 8` (treatment). Eight is the count that board items GF-570 and GF-294 chose for the shipped setting.

All six runs used the same settings:

- 65,536 context tokens in two slots of 32,768 tokens each. Each server reported these slots in `/props`.
- Key and value cache types of `f16`, and batch and microbatch sizes of 1,024.
- Normal sliding-window attention and `--verbosity 4`.
- A container memory limit of 10 GiB with no swap (`--memory=10g --memory-swap=10g`).
- Only the model file in the model folder, so the engine loaded no control vector.

Each run used a copy of `services/inference/entrypoint-v3.1.sh`. For the candidates, the copy used the executable `/app/llama-server` and had no `--mlock`, as in E-1.

Each run started a new server. It ran `TestStockLlamaCpp::test_prompt_reuse_on_one_slot` five times on slot 0. Each pair has a new random prefix and two endings of equal token length. After five passes, it ran the full suite of six tests one time.

### Engine flags

The help text of each engine gives these flags. The two candidates have the same help text.

| Flag | Baseline `2e97c5f9` | v1.1.1 and v1.1.0 |
|---|---|---|
| `--swa-full` | Full-size sliding-window cache. Default: false. | The same. |
| `--ctx-checkpoints N` (also `--swa-checkpoints`) | Maximum number of checkpoints for each slot. Default: 32. | The same. |
| Checkpoint spacing | `--checkpoint-every-n-tokens N`. Default: 8,192. The value -1 disables it. | `--checkpoint-min-step N`. Default: 8,192. The value 0 sets no minimum. |
| `--mlock` | Present. | Removed. `--load-mode mlock` replaces it. |

### Measurements

The first table gives the processed prompt tokens (`timings.prompt_n`) of the first and the second request of each pair.

| Version | `--ctx-checkpoints` | Pair 1 | Pair 2 | Pair 3 | Pair 4 | Pair 5 | Pairs passed | Full suite |
|---|---:|---|---|---|---|---|---|---|
| Baseline | 0 | 675 / 675 | 676 / 676 | 673 / 673 | 674 / 674 | 672 / 672 | 0 of 5 | Not run |
| Baseline | 8 | 673 / 5 | 671 / 5 | 672 / 5 | 675 / 5 | 673 / 5 | 5 of 5 | 6 passed, 0 failed, 0 skipped. Pair: 674 / 5. |
| v1.1.1 | 0 | 675 / 675 | 676 / 676 | 671 / 671 | 673 / 673 | 672 / 672 | 0 of 5 | Not run |
| v1.1.1 | 8 | 675 / 5 | 676 / 5 | 674 / 5 | 672 / 5 | 670 / 5 | 5 of 5 | 6 passed, 0 failed, 0 skipped. Pair: 672 / 5. |
| v1.1.0 | 0 | 670 / 670 | 674 / 674 | 672 / 672 | 672 / 672 | 673 / 673 | 0 of 5 | Not run |
| v1.1.0 | 8 | 673 / 5 | 674 / 5 | 676 / 5 | 675 / 5 | 674 / 5 | 5 of 5 | 6 passed, 0 failed, 0 skipped. Pair: 675 / 5. |

The second table gives counts from the engine log of each run. For the runs with eight checkpoints, the counts include the full suite. "Forced full" counts the line `forcing full prompt re-processing due to lack of cache data`.

| Version | Commit | Image digest | `--ctx-checkpoints` | Created | Restored | Forced full | Peak container memory (bytes) |
|---|---|---|---:|---:|---:|---:|---:|
| Baseline | `2e97c5f9` | `sha256:300e0ca4…` | 0 | 0 | 0 | 9 | 6,947,049,472 |
| Baseline | `2e97c5f9` | `sha256:300e0ca4…` | 8 | 8 | 13 | 0 | 697,704,448 |
| v1.1.1 | `1579b025` | `sha256:ff3ec44c…` | 0 | 0 | 0 | 9 | 6,674,485,248 |
| v1.1.1 | `1579b025` | `sha256:ff3ec44c…` | 8 | 24 | 7 | 6 | 4,743,008,256 |
| v1.1.0 | `17152752` | `sha256:3d2ef403…` | 0 | 0 | 0 | 9 | 1,596,821,504 |
| v1.1.0 | `17152752` | `sha256:3d2ef403…` | 8 | 24 | 7 | 6 | 4,744,040,448 |

[Versions and input](#versions-and-input) gives the full commits and digests. No run reached the memory limit, and the kernel stopped no process.

With `--ctx-checkpoints 0`, each version logged the forced full line on the second request of each of the five pairs. It also logged the line on the first request of pairs 2 to 5. This is the line from v1.1.1:

```text
I slot   operator(): id  0 | task 2 | forcing full prompt re-processing due to lack of cache data (likely due to SWA or hybrid/recurrent memory, see https://github.com/ggml-org/llama.cpp/pull/13194#issuecomment-2868343055)
```

Each candidate also logged `context checkpoints disabled` at startup. Each version reported `n_swa = 1024`, the sliding-window size.

With `--ctx-checkpoints 8`, each version restored a checkpoint on the second request of each pair. This is the line from v1.1.1:

```text
I slot   operator(): id  0 | task 3 | restored context checkpoint (pos_min = 0, pos_max = 670, n_tokens = 671, n_past = 670, size = 209.696 MiB)
```

The candidates logged the forced full line six times with eight checkpoints. Four were the first requests of pairs 2 to 5, each with a new prefix. Two were in the full suite: the first request of its pair, and one request on slot 1. No second request of a pair logged it.

### Conditional test with `--swa-full`

This test did not run. Its condition was a candidate that fails with `--ctx-checkpoints 8`, and no candidate failed.

### Conclusion

**Observations.**

- With `--ctx-checkpoints 0`, the baseline, v1.1.1 and v1.1.0 each failed the shared-prefix test in 5 of 5 pairs.
- With `--ctx-checkpoints 8`, each version passed 5 of 5 pairs and 6 of 6 conformance tests with no skip.
- The checkpoint count was the only difference between the two runs of a version.
- The candidates created more checkpoints than the baseline (24 and 8) and restored fewer (7 and 13).
- The peak memory readings differ by a factor of ten between runs of the same engine.

**Established cause.** The failures of v1.1.1 and v1.1.0 in E-1 came from the setting `--ctx-checkpoints 0` with the sliding-window attention of Gemma 4. They did not come from a regression in a llama.cpp version. Three results support this. The baseline failed in the same way. One changed flag repaired each version. Each engine named the missing cache data in its log.

**Hypotheses, not tested.**

- The peak memory readings include page cache of the model file, which depends on the earlier state of the host. This test does not compare memory between versions. P0-6 measured the memory of eight checkpoints on the baseline only. [P0-6 measurements](prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget)
- The candidates save a second checkpoint on the second request of a pair, which the baseline does not. Their host memory in long sessions can differ from the baseline.

**Limits.** The test used one model, one card and a prompt of about 675 tokens, which is shorter than the sliding window. It did not repeat the 200-request replay or the cache replay of E-1 with eight checkpoints.

### Decision

- **Shipped cache setting.** At the time of this test, dev at `770e9e5678e5832654a0785633bac2f30a8e06a7` had `--ctx-checkpoints 0`. The decision is to ship `--ctx-checkpoints 8`. GF-570 measured this count on the baseline inside the 10 GiB limit. GF-294 made the change and verified it on the default image. The test of this section did not edit the start script. [Engine conformance](engine-conformance.md#shared-prefix-test-on-three-engine-versions-2026-12-06)
- **Version.** This change keeps llama.cpp at `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1`. It changes no build file and no start script.
- **Open risk and next step.** With eight checkpoints, v1.1.1 meets result 4 of the [decision rule](#decision-rule). E-1 measured results 1 and 2 with `--ctx-checkpoints 0`. A separate board item decides the change to v1.1.1. It must remove `--mlock`, measure host memory with eight checkpoints, and verify each backend image.

### Card time and commands

Times use UTC on December 6, 2026. Each time covers the booked command, including startup and teardown.

| Booking | Version | Start | End | Seconds |
|---|---|---|---|---:|
| `gpu-PNCK44` | Baseline | 11:37:24 | 11:39:27 | 123 |
| `gpu-7MA4GZ` | v1.1.1 | 13:24:32 | 13:25:25 | 53 |
| `gpu-KFBAPT` | v1.1.0 | 14:39:14 | 14:39:45 | 31 |

The three bookings used 207 seconds (0.0575 card hours). Only one candidate image was on the machine at a time, and each was removed after its run.

To repeat one run, set `IMAGE` to an image from [Versions and input](#versions-and-input) and `COUNT` to 0 or 8. Set `MODEL_FILE` to the model file. Run the commands from a checkout of the repository, inside a booking.

```bash
# The copy of the start script changes only the checkpoint count and the verbosity.
sed "s|--ctx-checkpoints 0 |--ctx-checkpoints $COUNT --verbosity 4 |" \
  services/inference/entrypoint-v3.1.sh > test-entrypoint.sh
# For v1.1.1 and v1.1.0 only: use the upstream executable and remove --mlock.
sed -i -e 's|^exec /usr/local/bin/llama-server |exec /app/llama-server |' -e '/^  --mlock \\$/d' test-entrypoint.sh
chmod 755 test-entrypoint.sh

export ATLAS_MODEL_NAME=gemma-4-12b-it-Q4_K_M ATLAS_CTX_SIZE=65536 ATLAS_PARALLEL_SLOTS=2
container=$(docker run -d --pull=never --gpus all -p 127.0.0.1::8080 \
  --memory=10g --memory-swap=10g --ulimit memlock=-1 \
  --entrypoint /bin/bash -v "$PWD/test-entrypoint.sh:/test-entrypoint.sh:ro" \
  -v "$MODEL_FILE:/models/$ATLAS_MODEL_NAME.gguf:ro" -e "MODEL_PATH=/models/$ATLAS_MODEL_NAME.gguf" \
  -e CONTEXT_LENGTH=65536 -e PARALLEL_SLOTS=2 -e KV_CACHE_TYPE_K=f16 -e KV_CACHE_TYPE_V=f16 \
  -e BATCH_SIZE=1024 -e UBATCH_SIZE=1024 "$IMAGE" /test-entrypoint.sh)
export LLAMA_URL="http://$(docker port "$container" 8080/tcp)"
curl -fsS --retry 240 --retry-delay 2 --retry-connrefused --max-time 3 "$LLAMA_URL/health"

test_file=tests/infrastructure/test_engine_conformance.py
for pair in 1 2 3 4 5; do
  python3 -m pytest -m integration -s "$test_file::TestStockLlamaCpp::test_prompt_reuse_on_one_slot"
done
python3 -m pytest -m integration -rA "$test_file"

docker exec "$container" cat /sys/fs/cgroup/memory.peak
docker logs "$container" > engine.log 2>&1
docker rm -f "$container"
```

## Move to v1.1.1, 2026-12-06

Board item GF-608 changed the pin in the three Dockerfiles to v1.1.1 (`1579b02545274244eb159d204218d8dfab37baf0`). It built the default CUDA image and the research image from the changed `Dockerfile.v31` and tested those two images. The engine reports the build `b1-1579b02`.

### Decision

- **Version.** The images build llama.cpp v1.1.1. The checkpoint count stays 8.
- **Start flag.** v1.1.1 removed `--mlock`. The start script gives `--load-mode mmap+mlock`. The old `--mlock` locked a mapped model file, and `mmap+mlock` does the same. `--load-mode mlock` alone also stops the mapping of the file.
- **Research build.** `expose-hidden-states.patch` is ported to v1.1.1. The port is more than a context refresh: 6 of 13 hunks did not apply, because upstream renamed the decode call, the batch type and the model field. The patch adds the same data to `/embedding` as before.
- **No new 200-request replay.** E-1 measured results 1 and 2 of the [decision rule](#decision-rule) on v1.1.1 with `--ctx-checkpoints 0`. This item did not repeat that replay with eight checkpoints. The ten-session replay below measures prompt reuse and memory with eight checkpoints.

### Results

| Check | Result |
|---|---|
| Model tests on the default CUDA image (`pytest -m integration`, 36 tests, 6 of them the conformance tests) | 36 passed, 0 skipped. `scripts/tests_counted.py model` accepted the junit file |
| `/props` | 2 slots of 32,768 tokens |
| Shared-prefix test | The second request processed 5 of 676 prompt tokens |
| Hidden-state request on the research image (`/embedding` with `layers` 0 and 24) | HTTP 200; 15 tokens of 3,840 values for each layer, all finite |
| Default image on CPU (`--device none -ngl 0`) | `/health` and one chat request returned HTTP 200 |

One test changed. v1.1.1 answers a request body that is not valid JSON with HTTP 400; the earlier pin answered 500. The cause is in the source: the request wrapper of the v1.1.1 server has a new branch that reports a JSON error as an invalid request. `test_invalid_json_rejected` now expects 400.

### Ten-session replay with eight checkpoints

The replay used the ten recorded sessions and the driver of the [prompt cache replay report](prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget), with the same engine flags: two slots, `-c 65536`, `--ctx-checkpoints 8`, `--cache-ram 0`, a container limit of 10 GiB and no swap. It ran the recorded transcript form (form A) only. The baseline run also ran two prototype prompt forms, which this item does not need.

All ten sessions completed. All 146 requests returned HTTP 200 with a valid reply. The kernel killed no process (`oom_kill 0`).

| Reading | Baseline `2e97c5f9` (prompt cache replay report) | v1.1.1 |
|---|---:|---:|
| Engine peak resident host memory | 7,203 MiB (7,375,196 kB) | 7,204 MiB (7,377,120 kB = 7,554,170,880 bytes) |
| Engine resident host memory after the model load | 1,296 MiB | 1,277 MiB (1,307,588 kB) |
| Engine resident host memory at the end of a run | 2,625 to 3,917 MiB | 3,888 MiB (3,981,124 kB) |

- The peak is the same as the baseline within 2 MiB. The model load causes it, as in the baseline: the peak had its final value directly after the load.
- The engine reused 1,021,387 of 1,249,377 prompt tokens (81.8%).
- The engine made 282 checkpoints. The largest was 320 MiB. No slot held more than seven at one time.
- The memory counter of the container had a peak of 3,358,924,800 bytes.

**Limits.** One model, one card, one run. The replay container does not lock the model in memory, as in the baseline run; memory with `--load-mode mmap+mlock` in long sessions is not measured. No AMD card ran the ROCm image, and no machine ran the Vulkan image: for those two, only the build checks of the pull request apply. No Mac built or ran v1.1.1.

### Card time

Times use UTC on December 6, 2026. Each time covers the booked command.

| Booking | Use | Start | End | Seconds |
|---|---|---|---|---:|
| `gpu-9B28QP` | Model tests, started before the model load ended: all failed, not a result | 16:56:55 | 16:57:00 | 5 |
| `gpu-S27A8H` | Model tests: 35 passed, the JSON test expected 500 | 17:01:28 | 17:02:08 | 40 |
| `gpu-HTEXCJ` | Model tests: 36 passed | 17:06:09 | 17:06:29 | 20 |
| `gpu-DA69YC` | Hidden-state request | 17:10:54 | 17:11:00 | 6 |
| `gpu-TNN37C` | Ten-session replay | 17:15:45 | 17:55:26 | 2,381 |

The five bookings used 2,452 seconds (0.68 card hours). The two images were built without the card and were removed after the runs.

## Versions and input

Each run used one GeForce RTX 5060 Ti and `gemma-4-12b-it-Q4_K_M.gguf`. The model's SHA-256 digest was `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`. The calibration manifest's SHA-256 digest was `e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178`.

The engine used 65,536 context tokens across two slots and 16-bit floating-point keys and values. Batch and microbatch sizes were both 1,024.

- **Baseline.** Commit `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1`. Stock image `ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`.
- **v1.1.1.** Commit `1579b02545274244eb159d204218d8dfab37baf0`. Linux AMD64 image `ghcr.io/ggml-org/llama.cpp@sha256:ff3ec44c3a57184d30690f6873b7f420261c856b52b27bb1ab9e13a7f443c7d7`.
- **v1.1.0.** Commit `171527522610996f5f0acf12334e185156ca8f44`. Linux AMD64 image `ghcr.io/ggml-org/llama.cpp@sha256:3d2ef403d7ce545ea95f1f37c13231afe8b7f78e609f1c7a5dc098d21bc54d81`.

## Card time

Times below use UTC in December 2026. We counted the elapsed time of each booked command, including startup and teardown. Queue time consumed no card time.

- `gpu-7RVPKH`, December 4, 20:33:52 to 20:33:53. The first baseline startup attempt used 1 second.
- `gpu-27TAQV`, December 5, 00:50:09 to 00:51:42. The second baseline startup attempt used 93 seconds.
- `gpu-A8H56X`, December 5, 21:23:06 to 22:30:53. The complete baseline run used 4,067 seconds.
- `gpu-S45SRA`, December 5, 22:36:24 to 23:41:30. The v1.1.1 run used 3,906 seconds.
- `gpu-QBUVG6`, December 6, 01:59:53 to 02:44:44. The v1.1.0 run used 2,691 seconds.

The runs used **10,758 seconds (2.9883 hours)** of the three graphics card hours available. The remaining 42 seconds were less than the minimum one-minute booking.

## Reproduce the results

Use the matching image, model, and settings listed above. Set `CALIBRATION` to the private folder containing `runs.jsonl` and `requests/`. Set `LLAMA_URL` to the engine address. Use a new output file for each run.

```sh
python3 scripts/eval/experiment_e1.py --calibration "$CALIBRATION" --url "$LLAMA_URL" --output baseline.jsonl
```

For v1.1.0, run the cache step first. Then run the parse step with two workers.

```sh
python3 scripts/eval/experiment_e1.py --calibration "$CALIBRATION" --url "$LLAMA_URL" --step 2 --output cache.jsonl
python3 scripts/eval/experiment_e1.py --calibration "$CALIBRATION" --url "$LLAMA_URL" --step 1 --workers 2 --output parse.jsonl
cat parse.jsonl cache.jsonl > fallback.jsonl
```

The public files contain numeric measurements and sample positions. Step 1 uses code 1 for valid, 2 for malformed, and 3 for text only. Step 2 includes the first turn of every session. The fallback file ends with a numeric `unmeasured` count of 25 for the requests without a recorded reply. [Numeric records](data/experiment-e1/)

Run this command from the repository root to regenerate both result tables.

```sh
python3 scripts/eval/experiment_e1.py --render
```
