"""The result of a run goes to GitHub as a status on the commit that ran, the key that writes it is read by the one
signing step only, and a look of the timer runs only what is due.

The stand-ins are the ones of the nightly tests: `openssl` signs with the key of the test, and a small server on this
machine answers as GitHub does. The script of the run has one fixed address. What a started run asks there is turned
to that server and written down. A look of the timer reads the clock, so the tests of what is due call that part in
their own process, with a time of their own. No test reaches the network. Every run has a time limit.
"""
import ast
import datetime as dt
import fcntl
import itertools
import json
import os
import re

import pytest

from tests.infrastructure.nightly import test_nightly_run as base
from tests.infrastructure.nightly.test_nightly_run import APP, HEAD, INSTALLATION, KEY, SCRIPT, TOKEN, WRITER, Night, a_stand_in_for_github, nightly

# The part of the run that keeps and sends the statuses: a module beside the script.
statuses = nightly.statuses

UTC = dt.timezone.utc
REPO = "/repos/inferstep/ATLAS"
A_START = "2026-10-08T08:00:03Z"
# The tests of a night that passed: each of the tests that need a real model.
EXPECTED = nightly.TESTS.expected
NIGHT = "passed; started {started}; " + f"{EXPECTED} of {EXPECTED} tests passed"
# A time inside the hour of the night.
EIGHT = dt.datetime(2026, 10, 8, 8, 10, tzinfo=UTC)
OTHER = "d" * 40
NO_KEY = "no key: the run was started without --status-key or without --status-app"
OPEN = "the key is not used: its file is open to the group or to others. Fix: chmod 600 on that file"


def three_calls(commit):
    """What one send asks GitHub: where the app is installed, a token for this one send, and the status itself."""
    return [f"GET {REPO}/installation", f"POST /app/installations/{INSTALLATION}/access_tokens", f"POST {REPO}/statuses/{commit}"]


def with_the_key(tmp_path, env=None, plan=None, **answers):
    """One night on a server that has the key, with a GitHub that answers in this way. Gives the night and what GitHub saw."""
    with a_stand_in_for_github(**answers) as github:
        night = Night(tmp_path, github=github.port, **(plan or {}))
        night.run(*night.with_the_key(), **(env or {}))
        return night, list(github.seen)


def look(night, *more):
    """One look of the timer, at a time when the night is not due."""
    # The hour of the night is twelve hours from now.
    night_hour = str((dt.datetime.now(UTC).hour + 12) % 24)
    return night.run("--tick", "--night-hour", night_hour, *night.with_the_key(), *more)


def left_by(night):
    """All that a run left behind: its output, and each file under the folder of the test but the key itself."""
    texts = {"the output of the run": night.done.stdout + night.done.stderr}
    for path in sorted(night.root.rglob("*")):
        if path.is_file() and not path.is_symlink() and path != night.key:
            texts[str(path.relative_to(night.root))] = path.read_text(errors="replace")
    return texts


# --- what is sent -------------------------------------------------------------------------------------------------

def test_a_night_that_passed_sends_a_green_status_named_server_nightly_on_the_commit_that_ran(tmp_path):
    night, seen = with_the_key(tmp_path)
    assert night.done.returncode == 0, night.done.stdout + night.done.stderr
    report = night.report
    status = {"context": "server/nightly", "sha": HEAD, "state": "success", "description": NIGHT.format(started=report["started"])}
    assert report["result"] == "passed"
    assert report["status"] == status
    assert report["sent"] == "sent: 1"
    assert [call["call"] for call in seen] == three_calls(HEAD)
    # The status has a name, a state and a text: no link.
    assert seen[2]["body"] == {"state": "success", "context": "server/nightly", "description": status["description"]}
    assert night.waits() == []
    assert night.waits("sent") == [status]
    assert night.done.stdout.splitlines()[-1] == "GitHub: sent: 1"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", report["started"])


def test_the_token_of_a_send_is_made_for_this_one_repository_and_for_statuses_only(tmp_path):
    night, seen = with_the_key(tmp_path)
    assert night.report["sent"] == "sent: 1"
    assert seen[1]["body"] == {"repositories": ["ATLAS"], "permissions": {"statuses": "write"}}
    # openssl gets the text to sign on its input, and the key as the path of its file.
    (sign,) = [call for call in night.calls() if call["tool"] == "openssl"]
    assert sign["args"] == ["dgst", "-sha256", "-sign", str(night.key)]
    # The proof that the key signed goes to the two calls that make the token, and the token only to the status.
    assert seen[0]["with"] == seen[1]["with"]
    assert seen[0]["with"].startswith("Bearer ey")
    assert seen[2]["with"] == f"Bearer {TOKEN}"


def test_the_key_the_proof_and_the_token_are_written_nowhere(tmp_path):
    night, seen = with_the_key(tmp_path)
    assert night.report["sent"] == "sent: 1"
    proof = seen[0]["with"].removeprefix("Bearer ")
    texts = left_by(night)
    assert len(texts) > 20
    assert {"calls.log", "asked.log", "nightly/run.env", "the output of the run"} <= set(texts)
    assert KEY in night.key.read_text()
    for where, text in texts.items():
        for secret in (KEY, TOKEN, proof, proof.rsplit(".", 1)[1]):
            assert secret not in text, where


def test_no_command_has_the_key_in_its_environment_and_only_openssl_is_given_its_path(tmp_path):
    night, _seen = with_the_key(tmp_path)
    calls = night.calls()
    assert {call["tool"] for call in calls} == {"git", "docker", "python-for-the-run", "nvidia-smi", "openssl"}
    assert len(calls) >= 26
    for call in calls:
        held = " ".join([*call["environment"], *call["environment"].values()])
        assert KEY not in held, call["tool"]
        assert TOKEN not in held, call["tool"]
        assert str(night.key) not in held, call["tool"]
        assert "status" not in held.lower(), call["tool"]
        if call["tool"] != "openssl":
            assert str(night.key) not in " ".join(call["args"]), call["args"]
    # The settings that the containers of the stack get hold neither the key nor where it lies.
    settings = (night.dir / "run.env").read_text() + (night.dir / "nightly.env").read_text()
    assert KEY not in settings
    assert str(night.key) not in settings
    assert str(night.key.parent) not in settings
    assert night.dir not in night.key.parents


def test_every_address_that_a_run_asks_is_githubs_own(tmp_path):
    night, seen = with_the_key(tmp_path)
    assert night.asked() == [(call["call"].split()[0], "https://api.github.com" + call["call"].split()[1]) for call in seen]
    assert len(night.asked()) == 3


