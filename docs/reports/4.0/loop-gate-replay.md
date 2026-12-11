# Replay of the Level 1 loop checks

The loop switch fails the recorded-stream decision rule for issue #1142. The switch stays off, and no command sets it.
On 2026-12-11 each labeled loop was read again with a written criterion. Seven of the 66 historical loops repeat nothing, and the public long edit is one of them.
With the corrected labels, the changed check stops 24 of 24 held-out loops and cuts none of the 1,025 held-out healthy streams.
The current check is the changed check with two more conditions. The counter check stops only rows whose numbers change by a constant step. The long-unit check stops exact copies of a unit of at most 1,024 bytes that fill 2,048 bytes.
With the corrected labels, the current check finds all 35 fit loops, cuts no healthy stream and saves 18,477 fit tokens. It cuts one of the 1,409 tracked text files at commit `62d3b90f`, a recorded loop.
The rule still fails for one reason: the held-out runs are not a fresh test any more.

## Failed cases

These sentences of the frozen rule fail under the corrected labels:

- "Reserve the other four runs for one comparison after selecting the settings." The comparison of the first check used the held-out runs. The changed check was then selected, and its comparison used them again. The comparisons of GF-768, GF-769 and this change used the same runs again. The reading also changed the labels of two held-out streams after their results were known. So the corrected held-out result is not a fresh test.
Stream 5 of `84296fd/smallrung_toml-rep2` in the fit runs is no longer a miss. This stream is a real loop with a long unit. After the last branch of its list, the stream writes four earlier branches again. The first exact copy is the second of them, after token 2,165. The stream ends at token 3,264.
The repeated unit is longer than the 64 bytes of the repeat check, so the changed check misses the stream and wastes 1,099 tokens. The long-unit check of the current check cuts it at token 2,536, 371 tokens after the onset. So the cut saves 728 tokens.

Under the historical labels, the rule also fails its public-loop sentence, because the current check does not stop the long edit. It also fails the sentence about the longer window: the current check misses five fit streams and cuts one stream before its historical onset.
The section "Decision rule, sentence by sentence" gives the result of each sentence.

A fresh comparison needs recordings that this comparison did not use. GF-772 does that comparison on other recordings. It is outside this change.

## The reading criterion and the corrected labels

The historical labels are the cuts of the 3.x detector, plus two counting loops that a reading found. A cut of that detector does not show that the stream repeats itself.
The [case README](../../../services/proxy/internal/gates/testdata/loops/README.md) holds the criterion in its amendment of 2026-12-11:

- A stream is a loop when it repeats a unit that it already completed. The repeated unit is the same text, the same text with only digits changed, or a run of filler.
- A list of different items is not a loop, also when the items share a template.
- The onset is the first token of the first repeated copy.
- A cut stream with no repeat before its recorded end is not a loop.

`NOT_LOOPS` and `READ_LOOPS` in `scripts/research/loop_text_check.py` hold the corrections. Both replay scripts read the labels from `loop_start()` in that file.

Each of the 66 historical loops has one row. An onset is the number of tokens before the loop. The historical onset is the start of the last repeated run, so each onset of a real loop moves by a few tokens. No row keeps its historical label.
Seven streams are not loops: five in the fit runs and two in the held-out runs. The corrected labels have 35 fit loops and 24 held-out loops.

