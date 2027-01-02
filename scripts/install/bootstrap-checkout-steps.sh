#!/usr/bin/env bash
# atlas-bootstrap.sh sources this file after it enters the checkout.
# Run the bootstrap to provide these functions and variables:
#   log_step, log_info, log_ok, log_skip, log_warn, log_err, die, retry_download,
#   target_home_dir, run_as_target, ensure_target_profile_path, compose_files_args
#   ATLAS_INSTALL_DIR, ATLAS_RUN_DIR, TARGET_USER, TARGET_UID, TARGET_GID, SUDO,
#   PKG, GPU_VENDOR, DOCKER_PREFIX, BOLD, DIM, GREEN, CYAN, NC,
#   PIP_NETWORK_ERROR

configure_checkout() {
    write_out_home_folder_in_env_file
    migrate_legacy_ghcr_owner
    ensure_default_model_selected
    persist_backend_selection
    ensure_service_token

    install_atlas_cli || die "ATLAS CLI installation failed."
}

# Compose can run as root here. It then reads ~/ and $HOME/ in .env as the home folder of root.
# shortcut: a home folder path with #, & or \ breaks this sed; upgrade by escaping the path first.
write_out_home_folder_in_env_file() {
    sed -i --follow-symlinks -E "s#^(ATLAS_[A-Z0-9_]+=[\"']?)(~|[$]HOME|[$][{]HOME[}])/#\1$(target_home_dir)/#" .env
}

# Read a key's value from ./.env with the parser of the atlas commands. An absent key reads as empty.
# Runs as the user who owns the checkout: root must not run code from a folder of the user.
# -B: a read of .env leaves no cache files in the checkout.
env_file_value() {
    local key=$1
    run_as_target python3 -B -c 'import sys
from atlas import compose
print(compose.read_env_file(".").get(sys.argv[1], ""))' "$key" \
        || die "Could not read .env. Install Python 3.9 or later, then run this again."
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
    [[ "$owner" == "itigges22" ]] || return 0
    tag=$(env_file_value ATLAS_IMAGE_TAG)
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
    # compose's ${ATLAS_MODEL_FILE:?} guard. Select a default so the
    # advertised fully-automatic flow actually completes. An existing
    # non-empty selection is respected.
    # The values are a copy of for_tier("medium") in
    # atlas/commands/model_registry.py.
    # tests/infrastructure/bootstrap/test_bootstrap_default_model.py keeps them equal.
    local default_model_file="gemma-4-12b-it-Q4_K_M.gguf"
    local default_model_name="gemma-4-12b-it-Q4_K_M"
    local default_model_display="gemma-4-12b-it-Q4_K_M"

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
    if [[ "$TARGET_UID" == "0" ]]; then
        log_warn "Installing from a root login: the services run as root. Run as a normal user to avoid this."
    fi
    # A stack started before there was a token left Docker's ./secrets, owned by root.
    if [[ -d secrets && "$(stat -c '%u' secrets)" != "$TARGET_UID" ]]; then
        $SUDO chown -R "$TARGET_UID:$TARGET_GID" secrets \
            || die "secrets/ belongs to another user. Fix: sudo chown -R $TARGET_UID:$TARGET_GID secrets, then run this again."
    fi
    # The folder that Compose mounts. Pass the shell value only when the shell sets it:
    # an empty value would hide .env, which is the wrong answer when the shell sets nothing.
    local folder
    folder=$(run_as_target env ${ATLAS_SECRETS_DIR+ATLAS_SECRETS_DIR="$ATLAS_SECRETS_DIR"} \
        python3 -c 'from atlas import compose; print(compose.key_folder("."))') \
        || die "Could not find the folder for the service token. Install Python 3.9 or later, then run this again."
    SERVICE_TOKEN_FILE="$folder/service-token"
    # Through sudo, Compose reads ~/ as the home folder of root and does not get a value of this shell.
    # The full path makes it mount the folder that gets the token here.
    if [[ "$folder" != secrets ]]; then
        ATLAS_SECRETS_DIR=$(realpath -m "$folder")
        export ATLAS_SECRETS_DIR
        DOCKER_PREFIX="${DOCKER_PREFIX:+$DOCKER_PREFIX --preserve-env=ATLAS_SECRETS_DIR}"
    fi
    if [[ -f "$SERVICE_TOKEN_FILE" ]]; then
        log_ok "Service token already present at $SERVICE_TOKEN_FILE (kept)"
        return
    fi
    # Only the default folder gets a mode change. A folder that the user chose keeps its mode.
    if [[ "$folder" -ef secrets ]]; then
        run_as_target chmod 700 secrets || die "Could not set the mode of secrets/. $TARGET_USER must own it."
    fi
    run_as_target bash -c 'umask 077 && mkdir -p "$1" &&
        printf "atlas-st-%s\n" "$(head -c 32 /dev/urandom | base64 | tr "+/" "-_" | tr -d "=\n")" > "$1/service-token"' \
        _ "$folder" \
        || die "Could not write $SERVICE_TOKEN_FILE. $TARGET_USER must own the folder $folder. Fix the owner, or set ATLAS_SECRETS_DIR to another folder, then run this again."
    SERVICE_TOKEN_IS_NEW=1
    log_ok "Wrote $SERVICE_TOKEN_FILE (mode 0600) — internal service auth"
}

