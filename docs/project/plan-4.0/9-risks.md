# Part 9: Risks, the gap review, and what was not checked

Read [README.md](README.md) first. It defines the terms and the evidence labels.

---

## 9.1 The five ways in which release 4.0 can fail

This section assumes that 4.0 failed, and asks why. Each line has the earliest signal that the plan gives.

| # | The failure | The earliest signal | What the plan does then |
|---|---|---|---|
| 1 | The endpoint does not make the model deliver more. | Gate G0, after about 55 to 140 GPU hours and before any product code. Gate G0 is a screen: it can miss a true gain and it can pass a false one (RA8). | The owner's options of Part 8, section 8.3. |
| 2 | The endpoint helps in Phase 0 and not in the proof run. | The mechanism tests of Phase 3, then the first look of the proof run after 55 tasks. That look can stop the run only when a gain is no longer probable. | One return to Phase 3. Then no capability claim. |
| 3 | A client update breaks the sessions of users. | The nightly smoke test with the newest client. | Level 1 works without a profile. The profile is a data file. |
| 4 | The project keeps both products alive, and both stay half done. | A pull request that changes frozen code and is not a security fix. | The freeze rule. The deletion series at the end of Phase 2 (decision D2). |
| 5 | The GPU time does not come, and Phase 0 takes months. | The reply to decision D3. | No phase after Phase 1 starts without the booked time. |

## 9.2 The risk register

Probability and effect use three steps: low, medium, high. Each value is the author's estimate, [INFERENCE].

### RA. The hypothesis

| Id | Risk | Prob. | Effect | Control in the plan | What stays |
|---|---|---|---|---|---|
| RA1 | The endpoint gives no gain in delivered tasks. [LIT] No earlier project shows a gain from a proxy under an agent client. | Medium | High | Phase 0 before the build. Gate G0. The proof run. The options of Part 8, section 8.3. | The cost of Phase 0 and Phase 1. Phase 1 is useful in each case. |
| RA2 | The context is not the active limit. [RECORD] The context peak of run 16 was 15,406 tokens, about half of one slot window if the run used 4 slots (Part 1, section 1.6). | Medium | High | Falsifier F5. Level 1 works on the tool protocol, not on the context. The long stratum is defined by a full window. | The long-horizon gain can be small for tasks that fit the window. |
| RA3 | The transcript does not hold the facts that the useful gates need. [RECORD] Eleven kinds of fact are lost. | Medium | High | Release 4.0 ports only the three text gates, which need no transcript fact. The paper check of Part 6, section 6.6 decides if the other gates stay candidates. P0-1. | Most 3.x gates do not come back in 4.0. The plan accepts this. |
| RA4 | The client never runs the tests, and ATLAS cannot make it do so. | Medium | Medium | The work state (GATED, Part 3a, section 3a.5): each request packet shows which change has no command after it, and the model starts the check. The completion note tells the user what no command verified. The false-completion measure and the false-alarm measure. | ATLAS can state "not verified". It cannot verify. The model can read the line and not act. |
| RA5 | The compiled prompt harms short tasks. | Medium | Medium | Falsifier F2. A length threshold. The harm measure of the proof run. The user's level setting. | A small time cost on short tasks. |
| RA6 | The ledger loses a fact that the model needs. | Medium | High | Falsifier F3. User text is kept word for word. Masking as the base. A restore rule is LATER. | New task kinds can need new ledger fields. |
| RA7 | The plan element of the ledger harms the model. [LIT] A plan protocol decreased each small model. | Medium | Low | The plan element is not in arm C. It is one mechanism test of Phase 3, and it is deleted without a gain. | None. |
| RA8 | Phase 0 is small, so its result is wrong by chance. | Medium | Medium | One registered test with simulated error rates (Part 5, section 5.5). A result of NO DIFFERENCE goes to the owner. The proof run is the real test. | [MEASURED, simulation] With no true gain, GO comes in about 1 of 12 cases. With a true gain of 10 points, GO comes in about 4 of 10 cases. A false GO costs Phase 2 and Phase 3. A missed gain goes to the owner as NO DIFFERENCE, not as STOP. |
| RA9 | The gain belongs to one model and not to ATLAS. | Medium | Medium | The second model on 40 tasks, as description without a test. The release notes name the models. | The claim covers the tested models only. |
| RA10 | The request packet leaves out a fact of an earlier turn or task that the turn needs. The rank finds shared names and shared words, not a paraphrase. | Medium | High | Layer 1 is always in the packet: each user message word for word, the state table and the file copies. Layer 3 puts the facts of a missed name into the next packet. The model can read a file again through the client. [MEASURED] The first replay found 99 % of 450 names (a fit). The test replay of C1 runs on new sessions before any GPU run, and counts the needs with no name. | A need with no shared name or word is missed in 4.0. |
| RA11 | The relatedness signal acts against correct work on a new file. | Medium | Medium | Relatedness never refuses a call and never removes a candidate. It only ranks, and it counts drift events. The corrective line is GATED on experiment R1 and on a Phase 3 test. | None, if the line stays out without a gain. |
| RA12 | The model reads the work state and runs no check. Or it runs a check after each small edit. | Medium | Medium | The mechanism test of Phase 3 measures both: the share of tasks that end with a change that no command ran after, and the turns for each task. With no gain, the context changes. No rule is added. | Not tested with a model. |
| RA13 | The state table or a file copy shows a state that is no longer true. [MEASURED] In the replay, a shell command moved a file, and the first form of the method still showed the old copy. | Medium | High | A command that moves or deletes a file makes its copy void. A shell command that can change a file marks the copy stale. The model can read the file again through the client. [MEASURED] 34 of 38 edits matched the rebuilt copy. | A change of a file from outside the session is not seen until the next read. |
| RA14 | The context method is fitted to 5 sessions of one user, and one session gives 359 of the 450 names. | High | Medium | The 99 % is a fit, not a prediction. The test replay of C1 uses new sessions with no change of the method. The stop rule is two rounds. Step 2 of C1 measures delivered tasks, not names. | A session style that the owner does not have is not in the data. |

