"""An adapter may declare only what it can actually evaluate.

Three declarations used to be derived rather than made:

  supported     inferred from set membership, so an adapter became
                "supported" for an artifact class by not being listed anywhere;
  requirements  built FROM capabilities -- literally
                `[requirement(c) for c in _CAPABILITIES[adapter]]` -- so an
                adapter invented the task's obligations out of its own reach,
                which is the one thing contract.py's docstring says it must
                never do;
  evaluators    implicit in a branch of _observations, so "this adapter can
                measure X" and "something here computes X" were separate
                facts nothing compared.

The sealed Stage-A acquisition is what that cost: 100 of 103 candidate
evaluations ran under `python_compile`, which declares four browser-behaviour
criteria it cannot measure, and every one recorded two of them in
`missing_required` with `capabilities: []`. Closure was unreachable for every Python candidate in the
run -- not because the corpus lacked an oracle, but because no Python route
can reach it at all.

These tests pin the registry as a structure. They do NOT change what any
adapter reports: correcting the CONTENT of python_compile's declaration
necessarily moves records into contract.select's ineligible bucket, which
changes selection, and this commit must be authority-inert.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import adapters as A
import contract as C

V3DIR = Path(__file__).resolve().parents[3] / "services" / "v3-service"
# pipeline.py and the modules that were split from it.
PIPELINE_MODULES = ("pipeline.py", "run_steps.py", "candidate_cases.py", "pool_capture.py")

ALL_FIVE = [
    A.ADAPTER_CSS_SYNTAX,
    A.ADAPTER_PYTHON_COMPILE, A.ADAPTER_JAVASCRIPT_COMPILE,
    A.ADAPTER_INTERACTIVE_PYTHON_UNSUPPORTED, A.ADAPTER_UNSUPPORTED,
]


# --- every adapter is declared, for all three facts -------------------------

def test_every_adapter_is_registered():
    assert set(A.ALL_ADAPTERS) == set(ALL_FIVE), (
        "the registry and the adapter identities disagree")


@pytest.mark.parametrize("adapter", ALL_FIVE)
def test_every_adapter_declares_support_explicitly(adapter):
    assert adapter in A.SUPPORT_DECLARATION, (
        f"{adapter} does not declare whether it supports an artifact; "
        "membership inference is what let an adapter be supported by omission")
    assert A.SUPPORT_DECLARATION[adapter] in A.SUPPORT_KINDS


@pytest.mark.parametrize("adapter", ALL_FIVE)
def test_requirements_are_declared_not_derived_from_capability(adapter):
    """An obligation is the TASK's. An adapter that reads its own reach and
    calls the result a requirement has decided what the user needed."""
    assert adapter in A.REQUIREMENT_DECLARATION, (
        f"{adapter} has no declared requirement set")


# --- no adapter requires what it cannot measure -----------------------------

def test_no_adapter_demands_a_criterion_it_cannot_measure():
    """The defect the sealed run paid for is gone at the source.

    python_compile required four browser criteria it cannot observe, so 100 of
    103 candidate evaluations carried two of them in missing_required and no
    Python candidate could reach closure by any route. Each adapter now
    requires exactly the criteria it observes, so it has nothing to
    over-declare.
    """
    for adapter in A.ALL_ADAPTERS:
        unmeasurable = A.REGISTRY[adapter].get("unmeasurable")
        assert not unmeasurable, f"{adapter} still quarantines {sorted(unmeasurable)}"
        declared = {cid for cid, _ in A.REQUIREMENT_DECLARATION[adapter]}
        assert declared <= set(A._capabilities(adapter)), (
            f"{adapter} requires {sorted(declared - set(A._capabilities(adapter)))} "
            "with nothing to measure it")


def test_an_unsupported_adapter_is_neither_failed_nor_vacuously_complete():
    for adapter in (A.ADAPTER_UNSUPPORTED, A.ADAPTER_INTERACTIVE_PYTHON_UNSUPPORTED):
        rec = A.contract_record(
            adapter=adapter, accepted=True,
            contract_id="c.v1", contract_version="1", artifact_scope="s",
            evaluation_context_hash="ctx", candidate_content_hash="h")
        assert rec["supported"] is False
        assert rec["requirements_complete"] is False, "vacuously complete"
        assert rec["closure_eligible"] is False
        assert rec["execution_status"] != C.EXEC_ERROR, (
            "unsupported was reported as a failure")


# --- a new adapter cannot slip through --------------------------------------

def test_an_adapter_declaring_an_unevaluable_criterion_fails_the_registry():
    with pytest.raises(A.AdapterRegistryError) as exc:
        A.check_registry({
            "fake_adapter": {
                "support": A.SUPPORT_ALWAYS,
                "capabilities": ["a_thing_nobody_computes"],
                "requirements": ["a_thing_nobody_computes"],
                "evaluators": {},          # no evaluator for the declared capability
                "unmeasurable": [],
            }})
    assert "a_thing_nobody_computes" in str(exc.value)


def test_an_evaluator_without_a_declared_capability_fails_the_registry():
    with pytest.raises(A.AdapterRegistryError, match="without declaring it measurable"):
        A.check_registry({
            "fake_adapter": {
                "support": A.SUPPORT_ALWAYS,
                "capabilities": [],
                "requirements": [],
                "evaluators": {"a_thing_nobody_declared": None},
                "unmeasurable": [],
            }})


def test_an_adapter_requiring_something_unregistered_fails_the_registry():
    with pytest.raises(A.AdapterRegistryError):
        A.check_registry({
            "fake_adapter": {
                "support": A.SUPPORT_ALWAYS,
                "capabilities": [],
                "requirements": ["behaviour_it_cannot_see"],
                "evaluators": {},
                "unmeasurable": [],        # not quarantined either
            }})


def test_an_adapter_with_no_support_declaration_fails_the_registry():
    with pytest.raises(A.AdapterRegistryError):
        A.check_registry({
            "fake_adapter": {
                "capabilities": [], "requirements": [], "evaluators": {},
                "unmeasurable": [],
            }})


def test_an_adapter_claiming_a_criterion_both_ways_fails_the_registry():
    with pytest.raises(A.AdapterRegistryError):
        A.check_registry({
            "fake_adapter": {
                "support": A.SUPPORT_ALWAYS,
                "capabilities": ["x"],
                "requirements": ["x"],
                "evaluators": {"x": lambda accepted: C.UNOBSERVED},
                "unmeasurable": ["x"],
            }})


def test_the_live_registry_satisfies_its_own_invariant():
    A.check_registry(A.REGISTRY)      # must not raise


# --- repair candidates are not a hole ---------------------------------------

def test_repair_candidates_carry_a_contract_record():
    """The sealed run captured three repair candidates with `record=None`:
    adapter None, an empty record, and no way to say what was measured."""
    import ast
    nodes = [(module, node) for module in PIPELINE_MODULES
             for node in ast.walk(ast.parse((V3DIR / module).read_text()))]
    offenders = []
    for module, node in nodes:
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", None)
        if name != "note_candidate":
            continue
        kw = {k.arg: k.value for k in node.keywords}
        role = kw.get("role")
        rec = kw.get("record")
        role_v = getattr(role, "value", None)
        if isinstance(rec, ast.Constant) and rec.value is None:
            offenders.append((module, role_v, node.lineno))
    assert not offenders, (
        f"pool members captured with no contract record: {offenders}")


def test_late_generated_candidates_carry_lens_evidence_into_capture():
    """Repair/refinement candidates must not bypass diagnostic Lens capture."""
    import ast
    nodes = [(module, node) for module in PIPELINE_MODULES
             for node in ast.walk(ast.parse((V3DIR / module).read_text()))]
    missing = []
    for module, node in nodes:
        if not isinstance(node, ast.Call):
            continue
        if getattr(node.func, "attr", None) != "note_candidate":
            continue
        kw = {k.arg: k.value for k in node.keywords}
        role = getattr(kw.get("role"), "value", None)
        if role in {"repair", "refinement"} and "lens" not in kw:
            missing.append((module, role, node.lineno))
    assert not missing, f"late candidates captured without Lens evidence: {missing}"


@pytest.mark.parametrize("item", [None, ("bad",), ("too", "many", "fields")])
def test_registry_reports_the_first_malformed_requirement_in_adapter_order(item):
    registry = {
        "z": {"support": "unknown"},
        "a": {"support": A.SUPPORT_ALWAYS, "requirements": [item, "unregistered"]},
    }
    with pytest.raises(A.AdapterRegistryError) as error:
        A.check_registry(registry)
    assert str(error.value) == f"a: malformed requirement {item!r}"


@pytest.mark.parametrize("item", ["missing", ("missing", False)])
def test_registry_checks_both_requirement_forms_against_registered_reasons(item):
    entry = {"support": A.SUPPORT_ALWAYS, "requirements": [item]}
    with pytest.raises(A.AdapterRegistryError) as error:
        A.check_registry({"sample": entry})
    assert str(error.value) == (
        "sample: requires ['missing'] with no evaluator and no registered reason; "
        "an obligation an adapter cannot measure must be declared unmeasurable, not implied")

    entry["unmeasurable"] = ["missing"]
    assert A.check_registry({"sample": entry}) is True
