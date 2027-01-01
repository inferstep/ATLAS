# Why the calibration supplied no three-task sessions

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Fifty of the 60 calibration runs had only one task scheduled. The other ten ran five three-task scripts with two seeds each.
Nine of those ten runs reached a shared resource limit. One client exited with an error. Only one run reached task two.

For the context replay (experiment C1, step 1), use a separate collection of short opening tasks in the same client session.
Pilot one session before spending time on the other nine. The replay has no pass or fail result yet.
The two collections are done. Ten qualifying sessions: reached. Eleven sessions qualify. See "Collection result" and "Second collection".

## Where the runs stopped

The record set is the final 60-run bare-client calibration in the private evaluation archive.
The 48 selected runs are a subset. The table counts each run once.

| Planned tasks | Tasks observed | What ended the run | Runs |
| ---: | ---: | --- | ---: |
| 1 | 1 | The script had one task. Its outcome does not affect eligibility. | 50 |
| 3 | 1 | The run used all 30 model calls. | 7 |
| 3 | 2 | The run used all 30 model calls. | 1 |
| 3 | 1 | The last reply took the run over 340,000 tokens. | 1 |
| 3 | 1 | The client exited after two continuations of a truncated reply. | 1 |

I matched the scheduled prompt text to user messages in the recorded work requests. Each run had one client session identifier.
All 60 counts matched the harness field `messages_sent`. Client recovery messages sometimes use the user role. Matching the scheduled text excludes them.

