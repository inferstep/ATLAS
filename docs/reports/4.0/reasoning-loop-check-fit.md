# A loop check setting for reasoning text, fitted and tested on held-out records

The reasoning text is the thinking text that the engine sends as `reasoning_content`.
[The reasoning loop count](reasoning-loop-count.md) measured loops in the reasoning text of the Phase 0 records (the records of the first phase of the ATLAS 4.0 plan).
In the main set, visible and read loops use 4.00 %, 7.44 % and 4.06 % of the generated tokens of arms A, B and C, with title requests left out.
The reference setting of [the text check replay](loop-text-check-replay.md) (tail 250, ratio 3, repeats 6) was fitted on answer streams, not on reasoning.
On reasoning text, it fires on 10.1 % to 11.5 % of the healthy replies, and it fires early on 26 of 35 visible loops.

This report fits one setting of the same text check on one split of the records, and tests it once on a held-out split.
The result tells the item for the Level 1 loop gates (row 2.5c of the plan, Part 8) if a setting for reasoning text passes.

The script is [`scripts/research/reasoning_loop_fit.py`](../../../scripts/research/reasoning_loop_fit.py).
It uses CPU only, the standard library only and no network. It runs on Python 3.9.
It imports the label rule from `reasoning_loop_count.py`, the text check and the fit from `loop_text_check.py`,
and the reading of a recorded stream from `phase0_silent_replies.py`. It does not change these scripts.
Its output gives counts, identifiers and hashes only.

## Rule

This part is frozen. It is the rule of the plan, with no change.
The commit that adds this part and the script comes before the fit run and before any count on the test split.

### Replies and labels

- Reply and reasoning text: as in [the reasoning loop count](reasoning-loop-count.md).
  The reasoning text is the joined reasoning parts of `delivered_parts`. One delivered part counts as one token.
- Left out of both splits: title requests (the system message is equal to `services/proxy/internal/endpoint/profiles/title-2.2.7.txt`),
  replies with no reasoning, and silent loops. The report gives the fires on silent loops as a side count.
- Labels: the label rule of `reasoning_loop_count.py`, with no change. A reply with reasoning and no label is healthy.

### Splits

- Fit split: the main set of the reasoning loop count, `~/phase0-gf551-restart/A`, `B` and `C`, with each reply as that report counts it.
  Read loops come from the labels file of that report (108 rows, SHA-256 `e330f30d4ac241807a41cb463ee45a578d1e36fe379d0960dc91122266126ced`).
- Test split: `~/phase0-gf551/A`, `B` and `C` (the first attempt of P0-5, the Gate G0 collection of Phase 0) and `~/phase0-gf258/calibration` (the calibration set of Phase 0).
  Each distinct reasoning text counts once. A text that is equal to a reasoning text of the fit split is dropped.
  Read loops come from the test labels file (see [Test labels](#test-labels)).

### Fit

`set_limits` of `loop_text_check.py` on the fit split picks one setting (tail, ratio, repeats).
That is the setting with the most found loops and with false alarms on 1 % or less of the healthy replies.
There is no other family, grid or criterion. The grid is the grid of `loop_text_check.py` as it is:
tails of 250, 500 and 1,000 characters, ratio 2.0 to 10.0 in steps of 0.25, and repeats 4 to 60 in steps of 2.

### Reproduction check

Before the fit, the script checks the labels file of the fit split (108 rows and the SHA-256 above), and stops on a difference.
Then it runs the reference setting (tail 250, ratio 3, repeats 6) on the fit split. The counts must be equal to the counts of the reasoning loop count:
32 visible loops and 18 read loops; read loops early 13, found 1 and missed 4; fires on 275 of 2,610 healthy replies.

### Decision

The result is pass when both lines are true on the test split:

1. The setting fires on 1.0 % or less of the healthy replies.
2. The found loops save 50 % or more of the waste of the visible and read loops.

The waste is as in the reasoning loop count: the generated tokens from the loop start to the end of the reply.
The saved tokens of a found loop are the generated tokens after the first fire. An early or a missed loop saves nothing.
A value on the limit passes.

### Stop rules

- (i) If the reproduction check fails, the build stops before the fit and reports the difference.
- (ii) If the chosen setting finds no loop of the fit split, there is no test run, and the result is fail.
- (iii) If the test split has fewer than 20 visible and read loops, the result is "cannot decide".

### One test run

There is one test run. After it, no rule, label or setting changes.
A rerun is permitted only after a crash, and the report gives each run.

### Test labels

`read-set` gives the identifiers (folder, run, request) of the distinct test replies that end at the output limit with reasoning only and have no automatic label.
The build reads each one on the evaluation server, before any check runs on the test split.
It uses the reading rule of the reasoning loop count and the three reader decisions of that report.
The labels go to a private file on the evaluation server, in the form of the labels file of the fit split.
A second commit (freeze 2) comes before the test run. It adds the chosen setting, its fit counts, the row count and the SHA-256 of the test labels file,
and the counts of the test split by label. The test labels file does not change after freeze 2.

### Reading of fires

After the test run, the build reads the fires on healthy test replies: all of them, or 50 chosen with `random.Random(841)` when there are more than 100.
The report gives how many look like loops, with a 95 % Wilson interval. No label and no result changes because of this reading.

## Known before the freeze

- [The reasoning loop count](reasoning-loop-count.md#other-record-sets) already gives counts of the reference setting on the test split, with no reading.
  For example, the reference setting fires on 8.77 %, 7.58 % and 11.37 % of the healthy replies of the first attempt and on 11.37 % of the calibration set, with title requests left out.
- The pilot of the plan session counted the replies of both splits by structure only. It read no text, and it ran no check.
