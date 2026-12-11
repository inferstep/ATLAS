# Replay of the Level 1 loop checks

The text check stopped 24 of 26 labeled loops in the four held-out runs. All 1,023 healthy streams finished.
The paired comparison saved 10,078 recorded output tokens. The switch passed the recorded-stream decision rule for issue #1142.

## Paired results

The [reference replay](loop-text-check-replay.md) defines the source files, labels, token boundaries and fit runs.
All 224 file digests matched Appendix A. We selected the excerpts before implementation. Commit `572a9ef8` recorded the decision rule and the public call cases.
The repository ignores recording files by default. The public stream excerpts entered Git later, after byte-for-byte comparison with the verified archive.
Commit `422e836c` fixed the text detector before the held-out comparison.

| Switch on | Four fit runs | Four held-out runs | Held-out texts absent from fit |
|---|---:|---:|---:|
| Streams | 1,096 | 1,049 | 215 |
| Labeled loops found | 37/40 | 24/26 | 3/3 |
| Early cuts / misses | 1 / 2 | 0 / 2 | 0 / 0 |
| Healthy streams cut | 0/1,056 | 0/1,023 | 0/212 |
| Tokens from onset to cut, median (range) | 152 (33–164) | 153 (47–153) | 151 (145–151) |
| Wasted tokens with switch off | 25,837 | 13,433 | 1,943 |
| Wasted tokens with switch on | 4,351 | 3,355 | 447 |
| Paired tokens saved | 21,486 | 10,078 | 1,496 |

With the switch off, all 2,145 streams finished. The check missed all 66 labeled loops and cut no healthy stream.
Each row of the archive contributes once per switch position. The last column is a subset of the held-out runs.
Only two different loop texts occur in that column. Misses and early cuts receive zero credit for savings.
The totals exclude repair tokens. They measure the recorded output that follows a cut.

Both counting streams stopped at token 189. Their loop starts after 25 tokens. Their recorded lengths were 8,189 and 2,130 tokens.
The long edit stopped at token 1,070, after its onset at 988 and before its end at 1,108.
All three healthy public controls finished, including an edit that copies most of the old text into its replacement.

The fit replay missed streams 5 and 6 of `66c61a0/smallrung_toml-rep2`. The held-out replay missed the same streams in run `a1e2a00`.
The fit replay cut stream 5 of `84296fd/smallrung_toml-rep2` at token 2,302. Its label places the onset after token 3,204.
The historical check found 24 of 26 held-out loops and cut 7 of 1,023 healthy streams. Its median delay was 169 tokens for those loops.

## Checks and limits

Each candidate has separate histories for the answer and each tool call index. The detector checks fixed byte offsets.
The short check looks for a period with at least three copies in 128 bytes. It maps decimal digits to the same digit.
The long check uses a 4,096-byte window. It looks for 16-byte blocks from the last 1,024 bytes that occurred at least twice earlier.
At least two thirds of those blocks must match. The window advances by 256 bytes.

The call check requires two consecutive completed executions in the current task, with distinct identifiers, matching arguments and equal visible results.
In the two recorded call examples, the check flagged the next write after two identical errors.
It passed the next write when the two results differed. Both proposals passed with the switch off.

The archive predates the endpoint. The replay sends each archived stream as one output channel. The public excerpts also exercise tool argument fragments.
The source labels come from 64 earlier detector cuts and two counting loops identified by reading. The long edit contains similar branches for different languages.
A cut under this label does not establish that abandoning the edit improves task delivery. Issue #1143 measures delivery with Level 1 enabled.

## The endpoint switch

The `LoopChecks` field of the chat route turns on both checks for requests with tools.
With the switch off, the route forwards each request as before and makes no extra engine call.
With the switch on, the route checks the answer text and the arguments of each call while the fragments arrive.
A cut closes the engine response. After a complete reply, the route compares its calls with the executions of the current task.
A loop failure uses the repair path of the form checks: one private message, at most two repairs, and the remaining token limit.
The repair message gives the reason. It does not quote the repeated output.
The route holds the answer text and the calls until selection. Thinking, progress, the finish reason and the requested usage pass as before.

The endpoint tests send the six public excerpts through the registered route, one token in each frame.
The tests add a thinking frame, a finish frame and a usage frame to each excerpt. The repair replies are scripted.
They cover both switch positions, complete and streamed replies, and the two public call cases with and without a new task.
With the switch on, the four loop excerpts produce one repair and the two controls produce one engine call.
A third loop exhausts the repair limit, and the route returns the check failure.
The archive comparison above calls the same Go functions as the route. It gave the same counts on the branch head.

The route has these limits:

- The route counts the frames of a cut stream as its completion tokens. A llama.cpp server sends one token in each frame.
- Each user message starts a new task for the call check. A client continuation therefore also resets the count.
- No command sets the switch yet. Only tests and a test server construct the chat route.

## Reproduce

From `services/proxy`, run the public replay in the regular proxy test suite.

```sh
go test -count=1 -v ./internal/gates
go test -count=1 -run '^TestLoop' -v ./internal/endpoint
```

For the private comparison, arrange the 28 recording files for each run under a directory named for that run.
Set `archive` to the directory containing the eight run directories. From the repository root, run the following commands.

```sh
python3 -B scripts/research/loop_text_check.py --self-check
python3 -B scripts/research/loop_text_check.py "$archive"
python3 -B scripts/research/loop_gate_replay.py "$archive"
```

The last command verifies all digests and public stream excerpts before calling the same Go checks used by the public replay.
