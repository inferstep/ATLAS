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
RUN npm install --global --no-fund --no-audit "@opencode/cli@${OPENCODE_VERSION}"
COPY forward.js /forward.js
USER sandbox
WORKDIR /workspace
# The container has no network. Its main process is the door to the relay.
ENTRYPOINT ["node", "/forward.js"]
CMD []
