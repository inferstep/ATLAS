# Agent slot of two sessions that ask at the same time

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
Since [the agent slot choice](agent-slot-choice.md), the switch `AgentSlot` of the endpoint is on.
With two or more engine slots, each engine call of an agent turn of each session asks for slot 0.
The engine holds a call while the slot that it asks for is busy.
Thus two sessions that ask at the same time can run one after the other, also when other slots are free.
Examples are two client windows and parallel subagents.

The design reference is Part 3, section 3.15 of the 4.0 plan: one slot for each session.
The question is: does one slot for each session make two sessions that ask at the same time faster?

This report measures the question. It does not change the endpoint.

## The rule

This section was committed before the measurement.

The script is `scripts/eval/slot_choice.py`. One run of the script starts the endpoint and sends six scenarios.
It erases all slots of the engine before each scenario. The argument `--slots` gives the slot count to the endpoint and to the erase.
Scenarios S1 to S4 are the scenarios of [the agent slot choice](agent-slot-choice.md), with the same requests.
This report adds two scenarios:

| Scenario | Requests of the client |
|---|---|
| S5 | Sessions A and B start at the same time, each in its own thread. Each session sends three agent turns in sequence. No title. |
| S6 | S5, and each request names the slot of its session in `id_slot`: slot 0 for A, the last slot for B. |

The endpoint keeps a slot that the client names, in each switch position. Thus S6 is the time of one slot for each session.

### The runs

- Two slot counts: one engine with two slots, and one engine with four slots.
- For each slot count, one engine process serves 3 runs with the switch off and 3 runs with the switch on, in alternate order.
- The two endpoint programs come from one commit. They differ only in the value of the switch.

### The values of a run

- The total wall time of S5 and of S6: the time from the first request of the scenario to the end of its last reply.
- The slot of each engine call, from the task log of the engine.
- The wait of each engine call: its wall time minus `prompt_ms` minus `predicted_ms`.

### The lines

- (e) Switch on, S5: each agent call ran on slot 0.
- (f) Observation only. Switch off, S5: the count of runs in which two calls that overlap in time ran on different slots.
- (g) Loss at a slot count: on the binary with the switch on, the median total wall time of S5 is more than 10 % above the median of S6,
  and each of the three S5 totals is above each of the three S6 totals.

Two calls overlap in time when each call starts before the other call ends, at the recorder between the endpoint and the engine.

### The decision

- (g) true at four slots: a new work item builds one slot for each session for an engine with three or more slots, with a switch, and measures it with S5.
- (g) false at four slots: no new item. All sessions keep slot 0. The report says in plain words that one slot for each session showed no gain in total time.
- (g) at two slots is reported and causes no mechanism, because slot 1 is the slot of the title.
- (e) false: no decision. The done report of this item gives a new item for the defect.
- The switch `AgentSlot` stays on in each result.

The 10 % of line (g) is a choice of this plan. No measurement gave it.

## The results

Decision: line (g) is false at four slots. Thus no new work item follows, and all sessions keep slot 0.
In plain words: one slot for each session showed no gain in total time.
S6 named slot 3 for session B at four slots, so this result is for the slot pair 0 and 3 only.
With four slots, two sessions that each used their own slot (S6) took a median of 76,576 ms.
Two sessions that shared slot 0 (S5) took a median of 72,704 ms.
Line (e) is true. The switch `AgentSlot` stays on.

### The conditions

- Endpoint: the Go code of commit `c9c40588`, built two times. One binary has the switch off and one has the switch on.
  The Go code of this commit is the Go code of dev at `784a04b4`.
- Script: `scripts/eval/slot_choice.py` of commit `c9c40588`.
- Engine image: `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`.
- Model file: `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` (7,121,860,000 bytes). One card, an RTX 5060 Ti with 16 GB.
- Two slots, booking `gpu-PBX8V7` (75 minutes). Engine command line:
  `/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja`
  `/props` of the engine: `total_slots` 2, `n_ctx` 32,768 for each slot, build `b1-1579b02`.
