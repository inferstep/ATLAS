"""The start script of the engine accepts only whole numbers above zero as batch sizes.

It lowers a logical batch that is larger than the micro-batch. The shipped script runs
here with no stand-in for the server, because it prints its settings before it starts one.
"""

import os
import subprocess
from pathlib import Path

import pytest

ENTRYPOINT = Path(__file__).resolve().parents[3] / "services" / "inference" / "entrypoint-v3.1.sh"


def run_entrypoint(tmp_path, batch, ubatch):
    env = {"PATH": os.environ["PATH"], "MODEL_PATH": "fixture.gguf", "SLOT_SAVE_PATH": str(tmp_path / "slots"),
           "ATLAS_SERVICE_TOKEN_FILE": str(tmp_path / "secrets" / "service-token"),
           "BATCH_SIZE": batch, "UBATCH_SIZE": ubatch}
    return subprocess.run(["bash", str(ENTRYPOINT)], env=env, capture_output=True, text=True)


@pytest.mark.parametrize("batch, ubatch, printed", [
    ("1024", "1024", "1024/1024"),
    ("512", "1024", "512/1024"),
    ("2048", "1024", "1024/1024"),
    ("08", "1024", "08/1024"),
    ("010", "9", "9/9"),  # Ten, not the octal eight.
])
def test_the_logical_batch_is_not_larger_than_the_micro_batch(tmp_path, batch, ubatch, printed):
    done = run_entrypoint(tmp_path, batch, ubatch)

    assert f"| Batch: {printed}\n" in done.stdout


@pytest.mark.parametrize("wrong", ["0", "00", "a", "-1", "1.5", "+1", "1:2"])
def test_a_wrong_batch_size_stops_the_start(tmp_path, wrong):
    wrong_batch = run_entrypoint(tmp_path, wrong, "1024")
    wrong_ubatch = run_entrypoint(tmp_path, "1024", wrong)

    for done in (wrong_batch, wrong_ubatch):
        assert done.returncode == 1
        assert done.stderr == "ERROR: BATCH_SIZE and UBATCH_SIZE must be positive integers\n"
        assert "Batch:" not in done.stdout
