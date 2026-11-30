# Part 2: The product

Read [README.md](README.md) first. It defines the terms and the evidence labels.

---

## 2.1 The product in one sentence

ATLAS 4.0 is a local server that a coding client uses as its model, and that makes a small local model deliver more complete, correct work in that client.

## 2.2 The user and the value

**The user** runs a model of 7B to 14B on one GPU of 16 GB, and wants to use a coding client that the user already likes.

**Today that user has two options, and both are weak.**

1. Point the client at the bare engine. The client was made for large models. Its system prompt and tool definitions are long. The small model loses the task, repeats calls, writes invalid tool calls, and says "done" when the work is not done.
2. Use ATLAS 3.x. The user must then leave the client and use the ATLAS terminal interface, with ATLAS's own tools and permissions.

**The value of 4.0** is that the user keeps the client and gets a better result from the same model and the same GPU.
The user changes one configuration block: the address of the model, the API key and the context limit.

**What ATLAS adds between the client and the model:**

| The user sees | What ATLAS does | Part 3 |
|---|---|---|
| The model stays on the task in a long session. | It keeps the first request and each correction word for word. It removes old tool output. | 3.6, 3.7 |
| Fewer broken tool calls and fewer loops. | It checks each tool call before the client gets it, and repairs it with the exact error. | 3.9, 3.10 |
| A final reply that agrees with the facts. | It compares the final reply with what the commands in the session verified. | 3.11 |
| The client does not stop on a slow request. | It sends the headers at once. Then it sends the thinking of the model as it comes. | 3.12 |
| A record of what happened. | It writes what it changed on each turn, and one command prints it. | 3.13 |

Each line of this table is a hypothesis until Phase 0 and the proof run measure it. See Part 1, section 1.5.

## 2.3 The measure of success

**Definition.** The owner asked for a clear definition on 2026-11-26. The author wrote these words, and the owner did not approve them yet.
The definition adds no new check: the two conditions use the primary measure below.
Release 4.0 is a success only if these two conditions are true:

1. **The result that reaches the user is good.** A task counts as delivered only if its result is complete and correct. Hidden tests grade the result. The words of the model do not count: a final reply that claims success on failed work is a failure.
2. **ATLAS is better than the client and the model alone.** With the same client, model, engine and hardware, arm B delivers more such tasks than arm A. The floor is decision D5 (Part 7, section 7.12).

One condition alone is not success. A reply that the hidden tests fail does not count. The same rate of good results as arm A is not a gain.

The product has no hidden tests. There, the turn verifier judges each turn against the same aim: the output is good, and it agrees with the task of the user (Part 3c).

**Primary measure.** The rate of tasks that are delivered complete and correct, graded by hidden tests:

- arm A: client + bare engine + model;
- arm B: client + ATLAS 4.0 + the same engine + the same model;
- on the same hardware, with the same client version, under a declared limit for each task, in turns and tokens.

**Secondary measures.**

1. The false-completion rate: the share of failed tasks where the final reply claims success.
2. Wall time and tokens for each delivered task.
3. The rate of tasks where arm B is worse than arm A (harm).

**The release claim** is the measured difference with its interval, for each task class. Release 4.0 makes no claim that the proof run did not measure.

## 2.4 Goals

1. A user connects OpenCode to ATLAS with one configuration block and no change to the user's workflow.
2. ATLAS never makes a request fail that the bare engine could answer. One exception: a request with no API key or a wrong key gets the status 401 (Part 2a, section 2a.5).
3. Each mechanism is measured alone, and has a switch for the measurement.
4. A new client needs a data file (the client profile) and a recorded test, not new gate code.
5. The default image uses stock llama.cpp. An engine upgrade is a change of one pin.
6. A maintainer can read the endpoint code from the request handler to the reply in one sitting.

## 2.5 Non-goals for release 4.0

1. Tools of ATLAS's own. The client owns the tools. The test chat of Part 2a is a client: its 3 file tools are tools of that client, not of the endpoint. The harness of an extension (Part 2a, section 2a.8) is a client in the same way.
2. Access to the workspace. The endpoint reads no file of the user and runs no command of the user.
3. Permissions and undo. The client owns them. The harness of an extension is such a client.
4. The OpenAI Responses API. Codex CLI needs it, so Codex CLI is not a 4.0 client.
5. Service for many users on one server. The endpoint is for one user on one machine, as today.
6. More than one tier-1 pair. Each other client and model works at Level 1 or Level 0 until someone measures it.
7. New capability for the 3.x agent loop. It gets security fixes only, until its deletion (decision D2).
8. Fine-tuning a model.

## 2.6 Anti-goals

An anti-goal is a result that makes the release a failure, even if the proof run shows a gain.

