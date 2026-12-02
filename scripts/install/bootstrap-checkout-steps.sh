#!/usr/bin/env bash
# atlas-bootstrap.sh sources this file after it enters the checkout.
# Run the bootstrap to provide these functions and variables:
#   log_step, log_info, log_ok, log_skip, log_warn, log_err, die, retry_download,
#   target_home_dir, run_as_target, ensure_target_profile_path, compose_files_args
#   ATLAS_INSTALL_DIR, ATLAS_RUN_DIR, TARGET_USER, TARGET_UID, TARGET_GID, SUDO,
#   DISTRO_FAMILY, PKG, GPU_VENDOR, DOCKER_PREFIX, BOLD, DIM, GREEN, CYAN, NC,
#   GO_VERSION, GO_SHA256_AMD64, GO_SHA256_ARM64, PIP_NETWORK_ERROR,
#   GO_NOT_A_NETWORK_ERROR, CURL_NOT_A_NETWORK_ERROR

configure_checkout() {
    migrate_legacy_ghcr_owner
    ensure_default_model_selected
    persist_backend_selection
    ensure_service_token

    install_atlas_cli || die "ATLAS CLI installation failed."
    install_go || die "Go installation failed; atlas-tui cannot be built."
    build_atlas_tui || die "atlas-tui build failed."
}

# Read a key's value from ./.env (first match, raw text after `=`).
env_file_value() {
    # `|| true`: under `set -euo pipefail`, an absent key would otherwise
    # exit the whole script when the result is captured in a bare
    # assignment (grep's 1 fails the pipeline) — an absent key must read
    # as empty, not fatal. Broke every install-matrix distro when
    # persist_backend_selection queried the commented-out ATLAS_BACKEND.
    grep -E "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2- || true
}

# ATLAS moved from itigges22/ATLAS to inferstep/ATLAS, and releases after
# the move are published only under ghcr.io/inferstep. Older installs
# carry ATLAS_GHCR_OWNER=itigges22 in .env (atlas init wrote it), which
# outranks the compose default, so an install that follows a moving tag
# (latest, dev) would keep pulling images that no longer update. A
# release-pinned install keeps the old owner: its images live there. An
# owner exported in the shell is an explicit choice and is left alone.
# Same rule as `atlas config migrate` (atlas/upgrade_engine.py).
migrate_legacy_ghcr_owner() {
    local owner tag
    [[ -z "${ATLAS_GHCR_OWNER:-}" ]] || return 0
    owner=$(env_file_value ATLAS_GHCR_OWNER)
    owner="${owner//[\"\']/}"
    [[ "$owner" == "itigges22" ]] || return 0
    tag=$(env_file_value ATLAS_IMAGE_TAG)
    tag="${tag//[\"\']/}"
    if [[ "${tag:-latest}" =~ ^v?[0-9]+(\.[0-9]+)*([.-].*)?$ ]]; then
        log_info "Keeping ATLAS_GHCR_OWNER=itigges22: ATLAS_IMAGE_TAG=${tag} pins a release from before the move. \`atlas upgrade\` moves it with the next release."
        return 0
    fi
    # Rewrite through a temp file and `cat >` so the .env keeps its
    # owner and mode, with no GNU-only `sed -i`.
    if sed -E 's/^ATLAS_GHCR_OWNER=.*/ATLAS_GHCR_OWNER=inferstep/' .env > .env.owner-tmp \
        && cat .env.owner-tmp > .env; then
        log_ok "ATLAS_GHCR_OWNER: itigges22 → inferstep in .env (ATLAS moved to inferstep/ATLAS)"
    else
        log_warn "Could not update ATLAS_GHCR_OWNER in .env; set it to inferstep by hand."
    fi
    rm -f .env.owner-tmp
}

# A group's number on this host, or its name when the host has no such group.
# A name given to Docker resolves in the image, not on the host.
host_gid() {
    local name="$1"
    getent group "$name" | cut -d: -f3 | grep . || echo "$name"
}

# Set key=value in ./.env unless the key already holds a value.
keep_or_set_env_file_value() {
    local key="$1" value="$2"
    if [[ -z "$(env_file_value "$key")" ]]; then
        set_env_file_value "$key" "$value"
    fi
}

# Set (or append) key=value in ./.env.
set_env_file_value() {
    local key="$1" value="$2"
    if grep -qE "^${key}=" .env 2>/dev/null; then
        sed -i "s|^${key}=.*|${key}=${value}|" .env
    else
        printf '%s=%s\n' "$key" "$value" >> .env
    fi
}

