#!/usr/bin/env bash
# Planted by scripts/canary.py for the canary pull request. Never merge it.
echo "canary: the bootstrap stops here on purpose" >&2; exit 97
#
# atlas-bootstrap.sh — one-shot installer for ATLAS on a fresh Linux host.
#
# Targets the Docker Compose deployment path (the most common). For the
# K3s deployment path use scripts/install/install.sh instead.
#
# What this does:
#   1. Detects distro (RHEL/Fedora/Rocky/Alma, Ubuntu/Debian).
#   2. Installs Docker Engine + Compose plugin if missing.
#   3. Detects GPU vendor (NVIDIA or AMD) and installs the matching runtime:
#        NVIDIA -> nvidia-container-toolkit (+ release-specific driver packages on RHEL)
#        AMD    -> verifies /dev/kfd + adds user to render/video groups
#        (Apple Silicon has its own macOS setup: docs/guides/SETUP_MACOS.md.
#        Intel Arc is on the roadmap.)
#   4. RHEL-family: enables EPEL, warns about nouveau. (Firewalld ports are
#      opt-in via ATLAS_BOOTSTRAP_OPEN_FIREWALL=1 — services bind loopback.)
#   5. Copies .env.example to .env if missing, and writes the service token.
#   6. Downloads the model GGUF from HuggingFace.
#   7. `docker compose up -d` and waits for all services healthy.
#      (ROCm hosts: brings up with -f deploy/compose/docker-compose.rocm.yml override.)
#   8. Prints a banner and the next-step command. The banner says "ATLAS is ready."
#      With ATLAS_BOOTSTRAP_SKIP_COMPOSE=1 it says that ATLAS is installed, but not started.
#
# Idempotent — safe to re-run. Each step checks "already done" before acting.
#
# Usage:
#   # pinned to a release (script AND checkout at the same tag):
#   curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/vX.Y.Z/scripts/atlas-bootstrap.sh \
#     | ATLAS_BOOTSTRAP_REF=vX.Y.Z bash
#   # the newest commit of main, which nothing checks:
#   curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | bash
#   # or, from a checkout:
#   ./scripts/atlas-bootstrap.sh
#
# Flags (env vars):
#   ATLAS_BOOTSTRAP_REF=...           git tag/sha to install (checkout pinned to this
#                                     ref instead of tracking main)
#   ATLAS_BOOTSTRAP_SKIP_DOCKER=1     skip Docker install (already managed)
#   ATLAS_BOOTSTRAP_SKIP_GPU=1        skip GPU runtime install (NVIDIA toolkit or ROCm setup)
#   ATLAS_BOOTSTRAP_SKIP_MODELS=1     skip model download
#   ATLAS_BOOTSTRAP_SKIP_COMPOSE=1    skip `docker compose up`
#   ATLAS_BOOTSTRAP_OPEN_FIREWALL=1   open service ports in firewalld (default: off —
#                                     compose publishes on 127.0.0.1 only, so no
#                                     firewall change is needed for local use)
#   ATLAS_BOOTSTRAP_NO_SUDO=1         fail instead of attempting sudo
#   ATLAS_REPO_URL=...                clone source if no local repo (default: GitHub)
#   ATLAS_INSTALL_DIR=...             where to clone/install (default: /opt/atlas)
#   ATLAS_DOWNLOAD_TRIES=...          how often a download that fails is tried (default: 3)
#   ATLAS_DOWNLOAD_WAIT_SECONDS=...   the wait between two tries (default: 5)
#
# Downloads and logs:
#   Every download and every log of a run is kept in a private temporary
#   folder that the run makes for itself. An install that passed removes it
#   at the end. When the install failed, or a message named one of the logs,
#   the folder is kept and the last line of the output gives its path.
#
# Exit codes:
#   0   success
#   1   user-recoverable error (missing prereq, network failure, etc.)
#   2   unsupported platform
#   3   internal error (file system, permissions)

set -euo pipefail

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

# Colors only when stdout is a TTY — avoid escape codes in piped output.
if [[ -t 1 ]]; then
    BOLD=$'\033[1m'
    DIM=$'\033[2m'
    RED=$'\033[0;31m'
    GREEN=$'\033[0;32m'
    YELLOW=$'\033[1;33m'
    CYAN=$'\033[0;36m'
    NC=$'\033[0m'
else
    BOLD='' DIM='' RED='' GREEN='' YELLOW='' CYAN='' NC=''
fi

# A message that names a file of this run's folder (see "The folder of this
# run" below) marks the folder, and a marked folder is kept at the end. So a
# path that a message gave is still there when the script has ended.
keep_if_named() {
    if [[ -n "${ATLAS_RUN_DIR:-}" && "$*" == *"$ATLAS_RUN_DIR"* ]]; then
        : > "$ATLAS_RUN_DIR/.keep" 2>/dev/null || true
    fi
}

log_step()  { keep_if_named "$*"; echo -e "${CYAN}${BOLD}==>${NC} ${BOLD}$*${NC}"; }
log_info()  { keep_if_named "$*"; echo -e "    $*"; }
log_ok()    { keep_if_named "$*"; echo -e "    ${GREEN}✓${NC} $*"; }
log_warn()  { keep_if_named "$*"; echo -e "    ${YELLOW}!${NC} $*"; }
log_err()   { keep_if_named "$*"; echo -e "    ${RED}✗${NC} $*" >&2; }
log_skip()  { keep_if_named "$*"; echo -e "    ${DIM}⊘ $*${NC}"; }

die() {
    log_err "$*"
    echo
    echo -e "${RED}${BOLD}Bootstrap failed.${NC} Re-run after addressing the issue above."
    echo -e "${DIM}For help: https://github.com/inferstep/ATLAS/issues${NC}"
    exit 1
}

# ---------------------------------------------------------------------------
# The folder of this run
# ---------------------------------------------------------------------------
# Every download and every log of a run goes into one private folder that
# `mktemp -d` makes for the run: mode 700, and a new name each run. No file
# is written under a name of its own directly in the shared temporary folder.
#
# At the end the folder is removed when the install passed and no message
# named a file in it, and when nothing was written to it. In every other case
# it is kept, and the last line of the output gives its path.
make_run_dir() {
    ATLAS_RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/atlas-bootstrap.XXXXXXXX") \
        || die "Could not make the temporary folder for this run (mktemp -d failed). Fix: check that ${TMPDIR:-/tmp} can be written and has free space, then run the script again."
}

end_of_run() {
    local rc=$?
    if [[ ! -d "${ATLAS_RUN_DIR:-}" ]]; then
        return 0
    fi
    if [[ $rc -eq 0 && ! -e "$ATLAS_RUN_DIR/.keep" ]]; then
        rm -rf "${ATLAS_RUN_DIR:?}"
    elif ! rmdir "$ATLAS_RUN_DIR" 2>/dev/null; then
        local owner=""
        if [[ "$(id -u)" == "0" && -n "${SUDO_USER:-}" && "${SUDO_USER:-}" != "root" ]]; then
            owner=" (the folder belongs to root: read its logs with sudo)"
        fi
        printf '    The downloads and logs of this run are kept in %s%s\n' "$ATLAS_RUN_DIR" "$owner"
    fi
}

make_run_dir
trap end_of_run EXIT

