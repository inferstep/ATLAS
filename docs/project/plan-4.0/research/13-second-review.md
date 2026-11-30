# 13. Second review of the ATLAS 4.0 plan

Date: 2026-11-17. Reviewer: a fresh agent with no part in the plan text.
Scope: README.md, Parts 1 to 9, 3a, 3b and 3c. Research notes were read only where a plan statement depends on them.
Check list: the eleven owner directions of 2026-11-11 to 2026-11-17 (D-1 to D-11 below). The first review (`07-gap-review.md`) is closed by Part 9, section 9.3. No closed finding is repeated.

Owner directions used as the reference (short form):
D-1 the turn verifier (Part 3c) ends a turn, never a pass at the client.
D-2 the verifier drives the pipeline decisions of each turn, and asks "is this output correct and does it agree with the task?".
D-3 the verifier is the self-check of the main model: one statement, one token, a probability from 0 to 1.
D-4 nothing is trained by us or by the user; nothing is fitted on benchmark runs.
D-5 verifier tests follow the Decision Index of Artificial Analysis; LiveCodeBench (LCB) is not a verifier test.
D-6 the Geometric Lens is removed completely.
D-7 V3 keeps each stage; only input and output change; one turn is one pipeline run.
D-8 the product is harness agnostic.
D-9 a low verifier probability for a refusal is wanted.
D-10 GLiDE-0.4B is a weak candidate only; the self-check stays the core.
D-11 hand-over only when the plan is complete; the factory runs Phase 0 and Gate G0 first.

## Summary

1. The turn verifier is designed in Part 3c, but no other part builds it. Part 3, Part 6 and Part 8 have no step, package, CI job or work item for it.
2. Part 3c itself breaks D-1 and D-2 in its verdict table: text turns and "not known" turns are delivered with any probability.
3. Three places keep a fallback "the turn ends when the model answers". This is the rule that D-1 removes.
4. The engine contract makes token log-probabilities optional. The core verifier cannot run without them.
5. Part 3a says ATLAS never holds a final reply. Part 3c holds a reply on "failed". The factory cannot build both.
6. Training and fitting paths remain (Part 3c section 3c.9, arm j, the outcome weights of the next-step hint, thresholds from LCB runs). D-4 forbids them.
7. Text from before D-3, D-6 and D-10 survives in at least eight files: the lens, "three contenders" and "the best scorer enters the product".
8. Gate G0 tests only context management. Nothing gates the verifier before the product build, and the proof run does not measure it.
9. The D2 text (a frozen reference client) disagrees with the recommended option D (delete) in five files.
10. Counts: 6 BLOCKER, 22 MAJOR, 22 MINOR. Eight findings are marked "unsure".

## BLOCKER

**B1. No part of the build plan contains the turn verifier.**
- Files: `3-architecture.md` section 3.2 (Level 2 list) and section 3.3 (steps 1 to 13); `6-code-ci-quality.md` lines 99-127 (layout), 207-218 (CI jobs), section 6.9 and lines 343-352 (pipeline table); `8-roadmap.md` lines 124-128 and the work item tables.
- Quote (`3-architecture.md`): Part 3 never names "turn verifier" or Part 3c. A search for both finds nothing.
- What is wrong: Part 3c is the core signal (D-2, D-3). The request path, the package layout, the CI jobs and the work items do not include it. Item 2.12 is a bench, not a build. A factory agent cannot build the verifier from these parts.
- Smallest fix: add a verifier step to section 3.3 after the checked facts, and a verifier line to section 3.2. Add one package and one CI job in Part 6. Add one Phase 2 work item with a measurable done rule in Part 8.

**B2. The verdict table delivers text turns and "not known" turns with any probability.**
- File: `3c-turn-verifier.md` lines 125, 126, 146, 156 and 172.
- Quote (line 126): "the turn has no action (for example "hi") | each verdict | ATLAS delivers in the same request."
- Quote (line 172): "Text turns (61 %)… The verifier does not end them".
- What is wrong: D-1 says the verifier ends a turn. D-2 says a low probability drives the next stage. The owner's own example (a question with a missed default sense) is a text turn with no action. The table always delivers it. Line 146 says no later stage follows. Line 125 delivers "not known" on an action turn. So 61 % of turns never get a verifier decision.
- Smallest fix: give text turns and "not known" a row that uses the probability. For example, below the low threshold, run the next V3 stage inside the same request (more candidates, a new attempt), then deliver.

