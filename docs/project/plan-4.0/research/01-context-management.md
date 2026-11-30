# Context management for long-horizon coding agents: evidence review for ATLAS 4.0

Date of review: 2026-11-11.

## How to read this report

- **VERIFIED** means that I fetched the primary page for this research and the extract shows the claim.
- **VERIFIED (abstract)** means that I fetched only the arXiv abstract page.
- **UNVERIFIED** means that the claim comes from a search snippet or a secondary source.
- The fetch tool gives a machine summary of each page. Check each number against the paper before you publish it.
- "Small" means a model below 15B parameters. Most agent results are for larger models. Each entry says so.
- Each section separates **Observations** (what the sources measured) from **Inference** (my conclusions).

The design under review: ATLAS 4.0 is an OpenAI-compatible endpoint between a coding CLI and a small local model.
ATLAS does not forward the full history. ATLAS builds a ledger from the transcript and compiles a small prompt for
each turn: pinned request + ledger + last few turns + relevant file content.

## Short answer

1. The evidence that long input hurts small models is strong and direct (NoLiMa, "Lost in Multi-Turn", Chroma).
2. The evidence that a small managed context is **sufficient** for coding agents is good, but mostly for models of
   30B and larger (SWE-agent, "The Complexity Trap", the 2026 harness study arXiv:2609.20804).
3. The evidence that a compiled context is **better** than a managed long history is weak and indirect. I found no
   controlled test on a coding task with a model below 15B.
4. There is one clear negative result: context compression decreased scores by 3.9 to 4.9 points on a
   repository-generation benchmark (arXiv:2609.32459). The authors say that compression removed requirements,
   interface constraints and implementation state.
5. The cheap baseline to beat is observation masking. It matched LLM summarization on SWE-bench Verified at about
   half the cost of the raw agent.
6. I found no controlled comparison of harness-maintained deterministic state against model-maintained memory for
   coding agents with small models. The indirect evidence favors deterministic, incremental state.

---

## 1. Context degradation with length

### Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| NoLiMa, https://arxiv.org/html/2502.05167v3 | 2025 | Needle retrieval with no literal overlap between question and needle. Gemma 3 12B: 87.4 base, 74.7 at 1K, 61.8 at 2K, 39.9 at 4K, 27.4 at 8K, 7.3 at 32K. Llama 3.1 8B: 76.7 base, 44.1 at 4K, 14.2 at 32K. Gemma 3 4B: 73.6 base, 16.4 at 4K. Llama 3.3 70B: 97.3 base, 42.7 at 32K. "Effective length" (score above 85% of base) is 1K or less for each model below 15B. Total length, not needle position, is the main limit. One keyword distractor decreased the effective length of GPT-4o to 1K. | VERIFIED |
| LLMs Get Lost In Multi-Turn Conversation, https://arxiv.org/html/2505.06120v1 | 2025 | 15 models, 6 generation tasks (code, SQL, actions, math and others), more than 200,000 simulated conversations. The same information given across turns ("sharded") against one consolidated prompt ("concat"), as a percentage of the fully specified single prompt. Llama3.1-8B: concat 91.6, sharded 62.5. Phi-4: 99.0 against 61.7. OLMo-2-13B: 86.5 against 50.5. Average decrease 39% (the figure caption says 35%). The decrease is mostly unreliability (+112%), not aptitude (-16%). Repeating all earlier user information inside the same conversation recovers only a part: GPT-4o-mini sharded 50.4, recap 66.5, snowball 61.8, concat 84.4. Temperature 0 does not correct it. | VERIFIED |
| Chroma "Context Rot", https://www.trychroma.com/research/context-rot | 2025 | 18 models, including Qwen3-8B, Qwen3-32B and Qwen3-235B. Needle tasks with distractors, LongMemEval (about 113k tokens full against about 300 tokens focused), repeated-word copy. All models did significantly better on focused prompts. Distractors hurt more as length grows. A logically coherent haystack hurt more than a shuffled one. Qwen3-8B produced random or looping output from about 5,000 words in the copy task and did not attempt 4.21% of tasks. Numbers for each Qwen model are only in charts. | VERIFIED |
| Lost in the Middle, https://arxiv.org/abs/2307.03172 | 2023 | Multi-document question answering and key-value retrieval. Accuracy is best when the relevant text is at the start or the end, and decreases in the middle. | VERIFIED (abstract) |
| Anthropic, "Effective context engineering", https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | 2025 | Qualitative. Context is an "attention budget". Degradation is a gradient, not a cliff. No numbers. Frontier models only. | VERIFIED |
| SlopCodeBench, https://arxiv.org/abs/2603.24755 | 2026 | 15 coding agents extend their own code across 196 checkpoints. Best agent passes 14.8% of checkpoints. Structural erosion increases in 77% of trajectories. This measures code quality decay over iterations, not context length. Model sizes not in the abstract. | VERIFIED (abstract) |

### Inference

- For models below 15B, recall of facts that need an inference step fails within a few thousand tokens. This is
  the strongest quantitative support for a small prompt.
- NoLiMa is a hard case by design. Coding work often has literal overlap (file names, identifiers), so real
  degradation is probably less steep. I found no coding-specific length curve for a model below 15B.
- The multi-turn paper is the closest direct evidence for the ATLAS design. A consolidated single prompt recovers
  most of the loss for 8B to 14B models. A reminder appended to the same conversation recovers much less.
  This favors "compile a fresh prompt" over "append a recap to the long history".
- The multi-turn paper used an underspecified-instruction setup, not an agent with tools. The transfer to a tool
  loop is an inference.

---

## 2. Agent context strategies and measured results

### Observations: controlled comparisons

