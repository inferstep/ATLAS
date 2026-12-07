# Harm screen of the short tool view (experiment P0-2)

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