### RB. The clients

| Id | Risk | Prob. | Effect | Control in the plan | What stays |
|---|---|---|---|---|---|
| RB1 | A client update changes tool names, result formats or the prompt. [LIT] OpenCode renamed tools between two major versions. | High | Medium | Level 1 has no client knowledge. Profiles are data. The drift event. The nightly smoke test. | Level 2 is off for a client version until its profile is updated. |
| RB2 | The client's compaction and ATLAS's context work fight. | Medium | Medium | P0-7. The context limit in the printed configuration. The reconcile rules. | A session that the client compacts can lose Level 2. |
| RB3 | A client sends no session header. | High for tier 2 | Low | The fingerprint key. Level 1 needs no stored session. | Two sessions with the same start can share a record until they differ. |
| RB4 | The held answer: the user sees no answer text until the request is complete. Goose hides reasoning text. | Medium | Medium | The thinking of the model goes out live (Part 3, section 3.12). Live answer text is a later item. | A user of a client that hides reasoning text sees no progress. Such a user can set Level 0. |
| RB5 | A client repeats a slow request, and two calls run on one GPU. | Medium | Medium | The cancel on disconnect. The reconcile rule for a retry. | The repeated request does the prompt work again. The cache helps only if the slot still holds the session. |
| RB6 | The tier-1 client changes its direction or its interface. [LIT] In 12 months one client removed Chat Completions and two projects stopped. | Low | High | Level 1 is the base product. Tier-2 recordings. A new profile costs a data file and a test set. | A new proof run for a new tier-1 client. |
| RB7 | The setup of a user changes the request. [MEASURED] 15,251 of 23,239 system prompt characters were this user's skills list. | High | Low | A profile matches on the tool set and on marks in the prompt, not on the full prompt text. | Prompt size differs between users. The proof run uses the default setup. |
| RB8 | The client facts in this plan are wrong. Most come from reading source code, not from runs. | Medium | Medium | Each tier-2 client gets a recorded request in Phase 2 before the release names it. | Tier-2 statements stay [LIT, code reading] until then. |

### RC. The engine

