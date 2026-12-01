# Part 3a: The flow of one turn, through the components

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part shows the expected behavior of ATLAS 4.0 as five diagrams. [Part 3](3-architecture.md) has the rule for each step.
[Part 3b](3b-session-task-turn.md) has the rules for the context of one turn.
The owner rejected the first two diagrams on 2026-11-11: they showed ATLAS as one box, and they did not name a component.
The diagrams of this version name the packages inside ATLAS, and the files and functions of today.

## 3a.1 How to read the diagrams

A sequence diagram shows participants and the messages between them, in the order of time.
A participant can be a full system, a package, a class or a function. The first version used full systems. This version uses the packages.
Each arrow is one call. Where a function exists today, the arrow gives its name.

The diagrams use Mermaid. GitHub shows them as pictures. The published page shows the same diagrams.

| Diagram | Question that it answers | Section |
|---|---|---|
| 1 | What are a session, a task and a turn? | 3a.2 |
| 2 | Through which files and functions does a task go today, in release 3.x? | 3a.2 |
| 3 | Through which packages does one turn go in release 4.0? | 3a.3 |
| 4 | How does ATLAS build the request packet from the session? | 3a.3 |
| 5 | How does the model know that a change has no check? | 3a.5 |

The example session has three tasks (Part 3b, section 3b.1). The current request is request 3 of task 3.

## 3a.2 The units, and the path of today

### Diagram 1: session, task and turn

```mermaid
flowchart TB
    subgraph S["Session: one conversation in the client"]
        direction TB
        subgraph T1["Task 1: Add slugify to text.py and make the tests pass"]
            direction LR
            A1["Request 1: read text.py"] --> A2["Request 2: edit text.py"] --> A3["Request 3: run pytest.<br/>The model selected it."] --> A4["Request 4: final reply"]
        end
        subgraph T2["Task 2: What does git stash do?"]
            direction LR
            B1["Request 1: final reply"]
        end
        subgraph T3["Task 3: Now use it in cli.py for the name option"]
            direction LR
            C1["Request 1: read cli.py"] --> C2["Request 2: read text.py"] --> C3["Request 3: the current request"]
        end
        T1 --> T2 --> T3
    end
    T3 -. "Turn scope: requests 1 and 2<br/>of task 3, word for word" .-> P["Request packet for the current request"]
    T3 -. "Task scope: the request and<br/>the task ledger of task 3" .-> P
    T1 -. "Session scope: the regions of task 1<br/>that hold the name text.py" .-> P
    T2 -. "Session scope: its user message<br/>and the regions that the rank chose" .-> P
    P --> M["The model writes one action"]
```

The model gets the request packet. It does not get the requests of task 1 and of task 2 word for word.

Each box is one request (corrected on 2026-11-18: the boxes had the label "Turn"). A turn is one pipeline run (Part 3b, section 3b.1).
In task 1, requests 1 to 3 are one turn. The result of `pytest` arrives with request 4. It has a pass, and p reaches the deliver threshold.
So that turn ends (Part 3c, section 3c.4, case 2). The reply to request 4 is the final reply. It is the next turn, and it has one request.

### Diagram 2: the path of one task today, in release 3.x

[RECORD] From the code at commit `fca6942`. In release 3.x, ATLAS owns the loop, the tools and the workspace. One request holds the full task.

