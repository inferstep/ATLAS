# OpenCode and Crush with the real model

Date 2026-12-12. Issue [#1148](https://github.com/inferstep/ATLAS/issues/1148). Part 8, section 8.8, row 2.10.

**Result: both clients pass.** OpenCode 2.2.7 and Crush 1.0.0 each did the two-file task through the installed endpoint
with the real model. Crush needed only a profile file. A request without a key got status 401.

The first run failed for OpenCode. The cause was the form of the test value. The section "The first run" gives the
measurement and the correction.

## Method

`scripts/client_smoke.py live` makes an install of its own from the checkout. It makes a new key with
`atlas key --new` and starts the endpoint with `atlas serve`. It writes the configuration of each client with
`atlas connect <client> --write`. Each client then gets this task:

> Read color.txt and shape.txt. Tell me the color and shape.

`color.txt` holds three random words, new for each client and run. `shape.txt` holds `square`.

The container of a client has no network. A relay passes its requests to the endpoint and to no other address.
The relay passes only `GET /v1/models` and `POST /v1/chat/completions`. It keeps the bodies of the requests. It keeps
no header and no key.

A client passes when two things are true:

- A request holds a result of the client's own read tool with the color value.
- The final answer holds the color value and the shape value.

## What ran

| Item | Value |
|---|---|
| Commit at the start of the work | `c5bc8433faec6978546841b1cef1dc7a1c19975f`. The parts of #1144 and #1147 were there |
| Commit of the run | `55eeb93b3c465f6ad78cf79bb861ec11eecffd02` |
| Endpoint image | `atlas-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac` |
| Commit of the image | `d724633e7b65694473747c78404d7fce66fce391` on `dev`. The commit of the run has the same endpoint source |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf` |
| Model SHA-256 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| llama.cpp version | `b1-1579b02` |
| OpenCode 2.2.7, package hash | `sha512-wk/DPHxr4maiW+FmQp8ztoXlo/vC5qsmEIHsLNaNLZL2iaIYfhyqFRe6CRsCVxy+ib0sfK07X2IepFw7ZSKqNQ==` |
| Crush 1.0.0, package hash | `sha256-D0tcc34ICm2F2sx7lHUjGYcytUPInZi2hr96HV2ruZ4=` |

## Results

| Check | Result |
|---|---|
| `atlas connect crush` writes the configuration from the profile file alone | Passed. A test compares the file with an expected file |
| The configuration holds the address, the model and a reference to the key, and no key text | Passed, in the same test |
| Crush needs no change of the endpoint source or of the `atlas connect` code | Passed |
| OpenCode reads the file with its tool `read` | Passed. The second request holds the result |
| OpenCode gives both values | Passed: "The color is copper-harbor-pebble and the shape is a square." |
| Crush reads the file with its tool `view` | Passed. The fifth request holds the result |
| Crush gives both values | Passed: "The color is amber-lantern-falcon and the shape is square." |
| A request without a key gets 401, and the message names `atlas key` | Passed |

The two requests with the tool results are public recordings. The protocol conformance replay reads them.
[Notes and redactions](../../../tests/conformance/crush/README.md)

### The step of the nightly run

The last step of the nightly run ran once by hand on the same commit, with the function that the night calls.
Both clients passed again. The step made the status `server/clients` with the state "success". The status was not sent.

## The first run

The first run was on commit `ec21baf619e7eabdf1aaa2367a3761e17cc9cdf3`, with the endpoint image of commit
`d6be51376e823a389a9cfa1d61284dc535263cce`. The color value was then the word `live` with eight hexadecimal digits.

**Observation.** Crush passed. OpenCode failed: `color.txt` held `live-1306a177`, and the final answer was
"The color is #1306a177 and the shape is a square." The last request of OpenCode held the correct value. A second run
on the same commit passed for both clients.

**Possible causes.** The form of the value, which looks like a color code of a web page. The endpoint. The model with
any value.

**Measurement.** The last request of each client was sent again, with a new value each time. One half went to the
engine, and one half went through the endpoint. The table gives the replies that held the exact value.

| Form of the value | Example | OpenCode, engine | OpenCode, endpoint | Crush, engine | Crush, endpoint | Wrong |
|---|---|---|---|---|---|---|
| `live` and hexadecimal digits | `live-329465c6` | 18 of 20 | 16 of 20 | 18 of 20 | 20 of 20 | 8 of 80 |
| `live` and random letters | `live-vryyvgpp` | 20 of 20 | 19 of 20 | 18 of 20 | 19 of 20 | 4 of 80 |
| Three words | `copper-harbor-pebble` | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 | 0 of 80 |

**Cause.** The form of the value. The model sometimes changes a value of random characters, and it copied each value of
words correctly. All 6 wrong OpenCode replies to a hexadecimal value gave a color code with `#`. The endpoint is not
necessary for the error: the engine alone gave 4 wrong replies of 40 to this form, and the endpoint also gave 4 of 40.

**Correction.** The color value is now three random words. The check still needs the exact value in the answer.

The rule for this decision was written before the measurement. More errors through the endpoint meant a defect of the
endpoint. Errors only with a value that looks like a code meant a defect of the test value.

### Three corrections of the command

- A run that a signal stopped left its containers on the card. The command now removes them after the signal.
- Compose tried to build an image that was not on the server, without its source. The command now downloads the missing
  images first.
- The relay passed each path that a client asked for. Two code scanners reported this. The relay now passes only the
  two paths of the section "Method" and gives 404 for each other path.

All three corrections ran on the server with real images. The third one came after the run of the table above. The live
run and the step of the nightly run then passed again for both clients, on commit
`a17be20c430031bab06d35df0ea758c6440a3854` with the same endpoint image and engine.

## The run with the Node.js image

Date 2026-12-13. The client containers no longer start from the image `atlas-sandbox`, because ATLAS 4.0 ships
without the scratch sandbox. They start from a public Node.js image that is pinned by its digest. The start command
waits for the relay with `node` in place of `curl`, because the slim image has no `curl`.

| Item | Value |
|---|---|
| Commit of the run | `94269e8327e5ea9402a25b1aa508d3d7c9e8113a`. The commit of the branch after its rebase onto `dev` has the same `scripts/client_smoke.py` |
| Image of the client containers | `docker.io/node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8` |
| Endpoint image | `atlas-proxy@sha256:3c64c8eb21d728ecf0c1adffd4c38d76289768d3624f6a913d38f330d2942991`, of commit `0580a5978028f30411c31e066cddee8dac14a661` |
| Model file and llama.cpp version | The same as in the section "What ran" |

| Check | Result |
|---|---|
| OpenCode | Passed. The third request holds the result of `read`. The answer holds both values |
| Crush | Passed. The fifth request holds the result of `view`. The answer holds both values |
| A request without a key gets 401 | Passed |

The slim image was sufficient. The run did not need the fallback, the full Node.js image.

## Limits

- Each client passed two live runs and two runs of the nightly step with the corrected value. This shows that the path
  works. It does not measure how often a client completes a task.
- The measurement of the value has 20 replies for each cell. A small difference between the engine and the endpoint
  would not show.
- The task is small. It checks one read tool of each client, not its edit tools or long sessions.

### What the profile format cannot do for Crush

The profile connects Crush, and these limits did not stop the check. The format needs a change for all clients to
remove them.

- Crush keeps its default model as a pair of provider and model. The format sets one text value. So `--set-default` is
  not sufficient when the user has another provider, and a choice in the state file of Crush has priority.
- The format does not fill a placeholder inside a list.
- The preview of `atlas connect` hides the reference to the key file of Crush as if it were a key.
