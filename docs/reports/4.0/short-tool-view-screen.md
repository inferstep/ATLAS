# Harm screen of the short tool view (experiment P0-2)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-08. Issue #1093. Part 8, section 8.8, row 0.5.
A later [replay for harm](short-tool-view-replay.md) of the short view in the endpoint is registered.
The development server ran each run on its graphics processing unit (GPU), an NVIDIA GeForce RTX 5060 Ti.
The GPU hours were at least 7.79 (28,043 seconds), in 9 bookings.

**The short view: do not keep.** Variant 2 had 33 invalid tool calls, and variant 1 had 30.
**The hiding: do not keep the hiding.** The registered rule decides the hiding only if the short view is kept.
The measures of the hiding alone passed: variant 3 made no call to a hidden tool,
and no undelivered run of variant 3 failed because a tool was missing.

Experiment P0-3 step 2 does not run: the output limit cut 3 of 219 write or edit calls (1.37 %),
below the threshold of 2 % ([write and edit defects](write-defect-replay.md)).

## Registration

This section was written before the first booking of the round. It does not change after that booking.
A correction of an error is a separate commit with its reason.

### a. Question and decision rule

The question comes from Part 5, section 5.4 (experiment P0-2).
Does a short tool view do harm? Can the endpoint hide a tool without harm?

The decision rule for the short view:

- The report says "keep" only if variant 2 has no more invalid tool calls than variant 1,
  and the delivered runs of variant 2 are not lower than those of variant 1 by 3 or more.
- In each other case, the report says "do not keep".
- This screen cannot show a gain in delivered runs.
  A difference of 1 or 2 runs of 24 is inside the noise between seeds (Part 5, section 5.4).

The decision rule for the hiding:

- The build reviews each undelivered run of variant 3. The review says if the run failed because a tool was missing.
- The report says "keep the hiding" only if variant 3 has zero calls to a hidden tool and no run that failed for that reason.
- In each other case, the report says "do not keep the hiding".
- The hiding is decided only if the short view is kept.

### b. Variants, prototype and settings

All three variants are arm C of the P0-5 round: the ledger and the compiled prompt, with 3 recent steps and a cap of 16,384 prompt tokens.
Only the tool view of the endpoint changes.

| Variant | Tool view | Tools that the model sees | Characters of the tool definitions |
|---|---|---:|---:|
| 1 | `client` (the default): the tools as the client sends them | 12 | 14,043 |
| 2 | `short`: the same tools with short description texts | 12 | 6,177 |
| 3 | `short-hidden`: the short tools without the tools of the hide list (part g) | 7 | 3,515 |

The character count is the length of the tool list as JSON text, with the separators of the Python `json` module.

The short view keeps the name of each tool, the names of its parameters, their types, the list of required parameters and each other keyword.
Only the description texts are shorter. The endpoint converts no call. The system prompt is the same in all three variants.
The reply check reads the tools of the client in each variant. So a call to a hidden tool is not refused: it goes to the client.

Variant 1 is the registered arm C: the default value changes no behavior of the prototype.

The prototype revision:

| Item | Value |
|---|---|
| Commit | `08028f4328d1b47561ce8b91f5e12942db03a3fe`, on top of `c2204f0b75b39a76cd6d4eda59f2ca30949f3bcf` |
| Git bundle | `p0-2-556-08028f43.bundle`, range `fca6942c..08028f43` |
| Bundle SHA-256 | `8b44bfb2a329915788e2d18f0152716d9e73538ef4496ad79d7a2b49f0ae1881` |

The bundle stays in a folder with mode 700 on the development server. The prototype is not merged.

Each run uses arm C of `scripts/eval/phase0.py` with the settings of the P0-5 replacement round:

- The frozen suite, with the fingerprint `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde`.
- The driver commit `93ead40336da0cc290a1e0b064928ddecc4a8973`.
- The model, the engine flags and the two engine slots of that round.
- A window of 32,768 tokens and an output limit of 4,096 tokens.
- The pinned client image and the pinned grader image.
- The limits for each size group: short 9 calls and 75,000 tokens, medium 16 and 155,000, long 30 and 340,000.
- A new workspace and an empty engine cache for each run.