- Four slots, booking `gpu-ETGSZ9` (75 minutes). Engine command line:
  `/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 131072 -ctk f16 -ctv f16 --parallel 4 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja`
  `/props` of the engine: `total_slots` 4, `n_ctx` 32,768 for each slot, build `b1-1579b02`. The engine started with this context, so the fallback to 65,536 was not necessary.
- Order in each booking: run 1 off, run 1 on, run 2 off, run 2 on, run 3 off, run 3 on. One engine process served all six runs of a booking.
  Two slots: 2026-12-13, 20:40 to 21:18 UTC. Four slots: 2026-12-13, 22:44 to 23:26 UTC.
- The rows of each run are in [the numeric records](data/agent-slot-two-sessions/). They hold numbers and scenario names only.
  The file `slots-4-on-1.jsonl` has one row more than the others: a repair call of the form check in S1 (an agent call with 7 messages).

### The lines of the rule

| Line | Two slots | Four slots |
|---|---|---|
| (e) | true: each of the 18 agent calls of S5 ran on slot 0. | true: each of the 18 agent calls of S5 ran on slot 0. |
| (f) | 3 of 3 runs. | 3 of 3 runs. |
| (g) | false. The S5 median is 17.7 % above the S6 median, but one S6 total is above each S5 total. | false. The S5 median is 5.1 % below the S6 median. |

Line (g), switch on, the three totals in milliseconds:

- Two slots: S5 68,516, 67,344 and 71,455 (median 68,516); S6 80,657, 54,384 and 58,209 (median 58,209).
- Four slots: S5 66,869, 72,704 and 73,205 (median 72,704); S6 76,576, 89,286 and 75,547 (median 76,576).

S5 with the switch off, beside the switch on (the state before GF-762 beside the state now), the three totals in milliseconds:

- Two slots: off 45,490, 47,838 and 66,367 (median 47,838); on 68,516, 67,344 and 71,455 (median 68,516).
- Four slots: off 45,057, 83,044 and 83,241 (median 83,044); on 66,869, 72,704 and 73,205 (median 72,704).

### Observed

- Switch on, S5: the two sessions took turns on slot 0. The first agent call of the second session waited
  25,272, 25,881 and 25,552 ms with two slots, and 25,359, 25,355 and 26,007 ms with four slots.
  The later calls of each session then waited for each other: up to 23,044 ms with two slots and 22,885 ms with four slots.
- Switch on, S5: after the first call, each call reused only the shared start of the prompt (about 4,325 tokens), because the other session had used the slot.
  In S6, each call reused the prompt of its own session (4,351 to 5,563 tokens).
- Switch off, S5: in each run, the engine put the two sessions on two different slots, and their calls overlapped in time.
- The first agent call of a session generated 1,024 tokens in each run. Alone on the card, it took about 25 s (S5, switch on, the first session).
  Beside the first call of the other session, on another slot, it took 31,308 to 34,640 ms with two slots.
  With four slots, the time depended on the slot pair, not on the slot count.
  S5 with the switch off: slots 1 and 2, 31,448 and 31,544 ms (run 1); slots 1 and 0, 37,224 and 37,150 ms (run 3);
  slots 1 and 3, 54,507 and 54,718 ms (run 2). S6 (slots 0 and 3): 53,248 to 57,093 ms in all six calls.
- Decode speed (`predicted_n` divided by `predicted_ms`) of the calls that overlapped with a call on one other slot
  for more than 90 % of their wall time, in tokens per second:

  | Slot count | Busy slots | Calls | Lowest | Median | Highest |
  |---|---|---:|---:|---:|---:|
  | Two | 0 and 1 | 54 | 14.7 | 38.0 | 41.5 |
  | Four | 0 and 1 | 22 | 21.5 | 35.4 | 42.0 |
  | Four | 1 and 2 | 7 | 36.6 | 39.4 | 41.8 |
  | Four | 0 and 3 | 21 | 14.2 | 21.0 | 22.5 |
  | Four | 1 and 3 | 8 | 13.6 | 20.7 | 21.6 |

  Thus at four slots, the calls beside a busy slot 3 decoded at about half the speed of the other pairs.
  Each S6 run at four slots used slots 0 and 3. The slow pairs also occur with the switch off, for example in S2 of run 2.
