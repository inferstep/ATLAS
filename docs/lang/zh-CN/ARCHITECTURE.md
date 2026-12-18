<!-- source: docs/reference/ARCHITECTURE.md synced-through: fb1a649f8ad3d23c19524227bf89ff811f985f03 -->
> **[English](../../reference/ARCHITECTURE.md)** | **简体中文** | **[日本語](../ja/ARCHITECTURE.md)** | **[한국어](../ko/ARCHITECTURE.md)**

# ATLAS 架构

ATLAS 的系统架构。采用双层设计。外层端点（atlas-endpoint）在编码客户端与模型之间提供 OpenAI Chat Completions 接口。内层 V3 pipeline 只在开启时生成并选择多样化的代码候选。

---

## 1. 系统概览

```mermaid
graph LR
    User["User"] --> Client["coding client"]
    Client --> Endpoint["atlas-endpoint\n:8090"]

    subgraph outer["Outer Layer"]
        Endpoint --> LLM["llama-server\n:8080"]
        Endpoint -->|"only ATLAS_CANDIDATES=true"| V3Service["v3-service\n:8070"]
    end

    subgraph inner["Inner Layer"]
        V3Service --> LLM
        V3Service -->|"profile lens"| Lens["geometric-lens\n:8099"]
        Lens --> LLM
    end

    style User fill:#333,color:#fff
    style Client fill:#1a3a5c,color:#fff
    style Endpoint fill:#1a3a5c,color:#fff
    style LLM fill:#5c1a1a,color:#fff
    style V3Service fill:#2d5016,color:#fff
    style Lens fill:#2d5016,color:#fff
```

各服务既可以通过 Docker Compose（推荐）作为容器运行，也可以在裸机上作为本地进程运行。只有 llama-server 使用 GPU，其余所有组件都跑在 CPU 上。

