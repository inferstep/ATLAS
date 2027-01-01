# Result of the masking test on the lost tasks of the Level 1 check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is NOT SHOWN.** Masking stays on.

On the 8 tasks that the ATLAS endpoint lost in the Level 1 check, the endpoint delivered 37 of 72 runs with masking on.
With masking off, it also delivered 37 of 72 runs. The bare engine delivered 42 of 72 runs.

This page is the result of the [registration of the masking test](level-1-masking-check.md). [Issue #1143](https://github.com/inferstep/ATLAS/issues/1143).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Masking** shortens old tool results in a request before the endpoint sends it to the engine.
**Arm A** is the bare engine. **Arm B** is the endpoint with masking on. **Arm C** is the endpoint with masking off.
A **run** is one task with one seed in one arm. A **pair** is the two runs of arms B and C with the same task and seed.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | NOT SHOWN |
| Effect of masking off | 0 runs: 51.4 % delivered in arm C and 51.4 % in arm B. Arm C delivered one run more on 1 task, one run fewer on 1 task, and the same number on 6 tasks. |
| Second test, arm B below arm A | 5 runs fewer: 51.4 % against 58.3 %, a difference of −6.9 percentage points. p is 3/16 (0.1875), and the limit is 0.10. The loss did not repeat on these tasks. |
| Next step of the registration | One new work item registers a second Level 1 round on all 24 tasks with new seeds. There is no third round without new evidence. |

Limits of the outcome:

- NOT SHOWN does not prove that masking does no harm. The registration gives the power of this test.
- "The loss did not repeat" means that p is above the limit. It does not prove that arms A and B are equal.
  Arm B again delivered fewer runs than arm A, but the difference is too small for the rule.
- The result applies only to these 8 selected tasks, this endpoint commit, this model file and these limits.
- The test does not decide line 5 of Gate G2. The [BELOW of the Level 1 check](level-1-check-results.md) stays.
- The runs with the seeds 20 to 25 are not a part of this test.

## Output of the registered calculation

The calculation ran one time on 2026-12-16 at 22:51 UTC, after all 216 rows were complete and graded. This is its unchanged output.

```text
C above B: sum 0, p = 3/4
B above C: sum 0, p = 3/4
A above B: sum 5, p = 3/16
```

## Output of the comparison command

These tables are description only. The lines of Gate G0 and the falsifier lines (F1 to F6) do not apply to this test.

```sh
python3 scripts/eval/phase0_compare.py --a "$ROUND/a" --b "$ROUND/b" --c "$ROUND/c"
```

### Table 1, all

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 72 | 42 | 1 | 0.655556 | 12 | 833 | 37 | 82 / 1.138889 | 44 / 0.611111 | 1 / 0.013889 | 0 / 0 | 9140.5 | 29641 | 43 | 4.383 | 188.25 | 0 | 21 | 72 | 45 | 27 | 0 | 0 | 0 | 0.625 |
| B | 72 | 37 | 0 | 0.689815 | 13 | 899 | 60 | 112 / 1.555556 | 64 / 0.888889 | 5 / 0.069444 | 0 / 0 | 9532 | 28665 | 18 | 5.245 | 187.75 | 0 | 20 | 72 | 47 | 25 | 0 | 0 | 0 | 0.6528 |
| C | 72 | 37 | 1 | 0.689815 | 13 | 877 | 53 | 96 / 1.333333 | 58 / 0.805556 | 3 / 0.041667 | 0 / 0 | 9056.5 | 32378 | 68 | 4.455 | 187 | 0 | 20 | 72 | 46 | 26 | 0 | 0 | 0 | 0.6389 |

### Table 1, short

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 9 | 9 | 0 | 1 | 5 | 39 | 2 | 1 / 0.111111 | 0 / 0 | 0 / 0 | 0 / 0 | 8980 | 11189 | 0 | 7.7505 | 159.3 | 0 | 0 | 9 | 9 | 0 | 0 | 0 | 0 | 1 |
| B | 9 | 9 | 0 | 1 | 5 | 33 | 2 | 2 / 0.222222 | 0 / 0 | 0 / 0 | 0 / 0 | 8260.5 | 11192 | 0 | 9.59 | 164.3 | 0 | 0 | 9 | 9 | 0 | 0 | 0 | 0 | 1 |
| C | 9 | 9 | 0 | 1 | 5 | 33 | 2 | 2 / 0.222222 | 0 / 0 | 0 / 0 | 0 / 0 | 8260.5 | 11192 | 0 | 9.554 | 162 | 0 | 0 | 9 | 9 | 0 | 0 | 0 | 0 | 1 |

### Table 1, medium

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 36 | 18 | 0 | 0.583333 | 10.5 | 321 | 12 | 28 / 0.777778 | 13 / 0.361111 | 1 / 0.027778 | 0 / 0 | 9836 | 29641 | 22 | 7.6375 | 190.6 | 0 | 14 | 36 | 21 | 15 | 0 | 0 | 0 | 0.5833 |
| B | 36 | 14 | 0 | 0.611111 | 12 | 348 | 16 | 34 / 0.944444 | 16 / 0.444444 | 1 / 0.027778 | 0 / 0 | 9420 | 28665 | 11 | 7.171 | 186.05 | 0 | 13 | 36 | 22 | 14 | 0 | 0 | 0 | 0.6111 |
| C | 36 | 13 | 1 | 0.611111 | 11 | 339 | 18 | 29 / 0.805556 | 13 / 0.361111 | 1 / 0.027778 | 0 / 0 | 9445.5 | 32378 | 31 | 6.866 | 172.75 | 0 | 13 | 36 | 22 | 14 | 0 | 0 | 0 | 0.6111 |

### Table 1, long

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 27 | 15 | 1 | 0.637037 | 19 | 473 | 23 | 53 / 1.962963 | 31 / 1.148148 | 0 / 0 | 0 / 0 | 8874.5 | 19435 | 21 | 3.402 | 212.9 | 0 | 7 | 27 | 15 | 12 | 0 | 0 | 0 | 0.5556 |
| B | 27 | 14 | 0 | 0.691358 | 20 | 518 | 42 | 76 / 2.814815 | 48 / 1.777778 | 4 / 0.148148 | 0 / 0 | 10040 | 28651 | 7 | 4.1805 | 230.5 | 0 | 7 | 27 | 16 | 11 | 0 | 0 | 0 | 0.5926 |
| C | 27 | 15 | 0 | 0.691358 | 22 | 505 | 33 | 65 / 2.407407 | 45 / 1.666667 | 2 / 0.074074 | 0 / 0 | 8883 | 19462 | 37 | 3.539 | 221.8 | 0 | 7 | 27 | 15 | 12 | 0 | 0 | 0 | 0.5556 |

### Table 1, session scripts

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 9 | 5 | 1 | 0.8 | 26 | 185 | 7 | 29 / 3.222222 | 20 / 2.222222 | 0 / 0 | 0 / 0 | 8527.5 | 19435 | 14 | 4.256 | 294.3 | 0 | 0 | 9 | 5 | 4 | 0 | 0 | 0 | 0.5556 |
| B | 9 | 3 | 0 | 0.777778 | 28 | 220 | 19 | 41 / 4.555556 | 26 / 2.888889 | 3 / 0.333333 | 0 / 0 | 11784 | 24927 | 5 | 5.74 | 332.6 | 0 | 0 | 9 | 5 | 4 | 0 | 0 | 0 | 0.5556 |
| C | 9 | 4 | 0 | 0.777778 | 29 | 209 | 11 | 35 / 3.888889 | 25 / 2.777778 | 1 / 0.111111 | 0 / 0 | 8765 | 19462 | 22 | 4.501 | 296.8 | 0 | 0 | 9 | 4 | 5 | 0 | 0 | 0 | 0.4444 |

Completion note false-alarm rate is not measured: the prototype adds no completion note.

Gate G0: **NO DIFFERENCE**

| C above A (p) | C below A (p) | B below A (p) |
| --- | --- | --- |
| 59/64 | 3/16 | 3/16 |

| Stratum | Delivered runs, B minus A | Delivered runs, C minus A |
| --- | --- | --- |
| short | [0] | [0] |
| medium | [-3, -1, 0, 0] | [-3, -1, -1, 0] |
| long | [-2, -1, 2] | [-1, -1, 2] |

| Falsifier | Measures | Result |
| --- | --- | --- |
| F1 | Medium and long delivered: B 28, C 28 | holds |
| F2 | Short delivered: A 9, C 9 | does not hold |
| F3 | Mean task difference 0.222222, p = 13/64 | does not hold |
| F4 |  | moved to Phase 3 |
| F5 |  | not decided by this command: two persons label the failed long runs |
| F6 | Pooled median seconds: A 4.383, C 4.455, p = 181/256 | does not hold |

## Exposure of masking

This section is description only.

| Masking outcome in the log of arm B | Requests | Runs with at least one | Delivered | Not delivered |
| --- | ---: | ---: | ---: | ---: |
| `unchanged` | 857 | 72 | 37 | 35 |
| `masked` | 148 | 33 | 13 | 20 |
| `overflow_masked` | 2 | 2 | 1 | 1 |
| `overflow_cut` | 2 | 2 | 1 | 1 |

The log of arm B has 1,009 lines with `stage=mask`. The log of arm C has none. Thus the two arms ran as registered.

The next table splits the 72 pairs. Masking **changed** a pair when at least one request of its arm B run has an outcome other than `unchanged`.

| Pairs | Number | Arm A delivered | Arm B delivered | Arm C delivered | Only arm B delivered | Only arm C delivered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Masking changed no request | 38 | 24 | 24 | 24 | 0 | 0 |
| Masking changed a request | 34 | 18 | 13 | 13 | 3 | 3 |

- In 32 of the 38 pairs with no changed request, arms B and C have the same token counts in each engine call.
  The other 6 pairs differ in the token counts. Their cause is not examined.
- Each of the 34 pairs with a changed request differs in the token counts.
- In the 34 pairs, arm C delivered 5 runs fewer than arm A, the same as arm B. Masking acts only when a run has long tool results, so these pairs are not a random part.

Engine refusals for a too long context: 0 in arm B and 0 in arm C. Arm A had 1. One run of arm C ended because its context was full, with no refusal (see the next section).

## Undelivered runs by type of stop

This section is description only.

| Type of stop | Arm A | Arm B | Arm C |
| --- | ---: | ---: | ---: |
| The client ended the run, and the grader gave FAIL | 21 | 20 | 19 |
| The client ended with the exit status 1 | 1 | 0 | 1 |
| The call limit of the task | 4 | 2 | 4 |
| The token limit of the task | 4 | 13 | 11 |
| Total | 30 | 35 | 35 |

Observations:

- In 3 of the 4 token-limit runs of arm A, the final check passed. In arm B it passed in 10 of 13 runs, and in arm C in 9 of 11 runs.
  These runs count as not delivered, because they used more tokens than their limit.
- The final check passed in 45 runs of arm A, 47 runs of arm B and 46 runs of arm C.
- Arm A used 9,822,049 tokens in all runs, arm B 10,736,966 and arm C 10,553,791. The limits of the tasks are the same in all arms.
- In the arm A run with the exit status 1, the engine refused one request, because it was too long for the context. The engine still worked.
  The [fault rules](level-1-check.md#faults-gpu-cap-and-result) count such a run as not delivered and do not repeat it.
- In the arm C run with the exit status 1, the history of the run filled the context. The last request had 32,316 of the 32,768 tokens.
  The engine cut the reply after the 452 tokens that were left, and the reply had no text and no tool call. Two repairs of the endpoint failed in the same way.
  The registration counts such a run as not delivered.

Causes: this page establishes no cause. It does not show why the endpoint arms reached the token limit more frequently than the bare engine.
In the Level 1 check, with all 24 tasks, the token limit stopped 7 runs of arm A and 10 runs of arm B.

The endpoint also removes the last newline of each returned reasoning text, with masking on and with masking off.
Thus the runs of arms B and C differ from the runs of arm A before masking changes a request.
The [count for the Level 1 check](level-1-check-results.md#count-of-the-returned-reasoning-added-2026-12-16) describes this. Its effect on delivery is not established.

## The round

| Input | Value |
| --- | --- |
| Registration | `90039023992c1b7cab61eb6e0a8d6547c4186198`, 2026-12-16 at 08:18 UTC |
| Amendment of the registration | `1e352326cde19af4aee2940fe6b20b267c999078`, 2026-12-16 at 09:57 UTC |
| Harness commit and endpoint commit | `129674e17fa5586328253e2d492fc9074db1fa02` |
| SHA-256 of the program of arm B | `8d1f3aaa5e72cc13c1c99261a81dbd9abeafa61fb383b412d73860f14bd72343`, built with Go 1.26.2 |
| SHA-256 of the program of arm C | `0175a11c6d7efbaead3a022f38b1c078b3c8c1758de61dbb550dcb6576b31503`, built with Go 1.26.2 |
| First scored run | Started on 2026-12-16 at 09:58 UTC |
| Last scored run | Started on 2026-12-16 at 22:32 UTC |

- The round has 216 rows: 8 tasks, the seeds 26 to 34 and three arms. Each task and seed has one row in each arm, in the registered order.
- Before its first run, each booking compared the engine with the registration: the model file, the build, the image, the flags and the slots.
- The build data of the program of arm B name the registered commit and no changed file. Its SHA-256 is not that of the Level 1 check.
  That program is no longer stored, so the cause of the difference is not established.
- The manifest of the private records has 5,941 files, and its check passed. SHA-256 of the manifest of the private records: `3773d6eb1fc1d6c64eb4938e9bdc14a3e7b273aecfc85139afb29ee474557783`.
  The records stay private, because the development split is private.

### GPU time and cost

The booked seconds are the measured time from the start to the end of the script of each booking.

| Booking | Start on 2026-12-16 (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Preflight 1, on the development server, stopped | 09:00 | 122 | 0 |
| Preflight 2, registered suite | 09:29 | 761 | 3, with no score |
| Preflight 3, suite for the machine | 09:43 | 748 | 3, with no score |
| 1 | 09:57 | 4,555 | 21 |
| 2 | 11:14 | 4,592 | 21 |
| 3 | 12:31 | 4,927 | 24 |
| 4 | 13:54 | 4,550 | 24 |
| 5 | 15:11 | 4,933 | 24 |
| 6 | 16:35 | 5,246 | 24 |
| 7 | 18:04 | 5,636 | 24 |
| 8 | 19:40 | 4,581 | 24 |
| 9 | 20:58 | 4,520 | 24 |
| 10 | 22:16 | 1,145 | 6 |
| Total | | 46,316 | 216 scored |

The total is 12.87 GPU hours. The cap is 20 GPU hours. The proof of the rented machine used 144 more seconds, before the preflight.

The rented machine cost 2.79 dollars: 13.58 hours at 0.205 dollars for each hour. It was destroyed on 2026-12-16 at 22:42 UTC, after the last copy of the records.

## Repeated and stopped attempts

| Arm | Repeated attempts | Stopped attempts |
| --- | ---: | ---: |
| A | 0 | 1, in the preflight |
| B | 0 | 0 |
| C | 0 | 0 |

The stopped attempt was the first preflight on the development server. It was stopped because the round moved to the rented machine. It has no grade.
No scored run was stopped or repeated. No booking had an engine stop or a harness fault.

## Changes of the method

| Time (UTC, 2026-12-16) | Change |
| --- | --- |
| 09:57, before the first scored run | [Amendment of the registration](level-1-masking-check.md#amendment-before-the-first-scored-run-a-rented-machine): all runs are on one rented machine, because the disk of the development server was almost full. |
| 09:57, before the first scored run | The same amendment: the hidden tests stay on the development server, which grades the stored work folders after the last run. |
| 22:52, after the result | Counts that the registration does not ask for: the pairs with equal token counts, the pairs that only one arm delivered, and the tokens of each arm. They change no outcome. |

The first setup did not obey control 5 of Part 7, section 7.8 of the plan. The complete suite with the hidden tests was on the rented machine from 09:26 to 09:43 UTC.
One preflight group with no score used it. The suite was deleted there before the first scored run, and no scored run used it.

No registered rule changed after the first scored run.
