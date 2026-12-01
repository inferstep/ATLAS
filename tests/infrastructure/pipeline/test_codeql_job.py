"""The workflow `codeql`: the step of its `java-kotlin` leg that builds the JetBrains plugin."""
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


@pytest.mark.parametrize("breaks, exit_code, builds, waits", [
    pytest.param(0, 0, 1, [], id="a build that passes is not built again and does not wait"),
    pytest.param(1, 0, 2, [60], id="a build that fails once waits 60 seconds, then passes"),
    pytest.param(2, 0, 3, [60, 180], id="a build that fails twice waits 60, then 180 seconds, then passes"),
    pytest.param(3, 1, 3, [60, 180], id="a build that fails three times fails the step with Gradle's own words"),
])
def test_a_build_of_the_plugin_that_fails_is_tried_again_after_a_wait(tmp_path, breaks, exit_code, builds, waits):
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "codeql.yml").read_text(encoding="utf-8"))
    step = next(step["run"] for step in workflow["jobs"]["analyze"]["steps"] if step.get("name") == "build kotlin (forced, in-process)")
    (tmp_path / "gradlew").write_text(GRADLEW, encoding="utf-8")
    (tmp_path / "gradlew").chmod(0o755)
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "sleep").write_text(SLEEP, encoding="utf-8")
    (tmp_path / "bin" / "sleep").chmod(0o755)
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
    # The check of the compile after this step reads the log, so the log is the last try's alone.
    log = (tmp_path / "kotlin-compile.log").read_text(encoding="utf-8")
    assert ("> Task :compileKotlin" in log) == (exit_code == 0)
    assert ("Could not find" in log) == (exit_code == 1)
