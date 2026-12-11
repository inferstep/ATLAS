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