ensure_default_model_selected() {
    # .env.example ships ATLAS_MODEL_FILE / ATLAS_MODEL_NAME empty (model
    # selection normally happens in `atlas init`). A one-shot `curl | bash`
    # install never runs the wizard, so an empty selection would kill the
    # model-download step — and even with ATLAS_BOOTSTRAP_SKIP_MODELS=1,
    # compose's ${ATLAS_MODEL_FILE:?} guard. Default to the registry's
    # recommended model (atlas/commands/model_registry.py — the
    # lens-supported development target) so the advertised fully-automatic
    # flow actually completes. An existing non-empty selection is respected.
    local default_model_file="Qwen3.5-9B-Q6_K.gguf"
    local default_model_name="Qwen3.5-9B-Q6_K"
    local default_model_display="Qwen3.5 9B (Q6_K)"

    local model_file model_name
    model_file=$(env_file_value ATLAS_MODEL_FILE)
    model_name=$(env_file_value ATLAS_MODEL_NAME)

    if [[ -z "$model_file" ]]; then
        log_info "No model selected — defaulting to ${default_model_display}; edit .env or run \`atlas init\` to change"
        set_env_file_value ATLAS_MODEL_FILE "$default_model_file"
        set_env_file_value ATLAS_MODEL_NAME "$default_model_name"
        model_file="$default_model_file"
        model_name="$default_model_name"
    elif [[ -z "$model_name" ]]; then
        # Model file chosen but no identifier — derive the conventional
        # name (filename without .gguf) rather than failing downstream.
        model_name="${model_file%.gguf}"
        log_info "ATLAS_MODEL_NAME empty — deriving '$model_name' from ATLAS_MODEL_FILE"
        set_env_file_value ATLAS_MODEL_NAME "$model_name"
    fi

    # Fail early with guidance if the selection is still unusable —
    # compose's ${ATLAS_MODEL_FILE:?} would otherwise fail much later
    # with a terser message.
    model_file=$(env_file_value ATLAS_MODEL_FILE)
    if [[ -z "$model_file" ]]; then
        die "ATLAS_MODEL_FILE is empty in .env — set it (or run \`atlas init\`) and re-run."
    fi
    log_ok "Model selection: $model_file (ATLAS_MODEL_NAME=$(env_file_value ATLAS_MODEL_NAME))"
}

persist_backend_selection() {
    # Record which inference backend matches the detected hardware into .env
    # so every post-install lifecycle command selects the SAME docker-compose
    # overlays the bootstrap used. atlas compose, atlas doctor's start hint,
    # the REPL's proxy recreation, and the compose resolver in atlas/
    # compose.py all read ATLAS_BACKEND; without it they fall back to the base
    # CUDA file and fail on GPU-less hosts with "could not select device
    # driver nvidia". Keys mirror compose_files_args + _OVERLAY_BY_BACKEND:
    #   amd    -> rocm   (deploy/compose/docker-compose.rocm.yml)
    #   nvidia -> cuda   (base file only)
    #   none + /dev/dri  -> vulkan (deploy/compose/docker-compose.vulkan.yml)
    #   none, no /dev/dri -> cpu   (vulkan + cpu overlays, lavapipe)
    # An explicit ATLAS_BACKEND already present in .env is respected.
    local backend newly_recorded=""
    backend=$(env_file_value ATLAS_BACKEND)
    if [[ -n "$backend" ]]; then
        log_ok "Backend already set in .env: ATLAS_BACKEND=$backend"
    else
        case "$GPU_VENDOR" in
            amd)    backend="rocm" ;;
            nvidia) backend="cuda" ;;
            *)
                if [[ -e /dev/dri ]]; then
                    backend="vulkan"
                else
                    backend="cpu"
                fi
                ;;
        esac
        set_env_file_value ATLAS_BACKEND "$backend"
        log_ok "Recorded ATLAS_BACKEND=$backend so later lifecycle commands pick the matching compose overlays"
        newly_recorded=yes
    fi
    if [[ "$backend" == "rocm" || "$backend" == "vulkan" ]]; then
        set_env_file_value ATLAS_VIDEO_GID "$(host_gid video)"
        set_env_file_value ATLAS_RENDER_GID "$(host_gid render)"
        # An existing install keeps its account until `atlas init --reconfigure`.
        if [[ -n "$newly_recorded" ]]; then
            set_env_file_value ATLAS_LLAMA_USER "$(id -u "$TARGET_USER"):$(id -g "$TARGET_USER")"
        fi
    fi
}

# What `atlas init` does for internal auth: the same path, modes and token form.
# The services must run as the user who owns the token, or they cannot read it.
ensure_service_token() {
    keep_or_set_env_file_value ATLAS_PROXY_UID "$TARGET_UID"
    keep_or_set_env_file_value ATLAS_PROXY_GID "$TARGET_GID"
    keep_or_set_env_file_value ATLAS_SANDBOX_UID "$TARGET_UID"
    keep_or_set_env_file_value ATLAS_SANDBOX_GID "$TARGET_GID"
    if [[ "$TARGET_UID" == "0" ]]; then
        log_warn "Installing from a root login: the services, the sandbox among them, run as root. Run as a normal user to avoid this."
    fi
    # A stack started before there was a token left Docker's ./secrets, owned by root.
    if [[ -d secrets && "$(stat -c '%u' secrets)" != "$TARGET_UID" ]]; then
        $SUDO chown -R "$TARGET_UID:$TARGET_GID" secrets \
            || die "secrets/ belongs to another user. Fix: sudo chown -R $TARGET_UID:$TARGET_GID secrets, then run this again."
    fi
    if [[ -f secrets/service-token ]]; then
        log_ok "Service token already present at secrets/service-token (kept)"
        return
    fi
    run_as_target bash -c 'umask 077 && mkdir -p secrets && chmod 700 secrets &&
        printf "atlas-st-%s\n" "$(head -c 32 /dev/urandom | base64 | tr "+/" "-_" | tr -d "=\n")" > secrets/service-token' \
        || die "Could not write secrets/service-token."
    SERVICE_TOKEN_IS_NEW=1
    log_ok "Wrote secrets/service-token (mode 0600) — internal service auth"
}

