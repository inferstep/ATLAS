# Phase 0 prompt cache replay (P0-6)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

All runs of the original replay used a GeForce RTX 5060 Ti with context checkpoints off (`--ctx-checkpoints 0`).
The [engine conformance report](engine-conformance.md) records an open Gate G1 defect with this setting. Stock attention can discard a shared prompt start.
The title request displaced the work prompt with one slot. With two stock slots, a separate title slot preserved all 5,094 reusable work tokens.
Both small models fit beside the main model.
All six packet layouts passed the timing rule on the fixed session. The rebuilt packet had the highest prior recall.
With stock attention, masking added 1.556 seconds per work turn at the median with two slots and 1.547 seconds with one.
At the 16,384-token threshold, the repaired mask saved 0.662 seconds with one slot and 0.746 seconds with two at the median.
Both results cover the same four work turns from two sessions.
Four requests exceeded the compiler's prompt cap in each stock setting, leaving its comparisons unresolved.
Full attention exceeded the card's memory with one slot and with two at 32,768 tokens per slot.
The masking, compiled prompt and attention results apply only with checkpoints off.
A later run tested the other candidate, `--ctx-checkpoints 32`. See [Context checkpoints on](#context-checkpoints-on).
It ran out of host memory at a 10 GiB limit. A third run with `--ctx-checkpoints 8` completed all ten sessions inside that limit.
With 8 checkpoints the masked form was 0.620 seconds slower at the median. The compiled form was 3.233 seconds slower on nine sessions.
The engine made no forced full evaluation. See [Eight checkpoints in a host memory budget](#eight-checkpoints-in-a-host-memory-budget).
The release setting decision stays open.

This experiment supports [issue #1093](https://github.com/inferstep/ATLAS/issues/1093).
It uses the [calibration recordings](https://github.com/inferstep/ATLAS/pull/1264)
and the [accepted prototype](https://github.com/inferstep/ATLAS/pull/1265).
The design references are Part 5, sections 5.4 and 5.5, Part 3, section 3.8,
Part 3b, section 3b.7, and Part 3c, section 3c.8.

## Stock attention controls

Each probe used the same recorded work prompt, with 5,094 tokens. Each probe generated one token.
The warm variant changed the end of the last user message. It had 5,096 tokens.
Time to first token starts when the driver sends the prepared prompt to the engine.
The rate comes from the engine's prompt evaluation counter. Each cell has one observation.

| Slots | Cold first token (s) | Cold tokens/s | Warm first token (s) | Warm tokens/s | Warm reused tokens | Fresh evaluation of changed prompt (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2.970 | 1,717 | 0.042 | 181 | 5,089 | 2,944.891 |
| 2 | 3.043 | 1,684 | 0.067 | 111 | 5,089 | 2,944.316 |

The warm rate covers the seven tokens the engine evaluated. The cold rate covers all 5,094 prompt tokens.

Both save operations wrote 5,094 tokens. After each save, the driver erased the slot and restored the file.
Both restore operations read all 5,094 tokens. The next prompt had a changed end and shared the first 5,089 tokens with the saved prompt.
The engine needed to go back five tokens. It evaluated all 5,096 tokens at both slot counts.
The two-slot engine log reported missing cache data. These runs show no time saving from the saved prefix for a changed end.
Neither run tested a request that only added tokens after the saved 5,094 tokens.

| Slots | File (bytes) | Restore wall time (ms) | Next evaluation (ms) | Next reused tokens |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 419,099,436 | 190.896 | 2,963.435 | 0 |
| 2 | 419,099,444 | 115.694 | 2,941.980 | 0 |

The following table gives the engine's evaluation time for the same next work request. It had 5,360 tokens.
Each sequence started with an empty cache and the same first work request.
The title and self-check probes each generated one token. The self-check included the first work prompt as its prefix.

| Slots | Inserted request | Actual inserted slot | Next reused tokens | Next evaluation (ms) |
| ---: | --- | ---: | ---: | ---: |
| 1 | None | — | 5,094 | 185.736 |
| 1 | Title | 0 | 0 | 3,095.675 |
| 1 | Self-check | 0 | 5,094 | 187.120 |
| 2 | None | — | 5,094 | 186.384 |
| 2 | Title | 1 | 5,094 | 186.446 |
| 2 | Self-check | 1 | 5,094 | 187.016 |

The self-check returned one token and its log-probability in each run.
The values were −0.0000119210 with one slot and −0.0000116826 with two.
The next request retained the same prefix as the control in both runs.
The self-check itself took 0.074 seconds on the shared slot, where it reused 5,094 tokens.
On the separate slot it took 3.052 seconds and reused zero tokens. These totals include prompt preparation.
This measures cache reuse for the chosen self-check. It does not measure the correctness of a self-check answer.

## Small-model memory

The main model had two slots with 32,768 tokens each and used stock attention.
Each small model had one 4,096-token slot. The driver loaded one small model at a time.
The engine placed all 49 main-model layers and all 25 small-model layers on the card.
The process records tie each engine process to the same card.
Both engines generated a token on slot 0 while resident together.

| Resident models | Free memory (MiB) | Change from main alone (MiB) |
| --- | ---: | ---: |
| Gemma 4 12B | 5,341 | 0 |
| Gemma and Qwen3.5-0.8B | 4,444 | −897 |
| Gemma and Qwen3.5-2B | 3,650 | −1,691 |

A mebibyte (MiB) is 1,048,576 bytes. The two smaller Q4_K_M files matched their publisher fingerprints.

| Model | SHA-256 |
| --- | --- |
| Gemma 4 12B IT Q4_K_M | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Qwen3.5-0.8B Q4_K_M | `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517` |
| Qwen3.5-2B Q4_K_M | `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` |

## Sample and timing method

The driver ranked all 60 original recordings by their largest recorded work prompt. The file's SHA-256 breaks ties.
It selected ranks `round(i × 59 / 9)` for integers zero through nine, counting ranks from zero.
The ten recordings contain 136 work requests, ten side calls and 96,572 recorded output tokens.
Four additional requests stopped before an engine call. The selected session peaks range from 5,187 to 30,800 tokens.

The driver registered the method at 20:30:24 UTC on December 4, 2026. The first booking began at 20:37:29 UTC.
The driver keeps each recording in order.
Each input uses the recorded history. Generated text stays inside the replay driver.
The original transcript is A. Form B uses the accepted old-result mask. Form C uses the accepted history and prompt compiler.
The separate layout experiment uses one fixed recording and begins with the 2,000-token mixed layout.

For a measured turn, the clock starts before form preparation. It stops after the driver reads and decodes the final engine reply.
This includes compilation, application of the chat template, tokenization and generation. Engine evaluation and generation times come from separate counters.
The driver forces the original output count for the layout and main replays. It uses greedy sampling, seed 42 and no stop string.
It disables the end-of-sequence stop. It checks the actual slot, prompt counts and output count.

The driver erases every slot before each session and form. It retains the slot contents between the requests of a session.
Every work request uses slot 0. Side calls use slot 1 when available. A single-slot replay routes them to slot 0.
The driver rotates the three forms by session and setting. It compares matched work requests within each setting.
A missing counter, wrong slot, rejected request or incomplete session leaves the comparison unresolved.

## Main replay

All runs used `--ctx-checkpoints 0`. With stock attention, the engine can evaluate a shared prompt start again when the end changes.
The [engine conformance report](engine-conformance.md) records this open Gate G1 defect and qualifies full attention and 32 context checkpoints for wider testing.
This replay did not test `--ctx-checkpoints 32`. The masking, compiled prompt and attention comparisons apply only with checkpoints off.
The release setting decision stays open.

The table counts work turns where the engine reported zero reused tokens. Each denominator counts work requests that reached the engine for that form.

| Prompt form | One stock slot | Two stock slots |
| --- | ---: | ---: |
| Original transcript | 29/136 | 29/136 |
| Masked transcript | 50/136 | 50/136 |
| Fresh transcript for repair | 29/136 | 29/136 |
| Repaired mask | 50/136 | 50/136 |
| Compiled prompt | 100/132 | 100/132 |

In the first two-slot main replay log, the engine reported `forcing full prompt re-processing due to lack of cache data` for 68 of 225 requests.
That log count includes work and side requests. The work-turn counts above cover all ten sessions.

Each transcript median uses the same work turns as the form beside it, under the same server settings.
A positive difference means that the form took longer.

| Slots | Attention | Form, first replay | Matched work turns | Transcript median (s) | Form median (s) | Difference (s) | Decision |
| ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| 2 | Stock | Masked transcript | 136/136 | 5.696 | 7.252 | +1.556 | Run one repair |
| 2 | Stock | Compiled prompt | 107/136 | 5.173 | 9.410 | +4.238 | Unresolved |
| 1 | Stock | Masked transcript | 136/136 | 5.710 | 7.257 | +1.547 | Run one repair |
| 1 | Stock | Compiled prompt | 107/136 | 5.169 | 9.384 | +4.215 | Unresolved |
| 2 | Full | Masked transcript | 0/136 | — | — | — | Insufficient card memory |
| 2 | Full | Compiled prompt | 0/136 | — | — | — | Insufficient card memory |
| 1 | Full | Masked transcript | 0/136 | — | — | — | Insufficient card memory |
| 1 | Full | Compiled prompt | 0/136 | — | — | — | Insufficient card memory |

At each stock setting, the compiler refused four work requests in one session before generation. That session had 25 other work requests with valid timings.
The registered completeness rule excludes all 29 from the matched medians. The other nine sessions contribute 107 pairs.
The four refusals here are separate from the four requests the original calibration harness stopped.
The analysis counts excluded pairs by reason. It counts a verified pair from an incomplete session separately from the request that failed.

| Stock slots | Matched turns | Prompt form | Preparation (s) | Engine wall time (s) | Prompt evaluation (ms) | Generation (ms) | Prompt tokens | Reused tokens | Generated tokens |
| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 136 | Transcript | 0.032 | 5.667 | 344.9 | 4,296.0 | 8,198 | 6,745 | 178.5 |
| 2 | 136 | Masked | 0.032 | 7.221 | 1,009.6 | 4,277.0 | 7,660 | 5,546.5 | 178.5 |
| 2 | 107 | Transcript | 0.033 | 5.133 | 313.0 | 4,264.7 | 8,328 | 6,655 | 178 |
| 2 | 107 | Compiled | 0.063 | 9.332 | 5,487.6 | 4,260.6 | 9,418 | 0 | 178 |
| 1 | 136 | Transcript | 0.032 | 5.684 | 341.0 | 4,308.1 | 8,198 | 6,745 | 178.5 |
| 1 | 136 | Masked | 0.031 | 7.226 | 1,006.3 | 4,279.7 | 7,660 | 5,546.5 | 178.5 |
| 1 | 107 | Transcript | 0.033 | 5.125 | 313.5 | 4,279.3 | 8,328 | 6,655 | 178 |
| 1 | 107 | Compiled | 0.061 | 9.323 | 5,485.0 | 4,276.2 | 9,418 | 0 | 178 |
| 2 | 136 | Fresh transcript for repair | 0.030 | 5.646 | 341.5 | 4,297.6 | 8,198 | 6,745 | 178.5 |
| 2 | 136 | Repaired mask | 0.029 | 5.924 | 793.5 | 4,269.1 | 6,368 | 5,307.5 | 178.5 |
| 1 | 136 | Fresh transcript for repair | 0.030 | 5.661 | 343.2 | 4,310.7 | 8,198 | 6,745 | 178.5 |
| 1 | 136 | Repaired mask | 0.028 | 5.938 | 795.4 | 4,248.8 | 6,368 | 5,307.5 | 178.5 |

Each column gives its own median over the matched work turns.

Both full-attention launches requested 32,768 context tokens per slot. The card had 15,841 MiB free before each launch.
The engine loaded all 49 layers into a 6,776.91 MiB model buffer. It then requested the full sliding-window attention cache.
That allocation required 10,240 MiB with one slot and 20,480 MiB with two. The card rejected both requests.
Each engine exited with code 1 before serving any of the three prompt forms.

### Mask repair with stock attention

The repair leaves numbered references at the original tool-result positions and moves their bodies to the end of the prompt.
Each repair ran once on all ten sessions with a fresh transcript baseline. Both repairs were slower across the full sample.
The threshold rows use the token count of the original transcript. All differences use the unrounded medians.

| Stock slots | Original prompt size | Work pairs | Sessions | Transcript median (s) | Repaired median (s) | Difference (s) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 2 | All measured sizes | 136 | 10 | 5.671 | 5.957 | +0.285 |
| 2 | At least 8,192 tokens | 68 | 8 | 6.882 | 6.931 | +0.049 |
| 2 | At least 16,384 tokens | 4 | 2 | 29.527 | 28.782 | −0.746 |
| 2 | At least 24,576 tokens | 1 | 1 | 33.077 | 32.483 | −0.594 |
| 1 | All measured sizes | 136 | 10 | 5.690 | 5.967 | +0.277 |
| 1 | At least 8,192 tokens | 68 | 8 | 6.889 | 6.890 | +0.001 |
| 1 | At least 16,384 tokens | 4 | 2 | 29.453 | 28.792 | −0.662 |
| 1 | At least 24,576 tokens | 1 | 1 | 33.031 | 32.546 | −0.484 |

With checkpoints off, use the original transcript below 16,384 tokens and the repaired mask from that threshold through 30,800 tokens.
The smallest measured prompt had 5,065 tokens.
This was the lowest registered threshold that passed for either slot count. The four qualifying turns ranged from 16,421 to 30,800 tokens.
Only one turn reached 24,576 tokens, below the minimum for a separate conclusion.

## Context checkpoints on

This section tests one hypothesis from the main replay. It is Part 5, experiment P0-6, and it supports [issue #1093](https://github.com/inferstep/ATLAS/issues/1093).
The hypothesis: the extra time of the masked form and of the compiled form comes from `--ctx-checkpoints 0`, not from the forms.
The [engine conformance report](engine-conformance.md) measured `--ctx-checkpoints 32` on a small case. That run used batch sizes of 1,024. This run used 2,048.

**Result: under the tested 10 GiB host memory limit, the setting did not complete the replay. The hypothesis is not decided for the two forms.**
The engine with `--ctx-checkpoints 32` reached the memory limit of its container in the sixth of ten sessions. The kernel then killed it.
The registered stop rule ended the experiment. This run set the limit. The original replay had no such limit.
How far this replay goes without the limit is not known.
The engine keeps each checkpoint in host memory. One checkpoint used 320.013 MiB, and one slot held 28 checkpoints when the engine stopped.

### One changed flag

The run used the image, engine build, model file, ten sessions, sampling and private replay driver of the main replay.
The replay driver fingerprint is the same: `bbd5cdbe22d51cb61943257b9679eefab7369f14b703a78cb05b41ffa37f330b`.
The engine recorded these launch flags:

```text
-m /model.gguf --alias default --host 127.0.0.1 --port 18553 --api-key-file /key --parallel 2 -c 65536
--no-kv-unified --device CUDA0 -ngl 99 --verbosity 4 --fit off --flash-attn on -ctk f16 -ctv f16
-b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 32 --cache-ram 0 --slot-save-path /slots
```

These are the two-slot stock flags of the main replay with `--ctx-checkpoints 32` in place of `--ctx-checkpoints 0`.
The launcher also gave the engine container a host memory limit of 10 GiB with no swap. This limit is not an engine flag.
It protects the shared development server, and the registration names it. The launcher of the original replay had no such limit.
Thus this run differs from the original replay in one engine flag and in this limit. The rotation of the three forms is that of the two-slot stock run.

The registration was saved on December 5, 2026 at 19:14:53 UTC. The booking started at 19:44:05 UTC.
The registration names the changed flag, the two probes, the shared-prefix measure, the primary rule, the nine-session comparison,
the memory readings and the stop rule. The primary rule is the rule of the main replay, unchanged.

### Probes

Both probes used two slots, the fixed probe session and one generated token. Each probe ran with checkpoints off and on.
The warm request changes only the end of the last message. The extend request adds two messages after the saved tokens.

| Probe request | Checkpoints | Prompt tokens | Reused | Evaluated | Prompt evaluation (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| Warm changed end | off | 5,096 | 5,089 | 7 | 51.7 |
| Same request, fresh cache | off | 5,096 | 0 | 5,096 | 2,942.2 |
| Warm changed end | on | 5,096 | 5,089 | 7 | 285.8 |
| Same request, fresh cache | on | 5,096 | 0 | 5,096 | 3,225.3 |
| Extend after save, erase and restore | off | 5,122 | 5,094 | 28 | 47.1 |
| Same request, fresh cache | off | 5,122 | 0 | 5,122 | 3,009.0 |
| Extend after save, erase and restore | on | 5,122 | 5,094 | 28 | 293.7 |
| Same request, fresh cache | on | 5,122 | 0 | 5,122 | 3,356.6 |

The restore took 0.107 seconds with checkpoints off and 0.320 seconds with checkpoints on.
The saved slot file was 419,099,444 bytes with checkpoints off and 1,090,214,744 bytes with checkpoints on. It then holds two checkpoints.
Both settings reused the same tokens in both probes.
With checkpoints on, the warm requests had about 0.24 seconds more prompt evaluation time: 285.8 and 293.7 ms beside 51.7 and 47.1 ms.
The engine log shows two checkpoint creations in each of these two warm requests.
The probes did not isolate the time of checkpoint creation, so they do not show the cause of the added time.
These probes do not show an advantage of the setting.

### Main replay

The main replay stopped in session index 5. Sessions 0 to 4 are complete for the three forms. They hold 24 of the 136 work turns.
The registered rule needs all 136 pairs. Both comparisons are unresolved, and no repair ran.

| Form | Matched work turns | Transcript median (s) | Form median (s) | Difference (s) | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Masked | 24 of 136 | 8.433 | 8.344 | -0.089 | Unresolved |
| Compiled | 24 of 136 | 8.433 | 8.480 | +0.047 | Unresolved |

Excluded pairs, as totals across the sample: for the masked form, 112 pairs have no completed record.
For the compiled form, 83 pairs have no completed record, 15 pairs have a failed transcript request and 14 pairs are in an incomplete session.
The prototype refused no request in this run. The four refusals of the original replay are in a session that this run did not reach.
The registered nine-session comparison for the compiled form does not exist, because only five sessions are complete.

| Median on the 24 matched turns | Transcript | Masked | Compiled |
| --- | ---: | ---: | ---: |
| Preparation (s) | 0.028 | 0.029 | 0.062 |
| Engine wall (s) | 8.408 | 8.318 | 8.426 |
| Prompt evaluation (ms) | 932.8 | 1,778.0 | 2,972.6 |
| Generation (ms) | 5,082.4 | 5,059.5 | 5,063.6 |
| Prompt tokens | 6,834.5 | 6,563.5 | 7,044.5 |
| Reused tokens | 5,376.0 | 5,098.5 | 4,635.0 |

These 24 turns are the five shortest sessions. They do not represent the sample.
With checkpoints off, the same 24 pairs give -0.061 seconds for the masked form and +1.005 seconds for the compiled form.
The analysis script prints these two values from the evidence of the original replay. It gives no decision for a part of the sample.
Thus the 24 turns cannot show the 1.556-second cost of the masked form with either setting.

### Lost reuse

The shared prefix is the count of leading tokens that a work request has in common with the work request before it on the slot.
A CPU run rendered each request with the same template, tokenizer and form code. Each rendered length equals the prompt count of its timed row.
"Below shared" counts turns where the engine reused fewer tokens than the shared prefix minus the registered tolerance of 16 tokens.
"Engine loss" is the sum of shared tokens that the engine evaluated again. "Form loss" is the sum of earlier tokens that the form itself changed.
The first turn of each session has no shared prefix. Sessions 0 to 4 have five such turns for each form.

| Form | Checkpoints | Sessions | Turns reached | Zero reuse | Below shared | Engine loss (tokens) | Form loss (tokens) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Transcript | off | all | 136 | 29 | 19 | 110,250 | 114,375 |
| Masked | off | all | 136 | 50 | 40 | 244,300 | 197,516 |
| Compiled | off | all | 132 | 100 | 90 | 532,211 | 473,974 |
| Transcript | off | 0 to 4 | 24 | 10 | 5 | 28,931 | 0 |
| Masked | off | 0 to 4 | 24 | 14 | 9 | 50,344 | 19,158 |
| Compiled | off | 0 to 4 | 24 | 17 | 12 | 61,223 | 37,516 |
| Transcript | on | all measured | 38 | 6 | 0 | 25 | 0 |
| Masked | on | all measured | 24 | 5 | 5 | 1,865 | 19,158 |
| Compiled | on | all measured | 53 | 6 | 30 | 38,069 | 124,176 |
| Transcript | on | 0 to 4 | 24 | 5 | 0 | 25 | 0 |
| Masked | on | 0 to 4 | 24 | 5 | 5 | 1,865 | 19,158 |
| Compiled | on | 0 to 4 | 24 | 5 | 11 | 12,318 | 37,516 |

The rows "all measured" are the registered totals: each work request with a valid measurement on slot 0.
With checkpoints on, they cover a different count of turns for each form, because the run stopped.
Not measured there: 83 transcript turns without a record and 15 with a failed request, 112 masked turns and 83 compiled turns.
The rows for sessions 0 to 4 compare the two settings on the same turns.
The shared start of a turn is known only when the work request before it is verified on slot 0.
Each side request between the two must also be verified on slot 1.
The script counts a measured turn without such a request as `unverified_predecessor`. That count is zero in each row.

Observations on sessions 0 to 4:

- With checkpoints off, the engine evaluated shared tokens again for each form, also for the transcript. The form loss of the transcript is zero there.
- With checkpoints on, the engine loss fell by 99.9% for the transcript, 96% for the masked form and 80% for the compiled form.
- With checkpoints on, zero reuse occurred only on the five first turns of each form.
- The form loss does not depend on the setting. It stays 19,158 tokens for the masked form and 37,516 tokens for the compiled form.
- The compiled form stayed below its shared prefix on 11 of 24 turns with checkpoints on. This run does not show the cause.

The whole engine log of the main run with checkpoints on has 247 checkpoint creations, 46 restorations and no forced full evaluation.
It erased 105 checkpoints that a changed prompt made invalid. The two-slot stock logs of the main replay have 149 forced full evaluations.

### Memory

| Reading | Before launch | Main model loaded | End of main replay |
| --- | ---: | ---: | --- |
| Free card memory (MiB) | 15,841 | 5,341 | Not read: the engine was killed |
| Available host memory (MiB) | 13,550 | 13,022 | Not read: the engine was killed |
| Engine resident host memory (MiB) | - | 1,295 | At the kill, from the kernel log: 10,844 total resident, of which 9,942 anonymous |
| Engine peak resident host memory (MiB) | - | 7,203 | Not read: the engine was killed |

The peak with the model loaded is from the model load. The engine logged checkpoint sizes from 162.507 to 320.013 MiB. The median is 320.013 MiB.

Failure class: host memory. The container state shows an out-of-memory kill and exit code 137 after 52 minutes.
The kernel log names the memory limit of the container as the cause. Slot 0 then held 28 checkpoints: 8,960 MiB. Slot 1 held one of 207.509 MiB.
The card did not run out of memory. The 15 transcript requests after the kill are recorded as failed, not as zero.

The 10 GiB limit is a decision of this experiment, not a property of the host. The kernel names this limit as the cause of the kill.
How far this replay goes without the limit is not known. The following figures are estimates from the checkpoint size, not measurements.
A full slot of 32 checkpoints of 320.013 MiB is 10,240 MiB. With the engine's 1,295 MiB, that is 11,535 MiB.
The host had 13,022 MiB available. Two full slots are 20,480 MiB. The development server has 15,731 MiB of host memory.

### Conclusion and limits

Observed: with checkpoints on, the engine kept almost all shared tokens for the transcript and the masked form on 24 turns.
It made no forced full evaluation. The warm probe requests took about 0.24 seconds longer with checkpoints on.
The engine reached the 10 GiB memory limit of its container with 28 checkpoints on one slot.

Hypothesis, by the registered reading:

- Masked form: not decided. The engine loss fell, but the primary rule has 24 of 136 pairs. Those pairs show no cost with either setting.
- Compiled form: not decided. The engine loss fell and the difference on 24 pairs fell from +1.005 to +0.047 seconds.
  The primary rule is unresolved. An engine loss of 12,318 tokens and the form loss stayed.

No conclusion of the main replay changes. Its masking, compiled prompt and attention results still apply only with checkpoints off.
One statement gets more evidence: with checkpoints off, stock attention discards shared tokens also for the transcript.

For the 4.0 release decision, these measurements support one limited statement.
With two slots of 32,768 tokens, `--ctx-checkpoints 32` does not complete this replay in 10 GiB of host memory.
They do not show whether the setting completes the replay with more host memory. By estimate, one full slot needs about 10 GiB for checkpoints.
The measurements also do not reject a smaller checkpoint count.
This experiment did not test one, because the registered stop rule permits no other value. The release setting decision stays open.

Limits: one card, one host, one model, two slots, one run. The results are timing and memory only. They say nothing about answer quality.
The run changes no shipped entrypoint and no product code.

### Evidence

The private evidence directory is `phase0-gf566` in the experiment account on the development server. It is separate from that of the main replay.
All 445 fingerprints of the main replay evidence still pass.

| Artifact | SHA-256 |
| --- | --- |
| Registration text (`driver/method-gf566.txt`) | `f306c1c3c7c00ad18677547bc948b2f8b0561f116f1efbe81bc8f2ff49479253` |
| Registration list (`registration.sha256`) | `17d252d594266a028b60e10a46c81f5e47bfe2c4939370135b3a9b9534192e4b` |
| Launcher (`driver/run.sh`), changed from the main replay | `17ceab28ccdd4a9c5f11e51b736a3125eb108924c6f905d484b461420b3d4de1` |
| Extend probe (`driver/extend.py`), new | `8f2e4c092d9fd0e549439710a6bb18a0774d6748f5daf8b448d6a8533a1845e9` |
| Shared-prefix render (`driver/prefix.py`), new | `9533b2436066bb0bff102e48c52dbfbf593c3b4e356f11c0dd6e62c9176ab9b3` |
| CPU engine for the render (`driver/prefix.sh`), new | `ea91b3d0d580e5752db2cfb952a135e3889d428668bc935cfa1937d324ef3ebe` |
| Booking block (`driver/window.sh`), new | `b3269e0f9a98a04b7e30ca54d5e2cc2fab3a5e3362592ee48ac05fb4cd231257` |
| Rendered shared prefixes (`prefix/shared.jsonl`) | `df51cf20b437131fa0c48e81ab3edc9634bb9f26580bd52f67d943379d35de81` |
| Final evidence list (`final-evidence.sha256`), 130 files | `84b396f2fbdc92f03a7c703c952ada366039f51805decf46c857e14114fb334a` |
| Private analysis script, registered before the timings (`prompt_cache.py`) | `14206db384f9936fea11e97127dbd90856481be1b33dff72fdbbb2ed55702ca6` |
| Final analysis script, `scripts/research/prompt_cache.py` at commit `f231a84e` of this repository | `138e4eaa8bf3d5d6baac561935312b6c0543e710d1882299ea39c3828ead35c9` |

The registered analysis script only had the check of the checkpoint flag. It served during the booking.
The final analysis script made all values of this section. It adds the lost-reuse counts and applies the flag check to each output.
A later change gave names to five file names in the script. The changed script prints the same bytes for each command below.

Run these two checks inside the private evidence directory. They only read.

```sh
sha256sum --check --quiet final-evidence.sha256
python3 driver/audit_logs.py .
```

The audit matched all 144 timed requests to the engine logs: 132 of the main run and 6 of each probe run.

Do not run `driver/prefix.sh` again. It writes into the evidence directory. The table commands below use the verified prefix file.
Three later renders into new directories outside the evidence gave the same bytes as that file. The report gives no command for a new render.

Run the analysis from the repository. All commands only read. `EVIDENCE` is a private copy of this directory.
`MAIN` is a private copy of the evidence of the original replay.

```sh
SHARED="$EVIDENCE/prefix/shared.jsonl"
# The comparison table, the excluded pairs, the failure class and the booking.
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 32
# Lost reuse with checkpoints on: all measured turns, then sessions 0 to 4. Also the engine log totals and host memory.
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 32 --reuse "$SHARED"
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 32 --reuse "$SHARED" --sessions 0 1 2 3 4
# Lost reuse with checkpoints off: all turns, then sessions 0 to 4.
python3 scripts/research/prompt_cache.py "$MAIN" --reuse "$SHARED"
python3 scripts/research/prompt_cache.py "$MAIN" --reuse "$SHARED" --sessions 0 1 2 3 4
# The timing differences of the same 24 pairs with checkpoints off: -0.061 and +1.005 seconds.
python3 scripts/research/prompt_cache.py "$MAIN" --sessions 0 1 2 3 4
# The probe run with checkpoints off.
python3 scripts/research/prompt_cache.py "$EVIDENCE"
```

The script refuses each run whose recorded launch flags do not have the given checkpoint value.
A refused run stays in the list of attempts with its exit status and failure class, but without its measurements.
The first command also lists the settings that this run did not plan. They show zero matched turns.
The engine log totals always cover whole runs. A session filter does not limit them.

| Booking | Date (2026, UTC) | Start | End | Hours | Result |
| --- | --- | --- | --- | ---: | --- |
| `gpu-2EE7YV` | Dec 5 | 19:44:05 | 20:37:41 | 0.893 | Both probe runs. The main replay stopped in session 5 on host memory. |

### Eight checkpoints in a host memory budget

This run is the smallest next experiment after the run with 32 checkpoints. It is Part 5, experiment P0-6, and it supports [issue #1093](https://github.com/inferstep/ATLAS/issues/1093).
It tests the same hypothesis with one checkpoint count that fits a host memory budget.

**Result: with `--ctx-checkpoints 8` and two slots, the engine completed all ten sessions inside the 10 GiB limit.**
The engine made no forced full evaluation. The masked form was 0.620 seconds slower than the transcript at the median. With checkpoints off it was 1.556 seconds slower.
The compiled form is unresolved by the primary rule. On nine sessions it was 3.233 seconds slower. With checkpoints off it was 4.238 seconds slower.
The hypothesis is not decided for the two forms.

**Budget before the run.** The registration was saved on December 5, 2026 at 22:37:21 UTC. The first booking was requested at 22:37:35 UTC and started at 23:41:58 UTC.
The registration names these items:

- The host memory budget: a container limit of 10,240 MiB with no swap, as in the run with 32 checkpoints.
- The one checkpoint count: 8.
- The worst case: 2 slots x 8 checkpoints x 320.013 MiB + 1,295 MiB = 6,415 MiB.
- The primary rule of the main replay, unchanged.
- The nine-session comparison for the compiled form.
- The lost-reuse measure with its tolerance of 16 tokens.
- The memory readings.
- Three stop rules. The run does not start when available host memory is below 10,240 MiB.
  A failed start, a killed engine or a host or card memory failure ends the experiment with no other count and no other limit.
  Each booking starts at a boundary of the driver: no replay of one session in one form is cut.

No stop rule applied. Available host memory before the four launches was 14,321, 14,305, 14,302 and 14,308 MiB.

**One changed flag.** The image, engine build, model file, ten sessions, sampling, rotation of forms and replay driver are those of the run with 32 checkpoints.
The replay driver fingerprint is the same: `bbd5cdbe22d51cb61943257b9679eefab7369f14b703a78cb05b41ffa37f330b`.
The engine recorded these launch flags in each of the four runs:

```text
-m /model.gguf --alias default --host 127.0.0.1 --port 18553 --api-key-file /key --parallel 2 -c 65536
--no-kv-unified --device CUDA0 -ngl 99 --verbosity 4 --fit off --flash-attn on -ctk f16 -ctv f16
-b 2048 -ub 2048 --jinja --cont-batching --ctx-checkpoints 8 --cache-ram 0 --slot-save-path /slots
```

These are the flags of the run with 32 checkpoints with `--ctx-checkpoints 8` in place of `--ctx-checkpoints 32`.
The launcher differs from the earlier launcher in two lines: the evidence folder and the checkpoint count.
The booking block differs in four points: the evidence folder, no probe runs, the count 8 for the analysis and the host memory check before each launch.
This run has no probes. The earlier probes held two checkpoints, so a limit of 8 does not change them.

**Main replay.** A positive difference means that the form took longer.

| Form | Matched work turns | Transcript median (s) | Form median (s) | Difference (s) | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Masked | 136 of 136 | 5.335 | 5.955 | +0.620 | Run one repair |
| Compiled | 107 of 136 | 5.105 | 8.338 | +3.233 | Unresolved |

The masked form is complete and slower, so it got the one registered repair run.
The prototype refused four work requests of the compiled form in one session before generation, as in the original replay. They have no timing and are not scored as zero.
The registered completeness rule excludes these four pairs and the 25 other pairs of that session. No row is missing, failed or mismatched.
The compiled row is the registered nine-session comparison: 107 pairs. It is limited to those sessions and to prompts below the cap of the prototype.
It is not a pass or a failure of the primary rule.

| Median | Transcript, 136 turns | Masked, 136 turns | Transcript, 107 turns | Compiled, 107 turns |
| --- | ---: | ---: | ---: | ---: |
| Preparation (s) | 0.031 | 0.030 | 0.033 | 0.062 |
| Engine wall (s) | 5.299 | 5.920 | 5.073 | 8.268 |
| Prompt evaluation (ms) | 562.8 | 1,126.2 | 530.1 | 3,523.4 |
| Generation (ms) | 4,306.3 | 4,277.5 | 4,261.5 | 4,269.0 |
| Prompt tokens | 8,198 | 7,660 | 8,328 | 9,418 |
| Reused tokens | 6,898 | 5,817 | 6,932 | 3,370 |

The repair ran once on all ten sessions with a fresh transcript. It is the repair of the main replay.

| Original prompt size | Work pairs | Sessions | Transcript median (s) | Repaired median (s) | Difference (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| All measured sizes | 136 | 10 | 5.328 | 5.361 | +0.033 |
| At least 8,192 tokens | 68 | 8 | 5.919 | 6.400 | +0.481 |
| At least 16,384 tokens | 4 | 2 | 29.200 | 27.401 | -1.799 |
| At least 24,576 tokens | 1 | 1 | 31.872 | 29.750 | -2.122 |

Decision by the registered thresholds: use the repaired mask from 16,384 tokens. This is the threshold of the main replay.
Only one turn reached 24,576 tokens, below the minimum for a separate conclusion.
In the repair run, the median prompt evaluation was 552.5 ms for the fresh transcript and 860.0 ms for the repaired mask.

**Lost reuse.** The measure and the rendered shared prefixes are those of the run with 32 checkpoints. The rows for checkpoints off and for 32 checkpoints are copies of that table.

| Form | Checkpoints | Sessions | Turns reached | Zero reuse | Below shared | Engine loss (tokens) | Form loss (tokens) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Transcript | off | all | 136 | 29 | 19 | 110,250 | 114,375 |
| Masked | off | all | 136 | 50 | 40 | 244,300 | 197,516 |
| Compiled | off | all | 132 | 100 | 90 | 532,211 | 473,974 |
| Transcript | 32 | all measured | 38 | 6 | 0 | 25 | 0 |
| Masked | 32 | all measured | 24 | 5 | 5 | 1,865 | 19,158 |
| Compiled | 32 | all measured | 53 | 6 | 30 | 38,069 | 124,176 |
| Transcript | 8 | all | 136 | 10 | 11 | 22,302 | 114,375 |
| Masked | 8 | all | 136 | 10 | 34 | 41,827 | 197,516 |
| Compiled | 8 | all | 132 | 10 | 86 | 192,561 | 473,974 |
| Transcript | off | 0 to 4 | 24 | 10 | 5 | 28,931 | 0 |
| Masked | off | 0 to 4 | 24 | 14 | 9 | 50,344 | 19,158 |
| Compiled | off | 0 to 4 | 24 | 17 | 12 | 61,223 | 37,516 |
| Transcript | 32 | 0 to 4 | 24 | 5 | 0 | 25 | 0 |
| Masked | 32 | 0 to 4 | 24 | 5 | 5 | 1,865 | 19,158 |
| Compiled | 32 | 0 to 4 | 24 | 5 | 11 | 12,318 | 37,516 |
| Transcript | 8 | 0 to 4 | 24 | 5 | 0 | 25 | 0 |
| Masked | 8 | 0 to 4 | 24 | 5 | 5 | 1,865 | 19,158 |
| Compiled | 8 | 0 to 4 | 24 | 5 | 11 | 12,318 | 37,516 |

The count `unverified_predecessor` is zero in each row with 8 checkpoints. The four compiled turns not reached are the four refusals.

Observations:

- With 8 checkpoints, zero reuse occurred only on the ten first turns of each form.
- On sessions 0 to 4, each count with 8 checkpoints equals the count with 32 checkpoints.
- Across all sessions, the engine loss with 8 checkpoints was 80% lower than with checkpoints off for the transcript, 83% lower for the masked form and 64% lower for the compiled form.
- An engine loss stays: 22,302 tokens for the transcript, 41,827 for the masked form and 192,561 for the compiled form.
- The form loss does not depend on the setting.

The two engine logs of the main replay have 838 checkpoint creations, 152 restorations and no forced full evaluation.
The engine erased 445 checkpoints that a changed prompt made invalid.
It erased 215 more with the log text "erasing context checkpoint too close to an earlier one". The main replay log with 32 checkpoints has no such line.
Each of these lines comes before the creation of checkpoint 7 of 8. Thus the count 8 changed which checkpoints the engine kept.
The two logs of the repair run have 564 creations, 59 restorations, 205 erased invalid checkpoints, 219 erased close checkpoints and no forced full evaluation.

**Memory.** The main replay had two engine runs, one in each of the first two bookings. Each cell gives the first run, then the second run.

| Reading (MiB) | Before launch | Main model loaded | End of the run |
| --- | ---: | ---: | ---: |
| Free card memory | 15,841 / 15,841 | 5,341 / 5,341 | 5,305 / 5,307 |
| Available host memory | 14,315 / 14,301 | 13,575 / 13,656 | 12,304 / 12,345 |
| Engine resident host memory | - | 1,296 / 1,295 | 2,625 / 2,638 |
| Engine peak resident host memory | - | 7,202 / 7,203 | 7,202 / 7,203 |

The second run ended the main replay. The two runs of the repair ended with 3,912 and 3,917 MiB resident and a peak of 7,203 MiB.
Slot 0 held 7 checkpoints at most and slot 1 held one, in each run. The engine never logged checkpoint 8 of 8.
The logged checkpoint sizes range from 162.507 to 320.013 MiB. The median is 320.013 MiB.

Comparison with the registered worst case of 6,415 MiB: the measured peak is 7,203 MiB, which is 788 MiB above it.
The peak has the same value with the model loaded, before the first request. Thus it comes from the model load, not from checkpoints.
The registered worst case did not include the model load. This is an error of the estimate, not of the measurement.
The process peak cannot show the largest resident memory after the load. That value is 7,203 MiB or less.
By estimate, 7 checkpoints of 320.013 MiB, one of 209.696 MiB and the 1,295 MiB of the engine are 3,745 MiB.
The largest reading at the end of a run was 3,917 MiB. The peak is 3,037 MiB below the limit of 10,240 MiB.

**Conclusion and limits.** Observed: with 8 checkpoints and two slots, the engine completed the ten sessions and the repair in 10 GiB of host memory.
It made no forced full evaluation. The engine loss fell for each form but did not go to zero.
The transcript median fell from 5.696 to 5.335 seconds and the masked median from 7.252 to 5.955 seconds on the same 136 turns.

Hypothesis, by the registered reading:

- Masked form: not decided. The engine loss fell by 83%. The difference fell from +1.556 to +0.620 seconds. It did not pass and did not reach the tie, and it is not a similar amount.
  Thus the engine setting caused a part of the cost with checkpoints off, and a cost of the form stays with 8 checkpoints.
- Compiled form: not decided. The primary rule is unresolved. On the limited nine-session comparison, the engine loss fell and the difference fell from +4.238 to +3.233 seconds.
  The larger part of the cost stays. The form loss of 473,974 tokens is a property of the form and did not change.

The engine loss came back in sessions 5 to 9. The count 8 can be the cause: the engine erased 215 checkpoints by a rule that the log with 32 checkpoints does not show.
A larger count is not tested, and the run with 32 checkpoints did not complete those sessions. Thus this run cannot separate the count from the sessions.

Conclusions of the main replay that change with 8 checkpoints:

- The cost of the masked form is +0.620 seconds, not +1.556 seconds.
- The repaired mask is 0.033 seconds slower across all sizes, not 0.285 seconds.
- The repaired mask saves 1.799 seconds from 16,384 tokens, not 0.746 seconds. The threshold stays 16,384 tokens, on the same four turns from two sessions.
- The transcript also loses fewer shared tokens: zero reuse on 10 of 136 turns, not 29.

The compiled prompt result stays unresolved. The attention results of the main replay do not change: this run did not test full attention.

For the 4.0 release decision, the measurements support `--ctx-checkpoints 8` with two slots of 32,768 tokens over `--ctx-checkpoints 0` on this sample.
Each form was faster at the median and the engine made no forced full evaluation.
The host memory cost: the engine held 2,625 to 3,917 MiB resident at the end of a run, beside 1,295 MiB with the model loaded and no checkpoints.
Plan for the process peak of 7,203 MiB, which the model load also causes with checkpoints off.
The measurements do not show that 8 is the best count. The release setting decision stays open, and this run changes no shipped entrypoint and no product code.

Limits: one card, one host, one model, two slots, one run. The results are timing and memory only. They say nothing about answer quality.

**Evidence.** The private evidence directory is `phase0-gf570` in the experiment account on the development server. It is separate from the two earlier directories.
All 445 fingerprints of the main replay evidence and all 130 fingerprints of the run with 32 checkpoints still pass.

| Artifact | SHA-256 |
| --- | --- |
| Registration text (`driver/method-gf570.txt`) | `c6e1f9a3128c542033a91512eaf4130ab497c6aa4e01f3fe2d23921e90848100` |
| Registration list (`registration.sha256`) | `86c544e91ab96494eefaa17dad441abefda244f097cd95cbdc92d34b4c322b13` |
| Launcher (`driver/run.sh`), changed | `f83d950c25a4f3b6eed2501bac77e81dd335228ba8069d6739d665a8f0e816f3` |
| Booking block (`driver/window.sh`), changed | `721bb1d0ce6f336895cca6ece885827017c5d411f2de28c626a6df7131b3534d` |
| Rendered shared prefixes (`prefix/shared.jsonl`), a copy | `df51cf20b437131fa0c48e81ab3edc9634bb9f26580bd52f67d943379d35de81` |
| Final evidence list (`final-evidence.sha256`), 186 files | `d76deabc675e8f7610359b26101a0f55ee05db7d1bdb18595adda39c10647eb4` |
| Analysis script, registered and final (`scripts/research/prompt_cache.py`) | `138e4eaa8bf3d5d6baac561935312b6c0543e710d1882299ea39c3828ead35c9` |

The analysis script did not change. It prints the same bytes as before on the main replay evidence.

Run these checks inside the private evidence directory. They only read.

```sh
sha256sum --check --quiet final-evidence.sha256
python3 driver/audit_logs.py .
# The two kinds of erased checkpoints, for each engine log.
grep -c "erased invalidated context checkpoint" logs/*/gf553-*.log
grep -c "erasing context checkpoint too close" logs/*/gf553-*.log
# The count of creations for each position: the largest position is the most that a slot held.
grep -ho "id  [01] | task [0-9]* | created context checkpoint [0-9] of 8" logs/*/gf553-*.log | cut -d"|" -f1,3 | sort | uniq -c
```

The audit matched all 726 timed requests to the engine logs: 434 of the main replay and 292 of the repair. The four refusals have no engine request.

Run the analysis from the repository. All commands only read. `EVIDENCE` is a private copy of this directory.

```sh
SHARED="$EVIDENCE/prefix/shared.jsonl"
# The comparison tables, the repair with its thresholds, the component medians and the bookings.
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 8
# The nine-session comparison. Session index 9 has the four refusals.
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 8 --sessions 0 1 2 3 4 5 6 7 8
# Lost reuse: all sessions, then sessions 0 to 4. Also the engine log totals and host memory of the main replay.
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 8 --reuse "$SHARED"
python3 scripts/research/prompt_cache.py "$EVIDENCE" --ctx-checkpoints 8 --reuse "$SHARED" --sessions 0 1 2 3 4
```

The host memory of the repair runs and the memory before each launch are in the `host-*.txt` files of the run and booking folders.
Three bookings used **3.609 card hours** in total.

| Booking | Date (2026, UTC) | Start | End | Hours | Result |
| --- | --- | --- | --- | ---: | --- |
| `gpu-XY9RE8` | Dec 5 | 23:41:58 | 01:24:40 | 1.712 | 25 of 30 replays of the main replay |
| `gpu-TG56EQ` | Dec 6 | 02:45:07 | 04:26:23 | 1.688 | Finished the main replay. 18 of 20 replays of the repair. |
| `gpu-V7XEZQ` | Dec 6 | 04:49:27 | 05:02:02 | 0.210 | Finished the repair |

## Engineering decisions

Part 8, section 8.9 gives precedence to the experiment rules.
The lower median sampled session supplies all layout and probe inputs. This fixes the choice before timing.
The six layouts share packet content rules. The packet cap is 8,096 tokens and excludes the client system text and tools.
The accepted compiler separately applies a strict 16,384-token cap to the entire prompt.
Of the 146 sampled requests, 119 contained native tool calls in their recorded history. None contained the older four-backtick call in an assistant message.
A separate fixture supplied that call and its text result to the template. In both stock settings the engine accepted its 59 tokens and generated one token.
The fixture contributes no work turns to the comparison.

The primary layout decision uses two slots with stock attention. A timing tie passes.
A slower complete comparison gets one stable-first repair and a fresh transcript baseline.
The registered crossover thresholds are 8,192, 16,384 and 24,576 original work tokens.
A crossover needs three matched turns from at least two sessions for the main replay.
The one-session layout study needs three turns. Higher bands with sufficient evidence must also favor the form.
Each conclusion applies only within its observed range.

The recall figures come from the earlier CPU study in Part 3b, section 3b.7.
It tested 450 names and 38 edit anchors across 92 outputs. These figures describe that earlier sample.
Among layouts that pass timing, name recall ranks first, then anchor recall, then median time.

| Layout | Prior name recall | Prior anchors found | Median total time (s) | Difference from transcript (s) |
| --- | ---: | ---: | ---: | ---: |
| Transcript reference | — | — | 7.768 | 0.000 |
| Rebuilt packet | 98.0% | 36/38 | 7.019 | −0.749 |
| Append, rebuild to 75% | 96.9% | 34/38 | 7.018 | −0.750 |
| Append, rebuild to 60% | 95.3% | 34/38 | 7.013 | −0.755 |
| Append, rebuild to 50% | 94.9% | 30/38 | 7.042 | −0.726 |
| Mixed, 1,000-token tail | 97.3% | 35/38 | 7.032 | −0.736 |
| Mixed, 2,000-token tail | 97.8% | 35/38 | 7.036 | −0.732 |

Each median uses the same six work turns under two-slot stock attention. All 49 requests, including the seven side calls, matched their recorded output lengths.
The timing rule admitted every layout on the first replay. The recall rule selected the rebuilt packet, which also had the highest prior anchor recall.
This session supplies timing evidence. The earlier study supplies recall evidence.

## Evidence and reproduction

The private evidence directory is `phase0-gf553` in the experiment account on the development server.
Its `inputs` directory contains the sample manifest. Its `logs` directory contains the engine counters and actual flags.
Fingerprint lists use SHA-256. The pinned prototype is `c2204f0b75b39a76cd6d4eda59f2ca30949f3bcf`.

| Artifact | SHA-256 |
| --- | --- |
| Prototype bundle | `0dec2eabd7b0dc3a4de9d23241475635beb005599d4f7f338edde782486d64e3` |
| Engine build 12921, Linux x86-64 image manifest | `850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6` |
| Runtime image | `8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` |
| Gemma chat template | `36e3a42e5cf14cd0020e72d92e1fdd9970f59b82170e421f0cbe1bb42bead3f0` |
| Registration list | `aa6e8f2f4f69c52c7d1f31d234aa43950c81064a9f3cba81f90d15f17dfecc81` |
| Selected input manifest | `54fbe7198c6bb37751a7a62d46b2a0cb8e7264ed148864ccc6aeaae7615afbc6` |
| First-booking driver, input and source fingerprint list | `0d9213c0412fe3cd8e6a212593e2bd5a15931ec0876737c22b1b707687721abe` |
| Private replay driver (`driver/replay.py`) | `bbd5cdbe22d51cb61943257b9679eefab7369f14b703a78cb05b41ffa37f330b` |
| Final evidence list (`final-evidence.sha256`) | `174d1d5cc254f2a6e4ff9d41820d77678fd7bf602fc6b4dd2aee42c3ab3806ce` |

The tokenizer comes from the pinned Gemma file. The driver calls the build's template and tokenizer endpoints with special-token parsing enabled.
The engine used CUDA device 0, full layer offload, flash attention, half-precision key and value caches, and batch sizes of 2,048.
It disabled automatic fitting, unified key and value storage, context checkpoints and host prompt caching.
Each configuration sets the total context to 32,768 times the slot count. The full-attention configurations add `--swa-full`.

The final fingerprint list covers the source recordings, replay scripts, two small model files, engine logs, completion records, bookings and final analysis.
On the development server, run these checks inside the private evidence directory.

```sh
sha256sum final-evidence.sha256
sha256sum --check --quiet final-evidence.sha256
python3 driver/audit_logs.py
```

Compare the first command's output with the final evidence fingerprint above.
The audit checks the actual slot, evaluation and generation token counts, and engine timings against the independent server logs.
Run the following commands from the repository. Set `EVIDENCE` to a private copy of the evidence directory.

```sh
python3 scripts/research/prompt_cache.py --self-check
python3 scripts/research/prompt_cache.py "$EVIDENCE"
python3 scripts/research/prompt_cache.py --layout-turns "$EVIDENCE"
```

The last command prints the 42 individual layout work-turn measurements for private review, including six for the transcript.
The first layout block suggested 8.3 card hours for all planned main configurations before repairs or restarts.
Seven bookings used **7.765 card hours** in total. Both full-attention launches stopped during startup. The total includes both stock repairs.

| Booking | Date (2026, UTC) | Start | End | Hours | Result |
| --- | --- | --- | --- | ---: | --- |
| `gpu-SMJFWP` | Dec 4 | 20:37:29 | 22:15:29 | 1.633 | Both stock probes, all layouts and seven two-slot stock sessions |
| `gpu-E23KMF` | Dec 5 | 01:01:53 | 02:40:55 | 1.651 | Finished two-slot stock and started one-slot stock |
| `gpu-XB4AUD` | Dec 5 | 09:00:32 | 10:09:24 | 1.148 | Continued one-slot stock |
| `gpu-5YWET3` | Dec 5 | 11:34:00 | 12:02:28 | 0.474 | Finished one-slot stock. Two-slot full attention exceeded card memory. |
| `gpu-RJKCX2` | Dec 5 | 12:43:23 | 12:43:34 | 0.003 | One-slot full attention exceeded card memory. |
| `gpu-EWCY7X` | Dec 5 | 14:05:51 | 15:43:58 | 1.635 | Finished the two-slot repair and started the one-slot repair |
| `gpu-464G9Y` | Dec 5 | 17:11:34 | 18:24:49 | 1.221 | Finished the one-slot repair |

All 1,529 replay and control requests with generation timings matched the independent engine counters.
Four additional one-token generations verified that the main model and each small model worked together.
The compiler refused eight additional replay requests before generation, four in each stock setting.

For a fresh GPU replay, use a clean development snapshot with the calibration recordings, pinned engine and main model.
Restore `driver`, `experiments`, `research`, `inputs`, `models`, `prompt_cache.py` and the fingerprint lists in its private experiment directory.
Start with empty `logs`, `finished` and `unavailable` directories. Verify the frozen sources and recordings there before booking the card.

```sh
sha256sum --check --quiet registration.sha256 before-first.sha256 inputs/population.sha256
```

Start the first block from the booking client.

```sh
gemba-gpu-run --minutes 120 --on-vm -- bash phase0-gf553/driver/booking.sh first
```

To continue the replay, request another booking after the previous one ends. Pass the booked duration to the driver.

```sh
gemba-gpu-run --minutes 120 --on-vm -- bash phase0-gf553/driver/continue-window.sh 120
```

The driver skips completed sessions and forms. It reserves 23 minutes for the last session and shutdown.
After a startup failure, verify the launch flags, engine log and exit code before continuing.
For a confirmed memory failure, record the cause and its evidence paths in `unavailable/1-full` or `unavailable/2-full`.
After the initial settings, the driver runs each required repair once against a fresh transcript.
