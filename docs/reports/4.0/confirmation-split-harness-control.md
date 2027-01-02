# Control of the harness for the confirmation split

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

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

## Result

Added on 2026-12-31, after the last run. The registration is commit `c2458896` (2026-12-31, 07:07:12 UTC). The first scored run started at 08:43:39 UTC. No registered rule changed after it.

**The bare arm delivered 10 of the 12 runs.** All 12 runs are done, so the registered rule applies.

| Measure | Control | Stored runs of the same 12 tasks |
| --- | ---: | ---: |
| Runs | 12 | 60 |
| Delivered | 10 (83 %) | 42 (70 %) |
| Passed checks | 11 | 44 |
| Unverified | 1 | 2 |
| Runs in which the client ended with an error | 1 | 2 |
| Stopped by the end of the client | 10 | 45 |
| Stopped at the token limit | 2 | 13 |
| Stopped because a request had no token count | 0 | 2 |
| Stopped at the call limit | 0 | 0 |
| Obligations met | 22 of 24 | 86 of 120 |
| Prompt tokens | 2,146,087 | 8,819,158 |
| Generated tokens | 122,329 | 574,039 |
| Model calls | 213 | 949 |
| GPU seconds | 2,918 | 13,568 |
| Wall-clock hours of the runs | 0.86 | 4.15 |
| Delivered runs for each GPU hour | 12.34 | 11.14 |
| GPU seconds for each 1,000 generated tokens | 23.9 | 23.6 |

- **The two runs that are not delivered.** One run stopped at the token limit, and its check failed. It met 2 of 4 obligations.
  In the other run, the check passed, but the client ended with exit code 1. The harness gives this run the status `infra_error` and the grade `unverified`. By the registered rule it is done, not delivered and not repeated.
- **One delivered run stopped at the token limit.** Its check passed on the work folder at that point, and the harness gave it the grade `pass`. The count of the stored runs uses the same rule: it has 6 such runs.
- **Second grade.** One run needed a second grade, because the record of the disk writes ended 2 seconds before the end of the run. The second grade is valid, and it did not change the result.
- **Disk writes.** The largest value in the record of the block is 3,546 KiB/s. The limit of the second-grade rule is 76,403 KiB/s.
- **Checks of the count.** The count script gave the same bytes two times. A direct reading of the 12 rows gives the same delivered runs.
- **GPU time.** The control used one block of 3,153 seconds. This is 0.88 hours of the cap of 3.0. No booking cut a run, and no run was repeated.

**Parts of ATLAS.** The bare arm has no part of ATLAS. So no part was on, each built part was off, and the other parts are not built.
[The pipeline inventory](pipeline-inventory.md) describes each part. This result makes no statement about ATLAS as a whole.

### Settings of the two set-ups

The values come from the stored rows and the stored booking records, unless the table names another source.

| Setting | Control | Stored runs | Equal |
| --- | --- | --- | --- |
| Suite, by SHA-256 | `36e9c791…` | `36e9c791…` | Yes |
| Arm | A | A | Yes |
| Limits of a run | 64 calls, 16,000 generated tokens | 64 calls, 16,000 generated tokens | Yes |
| Context limit and output limit | 32,768 and 4,096 tokens | 32,768 and 4,096 tokens | Yes |
| Model file, by SHA-256 | `0a270ec9…` | `0a270ec9…` | Yes |
| Engine image, command line and environment | 2 slots, host prompt cache off | 2 slots, host prompt cache off | Yes |
| Client image and grader image, by image ID | `4e3d993f…` and `f7282cbc…` | `4e3d993f…` and `f7282cbc…` | Yes |
| Runs at the same time | 1 | 1 | Yes |
| Harness commit | `d3a20484` | `c4504a69` | **No** |
| Machine | The development server | A rented virtual machine | **No** |
| Power limit of the card | 150 W | 180 W, from the [report of that round](integrated-round-small-parts-results.md#machine-cost-repeated-runs-and-client-exits) | **No** |
| Graphics driver | 595.71.05 | 580.95.05, from the [registration of that round](integrated-round-small-parts.md) | **No** |
| Seeds | 1662001 | 88 to 92 | **No** |

Both cards are a GeForce RTX 5060 Ti with 16 GB. The stored runs also ran between the runs of other arms, and the control had only arm A.

## Decision

The first line of the registered rule applies, because 10 is 6 or more: **the harness commit and the home machine are not the main cause of the low delivery of the new tasks.**
The extension does not run.

**Consequence for trials of new tasks.** This control does not stop them. A trial of new tasks on this set-up can start, and its result is valid as far as the set-up is concerned.

What the result shows, and what it does not show:

- **Shown.** The set-up can deliver medium tasks. A true delivery rate of 10 % gives 6 or more of 12 with a chance of 0.05 %.
- **Not excluded: a smaller loss.** The 95 % interval of the delivery rate of the control is 52 % to 98 % (exact binomial). At a true rate of 50 %, the control passes at the first step in 61 % of the cases.
- **Not shown: a better set-up.** The control has a higher share of delivered runs than the stored runs. At a true rate of 70 %, a result of 10 or more of 12 has a chance of 25 %. So the difference can be chance.
- **Not separated.** The control changed the harness commit and the machine together. It gives no value for the effect of only one of them.
- **Observed.** On this set-up, the bare arm delivered 10 of 12 development tasks here, and 1 of 12 new tasks in the [trial of the new medium tasks](confirmation-split-medium-tasks.md). The two trials have different tasks and seeds.
- **No established cause.** The result points to differences between the tasks. It does not show which property of the new tasks causes the low delivery, and it does not show that the model cannot do them.

## Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (220 files) | `077c039fa84cfc1f22ff1981ed27025070e07d1d8ed4a759012ee32fa580d2e1` |
| The 12 rows of the control | `6a290306dd9df9ff9879741750b965f846a5a3cc5fdd98247906b43d61c7cbf4` |
| Second grades (1) | `284d3e506060d49deec8f35d7dec0c905103b17757b0f0899b77a7795fa1611d` |
| Counts of the control | `0dde1b6ff4f35bb6eaee4e81919f9198ef705d33c8b07d6cc5169a932eda486a` |

No candidate, development task, tag or stored row of an earlier round changed.
