#!/usr/bin/env python3
"""Run ATLAS quality gates with consistent local and CI reporting."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = "docker-compose.yml"
ALL_GO_PACKAGES = "./..."
# -count=1 makes Go run the tests again. Without it, Go can print an earlier result from its cache.
GO_TEST = ("go", "test", "-race", "-count=1")
NO_GO = "Go is not installed"
PYTHON_TARGETS = (
    "atlas",
    "tests",
    "services/geometric-lens",
    "services/v3-service",
    "services/sandbox",
)
# Mirrors the CI python-tests matrix (.github/workflows/test.yml) plus the
# e2e-acceptance suite, so the documented local gate runs what CI gates on.
# tests/e2e skips cleanly when the proxy binary isn't built;
# tests/infrastructure's integration-marked tests are excluded by the
# repo-wide `-m 'not integration'` addopts.
PYTEST_PATHS = ("tests/v3-service", "tests/atlas",
                "tests/infrastructure", "tests/concurrency", "tests/perf",
                "tests/contracts", "tests/e2e")
# services/geometric-lens/tests runs as its own gate (python-tests-lens), matching
# its dedicated CI matrix leg: services/geometric-lens/ and services/v3-service/ both define
# top-level modules named `pipeline`/`main`, so the two trees cannot share
# one pytest process.
LENS_PYTEST_PATH = "services/geometric-lens/tests"


@dataclass(frozen=True)
class Gate:
    name: str
    command: tuple[str, ...]
    cwd: Path = ROOT
    required: bool = True
    available: Callable[[], bool] = lambda: True
    unavailable_reason: str = "required tool is not installed"
    env: Optional[Dict[str, str]] = None
    # Where a `go test -json` gate writes its results as JUnit XML.
    junit: Optional[Path] = None


@dataclass
class Result:
    name: str
    status: str
    required: bool
    duration_seconds: float
    command: list[str]
    output: str = ""
    reason: str = ""


# Set to a directory to make the test gates write their coverage reports and
# their test results into it. CI sets it; without it a run is unchanged.
COVERAGE_DIR_ENV = "ATLAS_COVERAGE_DIR"


def _with_coverage(gates: dict[str, Gate]) -> dict[str, Gate]:
    """Add coverage and test-result output to the test gates when ATLAS_COVERAGE_DIR is set.

    Go gates write a cover profile, and run with -json so that the result of
    each test can be written as JUnit XML (see _go_test_report). pytest gates
    need pytest-cov; they write an LCOV report, whose paths are relative to
    the repo root, and keep the raw data file beside it so that the reports
    of several runs can be combined. They write their results as JUnit XML
    themselves.
    """
    out_dir = os.environ.get(COVERAGE_DIR_ENV, "").strip()
    if not out_dir:
        return gates
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    # The tests of internal/app also cover the packages it uses. The report of go-proxy-test names only its own packages,
    # so that it never shows the reference client as code without tests.
    for name, covered in (("go-proxy-test", ",".join(_proxy_packages())), ("go-reference-client-test", ALL_GO_PACKAGES),
                          ("go-tui-test", ALL_GO_PACKAGES)):
        gate, label = gates[name], name[: -len("-test")]
        flags = ("-json", f"-coverprofile={out / (label + '.out')}", "-covermode=atomic", f"-coverpkg={covered}")
        gates[name] = replace(gate, command=gate.command[:2] + flags + gate.command[2:], junit=out / (label + ".junit.xml"))
    for name, label in (("python-tests", "python"), ("python-tests-lens", "python-lens")):
        gate = gates[name]
        flags = ("--cov", f"--cov-report=lcov:{out / (label + '.lcov')}",
                 f"--junitxml={out / (label + '.junit.xml')}", "-o", "junit_family=legacy")
        env = dict(gate.env or {}, COVERAGE_FILE=str(out / f".coverage.{label}"))
        gates[name] = replace(gate, command=gate.command + flags, env=env)
    return gates


def _module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


# The suites need more than pytest: the sandbox service (fastapi, defusedxml)
# and the tree-sitter grammars. Without them many tests fail for a reason that
# is not the change's, so the python-tests gate says what to install instead of
# running.
PYTHON_SUITES_MISSING = ("pytest, fastapi, defusedxml or tree_sitter is not installed "
                         "(pip install --require-hashes -r .github/requirements/ci.txt)")


def _python_suites_installed() -> bool:
    return all(_module_available(name) for name in ("pytest", "fastapi", "defusedxml", "tree_sitter"))


def _command_available(name: str) -> bool:
    return shutil.which(name) is not None


def _docker_compose_available() -> bool:
    if not _command_available("docker"):
        return False
    completed = subprocess.run(
        ["docker", "compose", "version"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return completed.returncode == 0


def _shell_scripts() -> list[str]:
    """Every shell script in the repository. git lists the tracked ones, which leaves out a
    virtualenv or node_modules inside the checkout; without git, the tree is walked instead,
    skipping hidden directories and node_modules."""
    listed = subprocess.run(
        ["git", "ls-files", "*.sh"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    if listed.returncode == 0 and listed.stdout.strip():
        return sorted(listed.stdout.splitlines())
    return sorted(
        str(p.relative_to(ROOT))
        for p in ROOT.rglob("*.sh")
        if not any(
            part.startswith(".") or part == "node_modules" for part in p.relative_to(ROOT).parts
        )
    )


def _compose_gates() -> dict[str, Gate]:
    """One validation gate per compose file combination we ship.

    The overlays (`-f base -f overlay`) are what real installs run —
    validating only the base file lets an overlay-only regression (bad
    `!reset`, dangling service key) through. Combinations whose files
    don't exist in this checkout are skipped.
    """
    combos: dict[str, tuple[str, ...]] = {
        "compose": (COMPOSE_FILE,),
        "compose-rocm": (COMPOSE_FILE, "deploy/compose/docker-compose.rocm.yml"),
        "compose-vulkan": (COMPOSE_FILE, "deploy/compose/docker-compose.vulkan.yml"),
        "compose-cpu": (
            COMPOSE_FILE,
            "deploy/compose/docker-compose.vulkan.yml",
            "deploy/compose/docker-compose.cpu.yml",
        ),
        "compose-macos": (COMPOSE_FILE, "deploy/compose/docker-compose.macos.yml"),
    }
    gates: dict[str, Gate] = {}
    for name, files in combos.items():
        if not all((ROOT / f).exists() for f in files):
            continue
        command: list[str] = ["docker", "compose"]
        for f in files:
            command += ["-f", f]
        command += ["config", "-q"]
        gates[name] = Gate(
            name,
            tuple(command),
            required=False,
            available=_docker_compose_available,
            unavailable_reason="Docker Compose v2 is not available",
            # These gates only validate YAML structure, not runtime config,
            # so they run with no .env present. Supply placeholders for the
            # required (:?) interpolation vars so parsing succeeds — real
            # users still get the :? error from `atlas init` / compose up
            # if unset.
            env={
                "ATLAS_MODEL_FILE": "placeholder.gguf",
                "ATLAS_MODEL_NAME": "placeholder",
            },
        )
    return gates


def _with_workers(gates: dict[str, Gate], workers: int) -> dict[str, Gate]:
    """With more than one worker, the gate python-tests gives its tests to that many processes at once
    (pytest-xdist). Every test still runs once, and the result file holds every test."""
    if workers <= 1:
        return gates
    gate = gates["python-tests"]
    return {**gates, "python-tests": replace(gate, command=gate.command + ("-n", str(workers)))}


def _tree_gates(python: str) -> dict[str, Gate]:
    """The checks of the whole tree: the tests' integrity, that the Python compiles here and on the
    oldest supported version, and that each Dockerfile COPY has its source."""
    return {
        "test-integrity": Gate(
            "test-integrity",
            (python, "tests/validate_tests.py"),
        ),
        "python-compile": Gate(
            "python-compile",
            (python, "-m", "compileall", "-q", *PYTHON_TARGETS),
        ),
        # compileall proves the tree parses on the interpreter running CI.
        # It cannot see syntax that parses everywhere but is only *evaluated*
        # correctly on newer versions — a PEP 604 annotation is valid syntax
        # on 3.9 and raises TypeError at import. This compares the tree
        # against pyproject's declared requires-python instead.
        "min-python": Gate(
            "min-python",
            (python, "scripts/ci/check_min_python.py"),
        ),
        # A COPY whose source was deleted breaks only the image build —
        # imports, tests, and lint all stay green, so nothing else sees it.
        "dockerfile-sources": Gate(
            "dockerfile-sources",
            (python, "scripts/ci/check_dockerfile_sources.py"),
        ),
    }


def _python_test_gates(python: str, pytest_paths: Sequence[str], go_env: dict[str, str]) -> dict[str, Gate]:
    """The Python test gates: the suites, the lens suite in its own process, and candidate staging
    against a real executor."""
    return {
        "python-tests": Gate(
            "python-tests",
            (python, "-m", "pytest", *pytest_paths, "--no-header", "-q"),
            available=_python_suites_installed,
            unavailable_reason=PYTHON_SUITES_MISSING,
        ),
        # Separate process on purpose — see the LENS_PYTEST_PATH comment.
        "python-tests-lens": Gate(
            "python-tests-lens",
            (python, "-m", "pytest", LENS_PYTEST_PATH, "--no-header", "-q"),
            available=lambda: (_module_available("pytest")
                               and _module_available("torch")),
            unavailable_reason="pytest/torch not installed "
                               "(pip install --require-hashes -r .github/requirements/lens.txt; "
                               "on a system other than x86-64 Linux: "
                               "pip install -r services/geometric-lens/requirements.txt)",
        ),
        # Candidate staging against a REAL executor process, not a stub.
        # Isolation, `finally` teardown and the before/after observation are
        # properties of the running executor, and a stub can only assert that
        # the contract was honoured, never that it is. Optional because it
        # needs uvicorn/fastapi and a free port; when those are missing it
        # reports `unavailable`, which the skip policy does not count as a
        # pass. `--only staging-executor` makes a missing dependency a failure.
        "staging-executor": Gate(
            "staging-executor",
            (python, "scripts/ci/staging-integration.py"),
            required=False,
            available=lambda: (_command_available("go")
                               and _module_available("uvicorn")
                               and _module_available("fastapi")),
            unavailable_reason="Go, uvicorn or fastapi is not installed "
                               "(pip install -r services/sandbox/requirements-runtime.txt)",
            env=go_env,
        ),
    }


def _proxy_packages() -> tuple[str, ...]:
    """Each package of services/proxy except those of the reference client.

    Go has no pattern for "all packages but these", so the folders are read.
    """
    proxy = ROOT / "services" / "proxy"
    files = [path.relative_to(proxy) for path in proxy.rglob("*.go")]
    packages = {f"./{file.parent.as_posix()}" for file in files if "testdata" not in file.parts}
    return tuple(sorted(packages - {"./.", "./internal/app"}))


def _go_gates(go_env: dict[str, str]) -> dict[str, Gate]:
    """The tests and the go vet of the proxy and the TUI."""
    return {
        "go-proxy-test": Gate(
            "go-proxy-test",
            (*GO_TEST, "-timeout", "20m", *_proxy_packages()),
            cwd=ROOT / "services" / "proxy",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        # The 3.x reference client. CI runs it only when scripts/ci/reference_client.py says that the change touches it.
        "go-reference-client-test": Gate(
            "go-reference-client-test",
            # An explicit budget, because Go's implicit 10m default is not one
            # this suite ever chose. internal/app is a single package of ~1470 tests
            # that run serially under -race. It measured 1473s before the
            # slot-erase retry stopped waiting on a refused erase (every fake
            # llama-server here answers /slots with 404, and each agent loop
            # paid 1.5s per slot for four slots), and 279s after. 20m is over
            # four times that measurement, room for a runner slower than this
            # machine, and it still bounds a real hang inside one job. A CI
            # panic here should be read from its goroutine dump: one young
            # running test means budget, a test stuck for minutes means hang.
            (*GO_TEST, "-timeout", "20m", ".", "./internal/app"),
            cwd=ROOT / "services" / "proxy",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        "go-tui-test": Gate(
            "go-tui-test",
            (*GO_TEST, ALL_GO_PACKAGES),
            cwd=ROOT / "clients" / "tui",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        "go-proxy-vet": Gate(
            "go-proxy-vet",
            ("go", "vet", ALL_GO_PACKAGES),
            cwd=ROOT / "services" / "proxy",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        "go-tui-vet": Gate(
            "go-tui-vet",
            ("go", "vet", ALL_GO_PACKAGES),
            cwd=ROOT / "clients" / "tui",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
    }


def _static_check_gates(python: str, go_env: dict[str, str]) -> dict[str, Gate]:
    """The static checks: staticcheck of both Go modules, mypy on the typed files, ruff and
    shellcheck."""
    return {
        "go-proxy-staticcheck": Gate(
            "go-proxy-staticcheck",
            ("go", "run", "honnef.co/go/tools/cmd/staticcheck@2026.1",
             ALL_GO_PACKAGES),
            cwd=ROOT / "services" / "proxy",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        "mypy-typed": Gate(
            "mypy-typed",
            (
                python, "-m", "mypy",
                "--ignore-missing-imports", "--no-error-summary",
                "--follow-imports=skip",
                "atlas/config_schema.py",
                "atlas/upgrade_engine.py",
                "atlas/artifact_manifest.py",
                "tests/perf/harness.py",
                "services/geometric-lens/geometric_lens/provenance.py",
            ),
            cwd=ROOT,
            available=lambda: _module_available("mypy"),
            unavailable_reason="mypy is not installed",
        ),
        "go-tui-staticcheck": Gate(
            "go-tui-staticcheck",
            ("go", "run", "honnef.co/go/tools/cmd/staticcheck@2026.1",
             ALL_GO_PACKAGES),
            cwd=ROOT / "clients" / "tui",
            available=lambda: _command_available("go"),
            unavailable_reason=NO_GO,
            env=go_env,
        ),
        "ruff": Gate(
            "ruff",
            (
                python,
                "-m",
                "ruff",
                "check",
                *PYTHON_TARGETS,
                "scripts",
            ),
            required=False,
            available=lambda: _module_available("ruff"),
            unavailable_reason="ruff is not installed",
        ),
        "shellcheck": Gate(
            "shellcheck",
            (
                "shellcheck",
                "--severity=warning",
                *_shell_scripts(),
            ),
            required=False,
            available=lambda: _command_available("shellcheck"),
            unavailable_reason="shellcheck is not installed",
        ),
    }


def _gates(pytest_paths: Sequence[str]) -> dict[str, Gate]:
    python = sys.executable
    go_env = {"GOCACHE": os.environ.get("GOCACHE", "")}  # empty: Go's own folder for this user
    return {
        **_tree_gates(python),
        **_python_test_gates(python, pytest_paths, go_env),
        **_go_gates(go_env),
        **_static_check_gates(python, go_env),
        **_compose_gates(),
        "workflow-yaml": Gate(
            "workflow-yaml",
            (
                python,
                "-m",
                "yamllint",
                "-d",
                "{rules: {line-length: disable, document-start: disable}}",
                ".github/workflows/",
            ),
            required=False,
            available=lambda: _module_available("yamllint"),
            unavailable_reason="yamllint is not installed",
        ),
    }


def _go_test_events(stream: str) -> tuple[list, dict, dict]:
    """From `go test -json`: the lines no test owns, each test's output, and how each test ended."""
    said, by_test, ended = [], defaultdict(list), {}
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if not isinstance(event, dict) or "Action" not in event:
            said.append(line)
            continue
        key = (event.get("Package", ""), event.get("Test", ""))
        if event["Action"] in ("output", "build-output"):
            (by_test[key] if key[1] else said).append(event.get("Output", "").rstrip("\n"))
        elif key[1] and event["Action"] in ("pass", "fail", "skip"):
            ended[key] = (event["Action"], float(event.get("Elapsed") or 0.0))
    return said, by_test, ended


