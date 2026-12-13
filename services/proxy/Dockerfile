# golang:1.27-alpine — digest-pinned for reproducible builds (Dependabot maintains)
FROM docker.io/golang:1.27-alpine@sha256:cf2fc05a29c7c40e7e14c6528ed5ca016d2b82daa1104c8004d9679589c7ed4d AS builder
WORKDIR /build
COPY go.mod go.sum ./
COPY *.go ./
COPY internal ./internal
COPY cmd ./cmd

RUN go build -o atlas-proxy-v2 . && go build -o atlas-endpoint ./cmd/atlas-endpoint

# alpine:3.24 — digest-pinned for reproducible builds (Dependabot maintains)
FROM docker.io/alpine:3.24@sha256:be2656061b536c1883c4034790e21d0a09c5aaaf51968b89368a3c0371ea2c9a
# The week of the commit, which build-images.yml passes for a push to dev and
# for a PR build (a release build passes none). A commit of a new week runs
# the package installs of this stage again, so they take the distribution's
# fixes between base bumps; the build stage above stays in the cache.
ARG PACKAGE_REFRESH

# Runtime packages, version-pinned for reproducible builds. Only two are
# needed:
#   curl — the compose/K8s healthcheck (curl -sf localhost:8090/health)
#   bash — runLocally's `bash -c` for ATLAS_VERIFY_IN=host verification
# The proxy binary invokes nothing else directly (its single exec site is
# `bash -c`, tools.go). The language toolchain (python/node/gcc/make/git)
# that used to live here was a pre-PC-188 stopgap: run_command now routes
# to the sandbox container's /shell endpoint, which owns the language
# matrix. Removing it slims the image and shrinks the attack surface
# without changing the verification workflow — sandbox routing is
# unchanged and there is no local execution fallback in the default mode.
#
# NOTE: alpine version pins track the live Alpine v3.24 repo, which garbage-
# collects superseded -rN builds; a pin may need bumping when Alpine ships
# a patch (the digest-pinned base keeps the rest of the toolchain fixed).
RUN apk add --no-cache \
        curl=8.23.0-r0 \
        bash=5.3.9-r1 \
    # Non-root application account created inside this image. Running as a
    # named unprivileged user drops ambient root in the container.
    # atlas-proxy-v2 writes only to its mounts. atlas-endpoint writes its
    # session data to /data/endpoint: a new named volume takes this folder's
    # group, which compose adds to the installing user.
    && addgroup -g 1001 -S atlas && adduser -u 1001 -S atlas -G atlas \
    && mkdir -p /data/endpoint && chown atlas:atlas /data/endpoint && chmod 770 /data/endpoint

COPY --from=builder /build/atlas-proxy-v2 /build/atlas-endpoint /usr/local/bin/

USER atlas
EXPOSE 8090
CMD ["atlas-proxy-v2"]
# Planted by scripts/canary.py for the canary pull request. Never merge it.
RUN cd /tmp
