# The client of a Phase 0 run (scripts/eval/phase0.py): OpenCode at one version.
# node:22-bookworm-slim, digest-pinned for reproducible builds (Dependabot maintains)
FROM docker.io/node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb
# The registration of an experiment names this version. A new version is a new image.
ARG OPENCODE_VERSION=2.2.7
RUN npm install --global --no-fund --no-audit "@opencode/cli@${OPENCODE_VERSION}"
COPY forward.js /forward.js
USER node
WORKDIR /workspace
# The container has no network. Its main process is the door to the relay.
ENTRYPOINT ["node", "/forward.js"]
