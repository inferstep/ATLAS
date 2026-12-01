# Part 8: The roadmap, the end of 3.2.0, and the hand-over to the factory

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part is in effect from 2026-11-30. The owner ordered the start of the work on that day.

---

## 8.1 Decision D1: the re-scope

**The decision: approve the test of the endpoint direction (Phase 0), with release 3.2.0 paused until its result.**

**State: the owner approved option A on 2026-11-11.** The hand-over of section 8.6 started on 2026-11-30.

**Change of 2026-11-26.** The owner said: the gain is a final goal, not an open point, and ATLAS does not build a harness of its own.
The author applied these words as a recommendation, and the owner can reverse it:

- No result of Gate G0 returns the project to the 3.x harness.
- The product build starts after GO or NO DIFFERENCE. Release 3.2.0 ends at that time.
- A STOP result goes to the owner (section 8.3).

The options below are the record of 2026-11-11. They are not changed.

**What the item is.** The direction of 2026-11-08 says: finish the refactor, then capability and reliability work, then release 3.2.0 with a research-grade proof.
On 2026-11-10 the owner proposed to change ATLAS from a coding agent into an endpoint under third-party clients. The record of that proposal says "undecided".

**What the research found.**

- [RECORD] ATLAS has no valid result that shows a gain. In block 1, most failed sessions ended on ATLAS's own guards (Part 1, section 1.1).
- [RECORD] 34 % of the proxy code serves only the agent loop, the tools and the permissions (Part 6, section 6.2).
- [MEASURED] A real client works against a custom endpoint, sends a session header, and waits 10 minutes for a turn (Part 1, section 1.3).
- [LIT] Short, managed context and harness-side checks help small models. The evidence is from other settings (Part 1, section 1.2).
- OPEN: no measurement shows that the endpoint improves the default model under a client (Part 1, section 1.5).

**Options.**

| Option | Effect |
|---|---|
| A. Approve the re-scope with Phase 0 first. | The refactor continues for the kept code. A throwaway prototype tests the hypothesis. The product build starts only if the test passes. 3.2.0 is paused now. It ends only when Gate G0 gives GO. |
| B. Continue 3.2.0 as planned. Consider the endpoint after it. | No change now. The refactor also covers the 17,000 lines of loop code. The capability work then starts on a harness that caused most of its recorded failures. |
| C. Approve the re-scope with no Phase 0. | The fastest start. If the hypothesis is false, the factory finds it after the build. |

**Recommendation: A.** The main risk of the endpoint can be tested at low cost before the build. The refactor steps before that test are useful in both directions.
Part 2, section 2.9 compares the directions.

**After the reply.** With A, part 1 of the hand-over of section 8.6 starts. Each action of part 1 can be undone. With B, this plan is archived and nothing changes. With C, the phases start without the Phase 0 gate.

## 8.2 The phases

The plan gives no calendar dates. The factory sets dates after Gate G0, when the size of Level 2 is known.

```
Phase 0  Hypothesis test (prototype)   ─────────┐
Phase 1  Organization for the split    ─────────┤  run in parallel
                                                ▼
                                             Gate G0, Gate G1
Phase 2  The endpoint base (Level 0 and 1)
                                             Gate G2
Phase 3  Level 2, one mechanism at a time
                                             Gate G3
Phase 4  Hardening and the proof run
                                             Gate G4
Phase 5  Release 4.0.0
```

### Phase 0: the hypothesis test

**Purpose.** Find out, at low cost, if the endpoint can help the default model under a client, and which mechanisms cause the help.

**Work.** A throwaway prototype outside the product code. The real client, the real model, the reference GPU. Part 5 defines experiments P0-1 to P0-7.

**Rules.** The prototype is never merged. Its captures become the first recorded test data of Phase 2.
The run harness and the grader are not the prototype. They are reviewed and merged (work item 0.0), because Gate G2, Phase 3 and the proof run use them again.
The task specification is merged before the development split is written (work item 0.1).

**Needs.** About 55 to 140 GPU hours (Part 5, section 5.5), all on the dev server (decision D3; Part 7, section 7.8). The pilot and the first step of P0-6 need one booking on the dev server. A development split of about 24 tasks (Part 7, section 7.4).

**Gate G0** (Part 5, section 5.5 has the exact rule):

| Result | Next |
|---|---|
| GO: arm C (Level 2 with the ledger) delivers more than arm A (the bare engine). | Part 2 of the hand-over. Phase 2 starts when Gate G1 also passes. |
| NO DIFFERENCE: neither GO nor STOP. | Part 2 of the hand-over, with the rules of section 8.3. The factory does not wait for the owner. |
| STOP: arm B and arm C both deliver less than arm A. | Decision for the owner. See section 8.3. Phase 1 continues. |

Phase 0 is a screen, not a proof. [MEASURED, simulation] With a true gain of 10 points it gives GO in about 4 of 10 cases, and with no true gain in about 1 of 12 (Part 5, section 5.5).

### Phase 1: organization for the split

**Purpose.** Bring the repository to a state where the endpoint can be built as clean, separate code. This phase is the remaining refactor, limited to the code that 4.0 keeps.

**Work.**

1. Steps 0, 2, 3 and 4 of Part 6, section 6.6, and the paper check of the same section.
2. The default image moves to stock llama.cpp without the hidden-state patch, with the engine conformance suite (Part 4, section 4.4).
   Experiment E-1 (Part 5, section 5.7) decides if the image also moves to a new llama.cpp pin.
3. The replay of the text check for the loop detector (CPU). The lens experiments are closed: L1 is done, and L2 does not run (Part 4, section 4.1).
4. The code-health limits for the kept services: #267, #980, #976, #977, #981.
5. The start of the confirmation split, by an author outside the Level 2 work.
6. The requests for comment for the records of section 8.7.

**Gate G1.**

