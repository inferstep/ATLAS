# Context replay test (experiment C1, step 1)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

The context replay tests the context method on recorded sessions, with no model and no graphics processing unit (GPU).
For each output of the model with a need, each arm builds the packet that ATLAS would send before that output.
A need is a name in a tool call that occurs earlier in the same session.
A name is an identifier of six or more characters with structure, or the base name of a path.
An arm finds a need when the name is in the text of its packet.

The script is `scripts/research/context_replay.py`. The loader and the need rule are in `scripts/research/phase0_recall_events.py`.
[The session supply report](context-replay-session-supply.md) describes the record sets and how to make a fingerprint.

## Registered before the count

No count is made yet.

This part was written before a count of an arm on a record. The count, the labels and the result go below this part, in a later change.
A later change must not change this part. If a rule here is wrong, the later change says so in its own part and gives the two results.

### Decision rule

This is the decision rule of step 1 (Part 5, section 5.7 of the ATLAS 4.0 plan), word for word:

> - Pass: the method finds 97 % or more of the names, 95 % or more of the packets are at or below the cap of 8,096 tokens, and no packet holds a region of a superseded item.
> - The typed match and the graph step: each one is built only if it adds 1 point or more of found names, or finds 1 of 4 or more of the needs with no name.
> - The embeddings arm is a reference only. If it finds 1 of 4 or more of the needs with no name that the method misses, the owner gets a new decision. The owner wants no second model.
> - Below 97 %: the misses decide the change.

How the result reads the rule:

- "The method" is the arm "full method, text match". The pass line reads the row of this arm in the main count.
- "The names" are the needs. The share is the names found divided by the names.
- "The packets" are the packets before an output with a need. The share is the packets at or below the cap divided by the packets.
- "No packet holds a region of a superseded item" reads the first superseded number (see "The two superseded numbers").
- "Adds 1 point or more" compares the share of an arm with the share of the arm "full method, text match", in percentage points.
- "1 of 4 or more of the needs with no name" reads the needs of the three kinds together (see "Label rule").
- "The needs with no name that the method misses" are the needs whose quote is not in the packet of the arm "full method, text match".

### The frozen method

The method is a port of the variant "no map" of the first capped replay (commit `95ffc895`).
The command `--compare` proves that the port and the original scripts give the same packets.

- The cap is 8,096 tokens. One token counts as 4 characters, thus the cap is 32,384 characters.
- The turn scope is the last 4 turns (K = 4).
- One region is 20 lines.
- The path prior is on: the names of the last three calls go into the query, and the regions that the last calls touched come first in a file copy.
- The packet has no name map and no fix round.

The packet has five parts, in this order: the user messages, the state table, the last turns, the file copies of the working set, and the old regions.
The old regions are regions of items older than the last 4 turns. An item of a working file gives no old region. A superseded item gives no old region.
The rank puts the old regions in an order, and the regions enter in that order while they fit the room that is left.

### The six arms

| Arm | Definition |
| --- | --- |
| turn scope | The original arm "recency". Each user message, and the regions of each call of the last 4 turns that match the query best. It has no cap. |
| full method, text match | The frozen method. The order of the old regions is the BM25 text score (a standard score of a text match) of each region for the query. |
| typed match | The frozen method. An old region that defines a name of the query comes before each region that only matches the text. |
| graph step | The frozen method. An old region gets the higher of its own text score and half of the best text score of an item with a link to its item. |
| static embeddings | The frozen method. The order of the old regions is the cosine of the mean word vector of the region and of the query. |
| rank only | The original control. The turn scope and the old regions by text score, with no state table, no file copies and no rule for superseded items. It has no cap. |

The arms "typed match", "graph step" and "static embeddings" change only the order of the old regions.
Each other part of their packet is the same as in the arm "full method, text match".

Typed match: a region defines a name when the name follows one of the words `function`, `def`, `class`, `func`, `const`, `let` or `var`.
A name of the query is a name by the need rule.

Graph step: this is the rule of row 3 of the rank table (Part 3b, section 3b.6): an item with a link to a hit gets half of the score of the hit.
Two items have a link when they have the same path.
They also have a link when one item defines a name of six or more characters and the name is an identifier in the text of the other item.
The item of the hit itself is not its own link.

