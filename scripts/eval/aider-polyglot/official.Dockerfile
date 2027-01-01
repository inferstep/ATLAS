# The official image of the Aider benchmark, with the 225 exercises and the packages that their tests need.
# Build AIDER_IMAGE from benchmark/Dockerfile of Aider first. The section "The official Aider Polyglot program" of
# scripts/eval/README.md has the commands. This file changes no file of Aider and no exercise.
ARG AIDER_IMAGE
FROM ${AIDER_IMAGE}

ARG EXERCISES_COMMIT=7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f
RUN git clone https://github.com/Aider-AI/polyglot-benchmark /benchmarks/polyglot-benchmark \
    && git -C /benchmarks/polyglot-benchmark checkout --detach "${EXERCISES_COMMIT}"

# The tests run with no network, so Cargo and Gradle need their packages here. Each step works on a copy.
# A Rust reference solution with its own packages lists them in .meta/Cargo-example.toml.
RUN cp -r /benchmarks/polyglot-benchmark/rust/exercises/practice /tmp/rust \
    && for folder in /tmp/rust/*; do \
        cargo fetch --manifest-path "${folder}/Cargo.toml" || exit 1; \
        if [ -f "${folder}/.meta/Cargo-example.toml" ]; then \
            rm -f "${folder}/Cargo.lock" \
            && cp "${folder}/.meta/Cargo-example.toml" "${folder}/Cargo.toml" \
            && cargo fetch --manifest-path "${folder}/Cargo.toml" || exit 1; \
        fi; \
    done \
    && rm -rf /tmp/rust

# These three exercises have the three different build.gradle files of the set.
RUN cp -r /benchmarks/polyglot-benchmark/java/exercises/practice /tmp/java \
    && for name in bowling hangman rest-api; do \
        cp "/tmp/java/${name}"/.meta/src/reference/java/*.java "/tmp/java/${name}/src/main/java/" \
        && (cd "/tmp/java/${name}" && ./gradlew --no-daemon test) || exit 1; \
    done \
    && rm -rf /tmp/java

# The official Dockerfile fixes no Jest version and now gets Jest 30. The package.json of each exercise asks for 29.7.0:
# Jest 30 has no toThrowError, and the tests of two exercises need it.
RUN cd /npm-install && npm install --no-audit --no-fund jest@29.7.0

# Without CARGO_NET_OFFLINE, Cargo asks the network for newer packages and stops.
ENV AIDER_DOCKER=1 AIDER_BENCHMARK_DIR=/benchmarks CARGO_NET_OFFLINE=true