- Steps 0, 2, 3 and 4 are merged. CI is green, with each renamed check in the branch rule.
- The paper check has a written result.
- The default image passes the engine conformance suite on stock llama.cpp. E-1 has a written result: the new pin, or the pin of today with the named defect.
- The replay of the text check has its result.
- The exception lists of the code-health limits are empty for the kept code (work item 1.10).
- The comment period of ADR 0013 is complete.

Phase 0 and Phase 1 run in parallel. Phase 2 needs Gate G0 and Gate G1.

**Phase 1 adds no capability** (added on 2026-11-17, the second review). It is organization work for the split.
Two of its items are not a refactor. The author decided them as follows:
- Item 1.8 (stock llama.cpp in the default image) stays in Phase 1. The lens is removed, so the patch has no user for each result of Gate G0.
  Phase 0 measures on one pinned engine build. A Phase 1 change does not enter a Phase 0 run.
- Item 1.12 (the confirmation split) starts only after Gate G0 gives GO or NO DIFFERENCE. Before that, its work can be lost.

### Phase 2: the endpoint base

**Purpose.** A working endpoint at Level 0 and Level 1 that a user can install.

**Work.** Steps 1, 7, 8, 9, 11 and 12 of Part 6. The session store. The stream rules. The conformance suite. The new CI jobs of Part 6, section 6.8.
The lens service and the steering vector leave the default install. The V3 service stays, and it gets its connection to the endpoint (item 2.13). The install, `atlas doctor` and the guide "Use ATLAS with a client" (first example: OpenCode).
The commands of Part 2a (items 2.9, 2.15 and 2.16).
The interface track of Part 2a (items 2.17 to 2.19) is auxiliary work. It starts in this phase with item 2.17. Item 2.18 is in Phase 3, and item 2.19 is in Phase 3 or 4 (section 8.8). No gate, no acceptance of a phase and no release waits for it.
The verifier bench (experiment L3) runs in this phase on the dev server. It needs no endpoint, and its result must be there before Phase 3.
Gate G0 does not test the turn verifier. The test of Part 3c, section 3c.10 runs before item 2.14.
Item 2.14 starts only if that test passes, or if the owner decides to continue.
The registered table met this condition on 2026-11-17: part 1 passed, and part 2 did not fail.
The test of the cause did not pass its rule. Experiment Two ran on the same day, and the step statement failed its rule for a tool call of a first step (Part 3c, section 3c.10).
So item 2.14 starts with experiment One: real steps of our own model with the statement for a step.

**Gate G2.**

- The tier-1 client (OpenCode) completes the conformance tasks against the endpoint with the real model.
- Each row of the failure table (Part 3, section 3.16) has a passing test.
- Each rule of the reconcile table (Part 3, section 3.4) has a passing test.
- The import rule holds.
- On the development split, Level 1 is not below the bare engine, by the test of Part 5, section 5.5 (the STOP side, level 0.10).

### Phase 3: Level 2

**Purpose.** Add the GATED mechanisms, each one alone, each one measured.

**Work.** Step 10 and step 6 of Part 6. The order follows the Phase 0 results. The expected order is:
masking tuned for the client, the ledger with the compiled prompt, the plan element of the ledger, the short tool view, the apply gate,
the context method (experiment C1, step 2), the plain-text body channel (only if P0-3 shows the need), the completion note,
the work state, the candidate step, the ported text gates.
The work state and the candidate step are in Part 3a, sections 3a.5 and 3a.4. The context method is in Part 3b. The turn verifier with the candidate step is one Phase 3 arm (Part 3c, section 3c.6, step B).

**The rule for each mechanism.**

1. A switch, and CI in both positions.
2. Before the run, the item registers one primary measure and its threshold. Example: the form gate registers "share of valid tool calls".
3. One new arm on the development split, 72 runs on the 24 first tasks and 36 runs on the 12 new tasks of item 3.0: the accepted configuration with the mechanism on. The comparison is against the accepted configuration, not against the bare engine.
4. A written result, by the test of Part 5, section 5.5 at level 0.10:
   - **Gain**: the primary measure passes the test, and delivery is not below. The mechanism joins the accepted configuration.
   - **Harm**: delivery is below. The code is deleted.
   - **No difference**: all other cases. The code is deleted in the same phase.
5. A mechanism that only counts events (the drift event, the session record) needs a replay test on recorded sessions, not a run.

**The reuse of the development split.** About nine mechanisms are tested on the same 24 tasks, so some "gain" results will be chance.
The plan limits this in two ways. Phase 3 starts with 12 new development tasks; 8 of them are session scripts (Part 7, section 7.5). The proof run on the confirmation split is the only result that supports a claim.

**Gate G3.**

- Each GATED mechanism in the release configuration has a written result with a gain. The BASE mechanisms of Level 1 passed Gate G2.
- No switch is off in the release configuration. The flag of a V3 stage is the exception (Part 4, section 4.3, rule 5).
- The release configuration is frozen. The confirmation split is frozen and was never run.

### Phase 4: hardening and the proof run

**Work.** The quality standard of Part 6, section 6.9, line by line. The release candidate. The soak of at least 3 days. The registration. The proof run (Part 7). The second model.

**Needs.** The GPU hours of decision D3: the dev server first, then rented cards (Part 7, section 7.8).

**Gate G4.**

- Each line of the quality standard is true, with a link to the evidence.
- The proof run is complete, and its report is merged.
- The pass rule of Part 7, section 7.7 holds. If it does not, see section 8.3.

### Phase 5: release 4.0.0

The documents, the changelog, the upgrade guide from 3.1.x, the status of the ADRs, signed artifacts, and the README paragraph with the measured result.

### After 4.0 (candidates for 4.1, not a commitment)