| Id | Risk | Prob. | Effect | Control in the plan | What stays |
|---|---|---|---|---|---|
| RC1 | The compiled prompt loses the prompt cache, and each turn is slower. | Medium | Medium | P0-6. The stable text comes first. Falsifier F6. | A time cost on some turns. |
| RC2 | A new llama.cpp pin is worse than the pin of today. [LIT] Flags were removed, and one model family has an open cache defect. | Medium | Medium | E-1 with a decision rule. The image can stay at the pin of today without the patch. | An old pin gets no new model support. |
| RC3 | The engine accepts tool arguments that do not match the schema. [LIT] True for Gemma 4 today. | High | Low | The form gate at Level 1. | None. |
| RC4 | The research image and the release image move apart. | Medium | Low | The research image is not a release artifact. It is built only for an experiment. | The patch needs work when a research run needs a new pin. |

### RS. Security and privacy

| Id | Risk | Prob. | Effect | Control in the plan | What stays |
|---|---|---|---|---|---|
| RS1 | Text in a tool result changes what ATLAS does (prompt injection). | Medium | High | Rules read structure only. ATLAS composes no command. A repair changes only the failed call. | The model can still follow injected text. This is the same as with the bare engine. |
| RS2 | The session store holds the user's code and prompts. | High | Medium | The user's data directory. Owner-only permissions. Retention of 14 days. The existing log filters. | A local reader with the user's rights can read it. |
| RS3 | The endpoint is open to the network. | Low | High | It listens on `127.0.0.1` by default. Each request needs the API key, on each address (Part 2a, section 2a.5). | A user can set a weak key. |
| RS4 | ATLAS puts an action into the session that the user did not ask for. | Low | High | Changed on 2026-11-11 (the fourth reply): ATLAS writes no tool call in release 4.0. The model writes each call (Part 3a, section 3a.5). The check sub-turn and the trial of a candidate are LATER. The client keeps its permission questions. | None in release 4.0. |
| RS5 | The endpoint image has more rights than it needs. | Medium | Medium | The compose profile of the endpoint has no workspace bind. A CI job checks this. | None. |

### RP. The project

