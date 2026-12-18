"""The script that writes the statuses of the development server and the two checks that read statuses of the server
agree: on the names, on the account that writes, and on the text of a status.

Each of the three has its own tests. These hold what no one of them can see alone.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load(path):
    spec = importlib.util.spec_from_file_location(f"atlas_statuses_{Path(path).stem}", ROOT / "scripts" / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


nightly, smoke, canary = load("nightly_run.py"), load("ci/smoke_result.py"), load("canary.py")
LIST = json.loads((ROOT / ".github" / "canary.json").read_text(encoding="utf-8"))["server"]
A_START = "2026-10-08T08:00:03Z"


def reports():
    """Reports of a night, passed and failed, as the run writes them."""
    tests = {"expected": 37, "collected": 37, "passed": 37, "failed": 0, "skipped": 0, "skip_reasons": {}}
    night = {"started": A_START, "mode": "night", "commit": "1" * 40, "result": "passed", "step": "done", "tests": tests}
    yield night
    yield {**night, "result": "failed: a step did not end", "tests": None, "step": "start the stack"}
    yield {**night, "result": "failed: x", "stack_stopped": "no: status 1"}
    yield {**night, "result": "failed: x", "tests": {**tests, "passed": 33, "failed": 3, "skipped": 1}}


def test_the_run_and_the_canary_use_the_same_name_and_the_run_writes_no_status_of_the_smoke_check():
    assert nightly.STATUS == LIST["status"] == "server/nightly"
    assert smoke.STATUS == "server/smoke"
    assert smoke.STATUS not in (nightly.STATUS, nightly.statuses.CLIENTS)


def test_the_two_checks_take_the_statuses_of_the_same_account():
    # The canary's list names no account (0) while the server has written no night; then the nights are not looked for.
    assert LIST["writer"] in (0, smoke.WRITER), (
        f"scripts/ci/smoke_result.py takes the statuses of the account {smoke.WRITER} (WRITER), and .github/canary.json "
        f"names the account {LIST['writer']} (`server.writer`). Both are the account of the server's GitHub App. Fix: "
        "give both the same id, or 0 in the list while the nights are not looked for.")
    assert type(smoke.WRITER) is int
    assert smoke.WRITER > 0


def test_the_unit_of_the_servers_timer_names_the_same_account_and_the_app_by_its_client_id():
    unit = (ROOT / "scripts" / "server" / "atlas-nightly.service").read_text(encoding="utf-8")
    words = re.sub(r"\\\n\s*", "", unit).split()
    assert int(words[words.index("--status-writer") + 1]) == smoke.WRITER == 340202947
    assert words[words.index("--status-app") + 1] == "Iv23liQAJ0Ousufa05LE"
    # Both are public names of the app. The key of the app is in no file of the repository.
    for path in sorted((ROOT / "scripts").rglob("*")) + sorted((ROOT / ".github").rglob("*")):
        if path.is_file() and path.suffix in (".py", ".sh", ".service", ".timer", ".yml", ".json"):
            assert "PRIVATE KEY" not in path.read_text(encoding="utf-8", errors="replace"), path


def test_the_repository_and_the_address_are_the_same_for_the_writer_and_the_reader():
    assert (nightly.statuses.REPOSITORY, nightly.statuses.GITHUB_API) == (smoke.REPOSITORY, smoke.GITHUB_API) == ("inferstep/ATLAS", "https://api.github.com")


def test_the_canary_check_reads_the_start_time_of_a_night_from_the_text_of_its_status():
    for report in reports():
        status, _why = nightly.status_of(report)
        assert canary.start_of(status) == A_START, status["description"]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", A_START)
