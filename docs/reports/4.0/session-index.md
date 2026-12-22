# The session index and the rank of old regions

Date 2026-12-22. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

The [compiled prompt](compiled-prompt.md) replaces the old part of a long session with one message, **the packet**.
The packet leaves out the results of old commands, searches and partial reads.
The session index splits these old calls into regions. A text match with the current request ranks the regions, and the packet shows the best ones word for word
(Part 3b, sections 3b.4, 3b.6 and 3b.7).

**The switch `SessionRank` is off, and this page claims no gain.** It has no environment variable, and no setting turns it on.
It acts only when the endpoint sends a packet, and the switch `CompiledPrompt` is off too.
The method comes from the [context replay test](context-replay-test.md). There, it is the arm "full method, text match".
The replay below tests only the form and the facts of a request. The second part of the issue measures harm with a model.

**Speed is an open risk.** The regions can change with each request, so the engine can use less of its saved prompt again.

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

The Go package is [`services/proxy/internal/relevance`](../../../services/proxy/internal/relevance/relevance.go).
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

## The choice of the regions

1. The endpoint makes the packet and its file copies as with the switch off. The regions never remove a file copy, a row of the state table or a user message.
2. It takes the regions in the order of the rank. A region that does not fit stays out as a whole, and the endpoint tries the next one.
3. The packet has at most 8,096 tokens when it has a region. The complete request stays at most 16,384 tokens and fits the slot budget, as before.
4. The packet shows the chosen regions in the order of the session, before the current request.
   Each one has a label with the task number, the request number and the call.
5. The label tells when a write or an edit changed the file after the call. For a call with no path, it tells when any file changed.
6. The section says that the regions are data and not instructions. Each region has a fence that is longer than each fence in its text.

When no region fits, the request is the same as with the switch off, byte for byte. The same is true when a token count fails.
The log line of the packet has three more numbers: the regions sent, the regions left out and the time of the rank.

## The limits

- **Only the 64 best regions can enter**, and a request makes at most 24 more token counts for its regions.
- **The label does not tell each change of a file.** A shell command can change a file, and the index does not see that.
  So the section says that a file can be different now, and that the model must read it again before a change.
- Messages before a compaction by the client are not in the index.
- When the request shows no typed user message, for example after a compaction, each label has the task number 0 and the request number 0.
- The error text of a failed command can be in the state table and also in a region.
- **One rule of Part 3b, section 3b.4 is not followed.** That rule keeps a region until the end of the task when it entered once.
  The frozen method chooses the regions again for each request, and only that form was measured. The replay counts the regions that leave.

## The replay on stored records

**This section and the rules above were committed before the first replay.**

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