1. A task class where ATLAS is worse than the bare engine, and the user cannot see it or turn it off.
2. A client update that breaks the user's session because a profile no longer matches.
3. A code path that is off by default and that nobody measures.
4. A special case for a benchmark task.
5. A required component with no measured gain.
6. A turn that hides from the user what ATLAS changed.

## 2.7 Client tiers

| Tier | Clients | What the release tests | Level |
|---|---|---|---|
| 1 | OpenCode (pinned version, and the newest version in a nightly job) | The proof run, the conformance suite, the drift watch. | Up to 2 |
| 2 | Clients with native tool calls on Chat Completions: Crush, Goose, Zed, Qwen Code, Cline | A recorded request of each client passes the generic conformance test. No proof run. | 1 |
| 3 | Any other Chat Completions client, for example Aider | Pass-through works. | 0 |
| Not supported | Codex CLI | — | — |

[LIT, code reading] The tier-2 list comes from the source code of the clients. No tier-2 client ran against ATLAS in this session.

**The endpoint is client-neutral.** The owner's direction of 2026-11-11: ATLAS is not exclusive to one client. OpenCode is the example, and the first client for development and tests.

- No code of the endpoint names a client. Each difference between clients is data in a client profile. The job "Name guard" checks this (Part 6, section 6.8).
- The acceptance of Phase 2 includes one live task with a second client of tier 2, with only a new profile file.
  If that task needs a code change in the endpoint, the profile format is wrong. The format then changes before the release.

A tier-2 client becomes tier-1 when it has a profile, a recorded conformance set and a measured gain.

## 2.8 What the user installs and sees

1. The install of 4.0 starts the engine and the endpoint. The command `atlas` stays for service start, `atlas doctor` and the request record. Part 2a has each command.
2. One command prints the configuration block for the client. ATLAS writes the configuration of the client only after a "yes" of the user, and only its own entry (Part 2a, section 2a.6).
3. The printed block sets the context limit that the client must assume. This keeps the client's own compaction away (Part 3, section 3.12).
4. The user starts the client and works as usual.
5. A user who wants the 3.x agent loop uses a 3.1.x release. Release 4.0 does not have the loop (decision D2 of 2026-11-17). The upgrade guide says this.
6. A user who wants no interface uses the commands only. `atlas serve` prints the base URL, the API key, the model id and the context limit (Part 2a, section 2a.5).

## 2.9 The two directions compared

The owner asked which direction has less risk for the goal "improve a model and use a CLI".

| Question | Continue the 3.x harness | The 4.0 endpoint |
|---|---|---|
| Who builds and maintains tools, permissions, shell policy, the terminal interface? | ATLAS. [RECORD] 34 % of the proxy code and 59 test files serve only this. | The client's project. |
| What does the user give up? | The client that the user likes. | Nothing. |
| What can ATLAS see? | All: file bytes, exit codes, the disk. | Only the transcript. [RECORD] Eleven kinds of fact are lost (`research/05-code-inventory.md`, section 2.4). |
| What can ATLAS control? | All: it can refuse, retry and verify before the user sees a result. | Only its own reply. It cannot stop the client or force a test run. |
| Recorded result so far | 3 of 72 against 1 of 72, with most failures from ATLAS's own guards. | None. |
| Main risk | The effort goes into the harness, and the harness itself causes failures. | The transcript does not hold enough for the checks that matter. A client update breaks a profile. |
| Cost to test the main risk | Already paid: block 1. | Low: Phase 0 with a throwaway prototype. |

[INFERENCE] The endpoint has less total risk, for three reasons.
First, its main risk can be tested for a small cost before the build, and the plan does this.
Second, it removes the code that caused most of the recorded failures.
Third, Phase 0 finds harm early: a STOP result comes before the factory builds the product, and the refactor steps before it stay useful.

The endpoint has one risk that 3.x does not have: ATLAS depends on programs that it does not control. Part 3 (levels, drift watch) and Part 9 treat this risk.

## 2.10 What the ATLAS name keeps

- The idea stays: better results from a small local model through work around the model, without training.
- The terminal interface and the two editor extensions stay as an extra, optional part (decision D2 of 2026-11-17).
  The terminal interface is a debug tool, with a display of the very small test harness.
  Each interface is separate from the core. The setup of a user is the commands, and nothing breaks when no interface is installed.
  The extensions stay mainly as harnesses, with a new design (Part 2a).
  The reasons of the owner are these. The terminal interface is the debug tool for the endpoint, and a later release can build on it.
  The extensions are harnesses for ATLAS in an editor, and the work on them continues. It is not deprecated.
  An interface that is separate from the core cannot break the core.
- The V3 pipeline stays in the product. Its input is a request of the client. Its output is the most probable answer: text, or a tool call of the client.
  One turn is one pipeline run, with one or more requests (Part 4, section 4.3).
  The Geometric Lens is removed. It has no return path (Part 4, section 4.1).
