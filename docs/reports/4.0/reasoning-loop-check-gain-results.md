# Results of the gain round of the reasoning loop check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-16. [Issue #1142](https://github.com/inferstep/ATLAS/issues/1142). Part 8, section 8.8, row 2.5c of the 4.0 plan.
This report gives the results of the registered round. [Registration](reasoning-loop-check-gain.md)

**Result: NO DIFFERENCE.**

- Delivery is not below. The ON arm delivered 41 of 72 runs, and the OFF arm delivered 39 of 72 runs.
- The primary measure did not pass. The net saving is 11,014 tokens, and the probability by chance is 3/16 (0.1875). The registered limit is 0.10.

**Effect.** By the registered rule, one pull request deletes the check. This change does not touch the check or its switch.

The registration defines the terms of this report: arm, cut, loop repair, delivered, saved tokens and net saved tokens.

## Start condition

| Item | Value |
| --- | --- |
| Commit of the round | `d24453d7b21fd35a393b2fff6a59b186753fb65f`, for both programs and for the harness |
| SHA-256 of the program OFF | `8b003282ac70dbcfd856c57db8fd076148f1fb33d05a325761eda53a0ea4e61a` |
| SHA-256 of the program ON | `1a651b8eb16751fccb0e13baac31bfea8e2cd1d802104ef59c8a347cdffc9f21` |
| Difference of the ON source | One line: `1 1 services/proxy/cmd/atlas-endpoint/main.go` |
| SHA-256 of the model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