- Lines (a) to (d) of [the agent slot choice](agent-slot-choice.md), in the rows of S1 to S4 at four slots:
  - (a) true: switch on, each agent call ran on slot 0 and each title ran on slot 1.
  - (b) false: switch off, no agent call ran on slot 1 in the 9 scenario runs of S1 to S3. The engine used slot 0, 2 or 3. No title waited, and the reused tokens were equal.
  - (c) true: median total of S1 plus S2 plus S3, 191,522 ms off and 175,526 ms on. The three sums of one position differ by up to 46,734 ms.
  - (d) true: median total of S4, 77,046 ms off and 75,883 ms on.
- The same lines at two slots: (a), (b) and (d) are true. Line (c) is false: 173,340 ms off and 175,157 ms on.
  Switch off, an agent call ran on slot 1 in 7 of 9 scenario runs, and 7 titles waited.
- Each engine log has one warning `failed to mlock 582070272-byte buffer`.

### Established

- With two or four engine slots and the switch on, the endpoint sends `id_slot` 0 for the agent calls of each session, and the engine obeys it.
  Thus a session that asks while the other session has a call on slot 0 waits until that call ends. In these runs the first wait was about 25 s.
- The endpoint keeps a slot that the client names in `id_slot`, in each switch position.
- In these runs, one slot for each session did not make the total time of two sessions shorter at four slots, with the slot pair 0 and 3.
- At the pinned llama.cpp build (`1579b02`), the engine log says `kv_unified = 'false'`.
  Then `llama_kv_cache::init_batch` and `llama_kv_cache_iswa::init_batch` cut the batch of a chat call with `split_equal` in sequential mode.
  That mode puts a sequence into a micro-batch only when its id is the id before it plus one.
  The server uses the slot number as the sequence id.
  Thus a decode step on slots 0 and 3, 1 and 3, or 0 and 2 runs as two micro-batches, one after the other.
  A decode step on slots 0 and 1, or 1 and 2, runs as one.
  This fits the tables: the pairs 0 and 3, and 1 and 3, decoded at about half the speed of the pairs 0 and 1, and 1 and 2.

### Not established

- That the two micro-batches are the whole cause of the half speed.
  No run changed only the split, for example the pair 0 and 2, or an engine with `--kv-unified`.
  A draft of this report had another hypothesis: `llama_kv_cache::get_k` makes one view from the lowest to the highest slot of a batch.
  It does not apply, because a micro-batch holds only slots with consecutive numbers.
- That one slot for each session gives a gain with another slot pair at four slots, for example slots 0 and 2. Only the pair 0 and 3 was measured.
- That one slot for each session is faster at two slots. The median of S6 is lower, but the three totals of S5 and S6 overlap.
  Line (g) at two slots causes no mechanism, because slot 1 is the slot of the title.
- That the switch has a gain at four slots. Line (b) of the agent slot choice is false at four slots in these runs, because the engine did not select slot 1 for an agent call.
  The difference of line (c) is smaller than the spread of the three sums.
- Why the prompt time of some calls was high, for example 16,753 ms for 1,186 new tokens (two slots, S5, switch off, run 3).

### The choices of this plan

The 10 % of line (g) is a choice of this plan. No measurement gave it.

### The limits

- One card, one model and one engine build.
- Synthetic prompts from repository files. A real session has longer prompts and more turns.
- Three runs for each position. The spread between the runs is as large as some differences.
- Two sessions only. Three or more sessions at the same time were not measured.
- S6 measured one slot pair for each slot count: slots 0 and 1 at two slots, slots 0 and 3 at four slots.
- The engine sampled with its defaults, so the length of a reply differs between runs.
- The engine kept its prompt cache in host memory. A slot erase does not empty this cache.
- Long prompts with the host prompt cache off are measured in [the report about long prompts](agent-slot-long-prompts.md).

## The tables

Each cell gives run 1 / run 2 / run 3. The times are in milliseconds. "Messages" is the count of messages of the request.
"Wait" is the wall time minus `prompt_ms` minus `predicted_ms`.

