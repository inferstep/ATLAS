"""Every script that starts the model server turns the host prompt cache off, and keeps a value that is already set.

The engine default of 8192 MiB does not fit in the host memory that is left for the engine:
see docs/reports/4.0/host-prompt-cache-memory.md.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CACHE_OFF = 'export LLAMA_ARG_CACHE_RAM="${LLAMA_ARG_CACHE_RAM:-0}"'


@pytest.mark.parametrize("script", ["services/inference/entrypoint-v3.1.sh", "scripts/install/atlas-llama-macos.sh"])
def test_the_model_server_starts_with_the_host_prompt_cache_off(script):
    before_start, start, _ = (ROOT / script).read_text(encoding="utf-8").rpartition("\nexec ")
    assert start, f"{script} has no exec line that starts llama-server"
    assert CACHE_OFF in before_start.splitlines(), (
        f"{script} starts llama-server with no limit for the host prompt cache. Fix: add `{CACHE_OFF}` before the exec line.")
