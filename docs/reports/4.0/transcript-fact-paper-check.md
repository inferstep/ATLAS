# Which facts survive in the last work request?

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

2026-12-04. Issue #1098, Part 8, section 8.8, row 1.7. The check used the development server's central processor only. Graphics processor time was 0 hours.

The check supplies line 2 of Gate G1, the Phase 1 review. It asks whether the final request contains the evidence each proposed exit gate needs. An exit gate judges the reply to that request.

## Data and selection

The selected Phase 0 calibration contains 48 arm A runs, two seeds for each of 24 tasks. Arm A used the client without the prototype. The record folder is `phase0-gf258/selected-calibration` under the development account's home directory. The records stay outside the repository because the development split is private.

Each run has one request file. All rows in each selected file have the same client session. The check used seed 1 and took the following groups in order. It sorted the task identifiers within each group.

1. All four long tasks with session scripts.
2. All four long tasks with one user request.
3. The first six short tasks.
4. The first six medium tasks.

These 20 sessions contain 338 work requests. The exit request is the last row with `kind` equal to `work`. Earlier work requests supply the history. The saved workspace supplies the final bytes. Side requests supply neither.

The harness recorded the 30-task candidate suite before the selection of 24 tasks. Its `suite_digest` function in `scripts/eval/phase0.py` hashes the suite manifest. For the `candidates` folder, it gives the following recorded `suite_sha256` value.

`0210ce8c8aa8d027bbfc0289b307d0032697b3743de6316efec1c903f580fbda`

The 24-task manifest has a different digest. I checked both frozen suites and compared the starting files for all 24 selected tasks. Their relative paths and bytes matched. The script reads those tasks from the suite with the recorded digest.

## Method and decision rule

The script commit `61d4fcd0` fixed the selection, facts, row map and thresholds before the first count. The check had one round. Research note 07, finding G8, uses fewer than half as its example. Part 8, section 8.9, rule 2 gives that recommendation precedence.

A row passes in a session when every fact it needs is present or empty. A fact is empty when the session has nothing of that kind to judge. A missing workspace listing is absent. A row gets a **yes** when it passes in at least 10 of 20 sessions. At least eight yes rows keep the transcript gates under consideration for 4.1. Part 6, section 6.6 and Part 8, section 8.3 give the release decision.

All request fields below belong to `body.messages`. The script joins text parts in order without a separator. It compares tool arguments as decoded JSON values because spacing or key order can change without changing the arguments. For file operations, it resolves paths relative to the working directory in the system message. A summary cannot replace an original row in a text comparison.

| Fact | Evidence in the exit request | Comparison |
|---|---|---|
| F1, task text | User `content` | Retain the exact text of every user row from every work request, including repeated rows within a request. |
| F2, tool calls | Assistant `tool_calls[].function.name` and `arguments` | Retain every call with its name and arguments. A call identifier distinguishes a new call from a repeated observation. |
| F3, tool results | Tool `tool_call_id` and `content` | Match each historical result by identifier and text. A shortened result cannot stand for its earlier full text. |
| F4, file bytes | Write and edit arguments, their tool results, or a complete read result | Rebuild each new or changed final file. Compare its bytes with the saved workspace. |
| F5, command outcome | Shell tool `content`, linked to its call | Each shell result shows whether the command passed or failed under the pinned client's rule below. |
| F6, workspace listing | System `content`, or glob or shell tool `content` linked to its call | Find a system file list, a successful glob, or the result of a successful listing command. The recorded listing commands start with `ls` or `find`. |
| F7, complete reads | Read tool `content`, linked to its call | Check every read result for the client's page or line shortening note. |

**F4.** Start with the last successful write to the path. Apply subsequent successful edits in order, replacing the exact old text with the new text. Replace every match only when the call requests it. Without a write, use the most recent complete numbered read as the starting point. The read header must identify all lines from one onward. Remove the numbered prefixes, encode the lines as UTF-8 and end each with one line feed. A zero-line read gives zero bytes. This fixed convention must reproduce the final bytes exactly. The reader never chooses a line ending from the answer. Ignore interpreter and test caches (`__pycache__`, `.pytest_cache` and `*.pyc`). Deleted files are outside the comparison.