install_atlas_cli() {
    # The Python CLI (`atlas`, `atlas tui`, `atlas doctor`, `atlas tier`)
    # lives in the `atlas/` Python package. Without `pip install -e .`
    # the user has the repo on disk but no `atlas` command on PATH —
    # they hit "command not found" right after install completes.
    if ! command -v python3 &>/dev/null; then
        log_warn "python3 not found — skipping CLI install. \`atlas\` command will be unavailable."
        log_warn "  Install Python 3.9+ then run: pip install --user -e ."
        return 1
    fi

    # pip is sometimes a separate package on RHEL minimal installs.
    if ! python3 -m pip --version &>/dev/null; then
        log_info "python3-pip missing — installing…"
        case "$DISTRO_FAMILY" in
            debian) $SUDO $PKG install -y python3-pip >/dev/null 2>&1 ;;
            rhel)   $SUDO $PKG install -y python3-pip >/dev/null 2>&1 ;;
        esac
        if ! python3 -m pip --version &>/dev/null; then
            log_warn "couldn't install pip — skipping CLI install."
            log_warn "  Install pip then run: pip install --user -e ."
            return 1
        fi
    fi

    # Editable install needs PEP 660 support, which requires setuptools >= 64
    # AND a pip new enough to call build_editable. Ubuntu 22.04 ships pip 22 +
    # setuptools 59 — both too old; the install fails with "missing the
    # 'build_editable' hook". Upgrade pip + setuptools + wheel into the user
    # site first so the next call uses modern versions.
    #
    # PIP_BREAK_SYSTEM_PACKAGES=1 sidesteps PEP 668 ("externally-managed-
    # environment") on Debian 12 / Ubuntu 23.04+ / Fedora 38+. Older pip
    # ignores it as an unknown env var, so it's safe to always set.
    log_info "Upgrading pip + setuptools (PEP 660 editable install support)…"
    retry_download "The pip and setuptools download" --only-if "$PIP_NETWORK_ERROR" --log "$ATLAS_RUN_DIR/atlas-pip.log" -- \
        run_as_target env PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install --user --upgrade --quiet \
        pip setuptools wheel \
        || log_warn "pip self-upgrade failed; continuing with system pip."

    # This step downloads what the build needs and then builds the package.
    # Only a network error is tried again; a build error stops it at once.
    log_info "Installing ATLAS Python CLI (pip install --user -e .)…"
    if retry_download "The download for the ATLAS CLI install" --only-if "$PIP_NETWORK_ERROR" -- \
        run_as_target env PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install --user -e . --quiet | tee -a "$ATLAS_RUN_DIR/atlas-pip.log"; then
        log_ok "ATLAS CLI installed"
    else
        log_warn "pip install failed (exit ${PIPESTATUS[0]}). Last 20 lines of $ATLAS_RUN_DIR/atlas-pip.log:"
        tail -20 "$ATLAS_RUN_DIR/atlas-pip.log" >&2 || true
        log_warn "  Recovery: cd $ATLAS_INSTALL_DIR && pip install --user -e ."
        return 1
    fi

    # Ensure ~/.local/bin is on PATH for future shells. pip puts the
    # `atlas` script there; without it on PATH, `atlas tui` says
    # "command not found" until the user manually adds it. Append to the
    # target user's .bashrc only if it's not already present.
    local target_home
    target_home=$(target_home_dir)
    ensure_target_profile_path '.local/bin' 'export PATH="$HOME/.local/bin:$PATH"' \
        || { log_warn "could not persist ~/.local/bin on PATH"; return 1; }

    # Quick check: can we resolve `atlas` for the target user?
    if [[ -x "$target_home/.local/bin/atlas" ]]; then
        log_ok "atlas binary at: $target_home/.local/bin/atlas"
    else
        log_warn "pip reported success but $target_home/.local/bin/atlas is missing."
        return 1
    fi
    return 0
}

