# Registration of the second round of the reasoning loop check

Registered on 2026-12-16, before the first run. The rule on this page is frozen before the first run. This page holds no result.
Changed on 2026-12-16, before the first run: the [row of a repeated run](#row-of-a-repeated-run) and the comparison of the settings in the [calculation](#calculation).
Changed on 2026-12-17, before the first run: the folder of the [smoke check](#start-conditions) and the file for the [output of the harness](#commands).
Changed on 2026-12-17 at 07:09 UTC, before the first scored run: [the amendment](#amendment-before-the-first-scored-run) names the commit, the machine and the new money limit.
The round ran on 2026-12-17. [The results page](reasoning-loop-check-second-round-results.md) gives its outcome.
[Issue #1142](https://github.com/inferstep/ATLAS/issues/1142). Part 5, section 5.5, Part 7, section 7.8 and Part 8, section 8.8, row 2.5c of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the tasks in which the check acts, does the endpoint deliver more runs with the repaired check than without it?

The reasoning loop check reads the reasoning text of a streamed reply. The reasoning text is the thinking text that the engine sends as `reasoning_content`.
The engine is the server that runs the local model. When the end of the reasoning text repeats, the endpoint stops the reply. This stop is a **cut**.
The Go field `ReasoningLoops` in `services/proxy/cmd/atlas-endpoint/main.go` is the **switch** of the check. The switch is off.

## Why there is a second round

The [first round](reasoning-loop-check-gain-results.md) gave NO DIFFERENCE: 41 of 72 runs delivered with the check, and 39 of 72 without it.
Its records show a fault of the mechanism. After a cut, the endpoint asked the engine for a private new reply, a **loop repair**.
A loop repair got only the output tokens that the cut reply left. 6 of 12 loop repairs used all of them, so these cuts saved nothing.
All cuts saved 27,740 tokens, and the loop repairs used 16,726 of them.

The check is now repaired: a cut gives no loop repair. The client gets the cut reply with the finish reason `length`.
The client can then send its next request with a full output limit.
[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) asks for a new test of a repaired mechanism with new seeds. The cause of the equal delivery is not established.

## Arms

| Arm | Program `atlas-endpoint` |
| --- | --- |
| OFF | Built from the commit of the round, with no change |
| ON | Built from a scratch copy of the same commit with one changed line: `ReasoningLoops` is `true` in `services/proxy/cmd/atlas-endpoint/main.go` |

- Both arms use harness arm B of `scripts/eval/phase0.py`. The path of a request is the same as in the [first round](reasoning-loop-check-gain.md#arms).
- All other switches are equal in both arms. They are as on `dev` at the commit of the round.
- Masking shortens old tool results in a request. Its position can change only by a dated amendment before the first scored run, for both arms.
- Each arm has its own endpoint process, `HOME` folder, key file and port.

**Parts of the endpoint.** The [pipeline inventory](pipeline-inventory.md) names all parts that are on, off and not built.

- On in both arms: for example the form checks, the private form repair and masking.
- Off in both arms: for example the repeated tool call check, the repeated output text check and the candidate step.
- Not built: for example the tool map and the corrective line after repeated failures.

The result is about this check only. It makes no statement about ATLAS as a whole.

## Rule

### Primary measure: delivery

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` says so: its status is `ok` and its grade is `pass`.

1. For each of the 11 tasks, take the delivered runs of ON minus the delivered runs of OFF, over the six seeds.
2. Do the paired sign-change test on the 11 differences, one-sided, one time for each direction (Part 5, section 5.5).
   The probability p is the part of all sign assignments with a sum that is at least as large as the observed sum.
3. The limit is 0.10.

**Why not saved tokens.** The first round used the net saved tokens. With no loop repair, each cut saves tokens by construction.
So that measure shows only that the check made cuts. It does not show a gain for the user.

### Definitions

- The **offline check** is the function `cuts_of` of `scripts/research/reasoning_loop_gain.py`. It uses the setting of the endpoint: tail 1,000 characters, ratio 4.75, repeats 56.
- The check **acts** in a run when both of these points are true:
  - The offline check finds a loop in the reasoning text of an engine call for a client request with tools.
  - The client sends a later request with tools in that run.
- A run is **charged too much** when both of these points are true:
  - The run stops at the token limit.
  - Its tokens minus the tokens after the cuts are below the limit.

### Results

Use the first row whose condition is true.

| Result | Condition | Effect |
| --- | --- | --- |
| No result | The cap stops the round, a run is missing, or a validity check fails | The switch stays off. A new round needs a new registration |
| No result, harness fault | The outcome is not Gain, but it becomes Gain when each undelivered ON run that was charged too much counts as delivered | The harness gets a repair before a new registration |
| Harm | ON is below OFF, p is 0.10 or less, and the check acts in four or more tasks, in delivered or undelivered OFF runs | One pull request deletes the check |
| Not tested | Fewer than four tasks have an undelivered OFF run in which the check acts | Nothing is deleted. The switch stays off |
| Gain | ON is above OFF, and p is 0.10 or less | One pull request turns the switch on |
| No difference | Each other case | One pull request deletes the check |

This is the second test of the mechanism. After Harm or No difference there is no third round.
The row Not tested and its exception for Harm follow the [registered run rules](../../../scripts/eval/README.md#registered-run-rules).

### Validity checks

- The two folders hold 132 rows with the registered settings, and the runs started in the registered order. The calculation block stops when this is not true.
- The saved turns of OFF hold no loop gate record.
- The saved turns of ON hold loop gate records, and no loop gate record has the decision `repair`.

### Count before the round

The run rules ask for four or more tasks with an undelivered switch-off run in which the part acts.

| Stored switch-off runs | Tasks, by number | Count |
| --- | --- | ---: |
| OFF arm of the first round | 1, 11, 15, 16, 18, 24 | 6 |
| Endpoint arm of the [Level 1 check](level-1-check-results.md) | 4, 16, 18 | 3 |
| Together | 1, 4, 11, 15, 16, 18, 24 | 7 |

The count is 7 and the limit is 4, so the round can start.

### Power

Only a task with a difference between the arms adds evidence.

| Tasks that gain by the same number of runs, with no task that loses | p | Result |
| ---: | ---: | --- |
| 3 | 1/8 | No difference |
| 4 | 1/16 | Gain |

**No difference is the probable result.** In the first round, the same 11 tasks gave 18 delivered runs with the check and 16 without it, with p = 1/4.

## Tasks

The round uses 11 of the 24 tasks of the suite `phase0-development-split-v2`: numbers 1, 2, 3, 4, 5, 11, 15, 16, 18, 21 and 24.
A number is the position of the task in the order of the task identifier. Tasks 1 to 5 are short, 11, 15 and 16 are medium, and 18, 21 and 24 are long.

- **Rule of the selection.** The round takes each task in which the offline check found a loop in one of the two stored switch-off arms. The selection does not use a grade.
- The result applies only to these 11 tasks.
- The old runs selected the tasks. So the check can act less often in the new runs than in the old runs.
- The private round record holds the identifiers, because the suite is private.

## Seeds and run order

The seeds are 44 to 49. The round has 11 tasks, six seeds and two arms, thus 132 runs.

- Other rounds used or reserved the seeds 20 to 25 and 26 to 34. The seeds 35 to 37 are reserved for [experiment V1](candidate-path-v1.md).
- On 2026-12-16, a scan read 152 `runs.jsonl` files on the development server. No file had a run with one of the seeds 44 to 49.
- A new scan before the first scored run must give the same answer.

Run seed 44 for all 11 tasks in the order of the task identifier, then seed 45, and so on.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 44, 46, 48 | OFF, ON |
| 45, 47, 49 | ON, OFF |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Fixed settings

The settings are those of the [first round](reasoning-loop-check-gain.md#fixed-settings) and of the [Level 1 check](level-1-check.md#fixed-settings), the same in both arms.

| Input | Setting |
| --- | --- |
| Suite | `phase0-development-split-v2`, commit `9f3909650952c2444dab0735cdc30e59cf4d6619`, the 11 tasks above. SHA-256 of `suite.json`: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Client | OpenCode 2.2.7, image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Model | Gemma 4 12B IT, Q4_K_M, alias `default`, steering off. File `gemma-4-12b-it-Q4_K_M.gguf` of `unsloth/gemma-4-12b-it-GGUF` at revision `fc034cfff751157913579611efad8462ac1be606`, 7,121,861,440 bytes. SHA-256 of the file: `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0`, image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine settings | One RTX 5060 Ti with 16 GB, stock attention, 16-bit key and value caches, batch and microbatch 1,024, eight context checkpoints for each slot, slot saving on |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Engine container | Memory limit 10 GiB, no limit on locked memory |
| Slots and output | Two slots of 32,768 tokens. Output limit 4,096 tokens |
| Short task | 9 model calls and 75,000 tokens |
| Medium task | 16 model calls and 155,000 tokens |
| Long task | 30 model calls and 340,000 tokens |
| Isolation | A new client container and a new work folder for each run. The harness erases both engine slots before each run |

Compare the engine build, the image, the flags, the slots and the SHA-256 of the model file with this table before the first run of each booking or rental.
The rows of the harness do not hold these values. So this step by hand is their only check.

Give the client image and the grader image to the harness by the image IDs of this table.
The calculation block compares the suite, the model alias, the context and output limits and both images of each row with this table.
The limits of the tasks are in the suite, and the harness compares each file of the suite with `suite.json`.

### Machine

All runs are on one machine. A dated amendment on this page names the machine before the first scored run.

On a rented machine, the hidden tests never go to the machine. The rules for [the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) then apply, also the rules for the packed work folders.

## Amendment before the first scored run

Added on 2026-12-17 at 07:09 UTC. No scored run of this round exists at this time.
It changes no threshold, seed, task, run order, setting, outcome, fault rule or GPU cap.

**Commit.** The harness and both programs use the commit `b07a57349872c99d90ab9b8a520e33a900880c5f` of `dev`.
The commit does not change after this amendment, also when newer code merges.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66363874, host id 79466, machine id 23867 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.205 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 06:24 UTC.
  Both replies are equal to those of the development server.
- The [smoke check](#start-conditions) passed on this machine at 07:05 UTC. Both programs stopped after it.
- The times of this round are descriptive. Do not compare them with times of the development server.

**Slots and masking.** `ATLAS_PARALLEL_SLOTS` is not set in both arms. So the endpoint uses the value 1, as in the first round.
The engine has two slots, as the [fixed settings](#fixed-settings) say. Masking stays on in both arms.

**Money.** The limit for all rented machines together is now 50 dollars. They used 6.38 dollars until 07:00 UTC.
These two values replace the last two rows of the cost table in [Faults, GPU cap and result](#faults-gpu-cap-and-result).

**The hidden tests stay on the development server.** The rules for
[the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply:

- The machine gets the 11 tasks with no hidden test and no reference solution. The fields that give a part of an answer are empty.
- The check file on the machine tests nothing. At each point where the harness grades, it packs the work folder into the private record.
- The SHA-256 of `suite.json` on the machine is `ec58b8ace4c9b6502eb8650ef33506d8418239529963111dcfe7021357fc802e`.
  The smoke check compares its rows with this SHA-256.
- After the last run, the development server opens each packed folder and runs the hidden tests on its processor.
  It uses the registered suite, the grader image and the grading functions of the harness.
- The [calculation](#calculation) reads the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- No key, token or secret of the project goes to the machine. The endpoint keys are made there.

Before this amendment, this method graded 66 stored work folders of the Level 1 check again. Each field that the grading writes was equal to the stored one.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of both programs, the switch positions, the 11 identifiers and the result of the seed scan.
3. The new seed scan found none of the seeds 44 to 49.
4. The amendment that names the machine is published.
5. The smoke check passed.

**Smoke check.** Run the tasks 1, 11 and 18 in both arms with the seed 99: one short, one medium and one long task. These runs do not count, and nobody grades them.
The check passes when its rows have the settings that the calculation block compares, and the saved turns of both arms meet the last two [validity checks](#validity-checks).
If a point fails, correct the setup and do the smoke check again. A change of the program needs a new commit for both arms.

Each smoke check has a new folder of its own in `ROUND`, the private folder of the round: `$ROUND/smoke-1`, then `$ROUND/smoke-2` for the next one.
In the [commands](#commands), this folder takes the place of `$ROUND` in `--out`, in `HOME` and in the count of the loop gate records.
Before the first scored run, stop both programs. Start them again with `$ROUND/home-off` and `$ROUND/home-on`.
The folders of the round then hold no row and no saved turn of a smoke check. With such a row, the calculation block stops with "No result".

## Faults, GPU cap and result

The fault rules are those of the [first round](reasoning-loop-check-gain.md#faults-gpu-cap-and-result), the same in both arms. The numbers of this round are:

- **GPU cap.** The cap is 14 GPU hours, with setup and smoke check included. If the cap stops the round, there is no result.
- **No early result.** Nobody calculates a result or reads a grade before all 132 runs are complete. The calculation runs one time.
- **Client exit.** The client program can end with an error after replies of the model, while its container works. This is not a harness fault. The run counts as not delivered, with no repeat.
- **Lost machine.** Before the first scored run, start again on a different machine with a new amendment and a new smoke check.
  After the first scored run, stop. The round continues on a different machine only with a new dated amendment, before a person reads a grade.

| Cost | Value |
| --- | ---: |
| Time of one run in the first round | 3.8 minutes |
| Estimate for 132 runs | about 8.5 GPU hours |
| Price of one hour on a rented machine | 0.17 to 0.21 dollars |
| Estimate for the round on a rented machine | about 1.80 dollars |
| Cost at the cap | 2.94 dollars |
| Used by earlier rentals | 3.05 dollars |
| Limit for all rented machines together | 25 dollars |

### Row of a repeated run

The harness can write a row for a run that a fault stopped, and it does not start a run that has a row in `runs.jsonl`.
So `runs.jsonl` of an arm holds one row for each run, and only this row counts. `ROUND` is the private folder of the round, and `ARM` is `off` or `on`.

1. After each run, and before the next run starts, print the fields `status` and `error` of its row. Print `check_reason` only when `check` is `grader_error`.
   Do not print the other fields, because they show the grade. Find the cause of each `infra_error` and each `grader_error`. Use the client log and the engine log also.
   The status alone does not show a harness fault: a client exit gives the same status.
2. If the cause is not a harness fault or an engine stop, the row stays and counts. Do not do steps 3 to 5.
3. After the first fault of a run, move its row from `$ROUND/ARM/runs.jsonl` to `$ROUND/attempts/ARM-rows.jsonl`.
   Move its request file, its client log and its work folder from `$ROUND/ARM` to a new folder in `$ROUND/attempts`. If they stay, the harness writes over them.
4. Do the run again with the same command before any other run starts. The registered order then stays.
5. The row of the second attempt stays and counts. After a second fault, the run counts as not delivered.

If an attempt stops before the harness writes its row, move its files as in step 3 and start the run again. Nobody writes or changes a row by hand.

## Commands

`ROUND` is the private folder of the round, and `CHECKOUT` is the clean checkout of its commit. Build the two programs and write down their SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint-off" ./cmd/atlas-endpoint)
git -C "$CHECKOUT" worktree add --detach "$ROUND/on-source" HEAD
sed -i -E 's/(ReasoningLoops: +)false/\1true/' "$ROUND/on-source/services/proxy/cmd/atlas-endpoint/main.go"
git -C "$ROUND/on-source" diff --numstat   # must print one line: 1 1 services/proxy/cmd/atlas-endpoint/main.go
(cd "$ROUND/on-source/services/proxy" && go build -o "$ROUND/atlas-endpoint-on" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint-off" "$ROUND/atlas-endpoint-on"
```

The commands that start the endpoints, do one run and count the loop gate records are those of the [first round](reasoning-loop-check-gain.md#commands).
For `home-off`, the count must print nothing. For `home-on`, it must print a count for `pass` or `reject`, and no count for `repair`.

The harness prints the grade of each run on its standard output. So add `>> "$ROUND/harness.log"` to the end of the command that does one run, also in the smoke check.
Nobody reads this file before all 132 runs are complete. The error output stays on the screen: it tells why the harness refuses a command, and it holds no grade.

### Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`.
The file `tasks.txt` in `ROUND` holds the 11 task identifiers, one on each line. Run the block from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/off" "$ROUND/on" "$ROUND/tasks.txt"
```

```python
import sys
from pathlib import Path
from phase0_compare import check_settings, delivered, read_jsonl, sign_test
from phase0_relay import TOKEN_LIMIT
from reasoning_loop_gain import cuts_of, read_run

SEEDS, ON_FIRST = (44, 45, 46, 47, 48, 49), (45, 47, 49)
folders = {"off": Path(sys.argv[1]), "on": Path(sys.argv[2])}
tasks = sorted(Path(sys.argv[3]).read_text().split())

rows, runs, starts = {}, {}, []
CLIENT = "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
reference = {  # the registered settings: check_settings stops when a row has another value
    "suite_sha256": "e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde",
    "model": "default",
    "context_tokens": 32768,
    "output_tokens": 4096,
    "client_image": {"ref": CLIENT, "id": CLIENT},
    "grader_image": {"ref": GRADER, "id": GRADER},
}
for arm, folder in folders.items():
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        if row["task"] in tasks:
            check_settings(row, "B", reference)
            key = arm, row["task"], row["seed"]
            rows[key] = row
            runs[key] = read_run(row, read_jsonl(folder / row["requests_file"], "request file"))
            starts.append((row["started_utc"], key))
order = {seed: ("on", "off") if seed in ON_FIRST else ("off", "on") for seed in SEEDS}
registered = [(arm, task, seed) for seed in SEEDS for task in tasks for arm in order[seed]]
if len(tasks) != 11 or [key for _, key in sorted(starts)] != registered:
    sys.exit("No result: a run is missing, or the runs did not start in the registered order")


def acts(run):
    """A loop in a request that is not the last client request with tools."""
    return any(call.before_cut is not None for request in run.requests[:-1] for call in request.calls)


def charged_too_much(key):
    after_cuts = sum(call.generated - call.before_cut for call in cuts_of([runs[key]]))
    return rows[key]["stop"] == TOKEN_LIMIT and rows[key]["tokens"] - after_cuts < rows[key]["limit_tokens"]


won = {key for key, row in rows.items() if delivered(row)}
charged = {key for key in rows if key[0] == "on" and key not in won and charged_too_much(key)}
acting = [key for key in rows if key[0] == "off" and acts(runs[key])]


def differences(delivered_runs):
    """For each task, the delivered runs of ON minus those of OFF."""
    return [sum((("on", task, seed) in delivered_runs) - (("off", task, seed) in delivered_runs) for seed in SEEDS)
            for task in tasks]


print(f"Pairs: {len(registered) // 2}")
for arm in folders:
    print(f"Delivered {arm.upper()}: {sum(key[0] == arm for key in won)}")
print(f"ON above OFF: p = {sign_test(differences(won))}")
print(f"ON below OFF: p = {sign_test(-d for d in differences(won))}")
print(f"Tasks with an OFF run in which the check acts: {len({task for _, task, _ in acting})}")
print(f"Tasks with an undelivered one of these runs: {len({key[1] for key in acting if key not in won})}")
print(f"Undelivered ON runs charged too much: {len(charged)}")
print(f"ON above OFF with these runs as delivered: p = {sign_test(differences(won | charged))}")
```

The block prints no task identifier and no text of a record. It does not examine the saved turns. Do these [validity checks](#validity-checks) first.

**Check of the block.** On 2026-12-16, the block read the stored records of the first round, limited to the 11 tasks.
For this check, the line with the seeds was `SEEDS, ON_FIRST = (23, 24, 25), (24,)`. It printed:

```text
Pairs: 33
Delivered OFF: 16
Delivered ON: 18
ON above OFF: p = 1/4
ON below OFF: p = 1
Tasks with an OFF run in which the check acts: 8
Tasks with an undelivered one of these runs: 6
Undelivered ON runs charged too much: 0
ON above OFF with these runs as delivered: p = 1/4
```

## What the results page must publish

- The count after the round, by the definition of this page, before the outcome.
- The unchanged output of the calculation block, the commit, both program hashes, the GPU hours and the cost in dollars.
- The delivered runs of each arm and size group.
- For each arm, the replies in which the offline check finds a loop, and how these replies ended.
- The runs of each arm that the token limit, the call limit or a client exit stopped.
- The repeated and stopped attempts of each arm with their causes.
- The parts that were on, off and not built, with a link to the pipeline inventory.
- The SHA-256 of the manifest of the private records. The records stay private, because the suite is private.

## Known risks and limits

Two risks count against ON:

- **Lost tool calls.** In the OFF arm of the first round, 3 of 11 replies with a loop ended by themselves with a tool call. A cut loses such a call.
- **Client exit.** The client program stops with an error after three replies in a row with the finish reason `length`. A cut reply has this finish reason.

The limits of the test:

- The harness holds each reply until it is complete, and it charges ON for the text after a cut.
  In the stored records, this text decided the token limit in 1 undelivered run of the Level 1 check and in 0 runs of the first round.
  The second row of the [results table](#results) handles this case.
- The offline check is the Python check, and the endpoint uses the Go check. The [port report](reasoning-loop-check-port.md) shows a different first fire in 14 of 2,845 rows.
- The result applies to this model file, this client, these limits and these 11 tasks.
- No difference does not prove that the arms are equal. A test with 11 tasks can miss a true gain or a true loss.
