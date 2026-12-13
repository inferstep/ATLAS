"""Start the ATLAS endpoint and print the data that a coding client needs.

`atlas serve` starts the engine and the endpoint with Docker Compose. It reports success only when the endpoint is ready and accepts
the client key of this install. Then it shows one line for each client request
until Ctrl-C, which stops the two services. With --detach it returns instead,
and the services continue to run.
"""

import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import time

from atlas import compose, config_schema, endpoint_key
from atlas.commands import connect
from atlas.env import checkout_root

ENDPOINT = "atlas-endpoint"
V3 = "v3-service"
SERVICES = ("llama-server", ENDPOINT)
SERVICES_WITH_V3 = ("llama-server", ENDPOINT, V3)
# .env can select the reference client, so each Compose command names the profile of the endpoint.
PROFILE = ("--profile", "endpoint")
# Exact boolean spellings accepted by Go's strconv.ParseBool (atlas-endpoint/main.go).
_TRUE_VALUES = frozenset({"1", "t", "T", "true", "TRUE", "True"})
_FALSE_VALUES = frozenset({"0", "f", "F", "false", "FALSE", "False"})
# How the endpoint starts the message of a request line (services/proxy/internal/endpoint/request_log.go).
REQUEST_LINE = " INFO client request "
READY_TIMEOUT_S = 60


def candidates_enabled(root: str, environ=None) -> bool:
    """Return whether ATLAS_CANDIDATES is enabled, matching Go strconv.ParseBool."""
    raw = config_schema.resolve("ATLAS_CANDIDATES", compose.read_env_file(root), environ=environ)
    if not raw:
        return False
    if raw in _TRUE_VALUES:
        return True
    if raw in _FALSE_VALUES:
        return False
    raise ValueError(
        "ATLAS_CANDIDATES has an invalid value; set true, false, 1, 0, t, f, T, F, TRUE, FALSE, True, or False.")


def compose_env(environ=None):
    """Return an environment for Docker Compose with empty ATLAS_* values removed so `.env` applies."""
    source = os.environ if environ is None else environ
    return {key: value for key, value in source.items() if not (key.startswith("ATLAS_") and value == "")}


def services_for(root: str, environ=None):
    """Return the Docker Compose services that `atlas serve` manages for this install."""
    return SERVICES_WITH_V3 if candidates_enabled(root, environ=environ) else SERVICES


def _stop_command(services):
    return " ".join(("atlas compose", *PROFILE, "stop", *services))


STOP_COMMAND = _stop_command(SERVICES)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="atlas serve", description="Start the ATLAS endpoint.")
    parser.add_argument("--detach", action="store_true", help="return when the endpoint is ready, and keep it running")
    parser.add_argument("--json", action="store_true", help="print the connection data as one JSON object")
    args = parser.parse_args(argv)
    root = checkout_root(os.getcwd())
    if root is None:
        print("Run `atlas serve` from your ATLAS installation. Run `atlas init` to make one.", file=sys.stderr)
        return 1
    try:
        services = services_for(root)
        values = connect.connection_values(root)
        _check_docker(root)
    except KeyboardInterrupt:  # nothing is started, so there is nothing to stop
        return 130
    except (connect.Stop, OSError, ValueError) as error:
        print(f"atlas serve: {error}", file=sys.stderr)
        return 1
    try:
        _start(root, services)
        _wait_until_ready(values[connect.BASE_URL])
        key = endpoint_key.read_key(endpoint_key.key_path(root))
        context_limit = _context_limit(values, key)
        ready_at = time.time()  # A client can send its first request as soon as it reads the connection data.
        _print_connection(args, values, key, context_limit)
        if args.detach:
            return 0
        _show_requests(root, ready_at)
        raise connect.Stop("The log of the endpoint ended, so the endpoint stopped. Run `atlas serve` to start it "
                           f"again, or `{_stop_command(services)}` to stop the other services.")
    except KeyboardInterrupt:
        _stop(root, services)
        return 130
    except (connect.Stop, OSError, ValueError) as error:
        print(f"atlas serve: {error}", file=sys.stderr)
        return 1