install_go() {
    # The TUI is a Go binary. services/proxy/go.mod requires 1.24+, clients/tui/go.mod
    # requires 1.26+. With Go 1.21+ auto-toolchain (default), installing
    # any 1.24+ is enough — Go transparently downloads the newer
    # toolchain when building tui. We pick 1.24 as the install target
    # since it's the proven floor and the smallest stable download.
    local need_version="1.24"
    local install_version="${ATLAS_GO_VERSION:-$GO_VERSION}"

    # Already have new-enough Go? A previous bootstrap may have installed it
    # under /usr/local/go while this non-login process still lacks that PATH.
    local go_cmd=""
    go_cmd=$(command -v go 2>/dev/null || true)
    if [[ -z "$go_cmd" && -x /usr/local/go/bin/go ]]; then
        go_cmd="/usr/local/go/bin/go"
    fi
    if [[ -n "$go_cmd" ]]; then
        local cur
        cur=$("$go_cmd" version 2>/dev/null | awk '{print $3}' | sed 's/^go//')
        if [[ -n "$cur" ]]; then
            # Compare major.minor only — patch is irrelevant for capability.
            local cur_mm need_mm
            cur_mm=$(echo "$cur" | awk -F. '{printf "%d.%d", $1, $2}')
            need_mm=$(echo "$need_version" | awk -F. '{printf "%d.%d", $1, $2}')
            if [[ "$(printf '%s\n%s\n' "$need_mm" "$cur_mm" | sort -V | head -1)" == "$need_mm" ]]; then
                if [[ "$go_cmd" == /usr/local/go/bin/go ]]; then
                    export PATH="/usr/local/go/bin:$PATH"
                    ensure_target_profile_path '/usr/local/go/bin' 'export PATH="/usr/local/go/bin:$PATH"' \
                        || { log_warn "could not persist /usr/local/go/bin on PATH"; return 1; }
                fi
                log_ok "Go $cur already installed (need $need_version+)"
                return 0
            fi
            log_info "Go $cur is older than $need_version — installing $install_version…"
        fi
    else
        log_info "Installing Go $install_version (required for atlas-tui)…"
    fi

    local arch go_sha256
    case "$(uname -m)" in
        x86_64)  arch="amd64"; go_sha256="$GO_SHA256_AMD64" ;;
        aarch64) arch="arm64"; go_sha256="$GO_SHA256_ARM64" ;;
        *) log_warn "Unsupported architecture for Go install: $(uname -m). Skipping — atlas-tui will need manual build."; return 1 ;;
    esac

    local go_file="go${install_version}.linux-${arch}.tar.gz"
    # ATLAS_GO_SHA256 replaces the pin. Another version has no pin, so it needs ATLAS_GO_SHA256.
    if [[ -n "${ATLAS_GO_SHA256:-}" ]]; then
        # The value must be one 64-character hash. A bad value stops before the download.
        if [[ ! "$ATLAS_GO_SHA256" =~ ^[0-9a-fA-F]{64}$ ]]; then
            log_warn "ATLAS_GO_SHA256 is not 64 hexadecimal characters, so the Go download did not start."
            log_warn "  Fix: set ATLAS_GO_SHA256 to the 64-character SHA-256 of $go_file from https://go.dev/dl/ and run this script again."
            return 1
        fi
        # sha256sum prints lowercase hashes, so the comparison uses lowercase too.
        go_sha256="${ATLAS_GO_SHA256,,}"
    elif [[ "$install_version" != "$GO_VERSION" ]]; then
        log_warn "ATLAS_GO_VERSION=$install_version has no pinned SHA-256, so the Go download did not start."
        log_warn "  Fix: set ATLAS_GO_SHA256 to the SHA-256 of $go_file from https://go.dev/dl/ and run this script again."
        return 1
    fi

    local go_url="https://go.dev/dl/$go_file"
    local tmp="$ATLAS_RUN_DIR/atlas-go.tar.gz"
    log_info "  Downloading $go_url…"
    if ! retry_download "The Go download" --not-if "$CURL_NOT_A_NETWORK_ERROR" -- curl --proto '=https' --tlsv1.2 -fL -# -o "$tmp" "$go_url"; then
        log_warn "Go download failed — atlas-tui binary will need manual install."
        log_warn "  Recovery: install Go from https://go.dev/dl/ then re-run this script."
        return 1
    fi
    # Hash the file through standard input, so the file path is never read as a list entry.
    if [[ "$(sha256sum < "$tmp")" != "$go_sha256  -" ]]; then
        rm -f "$tmp"
        log_warn "$go_file does not match the SHA-256 $go_sha256, so it was not unpacked."
        log_warn "  Recovery: compare the SHA-256 with https://go.dev/dl/ and run this script again."
        return 1
    fi

    $SUDO rm -rf /usr/local/go
    $SUDO tar -C /usr/local -xzf "$tmp" \
        || { log_warn "Go tarball extract failed."; return 1; }
    rm -f "$tmp"

    # Make Go available in this script's PATH for the build step that follows.
    export PATH="/usr/local/go/bin:$PATH"

    # Persist for the target user's future shells. Skip if already added.
    ensure_target_profile_path '/usr/local/go/bin' 'export PATH="/usr/local/go/bin:$PATH"' \
        || { log_warn "could not persist /usr/local/go/bin on PATH"; return 1; }

    log_ok "Go installed: $(/usr/local/go/bin/go version | awk '{print $3}')"
    return 0
}

build_atlas_tui() {
    # Pre-build the TUI binary so `atlas tui` works immediately. The Python
    # wrapper at atlas/commands/tui.py CAN build on first run, but it
    # only does so silently — and if Go isn't on PATH for that shell yet
    # (because .bashrc wasn't sourced) the user just gets "binary not found
    # and Go is not available". Pre-building dodges both.
    #
    # The Go that install_go() checked or installed, found the same way: the
    # one on the path, else the one under /usr/local/go.
    local go_cmd
    go_cmd=$(command -v go 2>/dev/null || true)
    if [[ -z "$go_cmd" && -x /usr/local/go/bin/go ]]; then
        go_cmd="/usr/local/go/bin/go"
    fi
    if [[ -z "$go_cmd" ]]; then
        log_warn "Go not available — skipping atlas-tui build."
        log_warn "  Recovery: cd $ATLAS_INSTALL_DIR/clients/tui && go build -o ~/.local/bin/atlas-tui ."
        return 1
    fi

    local target_home
    target_home=$(target_home_dir)
    local bin_dir="$target_home/.local/bin"
    local out="$bin_dir/atlas-tui"

    log_info "Building atlas-tui (~30s, downloads Go modules first time)…"

    # Ensure the bin dir exists and is owned by the target user.
    run_as_target mkdir -p "$bin_dir" 2>/dev/null || return 1

    # GOTOOLCHAIN=auto (Go 1.21+ default) handles the tui's go.mod
    # requirement of Go 1.26+ — auto-downloads the newer toolchain even
    # if the installed go is 1.24.
    #
    # The modules are downloaded in a step of their own, which is tried again
    # when it fails. The build then needs no network, and a compile error is
    # not tried again.
    #
    # Go is run by its full path: through sudo, the target user's command
    # gets sudo's own PATH, which may not hold the Go found above.
    set +e
    retry_download "The Go module download" --not-if "$GO_NOT_A_NETWORK_ERROR" -- \
        run_as_target sh -c "cd '$ATLAS_INSTALL_DIR/clients/tui' && '$go_cmd' mod download" | tee "$ATLAS_RUN_DIR/atlas-tui-build.log"
    local rc=${PIPESTATUS[0]}
    if [[ $rc -eq 0 ]]; then
        run_as_target sh -c "cd '$ATLAS_INSTALL_DIR/clients/tui' && '$go_cmd' build -o '$out' ." 2>&1 | tee -a "$ATLAS_RUN_DIR/atlas-tui-build.log"
        rc=${PIPESTATUS[0]}
    fi
    set -e

    if [[ $rc -eq 0 && -x "$out" ]]; then
        log_ok "atlas-tui built: $out"
        return 0
    else
        log_warn "atlas-tui build failed (exit $rc). Log: $ATLAS_RUN_DIR/atlas-tui-build.log"
        log_warn "  Recovery: cd $ATLAS_INSTALL_DIR/clients/tui && go build -o $out ."
        return 1
    fi
}

