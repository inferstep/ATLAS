# Registration for the harm test of the repaired session index

Registered on 2026-12-25, before any scored call. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195).
Changed on 2026-12-25 at 12:01 UTC, before the first scored call: [the amendment](#amendment-before-the-first-scored-call) names the machine.
The test ran on 2026-12-25. [The results page](session-index-repaired-replay-results.md) gives its outcome: NO HARM.
Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

The [session index](session-index.md) puts old parts of a session, the **regions**, into the packet of a long request.
The **packet** is the one message of the [compiled prompt](compiled-prompt.md) that replaces the older messages.
The [first harm replay](session-index-replay-results.md) of the regions had the outcome HARM.
A [second test](session-index-region-text-results.md) named the text of the regions as a cause of long replies.

Since [#1897](https://github.com/inferstep/ATLAS/pull/1897), the packet has regions only while the current request of the user follows the packet.
A [count of the long replies](session-index-request-place.md) is the reason for this rule. The count is descriptive, and it was made after the results.
This page registers a harm test of the repaired form on requests that no earlier replay of the regions used.

## Question and decision

The question: do the regions of the repaired form make more first replies invalid or long, for the same request?
The answer decides only if the switch `SessionRank` can join a later integrated round. It does not switch the regions on.

## Candidate

The two positions have the switches `Masking` and `CompiledPrompt` on. The switches `SessionScope`, `SessionRecall` and `PlanElement` are off in both.
The positions differ only in the switch `SessionRank`:

| Position | `SessionRank` | Name in the tables of the script |
| --- | --- | --- |
| The baseline | off | session-rank off |
| The candidate | on | session-rank on |

The launcher `services/proxy/internal/endpoint/maskingscreen` made the bodies of both positions. It runs the product chat handler.

- It was built from the commit `909ed17433de66d7e67f2d93bd273c53c91511ff` of `dev`. This commit contains the repair (#1897) and the held packet ([#1892](https://github.com/inferstep/ATLAS/pull/1892)).
- Its SHA-256 is `d9caa0a4f190c299dfbe40efd89c423f88ee8309b330f27ea65d431737a7f22c`. A second build on another computer gave the same SHA-256.

The manifest holds both bodies of each request. So a later change of the endpoint on `dev` does not change this test.

## Sample rule

Use these five round folders, in this order. All five are used, whatever the count is:

| Folder | Round |
| --- | --- |
| `chance-rate-baseline/pass1` | The first pass of the [chance rate round](chance-rate-and-session-reach.md) |
| `gf1268-output-limit/4096` | The [third round of the output limit test](output-limit-test-third-round.md), 4,096 output tokens |
| `gf1268-output-limit/12288` | The same round, 12,288 output tokens |
| `gf1246-output-limit/4096` | The [second round of the output limit test](output-limit-test-second-round.md), 4,096 output tokens |
| `gf1246-output-limit/12288` | The same round, 12,288 output tokens |

The folder `chance-rate-baseline/pass2` is not used. It has the same run names and seeds as `pass1`, so its sessions are repeats of the same runs.

Only the runs with the client image `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` count.

**The first selection** has the [sample rule of the first replay](session-index-replay.md#sample-rule), with these five folders.
A **request** is a distinct client work request with tools. It is **eligible** when the two engine bodies differ as JSON.

**The second selection** reads the eligible requests in their order and leaves out these requests:

1. A **used request**: its hash is in the rows of the [first harm replay](session-index-replay-results.md) or of the [second test](session-index-region-text-results.md).
2. A **copy** of a used request, or of a request that is already kept.
3. A request with a **new packet**: its two bodies have a different number of messages.

A copy has the same client messages when the identifiers of the tool calls are left out. These are `id` in `tool_calls`, and `tool_call_id`.
The client gives each tool call a random identifier, so two runs with the same text have different hashes.

The reason for point 3: the packet normally stays the same for some steps, and the regions make it larger.
When the request is then too large, the endpoint makes a new packet from more messages. So the two bodies differ in more than the regions.
This point was added after the first try of the second selection, which stopped with an error at such a request. No reply was read or made for it.

The second selection stops with an error when a kept request breaks one of these points:

- It has exactly one region section.
- Its two bodies are equal without that section.
- Its packet does not hold the current request of the user.

## Counts before the test

Both selections ran on 2026-12-25. These counts use no reply of the model:

| Count | Value |
| --- | --- |
| Client requests sent | 8,169 |
| Distinct client work requests | 7,546 |
| Eligible requests | 187 |
| Used requests left out | 82 |
| Copies of a used request left out | 13 |
| Copies of a kept request left out | 22 |
| Requests with a new packet left out | 5 |
| **Kept requests** | **65** |
| Kept from `chance-rate-baseline/pass1` | 14 |
| Kept from `gf1268-output-limit/4096` | 21 |
| Kept from `gf1268-output-limit/12288` | 11 |
| Kept from `gf1246-output-limit/4096` | 17 |
| Kept from `gf1246-output-limit/12288` | 2 |
| Runs of the kept requests | 26 |
| Run names of the kept requests | 24 |
| Pairs of the draw | 520 |

Two more counts are for information. They change nothing in the test:

- 7 kept requests are also in the draw of the [harm replay of the held compiled prompt](held-compiled-prompt-replay.md).
- 16 of the 24 run names also have a used request.

No model wrote a reply for this page. The engine only counted tokens, on the processor and with no graphics processing unit (GPU).

| File | SHA-256 |
| --- | --- |
| First manifest | `05b4bb59f2a7963dd7047030b61a17654612dc67fbcd64975e59bc46f2c984a1` |
| New manifest, which the test uses | `b7a269f2ee56ffb27d4711591030f6aab881b56bf22811dc1299bc34c0f5ebd6` |
| Rows of the first harm replay | `148a2da6fd5eb0e87e266d5e21bd8615a1683499d75a5b2f4ac132c931332c2c` |
| Rows of the second test | `9f7f8d8450c46afa5092b2bf6d4322021ce43c30cc346faf080d36c748047c4f` |
| Manifest of the held compiled prompt, only for a count | `bfbcb32c636fc3cbf3696b5c88ec00bfab9f2a5373629b23174b0a8e7d1b8070` |

## Draw

- With more than 150 kept requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use the engine seeds 12 to 15. With fewer than 75 requests, use the seeds 12 to 19.
- With fewer than 40 requests, make no replay. The outcome is INCONCLUSIVE.
- A **pair** is one request and one seed in both positions.
- Replay the pairs in the order of the sorted requests, then of the seed.
- Send the position "off" first in pairs 0, 2, 4 and so on. Send the position "on" first in pairs 1, 3, 5 and so on.

The manifest has 65 requests. So the test uses all of them, with the seeds 12 to 19. This gives 520 pairs and 1,040 replies.

## Engine

The engine image, the model file, the slots and all other settings are those of the [engine table of the first replay](session-index-replay.md#engine).
The output limit is 4,096 tokens and the host prompt cache is off.
Check the SHA-256 of the model file before the first call of each booking.
The script erases the slot cache before each call. It sends each body of the manifest with the `seed` field.
The 13 requests of the two folders with 12,288 output tokens ask for that limit. The script lowers it to 4,096 tokens in both positions.

## Measures

1. An **invalid first reply** is invalid by the function of `masking_replay.py`, as in the first replay. An engine error and a reply without a finish reason are also invalid.
2. A **long reply** has 2,000 or more generated tokens. The number comes from the usage that the engine reports.

An engine error is an invalid reply and not a long reply. The same applies to a reply without a finish reason.

For each measure:

- For each request, take the mean over its seeds of (the value with the regions on − the value with them off).
- The **estimate** is the mean over the requests.
- The **bounds** are the 5th and the 95th percentile of 10,000 bootstrap draws with the seed 831.

**The bootstrap draws run names.** Two runs with the same name in two folders are one unit.
The reason: they have the same task and seed, and they differ only in the output limit. So their requests are not independent.

## Rule

Use the first row that applies:

| Outcome | Condition |
| --- | --- |
| INCONCLUSIVE | A pair is missing, there are fewer than 40 requests, or the GPU cap stops the test. |
| HARM | The lower bound of one measure or of both is more than 0. |
| NO HARM | The upper bounds of both measures are less than 0.05. |
| INCONCLUSIVE | Each other case. |

- The margin of 0.05 is the margin of the earlier replays.
- Two measures make a false HARM more probable than one measure does. We accept this, because the known harm of the regions is the long reply.

## The gate before the first scored call

The baseline of this test is the held compiled prompt. Its [own harm replay](held-compiled-prompt-replay.md) has no outcome on the date of this page.
No scored call of this test starts before that outcome:

| Outcome of the held compiled prompt | Effect on this test |
| --- | --- |
| NO HARM | This test runs as registered. |
| INCONCLUSIVE | This test runs. Its result page names this outcome of the baseline as a limit. |
| HARM | This test does not run, and this registration ends without a result. A repair of the packet changes both positions, so the repaired form needs its own registration. |

## Effects of the outcome

In all cases the switch stays off, and no code is deleted. This page claims no gain of the regions.

- **NO HARM**: `SessionRank` can join a later integrated round.
- **HARM**: no second repair of the text starts from a guess. The rules of [ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md) decide at the release.
- **INCONCLUSIVE**: the switch stays off and eligible. The registration of a round that contains it must name this outcome.

The test runs one time. It has no second run with other seeds or another sample.

## Machine and GPU cap

- **One machine.** All replies come from one machine. Do not put the replies of two machines together.
- **Rented machine.** The test can use one rented virtual machine of Vast.ai with one RTX 5060 Ti 16 GB, for the complete test.
- **Proof.** Before the first scored call, the machine answers the two proof requests of the [machine check](rented-gpu-worker-check.md). Do not use a machine with a different reply.
- **Development server.** Its card is permitted for the complete test only when no rented machine passes the proof.
- **Amendment.** Before the first scored call, add a dated amendment to this page. It names the machine, the card, the power limit, the driver, the price and the result of the proof.
- **Private data.** The machine gets the new manifest and no secret. Copy the records to the development server and check them. Then destroy the machine.
- **Times.** The times are descriptive. They change no outcome.
- **Cap.** The cap is 8 GPU hours, bookings included. If the cap stops the test, the outcome is INCONCLUSIVE.
- **Before the last pair**, read only the counts and the faults. Do not start `score`.

## Amendment before the first scored call

Added on 2026-12-25 at 12:00 UTC. No scored call of this test exists at this time.
It changes no sample, seed, order, measure, rule, engine setting, registered script or GPU cap.

**The gate.** The [harm replay of the held compiled prompt](held-compiled-prompt-replay-results.md) has the outcome NO HARM.
Its result page was merged on 2026-12-25 as commit `34d0eb35` ([#1910](https://github.com/inferstep/ATLAS/pull/1910)). So this test runs as registered.

**Machine.** All 1,040 replies come from one rented machine.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 67922525, host id 721705, machine id 160487 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3 (`overlayfs` containerd store), 6.8.0-87-generic, 3.10.12 |
| Price | 0.1370 dollars for each hour |

- **Proof.** The machine passed the two-request proof of [rented-gpu-worker-check.md](rented-gpu-worker-check.md): 2 replies with 11,509 characters, and no difference from the reference of the development server.
  The SHA-256 of the private proof rows is `b96e20ecbea5990601cd3e5ec4abdd60985095d6cfd463f2572f5adc167bc29c`.
- **Commit.** The test uses the commit `0f9dd2c2495de886af2353e4a052dab03c3f3f22` of `dev`. It is the merge of this registration ([#1907](https://github.com/inferstep/ATLAS/pull/1907)).
  On the machine, all 14 registered scripts and the manifest have the registered SHA-256.
- **Python.** The [commands](#commands) name Python 3.12 on the development server. On the machine, Python 3.10.12 runs the replay command. The score runs on the development server with Python 3.12.
- **Bookings.** A booking is one run of the booking script on the machine. The bookings of the test count for the cap of 8 GPU hours.
- **Private data.** The machine gets the manifest, and no rows of an earlier test. We copy the records to the development server, check them and then destroy the machine.

## Limits

- **Stored sessions.** The requests come from one client and one model file, in sessions with the switch off. With the switch on, the later requests can be different.
- **First reply only.** The test measures one reply to each stored request. It measures no later turn and no delivered task.
- **Same run names.** 16 of the 24 run names also have a request in an earlier replay of the regions. So the requests are new, but not all sessions are new.
- **A new packet is not tested.** In 14 of the 187 eligible requests, the regions cause a new packet. 5 of them are unused, and the selection leaves them out. So the outcome does not apply to this effect of the switch.
- **`SessionRecall` is not tested.** It needs a new output of the model, and this test sends stored requests.
- **The reason for the rule** is a count that was made after the results of two replays. This test is the first check of the rule on other requests.

## Files

These are the scripts of the test and each script that they import:

| File | SHA-256 |
| --- | --- |
| `scripts/research/repaired_index_replay.py` | `568143b17590fa3ec2b97cd48a3d64c0295439aec2e5e451d4288b45b82d210a` |
| `scripts/research/masking_replay.py` | `b9637b6cd9c7a42003d362aecdb911b1e4860f4a42b2382bc42e1dcbf1bb1a9c` |
| `scripts/research/masking_screen.py` | `daa948bdb9bb8ecb4855beca32c21f6cb67f8f38b1455319945b1298428161f5` |
| `scripts/research/region_text_replay.py` | `2eb00a7fa34c0741fdfecac35ebd8aa3be047fb4a8fcb7a77e82c6884b814408` |
| `scripts/research/client_results.py` | `4a203ae61b5707cd8b774429cec1431dfebfc31d2ae1dea4963c02c82629c998` |
| `scripts/eval/driver.py` | `93fe0295c3620f72f09e803d915b667a85705e173e7af18ff98e6af3b4fbbaa2` |
| `scripts/eval/experiment_e1.py` | `0037c46d498775d5f852afe55215b6de9d4eef7359d3e3eb3dc43134aed6848a` |
| `scripts/eval/grading.py` | `538c7cd4f38d3395fb907e41f8c23c7d141d86ae020c957a52ac5e096c873c64` |
| `scripts/eval/phase0.py` | `f8eb166583973ac6fa81db7f84da20225ef534ec40050254287d96783c1f522d` |
| `scripts/eval/phase0_compare.py` | `fe2edb2f2b2e53d60ab2f180156539f88566b7f4a6a3af29d075d140c6e47d8c` |
| `scripts/eval/phase0_relay.py` | `c53beb611e07ee8b42ed5d20cf85d7b7946d54ddb2bb8aee2eec20dad35f76b8` |
| `scripts/eval/report.py` | `c8d109feded8f4d024d60aa9717707e2c1daae74b2c3d0d57b34724dbd818714` |
| `scripts/eval/run_context.py` | `7c46eff81d2c4f4dbbc6033a0388ed7daaa0b6cfa1aca67bd82487b31c368b9e` |
| `scripts/eval/suite.py` | `8ef50981f7013cee0f89ba3a91421fe2130391ff1d569f54097af50b1b43ba64` |

If one of them is different on `dev` before the first scored call, run the test from the commit of this registration.
The other possibility is a dated amendment on this page with the new SHA-256 and its reason.

One check of `score` used the stored replies of the first harm replay. It gave the published counts again: 4 and 16 invalid first replies, and 12 and 45 long replies.
Its bounds for the invalid replies are +0.0063 and +0.0354. The [published bounds](session-index-replay-results.md) are +0.0067 and +0.0355.
Both use the same 53 runs. Only the order of the runs in the random draws is different, because this script sorts them by their names alone.

## Private records

The manifests, the bodies and the rows stay on the development server in `~/gf1519-repaired-index-replay`, because they hold private request text.
This page gives only counts, settings and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the manifest and of the rows.

## Commands

Run these commands on the development server, from a checkout with this registration. They need Python 3.12.
`OUT` is the private folder. `ENGINE` is the engine address. `USED1` and `USED2` are the rows files of the two earlier replays. `HELD` is the manifest of the held compiled prompt.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair.

These commands made the first manifest. The launcher build ran at the commit of the [candidate](#candidate):

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch session-rank \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" \
  --manifest "$OUT/first-manifest.jsonl" --bodies "$OUT/first-bodies.jsonl" \
  ~/chance-rate-baseline/pass1 ~/gf1268-output-limit/4096 ~/gf1268-output-limit/12288 \
  ~/gf1246-output-limit/4096 ~/gf1246-output-limit/12288
```

This command made the new manifest. It needs no engine, and it never writes over a file. Give a new file name to repeat it:

```sh
python3 scripts/research/repaired_index_replay.py select --first-manifest "$OUT/first-manifest.jsonl" \
  --used-rows "$USED1" "$USED2" --held-manifest "$HELD" --manifest "$OUT/manifest.jsonl"
```

The test starts with a check of the SHA-256 of the manifest. Start the second command again in each booking until no pair is open:

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/masking_replay.py run --switch session-rank --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/repaired_index_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```

The end-to-end test of the script uses synthetic records only:

```sh
python -m pytest -q tests/e2e/test_repaired_index_replay.py
```
