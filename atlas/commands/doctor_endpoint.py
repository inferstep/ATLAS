"""The checks of `atlas doctor` for an install that `atlas serve` started.

Such an install runs the engine and the endpoint, and a
coding client connects with the client key of the install. The checks for the
3.x reference client are in atlas/commands/doctor.py. No result holds the key.
"""

import errno
import http.client
import json
import os
import shlex
import urllib.error
from typing import Callable, Dict, List

from atlas import compose, endpoint_key
from atlas.commands import connect, doctor, serve
from atlas.commands.doctor import CheckResult

START = "Run `atlas serve`."
SEE_LOGS = f"To see the cause, run `{connect.LOGS_COMMAND}`."
V3_HEALTH_CHECK = "health/v3"
V3_LOGS_COMMAND = "atlas compose --profile endpoint logs v3-service"
SEE_V3_LOGS = f"To see the cause, run `{V3_LOGS_COMMAND}`."
READY_TIMEOUT_S = 5


def is_endpoint_install(services: List[Dict]) -> bool:
    """True for an install that `atlas serve` started.

    Docker Compose lists the endpoint container and no container of the 3.x proxy. Or the endpoint
    container runs and a container of the 3.x proxy is left, but does not run: `atlas serve` tells a
    3.x user to stop that container, and a stop keeps it in the list.
    """
    names = {service.get("Service") for service in services}
    running = {service.get("Service") for service in services if service.get("State") == "running"}
    if "atlas-proxy" not in names:
        return serve.ENDPOINT in names
    return serve.ENDPOINT in running and "atlas-proxy" not in running


def check_containers(services: List[Dict], expected=serve.SERVICES) -> List[CheckResult]:
    """The state of each container that `atlas serve` starts. A failure names the command that starts it."""
    results = doctor.check_containers(services, start_hint="atlas serve", expected=expected)
    for result in results:
        if result.status == "fail":
            # atlas serve does not start a running container again.
            hint = START
            if result.message.startswith("running/"):
                service = result.name.removeprefix("container/")
                hint = f"To see the cause, run `atlas compose --profile endpoint logs {service}`."
            result.detail = f"{result.detail} {hint}".strip()
    return results


def check_engine() -> CheckResult:
    answered, body = doctor._http_get(f"{doctor.LLAMA_URL}/health")
    if answered:
        return CheckResult("health/llama", "pass", "ok")
    return CheckResult("health/llama", "fail", "endpoint unreachable", f"{body[:200]}\n{SEE_LOGS}")


def check_v3(atlas_root: str) -> CheckResult:
    url = f"http://127.0.0.1:{compose.service_port('v3', atlas_root=atlas_root)}/health"
    try:
        with connect.OPENER.open(url, timeout=READY_TIMEOUT_S) as reply:
            if reply.status == 200:
                return CheckResult(V3_HEALTH_CHECK, "pass", "ok")
            return CheckResult(V3_HEALTH_CHECK, "fail", f"GET {url} gave HTTP {reply.status}.", SEE_V3_LOGS)
    except urllib.error.HTTPError as error:
        return CheckResult(V3_HEALTH_CHECK, "fail", f"GET {url} gave HTTP {error.code}.", SEE_V3_LOGS)
    except (OSError, http.client.HTTPException):
        return CheckResult(V3_HEALTH_CHECK, "fail", f"GET {url} gave no answer.", START)


def check_ready(atlas_root: str) -> CheckResult:
    # The same address as connect.connection_values gives. That function needs a valid key file.
    url = f"http://127.0.0.1:{compose.service_port('proxy', atlas_root=atlas_root)}/ready"
    try:
        with connect.OPENER.open(url, timeout=READY_TIMEOUT_S):
            return CheckResult("endpoint_ready", "pass", f"GET {url} gave HTTP 200.")
    except urllib.error.HTTPError as error:
        return CheckResult("endpoint_ready", "fail", f"GET {url} gave HTTP {error.code}.", SEE_LOGS)
    except (OSError, http.client.HTTPException):
        return CheckResult("endpoint_ready", "fail", f"GET {url} gave no answer.", START)