The harness sends each task after the preceding client command returns. Before sending it, the harness waits for outstanding requests and checks both limits.
Work calls and side calls share one allowance across the script. The harness preserves the session with `--continue`.
During the opening tasks, 239 of 263 admitted work requests ended with a request to use a tool. Ten side calls also used the allowance.
In the run that reached task two, its first work request was call 21. Task one and a side call had used 20 calls.
[Calibration harness at the recorded revision](https://github.com/inferstep/ATLAS/blob/e991d4b2df74c1d68bac9018304215433f26b194/scripts/eval/phase0.py#L317)

The token-limited run used 349,979 tokens on 30 calls. The relay withheld the last reply and recorded the token limit as the stop.
The client error occurred on call 13 with 107,574 tokens used. Three consecutive work replies reached the output length limit.
The client log confirmed that the second continuation also ended early. All ten script runs had zero grader errors.
These records establish the immediate stops. They do not establish why the opening tasks needed so many calls.

## Proposed collection

Use the existing bare client, model, harness, and five candidate workspaces. Make a separate, private C1 suite with five fixed scripts.
Keep the original calibration and its grades intact.

1. Give each script three real user tasks. First, ask for one small inspection of the workspace. Second, ask for an unrelated short action.
   Third, request a tool action that needs a fact from the first task. Leave that fact out of the third prompt.
2. Freeze the prompts, limits, script order, and two fresh seeds (9 and 10) before collection. Keep the same client session and workspace across all three tasks.
3. Use one graphics processing unit (GPU) booking of at most 120 minutes. Run only the first script with seed 9 as the pilot.
   Keep the calibration limits of 30 calls and 340,000 tokens per session, including side calls.
4. Count the pilot among the ten. Verify that three distinct scheduled prompts reached work requests under one session identifier.
   Require a delivered model reply to the third task and an intact request log. Stop after a failed pilot.
5. If the pilot qualifies, run the remaining nine script and seed pairs in the registered order. Apply the same checks to each.
   Stop on the first ineligible session, the tenth qualifying session, or the booking limit. Keep every attempt. Do not replace failures.

Ten sessions is the smallest possible collection from a starting count of zero. Ten attempts admit at most 300 model calls.
The historical median for the ten script runs was 6.8 minutes. Ten of the 20 short calibration runs ended normally within their limits.
Those ten used three to eight calls each. That supports testing short openings within the existing allowance. It does not predict the pilot outcome.
Raising only the call limit would leave the observed token and client stops in place.

Run the eligibility checks on a central processing unit before scoring any context method.
Report the number of prior names used in later tool calls for the new sessions and for the declared main sample.
The 60 calibration runs contained 1,589 such needs. The replay requires at least ten three-task sessions and 500 needs (Part 5, section 5.7).
Ten three-task sessions supply 30 tasks. The separate 40-task labeling requirement also needs at least ten other observed tasks.
Record the shorter openings and repeated seeds as limits on what the replay can establish.

## Reproduce the counts

Run these commands in the private final calibration folder. The first prints the table groups as planned tasks, observed tasks, stop, and run count.

```sh
jq -sr '
  map([.messages, .messages_sent, (if .messages == 1 then "single" else .stop end)])
  | group_by(.)[] | [.[0][], length] | @tsv
' runs.jsonl
```

The next command prints the SHA-256 fingerprint of the manifest followed by the request files in manifest order.

```sh
python3 - <<'PY'
import hashlib
import json
from pathlib import Path

manifest = Path("runs.jsonl").read_bytes()
digest = hashlib.sha256(manifest)
for line in manifest.splitlines():
    path = Path(json.loads(line)["requests_file"])
    digest.update(path.read_bytes())
print(digest.hexdigest())
PY
```

Expected fingerprint: `cbaf8dbff3637a105fe977df7b76610e1d784638efeb51e040183ddf1c0a8e58`.
From the repository root, run the loader check with `python3 scripts/research/phase0_recall_events.py --self-check`.

The loader also prints the counts of a record folder. Each count of sessions, observed tasks and needs in this report comes from this command.

```sh
python3 scripts/research/phase0_recall_events.py --count RECORD_FOLDER
```

It prints the runs, the sessions with three or more observed tasks, the sessions with a delivered reply to task three, the observed tasks,
the needs, the cut last replies with no event, and the calls with no result.
A need is a name in a tool call that occurs earlier in the same session. A name is an identifier of six or more characters or the base name of a path.
A cut last reply is a last reply that the output length limit cut inside a tool call. The loader gives it no event.
A call with no result is a tool call whose result the client removed when it compacted the history. The loader keeps the call with an empty output.

| Record set | Runs | Sessions with three or more observed tasks | Observed tasks | Needs | Cut last replies | Calls with no result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full calibration | 60 | 0 | 61 | 1,589 | 0 | 0 |
| Selected calibration | 48 | 0 | 49 | 1,342 | 0 | 0 |
| Arm comparison, arm A | 55 | 0 | 55 | 1,034 | 2 | 1 |
| Arm comparison, arm B | 56 | 0 | 57 | 1,138 | 1 | 0 |
| Arm comparison, arm C | 55 | 0 | 55 | 586 | 0 | 0 |
| New C1 collection | 9 | 9 | 27 | 43 | 0 | 0 |
| Second C1 collection | 3 | 3 | 9 | 16 | 0 | 0 |

Fingerprint of the selected calibration: `3ba5b2ed5e8e0b1a5409a6fcad59e9b076fe9146cdaa5353995e715131d09582`.

## The arm comparison has no three-task session

The arm comparison is the Phase 0 run of the same suite with three arms (A, B and C). It was not complete when this count was made.
The count uses a snapshot of 166 runs. Its fingerprint is `b172e98971d9e19bc15a14e7c40f2a34d40f1cde43253f305efebd07526bfba4`.
The fingerprint is the SHA-256 of the manifest and the request files of arm A, then of arm B, then of arm C.

The snapshot has no session with three observed tasks. The count command gives 0 for each arm.
Twenty-two runs had three tasks scheduled: seven in arm A, eight in arm B and seven in arm C.
Twenty-one of them stopped in task one. One run of arm B reached task two.
Sixteen runs used all 30 model calls. In the other six, the client ended in task one before the harness sent task two.
This command prints the tasks observed, the stop and the run count for the runs with three tasks scheduled. Run it in the folder of each arm.

```sh
jq -sr 'map(select(.messages >= 3) | [.messages_sent, .stop]) | group_by(.)[] | [.[0][], length] | @tsv' runs.jsonl
```

## Collection result

Ten qualifying sessions: reached. Eleven sessions qualify: eight in the first collection and three in the second collection.
The rest of this part is the first collection. It gave eight qualifying sessions, which is below ten.

The collection used the private C1 suite at commit `b1fdf63ababf2271c3e092c50654f3da2794c63b`, made at 2026-12-06T09:47:15Z.
The SHA-256 of its suite file is `843770495ef89aff130fb3b3983de453b2d5215c3453c1dd9f8fa8df77b025d0`.
The suite has five scripts on the five candidate workspaces of the calibration. The commit also holds the order, the seeds and the check of a session.
The loader and the count command were committed before the collection (commit `712b43bc`).

A session qualifies only if three different scheduled prompts are in work requests under one session identifier,
the third task has a delivered reply, and the request log is complete.
The frozen check counts a reply as delivered when it has visible text or a tool call.

| Attempt | Script | Seed | Messages sent | Tasks observed | Calls | Tokens | What ended the run | Qualifies |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 (pilot) | 1 | 9 | 3 | 3 | 8 | 39,734 | The client ended after task three. | yes |
| 2 | 2 | 9 | 3 | 3 | 8 | 39,458 | The client ended after task three. | yes |
| 3 | 3 | 9 | 3 | 3 | 8 | 39,973 | The client ended after task three. | yes |
| 4 | 4 | 9 | 3 | 3 | 8 | 39,093 | The client ended after task three. | yes |
| 5 | 5 | 9 | 3 | 3 | 9 | 45,630 | The client ended after task three. | yes |
| 6 | 1 | 10 | 3 | 3 | 8 | 39,361 | The client ended after task three. | yes |
| 7 | 2 | 10 | 3 | 3 | 9 | 49,624 | The client ended after task three. | yes |
| 8 | 3 | 10 | 3 | 3 | 8 | 40,622 | The client ended after task three. | yes |
| 9 | 4 | 10 | 3 | 3 | 7 | 37,284 | The client ended after task three. | no |
| 10 | 5 | 10 | | | | | Not started. The collection stopped after attempt 9. | |

Each call count includes one side call. No run reached a limit, and no request log has a gap.
The eight qualifying sessions have 24 observed tasks and 40 needs. The nine recorded sessions have 27 observed tasks and 43 needs.
The replay requires 500 needs (Part 5, section 5.7). The new sessions do not supply that number.
The fingerprint of the new record set (nine runs) is `bf23a0acf3aa78cdce04575d8b4b3a61eb4e41eb549054216759b388b47da32c`.

Attempt 9 is in the group "not decidable from the record" (Part 5, section 5.1, rule 5).
Its reply to task three ended normally with status 200. The engine counted 2,949 generated tokens for it.
The delivered reply holds 374 characters of reasoning text, no visible text and no tool call.
The record does not show where the other generated tokens went. The engine log does not keep the generated text.
One hypothesis is a fault in how the engine divides its output into reasoning, text and tool calls. No test of that hypothesis was made.
If a reply with reasoning text only counts as delivered, nine sessions qualify. Ten are not reached with either reading.
The frozen check stopped the collection at attempt 9, so attempt 10 was not started. No attempt was replaced or left out.

The booking was one slot of 120 minutes on one GPU. It started at 2026-12-06T10:26:53Z and ended at 2026-12-06T10:39:35Z: 13 minutes used.
These are the same as in the calibration: the harness commit `e991d4b2df74c1d68bac9018304215433f26b194`, arm A (the bare client),
the model file (SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`), the stock engine from the same folder with the same start command,
and the limits of 30 calls and 340,000 tokens.
The engine reports build `b12921-08dc1cea9`. The three images are also the same: the engine image `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`,
the grader image `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`
and the client image `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
The differences are the suite (new scripts with new seeds) and the port of the engine.

## Second collection

Ten qualifying sessions: reached. The two collections together have eleven qualifying sessions.

The first collection ended with eight qualifying sessions. The second collection ran six more attempts in a registered order.
It used the private C1 suite at commit `1137bce24d1cee8bd596d82b7fb6363221d1b8ba`, made at 2026-12-06T12:49:12Z.
That commit adds only a second order file and a second collection script. The suite file, the tasks and the check of a session are not changed.

| Attempt | Script | Seed | Messages sent | Tasks observed | Calls | Tokens | What ended the run | Qualifies |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 5 | 10 | 3 | 3 | 12 | 65,699 | The client ended after task three. | yes |
| 2 | 1 | 11 | 3 | 3 | 8 | 40,861 | The client ended after task three. | yes |
| 3 | 2 | 11 | 3 | 3 | 8 | 40,351 | The client ended after task three. | yes |
| 4 | 3 | 11 | no record | no record | no record | no record | The booking ended during the run. | no |
| 5 | 4 | 11 | | | | | Not started. Attempt 4 used the rest of the booking. | no |
| 6 | 5 | 11 | | | | | Not started. Attempt 4 used the rest of the booking. | no |

Each call count includes one side call. The three recorded runs reached no limit, and their request logs have no gap.
The frozen check gives "yes" for attempts 1 to 3. It cannot read attempt 4, because the harness wrote no run row and no request log for it.
No attempt was replaced or left out.

Attempt 4 is in the group "not decidable from the record" (Part 5, section 5.1, rule 5).
The harness writes the record of a run when the run ends. The booking ended first, so the run has no record.
The engine log shows six requests in attempt 4. Two of them had a prompt of 501 tokens each.
The first of the two generated until the window of 32,768 tokens was full. That took 13 minutes.
The second generated for 11 minutes, until the booking ended. The four other requests ended in one to six seconds each.
The engine log does not keep the generated text. The record does not show why the two replies did not end.
No test of a cause was made. Attempts 5 and 6 did not run, so they have no group.
A later replay of this title request gave thinking text that repeats: see the title request replay in the [silent reply replay](silent-reply-replay.md#title-request-replay-script-3-with-seed-11).

The second record set has three runs. Its fingerprint is `e42110ee4d2f18e303e5ec602f7e2e750c12051d6e5700cc741e8840b286c0e1`.
The fingerprint of the first record set is not changed.
The eleven qualifying sessions have 33 observed tasks and 56 needs: 24 tasks and 40 needs in the first collection, 9 tasks and 16 needs in the second.

The booking was one slot of 30 minutes on one GPU. It started at 2026-12-06T13:25:36Z and ended at 2026-12-06T13:56:10Z: 31 minutes.
The booking system stopped the script at the end of the slot. The start is after the time of the suite commit.

These are the differences from the first collection: the order file, the booking of 30 minutes, the record folder,
the minute after which no attempt starts (20, not 100), and no stop on a session that does not qualify.
The seeds are 10 and 11, not 9 and 10. The harness commit, the model file, the engine start command, the three images and the limits are the same.

### How to read the minimum of 500 needs

The replay requires ten three-task sessions and 500 needs (Part 5, section 5.7). The 500 needs are a number of the whole test set.
The full calibration supplies 1,589 needs. The new sessions supply the three-task sessions, with 56 needs.
The replay must give the found share of the three-task sessions as its own row, apart from the row of the whole test set.

## Limits of the new sessions

- The opening tasks are short by design. The sessions do not show how a long task uses earlier names.
- The scripts are five, with up to three seeds each. The sessions are not independent sessions.
- The second collection started after the first collection ended below ten. Its order was not part of the first frozen suite.
- The second collection did not stop on a session that did not qualify.
- No count of a context method existed when the second collection started.
- The collection has one model and one client.
- The twelve recorded sessions have 4.9 needs each on average. The calibration runs have 26.5.