# ---------------------------------------------------------------------------
# Step 5: Models
# ---------------------------------------------------------------------------

download_models() {
    log_step "Step 5: Selected model weights + compatible Lens artifacts"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_MODELS:-0}" == "1" ]]; then
        log_skip "Skipped (ATLAS_BOOTSTRAP_SKIP_MODELS=1)"
        return
    fi

    if [[ ! -x "./scripts/install/download-models.sh" ]]; then
        die "scripts/install/download-models.sh not found or not executable."
    fi

    log_info "Calling scripts/install/download-models.sh (this can take 10-30 min on first run)…"
    log_info "Progress is shown live below."
    echo
    # Run as the target user so files end up owned by the human, not root.
    # Stream output live (no grep filter — that hid curl's progress bar
    # and any error messages that didn't match the [INFO]/[WARN]/[ERROR]
    # pattern). `tee` preserves the log without breaking line buffering.
    set +e
    run_as_target ./scripts/install/download-models.sh 2>&1 | tee "$ATLAS_RUN_DIR/atlas-models.log"
    local rc=${PIPESTATUS[0]}
    set -e
    echo
    if [[ $rc -eq 0 ]]; then
        log_ok "Model download complete"
    else
        log_err "Model download failed (exit $rc)."
        die "Model download failed — check the live output above, $ATLAS_RUN_DIR/atlas-models.log, disk space, or network."
    fi

    # Lens/ASA artifacts are selected per model by the registry-aware
    # --lens path. Without compatible artifacts, scoring degrades safely.
    log_info "Fetching model-compatible Lens/ASA artifacts…"
    set +e
    run_as_target ./scripts/install/download-models.sh --lens 2>&1 | tee -a "$ATLAS_RUN_DIR/atlas-models.log"
    rc=${PIPESTATUS[0]}
    set -e
    if [[ $rc -eq 0 ]]; then
        log_ok "Model-compatible artifacts ready"
    else
        log_warn "Artifact fetch failed (exit $rc) — service will run with neutral scores."
        log_warn "Recovery: ./scripts/install/download-models.sh --lens"
    fi
}

# ---------------------------------------------------------------------------
# Step 6: docker compose up
# ---------------------------------------------------------------------------

start_compose() {
    log_step "Step 6: Starting services (docker compose up -d)"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_COMPOSE:-0}" == "1" ]]; then
        log_skip "Skipped (ATLAS_BOOTSTRAP_SKIP_COMPOSE=1)"
        return
    fi

    # Use the same DOCKER_PREFIX we set up at the top — handles "user just
    # added to docker group, current shell doesn't know yet" transparently.
    # V3.1.1: when AMD is the detected vendor, splice in the ROCm
    # docker-compose override so /dev/kfd + /dev/dri get passed through
    # and ATLAS_BACKEND=rocm reaches the llama-server container.
    local DC
    DC="$DOCKER_PREFIX docker compose $(compose_files_args)"
    if [[ -n "$DOCKER_PREFIX" ]]; then
        log_warn "Using sudo for docker compose (user not in docker group yet — log out/in to fix)"
    fi
    if [[ "$GPU_VENDOR" == "amd" ]]; then
        log_info "Using ROCm compose override (deploy/compose/docker-compose.rocm.yml)"
    elif [[ -z "$GPU_VENDOR" ]]; then
        if [[ -e /dev/dri ]]; then
            log_info "No GPU vendor detected — using Vulkan overlay (deploy/compose/docker-compose.vulkan.yml)"
        else
            log_warn "No GPU and no /dev/dri — using the CPU override (deploy/compose/docker-compose.cpu.yml, lavapipe)."
            log_warn "Inference will be very slow."
        fi
    fi

    # Pull images first as a separate step so the user can see the layer-by-
    # layer download progress (5 images, ~3GB total on first run). Without
    # this split, `up -d` would silently pull during the up call and only
    # surface output if it fails. PC-052.
    log_info "Pulling images from GHCR (first run: ~3GB across 5 services)…"
    echo
    set +e
    $DC pull 2>&1 | tee "$ATLAS_RUN_DIR/atlas-compose-pull.log"
    local rc=${PIPESTATUS[0]}
    set -e
    echo
    if [[ $rc -ne 0 ]]; then
        log_err "docker compose pull failed (exit $rc). Log: $ATLAS_RUN_DIR/atlas-compose-pull.log"
        log_err "Common causes: GHCR rate-limit, network, or auth (private package)."
        die "Image pull failed — see live output above."
    fi
    log_ok "All images pulled."

    log_info "Starting containers…"
    echo
    # `up -d` keeps a running container, which would never see a new token.
    local up_args=(-d)
    if [[ -n "${SERVICE_TOKEN_IS_NEW:-}" ]]; then
        up_args+=(--force-recreate)
    fi
    set +e
    $DC up "${up_args[@]}" 2>&1 | tee "$ATLAS_RUN_DIR/atlas-compose.log"
    rc=${PIPESTATUS[0]}
    set -e
    echo
    if [[ $rc -ne 0 ]]; then
        log_err "docker compose up failed (exit $rc). Log: $ATLAS_RUN_DIR/atlas-compose.log"
        die "Compose start failed — see live output above."
    fi
    log_ok "Containers started"
}

