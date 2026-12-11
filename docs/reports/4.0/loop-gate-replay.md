# Replay of the Level 1 loop checks

The loop switch fails the recorded-stream decision rule for issue #1142. The switch stays off, and no command sets it.
The changed text check misses the public long edit. No tested rule stopped that edit without also cutting healthy test tables.
With the changed check, the text check stopped 24 of 26 labeled loops in the four held-out runs. All 1,023 healthy streams finished.
The changed check cut none of the 1,054 tracked source files at commit `cc887770`. The paired comparison saved 7,370 recorded output tokens.

## Failed cases

The decision rule requires that each public loop stops after its labeled onset and before its recorded end.
The changed check does not stop the public long edit, `66c61a0/smallrung_toml-rep1.jsonl/5`. Its onset is after token 988, and it ends at token 1,108.
Streams 6 and 7 of the same fit recording carry the same text, and the check misses them too.

The changed check also misses these labeled loops:

- Streams 5 and 6 of `66c61a0/smallrung_toml-rep2` in the fit runs. The first check missed them too.
- Streams 5 and 6 of `a1e2a00/smallrung_toml-rep2` in the held-out runs. The first check missed them too.
- Stream 5 of `84296fd/smallrung_toml-rep2` in the fit runs. The first check cut it at token 2,302, before its onset after token 3,204.

The two counting excerpts stop at token 487 of 512, inside the excerpt. Their loop starts after 25 tokens.
The three healthy public excerpts finish.

## Why the first check changed

The first check is the detector of commit `1181b418`. A review fed healthy repetitive text to it in fragments of seven characters.
The first check cut 24 of the 1,054 tracked source files at commit `cc887770`. All 24 files have 4,096 bytes or more, and the set has 741 such files.
Fourteen of the 24 files are tests.
The folder `services/proxy/internal/gates/testdata/loops/healthy` now holds four healthy controls:

- `numbers.txt` has a list of 60 two-digit numbers, a grid of 9 by 9 numbers and nine similar assert lines.
- `separator.txt` has comment lines of 80 box-drawing characters and lines of 120 equal signs.
- `fixture-lines.txt` has equal fixture lines from `tool_background_test.go` and 12 lines of a score table.
- `test-table.txt` has 6,088 bytes of the table test in `tool_effect_test.go`, with the point where the first check cut it.

The first check cut all four controls, as answer text and as tool arguments. The changed check passes all four.

The archive could not show this cost. Only 4 fit and 3 held-out healthy streams reach 4,096 bytes.
The healthy public excerpts of the first comparison had 256 to 550 bytes. So the long window was never tested on long healthy text.
The tracked source files are now the healthy set for long text.

## Paired results

The [reference replay](loop-text-check-replay.md) defines the source files, labels, token boundaries and fit runs.
All 224 file digests matched Appendix A. We selected the excerpts before implementation. Commit `572a9ef8` recorded the decision rule and the public call cases.
The repository ignores recording files by default. The public stream excerpts entered Git later, after byte-for-byte comparison with the verified archive.
Commit `422e836c` fixed the text detector before the first held-out comparison.

The first check, at commit `1181b418`:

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

The changed check:

| Switch on | Four fit runs | Four held-out runs | Held-out texts absent from fit |
|---|---:|---:|---:|
| Streams | 1,096 | 1,049 | 215 |
| Labeled loops found | 34/40 | 24/26 | 3/3 |
| Early cuts / misses | 0 / 6 | 0 / 2 | 0 / 0 |
| Healthy streams cut | 0/1,056 | 0/1,023 | 0/212 |
| Tokens from onset to cut, median (range) | 281 (60–462) | 281 (84–281) | 279 (273–279) |
| Wasted tokens with switch off | 25,837 | 13,433 | 1,943 |
| Wasted tokens with switch on | 8,088 | 6,063 | 831 |
| Paired tokens saved | 17,749 | 7,370 | 1,112 |

The changed check was selected after the first held-out comparison. Its held-out results are therefore not a clean held-out test.
With the switch off, all 2,145 streams finished. The check missed all 66 labeled loops and cut no healthy stream.
Each row of the archive contributes once per switch position. The last column is a subset of the held-out runs.
Only two different loop texts occur in that column. Misses and early cuts receive zero credit for savings.
The totals exclude repair tokens. They measure the recorded output that follows a cut.
The historical check found 24 of 26 held-out loops and cut 7 of 1,023 healthy streams. Its median delay was 169 tokens for those loops.

## Checks and limits

