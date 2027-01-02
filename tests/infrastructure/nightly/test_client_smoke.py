"""The client smoke test reports drift and unexpected key refusals as issues, and only its reporting job writes them.

The real client runs only in .github/workflows/client-smoke.yml. These tests use the reviewed recording as the
captured request, and a local server in place of GitHub.
"""

import http.server
import importlib.util
import json
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "client_smoke.py"
WORKFLOW = ROOT / ".github" / "workflows" / "client-smoke.yml"

_spec = importlib.util.spec_from_file_location("client_smoke", SCRIPT)
smoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smoke)


def recorded_request():
    return json.loads(
        smoke.recording(smoke.pinned_version()).read_text(encoding="utf-8")
    )


def profile():
    return json.loads(smoke.PROFILE.read_text(encoding="utf-8"))


class LocalGitHub(http.server.BaseHTTPRequestHandler):
    """Answers like GitHub's issue list and issue creation, and keeps each request."""

    open_issues = []
    requests = []

    def do_GET(self):
        LocalGitHub.requests.append(("GET", self.path, None))
        self.answer(200, LocalGitHub.open_issues)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        LocalGitHub.requests.append(("POST", self.path, body))
        self.answer(201, {"number": 9001})

    def answer(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_github():
    LocalGitHub.open_issues, LocalGitHub.requests = [], []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), LocalGitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def publish(folder, api):
    return subprocess.run(
        [sys.executable, SCRIPT, "publish", "--from", folder],
        capture_output=True,
        text=True,
        env={
            "GITHUB_API_URL": api,
            "GITHUB_REPOSITORY": "inferstep/ATLAS",
            "GITHUB_TOKEN": "local",
        },
    )


def test_an_unchanged_recording_and_the_matching_profile_give_no_issue():
    assert (
        smoke.drift_issue("2.2.7", profile(), recorded_request(), recorded_request())
        is None
    )


def test_the_system_text_after_its_first_paragraph_is_not_drift():
    captured = recorded_request()
    captured["messages"][0]["content"] += (
        "\n\nHere is some useful information about the environment."
    )
    assert smoke.drift_issue("2.2.7", profile(), recorded_request(), captured) is None


def test_the_current_year_of_a_tool_description_is_not_drift_and_other_text_is():
    recorded, captured = recorded_request(), recorded_request()
    recorded["tools"][0]["function"]["description"] = (
        "Search the web. The current year is 2026."
    )
    captured["tools"][0]["function"]["description"] = (
        "Search the web. The current year is 2027."
    )
    assert smoke.drift_issue("2.2.7", profile(), recorded, captured) is None

    captured["tools"][0]["function"]["description"] = (
        "Search the news. The current year is 2027."
    )
    issue = smoke.drift_issue("2.2.7", profile(), recorded, captured)
    assert "`$.tools[0].function.description`" in issue["body"]


def test_a_tool_renamed_in_a_copy_of_the_profile_sends_one_issue_with_the_version_and_both_names(
    tmp_path, local_github
):
    renamed = profile()
    renamed["tools"]["bash"] = renamed["tools"].pop("shell")
    issue = smoke.drift_issue("2.5.1", renamed, recorded_request(), recorded_request())
    (tmp_path / "client-smoke-newest").mkdir()
    (tmp_path / "client-smoke-newest" / "issues.json").write_text(json.dumps([issue]))

    published = publish(tmp_path, local_github)

    assert published.returncode == 0, published.stderr
    posts = [request for request in LocalGitHub.requests if request[0] == "POST"]
    assert len(posts) == 1
    path, body = posts[0][1], posts[0][2]
    assert path == "/repos/inferstep/ATLAS/issues"
    assert "2.5.1" in body["title"]
    assert (
        "expects: `bash`, `edit`, `execute`, `experimental_image_generate`, `glob`, "
        "`grep`, `question`, `read`, `skill`, `subagent`, `webfetch`, `websearch`, `write`"
        in body["body"]
    )
    assert (
        "request has: `edit`, `execute`, `experimental_image_generate`, `glob`, "
        "`grep`, `question`, `read`, `shell`, `skill`, `subagent`, `webfetch`, "
        "`websearch`, `write`"
        in body["body"]
    )
    assert "Fields that differ" not in body["body"]