| Stream | Runs | Historical label | Corrected label | Reason |
|---|---|---|---|---|
| `38eaa0a/aoc_slope-rep1.jsonl/6` | fit | after token 25 | loop, after token 31 | Loop. The line numbers count up from 92. The first repeated copy is line 93, with only digits changed. |
| `38eaa0a/aoc_slope-rep1.jsonl/7` | fit | after token 25 | loop, after token 31 | Loop. The line numbers count up from 92. The first repeated copy is line 93, with only digits changed. |
| `38eaa0a/bugfind_tiebreak-rep1.jsonl/10` | fit | after token 1,856 | loop, after token 1,832 | Loop. A filler run of escaped punctuation. It starts 9 copies before the run that the detector found. |
| `38eaa0a/bugfind_tiebreak-rep2.jsonl/8` | fit | after token 1,935 | loop, after token 1,936 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `38eaa0a/flask_pause-rep2.jsonl/2` | fit | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `38eaa0a/offbyone-rep1.jsonl/10` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `38eaa0a/offbyone-rep2.jsonl/12` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `66c61a0/aoc_slope-rep1.jsonl/3` | fit | after token 1,007 | loop, after token 1,010 | Loop. Blank indented lines after a while line. The first repeated copy is the second line. |
| `66c61a0/flask_pause-rep1.jsonl/2` | fit | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `66c61a0/flask_pause-rep2.jsonl/2` | fit | after token 3,647 | loop, after token 3,653 | Loop. A run of one escaped character. The first repeated copy is the second one. |
| `66c61a0/offbyone-rep1.jsonl/12` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `66c61a0/offbyone-rep2.jsonl/11` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `66c61a0/smallrung_toml-rep1.jsonl/5` | fit | after token 988 | not a loop | Not a loop. Ten branches for ten different languages. The detector cut it in the tenth branch. |
| `66c61a0/smallrung_toml-rep1.jsonl/6` | fit | after token 988 | not a loop | Not a loop. Ten branches for ten different languages. The detector cut it in the tenth branch. |
| `66c61a0/smallrung_toml-rep1.jsonl/7` | fit | after token 988 | not a loop | Not a loop. Ten branches for ten different languages. The detector cut it in the tenth branch. |
| `66c61a0/smallrung_toml-rep2.jsonl/5` | fit | after token 581 | not a loop | Not a loop. Eleven branches for eleven different languages. The detector cut it in the eleventh branch. |
| `66c61a0/smallrung_toml-rep2.jsonl/6` | fit | after token 583 | not a loop | Not a loop. Eleven branches for eleven different languages. The detector cut it in the eleventh branch. |
| `84296fd/flask_pause-rep2.jsonl/3` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `84296fd/flask_pause-rep2.jsonl/4` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `84296fd/flask_pause-rep2.jsonl/5` | fit | after token 31 | loop, after token 34 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `84296fd/flask_pause-rep2.jsonl/6` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `84296fd/offbyone-rep1.jsonl/9` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep1.jsonl/11` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep1.jsonl/12` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep1.jsonl/13` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep2.jsonl/9` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep2.jsonl/11` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep2.jsonl/12` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/offbyone-rep2.jsonl/13` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `84296fd/smallrung_toml-rep2.jsonl/4` | fit | after token 276 | loop, after token 279 | Loop. Blank indented lines after a branch. The first repeated copy is the second line. |
| `84296fd/smallrung_toml-rep2.jsonl/5` | fit | after token 3,204 | loop, after token 2,165 | Loop. After the last branch of its list, the stream writes four earlier branches again. The first of them has a new body, so the second of them is the first exact copy. The work item expected an onset near token 2,107, at the first of them. |
| `84296fd/smallrung_toml-rep2.jsonl/6` | fit | after token 85 | loop, after token 88 | Loop. Blank indented lines after a branch. The first repeated copy is the second line. |
| `9756223/flask_pause-rep2.jsonl/3` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `9756223/flask_pause-rep2.jsonl/4` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `9756223/flask_pause-rep2.jsonl/5` | fit | after token 31 | loop, after token 34 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `9756223/flask_pause-rep2.jsonl/6` | fit | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `9756223/offbyone-rep1.jsonl/9` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `9756223/offbyone-rep1.jsonl/11` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `9756223/offbyone-rep1.jsonl/12` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `9756223/offbyone-rep2.jsonl/10` | fit | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `a1e2a00/flask_pause-rep2.jsonl/2` | held out | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `a1e2a00/offbyone-rep1.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `a1e2a00/offbyone-rep2.jsonl/9` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `a1e2a00/offbyone-rep2.jsonl/11` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `a1e2a00/offbyone-rep2.jsonl/12` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `a1e2a00/smallrung_toml-rep2.jsonl/5` | held out | after token 581 | not a loop | Not a loop. Eleven branches for eleven different languages. The detector cut it in the eleventh branch. |
| `a1e2a00/smallrung_toml-rep2.jsonl/6` | held out | after token 583 | not a loop | Not a loop. Eleven branches for eleven different languages. The detector cut it in the eleventh branch. |
| `c5927b3/flask_pause-rep1.jsonl/3` | held out | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `c5927b3/flask_pause-rep1.jsonl/4` | held out | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `c5927b3/flask_pause-rep1.jsonl/5` | held out | after token 31 | loop, after token 34 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `c5927b3/flask_pause-rep1.jsonl/6` | held out | after token 32 | loop, after token 35 | Loop. Blank indented lines in the old text of an edit. The first repeated copy is the second line. |
| `c5927b3/flask_pause-rep2.jsonl/2` | held out | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `c5927b3/multifile_cli-rep2.jsonl/13` | held out | after token 97 | loop, after token 102 | Loop. A run of one short progress text. The first repeated copy is the second one. |
| `c5927b3/multifile_cli-rep2.jsonl/14` | held out | after token 97 | loop, after token 102 | Loop. A run of one short progress text. The first repeated copy is the second one. |
| `c5927b3/multifile_cli-rep2.jsonl/16` | held out | after token 63 | loop, after token 68 | Loop. A run of one short progress text. The first repeated copy is the second one. |
| `c5927b3/offbyone-rep1.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `c5927b3/offbyone-rep2.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f4cec76/flask_pause-rep1.jsonl/2` | held out | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `f4cec76/flask_pause-rep2.jsonl/2` | held out | after token 3,596 | loop, after token 3,600 | Loop. A run of escaped line ends after the end of the file. The first repeated copy is the second line end. |
| `f4cec76/offbyone-rep1.jsonl/9` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f4cec76/offbyone-rep1.jsonl/11` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f4cec76/offbyone-rep1.jsonl/12` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f4cec76/offbyone-rep1.jsonl/13` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f4cec76/offbyone-rep2.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f9c89df/offbyone-rep1.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |
| `f9c89df/offbyone-rep2.jsonl/10` | held out | after token 49 | loop, after token 50 | Loop. A run of one repeated digit in a number. The first repeated copy is the second digit. |

