#!/usr/bin/env python3
"""The nightly client smoke test and drift watch (4.0 plan, Part 2, section 2.7, and Part 6, section 6.8).

`run --release pinned|newest --out DIR` installs one OpenCode release in a test folder of its own. It starts the
registered chat handler on loopback with the scripted engine of
services/proxy/internal/endpoint/clientsmoke, and the client reads one file through it. The command writes
these files to DIR:

- result.json: the release, its version, the outcome and each failure.
- request.json: the first request of the task, in the form that the comparison uses.
- issues.json: the issues to open. A request that differs from the reviewed recording or from the test profile gives
  one issue. Each 401 reply during the task gives one issue under #212.

The command exits 1 when the task fails, and 0 when it passes, also with issues: the issues are the report.
A failure to install or to start the client is a failed task.

`publish --from DIR` opens the issues of DIR/client-smoke-pinned/issues.json and DIR/client-smoke-newest/issues.json,
the two artifacts of the run jobs, or of DIR/issues.json when only one artifact was downloaded, and of no other
file. It opens at most 5 of each file, only with a title that starts with "Client smoke: ", and only their title and
body. An open issue of the job's account with the same title is not opened again. Only the reporting job of .github/workflows/client-smoke.yml runs it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROXY = ROOT / "services" / "proxy"
PIN = ROOT / "scripts" / "eval" / "phase0-client"
PACKAGE = "@opencode/cli"
PACKAGE_JSON = "package.json"
PROFILE = ROOT / "tests" / "conformance" / "opencode" / "smoke-profile.json"
# The task and the client settings of the recording of the pinned release (its README has the capture).
PROMPT = "Read color.txt and shape.txt. Tell me the color and shape."
READ_ARGUMENTS = '{"path":"color.txt"}'
CONFIG = {"model": "fixture/toy", "permission": {"*": "deny", "read": "allow"}}
LIMITS = {"context": 32768, "output": 1024}
# The refusal of a request without the key tells the user how to get the key.
KEY_HINT = "atlas key"
KEY_ISSUE = 212
# run writes the issues to this file in its out folder, and publish reads them from it.
ISSUES_FILE = "issues.json"
# publish reads only the issues.json of these artifact folders, opens only entries whose title starts so, and at most
# this many of each file.
ARTIFACTS = ("client-smoke-pinned", "client-smoke-newest")
TITLE_START = "Client smoke: "
ISSUES_PER_FILE = 5
AUTHOR = "github-actions[bot]"
CLIENT_SECONDS = 300


def pinned_version() -> str:
    return json.loads((PIN / PACKAGE_JSON).read_text(encoding="utf-8"))[
        "dependencies"
    ][PACKAGE]


def recording(version: str) -> Path:
    return (
        ROOT / "tests" / "conformance" / "opencode" / f"{version}-two-tasks" / "01.json"
    )


def install(release: str, folder: Path) -> str:
    """Install the pinned release from its lockfile, or the newest release. Give the installed version."""
    folder.mkdir(parents=True)
    if release == "pinned":
        for name in (PACKAGE_JSON, "package-lock.json"):
            shutil.copy(PIN / name, folder / name)
        subprocess.run(
            ["npm", "ci", "--ignore-scripts", "--no-fund", "--no-audit"],
            cwd=folder,
            check=True,
        )
    else:
        subprocess.run(
            [
                "npm",
                "install",
                "--ignore-scripts",
                "--no-fund",
                "--no-audit",
                "--no-save",
                f"{PACKAGE}@latest",
            ],
            cwd=folder,
            check=True,
        )
    package = folder / "node_modules" / PACKAGE
    # The launcher selects the binary of this platform. The phase0-client Dockerfile runs it the same way.
    subprocess.run(
        ["node", "postinstall.mjs"],
        cwd=package,
        env={**os.environ, "HOME": str(folder)},
        check=True,
    )
    return json.loads((package / PACKAGE_JSON).read_text(encoding="utf-8"))["version"]


def write_client_config(config_home: Path, base_url: str, key: str) -> None:
    provider = {
        "npm": "@ai-sdk/openai-compatible",
        "name": "Fixture",
        "options": {"baseURL": base_url, "apiKey": key},
        "models": {"toy": {"name": "toy", "limit": LIMITS}},
    }
    config = {
        "$schema": "https://opencode.ai/config.json",
        **CONFIG,
        "provider": {"fixture": provider},
    }
    (config_home / "opencode").mkdir(parents=True)
    (config_home / "opencode" / "opencode.json").write_text(
        json.dumps(config, indent=1), encoding="utf-8"
    )


def normalized(body: dict) -> dict:
    """The documented variable field: the system text after its first paragraph holds the run's environment."""
    messages = [
        {**message, "content": message["content"].split("\n\n", 1)[0]}
        if message.get("role") == "system" and isinstance(message.get("content"), str)
        else message
        for message in body.get("messages", [])
    ]
    return {**body, "messages": messages}