def test_an_open_issue_with_the_same_title_is_not_opened_again(
    tmp_path, local_github, monkeypatch
):
    issue = {
        "title": "Client smoke: the request of OpenCode 2.5.1 differs from the recording",
        "body": "text",
    }
    (tmp_path / "client-smoke-newest").mkdir()
    (tmp_path / "client-smoke-newest" / "issues.json").write_text(json.dumps([issue]))
    monkeypatch.setattr(
        LocalGitHub, "open_issues", [{"number": 9000, "title": issue["title"]}]
    )

    published = publish(tmp_path, local_github)

    assert published.returncode == 0, published.stderr
    assert [request[0] for request in LocalGitHub.requests] == ["GET"]


def test_publish_sends_only_the_title_and_the_body_of_at_most_five_entries(
    tmp_path, local_github
):
    entries = [
        {"title": f"Client smoke: issue {n}", "body": "text"} for n in range(1, 7)
    ]
    entries[0]["labels"] = ["release"]
    (tmp_path / "client-smoke-newest").mkdir()
    (tmp_path / "client-smoke-newest" / "issues.json").write_text(json.dumps(entries))

    published = publish(tmp_path, local_github)

    assert published.returncode == 0, published.stderr
    posts = [request[2] for request in LocalGitHub.requests if request[0] == "POST"]
    assert [post["title"] for post in posts] == [
        f"Client smoke: issue {n}" for n in range(1, 6)
    ]
    assert all(set(post) == {"title", "body"} for post in posts)
    assert "skipped entry 6" in published.stdout


def test_an_issues_file_outside_the_two_artifact_folders_opens_no_issue(
    tmp_path, local_github
):
    issue = {
        "title": "Client smoke: an issue that the run jobs did not write",
        "body": "text",
    }
    (tmp_path / "client-smoke-newest" / "extra").mkdir(parents=True)
    (tmp_path / "client-smoke-newest" / "extra" / "issues.json").write_text(
        json.dumps([issue])
    )
    (tmp_path / "issues.json").write_text(json.dumps([issue]))

    published = publish(tmp_path, local_github)

    assert published.returncode == 0, published.stderr
    assert LocalGitHub.requests == []
    assert "no issue to open" in published.stdout


def test_the_files_of_a_single_artifact_straight_in_the_folder_are_read(
    tmp_path, local_github
):
    issue = {
        "title": "Client smoke: the request of OpenCode 2.5.1 differs from the recording",
        "body": "text",
    }
    (tmp_path / "issues.json").write_text(json.dumps([issue]))

    published = publish(tmp_path, local_github)

    assert published.returncode == 0, published.stderr
    posts = [request[2] for request in LocalGitHub.requests if request[0] == "POST"]
    assert posts == [issue]


def test_publish_runs_from_the_sparse_checkout_of_the_issue_job(tmp_path, local_github):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    checked_out = workflow["jobs"]["issue"]["steps"][0]["with"]["sparse-checkout"]
    paths = [line.strip() for line in str(checked_out).splitlines() if line.strip()]
    checkout = tmp_path / "checkout"
    for relative in paths:
        source = ROOT / relative
        target = checkout / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
    issue = {
        "title": "Client smoke: the request of OpenCode 2.6.6 differs from the recording",
        "body": "text",
    }
    artifacts = tmp_path / "artifacts"
    (artifacts / "client-smoke-newest").mkdir(parents=True)
    (artifacts / "client-smoke-newest" / "issues.json").write_text(
        json.dumps([issue]), encoding="utf-8"
    )

    published = subprocess.run(
        [
            sys.executable,
            str(checkout / "scripts" / "client_smoke.py"),
            "publish",
            "--from",
            str(artifacts),
        ],
        cwd=checkout,
        capture_output=True,
        text=True,
        env={
            "GITHUB_API_URL": local_github,
            "GITHUB_REPOSITORY": "inferstep/ATLAS",
            "GITHUB_TOKEN": "local",
        },
    )

    assert published.returncode == 0, published.stderr
    assert [request[0] for request in LocalGitHub.requests] == ["GET", "POST"]
    assert LocalGitHub.requests[1][1] == "/repos/inferstep/ATLAS/issues"
    assert LocalGitHub.requests[1][2] == issue
    assert "client smoke: opened issue 9001" in published.stdout
    assert "opened issue" in published.stdout


