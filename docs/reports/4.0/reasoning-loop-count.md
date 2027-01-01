# Loops in the reasoning text of the Phase 0 records

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

The Level 1 loop checks of the endpoint (row 2.5c of the plan, Part 8) read the answer text and the tool-call arguments.
They do not read the reasoning text: the thinking text that the engine sends as `reasoning_content`.
The loop watch of 3.x counted repeats of the reasoning text. This report measures how often the recorded reasoning loops,
and how many generated tokens the loops use, before a gate for them is decided.

The script is [`scripts/research/reasoning_loop_count.py`](../../../scripts/research/reasoning_loop_count.py).
It reads a Phase 0 record folder (`runs.jsonl` and one requests file for each run). It uses CPU only, the standard library only and no network.

The pilot of the plan session counted loops on the same records before this rule was frozen.
So the rule below is not blind to these records. The pilot read no reply.

## Rule

This part is frozen. It is the rule of the plan, with no change. The commit that adds this part and the script comes before the first count.

### Label rule

A reply is a recorded request with a count of generated tokens.

- Undelivered tokens: the generated tokens minus the number of delivered parts (`delivered_parts`).
- Periodic run: map each digit of the reasoning text to 0. `repeat_start` gives the start of the last periodic run.
  The period is the distance from the last 48 characters to their earlier copy.
  A periodic run counts when it has 300 characters or more and 3 periods or more.
- Silent loop: 1,000 undelivered tokens or more, or a periodic run whose period holds the thinking marker or only hyphens and white space.
- Visible loop: a periodic run of other text, in a reply with no silent loop.
- Read loop: a label from the reading rule below.
- Loop start: for a visible loop, the number of delivered parts that end before the start character, as `prepare()` of `loop_text_check.py` does.
  For a read loop, the start that the reader writes. For a silent loop, token 1, because the record gives no position.
- Waste: the generated tokens from the loop start to the end of the reply.
- 3.x rule: the reasoning of three replies in a row of one run has the same first 80 characters, in lower case with white space joined
  (`recordReasoning` in `services/proxy/internal/app/loop_detectors.go`).