| Id | Risk | Prob. | Effect | Control in the plan | What stays |
|---|---|---|---|---|---|
| RP1 | Sunk cost: the loop and the lens stay "for later" and take time. | High | Medium | The freeze rule. The archive rules of Part 4. "On, or deleted" before the release. | After decision D2 of 2026-11-17, the loop is deleted at the end of Phase 2. Release 4.0 has no frozen code. |
| RP2 | Refactor work goes into code that then freezes. | Medium | Low | The row "Stop" of the pull request table in Part 8, section 8.5. The freeze line is the last proxy merge. | The work already done on #266 and #982 step 1. |
| RP3 | A workflow change renames a required check, and the merge queue stops. [RECORD] This occurred on 2026-11-10. | High | Medium | Each pull request that changes a workflow lists the check names. The branch rule changes in the same step. | None. |
| RP4 | The GPU time is not there. [RECORD] The ATLAS windows are one to two hours each night. | High | High | Decision D3: rented cards with a hard limit of 150 US dollars, and the rules for GPU use (Part 7, section 7.8). | The dev server still needs short bookings. If the mean price is above about 0.36 dollars for each hour, three optional items leave the plan (Part 7, section 7.8). |
| RP5 | The proof run shows no gain. | Medium | High | The options of Part 8, section 8.3. One return. | A release with no capability claim, or no release. |
| RP6 | The tasks fit ATLAS because their author knows ATLAS. | Medium | High | Two splits. An author outside the Level 2 work. A written task specification. One public set. | The new suite is ATLAS's own. The public set is the outside check. |
| RP7 | Outside contributors lose their work on frozen code. | Medium | Low | Ready fixes merge before the freeze line. Each contributor gets a comment before a close. | After decision D2 of 2026-11-17, the extensions stay. The factory decides on the open extension work with that decision. |
| RP8 | The agents of the factory mix the old and the new direction. | Medium | Medium | No change before approval. Then one replaced direction text, one plan in the repository, and gates in the text. | The first days after the hand-over need a check of the planned items. |
| RP9 | Two products in one repository double the CI time. | Medium | Low | Path filters. The reference-client suites run only on changes to frozen code. | The frozen suites can rot. A weekly run finds this. |
| RP10 | Release 4.0 grows: the Responses API, more tier-1 clients, live text. | Medium | Medium | The non-goals of Part 2. The table "After 4.0" of Part 8. | The owner can move an item into 4.0 with a direction decision. |
| RP11 | Users of 3.1.x lose a function at the upgrade. | Medium | Medium | The 3.1.x releases stay available (decision D2). The upgrade guide. Security fixes for 3.1.x. | The lens leaves the default install. |
| RP12 | This plan has errors. One author wrote it in one session from agent reports. | High | Medium | The gap review (section 9.3), and a second review on 2026-11-17 (`research/13-second-review.md`). The comment period of 7 days for the ADRs. Phase 2 records each client fact again. | See section 9.4. |
| RP13 | A rented card differs from the dev server, or it stops in a run. The host is another party. | High | Medium | The six controls of Part 7, section 7.8: paired arms on one card, a speed check, runs that can start again, no hidden tests and no secrets on the card. | Time numbers of rented cards need the time check on the dev server. |
| RP14 | No other signal adds to the self-check of the turn verifier. [MEASURED] In the first look, the probe was not above the code length, and a model of 0.8B with no training was below it. GLiDE-0.4B was a weak candidate (Part 3c, section 3c.7). | Medium | Medium | The self-check of the main model is the core of the turn verifier (Part 3c). Another signal enters only as an input, with a measured gain and a decision of the owner. The candidate step still has the fact checks and the agreement. | The candidate step then has a small expected gain, and can fail its own test. |
| RP15 | The work state or the candidate step makes turns longer and causes new failures. [RECORD] In block 1, guards of ATLAS caused most failure streaks. | Medium | High | Both are GATED, with harm measures. The work state is context only: it adds no turn and it blocks nothing. Hard limits of the candidate step: the counts of Part 3, section 3.9. "No difference" deletes the code. | None, if the Phase 3 rule is obeyed. |
| RP16 | Deleted on 2026-11-11. The plan rents no datacenter card (Part 7, section 7.8). | | | | |
| RP17 | The packet with the best recall uses the prompt cache badly, and each turn gets slower. [MEASURED] In the replay, the engine evaluates about 4,800 tokens in a median turn, against 354 for the transcript. | High | Medium | P0-6 measures each layout in seconds on the reference GPU, in the pilot booking. The mixed layout and the saved start (Part 3b, section 3b.7). The request record holds the reused tokens. | The layout that passes the time rule can have a recall below 98.0 %. |
| RP18 | The V3 stages stay, and a stage gives no gain or makes a turn too long. | High | Medium | A flag and a telemetry event for each stage. The count limit of Part 3, section 3.9 is the budget of V3. Experiment V1 gives the share of each stage. The owner decides on a stage with no gain. | [RECORD] In block 1, V3 used about one third of the model-server time with no valid gain. The repair of the stages is new work with no measured result. |
| RP19 | The turn verifier does not separate good outputs from bad outputs of our own model, or it does not keep its result on real sessions. [MEASURED] No small ready model passed step A. [MEASURED] On public Decision Index items, the self-check gave an AUROC of 0.859 to 0.887 (When2Call, 600 items) and 0.957 (EvalSafe). These items have one reply each, and the outputs are not those of our model. [MEASURED] On 42 sessions of our own model in a real client, it gave 0.815 at the ends of the turns (4 failed ends only). | High | High | The checked facts decide before the self-check (Part 3c, section 3c.2). The test of section 3c.10 measures the verifier on outputs of our own model before the build (Part 8, item 2.14). Step B measures it on set T3 (item 2.12). If it does not pass, the factory stops the verifier work and reports to the owner. The count limit of the stages and the stop rule limit the cost of a wrong p (section 3c.3). | [LIT] A critic that was trained only on benchmark runs gave 0.45 to 0.48 on real sessions. [LIT] Model judges with no training gave 0.65 or less on agent runs. [MEASURED] 12 other reads of the main model did not beat the self-check. The plan has no second design for the end of a turn. |
| RP20 | The engine of a user gives no token log-probabilities. The turn verifier is then off. | Low | Medium | Part 3, sections 3.15 and 3.16: the event `verifier_off`, candidate 1 with the response gates, the record "not verified". | That user gets Level 2 without the route by p. |
| RP21 | The self-check adds time to each request, makes the engine evaluate the session prompt again, or competes with the generation for the card. | Medium | Medium | P0-6 measures the evaluation time of the next request after a self-check, with one slot and with two slots (Part 5). The self-check has no time limit. The request record holds the time of each score. | A second slot uses memory of the card. P0-6 gives the number. |
| RP22 | A refusal, or a task that cannot be done, gets a low p. The request then goes through each stage. | Medium | Medium | The owner's direction of 2026-11-17: a model must almost never refuse, so the low p is wanted. The limits are 2 rounds of candidates for each request, 2 repairs and the stop rule (Part 3c, section 3c.3). The record says "not verified (p)". | A correct refusal costs the full time of a request. The Phase 3 arm gives the count. |
| RP23 | The deliver threshold is not confirmed. [MEASURED] On the code turns of stage 1, p was low for good outputs too. A threshold from public items with one reply possibly does not transfer. [MEASURED] On 2026-11-17 the threshold of one-step outputs (score -6.97) passed on one-step outputs, but the median score of a real middle step of a public run is -9.33, below that threshold (Part 3c, section 3c.10). Then the early exit does not fire, and each request pays for each stage (lesson L8). | High | High | The test of Part 3c, section 3c.10 sets the threshold on one half of the items and tests it on the other half. Step B repeats this on set T3. Experiment V1 gives the share of the early exit. The threshold is one number in the model profile. | OPEN for the owner: can the number be set on the development split (Part 3c, section 3c.8, item 12)? |
| RP24 | The statement of the self-check asks about a complete task. A good output in the middle of a long task can then get a low p. [MEASURED] On 2026-11-17, on 68 seeded pairs from public runs, the order by p was correct (AUROC 0.952 with the statement of the owner), but the median p of a real action was about 0.0001 (Part 3c, section 3c.10). The test of the cause, on the same day: a statement for a step gave 53 of 68 real actions above the threshold, and the rule was 55. Experiment Two ran: the step statement is only for a tool call after a tool result. Item 2.14 has experiment One first. | Medium | High | Part 2 of the test of section 3c.10 uses seeded outputs from the middle of a task, with the two candidate statements. Step B on set T3 has real ones. | The statement can change after these tests. |
| RP25 | The turn verifier gives a number and no reason. A low p with no failed check gives new candidates, not a directed repair. | Medium | Medium | A repair runs only when a gate, the sandbox or a checked fact gave an error (Part 3c, section 3c.3). The new candidates get the instruction to use a different approach. | Some requests use each stage and give no better output. |
| RP26 | Gate G0 does not test the turn verifier. A GO result says nothing about the part that drives the pipeline. | High | Medium | The test of section 3c.10 before item 2.14, step B (item 2.12) and the Phase 3 arm. Each has a stop rule with a report to the owner. | The test of the real goal, the pipeline with the verifier against the pipeline without it, needs the build. |
| RP27 | Files of `research/` hold text of the owner's personal sessions. The pull request of the plan can publish that text. | Medium | High | The author did the check on 2026-11-26 with `research/scripts/session_text_check.py`: no line of the plan repeats 6 words or more of a stored session, apart from quotations of the public ATLAS repository. A second check on 2026-11-30, before the pull request, gave the same result. Part 8, section 8.6, step 3: the files go in only in that state, and the factory adds no session text. | The check finds only word-for-word text. It does not find a shorter quotation or a description in other words. The owner can read `research/` before the pull request. |
| RP28 | Turns that read and then answer have no test set. [MEASURED] 61 % of the recorded tasks are text only. | High | Medium | Part 1 of the test of section 3c.10 and set T4 give a weak view. The record of each p in real use gives data after release 4.0. | Not closed in release 4.0 (Part 3c, section 3c.8, item 8). |
| RP29 | The interfaces grow into a second product. The terminal interface gets a full harness again, and the project builds a client. | Medium | Medium | The design of Part 2a: the test chat has 3 file tools in a temporary directory, no shell and no stored session. The endpoint builds with the folder `clients/` absent. More functions need the owner's review after release 4.0. | The two functions have no build yet. Their size is an estimate. |
| RP30 | `atlas connect --write` damages the configuration of a client. | Low | High | Part 2a, section 2a.6: print by default, write only after a "yes", a copy first, only the entry of ATLAS, no write to a file with comments or errors. | No test ran. The configuration form changes between client versions (experiment E4 used the form of OpenCode 2.2.7). |
| RP31 | The API key of the endpoint leaks: in a log, in a client configuration in a repository, or in a diagnostic file. | Medium | Medium | Part 2a, section 2a.5: the key is a second secret, in a file with mode 0600. The client configuration has a reference to the key, not the key, when the client can read a reference. `atlas serve` and `atlas connect` print the key only to a terminal. `atlas key --new` replaces it. | A user can copy the key into a file by hand. |
| RP32 | An interface is not ready at the release of the core. The harness core is new code. Research item X1 can fail for an editor, and that editor then needs a loop in its own language. The interface track is auxiliary, so it is possible that it gets no worker. | Medium | Medium | Part 2a, sections 2a.8 and 2a.10: the release of the core does not wait. Step 1 gives each extension a use without a harness. X1 has a stop rule of 2 days for each editor. Step T1 keeps the terminal interface in a state that builds and starts. A user of ATLAS 3.x keeps the interfaces of release 3.x. | After the deletion series, an interface with no completed item has no chat. The owner's direction "mainly harnesses" is possibly not complete at the release of 4.0. |
| RP33 | A request has no time limit (the owner, 2026-11-17). A request with a low p, or an engine that gives no token, takes very long. A client that sends `stream: false` cuts the request by its own limit and sends it again. | Medium | Medium | The limit of counts (Part 3, section 3.9). The live thinking, and the keepalive with the stage and the time (section 3.12). The request record holds the time of each stage. The user can stop the request in the client. | No number exists for the longest request on the reference card. Experiment V1 gives it. |

