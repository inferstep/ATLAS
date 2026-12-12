"""The scratch sandbox checks code against the files of the request and reaches no file of the user.

The job `Scratch isolation` starts the scratch sandbox of the endpoint profile with two temporary host folders,
ATLAS_PROJECT_DIR and ATLAS_SECRETS_DIR, and runs these tests against it.
"""
import json
import os
import subprocess
from pathlib import Path

import pytest

httpx = pytest.importorskip("httpx")

ROOT = Path(__file__).resolve().parents[3]
# A compiler names an unknown word in its error. So the word is in the reply when the compiler read the marker file.
MARKER = "atlas_scratch_marker"


@pytest.mark.parametrize("language, code, files", [
    pytest.param("c", '#include "util.h"\nint main(void) { return twice(2); }\n',
                 {"util.h": "int twice(int value);\n"}, id="c"),
    pytest.param("cpp", '#include "util.h"\nint main() { return util::twice(2); }\n',
                 {"util.h": "namespace util { int twice(int value); }\n"}, id="cpp"),
    pytest.param("rust", "mod util;\nfn main() { util::greet(); }\n",
                 {"util.rs": "pub fn greet() {}\n"}, id="rust"),
])
def test_code_that_needs_a_sibling_file_is_valid_only_when_the_request_sends_it(sandbox_client, language, code, files):
    with_file = sandbox_client.post("/syntax-check", json={"language": language, "code": code, "files": files}).json()
    without_file = sandbox_client.post("/syntax-check", json={"language": language, "code": code}).json()

    assert with_file["valid"] is True, with_file
    assert without_file["status"] == "checked", without_file
    assert without_file["valid"] is False, without_file


@pytest.mark.parametrize("language, probe", [
    pytest.param("c", '#include "PATH"\nint main(void) { return 0; }\n', id="c"),
    pytest.param("cpp", '#include "PATH"\nint main() { return 0; }\n', id="cpp"),
    pytest.param("rust", 'const _: () = panic!("{}", include_str!("PATH"));\nfn main() {}\n', id="rust"),
])
def test_a_probe_shows_a_sent_marker_and_never_the_marker_of_a_host_folder(sandbox_client, language, probe):
    workspace, secrets = os.environ["ATLAS_PROJECT_DIR"], os.environ["ATLAS_SECRETS_DIR"]
    Path(workspace, "marker").write_text(f"{MARKER} x;\n", encoding="utf-8")
    Path(secrets, "marker").write_text(f"{MARKER} x;\n", encoding="utf-8")

    # The probe works: it shows a marker that it can reach.
    sent = sandbox_client.post("/syntax-check", json={
        "language": language, "code": probe.replace("PATH", "marker"), "files": {"marker": f"{MARKER} x;\n"}})
    assert MARKER in sent.text

    for folder in ("/workspace", "/run/atlas-secrets", workspace, secrets):
        reply = sandbox_client.post("/syntax-check", json={
            "language": language, "code": probe.replace("PATH", f"{folder}/marker")})
        assert reply.json()["status"] == "checked", reply.text
        assert MARKER not in reply.text, f"the sandbox read {folder}/marker"


@pytest.mark.parametrize("name", ["../marker", "/workspace/marker"])
def test_a_file_name_outside_the_scratch_folder_is_refused(sandbox_client, name):
    Path(os.environ["ATLAS_PROJECT_DIR"], "marker").write_text(f"{MARKER} x;\n", encoding="utf-8")

    reply = sandbox_client.post("/syntax-check", json={
        "language": "c", "code": f'#include "{name}"\n', "files": {name: "int x;\n"}})

    assert reply.status_code == 400
    assert MARKER not in reply.text


def test_no_service_binds_the_workspace_and_the_scratch_sandbox_has_no_bind_and_no_port():
    rendered = subprocess.run(["docker", "compose", "--profile", "endpoint", "config", "--format", "json"],
                              cwd=ROOT, capture_output=True, text=True, check=True)
    services = json.loads(rendered.stdout)["services"]
    workspace = Path(os.environ["ATLAS_PROJECT_DIR"]).resolve()

    for name, service in services.items():
        for mount in service.get("volumes", []):
            if mount["type"] == "bind":
                source = Path(mount["source"]).resolve()
                assert not source.is_relative_to(workspace), (name, mount)
                assert not workspace.is_relative_to(source), (name, mount)
    assert not services["scratch-sandbox"].get("volumes")
    assert not services["scratch-sandbox"].get("ports")