| Source | Year | What was measured | Status |
|---|---|---|---|
| SWE-agent, https://ar5iv.labs.arxiv.org/html/2405.15793 | 2024 | SWE-bench Lite, GPT-4 Turbo. Keep the last 5 observations and collapse each older one to one line: 18.0% resolved. Full history: 15.0%. The authors give two reasons: more interaction cycles, and it "avoids showing outdated file information". Frontier model only. | VERIFIED |
| The Complexity Trap (JetBrains Research), https://arxiv.org/html/2508.21433v3 | 2025 | SWE-agent on SWE-bench Verified, 500 instances, 250-turn limit. Models: Qwen3-32B, Qwen3-Coder 480B, Gemini 2.5 Flash. Smallest model is 32B. Observation masking (window M=10) and LLM summary (summarize 21 turns, keep 10) each cut cost by about 50%. Solve rates, raw / masking / summary: Qwen3-Coder 480B 53.4 / 54.8 / 53.8. Gemini 2.5 Flash 32.8 / 35.6 / 36.0. Qwen3-32B non-thinking 17.0 / 15.0 / 16.0. Gemini 2.5 Flash thinking 40.4 / 36.4 / 31.4 (a significant decrease). Observations are about 84% of the tokens of a turn. Summaries made trajectories about 15% longer. The authors think that a summary hides failure signals. On OpenHands the same window M=10 failed badly. M=58 was necessary. | VERIFIED |
| An Empirical Study of Harness Design for Coding Agents, https://arxiv.org/html/2609.20804v1 | 2026 | SWE-bench Verified and Terminal-Bench 2.1. Nemotron-3 30B, 120B, 550B and Mistral-Medium-3.5-128B. Smallest is 30B. Tiers: T0 no management, T1 rule-based elision, T2 elision plus a recall tool, T3 summary, T4 staged elision then summary. Budgets 32k to 128k. 30B on SWE-bench: 9.4% at 32k unmanaged, 20.6 to 23.8% at 32k managed, 24.8% at 128k unmanaged. Managed tiers had zero overflow failures. The gap between managed and unmanaged falls from 35.7 points at 32k to 2.7 at 128k. The recall tool gave no gain (mean -0.36 points). 56% of settings never called it. The heaviest user (30B, 32k) scored 3.4 points below elision only. Each setting ran once. | VERIFIED |
| Beyond the Model (NanoHarness), https://arxiv.org/html/2609.32459v1 | 2026 | ProgramBench (repository generation, 200 instances), Qwen3.7-Max and DeepSeek-V4-Pro (strong models, sizes not given). Adding context compression (350K budget, keep 20 messages) changed the score by -4.86 and -3.85 points. Prompt tokens fell 54% and 77%. A tool registry gave +4.57 and +3.54. Task-specific subagents gave +5.91 and +4.46. General subagents were negative. | VERIFIED |
| OpenHands condenser, https://openhands.dev/blog/openhands-context-condensensation-for-more-efficient-ai-agents | 2025 | A subset of SWE-bench Verified. Size and model not stated. 54% solved with the condenser, 53% without. Cost for each turn falls to less than half after condensation starts. The summary keeps goals, progress, remaining work, critical files and failing tests. Vendor result. | VERIFIED |
| ACE, https://arxiv.org/html/2510.04618v3 | 2025-2026 | AppWorld and finance tasks, DeepSeek-V3.1 (671B). No small model. "Context collapse": one full LLM rewrite reduced a playbook from 18,282 tokens to 122 tokens. Accuracy fell from 66.7 to 57.1, below the 63.7 baseline with no playbook. ACE uses itemized entries with IDs and a non-LLM merge. AppWorld average 42.4 to 59.4. ACE is cross-task playbook learning, not within-task history management. | VERIFIED |
| MEM1, https://arxiv.org/abs/2506.15841 | 2025 | A 7B model trained with reinforcement learning to keep one compact internal state and discard the history each turn. On a 16-objective multi-hop question task: 3.5x the performance and 3.7x less memory than Qwen2.5-14B-Instruct. Question answering and web shopping, not coding. It needs training. | VERIFIED (abstract) |
| HiAgent, https://arxiv.org/abs/2408.09559 | 2024 | Subgoals as memory chunks. A finished subgoal is replaced by a summary. Success rate about 2x on five long-horizon tasks, 3.8 fewer steps on average. Models not named in the abstract. | VERIFIED (abstract) |
| Agentless, https://arxiv.org/abs/2407.01489 | 2024 | A fixed three-phase pipeline (localize, repair, validate) with a fresh prompt for each phase and no agent loop. 32.0% on SWE-bench Lite at $0.70 for each issue, the best open-source result at that time. | VERIFIED (abstract) |
| ACM: Agentic Context Management, https://arxiv.org/abs/2607.23809 | 2026 | The agent has context-edit tools and an external store, plus post-training. Search and coding tasks. No numbers in the abstract. | VERIFIED (abstract) |
| AgentFold, ACON, SWE-Pruner | 2025-2026 | SWE-Pruner: 23 to 54% fewer tokens on SWE-bench Verified with small performance change. AgentFold: about 7k tokens of context after 100 turns. | UNVERIFIED (search snippets) |
| MemGPT, https://arxiv.org/pdf/2310.08560 | 2023 | Deep memory retrieval accuracy 32.1% to 92.5% with GPT-4. Conversation memory, not coding. | UNVERIFIED (secondary summary) |
| Letta filesystem benchmark, https://www.letta.com/blog/benchmarking-ai-agent-memory | 2025 | A GPT-4o mini agent with plain file tools (grep, search, open) scored 74.0% on LoCoMo. Mem0 reported 68.5% for its graph memory. Vendor result, different setups. | VERIFIED |

