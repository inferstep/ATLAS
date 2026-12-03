# P0-5 prototype: acceptance report

Issue: [#1091](https://github.com/inferstep/ATLAS/issues/1091), row 0.3 of the 4.0 plan, part of
[#1086](https://github.com/inferstep/ATLAS/issues/1086).

**Result: not accepted yet.** The prototype is built and its checks pass. Three acceptance steps are open:
the replay of 20 calibration sessions, the 60 comparisons by a person, and the review by a second reviewer.
The calibration sessions do not exist yet ([#1090](https://github.com/inferstep/ATLAS/issues/1090)).

The prototype is throwaway code of Phase 0. It is not the product proxy. This report is the only file that
this item adds to the repository.

## The pinned revision

| Item | Value |
|---|---|
| Experiment branch | `experiments/p0-5-1091`, a local branch. It is not pushed and not merged. |
| Commit | `889fbe0044994e657edd94728a93f205806e8424` |
| Base commit on `dev` | `fca6942c02a1daac512f970d842b72c07ace1595` |
| Bundle | `p0-5-1091.bundle`, a Git bundle of the range from the base commit to the commit |
| Bundle SHA-256 | `35d2a5e23f37ba9c6b7fad12109435ec02d03e1cd22a486743c6d796ba2810f9` |
| Artifact location | The folder `p0-5-artifacts` in the session folder of this item on the agent host |
| Code | The folder `experiments/p0-5/` of the commit: 6 Python files, 1 shell script, 2 fixtures, 1 README |

Earlier revisions were `fb808af2` (first revision), `39a61be1` and `65901d6b` (replacements). The two parser
reads below caused the replacements.

## How to reproduce from the bundle

    git init p0-5 && cd p0-5
    git fetch --depth 1 https://github.com/inferstep/ATLAS.git fca6942c02a1daac512f970d842b72c07ace1595
    git fetch /path/to/p0-5-1091.bundle experiments/p0-5-1091
    git checkout FETCH_HEAD
    cd experiments/p0-5
    python3 test_prototype.py
    python3 replay.py REQUESTS.jsonl LEDGER.jsonl

I did these steps in a new, empty checkout. The commit was `889fbe00`. The 20 checks passed. The replay of
the probe session gave 19 ledger lines. Two replays in the new checkout gave the same output file
(SHA-256 `e04c6f58...5763c`).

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

The harness came to `dev` after the commit `65901d6b`. I ran it with that revision and with the pinned
revision, and it needed no change to the prototype. The run used the fake client and the scripted engine of
the harness tests.

- Arm B and arm C: the run ended with the status `ok` and the grade `pass`. The harness counted 3 model calls
  at the engine door: 1 side call and 2 work requests. The engine got slot 1 for the side call and slot 0 for
  each work request.
- `replay.py` read a request file that the harness wrote in arm A, and wrote one ledger line for each work
  request.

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
| Replay 20 calibration sessions through C with no model | **Open** | The sessions do not exist yet (#1090). The replay ran on one probe session only. |
| 60 comparisons by a person, zero incorrect and zero missing facts | **Open** | It needs the 20 sessions and a person. |
| A second reviewer reads the ledger parser at the same commit | **Open** | See "Parser review". |
| The reviewer verifies that the bundle can reproduce the replay | **Open** for the second reviewer | I verified it. See "How to reproduce from the bundle". |
| The board diff contains only the report | Pass | `git diff --stat dev...gf-259` shows this file only. |
| The experiment commit is outside the board branch's ancestry | Pass | `git merge-base --is-ancestor 889fbe00 gf-259` gives "no". |

The checks ran on Python 3.12 and on Python 3.9. The real client was OpenCode 2.2.7 in the client image of
the harness. In each arm, the session had two user messages and ended with the correct file content. The real
client sessions ran at `65901d6b`. The pinned revision changes the ledger rules and the packet text only, so
I did not run the real client again.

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
| Field list | `experiments/p0-5/README.md` at the pinned commit, section "The registered ledger fields" |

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

## Parser review

This review is not the review by the second reviewer. I asked an independent reader, with no knowledge of my
conclusions, to find wrong or missing ledger facts at `fb808af2`. The reader found 20 faults, and I
reproduced each one. Examples:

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

The pinned revision `889fbe00` corrects each one. New lines in 4 of the 20 checks cover faults 1, 2, 5, 6 and
7. For faults 3 and 4, the cases of the reader give the correct output, and no check of the prototype covers
them. The reader also saw that a file that only a command changed is not in the line "Files that task N
changed". The registered field counts only `write` and `edit`, and the README of the prototype now says so.

Because the revision changed, the second reviewer must read `ledger.py` at `889fbe00`, not at an earlier
commit. No independent reader has read `889fbe00`.

## The registered ledger fields

The README of the prototype has the list of registered fields, the transcript event that supports each
field, and the rules for unknown and old values. I wrote the list before any calibration session was
replayed. The parser review changed the support rules, not the field list, with one addition: each call has
an `order` number.

## Decisions

Each decision is inside the planned scope. The README of the prototype gives the options and the reasons.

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

## What is open

1. **The capture manifest.** Done: see "The capture manifest".
2. **The replay of the 20 sessions** with `replay.py`, at the pinned commit.
3. **The 60 comparisons.** A person compares the ledger with the source transcript at three different turns
   of each session. Each row has: session, turn, expected facts, observed facts, source reference, result.
4. **The second review.** A different reviewer reads `ledger.py` at the pinned commit, verifies the bundle
   and records the result.
5. **The slot field with a real engine.** The endpoint sends `id_slot`. No real llama-server has received it
   yet, because no check of this report used the graphics processor. One booking of the graphics processor
   waited 20 minutes behind other work, and I stopped it. The first run of #1092 with a real engine shows
   the result.
6. **The hand-over to #1092.** It gets the bundle after items 1 to 4 pass.

If an open step finds a fault, a replacement revision is necessary, and the affected review must run again.
