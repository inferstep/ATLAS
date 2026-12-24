"""The JetBrains plugin workflow and the CodeQL Kotlin job.

The gate job, the verifier jobs and CodeQL share one Gradle cache.
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def setup_java_with(job):
    return next(step["with"] for step in job["steps"] if step.get("uses", "").startswith("actions/setup-java@"))


def test_the_verifier_jobs_wait_for_the_gate_and_read_its_cache():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "jetbrains-plugin.yml").read_text(encoding="utf-8"))
    jobs = workflow["jobs"]
    # The verifier jobs start only after the gate job has saved its Gradle cache.
    assert jobs["verify-plugin"]["needs"] == "build-and-test"
    # They restore that cache, and they never save a cache of their own.
    assert setup_java_with(jobs["verify-plugin"]).get("cache-read-only") is True
    assert "cache-read-only" not in setup_java_with(jobs["build-and-test"])
    # The gate job resolves the gate files, so its cache holds them.
    gate = next(step["run"] for step in jobs["build-and-test"]["steps"] if step.get("name") == "gate")
    assert gate.strip().endswith("downloadGateFiles")


def test_the_gate_the_verifiers_and_codeql_share_one_gradle_cache_key_and_codeql_downloads_the_gate_files():
    jetbrains = yaml.safe_load((ROOT / ".github" / "workflows" / "jetbrains-plugin.yml").read_text(encoding="utf-8"))
    codeql = yaml.safe_load((ROOT / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8"))
    paths = [
        setup_java_with(jetbrains["jobs"]["build-and-test"]).get("cache-dependency-path"),
        setup_java_with(jetbrains["jobs"]["verify-plugin"]).get("cache-dependency-path"),
        setup_java_with(codeql["jobs"]["analyze"]).get("cache-dependency-path"),
    ]
    # One equal cache-dependency-path gives all three steps the same Gradle cache key.
    assert paths[0]
    assert paths[0] == paths[1] == paths[2]
    # The CodeQL build downloads the gate files into the shared cache.
    build = next(step["run"] for step in codeql["jobs"]["analyze"]["steps"] if step.get("name") == "build kotlin (forced, in-process)")
    assert "downloadGateFiles" in build
