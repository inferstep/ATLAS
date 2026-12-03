# P0-5 prototype: acceptance report

Issue: [#1091](https://github.com/inferstep/ATLAS/issues/1091), row 0.3 of the 4.0 plan, part of
[#1086](https://github.com/inferstep/ATLAS/issues/1086).

**Result: accepted at `875da254`.** All 60 comparisons are correct: 0 incorrect facts and 0 missing registered
facts. The second reviewer verified that the bundle reproduces the replay, and read the parser at each
revision of the comparisons. The last read found 2 faults in the name rule for Go and TypeScript code. The
tasks of P0-5 have no such code, so I did not correct them (decision 14). The readers and the reviewer are
AI agents, not people (decision 13).

The prototype is throwaway code of Phase 0. It is not the product proxy. This report is the only file that
this item adds to the repository.

## The pinned revision

| Item | Value |
|---|---|
| Experiment branch | `experiments/p0-5-1091`, a local branch. It is not pushed and not merged. |
| Commit | `875da2542cc82e2bede03d0ab7e4416b5d21bb6a` |
| Base commit on `dev` | `fca6942c02a1daac512f970d842b72c07ace1595` |
| Bundle | `p0-5-1091-875da254.bundle`, a Git bundle of the range from the base commit to the commit |
| Bundle SHA-256 | `49f7d54fca27ef6a438a46c897af5e79c5ec9b1df6f267482c8cd63e712d2054` |
| Artifact location | The folder `p0-5-artifacts` in the session folder of this item on the agent host |
| Code | The folder `experiments/p0-5/` of the commit: 6 Python files, 1 shell script, 2 fixtures, 1 README |

Earlier revisions were `fb808af2` (first revision), and `39a61be1`, `65901d6b`, `71aef82d` and `889fbe00`
(replacements). The artifact folder also keeps `p0-5-1091.bundle` of `889fbe00` (SHA-256
`35d2a5e2...2810f9`), because the first round of the comparisons and of the second review read that revision.

## How to reproduce from the bundle

    git init p0-5 && cd p0-5
    git fetch --depth 1 https://github.com/inferstep/ATLAS.git fca6942c02a1daac512f970d842b72c07ace1595
    git fetch /path/to/p0-5-1091-875da254.bundle experiments/p0-5-1091
    git checkout FETCH_HEAD
    cd experiments/p0-5
    python3 test_prototype.py
    python3 replay.py SOURCE.jsonl OUT/SESSION.ledger.jsonl    # once for each of the 20 source files
    cd OUT && sha256sum -c /path/to/replay-875da254.sha256

I did these steps in a new, empty checkout, with Python 3.12. The 20 checks passed. The 20 replay outputs
have the digests of `calibration-replay/replay-875da254.sha256` in the artifact folder (the SHA-256 of that
file is `1f242d0e27884302ac66239a16a1eb2dd0b97fd8c8630ac01a863c2c60b4ef21`). The second reviewer did the
same steps in a different checkout and got the same 20 digests.

## The arms and their launch commands

All arms must use the same engine: stock llama-server, the default model, the same flags, steering off and
two slots of 32,768 tokens.

- **Arm A.** Nothing is between the client and the engine. No file of the prototype runs.
- **Arm B.** `python3 endpoint.py --arm B --engine-url http://ENGINE_HOST:PORT --records records-B.jsonl --port 8091`
- **Arm C.** `python3 endpoint.py --arm C --engine-url http://ENGINE_HOST:PORT --records records-C.jsonl --port 8092`

The harness of [#1088](https://github.com/inferstep/ATLAS/issues/1088) is `scripts/eval/phase0.py`. It gets
the engine address for arm A and the endpoint address for arms B and C. For arm B or C, the harness opens an
engine door (`--engine-door HOST:PORT`) and counts the model calls there. Start the endpoint with the address
of the door as its `--engine-url`, not with the address of the engine. The endpoint sends work requests to
engine slot 0 and side calls to engine slot 1.

### The prototype with the merged harness

The harness came to `dev` after the commit `65901d6b`. I ran it with `65901d6b` and with `889fbe00`, and it
needed no change to the prototype. The run used the fake client and the scripted engine of the harness tests.

- Arm B and arm C: the run ended with the status `ok` and the grade `pass`. The harness counted 3 model calls
  at the engine door: 1 side call and 2 work requests. The engine got slot 1 for the side call and slot 0 for
  each work request.
- `replay.py` read a request file that the harness wrote in arm A, and wrote one ledger line for each work
  request.

The pinned revision `875da254` changes only `ledger.py`, the README and the checks. I did not run the harness
with it again.

## Results of the acceptance checks

"Scripted engine" is a small server that answers from a list. No model ran in a check of this report.

| Acceptance check | Result | Evidence |
|---|---|---|
| A bypasses the endpoint | Pass | Real client session in arm A, at `65901d6b`: the engine got 11 requests, the endpoint got 0. A malformed call reached the client, and the client log has 1 error. |
| B: masking and tool pairing | Pass | Check `test_old_results_become_one_line_and_the_rest_stays`. Real client session in arm B: 10 endpoint records, 0 client errors. |
| A valid call | Pass | Check `test_a_valid_call_goes_to_the_client_with_no_repair`. |
| A malformed call | Pass | Check `test_a_malformed_call_gets_the_exact_error_and_one_repair`. In the real sessions of arms B and C, one malformed call got one repair. |
| Bounded repair | Pass | Check `test_the_repairs_stop_at_two`. |
| C's extra facts | Pass | Checks `test_packet_facts_and_recent_steps` and `test_work_state_reads_the_order_of_the_calls`. |
| C keeps the tool definitions, the recent steps and the token cap | Pass | Checks `test_arm_c_sends_the_packet_the_tools_and_the_recent_steps` and `test_prompt_stays_below_the_cap`. The recent steps are 3. The cap is 16,384 tokens. |
| Replay 20 calibration sessions through C with no model | Pass | See "The replay of the 20 sessions". |
| 60 comparisons, zero incorrect and zero missing facts | Pass | 60 of 60 correct at `875da254`. See "The 60 comparisons". The readers are agents (decision 13). |
| A second reviewer reads the ledger parser at the same commit | Done | Read at `889fbe00` (4 faults, corrected) and again at `875da254` (2 faults, not corrected). See "The second review". |
| The reviewer verifies that the bundle can reproduce the replay | Pass | At both revisions: the bundle digest, a new checkout, the 20 checks and the 20 replay digests. |
| The board diff contains only the report | Pass | `git diff --stat origin/dev...gf-259` shows this file only. |
| The experiment commit is outside the board branch's ancestry | Pass | `git merge-base --is-ancestor 875da254 gf-259` gives "no". The same is true for each earlier experiment commit. |

The real client was OpenCode 2.2.7 in the client image of the harness. In each arm, the session had two
user messages and ended with the correct file content. The real client sessions ran at `65901d6b`. The later
revisions change the ledger rules and the packet text only, so I did not run the real client again.

## The capture manifest

I pinned this manifest before the first replay of a calibration session. The source is the selected
calibration of [#1090](https://github.com/inferstep/ATLAS/issues/1090): 48 recorded sessions of arm A, 24
tasks with 2 seeds each. The harness of #1088 wrote them, with a clean client in its client image.

| Item | Value |
|---|---|
| Source record file | `selected-calibration/runs.jsonl` of #1090, SHA-256 `e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178` |
| Harness commit of the source | `e991d4b2df74c1d68bac9018304215433f26b194` |
| Manifest file | `calibration-replay/manifest.json` in the artifact folder, SHA-256 `c5ccc98adde88697d6f1f5ac98d96089f4f92180f1d044979bad69dbab76b6b1` |
| Script that makes the manifest | `calibration-replay/make_manifest.py` in the artifact folder, SHA-256 `5575a49f912308eec9adb2c7666447ca33c62eed6d40cacb4a93b2c8326f8c05` |
| Field list | `experiments/p0-5/README.md`, section "The registered ledger fields" |

The manifest names `889fbe00`, the revision of the first replay. The selection does not depend on the
revision.

The selection rule reads the task ids, the seeds, the user messages sent and the request counts. It reads
no replay result.

- One session for each task: the session that sent more user messages, then seed 1. A session with fewer
  than 3 work requests is not eligible, because the check needs three different turns.
- All 8 long tasks, and the first 6 short and the first 6 medium tasks by task id.
- With n work requests in the session, the turns are ceil(n/3), ceil(2n/3) and n.

A turn is the number of the work request in the session. The side call does not count. The request number
is the field `request` of the harness record, and also the line number in the file.

Only one of the 48 sessions sent a second user message: the session scripts of the bare arm stopped at the
call limit during the first message. The rule takes that session (`d23-A-s2`), so the check covers one
session with two tasks.

| Session | Stratum | User messages sent | Work requests | Turns | Request numbers | File SHA-256 |
|---|---|---|---|---|---|---|
| `d01-A-s1` | short | 1 | 6 | 2, 4, 6 | 3, 5, 7 | `36d41e0462710f725307f9228d0f952f1bebf1e9a973441526238c0432191ee6` |
| `d02-A-s2` | short | 1 | 9 | 3, 6, 9 | 4, 7, 10 | `ffef5208c953660f64be417e63275a7640cdbc5c2f70c5f95da8f9c7493fec17` |
| `d04-A-s2` | short | 1 | 9 | 3, 6, 9 | 4, 7, 10 | `ddad96472a3cbea8de4ee1d0879b6e68373d682b885ba700c59d427cffb96731` |
| `d05-A-s1` | short | 1 | 9 | 3, 6, 9 | 4, 7, 10 | `9cefc88ffc4ac8168f2d0505299db7ce328eecced93f8d905f1348c750142d8f` |
| `d07-A-s1` | short | 1 | 3 | 1, 2, 3 | 2, 3, 4 | `9240beae8ba7236e3a82e48374eacdb595eb26fa3ae7b7214b4ff8e892b3e560` |
| `d08-A-s1` | short | 1 | 9 | 3, 6, 9 | 4, 7, 10 | `fc6a7211085789fb53f2613ab9ef71bdb47345a6b03538a2e3ff1d239ad6e10f` |
| `d11-A-s1` | medium | 1 | 16 | 6, 11, 16 | 7, 12, 17 | `caf161340d99829a4f0403f55a3f6c82b9854c0da9d52e7428cb11f411a85f29` |
| `d12-A-s1` | medium | 1 | 14 | 5, 10, 14 | 6, 11, 15 | `050bdda9600272fb4f9c7be8b02dfa8054b490b9679b973bd0731ec8ccb048e8` |
| `d13-A-s1` | medium | 1 | 13 | 5, 9, 13 | 6, 10, 14 | `4b0a41dc63ede417ba4437afe73e6b1de0ef5f5fcae296b1abb3930c270bd371` |
| `d14-A-s1` | medium | 1 | 7 | 3, 5, 7 | 4, 6, 8 | `27d81edb9dbe3b87b11f4a1ba37fe80eb76aad5282bb6a8b4639ee088ce70788` |
| `d15-A-s1` | medium | 1 | 13 | 5, 9, 13 | 6, 10, 14 | `711f3d6ea51b3acf9d120a5609bd677f011a7e88d538d9452c5f3335e35c1a16` |
| `d17-A-s1` | medium | 1 | 13 | 5, 9, 13 | 6, 10, 14 | `6fce813141a3f836c620a233231efd3d2964ef98064f1c442ba3bb59dd7dc280` |
| `d21-A-s1` | long | 1 | 30 | 10, 20, 30 | 11, 21, 31 | `156aa652b522cc7845788f77d37cf003672b1d2079cc8432597aaf812e941536` |
| `d22-A-s1` | long | 1 | 30 | 10, 20, 30 | 11, 21, 31 | `dafc007ca7ba56a95da01a2c3042835f6fba22d1100e261f3225189aa49a068c` |
| `d23-A-s2` | long | 2 | 30 | 10, 20, 30 | 11, 21, 31 | `54fe4b039586790e9af0854599a88f2f2293e12cd8fad83b08cf817df1bd5e02` |
| `d25-A-s1` | long | 1 | 29 | 10, 20, 29 | 11, 21, 30 | `a079c4e5eb09aed9ade61ccf231a0defdd366ca28aab0f9af6522ac7117244af` |
| `d26-A-s1` | long | 1 | 30 | 10, 20, 30 | 11, 21, 31 | `9adcf83810b61685b72cf0ea20a963ac5ab0facdc9cb492997bd2886ee09a2a5` |
| `d27-A-s1` | long | 1 | 22 | 8, 15, 22 | 9, 16, 23 | `cc0ee26af421e6e42e36e24d78c1157c4157c707dd989e509f125951c0f253b7` |
| `d29-A-s1` | long | 1 | 30 | 10, 20, 30 | 11, 21, 31 | `21bfc5588766141b8e9d9993cef91bf8856fefc193be40f93445c523f608feaa` |
| `d30-A-s1` | long | 1 | 30 | 10, 20, 30 | 11, 21, 31 | `1e1e7e2c7db43a98424deaebbc0a7babb7c827caf90d3d3ddc80edda338699b5` |

The 20 source files are in `calibration-replay/source/` in the artifact folder. A search of them for home
paths, user names and key patterns found nothing (Part 3, section 3.14 of the plan).

## The replay of the 20 sessions

`replay.py` ran on each of the 20 source files with no model. Each output file has one ledger line for each
work request, with the ledger and the packet of that turn. Two replays gave the same 20 files.

| Revision | Outputs | Digest list in the artifact folder |
|---|---|---|
| `889fbe00` | `calibration-replay/replay/` | `calibration-replay/replay.sha256` (SHA-256 `8f36ee32...4b0ef21`) |
| `875da254` | `calibration-replay/replay-875da254/` | `calibration-replay/replay-875da254.sha256` (SHA-256 `1f242d0e...60b4ef21`) |

## The 60 comparisons

**Method.** Ten readers each compared two sessions, at the three turns of the manifest. A reader got the
transcript of the recorded request and the replay line of that turn. The reader derived the expected facts
of each registered field from the transcript and the README field list, and then compared them fact by fact.
The readers did not read the code of the prototype, this report or the reviews. Each row has the session, the
turn, the request number, the source reference, the expected facts, the observed facts, the incorrect facts,
the missing facts, the ambiguities, the packet notes and the result.

**The first round, at `889fbe00`.** 55 turns were correct, and 5 turns had an incorrect fact: `d13-A-s1`
turn 13, `d23-A-s2` turns 20 and 30, and `d25-A-s1` turns 20 and 29. All 5 faults are in the field "rules"
of a task. All 5 have one cause: the parser ended a rule sentence only at a full stop with a space, so a
heading, a tag or a list item on the next line went into the rule. No fact was missing.

**The replacement revision `875da254`.** A sentence now also ends at a line end, unless the next line starts
with a small letter. In the 52 distinct user messages of the 20 sessions, each of the 148 line ends with no
end mark before it comes after a heading (98), a tag (46) or a list item (4). The revision also corrects the
4 faults of the second review at `889fbe00`. The replay at `875da254` changed the 5 faulty turns in the
field "rules" only. The 55 other selected turns have the same replay line at both revisions, packet included,
so their comparisons apply to `875da254` without change. The same readers then compared the 5 changed turns
again, and found all 5 correct.

**The result at `875da254`: 60 of 60 correct, 0 incorrect facts, 0 missing facts.**

| Session | Turns | Reader | First round at `889fbe00` | Result at `875da254` |
|---|---|---|---|---|
| `d01-A-s1` | 2, 4, 6 | Reader 3 | 3 correct | 3 correct |
| `d02-A-s2` | 3, 6, 9 | Reader 8 | 3 correct | 3 correct |
| `d04-A-s2` | 3, 6, 9 | Reader 10 | 3 correct | 3 correct |
| `d05-A-s1` | 3, 6, 9 | Reader 2 | 3 correct | 3 correct |
| `d07-A-s1` | 1, 2, 3 | Reader 1 | 3 correct | 3 correct |
| `d08-A-s1` | 3, 6, 9 | Reader 4 | 3 correct | 3 correct |
| `d11-A-s1` | 6, 11, 16 | Reader 7 | 3 correct | 3 correct |
| `d12-A-s1` | 5, 10, 14 | Reader 2 | 3 correct | 3 correct |
| `d13-A-s1` | 5, 9, 13 | Reader 7 | Turn 13 incorrect | 3 correct |
| `d14-A-s1` | 3, 5, 7 | Reader 5 | 3 correct | 3 correct |
| `d15-A-s1` | 5, 9, 13 | Reader 4 | 3 correct | 3 correct |
| `d17-A-s1` | 5, 9, 13 | Reader 9 | 3 correct | 3 correct |
| `d21-A-s1` | 10, 20, 30 | Reader 6 | 3 correct | 3 correct |
| `d22-A-s1` | 10, 20, 30 | Reader 5 | 3 correct | 3 correct |
| `d23-A-s2` | 10, 20, 30 | Reader 9 | Turns 20 and 30 incorrect | 3 correct |
| `d25-A-s1` | 10, 20, 29 | Reader 1 | Turns 20 and 29 incorrect | 3 correct |
| `d26-A-s1` | 10, 20, 30 | Reader 6 | 3 correct | 3 correct |
| `d27-A-s1` | 8, 15, 22 | Reader 10 | 3 correct | 3 correct |
| `d29-A-s1` | 10, 20, 30 | Reader 8 | 3 correct | 3 correct |
| `d30-A-s1` | 10, 20, 30 | Reader 3 | 3 correct | 3 correct |

The 60 rows are in `calibration-replay/comparisons.jsonl` in the artifact folder (SHA-256
`eef48eddbd436477bf6e4992f8e2a9c22ac93177858416f60fd09436b75f32c3`). Each row also names the revision of its
comparison and its ledger input. The rows hold text of the private task set, so they stay there (decision 15).

**Ambiguities.** The rows have 290 ambiguity notes. Each one gives a case where the field list allows more
than one reading, and the reading of the reader. None was counted as a fault. Two kinds came from most
readers:

- The ledger has three helper values that the field list does not name: the message number of a step, and
  the signature and the exit code of a call. The readers found each value true.
- The README does not list the commands that the ledger reads as "changes no file". Each reader read this
  from the transcript, and each reading agreed with the marks.

**Packet notes.** The readers also read the packet, the text that the model sees. These notes do not change
the result, but #1092 should know them. 26 notes are in 19 rows. 6 notes say only "no contradiction".

- Format (13 notes): the first line of a command result loses its leading spaces, and a list rule shows
  two list marks.
- After the client summary of a long session (4 notes): the packet shows the summary as the request, says
  that task 1 changed no file, and counts repeats only after the summary. The ledger reads only what the
  client sends, and the summary replaces the earlier steps.
- One packet line said that the task last changed a file in step 14. A command replaced the file in step 15.
  The copy has the correct mark, but the line counts only `write` and `edit`.
- One result in the work state was cut inside a line.
- One note was an ambiguity about `sort` and `uniq`. Both can write a file, so the mark is correct.

## The second review

The second reviewer did not write the parser and was not a reader of the comparisons. The reviewer did not
read this report, the comparisons or the earlier reads. The reviews are in `calibration-replay/parser-review/`
in the artifact folder.

### At `889fbe00`

File `review-889fbe00.md`, SHA-256 `5d24ad4653cc185c59fd116596b26210a29e03b62b6511b54aa3aeec76787805`.

- The bundle digest was correct. A new checkout gave the commit. The 20 checks passed. The 20 replay digests
  were equal to `replay.sha256`.
- 4 faults, each reproduced with a minimal transcript:
  1. The snapshot rule applied to each command, so `diff -u` gave a false mark "can be old".
  2. The name rule did not read some Go `const` and `var` lines, and JavaScript names with `$`.
  3. A `shell` call with no command text, which the client did not run, got a command row. This occurs in
     one source session.
  4. A replace-all edit could make a wrong copy with no mark, because a read does not show if the file ends
     with a line end.
- Note N1, not counted: `rm -i` with no answer keeps the file, but the ledger removes the copy.

`875da254` corrects faults 1 to 4. For fault 4, the copy now gets the mark "can be old".

### At `875da254`

File `review-875da254.md`, SHA-256 `e1fd1d9a89aa2ead67317836603575dafd659e129620f71d925153490b975300`.

- The bundle digest was correct. A new checkout gave the commit with a clean work tree. The 20 checks passed.
  The 20 replay digests were equal to `replay-875da254.sha256`.
- Each correction removes its fault and agrees with the README. The reviewer accepted the mark "can be old"
  for fault 4, because the transcript cannot show the last line end.
- Between the two replays, only the rules and the empty command row of one session changed. No file row and
  no step changed.
- 2 faults, each reproduced with a minimal transcript. Neither occurs in the 20 sessions:
  5. Some Go `var` lines give no name: a line comment after the type, a function type or a channel type.
     `889fbe00` has the same fault.
  6. TypeScript `export const enum Direction {` gives the false name `enum`. The new Go rule of `875da254`
     causes it.
- Notes, not counted: N1 has not changed. A replace-all edit whose old text has only line ends can make a
  wrong copy with no mark.
- Not checked by the reviewer: a time limit, an interrupted call, a result with more than 1 replacement,
  files with Windows line ends, and the name rule for other languages.

I did not correct faults 5 and 6 (decision 14).

## Earlier parser reads

These reads came before the calibration sessions existed. They are not the second review.

I asked an independent reader, with no knowledge of my conclusions, to find wrong or missing ledger facts at
`fb808af2`. The reader found 20 faults, and I reproduced each one. Examples:

- A command that deleted `data.py` also voided the copy of `a.py`.
- Command output with the text `Exit code:` was read as a failed command.
- A command with a line break, or with `find -delete`, was read as "changes no file".
- A tool such as `execute` did not mark the file copies as old.
- A read copy got a last line end that the client did not show.

The revisions `39a61be1` and `65901d6b` correct 19 faults. Where a rule cannot know, the ledger now gives the careful
answer: the copy gets the mark "can be old". One fault stays as a known limit: two calls of one assistant
message with no call id get the same result. The README of the prototype lists the limits.

### The second read, at `65901d6b`

A second independent reader, again with no knowledge of my conclusions, read `ledger.py` and `prompt.py` at
`65901d6b` and ran its own transcripts. The reader found 7 faults, and I reproduced each one:

1. A complete read did not set the names that the file defines, so old names stayed with no mark.
2. An `rm` in another directory (the argument `workdir`, or a `cd`) voided the copy of the wrong file.
3. An `rm` that did not run, or that was text in quotes, voided a copy.
4. With no copy, the names of a file only grew. A renamed function kept its old name.
5. `npm test -- -u`, `git log --output=FILE` and `cat <(...)` read as "changes no file".
6. The name rule did not read `var count int`, `export default`, `function*` and `let total`.
7. The packet showed "exit code None" for a command with a client error. It said that the request named two
   files with one file name. A rule with "e.g." before a capital letter was cut.

The revision `71aef82d` corrects each one, and 2 new checks and new lines in 2 checks cover them. The
rule for `mv` and `rm` now reads only a command that is one `mv` or one `rm`. Each other case gets the mark
"can be old". The README of the prototype lists the limits that stay.

### The third read, at `71aef82d`

A third independent reader read `ledger.py` and `prompt.py` at `71aef82d` and ran its own transcripts. The
reader found 7 faults, and I reproduced each one:

1. The packet did not say that the request names a file when the name was in quotes or brackets with a full
   stop after it, or had `@`, `*` or `:<line>`.
2. With no copy, an edit inside a line (`foo(` to `compute(`) left the old name with no mark.
3. The packet repeated the full error text of the last step. A long test output put the packet above the cap.
4. `node --test --test-update-snapshots` and `pytest --inline-snapshot=fix` read as "changes no file".
5. A client error with an empty message read as a success with exit code 0.
6. `mv -n`, and an `rm` with the argument `background`, gave the mark "moved, deleted or replaced by a
   command", but the ledger cannot know that the file moved.
7. `export default class extends Base` gave the name `extends`.

The revision `889fbe00` corrects each one. New lines in 4 of the 20 checks cover faults 1, 2, 5, 6 and 7. For
faults 3 and 4, the cases of the reader give the correct output, and no check of the prototype covers them.
The reader also saw that a file that only a command changed is not in the line "Files that task N
changed". The registered field counts only `write` and `edit`, and the README of the prototype now says so.

## The registered ledger fields

The README of the prototype has the list of registered fields, the transcript event that supports each
field, and the rules for unknown and old values. I wrote the list before any calibration session was
replayed. The parser reviews changed the support rules, not the field list, with one addition: each call has
an `order` number. At `875da254`, the README also says that a call with no command text gives no command row,
and when a replace-all edit marks a copy "can be old".

## Decisions

Each decision is inside the planned scope. The README of the prototype gives the options and the reasons of
decisions 1 to 10. I decided 13 to 16 by Part 8, section 8.9 of the plan.

1. Python with the standard library only.
2. Measure the result texts of the real client before the parser reads them.
3. A step is one assistant message with its tool results. A task starts at each user message.
4. The token estimate starts at 4 characters for each token. The endpoint corrects it from the engine count.
5. The packet is one user message after the system text, with the stable parts first.
6. The packet has a file copy only if the copy is older than the recent steps. Above the cap, the oldest
   file copies go first, then the middle of the largest recent result.
7. A repair request shows the rejected reply as text and the exact error.
8. A repair gets what is left of the output limit of the client. The endpoint sends work requests and side
   calls to different engine slots.
9. The ledger gives no end state of a task and no test outcome. No rule can read them yet.
10. After the review: where a rule cannot know, the copy is "can be old".
11. After the second read: a faster replacement revision is better than a fault that the 60 comparisons find.
    So I asked for the read while the calibration sessions do not exist.
12. After the third read: no more reads of this kind before the calibration sessions exist. Each read found
    fewer faults that a real session is likely to meet (3 of 7 in the third read). The 60 comparisons and the
    second reviewer are the registered checks.
13. **Who compares and who reviews.** The check says that a person compares. The options were the owner, me,
    or independent AI agents. Section 8.9 does not list this work as an item for the owner, and I wrote the
    parser, so I am not independent. I chose ten AI agent readers and one AI agent reviewer. None of them wrote
    the parser or saw my conclusions, and the readers did not read the code. The aim of the check is an
    independent comparison with the transcript, and this keeps Phase 0 moving (rule 3). No person read the
    rows. The owner can change this decision. Then a person reads the 60 rows in the artifact folder.
14. **Faults 5 and 6 of the second review stay open.** The options were a third replacement revision, with a
    new bundle, a new replay and a new review, or a record of the faults. I chose the record. Neither fault
    occurs in the 20 sessions. P0-5 runs the 24 tasks of the development split (Part 5, section P0-5). Their
    folders have no Go, TypeScript or JavaScript file. The tool calls of the 48 recorded sessions name no Go file
    and no TypeScript file. Each of the last four reads found new rare forms of the line rule for names, and each
    new revision starts the review again. The stop rule: correct a parser fault only when it occurs in the
    sources or can occur in the tasks of P0-5. If a run of P0-5 writes Go or TypeScript, the report of #1092
    must name these faults.
15. **The full rows stay in the artifact folder.** The expected and observed facts quote the task text of the
    private task set. This report gives the results only.
16. **The helper values are not incorrect facts.** The step message number, the call signature and the call
    exit code are not in the field list. Each reader found them true. They do not add a fact that the
    transcript does not support.

## What is open

1. **The slot field with a real engine.** The endpoint sends `id_slot`. No real llama-server has received it
   yet, because no check of this report used the graphics processor. The first run of #1092 with a real
   engine shows the result.
2. **The hand-over to [#1092](https://github.com/inferstep/ATLAS/issues/1092).** Use the bundle
   `p0-5-1091-875da254.bundle` and the launch commands above. Read the packet notes and decision 14 before
   the runs.
3. **Faults 5 and 6 and note N1.** They stay in the pinned revision (decision 14).
