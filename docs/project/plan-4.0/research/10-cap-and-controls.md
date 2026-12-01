# Research note 10: the cap of 8,096 tokens, the lens control and the count for the work state

**Date:** 2026-11-11. **Cause:** the owner's fourth reply. **Machines:** a CPU only. No process used a GPU.

The owner asked four things that a CPU can measure:

1. How large is the context that ATLAS sends, and how does it grow?
2. Can the packet stay below 8,096 tokens with higher recall and a short build time? Does a search over paths (MCTS) help?
3. Does a test on the data of today show a reason to keep the Geometric Lens?
4. How often does a task end with a change that no command ran after?

Each number here is [MEASURED]. Each number of sections 1 and 2 is a fit to 5 sessions of one user. It does not predict the result on new sessions.

## 1. The size of the first method

Data: the stored OpenCode sessions of the owner's personal model, read only, as in [research note 9](09-context-recall-replay.md).
5 of 9 sessions have a need: 92 outputs, 450 names. One session gives 359 of the 450 names.
Sizes are estimates: 4 characters for each token. They count the parts that ATLAS builds (parts 2 to 8 of the request packet).
They do not count part 1: the system text and the tool definitions of the client. No test measured part 1.

| | Median | 90th percentile | Largest | At or below 8,096 tokens |
|---|---|---|---|---|
| Full transcript | 10,901 | | 74,671 | |
| Packet of the first method | 6,698 | 15,626 | 22,001 | 53 of 92 |

Growth in the longest session (66 outputs with a need):

| Turn | Full transcript | First method | With the cap |
|---|---|---|---|
| 2 | 759 | 1,268 | 828 |
| 10 | 6,596 | 6,358 | 4,590 |
| 27 | 9,076 | 5,387 | 5,580 |
| 47 | 19,322 | 12,355 | 8,082 |
| 69 | 25,487 | 11,281 | 8,068 |
| 85 | 30,338 | 11,854 | 8,093 |

The transcript grows with each turn. The packet of the first method stops near 11,000 to 12,000 tokens, because each part has a budget. With the cap, the packet stops at the cap.

## 2. The replay with a cap

Script: `scripts/recall_cap.py`. The cap is 8,096 tokens for parts 2 to 8 together. Each arm adds one part to the arm before it.
A second need is counted: the old text of an edit call (38 cases). The edit can only be correct if the model sees this text word for word.

| Arm | Names found | Outputs with each name | Edit texts found | Median packet | Largest | Build time: median, largest |
|---|---|---|---|---|---|---|
| First method (no cap) | 0.991 | 91 of 92 | 36 of 38 | 6,698 | 22,001 | not measured |
| Cap only, regions of 40 lines | 0.960 | 87 | 36 | 6,247 | 8,095 | 5 ms, 41 ms |
| + a map of the names of each known file | 0.960 | 87 | 36 | 6,440 | 8,095 | 5 ms, 48 ms |
| + the path prior | 0.962 | 87 | 36 | 6,257 | 8,095 | 12 ms, 47 ms |
| + regions of 20 lines ("+ small") | 0.980 | 86 | 36 | 6,257 | 8,095 | 12 ms, 47 ms |
| + more room for cut results of the last turns (the fix round) | 0.967 | 86 | 36 | 6,268 | 8,096 | 12 ms, 57 ms |
| "+ small" without the map of names (the method of the plan) | 0.980 | 86 | 36 | 6,068 | 8,095 | 11 ms, 44 ms |

- The path prior: the regions of a file copy that the last 6 calls touched come first, and the names of the last 3 calls enter the query.
- A packet size changes by a few tokens between two runs, because Python does not keep the order of a set.
- Mean tokens of each part in the arm "+ the path prior": user messages 363, state table 153, name map 250, last turns 630, file copies 3,560, old regions 1,025.

**The misses of the arm "+ small"** (9 names in 6 outputs). 8 of the 9 names were in a large result of a tool, not in a file copy:
a web page of 51,145 characters (2 names), a saved tool result of 18,068 and 50,959 characters (3 names), a search result of 14,730 characters (1 name), a shell result of 6,023 characters (2 names).
The ninth name was in a file that the session deleted. This is why the map of file names gave no gain: the missed names were not in a file copy.

**The fix round.** One round was planned, and one round ran: half of the free room went to the cut regions of the last results, and their other names went into the map.
The result was worse (0.967), because the old regions lost room. The method is frozen as "+ small". No second round ran.

**The ablation of the map.** One more run removed the map of names from "+ small". The result did not change (0.980, 86 of 92), and the median packet became smaller.
The plan thus uses the form without the map (Part 3b, section 3b.7). This removes a part. It is not a second fix round.

