# ATLAS 4.0 plan: the per-turn endpoint

**Status: the owner ordered the start of the work on 2026-11-30. Date of the text: 2026-11-26.**

The hand-over to the factory was this folder and a starter prompt. The starter prompt is not in the repository.

The plan is in effect from 2026-11-30. The factory started the hand-over of Part 8, section 8.6 on that day.
Release 3.2.0 is paused. Its roadmap ends when Gate G0 gives GO or NO DIFFERENCE (Part 8, section 8.4).

---

## 1. The plan in ten sentences

1. Today ATLAS is a coding agent: it owns the tools, the workspace and the agent loop.
2. Release 4.0 makes ATLAS an endpoint: a server with the OpenAI Chat Completions interface, between a coding client and a local model.
3. The client (OpenCode is the first one) keeps its tools, its workspace, its permissions and its user interface.
4. On each turn, ATLAS decides what the model sees, checks what the model sends, and records the session.
5. Success has two conditions, and both are necessary. First, the result that reaches the user is good: the task is delivered complete and correct, and hidden tests grade it. Second, "client + ATLAS + model" delivers more such tasks than "client + model alone" (Part 2, section 2.3).
6. No measurement of ATLAS shows today that ATLAS, in any form, improves a small model. Research papers measured gains for single mechanisms, mostly with larger models (Part 1, section 1.2). The gain is a final goal of release 4.0 (owner, 2026-11-26). The plan treats it as not shown until the proof run measures it.
7. Phase 0 tests the hypothesis with a throwaway prototype before the factory builds the product. Phase 0 has a stop rule.
8. The Geometric Lens is removed. It has no return path. The steering vector leaves the default path. The V3 pipeline stays, with each stage: its input becomes a request of the client, its output becomes a tool call of the client, and each stage is repaired (Part 4, section 4.3).
9. Release 3.2.0 is paused during Phase 0. After Phase 0, 3.2.0 does not ship, and its promise (capable, reliable, with research-grade proof) moves to 4.0. Only a STOP result of Phase 0 goes to the owner first.
10. The refactor continues, but only for the code that 4.0 keeps. About one third of the proxy is the 3.x agent loop. It is deleted after the endpoint passes the acceptance of Phase 2 (decision D2).

## 2. The parts

| Part | File | Content |
|---|---|---|
| 1 | [1-evidence.md](1-evidence.md) | What the ATLAS records, the literature and the tests of this session show. The lessons that the design must obey. |
| 2 | [2-product.md](2-product.md) | What ATLAS 4.0 is, for whom, and how its success is measured. Goals, non-goals, anti-goals. |
| 2a | [2a-commands-and-interfaces.md](2a-commands-and-interfaces.md) | The commands: the setup of each user. The terminal interface and the extensions as plugins: separate from the core, optional, and auxiliary work. |
| 3 | [3-architecture.md](3-architecture.md) | What the endpoint does on each request, and what it does when a part fails. |
| 3a | [3a-turn-flow.md](3a-turn-flow.md) | Five diagrams: the units, the path of release 3.x through its files, one 4.0 turn through its packages, the request packet, the work state. How ATLAS verifies a candidate. |
| 3b | [3b-session-task-turn.md](3b-session-task-turn.md) | Session, task and turn. How ATLAS selects what one turn sees from the session, without a prompt that grows with the session. Relatedness as a check. |
| 3c | [3c-turn-verifier.md](3c-turn-verifier.md) | The turn verifier: the checked facts of the turn as a gate, and then a self-check of the main model that generates no text. It gives the probability that an output is good and agrees with the task. That number drives the route, the selection and the end of a turn. Its input, its test data, its tests and its pass rule. |
| 4 | [4-research-items.md](4-research-items.md) | The Geometric Lens, the steering vector, the V3 pipeline and the engine: what failed, what stays, what decides. |
| 5 | [5-experiments.md](5-experiments.md) | The tests done in this session. The Phase 0 experiments with their decision rules and stop rules. |
| 6 | [6-code-ci-quality.md](6-code-ci-quality.md) | Which code stays, changes, freezes or goes. The order of the work. CI changes. The quality standard for the release. |
| 7 | [7-benchmark.md](7-benchmark.md) | The research-grade proof run for release 4.0. |
| 8 | [8-roadmap.md](8-roadmap.md) | The phases with their gates. The end of the 3.2.0 roadmap. The new sort of the issues and pull requests. The hand-over to the factory. |
| 9 | [9-risks.md](9-risks.md) | The risk register. The gap review of this plan. What was not checked. |
| | [research/](research/) | The full research reports with their sources. |