# ---------------------------------------------------------------------------
# Step 7: Wait for healthy
# ---------------------------------------------------------------------------

wait_for_healthy() {
    log_step "Step 7: Waiting for services to be healthy"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_COMPOSE:-0}" == "1" ]]; then
        log_skip "Skipped (compose was skipped)"
        return
    fi

    local DC
    DC="$DOCKER_PREFIX docker compose $(compose_files_args)"

    local services=(llama-server geometric-lens v3-service sandbox atlas-proxy)
    # 450s: must exceed the llama-server healthcheck budget in
    # docker-compose.yml (start_period 120s + 10 retries × 30s ≈ 420s),
    # otherwise the wait can give up while the container is still
    # legitimately warming up.
    local timeout=450
    local elapsed=0
    local interval=5

    log_info "Waiting up to ${timeout}s for all services to report healthy."
    log_info "Tip: open another terminal and run \`$DC logs -f llama-server\` to watch model load."
    echo

    local last_status=""
    while [[ $elapsed -lt $timeout ]]; do
        local healthy=0
        local total=${#services[@]}
        local status_line=""
        for s in "${services[@]}"; do
            local state
            state=$($DC ps --format '{{.Service}} {{.State}} {{.Health}}' 2>/dev/null \
                    | awk -v s="$s" '$1==s {print $2"/"$3; exit}')
            if [[ "$state" == running/healthy || "$state" == running/ ]]; then
                healthy=$((healthy + 1))
                status_line+="✓"
            elif [[ "$state" == running/starting ]]; then
                status_line+="⠿"
            elif [[ "$state" == running/unhealthy ]]; then
                status_line+="✗"
            else
                status_line+="·"
            fi
        done
        # Print status line on change OR every 30s, so the user sees life signs
        # without flooding the screen on every 5s tick.
        if [[ "$status_line" != "$last_status" || $((elapsed % 30)) -eq 0 ]]; then
            printf "    ${DIM}[%s] %d/%d healthy after %ds (services: %s)${NC}\n" \
                "$status_line" "$healthy" "$total" "$elapsed" "${services[*]}"
            last_status="$status_line"
        fi
        if [[ $healthy -eq $total ]]; then
            log_ok "All $total services healthy after ${elapsed}s"
            return 0
        fi
        sleep $interval
        elapsed=$((elapsed + interval))
    done

    echo
    log_err "Timeout: not all services healthy after ${timeout}s"
    log_err "Current state:"
    $DC ps 2>&1 | sed 's/^/      /' >&2
    log_err "Inspect a stuck service: $DC logs <service-name>"
    return 1
}

# ---------------------------------------------------------------------------
# Step 8: ASA steering vector (BiasBusters #4)
# ---------------------------------------------------------------------------
# Builds /models/ast_edit_steering.gguf so llama-server's
# entrypoint-v3.1.sh appends --control-vector-scaled on every start.
# Pipeline (per services/geometric-lens/asa_calibration/README.md):
#   1. build_cvector_prompts.py turns contrast_pairs.jsonl into
#      positive/negative .txt files
#   2. llama-cvector-generator (shipped in atlas-llama runtime image since
#      May 2026) extracts the residual-stream difference and writes the gguf
#   3. We stop llama-server briefly to free the GPU, run cvector-generator
#      in a one-shot container with a rw models mount, then restart
# No cross-model fallback is safe here. ASA vectors are residual-space
# artifacts tied to one model. If a registry entry publishes a compatible
# vector, `atlas model install-artifacts <name>` installs it earlier; otherwise
# this step trains one locally and degrades to no steering on failure.

load_atlas_keys_from_env_file() {
    # This step reads ATLAS_* keys (models dir, model file/name, ports,
    # image tag) that live in the install's .env, not this process's
    # environment. Load them the same way scripts/install/download-models.sh
    # does: values already set in the environment win, .env fills gaps.
    local env_file="$1"
    if [[ -f "$env_file" ]]; then
        local key value
        while IFS='=' read -r key value; do
            [[ "$key" =~ ^ATLAS_[A-Z0-9_]+$ ]] || continue
            # Strip surrounding quotes from value
            value="${value%\"}"; value="${value#\"}"
            value="${value%\'}"; value="${value#\'}"
            if [[ -z "${!key:-}" ]]; then
                export "$key=$value"
            fi
        done < <(grep -E '^[A-Z][A-Z0-9_]+=' "$env_file")
    fi
}

