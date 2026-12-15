# The gain of the silent reply check: a paired replay with the check off and on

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

No scored call has run. A later commit adds the results here.