## 9.3 The gap review

A fresh reviewer with no part in the writing read the finished plan, the research reports and the ATLAS repository. Its task was to find gaps, not to confirm the plan.
It found 36: 2 blockers, 25 major and 9 minor. `research/07-gap-review.md` has the full text of each finding. It also lists 27 statements that it checked against the sources.

The author corrected the plan after the review. A second review ran on 2026-11-17 (`research/13-second-review.md`).

| # | Finding | State | What changed |
|---|---|---|---|
| 1 | Blocker. The rule of Gate G0 could give GO from noise: many measures, no registered test. | Corrected | Part 5, section 5.5: one registered test on three arms. The error rates are simulated and printed. |
| 2 | Blocker. Decision D3 named only the proof run. | Corrected | Part 7, section 7.8: one table with each GPU consumer, then about 540 to 810 hours. The total is now about 650 to 985 hours, after the session scripts and experiment C1 were added. Stages 1 to 3 run on the dev server. Rented cards start at stage 4 (Part 7, section 7.8). |
| 3 | The pass rule had no smallest gain and no limit for harm. | Corrected | Part 7, section 7.7, and the new decision D5 (section 7.12). |
| 4 | The hand-over closed issues and deleted code before the hypothesis test. | Corrected | Part 8, section 8.6: two parts. Part 1 can be undone. Part 2 waits for Gate G0. |
| 5 | Arm C tested three things at one time. K and the budget had no value. Arm D was too small. | Corrected | Part 5, section 5.4: three arms, K = 3, a budget of 16,384 tokens. Arm D is gone. |
| 6 | The line "12 % of the window" was wrong. The plan did not state the slots and the window. | Corrected. One part open. | Part 1, section 1.6. Two slots of 32,768 tokens in Part 3, section 3.15, Part 5 and Part 7. Open: the slot count of run 16. |
| 7 | No work item for the run harness and the grader. The task specification came after the tasks. | Corrected | Part 8, section 8.8: items 0.0 and 0.1. Part 5, section 5.1, rule 9. |
| 8 | The stop rule after step 6 could not be evaluated. Two extracted files had no caller. | Corrected | Part 6, section 6.6: the paper check. Step 5 is not in 4.0. Step 6 moves to Phase 3. |
| 9 | The strata of the confirmation split used run results of an arm. | Corrected | Part 7, sections 7.4 and 7.5: strata from the reference solution. Only the bare arm runs in the calibration. |
| 10 | The sequential design had no alpha plan. The size came from a formula for independent pairs. | Corrected | Part 7, section 7.7: analysis by task, 160 tasks, two looks for futility only, a random task order. |
| 11 | "Gain" in Phase 3 had no definition. | Corrected | Part 8, section 8.2: a registered measure and one test for each mechanism. |
| 12 | The stream rules and the failure table disagreed. | Corrected | Part 3, sections 3.9 and 3.16. |
| 13 | The reconcile table had holes: subagents, removed tool output, compaction, a model change. | Corrected | Part 3, section 3.4. |
| 14 | Level 0 had no rule for a context overflow. | Corrected | Part 3, section 3.7. A test in P0-7. |
| 15 | The apply gate could block a correct edit. | Corrected | Part 3, section 3.10: it never blocks. P0-1 measures its prediction. |
| 16 | P0-6 did not measure the masked prompt form. | Corrected | Part 5, P0-6: three forms. |
| 17 | The prototype had no acceptance check. Falsifiers F1 and F3 had no numbers. | Corrected | Part 5, P0-5. |
| 18 | The note of ATLAS changed the false-completion measure. | Corrected | The grader reads the reply before the note. A false-alarm measure is new (Part 7, section 7.6). |
| 19 | The proof run measures neither Level 1 alone nor a tier-2 client. | Open, as a stated limit | Part 7, section 7.10. Level 1 alone has arm B of Phase 0 and the Gate G2 check. The release notes state the limit. |
| 20 | Gate G1 and Gate G2 did not cover each work item. | Corrected | Part 8, section 8.2. |
| 21 | Part 6 and Part 8 disagreed on the steps of each phase. | Corrected | One step table with a phase column in Part 6, section 6.6. |
| 22 | The engine record of that draft (then named ADR 0015) was a second record for one decision. | Corrected | Part 8, section 8.7: it was a section of ADR 0013. On 2026-11-17 the owner ordered many records, so the engine has its own record again (ADR 0016). |
| 23 | Many work items had no output and no test. | Corrected | Part 8, section 8.8: each row has an output and a test. Item 4.1 stays large. |
| 24 | The body channel had no rule for the history and for a cut reply. | Corrected | Part 3, section 3.8. |
| 25 | The verification call had two statuses. | Corrected, then changed | It was LATER. It then became the check sub-turn, GATED. The owner's fourth reply of 2026-11-11 made it LATER again. The work state takes its place (Part 3a, section 3a.5). |
| 26 | The README pointed to the wrong place for the decisions. D4 had no options. | Corrected | README, section 5. Part 4, section 4.1. |
| 27 | No rule for private data in recorded requests. A compose port could be open. | Corrected | Part 3, section 3.14. |
| 28 | Two names of research files were wrong. | Corrected | Part 1, section 1.4. |
| 29 | Three files that name 3.2.0 were not in the list. | Corrected | Part 8, section 8.4. |
| 30 | 35 pull requests were open, not 31. #35 is an issue of the owner. | Corrected in part | Part 8, section 8.5. The 4 newer pull requests are not sorted. Part 2 of the hand-over runs the triage again. |
| 31 | The margins of P0-2 and P0-4 had no reason. "K" had two meanings. | Corrected | Part 5, P0-1, P0-2 and P0-4. |
| 32 | The restore rule had no design. | Corrected | It is LATER. |
| 33 | The model profile changed sampler settings without a measurement. | Corrected | ATLAS does not change the sampler settings in 4.0. |
| 34 | Two risk lines said more than the plan does. | Corrected | Section 9.1, row 2, and RB5. |
| 35 | Six items added work for no decision of 4.0. | Corrected | Arm D, the engine record of that draft (then named ADR 0015), step 5 and the 3.x run are gone. S1 is optional. The restore rule is LATER. |
| 36 | Two numbers of the lens record had wrong wording. | Corrected | Part 1, section 1.1. Part 5, experiment L2. |