```mermaid
%%{init: {"sequence": {"wrap": true, "actorMargin": 30, "width": 130}}}%%
sequenceDiagram
    autonumber
    actor U as User
    participant TUI as clients/tui
    participant SA as server_agent.go
    participant LP as loop.go, loop_turn.go
    participant MP as model_prompt.go
    participant MC as model_call.go, model_reply.go
    participant LS as llama-server
    participant LR as loop_results.go, tool_*.go
    participant WS as Workspace on disk
    participant V3 as v3-service
    participant SB as sandbox
    participant GL as geometric-lens

    U->>TUI: Types the task
    TUI->>SA: POST /v1/agent with the message and the last 40 text rows
    Note over SA: handleAgent: readAgentRequest, classifyAgentTier, seedPriorHistory, applyTaskContract
    SA->>LP: runAgentLoop(ctx, message)
    LP->>MP: openConversation: buildSystemPrompt reads project files from the disk
    LP->>V3: injectSymbolContext: definitions of the symbols that the message names
    loop Each turn, until a final reply passes the exit gates
        LP->>MP: trimMessages: keep the request, the newest file, the tail
        LP->>MC: takeModelTurn: callLLMConstrained
        MC->>LS: Messages, with a grammar for one tool call
        LS-->>MC: Reply
        MC-->>LP: extractModelResponse gives one wire.ModelResponse
        LP->>LR: runToolCall: dispatchToolCall
        alt A read, a shell command, or a write of a simple file
            LR->>WS: Run the tool
        else A write of a code file: classifyFileTier gives T2
            LR->>V3: writeFileThroughV3
            V3->>LS: Candidates. The function _allocate sets how many.
            V3->>SB: Run the tests that the model wrote
            V3->>GL: Score the candidates
            V3-->>LR: One file body
            LR->>WS: Write the file
        end
        LR-->>LP: Tool result. recordToolCall and recordPlanAdherence count repeats and plan steps.
        LP-->>TUI: Events
    end
    Note over LP: Final reply: gates_exit.go and gates_completion.go can send the reply back to the model
    LP-->>TUI: Final reply
    TUI-->>U: Shows the reply
```

**What changes in release 4.0.** The client takes the place of `clients/tui`, of the loop and of the tools. The workspace is on the side of the client.
The diagrams say "Client". The tests of this plan used OpenCode as the example client.
`geometric-lens` is deleted. `v3-service` and `sandbox` stay behind the endpoint: V3 is the candidate step, and the sandbox is its scratch sandbox ([Part 4](4-research-items.md), section 4.3). The files of the left side become the packages of diagram 3.

## 3a.3 One turn in release 4.0

### Diagram 3: one turn through the packages of the endpoint

The handler in `cmd/atlas-endpoint` calls one package after the other. Each package name is a folder below `services/proxy/internal/`.

```mermaid
%%{init: {"sequence": {"wrap": true, "actorMargin": 30, "width": 130}}}%%
sequenceDiagram
    autonumber
    participant OC as Client
    participant OA as openai
    participant H as cmd/atlas-endpoint
    participant TM as toolmap
    participant SE as session
    participant TR as transcript
    participant LE as ledger
    participant TP as turnpolicy
    participant CO as compiler
    participant RV as relevance
    participant MI as modelio
    participant EN as Engine
    participant GA as gates
    participant CA as V3 pipeline
    participant VE as verifier
    participant EV as events

    OC->>OA: POST /v1/chat/completions: full transcript, tool list, session header
    OA->>H: Typed request
    OA-->>OC: HTTP headers at once. Then the thinking of the model as it comes.
    H->>TM: Which client? Which kind of request?
    TM-->>H: The profile of this client. An agent turn.
    H->>SE: Load the session of the header x-opencode-session
    SE-->>H: The selection of the task
    H->>TR: Messages to facts
    TR-->>H: Tasks, turns, tool calls, tool results
    H->>SE: Reconcile: a retry, a fork, or a compaction by the client?
    H->>LE: Build the task ledger, the state table and the file copies
    LE-->>H: Ledger of task 3. The state table. The copies of text.py and cli.py.
    H->>TP: Which level? How much compute?
    TP-->>H: Level 2. One candidate first.
    H->>CO: Build the request packet
    CO->>RV: Rank the regions of the old items for the working set of this turn
    RV-->>CO: 3 regions of task 1 that hold the name slugify. No superseded region.
    CO-->>H: Request packet in 8 parts
    H->>MI: Generate
    MI->>EN: Request packet
    EN-->>MI: Complete reply
    MI-->>H: Text and tool calls
    H->>RV: Which names of the output have no fact in the packet?
    RV-->>H: No miss. The facts of a miss enter the next packet.
    H->>GA: Fact checks: form, apply, syntax
    GA-->>H: Pass, or the exact error
    opt A check failed and budget remains: 2 repairs at most
        H->>MI: Repair call with the exact error
    end
    H->>VE: The checked facts of the ledger, and candidate 1
    VE->>MI: The self-check: one call of one token
    VE-->>H: p of candidate 1
    opt p is below the deliver threshold
        H->>CA: V3 makes candidates, tests, selects and repairs
        CA->>RV: The class of each target
        CA->>VE: Each candidate
        VE-->>CA: p of each candidate
        CA-->>H: The candidate with the highest p. The others go to the request record.
    end
    H->>OA: Write the tool call into the tool_calls field
    OA-->>OC: Stream: tool call edit(cli.py), finish_reason, usage
    H->>SE: Save the selection and the misses
    H->>EV: Request record
    Note over OC: The client asks for permission, runs the edit and sends the next request
```