Static embeddings: the words are the words of the text match (each identifier and its parts, in lower case).
A word that the table does not have is not counted. A region with no word in the table does not enter the packet.
The arm uses the Python standard library only.

### Word vector table

The table is GloVe 6B with 50 dimensions: the file `glove.6B.50d.txt` of the archive `glove.6B.zip`.
It is public, it is plain text, and it has 400,000 words. The repository does not hold it. The command takes its path.

- URL: <https://downloads.cs.stanford.edu/nlp/data/glove.6B.zip>
- SHA-256 of `glove.6B.zip` (862,182,613 bytes): `617afb2fe6cbd085c235baf7a465b96f4112bd7f7ccb2b2cbd649fed9cbcf2fb`
- SHA-256 of `glove.6B.50d.txt` (171,350,079 bytes): `d8f717f8dd4b545cb7f418ef9f3d0c3e6e68a6f48b97d32f8b7aae40cb31f96f`

### The two superseded numbers

An item is superseded when its turn is before the turn of the newest complete copy of the same path. This is the rule of the original scripts.
A complete copy is a write, or a read with no offset and no limit.
The count goes by the item that owns a region, not by equal text.

1. The packets with a region of a superseded item among the regions that the rank selected. The decision rule reads this number.
2. The packets with a region of a superseded item in the last turns. This number is information only.
   A read or a write of a working file is one line in the last turns of the full method, and it does not count.

The frozen method does not give a superseded item to the rank. Thus the first number is 0 by construction for the four arms of the full method.
The arm "turn scope" has no rank of old regions, thus its first number is 0 by definition.
The arm "rank only" has no rule for superseded items. Its first number shows what the rule removes.

### Test set

| Record set | Runs | Fingerprint |
| --- | ---: | --- |
| Full calibration | 60 | `cbaf8dbff3637a105fe977df7b76610e1d784638efeb51e040183ddf1c0a8e58` |
| First C1 collection | 9 | `bf23a0acf3aa78cdce04575d8b4b3a61eb4e41eb549054216759b388b47da32c` |
| Second C1 collection | 3 | `e42110ee4d2f18e303e5ec602f7e2e750c12051d6e5700cc741e8840b286c0e1` |
| Arm comparison, arms A, B and C | 166 | `b172e98971d9e19bc15a14e7c40f2a34d40f1cde43253f305efebd07526bfba4` |

- The main count is the full calibration and the 11 qualifying sessions of the two C1 collections.
- A session qualifies when it has a delivered reply to its third task. Eight sessions of the first collection and three of the second qualify.
  Attempt 9 of the first collection does not qualify, and it is not in a count.
- The 11 qualifying sessions also get their own row.
- The arms A, B and C of the arm comparison are a described subgroup. They are not in the main count and not in the decision.
  Their fingerprint is of the snapshot of 166 runs: the manifest and the request files of arm A, then of arm B, then of arm C.

Before a count, the later change makes the fingerprint of each record folder again and stops if one is different.

### Label rule

The needs with no name come from labels that a person or a session makes by hand.

- The labelled tasks are the 33 tasks of the 11 qualifying sessions, and each task of the first 10 runs of the full calibration in the order of its manifest.
  This rule reads no content of a run. It gives 40 tasks or more.
- For each labelled task, the label session reads the outputs of the model in that task.
  A need with no name is a fact from an earlier event that an output must have, where the output writes no name that points to it.
- A need has one of three kinds. "rule": the user or a file gave a rule that the output must obey.
  "intent": the output must agree with a purpose or a decision of an earlier turn.
  "paraphrase": the output refers in other words to a thing that an earlier event names.
- A task with no such need gets one label of the kind "none".
- Each need gets the number of its source event and one exact quote from that event. The quote is the shortest text that holds the fact.
- An arm finds the need when the packet of the arm before that output holds the quote.
- The label file has one JSON object on each line, with these fields: `records` (the name of the record folder), `run`, `task` (the number of the task in the session, from 1),
  `kind`, and for a need `need_event`, `source_event` and `quote`. An event number is the place of the event in the list of the loader, from 0.
- The script stops when a quote is not in its source event, or when the source event is not before the output.
- The build session makes the labels before it runs a count of an arm.
- A review session labels 10 tasks again, and does not see the first labels:
  the three tasks of the first qualifying session of each C1 collection, and the first task of each of the first four calibration runs of the rule above.