**The cap as a control** (script `scripts/recall_cap_sweep.py`, arm "+ small", no other change):

| Cap | Names found | Outputs with each name |
|---|---|---|
| 8,096 | 0.980 | 86 of 92 |
| 10,000 | 0.982 | 87 |
| 12,000 | 0.987 | 88 |
| 16,000 | 0.987 | 88 |

**Reading.**

- The cap of 8,096 tokens costs about 1 point of names against the first method. More room does not bring the point back in this arm, so the room of each result is the limit, not the cap.
- A text search can only find a name in a region that has room. A web page of 12,800 tokens does not fit a packet of 8,096 tokens. For such a name, the model must ask for the text again.
- The path prior added 0.2 points. The file copies of the working set already follow the path of the task.
- The build time is that of a Python prototype that builds each index again for each packet.

**Limits.** A fit to 5 sessions. Names and edit texts only. The stored model had the full transcript, so the replay does not show what a model does with a capped packet.
The owner did not permit a replay of the Qwen3 14B sessions of his store, so no session is left for a test of the frozen method.

## 3. The lens control

Scripts: `scripts/lens_first_look.py` and `scripts/lens_task_control.py`. Data: run `gemma_lens` on the dev server, 314 tasks, one program for each task, 200 pass.
The first look found: a probe on the hidden states gives an AUROC of 0.733, and the code length gives 0.707.
The control asks: can free text features do the work of the probe? A plain classifier gets 50 numbers from the words of the task text, or of the program text. No fit of these numbers sees a label.

| Score | AUROC | 95 % interval |
|---|---|---|
| Length and difficulty | 0.701 | 0.635 to 0.763 |
| Words of the task text | 0.625 | 0.559 to 0.689 |
| Words of the program text | 0.733 | 0.670 to 0.789 |
| All free features | 0.743 | 0.684 to 0.798 |
| Probe on hidden states | 0.733 | 0.671 to 0.790 |
| All free features and the probe | 0.736 | 0.676 to 0.794 |

The interval of "all free features and the probe" minus "all free features" is −0.050 to +0.039.

**Reading.** The words of the program alone give the same AUROC as the hidden states. The probe adds nothing that the test can see. A gain below 0.04 is not excluded.
The stored result folders of the other lens runs hold a few tasks each. No stored run has more than one program for a task.
So no stored data can test the one job that the lens was built for: the selection among candidates of one task. That test needs new generation on a GPU.

## 4. The count for the work state

Script: `scripts/unchecked_writes.py`, on the same stored sessions. A task is one user message with its turns.
5 tasks had a write. 2 of them ended with no shell command after the last write. The count is too small for a rate.
"A command ran after the write" does not show that the command tested the change.

## 5. The prompt cache and the layout of the packet

Script: `scripts/cache_and_path.py`, on the same stored sessions, on a CPU. It uses the method of the plan ("no map" in `scripts/recall_cap.py`).
The engine reuses only the start of a prompt that is equal to the prompt of the request before. The script counts the tokens after the first change.
Part 1 (the text of the client) is not in the count: it is first in the prompt and it does not change.

| Layout of parts 2 to 8 | Names found | Outputs complete | Edit anchors | Size: median, largest | Tokens to evaluate: median, 90th, largest | New builds |
|---|---|---|---|---|---|---|
| The transcript of the client | — | — | — | — | 354, 4,818, 35,586 | — |
| Built new in each turn, order of Part 3b | 0.980 | 86 of 92 | 36 of 38 | 6,069, 8,096 | 4,814, 7,755, 8,062 | 92 |
| Built new in each turn, order of the prototype | 0.980 | 86 of 92 | 36 of 38 | 6,145, 8,095 | 5,814, 7,755, 8,033 | 92 |
| Append, new build down to 75 % of the cap | 0.969 | 87 of 92 | 34 of 38 | 6,072, 8,042 | 374, 6,067, 6,073 | 17 |
| Append, new build down to 60 % of the cap | 0.953 | 85 of 92 | 34 of 38 | 5,924, 8,042 | 460, 4,850, 4,858 | 13 |
| Append, new build down to 50 % of the cap | 0.949 | 84 of 92 | 30 of 38 | 5,673, 8,047 | 555, 4,037, 4,049 | 11 |

**The append layout.** The packet of a turn is the packet of the turn before, with the new lines at the end.
When the packet is above the cap, the script builds it new with a smaller cap (75 %, 60 % or 50 % of 8,096 tokens).

**Limits.** The rows are the 92 outputs with a need, not each turn. The append layout adds lines, not regions, so it can cut the old text of an edit.
No layout was tuned. The numbers are tokens, not seconds: no engine ran. The size uses 4 characters for each token.

## 6. The next-step hint

