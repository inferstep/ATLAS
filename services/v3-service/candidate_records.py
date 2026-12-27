"""What the V3 pipeline records about the code it returns: the task identity
that every record is measured under, and the evidence delivered with a
result. The record of one candidate, _evaluate_candidate, is in
candidate_cases.py."""

import adapters
import contract


def _ensure_delivered_evidence(result, *, file_path, problem):
    """Every successful exit describes THE BYTES IT RETURNS.

    This evaluates the delivered bytes through the SAME canonical
    adapter->contract path every candidate goes through. Nothing new
    runs here -- an artifact whose behaviour was never observed reports
    exactly that -- and the verifier's own accept/reject is the observation
    input, never a claim of complete evidence: `accepted` on an interactive
    artifact still yields syntax-level, unsupported evidence, and no adapter
    here reports more than syntax.

    It does not change the result's `passed` or its code. Where a legacy
    `passed=true` sits on evidence that is not closure-eligible, the envelope
    says so plainly rather than hiding the contradiction.
    """
    code = result["code"]
    if not code:
        return
    task = _task_identity(file_path, problem)
    record = adapters.contract_record(
        adapter=adapters.select_adapter(file_path, code),
        accepted=bool(result.get("passed")),
        contract_id=task["contract_id"],
        contract_version=task["contract_version"],
        artifact_scope=task["artifact_scope"],
        evaluation_context_hash=task["evaluation_context_hash"],
        candidate_content_hash=contract.content_hash(code))
    result["evidence_record"] = record
    try:
        result["contract_selection"] = contract.select([record], record)
    except contract.ContractError as exc:
        result["contract_selection"] = {
            "best_record": None, "verified_winner": None, "tied": [],
            "incomparable": [], "ineligible": [],
            "selection_reason": f"identity error: {exc}"}


def _task_identity(file_path, problem):
    """What every record in this run is measured under.

    The rubric is the TASK's, not a candidate's: same contract, same artifact
    scope, same evaluation context for every candidate, so records that
    disagree about any of them are incomparable rather than silently ranked
    against each other.
    """
    ext = (file_path or "").rsplit(".", 1)
    suffix = ext[-1].lower() if len(ext) == 2 else "unknown"
    return {"contract_id": f"generate:{suffix}",
            "contract_version": "1",
            "artifact_scope": file_path or "",
            "evaluation_context_hash": contract.content_hash(problem or "")}
