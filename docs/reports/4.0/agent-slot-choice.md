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