def _junit_xml(by_test: dict, ended: dict) -> str:
    """The ended tests as JUnit XML, a suite for each package."""
    suites = ElementTree.Element("testsuites")
    for package in sorted({key[0] for key in ended}):
        cases = {test: result for (pkg, test), result in ended.items() if pkg == package}
        suite = ElementTree.SubElement(suites, "testsuite", name=package, tests=str(len(cases)),
                                       failures=str(sum(1 for action, _ in cases.values() if action == "fail")),
                                       skipped=str(sum(1 for action, _ in cases.values() if action == "skip")))
        for test, (action, seconds) in sorted(cases.items()):
            case = ElementTree.SubElement(suite, "testcase", classname=package, name=test, time=f"{seconds:.3f}")
            if action == "skip":
                ElementTree.SubElement(case, "skipped")
            elif action == "fail":
                text = "\n".join(by_test[(package, test)])
                ElementTree.SubElement(case, "failure", message="the test failed").text = re.sub(
                    r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd]", "", text)
    return ElementTree.tostring(suites, encoding="unicode")


def _go_test_report(stream: str) -> tuple[str, str]:
    """From the output of `go test -json`: what go test prints without -json, and the results as JUnit XML.

    The text is what each package said for itself (its `ok` or `FAIL` line,
    its coverage, a build error) after the output of every test that failed.
    A line that is not an event is kept as text, so nothing go test says is
    lost. Every other judgement reads the text, as it does without -json.
    """
    said, by_test, ended = _go_test_events(stream)
    failed = [line for key, (action, _) in ended.items() if action == "fail" for line in by_test[key]]
    return "\n".join(failed + said), _junit_xml(by_test, ended)


