<!-- source: docs/reference/ARCHITECTURE.md synced-through: 466a1142e05780965df4e27c30fd389eb9fa701c -->
> **[English](../../reference/ARCHITECTURE.md)** | **[简体中文](../zh-CN/ARCHITECTURE.md)** | **日本語** | **[한국어](../ko/ARCHITECTURE.md)**

# ATLAS アーキテクチャ

ATLAS のシステムアーキテクチャ。二層構成です。外側のエンドポイント（atlas-endpoint）は、コーディングクライアントとモデルの間で OpenAI Chat Completions インターフェースを提供します。内側の V3 パイプラインは、有効にしたときだけ、多様なコード候補を生成して選択します。

---

## 1. システム概要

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

各サービスは Docker Compose 経由（推奨）でコンテナとして、またはベアメタル上のローカルプロセスとして動作します。GPU を使うのは llama-server だけです。それ以外はすべて CPU 上で動きます。

ターミナルインターフェース **atlas-tui**（Bubbletea）は、エンドポイント用の任意のデバッグツールです。エンドポイントの `/events` を読み、ステージとイベントを表示します。`/chat` でテストメッセージを 1 件送信できます（[CLI.md § Send a test message in the terminal interface](../../reference/CLI.md#send-a-test-message-in-the-terminal-interface)）。手動でビルドして起動します（[CLI.md § The terminal interface](../../reference/CLI.md#the-terminal-interface)）。

クライアントは `/v1/chat/completions`（OpenAI Chat Completions の形式）を使います（§3 を参照）。この契約は [API.md](../../reference/API.md) に記載されています。

### 1.1 対応アクセラレータ

llama-server は GPU を使用する唯一のサービスです。それ以外のすべての ATLAS サービスは CPU 上で動作します（atlas-endpoint は Go、v3-service と geometric-lens は Python）。これによりマルチバックエンドの対応面が小さく保たれます — 新しいアクセラレータを追加するには、新しい Dockerfile + エントリーポイントの環境変数分岐が必要なだけで、パイプラインへの変更は不要です。

| バックエンド | ステータス (V3.1.x) | イメージ / ビルドパス | Compose オーバーライド | 検証済みカード |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | サポート対象 (Supported)（V3.1.0 以降） | `services/inference/Dockerfile.v31` → `atlas-llama` | (デフォルト) | RTX 5060 Ti 16GB（標準構成）。公開イメージは Blackwell（compute capability 12.0/12.1）のみを対象にコンパイルされており、それより前の世代はローカル再ビルドが必要 — [SETUP.md](../../guides/SETUP.md) を参照 |
| **ROCm / HIP** (AMD) | コミュニティ検証済み (Community-tested)（V3.1.1 以降） | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm`、ホスト上でビルド（`pull_policy: build`; GHCR イメージなし） | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX（コミュニティによるスモークテスト、GH #26） |
| **Metal** (Apple Silicon) | サポート対象 ([#32](https://github.com/inferstep/ATLAS/issues/32)) | ハイブリッド: ネイティブ llama-server (Metal) + 残りは Docker（macOS は GPU をコンテナにパススルーできないため） | `deploy/compose/docker-compose.macos.yml` | M シリーズ; 16 GB 以下では Q4_K_M、24 GB 以上のユニファイドメモリでは Q6_K |
| **Vulkan**（クロスベンダーフォールバック） | プレビュー (Preview) | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe の CPU 起動パス（スモークテスト済み）。実 GPU での検証はまだなし |
| **SYCL** (Intel Arc) | ロードマップ (Roadmap) — Intel Arc は現在 `vulkan` を使用 | 未定 | 未定 | — |

**バックエンドの選択は実行時ではなくインストール時に行われます。** `atlas init` は `tier.detect_gpu()`（`atlas/commands/tier.py` を参照）を実行し、検出されたすべてのベンダーの中から VRAM が最大の GPU を選び（`ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX` でオーバーライド可能）、`.env` に `ATLAS_BACKEND={cuda|rocm|metal|vulkan}` を書き込みます。パッケージ済みのネイティブバックエンドが存在する場合、検出はそれに解決されます: NVIDIA には CUDA、x86_64 上の AMD には ROCm、macOS にはハイブリッド Metal パス。ホスト向けのネイティブバックエンドがパッケージされていない場合（Intel Arc、arm64 上の AMD、未認識のベンダー）、ウィザードは Vulkan ユニバーサルフォールバックを提案します（デフォルトは yes）: 1 つのイメージで AMD、Intel、Adreno、MoltenVK、lavapipe CPU ラスタライザをカバーし、性能はチューニング済みのネイティブバックエンドよりおおよそ 20〜40% 低くなります。起動しない `.env` を書き込む代わりに拒否するのは、使えるものが何も存在しない場合だけです。各バックエンドにはそれぞれ事前ビルド済みのイメージがあります。ユーザーがすべてのバックエンドのライブラリを同梱した肥大化したイメージを実行することはありません。

**持ち込みモデルの対応面 (V3.1.1)。** `atlas lens check` は、稼働中の llama-server に対する安価な事前チェックで、ロード済みモデルが Lens 互換かどうかを報告します。`atlas lens build --samples <path>` は `services/geometric-lens/geometric_lens/training.py` をラップし、モデルのネイティブ埋め込み次元で新しい C(x)（`cost_field.pt`）**と** G(x)（XGBoost）のアーティファクトをトレーニングします。この2つを組み合わせることで、ユーザーは Lens コードをフォークすることなくデフォルト以外の GGUF を差し込めます — C(x) コンストラクタは任意の `input_dim` を受け付けるため、モデルごとに変わるのはトレーニング済み重みだけです。ユーザー向けのフローは [CLI.md § atlas lens](../../reference/CLI.md#atlas-lens) を参照してください。`atlas lens publish`（または統合コマンドの `atlas publish`）がアーティファクトを HuggingFace にアップロードし、そのハッシュを固定するレジストリ PR を開きます。

**ベンダー非依存な要素**（すべてのバックエンドで動作）: 文法制約付き JSON、セルフ埋め込み（`/embedding`）、レイヤーごとの隠れ状態、ASA 制御ベクトル（バックエンドを問わず llama.cpp の `control_vector_load` でロードされる）、KV キャッシュ量子化、エンドポイント、V3 パイプライン、Geometric Lens。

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
| **llama-server** | 8080 | C++ (llama.cpp) | LLM 推論（CUDA / ROCm / Metal / Vulkan; SYCL はロードマップ — §1.1 を参照）、文法制約付き JSON、セルフ埋め込み、レイヤーごとの残差隠れ状態 |
| **atlas-endpoint** | 8090 | Go | コーディングクライアントとエンジンの間の OpenAI Chat Completions インターフェース。`/v1/chat/completions`、`/v1/models`、`/events` はクライアントキーが必要です。`/health`、`/ready`、`/version` は不要です。§3 を参照。 |
| **atlas-tui** | (クライアント) | Go | リリース 4.0 のエンドポイント用の任意の Bubbletea デバッグツール。エンドポイントの `/events`、`/v1/models`、`/v1/chat/completions` のみを呼び出します。 |
| **v3-service** | 8070 | Python | V3 パイプラインの HTTP ラッパー（PlanSearch、DivSampling、PR-CoT など）。エンドポイントは `ATLAS_CANDIDATES=true` のときだけ呼び出します |
| **geometric-lens** | 8099 | Python (FastAPI) | 内部 `/internal/*` スコアリングサービス: C(x) エネルギースコアリング、G(x) XGBoost 品質予測、ステップごとのスコアリング。任意: プロファイル `lens` で起動します |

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
| V3 候補 | オフ（`ATLAS_CANDIDATES=true` でオン） | チェックに合格した応答のコード書き込みと編集を V3 サービスに送ります。§4 を参照してください。 |

**設定**

| 変数 | 既定値 | 内容 |
|---|---|---|
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` | エンジンの URL |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` | エンジン用のサービストークン。ファイルがないとき、エンジンはキーを必要としません。 |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | クライアントキーのファイル |
| `ATLAS_PARALLEL_SLOTS` | `1`（Docker Compose は `2` を渡します） | エンジンのスロット数 |
| `ATLAS_PROXY_HOST` / `ATLAS_PROXY_PORT` | `127.0.0.1` / `8090` | 待ち受けるアドレスとポート |
| `ATLAS_CANDIDATES` | `false` | V3 候補のスイッチ |
| `ATLAS_V3_URL` | `http://localhost:8070` | V3 サービスの URL |
| `ATLAS_V3_MODEL_CALLS` / `ATLAS_V3_CANDIDATES` / `ATLAS_V3_REPAIRS` | `40` / `6` / `2` | 1 つのチャットリクエストで V3 が使える量の上限 |

リリース 3.x では、ここで atlas-proxy がエージェントループを実行していました。リリース 4.0 はそれを削除します。

---

## 4. V3 パイプライン（内側のレイヤー）

エンドポイントは、`ATLAS_CANDIDATES=true` のときだけ V3 を呼び出します（既定はオフ）。このとき、エンドポイントは、チェックに合格した応答のコード書き込みと編集のうち、ティア 2 以上のファイルを V3 に送ります。エンドポイントからのリクエストでは、V3 はコードを実行せず、構文チェックだけを行います。以下で説明するサンドボックスのステップは、リリース 3.x のものです。パイプラインには4つのフェーズがあり、各段階で早期離脱できます。

### パイプラインのフロー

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

凡例: 青 = 生成、緑 = 検証/選択、茶 = 修復。

### フェーズの詳細

**フェーズ0: Probe** は段階的な予算リトライ（light → standard → nothink）で単一のベースライン候補を生成します。選択中のモデルの C(x)/G(x) アーティファクトでスコア化され、サンドボックスでテストされます。合格しその証拠記録が閉じれば、パイプラインは早期離脱します。そうでなければ生成が続きます。

**インカムベント**（#259）。リリース 3.x のプロキシの書き込み・編集ルートは、常に呼び出し元自身のファイルを `baseline_code` として送ります。その正確なバイトも候補です:
- 生成された候補と同じサンドボックス検証、契約記録、拒否権、そしてレンズスコアを受けます。プールインデックス -1 で生成候補とともにランクされ、生成スロットを消費しません。自身の記録が閉じれば、即座に返されます。
- 生成候補がそれに取って代われるのは、同じチェックに合格してより高い順位を得る場合のみです。候補はファイルの役割も維持しなければなりません: すべてのトップレベルの def・class・代入名、および他のプロジェクトファイルからインポートされるすべての名前です。
- 空白のみが異なるコピーが、インカムベントに取って代わることは決してありません。

インカムベントが維持されるとき `phase_solved` は `incumbent` となり、リリース 3.x のプロキシはモデル自身のバイトを書き込みます。

**候補割り当て: CxGx ゲート**（`phase2` / `phase2_allocated` として送出）が、失敗したプローブに何個の候補を与えるかを決めます。プローブの C(x)+G(x) 合成スコア（埋め込み抽出1回、両モデルを使用）が2段階のルールを駆動します: キャリブレーション済みの C(x) 正規化エネルギーが、Budget Forcing と同じ梯子の上でベースティアを選び、G(x) の品質スコアがモデルのキャリブレーション済み severe 境界を下回るときにそのティアを +1、大きく下回る（その 0.75 倍）ときに +2 だけ引き上げます — プローブが C(x) には安く見えるのに G(x) には誤りに見えるケースです。ティアが k を決め（`nothink` 1、`standard` 3、`hard` 5、`extreme` 8）、そこに **k >= 3 のハードなフロア**が掛かります。したがってゲートは、以前ピン留めされていた k=3 に候補を追加することしかできず、減らすことはできません。最悪ケースが従来の挙動になります。どちらの信号もこのモデルのキャリブレーションファイル（`cx_normalization.json`、`gx_thresholds.json`）を必要とします: 未キャリブレーションのレンズ、またはレンズが拒否するプローブ（埋め込みバッチに対して長すぎる、空）は `standard` でちょうど k=3 を割り当てるため、未キャリブレーションのバンドルは、そのモデルにとって意味を持たない尺度でルーティングされるのではなく、従来どおりのパイプラインを走らせます。レンズがまったくスコアリングできない場合は、代わりに実行を停止します（[ADR 0011](../../adr/0011-the-lens-is-required.md)）。

このフロアが、以前に削除された C(x) のみのアロケータとの違いです: あちらにはフロアがなく、プローブが*ちょうど失敗した*タスクに k=1 を渡してしまいました。レンズ駆動の割り当てが固定またはランダムなティア割り当てより優れているかは未測定です。以前の4アーム比較（ゲートあり、固定 k=3、同じティア構成をタスク間でシャッフル、k=8、各アーム n=175）はどちらの根拠にもなりません。この比較は Qwen3.5-9B 上で、このリポジトリにないパッチ済みランナーを使い、ライブのゲートでは適用できないエスカレーション時の思考を有効にし、G(x) ヘッドの学習に使った LiveCodeBench タスクで実行されたもので、そのサンプルサイズでは各アームの差はノイズの範囲内です。

ライブパスとの違い: リリース 3.x のプロキシの V3 ブリッジは `ATLAS_V3_TIMEOUT`（デフォルト 300s）でパイプライン呼び出しを打ち切ります。これはベンチには存在しなかった上限で、k=8 への無制限なエスカレーションは予算を生成に使い切り、時間内に出せたはずの k=3 の答えではなくタイムアウトのフォールバックを返すことになります。そのためライブのオーケストレータは、残りの実時間とそのタスクで観測された呼び出しごとのレイテンシを渡し、ゲートは予算内で実際に生成できる水準までティアを下げます — エスカレーションがフェーズ3を枯渇させないようリファインメント1回分を確保しつつ、フロアを下回ることはありません。ベンチランナーは予算を渡さず、測定されたとおりに割り当てます。実装は `services/v3-service/stages/cxgx_gate.py` で、両方のオーケストレータが共有します。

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

各ティアは、システムプロンプト（direct 対 think-step-by-step）と最大トークン予算に対応付けられます。ティア選択は、選択中のモデルのキャリブレーション済み C(x) エネルギーを使用します。キャリブレーションがない場合、ATLAS は別のモデルの定数を借りるのではなく、設定されたデフォルトの予算を使用します。

**フェーズ2: 検証と選択**

- **ビルド検証**: Python（`py_compile`）、TypeScript（`tsc --noEmit`）、JavaScript（`node --check`）、Go（`go build`）、Java（`javac`）、Kotlin（`kotlinc`）、Rust（サンドボックスの `/execute` パスでは `rustc`。`Cargo.toml` のあるプロジェクトは検出されて `cargo build`、`cargo check` はビルドコマンドの許可リスト経由でのみ受理される）、C/C++（`/execute` では `-Wall` 付きの完全な `gcc`/`g++` コンパイル。`-fsyntax-only` が適用されるのは `/syntax-check` ルートのみ）、Ruby（`ruby -c`、インタプリタ言語のためコンパイル段階なし）、PHP（`php -l`、同上）、Shell（`bash -n`）。Next.js、React、Flask、Django、Express にはフレームワーク別のオーバーライドあり。
- **`/syntax-check` の評決**: 構文のみ、一度に1ファイル。そのため、単独ファイルには見えない兄弟ファイルやパッケージへの参照はエラーではありません。Java はコンパイルせずにパースされます（`javac -XDshould-stop.ifNoError=PARSE`）。Kotlin と TypeScript は構文診断のみカウントします（kotlinc の `syntax error`、tsc の TS1xxx）。JavaScript は `.cjs` ファイルとしてチェックされ、モジュール構文でのみ失敗する場合は `.mjs` ファイルとしてチェックされるため、Node のモジュールタイプ検出が評決を下すことはできません。HTML はマークアップを含まなければならず、タグ・コメント・`<script>`・`<style>` の内部で終わってはなりません。リソース契約が停止した、または起動しなかったチェッカーは、`status: "not_run"` とその `outcome` を返し、決して `valid: true` を返しません。プロキシはそれを未実行として記録します。合格とも構文エラーともしません。
- **拒否権（Veto）**: サンドボックスを通過した候補でも、3つのチェックが却下し得ます — レンズ拒否権（ステップごとの `gx_min` がモデルのキャリブレーション済み severe しきい値を下回る場合: コードは実行できるが、生成パターンがスタブへ崩れている）、構造拒否権（tree-sitter が、ローカル定義・import・組み込み・プロジェクトシンボルのいずれにも解決しない直接識別子の呼び出しを検出した場合 — 発生待ちの `NameError`。Python ターゲットのみ: Python の文法は他の言語を寛容にパースし、HTML テンプレートの `Time (mins)` を呼び出しとして報告したことがあります）、そして呼び出しグラフ拒否権（同じ理由で Python ターゲットのみ: スコープ内に定義のないファイル横断の呼び出し）。拒否された候補は失敗として記録され（`passed=false`、`vetoed_by`、拒否理由をエラー出力として持つ）、他の失敗候補と同様にフェーズ3の修復プールに入ります。最終的なエネルギーのフォールバックがそれを返すことはありません。すべての候補が拒否され修復も失敗した場合、パイプラインはコードを返さず、呼び出し元が自身のベースラインで代替します
- **入力のみのコンセンサス（CodeT）**: 0/K 合格で生成済みスイートが存在する場合、候補は生成された*入力*上で実行され、何を出力したかの一致でクラスタリングされます — シグナルは独立に生成されたプログラム間の収束であり、モデルが推測した解答キーではありません。ハードルール: 候補は*すべての*プローブケースで実際の回答がある場合にのみクラスタリングに参加でき（クラッシュはクラスタリングが拒否する `CRASH` マーカーを出力し、空の出力は何ともクラスタリングせず、部分的な妥当性は一致材料になりません）、クラスタには少なくとも2つのメンバーが必要です — 自分自身と一致する1つのプログラムは証拠ではありません。

- **Lens 選択**（1件以上が合格）: C(x) エネルギーでソートし、最低が勝つ

**フェーズ3: 修復**（0/K 合格、または合格者が全て拒否された場合） — 2つの戦略を早期離脱付きで順次実行:

- **失敗分析**: 失敗を分類する（wrong_algorithm、implementation_bug、edge_case_miss、time_limit、format_error、partial_correct）
- **PR-CoT**: 4つの視点（logical_consistency、information_completeness、biases、alternative_solutions）×（分析 + 修復）= 約8回の LLM 呼び出し、最大3ラウンド
- **Refinement Loop**: 失敗分析 → 制約のリファイン → コード生成 → テスト → 学習。2反復、120秒予算、各約5回以上の LLM 呼び出し。コサイン距離フィルタリング（>= 0.15）が仮説の繰り返しを防ぐ。予算ゲート付き: オーケストレータは、残りの実時間（ライブでは `ATLAS_V3_TIMEOUT` の上限、ベンチではループ自身の 120s 予算）が1回の反復（観測された呼び出しごとのレイテンシで約3回の逐次 LLM 呼び出し）を賄える場合にのみループに入ります — さもなければ `refinement_skip` を発行してフォールバックへ直行します

### モジュールマップ

`services/v3-service/stages/` 内の12個の Python モジュールがパイプラインステージです。`services/v3-service/pipeline.py` はそのうち11個をオーケストレーションします（10個は直接、`constraint_refinement` はリファインメントループ経由）; `embedding_store` はオフラインのベンチランナー（`atlas/bench/v3_runner.py`）の下でのみ動作します。ベンチランナーはチェックアウトの `services/v3-service/` を自身のパスに載せるため、両方の呼び出し元が単一のステージ実装を共有します:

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

凡例: 青 = フェーズ1（生成）、緑 = フェーズ2（選択）、茶 = フェーズ3（修復）、グレー = ユーティリティ。`v3_runner.py` から供給されるモジュールはベンチランナー専用で、サービスはそれらを呼び出しません。サービス自体は `main.py`（HTTP ハンドラ）→ `pipeline.py`（オーケストレータ）→ `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` というフラットな兄弟モジュール構成です。

---

## 5. Geometric Lens

モデルの埋め込みの幾何構造を分析することで、コードを実行せずにその品質を評価するニューラルスコアリングシステム。完全に CPU 上で動作します。サービスの表面は内部専用（`/internal/*`）です: C(x)/G(x) のスコアリング（単発およびステップごと）。

#### なぜ「Geometric Lens」なのか?

Geometric Lens の背後にある核心的なアイデアは、シンプルな前提から来ています: モデルのスケーリングをやめ、支援インフラで包み始めること。Jose Crespo の[「Everyone's Wrong About AI Programming」](https://www.josecrespophd.org/p/everyones-wrong-about-ai-programming)は、現在の LLM が正しいコードパスと正しくないコードパスのコストが同じになるフラットな埋め込み空間で動作するため、AI 生成コードはエラーへと漂流すると論じています。解決策は、正しいコードが「下り坂」で正しくないコードが「上り坂」になるようなエネルギー地形をモデルの周りに構築することです。

Anthropic の [Manipulating Manifolds](https://transformer-circuits.pub/2025/linebreaks/index.html) 研究は、トランスフォーマーがすでに埋め込み空間に操作可能な幾何構造を作り出しているという証拠を提供しています — 原材料はすでにそこにあります。Bar らの [Geometric Unification of Generative AI](https://arxiv.org/html/2510.00666v1) は、データ多様体上の距離関数がどのように学習され、スコアリングに使えるかを定式化しています。

ATLAS はこれを2つの補完的なモデルで実装します。C(x) は、選択中のモデル自身の埋め込み上の学習されたエネルギー関数（`hidden_dim`→512→128→1 の MLP）です。各コード候補は llama-server によって埋め込まれ、C(x) はそれがその幾何のどこに位置するかをスコア化します。低いエネルギーは候補が既知の正しいコードとクラスタリングすることを意味します。高いエネルギーは既知の正しくないコードとクラスタリングすることを意味します。外部オラクルも実行も不要 — ただ選択中のモデルの表現の幾何だけです。

G(x) は品質予測器です — PCA で次元削減した埋め込み上の XGBoost 分類器で、候補が削減後の空間のどこに位置するかから合格/不合格を予測します。C(x) が「この候補はどれくらい良いか?」に答えるのに対し、G(x) は「この候補は合格しそうか?」に答えます。これが唯一の G(x) 実装です: 以前の計量テンソルによる定式化とその correctability エンドポイントは、XGBoost がデプロイされるパスになった時点で削除されました（幾何を意識したバリアントは git 履歴を参照）。

### スコアリングモデル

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


    style EE fill:#333,color:#fff
    style CX fill:#2d5016,color:#fff
    style GX fill:#2d5016,color:#fff
    style SVC fill:#333,color:#fff
    style TR fill:#1a3a5c,color:#fff
```

以下の数値は、公開済みの V3 研究に使われた凍結されたリファレンスアーティファクトを記述するものです。これらは出自の記録であり、ランタイムの次元やデフォルトではありません:

| モデル | リファレンスアーキテクチャ | トレーニングデータ | 性能 |
|-------|-------------|---------------|-------------|
| **C(x)** | 4096→512→128→1 MLP（SiLU, Softplus） | 597 個の LCB 埋め込み（504 PASS, 93 FAIL） | Val AUC 0.9467、分離 2.04x |
| **G(x)** | PCA(4096→128) + XGBoost | 13,398 個の埋め込み（4,835 PASS, 8,563 FAIL） | PCA 80.8% 分散 |

C(x) の正規化は `sigmoid(steepness × (energy - midpoint))` です。両方の値は選択中のモデルの `cx_normalization.json` が供給します。`atlas lens build` は、そのモデルのラベル付き PASS/FAIL 候補からこれらを導出します。同様に、G(x) の判定閾値は `gx_thresholds.json` に由来します。どちらのキャリブレーションもない場合、正規化された判定はリファレンスアーティファクトのスケールを借りるのではなく、中立/未キャリブレーションに留まります。

**モデルバインド呼び出しのアトリビューション。** Lens がモデルサーバーに発するすべてのリクエスト（`/embedding`、`/v1/models` の識別プローブ）は、1つのトランスポート — `geometric_lens/model_transport.py` — を通ります。これは、ATLAS の他の部分が既に使っている2つの相関ヘッダー `X-ATLAS-Request-ID` と `X-ATLAS-V3-Invocation-ID` を転送します。それらの値は、Lens ミドルウェアが現在のリクエストにバインドした識別子からのみ来ます（すべての ATLAS Python サービスが使うのと同じ ContextVars）。V3 は、そのスコアリング呼び出しで両方を送ります。バインドされた識別子がない場合ヘッダーは不在で、部分的なペアは部分的なまま、バインディングはリクエスト終了時にクリアされるため、並行リクエストとバックグラウンド作業が識別子を交換・継承することはできません。スタートアップとレディネス作業（ブート自己テスト、`/ready` の再実行）は、`ATLAS_LENS_STARTUP_REQUEST_ID` と `ATLAS_LENS_STARTUP_INVOCATION_ID` が両方設定されている場合にのみ識別子を運びます。アトリビューション付きの埋め込みトラフィックを必要とする取得はそのペアを宣言してリレーに登録し、通常のデプロイはどちらも設定しません。アトリビューションのみ: スコアリング・選択・認可・完了のロジックはこれらのヘッダーを読まず、候補バイトやユーザー内容は入りません。

**リリース 3.x のプロキシは Lens を直接呼び出していました**（書き込みごとのスコアリング、`/internal/lens/score-per-step`）。リリース 4.0 のエンドポイントは Lens を呼び出しません。

**埋め込み容量境界。** llama-server は1つの `/embedding` リクエストを単一の物理バッチ（`-ub`、`ATLAS_UBATCH`）で処理し、より長い入力は拒否します。すべての Lens スコアはシーケンス全体に対する1回のフォワードです。この拒否はテキストについての判断ではなく、デプロイのトランスポート上限であり、すべてのスコアから切り離して扱われます: 応答は、すべてのスコアフィールドに `null` を伴う `scored: false` と、型付きの `failure`（サーバーの `input_tokens` と `capacity_tokens` を伴う `embed_capacity`、`model_server_error`、`model_server_unreachable`、`embedding_contract`、NaN や無限値に対する `nonfinite_score`、`internal`）を返します。分割された入力はアーティファクトがフィッティングされたベクトルではないため、サービングパスでは何も切り詰めも分割もされません。v3-service はその失敗を候補に記録し、スコア済みのすべての候補の後ろにランクし、残った最後の検証済み候補としてのみ配信します。レンズが知っている容量（`LLAMA_EMBED_CAPACITY_TOKENS` で宣言されるか、拒否から観測される）は `/health` と `/ready` で報告されます。決定記録: [ADR 0010](../../adr/0010-lens-capacity-boundary-is-typed.md)。

現行のすべての Lens バンドルには `model_identity.json` も含まれます。サービスはそのモデル名が、llama-server の `/v1/models` が報告する提供モデル id（プローブが失敗した場合のフォールバックは `ATLAS_MODEL_NAME`）と一致することを要求します。埋め込み幅の一致だけでは、2つの異なるモデル間の互換性を立証できないからです。

> **注:** モデルの重み（.pt、.pkl ファイル）はリポジトリにコミットされていません — トレーニング中にビルドされ、コンテナイメージに焼き込まれるか、実行時にマウントされます。モデルファイルが存在しない場合、そのスコアリングエンドポイントは `enabled: false` と答えます（プレースホルダの数値: C(x) 0.0、G(x) `gx_score: 0.5`、`verdict: "unavailable"`）。V3 はその応答を「スコアリングできないレンズ」として扱います。リリース 3.x のプロキシは、ファイルが存在するまでリクエストを拒否していました（[ADR 0011](../../adr/0011-the-lens-is-required.md)）。レンズが試みたが計算できなかったスコアには、型付きの `failure` と数値なしの `scored: false` が返ります: レンズまたはそのモデルサーバーの失敗は実行を停止し、レンズが拒否した入力（長すぎる、空、非有限）はスコアなしとして報告されます。トレーニングデータと重みは [HuggingFace](https://huggingface.co/datasets/itigges22/ATLAS) で公開しています。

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
| Geometric Lens | 0（CPU 専用、モデル用に約 12 MB RAM、PyTorch ランタイム用に約 128 MB） |
| v3-service | 0（CPU 専用） |
| atlas-endpoint | 0（Go。メモリ上限 256 MiB、`ATLAS_PROXY_MEM`） |
| **空き VRAM** | **約 7.8 GB** |

llama-server 以外のすべての計算は CPU 上で動作します。GPU は LLM 推論と埋め込み抽出に専ら使われます。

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
    LLM -->|"healthy"| GL["geometric-lens"]

    style LLM fill:#5c1a1a,color:#fff
    style GL fill:#2d5016,color:#fff
    style V3 fill:#2d5016,color:#fff
    style AE fill:#1a3a5c,color:#fff
```

`llama-server` は単独で起動します。`atlas-endpoint`、`v3-service`、`geometric-lens` は、`llama-server` が healthy になるのを待ちます。`geometric-lens` はプロファイル `lens` のときだけ起動します。同じ `services/inference/entrypoint-v3.1.sh` が Docker Compose、ベアメタル、K3s を駆動するため、コンテキストサイズ、KV キャッシュ量子化、flash attention、mlock は環境変数で制御され、挙動はこれらのモード間で同一です。macOS ハイブリッドパスは `scripts/install/atlas-llama-macos.sh` 経由でネイティブ llama-server を起動し、このスクリプトはエントリーポイントのフラグをミラーします。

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
5. フォームチェックが、応答のツールコールを確認します。`ATLAS_CANDIDATES=true` のとき、エンドポイントはコードの書き込みと編集を V3 にも送ります。
6. エンドポイントは応答をクライアントに返し、ターンをセッションストアに保存します。
7. クライアントはツールを実行し、結果を次のリクエストで送ります。

リリース 3.x のデータフロー（エージェントループとサンドボックス）は、リリース 4.0 にはありません。
