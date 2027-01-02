"""Check that the core and the interfaces in clients/ do not need each other. Run from the repository root.

Part 2a, section 2a.3, rule 4 of the 4.0 plan, in two directions:
1. No file in clients/ imports code of the core.
2. The endpoint and the commands build, install, pass their tests and run from a tree without clients/.
"""

import http.client
import http.server
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

# A string can hold //, as a URL does. So the pattern takes each string whole, and only the comments go.
STRING_OR_COMMENT = re.compile(
    r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*.*?\*/""", re.DOTALL)

# In each pattern below, group 1 is the name or the path that the file uses.
# In Go, each import stands before the first declaration, and no other string does.
GO_DECLARATION = re.compile(r"^(?:const|func|type|var)\b", re.MULTILINE)
GO_IMPORT = re.compile(r'["`]([^"`\n]+)["`]')
GO_MOD_WORD = re.compile(r'([^\s"]+)')
SCRIPT_IMPORT = re.compile(r"""\b(?:from|import|require)\b\s*(?:\(\s*)?['"`](\.[^'"`\n]*)['"`]""")
BUILD_FILE_PATH = re.compile(r"([\w@.*/${}-]*\.\.[\w@.*/${}-]*)")

SCRIPT_SUFFIXES = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"}
BUILD_FILE = re.compile(r"tsconfig.*\.json|package\.json|esbuild\.js|.*\.gradle\.kts")


def git_files(root: Path, pattern: str) -> list[Path]:
    """The tracked files and the new files that Git does not ignore, relative to the root."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", pattern],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout
    return [Path(name) for name in listed.split("\0") if name and (root / name).is_file()]


def blank_comments(text: str) -> str:
    """The text with each comment as spaces, so that each line keeps its number."""
    return STRING_OR_COMMENT.sub(
        lambda found: re.sub(r"[^\n]", " ", found[0]) if found[0].startswith("/") else found[0], text)


def leaves_clients(file: Path, target: str) -> bool:
    # In a build file, a variable such as $rootDir stands for the folder of that file.
    target = re.sub(r"\$\{[^}]*\}|\$\w+", ".", target)
    return not f"{os.path.normpath(file.parent / target)}/".startswith("clients/")


# shortcut: this reads text with patterns and not with a parser, so it does not see a path that a build file
# puts together from parts. Use the parser of the language when a client needs such a path.
def uses_of_core_code(file: Path, text: str, core_modules: list[str]) -> list[re.Match]:
    """Each import of core code in one file of clients/, and each path of a build file that leaves clients/."""
    def is_core_module(name: str) -> bool:
        return any(f"{name}/".startswith(f"{module}/") for module in core_modules)

    if file.suffix == ".go":
        imports = GO_DECLARATION.split(text, maxsplit=1)[0]
        return [found for found in GO_IMPORT.finditer(imports) if is_core_module(found[1])]
    if file.name == "go.mod":
        return [found for found in GO_MOD_WORD.finditer(text) if is_core_module(found[1])
                or (found[1].startswith((".", "/")) and leaves_clients(file, found[1]))]
    if BUILD_FILE.fullmatch(file.name):
        return [found for found in BUILD_FILE_PATH.finditer(text) if leaves_clients(file, found[1])]
    if file.suffix in SCRIPT_SUFFIXES:
        return [found for found in SCRIPT_IMPORT.finditer(text) if leaves_clients(file, found[1])]
    return []


def core_code_in_clients(root: Path) -> list[str]:
    """Direction one: each use of core code in clients/, with its file and line."""
    core_modules = []
    for file in git_files(root, "*go.mod"):
        if file.parts[0] != "clients":
            core_modules += re.findall(r"^module\s+(\S+)", (root / file).read_text(encoding="utf-8"), re.MULTILINE)
    client_files = git_files(root, "clients")
    if not core_modules or not client_files:
        sys.exit("No Go module of the core, or no file in clients/, was found. Run from the root of a full checkout.")

    findings = []
    for file in client_files:
        text = blank_comments((root / file).read_text(encoding="utf-8", errors="replace"))
        for found in uses_of_core_code(file, text, core_modules):
            line = text.count("\n", 0, found.start(1)) + 1
            findings.append(f"{file}:{line}: uses core code: {found[1]}")
    return findings


def run(*command, **options) -> subprocess.CompletedProcess:
    print("$", *command, flush=True)
    result = subprocess.run(command, check=False, **options)
    if result.returncode != 0:
        sys.exit(f"Exit status {result.returncode}: {' '.join(map(str, command))}")
    return result


def build_install_and_test_without_clients(tree: Path, gobin: Path, venv: Path) -> None:
    """Direction two: the endpoint and the commands need no file of clients/."""
    run("git", "rm", "-r", "--quiet", "clients", cwd=tree)
    if (tree / "clients").exists():
        sys.exit("The tree still has the folder clients/.")

    proxy = tree / "services/proxy"
    run("go", "build", "./...", cwd=proxy)
    run("go", "vet", "./...", cwd=proxy)
    run("go", "install", "./cmd/atlas-endpoint", cwd=proxy, env={**os.environ, "GOBIN": str(gobin)})
    endpoint_packages = run(
        "go", "list", "-deps", "-f", "{{if .Module}}{{if .Module.Main}}{{.ImportPath}}{{end}}{{end}}",
        "./cmd/atlas-endpoint", cwd=proxy, stdout=subprocess.PIPE, text=True,
    ).stdout.split()
    run("go", "test", "-count=1", *endpoint_packages, cwd=proxy)

    python = venv / "bin/python"
    run(sys.executable, "-m", "venv", venv)
    run(python, "-m", "pip", "install", "--quiet", "--require-hashes", "-r", tree / ".github/requirements/ci.txt")
    run(python, "-m", "pip", "install", "--quiet", "--no-deps", "--no-build-isolation", tree)
    # The tests in clients/ compare the core with a client, so they need the full tree. The tests in docs/ are not
    # tests of the endpoint or the commands. The job `pytest (tests/contracts)` runs both folders on the full tree.
    run(python, "-m", "pytest", "-q", "tests/atlas", "tests/contracts",
        "--ignore=tests/contracts/clients", "--ignore=tests/contracts/docs", cwd=tree)


class FakeEngine(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()


def smoke_test_installed_commands(folder: Path, endpoint: Path, venv: Path) -> None:
    """Start the installed endpoint in front of a fake engine, then run the installed `atlas` with no terminal."""
    key_file = folder / "endpoint-key"
    key_file.write_text("interfaces-absent-key", encoding="utf-8")
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    url = f"http://127.0.0.1:{port}"

    engine = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    process = subprocess.Popen([endpoint], cwd=folder, env={
        **os.environ, "ATLAS_INFERENCE_URL": f"http://127.0.0.1:{engine.server_port}",
        "ATLAS_ENDPOINT_KEY_FILE": str(key_file), "ATLAS_PROXY_HOST": "127.0.0.1", "ATLAS_PROXY_PORT": str(port)})
    try:
        version = json.loads(get_when_it_listens(process, port, "/version"))
        # -I: Python reads the installed package and not a folder of the same name.
        schema = json.loads(run(
            venv / "bin/python", "-I", "-c",
            "import importlib.resources as r; print((r.files('atlas') / 'debug_format.schema.json').read_text())",
            cwd=folder, stdout=subprocess.PIPE, text=True).stdout)
        expected = schema["$defs"]["formatVersion"]["const"]
        if version["format_version"] != expected:
            sys.exit(f"GET /version gives format_version {version['format_version']}, and the format file has {expected}.")
        get_when_it_listens(process, port, "/ready")

        with (folder / "atlas.txt").open("w+", encoding="utf-8") as output:
            run(venv / "bin/atlas", cwd=folder, env={**os.environ, "ATLAS_PROXY_URL": url},
                stdin=subprocess.DEVNULL, stdout=output)
            output.seek(0)
            state = output.readline().strip()
        if state != f"ATLAS endpoint {url}: ready":
            sys.exit(f"`atlas` with no argument printed: {state}")
        print(f"format_version {expected}. {state}")
    finally:
        process.kill()
        process.wait()
        engine.shutdown()
        engine.server_close()


def get_when_it_listens(process: subprocess.Popen, port: int, path: str) -> bytes:
    """The body of the 200 answer to GET path. Waits up to 10 seconds for the endpoint to listen."""
    for _ in range(100):
        if process.poll() is not None:
            sys.exit(f"atlas-endpoint stopped with exit status {process.returncode}.")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            body = response.read()
        except ConnectionRefusedError:
            time.sleep(0.1)
            continue
        finally:
            connection.close()
        if response.status != 200:
            sys.exit(f"GET {path} answered {response.status}: {body!r}")
        return body
    sys.exit("atlas-endpoint did not listen in 10 seconds.")


def main() -> None:
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # A stop from outside also runs each `finally`.
    findings = core_code_in_clients(Path.cwd())
    if findings:
        print("\n".join(findings))
        sys.exit("A client uses only the public routes of the endpoint. Remove each import of core code above.")

    with tempfile.TemporaryDirectory(prefix="interfaces-absent-") as temporary:
        folder = Path(temporary)
        tree, gobin, venv, smoke = folder / "tree", folder / "gobin", folder / "venv", folder / "smoke"
        run("git", "worktree", "add", "--quiet", "--detach", tree, "HEAD")
        try:
            build_install_and_test_without_clients(tree, gobin, venv)
        finally:
            run("git", "worktree", "remove", "--force", tree)
        smoke.mkdir()
        smoke_test_installed_commands(smoke, gobin / "atlas-endpoint", venv)


if __name__ == "__main__":
    main()