def _ran_no_test(command: Sequence[str], output: str) -> str:
    """Why a test command that exited 0 proves nothing; empty when it ran a test.

    pytest exits 0 when every collected test was skipped, and `go test` exits
    0 for packages with no test files, for a -run pattern that matches
    nothing, and for a package whose earlier result is in Go's test cache.
    Each would report a pass with no test behind it.
    """
    if "pytest" in command:
        summary = [line for line in output.splitlines() if re.search(r" in \d+(\.\d+)?s\b", line)]
        if not summary:
            return "pytest printed no summary line, so it is not known that a test ran"
        if not re.search(r"\b[1-9]\d* passed\b", summary[-1]):
            return f"pytest passed no test ({summary[-1].strip(' =')}): every test was skipped"
    if tuple(command[:2]) == ("go", "test"):
        ran = [line for line in output.splitlines() if line.startswith("ok ") and "[no tests to run]" not in line]
        if not ran:
            return "go test ran no test: no package has test files, or -run matched nothing"
        cached = [line.split()[1] for line in ran if "(cached)" in line.split("\t")]
        if cached:
            return (f"go test ran no test for {len(cached)} package(s), {', '.join(cached)}: it took the result of an "
                    "earlier run from its cache. Fix: run go test with -count=1")
    return ""


