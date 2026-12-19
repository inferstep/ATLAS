"""The live client check of a night runs after the stack of the night has stopped, under the same lock, and has a status
of its own. The stand-ins are the ones of the nightly tests: no test reaches docker, a model or the network.
"""
import subprocess
from types import SimpleNamespace

import pytest

from tests.infrastructure.nightly.test_nightly_run import HEAD, Night, nightly

# What the stand-in of Python does for the check: it tries the lock of the card, and writes the result of the plan.
CLIENT_CHECK = '''
if args[:2] == ["scripts/client_smoke.py", "live"]:
    import fcntl
    try:
        fcntl.flock(open(home + "/lock"), fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock = "free"
    except OSError:
        lock = "held"
    open(home + "/lock-at-the-check", "w").write(lock)
    out = args[args.index("--out") + 1]
    os.makedirs(out)
    json.dump(plan["client_result"], open(out + "/result.json", "w"))
    sys.exit(1)
'''


def test_the_check_runs_after_the_stack_stopped_under_the_same_lock_and_its_failure_has_its_own_status(tmp_path):
    result = {"outcome": "failed", "clients": {"opencode": {"outcome": "passed"}, "crush": {"outcome": "failed"}}}
    night = Night(tmp_path, from_the_tree=True, client_result=result)
    (night.dir / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    (night.dir / "strata.json").write_text("{}\n")
    with (tmp_path / "stand-ins" / "python-for-the-run.py").open("a") as stand_in:
        stand_in.write(CLIENT_CHECK)

    night.run()

    calls = [" ".join(call["args"]) for call in night.calls()]
    (check,) = [number for number, call in enumerate(calls) if call.startswith("scripts/client_smoke.py live")]
    (stack_down,) = [number for number, call in enumerate(calls) if " down " in call]
    assert stack_down < check
    assert "--images localhost/atlas-nightly/{}:night" in calls[check]
    assert f"--strata {night.dir / 'strata.json'}" in calls[check]
    assert (tmp_path / "lock-at-the-check").read_text() == "held"
    # The failure of a client changes neither the result of the night nor its status.
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    statuses = {status["context"]: status for status in night.waits()}
    assert set(statuses) == {"server/nightly", "server/clients"}
    assert statuses["server/nightly"]["state"] == "success"
    assert statuses["server/clients"] == {
        "context": "server/clients", "sha": HEAD, "state": "failure",
        "description": f"failed; started {night.report['started']}; opencode: passed; crush: failed"}


def test_a_check_that_does_not_end_is_a_failure_and_its_stack_is_stopped(tmp_path):
    (tmp_path / "tree" / "scripts").mkdir(parents=True)
    (tmp_path / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    (tmp_path / "strata.json").write_text("{}\n")
    report = {"result": "passed", "stack_stopped": "yes", "commit": HEAD, "started": "2026-12-12T08:00:03Z"}
    called = []

    def command(argv, limit, cwd, env=None):
        called.append(argv)
        if "scripts/client_smoke.py" in argv:
            raise subprocess.TimeoutExpired(argv, limit)
        return subprocess.CompletedProcess(argv, 0, "", "")

    args = SimpleNamespace(dir=tmp_path, python="python3")
    nightly.clients.check(args, report, tmp_path / "reports", command, "an-image/{}", "server/clients", nightly.Halted)

    assert called[-1] == ["docker", "compose", "-p", "atlas-client-live", "down", "--volumes", "--remove-orphans"]
    assert report["result"] == "passed"
    assert report["clients"]["outcome"] == "failed"
    assert report["clients"]["stack_stopped"] == "yes"
    assert report["clients"]["status"]["state"] == "failure"


def test_a_stop_of_the_night_during_the_check_stops_its_stack_and_has_no_status(tmp_path):
    (tmp_path / "tree" / "scripts").mkdir(parents=True)
    (tmp_path / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    (tmp_path / "strata.json").write_text("{}\n")
    report = {"result": "passed", "stack_stopped": "yes", "commit": HEAD, "started": "2026-12-12T08:00:03Z"}
    called = []

    def command(argv, limit, cwd, env=None):
        called.append(argv)
        if "scripts/client_smoke.py" in argv:
            raise nightly.Halted("the run was told to stop")
        return subprocess.CompletedProcess(argv, 0, "", "")

    args = SimpleNamespace(dir=tmp_path, python="python3")
    nightly.clients.check(args, report, tmp_path / "reports", command, "an-image/{}", "server/clients", nightly.Halted)

    assert called[-1] == ["docker", "compose", "-p", "atlas-client-live", "down", "--volumes", "--remove-orphans"]
    assert report["result"] == "passed"
    assert report["clients"] == {
        "outcome": "not run: the night was stopped during the check", "stack_stopped": "yes", "status": None}


@pytest.mark.parametrize("changes", [
    pytest.param({"stack_stopped": "no: status 1"}, id="the stack of the night still runs"),
    pytest.param({"result": "failed: the run was told to stop, in the step: the smoke run"}, id="the night was told to stop"),
])
def test_after_such_a_night_the_check_does_not_run_and_has_no_status(tmp_path, changes):
    (tmp_path / "tree" / "scripts").mkdir(parents=True)
    (tmp_path / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    report = {"result": "passed", "stack_stopped": "yes", "commit": HEAD, "started": "2026-12-12T08:00:03Z", **changes}

    def command(*_args, **_where):
        pytest.fail("the check started a command")

    args = SimpleNamespace(dir=tmp_path, python="python3")
    nightly.clients.check(args, report, tmp_path / "reports", command, "an-image/{}", "server/clients", nightly.Halted)

    assert report["clients"] == {"outcome": "not run: the night was stopped, or its stack still runs", "status": None}


def test_without_the_strata_file_the_check_does_not_start_and_its_status_is_a_failure(tmp_path):
    (tmp_path / "tree" / "scripts").mkdir(parents=True)
    (tmp_path / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    report = {"result": "passed", "stack_stopped": "yes", "commit": HEAD, "started": "2026-12-12T08:00:03Z"}

    def command(*_args, **_where):
        pytest.fail("the check started a command")

    args = SimpleNamespace(dir=tmp_path, python="python3")
    nightly.clients.check(args, report, tmp_path / "reports", command, "an-image/{}", "server/clients", nightly.Halted)

    assert report["result"] == "passed"
    assert report["clients"] == {
        "outcome": "failed", "why": "the nightly folder has no strata.json",
        "status": {"context": "server/clients", "sha": HEAD, "state": "failure",
                   "description": "failed; started 2026-12-12T08:00:03Z"}}


def test_the_status_gives_for_each_stratum_the_delivery_the_first_token_time_and_the_reused_tokens():
    result = {"outcome": "failed", "clients": {"opencode": {"outcome": "passed"}, "crush": {"outcome": "passed"}},
              "strata": {"long": {"delivered": False, "first_token_ms": None, "reused_prompt_tokens": 2_345_678},
                         "short": {"delivered": True, "first_token_ms": 1499, "reused_prompt_tokens": 12_400},
                         "medium": {"delivered": True, "first_token_ms": 3600.5, "reused_prompt_tokens": 0}}}
    report = {"commit": HEAD, "started": "2026-12-12T08:00:03Z"}

    status = nightly.clients.status_of(report, result, "server/clients")

    assert status["description"] == ("failed; started 2026-12-12T08:00:03Z; opencode: passed; crush: passed; "
                                     "short yes 1s 12k; medium yes 4s 0k; long no ?s 2346k")


def test_the_longest_status_text_has_at_most_140_characters_and_the_status_check_accepts_it():
    beyond_the_caps = {"delivered": True, "first_token_ms": 10**9, "reused_prompt_tokens": 10**12}
    result = {"outcome": "failed", "clients": {"opencode": {"outcome": "failed"}, "crush": {"outcome": "failed"}},
              "strata": {"short": beyond_the_caps, "medium": beyond_the_caps, "long": beyond_the_caps}}
    report = {"commit": HEAD, "started": "2026-12-12T08:00:03Z"}

    status = nightly.clients.status_of(report, result, "server/clients")

    assert status["description"].endswith("short yes >99s >9999k; medium yes >99s >9999k; long yes >99s >9999k")
    assert len(status["description"]) <= 140
    assert nightly.statuses.is_ours(status)


def test_a_stop_of_the_night_removes_the_labeled_client_containers_before_the_compose_down(tmp_path):
    (tmp_path / "tree" / "scripts").mkdir(parents=True)
    (tmp_path / "tree" / "scripts" / "client_smoke.py").write_text("# the check of dev\n")
    (tmp_path / "strata.json").write_text("{}\n")
    report = {"result": "passed", "stack_stopped": "yes", "commit": HEAD, "started": "2026-12-12T08:00:03Z"}
    called = []

    def command(argv, limit, cwd, env=None):
        called.append(argv)
        if "scripts/client_smoke.py" in argv:
            raise nightly.Halted("the run was told to stop")
        if argv[:2] == ["docker", "ps"]:
            # nightly_run.command gives standard error in the same text.
            return subprocess.CompletedProcess(argv, 0, "abc123def456\nWARNING: a\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    args = SimpleNamespace(dir=tmp_path, python="python3")
    nightly.clients.check(args, report, tmp_path / "reports", command, "an-image/{}", "server/clients", nightly.Halted)

    assert called[-3:] == [
        ["docker", "ps", "--all", "--quiet", "--filter", "label=atlas-client-live"],
        ["docker", "rm", "--force", "abc123def456"],
        ["docker", "compose", "-p", "atlas-client-live", "down", "--volumes", "--remove-orphans"],
    ]
    assert report["clients"]["stack_stopped"] == "yes"