**The packages.** "From" names the code of today that the package takes. [Part 6](6-code-ci-quality.md), section 6.4 has the layout.

| Package | Status | Job in the turn | From |
|---|---|---|---|
| `openai` | New | Reads the request. Writes the stream, the keepalive and the `tool_calls` field. | `handlePassthrough` in `main.go` only forwards. |
| `toolmap`, `profiles/clients/opencode.*` | New | The client profile: the kind of a request, the class of each tool, the parser for each result. | The idea of `internal/wire/tool_classification.go` (`ToolEffect`). |
| `session` | New | The store on disk, and the reconcile rules. | Nothing. Release 3.x has no session. |
| `transcript` | New | Messages to facts, each with a task number and a request number. | Nothing. |
| `ledger` | Moved | The task ledger, the state table and the file copies. | `gates_ledger.go`, `RecordFileRead` and `LastRead` in `loop_state.go`, `recordToolCall` in `loop_detectors.go`. |
| `taskcontract` | Exists | The obligations from the user messages. | `internal/taskcontract`, `task_intake.go`, `task_obligations.go`. |
| `turnpolicy` | Moved | The level and the compute. See the next table. | `task_tier.go`, `classifyFileTier` in `tools.go`. |
| `relevance` | New | The session index, the rank of regions, recall on a miss, the class of a target. | The idea of `targetsOverlap` in `plan_gates.go`. |
| `compiler` | New, with moved parts | Masking, and the request packet. | `estTokens`, `pinnedIndices` and `trimMessages` in `model_prompt.go`. |
| `modelio` | Moved | The client for the engine. The parser for the reply. | `model_call.go`, `model_reply.go`, `tool_schema.go`. |
| `gates` | Moved | The fact checks on a reply. | `gates.go`, `tool_args.go`. |
| `candidates` | New, small | The connection to the V3 service. It makes the V3 input from a request, and the answer for the client from the V3 result (Part 4, section 4.3). | Not the 15 `candidate_*.go` files. Those files control writes to the workspace of ATLAS. They stay in the frozen loop. |
| `events` | Moved | The request record. | `server_events.go`, `internal/wire/events.go`. |

The scratch syntax check is the route `/syntax-check` of the `sandbox` service. It exists. It gets a file body and no workspace.

### The level and the compute: the components of today

The step "select the level and the compute" has no single component today. Four functions decide parts of it.

| Function today | File | What it decides today | In release 4.0 |
|---|---|---|---|
| `classifyAgentTier` | `services/proxy/task_tier.go` | From the text of the message: conversation (T0) or work. The tiers T1 to T3 cause the same behavior. | Kept in `turnpolicy`, as the kind of a task. A conversation task has no obligation, no check and no completion note. |
| `TierMaxTurns` | `services/proxy/loop_state.go` | A limit of 12 turns for T0. No limit for the other tiers. | Not kept. The client owns the loop. |
| `classifyFileTier` | `services/proxy/tools.go` | For each write: a simple file (configuration, data, a short script) or a code file. A code file goes through V3. | Kept in `turnpolicy`. The syntax check and the V3 pipeline apply to a code file only. |
| `_allocate`, with the gate in `stages/cxgx_gate.py` | `services/v3-service/pipeline.py` | The number of candidates and the token budget, from lens scores of a first candidate and from the clock. | Stays in V3. The difficulty route of 3a.4 takes the place of the lens score (Part 4, section 4.3). |

