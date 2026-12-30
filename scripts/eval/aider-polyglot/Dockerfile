# The tools of the Aider Polyglot tasks (scripts/eval/aider_polyglot_suite.py), on the grader image.
# The grader image has Python, Go, Rust, Node, Java and g++. This file adds the rest. It holds no exercise.
# The tools work with no network and for each user ID.
# Build it with --build-arg SANDBOX_IMAGE=<the image of --grader-image>.
ARG SANDBOX_IMAGE
# hadolint ignore=DL3006
FROM ${SANDBOX_IMAGE}
USER root

# apt verifies signed Debian metadata and package hashes. The image ID fixes the versions that a run uses.
RUN apt-get update \
    && apt-get install -y --no-install-recommends cmake libboost-date-time-dev \
    && rm -rf /var/lib/apt/lists/* \
    && cmake --version

# Node looks for packages in each parent folder, so /workspace and /w both find /node_modules.
WORKDIR /opt/jest
COPY package.json package-lock.json ./
RUN --mount=type=tmpfs,target=/tmp/npm-cache \
    npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/npm-cache \
    && mv node_modules /node_modules \
    && /node_modules/.bin/jest --version

ARG GRADLE_VERSION=8.7
ARG GRADLE_SHA256=544c35d6bd849ae8a5ed0bcea39ba677dc40f49df7d1835561582da2009b961d
RUN curl --proto '=https' --tlsv1.2 -fsSL -o /tmp/gradle.zip "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" \
    && echo "${GRADLE_SHA256}  /tmp/gradle.zip" | sha256sum -c - \
    && unzip -q /tmp/gradle.zip -d /opt \
    && mv "/opt/gradle-${GRADLE_VERSION}" /opt/gradle \
    && rm /tmp/gradle.zip

# One small test makes Gradle download the Java test packages. gradle/verification-metadata.xml has their SHA-256.
WORKDIR /opt/java-packages
COPY build.gradle ./
COPY gradle ./gradle
RUN mkdir -p src/test/java \
    && echo 'class OneTest { @org.junit.jupiter.api.Test void one() { org.assertj.core.api.Assertions.assertThat(1).isOne(); } }' > src/test/java/OneTest.java \
    && GRADLE_USER_HOME=/tmp/gradle /opt/gradle/bin/gradle --no-daemon test \
    && mkdir /opt/gradle-cache \
    && mv /tmp/gradle/caches/modules-2 /opt/gradle-cache/ \
    && find /opt/gradle-cache \( -name '*.lock' -o -name gc.properties \) -delete \
    && chmod -R a+rX /opt/gradle-cache \
    && rm -rf /tmp/gradle /opt/java-packages/*

# Gradle reads the packages from the read-only cache and writes in /tmp.
ENV GRADLE_RO_DEP_CACHE=/opt/gradle-cache GRADLE_USER_HOME=/tmp/gradle \
    PATH="/opt/gradle/bin:/node_modules/.bin:${PATH}"
USER sandbox
WORKDIR /workspace