def test_a_proxy_that_the_environment_names_is_not_used(tmp_path):
    proxy = "http://127.0.0.1:1"
    names = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
    night, seen = with_the_key(tmp_path, env=dict.fromkeys(names, proxy))
    assert night.report["sent"] == "sent: 1"
    assert [call["call"] for call in seen] == three_calls(HEAD)


def test_a_night_that_failed_sends_a_red_status_and_keeps_its_exit_status(tmp_path):
    night, seen = with_the_key(tmp_path, plan={"tests": {"tests": EXPECTED, "failures": 1}})
    assert night.done.returncode == 1
    assert night.report["result"] == "failed: 1 test(s) failed"
    said = f"failed; started {night.report['started']}; tests: {EXPECTED - 1} passed, 1 failed, 0 skipped of {EXPECTED}"
    assert seen[2]["body"] == {"state": "failure", "context": "server/nightly", "description": said}
    assert night.report["sent"] == "sent: 1"


@pytest.mark.parametrize("plan, result", [
    pytest.param({"card": ["4242, 9000"]}, "not run: the card was in use (1 process(es) hold 9000 MiB)", id="the card in use"),
    pytest.param({"built_from": {"atlas-proxy": base.OLD}}, base.stale("atlas-proxy"), id="an image not of the head"),
])
def test_a_night_that_did_not_take_place_sends_nothing_and_nothing_waits(tmp_path, plan, result):
    night, seen = with_the_key(tmp_path, plan=plan)
    assert night.done.returncode == 0
    assert night.report["result"] == result
    assert night.report["status"] == "no status: the run did not take place"
    assert night.report["sent"] == "nothing waits"
    assert seen == []
    assert night.asked() == []
    assert night.waits() == []
    assert night.waits("sent") == []


def a_report(**changes):
    """The report of a night that passed, with these changes."""
    tests = {"expected": 32, "collected": 32, "passed": 32, "failed": 0, "skipped": 0, "skip_reasons": {}}
    return {"started": A_START, "mode": "night", "commit": HEAD, "result": "passed", "step": "done", "tests": tests,
            "stack_stopped": "yes", **changes}


def the_tests(**numbers):
    return {**a_report()["tests"], **numbers}


NOT_GREEN = "no status: the report says passed, and its numbers are not those of a run that passed"
NO_COMMIT = "no status: the report does not say which commit ran"
NOT_RUN = "no status: the run did not take place"


@pytest.mark.parametrize("report, why", [
    pytest.param(a_report(result="not run: the card was in use"), NOT_RUN, id="not run: the card in use"),
    pytest.param(a_report(result="not run: the images are not of the head of the branch yet (x)"), NOT_RUN, id="not run: stale images"),
    pytest.param(a_report(result=""), NOT_RUN, id="no result"),
    pytest.param(a_report(result="passed with one note"), NOT_RUN, id="passed with a note"),
    pytest.param(a_report(result="Passed"), NOT_RUN, id="Passed in capitals"),
    # A report that says passed and whose numbers say something else is never green.
    pytest.param(a_report(tests=the_tests(skipped=1, passed=31)), NOT_GREEN, id="one test skipped"),
    pytest.param(a_report(tests=the_tests(collected=31, passed=31)), NOT_GREEN, id="one test fewer collected"),
    pytest.param(a_report(tests=the_tests(collected=33, passed=33)), NOT_GREEN, id="one test more collected"),
    pytest.param(a_report(tests=the_tests(failed=1, passed=31)), NOT_GREEN, id="one test failed"),
    pytest.param(a_report(tests=the_tests(failed=1)), NOT_GREEN, id="one test failed and all passed"),
    pytest.param(a_report(tests=the_tests(skipped=1)), NOT_GREEN, id="one test skipped and all passed"),
    pytest.param(a_report(tests=the_tests(expected=0, collected=0, passed=0)), NOT_GREEN, id="no tests expected"),
    # Numbers that do not add up are not the numbers of a run that passed.
    pytest.param(a_report(tests=the_tests(passed=31)), NOT_GREEN, id="one test fewer passed"),
    pytest.param(a_report(tests=the_tests(passed=33)), NOT_GREEN, id="one test more passed"),
    pytest.param(a_report(tests=the_tests(passed=0)), NOT_GREEN, id="no test passed"),
    pytest.param(a_report(tests=None), NOT_GREEN, id="no numbers of the tests"),
    pytest.param(a_report(tests={}), NOT_GREEN, id="empty numbers of the tests"),
    # The commit that ran has to be a full id, and the run a night.
    pytest.param(a_report(commit=HEAD[:39]), NO_COMMIT, id="commit: 39 characters"),
    pytest.param(a_report(commit=HEAD + "1"), NO_COMMIT, id="commit: 41 characters"),
    pytest.param(a_report(commit="A" * 40), NO_COMMIT, id="commit: capitals"),
    pytest.param(a_report(commit=""), NO_COMMIT, id="commit: empty"),
    pytest.param(a_report(commit=None), NO_COMMIT, id="commit: none"),
    pytest.param(a_report(mode="another"), NO_COMMIT, id="mode: another"),
    pytest.param(a_report(mode=None), NO_COMMIT, id="mode: none"),
])
def test_a_run_that_did_not_take_place_or_whose_report_does_not_hold_gets_no_status(report, why):
    assert nightly.status_of(report) == (None, why)


@pytest.mark.parametrize("report, state, said", [
    pytest.param(a_report(), "success", f"passed; started {A_START}; 32 of 32 tests passed", id="passed"),
    pytest.param(a_report(result="failed: 3 test(s) failed; 1 test(s) were skipped (1: no model)", tests=the_tests(passed=28, failed=3, skipped=1)),
                 "failure", f"failed; started {A_START}; tests: 28 passed, 3 failed, 1 skipped of 32", id="tests failed"),
    pytest.param(a_report(result="failed: 27 tests were collected, and there are 32", tests=the_tests(collected=27, passed=27)),
                 "failure", f"failed; started {A_START}; tests: 27 passed, 0 failed, 0 skipped of 32", id="too few tests"),
    pytest.param(a_report(result="failed: the tests left no result (status 2): x", tests=None, step="the tests that need a real model"),
                 "failure", f"failed; started {A_START}; ended in the step: the tests that need a real model", id="the tests not run"),
    # The model server was not healthy in its time.
    pytest.param(a_report(result="failed: the start of the stack: status 1: x", tests=None, step="start the stack"),
                 "failure", f"failed; started {A_START}; ended in the step: start the stack", id="ended in a step"),
    pytest.param(a_report(result="failed: x", tests=None, step="/home/someone/a step that is not on the list"),
                 "failure", f"failed; started {A_START}; ended in the step: not named", id="ended in a step that is not on the list"),
    # The numbers are those of a run that passed, so the status says in fixed words what failed.
    pytest.param(a_report(result="failed: the stack was not stopped (status 1: x); before that: passed", stack_stopped="no: status 1: x"),
                 "failure", f"failed; started {A_START}; 32 of 32 tests passed; the stack was not stopped", id="the stack not stopped"),
    pytest.param(a_report(result="failed: the time limit of 60 minutes was reached, in the step: the tests that need a real model",
                          step="the tests that need a real model"),
                 "failure", f"failed; started {A_START}; 32 of 32 tests passed; see the report on the server", id="the time limit"),
])
def test_the_status_of_a_run_is_green_for_passed_red_for_failed_and_says_its_numbers(report, state, said):
    status, why = nightly.status_of(report)
    assert why == ""
    assert status == {"context": nightly.STATUS, "sha": report["commit"], "state": state, "description": said}


