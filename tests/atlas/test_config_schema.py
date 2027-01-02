"""Typed config schema: validation + migration."""

import pytest

from atlas import config_schema as cs


def test_valid_config_passes():
    env = {"ATLAS_CTX_SIZE": "131072", "ATLAS_BACKEND": "cuda",
           "ATLAS_LOG_FORMAT": "json", "ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED": "1",
           "ATLAS_PROXY_PORT": "8090"}
    r = cs.validate(env)
    assert not r["errors"], r["errors"]


def test_type_range_enum_errors():
    env = {
        "ATLAS_CTX_SIZE": "notanint",       # type
        "ATLAS_PARALLEL_SLOTS": "999",      # range (max 64)
        "ATLAS_BACKEND": "quantum",         # enum
        "ATLAS_LOG_FORMAT": "sorta",        # enum
        "ATLAS_PROXY_PORT": "99999",        # port range
        "ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED": "maybe",  # bool
    }
    errs = cs.validate(env)["errors"]
    assert len(errs) == 6, errs


def test_unknown_key_warns():
    r = cs.validate({"ATLAS_TYPOED_KEY": "x"})
    assert any("unknown" in w for w in r["warnings"])
    assert not r["errors"]


def test_deprecated_key_warns_not_errors():
    r = cs.validate({"ATLAS_ENABLE_TRAINING": "1"})
    assert any("deprecated" in w for w in r["warnings"])
    assert not r["errors"]


def test_the_removed_sandbox_network_key_gives_a_deprecation_message_and_no_error():
    result = cs.validate({"ATLAS_SANDBOX_NET_INTERNAL": "true"})
    assert result["warnings"] == [
        "ATLAS_SANDBOX_NET_INTERNAL: deprecated — removed with the 3.x services (#1146)"]
    assert result["errors"] == []


def test_a_key_of_the_removed_3x_services_warns_deprecated_not_unknown():
    r = cs.validate({"ATLAS_SANDBOX_PORT": "30820"})
    assert r["warnings"] == ["ATLAS_SANDBOX_PORT: deprecated — removed with the 3.x services (#1146)"]
    assert not r["errors"]


def test_a_dotenv_with_removed_lens_keys_validates_and_reports_them_deprecated(tmp_path):
    from atlas import compose

    env_file = tmp_path / ".env"
    env_file.write_text("ATLAS_LENS_PORT=8099\nATLAS_LENS_MODELS=./lens-models\n")
    result = cs.validate(compose.read_env_path(str(env_file)))
    assert result["errors"] == []
    assert result["warnings"] == [
        "ATLAS_LENS_PORT: deprecated — removed with the lens service",
        "ATLAS_LENS_MODELS: deprecated — removed with the lens service",
    ]


def test_a_dotenv_with_the_removed_pooling_key_validates_and_reports_it_deprecated(tmp_path):
    from atlas import compose

    env_file = tmp_path / ".env"
    env_file.write_text("ATLAS_EMBED_POOLING=mean\n")
    result = cs.validate(compose.read_env_path(str(env_file)))
    assert result["errors"] == []
    assert result["warnings"] == [
        "ATLAS_EMBED_POOLING: deprecated — removed; the engine serves no embeddings"]


def test_a_dotenv_with_the_removed_v3_telemetry_key_validates_and_reports_it_deprecated(tmp_path):
    from atlas import compose

    env_file = tmp_path / ".env"
    env_file.write_text("ATLAS_V3_TELEMETRY_DIR=/data/telemetry\n")
    result = cs.validate(compose.read_env_path(str(env_file)))
    assert result["errors"] == []
    assert result["warnings"] == [
        "ATLAS_V3_TELEMETRY_DIR: deprecated — removed; the V3 repair stages left release 4.0"]


def test_empty_value_is_default_not_error():
    r = cs.validate({"ATLAS_CTX_SIZE": ""})
    assert not r["errors"]


def test_migrate_drops_deprecated_and_stamps_version():
    env = {"ATLAS_CTX_SIZE": "131072", "ATLAS_REGISTRY": "old",
           "ATLAS_ENABLE_TRAINING": "1"}
    migrated, notes = cs.migrate(env)
    assert "ATLAS_REGISTRY" not in migrated
    assert "ATLAS_ENABLE_TRAINING" not in migrated
    assert migrated["ATLAS_CTX_SIZE"] == "131072"
    assert migrated["ATLAS_CONFIG_SCHEMA_VERSION"] == str(
        cs.CONFIG_SCHEMA_VERSION)
    assert len(notes) == 2


