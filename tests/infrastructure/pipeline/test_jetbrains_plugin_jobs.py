"""The JetBrains plugin workflow: the verifier jobs wait for the gate job and read its Gradle cache, so only the gate job downloads from Maven Central."""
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
    # The gate job resolves the verifier files, so its cache holds them.
    gate = next(step["run"] for step in jobs["build-and-test"]["steps"] if step.get("name") == "gate")
    assert gate.strip().endswith("downloadPluginVerifier")
