"""Tests for atlas.commands.tier: GPU detection, tier choice and the
per-tier minimums. The GPU vendor tools are faked with monkeypatch, so no
test needs nvidia-smi or rocm-smi.
"""

import dataclasses
import json
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest

from atlas import display
from atlas.commands import tier, model_registry


# A host that meets every medium-tier minimum (16 GB VRAM, 16 GB RAM,
# 4 cores, 25 GB disk) with room to spare.
COMFORTABLE_HOST = tier.Probe(
    has_gpu=True, gpu_name="Test GPU", vram_gb=16.0, gpu_count=1,
    system_ram_gb=32.0, cpu_cores=8, disk_free_gb=100.0, platform="linux")


# --- classify(): the tier a GPU lands in -------------------------------------

@pytest.mark.parametrize("has_gpu, vram_gb, expected", [
    pytest.param(False, 0.0, "cpu", id="no-gpu"),
    # nvidia-smi can list a GPU and still fail the memory query. Small-tier
    # settings must not go to a GPU that does not work (PC-055).
    pytest.param(True, 0.0, "cpu", id="gpu-with-zero-vram"),
    # Each band is half-open [min, max). The exact breakpoints are where an
    # off-by-one would show.
    (True, 8.0, "small"),
    (True, 11.9, "small"),
    (True, 12.0, "medium"),
    (True, 16.0, "medium"),
    (True, 19.9, "medium"),
    (True, 20.0, "large"),
    (True, 24.0, "large"),
    (True, 31.9, "large"),
    (True, 32.0, "xlarge"),
    (True, 48.0, "xlarge"),
    (True, 80.0, "xlarge"),
])
def test_classify_picks_the_tier_for_the_vram(has_gpu, vram_gb, expected):
    probe = tier.Probe(has_gpu=has_gpu, vram_gb=vram_gb)
    assert tier.classify(probe).tier == expected


def test_a_gpu_below_the_small_tier_gets_small_with_a_warning():
    """A 4 GB GPU is below small's 8 GB minimum. It still gets the small
    tier, with a warning in notes, so the user sees what to upgrade to."""
    t = tier.classify(tier.Probe(has_gpu=True, vram_gb=4.0))
    assert t.tier == "small"
    assert "below" in t.notes.lower()
    assert "OOM" in t.notes


# --- GPU detection -----------------------------------------------------------

def test_nvidia_smi_lists_every_gpu_and_the_largest_is_primary(monkeypatch):
    """Hybrid-graphics workstation: an 8 GB iGPU listed first, a 48 GB A6000
    second. Taking the first GPU put this host in the small tier (PC-055)."""
    # Columns: index, name, memory.total (MiB), compute capability
    nvidia_smi_output = "0, Intel iGPU, 8192, 7.5\n1, NVIDIA RTX A6000, 49152, 8.6\n"
    ran = subprocess.CompletedProcess(args=[], returncode=0, stdout=nvidia_smi_output)
    monkeypatch.setattr(tier.shutil, "which", lambda _: "/usr/bin/nvidia-smi")
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    gpus = tier._read_nvidia_smi()
    assert [g.name for g in gpus] == ["Intel iGPU", "NVIDIA RTX A6000"]
    primary = tier.primary_gpu(gpus)
    assert primary.name == "NVIDIA RTX A6000"
    assert primary.vram_gb == pytest.approx(48.0, rel=0.01)
    assert primary.compute_target == "86"


def test_no_vendor_tools_means_no_gpus(monkeypatch):
    monkeypatch.setattr(tier.shutil, "which", lambda _: None)
    monkeypatch.setattr(sys, "platform", "linux")  # skip the Apple probe
    assert tier.detect_gpu() == []


def test_a_vendor_override_picks_that_vendor():
    """With NVIDIA and AMD present, the override picks AMD even though
    NVIDIA has as much VRAM."""
    gpus = [
        tier.GPUInfo(vendor="nvidia", name="RTX 4090", vram_gb=24.0),
        tier.GPUInfo(vendor="amd", name="RX 7900 XTX", vram_gb=24.0),
    ]
    assert tier.primary_gpu(gpus, override_vendor="amd").vendor == "amd"


