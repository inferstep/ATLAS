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