Each variant has its own private output folder.

### c. Tasks

The 12 tasks come from the frozen suite by this rule:

- Short group: the first 4 tasks by task id.
- Medium group: the first 4 tasks by task id.
- Long group: the first 2 session scripts by task id, and the first 2 other tasks by task id.

A session script is a task with three messages.

### d. Seeds

The seeds are 12 and 13.

Earlier runs on this split used the seeds 1 to 5 and 9 to 11.
The build read each run record in the private folders on the development server.
No record has a seed of 12 or more.
The seeds 6 to 8 also have no record, but the P0-5 registration kept them for a repair round of that experiment.

### e. Order

For each task, in the order of the task ids:

1. Seed 12: variant 1, then variant 2, then variant 3.
2. Seed 13: variant 3, then variant 2, then variant 1.

The three variants of one task and seed run together. The round has 72 runs: 24 for each variant.

### f. Measures

Each measure is for one variant and its 24 scored runs.
A run that an abandoned attempt made is not in the comparison.

- **Invalid tool calls.** The work requests whose first model reply the reply check flagged.
  The count is on the reply before a repair, so each work request counts at most once.
  The reply check flags an empty reply, a tool call that the output limit cut,
  a call with a name that is not in the tool list of the client, and arguments that do not match the tool definition.
  The source is the endpoint record: a repair list that is not empty, or a reply check error on the delivered reply.
- **Calls to a tool that does not exist.** The tool calls in all model replies, repair replies included,
  with a name that is not in the tool list that the client sent.
- **Calls to a hidden tool.** The tool calls in all model replies of variant 3 with a name on the hide list.
  Variants 1 and 2 hide no tool, so the table gives "n/a" for them.
- **Delivered runs.** The runs with the status "ok" and the grade "pass", of 24.
  Each other run counts as undelivered, also an unverified run.
- **Median prompt tokens.** The median of the prompt tokens of the work requests, as the engine counts them.
  The source is the usage that the engine reported for each engine call that has tool definitions:
  the first call of a work request and each repair call.
- **Median wall time.** The median of the wall time of the 24 runs, in seconds.
- **Rejected compiled requests.** The compiled prompts that the endpoint did not send because they were not below the cap:
  a work request that got the context error, and each repair that the endpoint did not send for that reason.

The tables also give the delivered runs for each size group.

### g. Hide list

The client has 12 tools. A client tool is on the hide list when no reply of the model calls it
in the 60 calibration runs and in the 216 runs of the P0-5 replacement round.
The build read the tool calls of each model reply in these 276 runs.

The hide list has 5 tools: `question`, `skill`, `subagent`, `webfetch` and `websearch`.

## Data

The private folder of the round on the development server has one output folder for each variant.
Each output folder holds the run records of `scripts/eval/phase0.py`, the records of the slot relay
and the records of the prototype endpoint. The repository omits the records because the development split is private.

Each variant has 24 scored runs from 24 attempts: 4 tasks of each size group with each of the 2 seeds.
Each run has the settings of part b: arm C, the driver commit `93ead403` with no local change,
a window of 32,768 tokens and an output limit of 4,096 tokens.
The 24 sets of three runs ran in the order of part e. No attempt was abandoned, and no run started again.

A private manifest lists the SHA-256 of the 147 record files: the 3 run files, the 72 relay record files and the 72 endpoint record files.
The SHA-256 of the manifest is `786777b27951eac5b47981e4599bb27801b29619dcf24e64c2a97627ce01bc01`.

Before the round, a new checkout from the bundle passed the 40 tests of the prototype: the 34 earlier tests and 6 new tests.
The new tests cover the values `short` and `short-hidden`.
With the default tool view, the replay gave the 20 digests of the registered arm C.

### Bookings

The script clock runs from the start to the end of the booking script.
The scheduler clock runs from the start to the end of the booking, by the receipts of the scheduler.
Four bookings have no start receipt. For them, the table gives a lower bound (≥) from the start of the booking script.