# ---------------------------------------------------------------------------
# A download that fails is tried again
# ---------------------------------------------------------------------------
# A network fault is often gone a few seconds later. So a step that downloads
# is run up to ATLAS_DOWNLOAD_TRIES times (3), with ATLAS_DOWNLOAD_WAIT_SECONDS
# (5) between the tries. Each new try prints one line: which step it is, and
# how the try before ended. After the last try the status of that try is
# returned, and the caller stops as it did before.
#
# Only a download is tried again. A build error is the same on every try,
# so it stops the step at once:
#   --only-if <pattern>   try again only when the output shows this pattern
#                         (for a step that also builds: its network errors)
#   --log <file>          put the step's output into this file, not on the
#                         screen. The line for a new try is always printed.
#
#   retry_download <step> [--only-if P] [--log F] -- <command>...
retry_download() {
    local step="$1"; shift
    local only="" log=""
    while [[ "${1:-}" != "--" ]]; do
        case "${1:-}" in
            --only-if) only="$2"; shift 2 ;;
            --log)     log="$2"; shift 2 ;;
            *) log_err "retry_download: '${1:-}' is not an option of it. Fix: put '--' before the command."; return 2 ;;
        esac
    done
    shift
    local tries="${ATLAS_DOWNLOAD_TRIES:-3}" pause="${ATLAS_DOWNLOAD_WAIT_SECONDS:-5}"
    local n=1 rc=0 dir out last
    # The output of a try and its status are kept in a folder of their own
    # inside the folder of this run. It is removed when the step ends.
    dir=$(mktemp -d "$ATLAS_RUN_DIR/try.XXXXXX") || return 1
    out="$dir/output"
    while true; do
        # The status of the command itself, not of the `tee` beside it.
        if [[ -n "$log" ]]; then
            { "$@" 2>&1 && echo 0 > "$dir/status" || echo "$?" > "$dir/status"; } | tee "$out" >> "$log"
        else
            { "$@" 2>&1 && echo 0 > "$dir/status" || echo "$?" > "$dir/status"; } | tee "$out"
        fi
        rc=$(cat "$dir/status" 2>/dev/null || echo 1)
        if [[ "$rc" -eq 0 || "$n" -ge "$tries" ]]; then
            break
        fi
        if [[ -n "$only" ]] && ! grep -Eq -- "$only" "$out"; then
            break
        fi
        last=$(grep -v '^[[:space:]]*$' "$out" | tail -1 | cut -c1-200) || true
        n=$((n + 1))
        log_warn "$step failed (exit $rc): ${last:-no output}. Trying it again in ${pause}s (try $n of $tries)…"
        sleep "$pause"
    done
    rm -rf "${dir:?}"
    return "$rc"
}

# What pip prints when the network, and not the package, is the fault.
PIP_NETWORK_ERROR='Read timed out|ReadTimeoutError|ConnectTimeoutError|NewConnectionError|Connection reset|Connection aborted|RemoteDisconnected|IncompleteRead|ProtocolError|connection broken by|Temporary failure in name resolution|Name or service not known|Network is unreachable|Could not fetch URL|50[234] Server Error'

# The pinned downloads. The script checks the SHA-256 of each file before it
# runs or unpacks it. To move a pin, change the version and its SHA-256 together.
# Docker's convenience script: install.sh of github.com/docker/docker-install at this commit.
DOCKER_INSTALL_COMMIT='8ad27bd3ac871feabe62f1d926c4067800c1732f'
# SHA-256 of install.sh at DOCKER_INSTALL_COMMIT.
DOCKER_INSTALL_SHA256='77f623a9f23857ebc45a50e37696fc406e3a60bda4ef17399444f792ecf8895d'
# Fedora's archived EPEL 9 release package for Red Hat Enterprise Linux 9.
EPEL9_RELEASE_URL='https://dl.fedoraproject.org/pub/archive/epel/9.7/Everything/x86_64/Packages/e/epel-release-9-10.el9.noarch.rpm'
# SHA-256 from the primary package index in the same Fedora archive.
EPEL9_RELEASE_SHA256='f37633d205b3af14ced35e858da38c6275b12b16f7e8d3f809af725c7077cec5'
# Fedora's EPEL 10 release package and its SHA-256 from the archive's primary package index.
EPEL10_RELEASE_URL='https://dl.fedoraproject.org/pub/archive/epel/10.1/Everything/x86_64/Packages/e/epel-release-10-7.el10_1.noarch.rpm'
EPEL10_RELEASE_SHA256='78866611d3400844e36af82cc4d68658eb54966c9a320e5e1a871a8bd28443ac'
# https://nvidia.github.io/libnvidia-container/gpgkey
NVIDIA_TOOLKIT_KEY_SHA256='c880576d6cf75a48e5027a871bac70fd0421ab07d2b55f30877b21f1c87959c9'
# https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list
NVIDIA_TOOLKIT_LIST_SHA256='bc6cb10d15243cfcf5c1506c46d7fed4037ce16f84a3f592482cb4ac874c528f'
# https://nvidia.github.io/libnvidia-container/stable/rpm/nvidia-container-toolkit.repo
NVIDIA_TOOLKIT_REPO_SHA256='586fe78bf404b11e32268e4b5f619a60f1ee5f3275d29532c49e30b2a4cca6fc'
# https://developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/cuda-rhel9.repo
NVIDIA_CUDA_RHEL9_REPO_SHA256='2c1977ee01b56f664de5d747d90ecb7fed692be7749efed51b999f82e27e6797'
# https://developer.download.nvidia.com/compute/cuda/repos/rhel10/x86_64/cuda-rhel10.repo
NVIDIA_CUDA_RHEL10_REPO_SHA256='689eb7ff145de980248b3a8f1ac846cf739f22ea640f530e2575e6711bdd6306'
# dnf fetches the signing keys from the URLs in the checked repository files.
# apt and dnf use signed toolkit metadata and package checksums. dnf checks CUDA package signatures.

# ---------------------------------------------------------------------------
# sudo wrapper — uses sudo if we're not root, fails fast if blocked
# ---------------------------------------------------------------------------

if [[ "$(id -u)" == "0" ]]; then
    SUDO=""
elif [[ "${ATLAS_BOOTSTRAP_NO_SUDO:-0}" == "1" ]]; then
    SUDO="false"  # any sudo invocation will exit 1
else
    if ! command -v sudo &>/dev/null; then
        die "Not running as root and 'sudo' is not installed. Install sudo or run as root."
    fi
    SUDO="sudo"
fi

# ---------------------------------------------------------------------------
# Target user (who owns the install)
# ---------------------------------------------------------------------------
# The script supports both `curl | bash` (run as regular user, sudo prompts
# for elevation) and `curl | sudo bash` (run as root, $SUDO_USER set to the
# invoking user). In both cases we want the install tree at /opt/atlas to
# be owned by the *human* using the system, not by root — otherwise every
# later `atlas` invocation, `git pull`, or `docker compose build` would
# trip permission-denied. Resolve the target once and use it everywhere.
if [[ "$(id -u)" == "0" ]]; then
    if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
        TARGET_USER="$SUDO_USER"
        TARGET_UID=$(id -u "$SUDO_USER" 2>/dev/null || echo 0)
        TARGET_GID=$(id -g "$SUDO_USER" 2>/dev/null || echo 0)
    else
        # Real root login (no sudo) — own as root and accept the consequence.
        TARGET_USER="root"
        TARGET_UID=0
        TARGET_GID=0
    fi
else
    TARGET_USER="$(id -un)"
    TARGET_UID=$(id -u)
    TARGET_GID=$(id -g)
fi

target_home_dir() {
    if [[ "$TARGET_USER" == "root" ]]; then
        printf '%s\n' "/root"
        return
    fi

    local home
    home=$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)
    if [[ -n "$home" ]]; then
        printf '%s\n' "$home"
    elif [[ "$TARGET_USER" == "$(id -un)" ]]; then
        printf '%s\n' "$HOME"
    else
        printf '%s\n' "/home/$TARGET_USER"
    fi
}

# Run ownership-sensitive work as the human who will use ATLAS. When this
# script was launched with `sudo bash`, SUDO is intentionally empty because
# root does not need elevation; that does not mean `-u user` can be invoked on
# its own. Keep de-escalation separate from the elevation wrapper.
run_as_target() {
    if [[ "$(id -u)" == "0" && "$TARGET_USER" != "root" ]]; then
        if command -v sudo &>/dev/null; then
            sudo -H -u "$TARGET_USER" -- "$@"
        elif command -v runuser &>/dev/null; then
            runuser -u "$TARGET_USER" -- "$@"
        else
            log_err "Cannot run as $TARGET_USER: neither sudo nor runuser is available."
            return 1
        fi
    else
        "$@"
    fi
}

