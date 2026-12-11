# Checked-run replay on Phase 0

Date 2026-12-11. Issues #329 and #1152. Part 3c, section 3c.8, item 1. Part 8, row 2.14.
The replay used the central processing unit (CPU) of the agent host only. Graphics processing unit (GPU) hours were 0.

This document registers the replay before its one run.
The replay asks one question: when the client results show a passed check of each changed file, does the hidden check of the task pass?

## The rule

The package `services/proxy/internal/verifier` gives the checked state of the open turn from the request messages.
The open turn is the part of the messages after the last user message.
The replay uses the rule of the first commit of this pull request with no change.
The tool names are those of OpenCode 2.2.7: `write` and `edit` change a file, and `shell` runs a command.

- A change is a call of a change tool whose client result the success reading marks as a success. Its file is the `path` argument.
- A check run is a call of the shell tool where `shellcmd.ClassifyCommandEvidence` gives a verifying kind and no mask.
  A pipe into `tail` is a mask, because the line then reports the exit status of `tail`.
- A check run covers a changed file in three cases:
  - A segment of the command names the file by its path or its base name.
  - The command names a test file whose base name holds the stem of the file: `test_shapes.py` for `shapes.py`.
  - `shellcmd.RunnerEntries` returns the file: a test runner finds it with no name.
- Only a covering run after the last change of a file counts. The last such run decides.
- The success reading of the client result of the deciding run gives "passed" or "failed".
- The state of the turn:
  - "failed": a changed file has a failed deciding run.
  - "unchecked": no deciding run failed, and a changed file has no deciding run.
  - "passed": each changed file has a passed deciding run.
  - "none": the turn has no change.
- The words of the model never set a state.

The success reading is a Go copy of `succeeded()` in `scripts/research/client_results.py`.
That rule agreed with the reader on 199 of 200 client results ([client result rules](client-result-replay.md)).

## Inputs

The inputs are arms A, B and C of the replacement round of experiment P0-5 of Phase 0, with 72 runs each.
Arm A sends each client request to the stock engine. Arm B masks the request. Arm C sends a compiled prompt.
In each arm the records keep the messages that the client sent, so the rule reads the same kind of messages in each arm.
The records are on the private development split, so the repository does not hold them.

Before the copy, `sha256sum -c --quiet audit/first-round.sha256` passed in the round folder.
The SHA-256 of that manifest is `acc4021baf1a240efef3c1d11ccfc0506db2f25142aa65816cd11dfd39ce7e11`.
The private copy of the session passed the same check on the 219 manifest lines of the three arms.

| Arm | SHA-256 of `runs.jsonl` |
|---|---|
| A | `9a3f17e63907f4b0a29b0034f17ff5ddcf1ecf280c53eb71d898fbeabe09d587` |
| B | `dba971b25678053ce675029dc0db1d7ff288583af390b61cdca7854f57625923` |
| C | `f3d84c6d0a195350657c87ee7d9f872320d78c83364c56abc072d8ccc08b1bc0` |

The replay test stops if a `runs.jsonl` file has a different SHA-256.

## Definitions

- **Work request.** A request record of kind "work". The replay does not read side calls and engine calls.
- **Excluded run.** A run whose work requests come from more than one client session.
  Another client session worked in the same folder, as in `scripts/eval/verifier_bench_inputs.py`.
  Runs with the status "infra_error" stay in, because each arrival check is a check of the folder at its request.
- **Turn.** The work requests of one client session from one user message to the next.
  The requests of a turn have the same last user message, at the same place in the messages.
  A client summary replaces the earlier messages, so the request after it can start a new turn.
- **Client-result request.** A work request whose last message is a client tool result.
- **Firing.** A client-result request where the checked state of the open turn is "passed".
- **Grade of a request.** The arrival check of the request: `read_grader_state(observed, "check")`.
  PASS is correct, FAIL is false, and each other value is a missing grade.
  The replay test stops if a record has a `grader_state` field, because the Go reading then is not complete.
- **End.** The first firing of a turn.
- **Eligible turn.** A turn with one or more client-result requests whose arrival check is PASS.
- **Covered turn.** An eligible turn whose end is correct.
- **Class of a firing.** "Test" when each deciding run reaches its file through a test file or the discovery of a test runner.
  "Other run" when a deciding run reaches its file only by the name of the file, for example `python3 shapes.py`.

## Counts

The replay gives these counts for each arm and for the pooled arms:

- Work requests read, client-result requests, and requests whose first user message is a client summary.
- Excluded runs, by reason.
- Firings: correct, false and missing grade. Firings by class.
- Turns, ends (correct, false and missing grade), eligible turns and covered turns.
- The "failed" states at client-result requests, by their arrival check.

Each share has its 95% Wilson interval: correct of gradable firings, correct of gradable ends, and covered of eligible turns.
The replay has no pass limit (Part 8, row 2.14). It is a measurement for Part 3c, section 3c.8, item 1.

## Command

From `services/proxy`, with a folder that holds `A`, `B` and `C`, each with `runs.jsonl` and its request files:

```sh
ATLAS_PHASE0_ROUND=<folder> go test -count=1 -run 'TestCheckedRunReplay$' -v ./internal/verifier/
```

`TestCheckedRunReplayOnSyntheticRound` runs the same count on a synthetic round in `internal/verifier/testdata/round`.

## Known limits before the run

- `shellcmd.RunnerEntries` reads `pytest test_a.py` as a run of each test file in the folder.
  So such a run covers each changed test file. The 3.x agent loop reads it the same way.
- No Go file is a runner candidate, because `RunnerEntries` reads the package folder to find Go test files.
- Python reads `\b`, `\d` and `\s` with Unicode classes, and Go reads them as ASCII.
  The two readings differ only when a non-ASCII letter, digit or space touches a match.
- A call with no result in the messages is not a change and not a check run.

## One run

The replay runs one time. The rule and the definitions do not change after the result.
A later error goes in a "Limits" section with the result as it is.
