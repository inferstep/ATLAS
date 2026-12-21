"""Check endpoint source and retired component names. Run from the repository root."""

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

# A capital can start a word in a Go identifier. The "zed" in "authorized" is part of a word.
CAMEL_EDGE = r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
CLIENT = re.compile(
    rf"(?:(?<![a-zA-Z])|{CAMEL_EDGE})"
    r"(?i:opencode|crush|goose|zed|qwen[ _-]?code|cline|aider|codex(?:[ _-]?cli)?)"
    rf"(?:(?![a-zA-Z])|{CAMEL_EDGE})"
)
RETIRED_NAMES = Path("scripts/ci/retired_names.txt")
# The canary plants a deleted package again on purpose, so its list names the path of that package.
CANARY_LIST = Path(".github/canary.json")
# These files record what the repository had, so they can name a retired part.
HISTORY = (
    "CHANGELOG.md", "docs/adr/", "docs/reports/", "docs/project/baseline-4.0.md",
    "docs/project/task-specification-4.0.md",
)
# Go lists source files by language. Profile data and test inputs have separate fields.
SOURCE_FIELDS = (
    "GoFiles", "CgoFiles", "IgnoredGoFiles", "CFiles", "CXXFiles", "MFiles",
    "HFiles", "FFiles", "SFiles", "SwigFiles", "SwigCXXFiles",
)


def endpoint_sources() -> Iterator[Path]:
    """Find source files in the endpoint and its transitive packages in this checkout."""
    root = Path.cwd()
    proxy = root / "services/proxy"
    packages = ["./internal/endpoint/..."]
    if (proxy / "cmd/atlas-endpoint").is_dir():
        packages.append("./cmd/atlas-endpoint")
    file_line = '{{range .%s}}{{$.Dir}}/{{.}}{{"\\n"}}{{end}}'
    fields = "".join(file_line % field for field in SOURCE_FIELDS)
    sources = subprocess.check_output(
        ["go", "list", "-deps", "-f", "{{if not .Standard}}" + fields + "{{end}}", *packages],
        cwd=proxy, text=True,
    )
    if not sources.strip():
        sys.exit("go list found no endpoint sources")
    for filename in sources.splitlines():
        path = Path(filename)
        if not path.is_relative_to(root) or path.name.endswith("_test.go"):
            continue
        if not path.resolve().is_relative_to(root):
            sys.exit(f"Endpoint source points outside the checkout: {path.relative_to(root)}")
        yield path.relative_to(root)


def client_matches() -> Iterator[str]:
    """Report each source line that names a client."""
    for path in endpoint_sources():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in CLIENT.finditer(line):
                yield f"{path}:{number}: client name {match.group()}"


def retired_matches() -> Iterator[str]:
    """Search tracked files except the history files, the retired names list and the canary list."""
    names = [line for line in RETIRED_NAMES.read_bytes().splitlines()
             if line and not line.startswith(b"#")]
    if not names:
        return
    tracked = subprocess.check_output(["git", "ls-files", "-z"])
    for filename in tracked.split(b"\0")[:-1]:
        path = Path(os.fsdecode(filename))
        if path in (RETIRED_NAMES, CANARY_LIST) or path.as_posix().startswith(HISTORY):
            continue
        contents = os.readlink(filename) if path.is_symlink() else path.read_bytes()
        for name in names:
            if name in contents:
                yield f"{path}: retired name {name.decode()}"


if __name__ == "__main__":
    try:
        findings = [*client_matches(), *retired_matches()]
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
    for finding in findings:
        print(finding)
    sys.exit(bool(findings))