def test_a_changed_tool_description_names_the_field_that_differs():
    captured = recorded_request()
    captured["tools"][0]["function"]["description"] = "Read a file."
    issue = smoke.drift_issue("2.5.1", profile(), recorded_request(), captured)
    assert "`$.tools[0].function.description`" in issue["body"]


def test_each_401_reply_to_the_client_gives_its_own_issue_under_the_key_issue():
    replies = [
        {"method": "POST", "path": "/v1/chat/completions", "status": status}
        for status in (200, 401, 401)
    ]
    issues = smoke.key_issues("2.2.7", replies)
    assert [issue["title"] for issue in issues] == [
        "Client smoke: OpenCode 2.2.7 got status 401 for request 2",
        "Client smoke: OpenCode 2.2.7 got status 401 for request 3",
    ]
    assert all(issue["body"].startswith("Part of #212.") for issue in issues)
    assert smoke.key_issues("2.2.7", replies[:1]) == []


class Endpoint(http.server.BaseHTTPRequestHandler):
    status, message = (
        401,
        "The API key is missing or wrong. Run `atlas key` to see the key.",
    )

    def do_POST(self):
        data = json.dumps(
            {"error": {"type": "authentication_error", "message": Endpoint.message}}
        ).encode()
        self.send_response(Endpoint.status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.mark.parametrize(
    ("status", "message", "failed"),
    [
        (401, Endpoint.message, False),
        (401, "Unauthorized", True),
        (200, Endpoint.message, True),
    ],
)
def test_a_request_without_the_key_must_get_401_and_the_way_to_the_key(
    status, message, failed, monkeypatch
):
    monkeypatch.setattr(Endpoint, "status", status)
    monkeypatch.setattr(Endpoint, "message", message)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert (
            bool(smoke.refusal_without_key(f"http://127.0.0.1:{server.server_port}/v1"))
            is failed
        )
    finally:
        server.shutdown()


def test_only_the_reporting_job_can_write_issues_and_it_does_not_run_for_a_pull_request():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {}
    assert workflow["jobs"]["run"]["permissions"] == {"contents": "read"}
    assert workflow["jobs"]["issue"]["permissions"] == {
        "contents": "read",
        "issues": "write",
    }
    assert "github.event_name != 'pull_request'" in workflow["jobs"]["issue"]["if"]
    assert "!cancelled()" in workflow["jobs"]["issue"]["if"]
    assert "always()" not in workflow["jobs"]["issue"]["if"]


def test_the_nightly_schedule_runs_the_script_of_dev_for_both_releases():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert workflow[True]["push"] == {"branches": ["dev"]}
    assert workflow[True]["schedule"]
    run = workflow["jobs"]["run"]
    assert run["strategy"]["matrix"]["release"] == ["pinned", "newest"]
    assert (
        run["steps"][0]["with"]["ref"]
        == "${{ github.event_name != 'pull_request' && 'dev' || '' }}"
    )
    commands = [step.get("run", "") for step in run["steps"]]
    assert (
        'python3 scripts/client_smoke.py run --release "$RELEASE" --out "$RUNNER_TEMP/client-smoke"'
        in commands
    )


class KeyedEndpoint(http.server.BaseHTTPRequestHandler):
    """Keeps the key and the body of each request in its server, and answers with one fixed text."""

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.received.append((self.headers["Authorization"], body))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *args):
        pass