- The commit contains [#1498](https://github.com/inferstep/ATLAS/pull/1498), [#1505](https://github.com/inferstep/ATLAS/pull/1505) and the registration page.
- The private round record had the commit and both program hashes at 17:44:03 UTC on 2026-12-15. The first run with a grade started at 19:34:23 UTC.
- The last seed scans before that run found no run with seed 23, 24 or 25.
  They read 297 `runs.jsonl` files on the development server and 6 files on the rented machine. One line on the development server was not readable.
- **Model file.** The second replay of the Python writes (GF-1040) has the outcome [EXPLAINS MOST](python-write-replay-repeat.md).
  So the round used the file that the [model file selection](model-file-selection.md) selected. The SHA-256 of the file on the machine is equal to the Model row of the registration.
- After the round, both program hashes, the model file hash and the clean checkout were the same as before.

## Output of the script

The command is `python3 scripts/research/reasoning_loop_gain.py OFF ON`. It ran first after all 144 rows were complete.
A second run on the copied records on the development server gave the same bytes.

Engine calls read: off 975, on 953

| Arm | Runs | Delivered | Delivered, short | Delivered, medium | Delivered, long | Generated tokens | Generated tokens without the tokens after each cut | Runs at the token limit with a cut |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| off | 72 | 39 | 20 | 13 | 6 | 586429 | n/a | n/a |
| on | 72 | 41 | 21 | 14 | 6 | 586184 | 558444 | 1 |

| Arm | Engine calls for requests with tools | Calls where the check fires | Full reply ended by itself | Full reply ended at the output limit | Other end |
| --- | --- | --- | --- | --- | --- |
| off | 903 | 11 | 3 | 8 | 0 |
| on | 881 | 13 | 4 | 9 | 0 |

| Client requests with a cut | Loop repair calls | Repair delivered | Second cut | Repair not delivered | Requests where the client got the cut text |
| --- | --- | --- | --- | --- | --- |
| 12 | 12 | 5 | 1 | 6 | 6 |

| Task | Size | Seconds off | Seconds on | Delivered runs, on minus off | Net saved tokens |
| --- | --- | --- | --- | --- | --- |
| 1 | short | 735.1 | 826.2 | 1 | 0 |
| 2 | short | 520.6 | 479.5 | 0 | 0 |
| 3 | short | 481.2 | 531.4 | 0 | 0 |
| 4 | short | 309.1 | 312.0 | 0 | 0 |
| 5 | short | 336.6 | 337.6 | 0 | 0 |
| 6 | short | 179.4 | 179.6 | 0 | 0 |
| 7 | short | 276.4 | 277.3 | 0 | 0 |
| 8 | short | 435.1 | 437.5 | 0 | 0 |
| 9 | medium | 609.9 | 612.1 | 0 | 0 |
| 10 | medium | 409.3 | 446.8 | 0 | 0 |
| 11 | medium | 717.1 | 650.1 | 1 | 0 |
| 12 | medium | 234.5 | 234.8 | 0 | 0 |
| 13 | medium | 349.7 | 350.0 | 0 | 0 |
| 14 | medium | 245.0 | 245.8 | 0 | 0 |
| 15 | medium | 409.6 | 562.1 | 0 | 8990 |
| 16 | medium | 678.2 | 711.0 | 0 | -2006 |
| 17 | long | 892.7 | 759.9 | 0 | 0 |
| 18 | long | 1165.6 | 1453.1 | 0 | 3153 |
| 19 | long | 1190.0 | 1133.3 | 0 | 0 |
| 20 | long | 801.9 | 755.1 | 0 | 1746 |
| 21 | long | 786.1 | 683.8 | 0 | 0 |
| 22 | long | 672.7 | 674.9 | 0 | 0 |
| 23 | long | 399.8 | 386.6 | 0 | 0 |
| 24 | long | 1319.6 | 1047.2 | 0 | -869 |

Delivery: on below off (p) = 1, on above off (p) = 1/4
Net saved tokens: sum 11014, above zero by chance (p) = 3/16

Result: NO DIFFERENCE

The probability that ON is below OFF is 1. The probability that ON is above OFF by chance is 1/4.

## Cuts and repairs

| Source | Cuts in ON | Cuts in OFF |
| --- | ---: | ---: |
| The script, with the Python check | 13 | Does not apply |
| Loop gate records with `repair` in the saved turns | 12 | 0 |
| Loop gate records with `reject` in the saved turns | 0 | 0 |

The saved turns of ON also hold 869 loop gate records with `pass`. The saved turns of OFF hold no loop gate record.

**The difference of one cut has an established cause.** The endpoint uses the Go check, and the script uses the Python check.
The two compressors give different sizes for the same text.
For this check, the Go check of the endpoint read the recorded reasoning text of all 1,928 engine calls again:

- In one call of task 20, the largest ratio of the Go check is 4.7393. The limit is 4.75. So the endpoint did not cut this reply, and it made no repair.
- In three calls of task 16 (one of OFF, two of ON), the Go check fires 2 or 5 tokens later than the Python check.
- In all other calls, the two checks agree.

The next table gives each cut that the script found. "Tokens before" is the position of the Python fire.

| Task | Seed | Tokens before | Tokens of the full reply | End of the full reply | Tokens of the repair | Result of the repair |
| ---: | ---: | ---: | ---: | --- | ---: | --- |
| 3 | 23 | 1,812 | 4,096 | Output limit | 2,284 | Not delivered |
| 11 | 23 | 2,679 | 4,096 | Output limit | 1,417 | Not delivered |
| 18 | 23 | 713 | 4,096 | Output limit | 230 | Delivered |
| 20 | 23 | 817 | 2,563 | By itself | None | The endpoint did not cut |
| 24 | 23 | 2,630 | 3,227 | By itself | 1,466 | Not delivered |
| 1 | 24 | 2,664 | 4,096 | Output limit | 1,432 | Not delivered |
| 2 | 24 | 2,952 | 4,096 | Output limit | 1,144 | Not delivered |
| 15 | 24 | 599 | 4,096 | Output limit | 23 | Delivered |
| 15 | 24 | 920 | 4,096 | Output limit | 20 | Delivered |
| 15 | 24 | 1,061 | 4,096 | Output limit | 675 | Delivered |
| 1 | 25 | 1,160 | 4,096 | Output limit | 2,936 | Not delivered |
| 16 | 25 | 668 | 1,574 | By itself | 2,888 | Second cut |
| 16 | 25 | 701 | 2,888 | By itself | 2,211 | Delivered |

"Not delivered" means that all repairs failed and the client got the cut text. In the OFF arm, the check fires on 11 replies: 3 ended by themselves, and 8 reached the output limit.

## What the result shows

**Observations**

- In all 6 repairs that were not delivered, the tokens before the cut and the tokens of the repair are together 4,096. This is the output limit of one client request.
- In 5 of these 6 requests, the full reply also reached 4,096 tokens. So the net saving of each of these requests is 0.
- All of the positive net saving comes from 5 requests in tasks 15, 18 and 20. In task 20, the endpoint saved nothing, because it did not cut.
- The two arms differ in delivery in 2 of the 72 pairs, and ON is the better arm in both.
  In one pair (task 1, seed 24), ON holds a cut. In the other pair (task 11, seed 25), the check fires in neither arm.
- In 62 pairs, the check fires on no reply of ON. In 14 of these pairs, the lengths or the ends of the replies still differ between the two runs. So two runs with the same seed can differ without a cut.
- In each arm, 4 runs have no grade because the client stopped. See [Client stops](#client-stops). They count as not delivered.
- The 144 runs took 14,155 seconds in OFF and 14,088 seconds in ON.

**Established**

- Under the registered rule, the check has no measured gain on the development split.
- A repair gets only the tokens that the cut reply left of the output limit. When the repair also uses all of them, the cut saves nothing against a full reply at the limit.

**Hypotheses.** This round did not test them:

- A larger token budget for a repair could deliver more repairs. It would also cost more tokens.
- The extra delivered run of task 1 can come from the cut or from the normal difference between two runs.

**A count after the result.** This count is not part of the registered rule, and it does not change the result.
With the 12 cuts and the cut positions of the endpoint, the net saving is 9,261 tokens, and the probability is 1/4. The result is then also NO DIFFERENCE.

## Machine, GPU hours and cost

| Item | Value |
| --- | --- |
| Machine | Rented virtual machine at Vast.ai, host id 721705, machine id 154320, RTX 5060 Ti with 16 GB, driver 580.95.05 |
| Rental | 2026-12-15 18:56 to 2026-12-16 03:52 UTC, 8.94 hours |
| Price | 0.1837 US dollars for each hour |
| Cost | 1.64 US dollars |

Booking 1 ran on the development server. All other bookings ran on the rented machine.

| Booking | Start (UTC) | End (UTC) | Seconds | End of the booking |
| --- | --- | --- | ---: | --- |
| 1 | 2026-12-15 19:10:22 | 19:13:31 | 189 | Stopped for the move to the rented machine |
| 2 | 2026-12-15 19:34:17 | 19:51:25 | 1,028 | Stopped for a review |
| 3 | 2026-12-15 20:03:53 | 21:38:13 | 5,660 | Too little time for the next pair |
| 4 | 2026-12-15 21:38:13 | 23:11:30 | 5,597 | Too little time for the next pair |
| 5 | 2026-12-15 23:11:30 | 23:59:01 | 2,851 | Stopped for a review |
| 6 | 2026-12-16 00:01:31 | 01:31:47 | 5,416 | Too little time for the next pair |
| 7 | 2026-12-16 01:31:47 | 03:06:36 | 5,689 | Too little time for the next pair |
| 8 | 2026-12-16 03:06:36 | 03:43:59 | 2,243 | The round was complete |
| Total | | | 28,673 | |

The total is 7.96 GPU hours, with the checks of each booking. The registered cap is 24 GPU hours.

## Attempts, faults and deviations

| Arm | Repeated attempts | Stopped attempts | Runs that stopped the round for a review |
| --- | ---: | ---: | ---: |
| OFF | 0 | 1 | 1 |
| ON | 0 | 0 | 1 |

- **Stopped attempt.** The first run of OFF started on the development server. The owner then moved the round to the rented machine.
  The attempt was stopped after 3 minutes, before it had a row or a grade. Its files are in the private records.
- **Harness faults and engine stops:** none.

### Client stops

The private driver script stops the round for a review when a run ends with the status `infra_error`. This occurred two times:

1. Booking 2, OFF, seed 23, task 3. Three replies in a row reached the output limit of 4,096 tokens, and the client stopped with exit code 1.
2. Booking 5, ON, seed 24, task 17. The client asks the model for a summary when the chat is too long. This summary reached the same limit, and the client stopped with exit code 1.

In both runs, the engine and the endpoint replied to each call with status 200. So neither is a harness fault, and the fault rules permit no repeat.
The client logs of all 8 runs with no grade show one of these causes: 7 runs the first cause (4 of OFF, 3 of ON), and 1 run of ON the second cause.
Each of these runs counts as not delivered. After each review, the driver got one rule that accepts this cause without a stop. The two rules are the same for both arms.

| Driver script | SHA-256 |
| --- | --- |
| Bookings 1 and 2 | `f1b286f91977e87c7afedfdff024a1b3815969b2b8b7e66b0a29c4ef32de7f6b` |
| Bookings 3 to 5 | `0bb18b2b8278a889394cbc7804b853e8ec17738776388ed5e64e58061f3c7865` |
| Bookings 6 to 8 | `a5159b39189abdde31dc6312172900e868abbe09e0c2d04a5bab64ca0da75e6a` |

### Other points

- **Grades seen before the end.** In the first review, the agent that ran the round saw the grades of the first five runs in the harness log.
  It calculated nothing from them. The first change of the driver came after this. The change does not use a grade.
- **Automatic updates.** The automatic updates of the rented machine were turned off at about 21:33 UTC, in booking 3. No package changed, and the graphics driver stayed the same.
- **Change of the machine.** The registration has a dated note for the machine. Its commit is from 19:31:42 UTC, before the first run with a grade.
- No rule, seed, run order or fixed setting changed after the first run with a grade.

## Limits

- The registration gives the limits of the method. The saved tokens are calculated, because the harness reads each reply to its end.
  The token limit of a run counts the full reply, so the delivery of ON can be slightly too low. One run of ON stopped at the token limit and holds a cut.
- The [fit report](reasoning-loop-check-fit.md) gives the limits of the check: it finds 4 of 14 read loops, and it fires early on 12 of 37 visible loops.
- The round has few cuts. Only 5 of the 24 tasks have a net saving that is not 0. A test with so few tasks can miss a true gain.
- The result is for one model file, one engine image, one client image and one output limit.
- The start commands of the registration do not set `ATLAS_PARALLEL_SLOTS`. So the endpoint used its default of one slot, in both arms.
- The times are from the rented machine. Do not compare them with times of the development server.

## Private records

A private folder on the development server holds the rows, the replies, the saved turns, the logs, the booking records and the driver scripts.
The repository omits them, because they contain text of a private split.

The manifest is a list with the SHA-256 of 2,667 files. Each file passed the check of the list.
The SHA-256 of the manifest is `ac924437ce90a3b366efaeae4f2aacd0d4814670d6809dae7a0214ec6651424d`.
