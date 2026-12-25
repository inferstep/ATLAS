"""The steps of one V3 pipeline run and the candidate verifier.
V3PipelineService._run_turn in pipeline.py uses these steps to run one repair
stage. _RunContext holds the values of one run that no step reassigns.
_CandidateVerifier checks each candidate with the parse check."""

import dataclasses
from pathlib import Path
from typing import Any, Dict, List

from stages.failure_analysis import FailingCandidate

import adapters
import parse_check
import scoring
import symbols
from candidate_cases import _evaluate_candidate

DEFAULT_WORKING_DIR = "/workspace"


# The start values of the counts that bound a run. model_calls bounds the failed
# attempts too: 2 repairs send at most 6 calls when no call fails.
START_LIMITS = {"model_calls": 40, "repairs": 2}


# --- The steps of a pipeline run ---------------------------------------------
#
# V3PipelineService._run_impl and _run_turn call these steps.


@dataclasses.dataclass(frozen=True)
class _RunContext:
    """What every step of one run reads and none reassigns.

    The request's own values, the run's emit and check_client,
    its adapters, the capture sink, the result dict the steps fill in, and
    the stage switches. `stream_stages` is True when the caller sent
    switches: only that caller gets the stage records as events. `limits`
    is the counts that bound the run.
    _run_impl builds it once its setup is done; a step unpacks the fields it
    uses.
    """
    problem: str
    task_id: str
    files: Dict[str, str]
    file_path: str
    build_command: str
    working_dir: str
    baseline_code: str
    emit: Any
    check_client: Any
    llm: Any
    capture: Any
    result: Dict[str, Any]
    stages: Dict[str, bool]
    stream_stages: bool
    limits: Dict[str, int]
    turn: Dict[str, Any]

    def no_call_left(self):
        """True when the run has no model call left."""
        return self.llm.calls_left == 0


def _with_file_context(problem, files):
    """The problem, with the project's existing files in front of it when
    the caller sent any."""
    # If existing file context is provided, prepend it to the problem
    # so both repair stages can see the code
    if files:
        file_context_parts = []
        for fname, content in files.items():
            file_context_parts.append(f"### Existing file: {fname}\n```\n{content}\n```")
        problem = (
            "The following files already exist in the project:\n\n"
            + "\n\n".join(file_context_parts)
            + "\n\n---\n\nTask:\n" + problem
        )
    return problem


def _client_check(progress_callback, cancel_scope, task_id):
    """The run's check_client(), which the phases call at their boundaries."""
    def check_client():
        """Abort at phase boundaries once the SSE client disconnects.
        The handler sets `disconnected` on the callback when a write
        hits BrokenPipeError; a dead client must not keep burning GPU."""
        if getattr(progress_callback, "disconnected", False):
            raise adapters.ClientDisconnected(f"client disconnected during task {task_id}")
        if cancel_scope is not None and cancel_scope.cancelled:
            raise adapters.Cancelled(f"request cancelled during task {task_id}")
    return check_client


def _new_llm(emit, cancel_scope, limits, request_identity=None):
    """The run's generation adapter: it streams to emit, carries the
    request's cancel scope and identity, and stops at the run's count of
    model calls."""
    llm = adapters.LLMAdapter(progress_callback=emit)
    # The request's cancellation handle. Every generation this adapter
    # opens registers with it, so the handler can close them all the
    # moment the parent goes away -- without waiting to discover a broken
    # SSE write, which never happens while a call is in flight.
    llm.cancel_scope = cancel_scope
    # The identity every generation this adapter opens is sent under.
    # Set beside cancel_scope because it has the same lifetime.
    llm.request_identity = request_identity
    # Assigned rather than passed to the constructor: tests substitute
    # their own LLM doubles here, and a new required kwarg would break
    # every one of them for a value only the real adapter reads.
    llm.calls_left = limits["model_calls"]
    return llm


def _new_result(task_id):
    """The result a run fills in: not passed, no code, no phase solved."""
    result = {
        "task_id": task_id,
        "passed": False,
        "code": "",
        "phase_solved": "none",
        "candidates_generated": 0,
        "total_tokens": 0,
        "total_time_ms": 0.0,
        "winning_score": 0.0,
        "events": [],
        "verification_evidence": [],
        # Stage name -> "ran", or the reason the stage was skipped.
        "stages": {},
    }
    return result


# --- Stage records ------------------------------------------------------------
#
# Each stage of stage_telemetry.STAGES gets one record in a run: "ran", or
# the reason it was skipped. The first record of a stage is its record.


def _start_stage(ctx, name):
    """True when the request leaves the stage on and the run has a model
    call for it. Records the stage as ran, or why it did not start."""
    if ctx.no_call_left():
        _record_stage(ctx, name, "no model call left")
        return False
    _record_stage(ctx, name, "ran")
    return ctx.stages[name]


def _record_stage(ctx, name, outcome):
    """Keep the stage's first outcome in the result: "ran" or the reason it
    was skipped. A stage the request switched off reads "switched off",
    whatever else kept it from running. Only a caller that sent switches
    gets the outcome as an event, so an older caller's stream stays as it was."""
    outcomes = ctx.result["stages"]
    if name in outcomes:
        return
    if not ctx.stages[name]:
        outcome = "switched off"
    outcomes[name] = outcome
    if not ctx.stream_stages:
        return
    if outcome == "ran":
        ctx.emit("stage_ran", name, name=name)
    else:
        ctx.emit("stage_skipped", f"{name}: {outcome}", name=name, reason=outcome)


