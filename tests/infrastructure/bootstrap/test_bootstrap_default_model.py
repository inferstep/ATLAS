"""The one-command install selects the registry's default model of the medium tier."""
import re
import subprocess
from pathlib import Path

from atlas.commands import model_registry

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"


def shell_function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", STEPS.read_text(), re.M | re.S).group()


def test_an_empty_env_gets_the_registry_default_of_the_medium_tier(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("")
    script = "\n".join([
        "log_info() { :; }",
        "log_ok() { :; }",
        'die() { echo "$*" >&2; exit 1; }',
        shell_function("env_file_value"),
        shell_function("set_env_file_value"),
        shell_function("ensure_default_model_selected"),
        "ensure_default_model_selected",
    ])

    subprocess.run(["bash", "-c", script], cwd=tmp_path, check=True)

    default = model_registry.for_tier("medium")
    lines = env_file.read_text().splitlines()
    assert f"ATLAS_MODEL_FILE={default.model_file}" in lines
    assert f"ATLAS_MODEL_NAME={default.name}" in lines
    assert f"ATLAS_GRAMMAR_MODE={default.grammar_mode}" in lines