**B3. Three places keep "the turn ends when the model answers" as a fallback.**
- Files: `3c-turn-verifier.md` line 317; `8-roadmap.md` line 401 (item 2.12); `9-risks.md` line 93 (RP19).
- Quote (3c line 317): "If no arm passes. A turn ends as each client ends it today: when the model gives an answer".
- Quote (8 line 401): "gives the turn verifier, or the end of a turn by the model alone".
- What is wrong: D-1 removes this end rule. The text gives the factory a legal path to ship 4.0 with no verifier.
- Smallest fix: replace the fallback with "If no arm passes, the factory stops and reports to the owner." Change all three places.

**B4. The engine contract makes log-probabilities optional.**
- Files: `3-architecture.md` lines 382 and 384; `4-research-items.md` line 395; `3-architecture.md` section 3.16.
- Quote (3-arch line 384): "Used when present (llama.cpp): … log-probabilities."
- Quote (4 line 395): "All llama.cpp extras are optional".
- What is wrong: the self-check reads P(yes) and P(no) of one token (D-3). Without token log-probabilities there is no verifier. The failure table (section 3.16) has no row for missing log-probabilities, a verifier timeout or a cache eviction.
- Smallest fix: move token log-probabilities (top-k of at least 2) to "Required" for Level 2. Add three rows to section 3.16. Close the 3c.8 item "an engine with no token probabilities" with the same rule.

**B5. Part 3a and Part 3c disagree on whether ATLAS holds a final reply.**
- Files: `3a-turn-flow.md` lines 399 and 421; `3c-turn-verifier.md` line 124; `1-evidence.md` line 173 (lesson L5).
- Quote (3a line 421): "The hold of a final reply for a check is deleted".
- Quote (3c line 124): "failed | ATLAS holds the answer. The turn goes to its next stage, and the model gets the reason."
- What is wrong: the two parts give opposite rules for the same event. Also, the verifier gives one token and no text. So "the model gets the reason" has no source, and the next stage gets no new evidence. L5 ("never refuses a reply that has a valid form") also reads against a hold.
- Smallest fix: keep the 3c rule (D-1, D-2). Delete or rewrite 3a lines 399 and 421, and add a note to L5. Define the "reason" as a fixed text plus the failed checked facts, or delete the phrase.

**B6. The plan keeps training and fitting paths that D-4 forbids.**
- Files: `3c-turn-verifier.md` lines 9, 12, 207, 300 and section 3c.9 (lines 805-837); `5-experiments.md` lines 434 and 444 (arm j); `3b-session-task-turn.md` lines 371-397.
- Quote (3c line 12): "Training by us is the last option, and the owner decides it".
- Quote (3c line 300): "A text classifier… with a fit on a part of T3".
- Quote (3b): "Weights from the outcome… This is the back-propagation part".
- What is wrong: D-4 says no part is trained by us, and nothing is fitted on benchmark runs. Section 3c.9 still describes training forms. Arm j is "trained one time". The next-step hint weights steps by the outcome of pilot and Phase 0 sessions. Those are benchmark runs.
- Smallest fix: delete section 3c.9, arm j and the step B text-classifier arm. Delete the outcome weights from the next-step hint, or delete the hint (it was not better than "the most frequent kind" on 131 steps).

## MAJOR

**M1. Geometric Lens text survives in many files (D-6).**
- Files and lines: `README.md` 19-20; `1-evidence.md` section 1.5 item 4; `2-product.md` 136; `3-architecture.md` 285; `4-research-items.md` 128, 137-139; `5-experiments.md` 360, 374; `6-code-ci-quality.md` 259; `8-roadmap.md` 172; `9-risks.md` 91 (RP14).
- Quote (2-product line 136): "The lens competes in the verifier bench… returns to the product only with a measured gain".
- Quote (8 line 172): "The Geometric Lens | A research item outside release 4.0".
- What is wrong: D-6 says no part may propose or keep the lens. These lines keep a return path. The ADR 0014 title "the lens is not required" is weaker than "removed".
- Smallest fix: replace each with one sentence: "The Geometric Lens is removed. It has no return path." Rename ADR 0014 to match.