### Observations: production practice and write-ups (mostly qualitative, frontier models)

| Source | Year | What it says | Status |
|---|---|---|---|
| Anthropic, "Effective context engineering" (URL in section 1) | 2025 | Three techniques: compaction, structured note-taking, sub-agents. Claude Code compaction summarizes the history and continues with the summary plus the five most recently accessed files. Tool-result clearing is the lightest form. Advice: maximize recall first, then precision. Sub-agents return summaries of 1,000 to 2,000 tokens. No measurements. | VERIFIED |
| Claude Code docs, https://code.claude.com/docs/en/how-claude-code-works | 2026 | "Detailed instructions from early in the conversation may be lost" in compaction. Put persistent rules in CLAUDE.md. Claude Code stops auto-compaction after some attempts when one large output refills the context ("thrashing error"). It adds a note when a file that the model read changes on disk. | VERIFIED |
| OpenCode config docs, https://opencode.ai/docs/config/ | 2026 | Options `compaction.auto`, `keep.tokens` (recent context kept, example 15000), `buffer` (free share before compaction, example 15%). Tool output cap, example 2000 lines or 51200 bytes. | VERIFIED |
| Codex CLI | 2026 | A local summary path for any provider and a remote compact endpoint for OpenAI models. Trigger at 80% or 90% of the window (sources disagree). | UNVERIFIED (third-party blogs) |
| Harness Engineering source-code study of eleven harnesses, https://arxiv.org/html/2609.00006v1 | 2026 | mini-SWE-agent: unbounded linear history. Aider: recursive summarization plus a ranked repo map. OpenHands: pluggable condensers. OpenCode: anchored, incremental summaries. Hermes: byte-stable prompt prefixes. No system retrieves code with vector embeddings. I did not read the body of its context-management section (page truncated). | VERIFIED (partly) |
| Manus, https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus | 2025 | Keep the context append-only for the cache. Use the file system as memory. Make compression restorable (keep the path or URL). Recite a `todo.md` at the end of the context. Keep failed actions and errors in context. Avoid uniform repeated patterns. A typical task is about 50 tool calls. No controlled measurements. | VERIFIED |
| Cognition, https://cognition.com/blog/dont-build-multi-agents | 2025 | "Share full agent traces, not just individual messages." "Actions carry implicit decisions." A dedicated compression model for long tasks is "hard to get right". Cognition fine-tuned a small model for it. No numbers. | VERIFIED |
| LangChain, https://www.langchain.com/blog/context-engineering-for-agents | 2025 | Taxonomy: write, select, compress, isolate. Failure names: context poisoning, distraction, confusion, clash. Numbers are quoted from other sources. | VERIFIED |
| Anthropic, "Effective harnesses for long-running agents", https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents | 2025 | Opus 4.5. See section 7. | VERIFIED |

### Which strategies win, and the reported failure modes

Observations:

- Masking or collapsing old tool output is equal to or better than LLM summarization in the two controlled coding
  studies, at lower complexity. Staged "elide first, summarize later" had the best cost profile in the 2026 study.
- Lost facts: compaction loses early instructions (Claude Code docs). Compression removed requirements and
  interface constraints (arXiv:2609.32459). A full LLM rewrite can collapse the state (ACE).
- Longer trajectories: summaries add about 15% more turns (Complexity Trap). Context management "extends
  trajectories without much changing agent behavior" (arXiv:2609.20804).
- Loops and repeated actions: the most common failure code in Magentic-One was "persistent-inefficient-actions".
  Manus reports pattern imitation when the context has many similar action-observation pairs.
- Model-initiated recall of removed content is rarely used and does not help (arXiv:2609.20804).
- The correct window size depends on the scaffold: M=10 on SWE-agent, M=58 on OpenHands (Complexity Trap).

Inference:

- No study shows that LLM summarization is worth its cost for coding agents. A ledger that the harness builds by
  rules is nearer to masking than to summarization, which is the favorable side of the evidence.
- The "last few turns" count in ATLAS is not a constant. Each CLI has a different turn granularity. Tune it for each CLI.

---

## 3. Structured state, ledgers and task contracts

### Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| Magentic-One, https://arxiv.org/html/2411.04468v1 | 2024 | GPT-4o and o1-preview. No small model. The orchestrator keeps a task ledger (facts, guesses, plan) and a progress ledger (five questions for each step: complete? loop? progress? next agent? instruction?). A stall counter above 2 causes a new plan. Replacing this orchestrator with a simple next-speaker selector decreased GAIA performance by 31%. The ablation removes ledgers, planning and loop detection together. The LLM writes the ledgers. Agents reset their context after each plan update. | VERIFIED |
| LongHorizon-Harness, https://arxiv.org/abs/2608.01964 | 2026 | Task state is kept outside execution and updated only with facts that an auditor verified in the environment. Manager, fresh-context executor, read-only auditor. Qwen 3.7-Plus: WeaveBench 51.8% to 80.7%, Terminal-Bench 2.1 69.7% to 77.2%. Claude Opus 4.7 on an OSWorld 2.0 subset: 20.0% to 34.3%. Large models only. | VERIFIED (abstract) |
| Beyond Memory: Progression of States (PoS), https://arxiv.org/html/2610.01415v1 | 2026 | Explicit belief state (entities, goal, knowledge gaps, achievement gaps) that the LLM proposes and a "sentinel" validates. Qwen3.7-Plus, Kimi-K3, GLM-5.3. No coding benchmark. PoS beat raw history, ACON, HiAgent and LongHorizon-Harness on all four benchmarks. Removing consistency validation cost 14.9 points on ALFWorld (Qwen). Total tokens rose 5.06x on one benchmark. "Trapping" (no progress) occurred in 53 to 74% of episodes on one benchmark. | VERIFIED |
| Empirical Study of Harness Design (URL in section 2) | 2026 | Planning ablation. Nemotron-3 30B on SWE-bench Verified: 25.2% with planning, 13.6% without. Without planning, 68.6% of runs ended with no edit and 58.4% stalled at localization. For the 550B model planning changed accuracy by -2.0 points and cut cost by about 30%. | VERIFIED |
| AgentFloor, https://arxiv.org/html/2605.00334 | 2026 | See section 5. A structured plan/execute/submit **prompt** decreased the score of each model tested (-5 to -33 points). | VERIFIED |
| Anthropic, "Effective harnesses" (URL in section 2) | 2025 | A feature list in JSON with a `passes` field, a progress file, and git. JSON was chosen because the model is less likely to change it wrongly than Markdown. Without the list, a later session saw progress and declared the project complete. Opus 4.5. Qualitative. | VERIFIED |
| LoopsBench, https://arxiv.org/html/2608.00267v2 | 2026 | 112 long tasks as dependency graphs with more than 5,300 units. Best configuration resolves 25.0%. Recorded plans recover only a part of the true prerequisite graph (edge F1 0.71 for Claude Code, 0.27 for mini-swe-agent). Regressions of completed units occur in all loop types. The authors conclude that completed obligations need explicit state tracking. Frontier models. | VERIFIED |
| ACE (URL in section 2) | 2025-2026 | Itemized entries with IDs, merged by non-LLM logic, avoid the collapse that a full LLM rewrite caused. | VERIFIED |
| Life-Harness, https://arxiv.org/html/2605.22166 | 2026 | The evolved harnesses keep task state in code (for example inventory, location and subgoal progress in ALFWorld). See section 5. | VERIFIED |
| EvoHarness-RL, https://arxiv.org/html/2608.05446v1 | 2026 | A rule-based belief tracker with no LLM call. Removing it caused severe decreases on ALFWorld. | UNVERIFIED (search snippet) |
| Plan-and-Act, https://arxiv.org/abs/2503.09572 | 2025 | Separate planner and executor for web navigation. 57.58% on WebArena-Lite (sources disagree on the number). Not coding. | UNVERIFIED (search snippet) |
| Todo-list tools | - | Manus and Anthropic describe todo recitation. I found no controlled ablation of a todo tool in a coding agent. | No source found |

### Does deterministic harness-maintained state beat model-maintained memory?

Observation: I found no controlled comparison of the two for coding agents, for any model size.

Inference from indirect evidence:

- For: a full LLM rewrite can collapse state (ACE). Weak models do not call recall or skill tools reliably
  (arXiv:2609.20804, arXiv:2605.30621). Validation of LLM-written state was worth up to 14.9 points (PoS).
  State updated only from verified environment facts gave large gains (LongHorizon-Harness).
- Against: the two best state methods (PoS, Magentic-One) let the LLM write the state. A rule-based ledger cannot
  record intent or a decision that is only implicit in an action (the Cognition point).
- Planning helps a weak model strongly as a harness mechanism (+11.6 points at 30B) but hurt as prompt text on a
  short abstract benchmark (AgentFloor). The two results use different tasks and step budgets. They are not a
  direct contradiction, but the plan part of the ledger needs its own test.

---

## 4. Retrieval for code context

### Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| Aider repo map, https://aider.chat/docs/repomap.html | 2023-2026 | A map of key classes and functions with signatures, selected by a graph ranking over file dependencies to fit a token budget. Default `--map-tokens` is 1k. The page gives no benchmark. The tree-sitter and PageRank details come from secondary sources. | VERIFIED (design), UNVERIFIED (internals) |
| Agent Retrieval Bench, https://arxiv.org/abs/2607.24882 | 2026 | 427 samples, 25 repositories. Lexical search, RepoMap, embedding models (Qwen3-Embedding-4B and 8B) and logged agent selections. No method wins everywhere. RepoMap had the best context yield at a budget of 8K tokens. Logged agent trajectories missed every gold file on 27 to 35% of samples. An agent seeded with retrieved context had better file F1 and explored less. | VERIFIED (abstract) |
| Harness Engineering source-code study (URL in section 2) | 2026 | None of the eleven production harnesses retrieves code with vector embeddings. They use ripgrep, glob, tree-sitter and context files. Aider is the only one with a ranked repo map. | VERIFIED |
| Augment talk notes, https://jxnl.co/writing/2025/09/11/why-grep-beat-embeddings-in-our-swe-bench-agent-lessons-from-augment/ | 2025 | "For SWE-bench tasks this was not the bottleneck - grep and find were sufficient." Agent persistence made up for weak tools. Embeddings still help for large codebases and unstructured content. Frontier models. No numbers. | VERIFIED |
| Is Grep All You Need?, https://arxiv.org/html/2605.15184v1 | 2026 | Conversation memory (LongMemEval, 116 questions), not code. Grep beat vector search for each harness and model when results were inline. The harness changed scores as much as the retriever: Claude Haiku 4.5 scored 83.6% in one harness and 55.2% in another with the same grep. | VERIFIED |
| Empirical Study of Harness Design (URL in section 2) | 2026 | Action space. Nemotron-3 30B: full structured tool set 25.2% against bash only 10.2% on SWE-bench Verified. About 66% of its bash-only Terminal-Bench runs ended after calls to tools that did not exist. The 550B model did better with bash only. | VERIFIED |
| CORE-Bench, https://arxiv.org/html/2606.11864 | 2026 | Embedding retrievers lose much performance on agentic code retrieval. | UNVERIFIED (search snippet) |

### Inference