| Booking | Scheduler identifier | Scored runs | Restarts | Script seconds | Scheduler seconds |
|---|---|---:|---:|---:|---:|
| Replay check | gpu-AJHWQQ | 0 | 0 | 105 | ≥126 |
| 1 | gpu-6QHKYF | 5 | 0 | 1,260 | ≥1,268 |
| 2 | gpu-W3Z8SY | 19 | 0 | 4,474 | 4,514 |
| 3 | gpu-N8VW4C | 6 | 0 | 1,762 | ≥1,772 |
| 4 | gpu-NZV5AD | 6 | 0 | 1,796 | 1,801 |
| 5 | gpu-8EJQC9 | 15 | 0 | 5,377 | ≥5,436 |
| 6 | gpu-DE8XV4 | 9 | 0 | 6,293 | 6,363 |
| 7 | gpu-G2V4A4 | 9 | 0 | 4,941 | 5,004 |
| 8 | gpu-CG4HHC | 3 | 0 | 1,748 | 1,759 |
| Total | | 72 | 0 | 27,756 | ≥28,043 |

The total is 7.71 GPU hours by the script clock and at least 7.79 GPU hours by the scheduler clock.
Bookings 1, 3 and 4 ended when the runner stopped for a review by hand.
Bookings 2, 5, 6 and 7 ended when too little time was left for the next set of three runs. Booking 8 ended at the end of the round.

### Unverified runs

The runner inspected each completed run before the next run, by the fault rule of the P0-5 replacement round.
No run had a fault of the harness or of the grader, so the round did not start again with new seeds.
17 runs are unverified. Each has a written review, and each stays in the count as undelivered.

| Variant | The client stopped after two continuations at the output limit | Arm C refused a request over the cap, before an engine call |
|---|---:|---:|
| 1 | 3 | 2 |
| 2 | 5 | 0 |
| 3 | 6 | 1 |

In each of these runs, all engine calls had valid usage, and the grader completed.
Three runs stopped the round for a review by hand: one run of the first kind in booking 1,
and one run of the second kind in each of bookings 3 and 4. The runner recognized the other 14 runs by itself.

## Decision and measurement

The numbers come from `scripts/research/tool_view_screen.py`. The measures have the definitions of part f.

| Variant | Tool view | Invalid tool calls | Calls to a tool that does not exist | Calls to a hidden tool | Delivered runs | Median prompt tokens | Median wall time (s) | Rejected compiled requests |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | client | 30 | 0 | n/a | 9 of 24 | 8182 | 303.8 | 3 |
| 2 | short | 33 | 0 | n/a | 11 of 24 | 6064.5 | 357.15 | 0 |
| 3 | short-hidden | 36 | 0 | 0 | 8 of 24 | 5590 | 391.55 | 2 |

Delivered runs for each size group:

| Variant | short | medium | long |
| --- | --- | --- | --- |
| 1 | 6 of 8 | 3 of 8 | 0 of 8 |
| 2 | 4 of 8 | 5 of 8 | 2 of 8 |
| 3 | 6 of 8 | 1 of 8 | 1 of 8 |

The invalid tool calls by the kind of the first flag:

| Variant | Empty reply | Cut tool call | Unknown tool name | Arguments |
| --- | --- | --- | --- | --- |
| 1 | 29 | 1 | 0 | 0 |
| 2 | 33 | 0 | 0 | 0 |
| 3 | 32 | 4 | 0 | 0 |

### The short view

The rule of part a says "keep" only if variant 2 has no more invalid tool calls than variant 1,
and its delivered runs are not lower than those of variant 1 by 3 or more.

- Invalid tool calls: variant 2 had 33, and variant 1 had 30. This condition fails.
- Delivered runs: variant 2 had 11 of 24, and variant 1 had 9 of 24. This condition holds.

The decision is **do not keep**. The measure that failed is the count of invalid tool calls.

