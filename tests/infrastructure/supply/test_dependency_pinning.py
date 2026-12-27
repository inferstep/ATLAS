"""Reproducible-build check: production dependencies must record an
exact version.

Scans the production requirements files and the inline `pip install`
lines in the production Dockerfiles; every installed Python package must
carry an `==` pin. The proxy's Alpine `apk` packages are pinned too.
OS-level `apt` packages on the debian-slim images are not individually
pinned (that fights distro security patching); the digest-pinned base is
their reproducibility control, enforced here and explained in
docs/project/CONTAINER_PACKAGING.md.

The check is configuration parsing only — it installs nothing and
reaches no network.
"""

import ast
import re
import shlex
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]

# Production Python requirements — every entry must be == pinned.
REQUIREMENTS_FILES = [
    "services/sandbox/requirements-runtime.txt",
    "services/sandbox/requirements-verify.txt",
    "services/v3-service/requirements.txt",
]

# Production Dockerfiles scanned for inline `pip install <pkg>`.
DOCKERFILES = [
    "services/proxy/Dockerfile",
    "services/v3-service/Dockerfile",
    "services/sandbox/Dockerfile",
]

def _requirement_lines(path: Path):
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("-r", "-e", "--")):
            continue
        # strip an inline comment
        line = line.split("#", 1)[0].strip()
        # strip an environment marker (pinned form: pkg==x ; marker)
        pkg_spec = line.split(";", 1)[0].strip()
        yield line, pkg_spec


def test_requirements_files_are_fully_pinned():
    offenders = []
    for rel in REQUIREMENTS_FILES:
        path = REPO / rel
        assert path.exists(), f"missing requirements file: {rel}"
        for line, pkg_spec in _requirement_lines(path):
            if "==" not in pkg_spec:
                offenders.append(f"{rel}: {line!r}")
    assert not offenders, (
        "production requirements without an exact (==) version:\n  "
        + "\n  ".join(offenders))


# `pip install` package tokens: skip flags, flag values, requirement
# files, and URLs. What remains is a package spec that must be == pinned.
def _strip_and_join(dockerfile_text: str):
    """Return logical lines with per-line inline comments removed before
    backslash-continuations are joined (so an inline `# comment` inside a
    multi-line RUN block can't hide the tokens that follow it)."""
    out = []
    for phys in dockerfile_text.splitlines():
        # drop a trailing inline comment but keep a line-continuation
        cont = phys.rstrip().endswith("\\")
        body = phys[:-1] if cont else phys
        if "#" in body:
            body = body.split("#", 1)[0]
        out.append(body + ("\\" if cont else ""))
    return "\n".join(out).replace("\\\n", " ")


def _pip_packages(dockerfile_text: str):
    """Yield bare package specs from every `pip install` invocation.

    A logical line can chain several commands with && / ; / || (and more
    than one may be `pip install`), so split into commands first, then
    extract packages from each pip-install command."""
    text = _strip_and_join(dockerfile_text)
    for command in re.split(r"&&|\|\||;|\n", text):
        if "pip install" not in command:
            continue
        rest = command.split("pip install", 1)[1]
        tokens = rest.split()
        skip_next = False
        for tok in tokens:
            if skip_next:
                skip_next = False
                continue
            if tok in ("--index-url", "--extra-index-url", "-i",
                       "-r", "--requirement", "-c", "--constraint"):
                skip_next = True  # this flag consumes the next token
                continue
            if tok.startswith("-"):
                continue
            if tok.startswith(("http://", "https://", "/", "$")):
                continue
            if tok in ("pip", "install"):
                continue
            yield tok


def test_dockerfile_inline_pip_is_pinned():
    offenders = []
    for rel in DOCKERFILES:
        path = REPO / rel
        assert path.exists(), f"missing Dockerfile: {rel}"
        for spec in _pip_packages(path.read_text()):
            if "==" not in spec:
                offenders.append(f"{rel}: pip install {spec!r}")
    assert not offenders, (
        "inline `pip install` without an exact (==) version "
        "(move to a pinned requirements file):\n  " + "\n  ".join(offenders))


def test_production_bases_are_digest_pinned():
    """OS-layer reproducibility control: every production Dockerfile's
    FROM must be digest-pinned (@sha256:...). Debian/Alpine apt/apk
    package versions are not individually pinned across the board — that
    fights distro security patching — so the digest-pinned base plus the
    pinned Python/apk layers above are the reproducibility mechanism.
    See docs/project/CONTAINER_PACKAGING.md.
    A FROM line passes when it has a digest, or when it names a stage that
    an earlier FROM ... AS line of the same file defined."""
    offenders = []
    for rel in DOCKERFILES:
        stages = set()
        for line in (REPO / rel).read_text().splitlines():
            words = line.split()
            if not words or words[0] != "FROM":
                continue
            base = words[1]
            if "@sha256:" not in base and base not in stages:
                offenders.append(f"{rel}: {line.strip()}")
            if len(words) == 4 and words[2].upper() == "AS":
                stages.add(words[3])
    assert not offenders, (
        "production base images must be digest-pinned:\n  "
        + "\n  ".join(offenders))


