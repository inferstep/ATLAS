# Part 3b: The context for one turn: session, task and turn

Read [README.md](README.md) first. It defines the terms and the evidence labels.

The owner gave the three layers of this part on 2026-11-11: session, task and turn.
This part says how ATLAS finds, for one turn, the information of the session and of the task that helps this turn.
It replaces the session-wide ledger and the session-wide compiled prompt of [Part 3](3-architecture.md), sections 3.6 and 3.7.
[Part 3a](3a-turn-flow.md) has the diagrams.

## 3b.1 The units

| Unit | Meaning | Who sees it |
|---|---|---|
| Session | One conversation in the client. It is the history that the user sees. A session holds many tasks. | The user, the client, ATLAS |
| Task | One message that the user typed, with all the turns that answer it. An earlier task can matter for a later task, or it cannot. | The user, ATLAS |
| Turn | One run of the pipeline, from start to finish (owner, 2026-11-11). A turn has one or more requests. The task "hi" has one turn with one request: the reply "hello". | The user, the client, ATLAS |
| Sub-turn | A tool call that ATLAS writes without the model. Release 4.0 has none: the check sub-turn is LATER (Part 3a, section 3a.5). | Not in release 4.0. |
| Request | One `POST /v1/chat/completions` from the client. A turn has one or more requests: the result of a tool that the client ran comes back into the same turn. The request number is the position of the request in its task. ATLAS reads it from the transcript. | The client, ATLAS |
| Request packet | The prompt that ATLAS builds for the model for one request. | ATLAS, the model |

**What ATLAS changes.** Without ATLAS, the model gets the full session on each request. It must find the important parts itself.
With ATLAS, the model gets one request packet. ATLAS manages the context for each request, not for each task.

**The example session** of this part and of Part 3a:

1. Task 1: "Add a function `slugify` to `text.py` and make the tests pass."
2. Task 2: "What does `git stash` do?" It has no relation to task 1.
3. Task 3: "Now use it in `cli.py` for the `--name` option." It needs task 1. It does not need task 2.

## 3b.2 The fact that decides the design

**What comes in.** [MEASURED] The client sends the complete transcript of the session in each request (Part 5, tests E1 and E3).
This is a property of the Chat Completions interface. ATLAS cannot change it, and ATLAS does not fight it.

**What goes out.** ATLAS decides what the model sees. The incoming transcript is input data for rules. It is not the prompt.
The session store is a file on disk. ATLAS never sends the store to the model.

**The error in the first version of this plan.** Part 3, section 3.6 defined the ledger as the record of one session, with no task boundary.
Section 3.7 kept each user message and each ledger entry of the session in the compiled prompt.
So the prompt became larger with each task of the session, and entries of task 2 stood beside entries of task 3 with the same weight.
The owner found this error. This part corrects it:

- The ledger has a task number and a request number on each entry.
- The request packet holds the current task in full detail. It holds each earlier task as its request, and as a card or as regions when a rank selects them.
- The size of the session part has a fixed limit, so it does not grow with the session.

**The error in the second version.** The second version selected a card by a shared name or by a marker word. One such rule misses links, and a miss was final.
The owner asked for a stronger method on 2026-11-11. Sections 3b.4 to 3b.6 give it: three layers of recall, with no model, no database and no embedding model.

## 3b.3 What release 3.x does today

[RECORD] From the code at commit `fca6942`. Release 3.x has no memory of a session or of a task.

| Function | File | What it does | Limit |
|---|---|---|---|
| `seedPriorHistory` | `services/proxy/server_agent.go` | Takes the last 40 text rows that the TUI sends, without tool calls and without tool results. | No selection. Row 41 is lost. |
| `pinnedIndices`, `trimMessages` | `services/proxy/model_prompt.go` | Keeps the system prompt, the newest user message, the newest file content and the tail. Drops the middle. | It drops by position, not by use. |
| `injectSymbolContext` | `services/proxy/loop_turn.go` | Adds the definitions of the symbols that the request names, from `v3-service`. | It reads the disk. The endpoint has no disk. |
| `writeProjectContext`, `writeProjectFiles` | `services/proxy/model_prompt.go` | Adds a sample of the project files to the system prompt. | It reads the disk. |

Release 4.0 keeps two ideas: pin the request, and keep the newest file content. It cannot keep the disk readers, because the client owns the workspace.

## 3b.4 The method: three scopes and three layers of recall

**The owner's requirement of 2026-11-11.** The context method must find the necessary information of each level with a recall near 100 %.
It must use no model call, no second database and no second embedding model. It must stay compact.

**The three scopes** tell where information comes from.

| Scope | What it holds | Grows with |
|---|---|---|
| Turn scope | The last K requests before the current request: each call and each result, word for word. | Nothing. K is fixed. |
| Task scope | The current task: the request, the files that the model read and wrote, the commands, the failures, the obligations. | The current task only. |
| Session scope | Each earlier task of the session. | Nothing above its budget. |

