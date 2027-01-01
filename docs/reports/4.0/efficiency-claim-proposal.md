# Proposal: a separate efficiency claim for the proof run

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

This page answers one research question: is a separate, registered efficiency claim of the proof run justified?
The claim is: ATLAS needs less GPU time than the bare engine, and it does not deliver clearly less.
The page fixes the rule of such a claim before any result of the proof run exists. The project owner decides.

The proof run is the comparison of ATLAS with the bare engine on sealed tasks (Part 7 of the 4.0 plan).
Its **primary test** is the capability test: does ATLAS deliver more tasks?
This page changes nothing in Gate G4, in the pass rule of Part 7, section 7.7, or in decision D5 (Part 7, section 7.12).
It also does not hold up the registration of the capability test ([#1206](https://github.com/inferstep/ATLAS/issues/1206)).

## Short answer

1. **The claim is valid as a question.** Its rule can be exact, and it cannot weaken the capability test.
2. **The claim is not justified for the planned proof run.** There are three reasons:
   - **The power is too low.** With equal delivery and a true saving of 10 %, the claim passes in 19 % to 29 % of the cases.
   - **The expected saving is not stable.** One arm with only the base mechanisms used 7 % fewer GPU seconds. A larger configuration used 2 % more.
   - **An early stop can end the run first.** At equal delivery, a look stops 24 % to 92 % of the runs. The exact rule of the look decides this number.
3. **The compute is still worth a report.** The run measures it at no extra cost.

## Terms

- **Bare**: the coding client uses the model engine directly. **ATLAS**: the client uses the ATLAS endpoint.
- **Arm**: all runs with ATLAS, or all bare runs.
- **Pair**: the two runs of one task with the same seed, one in each arm.
- **Delivered run**: the harness gives the status `ok` and the grade `pass`.
- **Point**: one percentage point of the delivery rate.
- **Interval**: the 95 % two-sided interval of the bootstrap over tasks ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md#bootstrap-interval-definition)).
- **Saving**: 1 minus the GPU seconds of ATLAS divided by the GPU seconds of bare.
- **Non-inferiority margin**, or **margin**: the largest loss of delivery that the claim still permits.
- **Power**: the chance that a test passes when the effect is real.

## The decision

**For the claim**

- A user with one graphics card gets the time back. The same work in less GPU time has a value, also without more delivered tasks.
- The proof run measures all inputs of the claim. The claim needs no extra run.
- The claim has its own rule, and a pass never counts as a capability gain.

**Against the claim in the planned run**

- The planned size is made for a gain in delivery. To show "not clearly less" with a margin of 3 points needs about four to seven times as many tasks.
- The development data do not show a stable saving. See [The evidence today](#the-evidence-today).
- The looks stop a run when a capability gain is no longer probable. That is exactly the case in which the efficiency claim has its own value.
- In the [calibration](../confirmation-split.md#what-the-counts-show), 357 of 400 bare runs stopped at the limit of generated tokens. Two runs at the same limit cost about the same, so such pairs hide a saving.

An efficiency claim does not replace the capability test. When the capability test fails, a passed efficiency claim changes nothing at Gate G4.

**What can change this decision.** The final configuration of ATLAS can show a saving on development tasks, with an interval above zero.
If that result exists before the registration merges, the rule below is ready. The low power at equal delivery stays.

## The rule of the claim

The rule is complete, so that a later registration can use it without a new choice. All its numbers come before any result of the proof run.

### Margin: 3 points

The margin is **3 points of delivery**. The reason is the value of a delivery, not the power:

- ADR 0027 sets 3 points as the smallest useful gain. A loss of that size is then the smallest loss that matters. A claim of "not clearly less" must exclude it.
- ADR 0027 also says that a user does not notice 2 points in daily work.
- A margin of 5 points equals the release floor of decision D5. The project would then call a loss "not clearly less" and call a gain of the same size a success.

The next table shows the largest permitted loss, together with the minimum saving of 5 %. It gives the change of the delivered runs for each GPU hour.

| Bare delivery rate | Margin 3 points | Margin 5 points | Saving that balances a loss of 3 points | Saving that balances a loss of 5 points |
| --- | ---: | ---: | ---: | ---: |
| 20 % | -10.5 % | -21.1 % | 15.0 % | 25.0 % |
| 40 % | -2.6 % | -7.9 % | 7.5 % | 12.5 % |
| 60 % | 0.0 % | -3.5 % | 5.0 % | 8.3 % |

With 5 points, the user can lose work for each GPU hour at each of the three rates. With 3 points, the user loses nothing at 60 %, and loses work at the lower rates.
So a pass does not say that ATLAS delivers more for each GPU hour.

Below 20 %, a loss of 3 points is more than 15 % of all deliveries. So the claim is **not tested** when the bare arm of the proof run delivers less than 20 %.

### Compute measure

One measure decides: **the total GPU seconds of ATLAS divided by the total GPU seconds of bare**, for the same tasks and seeds.
All other numbers of the table describe the result and decide nothing.

| Quantity | For each run | For each delivered run | Fields of `runs.jsonl` |
| --- | --- | --- | --- |
| GPU seconds (hours: divided by 3,600) | The time in which the engine works on one or more model calls of the run | The total of the arm, divided by its delivered runs | `gpu_s` |
| Generated tokens | The sum over all model calls of the run | The same division | `generated_tokens` |
| Prompt tokens | The sum over all model calls of the run, also the tokens that the engine took from its cache | The same division | `prompt_tokens` |

- `gpu_s` is the sum of `elapsed_s` over the request records of the run that have a `call` number. So a client request and its model calls do not count twice.
- Each model call that ATLAS starts itself counts. This includes repairs, checks by a model and title calls.
- A run is delivered when `status` is `ok` and `grade` is `pass`.
- The [harness page](../../../scripts/eval/README.md#measures) has the counting rules.

### Why delivered runs for each GPU hour cannot decide

That measure mixes two effects: more deliveries, and less compute. It can rise when the GPU seconds do not change at all.
In the [stored comparison](level-1-against-bare.md), it rose by 11.7 %. Fewer GPU seconds gave 63 % of that change, and more deliveries gave 37 %.
A part of "efficiency" was thus the capability effect with another name. The capability test already counts that effect.
So the claim uses the GPU seconds alone. The result page gives the delivered runs for each GPU hour beside it, with the two shares.

### Failed runs

- A run that is not delivered counts with all its GPU seconds. This is also true for a run whose client ended with an error (`status` is `infra_error`).
- The repeat of a run after a fault outside the client and the model follows the rule of the capability registration. Both tests use the same rows.
- The page gives the GPU seconds of each replaced row separately.

**A saving from giving up early.** An arm can save GPU seconds because it stops hard tasks early. The delivery part limits this, but it does not show it.
So the result page splits the GPU seconds by the result of the pair. The four groups are: both delivered, only ATLAS, only bare, none.
If the pairs that both arms delivered show no saving, the claim sentence must say so.

This is the split of the stored comparison of 300 pairs. It is an example, not a proof.

| Result of the pair | Pairs | GPU seconds, bare | GPU seconds, ATLAS (`level1`) | Change |
| --- | ---: | ---: | ---: | ---: |
| Both delivered | 169 | 34,102 | 31,658 | -7.2 % |
| Only ATLAS delivered | 29 | 10,228 | 8,352 | -18.3 % |
| Only bare delivered | 21 | 6,331 | 6,775 | +7.0 % |
| None delivered | 81 | 22,078 | 21,079 | -4.5 % |

**Runs at the token limit.** These runs count in full too. When both runs of a pair stop at the limit, the pair can show almost no saving.
If such pairs use half of all GPU seconds, a total saving of 5 % needs a saving of 10 % in the other pairs.
The result page gives, for each arm, the number of runs with the stop `token_limit` and their GPU seconds.

### Method

The unit of the analysis is the task. The bootstrap draws whole tasks with replacement, with all seeds and both arms of a task together.
The registration fixes the number of draws and the random seed. The claim passes only if both parts pass:

1. **Delivery part.** The lower end of the interval of the delivery difference (ATLAS minus bare) is above -3 points.
2. **Compute part.** The measured saving is 5 % or more, and the whole interval of the GPU-seconds ratio is below 1.

**The error control**

- Each part has a false pass in about 2.5 % of the cases at most. The claim needs both parts, so its own false pass is also about 2.5 % at most. No correction is necessary for the two parts.
- The capability test keeps its full error rate and its rule. The efficiency claim cannot take a part of it, and a pass of one claim does not help the other.
- Two claims have two chances to be false. The chance of one or more false claims is about 5 % at most.
  With no gain and no saving, the simulation gives 2.8 % to 3.2 %. The capability test alone gives 2.6 % there.

### Looks

The capability registration has looks: points before the end at which the run can stop, because a capability gain is no longer probable. The efficiency claim does not change them.

- When a look stops the run, the efficiency claim is **not tested**. The page then gives the compute numbers without a claim.
- A look can only remove a pass of this claim. It cannot add a false one.
- The capability registration fixes the exact formula of the stop, and it is not merged yet. So this page gives a range. It assumes two looks, after one third and after two thirds of the tasks.

The next table has a true saving of 10 % and equal delivery. The first number is for the development noise, and the second is for the larger noise. See [Inputs](#inputs).

| Assumed gain of the other tasks | Stop when the chance is below | Run stopped | Run ends and the claim passes |
| --- | ---: | ---: | ---: |
| The gain so far | 5 % | 84.2 % / 84.2 % | 13.0 % / 9.8 % |
| The gain so far | 10 % | 88.1 % / 88.1 % | 10.2 % / 8.2 % |
| The gain so far | 20 % | 91.9 % / 91.9 % | 7.1 % / 5.8 % |
| +10 points | 5 % | 24.2 % / 40.9 % | 28.4 % / 18.0 % |
| +10 points | 10 % | 32.9 % / 51.3 % | 28.0 % / 17.5 % |
| +10 points | 20 % | 45.6 % / 62.3 % | 26.9 % / 16.3 % |

### Minimum useful saving: 5 %

The measured saving must be **5 % or more**. A smaller saving is less than 3 minutes of each GPU hour. This page judges that too small for a user to notice.
The harness rules also use 5 % as a limit: above it, the GPU seconds for each 1,000 generated tokens of two arms are not equal.

ADR 0027 has the value +5.0 % for another measure: the delivered runs for each GPU hour. That measure can also rise by more deliveries.
The value here is for the GPU seconds alone. At equal delivery, a saving of 5 % gives +5.3 % delivered runs for each GPU hour, so the two values agree there.

## Power

### Inputs

All inputs are totals of development tasks. No sealed task and no sealed result was read for this page.
The [script](../../../scripts/research/efficiency_claim_power.py) has these inputs, a fixed random seed and no private record.

The spread is the standard deviation between tasks, with three seeds for each task. A GPU difference is a share of the mean GPU seconds of a bare run.

| Input | Development noise | Larger noise |
| --- | ---: | ---: |
| Spread of the delivery difference | 0.267 | 0.349 |
| Its variance between the tasks | 0.0043 | 0 |
| Its variance between the seeds of one task | 0.2005 | 0.3648 |
| Spread of the GPU difference | 0.242 | 0.344 |

- **Development noise.** It is the mean variance of two comparisons of `level1` with bare. One has [60 tasks with five seeds](level-1-against-bare.md), and the other has [59 tasks with four seeds](integrated-round-small-parts-results.md).
- **Larger noise, delivery.** It assumes that the two runs of a pair are independent.
  It uses a bare rate of 40 %, the middle of the target. The correlation of 0.24 between the runs of a task comes from an [earlier simulation](confirmation-split-medium-form.md).
- **Larger noise, GPU seconds.** It is the largest spread of the stored comparisons: `integrated` against `level1` in the second round.
- The correlation between the two differences is -0.11. The spread of the bare GPU seconds between tasks is 47 % of their mean. Both come from the same two comparisons.

Each cell of the next tables has 20,000 simulated runs with 160 tasks and three seeds, and no look. The simulation error is at most 0.7 points.
The tables use the normal interval. The script also runs the bootstrap in six cells, with 500 simulated runs for each noise.
The bootstrap gives values up to 4 points higher, and its simulation error is up to 4 points.

### Each part alone

| True delivery change | Margin 3, development noise | Margin 3, larger noise | Margin 5, development noise | Margin 5, larger noise |
| --- | ---: | ---: | ---: | ---: |
| -3 points | 2.6 % | 2.6 % | 15.5 % | 10.9 % |
| 0 points | 29.4 % | 19.1 % | 66.1 % | 44.1 % |
| +3 points | 81.1 % | 58.3 % | 96.6 % | 82.6 % |
| +5 points | 96.6 % | 82.6 % | 99.7 % | 95.3 % |
| +10 points | 100.0 % | 99.7 % | 100.0 % | 100.0 % |

| True saving | Compute part, development noise | Compute part, larger noise |
| --- | ---: | ---: |
| 0 % | 0.5 % | 2.4 % |
| 5 % | 49.5 % | 44.6 % |
| 7 % | 85.1 % | 72.6 % |
| 10 % | 99.5 % | 95.5 % |
| 15 % | 100.0 % | 100.0 % |

A true saving of exactly 5 % passes in at most about half of the cases, at any size of the run. The reason is the minimum of 5 % for the measured saving.

### Both parts together, margin 3 points

Development noise:

| True delivery change | Saving 0 % | Saving 5 % | Saving 7 % | Saving 10 % | Saving 15 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| -3 points | 0.0 % | 1.5 % | 2.3 % | 2.6 % | 2.6 % |
| 0 points | 0.2 % | 16.1 % | 25.8 % | 29.3 % | 29.4 % |
| +3 points | 0.4 % | 41.2 % | 69.7 % | 80.7 % | 81.1 % |
| +5 points | 0.5 % | 48.1 % | 82.3 % | 96.1 % | 96.6 % |
| +10 points | 0.5 % | 49.5 % | 85.1 % | 99.5 % | 100.0 % |

Larger noise:

| True delivery change | Saving 0 % | Saving 5 % | Saving 7 % | Saving 10 % | Saving 15 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| -3 points | 0.1 % | 1.4 % | 2.0 % | 2.5 % | 2.6 % |
| 0 points | 0.7 % | 9.8 % | 14.8 % | 18.6 % | 19.1 % |
| +3 points | 1.6 % | 27.6 % | 43.6 % | 56.0 % | 58.3 % |
| +5 points | 2.1 % | 37.9 % | 60.8 % | 79.0 % | 82.6 % |
| +10 points | 2.4 % | 44.5 % | 72.4 % | 95.2 % | 99.7 % |

### Is the planned run sufficient?

**No, not at equal delivery.** The claim has a power of about 80 % only when ATLAS delivers more and also saves 10 %.
The necessary gain is 3 points with the development noise and 5 points with the larger noise.
The low power is not a reason for a wider margin.

The next table gives the size for a power of 80 % of the delivery part at equal delivery. It has no look.

| Noise | Design | Tasks | Seeds | Runs | GPU hours | Dollars |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Both | Planned | 160 | 3 | 960 | 178 | 39 |
| Development | More tasks | 621 | 3 | 3,726 | 693 | 151 |
| Development | More seeds | 160 | 15 | 4,800 | 892 | 195 |
| Larger | More tasks | 1,061 | 3 | 6,366 | 1,183 | 259 |
| Larger | More seeds | 160 | 20 | 6,400 | 1,190 | 260 |

- **Hours.** One run takes 0.186 hours. This is the time of all bookings of the [calibration](../confirmation-split.md), 74.36 hours, divided by its 400 runs. The calibration had bare runs only.
- **Dollars.** One hour costs 0.2185 dollars, the [price of an earlier rental](public-benchmark-suite.md#estimates). The card of the development server costs no rent, and sealed tasks stay there today. So the dollars show the size only.
- **More tasks do not exist.** The sealed pool has 200 candidates, and its selection is not frozen today. More seeds do not need more tasks, but they say less about other tasks.
- More seeds do not remove the differences between the tasks. If the true change differs much from task to task, no number of seeds is sufficient.

## What a pass permits

A pass permits exactly this sentence, with the measured numbers in the places of the letters:

> On the 160 sealed tasks of this proof run, with this model, card and client, ATLAS used X % fewer GPU seconds than the bare engine (95 % interval A % to B %), and its delivery rate was not more than 3 points lower (95 % interval of the difference C to D points).

A pass does **not** say:

- that the quality or the delivery rate of the two arms is equal;
- that ATLAS has a higher capability, or that Gate G4 passes;
- that ATLAS delivers more runs for each GPU hour;
- that the result holds for other models, cards, clients or tasks;
- anything about energy, electricity or price;
- anything about the time that a user waits: GPU seconds are not wall time;
- why ATLAS uses less compute.

If the claim fails, the page says "the efficiency claim is not shown". It does not say that the two arms are equal.

## Card types

- The two runs of a pair always use the same card, one after the other. So each pair compares equal hardware.
- GPU seconds of two card types are never added without a label. The result page gives the ratio for each card type.
- When the run uses two card types, the deciding ratio still uses all pairs, because each pair is on one card. The page then labels it "mixed cards", and a slow card has more weight in it.
- The tokens do not depend on the speed of the card. The page gives them for all cards together.

## The evidence today

- **The +11.7 % is exploratory.** The [stored comparison](level-1-against-bare.md) looked at many numbers after its main result was known. Its change in GPU seconds is -6.7 %, with the interval -10.8 % to -2.5 %.
- **Earlier rounds do not agree.** The engine hours of `level1` changed by +7.0 % in the first round. In the second round, they changed by -4.3 %.
- **A later round** has 236 runs in each arm ([results](integrated-round-small-parts-results.md)). `level1` used 59,511 GPU seconds and bare used 64,151, a change of -7.2 %.
  In the same round, `integrated` used 65,692 GPU seconds, a change of +2.4 % against bare. It delivered the most runs.
- **No cause is established.** `level1` generated fewer tokens at the same speed. Nobody knows why.
- **ATLAS is different now.** The project removed parts of ATLAS after these rounds ([pipeline inventory](pipeline-inventory.md)). No round has measured the present configuration.

## Limits

- The noise comes from development tasks. The candidates of the sealed pool were harder in the calibration, and most of their bare runs stopped at the token limit. Both can change the noise and the saving.
- The simulation assumes the same true change for all tasks, plus the measured spread. It has no groups of tasks and no repeated runs.
- The capability power of this page and the power of the capability registration are two different calculations. This page does not replace the second one.

## Recommendation

Register the GPU-seconds ratio with its interval as a descriptive secondary measure of the proof run, and register no efficiency claim.
