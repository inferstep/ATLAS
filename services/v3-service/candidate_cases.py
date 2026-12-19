"""_evaluate_candidate checks a candidate against its contract. The run steps
and pipeline.py call it."""

import adapters
import contract
from candidate_records import _task_identity


def _evaluate_candidate(file_path, code, smoke_passed, emit, *, task=None):
    """THE canonical contract record for ONE artifact.

    An unsupported candidate stays available as a fallback but is never
    represented as verified.

    One record, bound to the exact bytes it describes. No parallel strength,
    score or coverage field is kept beside it: a second authoritative copy is
    how two answers about one candidate start to disagree.
    """
    adapter = adapters.select_adapter(file_path, code)
    task = task or _task_identity("", "")
    return adapters.contract_record(
        adapter=adapter, accepted=bool(smoke_passed),
        contract_id=task["contract_id"], contract_version=task["contract_version"],
        artifact_scope=task["artifact_scope"],
        evaluation_context_hash=task["evaluation_context_hash"],
        candidate_content_hash=contract.content_hash(code))