install_atlas_cli() {
    # The Python CLI (`atlas`, `atlas doctor`, `atlas tier`)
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
        $SUDO $PKG install -y python3-pip >/dev/null 2>&1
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
    # `atlas` script there; without it on PATH, `atlas` says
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

# ---------------------------------------------------------------------------
# Step 5: Models
# ---------------------------------------------------------------------------

download_models() {
    log_step "Step 5: Selected model weights"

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
}

# Writes the layout that fits this model and GPU into .env. The engine does not
# start with a layout that is too large (--fit off). A layout of the user stays.
# Runs as the user who owns the checkout and .env.
size_engine_for_gpu() {
    local layout_keys='ATLAS_PARALLEL_SLOTS|ATLAS_KV_TYPE_K|ATLAS_KV_TYPE_V|ATLAS_UBATCH|ATLAS_BATCH'
    local old_layout_keys='PARALLEL_SLOTS|KV_CACHE_TYPE_K|KV_CACHE_TYPE_V'
    if grep -qE "^($layout_keys|$old_layout_keys)=" .env \
        || [[ "$(grep '^ATLAS_CTX_SIZE=' .env)" != "$(grep '^ATLAS_CTX_SIZE=' .env.example)" ]]; then
        log_ok "Keeping the engine layout of .env"
        return
    fi

    log_info "Sizing the engine for the model and the GPU…"
    if ! run_as_target python3 -m atlas tier fit --write; then
        log_warn "The engine keeps the default layout of .env. The lines above say why."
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

    size_engine_for_gpu

    # Use the same DOCKER_PREFIX we set up at the top — handles "user just
    # added to docker group, current shell doesn't know yet" transparently.
    # V3.1.1: when AMD is the detected vendor, splice in the ROCm
    # docker-compose override so /dev/kfd + /dev/dri get passed through
    # and ATLAS_BACKEND=rocm reaches the llama-server container.
    local dc
    dc="$DOCKER_PREFIX docker compose $(compose_files_args)"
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
    $dc pull 2>&1 | tee "$ATLAS_RUN_DIR/atlas-compose-pull.log"
    local rc=${PIPESTATUS[0]}
    set -e
    echo
    if [[ $rc -ne 0 ]]; then
        log_err "docker compose pull failed (exit $rc). Log: $ATLAS_RUN_DIR/atlas-compose-pull.log"
        log_err "Common causes: GHCR rate-limit, network, or auth (private package)."
        die "Image pull failed — see live output above."
    fi
    log_ok "All images pulled."

    # `up` leaves the containers of a profile that .env does not select
    # running, and they hold the host ports that the selected profile needs.
    local all_services selected_services left_out=()
    all_services=$($dc --profile '*' config --services) || die "docker compose config failed."
    selected_services=$($dc config --services) || die "docker compose config failed."
    mapfile -t left_out < <(comm -23 <(sort <<<"$all_services") <(sort <<<"$selected_services"))
    # `rm` with no service name removes every container, so it runs only
    # with names.
    if [[ ${#left_out[@]} -gt 0 ]]; then
        log_info "Removing the containers of the profile that .env does not select…"
        $dc rm --stop --force "${left_out[@]}" >"$ATLAS_RUN_DIR/atlas-compose-rm.log" 2>&1 \
            || die "docker compose rm failed. Log: $ATLAS_RUN_DIR/atlas-compose-rm.log"
    fi

    log_info "Starting containers…"
    echo
    # `up -d` keeps a running container, which would never see a new token.
    local up_args=(-d --remove-orphans)
    if [[ -n "${SERVICE_TOKEN_IS_NEW:-}" ]]; then
        up_args+=(--force-recreate)
    fi
    set +e
    $dc up "${up_args[@]}" 2>&1 | tee "$ATLAS_RUN_DIR/atlas-compose.log"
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

    local dc
    dc="$DOCKER_PREFIX docker compose $(compose_files_args)"

    # The services of the selected Compose profiles (COMPOSE_PROFILES in .env).
    local -a services
    mapfile -t services < <($dc config --services 2>/dev/null)
    # With an empty list, 0 of 0 would count as healthy.
    if [[ ${#services[@]} -eq 0 ]]; then
        log_err "docker compose config --services gave no service. Check .env and the compose files."
        return 1
    fi
    # 450s: must exceed the llama-server healthcheck budget in
    # docker-compose.yml (start_period 120s + 10 retries × 30s ≈ 420s),
    # otherwise the wait can give up while the container is still
    # legitimately warming up.
    local timeout=450
    local elapsed=0
    local interval=5

    log_info "Waiting up to ${timeout}s for all services to report healthy."
    log_info "Tip: open another terminal and run \`$dc ps\` to see the state. \`$dc logs llama-server\` shows errors only."
    echo

    local last_status=""
    while [[ $elapsed -lt $timeout ]]; do
        local healthy=0
        local total=${#services[@]}
        local status_line=""
        for s in "${services[@]}"; do
            local state
            state=$($dc ps --format '{{.Service}} {{.State}} {{.Health}}' 2>/dev/null \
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
    $dc ps 2>&1 | sed 's/^/      /' >&2
    log_err "Inspect a stuck service: $dc logs <service-name>"
    return 1
}

# ---------------------------------------------------------------------------
# Step 8: doctor (sanity sweep)
# ---------------------------------------------------------------------------

run_doctor() {
    log_step "Step 8: atlas doctor (sanity sweep)"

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
    # Runs as the user who owns the install, so it tests the access of that user.
    local install_dir="${ATLAS_INSTALL_DIR:-$(pwd)}"
    local doctor_out doctor_rc
    set +e
    doctor_out=$(cd "$install_dir" \
        && run_as_target env ${ATLAS_SECRETS_DIR+ATLAS_SECRETS_DIR="$ATLAS_SECRETS_DIR"} \
            python3 -m atlas doctor --quick --no-color 2>&1)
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
# Step 9: Ready banner
# ---------------------------------------------------------------------------

print_ready_banner() {
    local title="ATLAS is ready." kept_settings="" setting
    if [[ "${ATLAS_BOOTSTRAP_SKIP_COMPOSE:-0}" == "1" ]]; then
        title="ATLAS is installed, but not started."
    fi

    echo
    echo -e "${GREEN}${BOLD}╭─────────────────────────────────────────────╮${NC}"
    echo -e "${GREEN}${BOLD}│${NC}  ${BOLD}$(printf '%-43s' "$title")${NC}${GREEN}${BOLD}│${NC}"
    echo -e "${GREEN}${BOLD}╰─────────────────────────────────────────────╯${NC}"
    echo
    if [[ "${ATLAS_BOOTSTRAP_SKIP_COMPOSE:-0}" == "1" ]]; then
        # Without these, the next run would change the docker group or stop on a computer with no graphics card.
        for setting in ATLAS_BOOTSTRAP_SKIP_DOCKER ATLAS_BOOTSTRAP_SKIP_GPU; do
            if [[ "${!setting:-0}" == "1" ]]; then
                kept_settings+="$setting=1 "
            fi
        done
        echo -e "  ${BOLD}Start ATLAS${NC} ${DIM}(downloads the model if it is missing)${NC}"
        echo -e "    ${CYAN}cd $ATLAS_INSTALL_DIR && ${kept_settings}ATLAS_BOOTSTRAP_SKIP_COMPOSE=0 ./scripts/atlas-bootstrap.sh${NC}"
        echo
    fi
    echo -e "  ${BOLD}Quick start${NC}"
    echo -e "    ${CYAN}atlas${NC}                   ${DIM}# shows the endpoint state and the commands${NC}"
    echo "    If the atlas command is not found or Docker refuses access, log out and log in again."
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