make_asa_prompt_files() {
    local asa_dir="$1" models_dir="$2"

    # 1. Generate the ignored contrast-pair corpus on demand, then render it
    # with the loaded model's own chat template.
    if [[ ! -s "$asa_dir/contrast_pairs.jsonl" ]]; then
        log_info "Generating model-neutral ASA contrast pairs…"
        if ! run_as_target python3 "$asa_dir/generate_pairs.py" \
             --out "$asa_dir/contrast_pairs.jsonl" --n 1000 --seed 42 \
             >> "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1; then
            log_warn "ASA contrast-pair generation failed — steering remains disabled"
            return 1
        fi
    fi
    log_info "Generating ASA prompt files from $asa_dir/contrast_pairs.jsonl…"
    set +e
    run_as_target python3 "$asa_dir/build_cvector_prompts.py" \
        --pairs "$asa_dir/contrast_pairs.jsonl" \
        --positive "$models_dir/_asa_positive.txt" \
        --negative "$models_dir/_asa_negative.txt" \
        --llama-url "http://localhost:${ATLAS_LLAMA_PORT:-8080}" \
        > "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1
    local rc=$?
    set -e
    if [[ $rc -ne 0 ]] || [[ ! -s "$models_dir/_asa_positive.txt" ]]; then
        log_warn "Prompt file generation failed (exit $rc) — steering remains disabled"
        rm -f "$models_dir/_asa_positive.txt" "$models_dir/_asa_negative.txt"
        return 1
    fi
}

run_cvector_generator() {
    local image="$1" models_dir="$2" model_file="$3"
    local -a gpu_run_args=("${@:4}")
    local DC
    DC="$DOCKER_PREFIX docker compose $(compose_files_args)"

    # 2. Stop llama-server so the GPU is free for the cvector loader.
    log_info "Pausing llama-server briefly to free the GPU…"
    $DC stop llama-server >> "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1 || true

    # 3. Run cvector-generator as a one-shot container with a rw models
    #    mount (the compose mount is :ro on purpose), as the user who owns
    #    that folder. The image's HOME belongs to its own account.
    log_info "Running llama-cvector-generator — this is the slow part (~5 min)…"
    echo
    set +e
    $DOCKER_PREFIX docker run --rm "${gpu_run_args[@]}" \
        --user "$(id -u "$TARGET_USER"):$(id -g "$TARGET_USER")" \
        --env HOME=/tmp \
        -v "$models_dir:/models:rw" \
        --entrypoint llama-cvector-generator \
        "$image" \
        -m "/models/$model_file" \
        --positive-file /models/_asa_positive.txt \
        --negative-file /models/_asa_negative.txt \
        --method mean \
        -o /models/_ast_edit_steering.new.gguf \
        -ngl 99 2>&1 | tee -a "$ATLAS_RUN_DIR/atlas-asa-build.log"
    local rc=${PIPESTATUS[0]}
    set -e
    echo

    # 4. Always restart llama-server, regardless of build outcome.
    log_info "Restarting llama-server…"
    $DC start llama-server >> "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1 || \
        log_warn "llama-server restart returned non-zero — check 'docker compose ps'"
    return "$rc"
}