- I found no study of agentic search against embedding retrieval for models below 15B.
- The nearest evidence says that a weak model explores badly: it stalls at localization without a plan and it calls
  tools that do not exist. A weak model probably gains more than a strong model from context that the harness selects.
- A ranked symbol map has measured value at a small token budget (8K). This fits the ATLAS prompt size.
- In ATLAS 4.0 the CLI owns the workspace. ATLAS sees only file content that is in the transcript. A repo map needs
  workspace access or a CLI that sends one (Aider does).

---

## 5. Harness-side mechanisms versus prompt instructions for small models

### The two papers that the ATLAS repository cites

Both papers exist. I could not search the ATLAS repository during this research, so I did not check how ATLAS words the citations.

**arXiv:2605.00334, AgentFloor** (Karmakar and Chatterjee, 1 May 2026). https://arxiv.org/abs/2605.00334. VERIFIED.

- What it is: a deterministic benchmark of 30 tasks in six tiers, over eight abstract tools. 16 open-weight models
  from 0.27B to 32B, plus GPT-5. 16,542 scored runs. Twelve of the models are below 15B.
- Result: small models match GPT-5 on short structured tool use. Best model below 15B (ministral-3:8b) 55.2% overall,
  GPT-5 59.9%. Tier E (long-horizon planning under persistent constraints, 8 to 12 tool calls): GPT-5 10%, best
  small model 16%. No model is reliable there.
- Interventions tested were **prompt** changes and budgets, not harness mechanisms. An explicit-submission prompt took
  one model on one task from 0/5 to 5/5 and did nothing for the others. A structured plan/execute/submit prompt
  decreased every model (gemma4:26b -5, nemotron-3-nano:4b -14, ministral-3:8b -33 points). Reasoning mode helped the
  32B and hurt the 8B and 14B Qwen3 models.
- What it does not measure: context length, history management, coding tasks, or a harness-side mechanism.
- Limits: five tasks for each tier, abstract tools, one frontier model.
- Correct use as a citation: "prompt instructions did not reliably fix long-horizon failures of small models, and a
  plan prompt made them worse". It is not evidence that a harness mechanism works.

**arXiv:2605.22166, Life-Harness** ("Adapting the Interface, Not the Model", Xu, Wen and Li, 21 May 2026, v3 15 October 2026).
https://arxiv.org/abs/2605.22166. VERIFIED.

- What it is: a runtime harness with four layers, built by an LLM (GPT-5.5) from failed training trajectories and then
  frozen. Layers: environment contract (text added to tool descriptions), procedural skills (retrieved with BM25),
  action realization (check, repair or block each action before execution), trajectory regulation (detect repetition,
  stagnation and budget use, then send a corrective message).
- Result with Qwen3-4B-Instruct: AgentBench mean 27.9% to 59.5%. tau-bench mean 36.3% to 71.0%. Gains on 116 of 126
  model-environment settings across 18 open-weight models (the introduction says 132 of 144). Frontier models gain 2.8 to 4.4 points.
- Ablation (one model, no variance): no layer dominates. Removing trajectory regulation cut ALFWorld by 86.5% relative.
  Removing action realization cut tau-bench Airline by 61.7% and OS by 59.6%.
- It reports higher accuracy than prompt-only optimization in all seven environments on Qwen3-4B.
- What it does not measure: coding tasks, context management or history truncation. Its harnesses are specific to
  each environment, and a frontier model wrote them.
- Correct use as a citation: "harness-side action checks and loop regulation give large gains for a 4B model on
  rule-governed tool tasks". It is not evidence for a ledger or a compiled context.

### Related 2025-2026 work

| Source | Year | What was measured | Status |
|---|---|---|---|
| Harness Updating Is Not Harness Benefit, https://arxiv.org/html/2605.30621 | 2026 | SWE-bench Verified, MCP-Atlas, SkillsBench. Mid-tier models gain most from an improved harness. Qwen3-32B loads a skill in 25.1% of trajectories (Opus 4.6 about 96%) and follows a loaded skill in 14.2% (Opus 75.7%). Its adherence falls from 0.52 to 0.13 through a trajectory. Qwen3.5-9B was tested only as a harness writer, not as an agent. | VERIFIED |
| Agentic Harness Engineering (AHE), https://arxiv.org/abs/2604.25850 | 2026 | Terminal-Bench 2 pass@1 69.7% to 77.0%. Gains come mainly from tools, middleware and long-term memory, not the system prompt. Structural components transfer across models. Prose strategy does not. | VERIFIED (abstract) |
| Better Harnesses, Smaller Models, https://arxiv.org/html/2607.08938v1 | 2026 | Seven routine business tasks, one of them code refactoring. gemma-4-26b-a4b 31.4% to 80.2% with an adapted harness (Gemini 3.1 Pro 89.7%). ministral-3-8b only 9.5% to 25.0%. Stronger small models gain more. Hooks included an anti-loop hook and enforced test runs. The harness is specific to each task and model. | VERIFIED |
| Empirical Study of Harness Design (URL in section 2) | 2026 | Planning and structured tools are accuracy scaffolds for the weakest model (30B) and only cost levers for strong models. | VERIFIED |
| Beyond the Model (URL in section 2) | 2026 | A product harness (OpenCode) helps weak and mid models more on SWE-bench Pro (about 6 points for Qwen3-Max, 2.67 for Qwen3.7-Max). Not on repository generation. | VERIFIED |
| Anthropic, "Harness design for long-running apps", https://www.anthropic.com/engineering/harness-design-long-running-apps | 2026 | "Every component in a harness encodes an assumption about what the model can't do on its own." The assumptions go stale as models improve. | VERIFIED |
| Harness-Zero, https://arxiv.org/html/2609.24974v1 | 2026 | Distills a harness into the weights of Qwen3.5-9B. | UNVERIFIED (search snippet) |