def _check_docker(root):
    if shutil.which("docker") is None:
        raise connect.Stop("docker is not installed or not on PATH. Install Docker with Compose, "
                           "then run `atlas serve` again.")
    if compose.container_id(root, "atlas-proxy"):
        raise connect.Stop("The 3.x atlas-proxy container runs and uses the port of the endpoint. Stop it with "
                           "`atlas compose --profile reference-client stop atlas-proxy`, "
                           "then run `atlas serve` again.")


def _run_compose(root, *args):
    """Run Docker Compose with its output on the standard error, and return its exit code."""
    return subprocess.run(
        compose.command(root, [*PROFILE, *args]),
        cwd=root,
        env=compose_env(),
        stdout=sys.stderr,
        check=False,
    ).returncode


def _start(root, services=SERVICES):
    if _run_compose(root, "up", "-d", *services) != 0:
        raise connect.Stop("Docker Compose could not start the endpoint. Correct the cause that it shows above, "
                           "then run `atlas serve` again.")


def _stop(root, services=SERVICES):
    print("Stopping ATLAS.", file=sys.stderr)
    try:
        stopped = _run_compose(root, "stop", *services) == 0
    except KeyboardInterrupt:  # a second Ctrl-C
        stopped = False
    if not stopped:
        print(f"Some services can still run. To stop them, run `{_stop_command(services)}`.", file=sys.stderr)


def _wait_until_ready(base_url):
    ready_url = base_url.removesuffix("/v1") + "/ready"
    deadline = time.monotonic() + READY_TIMEOUT_S
    while True:
        # Also a request that gets no answer ends at the deadline.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise connect.Stop(f"The endpoint was not ready after {READY_TIMEOUT_S} s. To see the cause, "
                               f"run `{connect.LOGS_COMMAND}`.")
        try:
            with connect.OPENER.open(ready_url, timeout=remaining) as reply:
                if reply.status == 200:
                    return
        except (OSError, http.client.HTTPException):  # refused, timed out, no HTTP or a status such as 503
            pass
        time.sleep(0.5)


def _context_limit(values, key):
    try:
        return connect.context_limit(values, key)
    except connect.NoAnswer:  # it was ready a moment ago, so a new start is not the fix
        raise connect.Stop(f"GET /v1/models gave no answer. To see the cause, run `{connect.LOGS_COMMAND}`.") from None


def _print_connection(args, values, key, context_limit):
    base_url, key_file, model = (values[name] for name in (connect.BASE_URL, connect.KEY_PATH, connect.MODEL_ID))
    if args.json:
        print(json.dumps({"base_url": base_url, "key_file": key_file, "model": model, "context_limit": context_limit},
                         ensure_ascii=False), flush=True)
        return
    print("ATLAS is ready.\n")
    print(f"Base URL:      {base_url}")
    # Only a terminal shows the key, so that no pipe and no log file holds it.
    print(f"API key:       {key}" if sys.stdout.isatty() else f"API key file:  {key_file}")
    print(f"Model:         {model}")
    print(f"Context limit: {context_limit} tokens\n")
    print("To connect a coding client, run `atlas connect <client>`.", flush=True)


def _show_requests(root, since):
    """Show each request line of the endpoint from the Unix time `since` until its log ends."""
    command = compose.command(
        root, [*PROFILE, "logs", "--follow", "--no-log-prefix", "--since", f"{since:.6f}", ENDPOINT])
    with subprocess.Popen(
        command, cwd=root, env=compose_env(), stdout=subprocess.PIPE, encoding="utf-8", errors="replace"
    ) as log:
        for line in log.stdout:
            if REQUEST_LINE in line:
                print(line, end="", file=sys.stderr, flush=True)