def test_env_example_keys_are_in_schema():
    """Every ATLAS_* key documented in .env.example must be a live key of the
    schema (else it'd warn 'unknown' or 'deprecated')."""
    import re
    from pathlib import Path
    repo = Path(__file__).resolve().parents[2]
    text = (repo / ".env.example").read_text()
    keys = set(re.findall(r"ATLAS_[A-Z0-9_]+", text))
    unknown = sorted(k for k in keys if k not in cs.SCHEMA or cs.SCHEMA[k].deprecated)
    assert not unknown, f"keys in .env.example missing from schema: {unknown}"


def test_resolve_precedence_env_over_file_over_default():
    env_file = {"ATLAS_CTX_SIZE": "65536"}
    # process env wins
    assert cs.resolve("ATLAS_CTX_SIZE", env_file, "1024",
                      environ={"ATLAS_CTX_SIZE": "131072"}) == "131072"
    # .env file next
    assert cs.resolve("ATLAS_CTX_SIZE", env_file, "1024",
                      environ={}) == "65536"
    # default last
    assert cs.resolve("ATLAS_CTX_SIZE", {}, "1024", environ={}) == "1024"


def test_resolve_empty_does_not_shadow_lower_layer():
    # empty string in the process env = 'unset', falls through to .env
    assert cs.resolve("ATLAS_MODEL_NAME", {"ATLAS_MODEL_NAME": "gemma"},
                      None, environ={"ATLAS_MODEL_NAME": ""}) == "gemma"


def test_migrate_preserves_comments_and_blanks(tmp_path):
    from atlas.commands import config as cfg
    p = tmp_path / ".env"
    p.write_text("# header comment\nATLAS_CTX_SIZE=131072\n\n"
                 "# deprecated below\nATLAS_REGISTRY=old\n")
    cfg.main(["migrate", str(p)])
    out = p.read_text()
    assert "# header comment" in out          # comments survive
    assert "# deprecated below" in out
    assert "" == out.splitlines()[2].strip() or "\n\n" in out  # blank kept
    assert "ATLAS_REGISTRY" not in out        # deprecated dropped
    assert "ATLAS_CTX_SIZE=131072" in out
    assert "ATLAS_CONFIG_SCHEMA_VERSION=1" in out
    assert (tmp_path / ".env.bak").exists()   # backup written


def test_migrate_dry_run_says_what_it_would_change(tmp_path, capsys):
    from atlas.commands import config as cfg
    p = tmp_path / ".env"
    p.write_text("# c\nATLAS_REGISTRY=old\nATLAS_CTX_SIZE=131072\n")
    cfg._migrate(str(p), dry_run=True)
    assert capsys.readouterr().out.splitlines() == [
        "  dropped ATLAS_REGISTRY (deprecated: removed; the registry is in-package)",
        "config migrate (preview): +1 -1 keys, target schema v1",
        "  would remove: ATLAS_REGISTRY",
        "  would add:    ATLAS_CONFIG_SCHEMA_VERSION",
        "  (no changes written — drop --dry-run to apply)",
    ]
    assert p.read_text() == "# c\nATLAS_REGISTRY=old\nATLAS_CTX_SIZE=131072\n"


def test_migrate_rewrites_a_stale_stamp_and_ends_every_line(tmp_path):
    from atlas.commands import config as cfg
    p = tmp_path / ".env"
    p.write_text("# c\nATLAS_CONFIG_SCHEMA_VERSION=0\nATLAS_REGISTRY=old\nATLAS_CTX_SIZE=131072")
    cfg._migrate(str(p))
    # The stamp is rewritten in place, so none is added at the end.
    assert p.read_text() == "# c\nATLAS_CONFIG_SCHEMA_VERSION=1\nATLAS_CTX_SIZE=131072\n"