def differences(expected, observed, path: str = "$") -> list:
    """The JSON paths at which two values differ."""
    if type(expected) is not type(observed):
        return [path]
    if isinstance(expected, dict):
        return [
            found
            for key in sorted(expected.keys() | observed.keys())
            for found in differences(
                expected.get(key), observed.get(key), f"{path}.{key}"
            )
        ]
    if isinstance(expected, list):
        if len(expected) != len(observed):
            return [path]
        return [
            found
            for index, (one, other) in enumerate(zip(expected, observed))
            for found in differences(one, other, f"{path}[{index}]")
        ]
    return [] if expected == observed else [path]


def tool_names(body: dict) -> list:
    return sorted(
        tool.get("function", {}).get("name", "") for tool in body.get("tools") or []
    )


def drift_issue(
    version: str, profile: dict, recorded: dict, captured: dict
) -> dict | None:
    """One issue when the captured request differs from the recording or from the profile's tool names."""
    expected, observed = sorted(profile["tools"]), tool_names(captured)
    paths = differences(normalized(recorded), normalized(captured))
    if expected == observed and not paths:
        return None
    lines = [
        f"The nightly client smoke test ran OpenCode `{version}`. Its first request differs from the reviewed "
        "recording or from the test profile.",
        "",
        f"- Tool names that the test profile expects: {', '.join(f'`{name}`' for name in expected)}",
        f"- Tool names that the request has: {', '.join(f'`{name}`' for name in observed) or 'none'}",
    ]
    if paths:
        lines.append(
            f"- Fields that differ from the recording: {', '.join(f'`{path}`' for path in paths[:40])}"
        )
        if len(paths) > 40:
            lines.append(f"- {len(paths) - 40} more fields differ.")
    lines += [
        "",
        (
            "The artifact of the run holds the request as request.json. Record the new release and update the "
            "profile, or change the endpoint."
        ),
    ]
    return {
        "title": f"Client smoke: the request of OpenCode {version} differs from the recording",
        "body": "\n".join(lines),
    }


def key_issues(version: str, statuses: list) -> list:
    """One issue for each 401 reply to a request of the client. The client sent the key with each request."""
    return [
        {
            "title": f"Client smoke: OpenCode {version} got status 401 for request {number}",
            "body": f"Part of #{KEY_ISSUE}. The nightly client smoke test gave OpenCode `{version}` the key in its "
            f"configuration. The endpoint refused request {number} (`{status['method']} {status['path']}`) "
            "with status 401.",
        }
        for number, status in enumerate(statuses, 1)
        if status["status"] == 401
    ]


def refusal_without_key(base_url: str) -> str:
    """Send one request without the key. Give a failure, or an empty text when the refusal is as expected."""
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        method="POST",
        data=b'{"model":"toy","messages":[{"role":"user","content":"Hello"}]}',
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return f"A request without the key got status {response.status}, not 401."
    except urllib.error.HTTPError as error:
        message = json.loads(error.read() or b"{}").get("error", {}).get("message", "")
        if error.code != 401 or KEY_HINT not in message:
            return f"A request without the key got status {error.code} with the message {message!r}."
    return ""


def read_statuses(record: Path) -> list:
    path = record / "statuses.jsonl"
    return (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if path.exists()
        else []
    )


