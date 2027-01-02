# Python writes that do not parse: repeat of the replay with two new seeds

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-13, before any scored call of this repeat. The results come after the last booking.

The [first replay](python-write-replay.md) sent 101 recorded requests to the engine again, with two model files.
Its registered rule gave INCONCLUSIVE, because each arm had fewer than 70 replies with a Python write.
This repeat sends the same requests again with two new seeds, so that each arm gets about twice as many such replies.
The terms **arm**, **Python write**, **fails** and **unmatched closing bracket** have the meaning that the first report gives.

## Question

Does the superseded model file of the development server cause most of the Python writes that do not parse?

## Arms

| Arm | Name in the script | Model file | SHA-256 of the model file |
| --- | --- | --- | --- |
| Control | `control` | The superseded file of the development server | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Replacement file | `replacement-file` | The replacement file | `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` |

- The first report gives the origin of the two files.
- Each arm uses the engine image `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.
- Each arm uses the start command of the first replay: the same settings, the same container limits and no engine key.
  The host prompt cache is off. Only the container name and the port of the host are new.
- The requests are the 101 requests of the first replay.
  The SHA-256 of the private request list is `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044`.
- The call seeds are 1040 and 1041. Each arm gets each request one time with each seed.
- The request body is the recorded body. The script adds only the seed.
- The script erases the slots of the engine before each call.
- All arms use the parser of Python 3.9 on the development server.
- This repeat has no arm with temperature 0, no other model file and no other seed.

## Which rows are judged

Only the new rows are judged: the rows with seed 1040 or 1041.
The reason: the counts of the first replay were known before this registration.
A rule that includes known counts is not a rule that was set before the data.

The counts of the first replay appear here as description only. They enter no outcome.
They were: control 34 failed of 66 replies with a Python write, replacement file 0 of 62.

## Decision rule

The rule is the rule of the first replay. No number changed.

The **primary measure** of an arm is the number of failed replies divided by the number of replies with a Python write.
The **difference** is the share of the control minus the share of the replacement file.
Its 95 % interval comes from 10,000 bootstrap draws of whole tasks with seed 938: the 250th and the 9,750th of the sorted differences.
Use the first row that applies:

| Outcome | Condition |
| --- | --- |
| INCONCLUSIVE | The arm or the control has fewer than 70 replies with a Python write, or the cap stopped one of them. |
| INCONCLUSIVE | The share of the control is below 30 %. The replay did not reproduce the fault. |
| NO EFFECT SHOWN | The lower bound is 0 or less. The report then says which size of effect the interval cannot exclude. |
| EXPLAINS MOST | The lower bound is above 0, and the share of the arm is at most half of the share of the control. |
| EXPLAINS PART | The lower bound is above 0, and the share of the arm is more than half of the share of the control. |

The rule is applied in this way:

- One reply is one request with one seed. Each arm has 202 replies.
- The limit of 70 counts the replies with a Python write of the arm over both seeds.
- An arm with fewer than 202 replies is an arm that the cap stopped.
- The shares count the replies of both seeds together. There is no result for each seed.
- The bootstrap draws whole tasks. A task sums its replies of both seeds.

## GPU cap and stopping rule

- The cap is 6.5 GPU hours in at most 6 bookings, with the proof of the script included.
- The order of the bookings is: the proof, the control with seed 1040, the replacement file with seed 1040,
  the replacement file with seed 1041, the control with seed 1041.
- The proof is two requests with seed 1 and the control file. It has no score.
- One booking has at most 120 minutes. A run that does not finish continues in a later booking inside the cap.
- `score` runs one time, after the last booking.
- No later commit changes a rule of this registration.
  If a fault of the script makes a change necessary, the report names the change and its reason.
  All arms then run again inside the cap.

## What follows from each outcome

| Outcome | Result |
| --- | --- |
| EXPLAINS MOST or EXPLAINS PART | The superseded file is an established cause of the Python writes that do not parse. The report gives the size of the effect. A new work item assesses each mechanism that was validated with the superseded file, and selects the model file for the next registered tests. |
| NO EFFECT SHOWN | The report gives the size of effect that the interval cannot exclude. A new work item studies temperature 0. The replacement file is deleted from the development server. |
| INCONCLUSIVE | The goal is not reached. The report says which row of the rule applied. |

Until this repeat has a result, no registered test starts a scored run with the superseded file.

## Script

The script is `scripts/research/python_write_replay.py`. The commit of this registration adds two options to it:
`run --seed N` and `score --seeds N [N ...]`. The default of each is 938, the seed of the first replay.
The key of a row is now the arm, the request and the seed. `score` prints no line for an arm that has no row.
The parse check, the counts of an arm, the bootstrap and the outcomes have no change.

## Private records

The request list, the replies and the booking script stay on the development server in a folder with mode 0700.
This report gives counts, hashes and settings only.

## How to run it again

`ENGINE` is the address of the engine of the arm. `MINUTES` is the time left in the booking or in the GPU cap, if less.
Do the `run` command for each arm with each seed.

```sh
python3 scripts/research/python_write_replay.py --self-check
python3 scripts/research/python_write_replay.py run --arm control --seed 1040 --manifest manifest.jsonl \
  --engine "$ENGINE" --rows rows.jsonl --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py score --seeds 1040 1041 --manifest manifest.jsonl --rows rows.jsonl
