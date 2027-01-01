# Results of the product masking screen

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-11. [Issue #1140](https://github.com/inferstep/ATLAS/issues/1140). Part 8, section 8.8, row 2.5a.
This report gives the results of the registered comparison. [Registration](product-masking-screen.md)

**Masking: do not accept. The no-harm screen reports harm.**
With masking on, the model gave 22 invalid first replies. With masking off, it gave 20.
The registered rule fails on any increase. Both arms delivered 7 of 24 runs.

The matched replay measured a saving of 12.5 % of the engine prompt tokens at 16,384 original prompt tokens or more.
In that range, the median masked turn was 0.078 s faster than the control.
The crossover rule of experiment P0-6 did not confirm the threshold of 16,384 tokens.

An analysis after the round found that most of the extra invalid replies came before masking changed a request.
This analysis does not change the registered decision. Issue #1140 stays open, and the work stops for a reassessment.

## Candidate and settings

| Item | Value |
| --- | --- |
| Product commit | `097b15ca20589b658a4cb1d06857db29e2b08b97` |
| Launcher executable SHA-256 | `1e6d771dd6981c9c11b7427770465c90dc0b58cd203b9b259e66496f62a1de3f`. Two builds gave the same bytes. |
| Switch | Off by default. The launcher sets it for each arm. |
| Retention | The last three tool results. Masking starts at 16,384 original prompt tokens. |
| Window | Two slots of 32,768 tokens. Output limit 4,096 tokens. |

The launcher registers the product handler of the chat completions endpoint. It has no masking logic.
It sends chat calls through the harness listener, and token counts and health checks to the engine.
All other settings are the settings of the registration.

Later commits on the branch move the launcher to another folder and merge the work branch.
The masking code is the same, but the branch head is not the measured executable.

Each booking checked the engine before the first run. The check covered the build `b1-1579b02`, the image,
two slots of 32,768 tokens, the model alias, the actual flags, no control vector and no key.

## Data

The private round folder on the development server holds the records of both arms.
It also holds the launch records, the engine logs of each booking, the failure reviews and the replay rows.
The repository omits the records, because the development split is private.

A private manifest lists the SHA-256 of 1,828 files.
The SHA-256 of the manifest is `79fe92e47f1049ad135db0ffbb7d082e1ad93ba5cc6b614eb65dd74fbaf3dd4b`.

Each arm has 24 scored runs. All 48 runs have the harness status `ok` and no grader error.
The scorer checked the registered order and the start times of the runs.
For each request that reached inference, the engine log has exactly one engine call. No engine call was refused.

### Bookings

All bookings used the development RTX 5060 Ti. The times come from the booking scripts.

| Booking | Start (UTC) | Seconds | Scored runs | Stopped attempts | Replay sessions | End |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Check 1 | 09:38:01 | 216 | 0 | 0 | 0 | Found prompt reuse after a slot erase (see "Changes to the method") |
| Check 2 | 09:48:12 | 13 | 0 | 0 | 0 | The new check of the host prompt cache had an error |
| Check 3 | 09:52:28 | 147 | 0 | 0 | 0 | Passed |
| 1 | 10:04:07 | 5,494 | 24 | 0 | 0 | Too little time for the next pair |
| 2 | 11:44:21 | 4,392 | 14 | 0 | 0 | Too little time for the next pair |
| 3 | 13:25:20 | 850 | 0 | 1 | 0 | The scheduler stopped it: low disk space |
| 4 | 13:51:57 | 252 | 0 | 1 | 0 | The scheduler stopped it: low disk space |
| 5 | 14:28:30 | 3,769 | 6 | 1 | 0 | The harness could not find the grader image |
| 6 | 15:39:58 | 6,250 | 4 | 0 | 5 | Too little time for the next replay session |
| 7 | 17:33:33 | 809 | 0 | 0 | 1 | End of the round |
| Total | | 22,192 | 48 | 3 | 6 | |

The total is 6.16 GPU hours.

The scheduler stops a booking when the main disk of the development server has less than 6 GiB free.
Another session built and scanned large images at that time. Both stopped attempts were the same run.
The next booking repeated that run and kept the files of the stopped attempt.

In booking 5, the harness stopped before a run, because it could not find the grader image.
The image was present before and after. Many images were removed on the server at that time.
A slow container service is the probable cause, but this is not established.
No request was sent in that attempt. The next booking repeated the run.

## Screen result

The table comes from `scripts/research/masking_screen.py`. The measures have the definitions of the registration.

| Masking | Invalid first replies | Unknown calls | Completed | Delivered | Unverified | Eligible | Changed | Work prompt tokens (sum) | Median work prompt tokens | Median run seconds | Runs with engine refusals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| off | 20 | 0 | 24 | 7 | 0 | 6 | 0 | 3589665 | 9057 | 269.1 | 0 |
| on | 22 | 0 | 24 | 7 | 0 | 10 | 10 | 3612928 | 8936 | 268.25 | 0 |

The same 7 runs were delivered in both arms. No run was delivered in one arm only.

| Size group | Delivered, off | Delivered, on |
| --- | --- | --- |
| short | 5 of 8 | 5 of 8 |
| medium | 1 of 8 | 1 of 8 |
| long | 1 of 8 | 1 of 8 |

**Exposure.** With masking on, masking changed 10 requests in 5 runs.
Nine changes replaced old results. One change also cut an oversized result to fit the window.
With masking off, 6 requests in 6 runs met the masking rule. The rule was evaluated after each run on the original input.

### Undelivered runs

Each arm has 17 undelivered runs. Each one has a private review.

| Stop | off | on |
| --- | ---: | ---: |
| Call limit of the task | 7 | 7 |
| Token limit of the task | 9 | 9 |
| The client ended the run | 1 | 1 |

- **Established cause.** In 16 runs of each arm, the work failed a check of the task.
  In 1 run of each arm, the work passed the check, but the run used more tokens than its limit. The harness grades this as a failure.
- **Unknown cause.** The reviews did not find why the work failed. They did not study the workspaces or the transcripts.
- **Masking.** Masking changed no request in 12 of the 17 undelivered runs with masking on.
  In the other 5 runs, the control run of the same task and seed also failed. So masking caused no lost delivery.

## Where the arms differ

This analysis was done after the round. It is not part of the registered rule.

The client gives new call identifiers in each run. The analysis replaces each identifier by its order and then compares the engine input of the two arms.
Up to the first difference, the arms got the same engine input in 319 request pairs.
In all 319 pairs, the engine gave the same reply and the same prompt token count.
So, after a difference in the input, the two runs can take different paths.

| First difference in the engine input | Runs | Invalid before, off | Invalid before, on | Invalid in total, off | Invalid in total, on |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 15 | 12 | 12 | 12 | 12 |
| reasoning of an earlier reply, as the client sent it back | 3 | 3 | 3 | 4 | 9 |
| a masked result | 3 | 0 | 0 | 1 | 0 |
| a masked result and a different tool result in the same request | 1 | 0 | 0 | 2 | 0 |
| a different tool result | 2 | 1 | 1 | 1 | 1 |

- **Observation.** All of the net increase comes from the 3 runs where the first difference was earlier reasoning.
  In these runs, the arm with masking on had 5 more invalid replies after the first difference.
  Four of the 5 came before any request that masking changed, or in a run where masking changed no request.
- **Observation.** In the 4 runs where the first difference was a masked result, the arm with masking on had 0 invalid replies, and the control had 3.
- **Established.** In the 2 runs with a different tool result, the results had the same length and differed in a few digits.
  These tools give output that changes with time.
- **Established cause.** The endpoint writes status lines into the reasoning of a reply, and the client sends them back.
  The number of lines depends on the engine time. "Status lines in the returned history" gives the counts.
- **Hypothesis.** Variation in the returned history, not masking, caused the extra invalid replies.
  A screen with 24 runs in each arm cannot separate this variation from an effect of masking.
  With masking on, masking changed only 10 of the 373 requests that it checked.

### Status lines in the returned history

A later analysis (GF-832) found why the client sent back different reasoning text for the same earlier reply.
When the engine sends nothing for 15 s, the stream writer of the endpoint writes a status line into the reasoning of its reply.
The line has the form `ATLAS: waiting for engine, N s`. The endpoint writes one more line after each further 15 s.
So the reply that the client gets is the engine reply plus these lines.

The script `scripts/research/status_line_history.py` at commit `237a0c6d` prints these counts on the round. It prints counts only.

| Count | off | on |
| --- | ---: | ---: |
| Engine replies | 389 | 397 |
| Client replies with reasoning that differs from the engine reasoning | 125 | 122 |
| Of these, with an engine time of 15 s or more | 123 | 119 |
| Of these, equal after removal of the status lines | 118 | 116 |
| Status lines | 310 | 307 |
| Status lines of the form `waiting for engine, N s` | 310 | 307 |
| Sent-back assistant reasoning texts | 268 | 262 |
| Of these, equal to an endpoint reply | 268 | 262 |
| Engine replies that hold a status line in the reasoning of the engine | 13 | 11 |

- **Established: the client changes nothing.** Each of the 530 reasoning texts that the client sent back is equal to a reply of the endpoint.
  A text with a status line matches no engine reply, because the engine did not write the line.
- **Established: the status lines of the endpoint cause the difference.** The reasoning differs in 247 of 786 replies.
  Of these, 242 had an engine time of 15 s or more, and 234 are equal to the engine reasoning after removal of the status lines.
  All 617 status lines have the one form. The engine time decides the number of lines, so two equal runs can get different histories.
- **The other 13 replies.** 13 of the 247 replies are not equal after removal of the lines. The script does not separate them.
  A private analysis of the round did: the harness replaced 9 replies at a run limit, and in 4 the engine reply itself holds the line.
- **Established: the endpoint can remove this difference, but the screen did not use that path.**
  Rule 8 of Part 3, section 3.12 of the plan removes the status lines from the returned history on the checked path (GF-763).
  The launcher of this screen set only the masking switch. The form checks were off, so the requests did not go on the checked path.
  The harness cannot remove the difference in a live run, because the engine time decides the lines.
- **Observation.** 24 of 786 engine replies hold a line of this form in the reasoning that the engine wrote.
- **Hypothesis, not established.** The model copies the line from the returned history. No run tested this.
- **Second source.** Tool output that depends on the time also makes live paired runs differ: the 2 runs with a different tool result above.
  Rule 8 does not remove this source. A paired replay does not use the live history, so it has neither source.

## Matched replay

The replay used the 6 control runs that had at least one request that met the masking rule.
Each session sent its recorded client requests in their order through a new launcher, once with masking off and once with masking on.
The order of the two forms alternated by session. Both slots were erased before each form.
The engine generated the recorded output length of each request, on slot 0 for work and slot 1 for side calls.
The clock ran around each client request, so it includes the token counts of the masking rule.
All 127 work turn pairs were valid.

| Original prompt tokens | Paired turns | Sessions | Engine prompt tokens off (sum) | on (sum) | Median cached off | on | Median turn s off | on | Difference s | At least 3 turns from 2 sessions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 to 8,191 | 64 | 6 | 433,480 | 433,480 | 6,362 | 6,362 | 5.152 | 5.062 | -0.090 | yes |
| 8,192 to 16,383 | 57 | 5 | 695,122 | 695,122 | 10,818 | 10,818 | 17.039 | 17.110 | +0.071 | yes |
| 16,384 to 24,575 | 4 | 4 | 68,034 | 56,749 | 15,853 | 4,069 | 19.303 | 21.633 | +2.330 | yes |
| 24,576 or more | 2 | 2 | 62,365 | 57,332 | 4,180 | 4,180 | 30.901 | 30.040 | -0.861 | no |
| 16,384 or more (operating range) | 6 | 6 | 130,399 | 114,081 | 10,029 | 4,122 | 26.706 | 26.628 | -0.078 | yes |
| all | 127 | 6 | 1,259,001 | 1,242,683 | 7,604 | 7,506 | 8.641 | 8.707 | +0.066 | yes |

- **Token saving.** In the operating range, the engine got 12.5 % fewer prompt tokens with masking on.
- **Cache.** In the operating range, the median of the cached tokens fell from 10,029 to 4,122.
  Masking changes an earlier part of the prompt, so the engine cannot use the cached copy of the rest.
- **Timing.** In the operating range, the median masked turn took 0.078 s less than the control. This meets the registered timing condition.
- **Crossover.** The P0-6 rule finds no threshold where masking is faster in every band above it that has enough turns.
  The band from 16,384 to 24,575 tokens has 4 turns from 4 sessions, and masking was 2.330 s slower there.
  So the replay does not confirm the earlier threshold of 16,384 tokens on the product pin.
- **Layout repair.** The registered repair moves result bodies to the end of the prompt. This changes the message order, which the masking rule must keep.
  So this report does not apply the repair. A repaired layout is a new candidate that needs its own evidence.

## Decision

The registration requires actual exposure, a measured token saving, the timing check and both no-harm conditions.

| Condition | Result |
| --- | --- |
| Exposure | Met: masking changed 10 requests. |
| Token saving | Met: 12.5 % fewer engine prompt tokens in the operating range. |
| Timing | Met in the operating range, by 0.078 s. The crossover is not confirmed. |
| No more invalid first replies | **Not met: 22 against 20.** |
| A loss of fewer than 3 deliveries | Met: 7 against 7. |

Masking is not accepted. The switch stays off. Issue #1140 stays open, and the work stops for a reassessment.

## Changes to the method

- **Host prompt cache off.** Check 1 found that the engine reused 521 of 526 prompt tokens of a request after both slots were erased.
  The engine keeps a copy of earlier prompts in host memory. So the runs were not isolated.
  Both arms ran with `LLAMA_ARG_CACHE_RAM=0`, as in the earlier timing study. The private method record has this change with a time before booking 1.
  This report does not measure masking with the host prompt cache on.
- **Container limits.** The engine container had a memory limit of 10 GiB and no limit on locked memory, as in the engine conformance run of the product pin.
  The highest engine memory was 9.29 GiB, in booking 6. No booking recorded an out-of-memory event.
- **Scorer version.** The scorer of the work branch at `a7465d58` adds checks of the order and of the records.
  It gives the same table as the scorer of the product commit.

## Limits

- The screen has 12 tasks and 2 seeds: 24 runs for each arm.
- The result is for this client, this model and this engine only.
- The engine log shows 24 calls on slot 0 in each arm. All other calls were on slot 1: 365 with masking off and 373 with masking on.
- The replay has few turns above 16,384 tokens: 6 turns from 6 sessions.
- The reviews give the failed check but not the reason for the failure.

## How to run it again

Run these commands on the development server.
`ROUND` is the private round folder. `SUITE` is the private suite. `CHECKOUT` is a checkout of the branch of this report.

```sh
(cd "$CHECKOUT" && python3 -m pytest -q tests/e2e/test_masking_screen.py)
cd "$ROUND"
sha256sum --check --quiet manifest.sha256 && sha256sum manifest.sha256
python3 "$CHECKOUT/scripts/research/masking_screen.py" "$SUITE" "$ROUND/off" "$ROUND/on"
python3 -B analyse.py replay
python3 -B divergence.py "$CHECKOUT"
python3 "$CHECKOUT/scripts/research/status_line_history.py" "$ROUND/off" "$ROUND/on"
```

The second command prints the manifest SHA-256 of "Data". The third prints the table of "Screen result" and `HARM`.
The fourth prints the table of "Matched replay". The fifth prints the table of "Where the arms differ".
The last prints the counts of "Status lines in the returned history".
The private scripts `screen.py` and `replay.py` ran the collection. The manifest includes them.
