# Prior art, client behavior and engine fit for the ATLAS 4.0 endpoint

Research date: 2026-11-11. Scope: three parts.
- Part A: proxies that add reasoning or test-time compute behind an OpenAI-compatible endpoint.
- Part B: how ten coding clients behave against a custom OpenAI-compatible endpoint.
- Part C: llama.cpp now against the ATLAS pin, and eight other engines against the ATLAS engine contract.

## How to read this report

- **VERIFIED** = I read the file, the page or the API reply in this research and saw the fact. The link is the source.
- **UNVERIFIED** = the fact comes from a search summary, from memory or from an inference. The text says which.
- **Not checked** or **could not confirm** = I did not find the fact. I do not give a value.
- "Code reading" = the source was read but the program was not run. **No client and no engine was run in this research.**
- Terms: SSE = server-sent events (the stream format of the OpenAI API). GBNF = the grammar format of llama.cpp. GGUF = the model file format of llama.cpp. KV cache = the key/value attention cache of the model. TTC = test-time compute (more model calls for one answer: candidates, checks, selection, repair).

## Summary of findings

1. **No prior art shows that a test-time-compute proxy helps under an agentic coding client.** All measured results that I found are single-shot benchmarks. The best-known proxy, optillm, removes tool messages from the conversation before it applies a technique. (Part A)
2. **Eight of ten clients use Chat Completions with native tool calls, and they stream by default.** Codex CLI accepts only the Responses API. Aider uses a text protocol and sends no `tools` field. (Part B)
3. **Default client timeouts do not permit a silent turn of several minutes.** The strictest defaults are: first response in 120 s (Qwen Code), a real data delta each 120 s (Crush), and a stream of 15 minutes at most (Qwen Code). SSE comment lines do not reset the timers in Crush, Codex CLI and Qwen Code. A `reasoning_content` delta resets the timer in Crush (code reading) and in Qwen Code (inference from the code; no live test). (Part B)
4. **Most clients assume a context window of 128,000 to 272,000 tokens** unless the user sets it. With a 7B to 14B model they send more history than the model can hold. (Part B)
5. **llama.cpp is the only engine that meets the full ATLAS engine contract.** An upgrade from the May 2026 pin does not remove the need for the local hidden-state patch. Upstream closed two pull requests for a hidden-state endpoint without a merge. (Part C)
6. **NInfer is not usable for ATLAS.** It builds only for the RTX 5090 and the DGX Spark, uses its own model format and supports five large models. (Part C)

---

# Part A. Proxies that add reasoning or test-time compute

## A.1 Comparison