**M2. "Three contenders, the best one enters the product" contradicts D-3 and D-10.**
- Files: `README.md` 109 (decision D4); `4-research-items.md` 146, 156, 167, 174, 282; `3a-turn-flow.md` 276, 300, 309, 439, 455; `3c-turn-verifier.md` 314; `5-experiments.md` 434; `6-code-ci-quality.md` 324; `8-roadmap.md` 128, 322.
- Quote (README line 109): "One bench compares a small decision model, a self-check and free signals. The best one that passes enters the product."
- Quote (3c line 314): "If more than one arm passes, the product takes the smallest one."
- What is wrong: D-3 fixes the self-check as the core. D-10 makes GLiDE a weak candidate only. "Smallest arm wins" lets free signals or GLiDE replace the self-check. Part 8 line 322 says D4 "has a reply", but the reply is now different.
- Smallest fix: rewrite D4 as "the self-check is the verifier; other signals are inputs or are not used." Delete "the best one enters" and "smallest one" text.

**M3. The two thresholds have a self-contradictory source and come from LCB runs.**
- File: `3c-turn-verifier.md` lines 63, 71, 75, 313, 441, 543, 632, 799.
- Quote (line 313): "They come from T2, not from our benchmark runs."
- Quote (line 441): "They come from the client results of stage 1".
- What is wrong: the two lines contradict. Stage 1 used LCB, so the numbers are a fit on benchmark runs (D-4) and on LCB (D-5). Line 543 says they are not confirmed. Line 632 forbids one pair for each turn type, but section 3c.3 uses one pair. Line 71 forbids a fit for each base model, but lines 75 and 799 allow one. p = 0.052 gives "successful", but stage 2 found the median good output at 0.72.
- Smallest fix: state one source. Set the thresholds from a Decision Index form set that is not a benchmark run. Write the rule for each turn type and for each base model in one place.

**M4. The shipped statement is near the rejected "done" check and has no deciding test.**
- File: `3c-turn-verifier.md` lines 56, 626-627, 798.
- Quote (line 56): "The task is complete and the result is correct."
- What is wrong: D-2 says the verifier does not check that the model says "done". Line 627 itself says wording 3 is near that check. Lines 626 and 798 leave the choice OPEN with no test, phase or owner.
- Smallest fix: add one Decision Index form test of the candidate statements to step B, with a pass rule. Name the phase and the gate that closes it.

**M5. The verifier tests use LCB and labels that are not in the Decision Index form (D-5).**
- Files: `3c-turn-verifier.md` lines 169, 180, 291-318; `4-research-items.md` line 159; `5-experiments.md` lines 399-444 (L3).
- Quote (3c line 180): "each model is tested on T1 and on T2".
- What is wrong: T1 is LCB. Step B uses T3 and its own pass rule. L3 uses 1,000 candidates with hidden-test labels. None of these follows the Decision Index form.
- Smallest fix: remove T1 as a verifier test. Write the step B pass rule as a Decision Index measure (for example AUROC with a stated floor) on When2Call-type and EvalSafe-type sets.

**M6. Part 3a still describes the flow before Part 3c.**
- File: `3a-turn-flow.md` lines 153, 192, 213, 289, 315; diagram 3 (lines 121-180).
- Quote (line 153): "Is a check by the client due?"
- Quote (line 289): "does not count on sources 2 to 4 for the gain".
- What is wrong: section 3a.5 says the model starts each check. Diagram 3 has no verifier participant. Line 289 says the gain does not depend on the verifier, against D-2. Line 315 uses a binary verdict, but 3c has three.
- Smallest fix: add the verifier to diagram 3. Replace the "client check due" boxes. Delete line 289. Use the three verdicts.

**M7. Several texts let V3 stages leave the path or be deleted (D-7).**
- Files: `3a-turn-flow.md` line 113; `6-code-ci-quality.md` lines 111, 131, 230; `8-roadmap.md` line 147 (G3); `1-evidence.md` line 170 (L2).
- Quote (3a line 113): "`v3-service`, `sandbox` and `geometric-lens` leave the path of a turn".
- Quote (6 line 230): "No switch is in the off position… A mechanism is on, or its code is deleted."
- What is wrong: D-7 keeps each V3 stage. Package `candidates` is deleted "if V1 gives no gain". Rule 3 deletes any stage whose flag V1 turns off. Unsure for line 113: it can mean the service container, not the stages.
- Smallest fix: add one rule: "V3 stages are not deleted; V1 sets only their default position." Exempt V3 stage flags from rule 3 and G3. Reword 3a line 113.

**M8. Two rules select the delivered candidate.**
- Files: `5-experiments.md` lines 479 and 482 (V1); `3a-turn-flow.md` line 309; `3c-turn-verifier.md` section 3c.3 (job 2).
- Quote (5 line 482): "delivers the first of the rank".
- What is wrong: 3c says the verifier selects among candidates. V1 and 3a use a rank rule or a "better score". The factory cannot tell which rule the V1 arm uses.
- Smallest fix: state in V1 that the verifier selects. Delete the rank rule.