def test_the_name_is_fixed_and_starts_with_server():
    assert nightly.STATUS == "server/nightly"


def test_every_status_has_four_fixed_parts_and_a_text_of_fixed_words_and_numbers_that_fits_the_limit_of_github():
    # What a tool, a test or the model could have written into a report.
    not_fixed = "/home/someone/atlas-nightly host-1.example.invalid FAILED tests/test_x.py::test_y <b>hello</b> `@someone` #12 https://example.invalid/x"
    # Reports of each shape that gets a status, with the largest numbers and with text that is not fixed words.
    reports = []
    numbers = [the_tests(), the_tests(passed=999, failed=999, skipped=999, expected=999, collected=999), None]
    for result, tests, stopped in itertools.product(["passed", f"failed: {not_fixed}"], numbers, ["yes", f"no: {not_fixed}"]):
        reports.append(a_report(result=result, tests=tests, stack_stopped=stopped))
    for step in [*nightly.STEPS, not_fixed]:
        reports.append(a_report(result=f"failed: {not_fixed}", tests=None, step=step))
    made, refused = [], []
    for report in reports:
        status, why = nightly.status_of(report)
        if status:
            made.append((report, status))
        else:
            refused.append(why)
    # Only the 4 reports that say passed with the numbers of a run that did not pass get no status.
    assert len(made) == len(reports) - 4
    assert refused == [NOT_GREEN] * 4
    for report, status in made:
        # No link, and no part that the report could fill: the commit is a full id, and the state follows the result.
        assert set(status) == {"context", "sha", "state", "description"}
        assert status["sha"] == report["commit"]
        assert re.fullmatch(r"[0-9a-f]{40}", status["sha"])
        assert status["state"] == ("success" if report["result"] == "passed" else "failure")
        text = status["description"]
        assert re.fullmatch(r"(passed|failed); started \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ(; [a-z0-9][a-z0-9 ,:']*)+", text), text
        assert len(text) <= 140, text
        assert f"started {A_START}; " in text
        for word in not_fixed.split():
            assert word not in text, text
    assert max(len(status["description"]) for _report, status in made) > 90, "the longest text is not among the reports of this test any more"


def test_a_status_names_a_step_only_from_a_list_and_the_list_holds_the_steps_of_the_script():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    named = {node.args[1].value for node in ast.walk(tree) if isinstance(node, ast.Call) and ast.unparse(node.func) == "now_in"}
    assert len(named) >= 9
    assert named | {"start"} == set(nightly.STEPS)
    assert len(set(nightly.STEPS)) == len(nightly.STEPS)
    for step in nightly.STEPS:
        assert re.fullmatch(r"[a-z][a-z' ]+", step), step


# --- the one address ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("path", [
    pytest.param(f"/repos/inferstep/ATLAS/statuses/{HEAD}/../../../other", id="out of a status"),
    pytest.param("/repos/inferstep/ATLAS/statuses/../installation", id="a status of no commit"),
    pytest.param(f"/repos/another/ATLAS/statuses/{HEAD}", id="another repository"),
    pytest.param(f"/repos/inferstep/ATLAS/statuses/{HEAD}?ref=x", id="one more question"),
    pytest.param(f"/repos/inferstep/ATLAS/statuses/{'A' * 40}", id="a commit in capitals"),
    # The questions of a smoke run: no look asks them now.
    pytest.param(f"/repos/inferstep/ATLAS/commits/{HEAD}/statuses?per_page=100", id="the statuses of a commit"),
    pytest.param(f"/repos/inferstep/ATLAS/commits/{HEAD}/pulls?per_page=100", id="the pull requests of a commit"),
    pytest.param("/app/installations/12/access_tokens/..", id="out of a token"),
    pytest.param("/app/installations/x/access_tokens", id="an installation that is no number"),
    pytest.param("//another.example/repos/inferstep/ATLAS/installation", id="another machine"),
    pytest.param("", id="no path"),
])
def test_a_call_whose_path_is_not_one_that_the_script_makes_is_not_made(path, monkeypatch):
    # A value from a file, an argument or an answer of GitHub goes into the path of a call. Whatever it holds, the
    # call goes to one of the script's own paths or it is not made.
    made = []
    monkeypatch.setattr(statuses.urllib.request, "build_opener", lambda *handlers: made.append(handlers))
    with pytest.raises(statuses.NotSent, match="its path is not one that this script makes"):
        statuses.github("GET", path)
    assert made == []


@pytest.mark.parametrize("path", [
    pytest.param("/repos/inferstep/ATLAS/installation", id="the installation"),
    pytest.param("/app/installations/169647834/access_tokens", id="a token"),
    pytest.param(f"/repos/inferstep/ATLAS/statuses/{HEAD}", id="a status"),
])
def test_each_path_that_the_script_makes_is_one_that_it_takes(path):
    assert statuses.PATHS.fullmatch(path)


