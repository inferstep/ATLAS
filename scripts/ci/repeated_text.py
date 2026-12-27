#!/usr/bin/env python3
"""Find the texts that a change repeats in a Python file, before SonarQube Cloud does.

Rule python:S1192 of SonarQube Cloud reports a text that occurs three or more
times in one file, and the finding stops the merge. This check counts texts
under the conditions of the public rule source (SonarSource/sonar-python,
StringLiteralDuplicationCheck.java). It reports a repeated text only when the
change adds or edits one of its places.

Usage: repeated_text.py --base <commit>   (from the root of the repository)

Exit status: 0 with no finding, 1 with findings, 2 when Git cannot read the change.
"""
from __future__ import annotations

import argparse
import ast
import io
import re
import subprocess
import sys
import tokenize
from collections import defaultdict
from collections.abc import Iterator
from fnmatch import fnmatchcase
from pathlib import Path

RULE = "python:S1192"
SONAR_SETTINGS = Path("sonar-project.properties")
EXCEPTIONS = "sonar.issue.ignore.multicriteria"
MINIMUM_LENGTH = 5
MINIMUM_COUNT = 3
# The rule ignores one word, a format such as "%Y-%m-%d", and a colour.
IGNORED_VALUE = re.compile(r"[_\-a-zA-Z0-9]+|[0-9{} .\-_%:dfrsymhYMHS<>]+|#[0-9a-fA-F]{6}")
# The parts of a syntax node in which the rule counts no text: type annotations, decorators and case patterns.
IGNORED_FIELDS = ("annotation", "returns", "decorator_list", "pattern")
HUNK = re.compile(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def git(*args: str) -> str:
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], capture_output=True, check=True,
                          encoding="utf-8", errors="replace").stdout


def changed_lines(base: str) -> dict[str, set[int]]:
    """The added and edited lines of each changed Python file, by its path."""
    changed: dict[str, set[int]] = defaultdict(set)
    path = ""
    # Unlike `git diff`, `git diff-index` does not read the user's settings for the form of a diff.
    # -M keeps the old lines of a renamed file out of the change, and --diff-filter=d leaves out deleted files.
    diff = git("diff-index", "-p", "-U0", "-M", "--diff-filter=d", "--end-of-options", base, "--", "*.py")
    for line in diff.split("\n"):
        hunk = HUNK.match(line)
        if line.startswith("+++ b/"):
            path = line[len("+++ b/"):].rstrip("\t")
        elif hunk:
            start, count = int(hunk[1]), int(hunk[2] or 1)
            changed[path].update(range(start, start + count))
    for path in git("ls-files", "-z", "--others", "--exclude-standard", "--", "*.py").split("\0")[:-1]:
        changed[path].update(range(1, len(Path(path).read_bytes().splitlines()) + 1))
    return changed


def skipped_paths() -> list[str]:
    """The path patterns that sonar-project.properties takes out of the analysis or out of this rule."""
    lines = SONAR_SETTINGS.read_text(encoding="utf-8").splitlines()
    settings = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    patterns = settings.get("sonar.exclusions", "").split(",")
    for name in settings.get(EXCEPTIONS, "").split(","):
        if settings.get(f"{EXCEPTIONS}.{name}.ruleKey") == RULE:
            patterns.append(settings[f"{EXCEPTIONS}.{name}.resourceKey"])
    return patterns


def is_text(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes))


def counted_children(node: ast.AST) -> Iterator[ast.AST]:
    for field, value in ast.iter_fields(node):
        if field not in IGNORED_FIELDS:
            children = value if isinstance(value, list) else [value]
            yield from (child for child in children if isinstance(child, ast.AST))


def texts(node: ast.AST) -> Iterator[ast.Constant]:
    """Each text in the code, without the places that the rule leaves out."""
    if is_text(node):
        yield node
        return
    is_docstring = isinstance(node, ast.Expr) and is_text(node.value)
    if is_docstring or isinstance(node, ast.JoinedStr):  # JoinedStr is an f-string
        return
    for child in counted_children(node):
        yield from texts(child)


def is_counted(value: str | bytes) -> bool:
    text = value.decode("latin-1") if isinstance(value, bytes) else value
    return len(text) >= MINIMUM_LENGTH and not IGNORED_VALUE.fullmatch(text)


def as_written(source: str, node: ast.Constant) -> str:
    """The text with its prefix and quotes. Adjacent texts lose the space and the line ends between them."""
    # The brackets let adjacent texts stand on more than one line.
    segment = f"({ast.get_source_segment(source, node)})"
    tokens = tokenize.generate_tokens(io.StringIO(segment).readline)
    return "".join(token.string for token in tokens if token.type == tokenize.STRING)


def findings(path: str, changed: set[int]) -> Iterator[str]:
    """One line for each repeated text of the file that has a place on a changed line."""
    try:
        with tokenize.open(path) as file:
            source = file.read()
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return  # The gate python-compile reports a file that does not parse.
    places = defaultdict(list)
    for node in texts(tree):
        if is_counted(node.value):
            places[as_written(source, node)].append(node)
    for text, nodes in places.items():
        touched = any(changed.intersection(range(node.lineno, node.end_lineno + 1)) for node in nodes)
        if len(nodes) >= MINIMUM_COUNT and touched:
            lines = sorted(node.lineno for node in nodes)
            shown = text.replace("\n", "\\n")
            yield f"{path}:{lines[0]}: {shown} occurs {len(lines)} times (lines {', '.join(map(str, lines))})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", required=True, help="commit that the working tree is compared with")
    base = parser.parse_args().base
    try:
        changed = changed_lines(base)
    except subprocess.CalledProcessError as error:
        print(f"repeated_text: Git cannot read the change against {base!r}: {error.stderr.strip()}", file=sys.stderr)
        return 2
    skipped = skipped_paths()
    found = [finding for path, lines in sorted(changed.items())
             if not Path(path).name.startswith("test") and not any(fnmatchcase(path, pattern) for pattern in skipped)
             for finding in findings(path, lines)]
    print("\n".join(found) or "repeated_text: nothing found")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