### Two slots

#### Two slots, S5, switch off

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 1 / 1 / 0 | 0 / 0 / 0 | 4,602 / 4,571 / 4,411 | 1,024 / 1,024 / 1,024 | 31,400 / 31,576 / 33,075 | 1,232 / 1,257 / 14 |
| A | 4 | 1 / 1 / 0 | 4,351 / 4,354 / 4,353 | 2,446 / 1,204 / 1,207 | 200 / 157 / 167 | 8,625 / 7,131 / 6,740 | 129 / 937 / 31 |
| A | 6 | 1 / 1 / 0 | 5,560 / 5,563 / 5,562 | 1,173 / 1,116 / 16,753 | 149 / 187 / 165 | 4,934 / 8,196 / 23,540 | 28 / 23 / 130 |
| B | 2 | 0 / 0 / 1 | 0 / 0 / 0 | 4,361 / 4,375 / 4,672 | 1,024 / 1,024 / 1,024 | 31,308 / 31,424 / 33,288 | 14 / 14 / 1,230 |
| B | 4 | 0 / 0 / 1 | 4,351 / 4,354 / 4,353 | 2,211 / 1,243 / 1,124 | 145 / 23 / 23 | 6,222 / 2,836 / 2,539 | 181 / 33 / 859 |
| B | 6 | 0 / 0 / 1 | 5,451 / 5,454 / 5,453 | 1,108 / 1,124 / 16,988 | 224 / 249 / 167 | 7,805 / 8,829 / 24,050 | 22 / 51 / 570 |

Total wall time, ms: 45,490 / 47,838 / 66,367

#### Two slots, S5, switch on

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 4,327 | 2,794 / 2,775 / 449 | 1,024 / 1,024 / 1,024 | 25,272 / 25,894 / 48,342 | 14 / 14 / 25,552 |
| A | 4 | 0 / 0 / 0 | 4,327 / 4,326 / 4,327 | 1,307 / 1,149 / 1,191 | 158 / 178 / 175 | 27,810 / 27,609 / 9,510 | 23,044 / 22,487 / 4,511 |
| A | 6 | 0 / 0 / 0 | 4,327 / 4,326 / 4,327 | 1,978 / 1,867 / 1,886 | 199 / 200 / 204 | 8,058 / 7,824 / 13,468 | 1,691 / 1,545 / 7,068 |
| B | 2 | 0 / 0 / 0 | 4,327 / 4,326 / 0 | 503 / 452 / 2,776 | 1,024 / 1,024 / 1,024 | 48,360 / 48,432 / 25,552 | 25,272 / 25,881 / 15 |
| B | 4 | 0 / 0 / 0 | 4,327 / 4,326 / 4,327 | 1,275 / 1,109 / 1,103 | 23 / 23 / 159 | 6,492 / 6,674 / 27,301 | 4,726 / 5,081 / 22,750 |
| B | 6 | 0 / 0 / 0 | 4,327 / 4,326 / 4,327 | 1,991 / 1,801 / 1,830 | 235 / 176 / 234 | 13,500 / 11,921 / 12,024 | 6,308 / 6,235 / 4,889 |

Total wall time, ms: 68,516 / 67,344 / 71,455

#### Two slots, S6, switch off

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,337 / 4,529 / 4,591 | 1,024 / 1,024 / 1,024 | 31,450 / 32,235 / 34,532 | 14 / 195 / 118 |
| A | 4 | 0 / 0 / 0 | 4,352 / 4,353 / 4,354 | 1,996 / 2,113 / 2,183 | 196 / 182 / 167 | 8,218 / 12,032 / 8,930 | 183 / 214 / 238 |
| A | 6 | 0 / 0 / 0 | 5,561 / 5,562 / 5,563 | 1,096 / 1,762 / 2,059 | 192 / 176 / 199 | 5,899 / 7,384 / 8,469 | 21 / 47 / 256 |
| B | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,632 / 5,874 / 6,201 | 1,024 / 1,024 / 1,024 | 31,544 / 32,368 / 34,640 | 1,234 / 16 / 27 |
| B | 4 | 1 / 1 / 1 | 4,352 / 4,353 / 4,354 | 2,199 / 2,316 / 3,820 | 161 / 23 / 140 | 6,381 / 3,057 / 8,069 | 184 / 180 / 200 |
| B | 6 | 1 / 1 / 1 | 5,452 / 5,453 / 5,454 | 1,068 / 3,777 / 2,257 | 427 / 211 / 225 | 12,137 / 11,550 / 9,232 | 21 / 29 / 263 |