| Project | What it does | Tool calls | Streaming | Measured results | Status |
|---|---|---|---|---|---|
| [optillm](https://github.com/algorithmicsuperintelligence/optillm) v0.4.1 (2026-11-02) | OpenAI-compatible proxy. It applies a TTC technique that the model-name prefix, `extra_body` or a prompt tag selects. | Technique paths remove them. Only the pass-through path keeps them. | It waits for all calls, then sends the result as SSE. | Single-shot benchmarks only. | Active. VERIFIED |
| [LiteLLM](https://github.com/BerriAI/litellm) v1.109.0 (2026-11-11) | Provider gateway. No TTC. It can connect `/v1/responses` to Chat Completions. | Passed through. Tools on the Responses bridge: could not confirm. | Yes. | None for coding quality. | Active. VERIFIED |
| [llama-swap](https://github.com/mostlygeek/llama-swap) v272 (2026-11-10) | Starts and stops local model servers on demand. No TTC. | Passed through. | Passed through. Behavior during a model load: not checked. | None. | Active. VERIFIED |
| [claude-code-router](https://github.com/musistudio/claude-code-router) v3.1.3 (2026-10-09) | Local gateway on port 3456 for coding agents. Routing, fallback, protocol conversion. No TTC. | Passed through and converted between protocols. | Passed through. | None. | Active. VERIFIED |
| [Aider architect/editor](https://aider.chat/2024/09/26/architect.html) | Client-side split: one call decides the solution, a second call writes the file edits. | Not applicable (text edit formats). | Not applicable. | +3 to +5 points on the Aider code editing benchmark. | Aider has no release after 2025-08. VERIFIED |
| [Together MoA](https://github.com/togethercomputer/MoA) | Mixture-of-Agents reference code. Not a proxy for coding clients. | None. | Not checked. | "65.1% on AlpacaEval" (repository description). Not a coding result. | Last push 2025-01-07. VERIFIED |
| [headroom](https://github.com/headroomlabs-ai/headroom) | Proxy and agent wrapper that compresses tool outputs, logs and files before they go to the model. No TTC. | Kept. It adds one tool, `headroom_retrieve`. | Not checked. | 21% to 57% fewer input tokens on four agent scenarios. No task-completion result. | Active (push 2026-11-11). VERIFIED |
| [filthy-tool-fixer](https://github.com/filthyrake/filthy-tool-fixer) | Proxy in front of Ollama. It validates tool calls against the schema and retries with the error. | It repairs them. | Not checked. | None seen. | 2 stars. Last push 2026-02-09. VERIFIED |
| [NanoProxy](https://github.com/nanogpt-community/NanoProxy) | Proxy that asks the model for one JSON "turn object" in normal content, then converts it to `tool_calls`. | It rebuilds them. | "Preserves streaming where possible". | None seen. | 35 stars. Last push 2026-05-21. VERIFIED |
| [KeepRoLLMing](https://github.com/danielebruneo/KeepRoLLMing) | Proxy with modules: summarization, tool-loop stop, conversion of XML tool text to OpenAI tool calls, sticky sessions. | Kept and repaired. | Yes, with an ordered event pipeline. | None seen. | 14 stars. Last push 2026-10-19. VERIFIED |

## A.2 optillm

Source: [README](https://github.com/algorithmicsuperintelligence/optillm/blob/HEAD/README.md) and [optillm/server.py](https://github.com/algorithmicsuperintelligence/optillm/blob/HEAD/optillm/server.py), default branch on 2026-11-11. The repository `codelion/optillm` moved to `algorithmicsuperintelligence/optillm`. VERIFIED (GitHub API).

**How it works.**
- The client selects a technique with a model-name prefix (for example `moa-<model>`), with the request field `optillm_approach`, or with an `<optillm_approach>` tag in the prompt. VERIFIED (README, server.py).
- For a technique, the function `parse_conversation` changes the message list into one system prompt and one text. The text has only lines of the form `User: ...` and `Assistant: ...`. VERIFIED (server.py, lines 657 to 690).
- This function does not copy messages with the role `tool`. It skips an assistant message that has tool calls and no text. VERIFIED (same lines).
- The technique files `moa.py`, `bon.py` and `self_consistency.py` do not contain the word "tool". VERIFIED (grep of the three files).
- Only the `none` path (no technique) sends the original messages, with `tool_calls` and tool results, to the provider. VERIFIED (server.py, lines 416 to 437).

**Streaming.**
- A code comment says: "upstream calls are never streamed". The proxy gets the full result and then changes it into SSE chunks. VERIFIED (server.py, lines 618 to 650 and 1028 to 1039).
- The maintainer wrote in 2024: "we need to wait for all the calls to finish for most of the approaches to start streaming". VERIFIED ([issue 113](https://github.com/algorithmicsuperintelligence/optillm/issues/113)).
- A keepalive during the wait: not checked.
- `/v1/completions` rejects `stream=true`. VERIFIED (server.py, line 1118).

**Measured results** (all from the README; all single-shot benchmarks; VERIFIED that the README says this):
- MARS with Gemini 2.5 Flash Lite: +30.0 points on AIME 2025; LiveCodeBench 39.05% to 50.48%.
- CePO with Qwen3 8B: LiveCodeBench 55.7 to 60.5.
- PlanSearch with GPT-4o-mini on LiveCodeBench: pass@1 43.9 to 44.03; pass@5 50.61 to 59.31; pass@10 53.25 to 63.5.
- With Patchwork (a workflow tool, July 2024): the README says that Mixture-of-Agents "improved performance across all supported patchflows". It gives an image, not numbers.

**What failed.**
- [Issue 312](https://github.com/algorithmicsuperintelligence/optillm/issues/312) (closed, 2026-06-15): the pass-through path removed `tool_calls` from streaming replies. The reporter used the Zed agent. The reporter then stopped the use of optillm in that chain. VERIFIED (issue body and comment).
- The README says that llama.cpp server and Ollama "do not support sampling multiple responses". With these servers only these techniques work: `cot_reflection`, `leap`, `plansearch`, `rstar`, `rto`, `self_consistency`, `re2`, `z3`. VERIFIED (README).
- A search of the issues found no report about Cline, Aider or function calling with a technique. VERIFIED (GitHub issue search).

**For ATLAS.**
- Reuse: the selection of a technique by model name. A client can then select "fast" or "thorough" without a new protocol field.
- Do not reuse: the conversation flattening. An agent turn depends on tool results. A technique that does not see them cannot select a correct tool call.
- Observation: the optillm results come from tasks with one question and one answer. They do not show the effect on a turn that must return a tool call.

## A.3 Aider architect/editor split

Source: [aider.chat/2024/09/26/architect.html](https://aider.chat/2024/09/26/architect.html). VERIFIED (page fetched).

- The architect model "describes how to solve the coding problem". The editor model changes that text into file edits.
- Results on the Aider code editing benchmark (pass rate, pair against the model alone):

| Architect | Editor | Pair | Architect alone |
|---|---|---|---|
| o1-preview | o1-mini or DeepSeek (whole format) | 85.0% | 79.7% |
| claude-3.5-sonnet | claude-3.5-sonnet | 80.5% | 77.4% |
| gpt-4o | gpt-4o | 75.2% | 71.4% |
| gpt-4o-mini | gpt-4o-mini | 60.2% | 55.6% |

- The same model in the two roles is better than the model alone by 3 to 5 points.
- The page says that the best pairs are "quite slow, so probably not practical for interactive use".
- The number of tasks is not on the page. The value 133 is UNVERIFIED (memory).

**For ATLAS.** This is the nearest measured result for a two-step turn: first decide the action, then write it in the strict format. It is a result for strong hosted models in 2024 and for a text edit format. It is not a result for a 7B to 14B model or for native tool calls.

## A.4 Gateways: LiteLLM, llama-swap, claude-code-router

- **LiteLLM.** A deployment whose provider has no Responses configuration "bridges `/v1/responses` through `/v1/chat/completions`". For `openai/` models with a custom base URL the bridge is off unless `use_chat_completions_api: true` is set. VERIFIED ([docs](https://docs.litellm.ai/docs/response_api)). Tool support on the bridge: could not confirm. Two Cline issues report that the LiteLLM provider called `/responses` instead of `/chat/completions` ([10781](https://github.com/cline/cline/issues/10781), [13003](https://github.com/cline/cline/issues/13003); titles VERIFIED).
- **llama-swap.** It serves `v1/chat/completions`, `v1/responses`, `v1/embeddings`, `v1/messages` and llama.cpp endpoints. It unloads a model after a `ttl`. It can run models at the same time with a "swap matrix". Request filters: `stripParams`, `setParams`, `setParamsByID`. VERIFIED ([README](https://github.com/mostlygeek/llama-swap/blob/HEAD/README.md)).
- **claude-code-router.** It gives "one stable local endpoint" to Claude Code, Codex, OpenCode and other agents. It supports OpenAI Chat and Responses, Anthropic Messages and Gemini protocols, with routing rules, retries and fallback models. VERIFIED ([README](https://github.com/musistudio/claude-code-router/blob/HEAD/README.md)).

**For ATLAS.** These projects show that protocol conversion is solved work. ATLAS does not have to write a Responses or Anthropic front end first. A user can put one of these gateways in front of ATLAS. The limit: a gateway in the chain can change the stream timing and can drop fields (see optillm issue 312).

## A.5 Context rewriting and tool repair (2025 to 2026)

- **headroom.** It compresses tool and assistant messages. "CacheAligner flags volatile content that would bust a provider KV-cache prefix. It never rewrites prompts." It stores the originals and gives the model a tool, `headroom_retrieve`, to get the full text. Measured: code search 17,199 to 13,597 tokens (21%), incident debugging 55,957 to 24,340 (57%), codebase exploration 58,801 to 33,895 (42%), issue triage 46,067 to 32,429 (30%). Accuracy at N=100: GSM8K 0.870 to 0.870; TruthfulQA 0.53 to 0.56, which the README calls "no detectable difference"; BFCL 97% at 32% compression. VERIFIED ([README](https://github.com/headroomlabs-ai/headroom/blob/HEAD/README.md)). The README gives no task-completion result under an agent.
- **filthy-tool-fixer.** Functions: schema validation, retry with feedback, extraction of tool calls from text, fuzzy repair of parameter names, escalation to a second model, and removal of long tool descriptions for small windows. VERIFIED ([README](https://github.com/filthyrake/filthy-tool-fixer/blob/HEAD/README.md), first 70 lines). No measurement seen.
- **NanoProxy.** It "retries once for the specific invalid-empty bridged-turn case". VERIFIED ([README](https://github.com/nanogpt-community/NanoProxy/blob/HEAD/README.md), first 40 lines).
- **KeepRoLLMing.** Modules `summarization`, `tool_rewrite`, `model_tool_loop_stopper`, `reasoning_loop_stopper`; session affinity by prompt prefix without a client session id. VERIFIED ([README](https://github.com/danielebruneo/KeepRoLLMing/blob/HEAD/README.md)).

**For ATLAS.**
- Reuse: the reversible compression of headroom (store the original, give a retrieval path). ATLAS cannot add a tool to the client, so the retrieval path must be an internal one.
- Reuse: prefix affinity as a session key for clients that send no session id.
- Reuse: validation of each tool call against the schema in the request, with a retry that states the error.
- Observation: four independent projects repair tool calls of local models in a proxy. This shows that the problem is common. It does not show how much a repair improves task completion; none of them publishes a measurement.

## A.6 Is there evidence that such proxies work under agentic coding clients?

- **For TTC proxies: I found none.** One web search and the optillm issue list gave no benchmark and no user report of optillm with a technique under Cline, Aider, OpenCode or Claude Code.
- **Evidence of problems:** optillm removes tool messages for all techniques (A.2). Its pass-through path lost tool calls until June 2026 (issue 312).
- **For context proxies:** headroom is in wide use under coding agents (79,328 stars; VERIFIED, GitHub API). Its published numbers are token counts and question-answer accuracy, not agent task completion.
- **Conclusion.** The value of per-turn TTC under an agent client is an open question. Prior art does not answer it in the positive or the negative direction. ATLAS must measure it.

---

# Part B. Client behavior against a custom OpenAI-compatible endpoint

Sections B.3 and B.4 contain the full facts for each client, with one link for each fact. This section gives the combined view.

## B.1 Combined table

"First data" = the maximum time to the first accepted stream data with default settings. "Idle" = the maximum silence in the stream.

| Client (version read) | Status | API | Tools | First data | Idle | What resets the idle timer | Reasoning field read | Session id sent | Window if the user sets none |
|---|---|---|---|---|---|---|---|---|---|
| OpenCode 2.2.7 | Active | Chat Completions | Native | 300 s (headers) | 900 s | Any bytes (code reading) | `reasoning_content`, `reasoning` | `X-Session-Id`, `x-session-affinity` | 200,000 |
| Crush v0.100.0 | Active | Chat Completions | Native | 5 min | 2 min | Content, tool-call or reasoning delta only | `reasoning_content`, `reasoning` | `x-session-id`, `x-session-affinity` | No summary if window is 0 |
| Qwen Code 0.27.1 | Active | Chat Completions | Native | 120 s | 240 s; stream 15 min at most | Data chunk (inference); not comments | `reasoning_content`, `reasoning` | None | 200,000 |
| Goose v1.59.0 | Active | Chat Completions | Native | 600 s (headers) | 600 s | Any bytes (inference) | `reasoning_content`, `reasoning`; hidden in the CLI | `agent-session-id` | `meta.n_ctx` from `/v1/models`, else 128,000 |
| Zed v1.27.0 | Active | Chat Completions | Native | No limit | No limit | Not applicable | `reasoning`, `reasoning_content` | None | Must be set; no auto-compaction below 80,000 |
| Cline 4.1.26 | Active | Chat Completions | Native | 300 s; off for a local-network URL | 300 s; off for a local-network URL | Any bytes (inference) | `reasoning_content`, `reasoning` | None | 128,000 |
| Codex CLI rust-v0.167.1 | Active | **Responses only** | Responses tools | 300 s | 300 s | An SSE data event; not comments | Responses reasoning events | `session-id`, `thread-id`, `prompt_cache_key` | 272,000 |
| Aider 0.86 | No release after 2025-08 | Chat Completions | **Text protocol** | 600 s (meaning not confirmed) | Not confirmed | Not confirmed | `reasoning_content`, `reasoning` | None | No enforcement |
| Roo Code 3.54.0 | **Archived** | Chat Completions | Native | 600 s (headers) | Not confirmed | Not confirmed | `reasoning_content`, `<think>` tags | None | 128,000 |
| Continue 2.0.0 | **Not maintained** | Chat Completions | Native or text | 7200 s | Not confirmed | Not confirmed | `reasoning_content`, `reasoning` | None found | 32,768 (IDE), 200,000 (CLI) |

## B.2 Facts that are the same for many clients

- **Tool shapes are in three groups, with different names in each client.**
  - Replace a string: `edit` (OpenCode: `path`, `oldString`, `newString`; Crush and Qwen Code: `file_path`, `old_string`, `new_string`; Goose: `path`, `before`, `after`), `edit_file` (Zed), `editor` (Cline).
  - Write a full file: `write` (OpenCode, Crush, Goose), `write_file` (Qwen Code, Zed).
  - Run a command: `shell` (OpenCode, Goose), `bash` (Crush), `run_shell_command` (Qwen Code), `terminal` (Zed), `run_commands` (Cline), `exec_command` (Codex).
- **Names change between versions.** OpenCode 2 renamed `bash` to `shell` and `apply_patch` to `patch`.
- **Clients retry a timed-out request**: OpenCode 3 times, Crush 3, Goose 3, Qwen Code 3, Zed 4 attempts, Codex 5 stream retries.
- **Compaction changes the prompt prefix.** Each client that compacts sends one summary request and then a new history that starts with the summary.
- **Stream details that clients require:** OpenCode requires a `finish_reason` (default `compatibility.requireFinishReason` true). OpenCode, Crush, Qwen Code and Zed send `stream_options.include_usage`. Codex requires a final `response.completed` event.
- **Reasoning comes back in the history.** Crush sends prior reasoning back as `reasoning_content`. Zed does this if `interleaved_reasoning` is true. Qwen Code copies `reasoning_content` to `reasoning` for `qwen3` model names.


## B.3 Clients, group 1 (full facts): OpenCode, Aider, Cline, Roo Code, Continue

Research date: 2026-11-11. Method: shallow clone of each repository, then read of source and docs at the commit given below.
Issue titles and states come from the GitHub API on the same day.

Marks:
- **VERIFIED** = I read the file, page or API reply for this research and saw the fact.
- **UNVERIFIED** = the fact comes from a search snippet or from memory.
- **could not confirm** = I looked and did not find it. The text says what I tried.

"Code reading" means that I read the code but did not run the client. No client was run against a server in this research.

Source versions:

| Client | Repository | Version read | Commit (date) | Status |
|---|---|---|---|---|
| OpenCode | [anomalyco/opencode](https://github.com/anomalyco/opencode) (`sst/opencode` redirects here) | 2.2.7 | `1002a979` (2026-11-10) | Active. VERIFIED |
| Aider | [Aider-AI/aider](https://github.com/Aider-AI/aider) | 0.86.3.dev (last release v0.86.0, 2025-08-09) | `5dc9490b` (2026-05-22) | Not archived. No push after 2026-05-22. VERIFIED |
| Cline | [cline/cline](https://github.com/cline/cline) | VS Code extension 4.1.26 (2026-10-26), CLI 3.0.74 | `c5df41f9` (2026-11-11) | Active. VERIFIED |
| Roo Code | [RooCodeInc/Roo-Code](https://github.com/RooCodeInc/Roo-Code) | 3.54.0 (2026-05-15) | `b867ec91` (2026-05-15) | **Archived.** VERIFIED |
| Continue | [continuedev/continue](https://github.com/continuedev/continue) | 2.0.0 "final" release (2026-06-19) | `5522c6f4` (2026-07-20) | **Not maintained.** VERIFIED |

---

### 1. OpenCode (v2.2.7)

Status: `sst/opencode` redirects to `anomalyco/opencode`. Default branch is `dev`. Version 2 replaced the Vercel AI SDK with an own package, `@opencode/ai`. VERIFIED ([packages/cli/package.json](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/cli/package.json), [packages/ai](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai)).
Caution: the GitHub "latest release" API returns v1.19.5 (2026-10-28). The release list shows v2.2.7 (2026-11-10) as the newest. VERIFIED (GitHub API).

#### a. Provider configuration and API
- Config file: `opencode.jsonc`. Key: `providers.<id>`. Fields: `name`, `env`, `package`, `canonical`, `compatibility`, `settings`, `headers`, `body`, `models`. VERIFIED ([providers.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/providers.mdx)).
- A custom endpoint uses `"package": "@opencode/ai/providers/openai-compatible"` and `"settings": {"baseURL": "..."}`. The key comes from `settings.apiKey`, for example `{env:NAME}`. VERIFIED (same file).
- This package uses Chat Completions. The route is `/chat/completions`. VERIFIED ([openai-compatible-chat.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/protocols/openai-compatible-chat.ts)).
- A second package, `@opencode/ai/providers/openai-compatible/responses`, uses the Responses API. The user must select it. VERIFIED (providers.mdx).
- OpenCode discovers local servers: Ollama (`127.0.0.1:11434`), LM Studio (`127.0.0.1:1234/v1`), vLLM (`127.0.0.1:8000/v1`). VERIFIED (providers.mdx). No llama.cpp discovery entry was found.
- Version 1 used the key `provider.<id>` with `"npm": "@ai-sdk/openai-compatible"` and `options.baseURL`. VERIFIED only from the config in [issue 20995](https://github.com/anomalyco/opencode/issues/20995), not from v1 source.

#### b. Tools
- Native tool calling (`tools` field). No text protocol for tools was found. VERIFIED ([packages/core/src/tool/plugin](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin)).
- `edit`: `{path, oldString, newString, replaceAll?}`. VERIFIED ([edit.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/edit.ts)).
- `write`: `{path, content}`. VERIFIED ([write.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/write.ts)).
- `shell`: `{command, workdir?, timeout?, background?}`. VERIFIED ([shell.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/shell.ts)).
- `patch`: `{patchText}`. OpenCode offers `patch` instead of `edit` and `write` only when the model id contains `gpt-`, does not contain `oss` and does not contain `gpt-4`. A local model gets `edit` and `write`. VERIFIED ([patch.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/patch.ts), line 293).
- Renames from v1 to v2: `bash` to `shell`, `task` to `subagent`, `apply_patch` to `patch`. VERIFIED ([v1-migration.bun.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/database/v1-migration.bun.ts), line 996).
- Other tool names: `read`, `glob`, `grep`, `todowrite`, `question`, `subagent`, `skill`, `websearch`, `webfetch`. VERIFIED (same directory).
- For a model that is not in the catalog, OpenCode assumes that JSON tool calls work. The user can set `models.<id>.capabilities.tools`. VERIFIED ([models.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/models.mdx)).

#### c. Prompt size
- Own measurement: the base system prompt file is 756 bytes (about 190 tokens at 4 bytes for each token). VERIFIED ([system.txt](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/runner/prompt/system.txt)). Tool definitions were not measured.
- Third party: Lars de Ridder measured OpenCode at 10 tools, tool definitions "22.1K", system prompt "1.6K". The page does not give the OpenCode version or the unit. The year is not shown (posted 5 March; the model was Sonnet 4.6). VERIFIED that the page says this ([Five CLIs Walk Into a Context Window](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)). The measurement is for v1, so it does not describe v2.2.7.
- Other blog figures (about 7k tokens for the first turn) are UNVERIFIED (search snippets only).

#### d. Streaming and timeouts
- Streaming is always on. The request body type is `stream: Schema.Literal(true)`. VERIFIED ([openai-chat.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/protocols/openai-chat.ts), lines 227 and 899).
- Header timeout: 300,000 ms. Chunk (idle) timeout: 900,000 ms. VERIFIED ([options.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/schema/options.ts), lines 56 and 62).
- Config keys: `settings.headerTimeout`, `settings.chunkTimeout` (milliseconds, or `false` to disable). `settings.timeout` limits the full request and has no default. OpenCode retries a timed-out request up to three times. VERIFIED (providers.mdx).
- First token after minutes: the server must send response headers in less than 5 minutes. After that, it must send some bytes at least each 15 minutes.
- The chunk timeout applies to the raw byte stream before SSE (server-sent events) parsing. Thus an SSE comment line resets it. VERIFIED by code reading ([http.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/route/transport/http.ts)); not run.
- The SSE parser drops empty events, `data: null` and `[DONE]`. VERIFIED ([framing.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/route/framing.ts)).
- `compatibility.requireFinishReason` is true by default. A stream that ends without `finish_reason` is an error. VERIFIED (models.mdx).
- `compatibility.streamUsage` is true by default and sends `stream_options.include_usage`. VERIFIED (models.mdx).

#### e. Reasoning display
- OpenCode reads `reasoning_content`, `reasoning`, `reasoning_text` and `reasoning_details` from the delta. VERIFIED (openai-chat.ts, lines 311-316).
- `compatibility.reasoningField` selects the field. If it is not set, OpenCode uses the field that it sees in the stream. VERIFIED (models.mdx).
- The terminal UI has a thinking mode `show` or `hide`. VERIFIED ([thinking.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/tui/src/context/thinking.ts)).
- No other progress field was found.

#### f. Session identifier and cache hints
- Each model request sends these headers: `x-opencode-session-id`, `x-session-affinity`, `X-Session-Id`, `x-opencode-session`, `x-opencode-project`, `x-opencode-client`, `User-Agent`. A subagent also sends `x-opencode-parent-session-id` and `x-parent-session-id`. VERIFIED ([model-request.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/model-request.ts), lines 313-327).
- The affinity value is the parent session id, else the fork source id, else the session id. Subagents share the id of the parent. VERIFIED ([affinity.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/affinity.ts)).
- `prompt_cache_key` is sent on Chat Completions only when `compatibility.supportsPromptCacheKey` is true. Default is off. VERIFIED (openai-chat.ts, lines 848-853; models.mdx).
- `cache_control: {"type":"ephemeral"}` markers are sent only when `compatibility.cacheFormat` is `anthropic` or `alibaba`. VERIFIED (models.mdx).

#### g. Compaction
- Config: `compaction.auto` (default true), `compaction.keep.tokens` (15000), `compaction.buffer` (default "15%", minimum 16k). VERIFIED ([compaction.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/compaction.mdx)).
- Trigger: `window - max(15% of window, 16000 when window >= 32000)`. A 32,768 window compacts at about 16,768 tokens. VERIFIED ([compaction.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/compaction.ts)).
- Context limit source: the model catalog, else `models.<id>.limit.context`. If neither is set, OpenCode assumes 200,000 tokens of context and 32,000 of output. VERIFIED (models.mdx).
- What the server sees: first a summary request (full conversation plus summary instructions, same prefix). Then requests with system prompt, summary, about 15k recent tokens and pending work. The prefix changes after the system prompt. VERIFIED by code reading (compaction.ts).
- If the provider rejects a request as too long, OpenCode compacts and retries one time. VERIFIED (compaction.ts).

#### h. Known problems with small local models
All of these issues are from version 1. Titles and states are VERIFIED; I read the start of 20995 and 4428 only.
- [20995](https://github.com/anomalyco/opencode/issues/20995): Gemma 4 through Ollama, streamed `tool_calls` not recognized (closed, 39 comments).
- [4428](https://github.com/anomalyco/opencode/issues/4428): local models through Ollama do not work (closed, 37 comments).
- [6918](https://github.com/anomalyco/opencode/issues/6918): qwen3-coder fails to call the edit tool (closed).
- [1034](https://github.com/anomalyco/opencode/issues/1034): local Ollama tool calling fails (closed).
- [18423](https://github.com/anomalyco/opencode/issues/18423): Ollama subagent returns empty text (closed).
- [2362](https://github.com/anomalyco/opencode/issues/2362): Ollama models answer that they are read-only (closed).
- Docs: for Ollama, set `num_ctx` in the server, because the 200,000 default is larger than the real window. UNVERIFIED (memory of the v1 docs; not found in v2 docs).

---

### 2. Aider (0.86.3.dev)

Status: no release after v0.86.0 (2025-08-09) and no push after 2026-05-22. VERIFIED (GitHub API).

#### a. Provider configuration and API
- Environment variables `OPENAI_API_BASE` and `OPENAI_API_KEY`, then `aider --model openai/<model-name>`. VERIFIED ([openai-compat.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/llms/openai-compat.md)).
- Aider calls `litellm.completion(...)`. This is Chat Completions through the litellm library. VERIFIED ([models.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/models.py)). That litellm sends `/chat/completions` for the `openai/` prefix is UNVERIFIED (memory; litellm source not read).
- Unknown model limits go in `.aider.model.metadata.json` (key `max_input_tokens`). Behavior settings go in `.aider.model.settings.yml`. VERIFIED ([adv-model-settings.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/config/adv-model-settings.md)).

#### b. Tools
- Text protocol only for the default coders. Aider sends no `tools` field except for the old function coders. VERIFIED (models.py `send_completion`).
- Edit formats: `whole`, `diff` (search/replace blocks), `diff-fenced`, `udiff`, `editor-diff`, `editor-whole`. VERIFIED ([edit-formats.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/more/edit-formats.md)).
- The default for an unknown model is `whole`. VERIFIED (models.py `ModelSettings.edit_format = "whole"`).
- Shell: the model suggests commands in fenced blocks and the user confirms. Flag `--suggest-shell-commands`, default true. VERIFIED ([args.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/args.py)).

#### c. Prompt size
- Own measurement, prompt source files: `editblock_prompts.py` 5723 bytes, `wholefile_prompts.py` 1869 bytes, `base_prompts.py` 2384 bytes. VERIFIED ([aider/coders](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders)).
- Third party: Lars de Ridder measured 0 tools and a "1.3K" system prompt. Version and unit not given. VERIFIED that the page says this ([link](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)).
- The repository map adds tokens to each request (`--map-tokens`). VERIFIED (args.py).

#### d. Streaming and timeouts
- Streaming is on by default and is not required. Flag `--stream` / `--no-stream`. VERIFIED (args.py).
- Timeout: 600 seconds. Flag `--timeout` (seconds). VERIFIED (models.py line 28, args.py, [main.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/main.py) line 529).
- Whether the 600 seconds is a total limit or an idle limit between chunks: could not confirm. I did not read litellm or httpx source.
- Whether SSE comment lines keep the connection alive: could not confirm. Same reason.

#### e. Reasoning display
- Streaming: reads `delta.reasoning_content`, then `delta.reasoning`. Non-streaming: `message.reasoning_content`, then `message.reasoning`. VERIFIED ([base_coder.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py), lines 1858-1861 and 1928-1933).
- A model setting `reasoning_tag` handles reasoning inside tags in the content. VERIFIED (models.py).

#### f. Session identifier and cache hints
- No session identifier is sent. Extra headers exist only for GitHub Copilot. VERIFIED by code reading (models.py).
- `cache_control: {"type":"ephemeral"}` is added only when `--cache-prompts` is on and the model setting `cache_control` is true. Both default to off. VERIFIED ([chat_chunks.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/chat_chunks.py), args.py).
- `prompt_cache_key`: not found in the source (grep).

#### g. Compaction
- Aider summarizes old chat history with the weak model when the history is larger than `max_chat_history_tokens`. Default: `min(max(max_input_tokens / 16, 1024), 8192)`. Flag `--max-chat-history-tokens`. VERIFIED (models.py, args.py).
- Context limit source: litellm model data, else `.aider.model.metadata.json`. VERIFIED (adv-model-settings.md).
- "Aider never *enforces* token limits, it only *reports* token limit errors from the API provider." VERIFIED ([token-limits.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/troubleshooting/token-limits.md)).
- What the server sees: the system prompt and the file contents are sent again each turn. Old turns become a summary, so the prefix after the system prompt changes. VERIFIED by code reading (base_coder.py); not run.
- For Ollama only, Aider sets `num_ctx` to the request size times 1.25 plus 8192. VERIFIED (models.py, [ollama.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/llms/ollama.md)). This does not apply to a plain OpenAI-compatible endpoint.

#### h. Known problems with small local models
- Docs: "Most local models are just barely capable of working with aider". The docs name the small default context window of Ollama and quantization as causes of edit errors. VERIFIED ([edit-errors.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/troubleshooting/edit-errors.md)).
- [3010](https://github.com/Aider-AI/aider/issues/3010): a local Ollama model cannot see files added to the chat (closed). Title VERIFIED.
- [3880](https://github.com/Aider-AI/aider/issues/3880): open models through Ollama do not work well (closed). Title VERIFIED.
- [3199](https://github.com/Aider-AI/aider/issues/3199): Ollama generator error (open). Title VERIFIED.
- Timeout issues with local models: none found with two searches.

---

### 3. Cline (VS Code 4.1.26, SDK)

Status: version 4.0.0 (2026-06-26) moved the extension to a shared Cline SDK runtime. VERIFIED ([CHANGELOG.md](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/CHANGELOG.md), GitHub release date).

#### a. Provider configuration and API
- Settings UI: API Provider "OpenAI Compatible", then Base URL, API Key, Model ID and model configuration (Max Output Tokens, Context Window size). VERIFIED ([openai-compatible.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/provider-config/openai-compatible.mdx)).
- Provider id `openai-compatible`, "OpenAI-compatible chat completions endpoint". Key env `OPENAI_API_KEY`, key optional. VERIFIED ([builtins.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/builtins.ts)).
- API: Chat Completions. Only the `openai` family uses the Responses API by default. VERIFIED (builtins.ts `inferProtocol`).
- A model can override the format: `default` (chat), `openai-responses`, `r1`. VERIFIED ([model-values.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/sdk/model-catalog/model-values.ts)).
- The transport is the Vercel AI SDK: `@ai-sdk/openai-compatible` `^3.0.67`, `ai` `^7.0.136`. VERIFIED ([openai-compatible.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/vendors/openai-compatible.ts), [package.json](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/package.json)).
- Other local providers: `lmstudio` (OpenAI-compatible, `http://localhost:1234/v1`) and `ollama` (native Ollama API, not `/v1`). VERIFIED (builtins.ts).

#### b. Tools
- Native tool calling. VERIFIED ([all-cline-tools.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/tools-reference/all-cline-tools.mdx)).
- Tool names: `read_files`, `search_codebase`, `run_commands`, `fetch_web_content`, `apply_patch`, `editor`, `skills`, `ask_question`, `submit_and_exit`. VERIFIED (same page).
- `editor`: `{path, old_text?, new_text, insert_line?}`. It creates the file if the file does not exist. `apply_patch`: `{input}`. `run_commands`: `{commands: string[]}`. VERIFIED ([schemas.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/tools/schemas.ts)).
- A session gets `editor` or `apply_patch`, not both. `apply_patch` goes to GPT and Codex models. Other models get `editor`. VERIFIED (all-cline-tools.mdx).
- History: native tool calling was added as a setting in 3.35.0 (2025-10-31). It became the default in 3.39.0 (2025-12-02). VERIFIED (CHANGELOG.md, GitHub release dates).
- The old XML names `read_file`, `replace_in_file`, `execute_command` are no longer used. VERIFIED (all-cline-tools.mdx). The exact version that removed the XML protocol: could not confirm (the changelog has no such entry; 4.0.0 is the likely point).
- Risk: two changelog entries fix cases where Cline removed all tools from the request for custom OpenAI-compatible models, because the capability list was empty or inferred. VERIFIED (CHANGELOG.md, lines 269 and 280).

#### c. Prompt size
- Own measurement: `act.ts` 3743 bytes, `yolo.ts` 4607 bytes. VERIFIED ([system prompt directory](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/shared/src/prompt/system)). Tool definitions were not measured.
- Third party: Lars de Ridder measured 11 tools, tool definitions "13.5K", system prompt "11.1K". That was a 3.x version, before the SDK. VERIFIED that the page says this ([link](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)). It does not describe 4.1.26.

#### d. Streaming and timeouts
- Streaming is always on. Cline calls `streamText`, and the AI SDK sends `stream: true`. VERIFIED ([ai-sdk.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/ai-sdk.ts) line 2417; [AI SDK source](https://github.com/vercel/ai/blob/main/packages/openai-compatible/src/chat/openai-compatible-chat-language-model.ts) line 582 at main `70e45d58`, 2026-11-11). The pinned 3.0.67 was not read.
- No explicit request timeout is set for `openai-compatible`. The limits come from the Node HTTP client (undici): `headersTimeout` and `bodyTimeout`, 300 seconds each. VERIFIED from the Cline code comment ([net.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/shared/net.ts)); undici source not read.
- Cline sets both limits to 0 (off) when the provider is `lmstudio`, `ollama`, `openai-compatible` or `litellm` **and** the base URL is on a local network (loopback, private ranges, link-local, a host name without a dot, `.local`, `.internal`). VERIFIED ([cline-session-factory.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/sdk/cline-session-factory.ts)).
- For a public host name, for example behind a tunnel, the 300-second limits stay. A turn with no bytes for 5 minutes fails with `UND_ERR_BODY_TIMEOUT`. VERIFIED by code reading; see issues 13371 and 13464.
- No config key for this timeout was found for `openai-compatible`. A timeout setting (`timeoutMs`, legacy name `requestTimeoutMs`, default 300,000 ms) exists only for the Ollama provider. VERIFIED ([ollama.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/vendors/ollama.ts)).
- The Cline CLI: could not confirm. I found no matching timeout override in `apps/cli`.
- SSE comment lines as keepalive: could not confirm by test. The undici limits count silence on the wire, so any bytes should reset them (inference from the Cline comment).

#### e. Reasoning display
- Cline shows `reasoning-delta` parts from the AI SDK. VERIFIED (ai-sdk.ts line 1582).
- The AI SDK reads `delta.reasoning_content ?? delta.reasoning`. VERIFIED ([AI SDK source](https://github.com/vercel/ai/blob/main/packages/openai-compatible/src/chat/openai-compatible-chat-language-model.ts) line 824, main `70e45d58`).
- No other progress field was found.

#### f. Session identifier and cache hints
- For `openai-compatible`, Cline sends only headers that the user configures. `X-Task-ID` goes only to the `cline` and `cline-pass` providers. VERIFIED ([request-headers.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/request-headers.ts)).
- `prompt_cache_key`: not found in the providers (grep). `cache_control`: only in the Anthropic-compatible path. VERIFIED by grep.

#### g. Compaction
- Auto Compact. Trigger: 90% of the maximum input tokens. Maximum input is 90% of the context window when only the window is known. That is about 81% of the window. VERIFIED ([compaction-shared.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/context/compaction-shared.ts), [auto-compact.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/features/auto-compact.mdx)).
- Other constants: target 70%, keep 20,000 recent tokens, summary up to 8,192 output tokens, tool results cut to 2,000 characters. VERIFIED (compaction-shared.ts).
- Default strategy `agentic` (a model writes the summary), with fallback `basic`. VERIFIED ([compaction.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/context/compaction.ts) line 297).
- Context limit source: the user setting "Context Window size". Default for an unknown OpenAI-compatible model: 128,000. VERIFIED (builtins.ts line 566; [api.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/shared/api.ts) `openAiModelInfoSafeDefaults`).
- What the server sees: one summary request, then a rewritten history (summary plus recent messages). The prefix changes. VERIFIED by code reading; not run.

#### h. Known problems with small local models
- [13371](https://github.com/cline/cline/issues/13371) and [13464](https://github.com/cline/cline/issues/13464): `UND_ERR_BODY_TIMEOUT` with a local model (closed, 2026-08). VERIFIED (title, start of 13371).
- [12829](https://github.com/cline/cline/issues/12829): 4.1.2 stuck on "Thinking..." with local Ollama models (closed). Title VERIFIED.
- [7772](https://github.com/cline/cline/issues/7772): Auto Compact does not trigger on some llama-server models; the conversation goes past the window (closed). VERIFIED (title, start of body).
- [5683](https://github.com/cline/cline/issues/5683): local model outputs tool calls as text (closed). Title VERIFIED.
- [6494](https://github.com/cline/cline/issues/6494), [5048](https://github.com/cline/cline/issues/5048): wrong context size with LM Studio (closed). Titles VERIFIED.
- [10781](https://github.com/cline/cline/issues/10781), [13003](https://github.com/cline/cline/issues/13003): the LiteLLM provider called `/responses` instead of `/chat/completions` (closed). Titles VERIFIED.

---

### 4. Roo Code (3.54.0, archived)

Status: the repository is archived. The last commit and the last release are from 2026-05-15. VERIFIED (GitHub API).
The 3.53.0 changelog says that the first team moves to a different product (Roomote) and that a community team continues the plugin. VERIFIED ([CHANGELOG.md](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/CHANGELOG.md)).
The continuation is [Zoo-Code-Org/Zoo-Code](https://github.com/Zoo-Code-Org/Zoo-Code): 2,109 stars, release v3.96.0 on 2026-11-07, and its README says that it continues Roo Code. VERIFIED (GitHub API, README). I did not read the Zoo Code source. The facts below are for Roo Code 3.54.0.

#### a. Provider configuration and API
- Settings UI, provider "OpenAI Compatible" (internal id `openai`). Stored keys: `openAiBaseUrl`, `openAiApiKey`, `openAiModelId`, `openAiCustomModelInfo`, `openAiHeaders`, `openAiStreamingEnabled`, `openAiR1FormatEnabled`. VERIFIED ([provider-settings.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/packages/types/src/provider-settings.ts) lines 240-249, [openai.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/openai.ts)).
- API: Chat Completions through the `openai` npm package (`client.chat.completions.create`). VERIFIED (openai.ts).
- The UI label "OpenAI Compatible": UNVERIFIED (memory; the docs site was not read).

#### b. Tools
- Native tool calling only. Each request sends `tools`, `tool_choice` and `parallel_tool_calls` (default true). VERIFIED (openai.ts lines 159-164).
- History. 3.36.13 (2025-12-18): the default changed from XML to native. 3.37.0 (2025-12-22): XML selection deprecated, native forced for new tasks. 3.42.0 (2026-01-22) and the next release: XML code removed. VERIFIED (CHANGELOG.md).
- Default edit tools: `apply_diff` `{path, diff}` and `write_to_file` `{path, content}`. VERIFIED ([tools.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/shared/tools.ts) `TOOL_GROUPS`, [native-tools](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/prompts/tools/native-tools)).
- Optional edit tools, added per model through `includedTools`: `edit` `{file_path, old_string, new_string, replace_all?}`, `search_replace`, `edit_file`, `apply_patch` `{patch}`. VERIFIED (tools.ts, native-tools).
- Shell: `execute_command` `{command, cwd, timeout}` (all three required) and `read_command_output`. VERIFIED ([execute_command.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/prompts/tools/native-tools/execute_command.ts)).
- Always available: `ask_followup_question`, `attempt_completion`, `switch_mode`, `new_task`, `update_todo_list`, `run_slash_command`, `skill`. VERIFIED (tools.ts).

#### c. Prompt size
- Own measurement: the native tool definition source files are 55,694 bytes in total. This is an upper limit, because it includes code. VERIFIED (native-tools directory). The system prompt was not measured.
- Third-party measurement: could not confirm. One web search found none for Roo Code.

#### d. Streaming and timeouts
- Streaming is on by default (`openAiStreamingEnabled ?? true`). The user can switch it off. VERIFIED (openai.ts line 104).
- Timeout: VS Code setting `roo-cline.apiRequestTimeout`, in seconds, default 600, range 0 to 3600. VERIFIED ([timeout-config.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/utils/timeout-config.ts), [package.json](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/package.json) line 361).
- A value of 0 returns `undefined` to the OpenAI SDK. The SDK then uses its own default of 10 minutes. Thus 0 does not remove the limit. VERIFIED by code reading (timeout-config.ts; [openai-node client.ts](https://github.com/openai/openai-node/blob/master/src/client.ts) `DEFAULT_TIMEOUT = 600000`).
- The OpenAI SDK clears its timer when the response headers arrive. Thus the timeout is a limit on the time to the headers, not on the stream. VERIFIED by code reading (openai-node `fetchWithTimeout`, default branch on 2026-11-11). Roo Code pins `openai` `^5.12.2`; that version was not read.
- No undici idle-timeout override was found (grep for `headersTimeout`, `bodyTimeout`). The 300-second undici limits possibly apply during the stream. Could not confirm.
- SSE comment keepalive: could not confirm.

#### e. Reasoning display
- The OpenAI Compatible handler shows `delta.reasoning_content` as reasoning. It also shows text inside `<think>` tags in `delta.content` as reasoning. It does not read `delta.reasoning`. VERIFIED (openai.ts lines 178-207).
- The LM Studio handler uses only the `<think>` tag matcher. VERIFIED ([lm-studio.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/lm-studio.ts) line 107).
- The base class for other vendors reads `reasoning_content` and `reasoning`. VERIFIED ([base-openai-compatible-provider.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/base-openai-compatible-provider.ts) line 151).

#### f. Session identifier and cache hints
- Headers: `HTTP-Referer`, `X-Title: Roo Code`, `User-Agent: RooCode/<version>`, plus user headers from `openAiHeaders`. No session or task identifier. VERIFIED ([constants.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/constants.ts), openai.ts).
- `cache_control: {type: "ephemeral"}` on the system message and the last two user messages, only when the model info has `supportsPromptCache`. Default false. VERIFIED (openai.ts lines 112-150; [openai.ts types](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/packages/types/src/providers/openai.ts) line 593).
- `prompt_cache_key`: not found in this handler (grep).

#### g. Compaction
- "Condense context" is on by default (`autoCondenseContext ?? true`). The threshold setting `autoCondenseContextPercent` defaults to 100. VERIFIED ([ClineProvider.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/webview/ClineProvider.ts) lines 2024-2025).
- Trigger: context percent >= threshold, **or** tokens > `contextWindow * 0.9 - reservedTokens`. `reservedTokens` is the model max tokens, else 8192. VERIFIED ([context-management/index.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/context-management/index.ts)).
- With defaults and a 32,768 window, the trigger is at about 21,299 tokens (my arithmetic from the formula).
- Context limit source: `openAiCustomModelInfo.contextWindow`. Default 128,000. VERIFIED (types openai.ts line 595).
- What the server sees: a summary request, then system prompt, tool definitions and one user message with the summary ("fresh start"). The prefix changes after the system prompt. VERIFIED by code reading ([condense/index.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/condense/index.ts)).
- If the summary fails, Roo Code removes old messages (sliding window). On a context-window error it retries up to 3 times and keeps 75% each time. VERIFIED (context-management/index.ts; [Task.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/task/Task.ts) lines 134-135).

#### h. Known problems with small local models
- [10684](https://github.com/RooCodeInc/Roo-Code/issues/10684): local vLLM with Devstral returns `400 Unexpected role 'user' after role 'tool'` (closed, 18 comments). VERIFIED (title, start of body). The client sends a user message directly after a tool message; some chat templates reject this.
- [6814](https://github.com/RooCodeInc/Roo-Code/issues/6814): poor tool calling with gpt-oss (closed). Title VERIFIED.
- [9551](https://github.com/RooCodeInc/Roo-Code/issues/9551): native tool calls fail for Kimi K2 Thinking (closed). Title VERIFIED.
- [2462](https://github.com/RooCodeInc/Roo-Code/issues/2462): no context length setting (closed). Title VERIFIED.
- Changelog: "Filter Ollama models without native tool support (PR #10735)". After the XML removal, a model without native tool calls cannot use Roo Code. VERIFIED (CHANGELOG.md line 310).
- Timeout issues with llama.cpp: none found with two searches.

---

### 5. Continue (2.0.0 final)

Status: the README says "The `continuedev/continue` repository is no longer actively maintained and is read-only for all users" and names a "Final 2.0.0 Release". VERIFIED ([README.md](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/README.md)).
The repository is not archived, and the last push was 2026-11-05. VERIFIED (GitHub API).
Continue has two clients with different behavior: the IDE extension (`core`, `gui`) and the CLI (`extensions/cli`). The README recommends the CLI over the JetBrains plugin.

#### a. Provider configuration and API
- Config file `config.yaml`. A custom endpoint is a `models` entry with `provider: openai`, `model`, `apiBase`, `apiKey`. `config.json` is deprecated. VERIFIED ([openai.mdx](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/docs/customize/model-providers/top-level/openai.mdx)).
- API: Chat Completions (`chat/completions`). `useLegacyCompletionsEndpoint: true` forces `completions`. VERIFIED (openai.mdx, [OpenAI.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/llms/OpenAI.ts)).
- Risk: with `provider: openai`, a model name that matches `^o[0-9]+` or `gpt-[5-9]` goes to `/responses`, also on a custom `apiBase`. `useResponsesApi: false` stops this. VERIFIED ([index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/index.ts) line 1023, OpenAI.ts line 221, openai.mdx).

#### b. Tools
- IDE extension: native tools only when the model name matches a list (for `openai`: `gpt-4` and later, `o` series, `codex`, `exaone`, `gpt-oss`, names that start with `gemma`) or when the config sets `capabilities: [tool_use]`. VERIFIED ([toolSupport.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/toolSupport.ts), [reference.mdx](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/docs/reference.mdx) line 83).
- If not, the IDE extension uses a text protocol. The system message describes the tools, and the model answers with a fenced block that starts with ```` ```tool ```` and `TOOL_NAME:`, with `BEGIN_ARG`/`END_ARG` style arguments. VERIFIED ([streamNormalInput.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/gui/src/redux/thunks/streamNormalInput.ts) lines 112-118, [toolCodeblocks/index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/systemMessageTools/toolCodeblocks/index.ts)).
- IDE tool names: `create_new_file` `{filepath, contents}`, `edit_existing_file` `{filepath, changes}`, `single_find_and_replace` `{filepath, old_string, new_string, replace_all?}`, `multi_edit` `{filepath, edits[]}`, `run_terminal_command` `{command, waitForCompletion?}`. VERIFIED ([builtIn.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/builtIn.ts), [definitions](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/definitions)).
- `multi_edit` replaces `edit_existing_file` and `single_find_and_replace` only for "recommended agent models". VERIFIED ([tools/index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/index.ts)).
- CLI tool names: `Write` `{filepath, content}`, `Edit` `{file_path, old_string, new_string, replace_all?}`, `MultiEdit`, `Bash` `{command, timeout?}`, `Read`, `List`, `Search`, `Fetch`, `Diff`, `Checklist`, `Subagent`, `Skills`, `AskQuestion`, `Status`, `Exit`, `ReportFailure`, `UploadArtifact`. VERIFIED ([builtInToolNames.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/tools/builtInToolNames.ts), [tools](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/tools)).
- Whether the CLI has the same text-protocol fallback: could not confirm (one grep in `extensions/cli/src/stream` found no capability check).

#### c. Prompt size
- Could not confirm. I did not measure it, and one web search found no third-party measurement.

#### d. Streaming and timeouts
- Chat requests send `stream: true`. VERIFIED (OpenAI.ts line 502). The core also has a non-streaming path for `completionOptions.stream === false`. VERIFIED ([index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/index.ts) lines 742 and 1213). A documented user key for it: could not confirm (not in reference.mdx).
- Timeout key: `requestOptions.timeout`, in seconds. Default 7200 seconds (2 hours). VERIFIED ([getAgentOptions.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/packages/fetch/src/getAgentOptions.ts) lines 12-13, reference.mdx line 117).
- The OpenAI adapter passes the same value to the OpenAI SDK option `timeout`, which the SDK reads as milliseconds. A set value of 300 would thus be 300 ms in that path. VERIFIED that the line exists ([OpenAI.ts adapter](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/packages/openai-adapters/src/apis/OpenAI.ts) line 48); the effect is my reading and is not tested.
- Idle timeout and SSE comment keepalive: could not confirm.

#### e. Reasoning display
- Continue reads `delta.reasoning_content`, then `delta.reasoning`, and also `delta.reasoning_details`. It makes a message with role `thinking`. VERIFIED ([openaiTypeConverters.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/openaiTypeConverters.ts) lines 384-395).

#### f. Session identifier and cache hints
- No session header and no `prompt_cache_key` or `cache_control` were found in the OpenAI class or the OpenAI adapter (grep on two files). A wider search was not made.

#### g. Compaction
- IDE extension: before each request, Continue removes the oldest messages until the request fits `contextLength`. VERIFIED ([countTokens.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/countTokens.ts) lines 505-530).
- IDE context limit source: `defaultCompletionOptions.contextLength`. Default 32,768; default `maxTokens` 4096. VERIFIED ([constants.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/constants.ts), reference.mdx line 105).
- The IDE has a summary function (`compactConversation`). Whether the IDE starts it automatically: could not confirm. VERIFIED that the function exists ([conversationCompaction.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/util/conversationCompaction.ts)).
- CLI: auto-compact when input tokens > `contextLimit - maxTokens - min(max(maxTokens, 20% of (contextLimit - maxTokens)), 15000)`. VERIFIED ([compaction.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/compaction.ts) lines 266-289).
- CLI context limit default: 200,000. VERIFIED ([tokenizer.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/util/tokenizer.ts) line 12).
- What the server sees: with IDE pruning, the oldest messages disappear and the prefix after the system message changes. With CLI compaction, a summary replaces the history. VERIFIED by code reading; not run.

#### h. Known problems with small local models
- [8187](https://github.com/continuedev/continue/issues/8187): Continue ignores `contextLength` with the `openai` provider and a local server (closed). VERIFIED (title, start of body).
- Native tools are off for most local model names unless the user sets `capabilities: [tool_use]`. VERIFIED (toolSupport.ts).
- Other issues for llama.cpp tool calls or timeouts: none found with four searches. The repository is read-only, so new reports do not arrive.

---

### Comparison

| Client | API used | Tool protocol | Edit and shell tool names | Streaming required | Timeout default and config key | Shows reasoning field | Session id sent | Compaction trigger |
|---|---|---|---|---|---|---|---|---|
| OpenCode 2.2.7 | Chat Completions (Responses by a second package) | Native | `edit`, `write`, `shell` (`patch` for some GPT ids) | Yes, always | Headers 300 s, idle 900 s; `settings.headerTimeout`, `settings.chunkTimeout`, `settings.timeout` | `reasoning_content`, `reasoning`, `reasoning_text`, `reasoning_details` | Yes: `x-opencode-session-id`, `x-session-affinity`, `X-Session-Id`; `prompt_cache_key` opt-in | window minus max(15%, 16k); unknown model = 200k window |
| Aider 0.86 | Chat Completions through litellm | Text (whole file or search/replace blocks) | None (edit formats; shell blocks confirmed by the user) | No (`--no-stream`) | 600 s; `--timeout` | `reasoning_content`, then `reasoning` | No | History summary above `max_chat_history_tokens` (1,024 to 8,192); no limit enforcement |
| Cline 4.1.26 | Chat Completions (AI SDK) | Native | `editor` (`apply_patch` for GPT), `run_commands` | Yes, always | No explicit limit; undici 300 s header and idle, off for local-network URLs; no key | `reasoning_content`, then `reasoning` | No | About 81% of the window; default window 128k |
| Roo Code 3.54.0 (archived) | Chat Completions (`openai` package) | Native only | `apply_diff`, `write_to_file`, `execute_command` | No (default on) | 600 s to headers; `roo-cline.apiRequestTimeout` | `reasoning_content` and `<think>` tags | No | 100% of window or `0.9 * window - max output`; default window 128k |
| Continue 2.0.0 (not maintained) | Chat Completions; `/responses` for `o*` and `gpt-5+` names | Native if the name matches or `capabilities: [tool_use]`; else text code blocks | IDE: `create_new_file`, `edit_existing_file`, `single_find_and_replace`, `run_terminal_command`. CLI: `Write`, `Edit`, `Bash` | No in code (default on; no documented key found) | 7200 s; `requestOptions.timeout` | `reasoning_content`, then `reasoning`, `reasoning_details` | None found | IDE: prune oldest at `contextLength` (default 32,768). CLI: formula above (default 200k) |

### Items that I could not confirm

1. Aider: if the 600-second timeout is a total limit or an idle limit; if SSE comments keep the connection alive (litellm and httpx not read).
2. Aider: that litellm sends `/chat/completions` for the `openai/` prefix (memory only).
3. Cline: the timeout behavior of the CLI; the exact version that removed the XML tool protocol; the pinned AI SDK 3.0.67 (I read `main`).
4. Cline, Roo Code, Continue: SSE comment keepalive behavior. No client was run.
5. Roo Code: if undici 300-second idle limits apply during a stream; the behavior of the pinned `openai` 5.12.2; the UI label; the system prompt size.
6. Continue: prompt size; if the IDE compacts automatically; if the CLI has the text-tool fallback; the unit mismatch effect of `requestOptions.timeout` in the OpenAI adapter; session headers outside the two files read.
7. OpenCode: tool definition size for v2; llama.cpp discovery; the v2 docs advice for Ollama `num_ctx`.
8. Third-party prompt measurements exist for old versions only (one source, unit not stated). None is for the versions read here.
9. Zoo Code (the Roo Code continuation): source not read.

## B.4 Clients, group 2 (full facts): Crush, Goose, Codex CLI, Zed agent, Qwen Code

Date of research: 2026-11-11. Clients: Crush, Goose, Codex CLI, Zed agent, Qwen Code.

### How to read this file

- VERIFIED = I read the source file, the document or the issue for this research.
- UNVERIFIED = the statement comes from a search summary, from memory or from an inference. The text says which.
- "Own byte count" = I counted the bytes of the file. I divided by 4 for a rough token number. Nobody measured tokens.
- Each link is a permalink to the commit that I read.

Versions read (all VERIFIED with `gh api` and `git log`):

| Client | Repository | Latest release | Commit read |
|---|---|---|---|
| Crush | charmbracelet/crush | v0.100.0 (2026-11-05) | `1b7582d` (2026-11-10) |
| Fantasy (Crush LLM library) | charmbracelet/fantasy | v0.48.0 (2026-11-10) | `f933734` |
| Goose | aaif-goose/goose (block/goose redirects here) | v1.59.0 (2026-11-10) | `721edae` (2026-11-11) |
| Codex CLI | openai/codex | rust-v0.167.1 (2026-11-10) | `5228d94` (2026-11-11) |
| Zed | zed-industries/zed | v1.27.0 (2026-11-04) | `985bbf4` (2026-11-11) |
| Qwen Code | QwenLM/qwen-code | CLI 0.27.1 (`package.json`) | `7e95e85` (2026-11-11) |

---

### 1. Crush

#### a. Custom provider configuration and API

- VERIFIED. The primary configuration is now a `crushrc` file. It is a Bash file with built-in commands. Paths by priority: `./.crushrc`, `./crushrc`, `~/.config/crush/crushrc`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Example: `provider add deepseek --type completions --base-url "https://api.deepseek.com/v1" --api-key "$DEEPSEEK_API_KEY"` and `model add deepseek/deepseek-chat --name "Deepseek V3" --context-window 64000 --default-max-tokens 5000`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Provider types: `responses` (OpenAI), `completions` (other OpenAI-compatible servers), `messages` (Anthropic-compatible). The old names `openai`, `openai-compat` and `anthropic` still work. Local types: `llamacpp`, `omlx`, `lmstudio`, `litellm`, `ollama`, with `--discover-models true`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Type `completions` uses Chat Completions (`/chat/completions`). Crush enables the Responses API on this path only for Copilot and OpenCode Go/Zen. [coordinator.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/coordinator.go#L1380)
- VERIFIED. JSON configuration (`crush.json`, keys `providers`, `options.request_timeout`, `options.disable_auto_summarize`) still exists. [config.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/config/config.go#L479)

#### b. Tool protocol and tool shapes

- VERIFIED. Crush uses native tool calling (the `tools` field). [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. Tool names and arguments ([tools directory](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/tools)):
  - `bash` {`description`, `command`, `working_dir`?, `run_in_background`?, `auto_background_after`?}
  - `edit` {`file_path`, `old_string`, `new_string`, `replace_all`?}
  - `multiedit` {`file_path`, `edits[]`}
  - `write` {`file_path`, `content`}
  - `view` {`file_path`, `offset`?, `limit`?}
- VERIFIED. If a tool call has no id, Crush sets `tool-call-<index>`. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)

#### c. Size of system prompt and tools

- Own byte count. `coder.md.tpl` is 21,896 bytes (about 5.5k tokens). The tool description files are 19,878 bytes (about 5k tokens) before the JSON schemas. [template](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/templates/coder.md.tpl)
- Could not confirm a published token measurement. I tried one web search.

#### d. Streaming and timeouts

- VERIFIED. Crush always streams. It calls `Chat.Completions.NewStreaming` with `stream_options.include_usage = true`. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. Key: `request_timeout` under `options` (JSON) or `option request-timeout SECONDS` (crushrc). `DefaultRequestTimeout` is 2 minutes. The JSON schema tag says `default=60`; the code and the tag disagree. `0` disables the timer. [config.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/config/config.go#L479)
- VERIFIED. First part: Crush waits `max(request_timeout, 5 minutes)`. After each received stream part, the idle limit is `request_timeout`. The timeout error is retryable. [request_guard.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/request_guard.go)
- VERIFIED. The SDK transport has a separate 10-minute response-header timeout. [request_compression.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/request_compression.go#L39)
- VERIFIED. Retries: SDK retries are 0; Fantasy retries 3 times. [retry.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/retry.go#L115)
- VERIFIED. A chunk with no choices or with an empty delta makes no stream part. So it does not reset the idle timer. Only content, tool-call and reasoning deltas reset it. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. The SSE decoder ignores comment lines (lines that start with `:`). So SSE comments do not reset the timer. [ssestream.go](https://github.com/charmbracelet/openai-go/blob/216db9e71b83/packages/ssestream/ssestream.go#L123)
- VERIFIED. The keep-alive part type (`StreamPartTypeKeepalive`) comes only from the Anthropic provider. [anthropic.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/anthropic/anthropic.go#L1686)
- Result for ATLAS: send HTTP headers at once. Send a real delta (reasoning is sufficient) in less than 5 minutes, then one each 2 minutes or less.

#### e. Reasoning display

- VERIFIED. Crush reads `reasoning_content` and `reasoning` from the delta. It shows them as reasoning parts. It sends reasoning back as `reasoning_content` in the history. [language_model_hooks.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openaicompat/language_model_hooks.go#L107)
- Could not confirm another progress field.

#### f. Session identifier and cache hints

- VERIFIED. Each LLM request has the headers `x-session-id` and `x-session-affinity`. The value is the XXH3 hash of the session UUID. Title and summary calls have them too. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1680), [session.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/session/session.go#L29)
- VERIFIED. Crush sets `cache_control` only for Anthropic, Bedrock and Vercel. I found no `prompt_cache_key` for the `completions` type (grep of `internal/agent`).

#### g. Context compaction

- VERIFIED. Trigger: remaining tokens are 20,000 or fewer for windows above 200,000 tokens. For smaller windows: remaining tokens are 20% of the window or fewer. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L59)
- VERIFIED. The window comes from `--context-window` or from model discovery. If the window is 0, Crush does not summarize. Disable with `disable_auto_summarize`. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1216)
- VERIFIED. After the summary, the history starts at the summary message with role `user`. The server sees a new prefix. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1868)

#### h. Known problems with small local models

All VERIFIED with `gh issue view`:
- [#4193](https://github.com/charmbracelet/crush/issues/4193): `request-timeout 0` does not disable the transport timeout. Ollama prefill above 10 minutes fails.
- [#2073](https://github.com/charmbracelet/crush/issues/2073): qwen2.5-coder:7b and llama3.1:8b return JSON text, not a tool call.
- [#4055](https://github.com/charmbracelet/crush/issues/4055): Crush replays malformed tool-call arguments; Ollama returns 400.
- [#3734](https://github.com/charmbracelet/crush/issues/3734): an empty assistant message poisons the session with llama.cpp.
- [#3284](https://github.com/charmbracelet/crush/issues/3284): summarization fails with thinking llama.cpp models.
- [#3996](https://github.com/charmbracelet/crush/issues/3996): session lock after a `max_tokens` finish with reasoning only (Ollama).
- [#4200](https://github.com/charmbracelet/crush/issues/4200): `missing required parameter: description` with Ollama.

---

### 2. Goose

#### a. Custom provider configuration and API

- VERIFIED. The repository moved: `block/goose` redirects to `aaif-goose/goose`.
- VERIFIED. A custom provider is a JSON file in `~/.config/goose/custom_providers/`. Keys: `name`, `engine` (`openai`, `anthropic` or `ollama`), `display_name`, `description`, `api_key_env`, `base_url`, `models[]` with `name` and `context_limit`, `headers`, `supports_streaming`, `requires_auth`. [providers.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/getting-started/providers.md)
- VERIFIED. More keys in source: `timeout_seconds`, `base_path`, `session_id_header_override`, `dynamic_models`, `toolshim`, `preserves_thinking`, `auth`. [declarative.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/declarative.rs#L155)
- VERIFIED. Alternative: the built-in OpenAI provider with `OPENAI_HOST`, `OPENAI_BASE_PATH` (default `v1/chat/completions`), `OPENAI_BASE_URL`, `OPENAI_CUSTOM_HEADERS`, `OPENAI_TIMEOUT` (default 600). [providers.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/getting-started/providers.md)
- VERIFIED. API selection: a path with `chat/completions` forces Chat Completions. A path with `responses` forces the Responses API. If not, Goose decides by the model name. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)

#### b. Tool protocol and tool shapes

- VERIFIED. Goose uses native tool calling. Developer tools have no prefix ([developer extension](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/agents/platform_extensions/developer)):
  - `write` {`path`, `content`}
  - `edit` {`path`, `before`, `after`}
  - `shell` {`command`, `timeout_secs`?}
  - `tree`, `read_image`
- VERIFIED. Tools from other extensions have the name form `extension__tool`.
- VERIFIED. A text tool shim exists for models without tool calling: `GOOSE_TOOLSHIM`, `GOOSE_TOOLSHIM_BACKEND`, `GOOSE_TOOLSHIM_OLLAMA_MODEL`. [environment-variables.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/guides/environment-variables.md)

#### c. Size of system prompt and tools

- Own byte count. `system.md` is 1,232 bytes as a template. Goose adds extension instructions at run time. `tiny_model_system.md` is 839 bytes. [prompts](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/prompts)
- Could not confirm the run-time size or a published measurement.

#### d. Streaming and timeouts

- VERIFIED. `stream` is true by default. `supports_streaming: false` turns it off. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)
- VERIFIED. `DEFAULT_TIMEOUT_SECONDS = 600`. Keys: `timeout_seconds` (custom provider file) or `OPENAI_TIMEOUT`. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)
- VERIFIED. For a streaming request the timeout is a deadline for the response headers. After that it is a read-idle timeout (`reqwest` `read_timeout`). The connect timeout is 30 s. A test `streaming_request_survives_beyond_total_timeout` exists. [api_client.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/api_client.rs#L569)
- VERIFIED. Retries: 3, first interval 1 s, maximum interval 30 s. [retry.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/retry.rs)
- UNVERIFIED (inference). The read timeout is at byte level. So SSE comment lines and empty chunks should reset it. I did not test this.
- Result for ATLAS: send HTTP headers in less than 600 s. Then send some bytes each 600 s or less.

#### e. Reasoning display

- VERIFIED. Goose reads `reasoning_content` first, then `reasoning`, and also `reasoning_details`. [formats/openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/formats/openai.rs#L128)
- VERIFIED. The CLI shows thinking only if `GOOSE_CLI_SHOW_THINKING` is set and stdout is a terminal. The default is off. [output.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-cli/src/session/output.rs#L552)

#### f. Session identifier and cache hints

- VERIFIED. Header `agent-session-id` on built-in OpenAI and on custom providers. `session_id_header_override` changes the header name. Other header constants: `agent-tool-call-request-id`, `agent-working-dir`. [session_context.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/session_context.rs), [openai_def.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/providers/openai_def.rs#L205)
- VERIFIED. Goose adds `prompt_cache_key` = session id only on the Responses path, not on Chat Completions. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs#L372)

#### g. Context compaction

- VERIFIED. Trigger: usage above 80% of the context limit (`GOOSE_AUTO_COMPACT_THRESHOLD`, `0.0` disables). A second cap is `GOOSE_AUTO_COMPACT_TOKEN_LIMIT`, default 225,000 tokens. [lib.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-context-management/src/lib.rs#L32)
- VERIFIED. Context limit order: `GOOSE_CONTEXT_LIMIT`, the model `context_limit`, discovery from `/v1/models` field `data[].meta.n_ctx` (the llama.cpp form), a built-in model table, then 128,000. [context_limit.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/context_limit.rs), [model.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/model.rs#L11)
- VERIFIED. After compaction the server sees a summary message, a continuation text and the latest user text. The old messages are not sent. [context_mgmt](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/context_mgmt/mod.rs)

#### h. Known problems with small local models

Titles VERIFIED with `gh search issues`. I did not read the bodies.
- [#12544](https://github.com/aaif-goose/goose/issues/12544): reasoning effort is not passed to llama.cpp.
- [#11142](https://github.com/aaif-goose/goose/issues/11142): reasoning models give empty content (`max_tokens` shared by reasoning and content).
- [#12547](https://github.com/aaif-goose/goose/issues/12547): "null result from llama cpp".
- [#13339](https://github.com/aaif-goose/goose/issues/13339): built-in web-search skills confuse local Ollama models.
- [#13369](https://github.com/aaif-goose/goose/issues/13369): auto-compaction triggers far below the threshold.
- [#13344](https://github.com/aaif-goose/goose/issues/13344): tool-result messages omit `tool_call_id` (ACP path).

---

### 3. Codex CLI

#### a. Custom provider configuration and API

- VERIFIED. Chat Completions is removed. `WireApi` has only `Responses`. `wire_api = "chat"` gives this error: "`wire_api = "chat"` is no longer supported. How to fix: set `wire_api = "responses"` in your provider config." [model-provider-info/src/lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. OpenAI announced the removal on 2025-12-09, with a hard error from February 2026. [discussion 7782](https://github.com/openai/codex/discussions/7782)
- Result for ATLAS: Codex needs `POST {base_url}/responses` with SSE. A Chat Completions endpoint alone does not serve Codex.
- VERIFIED. Provider table `[model_providers.<id>]`. Keys: `name`, `base_url`, `env_key`, `env_key_instructions`, `experimental_bearer_token`, `auth`, `wire_api`, `capabilities`, `query_params`, `http_headers`, `env_http_headers`, `request_max_retries`, `stream_max_retries`, `stream_idle_timeout_ms`, `websocket_connect_timeout_ms`, `requires_openai_auth`, `supports_websockets`. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. Flags `--oss` and `--local-provider` (`lmstudio` or `ollama`). Config key `oss_provider`. [shared_options.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/utils/cli/src/shared_options.rs#L25), [discussion 7782](https://github.com/openai/codex/discussions/7782)
- VERIFIED. Built-in `ollama` (port 11434) and `lmstudio` (port 1234) use the Responses API at `http://localhost:<port>/v1`. The `ollama-chat` provider is removed. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- UNVERIFIED. File path `~/.codex/config.toml` and top-level key `model_provider`. The docs moved to developers.openai.com; I did not fetch them. [docs/config.md](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/docs/config.md)
- UNVERIFIED (search summary). Guides say that current `llama-server` has `/v1/responses`. One report says that llama.cpp rejects Codex tools whose `type` is not `function`. [unsloth #5141](https://github.com/unslothai/unsloth/issues/5141)

#### b. Tool protocol and tool shapes

- VERIFIED. Codex sends tools in the Responses `tools` field. Tool types in source: `function`, `namespace`, `tool_search`, `web_search`, `custom` (freeform). [tool_spec.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/tools/src/tool_spec.rs#L23)
- VERIFIED. For an unknown model slug the fallback is: `shell_type: UnifiedExec`, `apply_patch_tool_type: None`. [model_info.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/model_info.rs#L97)
- VERIFIED. Codex registers `apply_patch` only if the model has `apply_patch_tool_type`. The only type is `Freeform` (a `custom` tool, not a JSON function). So an unknown local model gets no `apply_patch` tool. [spec_plan.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/spec_plan.rs#L1290), [openai_models.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/protocol/src/openai_models.rs)
- VERIFIED. Shell tool: function `exec_command` {`cmd` (required), `workdir`, `tty`, `yield_time_ms`, `max_output_tokens`, `shell`, `login`}, `strict: false`. Second tool: `write_stdin` {`session_id`, `chars`, `yield_time_ms`, `max_output_tokens`}. [shell_spec.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/handlers/shell_spec.rs)
- VERIFIED. `exec_command` intercepts a shell command that calls `apply_patch`. So a local model edits files with `exec_command`. [exec_command.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/handlers/unified_exec/exec_command.rs#L180)
- Could not confirm the exact tool list that an unknown model receives by default (for example if `web_search` is in it). I read the type enum, not a captured request.

#### c. Size of system prompt and tools

- Own byte count. The fallback base instructions `prompt.md` are 20,903 bytes (about 5.2k tokens). [prompt.md](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/prompt.md)
- UNVERIFIED (search summary, page not fetched). Alex Fazio measured about 8,497 input tokens for a minimal session on Codex CLI v0.114.0. [article](https://codex.danielvaughan.com/2026/04/19/system-prompts-compared-codex-gemini-claude-code/)

#### d. Streaming and timeouts

- VERIFIED. `stream` is always true. `store` is false. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L1196)
- VERIFIED. Defaults: `stream_idle_timeout_ms` 300,000; `stream_max_retries` 5; `request_max_retries` 4 (maximum 100 each). Retry on 5xx and transport errors, not on 429. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. The request has no total timeout (`timeout: None`). [provider.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-client/src/provider.rs#L86)
- VERIFIED. The idle timer runs for each wait for the next SSE event, also the first one. On timeout the error is "idle timeout waiting for SSE". [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L583)
- VERIFIED. The SSE library ignores comment lines; they make no event. So comments do not reset the timer. [eventsource-stream event_stream.rs](https://github.com/jpopesculian/eventsource-stream/blob/master/src/event_stream.rs#L70) (library master, Codex pins 0.2.3)
- VERIFIED. Codex ignores unknown event types and `response.in_progress`. Each received event restarts the timer. So a repeated `response.in_progress` data event is a keep-alive. [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L536)
- VERIFIED. The stream must end with `response.completed`. If not, the error is "stream closed before response.completed". [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L583)

#### e. Reasoning display

- VERIFIED. Codex handles `response.reasoning_summary_text.delta` and `response.reasoning_text.delta`. [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L410)
- VERIFIED. Config keys: `hide_agent_reasoning` (default false) and `show_raw_agent_reasoning` (default false). [config_toml.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/config/src/config_toml.rs#L392)
- UNVERIFIED (inference from names). Summary deltas show by default. Raw `reasoning_text` deltas show only with `show_raw_agent_reasoning = true`.
- Codex does not read `reasoning_content`; that is a Chat Completions field.

#### f. Session identifier and cache hints

- VERIFIED. Headers: `session-id`, `thread-id`, `x-client-request-id` (thread id), `x-openai-subagent` (for example `compact`, `review`). [headers.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/requests/headers.rs), [endpoint/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/endpoint/responses.rs#L86)
- VERIFIED. Body: `prompt_cache_key` (session-derived by default) and `client_metadata`. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L711), [common.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/common.rs#L285)
- VERIFIED. There is no top-level `instructions` field. Codex puts the base instructions at the front of `input` as a `developer` message. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L1196)

#### g. Context compaction

- VERIFIED. Unknown model: `context_window` 272,000, effective 95%. Override with `model_context_window` and `model_auto_compact_token_limit`. [model_info.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/model_info.rs#L97)
- VERIFIED. Trigger: token use reaches `min(configured limit, 90% of context window)`. [openai_models.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/protocol/src/openai_models.rs#L579)
- Result for ATLAS: the user must set `model_context_window`. If not, Codex thinks the window is 272,000 tokens.
- VERIFIED. For a non-OpenAI, non-Azure provider, compaction is local: Codex sends one more Responses request with a summarization prompt. [capabilities.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider/src/capabilities.rs#L24)
- VERIFIED. New history: initial context, retained user messages (maximum 20,000 tokens), then one summary message with a fixed prefix. [compact.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/compact.rs#L380)

#### h. Known problems with small local models

- VERIFIED. [#35758](https://github.com/openai/codex/issues/35758) (open): `--oss` with LM Studio fails. Codex expects a `models` field in the model list; LM Studio returns `data`. Codex never reaches `/v1/responses`.
- Titles VERIFIED: [#43140](https://github.com/openai/codex/issues/43140) (`response.failed` waits for EOF and an idle timeout can replace it), [#55578](https://github.com/openai/codex/issues/55578) (terminal SSE failures shown as idle timeouts).
- UNVERIFIED (search summary): llama.cpp rejects non-function tools from Codex 0.123.0. [unsloth #5141](https://github.com/unslothai/unsloth/issues/5141)
- Could not confirm if Codex calls `GET {base_url}/models` for a plain custom provider. I read `should_refresh_models` but did not trace all conditions. [manager.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/manager.rs#L956)

---

### 4. Zed agent

#### a. Custom provider configuration and API

- VERIFIED. File: Zed `settings.json`. Keys: `language_models.openai_compatible.<provider-id>.api_url`, `available_models[]`, `custom_headers`. Model keys: `name`, `display_name`, `max_tokens` (the context window), `max_output_tokens`, `max_completion_tokens`, `reasoning_effort`, `capabilities`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md), [language_model.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/settings_content/src/language_model.rs#L424)
- VERIFIED. Capability defaults: `tools` true, `images` false, `parallel_tool_calls` false, `prompt_cache_key` false, `chat_completions` true, `interleaved_reasoning` false, `max_tokens_parameter` false. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. Default API: `POST {api_url}/chat/completions`. With `capabilities.chat_completions: false`, Zed uses the Responses endpoint. [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L1220), [open_ai_compatible.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_models/src/provider/open_ai_compatible.rs#L312)
- VERIFIED. The API key comes from the keychain or from `<PROVIDER_ID>_API_KEY`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. Zed also has separate providers `llama.cpp`, `ollama` and `lmstudio`. The `llama.cpp` provider reads the context length from `/props`. [use-a-local-model.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-a-local-model.md)

#### b. Tool protocol and tool shapes

- VERIFIED. Zed uses native tool calling (`tools`, `tool_choice`, `parallel_tool_calls`). [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L735)
- VERIFIED. Tool names and arguments ([tools directory](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/tools)):
  - `edit_file` {`path`, `edits[]` of {`old_text`, `new_text`}}. Matching is fuzzy. [edit_session.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/tools/edit_session.rs#L46)
  - `write_file` {`path`, `content`}
  - `terminal` {`command`, `cd`, `timeout_ms`?, `head_lines`?, `tail_lines`?}; a `sandboxed_terminal` variant adds `allow_hosts`.
  - Others: `read_file`, `grep`, `find_path`, `list_directory`, `move_path`, `delete_path`, `create_directory`, `copy_path`, `diagnostics`, `fetch`, `web_search`, `spawn_agent`.

#### c. Size of system prompt and tools

- Own byte count. `system_prompt.hbs` is 19,815 bytes as a template (about 5k tokens). [system_prompt.hbs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/templates/system_prompt.hbs)
- Could not confirm the size of the tool definitions or a published measurement.

#### d. Streaming and timeouts

- VERIFIED. `stream` is true for all models except names that start with `o1-`. Zed sends `stream_options` when it streams. [completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/completion.rs#L84)
- VERIFIED. The application HTTP client has no read timeout (`read_timeout: None`). Connect timeout 10 s, TCP keep-alive 30 s. [main.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/zed/src/main.rs#L513), [reqwest_client.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/reqwest_client/src/reqwest_client.rs#L33)
- VERIFIED. I found no timeout in the agent thread code (grep of `thread.rs`). Retries: 4 attempts, base delay 5 s. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L182)
- VERIFIED. The SSE reader keeps only lines that start with `data:`. It ignores comments. A chunk with no choices is accepted. [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L1092), [chat_completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_model_core/src/chat_completion.rs#L85)
- Result for ATLAS: Zed waits as long as the TCP connection stays open. No config key for a request timeout was found.

#### e. Reasoning display

- VERIFIED. Zed reads `reasoning` first, then `reasoning_content`, and also `reasoning_details`. It makes Thinking events for the agent panel. [chat_completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_model_core/src/chat_completion.rs#L113)
- VERIFIED. With `capabilities.interleaved_reasoning: true`, Zed sends prior thinking back as `reasoning_content`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- UNVERIFIED. The docs say that `reasoning_effort` "enables thinking in the agent panel". I did not confirm if Zed hides received reasoning when this key is not set.

#### f. Session identifier and cache hints

- VERIFIED. No session header by default. With `capabilities.prompt_cache_key: true`, Zed sends body field `prompt_cache_key` = thread id. [completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/completion.rs#L229), [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L4154)
- VERIFIED. `custom_headers` gives fixed headers only. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)

#### g. Context compaction

- VERIFIED. Setting `agent.auto_compact` {`enabled`: true, `threshold`: "90%"}. The threshold can be a percentage, a positive token count or a negative count (tokens remaining). [default.json](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/assets/settings/default.json#L1294)
- VERIFIED. Auto-compaction runs only if the context window is 80,000 tokens or more (`MIN_COMPACTION_CONTEXT_WINDOW`). Below that, Zed only warns the user. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L121)
- Result for ATLAS: with a small model (`max_tokens` below 80,000), Zed sends the full history until the server rejects it.
- VERIFIED. The context limit is the configured `max_tokens`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. After compaction the server sees: system prompt, retained user messages (last 80,000 bytes), a user message "The previous conversation was compacted. Use this summary as context: ...", then later messages. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L5228)

#### h. Known problems with small local models

- VERIFIED (body read). [#57166](https://github.com/zed-industries/zed/issues/57166): llama.cpp returns "request exceeds the available context size" at 16,384 tokens; Zed does not truncate.
- Titles VERIFIED: [#65017](https://github.com/zed-industries/zed/issues/65017) (llama.cpp models think when thinking is disabled), [#53135](https://github.com/zed-industries/zed/issues/53135) (inline assistant cannot handle thinking from an OpenAI-compatible provider), [#58443](https://github.com/zed-industries/zed/issues/58443) (unable to add a local provider).

---

### 5. Qwen Code

#### a. Custom provider configuration and API

- VERIFIED. File: `~/.qwen/settings.json` (user) or `.qwen/settings.json` (project). [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. Key `modelProviders.openai[]` with `id`, `name`, `envKey`, `baseUrl`, `wireApi`, `generationConfig`. A custom provider id needs `providerProtocol`. `baseUrl` is the `/v1` root. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)
- VERIFIED. `generationConfig` keys: `timeout`, `maxRetries`, `streamIdleTimeoutMs`, `contextWindowSize`, `customHeaders`, `extra_body`, `samplingParams`, `enableCacheControl`, `toolResultContentFormat`, `splitToolMedia`. [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. Environment variables only: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`. [auth.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/auth.md)
- VERIFIED. Default API is Chat Completions through the `openai` npm SDK (5.11.0). `wireApi: "responses"` selects `/v1/responses`. There is no automatic fallback. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)

#### b. Tool protocol and tool shapes

- VERIFIED. Native tool calling. Names: `edit`, `write_file`, `read_file`, `run_shell_command`. [tool-names.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/tool-names.ts#L22)
  - `edit` {`file_path`, `old_string`, `new_string`, `replace_all`?, `record_as_artifact`?} [edit.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/edit.ts#L926)
  - `write_file` {`file_path`, `content`} (interface fields; I did not read its JSON schema) [write-file.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/write-file.ts#L81)
  - `run_shell_command` {`command`, `is_background`, `timeout`?, `description`?, `directory`?} [shell.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/shell.ts#L7093)

#### c. Size of system prompt and tools

- Could not confirm. `prompts.ts` is 92,759 bytes but it holds several prompts. [prompts.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/prompts.ts)
- UNVERIFIED (search summary). A testdino.com benchmark measures 11 agents and says Qwen Code totals include background memory calls. [benchmark](https://testdino.com/blog/harness-overhead-benchmark)

#### d. Streaming and timeouts

- VERIFIED. Streaming calls send `stream: true` and `stream_options: {include_usage: true}`. Non-streaming calls send `stream: false`. [pipeline.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/pipeline.ts#L1285)
- VERIFIED. `timeout`: default 120,000 ms. It covers connect and first response only. `0` disables. Env: `QWEN_CODE_API_TIMEOUT_MS`. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. `streamIdleTimeoutMs`: default 240,000 ms between chunks. Env: `QWEN_STREAM_IDLE_TIMEOUT_MS`. `0` disables. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts)
- VERIFIED. Stream lifetime cap: 900,000 ms (15 minutes) for one stream. Chunks do not refresh it. Only env `QWEN_STREAM_MAX_LIFETIME_MS` changes it; `settings.json` cannot. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. `maxRetries` default 3. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts)
- VERIFIED (openai-node master, not the pinned 5.11.0). The SDK decoder ignores SSE comment lines. So comments do not reset the idle guard. [streaming.ts](https://github.com/openai/openai-node/blob/master/src/core/streaming.ts#L708)
- UNVERIFIED (inference). A data chunk with empty choices is an SDK chunk, so it should reset the idle guard. I did not read `withStreamGuards`.
- Result for ATLAS: defaults require headers in 120 s, a chunk each 240 s, and the full stream in 15 minutes.

#### e. Reasoning display

- VERIFIED. Qwen Code reads `reasoning_content` first, then `reasoning`. [converter.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/converter.ts#L1628)
- VERIFIED (docs). The transcript has thinking blocks; `Ctrl+O` expands or collapses them. [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. For model names with `qwen3`, it copies `reasoning_content` to `reasoning` in the history that it sends. [default.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/provider/default.ts)

#### f. Session identifier and cache hints

- VERIFIED. Header `session_id` goes only to three Alibaba hosts over HTTPS. A custom endpoint gets no session id by default. [outbound-session-id.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/outbound-session-id.ts)
- VERIFIED. Opt-in: a `customHeaders` value can hold `${session_id}`. It needs `outboundCorrelation.allowDynamicHeaderValues: true`. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)
- VERIFIED. The default provider adds only `User-Agent: QwenCode/<version>`. The `metadata` object is DashScope only. [default.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/provider/default.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)

#### g. Context compaction

- VERIFIED. Key `context.autoCompactThreshold`, default 0.85. Trigger = `min(0.85 x window, window - 20,000 - 13,000)`; if that ceiling is not positive, `0.85 x window`. Example: a 64,000 window compacts at about 31,000 tokens. [chatCompressionService.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/services/chatCompressionService.ts#L112)
- VERIFIED. Context window: `contextWindowSize`, else a model-name table, else 200,000. No server query was found. [tokenLimits.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/tokenLimits.ts#L17)
- VERIFIED. After compaction the history is a summary plus restored recent files (default 5) and images (default 3). [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)

#### h. Known problems with small local models

- VERIFIED (body read). [#13415](https://github.com/QwenLM/qwen-code/issues/13415): local Qwen3.x names map to a 1,000,000 window; compaction never runs; llama.cpp returns 400.
- VERIFIED (body read). [#14203](https://github.com/QwenLM/qwen-code/issues/14203): a memory catalog at the request tail changes each request; llama.cpp re-processes the full prompt.
- VERIFIED (body read). [#4028](https://github.com/QwenLM/qwen-code/issues/4028): one question took 8 min 33 s in Qwen Code and 2 min 32 s in the llama.cpp web UI.
- Titles VERIFIED: [#12878](https://github.com/QwenLM/qwen-code/issues/12878) and [#13853](https://github.com/QwenLM/qwen-code/issues/13853) (tools without `parameters` break strict servers), [#14112](https://github.com/QwenLM/qwen-code/issues/14112) (vLLM rejects `tool_choice: "required"`), [#14096](https://github.com/QwenLM/qwen-code/issues/14096) (vLLM overflow errors not recognized), [#16159](https://github.com/QwenLM/qwen-code/issues/16159), [#15855](https://github.com/QwenLM/qwen-code/issues/15855) (`contextWindowSize` removed automatically).

---

### Comparison table

| Client | API used | Tool protocol | Edit tool names | Streaming required | Timeout default and config key | Shows reasoning field | Session id sent | Compaction trigger |
|---|---|---|---|---|---|---|---|---|
| Crush | Chat Completions (type `completions`) | Native `tools` | `edit`, `multiedit`, `write`, `bash` | Yes, always | First part max(`request_timeout`, 5 min); then `request_timeout` 2 min idle; 10 min header limit | `reasoning_content`, `reasoning` | Headers `x-session-id`, `x-session-affinity` | Remaining <= 20% of window (<= 20k above 200k) |
| Goose | Chat Completions by default; Responses by path or model | Native `tools`; optional text shim | `edit`, `write`, `shell` | Default yes; `supports_streaming: false` allowed | 600 s for headers, then 600 s read idle; `timeout_seconds`, `OPENAI_TIMEOUT` | `reasoning_content`, `reasoning`; CLI display off by default | Header `agent-session-id` | 80% of limit (`GOOSE_AUTO_COMPACT_THRESHOLD`) |
| Codex CLI | Responses only | Native Responses tools | `exec_command` (no `apply_patch` for unknown models) | Yes, always | 300 s between SSE events; `stream_idle_timeout_ms` | `response.reasoning_summary_text.delta` | Headers `session-id`, `thread-id`; body `prompt_cache_key` | min(configured, 90% of window); window 272k if not set |
| Zed agent | Chat Completions by default; Responses by capability | Native `tools` | `edit_file`, `write_file`, `terminal` | Yes (not for `o1-` names) | No read timeout; no key found | `reasoning`, `reasoning_content` | None by default; `prompt_cache_key` if capability on | 90% (`agent.auto_compact.threshold`); off below 80k window |
| Qwen Code | Chat Completions by default; Responses by `wireApi` | Native `tools` | `edit`, `write_file`, `run_shell_command` | Yes for the main loop | 120 s first response (`timeout`); 240 s idle (`streamIdleTimeoutMs`); 15 min stream cap | `reasoning_content`, `reasoning` | None by default; opt-in `${session_id}` header | 85% or window minus 33k (`context.autoCompactThreshold`) |

### Items not confirmed

1. Codex: config file path and `model_provider` key (docs site not fetched).
2. Codex: exact default tool list for an unknown model; whether `GET /models` is called for a plain custom provider.
3. Codex: which reasoning deltas show by default (inference from key names).
4. Codex with llama.cpp: tool-type rejection report (search summary only).
5. Goose: SSE comments reset the read timeout (inference, not tested).
6. Qwen Code: empty chunks reset the idle guard (inference); system prompt and tool token size.
7. Zed: reasoning display without `reasoning_effort`; tool definition size.
8. All clients: no token measurement by a named third party was fetched. Sizes are own byte counts.
9. Goose issue bodies and some Crush, Zed, Qwen and Codex issue bodies were not read (titles only).

---

# Part C. Engines against the ATLAS engine contract

The ATLAS engine contract, from the task: GBNF and JSON-schema constrained output, the `/embedding` endpoint, per-layer hidden states (through one local patch), control vectors, KV cache quantization, parallel slots, and GGUF on CUDA, ROCm, Metal and Vulkan.

## C.1 llama.cpp: master against the ATLAS pin

- Pin: commit `2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1` (2026-05-10).
- Master on 2026-11-11: commit `aa75ff3239f9cc675b081697deda9e1b112345c6` (2026-11-10). Master is 3,182 commits ahead of the pin. VERIFIED ([compare](https://github.com/ggml-org/llama.cpp/compare/2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1...aa75ff3239f9cc675b081697deda9e1b112345c6), GitHub API).
- The release marked "latest" is v0.9.0 (2026-11-04). VERIFIED ([releases](https://github.com/ggml-org/llama.cpp/releases)).
- Sources for this section, unless a line gives a different one: the server README [at the pin](https://github.com/ggml-org/llama.cpp/blob/2e97c5f96f9fe2bb26f794a348e05d7a1c74baa1/tools/server/README.md) and [at master](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/tools/server/README.md). I compared the two files and their flag lists. All lines are VERIFIED unless marked.

### C.1.1 Contract items

| Item | At the pin | At master | Effect on ATLAS |
|---|---|---|---|
| Tool calling with `--jinja` | Default on | Default on. Chat parsers are now in `common/parsers/`; a Gemma 4 parser exists ([gemma4.cpp](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/common/parsers/gemma4.cpp), format name `peg-gemma4`). If the parser existed at the pin: not checked. | No flag change. |
| Lazy grammar | Not in the README | Not in the README. The name `grammar_lazy` is in the server source (`server-schema.cpp`, `server-task.cpp`, `server-common.cpp`). | No documented contract. ATLAS must not depend on its details. |
| `parallel_tool_calls` | Request field, off by default, "only supported on some models" | Same | No change. |
| `--reasoning-format` | `none`, `deepseek`, `deepseek-legacy`; default `auto` | Same. New flags `--reasoning-effort`, `--reasoning-preserve`. New endpoint `POST /v1/chat/completions/control` (action `reasoning_end`; needs `reasoning_control: true`). | Optional new control. |
| `cache_prompt`, `id_slot` | `cache_prompt` default true | Same. The reply now gives `timings.cache_n` and `usage.prompt_tokens_details.cached_tokens`. | ATLAS can measure cache reuse for each request. |
| Context checkpoints | `--ctx-checkpoints` default 32; `--checkpoint-every-n-tokens` | `--ctx-checkpoints` default 32. `--checkpoint-every-n-tokens` is **removed**; `-cms, --checkpoint-min-step N` (default 8192) replaces it. | The ATLAS start script must not pass the removed flag. |
| Slot save and restore | `--slot-save-path`; `/slots/{id}?action=` with `save`, `restore` or `erase` | Same | No change. See C.1.4 for Qwen3.5. |
| `--cache-ram`, `--cache-reuse` | `--cache-ram` default 8192 MiB | Same | No change. |
| Embeddings with pooling none | `POST /embeddings` with `--pooling none` returns unnormalized embeddings for all tokens. `/v1/embeddings` needs a pooling type other than none. | Same. New flag `--embd-normalize`. | No change. |
| Per-layer hidden states | Not available. ATLAS patch. | **Not available.** See C.1.2. | The patch stays. |
| Control vectors | `--control-vector`, `--control-vector-scaled`, `--control-vector-layer-range` (at load time) | Same. I found no endpoint that changes a control vector at run time. `llama_set_adapter_cvec` is in the public header. | No change. One vector set for each server process. |
| KV cache quantization | `-ctk`, `-ctv` (f32, f16, bf16, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1) | Same | No change. |
| Parallel slots | `-np, --parallel`, default auto | Same. New flag `--kv-unified-per-slot`; its effect: not checked. | No change. |
| Gemma 4 template | `google-gemma-4-31B-it.jinja` and `-interleaved.jinja` | Same files | See C.1.3. |
| Qwen3.5 template | `Qwen3.5-4B.jinja` | Same file | See C.1.4. |
| Function-calling document | 426 lines | 428 lines. It does not name Gemma 4 or Qwen3.5. ([docs/function-calling.md](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/docs/function-calling.md)) | The document is not a source for these models. |

### C.1.2 Per-layer hidden states and the ATLAS patch

- The ATLAS patch is `inference/patches/expose-hidden-states.patch` in [inferstep/ATLAS](https://github.com/inferstep/ATLAS). It changes `tools/server/server-context.cpp`. It installs a `cb_eval` callback, reads the tensors named `l_out-{N}` and adds them to the reply of an embedding task. VERIFIED (patch read through the GitHub API).
- At master, the public header has no function for hidden states of a selected layer. `cb_eval` is still in the header. VERIFIED ([include/llama.h](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/include/llama.h)).
- The tensor name `l_out` is still in the model files in `src/models/`. VERIFIED (code search at master).
- Upstream decisions:
  - [PR 20785](https://github.com/ggml-org/llama.cpp/pull/20785), server activation capture endpoints: closed 2026-03-20, not merged. VERIFIED.
  - [PR 27073](https://github.com/ggml-org/llama.cpp/pull/27073), "llama: hidden-state extraction API + tools + server endpoint" (`POST /hidden-states`): closed 2026-08-15, not merged. VERIFIED.
  - [Issue 27112](https://github.com/ggml-org/llama.cpp/issues/27112), the proposal for it: closed as stale 2026-10-25. VERIFIED.
  - [PR 26995](https://github.com/ggml-org/llama.cpp/pull/26995), "api: expose selected layer input pooling": open. VERIFIED.
  - [PR 30732](https://github.com/ggml-org/llama.cpp/pull/30732), "server: support return_last_hidden_state on chat completions": open. VERIFIED.
- An internal API now exists in [src/llama-ext.h](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/src/llama-ext.h): `llama_set_embeddings_layer_inp`, `llama_get_embeddings_layer_inp`. It captures the input of a layer for speculative decoding. It is not in the public header. The pinned file does not have it. VERIFIED.
- Hypothesis, not tested: the input of layer N+1 is the output of layer N, so this internal API could replace the `cb_eval` capture.
- The server source is now in many files (`server-context.cpp`, `server-chat.cpp`, `server-schema.cpp`, `server-stream.cpp`, `server-task.cpp` and others). VERIFIED (file list at master). The patch needs a rebase.

**Answer: an upgrade does not remove the need for the local patch.**

### C.1.3 Gemma 4

- Gemma 4 uses a tool-call form that is not JSON: `call:tool{key:<|"|>value<|"|>}`. VERIFIED (template and parser files).
- [PR 31915](https://github.com/ggml-org/llama.cpp/pull/31915) (open, 2026-11-08) says: "Since Gemma 4 cannot use `json-schema-to-grammar`, it accepted any valid Gemma 4 object". VERIFIED. Thus, on current master the Gemma 4 tool grammar does not enforce the argument schema of the tool.
- Related: [PR 23247](https://github.com/ggml-org/llama.cpp/pull/23247) and [PR 30722](https://github.com/ggml-org/llama.cpp/pull/30722) are open. [PR 29115](https://github.com/ggml-org/llama.cpp/pull/29115) (merged) corrected the grammar for `tool_choice = required`. Titles and states VERIFIED.

### C.1.4 Qwen3.5

- `src/models/qwen35.cpp` uses a hybrid, recurrent memory (`llama_memory_hybrid`). VERIFIED ([file](https://github.com/ggml-org/llama.cpp/blob/aa75ff3239f9cc675b081697deda9e1b112345c6/src/models/qwen35.cpp)).
- [Issue 24055](https://github.com/ggml-org/llama.cpp/issues/24055) (**open**): "Context checkpoints always invalidated on hybrid/recurrent models". After the checkpoint flag change, the server processes the full prompt again for Qwen3.5 and Qwen3.6. The correction, [PR 25592](https://github.com/ggml-org/llama.cpp/pull/25592), is open. [PR 25472](https://github.com/ggml-org/llama.cpp/pull/25472) (merged 2026-07-12) corrects one bounded case only. VERIFIED.
- [Issue 25913](https://github.com/ggml-org/llama.cpp/issues/25913) (closed 2026-10-08): slot save and restore gave no prompt reuse on hybrid models. VERIFIED.
- Other reports: [24714](https://github.com/ggml-org/llama.cpp/issues/24714) (full prompt processing, closed), [24066](https://github.com/ggml-org/llama.cpp/issues/24066) (Vulkan speed decrease, open), [27560](https://github.com/ggml-org/llama.cpp/issues/27560) (crash on Windows with Vulkan and default checkpoints, open), [23446](https://github.com/ggml-org/llama.cpp/issues/23446) (video memory increase, closed). Titles and states VERIFIED.
- Hypothesis, not tested: the pin has the old checkpoint flag, so the pin possibly does not have the defect of issue 24055.

### C.1.5 Changes since 2026-05-10 that can break ATLAS

- **Removed flags:** `--checkpoint-every-n-tokens`; `--mlock`, `--mmap`, `--no-mmap`, `--direct-io`, `--no-direct-io` (replaced by `-lm, --load-mode MODE` with `auto`, `none`, `mmap`, `mlock`, `mmap+mlock`, `dio`); `--ctx-size-draft`, `--spec-draft-ctx-size`, `--spec-replace`, `--spec-draft-replace`; `--hf-file-v`, `--hf-repo-v`; `--model-vocoder`, `--tts-use-guide-tokens`; `--license`.
- **Changed defaults:** `--timeout` 600 s to 3600 s. The built-in `--tools` list changed (`apply_diff` and `get_datetime` removed, `get_info` added). The values of `--spec-type` changed.
- **Public API:** `llama_set_warmup` is removed. Added: `llama_batch_ext_*`, `llama_process`, `llama_version`, `llama_sampler_copy` and others. VERIFIED (the two versions of `include/llama.h`).
- **New and useful:**
  - [PR 23884](https://github.com/ggml-org/llama.cpp/pull/23884) (merged 2026-05-29): in stream mode the server sends the HTTP headers when the slot starts. Before, the headers came after prompt processing, which caused client header timeouts ([issue 22997](https://github.com/ggml-org/llama.cpp/issues/22997)). VERIFIED. The pin does not have this change.
  - `--sse-ping-interval N` (default 30 s; request field `sse_ping_interval`): "SSE comment pings emitted while the stream stays silent". These are SSE comments. Crush, Codex CLI and Qwen Code ignore SSE comments (Part B).
  - New endpoints: `/v1/responses` (it converts to Chat Completions), `/v1/responses/input_tokens`, `/v1/messages` and `/v1/messages/count_tokens` (Anthropic form).
  - The request field `return_progress` gives `prompt_progress` in stream mode.

## C.2 Other engines against the same contract

Key: **yes**, **no**, **partial**, **nf** (not found in the documents that I read), **nc** (not checked). A number in brackets is the source in the list below the table.

| Requirement | llama.cpp [1] | vLLM [2] | SGLang [3] | TabbyAPI + ExLlamaV3 [4] | MLX-LM server [5] | Ollama [6] | LM Studio [7] | mistral.rs [8] | NInfer [9] |
|---|---|---|---|---|---|---|---|---|---|
| GBNF grammar | yes | partial (`grammar` option, xgrammar or guidance) | partial (EBNF) | partial (EBNF) | no | nf (JSON schema only) | nf | partial (llguidance) | yes |
| JSON schema | yes | yes | yes | yes | no | yes (`format`) | yes | nc | yes |
| Embeddings for each token | yes (`--pooling none`) | nc | partial (`--is-embedding`) | partial (separate embedding model) | no | partial (pooled) | nc | partial (embedding models) | no |
| Per-layer hidden states | no (ATLAS patch) | partial (saves layers to storage for speculative decoding) | partial (`return_hidden_states`; modes `last`, `full`) | nf | nf | nf | no | nf | no |
| Control vectors | yes (at load time) | no (three PRs closed) | nf | nf | nf | no (issue open) | nf | nf | nf |
| KV cache quantization | yes | nc | nc | yes (2 to 8 bit) | yes (`--kv-bits`; no batching with it) | yes (`OLLAMA_KV_CACHE_TYPE`) | nc | nc | nc |
| Parallel requests | yes | yes (UNVERIFIED, memory) | yes (UNVERIFIED, memory) | yes | partial | yes (`OLLAMA_NUM_PARALLEL`, default 1) | yes (default 4, UNVERIFIED) | yes | yes (8 at most) |
| GGUF | yes | partial ("highly experimental", external plugin) | partial | no (EXL3) | no | yes | yes | yes | no (`.ninfer`) |
| CUDA | yes | yes | yes | yes | no | yes | nc | yes | RTX 5090 and DGX Spark only |
| ROCm | yes | yes | yes (AMD Instinct) | yes | no | yes | nc | nf | no |
| Metal | yes | partial (Apple GPU target in the install document) | partial (through MLX) | no | yes | yes | yes (MLX engine) | yes | no |
| Vulkan | yes | nf | nf | no | no | yes | nc | nf | no |

Sources:
1. llama.cpp: section C.1.
2. vLLM v0.33.0rc3: [structured_outputs.md](https://github.com/vllm-project/vllm/blob/HEAD/docs/features/structured_outputs.md), [automatic_prefix_caching.md](https://github.com/vllm-project/vllm/blob/HEAD/docs/features/automatic_prefix_caching.md), [extract_hidden_states.md](https://github.com/vllm-project/vllm/blob/HEAD/docs/features/speculative_decoding/extract_hidden_states.md), [gguf.md](https://github.com/vllm-project/vllm/blob/HEAD/docs/features/quantization/gguf.md). Control vectors: PRs [5807](https://github.com/vllm-project/vllm/pull/5807), [7906](https://github.com/vllm-project/vllm/pull/7906), [12870](https://github.com/vllm-project/vllm/pull/12870) closed without a merge. [PR 57185](https://github.com/vllm-project/vllm/pull/57185) (return the final prompt hidden state) is open. VERIFIED.
3. SGLang v0.5.23: [sampling_params.mdx](https://github.com/sgl-project/sglang/blob/HEAD/docs/docs/basic_usage/sampling_params.mdx), [server_arguments.mdx](https://github.com/sgl-project/sglang/blob/HEAD/docs/docs/advanced_features/server_arguments.mdx) (`--return-hidden-states-mode`, `--is-embedding`), [quantization.mdx](https://github.com/sgl-project/sglang/blob/HEAD/docs/docs/advanced_features/quantization.mdx), [README](https://github.com/sgl-project/sglang/blob/HEAD/README.md). VERIFIED.
4. TabbyAPI v1.6.6 and ExLlamaV3: [TabbyAPI README](https://github.com/theroyallab/tabbyAPI/blob/HEAD/README.md), [ExLlamaV3 README](https://github.com/turboderp-org/exllamav3/blob/HEAD/README.md). ExLlamaV3 supports Gemma 4 (not E2B and E4B) and Qwen 3.5. The last ExLlamaV2 release is v0.3.2 (2025-07-13). VERIFIED.
5. MLX-LM v0.32.2: [SERVER.md](https://github.com/ml-explore/mlx-lm/blob/HEAD/mlx_lm/SERVER.md). It says that the server is "not recommended for production". VERIFIED.
6. Ollama v0.40.16: [gpu.mdx](https://github.com/ollama/ollama/blob/HEAD/docs/gpu.mdx), [faq.mdx](https://github.com/ollama/ollama/blob/HEAD/docs/faq.mdx), [structured-outputs.mdx](https://github.com/ollama/ollama/blob/HEAD/docs/capabilities/structured-outputs.mdx). Control vectors: [issue 8110](https://github.com/ollama/ollama/issues/8110), open since 2024-12. VERIFIED.
7. LM Studio: [structured output](https://lmstudio.ai/docs/developer/openai-compat/structured-output) (VERIFIED: `json_schema`; GGUF models use llama.cpp grammar sampling, MLX models use Outlines). Parallel requests: [page](https://lmstudio.ai/docs/app/advanced/parallel-requests) (UNVERIFIED, search summary). Closed source.
8. mistral.rs v0.9.5: [README](https://github.com/EricLBuehler/mistral.rs/blob/HEAD/README.md). VERIFIED.
9. NInfer: [Neroued/ninfer](https://github.com/Neroued/ninfer) (README and serving document). VERIFIED.

### C.2.1 NInfer (the task asked for a check)

- The upstream repository is [github.com/Neroued/ninfer](https://github.com/Neroued/ninfer): 3,315 stars, Apache-2.0, created 2026-06-26, last push 2026-11-10. VERIFIED (GitHub API).
- [gitee.com/magicor/ninfer](https://gitee.com/magicor/ninfer) is a mirror, created 2026-10-13. Its description is the GitHub address. VERIFIED (Gitee API). `magicor/ninfer` does not exist on GitHub.
- The README says: "Native C++/CUDA inference for selected models on RTX 5090 and DGX Spark". It builds only for those two targets. VERIFIED.
- Supported models: Qwen3.6-27B, Qwen3.8-27B, Qwen3.6-35B-A3B, Qwen3.8-Flash-Next, GLM-5.3-Flash. It uses its own `.ninfer` files. VERIFIED.
- It has Chat Completions, Responses and Anthropic Messages endpoints, tools, JSON schema, GBNF, and shared-prefix caching. It has no embeddings endpoint and no hidden-state or control-vector function in its endpoint list. VERIFIED.
- **Result:** NInfer cannot run Gemma 4 12B or Qwen3.5-9B, and it does not run on a 16 GB GPU. It is not an option for ATLAS.

---

# Design implications for ATLAS 4.0

## 1. Which clients to support first, and why

**First group: OpenCode, Crush, Qwen Code.** The three are active, use Chat Completions with native tools, and stream by default.
- **OpenCode** is the best first target. It sends a session id on each request (`X-Session-Id`, `x-session-affinity`). Its timeouts have config keys (`settings.headerTimeout`, `settings.chunkTimeout`). Its idle limit is 900 s and any bytes reset it (code reading). The user can set the model window (`models.<id>.limit.context`).
- **Crush** has the strictest idle rule: a real delta each 2 minutes. Use it as the conformance test for the progress stream. It sends a session id.
- **Qwen Code** has the strictest start rule (120 s) and a 15-minute stream limit. It sends no session id by default.

**Second group: Goose, Zed, Cline.** They need no new protocol work. Goose reads the window from `/v1/models` and sends a session id. Zed has no timeouts but does not compact below an 80,000 window. Cline sends no session id.

**Later: Codex CLI.** It needs `/v1/responses` with the Responses event stream. It gives an unknown model only `exec_command` for edits. Do this after the Chat Completions path is proven, or put a gateway in front (A.4).

**Later or not: Aider.** It sends no tools. The ATLAS work on tool calls gives it nothing. It has had no release since 2025-08.

**Do not target: Roo Code (archived) and Continue (not maintained).** Zoo Code continues Roo Code; its source was not read.

## 2. Protocol requirements for the endpoint

Each requirement comes from a VERIFIED client fact in Part B, unless marked.

1. **Serve `POST /v1/chat/completions` with `stream: true` as the primary path.** Also accept `stream: false` (Goose, Roo Code, Aider, Continue and Qwen Code can send it).
2. **Send the HTTP response headers immediately**, before any model work. The shortest header limit is 120 s (Qwen Code).
3. **Send a real data delta at an interval of 60 s or less while ATLAS works.** Use a `reasoning_content` delta with a short progress text. All eight Chat Completions clients with native tools read `reasoning_content` (table B.1). Crush accepts it as stream activity. Do not rely on SSE comments.
4. **Remove the ATLAS progress text from the history that comes back.** Crush, Zed and Qwen Code can send prior reasoning back in later requests.
5. **Keep one turn below 15 minutes**, or document the Qwen Code variable `QWEN_STREAM_MAX_LIFETIME_MS`.
6. **End each stream correctly:** a `finish_reason`, then a usage chunk if the request has `stream_options.include_usage`, then `[DONE]`.
7. **Return tool calls only with names and argument shapes from the `tools` field of the request.** Do not keep a fixed list of tool names in ATLAS. Classify a tool by its schema (replace a string, write a file, run a command), because the names are different in each client and change between versions.
8. **Validate each tool call against the schema of the request before ATLAS returns it.** llama.cpp does not do this for Gemma 4 (C.1.3). Give each tool call an `id`.
9. **Make the request idempotent.** Clients retry after a timeout (3 to 5 times). ATLAS must connect a retry to the work that is in progress, and must stop the work when the client disconnects and no retry comes. If not, one slow turn becomes several turns on one GPU.
10. **Find the session.** Use `X-Session-Id` or `x-session-affinity` (OpenCode, Crush), `agent-session-id` (Goose), `session-id` (Codex). If none is present (Zed, Qwen Code, Cline, Aider), use a hash of the stable prompt prefix. This fallback is a design proposal, not a tested fact.
11. **Publish the context window.** Give `meta.n_ctx` in `/v1/models` (Goose reads it) and serve `/props` (the Zed `llama.cpp` provider reads it). Document the window key for each other client.
12. **Accept a history that is larger than the model window.** Most clients assume 128,000 to 272,000 tokens. ATLAS must compile the context and must not return a context-size error.
13. **Classify the request before ATLAS spends compute.** Clients also send title requests and summary requests on the same endpoint (Crush sends its session headers on both; Codex marks a compaction request with `x-openai-subagent`). These requests must go through a fast path.
14. **Normalize the message list.** Accept a user message directly after a tool message (Roo Code issue 10684), tools with no `parameters` (Qwen Code issues 12878 and 13853), and an assistant message with no content.

## 3. What to reuse from prior art

- **From optillm:** technique selection by model name. Give two or three model names (for example a fast one and a thorough one). No client change is necessary.
- **From Aider architect/editor:** the split between "decide the action" and "write the action in the strict format". It is the only pattern in this review with a measured gain (3 to 5 points with the same model in the two roles).
- **From headroom:** reversible compression of tool output, and the rule to keep the prompt prefix stable for the cache.
- **From filthy-tool-fixer and NanoProxy:** validation against the tool schema and a retry that states the error. For a 16 GB machine, do not copy the escalation to a second, larger model.
- **From KeepRoLLMing:** session affinity by prompt prefix.
- **From LiteLLM, llama-swap, claude-code-router:** do not write protocol conversion first. Recommend a gateway for Codex CLI and for Anthropic-protocol clients until the main path is proven.
- **Do not reuse:** conversation flattening (optillm), and a buffer of the full reply with no stream activity.

## 4. Engine recommendation

**Keep llama.cpp.** It is the only engine in this review that has GBNF, embeddings for each token, control vectors, KV cache quantization and GGUF on the four GPU back ends. No other engine has control vectors. SGLang is the only other engine with a documented hidden-state reply, but it has no control vectors and no Vulkan path.

**Do not make the engine upgrade a condition for the 4.0 endpoint.** Reasons:
- The upgrade does not remove the local patch (C.1.2), and the patch needs a rebase.
- The ATLAS endpoint, not llama.cpp, talks to the client. Thus the early headers and the SSE ping of new llama.cpp do not solve the client timeouts. ATLAS must send its own progress deltas.
- Master has an open cache defect for Qwen3.5 (issue 24055) and open Vulkan reports.

**Make the upgrade a separate, bounded experiment.** Steps: rebase the patch on a candidate commit; remove the deleted flags from the ATLAS start script; run the existing hidden-state tests; measure `timings.cache_n` for Gemma 4 and Qwen3.5 across ten turns at the pin and at the candidate. Decision rule: upgrade only if cache reuse is not worse for the two models and the patch tests are green. The gains to weigh are the Gemma 4 parser, the cache counters in the reply, and the Responses and Anthropic endpoints.

**Enforce the tool schema in ATLAS for Gemma 4,** at the pin and at master.

## 5. Risks

1. **No evidence for the central claim.** No project shows that per-turn TTC improves task completion under an agent client. ATLAS must measure this before it commits the plan. Smallest experiment: one client (OpenCode), one model, a fixed task set, the endpoint with TTC on and off, completion rate and time for each task.
2. **Timeouts and retries.** A turn of several minutes is outside the default limits of Qwen Code and Crush without progress deltas. A retry during a slow turn doubles the load.
3. **Progress in `reasoning_content` has side effects.** Goose hides it in the CLI by default. Three clients can send it back in the history.
4. **Client compaction.** Each client compacts with its own rule and changes the prefix. ATLAS state that depends on the transcript can be lost. Clients with a wrong window value send too much or compact too late.
5. **Tool names and shapes change.** OpenCode renamed tools between version 1 and 2. A fixed mapping in ATLAS will break.
6. **Gemma 4 tool grammar.** The schema is not enforced by the engine (PR 31915 is open).
7. **Qwen3.5 prompt cache on new llama.cpp.** Full prompt processing on each turn (issue 24055) multiplies the cost of each candidate.
8. **Patch maintenance.** Upstream closed two hidden-state endpoints without a merge. ATLAS will carry the patch for each upgrade.
9. **Client changes.** In the last 12 months Codex removed Chat Completions, Roo Code was archived, Continue stopped maintenance, and Cline and OpenCode changed their runtime. A client list is valid for a short time.
10. **Limits of this research.** All client facts come from code reading. No client was run against a slow endpoint. Prompt and tool sizes are byte counts of source files, not token measurements of real requests.

## Items not confirmed (combined)

- Part A: optillm keepalive during a technique; LiteLLM tool support on the Responses bridge; stream behavior of llama-swap during a model load; the lower parts of the filthy-tool-fixer and NanoProxy READMEs; the task count of the Aider benchmark.
- Part B: see the lists at the end of B.3 and B.4. The most important ones: no live test of any timeout or keepalive; no token measurement of a real first request; the Codex tool list for an unknown model; Zoo Code.
- Part C: if the Gemma 4 parser exists at the pin; the effect of `--kv-unified-per-slot`; if the internal layer-input API can replace the patch; if issue 24055 affects the pin; cells marked "nc" and "nf" in the engine table; all "UNVERIFIED" cells.