def test_rocm_smi_json_gives_the_amd_gpu(monkeypatch):
    rocm_smi_json = ('{"card0": {"Card Series": "Radeon RX 7900 XTX", '
                     '"VRAM Total Memory (B)": "25753026560"}}')
    ran = subprocess.CompletedProcess(args=[], returncode=0, stdout=rocm_smi_json)
    monkeypatch.setattr(tier.shutil, "which",
                        lambda x: "/opt/rocm/bin/rocm-smi" if x == "rocm-smi" else None)
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    gpus = tier._read_rocm_smi()
    assert len(gpus) == 1
    assert gpus[0].vendor == "amd"
    assert "7900 XTX" in gpus[0].name
    assert gpus[0].vram_gb == pytest.approx(24.0, rel=0.05)
    assert gpus[0].compute_target == "gfx1100"


@pytest.mark.parametrize("rocm_smi_path, returncode, stdout", [
    pytest.param(None, 0, '{"card0": {}}', id="no-rocm-smi"),
    pytest.param("/opt/rocm/bin/rocm-smi", 1, '{"card0": {}}', id="a-failed-run"),
    pytest.param("/opt/rocm/bin/rocm-smi", 0, "not json", id="an-answer-that-is-not-json"),
])
def test_rocm_smi_without_a_json_answer_gives_no_gpu(monkeypatch, rocm_smi_path, returncode, stdout):
    ran = subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)
    monkeypatch.setattr(tier.shutil, "which", lambda x: rocm_smi_path)
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    assert tier._read_rocm_smi() == []


def test_rocm_smi_that_times_out_gives_no_gpu(monkeypatch):
    def time_out(*a, **kw):
        raise subprocess.TimeoutExpired(cmd="rocm-smi", timeout=10)
    monkeypatch.setattr(tier.shutil, "which", lambda x: "/opt/rocm/bin/rocm-smi")
    monkeypatch.setattr(tier.subprocess, "run", time_out)

    assert tier._read_rocm_smi() == []


def test_rocm_smi_reads_the_index_from_each_card_key(monkeypatch):
    """rocm-smi names a card card0 before 6.x and GPU[0] from 6.x. A key
    with no digits, such as "system", or with a digit int() cannot read,
    such as a superscript two, is not a card."""
    rocm_smi_json = json.dumps({"card0": {}, "GPU[1]": {}, "system": {"Driver version": "6.7.0"},
                                "card\u00b2": {}})
    ran = subprocess.CompletedProcess(args=[], returncode=0, stdout=rocm_smi_json)
    monkeypatch.setattr(tier.shutil, "which", lambda x: "/opt/rocm/bin/rocm-smi")
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    assert [gpu.index for gpu in tier._read_rocm_smi()] == [0, 1]


@pytest.mark.parametrize("card, name", [
    pytest.param({"Card Model": "Radeon PRO W7900"}, "Radeon PRO W7900", id="card-model"),
    pytest.param({"Card model": "Radeon RX 7800 XT"}, "Radeon RX 7800 XT", id="card-model-from-6x"),
    pytest.param({"Card SKU": "Radeon RX 6800"}, "Radeon RX 6800", id="card-sku"),
    pytest.param({"GPU Model": "Radeon RX 6700 XT"}, "Radeon RX 6700 XT", id="gpu-model"),
    pytest.param({}, "AMD GPU", id="no-name"),
])
def test_rocm_smi_reads_the_name_under_each_key_it_knows(monkeypatch, card, name):
    ran = subprocess.CompletedProcess(args=[], returncode=0, stdout=json.dumps({"card0": card}))
    monkeypatch.setattr(tier.shutil, "which", lambda x: "/opt/rocm/bin/rocm-smi")
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    assert tier._read_rocm_smi()[0].name == name