def test_the_script_has_one_address_of_github_and_no_way_to_give_it_another():
    # The script, and the modules beside it that send the statuses and check the clients, taken together.
    script = SCRIPT.read_text(encoding="utf-8")
    sources = [script, *(SCRIPT.with_name(name).read_text(encoding="utf-8") for name in ("nightly_statuses.py", "nightly_clients.py"))]
    nodes = [node for text in sources for node in ast.walk(ast.parse(text))]
    texts = [node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    assert [text for text in texts if "api.github" in text] == ["https://api.github.com"]
    assert statuses.GITHUB_API == "https://api.github.com"
    # Each call is made in one place, from that one name, and the name gets its value once.
    (request,) = [node for node in nodes if isinstance(node, ast.Call) and ast.unparse(node.func) == "urllib.request.Request"]
    assert ast.unparse(request.args[0]) == "f'{GITHUB_API}{path}'"
    assert len([node for node in nodes if isinstance(node, ast.Name) and node.id == "GITHUB_API" and isinstance(node.ctx, ast.Store)]) == 1
    assert not [text for text in sources if "urlopen" in text]
    # The environment is read by name in one place only: what a run gives to the copy that it starts in its place.
    assert re.findall(r"os\.environ\.\w+|os\.environ\[|getenv", "".join(sources)) == ["os.environ.pop"]
    assert "os.environ.pop(STARTED_AGAIN" in script


@pytest.fixture
def server(tmp_path, monkeypatch):
    """A server in the process of the test, and GitHub: the stand-ins are on the path, and the one address is the
    stand-in's. Gives the folder of the run and the stand-in of GitHub."""
    with a_stand_in_for_github() as github:
        night = Night(tmp_path)
        monkeypatch.setenv("PATH", str(tmp_path / "bin"))
        monkeypatch.setattr(statuses, "GITHUB_API", f"http://127.0.0.1:{github.port}")
        yield night, github


def settings(night, *more):
    """The settings of a look on a server that has the key."""
    return nightly.parse(["--dir", str(night.dir), "--queue", str(night.lock.parent), "--tick", *night.with_the_key(), *night.room(), *more])


def to_send(commit=HEAD, **changes):
    return {"context": "server/nightly", "sha": commit, "state": "success", "description": NIGHT.format(started=A_START), **changes}


def now():
    return dt.datetime.now(UTC)


@pytest.mark.parametrize("moved", [f"GET {REPO}/installation", "POST /app/installations", f"POST {REPO}/statuses"],
                         ids=["the installation", "the token", "the status"])
def test_an_answer_that_points_to_another_place_is_not_followed(server, moved):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
    github.plan["moved"] = moved
    assert statuses.send_waiting(args, now()) == "not sent: GitHub answered 302; waits: 1"
    assert github.seen[-1]["call"].startswith(moved)
    assert [call["call"] for call in github.seen if "elsewhere" in call["call"]] == []
    assert night.waits() == [to_send()]


# --- the key ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("mode, used", [
    *[pytest.param(mode, True, id=f"{mode:o}") for mode in (0o600, 0o400, 0o700)],
    *[pytest.param(mode, False, id=f"{mode:o}") for mode in (0o640, 0o604, 0o620, 0o602, 0o610, 0o601, 0o644, 0o666)],
])
def test_only_a_key_file_that_nobody_but_its_owner_can_reach_is_used(tmp_path, mode, used):
    night = Night(tmp_path)
    night.key.chmod(mode)
    assert statuses.key_fault(settings(night)) == ("" if used else OPEN)


def test_a_key_file_that_is_open_to_the_group_is_not_used_and_the_run_goes_on(tmp_path):
    with a_stand_in_for_github() as github:
        night = Night(tmp_path, github=github.port)
        night.key.chmod(0o640)
        night.run(*night.with_the_key())
        assert github.seen == []
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    assert night.report["sent"] == f"not sent: {OPEN}; waits: 1"
    assert "sign" not in night.did()
    assert night.asked() == []
    assert night.waits() == [night.report["status"]]
    assert str(night.key) not in night.done.stdout + night.done.stderr + json.dumps(night.report)


def test_a_key_that_lies_in_the_folder_of_the_run_is_not_used(tmp_path):
    night = Night(tmp_path)
    inside = "the key is not used: its file lies in the folder of the run, which the containers of the stack can read. Fix: move it out of that folder"
    (night.dir / "secrets").mkdir()
    for place in (night.dir / "status-app.pem", night.dir / "secrets" / "status-app.pem"):
        place.write_text(KEY)
        place.chmod(0o600)
        assert statuses.key_fault(settings(night, "--status-key", str(place))) == inside
    # A name outside the folder that leads into it is the same file.
    (tmp_path / "a name outside").symlink_to(night.dir / "status-app.pem")
    assert statuses.key_fault(settings(night, "--status-key", str(tmp_path / "a name outside"))) == inside
    assert statuses.key_fault(settings(night)) == ""


def test_a_key_that_is_not_there_or_is_no_file_of_the_runs_user_is_not_used(tmp_path, monkeypatch):
    night = Night(tmp_path)
    assert statuses.key_fault(settings(night, "--status-key", str(tmp_path / "not there.pem"))) == "no key: the file that --status-key names is not there"
    assert statuses.key_fault(settings(night, "--status-key", str(night.key.parent))) == "the key is not used: it is not a file of the user of this run"
    assert statuses.key_fault(settings(night, "--status-app", "")) == NO_KEY
    assert statuses.key_fault(nightly.parse(["--dir", str(night.dir), "--status-app", APP])) == NO_KEY
    assert statuses.key_fault(settings(night)) == ""
    monkeypatch.setattr(nightly.os, "getuid", lambda: night.key.stat().st_uid + 1)
    assert statuses.key_fault(settings(night)) == "the key is not used: it is not a file of the user of this run"


@pytest.mark.parametrize("plan, openssl_is_gone, said", [
    pytest.param({"fail": ["openssl dgst"]}, False, "not sent: openssl could not sign with the key (status 1); waits: 1", id="openssl fails"),
    pytest.param({}, True, "not sent: openssl could not be started, or did not end; waits: 1", id="openssl is not there"),
])
def test_when_openssl_cannot_sign_the_status_waits_and_nothing_that_it_printed_is_kept(tmp_path, plan, openssl_is_gone, said):
    with a_stand_in_for_github() as github:
        night = Night(tmp_path, github=github.port, **plan)
        if openssl_is_gone:
            (tmp_path / "bin" / "openssl").unlink()
        night.run(*night.with_the_key())
        assert github.seen == []
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    assert night.report["sent"] == said
    assert "a planted failure" not in json.dumps(night.report) + night.done.stdout
    assert len(night.waits()) == 1


# --- when a status cannot go out ----------------------------------------------------------------------------------

@pytest.mark.parametrize("more, nothing_due", [([], 0), (["--look"], 3)], ids=["a look", "a look that starts nothing"])
def test_a_status_that_could_not_go_out_waits_and_the_next_look_sends_it_once(tmp_path, more, nothing_due):
    night = Night(tmp_path)
    night.run(*night.with_the_key())
    # No stand-in was at GitHub's address: the run is as it is with GitHub off.
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    assert night.report["sent"] == "not sent: GitHub could not be reached; waits: 1"
    assert night.asked() == [("GET", f"https://api.github.com{REPO}/installation")]
    (waiting,) = night.waits()
    assert waiting == night.report["status"]
    with a_stand_in_for_github() as github:
        look(night.github_at(github.port), *more)
        assert night.done.returncode == nothing_due
        assert night.done.stdout.splitlines() == ["tick: statuses: sent: 1", "tick: nothing is due"]
        assert [call["call"] for call in github.seen] == three_calls(HEAD)
        assert github.seen[2]["body"] == {key: waiting[key] for key in ("state", "context", "description")}
        look(night, *more)
        assert night.done.stdout.splitlines() == ["tick: statuses: nothing waits", "tick: nothing is due"]
        assert len(github.seen) == 3
    assert night.waits() == []
    assert night.waits("sent") == [waiting]
    # A look with nothing to run leaves no report.
    assert len(list(night.dir.glob("reports/*"))) == 1