- The result gives the agreement: the tasks where the two labels agree that the task has, or has not, a need with no name,
  and the needs with the same output and the same kind in the two labels.
- The label file and the list of the misses stay private. The result gives the SHA-256 of each.

### Commands

Each command runs from the repository root. `VECTORS` is the path of `glove.6B.50d.txt`. Each other word in capital letters is a private folder or file.

The main count (the table of the arms: names found, names, packets at or below the cap, the two superseded numbers, packets):

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --arms VECTORS CALIBRATION qualifying C1_FIRST C1_SECOND
```

The row of the 11 qualifying sessions:

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --arms VECTORS qualifying C1_FIRST C1_SECOND
```

The subgroup of the arm comparison:

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --arms VECTORS ARM_A ARM_B ARM_C
```

The needs with no name (for each arm: the needs found of each kind, and the needs found that the method misses):

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --labels VECTORS LABEL_FILE CALIBRATION C1_FIRST C1_SECOND
```

The agreement of the two labels:

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --agreement LABEL_FILE SECOND_LABEL_FILE
```

The proof of the port. `ORIGINAL_FOLDER` holds `recall_cap.py`, `recall_replay.py`, `session_index.py` and `load_sessions.py` of commit `95ffc895`.
It prints the packets compared and the differences. The differences must be 0 for each record folder.

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --compare ORIGINAL_FOLDER RECORD_FOLDER
```

The self-check of the script:

```sh
python3 scripts/research/context_replay.py --self-check
```

The text score adds numbers in the order of a Python set. `PYTHONHASHSEED=0` makes that order the same in each run.

### Limits known before the count

- The replay does not show what a model does with a packet. Step 2 of the experiment measures that.
- The 11 qualifying sessions come from a small number of scripts with more than one seed. They are not 11 independent sessions.
- The word vector table is for English text. Many words of code are not in it.
- The arm comparison is a snapshot of 166 runs, made before that run was complete.

## Result of the count

The count is made. The method passes the decision rule on the main count.
A review session made the second labels. The part "The agreement of the two labels" gives the agreement.

### How the count was made

- The script is that of dev commit `d4382857`, with one more command, `--misses`. The change that adds `--misses` changes no function of the method.
- The count ran on the evaluation server with Python 3.9 and `PYTHONHASHSEED=0`.
- Before the count, the build made each of the four fingerprints of the part "Test set" again. Each one was equal to the registered fingerprint.
  The SHA-256 of the word vector table was also equal to the registered one.
- The build made the label file and recorded its SHA-256 before the first run of `--labels`, `--arms` or `--misses`.
  The script refused no label, thus no label was repaired.

### The arms on the main count

This is the output of the registered command of the main count: the full calibration and the 11 qualifying sessions.

sessions: 71

| Arm | names found | names | at or below the cap | superseded, selected by the rank | superseded, in the last turns | packets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| turn scope | 1607 | 1645 | 532 | 0 | 164 | 532 |
| full method, text match | 1629 | 1645 | 532 | 0 | 42 | 532 |
| typed match | 1629 | 1645 | 532 | 0 | 42 | 532 |
| graph step | 1629 | 1645 | 532 | 0 | 42 | 532 |
| static embeddings | 1628 | 1645 | 532 | 0 | 42 | 532 |
| rank only | 1645 | 1645 | 507 | 191 | 164 | 532 |

### The arms on the 11 qualifying sessions

This is the output of the registered command of the 11 qualifying sessions.

sessions: 11

| Arm | names found | names | at or below the cap | superseded, selected by the rank | superseded, in the last turns | packets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| turn scope | 56 | 56 | 45 | 0 | 1 | 45 |
| full method, text match | 56 | 56 | 45 | 0 | 1 | 45 |
| typed match | 56 | 56 | 45 | 0 | 1 | 45 |
| graph step | 56 | 56 | 45 | 0 | 1 | 45 |
| static embeddings | 56 | 56 | 45 | 0 | 1 | 45 |
| rank only | 56 | 56 | 45 | 0 | 1 | 45 |

### The arms on the subgroup of the arm comparison

This is the output of the registered command of the subgroup. The subgroup is not in the decision.

sessions: 166