| Item | Entry condition |
|---|---|
| Tool calls that ATLAS composes, with the check sub-turn | Their experiments. The check sub-turn gets one only if the work state shows no gain in two rounds (Part 3a, section 3a.5). |
| The live arm of the next-step hint | The replay of item 0.5 passes the entry rule: 70 % of the given hints are correct, and 40 % or more of the steps get a hint (Part 3b, section 3b.7). |
| The Geometric Lens | Nothing. The owner removed it from `dev` and `main` (Part 4, section 4.1). |
| Other engines, so that ATLAS depends less on one engine (owner, 2026-11-26) | Release 4.0 works with llama.cpp. Each new engine gets an engine profile and passes the engine conformance suite (Part 3, section 3.15). |
| A hosted model behind ATLAS, with an API key of the user: an OpenAI-compatible endpoint or the Anthropic API (owner, 2026-11-26) | A test after release 4.0 shows if this is possible. OPEN: no test ran. The test names each mechanism that needs a function of a local engine: the prompt cache, the slots and the log-probabilities for the turn verifier. |
| An export of the request record to OpenTelemetry tools | A user or a contributor needs a trace viewer. The export is one command that reads the record (Part 2a, section 2a.4). |
| A datacenter card | A user or a benchmark block that needs it (Part 7, section 7.8). |
| The trial of candidate 2 or 3 by the client | The offline number of experiment V1: candidate 2 or 3 passes in 1 of 10 cases or more (Part 3a, section 3a.4). |
| The Responses API (Codex CLI) | A demand from users. |
| A tier-2 client becomes tier-1 | A profile, a conformance set, a measured gain. |
| Live text during a turn | A gate design that works on a stream. |
| Answering a compaction call from the ledger | A measurement. |
| More functions on the terminal interface, above the two functions of Part 2a. A setup wizard is one example | The owner's review after release 4.0. |
| A repository of its own for each interface | The owner's review after release 4.0. The rules of Part 2a, section 2a.3 permit the move. |

## 8.3 What happens when a gate fails

The plan has three points where the result can be "this does not work". Each one has a default, so that the factory continues.
The owner's words of 2026-11-26 set two rules for this section. The gain is a final goal, and the endpoint is the way to it.
ATLAS does not build a harness of its own again. Thus no result returns the project to the 3.x harness.

**Gate G0 gives NO DIFFERENCE.** The factory continues with part 2 of the hand-over and with Phase 2. It does not wait for the owner.

- NO DIFFERENCE does not show that the endpoint has no effect. With 24 tasks, a true gain of 10 points gives NO DIFFERENCE in about 6 of 10 cases.
- Level 0 and Level 1 need only tests, so their build does not depend on the result.
- The rules F1 to F6 of Part 5, section 5.4 decide which Level 2 parts the factory builds. Each mechanism stays GATED: it needs its own measurement in Phase 3.
- The plan runs no larger Phase 0. Its result would not change the next step. The proof run of Part 7 is the proof.
- The Phase 0 report says in plain words that no gain is shown yet. Release 4.0 makes no capability claim before Gate G4.

**Gate G0 gives STOP.** Arm B and arm C both deliver less than arm A: the prototype causes harm. This result goes to the owner.

- The factory stops the work of Phase 0 and does not start part 2 of the hand-over. Phase 1 continues.
- The factory puts each failed run into one of the three groups of Part 5, section 5.1, and reports the confirmed defects.
- The report gives one recommendation from these options.

| Option | Effect |
|---|---|
| A. Build Level 0 and Level 1 only, as a compatibility and reliability layer. | ATLAS makes a local model usable in a client: valid tool calls, no overflow, no timeout, a session record. It makes no capability claim until a later measurement. |
| B. Repair the confirmed defects, and run Phase 0 one more time with new seeds. | One more bounded test. No third time without new evidence. |
| C. Change the model class or the tier-1 client, and run Phase 0 one more time. | One more bounded test. No third time without new evidence. |

**The paper check finds too few facts** (Part 6, section 6.6). The transcript gates leave the plan. Release 4.0 does not change: Level 1 and the three text gates need no transcript fact.

**Gate G4 fails the pass rule** (no measured gain in the proof run).

- First time: the factory does not release. It returns to Phase 3 with the mechanism records of the proof run and a new confirmation split.
  The owner rule "do not narrow the scope to ship sooner" gives this default. The factory sends the owner a short report and does not wait.
  The cost is the time of one more proof run and a new task split.
- Second time: the result goes to the owner. The plan sets a limit of one return. A second null result ends the capability claim for this design.
  The owner then decides between a release with the true result and no capability claim, and no release.

## 8.4 The end of the 3.2.0 roadmap

**What changes.** These changes start in part 2 of the hand-over (section 8.6), after Gate G0 gives GO or NO DIFFERENCE. Before that, 3.2.0 is paused and nothing here is done.

1. No release 3.2.0. No tag, no release branch.
2. The promise of 3.2.0 moves to 4.0.0 without a change of its content: fully capable and reliable, with a research-grade benchmark and long-horizon proof.
3. The branch `dev` is the 4.0 line. The branch `main` stays at 3.1.x.
4. Release 3.1.x gets security fixes only, through the existing release process. No feature moves back to it.
5. The changes that are already on `dev` for 3.2.0 ship in 4.0.0.

**The milestone v3.2.0 (32 open items).**

