# E-1 engine version decision

**Keep llama.cpp at `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1`.** Both v1.1.1 and v1.1.0 processed the entire prompt again in the required shared-prefix test. Each candidate passed the other five conformance tests. The stock-engine condition for Gate G1 remains open. [Issue #1099](https://github.com/inferstep/ATLAS/issues/1099)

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

E-1 held the Gemma 4 sliding-window attention setting and `--ctx-checkpoints 0` fixed across all three versions. The baseline log reported missing cache data and a sliding-window size of 1,024. In GF-534, enabling the full sliding-window cache or restoring 32 checkpoints repaired the baseline test at 8,192 tokens per slot. E-1 did not vary these settings on either candidate, so their individual effects on the candidate failures remain unmeasured. [GF-534 cache comparison](engine-conformance.md#cache-setting-comparison-2026-12-04)

P0-6 found that full sliding-window caches exceeded card memory at 32,768 tokens per slot. Its later 32-checkpoint run reached the container's host memory limit in the sixth session with a batch size of 2,048. The release cache setting remains open. [P0-6 measurements](prompt-cache-replay.md#context-checkpoints-on)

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
