# The text gates: rules and harm replay

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1193](https://github.com/inferstep/ATLAS/issues/1193).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**Note of 2026-12-25:** these text checks left release 4.0 ([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). Their code and their tests are under the tag `research/4.0/text-gates`.

The text gates read a final reply before the client gets it (Part 3, section 3.10). A final reply has text and no tool call.
When the reply promises work and stops, the endpoint asks the model one time to do the work now or to give the complete answer.
The switch is `TextGates`. It is off, and it has no environment variable.

**The answer in short.** The gates changed no reply on 750 stored runs. The final rules also matched none of the 1,128 final replies.
So the replay shows no harm, and it also shows no use on these runs.
The first form of one rule matched six replies, and four of these matches were wrong. The corrected rule matches none of the six, also not the two right ones.

## The rules

The rules are in `services/proxy/internal/gates/text.go`. They come from the agent loop of ATLAS 3.x and read English only.

| Check | A reply matches when |
| --- | --- |
| `promised_content` | It ends with a promise of content, and the content does not follow. |
| `announced_tool` | No tool ran, and the closing says that the model will look at something. |
| `deferred_reply` | A tool ran, and the closing names work that is not done, or it asks the user to wait. |

- "A tool ran" means that the client sent a tool result after the last message that the user typed. A message that the client wrote does not count as typed.
- The closing is the last paragraph, at most 320 bytes, without the offers to the user.
- A reply that says that the model could not do the work is an answer. It matches no rule. In 3.x, this exception was only for the deferred reply.

## The repair

- The gates act only on a reply that passed the form check and the loop check and that has the finish reason `stop`. They need `FormChecks` and a client that the profile recognizes.
- The gates do not read the summary that a client asks for when it compacts a session. A summary can name the next steps.
- One request gets at most one text repair. It uses the token budget of the request and counts in the limit of two repairs.
- The new reply can have a tool call. It must pass the form check, and the loop check when that is on, and no text rule can match it.
- The apply gate and the candidate step then read the new reply as each other reply.
- In each other case, the client gets the first reply unchanged. The gates never block a reply and never give the client an error.
- The session record has the decisions with the kind `text`. The log has the check name and the number of repairs, and no text of the reply.

## The harm replay

`TestTextGateReplay` in `services/proxy/internal/endpoint/text_gate_replay_test.go` sends the stored client requests through the real route, with the switch on.
It calls no model. A stand-in for the engine gives the stored reply each time, so each repair fails.

The test runs only when `ATLAS_TEXT_REPLAY_FIT` and `ATLAS_TEXT_REPLAY_FRESH` name the record folders. The records are private and stay on the development server.
The branch commit `653f8599` has the first form of the rules, and `0bffadab` has the final rules. The build read the fresh records only after the second commit.
Later, a correction of the replay test took session titles and compaction summaries out of the count of final replies. It changed no rule.

| Count, final rules | Fit | Fresh |
| --- | ---: | ---: |
| Runs | 672 | 78 |
| Runs with the grade pass / fail / unverified | 453 / 205 / 14 | 57 / 20 / 1 |
| Requests with a reply | 13,372 | 1,535 |
| Final replies with text | 1,004 | 124 |
| Matches of `promised_content` | 0 | 0 |
| Matches of `announced_tool` | 0 | 0 |
| Matches of `deferred_reply` | 0 | 0 |
| Matches in passed runs / in failed runs | 0 / 0 | 0 / 0 |
| Wrong matches | 0 | 0 |
| Additional model calls | 0 | 0 |
| Replies that the client got with a change | 0 | 0 |

**No rule has a match with the final rules.** `promised_content` and `deferred_reply` had no match with the first form either.

### The one change of a rule

The first form of `announced_tool` was the rule of 3.x, which reads the complete reply. It matched six fit replies, with one additional model call for each.
The build session read these matches on the development server and gave each one a label.

| Label | Matches | In passed runs | In failed runs |
| --- | ---: | ---: | ---: |
| Promises work that it did not do | 2 | 1 | 1 |
| Wrong match | 4 | 3 | 1 |

The wrong matches had two causes. The rule read an offer to the user as an announcement, or it found a verb inside another word.
Two of the four wrong matches are the same reply. Two runs of one task with one seed gave it.

The plan of this work permitted one change for this case: the rule reads only the closing, as `deferred_reply` does.
The change removed the four wrong matches. It also removed the two right matches, because their last paragraph has no announcement that the rule knows.
No ported row of the 3.x tests changed its result.

### The records

All folders have the selected model file, `gemma-4-12b-it-Q4_K_M.gguf` with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
No run is in two folders, so each run counts one time.

| Group | Folder | Runs |
| --- | --- | ---: |
| Fit | `gf895-level1/a` | 72 |
| Fit | `gf895-level1/b` | 72 |
| Fit | `gf1349-calibration/round1` | 48 |
| Fit | `gf1349-calibration/round2` | 18 |
| Fit | `gf1349-calibration/round3` | 30 |
| Fit | `chance-rate-baseline/pass1` | 108 |
| Fit | `chance-rate-baseline/pass2` | 108 |
| Fit | `gf1268-output-limit/4096` | 108 |
| Fit | `gf1268-output-limit/12288` | 108 |
| Fresh | `gf1246-output-limit/4096` | 39 |
| Fresh | `gf1246-output-limit/12288` | 39 |

## Limits

- **The replay shows no repair of a real model.** It does not show what a repair does after a wrong match or after a right one.
- **There is no claim of a gain.** Only an integrated round can measure the delivery. With no match on stored runs, a round of this size can also have no match.
- **The rules miss promises.** The two right matches show this. The replay did not look for other promises that no rule matched.
- **The fresh group is small, and it is not a new situation.** It has 124 final replies. Each fresh run has a task that is also in the fit group, with the same client and the same model file.
- **One session gave the labels.** No second reader checked them.
- **The replay does not delete a gate.** No replay number removes a mechanism now ([ADR 0027](../../adr/0027-prospective-mechanism-elimination-rules.md), rule 3).