**M9. The D2 freeze text contradicts the recommended option D (delete).**
- Files: `README.md` 22; `2-product.md` 107, 133; `6-code-ci-quality.md` 31, 59, 74, 86-93, 103, 119, 154; `8-roadmap.md` 268, 282, 302, 357 (ADR 0013); `9-risks.md` row 4 (line 16), RP1 (78), RP11 (88).
- Quote (8 line 268): "The 3.x agent loop and the terminal interface are the frozen reference client".
- What is wrong: D2 recommends deletion. Many texts keep a frozen reference client. Part 6 also gives two start points: line 74 (after Phase 2 acceptance) and lines 86 and 154 (after G0).
- Smallest fix: write the D2 result once in README. Change the other lines to match it, with one start point.

**M10. Gate G0 does not test the verifier, and no gate does before the product build.**
- Files: `5-experiments.md` section 5.5; `8-roadmap.md` line 73; `3c-turn-verifier.md` lines 784-785.
- Quote (8 line 73): GO = "arm C (Level 2 with the ledger)".
- What is wrong: D-11 starts the product build after G0 GO. G0 compares arms A, B and C on context management only. The core signal (D-2) enters the build without a gate. Step B and the Phase 3 verifier arm have no entry condition.
- Smallest fix: add a verifier gate with a pass rule before the verifier work item. Or state in G0 that it does not cover the verifier and name the gate that does. Give step B and the Phase 3 arm an entry condition.

**M11. The proof run does not measure the verifier or refusals.**
- File: `7-benchmark.md` sections 7.6 and 7.7; `1-evidence.md` line 173 (L5).
- Quote (1 line 173): "Each gate reports how often it fired wrongly."
- What is wrong: the verifier is the main gate of 4.0. The proof run has no false-pass rate, no false-fail rate and no refusal count.
- Smallest fix: add three secondary measures to section 7.7: verifier false pass, verifier false fail, and refusal turns.

**M12. Lessons L5 and L8 conflict with the self-check call.**
- Files: `1-evidence.md` lines 173, 176; `3-architecture.md` line 263.
- Quote (3-arch line 263): "An answer that passes its checks is delivered with no more model call".
- What is wrong: the self-check is one more model call on each turn (1.3 to 3 s in the pilot). A factory agent can cite L8 to skip it.
- Smallest fix: add "except the one-token self-check" to L8 and to line 263.

**M13. Part 3 route decisions do not use the verifier (D-2).**
- File: `3-architecture.md` line 271; `3c-turn-verifier.md` line 146.
- Quote (3c line 146): "No later stage follows, because a later stage needs an error of the client as its input."
- What is wrong: D-2 says the verifier drives the pipeline decisions. The difficulty route and the stage moves depend only on client errors.
- Smallest fix: name the verifier probability as an input of the stage move in section 3.3 and in 3c.3. Merge with the fix for B2.

**M14. "Turn" still means one request in several places.**
- Files: `README.md` line 71; `2-product.md` line 134; `3b-session-task-turn.md` diagram 1, "last K turns", "drift event = three turns".
- Quote (README line 71): "Usually one request gives one turn".
- What is wrong: README line 68 and D-7 define a turn as one pipeline run that the verifier ends. These texts use "turn" for one request. Counts, caps and drift rules then mean two different things.
- Smallest fix: replace "turn" with "request" where one request is meant. Check every count that uses the word.

**M15. Phase 1 runs in parallel with Phase 0 and changes the product image (unsure).**
- Files: `README.md` line 117; `8-roadmap.md` lines 44-47, 102 (items 1.8, 1.12); `6-code-ci-quality.md` line 267.
- Quote (6 line 267): the hidden-states patch leaves in Phase 1.
- What is wrong: D-11 says the factory first runs Phase 0. Phase 1 changes the product image and writes the confirmation split before G0. Unsure: the owner can see Phase 1 as refactor only.
- Smallest fix: state that Phase 1 is refactor only. Move items that change the product image after G0, or name the owner rule that allows them.

**M16. The 3c.8 OPEN items have no closing test, phase or owner.**
- File: `3c-turn-verifier.md` lines 789-803, 819.
- Quote (3c.8): session facts: "No such test is planned yet".
- What is wrong: eight OPEN items on the core component have no closing step. The list is at the end of this report.
- Smallest fix: give each item a phase, a test or decision, and an owner. Or mark it "not in 4.0" with a reason.

