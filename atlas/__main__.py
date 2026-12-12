"""atlas — command-line entry point (console script and `python -m atlas`).

`atlas <subcommand>` dispatches to atlas.commands.<name>. Bare `atlas`
prints the state of the endpoint and the command list, and exits 0. It needs
no terminal and starts no program.
"""

import http.client
import os
import sys
import urllib.error
import urllib.request
from typing import List

_SUBCOMMAND_HELP = [
    ("init",    "first-run install wizard"),
    ("serve",   "start the endpoint and show its connection data"),
    ("key",     "show or replace the endpoint client key"),
    ("connect", "connect a coding client to the endpoint"),
    ("chat",    "send a test message with temporary file tools"),
    ("record",  "show the saved turns of an endpoint session"),
    ("doctor",  "install health diagnostic"),
    ("tier",    "hardware tier probe + runtime fit"),
    ("model",   "model registry: list/install/verify/remove"),
    ("onboard", "guided drop-in for a new model"),
    ("lens",    "Geometric Lens check/build/publish"),
    ("asa",     "ASA control-vector check/build/publish"),
    ("publish", "publish lens + ASA artifacts in one step"),
    ("bench",   "run benchmarks with live progress"),
    ("compose", "docker compose with ATLAS's compose files"),
    ("upgrade", "staged upgrade with auto-restore on failure"),
    ("rollback","return the deployment to a previous release"),
    ("diagnostics", "collect a filtered diagnostic bundle"),
    ("artifact", "verify / snapshot / roll back artifact bundles"),
    ("config",  "validate / migrate the .env configuration"),
    ("workspace", "show or move the directory ATLAS operates on"),
]

# Bare `atlas` only reports, so an endpoint that does not answer delays it by this much at most.
_READY_TIMEOUT_S = 3


def _print_usage(stream=None) -> None:
    out = stream or sys.stdout
    out.write("usage: atlas [subcommand] [args...]\n\n")
    out.write("Run `atlas` with no arguments for the endpoint state and this list.\n\n")
    out.write("subcommands:\n")
    for name, desc in _SUBCOMMAND_HELP:
        out.write(f"  {name:<8} {desc}\n")
    out.write("\n  --version     print the CLI version and exit\n")


def _dispatch_subcommand(name: str, argv: List[str]) -> int:
    if name == "compose":
        return _run_compose(argv)
    import importlib
    module = importlib.import_module(f"atlas.commands.{name}")
    return module.main(argv)


def _run_compose(argv: List[str]) -> int:
    """`atlas compose ...` — thin passthrough to `docker compose` with the
    project's compose file set (backend overlays included)."""
    import subprocess
    from atlas import compose as compose_config
    from atlas import env as cli_env
    atlas_dir = cli_env.atlas_root()
    if not os.path.isfile(os.path.join(atlas_dir, "docker-compose.yml")):
        print("atlas compose: no docker-compose.yml found — run from an "
              "ATLAS checkout.", file=sys.stderr)
        return 1
    try:
        cmd = compose_config.command(atlas_dir, argv)
    except FileNotFoundError as e:
        print(f"atlas compose: {e}", file=sys.stderr)
        return 1
    try:
        return subprocess.call(cmd, cwd=atlas_dir)
    except FileNotFoundError:
        print("atlas compose: docker not found on PATH.", file=sys.stderr)
        return 1


def _endpoint_state(url: str) -> str:
    """The answer to one GET of <url>/ready, with no retry."""
    # A plain opener: the global opener of main() would send the service token.
    try:
        with urllib.request.build_opener().open(url + "/ready", timeout=_READY_TIMEOUT_S):
            return "ready"
    except urllib.error.HTTPError as e:
        return f"not ready (HTTP {e.code})"
    except (OSError, ValueError, http.client.HTTPException):  # refused, timed out, bad address or no HTTP
        return "not reachable"


def _print_state() -> None:
    from atlas import env as cli_env
    state = _endpoint_state(cli_env.PROXY_URL)
    print(f"ATLAS endpoint {cli_env.PROXY_URL}: {state}")
    if state != "ready":
        print("Run `atlas doctor` to find the cause.")
    print()
    _print_usage()


def main():
    """Entry point.

    1. `atlas <subcommand> [...]` → subcommand dispatch (see _SUBCOMMAND_HELP)
    2. `atlas --help` / `--version` → usage or version, exit 0
    3. Any other argument → usage on stderr, exit 2
    4. Bare `atlas` → the endpoint state and the usage, exit 0
    """
    # Internal service auth: one global opener covers every urllib
    # call the CLI makes (proxy, llama, lens, v3, sandbox). No-op when
    # secrets/service-token doesn't exist.
    try:
        from atlas.token import install_urllib_opener
        install_urllib_opener()
    except Exception:  # noqa: S110
        pass  # auth is best-effort on the client side; servers enforce

    if len(sys.argv) > 1:
        first = sys.argv[1]
        known = {name for name, _ in _SUBCOMMAND_HELP}
        if first in ("--help", "-h"):
            _print_usage()
            sys.exit(0)
        if first in ("--version", "-V"):
            from atlas import __version__
            print(f"atlas {__version__}")
            sys.exit(0)
        if first in known:
            sys.exit(_dispatch_subcommand(first, sys.argv[2:]))
        kind = "option" if first.startswith("-") else "subcommand"
        print(f"atlas: unknown {kind} {first!r}\n", file=sys.stderr)
        _print_usage(sys.stderr)
        sys.exit(2)

    _print_state()
    sys.exit(0)


if __name__ == "__main__":
    main()