In release 4.0, `turnpolicy` gives one answer for each request: the level (0, 1 or 2), the number of candidates (1 or 3), and the number of repairs that remain.
The turn verifier decides the route after candidate 1 (Part 3c, section 3c.3). The model starts each check at the client (section 3a.5).

### The tool call: who does what

The first version said "Map each tool call to the schema of the client". That sentence was not clear. The rule is this:

1. The client sends its tool list in each request, in the field `tools`. Each tool has a name and a JSON schema. [MEASURED] OpenCode sends 12 tools.
2. The model writes a tool call in its reply: a tool name and arguments.
3. ATLAS checks the name and the arguments against the schema that the client sent. ATLAS writes the call into the field `tool_calls` of the reply. This is the standard field of the interface.
4. The client reads the field, asks the user for permission, runs the tool, and sends the result in the next request.

ATLAS runs no tool. ATLAS has no workspace.
A conversion is necessary only for two GATED mechanisms: the short tool view (the model sees shorter tool texts) and the plain-text body channel (the model writes a file as plain text).
In each case, the model writes the tool call. ATLAS writes no tool call of its own (3a.5).

### Diagram 4: how ATLAS builds the request packet

```mermaid
flowchart LR
    IN["Request from the client:<br/>the full transcript<br/>of tasks 1, 2 and 3"] --> TR["transcript:<br/>facts with a task number<br/>and a request number"]
    ST[("session store on disk:<br/>the selection of the task.<br/>Never sent to the model.")] <--> LE
    TR --> LE["ledger:<br/>task ledger, state table,<br/>file copies"]
    TR --> IX["relevance: the session index.<br/>One item for each turn,<br/>word for word"]
    TR --> P2["2. Session rules: Never change the tests."]
    TR --> P3["3. Session map: each user message,<br/>word for word"]
    TR --> P5["5. The request of task 3, word for word"]
    TR --> P8["8. Turn scope: the last K turns, word for word"]
    LE --> P6["6. State table and task ledger"]
    LE --> P7["7. File copies of the working set"]
    LE -->|"the working set is the query"| RK{"relevance: rank the regions<br/>of the old items"}
    IX --> RK
    RK -->|"the best regions"| P4["4. Selected cards and regions"]
    RK -->|"the others, and each superseded region"| NO["Stay in the index only"]
    P1["1. System text and tool view"] --> PK["compiler: the request packet,<br/>parts 1 to 8,<br/>each with a token budget"]
    P2 --> PK
    P3 --> PK
    P4 --> PK
    P5 --> PK
    P6 --> PK
    P7 --> PK
    P8 --> PK
    PK --> EN["modelio: the engine"]
    EN -->|"the output uses a name<br/>with no fact in the packet"| MS["relevance: recall on a miss"]
    MS -.->|"the fact enters the next packet"| P4
```

The transcript on the left grows with each task. The request packet on the right has a token budget for each part.
ATLAS builds the index, the state table and the file copies from the transcript of each request. They need no database.
Part 3b, sections 3b.4 to 3b.7 have the rules, and the first measurement on real sessions.

## 3a.4 How ATLAS verifies a candidate

**The limit that decides the design.** Only a run of the code proves that the code works.
ATLAS cannot run a candidate, because the client owns the workspace (Part 3, section 3.1, rules 1 and 2).

**The principle: the client first.** If the client can run a check, the client runs it. ATLAS builds no second tool runner.
ATLAS keeps only the checks that need no workspace and that cost less than one round trip to the client.