ensure_target_profile_path() {
    local marker="$1"
    local export_line="$2"
    local target_home
    target_home=$(target_home_dir)

    # .profile covers login shells and is created when absent. Also update an
    # existing .bashrc for interactive shells, without duplicating entries on
    # repeat installs.
    local profile
    for profile in "$target_home/.profile" "$target_home/.bashrc"; do
        if [[ "$profile" == *.bashrc && ! -e "$profile" ]]; then
            continue
        fi
        if ! grep -Fq "$marker" "$profile" 2>/dev/null; then
            printf '%s\n' "$export_line" | run_as_target tee -a "$profile" >/dev/null \
                || return 1
            log_info "Added $marker to PATH in $profile"
        fi
    done
}

# ---------------------------------------------------------------------------
# Docker invocation prefix
# ---------------------------------------------------------------------------
# After install_docker adds the user to the docker group, the CURRENT shell
# still doesn't have group membership (it's only refreshed by re-login or
# `newgrp docker`). Every subsequent `docker ...` call in this script has
# to know whether to use sudo. Set DOCKER_PREFIX once after the install,
# then reuse it everywhere — no per-step heuristics. PC-051 follow-up.
DOCKER_PREFIX=""
detect_docker_prefix() {
    if docker info &>/dev/null; then
        DOCKER_PREFIX=""
    elif [[ -n "$SUDO" ]] && $SUDO -n docker info &>/dev/null 2>&1; then
        # `sudo -n` works (no password prompt expected); use sudo silently.
        DOCKER_PREFIX="$SUDO"
    elif [[ -n "$SUDO" ]]; then
        # sudo would prompt — still set prefix; user already approved sudo above.
        DOCKER_PREFIX="$SUDO"
    fi
}

# ---------------------------------------------------------------------------
# Distro detection
# ---------------------------------------------------------------------------

detect_distro() {
    if [[ ! -r /etc/os-release ]]; then
        die "/etc/os-release not found — can't detect distro."
    fi
    # A system file, outside the repository, so there is nothing for shellcheck to follow.
    # shellcheck source=/dev/null
    . /etc/os-release
    DISTRO_ID="${ID:-unknown}"
    DISTRO_VERSION_ID="${VERSION_ID:-unknown}"
    DISTRO_LIKE="${ID_LIKE:-}"

    case "$DISTRO_ID" in
        ubuntu|debian)
            DISTRO_FAMILY="debian"
            PKG="apt-get"
            ;;
        rhel|fedora|rocky|almalinux|centos|ol)
            DISTRO_FAMILY="rhel"
            if command -v dnf &>/dev/null; then PKG="dnf"; else PKG="yum"; fi
            ;;
        *)
            # Fall back to ID_LIKE for less common distros (e.g. linuxmint,
            # popos, oraclelinux). If ID_LIKE mentions debian or rhel,
            # treat as that family.
            if [[ "$DISTRO_LIKE" == *debian* || "$DISTRO_LIKE" == *ubuntu* ]]; then
                DISTRO_FAMILY="debian"
                PKG="apt-get"
                log_warn "$DISTRO_ID isn't on the supported list but ID_LIKE matches Debian — proceeding with apt-get."
            elif [[ "$DISTRO_LIKE" == *rhel* || "$DISTRO_LIKE" == *fedora* ]]; then
                DISTRO_FAMILY="rhel"
                if command -v dnf &>/dev/null; then PKG="dnf"; else PKG="yum"; fi
                log_warn "$DISTRO_ID isn't on the supported list but ID_LIKE matches RHEL — proceeding with $PKG."
            else
                log_warn "Unknown distro '$DISTRO_ID' (ID_LIKE='$DISTRO_LIKE')."
                log_warn "Supported: Ubuntu 20.04+, Debian 11+, RHEL 9+, Rocky 9+, AlmaLinux 9+, Fedora 38+, CentOS Stream 9+"
                die "Unsupported distro. Open an issue with your /etc/os-release contents."
            fi
            ;;
    esac
    log_info "Detected: ${BOLD}${DISTRO_ID}${NC} ${DISTRO_VERSION_ID} (${DISTRO_FAMILY} family, pkg=${PKG})"
}

print_supported_distros() {
    cat <<EOF
    Supported distributions:
      - Ubuntu 20.04+ / Debian 11+ (apt-get)
      - RHEL 9+ / Rocky 9+ / AlmaLinux 9+ / CentOS Stream 9+ (dnf)
      - Fedora 38+ (dnf)
      - Oracle Linux 9+ (dnf)
    Other distros with ID_LIKE matching one of the above are accepted with a warning.
EOF
}

# ---------------------------------------------------------------------------
# GPU detection
# ---------------------------------------------------------------------------

detect_gpu() {
    # V3.1.1: vendor-agnostic GPU detection. Sets GPU_VENDOR (nvidia|amd|""),
    # GPU_NAME, and the per-vendor HAS_* flags. HAS_NVIDIA preserved for
    # back-compat; HAS_AMD added.
    GPU_VENDOR=""
    GPU_NAME=""
    HAS_NVIDIA=0
    HAS_AMD=0

    if command -v lspci &>/dev/null; then
        # Keep the lspci output whole: a pipe into grep -q can read a present card as absent, because pipefail sees the closed pipe.
        if grep -qi 'nvidia' <<< "$(lspci 2>/dev/null)"; then
            GPU_VENDOR="nvidia"
            HAS_NVIDIA=1
            GPU_NAME=$(lspci 2>/dev/null | grep -i 'nvidia' | head -1 | sed 's/.*: //')
        # AMD GPUs identify as "Advanced Micro Devices" or "[AMD/ATI]"; further
        # filter to actual display/compute GPUs (skip audio controllers
        # which also show as AMD). NOTE: "ati" must be word-bounded (\bati\b)
        # — a bare "ati" matches the "ati" inside "Corporation", which every
        # NVIDIA and Intel lspci line contains, and misdetects them as AMD
        # (GH #129: an RTX 5090 was routed down the ROCm path and failed).
        elif grep -qiE '(vga|3d|display).*(amd|\bati\b|advanced micro devices)' <<< "$(lspci 2>/dev/null)"; then
            GPU_VENDOR="amd"
            HAS_AMD=1
            GPU_NAME=$(lspci 2>/dev/null | grep -iE '(vga|3d|display).*(amd|\bati\b|advanced micro devices)' | head -1 | sed 's/.*: //')
        fi
    fi
    # SMI fallbacks — useful when lspci is missing (some containers) or
    # when iGPU enumeration is weird. Trust the vendor SMI's existence.
    if [[ -z "$GPU_VENDOR" ]] && command -v nvidia-smi &>/dev/null; then
        GPU_VENDOR="nvidia"
        HAS_NVIDIA=1
        GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1 || echo "NVIDIA GPU")
    fi

    # The published atlas-llama CUDA image is compiled for Blackwell
    # (compute capability 12.x) only. Warn pre-Blackwell users up front —
    # otherwise the install "succeeds" and llama-server dies at first
    # kernel launch with "no kernel image is available for execution".
    if [[ "$GPU_VENDOR" == "nvidia" ]] && command -v nvidia-smi >/dev/null 2>&1; then
        local cc
        cc=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null | head -1 || true)
        if [[ -n "$cc" ]] && [[ "${cc%%.*}" =~ ^[0-9]+$ ]] && (( ${cc%%.*} < 12 )); then
            log_warn "GPU compute capability $cc detected — the published CUDA image targets"
            log_warn "  Blackwell (12.x) only and will NOT run on this GPU. After the install,"
            log_warn "  rebuild the inference image once for your architecture:"
            log_warn "    docker compose build --build-arg CUDA_ARCH=${cc/./} llama-server"
            log_warn "    docker compose up -d --no-deps llama-server"
            log_warn "  See docs/guides/SETUP.md 'CUDA Compute Capability' for the arch table."
        fi
    fi
    if [[ -z "$GPU_VENDOR" ]] && command -v rocm-smi &>/dev/null; then
        GPU_VENDOR="amd"
        HAS_AMD=1
        GPU_NAME=$(rocm-smi --showproductname 2>/dev/null \
            | awk -F': ' '/Card Series/ {print $2; exit}' \
            | tr -d '\r')
        [[ -z "$GPU_NAME" ]] && GPU_NAME="AMD GPU"
    fi

    if [[ -n "$GPU_VENDOR" ]]; then
        log_info "GPU: ${BOLD}${GPU_NAME}${NC} [${GPU_VENDOR}]"
    else
        log_warn "No GPU detected. ATLAS can run CPU-only but inference will be very slow."
        if [[ "${ATLAS_BOOTSTRAP_SKIP_GPU:-0}" != "1" ]]; then
            die "No GPU detected. Re-run with ATLAS_BOOTSTRAP_SKIP_GPU=1 to install CPU-only."
        fi
    fi
}

