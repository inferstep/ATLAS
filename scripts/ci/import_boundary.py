"""Check that the endpoint command does not use the packages of the 3.x agent loop. Run from the repository root.

Part 6, section 6.5 of the 4.0 plan: no package that cmd/atlas-endpoint uses can import the agent loop
(internal/app) or the packages of its tools and its workspace.
"""

import subprocess
import sys

FORBIDDEN = ("internal/app", "internal/workspacefs", "internal/assetlint", "internal/projectcontext")
# One line for each package of this module that the command uses: the module path and the package path.
MODULE_PACKAGES = "{{if .Module}}{{if .Module.Main}}{{.Module.Path}} {{.ImportPath}}{{end}}{{end}}"


def forbidden_packages() -> list[str]:
    # The check reads only imports. -buildvcs=false stops Go from reading the state of a .git folder above the module.
    result = subprocess.run(
        ["go", "list", "-buildvcs=false", "-deps", "-f", MODULE_PACKAGES, "./cmd/atlas-endpoint"],
        cwd="services/proxy", capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        sys.exit(result.stderr.strip() or f"go list failed with exit status {result.returncode}")
    found = []
    for line in result.stdout.splitlines():
        module, package = line.split()
        if package.removeprefix(module + "/") in FORBIDDEN:
            found.append(package)
    return found


if __name__ == "__main__":
    found = forbidden_packages()
    for package in found:
        print(f"cmd/atlas-endpoint depends on {package}. The endpoint must not use the 3.x agent loop.")
    sys.exit(bool(found))