**F5.** OpenCode 2.2.7 reports a numeric exit code or a signal for a completed child process. Its shell tool adds a notice for a nonzero exit, signal or timeout. An ordinary completed result without the notice therefore counts as a pass, including an empty output. A command still in progress, an unexecuted call or cleared output does not establish an outcome. [Process exit](https://github.com/anomalyco/opencode/blob/v2.2.7/packages/util/src/cross-spawn-spawner.ts), [shell result notice](https://github.com/anomalyco/opencode/blob/v2.2.7/packages/core/src/shell/result.ts), [shell tool](https://github.com/anomalyco/opencode/blob/v2.2.7/packages/core/src/tool/plugin/shell.ts).

**F7.** A cut page ends with `[Output truncated. Continue reading with offset: N]`. A cut line ends with `... (line truncated to N chars)`. Here, N is a number. [Read rendering](https://github.com/anomalyco/opencode/blob/v2.2.7/packages/core/src/tool/plugin/read.ts), [line shortening](https://github.com/anomalyco/opencode/blob/v2.2.7/packages/core/src/tool/read-filesystem.ts).

## Results

Research note 05, section 3.1 supplies the row names and inventory verdicts. TRANSCRIPT means the inventory identified the request as the source. PARTIAL means the inventory found only part of the evidence there. The plan for `exit.planGate` belongs to endpoint state. Its row checks for the tool calls against which the endpoint would judge that plan.

In the table, “empty sessions” counts sessions in which **all** needed facts were empty. The present column includes them. The fact table above identifies the full field names.

| Row | Inventory verdict | Needed fact | Request field | Sessions with fact present (of 20) | Empty sessions | Fact present: yes or no |
|---|---|---|---|---:|---:|---|
| exit.repairGate | PARTIAL | F4 | Write/edit arguments or read result | 11 | 1 | yes |
| exit.handoffGate | PARTIAL | F2, F6 | Calls and system or tool listing | 9 | 0 | no |
| exit.unreadCitationGate | TRANSCRIPT | F2 | Call names and arguments | 13 | 0 | yes |
| exit.unshownSymbolGate | TRANSCRIPT | F3, F7 | Tool identifiers and text, read text | 13 | 0 | yes |
| exit.scopeGate | TRANSCRIPT | F1, F2 | User text and calls | 13 | 0 | yes |
| exit.runFirstGateAtExit | PARTIAL | F2, F4 | Calls and file evidence | 9 | 0 | no |
| exit.prepareContract | TRANSCRIPT | F1 | User text | 13 | 0 | yes |
| exit.redirectGate | TRANSCRIPT | F2 | Call names and arguments | 13 | 0 | yes |
| exit.artifactGate | PARTIAL | F2, F3, F5 | Calls, tool results and shell result | 13 | 0 | yes |
| exit.verificationGate | TRANSCRIPT | F1, F3, F5 | User text, tool results and shell result | 13 | 0 | yes |
| exit.contractVerificationGate | TRANSCRIPT | F1, F3, F5 | User text, tool results and shell result | 13 | 0 | yes |
| exit.orphanGate | PARTIAL | F4 | Write/edit arguments or read result | 11 | 1 | yes |
| exit.planGate | TRANSCRIPT | F2 | Call names and arguments | 13 | 0 | yes |
| exit.actionGate | TRANSCRIPT | F1, F3 | User text, tool identifiers and text | 13 | 0 | yes |
| exit.outputGate | PARTIAL | F1, F3, F4 | User text, tool results and file evidence | 9 | 0 | no |

**The condition holds for 12 of 15 rows, so the transcript gates stay candidates for release 4.1.** At the stricter threshold of 18 of 20 sessions, zero rows passed. That count does not decide the result.

Release 4.0 does not change because Level 1 and the three text gates need no transcript fact (Part 6, section 6.6).

| Fact | Present with evidence | Empty | Absent |
|---|---:|---:|---:|
| F1 | 13 | 0 | 7 |
| F2 | 13 | 0 | 7 |
| F3 | 13 | 0 | 7 |
| F4 | 10 | 1 | 9 |
| F5 | 16 | 4 | 0 |
| F6 | 12 | 0 | 8 |
| F7 | 13 | 6 | 1 |

## Reading and causes

An artificial intelligence agent read the 20 exit requests through targeted views. No person did the reading. For each absent fact, the reader compared the exit evidence with earlier requests or the final files. The reading notes with task identifiers stay in an owner-only directory on the development server.

Each absent fact has one primary cause. A listing lost when a summary replaced earlier rows counts under compaction. For file bytes, the reader also tried the full history. A shell change that still defeated reconstruction took precedence over missing history.

| Primary cause | Absent facts | Evidence |
|---|---:|---|
| Client compaction | 27 | Seven summaries displaced user rows, calls and results (21 facts). They also displaced two recoverable sets of file bytes and four listings. |
| Client pruning of old tool output | 0 | No retained result identifier lost earlier text through pruning. |
| Change made only through a shell command | 7 | Six sessions ran a program that wrote output files. One shell command replaced a file after its last write call. |
| Cut read | 1 | A read result contained the client's line shortening note. |
| No listing | 4 | Neither the exit request nor the earlier work requests held a listing. |
| Other | 0 | The five preceding groups account for all 39 absences. |

In five of the seven shell-change sessions, a numbered read left the final line ending ambiguous. The fixed decoding rule added one byte. In another, a cut read and unread shell outputs prevented exact recovery. These observations explain why visible file content can still fail the byte comparison.

The reader also checked five nonempty present facts. The sample used seed 266 and session-then-fact order. One complete read reproduced the final bytes. Three shell checks covered 22 command results, including six explicit nonzero exits. One tool-result check matched 78 observations against 12 distinct results by identifier and text. The reader confirmed all five and found no disagreement with the script.

## Limits

The recordings cover one client version, one model and arm A only. All 20 sessions contained work tasks. The read-only investigation that triggers the scope gate did not occur. This check measures the presence of facts. The Phase 0 parser study (P0-1) measures parser accuracy. The file comparison omits deletions. The reader was an agent, with no independent human reading.

The planning session saw counts across all 48 runs before it wrote the rule. In the last request, 19 runs lacked the first user message and 18 lacked a read call. The committed script preceded the first count under the selected rule.

## How to run it again

From a checkout containing the script on the development server, use Python 3.9. The recorded runs used the folder names below. Python 3.9.25 produced identical output on two passes.

```sh
script=scripts/research/transcript_fact_check.py
records="$HOME/phase0-gf258/selected-calibration"
suite="$HOME/phase0-gf258/candidates"
python3.9 "$script" --self-check
python3.9 "$script" "$records" "$suite"
```

## Appendix. Input file fingerprints

The Secure Hash Algorithm 256-bit (SHA-256) digest of `runs.jsonl` is `e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178`.

| Session | Request file SHA-256 |
|---:|---|
| 1 | `156aa652b522cc7845788f77d37cf003672b1d2079cc8432597aaf812e941536` |
| 2 | `dafc007ca7ba56a95da01a2c3042835f6fba22d1100e261f3225189aa49a068c` |
| 3 | `a951f2ffd4ec201aa9f235f4e427652201f145bcbbf74483110859ee738fa0d5` |
| 4 | `a079c4e5eb09aed9ade61ccf231a0defdd366ca28aab0f9af6522ac7117244af` |
| 5 | `9adcf83810b61685b72cf0ea20a963ac5ab0facdc9cb492997bd2886ee09a2a5` |
| 6 | `cc0ee26af421e6e42e36e24d78c1157c4157c707dd989e509f125951c0f253b7` |
| 7 | `21bfc5588766141b8e9d9993cef91bf8856fefc193be40f93445c523f608feaa` |
| 8 | `1e1e7e2c7db43a98424deaebbc0a7babb7c827caf90d3d3ddc80edda338699b5` |
| 9 | `36d41e0462710f725307f9228d0f952f1bebf1e9a973441526238c0432191ee6` |
| 10 | `860f93c881b8a9c679ef7758ce548a8cd745c09084bf210392a842f786221e38` |
| 11 | `02887036339469f1d6db80c52ad2e7d80f4942c1c35b737f6f0a59ba1545572d` |
| 12 | `9cefc88ffc4ac8168f2d0505299db7ce328eecced93f8d905f1348c750142d8f` |
| 13 | `9240beae8ba7236e3a82e48374eacdb595eb26fa3ae7b7214b4ff8e892b3e560` |
| 14 | `fc6a7211085789fb53f2613ab9ef71bdb47345a6b03538a2e3ff1d239ad6e10f` |
| 15 | `caf161340d99829a4f0403f55a3f6c82b9854c0da9d52e7428cb11f411a85f29` |
| 16 | `050bdda9600272fb4f9c7be8b02dfa8054b490b9679b973bd0731ec8ccb048e8` |
| 17 | `4b0a41dc63ede417ba4437afe73e6b1de0ef5f5fcae296b1abb3930c270bd371` |
| 18 | `27d81edb9dbe3b87b11f4a1ba37fe80eb76aad5282bb6a8b4639ee088ce70788` |
| 19 | `711f3d6ea51b3acf9d120a5609bd677f011a7e88d538d9452c5f3335e35c1a16` |
| 20 | `6fce813141a3f836c620a233231efd3d2964ef98064f1c442ba3bb59dd7dc280` |
