# Task cards and session rules

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1188](https://github.com/inferstep/ATLAS/issues/1188).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the switch `SessionScope` left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/session-scope`.

The [compiled prompt](compiled-prompt.md) replaces the old part of a long session with one message, **the packet**.
It has each earlier message of the user, word for word. It does not tell what was done for that message.
This page describes two new parts of the packet (Part 3b, section 3b.5): the task cards and the session rules.

**The switch `SessionScope` is off, and this page claims no gain.** The replay below tests only the form and the facts of a request.
A [later replay with a model](session-scope-replay-results.md) measured harm. Its outcome is NO HARM.

## Words

- The **kept part** is the newest steps that follow the packet in full.
- A **task** is the work after one message that the user typed, until the next typed message.
- The **current task** is the newest one. Each other task is an **earlier task**.
- A **task card** is the note on one earlier task.
- A **session rule** is a sentence of an earlier user message that has a marker word.
- A **carried message** is a user message that the session store carried over a compaction of the client.

## The switch

`SessionScope` acts only when `CompiledPrompt` sends a packet. It is off in the product. The research setting `ATLAS_CONTEXT_METHOD` turns it on with `layer1` or `full`.
With the switch off, the packet has the same bytes as before this change.
With the switch on, a session with no earlier task and no session rule also gets the same bytes.
The switch adds no model call, and the endpoint refuses no request because of it.

## The task cards

Each earlier typed message in the packet has the card of its task directly after it. These messages have no card:

- the message of the current task;
- a message in the kept part;
- a carried message, because the messages of its work are gone;
- a message whose card is left out for the size limit.

Work before the first visible typed message has no card. The packet does not guess.

A card has these rows. It leaves out a row with no content.

| Row | Rule |
| --- | --- |
| Written files | The files that the task wrote or edited with a file tool, from successful calls only. A change by a shell command is not in this row. A later read does not change this row. |
| Files only read | The paths that the task read and did not write or edit. An absolute path that ends with a written relative path is the same file. |
| Commands | One row for each command text, with the exit line of its newest run in that task. The row has a mark when a write or an edit in the same task came later. |
| Open failure | The newest failed command of the task that no later run of the same command, in any task, replaced. It has the end of the error text, at most 1,000 characters. |
| End of the task | "ended with a reply of the model" or "no final reply". |
| Final reply | The last text of the model in the task, word for word. A tool call in the same message or after it removes the reply. With more than 1,600 characters, the card has the first 1,600 and the mark "(cut)". The label says that the model wrote it and that it can be wrong. |

The other rules of a card:

- It has at most 20 written files, 20 read files and 8 commands, the newest ones. A row gives the number of the entries that are left out.
- It holds no text of a file, except a text that the final reply or the error text contains.
- All cards together have at most 6,000 characters. The oldest cards are left out first, as complete cards. The message stays, and one line says that its card is left out.
- A task can go on in the kept part when the newest user message is also there. The card then has the facts of the complete task.

**A card gives no verdict.** Part 3b, section 3b.5 names four end states: completed with evidence, completed without evidence, stopped by the user, and failed.
The messages do not show these states safely. The [reading rules for client facts](client-fact-rules.md) tested the rule for "the test passed" on held-out records.
A wrong verdict in a card is worse than no verdict, because the model can then skip necessary work.
So no card says that a test passed, that the work is correct, that the task is complete, or that the user stopped it.

## The session rules

They are the first section after the introduction of the packet.

- **Marker words:** always, never, from now on, do not, don't, each time, every time. Upper and lower case are equal, and so are the two forms of the apostrophe.
- **Source:** the earlier typed messages in the packet and the earlier carried messages.
  The current request, a row that the client wrote and a checkpoint give no rule.
- **Form:** word for word, the oldest first. When two messages have the same sentence, the section has it one time, at its newest place.
  The sentence rule of the [ledger](ledger.md) splits the text, so the sentence has no full stop at its end.
- **Limits:** the 10 newest sentences, and no sentence above 300 characters. A sentence that is left out stays in its message, which is in the packet.
- **Label:** the text above the sentences says that each one can be for its own task only, and that a newer message can change it.

A marker word does not prove that a sentence is for the complete session. Because of this, the section makes no claim about it.

## Size and fallback

The limits of the packet do not change: at most 16,384 tokens for the complete body, and at most the slot budget of masking.
The new parts can take the place of file copies. The endpoint leaves out the copies with the oldest action first, as before.
When the packet with the new parts and no file copy does not fit, the endpoint sends the packet without the new parts.
The log line of the packet has the number of cards, of cards left out and of rules, and a sign for this fallback. It has no text of the session.

## The replay on stored records

**This section and the rules above were committed before the first replay.**

**Records.** The replay reads the 216 runs of the [replay of the compiled prompt](compiled-prompt.md#the-replay-on-stored-records). They are private and stay on the development server.
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
**The records are not fresh.** The builds of the ledger and of the compiled prompt used the same runs.
Before this commit, a count showed that 194 of 370 long requests have an earlier task. They come from 70 runs and 19 tasks. The count used an estimate of 4 characters for each token.

**Method.** `TestSessionScopeReplay` uses the method and the helpers of the replay of the compiled prompt. It calls no model. The engine image of the release counts the tokens on the processor.
It sends each client request with `CompiledPrompt` on: with `SessionScope` off, with it on, and again with it on.
A second, plain rule reads the packet and the client messages. It does not use the ledger or the compiler.

**Counts that must be 0:**

| Count | Rule |
| --- | --- |
| Panics | Each request gives a body for the engine. |
| User messages missing or changed | The packet has each typed and each carried message word for word, in the same order. |
| Changed system texts, tools or other fields | They are equal in both positions. |
| Tool results without their call | Each tool result has an earlier call with its identifier. |
| Packets above a limit | A second count gives at most 16,384 tokens, and at most the slot budget. |
| Packets lost | The off position sends a packet and the on position does not. |
| Two bodies for the same input | The second request with the switch on gives the same body. |
| Changed bodies with no card and no rule | The body is then equal to the body of the off position. |
| Requests with another number of model calls | The number is equal in both positions. |
| Cards in a wrong place | A card for the current task, for a task in the kept part or for a carried message. |
| Card facts that the messages do not show | A written file, a command or a final reply that the plain rule does not find in the messages of the same task. |
| Open failures with a later run | A later run of the same command exists. |
| Session rules that are not in an earlier message | The sentence is not word for word in an earlier typed or carried message. |
| Earlier tasks with no card and no reason | An earlier typed message in the packet has no card and no line for the size limit, and the packet has the new parts. |

The replay also keeps the other zero counts of the replay of the compiled prompt: copies with the mark "can be old", and kept parts that are not the newest five steps.

**Counts that the page also reports:** the packets, the packets with a card, the runs that they come from, the cards, the cards left out, the cards with no final reply, the cut final replies,
the packets with a rule, the rules, the earlier tasks with no card and their reason, the packets with fewer file copies than in the off position, the file copies lost,
the packets sent without the new parts, the packets whose added parts have more than 8,096 tokens, and the median tokens of the body in both positions.

**The cards that a reader compares.** The replay writes each different card of each run one time to a private file.
The order is: the folder, the number of the run in the folder, the number of the request, the number of the task.
From N cards, the reader takes 20 at equal distances: the cards with the index `floor(i * N / 20)` for i from 0 to 19.
The reader is the build session. It compares each row of the card with the messages of its task, and it counts the cards with a wrong fact.

**Minimum.** The replay is valid only with 100 or more packets with a card. With fewer, the goal is not reached.

**Stop rule.**

1. When a count of the table is not 0, or a card has a wrong fact, the build repairs the cause, adds a test and repeats the full replay. This page reports each replay.
2. After three replays with such a fault, the build stops. The goal is then not reached.

## The results: 2026-12-22

The first replay passed, so there was no second one. It used the code of commit `05173a58`.

| Count | Result |
| --- | ---: |
| Requests read | 4,321 |
| Requests that qualify for a packet | 407 |
| Packets, in both positions of the switch | 393 |
| Requests that are too large for a packet | 14 |
| Runs with a packet | 57 |
| **Packets with a card** (minimum 100) | **108** |
| Runs with a card | 19 |
| Cards | 166 |
| Cards left out for the size | 0 |
| Cards with no final reply | 14 |
| Cut final replies | 0 |
| Packets with a session rule | 85 |
| Session rules | 93 |
| Carried messages, which have no card | 174 |
| Other earlier tasks with no card | 0 |
| Packets with fewer file copies than in the off position | 0 |
| File copies lost | 0 |
| Packets sent without the new parts | 0 |
| Packets whose added parts have more than 8,096 tokens | 1 |
| Median tokens of the body, switch off | 9,289 |
| Median tokens of the body, switch on | 9,595 |
| **Each count that must be 0** | **0** |

**The reader.** The replay wrote 35 cards: each different card of each run, one time. The reader compared 20 of them with the messages of their task. **No card had a wrong fact.**

**What the replay does not show:**

- No model read a card or a rule. The replay says nothing about a gain or about harm.
- The cards come from only 19 of 216 runs, and many runs have the same tasks. The 20 cards that were read include equal cards of different runs.
- No record reached the size limits: no card was left out, no reply was cut, and no packet needed the fallback. Only the unit tests cover these cases.
- A script of the model can write a file that the model then reads. The card names that file as "only read", because the row counts file tools only.