@pytest.mark.parametrize("answers, status, calls", [
    pytest.param({"refuse": {f"GET {REPO}/installation": 401}}, 401, 1, id="the key is refused"),
    pytest.param({"refuse": {"POST /app/installations": 403}}, 403, 2, id="no token: 403"),
    pytest.param({"refuse": {"POST /app/installations": 404}}, 404, 2, id="no token: 404"),
    pytest.param({"refuse": {f"POST {REPO}/statuses": 422}}, 422, 3, id="the status is refused: 422"),
    pytest.param({"refuse": {f"POST {REPO}/statuses": 500}}, 500, 3, id="the status is refused: 500"),
    # A started run follows no answer to another place either.
    pytest.param({"moved": f"POST {REPO}/statuses"}, 302, 3, id="the status is moved to another place"),
])
def test_when_github_refuses_the_key_or_the_status_the_run_keeps_its_result_and_the_status_waits(tmp_path, answers, status, calls):
    night, seen = with_the_key(tmp_path, **answers)
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    assert night.done.stdout.splitlines()[0] == "nightly run: passed"
    assert night.report["sent"] == f"not sent: GitHub answered {status}; waits: 1"
    assert night.waits() == [night.report["status"]]
    # The send ends at the call that GitHub did not take, and no address but GitHub's own is asked.
    assert [call["call"] for call in seen] == three_calls(HEAD)[:calls]
    assert [address for _method, address in night.asked() if not address.startswith("https://api.github.com/")] == []


def test_a_failed_night_has_the_same_exit_status_with_github_off(tmp_path):
    night = Night(tmp_path, tests={"tests": EXPECTED, "failures": 1})
    night.run(*night.with_the_key())
    assert night.done.returncode == 1
    assert night.report["result"] == "failed: 1 test(s) failed"
    assert night.report["sent"] == "not sent: GitHub could not be reached; waits: 1"
    assert night.waits()[0]["state"] == "failure"


def test_a_fault_of_the_sending_step_itself_does_not_stop_the_report_or_change_the_result(tmp_path):
    night = Night(tmp_path)
    (night.dir / "to-send").write_text("a file where the folder of the waiting statuses would be\n")
    night.run(*night.with_the_key())
    assert night.done.returncode == 0, night.done.stdout + night.done.stderr
    assert night.report["result"] == "passed"
    assert night.report["status"]["state"] == "success"
    assert night.report["sent"] == "not sent: an error of the sending step itself (FileExistsError)"


def test_a_fault_of_the_sending_step_does_not_stop_a_look_of_the_timer(tmp_path):
    night = Night(tmp_path)
    # The folder as the run makes it: only its user may write into it, whatever the umask of the machine.
    (night.dir / "to-send").mkdir(mode=0o700)
    (night.dir / "to-send" / "20261008T080003Z-server-nightly.json").write_text("a file that this script did not write")
    (night.dir / "not-sent").write_text("a file where the folder of the statuses that are set aside would be\n")
    look(night)
    assert night.done.returncode == 0, night.done.stdout + night.done.stderr
    assert night.done.stdout.splitlines() == ["tick: statuses: not sent: an error of the sending step itself (FileExistsError)",
                                              "tick: nothing is due"]


OPEN_FOLDER = ("not sent: the folder of the waiting statuses is not a folder that only the user of this run can write. "
               "Fix: look at what lies in it; then chmod go-w on that folder; the status of a run is then in its report only")


@pytest.mark.parametrize("mode", [pytest.param(mode, id=f"{mode:o}") for mode in (0o775, 0o757, 0o777, 0o722)])
def test_nothing_is_sent_from_a_waiting_folder_that_others_can_write_into(server, mode):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
    (night.dir / "to-send").chmod(mode)
    assert statuses.send_waiting(args, now()) == OPEN_FOLDER
    assert github.seen == []
    # Nothing of such a folder is moved either.
    assert night.waits() == [to_send()]
    assert not (night.dir / "sent").exists()
    assert not (night.dir / "not-sent").exists()
    (night.dir / "to-send").chmod(0o700)
    assert statuses.send_waiting(args, now()) == "sent: 1"


def test_a_waiting_folder_that_is_a_name_for_another_folder_is_not_used(server, tmp_path):
    night, github = server
    args = settings(night)
    (tmp_path / "elsewhere").mkdir(mode=0o700)
    (tmp_path / "elsewhere" / "20261008T080003Z-server-nightly.json").write_text(json.dumps(to_send()))
    (night.dir / "to-send").symlink_to(tmp_path / "elsewhere")
    assert statuses.send_waiting(args, now()) == OPEN_FOLDER
    assert github.seen == []
    # And the status of a run is not written into it.
    statuses.keep_for_sending(args, to_send("2" * 40), "20261009T080003Z")
    assert len(list((tmp_path / "elsewhere").iterdir())) == 1


def test_a_waiting_file_that_is_not_the_runs_own_is_set_aside_and_not_sent(server, tmp_path):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send("0" * 40), "20261008T080003Z")
    statuses.keep_for_sending(args, to_send("1" * 40), "20261009T080003Z")
    (night.dir / "to-send" / "20261008T080003Z-server-nightly.json").chmod(0o666)
    # A name in the folder that leads to a file elsewhere.
    (tmp_path / "elsewhere.json").write_text(json.dumps(to_send("2" * 40)))
    (night.dir / "to-send" / "20261010T080003Z-server-nightly.json").symlink_to(tmp_path / "elsewhere.json")
    assert statuses.send_waiting(args, now()) == "sent: 1; set aside after 14 days or as not written by this script: 2"
    assert [call["call"] for call in github.seen] == three_calls("1" * 40)


def test_the_folders_of_the_statuses_are_made_for_the_user_of_the_run_alone(server):
    night, github = server
    args = settings(night)
    before = os.umask(0o002)
    try:
        statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
        assert statuses.send_waiting(args, now()) == "sent: 1"
        (night.dir / "to-send" / "x.json").write_text("this is not a status")
        assert statuses.send_waiting(args, now()) == "set aside after 14 days or as not written by this script: 1"
    finally:
        os.umask(before)
    for folder in ("to-send", "sent", "not-sent"):
        assert (night.dir / folder).stat().st_mode & 0o777 == 0o700, folder
    # And the file of a status too: a server that gives the group the right to write a new file changes nothing.
    (kept,) = (night.dir / "sent").iterdir()
    assert kept.stat().st_mode & 0o777 == 0o600