Total wall time, ms: 50,318 / 58,590 / 61,469

#### Two slots, S6, switch on

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,420 / 4,347 / 4,412 | 1,024 / 1,024 / 1,024 | 31,743 / 31,354 / 32,533 | 15 / 13 / 15 |
| A | 4 | 0 / 0 / 0 | 4,351 / 4,351 / 4,351 | 2,633 / 1,266 / 1,180 | 172 / 219 / 198 | 8,805 / 7,331 / 7,109 | 225 / 25 / 26 |
| A | 6 | 0 / 0 / 0 | 5,560 / 5,560 / 5,560 | 10,867 / 2,198 / 4,823 | 233 / 193 / 228 | 21,109 / 8,888 / 13,298 | 2,143 / 522 / 85 |
| B | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,777 / 4,512 / 4,577 | 1,024 / 1,024 / 1,024 | 31,836 / 31,570 / 32,748 | 1,233 / 1,232 / 1,228 |
| B | 4 | 1 / 1 / 1 | 4,351 / 4,351 / 4,351 | 2,886 / 1,133 / 1,126 | 23 / 23 / 23 | 3,632 / 2,619 / 2,540 | 182 / 930 / 860 |
| B | 6 | 1 / 1 / 1 | 5,451 / 5,451 / 5,451 | 1,163 / 2,367 / 1,614 | 162 / 294 / 192 | 5,138 / 11,468 / 13,404 | 40 / 774 / 356 |

Total wall time, ms: 80,657 / 54,384 / 58,209

### Four slots

#### Four slots, S5, switch off

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,375 / 4,336 / 7,320 | 1,024 / 1,024 / 1,024 | 31,448 / 54,507 / 37,224 | 14 / 14 / 1,223 |
| A | 4 | 1 / 1 / 1 | 4,354 / 4,351 / 4,354 | 1,966 / 1,227 / 2,349 | 183 / 156 / 142 | 7,886 / 7,451 / 7,882 | 195 / 25 / 272 |
| A | 6 | 1 / 1 / 1 | 5,563 / 5,560 / 5,563 | 1,123 / 1,751 / 4,180 | 186 / 169 / 183 | 5,545 / 10,979 / 12,919 | 27 / 254 / 244 |
| B | 2 | 2 / 3 / 0 | 0 / 0 / 0 | 4,573 / 4,534 / 4,403 | 1,024 / 1,024 / 1,024 | 31,544 / 54,718 / 37,150 | 1,233 / 1,232 / 14 |
| B | 4 | 2 / 3 / 0 | 4,354 / 4,351 / 4,354 | 2,163 / 1,108 / 2,123 | 23 / 23 / 167 | 2,859 / 3,686 / 8,592 | 133 / 882 / 342 |
| B | 6 | 2 / 3 / 0 | 5,454 / 5,451 / 5,454 | 1,058 / 1,120 / 3,982 | 250 / 224 / 197 | 8,390 / 13,625 / 13,193 | 33 / 1,269 / 229 |

Total wall time, ms: 45,057 / 83,044 / 83,241