Read this file and Part 8 for the decisions. Read Parts 3, 5 and 6 to build.

## 3. Evidence labels

Each important statement in the plan has one label. The label tells how much weight the statement can carry.

| Label | Meaning |
|---|---|
| [MEASURED] | Measured in this session, outside ATLAS, from 2026-11-10 to 2026-11-17. Part 5 and Part 3c give the method and the limits. |
| [MEASURED, simulation] | A number from a simulation script of this session, not from a run of a model. The script name follows. |
| [RECORD] | A fact from the ATLAS repository, its issues, or its reports. The source file or issue number follows. |
| [LIT] | A result from a published paper or from vendor documentation. The research reports give the link. |
| [SOURCED] | A fact from an outside source that is not a paper, for example the page of a benchmark. The source follows. |
| [LIT, code reading] | Read in the source code of a client or an engine. Not confirmed by a run. |
| [INFERENCE] | A conclusion of the author of this plan. No direct measurement. |
| [HYPOTHESIS] | A possible cause or explanation that no measurement of ours tests yet. |
| OPEN | Not known. An experiment in Part 5 or a check in Part 9 answers it. |

A design decision that stands only on [INFERENCE] or on [LIT] from large models is a hypothesis. Part 3 marks each one as GATED.

## 4. Terms

| Term | Meaning |
|---|---|
| Endpoint | The ATLAS 4.0 server. It speaks the OpenAI Chat Completions interface toward the client. |
| Client | The coding program of the user. It owns the tools and the workspace. The endpoint is client-neutral. OpenCode is the example and the first client for tests. |
| Engine | The program that runs the model, for example `llama-server` of llama.cpp. |
| Session | One conversation in the client. The user sees it as one history. It has one or more tasks. |
| Task | One message that the user typed, with all the turns that answer it. An earlier task can influence a later one. |
| Turn | One run of the pipeline, from start to finish (owner, 2026-11-11). A turn has one or more requests of the client. One task has one or more turns. ATLAS builds the context for each request. Text from before this definition can say "turn" for one request. In a turn with one request, the two are equal. |
| Sub-turn | A tool call that ATLAS writes without the model. Release 4.0 has none: the check sub-turn is LATER (Part 3a, section 3a.5). |
| Work state | A block of the state table in each request packet: the request, each file that the task changed, and the last result of each command. It holds facts and no instruction. |
| Request | One `POST /v1/chat/completions` from the client. A turn has one or more requests. |
| Request packet | The prompt that ATLAS builds for one request, from the turn scope, the task scope and the session scope. Also named the compiled prompt. |
| Agent turn | A turn whose request offers tools. |
| Side call | A request that is not part of the main work, for example the request that makes a session title. |
| Transcript | The list of messages in one request. The client sends it complete on each turn. |
| Level | How much the endpoint does on a request: 0 pass-through, 1 generic, 2 profiled. |
| Client profile | A data file that tells the endpoint how one client names its tools and writes its tool results. |
| Model profile | A data file with the settings for one model. |
| Ledger | The rule-built record of the work: requests, tool calls, failures, file views, writes, obligations. Each entry has a task number and a request number. |
| Task card | A view of the ledger entries of one earlier task: its files, its commands with the last outcome, its final reply, its end state. A rule builds it. |
| State table | The rule-built table of the state of now: one row for each file, check command, open failure and plan. |
| File copy | The newest known text of a file: the newest complete copy, with each later edit applied. |
| Item | One entry of the transcript: a user message, or a tool call with its result. |
| Region | 20 lines of an item, at most. The rank selects regions, not items. |
| Cap | 8,096 tokens for the parts of the request packet that ATLAS builds (parts 2 to 8). Part 3b, section 3b.7. |
| Session index | The text index of all items of a session. It ranks regions for each turn. It needs no model, no database and no embeddings. |
| Engine profile | A data file with the facts of one engine: chat template, tool-call parser, sampling parameters, cache behavior, log-probabilities. |
| Claim run | A run whose result decides a gate or supports a public claim. It uses the product engine on a 16 GB card. |
| Direction run | A run that only tells which mechanism to build or delete. |
| Masking | Replacing an old tool result with one short line. |
| Compiled prompt | A prompt that the endpoint builds from the ledger, in a fixed order, in place of the full transcript. |
| Response gate | A check on the reply of the model before delivery. |
| Gate G0 to G4 | A decision point of the roadmap (Part 8, section 8.2). |
| Turn verifier | The part that gives, for an output of a turn, the probability that the output is correct and agrees with the overarching task. It drives the pipeline decisions of the turn, and it ends the turn (Part 3c). |
| Checked fact | A result that a run gives, for example the result of a test after the last change. It is not a statement of the model. |
| Self-check | The endpoint gives the main model one statement about an output and reads the probability of "yes" and of "no" for one token. The model writes no text. |
| Decision Index | The test suite of Artificial Analysis for decision models. The tests of the verifier follow it. |
| AUROC | The area under the receiver operating characteristic curve. 0.5 is chance. 1.0 is a perfect order. |
| GLiDE | A small ready decision model (`fastino/GLiDE-0.4B`). It was tested and is a weak candidate only. |
| Session store | The files where the endpoint keeps what the transcript cannot give. |
| Reference client | The 3.x agent loop and its terminal interface, on `dev` with security fixes only, from Gate G0 to the deletion series. Release 4.0 does not have it (decision D2). In release 4.0, the terminal interface is a plugin that uses the endpoint. |
| Interface | The terminal interface or an editor extension. Each one is an optional client of the endpoint (Part 2a). |
| Tier-1 pair | One client with one model that the release tests completely. For 4.0: OpenCode with the default model. |
| Proof run | The benchmark of Part 7 that release 4.0 needs. |
| Factory | The agent sessions and the board that build ATLAS. |
| BASE, GATED, LATER | Status of a mechanism. BASE needs only tests. GATED needs a passed experiment. LATER is not in 4.0 without a measurement. |

