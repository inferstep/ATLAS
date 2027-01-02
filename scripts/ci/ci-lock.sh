#!/usr/bin/env bash
# Make .github/requirements/ci.txt again: the hashed lock of what the CI jobs
# install (the tools, and the packages of the product that the tests need),
# and the image locks (requirements-lock.txt of services/v3-service,
# services/sandbox and scripts/eval/grader-image).
# Run it after a change to ci.in, services/v3-service/requirements.txt, the
# sandbox's two requirement files or scripts/eval/grader-image/requirements.txt.
# Needs uv, which gets Python 3.12 and pip-tools for the run.
#
# The lock is made by pip-compile, under the Python version of the CI jobs,
# and its header names both. The tests of a service run on the Python of its
# image (test.yml says which), and they install this lock there too. Dependabot reads that header: it compiles the
# file again with the same Python version and the same options when it moves
# a pin, so the tool and its version here are the ones Dependabot runs.
set -euo pipefail
cd "$(dirname "$0")/../../.github/requirements"
# click is held at 8.2.1: with click 8.5 this pip-tools writes an option into
# the header that was not given (`--no-index`), and the header must say the
# command as it was run. `--no-build`: uv takes pip-tools and what it needs as
# built packages only, so getting the tool runs no package's build script.
# `--allow-unsafe`: without it, pip-compile leaves setuptools out of the lock.
uv tool run --no-build --python 3.12 --from 'pip-tools==7.6.1' --with 'click==8.2.1' \
    pip-compile --quiet --allow-unsafe --generate-hashes --output-file=ci.txt ci.in

# Lock v3-service (Python 3.13) and sandbox (Python 3.13) Dockerfile requirements
uv pip compile --quiet --python-version 3.13 --python-platform x86_64-unknown-linux-gnu --generate-hashes \
    --output-file=../../services/v3-service/requirements-lock.txt ../../services/v3-service/requirements.txt
# The sandbox (Python 3.13): its service and its check tools, in one lock.
uv pip compile --quiet --python-version 3.13 --python-platform x86_64-unknown-linux-gnu --generate-hashes \
    --output-file=../../services/sandbox/requirements-lock.txt ../../services/sandbox/requirements-runtime.txt ../../services/sandbox/requirements-verify.txt
# The grader image of the evaluation (Python 3.13).
uv pip compile --quiet --python-version 3.13 --python-platform x86_64-unknown-linux-gnu --generate-hashes \
    --output-file=../../scripts/eval/grader-image/requirements-lock.txt ../../scripts/eval/grader-image/requirements.txt
