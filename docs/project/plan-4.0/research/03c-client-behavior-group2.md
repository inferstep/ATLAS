# Part B, group 2: client behavior against a custom OpenAI-compatible endpoint

Date of research: 2026-11-11. Clients: Crush, Goose, Codex CLI, Zed agent, Qwen Code.

## How to read this file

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

## 1. Crush

### a. Custom provider configuration and API

- VERIFIED. The primary configuration is now a `crushrc` file. It is a Bash file with built-in commands. Paths by priority: `./.crushrc`, `./crushrc`, `~/.config/crush/crushrc`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Example: `provider add deepseek --type completions --base-url "https://api.deepseek.com/v1" --api-key "$DEEPSEEK_API_KEY"` and `model add deepseek/deepseek-chat --name "Deepseek V3" --context-window 64000 --default-max-tokens 5000`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Provider types: `responses` (OpenAI), `completions` (other OpenAI-compatible servers), `messages` (Anthropic-compatible). The old names `openai`, `openai-compat` and `anthropic` still work. Local types: `llamacpp`, `omlx`, `lmstudio`, `litellm`, `ollama`, with `--discover-models true`. [README](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/README.md)
- VERIFIED. Type `completions` uses Chat Completions (`/chat/completions`). Crush enables the Responses API on this path only for Copilot and OpenCode Go/Zen. [coordinator.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/coordinator.go#L1380)
- VERIFIED. JSON configuration (`crush.json`, keys `providers`, `options.request_timeout`, `options.disable_auto_summarize`) still exists. [config.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/config/config.go#L479)

### b. Tool protocol and tool shapes

- VERIFIED. Crush uses native tool calling (the `tools` field). [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. Tool names and arguments ([tools directory](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/tools)):
  - `bash` {`description`, `command`, `working_dir`?, `run_in_background`?, `auto_background_after`?}
  - `edit` {`file_path`, `old_string`, `new_string`, `replace_all`?}
  - `multiedit` {`file_path`, `edits[]`}
  - `write` {`file_path`, `content`}
  - `view` {`file_path`, `offset`?, `limit`?}
- VERIFIED. If a tool call has no id, Crush sets `tool-call-<index>`. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)

### c. Size of system prompt and tools

- Own byte count. `coder.md.tpl` is 21,896 bytes (about 5.5k tokens). The tool description files are 19,878 bytes (about 5k tokens) before the JSON schemas. [template](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/templates/coder.md.tpl)
- Could not confirm a published token measurement. I tried one web search.

### d. Streaming and timeouts

- VERIFIED. Crush always streams. It calls `Chat.Completions.NewStreaming` with `stream_options.include_usage = true`. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. Key: `request_timeout` under `options` (JSON) or `option request-timeout SECONDS` (crushrc). `DefaultRequestTimeout` is 2 minutes. The JSON schema tag says `default=60`; the code and the tag disagree. `0` disables the timer. [config.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/config/config.go#L479)
- VERIFIED. First part: Crush waits `max(request_timeout, 5 minutes)`. After each received stream part, the idle limit is `request_timeout`. The timeout error is retryable. [request_guard.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/request_guard.go)
- VERIFIED. The SDK transport has a separate 10-minute response-header timeout. [request_compression.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/request_compression.go#L39)
- VERIFIED. Retries: SDK retries are 0; Fantasy retries 3 times. [retry.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/retry.go#L115)
- VERIFIED. A chunk with no choices or with an empty delta makes no stream part. So it does not reset the idle timer. Only content, tool-call and reasoning deltas reset it. [language_model.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openai/language_model.go#L454)
- VERIFIED. The SSE decoder ignores comment lines (lines that start with `:`). So SSE comments do not reset the timer. [ssestream.go](https://github.com/charmbracelet/openai-go/blob/216db9e71b83/packages/ssestream/ssestream.go#L123)
- VERIFIED. The keep-alive part type (`StreamPartTypeKeepalive`) comes only from the Anthropic provider. [anthropic.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/anthropic/anthropic.go#L1686)
- Result for ATLAS: send HTTP headers at once. Send a real delta (reasoning is sufficient) in less than 5 minutes, then one each 2 minutes or less.

### e. Reasoning display

- VERIFIED. Crush reads `reasoning_content` and `reasoning` from the delta. It shows them as reasoning parts. It sends reasoning back as `reasoning_content` in the history. [language_model_hooks.go](https://github.com/charmbracelet/fantasy/blob/f933734f40d343bf82706ea79f5842e23715a068/providers/openaicompat/language_model_hooks.go#L107)
- Could not confirm another progress field.

### f. Session identifier and cache hints

- VERIFIED. Each LLM request has the headers `x-session-id` and `x-session-affinity`. The value is the XXH3 hash of the session UUID. Title and summary calls have them too. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1680), [session.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/session/session.go#L29)
- VERIFIED. Crush sets `cache_control` only for Anthropic, Bedrock and Vercel. I found no `prompt_cache_key` for the `completions` type (grep of `internal/agent`).

### g. Context compaction

- VERIFIED. Trigger: remaining tokens are 20,000 or fewer for windows above 200,000 tokens. For smaller windows: remaining tokens are 20% of the window or fewer. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L59)
- VERIFIED. The window comes from `--context-window` or from model discovery. If the window is 0, Crush does not summarize. Disable with `disable_auto_summarize`. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1216)
- VERIFIED. After the summary, the history starts at the summary message with role `user`. The server sees a new prefix. [agent.go](https://github.com/charmbracelet/crush/blob/1b7582dbba81e0f716e50f20fe44bd04faf7251f/internal/agent/agent.go#L1868)

### h. Known problems with small local models

All VERIFIED with `gh issue view`:
- [#4193](https://github.com/charmbracelet/crush/issues/4193): `request-timeout 0` does not disable the transport timeout. Ollama prefill above 10 minutes fails.
- [#2073](https://github.com/charmbracelet/crush/issues/2073): qwen2.5-coder:7b and llama3.1:8b return JSON text, not a tool call.
- [#4055](https://github.com/charmbracelet/crush/issues/4055): Crush replays malformed tool-call arguments; Ollama returns 400.
- [#3734](https://github.com/charmbracelet/crush/issues/3734): an empty assistant message poisons the session with llama.cpp.
- [#3284](https://github.com/charmbracelet/crush/issues/3284): summarization fails with thinking llama.cpp models.
- [#3996](https://github.com/charmbracelet/crush/issues/3996): session lock after a `max_tokens` finish with reasoning only (Ollama).
- [#4200](https://github.com/charmbracelet/crush/issues/4200): `missing required parameter: description` with Ollama.

---

## 2. Goose

### a. Custom provider configuration and API

- VERIFIED. The repository moved: `block/goose` redirects to `aaif-goose/goose`.
- VERIFIED. A custom provider is a JSON file in `~/.config/goose/custom_providers/`. Keys: `name`, `engine` (`openai`, `anthropic` or `ollama`), `display_name`, `description`, `api_key_env`, `base_url`, `models[]` with `name` and `context_limit`, `headers`, `supports_streaming`, `requires_auth`. [providers.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/getting-started/providers.md)
- VERIFIED. More keys in source: `timeout_seconds`, `base_path`, `session_id_header_override`, `dynamic_models`, `toolshim`, `preserves_thinking`, `auth`. [declarative.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/declarative.rs#L155)
- VERIFIED. Alternative: the built-in OpenAI provider with `OPENAI_HOST`, `OPENAI_BASE_PATH` (default `v1/chat/completions`), `OPENAI_BASE_URL`, `OPENAI_CUSTOM_HEADERS`, `OPENAI_TIMEOUT` (default 600). [providers.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/getting-started/providers.md)
- VERIFIED. API selection: a path with `chat/completions` forces Chat Completions. A path with `responses` forces the Responses API. If not, Goose decides by the model name. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)

### b. Tool protocol and tool shapes

- VERIFIED. Goose uses native tool calling. Developer tools have no prefix ([developer extension](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/agents/platform_extensions/developer)):
  - `write` {`path`, `content`}
  - `edit` {`path`, `before`, `after`}
  - `shell` {`command`, `timeout_secs`?}
  - `tree`, `read_image`
- VERIFIED. Tools from other extensions have the name form `extension__tool`.
- VERIFIED. A text tool shim exists for models without tool calling: `GOOSE_TOOLSHIM`, `GOOSE_TOOLSHIM_BACKEND`, `GOOSE_TOOLSHIM_OLLAMA_MODEL`. [environment-variables.md](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/documentation/docs/guides/environment-variables.md)

### c. Size of system prompt and tools

- Own byte count. `system.md` is 1,232 bytes as a template. Goose adds extension instructions at run time. `tiny_model_system.md` is 839 bytes. [prompts](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/prompts)
- Could not confirm the run-time size or a published measurement.

### d. Streaming and timeouts

- VERIFIED. `stream` is true by default. `supports_streaming: false` turns it off. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)
- VERIFIED. `DEFAULT_TIMEOUT_SECONDS = 600`. Keys: `timeout_seconds` (custom provider file) or `OPENAI_TIMEOUT`. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs)
- VERIFIED. For a streaming request the timeout is a deadline for the response headers. After that it is a read-idle timeout (`reqwest` `read_timeout`). The connect timeout is 30 s. A test `streaming_request_survives_beyond_total_timeout` exists. [api_client.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/api_client.rs#L569)
- VERIFIED. Retries: 3, first interval 1 s, maximum interval 30 s. [retry.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/retry.rs)
- UNVERIFIED (inference). The read timeout is at byte level. So SSE comment lines and empty chunks should reset it. I did not test this.
- Result for ATLAS: send HTTP headers in less than 600 s. Then send some bytes each 600 s or less.

### e. Reasoning display

- VERIFIED. Goose reads `reasoning_content` first, then `reasoning`, and also `reasoning_details`. [formats/openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/formats/openai.rs#L128)
- VERIFIED. The CLI shows thinking only if `GOOSE_CLI_SHOW_THINKING` is set and stdout is a terminal. The default is off. [output.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-cli/src/session/output.rs#L552)

### f. Session identifier and cache hints

- VERIFIED. Header `agent-session-id` on built-in OpenAI and on custom providers. `session_id_header_override` changes the header name. Other header constants: `agent-tool-call-request-id`, `agent-working-dir`. [session_context.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/session_context.rs), [openai_def.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/providers/openai_def.rs#L205)
- VERIFIED. Goose adds `prompt_cache_key` = session id only on the Responses path, not on Chat Completions. [openai.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-providers/src/openai.rs#L372)

### g. Context compaction

- VERIFIED. Trigger: usage above 80% of the context limit (`GOOSE_AUTO_COMPACT_THRESHOLD`, `0.0` disables). A second cap is `GOOSE_AUTO_COMPACT_TOKEN_LIMIT`, default 225,000 tokens. [lib.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-context-management/src/lib.rs#L32)
- VERIFIED. Context limit order: `GOOSE_CONTEXT_LIMIT`, the model `context_limit`, discovery from `/v1/models` field `data[].meta.n_ctx` (the llama.cpp form), a built-in model table, then 128,000. [context_limit.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/context_limit.rs), [model.rs](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose-provider-types/src/model.rs#L11)
- VERIFIED. After compaction the server sees a summary message, a continuation text and the latest user text. The old messages are not sent. [context_mgmt](https://github.com/aaif-goose/goose/blob/721edae7284910176fb5d32d6c332aabcb1f738a/crates/goose/src/context_mgmt/mod.rs)

### h. Known problems with small local models

Titles VERIFIED with `gh search issues`. I did not read the bodies.
- [#12544](https://github.com/aaif-goose/goose/issues/12544): reasoning effort is not passed to llama.cpp.
- [#11142](https://github.com/aaif-goose/goose/issues/11142): reasoning models give empty content (`max_tokens` shared by reasoning and content).
- [#12547](https://github.com/aaif-goose/goose/issues/12547): "null result from llama cpp".
- [#13339](https://github.com/aaif-goose/goose/issues/13339): built-in web-search skills confuse local Ollama models.
- [#13369](https://github.com/aaif-goose/goose/issues/13369): auto-compaction triggers far below the threshold.
- [#13344](https://github.com/aaif-goose/goose/issues/13344): tool-result messages omit `tool_call_id` (ACP path).

---

## 3. Codex CLI

### a. Custom provider configuration and API

- VERIFIED. Chat Completions is removed. `WireApi` has only `Responses`. `wire_api = "chat"` gives this error: "`wire_api = "chat"` is no longer supported. How to fix: set `wire_api = "responses"` in your provider config." [model-provider-info/src/lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. OpenAI announced the removal on 2025-12-09, with a hard error from February 2026. [discussion 7782](https://github.com/openai/codex/discussions/7782)
- Result for ATLAS: Codex needs `POST {base_url}/responses` with SSE. A Chat Completions endpoint alone does not serve Codex.
- VERIFIED. Provider table `[model_providers.<id>]`. Keys: `name`, `base_url`, `env_key`, `env_key_instructions`, `experimental_bearer_token`, `auth`, `wire_api`, `capabilities`, `query_params`, `http_headers`, `env_http_headers`, `request_max_retries`, `stream_max_retries`, `stream_idle_timeout_ms`, `websocket_connect_timeout_ms`, `requires_openai_auth`, `supports_websockets`. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. Flags `--oss` and `--local-provider` (`lmstudio` or `ollama`). Config key `oss_provider`. [shared_options.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/utils/cli/src/shared_options.rs#L25), [discussion 7782](https://github.com/openai/codex/discussions/7782)
- VERIFIED. Built-in `ollama` (port 11434) and `lmstudio` (port 1234) use the Responses API at `http://localhost:<port>/v1`. The `ollama-chat` provider is removed. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- UNVERIFIED. File path `~/.codex/config.toml` and top-level key `model_provider`. The docs moved to developers.openai.com; I did not fetch them. [docs/config.md](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/docs/config.md)
- UNVERIFIED (search summary). Guides say that current `llama-server` has `/v1/responses`. One report says that llama.cpp rejects Codex tools whose `type` is not `function`. [unsloth #5141](https://github.com/unslothai/unsloth/issues/5141)

### b. Tool protocol and tool shapes

- VERIFIED. Codex sends tools in the Responses `tools` field. Tool types in source: `function`, `namespace`, `tool_search`, `web_search`, `custom` (freeform). [tool_spec.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/tools/src/tool_spec.rs#L23)
- VERIFIED. For an unknown model slug the fallback is: `shell_type: UnifiedExec`, `apply_patch_tool_type: None`. [model_info.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/model_info.rs#L97)
- VERIFIED. Codex registers `apply_patch` only if the model has `apply_patch_tool_type`. The only type is `Freeform` (a `custom` tool, not a JSON function). So an unknown local model gets no `apply_patch` tool. [spec_plan.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/spec_plan.rs#L1290), [openai_models.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/protocol/src/openai_models.rs)
- VERIFIED. Shell tool: function `exec_command` {`cmd` (required), `workdir`, `tty`, `yield_time_ms`, `max_output_tokens`, `shell`, `login`}, `strict: false`. Second tool: `write_stdin` {`session_id`, `chars`, `yield_time_ms`, `max_output_tokens`}. [shell_spec.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/handlers/shell_spec.rs)
- VERIFIED. `exec_command` intercepts a shell command that calls `apply_patch`. So a local model edits files with `exec_command`. [exec_command.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/tools/handlers/unified_exec/exec_command.rs#L180)
- Could not confirm the exact tool list that an unknown model receives by default (for example if `web_search` is in it). I read the type enum, not a captured request.

### c. Size of system prompt and tools

- Own byte count. The fallback base instructions `prompt.md` are 20,903 bytes (about 5.2k tokens). [prompt.md](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/prompt.md)
- UNVERIFIED (search summary, page not fetched). Alex Fazio measured about 8,497 input tokens for a minimal session on Codex CLI v0.114.0. [article](https://codex.danielvaughan.com/2026/04/19/system-prompts-compared-codex-gemini-claude-code/)

### d. Streaming and timeouts

- VERIFIED. `stream` is always true. `store` is false. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L1196)
- VERIFIED. Defaults: `stream_idle_timeout_ms` 300,000; `stream_max_retries` 5; `request_max_retries` 4 (maximum 100 each). Retry on 5xx and transport errors, not on 429. [lib.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider-info/src/lib.rs)
- VERIFIED. The request has no total timeout (`timeout: None`). [provider.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-client/src/provider.rs#L86)
- VERIFIED. The idle timer runs for each wait for the next SSE event, also the first one. On timeout the error is "idle timeout waiting for SSE". [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L583)
- VERIFIED. The SSE library ignores comment lines; they make no event. So comments do not reset the timer. [eventsource-stream event_stream.rs](https://github.com/jpopesculian/eventsource-stream/blob/master/src/event_stream.rs#L70) (library master, Codex pins 0.2.3)
- VERIFIED. Codex ignores unknown event types and `response.in_progress`. Each received event restarts the timer. So a repeated `response.in_progress` data event is a keep-alive. [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L536)
- VERIFIED. The stream must end with `response.completed`. If not, the error is "stream closed before response.completed". [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L583)

### e. Reasoning display

- VERIFIED. Codex handles `response.reasoning_summary_text.delta` and `response.reasoning_text.delta`. [sse/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/sse/responses.rs#L410)
- VERIFIED. Config keys: `hide_agent_reasoning` (default false) and `show_raw_agent_reasoning` (default false). [config_toml.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/config/src/config_toml.rs#L392)
- UNVERIFIED (inference from names). Summary deltas show by default. Raw `reasoning_text` deltas show only with `show_raw_agent_reasoning = true`.
- Codex does not read `reasoning_content`; that is a Chat Completions field.

### f. Session identifier and cache hints

- VERIFIED. Headers: `session-id`, `thread-id`, `x-client-request-id` (thread id), `x-openai-subagent` (for example `compact`, `review`). [headers.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/requests/headers.rs), [endpoint/responses.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/endpoint/responses.rs#L86)
- VERIFIED. Body: `prompt_cache_key` (session-derived by default) and `client_metadata`. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L711), [common.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/codex-api/src/common.rs#L285)
- VERIFIED. There is no top-level `instructions` field. Codex puts the base instructions at the front of `input` as a `developer` message. [client.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/client.rs#L1196)

### g. Context compaction

- VERIFIED. Unknown model: `context_window` 272,000, effective 95%. Override with `model_context_window` and `model_auto_compact_token_limit`. [model_info.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/model_info.rs#L97)
- VERIFIED. Trigger: token use reaches `min(configured limit, 90% of context window)`. [openai_models.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/protocol/src/openai_models.rs#L579)
- Result for ATLAS: the user must set `model_context_window`. If not, Codex thinks the window is 272,000 tokens.
- VERIFIED. For a non-OpenAI, non-Azure provider, compaction is local: Codex sends one more Responses request with a summarization prompt. [capabilities.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/model-provider/src/capabilities.rs#L24)
- VERIFIED. New history: initial context, retained user messages (maximum 20,000 tokens), then one summary message with a fixed prefix. [compact.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/core/src/compact.rs#L380)

### h. Known problems with small local models

- VERIFIED. [#35758](https://github.com/openai/codex/issues/35758) (open): `--oss` with LM Studio fails. Codex expects a `models` field in the model list; LM Studio returns `data`. Codex never reaches `/v1/responses`.
- Titles VERIFIED: [#43140](https://github.com/openai/codex/issues/43140) (`response.failed` waits for EOF and an idle timeout can replace it), [#55578](https://github.com/openai/codex/issues/55578) (terminal SSE failures shown as idle timeouts).
- UNVERIFIED (search summary): llama.cpp rejects non-function tools from Codex 0.123.0. [unsloth #5141](https://github.com/unslothai/unsloth/issues/5141)
- Could not confirm if Codex calls `GET {base_url}/models` for a plain custom provider. I read `should_refresh_models` but did not trace all conditions. [manager.rs](https://github.com/openai/codex/blob/5228d94a27b7f84cae4854acbb5ea3b3e90dfeaf/codex-rs/models-manager/src/manager.rs#L956)

---

## 4. Zed agent

### a. Custom provider configuration and API

- VERIFIED. File: Zed `settings.json`. Keys: `language_models.openai_compatible.<provider-id>.api_url`, `available_models[]`, `custom_headers`. Model keys: `name`, `display_name`, `max_tokens` (the context window), `max_output_tokens`, `max_completion_tokens`, `reasoning_effort`, `capabilities`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md), [language_model.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/settings_content/src/language_model.rs#L424)
- VERIFIED. Capability defaults: `tools` true, `images` false, `parallel_tool_calls` false, `prompt_cache_key` false, `chat_completions` true, `interleaved_reasoning` false, `max_tokens_parameter` false. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. Default API: `POST {api_url}/chat/completions`. With `capabilities.chat_completions: false`, Zed uses the Responses endpoint. [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L1220), [open_ai_compatible.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_models/src/provider/open_ai_compatible.rs#L312)
- VERIFIED. The API key comes from the keychain or from `<PROVIDER_ID>_API_KEY`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. Zed also has separate providers `llama.cpp`, `ollama` and `lmstudio`. The `llama.cpp` provider reads the context length from `/props`. [use-a-local-model.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-a-local-model.md)

### b. Tool protocol and tool shapes

- VERIFIED. Zed uses native tool calling (`tools`, `tool_choice`, `parallel_tool_calls`). [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L735)
- VERIFIED. Tool names and arguments ([tools directory](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/tools)):
  - `edit_file` {`path`, `edits[]` of {`old_text`, `new_text`}}. Matching is fuzzy. [edit_session.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/tools/edit_session.rs#L46)
  - `write_file` {`path`, `content`}
  - `terminal` {`command`, `cd`, `timeout_ms`?, `head_lines`?, `tail_lines`?}; a `sandboxed_terminal` variant adds `allow_hosts`.
  - Others: `read_file`, `grep`, `find_path`, `list_directory`, `move_path`, `delete_path`, `create_directory`, `copy_path`, `diagnostics`, `fetch`, `web_search`, `spawn_agent`.

### c. Size of system prompt and tools

- Own byte count. `system_prompt.hbs` is 19,815 bytes as a template (about 5k tokens). [system_prompt.hbs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/templates/system_prompt.hbs)
- Could not confirm the size of the tool definitions or a published measurement.

### d. Streaming and timeouts

- VERIFIED. `stream` is true for all models except names that start with `o1-`. Zed sends `stream_options` when it streams. [completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/completion.rs#L84)
- VERIFIED. The application HTTP client has no read timeout (`read_timeout: None`). Connect timeout 10 s, TCP keep-alive 30 s. [main.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/zed/src/main.rs#L513), [reqwest_client.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/reqwest_client/src/reqwest_client.rs#L33)
- VERIFIED. I found no timeout in the agent thread code (grep of `thread.rs`). Retries: 4 attempts, base delay 5 s. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L182)
- VERIFIED. The SSE reader keeps only lines that start with `data:`. It ignores comments. A chunk with no choices is accepted. [open_ai.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/open_ai.rs#L1092), [chat_completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_model_core/src/chat_completion.rs#L85)
- Result for ATLAS: Zed waits as long as the TCP connection stays open. No config key for a request timeout was found.

### e. Reasoning display

- VERIFIED. Zed reads `reasoning` first, then `reasoning_content`, and also `reasoning_details`. It makes Thinking events for the agent panel. [chat_completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/language_model_core/src/chat_completion.rs#L113)
- VERIFIED. With `capabilities.interleaved_reasoning: true`, Zed sends prior thinking back as `reasoning_content`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- UNVERIFIED. The docs say that `reasoning_effort` "enables thinking in the agent panel". I did not confirm if Zed hides received reasoning when this key is not set.

### f. Session identifier and cache hints

- VERIFIED. No session header by default. With `capabilities.prompt_cache_key: true`, Zed sends body field `prompt_cache_key` = thread id. [completion.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/open_ai/src/completion.rs#L229), [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L4154)
- VERIFIED. `custom_headers` gives fixed headers only. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)

### g. Context compaction

- VERIFIED. Setting `agent.auto_compact` {`enabled`: true, `threshold`: "90%"}. The threshold can be a percentage, a positive token count or a negative count (tokens remaining). [default.json](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/assets/settings/default.json#L1294)
- VERIFIED. Auto-compaction runs only if the context window is 80,000 tokens or more (`MIN_COMPACTION_CONTEXT_WINDOW`). Below that, Zed only warns the user. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L121)
- Result for ATLAS: with a small model (`max_tokens` below 80,000), Zed sends the full history until the server rejects it.
- VERIFIED. The context limit is the configured `max_tokens`. [use-api-access.md](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/docs/src/ai/use-api-access.md)
- VERIFIED. After compaction the server sees: system prompt, retained user messages (last 80,000 bytes), a user message "The previous conversation was compacted. Use this summary as context: ...", then later messages. [thread.rs](https://github.com/zed-industries/zed/blob/985bbf42e684ef5b5a9312a6abf075aeafbaf5b9/crates/agent/src/thread.rs#L5228)

### h. Known problems with small local models

- VERIFIED (body read). [#57166](https://github.com/zed-industries/zed/issues/57166): llama.cpp returns "request exceeds the available context size" at 16,384 tokens; Zed does not truncate.
- Titles VERIFIED: [#65017](https://github.com/zed-industries/zed/issues/65017) (llama.cpp models think when thinking is disabled), [#53135](https://github.com/zed-industries/zed/issues/53135) (inline assistant cannot handle thinking from an OpenAI-compatible provider), [#58443](https://github.com/zed-industries/zed/issues/58443) (unable to add a local provider).

---

## 5. Qwen Code

### a. Custom provider configuration and API

- VERIFIED. File: `~/.qwen/settings.json` (user) or `.qwen/settings.json` (project). [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. Key `modelProviders.openai[]` with `id`, `name`, `envKey`, `baseUrl`, `wireApi`, `generationConfig`. A custom provider id needs `providerProtocol`. `baseUrl` is the `/v1` root. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)
- VERIFIED. `generationConfig` keys: `timeout`, `maxRetries`, `streamIdleTimeoutMs`, `contextWindowSize`, `customHeaders`, `extra_body`, `samplingParams`, `enableCacheControl`, `toolResultContentFormat`, `splitToolMedia`. [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. Environment variables only: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`. [auth.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/auth.md)
- VERIFIED. Default API is Chat Completions through the `openai` npm SDK (5.11.0). `wireApi: "responses"` selects `/v1/responses`. There is no automatic fallback. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)

### b. Tool protocol and tool shapes

- VERIFIED. Native tool calling. Names: `edit`, `write_file`, `read_file`, `run_shell_command`. [tool-names.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/tool-names.ts#L22)
  - `edit` {`file_path`, `old_string`, `new_string`, `replace_all`?, `record_as_artifact`?} [edit.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/edit.ts#L926)
  - `write_file` {`file_path`, `content`} (interface fields; I did not read its JSON schema) [write-file.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/write-file.ts#L81)
  - `run_shell_command` {`command`, `is_background`, `timeout`?, `description`?, `directory`?} [shell.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/tools/shell.ts#L7093)

### c. Size of system prompt and tools

- Could not confirm. `prompts.ts` is 92,759 bytes but it holds several prompts. [prompts.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/prompts.ts)
- UNVERIFIED (search summary). A testdino.com benchmark measures 11 agents and says Qwen Code totals include background memory calls. [benchmark](https://testdino.com/blog/harness-overhead-benchmark)

### d. Streaming and timeouts

- VERIFIED. Streaming calls send `stream: true` and `stream_options: {include_usage: true}`. Non-streaming calls send `stream: false`. [pipeline.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/pipeline.ts#L1285)
- VERIFIED. `timeout`: default 120,000 ms. It covers connect and first response only. `0` disables. Env: `QWEN_CODE_API_TIMEOUT_MS`. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. `streamIdleTimeoutMs`: default 240,000 ms between chunks. Env: `QWEN_STREAM_IDLE_TIMEOUT_MS`. `0` disables. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts)
- VERIFIED. Stream lifetime cap: 900,000 ms (15 minutes) for one stream. Chunks do not refresh it. Only env `QWEN_STREAM_MAX_LIFETIME_MS` changes it; `settings.json` cannot. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. `maxRetries` default 3. [constants.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/constants.ts)
- VERIFIED (openai-node master, not the pinned 5.11.0). The SDK decoder ignores SSE comment lines. So comments do not reset the idle guard. [streaming.ts](https://github.com/openai/openai-node/blob/master/src/core/streaming.ts#L708)
- UNVERIFIED (inference). A data chunk with empty choices is an SDK chunk, so it should reset the idle guard. I did not read `withStreamGuards`.
- Result for ATLAS: defaults require headers in 120 s, a chunk each 240 s, and the full stream in 15 minutes.

### e. Reasoning display

- VERIFIED. Qwen Code reads `reasoning_content` first, then `reasoning`. [converter.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/converter.ts#L1628)
- VERIFIED (docs). The transcript has thinking blocks; `Ctrl+O` expands or collapses them. [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)
- VERIFIED. For model names with `qwen3`, it copies `reasoning_content` to `reasoning` in the history that it sends. [default.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/provider/default.ts)

### f. Session identifier and cache hints

- VERIFIED. Header `session_id` goes only to three Alibaba hosts over HTTPS. A custom endpoint gets no session id by default. [outbound-session-id.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/outbound-session-id.ts)
- VERIFIED. Opt-in: a `customHeaders` value can hold `${session_id}`. It needs `outboundCorrelation.allowDynamicHeaderValues: true`. [model-providers.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/model-providers.md)
- VERIFIED. The default provider adds only `User-Agent: QwenCode/<version>`. The `metadata` object is DashScope only. [default.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/openaiContentGenerator/provider/default.ts), [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)

### g. Context compaction

- VERIFIED. Key `context.autoCompactThreshold`, default 0.85. Trigger = `min(0.85 x window, window - 20,000 - 13,000)`; if that ceiling is not positive, `0.85 x window`. Example: a 64,000 window compacts at about 31,000 tokens. [chatCompressionService.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/services/chatCompressionService.ts#L112)
- VERIFIED. Context window: `contextWindowSize`, else a model-name table, else 200,000. No server query was found. [tokenLimits.ts](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/packages/core/src/core/tokenLimits.ts#L17)
- VERIFIED. After compaction the history is a summary plus restored recent files (default 5) and images (default 3). [settings.md](https://github.com/QwenLM/qwen-code/blob/7e95e855ef588677af2556b7add08f3f0dd7eb62/docs/users/configuration/settings.md)

### h. Known problems with small local models

- VERIFIED (body read). [#13415](https://github.com/QwenLM/qwen-code/issues/13415): local Qwen3.x names map to a 1,000,000 window; compaction never runs; llama.cpp returns 400.
- VERIFIED (body read). [#14203](https://github.com/QwenLM/qwen-code/issues/14203): a memory catalog at the request tail changes each request; llama.cpp re-processes the full prompt.
- VERIFIED (body read). [#4028](https://github.com/QwenLM/qwen-code/issues/4028): one question took 8 min 33 s in Qwen Code and 2 min 32 s in the llama.cpp web UI.
- Titles VERIFIED: [#12878](https://github.com/QwenLM/qwen-code/issues/12878) and [#13853](https://github.com/QwenLM/qwen-code/issues/13853) (tools without `parameters` break strict servers), [#14112](https://github.com/QwenLM/qwen-code/issues/14112) (vLLM rejects `tool_choice: "required"`), [#14096](https://github.com/QwenLM/qwen-code/issues/14096) (vLLM overflow errors not recognized), [#16159](https://github.com/QwenLM/qwen-code/issues/16159), [#15855](https://github.com/QwenLM/qwen-code/issues/15855) (`contextWindowSize` removed automatically).

---

## Comparison table

| Client | API used | Tool protocol | Edit tool names | Streaming required | Timeout default and config key | Shows reasoning field | Session id sent | Compaction trigger |
|---|---|---|---|---|---|---|---|---|
| Crush | Chat Completions (type `completions`) | Native `tools` | `edit`, `multiedit`, `write`, `bash` | Yes, always | First part max(`request_timeout`, 5 min); then `request_timeout` 2 min idle; 10 min header limit | `reasoning_content`, `reasoning` | Headers `x-session-id`, `x-session-affinity` | Remaining <= 20% of window (<= 20k above 200k) |
| Goose | Chat Completions by default; Responses by path or model | Native `tools`; optional text shim | `edit`, `write`, `shell` | Default yes; `supports_streaming: false` allowed | 600 s for headers, then 600 s read idle; `timeout_seconds`, `OPENAI_TIMEOUT` | `reasoning_content`, `reasoning`; CLI display off by default | Header `agent-session-id` | 80% of limit (`GOOSE_AUTO_COMPACT_THRESHOLD`) |
| Codex CLI | Responses only | Native Responses tools | `exec_command` (no `apply_patch` for unknown models) | Yes, always | 300 s between SSE events; `stream_idle_timeout_ms` | `response.reasoning_summary_text.delta` | Headers `session-id`, `thread-id`; body `prompt_cache_key` | min(configured, 90% of window); window 272k if not set |
| Zed agent | Chat Completions by default; Responses by capability | Native `tools` | `edit_file`, `write_file`, `terminal` | Yes (not for `o1-` names) | No read timeout; no key found | `reasoning`, `reasoning_content` | None by default; `prompt_cache_key` if capability on | 90% (`agent.auto_compact.threshold`); off below 80k window |
| Qwen Code | Chat Completions by default; Responses by `wireApi` | Native `tools` | `edit`, `write_file`, `run_shell_command` | Yes for the main loop | 120 s first response (`timeout`); 240 s idle (`streamIdleTimeoutMs`); 15 min stream cap | `reasoning_content`, `reasoning` | None by default; opt-in `${session_id}` header | 85% or window minus 33k (`context.autoCompactThreshold`) |

## Items not confirmed

1. Codex: config file path and `model_provider` key (docs site not fetched).
2. Codex: exact default tool list for an unknown model; whether `GET /models` is called for a plain custom provider.
3. Codex: which reasoning deltas show by default (inference from key names).
4. Codex with llama.cpp: tool-type rejection report (search summary only).
5. Goose: SSE comments reset the read timeout (inference, not tested).
6. Qwen Code: empty chunks reset the idle guard (inference); system prompt and tool token size.
7. Zed: reasoning display without `reasoning_effort`; tool definition size.
8. All clients: no token measurement by a named third party was fetched. Sizes are own byte counts.
9. Goose issue bodies and some Crush, Zed, Qwen and Codex issue bodies were not read (titles only).