## 5. Decisions for the owner

Five decisions are direction. The section in the column "Where" gives the full context. The owner replied on 2026-11-11, and on 2026-11-17 for D2. No decision is open.

| # | Decision | State on 2026-11-11 | Where |
|---|---|---|---|
| D1 | Approve the test of the endpoint direction (Phase 0), with release 3.2.0 paused until its result. | **Approved.** Changed on 2026-11-26: release 3.2.0 ends when Gate G0 gives GO or NO DIFFERENCE. A STOP result goes to the owner. No result returns the project to the 3.x harness. The author applied this change from the owner's words of that day, and the owner can reverse it. | Part 8, section 8.1 |
| D2 | What happens to the 3.x agent loop, the terminal interface and the two editor extensions. | **Decided on 2026-11-17.** The 3.x agent loop is deleted, not frozen: one series, after the endpoint passes the acceptance of Phase 2. The `main` branch of release 4.0 holds no removed code. The terminal interface and the two editor extensions stay, as optional parts. The V3 pipeline stays in full. On the same day, the owner gave their new role: the terminal interface is a debug tool, and the extensions stay mainly as harnesses (Part 2a). An extension is a harness for ATLAS: it uses no other AI product. Each interface is a plugin: it is separate from the core, and nothing breaks when it is absent. The setup is the commands. The interface work is an auxiliary track, and it is not deprecated. | Part 6, section 6.3 |
| D3 | Where about 650 to 985 hours of GPU time for the full plan come from. | **Decided.** Rented cards with a hard limit of 150 US dollars. The dev server first: it costs nothing, and it runs each hour that it can. Rented cards take only the claim runs of Stage 4 that the dev server cannot do in 10 days. A GPU run only at a decision point. The hours are card hours: parallel 16 GB cards do each block. No datacenter card. At 0.12 dollars for each card hour, Gate G0 costs 0 dollars, and the full plan costs 32 to 50. With rented cards only, the numbers are 7 to 12 and 78 to 118. | Part 7, section 7.8 |
| D4 | The future of the Geometric Lens. | **Decided.** The verifier track is a required part of 4.0. The lens is sunset from release 4.0 after the control of 2026-11-11: free text features gave the same AUROC as the hidden states. The turn verifier is the checked facts, then the self-check of the main model (Part 3c). It is the core, and it gives a probability from 0 to 1. Another signal can enter only as an input, with a decision of the owner. | Part 4, section 4.1 |
| D5 | The smallest measured gain with which release 4.0 can claim "more capable". | **Decided.** A gain of 5 points or more with an interval above zero, and no task class that loses more than 10 points. This is the floor, not the target. | Part 7, section 7.12 |

