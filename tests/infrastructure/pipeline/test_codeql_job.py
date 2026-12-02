"""The workflow `codeql`: the steps of its `java-kotlin` leg that build the JetBrains plugin, and the merge queue's skip of them."""
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
# A stand-in for `./gradlew`. It writes each call down. The build fails as many times as the file `breaks` says, with
# the words of the outage of the Gradle plugin portal in the run of #473; else it compiles.
GRADLEW = """#!/bin/bash
echo "$*" >> "$CALLS"
left=$(cat "$BREAKS")
if [ "$left" -gt 0 ]; then
    echo $((left - 1)) > "$BREAKS"
    echo "FAILURE: Build failed with an exception."
    echo "> Could not find org.jetbrains.kotlin:kotlin-gradle-plugins-bom:2.3.20."
    exit 1
fi
echo "> Task :compileKotlin"
"""
# A stand-in for `sleep`, found first on PATH. It writes each wait down, so the test checks the waits without waiting.
SLEEP = """#!/bin/bash
echo "$1" >> "$WAITS"
"""
# A stand-in for `curl`, found first on PATH. It prints the reply headers of a refusal, so the test uses no network.
CURL = """#!/bin/bash
echo "HTTP/2 429"
echo "retry-after: 120"
echo "content-type: text/html"
"""


@pytest.mark.parametrize("breaks, exit_code, builds, waits", [
    pytest.param(0, 0, 1, [], id="a build that passes is not built again and does not wait"),
    pytest.param(1, 0, 2, [60], id="a build that fails once waits 60 seconds, then passes"),
    pytest.param(2, 0, 3, [60, 180], id="a build that fails twice waits 60, then 180 seconds, then passes"),
    pytest.param(3, 0, 4, [60, 180, 300], id="a build that fails three times waits 60, 180, then 300 seconds, then passes"),
    pytest.param(4, 1, 4, [60, 180, 300], id="a build that fails four times fails the step with Gradle's own words"),
])
def test_a_build_of_the_plugin_that_fails_is_tried_again_after_a_wait(tmp_path, breaks, exit_code, builds, waits):
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8"))
    step = next(step["run"] for step in workflow["jobs"]["analyze"]["steps"] if step.get("name") == "build kotlin (forced, in-process)")
    (tmp_path / "gradlew").write_text(GRADLEW, encoding="utf-8")
    (tmp_path / "gradlew").chmod(0o755)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "sleep").write_text(SLEEP, encoding="utf-8")
    (tmp_path / "bin" / "sleep").chmod(0o755)
    (tmp_path / "bin" / "curl").write_text(CURL, encoding="utf-8")
    (tmp_path / "bin" / "curl").chmod(0o755)
    (tmp_path / "breaks").write_text(f"{breaks}\n", encoding="utf-8")
    (tmp_path / "waits").touch()
    # As a runner runs a step: bash, which stops at the first command that fails.
    done = subprocess.run(["bash", "-e", "-c", step], cwd=tmp_path, capture_output=True, text=True, timeout=60,
                          env={"PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "CALLS": str(tmp_path / "calls"),
                               "BREAKS": str(tmp_path / "breaks"), "WAITS": str(tmp_path / "waits")})
    assert done.returncode == exit_code, done.stdout + done.stderr
    assert len((tmp_path / "calls").read_text(encoding="utf-8").splitlines()) == builds
    assert [int(wait) for wait in (tmp_path / "waits").read_text(encoding="utf-8").split()] == waits
    announced = [line for line in done.stdout.splitlines() if line.startswith("The build of the plugin failed.")]
    assert announced == [f"The build of the plugin failed. It is tried again after {wait} seconds." for wait in waits]
    assert done.stdout.count("Could not find org.jetbrains.kotlin:kotlin-gradle-plugins-bom:2.3.20.") == breaks
    # Before each wait, the step shows the status line and the Retry-After header of Maven Central, and no other header.
    assert done.stdout.count("HTTP/2 429\nretry-after: 120\n") == len(waits)
    assert "content-type" not in done.stdout
    # The check of the compile after this step reads the log, so the log is the last try's alone.
    log = (tmp_path / "kotlin-compile.log").read_text(encoding="utf-8")
    assert ("> Task :compileKotlin" in log) == (exit_code == 0)
    assert ("Could not find" in log) == (exit_code == 1)


def steps_of_the_job():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8"))
    return workflow["jobs"]["analyze"]["steps"]


@pytest.mark.parametrize("changed_file, base, wrote", [
    pytest.param("docs/API.md", "HEAD^1", "run=false\n", id="a change to another file does not build the plugin"),
    pytest.param("clients/extensions/jetbrains/src/main/kotlin/A.kt", "HEAD^1", "run=true\n", id="a change to the plugin builds it"),
    pytest.param(".github/workflows/codeql.yml", "HEAD^1", "run=true\n", id="a change to the workflow builds the plugin"),
    pytest.param("docs/API.md", "", "", id="without a base the step fails and does not skip the build"),
])
def test_in_the_merge_queue_the_plugin_is_built_only_when_it_or_the_workflow_changed(tmp_path, changed_file, base, wrote):
    step = next(step for step in steps_of_the_job() if step.get("id") == "kotlin")
    # The base reaches the commands through the environment only, so its text is never part of the commands.
    assert step["env"] == {"BASE": "${{ steps.base.outputs.sha }}"}
    assert "${{" not in step["run"]
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "the base"], check=True)
    (tmp_path / changed_file).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / changed_file).write_text("changed\n", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "the change"], check=True)
    (tmp_path / "output").touch()
    done = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=tmp_path, capture_output=True, text=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "BASE": base, "GITHUB_OUTPUT": str(tmp_path / "output")})
    assert (tmp_path / "output").read_text(encoding="utf-8") == wrote
    assert (done.returncode == 0) == (wrote != ""), done.stdout + done.stderr
    assert ("::error::" in done.stdout) == (wrote == "")


def test_only_a_merge_queue_run_can_skip_the_build_and_the_scan_of_the_plugin():
    steps = steps_of_the_job()
    conditions = {step.get("id") or step.get("name"): step.get("if") for step in steps}
    in_the_queue = "matrix.language == 'java-kotlin' && github.event_name == 'merge_group'"
    kotlin = "matrix.language == 'java-kotlin' && steps.kotlin.outputs.run != 'false'"
    # The two steps that decide run in the merge queue only. In each other run the output is empty, which is not 'false'.
    assert conditions["base"] == in_the_queue
    assert conditions["kotlin"] == in_the_queue
    assert conditions["setup java"] == kotlin
    assert conditions["init codeql (java-kotlin)"] == kotlin
    assert conditions["build kotlin (forced, in-process)"] == kotlin
    assert conditions["assert the kotlin compile ran"] == kotlin
    assert conditions["analyze"] == "steps.kotlin.outputs.run != 'false'"
    assert conditions["assert the tests were scanned"] == (
        "(matrix.language == 'go' || matrix.language == 'java-kotlin') && steps.kotlin.outputs.run != 'false'")
    # The steps that decide come before the first step that they gate.
    names = list(conditions)
    assert names.index("base") < names.index("kotlin") < names.index("setup java")
    # The job has no condition of its own, so the required check reports success and is never skipped.
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8"))
    assert "if" not in workflow["jobs"]["analyze"]
