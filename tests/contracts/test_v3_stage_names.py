"""The endpoint and the V3 service name the same stages.

The endpoint list is `v3Stages` in `services/proxy/cmd/atlas-endpoint/main.go`.
The V3 list is `STAGES` in `services/v3-service/stage_telemetry.py`.
A name that only the endpoint has makes the V3 service answer HTTP 400 to a
request of the endpoint. A name that only the V3 service has makes the
endpoint refuse the setting at its start.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "services/proxy/cmd/atlas-endpoint/main.go"
V3_SERVICE = "services/v3-service/stage_telemetry.py"


def endpoint_stages():
    """The stage names of `v3Stages` in the endpoint program."""
    block = re.search(r"var v3Stages = \[\]string\{(.*?)\}", (ROOT / ENDPOINT).read_text(encoding="utf-8"), re.S)
    assert block, f"no list `v3Stages` was read from {ENDPOINT}. Fix: add the list to {ENDPOINT}."
    return re.findall(r'"([^"]+)"', block.group(1))


def v3_stages():
    """The stage names of `STAGES` in the V3 service."""
    tree = ast.parse((ROOT / V3_SERVICE).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "STAGES" for t in node.targets):
            return list(ast.literal_eval(node.value))
    raise AssertionError(f"no list `STAGES` was read from {V3_SERVICE}. Fix: add the list to {V3_SERVICE}.")


def test_the_endpoint_and_the_v3_service_name_the_same_stages():
    endpoint = endpoint_stages()
    v3 = v3_stages()
    only_endpoint = sorted(set(endpoint) - set(v3))
    only_v3 = sorted(set(v3) - set(endpoint))
    assert not only_endpoint, (
        f"the stage names differ. Only in `v3Stages` in {ENDPOINT}: {only_endpoint}. "
        f"Fix: remove or correct the name in `v3Stages` in {ENDPOINT}, so that both lists have the same names."
    )
    assert not only_v3, (
        f"the stage names differ. Only in `STAGES` in {V3_SERVICE}: {only_v3}. "
        f"Fix: add the name to `v3Stages` in {ENDPOINT}, so that both lists have the same names."
    )
