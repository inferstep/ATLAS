# The client of a Phase 0 run (scripts/eval/phase0.py): OpenCode at one version,
# on the sandbox image. So the client's shell has the runtimes that a task can
# declare (Python, Go, Node), at the versions that the grader has.
# Build it with --build-arg SANDBOX_IMAGE=<the image of --grader-image>.
ARG SANDBOX_IMAGE
# hadolint ignore=DL3006
FROM ${SANDBOX_IMAGE}
# The registration of an experiment names this version. A new version is a new image.
ARG OPENCODE_VERSION=2.2.7
USER root
# The client searches files with ripgrep. Without an `rg` on the PATH it downloads this release, and a run has no network.
ARG RIPGREP_VERSION=15.1.0
ARG RIPGREP_SHA256_AMD64=1c9297be4a084eea7ecaedf93eb03d058d6faae29bbc57ecdaf5063921491599
ARG RIPGREP_SHA256_ARM64=2b661c6ef508e902f388e9098d9c4c5aca72c87b55922d94abdba830b4dc885e
RUN case "$(dpkg --print-architecture)" in \
      amd64) target=x86_64-unknown-linux-musl; sha="${RIPGREP_SHA256_AMD64}" ;; \
      arm64) target=aarch64-unknown-linux-gnu; sha="${RIPGREP_SHA256_ARM64}" ;; \
      *) echo "no ripgrep archive for $(dpkg --print-architecture)" >&2; exit 1 ;; \
    esac \
    && name="ripgrep-${RIPGREP_VERSION}-${target}" \
    && curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/ripgrep.tar.gz "https://github.com/BurntSushi/ripgrep/releases/download/${RIPGREP_VERSION}/${name}.tar.gz" \
    && echo "${sha}  /tmp/ripgrep.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/ripgrep.tar.gz -C /usr/local/bin --strip-components=1 --no-same-owner "${name}/rg" \
    && rm /tmp/ripgrep.tar.gz \
    && rg --version
WORKDIR /opt/phase0-client
COPY package.json package-lock.json ./
RUN --mount=type=tmpfs,target=/tmp/npm-cache set -e; \
    locked="$(node -p "require('./package-lock.json').packages['node_modules/@opencode/cli'].version")"; \
    if [ "${OPENCODE_VERSION}" != "${locked}" ]; then \
        echo "OPENCODE_VERSION=${OPENCODE_VERSION}, lockfile requires ${locked}" >&2; exit 1; \
    fi; \
    npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/npm-cache
ENV PATH="/opt/phase0-client/node_modules/.bin:${PATH}"
# The launcher tests the selected binary and writes a log. Give it a temporary home.
RUN --network=none --mount=type=tmpfs,target=/tmp HOME=/tmp node node_modules/@opencode/cli/postinstall.mjs
COPY forward.js /forward.js
USER sandbox
WORKDIR /workspace
# The container has no network. Its main process is the door to the relay.
ENTRYPOINT ["node", "/forward.js"]
CMD []