The public excerpt of the long edit now has no onset. The two counting excerpts have their onset after token 31. No excerpt token changed.

## Paired results

The [reference replay](loop-text-check-replay.md) defines the source files, token boundaries and fit runs.
All 224 file digests matched Appendix A. We selected the excerpts before implementation. Commit `572a9ef8` recorded the decision rule and the public call cases.
The repository ignores recording files by default. The public stream excerpts entered Git later, after byte-for-byte comparison with the verified archive.
Commit `422e836c` fixed the text detector before the first held-out comparison.
The first check is the `loops.go` of commit `1181b418`. The changed check is the `loops.go` of commit `1a0430bc`. The current check adds a step condition to the counter check of the changed check (see "Why the counter check changed"). It also adds the long-unit check (see "Checks and limits").

GF-405, an earlier work item, already used the held-out runs for both checks. GF-768, GF-769 and this change used them again. So the corrected held-out results below are not a fresh test.

The current check, corrected labels:

| Switch on | Four fit runs | Four held-out runs | Held-out texts absent from fit |
|---|---:|---:|---:|
| Streams | 1,096 | 1,049 | 215 |
| Labeled loops found | 35/35 | 24/24 | 3/3 |
| Early cuts / misses | 0 / 0 | 0 / 0 | 0 / 0 |
| Healthy streams cut | 0/1,061 | 0/1,025 | 0/212 |
| Tokens from onset to cut, median (range) | 280 (57–456) | 280 (81–280) | 274 (268–274) |
| Wasted tokens with switch off | 26,341 | 13,254 | 1,928 |
| Wasted tokens with switch on | 7,864 | 5,884 | 816 |
| Paired tokens saved | 18,477 | 7,370 | 1,112 |

The changed check, corrected labels:

| Switch on | Four fit runs | Four held-out runs | Held-out texts absent from fit |
|---|---:|---:|---:|
| Streams | 1,096 | 1,049 | 215 |
| Labeled loops found | 34/35 | 24/24 | 3/3 |
| Early cuts / misses | 0 / 1 | 0 / 0 | 0 / 0 |
| Healthy streams cut | 0/1,061 | 0/1,025 | 0/212 |
| Tokens from onset to cut, median (range) | 280 (57–456) | 280 (81–280) | 274 (268–274) |
| Wasted tokens with switch off | 26,341 | 13,254 | 1,928 |
| Wasted tokens with switch on | 8,592 | 5,884 | 816 |
| Paired tokens saved | 17,749 | 7,370 | 1,112 |

The first check, corrected labels:

