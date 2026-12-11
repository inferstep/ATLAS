# Loops in the reasoning text of the Phase 0 records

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