Script: `scripts/cache_and_path.py`. The table counts which tool follows the last two tools. If the pair is new, it uses the last tool. If that is new, it uses the most frequent tool.
Each of the 9 sessions is tested with a table from the 8 other sessions.

| Method | Correct, of 131 steps |
|---|---|
| The table, first answer | 19.8 % |
| The table, first or second answer | 34.4 % |
| The most frequent tool | 22.9 % |

**Limits.** 131 steps are a small set. The sessions use two names for the shell tool (`shell` and `bash`), which lowers each number.
The test shows only if the table tells the next tool. It does not show if a correct hint helps the model. That needs a live arm.

## 7. The lower recall of the append layout, and a mixed layout

Script: `scripts/layout_probe.py`, on the same 92 outputs, on a CPU. The reason: the owner's concern of 2026-11-11 about the fall from 98.0 % to 96.9 %.

**The size of each part** at the full cap, in tokens (median, 90th percentile, largest):
user messages 254, 340, 2,202. Old regions 432, 3,186, 6,469. State table 144, 322, 569. File copies 4,151, 6,305, 6,510. Last turns 575, 1,386, 2,402.

**The cause.** A packet that is built new at 75 % of the cap finds 0.967 of the names (86 of 92 outputs complete, 36 of 38 edit anchors).
The append layout builds new down to 75 % and finds 0.969. The loss thus comes from the smaller budget after a new build, not from the growth.
The loss is 6 names in 2 outputs (5 of them in one output), and 2 edit anchors with old lines. One output gained a name.

**A mixed layout.** The user messages, the old regions and the file copies only grow. The state table and the last turns are the end of the packet, and they are built new in each turn.
When the packet is above the cap, the first part is built new from the packet at 75 % of the cap.

| Layout | Names found | Outputs complete | Edit anchors | Tokens to evaluate: median, 90th, largest | New builds |
|---|---|---|---|---|---|
| Mixed, an end of 1,000 tokens | 0.973 | 86 of 92 | 35 of 38 | 1,197, 6,064, 7,852 | 19 |
| Mixed, an end of 2,000 tokens | 0.978 | 86 of 92 | 35 of 38 | 1,273, 6,069, 8,061 | 20 |
| Mixed, an end of 3,000 tokens | 0.978 | 86 of 92 | 35 of 38 | 1,273, 6,069, 8,061 | 20 |
| Mixed, each new line with 3 lines of context | 0.967 | 86 of 92 | 37 of 38 | 2,073 (median) | 27 |
| Mixed, each new line with 8 lines of context | 0.967 | — | 36 of 38 | 2,174 (median) | 37 |

**Result.** The mixed layout with an end of 2,000 tokens is 0.2 points (about 1 name) below the packet that is built new. Its median cache cost is about one quarter (1,273 against 4,814 tokens).
The 90th percentile stays near 6,000 tokens, because about 20 of the 92 outputs need a new build. More context around a new line gave more new builds and no more names.

**Limits.** The layout was selected on the same 9 sessions (a fit). The script works on lines, not on regions. The numbers are tokens, not seconds.

## 8. The next-step hint, second test

Script: `scripts/next_step.py`. The reason: the owner's remark of 2026-11-11 that the idea has potential.

**The change.** The table tells the kind of the next step, not the tool: run (shell), change (edit, write), look (read, search, list), web.
The state is the step before, the last step (with a mark if it failed), and one fact: a file changed after the last run.
If a state has fewer than 5 examples, the table uses the last step alone, then no state.

**The data.** 141 steps: change 57, run 50, look 20, web 13, other 1. The steps of the 9 sessions: 0, 9, 0, 0, 0, 85, 12, 20, 15.
5 sessions have tool steps, and one session has 85 of the 141 steps. A failed step occurs 2 times.

| Method | Correct |
|---|---|
| The most frequent kind | 23.4 % of 141 steps |
| A table from the other sessions | 30.5 % of 141 steps |
| The same, a hint only when the table is 70 % sure | 36.1 % of 61 steps |
| The other sessions, and the earlier steps of this session with weight 1 | 46.1 % of 141 steps |
| The same with weight 3 | 49.6 % of 141 steps; when 70 % sure: 62.3 % of 53 steps |
| The earlier steps of this session only | 53.9 % of 141 steps; when 70 % sure: 65.5 % of 84 steps |

**Result.** The path of the session itself tells the next step best. A table from other sessions transfers badly, and its confidence does not transfer.
No method reaches 70 % correct hints. The data are the limit: one session has 60 % of the steps.

**Limits.** The second test was made after the first one failed, on the same data (a fit). Two rounds were run, then the work stopped by the stop rule.
The test does not show if a correct hint helps the model. That needs a live arm.