# 17179869184 bytes are 16 GiB.
@pytest.mark.parametrize("card, vram_gb", [
    pytest.param({"VRAM Total (B)": "17179869184"}, 16.0, id="vram-total-b"),
    pytest.param({"vram_total_bytes": 17179869184}, 16.0, id="vram-total-bytes"),
    pytest.param({"VRAM Total": "17,179,869,184"}, 16.0, id="commas-dropped"),
    pytest.param({"VRAM Total Memory (B)": "8589934592", "VRAM Total (B)": "17179869184"}, 8.0,
                 id="the-first-key-wins"),
    pytest.param({"VRAM Total Memory (B)": "N/A", "VRAM Total (B)": "17179869184"}, 16.0,
                 id="a-value-that-is-not-a-number-is-passed-over"),
])
def test_rocm_smi_reads_the_vram_in_gib(monkeypatch, card, vram_gb):
    ran = subprocess.CompletedProcess(args=[], returncode=0, stdout=json.dumps({"card0": card}))
    monkeypatch.setattr(tier.shutil, "which", lambda x: "/opt/rocm/bin/rocm-smi")
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: ran)

    assert tier._read_rocm_smi()[0].vram_gb == vram_gb


# --- evaluate_constraints(): pass, warn or fail ------------------------------

def test_a_comfortable_host_passes_every_medium_check():
    checks = tier.evaluate_constraints(COMFORTABLE_HOST, tier.by_name("medium"))
    assert all(c.status == "pass" for c in checks)
    assert tier.overall_status(checks) == "pass"


@pytest.mark.parametrize("change, tier_name, check_name, expected", [
    # medium needs 16 GB RAM: 14 GB is within 15% of that, 8 GB is not.
    pytest.param({"system_ram_gb": 14.0}, "medium", "system_ram", "warn",
                 id="ram-within-15pct-warns"),
    pytest.param({"system_ram_gb": 8.0}, "medium", "system_ram", "fail",
                 id="ram-past-15pct-fails"),
    # Too few cores makes ATLAS slow, not out of memory: always warn, never
    # fail, even with 1 core where xlarge needs 16 (PC-055.1).
    pytest.param({"cpu_cores": 2}, "medium", "cpu_cores", "warn",
                 id="cpu-shortage-warns"),
    pytest.param({"cpu_cores": 1}, "xlarge", "cpu_cores", "warn",
                 id="large-cpu-shortage-still-warns"),
])
def test_a_shortage_warns_or_fails(change, tier_name, check_name, expected):
    host = dataclasses.replace(COMFORTABLE_HOST, **change)
    checks = tier.evaluate_constraints(host, tier.by_name(tier_name))
    status_by_name = {c.name: c.status for c in checks}
    assert status_by_name[check_name] == expected


def test_overall_status_is_the_worst_check():
    """RAM warns and disk fails: the overall status is fail, not warn."""
    host = dataclasses.replace(COMFORTABLE_HOST, system_ram_gb=14.0, disk_free_gb=5.0)
    checks = tier.evaluate_constraints(host, tier.by_name("medium"))
    assert tier.overall_status(checks) == "fail"


# --- `atlas tier`: the exit code and the printed card ------------------------

@pytest.mark.parametrize("host, expected_rc", [
    # Scripts (bootstrap, CI) gate on the exit code: a warning is no failure.
    pytest.param(dataclasses.replace(COMFORTABLE_HOST, system_ram_gb=14.0), 0,
                 id="borderline-ram-warns-and-exits-0"),
    pytest.param(dataclasses.replace(COMFORTABLE_HOST, disk_free_gb=5.0), 1,
                 id="disk-short-of-the-minimum-exits-1"),
    pytest.param(tier.Probe(has_gpu=False), 1, id="no-gpu-exits-1"),
])
def test_atlas_tier_exit_code(monkeypatch, host, expected_rc):
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: host)
    assert tier.main(["--no-color"]) == expected_rc