#### Four slots, S5, switch on

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 4,328 | 2,782 / 2,814 / 445 | 1,024 / 1,024 / 1,024 | 25,360 / 25,355 / 48,935 | 14 / 19 / 26,007 |
| A | 4 | 0 / 0 / 0 | 4,325 / 4,324 / 4,328 | 1,315 / 1,229 / 1,214 | 145 / 159 / 191 | 22,953 / 28,092 / 10,337 | 18,410 / 22,885 / 4,756 |
| A | 6 | 0 / 0 / 0 | 4,325 / 4,324 / 4,328 | 1,948 / 1,936 / 1,945 | 224 / 217 / 183 | 8,473 / 11,629 / 12,726 | 1,583 / 4,921 / 6,648 |
| B | 2 | 0 / 0 / 0 | 4,325 / 4,324 / 0 | 513 / 461 / 2,782 | 1,024 / 1,024 / 1,024 | 48,326 / 48,286 / 26,017 | 25,359 / 25,355 / 15 |
| B | 4 | 0 / 0 / 0 | 4,325 / 4,324 / 4,328 | 1,151 / 1,146 / 1,137 | 23 / 163 / 168 | 5,008 / 10,146 / 27,681 | 3,373 / 5,013 / 22,885 |
| B | 6 | 0 / 0 / 0 | 4,325 / 4,324 / 4,328 | 1,847 / 1,839 / 1,909 | 155 / 212 / 228 | 12,137 / 14,001 / 13,065 | 6,841 / 6,663 / 5,536 |

Total wall time, ms: 66,869 / 72,704 / 73,205

#### Four slots, S6, switch off

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,496 / 4,415 / 4,618 | 1,024 / 1,024 / 1,024 | 53,690 / 55,629 / 56,971 | 144 / 18 / 88 |
| A | 4 | 0 / 0 / 0 | 4,354 / 4,351 / 4,353 | 1,979 / 2,170 / 2,057 | 171 / 181 / 163 | 11,156 / 7,184 / 11,227 | 210 / 320 / 252 |
| A | 6 | 0 / 0 / 0 | 5,563 / 5,560 / 5,562 | 1,097 / 1,114 / 1,076 | 200 / 190 / 220 | 7,831 / 9,834 / 6,752 | 26 / 118 / 271 |
| B | 2 | 3 / 3 / 3 | 0 / 0 / 0 | 5,747 / 4,784 / 5,991 | 1,024 / 1,024 / 1,024 | 53,762 / 55,642 / 57,093 | 14 / 1,161 / 14 |
| B | 4 | 3 / 3 / 3 | 4,354 / 4,351 / 4,353 | 2,176 / 2,366 / 2,249 | 23 / 23 / 23 | 3,335 / 3,722 / 4,118 | 138 / 320 / 250 |
| B | 6 | 3 / 3 / 3 | 5,454 / 5,451 / 5,453 | 1,055 / 1,014 / 1,057 | 239 / 202 / 236 | 13,153 / 11,584 / 9,748 | 27 / 645 / 41 |

Total wall time, ms: 74,359 / 86,162 / 85,870

#### Four slots, S6, switch on

| Session | Messages | Slot | cache_n | prompt_ms | predicted_n | Wall time, ms | Wait, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,309 / 4,360 / 3,651 | 1,024 / 1,024 / 1,024 | 53,248 / 54,450 / 53,415 | 15 / 15 / 1,901 |
| A | 4 | 0 / 0 / 0 | 4,352 / 4,354 / 4,351 | 2,030 / 1,228 / 2,225 | 161 / 142 / 176 | 10,792 / 9,832 / 13,147 | 243 / 27 / 354 |
| A | 6 | 0 / 0 / 0 | 5,561 / 5,563 / 5,560 | 3,105 / 3,662 / 1,144 | 225 / 186 / 213 | 12,380 / 13,394 / 7,777 | 30 / 347 / 30 |
| B | 2 | 3 / 3 / 3 | 0 / 0 / 0 | 4,486 / 4,568 / 5,280 | 1,024 / 1,024 / 1,024 | 53,339 / 54,662 / 53,514 | 1,239 / 1,231 / 14 |
| B | 4 | 3 / 3 / 3 | 4,352 / 4,354 / 4,351 | 2,231 / 1,140 / 2,468 | 23 / 182 / 23 | 3,447 / 10,501 / 3,874 | 184 / 898 / 378 |
| B | 6 | 3 / 3 / 3 | 5,452 / 5,454 / 5,451 | 1,073 / 3,830 / 1,094 | 216 / 255 / 202 | 16,414 / 14,925 / 12,621 | 65 / 346 / 35 |

Total wall time, ms: 76,576 / 89,286 / 75,547