**Points on the verifier, below a direction decision** (added on 2026-11-17, the second review).
The author gives a reading for each point. The factory works with that reading and does not wait. The owner can change a reading at any time.

1. **Settings from test items.** The rule "no training on benchmark runs" forbids a fit of model weights.
   Does it also forbid a setting, such as the deliver threshold, K or a budget, from public test items or from the development split?
   The author's reading: no. A setting is one number in the release configuration (Part 3c, section 3c.8, item 12; Part 7, section 7.4).
2. **Public runs of other task sets.** Are they "benchmark runs" in the sense of the rule? The author's reading: they can test a part. No part is trained on them (Part 3c, section 3c.9).
3. **The next-step table of Part 3b.** Its fit uses no run of a benchmark task. The Phase 0 sessions only test it (Part 3b, section 3b.7).
4. **Phase 1 before Gate G0.** Item 1.8 stays in Phase 1. Item 1.12 starts after Gate G0 gives GO or NO DIFFERENCE (Part 8, section 8.2).
5. **The rental account.** Decided by the owner on 2026-11-26: the account is Vast.ai, and an agent session requests each card itself (Part 8, section 8.6).
   The first rented hours are in Stage 4 (Part 7, section 7.8).

The approval of the complete plan is a step of its own. It starts the hand-over of section 6.

All other decisions in the plan are engineering decisions. The author made them and wrote the reason next to each one.
The owner can change any of them.

The factory does the plan to its end and does not wait for the owner (owner, 2026-11-26).
Part 8, section 8.9 has the rule for a point that the plan leaves open, and the short list of items that go to the owner.

## 6. What happens after approval, and what does not happen before it

Before approval: nothing changes. No board item stops. No issue is edited. No agent gets new instructions.

After approval, the hand-over has two parts (Part 8, section 8.6 has the steps).

Part 1, on approval. Each action can be undone:

1. The agents get an exception to the direction of today: Phase 0 and Phase 1 of this plan. Release 3.2.0 is paused, not ended.
2. The plan goes into the ATLAS repository through a factory pull request. No issue is closed.
3. Phase 0 (the hypothesis test) and Phase 1 (the remaining refactor) start in parallel.

Part 2, only after Gate G0 gives GO or NO DIFFERENCE. The factory does not wait for the owner:

4. The "ATLAS: product direction" instruction of the agents is replaced.
5. The milestone and the issues are sorted again. Release 3.2.0 ends. The editor extensions stay (decision D2).
6. The product build (Phase 2) starts.

## 7. How this plan was made

- Six research agents read the ATLAS repository (`dev` at commit `fca6942c`, 2026-11-10), 112 open issues, 31 open pull requests, and the literature. The reports are in `research/`.
- The author ran tests outside ATLAS on a Mac: a recording endpoint under a real OpenCode 2.2.7, a timeout test and a prototype of three mechanisms.
  A pilot with the real default model completed 1 of 16 runs before the Mac ran short of memory. Part 5, sections 5.2 and 5.3 have the results and the limits.
