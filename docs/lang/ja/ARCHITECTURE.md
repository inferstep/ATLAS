<!-- source: docs/reference/ARCHITECTURE.md synced-through: 466a1142e05780965df4e27c30fd389eb9fa701c -->
> **[English](../../reference/ARCHITECTURE.md)** | **[简体中文](../zh-CN/ARCHITECTURE.md)** | **日本語** | **[한국어](../ko/ARCHITECTURE.md)**

# ATLAS アーキテクチャ

ATLAS のシステムアーキテクチャ。二層構成です。外側のエンドポイント（atlas-endpoint）は、コーディングクライアントとモデルの間で OpenAI Chat Completions インターフェースを提供します。内側の V3 パイプラインは、有効にしたときだけ、クライアントのテストが失敗した後にコードの変更を修復します。

---

## 1. システム概要

```mermaid
graph LR
    User["User"] --> Client["coding client"]
    Client --> Endpoint["atlas-endpoint\n:8090"]

    subgraph outer["Outer Layer"]
        Endpoint --> LLM["llama-server\n:8080"]
        Endpoint -->|"only ATLAS_EVIDENCE_CHAIN=true"| V3Service["v3-service\n:8070"]
    end

    subgraph inner["Inner Layer"]
        V3Service --> LLM
    end

    style User fill:#333,color:#fff
    style Client fill:#1a3a5c,color:#fff
    style Endpoint fill:#1a3a5c,color:#fff
    style LLM fill:#5c1a1a,color:#fff
    style V3Service fill:#2d5016,color:#fff
```

各サービスは Docker Compose 経由（推奨）でコンテナとして、またはベアメタル上のローカルプロセスとして動作します。GPU を使うのは llama-server だけです。それ以外はすべて CPU 上で動きます。