def test_atlas_tier_json_gives_the_probe_the_tier_its_model_one_env_and_the_checks(monkeypatch, capsys):
    """A vendor tool's VRAM in GB has noisy decimals: the JSON rounds them, in the probe and in the checks.
    The host is short of RAM, so the overall verdict is a warning."""
    host = dataclasses.replace(COMFORTABLE_HOST, vram_gb=15.9287109375, system_ram_gb=14.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: host)
    assert tier.main(["--json"]) == 0
    printed = capsys.readouterr().out
    out = json.loads(printed)
    medium, model = tier.by_name("medium"), model_registry.for_tier("medium")
    assert printed.startswith('{\n  "probe": ')
    assert out["probe"]["vram_gb"] == 15.9
    assert out["tier"] == dataclasses.asdict(medium)
    assert out["recommendation"] == model_registry.as_dict(model)
    assert out["env"] == {**medium.env_vars(), **model.env_vars()}
    assert out["constraints"][0]["name"] == "gpu_vram"
    assert out["constraints"][0]["actual"] == 15.9
    assert out["overall"] == "warn"


def test_atlas_tier_json_for_a_host_without_a_gpu_has_no_model_and_skips_the_checks(monkeypatch, capsys):
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: tier.Probe(has_gpu=False))
    monkeypatch.setattr(tier, "UNICODE_OK", False)  # the cpu tier's text has a dash that such a console cannot print
    assert tier.main(["--json"]) == 0
    printed = capsys.readouterr().out
    out = json.loads(printed)
    assert printed.isascii()
    assert out["tier"]["tier"] == "cpu"
    assert out["recommendation"] is None
    assert out["env"] == tier.by_name("cpu").env_vars()
    assert out["constraints"] == []
    assert out["overall"] == "skip"


def test_tier_card_prints_with_color_and_unicode(monkeypatch, capsys):
    # A terminal that takes color and Unicode.
    monkeypatch.setattr(tier, "UNICODE_OK", True)
    monkeypatch.setattr(display, "UNICODE_OK", True)

    tier._print_tier_card(tier.by_name("medium"), COMFORTABLE_HOST, color=True)

    assert "─" * 60 in capsys.readouterr().out  # the card's bar line


@pytest.mark.parametrize("tier_name, vram_range", [
    pytest.param("cpu", "n/a (no GPU detected)", id="no-gpu"),
    pytest.param("small", f"8 GB {tier.DASH} 12 GB", id="a-tier-with-a-cap"),
    pytest.param("xlarge", "32 GB and up", id="the-top-tier"),
])
def test_tier_card_names_the_vram_range(capsys, tier_name, vram_range):
    tier._print_tier_card(tier.by_name(tier_name), None, color=False)

    assert f"  VRAM range:    {vram_range}" in capsys.readouterr().out.splitlines()


NO_ARTIFACTS_MARKER = "[Lens NO-ARTIFACTS \u2014 G(x) will no-op]"


@pytest.mark.parametrize("lens_status, color, marker", [
    pytest.param("supported", False, "[Lens supported]", id="supported"),
    pytest.param("supported", True, tier.GREEN + "[Lens supported]" + tier.RESET, id="supported-in-color"),
    pytest.param("no-artifacts", False, NO_ARTIFACTS_MARKER, id="no-artifacts"),
    pytest.param("no-artifacts", True, tier.YELL + NO_ARTIFACTS_MARKER + tier.RESET, id="no-artifacts-in-color"),
    pytest.param("unverified", False, "", id="no-marker-for-another-status"),
])
def test_tier_card_marks_the_models_lens_status(monkeypatch, capsys, lens_status, color, marker):
    monkeypatch.setattr(display, "UNICODE_OK", True)  # the marker's dash prints as it is
    recommended = SimpleNamespace(model_display="Test Model", model_size_gb=9.6,
                                  model_file="test-model.gguf", lens_status=lens_status)
    monkeypatch.setattr(tier.model_registry, "for_tier", lambda tier_name: recommended)

    tier._print_tier_card(tier.by_name("medium"), None, color=color)

    assert f"    Model:           Test Model (9.6 GB on disk)  {marker}" in capsys.readouterr().out.splitlines()


# --- probe() -----------------------------------------------------------------