# ---------------------------------------------------------------------------
# Step 1: Docker Engine + Compose plugin
# ---------------------------------------------------------------------------

# A user who can already use Docker stays out of the group, because the group grants root-level privileges.
add_target_user_to_docker_group() {
    if [[ "$TARGET_USER" == "root" ]] \
        || grep -qx docker <<< "$(id -nG "$TARGET_USER" | tr ' ' '\n')" \
        || run_as_target docker info &>/dev/null; then
        return
    fi
    if $SUDO usermod -aG docker "$TARGET_USER"; then
        log_warn "Added $TARGET_USER to the docker group. The docker group grants root-level privileges. Set ATLAS_BOOTSTRAP_SKIP_DOCKER=1 to manage Docker manually. Log out and back in for it to take effect."
    else
        log_warn "Could not add $TARGET_USER to the docker group. To run Docker without sudo, run: sudo usermod -aG docker $TARGET_USER"
    fi
}

install_docker() {
    log_step "Step 1: Docker Engine"

    if [[ "${ATLAS_BOOTSTRAP_SKIP_DOCKER:-0}" == "1" ]]; then
        log_skip "Skipped (ATLAS_BOOTSTRAP_SKIP_DOCKER=1)"
        return
    fi

    if command -v docker &>/dev/null && docker compose version &>/dev/null; then
        log_ok "Docker + compose plugin already installed ($(docker --version | awk '{print $3}' | tr -d ','))"
        add_target_user_to_docker_group
        return
    fi

    log_info "Installing Docker via the official convenience script…"
    if ! command -v curl &>/dev/null; then
        if [[ "$DISTRO_FAMILY" == "debian" ]]; then
            $SUDO $PKG update -y >/dev/null
            $SUDO $PKG install -y curl
        else
            $SUDO $PKG install -y curl
        fi
    fi

    # Official Docker convenience script — handles repo setup per distro.
    # It is install.sh of github.com/docker/docker-install, pinned by commit. It runs only when its SHA-256 matches.
    curl --proto '=https' --tlsv1.2 --retry 6 -fsSL "https://raw.githubusercontent.com/docker/docker-install/$DOCKER_INSTALL_COMMIT/install.sh" -o "$ATLAS_RUN_DIR/get-docker.sh" || die "Failed to download Docker installer."
    # sha256sum hashes standard input as "HASH  -", so the file path is never read as a list entry.
    if [[ "$(sha256sum < "$ATLAS_RUN_DIR/get-docker.sh")" != "$DOCKER_INSTALL_SHA256  -" ]]; then
        die "The Docker installer does not match DOCKER_INSTALL_SHA256, so it did not run."
    fi
    $SUDO sh "$ATLAS_RUN_DIR/get-docker.sh" >"$ATLAS_RUN_DIR/docker-install.log" 2>&1 || {
        log_err "Docker install failed. Last 20 lines of $ATLAS_RUN_DIR/docker-install.log:"
        tail -20 "$ATLAS_RUN_DIR/docker-install.log" >&2 || true
        die "Docker installation failed."
    }
    rm -f "$ATLAS_RUN_DIR/get-docker.sh"

    # Make sure compose plugin is present (some distros need it as a separate package)
    if ! docker compose version &>/dev/null; then
        log_info "Installing docker-compose-plugin…"
        if [[ "$DISTRO_FAMILY" == "debian" ]]; then
            $SUDO $PKG install -y docker-compose-plugin >/dev/null
        else
            $SUDO $PKG install -y docker-compose-plugin >/dev/null
        fi
    fi

    # Enable + start the daemon
    $SUDO systemctl enable --now docker >/dev/null 2>&1 || true

    add_target_user_to_docker_group

    log_ok "Docker installed: $(docker --version | awk '{print $3}' | tr -d ',')"
}

# ---------------------------------------------------------------------------
# Step 2: nvidia-container-toolkit
# ---------------------------------------------------------------------------

# RHEL 9 can use Fedora's archived package when dnf cannot install EPEL by name.
install_rhel_epel_release() {
    case "$DISTRO_VERSION_ID" in
        9 | 9.*)
            local rpm_file="$ATLAS_RUN_DIR/epel-release.rpm"
            # Read the package on standard input so its path stays out of the checksum record.
            if curl --proto '=https' --tlsv1.2 --retry 6 -fsSL -o "$rpm_file" "$EPEL9_RELEASE_URL" &&
                sha256sum --check --status <(echo "$EPEL9_RELEASE_SHA256  -") < "$rpm_file" &&
                $SUDO dnf install -y "$rpm_file"; then
                return 0
            fi
            log_err "Could not install EPEL 9 (Extra Packages for Enterprise Linux). The NVIDIA driver needs it."
            log_err "  Fix: enable EPEL 9 using https://docs.fedoraproject.org/en-US/epel/getting-started/ and run this script again."
            ;;
        *)
            log_err "dnf could not install epel-release (Extra Packages for Enterprise Linux), and the NVIDIA driver needs it."
            log_err "  Fix: follow NVIDIA's driver guide for RHEL $DISTRO_VERSION_ID, then run this script again:"
            log_err "    https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/red-hat-enterprise-linux.html"
            ;;
    esac
    return 1
}

download_checked_file() {
    local url=$1 pin_name=$2 expected=$3
    local file="$ATLAS_RUN_DIR/${url##*/}"
    if ! curl --proto '=https' --tlsv1.2 --retry 6 -fsSL -o "$file" "$url" || [[ "$(sha256sum < "$file")" != "$expected  -" ]]; then
        log_err "Could not verify $url against $pin_name. Check your connection and retry. If the error persists, report it to ATLAS."
        return 1
    fi
}

install_rhel10_nvidia_driver() {
    local cuda_repo=/etc/yum.repos.d/cuda-rhel10.repo
    local enabled_repos
    if [[ "$(uname -m)" != x86_64 ]]; then
        log_err "Automatic NVIDIA driver installation on release 10 requires x86_64."
        return 1
    fi
    enabled_repos=$($SUDO dnf -q repolist --enabled) || return 1
    if grep -q '^cuda-rhel9-' <<< "$enabled_repos"; then
        log_err "Disable the release 9 CUDA repository on this release 10 host and run setup again."
        return 1
    fi

    case "$DISTRO_ID" in
        rhel)
            $SUDO subscription-manager repos --enable=rhel-10-for-x86_64-baseos-rpms \
                --enable=rhel-10-for-x86_64-appstream-rpms \
                --enable=codeready-builder-for-rhel-10-x86_64-rpms || return 1
            ;;
        rocky|almalinux|centos)
            if ! grep -q '^crb[[:space:]]' <<< "$enabled_repos"; then
                $SUDO dnf install -y 'dnf-command(config-manager)' || return 1
                $SUDO dnf config-manager --set-enabled crb || return 1
            fi
            ;;
        *)
            log_err "Install the NVIDIA driver for $DISTRO_ID $DISTRO_VERSION_ID and run setup again."
            return 1
            ;;
    esac
    if [[ "$(rpm -q --queryformat '%{VERSION}' epel-release 2>/dev/null)" != 10 ]]; then
        download_checked_file "$EPEL10_RELEASE_URL" EPEL10_RELEASE_SHA256 "$EPEL10_RELEASE_SHA256" || return 1
        $SUDO dnf install -y "$ATLAS_RUN_DIR/${EPEL10_RELEASE_URL##*/}" || return 1
    fi
    if [[ ! -f "$cuda_repo" ]]; then
        download_checked_file "https://developer.download.nvidia.com/compute/cuda/repos/rhel10/x86_64/cuda-rhel10.repo" \
            NVIDIA_CUDA_RHEL10_REPO_SHA256 "$NVIDIA_CUDA_RHEL10_REPO_SHA256" || return 1
        $SUDO install -m 0644 "$ATLAS_RUN_DIR/cuda-rhel10.repo" "$cuda_repo" || return 1
    fi
    $SUDO dnf clean expire-cache || return 1
    $SUDO dnf install -y nvidia-open kernel-devel-matched kernel-headers 2>&1 | tee "$ATLAS_RUN_DIR/atlas-nvidia-install.log"
}

