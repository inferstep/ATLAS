# Agent slot choice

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
The endpoint sent the same call again, and the reply repeated. Three such calls of S1 took 33 minutes.
The cause is not established. The same sampling gave 1,526 to 2,295 tokens for the first turns of the off run.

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
