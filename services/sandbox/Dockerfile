# python:3.13-slim — digest-pinned for reproducible builds (Dependabot maintains).
# Kept current deliberately: the sandbox is what executes and syntax-checks
# agent output, so a Python older than the one models write for turns valid
# code into a rejection. On 3.11 a model burned a whole session re-emitting
# f"{d["k"]}" — a SyntaxError there, valid from 3.12 (PEP 701).
FROM docker.io/python:3.13-slim@sha256:ae14d4ce8771606477a81446e7ef429edd6762305fc50c84507c1041fa8285d1 AS eval-grader
WORKDIR /app

# The week of the commit, which build-images.yml passes for a push to dev and
# for a PR build (a release build passes none). A commit of a new week runs
# the package installs below again, so they take the distribution's fixes
# between base bumps; within a week they come from the cache.
ARG PACKAGE_REFRESH

# Install system dependencies and language runtimes.
# apt verifies package hashes through signed Debian metadata. Unpinned versions allow Debian security updates.
RUN apt-get update && apt-get install -y --no-install-recommends \
    # C/C++
    gcc g++ make \
    # Bash/Shell
    bash \
    # Downloads and archives
    curl ca-certificates gnupg unzip \
    # Common CLI tools. The sandbox runs non-root on a read-only fs, so
    # nothing can be apt-installed at runtime — anything a coding task
    # commonly shells out to must be baked in. git and sqlite3 were the
    # two observed gaps (TB2 bench 2026-07-18: `git clone` and
    # `sqlite3 .recover` both dead-ended with "command not found");
    # jq/patch/zip/xz are the same class: small, ubiquitous in build
    # scripts, impossible to add later.
    git sqlite3 jq patch zip xz-utils \
    # Binary-inspection tools. binutils (strings/objdump/readelf/nm)
    # rides in with gcc, but `file` (type detection) and `xxd` (hex dump)
    # are separate and are what the binary-file read guard points at.
    file xxd \
    # Archive tools a coding task commonly shells out to and can't
    # apt-install at runtime (7z was the observed gap — crack-7z-hash
    # dead-ended on "7z: command not found", and 7z is not pip-installable).
    p7zip-full \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 24 LTS (supported to 2028-04-30) from its release archive,
# checked against the published SHA-256
ARG NODE_VERSION=24.22.2
ARG NODE_SHA256_AMD64=48cc0e21e048790e54c0cf5749c2725005313d652651c40b7a21feb9697aaf75
ARG NODE_SHA256_ARM64=eb187837a2230d4047161ac0be008584e16b46f726e9c9490ee35dc6b17d9ba8
RUN case "$(dpkg --print-architecture)" in \
      amd64) arch=x64; sha="${NODE_SHA256_AMD64}" ;; \
      arm64) arch=arm64; sha="${NODE_SHA256_ARM64}" ;; \
      *) echo "no Node.js archive for $(dpkg --print-architecture)" >&2; exit 1 ;; \
    esac \
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/node.tar.xz "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.xz" \
    && echo "${sha}  /tmp/node.tar.xz" | sha256sum -c - \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 --no-same-owner \
    && rm /tmp/node.tar.xz \
    # Keep Node's npm and npx links. Replace the whole npm tree, including its bundled dependencies.
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/npm.tgz https://registry.npmjs.org/npm/-/npm-11.21.2.tgz \
    && echo 'ec73c0a64f807e53146af4ac78bd4f9ba0a762a3081e4e77c7e2a6ba1aa64c3a8f9233cc8312294cf713aac13dd4428dc3880504957d7e75e249d1a6d435eaf4  /tmp/npm.tgz' | sha512sum -c - \
    && rm -rf /usr/local/lib/node_modules/npm \
    && mkdir /usr/local/lib/node_modules/npm \
    && tar -xzf /tmp/npm.tgz -C /usr/local/lib/node_modules/npm --strip-components=1 --no-same-owner \
    && rm /tmp/npm.tgz \
    && node --version && npm --version && npx --version

# Install Go, checked against the published SHA-256
ARG GO_VERSION=1.27.4
ARG GO_SHA256_AMD64=7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840
ARG GO_SHA256_ARM64=3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92
RUN arch="$(dpkg --print-architecture)" \
    && case "${arch}" in \
      amd64) sha="${GO_SHA256_AMD64}" ;; \
      arm64) sha="${GO_SHA256_ARM64}" ;; \
      *) echo "no Go archive for ${arch}" >&2; exit 1 ;; \
    esac \
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/go.tar.gz "https://go.dev/dl/go${GO_VERSION}.linux-${arch}.tar.gz" \
    && echo "${sha}  /tmp/go.tar.gz" | sha256sum -c - \
    && tar -C /usr/local -xzf /tmp/go.tar.gz \
    && rm /tmp/go.tar.gz
