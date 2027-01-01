# The recall of an old part that the model names again

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-23. [Issue #1188](https://github.com/inferstep/ATLAS/issues/1188).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the switch `SessionRecall` left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/session-recall`.

The [compiled prompt](compiled-prompt.md) replaces the old part of a long session with one message, **the packet**.
The [session index](session-index.md) splits the old calls into regions and puts the best ones in the packet.
A region can stay out, and then the model can write a name that its request does not show, such as an old function or an old file.
The recall finds such a name in the next request, and it brings back the best old region with that name (Part 3b, section 3b.6).

**The switch `SessionRecall` is off, and this page claims no gain.** The research setting `ATLAS_CONTEXT_METHOD=full` turns it on.
It acts only when `CompiledPrompt` sends a packet and `SessionRank` is on. Those two switches are off too.

**The recall acts only while the current request of the user follows the packet.** When the packet itself has the current request, it gets no region,
and the recall brings none back. This is the [rule of the session index](session-index.md#when-the-packet-gets-regions) from 2026-12-24.
Its reason is a [count of the long replies](session-index-request-place.md) in two replays. The [harm test of the rule](session-index-repaired-replay-results.md) for `SessionRank` gave NO HARM.
That test does not cover `SessionRecall`.

## The rules

1. **The newest model output** is the text of the last assistant message, with the text arguments of its calls.
2. **A name** is one of these two things:
   - A file name with a known ending, such as `shop/cart.py`. The characters `/`, `./` and `~/` at its start do not count.
   - An identifier of 6 characters or more in snake_case or camelCase, such as `cart_total` or `cartTotal`.
     This is the rule of the [context replay test](context-replay-test.md).
3. **The known text** is all other text of the next request: the system messages, the packet with its regions, and the kept messages.
   The results of the newest calls are known text. The newest model output is not, because the model can write a wrong name.
   The [task card](session-scope.md) of an ended task can repeat this output as its last reply. That copy is not known text either.
   All other text of the cards is known text.
4. **A missing name** is in the newest model output and not in the known text, and a region that can enter the packet has it.
   The name must be a complete word: `get_user` is not in `get_user_name`. A file name also matches the end of a longer path.
5. The endpoint first chooses the regions as with the switch off. With no missing name, the request does not change, and there is no more token count.
6. With a missing name, the endpoint ranks the regions one more time. The query also has the missing names.
   For each missing name, the first region with that name goes to the start of the order. Then the endpoint chooses one more time with the same limits.
7. Two missing names can have the same best region. The packet then shows it one time.
8. The endpoint keeps the first choice when no recalled region fits, and when a token count of the second choice fails.

**A request without a name.** A user can write "fix it" and name nothing. Then the rank has no word that leads to the file.
A Go test on an invented session showed this gap before the first replay: the packet had the card of the task and no text of its file.
So the rules above also apply to these files:

1. The current request has no name of rule 2, and the current task changed no file.
2. The files are the ones that the newest earlier task with a change wrote or edited.
3. Such a file is missing when no kept call and no chosen region belongs to it, and a call of an old region names it as its file.
4. The recalled region is the best region of a call on that file. The text of another command that only names the file does not count.

The [task card](session-scope.md) of `SessionScope` tells the model which files that task changed.

The endpoint saves nothing between two requests. A recalled region stays in the packet of the next request only when the rank chooses it, or when its name is missing again.

The log line of the packet has two more numbers: the missing names, with the missing files, and the recalled regions. It never has a name.

**A missing name is not a miss of the context replay test.** They look at different requests:

| | A miss of the context replay test | A missing name of the endpoint |
| --- | --- | --- |
| Request | The request **before** the model output | The request **after** the model output and its tool results |
| Meaning | The model used a name that it did not see in its request. | The next request still does not show the name. |
| Result of the newest call | It does not exist yet. | It can show the name. Then the name is not missing. |

## The limits

- **The recall comes one request late.** The model wrote the name before the endpoint can see it.
- A missing name makes at most 23 more token counts. These calls only count, and they do not run the model.
- With two recalled regions, a large one can stay out and the small one can enter. Then fewer regions of the first choice can fit.
- A request with no name always points to the newest earlier task with a change, also when the user means an older task or starts new work.
- A command name such as `make test` is not a name of these rules. The state table of the packet shows the last commands.
- A file with an unknown ending, such as `Makefile`, is not a file name of these rules.
- An old error text or an old constant value that the model does not name does not come back.

## The replay on stored records

**This section and the rules below the heading "The rules" were committed before the first replay.**
The results below are from before the rule about the place of the current request, and the replay did not run again with it.

**Records.** The replay reads the same 216 runs as the [replay of the session index](session-index.md#the-replay-on-stored-records).
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
The records are private and stay on the development server. They are not new: the replays of the ledger, the compiled prompt and the session index used them.

**Method.** `TestSessionRecallReplay` has the method of `TestSessionRankReplay`. It calls no model, and the engine image counts the tokens on the processor.
`CompiledPrompt` and `SessionRank` are on in each position. The replay sends each request with `SessionRecall` off, with it on, and again with it on.
The control has `CompiledPrompt` on and `SessionRank` off. It counts the missing names of packets with no region.
For these counts, the test reads the known text from the request that the engine got, with code of its own.

**Counts that must be 0:**

| Count | Rule |
| --- | --- |
| Panics | Each request gives a body for the engine. |
| Two bodies for the same input | The second request with the switch on gives the same body. |
| Requests with another number of model calls | The endpoint makes the same number of model calls in both positions. |
| Changed bodies with no missing name | Each changed request has a new region for a missing name. The newest model output has the name, and the request with the switch off does not show it. Or the current request has no name, and the region is of a file that the rules above give. |
| Regions that cannot enter | Each region of a changed packet is an exact part of an old call. It is not from a kept message, it has no newer complete copy, and its file has no copy in the packet. |
| Requests above a limit | A second count gives at most 16,384 tokens and at most the slot budget for the request, and at most 8,096 tokens for the packet. |
| Packets that lose another part | Without the section of the regions, the packet is the same in both positions. So no file copy, row or user message is lost. |
| Changed bodies with the switch off | The digest of all requests to the engine with `SessionRecall` off is the same for this code and for the code before the switch, commit `80e2dc23`. |

**Counts with no rule:** the requests, the packets, the names in the newest model outputs, the missing names, the changed requests, the recalled regions and the time of the rank with the search.
The control gives the names and the missing names with the rank off.

**Stop rule.**

1. When a count of the table is not 0, the build repairs the cause, commits the repair and repeats the full replay. This page reports each replay.
2. After two repairs that do not work, the build stops. The goal is then not reached.
3. When no request changes, the page says that the records show no harm and also no value.

**What the records cannot show.** The model of the records wrote with the full history in its request.
So its names are often names of the newest messages, and the packet shows them. A model that sees only the packet can write other names.
A test with a model must measure the effect.

## The results of the replay: 2026-12-23

**The records show no harm and also no value.** `SessionRecall` changed 0 of 4,321 requests, because no packet had a missing name.
A test of the complete context method with a model must measure the effect. That test, and not this replay, decides if the switch stays
([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

The replay used the code of commit `29d06061`. Each count that must be 0 was 0:

| Count that must be 0 | Result |
| --- | ---: |
| Panics | 0 |
| Two bodies for the same input | 0 |
| Requests with another number of model calls | 0 |
| Changed bodies with no missing name | 0 |
| Regions that cannot enter | 0 |
| Requests above a limit | 0 |
| Packets that lose another part | 0 |
| Changed bodies with the switch off | 0 |

For the last row, this code and the code at `80e2dc23` gave the same digest: `07b1e9d55e6242d34630eadc3fe70f832829ee37336bbc95597e14ba116eb2ff`.
The digest includes the name of the test function. A first run of the older code used another function name and gave another digest.
The second run changed only that name.

**Four of these counts are weak.** No request changed, so the checks of a changed request never ran on the records.
These are the counts for changed bodies with no missing name, regions that cannot enter, limits and lost parts. Go tests on invented sessions cover these cases.

| Other count | Rank on | Control: rank off |
| --- | ---: | ---: |
| Requests read | 4,321 | 4,321 |
| Packets | 393 | 393 |
| Names in the newest model outputs | 803 | 803 |
| Missing names | 0 | 29 |
| Changed requests | 0 | not measured |
| Recalled regions | 0 | not measured |

The rank showed all 29 names that a packet without regions misses. So a recall has nothing left to do in these records.
The time of the rank with the search was 8 ms at the median and 100 ms at the largest. Other work ran on the server, so the times are only a rough size.

The code of these replays could count a file two times in one output, for example for `../cart.py` and `cart.py`. A later repair stops this. The replays did not run again, so the names and the missing names in this table can be a little too high.

The switches `SessionScope` and `PlanElement` were off. Go tests cover the recall together with `SessionScope`.
A later repair added the text on the task card to rule 3. It acts only with `SessionScope` on, so it does not change these results.

### The replays after the merge: 2026-12-23

The branch then took a merge of `dev` that added the [session gates](session-gates.md) to the endpoint. The replays ran again on that merge, commit `ec3c5a3a`.

- **Replay 2** gave the same digest and the same counts as the tables above. Only the times were different, because more work ran on the server:
  16 ms at the median and 333 ms at the largest.
- `TestCompiledPromptReplay` ran beside replay 2 and was not complete. The engine gave no token count for one request in each of 3 of the 216 runs.
  No count that must be 0 was above 0. The cause is not established.
- **Replay 3** repeated that test with the same program. It read all 4,321 requests and passed.
  Its digest was `328b09c46f9e4c6aec54a36a6e4ad7f5bbbad072408e9e7706bf9497af4810ca`, as on the [session index](session-index.md) page.