### Inference

- The pattern across five 2026 papers is the same: a weak model does not reliably follow a long prose instruction,
  and its adherence decays through the trajectory. A mechanism that the harness enforces does not decay.
- Life-Harness and "Better Harnesses" got their largest gains from harnesses fitted to one environment or task.
  A general coding proxy will get less. The 8B result (9.5% to 25.0%) shows that a harness does not remove the model limit.
- No source in this section tested a model below 15B as a coding agent with a harness-side ledger.

---

## 6. Prompt cache (KV cache) effects

### Observations

| Source | Year | What it says | Status |
|---|---|---|---|
| Manus (URL in section 2) | 2025 | Cache hit rate is "the single most important metric" for a production agent. Input to output token ratio about 100:1. Cached input is 10x cheaper on Claude Sonnet. A one-token change invalidates the cache from that point. Keep the prefix stable, the context append-only and the serialization deterministic (stable JSON key order). Do not put a timestamp at the start. Do not add or remove tools in mid-task. Mask tool choice at decode time instead. | VERIFIED |
| Don't Break the Cache, https://arxiv.org/html/2601.06007v2 | 2026 | Four API models on a multi-turn research benchmark. Caching cut cost by 41 to 80%. Caching only the system prompt was the most consistent. Caching the full context sometimes increased latency (GPT-4o time to first token -8.8%), because the cache writes for dynamic tool results are never read. Advice: static system prompt, stable tool definitions, dynamic values at the end. | VERIFIED |
| llama.cpp KV cache tutorial, https://github.com/ggml-org/llama.cpp/discussions/13606 | 2025 | `cache_prompt` is on by default. The server reuses the common prefix of the slot and reprocesses from the first different token (`kv cache rm [N, end)`). Slot choice by similarity is not fully predictable. Pin a slot with `id_slot`. Slots can be saved and restored. Gemma 2/3 (sliding-window attention) may need `--swa-full` for some reuse. | VERIFIED |
| llama.cpp PR 9866, https://github.com/ggml-org/llama.cpp/pull/9866 | 2024 | `--cache-reuse N` reuses matching chunks of at least N tokens after a mismatch by shifting them in the KV cache. Reuse stops at the first chunk that cannot be reused. Very small chunks may change meaning. | VERIFIED |
| OpenHands condenser (URL in section 2) | 2025 | Condensation only at a threshold lets the cache work between condensations. Baseline cost grows quadratically with turns, condensed cost linearly. | VERIFIED |
| ACE (URL in section 2) | 2026 | With an append-style context, 91.8% of input tokens came from the cache (GPT-5.1). | VERIFIED |

### Inference: the cost of a fresh prompt for each turn on local hardware

- On an API, a fresh prompt loses a discount of up to 10x on input. On one local GPU the cost is prompt-evaluation
  time, not money.
- Let P be the compiled prompt size and S the size of its stable prefix. A fresh prompt costs about P - S new
  tokens each turn, and that cost is constant. An append-only history costs only the new tokens each turn while
  the cache holds, but it pays the full length again after each compaction or slot eviction, and its length grows.
- The fresh prompt wins on time only if P - S is small. I did not find a measurement of prompt-evaluation speed for
  the target models on a 16 GB GPU. Measure it before the design is fixed.
- The layout decides S. A ledger with changing fields near the top destroys the cache for all that follows.
- For Gemma models, confirm that prefix reuse works as expected with sliding-window attention. The tutorial names
  this limit for Gemma 2 and 3. I did not check Gemma 4.

---

## 7. Direct evidence on "fresh context per step" and stateless-per-turn agents

### Observations

| Source | Year | Result | Direction | Status |
|---|---|---|---|---|
| Lost In Multi-Turn (section 1) | 2025 | One consolidated prompt recovers about 87 to 99% of single-turn performance for 8B to 14B models. The multi-turn form keeps 50 to 63%. Not an agent task. | For | VERIFIED |
| SWE-agent (section 2) | 2024 | Last 5 observations beats full history, 18.0 against 15.0. GPT-4 Turbo. | For | VERIFIED |
| Agentless (section 2) | 2024 | Fresh prompt for each phase, no history, was the best open-source result on SWE-bench Lite in 2024. | For | VERIFIED (abstract) |
| MEM1 (section 2) | 2025 | A trained 7B model with constant-size state beat a 14B model with full history. Needs training. Not coding. | For | VERIFIED (abstract) |
| LongHorizon-Harness (section 3) | 2026 | External verified state plus a fresh-context executor: large gains. Large models. | For | VERIFIED (abstract) |
| Anthropic, "Effective harnesses" (section 2) | 2025 | Each session starts with a fresh context and reads a progress file, a JSON feature list and the git log. Compaction alone "isn't sufficient". Failure modes: tries to do all in one pass, declares the work complete too early, leaves undocumented partial work. Opus 4.5. No numbers. | For, qualitative | VERIFIED |
| Anthropic, "Harness design for long-running apps" (section 5) | 2026 | Sonnet 4.5 needed full context resets with a structured handoff, because of "context anxiety". Opus 4.5 did not, and the resets were removed. Resets cost orchestration complexity, tokens and latency. | For weaker models, against for stronger | VERIFIED |
| Empirical Study of Harness Design (section 2) | 2026 | A 32k managed window loses only 1 to 4 points against 128k for a 30B model. Management prevents overflow. It does not improve behavior. | Neutral: sufficient, not better | VERIFIED |
| The Complexity Trap (section 2) | 2025 | Reduced context is cost-neutral or slightly positive for most models. For Qwen3-32B without thinking, both strategies were 1 to 2 points below raw. For Gemini 2.5 Flash with thinking, both were significantly below raw. | Mixed | VERIFIED |
| Beyond the Model (section 2) | 2026 | Compression cost 3.9 to 4.9 points on repository generation. | Against | VERIFIED |
| LoopsBench (section 3) | 2026 | The Ralph loop (a fresh agent invocation for the remaining work) had the lowest resolve rate of four loop types: 7.84%, against 17.65 to 24.11%. The comparison is confounded with other design differences. The paper does not isolate restart against compaction. | Against, weak | VERIFIED |
| EdgeBench Ralph ablation, https://arxiv.org/abs/2607.05155 | 2026 | Ralph loop slightly above the base setting for GPT-5.5 (43.4 against 42.6). | For, weak | UNVERIFIED (search snippet; not in the abstract) |
| Manus and Cognition (section 2) | 2025 | Removing failed actions removes the evidence that the model needs to avoid a repeat. A summary loses implicit decisions. | Against, qualitative | VERIFIED |
| Headroom, https://github.com/chopratejas/headroom | 2026 | Prior art for the proxy form: an OpenAI-compatible proxy that compresses tool output and history for OpenCode, Aider, Cline and others. README claims 15 to 20% fewer tokens for coding agents. A third party reports a median of 4.8%. No task-success numbers found. | Prior art | UNVERIFIED (search snippet) |

