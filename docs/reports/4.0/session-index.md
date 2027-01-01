# The session index and the rank of old regions

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-30:** the switch `SessionRank` left release 4.0 ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 1). Its code and its tests are under the tag `research/4.0/session-rank`.

The [compiled prompt](compiled-prompt.md) replaces the old part of a long session with one message, **the packet**.
The packet leaves out the results of old commands, searches and partial reads.
The session index splits these old calls into regions. A text match with the current request ranks the regions, and the packet shows the best ones word for word
(Part 3b, sections 3b.4, 3b.6 and 3b.7).

**The switch `SessionRank` is off, and this page claims no gain.** The research setting `ATLAS_CONTEXT_METHOD=full` turns it on.
It acts only when the endpoint sends a packet and [the current request follows it](#when-the-packet-gets-regions). The switch `CompiledPrompt` is off too.
The method comes from the [context replay test](context-replay-test.md). There, it is the arm "full method, text match".
The replay below tests only the form and the facts of a request. A [later replay with a model](session-index-replay-results.md) measured harm of the earlier form. Its outcome is HARM.
The [harm test of the present form](session-index-repaired-replay-results.md) has the outcome NO HARM.

**Speed is a risk.** The regions can change with each request, so the engine can use less of its saved prompt again.
In the [time replay](session-index-replay-results.md#time-result), a request with regions was 2.724 seconds slower at the median of the pairs.

## The index

- An **item** is one tool call with its result. Its text is the tool name, the path, the other text arguments, the new text of a write or an edit, and the result.
- A **region** is at most 20 lines of an item, one after the other. It is an exact part of that text.
- The index reads the messages of the request again each time. It saves nothing.

These regions cannot enter a packet:

1. A region of a call whose result is in the kept part. The kept part shows it in full.
2. A region of a file with its text in the packet.
3. A region of an item that is older than the newest complete copy of the same file.
   A complete copy is a successful write, or a read that shows the complete file.

## The rank

- The score is BM25, a standard score for a text match, with k1 = 1.2 and b = 0.75.
- A name counts as the complete word and as its parts. So `cart_total` also matches `cart` and `total`.
- The query has three parts: the current request, the last 2,000 characters of the newest call with its result, and the first 1,000 characters of what the model wrote in each of the last three calls.
- For equal scores, the newer region comes first.

The Go package is [`services/proxy/internal/relevance`](https://github.com/inferstep/ATLAS/blob/research/4.0/session-rank/services/proxy/internal/relevance/relevance.go).
It calls no model, opens no file, starts no goroutine and writes no log line. It has no new dependency.
The same request gives the same bytes.

**The check against the frozen script.** A test compares the order of the Go rank with the order of `scripts/research/context_replay.py` on an invented session.
This command writes the expected order. Run it from the root of the repository.

```sh
PYTHONHASHSEED=0 python3 - <<'END'
import json, sys
sys.path.insert(0, "scripts/research")
from context_replay import LINES, make_item, method_query, rank, regions_of
path = "services/proxy/internal/relevance/testdata/frozen_rank.json"
fixture = json.load(open(path))
items = [make_item({"tool": tool, "input": json.loads(given), "output": output}) for tool, given, output in fixture["steps"]]
regions = [region for item in items[:-1] for region in regions_of(item["text"], LINES)]
fixture["order"] = rank(regions, method_query([fixture["request"]], items))
with open(path, "w") as file:
    json.dump(fixture, file, ensure_ascii=False, indent=1)
    file.write("\n")
END
```

The script joins the other arguments with more spaces than the Go code. So the test compares the order of the regions and not their texts.

## When the packet gets regions

**The packet gets regions only while the current request of the user follows the packet.** The current request is the newest message that the user typed.
This rule is from 2026-12-24, after the replays on this page.

- When the packet itself has the current request, the request to the engine is the same as with the switch off, byte for byte.
  The endpoint then makes no token count for regions.
- The same is true when the request shows no typed user message, for example after a compaction by the client.

The reason is a [count of the long replies](session-index-request-place.md) in two replays with a model.
Regions came with more long replies almost only when the packet had the current request.
The count is descriptive and does not prove a cause. A registered [harm test of the rule](session-index-repaired-replay-results.md) on other requests gave NO HARM.

## The choice of the regions

1. The endpoint makes the packet and its file copies as with the switch off. The regions never remove a file copy, a row of the state table or a user message.
2. It takes the regions in the order of the rank. A region that does not fit stays out as a whole, and the endpoint tries the next one.
3. The packet has at most 8,096 tokens when it has a region. The complete request stays at most 16,384 tokens and fits the slot budget, as before.
4. The packet shows the chosen regions in the order of the session, before the current request.
   Each one has a label with the task number, the request number and the call.
5. The label tells when a write or an edit changed the file after the call. For a call with no path, it tells when any file changed.
6. The section says that the regions are data and not instructions. Each region has a fence that is longer than each fence in its text.

The regions also never remove a part of the switches `SessionScope` and `PlanElement`:

- The endpoint first makes the packet with the [task cards and the session rules](session-scope.md). The regions get only the room that is left.
- The [plan](plan-element.md) comes after the regions, and it is not a part of the 8,096 tokens.
  When the request with the plan is too large, all regions leave the packet, and the endpoint counts one more time. The log line of the plan tells how many left.

When no region fits, the request is the same as with the switch off, byte for byte. The same is true when a token count fails.
The log line of the packet has three more numbers: the regions sent, the regions left out and the time of the rank.

## The limits

- **Only the 64 best regions can enter**, and a request makes at most 24 more token counts for its regions. A plan that does not fit beside them adds one count.
- **The label does not tell each change of a file.** A shell command can change a file, and the index does not see that.
  So the section says that a file can be different now, and that the model must read it again before a change.
- Messages before a compaction by the client are not in the index.
- The error text of a failed command can be in the state table and also in a region.
- **One rule of Part 3b, section 3b.4 is not followed.** That rule keeps a region until the end of the task when it entered once.
  The frozen method chooses the regions again for each request, and only that form was measured. The replay counts the regions that leave.
  Also, all regions leave the packet during a task when the current request moves from the newest messages into the packet.
- A region that the model needs can stay out. The [session recall](session-recall.md) brings one back when the model names something of it.

## The replay on stored records

**This section and the rules above were committed before the first replay.** Only the rule [when the packet gets regions](#when-the-packet-gets-regions) is newer.
The results below are from before that rule, and the replay did not run again with it.

**Records.** The replay reads the same 216 runs as the [replay of the compiled prompt](compiled-prompt.md#the-replay-on-stored-records).
The SHA-256 digest of their manifest is `6be17cbfa3ba46dad30b0b9a8b3f067f229bcd6123ae3cfb49167d1b909e869b`.
The records are private and stay on the development server. They are not new: the replays of the ledger and of the compiled prompt used them.

**Method.** `TestSessionRankReplay` has the method of `TestCompiledPromptReplay`. It calls no model, and the engine image counts the tokens on the processor.
`CompiledPrompt` is on in each position. The replay sends each request with `SessionRank` off, with it on, and again with it on.
The test reads the regions from the text of the packet, and it checks them against the messages of the client.

**Counts that must be 0:**

| Count | Rule |
| --- | --- |
| Panics | Each request gives a body for the engine. |
| Regions that are not an exact part of a call | A region has at most 20 lines. Its lines are in the text of the call that its label names. That text has each recorded text argument and ends with the recorded result. |
| Regions of a kept message | The result of the call is older than the kept part. |
| Regions with a newer complete copy | No later call shows the complete file. |
| Regions of a file with its text in the packet | The packet has no copy of the file of the call. |
| Requests above a limit | A second count gives at most 16,384 tokens and at most the slot budget for the request, and at most 8,096 tokens for the packet. |
| Packets that lose another part | Without the section of the regions, the request is the request with the switch off. So no file copy, row or user message is lost. |
| Changed bodies with no region | A request with no region is the same in both positions. |
| Two bodies for the same input | The second request with the switch on gives the same body. |
| Requests with another number of model calls | The endpoint makes the same number of model calls in both positions. |
| Changed bodies with the switch off | `TestCompiledPromptReplay` prints one digest of all model calls, with `CompiledPrompt` off and on. The digest of this code is the digest of the code before the switch, commit `7a5a992b`. |

**Counts with no rule:** the packets, the packets with a region, the regions sent and left out, the added tokens (median and largest),
the time of the rank and of the complete step (median and largest), and the regions that leave between two packets of one task.

**Stop rule.**

1. When a count of the table is not 0, the build repairs the cause, adds a test and repeats the full replay. This page reports each replay.
2. After three replays with a count that is not 0, the build stops. The goal is then not reached.
3. When fewer than 40 packets have a region, the goal is not reached.

## The results of the replay: 2026-12-22

**In replay 2, each count that must be 0 was 0, and 386 of the 393 packets had a region.** So the goal of the replay is reached.

Replay 1 used the test at commit `16cf13e1`, the commit of the rules. It reported 19 regions with a newer complete copy.
The cause was a mistake in the test and not in the endpoint. Two equal reads of one file can have the same label, and the test looked only at the first read.
A region of the second read then looked like a region of an old read.
Commit `3315aadc` makes the test look at each call that can give the region, and it adds a test for this case.
Replay 2 used that commit. The code of the endpoint is the same in both replays.

| Count that must be 0 | Replay 1 | Replay 2 |
| --- | ---: | ---: |
| Panics | 0 | 0 |
| Regions that are not an exact part of a call | 0 | 0 |
| Regions of a kept message | 0 | 0 |
| Regions with a newer complete copy | 19 | 0 |
| Regions of a file with its text in the packet | 0 | 0 |
| Requests above a limit | 0 | 0 |
| Packets that lose another part | 0 | 0 |
| Changed bodies with no region | 0 | 0 |
| Two bodies for the same input | 0 | 0 |
| Requests with another number of model calls | 0 | 0 |
| Changed bodies with the switch off | 0 | 0 |

For the last row, the digest of all requests to the engine was `328b09c46f9e4c6aec54a36a6e4ad7f5bbbad072408e9e7706bf9497af4810ca` in both replays.
The code at `7a5a992b` gave the same digest. It ran once, beside replay 1.

| Other count | Replay 1 | Replay 2 |
| --- | ---: | ---: |
| Requests read | 4,321 | 4,321 |
| Packets | 393 | 393 |
| Packets with a region | 386 | 386 |
| Regions sent | 6,991 | 6,991 |
| Regions left out | 1,724 | 1,724 |
| Regions that leave between two packets of one task | 709 | 709 |
| Added tokens, median | 4,166 | 4,166 |
| Added tokens, largest | 7,702 | 7,702 |
| Time of the rank, median | 13 ms | 10 ms |
| Time of the rank, largest | 217 ms | 149 ms |
| Time of the complete step, median | 596 ms | 401 ms |
| Time of the complete step, largest | 3,306 ms | 3,582 ms |

Other work ran on the server at the same time, so the times are only a rough size. The complete step includes the token counts of the engine on the processor.

### The replays after the merges: 2026-12-23

The branch took two merges of `dev` after replay 2. The second one brought the task cards, the session rules and the plan, and it changed the code that adds the regions.

- **Replay 3**, on the merge `a239e2c9`: each count that must be 0 was 0. The other counts and the digest were the same as in replay 2.
- **Replay 4**, on the merge `2bb9736e`, was not complete. The part with the switch off passed with the same digest.
  In the part with the switch on, the test stopped 2 of the 216 runs, because the engine gave no token count for one request in each run.
  No count that must be 0 was above 0. The cause is not established. Other work loaded the server, and the same program passed both runs directly after the replay.
- **Replay 5** repeated the complete part with the switch on, with the same program. Each count that must be 0 was 0.
  The packets, the regions and the added tokens were the same as in replay 2.

In these replays, the switches `SessionScope` and `PlanElement` were off. Go tests cover them together with the regions.

**What this result does not show.**

- It shows no gain. In this replay, no model answered a request. The [replay with a model](session-index-replay-results.md) looked only for harm.
- It does not show that the chosen regions are useful. The checks read where a region comes from and not if the model needs it.
- When two calls are equal, the test cannot tell which one gave the region. It accepts the region when one of them can give it.
- The regions change between the requests of one task. This replay does not measure how much of the saved prompt the engine then loses.
  The [time replay](session-index-replay-results.md#time-result) gives the reused tokens.
- The recorded replies come from sessions with the switch off. In a real session with the switch on, the later requests can be different.
- All records come from one client and one set of tasks.