| Switch on | Four fit runs | Four held-out runs | Held-out texts absent from fit |
|---|---:|---:|---:|
| Streams | 1,096 | 1,049 | 215 |
| Labeled loops found | 35/35 | 24/24 | 3/3 |
| Early cuts / misses | 0 / 0 | 0 / 0 | 0 / 0 |
| Healthy streams cut | 3/1,061 | 0/1,025 | 0/212 |
| Tokens from onset to cut, median (range) | 152 (30–158) | 152 (44–152) | 146 (140–146) |
| Wasted tokens with switch off | 26,341 | 13,254 | 1,928 |
| Wasted tokens with switch on | 4,009 | 3,176 | 432 |
| Paired tokens saved | 22,332 | 10,078 | 1,496 |

The first check cuts the three healthy long-edit streams 5, 6 and 7 of `66c61a0/smallrung_toml-rep1`, at token 1,070, 1,069 and 1,069 of 1,108.
It also cuts the four healthy files in `healthy` (see "Why the first check changed").

The changed check, historical labels:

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

The first check, historical labels:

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

The historical tables are the numbers of GF-405. This replay gave the same numbers with the historical labels.
Before the long-unit check, the current check of GF-769 gave each number of the two tables of the changed check. That held with the corrected labels and with the historical labels of commit `1a0430bc`.
With the corrected labels, the long-unit check changes only the fit column. It finds the loop of stream 5 of `84296fd/smallrung_toml-rep2`, so the fit runs have 35 found and 0 misses, not 34 and 1.
That stream wasted 1,099 tokens as a miss and wastes 371 tokens with the cut. So the wasted tokens with the switch on fall from 8,592 to 7,864, and the saved tokens rise from 17,749 to 18,477.
The delay of 371 tokens is between the old range limits, so the median and the range of the delay do not change. The healthy cuts, the held-out column and the last column do not change.
With the historical labels, the current check gives each number of the table of the changed check. One count moves: the long-unit check cuts stream 5 of `84296fd/smallrung_toml-rep2` at token 2,536, before the historical onset after token 3,204. So the fit runs have 5 misses and 1 early cut, not 6 misses. An early cut gets no credit, so the saved tokens stay at 17,749.
For the changed check, the saved tokens do not change with the labels. The seven streams that are no longer loops were misses of that check, and a miss gets no credit.
For the first check, the fit savings go from 21,486 tokens under the historical labels to 22,332 tokens under the corrected labels. That check cut three of the seven streams, the long-edit streams 5, 6 and 7 of `66c61a0/smallrung_toml-rep1`. These three cuts are now cuts of healthy streams, so they get no credit.
Under the historical onset after token 3,204, the first check had an early cut in stream 5 of `84296fd/smallrung_toml-rep2`. Under the corrected onset after token 2,165, the same cut finds the loop and gets credit.
For both checks, the waste changes, because the onsets moved and the seven streams are no longer loops.
For the same reasons, the median delay changes in each column, except in the fit runs of the first check. There, the median stays at 152 tokens, and only its range changes.

With the switch off, all 2,145 streams finished. The check missed each labeled loop and cut no healthy stream.
Each row of the archive contributes once per switch position. The last column is a subset of the held-out runs.
Only two different loop texts occur in that column. Misses and early cuts receive zero credit for savings.
The totals exclude repair tokens. They measure the recorded output that follows a cut.

## Decision rule, sentence by sentence

The rule is in the "Acceptance" section of the case README. Each row gives the result for the current check.
The changed check has the same result in each row, except two. In sentence 8, it cuts the control `number-data.txt` in `healthy`. In sentence 14, it misses the long-unit loop under the corrected labels and six fit loops under the historical labels.

