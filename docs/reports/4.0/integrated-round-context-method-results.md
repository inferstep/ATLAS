# Results of the integrated round of the context method

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-26. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.5 and 3b.6, Part 5, section 5.7, and Part 8, section 8.2 of the 4.0 plan.
This page gives the result of the [registered round](integrated-round-context-method.md). The registration defines the terms.

**Outcome of the primary comparison, `layer1` against `off`: No difference.**
Permitted sentence: "The round does not show that Layer 1 delivers more than Level 1."

**The outcome No difference does not exclude a useful gain.** The registered [power table](integrated-round-context-method.md#power) shows this limit.
It also does not show that the two arms are equal: `layer1` delivered five runs fewer than `off`. This difference did not reach the limit of the registered test for harm.

- `bare` is the engine with no endpoint. `off` is Level 1, the product default. `layer1` is Level 1 with `CompiledPrompt` and `SessionScope`.
- The round has 162 runs: 18 session scripts, the seeds 85, 86 and 87, and three arms.
- The arm `full` did not run, because the harm replay of its [index and rank](session-index-replay-results.md) gave HARM before the round.
  So `layer1` against `off` is the primary comparison. `layer1` against `bare` takes the place of comparison (d).

## Count before and after the round

This count gives the scripts with an undelivered run of Level 1 in which the endpoint would send a packet. The rule needs four or more scripts.

| Stored runs | Runs | Undelivered runs with a packet | Scripts with such a run |
| --- | ---: | ---: | ---: |
| Before the round, the first set | 36 | 10 | 5 |
| Before the round, the second set | 36 | 7 | 4 |
| **After the round, the runs of `off`** | 54 | 10 | **6** |

- `TestContextMethodReplay` made the count after the round from the runs of `off`, on the processor and with no model call. It passed.
- In the runs of `layer1`, a packet acted in 15 of the 18 scripts, and a card or a session rule in 13.
- So the round tested the method, and the outcome is not Not tested.

## Results

| Measure | `bare` | `off` | `layer1` |
| --- | ---: | ---: | ---: |
| Delivered runs, of 54 | 20 | 25 | 20 |
| Delivered scripts, of 18 | 10 | 10 | 11 |
| Delivered runs in the 12 older scripts, of 36 | 20 | 25 | 20 |
| Delivered runs in the 6 newer scripts, of 18 | 0 | 0 | 0 |
| GPU seconds of the runs | 18,869 | 17,475 | 19,607 |
| Delivered runs for each GPU hour | 3.82 | 5.15 | 3.67 |

| Comparison | p, `layer1` above | p, `layer1` below | Recovered runs | Harmed runs | Mean difference of the delivery rate | 95 % interval |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `layer1` against `off` | 0.9688 | 0.1250 | 2 | 7 | -0.0926 | -0.2222 to +0.0185 |
| `layer1` against `bare` | 0.6172 | 0.6172 | 6 | 6 | +0.0000 | -0.1111 to +0.1296 |

- `layer1` against `off`: one script has more delivered runs in `layer1` (script 3), and four scripts have fewer (scripts 4, 6, 7 and 9).
- The relative change of delivered runs for each GPU hour is -28.7 % against `off`, with the 95 % interval from -45.6 % to -8.7 %. Against `bare` it is -3.8 %, from -30.6 % to +43.6 %.
- The compute guard is met. The GPU seconds for each 1,000 generated tokens of `layer1` are 0.986 times those of `off`.
- `layer1` used 12.2 % more GPU seconds than `off` for its 54 runs.
- `layer1` against `bare` can support a claim only after a Gain of `layer1` against `off`. There is no such Gain, so this page makes no claim from it.
- `off` against `bare` is descriptive only: 25 against 20 delivered runs.

**The 6 newer scripts show nothing about the method.** No arm delivered one of their 54 runs, so they cannot show a gain or a loss.
In the [calibration](development-split-v4-calibration.md), the bare engine also delivered none of their 12 runs, and each reference solution passed.
In 50 of the 54 runs here, exactly one requirement of the script was not met.
Each of the 6 scripts has one requirement that none of its nine runs met, in any arm. This page gives no cause for it.

### Runs that are not delivered

These numbers are the sums of the rows and the columns of the class tables in the [full output](#full-output-of-the-calculation-block). They have no test and no outcome.

| Class | `bare` | `off` | `layer1` |
| --- | ---: | ---: | ---: |
| error | 4 | 0 | 0 |
| delivered | 20 | 25 | 20 |
| correct work that a limit ended | 0 | 0 | 0 |
| false claim | 21 | 25 | 26 |
| limit on wrong work | 9 | 4 | 8 |

### The four records of C1

The [registration](integrated-round-context-method.md#the-four-records-of-c1) gives the counting rules.

| Record | `bare` | `off` | `layer1` |
| --- | ---: | ---: | ---: |
| Turns | 1,737 | 1,927 | 1,955 |
| Missing names | 4 | 17 | 18 |
| Turns with a missing name | 4 | 10 | 10 |
| Failed calls in these turns | 0 | 0 | 2 |
| Files read again | 0 | 0 | 16 |
| Packets | 0 | 0 | 306 |
| Characters of all packets | 0 | 0 | 2,134,109 |
| Tokens of a request with a packet, median | — | — | 10,953.5 |
| Tokens of a request with a packet, largest | — | — | 16,369 |

The log of `layer1` has 310 packet lines for these 306 requests. For three requests, the endpoint called the engine two or three times.

## The two checks of the second amendment

The eight last runs of the round used a second machine. The [second amendment](integrated-round-context-method.md#second-amendment-before-anybody-read-a-grade) fixed two checks before anybody read a grade.
They do not change the registered outcome.

**The outcome depends on one run.** In script 16 with the seed 87, `layer1` ran on the rented machine, and the two base arms ran on the development server.
The table gives the result for both possible grades of the base run. In the round, neither base run was delivered.

| Base run of script 16, seed 87 | p, `layer1` above | p, `layer1` below | Outcome |
| --- | ---: | ---: | --- |
| `off`, not delivered (the result of the round) | 0.9688 | 0.1250 | No difference |
| `off`, delivered | 0.9844 | 0.0781 | Harm |
| `bare`, not delivered (the result of the round) | 0.6172 | 0.6172 | none, this comparison has no outcome of its own |
| `bare`, delivered | 0.7188 | 0.5000 | none |

So the result of the primary comparison is near the limit for Harm. No run of script 16 was delivered in the round, in any arm.

**GPU seconds for each 1,000 generated tokens.**

| Runs | `bare` | `off` | `layer1` |
| --- | ---: | ---: | ---: |
| All 162 runs | 22.453 | 23.312 | 22.988 |
| Without the eight runs | 22.325 | 23.247 | 22.918 |
| The eight runs on the development server | 24.778 | 24.978 | 24.819 |

The development server was slower. Without the eight runs, `layer1` is still 0.986 times `off`, so the compute guard gives the same result.

## Consequence

The [table of the registration](integrated-round-context-method.md#consequences) gives the consequence of no Gain in the primary comparison:

- `CompiledPrompt`, `SessionScope`, `SessionRank` and `SessionRecall` stay off, and they stay eligible for an integrated test. No default changes.
- The next step is a search for the cause by [loss class](integrated-round-context-method.md#loss-classes). The [cause search](context-method-loss-classes.md) established no cause of the harmed runs.
- Issue #1195 stays open, because the arm `full` did not run.

**Nothing is removed.** Rule 2 of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) looks at the upper bounds of the two intervals against `off`.
Both are below the smallest useful gains: +0.0185 is below +0.03, and -8.7 % is below +5 %.
But the rule also needs a cause search that finds no repairable defect, and that search is the next step. It also needs all required partner parts to be active, and `SessionRank` and `SessionRecall` were off.

## Checks by hand

| Check | Result |
| --- | --- |
| The two registered blocks have their registered SHA-256 | Passed. `count_acts.py` and `calculation.py` come from the registration page with no change |
| One harness commit and one endpoint program | Passed. All 162 rows have the commit `e9caa69b589ca5ca21622417616ef8a078cda9c8`. The SHA-256 of the program starts with `15aaa529` in each block |
| Same environment of the two endpoint processes, except `ATLAS_CONTEXT_METHOD`, `HOME`, the key file and the port | Passed in each of the six blocks of runs |
| Two engine slots and no steering vector | Passed in each block |
| The engine image and the model file of the registration | Passed in each block |
| `SessionScope` has the position of the amendment | Passed. It is on in `layer1`: 208 of its 310 packet lines have a card |
| No packet in `off`, and no old region in `layer1` | Passed. The log of `off` has 0 packet lines, and 0 of the 310 packet lines of `layer1` have an old region |
| GPU hours of 40 or less | Passed. The rented machine ran for 18.0 hours, with the setup and the smoke check. The two bookings on the development server have 0.9 hours |
| The calculation block after each block of runs | Passed. It stopped with "The round is not complete" and "The checks of these runs passed." |
| No early grade | Passed. Nobody read a grade or opened `harness.log` before the last run |
| The home grading | Passed. All 162 rows have the final grade and the SHA-256 of the registered suite. No grade ended with a grader error or a time limit |

The first scored run started on 2026-12-25 at 14:04:55 UTC, after the first amendment. The last one started on 2026-12-26 at 12:52:42 UTC.

## Machines, repeated runs and client exits

**The round used two machines.** The registration asks for one machine. The [second amendment](integrated-round-context-method.md#second-amendment-before-anybody-read-a-grade) gives the reason, and it was public before anybody read a grade.

| Machine | Runs | Use |
| --- | ---: | --- |
| Rented virtual machine, GeForce RTX 5060 Ti with 16 GB, 180 W | 154 | The smoke check and the first 154 runs of the registered order |
| Development server, GeForce RTX 5060 Ti with 16 GB, 150 W | 8 | The last eight runs of the registered order, all with the seed 87 |

- At 06:40 UTC on 2026-12-26, the program that limits the cost of our rented machines counted a wrong amount. It ended the machine at 06:46 UTC.
- The rented machine cost 3.07 dollars.

**One run was repeated.** It is the `bare` run of script 16 with the seed 87. The end of the rented machine cut it, so it had no row. Its first attempt is kept apart.

One more block of runs ended after 15 seconds, before a run started. The harness refused the access mode of a copied folder.
The mode was corrected, and the next block did the eight runs. The records count this block as a second moved attempt of the same run, but no request was sent.

In 11 runs, the client ended with the exit code 1. By the [fault rules](integrated-round-context-method.md#faults), these runs count, and they were not repeated.

| End of the run | `bare` | `off` | `layer1` |
| --- | ---: | ---: | ---: |
| After one or more replies that were cut at the output limit | 4 | 0 | 0 |
| At the token limit of the run | 2 | 2 | 3 |

## Parts on, off and not built in the round

The [table of the registration](integrated-round-context-method.md#parts-that-are-on-off-and-not-built) names all parts. The round used the commit of the first amendment, and no part changed during the round.

- **On in `off` and in `layer1`:** `FormChecks`, `Masking`, `ReturnCutReasoning`, `AgentSlot`, `SessionSlots` and the parts with no switch. The saved start of a session had no folder, so it did not act.
- **On in `layer1` only:** `CompiledPrompt` and `SessionScope`.
- **Off in both:** `SessionRank`, `SessionRecall`, `EvidenceChain`, the loop checks, the candidate step and each other part with the state "off".
- **Not built:** the path prior, the working set and the relatedness record.

The [pipeline inventory](pipeline-inventory.md) gives the state of each part on `dev` now. The round tested no part that came after its commit.

## Limits of the result

- The [limits of the registration](integrated-round-context-method.md#limits) apply. The 18 scripts are development tasks.
- **The result is for Layer 1 as one unit.** It does not show which part helps or harms.
- **The full method was not tested.** The harm replay of the [index and rank](session-index-replay-results.md) gave HARM, so the arm `full` and the recall did not run.
  A [repaired index](session-index-repaired-replay-results.md) gave NO HARM after the first amendment. This does not change the arms of the round.
- **An open risk stays.** The [replay of the task cards and the session rules](session-scope-replay-results.md) gave NO HARM with the earlier form of the packet.
  Nobody tested them for harm together with the present form. No harm replay was inconclusive.
- **Two machines are a limit.** In script 16 with the seed 87, `layer1` ran on the rented machine, and `bare` and `off` ran on the development server.
- Do not compare the times of this round with times of other rounds.
- While parts are not built, the round makes no statement about ATLAS as a whole.

## Full output of the calculation block

The registered block ran two times after the grading, on the processor of the development server and with the option `--without-full`. **Both runs gave the same output, byte for byte.**
This is the output, unchanged. Its SHA-256 is `d4dee0318df6a1d302787e4e13b8485ee0fcd07f59f30c910e5091617f2a0d4f`.

```text
Validity checks: passed. Arms: bare, off, layer1. Runs: 162.

### Count after the round, on the runs of off

| The method would send | Runs | Undelivered runs | Scripts with such an undelivered run |
| --- | ---: | ---: | ---: |
| a packet | 23 | 10 | 6 |
| a card or a session rule | 17 | 6 | 5 |
| an old region | 14 | 6 | 5 |
| a recall | 0 | 0 | 0 |

### Scripts in which a part acted

layer1: a packet 15, a card or a session rule 13, an old region 0, a recall 0

### Arms, all: 18 scripts

| Measure | bare | off | layer1 |
| --- | --- | --- | --- |
| Runs | 54 | 54 | 54 |
| Delivered runs | 20 | 25 | 20 |
| Delivered scripts | 10 | 10 | 11 |
| GPU seconds | 18869.237 | 17474.699 | 19606.63 |
| Generated tokens | 840401 | 749610 | 852897 |
| Prompt tokens | 18100012 | 20895227 | 20513109 |
| Model calls | 1784 | 1995 | 2028 |
| Wall seconds | 20482 | 19526.1 | 21693.4 |
| Median turn (s) | 4.476 | 4.033 | 4.377 |
| GPU s / 1,000 generated tokens | 22.452659 | 23.311721 | 22.988274 |
| Delivered runs / GPU hour | 3.815735 | 5.150303 | 3.672227 |
| Delivered scripts / GPU hour | 1.907867 | 2.060121 | 2.019725 |

### Arms, older: 12 scripts

| Measure | bare | off | layer1 |
| --- | --- | --- | --- |
| Runs | 36 | 36 | 36 |
| Delivered runs | 20 | 25 | 20 |
| Delivered scripts | 10 | 10 | 11 |
| GPU seconds | 13259.067 | 13491.969 | 14569.446 |
| Generated tokens | 595956 | 580290 | 636984 |
| Prompt tokens | 11244413 | 14784697 | 13543129 |
| Model calls | 1109 | 1372 | 1341 |
| Wall seconds | 14218 | 14846.7 | 15895.8 |
| Median turn (s) | 4.817 | 4.2055 | 4.708 |
| GPU s / 1,000 generated tokens | 22.248399 | 23.25039 | 22.872546 |
| Delivered runs / GPU hour | 5.430246 | 6.670635 | 4.941849 |
| Delivered scripts / GPU hour | 2.715123 | 2.668254 | 2.718017 |

### Arms, newer: 6 scripts

| Measure | bare | off | layer1 |
| --- | --- | --- | --- |
| Runs | 18 | 18 | 18 |
| Delivered runs | 0 | 0 | 0 |
| Delivered scripts | 0 | 0 | 0 |
| GPU seconds | 5610.17 | 3982.73 | 5037.184 |
| Generated tokens | 244445 | 169320 | 215913 |
| Prompt tokens | 6855599 | 6110530 | 6969980 |
| Model calls | 675 | 623 | 687 |
| Wall seconds | 6264 | 4679.4 | 5797.6 |
| Median turn (s) | 4.169 | 3.72 | 3.829 |
| GPU s / 1,000 generated tokens | 22.950643 | 23.521911 | 23.329693 |
| Delivered runs / GPU hour | 0 | 0 | 0 |
| Delivered scripts / GPU hour | 0 | 0 | 0 |

### The four records of C1

| Record | bare | off | layer1 |
| --- | --- | --- | --- |
| turns | 1737 | 1927 | 1955 |
| missing names | 4 | 17 | 18 |
| turns with a missing name | 4 | 10 | 10 |
| failed calls in these turns | 0 | 0 | 2 |
| files read again | 0 | 0 | 16 |
| packets | 0 | 0 | 306 |
| characters of the packets | 0 | 0 | 2134109 |
| median tokens of a request with a packet | n/a | n/a | 10953.5 |
| most tokens of a request with a packet | n/a | n/a | 16369 |

### layer1 against off

Pairs: 54. Delivered in both: 18. In no arm: 27.
Recovered, delivered in layer1 only: 2. Harmed, delivered in off only: 7.
Scripts with more delivered runs: [3]
Scripts with fewer delivered runs: [4, 6, 7, 9]

| Class in off (rows), in layer1 (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 0 | 0 | 0 | 0 |
| delivered | 0 | 18 | 0 | 4 | 3 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 2 | 0 | 21 | 2 |
| limit on wrong work | 0 | 0 | 0 | 1 | 3 |

Mean difference of the delivery rate of a script: -0.0926, 95 % interval -0.2222 to +0.0185
Relative change of delivered runs for each GPU hour: -0.2870, 95 % interval -0.4561 to -0.0868
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): True
p, layer1 above off: 0.9688. p, layer1 below off: 0.1250.
GPU seconds for each 1,000 generated tokens, layer1 divided by off: 0.986. Equal compute: True. Guard met: True.

### layer1 against bare

Pairs: 54. Delivered in both: 14. In no arm: 28.
Recovered, delivered in layer1 only: 6. Harmed, delivered in bare only: 6.
Scripts with more delivered runs: [7, 8, 12]
Scripts with fewer delivered runs: [5, 6, 9, 11]

| Class in bare (rows), in layer1 (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 3 | 0 | 0 | 1 |
| delivered | 0 | 14 | 0 | 2 | 4 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 1 | 0 | 18 | 2 |
| limit on wrong work | 0 | 2 | 0 | 6 | 1 |

Mean difference of the delivery rate of a script: +0.0000, 95 % interval -0.1111 to +0.1296
Relative change of delivered runs for each GPU hour: -0.0376, 95 % interval -0.3060 to +0.4360
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False
p, layer1 above bare: 0.6172. p, layer1 below bare: 0.6172.

### off against bare

Pairs: 54. Delivered in both: 15. In no arm: 24.
Recovered, delivered in off only: 10. Harmed, delivered in bare only: 5.
Scripts with more delivered runs: [4, 7, 8, 9, 12]
Scripts with fewer delivered runs: [3, 5, 11]

| Class in bare (rows), in off (columns) | error | delivered | correct work that a limit ended | false claim | limit on wrong work |
| --- | --- | --- | --- | --- | --- |
| error | 0 | 4 | 0 | 0 | 0 |
| delivered | 0 | 15 | 0 | 2 | 3 |
| correct work that a limit ended | 0 | 0 | 0 | 0 | 0 |
| false claim | 0 | 1 | 0 | 20 | 0 |
| limit on wrong work | 0 | 5 | 0 | 3 | 1 |

Mean difference of the delivery rate of a script: +0.0926, 95 % interval -0.0556 to +0.2593
Relative change of delivered runs for each GPU hour: +0.3498, 95 % interval -0.0965 to +1.1498
Both upper bounds are below the smallest useful gains (+0.03 and +0.05): False
This comparison of off with bare is descriptive only.

### Outcomes

Outcome of the primary comparison, layer1 against off: No difference
Permitted sentence: The round does not show that Layer 1 delivers more than Level 1.
```
