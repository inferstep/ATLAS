# The invalid replies with the session index: count and registration of a test

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Registered on 2026-12-24, before any scored call of the test. [Issue #1195](https://github.com/inferstep/ATLAS/issues/1195). Part 3b, sections 3b.4 and 3b.6, and Part 8, section 8.2.
Changed on 2026-12-24 at 12:11 UTC, before the first scored call: [the amendment](#amendment-before-the-first-scored-call) names the machine.
The test ran on 2026-12-24. [The results page](session-index-region-text-results.md) gives its outcome.

The [session index](session-index.md) puts old parts of a session, the **regions**, into the packet of a long request.
The [packet](compiled-prompt.md) is one message that replaces the older messages.
The [harm replay](session-index-replay-results.md) of the regions had the outcome HARM: 16 of 600 first replies were invalid with the regions on, and 4 of 600 with them off.
Each of these 20 replies was still thinking, or was in a tool call, at the output limit of 4,096 tokens.

This page has two parts:

- [The count](#post-hoc-count-of-the-20-invalid-replies) tells what the 20 invalid replies contain.
- [The test](#registration-of-the-three-arm-test) is a registration. It compares two possible causes on other requests. No scored call was made.

## Post hoc: count of the 20 invalid replies

This count is post hoc. The [registration of the replay](session-index-replay.md) does not name it, and it does not change the [outcome of the replay](session-index-replay-results.md) (GF-1472).
One reader, an AI agent, read the thinking of each reply. No second reader checked the forms.

### Definitions of the forms

These definitions were written after a first reading of the replies. They were fixed before the reading that gave the counts.
Each reply gets the first form of this list that applies:

1. **Exact loop.** The thinking ends with one unit of 20 or more characters that comes three or more times, one directly after the other, up to the output limit.
2. **Contradiction with the present state of a file.** The thinking uses a text of a file as its present text, but the newest text of that part of the file in the request is different.
3. **Check of finished work again.** More than half of the thinking examines work that the request shows as done, or examines a conclusion of the same thinking again.
   Examples of done work are code that a call already wrote and a test that already ran.
4. **Long plan or design.** More than half of the thinking works out code or steps that no call has done yet.

### Forms

| Form | Regions off | Regions on | Requests | Runs |
| --- | ---: | ---: | ---: | ---: |
| Exact loop | 0 | 2 | 2 | 2 |
| Contradiction with the present state of a file | 0 | 1 | 1 | 1 |
| Check of finished work again | 1 | 8 | 5 | 5 |
| Long plan or design | 3 | 5 | 4 | 3 |
| Total | 4 | 16 | 12 | 11 |

The columns "Requests" and "Runs" count the two positions together.

### Old text in the regions

The 16 invalid replies with the regions on come from 11 requests.
For each of these requests, we compared the regions with the later writes and with the newest text of the same files in the request.

| Count | Value |
| --- | ---: |
| Requests with a region that disagrees with the present state | 4 of 11 |
| Of these, requests with old text of a file | 1 |
| Of these, requests with only an old output of a command or an old file list | 3 |
| Invalid replies that use such old text | 1 of 16 |

- Each region that disagrees has the mark of the endpoint that a file changed after the call.
- The one reply quotes an old line as present text and corrects this on its next line. Its plan and its cut tool call use the newest text.
- In one of the other 7 requests, a region shows a generated file that a later run wrote again. The request does not show the new content, so we could not compare it.

### Long replies

The invalid replies are the end of a larger difference. These counts are for all 600 replies in each position:

| Generated tokens | Regions off | Regions on |
| --- | ---: | ---: |
| 1,000 or more | 53 | 104 |
| 2,000 or more | 12 | 45 |

### What is known

- **Observations.** With the regions on, more replies are long, and more replies stop at the output limit. The most frequent form is a check of finished work again.
  Only 1 of the 16 invalid replies uses old text of a region.
- **Hypotheses.** Three properties of the regions can make the thinking longer: their text, the longer prompt, and their position in the packet.
  A wrong use of old text can explain a part of the invalid replies, but these records show it in one reply only.
- **Established causes.** None. The replay compared only "regions" with "no regions". So it cannot separate these properties, and the count of the forms cannot do it.

## Registration of the three-arm test

The question: does the text of the regions make the thinking longer, or does the longer prompt do it?

This is a search for a cause. It is not a second harm replay. It gives no HARM and no NO HARM, and it changes no switch.

### Arms

Each request has three bodies, the **arms**:

| Arm | Body |
| --- | --- |
| off | The stored body without regions, from the manifest of the first replay |
| regions | The stored body with regions, from the same manifest |
| neutral | The "regions" body, in which only the region section is replaced by neutral text of the same length |

The **region section** starts at the heading `# Old parts of this session` and ends before the next heading of the packet.
The neutral section keeps this heading. Under it are the label `The file "LICENSE" of the ATLAS repository:` and one block with the first words of the `LICENSE` file.
When the section is longer than the file, the block repeats the file. This occurs in 6 of the 150 requests.

The prompts of "neutral" and "regions" differ by at most 16 tokens in each request. The largest difference is 16 tokens, and the mean difference with the sign is 0.2 tokens.
The chat template and the tokenizer of the engine gave these counts, on the processor and with no graphics card.

### Sample

The first replay had 435 eligible requests and used 150 of them. The test draws from the other 285.
The draw is `random.Random(1515).sample` of 150 requests from the sorted request hashes.

| Count | Value |
| --- | --- |
| Requests of the draw | 150, from 56 runs |
| Requests of the first sample in the draw | 0 |
| Runs of the draw that also have a request in the first sample | 42 |
| Engine seeds of each request | 12 and 13 |
| Replies | 900 |
| Tokens of the region section: smallest, median, largest | 250, 4,027, 7,611 |
| Median prompt of "off", "regions" and "neutral", in tokens | 9,234, 14,096.5 and 14,098 |
| Longest prompt of the three arms | 16,392 tokens |

The replies come in the order of the sorted requests, then of the seed.
The order of the arms changes from one request and seed to the next. The six possible orders are used in turn:

1. off, regions, neutral
2. off, neutral, regions
3. regions, off, neutral
4. regions, neutral, off
5. neutral, off, regions
6. neutral, regions, off

### Measure and rule

The one main measure is the **share of long replies**: the replies with 2,000 or more generated tokens.
We selected this limit after the results of the first sample were known. For this reason, the test uses no request of that sample.

For each request, take the mean over its two seeds of the difference between two arms. The estimate is the mean over the requests.
The bounds come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, and the upper bound is the 95th.

Use the first row that applies:

| Condition | Result |
| --- | --- |
| A reply is open at the GPU cap | NO RESULT |
| The lower bound of "regions" minus "off" is 0 or less | NOT REPEATED: the effect did not repeat, and the test names no cause |
| The lower bound of "regions" minus "neutral" is more than 0 | CAUSE: the text of the regions. Read the next row also. |
| The lower bound of "neutral" minus "off" is more than 0 | CAUSE: the longer prompt |
| None of these conditions applies | NOT SEPARATED: the effect repeated, but the test does not separate the causes |

Both causes can be true. The result then names both.

The script also prints the invalid replies, the replies with 1,000 or more generated tokens, and the exact loops of each arm. These counts are information only.

In the first sample, with only the seeds 12 and 13, the difference between "regions" and "off" was 0.073, with the bounds 0.046 and 0.101.
The effect on new requests can be smaller, because we selected the measure on that sample.

### Effects of the result

The switch `SessionRank` stays off after each result, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

| Result | Next step |
| --- | --- |
| CAUSE: the text of the regions | A new work item for a repair of the text: which regions the packet shows, and in which form |
| CAUSE: the longer prompt | A new work item for a repair of the length: a smaller limit for the text that the packet adds |
| Both causes | One new work item for both repairs |
| NOT REPEATED, NOT SEPARATED or NO RESULT | No more work on the regions |

The test runs one time. It has no second run with other seeds or another sample.

### Engine

These are the image and the settings of the [first replay](session-index-replay.md#engine):

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, from the [registered artifacts](registered-artifacts.md) |
| Slots | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), with slot saving |
| Context checkpoints | 8 |
| Other engine settings | The [fixed settings](chance-rate-and-session-reach.md#fixed-settings) of the chance rate round |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Output limit | 4,096 tokens, as in each recorded request |

Check the SHA-256 of the model file before the first call of each booking.
The script erases the slot cache before each call. It sends each body as it is in the manifest, and it adds only the `seed` field.

### GPU cap

The cap is 8 GPU hours, bookings included. The 1,200 replies of the first replay took 8,625 seconds without regions and 13,353 seconds with them.
So 900 replies need about 4 to 6 hours.
An engine error stops the script, and the replies of that request and seed stay open. The next start sends them again.
Before the last reply, look only at the counts of `run`. Do not start `score`.

### Files

| File | SHA-256 |
| --- | --- |
| The private manifest with the three bodies of each request | `1aadeda059385d56cf9298fccc5cf39c6f699c13903fb35b851c5a64c2b62b2d` |
| The private manifest of the first replay | `3aab9224bd28f049e5b322855f6b807314d6d7077c7483b0ad0b816fc6c75b2d` |
| `LICENSE` | `0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0` |
| `scripts/research/region_text_replay.py` | `2eb00a7fa34c0741fdfecac35ebd8aa3be047fb4a8fcb7a77e82c6884b814408` |
| `scripts/research/masking_replay.py` | `bab5cb97255ffb1d716be97c0c1cd60b09f3d7c9d5dd11fb5527d6c5f4a5744c` |
| `scripts/research/masking_screen.py` | `daa948bdb9bb8ecb4855beca32c21f6cb67f8f38b1455319945b1298428161f5` |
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

The files under `scripts/` are the script of the test and each script that it imports.
If one of them is different on `dev` before the first scored call, run the test from the commit of this registration.
The other possibility is a dated amendment on this page with the new SHA-256 and its reason.

Two checks of the script used the stored replies of the first replay:

- Its measures give the known counts again: the invalid replies, and the replies with 1,000 or more and 2,000 or more generated tokens.
- Its prompt count is the recorded prompt count minus 1 in 12 of 12 replies. It omits the start token, in the same way in each arm.

### Limits

- **Position.** The test does not change the position of the regions in the packet. So it cannot name the position as a cause.
- **Form.** The neutral text is legal prose in one block. The regions are code and command output in many blocks, with labels and two lines of introduction.
  So "the text of the regions" includes this form, not only the content.
- **Heading.** The neutral section keeps the heading "Old parts of this session", but its text is not a part of the session. This can also have an effect on the model.
- **Earlier packet.** The bodies have the form of the packet from before the change of GF-1510, which changes when the endpoint makes the packet again.
- **Same runs.** 42 of the 56 runs also have a request in the first sample. So the draw has new requests, but not a new set of sessions.
- **First reply only.** The test measures one reply to each stored request. It measures no later turn and no delivered task, and it shows no gain.
- **One client and one model file.** The requests come from stored sessions with the switch off.

### Private records

The manifest, the definitions, the form of each reply and the replay rows stay on the development server in `~/gf1515-region-text`, because they hold private request text or identities.
This page gives only counts and SHA-256 values.

### Commands

Run these commands on the development server, from a checkout with this registration.
`OUT` is the private folder. `FIRST` is the manifest of the first replay. `ENGINE` is the engine address.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of three replies.

This command wrote the manifest. It needs only the template and the tokenizer of the engine:

```sh
python3 scripts/research/region_text_replay.py select --first-manifest "$FIRST" --engine "$ENGINE" --manifest "$OUT/manifest.jsonl"
```

The test starts with a check of the SHA-256 of the manifest. Start the second command again in each booking until no request is open:

```sh
sha256sum "$OUT/manifest.jsonl"
python3 scripts/research/region_text_replay.py run --manifest "$OUT/manifest.jsonl" --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/region_text_replay.py score --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```

## Amendment before the first scored call

Added on 2026-12-24 at 12:11 UTC. No scored call of this test exists at this time.
It changes no arm, sample, seed, order, measure, rule, engine setting, registered file or GPU cap.

**Machine.** All 900 replies come from one rented machine, because other tests use the card of the development server for more than a day.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 67733669, host id 838611, machine id 156805 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3 (`overlayfs` containerd store), 6.8.0-87-generic, 3.10.12 |
| Price | 0.1704 dollars for each hour |

- **Rental proof.** The machine passed the two-request proof of [rented-gpu-worker-check.md](rented-gpu-worker-check.md): 2 replies with 11,509 characters, and no difference from the reference of the development server.
  The SHA-256 of the private proof rows is `f3ee61610a811f175b14f8cd7e35bb98503fef5f340f3af5d0d611979f47e7bd`.
- **Commit.** The test uses the commit `278753f134de73f5a37e1a8cf9092c3bdb233fcb` of `dev`. It is the merge of this registration.
  On the machine, all 14 registered files of the repository and the manifest have the registered SHA-256.
- **Bookings.** A booking is one run of the booking script on the machine. The bookings of the test count for the cap of 8 GPU hours.
- **Times.** The times are descriptive. We do not compare them with times of the development server.
- **Private data.** The machine gets the manifest, but not the rows of the first replay. We copy the records to the development server and then destroy the machine.
