# Part B, group 1: client behavior against a custom OpenAI-compatible endpoint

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

## 1. OpenCode (v2.2.7)

Status: `sst/opencode` redirects to `anomalyco/opencode`. Default branch is `dev`. Version 2 replaced the Vercel AI SDK with an own package, `@opencode/ai`. VERIFIED ([packages/cli/package.json](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/cli/package.json), [packages/ai](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai)).
Caution: the GitHub "latest release" API returns v1.19.5 (2026-10-28). The release list shows v2.2.7 (2026-11-10) as the newest. VERIFIED (GitHub API).

### a. Provider configuration and API
- Config file: `opencode.jsonc`. Key: `providers.<id>`. Fields: `name`, `env`, `package`, `canonical`, `compatibility`, `settings`, `headers`, `body`, `models`. VERIFIED ([providers.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/providers.mdx)).
- A custom endpoint uses `"package": "@opencode/ai/providers/openai-compatible"` and `"settings": {"baseURL": "..."}`. The key comes from `settings.apiKey`, for example `{env:NAME}`. VERIFIED (same file).
- This package uses Chat Completions. The route is `/chat/completions`. VERIFIED ([openai-compatible-chat.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/protocols/openai-compatible-chat.ts)).
- A second package, `@opencode/ai/providers/openai-compatible/responses`, uses the Responses API. The user must select it. VERIFIED (providers.mdx).
- OpenCode discovers local servers: Ollama (`127.0.0.1:11434`), LM Studio (`127.0.0.1:1234/v1`), vLLM (`127.0.0.1:8000/v1`). VERIFIED (providers.mdx). No llama.cpp discovery entry was found.
- Version 1 used the key `provider.<id>` with `"npm": "@ai-sdk/openai-compatible"` and `options.baseURL`. VERIFIED only from the config in [issue 20995](https://github.com/anomalyco/opencode/issues/20995), not from v1 source.

### b. Tools
- Native tool calling (`tools` field). No text protocol for tools was found. VERIFIED ([packages/core/src/tool/plugin](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin)).
- `edit`: `{path, oldString, newString, replaceAll?}`. VERIFIED ([edit.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/edit.ts)).
- `write`: `{path, content}`. VERIFIED ([write.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/write.ts)).
- `shell`: `{command, workdir?, timeout?, background?}`. VERIFIED ([shell.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/shell.ts)).
- `patch`: `{patchText}`. OpenCode offers `patch` instead of `edit` and `write` only when the model id contains `gpt-`, does not contain `oss` and does not contain `gpt-4`. A local model gets `edit` and `write`. VERIFIED ([patch.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/tool/plugin/patch.ts), line 293).
- Renames from v1 to v2: `bash` to `shell`, `task` to `subagent`, `apply_patch` to `patch`. VERIFIED ([v1-migration.bun.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/database/v1-migration.bun.ts), line 996).
- Other tool names: `read`, `glob`, `grep`, `todowrite`, `question`, `subagent`, `skill`, `websearch`, `webfetch`. VERIFIED (same directory).
- For a model that is not in the catalog, OpenCode assumes that JSON tool calls work. The user can set `models.<id>.capabilities.tools`. VERIFIED ([models.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/models.mdx)).

### c. Prompt size
- Own measurement: the base system prompt file is 756 bytes (about 190 tokens at 4 bytes for each token). VERIFIED ([system.txt](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/runner/prompt/system.txt)). Tool definitions were not measured.
- Third party: Lars de Ridder measured OpenCode at 10 tools, tool definitions "22.1K", system prompt "1.6K". The page does not give the OpenCode version or the unit. The year is not shown (posted 5 March; the model was Sonnet 4.6). VERIFIED that the page says this ([Five CLIs Walk Into a Context Window](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)). The measurement is for v1, so it does not describe v2.2.7.
- Other blog figures (about 7k tokens for the first turn) are UNVERIFIED (search snippets only).

### d. Streaming and timeouts
- Streaming is always on. The request body type is `stream: Schema.Literal(true)`. VERIFIED ([openai-chat.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/protocols/openai-chat.ts), lines 227 and 899).
- Header timeout: 300,000 ms. Chunk (idle) timeout: 900,000 ms. VERIFIED ([options.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/schema/options.ts), lines 56 and 62).
- Config keys: `settings.headerTimeout`, `settings.chunkTimeout` (milliseconds, or `false` to disable). `settings.timeout` limits the full request and has no default. OpenCode retries a timed-out request up to three times. VERIFIED (providers.mdx).
- First token after minutes: the server must send response headers in less than 5 minutes. After that, it must send some bytes at least each 15 minutes.
- The chunk timeout applies to the raw byte stream before SSE (server-sent events) parsing. Thus an SSE comment line resets it. VERIFIED by code reading ([http.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/route/transport/http.ts)); not run.
- The SSE parser drops empty events, `data: null` and `[DONE]`. VERIFIED ([framing.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/ai/src/route/framing.ts)).
- `compatibility.requireFinishReason` is true by default. A stream that ends without `finish_reason` is an error. VERIFIED (models.mdx).
- `compatibility.streamUsage` is true by default and sends `stream_options.include_usage`. VERIFIED (models.mdx).

### e. Reasoning display
- OpenCode reads `reasoning_content`, `reasoning`, `reasoning_text` and `reasoning_details` from the delta. VERIFIED (openai-chat.ts, lines 311-316).
- `compatibility.reasoningField` selects the field. If it is not set, OpenCode uses the field that it sees in the stream. VERIFIED (models.mdx).
- The terminal UI has a thinking mode `show` or `hide`. VERIFIED ([thinking.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/tui/src/context/thinking.ts)).
- No other progress field was found.

### f. Session identifier and cache hints
- Each model request sends these headers: `x-opencode-session-id`, `x-session-affinity`, `X-Session-Id`, `x-opencode-session`, `x-opencode-project`, `x-opencode-client`, `User-Agent`. A subagent also sends `x-opencode-parent-session-id` and `x-parent-session-id`. VERIFIED ([model-request.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/model-request.ts), lines 313-327).
- The affinity value is the parent session id, else the fork source id, else the session id. Subagents share the id of the parent. VERIFIED ([affinity.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/affinity.ts)).
- `prompt_cache_key` is sent on Chat Completions only when `compatibility.supportsPromptCacheKey` is true. Default is off. VERIFIED (openai-chat.ts, lines 848-853; models.mdx).
- `cache_control: {"type":"ephemeral"}` markers are sent only when `compatibility.cacheFormat` is `anthropic` or `alibaba`. VERIFIED (models.mdx).

### g. Compaction
- Config: `compaction.auto` (default true), `compaction.keep.tokens` (15000), `compaction.buffer` (default "15%", minimum 16k). VERIFIED ([compaction.mdx](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/services/site/src/docs/content/compaction.mdx)).
- Trigger: `window - max(15% of window, 16000 when window >= 32000)`. A 32,768 window compacts at about 16,768 tokens. VERIFIED ([compaction.ts](https://github.com/anomalyco/opencode/blob/1002a979f9eacea665e44a6a178e6593f375e888/packages/core/src/session/compaction.ts)).
- Context limit source: the model catalog, else `models.<id>.limit.context`. If neither is set, OpenCode assumes 200,000 tokens of context and 32,000 of output. VERIFIED (models.mdx).
- What the server sees: first a summary request (full conversation plus summary instructions, same prefix). Then requests with system prompt, summary, about 15k recent tokens and pending work. The prefix changes after the system prompt. VERIFIED by code reading (compaction.ts).
- If the provider rejects a request as too long, OpenCode compacts and retries one time. VERIFIED (compaction.ts).

### h. Known problems with small local models
All of these issues are from version 1. Titles and states are VERIFIED; I read the start of 20995 and 4428 only.
- [20995](https://github.com/anomalyco/opencode/issues/20995): Gemma 4 through Ollama, streamed `tool_calls` not recognized (closed, 39 comments).
- [4428](https://github.com/anomalyco/opencode/issues/4428): local models through Ollama do not work (closed, 37 comments).
- [6918](https://github.com/anomalyco/opencode/issues/6918): qwen3-coder fails to call the edit tool (closed).
- [1034](https://github.com/anomalyco/opencode/issues/1034): local Ollama tool calling fails (closed).
- [18423](https://github.com/anomalyco/opencode/issues/18423): Ollama subagent returns empty text (closed).
- [2362](https://github.com/anomalyco/opencode/issues/2362): Ollama models answer that they are read-only (closed).
- Docs: for Ollama, set `num_ctx` in the server, because the 200,000 default is larger than the real window. UNVERIFIED (memory of the v1 docs; not found in v2 docs).

---

## 2. Aider (0.86.3.dev)

Status: no release after v0.86.0 (2025-08-09) and no push after 2026-05-22. VERIFIED (GitHub API).

### a. Provider configuration and API
- Environment variables `OPENAI_API_BASE` and `OPENAI_API_KEY`, then `aider --model openai/<model-name>`. VERIFIED ([openai-compat.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/llms/openai-compat.md)).
- Aider calls `litellm.completion(...)`. This is Chat Completions through the litellm library. VERIFIED ([models.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/models.py)). That litellm sends `/chat/completions` for the `openai/` prefix is UNVERIFIED (memory; litellm source not read).
- Unknown model limits go in `.aider.model.metadata.json` (key `max_input_tokens`). Behavior settings go in `.aider.model.settings.yml`. VERIFIED ([adv-model-settings.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/config/adv-model-settings.md)).

### b. Tools
- Text protocol only for the default coders. Aider sends no `tools` field except for the old function coders. VERIFIED (models.py `send_completion`).
- Edit formats: `whole`, `diff` (search/replace blocks), `diff-fenced`, `udiff`, `editor-diff`, `editor-whole`. VERIFIED ([edit-formats.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/more/edit-formats.md)).
- The default for an unknown model is `whole`. VERIFIED (models.py `ModelSettings.edit_format = "whole"`).
- Shell: the model suggests commands in fenced blocks and the user confirms. Flag `--suggest-shell-commands`, default true. VERIFIED ([args.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/args.py)).

### c. Prompt size
- Own measurement, prompt source files: `editblock_prompts.py` 5723 bytes, `wholefile_prompts.py` 1869 bytes, `base_prompts.py` 2384 bytes. VERIFIED ([aider/coders](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders)).
- Third party: Lars de Ridder measured 0 tools and a "1.3K" system prompt. Version and unit not given. VERIFIED that the page says this ([link](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)).
- The repository map adds tokens to each request (`--map-tokens`). VERIFIED (args.py).

### d. Streaming and timeouts
- Streaming is on by default and is not required. Flag `--stream` / `--no-stream`. VERIFIED (args.py).
- Timeout: 600 seconds. Flag `--timeout` (seconds). VERIFIED (models.py line 28, args.py, [main.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/main.py) line 529).
- Whether the 600 seconds is a total limit or an idle limit between chunks: could not confirm. I did not read litellm or httpx source.
- Whether SSE comment lines keep the connection alive: could not confirm. Same reason.

### e. Reasoning display
- Streaming: reads `delta.reasoning_content`, then `delta.reasoning`. Non-streaming: `message.reasoning_content`, then `message.reasoning`. VERIFIED ([base_coder.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py), lines 1858-1861 and 1928-1933).
- A model setting `reasoning_tag` handles reasoning inside tags in the content. VERIFIED (models.py).

### f. Session identifier and cache hints
- No session identifier is sent. Extra headers exist only for GitHub Copilot. VERIFIED by code reading (models.py).
- `cache_control: {"type":"ephemeral"}` is added only when `--cache-prompts` is on and the model setting `cache_control` is true. Both default to off. VERIFIED ([chat_chunks.py](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/chat_chunks.py), args.py).
- `prompt_cache_key`: not found in the source (grep).

### g. Compaction
- Aider summarizes old chat history with the weak model when the history is larger than `max_chat_history_tokens`. Default: `min(max(max_input_tokens / 16, 1024), 8192)`. Flag `--max-chat-history-tokens`. VERIFIED (models.py, args.py).
- Context limit source: litellm model data, else `.aider.model.metadata.json`. VERIFIED (adv-model-settings.md).
- "Aider never *enforces* token limits, it only *reports* token limit errors from the API provider." VERIFIED ([token-limits.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/troubleshooting/token-limits.md)).
- What the server sees: the system prompt and the file contents are sent again each turn. Old turns become a summary, so the prefix after the system prompt changes. VERIFIED by code reading (base_coder.py); not run.
- For Ollama only, Aider sets `num_ctx` to the request size times 1.25 plus 8192. VERIFIED (models.py, [ollama.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/llms/ollama.md)). This does not apply to a plain OpenAI-compatible endpoint.

### h. Known problems with small local models
- Docs: "Most local models are just barely capable of working with aider". The docs name the small default context window of Ollama and quantization as causes of edit errors. VERIFIED ([edit-errors.md](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/website/docs/troubleshooting/edit-errors.md)).
- [3010](https://github.com/Aider-AI/aider/issues/3010): a local Ollama model cannot see files added to the chat (closed). Title VERIFIED.
- [3880](https://github.com/Aider-AI/aider/issues/3880): open models through Ollama do not work well (closed). Title VERIFIED.
- [3199](https://github.com/Aider-AI/aider/issues/3199): Ollama generator error (open). Title VERIFIED.
- Timeout issues with local models: none found with two searches.

---

## 3. Cline (VS Code 4.1.26, SDK)

Status: version 4.0.0 (2026-06-26) moved the extension to a shared Cline SDK runtime. VERIFIED ([CHANGELOG.md](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/CHANGELOG.md), GitHub release date).

### a. Provider configuration and API
- Settings UI: API Provider "OpenAI Compatible", then Base URL, API Key, Model ID and model configuration (Max Output Tokens, Context Window size). VERIFIED ([openai-compatible.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/provider-config/openai-compatible.mdx)).
- Provider id `openai-compatible`, "OpenAI-compatible chat completions endpoint". Key env `OPENAI_API_KEY`, key optional. VERIFIED ([builtins.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/builtins.ts)).
- API: Chat Completions. Only the `openai` family uses the Responses API by default. VERIFIED (builtins.ts `inferProtocol`).
- A model can override the format: `default` (chat), `openai-responses`, `r1`. VERIFIED ([model-values.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/sdk/model-catalog/model-values.ts)).
- The transport is the Vercel AI SDK: `@ai-sdk/openai-compatible` `^3.0.67`, `ai` `^7.0.136`. VERIFIED ([openai-compatible.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/vendors/openai-compatible.ts), [package.json](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/package.json)).
- Other local providers: `lmstudio` (OpenAI-compatible, `http://localhost:1234/v1`) and `ollama` (native Ollama API, not `/v1`). VERIFIED (builtins.ts).

### b. Tools
- Native tool calling. VERIFIED ([all-cline-tools.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/tools-reference/all-cline-tools.mdx)).
- Tool names: `read_files`, `search_codebase`, `run_commands`, `fetch_web_content`, `apply_patch`, `editor`, `skills`, `ask_question`, `submit_and_exit`. VERIFIED (same page).
- `editor`: `{path, old_text?, new_text, insert_line?}`. It creates the file if the file does not exist. `apply_patch`: `{input}`. `run_commands`: `{commands: string[]}`. VERIFIED ([schemas.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/tools/schemas.ts)).
- A session gets `editor` or `apply_patch`, not both. `apply_patch` goes to GPT and Codex models. Other models get `editor`. VERIFIED (all-cline-tools.mdx).
- History: native tool calling was added as a setting in 3.35.0 (2025-10-31). It became the default in 3.39.0 (2025-12-02). VERIFIED (CHANGELOG.md, GitHub release dates).
- The old XML names `read_file`, `replace_in_file`, `execute_command` are no longer used. VERIFIED (all-cline-tools.mdx). The exact version that removed the XML protocol: could not confirm (the changelog has no such entry; 4.0.0 is the likely point).
- Risk: two changelog entries fix cases where Cline removed all tools from the request for custom OpenAI-compatible models, because the capability list was empty or inferred. VERIFIED (CHANGELOG.md, lines 269 and 280).

### c. Prompt size
- Own measurement: `act.ts` 3743 bytes, `yolo.ts` 4607 bytes. VERIFIED ([system prompt directory](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/shared/src/prompt/system)). Tool definitions were not measured.
- Third party: Lars de Ridder measured 11 tools, tool definitions "13.5K", system prompt "11.1K". That was a 3.x version, before the SDK. VERIFIED that the page says this ([link](https://dev.to/larsderidder/five-clis-walk-into-a-context-window-1c5a)). It does not describe 4.1.26.

### d. Streaming and timeouts
- Streaming is always on. Cline calls `streamText`, and the AI SDK sends `stream: true`. VERIFIED ([ai-sdk.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/ai-sdk.ts) line 2417; [AI SDK source](https://github.com/vercel/ai/blob/main/packages/openai-compatible/src/chat/openai-compatible-chat-language-model.ts) line 582 at main `70e45d58`, 2026-11-11). The pinned 3.0.67 was not read.
- No explicit request timeout is set for `openai-compatible`. The limits come from the Node HTTP client (undici): `headersTimeout` and `bodyTimeout`, 300 seconds each. VERIFIED from the Cline code comment ([net.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/shared/net.ts)); undici source not read.
- Cline sets both limits to 0 (off) when the provider is `lmstudio`, `ollama`, `openai-compatible` or `litellm` **and** the base URL is on a local network (loopback, private ranges, link-local, a host name without a dot, `.local`, `.internal`). VERIFIED ([cline-session-factory.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/sdk/cline-session-factory.ts)).
- For a public host name, for example behind a tunnel, the 300-second limits stay. A turn with no bytes for 5 minutes fails with `UND_ERR_BODY_TIMEOUT`. VERIFIED by code reading; see issues 13371 and 13464.
- No config key for this timeout was found for `openai-compatible`. A timeout setting (`timeoutMs`, legacy name `requestTimeoutMs`, default 300,000 ms) exists only for the Ollama provider. VERIFIED ([ollama.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/vendors/ollama.ts)).
- The Cline CLI: could not confirm. I found no matching timeout override in `apps/cli`.
- SSE comment lines as keepalive: could not confirm by test. The undici limits count silence on the wire, so any bytes should reset them (inference from the Cline comment).

### e. Reasoning display
- Cline shows `reasoning-delta` parts from the AI SDK. VERIFIED (ai-sdk.ts line 1582).
- The AI SDK reads `delta.reasoning_content ?? delta.reasoning`. VERIFIED ([AI SDK source](https://github.com/vercel/ai/blob/main/packages/openai-compatible/src/chat/openai-compatible-chat-language-model.ts) line 824, main `70e45d58`).
- No other progress field was found.

### f. Session identifier and cache hints
- For `openai-compatible`, Cline sends only headers that the user configures. `X-Task-ID` goes only to the `cline` and `cline-pass` providers. VERIFIED ([request-headers.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/llms/src/providers/request-headers.ts)).
- `prompt_cache_key`: not found in the providers (grep). `cache_control`: only in the Anthropic-compatible path. VERIFIED by grep.

### g. Compaction
- Auto Compact. Trigger: 90% of the maximum input tokens. Maximum input is 90% of the context window when only the window is known. That is about 81% of the window. VERIFIED ([compaction-shared.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/context/compaction-shared.ts), [auto-compact.mdx](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/docs/features/auto-compact.mdx)).
- Other constants: target 70%, keep 20,000 recent tokens, summary up to 8,192 output tokens, tool results cut to 2,000 characters. VERIFIED (compaction-shared.ts).
- Default strategy `agentic` (a model writes the summary), with fallback `basic`. VERIFIED ([compaction.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/sdk/packages/core/src/extensions/context/compaction.ts) line 297).
- Context limit source: the user setting "Context Window size". Default for an unknown OpenAI-compatible model: 128,000. VERIFIED (builtins.ts line 566; [api.ts](https://github.com/cline/cline/blob/c5df41f937c496ce8c8e689ba58776593c703dfa/apps/vscode/src/shared/api.ts) `openAiModelInfoSafeDefaults`).
- What the server sees: one summary request, then a rewritten history (summary plus recent messages). The prefix changes. VERIFIED by code reading; not run.

### h. Known problems with small local models
- [13371](https://github.com/cline/cline/issues/13371) and [13464](https://github.com/cline/cline/issues/13464): `UND_ERR_BODY_TIMEOUT` with a local model (closed, 2026-08). VERIFIED (title, start of 13371).
- [12829](https://github.com/cline/cline/issues/12829): 4.1.2 stuck on "Thinking..." with local Ollama models (closed). Title VERIFIED.
- [7772](https://github.com/cline/cline/issues/7772): Auto Compact does not trigger on some llama-server models; the conversation goes past the window (closed). VERIFIED (title, start of body).
- [5683](https://github.com/cline/cline/issues/5683): local model outputs tool calls as text (closed). Title VERIFIED.
- [6494](https://github.com/cline/cline/issues/6494), [5048](https://github.com/cline/cline/issues/5048): wrong context size with LM Studio (closed). Titles VERIFIED.
- [10781](https://github.com/cline/cline/issues/10781), [13003](https://github.com/cline/cline/issues/13003): the LiteLLM provider called `/responses` instead of `/chat/completions` (closed). Titles VERIFIED.

---

## 4. Roo Code (3.54.0, archived)

Status: the repository is archived. The last commit and the last release are from 2026-05-15. VERIFIED (GitHub API).
The 3.53.0 changelog says that the first team moves to a different product (Roomote) and that a community team continues the plugin. VERIFIED ([CHANGELOG.md](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/CHANGELOG.md)).
The continuation is [Zoo-Code-Org/Zoo-Code](https://github.com/Zoo-Code-Org/Zoo-Code): 2,109 stars, release v3.96.0 on 2026-11-07, and its README says that it continues Roo Code. VERIFIED (GitHub API, README). I did not read the Zoo Code source. The facts below are for Roo Code 3.54.0.

### a. Provider configuration and API
- Settings UI, provider "OpenAI Compatible" (internal id `openai`). Stored keys: `openAiBaseUrl`, `openAiApiKey`, `openAiModelId`, `openAiCustomModelInfo`, `openAiHeaders`, `openAiStreamingEnabled`, `openAiR1FormatEnabled`. VERIFIED ([provider-settings.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/packages/types/src/provider-settings.ts) lines 240-249, [openai.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/openai.ts)).
- API: Chat Completions through the `openai` npm package (`client.chat.completions.create`). VERIFIED (openai.ts).
- The UI label "OpenAI Compatible": UNVERIFIED (memory; the docs site was not read).

### b. Tools
- Native tool calling only. Each request sends `tools`, `tool_choice` and `parallel_tool_calls` (default true). VERIFIED (openai.ts lines 159-164).
- History. 3.36.13 (2025-12-18): the default changed from XML to native. 3.37.0 (2025-12-22): XML selection deprecated, native forced for new tasks. 3.42.0 (2026-01-22) and the next release: XML code removed. VERIFIED (CHANGELOG.md).
- Default edit tools: `apply_diff` `{path, diff}` and `write_to_file` `{path, content}`. VERIFIED ([tools.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/shared/tools.ts) `TOOL_GROUPS`, [native-tools](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/prompts/tools/native-tools)).
- Optional edit tools, added per model through `includedTools`: `edit` `{file_path, old_string, new_string, replace_all?}`, `search_replace`, `edit_file`, `apply_patch` `{patch}`. VERIFIED (tools.ts, native-tools).
- Shell: `execute_command` `{command, cwd, timeout}` (all three required) and `read_command_output`. VERIFIED ([execute_command.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/prompts/tools/native-tools/execute_command.ts)).
- Always available: `ask_followup_question`, `attempt_completion`, `switch_mode`, `new_task`, `update_todo_list`, `run_slash_command`, `skill`. VERIFIED (tools.ts).

### c. Prompt size
- Own measurement: the native tool definition source files are 55,694 bytes in total. This is an upper limit, because it includes code. VERIFIED (native-tools directory). The system prompt was not measured.
- Third-party measurement: could not confirm. One web search found none for Roo Code.

### d. Streaming and timeouts
- Streaming is on by default (`openAiStreamingEnabled ?? true`). The user can switch it off. VERIFIED (openai.ts line 104).
- Timeout: VS Code setting `roo-cline.apiRequestTimeout`, in seconds, default 600, range 0 to 3600. VERIFIED ([timeout-config.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/utils/timeout-config.ts), [package.json](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/package.json) line 361).
- A value of 0 returns `undefined` to the OpenAI SDK. The SDK then uses its own default of 10 minutes. Thus 0 does not remove the limit. VERIFIED by code reading (timeout-config.ts; [openai-node client.ts](https://github.com/openai/openai-node/blob/master/src/client.ts) `DEFAULT_TIMEOUT = 600000`).
- The OpenAI SDK clears its timer when the response headers arrive. Thus the timeout is a limit on the time to the headers, not on the stream. VERIFIED by code reading (openai-node `fetchWithTimeout`, default branch on 2026-11-11). Roo Code pins `openai` `^5.12.2`; that version was not read.
- No undici idle-timeout override was found (grep for `headersTimeout`, `bodyTimeout`). The 300-second undici limits possibly apply during the stream. Could not confirm.
- SSE comment keepalive: could not confirm.

### e. Reasoning display
- The OpenAI Compatible handler shows `delta.reasoning_content` as reasoning. It also shows text inside `<think>` tags in `delta.content` as reasoning. It does not read `delta.reasoning`. VERIFIED (openai.ts lines 178-207).
- The LM Studio handler uses only the `<think>` tag matcher. VERIFIED ([lm-studio.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/lm-studio.ts) line 107).
- The base class for other vendors reads `reasoning_content` and `reasoning`. VERIFIED ([base-openai-compatible-provider.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/base-openai-compatible-provider.ts) line 151).

### f. Session identifier and cache hints
- Headers: `HTTP-Referer`, `X-Title: Roo Code`, `User-Agent: RooCode/<version>`, plus user headers from `openAiHeaders`. No session or task identifier. VERIFIED ([constants.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/api/providers/constants.ts), openai.ts).
- `cache_control: {type: "ephemeral"}` on the system message and the last two user messages, only when the model info has `supportsPromptCache`. Default false. VERIFIED (openai.ts lines 112-150; [openai.ts types](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/packages/types/src/providers/openai.ts) line 593).
- `prompt_cache_key`: not found in this handler (grep).

### g. Compaction
- "Condense context" is on by default (`autoCondenseContext ?? true`). The threshold setting `autoCondenseContextPercent` defaults to 100. VERIFIED ([ClineProvider.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/webview/ClineProvider.ts) lines 2024-2025).
- Trigger: context percent >= threshold, **or** tokens > `contextWindow * 0.9 - reservedTokens`. `reservedTokens` is the model max tokens, else 8192. VERIFIED ([context-management/index.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/context-management/index.ts)).
- With defaults and a 32,768 window, the trigger is at about 21,299 tokens (my arithmetic from the formula).
- Context limit source: `openAiCustomModelInfo.contextWindow`. Default 128,000. VERIFIED (types openai.ts line 595).
- What the server sees: a summary request, then system prompt, tool definitions and one user message with the summary ("fresh start"). The prefix changes after the system prompt. VERIFIED by code reading ([condense/index.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/condense/index.ts)).
- If the summary fails, Roo Code removes old messages (sliding window). On a context-window error it retries up to 3 times and keeps 75% each time. VERIFIED (context-management/index.ts; [Task.ts](https://github.com/RooCodeInc/Roo-Code/blob/b867ec9145750d0ae1ff7f02d35406e9bf2a0b16/src/core/task/Task.ts) lines 134-135).

### h. Known problems with small local models
- [10684](https://github.com/RooCodeInc/Roo-Code/issues/10684): local vLLM with Devstral returns `400 Unexpected role 'user' after role 'tool'` (closed, 18 comments). VERIFIED (title, start of body). The client sends a user message directly after a tool message; some chat templates reject this.
- [6814](https://github.com/RooCodeInc/Roo-Code/issues/6814): poor tool calling with gpt-oss (closed). Title VERIFIED.
- [9551](https://github.com/RooCodeInc/Roo-Code/issues/9551): native tool calls fail for Kimi K2 Thinking (closed). Title VERIFIED.
- [2462](https://github.com/RooCodeInc/Roo-Code/issues/2462): no context length setting (closed). Title VERIFIED.
- Changelog: "Filter Ollama models without native tool support (PR #10735)". After the XML removal, a model without native tool calls cannot use Roo Code. VERIFIED (CHANGELOG.md line 310).
- Timeout issues with llama.cpp: none found with two searches.

---

## 5. Continue (2.0.0 final)

Status: the README says "The `continuedev/continue` repository is no longer actively maintained and is read-only for all users" and names a "Final 2.0.0 Release". VERIFIED ([README.md](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/README.md)).
The repository is not archived, and the last push was 2026-11-05. VERIFIED (GitHub API).
Continue has two clients with different behavior: the IDE extension (`core`, `gui`) and the CLI (`extensions/cli`). The README recommends the CLI over the JetBrains plugin.

### a. Provider configuration and API
- Config file `config.yaml`. A custom endpoint is a `models` entry with `provider: openai`, `model`, `apiBase`, `apiKey`. `config.json` is deprecated. VERIFIED ([openai.mdx](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/docs/customize/model-providers/top-level/openai.mdx)).
- API: Chat Completions (`chat/completions`). `useLegacyCompletionsEndpoint: true` forces `completions`. VERIFIED (openai.mdx, [OpenAI.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/llms/OpenAI.ts)).
- Risk: with `provider: openai`, a model name that matches `^o[0-9]+` or `gpt-[5-9]` goes to `/responses`, also on a custom `apiBase`. `useResponsesApi: false` stops this. VERIFIED ([index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/index.ts) line 1023, OpenAI.ts line 221, openai.mdx).

### b. Tools
- IDE extension: native tools only when the model name matches a list (for `openai`: `gpt-4` and later, `o` series, `codex`, `exaone`, `gpt-oss`, names that start with `gemma`) or when the config sets `capabilities: [tool_use]`. VERIFIED ([toolSupport.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/toolSupport.ts), [reference.mdx](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/docs/reference.mdx) line 83).
- If not, the IDE extension uses a text protocol. The system message describes the tools, and the model answers with a fenced block that starts with ```` ```tool ```` and `TOOL_NAME:`, with `BEGIN_ARG`/`END_ARG` style arguments. VERIFIED ([streamNormalInput.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/gui/src/redux/thunks/streamNormalInput.ts) lines 112-118, [toolCodeblocks/index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/systemMessageTools/toolCodeblocks/index.ts)).
- IDE tool names: `create_new_file` `{filepath, contents}`, `edit_existing_file` `{filepath, changes}`, `single_find_and_replace` `{filepath, old_string, new_string, replace_all?}`, `multi_edit` `{filepath, edits[]}`, `run_terminal_command` `{command, waitForCompletion?}`. VERIFIED ([builtIn.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/builtIn.ts), [definitions](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/definitions)).
- `multi_edit` replaces `edit_existing_file` and `single_find_and_replace` only for "recommended agent models". VERIFIED ([tools/index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/tools/index.ts)).
- CLI tool names: `Write` `{filepath, content}`, `Edit` `{file_path, old_string, new_string, replace_all?}`, `MultiEdit`, `Bash` `{command, timeout?}`, `Read`, `List`, `Search`, `Fetch`, `Diff`, `Checklist`, `Subagent`, `Skills`, `AskQuestion`, `Status`, `Exit`, `ReportFailure`, `UploadArtifact`. VERIFIED ([builtInToolNames.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/tools/builtInToolNames.ts), [tools](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/tools)).
- Whether the CLI has the same text-protocol fallback: could not confirm (one grep in `extensions/cli/src/stream` found no capability check).

### c. Prompt size
- Could not confirm. I did not measure it, and one web search found no third-party measurement.

### d. Streaming and timeouts
- Chat requests send `stream: true`. VERIFIED (OpenAI.ts line 502). The core also has a non-streaming path for `completionOptions.stream === false`. VERIFIED ([index.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/index.ts) lines 742 and 1213). A documented user key for it: could not confirm (not in reference.mdx).
- Timeout key: `requestOptions.timeout`, in seconds. Default 7200 seconds (2 hours). VERIFIED ([getAgentOptions.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/packages/fetch/src/getAgentOptions.ts) lines 12-13, reference.mdx line 117).
- The OpenAI adapter passes the same value to the OpenAI SDK option `timeout`, which the SDK reads as milliseconds. A set value of 300 would thus be 300 ms in that path. VERIFIED that the line exists ([OpenAI.ts adapter](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/packages/openai-adapters/src/apis/OpenAI.ts) line 48); the effect is my reading and is not tested.
- Idle timeout and SSE comment keepalive: could not confirm.

### e. Reasoning display
- Continue reads `delta.reasoning_content`, then `delta.reasoning`, and also `delta.reasoning_details`. It makes a message with role `thinking`. VERIFIED ([openaiTypeConverters.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/openaiTypeConverters.ts) lines 384-395).

### f. Session identifier and cache hints
- No session header and no `prompt_cache_key` or `cache_control` were found in the OpenAI class or the OpenAI adapter (grep on two files). A wider search was not made.

### g. Compaction
- IDE extension: before each request, Continue removes the oldest messages until the request fits `contextLength`. VERIFIED ([countTokens.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/countTokens.ts) lines 505-530).
- IDE context limit source: `defaultCompletionOptions.contextLength`. Default 32,768; default `maxTokens` 4096. VERIFIED ([constants.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/llm/constants.ts), reference.mdx line 105).
- The IDE has a summary function (`compactConversation`). Whether the IDE starts it automatically: could not confirm. VERIFIED that the function exists ([conversationCompaction.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/core/util/conversationCompaction.ts)).
- CLI: auto-compact when input tokens > `contextLimit - maxTokens - min(max(maxTokens, 20% of (contextLimit - maxTokens)), 15000)`. VERIFIED ([compaction.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/compaction.ts) lines 266-289).
- CLI context limit default: 200,000. VERIFIED ([tokenizer.ts](https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/extensions/cli/src/util/tokenizer.ts) line 12).
- What the server sees: with IDE pruning, the oldest messages disappear and the prefix after the system message changes. With CLI compaction, a summary replaces the history. VERIFIED by code reading; not run.

### h. Known problems with small local models
- [8187](https://github.com/continuedev/continue/issues/8187): Continue ignores `contextLength` with the `openai` provider and a local server (closed). VERIFIED (title, start of body).
- Native tools are off for most local model names unless the user sets `capabilities: [tool_use]`. VERIFIED (toolSupport.ts).
- Other issues for llama.cpp tool calls or timeouts: none found with four searches. The repository is read-only, so new reports do not arrive.

---

## Comparison

| Client | API used | Tool protocol | Edit and shell tool names | Streaming required | Timeout default and config key | Shows reasoning field | Session id sent | Compaction trigger |
|---|---|---|---|---|---|---|---|---|
| OpenCode 2.2.7 | Chat Completions (Responses by a second package) | Native | `edit`, `write`, `shell` (`patch` for some GPT ids) | Yes, always | Headers 300 s, idle 900 s; `settings.headerTimeout`, `settings.chunkTimeout`, `settings.timeout` | `reasoning_content`, `reasoning`, `reasoning_text`, `reasoning_details` | Yes: `x-opencode-session-id`, `x-session-affinity`, `X-Session-Id`; `prompt_cache_key` opt-in | window minus max(15%, 16k); unknown model = 200k window |
| Aider 0.86 | Chat Completions through litellm | Text (whole file or search/replace blocks) | None (edit formats; shell blocks confirmed by the user) | No (`--no-stream`) | 600 s; `--timeout` | `reasoning_content`, then `reasoning` | No | History summary above `max_chat_history_tokens` (1,024 to 8,192); no limit enforcement |
| Cline 4.1.26 | Chat Completions (AI SDK) | Native | `editor` (`apply_patch` for GPT), `run_commands` | Yes, always | No explicit limit; undici 300 s header and idle, off for local-network URLs; no key | `reasoning_content`, then `reasoning` | No | About 81% of the window; default window 128k |
| Roo Code 3.54.0 (archived) | Chat Completions (`openai` package) | Native only | `apply_diff`, `write_to_file`, `execute_command` | No (default on) | 600 s to headers; `roo-cline.apiRequestTimeout` | `reasoning_content` and `<think>` tags | No | 100% of window or `0.9 * window - max output`; default window 128k |
| Continue 2.0.0 (not maintained) | Chat Completions; `/responses` for `o*` and `gpt-5+` names | Native if the name matches or `capabilities: [tool_use]`; else text code blocks | IDE: `create_new_file`, `edit_existing_file`, `single_find_and_replace`, `run_terminal_command`. CLI: `Write`, `Edit`, `Bash` | No in code (default on; no documented key found) | 7200 s; `requestOptions.timeout` | `reasoning_content`, then `reasoning`, `reasoning_details` | None found | IDE: prune oldest at `contextLength` (default 32,768). CLI: formula above (default 200k) |

## Items that I could not confirm

1. Aider: if the 600-second timeout is a total limit or an idle limit; if SSE comments keep the connection alive (litellm and httpx not read).
2. Aider: that litellm sends `/chat/completions` for the `openai/` prefix (memory only).
3. Cline: the timeout behavior of the CLI; the exact version that removed the XML tool protocol; the pinned AI SDK 3.0.67 (I read `main`).
4. Cline, Roo Code, Continue: SSE comment keepalive behavior. No client was run.
5. Roo Code: if undici 300-second idle limits apply during a stream; the behavior of the pinned `openai` 5.12.2; the UI label; the system prompt size.
6. Continue: prompt size; if the IDE compacts automatically; if the CLI has the text-tool fallback; the unit mismatch effect of `requestOptions.timeout` in the OpenAI adapter; session headers outside the two files read.
7. OpenCode: tool definition size for v2; llama.cpp discovery; the v2 docs advice for Ollama `num_ctx`.
8. Third-party prompt measurements exist for old versions only (one source, unit not stated). None is for the versions read here.
9. Zoo Code (the Roo Code continuation): source not read.