## 9.4 What was not checked

**Not run.**

- No tier-2 client ran against an endpoint. Each tier-2 fact is from source code.
- No test replay ran on sessions that the context method did not see. The 99 % of the first replay is a fit to 5 sessions of one user. The 98.0 % of the capped replay is a fit to the same sessions.
- The replay tests names only. It cannot test recall on a miss, a need with no name, or the behavior of the model with the packet.
- No card was rented. The author did not check that 10 cards of 16 GB are free at the same time. Each price is [LIT] of November 2026.
- No test measured part 1 of the request packet: the system text and the tool definitions of the client. The cap of 8,096 tokens does not count it.
- The build time of a packet (median 12 ms) is from a Python prototype. No Go code built a capped packet.
- arXiv 2608.19652 could not be read. The plan uses no number from it.
- No client ran against a slow endpoint except OpenCode.
- The five diagrams of Part 3a were rendered in a browser without an error. The author looked at two parts of the page, not at each diagram in full. The wide diagrams need a sideways scroll.
- Experiments C1 and R1 did not run. The session scope, the selection rules and the relatedness signal are designs with no measurement.
- Test E3 used two text tasks with no tool call. No test recorded a session with tool calls in several tasks.
- Two reviewers read Part 2a, and the author applied the findings. Its commands, its debug view and its test chat are designs with no test. Only experiment E4 ran for it.
- No reviewer read the change for the plugin direction of the owner (Part 2a, section 2a.1, item 8).
- No reviewer read the changes of 2026-11-17 for the live thinking stream, the removal of each time limit, and the line from the task to each request.
- No test sent a continuous thinking stream of several candidates to a client.
- No reviewer checked each use of the word "turn". On 2026-11-18 the author corrected the uses that named one request (Part 3a, Part 3b, Part 3, Part 8 and the README).
- The author did not read the code of `atlas init`, `atlas onboard`, `atlas config` and `atlas doctor`. So the size of items 2.9 and 2.16 is an estimate.
- Research item X1 did not run. The harness core of the extensions is a design with no test.
- The verifier has no passed test for a step in the middle of a task. The test of the cause in Part 3c, section 3c.10 used 68 pairs from runs of other models, and its best arm missed the pass rule by 2 actions. Experiment Two showed that the step statement delivers more bad tool calls of a first step (277 of 414, against 233). The experiment with real good and bad steps of our own model needs the build.
- A second reviewer read the fixes for the 13 findings and the test of the cause of Part 3c. It gave 24 findings, and the author applied them. No reviewer read these last fixes or experiment Two.
- No model ran with the work state in its packet. That a model then starts the check is a design assumption.
- The function names of release 3.x in Diagram 2 came from a search of the code at commit `fca6942`. The code did not run.
- The first look at the lens and its control used one candidate for each task. No test of selection among several candidates ran. The lens is sunset without that test.
- The verifier pilot and stages 1, 1b, 2, 2b and 2c ran on the GPU or the CPU of the dev server (Part 3c, section 3c.7). No mechanism of the endpoint ran on the reference GPU. Each time and GPU-hour number for the endpoint and the proof run is an estimate.
- The pilot of Part 5, section 5.3 completed 1 of 16 runs, on a Mac. No mechanism of the endpoint ran with the real model. The turn verifier ran on turns of the real model on the dev server (Part 3c, section 3c.7).
- The error rates of Gate G0 and of the proof run are from simulations with assumed task difficulty, not from data.
- That two slots of 32,768 tokens fit on the 16 GB card with the default model. The 3.x configuration of 131,072 tokens in total suggests it. P0-6 measures it.
- No part of ATLAS ran. The numbers about ATLAS are from its records, its code and its issues.
- The prototype did not run on the task classes that matter most: long sessions with many files.