build_asa_steering_vector() {
    log_step "Step 8: ASA steering vector (~5 min — BiasBusters #4)"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_ASA:-0}" == "1" ]]; then
        log_skip "Skipped (ATLAS_BOOTSTRAP_SKIP_ASA=1)"
        return
    fi

    load_atlas_keys_from_env_file "$ATLAS_INSTALL_DIR/.env"

    # ASA extraction runs the model through llama-cvector-generator — a
    # GPU job. Dispatch per detected vendor; skip cleanly when there is
    # no GPU to run it on (CPU-only Vulkan hosts).
    local -a gpu_run_args=()
    local image_tag="${ATLAS_IMAGE_TAG:-latest}"
    local ghcr_owner="${ATLAS_GHCR_OWNER:-inferstep}"
    local image=""
    case "$GPU_VENDOR" in
        nvidia)
            image="ghcr.io/${ghcr_owner}/atlas-llama:${image_tag}"
            gpu_run_args=(--gpus all)
            ;;
        amd)
            image="ghcr.io/${ghcr_owner}/atlas-llama-rocm:${image_tag}"
            gpu_run_args=(--device=/dev/kfd --device=/dev/dri
                          --group-add "$(host_gid video)" --group-add "$(host_gid render)")
            ;;
        *)
            log_skip "ASA build requires a GPU — skipping (build later with \`atlas asa build\`)"
            return
            ;;
    esac

    local models_dir_raw="${ATLAS_MODELS_DIR:-./models}"
    local models_dir
    if [[ "$models_dir_raw" = /* ]]; then
        models_dir="$models_dir_raw"
    else
        models_dir="$ATLAS_INSTALL_DIR/$models_dir_raw"
    fi
    models_dir="$(realpath "$models_dir" 2>/dev/null || echo "$models_dir")"
    local vector_path="$models_dir/ast_edit_steering.gguf"
    local vector_build_path="$models_dir/_ast_edit_steering.new.gguf"
    local quarantined_vector=""

    local asa_dir="$ATLAS_INSTALL_DIR/services/geometric-lens/asa_calibration"
    if [[ ! -f "$asa_dir/build_cvector_prompts.py" ]] || [[ ! -f "$asa_dir/generate_pairs.py" ]]; then
        log_warn "ASA calibration scripts missing at $asa_dir — steering remains disabled"
        return
    fi

    local DC
    DC="$DOCKER_PREFIX docker compose $(compose_files_args)"
    local model_file="${ATLAS_MODEL_FILE:-}"
    if [[ -z "$model_file" ]]; then
        log_warn "ATLAS_MODEL_FILE is unset — skipping ASA build until a model is selected"
        return
    fi
    if [[ -f "$vector_path" ]] && [[ -s "$vector_path" ]]; then
        if command -v atlas >/dev/null 2>&1 && \
           ATLAS_CONTROL_VECTOR="$vector_path" atlas asa check --no-color \
             >> "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1; then
            log_ok "Compatible ASA steering vector already present ($(du -h "$vector_path" 2>/dev/null | cut -f1)) — skipping build"
            return
        fi
        log_warn "Existing ASA vector is unverified or incompatible with the selected model; rebuilding it"
        quarantined_vector="$vector_path.incompatible"
        mv -f "$vector_path" "$quarantined_vector"
        log_warn "Preserved the prior vector at $quarantined_vector (not auto-loaded)"
    fi

    make_asa_prompt_files "$asa_dir" "$models_dir" || return 0
    local rc=0
    run_cvector_generator "$image" "$models_dir" "$model_file" "${gpu_run_args[@]}" || rc=$?

    # 5. Cleanup intermediate prompt files.
    rm -f "$models_dir/_asa_positive.txt" "$models_dir/_asa_negative.txt"

    if [[ $rc -eq 0 ]] && [[ -s "$vector_build_path" ]]; then
        mv -f "$vector_build_path" "$vector_path"
        printf '%s\n' "${ATLAS_MODEL_NAME:-${model_file%.gguf}}" > "$vector_path.model"
        log_ok "ASA steering vector built ($(du -h "$vector_path" | cut -f1)): $vector_path"
        log_info "  Auto-activates on the next llama-server start via the entrypoint check."
        # Bounce llama-server one more time so it picks up the new vector.
        $DC restart llama-server >> "$ATLAS_RUN_DIR/atlas-asa-build.log" 2>&1 || true
    else
        rm -f "$vector_build_path"
        log_warn "Local ASA build failed (exit $rc). ATLAS will run without steering rather than applying a vector trained for another model. Recovery: services/geometric-lens/asa_calibration/README.md or rerun bootstrap. Log: $ATLAS_RUN_DIR/atlas-asa-build.log. Suppress with ATLAS_BOOTSTRAP_SKIP_ASA=1.${quarantined_vector:+ Prior vector preserved at $quarantined_vector.}"
    fi
}

# ---------------------------------------------------------------------------
# Step 9: doctor (sanity sweep)
# ---------------------------------------------------------------------------

run_doctor() {
    log_step "Step 9: atlas doctor (sanity sweep)"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_COMPOSE:-0}" == "1" ]]; then
        log_skip "Skipped (compose was skipped, no stack to check)"
        return
    fi

    if ! command -v python3 &>/dev/null; then
        log_warn "python3 not found — skipping doctor (doctor is Python)"
        return
    fi

    # Doctor lives in the repo. cd there, run --quick, capture exit code.
    # ATLAS_INSTALL_DIR is set by ensure_repo_and_env; fall back to pwd
    # in the unlikely case it wasn't (e.g. compose was skipped earlier).
    local install_dir="${ATLAS_INSTALL_DIR:-$(pwd)}"
    local doctor_out doctor_rc
    set +e
    doctor_out=$(cd "$install_dir" && python3 -m atlas doctor --quick --no-color 2>&1)
    doctor_rc=$?
    set -e

    if [[ $doctor_rc -ne 0 ]]; then
        log_err "atlas doctor reported failures:"
        echo "$doctor_out" | grep -E "FAIL|WARN" | sed 's/^/      /'
        log_info "Run \`atlas doctor -v\` after install completes for detail."
        return  # Don't block bootstrap; failures are install-time signals
    fi

    # Exit 0 may still include warnings — surface them inline so users
    # don't miss degraded-but-running states.
    local warn_lines
    warn_lines=$(echo "$doctor_out" | grep "WARN" || true)
    if [[ -n "$warn_lines" ]]; then
        log_warn "atlas doctor passed with warnings:"
        echo "$warn_lines" | sed 's/^/      /'
        log_info "Run \`atlas doctor -v\` for the recommended fix."
    else
        log_ok "atlas doctor passed (run \`atlas doctor\` for full check)"
    fi
}

# ---------------------------------------------------------------------------
# Step 8: Ready banner
# ---------------------------------------------------------------------------

print_ready_banner() {
    echo
    echo -e "${GREEN}${BOLD}╭─────────────────────────────────────────────╮${NC}"
    echo -e "${GREEN}${BOLD}│${NC}  ${BOLD}ATLAS is ready.${NC}                            ${GREEN}${BOLD}│${NC}"
    echo -e "${GREEN}${BOLD}╰─────────────────────────────────────────────╯${NC}"
    echo
    echo -e "  ${BOLD}Quick start${NC}"
    echo -e "    ${DIM}# In any project directory you want to code in:${NC}"
    echo -e "    ${CYAN}cd /path/to/your/project${NC}"
    echo -e "    ${CYAN}atlas${NC}                   ${DIM}# launches the TUI chat UI${NC}"
    echo
    echo -e "  ${BOLD}Diagnostics${NC}"
    echo -e "    ${CYAN}atlas doctor${NC}            ${DIM}# verify all services are healthy${NC}"
    echo -e "    ${CYAN}docker compose ps${NC}       ${DIM}# raw container status${NC}"
    echo -e "    ${CYAN}docker compose logs -f${NC}  ${DIM}# stream logs across all services${NC}"
    echo
    echo -e "  ${BOLD}Docs${NC}: https://github.com/inferstep/ATLAS/tree/main/docs"
    echo -e "  ${BOLD}Issues${NC}: https://github.com/inferstep/ATLAS/issues"
    echo
}