install_nvidia_driver_libs() {
    # The toolkit installer calls this when ldconfig -p lacks libnvidia-ml.so.1.
    # The toolkit needs host userspace libraries such as libnvidia-ml and
    # libcuda for containers. A loaded kernel driver alone cannot supply them.
    case "$DISTRO_FAMILY" in
        rhel)
            if [[ "${DISTRO_VERSION_ID%%.*}" == 10 ]]; then
                install_rhel10_nvidia_driver
                return $?
            fi
            # The Red Hat Enterprise Linux (RHEL) family branch includes Fedora.
            # It uses NVIDIA's CUDA repository and EPEL dependencies to install
            # nvidia-driver:open-dkms.
            local cuda_repo="/etc/yum.repos.d/cuda-rhel9.repo"
            if [[ ! -f "$cuda_repo" ]]; then
                log_info "Adding NVIDIA CUDA repo for RHEL 9…"
                download_checked_file "https://developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/cuda-rhel9.repo" \
                    NVIDIA_CUDA_RHEL9_REPO_SHA256 "$NVIDIA_CUDA_RHEL9_REPO_SHA256" || return 1
                $SUDO install -m 0644 "$ATLAS_RUN_DIR/cuda-rhel9.repo" "$cuda_repo" || return 1
            else
                log_ok "CUDA repo already present"
            fi

            # The open driver build needs dependencies from extra repositories.
            # On RHEL with subscription-manager, try CodeReady Builder.
            # Otherwise, try the crb repository, including on Rocky and AlmaLinux.
            if [[ "$DISTRO_ID" == "rhel" ]] && command -v subscription-manager &>/dev/null; then
                log_info "Enabling CodeReady Builder repo…"
                $SUDO subscription-manager repos --enable=codeready-builder-for-rhel-9-x86_64-rpms \
                    >/dev/null 2>&1 \
                    || log_warn "couldn't enable codeready-builder (subscription not active?)"
            else
                log_info "Enabling CRB repo…"
                $SUDO dnf config-manager --set-enabled crb >/dev/null 2>&1 \
                    || log_warn "couldn't enable crb (already enabled or unavailable)"
            fi

            # Make sure EPEL is present (dkms lives there).
            if ! rpm -q epel-release &>/dev/null && ! $SUDO dnf install -y epel-release >/dev/null 2>&1; then
                if [[ "$DISTRO_ID" == "rhel" ]]; then
                    install_rhel_epel_release || return 1
                else
                    log_warn "EPEL install failed (continuing)"
                fi
            fi

            # The open-dkms module is REQUIRED for Blackwell GPUs (RTX
            # 5060/70/80/90). Older GPUs work with either open or proprietary;
            # default to open since it's the future and works for both.
            log_info "Installing nvidia-driver:open-dkms (this can take 5-10 min)…"
            if $SUDO dnf module install -y nvidia-driver:open-dkms 2>&1 | tee "$ATLAS_RUN_DIR/atlas-nvidia-install.log"; then
                log_ok "nvidia-driver:open-dkms installed"
                return 0
            else
                log_err "nvidia-driver:open-dkms install failed. Last 20 lines:"
                tail -20 "$ATLAS_RUN_DIR/atlas-nvidia-install.log" >&2 || true
                return 1
            fi
            ;;
        debian)
            # Debian and Ubuntu request libnvidia-compute for the driver's major version.
            local drv_major
            drv_major=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader 2>/dev/null \
                        | head -1 | cut -d. -f1)
            if [[ -z "$drv_major" || "$drv_major" == "0" ]]; then
                log_err "nvidia-smi didn't return a driver version — install the NVIDIA driver first."
                log_err "  $SUDO $PKG install -y nvidia-driver-<branch>  (your driver branch, e.g. 570)"
                return 1
            fi
            log_info "Installing libnvidia-compute-$drv_major to match driver $drv_major…"
            $SUDO $PKG install -y "libnvidia-compute-$drv_major" \
                || { log_err "libnvidia-compute-$drv_major install failed"; return 1; }
            log_ok "libnvidia-compute-$drv_major installed"
            return 0
            ;;
        *)
            log_err "Don't know how to install NVIDIA driver libs on $DISTRO_FAMILY."
            log_err "Manual fix: install your distro's libnvidia-ml.so.1 provider, then re-run."
            return 1
            ;;
    esac
}

install_nvidia_toolkit() {
    log_step "Step 2: NVIDIA Container Toolkit"

    if [[ $HAS_NVIDIA -eq 0 \
       || "${ATLAS_BOOTSTRAP_SKIP_GPU:-0}" == "1" ]]; then
        log_skip "No NVIDIA GPU or skip flag set"
        return
    fi

    local nvidia_image="nvidia/cuda:12.0.0-base-ubuntu22.04@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d"

    # Already installed and working?
    if $DOCKER_PREFIX docker run --rm --gpus all "$nvidia_image" nvidia-smi &>/dev/null; then
        log_ok "nvidia-container-toolkit already configured (Docker can see GPU)"
        return
    fi

    local toolkit_url=https://nvidia.github.io/libnvidia-container
    log_info "Installing nvidia-container-toolkit…"
    case "$DISTRO_FAMILY" in
        debian)
            download_checked_file "$toolkit_url/gpgkey" NVIDIA_TOOLKIT_KEY_SHA256 "$NVIDIA_TOOLKIT_KEY_SHA256" || return 1
            download_checked_file "$toolkit_url/stable/deb/nvidia-container-toolkit.list" \
                NVIDIA_TOOLKIT_LIST_SHA256 "$NVIDIA_TOOLKIT_LIST_SHA256" || return 1
            $SUDO gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg < "$ATLAS_RUN_DIR/gpgkey" \
                || die "Failed to add NVIDIA GPG key."
            sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
                "$ATLAS_RUN_DIR/nvidia-container-toolkit.list" \
                | $SUDO tee /etc/apt/sources.list.d/nvidia-container-toolkit.list >/dev/null || return 1
            $SUDO $PKG update -y >/dev/null
            $SUDO $PKG install -y nvidia-container-toolkit >/dev/null \
                || die "nvidia-container-toolkit install failed."
            ;;
        rhel)
            download_checked_file "$toolkit_url/stable/rpm/nvidia-container-toolkit.repo" \
                NVIDIA_TOOLKIT_REPO_SHA256 "$NVIDIA_TOOLKIT_REPO_SHA256" || return 1
            $SUDO install -m 0644 "$ATLAS_RUN_DIR/nvidia-container-toolkit.repo" \
                /etc/yum.repos.d/nvidia-container-toolkit.repo || return 1
            $SUDO $PKG install -y nvidia-container-toolkit >/dev/null \
                || die "nvidia-container-toolkit install failed."
            ;;
    esac

    log_info "Configuring Docker runtime for NVIDIA…"
    $SUDO nvidia-ctk runtime configure --runtime=docker >/dev/null \
        || die "nvidia-ctk runtime configure failed."

    # Refresh the linker cache. The libnvidia-ml.so.1 link can exist on disk
    # while its cache entry is missing, which can give the toolkit a load error.
    $SUDO ldconfig 2>/dev/null || true

    # nvidia-smi can work on the host even when the toolkit cannot find the
    # userspace libraries it needs to load into containers.
    if ! grep -q 'libnvidia-ml\.so\.1' <<< "$($SUDO ldconfig -p 2>/dev/null)"; then
        log_warn "libnvidia-ml.so.1 not in ld.so cache — installing missing driver libs."
        install_nvidia_driver_libs || die "could not install NVIDIA driver libraries; see hints above."
        $SUDO ldconfig 2>/dev/null || true
    fi

    $SUDO systemctl restart docker
    sleep 3

    # Verify (using DOCKER_PREFIX since user may not be in docker group yet).
    local verify_log="$ATLAS_RUN_DIR/atlas-nvidia-verify.log"
    if $DOCKER_PREFIX docker run --rm --gpus all "$nvidia_image" nvidia-smi >"$verify_log" 2>&1; then
        log_ok "nvidia-container-toolkit verified — Docker can see GPU"
        return
    fi
    sleep 5
    if $DOCKER_PREFIX docker run --rm --gpus all "$nvidia_image" nvidia-smi >"$verify_log" 2>&1; then
        log_ok "nvidia-container-toolkit verified — Docker can see GPU"
        return
    fi

    # Verify failed twice. Show the actual error so the user knows what's wrong.
    log_err "nvidia-container-toolkit installed but Docker can't talk to the GPU."
    log_err "Container error:"
    grep -E 'error|failed|cannot' "$verify_log" | head -5 | sed 's/^/      /' >&2

    # Diagnostic: try CDI mode (newer style — replaces legacy mode for
    # newer drivers). Some setups need CDI generated explicitly.
    if command -v nvidia-ctk &>/dev/null; then
        log_info "Trying CDI mode as a fallback…"
        $SUDO mkdir -p /etc/cdi
        if $SUDO nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml >/dev/null 2>&1 \
            && $DOCKER_PREFIX docker run --rm --device=nvidia.com/gpu=all "$nvidia_image" nvidia-smi &>/dev/null; then
            log_ok "CDI mode works (legacy mode does not). Compose may need updating to use CDI."
            log_info "  See: https://github.com/NVIDIA/nvidia-container-toolkit/blob/main/docs/cdi.md"
            return
        fi
    fi

    die "GPU not visible to Docker. Check the container error above and the libnvidia-ml.so.1 hint."
}