**Not read.**

- The diffs of the 31 sorted pull requests. The triage used their titles, file lists and check states. 4 newer pull requests are not sorted.
- The data sets of the lens on the model hub. The audit used the repository records.
- The source of Zoo Code, the project that continues Roo Code.
- Some cells of the engine table are marked "not checked" or "not found" in the report.

**Not confirmed.**

- That a small decision model fits in the memory of the 16 GB card beside the main model with two slots. P0-6 measures it.
- The rental prices. They are from price lists and comparison sites of November 2026, not from an order. No card was rented.
- That the outcome of a test command is readable from the result text of the client. P0-1 measures it.
- That the records of #261 hold the G(x) values (experiment L2 depended on it. L2 does not run.)
- Which runner serves the `ubuntu-24.04` label of the 32 workflows. The plan assumes the self-hosted runner.
- That a missing job rename caused the failing check `checks ran` on most open pull requests. It is a hypothesis from another session's record.
- That the Gemma 4 tool-call parser exists at the pin of today. [MEASURED] It works at build 8680. E-1 checks the pin of ATLAS.
- The slot count of run 16 (Part 1, section 1.6).
- The file counts of the editor extensions. The inventory and the repository listing disagree (73 and 49 test files against 119 tracked files).

**Not decided, because it is the owner's.**

- Decisions D1 to D5.
- The dates. The plan gives sizes and dependencies. The factory sets dates after Gate G0.