@pytest.mark.parametrize("install_dir, measured_path", [
    pytest.param(tempfile.gettempdir(), tempfile.gettempdir(),
                 id="existing-install-dir"),
    pytest.param("/nonexistent/path/does/not/exist", "/",
                 id="missing-install-dir-falls-back-to-root"),
])
def test_probe_measures_free_disk_where_atlas_is_installed(
        monkeypatch, install_dir, measured_path):
    """doctor once measured / for an install on another mount, such as
    /opt/atlas on /data (PC-055.1)."""
    measured = []

    def fake_disk_usage(path):
        measured.append(path)
        return SimpleNamespace(free=50 * 1024 ** 3)

    monkeypatch.setattr(tier.shutil, "disk_usage", fake_disk_usage)
    tier.probe(install_dir=install_dir)
    assert measured == [measured_path]


def test_ram_from_sysctl_is_the_byte_count_in_gib(monkeypatch):
    """macOS has no /proc/meminfo: `sysctl -n hw.memsize` prints the RAM
    size in bytes."""
    def no_proc_meminfo(path, *args, **kwargs):
        raise FileNotFoundError(path)
    monkeypatch.setattr(tier, "open", no_proc_meminfo, raising=False)
    sysctl = subprocess.CompletedProcess(args=[], returncode=0, stdout="34359738368\n")
    monkeypatch.setattr(tier.subprocess, "run", lambda *a, **kw: sysctl)

    assert tier._read_system_ram_gb() == 32.0


@pytest.mark.parametrize("machine", ["aarch64", "x86_64"])
def test_probe_reports_the_system_arch(monkeypatch, machine):
    """init and doctor filter backends on Probe.system_arch, so probe must
    take it from the machine string and not fall back to a default."""
    monkeypatch.setattr(tier, "detect_gpu", lambda: [])
    monkeypatch.setattr(tier.platform, "machine", lambda: machine)
    assert tier.probe().system_arch == machine


@pytest.mark.parametrize("machine, expected", [
    ("x86_64", "x86_64"),
    ("amd64", "x86_64"),
    ("x64", "x86_64"),
    ("X86_64", "x86_64"),   # case-insensitive
    ("aarch64", "aarch64"),
    ("arm64", "aarch64"),
    ("ARM64", "aarch64"),
    ("armv7l", "other"),
    ("ppc64le", "other"),
    ("riscv64", "other"),
    ("", "other"),
])
def test_arch_detect_normalizes_the_machine_string(monkeypatch, machine, expected):
    """The platform.machine() forms seen on NVIDIA sbsa, Mac arm64,
    Windows amd64 and the long tail of niche arches."""
    monkeypatch.setattr(tier.platform, "machine", lambda: machine)
    assert tier.arch_detect() == expected


# --- tiers hold hardware settings; models live in model_registry (PC-055.2) --

def test_tier_profile_has_no_model_fields():
    t = tier.by_name("medium")
    for field in ("model_file", "model_display", "model_size_gb"):
        assert not hasattr(t, field), f"TierProfile.{field} belongs in model_registry"


def test_tier_env_vars_hold_runtime_settings_and_no_model():
    env = tier.by_name("medium").env_vars()
    assert "ATLAS_MODEL_FILE" not in env
    assert "ATLAS_MODEL_NAME" not in env
    for key in ("ATLAS_CTX_SIZE", "ATLAS_PARALLEL_SLOTS",
                "ATLAS_KV_TYPE_K", "ATLAS_KV_TYPE_V"):
        assert key in env


@pytest.mark.parametrize("tier_name", ["medium", "large"])
def test_the_medium_and_large_tiers_give_two_slots_of_32k(tier_name):
    profile = tier.by_name(tier_name)

    assert profile.parallel_slots == 2
    assert profile.context_length // profile.parallel_slots == 32768


def test_each_gpu_tier_has_a_model_that_maps_back_to_it():
    """doctor.check_tier_match needs the forward and reverse lookups to
    agree. The cpu tier has no model: ATLAS needs a GPU (PC-056)."""
    for t in tier.TIERS:
        rec = model_registry.for_tier(t.tier)
        if t.tier == "cpu":
            assert rec is None
        else:
            assert rec is not None, f"no model for tier {t.tier!r}"
            assert rec.tier == t.tier
            assert model_registry.tier_for_model(rec.model_file) == t.tier


def test_unknown_names_have_no_model():
    assert model_registry.for_tier("nonexistent") is None
    assert model_registry.tier_for_model("not-a-real.gguf") is None
