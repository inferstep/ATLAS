<!-- source: docs/guides/TROUBLESHOOTING.md synced-through: 175f5a2e58eff2ed27b1fcb332122503a772ab43 -->
> **[English](../../guides/TROUBLESHOOTING.md)** | **[简体中文](../zh-CN/TROUBLESHOOTING.md)** | **日本語** | **[한국어](../ko/TROUBLESHOOTING.md)**

# ATLAS トラブルシューティングガイド

よくある問題と解決方法を、サービスごとにまとめています。

---

## クイック診断

まず `atlas doctor` を実行し、次に Compose の状態とログから問題箇所を特定してください:

```bash
atlas doctor
docker compose ps
docker compose logs --tail 50
```

`atlas doctor` はホスト、設定、サービスのヘルスをまとめて確認するため、最初に使う診断コマンドです。`docker compose ps` は起動に失敗したサービスを特定し、ログは次の段階の詳細を示します。最初の結果が推論バックエンドを指している場合にのみ、ハードウェア固有の確認を行ってください:

| バックエンド | 診断コマンドまたは確認項目 |
|---|---|
| NVIDIA CUDA | `nvidia-smi` |
| AMD ROCm | `rocm-smi` を実行し、`/dev/kfd` が存在することを確認します。 |
| Apple Silicon / Metal | `atlas doctor` を実行します。ネイティブサーバーが待ち受けていない場合は、[SETUP_MACOS.md](../../guides/SETUP_MACOS.md#troubleshooting) の説明に従って `./scripts/install/atlas-llama-macos.sh` を起動し、フォアグラウンドのランチャー出力を確認します。 |
| Vulkan | `/dev/dri` が存在することを確認し、`docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml exec llama-server vulkaninfo --summary` を実行します。 |
| CPU のみ | `deploy/compose/docker-compose.vulkan.yml` と `deploy/compose/docker-compose.cpu.yml` のオーバーレイが有効であることを確認します。GPU がないことだけを理由に `atlas doctor` が失敗するのではなく、警告を出して正常終了するはずです。 |

サービスごとのヘルスチェック curl は [SETUP.md § インストールの確認](./SETUP.md#インストールの確認) を参照してください。エンドポイント（atlas-endpoint）の状態は `atlas doctor` で確認します。手動で確認する場合は、次のコマンドを実行します:
```bash
curl -s http://localhost:8090/health
```

応答は `{"status":"ok","session_store":"ok"}` または `{"status":"degraded","session_store":"store_off"}` です。`degraded` は、セッションストアが停止していることを示します。その場合もエンドポイントは応答します。`GET /ready`（`http://localhost:8090/ready`）は、エンジンが正常でない間は 503 を返します。

---

## エラーから探す

正確なエラー文字列と症状を、対応するエントリにマッピングしています。

| 表示されている内容 | 参照先 |
|---|---|
| `no kernel image is available for execution on the device` — NVIDIA GPU | [`no kernel image is available for execution on the device` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `no kernel image is available for execution on the device` — AMD GPU | [AMD GPU が ROCm の「非対応」だが…](#amd-gpu-が-rocm-の非対応だがそれでも試したい-rocm-での-no-kernel-image) |
| `invalid device function` または `nvcc fatal: unsupported gpu architecture` | [`no kernel image…` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `libnvidia-ml.so.1: cannot open shared object file` | [libnvidia-ml.so.1 のエントリ](#libnvidia-mlso1-cannot-open-shared-object-file) |
| コンテナから GPU が見えない。モデルが CPU で動く | [コンテナで GPU が検出されない](#コンテナで-gpu-が検出されない) |
| `/dev/kfd: no such file or directory` | [AMD GPU が検出されない (ROCm)](#amd-gpu-が検出されない-rocm) |
| `/dev/kfd` での `Permission denied` | [AMD GPU は検出されるが Docker から到達できない](#amd-gpu-は検出されるが-docker-から到達できない) |
| `error: AMDGPU target 'gfx1201' is not supported` | [RDNA4 — ROCm 7.x が必要](#rdna4-rx-9070--9070-xt-gfx1200--gfx1201--rocm-7x-が必要) |
| ROCm イメージの取得がタイムアウトする / レート制限される | [ROCm コンテナが `rocm/rocm-terminal` を取得できない](#rocm-コンテナが-rocmrocm-terminal-を取得できない) |
| `docker compose build` が CUDA エラーで失敗する | [初回ビルドの失敗 (CUDA が見つからない)](#初回ビルドの失敗-cuda-が見つからない) |
| `RPC failed; curl 56` / `early EOF` / `fetch-pack: invalid index-pack output` | [llama.cpp のクローンがタイムアウトする](#llamacpp-のクローンがタイムアウトする) |
| `error loading model: unknown (model) architecture '…'` | [llama.cpp の再ビルド](#llamacpp-の再ビルド新しいモデルアーキテクチャまたはパッチのドリフト) |
| `error: patch failed:` / `patch does not apply` | [llama.cpp の再ビルド](#llamacpp-の再ビルド新しいモデルアーキテクチャまたはパッチのドリフト) |
| マウントしたボリューム / モデルファイルでのパーミッション拒否 (Fedora/RHEL) | [SELinux がコンテナアクセスをブロック](#selinux-がコンテナアクセスをブロック-fedorarhel) |
| 起動時の `address already in use` | [ポート競合](#ポート競合) |
| 「fitting params to device memory」直後の CUDA アロケーションエラー | [モデル + KV キャッシュが GPU に収まらない](#モデル--kv-キャッシュが-gpu-に収まらない起動失敗または生成が-5-倍遅い) |
| 約 2 tok/s の生成、llama-server が CPU コアを消費する | [モデル + KV キャッシュが GPU に収まらない](#モデル--kv-キャッシュが-gpu-に収まらない起動失敗または生成が-5-倍遅い) / [モデルが GPU ではなく CPU で読み込まれている](#モデルが-gpu-ではなく-cpu-で読み込まれている) |
| ダウンロード前のモデルサイズの見積もり | [この GPU には何が収まる?](#この-gpu-には何が収まる) |
| 起動時の `failed to load model` | [モデルファイルが見つからない](#モデルファイルが見つからない) |
| llama-server がクラッシュ / OOMKilled、VRAM がほぼ 100% | [VRAM 不足](#vram-不足) |
| ツールコールでの `unexpected end of JSON` | [コンテキストウィンドウが小さすぎる](#コンテキストウィンドウが小さすぎる) |
| `_curses.error: addwstr() returned ERR` | [Curses の最下行 `addwstr() returned ERR`](#curses-の最下行-addwstr-returned-err) |
| "No gx_thresholds.json — Lens scores are uncalibrated" | [レンズが未キャリブレーション](#レンズが未キャリブレーション) |
| lens のログに "embedding extraction failed" | [エンベディング抽出の失敗](#エンベディング抽出の失敗) |
| `--tasks` を下回る `LIMITED MODE: running N tasks` | [bench が要求より少ないタスクしか実行しない](#bench-が要求より少ないタスクしか実行しないlimited-mode-running-n-tasks-の-n-が---tasks-より小さい) |
| システムが重い、サービスが OOMKilled される | [RAM 使用量が高い](#ram-使用量が高い) |

---

## Docker / Podman の問題

### コンテナで GPU が検出されない

**症状:** llama-server コンテナが起動するが、モデルが CPU で読み込まれる（非常に遅い、約 2 tok/s）。ホストからは `nvidia-smi` で GPU が見えるが、コンテナからは見えない。

**修正:** NVIDIA Container Toolkit をインストールしてください:

```bash
# RHEL/Fedora
sudo dnf install nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=podman
sudo systemctl restart podman

# Ubuntu/Debian
sudo apt install nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

コンテナ内から GPU が見えることを確認します:
```bash
# Docker
docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi

# Podman
podman run --rm --device nvidia.com/gpu=all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi
```

### `libnvidia-ml.so.1: cannot open shared object file`

**症状:** `docker compose up` 中に llama-server が次のエラーで失敗する:

```
nvidia-container-cli: initialization error: load library failed:
libnvidia-ml.so.1: cannot open shared object file: no such file or directory
```

**意味:** ホストには NVIDIA の*カーネルモジュール*がある（そのため `nvidia-smi` は動く）が、*ユーザー空間のドライバライブラリ*がコンテナツールキットの期待する場所にありません。RHEL/Rocky/Alma のミニマルインストールでは `nvidia-driver-cuda-libs` パッケージがデフォルトでは入りません。Debian/Ubuntu では通常、ドライバ更新後の古い `ldconfig` キャッシュが原因です。

**修正手順** — 順番に試し、`docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi` が動いたら止めてください:

1. **ldconfig の更新 + docker の再起動:**
   ```bash
   sudo ldconfig
   sudo systemctl restart docker
   ```

2. **RHEL 9 — CUDA リポジトリの追加 + open-dkms モジュールのインストール**:
   ```bash
   # Add NVIDIA's CUDA repo
   sudo dnf config-manager --add-repo \
     https://developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/cuda-rhel9.repo

   # Enable CodeReady Builder (provides dkms / kernel-devel)
   sudo subscription-manager repos --enable=codeready-builder-for-rhel-9-x86_64-rpms

   # Make sure EPEL is present
   sudo dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-9.noarch.rpm

   # Install the open driver module (REQUIRED for Blackwell — RTX 50xx)
   sudo dnf module install -y nvidia-driver:open-dkms

   sudo ldconfig && sudo systemctl restart docker
   ```

   **Rocky/Alma/CentOS Stream 9** — 上と同じですが、`subscription-manager` の行を次で置き換えてください:
   ```bash
   sudo dnf config-manager --set-enabled crb
   ```

   > 注: `nvidia-driver-cuda-libs` パッケージは NVIDIA の CUDA リポジトリを追加して初めて存在します。RHEL 9 の標準の `BaseOS`/`AppStream` リポジトリは NVIDIA パッケージを出荷していません。`nvidia-driver:open-dkms` モジュールは Blackwell GPU（RTX 5060/70/80/90）には**必須**です。より古い GPU は open とプロプライエタリのどちらでも受け付けます。

3. **Ubuntu/Debian — 対応するユーザー空間ライブラリのインストール:**
   ```bash
   DRV_MAJOR=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | cut -d. -f1)
   sudo apt install -y libnvidia-compute-${DRV_MAJOR}
   sudo ldconfig && sudo systemctl restart docker
   ```

4. **CDI スペックの生成:**
   ```bash
   sudo mkdir -p /etc/cdi
   sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml
   docker run --rm --device=nvidia.com/gpu=all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
   ```

`atlas-bootstrap.sh` スクリプトは現在、ステップ 1、2（RHEL/Rocky/Alma とサブスクリプションパスを自動判別）、4 を自動的に実行します。ステップ 3 は Debian/Ubuntu 上で、実行中のドライババージョンに合わせた `libnvidia-compute-NN` により自動処理されます。

### AMD GPU が検出されない (ROCm)

**症状:** 明らかに AMD GPU を積んでいるホストで `atlas tier` が「no GPU detected」と言う。または `docker compose up` が `/dev/kfd: no such file or directory` で失敗する。

**意味:** `amdgpu` カーネルドライバがコンピュートサポート（`kfd` — Kernel Fusion Driver — サブモジュール）付きでロードされていません。ディスプレイ専用でロードされた `amdgpu` は `/dev/kfd` を公開しません。

**修正手順:**

1. **ドライバがロードされ `/dev/kfd` が存在することを確認する:**
   ```bash
   lsmod | grep amdgpu       # should print amdgpu + amdkfd
   ls -l /dev/kfd            # should print a character-device entry
   ls -l /dev/dri/render*    # should print one or more render nodes
   ```

2. **ROCm + カーネルドライバをインストールする（/dev/kfd がない場合）:**
   - **RHEL 9 / Rocky / Alma:**
     ```bash
     sudo dnf install -y https://repo.radeon.com/amdgpu-install/6.2/rhel/9.4/amdgpu-install-6.2.60200-1.el9.noarch.rpm
     sudo amdgpu-install --usecase=dkms,rocm
     sudo reboot   # required — the kernel module needs a fresh boot
     ```
   - **Ubuntu/Debian:** お使いのディストロ向けの[公式 AMD インストールガイド](https://rocm.docs.amd.com/projects/install-on-linux/)に従ってください。典型的な手順は、AMDGPU リポジトリの追加後に `amdgpu-install --usecase=dkms,rocm` です。

3. **再起動後、`rocm-smi` が GPU を認識することを確認する:**
   ```bash
   rocm-smi --showproductname --showmeminfo vram
   ```

### AMD GPU は検出されるが Docker から到達できない

**症状:** `atlas doctor` が「AMD GPU detected but Docker can't reach `/dev/kfd`」と報告する。または ROCm コンテナが `/dev/kfd` の `Permission denied` で失敗する。

**意味:** Docker を実行しているユーザーが `render` および/または `video` グループに属していません。ROCm はこれらのグループで `/dev/kfd` と `/dev/dri/render*` へのアクセスを制限しています。

**修正:**

```bash
# 1. Confirm which groups you're currently in
id -nG | tr ' ' '\n' | grep -E '^(render|video)$'
# Expect both. If either is missing:

# 2. Create the groups if they don't exist (rare; default on most distros)
sudo groupadd -f render
sudo groupadd -f video

# 3. Add your user to both
sudo usermod -aG video,render $USER

# 4. Re-login (or use newgrp for the current shell)
newgrp render
newgrp video

# 5. Re-verify, then re-run `atlas doctor`
id -nG | grep -E 'render.*video|video.*render'
atlas doctor
```

### AMD GPU が ROCm の「非対応」だが、それでも試したい (ROCm での `no kernel image`)

**症状:** `rocm-smi` は GPU を報告するが `rocminfo` は報告しない。あるいは HIP カーネルが「no kernel image is available for execution on the device」で失敗する。（NVIDIA での同じエラーについては [CUDA のエントリ](#no-kernel-image-is-available-for-execution-on-the-device-cuda) を参照してください。）

**意味:** llama.cpp の HIP カーネルが、お使いの GPU を含まない `gfx` ターゲット向けにコンパイルされています。ROCm には、古いコンシューマ GPU を公式サポートから外しつつ、適切なオーバーライドがあれば動作させ続けるという長年のパターンがあります。

**修正:** `ATLAS_HSA_OVERRIDE_GFX_VERSION` で互換性のある gfx バージョンを実行時に強制します。一般的なオーバーライド（カード → gfx の正規の対応表は [SETUP.md § AMD GPU ターゲット](./SETUP.md#amd-gpu-ターゲット-dockerfilerocm) を参照）:

| GPU | 設定する `ATLAS_HSA_OVERRIDE_GFX_VERSION=` |
|---|---|
| RDNA1 (RX 5700 XT / 5500 XT) | `10.3.0`（RDNA2 / gfx1030 のように見せる） |
| Vega 56/64 (gfx900) | `9.0.0`（通常はすでに対応済みで、オーバーライドはほぼ不要） |
| Polaris (RX 580/590, gfx803) | `8.0.3`（深いオーバーライド。動作は保証されない） |

compose オーバーライド経由でコンテナ環境に伝播するよう、変数は `.env` に設定してください:

```bash
echo "ATLAS_HSA_OVERRIDE_GFX_VERSION=10.3.0" >> .env
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d --force-recreate llama-server
```

以前は非対応だったカードでこれが動いた場合は、ぜひ [Hardware reports](https://github.com/inferstep/ATLAS/discussions/categories/hardware-reports) にメモを残してください — コミュニティ検証済みのオーバーライドは次のリリースのドキュメントに反映されます。

### RDNA4 (RX 9070 / 9070 XT, gfx1200 / gfx1201) — ROCm 7.x が必要

**症状:** `docker compose ... build llama-server` 中に `error: AMDGPU target 'gfx1201' is not supported` のようなエラーでビルドが失敗する。またはコンテナは起動するが HIP の初期化エラーで即座に終了する。

**意味:** デフォルトの ROCm ベースイメージ（`rocm/dev-ubuntu-22.04:6.2-complete`）は RDNA4 より前のものです。gfx1200 と gfx1201 のコンパイラターゲットは ROCm 7.0 で追加されました — 対応ハードウェアの完全なリストは [ROCm 互換性マトリクス](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html)を参照してください。

**修正:** ビルド前に `ATLAS_ROCM_TAG` を ROCm 7.x のタグに設定してください:

```env
# Add to your .env
ATLAS_ROCM_TAG=7.2.3-complete
ATLAS_GFX_TARGET=gfx1201   # gfx1200 for RX 9070, gfx1201 for RX 9070 XT
```

その後、再ビルドしてスタックを立ち上げます:

```bash
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d
```

**重要: gfx1200/gfx1201 では `ATLAS_HSA_OVERRIDE_GFX_VERSION` を設定しないでください。** ROCm 7.0+ はこれらのターゲットをネイティブにサポートします。Docker 内で GFX バージョンをオーバーライドすると、コンパイル済みカーネルとランタイムターゲットの不一致が生じ、クラッシュにつながります。`ATLAS_HSA_OVERRIDE_GFX_VERSION` は未設定（デフォルト）のままにしてください。

### ROCm コンテナが `rocm/rocm-terminal` を取得できない

**症状:** `atlas doctor` の ROCm チェックがイメージ取得でタイムアウトする。または `docker compose -f ... -f deploy/compose/docker-compose.rocm.yml pull` が `llama-server` のビルドで失敗する。

**意味:** ROCm イメージは大きく（約 2 GB）、Docker Hub は匿名の取得をレート制限しています。

**修正:** 認証して（無料の Docker Hub アカウントでレート制限が緩和されます）doctor のチェック用イメージを事前に取得するか、オフピーク時間帯に再試行してください:

```bash
docker login
docker pull rocm/rocm-terminal:latest
```

doctor の ROCm チェックは常に `rocm/rocm-terminal:latest` を使用します。`ATLAS_ROCM_TAG` が固定するのは llama-server の ROCm ビルドの*ビルドベース*イメージ（`rocm/dev-ubuntu-*`）であって、doctor のチェック用イメージではありません:

```bash
ATLAS_ROCM_TAG=6.2-complete docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
```

### 初回ビルドの失敗 (CUDA が見つからない)

**症状:** `docker compose build` が llama-server のコンパイル中に CUDA 関連のエラーで失敗する。

**修正:** llama-server の Dockerfile は `nvidia/cuda:12.9.0-devel` ベースイメージ（`services/inference/Dockerfile.v31` でダイジェスト固定）内で llama.cpp をビルドするため、ビルド中はホスト GPU アクセスなしで CUDA ヘッダーが利用可能です。ビルド失敗の一般的な原因:
1. ディスク容量不足（ビルド成果物に約 5GB 必要）
2. CUDA ベースイメージのダウンロードまたは llama.cpp のクローン時のネットワーク問題
3. Podman のルートレスビルドはパーミッションの問題で失敗する場合がある — `podman-compose build` で `--podman-build-args="--format docker"` を試してください

### llama.cpp のクローンがタイムアウトする

**症状:** ビルドが `llama-server builder 3/3` ステージでハングし、最終的に次のエラーで失敗する:

```
error: RPC failed; curl 56 OpenSSL SSL_read: Connection timed out, errno 110
fatal: early EOF
fatal: fetch-pack: invalid index-pack output
```

**原因:** llama.cpp の完全な git 履歴は大きく（約 1 GB）、取得は不安定/低速な接続に敏感です。一瞬の停滞で SSL 読み取りがタイムアウトし、転送全体が中断されます。

**修正:** `services/inference/Dockerfile.v31` は `git init` + 固定された単一リビジョン（`LLAMA_CPP_REV`）の `--depth 1` フェッチを使うことで約 1 GB の全履歴転送を回避し、`http.postBuffer=524288000` と `http.lowSpeedLimit/Time` により死んだ接続では素早く失敗します。問題が再発する場合:

1. ビルドを再試行する — 特に家庭用回線では、一時的なネットワークの途切れは起こり得ます。
2. 再試行しても失敗し続ける場合は、固定リビジョンをホスト上で事前フェッチし、それを COPY するよう Dockerfile を調整してください。手早いレシピ:
   ```bash
   REV=$(grep -m1 'ARG LLAMA_CPP_REV=' services/inference/Dockerfile.v31 | cut -d= -f2)
   git init /tmp/llama.cpp && cd /tmp/llama.cpp
   git remote add origin https://github.com/ggml-org/llama.cpp
   git fetch --depth 1 origin "$REV" && git checkout FETCH_HEAD
   # then edit Dockerfile.v31 to COPY from /tmp/llama.cpp instead of fetching
   ```
3. GHCR のプレビルド llama-server イメージはこのステップを完全にスキップします — ビルドの代わりに pull してください。

### llama.cpp の再ビルド（新しいモデルアーキテクチャ、またはパッチのドリフト）

開発者向けのメンテナンスタスクです。ここに至るトリガーは2つ:

- **投入したモデルのロードが失敗する** — `error loading model: unknown (model) architecture 'gemma4'` — 固定された llama.cpp がそのアーキテクチャより古い。
- **ビルドが失敗する** — `error: patch failed: tools/server/server-context.cpp:NN` / `patch does not apply` — 上流が固定 SHA を追い越してドリフトした。

`atlas-llama` イメージは 4 つの Dockerfile すべて（`Dockerfile`、`Dockerfile.v31`、`Dockerfile.rocm`、`Dockerfile.vulkan`）で `LLAMA_CPP_REV` により llama.cpp を固定しており、compose ファイルがビルドに使う 3 つ — `Dockerfile.v31`、`Dockerfile.rocm`、`Dockerfile.vulkan` — はビルド中に `services/inference/patches/expose-hidden-states.patch`（Geometric Lens が依存するレイヤーごとの `hidden_states` 拡張）を適用します。素の `Dockerfile` はリビジョンを固定しますがパッチは適用しないため、そこからビルドされたサーバーには lens の配管がありません。新しいアーキテクチャを認識させるには、それを含む llama.cpp の SHA に固定を移動してください。プレビルドの GHCR イメージはローカルビルドをスキップします。公開イメージより新しいアーキテクチャが必要な場合にのみ再ビルドしてください。

**hidden-states パッチは維持してください — 削除ではなくリベースを。** `git apply` ステップを削除すると、lens の配管を静かに失ったサーバーがビルドされます（`/embedding` が `layers:` パラメータを無視します）。バンプの手順書:

1. **対象の SHA に対してパッチを検証する**（高速、Docker 不要）:
   ```bash
   mkdir -p /tmp/llama-check && cd /tmp/llama-check
   git init -q llama.cpp && cd llama.cpp
   git remote add origin https://github.com/ggml-org/llama.cpp
   git fetch --depth 1 origin <NEW_SHA> && git checkout -q FETCH_HEAD
   git apply --check $REPO/services/inference/patches/expose-hidden-states.patch
   ```
   （`git apply` されるのはこのパッチだけです。spec-decode の embeddings 修正は Dockerfile 内の `sed` で、対象行がなければ no-op です。）
2. **クリーンに適用できた場合:** 4 つの Dockerfile すべての `LLAMA_CPP_REV` を新しい SHA にバンプします。CI のスモークテストが一致を検証します。
3. **失敗した場合:** `git apply --reject …` でクリーンなハンクを適用し、各 `*.rej` ハンクを移動先のアンカーに再挿入し（周辺コードの上流でのリネーム、例えば `model` → `model_tgt` に注意し、パッチの追加行を更新する）、`git diff > $REPO/services/inference/patches/expose-hidden-states.patch` を実行します。ステップ 1 を再実行してください。長い CUDA ビルドの前にメンバー/型エラーを捕捉するため、server ターゲットだけを CPU のみでコンパイルします: `cmake -B build-cpu -DGGML_CUDA=OFF && cmake --build build-cpu --target llama-server`。
4. 再ビルドして立ち上げる:
   ```bash
   docker compose build --build-arg LLAMA_CPP_REV=<sha> llama-server
   docker compose up -d llama-server --no-deps
   ```

古い SHA への固定よりも、パッチの再生成を優先してください — 後ろ向きに固定すると上流の修正を取りこぼします。

再ビルドでモデルがロードされた後も、新しいモデルには Geometric Lens の再トレーニングが必要です — [CONFIGURATION.md § Adding your own model](../../guides/CONFIGURATION.md#adding-your-own-model-drop-in--unregistered) を参照。

### SELinux がコンテナアクセスをブロック (Fedora/RHEL)

**症状:** コンテナがマウントされたボリュームを読めない、モデルファイルへのパーミッション拒否。

**修正:**
```bash
# Allow container access to model directory
chcon -Rt svirt_sandbox_file_t ~/models/

# Or add :Z flag to volume mounts (Docker Compose handles this)
```

### ポート競合

**症状:** `docker compose up` がポートの "address already in use" で失敗する。

**修正:** ポートを使用しているプロセスを確認し、停止するか `.env` で ATLAS のポートを変更してください:
```bash
# Find what's using port 8080
lsof -i :8080

# Change port in .env
ATLAS_LLAMA_PORT=8081    # Different port for llama-server
```

すべてのポートは `.env` で設定可能です。[CONFIGURATION.md](../../guides/CONFIGURATION.md) をご覧ください。

---

## llama-server の問題

### `no kernel image is available for execution on the device` (CUDA)

**対象:** Blackwell より古い NVIDIA GPU — RTX 40xx (Ada)、RTX 30xx (Ampere)、RTX 20xx / T4 (Turing)、GTX 10xx (Pascal)、V100/A100/H100/L4 — でプレビルドの `ghcr.io/inferstep/atlas-llama` イメージを実行している場合。兄弟エラーの `invalid device function`（ランタイム）と `nvcc fatal: unsupported gpu architecture`（ローカルビルド）も同じ原因です。（AMD での同じエラーについては [ROCm のエントリ](#amd-gpu-が-rocm-の非対応だがそれでも試したい-rocm-での-no-kernel-image) を参照してください。）

**意味:** 公開されている CUDA イメージは compute capability `120;121`（Blackwell のみ）向けにコンパイルされています。llama-server のバイナリにはそれより前のアーキテクチャ向けの GPU カーネルが含まれておらず、埋め込まれた PTX（`compute_121`）を下位向けに JIT コンパイルすることもできないため、最初の CUDA カーネル起動が失敗します。これはイメージと GPU の不一致であり、ドライバや VRAM の問題ではありません。

**まず確認:**
```bash
# Your GPU's compute capability (8.9 = Ada, 8.6 = Ampere, 7.5 = Turing, 12.0 = Blackwell)
nvidia-smi --query-gpu=name,compute_cap --format=csv
# What the image was built for (Blackwell-only image prints sm_120/sm_121)
docker run --rm --entrypoint bash ghcr.io/inferstep/atlas-llama:latest \
  -c 'grep -ao "sm_[0-9]*" /usr/local/bin/llama-server | sort -u'
```
compute capability が 12.0 未満で、イメージが `sm_120`/`sm_121` しか列挙しない場合、このエントリが該当します。

**修正 — 推論イメージをお使いのアーキテクチャ向けに再ビルドする**（一度だけ、約 30〜75 分。再ビルドされるのは llama-server だけで、他のサービスは GHCR イメージを使い続けます）。compute capability のドットを外してください（`8.6` -> `86`）:
```bash
docker compose build --build-arg CUDA_ARCH=86 llama-server
docker compose up -d --no-deps llama-server
```
複数の GPU / 可搬性が必要な場合: セミコロン区切りのリストを渡します（例: `--build-arg CUDA_ARCH="75;86;89"`）。アーキテクチャの完全な対応表: [SETUP.md § CUDA Compute Capability](./SETUP.md#cuda-compute-capability-dockerfilev31)。

**確認:**
```bash
docker compose logs llama-server | tail -20   # model loads, no CUDA errors
curl -s localhost:8080/health                  # {"status":"ok"}
```

**それでも失敗する場合:** コンテナが本当に再ビルドしたイメージを実行しているか確認してください（`docker compose images llama-server` — `docker compose pull` が上書きした可能性があります。`ATLAS_IMAGE_TAG` を固定するか、ビルドを再実行してください）。Pascal（`60`/`61`）以前は上流 llama.cpp の CUDA サポートの制約を受けます — Vulkan イメージ（`deploy/compose/docker-compose.vulkan.yml`）がフォールバックです。それ以外の場合は、`nvidia-smi` の出力と llama-server ログの最初の 50 行を添えて Issue を作成してください。

### モデルが GPU ではなく CPU で読み込まれている

**症状:** 約 2 tok/s で生成される。`nvidia-smi` で llama-server が GPU を使用していない。

**修正:** `-ngl 99`（`--n-gpu-layers`）が設定されていることを確認してください（全レイヤーを GPU にオフロード）。Docker Compose ではエントリーポイントがデフォルトで設定します。ベアメタルの場合、コマンドを確認してください:
```bash
ps aux | grep llama-server | grep -e '-ngl' -e 'n-gpu-layers'
```

Docker を使用している場合、NVIDIA コンテナランタイムが設定されていることを確認してください（上記の GPU セクションを参照）。

**想定パフォーマンス:** スループットはモデル、量子化、文法モードによって変わります。

### モデル + KV キャッシュが GPU に収まらない（起動失敗、または生成が 5 倍遅い）

**症状（現行エントリポイント）:** llama-server が起動時に「fitting params to device memory」の直後の CUDA アロケーションエラーで終了する。

**症状（`--fit off` のない旧エントリポイント）:** サーバーは*起動*し、`nvidia-smi` ではモデルがロードされて見えるが、生成速度が期待値の数分の一になり、llama-server プロセスが複数の CPU コアを消費し（`top` で 400–800%）、ホスト側 RSS がモデル重みの数ギガバイトを保持する — llama.cpp のメモリ自動フィッタがレイヤーを CPU に黙って移したためです。

**原因:** モデルの重み + KV キャッシュ（`ATLAS_CTX_SIZE` × `PARALLEL` スロット × レイヤーごとの KV 次元）+ コンピュートバッファ（約 `ATLAS_UBATCH` × 隠れ次元 × 280 バイト）が VRAM を超えています。この予算はモデルごとに異なります — あるモデル向けの設定が、KV ジオメトリの異なる別のモデルでは溢れることがあります。

**修正:** このモデルと GPU に合わせてランタイムをサイズ調整し、コンテナを再作成してください:
```bash
atlas tier fit --write
docker compose up -d llama-server --no-deps --force-recreate
```
`atlas tier fit` は GGUF ヘッダーと GPU の VRAM を読み取り、完全に GPU 上で動く最大の構成を求めます（[CLI.md § atlas tier fit](../../reference/CLI.md#atlas-tier-fit) を参照）。ATLAS は llama-server を `--fit off` で実行するため、収まらない構成は CPU で部分的に黙って動く代わりに、起動時に明確に失敗します。

`atlas tier fit` が **DOES NOT FIT** と報告する場合、モデル自体がこのカードには大きすぎます — 出力には収まる最大の量子化ファイルサイズが表示されます。優先順:

1. **同じモデルのより小さい量子化を使う**（例: Q6_K の代わりに Q4_K_M — 16 GB VRAM 未満では通常これが品質/GiB の最良トレード）。
2. **並列スロットを減らす**: `atlas tier fit --slots 1 --write` でスロットごとの KV 最小値が解放されます（`/demo` の分割ペインと V3 並列候補は使えなくなりますが、シングルストリームでの利用は可能）。
3. **より小さいモデルを選ぶ。** 下のサイズ表を参照。

### この GPU には何が収まる?

ダウンロード前の概算ルール: デフォルトの 4 スロットでは、GGUF は次の条件で余裕を持って収まります

```
file size  ≤  VRAM − ~4.5 GiB
```

（約 4.5 GiB は 4 × 8k コンテキストでの最小 KV キャッシュ、コンピュートバッファ、約 1.9 GiB の CUDA 固定オーバーヘッドをカバーします）。`--slots 1` ではマージンはおよそ `VRAM − 3 GiB` まで縮みます。スライディングウィンドウモデル（Gemma 系）はこれより少なくて済みます; このルールはフルアテンションモデル向けです。

| VRAM | GGUF ファイルサイズ (4 スロット) | GGUF ファイルサイズ (1 スロット) | 代表的なモデル |
|------|--------------------------|--------------------------|----------------|
| 8 GB | ≤ 約 3 GiB | ≤ 約 4.5 GiB | 3–4B Q4–Q6, 7–8B Q2–Q3 |
| 12 GB | ≤ 約 7 GiB | ≤ 約 8.5 GiB | 7–9B Q4–Q6, 12B Q3–Q4 |
| 16 GB | ≤ 約 11 GiB | ≤ 約 12.5 GiB | 9B Q6–Q8, 12–14B Q4–Q6 |
| 24 GB | ≤ 約 19 GiB | ≤ 約 20.5 GiB | 14B Q8, 27–32B Q4 |

HuggingFace のモデルページには量子化ごとのファイルサイズが記載されています — ダウンロード前にこの表と照らし合わせてください。この表はダウンロード前の概算にすぎません; ファイルがディスクに置かれたら `atlas tier fit /path/to/model.gguf` が正確な答えです（モデルの実際の KV ジオメトリを読み取るため、予算はどちらの方向にも数ギガバイト変わり得ます）。`atlas onboard` も同じフィットを自動で表示します。

### モデルファイルが見つからない

**症状:** llama-server が "failed to load model" などのメッセージで即座に終了する。

**修正:** モデルパスを確認してください:
```bash
# Docker Compose — model must be in ATLAS_MODELS_DIR (default: ./models/)
ls -la "models/$ATLAS_MODEL_FILE"

# Bare metal — check ATLAS_MODELS_DIR + ATLAS_MODEL_FILE
ls -la "$ATLAS_MODELS_DIR/$ATLAS_MODEL_FILE"
```

ファイル名は `.env` の必須項目 `ATLAS_MODEL_FILE` の選択と一致する必要があります。

### VRAM 不足

**症状:** llama-server が起動直後にクラッシュまたは OOMKilled される。`nvidia-smi` で VRAM がほぼ 100% を表示。

**修正:** 以下を確認してください:
1. 他の GPU プロセスが実行されていない（`nvidia-smi` — 他の CUDA プロセスを確認）
2. 16GB 以上の VRAM がある
3. ランタイムがモデルと GPU に合わせてサイズ調整されている: `atlas tier fit --write`（推奨値を超えて `ATLAS_CTX_SIZE` を上げないでください）

```bash
# Kill other GPU processes if needed
nvidia-smi --query-compute-apps=pid --format=csv,noheader | xargs -I{} kill {}
```

### コンテキストウィンドウが小さすぎる

**症状:** ツールコールの引数が切り詰められる。

**修正:** スロットあたりのコンテキスト（`ATLAS_CTX_SIZE` ÷ `ATLAS_PARALLEL_SLOTS`、compose のデフォルトは 65536 ÷ 2 = スロットあたり 32k）がタスクに対して小さすぎる可能性があります。`atlas tier fit` で GPU が対応できる最大予算を確認できます。確認方法:
```bash
# Docker Compose
grep CTX_SIZE .env

# Bare metal
ps aux | grep llama-server | grep ctx-size
```

---

**リリース 3.x について:** リリース 3.x は atlas-proxy（エージェントループ）と sandbox（コード実行サービス）も実行していました。リリース 4.0 はこの 2 つのサービスを削除しました。3.1.x に戻す場合は、[OPERATIONS.md § An upgrade from 3.1.x](../../guides/OPERATIONS.md#an-upgrade-from-31x) を参照してください。

---

## V3 パイプラインの問題

この節は `ATLAS_CANDIDATES=true` のときだけ当てはまります。このとき、エンドポイントは V3 サービスを呼びます。

### Curses の最下行 `addwstr() returned ERR`

**症状:** curses プログラムが実行時に `_curses.error: addwstr() returned ERR` でクラッシュするが、ATLAS は編集が V3 検証に合格したと報告している。

**何が起きているか:** curses ウィンドウの最後のセル（row=LINES-1 または column=COLS-1）への書き込みは、curses の文書化された挙動として ERR を返します。`interactive_lint` は `try/except curses.error` のラップなしにそこへ書き込む候補を拒否するため、V3 は認証の前にラップされたバリアントを見つける必要があります。慣用的な修正:
```python
try:
    stdscr.addstr(curses.LINES - 1, 0, border)
except curses.error:
    pass  # writing the bottom-right cell errors; benign
```

**どうするか:** V3 が自力でラップを合成できない場合は、モデルに明示的に伝えてください: *「N 行目の addstr 呼び出しを `try: ... except curses.error: pass` で包め」*。`docker compose logs v3-service | grep interactive_lint` でリントゲートが発火したことを確認できます。

---

## Geometric Lens の問題

### レンズが未キャリブレーション

**症状:** レンズの起動時に `No gx_thresholds.json — Lens scores are uncalibrated; threshold interventions disabled` がログに出ます。

**影響:** リクエストは実行されます。レンズは生の C(x) エネルギーと G(x) 確率を返します。キャリブレーション済みの用途（正規化ルーティング、拒否と是正のしきい値）は、そのモデルのキャリブレーションファイルが存在するまで無効のままです。

**修正:** `atlas lens build` がしきい値をキャリブレーションし、`cx_normalization.json` と `gx_thresholds.json` をバンドルに書き出します。[CLI.md § atlas lens](../../reference/CLI.md#atlas-lens) を参照してください。

### スコアはもっともらしいのにスケールが大きく外れている（エンベディング規約のドリフト）

**症状:** すべてが healthy を報告します — Pod は `Ready`、`/health` は 200、`gx-score` は範囲内に見える `gx_score` と `likely_correct` の判定を返す — ところが `cx_energy` はキャリブレーション済みの範囲から桁違いにずれています（モデルの合格/不合格の平均が 20〜30 程度のときに ~600 など）。この状態で起動したゲート付きベンチマークは、完全でもっともらしく、そして全面的に無効な結果を生みます。

**原因:** エンベディングサーバーが、Geometric Lens の `C(x)`/`G(x)` アーティファクトの学習時とは異なる `/embedding` の規約で応答しています — 典型的にはプーリング済みではなくトークンごと、あるいは L2 正規化ではなく未正規化（‖v‖ が ~1 ではなく ≈60）。次元数は同じで分布が違うため、コストフィールドの MLP が巨大なエネルギーへ外挿し、`cx_normalized` が飽和します。これは `--pooling mean` なしでサービングスタックを再ビルドした後に発生します（llama-server に `--embd-normalize` というサーバーフラグはありません。レンズは `/embedding` のボディの `embd_normalize` で呼び出しごとに L2 正規化を要求します）。

**確認:** アーティファクトの横に `drift_fingerprint.json` がある場合（下のステップ 3 を参照）、レンズはセルフテスト（起動時、および再試行可能な失敗の後に `/ready` から再実行されるとき）でそれを再スコアリングします。`/ready` と `/health` を確認してください:
```bash
curl -s http://localhost:8099/health | python3 -m json.tool | grep -A2 fingerprint
```
`fingerprint_ok: false` と、期待値と観測値のエネルギーを示す `fingerprint_error` が出ていればドリフトの兆候です — `/ready` は 503 を返し、スコア付きレスポンスは `"drifted": true` を伴い `calibrated` フラグはすべて false に強制され、しきい値も含まれないため、下流がそれらを信頼できるものと取り違えることも、行動を取ることもありません。

**修正:**
1. エンベディングサーバーの規約を確認します。プーリング済み + 正規化済みのサーバーは ‖v‖≈1 のフラットなベクトルを返します:
   ```bash
   curl -s -X POST http://localhost:8080/embedding -H "Authorization: Bearer $(cat secrets/service-token)" -H 'Content-Type: application/json' \
     -d '{"content":"def add(a, b): return a + b","embd_normalize":-1}' | python3 -c "import sys,json,math; e=json.load(sys.stdin)[0]['embedding']; import itertools; v=e if not isinstance(e[0],list) else [sum(c)/len(e) for c in zip(*e)]; print('shape', 'per_token' if isinstance(e[0],list) else 'flat', 'norm', round(math.sqrt(sum(x*x for x in v)),3))"
   ```
   プールされた `norm` は数百の範囲になります（同梱の Gemma アーティファクトでおよそ 100-150）。`norm` がちょうど `1.0` の場合、`embd_normalize: -1` を指定したにもかかわらずサーバーがベクトルを正規化しており、C(x) はどの入力に対しても約 0.8 という平坦な値を返します。健全に見えて何も区別しないスコアです。
2. `ATLAS_EMBED_POOLING=none`（デフォルト。[CONFIGURATION.md](../../guides/CONFIGURATION.md) を参照）を設定し、エントリーポイントがフラグを固定するように llama-server コンテナを再作成します。`--pooling` は llama.cpp ではサーバー全体の設定であり、全文パスと per-step パスの両方を満たせるのは `none` だけです。プーリングとスケールはクライアント側で処理します。
3. サーバーが正しい規約で応答するようになれば、起動時セルフテストが通り、`/ready` が 200 を返します。再ビルド（`atlas lens build`）は `embedding_contract` を `model_identity.json` に刻みます。ただしドリフトフィンガープリントは書き込みません: `geometric_lens.drift.write_fingerprint` は存在しますが、それを呼び出すコマンドはまだなく、フィンガープリントのチェックは手動で書き込まれた `drift_fingerprint.json` がある場合のみ実行されます。

### エンベディング抽出の失敗

**症状:** Lens のログに "embedding extraction failed" やタイムアウトなどのエラーが表示される。

**原因:** Lens は llama-server のネイティブ `/embedding` エンドポイントを呼び出します。llama-server が過負荷状態であるか、エンベディングが有効になっていない場合、これが失敗します。

**修正:**
```bash
# Test the native embedding endpoint directly
curl -s http://localhost:8080/embedding \
  -H "Authorization: Bearer $(cat secrets/service-token)" \
  -H "Content-Type: application/json" \
  -d '{"content": "test"}' | python3 -m json.tool
```

`--embeddings` フラグは、すべてのデプロイモード（Compose、ベアメタル、K3s）で llama-server のエントリーポイントが設定します — Geometric Lens が依存しているため、セルフエンベディングは常にオンです。レイヤーごとの hidden-states 拡張を運ぶのも、ネイティブの `/embedding` パス（`/v1/embeddings` ではありません）です。

### 候補が `unscored` とマークされる（入力が物理バッチを超える）

**症状:** レンズのログに `unscored: the input of 2055 tokens exceeds the /embedding physical batch of 2048 tokens` と出る。v3-service が候補に対して `lens_unscored`（`kind: embed_capacity`、`input_tokens`、`capacity_tokens`）を発行する。

**原因:** llama-server は埋め込みリクエストを単一の物理バッチ（`-ub`、`ATLAS_UBATCH`）で処理し、それより長い入力は HTTP 500 で拒否します。レンズの各スコアリングはシーケンス全体に対する単一フォワードであるため、レンズはその候補を切り詰めたり分割したりせず、未スコアとして報告します: 分割された入力は先行するコンテキストなしで後続のチャンクを埋め込むことになり、アーティファクトがキャリブレーションされたベクトルではなくなるためです。候補を生成する生成側の予算（PlanSearch のコード 4,096 トークン）は `atlas tier fit` が選ぶ最大マイクロバッチ（2,048）より大きいため、長い候補でこれが起きるのはデフォルトのデプロイでは想定内です。

**影響:** その候補はスコア済みのすべての候補の後に置かれます。スコア済みの候補が一つも通過しない場合にのみ受け入れられ、`selected` イベントがその旨を述べます。0.0 や 0.5 でスコアを代替することはありません。

**確認:**
```bash
curl -s http://localhost:8099/health | python3 -c "import sys,json; l=json.load(sys.stdin)['subsystems']['lens']; print({k:v for k,v in l.items() if k.startswith('embed_capacity')})"
```
`embed_capacity_tokens` はレンズがスコアリングできる最長の入力です。`embed_capacity_source` は `declared`（`ATLAS_UBATCH` から）または `observed`（拒否から、こちらが権威）です。

**修正:** `ATLAS_UBATCH` を大きくすると容量が上がりますが、約 `ubatch × n_embd × 280` バイトの計算バッファ VRAM（3,840 次元モデルで 4,096 のとき約 4.4 GB）を代償します: `atlas tier fit` でサイジングし、llama-server を再作成し、`--fit off` で起動することを確認してください。これで分割入力をスコアリングできるようにはなりません。物理バッチを超えた入力のスコアリングには [ADR 0010](../../adr/0010-lens-capacity-boundary-is-typed.md) が説明するキャリブレーション作業が必要です。

---

## ベンチマークの問題

### bench が要求より少ないタスクしか実行しない（`LIMITED MODE: running N tasks` の N が `--tasks` より小さい）

**症状:** `atlas bench --tasks 200` が `LIMITED MODE: running 100 tasks`（または要求より少ない数）と表示する。あるいは再開した実行が `Resuming: N/N tasks already done, 0 remaining` と出力して即座に終了する。

**原因:** LiveCodeBench のデータセットキャッシュ（`benchmark/datasets/.cache/livecodebench_v5.jsonl`）が部分ダウンロードです。HuggingFace rows API はページネーション途中で失敗することがあり、旧バージョンは取得済み分をキャッシュしてそのファイルを永久に信頼していました。release_v5 の完全なセットは約 880 タスクです。

**修正:** キャッシュを partial としてフラグ付けして再実行してください — ローダーが完全な再取得を試みます（全ソースが失敗した場合のみ既存コピーにフォールバック）:
```bash
touch benchmark/datasets/.cache/livecodebench_v5.jsonl.partial
atlas bench --run-id <your-run-id> --tasks 200
```
完了済みタスクが失われることはありません: 結果は `benchmark/results/<run-id>/v3_lcb/per_task/` にタスクごとの JSON として保存され、ランナーは結果ファイルが存在するタスクをスキップして再開します。何らかの理由（OOM、再起動、セッションのクローズ）で中断された実行も同じ方法で再開します — 同一の `atlas bench` コマンドを再実行するだけです。

## パフォーマンス

### V3 パイプラインに数分かかる

これは T2 ファイルでは正常な動作です。V3 パイプラインは複数の LLM コールを行います:
- **プローブのみ（最良ケース）:** 約 10-15 秒（1 回の生成 + 1 回のスコアリング + 1 回のテスト）
- **Phase 1 生成:** 約 1-2 分（PlanSearch + DivSampling + スコアリング）
- **Phase 3 修復:** 約 2-5 分（PR-CoT + Refinement、必要な場合）

より高速な（ただし品質は低い）結果を得るには:
- ファイルを 10 行未満に保つ（T1 のまま、V3 なし）— 認識されるコード拡張子は 10 行以上で複雑さに関わらず T2 になります
- ロジックの複雑さを減らす（関数や制御フローを少なく）
- V3 は本当に必要な場合にのみ起動します — シンプルなファイルは即座に書き込まれます

### RAM 使用量が高い

**症状:** システムが遅くなるか、サービスが OOMKilled される。

**想定 RAM 使用量:**
- llama-server: 約 8 GB（モデルは VRAM 内、RAM 使用は最小）
- geometric-lens: 約 200 MB（PyTorch ランタイム + モデル）
- v3-service: 約 150 MB（PyTorch なし: パースとオーケストレーションのみ）
- atlas-endpoint: 上限 256 MiB（`ATLAS_PROXY_MEM` で設定）

**合計:** 約 500 MB RAM + 8.2 GB VRAM。システム RAM が 14 GB 未満の場合、他のサービスとメモリが競合する可能性があります。

---

## ヘルプを得る

ここに問題が記載されていない場合:
1. サービスログを確認: `docker compose logs <service-name>`
2. エンドポイントのヘルスを確認: `curl http://localhost:8090/health`
3. すべての環境変数については [CONFIGURATION.md](../../guides/CONFIGURATION.md) をご覧ください
4. [GitHub](https://github.com/inferstep/ATLAS/issues) で Issue を作成してください
