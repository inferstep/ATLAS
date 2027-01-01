# The ledger of a session

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the ledger left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/compiled-prompt`. The [compiled prompt](compiled-prompt.md) was its only user.

The ledger is a list of the facts of a session that the client messages show (Part 3, section 3.6, and Part 3b, section 3b.5).
The Go package is [`services/proxy/internal/ledger`](https://github.com/inferstep/ATLAS/blob/research/4.0/compiled-prompt/services/proxy/internal/ledger/ledger.go).

**Only the [compiled prompt](compiled-prompt.md) uses the ledger, and its switch `CompiledPrompt` is off.** So the ledger changes nothing for a user.
A later paired measurement decides if the two stay.

## What the ledger does

One function, `Read`, gets the client messages, the tool map of the client profile and the texts that the client writes itself.
It gives the ledger as plain data. It calls no model, opens no file and writes no log line.
It keeps nothing between two requests: each request gives its ledger again from its own messages.

The names of the client tools come only from the tool map. The code of the package has no tool name.

## The fields

Each entry has its task number, its request number and the index of the message that shows it. The file copies have only the path and the text.

| Field | Content |
| --- | --- |
| User messages | Each typed message, word for word. When a part of a message is not text, the entry has the JSON of the content. |
| Files | Each path with a successful read, write or edit, its newest action, the mark "can be old", and a sign that a write or an edit changed the file at any time. |
| Commands | Each shell command with a result: its text, the exit line that the client shows, and the mark that a write or an edit came later. |
| Open failures | The newest run of a command, when the client shows an error for it. The entry has the command and the error text. |
| Obligations | Each file that a user message names, and each user message that asks for a test. The entry has a status and the message that shows it. |
| File copies | The known text of each file. It is the result of the present function `candidates.KnownText`. |
| Tasks | One entry for each typed message: the files that a tool wrote or edited, the files that a tool only read, the message of the newest change, and the final reply. |

## The rules

1. **User message.** A user row is typed when the client did not write it. The client profile and the rules for a compaction name the texts of the client.
2. **File.** The newest successful action wins. A failed read, write or edit changes nothing.
   The newest action does not always end the mark "can be old". Only the full text of a file ends the mark while the ledger keeps a copy of it.
3. **Can be old.** A later shell command that can change files sets the mark on each file. Only commands that read, and runs of a test runner, set no mark.
   A tool that can change files and has no rule here also sets the mark. A write or an edit sets it on another form of the same path.
   Only the full text of a file ends the mark while the ledger keeps a copy of it: a complete read, or a write with the full content.
   A read of a part of the file and an edit keep the mark.
4. **File copy.** A copy goes away after a command that can change files. There is one exception: `KnownText` keeps the copies after the run of a program,
   such as `python3 -m shop.report`. That program can write an output file again. The file then has the mark, so **a copy of a file with the mark can be old**.
   A copy that an edit makes from an old copy is also old. It has the mark while the ledger keeps that copy.
5. **Command.** The entry shows an exit line only when the result has one. The absence of an exit line says nothing about the result.
6. **Open failure.** A run fails when the result has an exit line that is not zero, or when the result is an error object of the client.
   The next run of exactly the same command text replaces the entry, or closes it when that run shows no error.
7. **Error text.** It is word for word. Its limit is 2,000 characters. A longer result keeps its end, because the end has the summary and the exit line. The entry then has the mark "cut".
8. **Obligation.** Only results after the user message count. There are three states:
   - "no change shown": no write or edit of the named file;
   - "not verified": no test command after the newest write or edit;
   - "test command ran": a test command ran at least one test after the newest write or edit.

   A later edit sets the obligation back to "not verified". A test request has no file, so each write or edit sets it back.
9. **No claim.** No field says that a test passed or that the work is correct.
10. **Unknown form.** A result with no known form adds no file. After a write or an edit with such a result, the older facts about that file are old.
   A call with arguments that are not readable adds no fact. When the tool can change files, all files get the mark "can be old".
11. **Files of a task.** Only successful calls of that task count. The file with the newest use is the last one. A file that the task wrote or edited is not in the list of the files that it only read.
   A later task does not change this entry. A change by a shell command is not in it.
12. **Final reply.** It is the last text of the model in the task, word for word, when that message has no tool call. It is a statement of the model and not a fact about the work.
13. **Sentence that can be a rule.** `MarkedSentences` gives each sentence of a user message that has one of these words:
   always, never, from now on, do not, don't, each time, every time. Only the [task cards and session rules](session-scope.md) use it.

## The limits

- **Another command does not close a failure.** After a failed `pytest`, a good run of `python3 -m pytest` leaves the failure open.
  The development runs show this often. The compiled prompt must not call an open failure "the present state of the work".
- A hidden exit status gives no failure, for example a test before a pipe. A failed edit is in no list.
- "Test command ran" does not tell which file the test covers, and it does not tell the result of the test.
- A file that only a shell command wrote keeps "no change shown". A shell command that can change a file does not set an obligation back.
- The file names come from a fixed list of endings. A file with no listed ending, such as `Makefile`, is not an obligation. A name such as Node.js is one.
- A user can ask for a test in words that the rule does not know. The ledger then has no test request.
- A read of a folder gives an entry in the list of files.
- **After a compaction, the ledger has only the messages that the client still sends.** It takes nothing from the checkpoint row.
  The session store already keeps the original request for the compaction.
- Two calls with the same identifier give no fact.

## The replay on stored records

The rules of this section and the code were committed before the first replay.

**What the build saw before this commit.** The build made the rules on the 48 bare runs of the [v4 calibration](development-split-v4-calibration.md).
A trial of the replay on these runs read 1,212 requests. It had no panic, no changed user message and no different copy in 42 comparisons.
Four comparisons differed at first, only in the last newline of the file. The client does not show this newline in a read, so the comparison now ignores it.
A trial of the second reader on 30 statements gave 28 correct and 2 wrong: two file copies had no sign that a program ran after them.
That led to one repair before this commit: the run of a program now sets the mark "can be old". After it, 5 of the 42 comparisons are copies with the mark.
Of the 216 runs below, the build saw only the form of the records: counts of the rows, the tools, the exit lines and the error objects.

**Records.** The replay reads the 216 runs of the replay of the [evidence chain](evidence-chain.md). They are private and stay on the development server.
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
The replay calls no model. It leaves out the requests for a title and counts them.

**Counts.** `TestLedgerReplay` prints these counts, and no text of a record:

| Count | Rule |
| --- | --- |
| Requests read, ledgers made, panics | One ledger for each client request that is not a request for a title. |
| User messages missing or changed | A second, plain rule finds the typed messages: a user row that starts with no text of the client. The ledger must have the same texts in the same order. |
| Wrong file copies | Each new result that shows a complete file is compared with the copy from the messages before it. A copy with no mark must be equal. The comparison ignores one newline at the end. |
| Copies with the mark | The same comparison for a copy with the mark "can be old". A difference is no error here, because the mark tells it. |

**The second reader.** Model sessions compare 100 statements of the ledger with the messages. They get the conditions in words. They do not see the code of the rules.
Each session gives "correct", "wrong" or "unclear" for each statement, with a reason.

| Kind of statement | Statements in the sample |
| --- | ---: |
| User message | 10 |
| File | 20 |
| Command | 15 |
| Open failure | 15 |
| Named file | 20 |
| Test request | 10 |
| File copy | 10 |

The order in each kind is the SHA-256 digest of `446:<run>:<request number>:<kind>:<entry number>`, and the sample takes the first ones.
The case files leave out the middle of long texts that the statement does not use.

**Stop rule.** One of these stops the part: a missing or changed user message, a wrong file copy, a wrong statement or a panic.
After a repair, the full replay runs again, and the reader gets the next 100 statements in the same order. This page keeps the first result too.
An "unclear" statement does not stop the part. This page gives its reason.

### The first replay: stopped

The first replay ran on 2026-12-22 on the code of commit `e4ab1629`. It took 34 seconds.

| Count | Result |
| --- | ---: |
| Runs | 216 |
| Requests for a title, left out | 216 |
| Requests read | 4,105 |
| Ledgers made | 4,105 |
| Panics | 0 |
| User messages | 4,423 |
| User messages missing or changed | 0 |
| File copies compared, with no mark | 102 |
| **Of these, different** | **5** |
| File copies compared, with the mark "can be old" | 48 |
| Of these, different | 3 |

**The five differences stopped the part.** The second reader got no statement of this replay.

**The cause is in the comparison, not in the ledger.** In all five cases the copy was equal to the text of the next read, character for character.
A copy that starts from a read has no last newline of the file, because the client does not show it. A copy that starts from a write has it.
The comparison removed one newline from each copy, so it removed one too many from a copy that starts from a read.

**The repair.** A copy is now equal when it is the same as the text of the read, with or without one newline at the end of the copy.
The code of the ledger did not change. The replay runs again in full, and the reader gets statements 101 to 200.

### The second replay: stopped

The second replay ran on 2026-12-22 on the code of commit `df4a1452`. The counts of the runs, the requests, the ledgers and the messages were the same.
There was no panic, no missing or changed user message, and no difference in the 102 copies with no mark.
In the 48 copies with the mark, 2 were different. In both, a program had written the file again, as the mark tells.

Four model sessions compared statements 101 to 200 with the messages: 99 correct, 0 wrong and 1 unclear.

**The unclear statement showed a defect, so the build counted it as wrong.** In a summary request, the client can send the whole conversation as one user row.
The ledger took this row as a typed message, and it took file names from it. The 216 runs have 6 such requests.
The count of the user messages did not find this, because its plain rule had the same gap.

**The repair.** In a request that ends with a summary prompt, a user row that starts with an entry marker of the client profile is now a row of the client.
A new unit test failed before the repair and passes after it. The plain rule of the replay has the same new condition.
The build then looked at the start of each different user row of the 216 runs, 70 in all. It found no other row of the client that the profile does not name.
The replay runs again in full, and the reader gets statements 201 to 300. The conditions of the reader now also name this row.

### The third replay: passed

The third replay ran on 2026-12-22 on the code of commit `ecff3c69`. It took 27 seconds.

| Count | Result |
| --- | ---: |
| Requests read | 4,105 |
| Ledgers made | 4,105 |
| Panics | 0 |
| User messages | 4,417 |
| User messages missing or changed | 0 |
| File copies compared, with no mark | 102 |
| Of these, different | 0 |
| File copies compared, with the mark "can be old" | 48 |
| Of these, different | 2 |

The number of user messages is 6 smaller than before. These are the 6 rows of the repair.

Four new model sessions compared statements 201 to 300 with the messages: **100 correct, 0 wrong and 0 unclear.**
The sample had each kind of statement, in the numbers of the table above.

**What this result does not show.** The replay tests the facts, not a gain. No request used the ledger at that time.
The readers compared long texts by eye. The build knew the two earlier results on the same runs, so these runs are not new for a later rule of the ledger.

### The repair of the mark "can be old": 2026-12-22

**The cause.** Each successful read, write or edit replaced the file entry, and the replacement had no mark.
A read of a part of a file does not give a new copy, so the old copy stayed but lost its mark.
An edit makes its copy from the old text, so that copy was also old but had no mark.
This broke the rule that only a copy with the mark can be old.

**The repair.** The rule for a complete read is now in one place, `candidates.CompleteText`.
The ledger keeps the mark while it keeps an old copy and the action does not show the full text of the file.
A complete read and a write with the full content end the mark. A read of a part and an edit keep it.
The test `TestOnlyTheFullTextOfAFileEndsTheMark` shows the four cases. The first two cases failed before the repair.

**The replay with the repair.** It ran on 2026-12-22 on the 216 stored runs.

| Count | Result |
| --- | ---: |
| Requests read | 4,105 |
| Ledgers made | 4,105 |
| Panics | 0 |
| User messages | 4,417 |
| User messages missing or changed | 0 |
| File copies compared, with no mark | 102 |
| Of these, different | 0 |
| File copies compared, with the mark "can be old" | 48 |
| Of these, different | 2 |

**The comparison without and with the repair.** Each run wrote 53,430 statements. Four statements differ: 2 file entries and 2 file copy entries.
In each one, only the mark "can be old" differs. No other field of a statement differs.

**Why the second reader did not run again.** Only four statements change, and only in their mark.
The change is exact and confined to that mark, so a new sample of statements would test no new rule.
The earlier results above stay on this page.
