# Frozen form checks for issue #1141

## Recorded calibration replies

Use all 48 sessions in the selected Phase 0 calibration manifest. Its SHA-256 digest is
`e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178`.
SHA-256 identifies a file by its contents.

Each line of `phase0.txt` corresponds to one session in manifest order.
The first field gives the SHA-256 digest of the complete request file.
The other fields give the expected result for each row in file order.
The digest of `phase0.txt` is `9de8f22cb110f900009828fb94a94ccafd408695aa4659491e50bf5708e61805`.

| Expected result | Rows | Selection rule |
|---|---:|---|
| call | 689 | One offered call has a complete argument object that satisfies the request schema. |
| text | 41 | The reply has visible text and no call. The request offered tools. |
| empty | 29 | The reply has neither visible text nor a call. These replies reached the length limit. |
| length | 3 | The length limit cut an argument object. Two calls used write and one used shell. |
| side | 48 | The request offered no tools. Its reply contains text. |
| missing | 28 | The request row has no reply. |

The files contain 838 requests and 810 captured replies. Of the 762 replies to requests with tools, 730 are valid and 32 fail.
To label them, join each choice's argument fragments by tool index. Use only the tool definitions from that same request row.
Decode the complete argument string as one JSON object. Check its schema with Python jsonschema 4.26.0 before testing the Go gate.
Count a length stop as a cut call only when it interrupts a call.
The original files stay private. The manifest contains no argument values or client identifiers.

## Historical incidents

The incident report counts nine events in 127 sessions. The original replies and tool definitions for these nine events were unavailable.
The public fixture identifies each reconstruction by run, task, repetition and turn. It uses short sample bodies and reconstructed tool definitions.
Five cases represent a complete call that ran into prose or another message.
Four represent a quote error. Two of those also ran into another message.
Some reconstructions have valid JSON with an extra forbidden property, as described in the incident report.
The nine reconstructions are separate from the 810 captured replies. [Incident table](https://github.com/inferstep/ATLAS/issues/217#issuecomment-5881938105)

The incident comment's SHA-256 digest is `c2eee210acf79a99f18e4ebcff532fc4030fbf40d32d9f6f1e6c75d73056522f`.
To reproduce it, hash the output of `gh api repos/inferstep/ATLAS/issues/comments/5881938105 --jq .body`, including the final newline.

## Public replay

The digest of `cases.json` is `be41918ec231dc820ec970383d72638b1284e4d45a3f86b6dfccb24359f03f85`.
It contains the nine reconstructions and 23 additional cases. Four of the 23 are valid controls.
Each group supplies its own request tools. The calibration examples retain the schema rules and omit explanatory text.
A different request reuses a tool name with a different schema.
A valid body includes a quote, prose and channel delimiters.
These cases measure form checks. A repair success requires a separate endpoint run.

From `services/proxy`, run the public replay in both switch positions:

    go test -count=1 -run TestFormReplay ./internal/gates

To repeat the private replay, set `ATLAS_FORM_CALIBRATION` to the selected calibration folder containing `runs.jsonl` and `requests/`:

    go test -count=1 -run TestCalibrationReplay -v ./internal/gates

## Replay result

| Replay measure | Gate off | Gate on |
|---|---:|---:|
| Recorded incomplete calls flagged | 0/3 | 3/3 |
| Recorded empty replies flagged | 0/29 | 29/29 |
| Valid recorded calls changed or flagged | 0/689 | 0/689 |
| Valid recorded text replies changed or flagged | 0/89 | 0/89 |
| Historical reconstructions flagged | 0/9 | 9/9 |
| Additional invalid public cases flagged | 0/19 | 19/19 |
| Valid public controls changed or flagged | 0/4 | 0/4 |

Each public case gave the same verdict in complete and streamed form.
The private replay used the recorded stream fragments. All 48 source file digests matched.
Both validator-only runs used zero engine calls. The registered endpoint replay below measures delivery and repair attempts.

## Registered endpoint replay

The registered chat route uses `ChatCompletions.FormChecks` to enable the checks and private repairs together.
The Go field is off by default, and `cmd/atlas-endpoint` turns it on. The endpoint forwards requests without tools in either position.
Only the client runs tools.

Run these commands from `services/proxy`. The first test also runs in the regular proxy suite.

    go test -count=1 -v -run '^TestRegisteredFormReplay$' ./internal/endpoint
    ATLAS_FORM_CALIBRATION="${ATLAS_FORM_CALIBRATION:?set the recording directory}" go test -count=1 -v -run '^TestRegisteredCalibrationReplay$' ./internal/endpoint

Both tests check the input digests listed above. The private test also checks each request file against its digest in `phase0.txt`.
Each pair uses the same request and initial engine reply. The test reads the complete response or the stream as a client.
The private stream uses the captured frames. The complete version joins those frames into a single reply and removes the streaming options.
The public fixture supplies the tool definitions, arguments and expected failures. The test supplies the call identifiers and wire envelopes.

Each cell below gives **off / on**. Each row gives the counts for one reply format.
The complete run and the stream run produced the same delivery counts. They replay the same cases, so their denominators overlap.

| Source and initial reply | Requests per format | Valid calls delivered | Invalid calls delivered | Empty replies delivered | Calls repaired | Replies delivered after failed repairs | Valid controls changed | Extra generations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Private, valid call | 689 | 689 / 689 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Private, text with tools | 41 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Private, text without tools | 48 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Private, cut call | 3 | 0 / 0 | 3 / 3 | 0 / 0 | 0 / 0 | 0 / 3 | — | 0 / 0 |
| Private, empty | 29 | 0 / 0 | 0 / 0 | 29 / 29 | 0 / 0 | 0 / 29 | — | 0 / 0 |
| Historical reconstructions | 9 | 0 / 1 | 9 / 8 | 0 / 0 | 0 / 1 | 0 / 8 | — | 0 / 17 |
| Other invalid public cases | 19 | 1 / 1 | 17 / 17 | 2 / 2 | 0 / 0 | 0 / 19 | — | 0 / 38 |
| Valid public controls | 4 | 4 / 4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

The 28 missing private replies have no delivery measure. Each of the 32 private failures used all 4,096 output tokens.
So no repair starts for them, and the endpoint delivers the first reply with zero extra generations.
The nine reconstructions cover five run-ons and four quote errors. The first has a scripted correction that removes a forbidden property.
For the other eight reconstructions and 19 invalid public cases, the engine repeats the failed reply until both repairs are spent.
The endpoint then delivers the first reply. The test requires that this reply is equal to the reply with the checks off.
With the checks on, no request of the replay ends with an error for the client.
One invalid public reply contains a valid sibling call. Three valid public replies contain four calls. The fourth valid reply contains text.

Each request used one initial generation. The public continuations added 55 generations per format with checks on.
Complete requests and streams with checks off used zero readiness probes in this replay.
Streams with checks on used one probe per request with tools, for 762 private probes and 32 public probes.
The inputs contain no observed model repair responses. The counts measure delivery and scripted repair handling.