This screen cannot show a gain in delivered runs.
A difference of 1 or 2 runs of 24 is inside the noise between seeds (Part 5, section 5.4).
So the 2 more delivered runs of variant 2 do not show a gain.

### The hiding

The build reviewed each of the 16 undelivered runs of variant 3 and asked: did the run fail because a tool was missing?

- No reply of the model called a hidden tool, and the reply check flagged no unknown tool name.
- No reply named a hidden tool as a tool. The word "question" occurs in some replies only as an ordinary word.
- 7 runs are the unverified runs of the table above. 8 runs failed the grade at the call limit.
  1 run failed the grade before the call limit.

So no undelivered run of variant 3 failed because a tool was missing.
The rule of part a decides the hiding only if the short view is kept. The short view is not kept,
so the decision is **do not keep the hiding**.

### Consequences

The short view is not kept. So the short tool view leaves the expected order of Phase 3 (Part 8, section 8.2).
The measure that failed is the count of invalid tool calls: 33 for variant 2 and 30 for variant 1.
The hiding goes with the short view, because the hiding uses the short tool definitions.

With "keep", the short tool view would stay a gated mechanism of Phase 3 with its own measurement (Part 8, section 8.2).
Even then, this screen alone would give it no place in the product.

### Observations

These are observations. This report does not give their cause,
because the data of this screen cannot separate the possible causes.

- The short view made the median prompt tokens lower: 6064.5 for variant 2 and 8182 for variant 1.
- Most invalid tool calls are empty replies: 29, 33 and 32 for variants 1, 2 and 3.
- The engine ended 32 of 333, 35 of 340 and 42 of 318 engine calls with tool definitions at the output limit,
  for variants 1, 2 and 3. In the run of booking 1 that the build reviewed by hand, each cut reply held only reasoning text.
- The work requests were 336, 340 and 319. The invalid tool calls are 8.9 %, 9.7 % and 11.3 % of them.
- The registered rule has no margin for noise in the count of invalid tool calls.
  This screen does not show if a difference of 3 calls is larger than the noise between seeds.
- The median wall time was higher with the short view: 357.15 s for variant 2 and 303.8 s for variant 1.

## Limits

- The screen has 12 tasks and 2 seeds: 24 runs for each variant.
- The result is for arm C, this client and this model only.
- The system prompt was not shortened. Only the tool descriptions were shorter.
- The short texts are those of the prototype, not of a product profile.
- This screen cannot show a gain in delivered runs. A difference of 1 or 2 runs of 24 is inside the noise between seeds.
- The decision of the short view comes from one count with no margin for noise (see "Observations").
- The build changed two automatic checks of the runner during the round. Neither check changes a record or a grade.
  Each check only decides if a run needs a review by hand.
  - After the review in booking 1, the check of a client stop after two continuations also accepts a run that used all its calls.
  - Before booking 5, the runner recognizes a refusal of arm C at the cap by itself.
    It uses the conditions of the reviews by hand of bookings 3 and 4, without the second grading.
- The GPU hours of four bookings are lower bounds, because these bookings have no start receipt of the scheduler.
- The registration commit (2026-12-07, 22:36:18 UTC) came about 20 seconds after the start of the replay check booking
  (22:35:58 UTC, by the first file of that booking). It came before the first booking of the screen runs (22:43:02 UTC).
  The replay check sent recorded requests of the P0-5 round with the default tool view, and no task of this screen.
  So no record of this screen existed before the registration.

## How to run it again

Run these commands on the development server.
`ROUND` is the private folder of the round, and `CHECKOUT` is a checkout of the branch of this report.

```sh
cd "$ROUND"
sha256sum --check --quiet manifest.sha256 && sha256sum manifest.sha256
sha256sum bundle/p0-2-556-08028f43.bundle
python3 "$CHECKOUT/scripts/research/tool_view_screen.py" --self-check
python3 "$CHECKOUT/scripts/research/tool_view_screen.py" v1 v2 v3
```

The first `sha256sum` prints the SHA-256 of the manifest of "Data". The second prints the bundle SHA-256 of part b.
The last command prints the three tables of "Decision and measurement".
