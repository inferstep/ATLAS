"""Check how workflows handle a push to dev or main while a run is active.

EVERY_PUSH_ENDS, NEWEST_PUSH_CANCELS, and NEWEST_PUSH_WAITS list the
workflows with a concurrency group. NO_GROUP lists the other workflows.
A new workflow that starts on a push to dev or main must be on one list.
"""
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
# Their results are kept for each commit: coverage and the result of each test.
# Each with its concurrency group. A workflow that also runs for pull
# requests has the commit in its group only for a push.
BY_COMMIT_FOR_A_PUSH = "${{ github.event_name == 'push' && github.sha || github.ref }}"
EVERY_PUSH_ENDS = {
    "test.yml": ("tests-" + BY_COMMIT_FOR_A_PUSH, "${{ github.event_name != 'push' }}"),
    "vscode-extension.yml": ("vscode-extension-" + BY_COMMIT_FOR_A_PUSH, "${{ github.event_name != 'push' }}"),
    # It starts on a push only, so its group is the commit and it never cancels.
    "dev-results.yml": ("dev-results-${{ github.sha }}", False),
}
# The result for the newest commit takes the place of an older one.
NEWEST_PUSH_CANCELS = {
    "client-smoke.yml": "the drift watch of the newest commit takes the place of an older run",
    "codeql.yml": "the analysis of the newest commit holds every finding of the older ones",
    "harness-programs.yml": "it tests the harness program as it is now; an older commit's result is not kept",
    "install-test.yml": "it tests the installer as it is now; an older commit's result is not kept",
    "jetbrains-plugin.yml": "it builds and tests the plugin as it is now; an older commit's result is not kept",
    "sonar.yml": "the analysis of the newest commit takes the place of the older one",
}
# On dev, the newest push waits so the active build can save its cache.
NEWEST_PUSH_WAITS = {
    "build-images.yml": ("build-images-${{ github.ref }}", "${{ github.ref != 'refs/heads/dev' }}"),
}
# No concurrency group at all: no run of it cancels another.
NO_GROUP = {
    "scorecard.yml": "it starts on a push to main only, once a week, and by hand; its runs do not get in each other's way",
}


def read(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(EVERY_PUSH_ENDS))
def test_a_pushed_commit_has_a_group_of_its_own_and_is_not_cancelled(name):
    concurrency = read(name)["concurrency"]
    group, cancels = EVERY_PUSH_ENDS[name]
    assert concurrency["group"] == group
    assert concurrency["cancel-in-progress"] == cancels


@pytest.mark.parametrize("name", sorted(NEWEST_PUSH_CANCELS))
def test_where_the_newest_push_cancels_the_group_is_the_branch(name):
    concurrency = read(name)["concurrency"]
    assert concurrency["group"].endswith("-${{ github.ref }}")
    assert concurrency["cancel-in-progress"] is True


@pytest.mark.parametrize("name", sorted(NEWEST_PUSH_WAITS))
def test_where_the_newest_push_waits_on_dev_the_group_is_the_branch(name):
    concurrency = read(name)["concurrency"]
    group, cancels = NEWEST_PUSH_WAITS[name]
    assert concurrency["group"] == group
    assert concurrency["cancel-in-progress"] == cancels


@pytest.mark.parametrize("name", sorted(NO_GROUP))
def test_a_workflow_listed_with_no_group_has_none(name):
    assert "concurrency" not in read(name)
    assert NO_GROUP[name].strip()


def test_every_workflow_that_starts_on_a_push_to_dev_or_main_is_on_one_of_the_lists():
    on_push = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        # PyYAML reads the key `on` as the boolean True.
        push = (read(path.name).get(True) or {}).get("push")
        if isinstance(push, dict) and {"dev", "main"} & set(push.get("branches") or []):
            on_push.append(path.name)
    undecided = [
        name for name in on_push if name not in {**EVERY_PUSH_ENDS, **NEWEST_PUSH_CANCELS, **NEWEST_PUSH_WAITS, **NO_GROUP}
    ]
    assert undecided == [], (
        f"{undecided} start on a push to dev or main and are on no list in this test. "
        "Add each to EVERY_PUSH_ENDS when its results are kept for each commit (then give it the group by commit), "
        "or to NEWEST_PUSH_CANCELS with the reason why an older run can be cancelled. "
        "Use NEWEST_PUSH_WAITS when the active run on dev must finish. Give its group and cancellation expression."
    )
    assert sorted([*EVERY_PUSH_ENDS, *NEWEST_PUSH_CANCELS, *NEWEST_PUSH_WAITS, *NO_GROUP]) == on_push