Each candidate has separate histories for the answer and each tool call index. The detector checks fixed offsets of 32 bytes.
The repeat check stops the text when the last 256 bytes are copies of one unit of at most 64 bytes.
The counter check maps decimal digits to the same digit. It stops the text when the last 512 bytes are then copies of one unit of at most 16 bytes.

The changed check has these limits:

- A run of one symbol that fills 256 bytes is cut, for example about 86 box-drawing characters. The longest such run in the tracked files of commit `1181b418` has 198 bytes.
- Equal lines of at most 64 bytes are cut when their copies fill 256 bytes.
- Rows of at most 16 bytes that differ only in their digits are cut when they fill 512 bytes. An example is a list of more than about 128 two-digit numbers.
- The check misses a loop whose repeated unit is longer than 64 bytes. The long edit has a longer unit.
- The cut comes later than with the first check, so the check saves fewer tokens.

We searched for a long check that stops the long edit and passes the tracked files at commit `1181b418`. No setting did both.
The search used a scratch program that is not in the repository. It tried blocks of 16, 32 and 64 bytes.
It required 3, 4 or 5 occurrences of each block in the window, and shares of 1/2, 2/3, 3/4 and 7/8 of the blocks in the last 1,024 bytes.

- Each setting that stopped the long edit cut at least 6 healthy tracked files.
- No setting found a held-out loop that the short check missed. Each setting cut stream 5 of `84296fd/smallrung_toml-rep2` before its onset.
- With 16-byte blocks and three occurrences, the highest share of repeated blocks in the long edit was 0.703. Six healthy tracked files reached 0.703 to 0.750.
- The longest suffix that occurs three times has 214 bytes in the long edit. It is longer in 21 healthy tracked files, up to 425 bytes.
- The seven healthy archive streams of 4,096 bytes or more reached a share of at most 0.25.

So the long edit looks like a healthy test table to these measures. A different signal is necessary to stop it, for example the progress of the edit against the file.

The call check requires two consecutive completed executions in the current task, with distinct identifiers, matching arguments and equal visible results.
In the two recorded call examples, the check flagged the next write after two identical errors.
It passed the next write when the two results differed. Both proposals passed with the switch off.

The archive predates the endpoint. The replay sends each archived stream as one output channel. The public excerpts also exercise tool argument fragments.
The source labels come from 64 earlier detector cuts and two counting loops identified by reading. The long edit contains similar branches for different languages.
A cut under this label does not establish that abandoning the edit improves task delivery. Issue #1143 measures delivery with Level 1 enabled.

## The endpoint switch

The `LoopChecks` field of the chat route turns on both checks for requests with tools. No command sets the field.
Keep the switch off until a check passes the decision rule.
With the switch off, the route forwards each request as before and makes no extra engine call.
With the switch on, the route checks the answer text and the arguments of each call while the fragments arrive.
A cut closes the engine response. After a complete reply, the route compares its calls with the executions of the current task.
A loop failure uses the repair path of the form checks: one private message, at most two repairs, and the remaining token limit.
The repair message gives the reason. It does not quote the repeated output.
The route holds the answer text and the calls until selection. Thinking, progress, the finish reason and the requested usage pass as before.

The endpoint tests send the six public excerpts through the registered route, one token in each frame.
The tests add a thinking frame, a finish frame and a usage frame to each excerpt. The repair replies are scripted.
They cover both switch positions, complete and streamed replies, and the two public call cases with and without a new task.
With the switch on, the two counting excerpts produce one repair. The long edit and the three healthy excerpts produce one engine call.
A third loop exhausts the repair limit, and the route returns the check failure.
The archive comparison above calls the same Go functions as the route.

The route has these limits:

- The route counts the frames of a cut stream as its completion tokens. A llama.cpp server sends one token in each frame.
- Each user message starts a new task for the call check. A client continuation therefore also resets the count.

## Reproduce

From `services/proxy`, run the public replay in the regular proxy test suite.

```sh
go test -count=1 -v ./internal/gates
go test -count=1 -run '^TestLoop' -v ./internal/endpoint
```

From the repository root, replay the tracked source files of a commit as healthy text.

```sh
python3 -B scripts/research/loop_gate_replay.py --tracked-files cc887770
```

For the private comparison, arrange the 28 recording files for each run under a directory named for that run.
Set `archive` to the directory containing the eight run directories. From the repository root, run the following commands.

```sh
python3 -B scripts/research/loop_text_check.py --self-check
python3 -B scripts/research/loop_text_check.py "$archive"
python3 -B scripts/research/loop_gate_replay.py "$archive"
```

The last command verifies all digests and public stream excerpts before calling the same Go checks used by the public replay.
To measure the first check, put `services/proxy/internal/gates/loops.go` of commit `1181b418` in a copy of the repository and run the same commands there.
