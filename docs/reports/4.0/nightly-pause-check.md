# The nightly run starts again by itself after a pause

On 2026-12-31 the nightly run on the development server was paused until 08:20 UTC, in the middle of its own hour.
The looks before that time said that the night is paused. The first look after it started the night, with no command.
The night passed, 37 of 37 tests. The bookings of the graphics card showed the pause and got their window back at its end.

The [gates page](../../project/gates.md#the-timer) gives the rules of the pause. A look is one start of the script by the
timer, every 15 minutes. All times are UTC. The full output is in `~/gf1633-pause` on the server.

## Before the test

| Item | Value from 07:30 to 07:31 |
| --- | --- |
| Commit of `~/atlas-nightly/tree` | `cc4b4259b881004b4c6058087d69f157ec943343` |
| Release folder of the booking service | `d1721235656cb4a016eff760246ee3941be93e6e57224a9bb76e40ae3cc38caa` |
| Live commit of the Gemba board | `425e052c3fa220a64ae0751a8a654002e2b2e7bc`, 7 commits after `63b92c94c5d681dd7e4a7efb1b4de6d411221ba1` |

Gemba is the board that takes the bookings of the card. The script in the tree knew the pause:

```text
129:PAUSE_FILE = "pause-until"  # in the folder of the run: one line, the UTC time at which the pause of the night ends
```

The tree was moved to this commit by hand on the day before, with the two git commands of the gates page.

## The pause

One command set the pause, at 07:31:14:

```text
echo 2026-12-31T08:20:00Z > ~/atlas-nightly/pause-until
```

The facts below were read at 07:31:14, directly after the command, and again at 09:05:31, after the night. They were
the same both times.

| Fact | Value |
| --- | --- |
| Content of `pause-until` | `2026-12-31T08:20:00Z` |
| SHA-256 of `pause-until` | `88beb6ef2a3969acede207a7d3e3b193ad0bf57f64b43f1c8198c00f386e94cf` |
| Change time of `pause-until` | `2026-12-31 07:31:14.225546773` |
| `ActiveEnterTimestamp` of `atlas-nightly.timer` | `Sun 2026-12-20 04:13:06 UTC` |

A look by hand with `--tick --look`, at 07:31:14, ended with status 3:

```text
tick: statuses: nothing waits
tick: the night is paused until 2026-12-31T08:20:00Z
```

## The looks of the timer

These are the lines of `journalctl --user-unit atlas-nightly.service` that tell what each look did. The name of the
machine and the process is cut from each line. The line with the path of the report is left out.

```text
07:45:06 tick: the night is paused until 2026-12-31T08:20:00Z
08:00:01 tick: the night is paused until 2026-12-31T08:20:00Z
08:15:16 tick: the night is paused until 2026-12-31T08:20:00Z
08:30:16 tick: the night is due
08:30:33 tick: the night is due
08:42:11 nightly run: passed
08:42:11 GitHub: sent: 2
08:45:04 tick: nothing is due
```

The look at 08:30 has two lines because the timer's script asks first, and then starts the run, which asks again.
The only report folder of that day is `20261231T083016Z`. Its `report.json` has:

| Field | Value |
| --- | --- |
| `mode` | `night` |
| `started` | `2026-12-31T08:30:16Z` |
| `ended` | `2026-12-31T08:41:54Z` |
| `result` | `passed` |

## The bookings

The booking service on the server writes its state about once each minute. This command recorded it every 20 seconds:

```text
nohup timeout 110m bash -c 'while true; do python3 -c "import json,os; s=json.load(open(os.path.expanduser(\"~/.local/state/gemba-gpu/state.json\"))); print(json.dumps({k: s.get(k) for k in (\"at\",\"atlas\",\"card\")}))"; sleep 20; done' >> state.jsonl 2>> recorder.err < /dev/null &
```

`paused_until` is the end of the pause, and `in_block` tells whether the window of the nightly run is open. The table
has the first state after each change, and the states next to the start of the window and the end of the pause.

| Time of the state | `paused_until` | `in_block` | Text of the windows |
| --- | --- | --- | --- |
| 07:29:54 | null | false | `night 07:50–09:00 UTC` |
| 07:32:06 | `2026-12-31T08:20:00Z` | false | `night 07:50–09:00 UTC, paused until 2026-12-31T08:20:00Z` |
| 07:50:12 | `2026-12-31T08:20:00Z` | false | `night 07:50–09:00 UTC, paused until 2026-12-31T08:20:00Z` |
| 08:19:05 | `2026-12-31T08:20:00Z` | false | `night 07:50–09:00 UTC, paused until 2026-12-31T08:20:00Z` |
| 08:20:14 | null | true | `night 07:50–09:00 UTC` |
| 08:42:43 | null | false | `night 07:50–09:00 UTC` |

So the window came back between 08:19:05 and 08:20:14. No state in the pause has `in_block` true. The window closed
at 08:42:43 because the night had ended.

### The board

An agent session can book more than 120 minutes only in a pause. Four requests of a session for 121 minutes tested what
the board knew:
`gemba-gpu-run --minutes 121 --on-vm -- true`. The board refused each one, and none made a booking.

| Asked at | Reason of the refusal |
| --- | --- |
| 07:32:46 | `an agent booking of more than 120 minutes needs a pause of the ATLAS nightly run, and the GPU server reports no pause` |
| 07:33:49 | `the booking and its 10 minutes of cleanup would end after the pause of the ATLAS nightly run, which ends at 2026-12-31T08:20:00Z` |
| 09:05:37 | The same as at 07:32:46 |
| 09:06:51 | The same as at 07:32:46 |

- The request at 07:32:46 came 40 seconds after the first state with the pause. The board did not know the pause yet.
  The probable cause is the time that a state needs to reach the board. This was not examined.
- The request at 09:05:37 was stopped after 60 seconds with no answer. Its refusal was in the board's answers later.

### The rows of the Resources page

The page shows each next run of ATLAS as a row. The function `other_uses` in `main-gemba/gpu_bookings.py`, at the live
commit, gave these rows from the recorded states:

| State | Row | Start | Minutes | Status |
| --- | --- | --- | ---: | --- |
| 07:50:12, in the pause | ATLAS night | 2026-12-31 08:20 | 40 | scheduled |
| 08:19:05, in the pause | ATLAS night | 2026-12-31 08:20 | 40 | scheduled |
| 08:20:14, after the end | ATLAS night | 2026-12-31 07:50 | 70 | window open |
| 09:06:36, after the night | ATLAS night | 2027-01-01 07:50 | 70 | scheduled |

The states, the refusals and these rows show what the page is made from. Nobody opened the page itself in this test.

## After the test

At 09:07:34 `pause-until` was removed, and `atlas-nightly.timer` was active.

## What was not tried

- A restart of the server in a pause.
- A pause of more than one hour, thus also a pause that skips a night.
- A long booking in a pause. The board only refused requests.
