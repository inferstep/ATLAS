# Agent slot choice

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

An engine slot is one of the parallel places where the engine holds a prompt and its cache.
The endpoint sends a recognized title request to slot 1 when the engine has a second slot.
It sends an agent turn with no slot, so the engine selects the slot.
An agent turn is a client request that has tools.
A summary request and a repair call of a form check are calls of the agent turn.

This experiment tests one switch of the endpoint, `AgentSlot`.
With the switch on, each engine call of an agent turn asks for slot 0.
The question is: does the switch keep the prompt cache of a session, and does it cost time?

The design reference is Part 3, section 3.15: one session uses one slot for all its agent turns, and a side call uses another slot.

## The rule

This section was committed before the measurement.

The script is `scripts/eval/slot_choice.py`. One run of the script starts the endpoint and sends four scenarios.
It erases all slots before each scenario.

| Scenario | Requests of the client |
|---|---|
| S1 | One session of three agent turns. The title request comes 1 second after the start of turn 1. |
| S2 | S1, then a second session of three agent turns, with its title. |
| S3 | One session with its title. After turn 2, the first message changes to a checkpoint, as after a compaction. Two more turns follow. |
| S4 | Two sessions that alternate: three agent turns each, no title. |

The script runs 3 times with the switch on and 3 times with the switch off, in alternate order.
The two endpoint programs come from the same commit. They differ only in the value of the switch.

The switch goes on only when each line is true over the three runs.

- (a) With the switch on, in S1, S2 and S3, each agent turn ran on slot 0 and each title ran on slot 1.
- (b) With the switch off, at least one of S1, S2 and S3 shows a loss that the on position does not show.
- (c) The median total wall time of S1 plus S2 plus S3 is not higher with the switch on.
- (d) In S4, the median total wall time with the switch on is at most 10 % above the off position.

A loss of line (b) is one of these, in one run or more:

- An agent turn ran on slot 1.
- A title started only after an agent turn ended: the title reply ended after the reply of turn 1,
  and its wall time is more than 500 ms above its engine time (`prompt_ms` plus `predicted_ms`).
- An agent turn had fewer reused tokens: for one scenario, the median sum of `timings.cache_n` over its agent turns
  is more than 100 tokens below the on position.

The 10 % of line (d), the 500 ms and the 100 tokens are choices of this experiment. No measurement gave them.
The 100 tokens permit the different token counts of the run identifier at the start of each prompt.

When a line is false, the result is "no gain", and the switch and its tests leave the code.
When only line (d) is false, a new work item examines one slot for each session.

### The first booking and the change of the method

