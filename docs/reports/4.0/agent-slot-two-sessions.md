# Agent slot of two sessions that ask at the same time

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