def test_a_run_whose_waiting_folder_others_can_write_into_keeps_its_result_and_says_where_its_status_is(tmp_path):
    with a_stand_in_for_github() as github:
        night = Night(tmp_path, github=github.port)
        (night.dir / "to-send").mkdir(mode=0o777)
        (night.dir / "to-send").chmod(0o777)
        night.run(*night.with_the_key())
        assert github.seen == []
    assert night.done.returncode == 0
    assert night.report["result"] == "passed"
    assert night.report["status"]["state"] == "success"
    assert night.report["sent"] == OPEN_FOLDER
    assert night.waits() == []


def test_when_github_refuses_one_status_the_others_are_not_tried_in_that_look_and_go_out_later_oldest_first(server):
    night, github = server
    args = settings(night)
    for n in range(3):
        statuses.keep_for_sending(args, to_send(str(n) * 40), f"2026100{n + 1}T080003Z")
    github.plan["refuse"] = {"/statuses/": 500}
    assert statuses.send_waiting(args, now()) == "not sent: GitHub answered 500; waits: 3"
    assert [call["call"] for call in github.seen] == three_calls("0" * 40)
    github.plan["refuse"] = {}
    github.seen.clear()
    assert statuses.send_waiting(args, now()) == "sent: 3"
    # A token of its own for each send.
    assert [call["call"] for call in github.seen] == three_calls("0" * 40) + three_calls("1" * 40) + three_calls("2" * 40)
    assert statuses.send_waiting(args, now()) == "nothing waits"
    assert len(github.seen) == 9
    assert [status["sha"][0] for status in night.waits("sent")] == ["0", "1", "2"]


def test_a_status_that_has_waited_for_fourteen_days_is_set_aside_and_tried_no_more(server):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
    github.plan["refuse"] = {"/installation": 401}
    assert statuses.send_waiting(args, now() + dt.timedelta(days=13, hours=23)) == "not sent: GitHub answered 401; waits: 1"
    assert statuses.send_waiting(args, now() + dt.timedelta(days=14, hours=1)) == "set aside after 14 days or as not written by this script: 1"
    assert len(github.seen) == 1
    assert night.waits() == []
    assert night.waits("sent") == []
    assert night.waits("not-sent") == [to_send()]
    assert statuses.send_waiting(args, now()) == "nothing waits"


@pytest.mark.parametrize("held", [
    pytest.param("this is not JSON", id="not JSON"),
    pytest.param("[1, 2]", id="a list"),
    pytest.param("null", id="null"),
    pytest.param(json.dumps(to_send(context="ci/required")), id="the name of a required check"),
    pytest.param(json.dumps(to_send(context="server/other")), id="another name of the server"),
    pytest.param(json.dumps(to_send(state="pending")), id="the state pending"),
    pytest.param(json.dumps(to_send(state="error")), id="the state error"),
    pytest.param(json.dumps(to_send("../../issues/1")), id="a path for the commit"),
    pytest.param(json.dumps(to_send(HEAD[:39])), id="a short commit"),
    pytest.param(json.dumps(to_send("A" * 40)), id="a commit in capitals"),
    pytest.param(json.dumps(to_send(description="x" * 141)), id="a text that is too long"),
    pytest.param(json.dumps(to_send(description=5)), id="a text that is a number"),
    pytest.param(json.dumps({key: value for key, value in to_send().items() if key != "state"}), id="no state"),
])
def test_a_waiting_file_that_this_script_did_not_write_is_set_aside_and_never_sent(server, held):
    night, github = server
    args = settings(night)
    # The folder as the run makes it: only its user may write into it, whatever the umask of the machine.
    (night.dir / "to-send").mkdir(mode=0o700)
    (night.dir / "to-send" / "20261008T080003Z-server-nightly.json").write_text(held)
    assert statuses.send_waiting(args, now()) == "set aside after 14 days or as not written by this script: 1"
    assert github.seen == []
    assert list((night.dir / "to-send").iterdir()) == []
    assert [path.read_text() for path in (night.dir / "not-sent").iterdir()] == [held]


def test_only_the_name_the_state_and_the_text_of_a_waiting_status_are_sent(server):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(target_url="https://example.invalid/a-page", more="x"), "20261008T080003Z")
    assert statuses.send_waiting(args, now()) == "sent: 1"
    assert github.seen[2]["call"] == f"POST {REPO}/statuses/{HEAD}"
    assert github.seen[2]["body"] == {"state": "success", "context": "server/nightly", "description": NIGHT.format(started=A_START)}


@pytest.mark.parametrize("answers", [
    pytest.param({"installation": {"id": "seventy-seven"}}, id="an installation id that is a text"),
    pytest.param({"installation": [INSTALLATION]}, id="an installation that is a list"),
    pytest.param({"installation": {}}, id="an installation with no id"), pytest.param({"installation": None}, id="no installation"),
    pytest.param({"made": {}}, id="no token"), pytest.param({"made": {"token": 5}}, id="a token that is a number"),
    pytest.param({"made": {"token": ""}}, id="an empty token"), pytest.param({"made": [TOKEN]}, id="a token in a list"),
])
def test_an_answer_of_another_shape_makes_no_token_and_the_status_waits(server, answers):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
    github.plan.update(answers)
    assert statuses.send_waiting(args, now()) == "not sent: GitHub gave an answer of another shape; waits: 1"
    assert [call["call"] for call in github.seen if "/statuses/" in call["call"]] == []


@pytest.mark.parametrize("written", [[], "a text", None, {"creator": None}, {"creator": {"id": "424242"}}, {"creator": {"id": WRITER}}],
                         ids=["a list", "a text", "null", "no creator", "a creator id that is a text", "the writer of the settings"])
def test_a_status_that_github_took_is_sent_whatever_the_answer_looks_like(server, written):
    night, github = server
    args = settings(night)
    statuses.keep_for_sending(args, to_send(), "20261008T080003Z")
    github.plan["written"] = written
    assert statuses.send_waiting(args, now()) == "sent: 1"
    assert statuses.send_waiting(args, now()) == "nothing waits"


@pytest.mark.parametrize("given, names", [(["--status-writer", "555"], "555"), (["--status-writer", "0"], "none")],
                         ids=["another writer", "no writer"])