终端界面 **atlas-tui**（Bubbletea）是端点的可选调试工具。它读取端点的 `/events`，显示各阶段与事件。它可以用 `/chat` 发送一条测试消息（见 [CLI.md § Send a test message in the terminal interface](../../reference/CLI.md#send-a-test-message-in-the-terminal-interface)）。需要手动构建并启动（见 [CLI.md § The terminal interface](../../reference/CLI.md#the-terminal-interface)）。

客户端使用 `/v1/chat/completions`（OpenAI Chat Completions 格式，见 §3）。该契约记录在 [API.md](../../reference/API.md) 中。

### 1.1 支持的加速器

llama-server 是唯一使用 GPU 的服务；其余每个 ATLAS 服务都跑在 CPU 上（atlas-endpoint 是 Go，v3-service 和 geometric-lens 是 Python）。这让多后端的表面积保持很小 —— 添加一个新加速器意味着一个新的 Dockerfile 加上一个入口点环境变量分支，而不是改动整个 pipeline。

| 后端 | 状态 (V3.1.x) | 镜像 / 构建路径 | Compose override | 已测试显卡 |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | 支持 (Supported)（自 V3.1.0 起） | `services/inference/Dockerfile.v31` → `atlas-llama` | （默认） | RTX 5060 Ti 16GB（基准）。发布的镜像只针对 Blackwell（计算能力 12.0/12.1）编译；更早的代次需要本地重建 —— 见 [SETUP.md](../../guides/SETUP.md) |
| **ROCm / HIP** (AMD) | 社区验证 (Community-tested)（自 V3.1.1 起） | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm` | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX（社区冒烟测试，GH #26） |
| **Metal** (Apple Silicon) | 支持 ([#32](https://github.com/inferstep/ATLAS/issues/32)) | 混合方案：原生 llama-server (Metal) + 其余组件用 Docker（macOS 无法将 GPU 直通给容器） | `deploy/compose/docker-compose.macos.yml` | M 系列；≤16 GB 用 Q4_K_M，≥24 GB 统一内存用 Q6_K |
| **Vulkan**（跨厂商回退） | 预览 (Preview) | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe CPU 启动路径（已冒烟测试）；尚无真实 GPU 验证 |
| **SYCL** (Intel Arc) | 路线图 (Roadmap) —— Intel Arc 目前使用 `vulkan` | 待定 | 待定 | — |

**后端选择发生在安装时，而非运行时。** `atlas init` 运行 `tier.detect_gpu()`（见 `atlas/commands/tier.py`），在所有检测到的厂商中挑选显存最大的 GPU（可用 `ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX` 覆盖），并把 `ATLAS_BACKEND={cuda|rocm|metal|vulkan}` 写入 `.env`。当主机存在打包好的原生后端时，检测会解析到它：NVIDIA 用 CUDA，x86_64 上的 AMD 用 ROCm，macOS 用混合 Metal 路径。当主机没有打包好的原生后端时（Intel Arc、arm64 上的 AMD、无法识别的厂商），向导会提供 Vulkan 通用回退（默认选是）：一个镜像覆盖 AMD、Intel、Adreno、MoltenVK 和 lavapipe CPU 光栅化器，性能比调优过的原生后端低大约 20–40%。只有当完全不存在可用的后端时，它才会拒绝 —— 而不是写出一个无法启动的 `.env`。每个后端都有自己预构建的镜像；用户不会运行一个打包了所有后端库的臃肿镜像。

**自带模型的表面（V3.1.1）。** `atlas lens check` 是针对运行中的 llama-server 的一次廉价预检，用于报告当前加载的模型是否与 Lens 兼容。`atlas lens build --samples <path>` 封装了 `services/geometric-lens/geometric_lens/training.py`，按模型原生的嵌入维度训练全新的 C(x)（`cost_field.pt`）**和** G(x)（XGBoost）工件。二者结合让用户无需 fork lens 代码即可换入非默认的 GGUF —— C(x) 构造函数接受任意 `input_dim`，因此逐模型变化的只有训练出来的权重。面向用户的流程见 [CLI.md § atlas lens](../../reference/CLI.md#atlas-lens)；`atlas lens publish`（或合并的 `atlas publish`）会把工件上传到 HuggingFace，并开出固定其哈希的注册表 PR。

**与厂商无关的部分**（在每个后端上都可用）：语法约束的 JSON、自嵌入（`/embedding`）、逐层隐藏状态、ASA 控制向量（由 llama.cpp 的 `control_vector_load` 加载，与后端无关）、KV 缓存量化、端点、V3 pipeline 以及 Geometric Lens。

**逐后端有差异的部分：**
- **Flash attention。** CUDA + ROCm：完整支持。Metal：受限（llama.cpp 的 Metal 后端对部分 head 尺寸支持 flash-attn；不支持时默认关闭）。Vulkan：取决于驱动。
- **固定（pinned）主机内存。** `GGML_CUDA_NO_PINNED` 适用于 CUDA + ROCm（HIP 在 GGML 兼容层镜像了 CUDA 的路径）。Metal/Vulkan 不使用 CUDA/HIP 的固定内存路径。
- **多 GPU + 张量并行。** V1 在每个后端上都只支持单 GPU；多 GPU 是 GH #34，不绑定到特定厂商。
- **Apple 统一内存。** macOS 共享 GPU+系统内存；"VRAM" 的算法实际上是"总共 16 GB 减去操作系统 + 应用"。见 §7。

K3s 部署路径（`scripts/install/install.sh`，清单在 `deploy/k3s/` 中）截至 V3.1.1 仅支持 CUDA。
要在 Kubernetes 上支持 ROCm，需要通过 `hostPath` 挂载 `/dev/kfd` 和 `/dev/dri`。
还需要与 `deploy/compose/docker-compose.rocm.yml` 一样加入 `render` 和 `video` 组。

---

## 2. 服务

| 服务 | 端口 | 语言 | 用途 |
|---------|------|----------|---------|
| **llama-server** | 8080 | C++ (llama.cpp) | LLM 推理（CUDA / ROCm / Metal / Vulkan；SYCL 在路线图上 —— 见 §1.1）、语法约束的 JSON、自嵌入、逐层残差隐藏状态 |
| **atlas-endpoint** | 8090 | Go | 编码客户端与引擎之间的 OpenAI Chat Completions 接口。`/v1/chat/completions`、`/v1/models`、`/events` 需要客户端密钥；`/health`、`/ready`、`/version` 不需要。见 §3。 |
| **atlas-tui** | （客户端） | Go | 4.0 版端点的可选 Bubbletea 调试工具；只调用端点的 `/events`、`/v1/models` 和 `/v1/chat/completions`。 |
| **v3-service** | 8070 | Python | V3 pipeline 的 HTTP 封装（PlanSearch、DivSampling、PR-CoT 等）。端点只在 `ATLAS_CANDIDATES=true` 时调用它 |
| **geometric-lens** | 8099 | Python (FastAPI) | 内部 `/internal/*` 打分服务：C(x) 能量打分、G(x) XGBoost 质量预测、逐步打分。可选：用 profile `lens` 启动 |

3.x 版还运行 atlas-proxy（agent 循环）和 sandbox（代码运行器）。4.0 版删除了它们。

---

## 3. atlas-endpoint（外层）

atlas-endpoint 是编码客户端与引擎（llama-server）之间的服务器。它提供 OpenAI Chat Completions 接口。客户端拥有工具和工作目录。端点不运行工具，也不运行代码。模型的回复连同工具调用一起回到客户端，由客户端运行工具。

程序位于 `services/proxy/cmd/atlas-endpoint/main.go`，代码位于 `services/proxy/internal/endpoint/`。在 Docker Compose 中，镜像 `atlas-proxy` 运行命令 `atlas-endpoint`。接口契约见 [API.md](../../reference/API.md)，4.0 版的设计见 [4.0 版架构](../../architecture/README.md)。

| 路由 | 客户端密钥 | 作用 |
|---|---|---|
| `POST /v1/chat/completions` | 需要 | 把聊天请求发给引擎，并返回回复。 |
| `GET /v1/models` | 需要 | 返回引擎的模型。 |
| `GET /events` | 需要 | 以流的形式发送阶段事件。atlas-tui 读取它。 |
| `GET /health` | 不需要 | 返回 `{"status":"ok","session_store":"ok"}`。存储无法写入时，返回 `{"status":"degraded","session_store":"store_off"}`。 |
| `GET /ready` | 不需要 | 引擎的健康检查返回 200 时返回 200，否则返回 503。 |
| `GET /version` | 不需要 | 返回事件格式版本（`format_version`）。 |

**客户端密钥。** 需要密钥的路由检查 `Authorization: Bearer <key>`。端点在每个需要密钥的请求上读取密钥文件。密钥文件不存在、为空或与服务令牌相同时，这些路由返回 401。`atlas key` 显示密钥，`atlas key --new` 生成新密钥。

**会话存储。** 端点把每个带工具的请求（agent 轮次）保存到会话存储中。在 Docker Compose 中，存储位于卷 `endpoint-data`。

**机制**

| 机制 | 状态 | 内容 |
|---|---|---|
| 工具调用的格式检查 | 开 | 检查工具调用的格式。失败时，最多在内部修复 2 次。 |
| 遮蔽（masking） | 开 | 把旧工具结果的正文替换为一行，再发给引擎。客户端和会话存储保留完整历史。 |
| agent 槽位 | 开 | 引擎有第二个槽位时，为 agent 轮次指定一个引擎槽位。 |
| 会话槽位 | 开 | 给每个会话一个专用的引擎槽位。会话可以重用其提示缓存。 |
| 循环检查 | 关 | 停止重复的输出和重复的工具调用。 |
| V3 候选 | 关（`ATLAS_CANDIDATES=true` 时开） | 把通过检查的回复中的代码写入与编辑发给 V3 服务。见 §4。 |

**设置**

| 变量 | 默认值 | 内容 |
|---|---|---|
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` | 引擎的 URL |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` | 发给引擎的服务令牌。文件不存在时，引擎不需要密钥。 |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | 客户端密钥文件 |
| `ATLAS_PARALLEL_SLOTS` | `1`（Docker Compose 传入 `2`） | 引擎槽位数 |
| `ATLAS_PROXY_HOST` / `ATLAS_PROXY_PORT` | `127.0.0.1` / `8090` | 监听地址和端口 |
| `ATLAS_CANDIDATES` | `false` | V3 候选的开关 |
| `ATLAS_V3_URL` | `http://localhost:8070` | V3 服务的 URL |
| `ATLAS_V3_MODEL_CALLS` / `ATLAS_V3_CANDIDATES` / `ATLAS_V3_REPAIRS` | `40` / `6` / `2` | 一次聊天请求中 V3 可用量的上限 |

3.x 版在这里由 atlas-proxy 运行 agent 循环。4.0 版删除了它。

---

## 4. V3 Pipeline（内层）

端点只在 `ATLAS_CANDIDATES=true` 时调用 V3（默认关闭）。此时，端点把通过检查的回复中 Tier 2 及以上文件的代码写入与编辑发给 V3。对来自端点的请求，V3 不运行代码，只做语法检查。下文描述的 sandbox 步骤属于 3.x 版。该 pipeline 有四个阶段，且在每个阶段都设有提前退出。

### Pipeline 流程

```mermaid
flowchart LR
    Entry["T2 detected"] --> Probe["Probe"] --> Score1["C(x)/G(x)"] --> SB1["Sandbox"]
    SB1 --> Pass1{"Pass?"}
    Pass1 -->|"Yes"| Done["Done"]

    Pass1 -->|"No"| PS["PlanSearch"] --> DS["DivSampling"] --> BF["BudgetForcing"] --> Build["Build Check"] --> Score2["Score K"] --> SB2["Test K"]

    SB2 --> AnyPass{"Passed?"}
    AnyPass -->|"2+"| SStar["S* Tiebreak"] --> Done
    AnyPass -->|"1"| Select["Lens Select"] --> Done

    AnyPass -->|"0"| FA["Failure Analysis"] --> PRCOT["PR-CoT"]
    PRCOT --> PRPass{"Pass?"}
    PRPass -->|"Yes"| Done
    PRPass -->|"No"| Refine["Refinement"] --> Done

    style Entry fill:#1a3a5c,color:#fff
    style Done fill:#333,color:#fff
    style Probe fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
    style SStar fill:#2d5016,color:#fff
    style Select fill:#2d5016,color:#fff
    style Score1 fill:#2d5016,color:#fff
    style Score2 fill:#2d5016,color:#fff
    style SB1 fill:#2d5016,color:#fff
    style SB2 fill:#2d5016,color:#fff
    style Build fill:#2d5016,color:#fff
    style PRCOT fill:#5c3a1a,color:#fff
    style Refine fill:#5c3a1a,color:#fff
    style FA fill:#5c3a1a,color:#fff
```

图例：蓝色 = 生成，绿色 = 验证/选择，棕色 = 修复。

### 各阶段细节

**Phase 0: Probe** 以渐进式预算重试（light → standard → nothink）生成单个基线候选。它用所选模型的 C(x)/G(x) 工件打分，并在 sandbox 中测试。如果通过，pipeline 立即退出。

**候选分配：CxGx 闸门**（以 `phase2` / `phase2_allocated` 发出）决定失败的探测能获得多少个候选。探测的 C(x)+G(x) 组合分数（一次嵌入提取，两个模型都用）驱动一条两步规则：校准后的 C(x) 归一化能量在 Budget Forcing 所用的同一阶梯上选出基础 tier，而 G(x) 质量分数在低于该模型校准的 severe 边界时把这个 tier 抬高 +1，在远低于它（0.75 倍）时抬高 +2 —— 也就是探测在 C(x) 看来便宜、在 G(x) 看来却是错的那种情况。tier 决定 k（`nothink` 1、`standard` 3、`hard` 5、`extreme` 8），并受一条硬性的 **k >= 3 下限**约束，因此闸门只能在原先固定的 k=3 之上增加候选，不能减少；它的最坏情况就是旧行为。两个信号都需要该模型的校准文件（`cx_normalization.json`、`gx_thresholds.json`）：lens 缺失、不可达或未校准时，一律在 `standard` 下分配恰好 k=3，于是未校准的 bundle 会运行它此前运行的那条 pipeline，而不是按一把对它毫无意义的尺子来路由。

这条下限正是它与此前被移除的纯 C(x) 分配器的区别：那一版没有下限，会把 k=1 交给探测*刚刚失败*的任务。由 lens 驱动的分配是否优于固定或随机分配的层级，目前尚未测量。此前的四臂比较（带闸门、固定 k=3、把同样的层级组合在任务间打乱、k=8，每臂 n=175）无法作为任何一方的证据：它在 Qwen3.5-9B 上、使用不在本仓库中的打过补丁的运行器、开启了线上闸门无法使用的升级思考模式、并在训练 G(x) 头所用的 LiveCodeBench 任务上运行，而在该样本量下各臂的差异都在噪声范围之内。

线上路径的差异：3.x 版代理的 V3 桥接会在 `ATLAS_V3_TIMEOUT`（默认 180s）后放弃一次 pipeline 调用，这是 bench 从未有过的上限；因此无限制地升级到 k=8 会把预算全花在生成上，最终返回超时兜底，而不是时钟本可以产出的 k=3 答案。为此线上编排器会把剩余的实际时间以及在该任务上观测到的单次调用延迟一并传入，闸门则把 tier 降到预算真正能生成的水平 —— 同时保留一次精化迭代，使升级不会饿死 Phase 3 —— 但绝不会低于下限。bench 运行器不传预算，严格按测得的结果分配。实现位于 `services/v3-service/stages/cxgx_gate.py`，由两个编排器共享。

**Phase 1: 约束驱动的生成**

- **PlanSearch** 通过提取不同的约束集合，生成 3 个结构上不同的实现计划
- **DivSampling** 施加扰动多样性：4 个角色（competitive_programmer、systems_engineer、mathematician、pragmatist）+ 4 条指令（step_by_step、edge_case_first、complexity_aware、constraint_driven）+ 4 种风格（functional、pythonic、optimize_iteratively、structured）
- **Budget Forcing** 控制思考 token 的分配：

| Tier | 思考 token | Wait 注入 |
|------|----------------|----------------|
| nothink | 0 | 模板级禁用思考 |
| light | 1,024 | 无 |
| standard | 2,048 | 若思考结束时 < 512 token |
| hard | 4,096 | 若思考结束时 < 1,024 token |
| extreme | 8,192 | 若思考结束时 < 2,048 token |

Wait 注入会追加 "Wait, let me reconsider.\n" 以请求更长的一轮推理。Tier 选择使用所选模型经过校准的 C(x) 能量；没有校准时，ATLAS 使用配置的默认预算，而不是套用另一个模型的常量。

**Phase 2: 验证与选择**

- **构建验证**：Python（`py_compile`）、TypeScript（`tsc --noEmit`）、JavaScript（`node --check`）、Go（`go build`）、Java（`javac`）、Kotlin（`kotlinc`）、Rust（在 sandbox 的 `/execute` 路径上用 `rustc`；含 `Cargo.toml` 的项目会被识别并使用 `cargo build`，`cargo check` 仅通过构建命令白名单接受）、C/C++（`/execute` 上执行带 `-Wall` 的完整 `gcc`/`g++` 编译；`-fsyntax-only` 只适用于 `/syntax-check` 路由）、Ruby（`ruby -c`，解释型语言，无编译步骤）、PHP（`php -l`，同上）、Shell（`bash -n`）。Next.js、React、Flask、Django、Express 有框架级覆盖。
- **否决（Veto）**：即使候选通过了 sandbox，仍有三项检查可以否决它 —— lens 否决（逐步的 `gx_min` 低于该模型校准后的 severe 阈值：代码能跑，但生成模式已经塌陷成存根）、结构否决（tree-sitter 发现某个直接标识符调用无法解析到任何本地定义、import、内建或项目符号 —— 一个等待发生的 `NameError`），以及由开关控制的调用图否决（`ATLAS_CALL_GRAPH`：跨文件调用且作用域内没有定义）。被否决的候选会被标记为失败（`passed=false`、`vetoed_by`，否决理由作为其错误输出），并像其他失败候选一样进入 Phase 3 的修复池；最终的能量兜底永远不会返回它。如果所有候选都被否决且修复失败，pipeline 不返回代码，由调用方用自己的基线替代
- **Lens 选择**（≥1 个通过）：按 C(x) 能量排序，最低者胜出

**Phase 3: 修复**（若 0/K 通过）—— 三种策略，顺序执行并带提前退出：

- **失败分析**：对失败分类（wrong_algorithm、implementation_bug、edge_case_miss、time_limit、format_error、partial_correct）
- **元认知评估**：从观察到的失败类别推导并注入补偿性约束
- **PR-CoT**：4 个视角（logical_consistency、information_completeness、biases、alternative_solutions）×（分析 + 修复）= 约 8 次 LLM 调用，最多 3 轮
- **Refinement Loop**：失败分析 → 约束精炼 → 代码生成 → 测试 → 学习。2 次迭代，120s 预算，每次约 5+ 次 LLM 调用。余弦距离过滤（>= 0.15）防止假设重复

### 模块图

pipeline 阶段是 `services/v3-service/stages/` 中的 12 个 Python 模块。`services/v3-service/pipeline.py` 编排其中 11 个（10 个直接调用，`constraint_refinement` 通过精化循环）；`embedding_store` 只在离线 bench 运行器（`atlas/bench/v3_runner.py`）下运行，该运行器会把 checkout 中的 `services/v3-service/` 加入自身路径，因此两个调用方共享同一份阶段实现：

```mermaid
graph LR
    Main["pipeline.py"] --> CG["CxGx Gate"]
    Main --> PS["PlanSearch 1A"]
    Main --> DS["DivSampling 1B"]
    Main --> BF["BudgetForcing 1C"]
    Main --> CS["CandidateSelection"]
    Main --> FA["FailureAnalysis 3A"]
    Main --> PRCOT["PR-CoT 3C"]
    Main --> RL["RefinementLoop 3E"]
    Main --> STG["SelfTestGen"]
    Main --> LLM["LLMClient"]
    Bench["v3_runner.py\n(bench only)"] --> ES["EmbeddingStore"]

    RL --> FA
    RL --> CR["ConstraintRefiner 3B"]
    CG -->|"tier table"| BF
    CG -->|"budget helpers"| RL

    style Main fill:#333,color:#fff
    style Bench fill:#333,color:#fff
    style CG fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
    style CS fill:#2d5016,color:#fff
    style FA fill:#5c3a1a,color:#fff
    style CR fill:#5c3a1a,color:#fff
    style PRCOT fill:#5c3a1a,color:#fff
    style RL fill:#5c3a1a,color:#fff
    style STG fill:#333,color:#fff
    style LLM fill:#333,color:#fff
    style ES fill:#333,color:#fff
```

图例：蓝色 = Phase 1（生成），绿色 = Phase 2（选择），棕色 = Phase 3（修复），灰色 = 工具。由 `v3_runner.py` 供给的模块仅用于 bench 运行器；服务不会调用它们。服务本身是 `main.py`（HTTP 处理器）→ `pipeline.py`（编排器）→ `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` 这样的扁平同级模块。

---

## 5. Geometric Lens

一个神经打分系统，通过分析模型嵌入的几何结构，在不执行代码的情况下评估代码质量。完全运行在 CPU 上。服务表面仅对内（`/internal/*`）：C(x)/G(x) 打分（单次与逐步）。

#### 为什么叫 "Geometric Lens"？

Geometric Lens 背后的核心理念源自一个简单的前提：停止扩大模型，转而用支撑性的基础设施把它们包裹起来。Jose Crespo 的 ["Everyone's Wrong About AI Programming"](https://www.josecrespophd.org/p/everyones-wrong-about-ai-programming) 论证了 AI 生成的代码会漂向错误，因为当前的 LLM 工作在扁平的嵌入空间中，正确与错误的代码路径代价相同。解决方案是在模型周围构建一个能量景观，让正确的代码处于"下坡"、错误的代码处于"上坡"。

Anthropic 的 [Manipulating Manifolds](https://transformer-circuits.pub/2025/linebreaks/index.html) 研究提供了证据，表明 transformer 已经在其嵌入空间中创造出可操纵的几何结构 —— 原材料早已存在。Bar 等人的 [Geometric Unification of Generative AI](https://arxiv.org/html/2510.00666v1) 形式化了如何在数据流形上学习并使用距离函数来打分。

ATLAS 用两个互补的模型实现这一点。C(x) 是建立在所选模型自身嵌入之上的一个习得的能量函数（`hidden_dim`→512→128→1 的 MLP）。每个代码候选都由 llama-server 嵌入，C(x) 给它在那个几何结构中所处的位置打分。低能量意味着该候选与已知正确的代码聚成一类。高能量意味着它与已知错误的代码聚成一类。无需外部预言机，无需执行 —— 仅仅是所选模型表示的几何结构。

G(x) 是质量预测器 —— 一个建立在 PCA 降维嵌入之上的 XGBoost 分类器，根据候选在降维空间中所处的位置预测通过/失败。当 C(x) 回答"这个候选有多好？"时，G(x) 回答"这个候选可能通过吗？"它是唯一的 G(x) 实现：早先的度量张量形式及其可修正性端点在 XGBoost 成为部署路径后已被移除（几何感知变体见 git 历史）。

### 打分模型

```mermaid
graph LR
    EE["Embedding Extractor\nllama-server /embedding\nmodel hidden dim"] --> CX["C(x) Cost Field\nd→512→128→1\nSiLU + Softplus"]
    EE --> GX["G(x) XGBoost\nPCA(128) + classifier"]
    CX --> SVC["Service Layer\nevaluate_combined()"]
    GX --> SVC
    SVC --> V{"Verdict"}
    V -->|"at/above artifact low"| LC["likely_correct"]
    V -->|"between severe and low"| UN["uncertain"]
    V -->|"below artifact severe"| LI["likely_incorrect"]

    TR["Training Pipeline\ncontrastive ranking loss"] --> CX

    MT["Metric Tensor\ndiagonal G(x) in PCA space\n(code exists, not deployed)"] -.-> CORR["Correction Engine\n-α · G⁻¹ · ∇C"]

    style EE fill:#333,color:#fff
    style CX fill:#2d5016,color:#fff
    style GX fill:#2d5016,color:#fff
    style SVC fill:#333,color:#fff
    style TR fill:#1a3a5c,color:#fff
    style MT fill:#555,color:#ccc
    style CORR fill:#555,color:#ccc
```

以下数字描述的是已发表的 V3 研究所用的冻结参考工件；它们是出处记录，不是运行时的维度或默认值：

| 模型 | 参考架构 | 训练数据 | 性能 |
|-------|-------------|---------------|-------------|
| **C(x)** | 4096→512→128→1 MLP (SiLU, Softplus) | 597 个 LCB 嵌入（504 PASS，93 FAIL） | Val AUC 0.9467，分离度 2.04x |
| **G(x)** | PCA(4096→128) + XGBoost | 13,398 个嵌入（4,835 PASS，8,563 FAIL） | PCA 80.8% 方差 |

C(x) 的归一化是 `sigmoid(steepness × (energy - midpoint))`。所选模型的 `cx_normalization.json` 提供这两个值；`atlas lens build` 会从该模型带标签的 PASS/FAIL 候选中推导它们。G(x) 的判定阈值同样来自 `gx_thresholds.json`。缺少任一校准时，归一化的判定保持中性/未校准状态，而不是借用参考工件的标度。

每个当前的 Lens 工件包还包含 `model_identity.json`。服务要求其中的模型名与 llama-server 的 `/v1/models` 所报告的 served-model id 匹配（该探测失败时以 `ATLAS_MODEL_NAME` 作为回退）；仅凭嵌入宽度相等无法确立两个不同模型之间的兼容性。

**模型侧调用的归因。** Lens 对模型服务器的每次请求（`/embedding`、`/v1/models` 身份探测）都经由同一套传输，`geometric_lens/model_transport.py`，它转发 ATLAS 其余部分已在用的两个关联标头：`X-ATLAS-Request-ID` 与 `X-ATLAS-V3-Invocation-ID`。它们的取值只来自 Lens 中间件为当前请求绑定的身份（每个 ATLAS Python 服务都使用的同一批 ContextVars）；V3 在其打分调用上同时发送二者。没有绑定身份时标头缺席，不完整的一对保持不完整，绑定随请求结束清除，因此并发请求与后台工作无法交换或继承身份。启动与就绪工作（启动自检、一次 `/ready` 重跑）只在 `ATLAS_LENS_STARTUP_REQUEST_ID` 与 `ATLAS_LENS_STARTUP_INVOCATION_ID` 同时设置时携带身份；测试工具导出该对并在其 relay 上注册，普通部署两者皆不设。仅作归因：没有任何打分、选择、授权或完成逻辑读取这些标头，也没有任何候选字节或用户内容进入它们。

**3.x 版代理直接调用 Lens**（逐写打分，`/internal/lens/score-per-step`）。4.0 版端点不调用 Lens。

**嵌入容量边界。** llama-server 在单个物理批次（`-ub`，`ATLAS_UBATCH`）中处理一次 `/embedding` 请求，并拒绝更长的输入；Lens 的每次打分都是对整个序列的一次前向。该拒绝是部署的传输限制而非对文本的评判，它与每个分数分开存放：回答以 `scored: false` 连同每个分数字段中的 `null` 与一个类型化的 `failure`（`embed_capacity`，带服务器的 `input_tokens` 与 `capacity_tokens`、`model_server_error`、`model_server_unreachable`、`embedding_contract`、NaN 或无穷值的 `nonfinite_score`、`internal`）。服务路径上不做任何截断或切分，因为切分过的输入不是工件拟合时的那个向量。v3-service 把该失败记在候选上，将其排在每个已打分者之后，只作为最后存留的已验证候选交付；Lens 知道的容量（经 `LLAMA_EMBED_CAPACITY_TOKENS` 声明，或从一次拒绝中观测）报告于 `/health` 与 `/ready`。决策记录：[ADR 0010](../../adr/0010-lens-capacity-boundary-is-typed.md)。


> **注意：** 模型权重（.pt、.pkl 文件）未提交到仓库 —— 它们在训练期间构建，并烘焙进容器镜像或在运行时挂载。当模型文件缺失时，服务会优雅降级：C(x) 返回中性能量，G(x) 返回 `gx_score: 0.5` 和 `verdict: "unavailable"`。训练数据与权重可在 [HuggingFace](https://huggingface.co/datasets/itigges22/ATLAS) 获取。

---

## 6. Sandbox

3.x 版运行一个 sandbox 服务（代码运行器）。4.0 版不运行 sandbox。来自端点的 V3 请求只做语法检查，不运行代码。命令由客户端在用户的机器上运行。

---

## 7. VRAM 预算示例

一次实测的 RTX 5060 Ti 16GB 部署，使用 9B Q6 模型和 32K 上下文：

| 组件 | VRAM |
|-----------|------|
| Qwen3.5-9B-Q6_K 模型权重 | ~6.9 GB |
| KV 缓存（32K 上下文） | ~1.3 GB |
| **llama-server 合计** | **~8.2 GB** |
| Geometric Lens | 0（仅 CPU，模型约 12 MB RAM，PyTorch 运行时约 128 MB） |
| v3-service | 0（仅 CPU） |
| atlas-endpoint | 0（Go；内存上限 256 MiB，`ATLAS_PROXY_MEM`） |
| **空闲 VRAM** | **~7.8 GB** |

llama-server 之外的所有计算都跑在 CPU 上。GPU 仅用于 LLM 推理和嵌入提取。

### 7.1 逐后端的 VRAM 预算

上面 8.2 GB / 7.8 GB 空闲的拆分是一个示例，不是 ATLAS 的模型默认值。实际用量取决于 `atlas init` 所选的模型、量化、上下文和并行 slot 设置。其他后端在结构上有所不同：

| 后端 | 报告的 "VRAM" | 负载下的现实预算 | 备注 |
|---|---|---|---|
| **CUDA**（专用 VRAM） | 硬件规格（基准 5060 Ti 上为 16 GB） | 约规格的 95%（驱动保留约 500 MB） | 上表中的数字直接适用。 |
| **ROCm**（专用 VRAM） | 硬件规格 | 约规格的 90–95%（HIP 运行时比 CUDA 的略重） | RX 7900 XTX (24 GB) → 可以从容运行 14B Q5 + 32K 上下文，带 2 个并行 slot。 |
| **Metal**（Apple 统一内存） | 系统总 RAM | 系统 RAM 的 **约 70%** | 操作系统 + 浏览器 + IDE 吃掉约 30%。一台 16 GB 的 MBP 有约 11 GB 的*现实*预算 —— 一旦 macOS 自身的 GPU 工作集也占用同一块内存，留给 Qwen3.5-9B Q6_K（约 6.9 GB 权重 + 32K 时约 1.3 GB KV，见 §7）的余量就很少。≤16 GB 用 Q4_K_M（5 GB）；Q6_K 想要 ≥24 GB 统一内存。 |
| **Vulkan**（跨厂商） | 硬件规格 | 尚无实测部署（预览 (Preview) —— 仅在 lavapipe CPU 路径上验证过） | 预计比同一张卡上调优过的原生后端低约 20–40%。 |
| **SYCL**（Intel Arc） | 硬件规格 | 路线图 (Roadmap) —— Intel Arc 目前走 Vulkan | A770 (16 GB) 目标在保守意义上等价于 NVIDIA 16 GB。 |

---

## 8. 部署

Docker Compose 服务依赖图：

```mermaid
graph LR
    LLM["llama-server"] -->|"healthy"| AE["atlas-endpoint"]
    LLM -->|"healthy"| V3["v3-service"]
    LLM -->|"healthy"| GL["geometric-lens"]

    style LLM fill:#5c1a1a,color:#fff
    style GL fill:#2d5016,color:#fff
    style V3 fill:#2d5016,color:#fff
    style AE fill:#1a3a5c,color:#fff
```

`llama-server` 独立启动。`atlas-endpoint`、`v3-service` 和 `geometric-lens` 都等待 `llama-server` 变为健康。`geometric-lens` 只在 profile `lens` 下启动。同一个 `services/inference/entrypoint-v3.1.sh` 驱动 Docker Compose、裸机和 K3s，因此上下文大小、KV 缓存量化、flash attention 和 mlock 都由环境变量控制，行为在这些模式之间完全一致；macOS 混合路径通过 `scripts/install/atlas-llama-macos.sh` 启动原生 llama-server，该脚本复刻了入口点的各项标志。

安装及各模式的拉起步骤（NVIDIA / ROCm override、裸机、macOS 混合 Metal、K3s 清单）见 [SETUP.md](../../guides/SETUP.md)；macOS 原生路径见 [SETUP_MACOS.md](../../guides/SETUP_MACOS.md)。

---

## 9. 数据流

一个聊天请求按下面的顺序经过端点。

```mermaid
sequenceDiagram
    participant C as Client
    participant E as atlas-endpoint :8090
    participant L as llama-server :8080

    C->>E: POST /v1/chat/completions (Bearer key)
    Note over E: Check the client key (else 401)
    Note over E: Find the session, take an engine slot
    E->>L: Request (old tool results masked)
    L-->>E: Reply with tool calls
    Note over E: Form checks of the tool calls
    E-->>C: Reply (stream or JSON)
    Note over E: Save the turn in the session store
    Note over C: The client runs the tools
```

1. 客户端带着客户端密钥发送 `POST /v1/chat/completions`。密钥错误时，端点返回 401。
2. 不带工具的请求（摘要请求除外）不经会话，直接发给引擎。
3. 带工具的请求是 agent 轮次。端点找到会话，并选择一个引擎槽位。
4. 遮蔽把旧的工具结果缩短。端点把请求发给引擎。
5. 格式检查检查回复中的工具调用。`ATLAS_CANDIDATES=true` 时，端点还把代码写入与编辑发给 V3。
6. 端点把回复返回给客户端，并把该轮次保存到会话存储。
7. 客户端运行工具，并在下一个请求中发送结果。

3.x 版的数据流（agent 循环与 sandbox）在 4.0 版中不存在。
