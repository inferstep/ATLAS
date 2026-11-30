# Part 1: Evidence

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part gives the facts that the plan stands on. It has four groups: the ATLAS records, the literature,
the tests of this session, and the things that nobody knows yet. The last section turns past failures into rules.

---

## 1.1 What the ATLAS records show

All statements in this section are [RECORD]. `research/04-lens-and-v3-audit.md` and `research/06-issue-triage.md` give the sources.

**ATLAS has no valid result that shows a gain.**

- `README.md:146` says: "ATLAS has no current benchmark result."
- The 74.6 % result of V3.0 was withdrawn on 2026-09-25 (#28). The grading used only the printed examples. 14 of 90 re-graded passes failed the hidden tests.
- Held-out block 1 (#242): ATLAS delivered 3 of 72 tasks and the bare model 1 of 72. The difference is +2.8 points, with an interval from 0.0 to +8.3.
  Both numbers are near zero. A benchmark where the bare model passes 1.4 % cannot show a gain of normal size.

**Where the time and the failures went in block 1.**

| Observation | Number |
|---|---|
| Sessions that ended on the failure breaker | 32 of 72 |
| Calls in failure streaks that were refusals by ATLAS's own guards | 56 of 102 |
| `structural_edit` on a Python method that succeeded | 0 of 16 |
| Share of the time that the model server was busy | 98 % |
| Share of the model-server time that V3 used | about one third |
| Final replies that claimed completion on a failed task | 4 of 4 (ATLAS), 21 of 22 (bare model) |
| Largest context in a session (run 16, 28 sessions, #162) | 15,406 tokens. The configured context was 131,072 tokens, the total over all slots. |

**The Geometric Lens.**

- No valid measurement shows that the lens improves task success.
- A/B on 14 tasks with 2 runs for each arm (#281, 2026-10-01): 20 of 28 runs with the calibrated lens, 23 of 28 runs with a neutral lens. Fisher p = 0.53.
- On a release 3.1.6 install, five different inputs got the same score, G(x) = 0.6142.
- The project's own policy document calls the working signal a "degeneracy veto, not a correctness predictor" (`CANDIDATE_POLICY.md:293`).
- The reported quality numbers (AUC 0.73 for the default model) are optimistic by construction. Part 4 gives the three reasons.

**The steering vector.** An A/B with 120 probes on the default model showed no measurable effect (#239). The model selects the intended tool in 95 % of the cases without the vector.

**The V3 pipeline.**

- It has no behavioral check for Python (#234).
- 21 of 36 self-generated tests were wrong.
- 453 of 487 entries of the Refinement Loop finished zero iterations.
- In condition E, failed tasks used about 88 % of all tokens.
- V3 replaced a test file with module code in 3 of 6 cases (#259).

**Other records that matter for 4.0.**

- A planning mode behind a default-off flag became a parallel path that nobody measured (#148).
- 1,180 recorded output streams hold 25 real loops (#261). They are a ready test set for a loop detector.
- A reply check built on a phrase list fires wrongly (#273).
- A refusal of a valid model reply after generation caused failed sessions (#328).

## 1.2 What the literature shows

All statements in this section are [LIT]. The research reports give each link and the read depth (full text or abstract).

**Long input decreases the quality of small models.**

- NoLiMa: Gemma 3 12B scores 87.4 on the short form, 39.9 at 4,000 tokens and 7.3 at 32,000 tokens.
- "Lost in Multi-Turn": when a request arrives in pieces across turns, models of 8 to 14 B keep 50 to 63 % of their single-turn quality. With one consolidated request they keep 87 to 99 %.

**Simple context management is as good as complex context management.**

- Masking old tool results gives the same success as a model-written summary, at about half the cost ("The Complexity Trap").
- A 30B model with a managed 32k context loses 1 to 4 points against a 128k context. A recall tool for the model gave no gain (arXiv:2609.20804).
- Compression decreased repository-level generation by 3.9 to 4.9 points (arXiv:2609.32459).
- A model that rewrites its own context can destroy it: 18,282 tokens became 122 tokens in one rewrite (ACE).
- None of eleven production coding harnesses uses embedding retrieval for code.

**Checks in the harness help small models. Long instructions in the prompt hurt them.**

- Harness-side checks and loop regulation raised a 4B model from 27.9 to 59.5 on AgentBench (Life-Harness, arXiv:2605.22166).
- A plan/execute/submit instruction in the prompt decreased every small model by 5 to 33 points (AgentFloor, arXiv:2605.00334).

**The value of extra candidates depends on the verifier.**

- Without a check that can tell a correct candidate from a wrong one, more candidates give little.
- Repair with real execution feedback has the best gain for each model call. The gain stops after 2 to 3 rounds.
- 37 to 54 % of the tests that an 8B model writes are wrong.
- Published hidden-state probes reach an AUROC of about 0.8 in distribution, and 0 to 5 points of selection gain on 7 to 8B models.
- For activation steering, no end-to-end evidence exists. The main small-model paper was withdrawn (arXiv 2602.04935).

**The limit of this evidence.** Almost all agent studies use models of 30B or larger. No study gives a context-length curve for a coding agent below 15B.
No study measures an endpoint between a third-party client and a small model. The transfer to a 12B model is an inference in each case.

## 1.3 What this session measured

All statements in this section are [MEASURED], on a Mac, with OpenCode 2.2.7. Part 5 gives the method and the limits.

**The request of a real client.**

| Fact | Value |
|---|---|
| Interface | Chat Completions, `stream: true`, `stream_options.include_usage`, `max_completion_tokens: 4096` |
| Message roles in the first request | `system`, `user` |
| Session headers | `x-opencode-session`, `x-session-id`, `x-session-affinity` |
| System prompt | 23,239 characters |
| — of which the list of the user's installed skills | 15,251 characters |
| — of which the environment block | 522 characters |
| Tool definitions | 12 tools, 14,042 characters |
| Side call | One request with no tools for each new session, to make a title |
| Reasoning text | OpenCode shows `reasoning_content` as "Thinking" |

Before the model reads the first word of the user, it reads about 37,000 characters of system text and tool definitions.
A short tool view of the same twelve tools has 1,698 characters in the prototype.

**The patience of a real client.** OpenCode waited 603 seconds for the first content of a turn and then completed normally.
The result was the same with no keepalive, with comment lines, and with reasoning chunks. No retry occurred.
In each case the response headers arrived at once.

**The pilot with the real model.** See Part 5, section 5.3.

## 1.4 What the source code of the clients shows

All statements in this section are [LIT, code reading]. `research/03b-client-behavior-group1.md` and `research/03c-client-behavior-group2.md` give the file and line for each.

| Client | Tool calls | Session header | Shortest time limit | Own compaction |
|---|---|---|---|---|
| OpenCode 2.2.7 | Native | Yes | 300 s to the headers, 900 s between chunks | At about half of a 32k window |
| Crush | Native | Yes | 120 s between chunks | At 20 % remaining |
| Goose | Native | Yes | 600 s | At 80 % |
| Qwen Code | Native | No | 120 s to the first response | At 85 % |
| Zed | Native | No (default) | not found | At 90 % |
| Cline 4.1.26 | Native | No | not found | At about 81 % |
| Aider | Text edit formats, no tools | No | 600 s | — |
| Codex CLI | Responses API only | — | 300 s between events | — |
| Roo Code, Continue | Archived or not maintained | — | — | — |

Three consequences:

1. One endpoint with the Chat Completions interface and native tool calls serves six of the ten clients. Codex CLI needs a different interface.
2. Edit tools have different names and fields in each client. The endpoint needs a map for each client that it supports completely.
3. OpenCode compacts a 32,768-token window at about 16,768 tokens. It then sends a summary request. The endpoint must recognize this request.

## 1.5 What nobody knows yet

Each line is OPEN, except line 4, which has a result. Part 5 has the experiment for each. Line 7 has its test in Part 3c, section 3c.10.

1. Does a shorter, managed prompt make the default model deliver more tasks under OpenCode? This is the central hypothesis.
2. Does the default model write valid tool calls for OpenCode's edit tools without help?
3. Does the gain of harness-side checks (Life-Harness) transfer when the harness cannot see the workspace?
4. Does a hidden-state signal for correctness exist in the default model, when it is measured without the known defects?
   [MEASURED] Experiment L1 answered it on stored data: the probe was not above free text features (Part 4, section 4.1). The Geometric Lens is removed. It has no return path.
5. How long does the engine need to evaluate a compiled prompt on the reference GPU, with and without prompt-cache reuse?
6. Do users accept a turn that shows no text until it is complete?
7. Does p of the turn verifier separate good outputs from bad outputs of our own model, with a threshold that holds on new items?

The plan does not assume a "yes" for any of these.

## 1.6 An observation against the hypothesis

[RECORD] In run 16 (28 sessions) the largest context was 15,406 tokens (#162). The configured context was 131,072 tokens, and that number is the total over all slots.
With the default of 4 slots, one slot has 32,768 tokens, and the peak was about 47 % of a slot. The slot count of run 16 was not checked. Sessions failed at this size.
So context overflow was not the cause of those failures. An earlier draft of this plan gave "12 % of the window" and named block 1. Both were wrong (`research/07-gap-review.md`, finding 6).

[INFERENCE] This does not refute the hypothesis, because quality already falls far below the window size (NoLiMa: at 4,000 tokens).
But it limits the claim. Context management alone can be "sufficient but not better": it makes long tasks possible and does not make them succeed.
For this reason the plan measures each mechanism alone, and the response gates and the completion check are separate mechanisms with their own tests.

## 1.7 Lessons that the design must obey

Each row is a past failure with its record, and the rule that this plan takes from it.

| # | What failed | Record | Rule in this plan |
|---|---|---|---|
| L1 | A required component had no measured gain. | Lens, ADR 0011, #281 | No component is required without a measured gain. A check that did not run is visible as "not run". |
| L2 | A default-off flag became a parallel path. | #148 | CI runs each switch in both positions. Before the release, a mechanism is on or deleted. A V3 stage is the exception: no V3 stage is deleted without a decision of the owner (Part 4, section 4.3, rule 5). |
| L3 | A result was published and then withdrawn. | #28 | The proof run is pre-registered. Hidden tests grade it. The method is fixed before the run. |
| L4 | The benchmark had a floor effect. | #242 | The task set is calibrated so that the bare arm passes 20 to 60 %. |
| L5 | ATLAS refused its own model's valid replies. | 56 of 102, #328 | The endpoint never refuses a reply that has a valid form. More stages inside one request are not a refusal: ATLAS always delivers an answer. Each gate reports how often it fired wrongly. |
| L6 | Checks ran in the wrong order: expensive work before cheap checks. | Block 1 | Gates run cheapest first, and all run before delivery. |
| L7 | The model claimed completion on failed work. | 4 of 4, 21 of 22 | The false-completion rate is a primary measure of the proof run. |
| L8 | A stage chain spent most compute on tasks that failed. | Condition E, 88 % | A reply that passes its checks and has a high p costs one more model call of one token, the self-check. Each request has a limit of counts for its candidates and its repairs. Each V3 stage has a flag and a telemetry event. |
| L9 | Generated tests were used as a gate. | 21 of 36 wrong | No generated assertion decides a pass. |
| L10 | A steering vector pushed toward a tool that failed. | #239, 0 of 16 | No activation steering in the default path. |
| L11 | Evaluation chose the model on its test split. | Lens training code | Each experiment has its decision rule written before the run. Splits are by task. |
| L12 | A patch held the engine at an old commit. | Hidden-states patch | The default image uses stock llama.cpp. Research builds are separate. |
| L13 | A tool designed for the model failed in use. | `structural_edit` | 4.0 has no tool of its own. A mechanism that changes the tool view needs a measured gain. |
| L14 | The cause of failures was named "model limit" without a test. | Owner rule | Each experiment separates observation, hypothesis and cause. F5 in Part 5 names the tests to run before any capability statement. |