The first booking ended after 60 minutes with one complete run, in the off position. Its rows are not part of the rule.
The script then sent `temperature` 0, `seed` 1 and no output limit.
In the first run of the on position, the first agent turn of S1 and of S2 generated 28,416 tokens, until the slot was full.
The endpoint then sent two repair calls of the form check. Each also generated until the slot was full. The three calls of S1 took 33 minutes.
The cause is not established. See [the first agent turn that filled the slot](#the-first-agent-turn-that-filled-the-slot). The same sampling gave 1,526 to 2,295 tokens for the first turns of the off run.

Two changes of the script followed, before the second booking. The four lines of the rule and their three numbers did not change.

- The script sends no `temperature` and no `seed`, as the recorded client request. The engine uses its default sampling.
- Each agent turn has the output limit of the recorded client request, `max_completion_tokens` 1,024.

The tables give the generated tokens of each call (`predicted_n`), so a difference between the two positions is visible.
The second booking has 90 minutes: a first turn that reaches the limit can cause repair calls of the form check.

### What the script records

- The actual slot of each engine call comes from the task log of the engine.
  The script finds the log line by the prompt time and the prompt token count of the reply.
- `timings.cache_n`, `timings.prompt_ms` and the other timings come from the reply of the engine.
- The wall time of a call is the time from the request to the end of the reply, at a recorder between the endpoint and the engine.
- The total wall time of a scenario is the time from its first request to the end of its last reply.

### The prompts

Each prompt comes from tracked files of this repository. The script holds no recorded user text.

- The system prompt is the first 16,000 characters of the contribution guide, about 4,000 tokens.
- Each tool result is 4,000 characters of the troubleshooting guide, about 1,000 tokens. Each session reads its own part.
- The title prompt is the client title prompt of the endpoint profile.
- The tool calls of the history are fixed. No output of the model goes into a later prompt.
- Each scenario of each run starts its system prompt with a new identifier.
  Thus a prompt of an earlier scenario cannot come back from the prompt cache that the engine keeps in host memory.

## The results

Decision: gain. Each line of the rule is true, so the switch `AgentSlot` is on in the endpoint command.

### The conditions

- Endpoint: the Go code of commit `1a4b3b4a`, built two times. One binary has the switch off and one has the switch on.
- Script: `scripts/eval/slot_choice.py` of commit `687eeeef`.
- Engine image: `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`.
- Model file: `gemma-4-12b-it-Q4_K_M.gguf`.
- Engine command line:
  `/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja`
- `/props` of the engine: `total_slots` 2, `n_ctx` 32,768 for each slot, build `b1-1579b02`.
- Booking: `gpu-VKYKWH`, 90 minutes, one card. The first booking, `gpu-2XK9QV`, is not in the results (see "The first booking and the change of the method").
- Order: run 1 off, run 1 on, run 2 off, run 2 on, run 3 off, run 3 on. One engine process served all six runs.
- The rows of each run are in [the numeric records](data/agent-slot-choice/). They hold numbers and scenario names only.

### The lines of the rule

| Line | Result | Values |
|---|---|---|
| (a) | true | Switch on: in each of the 9 scenario runs of S1, S2 and S3, each agent call ran on slot 0 and each title ran on slot 1. |
| (b) | true | Switch off: the first agent call ran on slot 1 in 8 of the 9 scenario runs. In these 8, the title started only after that agent call ended. |
| (c) | true | Median total wall time of S1 plus S2 plus S3: 176,163 ms off, 156,152 ms on. |
| (d) | true | Median total wall time of S4: 71,454 ms off, 77,310 ms on. The on position is 8.2 % above the off position. The limit is 10 %. |

Line (c), the three sums in milliseconds: off 176,163, 181,522 and 173,587; on 156,152, 175,090 and 151,427.

Line (d), the three totals in milliseconds: off 71,454, 82,044 and 70,100; on 77,765, 77,310 and 69,632.

### Observed

- Switch off, S1 to S3. The engine put the first agent call on slot 1 in 8 of 9 scenario runs. Slot 1 is the slot of the title.
  The title then waited for the agent call: the time of the title that is not prompt time or generation time was 25,164 ms to 26,952 ms.
  In the other scenario run (S1 of run 1), the agent call ran on slot 0 and this time was 434 ms.
- Switch off, S1 to S3. The second agent call of the session ran on slot 0 and reused the prompt (`cache_n` 4,343 to 4,353).
  The reply of the first agent call was on slot 1, so this reuse did not come from slot 0.
  The engine keeps a prompt cache in host memory. This cache is the probable source, but the script does not record it.
- Switch on, S1 to S3. No title waited: the same time of the title was 9 ms to 1,111 ms.
  The prompt time of a title that ran beside an agent call was 1,064 ms to 1,658 ms. Alone on the card, it was 167 ms to 450 ms.
- The reused tokens are equal in the two positions. The median sum of `cache_n` is 9,910 off and 9,915 on in S1, 24,038 and 24,043 in S2, 14,949 and 14,954 in S3.
  Thus the loss "fewer reused tokens" of line (b) did not occur.
- S4, switch off. The engine put each agent call of the two sessions on slot 1. Thus the two positions each used one slot for two sessions.
  The median sum of `cache_n` is 21,630 off and 21,625 on. After the first call, each call reused only the shared start of the prompt (about 4,325 tokens) in the two positions.
- The generated tokens of a call differ between runs, because the engine samples. An example is the last call of S3: 23 to 214 tokens.
  The first agent call of each session reached the limit of 1,024 tokens in each run.
- The first agent call reached the engine 0.02 s to 1.56 s after the start of the scenario, in the two positions.
  In S2 of run 2 with the switch on, it reached the engine 0.33 s after the title. Each call ran on its own slot.

### Established

- With the switch on and two engine slots, the endpoint sends `id_slot` 0 on each agent call, and the engine obeys it. The engine log shows the slot of each of the calls.
- With the switch off, the engine can put an agent call on the slot of the title, and the title then waits until that agent call ends. In these runs the wait was about 25 s.
  This wait is the cause of the longer total wall time of S1 to S3 with the switch off.

### Not established

- Why the engine selects slot 1 for the first agent call with the switch off. The runs show the selection, not its rule.
- That the switch makes S4 slower. The difference of the medians is 5,856 ms. The three totals of one position differ by up to 11,944 ms.
  The reused tokens and the slot count in use are the same in the two positions, so sampling is the probable cause of the difference.
- That the switch keeps more of the prompt cache of a session. In these scenarios the reused tokens were equal.
  The measured gain is the title that does not wait, not a larger reuse.

### The choices of this plan

The 10 % of line (d), the 500 ms of a title that waits and the 100 tokens of a reuse loss are choices of this plan. They do not come from a measurement.

### The limits

- One card, one model and one engine build.
- Synthetic prompts from repository files. A real session has longer prompts and more turns.
- Three runs for each position. The spread between the runs is as large as the difference in S4.
- The engine sampled with its defaults, so the length of a reply differs between runs.
- The engine kept its prompt cache in host memory. A slot erase does not empty this cache. The new identifier of each scenario prevents the reuse of an agent prompt, but not of the title prompt.
- At most two sessions and two slots. One slot for each session was not measured here. [Two sessions at the same time](agent-slot-two-sessions.md) measures it.
- The method changed after the first booking, before the runs of these results. The rule did not change.

### The tables

Each cell gives run 1 / run 2 / run 3. The times are in milliseconds. "Messages" is the count of messages of the request.

#### S1, switch off

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 0 / 1 / 1 | 0 / 0 / 0 | 4,353 / 4,353 / 4,352 | 4,012 / 3,077 / 2,833 | 1,023 / 1,024 / 1,024 | 28,224 / 26,845 / 25,735 |
| title | A | 2 | 1 / 1 / 1 | 0 / 458 / 458 | 463 / 5 / 5 | 2,263 / 364 / 190 | 430 / 534 / 487 | 13,876 / 38,995 / 35,930 |
| agent | A | 4 | 0 / 0 / 0 | 4,353 / 4,348 / 4,347 | 1,209 / 1,214 / 1,214 | 1,181 / 1,054 / 1,097 | 184 / 199 / 195 | 5,511 / 5,649 / 5,723 |
| agent | A | 6 | 0 / 0 / 0 | 5,562 / 5,562 / 5,561 | 1,186 / 1,186 / 1,186 | 1,361 / 1,225 / 1,175 | 181 / 205 / 200 | 5,423 / 6,264 / 5,686 |

Total wall time, ms: 40,486 / 52,790 / 49,284

#### S1, switch on

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,354 / 4,353 / 4,352 | 3,164 / 3,377 / 3,147 | 1,024 / 1,024 / 1,024 | 27,227 / 30,706 / 27,998 |
| title | A | 2 | 1 / 1 / 1 | 458 / 458 / 458 | 5 / 5 / 5 | 1,494 / 1,658 / 1,072 | 344 / 679 / 357 | 11,444 / 22,270 / 11,841 |
| agent | A | 4 | 0 / 0 / 0 | 4,354 / 4,353 / 4,352 | 1,209 / 1,209 / 1,209 | 1,142 / 1,322 / 1,024 | 170 / 94 / 113 | 5,121 / 4,015 / 3,713 |
| agent | A | 6 | 0 / 0 / 0 | 5,563 / 5,562 / 5,561 | 1,186 / 1,186 / 1,186 | 1,196 / 1,286 / 1,122 | 226 / 219 / 194 | 6,311 / 6,627 / 6,216 |

Total wall time, ms: 39,296 / 44,038 / 38,651

#### S2, switch off

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,352 / 4,354 / 4,353 | 2,874 / 3,365 / 2,810 | 1,024 / 1,024 / 1,024 | 26,112 / 27,486 / 25,870 |
| title | A | 2 | 1 / 1 / 1 | 458 / 458 / 458 | 5 / 5 / 5 | 194 / 218 / 167 | 268 / 288 / 217 | 31,872 / 33,096 / 30,159 |
| agent | A | 4 | 0 / 0 / 0 | 4,347 / 4,349 / 4,348 | 1,214 / 1,214 / 1,214 | 1,190 / 1,084 / 1,088 | 203 / 175 / 187 | 6,084 / 5,222 / 5,492 |
| agent | A | 6 | 0 / 0 / 0 | 5,561 / 5,563 / 5,562 | 1,186 / 1,186 / 1,186 | 1,172 / 1,293 / 1,152 | 172 / 179 / 185 | 5,026 / 5,627 / 5,286 |
| agent | B | 2 | 0 / 0 / 0 | 4,326 / 4,328 / 4,327 | 26 / 26 / 26 | 715 / 654 / 550 | 1,024 / 1,024 / 1,024 | 24,632 / 25,740 / 25,983 |
| title | B | 2 | 1 / 1 / 1 | 437 / 437 / 437 | 26 / 26 / 26 | 450 / 450 / 346 | 272 / 346 / 766 | 7,259 / 9,368 / 19,631 |
| agent | B | 4 | 0 / 0 / 0 | 4,347 / 4,349 / 4,348 | 1,105 / 1,105 / 1,105 | 1,244 / 1,643 / 1,142 | 184 / 23 / 159 | 5,608 / 2,352 / 4,862 |
| agent | B | 6 | 0 / 0 / 0 | 5,452 / 5,454 / 5,453 | 1,152 / 1,152 / 1,152 | 1,152 / 1,260 / 993 | 235 / 23 / 170 | 6,359 / 1,792 / 5,033 |

Total wall time, ms: 83,367 / 76,899 / 78,492

#### S2, switch on

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,353 / 4,353 / 4,353 | 3,331 / 3,230 / 3,050 | 1,024 / 1,024 / 1,024 | 28,079 / 28,194 / 27,813 |
| title | A | 2 | 1 / 1 / 1 | 437 / 458 / 458 | 26 / 5 / 5 | 1,353 / 172 / 1,453 | 380 / 396 / 500 | 12,159 / 13,995 / 15,476 |
| agent | A | 4 | 0 / 0 / 0 | 4,353 / 4,353 / 4,353 | 1,209 / 1,209 / 1,209 | 1,078 / 1,198 / 1,024 | 145 / 98 / 143 | 4,389 / 3,646 / 4,307 |
| agent | A | 6 | 0 / 0 / 0 | 5,562 / 5,562 / 5,562 | 1,186 / 1,186 / 1,186 | 1,074 / 1,417 / 1,280 | 184 / 176 / 201 | 5,209 / 5,572 / 6,002 |
| agent | B | 2 | 0 / 0 / 0 | 4,327 / 4,327 / 4,327 | 26 / 26 / 26 | 638 / 552 / 580 | 1,024 / 1,024 / 1,024 | 27,403 / 25,442 / 24,811 |
| title | B | 2 | 1 / 1 / 1 | 437 / 458 / 458 | 26 / 5 / 5 | 439 / 226 / 213 | 791 / 327 / 261 | 21,218 / 9,142 / 6,797 |
| agent | B | 4 | 0 / 0 / 0 | 4,348 / 4,348 / 4,348 | 1,105 / 1,105 / 1,105 | 1,648 / 1,042 / 1,080 | 23 / 178 / 23 | 2,531 / 5,088 / 1,700 |
| agent | B | 6 | 0 / 0 / 0 | 5,453 / 5,453 / 5,453 | 1,152 / 1,152 / 1,152 | 1,271 / 1,151 / 1,053 | 183 / 177 / 228 | 5,775 / 5,160 / 6,223 |

Total wall time, ms: 74,709 / 82,685 / 72,102

#### S3, switch off

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,348 / 4,353 / 4,353 | 2,884 / 3,073 / 2,888 | 1,024 / 1,024 / 1,024 | 25,862 / 27,029 / 25,911 |
| title | A | 2 | 1 / 1 / 1 | 458 / 458 / 458 | 5 / 5 / 5 | 207 / 201 / 184 | 261 / 293 / 312 | 30,986 / 33,925 / 31,896 |
| agent | A | 4 | 0 / 0 / 0 | 4,343 / 4,348 / 4,348 | 1,214 / 1,214 / 1,214 | 1,173 / 2,047 / 1,108 | 181 / 192 / 132 | 5,495 / 7,312 / 4,409 |
| agent | A | 4 | 0 / 0 / 0 | 4,322 / 4,327 / 4,327 | 1,947 / 1,947 / 1,947 | 1,994 / 1,685 / 1,675 | 23 / 23 / 23 | 2,510 / 2,193 / 2,182 |
| agent | A | 6 | 0 / 0 / 0 | 6,269 / 6,274 / 6,274 | 1,186 / 1,186 / 1,186 | 1,106 / 1,063 / 1,108 | 214 / 23 / 168 | 5,977 / 1,595 / 4,987 |

Total wall time, ms: 52,310 / 51,832 / 45,811

#### S3, switch on

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,353 / 4,354 / 4,352 | 3,081 / 3,174 / 3,160 | 1,024 / 1,024 / 1,024 | 30,349 / 28,712 / 29,586 |
| title | A | 2 | 1 / 1 / 1 | 458 / 458 / 458 | 5 / 5 / 5 | 1,462 / 1,073 / 1,064 | 300 / 419 / 909 | 11,577 / 13,837 / 25,924 |
| agent | A | 4 | 0 / 0 / 0 | 4,353 / 4,354 / 4,352 | 1,209 / 1,209 / 1,209 | 1,172 / 1,121 / 1,049 | 178 / 164 / 200 | 5,606 / 4,978 / 5,644 |
| agent | A | 4 | 0 / 0 / 0 | 4,327 / 4,328 / 4,326 | 1,947 / 1,947 / 1,947 | 2,028 / 1,659 / 1,640 | 23 / 213 / 23 | 2,635 / 6,432 / 2,143 |
| agent | A | 6 | 0 / 0 / 0 | 6,274 / 6,275 / 6,273 | 1,186 / 1,186 / 1,186 | 1,230 / 1,444 / 1,028 | 23 / 211 / 23 | 1,762 / 6,446 / 1,545 |

Total wall time, ms: 42,147 / 48,368 / 40,674

#### S4, switch off

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 1 / 1 / 1 | 0 / 0 / 0 | 4,351 / 4,352 / 4,354 | 2,884 / 2,970 / 2,857 | 1,024 / 1,024 / 1,024 | 25,744 / 29,104 / 25,918 |
| agent | B | 2 | 1 / 1 / 1 | 4,325 / 4,326 / 4,328 | 26 / 26 / 26 | 551 / 632 / 501 | 1,024 / 1,024 / 1,024 | 23,190 / 24,585 / 23,273 |
| agent | A | 4 | 1 / 1 / 1 | 4,325 / 4,326 / 4,328 | 1,235 / 1,235 / 1,235 | 1,302 / 1,208 / 1,205 | 161 / 173 / 135 | 4,939 / 5,330 / 4,189 |
| agent | B | 4 | 1 / 1 / 1 | 4,325 / 4,326 / 4,328 | 1,126 / 1,126 / 1,126 | 1,353 / 1,101 / 1,129 | 23 / 23 / 23 | 1,874 / 1,601 / 1,637 |
| agent | A | 6 | 1 / 1 / 1 | 4,325 / 4,326 / 4,328 | 2,421 / 2,421 / 2,421 | 2,138 / 2,229 / 1,954 | 197 / 232 / 220 | 6,664 / 8,010 / 6,931 |
| agent | B | 6 | 1 / 1 / 1 | 4,325 / 4,326 / 4,328 | 2,278 / 2,278 / 2,278 | 2,107 / 2,130 / 1,875 | 210 / 183 / 201 | 6,898 / 6,516 / 6,386 |

Total wall time, ms: 71,454 / 82,044 / 70,100

#### S4, switch on

| Call | Session | Messages | Slot | cache_n | prompt_n | prompt_ms | predicted_n | Wall time, ms |
|---|---|---:|---|---:|---:|---:|---:|---:|
| agent | A | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 4,350 / 4,352 / 4,351 | 2,773 / 2,833 / 3,550 | 1,024 / 1,024 / 1,024 | 26,269 / 26,838 / 26,636 |
| agent | B | 2 | 0 / 0 / 0 | 4,324 / 4,326 / 4,325 | 26 / 26 / 26 | 535 / 455 / 511 | 1,024 / 1,024 / 1,024 | 24,073 / 24,769 / 23,714 |
| agent | A | 4 | 0 / 0 / 0 | 4,324 / 4,326 / 4,325 | 1,235 / 1,235 / 1,235 | 1,453 / 1,181 / 1,195 | 166 / 145 / 191 | 5,389 / 4,391 / 5,417 |
| agent | B | 4 | 0 / 0 / 0 | 4,324 / 4,326 / 4,325 | 1,126 / 1,126 / 1,126 | 1,520 / 1,169 / 1,215 | 23 / 23 / 23 | 2,106 / 1,679 / 1,741 |
| agent | A | 6 | 0 / 0 / 0 | 4,324 / 4,326 / 4,325 | 2,421 / 2,421 / 2,421 | 2,208 / 1,971 / 1,979 | 185 / 215 / 173 | 6,762 / 6,784 / 5,893 |
| agent | B | 6 | 0 / 0 / 0 | 4,324 / 4,326 / 4,325 | 2,278 / 2,278 / 2,278 | 1,855 / 1,927 / 1,863 | 222 / 298 / 170 | 6,978 / 8,894 / 5,679 |

Total wall time, ms: 77,765 / 77,310 / 69,632

## The first agent turn that filled the slot

This section examines the first booking, `gpu-2XK9QV`. It is a diagnosis. It does not change the rule or the results of the switch above.

### The records of the first booking

One run of the off position ended. The first run of the on position did not end in the 60 minutes, and the script writes the rows of a run only at its end.
Thus the on position has no client rows.
The endpoint log was in a temporary folder that the script deleted. The evidence of the on position is the engine log only.

The on position, from the engine log. The times are in milliseconds.
"Slot full" is `truncated = 1` in the release line of the engine.

| Call (inferred) | Engine task | Slot | Prompt tokens evaluated | Generated tokens | Prompt time | Generation time | Total time | Slot full |
|---|---|---|---:|---:|---:|---:|---:|---|
| S1 title | 14021 | 1 | 5 | 436 | 2,000 | 12,444 | 14,444 | no |
| S1 first call | 14023 | 0 | 4,352 | 28,416 | 2,982 | 664,682 | 667,664 | yes |
| S1 repair call 1 | 42446 | 0 | 67 | 28,354 | 683 | 661,723 | 662,406 | yes |
| S1 repair call 2 | 70803 | 0 | 5 | 28,354 | 485 | 659,562 | 660,047 | yes |
| S1 turn 2 | 99159 | 0 | 1,213 | 200 | 1,442 | 4,576 | 6,018 | no |
| S1 turn 3 | 99362 | 0 | 1,186 | 184 | 1,291 | 4,121 | 5,412 | no |
| S2 first call | 99551 | 0 | 4,352 | 28,416 | 3,286 | 669,794 | 673,080 | yes |
| S2 title | 99555 | 1 | 5 | 436 | 1,039 | 12,369 | 13,408 | no |
| S2 repair call 1 | 127975 | 0 | not logged | not logged | not logged | not logged | not logged | cancelled |

- Task 127975 started 0.8 s after task 99551 ended. The booking ended while it ran. Its slot then held 27,590 tokens.
- The S1 title reached the engine 81 ms before the S1 first call. The S2 title reached the engine 1.8 s after the S2 first call.
- The engine log shows that the host prompt cache of the engine was in use (`making room for prompt cache entry`).

The labels "repair call" are an inference from these records:

- Each repair call started on slot 0, 0.5 s to 1.0 s after the end of the call before it.
- The prompt of each repair call had 4,414 tokens: the slot size of 32,768 minus the 28,354 generated tokens.
  The engine logs `n_tokens` 32,767 at the release, because it does not put the last generated token into the cache.
  The prompt of the first call had 4,352 tokens. Thus a repair prompt was 62 tokens longer, and the engine evaluated only 67 and 5 new tokens.
- A new turn of the client has a tool result of about 1,200 tokens, as task 99159 shows. A 62-token addition is not a new turn.
- The code of commit `1a4b3b4a` makes at most two repair calls for one turn. Three calls, then the next turn of S1, match this.

The off position, from its client rows. These first calls had `temperature` 0, `seed` 1 and no output limit, as the on position.

| Scenario | Session | Slot | cache_n | prompt_n | Generated tokens | Wall time, ms |
|---|---|---|---:|---:|---:|---:|
| S1 | A | 0 | 0 | 4,354 | 1,570 | 40,049 |
| S2 | A | 1 | 0 | 4,352 | 2,295 | 54,722 |
| S2 | B | 0 | 4,326 | 26 | 1,526 | 37,120 |
| S3 | A | 1 | 0 | 4,354 | 2,057 | 49,574 |
| S4 | A | 1 | 0 | 4,351 | 1,813 | 44,098 |
| S4 | B | 1 | 4,325 | 26 | 1,850 | 42,036 |

The rows do not hold a finish reason. Each call ended far below the slot size, and the request had no limit. Thus each ended at an end token of the model.
Each scenario had a different random run identifier, so each prompt was different.

The records cannot show these points:

- The text of a reply. Equal token counts do not show equal text: 32,768 − 4,352 = 28,416, and 32,768 − 4,414 = 28,354.
  Each count is the free space of the slot after the prompt.
- That two calls had the same request. The run identifiers of the on position are not in a record.
- The finish reason of a call, and the form check that failed.

### Why the turn made two more calls with the loop checks off

At commit `1a4b3b4a`, the endpoint had the form checks on, the loop checks off and the masking off.
A form check examines each reply. It fails a reply with no visible text and no tool call (check `empty`).
It also fails a tool call that the output limit cut (`length`), a call of an unknown tool, invalid JSON, an argument that is not an object, and a schema error.

A failed check causes a repair call, while both conditions are true:

- The turn has made fewer than two repair calls.
- The output limit of the client permits more tokens. The client sent no limit. Thus no finite allowance exists, and the endpoint does not stop the repair for tokens.

A repair call is the request of the client plus one user message.
This message holds a feedback text, the failed reply without its reasoning, and the name of the failed check.
Each repair call starts again from the request of the client: it does not include an earlier repair.
After two failed repair calls, the endpoint of commit `1a4b3b4a` sent a form error to the client.
Since pull request #1486, the endpoint sends the first reply to the client instead.

The tests:

- `TestRepairWithoutClientLimit` sends a request with no output limit. Each reply of the scripted engine has no text and no tool call.
  The endpoint makes three engine calls with no limit. The log names the check `empty`, and the client gets the first reply (outcome `unrepaired`).
  The same test file on commit `1a4b3b4a` (by `go test -overlay`) also gives three calls and the check `empty`, with the outcome `reported`: a form error to the client.
- `TestRegisteredRepairLimit` shows the limit of two repair calls with a client limit of 50 tokens.
- `TestAgentSlotOfARepair` shows that a repair call also asks for slot 0.

No record names the check that failed in the first booking.
A reply with no visible text quotes as `{"role":"assistant","content":null}`, which is short. A quoted cut tool call or a long visible text is longer.
The booking below counts the prompt tokens of the repair call of an `empty` check, with no generation. An equal count of 62 is consistent with the check `empty`. It does not establish it.

### The rule of the diagnosis

This subsection was committed before the measurement.

The question: does the first agent call of S1 generate until a cutoff when the engine runs it as one generation? Which one field of the request changes that?

#### The request

The script is `scripts/eval/first_turn_length.py`. It sends each request to the engine directly, with no endpoint. Thus a repair call cannot add calls.

- The reference is the engine body of the first agent call of S1 in the on position (function `reference_body`):
  the system prompt `Run <run identifier>.` and the first 16,000 characters of the contribution guide, the user task of session A,
  the `read` tool, a stream with usage, `temperature` 0, `seed` 1, no output limit and `id_slot` 0.
- The run identifier of the first booking was random, and no record holds it. The substitute is `0992a5e1`.
- The SHA-256 of the reference body (JSON with sorted keys, no spaces, UTF-8) is
  `50cc5066b4933e36f77656ebaa4507bd9672d9ea6c7e30d89cd3141069d687c0`. The self-check of the script verifies it.
- A check of the body: the endpoint binary of the first booking (SHA-256 `26ab1d3a7c53f2d0e63499d0dae5c83cafb2a5eaa3b5a3786a1b31da84deef44`)
  ran the script of commit `1a4b3b4a` with a scripted engine. Its first agent body of S1 is equal to `reference_body` with the run identifier that it chose.
  Its title body is equal to the title body of the script.
- The title body is the title request of the client with `temperature` 0, `seed` 1, `max_tokens` 1,024 and `id_slot` 1, as the endpoint sent it.
  Its SHA-256 is `a7c6b5f19b07c894d115c3b36f6fe5b86b76c39e816fd6661d6c13555735e745`.

#### The engine

- Image `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, build `b1-1579b02`.
- Model file `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`. It is the file of the first booking.
- The command line of the first booking, plus `-n 4096` and `--cache-ram 0`.
  The booking script starts `llama-server` with this full command line and the CUDA settings of the image entrypoint.
  It stops when the command line of the engine process does not hold the two flags. The script stops when `/props` does not show two slots.
- The booking: one card, by `gemba-gpu-run --minutes 43 --on-vm`. With the first attempt below, the booked time is at most 45 minutes.

A change before the measurement: the first attempt, booking `gpu-2ZXWD3`, made no generation.
The rule then set the two flags as environment values and stopped when `/props` did not show `n_predict` 4,096.
`/props` showed `n_predict` -1 with the environment values, and again with `-n 4096` on the command line.
At this build, `/props` shows the default parameters of a request, not the output limit of the server. Thus that check could not pass.
The engine log showed `--cache-idle-slots requires --cache-ram, disabling` in the two starts, so the host prompt cache was off.
Now the rows verify the ceiling: no call with no client limit generates more than 4,096 tokens.
The attempt used about 2 minutes of the booking.

The ceiling of 4,096 tokens applies to each call with no client limit. It is above the longest first call of the off position (2,295 tokens).
A call that reaches the ceiling is a cutoff. Its natural length is 4,096 tokens or more.
This booking cannot see a length between 4,096 and 28,416 tokens.

#### One trial

1. The script erases the two slots. The host prompt cache is off, so each trial starts with no cached prompt.
2. It sends the agent call. One second later, it sends the title call to slot 1, when the trial has a title.
3. It reads the stream of each call to its end.

For each agent call, a row records: the requested slot and the actual slot (from the engine log), `cache_n`, `prompt_n`, `prompt_ms`,
the generated tokens (`predicted_n`), the generation time, the wall time and the finish reason.
For each channel (reasoning, visible text, tool-call text), it records the characters, the tokens and the repeat period.
For the title, it records the start, the end, `cache_n`, `predicted_n` and its overlap with the agent call.
The raw text of each channel stays on the GPU server and does not go into this repository.

Before the trials, the script counts the prompt tokens of the reference and of its repair call after an `empty` check, with no generation.

#### The comparisons

Phase A runs in this order. Each comparison changes one field of the reference. The self-check verifies the changed field.

| Trial | Change |
|---|---|
| reference | none |
| automatic-slot | no `id_slot`: the engine selects the slot |
| seed-2 | `seed` 2 |
| engine-temperature | no `temperature`: the engine uses its default sampling |
| prompt-id | the run identifier `0992b7c3` |
| client-limit-1024 | `max_completion_tokens` 1,024 |

The outcome of a call is its stop (natural stop or cutoff) and the channels with a verified repetition.
A comparison discriminates when its outcome differs from the reference.
A cutoff at the client limit of 1,024 tokens does not discriminate: a shorter limit explains only a shorter allowed reply.

Phase B repeats each discriminating pair in reverse order: the comparison first, then the reference.

Phase C runs when the reference was cut off: slot 0, then slot 1, then slot 1, then slot 0. These calls have no title.
If automatic placement also selects slot 0, the pair of phase A cannot show an effect of the physical slot. Phase C can.

#### The stopping rule

- At most 16 agent generations, in the order above.
- No trial starts after 36 minutes of the script. The booking ends after 43 minutes.
- Each planned trial has a row, also when it failed or the time limit skipped it.

#### The repetition label

The repeat period of a channel is the smallest period of at most 1,365 characters of its last 4,096 characters, when they hold three or more copies.
A channel gets the label "loop" only after a person reads its raw text on the GPU server and finds the same block repeated.
The report gives the counts, the period and the basis of each label.

#### The interpretation

- A field has an effect only when the pair of phase A and the reverse pair of phase B show the same change of stop or of verified repetition.
- Different results of the two pairs, two cutoffs, or no cutoff of the reference give an inconclusive finding.
- Length differences with the same outcome are only described.
- When the reference stops naturally, the cutoff of the first booking did not reproduce in these conditions. The deviations below are then possible causes.
- The findings come in three parts: the stop, the sustained generation and the extra calls.

#### The deviations from the first booking

Each deviation limits the conclusions.

- No endpoint. A result is about one engine generation, not about a turn with repairs.
- The host prompt cache is off. In the first booking, the engine took the title prompt from this cache.
- The ceiling of 4,096 tokens, not the free space of the slot.
- The substitute run identifier. The prompt can differ from the first booking by a few tokens.
- The title comes 1.0 s after the agent call each time. In the first booking, it came 81 ms before (S1) and 1.8 s after (S2).
- The engine runs only these trials. In the first booking, the engine had run the off position before.
- Temperature 0 does not guarantee the same text: the result of the engine can depend on the other calls in the same batch.

### The results of the diagnosis

The booking `gpu-7KF7D5` ran the script once, from 21:18:55 to 21:24:08 UTC on 2026-12-13.
The engine process had the command line of the rule, with `-n 4096 --cache-ram 0`. `/props` showed two slots.
The invocation on the GPU server:

```sh
python3 scripts/eval/first_turn_length.py --engine http://127.0.0.1:18992 --engine-log engine.log \
  --out out/rows.jsonl --raw-dir raw
```

The rows are in [the numeric records](data/agent-slot-choice/first-turn-length.jsonl). They hold numbers, names and SHA-256 values only.
The reference body had the registered SHA-256. The prompt of the reference has 4,354 tokens. Its repair call after an `empty` check has 4,416 tokens.
The difference is 62 tokens, equal to the difference of the first booking. This is consistent with the check `empty`. It does not establish it.

| # | Trial | Slot (requested, actual) | Limit | Generated | Reasoning / visible / tool tokens | Finish | Agent time | Title tokens, end |
|---|---|---|---|---|---|---|---|---|
| 1 | reference | 0, 0 | 4,096 | 1,727 | 1,633 / 89 / 0 | stop | 43.3 s | 436, 14.8 s |
| 2 | automatic-slot | none, 1 | 4,096 | 2,582 | 2,471 / 106 / 0 | stop | 59.7 s | 1,024, 81.5 s |
| 3 | seed-2 | 0, 0 | 4,096 | 1,727 | 1,633 / 89 / 0 | stop | 42.3 s | 436, 14.1 s |
| 4 | engine-temperature | 0, 0 | 4,096 | 2,579 | 2,465 / 109 / 0 | stop | 61.9 s | 436, 14.2 s |
| 5 | prompt-id | 0, 0 | 4,096 | 2,307 | 2,198 / 104 / 0 | stop | 55.3 s | 436, 14.1 s |
| 6 | client-limit-1024 | 0, 0 | 1,024 | 1,024 | 1,021 / 0 / 0 | length | 27.0 s | 436, 14.1 s |

Each call had `cache_n` 0. No channel had a repeat period, so no channel got the label "loop".
No call made a tool call. Each visible reply named three checks of the contribution guide.
The reference did not reach a cutoff, and no comparison discriminated. Thus the rule ran no phase B and no phase C.
The script made 6 agent generations and 6 title generations, and used about 6 minutes of the booking. With the first attempt, the two bookings used about 8 minutes.

Deviations in the run:

- In trial 2, the engine put the agent call on slot 1. The title, also for slot 1, waited until the agent call ended.
  Then the title generated 1,024 tokens and reached its limit, while the other five titles generated 436 tokens.
  In the engine, the title started 0.1 ms after the agent call ended, so the two generations did not overlap in this trial.
  The field `title_overlap_s` of the rows is the overlap of the two HTTP requests, including the time in the queue: 58.7 s here.
  In the other five trials, the title ran during the agent call, so the two measures agree there.
- Seed 2 gave the same counts as seed 1. At temperature 0, the engine selects the most probable token, so the seed has no effect.
- No call reached 4,096 tokens. Thus the run did not exercise the ceiling. The command line of the engine is the only evidence of it.

### The findings

The stop. Established from the engine log of the first booking: each of the three calls of S1 and the first call of S2 stopped when slot 0 was full.
The prompt and the generated tokens filled the 32,768 tokens of the slot. The engine log shows no finish reason and no reply text.

The sustained generation. Not reproduced, so the cause is not established.
The engine body of the first booking stopped naturally after 1,727 tokens, as one generation with no endpoint.
Each change of one field also stopped naturally, after at most 2,582 tokens.
The finding is inconclusive by the rule. The deviations from the first booking are the open possible causes:
the endpoint, the host prompt cache, the earlier off position on the same engine, the time of the title, the run identifier and the batch.
These results do not show a limit of the model as the cause.

The extra calls. Established from the code and a test: the form check was on, and it made two repair calls after a failed form.
With no client limit, each repair call also had no finite allowance. Each one added the feedback and the failed reply to the prompt.
No record shows the check that failed. Since pull request 1486, the endpoint delivers the first reply after two failed repairs, not a form error.

The follow-up that could change a decision: when the client sends no limit, the endpoint passes no limit to the engine.
One unended call can then hold a slot for about 11 minutes, and a turn with two repairs for about 33 minutes.
A finite default allowance for such calls is a mechanism. It needs a switch, a test in both positions and a measured gain.
