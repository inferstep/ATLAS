"""No runtime code of ATLAS asks the engine for token scores or reads them (ADR 0028).

The end-to-end tests check the requests that the endpoint, the V3 service and
`atlas chat` send. This check covers the code paths that those tests do not run.
It reads the source of the three runtime trees and finds:
- a score field as a string: "logprobs", "top_logprobs", "n_probs" or
  "completion_probabilities";
- a name with "logprob" in it: a reader such as `.logprobs` or
  `_parse_logprobs(...)`, or an opt-in such as `want_logprobs=True`;
- a positional opt-in: `chat_completion` with a ninth argument
  (`want_logprobs`), or `CandidateInfo` with a fourth argument (`logprobs`).
Comments and docstrings are not code, so the check does not read them.

Two dormant definitions stay: the optional helper `chat_completion` with its
parser `_parse_logprobs`, and the unused field `CandidateInfo.logprobs`.
tests/v3-service/stages/test_llm_chat_completion.py checks that the helper asks
for no scores by default. When runtime code starts to use the definitions, row 13
of the failure table and its event `verifier_off` come back (ADR 0028).
"""

import ast
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

RUNTIME_TREES = ["services/proxy", "services/v3-service", "atlas"]

SCORE_FIELDS = {"logprobs", "top_logprobs", "n_probs", "completion_probabilities"}

# The dormant definitions: (file, name of the function or class).
DORMANT = {
    ("services/v3-service/stages/llm_client.py", "chat_completion"),
    ("services/v3-service/stages/llm_client.py", "_parse_logprobs"),
    ("services/v3-service/stages/candidate_selection.py", "CandidateInfo"),
}


def tracked_files(suffix):
    out = subprocess.run(["git", "ls-files", "--", *RUNTIME_TREES], cwd=REPO,
                         capture_output=True, text=True, check=True)
    return [name for name in out.stdout.splitlines() if name.endswith(suffix)]


def is_score_name(name):
    return "logprob" in name.lower() or name.lower() in {"n_probs", "nprobs"}


def uses_scores(node):
    """True when the Python node asks for token scores, reads them or names them."""
    if isinstance(node, ast.Constant):
        return node.value in SCORE_FIELDS
    if isinstance(node, ast.Name):
        return is_score_name(node.id)
    if isinstance(node, ast.Attribute):
        return is_score_name(node.attr)
    if isinstance(node, ast.keyword):
        return node.arg is not None and is_score_name(node.arg)
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return is_score_name(node.name)
    if isinstance(node, ast.arg):
        return is_score_name(node.arg)
    if isinstance(node, ast.Call):
        called = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        return (called == "chat_completion" and len(node.args) >= 9) or (
            called == "CandidateInfo" and len(node.args) >= 4)
    return False


def python_score_code(path, source):
    """Return "path:line" for each use of token scores outside the dormant definitions."""
    tree = ast.parse(source)
    dormant_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and (path, node.name) in DORMANT:
            dormant_lines.update(range(node.lineno, node.end_lineno + 1))
    lines = {node.lineno for node in ast.walk(tree) if uses_scores(node)}
    return [f"{path}:{line}" for line in sorted(lines - dormant_lines)]


# A Go comment, string, raw string or rune. The first alternative that matches wins,
# so a // in a string stays in the string.
GO_TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:[^"\\\n]|\\.)*"|`[^`]*`|\'(?:[^\'\\\n]|\\.)*\'', re.S)
# A score field in quotes in a Go string: a field name, a JSON key or a struct tag.
GO_SCORE_STRING = re.compile(r'\\?["`](?:logprobs|top_logprobs|n_probs|completion_probabilities)\\?["`,]')
GO_SCORE_NAME = re.compile(r"logprob|n_?probs", re.I)


def go_score_code(path, source):
    """Return "path:line" for each score field or score name in Go code."""
    lines = set()
    code = []  # The source with each comment and string removed, so prose cannot match.
    last = 0
    for token in GO_TOKEN.finditer(source):
        text = token.group()
        code.append(source[last:token.start()] + "\n" * text.count("\n"))
        last = token.end()
        is_comment = text.startswith("/")
        if not is_comment and GO_SCORE_STRING.search(text):
            lines.add(source.count("\n", 0, token.start()) + 1)
    code.append(source[last:])
    for number, line in enumerate("".join(code).splitlines(), start=1):
        if GO_SCORE_NAME.search(line):
            lines.add(number)
    return [f"{path}:{line}" for line in sorted(lines)]


def test_no_runtime_python_asks_for_or_reads_token_scores():
    found = []
    for path in tracked_files(".py"):
        found += python_score_code(path, (REPO / path).read_text())
    assert found == [], f"runtime code uses token scores at {found}; restore row 13 and verifier_off (ADR 0028)"


def test_no_runtime_go_asks_for_or_reads_token_scores():
    found = []
    for path in tracked_files(".go"):
        if not path.endswith("_test.go"):
            found += go_score_code(path, (REPO / path).read_text())
    assert found == [], f"runtime code uses token scores at {found}; restore row 13 and verifier_off (ADR 0028)"


def test_the_check_finds_score_code_and_ignores_prose():
    python = '''
"""A docstring about logprobs, top_logprobs and n_probs."""
# A comment about want_logprobs=True.
body["logprobs"] = True
reply = chat_completion(url, want_logprobs=True)
scores = candidate.logprobs
reply = chat_completion(url, None, "system", None, 0.0, 100, None, False, True)
info = CandidateInfo(0, "code", True, [0.5])
'''
    assert python_score_code("example.py", python) == [
        "example.py:4", "example.py:5", "example.py:6", "example.py:7", "example.py:8"]

    # Only the dormant definition itself is skipped, not the rest of its file.
    helper = '''
def _parse_logprobs(data):
    return data["logprobs"]
scores = _parse_logprobs(reply)
'''
    assert python_score_code("services/v3-service/stages/llm_client.py", helper) == [
        "services/v3-service/stages/llm_client.py:4"]

    go = '''package example
// A comment about logprobs and n_probs.
/* A block about "logprobs". */
var text = "the engine gave no logprobs // not a comment"
type Request struct {
	TopLogprobs int `json:"top_logprobs,omitempty"`
}
var field = "n_probs"
var body = `{"logprobs":true}`
'''
    assert go_score_code("example.go", go) == ["example.go:6", "example.go:8", "example.go:9"]
