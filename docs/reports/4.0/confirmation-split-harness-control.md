# Control of the harness for the confirmation split

Registered on 2026-12-31, before the first scored run of the control.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.5.

The bare arm delivered 72 of 99 runs on the medium development tasks. It delivered 1 of 120 runs on the medium candidates of the confirmation split, and 1 of 12 on a trial of new medium tasks.
The first number comes from another harness commit and another machine than the other two. So the tasks and the set-up always changed together.
This control runs medium development tasks on the set-up of the candidates. It asks one question: does this set-up lower the delivery?

## Terms

- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- A **candidate** is a task of the confirmation pool. A **development task** is a task of the development split.
- The **set-up** is the harness commit together with the machine and its card.
- The **home card** is the card of the development server.
- The **hidden check** is the test of a task that the model does not see. An **obligation** is one requirement that the hidden check tests.
- A **client error** is a run that the coding client ended with an error.

## Registration

### Runs

| Item | Value |
| --- | --- |
| Tasks | The first 12 medium development tasks with one message, in the order of the private `suite.json` |
| SHA-256 of the list of the 12 tasks | `3afac58a81c2d792c17e128145b5fc6232b1885b35d34b5107cefcc60534f10b` |
| Extension | The other 9 medium development tasks with one message, in the same order, only when the rule below asks for them |
| SHA-256 of the list of all 21 tasks | `7f10536b87b0b5f691689581e95507655c865160b02ba6cf96ec04e3022d12a3` |
| Runs | One run for each task, all with arm A |
| Seed | 1662001 |

Each list has one task id in each line, and each line ends with a line feed.
On 2026-12-31, no unpacked row file on the development server had this seed. The packed record folders were not searched. All of them are older than this work item, and the seed comes from its number.

### Fixed settings

The settings are those of the [calibration](../confirmation-split.md#fixed-settings). Only the suite and the seed differ.

| Input | Value |
| --- | --- |
| Suite | Development split, SHA-256 of `suite.json` `36e9c791653960e9e96989895d046cedde9f7777727591f494ece2dea2eeb3d5` |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Limits of a run | 64 calls and 16,000 generated tokens |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |
| Card | The home card, a GeForce RTX 5060 Ti with 16 GB and a power limit of 150 W |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Booking script | SHA-256 `6d7521eaff02218ec239f93c1fe4ed7ee25cc41cf81d32a95ddcff9d7a8ce8b0` |
| Script that checks the budget and starts a block | SHA-256 `b19715cf6c24750706c4dbece4105547d753c57759cffd8acb3f5f564b77aaa7` |
| Script that counts the results and applies the rule | SHA-256 `55b0857dd494592f06cc645ed486014b712c0da37df09169c6045b3f928ba186` |

### Comparison value

The stored bare-arm runs of the same tasks used harness commit `c4504a6903530ed369d0a1021fa734886c80aedc` on a rented machine, with the seeds 88 to 92.
They were counted again from the stored rows before this registration.

| Stored runs | First 12 tasks | All 21 tasks |
| --- | ---: | ---: |
| Runs | 60 | 99 |
| Delivered | 42 (70 %) | 72 (73 %) |

### Result of a run

The rules of the [calibration](../confirmation-split.md#result-of-a-run) apply without a change to a delivered run, an unverified run, a repeat and a second grade.

- A run is done when the harness wrote its row. A client error while the engine works is done and not delivered, and it is not repeated.
- The page also gives the passed checks. This number is a description, and it does not enter the rule. A client error can have a passed check.

### Decision rule

| Delivered of 12 | Decision |
| --- | --- |
| 6 or more | The harness commit and the home machine are not the main cause of the low delivery of the new tasks |
| 4 or 5 | Not clear. Run the other 9 tasks with the same seed |
| 3 or fewer | The set-up lowers the delivery. No trial of new tasks on this set-up is valid until the cause is found |

After the extension, 11 or more of 21 gives the first line.
With 10 or fewer of 21, the set-up is not cleared, and the consequence of the last line applies: no trial of new tasks on this set-up is valid until the cause is found.

**No result.** The rule is applied only when all 12 runs are done, or all 21 runs after the extension. If the cap stops the control before that, the outcome is No result, and the set-up is not cleared.

**The chances of the rule.** The table uses the binomial distribution, with independent runs and one true rate for all tasks.

| True delivery rate | 6 or more of 12 | 4 or 5 of 12 | 3 or fewer of 12 | 11 or more of 21 |
| ---: | ---: | ---: | ---: | ---: |
| 10 % | 0.05 % | 2.5 % | 97 % | below 0.01 % |
| 30 % | 12 % | 39 % | 49 % | 2.6 % |
| 50 % | 61 % | 31 % | 7.3 % | 50 % |
| 70 % | 96 % | 3.7 % | 0.2 % | 97 % |

So a pass makes a rate as low as that of the new tasks very unlikely. It does not exclude a smaller loss: at a true rate of 50 %, the control still passes at the first step in 61 % of the cases.

### Stopping rule

- The cap is 3.0 GPU hours. It counts the time of the blocks on the card, from the start to the end of each block.
- The forecast of `scripts/eval/round_budget.py check` for all 21 runs is 2.66 hours. It uses the 414 block seconds for each run of the trial of 12 new medium tasks on the home card.
- `round_budget.py next` checks the hours that are left before each block. On an ALERT of this script, the control continues to its cap, and no limit changes.
- A booking has at most 120 minutes. No run starts with less than 15 minutes left in the booking. The longest stored run of these tasks took 445 seconds.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote for a complete run gets no repeat.
- The control has no other seed, no other task and no second control.
- The session reads no grade before the last of the 12 runs ends. In the extension, it reads no grade before the last of the 9 runs ends.

There is no smoke run. The booking script ran the trial of the 12 new medium tasks, and only names, paths and the port changed.

### Limits of the control

- The control changes the harness commit and the machine together. A low result does not name which one is the cause.
- One run for each task gives a decision about a large loss. It does not measure the delivery rate.
- Short tasks, long tasks and the ATLAS arms are not in the control.
