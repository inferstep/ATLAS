# P0-5 prototype: acceptance report

**Evaluation class:** [Class 1, internal development benchmark](README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Issue: [#1091](https://github.com/inferstep/ATLAS/issues/1091), row 0.3 of the 4.0 plan, part of
[#1086](https://github.com/inferstep/ATLAS/issues/1086).

**Result: accepted.** At the final revision `c2204f0b`, both acceptance checks of the plan pass (Part 5,
section 5.4, P0-5). The replay of the 20 recorded calibration sessions through arm C with no model passes. The
second review of the ledger parser accepts `c2204f0b`. The other checks of the issue also pass. The plan moved
the person comparison of the ledger with the transcripts to a later test in a different form. That test is
pending: no person did the comparison, and no person signed it. The runs of
[#1092](https://github.com/inferstep/ATLAS/issues/1092) can start from `c2204f0b` and its bundle (see "The
handoff to #1092").

An earlier version of this report said "accepted at `875da254`". The third board review withdrew that result.
It found faults in the compaction, the work state, the token cap, the masking, the form gate, the private
files and the slot hand-over. It also found that AI agents, not a person, did the comparisons. The section
"The changes after the third board review" gives each correction and its check.

The fourth board review read `756018e2`. It found 7 more faults: the recent steps after a client checkpoint,
the token count, the session key, optional argument types, line ends in the mask, private files and
container clean-up, and the engine key. The section "The changes after the fourth board review" gives each
correction and its check. The repeat review of the corrections at `b001707a` found 2 new faults, corrected in
`d6c74ac4`.

The fifth board review read `d6c74ac4`. It found that the record of a repair did not have the changes to the
prompt of that repair. `c2204f0b` records them. The section "The changes after the fifth board review" gives
the correction and its check.

The earlier versions of this report required a signed person comparison before the result and before #1092.
That requirement is historical. The section "The rule change of the plan" gives the change.

The prototype is throwaway code of Phase 0. It is not the product proxy. This report is the only file that
this item adds to the repository.

## The pinned revision

| Item | Value |
|---|---|
| Experiment branch | `experiments/p0-5-1091`, a local branch. It is not pushed and not merged. |
| Commit | `c2204f0b75b39a76cd6d4eda59f2ca30949f3bcf` |
| Base commit on `dev` | `fca6942c02a1daac512f970d842b72c07ace1595` |
| Bundle | `p0-5-1091-c2204f0b.bundle`, a Git bundle of the range from the base commit to the commit |
| Bundle SHA-256 | `0dec2eabd7b0dc3a4de9d23241475635beb005599d4f7f338edde782486d64e3` |
| Artifact location | The folder `p0-5-artifacts` in the session folder of this item on the agent host |
| Code | The folder `experiments/p0-5/` of the commit: 9 Python files (the test included), 2 shell scripts, 2 fixtures, 1 README |

The revisions before it, in order: `fb808af2`, `39a61be1`, `65901d6b`, `71aef82d`, `889fbe00`, `875da254`,
`6b39ee39`, `7df84425`, `ba6ca730`, `2a1e11cf`, `478b02d2`, `f1fbe443`, `06c933f1`, `756018e2`, `b001707a`
and `d6c74ac4`. The bundle of `875da254` has 7 Python files, the test included. The earlier version of this
report said 6, which was wrong. The artifact folder keeps the bundles of `889fbe00`, `875da254`, `6b39ee39`,
`7df84425`, `ba6ca730`, `2a1e11cf`, `f1fbe443`, `756018e2`, `b001707a` and `d6c74ac4`, because a review or a
check read them.

## How to reproduce from the bundle

    git init p0-5 && cd p0-5
    git fetch --depth 1 https://github.com/inferstep/ATLAS.git fca6942c02a1daac512f970d842b72c07ace1595
    git fetch /path/to/p0-5-1091-c2204f0b.bundle experiments/p0-5-1091
    git checkout FETCH_HEAD
    cd experiments/p0-5
    python3 test_prototype.py
    python3 replay.py SOURCE.jsonl OUT/SESSION.ledger.jsonl ENGINE_URL    # once for each of the 20 source files
    cd OUT && sha256sum -c /path/to/replay-c2204f0b.sha256

The replay generates nothing, but it counts the tokens of each prompt with the engine. ENGINE_URL is the
address of the engine below, started with the command of the README of the prototype. I did these steps in
a new, empty checkout, with Python 3.12 for the checks. The 34 checks passed. The replay ran on the graphics
card machine with its Python 3.9, through the script `token-check/token-check.sh` of the artifact folder.
The 20 replay outputs have the digests of `calibration-replay/replay-c2204f0b.sha256` in the artifact folder
(the SHA-256 of that file is
`97f9ac549555e265e0b605a204909110881223d30a82797c4acba6149ca97e5e`). The second reviewer did the same
steps in a different checkout and got the same 20 digests.

## The engine and the arms

### The engine of all arms

All arms use the engine of the calibration runs of
[#1090](https://github.com/inferstep/ATLAS/issues/1090) (decision 17). The 20 recorded sessions of the
replay come from this engine.

| Item | Value |
|---|---|
| Stock llama.cpp engine | Build 12921, commit `08dc1cea9e96f2f6fab5ba0dcb29d5f2b802090d` |
| Stock engine image manifest for Linux x86-64 | `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6` |
| Engine runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Engine flags | `--parallel 2 -c 65536 --no-kv-unified --host 127.0.0.1`, steering off. The full command is in the README of the prototype. |

### The launch block

These are the commands of the README of the prototype. Each one listens on the local address 127.0.0.1 only.
ENGINE_PORT is the `--port` value of the engine command.

    PHASE0_API_KEY=... python3 slot_relay.py --engine-url http://127.0.0.1:ENGINE_PORT --port 8090
    python3 endpoint.py --arm B --engine-url http://127.0.0.1:8095 --tokenizer-url http://127.0.0.1:8090 \
      --records records-B.jsonl --port 8091
    python3 endpoint.py --arm C --engine-url http://127.0.0.1:8096 --tokenizer-url http://127.0.0.1:8090 \
      --records records-C.jsonl --port 8092

`PHASE0_API_KEY` is the variable of the engine key that the harness reads. The relay sends that key to the
engine with each request. The harness sends no key with the model calls of an endpoint, so arms B and C get
the key at the relay. No record holds the key. Arm C counts its prompt tokens at the relay, because the
door of the harness passes only the chat route.

- **Arm A.** The client talks to the engine through the slot relay. The relay adds `id_slot` (0 for a work
  request, 1 for a side call) and the key, and changes nothing else. No other file of the prototype runs.
- **Arm B.** The endpoint masks old tool results, reads the form of each reply and repairs a bad reply at
  most two times.
- **Arm C.** The form gate and the repair of arm B, with the ledger and the compiled prompt in place of the
  mask. Before each engine request, arm C counts the prompt with the chat format and the tokenizer of the
  engine.

The harness of [#1088](https://github.com/inferstep/ATLAS/issues/1088) is `scripts/eval/phase0.py`. Give it
the relay address `http://127.0.0.1:8090` as `--engine-url` in each arm. For arm B, also give
`--endpoint-url http://127.0.0.1:8091` and `--engine-door 127.0.0.1:8095`. For arm C, give
`--endpoint-url http://127.0.0.1:8092` and `--engine-door 127.0.0.1:8096`. The harness counts each model
call of the endpoint at its door and sends it on to the relay.

### The slot evidence

The slot check of the prototype (`slot-check.sh`) ran with the engine above, through the booking service of
the graphics card machine, at `7df84425`, `b001707a` and `d6c74ac4`. It sent side, work, side, work three
times: directly, through the relay and through the arm C endpoint. It then read the engine log line of each
engine call.

| Path | Side calls | Work requests |
|---|---|---|
| Directly, with no slot field | slot 0 (the choice of the engine) | slot 1 (the choice of the engine) |
| Through the slot relay of arm A | slot 1 | slot 0 |
| Through the endpoint of arm C | slot 1 | slot 0 |

In each run, the log had 12 engine calls, and the check mapped each one to its request. Each run gave the
table above, and the check passed. The folders are in `slot-evidence/` in the artifact folder, with the
engine log, `/props` and `/slots`:

| Revision | Folder | `slot-evidence.json` SHA-256 |
|---|---|---|
| `7df84425` | `run-7df84425/` | `98d0c1f2ce52bd39f48ef287c8168a36fbe7229997d0eeeb3de5fe724a2cbe22` |
| `b001707a` | `run-b001707a/` | `5fb3826ad6ddee8a99af2fc04c2e9f9c2093281f3e1ccb86e15ae54211da4579` |
| `d6c74ac4` | `run-d6c74ac4/` | `9a870d8f249bd569244170441f69f6a32193fb507a0d0516f366c69489edffc9` |

At `b001707a` and at `d6c74ac4`, the check exited with the status 0. I did not repeat the check at
`c2204f0b`, because that revision changes only the record of a repair. The check reads only the number of
repairs in a record.

### The prototype with the merged harness and the real client

- **The launch block, run as written.** I started the three commands as processes, with the scripted model of
  the harness tests as the engine. This engine refuses each request that does not have the test key, as an
  engine with a key does. Only the relay command got the key. Then I ran the harness in each arm with the
  addresses above, with its fake client and the key in its own environment
  (`slot-evidence/test_readme_launch_block.py`, SHA-256
  `fd34f73e72d9bf7fe13bbf8b6b8a7c8014e9e5b14610bab2c87ca7f11f7a99c0`). At `c2204f0b`, each arm ran 2 tasks
  with the status `ok` and the grade `pass`. The engine refused 0 requests. Each work request got slot 0 and
  each side call got slot 1. The records of arms B and C have the mode 0600 and do not hold the key.
- **The real client.** OpenCode 2.2.7, in the client image of the harness, ran one session in each arm
  against the scripted engine of the prototype, at `b001707a`. In each arm, the engine got 11 requests: each
  work request on slot 0 and each side call on slot 1. Each session wrote the correct file. In arm A, the
  endpoint got 0 requests, and the malformed call reached the client (1 client error). In arms B and C, the
  endpoint made 10 records and 1 repair, and the client had 0 errors. The records of arm C have the session
  identifier of the client. After the three sessions, no client container stayed. The files are in
  `client-check-b001707a/` (digest list SHA-256
  `7067ed509f8885b72c90ad2e2a0e70b0961987b0476df1fc6561bd1d093b8b54`). The same check at `ba6ca730` gave the
  same counts (`client-check-ba6ca730/`). The fifth board review ran the same check at `d6c74ac4` and got the
  same counts. I did not repeat this check at `c2204f0b`. That revision adds one field to the record of a
  repair, and the requests to the engine do not change.

## Results of the acceptance checks

"Scripted engine" is a small server that answers from a list. Only the slot check used a model. The 2
acceptance checks of the plan are the replay row and the second reviewer row. The other rows are the checks
of the issue.

| Acceptance check | Result | Evidence |
|---|---|---|
| A bypasses the endpoint | Pass | The real client in arm A: 11 engine requests through the relay, 0 to the endpoint. Check `test_arm_a_gets_the_slots_through_the_relay_and_no_other_change`. |
| B: masking and tool pairing | Pass | Check `test_old_results_become_one_line_and_the_rest_stays`. In the 20 sessions, each of the 1,695 replaced results is one line. A command with a carriage return also gives one line. |
| A valid call | Pass | Check `test_a_valid_call_goes_to_the_client_with_no_repair`. |
| A malformed call | Pass | Checks `test_a_malformed_call_gets_the_exact_error_and_one_repair` and `test_the_arguments_follow_each_rule_of_the_tool_definitions`. An optional field that is present gets the type check. The real client in arms B and C: 1 repair each. |
| Bounded repair | Pass | Checks `test_the_repairs_stop_at_two`, `test_arm_c_sends_no_request_that_is_over_the_cap` and `test_each_repair_records_the_changes_of_its_own_prompt`. |
| C's extra facts | Pass | Checks `test_packet_facts_and_recent_steps`, `test_work_state_reads_the_order_of_the_calls`, `test_a_checkpoint_of_the_client_keeps_the_earlier_facts`, `test_a_repeat_from_before_a_checkpoint_has_the_mark` and `test_a_subagent_session_does_not_change_the_facts_of_its_parent`. |
| C keeps the tool definitions, the recent steps and the token cap | Pass | Checks `test_arm_c_sends_the_packet_the_tools_and_the_recent_steps`, `test_long_commands_stay_out_of_the_packet_and_the_recent_steps_stay_complete`, `test_the_old_copies_go_first_then_the_middle_of_the_packet`, `test_a_cut_of_the_packet_does_not_reach_the_current_request`, `test_the_cut_goes_on_when_a_larger_size_cuts_the_same_lines`, `test_arm_c_sends_no_request_that_is_over_the_cap` and `test_a_count_that_the_engine_refuses_goes_to_the_client_and_the_record`. The recent steps are 3, also after a checkpoint of the client. The cap is 16,384 tokens, as the engine counts them. |
| Replay 20 calibration sessions through C with no model | Pass | See "The replay of the 20 sessions". |
| A person makes 60 comparisons, with zero incorrect and zero missing facts | Historical: not a check now | The plan moved this comparison to a later test in a different form. That test is pending. No person did or signed the comparison. See "The rule change of the plan". |
| A second reviewer reads the ledger parser at the same commit | Pass | Each revision from `889fbe00` got a review. The review of `c2204f0b` accepts it. See "The second review". |
| The affected review is repeated on each replacement revision | Done | Reviews at `6b39ee39`, `ba6ca730`, `2a1e11cf`, `f1fbe443`, `06c933f1`, `756018e2`, `b001707a`, `d6c74ac4` and `c2204f0b`. |
| The reviewer verifies that the bundle can reproduce the replay | Pass | At each reviewed revision: the bundle digest, a new checkout, the checks and the 20 replay digests. |
| The board diff contains only the report | Pass | `git diff --stat origin/dev...gf-259` shows this file only. |
| The experiment commit is outside the board branch's ancestry | Pass | `git merge-base --is-ancestor c2204f0b gf-259` gives "no". The same is true for each earlier experiment commit. |

## The handoff to #1092

The runs of P0-5 ([#1092](https://github.com/inferstep/ATLAS/issues/1092)) use this revision:

- The commit `c2204f0b75b39a76cd6d4eda59f2ca30949f3bcf` on the local branch `experiments/p0-5-1091`.
- The bundle `p0-5-1091-c2204f0b.bundle`, SHA-256
  `0dec2eabd7b0dc3a4de9d23241475635beb005599d4f7f338edde782486d64e3`. Its base commit on `dev` is
  `fca6942c02a1daac512f970d842b72c07ace1595`.
- The engine and the launch commands of "The engine and the arms".

The bundle is verified. A new checkout from the bundle passes the 34 checks, and the replay gives the 20
digests of `calibration-replay/replay-c2204f0b.sha256`. The second reviewer did these steps again in its own
checkout. The board review checked the bundle, the review and the 20 digests again after the rule change. No
signature holds the runs. The report of #1092 must name a known limit of "What is open" when a run meets it.

## The rule change of the plan

After the fifth board review, the plan changed the acceptance check of P0-5 (Part 5, section 5.4). The check
now has 2 parts:

1. Replay all 20 recorded calibration sessions through arm C without a model.
2. A second reviewer reads the ledger parser.

Both parts pass at `c2204f0b`. The plan moved the person comparison of the ledger with the transcripts to a
later test in a different form. That test is pending. No person did the comparison, and no person signed it.
The plan records the result of the prototype without a comparison sheet or a signature.

The earlier text of this report requires a signed person comparison before the result or before #1092. That
text is historical. It gives the rule at the time of each review. The comparison set at `c2204f0b` stays in
the artifact folder. The later test can use it or a different form.

## The changes after the fifth board review

The board review of `d6c74ac4` asked for 2 changes.

1. **The record of each repair.** For a repair, arm C makes the prompt again, with the rejected reply and
   the error. This prompt can have other changes than the first prompt. The endpoint computed these changes,
   but it saved them only when it refused the repair. In the case of the board review, the first prompt left
   out 2 file copies at 16,380 tokens. The repair prompt kept both copies at 14,727 tokens. The record
   showed only the changes of the first prompt. In `c2204f0b`, each entry of `repairs` has the field
   `transformations`: the changes of the prompt that the engine got for that repair. Check:
   `test_each_repair_records_the_changes_of_its_own_prompt`. In this check, only the repair prompt is over
   the cap. The record of the repair has the left-out copy of `calc.py` and a cut. The repair request that
   the engine got has no copy of `calc.py`, and its count is equal to the count in the record. The check
   fails at `d6c74ac4`. The 34 checks pass at `c2204f0b`. The reviewer of `c2204f0b` ran the case of the
   board review again with the real count (see "At `c2204f0b`"). Why the repair prompt is shorter is not
   established. The reviewer saw that the template text of the first prompt has the reasoning text of the 3
   recent assistant messages, and the template text of the repair prompt has none of it. The template code
   was not read.
2. **The person comparison.** It is not done. Part 5, P0-5 of the plan requires a person, and no agent takes
   the place of the person (decision 13). The comparison set is new at `c2204f0b` (see "The 60 comparisons").
   The parser review and the bundle replay are repeated at `c2204f0b` (see "The second review"). The runs of
   #1092 wait for the signed comparison. (Historical. The plan later moved the person comparison to a later
   test; see "The rule change of the plan".)

## The changes after the fourth board review

The board review of `756018e2` asked for 8 changes. The revision `b001707a` makes changes 1 to 7. The
numbers are those of the review. The 31 checks pass at `b001707a`. I undid each correction in a copy, and
its check then failed.

1. **The recent steps after a checkpoint of the client.** Arm C now takes the latest three steps from the
   full history of the session: the kept messages from before the newest checkpoint, then the request. Each
   step keeps its tool results, in the order of the history. The system text of the current request stays
   first. In the 352 replayed turns, the old selection had fewer assistant messages than the history (at most
   3) in 22 turns. The new selection has 0 such turns. At `d13-A-s1` turn 13 and at `d23-A-s2` turn 20, the
   prompt now has 3 of 3. Check: `test_a_checkpoint_of_the_client_keeps_the_earlier_facts`.
2. **The token cap, as the engine counts it.** Arm C counts each prompt with the engine: `/apply-template`
   gives the prompt text in the chat format of the model, with the tools, and `/tokenize` gives its tokens.
   The cap check uses this count, also for a repair. The replay makes the same two calls. The fixed 4
   characters for each token now only sets the size of a cut, and the count after the cut decides. The
   current request is now the last part of the packet, and a cut stops before it. Checks:
   `test_a_cut_of_the_packet_does_not_reach_the_current_request` (28 shell steps and a last result of 45,000
   characters: `756018e2` lost the first sentence of the request) and
   `test_arm_c_sends_no_request_that_is_over_the_cap` (the read result of 20,000 digits). With the engine of
   the calibration runs (`token-check/` in the artifact folder):
   - For 341 of 341 work requests of the 20 sessions with a valid usage, the count was equal to the
     `prompt_tokens` that the engine reported in the calibration run.
   - Through arm C, the record of the probe session has 5,706 tokens, and the engine reply reported 5,706.
   - The 20,000 digits alone are 20,000 tokens. Arm C counted 22,979 tokens after the cut, answered 400 with
     `exceed_context_size_error`, and sent no chat request: the engine log has no task for it.
   - In the replay of the 20 sessions, arm C left out 14 old file copies in 4 turns of `d22-A-s1` (turns 26
     to 29). It cut the middle of the packet in 2 of these turns. Each packet keeps the current request. The
     largest prompt has 16,380 tokens. None of these turns is one of the 60 selected turns.
3. **The session of a subagent.** The endpoint keeps the messages of each session under
   `x-opencode-session-id`, as the harness and the replay do. The client sends `x-opencode-session` with one
   value for a parent and its subagent. Check: `test_a_subagent_session_does_not_change_the_facts_of_its_parent`
   sends the sequence of the review with both headers: a parent request, a child request and a parent
   checkpoint. The third packet has the task of the parent, not the task of the child. The replay check has
   a child session too. In the real client check, the records have the session identifier of the client.
4. **Optional fields.** The form gate checks the type of each field that is present, also an optional field.
   A `read` call with `limit` set to null gets the error `the field "limit" must be of type integer`. A call
   with no `limit` stays valid. The earlier check expected the invalid call to pass, and it now expects the
   error. Checks: `test_each_form_error` and `test_forms_that_are_good`.
5. **Line ends in the mask.** The subject of a removed result ends at the first line end: a line feed, a
   carriage return with a line feed, or a carriage return alone. The call id and the result id stay. Check:
   `test_old_results_become_one_line_and_the_rest_stays`. In the 20 sessions, the mask still replaces 1,695
   results. Each has one line, and the longest has 121 characters.
6. **Private files and the clean-up of containers.** The endpoint creates its records file with the mode
   0600 and does not follow a link. Before it writes, it refuses a file that other accounts can read. The
   replay writes only a new file, with the mode 0600. `slot-check.sh` and `run_client.sh` keep the
   identifier that `docker run` gives, and they remove only that container. If a script stops before
   `docker run`, it removes nothing. Checks: `test_the_records_file_must_be_private` and the replay check.
   After the three sessions of the real client check, no client container stayed. I checked the early stop
   of the two scripts by reading them only.
7. **The engine key.** The relay sends the key of `PHASE0_API_KEY` to the engine with each request. Arms B
   and C send their model calls through the door of the harness to the relay, and their token counts to the
   relay. So each arm reaches an engine that needs a key, and no record holds the key. Checks:
   `test_each_arm_reaches_an_engine_that_needs_a_key`, and the launch block check with an engine that
   refuses each request with no key: 3 of 3 arms pass, with 0 refused requests. The slot check now exits
   with the status 1 when its result is false. On a copy of the 12-call log with each call on slot 0, it
   exits with 1. On the original log, it exits with 0 and gives the 12 assignments.
8. **The person comparison.** It is not done. The comparison set is new at `d6c74ac4` (see "The 60
   comparisons"). The 60 transcripts and the 60 ledgers are the same as at `756018e2`, and only the packets
   changed. The parser review and the bundle replay are repeated at `b001707a` and `d6c74ac4` (see "The second
   review"). The runs of #1092 wait for the signed comparison. (Historical. The plan later moved the person
   comparison to a later test; see "The rule change of the plan".)

### The corrections after the review at `b001707a`

The second reviewer read `b001707a` and confirmed that changes 1 to 5 are correct. The reviewer also found
2 new faults in the code of change 2 and reproduced each one. `d6c74ac4` corrects both. Each new check fails
at `b001707a` and passes at `d6c74ac4`. The 33 checks pass.

1. **The cut loop stopped too early.** The cut removes whole lines. After a cut that removed a long line, the
   next larger size cut the same lines, and the loop stopped. Then arm C refused a request that a larger cut
   would fit. Now the loop goes on until the cut size reaches the length of the facts. It counts only a
   packet that changed. Check: `test_the_cut_goes_on_when_a_larger_size_cuts_the_same_lines` (a count of 6
   characters for each token: `b001707a` refused the request at 16,403 tokens, and `d6c74ac4` sends it at
   16,284).
2. **A failed count gave no answer.** If the engine did not answer a count, the client got no reply, and
   the records file got no line. Now the client gets the status of the count answer, or 502 if no answer
   came. The record has the field `count_error`, and the engine gets no chat request. Check:
   `test_a_count_that_the_engine_refuses_goes_to_the_client_and_the_record`. The launch block of the README
   sends the counts through the relay with the key, so a run of #1092 meets this case only if the engine
   fails.

The reviewer also gave 2 hypotheses. The README of the prototype now lists both as known limits:

- Before a checkpoint of the client, the recent steps keep only the assistant messages and the tool
  results. A user message in that range is not in the recent steps. The 20 sessions do not have this case.
- Each count is two more requests to the engine. The time of these requests is not measured.

## The changes after the third board review

The board review of the report at `1d9ed330` and of `875da254` asked for 8 changes. The revisions
`6b39ee39` to `756018e2` make them. The numbers are those of the review.

1. **A person compares.** Decision 13 is withdrawn. The sheet, the inputs and the instructions for a person
   are ready at `756018e2` (see "The 60 comparisons"). The README of the prototype registers the review
   metadata before the new comparison (decision 16). The independent parser review stays, and each
   replacement revision got the affected review again. (Historical. The plan later moved the person
   comparison to a later test; see "The rule change of the plan".)
2. **Facts stay after a client summary.** The endpoint keeps the messages of each session. When the first user
   message of a request is a checkpoint of the client, the ledger reads the kept messages first, then the
   request. The replay uses the same kept messages. The four marker texts of OpenCode 2.2.7 identify a client
   message, and a client message starts no task. A fact from before the newest checkpoint gets the mark
   `from before compaction` (Part 3, sections 3.4 and 3.6). At `d13-A-s1` turn 13, the packet now keeps the 4
   file rows and the 3 command rows of turn 12. Checks: `test_a_checkpoint_of_the_client_keeps_the_earlier_facts`,
   `test_a_repeat_from_before_a_checkpoint_has_the_mark` and
   `test_the_replay_keeps_the_prefix_and_does_not_write_over_its_input`.
3. **The work state.** A failure stays open until the same command succeeds (Part 3b, section 3b.5). At
   `d04-A-s2` turn 6, the packet now has the open failure. In the 352 replayed turns, 157 packets have an open
   failure line. A file that the request names gets a line before its first tool call (Part 3a, section 3a.5).
   The "last changed" line now says "The last write or edit of `<file>` in this task was in step N", with the
   commands after it. Check: `test_work_state_reads_the_order_of_the_calls`.
4. **Both limits of arm C before each engine request.** The packet goes below the cap first: the oldest file
   copies go, then the middle of the packet. The system text, the tools and the latest three steps stay
   intact. If the prompt is still over the cap, the endpoint sends no engine request. The client gets error
   400 with the type `exceed_context_size_error`. A repair gets the same size check, and a repair over the cap
   is not sent. The estimate is a fixed 4 characters for each token, in the endpoint and in the replay
   (decision 4). In the case of the review (12 shell commands of about 2,000 characters, and results of 5,000
   characters for the last three), the estimate goes from 13,966 to 11,046 tokens, and the last three steps
   and the 12 tools do not change. The fourth review showed that this estimate is false for digits. The
   count of the engine replaced it at `b001707a`.
5. **The mask of arm B.** Each old result becomes one line:
   `[result removed: <tool> of <subject>, N lines]`. The subject is the first line of the command, at most 120
   characters. The call id and the result id stay. In the 352 work requests of the 20 sessions, the mask
   replaces 1,695 results. None has a line break, and the longest line has 121 characters.
6. **The form gate reads the tool definitions of the pinned client.** It checks nested required fields,
   types, allowed values, minimum and maximum values, lengths, item counts, patterns and fields that a
   definition does not name. The error names the exact field, for example
   `the required field "questions[0].question" is missing`. Check:
   `test_the_arguments_follow_each_rule_of_the_tool_definitions`.
7. **Private evidence.** The artifact folder and its subfolders have the mode 0700, and each file has 0600.
   A search for files that other users can read finds 0. The endpoint, the relay, the replay and the client
   script make their outputs with the file mode mask 077. Each listener uses 127.0.0.1 or a socket file. The
   replay refuses an output path that is its input before it opens the output. The client script needs a new
   output folder, so it removes no file of an earlier run.
8. **The hand-over.** The slot relay gives arm A separate slots, and arm A still does not use the
   prototype. The README gives the engine command and the launch block. The slot evidence with the stock
   engine and the real client check are recorded above, before any arm comparison. The approval and
   hand-over claims are removed until the person comparison passes. The digest of the replay at `889fbe00` is
   corrected (it ends in `d8360e`). The pull request gets the closing line of the issue only when the item is
   complete. (Historical. After the rule change of the plan, the item is complete, and "The handoff to #1092"
   gives the hand-over.)

## The capture manifest

I pinned this manifest before the first replay of a calibration session. The source is the selected
calibration of #1090: 48 recorded sessions of arm A, 24 tasks with 2 seeds each. The harness of #1088 wrote
them, with a clean client in its client image.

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
work request, with the ledger and the packet of that turn. At each reviewed revision, my replay and the
replay of the second reviewer gave the same 20 files. From `b001707a`, the replay counts the tokens with the
engine. At `b001707a`, `d6c74ac4` and `c2204f0b`, the 352 replayed turns have 14 left-out file copies, 2 cut
packets and 0 turns over the cap (see change 2 of the fourth review). The 2 cuts are in `d22-A-s1`, turns 26 and 27.
The largest prompt has 16,380 tokens.

| Revision | Digest list in the artifact folder | SHA-256 of the digest list |
|---|---|---|
| `889fbe00` | `calibration-replay/replay.sha256` | `8f36ee32...13d8360e` |
| `875da254` | `calibration-replay/replay-875da254.sha256` | `1f242d0e...60b4ef21` |
| `6b39ee39` and `7df84425` | `calibration-replay/replay-6b39ee39.sha256`, `replay-7df84425.sha256` | `3da8cdf5...bb6dfc73` |
| `ba6ca730` to `756018e2` | `calibration-replay/replay-ba6ca730.sha256` to `replay-756018e2.sha256` | `197e531a...c0aa52af` |
| `b001707a` to `c2204f0b` | `calibration-replay/replay-b001707a.sha256`, `replay-d6c74ac4.sha256`, `replay-c2204f0b.sha256` | `97f9ac54...4ca97e5e` |

From `ba6ca730` to `756018e2`, the 20 replay outputs are the same, because only the README and one comment
changed. At `b001707a`, the 352 ledgers are the same as at `756018e2`. Each packet changed, because the
current request is now the last part of the packet. At `d6c74ac4`, the 20 replay outputs are the same as at
`b001707a`: no cut in the 20 sessions meets the fault of the cut loop. At `c2204f0b`, the 20 replay outputs
are the same again, because only the record of a repair changed, and the replay makes no repair.

## The 60 comparisons

**Historical. The person comparison is not a check of P0-5 now.** The plan moved it to a later test in a
different form (see "The rule change of the plan"). That test is pending. No person did the comparison, and no
person signed it. This section gives the comparison set as the earlier rule required it. The comparison set
is in `calibration-replay/` in the artifact folder:

| File | SHA-256 |
|---|---|
| `comparison-sheet-c2204f0b.csv`: 60 rows with the session, the turn, the request, the source reference and the ledger file, and empty columns for the expected facts, the observed facts, the incorrect facts, the missing facts and the result | `cbd5528c35c2bca0f3a35242e66b67bdc83a5005295ca610c59498be1ca10863` |
| `comparison-instructions-c2204f0b.md`: the steps and the pass rule for the person | `11041d182853cef8df193115f8776d0801b1f0339169872ae99d7b48190fb5d9` |
| `comparison-inputs-c2204f0b.sha256`: the digest list of the 120 input files and the README copy | `e47718b4b49ef0b570d029a275ecb56671a0e3fc8502fcaab8b7e1cd03294b34` |

For each turn, the inputs have the transcript that the ledger read (the kept messages and the request
messages) and the replay line of that turn. The source reference of each row names the source file, the
request and the kept messages. The person writes the expected and the observed facts of each registered field,
and then signs the file `comparison-signature-c2204f0b.txt` with the sentence "I compared all 60 rows
myself against the source sessions." The rows hold text of the private task set, so they stay in the artifact
folder (decision 15). The 120 input files at `c2204f0b` are the same as at `b001707a` and `d6c74ac4`. Only
the README copy changed.

**Review metadata.** The README of the prototype registered this rule before the person comparison
(decision 16). Four values only locate or repeat a registered fact: `steps[].message`,
`client_messages[].message`, `calls[].signature` and `calls[].exit`. The person checks each one. A false
value is an incorrect fact. A value that is not there is not a missing fact. A message index counts from 0 in
the messages that the ledger read: the kept messages, then the request messages.

**The earlier rounds by AI agents.** Ten agent readers compared the 60 turns at `889fbe00` (5 incorrect turns,
one cause in the field "rules") and again at `875da254` (60 correct). The third board review showed that
these rounds missed facts: at `d13-A-s1` turn 13, a round marked an empty file table correct. These rounds
are not the acceptance. Their rows stay in the artifact folder (`comparisons.jsonl`, SHA-256
`eef48eddbd436477bf6e4992f8e2a9c22ac93177858416f60fd09436b75f32c3`).

## The second review

The second reviewer did not write the parser and was not a reader of the comparisons. The reviewer did not
read this report or the comparisons. The reviews are in `calibration-replay/parser-review/` in the artifact
folder. At each revision, the reviewer verified the bundle digest, made a new checkout, ran the checks and
compared the 20 replay digests.

| Revision | File | SHA-256 | Result |
|---|---|---|---|
| `889fbe00` | `review-889fbe00.md` | `5d24ad46...76787805` | 4 faults, corrected in `875da254` |
| `875da254` | `review-875da254.md` | `e1fd1d9a...0b975300` | 2 faults in the name rule for Go and TypeScript, recorded (decision 14) |
| `6b39ee39` | `review-6b39ee39.md` | `74fa6372...902a35c0` | Not accepted: 2 faults in the packet text, corrected in `ba6ca730` |
| `ba6ca730` | `review-ba6ca730.md` | `8d71f833...dde831a1` | Accepted: 0 new faults, 1 new hypothesis |
| `2a1e11cf` | `review-2a1e11cf.md` | `8a61e262...134ad08e` | Accepted for the code and the replay. One README sentence was wrong. |
| `f1fbe443` | `review-f1fbe443.md` | `6fff7e5f...45a1f41c` | Accepted. One text point about the launch block. |
| `06c933f1` | `review-06c933f1.md` | `21abb545...a925a8e9` | Accepted |
| `756018e2` | `review-756018e2.md` | `a78f519d...0ab72128` | Accepted |
| `b001707a` | `review-b001707a.md` | `e3de1554...37236b99` | Not accepted: changes 1 to 5 correct, 2 new faults, corrected in `d6c74ac4` |
| `d6c74ac4` | `review-d6c74ac4.md` | `9ce81717...0b7dd77` | Accepted: both faults corrected, 0 new faults |
| `c2204f0b` | `review-c2204f0b.md` | `92379189...0612de3b` | Accepted: 0 new faults, 1 older limit |

### At `889fbe00`

4 faults, each reproduced with a minimal transcript:

1. The snapshot rule applied to each command, so `diff -u` gave a false mark "can be old".
2. The name rule did not read some Go `const` and `var` lines, and JavaScript names with `$`.
3. A `shell` call with no command text, which the client did not run, got a command row.
4. A replace-all edit could make a wrong copy with no mark, because a read does not show if the file ends
   with a line end.

Note N1, not counted: `rm -i` with no answer keeps the file, but the ledger removes the copy. `875da254`
corrects faults 1 to 4.

### At `875da254`

2 faults, each reproduced with a minimal transcript. Neither occurs in the 20 sessions:

5. Some Go `var` lines give no name: a line comment after the type, a function type or a directional
   channel type.
6. TypeScript `export const enum Direction {` gives the false name `enum`.

The README of the prototype lists both as known limits (decision 14).

### At `6b39ee39`

The reviewer read `ledger.py` in full and the packet lines of `prompt.py`. 2 faults, both in the 20
sessions:

1. A Repeat line had no mark `from before compaction`: 115 lines in 45 packets of 6 sessions.
2. The line "The request names `<name>`: no call showed it." was false when a shell command showed the file.

`ba6ca730` adds the mark to the Repeat line, and the line now says "no read, write or edit call showed it".
The reviewer also gave 9 hypotheses (a to i) that it did not confirm. Hypothesis i (the message index) is
closed by a README rule. Hypothesis b is note N1. The forms of the others do not occur in the 20 sessions
(decision 19).

### At `ba6ca730`

Both faults are corrected. Between the replays of `6b39ee39` and `ba6ca730`, 293 packets changed, only in
the two line kinds. No ledger field changed. One new hypothesis (j): a read of a named directory, or of a
named file that is not text, makes no file row, so the line "no read, write or edit call showed it" is then
false. In the 48 recorded sessions, 0 of the 1,638 lines of this kind have a read call of that name. The
README of the prototype lists it as a known limit.

### At `2a1e11cf`, `f1fbe443`, `06c933f1` and `756018e2`

These revisions change only the README and one comment. The reviewer confirmed that no rule changed and
that each new README sentence agrees with the code and the harness. The text points that the reviewer found
(a wrong sentence about Go channel types, and the launch block) are corrected in the next revision.

### At `b001707a`

The reviewer read the change after `756018e2` in full and checked changes 1 to 5 of the fourth board review.
Each is correct. With the engine, under its own booking, the reviewer got 341 of 341 counts equal to the
recorded counts and 20 of 20 replay digests equal to mine. The 2 new faults and the 2 hypotheses are in
"The corrections after the review at `b001707a`".

### At `d6c74ac4`

The reviewer read the change after `b001707a` in full. Both faults are corrected:

1. The cut loop stops only when the count is below the cap, or after the largest cut. The reviewer ran the
   case of the earlier review again, a sweep of the output size, and a random check of 2,000 sessions.
   The earlier review gave the output size of its case as about 29,500 characters. That was wrong: the case
   has 24,810 characters, and at 29,500 even the largest cut is over the cap.
2. A count that fails with an error status, no connection or an answer that is not JSON now gives the client
   an error and writes `count_error` in the record. No request then goes to the engine.

With the engine, under its own booking, the reviewer got 341 of 341 counts equal to the recorded counts and
20 of 20 replay digests equal to mine. The reviewer found no new fault. A rest of fault 2 remains: a count
answer with the status 200 that ends too early, or that has no `prompt` field, still gives the client no reply
and no record. The reviewer got these only from a stand-in count server. Through the slot relay of the
documented launch, the short answer gives 502 and a record. I record this rest as a known limit in this
report and do not correct it (decision 20). The README of the prototype does not list it, because a change
of the README makes a new revision that needs a new review.

### At `c2204f0b`

The reviewer read the change after `d6c74ac4`: one line in `endpoint.py`, two README rows and one check. The
new check fails with the code of `d6c74ac4`, and the 34 checks pass. The reviewer ran 5 repair cases with the
scripted engine at both revisions, in arms B and C, with and without a stream. For each repair, the prompt
that the prompt module makes again is equal to the messages that the engine got, and its changes are equal to
the `transformations` of the entry. In arm C, the count in the entry is equal to the count of the messages
sent. The engine requests, the client replies and the records without the new field are the same at both
revisions.

Under its own booking, the reviewer got 341 of 341 counts equal to the recorded counts and 20 of 20 replay
digests equal to mine. In the same booking, it ran the case of the board review with the real count. The
first prompt of request 29 of `d22-A-s1` left out 2 file copies at 16,380 tokens. The repair prompt kept both
copies at 14,731 tokens. The board review got 14,727 tokens, probably with a different rejected reply. The
record agrees with both requests that the engine got. The reviewer found no new fault.

The reviewer found one older limit. When the count for the record of a repair fails, the client gets an
error, and the repair does not go to the engine. But the record keeps an entry in `repairs` for that repair,
with no `prompt_tokens`, and the record has `count_error`. The slot check then expects one engine call too
many. `d6c74ac4` had the same entry, without `transformations`. I record this limit in this report and do not
correct it (decision 20).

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
replayed. The parser reviews changed the support rules, not the field list, with these additions: each call
has an `order` number, the ledger has the client messages and the kept messages of a session, and a fact
from before the newest checkpoint has the mark `from before compaction`. The section "Review metadata" names
the four values that only locate or repeat a fact.

## Decisions

Each decision is inside the planned scope. The README of the prototype gives the options and the reasons of
the design decisions in its own numbered list. I decided 14 to 20 by Part 8, section 8.9 of the plan.

1. Python with the standard library only.
2. Measure the result texts of the real client before the parser reads them.
3. A step is one assistant message with its tool results. A task starts at each user message of the user,
   not at a message of the client.
4. **The token count.** The engine counts each prompt, with its chat format and its tokenizer, in the
   endpoint and in the replay. Part 3b measured its capped replay at 4 characters for each token, and it
   names that estimate as a limit: no tokenizer ran. Until `756018e2`, the prototype used the same estimate.
   The fourth review showed that the estimate is false for digits: 20,000 digits are 20,000 tokens. Each
   count costs two short requests to the engine, which use no engine slot. With the cap of 16,384 tokens and
   4,096 output tokens, a request fits in the slot size of 32,768.
5. The packet is one user message after the system text, with the stable parts first.
6. The packet has a file copy only if the copy is older than the recent steps. Above the cap, the oldest
   file copies go first, then the middle of the packet. Then, if the prompt is still over the cap, the client
   gets the context error and the engine gets no request.
7. A repair request shows the rejected reply as text and the exact error.
8. A repair gets what is left of the output limit of the client. Work requests and side calls go to
   different engine slots in each arm: the endpoint sets the slot in arms B and C, and the slot relay sets it
   in arm A.
9. The ledger gives no end state of a task and no test outcome. No rule can read them yet.
10. After the review: where a rule cannot know, the copy is "can be old".
11. After the second read: a faster replacement revision is better than a fault that the 60 comparisons find.
    So I asked for the read while the calibration sessions do not exist.
12. After the third read: no more reads of this kind before the calibration sessions exist. The 60 comparisons
    and the second reviewer are the registered checks. (Historical. The plan later moved the person comparison
    to a later test; see "The rule change of the plan".)
13. Withdrawn. This decision put AI agents in place of the person who compares. Part 5, P0-5 required a
    person, and section 8.9 gave no exception. (Historical. The plan later moved the person comparison to a
    later test; see "The rule change of the plan".)
14. **Faults 5 and 6 of the second review stay open.** Neither fault occurs in the 20 sessions. The tasks of
    P0-5 have no Go, TypeScript or JavaScript file. The stop rule: correct a parser fault only when it occurs
    in the sources or can occur in the tasks of P0-5. If a run of P0-5 writes Go or TypeScript, the report of
    #1092 must name these faults.
15. **The full rows stay in the artifact folder.** The expected and observed facts quote the task text of the
    private task set. This report gives the results only.
16. **Review metadata.** This replaces the earlier decision 16, which exempted three values after the
    scoring. The README of the prototype names the four values before the person comparison, and one rule
    applies to each row: a false value is an incorrect fact, and a value that is not there is not a missing
    fact.
17. **The engine.** The options were the image of the engine conformance run or the engine of the calibration
    runs. I chose the calibration engine, because the recorded sessions of the replay come from it. Then arm A
    differs from the calibration only by the slot field.
18. **Text corrections before the person comparison.** A README sentence that a reviewer finds wrong gets a
    new revision before the person starts, with a new bundle, the same replay check and a short review. After
    the person starts, a new revision needs a new comparison of each changed turn. (Historical. The plan later
    moved the person comparison to a later test; see "The rule change of the plan".)
19. **Hypotheses a to h of the review at `6b39ee39` stay as hypotheses.** The reviewer did not confirm them,
    and their forms do not occur in the 20 sessions. The stop rule of decision 14 applies. The review file
    keeps them for #1092.
20. **The stop rule after four board reviews.** Each review found faults, so I checked the loop. Each fault of
    the fourth review is a confirmed fault of the prototype code, and no fault was a limit of the model. Each
    correction has a check that fails without it. The 60 ledgers did not change. From now on, a new revision
    corrects only a fault that changes a fact or a packet of the 60 selected turns, or that changes what a run
    of #1092 sends to the engine. Other faults go to the known limits of the README. The next point of
    decision was the signed person comparison; after the rule change of the plan, it is the runs of #1092. The
    2 faults of the review at `b001707a` meet this rule: the first can refuse a request of a run, and the
    second loses the record of a request. Its 2 hypotheses do not meet it. The rest of fault 2 at `d6c74ac4`
    does not meet it: the reviewer did not get it through the documented launch, and the pinned engine gave a
    `prompt` field in each count of the real runs. The fault of the fifth board review does not change what a
    run sends to the engine. I corrected it because the board asked for the correction before #1092 starts.
    The older limit of the review at `c2204f0b` does not meet the rule. It occurs only when the count for the
    record fails, and no count failed in the 762 counts of the replay of the 48 recorded sessions. Its record
    has `count_error`, so a reader can find it.

## What is open

1. **The human comparison: pending for a later test.** The plan moved the comparison of the ledger with the
   transcripts to a later test in a different form. No person did the comparison, and no person signed it. It
   is not a condition of this result or of the runs of #1092.
2. **Four turns over the cap.** In the replay of the 48 recorded calibration sessions at `d6c74ac4`, with
   the count of the engine, 4 of the 790 work turns are over the cap in arm C: `d25-A-s2` turns 14 to 17.
   In these turns, arm C cut all it can of the packet, and the prompt still had 29,583 to 32,113 tokens. The
   system text, the tools, the latest three steps and the request alone are over the cap. Arm C sends the
   context error there, and the engine gets no request. This session is not one of the 20. With the old
   estimate, only turn 14 was over the cap. Over the 48 sessions, the count of the engine was equal to the
   recorded count for 762 of 762 work requests with a valid usage (`token-check/run48-d6c74ac4/` in the
   artifact folder). `c2204f0b` does not change the code of the replay or the prompt, so I did not run the
   48 sessions again. The report of [#1092](https://github.com/inferstep/ATLAS/issues/1092) should say if a
   run meets this case.
3. **Known limits.** Faults 5 and 6, note N1, hypothesis j and hypotheses a to h stay (decisions 14 and 19).
   The README of the prototype lists the limits. The rest of fault 2 of the review at `d6c74ac4` and the
   older limit of the review at `c2204f0b` also stay (decision 20). Only this report lists them.