def _run_gate(gate: Gate, force_required: bool, timeout: Optional[int] = None) -> Result:
    required = gate.required or force_required
    if not gate.available():
        return Result(
            name=gate.name,
            status="unavailable",
            required=required,
            duration_seconds=0.0,
            command=list(gate.command),
            reason=gate.unavailable_reason,
        )

    env = os.environ.copy()
    if gate.env:
        env.update(gate.env)
    start = time.monotonic()
    try:
        completed = subprocess.run(
            gate.command,
            cwd=gate.cwd,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as stopped:
        # The output so far holds the stack that pytest writes for a test that
        # runs past faulthandler_timeout (pyproject.toml), so it names the test.
        return Result(
            name=gate.name,
            status="failed",
            required=required,
            duration_seconds=round(time.monotonic() - start, 3),
            command=list(gate.command),
            output=(stopped.output or b"").decode(errors="replace").rstrip(),
            reason=f"stopped after {timeout} s",
        )
    duration = time.monotonic() - start
    output = completed.stdout.rstrip()
    if gate.junit is not None:
        output, results = _go_test_report(output)
        gate.junit.write_text(results, encoding="utf-8")
    if completed.returncode != 0:
        reason = f"exit code {completed.returncode}"
    else:
        reason = _ran_no_test(gate.command, output)
    return Result(
        name=gate.name,
        status="failed" if reason else "passed",
        required=required,
        duration_seconds=round(duration, 3),
        command=list(gate.command),
        output=output,
        reason=reason,
    )


def _print_human(results: Sequence[Result]) -> None:
    labels = {"passed": "PASS", "failed": "FAIL", "unavailable": "UNAVAILABLE"}
    for result in results:
        requirement = "required" if result.required else "optional"
        print(
            f"[{labels[result.status]:11}] {result.name} "
            f"({requirement}, {result.duration_seconds:.3f}s)"
        )
        if result.reason:
            print(f"  {result.reason}")
        if result.status == "failed" and result.output:
            print(result.output)

    counts = {
        status: sum(result.status == status for result in results)
        for status in ("passed", "failed", "unavailable")
    }
    print(
        "\nSummary: "
        f"{counts['passed']} passed, {counts['failed']} failed, "
        f"{counts['unavailable']} unavailable"
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run ATLAS production-readiness quality gates."
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="GATE",
        help="run one gate; repeat to run several (selected gates are required)",
    )
    parser.add_argument(
        "--pytest-path",
        action="append",
        default=[],
        metavar="PATH",
        help="override the default hermetic pytest subsets",
    )
    parser.add_argument(
        "--pytest-workers",
        type=int,
        default=1,
        metavar="N",
        help="run the tests of the gate python-tests in N processes at once (needs pytest-xdist); 1 is one process",
    )
    parser.add_argument(
        "--gate-timeout",
        type=int,
        default=None,
        metavar="SECONDS",
        help="stop a gate's command after SECONDS and fail the gate, with its output so far; "
        "by default a gate runs until it ends",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--list", action="store_true", help="list gate names")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    gates = _with_workers(_with_coverage(_gates(args.pytest_path or PYTEST_PATHS)), args.pytest_workers)
    if args.list:
        for name, gate in gates.items():
            print(f"{name}\t{'required' if gate.required else 'optional'}")
        return 0

    unknown = sorted(set(args.only) - set(gates))
    if unknown:
        print(f"unknown gate(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    selected = args.only or list(gates)
    results = [_run_gate(gates[name], force_required=bool(args.only), timeout=args.gate_timeout)
               for name in selected]
    if args.json:
        print(json.dumps({"results": [asdict(result) for result in results]}, indent=2))
    else:
        _print_human(results)

    return int(
        any(result.status == "failed" for result in results)
        or any(result.required and result.status == "unavailable" for result in results)
    )


if __name__ == "__main__":
    raise SystemExit(main())