**M17. Part 9 is stale on the verifier and on the hardware record.**
- File: `9-risks.md` lines 89 (RP12), 91 (RP14), 93 (RP19), 108 (9.3 row 2), 162, 163.
- Quote (line 162): "No process ran on the reference GPU".
- Quote (line 89): "with no second review".
- What is wrong: RP19 cites LCB stages 1 and 1b, not the stage 2 Decision Index results. The 3c.7 pilot and stages 1 to 2 ran on the dev server. Row 2 says "on rented cards", but Part 7 runs stages 1 to 3 on the dev server only.
- Smallest fix: update the six lines to the current record.

**M18. Part 9 does not have risks that the verifier design adds.**
- File: `9-risks.md`.
- What is wrong: these risks have no row:
  1. the engine gives no log-probabilities, or a user turns them off;
  2. the self-check on the session slot evicts the prompt cache, adds 1.3 to 3 s each turn, and competes for the GPU;
  3. a refusal or an impossible task runs to the stop rule of 6 deliveries (3c lines 774-775, with D-9);
  4. the thresholds are not confirmed and can depend on the turn type;
  5. the statement is near the "done" check (M4);
  6. a "failed" verdict gives no reason, so the next stage gets no new evidence (B5);
  7. G0 does not test the verifier (M10);
  8. private session data in the research notes goes into the repository (M20).
- Smallest fix: add one row for each, with a trigger and a response.

**M19. Two texts give different owners for GPU bookings.**
- Files: `5-experiments.md` line 86; `7-benchmark.md` lines 231, 288.
- Quote (5 line 86): "Since 2026-11-12 the lead session can make the bookings".
- Quote (7 line 288): dev server blocks "still need a booking by the owner".
- What is wrong: the factory needs GPU time for Phase 0. It cannot tell who books it. The 120-minute booking limit (line 231) is OPEN with no owner.
- Smallest fix: state one booking rule in Part 7, section 7.8. Give the 120-minute item an owner and a decision date.

**M20. The plan PR can publish private session data (unsure).**
- File: `8-roadmap.md` line 324.
- Quote: the PR adds "this plan" to `docs/project/plan-4.0/`.
- What is wrong: the research notes hold data from the owner's personal sessions. If the repository is public, this publishes them. Unsure: the PR can mean only the numbered parts.
- Smallest fix: state that the PR copies only README and Parts 1 to 9. Or add a privacy check of `research/` before the copy.

**M21. The development split tunes values on benchmark tasks (unsure).**
- File: `7-benchmark.md` line 66.
- Quote: "used in Phase 0 and Phase 3 to tune K, the budgets and the profiles".
- What is wrong: D-4 forbids a fit on benchmark runs. Tuning K and budgets on benchmark tasks is a fit. Unsure: the owner may mean only learned weights.
- Smallest fix: ask the owner once. Then write "tune" or "set from Part 3 rules" in line 66.

**M22. The rental account and L3 location disagree with the GPU rules.**
- Files: `5-experiments.md` lines 444 and 581; `7-benchmark.md` line 224; `8-roadmap.md` line 322.
- Quote (5 line 581): "L3… 25 h, rented".
- What is wrong: line 444 runs L3 on the dev server. Line 581 rents it. Part 7 says stages 1 to 3 run on the dev server only. Part 8 opens the rental account at approval, but the first rented hours are in stage 4.
- Smallest fix: choose one location for L3. Open the rental account at the start of stage 4. (L3 can disappear with M2 and B6.)

## MINOR

**m1.** `README.md` line 3. The date says 2026-11-11, but the content runs to 2026-11-17. Fix: update the date.

**m2.** `README.md` line 50. The labels [HYPOTHESIS], [SOURCED] and [MEASURED, simulation] are not defined. Fix: add them to the label list.

**m3.** `README.md` terms table. Turn verifier, self-check, checked fact, Decision Index, AUROC (area under the ROC curve), GLiDE and G0 are not defined. Fix: add seven rows.

**m4.** `README.md` line 92. "Gate | A check on the reply of the model before delivery" uses the same word as Gates G0 to G4. Fix: rename one, for example "response gate".

**m5.** `3b-session-task-turn.md` lines 352 and 357. Line 352 gives 12,000 → 98.7 %. Line 357 says "A cap of 16,000 tokens found 98.7 %". Fix: correct one number.