def test_the_relay_passes_the_key_of_the_client_and_records_only_the_body(tmp_path):
    endpoint = http.server.ThreadingHTTPServer(("127.0.0.1", 0), KeyedEndpoint)
    endpoint.received = []
    relay = smoke.RecordingRelay(tmp_path / "sock", endpoint.server_port, tmp_path)
    for server in (endpoint, relay):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(tmp_path / "sock"))
            client.sendall(
                b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                b"Authorization: Bearer sk-toy\r\nContent-Length: 15\r\n\r\n"
                b'{"messages":[]}'
            )
            reply = client.makefile("rb").read()
    finally:
        relay.shutdown()
        endpoint.shutdown()
    assert endpoint.received == [("Bearer sk-toy", b'{"messages":[]}')]
    assert reply.endswith(b"data: [DONE]\n\n")
    assert [path.name for path in tmp_path.glob("*.json")] == ["01.json"]
    assert (tmp_path / "01.json").read_bytes() == b'{"messages":[]}'


def test_the_relay_refuses_a_path_that_the_clients_do_not_need(tmp_path):
    # No endpoint answers at port 1, so the reply is the relay's own.
    with smoke.RecordingRelay(tmp_path / "sock", 1, tmp_path) as relay:
        threading.Thread(target=relay.handle_request, daemon=True).start()
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(tmp_path / "sock"))
            client.sendall(b"GET /events HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            reply = client.makefile("rb").read()
    assert reply.startswith(b"HTTP/1.0 404 ")


@pytest.mark.parametrize(
    ("tool", "result", "found"),
    [
        ("view", "1| live-1a2b", "01.json"),
        ("bash", "live-1a2b", ""),
        ("view", "File not found", ""),
    ],
)
def test_only_a_result_of_the_read_tool_with_the_value_counts_as_a_file_read(
    tmp_path, tool, result, found
):
    call = {"id": "call-1", "function": {"name": tool, "arguments": "{}"}}
    messages = [
        {"role": "user", "content": "Read color.txt"},
        {"role": "assistant", "tool_calls": [call]},
        {"role": "tool", "tool_call_id": "call-1", "content": result},
    ]
    (tmp_path / "01.json").write_text(
        json.dumps({"messages": messages}), encoding="utf-8"
    )
    assert smoke.file_was_read(tmp_path, "view", "live-1a2b") == found


def test_each_live_client_has_the_version_of_its_profile():
    profiles = ROOT / "services" / "proxy" / "profiles" / "clients"
    for client in smoke.live_clients():
        text = (profiles / f"{client.name}.json").read_text(encoding="utf-8")
        assert json.loads(text)["version"] == client.version
        assert client.version in client.archive


def test_a_client_archive_with_another_hash_is_refused(tmp_path):
    crush = next(client for client in smoke.live_clients() if client.name == "crush")
    archive = tmp_path / "crush_1.0.0_Linux_x86_64.tar.gz"
    archive.write_bytes(b"other bytes")
    with pytest.raises(RuntimeError, match="sha256"):
        smoke.unpack_program(crush, tmp_path, tmp_path / "crush")
    assert not (tmp_path / "crush").exists()
    assert not archive.exists()


def test_each_image_of_the_live_check_is_for_a_service_of_the_compose_file():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = set(compose["services"])
    missing = set(smoke.LIVE_IMAGES) - services
    assert not missing, (
        f"LIVE_IMAGES names services that docker-compose.yml lacks: {missing}"
    )


def strata_command(tmp_path, monkeypatch, strata: dict) -> list:
    """The live command with a strata file, for a suite of three tasks: task-0 short, task-1 medium, task-2 long."""
    suite = [
        SimpleNamespace(id=f"task-{n}", metadata={"stratum": stratum})
        for n, stratum in enumerate(smoke.STRATA)
    ]
    monkeypatch.setattr(smoke, "load_suite", lambda root: suite)
    monkeypatch.setattr(
        smoke,
        "prepare_install",
        lambda *args: pytest.fail("the command made the install"),
    )
    (tmp_path / "strata.json").write_text(json.dumps(strata), encoding="utf-8")
    return [
        "live",
        "--settings",
        "nightly.env",
        "--images",
        "atlas/{}",
        "--out",
        str(tmp_path / "out"),
        "--strata",
        str(tmp_path / "strata.json"),
    ]


def test_a_strata_file_with_a_task_of_another_stratum_is_refused_before_the_install(
    tmp_path, monkeypatch
):
    strata = {
        "suite": str(tmp_path),
        "tasks": {"short": "task-0", "medium": "task-2", "long": "task-2"},
        "grader_image": "grader",
        "client_image": "client",
    }
    command = strata_command(tmp_path, monkeypatch, strata)
    with pytest.raises(SystemExit) as refused:
        smoke.main(command)
    assert (
        str(refused.value)
        == "client smoke live: the task of the key medium has another stratum in its task.json"
    )


def test_a_strata_file_with_an_unknown_key_is_refused_before_the_install(
    tmp_path, monkeypatch
):
    strata = {
        "suite": str(tmp_path),
        "tasks": {"short": "task-0", "medium": "task-1", "long": "task-2"},
        "grader_image": "grader",
        "client_image": "client",
        "seed": 7,
    }
    command = strata_command(tmp_path, monkeypatch, strata)
    with pytest.raises(SystemExit) as refused:
        smoke.main(command)
    assert (
        str(refused.value)
        == "client smoke live: the strata file has the unknown key seed"
    )


def test_an_empty_suite_directory_is_refused_without_a_monkeypatched_loader(tmp_path):
    suite_dir = tmp_path / "suite"
    suite_dir.mkdir()
    strata_file = tmp_path / "strata.json"
    strata_file.write_text(
        json.dumps(
            {
                "suite": str(suite_dir),
                "tasks": {"short": "task-0", "medium": "task-1", "long": "task-2"},
                "grader_image": "grader",
                "client_image": "client",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as refused:
        smoke.read_strata(strata_file)
    assert (
        str(refused.value)
        == "client smoke live: the suite of the key suite does not load"
    )


def write_saved_turn(sessions: Path, session: str, payloads: list) -> None:
    """A record file of the endpoint with one saved turn, and the part of a turn that it did not finish writing."""
    (sessions / session).mkdir(parents=True)
    turn = {"events": [{"payload": payload} for payload in payloads]}
    (sessions / session / "record").write_text(
        json.dumps(turn) + "\n" + '{"events": [', encoding="utf-8"
    )


def test_a_stratum_has_the_median_time_to_the_first_token_and_the_sum_of_reused_prompt_tokens(
    tmp_path,
):
    write_saved_turn(tmp_path, "one", [
        {"record_type": "stage", "span": {"started_at": 101.0}},
        {"record_type": "request", "span": {"started_at": 101.0}, "first_token_ms": 300, "reused_prompt_tokens": 0},
        {"record_type": "request", "span": {"started_at": 102.0}, "first_token_ms": 900, "reused_prompt_tokens": 4000},
        {"record_type": "request", "span": {"started_at": 103.0}, "first_token_ms": 500, "reused_prompt_tokens": 6000},
    ])  # fmt: skip
    row = {
        "status": "ok",
        "grade": "pass",
        "stop": "client_ended",
        "calls": 3,
        "wall_s": 41.5,
    }
    part = smoke.stratum_result(row, smoke.request_events(tmp_path, 100.0, 200.0))
    assert part == {
        "delivered": True,
        "status": "ok",
        "stop": "client_ended",
        "calls": 3,
        "wall_s": 41.5,
        "requests": 3,
        "first_token_ms": 500,
        "reused_prompt_tokens": 10000,
        "outcome": "passed",
        "failures": [],
    }


def test_a_request_without_reused_prompt_tokens_gives_null_and_a_failed_stratum(
    tmp_path,
):
    write_saved_turn(tmp_path, "one", [
        {"record_type": "request", "span": {"started_at": 101.0}, "first_token_ms": 300, "reused_prompt_tokens": 0},
        {"record_type": "request", "span": {"started_at": 102.0}, "first_token_ms": 900},
    ])  # fmt: skip
    part = smoke.stratum_result(
        {"status": "ok", "grade": "pass"}, smoke.request_events(tmp_path, 100.0, 200.0)
    )
    assert (part["requests"], part["reused_prompt_tokens"], part["outcome"]) == (
        2,
        None,
        "failed",
    )
    assert part["failures"] == ["A saved request has no count of reused prompt tokens."]


def test_a_request_of_another_run_is_not_counted(tmp_path):
    write_saved_turn(tmp_path, "earlier", [
        {"record_type": "request", "span": {"started_at": 50.0}, "first_token_ms": 9000, "reused_prompt_tokens": 1},
    ])  # fmt: skip
    write_saved_turn(tmp_path, "this", [
        {"record_type": "request", "span": {"started_at": 101.0}, "first_token_ms": 300, "reused_prompt_tokens": 20},
    ])  # fmt: skip
    write_saved_turn(tmp_path, "later", [
        {"record_type": "request", "span": {"started_at": 250.0}, "first_token_ms": 9000, "reused_prompt_tokens": 1},
    ])  # fmt: skip
    events = smoke.request_events(tmp_path, 100.0, 200.0)
    assert [
        (event["first_token_ms"], event["reused_prompt_tokens"]) for event in events
    ] == [(300, 20)]


def test_the_part_of_a_stratum_names_no_task(tmp_path):
    row = {
        "run": "task-0_s1000",
        "task": "task-0",
        "status": "ok",
        "grade": "pass",
        "stop": "client_ended",
        "calls": 3,
        "wall_s": 41.5,
        "error": "",
        "grade_reason": "task-0 passed",
        "requests_file": "task-0.jsonl",
    }
    event = {
        "record_type": "request",
        "span": {"started_at": 101.0},
        "first_token_ms": 300,
        "reused_prompt_tokens": 0,
    }
    assert "task-0" not in json.dumps(smoke.stratum_result(row, [event]))


def test_a_stratum_that_does_not_end_in_time_fails_and_its_client_container_is_removed(
    tmp_path, monkeypatch
):
    (tmp_path / "key").write_text("a-key\n", encoding="ascii")
    served = {
        "base_url": "http://127.0.0.1:18290/v1",
        "key_file": str(tmp_path / "key"),
    }
    strata = {
        "suite": "suite",
        "tasks": {"short": "task-0"},
        "grader_image": "grader",
        "client_image": "client",
    }
    calls = []

    def fake_run(command, **options):
        calls.append((list(command), options))
        if command[0] == sys.executable:
            raise subprocess.TimeoutExpired(command, options["timeout"])
        if command[:2] == ("docker", "ps"):
            return subprocess.CompletedProcess(command, 0, "abc123def456\n")
        return subprocess.CompletedProcess(command, 0, "")

    monkeypatch.setattr(smoke.subprocess, "run", fake_run)
    monkeypatch.setattr(smoke, "saved_requests", lambda *_: [])

    part = smoke.run_stratum("short", strata, served, tmp_path, tmp_path / "out")

    driver, options = calls[0]
    assert driver[driver.index("--client-label") + 1] == "atlas-client-live"
    assert options["timeout"] == smoke.STRATUM_SECONDS
    assert [command for command, _ in calls[1:]] == [
        ["docker", "ps", "--all", "--quiet", "--filter", "label=atlas-client-live"],
        ["docker", "rm", "--force", "abc123def456"],
    ]
    assert part["outcome"] == "failed"
    assert part["failures"][0] == "The run did not end in 10 minutes."


def test_a_stratum_that_ends_with_no_labeled_container_removes_nothing(
    tmp_path, monkeypatch
):
    (tmp_path / "key").write_text("a-key\n", encoding="ascii")
    served = {
        "base_url": "http://127.0.0.1:18290/v1",
        "key_file": str(tmp_path / "key"),
    }
    strata = {
        "suite": "suite",
        "tasks": {"short": "task-0"},
        "grader_image": "grader",
        "client_image": "client",
    }
    calls = []

    def fake_run(command, **options):
        calls.append(list(command))
        return subprocess.CompletedProcess(command, 0, "")

    monkeypatch.setattr(smoke.subprocess, "run", fake_run)
    monkeypatch.setattr(smoke, "saved_requests", lambda *_: [])

    smoke.run_stratum("short", strata, served, tmp_path, tmp_path / "out")

    assert calls[1:] == [
        ["docker", "ps", "--all", "--quiet", "--filter", "label=atlas-client-live"]
    ]