- The author simulated the two statistical tests of the plan. The scripts are in `research/scripts/`. Part 5, section 5.5 and Part 7, section 7.7 have the error rates.
- A fresh reviewer read the finished plan and searched for gaps. It found 36, two of them blockers. `research/07-gap-review.md` has its text. Part 9, section 9.3 has what changed for each finding.
  A second review read the corrected plan on 2026-11-17 (`research/13-second-review.md`). It found 6 blockers, 22 major findings, 22 minor findings and 15 open items.
  The author corrected the plan on the same day. The largest change: one deliver threshold on p drives the route, the selection and the end of a turn (Part 3c, sections 3c.3 and 3c.4). The evidence for the threshold is for one-step outputs only.
  No reviewer read that correction. The test of Part 3c, section 3c.10 ran on 2026-11-17: part 1 passed its three lines, and part 2 did not fail.
  The route by p gave 2.6 points more good outputs on one-step items. In the middle of a task, the order by p works, but the level of p is near 0. A test of the cause ran on the same 68 pairs: a statement that asks about a step moved the median score of the real steps from -9.34 to -0.72, but it missed its pass rule by 2 of 68 actions. A threshold of its own for a tool call is not the first option: at -13.0 it delivers 89 % of the bad tool calls of a first step, against 56 % at -6.97. Experiment Two ran on the 979 tool calls of a first step: the step statement sent 137 bad tool calls to more stages, and its rule was 163. So the step statement is only for a tool call after a tool result.
  Part 2a is of 2026-11-17. Two reviewers read it and the text that depends on it. The first gave 13 findings. The second gave 24 findings on the fixes and on the test of the cause of Part 3c. The author applied each finding. No reviewer read the last fixes. Experiment E4 (the API key of a client) ran for it.
- After the owner's reply of 2026-11-11, the author added Part 3a, the verifier track and the rented cards. The author ran one first look at the lens on stored data, on a CPU (Part 4, section 4.1).
  `research/08-gpu-rental-and-verifiers.md` has the sources for the prices and for the small decision models. No reviewer read these additions.
- After the owner's second reply of 2026-11-11, the author wrote Part 3b, wrote Part 3a again with five diagrams, and added the sub-turn, the session scripts and the experiments C1 and R1.
  The author ran test E3 on a CPU (two tasks in one session) and read the 3.x code for each function name in the diagrams. No reviewer read these additions.
- After the owner's third reply of 2026-11-11, the author searched the literature for a context method and wrote the method of Part 3b: three layers of recall with no model, no database and no embeddings.
  With the owner's permission, the author replayed the stored OpenCode sessions of the personal model on a CPU, read-only (`research/09-context-recall-replay.md`).
  The author changed the sub-turn to one trigger, moved the trial of a candidate to LATER, and wrote the lens verdict (Part 4, section 4.1) and the rule for a datacenter card (Part 7, section 7.8).
  No reviewer read these additions.
- After the owner's fourth reply of 2026-11-11, the author set a cap of 8,096 tokens for the request packet and replayed the method with it (98.0 % of the names, a fit).
  The author ran a control of the lens on a CPU and wrote the sunset of the lens. The work state took the place of the check sub-turn and of the evidence request.
  The plan no longer has a datacenter card, a second engine or experiment B1. Part 7, section 7.8 gives each stage in dollars and in wall time.
  `research/10-cap-and-controls.md` has each number. No reviewer read these additions.
- After the owner's fifth reply of 2026-11-11, the author measured the prompt cache in a replay: the packet that is built new in each request makes the engine evaluate about 4,800 tokens in a median turn, against 354 for the transcript (Part 3b, section 3b.7). The layout is OPEN.
  The lens is deleted with each connection, not moved (Part 6, section 6.11, with the pipeline of 3.x and of 4.0 and the proof of each connection).
  The dev server runs each block that it can (Part 7, section 7.8). The next-step hint was tested one time and stays LATER.
  The 15 pilot runs did not run: this session had no way to make a GPU booking. Since 2026-11-12 it can make them. The runs are the next step.