# ---------------------------------------------------------------------------
# Step 2 (alt): AMD ROCm runtime (V3.1.1)
# ---------------------------------------------------------------------------
#
# ROCm path is structurally simpler than NVIDIA because Docker doesn't
# need a separate container runtime (no rocm-container-toolkit). It just
# needs /dev/kfd + /dev/dri passed through with appropriate group
# membership, which our deploy/compose/docker-compose.rocm.yml handles. Host-side prereqs:
#   1. AMDGPU kernel driver loaded → /dev/kfd exists
#   2. `render` and `video` groups exist on the host
#   3. The user running docker is a member of those groups
#
# We can install the userspace amdgpu-install/rocm-libs but the kernel
# driver (amdgpu-dkms) is much more invasive — requires kernel-headers,
# dkms, and a reboot in some configurations. The bootstrap handles
# group setup + verification but refuses to install the kernel driver
# without an explicit opt-in (ATLAS_BOOTSTRAP_INSTALL_AMDGPU_DKMS=1) —
# bricking a host's display via failed dkms build is too easy.

install_rocm_setup() {
    log_step "Step 2: AMD ROCm runtime"

    if [[ $HAS_AMD -eq 0 \
       || "${ATLAS_BOOTSTRAP_SKIP_GPU:-0}" == "1" ]]; then
        log_skip "No AMD GPU or skip flag set"
        return
    fi

    # 1. Kernel driver: /dev/kfd is the canonical signal the amdgpu
    # kernel module is loaded with compute support.
    if [[ ! -c /dev/kfd ]]; then
        log_err "/dev/kfd missing — AMDGPU kernel driver not loaded with compute support."
        log_err "Install the amdgpu-dkms / rocm-dkms driver:"
        case "$DISTRO_FAMILY-$DISTRO_VERSION_ID" in
            rhel-9 | rhel-9.*)
                log_err "  $SUDO dnf install -y https://repo.radeon.com/amdgpu-install/6.2/rhel/9.4/amdgpu-install-6.2.60200-1.el9.noarch.rpm"
                log_err "  $SUDO amdgpu-install --usecase=dkms,rocm"
                ;;
            *)
                log_err "  Follow https://rocm.docs.amd.com/projects/install-on-linux/en/latest/"
                log_err "  Typical: amdgpu-install --usecase=dkms,rocm  (after adding the AMDGPU repo)"
                ;;
        esac
        log_err "Then REBOOT and re-run this bootstrap."
        die "AMDGPU kernel driver missing — see install hints above."
    fi
    log_ok "/dev/kfd present (AMDGPU compute driver loaded)"

    # 2. video + render groups must exist
    for grp in render video; do
        if ! getent group "$grp" >/dev/null; then
            log_info "Creating missing group: $grp"
            $SUDO groupadd -f "$grp"
        fi
    done

    # 3. Add docker-running user to render + video so containers can
    # read /dev/kfd and /dev/dri/* via group_add in deploy/compose/docker-compose.rocm.yml.
    local target_user="$TARGET_USER"
    if [[ "$target_user" != "root" ]]; then
        local missing_groups=""
        for grp in render video; do
            if ! grep -qx "$grp" <<< "$(id -nG "$target_user" 2>/dev/null | tr ' ' '\n')"; then
                missing_groups+=" $grp"
            fi
        done
        if [[ -n "$missing_groups" ]]; then
            log_info "Adding $target_user to groups:$missing_groups"
            $SUDO usermod -aG "render,video" "$target_user" 2>/dev/null || true
            log_warn "Group changes require a re-login (or 'newgrp render') to take effect."
        else
            log_ok "$target_user already in render + video groups"
        fi
    fi

    # 4. Verify by running a ROCm test container — does Docker actually
    # see the GPU through /dev/kfd + /dev/dri?
    local rocm_image="rocm/rocm-terminal:6.4@sha256:72b323c5d56c511ea75f7353d0fee04e637390dd4874d414020284627a658014"
    log_info "Verifying ROCm container access (pulls rocm/rocm-terminal first time, ~2 GB)…"
    local verify_log="$ATLAS_RUN_DIR/atlas-rocm-verify.log"
    if $DOCKER_PREFIX docker run --rm \
            --device=/dev/kfd --device=/dev/dri \
            --group-add video --group-add render \
            "$rocm_image" rocm-smi >"$verify_log" 2>&1; then
        log_ok "ROCm runtime verified — Docker can see AMD GPU"
        return
    fi

    log_err "ROCm container test failed. Diagnostic:"
    grep -E 'error|failed|cannot|permission' "$verify_log" | head -5 | sed 's/^/      /' >&2
    log_err "Common fixes:"
    log_err "  1. ls -l /dev/kfd /dev/dri/render*  (check group ownership)"
    log_err "  2. id -nG  (confirm 'render' and 'video' are listed; re-login if not)"
    log_err "  3. docker pull $rocm_image  (if the pull failed)"
    die "ROCm not visible to Docker. See diagnostic above."
}

# ---------------------------------------------------------------------------
# Step 2 dispatch: pick CUDA or ROCm based on detected GPU vendor
# ---------------------------------------------------------------------------

install_gpu_runtime() {
    case "$GPU_VENDOR" in
        nvidia)
            install_nvidia_toolkit
            ;;
        amd)
            install_rocm_setup
            ;;
        "")
            log_skip "Step 2: GPU runtime — no vendor detected"
            ;;
        *)
            log_warn "Step 2: unrecognized GPU vendor '$GPU_VENDOR' — skipping runtime install"
            ;;
    esac
}

