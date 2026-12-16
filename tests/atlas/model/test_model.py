"""Tests for atlas.commands.model (PC-056) — the CLI command.

Network-touching paths (the actual urllib download in install) are
out of scope here — those are integration tests run against a fresh
VM. This file covers everything that runs without a network or with
mocked filesystem state:

  - list filters (--tier, --installed, --lens-supported)
  - list JSON shape
  - recommend on a host classified to a supported tier
  - install --dry-run renders correct preview
  - install refuses no-artifacts without --no-lens (the safety gate)
  - install refuses gated upstream (download_url is None)
  - install on unknown name returns 1
  - install refuses overwrite without --yes
  - remove without --yes refuses; with --yes deletes
  - remove on missing model is a no-op success
"""

import dataclasses
import json
from typing import Optional

import pytest

from atlas.commands import model, model_registry, tier


# ---------------------------------------------------------------------------
# `atlas model list`
# ---------------------------------------------------------------------------

def test_list_default_shows_all(capsys):
    rc = model.main(["list", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    for name in ("Qwen3.5-7B-Q4_K_M", "Qwen3.5-9B-Q6_K",
                 "Qwen3.5-14B-Q5_K_M", "Qwen3.5-32B-Q5_K_M"):
        assert name in out


def test_list_tier_filter(capsys):
    rc = model.main(["list", "--tier", "medium", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Qwen3.5-9B-Q6_K" in out
    assert "Qwen3.5-7B-Q4_K_M" not in out
    assert "Qwen3.5-32B-Q5_K_M" not in out


def test_list_lens_supported_filter_returns_only_9b(capsys):
    rc = model.main(["list", "--lens-supported", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Qwen3.5-9B-Q6_K" in out
    assert "Qwen3.5-14B-Q5_K_M" not in out


def test_list_installed_filter_returns_empty_on_missing_dir(tmp_path, capsys):
    rc = model.main(["list", "--installed", "--models-dir", str(tmp_path),
                     "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert out == (f"ATLAS model registry {model.DASH} models dir: {tmp_path}\n\n"
                   "  (no models match these filters)\n")


def test_list_empty_json_is_still_a_successful_response(tmp_path, capsys):
    rc = model.main(["list", "--installed", "--json", "--models-dir", str(tmp_path)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out) == {"models_dir": str(tmp_path), "models": []}


def test_list_installed_picks_up_present_file(tmp_path, capsys):
    """is_installed sees the gguf file → list --installed shows it."""
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)  # > 100 MB sanity threshold
        f.write(b"\0")
    rc = model.main(["list", "--installed", "--models-dir", str(tmp_path),
                     "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Qwen3.5-9B-Q6_K" in out


def test_list_json_structure(tmp_path, capsys):
    rc = model.main(["list", "--json", "--models-dir", str(tmp_path)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["models_dir"] == str(tmp_path)
    assert isinstance(payload["models"], list)
    # PC-056.1: three 9B quants; PC-215 added gemma-4-12b.
    assert len(payload["models"]) == 7
    nine = next(m for m in payload["models"] if m["name"] == "Qwen3.5-9B-Q6_K")
    assert nine["lens_status"] == "supported"
    assert nine["lens_calibrated"] is False
    assert nine["installed"] is False
    assert nine["installed_size_gb"] is None
    assert nine["download_url"].startswith("https://huggingface.co/")


@pytest.mark.parametrize("unicode_ok", [True, False], ids=["unicode", "ascii"])
def test_list_json_preserves_registry_fields_order_and_disk_state(
        tmp_path, monkeypatch, capsys, unicode_ok):
    base = model_registry.by_name("Qwen3.5-9B-Q6_K")
    first = dataclasses.replace(base, name="Zulu é", model_file="zulu.gguf")
    second = dataclasses.replace(base, name="Alpha", model_file="alpha.gguf")
    monkeypatch.setattr(model_registry, "REGISTRY", [first, second])
    monkeypatch.setattr(model, "UNICODE_OK", unicode_ok)
    monkeypatch.setattr(model.sys.stdout, "isatty", lambda: True)
    with (tmp_path / first.model_file).open("wb") as stream:
        stream.truncate(1024 ** 3)

    rc = model.main(["list", "--json", "--models-dir", str(tmp_path)])

    assert rc == 0
    expected = {"models_dir": str(tmp_path), "models": [
        {**dataclasses.asdict(first), "installed": True, "installed_size_gb": 1.0},
        {**dataclasses.asdict(second), "installed": False, "installed_size_gb": None},
    ]}
    captured = capsys.readouterr()
    assert captured.out == json.dumps(expected, indent=2, ensure_ascii=not unicode_ok) + "\n"
    assert captured.err == ""


@pytest.mark.parametrize("flags", [["--no-color"], ["--json"]], ids=["text", "json"])
def test_list_combines_filters_without_reordering(tmp_path, monkeypatch, capsys, flags):
    base = model_registry.by_name("Qwen3.5-9B-Q6_K")
    entries = [
        dataclasses.replace(base, name="Zulu"),
        dataclasses.replace(base, name="Alpha"),
        dataclasses.replace(base, name="Other tier", tier="small"),
        dataclasses.replace(base, name="No lens", lens_status="no-artifacts"),
        dataclasses.replace(base, name="Missing", model_file="missing.gguf"),
    ]
    monkeypatch.setattr(model_registry, "REGISTRY", entries)
    with (tmp_path / base.model_file).open("wb") as stream:
        stream.truncate(1024 ** 3)

    rc = model.main(["list", "--tier", "medium", "--installed", "--lens-supported",
                     "--models-dir", str(tmp_path), *flags])

    assert rc == 0
    out = capsys.readouterr().out
    assert out.index("Zulu") < out.index("Alpha")
    for excluded in ("Other tier", "No lens", "Missing"):
        assert excluded not in out


@pytest.mark.parametrize("installed,url,gated,token,label,tone", [
    pytest.param(True, None, True, None, "installed", "green", id="installed-before-url"),
    pytest.param(True, "https://example.com/m.gguf", True, None,
                 "installed", "green", id="installed-before-token"),
    pytest.param(False, None, True, "hf_test", "(no download URL)", "dim", id="url-before-token"),
    pytest.param(False, None, True, None, "(no download URL)", "dim", id="url-before-gate"),
    pytest.param(False, "https://example.com/m.gguf", True, None,
                 "(requires HF_TOKEN)", "yellow", id="token-needed"),
    pytest.param(False, "https://example.com/m.gguf", True, "hf_test",
                 "gated, HF_TOKEN present", "dim", id="token-present"),
    pytest.param(False, "https://example.com/m.gguf", False, "hf_test",
                 "not installed", "dim", id="ungated-with-token"),
    pytest.param(False, "https://example.com/m.gguf", False, None,
                 "not installed", "dim", id="ungated-without-token"),
])
@pytest.mark.parametrize("tty,flags,colors", [
    pytest.param(True, [], {"bold": "\033[1m", "reset": "\033[0m", "dim": "\033[2m",
                            "green": "\033[32m", "yellow": "\033[33m"}, id="color"),
    pytest.param(True, ["--no-color"], dict.fromkeys(
        ("bold", "reset", "dim", "green", "yellow"), ""), id="no-color"),
    pytest.param(False, [], dict.fromkeys(
        ("bold", "reset", "dim", "green", "yellow"), ""), id="pipe"),
])
def test_list_status_precedence_and_table_output(
        tmp_path, monkeypatch, capsys, installed, url, gated, token, label, tone, tty, flags, colors):
    entry = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                download_url=url, requires_hf_token=gated,
                                model_size_gb=1.0, lens_calibrated=True)
    monkeypatch.setattr(model_registry, "REGISTRY", [entry])
    monkeypatch.setattr(model_registry, "is_installed", lambda m, directory: installed)
    monkeypatch.setattr(model_registry, "installed_size_gb", lambda m, directory: 1.0)
    monkeypatch.setattr(model, "_hf_token", lambda: token)
    monkeypatch.setattr(model, "UNICODE_OK", False)
    monkeypatch.setattr(model.sys.stdout, "isatty", lambda: tty)

    rc = model.main(["list", "--models-dir", str(tmp_path), *flags])

    assert rc == 0
    bold, reset, dim = colors["bold"], colors["reset"], colors["dim"]
    assert capsys.readouterr().out == (
        f"{bold}ATLAS model registry{reset} {model.DASH} models dir: {tmp_path}\n\n"
        f"  [OK]    {bold}Qwen3.5-9B-Q6_K{reset}\n"
        f"      tier: medium  size:   1.0 GB  Lens supported  {model.DASH}  "
        f"{colors[tone]}{label}{reset}\n\n"
        f"  {dim}Run `atlas model install <name>` to download. A model marked "
        "Lens no-artifacts installs only with --no-lens, and ATLAS stops agent work "
        "on it until it has its own Lens bundle (`atlas bench`, then "
        f"`atlas lens build --from-results`).{reset}\n")


@pytest.mark.parametrize("lens,calibrated,installed,size,calibration_note,size_note", [
    pytest.param("supported", False, True, 1.0, True, False, id="legacy-bundle"),
    pytest.param("supported", False, False, None, True, False, id="legacy-uninstalled"),
    pytest.param("supported", True, True, 1.0, False, False, id="calibrated"),
    pytest.param("no-artifacts", False, True, 1.0, False, False, id="no-artifacts"),
    pytest.param("unverified", False, True, 1.0, False, False, id="unverified"),
    pytest.param("supported", True, False, 0.1, False, False, id="incomplete-file"),
    pytest.param("supported", True, True, None, False, False, id="file-disappeared"),
    pytest.param("supported", True, True, 0.5, False, False, id="lower-boundary"),
    pytest.param("supported", True, True, 1.5, False, False, id="upper-boundary"),
    pytest.param("supported", True, True, 0.49, False, True, id="too-small"),
    pytest.param("supported", True, True, 1.51, False, True, id="too-large"),
    pytest.param("supported", False, True, 2.0, True, True, id="both-warnings"),
])
@pytest.mark.parametrize("flags,yellow,reset", [
    pytest.param(["--no-color"], "", "", id="plain"),
    pytest.param([], "\033[33m", "\033[0m", id="color"),
])
def test_list_calibration_and_size_warnings(
        tmp_path, monkeypatch, capsys, lens, calibrated, installed, size,
        calibration_note, size_note, flags, yellow, reset):
    entry = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                lens_status=lens, lens_calibrated=calibrated, model_size_gb=1.0)
    monkeypatch.setattr(model_registry, "REGISTRY", [entry])
    monkeypatch.setattr(model_registry, "is_installed", lambda m, directory: installed)
    monkeypatch.setattr(model_registry, "installed_size_gb", lambda m, directory: size)
    monkeypatch.setattr(model.sys.stdout, "isatty", lambda: True)

    rc = model.main(["list", "--models-dir", str(tmp_path), *flags])

    assert rc == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(f"Lens {lens}  {model.DASH}" in line for line in lines)
    warnings = [line for line in lines if "Lens calibration:" in line or "note:" in line]
    calibration = (f"      {yellow}Lens calibration: legacy bundle; run `atlas lens build` "
                   f"before production use{reset}")
    size_warning = (f"      {yellow}note: on-disk size {size or 0:.1f} GB differs "
                    f"from registered 1.0 GB{reset}")
    assert (calibration in warnings) == calibration_note
    assert (size_warning in warnings) == size_note
    assert len(warnings) == calibration_note + size_note


# ---------------------------------------------------------------------------
# `atlas model recommend`
# ---------------------------------------------------------------------------

def test_recommend_on_medium_tier_returns_supported(monkeypatch, capsys):
    """Mock the tier classifier so the test doesn't depend on the host's
    actual GPU. Classify as medium → recommend should print the
    gemma model as the Lens-supported tier-default."""
    fake = tier.Probe(has_gpu=True, gpu_name="Test GPU", vram_gb=16.0,
                      gpu_count=1, system_ram_gb=32.0, cpu_cores=8,
                      disk_free_gb=100.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Detected tier: medium" in out
    assert "gemma-4-12b-it-Q4_K_M" in out
    assert "Lens supported" in out
    assert "Calibration required" in out


def test_recommend_on_xlarge_surfaces_the_supported_fallback(monkeypatch, capsys):
    """On xlarge hardware, the tier-default (32B) is no-artifacts, so
    recommend should surface the Lens-supported model as the fallback."""
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0,
                      gpu_count=1, system_ram_gb=128.0, cpu_cores=32,
                      disk_free_gb=500.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Detected tier: xlarge" in out
    assert "Qwen3.5-32B-Q5_K_M" in out
    assert "no Lens artifacts" in out
    assert "Recommended fallback" in out
    assert "gemma-4-12b-it-Q4_K_M" in out


def test_recommend_json_includes_fallback_when_default_unsupported(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0,
                      gpu_count=1, system_ram_gb=128.0, cpu_cores=32,
                      disk_free_gb=500.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["host_tier"] == "xlarge"
    assert payload["recommendation"]["name"] == "Qwen3.5-32B-Q5_K_M"
    assert payload["fallback"] is not None
    assert payload["fallback"]["name"] == "gemma-4-12b-it-Q4_K_M"


def test_recommend_json_no_fallback_when_default_supported(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="Test", vram_gb=16.0,
                      gpu_count=1, system_ram_gb=32.0, cpu_cores=8,
                      disk_free_gb=100.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["host_tier"] == "medium"
    assert payload["recommendation"]["name"] == "gemma-4-12b-it-Q4_K_M"
    assert payload["fallback"] is None


# ---------------------------------------------------------------------------
# `atlas model install` — safety gates (no network paths covered)
# ---------------------------------------------------------------------------

def test_install_unknown_name_returns_1(capsys):
    rc = model.main(["install", "Llama-Made-Up", "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "Unknown model" in out


def test_install_no_artifacts_refused_without_no_lens_flag(tmp_path, capsys):
    """Safety gate: refuse to install a model with no Lens artifacts
    unless the user passes --no-lens: ATLAS stops agent work on such a
    model until it has its own Lens bundle."""
    rc = model.main(["install", "Qwen3.5-14B-Q5_K_M", "--dry-run",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "Refusing" in out
    assert "no-artifacts" in out
    assert "--no-lens" in out


def test_install_dry_run_for_supported_model_prints_url(tmp_path, capsys):
    rc = model.main(["install", "Qwen3.5-9B-Q6_K", "--dry-run",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "DRY-RUN" in out
    assert "huggingface.co/unsloth/Qwen3.5-9B-GGUF" in out
    assert str(tmp_path) in out
    assert "SHA256" in out  # 9B has a verified sha256


def test_install_refuses_overwrite_without_yes(tmp_path, capsys):
    """If the target file already exists, refuse without --yes."""
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(7 * 1024 ** 3)  # 7 GB sparse file
        f.write(b"\0")
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "already exists" in out
    assert "--yes" in out


def test_install_url_makes_an_entry_of_its_own_for_an_unregistered_gguf(tmp_path, capsys):
    """--url: the file name comes from the URL, the entry carries no SHA pin,
    and the file goes to --models-dir."""
    rc = model.main(["install", "--url", "https://models.example.test/org/My-Model-Q4_K_M.gguf",
                     "--models-dir", str(tmp_path), "--dry-run", "--no-color"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Unregistered model (--url): no SHA pin" in out
    assert f"Target: {tmp_path / 'My-Model-Q4_K_M.gguf'}" in out
    assert "SHA256:" not in out


def test_install_url_that_names_no_gguf_is_refused(tmp_path, capsys):
    rc = model.main(["install", "--url", "https://models.example.test/org/README.md",
                     "--models-dir", str(tmp_path), "--dry-run", "--no-color"])
    assert rc == 1
    assert "Could not infer a .gguf filename from the URL." in capsys.readouterr().out


@pytest.mark.parametrize("probe, expected_rc, downloads", [
    (tier.Probe(has_gpu=True, gpu_vendor="nvidia", gpu_name="RTX 3050", vram_gb=8.0), 1, []),
    (tier.Probe(has_gpu=True, gpu_vendor="nvidia", gpu_name="RTX 3080", vram_gb=10.0),
     0, ["gemma-4-12b-it-Q4_K_M"]),
    (tier.Probe(has_gpu=False), 0, ["gemma-4-12b-it-Q4_K_M"]),
], ids=["8-gb-stops", "10-gb-continues", "no-gpu-continues"])
def test_install_require_fit_stops_before_the_download_of_a_misfit(
        tmp_path, monkeypatch, capsys, probe, expected_rc, downloads):
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: probe)
    monkeypatch.setattr(model, "_enough_free_disk", lambda m, models_dir, color: True)
    download_calls = []

    def record_download(m, target, color, resume=True):
        download_calls.append(m.name)
        return 0
    monkeypatch.setattr(model, "_stream_download", record_download)

    rc = model.main(["install", "gemma-4-12b-it-Q4_K_M", "--require-fit", "--no-artifacts",
                     "--models-dir", str(tmp_path), "--no-color"])

    out = capsys.readouterr().out
    misfit_text = ("gemma-4-12b-it-Q4_K_M most likely does not fit the graphics memory: "
                   "by estimate it needs 9.6 GiB and the budget is 8.0 GiB.\n"
                   "  Nothing was downloaded.\n")
    assert rc == expected_rc
    assert download_calls == downloads
    assert (misfit_text in out) is (expected_rc == 1)


def test_install_refuses_when_the_models_disk_has_no_room(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace
    monkeypatch.setattr(model.shutil, "disk_usage", lambda _path: SimpleNamespace(
        total=10 * 1024 ** 3, used=9 * 1024 ** 3, free=1024 ** 3))

    def no_download(*a, **kw):
        raise AssertionError("the install must stop before it downloads")

    monkeypatch.setattr(urllib.request, "urlopen", no_download)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "Insufficient disk: 1.0 GB free" in out


# ---------------------------------------------------------------------------
# `atlas model remove`
# ---------------------------------------------------------------------------

def test_remove_unknown_name_returns_1(capsys):
    rc = model.main(["remove", "Llama-Made-Up", "--no-color"])
    assert rc == 1


def test_remove_missing_file_is_idempotent_zero(tmp_path, capsys):
    """If the model isn't installed, remove is a no-op success."""
    rc = model.main(["remove", "Qwen3.5-9B-Q6_K", "--yes",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0


def test_remove_without_yes_refuses(tmp_path, capsys):
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    rc = model.main(["remove", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    assert p.exists(), "remove without --yes must not delete the file"


def test_remove_with_yes_deletes(tmp_path, capsys):
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    rc = model.main(["remove", "Qwen3.5-9B-Q6_K", "--yes",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    assert not p.exists(), "remove --yes must delete the file"


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

def test_models_dir_env_var_honored(tmp_path, monkeypatch, capsys):
    """ATLAS_MODELS_DIR env var should take precedence when --models-dir
    isn't given."""
    monkeypatch.setenv("ATLAS_MODELS_DIR", str(tmp_path))
    rc = model.main(["list", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["models_dir"] == str(tmp_path)


def test_models_dir_flag_overrides_env(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATLAS_MODELS_DIR", "/some/other/place")
    rc = model.main(["list", "--json", "--models-dir", str(tmp_path)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["models_dir"] == str(tmp_path)


# ---------------------------------------------------------------------------
# PC-056.1 — install hardening: HF_TOKEN gate, list rendering with auth
# ---------------------------------------------------------------------------

def _use_a_registry_of_one_gated_entry(monkeypatch):
    """No entry of the real registry needs a HuggingFace token today, so the
    token gate is tested on a stand-in: the 7B entry with a download URL and
    the token flag. Nothing is downloaded."""
    entry = dataclasses.replace(
        model_registry.by_name("Qwen3.5-7B-Q4_K_M"),
        download_url=("https://huggingface.co/example/gated-GGUF/resolve/"
                      "0123abcd/Qwen3.5-7B-Q4_K_M.gguf"),
        sha256="0" * 64, requires_hf_token=True)
    monkeypatch.setattr(model_registry, "REGISTRY", [entry])
    return entry


def test_install_without_a_download_source_says_so_and_names_url(tmp_path,
                                                                  capsys):
    rc = model.main(["install", "Qwen3.5-7B-Q4_K_M", "--no-lens",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "ATLAS has no download source for this model" in out
    assert "atlas model install --url <url>" in out


def test_install_gated_without_hf_token_refuses_with_helpful_msg(tmp_path,
                                                                   monkeypatch,
                                                                   capsys):
    """Gated entries (requires_hf_token=True) refuse early when HF_TOKEN
    is not in the env, with the helpful 'set HF_TOKEN' message."""
    _use_a_registry_of_one_gated_entry(monkeypatch)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)
    rc = model.main(["install", "Qwen3.5-7B-Q4_K_M", "--no-lens",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "requires HuggingFace authentication" in out
    assert "HF_TOKEN" in out
    assert "huggingface.co/settings/tokens" in out


def test_install_gated_with_hf_token_proceeds_to_dry_run(tmp_path,
                                                          monkeypatch,
                                                          capsys):
    """With HF_TOKEN set, the gated check passes — dry-run prints the URL."""
    entry = _use_a_registry_of_one_gated_entry(monkeypatch)
    monkeypatch.setenv("HF_TOKEN", "hf_dummy_test_token")
    rc = model.main(["install", "Qwen3.5-7B-Q4_K_M", "--no-lens",
                     "--dry-run", "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "DRY-RUN" in out
    assert entry.download_url in out


def test_install_alt_token_env_var_also_honored(tmp_path, monkeypatch, capsys):
    """HUGGING_FACE_HUB_TOKEN (HF SDK alt spelling) should work too."""
    _use_a_registry_of_one_gated_entry(monkeypatch)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setenv("HUGGING_FACE_HUB_TOKEN", "hf_dummy_alt")
    rc = model.main(["install", "Qwen3.5-7B-Q4_K_M", "--no-lens",
                     "--dry-run", "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0


def test_list_renders_requires_hf_token_marker_without_token(tmp_path,
                                                              monkeypatch,
                                                              capsys):
    _use_a_registry_of_one_gated_entry(monkeypatch)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)
    rc = model.main(["list", "--tier", "small", "--models-dir", str(tmp_path),
                     "--no-color"])
    assert rc == 0
    assert "requires HF_TOKEN" in capsys.readouterr().out


def test_list_renders_token_present_marker_with_token(tmp_path, monkeypatch,
                                                       capsys):
    _use_a_registry_of_one_gated_entry(monkeypatch)
    monkeypatch.setenv("HF_TOKEN", "hf_dummy")
    rc = model.main(["list", "--tier", "small", "--models-dir", str(tmp_path),
                     "--no-color"])
    assert rc == 0
    assert "HF_TOKEN present" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# PC-056.1 — atlas model verify subcommand
# ---------------------------------------------------------------------------

def test_verify_no_installed_models_returns_0(tmp_path, capsys):
    rc = model.main(["verify", "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    assert "No installed models" in capsys.readouterr().out


def test_verify_unknown_name_returns_1(capsys):
    rc = model.main(["verify", "Llama-Made-Up", "--no-color"])
    assert rc == 1


def test_verify_corrupted_file_detects_mismatch(tmp_path, capsys):
    """Sparse file with wrong contents → SHA mismatch → exit 1 + helpful
    message about re-installing."""
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    rc = model.main(["verify", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path),
                     "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "MISMATCH" in out
    assert "atlas model install" in out


def test_verify_no_expected_sha_reports_skipped(tmp_path, capsys):
    """A file that's installed but registry has no expected SHA → status
    'no-expected', exit 0 (we can't tell if it's corrupt or not)."""
    p = tmp_path / "Qwen3.5-7B-Q4_K_M.gguf"  # registry sha256=None
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    rc = model.main(["verify", "Qwen3.5-7B-Q4_K_M", "--models-dir",
                     str(tmp_path), "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "no expected SHA256" in out


def test_verify_json_includes_per_model_results(tmp_path, capsys):
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    rc = model.main(["verify", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path),
                     "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["models_dir"] == str(tmp_path)
    assert payload["any_mismatch"] is True  # corrupted file
    assert len(payload["results"]) == 1
    r = payload["results"][0]
    assert r["name"] == "Qwen3.5-9B-Q6_K"
    assert r["match"] == "mismatch"
    assert rc == 1


# ---------------------------------------------------------------------------
# PC-056.2 — concurrent install lock (item A)
# ---------------------------------------------------------------------------

def test_install_lock_acquire_and_release(tmp_path):
    """First acquire succeeds; second on the same target fails until
    the first releases."""
    target = str(tmp_path / "foo.gguf.part")
    lock1 = model._acquire_install_lock(target, color=False)
    assert lock1 is not None
    lock2 = model._acquire_install_lock(target, color=False)
    assert lock2 is None, "concurrent acquire should refuse"
    model._release_install_lock(lock1)
    lock3 = model._acquire_install_lock(target, color=False)
    assert lock3 is not None, "acquire after release should succeed"
    model._release_install_lock(lock3)


def test_install_lock_stale_pid_reclaimed(tmp_path):
    """A lock file owned by a dead PID is reclaimed automatically."""
    target = str(tmp_path / "foo.gguf.part")
    lock_path = target + ".lock"
    # PID 99999999 almost certainly doesn't exist on this system
    with open(lock_path, "w") as f:
        f.write("99999999\n0\n")
    lock = model._acquire_install_lock(target, color=False)
    assert lock is not None, "stale lock should be reclaimed"
    model._release_install_lock(lock)


def test_install_lock_unparseable_lock_reclaimed(tmp_path):
    """A lock file with garbage contents should also be reclaimed —
    something else corrupted it; not a real holder."""
    target = str(tmp_path / "foo.gguf.part")
    lock_path = target + ".lock"
    with open(lock_path, "w") as f:
        f.write("not-a-pid")
    lock = model._acquire_install_lock(target, color=False)
    assert lock is not None
    model._release_install_lock(lock)


def test_install_lock_live_pid_refused(tmp_path, capsys):
    """A lock file owned by THIS process (definitely alive) should
    refuse the second acquire and print a helpful message."""
    target = str(tmp_path / "foo.gguf.part")
    lock_path = target + ".lock"
    import os as _os
    with open(lock_path, "w") as f:
        f.write(f"{_os.getpid()}\n0\n")
    lock = model._acquire_install_lock(target, color=False)
    assert lock is None
    out = capsys.readouterr().out
    assert "Another install is already in progress" in out
    assert str(_os.getpid()) in out


def test_release_install_lock_handles_none():
    """Defensive: release(None) is a no-op, never raises."""
    model._release_install_lock(None)


def test_release_install_lock_handles_missing_file(tmp_path):
    """If the lock file was already removed by something else, release
    must not crash."""
    model._release_install_lock(str(tmp_path / "nonexistent.lock"))


# ---------------------------------------------------------------------------
# PC-056.2 — oversized .part detection (item B)
# ---------------------------------------------------------------------------

def _stub_ample_disk(monkeypatch):
    """Pretend the models partition has plenty of room so the disk
    pre-check never short-circuits tests that target later gates —
    hosts running this suite may have less free disk than a 9B model."""
    from types import SimpleNamespace
    monkeypatch.setattr(
        model.shutil, "disk_usage",
        lambda _path: SimpleNamespace(total=2 * 1024 ** 4,
                                      used=0, free=2 * 1024 ** 4))


def test_install_oversized_part_refused(tmp_path, monkeypatch, capsys):
    """If existing .part is wildly larger than the registered model
    size, install must refuse rather than send Range: bytes=N- with
    N > total."""
    _stub_ample_disk(monkeypatch)
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    # Registered size is 6.94 GB. Make a sparse .part of 20 GB —
    # well over the 5% slack threshold.
    with open(p, "wb") as f:
        f.seek(20 * 1024 ** 3)
        f.write(b"\0")
    rc = model.main(["install", "Qwen3.5-9B-Q6_K", "--models-dir",
                     str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "larger than the expected model size" in out
    assert "rm " in out  # remediation includes manual delete
    assert "--no-resume" in out


def test_install_oversized_part_within_slack_does_not_refuse(tmp_path,
                                                               monkeypatch,
                                                               capsys):
    """A .part within 5% slack of the expected size should be accepted
    by the oversized check (other gates may still refuse). We just
    verify the oversized message doesn't fire."""
    # Disable network — we just want to reach the oversized check, not
    # actually download. Use --dry-run-style by failing before download
    # via a stubbed urlopen that immediately raises.
    _stub_ample_disk(monkeypatch)
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    # ~7.0 GB — within 5% of the registered 6.94 GB
    with open(p, "wb") as f:
        f.seek(int(7.0 * 1024 ** 3))
        f.write(b"\0")

    def fake_urlopen(*a, **kw):
        raise urllib.error.URLError("network disabled in test")

    import atlas.commands.model as model_mod
    monkeypatch.setattr(model_mod.urllib.request, "urlopen", fake_urlopen)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K", "--models-dir",
                     str(tmp_path), "--no-color"])
    # We expect failure (network stubbed) but NOT the oversized message.
    assert rc == 1
    out = capsys.readouterr().out
    assert "larger than the expected model size" not in out


# ---------------------------------------------------------------------------
# PC-056.2 — mocked urlopen download path tests (item C)
# ---------------------------------------------------------------------------

class _FakeHTTPResponse:
    """Minimal response mock that mimics what urllib's urlopen returns:
    a context manager exposing .headers, .getcode(), and .read(n)."""
    def __init__(self, body: bytes, status: int = 200,
                 headers: Optional[dict] = None):
        self._buf = body
        self._pos = 0
        self._status = status
        # Use a plain dict — model.py only calls .headers.get(name).
        self.headers = headers or {"Content-Length": str(len(body))}

    # urllib uses .getcode() in some versions, .status in others.
    def getcode(self):
        return self._status

    def read(self, n=-1):
        if n is None or n < 0:
            chunk = self._buf[self._pos:]
            self._pos = len(self._buf)
        else:
            chunk = self._buf[self._pos:self._pos + n]
            self._pos += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _install_with_fake_urlopen(monkeypatch, body: bytes, status: int = 200,
                                expect_range_offset: Optional[int] = None,
                                content_range_total: Optional[int] = None,
                                captured: Optional[list] = None,
                                raise_for: Optional[Exception] = None):
    """Wire up a fake urlopen that returns the given body. If captured is
    a list, each Request is appended to it for header inspection."""
    import atlas.commands.model as model_mod

    def fake(req, timeout=60):
        if captured is not None:
            captured.append(req)
        if raise_for is not None:
            raise raise_for
        if expect_range_offset is not None and status == 206:
            # Server is ack'ing a Range request — return only the
            # remaining slice of body (model.py concats with range_start
            # bytes already on disk to produce the full file).
            slice_body = body[expect_range_offset:]
            headers = {"Content-Length": str(len(slice_body))}
            if content_range_total is not None:
                headers["Content-Range"] = (
                    f"bytes {expect_range_offset}-{content_range_total - 1}"
                    f"/{content_range_total}")
            return _FakeHTTPResponse(slice_body, status=206, headers=headers)
        return _FakeHTTPResponse(body, status=status,
                                  headers={"Content-Length": str(len(body))})

    monkeypatch.setattr(model_mod.urllib.request, "urlopen", fake)


def test_download_fresh_install_succeeds_with_correct_sha(tmp_path, monkeypatch,
                                                            capsys):
    """End-to-end happy path: 200 GB body of zeros (mocked as 101 MB to
    pass the size sanity threshold), SHA matches, file is renamed into
    place."""
    body = b"\0" * (101 * 1024 * 1024)  # 101 MB
    expected_sha = hashlib.sha256(body).hexdigest()

    # Patch the registry temporarily so the 9B's expected sha matches our body.
    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,  # 101 MB — keeps the disk-space check happy
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=expected_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    _install_with_fake_urlopen(monkeypatch, body=body, status=200)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "SHA256 verified" in out
    assert (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf.part").exists()


def test_download_sha_mismatch_deletes_part(tmp_path, monkeypatch, capsys):
    """If the body's SHA doesn't match registry — delete .part, exit 1."""
    body = b"\0" * (101 * 1024 * 1024)
    wrong_sha = "f" * 64  # definitely not the SHA of zero bytes

    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=wrong_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    _install_with_fake_urlopen(monkeypatch, body=body, status=200)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "mismatch" in out.lower()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf.part").exists()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()


def test_gemma_install_uses_the_pin_and_refuses_another_file(
        tmp_path, monkeypatch, capsys):
    """The real Gemma entry downloads from the selected revision, and a
    body with another SHA-256 is refused and leaves no file."""
    gemma = dataclasses.replace(
        model_registry.by_name("gemma-4-12b-it-Q4_K_M"), model_size_gb=0.11)
    monkeypatch.setattr(model_registry, "REGISTRY", [gemma])
    requests = []
    _install_with_fake_urlopen(monkeypatch,
                               body=b"\0" * (101 * 1024 * 1024),
                               captured=requests)
    rc = model.main(["install", gemma.name, "--no-artifacts",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1, capsys.readouterr().out
    out = capsys.readouterr().out
    assert requests[0].full_url == gemma.download_url
    assert "mismatch" in out.lower()
    assert not (tmp_path / gemma.model_file).exists()
    assert not (tmp_path / f"{gemma.model_file}.part").exists()


def test_download_resume_continues_hash_correctly(tmp_path, monkeypatch, capsys):
    """Existing .part contains the first half of the body; mocked server
    returns the second half via 206. Final SHA should match the WHOLE body."""
    full_body = b"x" * (101 * 1024 * 1024)
    half = len(full_body) // 2
    expected_sha = hashlib.sha256(full_body).hexdigest()

    # Pre-populate .part with the first half
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(full_body[:half])

    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=expected_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    _install_with_fake_urlopen(monkeypatch, body=full_body, status=206,
                                 expect_range_offset=half,
                                 content_range_total=len(full_body))
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "Resuming from byte" in out
    assert "SHA256 verified" in out


def test_download_server_ignores_range_restarts_cleanly(tmp_path,
                                                          monkeypatch,
                                                          capsys):
    """If we send Range but server returns 200 (ignoring the range), we
    should restart from byte 0, NOT corrupt the hash by counting the
    .part bytes twice."""
    full_body = b"y" * (101 * 1024 * 1024)
    expected_sha = hashlib.sha256(full_body).hexdigest()

    # Pre-populate .part with junk that would make the hash wrong if
    # we mistakenly fold it into the digest after the server-ignores-range
    # restart.
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(b"GARBAGE" * 10000)  # ~70 KB of junk

    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=expected_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    # Server returns 200 (full body) even though we sent Range —
    # model.py's restart-from-zero logic should reset the hash.
    _install_with_fake_urlopen(monkeypatch, body=full_body, status=200)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "Server ignored Range" in out
    assert "SHA256 verified" in out


@pytest.mark.parametrize("download_url, header", [
    pytest.param(None, "Bearer hf_test_xyz", id="a download from Hugging Face carries the token"),
    pytest.param("https://models.example.test/Qwen3.5-9B-Q6_K.gguf", None,
                 id="a --url download from another host carries none"),
    pytest.param("https://not-huggingface.co/Qwen3.5-9B-Q6_K.gguf", None,
                 id="a host whose name only ends like Hugging Face's carries none"),
])
def test_download_sends_the_hf_token_only_to_hugging_face(tmp_path, monkeypatch, capsys, download_url, header):
    """With HF_TOKEN set, a download from Hugging Face carries the header
    Authorization: Bearer <token>, and a download from another host none."""
    monkeypatch.setenv("HF_TOKEN", "hf_test_xyz")
    body = b"z" * (101 * 1024 * 1024)
    expected_sha = hashlib.sha256(body).hexdigest()

    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=download_url or original.download_url, sha256=expected_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    captured: list = []
    _install_with_fake_urlopen(monkeypatch, body=body, status=200,
                                 captured=captured)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0, capsys.readouterr().out
    assert len(captured) == 1
    # Request stores headers with capitalized first letter.
    assert captured[0].get_header("Authorization") == header


def test_download_401_keeps_part_for_retry(tmp_path, monkeypatch, capsys):
    """401 from the server should NOT delete .part — user may set
    HF_TOKEN and retry. Helpful message should fire."""
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)
    _stub_ample_disk(monkeypatch)

    err = urllib.error.HTTPError(
        url="https://example/x", code=401, msg="Unauthorized",
        hdrs=None, fp=None)
    _install_with_fake_urlopen(monkeypatch, body=b"", raise_for=err)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "HTTP 401" in out or "401" in out
    assert "HF_TOKEN" in out


# Imports needed for the mocked-urlopen fixtures
import hashlib
import urllib.error
import urllib.request


# ---------------------------------------------------------------------------
# Artifact auto-download (#32 follow-up: lens + ASA fetched after gguf)
# ---------------------------------------------------------------------------

def test_registry_has_lens_and_asa_urls_for_qwen_9b_q6k():
    """The Q6_K record is the lead's reference setup — Lens + ASA both
    'supported' status MUST have download URLs populated, otherwise
    `atlas model install` can't fetch them and the user ends up with
    cost_field.pt + ast_edit_steering.gguf missing."""
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    assert m.lens_status == "supported"
    assert m.lens_artifact_url_base is not None
    assert "huggingface.co" in m.lens_artifact_url_base
    assert m.asa_status == "supported"
    assert m.asa_artifact_url_base is not None


def _patch_registry_artifact_hashes(monkeypatch, name: str, body: bytes):
    """Point the registry entry's per-artifact hashes at the fake body the
    test serves, so download verification passes on fixture bytes."""
    import dataclasses
    import atlas.commands.model_registry as reg

    digest = hashlib.sha256(body).hexdigest()
    original_by_name = reg.by_name
    entry = original_by_name(name)
    patched = dataclasses.replace(
        entry,
        lens_artifact_sha256={f: digest for f in entry.lens_artifact_files},
        asa_artifact_sha256={f: digest for f in entry.asa_artifact_files},
    )

    def fake_by_name(query):
        if query == name:
            return patched
        return original_by_name(query)

    monkeypatch.setattr(reg, "by_name", fake_by_name)


def test_install_artifacts_uses_url_base_plus_filename(tmp_path, monkeypatch):
    """`atlas model install-artifacts <name>` should hit
    lens_artifact_url_base + each filename for the lens files, and
    asa_artifact_url_base + filename for the ASA file. Cheap to verify
    by capturing the URL of each Request that hits urlopen."""
    captured: list = []
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200,
                                captured=captured)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K",
                                    b"FAKE_BLOB")

    # Force lens dir into tmp_path so we don't pollute the repo.
    lens_dir = tmp_path / "lens"
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(lens_dir))

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    # Should have fetched 1 lens file + 1 asa file = 2 requests.
    urls = [r.full_url for r in captured]
    assert any("cost_field.pt" in u for u in urls)
    assert any("ast_edit_steering.gguf" in u for u in urls)
    # All URLs should be rooted at the registered base, not random.
    for u in urls:
        assert u.startswith("https://huggingface.co/datasets/itigges22/ATLAS/")
    # Files should land in the right dirs.
    assert (lens_dir / "cost_field.pt").is_file()
    assert (tmp_path / "ast_edit_steering.gguf").is_file()
    assert (tmp_path / "ast_edit_steering.gguf.model").read_text().strip() == \
        "Qwen3.5-9B-Q6_K"


def test_install_artifacts_skips_already_present_files(tmp_path, monkeypatch,
                                                         capsys):
    """If lens / asa files already exist on disk, the default behavior
    is skip them (don't re-download). --force-artifacts overrides."""
    lens_dir = tmp_path / "lens"
    lens_dir.mkdir()
    (lens_dir / "cost_field.pt").write_bytes(b"already here")
    (lens_dir / "model_identity.json").write_text('{"model": "Qwen3.5-9B-Q6_K", "embedding_dim": 4096}')
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"already here")
    (tmp_path / "ast_edit_steering.gguf.model").write_text(
        "Qwen3.5-9B-Q6_K\n"
    )

    monkeypatch.setenv("ATLAS_LENS_MODELS", str(lens_dir))
    captured: list = []
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200,
                                captured=captured)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    # Default behavior: no urlopen calls because all files were present.
    assert len(captured) == 0
    # Existing content untouched.
    assert (lens_dir / "cost_field.pt").read_bytes() == b"already here"

    # --force-artifacts: re-download even though files exist.
    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path),
                     "--force-artifacts", "--no-color"])
    assert rc == 0
    assert len(captured) == 3  # all three re-fetched
    assert (lens_dir / "cost_field.pt").read_bytes() == b"NEW"


def test_install_artifacts_replaces_cross_model_asa_vector(tmp_path,
                                                            monkeypatch):
    vector = tmp_path / "ast_edit_steering.gguf"
    vector.write_bytes(b"wrong vector")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("other-model\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    captured = []
    _install_with_fake_urlopen(monkeypatch, body=b"selected vector", status=200,
                                captured=captured)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K",
                                    b"selected vector")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    assert vector.read_bytes() == b"selected vector"
    assert (tmp_path / "ast_edit_steering.gguf.model").read_text().strip() == \
        "Qwen3.5-9B-Q6_K"


def test_install_artifacts_activates_an_unverified_vector(tmp_path, monkeypatch):
    """Steering is always on. An unverified vector (gemma: never A/B
    measured) is installed and marked for its model like a supported one;
    the registry status labels the evidence and switches nothing."""
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"gemma vector", status=200,
                                captured=[])
    _patch_registry_artifact_hashes(monkeypatch, "gemma-4-12b-it-Q4_K_M",
                                    b"gemma vector")

    rc = model.main(["install-artifacts", "gemma-4-12b-it-Q4_K_M",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 0
    assert (tmp_path / "ast_edit_steering.gguf").read_bytes() == b"gemma vector"
    assert (tmp_path / "ast_edit_steering.gguf.model").read_text().strip() == \
        "gemma-4-12b-it-Q4_K_M"


def test_install_artifacts_rejects_hash_mismatch(tmp_path, monkeypatch, capsys):
    """A downloaded artifact whose bytes don't match the registry hash
    must fail the install and leave nothing at the target path — lens
    .pt files are deserialized by the lens service, so a tampered or
    silently re-published file must not land on disk as trusted."""
    captured: list = []
    _install_with_fake_urlopen(monkeypatch, body=b"TAMPERED", status=200,
                                captured=captured)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K",
                                    b"what was published")

    lens_dir = tmp_path / "lens"
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(lens_dir))

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "SHA-256 mismatch" in out
    # Neither the artifact nor its .part temp file may remain.
    assert not (lens_dir / "cost_field.pt").exists()
    assert not (lens_dir / "cost_field.pt.part").exists()
    assert not (tmp_path / "ast_edit_steering.gguf").exists()


def test_install_no_artifacts_flag_skips_artifact_download(tmp_path, monkeypatch,
                                                              capsys):
    """`--no-artifacts` on the main `install` command skips lens + ASA
    fetch. Useful for air-gapped installs or when training Lens locally."""
    body = b"\0" * (101 * 1024 * 1024)
    expected_sha = hashlib.sha256(body).hexdigest()
    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=expected_sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        lens_artifact_url_base=original.lens_artifact_url_base,
        asa_status=original.asa_status,
        asa_artifact_files=original.asa_artifact_files,
        asa_artifact_url_base=original.asa_artifact_url_base,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)

    captured: list = []
    _install_with_fake_urlopen(monkeypatch, body=body, status=200,
                                captured=captured)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color",
                     "--no-artifacts"])
    assert rc == 0
    # Only the gguf was downloaded — no artifact requests.
    assert len(captured) == 1
    assert "Qwen3.5-9B-Q6_K.gguf" in captured[0].full_url


def test_install_artifacts_unknown_model_returns_error(tmp_path, capsys):
    """Pass-through error path: install-artifacts NoSuchModel -> 1."""
    rc = model.main(["install-artifacts", "NoSuchModelHere",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    assert "Unknown model" in capsys.readouterr().out


def test_install_artifacts_nothing_registered_is_distinct_failure(
        tmp_path, monkeypatch, capsys):
    """A model with no artifact URL bases has nothing to download —
    install-artifacts must say so and exit with a distinct nonzero code,
    not report success. Every published entry now carries url bases, so
    the fixture strips them from a real entry."""
    import dataclasses

    real = model_registry.by_name("gemma-4-12b-it-Q4_K_M")
    assert real is not None
    stripped = dataclasses.replace(
        real,
        lens_artifact_url_base=None, lens_artifact_sha256={},
        asa_artifact_url_base=None, asa_artifact_sha256={},
    )
    monkeypatch.setattr(
        model_registry, "by_name",
        lambda name: stripped if name == real.name else None)

    rc = model.main(["install-artifacts", "gemma-4-12b-it-Q4_K_M",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 3
    out = capsys.readouterr().out
    assert "No artifacts are registered for direct download" in out
    # The published HF repos are surfaced as the manual path.
    assert stripped.lens_hf_repo in out
    assert stripped.asa_hf_repo in out
    assert "installed" not in out.lower()


# ---------------------------------------------------------------------------
# Resume finalization on HTTP 416 (range already satisfied)
# ---------------------------------------------------------------------------

def _patched_9b(monkeypatch, sha):
    import atlas.commands.model_registry as reg
    original = reg.by_name("Qwen3.5-9B-Q6_K")
    patched = type(original)(
        name=original.name, tier=original.tier,
        model_file=original.model_file, model_display=original.model_display,
        model_size_gb=0.11,
        lens_status=original.lens_status,
        download_url=original.download_url, sha256=sha,
        license=original.license, requires_hf_token=False,
        lens_artifact_dir=original.lens_artifact_dir,
        lens_artifact_files=original.lens_artifact_files,
        notes=original.notes,
    )
    monkeypatch.setattr(reg, "by_name",
                         lambda n: patched if n == original.name else None)
    monkeypatch.setattr(reg, "for_tier",
                         lambda t: patched if t == "medium" else None)
    return patched


def test_resume_416_with_verified_part_finalizes(tmp_path, monkeypatch,
                                                   capsys):
    """HTTP 416 on resume + .part hash matches the registry: promote the
    .part into place instead of erroring."""
    body = b"z" * (101 * 1024 * 1024)
    _patched_9b(monkeypatch, hashlib.sha256(body).hexdigest())

    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(body)

    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": f"bytes */{len(body)}"}, fp=None)
    _install_with_fake_urlopen(monkeypatch, body=b"", raise_for=err)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color",
                     "--no-artifacts"])
    assert rc == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "already complete" in out
    assert (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()
    assert not p.exists()


def test_resume_416_with_corrupt_part_deletes_and_reports(tmp_path,
                                                            monkeypatch,
                                                            capsys):
    """HTTP 416 on resume + .part hash does NOT match: delete the .part
    and tell the user to retry from scratch."""
    body = b"z" * (101 * 1024 * 1024)
    _patched_9b(monkeypatch, "f" * 64)  # never matches

    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(body)

    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": f"bytes */{len(body)}"}, fp=None)
    _install_with_fake_urlopen(monkeypatch, body=b"", raise_for=err)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color",
                     "--no-artifacts"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "could not be verified" in out
    assert not p.exists()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()
    assert "Re-run the install" in out


def test_resume_416_no_sha_no_content_range_deletes(tmp_path, monkeypatch,
                                                     capsys):
    """HTTP 416 on resume with NO registered sha256 AND NO Content-Range
    header: the .part can't be verified, so it must be deleted (not promoted
    blindly) with fresh-download guidance. Guards against finalizing a
    corrupt/mismatched part left by a different --url/--file."""
    _stub_ample_disk(monkeypatch)
    body = b"z" * (101 * 1024 * 1024)
    _patched_9b(monkeypatch, None)  # registry has no expected sha256

    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(body)

    # 416 response carries no Content-Range header.
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={}, fp=None)
    _install_with_fake_urlopen(monkeypatch, body=b"", raise_for=err)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color",
                     "--no-artifacts"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "could not be verified" in out
    assert not p.exists()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()
    assert "fresh copy" in out


def test_resume_416_verified_small_part_finalizes(tmp_path, monkeypatch,
                                                   capsys):
    """A SHA256-verified .part is promoted regardless of size — the old
    `range_start < 100MB` guard wrongly deleted small-but-valid parts."""
    _stub_ample_disk(monkeypatch)
    body = b"z" * (1 * 1024 * 1024)  # 1 MB — under the old 100 MB floor
    _patched_9b(monkeypatch, hashlib.sha256(body).hexdigest())

    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    with open(p, "wb") as f:
        f.write(body)

    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": f"bytes */{len(body)}"}, fp=None)
    _install_with_fake_urlopen(monkeypatch, body=b"", raise_for=err)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color",
                     "--no-artifacts"])
    assert rc == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "already complete" in out
    assert (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()
    assert not p.exists()


# ---------------------------------------------------------------------------
# The download's checks before and after its GET
# ---------------------------------------------------------------------------

def test_resume_from_a_part_that_cannot_be_read_stops_before_the_download(
        tmp_path, monkeypatch, capsys):
    """The .part's bytes cannot be read back into the hash (here the .part
    is a directory), so the install stops before it asks the server."""
    _stub_ample_disk(monkeypatch)
    part = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    part.mkdir()
    (part / "x").write_text("x")

    def no_download(*a, **kw):
        raise AssertionError("the install must stop before it downloads")

    monkeypatch.setattr(urllib.request, "urlopen", no_download)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])
    assert rc == 1
    assert "Cannot read existing .part for hash continuation" in capsys.readouterr().out


def test_resume_answered_with_neither_200_nor_206_keeps_the_part(tmp_path, monkeypatch,
                                                                    capsys):
    _patched_9b(monkeypatch, None)
    _stub_ample_disk(monkeypatch)
    part = tmp_path / "Qwen3.5-9B-Q6_K.gguf.part"
    part.write_bytes(b"x" * 1024)
    _install_with_fake_urlopen(monkeypatch, body=b"y" * 2048, status=302)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path),
                     "--no-color", "--no-artifacts"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "Unexpected response to Range request: HTTP 302. Aborting." in out
    assert part.read_bytes() == b"x" * 1024


def test_download_too_small_to_be_a_model_is_removed(tmp_path, monkeypatch, capsys):
    body = b"z" * 1024
    _patched_9b(monkeypatch, hashlib.sha256(body).hexdigest())
    _stub_ample_disk(monkeypatch)
    _install_with_fake_urlopen(monkeypatch, body=body, status=200)
    rc = model.main(["install", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path),
                     "--no-color", "--no-artifacts"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "Downloaded file is too small (1.0 KB)" in out
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf.part").exists()
    assert not (tmp_path / "Qwen3.5-9B-Q6_K.gguf").exists()


# ---------------------------------------------------------------------------
# ATLAS_MODELS_DIR resolution (.env fallback, atlas-root-relative)
# ---------------------------------------------------------------------------

def test_resolve_models_dir_reads_dotenv_relative_to_atlas_root(tmp_path,
                                                                  monkeypatch):
    """Without the shell env var, ATLAS_MODELS_DIR comes from the compose
    .env, and relative values resolve against the atlas root — not the
    caller's cwd."""
    import os
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    (tmp_path / ".env").write_text("ATLAS_MODELS_DIR=./custom-models\n")
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    monkeypatch.setattr(model, "_find_atlas_root", lambda: str(tmp_path))
    monkeypatch.chdir(tmp_path.parent)  # cwd differs from atlas root

    resolved = model._resolve_models_dir(None)
    assert resolved == os.path.normpath(str(tmp_path / "custom-models"))


def test_resolve_models_dir_shell_env_relative_to_atlas_root(tmp_path,
                                                               monkeypatch):
    import os
    monkeypatch.setenv("ATLAS_MODELS_DIR", "./env-models")
    monkeypatch.setattr(model, "_find_atlas_root", lambda: str(tmp_path))
    monkeypatch.chdir(tmp_path.parent if tmp_path.parent != tmp_path
                      else tmp_path)

    resolved = model._resolve_models_dir(None)
    assert resolved == os.path.normpath(str(tmp_path / "env-models"))


# ---------------------------------------------------------------------------
# `atlas model recommend`: the printed answer in each case
# ---------------------------------------------------------------------------

def test_recommend_tells_how_to_install_the_tier_default(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="Test GPU", vram_gb=16.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith(f"ATLAS model recommend {model.DASH} "
                          f"matching registry to your hardware tier\n")
    assert "  Detected tier: medium  (Test GPU, 16.0 GB VRAM)\n" in out
    assert "Tier-default: gemma-4-12b-it-Q4_K_M (" in out
    assert out.endswith(
        "      Ready to install: `atlas model install gemma-4-12b-it-Q4_K_M`\n")
    assert "Upstream is gated" not in out


def test_recommend_colours_the_tier_default_on_a_colour_terminal(monkeypatch,
                                                                  capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="Test GPU", vram_gb=16.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["recommend"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith(
        f"{model.BOLD}ATLAS model recommend{model.RESET} {model.DASH} ")
    assert (f"Tier-default: {model.BOLD}gemma-4-12b-it-Q4_K_M{model.RESET} ("
            in out)
    assert f"      {model.YELL}Calibration required: " in out
    assert f"before production use.{model.RESET}\n" in out
    assert out.endswith(
        f"      {model.GREEN}Ready to install:{model.RESET} "
        f"`atlas model install gemma-4-12b-it-Q4_K_M`\n")


def test_recommend_says_when_the_tier_default_has_no_download_source(
        monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="Test GPU", vram_gb=16.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    no_source = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"), download_url=None)
    monkeypatch.setattr(model_registry, "for_tier", lambda t: no_source)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["recommend"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.endswith(
        f"      {model.YELL}Upstream is gated; see SETUP.md for manual "
        f"download.{model.RESET}\n")
    assert "Ready to install" not in out


def test_recommend_without_a_gpu_finds_no_model_and_returns_1(monkeypatch,
                                                               capsys):
    fake = tier.Probe(has_gpu=False)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 1
    assert "  Detected tier: cpu  (no GPU, 0.0 GB VRAM)\n" in out
    assert out.endswith("  No registered model for tier `cpu`.\n")


def test_recommend_colours_the_missing_tier_model_yellow(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=False)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["recommend"])

    out = capsys.readouterr().out
    assert rc == 1
    assert out.endswith(f"  {model.YELL}No registered model for tier `cpu`."
                        f"{model.RESET}\n")


def test_recommend_json_for_a_tier_with_no_model_gives_only_the_fallback(
        monkeypatch, capsys):
    fake = tier.Probe(has_gpu=False)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["host_tier"] == "cpu"
    assert payload["recommendation"] is None
    assert payload["fallback"]["name"] == "gemma-4-12b-it-Q4_K_M"


@pytest.mark.parametrize("vram_gb, host_tier, fit", [
    (10.0, "small", "fits by the estimate; run `atlas tier fit --write` "
                    "after the download"),
    (24.0, "large", "over-provisioned, fine"),
    (80.0, "xlarge", "over-provisioned, fine"),
])
def test_recommend_fallback_tells_how_the_fallback_fits_the_host(
        monkeypatch, capsys, vram_gb, host_tier, fit):
    fake = tier.Probe(has_gpu=True, gpu_name="Test GPU", vram_gb=vram_gb)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.endswith(
        "  Recommended fallback (published Lens weights; calibration "
        "required): gemma-4-12b-it-Q4_K_M\n"
        f"      tier: medium (your hardware: {host_tier} {model.DASH} {fit})\n"
        "      `atlas model install gemma-4-12b-it-Q4_K_M`\n")


def test_recommend_on_an_8_gb_card_says_the_fallback_does_not_fit(
        monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_vendor="nvidia",
                      gpu_name="NVIDIA RTX 3050 8GB", vram_gb=8.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.endswith(
        "  gemma-4-12b-it-Q4_K_M most likely does not fit the graphics memory: "
        "by estimate it needs 9.6 GiB and the budget is 8.0 GiB.\n"
        "  Install a smaller model of your own: "
        "`atlas model install --url <link>`\n")
    assert "Recommended fallback" not in out
    assert "atlas model install gemma-4-12b-it-Q4_K_M" not in out


def test_recommend_colours_the_fallback_on_a_colour_terminal(monkeypatch,
                                                              capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["recommend"])

    out = capsys.readouterr().out
    assert rc == 0
    assert (f"  {model.YELL}This tier's recommended model has no Lens "
            f"artifacts.{model.RESET} The lens could not score it") in out
    assert (f"  {model.GREEN}Recommended fallback (published Lens weights; "
            f"calibration required):{model.RESET} "
            f"{model.BOLD}gemma-4-12b-it-Q4_K_M{model.RESET}\n") in out


def test_recommend_prefers_a_calibrated_fallback(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    legacy = model_registry.by_name("Qwen3.5-9B-Q6_K")
    calibrated = dataclasses.replace(
        model_registry.by_name("gemma-4-12b-it-Q4_K_M"), lens_calibrated=True)
    monkeypatch.setattr(model_registry, "supported_models",
                        lambda: [legacy, calibrated])

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert ("  Recommended fallback (calibrated end-to-end): "
            "gemma-4-12b-it-Q4_K_M\n") in out


def test_recommend_json_prefers_a_calibrated_fallback(monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    legacy = model_registry.by_name("Qwen3.5-9B-Q6_K")
    calibrated = dataclasses.replace(
        model_registry.by_name("gemma-4-12b-it-Q4_K_M"), lens_calibrated=True)
    monkeypatch.setattr(model_registry, "supported_models",
                        lambda: [legacy, calibrated])

    rc = model.main(["recommend", "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["fallback"]["name"] == "gemma-4-12b-it-Q4_K_M"


def test_recommend_names_no_fallback_when_no_lens_bundle_is_published(
        monkeypatch, capsys):
    fake = tier.Probe(has_gpu=True, gpu_name="A100", vram_gb=80.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: fake)
    monkeypatch.setattr(model_registry, "supported_models", lambda: [])

    rc = model.main(["recommend", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert out.endswith("until you build a bundle for it.\n")


# ---------------------------------------------------------------------------
# `atlas model install-artifacts`: the printed reports
# ---------------------------------------------------------------------------

def test_install_artifacts_colours_an_unknown_model_red(tmp_path, monkeypatch,
                                                         capsys):
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["install-artifacts", "NoSuchModelHere",
                     "--models-dir", str(tmp_path)])

    assert rc == 1
    assert capsys.readouterr().out == (
        f"  {model.RED}Unknown model: `NoSuchModelHere`{model.RESET}\n")


def test_install_artifacts_with_no_published_source_says_train_locally(
        tmp_path, monkeypatch, capsys):
    nothing_published = dataclasses.replace(
        model_registry.by_name("gemma-4-12b-it-Q4_K_M"),
        lens_artifact_url_base=None, lens_hf_repo=None,
        asa_artifact_url_base=None, asa_hf_repo=None)
    monkeypatch.setattr(model_registry, "by_name",
                        lambda name: nothing_published)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["install-artifacts", "gemma-4-12b-it-Q4_K_M",
                     "--models-dir", str(tmp_path)])

    assert rc == 3
    assert capsys.readouterr().out == (
        f"  {model.YELL}No artifacts are registered for direct download "
        f"for `gemma-4-12b-it-Q4_K_M`.{model.RESET}\n"
        "  Train locally with `atlas lens build` / `atlas asa build`.\n")


def test_install_artifacts_with_only_a_lens_repo_names_only_that_repo(
        tmp_path, monkeypatch, capsys):
    only_lens_repo = dataclasses.replace(
        model_registry.by_name("gemma-4-12b-it-Q4_K_M"),
        lens_artifact_url_base=None,
        asa_artifact_url_base=None, asa_hf_repo=None)
    monkeypatch.setattr(model_registry, "by_name", lambda name: only_lens_repo)

    rc = model.main(["install-artifacts", "gemma-4-12b-it-Q4_K_M",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 3
    assert capsys.readouterr().out == (
        "  No artifacts are registered for direct download for "
        "`gemma-4-12b-it-Q4_K_M`.\n"
        "  Lens artifacts are published at "
        "https://huggingface.co/itigges22/atlas-lens-gemma4-12b "
        "(fetch manually or via ATLAS_LENS_MODELS).\n")


def test_install_artifacts_refuses_a_models_dir_it_cannot_create(
        tmp_path, monkeypatch, capsys):
    (tmp_path / "a-file").write_text("not a folder")
    models_dir = tmp_path / "a-file" / "models"
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(models_dir)])

    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith(
        f"  {model.RED}Cannot create models dir `{models_dir}`: ")
    assert out.endswith(f"{model.RESET}\n")


def test_install_artifacts_reports_the_downloads_and_the_result_in_green(
        tmp_path, monkeypatch, capsys):
    lens_dir = tmp_path / "lens"
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(lens_dir))
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K",
                                    b"FAKE_BLOB")
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path)])

    out = capsys.readouterr().out
    assert rc == 0
    assert f"  Fetching 2 Lens artifact(s) → {lens_dir}\n" in out
    assert f"  Fetching 1 ASA artifact(s) → {tmp_path}\n" in out
    assert "[replace]" not in out
    assert out.endswith(
        f"  {model.GREEN}All artifacts present.{model.RESET}\n"
        f"  {model.GREEN}Artifacts for Qwen3.5-9B-Q6_K installed."
        f"{model.RESET}\n")


def test_install_artifacts_with_all_files_present_reports_each_skip(
        tmp_path, monkeypatch, capsys):
    lens_dir = tmp_path / "lens"
    lens_dir.mkdir()
    (lens_dir / "cost_field.pt").write_bytes(b"already here")
    (lens_dir / "model_identity.json").write_text("{}")
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"already here")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("Qwen3.5-9B-Q6_K\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(lens_dir))

    def no_download(*args, **kwargs):
        pytest.fail("a file that is present must not be downloaded")
    monkeypatch.setattr(urllib.request, "urlopen", no_download)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 0
    assert capsys.readouterr().out == (
        f"  Fetching 2 Lens artifact(s) → {lens_dir}\n"
        "    [skip] cost_field.pt already present\n"
        "    [skip] model_identity.json already present\n"
        f"  Fetching 1 ASA artifact(s) → {tmp_path}\n"
        "    [skip] ast_edit_steering.gguf already present\n"
        "  Artifacts for Qwen3.5-9B-Q6_K installed.\n")


def test_install_artifacts_keeps_a_vector_marked_with_the_model_file_name(
        tmp_path, monkeypatch):
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"already here")
    (tmp_path / "ast_edit_steering.gguf.model").write_text(
        "Qwen3.5-9B-Q6_K.gguf\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 0
    assert (tmp_path / "ast_edit_steering.gguf").read_bytes() == b"already here"


def test_install_artifacts_downloads_a_vector_that_has_only_its_marker(
        tmp_path, monkeypatch):
    (tmp_path / "ast_edit_steering.gguf.model").write_text("Qwen3.5-9B-Q6_K\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 0
    assert (tmp_path / "ast_edit_steering.gguf").read_bytes() == b"NEW"


def test_install_artifacts_says_whose_vector_it_replaces(tmp_path, monkeypatch,
                                                          capsys):
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"wrong vector")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("other-model\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 0
    assert ("    [replace] ast_edit_steering.gguf is unmarked or belongs to "
            "other-model\n") in capsys.readouterr().out


def test_install_artifacts_replaces_a_vector_that_has_no_marker(
        tmp_path, monkeypatch, capsys):
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"unmarked vector")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 0
    assert ("    [replace] ast_edit_steering.gguf is unmarked or belongs to "
            "another model\n") in capsys.readouterr().out
    assert (tmp_path / "ast_edit_steering.gguf").read_bytes() == b"NEW"


def test_install_artifacts_force_downloads_again_without_a_replace_note(
        tmp_path, monkeypatch, capsys):
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"already here")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("Qwen3.5-9B-Q6_K\n")
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--force-artifacts",
                     "--no-color"])

    assert rc == 0
    assert "[replace]" not in capsys.readouterr().out
    assert (tmp_path / "ast_edit_steering.gguf").read_bytes() == b"NEW"


def test_install_artifacts_fails_when_the_vector_marker_cannot_be_written(
        tmp_path, monkeypatch, capsys):
    # A folder in the marker's place: the marker can be neither read nor written.
    (tmp_path / "ast_edit_steering.gguf.model").mkdir()
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"NEW", status=200)
    _patch_registry_artifact_hashes(monkeypatch, "Qwen3.5-9B-Q6_K", b"NEW")

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    out = capsys.readouterr().out
    assert rc == 1
    assert "    could not write ASA model marker: " in out
    assert "Artifacts for Qwen3.5-9B-Q6_K installed." not in out


def test_install_artifacts_fails_when_only_a_lens_file_fails(tmp_path,
                                                              monkeypatch,
                                                              capsys):
    served = hashlib.sha256(b"FAKE_BLOB").hexdigest()
    one_bad_lens_hash = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"),
        lens_artifact_sha256={"cost_field.pt": "0" * 64,
                              "model_identity.json": served},
        asa_artifact_sha256={"ast_edit_steering.gguf": served})
    monkeypatch.setattr(model_registry, "by_name",
                        lambda name: one_bad_lens_hash)
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    out = capsys.readouterr().out
    assert rc == 1
    assert "All artifacts present." not in out
    assert (tmp_path / "ast_edit_steering.gguf").is_file()


def test_install_artifacts_fails_when_only_the_vector_fails(tmp_path,
                                                             monkeypatch):
    served = hashlib.sha256(b"FAKE_BLOB").hexdigest()
    bad_vector_hash = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"),
        lens_artifact_sha256={"cost_field.pt": served,
                              "model_identity.json": served},
        asa_artifact_sha256={"ast_edit_steering.gguf": "0" * 64})
    monkeypatch.setattr(model_registry, "by_name", lambda name: bad_vector_hash)
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path), "--no-color"])

    assert rc == 1
    assert not (tmp_path / "ast_edit_steering.gguf.model").exists()


# Where the Lens files of an entry with lens_status "unverified" go. No
# published entry is in that state, so each test makes one.

def test_install_artifacts_puts_unverified_lens_files_in_the_default_folder(
        tmp_path, monkeypatch):
    unverified_lens = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"), lens_status="unverified",
        lens_artifact_sha256={}, asa_artifact_sha256={})
    monkeypatch.setattr(model_registry, "by_name", lambda name: unverified_lens)
    monkeypatch.setattr(model, "_find_atlas_root", lambda: str(tmp_path))
    monkeypatch.delenv("ATLAS_LENS_MODELS", raising=False)
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path / "models"), "--no-color"])

    assert rc == 0
    assert (tmp_path / "services" / "geometric-lens" / "geometric_lens"
            / "models" / "cost_field.pt").is_file()


def test_install_artifacts_puts_lens_files_in_the_folder_of_the_entry(
        tmp_path, monkeypatch):
    own_folder = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"),
        lens_artifact_dir=str(tmp_path / "own-lens"),
        lens_artifact_sha256={}, asa_artifact_sha256={})
    monkeypatch.setattr(model_registry, "by_name", lambda name: own_folder)
    monkeypatch.setenv("ATLAS_LENS_MODELS", str(tmp_path / "env-lens"))
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path / "models"), "--no-color"])

    assert rc == 0
    assert (tmp_path / "own-lens" / "cost_field.pt").is_file()
    assert not (tmp_path / "env-lens").exists()


def test_install_artifacts_puts_unverified_lens_files_in_the_env_folder(
        tmp_path, monkeypatch):
    unverified_lens = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"), lens_status="unverified",
        lens_artifact_sha256={}, asa_artifact_sha256={})
    monkeypatch.setattr(model_registry, "by_name", lambda name: unverified_lens)
    monkeypatch.setattr(model, "_find_atlas_root", lambda: str(tmp_path))
    monkeypatch.setenv("ATLAS_LENS_MODELS", "my-lens")
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path / "models"), "--no-color"])

    assert rc == 0
    assert (tmp_path / "my-lens" / "cost_field.pt").is_file()


def test_install_artifacts_reads_the_unverified_lens_folder_from_the_env_file(
        tmp_path, monkeypatch):
    unverified_lens = dataclasses.replace(
        model_registry.by_name("Qwen3.5-9B-Q6_K"), lens_status="unverified",
        lens_artifact_sha256={}, asa_artifact_sha256={})
    monkeypatch.setattr(model_registry, "by_name", lambda name: unverified_lens)
    monkeypatch.setattr(model, "_find_atlas_root", lambda: str(tmp_path))
    monkeypatch.delenv("ATLAS_LENS_MODELS", raising=False)
    (tmp_path / ".env").write_text("ATLAS_LENS_MODELS=env-file-lens\n")
    _install_with_fake_urlopen(monkeypatch, body=b"FAKE_BLOB", status=200)

    rc = model.main(["install-artifacts", "Qwen3.5-9B-Q6_K",
                     "--models-dir", str(tmp_path / "models"), "--no-color"])

    assert rc == 0
    assert (tmp_path / "env-file-lens" / "cost_field.pt").is_file()


# ---------------------------------------------------------------------------
# The install lock: the read of an existing lock, and the refusal
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("started, age", [
    (940, ", started ~60s ago"),
    (2000, ", started ~0s ago"),   # a start time in the future
    (0, ""),                       # no start time
])
def test_install_lock_refusal_gives_the_age_of_the_other_install(
        tmp_path, monkeypatch, capsys, started, age):
    import os
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write(f"{os.getpid()}\n{started}\n")
    monkeypatch.setattr(model.time, "time", lambda: 1000.0)

    lock = model._acquire_install_lock(target, color=False)

    assert lock is None
    assert capsys.readouterr().out == (
        f"  Another install is already in progress: PID {os.getpid()}{age}.\n"
        "  Wait for it to finish, or if you're sure it's hung, manually "
        "remove the lock:\n"
        f"    rm {target}.lock\n")


def test_install_lock_refusal_is_red_on_a_colour_terminal(tmp_path, capsys):
    import os
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write(f"{os.getpid()}\n")

    lock = model._acquire_install_lock(target, color=True)

    assert lock is None
    assert capsys.readouterr().out.startswith(
        f"  {model.RED}Another install is already in progress: "
        f"PID {os.getpid()}.{model.RESET}\n")


def test_install_lock_with_no_pid_is_reclaimed(tmp_path):
    """PID 0 is no holder: on POSIX, a signal to PID 0 goes to the caller's
    own process group, so it must not be asked if it is alive."""
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write("0\n")

    lock = model._acquire_install_lock(target, color=False)

    assert lock == target + ".lock"
    model._release_install_lock(lock)


@pytest.mark.parametrize("content", ["99999999\n0\n", "not-a-pid"])
def test_install_lock_that_cannot_be_removed_is_not_taken(tmp_path,
                                                           monkeypatch,
                                                           content):
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write(content)

    def refuse(path):
        raise PermissionError(path)
    monkeypatch.setattr(model.os, "unlink", refuse)

    lock = model._acquire_install_lock(target, color=False)

    assert lock is None
    with open(target + ".lock") as f:
        assert f.read() == content


def test_install_lock_is_refused_when_a_second_stale_lock_appears(tmp_path,
                                                                 monkeypatch):
    import os
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write("99999999\n0\n")
    real_unlink = os.unlink

    def unlink_then_another_stale_lock(path):
        real_unlink(path)
        monkeypatch.setattr(model.os, "unlink", real_unlink)
        with open(path, "w") as f:
            f.write("99999998\n0\n")
    monkeypatch.setattr(model.os, "unlink", unlink_then_another_stale_lock)

    lock = model._acquire_install_lock(target, color=False)

    # The second attempt removes the second stale lock, and there is no third.
    assert lock is None
    assert not os.path.exists(target + ".lock")


@pytest.mark.parametrize("content", ["99999999\n0\n", "not-a-pid"])
def test_install_lock_removal_that_fails_one_time_is_not_tried_again(
        tmp_path, monkeypatch, content):
    import os
    target = str(tmp_path / "foo.gguf.part")
    with open(target + ".lock", "w") as f:
        f.write(content)
    real_unlink = os.unlink

    def refuse_the_first_call(path):
        monkeypatch.setattr(model.os, "unlink", real_unlink)
        raise PermissionError(path)
    monkeypatch.setattr(model.os, "unlink", refuse_the_first_call)

    lock = model._acquire_install_lock(target, color=False)

    assert lock is None
    with open(target + ".lock") as f:
        assert f.read() == content


# ---------------------------------------------------------------------------
# Resume finalization on HTTP 416: the proof that the .part is complete
# ---------------------------------------------------------------------------

def test_a_complete_part_with_no_sha_pin_is_accepted_on_the_reported_size(
        tmp_path, capsys):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(b"z" * 1900)
    no_pin = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                 sha256=None)
    # 1900 bytes of 2000: exactly at the 5 % tolerance.
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": "bytes */2000"}, fp=None)

    rc = model._finalize_complete_part(
        no_pin, str(part), str(tmp_path / "m.gguf"), 1900, hashlib.sha256(),
        err, color=True)

    assert rc == 0
    assert capsys.readouterr().out == (
        f"  {model.GREEN}Download was already complete (verified via "
        f"size (Content-Range)).{model.RESET} 1.9 KB moved into place.\n")
    assert (tmp_path / "m.gguf").read_bytes() == b"z" * 1900
    assert not part.exists()


def test_a_part_with_no_sha_pin_and_another_size_is_removed(tmp_path, capsys):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(b"z" * 1000)
    no_pin = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                 sha256=None)
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": "bytes */2000"}, fp=None)

    rc = model._finalize_complete_part(
        no_pin, str(part), str(tmp_path / "m.gguf"), 1000, hashlib.sha256(),
        err, color=True)

    assert rc == 1
    assert capsys.readouterr().out == (
        f"  {model.RED}Server reports the download is complete (HTTP 416), "
        f"but the existing .part could not be verified "
        f"(size (Content-Range)).{model.RESET}\n"
        "  Removed the .part file. Re-run the install to download a fresh "
        "copy from scratch.\n")
    assert not part.exists()
    assert not (tmp_path / "m.gguf").exists()


@pytest.mark.parametrize("headers", [
    {"Content-Range": "bytes */not-a-number"},
    {"Content-Range": "bytes 0-999/1000"},   # a range, not the total alone
    {"Server": "no Content-Range here"},
])
def test_a_part_with_no_sha_pin_and_no_usable_total_is_removed(
        tmp_path, capsys, headers):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(b"z" * 1000)
    no_pin = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                 sha256=None)
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs=headers, fp=None)

    rc = model._finalize_complete_part(
        no_pin, str(part), str(tmp_path / "m.gguf"), 1000, hashlib.sha256(),
        err, color=False)

    assert rc == 1
    assert ("could not be verified (no SHA256 pin or Content-Range header "
            "to verify against).\n") in capsys.readouterr().out
    assert not part.exists()


def test_a_sha_pin_alone_decides_and_the_result_names_it(tmp_path, capsys):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(b"abc")
    pinned = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                 sha256=hashlib.sha256(b"abc").hexdigest())
    # The reported total does not fit the part. The pin decides.
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={"Content-Range": "bytes */2000"}, fp=None)

    rc = model._finalize_complete_part(
        pinned, str(part), str(tmp_path / "m.gguf"), 3,
        hashlib.sha256(b"abc"), err, color=False)

    assert rc == 0
    assert capsys.readouterr().out == (
        "  Download was already complete (verified via SHA256). "
        "3.0 B moved into place.\n")
    assert (tmp_path / "m.gguf").read_bytes() == b"abc"


def test_a_verified_part_that_cannot_be_moved_into_place_returns_1(
        tmp_path, monkeypatch, capsys):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(b"abc")
    pinned = dataclasses.replace(model_registry.by_name("Qwen3.5-9B-Q6_K"),
                                 sha256=hashlib.sha256(b"abc").hexdigest())
    err = urllib.error.HTTPError(
        url="https://example/x", code=416, msg="Range Not Satisfiable",
        hdrs={}, fp=None)

    def refuse(src, dst):
        raise OSError("the disk says no")
    monkeypatch.setattr(model.os, "replace", refuse)

    rc = model._finalize_complete_part(
        pinned, str(part), str(tmp_path / "m.gguf"), 3,
        hashlib.sha256(b"abc"), err, color=True)

    assert rc == 1
    assert capsys.readouterr().out == (
        f"  {model.RED}Failed to move into place: the disk says no"
        f"{model.RESET}\n")
    assert part.exists()


# ---------------------------------------------------------------------------
# `atlas model verify`: the printed reports
# ---------------------------------------------------------------------------

def test_verify_report_names_the_failed_model_and_the_fix(tmp_path, capsys):
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")

    rc = model.main(["verify", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path),
                     "--no-color"])

    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith(f"ATLAS model verify {model.DASH} hashing installed "
                          f"models in {tmp_path}\n\n"
                          "  [FAIL]    Qwen3.5-9B-Q6_K\n"
                          "      SHA256 MISMATCH expected ")
    assert out.endswith(
        "\n\n  One or more models failed SHA verification. The file may be "
        "corrupted, OR the registry's expected SHA is stale (upstream "
        "re-uploaded). Re-install with `atlas model install <name> "
        "--no-resume` to fetch a fresh copy.\n")


def test_verify_colours_the_header_the_name_and_the_failure(tmp_path,
                                                            monkeypatch,
                                                            capsys):
    p = tmp_path / "Qwen3.5-9B-Q6_K.gguf"
    with open(p, "wb") as f:
        f.seek(101 * 1024 * 1024)
        f.write(b"\0")
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["verify", "Qwen3.5-9B-Q6_K", "--models-dir", str(tmp_path)])

    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith(
        f"{model.BOLD}ATLAS model verify{model.RESET} {model.DASH} hashing")
    assert f"  {model.BOLD}Qwen3.5-9B-Q6_K{model.RESET}\n" in out
    assert (f"  {model.RED}One or more models failed SHA verification."
            f"{model.RESET} The file may be corrupted") in out


def test_verify_colours_an_unknown_name_red(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = model.main(["verify", "Llama-Made-Up"])

    assert rc == 1
    assert capsys.readouterr().out == (
        f"  {model.RED}Unknown model: `Llama-Made-Up`{model.RESET}\n")


def test_verify_json_with_no_installed_model_is_an_empty_pass(tmp_path, capsys):
    rc = model.main(["verify", "--models-dir", str(tmp_path), "--json"])

    assert rc == 0
    assert json.loads(capsys.readouterr().out) == {
        "models_dir": str(tmp_path), "results": [], "any_mismatch": False}