def test_a_send_says_which_account_wrote_the_status_when_the_settings_name_another(server, given, names):
    night, github = server
    statuses.keep_for_sending(settings(night), to_send(), "20261008T080003Z")
    assert statuses.send_waiting(settings(night, *given), now()) == (
        f"sent: 1; the statuses of this key are written by the account {WRITER}, and --status-writer names {names}. "
        f"Fix: give --status-writer {WRITER}")


# --- what a look of the timer finds due ---------------------------------------------------------------------------

def planned(night, **more):
    """Give the stand-ins of this folder more of a plan."""
    (night.root / "plan.json").write_text(json.dumps({**night.plan, **more}))


def left(night, started, **said):
    """A report that an earlier run of the folder left."""
    folder = night.dir / "reports" / started.replace("-", "").replace(":", "")
    folder.mkdir(parents=True)
    (folder / "report.json").write_text(json.dumps({"started": started, **said}))


def at(hour, minute=10, day=8):
    return dt.datetime(2026, 10, day, hour, minute, tzinfo=UTC)


def test_in_its_hour_the_night_is_due_and_only_once_a_day(server):
    night, _github = server
    args = settings(night)
    assert nightly.what_is_due(args, at(8, 0)) == ("night", "the night is due")
    assert nightly.what_is_due(args, at(8, 59))[0] == "night"
    for hour in (0, 7, 9, 20):
        assert nightly.what_is_due(args, at(hour)) == (None, "nothing is due")
    # A night of the day before and a smoke run of today, of the time when the server made smoke runs, change nothing.
    left(night, "2026-10-07T08:00:03Z", mode="night", result="passed")
    left(night, "2026-10-08T03:00:03Z", mode="one commit", commit=OTHER, result="passed")
    assert nightly.what_is_due(args, at(8))[0] == "night"
    # A night that was started today is the night of today, also when it did not take place.
    left(night, "2026-10-08T08:00:03Z", mode="night", result="not run: the card was in use")
    assert nightly.what_is_due(args, at(8, 30)) == (None, "nothing is due")
    assert nightly.what_is_due(args, at(8, day=9))[0] == "night"
    assert nightly.what_is_due(settings(night, "--night-hour", "23"), at(23, 59, day=9))[0] == "night"
    assert nightly.what_is_due(settings(night, "--night-hour", "23"), at(8, day=9))[0] is None


def test_a_night_whose_lock_stayed_held_through_its_wait_is_started_again_by_a_later_look_of_its_hour(server):
    night, _github = server
    args = settings(night)
    # The look of 08:00 started the night. A run that does not yield held the lock through the night's wait,
    # and ends at 08:30.
    left(night, "2026-10-08T08:00:03Z", mode="night", held_by="a run that does not yield",
         result="not run: the card was in use (held by a run that does not yield)")
    assert nightly.what_is_due(args, at(8, 30)) == ("night", "the night is due")
    # The night that ran then is the night of the day.
    left(night, "2026-10-08T08:30:03Z", mode="night", result="passed")
    assert nightly.what_is_due(args, at(8, 45)) == (None, "nothing is due")


def test_a_look_that_starts_nothing_without_tick_is_refused_with_what_to_give_and_nothing_is_called(tmp_path):
    night = Night(tmp_path).run("--look")
    assert night.done.returncode == 2
    assert "--look is a look of the timer that starts nothing: give it with --tick" in night.done.stderr
    assert night.calls() == []
    assert night.asked() == []


# --- a pause of the night -----------------------------------------------------------------------------------------

def test_a_pause_stops_the_night_until_its_end_and_the_same_file_stops_nothing_from_then_on(server):
    night, _github = server
    args = settings(night)
    (night.dir / "pause-until").write_text("2026-10-08T08:30:00Z\n")
    paused = (None, "the night is paused until 2026-10-08T08:30:00Z")
    assert nightly.what_is_due(args, at(8, day=7)) == paused
    # Also outside the hour of the night, so that a person can check a pause directly after it is set.
    assert nightly.what_is_due(args, at(20, day=7)) == paused
    assert nightly.what_is_due(args, at(8, 29)) == paused
    # The end lies inside the hour of the night: a later look of that hour starts the night, and so do the days after.
    assert nightly.what_is_due(args, at(8, 30)) == ("night", "the night is due")
    assert nightly.what_is_due(args, at(8, 45)) == ("night", "the night is due")
    assert nightly.what_is_due(args, at(9)) == (None, "nothing is due")
    assert nightly.what_is_due(args, at(8, day=9)) == ("night", "the night is due")


@pytest.mark.parametrize("text, reason", [
    ("", "it does not hold one UTC time in the form YYYY-MM-DDTHH:MM:SSZ"),
    ("2026-10-09 08:00", "it does not hold one UTC time in the form YYYY-MM-DDTHH:MM:SSZ"),
    ("2026-10-09T08:00:00Z\n2026-10-10T08:00:00Z\n", "it does not hold one UTC time in the form YYYY-MM-DDTHH:MM:SSZ"),
    ("2026-10-12T08:10:01Z", "its time is more than 4 days ahead")],
    ids=["an empty file", "another form", "two times", "one second more than 4 days"])
def test_a_pause_file_that_cannot_be_used_is_no_pause_and_the_look_says_why(server, capsys, text, reason):
    night, _github = server
    (night.dir / "pause-until").write_text(text)
    assert nightly.what_is_due(settings(night), at(8, 10)) == ("night", "the night is due")
    assert capsys.readouterr().out == f"tick: pause-until is not used: {reason}\n"


def test_a_pause_file_that_cannot_be_read_is_no_pause_and_the_look_says_why(server, capsys):
    night, _github = server
    (night.dir / "pause-until").mkdir()
    assert nightly.what_is_due(settings(night), at(8, 10)) == ("night", "the night is due")
    assert capsys.readouterr().out == "tick: pause-until is not used: it cannot be read (Is a directory)\n"


def test_a_look_in_a_pause_sends_what_waits_and_leaves_no_report_and_no_status_of_the_night(server, monkeypatch, capsys):
    night, github = server
    # Exactly 4 days ahead is still a pause.
    (night.dir / "pause-until").write_text("2026-10-12T08:15:00Z")
    statuses.keep_for_sending(settings(night), to_send(), "20261007T080003Z")
    monkeypatch.setattr(nightly, "start_time", lambda: (at(8, 15), True, None))
    argv = night.command("--tick", "--look", *night.with_the_key())[2:]
    assert nightly.main(argv) == 3
    assert capsys.readouterr().out.splitlines() == ["tick: statuses: sent: 1", "tick: the night is paused until 2026-10-12T08:15:00Z"]
    # The one status that went out is the one that waited from the night before.
    assert [call["call"] for call in github.seen] == three_calls(HEAD)
    assert not (night.dir / "reports").exists()


# --- a look that runs the night -----------------------------------------------------------------------------------

