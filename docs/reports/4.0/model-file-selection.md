# The model file for the next registered tests: the newest file against the replacement file

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-13, before any scored call of this comparison. The results come after the last booking.

The [repeat of the Python write replay](python-write-replay-repeat.md) established that the model file of the development server is a cause of the Python writes that do not parse.
That file is a superseded upload. Four registered tests wait for a correct file.
The publisher has later uploads of the file. This comparison selects one of them.
The terms **arm**, **Python write**, **fails** and **unmatched closing bracket** have the meaning that the [first replay](python-write-replay.md) gives.

## Question

Which model file do the next registered tests use: the newest file of the publisher, or the replacement file of the repeat?

## The versions of the model file

The file is `gemma-4-12b-it-Q4_K_M.gguf` on the branch `main` of the Hugging Face repository `unsloth/gemma-4-12b-it-GGUF`.
The branch had five versions of the file. The reading is of 2026-12-13.

| Version | First revision with the file | Upload time (UTC) | Bytes | SHA-256 |
| --- | --- | --- | ---: | --- |
| First upload | `b438359fbbc7918be647dc7956a33415c649cf66` | 2026-06-03 13:21:54 | 7,121,859,904 | `dce682a0a125a4080217b0305a4b0af13229458b8f98c9fc3a02360b158c52da` |
| Superseded file | `9330eeb1288166a2113c65d3890de58804ec6c89` | 2026-06-03 18:30:21 | 7,121,860,000 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Replacement file | `df47e33492b5a7385349287c7b54341faaab8e0c` | 2026-06-04 02:13:51 | 7,121,860,000 | `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` |
| Fourth upload | `aa3ee13fddd43864c3656fc17220c34c395e36cc` | 2026-06-04 21:22:30 | 7,121,860,000 | `43fec98c5102b1c446b4ddd0a9439f1db3a2e1f2e0b8cd143ce1ea619a9403d6` |
| Newest file | `fc034cfff751157913579611efad8462ac1be606` | 2026-07-17 12:52:56 | 7,121,861,440 | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |

- The superseded file is the file of the development server. All earlier 4.0 reports used it.
- The fourth upload is one commit of a series of uploads. The last commit of that series is `b5f80f1dd8eddc9c2593e7e54e6af2deb93e2510`, of 2026-06-04 21:36:06.
  The plan of this work names the fourth upload by that time.
- The commit of the newest file has the title "Added Gemma official chat template update". It is the head of `main` on the day of the reading.

These public commands print the values. The first gives each revision of `main` with its time.
The second gives the bytes (`size`) and the SHA-256 (`lfs.oid`) of the file at one revision. `REVISION` is a revision of the first command.

```sh
curl -s "https://huggingface.co/api/models/unsloth/gemma-4-12b-it-GGUF/commits/main?limit=100"
curl -s "https://huggingface.co/api/models/unsloth/gemma-4-12b-it-GGUF/tree/$REVISION"
```

The first command gave 96 revisions. The table has each revision at which the SHA-256 of the file is not that of the revision before.

## Comparison of the two candidates without the graphics card

The newest file was downloaded from the revision `fc034cfff751157913579611efad8462ac1be606`. Its bytes and its SHA-256 agree with the table.
A model file of this format has a metadata part and then the tensor data. The tensor data holds the weight values.

| | Replacement file | Newest file |
| --- | --- | --- |
| Start of the tensor data (bytes) | 15,822,752 | 15,824,192 |
| Bytes of the tensor data | 7,106,037,248 | 7,106,037,248 |
| SHA-256 of the whole tensor data | `4eea3e344cfcd9bfe63774dd8fa0db55d87f4cc63d618550cb2ed60243af2e66` | `4eea3e344cfcd9bfe63774dd8fa0db55d87f4cc63d618550cb2ed60243af2e66` |
| Tensors | 667 | 667 |
| Value of `gemma4.context_length` | 131,072 | 262,144 |
| Bytes of the chat template | 17,466 | 18,924 |
| SHA-256 of the chat template | `36e3a42e5cf14cd0020e72d92e1fdd9970f59b82170e421f0cbe1bb42bead3f0` | `845f1ee48e39fc942fe190da9df6a1c5db229e17a96ea08966ad1c9274e73d1b` |