| # | Source | What it can show | When | Status |
|---|---|---|---|---|
| 1 | Facts that ATLAS checks itself | The call has a valid form. The edit applies to the known file text. The file after the edit parses. | Before delivery | BASE (form). GATED (apply, syntax). |
| 2 | Relatedness | The target of the action is in the task, in a linked earlier task, or in a tool result of the task (Part 3b, section 3b.8). | Before delivery | The record: BASE. The rank: GATED, with the candidate step. |
| 3 | Agreement between candidates | Several samples of the model chose the same action. | Before delivery, with 3 candidates | GATED |
| 4 | A learned score | A number that tells how probable a correct candidate is. | Before delivery | GATED. The turn verifier of Part 3c is this score: the checked facts, then the self-check of the main model. |
| 5 | A run by the client | The edit applied. The check command passed, or it failed with this error. | After delivery. The model starts the run. The work state shows the model which change has no run (3a.5). | BASE (repair with the real error). GATED (the work state). |

**What the evidence says about each source.**

- [LIT] A run is the only selection signal with consistent gains (`research/02-test-time-compute-and-selection.md`, section 2).
- [LIT] A score without a run gives 0 to 5 points of selection gain for models of 7 to 8B.
- [MEASURED] On 314 stored candidates of the default model, a probe on the hidden states found failing tasks with an AUROC of 0.73. The code length alone gave 0.71. A model of 0.8B without training gave 0.54 (Part 4, section 4.1).
- [LIT] A score from hidden states is weak inside one task. Under a change of language its AUROC is 0.58 to 0.64 inside a task, against 0.67 to 0.81 over all tasks (arXiv 2611.07876).
  A probe that sees only the problem text reaches 0.89 over all tasks. So such a score tells the risk of a task. It does not select well between the candidates of one task.
- No source measures relatedness as a selection signal. Experiment R1 measures it on recorded runs (Part 5, section 5.7).

