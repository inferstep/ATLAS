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

from atlas import compose, endpoint_key
from atlas.commands import connect
from atlas.checkout import checkout_root

ENDPOINT = "atlas-endpoint"
SERVICES = ("llama-server", ENDPOINT)
# .env can select no profile, so each Compose command names the profile of the endpoint.
PROFILE = ("--profile", "endpoint")
# How the endpoint starts the message of a request line (services/proxy/internal/endpoint/request_log.go).
REQUEST_LINE = " INFO client request "
READY_TIMEOUT_S = 60


def compose_env(environ=None):
    """Return an environment for Docker Compose with empty ATLAS_* values removed so `.env` applies."""
    source = os.environ if environ is None else environ
    return {key: value for key, value in source.items() if not (key.startswith("ATLAS_") and value == "")}


STOP_COMMAND = " ".join(("atlas compose", *PROFILE, "stop", *SERVICES))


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
        values = connect.connection_values(root)
        _check_docker()
    except KeyboardInterrupt:  # nothing is started, so there is nothing to stop
        return 130
    except (connect.Stop, OSError, ValueError) as error:
        print(f"atlas serve: {error}", file=sys.stderr)
        return 1
    try:
        _start(root)
        _wait_until_ready(values[connect.BASE_URL])
        key = endpoint_key.read_key(endpoint_key.key_path(root))
        context_limit = _context_limit(values, key)
        ready_at = time.time()  # A client can send its first request as soon as it reads the connection data.
        _print_connection(args, values, key, context_limit)
        if args.detach:
            return 0
        _show_requests(root, ready_at)
        raise connect.Stop("The log of the endpoint ended, so the endpoint stopped. Run `atlas serve` to start it "
                           f"again, or `{STOP_COMMAND}` to stop the engine.")
    except KeyboardInterrupt:
        _stop(root)
        return 130
    except (connect.Stop, OSError, ValueError) as error:
        print(f"atlas serve: {error}", file=sys.stderr)
        return 1


def _check_docker():
    if shutil.which("docker") is None:
        raise connect.Stop("docker is not installed or not on PATH. Install Docker with Compose, "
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


def _start(root):
    # --remove-orphans removes a container of a 3.x service, which can hold the port of the endpoint.
    if _run_compose(root, "up", "-d", "--remove-orphans", *SERVICES) != 0:
        raise connect.Stop("Docker Compose could not start the endpoint. Correct the cause that it shows above, "
                           "then run `atlas serve` again.")


def _stop(root):
    print("Stopping ATLAS.", file=sys.stderr)
    try:
        stopped = _run_compose(root, "stop", *SERVICES) == 0
    except KeyboardInterrupt:  # a second Ctrl-C
        stopped = False
    if not stopped:
        print(f"Some services can still run. To stop them, run `{STOP_COMMAND}`.", file=sys.stderr)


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