def check_key(atlas_root: str, endpoint_is_ready: bool) -> CheckResult:
    """The key file is private and valid, and the endpoint accepts its key. Each failure names the fix."""
    path = endpoint_key.key_path(atlas_root)
    try:
        values = connect.connection_values(atlas_root)
        key = endpoint_key.read_key(path)
        if not endpoint_is_ready:
            # A request that gets no answer tells nothing about the key.
            return CheckResult("endpoint_key", "skip", f"The key file {path} is valid. The endpoint did not "
                               "get the key, because endpoint_ready failed.")
        connect.context_limit(values, key)
    except PermissionError as error:
        # EACCES comes from the operating system: another user owns the key file or its folder.
        # endpoint_key raises a wrong mode with no errno, and its message names the fix. A non-POSIX host has no uid.
        if error.errno == errno.EACCES and hasattr(os, "getuid"):
            owner_fix = (f"Another user owns the key file or its folder. Run `sudo chown -R {os.getuid()} "
                         f"{shlex.quote(str(path.parent))}`.")
            return CheckResult("endpoint_key", "fail", str(error), owner_fix)
        return CheckResult("endpoint_key", "fail", str(error))
    except (connect.Stop, OSError, ValueError) as error:
        return CheckResult("endpoint_key", "fail", str(error))
    return CheckResult("endpoint_key", "pass", f"The endpoint accepts the key in {path}.")


def check_session_store(atlas_root: str) -> CheckResult:
    """The state of the session store, from GET /health of the endpoint. That route needs no key.

    The endpoint answers without its session store, so store_off is a warning and not a failure.
    """
    url = f"http://127.0.0.1:{compose.service_port('proxy', atlas_root=atlas_root)}/health"
    try:
        with connect.OPENER.open(url, timeout=READY_TIMEOUT_S) as reply:
            status, body = reply.status, reply.read(4096)
    except urllib.error.HTTPError as error:
        return CheckResult("session_store", "fail", f"GET {url} gave HTTP {error.code}.", SEE_LOGS)
    except (OSError, http.client.HTTPException):
        return CheckResult("session_store", "skip", f"GET {url} gave no answer.")
    if status != 200:
        return CheckResult("session_store", "fail", f"GET {url} gave HTTP {status}.", SEE_LOGS)
    try:
        state = json.loads(body).get("session_store")
    except (ValueError, AttributeError):
        state = None
    if state == "ok":
        return CheckResult("session_store", "pass", "The endpoint can save conversations.")
    if state == "store_off":
        return CheckResult("session_store", "warn", "store_off: the endpoint answers, but does not save conversations.",
                           "Free disk space, or give the user of the endpoint container write access to its data "
                           "volume. The next turn that saves clears store_off. " + SEE_LOGS)
    return CheckResult("session_store", "fail", f"GET {url} gave no known session_store value.", SEE_LOGS)


def run_checks(add: Callable[[CheckResult], None], atlas_root: str, services: List[Dict]) -> None:
    """Run each check of an endpoint install in order, after the host checks. add records a result."""
    try:
        expected = serve.services_for(atlas_root)
    except ValueError as error:
        add(CheckResult("candidates_config", "fail", str(error),
                        "Set ATLAS_CANDIDATES to true or false in .env or the shell environment."))
        expected = serve.SERVICES
    for result in check_containers(services, expected=expected):
        add(result)
    add(check_engine())
    if serve.V3 in expected:
        add(check_v3(atlas_root))
    ready = check_ready(atlas_root)
    add(ready)
    add(check_key(atlas_root, ready.status == "pass"))
    add(check_session_store(atlas_root))
    add(doctor.check_model_file(atlas_root))
    add(doctor.check_image_skew(services))