| Arm | names found | names | at or below the cap | superseded, selected by the rank | superseded, in the last turns | packets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| turn scope | 2681 | 2758 | 959 | 0 | 301 | 959 |
| full method, text match | 2735 | 2758 | 959 | 0 | 76 | 959 |
| typed match | 2735 | 2758 | 959 | 0 | 76 | 959 |
| graph step | 2735 | 2758 | 959 | 0 | 76 | 959 |
| static embeddings | 2735 | 2758 | 959 | 0 | 76 | 959 |
| rank only | 2758 | 2758 | 944 | 340 | 301 | 959 |

### The needs with no name

The build session made the labels by hand, by the registered label rule. It labelled 43 tasks:
the 33 tasks of the 11 qualifying sessions, and the 10 tasks of the first 10 runs of the full calibration. Each of these runs has one task.
The label file has 357 needs and no label of the kind "none".

- SHA-256 of the label file: `78f830d768977e91a2ab7aa98621e34b450da10ba31fb8a6fcbd9152b863f47a`

This is the output of the registered `--labels` command on the label file.

tasks: 43

| Arm | rule: found of 247 | intent: found of 14 | paraphrase: found of 96 | found of the 27 that the full method with the text match misses |
| --- | ---: | ---: | ---: | ---: |
| turn scope | 247 | 14 | 94 | 27 |
| full method, text match | 247 | 14 | 69 | 0 |
| typed match | 247 | 14 | 69 | 0 |
| graph step | 247 | 14 | 69 | 0 |
| static embeddings | 247 | 14 | 69 | 0 |
| rank only | 247 | 14 | 96 | 27 |

The decision rule reads the three kinds together. This table adds the three columns of the kinds for each arm.

| Arm | Needs with no name found | Needs with no name |
| --- | ---: | ---: |
| turn scope | 355 | 357 |
| full method, text match | 330 | 357 |
| typed match | 330 | 357 |
| graph step | 330 | 357 |
| static embeddings | 330 | 357 |
| rank only | 357 | 357 |

How the build session read the label rule:

- "rule": a rule sentence of a user message is a need of each output that writes the thing that the rule governs.
  That thing is an implementation, its tests, or an answer that states the rule. A rule on actions is a need of each output of its task.
- "paraphrase": the output states, in its own form, a fact that an earlier event holds.
  Examples are an answer from a file that was read, a file made from an earlier report, and a summary of a write.
  A summary of a write needs the result line of the write, which says that the write had success. It also needs the written text when it repeats that text.
- "intent": the output repairs or repeats an earlier action after an error. The source is the event with the error.

### The misses of the main count

The command `--misses` lists each name that the packet of the arm "full method, text match" does not hold.
It takes the record arguments of the main count:

```sh
PYTHONHASHSEED=0 python3 scripts/research/context_replay.py --misses CALIBRATION qualifying C1_FIRST C1_SECOND
```

| Number | Value |
| --- | --- |
| Misses (lines of the output) | 16 |
| Names minus names found of the arm "full method, text match" | 16 |
| Sessions with a miss | 5 |
| SHA-256 of the output | `eb83953a5a182d541d0a7eae88eb83b150573944386d8b561bf6c25635ee9c3d` |

The 5 sessions with a miss are sessions of the full calibration. The list stays private.

### The agreement of the two labels

The first review session made the second labels for the 10 registered tasks. It made them before it opened the first label file, the result part or the list of the misses.
This is the output of the registered `--agreement` command on the two label files.

| Number | Value |
| --- | --- |
| Tasks with two labels | 10 |
| Tasks where the two labels agree that the task has, or has not, a need with no name | 10 |
| Needs with the same output and the same kind in the two labels | 33 of 41 |

- SHA-256 of the first label file: `78f830d768977e91a2ab7aa98621e34b450da10ba31fb8a6fcbd9152b863f47a`
- SHA-256 of the second label file: `9e39b4c31236f8bb31515798132df2ecea4173c9e631c89008399f6db94337cb`

### Decision

Each line reads the main count.

| Line of the decision rule | Number | Line | Result |
| --- | --- | --- | --- |
| The method: share of the names found | 1629 of 1645 (99.0 %) | 97 % or more | reached |
| The method: share of the packets at or below the cap | 532 of 532 (100 %) | 95 % or more | reached |
| The method: packets with a region of a superseded item that the rank selected | 0 | 0 | reached |
| Typed match: names found more than the method | 1629 of 1645 against 1629 of 1645 (0.0 points) | 1 point or more | not reached |
| Typed match: needs with no name found | 330 of 357 | 1 of 4 or more | reached, see the next part |
| Graph step: names found more than the method | 1629 of 1645 against 1629 of 1645 (0.0 points) | 1 point or more | not reached |
| Graph step: needs with no name found | 330 of 357 | 1 of 4 or more | reached, see the next part |
| Static embeddings: needs found of the needs with no name that the method misses | 0 of 27 | 1 of 4 or more | not reached |

