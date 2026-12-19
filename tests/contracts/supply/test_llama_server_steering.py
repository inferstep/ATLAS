"""The engine applies a steering vector only when ATLAS_CONTROL_VECTOR names it.

A vector in the models folder is not enough: the default is off. The shipped
entrypoint runs here with a stand-in for the server that records its
arguments. The copy reads its models from a tmp folder in place of /models/,
so a test can put a vector at the old default place.
"""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINT = ROOT / "services" / "inference" / "entrypoint-v3.1.sh"


def put_vector(models, marker):
    """Put a vector with its .model marker at the old default place. Returns the path of the vector."""
    vector = models / "ast_edit_steering.gguf"
    vector.write_bytes(b"GGUF")
    (models / "ast_edit_steering.gguf.model").write_text(marker + "\n", encoding="utf-8")
    return vector


def run_entrypoint(tmp_path, models, settings):
    """Run the shipped entrypoint for the model "fixture". Returns the run and the server's arguments."""
    seen_args = tmp_path / "server-args"
    server = tmp_path / "server"
    server.write_text(f'#!/bin/bash\necho "$@" > "{seen_args}"\n', encoding="utf-8")
    server.chmod(0o755)
    shipped = ENTRYPOINT.read_text(encoding="utf-8")
    script = tmp_path / ENTRYPOINT.name
    script.write_text(
        shipped.replace("/usr/local/bin/llama-server", str(server)).replace("/models/", f"{models}/"),
        encoding="utf-8",
    )
    env = {"PATH": os.environ["PATH"], "MODEL_PATH": f"{models}/fixture.gguf",
           "SLOT_SAVE_PATH": str(tmp_path / "slots"),
           "ATLAS_SERVICE_TOKEN_FILE": str(tmp_path / "secrets" / "service-token"), **settings}
    done = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done, seen_args.read_text(encoding="utf-8")


def test_an_unset_vector_leaves_steering_off(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    put_vector(models, marker="fixture")

    done, server_args = run_entrypoint(tmp_path, models, {})

    assert "ASA steering: off" in done.stdout
    assert "--control-vector-scaled" not in server_args
    assert "--control-vector-layer-range" not in server_args


def test_an_empty_vector_setting_leaves_steering_off(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    put_vector(models, marker="fixture")

    done, server_args = run_entrypoint(tmp_path, models, {"ATLAS_CONTROL_VECTOR": ""})

    assert "ASA steering: off" in done.stdout
    assert "--control-vector-scaled" not in server_args
    assert "--control-vector-layer-range" not in server_args


def test_a_set_vector_with_a_matching_marker_is_applied(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    vector = put_vector(models, marker="fixture")

    done, server_args = run_entrypoint(tmp_path, models, {"ATLAS_CONTROL_VECTOR": str(vector)})

    assert f"--control-vector-scaled {vector}:0.5" in server_args
    assert "--control-vector-layer-range" not in server_args


def test_the_scale_and_the_layer_range_settings_act_on_a_set_vector(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    vector = put_vector(models, marker="fixture")

    done, server_args = run_entrypoint(tmp_path, models, {
        "ATLAS_CONTROL_VECTOR": str(vector),
        "ATLAS_CONTROL_VECTOR_SCALE": "1.5",
        "ATLAS_CONTROL_VECTOR_LAYER_RANGE": "24 30",
    })

    assert f"--control-vector-scaled {vector}:1.5" in server_args
    assert "--control-vector-layer-range 24 30" in server_args


def test_a_set_vector_of_another_model_is_not_applied(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    vector = put_vector(models, marker="another-model")

    done, server_args = run_entrypoint(tmp_path, models, {"ATLAS_CONTROL_VECTOR": str(vector)})

    assert "ASA steering: disabled" in done.stdout
    assert "--control-vector-scaled" not in server_args


def test_a_set_vector_of_another_model_is_applied_when_unverified_vectors_are_allowed(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    vector = put_vector(models, marker="another-model")

    done, server_args = run_entrypoint(tmp_path, models, {
        "ATLAS_CONTROL_VECTOR": str(vector),
        "ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED": "1",
    })

    assert f"--control-vector-scaled {vector}:0.5" in server_args