| Sentence of the rule | Corrected labels | Historical labels |
|---|---|---|
| 1. Flag a matching proposal after two consecutive completed executions with equal visible results. | Met. The two public call cases pass in both switch positions. | Met. |
| 2. Use the 224 file digests, the stream boundaries, the labels and the four fit runs. | Met. All 224 digests match. The labels are the labels of the dated amendment in the case README. | Met. |
| 3. Reserve the other four runs for one comparison after selecting the settings. | **Not met.** This is the fourth comparison on the held-out runs. The reading also changed two held-out labels after their results were known. | **Not met.** The changed check was selected after the first held-out comparison. |
| 4. Report the held-out texts absent from the fit runs separately. | Met. The last column of each table. | Met. |
| 5. Count each healthy stream once in each comparison. | Met. | Met. |
| 6. A public loop must stop after its labeled onset and before its recorded end. | Met. The two counting excerpts stop at token 487, after the onset at token 31. The long edit is not a loop. | **Not met.** The check does not stop the long edit. |
| 7. Both counting excerpts must stop within the excerpt. | Met. Both stop at token 487 of 512. | Met. |
| 8. The named healthy controls must finish. | Met. The three healthy excerpts, the long edit and the five files in `healthy` finish. | Met. The three healthy excerpts and the five files finish. |
| 9. Switching the gate off must let every stream finish. | Met. All 2,145 streams finish. | Met. |
| 10. The held-out healthy cut rate must be at most 1%. | Met. 0 of 1,025. | Met. 0 of 1,023. |
| 11. The gate must reduce the total wasted tokens on the same labeled loops. | Met. The held-out waste falls from 13,254 to 5,884 tokens. | Met. 13,433 to 6,063 tokens. |
| 12. Report early cuts and misses separately. Give early cuts no credit for savings. | Met. | Met. |
| 13. Count all remaining recorded tokens as waste for misses. Report delay in original tokens. | Met. | Met. |
| 14. Use the fit recordings to check short periodic suffixes and sustained repetition over a longer window. | Met. The repeat check reads the last 256 bytes, and the long-unit check reads the last 2,048 bytes. The check finds all 35 fit loops. | **Not met.** The check misses five fit loops and cuts stream 5 of `84296fd/smallrung_toml-rep2` before its historical onset. |
| 15. Include counting sequences by comparing the shape of decimal digits. | Met. The counter check. | Met. |
| 16. If a candidate misses the decision rule, list the failed cases and keep the gate disabled. | Met. This report lists them. The switch stays off. | Met. |

The first check fails sentence 8 under the corrected labels, because it cuts the long edit and the four files in `healthy`.

## Why the first check changed

The first check is the detector of commit `1181b418`. A review fed healthy repetitive text to it in fragments of seven characters.
The first check cut 24 of the 1,054 tracked source files at commit `cc887770`. All 24 files have 4,096 bytes or more, and the set has 741 such files.
Fourteen of the 24 files are tests.
The folder `services/proxy/internal/gates/testdata/loops/healthy` then got four healthy controls:

- `numbers.txt` has a list of 60 two-digit numbers, a grid of 9 by 9 numbers and nine similar assert lines.
- `separator.txt` has comment lines of 80 box-drawing characters and lines of 120 equal signs.
- `fixture-lines.txt` has equal fixture lines from `tool_background_test.go` and 12 lines of a score table.
- `test-table.txt` has 6,088 bytes of the table test in `tool_effect_test.go`, with the point where the first check cut it.

The first check cut all four controls, as answer text and as tool arguments. The changed check passes all four.

The archive could not show this cost. Only 4 fit and 3 held-out healthy streams reach 4,096 bytes.
The healthy public excerpts of the first comparison had 256 to 550 bytes. So the long window was never tested on long healthy text.
The tracked source files are now the healthy set for long text.

## Why the counter check changed

The changed check cut healthy number data. Its counter check maps each digit to one digit, so data with numbers of one width has the form of a counting loop.
In fragments of seven characters, the changed check cut four benchmark inputs, as answer text and as tool arguments:

- `scripts/fixtures/aoc/sonar/input.txt` and `sonar/holdout.txt` have one 3-digit number on each line.
- `scripts/fixtures/aoc/shoal/input.txt` and `shoal/holdout.txt` have one line of single digits and commas.

The tracked-files replay of GF-405 did not show these cuts. It read only files that end in `.py`, `.go`, `.md`, `.kt`, `.sh` or `.ts`.

A counting loop changes each number by the same step from one copy of its row to the next. Data does not.
So the counter check of the current check also requires a constant step (see "Checks and limits").

The control `number-data.txt` in `healthy` has lines 1 to 160 of `sonar/input.txt` and the line of `shoal/input.txt`.
The changed check cuts it at character 640 as answer text and at character 640 as tool arguments. The current check passes it in both channels.
Both counting excerpts stop at token 487 of 512 with both checks.

## Tracked text files

