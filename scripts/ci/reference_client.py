"""Say whether a change touches the 3.x reference client, so that CI runs its suites only then. Run from the repository root.

Part 6, section 6.8 of the 4.0 plan: the reference-client suites run only when files of the reference client change.

Usage: reference_client.py            in a GitHub Actions job: write `changed` and `e2e_ignore` to GITHUB_OUTPUT
       reference_client.py --check    fail when a file that the proxy of the reference client is built from is not listed
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from change_base import NotTheExpectedCheckout, base_of

# The end-to-end files that start the 3.x proxy.
E2E_FILES = (
    "tests/e2e/test_acceptance.py",
    "tests/e2e/test_events_live.py",
    "tests/e2e/test_service_auth.py",
    "tests/e2e/test_tui_automatic_delivery.py",
    "tests/e2e/test_v3_lens_acceptance.py",
)
# An entry that ends in / is a folder. Each other entry is one file.
REFERENCE_PATHS = E2E_FILES + (
    "services/proxy/main.go",
    "services/proxy/go.mod",
    "services/proxy/go.sum",
    "services/proxy/internal/app/",
    "services/proxy/internal/assetlint/",
    "services/proxy/internal/events/",
    "services/proxy/internal/fencing/",
    "services/proxy/internal/logsafe/",
    "services/proxy/internal/memoryenvelope/",
    "services/proxy/internal/projectcontext/",
    "services/proxy/internal/shadowcapture/",
    "services/proxy/internal/shellcmd/",
    "services/proxy/internal/taskcontract/",
    "services/proxy/internal/turnpolicy/",
    "services/proxy/internal/v3client/",
    "services/proxy/internal/wire/",
    "services/proxy/internal/workspacefs/",
    "clients/tui/",
    "services/sandbox/",
    "services/v3-service/",
    "tests/replay/",
    "tests/e2e/conftest.py",
    "tests/infrastructure/test_control_plane.py",
    "tests/infrastructure/test_tui_commands.py",
    "tests/infrastructure/test_tui_render.py",
    # Files outside those folders that the reference tests read.
    "atlas/debug_format.schema.json",
    "atlas/events.py",
    "docker-compose.yml",
    "pyproject.toml",
    "scripts/ci/smoke_result.py",
    "scripts/eval/e2e-reliability.py",
    "scripts/fixtures/",
    "tests/atlas/event_harness.py",
    "tests/conftest.py",
    # What runs the suites.
    ".github/requirements/ci.txt",
    ".github/workflows/replay.yml",
    ".github/workflows/test.yml",
    "scripts/ci/production-readiness.py",
    "scripts/ci/reference_client.py",
    "scripts/tests_counted.py",
)
# One line for each file of each package of this module that the proxy uses: its tests and its embedded files too.
FILE_FIELDS = ("GoFiles", "IgnoredGoFiles", "TestGoFiles", "XTestGoFiles", "EmbedFiles", "TestEmbedFiles", "XTestEmbedFiles")
PACKAGE_FILES = "".join("{{range .%s}}{{$.Dir}}/{{.}}\n{{end}}" % field for field in FILE_FIELDS)
MODULE_FILES = "{{if .Module}}{{if .Module.Main}}" + PACKAGE_FILES + "{{end}}{{end}}"


def is_listed(path: str) -> bool:
    return any(path.startswith(entry) if entry.endswith("/") else path == entry for entry in REFERENCE_PATHS)


def is_changed() -> bool:
    """Whether the change of this job touches the reference client. A run that is not for one change always does."""
    event = os.environ["GITHUB_EVENT_NAME"]
    if event not in ("pull_request", "merge_group"):
        return True
    payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    try:
        base = base_of(Path.cwd(), event, payload)
    except NotTheExpectedCheckout as error:
        sys.exit(f"FAIL reference client: {error}")
    # --no-renames names both ends of a move, so a file that leaves the reference client counts.
    names = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"],
                           capture_output=True, text=True, check=True).stdout
    return any(is_listed(path) for path in names.split("\0"))


def unlisted_files() -> list[str]:
    result = subprocess.run(["go", "list", "-deps", "-f", MODULE_FILES, "."],
                            cwd="services/proxy", capture_output=True, text=True, check=False)
    if result.returncode != 0:
        sys.exit(result.stderr.strip() or f"go list failed with exit status {result.returncode}")
    files = [Path(line).relative_to(Path.cwd()).as_posix() for line in result.stdout.splitlines() if line]
    return [path for path in files if not is_listed(path)]


def main() -> int:
    if sys.argv[1:] == ["--check"]:
        unlisted = unlisted_files()
        for path in unlisted:
            print(f"{path} is part of the reference client, and no entry of REFERENCE_PATHS in "
                  "scripts/ci/reference_client.py names it. Fix: add the file or its folder there.")
        return int(bool(unlisted))
    changed = is_changed()
    e2e_ignore = "" if changed else " ".join(f"--ignore={path}" for path in E2E_FILES)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"changed={str(changed).lower()}\ne2e_ignore={e2e_ignore}\n")
    print("The reference-client suites run." if changed else
          "The change touches no file of the reference client, so its suites do not run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
