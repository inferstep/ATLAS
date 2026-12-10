"""Scan public client recordings and their expected facts for private data."""

import hashlib
import json
import re

import pytest

from .test_no_committed_secrets import PATTERNS, REPO

FIXTURES = REPO / "tests" / "conformance"
HOME_PATH = re.compile(r"(?:/(?:home|Users|root)(?:/|\b)|\\+Users\\+|~[/\\])", re.IGNORECASE)
LOGIN = re.compile(
    r"""\b(?:user(?:[ _-]?name)?|login)["']?\s*[:=]\s*["']?[\w.-]+|\b[\w.-]+@[\w.-]+""",
    re.IGNORECASE,
)
API_KEY = re.compile(r"\b(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{12,}")
CREDENTIAL_FIELD = re.compile(
    r"""(?:\b|_)(?:api[_-]?key|token|password|secret)["']?\s*[:=]\s*["']?[^\s"',}]+"""
    r"|\bBearer\s+[\w.~+/=-]+", re.IGNORECASE,
)
# The hash keeps the login out of plain text. A dictionary search can still identify a short login.
CAPTURE_LOGIN_SHA256 = "1fd6227a465211891ddf2da7cd8b8f143097d5ebefa804e65afe3724ee127a20"


def private_detail(text):
    if HOME_PATH.search(text):
        return "home directory"
    if LOGIN.search(text):
        return "login name"
    for word in re.findall(r"[\w-]+", text.casefold()):
        if hashlib.sha256(word.encode()).hexdigest() == CAPTURE_LOGIN_SHA256:
            return "login name"
    if API_KEY.search(text) or CREDENTIAL_FIELD.search(text):
        return "credential"
    for label, pattern in PATTERNS.items():
        if pattern.search(text):
            return label
    return None


def test_conformance_fixtures_are_public():
    assert FIXTURES.is_dir()
    for path in FIXTURES.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(FIXTURES)
        if private_detail(relative.as_posix()):
            pytest.fail("A conformance fixture has private data in its filename")
        contents = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            contents += "\n" + str(json.loads(contents))  # Also check escaped paths and names.
        detail = private_detail(contents)
        if detail:
            pytest.fail(f"{relative} contains a {detail}")


@pytest.mark.parametrize(("sample", "detail"), [
    ("/home/example/notes", "home directory"),
    (r"C:\Users\example\notes", "home directory"),
    ('{"username": "example"}', "login name"),
    ("sk-" + "x" * 24, "credential"),
    ("Bearer " + "x" * 24, "credential"),
])
def test_private_detail_rejects_private_examples(sample, detail):
    assert private_detail(sample) == detail
