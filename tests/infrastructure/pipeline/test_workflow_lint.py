"""The workflow files keep the rules that zizmor and actionlint check in CI.

The two tools run in their own jobs. These tests hold what does not need the
tools: each tool is a download held against a recorded checksum, and every
checkout step drops the job's token unless its line says why it keeps it.
"""
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
LINT = ROOT / ".github" / "workflows" / "workflow-lint.yml"
KEEPS_TOKEN = "# zizmor: ignore[artipacked]"


def checkout_problems(name: str, text: str) -> list[str]:
    """A message when a checkout step of this workflow keeps the job's token and no line says why."""
    jobs = (yaml.safe_load(text) or {}).get("jobs") or {}
    kept = [step for job in jobs.values() for step in job.get("steps") or []
            if str(step.get("uses", "")).startswith("actions/checkout@")
            and (step.get("with") or {}).get("persist-credentials") is not False]
    # A step says why when its line carries the marker and the line above it is a comment that gives the reason.
    lines = text.splitlines()
    said_why = sum(1 for n, line in enumerate(lines)
                   if re.match(r"\s*persist-credentials: true\s+" + re.escape(KEEPS_TOKEN), line)
                   and n > 0 and lines[n - 1].strip().startswith("# "))
    if len(kept) == said_why:
        return []
    return [(f"{name}: {len(kept)} checkout step(s) keep the job's token in the checkout's git settings, and "
             f"{said_why} of them say why. Fix: add `persist-credentials: false` under `with:` "
             f"of the step. If a later step must push with the token, write `persist-credentials: true  {KEEPS_TOKEN}` "
             "with a comment line above it that gives the reason.")]


def test_there_are_workflows_to_read():
    assert len(WORKFLOWS) >= 20


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_every_checkout_step_drops_the_token_or_says_why_it_keeps_it(path):
    assert checkout_problems(path.name, path.read_text(encoding="utf-8")) == []


STEP = "jobs:\n  one:\n    steps:\n      - uses: actions/checkout@0123  # v1\n"


@pytest.mark.parametrize("step, found", [
    pytest.param(STEP, 1, id="no with: the token is kept"),
    pytest.param(STEP + "        with:\n          fetch-depth: 0\n", 1, id="no persist-credentials: the token is kept"),
    pytest.param(STEP + "        with:\n          persist-credentials: true\n", 1,
                 id="persist-credentials true without the marker"),
    pytest.param(STEP + "        with:\n          persist-credentials: true  # zizmor: ignore[artipacked]\n", 1,
                 id="the marker without a comment of reason above it"),
    pytest.param(STEP + "        with:\n          persist-credentials: false\n", 0,
                 id="persist-credentials false: the token is dropped"),
    pytest.param(STEP + "        with:\n          # The job pushes to this branch.\n"
                        "          persist-credentials: true  # zizmor: ignore[artipacked]\n", 0,
                 id="the marker with a comment of reason above it"),
    pytest.param("jobs:\n  one:\n    steps:\n      - uses: actions/setup-go@0123  # v1\n", 0, id="not a checkout step"),
])
def test_the_checkout_rule_names_a_step_that_keeps_the_token(step, found):
    assert len(checkout_problems("x.yml", step)) == found


def test_a_checkout_problem_says_how_to_fix_it():
    message = checkout_problems("x.yml", STEP)[0]
    assert message.startswith("x.yml: 1 checkout step(s) keep the job's token")
    assert "Fix: add `persist-credentials: false`" in message


@pytest.mark.parametrize("tool, version", [("ZIZMOR", r"v\d+\.\d+\.\d+"), ("ACTIONLINT", r"\d+\.\d+\.\d+")],
                         ids=["zizmor", "actionlint"])
def test_each_tool_is_held_against_a_recorded_checksum(tool, version):
    text = LINT.read_text(encoding="utf-8")
    assert re.search(rf"^ +{tool}_VERSION: {version}$", text, re.MULTILINE)
    assert re.search(rf"^ +{tool}_SHA256: [0-9a-f]{{64}}$", text, re.MULTILINE)
    assert re.search(rf'echo "\$\{{{tool}_SHA256\}}  \S+" \| sha256sum --check --status', text)


