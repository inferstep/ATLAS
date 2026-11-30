# Research report 07: the gap review of the plan

A fresh reviewer agent wrote this report on 2026-11-11. It is not edited. Part 9, section 9.3 gives the state of each finding.

```text
REVIEW OF THE ATLAS 4.0 PLAN (fresh reviewer, no file edited, nothing written to GitHub, nothing run on a remote server)

Plan folder: `docs/project/plan-4.0/` (README.md, 1-evidence.md, 2-product.md, 3-architecture.md, 4-research-items.md, 5-experiments.md, 6-code-ci-quality.md, 7-benchmark.md, 8-roadmap.md, 9-risks.md, research/). File names below are in that folder.
Clone used for checks: a read-only clone of the branch dev (HEAD fca6942c).
One throwaway script made the Gate G0 numbers. It is not kept. `scripts/g0sim2.py` is the later version.

Short verdict: the evidence part and the code inventory are sound. The two weak areas are the decision rules (Gate G0, Phase 3, the proof-run pass rule) and the GPU budget. Both can mislead the owner on decisions D1 and D3.

=====================================================================
FINDINGS (most severe first)
=====================================================================

G1. BLOCKER. 5-experiments.md, section 5.5 (Gate G0), with 9-risks.md RA8.
The gate rule cannot tell a gain from noise, and one path passes by construction. "Best arm" is the best of three ATLAS arms (B, C, D) after a repair round that reruns only ATLAS arms; arm A gets no rerun. The second GO path is "two or more turn-health measures are better by 30 % or more". Two of the five measures are "invalid tool calls that reach the client" and "repeated identical calls". The form gate and the loop gate of arm B decrease these by definition, so this path shows that the gates run, not that the model does better. No minimum count is given, and turns inside one run are not independent, so "thousands of turns" (RA8) is not the real sample size. My simulation of the rule as written (24 tasks, 3 strata of 8, 2 seeds, bare arm near 40 %, task difficulty shared between arms): with no true effect, GO by the "+5 runs" path occurs in about 29 % of cases and STOP in about 22 %. With a true gain of 10 points, STOP still occurs in about 7 %. The STOP cases come from "one stratum is 3 or more runs below arm A (of 16)", which is inside seed noise. "F5 is not the main result of the long stratum" has no rule that a second person could apply. The simulation uses my assumptions for the difficulty spread; the direction of the result does not depend on them.
Change: (a) register one primary arm before the run (arm C, or arm B) and treat the others as secondary. (b) Rerun arm A on the same tasks in the repair round, or rerun no arm. (c) Measure turn health on the raw model reply before the gates, or use only measures the gates cannot change (tool error results from the client, edits that did not apply, repeated file reads). Give a minimum count for each, and compare by task, not by turn. (d) Write the false-GO and false-STOP rates of the rule into the plan, from a simulation with the calibration variance. (e) Remove the per-stratum STOP condition or raise it to a level outside seed noise. (f) Define F5 as a count: for example, two labelers put 60 % or more of the failed long runs in group 2 of section 5.1. (g) The person or agent that labels failed runs does not see the arm.

G2. BLOCKER. README.md line 88 (D3), 7-benchmark.md 7.8, 5-experiments.md 5.8.
Decision D3 asks the owner for "about 120 to 190 hours" (README) or "120 to 180 hours" (7.8), and option A says "about 8 days". This is only the confirmation run. Not counted in the decision: Phase 0 (55 to 110 h), E-1 and S1 (8 h), the Gate G2 check of Level 1 (10 to 19 h), the Phase 3 on/off run for each of seven mechanisms (about 67 to 134 h at 48 runs for each switch position), the bare-arm calibration and strata sort of the confirmation split (about 48 to 90 h; 7.4 defines calibration only for the development split, but the 20 to 60 % target and the strata need bare-arm runs), block 2 (about 29 h), the public set, the second model (40 h), and the one permitted return to Phase 3 with a second proof run. My total is about 400 to 600 hours without the return. The base number, a median run of 12 minutes, is [INFERENCE]; a long-stratum task that fills a context window can take much longer.
Change: put one table in 7.8 with each GPU consumer of the whole plan and its hours, make D3 name the total and the largest single block, and correct README line 88 to match. State the number again after the calibration run gives the real median.

G3. MAJOR. 7-benchmark.md 7.7 (pass rule), 8-roadmap.md 8.4 item 2.
The release pass rule is "the interval of the primary difference is above zero". It has no minimum effect and no absolute bar. A gain of 2 points passes. Section 8.4 says the 3.2.0 promise moves to 4.0.0 "without a change of its content: fully capable and reliable", and the owner's direction forbids a narrowed scope. The plan does not say what "fully capable and reliable" means as a measured number, so the gate can pass on a result the owner would not call the promise. "The registered limit" for harm is also not given anywhere.
Change: add a product question for the owner: the smallest paired gain, and the harm limit, that count as the promise. Register both. Make the pass rule "the lower end of the interval is above the registered minimum".

G4. MAJOR. 8-roadmap.md 8.1, 8.4, 8.5, 8.6; 6-code-ci-quality.md 6.6.
Decision D1 option A is described as a low-cost test with refactor steps that "are useful in both directions", and 8.3 option B is "Return to the 3.x harness". But the hand-over does endpoint-specific actions before Gate G0: it closes the milestone v3.2.0, closes #1069 and #1046, closes reference-client issues as "not planned", deletes the extensions, moves the loop into a frozen package, replaces the direction text, and accepts ADR 0014, which supersedes ADR 0011 (item 1.11) before the lens experiments L1 and L2 report. A return to 3.x after STOP must undo each of these.
Change: split 8.6 into "before Gate G0" (reversible: version line, merges, harness, experiments, requests for comment) and "after Gate G0" (closes, freeze, deletion, ADR acceptance). Or state in D1 option A the list of actions that a return must undo.

G5. MAJOR. 5-experiments.md 5.4 (arms, P0-4, P0-5, P0-2).
P0-5 cannot answer its own question "which part of it". Arm C adds three things to arm B at once: the ledger, the compiled prompt and the short tool view. F1 ("arm C is not better than arm B") then removes the ledger and the compiled prompt when the cause can be the short tool view, which P0-2 tests only later (step 3). K and the budget for arms B, C and D are not defined: P0-4 sets them, and P0-4 "runs only if arm B or arm C passes P0-5". Arm D tests "the plan element", which no part defines, with 48 runs; "equal or better" (F4) will hold by chance about half the time. "Not better" (F1) and "more than the noise between seeds" (F2) have no number.
Change: run P0-2 before P0-5, or take the short tool view out of arm C. Fix K and the budget for P0-5 in the plan (one value, with the reason). Drop arm D from Phase 0 and leave the plan element out until a mechanism test in Phase 3. Give F1 to F4 a number.

G6. MAJOR. 1-evidence.md lines 31 and 155; 9-risks.md RA2; 7-benchmark.md 7.3 and 7.5; 3-architecture.md 3.15.
(a) The evidence line is wrong. "In block 1 the largest context was 12 % of the window, about 15,700 tokens (#162)" is not block 1. Issue #162 and research/06-issue-triage.md line 243 say: run 16, 28 sessions, worst case 15,406 tokens, against a configured 131,072. (b) 131,072 is the total over all slots (`.env.example`: "TOTAL across all parallel slots"; default 4 slots in `services/inference/entrypoint-v3.1.sh:22`). If run 16 used 4 slots, the peak was about 47 % of a 32,768 slot, not 12 %. I did not check the slot count of run 16. (c) The plan never states the slot count and the window for one slot in 4.0, for arm A or for arm B. The strata depend on it: OpenCode compacts a 32,768 window at about 16,768 tokens (research/03b-client-behavior-group1.md), and the measured first request already has about 37,000 characters before the first user word. At that window, almost each task of 15 turns is "long" and the "medium" stratum can be empty. At 131,072, a "long" task needs more than 100,000 tokens and the 12-minute median does not hold.
Change: correct the two evidence lines and RA2. Add one line to 3.15 and 7.3 with the slot count and the window for one slot in each arm. Derive the strata limits and the run time from that number.

G7. MAJOR. 8-roadmap.md 8.8 items 0.1, 0.2, 1.12, 3.3; 8.2 Phase 1 work 5; 5-experiments.md 5.1 rule 8.
Phase 0 needs a run harness (OpenCode without a user, in a container with no network, a hidden-test grader, both arms) and a task specification. No work item names the harness; 0.1 hides it in "It runs the development split with one command". The evaluation scripts with the endpoint arm are item 3.3 (Phase 3), but Gate G2 and item 2.5 (Phase 2) need the same comparison. The task specification is item 1.12 (Phase 1, size L, "author outside Level 2 work"), but item 0.2 needs it in the first booking of Phase 0. Phase 1 work 5 also lists "the development split", which is item 0.2 of Phase 0. Rule 8 of 5.1 puts each script in the repository, while Phase 0 says the prototype "is never merged".
Change: add item 0.0 "the run harness and the grader" as merged, reviewed code (the measurement tool is not throwaway), with a self-test: the reference solution passes and the empty workspace fails for each task. Move the task specification to an item before 0.2. Make 3.3 an extension of 0.0.

G8. MAJOR. 6-code-ci-quality.md 6.6 (stop rule after step 6); 8-roadmap.md Gate G1 and 8.3.
The stop rule cannot be evaluated when it is due. It says "run the moved gates on recorded transcripts", but the code that makes facts from a transcript (`transcript`, `toolmap`) is step 7 and item 3.1. "Most" has no number. The rule tests the ported text gates, which 3.10 leaves for the last place of Phase 3. Section 8.3 gives the rule no stopping effect ("The endpoint continues"). Steps 5 and 6 (and `lens_identity.go` and `candidate_contract_gate.go` in step 4, against 6.4 "the endpoint has no caller for them") thus refactor code that has no 4.0 consumer before Gate G0.
Change: replace the rule with a paper check that needs no new code: for each PARTIAL and TRANSCRIPT row of research/05-code-inventory.md section 3, name the transcript field that gives each input, from the P0-1 captures. Give the number (for example: fewer than half). Move steps 5 and 6 behind Gate G0 and behind this check. Remove the two files from step 4 or name their caller.

G9. MAJOR. 7-benchmark.md 7.4 and 7.5.
The confirmation split cannot be built as written. Calibration is defined only for the development split, but the "20 to 60 %" target and the strata (defined by what the bare arm does) need bare-arm runs on the confirmation tasks. "No ATLAS run touches it" is kept, but the bare arm then runs twice on these tasks and the first run selects them (regression to the mean in arm A). "A task that no arm can pass" uses ATLAS arms to select tasks. Removal of tasks that the bare arm always passes removes the cases where harm can show. The strata are properties of a run, not of a task, and are not exclusive (15 turns and a compaction). "3 of 3 seeds" does not fit the 2-seed calibration of 5.5.
Change: define the strata by task properties from the task specification (files, obligations, expected size), and check them with the calibration. Use only the bare arm for selection. Use calibration seeds that differ from the proof seeds. Keep the easy tasks as a registered harm group with its own limit.

G10. MAJOR. 7-benchmark.md 7.7, 7.8 option C, 7.9.
The sequential design works against the long-horizon claim. At the first look (40 tasks) each stratum has about 13 tasks, so a stop for "clear gain" ends the run before the long stratum can show anything, but 7.5 needs three measured facts in that stratum. The plan gives no alpha spending rule, no task order rule for the looks, and no rule for which tasks are in look 1. The size text itself says 235 pairs are needed and that seeds are not independent, then plans 120 tasks. The second model on 40 tasks cannot show a 10-point difference. The third pass condition compares two false-completion rates as points, with no interval.
Change: register a group-sequential boundary (for example O'Brien-Fleming), a random task order fixed by the registration, and a rule that no early stop for gain occurs before the long stratum has its registered minimum. Either raise the task count or state the smallest difference that 120 tasks can detect. Report the second model as descriptive only.

G11. MAJOR. 8-roadmap.md 8.2 Phase 3 rule and Gate G3; 4-research-items.md 4.5 item 4.
"Gain, no difference, or harm" has no definition, and each result comes from 48 runs for each switch position. A mechanism with a real small gain is deleted at once (rule 4), and a mechanism with no gain is kept by chance. The proof run then meets a configuration selected on noise. Section 4.5 item 4 demands "a measured gain on delivered tasks, not on a proxy number", but Gate G0 accepts turn health, and the completion note cannot change delivery at all. The development split is used for calibration, P0-2 to P0-5, Gate G2 and seven or more Phase 3 decisions.
Change: for each mechanism, register its primary measure and its threshold before the run (delivery for context mechanisms, false completion for the note, invalid calls before the gate for the form gate). Say against which configuration each mechanism is compared (the cumulative one). Add fresh development tasks for Phase 3, or state the reuse as a known bias.

G12. MAJOR. 3-architecture.md 3.3, 3.9, 3.12, 3.16.
The stream rules contradict the failure table. 3.12 sends the response headers at once; 3.16 answers a dead engine with "HTTP 502". After the headers, a 502 is not possible. The keepalive is a `reasoning_content` chunk, which does not exist for `stream: false` (rule 9 of 3.12), so clients with a short limit get no keepalive. The turn deadline of 240 seconds "stays below the shortest known client limit for the response headers", but the headers are already sent, so this reason is void. No rule says what occurs when the first generation alone takes more than 240 seconds; a cut there breaks Goal 2.4.2 ("ATLAS never makes a request fail that the bare engine could answer"). 3.3 goes from an error straight to Level 0, while 3.2 names a step from Level 2 to Level 1 first.
Change: define the error form inside an open stream (an error event and `finish_reason`), and a test for it. For `stream: false`, state the maximum hold time for each client and run at Level 0 above it. Make the deadline limit only the repair work, never the first generation. Make the level-down order one rule in one place.

G13. MAJOR. 3-architecture.md 3.4 and 3.5.
The reconcile table has holes. (a) No row for a transcript that equals a stored path that has a stored reply (user "regenerate", or a retry after a lost reply). (b) No row for two requests of one session at the same time (parallel subagents, the title call, a retry while the first call still runs); no lock or queue rule when sessions are more than slots. (c) The row "same session key but a different first user message" also matches a fork or an edit of the first message, which the row above treats in another way. (d) The profile does not name which of the three measured headers is the key. research/03b says the `x-session-affinity` value is "the parent session id, else the fork source id, else the session id" and that subagents share the parent's id. With that header a subagent looks like a compaction and gets the parent's ledger. The parent header that 3.5 uses is [LIT, code reading], not measured. (e) No canonical form for the hash: the client can send back the assistant message in another form than ATLAS stored (reasoning removed, status lines, argument order). (f) No rule for a change of the `model` field inside a session. (g) "Derived facts come from the incoming path only" means that a client that trims old tool results removes ledger facts; inventory section 2.4 items 5 and 9 name this loss.
Change: add the missing rows, name the key header (`x-opencode-session` or `x-session-id`) after a recorded subagent and fork session, define the canonical hash input, and add a rule "one request for each session at a time, others wait or run at Level 0".

G14. MAJOR. 3-architecture.md 3.2, 3.7 (overflow), 3.16.
Level 0 is "forwards the request body without change" and is the place the endpoint goes after an internal error of Level 1. But the overflow rule says that at Level 0 "the endpoint uses masking", which is Level 1 code. No rule covers a chat turn with no tool results, one very large tool result inside the last K, or how the endpoint knows the token count before the call. The risk grows because the ATLAS guide sets a larger context limit in the client so that the client does not compact.
Change: make the Level 0 overflow rule independent of Level 1 code. The simplest form: return the engine's context error in the OpenAI form. OpenCode then compacts and retries one time (research/03b). Test this in P0-7. Keep masking for Level 1 only, with a rule for one result that is larger than the budget (cut the middle, keep head and tail, mark the cut).

G15. MAJOR. 3-architecture.md 3.10 (apply gate) and 3.6 (ledger).
The apply gate needs the current content of a file, and a transcript does not give that reliably. A formatter, a user edit, a shell command, a truncated or line-numbered read result, or fuzzy matching in the client's edit tool each make the transcript copy differ from the disk. The gate then blocks an edit that would apply, or passes one that fails. I verified fuzzy edit matching for Zed in research/03c; I did not check OpenCode's edit tool. P0-1 tests the parsers for path and success only, not the content fidelity.
Change: add a P0-1 measure: on the arm A captures, predict "applies or not" for each edit from the transcript and compare with the client's real result. Build the gate only above a registered agreement (for example 98 %), and make it advise the repair, never block.

G16. MAJOR. 5-experiments.md P0-6; 9-risks.md RC1.
P0-6 compares "the growing transcript" with "the compiled prompt". It omits masking, which is the BASE mechanism of Level 1: a window of the last K results that moves each turn rewrites old text and invalidates the prompt cache from that point. The decision rule ("must not take more prompt-evaluation time ... at the median") will almost surely fail against an append-only transcript, which has near-full cache reuse, and the rule has no consequence after the one permitted layout change. The right comparison is total turn time, because a shorter prompt can pay for a lost cache.
Change: add the masking form to the replay (and a form that masks in blocks, not each turn). Compare total wall time for each turn. State what happens when the second replay fails (for example: mask only at block limits; compiled prompt only above a length threshold).

G17. MAJOR. 8-roadmap.md 8.2 Phase 0 rules; 5-experiments.md 5.5 repair round, F1, F3.
The prototype "has no quality standard except that its measurements are correct", and no step checks that. The prototype is a 335-line script with one known defect (5.4, P0-3). F1 removes the ledger and the compiled prompt from the product, and "there is no second repair round". One prototype defect that the single round does not find thus ends the main mechanism of Level 2. F3 says "find the missing field before any other work" with no stop rule, against rule 4 of 5.1.
Change: before P0-5, run a prototype acceptance check: replay 20 recorded sessions through each arm and compare the compiled prompt with a hand-made expected prompt. A second person reviews the ledger parser. Let F1 lead to "not built in 4.0, tested again as a Phase 3 mechanism" instead of a final removal. Give F3 a limit of one fix and one rerun.

G18. MAJOR. 3-architecture.md 3.11; 7-benchmark.md 7.6 and 7.7.
The false-completion measure is "the share where the final reply claims that the work is complete". The completion note adds "not verified" text to that same final reply, so arm B improves on this measure by the text ATLAS wrote, with no change in what the model did. There is no measure for a false alarm (a note that says "not verified" on a delivered task). The note depends on a rule that reads shell output, which P0-1 does not test.
Change: grade false completion on the model's reply before the note. Add the false-alarm rate on delivered tasks as a registered measure with a limit. Add the "test command and its result" parser to P0-1.

G19. MAJOR. 2-product.md 2.6 and 2.7; 6-code-ci-quality.md 6.9; 7-benchmark.md 7.3.
The proof run measures Level 2 with OpenCode only. The release also ships Level 1 for the tier-2 clients, the user's level setting, and the fall-back after a drift event. No experiment after Phase 0 arm B measures Level 1 alone, and no client other than OpenCode runs a task. Anti-goal 2.6.1 ("a task class where ATLAS is worse than the bare engine, and the user cannot see it") cannot be checked for these paths.
Change: add a registered third arm on a subset (Level 1 only, about 40 tasks), and one recorded conformance session plus a small task run for each tier-2 client that the release notes name. Or state in the release notes that only Level 2 with OpenCode is measured.

G20. MAJOR. 8-roadmap.md 8.2 (Gates G1 and G2) and 8.4 direction text.
Gate G1 does not cover all Phase 1 work: the code-health limits (item 1.10), the ADRs (1.11) and the task specification (1.12) are not in the gate, so the gate can pass with them open. Gate G2 line 5, "Level 1 is not worse than the bare engine", has no rule (runs, seeds, margin). The new direction text says "Do not start the work of a phase before the gate of the phase before it passes", but Phase 0 and Phase 1 run in parallel and item 1.12 ends at Gate G3. The G0 row says "GO: Phase 2 starts" and does not say that G1 is also needed. Step 7 of 6.6 depends on "Phase 0 gate" only.
Change: add the three items to G1 (or move them to the phase where they end). Give G2 line 5 the same non-inferiority rule as the corrected G0. State "Phase 2 needs G0 and G1" in one sentence and repeat it in the direction text.

G21. MAJOR. 6-code-ci-quality.md 6.6 against 8-roadmap.md 8.2 and 8.8.
The step map does not agree. 6.6 says "Steps 7 to 11 are the product build" and then lists a step 12. Step 11 holds the evaluation scripts and also `atlas doctor`, the install and the documents; Phase 3 takes "Step 10 and step 11", but item 2.9 (Phase 2) does the install and `atlas doctor` and Gate G2 needs the evaluation. 8.6 step 7 stops builds for "#982 step 2", while 8.5 and item 1.6 keep a narrowed #982 step 2. The inventory (research/05-code-inventory.md section 6.2) uses another step numbering (0 to 11), so a reader of both gets two meanings for "step 10" and "step 11".
Change: split step 11 into "evaluation scripts" and "install and documents", give each one phase, correct "7 to 11" to "7 to 12", and add one line that the plan's numbering replaces the inventory's.

G22. MAJOR. 8-roadmap.md 8.6 step 4, 8.2 Phase 1 work 6, 8.7, item 1.11; 6-code-ci-quality.md 6.9 line 20.
The plan has two ADRs in four places (0013 and 0014) and three in two places (8.7 and item 1.11 add ADR 0015). The ADR process needs a request for comment and 7 days. ADR 0015 has no request for comment in the hand-over, so item 1.11 ("Accepted") cannot close by the process.
Change: either add the third request for comment to 8.6 step 4 and to 6.9, or fold the engine contract into ADR 0013 and remove ADR 0015. I recommend the second.

G23. MAJOR. 8-roadmap.md 8.8. Items that are too vague to build or verify:
- 0.1: no list of switches, no statement of what each arm sends, harness hidden inside it. "Runs with one command" does not show that the arms are correct.
- 0.2: "The bare arm passes 20 to 60 %" can be met by a set with no long task; no count for each stratum, no grader check.
- 0.3: seven experiments and the report in one item of size M; "the rule gives one of its three results" is true for any data.
- 1.3 to 1.7: "Done when: Step N of Part 6" is a pointer, and the steps in 6.6 have no acceptance test (step 4 does not say which package gets the files; step 5 does not name the fields of the facts structure).
- 1.1: "No file names 3.2.0 as a future release" needs a search rule; the text "before 3.2.0" stays valid in some files.
- 1.10: "The exception lists for kept code are empty" does not name the lists or the kept services.
- 1.12: no task count, no rule for "outside Level 2 work" when the workers are agents with shared memory, no reviewer.
- 2.5: no rule for "not worse" (see G20).
- 2.10: "opens an issue on a difference" does not define the compared fields.
- 3.2: one row for all GATED mechanisms; the list, the order and each measure are missing (see G11).
- 4.1: "line by line" with no owner for each line; 4.2: "3 days with no blocking defect" does not say who uses the endpoint, with which load, or what "blocking" is.
Change: for each of these, write the inputs, the output files and one test that a second agent can run. Divide 0.3 and 3.2 into one item for each experiment or mechanism now, not later.

G24. MAJOR. 3-architecture.md 3.8 and 3.9; 5-experiments.md P0-3 and P0-2.
Two mechanisms change what the model writes but not what the history shows. With the plain-text body channel, the model writes a file as fenced text, ATLAS sends a `write` tool call, and the next request from the client shows that call as JSON. The model then sees history that contradicts its instruction, unless ATLAS rewrites the history each turn (a cache cost that P0-6 does not measure). A hidden tool can already be in the history as a call. A repair of a reply that the length limit cut runs under the same token limit and is cut again.
Change: state for each of the two mechanisms how old calls appear in the compiled prompt, and add that form to P0-6. Add a rule: a length cut is not repaired by a repeat; it goes to the body channel or to the client as it is.

G25. MAJOR. 3-architecture.md 3.11 and 3.14; 8-roadmap.md "After 4.0"; 9-risks.md RS1 and RS4.
The verification call has two statuses. 3.11 marks it "GATED, after the note" (a 4.0 Phase 3 candidate) and RS4 treats it as in the product. The table "After 4.0" lists "The verification call and composed tool calls" for 4.1. 3.14 and RS1 say "ATLAS never composes a command", but the call puts a shell command into the session that the model did not ask for on that turn.
Change: give it one status. I recommend LATER (4.1): it is the only mechanism that acts for the user, and it has no experiment id in Part 5.

G26. MAJOR. README.md line 82; 8-roadmap.md 8.6 step 1.
The README says "Part 8 gives the full context for each" decision. Only D1 is in Part 8. D2 is in Part 6 (6.3), D3 in Part 7 (7.8), D4 in Part 4 (4.1), and D4 has no options table in the six-part order the owner asked for. 8.6 step 1 needs all four replies before any work, so D2 and D4 block Phase 0 though Phase 0 does not depend on them.
Change: give each of the four decisions the same block (decision sentence, item, finding, options, recommendation, next action) in one place, and let the hand-over start on D1 and D3 alone.

G27. MAJOR. 8-roadmap.md 8.2 Phase 0 rules; 7-benchmark.md 7.11; 3-architecture.md 3.14.
Recorded client requests go into the repository ("Its captures become the first recorded test data of Phase 2") and the proof run publishes "each transcript". The measured request holds 15,251 characters of the user's own skills list, and a request can hold paths, tokens and code. The plan has no scrub rule for these files. Also: "listens on 127.0.0.1" does not hold inside a container, where the port is published by compose; and the turn records and the event route have no stated key rule.
Change: record only with a clean default client configuration in a container, add a scrub step and a CI check for the fixture folder, and state the bind address of the compose port (`127.0.0.1:port:port`).

G28. MINOR. 1-evidence.md line 120. It cites `research/partB-group1.md` and `research/partB-group2.md`. The files are `research/03b-client-behavior-group1.md` and `research/03c-client-behavior-group2.md`. Change: correct the two names.

G29. MINOR. 8-roadmap.md 8.4 (files that name 3.2.0). The list omits `services/inference/Dockerfile.rocm:147`, `Dockerfile.v31:174` and `Dockerfile.vulkan:183` (comment "A compose file from before 3.2.0"). Change: add them, with the rule for text that names 3.2.0 as a past boundary.

G30. MINOR. 8-roadmap.md 8.5; 9-risks.md 9.4. "Pull requests (31 open)": GitHub has 35 open today (2026-11-11), so four have no class. "#35" is an open issue by the repository owner ("JetBrains plugin ..."), not a pull request of an outside contributor. Change: run the triage again at the hand-over (8.6 step 5 covers issues only; add pull requests) and name the contributor.

G31. MINOR. 5-experiments.md P0-1, P0-2, P0-4. P0-2: "do not decrease by more than 1 run of 24" is inside seed noise. P0-4: the grid K = 2, 3, 5 does not include the values that the cited research uses (10 and more), and "not higher than in the largest cell" picks the smallest cell by noise. P0-1: the 200 results come from arm A only, so results after masking or a repair are not in the sample. "K" means tool results in 3.7, steps in P0-4 and turns in other places. Change: one definition of K; add K = 10; use a margin with a number; take 50 of the 200 results from arm B runs.

G32. MINOR. 3-architecture.md 3.7 (restore rule); 9-risks.md RA6. The restore rule is a control for RA6 but has no status, no experiment and no work item. Change: mark it LATER, or add it to item 3.2 with a measure.

G33. MINOR. 3-architecture.md 3.8 (model profile) against 7-benchmark.md 7.3. A model profile can set sampler and thinking settings; the proof run says both arms use the same sampler settings. Change: say which wins. If ATLAS sets them, register it as part of arm B.

G34. MINOR. 9-risks.md 9.1 row 2 and RB5. "The earliest signal" for "helps in Phase 0 and not in the proof run" is the first look of the proof run, which is the latest point. Gate G2 and the Phase 3 runs can give it earlier if they have rules (G11, G20). RB5 says a repeated request has "a warm cache", but a cancel on disconnect and a second slot do not ensure that. Change: correct the two cells.

G35. MINOR (not needed). Items that add work and risk for no decision of 4.0: arm D (G5); S1 (the 4.0 decision "does not wait for S1", the vector is off); ADR 0015 (G22); steps 5 and 6 before a consumer exists (G8); the restore rule (G32); the context-only run of 3.x in the proof appendix (7.3). Change: remove them or move them to "After 4.0".

G36. MINOR. 1-evidence.md line 36 and 5-experiments.md L1. "A/B on 28 tasks" is 14 tasks with 2 runs for each arm (20 of 28 and 23 of 28 are runs). "287 of 314 samples" joins two counts from the audit (C(x) and G(x)). Change: correct the wording.

Sound areas (one line each):
- The evidence labels ([RECORD], [MEASURED], [LIT], [INFERENCE], OPEN) are used with care, and section 9.4 is honest.
- The arithmetic of the three sorts is correct: 112 issues, 32 milestone items, 31 pull requests.
- The lens and V3 treatment (Part 4) is bounded and has decision rules; L1 and L2 are cheap and well formed.
- The proof-run basics (paired arms, hidden tests, registration, bootstrap by task, grader check against a reference solution) are correct.
- ADR numbers 0013 to 0015 are free; the workflow names of Part 6 exist.

=====================================================================
FACTUAL CLAIMS THAT I SPOT-CHECKED (27)
=====================================================================
1. Clone HEAD and date (fca6942c, 2026-11-10, dev): correct.
2. `README.md:146` "ATLAS has no current benchmark result": correct.
3. `docs/reference/CANDIDATE_POLICY.md:293` "degeneracy veto, not a correctness predictor": correct.
4. 32 workflows, 4,170 lines: correct.
5. Proxy: 112 non-test Go files, 50,013 lines, 84 in the root and 28 in 11 internal packages: correct.
6. Proxy tests "160 files, 72,492 lines": partly correct. 151 `_test.go` files; 160 with fixtures.
7. ADR 0011 exists and 0012 is the newest: correct.
8. `server_agent.go:45` (handleAgent) and `loop.go:778` (runAgentLoop): correct.
9. llama.cpp pin 2e97c5f9 in three Dockerfiles, and the patch `expose-hidden-states.patch`: correct. Date of the pin: could not check.
10. Files of steps 2 and 4 of Part 6 exist (`candidate_feasibility.go`, `task_tier.go`, `lens_identity.go`, `server_events.go`, `evidence_staging_contract.go`, `candidate_contract_gate.go`): correct.
11. Files that name 3.2.0 and their line numbers (8.4): correct, with three omissions (G29).
12. `clients/extensions` (jetbrains, vscode) and its two workflows: exist. "73 files out": could not confirm; git tracks 119 files there.
13. "296 files moved" (#1052): correct (GitHub reports 296 changed files).
14. Open issues 112: correct (GitHub, today).
15. Milestone v3.2.0 has 32 open items: correct (61 closed).
16. Open pull requests 31: wrong today. The value is 35.
17. Pull request states of 8.5 (#1052, #1069, #1046, #1068, #1074, #1073, #1040, #126 draft, #357, #1065, #1064, #1059, #1001): all open as stated. #35 is an issue, not a pull request.
18. "12 % of the window, about 15,700 tokens, block 1 (#162)": wrong. Run 16, 28 sessions, worst case 15,406 tokens of 131,072 total (G6).
19. Lens A/B: 20 of 28 against 23 of 28, Fisher p = 0.53: correct (I recalculated 0.528).
20. V3 numbers (21 of 36, 9 of 12, and the others of 4.2 and 4.3): correct against research/04.
21. Lens defect numbers (287, 314, 14 of 90): correct against research/04, with the wording note of G36.
22. Inventory: eleven lost facts (section 2.4), 34 % loop-only code, check table rows: correct against research/05. Exit phase "22 gates": 22 rows, of which 21 are gates and 1 prepares data.
23. OpenCode limits (300 s header timeout, three retries, compaction trigger, one retry after a too-long error): correct against research/03b (source reading, not a run).
24. "About 235 pairs for 10 points, 80 % power, 30 % discordant": correct (recalculated).
25. `ATLAS_CTX_SIZE=131072` as a total over slots, default 4 slots: correct in `.env.example` and `services/inference/entrypoint-v3.1.sh:22`.
26. README D3 "120 to 190 hours" against 7.8 "120 to 180 hours": inconsistent inside the plan.
27. [MEASURED] values of this session (23,239 and 14,042 characters, 603 seconds, 1,698 characters, 335 lines): could not check. The scripts and records are not in the plan folder.

Could not check: the literature numbers of 1.2 and 4.x; "all ten clients read `reasoning_content`"; the engine facts of 4.4; the slot count of run 16; the label source of the 25 loops of #261; the edit tool of OpenCode (G15).

=====================================================================
WHAT I DID NOT REVIEW
=====================================================================
- The writing style, the two placeholder sections (5.3 and 9.3), and the README statements about the pilot and the reviewer, as instructed.
- The research reports in full. I read research/03b, 05 and 06 in sections and the others by search.
- The diffs of the open pull requests and the issue texts, except #162 and #35.
- Any run. The G0 numbers come from my own simulation with assumed task difficulty; they show the size of the problem, not exact rates.
- Section references inside Parts 2, 3, 4 and 6 were read in the first pass and confirmed again only by search for the quoted lines. A finding that cites a subsection number of those parts (for example "2.6.1", "6.9 line 3") can be one line off.

Skipped: no check of the literature claims and no second run of the [MEASURED] tests. Main risk for the caller: G1 and G2 change what the owner is asked to approve in D1 and D3, so correct them before the plan goes to the owner.
```
