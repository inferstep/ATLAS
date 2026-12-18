# Registration of the second round of the Level 1 check

Registered on 2026-12-17, before the first run. This page holds no result.
The [result page](level-1-second-round-results.md) gives the result of this round.
Changed on 2026-12-17 at 06:02 UTC, before the first scored run: [the amendment](#amendment-before-the-first-scored-run) names the commit and the machine, and it corrects one validity check.
[Issue #1143](https://github.com/inferstep/ATLAS/issues/1143). Part 5, sections 5.5 and 5.8, and Part 8, section 8.2 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the development split, does the ATLAS endpoint at Level 1 deliver fewer tasks than the bare engine?
This is line 5 of Gate G2 (Part 8, section 8.2). The [first registration](level-1-check.md) asked the same question. It also defines Level 1.

## Why there is a second round

| Test | Tasks | Delivered by the endpoint | Delivered by the bare engine | p | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| [First round](level-1-check-results.md) | 24 | 38 of 72 | 44 of 72 | 7/128 | BELOW |
| [Masking test](level-1-masking-check-results.md) on the lost tasks, masking on | 8 | 37 of 72 | 42 of 72 | 3/16 | NOT SHOWN |

The masking test asked if masking causes the loss. With masking off, the endpoint also delivered 37 of 72 runs. So masking stays on.
The test used only the 8 tasks that the endpoint lost, so it cannot decide line 5. Its registration asks for this round on all 24 tasks.

No cause of the loss is established. A small true loss and chance in the first round are both possible. The stored records cannot separate the two.

## Arms

The arms are those of the [first registration](level-1-check.md#arms): **arm A** is the bare engine, and **arm B** is the endpoint.
Arm B uses the switch positions of `services/proxy/cmd/atlas-endpoint/main.go` at the commit of the round:

| Switch | Position |
| --- | --- |
| `FormChecks` | on |
| `Masking` | on |
| `AgentSlot` | on |
| `LoopChecks` | off |
| `ReasoningLoops` | off |
| Candidate step (`ATLAS_CANDIDATES`) | off |

The command of this page sets `ATLAS_CANDIDATES=false`, because the endpoint reads this switch from its environment. The other positions are in the code.
A switch can change only by a dated amendment on this page before the first scored run.

### Differences from the first round

| Difference | First round | This round | Reason |
| --- | --- | --- | --- |
| Seeds | Three | Six | Three seeds miss a true loss more often. See [power](#power). |
| `ATLAS_PARALLEL_SLOTS` of the endpoint | Not set, so the endpoint used 1 | 2 | The engine had two slots in the first round also. `docker-compose.yml` now gives 2. |
| Endpoint commit | `129674e17fa5586328253e2d492fc9074db1fa02` | A newer commit of `dev` | The result must apply to the current endpoint. |
| Place of the runs | The development server | One machine, possibly rented | Other tests use the card of the development server. |

**The slot setting changes the engine requests of arm B.** In the first round, a title request named slot 0. An agent request named no slot.
With the value 2, each agent request names slot 0 and a title request names slot 1. The [agent slot choice](agent-slot-choice.md) measured this position.

**Changes of the endpoint.** These changes of `services/proxy` were merged after the commit of the first round. Changes of tests or documents only are not in the table.

| Change | What it does | Can it change a request or a reply of arm B? |
| --- | --- | --- |
| [#1596](https://github.com/inferstep/ATLAS/pull/1596) | A complete reply stays complete in the log and in the saved turn when the client closes directly after it. | No. It changes only the recorded outcome. |
| [#1604](https://github.com/inferstep/ATLAS/pull/1604) | Deletes the silent reply check. | No. The switch of this check was off. |
| [#1615](https://github.com/inferstep/ATLAS/pull/1615) | Deletes the reasoning loop check. | No. The switch was off. |
| [#1625](https://github.com/inferstep/ATLAS/pull/1625) | Adds a comment and a test for the returned reasoning text. | No. |
| [#1627](https://github.com/inferstep/ATLAS/pull/1627) | Adds a log line for each request of the candidate step. | No. The candidate step is off. |
| [#1639](https://github.com/inferstep/ATLAS/pull/1639) | Restores the reasoning loop check, with no repair after a cut. | No. The switch is off. |

This table ends at commit `e6d3a193a9285d0b811d5bf2e5b1c15b9ab47f3c`. If the commit of the round contains a later change of the code in `services/proxy`,
a dated amendment adds its row before the first scored run.

## Rule

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` says so: its status is `ok` and its grade is `pass`.

1. For each of the 24 tasks, take the delivered runs of arm B minus the delivered runs of arm A, over the six seeds.
2. Do the paired sign-change test on the 24 differences, one-sided, for arm B below arm A (Part 5, section 5.5).
   The probability p is the part of all sign assignments whose loss of arm B is at least as large as the observed loss.
3. The limit is 0.10.

Only the runs of this round decide. The runs with the seeds 20 to 22 and 26 to 34 are not added.
This follows the rule for a repair round: the gate uses only the runs of the new round (Part 5, section 5.5).

| Outcome | Condition | Line 5 of Gate G2 | Next step |
| --- | --- | --- | --- |
| BELOW | The round is complete, and p is 0.10 or less | Not met | One new work item searches the cause in the records of both rounds, by [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md). There is no third round without new evidence. |
| NOT BELOW | The round is complete, and p is above 0.10 | Met | The result goes to the Gate G2 report ([issue #1177](https://github.com/inferstep/ATLAS/issues/1177)), together with the BELOW of the first round. |
| No result | The cap stops the round, a run is missing, or a [validity check](#validity-checks) fails | Stays open | A new round needs a new registration. |

**New evidence** is a confirmed defect with its repair. A wish for another draw is not new evidence.

**Limits of the rule.**

- NOT BELOW does not prove that the two arms are equal.
- This is the second look at one question. Two looks make a wrong pass more probable than one look. A wrong pass is NOT BELOW when the endpoint has a true loss.

### Power

The table gives the share of simulated rounds with the outcome BELOW. It is an estimate, not a measurement.

| True loss of arm B, in percentage points | Three seeds | Six seeds |
| ---: | ---: | ---: |
| 0 | 0.07 | 0.08 |
| 5 | 0.22 | 0.34 |
| 8 | 0.37 | 0.58 |
| 10 | 0.48 | 0.73 |

The first round had a loss of 8.3 points. With six seeds, the rule still misses a true loss of 8 points in about 4 of 10 rounds.

The simulation made 20,000 rounds for each value, with `sign_test` of `scripts/eval/phase0_compare.py`. Its assumptions are:

- There are 24 tasks, and the runs of a task are independent.
- The rate of arm A for a task is (d + 0.5) / 4. The number d is its delivered runs of three in the first round. This moves each rate a little to the middle.
- The loss of a task is proportional to rate × (1 − rate). So it is larger on tasks of medium difficulty.

## Fixed settings

The settings are those of the [first registration](level-1-check.md#fixed-settings), the same in both arms. Compare these values before the first run of each booking or rental:

| Input | Value |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`, all 24 tasks. SHA-256 of `suite.json`: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Model | File `gemma-4-12b-it-Q4_K_M.gguf`, 7,121,861,440 bytes. SHA-256: `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine | Image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens |
| Short task | 9 model calls and 75,000 tokens |
| Medium task | 16 model calls and 155,000 tokens |
| Long task | 30 model calls and 340,000 tokens |

A newer version of the suite has 12 more tasks. This round does not use them, because it repeats the question of the first round on the same 24 tasks.

**Commit.** The harness and the endpoint use one commit of `dev` that contains this page.

**Machine.** Both arms run on one machine. A dated amendment on this page names it before the first scored run.
On a rented machine, the hidden tests never go to the machine. The rules for [the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) then apply.

## Seeds and run order

The seeds are 50 to 55. The round has 24 tasks, six seeds and two arms, thus 288 runs.

| Seeds | Use |
| --- | --- |
| 20 to 34 | Used by earlier rounds |
| 35 to 37 | Reserved for [experiment V1](candidate-path-v1.md) |
| 38 to 40 | Reserved for the count on the 12 new tasks |
| 44 to 49 | Reserved for the [reasoning loop check](reasoning-loop-check-second-round.md) |
| 99 | Preflight, with no score |

On 2026-12-17, a scan read 203 `runs.jsonl` files on the development server. No file had a run with one of the seeds 50 to 55.

Run seed 50 for all tasks in the order of the task identifier, then seed 51, and continue in rising order to seed 55.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 50, 52, 54 | A, B |
| 51, 53, 55 | B, A |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Amendment before the first scored run

Added on 2026-12-17 at 06:02 UTC. No scored run of this round exists at this time.
It changes no limit, seed, run order, setting, outcome, fault rule or cap.

**Commit.** The harness and the endpoint use the commit `1db62c47f503fa6c0e9ccf269f3c144f95c42aff` of `dev`.
No later commit of `dev` changes the code of `services/proxy`, so the [table of the changes](#differences-from-the-first-round) is complete.
The commit does not change after this amendment.

**Validity check.** One sentence about the saved turns of arm B in [Validity checks](#validity-checks) has a new text. The sentence after it stays.

- Old text: "A run that a second fault stopped before its first reply can have no saved turn."
- New text: "A run of arm B that ended before its first reply and counts as not delivered by the fault rules can have no saved turn that the check finds."
- Reason: the check finds a saved turn by the request identifier in the stored reply.
  When the engine is not available, the endpoint makes a 502 reply itself, and this reply has no request identifier.
  The fault rules can count such a run as not delivered. With the old text, that one run could give No result.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66359007, host id 120071, machine id 21018 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.219 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 05:47 UTC.
  Both replies are equal to those of the development server.
- The preflight pair ran on this machine. Each of the 3 engine requests of arm B with tools names slot 0.
  In both arms, the client ended after three replies that each used all 4,096 output tokens. This is a result of the model and not a fault.
- The times of this round are descriptive. Do not compare them with times of the development server.
- A booking on this machine is one start of the booking script with 120 minutes. The stop signal comes at the end of these minutes.
  The time of each booking counts against the GPU cap of 24 hours.
- If the machine is lost after the first scored run, the round does not continue on a different machine before a new dated amendment.

**The hidden tests stay on the development server.** The rules for
[the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply:

- The machine gets the 24 tasks with no hidden test and no reference solution. The fields that give a part of an answer are empty.
- The check file on the machine tests nothing. At each point where the harness grades, it packs the work folder into the private record.
- The SHA-256 of `suite.json` on the machine is `e4e2f4656ab3d6b5a56ef6a1595ece6dcbbb664b4dd254f4de9807288908c1b2`.
- After the last run, the development server opens each packed folder and runs the hidden tests on its processor.
  It uses the registered suite, the grader image and the grading functions of the harness.
- The [validity checks](#validity-checks) and the [calculation](#calculation) read the rows that the development server graded.
  These rows have the SHA-256 of the registered suite.
- No key, token or secret of the project goes to the machine. The endpoint keys are made there.
  The data is deleted before the machine is destroyed, after a checked copy of the records is on the development server.

Before this amendment, this method graded the 144 stored work folders of the first round again. Each field that the grading writes was equal to the stored one.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`, and the amendment that names the machine is published.
2. The private round record holds the commit, the Go version, the SHA-256 of the endpoint program, the switch positions and the value of `ATLAS_PARALLEL_SLOTS`.
   For each booking or rental, it also holds the SHA-256 of the model file, the digest of the engine image and the start command of the engine.
3. A new scan of the `runs.jsonl` files on the development server finds none of the seeds 50 to 55. The private round record holds its result.
4. One preflight pair with the seed 99 and no score ran. Its folder and its endpoint `HOME` are not those of the round.
5. In the preflight pair, each engine request of arm B with tools names slot 0.

## Faults, GPU cap and result

- **Faults.** The [fault rules of the first registration](level-1-check.md#faults-gpu-cap-and-result) apply,
  with the rule for a **client exit** of the [masking test](level-1-masking-check.md#faults-gpu-cap-and-result).
  For a repeated run, do the steps of [row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run). `ARM` is then `a` or `b`.
- **GPU cap.** The cap is 24 GPU hours, preflight included. If the cap stops the round, there is no result.
- **Estimate.** The round needs 17 to 19 GPU hours. The basis is 9.20 hours for 144 runs and 12.87 hours for 216 runs.
- **Both rounds together.** Part 5, section 5.8 gives 29 hours for this check. At the estimate, both rounds use at most 28.2 hours.
  Both rounds together pass 29 hours when this round uses more than 19.80 hours. At the cap of 24 hours, the total is 33.2 hours.
- **No early result.** Nobody calculates a result or reads a total of grades before all 288 rows are complete. The calculation runs one time.

## Commands

Use the [commands of the first registration](level-1-check.md#commands) with two changes. `ROUND` is the private folder of the round.

1. Start the endpoint with two slots and with the candidate step off:

   ```sh
   HOME="$ROUND/home" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key" \
     ATLAS_PARALLEL_SLOTS=2 ATLAS_CANDIDATES=false "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint.log"
   ```

2. Add `>> "$ROUND/harness.log"` to the end of each command that does a run. The harness prints the grade of each run on its standard output.
   Nobody reads this file before all 288 rows are complete.

### Validity checks

Do these checks after the last run and before the calculation. If one of them fails, there is no result.

- Each arm has 144 rows.
- The runs started in the registered order.
- Each row has the commit of the private round record and the registered suite, images, model name, context, output limit and task limits.
- For each booking or rental, the private round record has the registered model file, engine image, host prompt cache, slots and switch positions.
  The rows do not hold these values.
- The endpoint log has lines with `stage=mask`. It has no reasoning loop failure and no candidate request.
- Each scored run of arm B has a saved turn that can be read. The saved turns have no reasoning loop record and no candidate step.

A command that cannot read a file gives no answer, also when it prints 0. Correct the cause and do the command again. If the file is lost, the check fails.
A closed turn has no `open-turn` file, so an absent `open-turn` file is normal.
A run of arm B that ended before its first reply and counts as not delivered by the fault rules can have no saved turn that the check finds.
It does not fail the check, and the result page names its cause.

`COMMIT` is the commit in the private round record. These commands show no grade:

```sh
(
  cd "$ROUND" || exit 1
  SESSIONS=home/.local/share/atlas/sessions

  wc -l a/runs.jsonl b/runs.jsonl                                                      # 144 for each arm
  jq -r '[.started_utc, .seed, .task, .arm] | @tsv' a/runs.jsonl b/runs.jsonl | sort   # the registered order

  # The registered settings of each row: true
  jq -es --arg commit "$COMMIT" '
    {short: [9, 75000], medium: [16, 155000], long: [30, 340000]} as $limits
    | all(.[];
        .driver == {commit: $commit, dirty: false}
        and .suite_sha256 == "e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde"
        and .client_image.id == "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
        and .grader_image.id == "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
        and [.model, .context_tokens, .output_tokens] == ["default", 32768, 4096]
        and [.limit_calls, .limit_tokens] == $limits[.stratum])' a/runs.jsonl b/runs.jsonl

  grep -c 'stage=mask ' endpoint.log                                                   # above 0
  grep -cE 'check=loop|candidate request|stage=candidates' endpoint.log                # 0

  # The scored runs of arm B that have a saved turn: 144
  for run in $(jq -r .run b/runs.jsonl); do
    grep -oh 'chatcmpl-[A-Za-z0-9]*' "b/requests/$run.jsonl" \
      | grep -rqF -f - --include=record --include=open-turn "$SESSIONS" && echo saved
  done | wc -l

  # The excluded records in the saved turns: exit status 1
  grep -rlE --include=record --include=open-turn '"gate":"loop"|"stage":"candidates"' "$SESSIONS"
  echo "exit status $?"
)
```

The last command looks for records that must not exist. Its exit status is 1 when it read each file and found none.
The status 0 means that it found a record, and the status 2 means that it could not read a file.

### Calculation

Run this command in the checkout of the registered commit:

```sh
python3 scripts/eval/phase0_compare.py --a "$ROUND/a" --b "$ROUND/b"
```

## Descriptions that cannot change the outcome

The result page gives these counts for each arm. They have no limit, and they decide nothing.

- The undelivered runs by type of stop: the token limit, the call limit, a client exit, or a run that the client ended and that failed the hidden tests.
- For each type of stop, the runs whose final check passed. The **final check** is the hidden tests on the final work folder (`grader_state` is `PASS`).
- All runs whose final check passed. A run that passes this check is still not delivered when it used more tokens than its limit.
- The model calls, the prompt tokens, the cached prompt tokens and the generated tokens.
- The same sign-change test on the runs whose final check passed, in place of the delivered runs.

**Background.** These counts of the two earlier tests were known before this registration:

| Count | First round, arm A | First round, arm B | Masking test, arm A | Masking test, arm B |
| --- | ---: | ---: | ---: | ---: |
| Runs whose final check passed | 50 | 45 | 45 | 47 |
| Runs that the token limit stopped | 7 | 10 | 4 | 13 |

The two tests do not agree: the final check favors arm A in the first round and arm B in the masking test. No cause follows from these counts.

**Exposure of arm B.** The result page also gives the [counts of the first registration](level-1-check.md#what-the-result-report-must-publish):
the form repairs, the unrepaired faults, the replies at Level 0 and Level 1, and the requests with each masking outcome.

## What the result page must publish

- The unchanged output of the calculation, the outcome and its next step from the [outcome table](#rule).
- The commit, the SHA-256 of the endpoint program, the GPU hours and the cost in dollars.
- The [descriptions](#descriptions-that-cannot-change-the-outcome) of this page.
- The repeated and stopped attempts of each arm with their causes.
- The parts that were on, off and not built, with a link to the [pipeline inventory](pipeline-inventory.md).
- The SHA-256 of the manifest of the private records. The records stay private, because the suite is private.

The same pull request changes the section on the combined configuration in the [pipeline inventory](pipeline-inventory.md#the-result-of-the-combined-configuration).