def test_proxy_apk_packages_are_pinned():
    """The proxy's alpine packages support `=version` pinning; enforce it
    (the two runtime packages, curl + bash)."""
    lines = (REPO / "services" / "proxy" / "Dockerfile").read_text().splitlines(keepends=True)
    # Docker drops the comment lines inside a RUN, so this test does too. The
    # packages end where the next command of the RUN starts.
    text = "".join(line for line in lines if not line.lstrip().startswith("#")).replace("\\\n", " ")
    m = re.search(r"apk add[^\n&;|]*", text)
    assert m, "proxy Dockerfile no longer uses apk add — update this test"
    for tok in m.group(0).split():
        if tok in ("RUN", "apk", "add", "--no-cache"):
            continue
        if tok.startswith("-"):
            continue
        assert "=" in tok, f"proxy apk package not version-pinned: {tok!r}"


def test_v3_judges_python_with_the_interpreter_the_sandbox_runs():
    """Every compile() and ast.parse verdict v3-service gives is about code the
    sandbox then executes. On different interpreters they disagreed: V3 on
    3.11 rejected f"{d["k"]}" and PEP 695 type parameters as invalid Python
    while the 3.13 sandbox ran them (audit V-service/INTEGRITY#1)."""
    def base(rel):
        for line in (REPO / rel).read_text().splitlines():
            if line.startswith("FROM ") and "python:" in line:
                return line.split()[1]
        raise AssertionError(f"{rel} has no python base image")

    assert base("services/v3-service/Dockerfile") == base("services/sandbox/Dockerfile")


# The ROCm and Vulkan images take their base tag from a build argument that a user may
# set (ATLAS_ROCM_TAG, ATLAS_UBUNTU_TAG). Its default carries the digest, and the compose
# overlay passes the same default, so a build that sets no tag gets the pinned base.
@pytest.mark.parametrize("dockerfile, arg, overlay, setting", [
    pytest.param("services/inference/Dockerfile.rocm", "ROCM_TAG", "deploy/compose/docker-compose.rocm.yml",
                 "ATLAS_ROCM_TAG", id="rocm"),
    pytest.param("services/inference/Dockerfile.vulkan", "UBUNTU_TAG", "deploy/compose/docker-compose.vulkan.yml",
                 "ATLAS_UBUNTU_TAG", id="vulkan"),
])
def test_a_base_tag_a_user_may_set_defaults_to_a_digest(dockerfile, arg, overlay, setting):
    default = re.search(rf"^ARG {arg}=(\S+)$", (REPO / dockerfile).read_text(), re.M).group(1)
    assert "@sha256:" in default
    passed = re.search(rf"^\s+{arg}: \$\{{{setting}:-(\S+)\}}$", (REPO / overlay).read_text(), re.M).group(1)
    assert passed == default


def _image_of(run_arguments):
    """Return the image of a `docker run`: the first word that is not an option or its value."""
    words = iter(run_arguments)
    for word in words:
        if word in ("--gpus", "--group-add"):
            next(words)
        elif not word.startswith("-"):
            return word
    return "no image"


def test_the_doctor_and_the_installer_check_the_gpu_with_the_same_pinned_images():
    """Collect every `docker run` of both files first, then check the images, so that a
    command with a bad image cannot drop out of the count."""
    doctor_images = []
    for node in ast.walk(ast.parse((REPO / "atlas/commands/doctor.py").read_text())):
        if isinstance(node, ast.List):
            words = [item.value for item in node.elts if isinstance(item, ast.Constant)]
            if words[:2] == ["docker", "run"]:
                doctor_images.append(_image_of(words[2:]))
    unpinned = [image for image in doctor_images
                if not re.fullmatch(r"[a-z0-9/-]+:(?!latest@)[\w.-]+@sha256:[0-9a-f]{64}", image)]
    assert not unpinned, f"doctor.py runs images without a version and a digest: {unpinned}"
    image_by_name = {image.split(":")[0]: image for image in doctor_images}
    assert len(doctor_images) == 3
    assert set(image_by_name) == {"nvidia/cuda", "rocm/rocm-terminal", "ubuntu"}

    script = (REPO / "scripts/atlas-bootstrap.sh").read_text()
    script = re.sub(r"^\s*#.*$", "", script, flags=re.M).replace("\\\n", " ")
    installer_images = [_image_of(shlex.split(arguments)) for arguments in re.findall(r"docker\s+run\b(.*)", script)]
    assert sorted(installer_images) == ["$nvidia_image"] * 4 + ["$rocm_image"]
    assert re.findall(r"docker\s+pull\s+(\S+)", script) == ["$rocm_image"]
    assert re.findall(r"\b(nvidia_image|rocm_image)=(.*)", script) == [
        ("nvidia_image", f'"{image_by_name["nvidia/cuda"]}"'),
        ("rocm_image", f'"{image_by_name["rocm/rocm-terminal"]}"'),
    ]