def test_a_finding_fails_each_job():
    jobs = yaml.safe_load(LINT.read_text(encoding="utf-8"))["jobs"]
    assert set(jobs) == {"zizmor", "actionlint"}
    for name in ("zizmor", "actionlint"):
        run = jobs[name]["steps"][-1]["run"]
        assert re.search(rf'if ! "\$RUNNER_TEMP/bin/{name}" [^\n]*"\$\{{files\[@\]\}}"; then', run)
        assert run.count("exit 1") == 2
        assert "continue-on-error" not in jobs[name]
        assert "continue-on-error" not in jobs[name]["steps"][-1]


def unescape_actionlint_format(template: str) -> str:
    """The template after actionlint turns each backslash escape in -format into its character.

    actionlint does this before it parses the template, so a backslash escape
    inside a quoted string would put a real newline inside that string.
    """
    escapes = {
        "\\": "\\",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "a": "\a",
        "b": "\b",
        "f": "\f",
        "v": "\v",
    }
    result = []
    index = 0
    while index < len(template):
        char = template[index]
        if char == "\\" and index + 1 < len(template) and template[index + 1] in escapes:
            result.append(escapes[template[index + 1]])
            index += 2
        else:
            result.append(char)
            index += 1
    return "".join(result)


def test_the_actionlint_annotation_format_ends_each_error_with_a_newline():
    run = yaml.safe_load(LINT.read_text(encoding="utf-8"))["jobs"]["actionlint"]["steps"][-1]["run"]
    match = re.search(r"-format '([^']*)'", run)
    assert match is not None, "the actionlint job has no -format template"
    template = unescape_actionlint_format(match.group(1))
    assert template.endswith("\n{{end}}")
    for action in re.findall(r"\{\{(.*?)\}\}", template, flags=re.DOTALL):
        for quoted in re.findall(r'"([^"]*)"', action):
            assert "\n" not in quoted, (
                f"a quoted string in {{{{{action}}}}} holds a newline, "
                "so actionlint cannot parse the template")
            assert "\r" not in quoted, (
                f"a quoted string in {{{{{action}}}}} holds a carriage return, "
                "so actionlint cannot parse the template")


def test_the_jobs_read_the_workflow_files_and_no_folder_below_them():
    text = LINT.read_text(encoding="utf-8")
    assert text.count("files=(.github/workflows/*.yml .github/workflows/*.yaml)") == 1
    assert text.count("files=(.github/workflows/*.yml .github/workflows/*.yaml .github/actions/*/action.yml)") == 1


def test_zizmor_reads_the_actions_of_this_repository_too():
    """A workflow runs the steps of a local action as its own, so the same rules hold for them.

    actionlint reads workflow files only. What it would check in an action
    file is held by zizmor and by tests/infrastructure/pipeline/test_dev_results.py.
    """
    jobs = yaml.safe_load(LINT.read_text(encoding="utf-8"))["jobs"]
    assert ".github/actions/*/action.yml" in jobs["zizmor"]["steps"][-1]["run"]
    assert ".github/actions" not in jobs["actionlint"]["steps"][-1]["run"]
    assert sorted((ROOT / ".github" / "actions").glob("*/action.yml")), "no action file is there to read"


def test_the_lint_jobs_have_a_read_only_token():
    workflow = yaml.safe_load(LINT.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read"}
    assert all("permissions" not in job for job in workflow["jobs"].values())


# A step that runs only for one value of the matrix never runs once the matrix
# loses that value, and nothing fails: the job stays green without the step.
@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_a_comparison_with_a_matrix_value_names_a_value_the_matrix_has(path):
    jobs = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    for job_id, job in jobs.items():
        matrix = (job.get("strategy") or {}).get("matrix") or {}
        for key, value in re.findall(r"matrix\.(\w+) [=!]= '([^']*)'", json.dumps(job)):
            assert value in matrix.get(key, []), (
                f"{path.name}, job {job_id}: matrix.{key} is compared with {value!r}, which its matrix does not have")