- The tensor data of the two files is equal: the two SHA-256 values are the same. Thus the two files have the same weight values.
- The tensor table is equal: the name, the shape, the type, the bytes and the place in the tensor data of each of the 667 tensors.
- The two files have the same metadata keys. The values of two keys differ: `tokenizer.chat_template` and `gemma4.context_length`.
  Each other value is equal, the tokenizer and the sampling defaults included.
- Thus the newest file is the replacement file with a new chat template and a new value of the context length.
- The start command gives the engine a context of 65,536 tokens. Each of the two values of `gemma4.context_length` is larger.

- The tool for the metadata and for the tensor table is the Python package `gguf` 0.18.0 (`gguf-dump --json --json-array`, and its class `GGUFReader`).
  The tool for the tensor data is `sha256sum` on the bytes from the start of the tensor data to the end of the file.
- The limit of these tools: they compare bytes and decoded values. They do not run the chat template.
  They do not show which text the pinned engine makes from the new template. Only the runs with the graphics card show that.

## The two candidates

| Candidate | Why it is a candidate |
| --- | --- |
| The replacement file | The repeat measured it: 0 of 120 replies with a Python write failed. |
| The newest file | It is the file that a user downloads today. |

The fourth upload gets no run. It is not the file that the repeat measured, and it is not the file that a user downloads today.
The branch `main` gives only the newest file. A run of the fourth upload costs about 2.6 GPU hours and cannot change the selection.
This comparison did not read the fourth upload. How it differs from the two candidates is not known.

## The default choice

The newest file is the default choice. It is selected unless the rule below finds a fault. There are two reasons:

1. The newest file is the file that a user downloads today. The model registry of ATLAS pins no revision and no SHA-256 for this model.
   A test with the replacement file measures a file that a new user does not get.
2. The product does not replace the chat template of the file. The engine starts with `--jinja` and with no template option.
   Thus the template of the file that the user downloads is the template that the product uses.

That the pinned engine works with the new template is a hypothesis. This comparison tests it.

## Arms

| Arm | Name in the script | Model file | SHA-256 of the model file | Calls |
| --- | --- | --- | --- | --- |
| Replacement file | `replacement-file` | The replacement file | `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` | None. The rows of the repeat are used. |
| Newest file | `newest-file` | The newest file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` | 202 new calls |

### Fixed inputs

- The requests are the 101 requests of the repeat.
  The SHA-256 of the private request list is `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044`.
- The call seeds are 1040 and 1041. The arm gets each request one time with each seed. One reply is one request with one seed.
- The engine image is `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.
- The start command is the start command of the repeat: the same settings, the same container limits, the same port and no engine key.
  The host prompt cache is off. The script erases the slots of the engine before each call.
- The request body is the recorded body. The script adds only the seed.
- The parser is that of Python 3.9 on the development server.
- Only the model file differs. The booking script is a copy of the booking script of the repeat.
  Its changes are: the model file and its SHA-256, the folder, the name of the container and the two numbers of the cap.

### The comparison rows

- The rows of the replacement file are the 202 replacement-file rows of the repeat.
  They are in the private rows file of the repeat, with the SHA-256 `4f769cdf22c5697be064ec0c309c60f09c486e5b4d14c85283ab6f9fb25f2685`.
- Their counts were known before this registration: 120 replies with a Python write, 0 failed and 0 engine errors.
  Thus the rule below has fixed limits for the newest file. It does not compare two unknown counts.
