# Research note 9: the context method on stored sessions

Date: 2026-11-11. This note gives the data for [Part 3b](../3b-session-task-turn.md), sections 3b.4 to 3b.7 and 3b.10.
Each number here has the label [MEASURED]. The scripts are in `research/scripts/`. They use the Python standard library only. They ran on a CPU.

## 1. The cost of the index

Script: `session_index.py`. Data: 263 Go files of the ATLAS proxy, as 263 items of 6,000 characters or less (about 360,000 tokens).

| Measure | Result |
|---|---|
| Time to build the index | 121 ms |
| Time for one rank | 1.9 ms |
| The text match finds the item that defines a function name, for 1,116 names: at rank 1, in the first 5, in the first 10 | 0.89, 0.97, 0.98 |

## 2. The replay of the owner's sessions

The owner gave permission on 2026-11-11 to read the stored OpenCode sessions of his personal model (Qwen, 27B, provider `inferstep`).
Scripts: `load_sessions.py` (read only), `recall_replay.py`, `recall_budgets.py`, `recall_misses.py`.

**The data.** The store has 9 sessions of this model. 5 sessions have tool calls that use an earlier name. They have 2, 2, 5, 9 and 26 user messages.
The 5 sessions have 92 model outputs with a demand, and 450 demands. One session of 89 outputs gives 359 of the 450 demands.
Two of the 5 sessions started with a different model. The full transcript has a median of 10,901 tokens and a maximum of 74,671 tokens.

**The label.** A name is an identifier with structure (`camelCase` or `snake_case`, 6 characters or more), or the file name of a path, in the input of a tool call.
A name is a demand if it occurs earlier in the transcript. So the model did not invent it in that output.
A demand is a hit if the name is in the text of the packet that ATLAS builds before that output. One token is 4 characters.

**The arms.** Each arm adds one part to the arm before. The start budgets are those of Part 3b, section 3b.7. K is 4.

| Arm | Names found | Outputs with each name in the packet | Packet tokens: median, maximum |
|---|---|---|---|
| Turn scope: each user message and the last K turns | 0.742 | 70 of 92 | 1,481 and 12,512 |
| + state table (rows of files, with the defined names) | 0.776 | 72 of 92 | 1,791 and 12,512 |
| + file copies of the working set | 0.967 | 89 of 92 | 5,789 and 20,517 |
| + rank of the regions of old items (text match) | 0.991 | 91 of 92 | 6,698 and 22,001 |
| + typed match first | 0.991 | 91 of 92 | 6,698 and 22,001 |
| Control: turn scope and the rank only, with the same budget | 0.984 | 88 of 92 | 10,278 and 21,955 |

The one miss of the full method: a name from a web page that the model fetched 6 turns before.
In 60 of the 92 outputs, the packet of the control arm held a region of a superseded item: an old copy of a file that a later call wrote or read again.

**Smaller budgets.** The same replay, with each budget multiplied by a factor. The sessions are short, so this shows the effect of a long session.

| Budget factor | K | Turn scope only | Control: rank only | Full method | Full method: median tokens |
|---|---|---|---|---|---|
| 1 | 4 | 0.742 | 0.984 | 0.991 | 6,698 |
| 1 | 2 | 0.582 | 0.976 | 0.987 | 6,018 |
| 0.5 | 4 | 0.718 | 0.927 | 0.942 | 5,734 |
| 0.25 | 4 | 0.636 | 0.844 | 0.876 | 3,457 |
| 0.125 | 4 | 0.267 | 0.540 | 0.782 | 1,882 |

## 3. What the replay changed in the method

The first two runs had a defect in the loader: the tool results of the database sessions were empty. Their results (0.950 and 0.938) are not valid.
The first run with correct data found 0.984 of the names, with 88 of 92 outputs complete. The author read each miss and changed four rules.
After the region unit: 0.989, and 89 of 92. After the `mv` and `rm` rule: 0.998, and 91 of 92, with a largest packet of 42,235 tokens.
After the limit of 2,000 tokens for each call: 0.991, and 91 of 92, with a largest packet of 22,001 tokens. The results above are after the changes.

| # | Defect in the first form | Change |
|---|---|---|
| 1 | A partial read (with `offset` or `limit`) counted as a complete copy of the file. The earlier text of the file was lost. | A file copy is the newest complete copy, with each later edit applied. A partial read is not a complete copy. |
| 2 | One excerpt for each item. A long result (a web page, a long file) gave only one small part. | The unit of the rank is a region of 40 lines. A long result can give more than one region. |
| 3 | A file that a command moved (`mv`) kept its copy and its row at the old path. The old copy filled the budget. | A command with `mv` or `rm` and the name of a file makes the copy void. |
| 4 | The last K turns had no limit. One web page made a packet of 42,000 tokens. | A call with its result has a limit in the turn scope (2,000 tokens). Above the limit, it enters as its best regions. |

Also: part 4 uses the room that part 7 does not use. A session without files then has more room for regions of old results.

## 4. Other observations in the stored sessions

- One session has 1,001 model outputs with no text and no tool call (finish reason `unknown`).
- One session of 89 outputs had one compaction by the client.
- 34 of the 38 edits in that session match the rebuilt file copy. The 4 other edits come after a complete read: the read result has a line number before each line.
- The store of OpenCode 2.x holds the exit code of each shell call. This does not show that the request to the model holds it.
- One call has the tool name `malformed_tool_call`.

## 5. Limits

- The author changed the method after he read the misses on the same sessions. So the results are a fit to these sessions. They do not predict the result on new sessions.
- 5 sessions, and one of them gives 80 % of the demands. The sessions are short: the median transcript is smaller than the slot.
- The label counts names only. It does not count a fact without a name, for example a rule of the user or the intent of a request.
- The label uses the outputs of a model that had the full transcript. It does not show what the model does with the packet. Only experiment C1, step 2 can show that, with a GPU.
- A name that the model knows without the session (a function of the language) can be a demand. This makes the task harder, not easier.
- The typed match gave no gain here. The graph step did not run.
