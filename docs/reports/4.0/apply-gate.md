# The apply gate: rule and harm replay

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1187](https://github.com/inferstep/ATLAS/issues/1187).
The first sections are about edits. [The parse check of a written file](#the-parse-check-of-a-written-file) is the second part of the gate.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

The apply gate looks at each edit of a reply before the client gets the reply (Part 3, section 3.10).
When the client cannot apply an edit, the endpoint asks the model one time to correct it.
The switch is `ApplyGate`. It is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test.

**The answer in short.** On 426 stored runs, the gate failed 56 edits. The client refused each of these 56 edits.
The gate failed no edit that the client applied, and it changed no reply of the replay.
This is a check for harm. It does not show that the gate delivers more tasks.

## The rule

The endpoint knows the text of a file when the messages show it: a complete read, or a write and the edits after it.
The gate goes through the calls of a reply in order. The text that one call leaves is the input for the next call.

An edit fails for one of two causes only:

- **Not found.** The old text is not in the known text of the file.
- **Found more than one time.** The exact old text is there two or more times, and the call does not ask to replace all.

The gate does not check an edit in these cases:

- The messages do not show the text of the file.
- An earlier shell command can have changed files.
- An earlier edit of the same file cannot apply.
- An argument is missing, or the old text is empty.

"Not checked" is not a pass, and the session record then has no apply decision.

The gate must not be stricter than the client. The source of the rule is the program of the client, OpenCode 2.2.7:

- When the exact old text is not in the file, the client compares again without some differences.
  It ignores white space at line ends, and it reads typographic quotes, dashes and spaces as their plain form. The gate does the same.
- The client compares complete lines in that second step. The gate also accepts a part of a line, so it can miss a refusal.
- A read does not show the final newline of a file. When the exact old text is not in the known text, the gate looks again with one more newline at the end.
  The added newline never makes a second place of an old text that the known text holds one time.
- The client also refuses an edit whose old text and new text are equal. The gate does not check this.

## The repair

- The gate acts only on a reply that passed the form check and the loop check, and only for a client that the profile recognizes. It needs `FormChecks`.
- The repair request names the call and the cause. It uses the token budget of the request and counts in the limit of two repairs.
- The repair can change only the old text and the new text of the failed edit.
- The repaired reply must pass the form check, the loop check and the apply gate again. Each edit that was checked before must be checked again.
- In each other case, the client gets the reply from before the gate. The gate never blocks a call and never gives the client an error.
- The session record has the decisions with the kind `apply`. The log has the check name, the call number and counts.

## The harm replay

`TestApplyGateReplay` in `services/proxy/internal/endpoint/apply_gate_replay_test.go` sends the stored client requests through the real route, with the switch on.
It calls no model. A stand-in for the engine gives the stored reply each time, so each repair fails again.
The test compares each decision with the result that the client gave for the same call in a later request.

The test runs only when `ATLAS_APPLY_REPLAY_FIT` and `ATLAS_APPLY_REPLAY_FRESH` name the record folders. The records are private and stay on the development server.

The rule was made with the fit records. The branch commit `d0182f05` had the rule of the first replay, and the build read the fresh records only after it.
The branch commit `5a7a8621` has the final rule. This change came after the fresh records were read.
A review of the code found its cause, not the records ([the second defect](#two-defects-of-the-rule)). The change can only make the gate accept more edits.
The table is from the replay of the final rule on both groups. Its counts are equal to the counts of the first replay.

| Count | Fit | Fresh |
| --- | ---: | ---: |
| Runs | 335 | 91 |
| Requests with a reply | 7,241 | 1,489 |
| Edits | 331 | 48 |
| Edits with a known text | 304 | 47 |
| Edits that the gate fails | 47 | 9 |
| Edits that the client refused | 57 | 9 |
| Wrong failures: the client applied the edit | 0 | 0 |
| Missed refusals with a known text | 0 | 0 |
| Additional model calls | 47 | 9 |
| Replies that the client got with a change | 0 | 0 |

One fit edit has no result, because the run ended before it. The gate did not fail that edit.
The other 10 refusals of the fit records are edits of a file with no known text.

### The records

All folders have the selected model file, `gemma-4-12b-it-Q4_K_M.gguf` with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
The booking records of the first three rounds name it. For `gf1349-calibration`, the [calibration page](development-split-v4-calibration.md) names it.

| Group | Folder | Rows | New runs |
| --- | --- | ---: | ---: |
| Fit | `gf1246-output-limit/4096` | 39 | 39 |
| Fit | `gf1268-output-limit/4096` | 108 | 108 |
| Fit | `gf1268-output-limit/12288` | 108 | 108 |
| Fit | `gf1349-calibration/round1` | 48 | 48 |
| Fit | `gf1349-calibration/final` | 48 | 32 |
| Fresh | `gf1246-output-limit/12288` | 39 | 39 |
| Fresh | `gf1349-calibration/round2` | 18 | 16 |
| Fresh | `gf1349-calibration/round3` | 30 | 0 |
| Fresh | `gf1303-cut-reasoning/on` | 36 | 36 |

**The two groups had runs in common.** The registered groups had 351 fit rows and 123 fresh rows.
The folder `gf1349-calibration/final` is a list of runs from the three rounds of the calibration. It names 16 runs of `round1` again, 2 runs of `round2` and all 30 runs of `round3`.
Each run counts one time here, and a run of the fit group does not count as fresh. So 91 runs are fresh, not 123.

### Two defects of the rule

**The fit records showed the first defect.** The first form of the rule failed 63 fit edits, and 16 of them were wrong failures.
In all 16, the old text ended with a final newline that the read result does not show. The gate then added a final newline to the known text.

**A review found the second defect.** The gate counted the old text after it added the newline.
When the last line had no newline and repeated the old text, the count was one too high. So the gate failed an edit that the client applies.
The gate now counts in the known text first, and it adds the newline only when that count is zero.
No stored edit has this case. The rows of `TestCheckEditFollowsTheEditRuleOfTheClient` test it.

## Limits

- **The numbers are small.** The fresh group has 48 edits and 9 refusals. With 0 wrong failures in 38 applied edits with a known text, the true rate can still be about 8 % (95 % limit).
- **The fresh runs are not a new situation.** They have the same client and the same model file as the fit runs. 55 of the 91 runs have a task that is also in the fit group.
- **The replay shows no repair of a real model.** It does not show how often the model corrects the edit, or what the additional model call costs.
- **There is no claim of a gain.** Only an integrated round can measure the delivery.
- **The gate can miss a refusal at the end of a file.** After a read, the messages do not show if the file has a final newline. The last line can then be one more place of the old text that the gate does not count.
- **The rule follows one version of one client.** A new version can change how the client looks for the old text.
- **The earlier 98 % rule does not decide here.** An [earlier replay](client-fact-rules.md#fact-3-dropped) stopped the gate at 96.8 %. 7 of its 8 errors were edits of a file with no known copy, and this gate does not check such edits. No replay number removes a mechanism now ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

## The parse check of a written file

This check looks at each code file that a reply writes as a whole. When a file does not parse, the endpoint asks the model one time to correct it.
The switch is `SyntaxCheck`. It is off. The research setting `ATLAS_SWITCHES_ON` turns it on for a test. It works with the switch `ApplyGate` off or on.

**The answer in short.** On 426 stored runs, V3 failed 24 of 855 files. No later command ran one of the 24 files without a syntax error.
The check changed no reply of the replay. This is a check for harm. It does not show that the check delivers more tasks.

### The rule of the parse check

- The check looks at a call only when it writes a complete file, and only when the file has code and 10 lines or more. The function `ClassifyFileTier` decides this.
- The V3 service parses the file at `POST /internal/parse_check`. It runs no code of the file. Its answer is passed, failed or not checked.
- V3 decides the language from the ending of the path. It has a parser for Python only. A file in another language is not checked.
- One time limit of 10 seconds covers all files of one reply.
- With no V3 address, a V3 error or no answer in time, the file is not checked. This causes no repair, no error for the client and no change of the recorded level.

The session record has one decision of the kind `syntax` for a reply that writes a code file:

| Decision | Meaning |
| --- | --- |
| `repair` | A file does not parse, and the endpoint asks for a repair. |
| `reject` | A file does not parse, and the client gets the reply unchanged. |
| `pass` | One or more files parsed, and no file failed. |
| `not_checked` | No file was parsed. This is not a pass. |

### The repair of a written file

- The check needs `FormChecks` and a client that the profile recognizes.
- The edit check and the parse check share one repair. The repair request names each failure of both checks. For a file, it gives the error of the parser with its line.
- The repair uses the token budget of the request and counts in the limit of two repairs.
- The repair can change only the text of the file that failed.
- The repaired reply must pass the form check, the loop check and each check that is on. Each file that was parsed before must be parsed again.
- In each other case, the client gets the reply from before the check.
- The log has the check name, the call number and counts. It has no path, no text of a file and no error of the parser.

### The harm replay of the parse check

`TestSyntaxCheckReplay` in `services/proxy/internal/endpoint/syntax_check_replay_test.go` sends the stored client requests through the real route, with only `FormChecks` and `SyntaxCheck` on.
The real V3 route parses the files, on Python 3.13. No model runs. A stand-in for the engine gives the stored reply each time, so each repair fails again.
The test runs only when `ATLAS_SYNTAX_REPLAY_FIT` and `ATLAS_SYNTAX_REPLAY_FRESH` name the record folders and `ATLAS_SYNTAX_REPLAY_V3` gives the address of the service.

The groups are the same as in [the records](#the-records). The branch commit `d7359b15` has the final rule. The build read the fresh records for this check only after that commit.

| Count | Fit | Fresh |
| --- | ---: | ---: |
| Runs | 335 | 91 |
| Requests with a reply | 7,241 | 1,489 |
| Whole-file writes | 789 | 232 |
| Writes that V3 parsed | 718 | 137 |
| Writes that were not checked | 71 | 95 |
| Bodies that failed | 14 | 10 |
| Failed bodies that a later result confirms | 8 | 4 |
| Failed bodies that are not confirmed | 6 | 6 |
| Wrong failures | 0 | 0 |
| Additional model calls | 14 | 10 |
| Replies that the client got with a change | 0 | 0 |

**Not checked.** All 71 fit writes and 11 fresh writes are not code or have fewer than 10 lines. The other 84 fresh writes are Go files, and V3 has no parser for Go.

**Confirmed** means that a later result of the client names a syntax error in that file, before the next change of the file.

**Not confirmed** does not mean that the file was good. For 11 of the 12 files, the model wrote the file again before a command used it. For one file, the run ended.

**A wrong failure** is a failed body that a later Python command named and ran with no syntax error, before the next change of the file.

### Limits of the parse check

- **Python only.** No other language has a parser here.
- **The grammar is the one of Python 3.13.** A project for another Python version can get a wrong failure or a wrong pass.
- **An edit is not parsed.** The check looks only at a complete file in one call.
- **The replay shows no repair of a real model.** It does not show how often the model corrects the file, or what the additional model call costs.
- **There is no claim of a gain.** Only an integrated round can measure the delivery.
- **The proof of a wrong failure is limited.** The test sees a use of a file only when a Python command names it. An import by another program is not seen.
- **The fresh runs are not a new situation.** The [limits of the edit check](#limits) apply here too.