- No call with the replacement file runs again. No call with the superseded file runs again.
- The limit of this design: the rows of the replacement file are of 2026-12-13, and the new rows are of a later booking.
  A drift of the development server between the two times is not controlled.

## Selection rule

The **share failed** of the arm is the number of failed replies divided by the number of replies with a Python write, for both seeds together.
Use the first row that applies:

| Outcome | Condition |
| --- | --- |
| REPLACEMENT FILE | The engine does not start with the newest file, or a proof request gets a status other than 200. |
| NOT DECIDED | The arm `newest-file` has fewer than 202 rows when the cap is reached. |
| REPLACEMENT FILE | The arm has more than 2 replies with an engine error, or fewer than 96 replies with a Python write, or more than 5 % of its replies with a Python write failed. |
| NEWEST FILE | Each other case. |

- "The engine does not start" means: the checks of the booking script on the started engine do not pass with the newest file, and the cause is the file.
  A booking that the server refuses or stops for another cause is not such a case. It runs again inside the cap.
- 96 is 80 % of the 120 replies with a Python write of the replacement file.
- 5 % is the harm margin of the [masking replay](product-masking-replay.md).
  That replay gives NO HARM only when the upper bound of the added share of invalid replies is less than 0.05.
  This rule applies the same size to a change of the model file.
- The limit of 2 replies with an engine error is about 1 % of the 202 replies. The replacement file had none.
- The script also prints a comparison of the newest file with the control of the repeat. That line is description only. It enters no outcome.

## GPU cap and stopping rule

- The cap is 3.5 GPU hours in at most 4 bookings, with the proof included. A booking counts from the start of its booking script.
- The order of the bookings is: the proof, the newest file with seed 1040, the newest file with seed 1041.
- The proof is two requests with seed 1 and the newest file. It has no score.
- One booking has at most 120 minutes. A run that does not finish continues in a later booking inside the cap.
- `score` runs one time, after the last booking.
- No later commit changes a rule of this registration.
  If a fault of the script makes a change necessary, the report names the change and its reason.
  All runs of the arm then run again inside the cap.

## What follows from each outcome

| Outcome | Result |
| --- | --- |
| NEWEST FILE | The goal is reached. The newest file is the model file of the next registered tests. The replacement file stays on the development server until a later decision. A new work item gives the model registry the download address at the revision of the newest file and its SHA-256. |
| REPLACEMENT FILE | The goal is reached. The replacement file is the model file of the next registered tests. The newest file is deleted from the development server. A new work item gives the model registry the download address at a revision of the replacement file and its SHA-256. That item also says, with the counts, that a user who downloads the newest file gets a template that failed this rule. |
| NOT DECIDED | The goal is not reached. The report gives the number of rows and the reason why the cap was reached. No file is selected. |

With each outcome, no registered test starts a scored run with the superseded file.

## Script

The script is `scripts/research/python_write_replay.py`. The commit of this registration adds one arm name to it: `newest-file`.
The arm adds no field to the request. The script has no other change.

## Private records

The request list, the replies and the booking script stay on the development server in a folder with mode 0700.
This report gives counts, hashes and settings only.

## How to run it again

`ENGINE` is the address of an engine that started with the newest file. `MINUTES` is the time left in the booking or in the GPU cap, if less.
`rows.jsonl` holds the rows of the repeat and then the new rows.

```sh
python3 scripts/research/python_write_replay.py --self-check
python3 scripts/research/python_write_replay.py run --arm newest-file --seed 1040 --manifest manifest.jsonl \
  --engine "$ENGINE" --rows new-rows.jsonl --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py run --arm newest-file --seed 1041 --manifest manifest.jsonl \
  --engine "$ENGINE" --rows new-rows.jsonl --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py score --seeds 1040 1041 --manifest manifest.jsonl --rows rows.jsonl
```

## Results

Added on 2026-12-13, after the last booking. No registered rule changed, and the script has no change after the registration.

