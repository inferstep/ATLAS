# The gain of the silent reply check: a paired replay with the check off and on

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-15, before any scored call. The results come after the last booking, in the section [Results](#results).

A **silent reply** is a reply in which the model generates empty thinking parts, and the engine sends no part of them to the client.
The client waits and sees nothing. The [silent reply replay](silent-reply-replay.md) describes such replies.

The **silent reply check** is a mechanism of the endpoint (the switch `SilentChecks`). While a reply streams, it asks the engine for the token count of the slot every 2 seconds.
When the engine has generated 1,000 tokens more than it delivered, the check stops the reply and sends a repair request. This stop is a **cut**.
The switch is off in the product. This measurement decides whether the switch goes on or the code of the check is deleted.

- Issue: [#1142](https://github.com/inferstep/ATLAS/issues/1142).
- Rule of the project: [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md). A mechanism needs a measured gain, or its code is deleted.
- ATLAS 4.0 plan: Part 8, section 8.8, row 2.5c.

## Question

With recorded client requests, does the endpoint with the check on give more valid replies and use fewer generated tokens than the endpoint with the check off?

## Arms

One endpoint program is built for each arm. Both come from one clean checkout of the commit that adds this registration.

| Arm | Program |
| --- | --- |
| OFF | The unchanged commit. `SilentChecks` is false. |
| ON | The same commit with one changed line: `SilentChecks` is true in `services/proxy/cmd/atlas-endpoint/main.go`. |

Each other switch has its position of that commit in both arms. The form checks and the masking are on. The loop checks and the reasoning loop checks are off.

## Model file

The model file is `gemma-4-12b-it-Q4_K_M.gguf` of the repository `unsloth/gemma-4-12b-it-GGUF` at the revision `fc034cfff751157913579611efad8462ac1be606`.
Its size is 7,121,861,440 bytes. Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.

The choice follows two results that were on the development branch before this registration:

1. The [repeat of the Python write replay](python-write-replay-repeat.md) gave EXPLAINS MOST. Thus the superseded file of the development server is not used.
2. The [model file selection](model-file-selection.md) that followed gave NEWEST FILE. The file above is that file.

## Fixed inputs

- The engine image is `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, with llama.cpp at the commit `1579b025`.
- The engine has 2 slots of 32,768 tokens each. Its host prompt cache is off (`LLAMA_ARG_CACHE_RAM=0`).
- The endpoint gets `ATLAS_PARALLEL_SLOTS=2`. Each arm has its own home folder, key file and port.
- The script is `scripts/research/silent_check_replay.py` of the commit that adds this registration. Both arms use the same engine process in a booking.
- The script erases both engine slots before each client request. Thus each request starts with an empty cache.
- The script removes the recorded slot number (`id_slot`) from the request and adds the recorded seed of the run. It changes nothing else.
- Each client request has a new session header. Thus no request continues the saved turns of another one.
- A local recorder is between the endpoint and the engine. It forwards each request and keeps the engine calls and the slot polls.
  When the endpoint closes a streaming reply, the recorder closes its own connection to the engine at once.

## Sample

The source is the replacement round of P0-5, the acceptance run of the Phase 0 prototype. The sample uses its three arms A, B and C.
A candidate is a recorded model call that has tools and a token count. The **undelivered tokens** of a reply are its generated tokens minus its delivered parts.
Equal requests count one time. The SHA-256 of the request, without the slot number, identifies it. The first record of a request gives its task and its seed.

| Set | Requests | Rule |
| --- | ---: | --- |
| Silent set (S) | 113 | All distinct requests whose recorded reply had 1,000 or more undelivered tokens |
| Healthy set (H) | 100 | A draw with `random.Random(1044)` from the 2,809 sorted distinct requests whose recorded reply had fewer |

- The silent set comes from 20 tasks, the healthy set from 24 tasks, and both sets together from 24 tasks.
- The SHA-256 of the private request list is `10edf65c13bad51486ac41d6e1c343e1683e3c104c46a003c5394cd08a967322`.
- The 113 silent requests come from sessions with the superseded model file. With the file of this measurement, a part of them can give a reply that is not silent.
  Thus the decision rule counts the silent replies of the OFF arm, not the recorded ones.
- In the arms B and C, the recorded request is the request that the prototype sent to the engine. It can hold a repair prompt or a shortened tool result of that round.

## Run

- The 213 pairs run in the order of the request list, which is sorted by the request SHA-256. An even place runs OFF and then ON. An odd place runs ON and then OFF.
- The script writes both rows of a pair together, or neither. A pair that a booking stops runs again in the next booking.
- The **proof** is 4 pairs: the first 3 requests of the silent set and the first request of the healthy set, with seed 1.
  It has its own rows file and its own home folders. It has no score. It shows that a cut reaches the engine and that the slot polls are counted.

### One-slot check

The [silent reply replay](silent-reply-replay.md#open-work) left one open point: two requests at the same time on an engine with one slot.
The risk is that a waiting request reads the token count of the running request and is cut.

- The engine has one slot of 32,768 tokens. The endpoint is the ON program with `ATLAS_PARALLEL_SLOTS=1`.
- Request A asks for a long list of numbers, which needs more than 1,000 tokens. Request B asks for a short list. It starts 1.5 seconds after request A.
- The check passes when each condition is true:
  1. Both client replies have the status 200, and the engine got exactly 2 calls.
  2. Request A generated more than 1,000 tokens.
  3. Request B reached the engine before the end of request A.
  4. Request B got its headers after the end of request A. The two times come from two threads, so the tolerance is 0.1 seconds.
  5. No reply was cut.

If the one-slot check fails, the work stops and reports the defect. No scored call runs.

## Measures

- **Valid reply**: the client status is 200, the reply has a finish reason, and `reply_counts` of `scripts/research/masking_screen.py` does not call it invalid.
  A reply with no text and no tool call is invalid.
- **Silent in OFF**: the first engine call of the OFF row has 1,000 or more undelivered tokens.
- **False stop**: a cut in the ON row of a request that is not silent in OFF.
- **Generated tokens**: the sum over all engine calls of a row, the repairs included. A complete call gives its `completion_tokens`. A cut call gives the last count that the slot showed.
- The **bounds** are the 5th and the 95th percentile of 10,000 bootstrap draws over whole tasks, with seed 1044.

### Validity checks

`score` makes the first five checks. The last two come before `score`. If one of these two fails, the outcome is NO RESULT and `score` does not run.

1. The rows file has 426 rows for 213 pairs.
2. OFF has one row for each request, with its recorded seed.
3. ON has one row for each request, with its recorded seed.
4. OFF has no slot poll.
5. ON has slot polls. This is the sum over all ON rows, because a reply of less than 2 seconds has no poll.
6. The saved turns of the OFF home folder have no gate record of the loop gate. A cut writes such a record.
7. The one-slot check passed.

## Decision rule

The rule uses both sets together, if a row does not name one. Use the first row that applies:

| Outcome | Condition |
| --- | --- |
| NO RESULT | The GPU cap stops the run before the 213 pairs finish, or a validity check fails. |
| DELETE CODE (too few silent replies) | Fewer than 10 requests of the silent set are silent in OFF. |
| DELETE CODE (harm) | The 95th percentile of the share of valid replies in ON minus the share in OFF is less than 0, or the false stops are more than 1 % of the requests that are not silent in OFF. |
| SWITCH ON (gain) | The 5th percentile of that difference is more than 0, and ON generated fewer tokens than OFF, and the false stops are at most 1 %, and the one-slot check passed. |
| DELETE CODE (no difference) | Each other case. |

- Fewer tokens alone do not switch the check on. The form checks of both arms also repair an empty reply, so OFF can get a valid reply after a silent one.
- The script also prints the cost of the slot polls, on the pairs with equal replies in both arms. That table is description only.
- The script also prints how many replies of OFF reach 256, 512 and 1,000 undelivered tokens. That table is a descriptive fit only. It enters no outcome and changes no limit.

## GPU cap and stopping rule

- The cap is 10 GPU hours in at most 8 bookings, with the proof and the one-slot check included. One booking has at most 120 minutes.
  A booking counts from the start to the end of its booking script.
- The first booking runs the proof and the one-slot check. The later bookings run the 213 pairs.
- `score` runs one time for the decision, after all 213 pairs. A second run only shows that its output is identical.
- No later commit changes a rule of this registration or the script.
  If a fault of the script makes a change necessary, the report names the change and its reason, and all pairs run again inside the cap.

## Limits known before the run

- The primary measure is the valid reply to one request, not the delivered task. ADR 0024 asks for a gain on delivered tasks.
  Thus a gain here shows that the check rescues replies. It does not show that more tasks are delivered.
- The replay sends single requests with an empty cache. It does not measure a full session, and it does not show what the client does after a repaired reply.
- A cut call counts the tokens up to the last slot poll. The engine generates some more tokens before it sees the closed connection. Thus the tokens of ON are a small undercount.
- The result is for one model file, one engine commit and the switch positions of one endpoint commit.

## Amendment of 2026-12-15: a rented machine and a cut probe

This amendment comes before any scored call. It changes the machine and adds one probe without a score.
The sample, the two programs, the engine, the measures, the decision rule and the GPU cap do not change.

**The machine.** The measurement moves from the development server to a rented machine, because other tests wait for the card of that server.
The [check of the rented machines](https://github.com/inferstep/ATLAS/blob/dev/docs/reports/4.0/rented-gpu-worker-check.md) compares the first of these machines with the development server.
No scored call runs before that check passes.
It passed before the first scored call, with the result IDENTICAL. The two proof requests on the machine of this measurement also gave the same replies as the development server.

| Part | Value |
| --- | --- |
| Machine | An on-demand virtual machine of Vast.ai, host id 70221, machine id 38619 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Driver | 580.95.05 |

- All 213 pairs run on this machine. The proof and the one-slot check run there again before the first scored pair, and both must pass.
- The development server ran two bookings and no scored call. The first booking (220 seconds) ran the proof and the one-slot check, which passed.
  The second booking (88 seconds) ran only the cut probe. Both count against the GPU cap. On the rented machine, each start of the booking script counts as one booking.
- The times of this measurement are descriptive. They are not compared with the development server.
- The recorded requests of the sample go to the rented host. No key and no secret goes there. The data is deleted before the machine is destroyed.

**The cut probe.** The registration says that the proof shows that a cut reaches the engine. The first proof had no silent reply, and thus no cut.
The cut probe shows a cut without a change of the registered script. It asks the engine for a long list of numbers, with the complete list as the stop text.
The engine holds back text that can be the start of the stop text. Thus it generates tokens and delivers nothing.
The probe passes when the ON program cuts the first reply at 1,000 or more tokens, and the repair gets its headers less than 5 seconds after the cut.
The probe passed on the development server. It runs again on the rented machine before the first scored pair. If it fails, no scored call runs.

## Commands

`ROUND_A`, `ROUND_B`, `ROUND_C`, `MANIFEST`, `ROWS`, `HOMES`, `OFF`, `ON` and `ENGINE` name private inputs, the two programs and the address of the engine.

```sh
python3 scripts/research/silent_check_replay.py select --manifest "$MANIFEST" "$ROUND_A" "$ROUND_B" "$ROUND_C"
python3 scripts/research/silent_check_replay.py run --manifest "$MANIFEST" --rows "$ROWS" --engine "$ENGINE" --off-binary "$OFF" --on-binary "$ON" --homes "$HOMES" --minutes 100
python3 scripts/research/silent_check_replay.py one-slot-check --engine "$ENGINE" --on-binary "$ON" --homes "$HOMES"
python3 scripts/research/silent_check_replay.py score --manifest "$MANIFEST" --rows "$ROWS"
```

The proof adds `--proof` to the second command.

## Results

**Outcome: DELETE CODE (too few silent replies).** With the check off, 1 of the 113 requests of the silent set gave a silent reply. The rule needs 10.
Thus the code of the silent reply check is deleted, as [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) says. A separate change does this. Until then, the switch stays off.

| Fact | Value |
| --- | --- |
| Registration commit, and commit of both programs | `6342002410fe43ca9cdf62579af3d7d87e186f8d`, 2026-12-15 17:59:51 UTC |
| First scored call | 2026-12-15 19:33:19 UTC |
| Start of the last scored call | 2026-12-15 22:10:12 UTC |
| SHA-256 of the OFF program | `7feb2eafd20f66aebaafdaa47d91a061a6af0345e46f1795576a08ea676f1973` |
| SHA-256 of the ON program | `109f7e33c04495ab7d8e381a83c3f1131dcb054070e51a90628dc24fd60a6d10` |
| Difference of the two programs | One changed line in `services/proxy/cmd/atlas-endpoint/main.go` |
| SHA-256 of the model file, checked in each booking | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| SHA-256 of the private request list | `10edf65c13bad51486ac41d6e1c343e1683e3c104c46a003c5394cd08a967322` |
| SHA-256 of the private rows file | `585d7416caf7b26c2d83d738c5d96d4ba6845591ba24422b6dcc6e9e00db8c80` |

### Output of `score`

A second run gave an identical output. The text below is not changed.

```text
| Validity check | Result |
| --- | --- |
| 213 pairs give 426 rows | pass |
| OFF has one row for each request, with its seed | pass |
| ON has one row for each request, with its seed | pass |
| OFF has no slot poll | pass |
| ON has slot polls | pass |

Outcomes

| Set | Check | Replies | Engine errors | Silent replies | Valid replies | Cuts | False stops | Generated tokens | Net saved tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | OFF | 113 | 0 | 1 | 106 | 0 | 0 | 96378 | 0 |
| S | ON | 113 | 0 | 0 | 107 | 1 | 0 | 93447 | 2931 |
| H | OFF | 100 | 0 | 0 | 100 | 0 | 0 | 50990 | 0 |
| H | ON | 100 | 0 | 0 | 100 | 0 | 0 | 50990 | 0 |
| S and H | OFF | 213 | 0 | 1 | 206 | 0 | 0 | 147368 | 0 |
| S and H | ON | 213 | 0 | 0 | 207 | 1 | 0 | 144437 | 2931 |

Bootstrap over 24 whole tasks, S and H

| Difference | Estimate | 5th percentile | 95th percentile |
| --- | --- | --- | --- |
| Share of valid replies, ON minus OFF | 0.004695 | 0 | 0.014085 |
| Mean generated tokens, OFF minus ON | 13.760563 | 0 | 41.28169 |

Poll load: 212 pairs with equal replies and a slot poll in ON

| Measure | OFF | ON | ON minus OFF |
| --- | --- | --- | --- |
| predicted_ms / predicted_n, mean | 21.298711 | 21.30275 | 0.004038 |
| predicted_ms / predicted_n, median | 21.337357 | 21.331971 | -0.005386 |
| wall_ms, mean | 19435.306132 | 19426.632547 | -8.673585 |
| wall_ms, median | 11324 | 11327.45 | 3.45 |

Threshold fit on the OFF replies (descriptive only, no part of the outcome)

| Threshold | Silent replies at or above | Other replies at or above | Most tokens after the threshold, silent replies |
| --- | --- | --- | --- |
| 256 | 1 | 0 | 3840 |
| 512 | 1 | 0 | 3584 |
| 1000 | 1 | 0 | 3096 |

DELETE CODE (too few silent replies)
```

### Validity checks before `score`

- **Saved turns**: the OFF home folder has no gate record of the loop gate. The ON home folder has one, with the decision `repair`. It is the record of the one cut.
- **One-slot check**: it passed on both machines. In each run, both replies had the status 200, the engine got 2 calls, and no reply was cut.

| Machine | Tokens of A | Tokens of B | B reached the engine before the end of A | B got its headers after the end of A |
| --- | ---: | ---: | ---: | ---: |
| Development server | 2,292 | 171 | 50.326 s | 0.004 s |
| Rented machine | 2,292 | 171 | 45.670 s | 0.005 s |

- **Cut probe**: it passed on both machines. The cuts came at 1,046 to 1,054 tokens on the development server and at 1,089 to 1,094 tokens on the rented machine.
  The repair got its headers 0.027 and 0.040 seconds after the cut.

### Bookings and cost

| Booking | Machine | Time on 2026-12-15 (UTC) | Seconds | Content |
| --- | --- | --- | ---: | --- |
| 1 | Development server | 18:48:32 to 18:52:12 | 220 | Proof and one-slot check |
| 2 | Development server | 19:14:16 to 19:15:44 | 88 | Cut probe. Then we stopped it, because the measurement moved to the rented machine |
| 3 | Rented machine | 19:20:13 to 19:23:43 | 210 | Proof and one-slot check |
| 4 | Rented machine | 19:31:21 to 21:26:53 | 6,932 | Cut probe and 166 scored pairs |
| 5 | Rented machine | 21:26:53 to 21:27:40 | 47 | No pair. The engine did not start |
| 6 | Rented machine | 21:40:03 to 22:10:21 | 1,818 | Repeat check and 47 scored pairs |

The sum is 9,315 seconds, or 2.59 GPU hours of 10, in 6 bookings of 8.

The rented machine cost 0.71 US dollars: 3.40 hours at 0.2011 dollars an hour, from 19:03:50 to 22:27:37 UTC. The mean use of its card was 72 %.
Its records were copied to the development server with equal SHA-256 values. Then the data on the machine was deleted, and the machine was destroyed.

### Deviation: a driver update during booking 4

At 20:11 UTC, an automatic update of the rented machine replaced the driver library 580.95.05 with 580.196.07. The loaded kernel module stayed at 580.95.05.
Booking 4 continued with the engine process that it had started at 19:32 UTC. Booking 5 could not start an engine, because the library and the module were different.
The library 580.95.05 was then installed again, without a restart, and the automatic updates were stopped. The two proof requests gave the same replies as the development server again.

96 pairs of booking 4 started after the update. Before the next scored pair, we added a check without a score. Its rule was written before it ran:
repeat the first 2 and the last 2 of these pairs, and go on only if the 4 replies of OFF are equal to the recorded ones. All 8 replies of OFF and ON were equal.
Thus no scored pair ran again. The script, the sample and the rules did not change.

### Change of the script after the measurement

The registration says that no later commit changes the script. One later commit changes it, because the code scan of the pull request refuses a text that repeats 4 times.
The commit gives the text `"application/json"` one name, `JSON_TYPE`. It changes nothing else, and it corrects no fault, so no pair ran again.

- All calls of this measurement used the script of the registration commit.
- With the name replaced by its text, the syntax tree of the new script is equal to that of the registration commit.
- `score` of the new script gives an output that is identical to the one above.

### Observations

- The undelivered tokens of the OFF replies are in two clear groups: one reply has 4,096, and the other 212 replies have 15 or fewer. Thus a threshold of 256, 512 or 1,000 finds the same one reply.
- In the one silent case, the check did its work. In OFF, the engine generated 4,096 tokens in 94 seconds and delivered no part of them. The reply was not valid.
  ON cut the reply at 1,050 tokens, and the repair gave a tool call with 115 tokens. The client had a valid reply after 32 seconds.
- The other 212 pairs had equal replies in both arms. There was no false stop. The slot polls had no visible cost.
- The other 6 invalid replies are the same in both arms. They reached the limit of 4,096 tokens, but the engine delivered these tokens. The silent reply check does not look for such replies.

### Hypotheses

Two differences from the recorded sessions can be the reason that 112 of the 113 requests did not give a silent reply again:

- **The model file.** The recorded replies came from the superseded file. The newest file has other weights and another chat template ([comparison](model-file-selection.md#comparison-of-the-two-candidates-without-the-graphics-card), [weights of the superseded file](python-write-replay.md)).
- **The cache state.** The replay sends one request with an empty cache. In the recorded sessions, the earlier requests could fill the cache.

The [second silent reply replay](silent-reply-replay.md#second-replay-the-seed-of-the-run-the-cache-state-and-the-token-lines) agrees with both.
It used the superseded file and the complete recorded sessions, and the two silent replies that it tested came again each time.
This measurement changed both at the same time, so it cannot separate them. A run with the superseded file cannot change the decision, because ATLAS now names the newest file for this model.

### Established causes

- Booking 5 failed because of the driver update. The machine reported different versions of the library and the module, and the engine started again after the library was put back.
- The cause of the silent replies is not established here.

### Limits of the result

- The result is for single requests with an empty cache, one model file and one engine commit. Silent replies in full sessions with this model file were not counted.
- One silent reply is too few to estimate a gain. The result says that silent replies are rare in this sample. It does not say that the check does not work.
- The tokens of ON are a small undercount. The engine generates some tokens between the last slot poll and the closed connection.
- Each other switch had its position of the registration commit: the form checks and the masking were on, and the loop checks were off.
- The plan of this work estimated a script of 350 lines. The script of the registration commit has 810 lines, because it also holds the recorder, the one-slot check and the score.