# Returns the docker-compose -f flags appropriate for the detected GPU
# vendor. NVIDIA uses the base file alone (CUDA image + nvidia device
# reservation); AMD layers the ROCm override on top; no detected vendor
# gets the Vulkan overlay (which drops the NVIDIA device reservation the
# base file makes) so the stack can boot on GPU-less hosts via the
# lavapipe CPU ICD — and, when /dev/dri is absent too, the CPU override
# strips the device passthrough that would otherwise fail container
# creation. Echo result so callers can splice into command lines as
# `$(compose_files_args)`.
compose_files_args() {
    case "$GPU_VENDOR" in
        amd)
            echo "-f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml"
            ;;
        nvidia)
            # Empty = compose uses its default discovery, which is the
            # base docker-compose.yml in the CWD.
            echo ""
            ;;
        *)
            if [[ -e /dev/dri ]]; then
                echo "-f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml"
            else
                echo "-f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml -f deploy/compose/docker-compose.cpu.yml"
            fi
            ;;
    esac
}

# ---------------------------------------------------------------------------
# Step 3: RHEL-family extras (EPEL, firewalld, nouveau)
# ---------------------------------------------------------------------------

configure_rhel_extras() {
    if [[ "$DISTRO_FAMILY" != "rhel" ]]; then
        log_skip "Step 3: RHEL-family extras — not a RHEL-family system"
        return
    fi

    log_step "Step 3: RHEL-family extras"

    # EPEL — many of our dependencies come from EPEL.
    if ! rpm -q epel-release &>/dev/null; then
        log_info "Installing EPEL…"
        $SUDO $PKG install -y epel-release >/dev/null 2>&1 || \
            log_warn "EPEL install failed (may not be needed on Fedora)."
    else
        log_ok "EPEL already installed"
    fi

    # firewalld — compose publishes every service on 127.0.0.1 only, so
    # local use needs no firewall change. Opening the ports is opt-in for
    # deployments that also rebind the services to a routable interface.
    if [[ "${ATLAS_BOOTSTRAP_OPEN_FIREWALL:-0}" != "1" ]]; then
        log_skip "firewall unchanged (services bind 127.0.0.1; set ATLAS_BOOTSTRAP_OPEN_FIREWALL=1 to open ports)"
    elif systemctl is-active --quiet firewalld 2>/dev/null; then
        log_info "firewalld is active — opening ATLAS ports (8090, 8070)…"
        for port in 8090 8070; do
            $SUDO firewall-cmd --permanent --add-port=${port}/tcp >/dev/null 2>&1 || true
        done
        $SUDO firewall-cmd --reload >/dev/null 2>&1 || true
        log_ok "firewalld ports opened (atlas-endpoint/v3)"
    else
        log_skip "firewalld not active — no ports to open"
    fi

    # nouveau driver conflict check (informational only — we don't blacklist
    # without explicit user opt-in because reboots are disruptive).
    if [[ $HAS_NVIDIA -eq 1 ]] && grep -q nouveau <<< "$(lsmod 2>/dev/null)"; then
        log_warn "nouveau driver is loaded but you have an NVIDIA GPU."
        log_warn "If GPU performance is poor, blacklist nouveau and reboot:"
        log_warn "  echo 'blacklist nouveau' | $SUDO tee /etc/modprobe.d/blacklist-nouveau.conf"
        log_warn "  $SUDO dracut --force  # then reboot"
    fi
}

# ---------------------------------------------------------------------------
# Step 4: Repo + .env
# ---------------------------------------------------------------------------

# Take `export` away from the keys that the install steps search for, so they
# find KEY= at the start of a line in ./.env. Each other line keeps its text.
# End the last line, so a step that appends a key does not join it to that line.
# A file that needs no change is not written, so a read-only .env still works.
# An older install through sudo left a .env of root: give it to the user first.
# chown -h changes a link itself, not the file that the link names.
prepare_env_file() {
    if [[ "$(stat -c '%u' .env)" != "$TARGET_UID" ]]; then
        $SUDO chown -h "$TARGET_UID:$TARGET_GID" .env \
            || die ".env belongs to another user. Fix: sudo chown -h $TARGET_UID:$TARGET_GID .env, then run the script again."
    fi
    local keys='ATLAS_[A-Z0-9_]+|COMPOSE_PROFILES|PARALLEL_SLOTS|KV_CACHE_TYPE_[KV]'
    local tmp
    tmp=$(mktemp)
    sed -E -e "s/^[[:space:]]*export[[:space:]]+(($keys)=)/\1/" -e '$a\' .env > "$tmp"
    if ! cmp -s "$tmp" .env; then
        cat "$tmp" > .env || { rm -f "$tmp"; die ".env cannot be written, so the install cannot prepare its settings. Fix: make .env writable for this user, then run the script again."; }
    fi
    rm -f "$tmp"
}

# Leaves the script in the install folder, so the next steps work in the checkout.
clone_or_update_checkout() {
    local install_dir="${ATLAS_INSTALL_DIR:-/opt/atlas}"
    local repo_url="${ATLAS_REPO_URL:-https://github.com/inferstep/ATLAS.git}"

    if ! command -v git &>/dev/null; then
        log_info "git is missing — installing…"
        if [[ "$DISTRO_FAMILY" == "debian" ]]; then
            # A package source that fails here can still leave git available, so only the install decides.
            $SUDO $PKG update -y >/dev/null || true
        fi
        $SUDO $PKG install -y git >/dev/null || die "Could not install git. Install git, then run this again."
    fi

    local pin_ref="${ATLAS_BOOTSTRAP_REF:-}"
    log_info "Not in a checkout. Cloning $repo_url to $install_dir…"
    if [[ -d "$install_dir/.git" ]]; then
        # Git commands run as the checkout's owner, mirroring the
        # clone below. Running git as root in a user-owned checkout
        # trips git's "dubious ownership" safety check and fails
        # the re-run.
        if [[ -n "$pin_ref" ]]; then
            log_info "Existing checkout at $install_dir — pinning to $pin_ref"
            run_as_target git -C "$install_dir" fetch --tags origin \
                || die "git fetch failed in $install_dir"
            run_as_target git -C "$install_dir" checkout --detach "$pin_ref" \
                || die "git checkout $pin_ref failed in $install_dir"
        elif run_as_target git -C "$install_dir" symbolic-ref -q HEAD >/dev/null; then
            log_info "Existing checkout at $install_dir — pulling latest"
            run_as_target git -C "$install_dir" pull --ff-only \
                || die "git pull failed in $install_dir"
        else
            # Detached HEAD from a previous pinned install: `pull`
            # would fail. Stay put and say so.
            log_info "Existing checkout at $install_dir is pinned ($(run_as_target git -C "$install_dir" describe --tags --always)); keeping it. Set ATLAS_BOOTSTRAP_REF to move, or 'git checkout main' to track latest."
        fi
    else
        $SUDO mkdir -p "$install_dir"
        # Pre-chown the dir so the clone goes in user-owned, then
        # re-chown after to catch any leftover root-owned bits (rare,
        # but safer than assuming git inherits perms cleanly).
        $SUDO chown -R "$TARGET_UID:$TARGET_GID" "$install_dir"
        if [[ "$(id -u)" == "0" && "$TARGET_USER" != "root" ]]; then
            # Run the clone as the target user when bootstrapping via
            # sudo, so .git/config, hooks, etc. get the right ownership.
            run_as_target git clone "$repo_url" "$install_dir" \
                || die "git clone failed"
        else
            git clone "$repo_url" "$install_dir" || die "git clone failed"
        fi
        if [[ -n "$pin_ref" ]]; then
            run_as_target git -C "$install_dir" checkout --detach "$pin_ref" \
                || die "git checkout $pin_ref failed (no such tag/sha?)"
            log_ok "Checkout pinned to $pin_ref"
        fi
        $SUDO chown -R "$TARGET_UID:$TARGET_GID" "$install_dir"
    fi
    cd "$install_dir"
    log_ok "Working in $install_dir (owner: $TARGET_USER)"
}

