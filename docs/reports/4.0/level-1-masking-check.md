# Registration of the masking test on the lost tasks of the Level 1 check

Registered on 2026-12-16, before the first run. This page holds no result.
Changed on 2026-12-16 at 09:57 UTC, before the first scored run: [the round runs on a rented machine, and the hidden tests stay on the development server](#amendment-before-the-first-scored-run-a-rented-machine).
[Issue #1143](https://github.com/inferstep/ATLAS/issues/1143). Part 8, section 8.8, row 2.5d of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

The [Level 1 check](level-1-check-results.md) gave BELOW: the endpoint delivered 38 of 72 runs, and the bare engine 44 of 72.
Its [registration](level-1-check.md) names this test as the next step.
**Masking** shortens old tool results in a request before the endpoint sends it to the engine.

**The question.** On the 8 tasks that arm B lost in the Level 1 check,
does the endpoint deliver more runs with masking off than with masking on?

## Arms

| Arm | Path of a request |
| --- | --- |
| A | OpenCode, the harness relay, the bare engine |
| B | OpenCode, the harness relay, the endpoint with masking on, an engine door of the relay, the same engine |
| C | OpenCode, the harness relay, the endpoint with masking off, an engine door of the relay, the same engine |

- The program of arm B is built from commit `129674e17fa5586328253e2d492fc9074db1fa02` with no change. This is the commit of the Level 1 check.
- The program of arm C is built from a scratch copy of the same commit with one changed line in `services/proxy/cmd/atlas-endpoint/main.go`: `Masking` is `false`.
- The harness runs from a clean checkout of the same commit.
- All other switches are those of the Level 1 check: `FormChecks` and `AgentSlot` are on.
  `LoopChecks`, `ReasoningLoops`, `SilentChecks` and `Candidates` are off.
- Arms B and C each have their own engine door, `HOME` folder, key file and log. The two programs run during the whole booking.
  Only the program of the current arm gets requests.

## The selected tasks

The 8 tasks are a selected set: arm B delivered fewer runs than arm A on each of them in the Level 1 check.
Chance is a part of each such loss. Thus a new run of the endpoint can come nearer to the bare engine by chance alone, with each masking position.
A comparison of new runs of arm C with the old runs of arm B could show a gain that masking did not cause.

The design controls this risk:

- All three arms run again with new seeds in one round. No run of an earlier round is a part of the test.
- The decision compares arm C with arm B. The two arms have the same tasks, the same seeds and the same selection.

The result applies to these 8 tasks only. No outcome of this test meets line 5 of Gate G2. Only a round with all 24 tasks can decide that line.

## Rule

A run is **delivered** as in the Level 1 check: its status is `ok`, its grade is `pass` and its final check passed.

1. For each of the 8 tasks, take the number of delivered runs of arm C over the nine seeds minus the number of arm B.
2. Do the paired sign-change test on the 8 differences, one-sided (Part 5, section 5.5), one time for each direction.
   The probability p is the part of all sign assignments with a sum that is at least as large as the observed sum.
3. The limit is 0.10.

| Outcome | Condition | Meaning and next step |
| --- | --- | --- |
| MASKING LOWERS DELIVERY | C is above B, and p is 0.10 or less. | Masking is an established cause of lost deliveries on these tasks at this budget. One new item sets `Masking` to `false` in `main.go`. A new tuning of masking stays in [issue #1183](https://github.com/inferstep/ATLAS/issues/1183). A second new item waits for the first. It registers a new Level 1 round on all 24 tasks with new seeds. |
| MASKING RAISES DELIVERY | B is above C, and p is 0.10 or less. | Masking stays on. The second test selects the next step. |
| NOT SHOWN | Each other complete round. | Masking stays on. This outcome does not prove that masking does no harm. The second test selects the next step. |
| No result | The GPU cap stops the round, or the round is incomplete. | The report gives the cause. One new item registers a new round. |

### Second test

The second test is B below A, with the same method: for each task, the delivered runs of arm A minus those of arm B.
It selects the next step after MASKING RAISES DELIVERY and NOT SHOWN. It changes no outcome.

| Result | Meaning and next step |
| --- | --- |
| p is 0.10 or less | The loss repeats on these tasks. The next work is the item on the form check when the first reply used the whole output limit, and a review of the lost runs in which masking changed no request. |
| p is above 0.10 | The loss did not repeat on these tasks. One new item registers a second Level 1 round on all 24 tasks with new seeds. There is no third round without new evidence. |

### Power

These are simulation values, not measurements. The simulation made 4,000 rounds for each line.
It used 8 tasks, a mean base delivery of 45 %, a different base for each task and the same gain on each task.

| True gain of arm C | Seeds | Rounds that found the effect |
| --- | ---: | ---: |
| 17 percentage points | 3 | 34 % |
| 17 percentage points | 9 | 76 % |

With no true effect and nine seeds, the test gave a false result in about 7 % of the rounds for each direction.
When only some of the tasks have the effect, the power is lower. Thus NOT SHOWN is a probable outcome.

## Fixed settings

The fixed settings are those of the [Level 1 check](level-1-check.md#fixed-settings), for all three arms:
the suite, the client, the grader, the engine, the engine settings, the slots, the limits of the tasks and the isolation of each run.

- The model file is `gemma-4-12b-it-Q4_K_M.gguf`. Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
- `ATLAS_PARALLEL_SLOTS` stays unset, as in the Level 1 check.
- Only the 8 tasks run. The list of these tasks is private, because the development split is private.

In each booking, compare the engine build, the image, the flags and the slots with these settings before the first run.

## Amendment before the first scored run: a rented machine

Added on 2026-12-16 at 09:57 UTC. No scored run of this test exists at this time.
It changes no task, no seed, no arm, no run order, no decision rule and no limit.
It changes two fixed settings: the place of the runs and the place of the grading.

All three arms of this round run on one rented machine, not on the development server.
The reason is the disk of the development server: its home file system is 89 % full, and a booking of an earlier round did not start for this cause.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, host id 79466, machine id 23867 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.205 dollars for each hour |

- The [check of a rented machine](rented-gpu-worker-check.md) compared 28 replies of the first rented machine with the development server. All 28 were equal.
- This machine answered the two proof requests of that check at 09:29 UTC. Both replies are equal to those of the development server.
- The times of this round are descriptive. Do not compare them with times of the development server.
- A booking on this machine is one start of the booking script with a fixed number of minutes. The stop signal comes at the end of these minutes.
  Each booking counts against the GPU cap of 20 hours.
- The preflight started on the development server at 09:00 UTC and was stopped after 122 seconds, before the harness wrote a row.
  It has no grade. Its time counts against the GPU cap. The preflight group ran again on the rented machine: in arm B the log has masking lines, and in arm C it has none.
- No key, token or secret of the project goes to the rented host. The endpoint keys are made on the machine.
  The data is deleted before the machine is destroyed. A checked copy of the records stays on the development server.
- If the machine is lost after the first scored run, the round does not continue on a different machine without a new dated amendment.
- The result report also gives the cost of the machine in dollars, its hours and its price for each hour.

### The hidden tests stay on the development server

Control 5 of Part 7, section 7.8 of the plan says that the hidden tests never go to a rented card.
The card makes the work folders, and a processor at home grades them. This round obeys that control as follows:

- The rented machine gets the 8 tasks with no hidden test and no reference solution.
  The two fields of the task file that give a part of an answer are empty, and the names of the obligations are numbers.
- The check file on the machine tests nothing. At each point where the harness grades, it packs the work folder into the private record.
- After the last run, the development server opens each packed folder and runs the hidden tests on its processor.
  It uses the suite, the grader image and the grading functions of the registration.
- No arm gets a grade during a run, so the later grading changes no input of the model.
- The SHA-256 of `suite.json` on the machine is `5ce6b867ece267ca8578fe81090bda2cdd4ded1d92fabf2f35e9af5aad71c3aa`.
  The rows for the registered calculation have the SHA-256 of the registered suite.
- The first setup did not obey the control: the complete suite was on the machine from 09:26 to 09:43 UTC, and one preflight group used it.
  It was deleted there before the first scored run, together with the grading output of that group.

Three checks of this method passed before the first scored run:

- The method graded the 48 final work folders that the Level 1 check stored for these 8 tasks in arms A and B.
  Each field of a row that the grading writes is equal to the stored one. 31 folders pass the hidden tests and 17 fail.
- For the task with 3 messages, 36 request labels are equal to the labels of the harness, at each message number.
- The preflight group ran two times on the rented machine: with the registered suite, and then with the suite for the machine.
  The 3 rows differ only in the start time and the duration. The grades of all 30 requests are equal.

## Start condition

Do not start a scored run before all of these points are true:

1. This page is committed.
2. The private round record holds the harness and endpoint commit, the Go version, the SHA-256 of both programs, the switch positions,
   the difference of the program of arm C (one line added, one line removed), the SHA-256 of the private task list and the result of the seed scan.
3. One preflight group with the seed 99 and no score ran in all three arms.

## Seeds and run order

The seeds are 26 to 34. Before the first scored run, a new scan must find no `runs.jsonl` file on the development server with one of these seeds.
The round has 8 tasks, nine seeds and three arms, thus 216 runs.

Run seed 26 for all tasks in the order of the task identifier, then seed 27, and continue in rising order to seed 34.
The three runs of a task and a seed are a **group**. Finish a group before you start the next group.

| Seeds | Order in each group |
| --- | --- |
| 26, 29 and 32 | A, B, C |
| 27, 30 and 33 | B, C, A |
| 28, 31 and 34 | C, A, B |

Start a new group only when the booking has at least 45 minutes left.

## Faults, GPU cap and result

The [fault rules of the Level 1 check](level-1-check.md#faults-gpu-cap-and-result) apply. A rule for arm B applies to arm C also. These points are different or new:

- **Client exit.** A client program that ends with an error after replies of the model is not a harness fault, when the client container worked.
  The run counts as not delivered. The Level 1 check [counted such runs in the same way](level-1-check-results.md).
- **Validity.** The log of the endpoint of arm C must have no line with `stage=mask`.
  The log of arm B must have at least one line with `stage=mask` and an outcome other than `unchanged`.
  If one of these checks fails, the arms did not run as registered. The round is then incomplete.
- **GPU cap.** The cap is 20 GPU hours, bookings and preflight included. If the cap stops the round, there is no result.
- **No early result.** Nobody calculates the result before all 216 rows are complete. The calculation runs one time.

## Commands

Build the two programs. `ROUND` is the private folder of the round. Each command starts in the root of its checkout.

```sh
# Arm B, in the clean checkout of the harness.
(cd services/proxy && go build -o "$ROUND/b-program/atlas-endpoint" ./cmd/atlas-endpoint)
# Arm C, in the scratch copy. The second command must print "1 1" for this one file.
sed -i 's/Masking:           true/Masking:           false/' services/proxy/cmd/atlas-endpoint/main.go
git diff --numstat
(cd services/proxy && go build -o "$ROUND/c-program/atlas-endpoint" ./cmd/atlas-endpoint)
```

Start the two endpoints and do the runs with the [commands of the Level 1 check](level-1-check.md#commands).
Arm C uses the command of arm B with `--arm C`, its own endpoint URL and its own engine door.

After all 216 rows are complete, do this calculation one time. Run it from `scripts/eval` of the harness checkout with `ROUND` as its argument:

```python
import sys
from pathlib import Path
from phase0_compare import load_arm, sign_test
root, reference = Path(sys.argv[1]), {}
arms = {arm: load_arm(root / arm.lower(), arm, reference) for arm in "ABC"}
keys = arms["A"].keys()
tasks = sorted({task for task, _ in keys})
assert len(tasks) == 8 and len(keys) == 72 and all(runs.keys() == keys for runs in arms.values())
def wins(arm, task):
    return sum(run.delivered for (name, _), run in arms[arm].items() if name == task)
for high, low in (("C", "B"), ("B", "C"), ("A", "B")):
    d = [wins(high, task) - wins(low, task) for task in tasks]
    print(f"{high} above {low}: sum {sum(d)}, p = {sign_test(d)}")
```

The line `C above B` decides MASKING LOWERS DELIVERY. The line `B above C` decides MASKING RAISES DELIVERY.
The line `A above B` is the second test.

## What the result report must publish

- The outcome, the unchanged output of the calculation, the effect and the next step of this registration.
- The tables of `scripts/eval/phase0_compare.py` with `--a`, `--b` and `--c`, as description.
  The lines of Gate G0 and of the falsifiers in that output do not apply to this test.
- As description only:
  - the delivered runs of each arm;
  - the requests and the runs of arm B for each masking outcome, delivered and not delivered;
  - the delivered runs of arms B and C, split by a changed request: did masking change a request in the arm B run of the same task and seed;
  - the engine refusals for a too long context in arm B and in arm C;
  - the undelivered runs of each arm by type of stop.
- The booked GPU seconds of each booking and their total, the repeated and stopped attempts of each arm with their causes, and each change of the method with its time.
- The SHA-256 of the manifest of the private records. The records stay private, because the development split is private.

The report keeps observations apart from causes. It claims a cause only for the outcome MASKING LOWERS DELIVERY.
The runs with the seeds 20 to 25 are not a part of the test.