```

## Results

Added on 2026-12-13, after the last booking. No registered rule changed, and the script has no change after the registration.

| Event | Time (UTC) |
| --- | --- |
| Registration commit `d22fef75` | 2026-12-13 07:35:51 |
| First scored call | 2026-12-13 09:41:16 |
| Last scored call | 2026-12-13 15:51:35 |

The repeat used 5 bookings and 4.86 GPU hours: the proof, then one booking for each arm with each seed, in the registered order.
A sixth booking was refused before its start, because the disk of the development server had too little free space. It used no GPU time and made no call.
Each of the four runs finished all 101 requests. `score` ran one time, after the last booking.
A second run of `score` on the same rows, as a check, gave the same tables.
The SHA-256 of the private rows is `4f769cdf22c5697be064ec0c309c60f09c486e5b4d14c85283ab6f9fb25f2685`.

With the default seed, the changed script prints the same text for the rows of the first replay as the first replay recorded.

| Arm | Replies | Engine error | Output limit | No Python write | Python write | Failed | Share failed | Unmatched closing bracket |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 202 | 0 | 20 | 73 | 129 | 54 | 41.9 % | 42 |
| Replacement file | 202 | 0 | 20 | 82 | 120 | 0 | 0.0 % | 0 |

Replacement file against the control: difference +0.4186, lower bound +0.3246, upper bound +0.5211, outcome **EXPLAINS MOST**.

The fourth row of the decision rule applied. Each arm has 70 or more replies with a Python write, and no arm was stopped.
The share of the control is above 30 %. The lower bound is above 0. The share of the replacement file is at most half of the share of the control.

### Observations

- With the superseded file, 54 of 129 replies with a Python write failed. In 42 of the 54, the parser reported an unmatched closing bracket.
- With the replacement file, 0 of 120 replies with a Python write failed.
- No arm had an engine error. 20 replies of each arm stopped at the output limit.
- The control had 73 replies with no Python write, and the replacement file had 82.

### Established causes

- The superseded model file is an established cause of the Python writes that do not parse.
  With the same requests, engine and seeds, the share of failed replies fell from 41.9 % to 0.0 %.
  The size of the effect is 41.9 points, with a 95 % interval from 32.5 to 52.1 points.
- This holds for the conditions of this replay: these 101 requests, this engine image and start command, and these two files.

### Hypotheses

- The superseded file can also change other measured results, such as the number of replies with no Python write. This repeat registered no rule for them.
- A share of 0 of 120 does not show that the replacement file never gives a Python write that does not parse.
- This repeat did not test temperature 0, the quantization, the engine build, the tool-call format or a later file of the publisher.

### Next step

A new work item assesses each mechanism that was validated with the superseded file, and says which of them must be validated again.
It also selects the model file for the next registered tests, with the newest file of the publisher included.
Until then, no registered test starts a scored run with the superseded file. The replacement file stays on the development server.
