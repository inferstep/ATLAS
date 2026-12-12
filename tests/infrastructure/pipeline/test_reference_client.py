"""scripts/ci/reference_client.py says whether a change touches the 3.x reference client."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts/ci/reference_client.py"


@pytest.fixture(scope="module")
def reference():
    sys.path.insert(0, str(SCRIPT.parent))  # the script imports change_base.py, which is beside it
    try:
        spec = importlib.util.spec_from_file_location("reference_client", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(SCRIPT.parent))
    return module


def git(folder, *args):
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
    return subprocess.run(["git", *identity, *args], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


def outputs_for(folder, event, payload):
    """Run the script in a checkout as a job does, and read what it wrote for the next steps."""
    (folder / "event.json").write_text(json.dumps(payload), encoding="utf-8")
    env = {**os.environ, "GITHUB_EVENT_NAME": event, "GITHUB_EVENT_PATH": str(folder / "event.json"),
           "GITHUB_OUTPUT": str(folder / "output")}
    subprocess.run([sys.executable, SCRIPT], cwd=folder, env=env, check=True)
    return dict(line.split("=", 1) for line in (folder / "output").read_text(encoding="utf-8").splitlines())


def test_each_entry_names_a_tracked_path(reference):
    for entry in reference.REFERENCE_PATHS:
        tracked = git(ROOT, "ls-files", "--", entry).splitlines()
        assert tracked, f"{entry} names no tracked file"
        assert entry.endswith("/") or tracked == [entry], f"{entry} is a folder, so it must end in /"


@pytest.mark.parametrize("path, changed", [
    ("services/proxy/internal/endpoint/chat.go", "false"),
    ("services/proxy/internal/app/loop.go", "true"),
    ("services/proxy/main.go", "true"),
    ("tests/replay/stage.py", "true"),
    ("tests/e2e/conftest.py", "true"),
    ("scripts/ci/reference_client.py", "true"),
])
@pytest.mark.parametrize("event", ["pull_request", "merge_group"])
def test_a_change_is_compared_with_its_base(tmp_path, event, path, changed):
    git(tmp_path, "init", "-q", "-b", "dev")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "base")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", "-b", "change")
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_text("changed\n", encoding="utf-8")
    git(tmp_path, "add", path)
    git(tmp_path, "commit", "-q", "-m", "change")
    head = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", "dev")
    git(tmp_path, "merge", "-q", "--no-ff", "-m", "merge", "change")
    payload = {"pull_request": {"head": {"sha": head}}, "merge_group": {"base_sha": base}}

    outputs = outputs_for(tmp_path, event, payload)

    assert outputs["changed"] == changed
    assert ("--ignore=tests/e2e/test_acceptance.py" in outputs["e2e_ignore"].split()) == (changed == "false")


@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
def test_a_run_that_is_not_for_one_change_runs_the_suites(tmp_path, event):
    assert outputs_for(tmp_path, event, {}) == {"changed": "true", "e2e_ignore": ""}


def test_the_check_names_each_file_that_is_not_on_the_list(tmp_path):
    files = {
        "go.mod": "module example.org/proxy\n\ngo 1.20\n",
        "main.go": 'package main\n\nimport _ "example.org/proxy/internal/app"\n\nfunc main() {}\n',
        "main_test.go": "package main\n",
        "internal/app/app.go": 'package app\n\nimport _ "example.org/proxy/internal/fresh"\n',
        "internal/fresh/fresh.go": 'package fresh\n\nimport _ "embed"\n\n//go:embed text.txt\nvar Text string\n',
        "internal/fresh/fresh_test.go": "package fresh\n",
        "internal/fresh/text.txt": "text\n",
        "internal/endpoint/endpoint.go": "package endpoint\n",
    }
    for name, content in files.items():
        path = tmp_path / "services/proxy" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    result = subprocess.run([sys.executable, SCRIPT, "--check"], cwd=tmp_path, capture_output=True, text=True, check=False)

    assert result.returncode == 1, result.stderr
    assert sorted(line.split()[0] for line in result.stdout.splitlines()) == [
        "services/proxy/internal/fresh/fresh.go",
        "services/proxy/internal/fresh/fresh_test.go",
        "services/proxy/internal/fresh/text.txt",
        "services/proxy/main_test.go",
    ]


def test_the_plants_of_the_canary_are_on_the_list(reference):
    plants = {plant["id"]: plant for plant in json.loads((ROOT / ".github/canary.json").read_text(encoding="utf-8"))["plants"]}
    for job in ("replay (proxy)", "proxy and TUI tests (no model)"):
        assert reference.is_listed(plants[job]["path"]), f"the canary would not turn {job} red"


@pytest.mark.parametrize("workflow, job", [
    ("test.yml", "go-tests"), ("test.yml", "e2e-acceptance"), ("test.yml", "proxy-tui-tests"), ("replay.yml", "replay"),
])
def test_each_reference_job_reads_the_list_and_is_not_skipped_as_a_whole(workflow, job):
    settings = yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8"))["jobs"][job]
    assert "if" not in settings
    assert settings["steps"][0]["with"]["fetch-depth"] == 2
    assert settings["steps"][1]["id"] == "reference"
    assert settings["steps"][1]["run"] == "python3 scripts/ci/reference_client.py"
