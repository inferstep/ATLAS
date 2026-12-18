"""What the tests of the terminal interface share: a fake engine, the endpoint and atlas-tui in a pseudo-terminal.

A Bubble Tea program does not start without a terminal, so the tests give it a
pseudo-terminal and read back what it paints.
"""
from __future__ import annotations

import errno
import fcntl
import json
import os
import pty
import re
import select
import socket
import struct
import subprocess
import termios
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TUI = REPO / "clients" / "tui" / "atlas-tui"

# CSI/OSC/charset-select/keypad-mode. Frames are mostly escapes, and a search
# on styled text without stripping them matches nothing.
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][AB0]|\x1b[=>]")


class FakeEngine(BaseHTTPRequestHandler):
    """Answers like the engine, with one fixed reply for each path."""

    replies = {
        "/health": {"status": "ok"},
        "/v1/models": {"object": "list", "data": [{"id": "engine-model"}]},
        "/props": {"default_generation_settings": {"n_ctx": 8192}},
        "/v1/chat/completions": {"choices": [{
            "index": 0, "finish_reason": "stop",
            "message": {"role": "assistant", "content": "The color is violet."}}]},
    }

    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        reply = json.dumps(self.replies[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_POST = do_GET

    def log_message(self, *args):
        """Keep the test output free of request lines."""


@contextmanager
def fake_engine():
    """Yield the URL of a running fake engine."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def build_endpoint(folder: Path) -> Path:
    """Build atlas-endpoint from this checkout into folder. The build needs `go` on the PATH."""
    binary = folder / "atlas-endpoint"
    subprocess.run(["go", "build", "-buildvcs=false", "-o", str(binary), "./cmd/atlas-endpoint"],
                   cwd=REPO / "services" / "proxy", check=True)
    return binary


@contextmanager
def running_endpoint(binary: Path, folder: Path, engine_url: str, key: str):
    """Run the endpoint with key as its client key, and yield its URL. Its output goes to endpoint.log in folder."""
    (folder / "endpoint.key").write_text(key)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        "HOME": str(folder),
        "ATLAS_PROXY_HOST": "127.0.0.1",
        "ATLAS_PROXY_PORT": str(port),
        "ATLAS_INFERENCE_URL": engine_url,
        "ATLAS_SERVICE_TOKEN_FILE": str(folder / "no-service-token"),
        "ATLAS_ENDPOINT_KEY_FILE": str(folder / "endpoint.key"),
    }
    with open(folder / "endpoint.log", "wb") as log:
        process = subprocess.Popen([str(binary)], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 20
        while True:
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.1)
        yield f"http://127.0.0.1:{port}"
    finally:
        process.terminate()
        process.wait(timeout=15)


class TuiScreen:
    """atlas-tui in a pseudo-terminal of 45 rows and 160 columns, with extra_env added to its environment.

    text holds all that it painted, without the escapes. The program paints
    only the lines that change, so a line that was on the screen once stays
    in text.
    """

    def __init__(self, proxy_url: str, key: str | None, cwd: Path | None = None, log: Path | None = None,
                 extra_env: dict[str, str] | None = None):
        if not TUI.exists():
            pytest.skip(f"{TUI} not built (cd clients/tui && go build -o atlas-tui .)")
        self.master, worker = pty.openpty()
        fcntl.ioctl(worker, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 160, 0, 0))
        env = dict(os.environ, TERM="xterm-256color", ATLAS_TUI_LOG=str(log) if log else "off", **(extra_env or {}))
        env.pop("ATLAS_API_KEY", None)
        if key is not None:
            env["ATLAS_API_KEY"] = key
        self.process = subprocess.Popen([str(TUI), "-proxy", proxy_url, "-mouse", "off"],
                                        stdin=worker, stdout=worker, stderr=worker,
                                        env=env, cwd=cwd, close_fds=True)
        os.close(worker)
        self.text = ""

    def read(self, seconds: float) -> None:
        """Add what the program paints in the next seconds to text."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self.master], [], [], 0.2)
            if self.master in ready:
                try:
                    data = os.read(self.master, 65536)
                except OSError:
                    return  # The program closed the terminal.
                if not data:
                    return
                self.text += ANSI.sub("", data.decode("utf-8", "replace"))
            if self.process.poll() is not None:
                return

    def wait_for(self, pattern: str, seconds: float) -> re.Match:
        """Read until pattern is in text. Fail with the painted text when it does not come."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            found = re.search(pattern, self.text)
            if found:
                return found
            self.read(0.5)
        found = re.search(pattern, self.text)
        assert found, f"{pattern!r} was not painted in {seconds} s. The program painted:\n{self.text[-6000:]}"
        return found

    def press(self, keys: str) -> None:
        os.write(self.master, keys.encode())

    def close(self) -> None:
        """Ask the program to quit, then end it."""
        if self.process.poll() is None:
            try:
                os.write(self.master, b"/quit\r")
                self.read(1.0)
                if self.process.poll() is None:
                    os.write(self.master, b"\x03")
                    self.read(0.5)
            except OSError as error:
                # A program that already ended has closed the terminal.
                if error.errno not in (errno.EIO, errno.EBADF, errno.EPIPE):
                    raise
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        os.close(self.master)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
