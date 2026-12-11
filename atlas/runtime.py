"""Docker /workspace binds of atlas-proxy and the sandbox.

`atlas workspace` reads the bind of each container and recreates both with a
new bind. See ISSUES.md PC-038, PC-189.
"""

import os
import shutil
import subprocess
import time
from typing import Optional

from atlas import compose as compose_config
from atlas import env as cli_env

# Shell env wins; otherwise the Docker .env's port keys drive the URL.
_ENV_VALUES = compose_config.read_env_file(cli_env.atlas_root())
PROXY_PORT = compose_config.service_port("proxy", values=_ENV_VALUES)
PROXY_URL = os.environ.get("ATLAS_PROXY_URL", f"http://localhost:{PROXY_PORT}")


def _check_url(url: str, timeout: int = 3) -> bool:
    """Check if a URL is reachable."""
    import urllib.request
    try:
        req = urllib.request.Request(f"{url}/health")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _docker_workspace_for(container: str) -> Optional[str]:
    """Return the host path bind-mounted to /workspace inside the named
    Docker container, or None if the container isn't running (or docker
    isn't on PATH). See ISSUES.md PC-038, PC-189.
    """
    if not shutil.which("docker"):
        return None
    try:
        result = subprocess.run(
            [
                "docker", "inspect", container,
                "--format",
                "{{range .Mounts}}{{if eq .Destination \"/workspace\"}}{{.Source}}{{end}}{{end}}",
            ],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode != 0:
            return None
        src = result.stdout.strip()
        return src if src else None
    except Exception:
        return None


def _compose_container(service: str, fallback: str) -> str:
    """Resolve a compose service's container via `docker compose ps -q`
    so non-default project names (COMPOSE_PROJECT_NAME, renamed checkout
    dirs) still work; fall back to the conventional name."""
    root = cli_env.atlas_root()
    return compose_config.container_id(root, service, fallback=fallback) or fallback


def _docker_proxy_workspace() -> Optional[str]:
    return _docker_workspace_for(
        _compose_container("atlas-proxy", "atlas-atlas-proxy-1"))


def _docker_sandbox_workspace() -> Optional[str]:
    return _docker_workspace_for(
        _compose_container("sandbox", "atlas-sandbox-1"))


def _recreate_docker_proxy(atlas_dir: str, project_dir: str) -> bool:
    """Recreate the Docker atlas-proxy AND sandbox containers with a new
    ATLAS_PROJECT_DIR bind. Both services mount ${ATLAS_PROJECT_DIR}:/workspace
    and MUST share the same host path — the agent loop reads files via the
    proxy and runs commands via the sandbox; if their /workspace binds drift,
    the model can read app.py through the proxy but `python app.py` in the
    sandbox 404s. Returns True when both are back up and healthy.
    See PC-038, PC-189.
    """
    if not atlas_dir:
        return False
    print(f"  Aligning proxy + sandbox workspace → {project_dir}")
    env = os.environ.copy()
    env["ATLAS_PROJECT_DIR"] = project_dir
    try:
        result = subprocess.run(
            compose_config.command(atlas_dir, [
                "up", "-d", "atlas-proxy", "sandbox",
                "--no-deps", "--no-build", "--force-recreate",
            ]),
            cwd=atlas_dir, env=env,
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode != 0:
            tail = (result.stderr or result.stdout)[:240]
            print(f"  Workspace recreate failed: {tail}")
            return False
        for _ in range(40):
            time.sleep(0.5)
            if _check_url(PROXY_URL, timeout=1):
                return True
        print("  Recreated but proxy not responding on health check")
        return False
    except Exception as e:
        print(f"  Recreate failed: {e}")
        return False