def first_tool_request(record: Path) -> dict | None:
    for path in sorted(record.glob("[0-9][0-9].json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        if body.get("tools"):
            return body
    return None


def start_endpoint(work: Path, tool: str, value: str, key: str) -> tuple:
    """Build and start the loopback endpoint. Give the process and the base URL."""
    serve = work / "serve"
    subprocess.run(
        ["go", "build", "-o", serve, "./internal/endpoint/clientsmoke/smokeserve"],
        cwd=PROXY,
        check=True,
    )
    (work / "record").mkdir()
    process = subprocess.Popen(
        [serve, tool, READ_ARGUMENTS, value, work / "record"],
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "CLIENT_SMOKE_KEY": key},
    )
    base_url = process.stdout.readline().strip()
    if not base_url.startswith("http://127.0.0.1:"):
        process.kill()
        raise RuntimeError(f"The endpoint did not start: {base_url!r}")
    return process, base_url


def run_client(work: Path, base_url: str, key: str) -> subprocess.CompletedProcess:
    write_client_config(work / "config", base_url, key)
    workspace = work / "workspace"
    env = {
        **os.environ,
        "HOME": str(work / "home"),
        "XDG_CONFIG_HOME": str(work / "config"),
        "PWD": str(workspace),
        "PATH": f"{work / 'client' / 'node_modules' / '.bin'}{os.pathsep}{os.environ['PATH']}",
    }
    return subprocess.run(
        [
            "opencode",
            "run",
            "--standalone",
            "--auto",
            "--title",
            "Toy notes",
            "--",
            PROMPT,
        ],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        timeout=CLIENT_SECONDS,
    )


def run(release: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    read_tool = next(name for name, kind in profile["tools"].items() if kind == "read")
    recorded = json.loads(recording(pinned_version()).read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix=f"client-smoke-{release}-"))
    value, key = f"smoke-{secrets.token_hex(4)}", secrets.token_urlsafe(24)
    (work / "home").mkdir()
    (work / "workspace").mkdir()
    (work / "workspace" / "color.txt").write_text(value + "\n", encoding="utf-8")
    (work / "workspace" / "shape.txt").write_text("square\n", encoding="utf-8")
    result = {
        "release": release,
        "version": install(release, work / "client"),
        "failures": [],
    }
    process, base_url = start_endpoint(work, read_tool, value, key)
    try:
        refused = refusal_without_key(base_url)
        answered = run_client(work, base_url, key)
    finally:
        process.terminate()
        process.wait(timeout=30)
    statuses = read_statuses(work / "record")
    captured = first_tool_request(work / "record")
    failures = [refused] if refused else []
    if answered.returncode != 0:
        failures.append(
            f"The client exited with status {answered.returncode}: {answered.stderr[-2000:]}"
        )
    if value not in answered.stdout:
        failures.append(
            "The final answer of the client does not hold the value of the file."
        )
    if captured is None:
        failures.append("No request with tools reached the engine.")
    # The first status is the refusal without the key. Each later status is a reply to the client.
    # The drift issue comes first: publish opens at most ISSUES_PER_FILE of the list.
    drift = captured and drift_issue(result["version"], profile, recorded, captured)
    issues = [drift] if drift else []
    issues += key_issues(result["version"], statuses[1:])
    result.update(
        outcome="failed" if failures else "passed",
        failures=failures,
        drift=bool(drift),
        replies=[status["status"] for status in statuses[1:]],
    )
    (out / "request.json").write_text(
        json.dumps(normalized(captured or {}), indent=2) + "\n", encoding="utf-8"
    )
    (out / ISSUES_FILE).write_text(
        json.dumps(issues, indent=2) + "\n", encoding="utf-8"
    )
    (out / "result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return 1 if failures else 0


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """An answer that points to another address is not followed: the token would go there too."""

    def redirect_request(self, *args, **kwargs):
        return None


def github(method: str, address: str, token: str, body: dict | None = None):
    request = urllib.request.Request(
        address,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
        return json.load(response)


def is_issue_text(entry) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("title"), str)
        and entry["title"].startswith(TITLE_START)
        and isinstance(entry.get("body"), str)
    )


def issue_files(folder: Path) -> list:
    """The issues.json of each artifact folder, or of folder itself when there is no artifact folder.

    download-artifact puts each artifact in a folder of its name. When only one artifact exists, for example after a
    failed install, it puts that artifact's files straight into folder.
    """
    in_artifacts = [
        folder / name / ISSUES_FILE for name in ARTIFACTS if (folder / name).is_dir()
    ]
    return in_artifacts or [folder / ISSUES_FILE]


def checked_issues(folder: Path) -> list:
    """The title and the body of at most ISSUES_PER_FILE entries of each file of issue_files.

    The run job wrote these files while third-party client code ran beside it. So other files below folder are not
    read, and nothing else of an entry is sent.
    """
    issues = []
    for path in issue_files(folder):
        if not path.is_file():
            continue
        for number, entry in enumerate(json.loads(path.read_text("utf-8")), start=1):
            if number <= ISSUES_PER_FILE and is_issue_text(entry):
                issues.append({"title": entry["title"], "body": entry["body"]})
            else:
                print(
                    f"client smoke: skipped entry {number} of {path}: {str(entry)[:200]!r}"
                )
    return issues


def publish(folder: Path, api: str, repo: str, token: str) -> None:
    issues = checked_issues(folder)
    if not issues:
        print("client smoke: no issue to open.")
        return
    query = urllib.parse.urlencode(
        {"state": "open", "creator": AUTHOR, "per_page": 100}
    )
    open_titles = {
        issue["title"]
        for issue in github("GET", f"{api}/repos/{repo}/issues?{query}", token)
    }
    for issue in issues:
        if issue["title"] in open_titles:
            print(
                f"client smoke: an open issue already has the title {issue['title']!r}."
            )
            continue
        made = github("POST", f"{api}/repos/{repo}/issues", token, issue)
        open_titles.add(issue["title"])
        print(f"client smoke: opened issue {made['number']}: {issue['title']}")


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser(
        "run", help="run one OpenCode release through the endpoint"
    )
    runner.add_argument("--release", choices=("pinned", "newest"), required=True)
    runner.add_argument(
        "--out",
        type=Path,
        required=True,
        help="the folder for the result and the issues",
    )
    publisher = commands.add_parser(
        "publish", help="open the issues that `run` wrote (the reporting job only)"
    )
    publisher.add_argument("--from", dest="folder", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.release, args.out)
    repo, token = (
        os.environ.get("GITHUB_REPOSITORY", ""),
        os.environ.get("GITHUB_TOKEN", ""),
    )
    if not token or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        sys.exit("client smoke: GITHUB_TOKEN and GITHUB_REPOSITORY must be set.")
    publish(
        args.folder,
        os.environ.get("GITHUB_API_URL", "https://api.github.com"),
        repo,
        token,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
