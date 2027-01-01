# The reasoning loop check in the endpoint: port check against the fitted Python check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

[The fit report](reasoning-loop-check-fit.md) fitted a setting of a plain text check on reasoning text and tested it once on held-out records.
The reasoning text is the thinking text that the engine (the server that runs the local model) sends as `reasoning_content`.
This report uses the terms of the fit report: reply, healthy reply, visible loop, read loop, silent loop, setting, waste, and found, early and missed.

The endpoint had this check in Go, in `services/proxy/internal/gates/reasoning_loop.go`.
The Go field `ReasoningLoops` of the endpoint was its switch. The switch was always off in the product.
After its [first live test](reasoning-loop-check-gain-results.md), the check was deleted. It came back for a [second test](reasoning-loop-check-second-round-results.md), with no repair after a cut.
Both tests gave the result NO DIFFERENCE, so the code of the check is deleted.
The setting did not change: tail 1,000 characters, ratio 4.75, repeats 56.

The Go check uses the compressor `compress/zlib` of the Go standard library. The Python check uses the zlib library.
The two compressors can give different lengths for the same text, so the Go check can fire at another place.
This report measures the Go check on the same replies and the same labels as the fit report.
The port check passed. The part [Result](#result) gives the counts.

## Rule

The plan of this item froze the rule before the run.

- The rows are the replies of the fit split and of the test split of the fit report, with the labels of the fit report.
- Each reasoning fragment of a reply goes to the Go check, in order, with the switch on. The first fire counts.
- Found, early, missed and saved tokens are as in the fit report.
  A fire at or before the loop start is early and saves nothing. A found loop saves the generated tokens after the fire.
- The port passes when both lines are true on the test split with the Go fires. A value on the limit passes.
  - Line 1: the check fires on 1.0 % or less of the healthy replies.
  - Line 2: the found loops save 50 % or more of the waste of the visible and read loops.
- The setting does not change, and the compressor does not change.
  After the first port run, a correction of the Go check is permitted only where it differs from the Python definition.

## Runs

All runs were on the evaluation server on 2026-12-12, on the CPU.

| Step | Start and end (UTC) | Result |
|---|---|---|
| Rows run | 17:04:54 to 17:13:21 | exit 0 |
| Port run 1 | after the rows run, 264 s | both lines true |
| Scratch check of the repeat count | after port run 1 | equal on all rows |

- A first launch of the rows script started at 17:03:38 UTC. The build stopped it before it wrote a file.
  The reason was a lint correction in the self-check of the script. No count came from that launch.
- The rows run used the script [`scripts/research/reasoning_loop_port.py`](../../../scripts/research/reasoning_loop_port.py)
  with the SHA-256 `80989f874179a6e23f18bc80f9bc3df4af51266a71be545e72cff282830982e0`.
  After the run, one line of the self-check of the script changed for a static analysis finding. The code that writes the rows did not change.
  Python was 3.9.25, with zlib 1.2.11.
- The script read the two labels files and found the row counts and the SHA-256 values of the fit report (108 rows and 64 rows).
- The script then ran the Python check with the setting. It got the counts of the fit report on both splits.
- The rows file has 2,760 rows of the fit split and 2,845 rows of the test split.
  The fit rows are 2,610 healthy replies, 32 visible loops, 18 read loops and 100 silent loops.
  The test rows are 2,748 healthy replies, 37 visible loops, 14 read loops and 46 silent loops.
  The file is private and did not leave the server.
- Port run 1 used a compiled test binary of the package `gates` at commit `f6ef07eed16c14d71a5c269168d515715f12110b`.
  The Go version was go1.26.11, for linux/amd64, with cgo off.
- There was one port run and no correction of the Go check.

## Result

The intervals are 95 % Wilson intervals. The fires on silent loops are a side count and not part of the decision.

| Fit split | Python check (fit report) | Go check |
|---|---|---|
| Fires on healthy replies | 23 of 2,610, 0.88 % (0.59 % to 1.32 %) | 22 of 2,610, 0.84 % (0.56 % to 1.27 %) |
| Visible loops (32): early, found, missed | 8, 22, 2 | 8, 22, 2 |
| Read loops (18): early, found, missed | 0, 2, 16 | 0, 2, 16 |
| Waste of visible and read loops (tokens) | 109,812 | 109,812 |
| Saved tokens, saved share | 76,347, 69.53 % | 76,310, 69.49 % |
| Fires on silent loops (side count) | 85 of 100 | 85 of 100 |
| Rows where the Go first fire is not the Python first fire | | 24 of 2,760 |

| Test split | Python check (fit report) | Go check |
|---|---|---|
| Fires on healthy replies | 24 of 2,748, 0.87 % (0.59 % to 1.30 %) | 24 of 2,748, 0.87 % (0.59 % to 1.30 %) |
| Visible loops (37): early, found, missed | 12, 21, 4 | 12, 21, 4 |
| Read loops (14): early, found, missed | 1, 4, 9 | 1, 4, 9 |
| Waste of visible and read loops (tokens) | 112,779 | 112,779 |
| Saved tokens, saved share | 67,913, 60.22 % | 67,879, 60.19 % |
| Fires on silent loops (side count) | 38 of 46 | 38 of 46 |
| Rows where the Go first fire is not the Python first fire | | 14 of 2,845 |

On the test split, line 1 is true (0.87 % is below 1.0 %) and line 2 is true (60.19 % is above 50 %).

**The port check passed.**

## Cause of the different fires

Observation: the Go first fire is not the Python first fire in 38 of 5,605 rows.

The build tested the cause with one scratch check, which is not in the repository.
The check computed the first fire of the repeat limit alone, with no ratio limit, in Go and in Python, for each row.
The two lists are equal on all 5,605 rows. 225 rows have a fire of the repeat limit.

Established: the tail, the minimum length, the word split and the repeat count of the Go check give the Python results on these rows.
So each of the 38 differences comes from the ratio limit. The two checks compress the same tail, and the compressed lengths differ.
The rule keeps the Go compressor, so there is no correction.

## Time for one fragment

The benchmark `BenchmarkReasoningFragment` gives one fragment at a time to a check with a full tail of healthy text.
On the evaluation server (AMD Ryzen 5 2600), one fragment took 152 microseconds. This is one run of 10,000 fragments.

## What this report did not test

- No live engine ran. This report does not measure the gain.
  The gain depends on what comes after a cut. At the time of this report, that was a repair request. In the second test, it was the next request of the client.
  A cut at a fire on a healthy reply stops a reply that would deliver.
- The limits of the fit report stay. The check finds 4 of 14 read loops of the test split.
  The fit report read the 24 Python fires on healthy test replies, and 4 look like loops that the reply left later.
  This report did not read the Go fires on healthy replies. It did not count how many of the 24 replies are the same in both checks.
- Both splits were known before this run. This run is a check of the port, not a new held-out test of the setting.
- The records come from one model at one engine version.
- The check does not read a reply that is not streamed, a silent loop that the engine does not deliver, or the reasoning of V3 stages.
- The time for one fragment is from one benchmark run on one server.

## Next step

The [first round](reasoning-loop-check-gain-results.md) with a live engine gave NO DIFFERENCE.
The [second round](reasoning-loop-check-second-round-results.md) tested the check with the repaired step after a cut. It also gave NO DIFFERENCE.
By the registered rule and [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md), the code of the check is deleted. No step is open.

## Privacy check

The new files hold counts, identifiers, hashes, the setting and made text only. They hold no record text, no task text and no label row.
The build counted each quoted string of 20 or more characters of the new files and of the new tests in the private records.
The count used the record folders of the fit split and the test split: 55 strings and 6,241 files.
Each count is 0.

## Run it again

`RECORD_ROOT` is the folder with the record folders. The two labels files and the rows file are private.
The Go test and the benchmark are deleted with the check. Run the commands in a checkout of the commit `b07a57349872c99d90ab9b8a520e33a900880c5f`.

```sh
python3 scripts/research/reasoning_loop_port.py --self-check
python3 scripts/research/reasoning_loop_port.py rows RECORD_ROOT FIT_LABELS TEST_LABELS ROWS_FILE
cd services/proxy
ATLAS_REASONING_LOOP_ROWS=ROWS_FILE go test -count=1 -v -timeout 30m -run '^TestReasoningLoopPort$' ./internal/gates
go test -run '^$' -bench ReasoningFragment ./internal/gates
```

`ROWS_FILE` must be an absolute path for the Go test.