So sources 1 to 4 only give the order of the candidates before delivery. Source 5 tells if the work passes.
The plan does not count on sources 2 and 3 for the gain of release 4.0.
Changed on 2026-11-17: source 4 drives the route and the selection (the owner's direction of 2026-11-16; Part 3c, section 3c.3).
[HYPOTHESIS] The self-check gives a gain there. The evidence above is against a large gain, so the test of Part 3c, section 3c.10 runs before the build.

**The candidate step is the V3 pipeline** (owner decision of 2026-11-11). Part 4, section 4.3 has each stage and its change. The rules below are the rules of V3 in a turn.

1. The model makes one answer to the request of the client. ATLAS does not send it yet. This answer is candidate 1 (V3 calls it the probe).
   Only this answer shows if the turn writes a code file.
   An answer that passes its checks and has a p at or above the deliver threshold is delivered. The one-token self-check is the only added model call.
2. **The difficulty route.** For each answer of the model, before its delivery, the turn verifier decides the number of candidates: 1 or 3. A candidate is one answer: text, or a call of any tool.
   The sandbox stage applies only to a candidate that writes a code file (`classifyFileTier`).
   An easy answer keeps candidate 1. A hard answer gets 3 candidates in the same request. An answer is hard in two cases:
   - p of candidate 1 is below the deliver threshold of the turn verifier (Part 3c, section 3c.3);
   - candidate 1 fails a response gate or the scratch sandbox.
   Closed on 2026-11-17: the signals "the file is new" and "the change is large" are deleted. The test of Part 3c, section 3c.10 and experiment V1 measure the route by p.
   A turn that is open after a failure at the client does not start at the candidates again. It goes to its next stage (rule 5).
3. V3 then makes 3 candidates in total, with PlanSearch and DivSampling, from the same request packet.
   [INFERENCE] A further candidate costs its output tokens only, because the engine reuses the cached prompt.
4. **The selection**, in this order (changed on 2026-11-17: the turn verifier selects):
   1. Remove each candidate that fails a fact check (source 1).
   2. The candidate with the highest p of the turn verifier comes first (source 4).
   3. Between candidates with an equal p, a candidate in a group of 2 or more equal candidates comes first (source 3). "Equal" means the same tool, the same path, and the same file text after the edit, without white space at line ends.
   4. Then the candidate that was made first.
   Relatedness (source 2) does not change the order. ATLAS records it for each candidate. Experiments R1 and V1 measure if source 2 or source 3 adds a gain as an input of the verifier.
5. ATLAS delivers the first candidate of the selection, if its p is at or above the deliver threshold. If not, the request goes to its next stage (Part 3c, section 3c.3).
   The other candidates go into the request record.
   If no candidate passes its checks, the PR-CoT stage repairs with the exact error.
   **After the delivery,** the client runs the call. The result comes back in a later request of the same turn. One turn is one pipeline run (Part 4, section 4.3).
   A failure moves the turn to its next stage: PR-CoT repair, then the Refinement Loop, then 3 new candidates with the line "Use a different approach than the failed attempts."
   The turn ends by the rules of Part 3c, section 3c.4.
6. **No trial by the client in release 4.0** (LATER). The second version of this plan sent candidate 2 or 3 as a sub-turn after a failed check.
   This version does not. [INFERENCE] A stored candidate was made without the real error. A change of file text that the model did not write can confuse the model and the user.
   After a failed check, the model gets the real error and repairs (3a.5).
   Experiment V1 measures offline how often candidate 2 or 3 passes the check that candidate 1 failed. The benchmark harness runs these checks, not the product.
   The trial can enter a later release only if that rate is 1 of 10 or more (Part 5, section 5.7, V1).
7. A reply with several tool calls is checked call by call, in order. The known file text after call n is the input of the check for call n + 1.
8. No new candidate starts after the count limit of the request (Part 3, section 3.9). No time limit applies.
9. **Measure.** Experiment V1 gives the delivered tasks at equal wall time, and the share of each stage. A stage with no gain after its repair goes to the owner with the numbers (Part 4, section 4.3).

**The drift event.** Three turns in sequence whose targets are all `new` are one drift event. ATLAS records it (BASE, a count only).
A corrective line after a drift event is GATED: "The last 3 actions use no file and no command of the task. The task is: ...". It needs the result of experiment R1 first.

## 3a.5 The check of the work: the work state

[RECORD] False completion is the largest recorded defect: 21 of 22 for the bare model in block 1.
The third version of this plan had a check sub-turn. ATLAS held a final reply and sent a test command to the client, by a list of rules.
The owner's direction of 2026-11-11 (fourth reply): a rule set is too situational, and it does not solve the root problem.
The design must change the behavior through the context. The model must see what the turn truly needs. Then the model selects the check itself.

**The cause that this design assumes.** [INFERENCE] The model stops without a check because its context does not show that a change has no check.
In a long transcript, the edit and the last test run are far apart, and old results are cut. No test confirmed this cause. The measure below tests it.

**The work state** is a block of the state table (Part 3b, section 3b.5). The package `ledger` writes it from the tool results of the transcript. No model writes it.
It is in the packet of each request of the task. It holds facts only. It gives no instruction.

| Line of the work state | Source | Example |
|---|---|---|
| The request of the task, word for word | The last user message | "Add slugify to text.py and make the tests pass" |
| Each target that the request names, with its state | The request and the tool results | `text.py`: is there. `test_text.py`: no call showed it. |
| Each file that this task changed | The write results and the edit results | `text.py`: changed in request 2. No command ran after this change. |
| The last result of each command | The shell results | `pytest`: request 1, failed, before the change. First error line: `ImportError: cannot import name 'slugify'`. |
| A repeat | The ledger | The same call failed 2 times with the same error. |

The class of a command (test, build, type check, lint) comes from the existing package `internal/shellcmd`.
The outcome of a command comes from the result text. P0-1 measures if a rule can read it (Part 5, section 5.2).
If a rule cannot read it, the line gives the result text only, with no "passed" and no "failed".

**What ATLAS does not do.** ATLAS adds no turn. ATLAS holds no reply. ATLAS writes no tool call. The work state has no trigger and no limit, because it starts nothing.

**The owner's concern of 2026-11-11.** A check for each turn can test a thing that does not exist. It can also go into a loop, and then the model builds nothing.
With the work state, ATLAS starts no check, so ATLAS cannot cause these two failures. The target lines show the model which thing does not exist.
If the model starts a loop itself, the repeat line shows it to the model, and the loop detector applies as before.

### Diagram 5: the work state in one task

```mermaid
%%{init: {"sequence": {"wrap": true, "actorMargin": 30, "width": 130}}}%%
sequenceDiagram
    autonumber
    participant OC as Client
    participant WS as Tools and workspace
    participant AT as ATLAS endpoint
    participant EN as Engine

    OC->>AT: Request n, with the result of edit(text.py)
    Note over AT: ledger writes the work state. text.py changed in request 2. No command ran after this change.
    AT->>EN: Request 3. The request packet holds the work state.
    EN-->>AT: Reply. bash(pytest). The model selected the check.
    AT-->>OC: Tool call bash(pytest)
    OC->>WS: Run pytest
    WS-->>OC: The result text
    OC->>AT: Request n + 1, with the test result
    alt The check passed
        Note over AT: ledger. pytest passed in request 3, after the change.
        AT->>EN: Request 4
        EN-->>AT: The final reply
        AT-->>OC: The final reply
    else The check failed
        Note over AT: ledger. pytest failed in request 3. The first error line, word for word.
        AT->>EN: Request 4. The request packet holds the real error.
        EN-->>AT: Reply. edit(text.py), the repair
        AT-->>OC: Tool call edit(text.py)
    end
```

**The checks of a task, and who starts each one.**

| Check | Who starts it | Status |
|---|---|---|
| The errors of the language server in an edit result | The client, with each edit | BASE: the work state quotes them. P0-1 records if OpenCode sends them. |
| A test, a build, a type check or a lint command | The model, as a normal tool call | BASE for the repair with the real error. GATED for the work state. |
| The completion note in a final reply | ATLAS, by a rule on the ledger. The note is for the user. | GATED (Part 3, section 3.11) |

**The final reply.** ATLAS delivers one final reply for each request. Before the delivery, the turn verifier can send the answer through the stages of V3, in the same request (Part 3c, section 3c.3).
If a change has no command after it, the completion note tells the user so. ATLAS does not keep the reply for a later request.

**The measure, registered before the test.** One mechanism test of Phase 3 has two arms: the packet with the work state, and the packet without it.

- Primary: the share of delivered tasks, by the Phase 3 rule (Part 8, section 8.2).
- The mechanism measure: of the tasks with a write, the share that end while a change has no command after it.
- Second: the false-completion rate. The final reply claims success, and the hidden tests fail.
- Harm: the turns for each task, and the wall time. A model that runs the tests after each small edit shows here.

In P0-5, arm C holds the work state. Gate G0 thus gives a first look.

[MEASURED] A first count on the stored sessions of the owner's personal model: 5 tasks had a write, and 2 of them ended with no shell command after the last write.
The count is too small for a rate (`research/10-cap-and-controls.md`, section 4).

**If the test shows no gain.** The author reads the recorded turns of the failed tasks. Was the line in the packet? What did the model do next?
The answer changes the context: the wording of a line, its place in the packet, or its content. It adds no rule and no forced turn.
After two rounds with no gain, the plan states the measured rate as a limit of release 4.0. The check sub-turn then gets its own experiment.

**What release 4.0 does not build.**

- **The check sub-turn** is LATER. It needs a trigger and limits, and these are a rule set.
- **The evidence request** is deleted. It was a second call of the model with an instruction.
- **The hold of a final reply for a check** is deleted. ATLAS keeps no reply between two requests.

**Risks.**

- The model reads the line and does not act. The mechanism measure shows this.
- A wrong line. The work state knows only what the transcript shows (risk RA13). A command in a chain or in a script can hide a test run.
  A wrong line "no command ran" costs one more run of a check. A wrong line "passed" is worse, so "passed" needs a readable outcome.
- "A command ran after the change" does not show that the command tested the change. The line names the command, and the model and the user read it.
- The cost in tokens. [MEASURED] The state table had a mean of 153 tokens in the capped replay. The work state adds a few lines for each changed file.

The work state replaces the check sub-turn of the third version, and "the verification call" of the first version.

## 3a.6 Gaps that the diagrams showed

| # | Gap | State |
|---|---|---|
| 1 | The plan did not say how ATLAS verifies candidates. It only said "LATER". | Closed by 3a.4. The candidate step is a GATED mechanism of Phase 3. |
| 2 | The plan had no action against a final reply without evidence. It only had the note for the user. | Changed on 2026-11-11. The work state shows the model which change has no command after it (3a.5). ATLAS takes no action of its own. |
| 3 | The lens had no role in the flow, and no fair test before release 4.0. | Closed. The lens is removed (Part 4, section 4.1). The turn verifier of Part 3c drives the route and the selection. |
| 4 | A reply with several tool calls had no rule for the apply check. | Closed by rule 7 of 3a.4. OPEN: P0-1 counts how often the default model sends several calls. |
| 5 | The user sees no answer text while a request runs. With 3 candidates the wait is longer. | The user sees the thinking of the model live (Part 3, section 3.12). No time limit applies: the count limit of the stages ends the request. The user sees each check in the client, because the model starts it as a normal tool call. |
| 6 | A small scorer model needs memory beside the main model. Two slots of 32,768 tokens on 16 GB are not confirmed. | Closed for the verifier on 2026-11-17: the self-check uses the main model and needs no memory beside it. OPEN for the slots: P0-6 measures the free memory with two slots. |
| 7 | A subagent of the client is a second session and takes the second slot. | A stated limit. Candidates are thus made in series, not in parallel. |
| 8 | A check needs the outcome of a command, and the transcript has no structured exit code. | OPEN. P0-1 measures it. The work state needs it (3a.5). [MEASURED] The store of OpenCode 2.x holds the exit code of a shell call. It is not known if the request holds it. |
| 9 | The candidate step and the checks need the tool classes of a client profile. | A stated limit. They are Level 2 only. At Level 1, ATLAS has form checks and repair. |
| 10 | The plan sent each user message and each ledger entry of the session to the model. The prompt grew with the session. | Closed by Part 3b. [MEASURED] The first replay found 99 % of the needed names with a packet of 6,698 tokens (median). Experiment C1 tests it on new sessions. |
| 11 | The first diagrams showed ATLAS as one box. | Closed by diagrams 2 and 3. |
| 12 | The step "select the level and the compute" named no component. | Closed by the table in 3a.3. The package is `turnpolicy`. |
| 13 | "Map each tool call" was not clear. | Closed by "The tool call: who does what" in 3a.3. |
| 14 | A test run was the only strong check, and ATLAS could not start it. | Not closed. ATLAS starts no test run. The work state gives the model the facts to start it (3a.5). Relatedness is a new weak source before delivery. |
| 15 | The benchmark had no task with several user messages in one session. | Closed by the session scripts (Part 7, section 7.5). |
| 16 | The rules of Part 3b select by shared names. They cannot find a link by paraphrase. | OPEN. The first replay counted names only. Experiment C1 counts these cases. |
| 17 | A check after each edit can test a thing that does not exist, or go into a loop (the owner, 2026-11-11). | Closed by the design of 3a.5: ATLAS starts no check and has no check rules. The work state shows which target exists and which command already failed. |
| 18 | The trial of candidate 2 or 3 by the client changed files without the model. | Closed. The trial is LATER (3a.4, rule 6). Experiment V1 measures its value offline. |
| 19 | The Geometric Lens had no stated role in the context method or in relatedness. | Closed. It has no role there (Part 3b, section 3b.8). The lens is removed (Part 4, section 4.1). |
