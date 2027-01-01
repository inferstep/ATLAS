# A rented RTX 5070 Ti against the RTX 5060 Ti: speed and cost of valid runs

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-30, before the rental. The results come in a later commit.
The [results](#results) came on the same day.
A changed rule gets a dated amendment on this page. Its commit comes before the first call that it affects.

Our registered tests run on an RTX 5060 Ti: the card of the development server, or a rented machine with the same card.
The RTX 5070 Ti is a faster card with the same memory size and a higher price. Nobody measured it with our work.

## Question

Which of the two cards gives the most completed valid runs for each dollar?

The page makes no claim about the quality of ATLAS. The tasks and the seed were used before, and no arm is compared with another arm.

## Terms

| Term | Meaning |
| --- | --- |
| Valid run | A complete row by the [fault rules of the integrated round](integrated-round-small-parts.md#faults). The task can be delivered or not delivered. A client exit after a reply of the model counts. |
| Infrastructure error | A fault of the machine or of the harness. Its row is not a valid run. Its time and its cost still count. |
| Block time | The sum of `wall_s` of all rows of the 24 tasks. It includes the rows with an infrastructure error. |
| Steady value | The valid runs for each hour of block time, divided by the price for each hour. |
| Suitable offer | An offer that is free at the time of a search and obeys each [offer rule](#the-offer-rules). |
| Setup time | The time from the rental start in the ledger to the end of the two proof requests, with all images on the machine. |
| End time | The time from the stop of the work programs to the end of the rental in the ledger. It holds the last copy of the records. |
| Idle time | The minutes in which the use of the card is under 5 percent. The machine writes the use one time each minute. |

The ledger is the private list of all our rentals. A private program writes it. This program also stops a machine at its limits.

## The cap

- At most 8 rental hours and 3 dollars in total, for at most two machines.
- At most 0.30 dollars for each hour.
- The setup, the storage, the traffic and each failed start count.
- The search for an offer takes at most 72 hours. It starts after the commit of this section.
- A second machine is rented only when the first one fails. It gets only the hours and the dollars that are left.

## The offer rules

An offer must obey each of these rules. They are the rules of the rental program on 2026-12-30.

- The rental service verified the host.
- The machine has one RTX 5070 Ti with 16 GB, and the offer has virtual machines.
- It has at least 4 processor cores, 16,000 MB of memory and 100 GB of disk space.
- Its network has at least 500 Mbit/s in each direction.
- The offer lasts at least 8 hours and costs at most 0.30 dollars for each hour, with the storage.

The search takes the cheapest suitable offer. It writes the count and the prices of the suitable offers of each search.

## The proof for another card type

The [check of a rented machine](rented-gpu-worker-check.md) has its rule for machines with one card type, the RTX 5060 Ti.
Another card type can give other replies, because its arithmetic can differ in the last digits. This section is the rule for another card type.

1. The two proof requests with seed 1 run first.
2. Then the list of 101 requests runs with seed 1040. It runs to its end, also when the two proof replies are equal.
3. The inputs, the comparison and the conditions of the outcomes are those of the check of a rented machine.

| Outcome | Result for the card type |
| --- | --- |
| IDENTICAL | The card type is permitted. |
| VALID, NOT IDENTICAL | The card type is permitted. |
| FAIL | The use of the machine ends, and the machine is destroyed. |

- When the card type is not identical, its first valid machine becomes the reference for later machines of that type.
  Then the old rule applies inside one card type: a later machine with other replies than its reference is not used.
- One comparison never mixes runs of two card types.

## The fixed work

The work runs in this order, on one machine:

1. The two proof requests.
2. The list of 101 requests with seed 1040.
3. The speed command.
4. The block of 24 tasks.

**The speed command.** It is the command `speed` of [the measurement of several model calls](multi-call-cost.md#the-parallel-speed-speed), at its method commit `97ab332ab25ba21fd6fdf62ecebe0ee73d1add34`.
The engine has 2 slots of 32,768 tokens, as in that measurement. There are three runs with one stream and three runs with two streams.

```sh
python3 scripts/research/multi_call_cost.py speed --engine "$ENGINE" --folder "$FOLDER"
```

**The block.** It is one part of the [integrated round with the small parts](integrated-round-small-parts.md):

- The arm is `level1`. The harness and the endpoint come from the commit `c4504a6903530ed369d0a1021fa734886c80aedc`.
- The seed is 88. One run ends before the next one starts. The engine serves no other work.
- The 24 tasks of the development split run in the order of this table. The harness erases the slots of the engine before each run.

| Length | Tasks |
| --- | --- |
| Short | d01 d02 d04 d05 d07 d08 d09 d10 |
| Medium | d11 d12 d13 d14 d15 d17 d18 d19 |
| Long | d21 d22 d23 d25 d26 d27 d29 d30 |

A run with an infrastructure error stops the block. The run is repeated only with a written reason, and never for its grade.

**The fixed inputs.** The programs check these values before the first call:

| Input | SHA-256 or identifier |
| --- | --- |
| Engine image | `2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Client image | `4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Endpoint program | `607a1b3e835e1ec6ba4292b11b44283cee09dc287e81dbcc43895142625a971f` |
| Suite with the hidden tests, only at home | `36e9c791653960e9e96989895d046cedde9f7777727591f494ece2dea2eeb3d5` |
| Suite on the rented machine, without the hidden tests | `0ca30107dbbbca3e02d2ef3795069693566fcdc353ece7c2c278246586d9703e` |

The rented machine gets no hidden test, no reference solution, no sealed task and no secret of ours.
The check on that machine tests nothing and packs each work folder. The grading runs at home after the last run.

## The comparison data of the RTX 5060 Ti

The RTX 5060 Ti gets no new run. These values were stored before the rental.

**The block.** The [integrated round with the small parts](integrated-round-small-parts.md) ran the same 24 tasks in the arm `level1`, on one rented RTX 5060 Ti. Each seed has 24 valid runs.

| Seed | Wall time, seconds | Generated tokens | Wall seconds for each 1,000 generated tokens |
| ---: | ---: | ---: | ---: |
| 88 | 6,216 | 227,404 | 27.34 |
| 89 | 6,520 | 235,799 | 27.65 |
| 90 | 6,413 | 238,870 | 26.85 |
| 91 | 6,034 | 212,124 | 28.44 |
| Mean | 6,296 | 228,549 | 27.57 |

- The mean wall time gives 13.72 valid runs for each hour.
- The price of that machine was 0.2052 dollars for each hour. Thus the steady value is 66.9 valid runs for each dollar.
- The engine worked in 88.6 percent of the wall time (`gpu_s` by `wall_s`). A faster card cannot make the other part shorter.

**The rental.** These values come from the ledger and the setup log of that machine:

| Value | RTX 5060 Ti |
| --- | ---: |
| Rental | 81.1 hours, 16.64 dollars |
| Setup time | 63 minutes |
| End time | 15 minutes |
| Mean use of the card | 70 percent |
| Idle time | 1,172 minutes |
| Cost of the billed traffic | Below 0.01 dollars |

The idle time of this rental includes 87 minutes after the last run. A fault of a script kept the machine then, and not the card.

**The speed.** The values come from the [measurement of several model calls](multi-call-cost.md#the-parallel-speed), on the engine with 2 slots. Each value is the median of its calls or runs.

| Value | RTX 5060 Ti |
| --- | ---: |
| Prompt tokens for each second, one stream | 1,535 |
| Generated tokens for each second, one stream | 45.2 |
| Generated tokens for each second in total, two streams | 75.6 |

The card of the speed measurement is the home card with a power limit of 150 W.
The rented card of the block had a power limit of 180 W. Thus the speed values and the block values come from two cards.

## The decision rule

1. **The speed ratio.** It compares the RTX 5070 Ti with the mean of the four stored seeds, in two ways:
   - The valid runs for each hour of block time, divided by 13.72.
   - 27.57, divided by the wall seconds for each 1,000 generated tokens. The seconds are the block time. The tokens are those of the valid runs.

   The lower ratio decides. A run with fewer tokens is shorter on each card, so one ratio alone can mislead.
2. **The value of the RTX 5070 Ti.** It is 13.72 times the lower ratio, divided by the price for each hour.
3. **Clearly better.** The RTX 5070 Ti is clearly better when its value is at least 10 percent above 66.9 valid runs for each dollar, at the price paid.
   The page also gives the result at the median price of the suitable offers seen. Each offer counts one time in the median.
4. **The maximum price** of the RTX 5070 Ti is 0.2052 dollars times the lower ratio. It is never above the limit of the rental program.
   At this price, the two cards give the same count of valid runs for each dollar.
5. **Not clearly better.** Then the page compares the offers of other cards with virtual machines at that time.
   A card without our measurement can only be the next card to measure. The recommendation for longer rentals stays with a measured card.

An incomplete block gives no "clearly better". The page then gives the values of its valid runs against the same tasks of the stored seeds, and says that the pilot is not complete.

The page also gives the valid runs for each dollar of a rental of 72 hours.
The hours of the runs are 72 hours less the setup time and the end time. The cost is 72 times the price, and the cost of the traffic.

**No measurement.** When no suitable offer comes in 72 hours, or when two machines fail, the page says so with the counts and the prices.
It then gives no speed of the RTX 5070 Ti. The RTX 5060 Ti stays the card for rentals, with its measured cost.

## The limits that are known before the rental

- There is one machine for each card, and one seed on the RTX 5070 Ti.
- The pilot copies far fewer records than the stored round. Thus its end time is shorter than that of a long rental.
- The two machines have different host processors. The part of the wall time without the engine depends on them.
- In the stored round, runs of two other arms were between the `level1` runs. In this pilot, the `level1` runs follow each other.
- The recorded requests of the list and the work folders go to a rented host. The data is deleted before the machine is destroyed.

## Amendment of 2026-12-30: the other cards on offer

The project owner ordered this addition after the start of the rental and before the first result. It changes no rule above and no call of the pilot.

- The page compares the other cards on offer at the time of the pilot in each case, also when the RTX 5070 Ti is clearly better.
  A later rental then has a second choice when no RTX 5070 Ti is free.
- An offer of another card must obey the offer rules above, but not the card and the price limit. The card has 16 GB or more.
- The comparison gives the valid runs for each dollar, the speed and the total time of the 24 tasks. A value without our measurement has the mark "estimate".
- The estimate of the speed ratio is 1 / (0.114 + 0.886 × 448 / B). B is the published memory bandwidth of the card in GB/s.
  The RTX 5060 Ti has 448 GB/s, and its engine worked in 88.6 percent of the wall time.
  The estimate changes only the engine part of the time. It is rough, because the prompt speed also depends on the processor of the card.
- The page also gives this estimate for the RTX 5070 Ti (896 GB/s) beside its measurement. The difference shows how good the estimate is.
- The search does not continue after its registered 72 hours. When it gives no measurement, the page says what is known.
  The best other card then gets its own pilot, with its own registration before its rental.

## Results

Added on 2026-12-30, after the last call. No registered rule changed.

**The RTX 5070 Ti is clearly better.** It gives 101 valid runs for each dollar, and the RTX 5060 Ti gives 66.9. That is 52 percent more.
It ended the 24 tasks in 57 minutes. The RTX 5060 Ti needs 105 minutes.

| Event | Time on 2026-12-30, UTC |
| --- | --- |
| Commit of the rules, `fc480fe024da04d3ca6b96e69663933cf8167c17` | 14:22:15 |
| Start of the search | 14:29:42 |
| Start of the rental in the ledger | 14:50:25 |
| Commit of the amendment, `971e2fd88445b541cdca72647aeecb271459df16` | 15:19:29 |
| Start of the first engine for the proof | 15:19:49 |
| End of the block | 17:05:59 |
| End of the rental in the ledger | 17:08:06 |

### The proof

**The outcome is VALID, NOT IDENTICAL.** The card type is permitted. Its runs never mix with runs of the RTX 5060 Ti in one comparison.
This machine is now the reference for later machines with an RTX 5070 Ti.

| Seed | Replies | Different replies | Engine errors | Failed writes | SHA-256 of the rows |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 2 | 2 | 0 | 0 | `3fd2d63e2305b51dce5314a04206b8a23549b3a84e83173cc67eb59c025912bc` |
| 1040 | 101 | 98 | 0 | 0 | `50ab0a4e0a4c2a22af45dbd8a636f19c318fbd52db2793cba26b0462202643e2` |

| Property | RTX 5070 Ti | RTX 5060 Ti of the stored block |
| --- | --- | --- |
| Memory of the card | 16,303 MiB | 16,311 MiB |
| Power limit | 300 W | 180 W |
| Driver | 580.95.05 | 580.95.05 |
| Host processor | Xeon E5-2699 v4, 42 processors for the machine | Xeon E5-2699 v4, 21 processors for the machine |

Thus one registered limit was not correct: the two machines have the same processor model. Only the count of the processors differs.

The programs checked each hash of the [fixed inputs](#the-fixed-work) before the first call, and each one was equal.
These are the engine image, the model file, the client image, the endpoint program and the suite without the hidden tests.
The home server checked the suite with the hidden tests, and it used the registered grader image.

### The two cards

| Value | RTX 5070 Ti | RTX 5060 Ti | Source |
| --- | ---: | ---: | --- |
| Price for each hour, dollars | 0.2278 | 0.2052 | Ledger |
| Valid runs of the block | 24 of 24 | 24 of 24 for each seed | Rows of the block |
| Wall time for the 24 tasks, seconds | 3,403 | 6,296 | Rows, `wall_s` |
| Generated tokens | 207,709 | 228,549 | Rows |
| Part of the wall time with the engine at work | 84.2 % | 88.6 % | Rows, `gpu_s` by `wall_s` |
| Valid runs for each hour of block time | 25.39 | 13.72 | Calculated |
| Wall seconds for each 1,000 generated tokens | 16.38 | 27.57 | Calculated |
| **Valid runs for each dollar, by the decision rule** | **101.4** | **66.9** | Calculated |
| Prompt tokens for each second, one stream | 3,042 | 1,535 | Speed command |
| Generated tokens for each second, one stream | 83.2 | 45.2 | Speed command |
| Generated tokens for each second in total, two streams | 134.3 | 75.6 | Speed command, with the [corrected formula](multi-call-cost.md#the-changes-of-the-method) |
| Mean use of the card in the rental | 62 % | 70 % | Ledger |
| Idle time | 37 of 138 minutes | 1,172 of 4,866 minutes | Ledger |
| Setup time | 30.5 minutes | 63 minutes | Ledger and setup log |
| End time | 2 minutes | 15 minutes | Ledger and run log |
| Cost of the billed traffic, dollars | 0.00 | Below 0.01 | Bill of the rental service |

The values of the RTX 5060 Ti are the stored values of [the comparison data](#the-comparison-data-of-the-rtx-5060-ti). The seeds are 88 to 91 there, and 88 here.

### The decision

1. The ratio of the valid runs for each hour is 25.39 / 13.72 = 1.85. The ratio of the wall seconds is 27.57 / 16.38 = 1.68. The lower ratio decides: 1.68.
2. The value is 13.72 × 1.683 / 0.2278 = 101.4 valid runs for each dollar.
3. This is 52 percent above 66.9. The limit for "clearly better" is 10 percent.
4. The median price of the suitable offers is the same 0.2278 dollars, because the search saw only one offer.
5. The two cards give equal value at 0.345 dollars for each hour. The limit of the rental program is lower, so **the maximum price is 0.30 dollars for each hour**.

**A rental of 72 hours**, with the measured setup time, end time and traffic of each card:

| Value | RTX 5070 Ti | RTX 5060 Ti |
| --- | ---: | ---: |
| Hours of runs | 71.5 | 70.7 |
| Valid runs | 1,650 | 970 |
| Cost, dollars | 16.40 | 14.77 |
| Valid runs for each dollar | 100.6 | 65.7 |

The valid runs of the RTX 5070 Ti use the lower ratio. With the end time of the RTX 5060 Ti, its value is 100.3.

### The offers of the RTX 5070 Ti

The search ran 19 times in 21 minutes. It found no suitable offer 18 times, and one suitable offer the last time, at 0.2278 dollars for each hour.
Thus the time until the rental was 21 minutes. This is one short search, so it does not show how long a later search takes.

### The other cards on offer

This is the comparison of the [amendment](#amendment-of-2026-12-30-the-other-cards-on-offer), from two lists of offers at 15:18 and 16:31 UTC.
No RTX 5070 Ti was free in the two lists. Only the RTX 5060 Ti and the RTX 5070 Ti have our measurement. **Each other value for runs and time is an estimate.**

| Card | Suitable offers | Lowest price for each hour | Speed ratio | Valid runs for each dollar at the lowest price | Minutes for the 24 tasks |
| --- | ---: | ---: | ---: | ---: | ---: |
| RTX 5070 Ti, measured | The rented one | 0.228 | 1.68 | 101 | 57 |
| RTX 5060 Ti, measured | 2 / 2 | 0.205 / 0.205 | 1.00 | 67 / 67 | 105 |
| RTX 5080, estimate | 3 / 2 | 0.257 / 0.406 | 1.90 | 101 / 64 | 55 |
| RTX 3090, estimate | 6 / 5 | 0.358 / 0.218 | 1.86 | 71 / 117 | 56 |
| RTX 5090, estimate | 5 / 6 | 0.713 / 0.758 | 2.98 | 57 / 54 | 35 |
| RTX 4090, estimate | 12 / 15 | 0.601 / 0.499 | 1.97 | 45 / 54 | 53 |
| RTX 4060 Ti, estimate | 4 / 4 | 0.214 / 0.214 | 0.67 | 43 / 43 | 157 |

The lists also had offers of the RTX 4000 Ada, RTX A4000, L40, L40S, RTX 6000 Ada and RTX PRO 6000. The page gives no estimate for them.

- The estimate for the RTX 5070 Ti is a ratio of 1.80. The measured ratios are 1.68 and 1.85, so the estimate was near for this card. It can be worse for a card of another generation.
- The low prices of the RTX 5080 and the RTX 3090 were single offers, and each one was in only one of the two lists.
  At the median price of each list, the estimates are 64 and 63 for the RTX 5080, and 62 and 60 for the RTX 3090.

### The recommendation

- **First choice:** a verified RTX 5070 Ti with a virtual machine, at up to 0.30 dollars for each hour.
- **Second choice:** the RTX 5060 Ti at about 0.21 dollars. It is the only other card with our measurement. At the median price of its offers it gives 63 valid runs for each dollar.
  The best estimates of the other cards at their median prices are about the same.
- **Next card to measure:** the RTX 5080 or the RTX 3090, when one is on offer at up to 0.30 dollars. Each one can halve the total time.
  It needs its own registration and proof first.

### The cost and the limits

The pilot had one rental of 2.29 hours. It cost 0.52 dollars of the permitted 3 dollars, with the setup, the storage and the traffic.

- There is one machine for each card, and one seed on the RTX 5070 Ti. The four seeds of the RTX 5060 Ti differ by up to 8 percent in wall time.
- The other [limits that were known before the rental](#the-limits-that-are-known-before-the-rental) stay.
- The page does not compare the grades of the two cards.