def _turn_failing(turn):
    """The failed attempts of a turn as the FailingCandidate list of repair:
    the last attempt alone for a pr_cot start, else each one, oldest first."""
    failing = [FailingCandidate(index=i, code=f["code"], error_output=f["error"])
               for i, f in enumerate(turn["failures"])]
    return failing[-1:] if turn["start_stage"] == "pr_cot" else failing


def _out_of_calls(ctx, reason):
    """PR-CoT cannot start: the run has no model call left. The result keeps
    no code, so the caller keeps its own file."""
    ctx.emit("budget_exhausted", reason, candidates=0)
    ctx.emit("budget_no_verified_candidate",
             "0 candidate(s), none verified — "
             "leaving the caller's gated baseline in place")
    ctx.capture.note_out_of_calls(reason)
    _record_stage(ctx, "pr_cot", "no model call left")


def _call_chain_context(ctx, failing):
    """The call-graph context of the failing function of one failed attempt;
    "" when there is none."""
    files, emit = ctx.files, ctx.emit
    # Skips cleanly when stderr isn't a Python traceback or the failing
    # function isn't defined in the project — the stage gets plain
    # error_output in that case. The block is a multi-hop
    # reachability slice (entry-point path, transitive impact,
    # callees). Fail-soft on any graph failure.
    chain_context_block = ""
    failing_func = symbols._failing_function_from_stderr(failing.error_output)
    if failing_func and files:
        try:
            from graph import repair_context as _cg_repair
            chain_context_block = _cg_repair(files, failing_func, transitive=True)
        except Exception as cge:
            print(f"  [phase3] graph repair-context skipped: {cge}", flush=True)
        if chain_context_block:
            emit("call_chain_context",
                 f"Built call-chain for failing `{failing_func}`",
                 function=failing_func)
            print(
                f"  [phase3] call-chain context built for `{failing_func}`",
                flush=True,
            )
    return chain_context_block


def _enriched_error(stderr: str, chain_context_block: str) -> str:
    """Append call-chain context to a candidate's stderr if available."""
    if not chain_context_block:
        return stderr
    return (stderr or "") + "\n\n" + chain_context_block


def _check_repair(ctx, failing, pr_result, repair_code, check_candidate, _task):
    """One PR-CoT repair: its cost and lineage, its check, and
    its capture record. Returns (passed, its verification evidence)."""
    file_path, emit, capture = ctx.file_path, ctx.emit, ctx.capture
    # Lineage: a repair is a child of the candidate it was
    # asked to fix. Without the link a repaired artifact
    # looks like a fresh generation and its parent's
    # evidence cannot be found again.
    capture.note_cost(
        code=repair_code or None, phase="repair_pr_cot",
        tokens=getattr(pr_result, "total_tokens", 0),
        latency_ms=getattr(pr_result, "total_time_ms", 0.0),
        parent_code=failing.code)
    passed, _, _, repair_evidence = check_candidate(repair_code)
    # A repair is a candidate, and a candidate with no record
    # is one nothing can say anything about.
    capture.note_candidate(
        role="repair", index=None, code=repair_code,
        accepted=passed,
        record=_evaluate_candidate(
            file_path, repair_code, passed, emit,
            task=_task),
        phase="repair_pr_cot")
    return passed, repair_evidence


class _CandidateVerifier:
    """check_candidate(code) of one run: the checks of one candidate. V3
    runs no code: it reads the candidate and parses it (parse_check.py)."""

    def __init__(self, ctx, task_type):
        self.ctx = ctx
        self.task_type = task_type

    def __call__(self, code):
        """The role check, the parse check, and for an interactive task the
        interactive lint. Returns (passed, stdout, stderr, evidence).

        A replacement for a file the caller already wrote must first keep
        that file's role: every top-level name it binds. PR-CoT and
        refinement are both held to these checks."""
        verification_evidence: List[Dict[str, Any]] = []
        failed_role = self._check_role(code, verification_evidence)
        if failed_role is not None:
            return failed_role
        emit, build_command = self.ctx.emit, self.ctx.build_command
        check = parse_check.evidence(self.ctx.file_path, code)
        verification_evidence.append(check)
        emit("smoke_check", f"parse check: {check['status']}")
        if build_command:
            verification_evidence.append(
                {"verifier": "build_command", "command": build_command, "status": "not_run"})
        if check["status"] == parse_check.FAILED:
            return False, "", check["stderr"], verification_evidence
        if check["status"] == parse_check.PASSED and self.task_type == "interactive":
            lint_ok, lint_reason = scoring.interactive_lint(code)
            if not lint_ok:
                emit("interactive_lint", f"FAIL: {lint_reason}")
                return False, "", f"interactive_lint: {lint_reason}", verification_evidence
        return True, "", "", verification_evidence

    def _check_role(self, code, verification_evidence):
        """The submitted file's role: a replacement must keep every
        top-level name the file binds. Returns the failed verdict, or None."""
        baseline_code, file_path, files, emit = self.ctx.baseline_code, self.ctx.file_path, self.ctx.files, self.ctx.emit
        if baseline_code and code != baseline_code:
            dropped = symbols.dropped_top_level_names(
                baseline_code, code, file_path, files)
            if dropped:
                shown = ", ".join(dropped[:6]) + (" and more" if len(dropped) > 6 else "")
                reason = (f"role check: this candidate drops {shown}, which "
                          f"{Path(file_path).name if file_path else 'the file'} "
                          f"has now. A replacement must keep every top-level "
                          f"name the file binds.")
                emit("role_check", reason, dropped=dropped)
                verification_evidence.append({
                    "verifier": "role_check", "status": "failed",
                    "dropped": dropped, "stderr": reason})
                return False, "", reason, verification_evidence
        return None
