# Why the calibration supplied no three-task sessions

Fifty of the 60 calibration runs had only one task scheduled. The other ten ran five three-task scripts with two seeds each.
Nine of those ten runs reached a shared resource limit. One client exited with an error. Only one run reached task two.

For the context replay (experiment C1, step 1), use a separate collection of short opening tasks in the same client session.
Pilot one session before spending time on the other nine. The replay has no pass or fail result yet.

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
