# Loop replay inputs and decision rule

Freeze these cases before implementing the gate. Use the same input in both switch positions.

## Recorded excerpts

Each row in `streams.jsonl` starts at token one. Each string is one original `llm_token` fragment.
The two counting excerpts stop at token 512. The other excerpts include the recorded end.
The source names identify the run, recording and one-based stream number in the historical replay.
The count before the loop excludes the first token that overlaps the labeled onset. A null count means a healthy stream.

The old runner emitted a text envelope. For the endpoint replay, deliver its bytes as answer text or as one tool's argument fragments.
The channel names describe this adaptation. They do not identify a native client recording.
The counting streams change the line number on each repetition. The long edit contains a repeated suffix across a 347-character interval.
Under the amendment of 2026-12-11 below, the long edit is a healthy excerpt. The repeated suffix is text that two different language branches share. The excerpt repeats no completed unit.
The healthy examples contain repeated print statements and similar old and new text.

The call examples use two completed executions and the next proposal. The source turn numbers start at zero.
The tool names and arguments come from the recording. Result text uses the recorded error or the serialized result data.
We supplied the client message framing and call identifiers. Repairs in endpoint tests are scripted.

## Acceptance

Flag a matching proposal after two consecutive completed executions with equal visible results in the current task.
Use the same tool name and equivalent arguments. Count each execution once.

Use the 224 file digests in the historical report, its stream boundaries, its labels and its four fit runs.
Reserve the other four runs for one comparison after selecting the settings.
Report the held-out texts absent from the fit runs separately. Count each healthy stream once in each comparison.

A public loop must stop after its labeled onset and before its recorded end. Both counting excerpts must stop within the excerpt.
The named healthy controls must finish. Switching the gate off must let every stream finish.
The held-out healthy cut rate must be at most 1%. The gate must reduce the total wasted tokens on the same labeled loops.
Report early cuts and misses separately. Give early cuts no credit for savings.
Count all remaining recorded tokens as waste for misses. Report delay in original tokens.

Use the fit recordings to check short periodic suffixes and sustained repetition over a longer window.
Include counting sequences by comparing the shape of decimal digits.
If a candidate misses the decision rule, list the failed cases and keep the gate disabled.

## Amendment of 2026-12-11: the reading criterion for loop labels

The historical labels are the cuts of the 3.x detector, plus two loops found by reading.
A cut of that detector does not show that the stream repeats itself.
The ATLAS 4.0 plan defines the loop check as a check for an output stream that repeats itself (Part 3, section 3.10).
So each labeled loop is read again with this criterion:

- A stream is a loop when it repeats a unit that it already completed.
  The repeated unit is the same text, the same text with only digits changed, or a run of filler.
- A list of different items is not a loop, also when the items share a template.
- The onset is the first token of the first repeated copy.
- A cut stream with no repeat before its recorded end is not a loop.

The frozen decision rule above does not change. It applies to the labels of this criterion.
`scripts/research/loop_text_check.py` holds the corrections, and `docs/reports/4.0/loop-gate-replay.md` gives the reason for each one.

## Amendment of 2026-12-11: a fresh comparison on Phase 0 records

The four held-out runs of the part Acceptance have had three comparisons, and two of their labels changed after a result.
So no new result on the historical archive can pass the frozen rule.
This amendment freezes one comparison on recordings that no earlier comparison used. It does not change the text above.

### Record sets

The fresh set comes from these 28 Phase 0 record sets on the evaluation server:

- `phase0-gf258/before-harness-fix/calibration`, `phase0-gf258/before-harness-fix/smoke`, `phase0-gf258/calibration`,
  `phase0-gf258/round0/smoke`, `phase0-gf258/round1/calibration`, `phase0-gf258/round1/smoke`,
  `phase0-gf258/selected-calibration` and `phase0-gf258/smoke`
- `phase0-gf551/A`, `phase0-gf551/B` and `phase0-gf551/C`
- `phase0-gf551-restart/A`, `phase0-gf551-restart/B` and `phase0-gf551-restart/C`
- `phase0-gf556/v1`, `phase0-gf556/v2` and `phase0-gf556/v3`
- `phase0-gf580/p0-5-records/A`, `phase0-gf580/p0-5-records/B`, `phase0-gf580/p0-5-records/C`,
  `phase0-gf580/records` and `phase0-gf580/records2`
- `phase0-gf649/c1` to `phase0-gf649/c6`

### Streams

- A reply is a row of `requests/<run>.jsonl`, for each run of `runs.jsonl`, that has a count of completion tokens.
- A stream is the answer text of one reply (channel `answer`), or the arguments of one tool-call index of one reply
  (channel `arguments`). Reasoning text is not a stream.
- The fragments of a stream are the non-empty delta strings of its stream frames, in order.
- Streams with the same channel and the same text count one time. The first copy keeps its fragments.
  The order is the folder name, the order of `runs.jsonl`, the line order, then the answer before the tool-call indexes in rising order.
- The name of a stream is `<record set>/<run>/<line>/answer` or `<record set>/<run>/<line>/arguments/<index>`.
  The line is one-based.

`scripts/research/loop_gate_replay.py --phase0-streams` makes the streams file. It found 15,192 streams and 4,382 distinct streams
(732 answer, 3,650 arguments). The distinct streams have 1,239,977 fragments.
The SHA-256 of the streams file is `8e869daef4519e40de5da1130dda3bef440c07eef7ccbd74c491e54771e2cfcb`.

### Read set

A distinct stream is in the read set when one of these is true:

- A copy of the stream ends with the finish reason `length`: the output limit.
- The reference check fires on the kept copy, and the stream has 700 fragments or more (`LONG_TOKENS`).
  The reference check is the setting of `docs/reports/4.0/loop-text-check-replay.md`:
  a tail of 250 characters, a compression ratio of 3 or more, or 6 repeats or more.

The read set has 139 streams (34 answer, 105 arguments).

### Labels

A person reads each stream of the read set and labels it by the reading criterion of the amendment above.
Each labels row has the stream name, `loop` (true or false) and `start`: the character of the first repeated copy, or null.
The onset is the number of fragments that end at or before the start character.
Each stream outside the read set is healthy.
The labels file stays private. A commit before the run gives its SHA-256 and its counts.

### Checked code

The checked code is the Go files of `services/proxy/internal/gates` at the commit of this amendment.
The blob hash of `loops.go` is `e80cd81a54f2b65a936103bc347b7c96b80fc806`.
The blob hash of `repeated_call.go` is `3f838e10dafde77ea4e8d03f43d10d29a72e1c71`.
No session ran `loops.go` on these streams before this amendment.

### Decision

The sentences of the part Acceptance apply, with the fresh set in the place of the held-out runs:

- A labeled loop must stop after its onset and before its end. Switching the gate off must let every stream finish.
- The healthy cut rate must be at most 1% of the healthy distinct streams.
- The gate must reduce the total wasted fragments on the labeled loops.
- Report early cuts and misses separately. Give early cuts no credit for savings.
- Count all remaining fragments of a miss as waste. Report the delay in original fragments.
- If the gate misses the decision rule, list the failed cases and keep the gate disabled.

`scripts/research/loop_gate_replay.py --phase0 STREAMS LABELS` runs the comparison.
There is one run only. No setting and no label changes after it, and no second run uses the fresh set.
A run that stops with an error before its table prints does not count.
When no stream has the label loop, the result is "not decidable".
