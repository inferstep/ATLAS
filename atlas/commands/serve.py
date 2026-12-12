"""Start the ATLAS endpoint and print the data that a coding client needs.

`atlas serve` starts the engine, the endpoint and the scratch sandbox with
Docker Compose. It reports success only when the endpoint is ready and accepts
the client key of this install. Then it shows one line for each client request
until Ctrl-C, which stops the three services. With --detach it returns instead,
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
import urllib.error
import urllib.request

from atlas import compose, endpoint_key
from atlas.commands import connect
from atlas.env import checkout_root

ENDPOINT = "atlas-endpoint"
SERVICES = ("llama-server", ENDPOINT, "scratch-sandbox")
# .env can select the reference client, so each Compose command names the profile of the endpoint.
PROFILE = ("--profile", "endpoint")
STOP_COMMAND = " ".join(("atlas compose", *PROFILE, "stop", *SERVICES))
LOGS_COMMAND = " ".join(("atlas compose", *PROFILE, "logs", ENDPOINT, "llama-server"))
# How the endpoint starts the message of a request line (services/proxy/internal/endpoint/request_log.go).
REQUEST_LINE = " INFO client request "
READY_TIMEOUT_S = 60
# The endpoint asks the engine two questions for the model list, with 5 s for each.
REPLY_TIMEOUT_S = 15
# The global opener sends the service token, and a proxy of the environment would see the client key.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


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
        _check_docker(root)
    except (connect.Stop, OSError, ValueError) as error:
        print(f"atlas serve: {error}", file=sys.stderr)
        return 1
    try:
        _start(root)
        _wait_until_ready(values[connect.BASE_URL])
        key = endpoint_key.read_key(endpoint_key.key_path(root))
        _print_connection(args, values, key, _context_limit(values, key))
        if args.detach:
            return 0
        _show_requests(root)
        raise connect.Stop("The log of the endpoint ended, so the endpoint stopped. Run `atlas serve` to start it "
                           f"again, or `{STOP_COMMAND}` to stop the other services.")
    except KeyboardInterrupt:
        _stop(root)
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
    return subprocess.run(compose.command(root, [*PROFILE, *args]), cwd=root, stdout=sys.stderr, check=False).returncode


def _start(root):
    if _run_compose(root, "up", "-d", *SERVICES) != 0:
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
                               f"run `{LOGS_COMMAND}`.")
        try:
            with OPENER.open(ready_url, timeout=remaining) as reply:
                if reply.status == 200:
                    return
        except (OSError, http.client.HTTPException):  # refused, timed out, no HTTP or a status such as 503
            pass
        time.sleep(0.5)


def _context_limit(values, key):
    """The context limit that the endpoint serves. Proves that the endpoint accepts the key."""
    request = urllib.request.Request(values[connect.BASE_URL] + "/models", headers={"Authorization": f"Bearer {key}"})
    try:
        with OPENER.open(request, timeout=REPLY_TIMEOUT_S) as reply:
            limit = json.load(reply)["data"][0]["meta"]["n_ctx"]
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise connect.Stop(f"The endpoint does not accept the key in {values[connect.KEY_PATH]}. The endpoint reads "
                               "this file as the user ATLAS_PROXY_UID in .env. Set ATLAS_PROXY_UID to the owner of the "
                               f"file ({os.getuid()}), then run `atlas serve` again.") from None
        raise connect.Stop(f"GET /v1/models gave HTTP {error.code}. To see the cause, run `{LOGS_COMMAND}`.") from None
    except (OSError, http.client.HTTPException):
        raise connect.Stop(f"GET /v1/models gave no answer. To see the cause, run `{LOGS_COMMAND}`.") from None
    except (ValueError, LookupError, TypeError):
        limit = None
    if type(limit) is not int or limit <= 0:
        raise connect.Stop(f"GET /v1/models gave no valid context limit. To see the cause, run `{LOGS_COMMAND}`.")
    return limit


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


def _show_requests(root):
    """Show each new request line of the endpoint until its log ends."""
    command = compose.command(root, [*PROFILE, "logs", "--follow", "--no-log-prefix", "--tail", "0", ENDPOINT])
    with subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, encoding="utf-8", errors="replace") as log:
        for line in log.stdout:
            if REQUEST_LINE in line:
                print(line, end="", file=sys.stderr, flush=True)
