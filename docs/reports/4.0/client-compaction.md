# The client's own compaction (P0-7)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-05. Issue [#1093](https://github.com/inferstep/ATLAS/issues/1093). Part 8, section 8.8, row 0.5.
The experiment is P0-7 of Part 5, section 5.4.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

The client is OpenCode 2.2.7 in the image `phase0-client:gf258-verified`.
The image id is `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
The client compacts a long session by itself: it asks the model for a summary and replaces the old steps with it.

The sections from "Method" to "What ran before this commit" are from the commit before the forced cases ran.
The sections after them hold the results.

**Result: the rule of Part 5, section 5.4 holds.** The recognizer marked the summary request in 20 of 20 forced cases
and the request after a summary in 20 of 20, with 0 false marks on 192 requests.
The client recovers from the engine's context error in 5 of 5 sessions, when the reply to its summary request is valid.

**Correction of the trigger.** The section "The controlled check of the tool result" is from a later commit.
It corrects the rule of the trigger: the client also counts its estimate of the rows after the last reply.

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
At least two of these pilot sessions had a compaction. They are not part of the 20 scored cases.
They showed three facts. The export names each compaction.
A total of 24,576 started a compaction with the limits 32,768 and 4,096, and a total of 16,384 did not.
With an error text that was not the engine's own, the client did not send the request again.
The recognizer also ran on the 60 calibration runs, which gave the second summary prompt.

## Result: the trigger

The client starts a compaction when the prompt count plus the completion count of a reply reaches a fixed number.
It does not read the reported total.
The controlled check, later in this report, corrects this rule.
The numbers of the table below are correct only for the tool row of the trigger search, which has 82 characters.
The other probes of this section have other rows after the reply. For example, a cut reply has a recovery message.

| Context limit | Output limit | Largest number without a summary request | Smallest number with one |
|---:|---:|---:|---:|
| 32,768 | 4,096 | 16,746 | 16,747 |
| 32,768 | 8,192 | 16,704 | 16,768 |
| 65,536 | 4,096 | 49,514 | 49,515 |
| 65,536 | 8,192 | 49,472 | 49,536 |

The rule that fits is: a compaction starts when prompt count + completion count >= context limit - 16,021.
Two context limits support the number 16,021. No third context limit ran.
The runs with the output limit 8,192 find the trigger only to 64 tokens. Their range includes the exact number
of the output limit 4,096. Thus the runs show no effect of the output limit, but they do not prove that there is none.

| Probe | Prompt | Completion | Total | Summary request |
|---|---:|---:|---:|---|
| Only the prompt count is high | 30,000 | 50 | 1,050 | yes |
| Only the completion count is high | 1,000 | 30,000 | 1,050 | yes |
| Only the total is high | 1,000 | 50 | 30,000 | no |

A second rule also fits all rows above and the cut replies below: the larger of the two counts >= context limit - 16,071.
Three probes with equal counts ran after the review of this report, to separate the two rules.
They used the limits 32,768 and 4,096. The second rule expects no summary request in any of them.

| Prompt | Completion | Sum | Summary request |
|---:|---:|---:|---|
| 9,000 | 9,000 | 18,000 | yes |
| 8,400 | 8,400 | 16,800 | yes |
| 8,300 | 8,300 | 16,600 | no |

The second rule does not fit. The sum rule fits all 76 probes.

A reply cut at the output limit does not start a compaction below the trigger.
All rows use the limits 32,768 and 4,096, with a trigger of 16,747.

| Reply | Prompt | Completion | Sum | Summary request |
|---|---:|---:|---:|---|
| Cut | 90 | 4,096 | 4,186 | no |
| Cut | 4,277 | 4,096 | 8,373 | no |
| Cut | 8,464 | 4,096 | 12,560 | no |
| Cut | 12,587 | 4,096 | 16,683 | no |
| Tool call, same numbers | 12,587 | 4,096 | 16,683 | no |

After a cut reply below the trigger, the client adds a user row that starts with
"Your last response hit the output token limit" and continues.

### Comparison with the calibration runs

This part is an observation. The calibration runs used a real model with the limits 32,768 and 4,096.
The earlier count found 20 summary requests in the 60 runs. All 20 use the first summary prompt.
Before 19 of them, the reply reported a total from 15,867 to 20,517. Before one, it reported 11,333.
For 16 of the 20, the sum of the prompt count and the completion count is 16,747 or more.
The recognizer finds 2 more summary requests, with the second summary prompt. Their totals are 17,118 and 19,789.
The two sums are 16,747 or more. Thus the rule explains 18 of the 22 summary requests.
For 4 of the 22, the sum is below 16,747. Three of these replies end with a tool call, and one is cut.
The rule of the first measurement does not explain these 4.

The corrected rule of the controlled check adds the estimate of the tool rows after the reply.
The estimate that this count uses is a quarter of the character count of those tool rows.
The client's own estimate was not measured. The trigger of the corrected rule is 16,768 for these runs.

| Work replies | Count | Sum with the estimate is 16,768 or more |
|---|---:|---:|
| Before a summary request | 22 | 22 |
| Other, with a next request | 814 | 0 |

A reply to a summary request is not in this count.
30 more work replies with usage numbers are the last record of their run. They have no next request, so they are not in this count.
For 2 of them, the sum without an estimate is 16,768 or more. The records do not show what the client did after them.
The option `--calibration` of the script prints the counts for each summary prompt and the counts of the table.
It does not print the two counts about the last replies.

## Result: the context limit to name

This advice uses the corrected rule of the controlled check.
It is correct only for a context limit from 32,000 to 106,673, where the reading of the client program gives the buffer 16,000.

Let W be the slot window of the engine and T the target size of ATLAS.
Let O be the output allowance: the output limit of the client config.
The client counts the rows after the last reply with its own estimate.
Let D be the largest number of tokens by which the engine's count of those rows is above the client's estimate.

- The client starts no compaction while the token count of the last reply plus the estimate is T or less, when:
  T + 16,001 <= context limit.
- A request below the trigger with a full output fits in W when: context limit <= W - O - D + 16,001.

Together: T + 16,001 <= context limit <= W - O - D + 16,001.
The context limit must also be in the range where the buffer is 16,000: from 32,000 to 106,673.
A setting exists only if the two ranges have a whole number in common.
Thus the context limit is from the larger of T + 16,001 and 32,000 to the smaller of W - O - D + 16,001 and 106,673.
Example: with the context limit 32,768 the trigger is 16,768, and a full output of 4,096 needs a window of 20,863 plus D or more.
The measured runs do not show an effect of the output limit on the trigger.
The estimate is not the engine's count, and D was not measured, so a request can still be longer than the slot window.
A request that is too long gets the engine's context error. The section about the error cases shows what the client does then.

**The value that ATLAS serves.** ATLAS serves W, the slot window that the engine reports, as `meta.n_ctx` in `GET /v1/models`.
The release configuration has W = 32,768, T = 16,384 and O = 4,096.
The range is then from 32,385 to 44,673 - D, and the client starts its compaction at about 16,768 tokens.
The value 32,768 is in the range while D is 11,905 tokens or less.
No measurement of D can change this choice. W is the engine's own window, the value that a user of the bare engine sets.
A larger value delays the compaction of the client, so it is a mechanism that needs its own switch and a measured gain.
A smaller value in the range is at most 383 tokens lower, so it cannot make room for a larger D.

## Result: the 20 forced cases

The client's record shows a compaction in each of the 20 cases. No case was replaced.

| Shape | Cases | Summary request marked | Request after a summary marked |
|---|---:|---:|---:|
| Tool call | 6 | 6 | 6 |
| Tool call, two compactions | 2 | 2 | 2 |
| Cut reply | 6 | 6 | 6 |
| New user message | 6 | 6 | 6 |
| **All** | **20** | **20 of 20: holds** | **20 of 20: holds** |

The 20 cases have 22 compactions. The recognizer marked each of the 22 summary requests and each of the 22 requests after.
In the two cases with two compactions, the second summary request uses the second summary prompt.

| Sessions | Requests | False marks |
|---|---:|---:|
| The 20 forced cases | 156 | 0 |
| The 6 controls without a compaction | 36 | 0 |

The rule holds, so decision rule 3 does not apply.

### The request after a summary

These facts are the same for all 22 requests after a summary.

- The request has two rows: the system row and one user row.
- The user row starts with `<conversation-checkpoint>` and holds the summary text in a `<summary>` part.
- In the 6 cases with a new user message, the user row also holds a `<recent-context>` part with the new message.
  The new message is not a row of its own.
- The system row is the same as before the compaction.
- The tool definitions are the same as before the compaction.
- The session header `x-opencode-session-id` keeps its value.

The summary request itself has the old rows, then one user row with the summary prompt. It has the tool definitions.
Its output limit was 1,024 in 16 summary requests. They are in the 14 sessions with a tool call or a cut reply.
It was 4,096 in the 6 summary requests of the 6 sessions with a new user message.
The experiment did not look for the cause of this difference.

## Result: the 5 error cases

### The error of the engine

The pinned engine image `ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`
ran on the CPU. It logged the build `b1-2e97c5f`.
The model file was `Qwen3.5-0.8B-Q4_K_M.gguf`, SHA-256 `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517`.
The context was 1,024 tokens in one slot. The model file only made the engine start. It wrote no text of this report.
The image needs a CUDA library to start. The run used the compatibility library that the image holds
(`LD_LIBRARY_PATH=/usr/local/cuda-12.9/compat`), with `--device none -ngl 0`.

A stream request with 3,020 prompt tokens got this reply before the stream started:

- HTTP status: 400
- Content type: `application/json; charset=utf-8`
- Body:

```json
{"error":{"code":400,"message":"request (3020 tokens) exceeds the available context size (1024 tokens), try increasing it","type":"exceed_context_size_error","n_prompt_tokens":3020,"n_ctx":1024}}
```

A second stream request had 986 prompt tokens, so the context became full inside the stream.
The engine sent no error. The stream ended with `finish_reason` "length" and a total of 1,024. That is a cut reply.

### What the client does

The scripted endpoint returned the status, the content type and the body above.

| Point of the error | Summary request sent | Work request sent after it | Exit codes | The user sees |
|---|---|---|---|---|
| First work request | yes | yes | 0 | no error |
| Third work request, in a tool loop | yes | yes | 0 | no error |
| Sixth work request, in a tool loop | yes | yes | 0 | "ripgrep execution failed" from a tool, before the context error |
| First work request after a new user message | yes | yes | 0, 0 | no error |
| In the tool loop after a new user message | yes | yes | 0, 0 | no error |

**The client recovers in 5 of 5.**

The client does not send the failed request again. It sends a summary request, then a request after a summary.
This summary request is different from the one at the trigger. It has no tool definitions.
It has three rows: the system row, one user row with the conversation as text, and the summary prompt.
The recognizer marked all 5 summary requests and all 5 requests after.

### The first run of the error cases was not valid

The 5 error cases ran two times. The first run gave 0 of 5, and the cause was a defect of the scripted endpoint.
The endpoint answered each request without tool definitions as a title request.
Thus the client got the text "Scripted title" as the reply to its summary request.
The repair changed the endpoint, and it changed the error table of the script, which also looked only at requests with tools.
The recognizer and the decision rules did not change. The appendix gives the SHA-256 of the two endpoint files and of the two record files.

The first run shows what the client does when the summary is not valid. This is an observation from 5 sessions.
The client sends one more request, whose last row starts with "The previous response did not fill in the required summary template".
After a second reply that is not valid, the session ends with exit code 1.
The user sees "Error: request (3020 tokens) exceeds the available context size (1024 tokens), try increasing it".
The recognizer marks this second request as "other".

Limit of Level 0 for a user guide: the client recovers from a context error only when the model writes a summary
in the form that the client requires; if not, the message ends with the engine's error.

## Result: the recognizer on the 60 calibration runs

These are counts only. The records are private.

| Label | Requests |
|---|---:|
| Summary request | 22 |
| Request after a summary | 22 |
| Other | 934 |

The earlier count was 20 summary requests. The 2 more requests use the second summary prompt.
No request of these runs has the row "The previous response did not fill in the required summary template".

## The controlled check of the tool result

This section is from a later commit than the first measurement. Its method and its decision rule are from the commit
before its 4 sessions ran.

### The cause to test

The rule of the first measurement does not explain 4 of the 22 summary requests of the calibration runs.
The cause to test is: the client adds its estimate of the rows after the last reply to the token count of that reply.
A tool result is such a row. The client compares the sum with the context limit minus a buffer.

A reading of the client program in the image gives the buffer. This is not a measurement.
For the context limit 32,768, the buffer is 16,000. Thus the client compares the sum with 16,768.
The section "The corrected rule" gives the rule of the buffer for the other context limits.
The review of the results corrected this paragraph: its first text gave a wrong end of the range of the buffer.
The 4 sessions, their expected results and the decision rule did not change.
The reading does not give the size of the estimate. The check uses a quarter of the character count as a guide only.

### Method of the check

The check has 4 scripted sessions with the limits 32,768 (context) and 4,096 (output).
The first work reply of each session is a tool call that reads one file of a chosen size in the made-up work folder.
The reply reports a prompt count and a completion count of 50. The table gives their sum.
The request after this reply holds the tool row with the content of the file.
The record of the session gives the character count of this tool row and tells if the request is a summary request.

| Session | Prompt | Completion | Sum | Tool row, about | Sum with a quarter of the characters | Expected |
|---|---:|---:|---:|---:|---:|---|
| 1 | 15,718 | 50 | 15,768 | 2,000 characters | 16,268 | no summary request |
| 2 | 15,718 | 50 | 15,768 | 8,000 characters | 17,768 | summary request |
| 3 | 12,718 | 50 | 12,768 | 8,000 characters | 14,768 | no summary request |
| 4 | 12,718 | 50 | 12,768 | 24,000 characters | 18,768 | summary request |

Each sum is below 16,747, the trigger of the first measurement. Thus the rule of the first measurement expects
no summary request in each of the 4 sessions.
Sessions 2 and 3 have the same tool row, and sessions 1 and 2 have the same counts.
Each expected sum is 500 or more away from 16,768, because the size of the estimate is not known.

The private folder of this check is a copy of the driver, the second endpoint file and the case builder.
The driver has two new lines, which write the file of the case into the work folder.
The case builder has one new case list. The endpoint file did not change.

| Private file | SHA-256 |
|---|---|
| Driver, with the two new lines | `ab6e3c92c1c9a98d556a04cf74731e3956b8e9dc5cd18e92d3026fc99410482a` |
| Case builder, with the new case list | `795ba868393184d555bbaa62ddc0ec6684c1cd3ac63febc8695dcc9752de4fd9` |
| The 4 cases (`estimate.json`) | `323ec8e1541c8ec0cfe6ad5e794bca703822d8d1490b6b79bdb930cbc27df365` |
| Scripted endpoint, the second file of the first measurement | `31f1d8ba677d032c908d5dc9e4f7373a92f51a9419878e4bb979592585521b94` |

### Decision rule of the check

1. **The cause holds only with 4 of 4.** A session matches when its record agrees with the column "Expected".
2. **With fewer than 4,** the cause is not confirmed. The report then says so in plain words.
   It keeps the sentence that the rule does not explain the 4 summary requests, and it gives no other cause.
3. **One round.** No more sessions run after the result, and this rule does not change.

### What ran before the check

No scripted session ran for this check before this commit.
Before this commit, the corrected rule was counted on the 60 calibration runs.
The estimate of that count was a quarter of the character count of the tool rows.
That count is an observation. It is the source of the cause to test.

### Result of the check

The 4 sessions ran one time, after the commit with the method. Each session ended with exit code 0.

| Session | Prompt plus completion of the reply | Characters of the tool row in the next request | Next request is a summary request | Expected | Match |
|---|---:|---:|---|---|---|
| 1 | 15,768 | 2,020 | no | no | yes |
| 2 | 15,768 | 8,022 | yes | yes | yes |
| 3 | 12,768 | 8,022 | no | no | yes |
| 4 | 12,768 | 24,222 | yes | yes | yes |

**4 of 4 sessions match. The cause holds.**

The client's record of the session agrees with the recorded requests in each session: it shows a compaction in sessions 2 and 4 only.
The summary requests of sessions 2 and 4 hold the tool row.
The rule of the first measurement expects no summary request in sessions 2 and 4.

### The corrected rule

The client adds two numbers: the token count of the last reply, and its estimate of the rows after that reply.
The token count of the reply is its prompt count plus its completion count.
The client starts a compaction when this sum reaches the context limit minus a buffer.

This is the default rule of the buffer:

- The client program takes 15 percent of the context limit and rounds it down to a whole number.
- Below a context limit of 32,000, the buffer is this number.
- At a context limit of 32,000 or more, the buffer is the larger of this number and 16,000.

Thus the buffer is 16,000 for a context limit from 32,000 to 106,673. From 106,674, the buffer is above 16,000.
The source of the numbers 16,000 and 15 percent is a reading of the client program in the image, not a measurement.
The runs used the context limits 32,768 and 65,536 only, where the buffer is 16,000.
The client program has a setting that replaces the default buffer. No run used it.

The number 16,021 of the first measurement holds the estimate of the small tool result of those probes.
In each of the 65 sessions of the trigger search, an 82-character tool row follows the probe reply.
The difference between 16,768 and the measured 16,747 is 21. Thus the client's estimate of that row is 21.
The same difference fits the context limit 65,536: 49,536 minus the measured 49,515 is 21.
The table of the first measurement stays as it is.

The 4 sessions give only a range for the estimate. For the tool row with 8,022 characters, it is from 1,000 to 3,999.
For 2,020 characters it is below 1,000, and for 24,222 characters it is 4,000 or more.
A quarter of the character count is in this range. It also fits the 82-character row, when the client rounds up.

## The recent-context part of the checkpoint

Date 2026-12-11. Issue [#1138](https://github.com/inferstep/ATLAS/issues/1138).
This section is from a later commit. It counts the `<recent-context>` part of the checkpoint row on the saved records.
The script printed counts only. It printed no text of a record.

| Group | Sessions with the part | Requests with the part | Part with exactly one `[User]: ` entry equal to a typed message | Part with other entry lines | Requests with the typed message also as a row of its own |
|---|---:|---:|---:|---:|---:|
| Forced cases | 6 | 18 | 18 | 0 | 0 |
| Error cases | 2 | 4 | 4 | 2 | 3 |

A typed message is one of the messages that the driver sent for the session.
In each request with the part, the part holds exactly one `[User]: ` entry, and its text equals a typed message.
In the forced cases, the typed message is never a row of its own. Only the part holds it.
In the error cases, the typed message is a row of its own in the requests before the context error.
The 2 requests with other entry lines are in the error session "tool loop after a new user message".

The form of the part comes from a reading of the client program in the image. It is a reading, not a measurement:

- The part holds one entry for each message after a point that the client keeps.
- A blank line separates two entries.
- An entry line starts with a marker: `[User]: `, `[Assistant]: `, `[Assistant tool call]: `, `[Tool result]: `, `[Tool error]: `,
  `[Synthetic context]: `, `[Shell]: `, `[Skill activated: ` or `[Attached `.
- The client cuts a tool result after 1,250 characters. It does not cut the user text.

The records show only the markers `[User]: `, `[Assistant]: `, `[Assistant tool call]: ` and `[Tool result]: `.
The endpoint records the text of each `[User]: ` entry as a correction of the new path.
A user entry ends before the next line that starts with a marker. The client writes no escape.
Thus a typed line that starts with a marker ends the recorded text early.

Correction of 2026-12-22: the client also writes `[User]: The working directory has been changed to <folder>.` in this part when a session moves.
This comes from a reading of the client program. No record shows it.
The endpoint thus records no entry that starts with a text of `client_rows` in the client profile.

## The conversation as one row

Date 2026-12-22. This section is from a later commit. It counts the summary requests in the 216 stored runs of the output-limit test.
The script printed counts only. It printed no text of a record.

| Count | Result |
|---|---:|
| Summary requests | 113 |
| With tool definitions | 107 |
| Without tool definitions, with the conversation as one user row | 6 |
| Of the 6, the first compaction of the session | 4 |
| Of these 4, the row holds the typed message word for word as a `[User]: ` entry | 4 |
| Of these 4, the row also holds a notice of the client as a `[User]: ` entry | 1 |
| Of the 6, a later compaction, with the earlier checkpoint as a row of its own | 2 |

The client thus writes its own notices with the same marker as a typed message.
For this reason, the session store does not trust the marker alone.
It carries a user message over such a compaction only when the text of an entry is equal to a user message that it saved in the same session.
An entry with no equal saved message carries nothing.

## Limits

- The controlled check has 4 sessions only.
- The controlled check used one tool: the file read.
- The ratio of the client's estimate to the character count is not measured. The 4 sessions give a range only.
- The client program also has a background compaction path. This experiment did not examine it.
- The buffer of 16,000 and the 15 percent are a reading of the client program. No run used a context limit below 32,000 or above 65,536.
- The scripted endpoint is not a model. Its summaries are always valid.
  Its tool results are small in the first measurement. The controlled check has tool results of up to 24,222 characters.
- One client version ran: OpenCode 2.2.7. A different version can have a different trigger and different prompts.
- The recognizer reads the start of fixed texts of the client. A client that changes these texts is not recognized.
- The recognizer reads only the start of the text of a user row. The client sends the user's text as the user wrote it. One exception exists. For a first user row that starts with `<conversation-checkpoint>`, the recognizer also compares the whole text with the last checkpoint stored for the session. In a new session with one user row, a row that starts with "You MUST summarize the conversation" gets "summary request". The same label applies to a row that starts with "Update the existing checkpoint in the conversation above". In that session, a first user row that starts with `<conversation-checkpoint>` gets "request after a summary". Only the last row can get the summary label. The 20 forced cases have 156 requests, including 22 summary requests and 22 requests after a summary. The 6 controls without a compaction have 36 requests, and none ends with a summary prompt. The control that quotes the summary prompt has the text inside a sentence. So the controls did not test an ordinary user row that starts with a summary prompt or with `<conversation-checkpoint>`. Such a row can get a compaction label. The 0 false marks on 192 requests still hold, but they do not cover such a row. The 4.0 endpoint must not use the start of the text as its only sign of a compaction (plan, Part 3, section 3.4). Product handling belongs to the phase that builds the 4.0 endpoint.
- The number 16,021 comes from two context limits. The trigger for the output limit 8,192 is known to 64 tokens.
- The count on the calibration runs is an observation.
  Its estimate is a quarter of the character count of the tool rows.
  It does not include a reply that has no next request.
- The three probes with equal counts ran after the review, with the second endpoint file. The method commit does not name them.
- After the review, the script scores the two labels apart, and it counts only a work request after the summary request.
  The saved records give the same results: 20 of 20 for each label, and 5 of 5.
- The forced cases have no summary that is not valid. The recognizer marks the client's second try as "other".
- The engine ran with a 0.8B model file and a context of 1,024. The error body of a larger context has other numbers.
- The 5 error sessions used the body with the numbers 3,020 and 1,024, also for the larger context limits of the client.
- In one error session a tool of the client failed with "ripgrep execution failed" before the context error.
  The user saw this text. The client then recovered and ended with exit code 0.
- The error table of the script changed after the first run of the error cases, as the section above tells.

## How to run it again

The private folder is `phase0-gf554` in the experiment account on the development server.
It holds the driver (`driver.py`), the two endpoint files, the case lists, a copy of the analysis script and the folder `records`.
The analysis script is `scripts/research/client_compaction.py` of this repository.

To build the tables from the saved records, run these commands from the repository on the development server:

```bash
python3 scripts/research/client_compaction.py --self-check
python3 scripts/research/client_compaction.py ~/phase0-gf554/records
python3 scripts/research/client_compaction.py --calibration ~/phase0-gf258/calibration --trigger 16747
sha256sum ~/phase0-gf554/records/*.jsonl
```

To count the recent-context part of the checkpoint on the saved records:

```bash
python3 scripts/research/client_compaction.py --recent-context ~/phase0-gf554/records
```

To run the sessions again, use a new temporary folder. Do not run the driver in the private folder.
There, the search adds lines to the saved record file, and the case runner does not run a case that the file already holds.
The commands below copy the driver and its inputs into the new folder. They do not write to the private folder.
The driver loads the file with the name `endpoint.py` from its own folder, so the commands change this file only in the copy.
`endpoint-first.py` is the first endpoint file and `endpoint-second.py` is the second endpoint file.
The only difference is the order of two tests:
the second file tests for a summary prompt before it tests for a request without tool definitions.

The five searches are in the recorded order and give the 65 sessions of `trigger.jsonl`.
If a command fails, stop. Then start again from the first line, which makes a new folder.

```bash
set -e
private=~/phase0-gf554
work=$(mktemp -d)
cp -r "$private"/driver.py "$private"/harness "$private"/toy "$private"/*.json "$work"
cd "$work"
mkdir records

cp "$private"/endpoint-first.py endpoint.py
python3 driver.py search 32768 4096 1 records/trigger.jsonl
python3 driver.py search 65536 4096 64 records/trigger.jsonl
python3 driver.py search 32768 8192 64 records/trigger.jsonl
python3 driver.py search 65536 8192 64 records/trigger.jsonl
for group in reads cut forced control; do python3 driver.py cases $group.json records/$group.jsonl; done
python3 driver.py cases error.json records/error-first-run.jsonl
python3 driver.py search 65536 4096 1 records/trigger.jsonl

cp "$private"/endpoint-second.py endpoint.py
python3 driver.py cases error.json records/error.jsonl
python3 driver.py cases sum.json records/sum.jsonl
python3 "$private"/client_compaction.py records
```

The private folder of the controlled check is `phase0-gf567` in the same account. To build its table from the saved record:

```bash
python3 scripts/research/client_compaction.py --tool-result ~/phase0-gf567/records
sha256sum ~/phase0-gf567/records/estimate.jsonl
```

To run the 4 sessions again, use a new temporary folder:

```bash
set -e
private=~/phase0-gf567
work=$(mktemp -d)
cp -r "$private"/driver.py "$private"/endpoint.py "$private"/harness "$private"/toy "$private"/estimate.json "$work"
cd "$work"
mkdir records
python3 driver.py cases estimate.json records/estimate.jsonl
python3 "$private"/client_compaction.py --tool-result records
```

## Appendix: SHA-256

| File | Sessions | SHA-256 |
|---|---:|---|
| `trigger.jsonl` | 65 | `a8c13590c451166d8637f1762c8a0a4eac3af2183f0ae6e14cd99f821826c67c` |
| `reads.jsonl` | 3 | `0a4270d17efdad0d8046ad3790ef3c7d0b9174331ae72f576695ec76ee56e71d` |
| `cut.jsonl` | 5 | `01eeba009b667ecabbafa335eedcaaa6fb34d59e9682d8b3ce32b5fe291065d2` |
| `forced.jsonl` | 20 | `c0cf232c9606858e0cbecb4e68913ff295333d427f772a78fb371becbfb0284a` |
| `sum.jsonl` (after the review) | 3 | `dcf4c4b3d230361d7307dd332c8cf86037971b909689287d1b62b40df751b8fd` |
| `control.jsonl` | 6 | `611b1b9c1c55616bc892fa23a4c7dc874a42ce378616a502d6483e599f21236d` |
| `error.jsonl` (second run) | 5 | `09c1957e7b7fe39b6dae25d9738ca1d1f632323bc4789b2f7669cbb919b60832` |
| `error-first-run.jsonl` (not valid) | 5 | `cb15711e6267d01492e671b35fdce4c2b66ded63974a3abdea75a6418615adac` |
| `estimate.jsonl` (the controlled check) | 4 | `e9d5d455c8c1e3c3592977c103f5ffa8a58a2087e6fa3a8ca3335faa5d81f698` |

| Private file | SHA-256 |
|---|---|
| First scripted endpoint: all runs of the first measurement but the second error run and the three probes with equal counts | `f41438d4c2e05d8699988b573407d80147f22933346c9bcb31f3f85c11a2d559` |
| Second scripted endpoint: the second error run, the three probes with equal counts and the 4 sessions of the controlled check | `31f1d8ba677d032c908d5dc9e4f7373a92f51a9419878e4bb979592585521b94` |
| Driver | `7f513d945e7fa312e8398e2491490af8abaa2a0c6b4c5171da5cce006bd6326c` |
| The cut probes (`cut.json`) | `22f5a441da137bfcbaee1d47fb06d7a3bc849bc5a4fc2af8f9b2cbe51a397c29` |
| The three probes with equal counts (`sum.json`) | `162e87fcc9d5c77e3ea1ec3cafbce6869df89ca0adbf498626745e7ad2b229b8` |
| The error cases (`error.json`) | `2b3d85655cf9dcd99063cc499a2b3e5a715b2876f14e368933ad091bd649dd67` |
| The engine's error reply (`engine-error.json`) | `bbdb965ced828fe97bf621225c44655e68cc1ca07601aec026fd0820d1d842b2` |
| The capture of the request that was too long | `d45acfb658f0fb89b60d9456ec23ed38075becddd57dd12082330c798ca46c91` |
| The capture of the stream that became full | `b2323af399732c8fe73738a2eed71829f4df749a547739cd10f8fe939e7a12ba` |
| Driver of the controlled check: two new lines | `ab6e3c92c1c9a98d556a04cf74731e3956b8e9dc5cd18e92d3026fc99410482a` |
| Case builder of the controlled check: one new case list | `795ba868393184d555bbaa62ddc0ec6684c1cd3ac63febc8695dcc9752de4fd9` |
| The 4 cases of the controlled check (`estimate.json`) | `323ec8e1541c8ec0cfe6ad5e794bca703822d8d1490b6b79bdb930cbc27df365` |