| Class | Count | Action |
|---|---|---|
| Independent of the split | 18 | Move to the milestone v4.0.0 without a change. |
| Carry | 3 (#314, #323, #372) | Move to v4.0.0. |
| Rewrite | 5 (#196, #212, #312, #329, #330) | Move to v4.0.0. The issue text is written again for the endpoint. |
| Reference client | 5 (#273, #327, #328, #365, #375) | Label `reference-client`. No milestone. Their lessons are in Part 1, section 1.7. |
| Obsolete | 1 (#185) | Close with a link to the plan. |

Then the milestone v3.2.0 is closed, with one comment that names the plan.

**Files that name 3.2.0** ([RECORD], checked in the clone):

| File | Change |
|---|---|
| `docs/project/RELEASE.md` (lines 143 to 146, 179 to 181, 248, 295, 296, 364 to 371) | The examples and the next-release text name 4.0.0. |
| `CHANGELOG.md`, section `[Unreleased]` | "Upgrading to 3.2.0" becomes "Upgrading to 4.0.0". The section gets the architecture change. |
| `.github/SECURITY.md:16` | The K3s token limit (#697) is tracked for 4.0.0. |
| `docs/guides/OPERATIONS.md:335`, `docs/guides/CONFIGURATION.md`, `docs/project/CONTAINER_PACKAGING.md` | Version text. |
| `deploy/compose/docker-compose.rocm.yml`, `docker-compose.vulkan.yml` | Version text and image tags. |
| `services/inference/Dockerfile.rocm:147`, `Dockerfile.v31:174`, `Dockerfile.vulkan:183` | Version text. |
| `scripts/setup/project.py`, `scripts/release/release_changelog.py` | Version constants and examples. |
| Tests under `tests/atlas/install`, `tests/contracts/supply`, `tests/infrastructure` | The expected version strings. |

These files change in one pull request, "Version line: 3.2.0 becomes 4.0.0", in part 2 of the hand-over. The documents of the new architecture come in Phase 2 and Phase 5.

**The direction text for the agents.** The section "ATLAS: product direction" of the instruction file changes two times.

*Part 1, on approval.* This text is added after the text of today. The text of today stays in force for all other work.

> - Exception (owner, date of approval): the 4.0 plan in `docs/project/plan-4.0/` is approved for Phase 0 and Phase 1.
>   Phase 0 is a hypothesis test with a throwaway prototype. Phase 1 is refactor and organization. Do both in parallel.
> - Release 3.2.0 is paused, not ended. Do not close its issues or its milestone. Do not start work of Phase 2 or later.
> - Stop work on #1069, #1046 and #982 step 2. Do not close them.
> - Do not wait for the owner. Decide each open point by Part 8, section 8.9 of the plan, record the decision and continue.
>   Send the owner only the items of the list in that section.

*Part 2, after Gate G0 gives GO or NO DIFFERENCE.* This text replaces the section.

> **ATLAS: product direction**
>
> Apply this section whenever you plan, build or review ATLAS work. (owner, date of the Gate G0 result.)
>
> - ATLAS 4.0 is an endpoint: a server with the OpenAI Chat Completions interface between a coding client and a local model.
>   The client owns the tools and the workspace. The plan is in `docs/project/plan-4.0/` of the ATLAS repository.
> - Release 3.2.0 does not ship. Release 4.0.0 is the fully capable and reliable ATLAS, with a full research-grade benchmark and long-horizon proof.
>   Do not narrow its scope to ship it sooner.
> - Do the phases of the plan in their order. Each phase names the gates that it needs. Do not start the work of a phase before those gates pass.
>   When you plan an item of a later phase, recommend deferred and name the gate as the reason.
> - The 3.x agent loop gets security fixes only. One series deletes it after the endpoint passes the acceptance of Phase 2.
> - The terminal interface stays as an optional part: a debug tool, with a display of the test chat.
> - No logic of the core is in an interface, and the core does not start, build or import an interface.
> - A user can do each task with commands only. `atlas serve` prints the API key and the connection data.
> - The editor extensions stay, mainly as harnesses. Each one is a client of the endpoint.
>   Their work is not deprecated. It is an auxiliary track of its own (Part 2a, section 2a.10).
> - A mechanism enters the endpoint only with a switch, a test in both switch positions and a measured gain. Before the release, a mechanism is on or its code is deleted.
> - Do the plan to its end. Do not wait for the owner. Decide each open point by Part 8, section 8.9 of the plan, record the decision and continue.
>   Send the owner only the items of the list in that section. Do not use product_question for other points.

## 8.5 The new sort of the issues and pull requests

`research/06-issue-triage.md` has one row for each of the 112 open issues, with the reason.

The aim (owner, 2026-11-26): after part 2 of the hand-over, no open issue, pull request or roadmap text directs work away from release 4.0. No unnecessary work stays open.

**Issues.**

| Class | Count | Action in part 2 of the hand-over |
|---|---|---|
| Carry | 11 | Milestone v4.0.0. No change of text. |
| Rewrite | 22 | Milestone v4.0.0. New text for the endpoint. The old text stays as a comment. |
| Reference client | 12 | Label `reference-client`. Open only for security defects. The others close as "not planned: release 4.0 deletes the 3.x agent loop", with a link. |
| Obsolete | 11 | Close with a link to the plan and one sentence of reason. |
| Independent | 42 | No change. |
| Research | 14 | Each gets one comment with what the plan took from it. Those that Part 4 answers close when their experiment has a result. |

The issue lists for each class are in Part 1 of the triage report.

**The three code-health issues.**

| Issue | In 4.0 |
|---|---|
| #262 (epic) | Stays. Its scope is the kept code. Step 6 (the re-run of the held-out suite, #268) is obsolete. |
| #265 (packages by concern) | Stays, limited to the parts that the endpoint reuses. It is step 4 of Part 6. |
| #982 (folder layout, then shared state) | Step 1 is the move of the loop (step 3 of Part 6). Step 2 is not in 4.0, because its consumer, the transcript gates, is LATER. It is on hold in part 1 and closes in part 2. |

**Pull requests.** The triage sorted 31 open pull requests. [MEASURED] At the gap review on 2026-11-11, 35 were open. The 4 newer ones are not sorted. Part 2 of the hand-over runs the triage again.

| Group | Pull requests | Action |
|---|---|---|
| Merge as they are | 22: see the triage report, section 4.1 | Merge. #1065 first, if it repairs the check `checks ran`. #1064 and #1059 after their failing checks are repaired. |
| Ready fixes in code that will freeze | #1068, #1074 | Merge before #1052. They are done, and one is from an outside contributor. After part 2 of the hand-over starts, this code gets only security fixes. |
| The move of the loop | #1052 | Merge last among the proxy pull requests, because it conflicts with each of them. |
| Stop | #1069, #1046 | Hold in part 1. Close in part 2. They rework code that freezes. |
| Extensions | #1073 | Hold. After decision D2 of 2026-11-17, the extensions stay with a new design (Part 2a, section 2a.8). The factory decides on #1073 with that design. |
| Documents and translations | #1040 | Hold. The 4.0 documents replace these pages. Translate after Phase 5. |
| Model support | #126 (draft) | Close. It waited for a lens for a 27B model. In 4.0 a model needs a model profile, not a lens. |
| Never merge | #357 | It is the canary. It stays red. |

**Outside contributors.** Two contributors have open work (#1001, #1068). The JetBrains extension is tracked in #35, an issue of the owner.
Each contributor gets a comment that tells what changes, before the related item closes.

## 8.6 The hand-over to the factory

This section started on 2026-11-30, when the owner approved the complete plan. The owner gave the factory two things: the plan files and the starter prompt (`STARTER-PROMPT.md`).
The hand-over has two parts. Part 1 does nothing that cannot be undone. Part 2 waits for the result of Phase 0, not for the owner.
An earlier draft closed issues, deleted code and replaced the direction before the hypothesis test (`research/07-gap-review.md`, finding 4).

**Part 1: on approval.**

| Step | Who | Action | Check |
|---|---|---|---|
| 1 | Owner | Approve the complete plan. D1 to D5 have a reply. The owner's points on the verifier (README, section 5) can follow before item 2.14. The rental account is Vast.ai (decided on 2026-11-26). The first rented hours are in Stage 4 (Part 7, section 7.8). | — |
| 2 | Factory. The starter prompt is the order of the owner. | Add the part 1 text (section 8.4) to the instruction file of the agents and to the stored memory. | A new agent session states the exception when asked. |
| 3 | Factory | One pull request copies README.md and the numbered parts of this plan to `docs/project/plan-4.0/` of the ATLAS repository. The files of `research/` go into the repository only in the state that the author checked on 2026-11-26 (Part 9, risk RP27). The factory adds no text of a stored session to a file of `research/`. Scripts go in without session data. No commit and no pull request text names an AI tool. | The pull request is merged on `dev`. |
| 3a | Owner | Give the notice of Part 2a, section 2a.12 to the maintainer of the extensions, before the pull request of step 3 is public. | — |
| 4 | Factory | Open the request for comment for ADR 0013. The comment period is 7 days. The record is accepted only after Gate G0. | The issue exists. |
| 5 | Factory | Create the milestone v4.0.0, the labels, one epic issue for Phase 0 and one for Phase 1, and one issue for each row 0.x and 1.x of section 8.8. Close no issue. | Each new issue shows as an item on the board. |
| 6 | Factory | Running work: builds for independent items finish. Builds for #1069, #1046 and #982 step 2 stop. The items stay open. | The board shows no running build on those items. |
| 7 | Factory | Start Phase 0 and Phase 1 in parallel. | — |

**Part 2: after Gate G0 gives GO or NO DIFFERENCE.** After STOP, part 2 waits for the owner's decision of section 8.3.

| Step | Who | Action | Check |
|---|---|---|---|
| 8 | Factory | Apply the gate rule of Part 5, section 5.5 to the Phase 0 runs. Send the Phase 0 report to the owner. After GO or NO DIFFERENCE, continue with step 9 and do not wait. After STOP, wait for the owner (section 8.3). | The report holds the items of Part 5, section 5.5. |
| 9 | Factory. The starter prompt is the order of the owner. | Replace the direction text with the part 2 text (section 8.4). | A new agent session states the new direction when asked. |
| 10 | Factory | Run the triage again for new issues and pull requests. Apply the sort of section 8.5. Close the obsolete issues with a link. Close the milestone v3.2.0. | The triage script finds no open issue and no open pull request without a class. The milestone v3.2.0 has no open item. |
| 11 | Factory | The pull request "Version line: 3.2.0 becomes 4.0.0". The freeze rule for the 3.x agent loop until its deletion (D2). | No file names 3.2.0 as a future release. |
| 12 | Factory | Accept ADR 0013. Accept ADR 0014 when its comment period is complete. Accept each other record by the rule of section 8.7. | ADR 0011 is marked superseded. |
| 13 | Factory | Create the epic issues and the items of Phase 2 to Phase 5. | Each new issue shows as an item on the board. |

No result returns the project to the 3.x harness (section 8.3). The merged work of Phase 1 stays with each result.

**Rules for the hand-over.**

- The board creates items from GitHub issues. No one edits the database of the board.
- The board publishes the pull requests itself.
- Each GPU run on the dev server has a booking. No process starts on that card without one. Each run on a rented card obeys the controls of Part 7, section 7.8.
- Decided by the owner on 2026-11-26: an agent session requests each rented card itself on Vast.ai. The owner does not start each card.
  - The session uses the command-line tool of Vast.ai, or an MCP connection (Model Context Protocol, the tool interface of an agent session).
  - The session uses an API key of limited scope: the key can manage instances, and it cannot change billing. [LIT] Vast.ai has such keys (`research/08-gpu-rental-and-verifiers.md`, section 1).
  - The limit of 150 US dollars stays (decision D3). The session records the price and the hours of each card in the run record.
  - The session destroys each card when its run ends. A card that waits costs money.
  - The key stays on the machine of the session. It does not go to a rented card (Part 7, section 7.8, control 6).
  - Not checked: an MCP server from Vast.ai itself. A search of 2026-11-26 found only an MCP server of a third party. With it, the third party holds the key. The author recommends the command-line tool.
- The first report of the factory to the owner after part 1 is the Phase 0 report, not a question about engineering detail.
- The factory does the plan to its end and does not wait for the owner. Section 8.9 has the rule and the short list of items for the owner.

## 8.7 The architecture decision records

The ADR process of the repository needs a request-for-comment issue, 7 days for comments, then a pull request with the record.

| Record | Title | Content | Source in the plan | Supersedes |
|---|---|---|---|---|
| ADR 0013 | ATLAS is an endpoint between a client and the model | The boundary. The client owns the tools, the workspace, the permissions and the repeat. ATLAS owns the request to the model and the reply. The three levels. | Part 2; Part 3, section 3.1 | — |
| ADR 0014 | The Geometric Lens is removed | The Geometric Lens is removed. It has no return path. A check that did not run is visible as "not run". | Part 4, section 4.1; Part 6, section 6.11 | ADR 0011 |
| ADR 0015 | The 3.x agent loop is deleted | The loop, its tools, its permissions and its routes leave in one series. The `main` branch of release 4.0 holds no removed code. A 3.1.x release is the way back. | Part 6, section 6.3 | — |
| ADR 0016 | The engine is stock llama.cpp | The necessary and the optional engine functions. One pin. Research builds stay apart. | Part 4; Part 5, experiment E-1 | — |
| ADR 0017 | One turn is one run of the V3 pipeline | The V3 pipeline stays in full. Its input is a request of the client. Its output is text or a tool call of the client. | Part 3a; Part 4, section 4.3 | — |
| ADR 0018 | The turn verifier gives a number from 0 to 1 | The checked facts first, then the self-check. The verifier generates no text. It is a ready model, with no training on benchmark runs and no fit on install. The number drives the route, the selection and the end of the turn. | Part 3c | — |
| ADR 0019 | The transcript of the client is the source of the session state | The session store. The reconcile rules. The task boundary. The work state. | Part 3, section 3.4; Part 3a, section 3a.5; Part 3b | — |
| ADR 0020 | ATLAS selects what the model sees in one turn | The request packet. Masking. Recall on a miss. The context limit that the client must assume. | Part 3b; Part 3, section 3.12 | — |
| ADR 0021 | A client is a data file | The client profile. The client tiers. A new client needs a data file and a recorded test, not new gate code. The drift watch. | Part 2, section 2.7 | — |
| ADR 0022 | The public interface: the routes, the API key and the commands | The public routes. One file with the event format and its version. The API key on each request. The commands, with `atlas serve` and `atlas connect`. | Part 2a, sections 2a.4 to 2a.6; Part 3, section 3.14 | — |
| ADR 0023 | The interfaces are optional clients of the endpoint | The three layers. The core builds without the folder `clients/`, and it does not start an interface. The two functions of the terminal interface. The limits of the test chat. The extensions. | Part 2a | — |
| ADR 0024 | A mechanism enters only with a measured gain | Each mechanism has a switch and a measurement alone. The entry rule. The gates. | Part 4, section 4.5; Part 5 | — |

**The rules for the records.**

- The owner ordered on 2026-11-17 many records, so that an external contributor understands the change of the architecture.
- One record is for one decision that a contributor can question alone. A record is short: the context, the decision, the options that lost, the result.
  It links the part of this plan that has the evidence.
- The request for ADR 0013 opens in part 1 of the hand-over. Each other request opens in Phase 1. So the comment periods run during Phase 1.
- A record is accepted only after Gate G0 gives GO or NO DIFFERENCE, because a STOP result goes to the owner.
- ADR 0018 is accepted after the first experiment of item 2.14 has a written result. ADR 0023 does not wait for research item X1. The form of the harness of an extension gets a record of its own after X1.
- One page, `docs/architecture/README.md`, shows release 4.0 in one diagram, and it links each record. A contributor reads this page first. `CONTRIBUTING.md` links it.
- An earlier draft of this plan put the engine contract and the loop into ADR 0013. After the owner's order, each one has its own record.

## 8.8 The work breakdown

Sizes: S is one pull request. M is two to five. L is more than five.

| # | Phase | Work item | Size | Output | Done when |
|---|---|---|---|---|---|
| 0.0 | 0 | The run harness and the grader | M | One command that runs a task list in an arm and writes one result row for each run. The limit of a run is in turns and tokens, so that the speed of the engine does not change a result. The harness stores each request. After each request, it copies the work folder and runs the hidden check on the copy (set T3 of Part 3c, section 3c.5). It counts the errors of the check itself apart from a failed check. | Its self-test passes: a known-good and a known-bad workspace get the correct grade. It is reviewed and merged. |
| 0.1 | 0 | The task specification | S | The document of Part 7, section 7.4: task form, hidden check, strata, difficulty properties. | Merged before the first task is written. |
| 0.2 | 0 | The development split: 24 tasks in three strata, 4 of them session scripts, calibrated | M | 24 task folders, each with a reference solution. | Each reference solution passes its hidden check. The bare arm passes 20 to 60 %. |
| 0.3 | 0 | The prototype endpoint with the three arms | M | Throwaway code outside the product. | The acceptance check of Part 5, P0-5 passes. |
| 0.4 | 0 | The calibration, P0-5 and the Gate G0 report | M | The report of Part 5, section 5.5. | The gate rule gives one of its three results. |
| 0.5 | 0 | P0-1, P0-2, P0-3, P0-6 and P0-7. P0-4 only after GO. The replay of the next-step table on the recorded sessions, on a CPU. | M | One written result for each experiment. | Each result names its decision rule and its number. |
| 1.1 | 1 | Record the baseline (step 0 of Part 6) | S | Test counts, CI times and the check table, in one file. | The file is merged. |
| 1.3 | 1 | Delete observe-only code (step 2) | S | `candidate_feasibility.go` and its two call sites are gone. | The proxy tests pass. |
| 1.4 | 1 | Merge the open proxy pull requests, then the move of the loop (#1052, step 3) | M | The loop is in one package. | No logic change: the proxy tests pass with no change of a test. |
| 1.5 | 1 | Extract the reused leaf code (#265, step 4) | M | `task_tier.go`, `server_events.go` and `evidence_staging_contract.go` in packages that do not import the loop. | A CI check fails on an import of the loop package. |
| 1.7 | 1 | The paper check (Part 6, section 6.6) | S | A table of the 15 rows with "fact present: yes or no". | The result is written into the plan folder. |
| 1.8 | 1 | Stock llama.cpp without the patch in the default image, the engine conformance suite, and experiment E-1 for the pin | M | The image and the suite. | Gate G1, line 3. |
| 1.9 | 1 | The replay of the text check for the loop detector, on the #261 streams. L1 is done. L2 does not run. | S | One written result. | The result is in the record of the loop detector. |
| 1.10 | 1 | Code-health limits for the kept services (#267, #980, #976, #977, #981) | M | One pull request for each issue. | The exception lists for kept code are empty. |
| 1.11 | 1 | The requests for comment for the 12 records of section 8.7, and the page `docs/architecture/README.md` | M | 12 issues, then 12 records and the page. | The comment period of ADR 0013 is complete. Acceptance is by the rules of section 8.7. |
| 1.12 | 1 to 3 | The confirmation split, by an author outside the Level 2 work | L | About 200 candidate tasks, then 160 main tasks and the regression group. | Frozen and hashed before Gate G3. |
| 2.0 | 2 | Version line: 3.2.0 becomes 4.0.0. | S | One pull request. | No file names 3.2.0 as a future release. |
| 2.1 | 2 | `openai`: types and the stream writer, with the live thinking and the keepalive | M | The package. | Protocol conformance job passes. |
| 2.2 | 2 | `transcript`: messages to facts, each with a task number and a request number | M | The package. | Transcript derivation job passes. |
| 2.3 | 2 | `session`: the store and the reconcile rules | M | The package. | A test for each reconcile rule. |
| 2.4 | 2 | Level 0 and the failure table | M | The handler. | A test for each failure row. |
| 2.5a | 2 | Level 1: masking | M | The mechanism with its switch. | The P0-2 screen, run again on the product code, shows no harm. |
| 2.5b | 2 | Level 1: form gates and repair | M | The mechanism with its switch. | Each invalid call of the recorded set is repaired or reported. |
| 2.5c | 2 | Level 1: loop gates | S | The mechanism with its switch. | A replay test of recorded loops. |
| 2.5d | 2 | The Level 1 check of Gate G2 | S | One run of the development split. | Gate G2, line 5. |
| 2.6 | 2 | The second command, the compose profiles, the import rule job, the jobs "Pipeline connections" and "Name guard" (Part 6, section 6.11) | M | The command and the profiles. | The endpoint profile has no workspace bind. |
| 2.7 | 2 | The scratch route with a files payload | S | The route. | Scratch isolation job passes. |
| 2.8 | 2 | The lens and the steering vector leave the default install. The lens, its code, its data and each connection are deleted (Part 6, section 6.11). V3 loses its lens calls, and the number of candidates gets the signals of the turn. The 3.x agent loop leaves in the same series (D2). The terminal interface and the extensions lose their code that drives the loop. | L | The series of pull requests. The compose change. The docs change. ADR 0014. | The default install starts the engine, the endpoint, the V3 service and the scratch sandbox. No product code imports the lens. After the series, each interface builds, and the terminal interface passes step T1 (Part 2a, section 2a.7). |
| 2.9 | 2 | Install, and the commands of Part 2a, section 2a.5: `atlas serve`, `atlas connect`, `atlas key`, `atlas doctor`. The API key. The guide | M | The commands. The guide "Use ATLAS with a client" (first example: OpenCode). | The install test runs the guide with no terminal and no interface: `atlas serve`, `atlas connect opencode`, then one client run. A request with a wrong key gets the status 401 with the fix in the message. A test writes and removes the entry on a copy of a client configuration: each other key stays the same byte for byte, and a file with comments is not written. A test shows that `/events` and `/v1/models` give the status 401 without the key, and that `/health` gives 200. |
| 2.10 | 2 | The nightly client smoke test and drift watch. The nightly run with the real engine on the dev server. One live task with a second client that has only a profile file (Part 2, section 2.7). | S | One workflow. | With a changed tool name in a test profile, it opens an issue. |
| 2.11 | 2 | Reference-client suites behind path filters | S | The workflow change. | An endpoint change does not run them. |
| 2.12 | 2 | The verifier bench (experiment L3), with job 4: the turn verifier (Part 3c). Step A of Part 3c, section 3c.6 runs before it, on a CPU. | M | The candidates with labels, one score file for each arm, and a written result. | The turn verifier passes the rules of Part 5, experiment L3 and of Part 3c, section 3c.6, step B. If it does not pass, the factory stops the verifier work and reports to the owner. |
| 2.13 | 2 | The V3 connection: a flag and a telemetry event for each stage, the first reply as the probe, the result "no replacement", a start stage with the failures of the turn, the count check before each model call, the thinking tokens of each stage as a stream to the endpoint, the package `candidates` (Part 4, section 4.3) | L | The changed V3 service and the package. | The flow test passes in the job "Pipeline connections": a correct first reply costs zero more model calls, and each seeded defect reaches its stage. With a fake engine at two speeds, the number of model calls of one request is the same. |
| 2.14 | 2 | The turn verifier in the endpoint: the package `verifier` (Part 6), the route by p, the record of each p (Part 3c, sections 3c.3 and 3c.4). First, experiment One on the statement for a step (Part 3c, section 3c.10). Experiment Two ran on 2026-11-17. Entry condition: the registered test of Part 3c, section 3c.10 passed, or the owner decided to continue. It was met on 2026-11-17: part 1 passed, and part 2 did not fail. | M | The package and its events. The written result of experiment One. | The job "Verifier flow" passes (Part 6, section 6.8). The replay on the Phase 0 records gives the share of turns that the rule "a checked run passed after the last change" ends correctly. |
| 2.15 | 2 | The modular rule (Part 2a, sections 2a.3 to 2a.5): one file with the event format, and a core that does not start an interface | M | The format file with its contract test. The CI job with the folder `clients/` absent; the same job fails when a file in `clients/` imports code of the core. The command `atlas` without the start of the terminal interface and without `atlas tui`. | The endpoint and the commands build and pass with the folder `clients/` absent. `atlas` with no argument prints the state and the list of the commands, with no terminal. |
| 2.16 | 2 | `atlas doctor --live`, `atlas record` and the test chat (Part 2a, sections 2a.5 and 2a.7) | M | Two commands. The test chat with its 3 file tools. | With no interface, `atlas doctor --live` tells if one request passes each stage. A test shows that `atlas chat` cannot list, read or write a file out of its temporary directory. For one recorded session, `atlas record` shows each stage, each candidate, each p and each checked fact of each turn. |
| 2.17 | 2, auxiliary | The terminal interface as a plugin (Part 2a, section 2a.7): the debug view and the display of the test chat | M | The terminal interface with its own build, its own install step and its own start. The debug view. The display of the test chat. | The terminal interface uses only the public routes and the commands. For one recorded session, the debug view shows the data of `atlas record`. The release of the core does not wait for this item. |
| 2.18 | 3, auxiliary | The extensions, step 1: the connection, the state, the debug view and the test chat. Research item X1 (Part 2a, section 2a.8) | M | Two extensions with the functions of the commands. One written result of X1 for each editor. | Each extension works with the endpoint of release 4.0 and calls no route of the 3.x agent loop. The result of X1 names the form of the harness for each editor: the harness core, or a loop in the language of the extension. |
| 2.19 | 3 or 4, auxiliary | The harness of each extension, by the result of X1 (Part 2a, section 2a.8) | L | The harness of the VS Code extension and of the JetBrains extension. | One task with a file edit passes in each editor against the endpoint. The release of the core does not wait for this item (Part 2a, section 2a.8). |
| 3.0 | 3 | 12 new development tasks, 8 of them session scripts | S | 12 task folders. | Each reference solution passes its hidden check. |
| 3.1 | 3 | `toolmap` and the OpenCode profile | M | The package and one data file. | Tool names appear in profile data only. |
| 3.2 | 3 | One item for each GATED mechanism, in the order of Phase 0 | L (about nine items of size M) | The mechanism with its switch, and its registered measure. | A written result by the rule of section 8.2. Code with no gain is deleted. |
| 3.2a | 1 to 3 | Experiments C1 (step 1: the test replay on new sessions) and R1: replays on a CPU | S | Two written results. The labels of 40 tasks or more. | Each result names its decision rule and its number (Part 5, section 5.7). |
| 3.2b | 3 | `relevance` and `turnpolicy`; the session index and the rank of regions with their switch; C1, step 2 | M | Two packages. One written result. | The rule of C1, step 2. If "Full method" does not beat "Layer 1", the rank is deleted. |
| 3.2c | 3 | The repair of each V3 stage (Part 4, section 4.3), and experiment V1 | L | Each stage with its seeded test. One written result. | The rule of V1 (Part 5, section 5.7). |
| 3.3 | 3 | The run harness gets the endpoint arm of the product | S | A change of item 0.0. | One command runs both arms on a task list. |
| 3.4 | 3 | The switch matrix job | S | One CI job. | Both positions of each switch pass. |
| 4.1 | 4 | The quality standard: one item for each section of Part 6, section 6.9 | L | A table with one evidence link for each line. | Gate G4, line 1. |
| 4.2 | 4 | The release candidate and the soak | M | A tagged candidate and a soak log. | 3 days with no blocking defect. |
| 4.3 | 4 | The registration | S | The file of Part 7, section 7.7. | Merged before the first confirmation run. |
| 4.4 | 4 | The proof run and the report | L | The files of Part 7, section 7.11. | Gate G4, lines 2 and 3. |
| 5.1 | 5 | Documents, the upgrade guide, the changelog, signed release | M | The release. | Release 4.0.0 is published. |

Items 1.2 and 1.6 of the first draft are gone. After decision D2 of 2026-11-17, item 2.0 does not delete the extensions. The facts structure is not in 4.0.

The factory can divide an item more. It does not join items, and it does not change the order across a gate.

## 8.9 How the factory decides, and what goes to the owner

**The rule (owner, 2026-11-26).** The owner's part is the plan. The factory does the plan to its end, and it does not wait for the owner.
The owner gets few messages. A decision comes from the recommendations of the plan, and from what is best for the users and the contributors of ATLAS.

**How the factory decides a point that the plan leaves open.** Use the first line that applies.

1. A fixed rule or a decision of the owner applies (README, section 5, and the rules in each part). Obey it.
2. The plan gives a recommendation or a reading of the author. Use it.
   A point with the mark "OPEN for the owner" and a reading of the author does not stop the work.
3. If not, choose the option that is best for the users and the contributors of ATLAS. The goals, the non-goals and the anti-goals of Part 2 are the measure.
4. If two options are equal, choose the one that keeps the code easy to read and that is easiest to undo.

The factory records each such decision. A decision on the architecture gets an architecture decision record (section 8.7).
Each other decision gets one paragraph in its issue or its pull request: the options, the choice and the reason.
Then the factory continues. The owner can change each decision later.

Evidence stays the measure. If a result disagrees with the plan, the factory changes the plan, not the result. It reports a null result in plain words.

**Items that wait for the owner.** Only these items wait. The work that does not depend on the item continues.

| # | Item | Where |
|---|---|---|
| 1 | A change of a fixed rule of the owner, or of a decision D1 to D5. Examples: the deletion of a V3 stage, a time limit for a request, a new required part. | README, section 5 |
| 2 | Money above the limit of 150 US dollars for rented cards. | Part 7, section 7.8 |
| 3 | Gate G0 gives STOP. | Section 8.3 |
| 4 | The turn verifier does not pass its bench. The plan has no second design for the end of a turn. | Part 3c, section 3c.6 |
| 5 | Gate G4 fails a second time. | Section 8.3 |
| 6 | The authorization of release 4.0.0. | Section 8.2, Phase 5 |

**Actions of the owner at the start.** The owner approves the plan and sends the starter prompt.
The owner gives the notice to the maintainer of the extensions, and decides who leads the extension track (Part 2a, sections 2a.8 and 2a.12).

**Messages that do not wait.** The factory sends one short report at each gate, G0 to G4.
The report gives the result, the decisions of the factory since the last report, and the next step. No other message is necessary.

**The form of a message to the owner.** The first sentence tells the decision that the owner must make.
Then the message gives the item, the finding, each option with its effect, the recommendation and the next step.
