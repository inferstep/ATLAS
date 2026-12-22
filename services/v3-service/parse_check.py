"""The parse check of POST /internal/parse_check and of a request with first_reply or turn.

V3 runs no code of such a request and sends nothing to the sandbox. It
parses a Python candidate in its own process with the built-in compile,
which runs nothing. It has no parser for another language, so a candidate in
another language is not checked.
"""
import warnings
from pathlib import Path
from typing import Tuple

# compile prints a warning with the file name and a source line, for example for the escape "\d". The log must hold neither.
# The filter is for the whole process, because warnings.catch_warnings is not safe for threads.
warnings.filterwarnings("ignore", category=SyntaxWarning)

PASSED = "passed"
FAILED = "failed"
NOT_CHECKED = "not_checked"

# The same suffixes that run_steps._smoke_language reads as Python.
_PYTHON_SUFFIXES = (".py", ".pyw", ".pyi")


def parse_check(file_path: str, code: str) -> Tuple[str, str]:
    """Parse one candidate. Returns (status, error text).

    The status is PASSED or FAILED for Python, and NOT_CHECKED for each
    other language. A request that names no file is a Python task. The error
    text is empty unless the status is FAILED.
    """
    if file_path and Path(file_path).suffix.lower() not in _PYTHON_SUFFIXES:
        return NOT_CHECKED, ""
    name = Path(file_path).name if file_path else "<candidate>"
    try:
        # Python skips a byte order mark at the start of a file, but not in a string.
        compile(code.removeprefix("\ufeff"), name, "exec")
    except SyntaxError as error:
        return FAILED, f'File "{name}", line {error.lineno}\n{type(error).__name__}: {error.msg}'
    except (ValueError, RecursionError, MemoryError) as error:
        # compile raises these for a null byte and for code that nests too deeply.
        return FAILED, f'File "{name}"\n{type(error).__name__}: {error}'
    return PASSED, ""


def evidence(file_path: str, code: str) -> dict:
    """The verification evidence of one candidate: what the parse check
    showed, and that nothing ran the code."""
    status, error = parse_check(file_path, code)
    return {"verifier": "parse_check", "status": status, "executed": False, "stderr": error}


def as_run(file_path: str):
    """The parse check in the call shape of a sandbox run, for the Refinement
    Loop: (code, test_input) gives (passed, stdout, stderr)."""
    def check(code, _test_input=""):
        status, error = parse_check(file_path, code)
        return status != FAILED, "", error
    return check
