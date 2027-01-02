"""Typed configuration schema + validator for the ATLAS `.env`.

A single typed spec for the ATLAS_* knobs: type (int/float/port/bool/
enum/str), range, allowed values, and deprecation. `validate()` returns
structured problems (type errors, out-of-range, bad enum, unknown keys,
deprecated keys) so misconfiguration is caught before startup rather
than surfacing as an opaque container failure.

CONFIG_SCHEMA_VERSION tracks the config contract; a `.env` carrying an
older/absent version is migrated forward additively (unknown-but-removed
keys are ignored, new keys take their defaults). See migrate().
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

CONFIG_SCHEMA_VERSION = 1

_BOOLS = {"0", "1", "true", "false", "yes", "no"}
# Exact boolean spellings accepted by Go's strconv.ParseBool (atlas-endpoint).
_GO_BOOLS = ("true", "false", "1", "0", "t", "f", "T", "F", "TRUE", "FALSE", "True", "False")
_LEFT_WITH_EVIDENCE_CHAIN = "removed with the evidence chain"


@dataclass
class Field:
    kind: str  # int | float | port | bool | enum | str
    enum: Optional[Tuple[str, ...]] = None
    # int for int/port fields, int or float for float fields.
    min: Optional[float] = None
    max: Optional[float] = None
    deprecated: Optional[str] = None  # reason/replacement if deprecated


SCHEMA: Dict[str, Field] = {
    "ATLAS_MODEL_FILE": Field("str"),
    "ATLAS_MODEL_NAME": Field("str"),
    "ATLAS_MODELS_DIR": Field("str"),
    "ATLAS_CTX_SIZE": Field("int", min=512, max=2_000_000),
    "ATLAS_PARALLEL_SLOTS": Field("int", min=1, max=64),
    "ATLAS_UBATCH": Field("int", min=1, max=100_000),
    "ATLAS_BATCH": Field("int", min=1, max=100_000),
    "ATLAS_KV_TYPE_K": Field("enum", enum=("f16", "q8_0", "q4_0")),
    "ATLAS_KV_TYPE_V": Field("enum", enum=("f16", "q8_0", "q4_0")),
    "ATLAS_BACKEND": Field("enum", enum=("cuda", "rocm", "vulkan", "metal")),
    "ATLAS_GPU_INDEX": Field("int", min=0, max=64),
    "ATLAS_LOG_FORMAT": Field("enum", enum=("line", "json")),
    "ATLAS_LLAMA_PORT": Field("port"),
    "ATLAS_PROXY_PORT": Field("port"),
    "ATLAS_V3_PORT": Field("port"),
    # services/proxy/cmd/atlas-endpoint/main.go accepts only Go strconv.ParseBool forms, not yes/no.
    "ATLAS_SAVED_START": Field("enum", enum=_GO_BOOLS),
    "ATLAS_SESSION_STORE": Field("enum", enum=_GO_BOOLS),
    "ATLAS_SESSION_RETENTION_DAYS": Field("int", min=1, max=3650),
    "ATLAS_PLAN_THINKING": Field("str"),
    "ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED": Field("bool"),
    "ATLAS_CONTROL_VECTOR_LAYER_RANGE": Field("str"),
    "ATLAS_CONTROL_VECTOR_SCALE": Field("float"),
    # GPU-vendor overlay knobs. Read by the rocm/vulkan compose files
    # rather than the base one, so they are only set on those installs —
    # but they are still ordinary .env keys and must not be called typos.
    "ATLAS_GFX_TARGET": Field("str"),
    "ATLAS_ROCM_TAG": Field("str"),
    "ATLAS_HSA_OVERRIDE_GFX_VERSION": Field("str"),
    "ATLAS_UBUNTU_TAG": Field("str"),
    "ATLAS_VK_DEVICE_SELECT": Field("str"),
    "ATLAS_SERVICE_TOKEN_FILE": Field("str"),
    "ATLAS_CONFIG_SCHEMA_VERSION": Field("int", min=1),
    # str/path knobs (presence-only)
    "ATLAS_IMAGE_TAG": Field("str"),
    "ATLAS_GHCR_OWNER": Field("str"),
    "ATLAS_SECRETS_DIR": Field("str"),
    "ATLAS_MACOS_PREFIX": Field("str"),
    "ATLAS_LLAMA_HOST": Field("str"),
    # Written by `atlas init` (wizard-detected GPU vendor + host UID/GID
    # for the endpoint container); validate() must not flag its own output.
    "ATLAS_GPU_VENDOR": Field("str"),
    "ATLAS_PROXY_UID": Field("int", min=0),
    "ATLAS_PROXY_GID": Field("int", min=0),
    "ATLAS_VIDEO_GID": Field("str"),
    "ATLAS_RENDER_GID": Field("str"),
    "ATLAS_LLAMA_USER": Field("str"),
    # ASA control-vector path (entrypoint-v3.1.sh); the
    # _SCALE/_LAYER_RANGE/_ALLOW_UNVERIFIED tuning knobs are above.
    "ATLAS_CONTROL_VECTOR": Field("str"),
    # TUI: proxy base URL, debug log path, mouse capture (on/off).
    "ATLAS_PROXY_URL": Field("str"),
    "ATLAS_TUI_LOG": Field("str"),
    "ATLAS_TUI_MOUSE": Field("str"),
    # Removed keys: ignored on read, flagged as deprecated on validate.
    "ATLAS_CANDIDATES": Field("str",
        deprecated="removed; the candidate step left release 4.0"),
    "ATLAS_V3_CANDIDATES": Field("str",
        deprecated="removed; the candidate step left release 4.0"),
    "ATLAS_EVIDENCE_CHAIN": Field("str",
        deprecated="removed; the evidence chain left release 4.0"),
    "ATLAS_V3_URL": Field("str",
        deprecated="removed with the evidence chain; the endpoint does not call the V3 service"),
    "ATLAS_V3_MODEL_CALLS": Field("str",
        deprecated=_LEFT_WITH_EVIDENCE_CHAIN),
    "ATLAS_V3_REPAIRS": Field("str",
        deprecated=_LEFT_WITH_EVIDENCE_CHAIN),
    "ATLAS_V3_STAGES_OFF": Field("str",
        deprecated=_LEFT_WITH_EVIDENCE_CHAIN),
    "ATLAS_V3_TELEMETRY_DIR": Field("str",
        deprecated="removed; the V3 repair stages left release 4.0"),
    "ATLAS_ENABLE_TRAINING": Field("bool",
        deprecated="removed; training is always available"),
    "ATLAS_REGISTRY": Field("str",
        deprecated="removed; the registry is in-package"),
    "ATLAS_REDIS_MAXMEMORY": Field("str",
        deprecated="removed; the lens keeps no state"),
    "ATLAS_REDIS_MEM": Field("str",
        deprecated="removed; the lens keeps no state"),
    "SQLITE_DB_PATH": Field("str",
        deprecated="removed with the pattern cache; the lens keeps no state"),
    "ATLAS_LENS_ONLINE_LEARNING": Field("bool",
        deprecated="removed with the pattern cache it froze"),
    "ATLAS_LENS_HOST_DIR": Field("str",
        deprecated="removed; the proxy no longer collects a lens training corpus"),
    "ATLAS_LENS_DATA_DIR": Field("str",
        deprecated="removed; the proxy no longer collects a lens training corpus"),
    "ATLAS_LENS_RETRAIN_MIN": Field("int",
        deprecated="removed with the lens training corpus and its retrain prompt"),
    "ATLAS_RPG_PLANNING": Field("bool",
        deprecated="removed; RPG planning was cut — see issue #148"),
    "ATLAS_CANDIDATE_POLICY": Field("str",
        deprecated="removed with the 3.x agent loop"),
    "ATLAS_CALL_GRAPH": Field("bool",
        deprecated="removed; the call graph always runs, for Python files"),
    "ATLAS_ALLOW_PICKLE_GX": Field("bool",
        deprecated="removed; the lens loads G(x) from gx_xgboost.json only"),
    "ATLAS_V3_TIMEOUT": Field("int",
        deprecated="removed; a V3 request is bound by counts, not by a clock"),
    "ATLAS_LENS_PORT": Field("port",
        deprecated="removed with the lens service"),
    "ATLAS_LENS_MODELS": Field("str",
        deprecated="removed with the lens service"),
    "ATLAS_EMBED_POOLING": Field("enum", enum=("none", "mean", "cls", "last", "rank"),
        deprecated="removed; the engine serves no embeddings"),
}

# Removed with the 3.x services (#1146): only the 3.x proxy and the sandbox read them.
_REMOVED_WITH_3X_SERVICES = (
    "ATLAS_GRAMMAR_MODE",
    "ATLAS_TRUST_MODE",
    "ATLAS_VERIFY_IN",
    "ATLAS_ALLOWED_ORIGINS",
    "ATLAS_KEEP_LLAMA_WARM",
    "ATLAS_FRESH_SLOT_PER_SESSION",
    "ATLAS_DEDUP_READS",
    "ATLAS_MAX_TOKENS",
    "ATLAS_MAX_COMPLETION_TOKENS",
    "ATLAS_DRY_MULTIPLIER",
    "ATLAS_DRY_BASE",
    "ATLAS_DRY_ALLOWED_LENGTH",
    "ATLAS_DRY_PENALTY_LAST_N",
    "ATLAS_REPEAT_PENALTY",
    "ATLAS_REPEAT_LAST_N",
    "ATLAS_TRANSCRIPTION_SAMPLER",
    "ATLAS_RESTATE_LAST_READ",
    "ATLAS_MAX_TURNS",
    "ATLAS_SANDBOX_PIDS",
    "ATLAS_SANDBOX_UID",
    "ATLAS_SANDBOX_GID",
    "ATLAS_SANDBOX_MAX_EXECUTION_TIME",
    "ATLAS_SANDBOX_PORT",
    "ATLAS_SHELL_SNAPSHOT_MAX_FILES",
    "ATLAS_SHELL_SNAPSHOT_MAX_BYTES",
    "ATLAS_SHELL_SNAPSHOT_MAX_FILE_BYTES",
    "ATLAS_REASONING_BUDGET",
    "ATLAS_PERMISSION_TIMEOUT_SEC",
    "ATLAS_FENCED_FIRST_CONTENT_SEC",
    "ATLAS_FENCED_IDLE_SEC",
    "ATLAS_FENCED_STALL_SEC",
    "ATLAS_ALLOW_CREDENTIAL_READS",
    "ATLAS_PROJECT_DIR",
    "ATLAS_DIAGNOSTIC_HOST_DIR",
    "ATLAS_MAX_READ_BYTES",
    "ATLAS_AGENT_HISTORY_BUDGET",
    "ATLAS_SANDBOX_MEM",
    "ATLAS_SANDBOX_CPUS",
    "ATLAS_SANDBOX_TMP_SIZE",
    "ATLAS_SANDBOX_PIP_SIZE",
    "ATLAS_SANDBOX_CACHE_SIZE",
    # The switch of the network sandbox-net, which left with the V3 sandbox calls.
    "ATLAS_SANDBOX_NET_INTERNAL",
    # Compose gave these only to the 3.x services; the schema did not have them.
    "ATLAS_EXEC_MEMORY_BYTES",
    "ATLAS_EXEC_MAX_PROCESSES",
    "ATLAS_EXEC_OUTPUT_BYTES",
    "ATLAS_EXEC_CONCURRENCY",
    "ATLAS_HOST_MEMORY_BYTES",
    "ATLAS_HOST_RESERVE_BYTES",
    "ATLAS_LLAMA_BUDGET_BYTES",
)
SCHEMA.update({key: Field("str", deprecated="removed with the 3.x services (#1146)")
               for key in _REMOVED_WITH_3X_SERVICES})


def _check_value(key: str, val: str, spec: Field) -> Optional[str]:
    if spec.kind == "bool":
        return _check_bool(key, val)
    if spec.kind == "enum":
        return _check_enum(key, val, spec)
    if spec.kind in ("int", "port"):
        return _check_int(key, val, spec)
    if spec.kind == "float":
        return _check_float(key, val, spec)
    return None  # str: presence only


def _check_bool(key: str, val: str) -> Optional[str]:
    if val.lower() not in _BOOLS:
        return f"{key}={val!r}: expected a boolean ({'/'.join(sorted(_BOOLS))})"
    return None


def _check_enum(key: str, val: str, spec: Field) -> Optional[str]:
    if spec.enum and val not in spec.enum:
        return f"{key}={val!r}: expected one of {spec.enum}"
    return None


def _check_int(key: str, val: str, spec: Field) -> Optional[str]:
    """An integer within the field's range; a port's range is 1 to 65535."""
    try:
        n = int(val)
    except ValueError:
        return f"{key}={val!r}: expected an integer"
    lo = 1 if spec.kind == "port" else spec.min
    hi = 65535 if spec.kind == "port" else spec.max
    if lo is not None and n < lo:
        return f"{key}={n}: below minimum {lo}"
    if hi is not None and n > hi:
        return f"{key}={n}: above maximum {hi}"
    return None


def _check_float(key: str, val: str, spec: Field) -> Optional[str]:
    try:
        f = float(val)
    except ValueError:
        return f"{key}={val!r}: expected a number"
    if spec.min is not None and f < spec.min:
        return f"{key}={f}: below minimum {spec.min}"
    if spec.max is not None and f > spec.max:
        return f"{key}={f}: above maximum {spec.max}"
    return None


def validate(env: Dict[str, str]) -> Dict[str, List[str]]:
    """Return {errors: [...], warnings: [...]}.

    errors: type/range/enum violations (block startup).
    warnings: unknown keys (typos) + deprecated keys (ignored but noisy).
    """
    errors: List[str] = []
    warnings: List[str] = []
    for key, val in env.items():
        if not key.startswith("ATLAS_"):
            continue  # non-ATLAS keys (compose/docker) are out of scope
        spec = SCHEMA.get(key)
        if spec is None:
            warnings.append(f"{key}: unknown ATLAS_ config key (typo?)")
            continue
        if spec.deprecated:
            warnings.append(f"{key}: deprecated — {spec.deprecated}")
            continue
        if val == "":
            continue  # empty = use in-code default
        problem = _check_value(key, val, spec)
        if problem:
            errors.append(problem)
    return {"errors": errors, "warnings": warnings}


def migrate(env: Dict[str, str]) -> Tuple[Dict[str, str], List[str]]:
    """Forward-migrate a config dict to the current schema version.

    Additive + tolerant: deprecated/removed keys are dropped (recorded),
    everything else is preserved. Returns (migrated_env, notes).
    """
    notes: List[str] = []
    out: Dict[str, str] = {}
    for key, val in env.items():
        spec = SCHEMA.get(key)
        if spec and spec.deprecated:
            notes.append(f"dropped {key} (deprecated: {spec.deprecated})")
            continue
        out[key] = val
    out["ATLAS_CONFIG_SCHEMA_VERSION"] = str(CONFIG_SCHEMA_VERSION)
    return out, notes


# ---------------------------------------------------------------------------
# Precedence-aware resolution
# ---------------------------------------------------------------------------
# Documented precedence (highest first): process environment, then the
# compose .env file, then the caller-supplied default. This is the single
# place the layered lookup lives, so every reader agrees (previously each
# call site hand-rolled `os.environ.get(k) or env.get(k)`).

import os as _os


def resolve(key: str, env_file: Optional[Dict[str, str]] = None,
            default: Optional[str] = None,
            environ: Optional[Dict[str, str]] = None) -> Optional[str]:
    """Resolve a config key's raw string value by precedence:
    process env > .env file > default. An empty string in a higher layer
    does NOT shadow a lower one (empty = 'unset' by ATLAS convention)."""
    env = environ if environ is not None else _os.environ
    val = env.get(key)
    if val not in (None, ""):
        return val
    if env_file:
        val = env_file.get(key)
        if val not in (None, ""):
            return val
    return default