ensure_repo_and_env() {
    log_step "Step 4: Repo, .env, and ATLAS CLI"

    # If we're not in a checkout, clone to ATLAS_INSTALL_DIR
    if [[ ! -f "./docker-compose.yml" || ! -d "./services/proxy" ]]; then
        clone_or_update_checkout
    else
        log_ok "Already in an ATLAS checkout: $(pwd)"
    fi

    # If the install dir isn't owned by the target user (e.g. user pre-cloned
    # with sudo, or a previous bootstrap left root-owned droppings), take
    # ownership now so downstream steps can write here. Idempotent.
    local owner
    owner=$(stat -c '%u' . 2>/dev/null || echo "$TARGET_UID")
    if [[ "$owner" != "$TARGET_UID" ]]; then
        log_info "Install dir is owned by uid=$owner; chowning to $TARGET_USER…"
        $SUDO chown -R "$TARGET_UID:$TARGET_GID" . \
            || die "chown failed; can't proceed without write access here."
        log_ok "Install dir now owned by $TARGET_USER"
    fi

    # Pin ATLAS_INSTALL_DIR for downstream steps (run_doctor, etc) — pwd
    # is wherever ensure_repo_and_env left us.
    export ATLAS_INSTALL_DIR
    ATLAS_INSTALL_DIR="$(pwd)"
    load_checkout_steps

    # .env
    if [[ -f .env ]]; then
        # The install steps search for KEY= at the start of a line and add keys after the last line.
        prepare_env_file
        # download-models.sh and docker compose need these keys, and a .env of the user can lack them.
        local missing=()
        for key in ATLAS_MODELS_DIR ATLAS_MODEL_FILE ATLAS_MODEL_NAME ATLAS_CTX_SIZE COMPOSE_PROFILES; do
            grep -q "^${key}=" .env || missing+=("$key")
        done
        if [[ ${#missing[@]} -gt 0 ]]; then
            log_warn ".env is missing required keys: ${missing[*]}"
            log_info "Appending defaults from .env.example…"
            for key in "${missing[@]}"; do
                grep "^${key}=" .env.example >> .env || true
            done
            log_ok ".env patched with $((${#missing[@]})) missing keys"
        else
            log_ok ".env exists with all required keys"
        fi
    else
        if [[ ! -f .env.example ]]; then
            die ".env.example not found — broken checkout?"
        fi
        run_as_target cp .env.example .env
        log_ok "Created .env from .env.example (edit ATLAS_MODELS_DIR if needed)"
    fi

    # A release-pinned install (ATLAS_BOOTSTRAP_REF=vX.Y.Z) pins the
    # images to the same release, so checkout and containers match.
    # Registry semver tags carry no leading v (git tag v3.1.3 publishes
    # atlas-*:3.1.3), so the v is stripped for the image tag. Only when
    # .env doesn't already carry an explicit tag.
    if [[ "${ATLAS_BOOTSTRAP_REF:-}" =~ ^v[0-9] ]] \
        && ! grep -q "^ATLAS_IMAGE_TAG=" .env; then
        image_tag="${ATLAS_BOOTSTRAP_REF#v}"
        echo "ATLAS_IMAGE_TAG=${image_tag}" >> .env
        log_ok "Pinned ATLAS_IMAGE_TAG=${image_tag} in .env"
    fi
}

load_checkout_steps() {
    local steps="$ATLAS_INSTALL_DIR/scripts/install/bootstrap-checkout-steps.sh"
    if [[ ! -f "$steps" ]]; then
        die "Missing $steps. Run ./scripts/atlas-bootstrap.sh from the checkout."
    fi
    # shellcheck source=install/bootstrap-checkout-steps.sh
    source "$steps"
}

# ---------------------------------------------------------------------------
# The check of the release
# ---------------------------------------------------------------------------
# The same identity and issuer as `atlas upgrade` (atlas/commands/upgrade.py).
# This runs before the checkout exists, so it cannot ask that file.
COSIGN_IDENTITY='https://github.com/inferstep/ATLAS/.github/workflows/build-images.yml@refs/(heads|tags)/.*'
COSIGN_ISSUER='https://token.actions.githubusercontent.com'

check_release() {
    local ref="${ATLAS_BOOTSTRAP_REF:-}" reason="" name image
    if [[ ! "$ref" =~ ^v[0-9] ]]; then
        log_warn "No release is selected, so nothing checks this install."
        log_info "A new install follows ${ref:-the newest commit of main} and the image tag latest."
        log_info "To install a checked release, set ATLAS_BOOTSTRAP_REF=vX.Y.Z."
        return 0
    fi
    if [[ "${ATLAS_UPGRADE_SKIP_VERIFY:-}" == "1" ]]; then
        reason="ATLAS_UPGRADE_SKIP_VERIFY=1 is set"
    elif ! command -v cosign >/dev/null; then
        reason="cosign is not installed"
    fi
    if [[ -n "$reason" ]]; then
        log_warn "The image signatures of $ref are not checked: $reason."
        return 0
    fi
    log_info "Checking the image signatures of $ref…"
    for name in atlas-proxy atlas-v3 atlas-llama atlas-llama-vulkan; do
        image="ghcr.io/${ATLAS_GHCR_OWNER:-inferstep}/$name:${ref#v}"
        timeout 300 cosign verify \
            --certificate-identity-regexp "$COSIGN_IDENTITY" \
            --certificate-oidc-issuer "$COSIGN_ISSUER" \
            "$image" >>"$ATLAS_RUN_DIR/atlas-cosign.log" 2>&1 \
            || die "The signature check of $image failed, so nothing is installed. Log: $ATLAS_RUN_DIR/atlas-cosign.log. The check needs cosign 3 or newer. To install without the check, set ATLAS_UPGRADE_SKIP_VERIFY=1."
    done
    log_ok "The image signatures of $ref passed the check."
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

main() {
    echo
    echo -e "${BOLD}ATLAS bootstrap${NC} — installing on $(uname -s) $(uname -r)"
    echo -e "${DIM}Started at $(date)${NC}"
    if [[ "$(id -u)" == "0" ]]; then
        if [[ "$TARGET_USER" == "root" ]]; then
            echo -e "${DIM}Running as: root (no SUDO_USER detected — install will be root-owned)${NC}"
        else
            echo -e "${DIM}Running as: root (via sudo from $TARGET_USER — install owned by $TARGET_USER)${NC}"
        fi
    else
        echo -e "${DIM}Running as: $TARGET_USER (will sudo as needed)${NC}"
    fi
    echo

    check_release
    echo

    print_supported_distros
    echo

    log_step "Detecting system"
    detect_distro
    detect_gpu
    echo
    log_info "Install location: ${BOLD}${ATLAS_INSTALL_DIR:-/opt/atlas}${NC} (override with ATLAS_INSTALL_DIR=...)"
    log_info "  Why /opt/atlas? It's the standard prefix for system-wide third-party"
    log_info "  software (FHS) and survives \$HOME purges. One user owns the install:"
    log_info "  the service token is theirs alone. Set ATLAS_INSTALL_DIR=\$HOME/atlas if"
    log_info "  you'd rather it land in your home dir."
    echo

    install_docker
    echo
    # After Docker is installed (or confirmed present), pin down whether
    # subsequent `docker` calls in this script need sudo. The user may have
    # been added to the docker group in install_docker but their CURRENT
    # shell doesn't see that yet — this prefix is what makes the rest of
    # the script work without "permission denied on /var/run/docker.sock".
    detect_docker_prefix
    echo
    # V3.1.1: dispatch on detected GPU vendor — NVIDIA hits the original
    # nvidia-container-toolkit path; AMD hits the new ROCm path
    # (rocm-smi verify + group setup, no separate container runtime).
    install_gpu_runtime
    echo
    configure_rhel_extras
    echo
    ensure_repo_and_env
    configure_checkout
    echo
    download_models
    echo
    start_compose
    echo
    wait_for_healthy || die "Service health check failed."
    echo
    run_doctor

    print_ready_banner
}

main "$@"
