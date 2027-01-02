"""The log of the model server holds no text of a request at the default level.

llama.cpp writes two messages that quote the request directly to stderr, at each log level.
The shipped launchers run here with a stand-in for the server that writes these messages.
"""

import os
import signal
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINT = ROOT / "services" / "inference" / "entrypoint-v3.1.sh"
MACOS_LAUNCHER = ROOT / "scripts" / "install" / "atlas-llama-macos.sh"

SERVER = """#!/bin/bash
cat >&2 <<'LOG'
0.00.100.000 E first error
WARNING: JSON schema conversion was incomplete: Pattern must start with '^': MARKED
second line MARKED, accepting any string
0.00.200.000 E second error
parse: error parsing grammar: expecting newline at MARKED

root ::= MARKED
0.00.300.000 E third error
LOG
printf 'the last words' >&2
exit 7
"""


@pytest.mark.parametrize("launcher", [ENTRYPOINT, MACOS_LAUNCHER], ids=["container", "macos"])
@pytest.mark.parametrize("level, shows_the_request", [("", False), ("1", False), ("2", True), ("3", True)])
def test_the_log_quotes_the_request_only_from_level_2(tmp_path, launcher, level, shows_the_request):
    server = tmp_path / "bin" / "llama-server-metal"
    server.parent.mkdir()
    server.write_text(SERVER, encoding="utf-8")
    server.chmod(0o755)
    (tmp_path / "fixture.gguf").write_bytes(b"GGUF")
    # The macOS launcher finds its folder from its own place, so the original file runs there.
    script = launcher
    if launcher == ENTRYPOINT:
        script = tmp_path / ENTRYPOINT.name
        script.write_text(ENTRYPOINT.read_text(encoding="utf-8").replace("/usr/local/bin/llama-server", str(server)),
                          encoding="utf-8")
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "LLAMA_ARG_LOG_VERBOSITY": level,
           "MODEL_PATH": str(tmp_path / "fixture.gguf"), "SLOT_SAVE_PATH": str(tmp_path / "slots"),
           "ATLAS_MACOS_PREFIX": str(tmp_path), "ATLAS_MODELS_DIR": str(tmp_path), "ATLAS_MODEL_FILE": "fixture.gguf",
           "ATLAS_SECRETS_DIR": str(tmp_path / "secrets"),
           "ATLAS_SERVICE_TOKEN_FILE": str(tmp_path / "secrets" / "service-token")}

    done = subprocess.run(["/bin/bash", str(script)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, timeout=20)

    assert done.returncode == 7, done.stdout
    for line in ("E first error", "E second error", "E third error", "the last words"):
        assert line in done.stdout
    assert ("MARKED" in done.stdout) == shows_the_request
    assert ("A message that quotes the request is hidden." in done.stdout) != shows_the_request


def test_the_container_passes_the_stop_signal_to_the_server(tmp_path):
    server = tmp_path / "server"
    server.write_text("#!/bin/bash\ntrap 'echo stopped >&2; exit 0' TERM\necho ready >&2\n"
                      "while true; do sleep 0.1; done\n", encoding="utf-8")
    server.chmod(0o755)
    script = tmp_path / ENTRYPOINT.name
    script.write_text(ENTRYPOINT.read_text(encoding="utf-8").replace("/usr/local/bin/llama-server", str(server)),
                      encoding="utf-8")
    env = {"PATH": os.environ["PATH"], "MODEL_PATH": str(tmp_path / "fixture.gguf"),
           "SLOT_SAVE_PATH": str(tmp_path / "slots"),
           "ATLAS_SERVICE_TOKEN_FILE": str(tmp_path / "secrets" / "service-token")}

    with subprocess.Popen(["/bin/bash", str(script)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True) as run:
        for line in run.stdout:
            if line == "ready\n":
                break
        run.send_signal(signal.SIGTERM)
        rest, _ = run.communicate(timeout=20)

    assert run.returncode == 0
    assert rest == "stopped\n"