| Event | Time (UTC) |
| --- | --- |
| Registration commit `3193d2b4` | 2026-12-13 18:59:58 |
| First scored call | 2026-12-13 19:22:38 |
| Last scored call | 2026-12-13 22:42:27 |

- The comparison used 3 bookings and 2.59 GPU hours: the proof, then the newest file with seed 1040, then the newest file with seed 1041.
  This is inside the cap of 3.5 GPU hours in at most 4 bookings.
- The bookings ran the script of the registration commit before its rebase on the work branch, `732ec358`. The two commits have the same changes and the same commit time.
- The engine started with the newest file in each booking. The booking script checked the SHA-256 of the file before each start.
- The two proof requests got the status 200. The proof rows have no score.
- Each of the two runs finished all 101 requests. Each new call got the status 200. `score` ran one time, after the last booking.
- The SHA-256 of the new private rows is `bd6cc71f640ca59f4fd65e7f0b5e424ee756231fb30a9f4a061a41cb761d9cf7`.
  The joined rows file holds the rows of the repeat and then the new rows. Its SHA-256 is `4f14bb55645ebadf7abf8d3cbf06d484faf1398efc4db0abf1158302bc421465`.
  The SHA-256 of the proof rows is `f4a1084f0a60c0ab90b86e0e92e97ddce59c1aff2cf9937bfb35eddf66766c0a`.

| Arm | Replies | Engine error | Output limit | No Python write | Python write | Failed | Share failed | Unmatched closing bracket |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Replacement file (rows of the repeat) | 202 | 0 | 20 | 82 | 120 | 0 | 0.0 % | 0 |
| Newest file | 202 | 0 | 24 | 73 | 129 | 0 | 0.0 % | 0 |

The registered outcome is **NEWEST FILE**. The fourth row of the selection rule applied:

- The engine started with the newest file, and each proof request got the status 200. The first row does not apply.
- The arm `newest-file` has 202 rows. The second row does not apply.
- The arm has 0 replies with an engine error (the limit is 2), 129 replies with a Python write (the floor is 96) and 0 failed (the limit is 5 %). The third row does not apply.

As description only, `score` printed this line for the newest file against the control of the repeat:
difference +0.4186, lower bound +0.3246, upper bound +0.5211, outcome EXPLAINS MOST.

### Observations

- With the newest file, 0 of 129 replies with a Python write failed. No reply had an unmatched closing bracket.
- No reply of the newest file had an engine error.
- The newest file had 129 replies with a Python write and 73 with no Python write. The replacement file had 120 and 82.
- 24 replies of the newest file stopped at the output limit. 20 replies of the replacement file did.

### Established causes

- None new. The selection follows from the registered rule. It does not establish why the counts of the two files differ.

### Hypotheses

- The two files have the same weight values. Thus the new chat template is a candidate cause of the 9 more replies with a Python write and the 4 more replies at the output limit.
  This comparison registered no rule for these counts. A drift of the development server between the two runs is also not excluded.
- A share of 0 of 129 does not show that the newest file never gives a Python write that does not parse.
- This comparison did not test temperature 0, the quantization, the engine build, the tool-call format or the fourth upload.

## The model file of the next registered tests

| Field | Value |
| --- | --- |
| File | `gemma-4-12b-it-Q4_K_M.gguf` |
| Repository | `unsloth/gemma-4-12b-it-GGUF` |
| Revision | `fc034cfff751157913579611efad8462ac1be606` |
| Bytes | 7,121,861,440 |
| SHA-256 | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Path on the development server | `/var/tmp/gf1058/newest.gguf` |

- No registered test starts a scored run with the superseded file.
- Each registered test that waits for a model file corrects the Model row of its own registration to this file.
- The development server deletes a file in `/var/tmp` when it is not used for 30 days. Each booking script checks the SHA-256 of the file before it starts the engine.
  If the file is gone, download it again from the revision above.
- The replacement file stays on the development server until a later decision.