ターミナルインターフェース **atlas-tui**（Bubbletea）は、エンドポイント用の任意のデバッグツールです。エンドポイントの `/events` を読み、ステージとイベントを表示します。`/chat` でテストメッセージを 1 件送信できます（[CLI.md § Send a test message in the terminal interface](../../reference/CLI.md#send-a-test-message-in-the-terminal-interface)）。手動でビルドして起動します（[CLI.md § The terminal interface](../../reference/CLI.md#the-terminal-interface)）。

クライアントは `/v1/chat/completions`（OpenAI Chat Completions の形式）を使います（§3 を参照）。この契約は [API.md](../../reference/API.md) に記載されています。

### 1.1 対応アクセラレータ

llama-server は GPU を使用する唯一のサービスです。それ以外のすべての ATLAS サービスは CPU 上で動作します（atlas-endpoint は Go、v3-service は Python）。これによりマルチバックエンドの対応面が小さく保たれます — 新しいアクセラレータを追加するには、新しい Dockerfile + エントリーポイントの環境変数分岐が必要なだけで、パイプラインへの変更は不要です。

| バックエンド | ステータス (V3.1.x) | イメージ / ビルドパス | Compose オーバーライド | 検証済みカード |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | サポート対象 (Supported)（V3.1.0 以降） | `services/inference/Dockerfile.v31` → `atlas-llama` | (デフォルト) | RTX 5060 Ti 16GB（標準構成）。公開イメージは Blackwell（compute capability 12.0/12.1）のみを対象にコンパイルされており、それより前の世代はローカル再ビルドが必要 — [SETUP.md](../../guides/SETUP.md) を参照 |
| **ROCm / HIP** (AMD) | コミュニティ検証済み (Community-tested)（V3.1.1 以降） | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm`、ホスト上でビルド（`pull_policy: build`; GHCR イメージなし） | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX（コミュニティによるスモークテスト、GH #26） |
| **Metal** (Apple Silicon) | サポート対象 ([#32](https://github.com/inferstep/ATLAS/issues/32)) | ハイブリッド: ネイティブ llama-server (Metal) + 残りは Docker（macOS は GPU をコンテナにパススルーできないため） | `deploy/compose/docker-compose.macos.yml` | M シリーズ; 16 GB 以下では Q4_K_M、24 GB 以上のユニファイドメモリでは Q6_K |
| **Vulkan**（クロスベンダーフォールバック） | プレビュー (Preview) | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe の CPU 起動パス（スモークテスト済み）。実 GPU での検証はまだなし |
| **SYCL** (Intel Arc) | ロードマップ (Roadmap) — Intel Arc は現在 `vulkan` を使用 | 未定 | 未定 | — |

**バックエンドの選択は実行時ではなくインストール時に行われます。** `atlas init` は `tier.detect_gpu()`（`atlas/commands/tier.py` を参照）を実行し、検出されたすべてのベンダーの中から VRAM が最大の GPU を選び（`ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX` でオーバーライド可能）、`.env` に `ATLAS_BACKEND={cuda|rocm|metal|vulkan}` を書き込みます。パッケージ済みのネイティブバックエンドが存在する場合、検出はそれに解決されます: NVIDIA には CUDA、x86_64 上の AMD には ROCm、macOS にはハイブリッド Metal パス。ホスト向けのネイティブバックエンドがパッケージされていない場合（Intel Arc、arm64 上の AMD、未認識のベンダー）、ウィザードは Vulkan ユニバーサルフォールバックを提案します（デフォルトは yes）: 1 つのイメージで AMD、Intel、Adreno、MoltenVK、lavapipe CPU ラスタライザをカバーし、性能はチューニング済みのネイティブバックエンドよりおおよそ 20〜40% 低くなります。起動しない `.env` を書き込む代わりに拒否するのは、使えるものが何も存在しない場合だけです。各バックエンドにはそれぞれ事前ビルド済みのイメージがあります。ユーザーがすべてのバックエンドのライブラリを同梱した肥大化したイメージを実行することはありません。

**ベンダー非依存な要素**（すべてのバックエンドで動作）: 文法制約付き JSON、ASA 制御ベクトル（バックエンドを問わず llama.cpp の `control_vector_load` でロードされる）、KV キャッシュ量子化、エンドポイント、V3 パイプライン。

**バックエンドごとに異なる要素:**
- **Flash attention。** CUDA + ROCm: 完全サポート。Metal: 限定的（llama.cpp の Metal バックエンドは一部のヘッドサイズで flash-attn をサポート。未対応の場合はデフォルトでオフ）。Vulkan: ドライバ依存。
- **ピン留めホストメモリ。** `GGML_CUDA_NO_PINNED` は CUDA + ROCm に適用されます（HIP は GGML 互換レイヤーで CUDA のパスをミラーします）。Metal/Vulkan は CUDA/HIP のピン留めパスを使いません。
- **マルチ GPU + テンソル並列。** V1 はすべてのバックエンドでシングル GPU のみをサポートします。マルチ GPU は GH #34 で、特定のベンダーに紐づいてはいません。
- **Apple ユニファイドメモリ。** macOS は GPU とシステムメモリを共有します。「VRAM」の計算は実際には「合計 16 GB から OS + アプリを引いたもの」です。§7 を参照してください。

K3s デプロイパス（`scripts/install/install.sh`、`deploy/k3s/` 内のマニフェスト）は V3.1.1 時点では CUDA 専用です。
Kubernetes で ROCm をサポートするには、`/dev/kfd` と `/dev/dri` の `hostPath` マウントが必要です。
`deploy/compose/docker-compose.rocm.yml` と同様に、`render` と `video` グループへの所属も必要です。

---

## 2. サービス

| サービス | ポート | 言語 | 役割 |
|---------|------|----------|---------|
| **llama-server** | 8080 | C++ (llama.cpp) | LLM 推論（CUDA / ROCm / Metal / Vulkan; SYCL はロードマップ — §1.1 を参照）、文法制約付き JSON |
| **atlas-endpoint** | 8090 | Go | コーディングクライアントとエンジンの間の OpenAI Chat Completions インターフェース。`/v1/chat/completions`、`/v1/models`、`/events` はクライアントキーが必要です。`/health`、`/ready`、`/version` は不要です。§3 を参照。 |
| **atlas-tui** | (クライアント) | Go | リリース 4.0 のエンドポイント用の任意の Bubbletea デバッグツール。エンドポイントの `/events`、`/v1/models`、`/v1/chat/completions` のみを呼び出します。 |
| **v3-service** | 8070 | Python | V3 パイプラインの HTTP ラッパー（PR-CoT、Refinement など）。エンドポイントは `ATLAS_EVIDENCE_CHAIN=true` のときだけ呼び出します |

リリース 3.x は atlas-proxy（エージェントループ）と sandbox（コード実行環境）も実行していました。リリース 4.0 はこれらを削除します。

---

## 3. atlas-endpoint（外側のレイヤー）

atlas-endpoint は、コーディングクライアントとエンジン（llama-server）の間のサーバーです。OpenAI Chat Completions インターフェースを提供します。クライアントがツールと作業フォルダーを持ちます。エンドポイントはツールを実行せず、コードも実行しません。モデルの応答はツールコールを含めてクライアントに戻り、クライアントがツールを実行します。

プログラムは `services/proxy/cmd/atlas-endpoint/main.go`、コードは `services/proxy/internal/endpoint/` にあります。Docker Compose では、イメージ `atlas-proxy` がコマンド `atlas-endpoint` を実行します。インターフェースの契約は [API.md](../../reference/API.md) に、リリース 4.0 の設計は [リリース 4.0 のアーキテクチャ](../../architecture/README.md) にあります。

| ルート | クライアントキー | 役割 |
|---|---|---|
| `POST /v1/chat/completions` | 必要 | チャットリクエストをエンジンに送り、応答を返します。 |
| `GET /v1/models` | 必要 | エンジンのモデルを返します。 |
| `GET /events` | 必要 | ステージのイベントをストリームで送ります。atlas-tui がこれを読みます。 |
| `GET /health` | 不要 | `{"status":"ok","session_store":"ok"}` を返します。ストアに書き込めないときは `{"status":"degraded","session_store":"store_off"}` を返します。 |
| `GET /ready` | 不要 | エンジンのヘルスチェックが 200 を返すとき 200、それ以外は 503 を返します。 |
| `GET /version` | 不要 | イベント形式のバージョン（`format_version`）を返します。 |

**クライアントキー。** キーが必要なルートは `Authorization: Bearer <key>` を確認します。エンドポイントは、キーが必要なリクエストごとにキーファイルを読みます。キーファイルがない、空、またはサービストークンと同じ値のとき、これらのルートは 401 を返します。`atlas key` はキーを表示し、`atlas key --new` は新しいキーを作ります。

**セッションストア。** エンドポイントは、ツール付きの各リクエスト（エージェントのターン）をセッションストアに保存します。Docker Compose では、ストアはボリューム `endpoint-data` にあります。

**仕組み**

| 仕組み | 状態 | 内容 |
|---|---|---|
| ツールコールのフォームチェック | オン | ツールコールの形式を確認します。失敗すると、最大 2 回まで内部で修復します。 |
| マスキング | オン | 古いツール結果の本文を 1 行に置き換えてから、エンジンに送ります。クライアントとセッションストアは完全な履歴を保ちます。 |
| エージェントスロット | オン | エンジンに 2 つ目のスロットがあるとき、エージェントのターンにエンジンスロットを指定します。 |
| セッションスロット | オン | 各セッションに専用のエンジンスロットを与えます。セッションはプロンプトキャッシュを再利用できます。 |
| ループチェック | オフ | 繰り返しの出力と繰り返しのツールコールを止めます。 |
| V3 修復 | オフ（`ATLAS_EVIDENCE_CHAIN=true` でオン） | クライアントのテストが失敗した後、チェックに合格した応答のコード書き込みと編集を V3 サービスに送ります。§4 を参照してください。 |

**設定**

| 変数 | 既定値 | 内容 |
|---|---|---|
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` | エンジンの URL |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` | エンジン用のサービストークン。ファイルがないとき、エンジンはキーを必要としません。 |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | クライアントキーのファイル |
| `ATLAS_PARALLEL_SLOTS` | `1`（Docker Compose は `2` を渡します） | エンジンのスロット数 |
| `ATLAS_PROXY_HOST` / `ATLAS_PROXY_PORT` | `127.0.0.1` / `8090` | 待ち受けるアドレスとポート |
| `ATLAS_EVIDENCE_CHAIN` | `false` | 研究用の設定で、日常の使用には向きません。V3 修復のスイッチ |
| `ATLAS_V3_URL` | `http://localhost:8070` | V3 サービスの URL |
| `ATLAS_V3_MODEL_CALLS` / `ATLAS_V3_REPAIRS` | `40` / `2` | 1 つのチャットリクエストで V3 が使える量の上限 |

リリース 3.x では、ここで atlas-proxy がエージェントループを実行していました。リリース 4.0 はそれを削除します。

---

## 4. V3 パイプライン（内側のレイヤー）

エンドポイントは、`ATLAS_EVIDENCE_CHAIN=true` のときだけ V3 を呼び出します（既定はオフ）。このとき、エンドポイントは、クライアントのテストが失敗した後、チェックに合格した応答のコード書き込みと編集のうち、ティア 2 以上のファイルを V3 に送ります。エンドポイントからのリクエストでは、V3 はコードを実行せず、構文チェックだけを行います。エンドポイントのリクエストは PR-CoT または Refinement から始まります。リリース 4.0 に候補ステップはありません（[ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)）。エンドポイントは PR-CoT より前の段階を開始しません。サービスにはそのコードがまだあるため、以下ではその段階も説明します。

### パイプラインのフロー

パイプラインのフローは [ARCHITECTURE.md § Pipeline Flow](../../reference/ARCHITECTURE.md#pipeline-flow) を参照してください。

### フェーズの詳細

**フェーズ0: Probe** は段階的な予算リトライ（light → standard → nothink）で単一のベースライン候補を生成します。

プローブの確認、呼び出し元のファイル、候補の割り当ては [ARCHITECTURE.md § Phase Details](../../reference/ARCHITECTURE.md#phase-details) を参照してください。

**フェーズ1: 制約駆動の生成**

**V3 に送られたリクエストでは、V3 は常に実行されます。** プランニングと候補生成は、ルーティングルールがそれらへ送るすべてのリクエストで走ります: ティア2以上のファイル、設定された V3 サービス、そしてちょうど失敗を見たばかりのファイルを反復していないセッション。どのリクエストフィールドも両者をオフにできません。`bypass_v3`、`v3_mode`、`feasibility_mode` は削除されており、V3 オフ・プランナーのみ・`enforce` を要求するリクエストは 400 となり、別のシステムの下で静かに走ることは決してありません。V3 なしの計測にはリサーチビルドが必要です。

- **PlanSearch** は、異なる制約セットを抽出することで構造的に異なる実装プランを生成します — プローブが既に埋めなかった割り当て済み候補スロットごとに1つ（k-1）。そのプラン構築とコード生成のステップはワーカースレッドにファンアウトします（`services/v3-service/stages/plan_search.py` の `_fan_out`）。これにより、リクエストスレッドから推論をディスパッチする唯一の V3 ステージとなっています。ワーカーは親から ContextVar もローカルも継承しないため、リクエストスコープの状態は、キャンセルスコープと同じ運び屋であるリクエストスコープの `LLMAdapter` 経由で届きます。各推論呼び出しの身元が存在するのはそこです（`LLMAdapter.request_identity`）。ヘッダーリゾルバは ContextVar フォールバックを取りません — ワーカー内ではフォールバックが「リクエストなし」と読まれ、帰属を黙って剥ぎ取るためです。モデルにまったく到達できない PlanSearch 呼び出しは、短い候補リストを返すのではなく `PlanSearchInfrastructureError` を送出します: DivSampling が下位のスロットを埋め直すためであり、そうでなければ空のバッチと拒否されたバッチは下流で区別がつかなくなるためです。
- **DivSampling** は摂動の多様性を適用します: 4つのロール（competitive_programmer、systems_engineer、mathematician、pragmatist）+ 4つの指示（step_by_step、edge_case_first、complexity_aware、constraint_driven）+ 4つのスタイル（functional、pythonic、optimize_iteratively、structured）
- **Budget Forcing** は思考トークンの割り当てを制御します:

| ティア | 思考トークン |
|------|----------------|
| nothink | 0（テンプレートレベルの思考は無効） |
| light | 1,024 |
| standard | 2,048 |
| hard | 4,096 |
| extreme | 8,192 |

各ティアは、システムプロンプト（direct 対 think-step-by-step）と最大トークン予算に対応付けられます。

**フェーズ2: 検証と選択**

フェーズ2 の確認、拒否権、選択は [ARCHITECTURE.md § Phase Details](../../reference/ARCHITECTURE.md#phase-details) を参照してください。

**フェーズ3: 修復**（0/K 合格、または合格者が全て拒否された場合） — 2つの戦略を早期離脱付きで順次実行:

- **失敗分析**: 失敗を分類する（wrong_algorithm、implementation_bug、edge_case_miss、time_limit、format_error、partial_correct）
- **PR-CoT**: 4つの視点（logical_consistency、information_completeness、biases、alternative_solutions）×（分析 + 修復）= 約8回の LLM 呼び出し、最大3ラウンド
- **Refinement Loop**: 失敗分析 → 制約のリファイン → コード生成 → テスト → 学習。2反復、120秒予算、各約5回以上の LLM 呼び出し。予算ゲート付き: オーケストレータは、残りの実時間（ライブでは `ATLAS_V3_TIMEOUT` の上限、ベンチではループ自身の 120s 予算）が1回の反復（観測された呼び出しごとのレイテンシで約3回の逐次 LLM 呼び出し）を賄える場合にのみループに入ります — さもなければ `refinement_skip` を発行してフォールバックへ直行します

### モジュールマップ

`services/v3-service/stages/` 内の10個の Python モジュールがパイプラインステージです。`services/v3-service/pipeline.py` はそのすべてをオーケストレーションします（9個は直接、`constraint_refinement` はリファインメントループ経由）:

```mermaid
graph LR
    Main["pipeline.py"] --> CG["Allocation record"]
    Main --> PS["PlanSearch 1A"]
    Main --> DS["DivSampling 1B"]
    Main --> BF["BudgetForcing 1C"]
    Main --> CS["CandidateSelection"]
    Main --> FA["FailureAnalysis 3A"]
    Main --> PRCOT["PR-CoT 3C"]
    Main --> RL["RefinementLoop 3E"]
    Main --> LLM["LLMClient"]

    RL --> FA
    RL --> CR["ConstraintRefiner 3B"]

    style Main fill:#333,color:#fff
    style CG fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
    style CS fill:#2d5016,color:#fff
    style FA fill:#5c3a1a,color:#fff
    style CR fill:#5c3a1a,color:#fff
    style PRCOT fill:#5c3a1a,color:#fff
    style RL fill:#5c3a1a,color:#fff
    style LLM fill:#333,color:#fff
```

凡例: 青 = フェーズ1（生成）、緑 = フェーズ2（選択）、茶 = フェーズ3（修復）、グレー = ユーティリティ。サービス自体は `main.py`（HTTP ハンドラ）→ `pipeline.py`（オーケストレータ）→ `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` というフラットな兄弟モジュール構成です。

---

## 5. スコアリングサービス（削除済み）

リリース 3.x はスコアリングサービスを実行していました。リリース 4.0 はそれを削除しました。詳細は [ARCHITECTURE.md § 5. Scoring service (removed)](../../reference/ARCHITECTURE.md#5-scoring-service-removed) を参照してください。

---

## 6. サンドボックス

リリース 3.x はサンドボックス（コード実行環境）のサービスを実行していました。リリース 4.0 はサンドボックスを実行しません。エンドポイントからの V3 リクエストは構文チェックだけを使い、コードを実行しません。コマンドは、クライアントがユーザーのマシンで実行します。

---

## 7. VRAM 予算の例

9B Q6 モデルと 32K コンテキストを使った、計測済みの RTX 5060 Ti 16GB デプロイの一例:

| コンポーネント | VRAM |
|-----------|------|
| Qwen3.5-9B-Q6_K モデル重み | 約 6.9 GB |
| KV キャッシュ（32K コンテキスト） | 約 1.3 GB |
| **llama-server 合計** | **約 8.2 GB** |
| v3-service | 0（CPU 専用） |
| atlas-endpoint | 0（Go。メモリ上限 256 MiB、`ATLAS_PROXY_MEM`） |
| **空き VRAM** | **約 7.8 GB** |

llama-server 以外のすべての計算は CPU 上で動作します。GPU は LLM 推論に専ら使われます。

### 7.1 バックエンドごとの VRAM 予算

上記の 8.2 GB / 空き 7.8 GB の分割は一例であり、ATLAS のモデルデフォルトではありません。実際の使用量は、`atlas init` が選択したモデル、量子化、コンテキスト、並列スロットの設定に従います。他のバックエンドは構造的に異なります:

| バックエンド | 報告される「VRAM」 | 負荷時の現実的な予算 | 備考 |
|---|---|---|---|
| **CUDA**（専用 VRAM） | ハードウェアスペック（標準構成の 5060 Ti では 16 GB） | スペックの約95%（ドライバが約 500 MB を予約） | 上の表の数値がそのまま適用される。 |
| **ROCm**（専用 VRAM） | ハードウェアスペック | スペックの約90〜95%（HIP ランタイムは CUDA よりわずかに重い） | RX 7900 XTX（24 GB）→ 14B Q5 + 32K コンテキストを2並列スロットで余裕をもって実行。 |
| **Metal**（Apple ユニファイド） | システム RAM 合計 | システム RAM の**約70%** | OS + ブラウザ + IDE が約30%を消費する。16 GB の MBP は*現実的に* 11 GB の予算 — macOS 自身の GPU ワーキングセットが同じメモリに載ることを考えると、Qwen3.5-9B Q6_K（§7 より、重み約 6.9 GB + 32K で KV 約 1.3 GB）にはほとんど余裕がない。16 GB 以下では Q4_K_M（5 GB）を使う; Q6_K は 24 GB 以上のユニファイドメモリが必要。 |
| **Vulkan**（クロスベンダー） | ハードウェアスペック | 計測済みのデプロイはまだなし（プレビュー — lavapipe の CPU パスでのみ検証） | 同じカード上でも、チューニング済みのネイティブバックエンドより約 20〜40% 低い性能を想定。 |
| **SYCL**（Intel Arc） | ハードウェアスペック | ロードマップ — Intel Arc は現在 Vulkan を使用 | A770（16 GB）ターゲットは NVIDIA 16 GB と保守的に同等。 |

---

## 8. デプロイ

Docker Compose のサービス依存グラフ:

```mermaid
graph LR
    LLM["llama-server"] -->|"healthy"| AE["atlas-endpoint"]
    LLM -->|"healthy"| V3["v3-service"]

    style LLM fill:#5c1a1a,color:#fff
    style V3 fill:#2d5016,color:#fff
    style AE fill:#1a3a5c,color:#fff
```

`llama-server` は単独で起動します。`atlas-endpoint` と `v3-service` は、`llama-server` が healthy になるのを待ちます。同じ `services/inference/entrypoint-v3.1.sh` が Docker Compose、ベアメタル、K3s を駆動するため、コンテキストサイズ、KV キャッシュ量子化、flash attention、mlock は環境変数で制御され、挙動はこれらのモード間で同一です。macOS ハイブリッドパスは `scripts/install/atlas-llama-macos.sh` 経由でネイティブ llama-server を起動し、このスクリプトはエントリーポイントのフラグをミラーします。

インストールとモード別の立ち上げ手順（NVIDIA / ROCm オーバーライド、ベアメタル、macOS ハイブリッド Metal、K3s マニフェスト）は [SETUP.md](./SETUP.md) に、macOS ネイティブパスは [SETUP_MACOS.md](../../guides/SETUP_MACOS.md) にあります。

---

## 9. データフロー

1 つのチャットリクエストは、エンドポイントを次のように通ります。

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

1. クライアントは、クライアントキー付きで `POST /v1/chat/completions` を送ります。キーが違うと、エンドポイントは 401 を返します。
2. ツールのないリクエスト（要約リクエストを除く）は、セッションなしでエンジンに送られます。
3. ツール付きのリクエストはエージェントのターンです。エンドポイントはセッションを特定し、エンジンスロットを選びます。
4. マスキングが古いツール結果を短くします。エンドポイントはリクエストをエンジンに送ります。
5. フォームチェックが、応答のツールコールを確認します。`ATLAS_EVIDENCE_CHAIN=true` のとき、エンドポイントは、クライアントのテストが失敗した後、コードの書き込みと編集を V3 にも送ります。
6. エンドポイントは応答をクライアントに返し、ターンをセッションストアに保存します。
7. クライアントはツールを実行し、結果を次のリクエストで送ります。

リリース 3.x のデータフロー（エージェントループとサンドボックス）は、リリース 4.0 にはありません。
