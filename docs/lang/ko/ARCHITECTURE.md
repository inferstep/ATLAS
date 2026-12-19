<!-- source: docs/reference/ARCHITECTURE.md synced-through: 7bb86537fd98a8ed6bc63d551502482c722aa60a -->
> **[English](../../reference/ARCHITECTURE.md)** | **[简体中文](../zh-CN/ARCHITECTURE.md)** | **[日本語](../ja/ARCHITECTURE.md)** | **한국어**

# ATLAS 아키텍처

ATLAS의 시스템 아키텍처입니다. 2계층 설계입니다. 바깥쪽 엔드포인트(atlas-endpoint)는 코딩 클라이언트와 모델 사이에서 OpenAI Chat Completions 인터페이스를 제공합니다. 안쪽 V3 파이프라인은 켰을 때만 다양한 코드 후보를 생성하고 선택합니다.

---

## 1. 시스템 개요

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

서비스는 Docker Compose(권장)를 통해 컨테이너로 실행되거나, 베어메탈에서 로컬 프로세스로 실행됩니다. GPU를 사용하는 것은 llama-server뿐입니다. 나머지는 모두 CPU에서 돌아갑니다.

터미널 인터페이스 **atlas-tui**(Bubbletea)는 엔드포인트용 선택적 디버그 도구입니다. 엔드포인트의 `/events`를 읽어 단계와 이벤트를 보여 줍니다. `/chat`으로 테스트 메시지 하나를 보낼 수 있습니다([CLI.md § Send a test message in the terminal interface](../../reference/CLI.md#send-a-test-message-in-the-terminal-interface)). 직접 빌드하고 실행합니다([CLI.md § The terminal interface](../../reference/CLI.md#the-terminal-interface)).

클라이언트는 `/v1/chat/completions`(OpenAI Chat Completions 형식)를 사용합니다(§3 참고). 계약은 [API.md](../../reference/API.md)에 문서화되어 있습니다.

### 1.1 지원 가속기

llama-server는 GPU를 사용하는 유일한 서비스입니다. 다른 모든 ATLAS 서비스는 CPU에서 돌아갑니다(atlas-endpoint는 Go, v3-service와 geometric-lens는 Python). 덕분에 다중 백엔드 표면이 작게 유지됩니다 — 새 가속기를 추가한다는 것은 파이프라인을 변경하는 것이 아니라 새 Dockerfile + 엔트리포인트 환경 변수 분기를 추가하는 것을 의미합니다.

| 백엔드 | 상태 (V3.1.x) | 이미지 / 빌드 경로 | Compose 오버라이드 | 테스트된 카드 |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | 지원(Supported) (V3.1.0부터) | `services/inference/Dockerfile.v31` → `atlas-llama` | (기본값) | RTX 5060 Ti 16GB (정규). 게시된 이미지는 Blackwell(컴퓨트 캐퍼빌리티 12.0/12.1) 전용으로 컴파일되어 있으며, 이전 세대는 로컬 재빌드가 필요합니다 — [SETUP.md](SETUP.md) 참고 |
| **ROCm / HIP** (AMD) | 커뮤니티 검증(Community-tested) (V3.1.1부터) | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm`, 호스트에서 빌드 (`pull_policy: build`; GHCR 이미지 없음) | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX (커뮤니티 스모크 테스트, GH #26) |
| **Metal** (Apple Silicon) | 지원 ([#32](https://github.com/inferstep/ATLAS/issues/32)) | 하이브리드: 네이티브 llama-server (Metal) + 나머지는 Docker (macOS는 컨테이너로 GPU 패스스루 불가) | `deploy/compose/docker-compose.macos.yml` | M 시리즈; ≤16 GB에서 Q4_K_M, ≥24 GB 통합 메모리에서 Q6_K |
| **Vulkan** (크로스 벤더 폴백) | 프리뷰(Preview) | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe CPU 부팅 경로 (스모크 테스트됨); 실제 GPU 검증은 아직 없음 |
| **SYCL** (Intel Arc) | 로드맵(Roadmap) — Intel Arc는 현재 `vulkan` 사용 | 미정 | 미정 | — |

**백엔드 선택은 런타임이 아니라 설치 시점에 이루어집니다.** `atlas init`는 `tier.detect_gpu()`(`atlas/commands/tier.py` 참고)를 실행해 감지된 모든 벤더 중 VRAM이 가장 큰 GPU를 고르고(`ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX`로 재정의), `.env`에 `ATLAS_BACKEND={cuda|rocm|metal|vulkan}`를 기록합니다. 패키징된 네이티브 백엔드가 있으면 감지는 그것으로 귀결됩니다: NVIDIA는 CUDA, x86_64의 AMD는 ROCm, macOS는 하이브리드 Metal 경로. 호스트용으로 패키징된 네이티브 백엔드가 없으면(Intel Arc, arm64의 AMD, 인식되지 않는 벤더) 마법사가 Vulkan 범용 폴백을 제안합니다(기본값: 예) — 이미지 하나가 AMD, Intel, Adreno, MoltenVK, lavapipe CPU 래스터라이저를 커버하며, 성능은 튜닝된 네이티브 백엔드 대비 대략 20–40% 낮습니다. 마법사가 부팅되지 않을 `.env`를 쓰는 대신 거부하는 것은 쓸 수 있는 것이 아무것도 없을 때뿐입니다. 각 백엔드는 자체 이미지를 가지므로(CUDA와 Vulkan은 GHCR에 사전 빌드되어 있고, ROCm은 첫 `up` 때 AMD 호스트에서 컴파일됨), 사용자는 모든 백엔드의 라이브러리를 담은 무거운 이미지를 실행하지 않습니다.

**자체 모델 반입(BYO model) 표면 (V3.1.1).** `atlas lens check`는 실행 중인 llama-server에 대한 저렴한 사전 점검으로, 로드된 모델이 Lens 호환인지 보고합니다. `atlas lens build --samples <path>`는 `services/geometric-lens/geometric_lens/training.py`를 감싸 모델의 네이티브 임베딩 차원에 맞춰 새로운 C(x)(`cost_field.pt`) **그리고** G(x)(XGBoost) 아티팩트를 학습시킵니다. 이 둘을 함께 쓰면 사용자가 lens 코드를 포크하지 않고도 기본이 아닌 GGUF를 갈아 끼울 수 있습니다 — C(x) 생성자가 임의의 `input_dim`을 받기 때문에, 모델마다 바뀌는 것은 학습된 가중치뿐입니다. 사용자 대상 흐름은 [CLI.md § atlas lens](../../reference/CLI.md#atlas-lens)를 참고하세요. `atlas lens publish`(또는 통합 명령 `atlas publish`)는 아티팩트를 HuggingFace에 업로드하고 그 해시를 고정하는 레지스트리 PR을 엽니다.

**벤더 비의존적인 것**(모든 백엔드에서 동작): 문법 제약 JSON, 셀프 임베딩(`/embedding`), 레이어별 히든 스테이트, ASA 제어 벡터(백엔드와 무관하게 llama.cpp의 `control_vector_load`로 로드), KV 캐시 양자화, 엔드포인트, V3 파이프라인, Geometric Lens.

**백엔드별로 다른 것:**
- **Flash attention.** CUDA + ROCm: 완전 지원. Metal: 제한적(llama.cpp Metal 백엔드는 일부 head size에 대해 flash-attn을 지원하며, 지원되지 않으면 기본 비활성화). Vulkan: 드라이버에 따라 다름.
- **고정(pinned) 호스트 메모리.** `GGML_CUDA_NO_PINNED`는 CUDA + ROCm에 적용됩니다(HIP는 GGML 호환 계층에서 CUDA 경로를 미러링). Metal/Vulkan은 CUDA/HIP 고정 경로를 사용하지 않습니다.
- **멀티 GPU + 텐서 병렬화.** V1은 모든 백엔드에서 단일 GPU만 지원합니다. 멀티 GPU는 특정 벤더에 묶이지 않은 GH #34입니다.
- **Apple 통합 메모리.** macOS는 GPU+시스템 메모리를 공유합니다. "VRAM" 계산은 실제로는 "총 16 GB에서 OS + 앱을 뺀 것"입니다. §7 참고.

K3s 배포 경로(`scripts/install/install.sh`, `deploy/k3s/`의 매니페스트)는 V3.1.1 시점에 CUDA 전용입니다.
Kubernetes에서 ROCm을 지원하려면 `/dev/kfd`와 `/dev/dri`의 `hostPath` 마운트가 필요합니다.
`deploy/compose/docker-compose.rocm.yml`과 마찬가지로 `render`와 `video` 그룹에도 속해야 합니다.

---

## 2. 서비스

| 서비스 | 포트 | 언어 | 용도 |
|---------|------|----------|---------|
| **llama-server** | 8080 | C++ (llama.cpp) | LLM 추론(CUDA / ROCm / Metal / Vulkan; SYCL은 로드맵 — §1.1 참고), 문법 제약 JSON, 셀프 임베딩, 레이어별 residual 히든 스테이트 |
| **atlas-endpoint** | 8090 | Go | 코딩 클라이언트와 엔진 사이의 OpenAI Chat Completions 인터페이스. `/v1/chat/completions`, `/v1/models`, `/events`는 클라이언트 키가 필요하고, `/health`, `/ready`, `/version`은 필요 없습니다. §3 참고. |
| **atlas-tui** | (클라이언트) | Go | 릴리스 4.0 엔드포인트용 선택적 Bubbletea 디버그 도구. 엔드포인트의 `/events`, `/v1/models`, `/v1/chat/completions`만 호출합니다. |
| **v3-service** | 8070 | Python | V3 파이프라인 HTTP 래퍼(PlanSearch, DivSampling, PR-CoT 등). 엔드포인트는 `ATLAS_CANDIDATES=true`일 때만 호출합니다 |
| **geometric-lens** | 8099 | Python (FastAPI) | 내부 `/internal/*` 스코어링 서비스: C(x) 에너지 스코어링, G(x) XGBoost 품질 예측, 스텝별 스코어링. 선택 사항: 프로필 `lens`로 시작합니다 |

릴리스 3.x는 atlas-proxy(에이전트 루프)와 sandbox(코드 실행기)도 실행했습니다. 릴리스 4.0은 이것들을 제거합니다.

---

## 3. atlas-endpoint (바깥 계층)

atlas-endpoint는 코딩 클라이언트와 엔진(llama-server) 사이의 서버입니다. OpenAI Chat Completions 인터페이스를 제공합니다. 클라이언트가 도구와 작업 폴더를 가집니다. 엔드포인트는 도구를 실행하지 않고, 코드도 실행하지 않습니다. 모델의 응답은 도구 호출을 포함한 채 클라이언트로 돌아가고, 클라이언트가 도구를 실행합니다.

프로그램은 `services/proxy/cmd/atlas-endpoint/main.go`에, 코드는 `services/proxy/internal/endpoint/`에 있습니다. Docker Compose에서는 이미지 `atlas-proxy`가 명령 `atlas-endpoint`를 실행합니다. 인터페이스 계약은 [API.md](../../reference/API.md)에, 릴리스 4.0 설계는 [릴리스 4.0 아키텍처](../../architecture/README.md)에 있습니다.

| 라우트 | 클라이언트 키 | 역할 |
|---|---|---|
| `POST /v1/chat/completions` | 필요 | 채팅 요청을 엔진에 보내고 응답을 돌려줍니다. |
| `GET /v1/models` | 필요 | 엔진의 모델을 돌려줍니다. |
| `GET /events` | 필요 | 단계 이벤트를 스트림으로 보냅니다. atlas-tui가 이를 읽습니다. |
| `GET /health` | 불필요 | `{"status":"ok","session_store":"ok"}`를 돌려줍니다. 저장소에 쓸 수 없으면 `{"status":"degraded","session_store":"store_off"}`를 돌려줍니다. |
| `GET /ready` | 불필요 | 엔진의 상태 검사가 200을 돌려주면 200을, 그렇지 않으면 503을 돌려줍니다. |
| `GET /version` | 불필요 | 이벤트 형식 버전(`format_version`)을 돌려줍니다. |

**클라이언트 키.** 키가 필요한 라우트는 `Authorization: Bearer <key>`를 확인합니다. 엔드포인트는 키가 필요한 요청마다 키 파일을 읽습니다. 키 파일이 없거나, 비어 있거나, 서비스 토큰과 같으면 이 라우트들은 401을 돌려줍니다. `atlas key`는 키를 보여 주고, `atlas key --new`는 새 키를 만듭니다.

**세션 저장소.** 엔드포인트는 도구가 있는 각 요청(에이전트 턴)을 세션 저장소에 저장합니다. Docker Compose에서 저장소는 볼륨 `endpoint-data`에 있습니다.

**메커니즘**

| 메커니즘 | 상태 | 내용 |
|---|---|---|
| 도구 호출 형식 검사 | 켜짐 | 도구 호출의 형식을 확인합니다. 실패하면 내부에서 최대 2번 고칩니다. |
| 마스킹 | 켜짐 | 오래된 도구 결과의 본문을 한 줄로 바꾼 뒤 엔진에 보냅니다. 클라이언트와 세션 저장소는 전체 기록을 유지합니다. |
| 에이전트 슬롯 | 켜짐 | 엔진에 두 번째 슬롯이 있으면, 에이전트 턴에 엔진 슬롯을 지정합니다. |
| 세션 슬롯 | 켜짐 | 각 세션에 전용 엔진 슬롯을 줍니다. 세션은 프롬프트 캐시를 다시 쓸 수 있습니다. |
| 루프 검사 | 꺼짐 | 반복 출력과 반복 도구 호출을 멈춥니다. |
| V3 후보 | 꺼짐(`ATLAS_CANDIDATES=true`로 켬) | 검사를 통과한 응답의 코드 쓰기와 편집을 V3 서비스에 보냅니다. §4 참고. |

**설정**

| 변수 | 기본값 | 내용 |
|---|---|---|
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` | 엔진의 URL |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` | 엔진용 서비스 토큰. 파일이 없으면 엔진은 키가 필요 없습니다. |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | 클라이언트 키 파일 |
| `ATLAS_PARALLEL_SLOTS` | `1` (Docker Compose는 `2`를 넘깁니다) | 엔진 슬롯 수 |
| `ATLAS_PROXY_HOST` / `ATLAS_PROXY_PORT` | `127.0.0.1` / `8090` | 수신 주소와 포트 |
| `ATLAS_CANDIDATES` | `false` | V3 후보 스위치 |
| `ATLAS_V3_URL` | `http://localhost:8070` | V3 서비스의 URL |
| `ATLAS_V3_MODEL_CALLS` / `ATLAS_V3_CANDIDATES` / `ATLAS_V3_REPAIRS` | `40` / `6` / `2` | 채팅 요청 하나에서 V3가 쓸 수 있는 양의 상한 |

릴리스 3.x에서는 여기서 atlas-proxy가 에이전트 루프를 실행했습니다. 릴리스 4.0은 이를 제거합니다.

---

## 4. V3 파이프라인 (안쪽 계층)

엔드포인트는 `ATLAS_CANDIDATES=true`일 때만 V3를 호출합니다(기본값은 꺼짐). 이때 엔드포인트는 검사를 통과한 응답의 코드 쓰기와 편집 중 등급 2 이상인 파일을 V3에 보냅니다. 엔드포인트에서 온 요청에 대해 V3는 코드를 실행하지 않고 구문 검사만 합니다. 아래에서 설명하는 샌드박스 단계는 릴리스 3.x의 것입니다. 파이프라인은 네 개의 페이즈를 가지며, 모든 단계에 조기 종료 지점이 있습니다.

### 파이프라인 흐름

```mermaid
flowchart LR
    Entry["T2 detected"] --> Probe["Probe"] --> Score1["C(x)/G(x)"] --> SB1["Sandbox"]
    SB1 --> Pass1{"Pass?"}
    Pass1 -->|"Yes"| Done["Done"]

    Pass1 -->|"No"| Alloc["CxGx Gate\nk >= 3"] --> PS["PlanSearch"] --> DS["DivSampling"] --> BF["BudgetForcing"] --> Build["Build Check"] --> Score2["Score K"] --> SB2["Test K"]

    SB2 --> AnyPass{"Passed?"}
    AnyPass -->|"1+"| Select["Lens Select"] --> Done

    AnyPass -->|"0"| FA["Failure Analysis"] --> PRCOT["PR-CoT"]
    PRCOT --> PRPass{"Pass?"}
    PRPass -->|"Yes"| Done
    PRPass -->|"No"| Refine["Refinement"] --> Done

    style Entry fill:#1a3a5c,color:#fff
    style Done fill:#333,color:#fff
    style Probe fill:#1a3a5c,color:#fff
    style Alloc fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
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

범례: 파랑 = 생성, 초록 = 검증/선택, 갈색 = 수리.

### 페이즈 상세

**Phase 0: Probe**는 점진적 예산 재시도(light → standard → nothink)로 단일 기준 후보를 생성합니다. 선택된 모델의 C(x)/G(x) 아티팩트로 채점하고 샌드박스에서 테스트합니다. 통과하고 그 증거 레코드가 닫히면 파이프라인은 조기 종료합니다. 그렇지 않으면 생성이 계속됩니다.

**기존 파일(incumbent)**(#259). 릴리스 3.x 프록시의 쓰기 및 편집 라우트는 항상 호출자 자신의 파일을 `baseline_code`로 보냅니다. 그 정확한 바이트도 하나의 후보입니다:
- 같은 샌드박스 검증, 계약 레코드, 거부권, 그리고 렌즈 점수를 받습니다. 생성된 후보들과 함께 풀 인덱스 -1로 순위가 매겨지며, 생성 슬롯을 차지하지 않습니다. 자체 레코드가 닫히면 즉시 반환됩니다.
- 생성된 후보는 같은 검사를 통과하고 더 높은 순위를 받을 때만 이를 대체합니다. 후보는 파일의 역할도 유지해야 합니다: 모든 최상위 def, class, 할당 이름, 그리고 다른 프로젝트 파일에서 가져온 모든 이름.
- 공백만 다른 사본은 결코 이를 대체하지 않습니다.

기존 파일이 유지되면 `phase_solved`는 `incumbent`이며, 릴리스 3.x 프록시는 모델 자신의 바이트를 씁니다.

**후보 할당: CxGx 게이트**(`phase2` / `phase2_allocated`로 방출)가 실패한 프로브에 후보를 몇 개 줄지 결정합니다. 프로브의 C(x)+G(x) 결합 점수(임베딩 추출 1회, 두 모델 모두 사용)가 2단계 규칙을 구동합니다: 보정된 C(x) 정규화 에너지가 Budget Forcing이 쓰는 것과 같은 사다리에서 기본 티어를 고르고, G(x) 품질 점수가 모델의 보정된 severe 경계 아래로 떨어지면 그 티어를 +1, 한참 아래(그 0.75배)로 떨어지면 +2 올립니다 — 프로브가 C(x)에는 싸 보이지만 G(x)에는 틀려 보이는 경우입니다. 티어가 k를 정하고(`nothink` 1, `standard` 3, `hard` 5, `extreme` 8) 여기에 **k >= 3의 하드 플로어**가 걸립니다. 따라서 게이트는 기존에 고정돼 있던 k=3에 후보를 더할 수만 있고 뺄 수는 없으며, 최악의 경우가 곧 예전 동작입니다. 두 신호 모두 이 모델의 보정 파일(`cx_normalization.json`, `gx_thresholds.json`)을 필요로 합니다: 렌즈가 보정되지 않았거나, 렌즈가 프로브를 거절하면(임베딩 배치에 비해 너무 김, 비어 있음) `standard`에서 정확히 k=3을 할당하므로, 보정되지 않은 번들은 자기에게 아무 의미도 없는 척도로 라우팅되는 대신 예전에 돌리던 파이프라인을 그대로 돌립니다. 스코어링을 전혀 할 수 없는 렌즈는 대신 실행을 멈춥니다([ADR 0011](../../adr/0011-the-lens-is-required.md)).

이 플로어가 앞서 제거된 C(x) 전용 할당기와의 차이입니다: 그쪽은 플로어가 없어서 *방금 실패한* 프로브의 태스크에 k=1을 건네주었습니다. 렌즈 기반 할당이 고정 또는 무작위 티어 할당보다 나은지는 측정되지 않았습니다. 이전의 4-암 비교(게이트 적용, 고정 k=3, 같은 티어 구성을 태스크 간에 섞은 것, k=8, 암당 n=175)는 어느 쪽의 근거도 되지 않습니다. 이 비교는 Qwen3.5-9B에서, 이 저장소에 없는 패치된 러너로, 라이브 게이트가 적용할 수 없는 에스컬레이션 시 사고(thinking)를 켠 채, G(x) 헤드 학습에 쓰인 LiveCodeBench 태스크에서 실행되었고, 그 표본 크기에서는 암 간 차이가 잡음 범위 안에 있습니다.

라이브 경로와의 차이: 릴리스 3.x 프록시의 V3 브리지는 `ATLAS_V3_TIMEOUT`(기본 300s) 이후 파이프라인 호출을 포기합니다. 벤치에는 없던 상한이라, k=8로의 무제한 에스컬레이션은 예산을 생성에 다 써 버리고 시간 안에 낼 수 있었던 k=3 답 대신 타임아웃 폴백을 반환하게 됩니다. 그래서 라이브 오케스트레이터는 남은 실시간과 해당 태스크에서 관측된 호출당 지연을 함께 넘기고, 게이트는 예산이 실제로 생성할 수 있는 수준까지 티어를 낮춥니다 — 에스컬레이션이 Phase 3를 굶기지 않도록 리파인먼트 1회분을 남겨 두되, 플로어 아래로는 결코 내려가지 않습니다. 벤치 러너는 예산을 넘기지 않고 측정된 그대로 할당합니다. 구현은 `services/v3-service/stages/cxgx_gate.py`이며 두 오케스트레이터가 공유합니다.

**Phase 1: 제약 기반 생성(Constraint-Driven Generation)**

**V3로 보낸 요청에서는 V3가 항상 실행됩니다.** 계획 수립과 후보 생성은 라우팅 규칙이 보내는 모든 요청에서 실행됩니다: 등급 2 이상의 파일, 구성된 V3 서비스, 그리고 방금 실패하는 것을 본 파일을 반복 수정하고 있지 않은 세션. 둘 중 어느 것도 끄는 요청 필드는 없습니다. `bypass_v3`, `v3_mode`, `feasibility_mode`는 제거되었으며, V3를 끄거나, 플래너만 쓰거나, `enforce`를 요구하는 요청은 다른 시스템에서 조용히 실행되는 일 없이 400입니다. V3 없이 측정하려면 연구용 빌드가 필요합니다.

- **PlanSearch**는 서로 다른 제약 집합을 추출하여 구조적으로 다른 구현 계획을 생성합니다 — 프로브가 아직 채우지 않은 할당된 후보 슬롯마다 하나씩(k-1). 계획 구성과 코드 생성 단계는 워커 스레드로 퍼져 나가며(`services/v3-service/stages/plan_search.py`의 `_fan_out`), 이 때문에 PlanSearch는 요청 스레드 밖에서 추론을 디스패치하는 유일한 V3 스테이지입니다. 워커는 부모로부터 ContextVar도 로컬도 물려받지 않으므로, 요청 범위의 상태는 요청 범위의 `LLMAdapter` — 취소 범위와 같은 운반체 — 를 통해 워커에 닿습니다. 각 추론 호출이 보내지는 신원(`LLMAdapter.request_identity`)이 있는 곳도 여기입니다. 헤더 리졸버는 ContextVar 폴백을 쓰지 않습니다. 워커에서 폴백은 "요청 없음"으로 읽혀 귀속 정보를 조용히 없애기 때문입니다. 모델에 전혀 닿지 못하는 PlanSearch 호출은 짧은 후보 목록을 돌려주는 대신 `PlanSearchInfrastructureError`를 발생시킵니다: DivSampling은 여전히 아래의 슬롯을 채우며, 그렇지 않으면 하위 단계에서 빈 배치와 거부된 배치를 구별할 수 없습니다.
- **DivSampling**은 섭동 다양성을 적용합니다: 4개 역할(competitive_programmer, systems_engineer, mathematician, pragmatist) + 4개 지시(step_by_step, edge_case_first, complexity_aware, constraint_driven) + 4개 스타일(functional, pythonic, optimize_iteratively, structured)
- **Budget Forcing**은 사고 토큰 할당을 제어합니다:

| 등급(Tier) | 사고 토큰 |
|------|----------------|
| nothink | 0 (템플릿 수준에서 사고 비활성화) |
| light | 1,024 |
| standard | 2,048 |
| hard | 4,096 |
| extreme | 8,192 |

각 등급은 시스템 프롬프트(직접 vs. 단계별 사고)와 최대 토큰 예산에 대응합니다. 등급 선택은 선택된 모델의 캘리브레이션된 C(x) 에너지를 사용합니다. 캘리브레이션이 없으면 ATLAS는 다른 모델의 상수를 빌리는 대신 구성된 기본 예산을 사용합니다.

**Phase 2: 검증 및 선택**

- **빌드 검증**: Python(`py_compile`), TypeScript(`tsc --noEmit`), JavaScript(`node --check`), Go(`go build`), Java(`javac`), Kotlin(`kotlinc`), Rust(샌드박스 `/execute` 경로에서는 `rustc`. `Cargo.toml` 프로젝트는 감지되어 `cargo build`를 쓰고, `cargo check`는 빌드 커맨드 허용목록을 통해서만 허용), C/C++(`/execute`에서는 `-Wall`을 붙인 완전한 `gcc`/`g++` 컴파일. `-fsyntax-only`는 `/syntax-check` 경로에만 적용), Ruby(`ruby -c`, 인터프리터 언어라 컴파일 단계 없음), PHP(`php -l`, 동일), Shell(`bash -n`). Next.js, React, Flask, Django, Express에는 프레임워크별 오버라이드가 있습니다.
- **`/syntax-check` 판정**: 구문만, 한 번에 한 파일씩 검사하므로, 단독 파일이 볼 수 없는 형제 파일이나 패키지에 대한 참조는 오류가 아닙니다. Java는 컴파일 없이 파싱만 합니다(`javac -XDshould-stop.ifNoError=PARSE`). Kotlin과 TypeScript는 구문 진단만 셉니다(kotlinc의 `syntax error`, tsc의 TS1xxx). JavaScript는 `.cjs` 파일로 검사하고, 그것이 모듈 구문에서만 실패하면 `.mjs` 파일로 검사하므로 Node의 모듈 유형 감지가 판정을 좌우할 수 없습니다. HTML은 마크업을 담아야 하며 태그, 주석, `<script>`, `<style>` 안에서 끝나서는 안 됩니다. 자원 계약이 멈춘 검사기나 시작조차 하지 못한 검사기는 `valid: true`가 아니라 `outcome`과 함께 `status: "not_run"`을 돌려줍니다. 프록시는 이를 통과나 구문 오류가 아니라 실행되지 않음으로 기록합니다.
- **거부권(Veto)**: 샌드박스를 통과한 후보라도 세 가지 검사가 이를 기각할 수 있습니다 — 렌즈 거부권(스텝별 `gx_min`이 모델의 보정된 severe 임계값 아래인 경우: 코드는 실행되지만 생성 패턴이 스텁 쪽으로 무너진 것), 구조 거부권(Python 대상만: tree-sitter가 로컬 정의·import·빌트인·프로젝트 심볼 어디에도 해석되지 않는 직접 식별자 호출을 찾은 경우 — 예약된 `NameError`. Python 문법은 다른 언어도 관대하게 파싱하므로, HTML 템플릿의 `Time (mins)`를 호출로 보고한 적이 있습니다), 그리고 호출 그래프 거부권(같은 이유로 Python 대상만: 스코프 안에 정의가 없는 파일 간 호출). 거부된 후보는 실패로 표시되고(`passed=false`, `vetoed_by`, 거부 사유가 오류 출력으로), 다른 실패 후보와 마찬가지로 Phase 3 복구 풀에 합류합니다. 최종 에너지 폴백이 이를 반환하는 일은 없습니다. 모든 후보가 거부되고 복구도 실패하면 파이프라인은 코드를 반환하지 않으며, 호출자가 자신의 베이스라인으로 대체합니다
- **입력 전용 합의(CodeT)**: 0/K가 통과했고 생성된 테스트 모음이 있으면, 후보들을 생성된 *입력*으로 실행하고 출력한 내용의 일치에 따라 군집화합니다 — 신호는 독립적으로 생성된 프로그램들 사이의 수렴이지, 모델이 추측한 정답표가 아닙니다. 엄격한 규칙: 후보는 *모든* 프로브 케이스에서 실제 답을 낼 때만 군집화에 참여하며(크래시는 군집화가 거부하는 `CRASH` 표식을 출력하고, 빈 출력은 아무것과도 군집을 이루지 않으며, 부분적 유효성은 일치의 재료가 아님), 군집에는 최소 두 구성원이 필요합니다 — 스스로와 일치하는 프로그램 하나는 증거가 아닙니다
- **Lens 선택**(1개 이상 통과): C(x) 에너지로 정렬해 가장 낮은 것이 승리

**Phase 3: 수리**(0/K 통과 시, 또는 모든 통과 후보가 거부된 경우) — 두 가지 전략, 조기 종료를 동반한 순차 실행:

- **실패 분석(Failure Analysis)**: 실패를 분류(wrong_algorithm, implementation_bug, edge_case_miss, time_limit, format_error, partial_correct)
- **PR-CoT**: 4개 관점(logical_consistency, information_completeness, biases, alternative_solutions) x (분석 + 수리) = ~8회 LLM 호출, 최대 3라운드
- **Refinement 루프**: 실패 분석 → 제약 정제 → 코드 생성 → 테스트 → 학습. 2회 반복, 120초 예산, 각 ~5회 이상 LLM 호출. 코사인 거리 필터링(>= 0.15)으로 가설 반복 방지. 예산 게이트 적용: 오케스트레이터는 남은 실시간(라이브에서는 `ATLAS_V3_TIMEOUT` 상한, 벤치에서는 루프 자체의 120초 예산)이 반복 1회(관측된 호출당 지연 기준 순차 LLM 호출 ~3회)를 감당할 수 있을 때만 루프에 들어갑니다 — 그렇지 않으면 `refinement_skip`을 방출하고 곧바로 폴백으로 갑니다

### 모듈 맵

파이프라인 스테이지는 `services/v3-service/stages/`에 있는 12개의 Python 모듈입니다. `services/v3-service/pipeline.py`가 그중 11개를 오케스트레이션합니다(10개는 직접, `constraint_refinement`는 리파인먼트 루프를 통해). `embedding_store`는 오프라인 벤치 러너(`atlas/bench/v3_runner.py`)에서만 실행되며, 이 러너는 체크아웃의 `services/v3-service/`를 자신의 경로에 올리므로 두 호출자가 하나의 스테이지 구현을 공유합니다:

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

범례: 파랑 = Phase 1(생성), 초록 = Phase 2(선택), 갈색 = Phase 3(수리), 회색 = 유틸리티. `v3_runner.py`가 공급하는 모듈은 벤치 러너 전용이며, 서비스는 이를 호출하지 않습니다. 서비스 자체는 `main.py`(HTTP 핸들러) → `pipeline.py`(오케스트레이터) → `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` 라는 평면적 형제 모듈 구성입니다.

---

## 5. Geometric Lens

모델 임베딩의 기하 구조를 분석하여 코드를 실행하지 않고도 코드 품질을 평가하는 신경 스코어링 시스템입니다. 전적으로 CPU에서 돌아갑니다. 서비스 표면은 내부 전용(`/internal/*`)입니다: C(x)/G(x) 스코어링(단발 및 스텝별).

#### 왜 "Geometric Lens"인가?

Geometric Lens의 핵심 아이디어는 간단한 전제에서 출발합니다: 모델을 키우는 것을 멈추고 지원 인프라로 감싸기 시작하라. Jose Crespo의 ["Everyone's Wrong About AI Programming"](https://www.josecrespophd.org/p/everyones-wrong-about-ai-programming)은, 현재 LLM이 올바른 코드 경로와 잘못된 코드 경로의 비용이 같은 평평한 임베딩 공간에서 작동하기 때문에 AI 생성 코드가 오류 쪽으로 표류한다고 주장합니다. 해법은 올바른 코드가 "내리막"이고 잘못된 코드가 "오르막"인 에너지 지형을 모델 주위에 구축하는 것입니다.

Anthropic의 [Manipulating Manifolds](https://transformer-circuits.pub/2025/linebreaks/index.html) 연구는 트랜스포머가 이미 임베딩 공간에 조작 가능한 기하 구조를 만든다는 증거를 제공합니다 — 원재료는 이미 거기 있습니다. Bar 등의 [Geometric Unification of Generative AI](https://arxiv.org/html/2510.00666v1)는 데이터 매니폴드 위의 거리 함수를 학습하고 스코어링에 사용하는 방법을 형식화합니다.

ATLAS는 이를 두 개의 상호 보완적 모델로 구현합니다. C(x)는 선택된 모델 자체 임베딩 위의 학습된 에너지 함수(`hidden_dim`→512→128→1 MLP)입니다. 각 코드 후보는 llama-server에 의해 임베딩되고, C(x)는 그것이 그 기하 구조에서 어디에 위치하는지 스코어링합니다. 낮은 에너지는 후보가 알려진 정답 코드와 군집함을 의미합니다. 높은 에너지는 알려진 오답 코드와 군집함을 의미합니다. 외부 오라클도, 실행도 필요 없습니다 — 선택된 모델 표현의 기하 구조만 필요합니다.

G(x)는 품질 예측기입니다 — PCA로 축소된 임베딩 위의 XGBoost 분류기로, 후보가 축소된 공간에서 어디에 위치하는지로부터 통과/실패를 예측합니다. C(x)가 "이 후보가 얼마나 좋은가?"에 답한다면, G(x)는 "이 후보가 통과할 가능성이 있는가?"에 답합니다. 이것이 유일한 G(x) 구현입니다: 이전의 메트릭 텐서 정식화와 그 correctability 엔드포인트는 XGBoost가 배포 경로가 되면서 제거되었습니다(기하 인식 변형은 git 이력을 참고하세요).

### 스코어링 모델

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

다음 수치는 공개된 V3 연구에 사용된 동결 레퍼런스 아티팩트를 설명합니다. 출처(provenance)일 뿐 런타임 차원이나 기본값이 아닙니다:

| 모델 | 레퍼런스 아키텍처 | 학습 데이터 | 성능 |
|-------|-------------|---------------|-------------|
| **C(x)** | 4096→512→128→1 MLP (SiLU, Softplus) | 597개 LCB 임베딩 (504 PASS, 93 FAIL) | Val AUC 0.9467, sep 2.04x |
| **G(x)** | PCA(4096→128) + XGBoost | 13,398개 임베딩 (4,835 PASS, 8,563 FAIL) | PCA 80.8% 분산 |

C(x) 정규화는 `sigmoid(steepness × (energy - midpoint))`입니다. 선택된 모델의 `cx_normalization.json`이 두 값을 공급하며, `atlas lens build`가 그 모델의 라벨링된 PASS/FAIL 후보로부터 이를 도출합니다. G(x) 판정 임계값도 마찬가지로 `gx_thresholds.json`에서 옵니다. 어느 쪽 캘리브레이션도 없으면, 정규화된 판단은 레퍼런스 아티팩트의 스케일을 빌리는 대신 중립/비캘리브레이션 상태로 유지됩니다.

**모델 서버로 가는 호출의 귀속 정보.** Lens가 모델 서버로 보내는 모든 요청(`/embedding`, `/v1/models` 신원 탐침)은 하나의 전송 계층, `geometric_lens/model_transport.py`를 거칩니다. 이 계층은 ATLAS의 나머지 부분이 이미 쓰는 두 상관관계 헤더 `X-ATLAS-Request-ID`와 `X-ATLAS-V3-Invocation-ID`를 전달합니다. 그 값은 Lens 미들웨어가 현재 요청에 묶어 둔 신원(모든 ATLAS Python 서비스가 쓰는 것과 같은 ContextVar)에서만 옵니다. V3는 스코어링 호출에서 두 헤더를 모두 보냅니다. 묶인 신원이 없으면 헤더도 없고, 한쪽만 있는 쌍은 한쪽만 있는 채로 남으며, 요청이 끝나면 바인딩이 지워지므로 동시 요청과 백그라운드 작업이 신원을 맞바꾸거나 물려받을 수 없습니다. 시작 및 준비 작업(부팅 자가 테스트, `/ready` 재실행)은 `ATLAS_LENS_STARTUP_REQUEST_ID`와 `ATLAS_LENS_STARTUP_INVOCATION_ID`가 둘 다 설정된 경우에만 신원을 가집니다. 귀속된 임베딩 트래픽이 필요한 수집 작업은 그 쌍을 선언하고 자신의 릴레이에 등록하며, 일반 배포는 둘 다 설정하지 않습니다. 귀속 전용입니다: 어떤 스코어링, 선택, 승인, 완료 로직도 이 헤더를 읽지 않으며, 어떤 후보 바이트나 사용자 내용도 이 헤더에 들어가지 않습니다.

**릴리스 3.x 프록시는 Lens를 직접 호출했습니다**(쓰기별 스코어링, `/internal/lens/score-per-step`). 릴리스 4.0 엔드포인트는 Lens를 호출하지 않습니다.

**임베딩 용량 경계.** llama-server는 하나의 `/embedding` 요청을 단일 물리 배치(`-ub`, `ATLAS_UBATCH`)로 처리하며, 그보다 긴 입력은 거부합니다. 모든 Lens 점수는 시퀀스 전체에 대한 한 번의 순전파입니다. 이 거부는 배포의 전송 한계이지 텍스트에 대한 판단이 아니며, 모든 점수와 분리되어 유지됩니다: 응답은 `scored: false`, 모든 점수 필드에 `null`, 그리고 타입이 있는 `failure`(서버의 `input_tokens`와 `capacity_tokens`를 담은 `embed_capacity`, `model_server_error`, `model_server_unreachable`, `embedding_contract`, NaN이나 무한대 값에 대한 `nonfinite_score`, `internal`)를 말합니다. 서빙 경로에서는 아무것도 자르거나 나누지 않습니다. 나뉜 입력은 아티팩트가 학습된 벡터가 아니기 때문입니다. v3-service는 그 실패를 후보에 기록하고, 점수가 있는 모든 후보 뒤에 순위를 매기며, 남은 마지막 검증된 후보일 때만 전달합니다. 렌즈가 아는 용량(`LLAMA_EMBED_CAPACITY_TOKENS`로 선언되거나 거부에서 관찰됨)은 `/health`와 `/ready`에 보고됩니다. 결정 기록: [ADR 0010](../../adr/0010-lens-capacity-boundary-is-typed.md).

현재의 모든 Lens 번들에는 `model_identity.json`도 포함됩니다. 서비스는 그 모델 이름이 llama-server의 `/v1/models`가 보고하는 서빙 모델 id와 일치할 것을 요구합니다(탐침이 실패하면 `ATLAS_MODEL_NAME`이 폴백). 임베딩 폭이 같다는 것만으로는 서로 다른 두 모델 간의 호환성을 입증할 수 없습니다.

> **참고:** 모델 가중치(.pt, .pkl 파일)는 저장소에 커밋되지 않습니다 — 학습 중에 빌드되어 컨테이너 이미지에 구워지거나 런타임에 마운트됩니다. 모델 파일이 없으면 스코어링 엔드포인트는 `enabled: false`로 응답합니다(자리 표시 숫자: C(x) 0.0, G(x) `gx_score: 0.5`, `verdict: "unavailable"`). V3는 그 응답을 스코어링할 수 없는 렌즈로 취급합니다. 릴리스 3.x 프록시는 파일이 존재할 때까지 요청을 거부했습니다([ADR 0011](../../adr/0011-the-lens-is-required.md)). Lens가 시도했으나 계산하지 못한 점수는 숫자 없이 `scored: false`와 타입이 있는 `failure`로 응답합니다: 렌즈나 그 모델 서버의 실패는 실행을 멈추고, 렌즈가 거절한 입력(너무 김, 비어 있음, 유한하지 않음)은 점수 없음으로 보고됩니다. 학습 데이터와 가중치는 [HuggingFace](https://huggingface.co/datasets/itigges22/ATLAS)에서 제공됩니다.

> **실행 사이에 보관되는 것은 없습니다.** 렌즈는 스코어링하는 코드를 하나도 보관하지 않습니다: 프로젝트 인덱스도, 지난 세션의 저장소도 갖지 않으므로, 한 실행의 어떤 것도 렌즈를 통해 이후의 실행에 닿지 않습니다. 렌즈는 상태 및 준비 검사와 세 개의 `/internal/lens/*` 스코어링 호출을 제공합니다(`services/geometric-lens/main.py`).

---

## 6. Sandbox

릴리스 3.x는 샌드박스(코드 실행기) 서비스를 실행했습니다. 릴리스 4.0은 샌드박스를 실행하지 않습니다. 엔드포인트에서 온 V3 요청은 구문 검사만 쓰고 코드를 실행하지 않습니다. 명령은 클라이언트가 사용자의 컴퓨터에서 실행합니다.

---

## 7. VRAM 예산 예시

9B Q6 모델과 32K 컨텍스트를 사용해 실측한 RTX 5060 Ti 16GB 배포 사례 하나:

| 구성요소 | VRAM |
|-----------|------|
| Qwen3.5-9B-Q6_K 모델 가중치 | ~6.9 GB |
| KV 캐시 (32K 컨텍스트) | ~1.3 GB |
| **llama-server 총합** | **~8.2 GB** |
| Geometric Lens | 0 (CPU 전용, 모델용 ~12 MB RAM, PyTorch 런타임용 ~128 MB) |
| v3-service | 0 (CPU 전용) |
| atlas-endpoint | 0 (Go, 메모리 상한 256 MiB, `ATLAS_PROXY_MEM`) |
| **여유 VRAM** | **~7.8 GB** |

llama-server 외부의 모든 연산은 CPU에서 돌아갑니다. GPU는 오로지 LLM 추론과 임베딩 추출에만 사용됩니다.

### 7.1 백엔드별 VRAM 예산

위의 8.2 GB / 7.8 GB 여유 분할은 예시일 뿐 ATLAS 모델 기본값이 아닙니다. 실제 사용량은 `atlas init`가 선택한 모델, 양자화, 컨텍스트, 병렬 슬롯 설정을 따릅니다. 다른 백엔드는 구조적으로 다릅니다:

| 백엔드 | 보고되는 "VRAM" | 부하 시 현실적 예산 | 비고 |
|---|---|---|---|
| **CUDA** (전용 VRAM) | 하드웨어 스펙(정규 5060 Ti에서 16 GB) | 스펙의 ~95%(드라이버가 ~500 MB 예약) | 위 표의 수치가 직접 적용됨. |
| **ROCm** (전용 VRAM) | 하드웨어 스펙 | 스펙의 ~90–95%(HIP 런타임이 CUDA보다 약간 무거움) | RX 7900 XTX (24 GB) → 14B Q5 + 32K 컨텍스트를 2개 병렬 슬롯으로 여유롭게 실행. |
| **Metal** (Apple 통합) | 총 시스템 RAM | 시스템 RAM의 **~70%** | OS + 브라우저 + IDE가 ~30%를 잡아먹음. 16 GB MBP의 *현실적* 예산은 11 GB — macOS 자체 GPU 워킹셋이 같은 메모리에 얹히면 Qwen3.5-9B Q6_K(가중치 ~6.9 GB + 32K에서 KV ~1.3 GB, §7 기준)에는 여유가 거의 없음. ≤16 GB에서는 Q4_K_M(5 GB) 사용; Q6_K는 ≥24 GB 통합 메모리를 원함. |
| **Vulkan** (크로스 벤더) | 하드웨어 스펙 | 실측된 배포 아직 없음 (프리뷰(Preview) — lavapipe CPU 경로에서만 검증됨) | 같은 카드에서 튜닝된 네이티브 백엔드 대비 ~20–40% 낮은 성능 예상. |
| **SYCL** (Intel Arc) | 하드웨어 스펙 | 로드맵(Roadmap) — Intel Arc는 현재 Vulkan 사용 | A770 (16 GB) 목표는 NVIDIA 16 GB와 보수적으로 동등. |

---

## 8. 배포

Docker Compose 서비스 의존성 그래프:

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

`llama-server`는 단독으로 시작합니다. `atlas-endpoint`, `v3-service`, `geometric-lens`는 `llama-server`가 healthy해지기를 기다립니다. `geometric-lens`는 프로필 `lens`일 때만 시작합니다. Docker Compose, 베어메탈, K3s는 동일한 `services/inference/entrypoint-v3.1.sh`로 구동되므로, 컨텍스트 크기, KV 캐시 양자화, flash attention, mlock이 환경 변수로 제어되며 이 모드들 전반에서 동작이 동일합니다. macOS 하이브리드 경로는 엔트리포인트의 플래그를 미러링하는 `scripts/install/atlas-llama-macos.sh`를 통해 네이티브 llama-server를 실행합니다.

설치와 모드별 기동 절차(NVIDIA / ROCm 오버라이드, 베어메탈, macOS 하이브리드 Metal, K3s 매니페스트)는 [SETUP.md](SETUP.md)에, macOS 네이티브 경로는 [SETUP_MACOS.md](../../guides/SETUP_MACOS.md)에 있습니다.

---

## 9. 데이터 흐름

채팅 요청 하나는 엔드포인트를 다음과 같이 지나갑니다.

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

1. 클라이언트는 클라이언트 키와 함께 `POST /v1/chat/completions`를 보냅니다. 키가 틀리면 엔드포인트는 401을 돌려줍니다.
2. 도구가 없는 요청(요약 요청 제외)은 세션 없이 엔진으로 갑니다.
3. 도구가 있는 요청은 에이전트 턴입니다. 엔드포인트는 세션을 찾고 엔진 슬롯을 고릅니다.
4. 마스킹이 오래된 도구 결과를 줄입니다. 엔드포인트는 요청을 엔진에 보냅니다.
5. 형식 검사가 응답의 도구 호출을 확인합니다. `ATLAS_CANDIDATES=true`이면 엔드포인트는 코드 쓰기와 편집을 V3에도 보냅니다.
6. 엔드포인트는 응답을 클라이언트에 돌려주고, 턴을 세션 저장소에 저장합니다.
7. 클라이언트는 도구를 실행하고, 결과를 다음 요청으로 보냅니다.

릴리스 3.x의 데이터 흐름(에이전트 루프와 샌드박스)은 릴리스 4.0에 없습니다.
