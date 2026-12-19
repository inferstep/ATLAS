"""Each K3s service mounts the service token where it reads it, and only atlas-endpoint mounts the client key (#697).

The services read the token at the default path of ATLAS_SERVICE_TOKEN_FILE. llama-server then checks the token
on each route but /health, so the probes keep their paths and send no token.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SERVICES = ["llama-deployment", "geometric-lens-deployment", "v3-service-deployment"]
TEMPLATES = [*SERVICES, "atlas-endpoint-deployment"]


def pod_spec(name):
    text = (ROOT / "deploy" / "k3s" / f"{name}.yaml.tmpl").read_text(encoding="utf-8")
    deployment = next(doc for doc in yaml.safe_load_all(text) if doc and doc["kind"] == "Deployment")
    return deployment["spec"]["template"]["spec"]


def secret_files(spec):
    """{path in the container: item of atlas-secrets} for each read-only Secret mount of the pod."""
    volumes = {volume["name"]: volume for volume in spec.get("volumes", [])}
    files = {}
    for container in spec["containers"]:
        for mount in container.get("volumeMounts", []):
            secret = volumes[mount["name"]].get("secret")
            if secret:
                assert secret["secretName"] == "atlas-secrets"
                assert mount["readOnly"] is True
                for item in secret["items"]:
                    files[f"{mount['mountPath']}/{item['path']}"] = item["key"]
    return files


def default_token_path():
    entrypoint = (ROOT / "services" / "inference" / "entrypoint-v3.1.sh").read_text(encoding="utf-8")
    return re.search(r"\$\{ATLAS_SERVICE_TOKEN_FILE:-([^}]+)\}", entrypoint).group(1)


@pytest.mark.parametrize("name", SERVICES)
def test_a_service_mounts_only_the_service_token_at_its_default_path(name):
    assert secret_files(pod_spec(name)) == {default_token_path(): "service-token"}


def test_the_endpoint_mounts_the_two_keys_and_its_session_folder_only():
    spec = pod_spec("atlas-endpoint-deployment")
    container = spec["containers"][0]
    env = {variable["name"]: variable["value"] for variable in container["env"]}

    assert secret_files(spec) == {env["ATLAS_ENDPOINT_KEY_FILE"]: "endpoint-key", default_token_path(): "service-token"}
    assert [mount["mountPath"] for mount in container["volumeMounts"]] == ["/run/atlas-secrets", "/data/endpoint"]
    assert [volume["hostPath"] for volume in spec["volumes"] if "hostPath" in volume] == [
        {"path": "${ATLAS_DATA_DIR}/endpoint", "type": "Directory"}
    ]


@pytest.mark.parametrize("name", TEMPLATES)
def test_each_template_uses_the_imported_image_first(name):
    assert [c["imagePullPolicy"] for c in pod_spec(name)["containers"]] == ["IfNotPresent"]


@pytest.mark.parametrize("name", TEMPLATES)
def test_the_probes_keep_their_paths_and_send_no_token(name):
    container = pod_spec(name)["containers"][0]
    ready = "/ready" if name == "geometric-lens-deployment" else "/health"

    readiness, liveness = container["readinessProbe"]["httpGet"], container["livenessProbe"]["httpGet"]

    assert (readiness["path"], liveness["path"]) == (ready, "/health")
    assert "httpHeaders" not in readiness
    assert "httpHeaders" not in liveness