### Inference

- No source tests the exact ATLAS design: a per-turn compiled prompt from a rule-built ledger, on a coding task, with
  a model below 15B, inside a third-party CLI.
- The support is strongest where the model is weakest. The need for resets disappeared between two frontier
  model generations. For 7B to 14B models the need is probably still present, but that is an inference.
- The negative results share one cause: the compressed context lost a fact that a later step needed.

---

## Design implications for ATLAS 4.0

Each recommendation names its sources. "Inference" marks a step that the sources do not test directly.

**R1. Build observation masking first, as the baseline and the fallback.**
Keep all assistant actions and reasoning. Replace each tool output older than the last K turns with a one-line stub.
This matched LLM summarization on SWE-bench Verified at half the cost of the raw agent, and beat full history in
SWE-agent. The ledger design must beat this baseline to justify its extra code.
Sources: Complexity Trap, SWE-agent, arXiv:2609.20804.

**R2. Build the ledger with deterministic rules. Do not use the small model to write or rewrite it.**
Parse the transcript: files read and changed, commands and their last result, errors. Update the ledger with
item-level changes (add, replace one item). Never regenerate the full ledger with an LLM call.
Sources: ACE (collapse from 18,282 to 122 tokens after one rewrite; non-LLM merge avoids it), Complexity Trap
(summaries lengthen runs), arXiv:2605.30621 (weak models do not follow maintenance instructions), LongHorizon-Harness
(state from verified facts only). Inference: no source compares rules against LLM state for coding.

**R3. Pin requirements, interface constraints and user corrections verbatim.**
Keep the first user request and each later user message that changes scope as exact text. Do not paraphrase them.
Sources: arXiv:2609.32459 (compression removed requirements and interface constraints, -3.9 to -4.9 points), Claude
Code docs (early instructions are lost in compaction), Lost In Multi-Turn (consolidated requirements recover most of the loss).

**R4. Keep failures in the ledger, not only successes.**
For each command, keep the last result and a short list of distinct failed attempts with their error text.
Sources: Manus ("keep the wrong stuff in"), Magentic-One (repeated ineffective actions are the top failure code),
Cognition (actions carry implicit decisions).

**R5. Make each removed item restorable, and restore it from the harness side.**
Store the full transcript in ATLAS. Keep a path or command for each stub so that the model can run the read again
through the CLI. Do not depend on a recall tool that the model must choose to call.
Sources: Manus (restorable compression), arXiv:2609.20804 (recall tool unused in 56% of settings and no gain),
arXiv:2605.30621 (25% skill-load rate for a weak model).

**R6. Mark stale file content and never show a superseded copy.**
When an edit or a command follows a read of the same file, mark the read as stale or drop it. Show at most one
copy of each file region.
Sources: SWE-agent ("avoids showing outdated file information"), Claude Code docs (note when a read file changes),
NoLiMa and Chroma (near-duplicate distractors hurt more as length grows).

**R7. Put the plan and the active step in harness state, and put the active step at the end of the prompt.**
A weak model stalls without a plan (30B: 13.6% without, 25.2% with). Recitation at the end counters loss of the
goal. Do not add a long plan-execute-submit protocol as prompt prose: that decreased every small model in AgentFloor.
Test the plan element separately (see falsification test F4).
Sources: arXiv:2609.20804, Manus (todo recitation), Lost in the Middle, AgentFloor, LoopsBench (plans miss prerequisites).

**R8. Track completed obligations and check them again after later edits.**
Record each obligation with its evidence (the command and result that showed it done). Mark it "not verified"
when a later edit touches the same files.
Sources: LoopsBench (regressions in all loop types; completed obligations need explicit state), Anthropic 2025
(JSON feature list with a `passes` field; premature "done"), LongHorizon-Harness (audit before state update).

**R9. Add loop and stall detection in the proxy.**
Detect a repeated identical tool call or a repeated failure, then inject one short corrective message.
Sources: Life-Harness (removing trajectory regulation: -86.5% relative on one benchmark for a 4B model),
Magentic-One (stall counter and re-plan), "Better Harnesses" (anti-loop hook), PoS (trapping in 53 to 74% of episodes).