- Pass or fail: the method passes. It finds 1629 of 1645 names, 532 of 532 packets are at or below the cap, and the first superseded number is 0.
- Typed match: not built. The difference to the arm "full method, text match" is 0.0 percentage points. It finds 330 of 357 needs with no name.
  The next part gives the reason for "not built".
- Graph step: not built. The difference to the arm "full method, text match" is 0.0 percentage points. It finds 330 of 357 needs with no name.
  The next part gives the reason for "not built".
- Static embeddings: the arm finds 0 of the 27 needs with no name that the method misses. No owner decision.
- The share of the names is not below 97 %, thus the last line of the rule does not apply. No rule of the method changes.

### A registered line that does not separate the arms

The registered part reads "1 of 4 or more of the needs with no name" as a share of each need of the three kinds.
This reading cannot tell if the typed match or the graph step adds something.
The two arms change only the order of the old regions, and each other part of their packet is that of the arm "full method, text match".
That arm finds 330 of 357 needs with no name without the typed match and without the graph step.

The two results:

| Reading | Typed match | Graph step | Result for each arm |
| --- | --- | --- | --- |
| As registered: the needs with no name found | 330 of 357 | 330 of 357 | built |
| The needs found of the needs with no name that the method misses | 0 of 27 | 0 of 27 | not built |

The decision above uses the second reading. By the first reading, each change of the order of the old regions is "built", also a change that does nothing.
The registered part stays as it is.

### Limits

What the replay cannot show (Part 5, section 5.7 of the ATLAS 4.0 plan):

- The model of the recorded sessions had the full transcript for each output. The replay does not show what a model does with a packet only.
- A need is a name that the model wrote. Thus the replay cannot test a recall that the model starts after a miss.

What the test set limits:

- The 11 qualifying sessions are not independent: they come from 5 session scripts with more than one seed.
  Each arm finds 56 of 56 names in them, thus they do not separate the arms. Each of the 16 misses is in the full calibration.
- The three arms "typed match", "graph step" and "static embeddings" differ from the method only in the order of the old regions.
  When each old region fits the room, the order changes nothing. The build did not count the packets in which an old region did not fit.
  Thus the equal numbers of these arms do not show that the order has no effect in longer sessions.
- The 43 labelled tasks are short. The build did not label a task of a long session.

What the labels limit:

- One session made the first labels, and it is a model, not a person. A second model session, not a person, made the second labels.
- The two labels agree on 10 of 10 tasks, and on 33 of 41 needs. The build did not examine the needs on which they differ.
- The number of the needs depends on how the label session read the rule. The part "The needs with no name" gives that reading.
- A private helper in the private folder read the 27 needs that the method misses. It is not a registered command.

| The 27 needs with no name that the method misses | Needs |
| --- | ---: |
| The quote is the result line of a write | 26 |
| The quote is the written text of a file | 1 |

Observed:

- The method misses 27 needs with no name, and the arms "turn scope" and "rank only" find each of them.
- For 26 of them, the quote is the result line of a write, and the summary after the write is the output with the need.
- For 1 of them, the quote is the written text of a file, and a later read of that file is between the write and the output.
- The arm "static embeddings" finds 1628 names, and the method finds 1629.
- The second superseded number is 42 for the method and 164 for the arm "turn scope". This number is information only.

Established:

- The frozen method puts one line in the last turns for a read or a write of a working file. The file copy holds the text of the file, not the result of the call.
  Thus the packet does not hold the result line of such a write. This is in the code of the method.

Not explained:

- The build did not test if a model needs the result line of a write when the packet shows the write and the file copy.
  The 26 misses are a need only by the reading of the label session.
- The build did not examine which name the arm "static embeddings" misses, or why.
- The build did not examine the cause of the 16 misses of names.
- The count ran with one Python version. The build did not test if another version gives the same order of a set with `PYTHONHASHSEED=0`.
