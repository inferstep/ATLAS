# Registration for the paired replay of the held compiled prompt

Registered on 2026-12-24, before any scored call of the held form. [Issue #1184](https://github.com/inferstep/ATLAS/issues/1184).
The replays ran on 2026-12-24 and 2026-12-25. The [results page](held-compiled-prompt-replay-results.md) gives the outcomes: PASS for the time replay and NO HARM for the harm replay.
Part 3, section 3.7, Part 5, section 5.4 (rule F6 and experiment P0-6) and Part 8, section 8.2.
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

The [compiled prompt](compiled-prompt.md) replaces the old part of a long session with one message, the **packet**.
Its [first replay](compiled-prompt-replay-results.md) gave NO HARM, but a request was 0.618 seconds slower at the median.
Rule F6 permits one repair of the layout and one more replay. The repair is on `dev`: the packet now stays the same for a group of 5 steps.
This page registers that second replay.

There are two replays, and each one sends stored requests to the engine with the compiled prompt off and on:

1. The **time replay** measures the seconds of each request with the prompt cache. It has a pass rule.
2. The **harm replay** counts the invalid first replies in both positions. It starts only when the time replay passes.

## Words

- A **step** is one assistant message with tool calls and all its results.
- A **held packet** is a packet with one or more steps after the messages that it is made from. [The rules page](compiled-prompt.md#words) has the exact words,
  and it gives [the rule of the group of steps](compiled-prompt.md#the-packet-stays-the-same-for-a-group-of-steps). The **held form** is the compiled prompt with this rule.
- A **turn** is one work request of a client in a stored run. The time replay sends each turn one time in each position.
- A **pair of the time replay** is one turn in both positions, when the compiled prompt changes its engine body.
- A **pair of the harm replay** is one request and one engine seed in both positions.

## Question and decision

The first question: is a turn with the held form at most as slow as the same turn with the compiled prompt off?
The second question: does the held form change the rate of invalid first replies of the engine for the same request?

The answers decide only if the held form can go into an integrated round. They do not switch the compiled prompt on.

## Candidate

The two positions have the switch `Masking` on. They differ only in the switch `CompiledPrompt` of the endpoint. All other switches of the packet are off.

| Position | `Masking` | `CompiledPrompt` | Name in the tables of the script |
| --- | --- | --- | --- |
| The baseline | on | off | compiled-prompt off |
| The candidate | on | on | compiled-prompt on |

The candidate is commit `437a564a6d2194d3fa52f23cca42dffc7aa39d26`. The selection of this page ran from it.
These files decide the engine bodies and the replay. Each blob is the blob at that commit:

| File | Git blob |
| --- | --- |
| `scripts/research/masking_replay.py` | `54757182f90656b4d88c2bdb38e8fc57f59b3572` |
| `scripts/research/masking_screen.py` | `2c4668649bcb6b09d52545857ac5de58d85cc8c9` |
| `services/proxy/internal/compiler/compiler.go` | `b388c283cdaf0630bf78fbe40a903f80cedcae25` |
| `services/proxy/internal/compiler/session_scope.go` | `b76565d7add938a614188abf564282809a8344f6` |
| `services/proxy/internal/endpoint/chat.go` | `4796eb53fc0d59a706ec3482a772b6a9068f6d2b` |
| `services/proxy/internal/endpoint/compaction.go` | `56e4f9704c3665c157f5f044ac710a1dc8835016` |
| `services/proxy/internal/endpoint/compiled_prompt.go` | `4205fc64b84060d7a6b24feeec430c05c119ed04` |
| `services/proxy/internal/endpoint/mask.go` | `9bd893da337bbade1b649f140e9ff84dfa8fe7a0` |
| `services/proxy/internal/endpoint/maskingscreen/main.go` | `f905e36f17c9fe87911f8edc8a829dac75861889` |
| `services/proxy/internal/endpoint/plan_element.go` | `99c2896927536eecd866bb3b06bb0a0fee67bfaa` |
| `services/proxy/internal/endpoint/profiles/profiles.go` | `01b3d169ad1f87462effc8e9e0f1b82ce81d0e6e` |
| `services/proxy/internal/endpoint/session_recall.go` | `a8850b8eb224e5738e152e37924952c3a21765b1` |
| `services/proxy/internal/endpoint/slots.go` | `ea0ebce0a2a360688fbb7b8435fa20e9a237b38d` |
| `services/proxy/internal/endpoint/title.go` | `f85cff4a080858786508ee6f893355c30a4fe021` |
| `services/proxy/internal/ledger/defined_names.go` | `069d5b72b0029340e473017ca8893cfc3b301468` |
| `services/proxy/internal/ledger/ledger.go` | `4f0ea0caa1efa6a8d146ff1aac32d62cdfb84599` |
| `services/proxy/internal/ledger/session_rules.go` | `94c16fedeeb946ef97276caa32f83a902b70b6c9` |
| `services/proxy/internal/ledger/user_text.go` | `3d518fa44620f805eefb0b9b8bf795aeb58f5160` |
| `services/proxy/internal/openai/history.go` | `96b805655cf2b41187579d6320405412335832e9` |
| `services/proxy/internal/relevance/rank.go` | `690395be71d7384577333433ac2298d43ba51d8a` |
| `services/proxy/internal/relevance/recall.go` | `2b49d385fc6b7fa41c4042f5c58519cc59796ddb` |
| `services/proxy/internal/relevance/relevance.go` | `62f5c2a668a2f4a93bda38d8cc7d355872d49a7e` |
| `services/proxy/internal/session/compaction.go` | `fbb284a785e78444e7727edda5d73135dc09509e` |
| `services/proxy/internal/session/history.go` | `88d1a9ba717358507dcbe86101ad9f92be0ea2e6` |
| `services/proxy/internal/session/identity.go` | `6362771de84212038c73956f10245dd985ff6624` |
| `services/proxy/internal/session/results.go` | `c7cae50a63e05a86bd91096a1626778325e46aac` |
| `services/proxy/internal/session/store.go` | `d29087972635c6516706478173f5f91d01a30a29` |
| `services/proxy/internal/session/turn.go` | `6a04b97d03f007285d5f5b9452506c0a2d1e4e3e` |
| `services/proxy/internal/toolmap/toolmap.go` | `2e4e041eb5d4d36c3b7415af5cfa8ab3812b6a33` |
| `services/proxy/internal/transcript/calls.go` | `b1bfdc77fc70ca710daa26ecee33cd078c1b8ccd` |
| `services/proxy/internal/transcript/transcript.go` | `dc03c447985b8cae2af79347f5538a2e6cec4d41` |
| `services/proxy/profiles/clients/opencode.json` | `628760371d1ac1ff0bdc45142b762a686e396e37` |

Run both replays from a checkout of that commit. It is on the branch of the pull request of this page.
The only other way is a dated amendment on this page with the new blobs and their reason. It must be public before the first scored call.
A later change of these files on `dev` is no reason to select again.

The launcher is `services/proxy/internal/endpoint/maskingscreen`, SHA-256 `3af395f0547829627ac0bd7d908046794f51eea7f9a5cc2fd52289116d96bb88`.
A second build on another computer gave the same SHA-256. The launcher runs the product chat handler with a slot of 32,768 tokens and an output of 4,096 tokens.
The flags `-compiled-prompt` and `-clean-history` have the same meaning as in the [first registration](compiled-prompt-replay.md#candidate).

## Sample rule

The sample rule is the [rule of the first replay](compiled-prompt-replay.md#sample-rule), with no change. It has the same two round folders in the same order:

1. `pass1` of the [chance rate round](chance-rate-and-session-reach.md)
2. The position with 4,096 output tokens of the [third round of the output limit test](output-limit-test-third-round.md)

A **request** is a distinct client work request with tools. It is **eligible** when the two engine bodies differ as JSON.
The selection needs only token counts. It ran on the processor with the engine image and the model file of this page.
It used no graphics processing unit (GPU), and the engine wrote no reply.

**The requests are not fresh.** They are the records of the first harm replay and of the first time replay.
The repair was not chosen from a harm result: the harm replay of the earlier form gave NO HARM, and nobody measured the harm of the held form.
The [replay on stored records](compiled-prompt.md#the-replay-on-stored-records) used the second folder to check the held form. It called no model.

## Counts before the replays

The selection ran one time, on 2026-12-24 from 11:03 to 11:15 UTC. These counts use no reply of the model:

| Count | First selection | This selection |
| --- | ---: | ---: |
| Client requests sent | 4,499 | 4,499 |
| Distinct work requests | 4,141 | 4,141 |
| Requests with no engine call | 0 | 0 |
| Eligible requests | 437 | 437 |
| Runs with an eligible request | 71 | 71 |
| Eligible requests after a compaction | 94 | 94 |
| Requests with the outcome `sent`: the engine gets the compiled prompt | 437 | 437 |
| Requests with the outcome `too_large`: the engine gets the request of the position "off" | 9 | 9 |
| Requests with the outcome `count_failed` or `engine_unavailable` | 0 | 0 |
| Records with no stored reply, which got the short fixed reply | 4 | 4 |
| Repeated requests with other engine bodies | 0 | 0 |

**No total is different.** The held form changes the text of a compiled prompt, but not the number of requests that get one.
When a held packet makes a request too large, the endpoint makes the packet from all messages, as the earlier form did.

A comparison with the files of the first selection gives these counts:

- The 437 eligible requests and the 71 runs are the same.
- All 2,245 bodies of the position "off" in these runs are equal as JSON.
- All 437 bodies of the position "on" are different, because the introduction of the packet has a new sentence.
- 314 of the 437 requests have a held packet. Their kept part has more messages than in the first selection.

These are the files of the selection:

| File | SHA-256 |
| --- | --- |
| Manifest | `bfbcb32c636fc3cbf3696b5c88ec00bfab9f2a5373629b23174b0a8e7d1b8070` |
| Ordered bodies | `a095ace781f1c3f99b628cf6bf41c103ef85580def4272ba878afdf71833b7cb` |
| Launcher | `3af395f0547829627ac0bd7d908046794f51eea7f9a5cc2fd52289116d96bb88` |
| Rows file of the first time replay, which names the 20 left-out runs | `7ad0e48462ff3014040ff0822623ef32d8c029701fb001a5ea4e9b6b6f7243e3` |

The draw of the harm replay takes 150 requests from 51 runs, with the seeds 12 to 15. This gives 600 pairs.
The 150 requests are the same as in the first harm replay, because the rule and the eligible requests are the same.

## Time replay

This replay runs first.

**The runs.** Use all eligible runs, except the 20 runs of the first time replay. An eligible run has one or more eligible requests.
There is no draw. The rows file of the first time replay names the 20 runs. Its SHA-256 is `7ad0e48462ff3014040ff0822623ef32d8c029701fb001a5ea4e9b6b6f7243e3`.

| Count | Runs | Turns | Pairs |
| --- | ---: | ---: | ---: |
| All eligible runs | 71 | 2,245 | 437 |
| The runs of this time replay, without the 20 runs | 51 | 1,613 | 296 |

The rule below needs 40 complete runs, so the time replay can run.

There are two reasons to leave out the 20 runs:

- The size of the group, 5 steps, was chosen with an estimate on these runs. So a test on them favors the repair.
- They are too few. A resample of these runs gives the width of the 5 % to 95 % range of the median: about 1.34 seconds with 20 runs, and about 0.52 seconds with 51 runs.
  The estimated gain of the repair is about 0.68 seconds.

**The calls.**

- The file of ordered bodies holds the engine bodies of each turn, in both positions, for each eligible run.
- For each run and position, erase slot 0 one time. Then send the bodies in their order to slot 0, with no erase between them. So the prompt cache stays in the run.
- Take the runs in the order of their sorted names. Send the position "off" first in runs 0, 2, 4 and so on. Send the position "on" first in runs 1, 3, 5 and so on.
- Ask for one output token, with the engine seed 12.
- Keep the elapsed seconds, the prompt tokens and the reused prompt tokens of each call.
- A missing value, another slot or an engine error makes the run incomplete. The table counts the incomplete runs and leaves them out of the times.
- When the time of a booking ends inside a run, the next booking starts that run again. No table uses a part of a run.

**The rule.** The value is the median of the paired differences, on minus off, over the pairs of the complete runs. The script prints it with three decimals.

| Outcome | Condition |
| --- | --- |
| PASS | The printed value is zero or less. |
| FAIL | The printed value is more than zero. |
| NOT MEASURED | Fewer than 40 runs are complete, or a run is still open when the GPU cap stops the work. This outcome comes before the other two. |

This is the point rule of experiment P0-6 (Part 5, section 5.4). It has no error range, so a PASS does not prove that the held form is faster.
The report gives the printed table with the outcome.

## Effects of the time outcome

- **PASS**: the harm replay starts.
- **FAIL**: this is the second failure of rule F6. The harm replay does not run, and the switch stays off. The size check below decides the next step.
- **NOT MEASURED**: the harm replay does not run, and there is no decision on the form.

**The size check after a FAIL.** Its limits are 12,288, 16,384, 20,480 and 24,576 prompt tokens. The prompt tokens are those of the position "off", as the engine reports them.

1. For each limit, take the pairs of the complete runs with at least that number of prompt tokens.
2. A limit qualifies when it has at least 40 pairs from at least 10 runs, and the median of their paired differences is zero or less.
3. The size limit is the smallest limit that qualifies.

- If there is a size limit, a new item adds it to the endpoint. That form needs its own harm replay.
- If there is none, the form is not built in 4.0.

This check uses the same records as the time replay. So it only selects a limit, and it proves no gain.

## Harm replay

This replay starts only after a PASS. Its rule is equal to the [rule of the first replay](compiled-prompt-replay.md#measure-and-rule-of-the-harm-replay).

**The draw.**

- With more than 150 eligible requests, use a fixed sample of 150. Draw it with `random.Random(831)` from the sorted request hashes.
- Use the engine seeds 12 to 15. With fewer than 75 eligible requests, use the seeds 12 to 19.
- With fewer than 40 eligible requests, make no harm replay. The outcome is INCONCLUSIVE.
- Replay the pairs in the order of the sorted sample, then of the seed.
- Send the position "off" first in pairs 0, 2, 4 and so on. Send the position "on" first in pairs 1, 3, 5 and so on.

**The measure.** An **invalid first reply** is invalid by `reply_counts` of `scripts/research/masking_screen.py`.
An engine error and a reply without a finish reason are also invalid, in both positions.

- For each request, take the mean over its seeds of (invalid with the compiled prompt on − invalid with it off).
- The **estimate** is the mean over requests.
- The **bounds** come from 10,000 bootstrap resamples of the recorded runs, seed 831. The lower bound is the 5th percentile, the upper bound the 95th.

| Outcome | Condition |
| --- | --- |
| NO HARM | The upper bound is less than 0.05. |
| HARM | The lower bound is more than 0. When both conditions hold, the outcome is HARM. |
| INCONCLUSIVE | All other results. Missing pairs, fewer than 40 eligible requests, or a GPU cap stop also give this outcome. |

**The effects.** The switch stays off in all three outcomes, and no code is deleted ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md)).

- **NO HARM**: the held form is eligible for an integrated round.
- **HARM**: a new work item searches the invalid replies for a defect that a repair can remove.
- **INCONCLUSIVE**: the held form stays eligible. The registration of an integrated round that contains it must name this outcome.

Each replay runs one time. It has no second run with other seeds or another sample.

## Engine

| Input | Setting |
| --- | --- |
| Engine image | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`, from the [registered artifacts](registered-artifacts.md) |
| Client image of the records | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Slots | 2 slots of 32,768 tokens each (`--parallel 2`, 65,536 tokens in total), with slot saving |
| Context checkpoints | 8 |
| Other engine settings | The [fixed settings](chance-rate-and-session-reach.md#fixed-settings) of the chance rate round |
| Host prompt cache | Off (`LLAMA_ARG_CACHE_RAM=0`) |
| Output limit | One token in the time replay. 4,096 tokens in the harm replay, as in each recorded request. |

These are the values of the [first replay](compiled-prompt-replay.md#engine). The card is the RTX 5060 Ti of the development server, as in the first replay.
Check the SHA-256 of the model file before the first call of each booking.
In the harm replay, erase the slot cache before each call. Send each body as the launcher sent it, and add only the `seed` field.

## GPU cap

The cap is 14 GPU hours for both replays together, bookings included.

- If the cap stops the time replay, its outcome is NOT MEASURED.
- If the cap stops the harm replay, its outcome is INCONCLUSIVE. The time outcome stays.

## Limits

- The requests come from one client, one model file and stored sessions with the compiled prompt off. In a session with the switch on, the later requests can be different.
- The time replay asks for one output token. So the recorded reply is not in the cache before the next request, in both positions. The times are not the times of a live turn.
- The time rule has no error range.
- The harm replay measures only the first reply to a request. It measures no repair, no later turn and no correct work.
- A held packet can have an old copy of a file that a later message changes. The harm replay does not count these cases apart.
- This page claims no gain of the compiled prompt.

## Private records

The manifest, the ordered bodies and the replay rows stay on the development server, because they hold private request text.
This page gives only counts and SHA-256 values. [The first replay](product-masking-replay.md#private-records) describes the fields of the manifest and of the harm rows.
The field `compiled-prompt` of a row holds the switch position. In a time row, the field `compiled` is true for each turn that is a pair.

## Commands

Run these commands on the development server, from a checkout of commit `437a564a6d2194d3fa52f23cca42dffc7aa39d26`.
`OUT` is the private folder. `CHANCE` is the folder `pass1`, and `LIMIT` is the folder with 4,096 output tokens. `ENGINE` is the engine address.
`MODEL` is the model file, and `FIRST` is the rows file of the first time replay.
`MINUTES` is the time left in the booking or in the GPU cap, if less, minus the time of one pair or one run.

The selection for this page used these commands, one time:

```sh
(cd services/proxy && GOTOOLCHAIN=go1.26.11 CGO_ENABLED=0 go build -trimpath -buildvcs=false -o "$OUT/maskingscreen" ./internal/endpoint/maskingscreen)
python3 scripts/research/masking_replay.py select --switch compiled-prompt \
  --client-image sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d \
  --launcher "$OUT/maskingscreen" --engine "$ENGINE" \
  --manifest "$OUT/manifest.jsonl" --bodies "$OUT/bodies.jsonl" "$CHANCE" "$LIMIT"
```

Each booking starts with a check of the SHA-256 values. Compare them with this page before the first call:

```sh
sha256sum "$OUT/manifest.jsonl" "$OUT/bodies.jsonl" "$FIRST" "$MODEL"
```

First, the time replay runs. Start the same command again in the next booking when runs are still open. It prints the time table:

```sh
python3 scripts/research/masking_replay.py time --switch compiled-prompt --bodies "$OUT/bodies.jsonl" --without "$FIRST" \
  --engine "$ENGINE" --rows "$OUT/time-rows.jsonl" --minutes "$MINUTES"
```

Only after a PASS, the harm replay runs. It continues with the open pairs in each booking:

```sh
python3 scripts/research/masking_replay.py run --switch compiled-prompt --manifest "$OUT/manifest.jsonl" \
  --engine "$ENGINE" --rows "$OUT/rows.jsonl" --minutes "$MINUTES"
```

The score needs no engine:

```sh
python3 scripts/research/masking_replay.py score --switch compiled-prompt --manifest "$OUT/manifest.jsonl" --rows "$OUT/rows.jsonl"
```