**The three layers of recall** tell how ATLAS finds it. The first version of this part had one selection rule: a card for a task with a shared name.
One rank rule cannot give a recall near 100 %. So the method does not depend on one rule. A necessary fact is lost only if all three layers miss it.

| Layer | What it does | Recall | Cost |
|---|---|---|---|
| 1. Always in | Each message that the user typed stays word for word. The state table gives the newest known state of each file, each check and each failure. A file copy gives the newest known text of each file of the working set (3b.5). | 100 % by construction, inside the budget. | No search. |
| 2. The session index | One item for each request of the session. This includes the old requests of the current task. A rank selects regions of the items for the packet (3b.6). | Experiment C1 measures it. | [MEASURED] About 2 ms for one rank. |
| 3. Recall on a miss | After each output of the model, ATLAS finds the names in the output whose facts were not in the packet. The facts enter on the next request (3b.6). | It corrects a miss of layer 2. The cost is one request. | One scan of the output. |

Two protections are outside the packet. A session rule with a form that a rule can check becomes a gate (3b.6). The model can read a file again through the client.

**Why this needs no database.** [MEASURED] The client sends the complete transcript in each request (3b.2). So ATLAS builds the index in memory from the request itself.
ATLAS keeps the index for the session and adds only the new items on each request.
The session store on disk is one file of items, with new items added at the end. ATLAS needs it only after the client compacts the session.
[MEASURED] A prototype with the standard library only (2026-11-11, Python, the owner's Mac): 263 items with about 360,000 tokens. The build took 121 ms. One rank took 1.9 ms.
The product form is one Go map and a few slices in the package `relevance`. It adds no service and no dependency.

**The first measurement on real sessions.** [MEASURED] A replay on 5 stored sessions of the owner's personal model (5 of the 9 stored sessions have such names) (2026-11-11, a CPU), with 450 names that the model used from earlier in the session:

| Packet | Names found | Median packet |
|---|---|---|
| Each user message and the last 4 requests | 74 % | 1,481 tokens |
| + layer 1 (state table and file copies) | 97 % | 5,789 tokens |
| + layer 2 (the rank) | 99 % | 6,698 tokens |

The model outputs with each name in the packet: 91 of 92. The full transcript had a median of 10,901 tokens and a maximum of 74,671.
The first run with correct data found 98 % of the names. The author then read each miss and changed four rules. So the result is a fit to these sessions, not a prediction. Section 3b.10 gives the details and the limits.

**The item and its hard metadata.** Each request gives one item. The text of an item stays word for word. The index holds no summary.
Each item has fields that are facts of the transcript, not estimates:

| Field | Example |
|---|---|
| Task number, request number | Task 1, request 2 |
| Role and tool class | Model, edit |
| Paths | `text.py` |
| Names | Each identifier in the call and in the result. Each name that a write defines: `slugify`. |
| Command class and outcome | Test, passed |
| Error signature | The error class and the first line of the error |
| Superseded | Yes, if a newer item gives a newer state of the same thing |

**Where a task starts.** A task starts at each message of the role `user` that the user typed.
[MEASURED] Test E3: in a session of two tasks, OpenCode 2.2.7 sent each typed message as one `user` row, with the same session header.
The client profile lists the `user` rows that the client writes itself, for example a reminder. Such a row starts no task.
OPEN: the list of these rows for OpenCode. Experiment P0-1 records them.

**The turn scope and the task boundary.** The last K requests can cross the start of the current task only into a linked task (3b.6).
The packet never holds the requests of a task without a link word for word.

## 3b.5 Layer 1: the session map, the state table and the cards

Rules build each item from the transcript. No model call writes or rewrites an item (rule R2 of Part 3, section 3.6).

**Session map.** Each message that the user typed, word for word, with its task number and the end state of its task.
[INFERENCE] The messages of a user are a small part of a transcript. The results of tools are the large part. Experiment C1, step 1 measures the two shares.

- A message above 400 tokens, for example a pasted log, keeps its first 200 and its last 100 tokens in the map. Its full text is an item of the index.
- If the map is larger than its budget, the oldest messages without a link to the current task become their first 15 words. Their full text stays in the index. C1 counts how often this occurs.

**Session rules.** A sentence of the user that applies to all later work, for example "Never change the tests."
A session rule is a part of a user message. So it is in the packet by construction, and the recall of a rule does not depend on a marker rule.
The marker words (always, never, from now on, do not, each time) have two smaller jobs: they copy the sentence to part 2 of the packet, and they can make a gate (3b.6).

**State table.** The newest known state of each thing that the session touched. This is the method that the owner named "hard metadata and temporal filtering".
Each fact has a task number and a request number. A newer fact about the same thing replaces the older fact in the table.

| Row | Content | Example |
|---|---|---|
| File | The last action on the file, with its task and its request. The names that the last write defines. | `text.py`: written in task 1, request 2. Defines `slugify`. |
| Check command | The last outcome, and if a write is newer than that run. | `pytest`: passed in task 1, request 3. No write after it. |
| Open failure | A failed run with no later pass of the same command. The error text, word for word, up to a limit. | None |
| Plan | The newest to-do list that the model wrote, if the client has a to-do tool. | None |

- **The newest fact wins.** A superseded item stays in the index with its mark. It never enters the packet as the state of now.
  [LIT] MemTrace (arXiv:2610.04838) names this defect of memory methods: an old test failure comes back after its repair, and the agent treats it as an open problem.
- **A row tells what ATLAS saw last.** It does not tell what is on the disk. The user can change a file outside the session.
  A row of a file gets the mark "can be old" when a later command could change files. The model reads the file through the client to get its text.
- **A file that a command moved or deleted** has no valid copy. A command with `mv` or `rm` and the name of the file makes the row and the copy void.
  [MEASURED] In the replay, a moved file kept its old copy in the first form of the method, and the old copy filled the budget.
- **In the packet:** the rows of the files that the session wrote, the rows of the working set (3b.8), each open failure, and the plan. A file that an earlier task only read has no row in the packet. Its item is in the index.

**File copy.** The newest known text of a file: the newest complete copy (a write, or a complete read), with each later edit applied.
ATLAS builds it from the transcript with a string replacement for each edit. This is part 7 of the packet for the files of the working set (3b.8).

- A read of a part of a file is not a complete copy. It is an item of the index.
- If an edit does not match the copy, the copy gets the mark "can be old", and the new text of the edit stays in the copy.
- A copy is "last seen" text. If the copy is wrong, the edit of the model fails in the client, the model reads the file, and the read gives a new complete copy.
- [MEASURED] The file copies gave the largest gain in the replay: from 78 % (the packet with the state table) to 97 % of the names. 34 of 38 edits in one session matched the copy.
  The 4 others came after a complete read. The client profile must remove the line numbers that the client adds to a read result.

**Task card.** The short view of one earlier task. A rule builds it from the state table and from the index when the next task starts.

| Field | Content |
|---|---|
| Files | Each path that the task wrote. Each path that it read, as a path only. |
| Commands | Each command class with its last outcome, for example "`pytest`: passed". |
| Final reply | The last text of the model in that task, word for word, up to a token limit. |
| Open failure | The last error text, if the task ended after a failed run. |
| End state | Completed with evidence, completed without evidence, stopped by the user, or failed. |

The card of task 1 in the example:

```
Task 1 (completed with evidence)
Wrote: text.py (defines slugify). Read: text.py, tests/test_text.py.
pytest: passed, after the last write.
Final reply: "I added slugify(text) to text.py. It makes lower case and replaces spaces with '-'. All 4 tests pass."
```

A card holds no file content. If task 3 needs `text.py`, the model reads it through the client. The read gives the text of the file as it is now.

## 3b.6 Layers 2 and 3: the rank, and the recall on a miss

**The query** is the working set of the turn (3b.8): the words of the current request, the names in the task ledger, and the names in the last tool result, for example an error.
The rank runs again on each request, because the working set grows with each read, each write and each error.

**The unit of the rank is a region**: 20 lines of an item, at most. [MEASURED] Under the cap of 3b.7, regions of 20 lines found 2 points more of the names than regions of 40 lines. A short item is one region. A long result (a file, a web page, a log) gives many regions.
[MEASURED] With one excerpt for each item, the replay lost names from long results.

**The rank.** One input is BASE. Two inputs are GATED.

| # | Input | Status | Rule |
|---|---|---|---|
| 1 | Text match | BASE | The BM25 score on the words of the region. An identifier counts as itself and as its parts: `getUserName` also gives `get`, `user`, `name`. So "the user name function" can find it. |
| 2 | Typed match | GATED | An exact lookup in the fields: paths, names, defined names, error signature. A typed hit comes before each hit by text only. |
| 3 | One step in the session graph | GATED | Two items have a link if they share a file, or if one defines a name that the other uses. An item with a link to a hit gets half of the score of that hit. |

Then the hard metadata apply: a region of a superseded item leaves the list, and for equal scores the newer region comes first.
A region of a file of the working set is not a candidate, because the file copy has its newest text.

**Why inputs 2 and 3 are GATED.** [MEASURED] Two tests give different answers.

- In a code base of 263 Go files, the text match alone put the item that defines a function at rank 1 for 89 % of 1,116 names, and in the first 10 for 98 %. An exact lookup finds each one.
- In the replay of the stored sessions, the typed match gave no gain. The state table and the file copies had the defined names before the rank ran.
- The graph step did not run. So experiment C1 decides the two inputs. An input that gives no gain is not built.

[MEASURED] The control arm of the replay shows what layer 1 is for. The rank alone, with the same budget, found 98 % of the names.
But in 60 of 92 outputs its packet held a region of a superseded item, and its median packet was 10,278 tokens against 6,698.
With one eighth of the budget, the rank alone found 54 % and the full method 78 %. So layer 1 gives the newest state and a smaller packet. It is not there for the recall only.

**A reference without a name.** The request has a reference word ("it", "that function", "again", "as before") and no name.
The link then goes to the newest earlier task that changed the workspace, and also to the task before.
In the example, task 2 changed nothing. So "it" in task 3 gives the card of task 1. The first version of this rule gave only task 2.

**What enters the packet.** The tasks with the best regions get their card. The best regions enter word for word, each with its task number, its request number and its call.

- ATLAS fills the budget in rank order. A region that does not fit stays out as a whole. ATLAS does not cut it.
- A region or a card can enter during a task. It does not leave before the task ends. This keeps the start of the prompt stable.
  [LIT] One study measured the cost of an unstable prompt: repeated masking changed a saving of 33 % of the prompt into 6 times more prompt tokens without a cache hit (arXiv:2610.34763).
- Each selection goes into the request record, with the input that caused it.

**Layer 3: recall on a miss.** After each output of the model, `relevance` reads the names in the output: paths, identifiers and commands.
A miss is a name that has a row in the state table or an item in the index, while the packet of this request held no fact about it.

- ATLAS records each miss. The row and the best item for the name enter the packet of the next request.
- GATED: if the output is a write that contradicts a row, ATLAS makes one repair call in the same request, with the row. Example: the output defines `slugify` again in `cli.py`, and the row says that `text.py` defines it.
- [INFERENCE] A miss of layer 2 then costs one request, not the task. C1 counts the recall with layer 3 and without it.
- **The limit of layer 3.** It finds a miss only if the model writes the name. The model can write a name from the words of the user, or as a guess.
  If the model does not write the name, the last protection is the client: the model reads the file again or runs the search again. That costs requests.

**A session rule as a gate.** GATED. A rule with one of two fixed forms becomes a check on each tool call: "never change or delete a path", "never run a command".
On a hit, ATLAS makes one repair call that quotes the rule. If the model keeps the call, ATLAS delivers it, and the permission question of the client is the last control (rule 6 of Part 3, section 3.1).
So the session rules do not depend only on the attention of the model.

**The methods that this part does not use.**

| Method | Decision | Reason |
|---|---|---|
| Tree search with backpropagation (MCTS) | Not used | A tree search needs a judge for each node. In the literature the judge is a model call (arXiv:2604.10734, arXiv:2602.04248). A tree search has value when the space is too large to score in full. A session has some thousands of items, and ATLAS scores each one in about 2 ms. |
| Learning from outcomes | LATER, as a count | The request record keeps, for each item in a packet, if a later request used it. This count can change the rank later. Release 4.0 trains nothing. |
| A deterministic neuro-symbolic index | The symbolic half is this method | The typed fields, the state table and the graph step are the symbolic half. The neural half is an embedding model. See the next row. |
| An embedding model, or a vector database | Not in 4.0 | [LIT] On conversation memory, BM25 is a strong baseline, and a dense search was 8.0 points below BM25 on adversarial questions. A fusion of the two gained 8.8 to 17.2 points on LoCoMo (arXiv:2606.04194). So the gain of embeddings is real where the text has paraphrases. [INFERENCE] In a coding session, most links are exact names. C1 has a reference arm with static embeddings: a table of word vectors on the CPU, with no model server. Embeddings enter only if C1 shows paraphrase misses above its limit. |
| Personalized PageRank on the graph (Aider repo map, HippoRAG) | LATER | One graph step is the plain form. C1 counts the misses that need two steps or more. [LIT] HippoRAG needs a model to build its graph. Here the transcript gives the graph without a model. |
| The Geometric Lens as the source of embeddings | Not used | Part 4, section 4.1. |
| A summary of old turns by a model | Not used | Rule R2. [LIT] Rule-built condensers kept 100 % of task completion. Model-built condensers kept 93 to 98 % (arXiv:2605.18854). Masking was equal to a model-made summary (arXiv:2508.21433). |

## 3b.7 The request packet

This order replaces the order of Part 3, section 3.7. The most stable part is first, so that the engine can reuse its prompt cache.

| # | Part | Layer | Changes when |
|---|---|---|---|
| 1 | System text and tool view | | Never in a session. |
| 2 | Session rules | 1 | The user gives a new rule. |
| 3 | Session map: each user message, word for word | 1 | A new task starts. |
| 4 | Selected cards and regions: earlier tasks, and old requests of the current task | 2 and 3 | A region enters. |
| 5 | The request of the current task, word for word | 1 | A new task starts. |
| 6 | State table and task ledger: files, writes, commands, failures, obligations | 1 | Each request. New entries go to the end. |
| 7 | File content: the file copies of the working set (3b.5) | 1 | A read or a write. |
| 8 | Turn scope: the last K requests, word for word | | Each request. |

**The cap.** The owner's direction of 2026-11-11: ATLAS sends less than 8,096 tokens of context in most cases.
Parts 2 to 8 together thus have one cap of 8,096 tokens. The cap is a field of the model profile.
Part 1 is the text of the client, and the cap does not count it.
[MEASURED] In the pilot, the first work request of the example client had 8,680 prompt tokens: its system text and its tool definitions (Part 5, section 5.3).
OPEN: P0-1 records the size for each client.
[INFERENCE] With a window of 32,768 tokens, Part 1 and the cap together leave about 16,000 tokens for the reply of the model.

**The prompt cache.** The owner's concern of 2026-11-11: with a small window, the model must not evaluate about 10,000 tokens again in each request.

1. A client sends its system text and its tool definitions in each request. Chat Completions keeps no state between two requests.
2. The engine keeps the evaluated prompt of the last request of a slot. It evaluates only the tokens after the first changed byte.
   [MEASURED] In the pilot, later requests reused 8,683 of 9,037 and 9,040 of 9,087 prompt tokens.
3. Part 1 thus costs its time one time in a session, if its bytes do not change. ATLAS does not put Part 1 in a store, and does not move it.
   The tool view of ATLAS (Part 3, section 3.8) must give the same bytes for the same tool definitions.
4. The same rule applies to parts 2 to 8: the engine evaluates each token after the first change again.

[MEASURED] A replay on a CPU, 92 outputs of the stored sessions (`research/10-cap-and-controls.md`, section 5).
"Tokens to evaluate" are the tokens of parts 2 to 8 after the first change.

| Layout of parts 2 to 8 | Names found | Edit anchors found | Tokens to evaluate in a request: median | 90th percentile | Largest |
|---|---|---|---|---|---|
| The transcript of the client, with no packet of ATLAS | — | — | 354 | 4,818 | 35,586 |
| The packet, built new in each request, in the order of the table above | 98.0 % | 36 of 38 | 4,814 | 7,755 | 8,062 |
| Append: new lines go to the end. A new build at the cap, down to 75 % of the cap. | 96.9 % | 34 of 38 | 374 | 6,067 | 6,073 |
| Append, with a new build down to 60 % of the cap | 95.3 % | 34 of 38 | 460 | 4,850 | 4,858 |
| Append, with a new build down to 50 % of the cap | 94.9 % | 30 of 38 | 555 | 4,037 | 4,049 |

What the numbers show:

- The packet that is built new in each request has the best recall, and it uses the cache badly. The engine evaluates about 4,800 tokens in a median request. The transcript needs 354.
- The append layout has the cache cost of the transcript in a median request. Its recall is lower by 1 to 3 points. This append layout is a first version: it adds lines, not regions.
- No measured layout has the recall of 98.0 % and the cache cost of the transcript. The layout of parts 2 to 8 is OPEN. Experiment P0-6 measures the layouts on the reference GPU (Part 5).
- The transcript has no upper limit. [MEASURED] Its largest step was 35,586 tokens, more than one window. The cap removes that case.

**The decision needs one number:** the prompt tokens that the reference GPU evaluates in one second. With it, 4,800 tokens become seconds.
The pilot booking measures it. Then the decision rule of P0-6 selects the layout (Part 5).
**The lower recall of the append layout, and a mixed layout.** The owner's concern of 2026-11-11: the append layout found 96.9 %, not 98.0 %.
[MEASURED] A second probe on the same 92 outputs (`research/10-cap-and-controls.md`, section 7).

- The difference is 6 names in 2 outputs, and 2 edit anchors. 5 of the 6 names are in one output.
- The cause is the smaller budget after a new build, not the growth. A packet that is built new at 75 % of the cap finds 96.7 %.
- A mixed layout keeps more: the user messages, the old regions and the file copies only grow. The state table and the last requests are the end of the packet, and they are built new in each request.

| Layout of parts 2 to 8 | Names found | Edit anchors found | Tokens to evaluate in a request: median | 90th percentile | Largest |
|---|---|---|---|---|---|
| Mixed, with an end of 2,000 tokens | 97.8 % | 35 of 38 | 1,273 | 6,069 | 8,061 |
| Mixed, with an end of 1,000 tokens | 97.3 % | 35 of 38 | 1,197 | 6,064 | 7,852 |

- The mixed layout is 0.2 points (about 1 name) below the packet that is built new. Its median cache cost is about one quarter.
- The 90th percentile stays near 6,000 tokens, because about 20 of the 92 outputs need a new build at the cap.
- The names that stay lost are in results that do not fit the cap. The lever for them is layer 3: the model reads the text again. C1, step 2 measures it with a model.
- Each number is a fit to the same 9 sessions, in tokens, not in seconds.

The mixed layout with an end of 2,000 tokens is the start value for P0-6.

**The cold start of a session.** The first request of a session has no cache. The engine evaluates Part 1 and the packet completely.

1. One session uses one slot. A side call uses the other slot. [MEASURED] With one slot, the title call left 0 of 8,680 tokens for reuse.
2. The tool view makes Part 1 smaller. [MEASURED] In experiment E2 it made 1,698 characters from 14,042 characters of tool definitions.
3. GATED: a saved start. llama.cpp can write the state of a slot to a file and read it again (`--slot-save-path`; the 3.x image sets the flag).
   ATLAS saves the state after the first evaluation of Part 1. The name of the file is the hash of the bytes of Part 1.
   A new session with the same Part 1 reads the file. It does not evaluate Part 1 again.
   OPEN: the size of the file and the read time. The pilot booking measures both against the evaluation time.
4. The request record holds the time to the first token and the reused tokens of each request (Part 3, section 3.13).

**The room inside the cap**, in this order. Each number is a start value from the replay, and a field of the model profile. Experiment P0-4 sets K and each number from recorded runs.

1. The user messages: the request of the task (2,000 tokens at most), then each earlier message (400 tokens at most).
   When the earlier messages are above 1,500 tokens together, an old message becomes its first 15 words.
2. The state table, with the work state ([Part 3a](3a-turn-flow.md), section 3a.5): 750 tokens at most.
3. The last 4 requests: 1,000 tokens for the newest result, 500 for each other result, 2,500 together.
   A read or a write of a file of the working set is one line, because the file copy holds its text.
4. The file copies of the working set: the room that is left, minus 500 tokens for old regions.
   The regions that the last 6 calls touched come first (the path prior). The rank of 3b.6 gives the order of the other regions.
5. Old regions, in the order of the rank of 3b.6: the room that is left.

OPEN: a request above 2,000 tokens. The prototype cuts it to its start and its end. The product can let such a packet be larger than the cap instead.
Experiment C1 counts these requests (Part 5). The factory decides the rule with that count, when it builds the request packet in Phase 2.

[MEASURED] The capped replay, on the same sessions as the first replay (`research/10-cap-and-controls.md`). Each size is an estimate at 4 characters for each token.

| Method | Names found | Outputs with each name | Median packet | Largest packet | Packets at or below 8,096 tokens |
|---|---|---|---|---|---|
| First method, no cap | 99.1 % | 91 of 92 | 6,698 | 22,001 | 53 of 92 |
| Cap, regions of 40 lines | 96.0 % | 87 of 92 | 6,247 | 8,095 | 92 of 92 |
| Cap, the path prior, regions of 20 lines (the method of this section) | 98.0 % | 86 of 92 | 6,068 | 8,095 | 92 of 92 |
| The same with a cap of 12,000 tokens | 98.7 % | 88 of 92 | | 11,999 | 55 of 92 |

- **The packet does not grow with the session.** In the longest session, the full transcript had 30,338 tokens at request 85. The capped packet reached the cap near request 47 and stayed there.
- **The cap costs about 1 point of names.** 8 of the 9 missed names were in one large tool result: a web page of 12,800 tokens, a saved result, a search result.
  Such a result does not fit the packet. For such a name, the model reads the text again (layer 3). In the replay, 6 of 92 outputs had such a miss.
- **More room does not close the gap.** Caps of 12,000 and 16,000 tokens both found 98.7 %. So more content cannot give a number above 99.1 % on these data.
  The remaining lever is layer 3. Only a run with a model can measure it (C1, step 2).
- **Three additions gave no gain:** a map of the names of each known file (0.0 points), the path prior alone (+0.2 points), more room for cut results (−1.3 points).
  The regions of 20 lines gave +1.8 points. The method thus has no map of names.
- **The build time of one packet:** median 12 ms, largest 47 ms. This is a Python prototype that builds each index again for each packet.
  [INFERENCE] The Go index is built one time for a session, so the product is not slower. The model call of a request takes seconds.
- [MEASURED] In the first method, half of each budget found 94 % of the names, and one quarter found 88 %. So the room of each part is a real control.
- Each number is a fit to 5 sessions of one user. The test is a replay on new sessions with no change of the method (3b.10).

**A search over the paths of the task (MCTS).** The owner asked on 2026-11-11: can a tree search select better context from the probable paths of the task?
The idea is correct: the next need of a turn follows the path that the task took. The method uses the path in two places, with no search.
The file copies of the working set are the files of the path. The path prior puts the regions that the last calls touched first.
[MEASURED] The path prior added 0.2 points only, because the working set already follows the path.
[INFERENCE] A tree search needs a simulator of the next steps and a value for each node. Here, both are the model, so each node costs one model call.
That breaks the limit on the build time. A table of path probabilities, learned from many recorded sessions, needs no model call.
It is LATER.

**The next-step hint.** The owner asked on 2026-11-11 for the path search as a part of the packet: a line that tells the model the probable next step, so that the model reasons less.
[MEASURED] A first test on a CPU: a table of counts ("which tool follows the last two tools") from 8 sessions tells the next tool of the ninth session.
On 131 steps, the table was correct in 19.8 % of the steps. The answer "the most frequent tool" was correct in 22.9 % (`research/10-cap-and-controls.md`, section 6).
On this small set, the table is thus not better than no table. A wrong hint in the prompt can send the model the wrong way.
[MEASURED] A second test (`research/10-cap-and-controls.md`, section 8). The table tells the kind of the next step: run, change, look or web.
Its state is the last two steps and one fact: a file changed after the last run.
On 141 steps, a table from the other sessions was correct in 30.5 %. The answer "the most frequent kind" was correct in 23.4 %.
A table that learns from the earlier steps of the same session was correct in 53.9 %.
When that table gave a hint only if it was 70 % sure, it gave a hint in 84 of the 141 steps, and 65.5 % of those hints were correct.
The path of the session itself is thus the best source, as the owner proposed. The data are the limit: 5 sessions have tool steps, and one session has 85 of the 141 steps.

How the hint gets better, in this order:

1. More recorded sessions. The pilot and Phase 0 record each step with its result. A replay of the table on them needs no GPU. These sessions only test the table. The fit uses no run of a benchmark task (the owner's rule; Part 3c, section 3c.9).
2. One table for each session, which starts from the table of all sessions and learns from each step of the session.
3. Weights from the outcome: a step on a path that ended in a delivered task counts more. This is the back-propagation part of the owner's idea. It needs sessions with a known outcome.
4. A state with the result of the last step: the kind of the error, and the gate that failed. The 9 sessions have only 2 failed steps.
5. A hint only when the table is sure. No hint is better than a wrong hint.

A search with one model call for each node stays out (the paragraph above).
The hint is GATED, with an entry rule on held-out sessions: 70 % of the given hints are correct, and 40 % or more of the steps get a hint (start values).
The replay for the entry rule is a part of Phase 0 (Part 8, item 0.5). Only after it does the hint get a live arm against the work state alone.
The measure of that arm is delivered tasks, and thinking tokens for each turn.
The work state ([Part 3a](3a-turn-flow.md), section 3a.5) is the part of this idea that release 4.0 has now: facts about the path so far, with no instruction. It is GATED.

**Levels.** Level 1 (masking) is not changed: it keeps each user message and the last K tool results.
The request packet is the compiled prompt of Level 2. It is GATED, and falsifier F1 of Part 5 still applies to it.
The session scope has its own switch, and experiment C1 is its test.

**What the session store holds for this.** ATLAS derives the index and the state table from the transcript on each request.
The store holds a copy of each item and the list of the selected items. After the client compacts the session, the store has the only copy.

## 3b.8 Relatedness as a check of the direction

The owner's rule: a turn that has no relation to the task and to the session is probably not a good direction.
ATLAS uses the same index as the selection of 3b.6, so this check needs no new data and no model.

**The working set** of a turn is the set of names from: the current request, the task ledger, the state table rows in the packet, the selected cards, and each path that appeared in a tool result of this task.

**The class of a target.** Each tool call has targets: a path, or the words of a command.

| Class | Meaning |
|---|---|
| In task | The request or the task ledger holds the target. |
| In session | A selected card or a row of the state table holds the target. |
| Discovered | A tool result of this task showed the target, for example a file list. |
| New | None of the above. |

**Uses.** Part 3a, section 3a.4 has the rules.

- ATLAS records for each candidate if its targets are all `new`. This record does not change the order of the candidates (Part 3a, section 3a.4, rule 4). ATLAS never removes a candidate for this reason.
- Three requests in sequence with only `new` targets are one drift event. ATLAS records each drift event.
- A corrective line after a drift event is GATED. It needs the result of experiment R1 first.

**The limit.** A `new` target is not an error. A task can need a new file. The first request in an unknown project has only `new` targets.
So relatedness is a signal for the rank and for the record. It never refuses a reply (rule 6 of Part 3, section 3.1).

**The Geometric Lens has no job here.** Relatedness is a fact of the index: the target is in the working set, or it is not.
A similarity from hidden states would cost one pass of the main model for each comparison, and it would give a weaker signal (Part 4, section 4.1).

## 3b.9 What the literature shows, and what it does not show

| Finding | Source | Effect on the design |
|---|---|---|
| A long input decreases the quality of small models. | NoLiMa (Part 3, section 3.7) | The session scope has a fixed budget. |
| A model that reads the full history of many sessions loses 30 to 60 % against a model that gets only the necessary parts. | LongMemEval, ICLR 2025 | Select. Do not send the full session. |
| A summary of history as facts loses information. One round of the conversation is a better unit than a full session. | LongMemEval | The item is one request, word for word. |
| With perfect selection, a model still makes errors when it uses the selected items. | LongMemEval | Selection is necessary, and it is not sufficient. C1 has an arm with perfect selection. |
| Small models (Mistral 7B) were not reliably worse with earlier turns that had no relation. Text between a document and its question made them worse. | MT-Eval, arXiv:2401.16745 | The map can keep the short messages of other tasks. The packet keeps file content and the last requests next to each other. |
| In conversations with mixed topics, the largest loss is in instruction following. | arXiv:2603.01423 | Each user message stays word for word. A session rule can become a gate. |
| A search with rules only, without a model and without an index service, found 98.6 % of the necessary evidence in conversations. Without a good rank, only 22.5 % of it stayed inside the token budget. | SmartSearch, arXiv:2603.15599 (abstract only) | The search is not the hard part. The rank at the budget is. So layer 1 takes the most important facts out of the rank, and C1 measures the recall at the budget. SmartSearch uses a learned ranker for this step. This plan does not, and C1 tells if that is sufficient. |
| A coding agent needs the newest state of the work, not the most similar text. Stale evidence caused wrong actions. Gains of 4 to 21 points against masking, with one large hosted model. | MemTrace, arXiv:2610.04838 | The state table, and the mark for superseded items. The gain numbers do not transfer to a small local model. |
| Blocks with a type and an address, and an archive without loss, let an agent manage long work. | VISTA, arXiv:2606.30005 | Items stay word for word in the index. The packet holds regions with their task and request numbers. |
| A code map from syntax tags and a graph rank needs no model and no embeddings. | Aider repo map (descriptions by other parties; the author did not read the source) | Prior art for the typed fields and the graph step. |

**What no source shows.** [LIT] No source tests context selection across tasks for a coding agent with a small local model.
Each number above is from dialogue tests or from large models. So the method is a hypothesis of this plan, and experiment C1 tests it.
[INFERENCE] "Near 100 %" is the target of the method, not a result. Layer 1 has 100 % by construction inside its budget. For layers 2 and 3, only C1 can give the number.

## 3b.10 The tests

[Part 5](5-experiments.md), section 5.7 has the two experiments.

- **C1** tests the method layer by layer: first as a replay on a CPU, then as one mechanism test on session scripts.
  The first replay ran on 2026-11-11. [Research note 9](research/09-context-recall-replay.md) has the label, each arm, each number, the four changes and the limits.
  The capped replay ran on the same day, on the same sessions: 98.0 % of the names, with each packet at or below 8,096 tokens ([research note 10](research/10-cap-and-controls.md)).
- **R1** tests relatedness: a replay on the recorded runs of Phase 0, on a CPU.

A session script is a task of the benchmark with 3 to 5 user messages in one session ([Part 7](7-benchmark.md), section 7.5).

## 3b.11 What stays open

- The replay measured 5 short sessions of one user, and the author fitted the method to them. A replay on new sessions, with no change of the method, is the next test. The label counts names only.
- No test shows what a model does with the packet. A name in the packet is necessary. It is not sufficient (LongMemEval, 3b.9). C1, step 2 is that test.
- A link by paraphrase with no shared name and no reference word, for example "the helper for URLs" for `slugify`. The session map shows the request of task 1, and layer 3 corrects the miss after the first output. C1 counts these cases.
- A correction of the user ("no, use snake case") starts a new task by the rule of 3b.4. The reference rule and the turn scope then carry the context. No test confirmed that this is sufficient.
- The state table knows only what the transcript shows. A change of a file outside the session is not visible. The mark "can be old" is the only protection.
- The names that a write defines come from a pattern for each language. OPEN: which languages release 4.0 covers. The factory decides the list in Phase 2, from the languages of the benchmark tasks. A language without a pattern has the text match only.
- A final reply without a tool call has no targets. Release 4.0 gives it no relatedness class.
- The store of the owner also has sessions of a Qwen3 14B model on his own server. The owner's reply of 2026-11-11: do not replay them. The author did not read them.
  Each stored session of the personal model is already in the fit. So the test replay waits for new sessions of the personal model, or for the Phase 0 sessions.
- The cap does not count part 1 of the packet, and no test measured part 1. The replay estimates each size at 4 characters for each token; no tokenizer ran.