- After the owner's sixth reply of 2026-11-11, the V3 pipeline stays in release 4.0 with each stage (Part 4, section 4.3). Its input is a request of the client, and its output is a tool call of the client.
  The author ran the real V3 code on a CPU with a scripted model. The flow works, and the test found seven defects that the connection must close (`research/11-v3-turn-flow-test.md`).
  A mixed layout of the packet found 97.8 % of the names at about one quarter of the cache cost (Part 3b, section 3b.7). The next-step hint got a second test, and it is GATED.
  The dev server costs nothing and runs each hour that it can. Rented cards take only a part of the claim runs (Part 7, section 7.8). No reviewer read these additions.
- After two more owner replies of 2026-11-11, one turn is one pipeline run with one or more requests. ATLAS delivers the most probable answer: text, or a call of any tool.
  A failure at the client moves the turn to its next stage (Part 4, section 4.3). No reviewer read this addition.
- After the owner's reply of 2026-11-12, the turn verifier ends a turn, not a pass at the client. Part 3c is new. No reviewer read it, and no verifier ran.
- After the owner's second reply of 2026-11-12, the turn verifier is a ready model that cannot generate text. The plan has no training of a verifier, and no verifier is trained on benchmark runs. An independent test on the dev server comes first (Part 3c, section 3c.6).
- That test, step A, ran from 2026-11-12 to 2026-11-14 in three rounds, on stored runs. No small ready model passed.
  The self-check of the main model passed (the owner's idea of 2026-11-13): an AUROC of 0.707 on public agent runs, in 1.32 seconds. 12 other reads of the main model did not beat it.
  One checked test result as a gate before the self-check gave 0.971 on stored programs, against 0.850 for the self-check alone. So the verifier is now the checked facts first, and then the self-check.
  A third literature search for methods with no training is in `research/12-turn-verifier.md`, section 8. No reviewer read these additions. No verifier ran in a turn of ATLAS.
- Stage 1 of the pilot test of the verifier ran on 2026-11-14: 42 sessions of our own model in a real client, with a hidden check after each request.
  The self-check gave 0.815 at the ends of the turns and 0.832 at 584 client results. Only 4 of 62 ends were failed, so the test did not decide if the gate or the session facts help.
  22 of 84 turns had no answer of the model. That is a limit of the pilot settings (the speed, the output limit and the time limit). Part 3c, section 3c.7 and Part 5, section 5.3 have the results and the limits. No reviewer read them.
- Stage 1b of the pilot test ran on 2026-11-15: turns with no ready check, with larger limits. Its registered rules did not decide.
  36 of 48 tasks have a valid session, and only 4 of 31 ends were bad. The rules need 8 bad ends. The link from the client to the model server stopped 4 times.
  The model solved most of the tasks, so the pool of tasks cannot decide the question. Part 3c, section 3c.7 has the numbers and what follows.
  The label of the pilot test is weak: 2 hidden tests judged most final outputs. A second analysis with the full hidden tests has its design in section 3c.7.
  It does not run: on 2026-11-16 the owner decided that the tests of the verifier follow the Decision Index of Artificial Analysis, not LiveCodeBench.
  The results of stage 1 and stage 1b are measured but not confirmed, because their judge was weak. Stage 2 ran two public tests of the Decision Index on 2026-11-16. The self-check gives a number between 0 and 1. It told good outputs from bad outputs: AUROC 0.887 on When2Call and 0.957 on EvalSafe-O*NET (Part 3c, section 3c.7). No public test asks the question of a turn, so the evidence for a verdict on a turn is OPEN. Stage 2b ran the small decision model GLiDE-0.4B on the same items. On EvalSafe-O*NET, GLiDE was worse than the self-check (77.8 % against 88.8 % same answer). On When2Call with one probability for one output, GLiDE was worse with our statements (AUROC 0.758 against 0.891) and almost equal with a question that fits the test (stage 2c: 0.913 against 0.881). GLiDE depends much more on the wording than the self-check. GLiDE was better when it read 4 replies together and chose one (86.5 % against 76.0 %). The self-check stays the core of the turn verifier. GLiDE is a candidate that only a test on turns of our model can decide.

The GPU of the ATLAS dev server ran only the model reads of step A and stage 1 of the pilot test, each with a booking. Each GPU experiment in this plan needs a booking.