- Title request: the system message is equal to `services/proxy/internal/endpoint/profiles/title-2.2.7.txt`.
  The endpoint now limits these requests to 1,024 tokens (#1357). If no request matches, the report says so.

### Reading rule

The build reads in private:

- (a) each reply of the main set that ends at the output limit with reasoning only and no label;
- (b) each reply of the main set with reasoning and no label where the reference check fires.

If (b) has more than 100 replies, the build reads 50 of them, chosen with `random.Random(765)`, and gives the share with a 95 % Wilson interval.

A read loop is reasoning that states the same step or the same check three times or more, with no new fact between them, up to the end of the reply.

The labels go to a private file on the evaluation server: run, request, label, start character.
The report gives the SHA-256 of that file and count rows only.

### Reference check

The setting of [the text check replay](loop-text-check-replay.md) runs on the reasoning text, with one delivered part as one token:
a tail of 250 characters, a compression ratio of 3 or more, or 6 repeats or more.

- For visible and read loops: found, early and missed, as `outcome()` of `loop_text_check.py` does, and the generated tokens after the first fire.
- For replies with reasoning and no loop label: the number and the share of fires. These are cuts of healthy reasoning.
- For silent loops: only whether the check fires on the delivered reasoning. The record gives no token position for the undelivered part.

### Decision rule

The report applies this rule and gives one sentence for each kind.

- Visible and read loops together: if their waste is 2 % or more of the generated tokens of one arm (title requests left out),
  and the reference check fires on 1 % or fewer of the replies with reasoning and no loop label,
  the build reports the new item "Level 1 loop gate on reasoning text", behind the switch of the loop gates of row 2.5c.
  If the waste is 2 % or more and the check fires on more than 1 %, the new item is "Fit a loop check setting for reasoning text on a fit and test split".
  If the waste is below 2 % in each arm, there is no gate item, and the report says so in plain words.
- Silent loops: if their waste is 2 % or more of one arm, the build reports one new item for "Decide the repair"
  of the open work of [the silent reply replay](silent-reply-replay.md#open-work), only when no board item has that work.
  The build searches the briefs of the board items and names what it found.

## Freeze and changes

The rule above was frozen in commit `15d45e5820d3a9d1239e0fb02b882807629e62fb` at 2026-12-11T19:07:31Z (UTC).
The first count came after that commit.

The first count stopped with an error and printed no numbers: `repeat_start` cannot read an empty text, and some replies have no reasoning.
Commit `ad2978efe8486cab7fe931a55a012e6ca388dcd0` (2026-12-11T19:07:52Z) skips the periodic run of a reply with no reasoning.
A reply with no reasoning cannot have a periodic run of its reasoning, so this change does not change the label rule.
All numbers below come from the script at this commit. No rule changed after the first count.

The reading rule leaves three points to the reader. The reader decided them before the labels were written:

- "Up to the end of the reply": when the reasoning stops and the reply then gives an answer or a tool call, the repetition did not continue to the end of the reply.
  So such a reply is not a read loop.
- "No new fact": a new worked example, a new data line or a new interpretation of the task is a new fact.
  A copy of data that the reasoning already read is not a new fact.
- Start character: the first repeated statement of the last cycle, that is, the second statement of the step or check that repeats.

## Record sets

- Main set: the replacement round of P0-5 (the Gate G0 collection of Phase 0), arms A, B and C, 216 runs.
- First attempt: the first attempt of P0-5, arms A, B and C. Count rows only, no reading.
- Calibration: the calibration set of Phase 0, one arm (A). Count rows only, no reading.

Title requests matched the title prompt exactly: 72 in each arm of the main set, 67, 68 and 68 in the first attempt, and 60 in the calibration set.

## Main result

Each cell gives "all replies / no title requests". A share is a share of the generated tokens of the same scope.
The read loops come from the labels file (see [Reading](#reading)).

| Row | Arm A | Arm B | Arm C | All arms |
|---|---|---|---|---|
| Replies | 1,134 / 1,062 | 1,211 / 1,139 | 967 / 895 | 3,312 / 3,096 |
| Replies with reasoning | 1,007 / 935 | 1,123 / 1,051 | 846 / 774 | 2,976 / 2,760 |
| Generated tokens | 804,471 / 710,593 | 765,757 / 671,879 | 866,209 / 772,331 | 2,436,437 / 2,154,803 |
| Replies at the output limit | 72 / 71 | 56 / 55 | 103 / 102 | 231 / 228 |
| Visible loops | 8 / 7 | 16 / 15 | 11 / 10 | 35 / 32 |
| Visible waste (tokens) | 51,889 / 22,758 | 73,599 / 44,468 | 52,796 / 23,665 | 178,284 / 90,891 |
| Visible waste share | 6.45 % / 3.20 % | 9.61 % / 6.62 % | 6.10 % / 3.06 % | 7.32 % / 4.22 % |
| Read loops | 9 / 9 | 3 / 3 | 6 / 6 | 18 / 18 |
| Read waste (tokens) | 5,697 / 5,697 | 5,550 / 5,550 | 7,674 / 7,674 | 18,921 / 18,921 |
| Read waste share | 0.71 % / 0.80 % | 0.72 % / 0.83 % | 0.89 % / 0.99 % | 0.78 % / 0.88 % |
| Visible and read waste share | 7.16 % / 4.00 % | 10.34 % / 7.44 % | 6.98 % / 4.06 % | 8.09 % / 5.10 % |
| Silent loops | 26 / 26 | 16 / 16 | 71 / 71 | 113 / 113 |
| Silent waste (tokens) | 106,286 / 106,286 | 65,273 / 65,273 | 285,749 / 285,749 | 457,308 / 457,308 |
| Silent waste share | 13.21 % / 14.96 % | 8.52 % / 9.71 % | 32.99 % / 37.00 % | 18.77 % / 21.22 % |
| Silent undelivered tokens | 74,563 / 74,563 | 43,797 / 43,797 | 206,544 / 206,544 | 324,904 / 324,904 |
| 3.x rule fires | 1 / 1 | 0 / 0 | 0 / 0 | 1 / 1 |
| At the output limit, reasoning only, no label after the reading | 17 / 17 | 13 / 13 | 16 / 16 | 46 / 46 |

In each arm, one title request is a visible loop. It uses 29,131 visible waste tokens in each arm.
No silent loop and no read loop is a title request.

## Reference check

Early means that the check fires before the loop start. Found means that it fires after the loop start. Missed means that it does not fire.
"Tokens after the fire" is the sum of the generated tokens after the first fire, for the found loops.

| Row | Arm A | Arm B | Arm C | All arms |
|---|---|---|---|---|
| Visible loops: early / found / missed | 7 / 1 / 0 | 12 / 2 / 2 | 7 / 2 / 2 | 26 / 5 / 4 |
| Visible loops: tokens after the fire | 3,984 | 7,947 | 6,575 | 18,506 |
| Read loops: early / found / missed | 7 / 0 / 2 | 2 / 1 / 0 | 4 / 0 / 2 | 13 / 1 / 4 |
| Read loops: tokens after the fire | 0 | 3,845 | 0 | 3,845 |
| Silent loops: the check fires | 22 of 26 | 14 of 16 | 54 of 71 | 90 of 113 |
| No label, with reasoning: the check fires (all replies) | 102 of 966 (10.56 %) | 113 of 1,089 (10.38 %) | 90 of 768 (11.72 %) | 305 of 2,823 (10.80 %) |
| No label, with reasoning: the check fires (no title requests) | 92 of 895 (10.28 %) | 103 of 1,018 (10.12 %) | 80 of 697 (11.48 %) | 275 of 2,610 (10.54 %) |

For the silent loops, the table gives only whether the check fires on the delivered reasoning.
The record gives no token position for the undelivered part, so a silent loop has no early, found or missed result.

## Reading

The build read the replies of the reading rule in private.

- (a) 64 replies end at the output limit with reasoning only and no label. 18 of them are read loops (9, 3 and 6 in arms A, B and C).
- (b) The reference check fires on 319 replies with reasoning and no label. This is more than 100, so the build read 50 of them, chosen with `random.Random(765)`.
  4 of the 50 are read loops: 8.0 % (95 % Wilson interval 3.2 % to 18.8 %).
- The 4 read loops of the sample also end at the output limit with reasoning only, so they are also in (a).
  The other 44 replies of the sample have no read loop: 0 % (95 % Wilson interval 0 % to 8.0 %).
- Some replies of different arms have the same reasoning text. The reader gave each of these texts one label.

The labels file has 108 rows. Its SHA-256 is `e330f30d4ac241807a41cb463ee45a578d1e36fe379d0960dc91122266126ced`.
The file stays on the evaluation server.

## Comparison with the pilot

| Value | Pilot (A / B / C) | This count (A / B / C) | Difference |
|---|---|---|---|
| Replies | 1,134 / 1,211 / 967 | 1,134 / 1,211 / 967 | equal |
| Generated tokens | 804,471 / 765,757 / 866,209 | 804,471 / 765,757 / 866,209 | equal |
| Silent loops | 26 / 16 / 70 | 26 / 16 / 71 | 0 %, 0 %, +1.4 % |
| Silent waste | 105,447 / 64,727 / 279,198 | 106,286 / 65,273 / 285,749 | +0.8 %, +0.8 %, +2.3 % |
| Visible loops | 8 / 16 / 12 | 8 / 16 / 11 | 0 %, 0 %, −8.3 % |
| Visible waste | 51,402 / 73,737 / 56,524 | 51,889 / 73,599 / 52,796 | +0.9 %, −0.2 %, −6.6 % |
| At the output limit, reasoning only, no label | 39 / 25 / 23 | 26 / 16 / 22 | −33 %, −36 %, −4.3 % |

Reasons for the differences of more than 5 %:

- Visible loops and visible waste of arm C. One reply of arm C has 1,000 undelivered tokens or more and also a periodic run of visible text.
  The frozen label rule counts a visible loop only in a reply with no silent loop, so this reply is a silent loop here.
  This moves exactly one reply: visible 12 to 11 and silent 70 to 71. The pilot code is not in the records, so the pilot side of this reason is inferred from the counts.
- At the output limit with no label. The pilot counted every reply at the output limit with no label, also replies with answer text or tool calls.
  The acceptance asks for replies with reasoning only. The extra replies explain the difference exactly:
  arm A 26 + 2 with reasoning and text + 10 with reasoning and a tool call + 1 with text only = 39;
  arm B 16 + 1 + 7 + 1 with no delivered part = 25; arm C 22 + 1 = 23.

The small differences of the silent waste in arms A and B (less than 1 %) are not explained. They are below the 5 % limit and were not examined.

## Other record sets

Each cell gives "all replies / no title requests". There was no reading, so these rows have no read loops.

| Row | First attempt A | First attempt B | First attempt C | Calibration |
|---|---|---|---|---|
| Replies | 973 / 906 | 1,093 / 1,025 | 930 / 862 | 948 / 888 |
| Replies with reasoning | 865 / 798 | 1,005 / 937 | 801 / 733 | 809 / 749 |
| Generated tokens | 586,037 / 526,355 | 545,526 / 485,243 | 680,000 / 619,717 | 645,370 / 591,341 |
| Replies at the output limit | 34 / 34 | 28 / 28 | 66 / 66 | 59 / 59 |
| Visible loops | 7 / 7 | 9 / 9 | 8 / 8 | 14 / 14 |
| Visible waste share | 3.36 % / 3.74 % | 5.12 % / 5.75 % | 3.33 % / 3.66 % | 4.70 % / 5.13 % |
| Silent loops | 4 / 4 | 4 / 4 | 36 / 36 | 16 / 16 |
| Silent waste share | 2.80 % / 3.11 % | 2.98 % / 3.35 % | 20.95 % / 22.99 % | 9.76 % / 10.65 % |
| At the output limit, reasoning only, no label | 13 / 13 | 10 / 10 | 22 / 22 | 24 / 24 |
| No label, with reasoning: the check fires | 9.13 % / 8.77 % | 7.96 % / 7.58 % | 11.53 % / 11.37 % | 11.78 % / 11.37 % |
| 3.x rule fires | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0 |

The pilot counted silent loops 4 / 4 / 34 and visible loops 7 / 9 / 10 in the first attempt.
In arm C, two replies have both a silent loop and a visible periodic run. This explains the difference exactly (36 and 8).
The pilot counted 15 silent and 15 visible loops in the calibration set. This count gives 16 and 14.
No reply of the calibration set has both kinds, so the reason for this difference of one reply is not known.

## Decision

- Visible and read loops: their waste is 4.00 %, 7.44 % and 4.06 % of arms A, B and C with the title requests left out, so 2 % or more.
  The reference check fires on 10.28 %, 10.12 % and 11.48 % of the replies with reasoning and no label, so more than 1 %.
  So the new item is "Fit a loop check setting for reasoning text on a fit and test split". There is no gate item now.
- Silent loops: their waste is 14.96 %, 9.71 % and 37.00 % of arms A, B and C, so 2 % or more.
  The search of the briefs of the board items found no item that decides the repair. GF-617 and GF-692 limit the output of title requests only.
  No silent loop of the main set is a title request, so that limit does not stop them. GF-598, GF-602, GF-604, GF-605 and GF-607 measure or replay
  silent replies, or look for their cause. They do not decide a repair. So the build reports one new item for "Decide the repair".

## Causes

### Observations

- In the main set, 35 replies have a periodic run of visible reasoning. Each one ends at the output limit.
- 18 replies that end at the output limit with reasoning only state the same step or check three times or more, with no new fact, up to the end.
  Most of these replies circle on one open question about the task. The others check the same code or data again.
- 113 replies of the main set are silent loops. 71 of them are in arm C. No silent loop is a title request.
- The 3.x rule fires once in the main set.
- The reference check fires early on 26 of 35 visible loops and on 13 of 18 read loops.

### Hypotheses

- The visible and the read loops can come from the sampling settings, the context that the client sends, or the task text. No experiment here tests this.
- The silent loops of arm C can share the cause that the second replay of [the silent reply replay](silent-reply-replay.md) established for two replies.
  The other silent replies were not replayed.
- The early fires show that the reference check cuts healthy reasoning before most loops start.
  A setting fitted on reasoning text can change this. The new item tests it on a fit and test split.

### Established causes

- The cause of a silent reply is established only for the two replies of the second replay of [the silent reply replay](silent-reply-replay.md).
- This report establishes no cause of a visible or a read loop.

## Limits

- One reader read the replies, and the reader knew that the check fired on the replies of (b).
- The pilot of the plan session saw these records before the freeze.
- The read loops come only from (a) and the sample of (b). The other 269 replies of (b) are not read.
  The sample gives no read loop outside (a), with an upper limit of 8.0 % at 95 %.
- The waste of a silent loop is the whole reply, because the record gives no token position for the undelivered part.

## Run it again

```
python3 scripts/research/reasoning_loop_count.py --self-check
python3 scripts/research/reasoning_loop_count.py RECORD_FOLDER [LABELS_FILE]
```

RECORD_FOLDER is one Phase 0 record folder, or a folder that holds one record folder for each arm.
