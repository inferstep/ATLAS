"""`make verify` picks the gates that cover a change and prints what failed.

The selection is the part that can go wrong silently: a gate that is not
picked reports nothing. These tests pin which files pick which gates, and
that every gate it can pick exists and has a fix message.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "verify.py"
ALWAYS = ["test-integrity", "dockerfile-sources"]
PYTHON = ["python-compile", "min-python", "ruff"]
SENDERS = "tests/contracts/test_api_version_contract.py"
PLAN_GUARD = "tests/infrastructure/supply/test_no_plan_4_0.py"
CHANGED_TEST = "tests/v3-service/structural_edit/test_structural_edit.py"


@pytest.fixture(scope="module")
def verify():
    spec = importlib.util.spec_from_file_location("atlas_verify", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


# Each row: the changed files and whether --full is given; then the gates it picks besides ALWAYS and the pytest
# paths it runs.
@pytest.mark.parametrize("changed, full, gates, suites", [
    pytest.param(["README.md"], False, [], [], id="a document runs only the checks of the whole tree"),
    pytest.param(["services/proxy/internal/endpoint/chat.go"], False, ["go-proxy-vet", "go-proxy-staticcheck"], [],
                 id="a proxy change runs the Go gates and leaves the slow suite to --full"),
    pytest.param(["services/proxy/internal/endpoint/chat.go"], True,
                 ["go-proxy-vet", "go-proxy-staticcheck", "go-proxy-test"], ["tests/e2e"],
                 id="a proxy change with --full runs the proxy tests and the slow suite"),
    pytest.param(["clients/harness/main.go"], False, ["go-harness-vet", "go-harness-staticcheck", "go-harness-test"], [],
                 id="a harness change runs its tests too"),
    pytest.param(["clients/tui/chat.go"], False, ["go-tui-vet", "go-tui-staticcheck", "go-tui-test"], [],
                 id="a TUI change runs its tests too"),
    pytest.param(["services/v3-service/symbols.py"], False, PYTHON, ["tests/v3-service"],
                 id="a Python change runs the Python gates and the suites of its folder"),
    pytest.param(["atlas/commands/doctor.py"], False, PYTHON, ["tests/atlas", "tests/contracts"],
                 id="a change in atlas runs the suites of atlas"),
    pytest.param(["atlas/commands/doctor.py"], True, PYTHON,
                 ["tests/atlas", "tests/infrastructure", "tests/contracts", "tests/e2e"],
                 id="a change in atlas with --full runs the infrastructure and end-to-end tests too"),
    pytest.param(["deploy/k3s/v3-service-deployment.yaml.tmpl"], False, [], ["tests/contracts"], id="a slow suite waits for --full"),
    pytest.param(["deploy/k3s/v3-service-deployment.yaml.tmpl"], True, [], ["tests/infrastructure", "tests/contracts"],
                 id="a slow suite runs with --full"),
    pytest.param([CHANGED_TEST], False, PYTHON, [CHANGED_TEST], id="a changed test file is run itself"),
    pytest.param(["tests/infrastructure/test_guide_with_a_client.py"], False, PYTHON, [],
                 id="a changed integration test file is left to its group in CI"),
    pytest.param(["tests/infrastructure/test_pipeline_connections.py"], True, PYTHON, [],
                 id="a changed integration test file is left out with --full too"),
    pytest.param(["tests/infrastructure/test_guide_with_a_client.py", CHANGED_TEST], False, PYTHON, [CHANGED_TEST],
                 id="a changed hermetic test file still runs beside an integration test file"),
    pytest.param(["services/v3-service/symbols.py", CHANGED_TEST], False, PYTHON, ["tests/v3-service"],
                 id="a changed test file is not run again when its suite runs"),
    pytest.param(["scripts/ci/verify.py"], False, PYTHON, ["tests/contracts"],
                 id="a change in scripts runs the contract tests"),
    pytest.param(["tests/e2e/conftest.py"], False, PYTHON, [],
                 id="a file that does not send to the agent does not run that test"),
    pytest.param(["atlas/cli.py", "scripts/ci/verify.py"], False, PYTHON, ["tests/atlas", "tests/contracts"],
                 id="the test that lists the senders is not added when its suite already runs"),
    pytest.param(["docs/project/gates.md"], False, [], ["tests/contracts"],
                 id="a document runs the contract tests"),
    pytest.param(["docs/project/plan-4.0/x.md"], False, [], ["tests/contracts", PLAN_GUARD],
                 id="a file under the local plan folder runs the plan guard"),
    pytest.param(["docs/project/plan-4.0"], False, [], ["tests/contracts", PLAN_GUARD],
                 id="a tracked symlink at the local plan path runs the plan guard"),
    pytest.param(["scripts/ci/verify.py", "docs/project/plan-4.0/x.md"], True, PYTHON,
                 ["tests/infrastructure", "tests/contracts"],
                 id="the plan guard is not added when its suite already runs"),
    pytest.param(["scripts/eval/phase0.py"], True, PYTHON, ["tests/infrastructure", "tests/contracts", "tests/e2e"],
                 id="a change in scripts/eval with --full runs the end-to-end tests too"),
    pytest.param(["scripts/research/masking_replay.py"], True, PYTHON, ["tests/infrastructure", "tests/contracts", "tests/e2e"],
                 id="a change in scripts/research with --full runs the end-to-end tests too"),
    pytest.param(["scripts/ci/code_health.py"], True, PYTHON, ["tests/infrastructure", "tests/contracts"],
                 id="a change in another scripts folder with --full does not run the end-to-end tests"),
    pytest.param(["scripts/install.sh"], False, ["shellcheck"], ["tests/contracts"], id="a shell script picks shellcheck"),
    pytest.param([".github/workflows/test.yml"], False, ["workflow-yaml"], ["tests/contracts"],
                 id="a workflow picks the YAML check and the contract tests"),
    pytest.param([".github/workflows/test.yml"], True, ["workflow-yaml"], ["tests/infrastructure", "tests/contracts"],
                 id="a workflow with --full runs the workflow tests too"),
    pytest.param([".github/actions/docker-hub-mirror/action.yml"], True, [], ["tests/infrastructure", "tests/contracts"],
                 id="a local action with --full runs the workflow tests"),
    pytest.param(["deploy/compose/docker-compose.rocm.yml"], False,
                 ["compose", "compose-rocm", "compose-vulkan", "compose-cpu", "compose-macos"], ["tests/contracts"],
                 id="a compose file picks every compose check"),
    pytest.param(["deploy/compose/docker-compose.rocm.yml"], True,
                 ["compose", "compose-rocm", "compose-vulkan", "compose-cpu", "compose-macos"],
                 ["tests/infrastructure", "tests/contracts"],
                 id="a compose file with --full runs both suites that read deploy files"),
    pytest.param(["deploy/k3s/llama-deployment.yaml.tmpl"], False, [], ["tests/contracts"],
                 id="a deploy file runs the contract tests"),
    pytest.param(["deploy/k3s/llama-deployment.yaml.tmpl"], True, [], ["tests/infrastructure", "tests/contracts"],
                 id="a deploy file with --full runs both suites that read deploy files"),
])
def test_a_change_picks_the_gates_and_suites_that_cover_its_files(verify, changed, full, gates, suites):
    assert verify.select(changed, full) == (ALWAYS + gates, suites)


def test_a_file_that_sends_to_the_agent_runs_the_test_that_lists_the_senders(verify, tmp_path, monkeypatch):
    # Not written inside the call: the contract test would then list this file as a sender.
    source = 'requests.post(url + "/v1/agent")'
    (tmp_path / "sender.py").write_text(source, encoding="utf-8")
    monkeypatch.setattr(verify, "ROOT", tmp_path)

    _, suites = verify.select(["sender.py"], False)

    assert suites == [SENDERS]


def test_a_document_with_full_runs_only_the_infrastructure_tests_that_can_read_it(verify):
    _, suites = verify.select(["docs/project/gates.md"], True)

    assert "tests/contracts" in suites
    assert "tests/infrastructure" not in suites
    # This test reads each tracked file and does not name docs.
    assert "tests/infrastructure/supply/test_no_committed_secrets.py" in suites
    assert "tests/infrastructure/nightly/test_nightly_server_unit.py" in suites
    assert "tests/infrastructure/bootstrap/test_compose_configuration.py" not in suites


def test_every_gate_it_can_pick_exists_and_has_a_fix(verify):
    known = set(verify.load_gates_module()._gates(("tests/contracts",)))
    picked = {name for _, names in verify.GATES_BY_PATH + verify.SLOW_GATES_BY_PATH for name in names}
    assert picked <= known, sorted(picked - known)
    for name in picked | {"python-tests", "go-proxy-changed-tests", "code-health", "repeated-text"}:
        assert verify.FIXES.get(name, "").strip(), name


def test_skipped_integration_names_what_a_changed_integration_file_needs_and_where_it_runs(verify):
    assert verify.skipped_integration(["tests/infrastructure/test_guide_with_a_client.py", CHANGED_TEST]) == [
        "skip tests/infrastructure/test_guide_with_a_client.py: integration test "
        "(needs the endpoint profile with a fake engine; runs in the job `Pipeline connections`)"]


def test_main_skips_an_integration_test_file_and_passes_without_running_python_tests(verify, monkeypatch, capsys):
    integration = "tests/infrastructure/test_guide_with_a_client.py"
    monkeypatch.setattr(verify, "changed_files", lambda base: ("abc1234", [integration]))
    monkeypatch.setattr(verify, "advisory", lambda changed, base: [])
    monkeypatch.setattr(verify.sys, "argv", ["verify.py", "--base", "HEAD"])
    ran = []

    def record(pr, gates):
        ran.extend(gate.name for gate in gates)
        return 0

    monkeypatch.setattr(verify, "run_gates", record)
    assert verify.main() == 0
    assert "python-tests" not in ran
    assert {"python-compile", "min-python", "ruff", "code-health", "test-integrity", "dockerfile-sources"} <= set(ran)
    out = capsys.readouterr().out
    assert ("skip tests/infrastructure/test_guide_with_a_client.py: integration test "
            "(needs the endpoint profile with a fake engine; runs in the job `Pipeline connections`)") in out
    assert "verify: all checks that ran passed" in out


def test_changed_go_test_files_give_a_run_pattern(verify):
    pattern = verify.changed_go_tests(["services/proxy/internal/endpoint/chat_test.go", "services/proxy/internal/endpoint/chat.go", "clients/tui/chat_test.go"])
    assert pattern.startswith("^(Test")
    assert pattern.endswith(")$")
    assert verify.changed_go_tests(["services/proxy/internal/endpoint/chat.go"]) == ""


def test_a_short_output_is_shown_whole_and_a_long_one_by_its_failing_lines(verify):
    assert verify.failing_lines("one\ntwo") == ["one", "two"]
    long = "\n".join(["ok  line"] * 100 + ["--- FAIL: TestX (0.00s)", "agent_test.go:12: got 1, want 2"])
    assert verify.failing_lines(long) == ["--- FAIL: TestX (0.00s)", "agent_test.go:12: got 1, want 2"]
    assert len(verify.failing_lines("\n".join(f"Error {i}" for i in range(500)))) == 40


def test_the_base_reaches_git_as_a_revision_and_never_as_an_option(verify, monkeypatch):
    calls = []

    def record(argv, **_):
        calls.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="0000000\n", stderr="")

    monkeypatch.setattr(verify.subprocess, "run", record)
    verify.changed_files("--not-a-branch")
    merge_base = calls[0]
    assert merge_base[merge_base.index("--not-a-branch") - 1] == "--end-of-options"


def test_a_base_that_reads_as_an_option_is_refused():
    done = subprocess.run([sys.executable, str(SCRIPT), "--base=--not-a-branch"], capture_output=True, text=True, check=False)
    assert done.returncode == 2
    assert "Not a valid object name" in done.stderr
    assert "fix:" in done.stderr


def test_a_dockerfile_change_asks_for_hadolint_when_it_is_not_installed(verify, monkeypatch):
    monkeypatch.setattr(verify.shutil, "which", lambda name: None)
    assert verify.hadolint_notes(["services/inference/Dockerfile.vulkan"]) == [
        "skip hadolint: it is not installed (https://github.com/hadolint/hadolint/releases)"]


def test_a_dockerfile_change_shows_the_findings_of_its_own_files(verify, monkeypatch):
    monkeypatch.setattr(verify.shutil, "which", lambda name: "/usr/bin/" + name)
    listed = "services/proxy/Dockerfile:2: DL3003 warning: Use WORKDIR\nservices/v3-service/Dockerfile:9: DL3008 warning: Pin\nhadolint: 2 finding(s)\n"
    monkeypatch.setattr(verify.subprocess, "run", lambda *args, **kwargs: verify.subprocess.CompletedProcess(args, 0, listed, ""))
    assert verify.hadolint_notes(["services/proxy/Dockerfile", "docs/API.md"]) == [
        "note hadolint (reports, does not fail):", "  services/proxy/Dockerfile:2: DL3003 warning: Use WORKDIR"]


def test_the_advisory_shows_what_the_integrity_check_finds(verify, monkeypatch):
    # The advisory skips the integrity check without a word when the script is not at the path that it names.
    found = "scripts/ci/integrity_check.py: change to the gate list\n"
    monkeypatch.setattr(verify.subprocess, "run", lambda *args, **kwargs: verify.subprocess.CompletedProcess(args, 0, found, ""))
    assert verify.advisory(["README.md"], "origin/dev") == [
        "note integrity check (reports, does not fail):", "  scripts/ci/integrity_check.py: change to the gate list"]


def test_a_change_with_no_dockerfile_does_not_run_hadolint(verify):
    assert verify.hadolint_notes(["services/proxy/internal/endpoint/chat.go", "scripts/ci/check_dockerfile_sources.py"]) == []



def test_golangci_lint_runs_in_the_folder_of_each_go_module_the_change_touches(verify, monkeypatch):
    monkeypatch.setattr(verify.shutil, "which", lambda name: "/usr/bin/" + name)
    folders = []
    monkeypatch.setattr(verify.subprocess, "run", lambda args, cwd, **kwargs: folders.append(cwd) or
                        verify.subprocess.CompletedProcess(args, 0, "0 issues.\n", ""))
    assert verify.golangci_notes(["services/proxy/x.go", "clients/tui/y.go", "clients/harness/z.go"], "origin/dev") == []
    assert folders == [verify.ROOT / "services" / "proxy", verify.ROOT / "clients" / "tui", verify.ROOT / "clients" / "harness"]
    assert all(folder.is_dir() for folder in folders)


def test_verify_full_with_xdist_runs_the_python_tests_in_four_processes(verify, monkeypatch):
    gates_module = verify.load_gates_module()
    monkeypatch.setattr(gates_module, "_module_available", lambda name: name == "xdist")

    gates = verify.gates_to_run(gates_module, ["services/v3-service/symbols.py"], True, "abc1234")

    command = next(gate.command for gate in gates if gate.name == "python-tests")
    assert command == (sys.executable, "-m", "pytest", "tests/v3-service", "--no-header", "-q", "-n", "4")


def test_verify_full_without_xdist_runs_the_python_tests_in_one_process(verify, monkeypatch):
    gates_module = verify.load_gates_module()
    monkeypatch.setattr(gates_module, "_module_available", lambda name: False)

    gates = verify.gates_to_run(gates_module, ["services/v3-service/symbols.py"], True, "abc1234")

    command = next(gate.command for gate in gates if gate.name == "python-tests")
    assert command == (sys.executable, "-m", "pytest", "tests/v3-service", "--no-header", "-q")


def test_verify_without_full_runs_the_python_tests_in_one_process_even_with_xdist(verify, monkeypatch):
    gates_module = verify.load_gates_module()
    monkeypatch.setattr(gates_module, "_module_available", lambda name: name == "xdist")

    gates = verify.gates_to_run(gates_module, ["services/v3-service/symbols.py"], False, "abc1234")

    command = next(gate.command for gate in gates if gate.name == "python-tests")
    assert command == (sys.executable, "-m", "pytest", "tests/v3-service", "--no-header", "-q")


@pytest.mark.parametrize("full", [False, True])
def test_a_changed_python_file_picks_the_repeated_text_check_with_the_merge_base(verify, full):
    gates = verify.gates_to_run(verify.load_gates_module(), ["services/v3-service/symbols.py"], full, "abc1234")

    command = next(gate.command for gate in gates if gate.name == "repeated-text")
    assert command == (sys.executable, "scripts/ci/repeated_text.py", "--base", "abc1234")


def test_a_change_with_no_python_file_does_not_pick_the_repeated_text_check(verify):
    gates = verify.gates_to_run(verify.load_gates_module(), ["README.md", "scripts/install.sh"], True, "abc1234")

    assert "repeated-text" not in [gate.name for gate in gates]