**m6.** `3b-session-task-turn.md` lines 93, 364, 466 against 318, 390. The session count is 5 in one set of lines and 9 in the other. Unsure: they can be two data sets. Fix: name the data set at each count.

**m7.** `3-architecture.md` line 358. "rule R13" is not defined anywhere. Fix: define it or give the reference.

**m8.** `4-research-items.md` line 223. "step P" is not defined. Fix: define it or give the reference.

**m9.** `3c-turn-verifier.md` line 560. "Step A (section 3c.7, item 2)" points to the wrong section. Step A is in section 3c.6. Fix: correct the reference.

**m10.** `3c-turn-verifier.md` line 3. "No reviewer read this part" is now false. Fix: update the state line.

**m11.** `8-roadmap.md` line 108 says "The six new CI jobs". Part 6 lists eight. Fix: use one number.

**m12.** `7-benchmark.md` line 208 says "about 0.36 dollars". `9-risks.md` line 81 (RP4) says "about 0.15 dollars". Fix: use one number, from the D3 calculation.

**m13.** `9-risks.md`. The risk IDs run RP19, RP18, RP17, RP16 (deleted). Fix: order them, or say why the order is reversed.

**m14.** `5-experiments.md` line 223 runs P0-4 only after G0. Section 5.5 step 3 puts P0-4 in the budget before the gate. Fix: choose one.

**m15.** `5-experiments.md` line 572. P0-2 runs "only if the product builds the short tool view". P0-2 itself decides that. Fix: state the real entry condition.

**m16.** `5-experiments.md` lines 150 and 546. Arm C is "the ledger with the compiled prompt" and "the 'Layer 1' form, with the work state". Unsure: these can be one arm. Fix: use one name.

**m17.** `4-research-items.md` line 107 says "four jobs". Line 146 says "three jobs". Fix: use one count.

**m18.** `7-benchmark.md` line 163. "The false-completion rate of arm B is not higher" has no test or margin. Fix: add a test and a margin.

**m19.** `8-roadmap.md` line 401. "Step A … runs before it". Step A is done. Fix: say "Step A is done (section 3c.7)".

**m20.** `8-roadmap.md` line 142. Phase 3 adds 12 new development tasks, but "72 runs" (24 × 3) does not count them. Unsure. Fix: state the run count with the new tasks.

**m21.** `8-roadmap.md` line 349. "The first report … is the Phase 0 report or the Gate G1 report". D-11 makes the Phase 0 report first. Fix: delete "or the Gate G1 report".

**m22.** `1-evidence.md` section 1.5 has no OPEN question on the verifier. `2-product.md` line 29 ("An honest 'done'… compares the final reply with what the commands verified") reads as the "done" check that D-2 rejects. Unsure for line 29. Fix: add a verifier question to 1.5, and align line 29 with D-2.

## OPEN items with no closing test or decision

| # | File and line | OPEN item | What is missing |
|---|---|---|---|
| 1 | 3c line ~789 | How the endpoint knows that a run checks the work | Test, phase, owner |
| 2 | 3c line ~791 | Session facts: "No such test is planned yet" | Test, phase |
| 3 | 3c lines 626, 798 | The statement for a mid-task turn, and its labels | Test, pass rule (M4) |
| 4 | 3c lines 75, 799 | Thresholds for each base model | Decision (conflicts with line 71) |
| 5 | 3c.8 | An engine with no token probabilities | Decision (B4) |
| 6 | 3c.8 | Test sets for text turns and for read-then-answer turns | Data source, phase |
| 7 | 3c.8 | The hidden check on a half-done folder | Test, phase |
| 8 | 3c.8 | The CPU time of the verifier | Measure, limit |
| 9 | 3c line 819 | Whether T2 counts as "benchmark runs" | Owner decision (D-4) |
| 10 | 3c.2 | The tier-2 engines | Decision, owner |
| 11 | 5 line 112 | The default for the thinking text of the model | Test or decision |
| 12 | 5 line 124 | "No test of this point is planned" | Test or "not in 4.0" |
| 13 | 5 line 442 | GPU hours for L3 and its training | Number (or delete with B6) |
| 14 | 7 line 231 | The 120-minute limit of an agent booking | Owner, decision (M19) |
| 15 | 7 line 218, 8.6 | The rental key | Final rule (an interim rule exists) |

Line numbers marked "~" are near the stated line in section 3c.8. The section has one item on each line from 789 to 803.
