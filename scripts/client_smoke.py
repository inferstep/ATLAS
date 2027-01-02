#!/usr/bin/env python3
"""The nightly client smoke test and drift watch (4.0 plan, Part 2, section 2.7, and Part 6, section 6.8).

`run --release pinned|newest --out DIR` installs one OpenCode release in a test folder of its own. It starts the
registered chat handler on loopback with the scripted engine of
services/proxy/internal/endpoint/clientsmoke, and the client reads one file through it. The command writes
these files to DIR:

- result.json: the release, its version, the outcome and each failure.
- request.json: the first request of the task, in the form that the comparison uses.
- issues.json: the issues to open. A request that differs from the reviewed recording or from the client profile
  gives one issue. Each 401 reply during the task gives one issue under #212.

The command exits 1 when the task fails, and 0 when it passes, also with issues: the issues are the report.
A failure to install or to start the client is a failed task.

`publish --from DIR` opens the issues of DIR/client-smoke-pinned/issues.json and DIR/client-smoke-newest/issues.json,
the two artifacts of the run jobs, or of DIR/issues.json when only one artifact was downloaded, and of no other
file. It opens at most 5 of each file, only with a title that starts with "Client smoke: ", and only their title and
body. An open issue of the job's account with the same title is not opened again. Only the reporting job of .github/workflows/client-smoke.yml runs it.

`live --settings FILE --images NAME --out DIR` runs the pinned OpenCode and the pinned Crush with the real engine. It needs
Docker and a graphics card that no other run uses. It makes an install in a folder of its own, starts it with
`atlas serve`, and connects each client with `atlas connect`. Each client runs in a container without a network, and
reaches only the endpoint through a recording relay. The command writes DIR/result.json, and each request body of a client
to DIR/<client>/. It records no header. It exits 1 when a check fails. At the end it removes the install.

With `--strata FILE`, live then runs one task of each stratum, short, medium and long, on the same install: the
Phase 0 driver scripts/eval/phase0.py, arm B, without the engine door (Part 6, section 6.11, level 3). FILE is a
JSON object with the keys suite, tasks (a task id for each stratum), grader_image and client_image. The command
refuses a file that does not fit its suite before it makes the install. For each stratum, result.json gets the
grade, the median time to the first token and the reused prompt tokens of the requests that the endpoint saved.
It names a task only by its stratum. The rows and records of the driver are in DIR/strata/<stratum>/.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import http.server
import itertools
import json
import os
import re
import secrets
import shutil
import signal
import socketserver
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]

PROXY = ROOT / "services" / "proxy"
PIN = ROOT / "scripts" / "eval" / "phase0-client"
PACKAGE = "@opencode/cli"
PACKAGE_JSON = "package.json"
PROFILE = ROOT / "services" / "proxy" / "profiles" / "clients" / "opencode.json"
# The task and the client settings of the recording of the pinned release (its README has the capture).
PROMPT = "Read color.txt and shape.txt. Tell me the color and shape."
READ_ARGUMENTS = '{"path":"color.txt"}'
# No permission setting: the request then lists every tool, as a user's request does, and the scripted engine asks only for the read tool.
CONFIG = {"model": "fixture/toy"}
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
OPENCODE_COMMAND = (
    "opencode",
    "run",
    "--standalone",
    "--auto",
    "--title",
    "Toy notes",
    "--",
    PROMPT,
)
# The install of the live command has a Compose project and ports of its own, beside every other stack of the machine.
LIVE_PROJECT = "atlas-client-live"
LIVE_PORT = 18290
LIVE_ENGINE_PORT = 18280
# Each run takes three of these words, so that the client must read the file. The model changed some values that look
# like a color code: docs/reports/4.0/client-live-run.md.
LIVE_COLOR_WORDS = (
    "amber", "falcon", "harbor", "maple", "violet", "copper", "meadow", "lantern", "coral", "willow", "saffron", "pebble",
)  # fmt: skip
LIVE_IMAGES = {
    "llama-server": "atlas-llama",
    "atlas-endpoint": "atlas-proxy",
}
# The client containers need only Node.js for forward.js, and the shell tools sh and timeout.
# shortcut: Dependabot does not update this pin, move it to a file that Dependabot reads when the base needs regular updates
LIVE_CLIENT_IMAGE = "docker.io/node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8"
LIVE_INSTALL_FILES = (
    "docker-compose.yml",
    "services/inference/entrypoint-v3.1.sh",
    "services/proxy/profiles/clients",
)
ATLAS = (sys.executable, "-m", "atlas")
COMPOSE = ("docker", "compose", "--profile", "endpoint")
# The client container has no network. forward.js takes the address of the endpoint there, and passes each connection
# to the socket of the relay. The client starts when the relay answers, with any status, for at most about 20 seconds.
# timeout ends the client also when nobody waits for the container any more.
LIVE_RELAY_WAIT = (
    "(async () => { for (let i = 0; i < 20; i++) { "
    "try { await fetch(`http://127.0.0.1:${process.env.RELAY_PORT}/health`); return; } "
    "catch { await new Promise((wake) => setTimeout(wake, 1000)); } "
    "} process.exit(1); })()"
)
LIVE_CLIENT_START = (
    "node /forward.js & "
    f"node --eval '{LIVE_RELAY_WAIT}' "
    f'&& exec timeout --kill-after=10 {CLIENT_SECONDS} "$@"'
)
STRATA = ("short", "medium", "long")
STRATA_KEYS = ("suite", "tasks", "grader_image", "client_image")
# The seed of each strata run. A Phase 0 round must not use it: docs/project/gates.md, "The live client check".
STRATA_SEED = 1000
# Three strata of 10 min, two clients of at most CLIENT_SECONDS + 60 s and ~4 min of start stay below nightly_clients.LIMIT_SECONDS.
STRATUM_SECONDS = 10 * 60
PHASE0 = ROOT / "scripts" / "eval" / "phase0.py"
# Where the endpoint container saves the turns, as atlas/commands/record.py reads them.
SAVED_SESSIONS = "/data/endpoint/.local/share/atlas/sessions"


def pinned_version() -> str:
    return json.loads((PIN / PACKAGE_JSON).read_text(encoding="utf-8"))["dependencies"][
        PACKAGE
    ]


def recording(version: str) -> Path:
    return ROOT / "tests" / "conformance" / "opencode" / f"{version}-smoke.json"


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
    """Remove the two documented variable fields: the system text after its first paragraph, which holds the run's
    environment, and the current year in a tool description."""
    messages = [
        {**message, "content": message["content"].split("\n\n", 1)[0]}
        if message.get("role") == "system" and isinstance(message.get("content"), str)
        else message
        for message in body.get("messages", [])
    ]
    normal = {**body, "messages": messages}
    if body.get("tools"):
        normal["tools"] = [without_year(tool) for tool in body["tools"]]
    return normal


def without_year(tool: dict) -> dict:
    function = tool.get("function", {})
    if not isinstance(function.get("description"), str):
        return tool
    description = re.sub(
        r"The current year is \d{4}", "The current year is", function["description"]
    )
    return {**tool, "function": {**function, "description": description}}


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
        "recording or from the client profile.",
        "",
        f"- Tool names that the client profile expects: {', '.join(f'`{name}`' for name in expected)}",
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
        OPENCODE_COMMAND,
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        timeout=CLIENT_SECONDS,
    )


def run(release: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    read_tool = next(
        name for name, tool in profile["tools"].items() if tool["class"] == "read"
    )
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
    # The sentence is the final answer of services/proxy/internal/endpoint/clientsmoke/engine.go.
    if f"The value is {value}." not in answered.stdout:
        failures.append(
            f"The final answer of the client is not the final sentence of the engine: {answered.stdout[-2000:]}"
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


class LiveClient(NamedTuple):
    """A client of the live command. Its program is one file of one archive, and integrity is the hash of that archive."""

    name: str  # of the client profile and of the program
    version: str
    archive: str
    integrity: str  # in the form of a package-lock.json: the algorithm, "-" and the hash in base64
    member: str
    read_tool: str
    command: tuple


def live_clients() -> list:
    lock = json.loads((PIN / "package-lock.json").read_text(encoding="utf-8"))
    opencode = lock["packages"]["node_modules/@opencode/cli-linux-x64"]
    return [
        LiveClient(
            name="opencode",
            version=opencode["version"],
            archive=opencode["resolved"],
            integrity=opencode["integrity"],
            member="package/bin/opencode",
            read_tool="read",
            command=OPENCODE_COMMAND,
        ),
        LiveClient(
            name="crush",
            version="1.0.0",
            archive="https://github.com/charmbracelet/crush/releases/download/v1.0.0/crush_1.0.0_Linux_x86_64.tar.gz",
            integrity="sha256-D0tcc34ICm2F2sx7lHUjGYcytUPInZi2hr96HV2ruZ4=",
            member="crush_1.0.0_Linux_x86_64/crush",
            read_tool="view",
            command=("crush", "run", "--quiet", PROMPT),
        ),
    ]


def unpack_program(client: LiveClient, cache: Path, program: Path) -> None:
    """Get the archive of a client, check its hash, and unpack only the program from it."""
    archive = cache / client.archive.rsplit("/", 1)[1]
    if not archive.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(client.archive, timeout=60) as reply:
            archive.write_bytes(reply.read())
    algorithm, expected = client.integrity.split("-", 1)
    found = base64.b64encode(
        hashlib.new(algorithm, archive.read_bytes()).digest()
    ).decode()
    if found != expected:
        archive.unlink()
        raise RuntimeError(
            f"The archive {client.archive} has the {algorithm} hash {found}, not {expected}."
        )
    with tarfile.open(archive) as files, program.open("wb") as file:
        shutil.copyfileobj(files.extractfile(client.member), file)
    program.chmod(0o755)


class RecordingRelay(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """Passes the requests of one client to the endpoint, and keeps each request body as a file of the folder."""

    daemon_threads = True

    def __init__(self, socket_path: Path, endpoint_port: int, folder: Path):
        super().__init__(str(socket_path), RelayedRequest)
        self.endpoint_port = endpoint_port
        self.folder = folder
        self.numbers = itertools.count(1)


class RelayedRequest(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.pass_on("GET", "/v1/models", None)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        (self.server.folder / f"{next(self.server.numbers):02}.json").write_bytes(body)
        self.pass_on("POST", "/v1/chat/completions", body)

    def pass_on(self, method: str, path: str, body: bytes | None) -> None:
        """Send the request with the client's own headers, so the endpoint gets the key that the client read.

        A client can reach only these two paths of the endpoint.
        """
        if self.path != path:
            self.send_error(404)
            return
        endpoint = http.client.HTTPConnection(
            "127.0.0.1", self.server.endpoint_port, timeout=CLIENT_SECONDS
        )
        endpoint.request(method, path, body, dict(self.headers))
        reply = endpoint.getresponse()
        self.send_response(reply.status)
        self.send_header("Content-Type", reply.headers["Content-Type"])
        self.end_headers()
        # This handler speaks HTTP/1.0: the end of the connection is the end of the reply.
        while part := reply.read1(65536):
            self.wfile.write(part)
        endpoint.close()

    def log_message(self, *args):
        pass  # The request bodies in the folder are the record of the relay.


def prepare_install(install: Path, settings: Path, images: str) -> None:
    """Make an install that runs the named images with the model settings of the server."""
    for name in LIVE_INSTALL_FILES:
        (install / name).parent.mkdir(parents=True, exist_ok=True)
        copy = shutil.copytree if (ROOT / name).is_dir() else shutil.copy
        copy(ROOT / name, install / name)
    own_settings = {
        "COMPOSE_PROJECT_NAME": LIVE_PROJECT,
        "ATLAS_PROXY_PORT": LIVE_PORT,
        "ATLAS_LLAMA_PORT": LIVE_ENGINE_PORT,
        "ATLAS_PROXY_UID": os.getuid(),
        "ATLAS_PROXY_GID": os.getgid(),
        "ATLAS_SECRETS_DIR": "./secrets",
    }
    lines = [f"{name}={value}\n" for name, value in own_settings.items()]
    # The last value of a name holds.
    (install / ".env").write_text(
        settings.read_text(encoding="utf-8") + "\n" + "".join(lines), encoding="utf-8"
    )
    # After a killed run, a restart of Docker must not start the stack again: it would hold the card.
    services = {
        service: {"image": images.format(image), "restart": "no"}
        for service, image in LIVE_IMAGES.items()
    }
    (install / "docker-compose.override.yml").write_text(
        json.dumps({"services": services}), encoding="utf-8"
    )


def output_of(install: Path, *command: str, **environment) -> str:
    """Run a command in the install, without the ATLAS and Compose settings of the caller. Give its standard output."""
    kept = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("ATLAS_", "COMPOSE_"))
    }
    return subprocess.run(
        command,
        cwd=install,
        env={**kept, "PYTHONPATH": str(ROOT), **environment},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout


def engine_identity(install: Path) -> dict:
    with urllib.request.urlopen(
        f"http://127.0.0.1:{LIVE_ENGINE_PORT}/props", timeout=30
    ) as reply:
        facts = json.load(reply)
    model = facts["model_path"]
    hash_command = ("exec", "-T", "llama-server", "sha256sum", model)
    hashed = output_of(install, *COMPOSE, *hash_command)
    return {
        "model": Path(model).name,
        "model_sha256": hashed.split()[0],
        "llama_cpp": facts["build_info"],
    }


def image_identity(install: Path, image: str) -> dict:
    facts = json.loads(output_of(install, "docker", "image", "inspect", image))[0]
    return {
        "digests": facts["RepoDigests"],
        "commit": facts["Config"]["Labels"]["org.opencontainers.image.revision"],
    }


def client_container(
    client: LiveClient, install: Path, key_file: str, image: str
) -> list:
    """The client sees its own folder as /client, its program, the relay and the key file. It has no network."""
    folder = install / client.name
    return [
        "docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--volume", f"{folder / 'home'}:/client",
        "--volume", f"{folder / 'relay'}:/relay",
        "--volume", f"{folder / client.name}:/usr/local/bin/{client.name}:ro",
        "--volume", f"{PIN / 'forward.js'}:/forward.js:ro",
        "--volume", f"{key_file}:{key_file}:ro",
        "--env", "HOME=/client", "--env", f"RELAY_PORT={LIVE_PORT}", "--workdir", "/client/workspace",
        "--entrypoint", "sh", image, "-c", LIVE_CLIENT_START, "sh", *client.command,
    ]  # fmt: skip


def file_was_read(record: Path, read_tool: str, value: str) -> str:
    """Give the name of the first recorded body in which a result of the read tool holds the value, or an empty text."""
    for path in sorted(record.glob("*.json")):
        messages = json.loads(path.read_text(encoding="utf-8"))["messages"]
        reads = {
            call["id"]
            for message in messages
            for call in message.get("tool_calls") or []
            if call["function"]["name"] == read_tool
        }
        if any(
            message.get("tool_call_id") in reads
            and value in json.dumps(message["content"])
            for message in messages
        ):
            return path.name
    return ""


def run_live_client(
    client: LiveClient,
    install: Path,
    key_file: str,
    image: str,
    cache: Path,
    record: Path,
) -> dict:
    """Connect one client to the install, give it the two-file task, and check what it did."""
    folder = install / client.name
    value = "-".join(secrets.SystemRandom().sample(LIVE_COLOR_WORDS, 3))
    workspace = folder / "home" / "workspace"
    workspace.mkdir(parents=True)
    (folder / "relay").mkdir()
    record.mkdir(parents=True)
    (workspace / "color.txt").write_text(value + "\n", encoding="utf-8")
    (workspace / "shape.txt").write_text("square\n", encoding="utf-8")
    unpack_program(client, cache, folder / client.name)
    connect = ("connect", client.name, "--write", "--yes", "--set-default")
    home = str(folder / "home")
    output_of(install, *ATLAS, *connect, HOME=home, XDG_CONFIG_HOME="")
    with RecordingRelay(folder / "relay" / "sock", LIVE_PORT, record) as relay:
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        answered = subprocess.run(
            client_container(client, install, key_file, image),
            capture_output=True,
            text=True,
            timeout=CLIENT_SECONDS + 60,
        )
        relay.shutdown()
    failures = []
    if answered.returncode != 0:
        failures.append(
            f"{client.name} exited with status {answered.returncode}: {answered.stderr[-2000:]}"
        )
    tool_result = file_was_read(record, client.read_tool, value)
    if not tool_result:
        failures.append(
            f"No request of {client.name} has a result of the tool {client.read_tool} with the color value."
        )
    for name, word in (("color", value), ("shape", "square")):
        if word not in answered.stdout:
            failures.append(
                f"The final answer of {client.name} does not hold the {name} value."
            )
    return {
        "version": client.version,
        "archive_integrity": client.integrity,
        "color": value,
        "answer": answered.stdout,
        "tool_result_request": tool_result,
        "outcome": "failed" if failures else "passed",
        "failures": failures,
    }


def read_strata(path: Path) -> dict:
    """The strata file, checked against its suite. Each refusal names a key and no task id: the ids stay private."""
    try:
        strata = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        strata = None
    if not isinstance(strata, dict) or not isinstance(strata.get("tasks", {}), dict):
        sys.exit(
            "client smoke live: the strata file or its key tasks is not a JSON object"
        )
    tasks = strata.get("tasks", {})
    problems = [
        f"the strata file has no key {key}" for key in STRATA_KEYS if key not in strata
    ]
    problems += [
        f"the strata file has the unknown key {key}"
        for key in strata
        if key not in STRATA_KEYS
    ]
    problems += [
        f"the key tasks has no key {key}" for key in STRATA if key not in tasks
    ]
    problems += [
        f"the key tasks has the unknown key {key}" for key in tasks if key not in STRATA
    ]
    if not problems and not Path(strata["suite"]).is_absolute():
        problems.append("the key suite is not an absolute path")
    if not problems:
        problems = suite_problems(Path(strata["suite"]), tasks)
    if problems:
        sys.exit("client smoke live: " + "; ".join(problems))
    return strata


def load_suite(suite_dir: Path) -> list:
    """Load the suite from scripts/eval/suite.py, which only the live command needs."""
    eval_dir = str(ROOT / "scripts" / "eval")
    if eval_dir not in sys.path:
        sys.path.insert(0, eval_dir)
    from suite import SuiteError, load_suite as read_suite

    try:
        return read_suite(suite_dir)
    except SuiteError:
        sys.exit("client smoke live: the suite of the key suite does not load")


def suite_problems(suite_dir: Path, tasks: dict) -> list:
    """The refusals that the suite gives: a task that is not in it, or a task of another stratum."""
    suite = {task.id: task.metadata["stratum"] for task in load_suite(suite_dir)}
    problems = []
    for stratum in STRATA:
        if tasks[stratum] not in suite:
            problems.append(f"the task of the key {stratum} is not in the suite")
        elif suite[tasks[stratum]] != stratum:
            problems.append(
                f"the task of the key {stratum} has another stratum in its task.json"
            )
    return problems


def request_events(sessions: Path, started: float, ended: float) -> list:
    """The request events that the endpoint saved in the folder `sessions` for requests that started in the time from
    `started` to `ended`. As atlas record does, the reader skips a last line that no newline ends."""
    turns = [
        json.loads(line)
        for record in sorted(sessions.glob("*/record"))
        for line in record.read_text(encoding="utf-8").split("\n")[:-1]
    ]
    events = [event["payload"] for turn in turns for event in turn["events"]]
    return [
        event
        for event in events
        if event["record_type"] == "request"
        and started <= event["span"]["started_at"] <= ended
    ]


def saved_requests(install: Path, started: float, ended: float) -> list:
    """The request events that the endpoint of the install saved in that time. A copy of the sessions folder is read,
    as atlas record does in the folder of an install."""
    with tempfile.TemporaryDirectory(prefix="client-live-record-") as copy:
        try:
            output_of(install, *COMPOSE, "cp", f"atlas-endpoint:{SAVED_SESSIONS}", copy)
        except subprocess.CalledProcessError:
            return []  # The endpoint makes the folder when it saves its first turn.
        return request_events(Path(copy) / "sessions", started, ended)


def stratum_result(row: dict, requests: list) -> dict:
    """The part of one stratum in result.json, from the row of its run and the saved request events. It names no task."""
    first_token = [
        event["first_token_ms"] for event in requests if "first_token_ms" in event
    ]
    reused = None
    if requests and all("reused_prompt_tokens" in event for event in requests):
        reused = sum(event["reused_prompt_tokens"] for event in requests)
    failures = []
    if row.get("status") != "ok":
        failures.append("The run has no row with the status ok.")
    if row.get("grade") != "pass":
        failures.append("The run did not deliver.")
    if not requests:
        failures.append("The endpoint saved no request of the run.")
    if not first_token:
        failures.append("No saved request has the time to the first token.")
    if reused is None:
        failures.append("A saved request has no count of reused prompt tokens.")
    return {
        "delivered": row.get("grade") == "pass",
        **{name: row.get(name) for name in ("status", "stop", "calls", "wall_s")},
        "requests": len(requests),
        "first_token_ms": statistics.median(first_token) if first_token else None,
        "reused_prompt_tokens": reused,
        "outcome": "failed" if failures else "passed",
        "failures": failures,
    }


def run_stratum(
    stratum: str, strata: dict, served: dict, install: Path, out: Path
) -> dict:
    """Run the task of one stratum with the Phase 0 driver through the endpoint of the install.
    The key goes to the driver only in its environment."""
    folder = out / "strata" / stratum
    folder.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(PHASE0), strata["suite"], "--arm", "B", "--no-engine-door",
        "--seeds", str(STRATA_SEED), "--tasks", strata["tasks"][stratum], "--out", str(folder),
        "--grader-image", strata["grader_image"], "--client-image", strata["client_image"],
        "--engine-url", f"http://127.0.0.1:{LIVE_ENGINE_PORT}",
        # The driver adds the route /v1/chat/completions to this address.
        "--endpoint-url", served["base_url"].removesuffix("/v1"),
        # A driver that is stopped does not remove its client container. The label lets this function find it.
        "--client-label", LIVE_PROJECT,
    ]  # fmt: skip
    key = Path(served["key_file"]).read_text(encoding="ascii").strip()
    started = time.time()
    timed_out = False
    # The output of the driver names the task, so it goes to a file beside the records and not to result.json.
    with open(folder.parent / f"{stratum}.log", "w", encoding="utf-8") as log:
        try:
            subprocess.run(
                command,
                env={**os.environ, "PHASE0_API_KEY": key},
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=STRATUM_SECONDS,
            )
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            label = f"label={LIVE_PROJECT}"
            ids = output_of(
                install, "docker", "ps", "--all", "--quiet", "--filter", label
            ).split()
            if ids:
                output_of(install, "docker", "rm", "--force", *ids)
    ended = time.time()
    rows = folder / "runs.jsonl"
    lines = rows.read_text(encoding="utf-8").splitlines() if rows.is_file() else []
    result = stratum_result(
        json.loads(lines[-1]) if lines else {}, saved_requests(install, started, ended)
    )
    if timed_out:
        result["failures"].insert(
            0, f"The run did not end in {STRATUM_SECONDS // 60} minutes."
        )
        result["outcome"] = "failed"
    return result


def live(
    settings: Path, images: str, cache: Path, out: Path, strata_file: Path | None = None
) -> int:
    strata = read_strata(strata_file) if strata_file else None
    # The end of a GPU booking sends SIGTERM. The exit runs the clean-up below, so the stack does not stay on the card.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    install = Path(tempfile.mkdtemp(prefix="client-live-"))
    prepare_install(install, settings, images)
    try:
        output_of(install, *ATLAS, "key", "--new")
        # Compose builds an image that is missing at the start, and this install has no source to build from.
        output_of(install, *COMPOSE, "pull", "--policy", "missing", *LIVE_IMAGES)
        served = json.loads(output_of(install, *ATLAS, "serve", "--detach", "--json"))
        result = {
            "endpoint_image": image_identity(install, images.format("atlas-proxy")),
            "engine": engine_identity(install),
            "refusal_without_key": refusal_without_key(served["base_url"]) or "passed",
            "clients": {},
        }
        for client in live_clients():
            result["clients"][client.name] = run_live_client(
                client,
                install,
                served["key_file"],
                LIVE_CLIENT_IMAGE,
                cache,
                out / client.name,
            )
        if strata:
            result["strata"] = {
                stratum: run_stratum(stratum, strata, served, install, out)
                for stratum in STRATA
            }
    finally:
        output_of(install, *COMPOSE, "down", "--volumes")
        shutil.rmtree(install)
    outcomes = [
        result["refusal_without_key"],
        *(client["outcome"] for client in result["clients"].values()),
        *(stratum["outcome"] for stratum in result.get("strata", {}).values()),
    ]
    passed = all(outcome == "passed" for outcome in outcomes)
    result["outcome"] = "passed" if passed else "failed"
    (out / "result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return 0 if passed else 1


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
    live_runner = commands.add_parser(
        "live",
        help="run the pinned OpenCode and Crush with the real engine (needs a card)",
    )
    live_runner.add_argument(
        "--settings",
        type=Path,
        required=True,
        help="the .env file with the model settings",
    )
    live_runner.add_argument(
        "--images",
        required=True,
        help="the name of the images, with {} for atlas-llama and atlas-proxy",
    )
    live_runner.add_argument(
        "--cache",
        type=Path,
        default=Path.home() / ".cache" / LIVE_PROJECT,
        help="the folder of the client archives",
    )
    live_runner.add_argument(
        "--out",
        type=Path,
        required=True,
        help="a new folder for the result and the request bodies",
    )
    live_runner.add_argument(
        "--strata",
        type=Path,
        help="a JSON file with a task of each stratum: run each with the Phase 0 driver after the clients",
    )
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.release, args.out)
    if args.command == "live":
        return live(args.settings, args.images, args.cache, args.out, args.strata)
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