def test_float_fields_validate_range_and_type(monkeypatch):
    """No live float field has a range now, so the test adds one."""
    monkeypatch.setitem(cs.SCHEMA, "ATLAS_TEST_FLOAT", cs.Field("float", min=0.5, max=2))
    assert cs.validate({"ATLAS_TEST_FLOAT": "1.15"})["errors"] == []
    # Integers are valid floats — 1 must be accepted for a float field.
    assert cs.validate({"ATLAS_TEST_FLOAT": "2"})["errors"] == []
    assert cs.validate({"ATLAS_TEST_FLOAT": "aggressive"})["errors"] == ["ATLAS_TEST_FLOAT='aggressive': expected a number"]
    assert cs.validate({"ATLAS_TEST_FLOAT": "0.1"})["errors"] == ["ATLAS_TEST_FLOAT=0.1: below minimum 0.5"]
    assert cs.validate({"ATLAS_TEST_FLOAT": "2.5"})["errors"] == ["ATLAS_TEST_FLOAT=2.5: above maximum 2"]


@pytest.mark.parametrize("key, value, errors", [
    pytest.param("ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED", "TRUE", [], id="a-boolean-in-capitals"),
    pytest.param("ATLAS_PROXY_PORT", "65535", [], id="the-highest-port"),
    pytest.param("ATLAS_PROXY_PORT", "0", ["ATLAS_PROXY_PORT=0: below minimum 1"], id="port-0"),
    pytest.param("ATLAS_CTX_SIZE", "512", [], id="an-integer-at-its-minimum"),
    pytest.param("ATLAS_CTX_SIZE", "511", ["ATLAS_CTX_SIZE=511: below minimum 512"], id="an-integer-below-its-minimum"),
    pytest.param("ATLAS_CONTROL_VECTOR_SCALE", "0.5", [], id="a-number"),
])
def test_each_kind_takes_its_values_and_refuses_the_rest(key, value, errors):
    assert cs.validate({key: value})["errors"] == errors


@pytest.mark.parametrize("key", ["ATLAS_SAVED_START", "ATLAS_SESSION_STORE"])
@pytest.mark.parametrize("value", ["1", "t", "T", "true", "TRUE", "True", "0", "f", "F", "false", "FALSE", "False", ""])
def test_a_switch_of_the_endpoint_accepts_go_parse_bool_forms(key, value):
    result = cs.validate({key: value})
    assert result["errors"] == []
    assert result["warnings"] == []


@pytest.mark.parametrize("key", ["ATLAS_SAVED_START", "ATLAS_SESSION_STORE"])
@pytest.mark.parametrize("value", ["yes", "no", "YES", "NO", "on", "off", "maybe"])
def test_a_switch_of_the_endpoint_rejects_non_go_boolean_forms(key, value):
    result = cs.validate({key: value})
    assert len(result["errors"]) == 1
    assert key in result["errors"][0]


@pytest.mark.parametrize("value, accepted", [
    ("", True), ("1", True), ("3650", True), ("0", False), ("-1", False), ("1.5", False), ("3651", False), ("maybe", False)])
def test_the_age_limit_of_a_conversation_takes_whole_days_from_1_to_3650(value, accepted):
    result = cs.validate({"ATLAS_SESSION_RETENTION_DAYS": value})
    assert (result["errors"] == []) == accepted
    assert all("ATLAS_SESSION_RETENTION_DAYS" in error for error in result["errors"])


@pytest.mark.parametrize("key", [
    "ATLAS_EVIDENCE_CHAIN", "ATLAS_V3_URL", "ATLAS_V3_MODEL_CALLS", "ATLAS_V3_REPAIRS", "ATLAS_V3_STAGES_OFF"])
def test_a_setting_of_the_removed_evidence_chain_gives_a_warning_and_leaves_the_file(key):
    result = cs.validate({key: "any old value"})
    migrated, notes = cs.migrate({key: "any old value", "ATLAS_V3_PORT": "18070"})

    assert result["errors"] == []
    (warning,) = result["warnings"]
    assert key in warning
    assert "removed" in warning
    assert key not in migrated
    assert migrated["ATLAS_V3_PORT"] == "18070"
    assert key in notes[0]


def test_the_settings_of_the_removed_candidate_step_give_a_warning_and_no_error():
    result = cs.validate({"ATLAS_CANDIDATES": "true", "ATLAS_V3_CANDIDATES": "6"})

    assert result["errors"] == []
    assert len(result["warnings"]) == 2
    assert "ATLAS_CANDIDATES" in result["warnings"][0]
    assert "removed" in result["warnings"][0]
    assert "ATLAS_V3_CANDIDATES" in result["warnings"][1]
    assert "removed" in result["warnings"][1]