**R10. Order the prompt for a stable prefix.**
Order: system prompt and tool definitions (byte-stable) > pinned request > append-only ledger sections (completed
items, failure log) > mutable ledger fields (active step, staleness marks) > file content > last K turns.
Serialize with fixed key order. Put no timestamp or counter above the mutable part. Pin one llama.cpp slot for each session.
Sources: Manus, Don't Break the Cache, llama.cpp discussion 13606 and PR 9866, 2609.00006 (Hermes byte-stable prefixes).
Inference: measure prompt-evaluation time on the target GPU. The design is acceptable only if the per-turn
re-evaluation of the changing part is a small share of the turn time.

**R11. Tune K (recent turns kept) for each CLI.**
The correct window was 10 on SWE-agent and 58 on OpenHands, because the scaffolds count turns differently.
Source: Complexity Trap.

**R12. Select file content by rule, with a ranked symbol summary when the workspace is visible.**
Use files named in the active step, files changed, and files in the last failure. A ranked repo map gave the best
yield at an 8K budget. Do not add embedding retrieval first: no production harness uses it for code.
Sources: Agent Retrieval Bench, Aider docs, 2609.00006, Augment notes. Inference: no small-model retrieval study exists.

**R13. Keep each component removable and measure it alone.**
Each harness component encodes an assumption about a model weakness, and the assumption goes stale.
Sources: Anthropic 2026, arXiv:2609.20804 (planning and tools help the weak model and only cost the strong one),
arXiv:2609.32459 (some components are negative).

**R14 (inference, no source). Do not rebuild the ledger from each request alone.**
The CLI can compact or truncate its own history. Then the transcript that ATLAS receives no longer contains the
early turns. Persist the ledger and the raw transcript in ATLAS, keyed by session. Also check how each CLI
counts tokens: if the CLI uses the `usage` numbers from ATLAS, a small reported prompt can stop the CLI's own
compaction. Test this for each supported CLI.

---

## Risks and what would falsify the hypothesis

### Risks

1. **Lost fact.** The compiled prompt omits a constraint, a decision or an earlier failure that a later step needs.
   This is the cause of each negative result found (arXiv:2609.32459, ACE, Claude Code docs).
2. **Rule-built ledger misses intent.** Rules can record what happened but not why. The model can then undo its own
   earlier decision (Cognition). No source measures this for a ledger.
3. **Repeated work.** Without old observations the model reads the same files again or repeats a failed action
   (Manus, Magentic-One). Summarized and masked runs are already about 15% longer.
4. **Sufficient but not better.** The best controlled data (arXiv:2609.20804) shows that context management prevents
   overflow and does not change behavior. The gain for ATLAS may be only "long tasks become possible", not "tasks
   succeed more often".
5. **Model limit stays.** Tier E of AgentFloor is 10 to 16% for all models. The 8B model in "Better Harnesses"
   reached only 25%. A better context cannot supply planning ability that the model does not have.
6. **Cache cost.** A layout with changing fields near the top forces a full re-evaluation each turn. Sliding-window
   models may limit reuse.
7. **Template and protocol faults.** A compiled prompt must still be a valid chat sequence: each kept tool result
   needs its matching tool call. A fault here looks like a model failure. (Inference, no source.)
8. **CLI interaction.** CLI-side compaction, token counting and turn granularity differ for each CLI (R11, R14).
9. **Evidence gap.** Nearly all agent evidence is for models of 30B or larger, or for frontier models. The transfer
   to 7B to 14B is an inference in each case.

### The smallest experiment that can change the decision

One model (for example Qwen3.5-9B), one CLI, the same tasks, several seeds for each arm, because single runs are
noisy (arXiv:2609.20804 ran each setting once and could not show significance on 89 tasks).

- Arm A: pass-through of the full history with the CLI's own compaction.
- Arm B: observation masking only (R1).
- Arm C: ledger plus compiled prompt.
- Arm D: Arm C without the plan element.

Group the tasks by length: short (fewer than 15 turns), medium, and long (more than the context window in Arm A).
Record: task success, turns, repeated identical tool calls, repeated file reads, regressions of completed
obligations, prompt tokens evaluated for each turn, wall time.

### Results that would falsify the hypothesis

- F1. Arm C does not beat Arm B on medium and long tasks. Then the ledger adds code and no value: ship masking.
- F2. Arm C is worse than Arm A on short tasks by more than the noise. Then apply compilation only above a length threshold.
- F3. Arm C has more repeated reads, repeated failed actions or regressions than Arm A. Then the ledger loses
  facts that the history carried. Find which field is missing before more work.
- F4. Arm D equals or beats Arm C. Then the plan element is the AgentFloor effect: remove it.
- F5. On long tasks, all arms fail at the same step type (for example a wrong edit) with the correct facts in the
  prompt. Then context is not the active limit for that task class. Report it as an observed failure and test other
  causes (tool protocol, parsing, verification) before any statement about model capability.
- F6. Per-turn prompt evaluation in Arm C takes more wall time than Arm A over the full task. Then fix the layout (R10) first.

A result that supports the hypothesis: Arm C beats Arm B and Arm A on long tasks with no loss on short tasks, and
its repeated-action rate is not higher.

---

## Sources not found or not checked

- No controlled study of a todo-list tool in a coding agent.
- No controlled study of deterministic harness state against model-written memory for coding.
- No coding-agent context-length curve for a model below 15B.
- No study of agentic search against embedding retrieval for a model below 15B.
- No measured prompt-evaluation speed for the target models on a 16 GB GPU.
- Not read in full: the context-management section of arXiv:2609.00006, the last parts of several long HTML pages,
  the full text of arXiv:2607.23809, 2607.24882, 2608.01964, 2604.25850 and 2603.24755 (abstracts only).
- Not checked: how the ATLAS repository words its citations of arXiv:2605.00334 and arXiv:2605.22166.