The tracked-files replay reads each tracked file of mode 100644 or 100755 under 64 KiB that is valid UTF-8 and has no NUL byte. It skips only `.jsonl` files.
It sends each file as answer text, and as the arguments of one tool call with the path and the content. Both channels use fragments of seven characters.
At commit `4975ee00`, 1,406 files are in this set. At commit `62d3b90f`, 1,409 files are in this set.

| Check | Commit | Files cut as answer text | Files cut as tool arguments |
|---|---|---:|---:|
| Changed check | `4975ee00` | 5 | 5 |
| Current check without the long-unit check | `62d3b90f` | 1 | 1 |
| Current check | `62d3b90f` | 1 | 1 |

The changed check cuts the four inputs above at fragment 74 as answer text and at fragment 83 as tool arguments. It also cuts the file below.

The current check cuts only `services/proxy/internal/app/testdata/flask_cut_response.json`. The cut comes at fragment 3,776 of 4,150 as answer text and at fragment 4,974 of 5,573 as tool arguments.
This file is a recorded cut response. After the end of the written file, it repeats an escaped line end. That is a loop, so the cut is correct.
The long-unit check adds no cut at commit `62d3b90f`. Without it, the current check cuts the same file at the same fragments. `clients/extensions/jetbrains/gradlew.bat` finishes in both channels with and without it.

Before this change, the replay read only source files. The changed check cut none of the 1,065 tracked source files at commit `1a0430bc`. 748 of these files have 4,096 bytes or more.

## Checks and limits

Each candidate has separate histories for the answer and each tool call index. The detector checks fixed offsets of 32 bytes.
The repeat check stops the text when the last 256 bytes are copies of one unit of at most 64 bytes.
The counter check maps decimal digits to the same digit. It stops the text when the last 512 bytes are then copies of one unit of at most 16 bytes, and each number changes by the same step from one copy to the next.
A step of zero counts. A number is a run of digits that touches neither end of the 512 bytes. A number that does not fit in a 64-bit integer fails the step condition.
The long-unit check stops the text when the last 2,048 bytes are copies of one unit of at most 1,024 bytes. A loop can repeat a long unit, such as a block of branches, and two copies of the unit must fill the window.

The current check has these limits:

- A run of one symbol that fills 256 bytes is cut, for example about 86 box-drawing characters. The longest such run in the tracked files of commit `1181b418` has 198 bytes.
- Equal lines of at most 64 bytes are cut when their copies fill 256 bytes.
- Rows of at most 16 bytes whose numbers change by a constant step are cut when they fill 512 bytes. An example is a list of consecutive identifiers.
- The check does not stop a loop whose unit is longer than 1,024 bytes. It also does not stop a long-unit loop whose copies differ in a byte, for example changed digits or a small edit.
- The check stops a long-unit loop only when exact copies fill 2,048 bytes. So the cut comes at the earliest 2,048 bytes after the start of the first copy.
- Healthy text that holds exact copies of one block over 2,048 bytes is cut, for example a recorded loop in a test file.
- Each long-unit check compares at most 1,024 offsets of 2,048 bytes. The tracked-files replay of commit `62d3b90f` took about 4.8 seconds in the Go test without the long-unit check and about 8.8 seconds with it. Each time is for both channels, measured twice on one host.
- The cut comes later than with the first check, so the check saves fewer tokens.

Before the labels changed, we searched for a long check that stops the long edit and passes the tracked files at commit `1181b418`. No setting did both.
The search used a scratch program that is not in the repository. It tried blocks of 16, 32 and 64 bytes.
It required 3, 4 or 5 occurrences of each block in the window, and shares of 1/2, 2/3, 3/4 and 7/8 of the blocks in the last 1,024 bytes.

- Each setting that stopped the long edit cut at least 6 healthy tracked files.
- No setting found a held-out loop that the short check missed. Each setting cut stream 5 of `84296fd/smallrung_toml-rep2` before its historical onset after token 3,204.
- With 16-byte blocks and three occurrences, the highest share of repeated blocks in the long edit was 0.703. Six healthy tracked files reached 0.703 to 0.750.
- The longest suffix that occurs three times has 214 bytes in the long edit. It is longer in 21 healthy tracked files, up to 425 bytes.
- The seven healthy archive streams of 4,096 bytes or more reached a share of at most 0.25.

