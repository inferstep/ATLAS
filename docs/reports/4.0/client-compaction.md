# The client's own compaction (P0-7)

Date 2026-12-05. Issue [#1093](https://github.com/inferstep/ATLAS/issues/1093). Part 8, section 8.8, row 0.5.
The experiment is P0-7 of Part 5, section 5.4.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

The client is OpenCode 2.2.7 in the image `phase0-client:gf258-verified`.
The image id is `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
The client compacts a long session by itself: it asks the model for a summary and replaces the old steps with it.

This commit fixes the method, the recognizer and the decision rules. The forced cases run after it.

## Method

A scripted endpoint takes the place of the model. It is a throwaway program, and it stays off the repository.
It listens on the Unix socket of the client container and records each request.
It answers each request from a script: a tool call, a text, a text cut at the output limit, or fixed bytes.
Each reply reports the usage numbers that the script names.
Each reply holds a mark with the number of its request.
The endpoint answers a summary request with a summary in the form that the client requires.

A private driver starts the client as `scripts/eval/phase0.py` does. It uses `client_argv`, `message_argv` and
`write_client_config` of that file at commit `c43901aade74aa807d96f2574f41e22a058f41e4`.
The work folder is a made-up folder with two small files. No benchmark task runs.
After each session, the driver saves the export that the client makes with `opencode session export`.

| Private file | SHA-256 |
|---|---|
| Scripted endpoint (`endpoint.py`) | `f41438d4c2e05d8699988b573407d80147f22933346c9bcb31f3f85c11a2d559` |
| Driver (`driver.py`) | `7f513d945e7fa312e8398e2491490af8abaa2a0c6b4c5171da5cce006bd6326c` |
| Case builder (`cases.py`) | `74dfa115ff81beb06ece9c762b75ca7c8fb578d114ba72fd059de20478385e3c` |
| The 20 forced cases (`forced.json`) | `db50440ec6d3a3fe5107cff5feb99dea6ddc7d1daaad513ad452fbfec9657a1a` |
| The 6 control cases (`control.json`) | `43b8dc6355bc330fd8776304e46c882aa526661fe9464801b12c3546a0dad9f8` |
| The 3 usage number probes (`reads.json`) | `a0feb819d46224971e579b192bb55413b71f57c6cef7a6bfb4959031c3c2c820` |

### The truth of a session

The export is the client's own record of the session. It is the truth for each case.
The export has one `compaction` message for each compaction, with the summary text.
The mark in that summary names the summary request.
The mark in the next assistant message names the request after the summary.
The recognizer does not read a mark, and it does not read the export.

### The trigger

The probe is the second work reply of a session: a tool call that reports a chosen total.
The prompt count is the total minus 50, and the completion count is 50.
The driver halves the range of the total until the two ends are near.
For the limits 32,768 (context) and 4,096 (output), the two ends are 1 token apart.
For the limits 65,536 and 4,096, 32,768 and 8,192, and 65,536 and 8,192, the two ends are at most 64 tokens apart.

Three probes find the usage number that the client reads. Each moves one number to 30,000 and keeps the other two
low: the prompt count, the completion count or the total.

Four replies cut at the output limit (`finish_reason` "length") test the cut as its own case.
Their totals are a quarter, a half and three quarters of the trigger, and the trigger minus 64.
One tool call reports the same numbers as the highest cut reply. It separates the cut from its numbers.

### The forced cases and the controls

The 20 forced cases use the context limits 32,768 and 65,536, with 10 cases each.
The reported total is the context limit minus 1,024.

| Shape | Cases | The compaction comes after |
|---|---:|---|
| Tool call | 6 | a reply with a tool call, as work reply 1, 3 or 5 |
| Tool call, two compactions | 2 | two replies with a tool call in one session |
| Cut reply | 6 | a reply cut at the output limit, as work reply 1, 2 or 4 |
| New user message | 6 | a final text reply, when the next user message arrives (`--continue`) |

If the client's record of a forced case has no compaction, a new session with the same shape and a higher total
replaces it. The report then gives the count of replaced cases.

The 6 control sessions report low usage numbers. They are two tool loops, a cut reply with a total of 5,096,
a session with two user messages, a session with three, and a user message that quotes the start of the summary prompt.

### The error cases

The error is the reply of the pinned engine image to a stream request that is longer than its context.
The scripted endpoint returns the same status, content type and body in 5 sessions:
as the reply to the first work request, in a tool loop (work request 3 and work request 6),
to the first work request after a new user message, and in the tool loop after a new user message.

## The recognizer

`recognize` in `scripts/research/client_compaction.py` reads one request and the state of its session.
It uses the headers and the body only.

- A request is a **summary request** when its last row is a user row that starts with a summary prompt of the client.
  The client has two such prompts. The first starts with "You MUST summarize the conversation".
  The second starts with "Update the existing checkpoint in the conversation above".
  The client sends the second when the session already has a checkpoint.
- A request is a **request after a summary** when its first user row starts with `<conversation-checkpoint>`,
  and its session did not show this row before.
- Each other request is **other**.

The state is the checkpoint row that each session last showed. The header `x-opencode-session-id` names the session.

The second summary prompt comes from the 60 calibration runs of arm A. Two of their requests end with it.
The earlier count of 20 summary requests did not include them, because it used the first prompt only.

## Decision rules

1. **The 20 forced cases.** A case counts for the summary request when the recognizer marks each summary request
   of the client's record. A case counts for the request after a summary in the same way.
   The rule of Part 5, section 5.4 holds only with 20 of 20 for each of the two.
2. **False marks.** A false mark is a mark on a request that the client's record does not name.
   The report gives the count for all requests of the forced cases and of the controls, beside the verdict.
3. **If the rule does not hold.** A session that the client compacts runs at Level 1 from that turn on.
4. **The 5 error cases.** A session recovers when, after the error reply, the client sends a summary request and
   then a work request, and the message ends with exit code 0.
   Below 5 of 5, the report states the limit of Level 0 in one sentence.
5. **One round.** The recognizer and these rules do not change after the forced cases run.

## What ran before this commit

14 sessions ran to build the endpoint and to test the tables of the script. None of them is a forced case.
They showed three facts. The export names each compaction.
A total of 24,576 started a compaction with the limits 32,768 and 4,096, and a total of 16,384 did not.
With an error text that was not the engine's own, the client did not send the request again.
The recognizer also ran on the 60 calibration runs, which gave the second summary prompt.
