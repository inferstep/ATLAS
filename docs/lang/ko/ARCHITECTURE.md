<!-- source: docs/reference/ARCHITECTURE.md synced-through: 7bb86537fd98a8ed6bc63d551502482c722aa60a -->
> **[English](../../reference/ARCHITECTURE.md)** | **[简体中文](../zh-CN/ARCHITECTURE.md)** | **[日本語](../ja/ARCHITECTURE.md)** | **한국어**

# ATLAS 아키텍처

ATLAS의 시스템 아키텍처입니다. 2계층 설계입니다. 바깥쪽 엔드포인트(atlas-endpoint)는 코딩 클라이언트와 모델 사이에서 OpenAI Chat Completions 인터페이스를 제공합니다. 안쪽 V3 파이프라인은 켰을 때만, 클라이언트의 테스트가 실패한 뒤 코드 변경을 수리합니다.

---

## 1. 시스템 개요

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

서비스는 Docker Compose(권장)를 통해 컨테이너로 실행되거나, 베어메탈에서 로컬 프로세스로 실행됩니다. GPU를 사용하는 것은 llama-server뿐입니다. 나머지는 모두 CPU에서 돌아갑니다.

터미널 인터페이스 **atlas-tui**(Bubbletea)는 엔드포인트용 선택적 디버그 도구입니다. 엔드포인트의 `/events`를 읽어 단계와 이벤트를 보여 줍니다. `/chat`으로 테스트 메시지 하나를 보낼 수 있습니다([CLI.md § Send a test message in the terminal interface](../../reference/CLI.md#send-a-test-message-in-the-terminal-interface)). 직접 빌드하고 실행합니다([CLI.md § The terminal interface](../../reference/CLI.md#the-terminal-interface)).

클라이언트는 `/v1/chat/completions`(OpenAI Chat Completions 형식)를 사용합니다(§3 참고). 계약은 [API.md](../../reference/API.md)에 문서화되어 있습니다.

### 1.1 지원 가속기

llama-server는 GPU를 사용하는 유일한 서비스입니다. 다른 모든 ATLAS 서비스는 CPU에서 돌아갑니다(atlas-endpoint는 Go, v3-service는 Python). 덕분에 다중 백엔드 표면이 작게 유지됩니다 — 새 가속기를 추가한다는 것은 파이프라인을 변경하는 것이 아니라 새 Dockerfile + 엔트리포인트 환경 변수 분기를 추가하는 것을 의미합니다.

| 백엔드 | 상태 (V3.1.x) | 이미지 / 빌드 경로 | Compose 오버라이드 | 테스트된 카드 |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | 지원(Supported) (V3.1.0부터) | `services/inference/Dockerfile.v31` → `atlas-llama` | (기본값) | RTX 5060 Ti 16GB (정규). 게시된 이미지는 Blackwell(컴퓨트 캐퍼빌리티 12.0/12.1) 전용으로 컴파일되어 있으며, 이전 세대는 로컬 재빌드가 필요합니다 — [SETUP.md](SETUP.md) 참고 |
| **ROCm / HIP** (AMD) | 커뮤니티 검증(Community-tested) (V3.1.1부터) | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm`, 호스트에서 빌드 (`pull_policy: build`; GHCR 이미지 없음) | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX (커뮤니티 스모크 테스트, GH #26) |
| **Metal** (Apple Silicon) | 지원 ([#32](https://github.com/inferstep/ATLAS/issues/32)) | 하이브리드: 네이티브 llama-server (Metal) + 나머지는 Docker (macOS는 컨테이너로 GPU 패스스루 불가) | `deploy/compose/docker-compose.macos.yml` | M 시리즈; ≤16 GB에서 Q4_K_M, ≥24 GB 통합 메모리에서 Q6_K |
| **Vulkan** (크로스 벤더 폴백) | 프리뷰(Preview) | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe CPU 부팅 경로 (스모크 테스트됨); 실제 GPU 검증은 아직 없음 |
| **SYCL** (Intel Arc) | 로드맵(Roadmap) — Intel Arc는 현재 `vulkan` 사용 | 미정 | 미정 | — |

**백엔드 선택은 런타임이 아니라 설치 시점에 이루어집니다.** `atlas init`는 `tier.detect_gpu()`(`atlas/commands/tier.py` 참고)를 실행해 감지된 모든 벤더 중 VRAM이 가장 큰 GPU를 고르고(`ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX`로 재정의), `.env`에 `ATLAS_BACKEND={cuda|rocm|metal|vulkan}`를 기록합니다. 패키징된 네이티브 백엔드가 있으면 감지는 그것으로 귀결됩니다: NVIDIA는 CUDA, x86_64의 AMD는 ROCm, macOS는 하이브리드 Metal 경로. 호스트용으로 패키징된 네이티브 백엔드가 없으면(Intel Arc, arm64의 AMD, 인식되지 않는 벤더) 마법사가 Vulkan 범용 폴백을 제안합니다(기본값: 예) — 이미지 하나가 AMD, Intel, Adreno, MoltenVK, lavapipe CPU 래스터라이저를 커버하며, 성능은 튜닝된 네이티브 백엔드 대비 대략 20–40% 낮습니다. 마법사가 부팅되지 않을 `.env`를 쓰는 대신 거부하는 것은 쓸 수 있는 것이 아무것도 없을 때뿐입니다. 각 백엔드는 자체 이미지를 가지므로(CUDA와 Vulkan은 GHCR에 사전 빌드되어 있고, ROCm은 첫 `up` 때 AMD 호스트에서 컴파일됨), 사용자는 모든 백엔드의 라이브러리를 담은 무거운 이미지를 실행하지 않습니다.

**벤더 비의존적인 것**(모든 백엔드에서 동작): 문법 제약 JSON, ASA 제어 벡터(백엔드와 무관하게 llama.cpp의 `control_vector_load`로 로드), KV 캐시 양자화, 엔드포인트, V3 파이프라인.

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
| **llama-server** | 8080 | C++ (llama.cpp) | LLM 추론(CUDA / ROCm / Metal / Vulkan; SYCL은 로드맵 — §1.1 참고), 문법 제약 JSON |
| **atlas-endpoint** | 8090 | Go | 코딩 클라이언트와 엔진 사이의 OpenAI Chat Completions 인터페이스. `/v1/chat/completions`, `/v1/models`, `/events`는 클라이언트 키가 필요하고, `/health`, `/ready`, `/version`은 필요 없습니다. §3 참고. |
| **atlas-tui** | (클라이언트) | Go | 릴리스 4.0 엔드포인트용 선택적 Bubbletea 디버그 도구. 엔드포인트의 `/events`, `/v1/models`, `/v1/chat/completions`만 호출합니다. |
| **v3-service** | 8070 | Python | V3 파이프라인 HTTP 래퍼(PR-CoT, Refinement 등). 엔드포인트는 `ATLAS_EVIDENCE_CHAIN=true`일 때만 호출합니다 |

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
| V3 수리 | 꺼짐(`ATLAS_EVIDENCE_CHAIN=true`로 켬) | 클라이언트의 테스트가 실패한 뒤, 검사를 통과한 응답의 코드 쓰기와 편집을 V3 서비스에 보냅니다. §4 참고. |

**설정**

| 변수 | 기본값 | 내용 |
|---|---|---|
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` | 엔진의 URL |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` | 엔진용 서비스 토큰. 파일이 없으면 엔진은 키가 필요 없습니다. |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | 클라이언트 키 파일 |
| `ATLAS_PARALLEL_SLOTS` | `1` (Docker Compose는 `2`를 넘깁니다) | 엔진 슬롯 수 |
| `ATLAS_PROXY_HOST` / `ATLAS_PROXY_PORT` | `127.0.0.1` / `8090` | 수신 주소와 포트 |
| `ATLAS_EVIDENCE_CHAIN` | `false` | 연구용 설정이며 일상 사용을 위한 것이 아닙니다. V3 수리 스위치 |
| `ATLAS_V3_URL` | `http://localhost:8070` | V3 서비스의 URL |
| `ATLAS_V3_MODEL_CALLS` / `ATLAS_V3_REPAIRS` | `40` / `2` | 채팅 요청 하나에서 V3가 쓸 수 있는 양의 상한 |

릴리스 3.x에서는 여기서 atlas-proxy가 에이전트 루프를 실행했습니다. 릴리스 4.0은 이를 제거합니다.

---

## 4. V3 파이프라인 (안쪽 계층)

엔드포인트는 `ATLAS_EVIDENCE_CHAIN=true`일 때만 V3를 호출합니다(기본값은 꺼짐). 이때 엔드포인트는 클라이언트의 테스트가 실패한 뒤, 검사를 통과한 응답의 코드 쓰기와 편집 중 등급 2 이상인 파일을 V3에 보냅니다. 엔드포인트에서 온 요청에 대해 V3는 코드를 실행하지 않고 구문 검사만 합니다. 엔드포인트의 요청은 PR-CoT 또는 Refinement에서 시작합니다. 릴리스 4.0에는 후보 단계가 없습니다([ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md)). 엔드포인트는 PR-CoT 이전의 단계를 시작하지 않습니다. 서비스에 그 코드가 아직 있으므로 아래에서 그 단계를 설명합니다.

### 파이프라인 흐름

파이프라인 흐름은 [ARCHITECTURE.md § Pipeline Flow](../../reference/ARCHITECTURE.md#pipeline-flow)를 참고하세요.

### 페이즈 상세

**Phase 0: Probe**는 점진적 예산 재시도(light → standard → nothink)로 단일 기준 후보를 생성합니다.

프로브 검사, 호출자의 파일, 후보 할당은 [ARCHITECTURE.md § Phase Details](../../reference/ARCHITECTURE.md#phase-details)를 참고하세요.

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

각 등급은 시스템 프롬프트(직접 vs. 단계별 사고)와 최대 토큰 예산에 대응합니다.

**Phase 2: 검증 및 선택**

Phase 2의 검사, 거부권, 선택은 [ARCHITECTURE.md § Phase Details](../../reference/ARCHITECTURE.md#phase-details)를 참고하세요.

**Phase 3: 수리**(0/K 통과 시, 또는 모든 통과 후보가 거부된 경우) — 두 가지 전략, 조기 종료를 동반한 순차 실행:

- **실패 분석(Failure Analysis)**: 실패를 분류(wrong_algorithm, implementation_bug, edge_case_miss, time_limit, format_error, partial_correct)
- **PR-CoT**: 4개 관점(logical_consistency, information_completeness, biases, alternative_solutions) x (분석 + 수리) = ~8회 LLM 호출, 최대 3라운드
- **Refinement 루프**: 실패 분석 → 제약 정제 → 코드 생성 → 테스트 → 학습. 2회 반복, 120초 예산, 각 ~5회 이상 LLM 호출. 예산 게이트 적용: 오케스트레이터는 남은 실시간(라이브에서는 `ATLAS_V3_TIMEOUT` 상한, 벤치에서는 루프 자체의 120초 예산)이 반복 1회(관측된 호출당 지연 기준 순차 LLM 호출 ~3회)를 감당할 수 있을 때만 루프에 들어갑니다 — 그렇지 않으면 `refinement_skip`을 방출하고 곧바로 폴백으로 갑니다

### 모듈 맵

파이프라인 스테이지는 `services/v3-service/stages/`에 있는 10개의 Python 모듈입니다. `services/v3-service/pipeline.py`가 그 모두를 오케스트레이션합니다(9개는 직접, `constraint_refinement`는 리파인먼트 루프를 통해):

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

범례: 파랑 = Phase 1(생성), 초록 = Phase 2(선택), 갈색 = Phase 3(수리), 회색 = 유틸리티. 서비스 자체는 `main.py`(HTTP 핸들러) → `pipeline.py`(오케스트레이터) → `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` 라는 평면적 형제 모듈 구성입니다.

---

## 5. 스코어링 서비스(제거됨)

릴리스 3.x는 스코어링 서비스를 실행했습니다. 릴리스 4.0은 그것을 제거했습니다. 자세한 내용은 [ARCHITECTURE.md § 5. Scoring service (removed)](../../reference/ARCHITECTURE.md#5-scoring-service-removed)를 참고하세요.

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
| v3-service | 0 (CPU 전용) |
| atlas-endpoint | 0 (Go, 메모리 상한 256 MiB, `ATLAS_PROXY_MEM`) |
| **여유 VRAM** | **~7.8 GB** |

llama-server 외부의 모든 연산은 CPU에서 돌아갑니다. GPU는 오로지 LLM 추론에만 사용됩니다.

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

    style LLM fill:#5c1a1a,color:#fff
    style V3 fill:#2d5016,color:#fff
    style AE fill:#1a3a5c,color:#fff
```

`llama-server`는 단독으로 시작합니다. `atlas-endpoint`와 `v3-service`는 `llama-server`가 healthy해지기를 기다립니다. Docker Compose, 베어메탈, K3s는 동일한 `services/inference/entrypoint-v3.1.sh`로 구동되므로, 컨텍스트 크기, KV 캐시 양자화, flash attention, mlock이 환경 변수로 제어되며 이 모드들 전반에서 동작이 동일합니다. macOS 하이브리드 경로는 엔트리포인트의 플래그를 미러링하는 `scripts/install/atlas-llama-macos.sh`를 통해 네이티브 llama-server를 실행합니다.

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
5. 형식 검사가 응답의 도구 호출을 확인합니다. `ATLAS_EVIDENCE_CHAIN=true`이면 엔드포인트는 클라이언트의 테스트가 실패한 뒤 코드 쓰기와 편집을 V3에도 보냅니다.
6. 엔드포인트는 응답을 클라이언트에 돌려주고, 턴을 세션 저장소에 저장합니다.
7. 클라이언트는 도구를 실행하고, 결과를 다음 요청으로 보냅니다.

릴리스 3.x의 데이터 흐름(에이전트 루프와 샌드박스)은 릴리스 4.0에 없습니다.
