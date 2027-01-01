# The compiled prompt

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the compiled prompt left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/compiled-prompt`.

The compiled prompt replaces the old part of a long session with one message that ATLAS makes from the [ledger](ledger.md)
(Part 3, sections 3.6 and 3.7, and Part 3b, sections 3b.5 and 3b.7). This page calls that message **the packet**.

**The switch `CompiledPrompt` is off, and this page claims no gain.** The [earlier prototype](../p0-5-first-round.md)
delivered 27 of 72 runs, and the bare engine delivered 29: NO DIFFERENCE. The packet of this page is new code with other rules.
The replay below tests only the form and the facts of a request. A later part of the issue measures harm and time with a model.

**Speed is an open risk.** The earlier form of this page made a new packet for almost each request.
In its [paired replay](compiled-prompt-replay-results.md), a request was 0.618 seconds slower at the median, and the harm result was NO HARM.
**Both results apply only to the earlier form.** The packet now stays the same for a group of steps, and
[a section below](#the-packet-stays-the-same-for-a-group-of-steps) has that rule.
In the [replays of this held form](held-compiled-prompt-replay-results.md), the time outcome is PASS. The median of the paired differences is −1.025 seconds, with the switch on minus off.
The time rule has no error range, so it does not prove that the held form is faster. The harm outcome is NO HARM.
The [integrated round of the context method](integrated-round-context-method-results.md) measured the delivered runs with `CompiledPrompt` and `SessionScope` on together.
The outcome is No difference: 20 of 54 runs were delivered with the two switches on, and 25 of 54 with the two switches off.
The round does not show a gain. It tested the two switches together, so it does not show the effect of the compiled prompt alone.
In the [prompt cache replay](prompt-cache-replay.md), the compiled form of the prototype was 3.233 seconds slower at the median on nine sessions with 8 checkpoints.
The primary rule of that replay is not resolved.

**These model results are for the file rows without the [phrases for a changed file](#the-phrases-for-a-changed-file).**
This applies to the time outcome PASS and the harm outcome NO HARM of the held form, and to the integrated round. Nobody repeated them with a model.

## Words

- A **step** is one assistant message with tool calls and all its results.
- The **packet's messages** are the messages that the endpoint makes the packet from. They are the start of the session, or all of its messages.
- The **kept part** is the newest 5 steps of the packet's messages, and all messages after the start of the first of them.
  So it has 5 to 9 steps. The number 5 is `mask_kept_steps` of the client profile.
- A **held packet** is a packet with one or more steps after the packet's messages.
- The **masked body** is the request that masking gives with the switch off.

## When the endpoint sends a packet

The endpoint tries a packet only when all of these conditions are true:

1. The switch and masking are on, and a client profile recognizes the client.
2. The request has tools. It is no request for a summary and no request for a title.
3. The full body has 16,384 tokens or more.
4. A step older than the kept part exists.

The endpoint sends the packet only when the engine counts at most 16,384 tokens for the complete new body, and the body fits the slot budget of masking.
In each other case it sends the masked body, byte for byte. These are the reasons:

| Reason | Cause |
| --- | --- |
| `too_large` | The body without file copies has too many tokens. |
| `not_text` | A user message older than the kept part has an image or another part that is not text. |
| `count_failed` | The engine gave no token count for a body with a packet. The request stays at its level. |
| `engine_unavailable` | The engine did not answer the count. |

The two numbers come from the [replay of the kept steps and the token limit](k-and-token-budget.md). That replay is small, and it did not test the packet of this page.

## The packet stays the same for a group of steps

**The rule.**

1. Count the complete steps after the newest message with the role `user`. A step is complete when each of its calls has a result.
2. Round this number down to a multiple of 5. The packet's messages end after that step. With the number 0, they end with that user message.
3. Make the packet from these messages only: the ledger, the start of the kept part, the file copies, the task cards and the old regions.
   It is the packet of that earlier request.
4. Send all later messages in full after the kept messages.
5. Make the packet from all messages when the packet's messages give no packet, or when the complete request is above the limit.

The rule reads only the messages of the request. The endpoint saves nothing for it, so the same request gives the same bytes, also after a restart.
A new user message always starts a new packet. So the current request in the packet is always the correct one.

The introduction of the packet has one fixed sentence for this rule. It says that the packet does not have the newest actions, and that the messages below it are right when they differ.
The log line of the packet has the number `held_steps`: the steps after the packet's messages. It is 0 for a packet from all messages.

**The reason.** The plan of this change counted the stored rows of the time replay, with 20 runs of the earlier form:

- 119 pairs of requests in sequence both had a packet. The packet and the start of the kept part changed with almost each step.
- The engine then used only the text before the packet again: 5,003 tokens in most pairs.
- It evaluated a median of 4,494 tokens for each request, against 3,385 with the switch off.
- When a request only added messages to the request before it, the engine used that whole request again. There were only 4 such cases.

An estimate on these rows gives a median difference of about −0.68 seconds with the packet held for groups of 5 steps. This is an estimate and not a result.

**The order of the sections does not change.** The idea was to put the stable sections first, so that the engine can use them again.
The stored rows do not support it. In 47 of the 119 pairs, 70 % or more of the packet was unchanged.
In 46 of these 47 pairs, the engine still went back to the start of the packet.
A probable cause is the position of the context checkpoints of the engine. The engine log does not show it, so this cause is not proven.

**What the rule costs.**

- The kept part has up to 4 more steps, so a request can have more tokens.
- A held packet can have an old fact. For example, a later message can edit a file that has a copy in the packet. The replay counts these packets.
- The [recall](session-recall.md) also reads only the packet's messages. So it can find a name up to 4 requests later than before.
  A recall for each new name would change the packet with it.

## The form of the request

The order is: the system messages, the packet as one user message, the kept part. The kept part has whole tool results.
The tools, the system messages and all other fields stay as the masking path gets them.
A private repair of a tool call adds its message at the end. That message stays the last message.

## The content of the packet

A part with no content is left out. The parts have this order:

1. **The earlier user messages.** First come the messages that the session store carried over a compaction, one time each.
   Then comes the checkpoint of the client with its summary. Its label says that the client wrote it. Then come the typed messages before the kept part.
2. **The request of the current task**, when it is older than the kept part.
   When no typed message came after a compaction, the newest carried message is the request of the current task.
3. **The state table.** It has these rows:
   - the files that any task changed and the files that the current task read, each with its newest action.
     The row of a changed file also tells [which request changed it](#the-phrases-for-a-changed-file);
   - the commands of the current task: one row for each command text, with the exit line of its newest run;
   - the open failures of the current task;
   - the obligations of the current task, with the status of the ledger.
4. **The file copies**, each with the text that the ledger knows. The copy with the newest action is the last.

The switch `PlanElement` can add a plan of the model as the last part ([rules](plan-element.md)). It is off, and the rest of this page describes the packet without it.

These rules apply to the content:

- **User messages are word for word.** The packet never cuts one, also not a long one.
- **Other old rows of the client are left out**, for example the row after a reply that hit the output limit.
- **A file with the mark "can be old" has a row with that mark and no copy.**
- **A file whose newest action is a write in the kept part has no copy.** The kept part shows the full text.
- **Too many tokens:** the endpoint leaves out the copies with the oldest action first. It never cuts a copy in the middle. The row of the file stays.
- **A failure is the newest result of its command, and not the present state.** The row has a mark when a write or an edit came later.
  When the result is in the kept part, the row does not repeat its error text.
- **No row says that a test passed or that the work is correct.**
- **A command text longer than 200 characters or one line is cut.** The row shows the cut.
- **Each text from the session has a fence that is longer than each fence in the text.** The text cannot end its own block. File texts and error texts have the label that they come from tool results.
- **The same request gives the same bytes.** The packet has no time and no request number.
- **All facts are from the packet's messages.** The kept part, the marks and the newest actions in these rules end with them.

The Go package is [`services/proxy/internal/compiler`](https://github.com/inferstep/ATLAS/blob/research/4.0/compiled-prompt/services/proxy/internal/compiler/compiler.go). It makes text only: it calls no model, opens no file and writes no log line.
It reads the ledger and not the messages.

### The phrases for a changed file

This rule is from 2026-12-26. It was committed before [its replay](#the-replay-of-the-phrases-for-a-changed-file).

Each row of a file with a successful write or edit has exactly one of two phrases, directly after the newest action:

- **"changed in the current request"**, when a write or an edit after the newest typed message changed the file.
- **"changed in an earlier request"**, when only older tasks changed the file.

When both an earlier request and the current one changed the file, the row says "changed in the current request".
A file that was only read has no phrase. The phrase stays when the newest action is a read. This is an example:

```text
- "total.py": read, changed in an earlier request, known text below
```

**After a compaction with no new typed message**, the ledger has no user message. All actions that the client still sends then belong to the current request.
So the row of each changed file says "changed in the current request".

**The reason.** Before this rule, a row did not tell which request made the change. In one lost run, the model added a test in the current request.
Later, that step was no longer in the messages. The packet named the file as edited, and the model asked in its thinking if the test was there before.
This is one observation. It does not show that the missing fact caused the failure.

**No new harm replay.** One phrase in a row changes. The messages, their order and the kept steps do not change.
So the harm replay does not run again for this rule. This is a judgment and not a measurement.
The registration of the next integrated round must name it.

## The limits

- The limits of the [ledger](ledger.md) are the limits of the packet.
- **After a compaction with no new typed message, the state table has no rows for the files and tests that the request names.**
  The ledger reads only the messages that the client still sends. The carried request is in the packet word for word.
  [The packets after a compaction](#the-packets-after-a-compaction) gives the count and the reason.
- **The phrases for a changed file come from the write and edit tools only.** A shell command that changes a file gives no such phrase.
- The phrases do not tell if the file existed before the change or before the session.
- When the session store carried no message, such a packet has no request of the user. It has only the summary of the client.
- The packet leaves out the old replies of the model, its old plans, and the results of old searches and reads without a copy.
  The [session index](session-index.md) can add parts of these results behind the switch `SessionRank`, which is off.
- A carried message has no spaces and newlines at its start and its end, because the session store removes them. The store keeps two equal messages before a compaction as one.
- The session store carries no message that has a part that is not text.
- After a complete read in the kept part, the file has a copy too. The ledger does not tell a complete read from a read of a part.
- The target for the added parts is 8,096 tokens (Part 3b, section 3b.7). It is not a limit: the replay counts the packets above it.

## The replay on stored records

**This section and its results are for the earlier form, which made each packet from all messages.**
[The replay of the held packet](#the-replay-of-the-held-packet) has the changed rules. This section was committed before the first replay of the earlier form.

**Records.** The replay reads the 216 runs of the replay of the [ledger](ledger.md). They are private and stay on the development server.
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
Before this commit, the build saw only the form of these records: the counts of the runs, the requests, the replies and the rows with a checkpoint (1,023 requests in 77 runs).
The build of the ledger used the same runs, so they are not new for the facts of the ledger.

**Method.** `TestCompiledPromptReplay` sends each client request through the route, in the order of its run and with its recorded headers.
It answers each model call with the recorded reply, so it calls no model. The session store sees each compaction as it was.
The engine image of the release counts the tokens on the processor. The slot has 32,768 tokens, and the output allowance is 4,096 tokens.
The replay sends each request with the switch off, with the switch on, and again with the switch on. All other switches have the position of the product.

**Counts that must be 0:**

| Count | Rule |
| --- | --- |
| Panics | Each request gives a body for the engine. |
| User messages missing or changed | A second, plain rule finds the typed messages of the request and the carried messages of the session store. The body must have each one word for word, in the same order. |
| Changed system texts or tools | The system messages, the tools and all fields other than the messages are equal in both positions. |
| Tool results without their call | Each tool result has an earlier call with its identifier. |
| Copies with the mark "can be old" | No packet has a copy of a file that the ledger marks. |
| Packets above the limit | A second count gives at most 16,384 tokens, and at most the slot budget. |
| Two bodies for the same input | The second request with the switch on gives the same body. |
| Changed bodies with no packet | A request with no packet has the same body as with the switch off. |
| Kept parts that are not the newest five steps | The rows after the packet are the last rows of the client, from the start of the fifth newest step. |
| Requests with another number of model calls | The endpoint makes the same number of model calls in both positions. |

**Counts that the page also reports:** the requests read, the requests that qualify, the packets sent, the runs that they come from, the fallbacks by reason,
the packets whose added parts have more than 8,096 tokens, the file copies left out, and the median tokens of the body in both positions.

**Stop rule.**

1. When a count of the table is not 0, the build repairs the cause, adds a test and repeats the full replay. This page reports each replay.
2. After three replays with a count that is not 0, the build stops. The goal is then not reached.
3. When the replay sends fewer than 40 packets, the goal is not reached.

## The results of the replay: 2026-12-22

**Each count that must be 0 was 0, and the replay sent 393 packets.** So the goal of the replay is reached. The replay ran three times.
The first run used the test at commit `7ea8991e`. The code health check then asked for shorter functions in the test.
The second run used the test at commit `8ce2670e`. It has the same checks and one new count, the file copies sent.
The third run used the merge commit `f41bb438`, because the session store then carried more user messages over a compaction
([the conversation as one row](client-compaction.md#the-conversation-as-one-row)). The three runs gave the same counts.
These counts do not show how many packets got such a message.

| Count that must be 0 | Replay 1 | Replay 2 | Replay 3 |
| --- | ---: | ---: | ---: |
| Panics | 0 | 0 | 0 |
| User messages missing or changed | 0 | 0 | 0 |
| Changed system texts or tools | 0 | 0 | 0 |
| Tool results without their call | 0 | 0 | 0 |
| Copies with the mark "can be old" | 0 | 0 | 0 |
| Packets above the limit | 0 | 0 | 0 |
| Two bodies for the same input | 0 | 0 | 0 |
| Changed bodies with no packet | 0 | 0 | 0 |
| Kept parts that are not the newest five steps | 0 | 0 | 0 |
| Requests with another number of model calls | 0 | 0 | 0 |

| Other count | Replay 1 | Replay 2 | Replay 3 |
| --- | ---: | ---: | ---: |
| Requests read | 4,321 | 4,321 | 4,321 |
| Requests that qualify | 407 | 407 | 407 |
| Packets sent | 393 | 393 | 393 |
| Runs with a packet | 57 | 57 | 57 |
| Packets after a compaction | 146 | 146 | 146 |
| Fallback `too_large` | 14 | 14 | 14 |
| Fallbacks `not_text`, `count_failed` and `engine_unavailable` | 0 | 0 | 0 |
| Packets whose added parts have more than 8,096 tokens | 1 | 1 | 1 |
| File copies sent | not counted | 428 | 428 |
| File copies left out | 169 | 169 | 169 |
| Median tokens of the body, switch off | 14,007 | 14,007 | 14,007 |
| Median tokens of the body, switch on | 9,289 | 9,289 | 9,289 |

The two medians are over the 393 requests with a packet.

**What this result does not show.**

- It shows no gain. No model answered a request with a packet, so the replay cannot tell if a model works better, worse or slower with it.
- Fewer tokens are not less time. The speed risk at the start of this page stays open.
- The recorded replies come from sessions with the switch off. In a real session with the switch on, the later requests can be different.
- The replay had no private repair call, and no older user message with an image. Only the endpoint tests cover these two cases.
- All records come from one client and one set of tasks.

Part 3 of the issue measures harm and time with a model, with the switch off against the switch on.

## The packets after a compaction

This count ran on 2026-12-22 on the same 216 runs, after the replay above. It used a scratch copy of the replay test with more counts.
The scratch copy is not in the repository. It called no model.

| Count | Result |
| --- | ---: |
| Packets after a compaction | 146 |
| With a typed message after the compaction | 68 |
| With no typed message after the compaction | 78 |
| Runs with such a packet | 11 |
| Of the 78, the carried request names a file or asks for a test | 76 |
| Of the 78, the session store carried no message | 2 |

**What the missing rows would say.** The scratch copy gave the carried request to the ledger. The 76 packets would then have 317 more rows.
Of these, 316 say "no change shown" and 1 says "not verified". No row has a tool result as its evidence.
In 1 packet, a row "no change shown" would mislead, because the run changed that file before the compaction.
A second count read all 641 requests of this kind, also the requests with no packet. There, 2,040 of 2,064 file rows say "no change shown".

**The decision.** The ledger does not read the carried request. The rows would repeat names from the request in the same packet.
Their status is not safe, because the messages do not show the work before the compaction.

**What this count does not show.** It does not tell how such rows act on a model.

## The replay of the held packet

**This section and the [rule of the held packet](#the-packet-stays-the-same-for-a-group-of-steps) were committed before the first replay of this form.** Date 2026-12-24.

The records, the method and the limits of tokens are those of [the replay on stored records](#the-replay-on-stored-records). The records are not new.
The same ten counts must be 0. Two of them have a changed rule, and the other eight rules stay:

| Count | Changed rule |
| --- | --- |
| Kept parts that are not the newest five steps | The rows after the packet are the last rows of the client, from the start of the fifth newest step before the end of the packet's messages. They have 5 to 9 steps. |
| Copies with the mark "can be old" | The test reads the ledger of the packet's messages, and not of all messages. |

The test finds the end of the packet's messages with a plain rule of its own.

**Counts that the page also reports:**

- the held packets;
- the packets made from all messages because of the limit;
- the median tokens that the switch adds to a request with a packet;
- the held packets with a copy of a file that a later message writes or edits.

**The gate.** The held packet must leave less new text for the engine than masking does. The test counts it in this way:

1. Take each two client requests of one run that follow each other directly in the records, when both have a packet.
2. Take the two bodies that the endpoint sent to the engine for them. Do this for the switch off and for the switch on.
3. Find the first message of the second body that differs from the message at the same place in the first body.
4. Count the characters of the JSON text of this message and of all messages after it. The engine must read the changed message too, so it counts.

**The median with the switch on must be smaller than the median with the switch off.** If it is not, the goal is not reached, and the build stops and says so.
This count is no time. A later replay measures the time with a model.

**The replays of the parts that use the packet.** `TestSessionScopeReplay`, `TestSessionRankReplay` and `TestContextMethodReplay` must pass with the rules of their pages.
The replays read the client messages up to the end of the packet's messages.
The first two compare a packet with a part against the packet without it. With the part, a held request can be above the limit, and without it, it can fit.
Then the two packets come from different messages, and one cannot be compared with the other. The replays count these requests, and they skip only that comparison.
The page reports the share of held packets with `layer1` (`SessionScope`) and with the full method. This share has no limit.

**Stop rule.**

1. When a count of the table is not 0, the build repairs the cause, adds a test and repeats the full replay. This page reports each replay.
2. After three replays with a count that is not 0, the build stops. The goal is then not reached.
3. When the replay sends fewer than 40 packets, or when the gate fails, the goal is not reached.

## The results of the held packet: 2026-12-24

**Each count that must be 0 was 0, the replay sent 393 packets, and the gate passed.** So the goal of this replay is reached.
The replay used the test at commit `14237fe0`. It ran two times, and the two runs gave the same counts and the same SHA-256 of all model calls.

**The gate.** 327 pairs of requests both had a packet.

| | Switch off | Switch on |
| --- | ---: | ---: |
| Median characters from the first changed message on | 4,976 | 2,182 |

| Other count | Value |
| --- | ---: |
| Requests read | 4,321 |
| Requests that qualify | 407 |
| Packets sent | 393 |
| Runs with a packet | 57 |
| Fallback `too_large` | 14 |
| Held packets | 247 (63 %) |
| Packets made from all messages because of the limit | 33 |
| Held packets with a copy of a file that a later message writes or edits | 7 |
| Packets whose added parts have more than 8,096 tokens | 4 |
| File copies sent | 381 |
| File copies left out | 179 |
| Median tokens of the body, switch off | 14,007 |
| Median tokens of the body, switch on | 10,535 |
| Median tokens that the switch adds to a request with a packet | −3,275 |

The earlier form had a median of 9,289 tokens with the switch on. The new form keeps up to 4 more steps in full, and this costs tokens.

**The replays of the parts that use the packet.** Each one passed with the rules of its page. They used the same commit.

| Replay | Packets | Held packets | Packets made from all messages because of the limit |
| --- | ---: | ---: | ---: |
| `TestSessionScopeReplay` (`layer1`) | 393 | 247 (63 %) | 33 |
| `TestSessionRankReplay` | 393 | 196 (50 %) | 84 |
| `TestContextMethodReplay` (the full method) | 393 | 197 (50 %) | 83 |

The full method holds 197 of 393 packets, just more than half. The old regions fill the room below the limit, so more held requests do not fit.
In the rank replay, 51 packets had another end than the packet without the part. The replay skipped the comparison for them.
`TestSessionRecallReplay` also passed on the same commit, with 393 packets. As before, it brought back no region on these records.

**What this result does not show.**

- It shows no gain and no time. No model answered a request, and characters are not time.
- It does not show that the engine uses the held packet again. The position of its checkpoints can prevent that.
- The result NO HARM and the times of the [harm and time replay](compiled-prompt-replay-results.md) apply only to the earlier form.
- The recorded replies come from sessions with the switch off. In a real session with the switch on, the later requests can be different.
- All records come from one client and one set of tasks.

## The replay of the phrases for a changed file

**The rule of the [phrases](#the-phrases-for-a-changed-file) and this section were committed before this replay.** Date 2026-12-26.

The records, the method, the ten counts that must be 0, the gate and the stop rule are those of [the replay of the held packet](#the-replay-of-the-held-packet).
The records are not new. The replay calls no model, so it cannot show a gain or harm.
Only `TestCompiledPromptReplay` runs again. The replays of the parts that use the packet do not.

The phrases make a packet longer. So a packet can go above the limit, and the endpoint can then leave out one more file copy or send no held packet.

## The results of the replay of the phrases: 2026-12-26

**Each count that must be 0 was 0, the replay sent 393 packets, and the gate passed.** So the goal of this replay is reached.
The replay used commit `dfce553c` and ran one time.

| Count | 2026-12-24, without the phrases | 2026-12-26, with the phrases |
| --- | ---: | ---: |
| Each of the ten counts that must be 0 | 0 | 0 |
| Requests read | 4,321 | 4,321 |
| Requests that qualify | 407 | 407 |
| Packets sent | 393 | 393 |
| Runs with a packet | 57 | 57 |
| Held packets | 247 | 247 |
| Packets made from all messages because of the limit | 33 | 33 |
| Fallback `too_large` | 14 | 14 |
| Fallbacks `not_text`, `count_failed` and `engine_unavailable` | 0 | 0 |
| Packets whose added parts have more than 8,096 tokens | 4 | 4 |
| File copies sent | 381 | 381 |
| File copies left out | 179 | 179 |
| Held packets with a copy of a file that a later message writes or edits | 7 | 7 |
| Median tokens of the body, switch off | 14,007 | 14,007 |
| Median tokens of the body, switch on | 10,535 | 10,548 |
| Median tokens that the switch adds to a request with a packet | −3,275 | −3,263 |
| Gate: median characters from the first changed message on, switch off | 4,976 | 4,976 |
| Gate: the same median, switch on | 2,182 | 2,182 |

**The differences.** Only two values changed: the median with the switch on is 13 tokens larger, and the median of the added tokens is 12 larger.
The probable cause is the longer rows. Other changes of the proxy are also between the two commits, and the replay did not test them apart.

**What this result does not show.** No model answered a request. So the replay does not show if a model uses the phrases, and it shows no gain and no harm.
