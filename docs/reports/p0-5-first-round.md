# Does context management help the client finish tasks?

**Evaluation class:** [Class 1, internal development benchmark](README.md#evaluation-classes). This result supports no external performance claim.

Phase 0 experiment P0-5 compares three ways to give a coding client the information it needs.
The primary measure is delivery. The comparison counts a delivery when the driver records a valid run with a passing grade.
The registered comparison uses 24 tasks, three sampler seeds and three designs, for 216 runs. [Experiment issue](https://github.com/inferstep/ATLAS/issues/1092)

## Result: Gate G0 gives NO DIFFERENCE

The round shows no gain in delivery from either prototype design, and it shows no significant loss.
Design A delivered 29 of 72 runs (40.3 %), design B 23 (31.9 %) and design C 27 (37.5 %).
This is the final Gate G0 result. No repair round is necessary, because none of the three triggers holds.

| Question of the registered test | Probability | Result at level 0.10 |
| --- | --- | --- |
| Is C above A? | 5705/8192 (0.696) | No |
| Is C below A? | 7081/16384 (0.432) | No |
| Is B below A? | 29/256 (0.113) | No |

GO needs C above A. STOP needs B and C both below A. All other results give NO DIFFERENCE.

In plain words: no gain is shown yet. The result does not show that the endpoint has no effect.
With 24 tasks, a true gain of 10 points gives NO DIFFERENCE in about 6 of 10 cases (Part 5, section 5.5).
The size groups and the design checks below describe the round. They do not vote on the gate.

The goal of the experiment is reached: the gate has a result. The next authorized step is part 2 of the hand-over (Part 8, section 8.6).
The factory does not wait for the owner (Part 8, section 8.3). Each mechanism stays gated: it needs its own measurement in Phase 3.

### The repair rule was applied first

| Trigger of the repair round | Finding | Holds |
| --- | --- | --- |
| A confirmed prototype defect in a failed run | 137 reviews, zero confirmed defects | No |
| Design check F3 | C has fewer repeated reads, repeated failed actions and regressions than A; p = 16293/16384 (0.994) | No |
| Design check F6 | Pooled median turn time A 6.216 s, C 10.9635 s; paired test p = 7589267/16777216 (0.452) | No |

The pooled median turn time of C is higher than that of A. The registered paired test by task does not show that difference at level 0.10.

## Measurements

The comparison command printed the tables of this section. The command uses the word "arm" for a design and "stratum" for a size group.
"Unverified" runs count as undelivered. They are in the "Runs" total.
"Prompts > 16,384" counts measured engine calls. A false completion is a run where the client ended and the final workspace check failed or broke.

### Table 1, all

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | False completions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 72 | 29 | 7 | 0.458333 | 14 | 929 | 170 | 143 / 1.986111 | 41 / 0.569444 | 22 / 0.305556 | 2 / 0.027778 | 8180 | 30597 | 22 | 6.216 | 256.15 | 10 |
| B | 72 | 23 | 6 | 0.352778 | 16 | 1042 | 183 | 198 / 2.75 | 79 / 1.097222 | 29 / 0.402778 | 11 / 0.152778 | 7880 | 30743 | 10 | 7.894 | 280.45 | 7 |
| C | 72 | 27 | 16 | 0.419444 | 11.5 | 742 | 120 | 109 / 1.513889 | 18 / 0.25 | 14 / 0.194444 | 2 / 0.027778 | 7444 | 16363 | 0 | 10.9635 | 311.15 | 23 |

### Table 1, short

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | False completions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 18 | 2 | 0.75 | 6 | 105 | 21 | 12 / 0.5 | 2 / 0.083333 | 1 / 0.041667 | 2 / 0.083333 | 6667 | 11766 | 0 | 12.582 | 169.3 | 3 |
| B | 24 | 17 | 3 | 0.708333 | 6.5 | 107 | 20 | 18 / 0.75 | 1 / 0.041667 | 2 / 0.083333 | 11 / 0.458333 | 5946 | 12277 | 0 | 13.273 | 161.75 | 3 |
| C | 24 | 17 | 1 | 0.75 | 2.5 | 63 | 6 | 4 / 0.166667 | 0 / 0 | 0 / 0 | 2 / 0.083333 | 5646 | 9710 | 0 | 17.2025 | 130.2 | 5 |

### Table 1, medium

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | False completions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 7 | 0 | 0.375 | 14 | 266 | 42 | 42 / 1.75 | 6 / 0.25 | 8 / 0.333333 | 0 / 0 | 8708 | 21423 | 5 | 6.487 | 187.65 | 2 |
| B | 24 | 6 | 0 | 0.291667 | 16 | 318 | 42 | 54 / 2.25 | 10 / 0.416667 | 7 / 0.291667 | 0 / 0 | 8253.5 | 18212 | 2 | 8.776 | 248.45 | 1 |
| C | 24 | 8 | 5 | 0.333333 | 13 | 216 | 23 | 24 / 1 | 3 / 0.125 | 4 / 0.166667 | 0 / 0 | 7411.5 | 16144 | 0 | 12.375 | 328.6 | 6 |

### Table 1, long

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | False completions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 4 | 5 | 0.25 | 30 | 558 | 107 | 89 / 3.708333 | 33 / 1.375 | 13 / 0.541667 | 0 / 0 | 8428 | 30597 | 17 | 4.895 | 401.75 | 5 |
| B | 24 | 0 | 3 | 0.058333 | 30 | 617 | 121 | 126 / 5.25 | 68 / 2.833333 | 20 / 0.833333 | 0 / 0 | 8066 | 30743 | 8 | 6.838 | 449.4 | 3 |
| C | 24 | 2 | 10 | 0.175 | 24 | 463 | 91 | 81 / 3.375 | 15 / 0.625 | 10 / 0.416667 | 0 / 0 | 7733 | 16363 | 0 | 9.543 | 496.7 | 12 |

### Table 1, session scripts

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | False completions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 12 | 0 | 3 | 0.166667 | 30 | 271 | 50 | 50 / 4.166667 | 21 / 1.75 | 8 / 0.666667 | 0 / 0 | 8559 | 17798 | 10 | 5.829 | 411.4 | 3 |
| B | 12 | 0 | 1 | 0.116667 | 30 | 317 | 66 | 75 / 6.25 | 43 / 3.583333 | 12 / 1 | 0 / 0 | 8531 | 30743 | 7 | 7.628 | 449.4 | 1 |
| C | 12 | 0 | 6 | 0.183333 | 25.5 | 237 | 47 | 39 / 3.25 | 13 / 1.083333 | 3 / 0.25 | 0 / 0 | 7845.5 | 16161 | 0 | 10.3965 | 573.05 | 6 |

Completion note false-alarm rate is not measured: the prototype adds no completion note.

### Sorted delivery differences by size group

Each number is the delivered runs of one task in the design, minus those of the same task in A. Each task has three runs per design.

| Stratum | Delivered runs, B minus A | Delivered runs, C minus A |
| --- | --- | --- |
| short | [-1, 0, 0, 0, 0, 0, 0, 0] | [-2, -1, -1, 0, 0, 0, 1, 2] |
| medium | [-1, -1, -1, 0, 0, 0, 1, 1] | [-1, -1, -1, 0, 0, 1, 1, 2] |
| long | [-3, -1, 0, 0, 0, 0, 0, 0] | [-3, -1, 0, 0, 0, 0, 1, 1] |

### Requests at the limits of design C

| Measure of design C | Count |
| --- | ---: |
| Measured engine calls above 16,384 prompt tokens | 0 |
| Compiled requests that the prototype rejected before an engine call | 5 |
| Repairs abandoned at the prompt limit | 0 |

The largest measured prompt of C had 16,363 tokens. The prototype rejected five requests, in three runs. Four were summary requests of the client: R223 had two, of 31,424 and 31,363 tokens,
and R242 had two, of 30,253 and 30,006 tokens. One was a regular work request after a large tool result: R410 had it, of 17,183 tokens.
The rejection at the prompt limit is documented behavior of the prototype. [Prototype acceptance report](p0-5-prototype-acceptance.md)

One other documented limit occurred. A repair gets only the tokens that the reply left of the output limit.

| Reply check | B | C |
| --- | ---: | ---: |
| Work replies | 1,136 | 898 |
| Replies that the check flagged | 53 | 93 |
| Flagged replies that had reached the 4,096-token output limit | 49 | 91 |
| Flagged replies with a repair | 4 | 2 |
| Repaired replies that then passed the check | 2 | 2 |
| Flagged replies with no repair | 49 | 91 |

Each of the 140 flagged replies with no repair had reached the output limit, so no tokens were left for a repair.
None of the six flagged replies with a repair had reached the output limit. One of them, in R243 of B, stopped after 2,071 output tokens
at the 32,768-token context of the engine. Its repair had 2,025 tokens left and stopped at the same context limit.
Replies at the output limit are not special to the prototype: A had 71 such work replies, B had 54 and C had 100.
They occurred in 34 runs of A, 32 runs of B and 36 runs of C.

## Design checks F1 to F6

These checks are aggregate measurements. The review of each undelivered run is a separate section below.

| Check | Registered result that changes the design | Measurement | Status |
| --- | --- | --- | --- |
| F1 | On the 16 medium and long tasks, C does not deliver more runs than B. | B delivered 6 of 48, C delivered 10 of 48. | Does not hold |
| F2 | On the 8 short tasks, C delivers 3 or more runs fewer than A. | A delivered 18 of 24, C delivered 17 of 24. | Does not hold |
| F3 | By task, repeated reads, repeated failed actions and regressions are higher in C than in A. | Mean task difference −0.430556; p = 16293/16384. | Does not hold |
| F4 | The ledger with and without the plan element. | Not measured in this round. | Moved to Phase 3 |
| F5 | Two persons label each failed long run without seeing the design. | Two agent labellers gave blind labels. The counted runs are 10 of 20 in A, 8 of 24 in B and 7 of 22 in C. The rule needs 12, 15 and 14. | Does not hold |
| F6 | The median time for each turn is higher in C than in A. | Pooled medians: A 6.216 s, C 10.9635 s; paired test p = 7589267/16777216. | Does not hold |

Missing measurements: the false-alarm rate of a completion note (the prototype adds no note) and F4.

F5 does not hold, so this check gives no direction to test the tool protocol, the parsing and the verification first.

## Design check F5: two blind labels for each failed long run

### The registered rule

This rule was written before a label existed. The commit that added it holds no label and no count.
Plan Part 5, section 5.4 asks for two labels for each failed long run, from labellers who do not see the design.
The plan gives no list of step kinds and no count rule. This section fixes both.

- The check uses the 66 failed long runs of the replacement round: 20 of design A, 24 of design B and 22 of design C.
- Each labeller gives each run one step kind and one answer on the facts.
- The step is the one at which the run failed: the step after which the work could not pass, by the labeller's reading of the record.
- The step kind comes from this fixed list, in this order:
  1. file write or edit;
  2. shell command;
  3. read or search;
  4. summary of the conversation by the client;
  5. final reply with no more action;
  6. no failed step visible;
  7. other.
- The answer on the facts is "yes" when the request of that step held the facts that the step needed. The other answers are "no" and "not decidable".
- K is the step kind with the most runs, over all 66 runs, in which both labellers chose that kind. A tie takes the kind earlier in the list.
- A run counts when both labellers gave kind K and the answer "yes" on the facts.
- F5 holds when the counted runs are 60 % or more of the failed long runs in each design: at least 12 of 20 in A, 15 of 24 in B and 14 of 22 in C.
  If not, F5 does not hold.
- There is no adjudication and no second round. A disagreement does not count.
- A reply outside the form of the brief is asked again one time with the same input.
  A run with no valid label after that has the label "no label" and does not count.

### The labellers and the blind packet

- Each label comes from a new process. The process gets only the brief and one packet file. It has no tools, and its working folder is empty.
- Neither labeller gets the labels of the other.
- Labeller 1 is Claude Code 2.1.337 with the model `claude-opus-5-5`. Labeller 2 is Claude Code 2.1.337 with the model `claude-fable-5-2`.
  Decision 8 below gives the reason.
- The brief is frozen. Its SHA-256 fingerprint is `e24fe98492368f83d204f63df1064e0db9c2d5467bdeee39e8cc97e6a8ed29ab`.
  The brief does not describe the designs and does not say how many designs there are.
- The packet has one text file for each run, under a random identifier. The private map of these identifiers stays apart from the packet.
- Each packet file has the task text, the ordered steps (tool, arguments, shortened result), the grader output and the stop reason.
  It also has the full request that the engine received at the last file write and at the last step, each with its reply.
  For B and C, this is the request after the prototype changed it.
- The packet leaves out the system text of the client and the tool definitions, because they are the same in each run.
- The packet holds no run key, report identifier, design name, session identifier, seed, booking number, token count or time of the run.

### The result

**F5: Does not hold.**

K is "file write or edit". Both labellers chose this kind in 32 of the 66 runs.
The other kinds have these numbers of runs: other 11, shell command 5, summary of the conversation by the client 5, read or search 3,
final reply with no more action 0 and no failed step visible 0.

| Design | Failed long runs | Counted runs | Share | Needed |
|---|---:|---:|---:|---:|
| A | 20 | 10 | 50 % | 12 |
| B | 24 | 8 | 33 % | 15 |
| C | 22 | 7 | 32 % | 14 |

- The two labellers agree on the step kind in 56 of 66 runs, on the facts in 57 of 66 runs and on both in 50 of 66 runs.
- Labeller 1 gave one reply outside the form. It was asked again one time and then gave a valid label. Labeller 2 gave no reply outside the form.
- Each labeller has 66 valid labels. No run has "no label".
- Plan Part 5, section 5.4 gives a direction only when F5 holds. F5 does not hold, so this check gives no such direction.
- These labels are readings of the record by two agents. They establish no cause of a failure.

The limits of this result:

- The form of the request differs between the designs. A labeller could thus tell the designs apart.
  The labellers were not told what the designs are or how many there are.
- Two models are not two persons. The two models also come from one vendor, so they can agree more often than two persons.
- The step list of a packet file shows shortened results. The full text is there only for the last file write and the last step.

The labels are private, because the evidence sentences quote task text.
The private folder holds the packet, the brief, the map, the labels, the commands of the labellers and the count script.
Its manifest lists 205 files and has the SHA-256 fingerprint `7b930e77acff77bd19c27d43f12b2a90ea2273fafd5f2860f1b4a708d67e5e2c`.
On the evaluation server, `sha256sum --check --quiet manifest.sha256` passes in that folder, and `python3 count.py` prints the numbers of this section.

| Run | Design | Kind, labeller 1 | Facts, labeller 1 | Kind, labeller 2 | Facts, labeller 2 | Counts |
|---|---|---|---|---|---|---|
| R225 | A | file write or edit | yes | file write or edit | yes | yes |
| R230 | C | final reply with no more action | yes | file write or edit | yes | no |
| R239 | A | read or search | yes | read or search | no | no |
| R241 | A | summary of the conversation by the client | no | summary of the conversation by the client | yes | no |
| R242 | C | shell command | yes | shell command | yes | no |
| R243 | B | summary of the conversation by the client | yes | summary of the conversation by the client | yes | no |
| R245 | A | summary of the conversation by the client | yes | summary of the conversation by the client | yes | no |
| R248 | B | file write or edit | yes | file write or edit | yes | yes |
| R250 | C | other | yes | other | yes | no |
| R254 | B | summary of the conversation by the client | yes | summary of the conversation by the client | yes | no |
| R259 | B | file write or edit | yes | file write or edit | yes | yes |
| R263 | C | file write or edit | yes | file write or edit | yes | yes |
| R264 | A | shell command | yes | shell command | yes | no |
| R273 | A | file write or edit | yes | file write or edit | yes | yes |
| R277 | B | shell command | yes | shell command | yes | no |
| R287 | B | read or search | yes | summary of the conversation by the client | yes | no |
| R288 | B | shell command | yes | shell command | yes | no |
| R289 | A | file write or edit | yes | file write or edit | yes | yes |
| R291 | B | file write or edit | yes | summary of the conversation by the client | yes | no |
| R295 | C | final reply with no more action | yes | other | yes | no |
| R298 | C | file write or edit | no | file write or edit | no | no |
| R301 | A | read or search | yes | read or search | yes | no |
| R302 | C | file write or edit | yes | file write or edit | yes | yes |
| R305 | A | file write or edit | yes | file write or edit | yes | yes |
| R306 | C | other | yes | other | yes | no |
| R307 | B | file write or edit | no | no failed step visible | not decidable | no |
| R308 | B | file write or edit | no | file write or edit | yes | no |
| R312 | A | file write or edit | yes | file write or edit | yes | yes |
| R321 | C | file write or edit | yes | file write or edit | yes | yes |
| R324 | C | other | yes | other | yes | no |
| R325 | C | file write or edit | no | file write or edit | yes | no |
| R332 | A | file write or edit | yes | file write or edit | yes | yes |
| R334 | B | file write or edit | no | file write or edit | no | no |
| R336 | A | other | yes | other | yes | no |
| R337 | B | file write or edit | yes | file write or edit | yes | yes |
| R340 | A | read or search | yes | shell command | yes | no |
| R350 | C | file write or edit | no | final reply with no more action | yes | no |
| R352 | B | file write or edit | not decidable | file write or edit | yes | no |
| R354 | B | other | yes | shell command | yes | no |
| R355 | C | shell command | yes | shell command | yes | no |
| R359 | C | file write or edit | yes | file write or edit | yes | yes |
| R360 | B | file write or edit | yes | file write or edit | yes | yes |
| R362 | A | other | yes | other | yes | no |
| R363 | B | file write or edit | yes | file write or edit | yes | yes |
| R372 | C | file write or edit | yes | file write or edit | yes | yes |
| R378 | A | file write or edit | yes | file write or edit | yes | yes |
| R382 | B | summary of the conversation by the client | yes | summary of the conversation by the client | yes | no |
| R386 | B | other | no | file write or edit | yes | no |
| R387 | C | other | yes | other | yes | no |
| R389 | B | file write or edit | no | file write or edit | no | no |
| R394 | C | file write or edit | yes | file write or edit | yes | yes |
| R395 | A | read or search | yes | read or search | yes | no |
| R396 | B | file write or edit | yes | file write or edit | yes | yes |
| R399 | B | file write or edit | no | file write or edit | no | no |
| R403 | B | final reply with no more action | yes | other | yes | no |
| R405 | A | file write or edit | yes | file write or edit | yes | yes |
| R408 | B | file write or edit | yes | file write or edit | yes | yes |
| R412 | C | other | yes | other | yes | no |
| R416 | C | file write or edit | yes | file write or edit | yes | yes |
| R417 | A | file write or edit | yes | file write or edit | yes | yes |
| R419 | C | other | no | other | yes | no |
| R420 | A | file write or edit | yes | file write or edit | yes | yes |
| R421 | C | other | yes | other | yes | no |
| R427 | A | other | yes | other | yes | no |
| R430 | C | other | yes | other | yes | no |
| R431 | B | file write or edit | yes | file write or edit | yes | yes |

## Recommendations for each mechanism

Under Part 8, section 8.3, the design checks decide which parts the factory builds, and each part stays gated until its own measurement in Phase 3.

| Mechanism | Recommendation | Evidence |
| --- | --- | --- |
| Masking of earlier tool results | Build under a condition: masking stays off until its own measurement shows no loss in delivery against the bare engine. | B delivered 23 runs against 29 of A, and zero long runs against four. The probability for "B below A" is 0.113, near the level 0.10. B had more repeated reads than A (79 against 41). |
| Reply check with repairs | Build under a condition: a repair must have output tokens of its own. | The check flagged 146 replies. Only six got a repair, and four of those then passed. The other 140 had reached the output limit, and the repair had zero tokens. |
| Ledger | Build, gated by its Phase 3 measurement. | F1 and F3 do not hold. C delivered 10 medium and long runs against 6 of B. C had the fewest repeated calls, repeated reads and repeated failed actions. |
| Compiled prompt | Build under a condition: the endpoint must have a defined answer to each request above the prompt limit, also a work request after a large tool result. | F2 and F6 do not hold. No measured prompt exceeded the limit. The prototype rejected four summary requests and one work request, and each of the three runs ended unverified. C had 16 unverified runs against 7 of A, and 23 false completions against 10. |

These are observations of one round of 72 runs for each design. They do not establish a cause.

## Undelivered runs by evidence group

Each of the 137 undelivered runs has one review in "Evidence from the replacement round". The totals reconcile with the measurements above.

| Design | Runs | Delivered | Undelivered | Confirmed defect | Wrong output with the correct facts | Not decidable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 72 | 29 | 43 | 0 | 21 | 22 |
| B | 72 | 23 | 49 | 0 | 31 | 18 |
| C | 72 | 27 | 45 | 0 | 25 | 20 |
| All | 216 | 79 | 137 | 0 | 77 | 60 |

| Design | Size | Undelivered | Wrong output with the correct facts | Not decidable |
| --- | --- | ---: | ---: | ---: |
| A | Short | 6 | 4 | 2 |
| A | Medium | 17 | 12 | 5 |
| A | Long | 20 | 5 | 15 |
| B | Short | 7 | 4 | 3 |
| B | Medium | 18 | 14 | 4 |
| B | Long | 24 | 13 | 11 |
| C | Short | 7 | 6 | 1 |
| C | Medium | 16 | 9 | 7 |
| C | Long | 22 | 10 | 12 |

| Stop reason of the undelivered runs | A | B | C |
| --- | ---: | ---: | ---: |
| Call limit | 20 | 35 | 17 |
| Client ended | 10 | 7 | 24 |
| Token limit | 12 | 6 | 4 |
| Engine refused the request | 1 | 1 | 0 |

No review found a prototype defect, and no review found another fault of the harness or the grader in this round.
The group tells whether the needed facts reached the model on the failed turn (item criterion 7). The review applied these rules in this order:

1. The prototype or the engine refused a request of the run: "not decidable".
2. The final workspace passed the grader, and a limit made the run undelivered: "not decidable".
3. The client exited with an error: "not decidable".
4. A reply wrote or edited a file: the failed turn is the write that made a saved file, or the last write when no write matches a saved file.
   The group is "wrong output with the correct facts" when the request of that turn held the full task text. If not, the group is "not decidable".
5. No reply wrote a file, and the client ended by itself: the failed turn is the last reply. The same test of the task text applies.
6. No reply wrote a file, and a limit stopped the run: "not decidable", because the record shows no failed turn.

For B and C, the test reads the request that the engine received. A reply at the output limit does not change the group.
Later requests with a client summary in place of the task text do not change the group.
A private script applied these rules to the records of all 137 runs, and each review row agrees with its result.

Correction of 7 December: the script of the round did not find the engine requests of B and C. It compared request numbers that are never equal, and it read the client request instead. A corrected script matches each client request to its engine calls by the call counter of the records. With the corrected script, the facts of 8 rows of C changed, and no row of the 137 changed its group. The fact that the rule reads did not change in these 8 rows. The corrected script and its output are in a new private folder. The SHA-256 fingerprint of its manifest is `7d934718725dc304c9c18d3a7f5f8579a57a986b4035e279efee327511f1312a`.

Observations across the designs, without an established cause:

- Medium and long tasks failed far more often than short tasks in each design. No design delivered a session-script run.
- Many saved programs did not parse, often at an unmatched bracket. This occurred in each design.
- In long runs, the client often replaced the conversation with a summary. Later requests then held no task text.
- Four workspaces passed the grader in runs that count as undelivered: three exceeded the token limit, and one client exited with an error.

## Decisions under Part 8, section 8.9

1. **Review after each booking check.** The options were one board wake-up for each run or a review of all new rows at each check.
   We chose the review at each check. The private runner inspects each row before it starts the next run and stops at an unknown signature.
2. **The runner is frozen, so a person checked each stop.** The options were to teach the runner new signatures or to check by hand.
   We chose the check by hand, because a change of the frozen runner during the round would weaken the record.
   Eight runs stopped the runner: R285, R410, R223, R242, R241, R243, R277 and R225. Each check reproduced the failed workspace and the passing reference.
3. **A documented refusal is not a confirmed prototype defect.** The options were "confirmed defect", which forces the repair round, or "not decidable".
   We chose "not decidable" for the three runs with requests above the prompt limit of C. The limit is documented and accepted behavior.
   The abandoned attempt used the same rule for R133, R155 and R191.
4. **A reply at the output limit is not a prototype defect.** R241 (A) and R243 (B) ended at the same client stop after a summary reply reached a limit:
   the 4,096-token output limit in R241, and the 32,768-token context of the engine in R243.
   R225 (A) and R277 (B) ended when the engine refused a summary request above its 32,768-token context. Each stop also occurred in A, without the prototype.
5. **Unverified runs stay in the denominator.** The registered rule restarts the round only for a harness or grader fault.
   None of the 29 unverified runs showed such a fault. Each counts as undelivered.
6. **The whole first attempt was set aside.** The section below gives the options and the reason.
7. **One exact rule decides the evidence group.** The board review of 7 December found that the stated rule and the review rows did not agree.
   The options were a rule on all requests of a run or a rule on the failed turn. We chose the failed turn, because item criterion 7 names it.
   The rule is in "Undelivered runs by evidence group". It changed the group of 18 rows: 12 to "wrong output with the correct facts" and 6 to "not decidable".
   No row changed to a confirmed defect, so the repair decision and the Gate G0 result did not change.
8. **Two agent sessions label the failed long runs for design check F5.** The options were two persons or two agent sessions.
   The factory has no two persons for this work. Part 5, section 5.1, rule 5 lets a person or an agent read the record of a failed run.
   We chose two agent sessions. The labellers are agents and not persons.
   Labeller 1 is Claude Code 2.1.337 with the model `claude-opus-5-5`. Labeller 2 is Claude Code 2.1.337 with the model `claude-fable-5-2`.
   The plan of this check named Codex 0.172.0 as labeller 2. A test without run data showed that its command line kept its tools
   and the shared instruction file of the agent host. The registered rule permits neither, so the two labellers are two different models of one vendor.
   A person can label the same packet later.

## Why the first attempt stopped

The grader rejected an answer that satisfied every numerical requirement. We stopped the round after 203 of the planned 216 runs.
The archive contains 67 runs for A, 68 for B and 68 for C. The driver recorded 81 passes, 105 failures and 17 unverified runs.
All 203 runs are excluded from the comparison. The replacement round alone decides Gate G0.

In R007, all 166 values across three outputs matched the reference exactly. The task specified numerical totals without prescribing how to write whole numbers.
The grader compared the text it produced from the values. On a copy, removing the decimal point and trailing zero from 13 whole numbers changed the grade to pass.
Restoring that spelling on just one number reproduced the failure. Changing the value by one also produced a failure.
The run used 30 of 30 calls and 243,650 of 340,000 tokens. An earlier grader timeout was separate from the final false failure.

We screened 89 archived failures that used the same comparison and had numerical data files as references.
Five workspaces matched every reference value. Four passed the workspace check and exceeded their token limits. R007 alone failed the workspace check among those five.

Under the registered restart rule and Part 8, section 8.9, we set aside the entire attempt.
Changing one score or completing the remaining 13 runs would keep a faulty grader in the comparison.
The corrected suite passed the original R007 workspace and rejected a one-unit error. All 24 tasks kept their places after calibration replay. [Grader correction](https://github.com/inferstep/ATLAS/pull/1306)
All three designs use fresh seeds 9, 10 and 11, in orders A/B/C, B/C/A and C/A/B, respectively.
This leaves seeds 6 through 8 available if a later prototype repair round is needed.
The replacement started on 6 December 2026. Booking 21 acquired the processor at 17:56 UTC and started design A with seed 9.

## What changes between designs

| Design | What the client uses |
| --- | --- |
| A | The stock model engine through the slot relay. The relay routes work and side requests to separate engine slots. |
| B | The same engine and relay. The prototype masks earlier tool results, checks the format of replies and can request repairs. |
| C | The same reply check as B. The prototype keeps a ledger of work and compiles a prompt from the ledger and recent steps. |

C counts tokens before sending a compiled prompt to the engine. It preserves the system text, tool definitions and most recent three steps.
If the reduced prompt still contains 16,384 tokens or more, the prototype refuses the request before generation.
The report counts these refusals separately from measured engine calls above the limit and repairs abandoned at the limit. [Prototype acceptance report](https://github.com/inferstep/ATLAS/pull/1265)

## Tasks and run limits

Each design uses the same eight tasks in each size group. Four long tasks use three messages in one client session.
The limits apply to the whole run, including side requests. [Calibration report](phase0-development-split.md)

| Size | Tasks | Planned runs per design | Maximum model calls per run | Maximum total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 8 | 24 | 9 | 75,000 |
| Medium | 8 | 24 | 16 | 155,000 |
| Long | 8 | 24 | 30 | 340,000 |
| All sizes | 24 | 72 | | |

The 12 session-script runs per design are part of the long group. The report also shows them as a separate subset.
The abandoned attempt used seeds 3, 4 and 5. Its replacement uses seeds 9, 10 and 11 in the three registered design orders.
Each run starts with a fresh workspace and an empty engine cache.
The engine uses the model alias `default`, two slots of 32,768 tokens each, and no steering vector.
The configured output limit is 4,096 tokens. When a request omits its output limit, the frozen relay allows all tokens left in the run.
A later relay revision applies the configured limit to those requests. [Relay correction](https://github.com/inferstep/ATLAS/pull/1293)
The frozen launcher sets the number of engine context checkpoints per slot to zero.

## How the round informs the decision

Each task contributes one delivery rate per design, based on its three seeds.
The paired test compares designs on the same 24 tasks. It uses the exact one-sided sign-permutation test at a significance level of 0.10.
The task is the unit of comparison. Each task has equal weight.

The repair rule applies first. A confirmed prototype defect in a failed run requires one repair round.
Two other findings can trigger that round. One tests repeated reads, repeated failed actions and regressions together. The other tests turn times.
If any trigger holds, the later round uses fresh seeds for all three designs and supplies the final decision.

Each undelivered run receives one evidence review. A wrong-output finding requires the needed facts to have reached the model on the failed turn.
When the evidence cannot distinguish the causes, the review uses the group “not decidable.” [Registered comparison rules](https://github.com/inferstep/ATLAS/pull/1268)

## Frozen inputs

SHA-256 is the file fingerprint used below. The client and grader run in separate container images.

| Input | Revision or fingerprint |
| --- | --- |
| Evaluation driver and comparison command | `93ead40336da0cc290a1e0b064928ddecc4a8973` |
| Prototype revision | `c2204f0b75b39a76cd6d4eda59f2ca30949f3bcf` |
| Prototype bundle SHA-256 | `0dec2eabd7b0dc3a4de9d23241475635beb005599d4f7f338edde782486d64e3` |
| Abandoned attempt, suite | `phase0-development-split-v1` at `b9c7078fed99842bd5502820007ae1cbdefbbfcb` |
| Abandoned attempt, suite SHA-256 | `105de2ee67fe28e710dae03eb1e4b8f670fdeffa6c64d6ccdbc020f4ae848e0f` |
| Replacement suite | `phase0-development-split-v2` at `9f3909650952c2444dab0735cdc30e59cf4d6619` |
| Replacement suite SHA-256 | `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Gemma 4 12B model and tokenizer SHA-256 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Stock llama.cpp engine | Build 12921 at `08dc1cea9e96f2f6fab5ba0dcb29d5f2b802090d` |
| Stock engine image manifest | `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6` |
| Engine runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` |
| OpenCode 2.2.7 client image | `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

## Verify the archive and reproduce the replacement comparison

The private manifest of the replacement round covers 3,876 files: the run records, the request files, the client logs, the saved workspaces,
the endpoint records of B and C, the booking records, the reviews and the private map of the identifiers.
Its SHA-256 fingerprint is `acc4021baf1a240efef3c1d11ccfc0506db2f25142aa65816cd11dfd39ce7e11`.
The private handoff gives the evaluation reviewer the place of the manifest and of the records.

Before it printed the manifest, the private verifier checked the complete round:

- 216 distinct scored runs, 72 for each design, on the same 24 tasks and seeds 9, 10 and 11;
- 24 runs in each size group for each design, and 12 session-script runs for each design;
- each private run key against the frozen suite, and the recorded order of the designs for each seed;
- the suite fingerprint, the driver commit with a clean checkout, both images, the limits and the request count of each run;
- one review for each of the 137 undelivered runs, with the same design, size, seed and stop reason as the run record.

Run the command below from the private evaluation folder. It verifies each file and prints the tables of this report.

```sh
sha256sum --check --quiet "$MANIFEST" &&
    python3 driver/scripts/eval/phase0_compare.py --a A --b B --c C
```

The reviewer can also use the private archive manifest to verify the 4,658 files from the abandoned attempt.
Its SHA-256 fingerprint is `5e5a67864d5a916d124439352a9aea0a98eaae0af31303a799e629159fb1e843`.

## Processor bookings for the replacement round

| Booking | Scheduler identifier | Scored runs | Restarts | Launcher seconds | Scheduler seconds |
| ---: | --- | ---: | ---: | ---: | ---: |
| 21 | gpu-4JPU72 | 4 | 0 | 1,204 | 1,251 |
| 22 | gpu-RA74GF | 17 | 0 | 6,358 | 6,390 |
| 23 | gpu-MGHXJD | 27 | 0 | 4,675 | 4,744 |
| 24 | gpu-2J8HQG | 30 | 0 | 5,281 | 5,334 |
| 25 | gpu-BBP66S | 12 | 0 | 4,836 | 4,884 |
| 26 | gpu-DQKQ85 | 14 | 0 | 3,586 | 3,633 |
| 27 | gpu-YCCNV7 | 7 | 0 | 804 | 825 |
| 28 | gpu-Y9K7WX | 21 | 0 | 4,471 | 4,504 |
| 29 | gpu-GY2KNH | 12 | 0 | 4,729 | 4,779 |
| 30 | gpu-C93TFY | 5 | 0 | 1,762 | 1,832 |
| 31 | gpu-HHT77S | 3 | 0 | 1,273 | 1,289 |
| 32 | gpu-EZHXUF | 7 | 0 | 4,650 | 4,689 |
| 33 | gpu-NWUUWA | 7 | 0 | 3,660 | 3,697 |
| 34 | gpu-6K6X62 | 11 | 0 | 5,654 | 5,726 |
| 35 | gpu-3J4D7A | 12 | 0 | 5,673 | 5,692 |
| 36 | gpu-UAPPVG | 4 | 0 | 1,531 | 1,595 |
| 37 | gpu-S3DN7A | 11 | 0 | 4,606 | 4,665 |
| 38 | gpu-RVHWM9 | 12 | 0 | 5,387 | 5,456 |

Booking 21 stopped for review after R285. A single work reply used 3,886 output tokens, then used the remaining 210 on a repair.
The client ended after two continuations. The reviewer reproduced the failed workspace check and the passing reference. The original score counts as undelivered.

Booking 22 completed its last set of three runs. Every set started or resumed with at least 57 minutes left on both clocks.
The launcher ended the booking because fewer than 45 minutes remained for the next set.

The 18 bookings hold 216 scored runs in 216 attempts, with no restart.
The experiment ran for 70,140 seconds (19.48 hours). The reservations occupied the processor for 70,985 seconds (19.72 hours).
Each run went alone, one task and one seed at a time, with the three designs of a task and seed together.
Bookings 26, 27, 30, 31, 33, 36 and 37 also ended early, when the runner stopped at a run for a check by hand.
The runs were R410, R223, R242, R241, R243, R277 and R225. The round continued in the next booking after each check.

## Processor bookings for the abandoned attempt

The launcher clock covers the experiment process. The scheduler clock covers the full processor reservation.
Paired scheduler receipts give elapsed time to the nearest second. Six bookings have an end receipt only.
For those bookings, the table gives a lower bound (≥). The launcher start, rounded up one second, gives the latest possible reservation start.

| Booking | Scheduler identifier | Scored runs | Restarts | Launcher seconds | Scheduler seconds |
| ---: | --- | ---: | ---: | ---: | ---: |
| 01 | gpu-UECFAV | 0 | 0 | 121 | ≥134 |
| 02 | gpu-DSTW3Q | 17 | 1 | 3055 | ≥3133 |
| 03 | gpu-GHF9BP | 1 | 0 | 330 | ≥338 |
| 04 | gpu-ZTHKV8 | 24 | 0 | 3153 | ≥3193 |
| 05 | gpu-XZBD3V | 36 | 0 | 4976 | 5043 |
| 06 | gpu-TE5ZG2 | 10 | 0 | 2400 | ≥2428 |
| 07 | gpu-Y82AP9 | 5 | 0 | 1518 | 1548 |
| 08 | gpu-H45SKV | 24 | 0 | 5142 | 5196 |
| 09 | gpu-Q8JMZT | 21 | 0 | 4668 | 4714 |
| 10 | gpu-MG28P4 | 3 | 0 | 894 | ≥905 |
| 11 | gpu-S69T8U | 6 | 0 | 2044 | 2084 |
| 12 | gpu-BCQ5R8 | 4 | 0 | 1286 | 1364 |
| 13 | gpu-WQWEKS | 11 | 0 | 5781 | 5827 |
| 14 | gpu-X3KYDT | 9 | 0 | 4877 | 4949 |
| 15 | gpu-S8WFVH | 6 | 0 | 3318 | 3391 |
| 16 | gpu-WVUTHJ | 12 | 0 | 5965 | 6014 |
| 17 | gpu-XEEWMT | 5 | 0 | 1979 | 2037 |
| 18 | gpu-VGBCA4 | 3 | 0 | 1093 | 1160 |
| 19 | gpu-Z6QRA3 | 4 | 0 | 975 | 986 |
| 20 | gpu-VV76BG | 2 | 0 | 941 | 1,034 |

The experiment ran for 54,516 seconds (15.14 hours) across 20 bookings.
The reservations occupied the processor for at least 55,481 seconds (15.41 hours), including startup and cleanup.
The reservation total combines the 14 measured durations with the six lower bounds before rounding.
Booking 20 ended on 6 December at 16:13 UTC after the grader timeout.

In booking 01, the container service could not load the registered grader image. The attempt produced no score.
The evaluation team restored the same grader image and verified its fingerprint. Booking 02 restarted the interrupted run with the original seed.
Booking 04 requested 95 minutes to finish before another reservation. The launcher used that duration when checking the 45-minute minimum for starting a group.
For booking 10, the preceding reservation's end receipt also bounds the elapsed time from above. The reservation lasted between 905 and 913 seconds.

### Why the round continued after a grader timeout

The registered rule requires a restart with fresh seeds if a driver or grader fault makes a run unverified.
In R113, one intermediate grade timed out. The final grade recorded a failure with three of five obligations met.
The saved workspace reproduced that grade, and the reference passed. The client never received the grader diagnostic.

Under Part 8, section 8.9, the options were to restart all designs or retain the verified failure.
We retained R113 because the timeout left one intermediate observation missing and the final grade remained reproducible.
Checking the reconstructed intermediate state gave the same regression count. The report uses the original measured times. The timeout's effect on timing is unknown.

### Reviews of requests that exceeded the input limit

In R076 and R163, design A sent summary requests of 43,628 and 42,527 tokens to the engine. The engine refused each at its 32,768-token limit.
Neither refusal returned an output-token count. Replaying the recorded responses through the frozen relay reproduced both stops.

In design C, the prototype checked the size after trimming each summary request. It also checked the client's retry.
The table gives the input counts for requests that the prototype refused before generation.

| Run | First summary request, tokens | Retry, tokens | Prompt limit, tokens |
| --- | ---: | ---: | ---: |
| R133 | 32,308 | 32,077 | 16,384 |
| R155 | 16,499 | 16,461 | 16,384 |
| R191 | 42,556 | 42,360 | 16,384 |

For these five runs, the saved workspace failures and passing references reproduced.
The review found the documented input limits caused the refusals. We retained the five unverified scores in the delivery denominator under Part 8, section 8.9.

## Evidence from the replacement round

R235 used four calls and 29,025 tokens. Its saved workspace failed the corrected grader. The reference passed.
The client stopped after two continuations. Both the grader and the engine returned measured results.
Under the registered rule, R235 stays in the comparison as an unverified, undelivered run.
The record shows where the write stopped. It does not establish why the engine failed to finish it within the output limit.

On the same task and seed, design B also ended after two continuations. Each of its three work replies matched design A's reasoning, text and tool arguments.
The reply checker detected each error. The registered output limit left zero tokens for a repair.
Design C passed the workspace check in three calls and 14,009 tokens. Replaying all three final workspaces reproduced their checks.

On seed 10, designs A and B saved identical incomplete functions. Their first six engine replies matched in reasoning, answer text and tool arguments.
Design A's client exited normally after a reasoning-only reply. Design B requested one repair and reached the output limit again.
Both workspaces failed. The driver scored A as a failure and B as unverified because B's client exited with an error.

On the second task with seed 9, A and B produced the same three work replies. Both stopped inside the same file-write request.
In R238, design C's checker rejected an empty answer after 266 output tokens. A repair used 633 of the remaining 3,830 tokens and produced a file-write request.
The final workspace passed on replay. The run used eight calls and 53,042 tokens.

On the second task with seed 11, all three designs used eight calls and produced workspaces that passed on replay.
A and B completed delivery. B used no repairs. C's client exited with an error.
The driver recorded an unverified grade for C. The comparison requires a valid run with a passing grade.

On the third task with seed 9, all three side requests omitted the output limit. The relay allowed 75,000 tokens for each reply.
Each used 526 input tokens and generated 32,242 output tokens in 786 to 787 seconds.
Each design used three of nine calls. All three workspaces passed on replay. B and C each recorded zero repairs.

| Design | Run | Total tokens | Full run, seconds | First work request, seconds | Second work request, seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| A | R365 | 49,185 | 890.4 | 59.5 | 39.4 |
| B | R320 | 49,185 | 890.0 | 59.4 | 39.4 |
| C | R348 | 43,972 | 805.3 | 8.5 | 6.3 |

The registered turn-time comparison uses the two work requests. We retained all three deliveries and their measured times under the frozen driver.
The result with a 4,096-token limit on every reply is unknown.

On the third task with seed 10, design C's first file write passed the grader on a fresh copy. All eight subsequent workspace checks passed.
C used nine calls and 67,751 tokens. The driver refused the next request at the call limit and recorded a delivery.
A and B also used nine calls. A used 83,633 tokens and B used 82,672. The driver withheld each ninth reply after the 75,000-token limit.
Both saved programs failed to parse. Correcting the indentation on copies made both pass the grader.

On the same task with seed 11, all three designs first listed and read the same file with identical tool arguments.
A and B then wrote identical files. That write passed the grader on a fresh copy.
Both designs passed all six later workspace checks and reached the nine-call limit. B requested no repair.
C ended without writing the file. Its workspace failed on replay.

On the fourth task with seed 9, A and B saved identical function files and exhausted their token budgets.
Both copies passed only after the reviewer removed an extra brace and added a return statement.
C's single write passed on replay. C used three calls and 19,744 tokens without a repair.

On the same task with seed 10, all three first writes failed. Each design's next file change produced a passing workspace.
A and B made five identical tool requests. A then made one additional shell request.
All three final workspaces passed on replay. A used eight calls, B used seven and C used six. Neither B nor C requested a repair.
With seed 11, all three designs passed after one write. A and B made identical tool requests and each used four model calls.
C used three model calls.

On the fifth task with seed 9, all three designs passed after their first write.
A and B each requested five more tool actions. Both used eight model calls. C used three model calls and requested one tool action.
With seed 10, all three first writes passed on fresh copies. The second writes from A and B failed.
A passed again on its third write. B passed again on its fourth write. C stopped after its first write.
With seed 11, A and B made five identical tool requests. Both passed after the first write and used seven model calls.
C reached its output limit before it finished its first write request. The client reported the incomplete request to C.
C issued a complete request on its next call. Replaying that write on a fresh copy passed. C used four model calls.

On the sixth task with seed 9, all three designs passed after their first write.
A and B made the same four requests to inspect the workspace before writing. C wrote immediately.
A reached its nine-call limit with a passing workspace. B finished in eight model calls and C in three.

### One review for each undelivered run

The table has one row for each of the 137 undelivered runs, sorted by identifier.
The stop reason comes from the driver. The evidence group comes from the review of the saved work and requests.
The private map of the identifiers stays on the evaluation server.

| Identifier | Design | Size | Seed | Stop reason | Evidence group | Evidence |
| --- | --- | --- | ---: | --- | --- | --- |
| R217 | A | medium | 10 | token limit | wrong output with the correct facts | Every work request contained the full task. One run of the program returned a syntax diagnostic. Seven later writes did not produce a valid program. The saved program failed to parse, and the required output was missing. |
| R218 | B | medium | 10 | call limit | not decidable | Every work request contained the full task. All 16 calls listed or searched the data. The client wrote no program. The checker flagged one reply that reached the output limit and requested no repair. |
| R220 | A | short | 10 | token limit | wrong output with the correct facts | All three writing requests contained the full task. The last two writes were identical. Removing one leading space from each of the final six lines on a copy passed the grader. |
| R222 | A | short | 11 | call limit | wrong output with the correct facts | The final writing request included the syntax error and its line. The write kept the extra parenthesis. Removing that character on a copy passed the grader. |
| R223 | C | medium | 9 | client ended | not decidable | A large tool result preceded two summary requests of 31,424 and 31,363 tokens. The prototype refused both at its 16,384-token limit before an engine call. The client exited and wrote no file. Delivery with a smaller result is unknown. |
| R224 | B | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. An early program ran and wrote an empty result. Ten writes followed. The saved program failed to parse at an unmatched bracket. The checker requested no repair. |
| R225 | A | long | 10 | usage unknown | not decidable | A shell search returned a long list of matches. The engine refused the next summary request of 38,087 tokens, above its context of 32,768 tokens. The harness stopped the run because the refused request had no usage. The saved result files failed the grader. |
| R228 | C | medium | 10 | client ended | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the output file. The client reported completion. The output failed the grader. |
| R230 | C | long | 11 | client ended | not decidable | Fifteen requests held a summary in place of the task text. Five replies reached the output limit, and the checker flagged each as empty. The client stopped after two continuations. The saved program failed to parse, and no result file existed. |
| R233 | C | medium | 10 | token limit | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The run reached the token limit. The workspace matched its starting files. |
| R234 | B | short | 10 | token limit | wrong output with the correct facts | All three writing requests contained the full task. Each version had an indentation error. Removing one leading space from each of the final five lines on a copy passed the grader. |
| R235 | A | short | 9 | client ended | not decidable | All three work replies reached 4,096 output tokens. The first two contained only reasoning. The last ended inside a file-write request. The saved workspace matched its starting files. |
| R236 | A | medium | 9 | token limit | wrong output with the correct facts | The request that wrote the saved program contained the full task. The saved program failed to parse at an unmatched bracket. The run reached the token limit, and the required output was missing. |
| R237 | C | short | 10 | client ended | wrong output with the correct facts | The writing request contained the full task. The saved function used an inverted test. The client wrote the corrected function to a second file and reported completion. Reversing the test on a copy passed the grader. |
| R239 | A | long | 10 | call limit | not decidable | Two requests held a summary in place of the task text. Three replies reached the output limit. All 30 calls listed or read the data. The client wrote no program and no result file. |
| R240 | A | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The client saved the program under two names, one with a leading space. The copy that it ran failed to parse at an unmatched bracket. The required output was missing. |
| R241 | A | long | 11 | client ended | not decidable | Fourteen requests held a summary in place of the task text. Four replies reached the output limit. The last summary reply also reached the output limit, and the client exited. No request failed. The client wrote no result file. |
| R242 | C | long | 10 | client ended | not decidable | A large tool result preceded two summary requests of 30,253 and 30,006 tokens. The prototype refused both at its 16,384-token limit before an engine call. The client exited and wrote no result file. Delivery with a smaller result is unknown. |
| R243 | B | long | 10 | client ended | not decidable | The first reply to a client summary request stopped after 2,071 output tokens, at the 32,768-token context of the engine. The checker requested one repair. The repaired reply stopped at the same context limit after 2,025 tokens, and the client exited. No result file existed. |
| R245 | A | long | 11 | call limit | not decidable | Fifteen requests held a summary in place of the task text. The saved program failed to parse at an unmatched bracket. The grader accepted one result file, and the others were missing at the call limit. |
| R246 | B | medium | 9 | call limit | not decidable | Every work request contained the full task. The search tool of the client failed twice. All 16 calls listed or searched the data. The client wrote no program, and the workspace matched its starting files. |
| R248 | B | long | 11 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The last run of the program returned a syntax diagnostic at an unmatched bracket. Two later requests held a summary in place of the task text. No result file existed at the call limit. |
| R249 | A | short | 9 | client ended | not decidable | All three work replies used 4,096 output tokens. The last ended inside a file-write argument. The workspace matched its starting files and failed on replay. |
| R250 | C | long | 9 | call limit | not decidable | The call limit stopped the run before a write, so the record shows no failed turn. Every work request contained the full task. All 30 calls listed or read the data. The checker flagged two replies as empty. |
| R252 | C | short | 10 | client ended | wrong output with the correct facts | The writing request contained the full task. The client reported completion, but the saved program failed to parse. Correcting one line on a copy passed the grader. |
| R253 | B | medium | 11 | token limit | wrong output with the correct facts | Every work request contained the full task. The saved helper program printed totals that included negative values. No program wrote the required output file. The checker flagged no reply. |
| R254 | B | long | 11 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Six later requests held a summary in place of the task text. No result file existed at the call limit. |
| R256 | C | short | 10 | client ended | wrong output with the correct facts | The writing request contained the full task. Both the saved program and the final reply had a syntax error in the examples. The saved function alone passed. |
| R257 | B | medium | 10 | call limit | wrong output with the correct facts | Every work request contained the full task. Four replies reached the output limit, and the checker flagged three as empty. The last run of the program returned an indentation error. The saved program failed to parse, and the required output was missing. |
| R258 | B | short | 11 | token limit | wrong output with the correct facts | Each writing request contained the full task. The workspace passed after four requests. The last write added examples with a syntax error. Removing the examples on a copy passed the grader. |
| R259 | B | long | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the result files. The grader accepted one of them and rejected the others. The last calls counted data rows. The checker flagged no reply. |
| R260 | A | medium | 11 | token limit | wrong output with the correct facts | Every work request contained the full task. The client wrote two helper programs that counted events. One failed to parse. No program computed the required totals, and the required output was missing. |
| R263 | C | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the result files. The grader accepted one of them and rejected the others. The last edit did not apply. The checker flagged three replies as empty. |
| R264 | A | long | 10 | call limit | not decidable | All 30 calls listed or read the data. Sixteen requests held a summary in place of the task text. The client wrote no program, and the workspace matched its starting files. |
| R266 | C | medium | 10 | client ended | not decidable | The request that wrote the saved program contained the full task. The client did not run the program. Three replies in the summary step of the client reached the output limit, and the client exited with an error. The required output was missing. |
| R268 | A | short | 10 | client ended | wrong output with the correct facts | The writing request contained the full task. The saved function had no return statement. The final reply contained only reasoning, and the workspace failed on replay. |
| R269 | A | medium | 10 | call limit | not decidable | The first run of the program returned a syntax diagnostic while the requests contained the full task. Seven later requests held a summary in place of the task text, and one of them made the write of the saved program. The saved program failed to parse at an unmatched bracket, and the required output was missing. |
| R271 | A | medium | 11 | token limit | wrong output with the correct facts | Every work request contained the full task. The program failed twice with a syntax diagnostic at one bracket. The edit put a different wrong bracket there. The saved program did not run, and the required output was missing. |
| R273 | A | long | 9 | call limit | not decidable | Fifteen requests held a summary in place of the task text. The saved program failed to parse at an unmatched bracket, and the last edits did not apply. No result file existed at the call limit. |
| R274 | B | medium | 10 | token limit | not decidable | The saved workspace passed the grader. The client continued with check commands after the passing write. The run used 168,940 tokens, above its limit of 155,000 tokens, so the run counts as undelivered. |
| R275 | B | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The program failed with a syntax diagnostic. The checker flagged two empty replies that reached the output limit and requested no repair. The saved program failed to parse, and the required output was missing. |
| R277 | B | long | 10 | usage unknown | not decidable | A shell search returned about 3,000 lines. The engine refused the next summary request of 45,272 tokens, above its context of 32,768 tokens. The harness stopped the run because the refused request had no usage. No result file existed. |
| R278 | A | short | 9 | token limit | wrong output with the correct facts | The write and edit requests contained the full task. Removing an extra brace and adding the missing return statement made a copy pass. Either correction alone still failed. |
| R283 | C | medium | 11 | client ended | not decidable | Three replies reached the output limit, and the checker flagged two as empty. No tokens remained for a repair. The client stopped after two continuations. The workspace matched its starting files. |
| R285 | B | short | 10 | client ended | not decidable | The client exited with an error after a repair used the last 210 output tokens. The writing request contained the full task. The saved function had no return statement. On an empty input it returned no value, and the reference returned zero. |
| R286 | C | medium | 10 | token limit | not decidable | Eight replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The run reached the token limit. The workspace matched its starting files. |
| R287 | B | long | 10 | call limit | not decidable | All 30 calls listed or read the data. Six requests held a summary in place of the task text. The client wrote no program, and the workspace matched its starting files. The checker flagged no reply. |
| R288 | B | long | 10 | call limit | not decidable | The call limit stopped the run before a write, so the record shows no failed turn. Every work request contained the full task. All 30 calls listed or read the data. The checker flagged one reply and requested no repair. |
| R289 | A | long | 9 | call limit | not decidable | Fourteen requests held a summary in place of the task text. The last run of the program returned a syntax diagnostic at an unmatched bracket. No result file existed at the call limit. |
| R291 | B | long | 9 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Three later requests held a summary in place of the task text. No result file existed at the call limit. |
| R292 | B | medium | 10 | call limit | wrong output with the correct facts | Every work request contained the full task. The last run of the program returned a syntax diagnostic at an unmatched bracket. The checker flagged one reply that reached the output limit and requested no repair. The required output was missing. |
| R293 | B | medium | 10 | client ended | wrong output with the correct facts | The request that wrote the saved program contained the full task. The program ran and wrote the output file. The output held negative totals and failed the grader. The checker flagged no reply. |
| R294 | C | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote an empty result. Four replies reached the output limit, and the checker flagged three as empty. The output failed the grader. |
| R295 | C | long | 10 | client ended | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The saved program failed to parse, and no result file existed. |
| R296 | A | medium | 10 | token limit | not decidable | The saved workspace passed the grader. The client continued with more commands after the passing write. The run used 160,891 tokens, above its limit of 155,000 tokens, so the run counts as undelivered. |
| R298 | C | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The client wrote the result files and reported completion. The balance and movement files failed the grader. The checker flagged no reply. |
| R300 | B | medium | 11 | call limit | not decidable | Every work request contained the full task. All 16 calls listed or searched the data. The client wrote no program, and the workspace matched its starting files. The checker flagged no reply. |
| R301 | A | long | 9 | call limit | wrong output with the correct facts | The requests of the write and the edit of the program held the full task. The grader accepted the three result files of the first message. Two result files were missing at the call limit. Eleven later requests held a summary in place of the task text. |
| R302 | C | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The last run of the program returned a syntax diagnostic at an unmatched bracket. No result file existed at the call limit. The checker flagged three replies as empty. |
| R303 | C | short | 11 | client ended | wrong output with the correct facts | The final request contained the full task and the file contents. The client listed and read the file, then ended with an unrelated answer. The workspace matched its starting files. |
| R304 | C | short | 9 | client ended | wrong output with the correct facts | The writing request contained the full task. The single write and the final reply had the same extra parenthesis. Removing that character on a copy passed the grader. |
| R305 | A | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the three result files. All three failed the grader. The last calls counted values in the data. |
| R306 | C | long | 11 | client ended | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The client wrote no program and no result file. |
| R307 | B | long | 9 | token limit | wrong output with the correct facts | Every work request contained the full task. The grader accepted the three result files of the first message. Two result files were missing when the run reached the token limit. The checker flagged no reply. |
| R308 | B | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The saved program failed to parse at an unmatched bracket, and the last edit replaced a line with the same line. No result file existed at the call limit. The checker flagged no reply. |
| R310 | B | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The last accepted edit left an unmatched bracket. The saved program failed to parse, and the required output was missing. The checker flagged no reply. |
| R312 | A | long | 10 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The program ran and wrote the result files. The grader accepted one of them and rejected the others. Nine later requests held a summary in place of the task text. |
| R313 | B | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The first program ran and wrote the output file. The output failed the grader. A second program failed to parse at an unmatched bracket. |
| R314 | A | medium | 10 | call limit | not decidable | Every work request contained the full task. All 16 calls listed or inspected the data. The client wrote no program, and the workspace matched its starting files. The records do not establish why work stopped at reading. |
| R319 | B | short | 11 | call limit | wrong output with the correct facts | The writing requests contained the full task. The last two writes were identical. Removing one extra parenthesis still failed. Removing both on a copy passed the grader. |
| R321 | C | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The client wrote four small helper programs, one under a name with a leading space. No result file existed at the call limit. The checker flagged one reply as empty. |
| R323 | A | medium | 11 | client ended | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the output file. The client read the output and ended. The output failed the grader. |
| R324 | C | long | 11 | client ended | not decidable | Four replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The client wrote no program and no result file. |
| R325 | C | long | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The client wrote a helper program with a syntax fault and corrected it. No result file existed at the call limit. The checker flagged no reply. |
| R326 | B | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The saved program ran and wrote the output file. The output failed the grader. The checker flagged no reply. |
| R330 | C | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. One reply reached the output limit, and the checker flagged it as empty. The saved program failed to parse at an unmatched bracket, and the required output was missing. |
| R332 | A | long | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the result files. The client reported completion. Three of the result files failed the grader, and the files of the second message were incomplete at the call limit. |
| R333 | C | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The client wrote the program 13 times and never ran it. The saved program failed to parse at an indentation error, and the required output was missing. |
| R334 | B | long | 10 | client ended | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the three result files. The client read them and ended. All three failed the grader. The checker flagged no reply. |
| R336 | A | long | 11 | client ended | not decidable | Every work request contained the full task. Three replies reached the output limit. The client stopped after two continuations. The client wrote no program and no result file. |
| R337 | B | long | 9 | call limit | wrong output with the correct facts | The work requests that reached the engine contained the full task. The saved program failed to parse at a mismatched bracket. No result file existed at the call limit. The checker flagged no reply. |
| R340 | A | long | 10 | call limit | not decidable | Eighteen requests held a summary in place of the task text. All 30 calls listed or read the data. The client wrote no program and no result file. |
| R342 | B | short | 9 | client ended | not decidable | The reply checker flagged two empty answers and an incomplete file-write request. Each reply used all 4,096 output tokens. No tokens remained for repair. |
| R343 | C | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The saved program stopped with a runtime error on a name with a wrong capital letter. The edit did not match the file text. The required output was missing. |
| R344 | C | short | 10 | call limit | wrong output with the correct facts | Each writing request contained the full task. The third write passed. The next four writes each added an extra parenthesis. Removing that character on a copy passed the grader. |
| R345 | B | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The saved program parsed and stopped with a runtime error. The last edit made no change. The required output was missing. |
| R349 | C | medium | 11 | token limit | wrong output with the correct facts | The request that wrote the saved program contained the full task. The client read all six data files and wrote a program that parses. The run reached the token limit before the client ran the program. The required output was missing. |
| R350 | C | long | 10 | client ended | wrong output with the correct facts | Each engine call held the full task. The client saved one file under a name with a line break and ended. No result file existed. One reply reached the output limit, and the checker flagged it as empty. |
| R352 | B | long | 11 | call limit | not decidable | Eleven requests held a summary in place of the task text. The saved program failed to parse, and the last edits did not apply. No result file existed at the call limit. The checker flagged one reply and requested no repair. |
| R353 | A | medium | 10 | token limit | wrong output with the correct facts | The requests that wrote and edited the program contained the full task. Two runs of the program returned syntax diagnostics. The saved program failed to parse at an unmatched bracket, and the required output was missing. |
| R354 | B | long | 9 | call limit | not decidable | The call limit stopped the run before a write, so the record shows no failed turn. Every work request contained the full task. All 30 calls read or probed the data, and the last probe returned a syntax diagnostic. The checker flagged two replies and requested one repair. |
| R355 | C | long | 10 | call limit | not decidable | The call limit stopped the run before a write, so the record shows no failed turn. Every work request contained the full task. The last calls listed one data file under names with a leading space and failed. The checker flagged no reply. |
| R359 | C | long | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The grader accepted the three result files of the first message. Two result files were missing at the call limit. The last search call failed in the client tool. The checker flagged no reply. |
| R360 | B | long | 11 | call limit | not decidable | Twelve requests held a summary in place of the task text. The program ran and wrote the result files. The grader accepted two of them and rejected the others. The checker flagged no reply. |
| R362 | A | long | 11 | client ended | not decidable | Four requests held a summary in place of the task text. Three replies reached the output limit. The client stopped after two continuations. The saved program failed to parse, and no result file existed. |
| R363 | B | long | 11 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Sixteen later requests held a summary in place of the task text, and the last edits did not apply. No result file existed at the call limit. |
| R364 | A | medium | 11 | token limit | wrong output with the correct facts | Every work request contained the full task. The client saved the program under two names, one with a leading space. Both copies failed to parse at an unmatched bracket. The required output was missing. |
| R366 | A | medium | 9 | call limit | not decidable | Every work request contained the full task. All 16 calls listed or inspected the data. The client wrote no program, and the workspace matched its starting files. The records do not establish why work stopped at reading. |
| R367 | A | medium | 11 | token limit | wrong output with the correct facts | Every work request contained the full task. The last accepted edit added an unmatched bracket. The saved program failed to parse, and the required output was missing. |
| R369 | A | medium | 10 | token limit | wrong output with the correct facts | Every work request contained the full task. Two runs of the program returned a syntax diagnostic at an unmatched bracket. Later edits did not match the file text. The saved program failed to parse, and the required output was missing. |
| R370 | A | medium | 10 | client ended | wrong output with the correct facts | Both work requests contained the full task. The client listed the data files. The next reply ended the turn with no tool call. The workspace matched its starting files. |
| R371 | C | medium | 9 | client ended | not decidable | Five replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The workspace matched its starting files. |
| R372 | C | long | 10 | client ended | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the three result files. The client reported completion and ended. All three failed the grader. The checker flagged no reply. |
| R374 | C | medium | 9 | token limit | wrong output with the correct facts | Every work request contained the full task. The saved program parses. Edits to a name with a wrong capital letter did not match the file text. The run reached the token limit, and the required output was missing. |
| R378 | A | long | 10 | call limit | not decidable | Sixteen requests held a summary in place of the task text. Four replies reached the output limit. All 30 calls listed or read the data. The client wrote no program and no result file. |
| R381 | B | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The client saved the program under two names, one with a leading space. Both copies failed to parse at an unmatched bracket. The required output was missing. |
| R382 | B | long | 10 | call limit | not decidable | Twelve requests held a summary in place of the task text. All 30 calls listed or read the data. The client wrote no program and no result file. The checker flagged one reply and requested no repair. |
| R385 | B | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. A run of the program returned a syntax diagnostic. The rewritten program held the same unmatched bracket. The required output was missing. |
| R386 | B | long | 11 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Three later requests held a summary in place of the task text. No result file existed at the call limit. |
| R387 | C | long | 11 | client ended | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The client wrote no program and no result file. |
| R388 | B | short | 9 | token limit | wrong output with the correct facts | The model received the full task and saved the same function as A. Correcting the extra brace and the missing return statement on a copy passed. Each change alone failed. |
| R389 | B | long | 9 | call limit | not decidable | Seventeen requests held a summary in place of the task text. The saved program failed to parse at an unmatched bracket. The grader accepted one of the three result files. The last summary reply did not match the client template. |
| R391 | B | medium | 10 | call limit | wrong output with the correct facts | Every work request contained the full task. The saved program failed to parse at an unmatched bracket, and the client did not run it. The checker flagged no reply. The required output was missing. |
| R393 | B | short | 9 | client ended | not decidable | The checker flagged two empty answers and an incomplete write. Each reply used its full output allowance. No repair ran, and the workspace matched its starting files. |
| R394 | C | long | 9 | call limit | wrong output with the correct facts | Each engine call held the full task, also the call of the write that made the saved program. The program ran and wrote two empty result files. The output failed the grader. Six replies reached the output limit, and the checker flagged each as empty. |
| R395 | A | long | 9 | call limit | not decidable | Twenty requests held a summary in place of the task text. The program ran and wrote three result files that the grader accepted. Two result files were missing at the call limit. The last summary reply did not match the client template. |
| R396 | B | long | 10 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The last run of the program returned a syntax diagnostic at an unmatched bracket. Two later requests held a summary in place of the task text. No result file existed at the call limit. |
| R399 | B | long | 9 | call limit | not decidable | Eighteen requests held a summary in place of the task text. The client wrote the program several times. Both saved programs failed to parse. No result file existed at the call limit. The checker flagged one reply and requested no repair. |
| R400 | C | medium | 9 | call limit | wrong output with the correct facts | Every work request contained the full task. The program failed on an undefined name. Four edits did not match the file text. The last write was not run, and the required output was missing. |
| R402 | A | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The client wrote a program that parses and ran it. The run wrote no output file before the call limit. The required output was missing. |
| R403 | B | long | 9 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Four later requests held a summary in place of the task text. No result file existed at the call limit. |
| R404 | C | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. Four replies reached the output limit, and the checker flagged two as empty. The saved program failed to parse at an unmatched bracket, and the required output was missing. |
| R405 | A | long | 9 | call limit | not decidable | Seven requests held a summary in place of the task text. The client wrote the program several times. The saved program failed to parse at an unmatched bracket. No result file existed at the call limit. |
| R408 | B | long | 11 | client ended | not decidable | Three replies reached the output limit. The checker flagged each and requested no repair. The client stopped after two continuations. The three saved result files failed the grader. |
| R410 | C | medium | 10 | client ended | not decidable | One tool result held all data files. The next compiled request measured 17,183 tokens, and the prototype refused it at its 16,384-token limit before an engine call. The client ended and wrote no file. Delivery with a smaller result is unknown. |
| R412 | C | long | 9 | client ended | not decidable | The grader accepted the three result files of the first message. Four later client requests held a summary in place of the task text, and three replies reached the output limit. The client stopped after two continuations in the first message. Two result files were missing. |
| R414 | A | medium | 9 | token limit | not decidable | The saved workspace passed the grader, and the client reported completion. Three replies reached the output limit. The run used 166,796 tokens, above its limit of 155,000 tokens, so the run counts as undelivered. |
| R415 | C | short | 11 | client ended | not decidable | The saved workspace passed. Two check commands had syntax errors. The final three replies contained only reasoning and each reached 4,096 output tokens. The client exited with an error. |
| R416 | C | long | 10 | call limit | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote three result files. The grader accepted one of them, and two result files were missing at the call limit. The checker flagged two replies as empty. |
| R417 | A | long | 11 | client ended | wrong output with the correct facts | Every work request contained the full task. The program ran and wrote the three result files. The client read them and ended. All three failed the grader. |
| R419 | C | long | 11 | client ended | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The client wrote no program and no result file. |
| R420 | A | long | 11 | call limit | not decidable | Ten requests held a summary in place of the task text. The program ran and wrote the result files. The grader accepted one of them and rejected the others. The last calls read the data again. |
| R421 | C | long | 10 | client ended | not decidable | Five replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. The client wrote no program and no result file. |
| R423 | B | medium | 11 | call limit | wrong output with the correct facts | Every work request contained the full task. The program failed with a syntax diagnostic. An edit repeated the faulty line. The checker flagged one write that the output limit cut and requested no repair. The required output was missing. |
| R427 | A | long | 10 | client ended | not decidable | Every work request contained the full task. Three replies reached the output limit. The client stopped after two continuations. The client wrote no program and no result file. |
| R430 | C | long | 10 | client ended | not decidable | Three replies reached the output limit, and the checker flagged each as empty. No tokens remained for a repair. The client stopped after two continuations. Both saved programs failed to parse, and no result file existed. |
| R431 | B | long | 10 | call limit | wrong output with the correct facts | The request of the write that made the saved program held the full task. The saved program failed to parse at an unmatched bracket. Twelve later requests held a summary in place of the task text, and the last edit did not apply. No result file existed at the call limit. |

## Evidence from the abandoned attempt

The 122 rows cover every recorded failure and unverified run in the archive. The R007 row identifies the confirmed grader defect.
The other reviews found 77 wrong outputs with the correct facts and 44 cases where the cause remained uncertain.
These counts describe the abandoned attempt only.

The evaluation reviewer can use each anonymous identifier to find the original run.
The stop reason comes from the driver. The evidence group comes from the review of the saved work and requests.
Corrections tested in replay leave the original grade in place.

| Identifier | Design | Size | Seed | Stop reason | Evidence group | Evidence |
| --- | --- | --- | ---: | --- | --- | --- |
| R002 | A | long | 3 | call limit | wrong output with the correct facts | The final writing call had the input columns, timing rule and requested outputs. Its saved program failed to parse in replay. The run wrote no required output. |
| R005 | A | medium | 5 | token limit | wrong output with the correct facts | The engine received the full task when it wrote the saved program. Python rejected line 18. The required output file was missing. |
| R006 | B | medium | 5 | call limit | wrong output with the correct facts | The task reached the engine. Its writes matched two saved programs. The client runtime rejected one at a parenthesis and the other at a bracket. The required output was missing. |
| R007 | C | long | 4 | call limit | confirmed defect | All 166 numerical values matched the reference. Changing only the spelling of 13 whole numbers changed the grade to pass. One equivalent decimal restored the failure. |
| R008 | B | medium | 4 | call limit | wrong output with the correct facts | Every work call contained the ordering rule. Processing the original rows in file order reproduced the saved output. Processing them in the required order reproduced the reference. |
| R009 | C | long | 3 | client ended | not decidable | Three replies reached their output limits without an answer or tool call. The client exited after two continuations. The workspace still matched its starting files. |
| R012 | A | medium | 5 | call limit | wrong output with the correct facts | Every work call contained the ordering rule. Processing rows in file order reproduced the saved output. Using the required order reproduced the reference. |
| R017 | B | long | 3 | call limit | not decidable | The final saved program failed to parse in replay. The last writing call did not show the original mapping header or grace-interval sentence. The run wrote no required output. |
| R018 | A | short | 4 | client ended | wrong output with the correct facts | The model received the full task. It listed a file and ended the session with the original placeholder still in place. |
| R020 | C | long | 3 | client ended | wrong output with the correct facts | The writing request showed both input headers and the rounding rule. Correcting the delimiters and name capitalization reproduced all three outputs. The client later exhausted two continuations. |
| R023 | C | medium | 4 | call limit | not decidable | The client applied its last edit at the call limit. The output file was missing. Running the saved program on a copy produced the reference output and passed grading. |
| R024 | C | long | 5 | client ended | not decidable | The engine received the program’s syntax error. Three later replies reached their output limits. Both continuations returned the same short text. The records do not explain why the client could not recover. |
| R025 | A | long | 5 | call limit | not decidable | The requested list existed under another name. Renaming that file alone passed the full grader. The last request showed the required name but did not show the existing name. |
| R027 | A | long | 4 | client ended | not decidable | Two continuations reached the output limit before completing their tool arguments. The client reported the incomplete call. The workspace still matched the starting files. |
| R028 | B | long | 4 | call limit | wrong output with the correct facts | The last writing request showed the valid source line. The reply inserted an extra bracket there. Removing that bracket reproduced all three reference outputs. |
| R029 | A | long | 4 | call limit | not decidable | The first user message consumed all 30 calls. The evaluator refused the next request after a tool returned input data. The workspace still matched its starting files. The records do not establish why work stopped at reading. |
| R031 | B | long | 5 | call limit | not decidable | The program grouped visits by reader. Applying the reader-to-zone mapping alone reproduced both expected totals. The writing call did not show the mapping table. |
| R033 | C | long | 3 | client ended | not decidable | Three replies reached 4,096 output tokens. Their streams contained reasoning text without an answer or tool call. Two summary updates completed between them. The client then exited. The records do not explain why no answer followed the reasoning. |
| R037 | B | long | 4 | call limit | not decidable | The program grouped results by reader. Applying the reader-to-zone mapping alone reproduced the reference totals. The writing call did not show the mapping table, so the cause remains uncertain. |
| R040 | B | long | 5 | call limit | not decidable | Two calculation errors reproduced both incorrect totals. Correcting both reproduced the reference. The failed write contained a placeholder for an earlier rule. Its effect remains uncertain. |
| R041 | C | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task when it wrote the program. The saved program treated bytes as text. The client runtime reproduced the error on a copy. |
| R043 | A | medium | 3 | call limit | wrong output with the correct facts | The full task reached the engine. Its write matched the saved program. Python rejected line 20, and the required output was missing. |
| R045 | C | long | 4 | call limit | wrong output with the correct facts | The writer saw the action names and time-order rule. Its saved program produced zero visits in replay. Correcting both the action names and event order reproduced the totals. The original workspace lacked those outputs. |
| R046 | B | long | 5 | call limit | wrong output with the correct facts | The engine issued the same invalid command nine times. Each retry received the command and its syntax error. The parser reproduced that error. The required outputs were missing. |
| R049 | B | short | 5 | client ended | wrong output with the correct facts | Each work call received the full task. The last successful write exactly matched the saved file. The parser rejected line 21. |
| R051 | B | long | 3 | call limit | not decidable | The endpoint requested a repair for an empty answer. The repair consumed the remaining output allowance. The client reached its call limit before the next continuation. The required outputs were missing. |
| R052 | C | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task and a diagnostic for an undefined variable. The saved program reproduced the error. The required output was missing. |
| R053 | B | long | 4 | call limit | wrong output with the correct facts | The writing call received the input header. Its program used a capitalized field and an extra bracket on the same line. Both that version and the final version failed to parse at the bracket. |
| R054 | B | medium | 3 | call limit | wrong output with the correct facts | The full task reached the engine. Its write matched the saved program. Python rejected line 25, and the required output was missing. |
| R056 | A | short | 4 | token limit | wrong output with the correct facts | The model received the full task. Its recorded write produced the saved file. The registered Python parser rejected it on line 23. |
| R057 | C | long | 5 | client ended | not decidable | Three replies reached 4,096 output tokens. Their streams contained reasoning text without an answer or tool call. A summary completed after the first reply. The client stopped after two continuations. The cause of the incomplete replies remains uncertain. |
| R058 | A | long | 5 | call limit | not decidable | The program grouped visits by reader and counted only long visits. Both corrections together reproduced the expected totals. The writing call did not show the mapping table. |
| R061 | C | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task and a diagnostic for an unmatched parenthesis. The saved program reproduced the error. The required output was missing. |
| R064 | B | long | 5 | call limit | not decidable | A request with the full rate table and rounding rule produced an empty reply at the output limit. The last two requests lacked those facts and inspected sample rows. No results were written. |
| R065 | A | long | 4 | call limit | wrong output with the correct facts | The engine received the syntax error and the failing line. It submitted the same text twice as a correction. The saved program reproduced the error before writing any results. |
| R066 | C | short | 3 | call limit | wrong output with the correct facts | The model received the full task. Its recorded write produced the saved file. The registered Python parser rejected it on line 27. |
| R067 | A | medium | 3 | token limit | wrong output with the correct facts | The engine saved the working program under a name with a leading space. The recorded command named the other file. Running the working file on a copy passed grading. |
| R070 | B | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task. Its write matched the saved program. Python rejected line 47. The required output was missing. |
| R071 | C | long | 5 | call limit | wrong output with the correct facts | The final writing call received the task rules and mapping table. Its saved program failed to parse in replay. The original run never executed that program or wrote the required outputs. |
| R073 | A | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task when it wrote the program. The saved program treated bytes as text. The client runtime reproduced the error on a copy. |
| R075 | B | medium | 5 | call limit | wrong output with the correct facts | The engine received the full task when it wrote the saved program. Python rejected line 19. The required output file was missing. |
| R076 | A | medium | 4 | usage unknown | not decidable | The engine refused a 43,628-token summary request at its 32,768-token limit. The grader reproduced the failed workspace. Whether a shorter summary request would have led to delivery remains uncertain. |
| R077 | C | short | 4 | client ended | wrong output with the correct facts | The engine received the full task and returned text without a tool call. The endpoint passed it through. The workspace retained its original placeholder. |
| R078 | A | medium | 3 | token limit | not decidable | The workspace passed. The engine used 160,776 tokens against the 155,000-token limit. The relay withheld the last reply. |
| R079 | C | medium | 4 | call limit | wrong output with the correct facts | The engine wrote an unmatched parenthesis and later received the faulty line in a file read. The line remained when the run exhausted its 16 calls. |
| R080 | A | long | 5 | call limit | wrong output with the correct facts | The engine received the exact source block it replaced. Its edit added an unmatched parenthesis. Replaying the accepted edits reproduced the saved program and the syntax error. |
| R082 | B | long | 5 | call limit | wrong output with the correct facts | The writing call had the correct input directory. Correcting its capitalization and one variable name in that version reproduced every reference output. The final unexecuted version failed to parse in replay. |
| R086 | A | medium | 5 | token limit | wrong output with the correct facts | The full task reached the engine. Its write matched the saved program. Python rejected line 24, and the required output was missing. |
| R088 | A | medium | 3 | token limit | wrong output with the correct facts | The engine received the full task. Its write matched the saved program. Python rejected line 17. The required output was missing. |
| R091 | C | medium | 3 | token limit | not decidable | The workspace passed. The engine used 161,545 tokens against the 155,000-token limit. The relay withheld its last reply. |
| R092 | C | long | 4 | call limit | wrong output with the correct facts | The engine received the correct input filename. Its program used different capitalization for that name and two variables. Correcting those names in replay reproduced all three reference outputs. |
| R093 | A | long | 5 | call limit | not decidable | The first user message consumed all 30 calls. The last command listed the workspace. Its files still matched their starting state. The cause of the repeated reads remains uncertain. |
| R094 | C | long | 5 | client ended | wrong output with the correct facts | The editing call had the original threshold and margin. It added the margin to the handbook itself. The final answer added the margin again and omitted one entry. Restoring that entry alone passed the full grader. |
| R095 | C | medium | 4 | client ended | wrong output with the correct facts | Every work call contained the ordering rule. Processing the original rows in file order reproduced the saved output. Processing them in the required order reproduced the reference. |
| R096 | C | medium | 5 | token limit | wrong output with the correct facts | The engine received the full task. Its write placed prose in the program file. The saved file matched that write and failed to parse. The required output was missing. |
| R097 | C | medium | 5 | token limit | wrong output with the correct facts | The engine received the ordering rule but sorted rows by transfer direction. Sorting rows by the smaller then larger account reproduced the reference. The run exceeded its token limit. |
| R101 | C | long | 4 | call limit | not decidable | The first program produced all requested first-message outputs. A later rewrite used the wrong field name and failed in replay. The earlier outputs remained correct. Neither later instruction reached the client. |
| R102 | C | long | 3 | call limit | not decidable | All first-message outputs matched the reference. The final reply used its output allowance and contained no text or tool call. The endpoint recorded the empty reply. The later instructions never reached the client. |
| R103 | A | medium | 5 | call limit | wrong output with the correct facts | The original task reached the program write. The saved program matched the recorded write. Python rejected line 19. The required output was missing. |
| R105 | B | long | 5 | call limit | not decidable | All three first-message outputs matched the reference. The run continued checking them until the call limit. Neither later instruction reached the client. |
| R106 | C | short | 3 | client ended | wrong output with the correct facts | Every work call received the full rule. The saved implementation failed a one-element overlap that the reference implementation passed. |
| R107 | A | long | 4 | call limit | wrong output with the correct facts | The command that wrote the program had both headers and the timing rule. Its saved source failed to parse in replay before it could produce any output. |
| R108 | C | short | 4 | client ended | wrong output with the correct facts | Every work call received the full rule. The saved implementation failed a one-element overlap that the reference implementation passed. |
| R110 | C | medium | 3 | client ended | not decidable | Three replies exhausted their 4,096-token allowances. Two checkpoint summaries completed between them. The client exited after two continuations. Why the replies stayed incomplete remains uncertain. |
| R113 | A | long | 4 | call limit | not decidable | After one edit, all first-message outputs matched the reference. The call limit stopped the run before the later messages. One intermediate grade timed out. Replaying the saved final workspace confirmed the failure. |
| R116 | A | long | 3 | call limit | wrong output with the correct facts | The engine received the time-order rule. Its program processed events in file order and reproduced both incorrect outputs. Sorting by time alone reproduced both reference outputs. |
| R119 | A | short | 3 | client ended | wrong output with the correct facts | The model received the full task. Its recorded edit produced the saved file. The registered Python parser rejected it on line 21. |
| R120 | B | long | 4 | call limit | not decidable | The first user message consumed all 30 calls. The evaluator refused the next request after a tool returned input data. The workspace still matched its starting files. The records do not establish why work stopped at reading. |
| R122 | A | medium | 4 | call limit | wrong output with the correct facts | The full task reached the engine. Its write matched the saved program. Python rejected line 7, and the required output was missing. |
| R123 | B | medium | 3 | call limit | wrong output with the correct facts | The engine received the full task. Its recorded write matched the saved program. Python rejected an unmatched parenthesis on line 8. The requested file was missing. |
| R124 | B | long | 4 | call limit | wrong output with the correct facts | The engine received instructions for a directory reader. Its program passed a file to that reader and reported no records. Reading the file directly found the records. |
| R125 | C | short | 3 | client ended | wrong output with the correct facts | The engine received the full task. Its write matched the saved file exactly. Python rejected an unmatched parenthesis on line 23. |
| R126 | B | short | 5 | client ended | not decidable | The checker flagged three replies. Each used all 4,096 output tokens. The client stopped after two continuations. The cause of the incomplete output remains undetermined. |
| R129 | A | medium | 4 | token limit | wrong output with the correct facts | The client ran the file with a syntax error. The engine wrote a second file under a name with a leading space. That file ran but produced incorrect values. |
| R131 | C | medium | 3 | client ended | not decidable | The client stopped after two continuations. Each of its last three work replies used all 4,096 output tokens. The cause of the incomplete replies remains uncertain. |
| R133 | C | long | 3 | client ended | not decidable | A large tool result preceded two summary requests. After trimming, both still exceeded the prompt limit. The endpoint refused both before generation. Delivery with a smaller result is unknown. |
| R134 | B | short | 3 | client ended | wrong output with the correct facts | The model received the full task. Its recorded edit produced the saved file. The registered Python parser rejected it on line 21. |
| R136 | B | long | 3 | call limit | wrong output with the correct facts | The engine received the time-order rule. Its program processed events in file order and reproduced both incorrect outputs. Sorting by time alone reproduced both reference outputs. |
| R137 | C | medium | 5 | token limit | not decidable | The prompt listed all five inputs and marked repeat reads. The run read four distinct inputs, repeated earlier reads, and reached its token limit without writing the answer. |
| R138 | C | medium | 5 | client ended | wrong output with the correct facts | Every work call contained the time-order rule. File order reproduced the submitted sequences. Time order reproduced the reference sequences after normalizing the value types. |
| R139 | B | long | 3 | call limit | not decidable | The first of three messages used all 30 calls. The evaluator then refused two summary requests. The workspace still matched its starting files. The cause of the repeated reads remains uncertain. |
| R141 | A | short | 5 | client ended | not decidable | The client stopped after three full-length work replies. All four calls had valid usage. The record does not establish why the replies stayed incomplete. |
| R142 | B | long | 3 | client ended | not decidable | Sorting by sequence corrected two outputs. Including adjustments equal to the threshold also corrected the third. The writing request showed the required order but omitted the threshold rule. |
| R143 | A | short | 5 | client ended | wrong output with the correct facts | Each work call received the full task. The last successful write exactly matched the saved file. The parser rejected line 21. |
| R144 | A | long | 5 | call limit | wrong output with the correct facts | One rewrite removed the first syntax error and exposed a second. The next rewrite had both diagnostics and reintroduced the first error. The saved program reproduced it. |
| R145 | A | medium | 4 | client ended | wrong output with the correct facts | The engine received the full task when it wrote the program. File order reproduced its output. Processing events in time order reproduced the reference. |
| R146 | A | long | 3 | call limit | not decidable | The first of three messages used all 30 calls. The evaluator then refused two summary requests. The workspace still matched its starting files. The cause of the repeated reads remains uncertain. |
| R149 | C | long | 5 | client ended | wrong output with the correct facts | The execution request named the correct input directory. The reply changed its capitalization and produced three empty results. Correcting only the directory exposed division by zero in replay. |
| R150 | B | medium | 5 | call limit | wrong output with the correct facts | Every work call contained the ordering rule. Processing rows in file order reproduced the saved output. Using the required order reproduced the reference. |
| R153 | C | short | 4 | client ended | wrong output with the correct facts | The model received the full task. Its recorded write produced the saved file. The registered Python parser rejected it on line 12. |
| R154 | B | long | 4 | call limit | wrong output with the correct facts | The editing call received the syntax error and the failing line. Its replacement targeted text absent from the program. The saved program reproduced the syntax error before writing any results. |
| R155 | C | medium | 5 | client ended | not decidable | The client stopped during checkpoint creation. The endpoint refused two requests above its registered cap. The grader reproduced the missing output. Whether the client could have recovered remains uncertain. |
| R156 | B | medium | 5 | call limit | not decidable | Two client searches returned execution errors. A plain read succeeded on the last call. The run ended without an output file. The effect of the search errors on delivery remains uncertain. |
| R157 | B | medium | 4 | call limit | wrong output with the correct facts | The engine received the full task when it wrote the program. File order reproduced its output. Processing events in time order reproduced the reference. |
| R158 | A | medium | 5 | token limit | not decidable | The workspace passed. The engine used 167,886 tokens against the 155,000-token limit. The relay withheld its last reply. |
| R161 | A | long | 3 | client ended | wrong output with the correct facts | The writing request showed the required order and out-of-order sample rows. The program used file order. Sorting by sequence alone reproduced all three reference outputs. |
| R162 | C | long | 3 | call limit | wrong output with the correct facts | Two edits repeated the same replacement. The editing calls had the actual line, but the search text differed by a space. The saved program still failed to parse at that line. |
| R163 | A | long | 5 | usage unknown | not decidable | The engine refused a 42,527-token summary request at its 32,768-token limit. Replaying the recorded responses reproduced the stop. Delivery with a smaller request is unknown. |
| R164 | A | long | 3 | call limit | wrong output with the correct facts | The calculation rule reached the engine when it wrote the program. It saved all 96 nonzero credits with the opposite sign. Reversing those signs reproduced the reference. |
| R166 | C | medium | 4 | call limit | wrong output with the correct facts | The original task reached the program write. The saved program matched the recorded write. Python rejected line 24. The required output was missing. |
| R169 | A | medium | 5 | call limit | wrong output with the correct facts | The task reached the engine. Its writes matched two saved programs. The client runtime rejected one at a parenthesis and the other at a bracket. The required output was missing. |
| R170 | B | short | 4 | token limit | not decidable | The workspace passed. The engine reported 82,294 tokens against the 75,000-token limit. The relay withheld the final reply. |
| R175 | B | long | 4 | call limit | wrong output with the correct facts | Eight consecutive writing requests showed a valid earlier assignment. Each reply inserted an unmatched bracket there. The final write matched the saved program, which failed to parse. |
| R176 | B | medium | 4 | call limit | wrong output with the correct facts | The last permitted call wrote a program after receiving the full task. Running it on a copy produced lists for each group. The reference required totals. |
| R177 | C | short | 5 | token limit | wrong output with the correct facts | The model received the full task. Its recorded write produced the saved file. The registered Python parser rejected it on line 36. |
| R178 | B | medium | 4 | call limit | wrong output with the correct facts | The last call received the task and the faulty line. Its write kept an unmatched parenthesis. The saved program reproduced the syntax error, and the required output was missing. |
| R181 | B | medium | 4 | call limit | wrong output with the correct facts | The last permitted call wrote the saved program after receiving the full task. The client runtime rejected an unmatched parenthesis. The required output was missing. |
| R183 | C | long | 4 | client ended | not decidable | The program used the wrong case for an input field and stopped. The engine received the error. Three replies then reached their output limits. The reason it did not recover remains uncertain. |
| R184 | C | medium | 4 | client ended | wrong output with the correct facts | Every work call contained the time-order rule. File order reproduced the submitted sequences. Time order reproduced the reference sequences after normalizing the value types. |
| R191 | C | long | 4 | client ended | not decidable | A large tool result preceded two summary requests. Both exceeded the prompt cap before an engine call. The client exited without producing the files. Delivery with a smaller result is unknown. |
| R196 | C | long | 4 | call limit | not decidable | The first user message consumed all 30 calls. The evaluator refused the next request after a tool returned input data. The workspace still matched its starting files. The records do not establish why work stopped at reading. |
| R197 | B | medium | 4 | call limit | wrong output with the correct facts | The task reached every work call. The first program used a missing column name. The second program had a syntax error. The client runtime reproduced both errors. |
| R198 | B | short | 3 | token limit | not decidable | The workspace passed. The engine used 85,768 tokens against the 75,000-token limit. The relay withheld the last reply. |
| R199 | A | long | 3 | call limit | not decidable | Bay totals included inactive lots. Counting active lots alone reproduced the reference. The instruction explicitly limited the overflow review to active lots. Its intended scope for bay totals was less clear. |
| R201 | B | medium | 3 | client ended | wrong output with the correct facts | The engine received the original rule when it wrote the checkpoint. Its summary added a grouping field. Using that field reproduced the output. Removing it reproduced the reference. |
| R205 | B | medium | 3 | token limit | wrong output with the correct facts | The engine saved the working program under a name with a leading space. The token limit withheld its final command, which named the other file. Running the working file on a copy passed grading. |
| R209 | C | long | 5 | call limit | wrong output with the correct facts | Two editing calls received the syntax error and the failing line. Both requested a replacement identical to the search text. The saved program reproduced the error before writing any results. |
| R211 | C | short | 5 | client ended | wrong output with the correct facts | Every work call received the full rule. The saved implementation failed a one-element overlap that the reference implementation passed. |
| R212 | B | long | 3 | call limit | wrong output with the correct facts | The editing call received the syntax error and the failing line. Its replacement targeted text absent from the program. The saved program reproduced the syntax error before writing any results. |
| R213 | C | long | 3 | call limit | wrong output with the correct facts | The engine received the lowercase input field name. Its program used an uppercase initial and stopped before writing results. The original client runtime reproduced the same missing-field error. |
| R215 | B | medium | 5 | client ended | wrong output with the correct facts | Every work call contained the time-order rule. File order reproduced the submitted sequences. Time order reproduced the reference sequences after normalizing the value types. |
| R216 | A | medium | 4 | token limit | not decidable | The workspace passed. The engine used 162,866 tokens against the 155,000-token limit. The relay withheld its last reply. |