def test_a_look_in_the_hour_of_the_night_runs_the_night_once_and_sends_its_status(server, monkeypatch, capsys):
    night, github = server
    argv = night.command("--tick", *night.with_the_key())[2:]
    monkeypatch.setattr(nightly, "start_time", lambda: (at(8, 15), True, None))
    assert nightly.main(argv) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:3] == ["tick: statuses: nothing waits", "tick: the night is due", "nightly run: passed"]
    assert out[-1] == "GitHub: sent: 1"
    report = night.report
    assert report["mode"] == "night"
    assert report["result"] == "passed"
    assert report["started"] == "2026-10-08T08:15:00Z"
    assert [call["call"] for call in github.seen] == three_calls(HEAD)
    assert github.seen[2]["body"]["description"] == NIGHT.format(started="2026-10-08T08:15:00Z")
    # The next look of that hour starts no second night, and leaves no report.
    monkeypatch.setattr(nightly, "start_time", lambda: (at(8, 30), True, None))
    assert nightly.main(argv) == 0
    assert capsys.readouterr().out.splitlines() == ["tick: statuses: nothing waits", "tick: nothing is due"]
    assert len(list(night.dir.glob("reports/*"))) == 1
    assert len(github.seen) == 3


# --- a look that starts nothing -----------------------------------------------------------------------------------

def test_a_look_that_starts_nothing_says_the_night_is_due_while_the_card_is_in_use(server):
    night, _github = server
    # A process computes on the card, as the usual stack of the server does, and a run of another kind holds the lock.
    # The night is due all the same: its run asks the holder to give way.
    planned(night, card=["4242, 9000"])
    with open(night.lock, "a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert nightly.what_is_due(settings(night, "--look"), EIGHT) == ("night", "the night is due")
        assert nightly.what_is_due(settings(night), EIGHT) == ("night", "the night is due")
    # A look does not ask which processes compute on the card: the run does, after it took the lock.
    assert "card" not in night.did()


def test_a_look_that_starts_nothing_gives_its_status_by_the_hour_of_the_night(server, monkeypatch, capsys):
    night, _github = server
    argv = night.command("--tick", "--look", *night.with_the_key())[2:]
    monkeypatch.setattr(nightly, "start_time", lambda: (at(8, 15), True, None))
    assert nightly.main(argv) == 0
    assert capsys.readouterr().out.splitlines() == ["tick: statuses: nothing waits", "tick: the night is due"]
    monkeypatch.setattr(nightly, "start_time", lambda: (at(9, 15), True, None))
    assert nightly.main(argv) == 3
    assert capsys.readouterr().out.splitlines() == ["tick: statuses: nothing waits", "tick: nothing is due"]
    assert not (night.dir / "reports").exists()
    # The look that found the night due asked Docker one thing: whether the run's own images are there.
    assert night.did() == ["image inspect"]


def test_while_another_run_of_the_folder_goes_a_look_that_starts_nothing_finds_nothing_due(tmp_path):
    night = Night(tmp_path)
    with open(night.dir / "run.lock", "a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        look(night, "--look")
        assert night.done.returncode == 3
        look(night)
        assert night.done.returncode == 0
    assert night.done.stdout == "nightly run: another run of this folder is going. This one did nothing.\n"
    assert night.calls() == []
    assert night.asked() == []


# --- held against the repository ----------------------------------------------------------------------------------

def required_checks(page):
    """The names in the page's table of the checks that a pull request needs, and the number in its heading."""
    heading, _, table = page.split("### Required", 1)[1].split("\n### ", 1)[0].partition("\n")
    rows = [line.split("|")[1] for line in table.splitlines() if line.startswith("| `")]
    return re.findall(r"`([^`]+)`", "\n".join(rows)), int(re.search(r"\((\d+)\)", heading).group(1))


def test_no_required_check_has_a_name_that_starts_with_server():
    names, count = required_checks((base.ROOT / "docs" / "project" / "gates.md").read_text(encoding="utf-8"))
    assert len(names) == count, (len(names), count)
    assert count >= 20, (len(names), count)
    of_the_server = [name for name in names if name.lower().startswith("server/")]
    assert not of_the_server, (
        f"the table of required checks in docs/project/gates.md names {of_the_server}. A name that starts with `server/` "
        "is a status of the development server, which is one machine that is not always on: a rule that waits for it stops every "
        "merge while that machine is off. Fix: take the check out of the required checks of the ruleset and out of "
        "that table.")
    for name in (nightly.STATUS, statuses.CLIENTS):
        assert name not in names


@pytest.mark.parametrize("row, found", [("| `server/nightly` | The night |", ["server/nightly"]),
                                        ("| `pr title`, `Server/smoke` | Two |", ["Server/smoke"]),
                                        ("| `the server/nightly check` | Another name |", [])],
                         ids=["a name of the server", "a name of the server in capitals beside another", "server/ inside another name"])
def test_the_reading_of_that_table_finds_a_name_of_the_server_in_a_row(row, found):
    page = "## Checks\n\n### Required (2)\n\n| Check | What it does |\n|---|---|\n| `pr title` | The title |\n" + row + "\n\n### Not required\n"
    names, _count = required_checks(page)
    assert [name for name in names if name.lower().startswith("server/")] == found


def test_the_gates_page_says_what_the_script_does_with_its_own_names_and_numbers():
    page = (base.ROOT / "docs" / "project" / "gates.md").read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")
    result = page.split("### The result on GitHub", 1)[1].split("### The timer", 1)[0]
    timer = page.split("### The timer", 1)[1].split("### The steps on the server", 1)[0]
    for name in (nightly.STATUS, statuses.CLIENTS):
        assert f"`{name}`" in result
    for folder in (statuses.WAITING, statuses.SENT, statuses.GIVEN_UP):
        assert f"`{folder}`" in result
    assert f"After {statuses.KEEP_TRYING_DAYS} days" in result
    assert f"Its status is 0 when\n  a run is due and {nightly.NOTHING_DUE} when none is" in timer
    assert "The folder `to-send` is checked like the key" in result
    assert "every 15 minutes" in timer
    assert f"`~/atlas-nightly/{nightly.PAUSE_FILE}`" in timer
    assert f"more than {nightly.LONGEST_PAUSE_DAYS} days ahead" in timer
    options = set(re.findall(r"add_argument\(\"(--[a-z-]+)\"", script))
    for option in ("--tick", "--look", "--night-hour", "--status-writer"):
        assert option in timer, option
        assert option in options, option
    assert "`--status-key`" in result
    assert "--status-key" in options
    for gone in ("ATLAS_NIGHTLY_TOKEN", "--issue"):
        assert gone not in page
        assert gone not in script