ENV PATH="/usr/local/go/bin:${PATH}"
RUN go version \
    # Install Java 21 (JDK headless — javac + java, no GUI libs).
    # apt verifies signed Debian metadata and package hashes; the unpinned package receives Debian security updates.
    && apt-get update && apt-get install -y --no-install-recommends \
        openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/* \
    && java --version && javac --version

# Install Kotlin 2.4.0 (JVM target — requires Java, installed above)
ARG KOTLIN_VERSION=2.4.0
ARG KOTLIN_SHA256=ba1b9e6eb6ddc3275079224f2e9ea4a2b02eef7d59ce2d38404f04b22613c20a

RUN curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/kotlin.zip \
    "https://github.com/JetBrains/kotlin/releases/download/v${KOTLIN_VERSION}/kotlin-compiler-${KOTLIN_VERSION}.zip" \
    && echo "${KOTLIN_SHA256}  /tmp/kotlin.zip" | sha256sum -c - \
    && unzip -q /tmp/kotlin.zip -d /opt \
    && rm /tmp/kotlin.zip \
    && /opt/kotlinc/bin/kotlinc -version

ENV PATH="/opt/kotlinc/bin:${PATH}"

# Install PHP (CLI, no compile step) and Ruby (interpreter, no compile step).
# apt verifies signed Debian metadata and package hashes; unpinned packages receive Debian security updates.
RUN apt-get update && apt-get install -y --no-install-recommends \
        php-cli \
        ruby \
    && rm -rf /var/lib/apt/lists/* \
    && php --version \
    && ruby --version

# Install Rust (rustup, a fixed toolchain) under /opt so the runtime
# user (non-root) can read it. RUSTUP_HOME stays /opt/rustup at runtime
# (read-only toolchain); CARGO_HOME is repointed to the user's tmpfs
# home by compose so registry/cache writes work on the read-only root.
# rustup-init is checked against its published SHA-256; rustup checks the
# toolchain it downloads against the release manifest; this also selects the platform components.
ENV RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo
ARG RUSTUP_VERSION=1.29.1
ARG RUSTUP_SHA256_AMD64=dda7234360b7f578ca8b0ddcb80145646fa61a67c1720a5abc7051b35c9fcb71
ARG RUSTUP_SHA256_ARM64=15f6e4ce9f583b929c996c91562bad6d4454f3281de858b02cdfdef615fac433
ARG RUST_VERSION=1.99.1
RUN case "$(dpkg --print-architecture)" in \
      amd64) target=x86_64-unknown-linux-gnu; sha="${RUSTUP_SHA256_AMD64}" ;; \
      arm64) target=aarch64-unknown-linux-gnu; sha="${RUSTUP_SHA256_ARM64}" ;; \
      *) echo "no rustup-init for $(dpkg --print-architecture)" >&2; exit 1 ;; \
    esac \
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/rustup-init \
      "https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/${target}/rustup-init" \
    && echo "${sha}  /tmp/rustup-init" | sha256sum -c - \
    && chmod +x /tmp/rustup-init \
    && /tmp/rustup-init -y --default-toolchain "${RUST_VERSION}" --profile minimal \
    && rm /tmp/rustup-init \
    && chmod -R a+rX /opt/rustup /opt/cargo
ENV PATH="/opt/cargo/bin:${PATH}"
RUN rustc --version && cargo --version

# Install JavaScript/TypeScript verification tools and package managers.
# Project detection may select npm, pnpm, yarn, or bun from lockfiles; the
# sandbox needs all of them available for build-command verification to be
# accurate. npm ci installs the exact versions of js-tools/package-lock.json
# and checks each package against its integrity hash there (under /opt for
# non-root reads). Dependabot moves the pins of js-tools/package.json.
COPY js-tools/package.json js-tools/package-lock.json /opt/js-tools/
RUN npm ci --prefix /opt/js-tools --ignore-scripts \
    && chmod -R a+rX /opt/js-tools
ENV PATH="/opt/js-tools/node_modules/.bin:${PATH}"
RUN tsc --version && pnpm --version && yarn --version

# Install Bun for bun.lockb projects (under /opt for non-root reads),
# checked against the published SHA-256.
ARG BUN_VERSION=1.4.3
ARG BUN_SHA256_AMD64=3e730528d89775f03f87f05c06787c4df4099d0a37f3f252e7b829cb23816e18
ARG BUN_SHA256_ARM64=efa9813da5ed72423bf847f916e8d2c47c0d776add972354026a75e10da9aa21
RUN case "$(dpkg --print-architecture)" in \
      amd64) target=x64; sha="${BUN_SHA256_AMD64}" ;; \
      arm64) target=aarch64; sha="${BUN_SHA256_ARM64}" ;; \
      *) echo "no Bun archive for $(dpkg --print-architecture)" >&2; exit 1 ;; \
    esac \
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/bun.zip \
      "https://github.com/oven-sh/bun/releases/download/bun-v${BUN_VERSION}/bun-linux-${target}.zip" \
    && echo "${sha}  /tmp/bun.zip" | sha256sum -c - \
    && unzip -q /tmp/bun.zip -d /tmp/bun \
    && mkdir -p /opt/bun/bin \
    && mv "/tmp/bun/bun-linux-${target}/bun" /opt/bun/bin/bun \
    && ln -s /opt/bun/bin/bun /opt/bun/bin/bunx \
    && rm -rf /tmp/bun.zip /tmp/bun \
    && chmod -R a+rX /opt/bun
ENV PATH="/opt/bun/bin:${PATH}"
RUN bun --version

# Pre-baked Python deps — kept INTENTIONALLY MINIMAL after PC-191.
#
# Two groups only:
#   1. executor_server runtime (fastapi/uvicorn/pydantic) — the
#      sandbox API itself depends on these.
#   2. Universal verify helpers (pytest/requests/ruff/mypy) — these
#      are language-agnostic enough that almost every Python project
#      uses one of them, and they're slow to install on demand.
#
# Application libraries (flask/django/numpy/pandas/...) are NOT
# pre-baked. PC-190 originally baked them in to work around the
# read-only fs issue, but that was the wrong layer — PC-191's
# universal tmpfs mounts (see docker-compose.yml) make `pip install`
# work fine, and the project's own venv / requirements.txt is the
# right source of truth for application deps anyway. Keeping the
# image lean means: smaller pull, smaller attack surface, no drift
# between sandbox-baked-flask and user-pinned-flask, and the same
# pattern works for Node/Rust/Go/Ruby/Java/PHP without favoring
# Python. Keep the API runtime dependencies in one shared file, so the
# container and the unit-test environment pin the same versions of them. The image
# installs both files from requirements-lock.txt, which
# scripts/ci/ci-lock.sh makes from them with a hash for each package, and
# only from built packages, so no package's setup script runs here.
COPY requirements-lock.txt /tmp/sandbox-requirements-lock.txt
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/sandbox-requirements-lock.txt \
    # Non-root runtime user. Compose may override the uid/gid at runtime
    # (ATLAS_SANDBOX_UID/GID, written by `atlas init` to match the host
    # user so /workspace writes keep the right owner); HOME comes from the
    # compose environment because an overridden uid has no passwd entry.
    # The workspace base (/tmp/sandbox) is made by the server at start, as
    # the user it runs as.
    && groupadd -g 1000 sandbox && useradd -u 1000 -g 1000 -d /home/sandbox -s /bin/bash sandbox \
    && mkdir -p /home/sandbox && chown 1000:1000 /home/sandbox
USER sandbox
ENV HOME=/home/sandbox

# Stage eval-grader: the runtimes and the user. It is the grader image of the benchmark
# (scripts/eval/README.md). The stage below adds the sandbox service. Migration step 6
# (docs/reports/4.0/scratch-sandbox-review.md) moves this file to scripts/eval and deletes that stage.
FROM eval-grader

COPY structured_log.py .
COPY private_values.py .
# The resource contract every untrusted command runs under. Imported by
# executor_server at module load, so the executor does not start without it.
COPY resource_contract.py .
COPY executor_models.py .
COPY executor_parsers.py .
COPY start_up.py .
COPY executor_languages.py .
COPY executor_server.py .

EXPOSE 8020

# The other containers of the stack reach the executor over their network.
ENV ATLAS_SANDBOX_HOST=0.0.0.0

CMD ["python", "executor_server.py"]
