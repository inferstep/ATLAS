<!-- source: docs/guides/TROUBLESHOOTING.md synced-through: 175f5a2e58eff2ed27b1fcb332122503a772ab43 -->
> **[English](../../guides/TROUBLESHOOTING.md)** | **简体中文** | **[日本語](../ja/TROUBLESHOOTING.md)** | **[한국어](../ko/TROUBLESHOOTING.md)**

> ℹ️ **译者注：** 若本译文与英文原版 ([TROUBLESHOOTING.md](../../guides/TROUBLESHOOTING.md)) 有出入，以英文原版为准。


# ATLAS 故障排除指南

常见问题与解决方案，按服务分类。

---

## 快速诊断

先运行 `atlas doctor`，再使用 Compose 状态和日志定位问题：

```bash
atlas doctor
docker compose ps
docker compose logs --tail 50
```

`atlas doctor` 会同时检查主机、配置和服务健康状况，因此是首选的第一项诊断。`docker compose ps` 用于识别启动失败的服务，日志则提供下一层细节。只有当初步结果指向推理后端时，才使用硬件专用检查：

| 后端 | 诊断命令或检查项 |
|---|---|
| NVIDIA CUDA | `nvidia-smi` |
| AMD ROCm | 运行 `rocm-smi` 并确认 `/dev/kfd` 存在。 |
| Apple Silicon / Metal | 运行 `atlas doctor`；如果原生服务器未监听，请按照 [SETUP_MACOS.md](../../guides/SETUP_MACOS.md#troubleshooting) 中的说明启动 `./scripts/install/atlas-llama-macos.sh`，并检查其前台启动器输出。 |
| Vulkan | 确认 `/dev/dri` 存在，然后运行 `docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml exec llama-server vulkaninfo --summary`。 |
| 纯 CPU | 确认 `deploy/compose/docker-compose.vulkan.yml` 和 `deploy/compose/docker-compose.cpu.yml` 覆盖层已启用。`atlas doctor` 不应仅因没有 GPU 而失败，而应发出警告并成功退出。 |

逐服务的健康检查 curl 命令见 [SETUP.md § 验证安装](SETUP.md#验证安装)。用 `atlas doctor` 检查端点（atlas-endpoint）的状态。要手动检查，请运行以下命令：
```bash
curl -s http://localhost:8090/health
```

响应为 `{"status":"ok","session_store":"ok"}` 或 `{"status":"degraded","session_store":"store_off"}`。`degraded` 表示会话存储已停止，此时端点仍会响应。在引擎不健康期间，`GET /ready`（`http://localhost:8090/ready`）返回 503。

---

## 找到你的错误

精确的错误字符串与症状，映射到对应的条目。

| 你看到的 | 前往 |
|---|---|
| `no kernel image is available for execution on the device` —— NVIDIA GPU | [`no kernel image is available for execution on the device` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `no kernel image is available for execution on the device` —— AMD GPU | [AMD GPU "不受 ROCm 支持"，但你想试试…](#amd-gpu-不受-rocm-支持但你想试试rocm-上的-no-kernel-image) |
| `invalid device function` 或 `nvcc fatal: unsupported gpu architecture` | [`no kernel image…` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `libnvidia-ml.so.1: cannot open shared object file` | [libnvidia-ml.so.1 条目](#libnvidia-mlso1-cannot-open-shared-object-file) |
| 容器看不到 GPU；模型跑在 CPU 上 | [容器中未检测到 GPU](#容器中未检测到-gpu) |
| `/dev/kfd: no such file or directory` | [未检测到 AMD GPU (ROCm)](#未检测到-amd-gpu-rocm) |
| `/dev/kfd` 上的 `Permission denied` | [检测到 AMD GPU 但 Docker 无法访问](#检测到-amd-gpu-但-docker-无法访问) |
| `error: AMDGPU target 'gfx1201' is not supported` | [RDNA4 —— 需要 ROCm 7.x](#rdna4rx-9070--9070-xtgfx1200--gfx1201-需要-rocm-7x) |
| ROCm 镜像拉取超时 / 被限流 | [ROCm 容器无法拉取 `rocm/rocm-terminal`](#rocm-容器无法拉取-rocmrocm-terminal) |
| `docker compose build` 因 CUDA 错误失败 | [首次构建失败（找不到 CUDA）](#首次构建失败找不到-cuda) |
| `RPC failed; curl 56` / `early EOF` / `fetch-pack: invalid index-pack output` | [llama.cpp 克隆超时](#llamacpp-克隆超时) |
| `error loading model: unknown (model) architecture '…'` | [重建 llama.cpp](#重建-llamacpp新模型架构或补丁漂移) |
| `error: patch failed:` / `patch does not apply` | [重建 llama.cpp](#重建-llamacpp新模型架构或补丁漂移) |
| 挂载卷 / 模型文件权限被拒绝（Fedora/RHEL） | [SELinux 阻止容器访问](#selinux-阻止容器访问fedorarhel) |
| 启动时 `address already in use` | [端口冲突](#端口冲突) |
| "fitting params to device memory" 之后出现 CUDA 分配错误 | [模型 + KV 缓存放不进 GPU](#模型--kv-缓存放不进-gpu启动失败或生成速度慢-5-倍) |
| 生成约 2 tok/s，llama-server 占满多个 CPU 核心 | [模型 + KV 缓存放不进 GPU](#模型--kv-缓存放不进-gpu启动失败或生成速度慢-5-倍) / [模型在 CPU 而非 GPU 上加载](#模型在-cpu-而非-gpu-上加载) |
| 下载前估算模型能否放下 | [我的 GPU 能放下什么？](#我的-gpu-能放下什么) |
| 启动时 `failed to load model` | [模型文件未找到](#模型文件未找到) |
| llama-server 崩溃 / 被 OOMKill，显存接近 100% | [显存不足](#显存不足) |
| 工具调用上出现 `unexpected end of JSON` | [上下文窗口过小](#上下文窗口过小) |
| `_curses.error: addwstr() returned ERR` | [Curses 底行 `addwstr() returned ERR`](#curses-底行-addwstr-returned-err) |
| 系统卡顿、服务被 OOMKill | [内存使用过高](#内存使用过高) |

---

## Docker / Podman 问题

### 容器中未检测到 GPU

**现象：** llama-server 容器启动但模型在 CPU 上加载（非常慢，约 2 tok/s）。主机上 `nvidia-smi` 能看到 GPU 但容器内无法访问。

**解决方法：** 安装 NVIDIA Container Toolkit：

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

验证容器内 GPU 是否可见：
```bash
# Docker
docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d nvidia-smi

# Podman
podman run --rm --device nvidia.com/gpu=all nvidia/cuda:12.0.0-base-ubuntu22.04@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d nvidia-smi
```

### `libnvidia-ml.so.1: cannot open shared object file`

**现象：** `docker compose up` 期间，llama-server 失败并报：

```
nvidia-container-cli: initialization error: load library failed:
libnvidia-ml.so.1: cannot open shared object file: no such file or directory
```

**含义：** 主机有 NVIDIA *内核模块*（所以 `nvidia-smi` 能用），但*用户态驱动库*不在容器工具包期望的位置。在 RHEL/Rocky/Alma 最小安装上，`nvidia-driver-cuda-libs` 包默认不会被带入；在 Debian/Ubuntu 上，问题通常是驱动升级后 `ldconfig` 缓存过期。

**修复顺序** —— 依次尝试，当 `docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d nvidia-smi` 能用时停止：

1. **刷新 ldconfig + 重启 docker：**
   ```bash
   sudo ldconfig
   sudo systemctl restart docker
   ```

2. **RHEL 9 —— 添加 CUDA 仓库 + 安装 open-dkms 模块**：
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

   **Rocky/Alma/CentOS Stream 9** —— 同上，但把 `subscription-manager` 那一行替换为：
   ```bash
   sudo dnf config-manager --set-enabled crb
   ```

   > 注意：`nvidia-driver-cuda-libs` 包只有在添加了 NVIDIA CUDA 仓库之后才存在。RHEL 9 自带的 `BaseOS`/`AppStream` 仓库不含 NVIDIA 包。Blackwell GPU（RTX 5060/70/80/90）**必须**使用 `nvidia-driver:open-dkms` 模块；更老的 GPU open 和专有驱动都可以。

3. **Ubuntu/Debian —— 安装匹配的用户态库：**
   ```bash
   DRV_MAJOR=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | cut -d. -f1)
   sudo apt install -y libnvidia-compute-${DRV_MAJOR}
   sudo ldconfig && sudo systemctl restart docker
   ```

4. **生成 CDI 规范：**
   ```bash
   sudo mkdir -p /etc/cdi
   sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml
   docker run --rm --device=nvidia.com/gpu=all nvidia/cuda:12.0.0-base-ubuntu22.04@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d nvidia-smi
   ```

`atlas-bootstrap.sh` 脚本现在会自动运行第 1、2 步（自动区分 RHEL/Rocky/Alma 与 subscription 路径）和第 4 步。第 3 步在 Debian/Ubuntu 上会通过与运行中驱动版本匹配的 `libnvidia-compute-NN` 自动处理。

### 未检测到 AMD GPU (ROCm)

**现象：** 在明明装有 AMD GPU 的主机上，`atlas tier` 说 "no GPU detected"，或者 `docker compose up` 因 `/dev/kfd: no such file or directory` 失败。

**含义：** `amdgpu` 内核驱动没有以计算支持（`kfd` —— Kernel Fusion Driver —— 子模块）加载。仅用于显示的 `amdgpu` 加载不会暴露 `/dev/kfd`。

**修复顺序：**

1. **确认驱动已加载且 `/dev/kfd` 存在：**
   ```bash
   lsmod | grep amdgpu       # should print amdgpu + amdkfd
   ls -l /dev/kfd            # should print a character-device entry
   ls -l /dev/dri/render*    # should print one or more render nodes
   ```

2. **安装 ROCm + 内核驱动（如果 /dev/kfd 缺失）：**
   - **RHEL 9 / Rocky / Alma：**
     ```bash
     sudo dnf install -y https://repo.radeon.com/amdgpu-install/6.2/rhel/9.4/amdgpu-install-6.2.60200-1.el9.noarch.rpm
     sudo amdgpu-install --usecase=dkms,rocm
     sudo reboot   # required — the kernel module needs a fresh boot
     ```
   - **Ubuntu/Debian：** 按[官方 AMD 安装指南](https://rocm.docs.amd.com/projects/install-on-linux/)针对你发行版的步骤操作。典型流程是添加 AMDGPU 仓库后运行 `amdgpu-install --usecase=dkms,rocm`。

3. **重启后，确认 `rocm-smi` 能看到 GPU：**
   ```bash
   rocm-smi --showproductname --showmeminfo vram
   ```

### 检测到 AMD GPU 但 Docker 无法访问

**现象：** `atlas doctor` 报告 "AMD GPU detected but Docker can't reach `/dev/kfd`"，或 ROCm 容器在 `/dev/kfd` 上因 `Permission denied` 失败。

**含义：** 运行 Docker 的用户不在 `render` 和/或 `video` 组中。ROCm 用这些组来控制对 `/dev/kfd` 和 `/dev/dri/render*` 的访问。

**解决方法：**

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

### AMD GPU "不受 ROCm 支持"，但你想试试（ROCm 上的 `no kernel image`）

**现象：** `rocm-smi` 能报告你的 GPU，但 `rocminfo` 不能；或者 HIP 内核失败并报 "no kernel image is available for execution on the device"。（NVIDIA 上的同一错误见 [CUDA 条目](#no-kernel-image-is-available-for-execution-on-the-device-cuda)。）

**含义：** llama.cpp 的 HIP 内核编译时的 `gfx` 目标不包含你的 GPU。ROCm 长期以来的惯例是把较老的消费级 GPU 从官方支持中移除，但用正确的覆盖仍能让它们工作。

**解决方法：** 通过 `ATLAS_HSA_OVERRIDE_GFX_VERSION` 在运行时强制一个兼容的 gfx 版本。常见覆盖值（标准的显卡→gfx 对照表见 [SETUP.md § AMD GPU 目标](SETUP.md#amd-gpu-目标-dockerfilerocm)）：

| 你的 GPU | 设置 `ATLAS_HSA_OVERRIDE_GFX_VERSION=` |
|---|---|
| RDNA1 (RX 5700 XT / 5500 XT) | `10.3.0`（让它看起来像 RDNA2 / gfx1030） |
| Vega 56/64 (gfx900) | `9.0.0`（通常已受支持，很少需要覆盖） |
| Polaris (RX 580/590, gfx803) | `8.0.3`（深度覆盖；效果因卡而异） |

把该变量写进 `.env`，它会经由 compose override 传进容器环境：

```bash
echo "ATLAS_HSA_OVERRIDE_GFX_VERSION=10.3.0" >> .env
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d --force-recreate llama-server
```

如果这个方法在一张此前不受支持的卡上对你有效，请在 [Hardware reports](https://github.com/inferstep/ATLAS/discussions/categories/hardware-reports) 留言 —— 社区验证过的覆盖值会进入下一个版本的文档。

### RDNA4（RX 9070 / 9070 XT，gfx1200 / gfx1201）—— 需要 ROCm 7.x

**现象：** `docker compose ... build llama-server` 构建失败并报 `error: AMDGPU target 'gfx1201' is not supported` 之类的错误，或容器启动后立即因 HIP 初始化错误退出。

**含义：** 默认的 ROCm 基础镜像（`rocm/dev-ubuntu-22.04:6.2-complete`）早于 RDNA4。gfx1200 和 gfx1201 编译器目标是 ROCm 7.0 加入的 —— 完整的受支持硬件列表见 [ROCm 兼容性矩阵](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html)。

**解决方法：** 构建前把 `ATLAS_ROCM_TAG` 设为一个 ROCm 7.x 标签：

```env
# Add to your .env
ATLAS_ROCM_TAG=7.2.3-complete
ATLAS_GFX_TARGET=gfx1201   # gfx1200 for RX 9070, gfx1201 for RX 9070 XT
```

然后重新构建并拉起整个栈：

```bash
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d
```

**重要：不要为 gfx1200/gfx1201 设置 `ATLAS_HSA_OVERRIDE_GFX_VERSION`。** ROCm 7.0+ 原生支持这些目标；在 Docker 内覆盖 GFX 版本会导致编译出的内核与运行时目标不匹配，从而崩溃。保持 `ATLAS_HSA_OVERRIDE_GFX_VERSION` 未设置（默认）。

### ROCm 容器无法拉取 `rocm/rocm-terminal`

**现象：** `atlas doctor` 的 ROCm 检查在镜像拉取处超时，或 `docker compose -f ... -f deploy/compose/docker-compose.rocm.yml pull` 在 `llama-server` 构建上失败。

**含义：** ROCm 镜像很大（约 2 GB），且 Docker Hub 对匿名拉取限流。

**解决方法：** 登录认证（免费的 Docker Hub 账号有更高的限流额度）并预拉取 doctor 检查用的镜像，或在低峰时段重试：

```bash
docker login
docker pull rocm/rocm-terminal:6.4@sha256:72b323c5d56c511ea75f7353d0fee04e637390dd4874d414020284627a658014
```

doctor 和安装脚本使用此镜像进行 ROCm 检查。设置 `ATLAS_ROCM_TAG` 不会改变此镜像。该设置指定的是运行推理的 llama-server ROCm 构建的*构建基础*镜像（`rocm/dev-ubuntu-*`）：

```bash
ATLAS_ROCM_TAG=6.2-complete docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
```

### 更新 GPU 检查镜像

`atlas doctor` 和 `scripts/atlas-bootstrap.sh` 用版本和 digest 指定每个 GPU 检查镜像，因此所有用户使用的镜像都相同。doctor 的 Vulkan 检查在运行时还会安装 Ubuntu 软件包。digest 不会固定这些软件包，因此它们的版本可能会变化。

更新 digest 的步骤：

1. 查看每个带版本的标签：

   ```bash
   docker buildx imagetools inspect nvidia/cuda:12.0.0-base-ubuntu22.04
   docker buildx imagetools inspect rocm/rocm-terminal:6.4
   docker buildx imagetools inspect ubuntu:22.04
   ```

2. 检查平台。如果镜像有 `Manifests` 列表，请查看 `Platform` 行，并忽略 `unknown/unknown`。NVIDIA 和 Ubuntu 镜像必须有 `linux/amd64` 和 `linux/arm64`。AMD 镜像没有该列表。要查看它的 `architecture`（`amd64`）和 `os`（`linux`），请运行 `docker buildx imagetools inspect rocm/rocm-terminal:6.4 --format '{{json .Image}}'`。
3. 复制最上层的 `Digest`，而不是 `Manifests` 列表中的 digest。
4. 把新的 digest 写入 `atlas/commands/doctor.py`。对于 NVIDIA 和 AMD，还要写入 `scripts/atlas-bootstrap.sh`，以及四份 `TROUBLESHOOTING.md` 指南（`docs/guides/`、`docs/lang/ja/`、`docs/lang/ko/` 和 `docs/lang/zh-CN/`）中的命令。
5. 运行 `python -m pytest tests/infrastructure/supply/test_dependency_pinning.py`。该测试检查 doctor 和安装脚本是否使用相同的镜像。

### 首次构建失败（找不到 CUDA）

**现象：** `docker compose build` 在 llama-server 编译过程中出现 CUDA 相关错误。

**解决方法：** llama-server 的 Dockerfile 在 `nvidia/cuda:12.9.0-devel` 基础镜像中构建 llama.cpp（该镜像在 `services/inference/Dockerfile.v31` 中按 digest 固定），因此构建时不需要主机 GPU 访问即可使用 CUDA 头文件。常见的构建失败原因：
1. 磁盘空间不足（构建产物需要约 5GB）
2. 下载 CUDA 基础镜像或克隆 llama.cpp 时的网络问题
3. Podman 非 root 构建可能因权限问题失败 —— 尝试 `podman-compose build` 加上 `--podman-build-args="--format docker"`

### llama.cpp 克隆超时

**现象：** 构建卡在 `llama-server builder 3/3` 阶段，最终失败并报：

```
error: RPC failed; curl 56 OpenSSL SSL_read: Connection timed out, errno 110
fatal: early EOF
fatal: fetch-pack: invalid index-pack output
```

**原因：** llama.cpp 的完整 git 历史很大（约 1 GB），获取（fetch）对不稳定/慢速网络很敏感。短暂的停顿会导致 SSL 读取超时，整个传输随之中止。

**解决方法：** `services/inference/Dockerfile.v31` 使用 `git init` + 对单个固定修订（`LLAMA_CPP_REV`）的 `--depth 1` fetch —— 从而避开约 1 GB 的完整历史传输 —— 并配合 `http.postBuffer=524288000` 与 `http.lowSpeedLimit/Time`，以便在连接死掉时快速失败。如果问题反复出现：

1. 重试构建 —— 瞬时的网络抖动是常事，尤其在家用网络上。
2. 如果重试一直失败，先在主机上预取固定的修订，再调整 Dockerfile 以 COPY 它。快速配方：
   ```bash
   REV=$(grep -m1 'ARG LLAMA_CPP_REV=' services/inference/Dockerfile.v31 | cut -d= -f2)
   git init /tmp/llama.cpp && cd /tmp/llama.cpp
   git remote add origin https://github.com/ggml-org/llama.cpp
   git fetch --depth 1 origin "$REV" && git checkout FETCH_HEAD
   # then edit Dockerfile.v31 to COPY from /tmp/llama.cpp instead of fetching
   ```
3. GHCR 上预构建的 llama-server 镜像完全跳过这一步 —— 直接拉取而非构建。

### 重建 llama.cpp（新模型架构，或补丁漂移）

开发者维护任务。两种触发情形会落到这里：

- **投入的新模型加载失败**，报 `error loading model: unknown (model) architecture 'gemma4'` —— 固定的 llama.cpp 版本早于该架构。
- **构建失败**，报 `error: patch failed: tools/server/server-context.cpp:NN` / `patch does not apply` —— 上游已漂移过固定的 SHA。

用包含新架构的 llama.cpp 提交重新构建：

```bash
docker compose build --build-arg LLAMA_CPP_REV=<sha> llama-server
docker compose up -d llama-server --no-deps
```

修改固定版本和补丁见 [TROUBLESHOOTING.md § Rebuilding llama.cpp (new model architecture)](../../guides/TROUBLESHOOTING.md#rebuilding-llamacpp-new-model-architecture)。

### SELinux 阻止容器访问（Fedora/RHEL）

**现象：** 容器无法读取挂载的卷，模型文件权限被拒绝。

**解决方法：**
```bash
# Allow container access to model directory
chcon -Rt svirt_sandbox_file_t ~/models/

# Or add :Z flag to volume mounts (Docker Compose handles this)
```

### 端口冲突

**现象：** `docker compose up` 因某端口 "address already in use" 而失败。

**解决方法：** 检查占用端口的进程，然后停止它或更改 `.env` 中的 ATLAS 端口：
```bash
# Find what's using port 8080
lsof -i :8080

# Change port in .env
ATLAS_LLAMA_PORT=8081    # Different port for llama-server
```

所有端口均可通过 `.env` 配置。参见 [CONFIGURATION.md](../../guides/CONFIGURATION.md)。

---

## llama-server 问题

### `no kernel image is available for execution on the device` (CUDA)

**适用范围：** 比 Blackwell 更早的 NVIDIA GPU —— RTX 40xx（Ada）、RTX 30xx（Ampere）、RTX 20xx / T4（Turing）、GTX 10xx（Pascal）、V100/A100/H100/L4 —— 运行预构建的 `ghcr.io/inferstep/atlas-llama` 镜像时。同源错误 `invalid device function`（运行时）和 `nvcc fatal: unsupported gpu architecture`（本地构建）成因相同。（AMD 上的同一错误见 [ROCm 条目](#amd-gpu-不受-rocm-支持但你想试试rocm-上的-no-kernel-image)。）

**含义：** 发布的 CUDA 镜像只针对计算能力 `120;121`（仅 Blackwell）编译。llama-server 二进制不包含更早架构的 GPU 内核，其内嵌的 PTX（`compute_121`）无法向下 JIT 编译，因此第一次 CUDA 内核启动就会失败。这是镜像/GPU 不匹配，不是驱动或显存问题。

**先检查：**
```bash
# Your GPU's compute capability (8.9 = Ada, 8.6 = Ampere, 7.5 = Turing, 12.0 = Blackwell)
nvidia-smi --query-gpu=name,compute_cap --format=csv
# What the image was built for (Blackwell-only image prints sm_120/sm_121)
docker run --rm --entrypoint bash ghcr.io/inferstep/atlas-llama:latest \
  -c 'grep -ao "sm_[0-9]*" /usr/local/bin/llama-server | sort -u'
```
如果你的计算能力低于 12.0，而镜像只列出 `sm_120`/`sm_121`，那么本条目适用。

**解决方法 —— 针对你的架构重建推理镜像**（一次性，约 30-75 分钟；只重建 llama-server，其他服务继续使用 GHCR 镜像）。把计算能力去掉小数点（`8.6` -> `86`）：
```bash
docker compose build --build-arg CUDA_ARCH=86 llama-server
docker compose up -d --no-deps llama-server
```
多块 GPU / 追求可移植性：传入分号分隔的列表，例如 `--build-arg CUDA_ARCH="75;86;89"`。完整架构表：[SETUP.md § CUDA 计算能力](SETUP.md#cuda-计算能力-dockerfilev31)。

**验证：**
```bash
docker compose logs llama-server | tail -20   # model loads, no CUDA errors
curl -s localhost:8080/health                  # {"status":"ok"}
```

**仍然失败：** 确认容器确实在运行你重建的镜像（`docker compose images llama-server` —— `docker compose pull` 可能已把它覆盖；固定 `ATLAS_IMAGE_TAG` 或重新构建）。Pascal（`60`/`61`）及更老的卡受上游 llama.cpp CUDA 支持所限 —— Vulkan 镜像（`deploy/compose/docker-compose.vulkan.yml`）是回退方案。若仍不行，请附上 `nvidia-smi` 输出和 llama-server 日志的前 50 行提交 issue。

### 模型在 CPU 而非 GPU 上加载

**现象：** 生成速度约 2 tok/s。`nvidia-smi` 未显示 llama-server 使用 GPU。

**解决方法：** 确保设置了 `-ngl 99`（`--n-gpu-layers`，将所有层卸载到 GPU）。Docker Compose 中由入口点默认设置。裸机部署时，请检查启动命令：
```bash
ps aux | grep llama-server | grep -e '-ngl' -e 'n-gpu-layers'
```

如果使用 Docker，请确保已配置 NVIDIA 容器运行时（参见上方 GPU 章节）。

**预期性能：** 吞吐量取决于模型、量化方式和语法模式。

### 模型 + KV 缓存放不进 GPU（启动失败，或生成速度慢 5 倍）

**现象（当前 entrypoint）：** llama-server 在启动时于 "fitting params to device memory" 之后立即因 CUDA 分配错误退出。

**现象（没有 `--fit off` 的旧 entrypoint）：** 服务器*能启动*，`nvidia-smi` 也显示模型已加载，但生成速度只有预期的几分之一，llama-server 进程占用多个 CPU 核心（`top` 显示 400–800%），其主机 RSS 持有数 GB 的模型权重 —— llama.cpp 的内存自动适配器悄悄把部分层移到了 CPU。

**原因：** 模型权重 + KV 缓存（`ATLAS_CTX_SIZE` × `PARALLEL` slot 数 × 每层 KV 维度）+ 计算缓冲区（约 `ATLAS_UBATCH` × 隐藏维度 × 280 字节）超过了显存。这些预算因模型而异 —— 为一个模型调好的配置，换到 KV 几何结构不同的另一个模型上可能溢出。

**解决方法：** 按此模型 + GPU 调整运行时大小并重建容器：
```bash
atlas tier fit --write
docker compose up -d llama-server --no-deps --force-recreate
```
`atlas tier fit` 读取 GGUF 头和 GPU 显存，求解出完全在 GPU 上运行的最大配置（参见 [CLI.md § atlas tier fit](../../reference/CLI.md#atlas-tier-fit)）。ATLAS 以 `--fit off` 运行 llama-server，因此放不下的配置会在启动时明确失败，而不是部分悄悄跑在 CPU 上。

如果 `atlas tier fit` 报告 **DOES NOT FIT**，说明模型本身对这张卡太大了 —— 输出会给出能放下的最大量化文件大小。按优先级：

1. **改用同一模型更小的量化**（例如用 Q4_K_M 代替 Q6_K —— 在 16 GB 显存以下通常是质量/GiB 的最佳取舍）。
2. **减少并行 slot**：`atlas tier fit --slots 1 --write` 可以释放每 slot 的 KV 最小占用（单流使用不受影响）。
3. **选择更小的模型。** 见下方尺寸表。

### 我的 GPU 能放下什么？

下载前的粗略规则：在默认的 4 slot 下，满足以下条件的 GGUF 可以从容放下

```
file size  ≤  VRAM − ~4.5 GiB
```

（这约 4.5 GiB 覆盖 4 × 8k 上下文的最小 KV 缓存、计算缓冲区，以及约 1.9 GiB 的 CUDA 固定开销）。使用 `--slots 1` 时，余量缩小到大约 `VRAM − 3 GiB`。滑动窗口模型（Gemma 类）需要的比这少；该规则按全注意力模型估算。

| 显存 | GGUF 文件大小（4 slot） | GGUF 文件大小（1 slot） | 典型模型 |
|------|--------------------------|--------------------------|----------------|
| 8 GB | ≤ 约 3 GiB | ≤ 约 4.5 GiB | 3–4B Q4–Q6, 7–8B Q2–Q3 |
| 12 GB | ≤ 约 7 GiB | ≤ 约 8.5 GiB | 7–9B Q4–Q6, 12B Q3–Q4 |
| 16 GB | ≤ 约 11 GiB | ≤ 约 12.5 GiB | 9B Q6–Q8, 12–14B Q4–Q6 |
| 24 GB | ≤ 约 19 GiB | ≤ 约 20.5 GiB | 14B Q8, 27–32B Q4 |

HuggingFace 模型页面会列出每个量化的文件大小 —— 下载前请对照此表。该表只是下载前的估算；文件落盘后，`atlas tier fit /path/to/model.gguf` 才是权威答案（它读取模型真实的 KV 几何结构，预算可能向任一方向相差数 GB）。`atlas onboard` 也会自动打印同样的适配结果。

### 模型文件未找到

**现象：** llama-server 立即退出，报错 "failed to load model" 或类似信息。

**解决方法：** 检查模型路径：
```bash
# Docker Compose — model must be in ATLAS_MODELS_DIR (default: ./models/)
ls -la "models/$ATLAS_MODEL_FILE"

# Bare metal — check ATLAS_MODELS_DIR + ATLAS_MODEL_FILE
ls -la "$ATLAS_MODELS_DIR/$ATLAS_MODEL_FILE"
```

文件名必须与 `.env` 中必填的 `ATLAS_MODEL_FILE` 选择匹配。

### 显存不足

**现象：** llama-server 启动后不久崩溃或被 OOMKill。`nvidia-smi` 显示显存接近 100%。

**解决方法：** 请确保：
1. 没有其他 GPU 进程在运行（`nvidia-smi` —— 检查其他 CUDA 进程）
2. 你有 16GB+ 显存
3. 运行时已按你的模型 + GPU 调整大小：`atlas tier fit --write`（不要把 `ATLAS_CTX_SIZE` 提高到它推荐的值之上）

```bash
# Kill other GPU processes if needed
nvidia-smi --query-compute-apps=pid --format=csv,noheader | xargs -I{} kill {}
```

### 上下文窗口过小

**现象：** 工具调用参数被截断。

**解决方法：** 每 slot 的上下文（`ATLAS_CTX_SIZE` ÷ `ATLAS_PARALLEL_SLOTS`，compose 默认 65536 ÷ 2 = 每 slot 32k）可能对当前任务太小。`atlas tier fit` 会显示你的 GPU 支持的最大预算。请检查：
```bash
# Docker Compose
grep CTX_SIZE .env

# Bare metal
ps aux | grep llama-server | grep ctx-size
```

---

**关于 3.x 版本：** 3.x 版本还运行 atlas-proxy（一个 Agent 循环）和 sandbox（一个代码执行服务）。4.0 版本删除了这两个服务。要回到 3.1.x，请参见 [OPERATIONS.md § An upgrade from 3.1.x](../../guides/OPERATIONS.md#an-upgrade-from-31x)。

---

## V3 Pipeline 问题

本节只适用于 `ATLAS_EVIDENCE_CHAIN=true` 的情况。此时端点会调用 V3 服务。

### Curses 底行 `addwstr() returned ERR`

**现象：** 你的 curses 程序在运行时崩溃，报 `_curses.error: addwstr() returned ERR`，但 ATLAS 报告该编辑通过了 V3 验证。

**发生了什么：** 向 curses 窗口的最后一个单元格（row=LINES-1 或 column=COLS-1）写入，按 curses 的文档化行为会返回 ERR。`interactive_lint` 会拒绝在那里写入却没有 `try/except curses.error` 包裹的候选，因此 V3 必须找到带包裹的变体才能通过。惯用的修法：
```python
try:
    stdscr.addstr(curses.LINES - 1, 0, border)
except curses.error:
    pass  # writing the bottom-right cell errors; benign
```

**怎么做：** 如果 V3 自己合成不出这个包裹，明确告诉模型：*"wrap the addstr call at line N in `try: ... except curses.error: pass`."* 检查 `docker compose logs v3-service | grep interactive_lint` 确认 lint 门控触发了。

---

## 性能问题

### V3 Pipeline 需要几分钟

对于 T2 文件来说这是正常的。V3 pipeline 会进行多次 LLM 调用：
- **仅探测（最佳情况）：** 约 10-15 秒（1 次生成 + 1 次评分 + 1 次测试）
- **Phase 1 生成：** 约 1-2 分钟（PlanSearch + DivSampling + 评分）
- **Phase 3 修复：** 约 2-5 分钟（PR-CoT + Refinement，如果需要）

如需更快（但质量较低）的结果：
- 保持文件不足 10 行（维持 T1，不触发 V3）—— 可识别的代码扩展名达到 10 行以上时，无论复杂度如何都会归入 T2
- 降低逻辑复杂度（减少函数、控制流）
- V3 仅在确实需要时才触发 —— 简单文件会立即写入

### 内存使用过高

**现象：** 系统变得卡顿或服务被 OOMKill。

**预期内存使用：**
- llama-server：约 8 GB（模型在显存中，仅占少量系统内存）
- v3-service：约 150 MB（不含 PyTorch：仅解析与编排）
- atlas-endpoint：上限 256 MiB（由 `ATLAS_PROXY_MEM` 设置）

**总计：** 约 500 MB 系统内存 + 8.2 GB 显存。如果你的系统内存不足 14 GB，其他服务可能会争夺内存。

---

## 获取帮助

如果你的问题未在此列出：
1. 查看服务日志：`docker compose logs <service-name>`
2. 检查端点的健康状态：`curl http://localhost:8090/health`
3. 参见 [CONFIGURATION.md](../../guides/CONFIGURATION.md) 了解所有环境变量
4. 在 [GitHub](https://github.com/inferstep/ATLAS/issues) 上提交 issue
