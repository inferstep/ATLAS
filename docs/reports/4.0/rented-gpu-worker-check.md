# A rented graphics card machine for the registered tests: the check of the first machine

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-15, before the first call on a rented machine. The result comes after the last call.

Four registered tests wait for the one graphics card of the development server.
A rented machine with the same card type can run one of them at the same time.
This check compares one rented machine with the development server before a test uses it.
The terms **Python write** and **fails** have the meaning that the [first replay of the Python writes](python-write-replay.md) gives.

## Question

Does a rented machine with one RTX 5060 Ti 16 GB give the same replies as the development server, with the same inputs?

## Fixed inputs

The inputs are those of the [model file selection](model-file-selection.md), arm `newest-file`.

| Input | Value |
| --- | --- |
| Requests | The private request list of that comparison, 101 requests. SHA-256 `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044` |
| Reference replies | The rows of that comparison on the development server. SHA-256 of the proof rows: `f4a1084f0a60c0ab90b86e0e92e97ddce59c1aff2cf9937bfb35eddf66766c0a`. SHA-256 of the scored rows: `bd6cc71f640ca59f4fd65e7f0b5e424ee756231fb30a9f4a061a41cb761d9cf7` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Engine start | The start command and the checks of the booking script of that comparison. The host prompt cache is off. |
| Script | `scripts/research/python_write_replay.py` at the commit `732ec358`, which that comparison used |
| Seeds | 1 for the proof requests and 1040 for the list |

Only the machine differs. The rented machine is an on-demand virtual machine on a host that the rental service verified.

## Order of the calls

1. The two proof requests with seed 1.
2. The list with seed 1040, in its order, for 15 minutes. The development server answered about 20 requests in that time.
3. Only when a reply differs: the rest of the list with seed 1040.

```sh
python3 scripts/research/python_write_replay.py run --arm newest-file --proof --manifest manifest.jsonl \
  --engine "$ENGINE" --rows proof-rows.jsonl --minutes 15
python3 scripts/research/python_write_replay.py run --arm newest-file --seed 1040 --manifest manifest.jsonl \
  --engine "$ENGINE" --rows rows.jsonl --minutes 15
```

## Comparison

Compare each reply with the reference reply for the same request and seed.
Join the `delta` parts of the reply stream in their order: the reasoning, the text, and the name and arguments of each tool call.
Two replies are equal when the joined parts and the finish reason are equal.
The identifiers and the times of the stream are not compared.

## Rule

Use the first row that applies:

| Outcome | Condition | Result |
| --- | --- | --- |
| IDENTICAL | Each compared reply is equal, and at least 10 replies of seed 1040 were compared. | The machine passes. |
| VALID, NOT IDENTICAL | A reply differs, and the 101 replies of seed 1040 have no engine error. Each reply has a finish reason. At most 5 % of the replies with a Python write fail. | The machine passes. Each test that uses a rented machine says that the card does not give the same replies as the development server. |
| FAIL | Each other case. | The machine does not pass. |

- For a difference, the result gives the number of different replies and the position of the first difference in each.
- 5 % is the limit of the model file selection. The parser is that of Python 3.9 on the development server.
- All arms of one test run on one machine. Thus the pairs of a test stay valid when the replies are not identical.
- Each later rented machine answers the two proof requests before its first scored run, with the same comparison.
  When the first machine is IDENTICAL and a later machine is not, the later machine is not used.

Added on 2026-12-30: the pilot of the RTX 5070 Ti has the [rule for another card type](rented-gpu-card-pilot.md#the-proof-for-another-card-type).

## Limits and stopping rule

- The check stops after three failed machine starts or failed checks in total, or at 3 dollars before the first pass.
  Then the result is "not reached", and the waiting tests do not change.
- The check measures no speed. A test that reports speed stays on the development server.
- The rented machine gets no secret. It gets the recorded requests of the list, so these texts go to a rented host.
  The data is deleted before the machine is destroyed.
- The request list, the replies and the scripts for the rental stay private. This page gives counts, hashes and settings only.

## Results

Added on 2026-12-15, after the last call of the check. No registered rule changed.

**The first machine is IDENTICAL, so it passes.** The two proof requests on the second machine are also equal.

| Machine | Seed | Compared replies | Different replies | SHA-256 of the rows |
| --- | --- | --- | --- | --- |
| 1 | 1 | 2 | 0 | `1a91fda8cc4a236437c4597e9032a0d88fe8545af903af4fd0e9ed3b5636b7c0` |
| 1 | 1040 | 26 | 0 | `674b7060036fc77912eba99812b7adff6b7ca6ef732ec1d3611c803b5146a035` |
| 2 | 1 | 2 | 0 | `cdd5926a50f48108bd68df6dadb1be030f0a17a15b09e781d0c9c094bda29c1a` |

The 28 replies of machine 1 have 135,207 characters. No reply has an engine error, and no reply with a Python write fails.
The calls ran from 19:12 to 19:30 UTC, after the registration commit at 18:52 UTC.

| Property | Machine 1 | Machine 2 | Development server |
| --- | --- | --- | --- |
| Card | RTX 5060 Ti, 16311 MiB, 180 W | The same | RTX 5060 Ti, 16311 MiB, 150 W |
| Driver | 580.95.05 | 580.95.05 | 595.71.05 |
| Docker, kernel | 29.0.3, 6.8.0-87 | 29.0.3, 6.8.0-87 | 29.4.1, 5.14.0-611 |
| Host number, country | 721705, Norway | 70221, Canada | — |
| Price for each hour | 0.184 dollars | 0.201 dollars | — |

- Machine 1 cost 0.10 dollars from its rent to the end of the check, 34 minutes.
- Two starts stopped before the engine answered, and no request went out. They count as two of the three permitted failures.
  On machine 1, a copy step had changed a symbolic link in the checkout. On machine 2, a different test used the same port.
- The owner changed the order during the check: machines 2 and 3 were rented before machine 1 passed.
  No scored run of a waiting test started before the pass.
- Machine 3 had no test that was ready. It was destroyed after 12 minutes, for 0.04 dollars.

The result covers one request list, one model file and one engine setting.
It does not show that each machine of the service gives the same replies. Thus each later machine answers the two proof requests first.