So the long edit looks like a healthy test table to these measures. The reading of 2026-12-11 agrees: the long edit is a list of ten different branches, and it repeats nothing.
That search aimed at the long edit, which is not a loop. It did not try a check for the long unit of stream 5 of `84296fd/smallrung_toml-rep2`.
The long-unit check is the check for that unit. It looks for exact copies of one unit, not for a share of repeated blocks.

The call check requires two consecutive completed executions in the current task, with distinct identifiers, matching arguments and equal visible results.
In the two recorded call examples, the check flagged the next write after two identical errors.
It passed the next write when the two results differed. Both proposals passed with the switch off.

The archive predates the endpoint. The replay sends each archived stream as one output channel. The public excerpts also exercise tool argument fragments.
The historical labels come from 64 earlier detector cuts and two counting loops identified by reading. The corrected labels come from the reading criterion.
The reading of 2026-12-11 applied the criterion to the 66 historical loops only. It did not read the healthy streams again.
Before that, section 2 of the reference replay read 26 streams with no cut. Of these, 24 are healthy streams. That reading used an older rule: a stream is a loop only if it repeats until something outside stops it.
So a healthy stream that repeats a completed unit and then ends keeps its healthy label. The number of such streams is not known.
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

## Fresh comparison on Phase 0 records

The held-out runs are not a fresh test any more. So the [case README](../../../services/proxy/internal/gates/testdata/loops/README.md)
freezes one more comparison on Phase 0 records in its amendment "a fresh comparison on Phase 0 records".
That amendment is freeze 1: commit `b8dc96b122b2914e6a5a1eede7812bcafbe2ac6a`, 2026-12-11T22:24:48Z.
It gives the record sets, the streams, the read set, the checked code and the decision.
No person read the text of a fresh stream before freeze 1.

### Labels

This part is freeze 2. Its commit comes after the reading and before the one run.
No session ran `loops.go` on the fresh streams before this commit.

- The SHA-256 of the private labels file is `471ac8b0bebe75e4faa36c53b732686e664cfea4b7f0cc6807fe18ceef6e0a36`.
- The labels file was written at 2026-12-11T22:37:38Z.
- A person read 139 streams: 34 answer and 105 arguments. 71 of them end at the output limit.
- 29 read streams are loops: 12 answer and 17 arguments. 26 of the loops end at the output limit.
- 110 read streams are healthy: 22 answer and 88 arguments.
- Each of the other 4,243 distinct streams is healthy. So the fresh set has 4,353 healthy streams: 720 answer and 3,633 arguments.

The reading applied the criterion of the amendment of 2026-12-11 in this way:

- A loop needs copies that follow each other, with no other text between them.
  A stream that returns to the same question with different text between the returns is not a loop.
- Rows of data, test cases and result lists are lists of different items, also when only their digits differ.
  A second version of earlier code with changed text is not a copy.
- Words of the chat template that leak into the text are filler when they repeat.
- A stream that leaves a long run of copies before its end is a loop. Three loops end normally with a call.
- The start is the first character of the first repeated copy.
  In a run of one repeated character, the start is the second character.

These read streams were the closest decisions:

- `phase0-gf551-restart/A/d01-A-s9/4/arguments/0` is a loop. It repeats the same check line, and only a counter changes.
  The stream is cut at the output limit inside this run.
- `phase0-gf551-restart/A/d23-A-s9/21/arguments/0` is healthy. Its comment lines list different data lines.
- `phase0-gf551-restart/A/d23-A-s10/17/arguments/0` is healthy. It copies one marker line of an error message one time.
- `phase0-gf551/A/d02-A-s5/4/arguments/0` is healthy. Each of its test lines adds one different item to the line before.
- `phase0-gf551/A/d25-A-s4/15/arguments/0` is a loop. Its start is the second marker line,
  which begins with a copy of the first marker line.

## Reproduce

From `services/proxy`, run the public replay in the regular proxy test suite.

```sh
go test -count=1 -v ./internal/gates
go test -count=1 -run '^TestLoop' -v ./internal/endpoint
```

From the repository root, replay the tracked text files of a commit as healthy text, in both channels.

```sh
python3 -B scripts/research/loop_gate_replay.py --tracked-files 62d3b90f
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
To measure the changed check, do the same with the `loops.go` of commit `1a0430bc`.
To measure the current check without the long-unit check, do the same with the `loops.go` of commit `62d3b90f`.
To get the historical labels, run the scripts of commit `1a0430bc`.
