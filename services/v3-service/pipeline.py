"""The V3 pipeline orchestrator. V3PipelineService runs one repair stage,
PR-CoT or the refinement loop, on the failed attempts of a request. Also
here: the /v3/generate problem builder. The modules beside this one hold the
other parts: run_steps.py holds the steps of a run and the candidate
verifier, candidate_cases.py holds the contract check of a candidate, and
pool_capture.py holds the benchmark-only pool capture. Stage telemetry and
the candidate records are also modules of their own."""

import json
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from stages.failure_analysis import FailingCandidate
from stages.pr_cot import PERSPECTIVES, PRCoT, PRCoTConfig
from stages.refinement_loop import RefinementLoop, RefinementLoopConfig

import adapters
import parse_check
import scoring
from stage_telemetry import STAGES, _progress_emitter, _resolve_telemetry_dir, _summarize_phases, stage_switches
from candidate_records import _ensure_delivered_evidence, _task_identity
from pool_capture import _PoolCapture
from candidate_cases import _evaluate_candidate
from run_steps import (DEFAULT_WORKING_DIR, START_LIMITS, _CandidateVerifier, _RunContext,
                       _call_chain_context, _check_repair, _client_check, _enriched_error,
                       _new_llm, _new_result, _out_of_calls, _record_stage, _start_stage,
                       _turn_failing, _with_file_context)

# Serializes pipeline-summary appends across the ThreadingHTTPServer's
# request threads. Stage JSONL appends need no lock: each event is one
# small O_APPEND write.
_SUMMARY_LOCK = threading.Lock()

# --- V3 Pipeline Orchestrator ------------------------------------------------


class V3PipelineService:
    """Full V3 pipeline for a single coding task, with streaming progress."""

    def __init__(self):
        # Stage telemetry mirrors the bench runner's telemetry/*.jsonl
        # into ATLAS_V3_TELEMETRY_DIR so live-orchestrator runs are measurable.
        self.telemetry_dir = _resolve_telemetry_dir()
        t = self.telemetry_dir
        self.pr_cot = PRCoT(PRCoTConfig(enabled=True), telemetry_dir=t)
        self.refinement_loop = RefinementLoop(RefinementLoopConfig(enabled=True),
                                              telemetry_dir=t)

    def run(self, problem: str, task_id: str = "cli",
            progress_callback=None, files: Dict[str, str] = None,
            file_path: str = "", build_command: str = "",
            working_dir: str = DEFAULT_WORKING_DIR,
            baseline_code: str = "",
            cancel_scope=None,
            trace_request_id: str = "",
            v3_invocation_id: str = "",
            stages: Optional[Dict[str, bool]] = None,
            *, turn: Dict[str, Any],
            limits: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
        """Run one repair stage on the failed attempts of a coding problem.

        Args:
            problem: Problem description
            task_id: Task identifier
            progress_callback: SSE progress emitter
            files: Dict of filename→content: the request's existing project files
            file_path: Target file path (used to detect the language for the
                smoke check — `.html` files use HTML parser, not Python compile,
                etc.)
            build_command: The project build command of the caller. V3
                does not run it: the evidence records it as not_run.
            working_dir: The workspace root of the caller. V3 does not use it.
            baseline_code: The EXACT bytes of the caller's file, as the
                request sent them, before prompt construction. It is no
                candidate: every replacement must keep its top-level names,
                and a run that ends on no code or on these bytes returns
                phase_solved "no_replacement".
            stages: The stage switches: stage name to True (on) or False
                (off), as stage_telemetry.stage_switches reads them. A
                stage not named is on. With switches, the run also streams
                a stage_ran or stage_skipped event for each stage.
            turn: The turn of the caller, as main.check_turn reads it: the
                stage to run and the failed attempts, oldest first.
            limits: The counts that bound the run (START_LIMITS).

        Writes one pipeline-summary telemetry line per task (fail-soft;
        see _write_pipeline_summary) around the actual pipeline body.
        """
        start = time.time()
        result: Optional[Dict[str, Any]] = None
        error = ""
        # Benchmark-only: inert unless ATLAS_V3_CAPTURE_POOL names a file.
        # Opened per run so a diagnostic can be turned on and off without
        # restarting the service, and closed here so the delivered artifact
        # is written from the finished result.
        capture = _PoolCapture.from_env()
        capture.bind(task_id)
        # Identity travels with the capture, not with the records' order.
        capture.identify(trace_request_id, v3_invocation_id)
        try:
            result = self._run_impl(
                problem, task_id=task_id, progress_callback=progress_callback,
                files=files, file_path=file_path, build_command=build_command,
                working_dir=working_dir, baseline_code=baseline_code,
                _capture=capture, cancel_scope=cancel_scope, stages=stages,
                turn=turn, limits=limits,
                # Built here, where both halves of the identity are in scope.
                request_identity=adapters.RequestIdentity(
                    request_id=trace_request_id or "",
                    invocation_id=v3_invocation_id or ""))
            # A caller never gets the old file back as its answer.
            # Only byte-equal counts: a white-space change can be the request.
            code = result.get("code") or ""
            if not code or code == baseline_code:
                result.update(passed=False, code="", phase_solved="no_replacement",
                              verification_evidence=[])
            _ensure_delivered_evidence(result, file_path=file_path, problem=problem)
            return result
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
            raise
        finally:
            capture.close(result)
            self._write_pipeline_summary(task_id, result, error, start)

    def _write_pipeline_summary(self, task_id: str,
                                result: Optional[Dict[str, Any]],
                                error: str, start: float) -> None:
        """Append one summary line to telemetry/pipeline_summary.jsonl.

        Carries the per-task shape the bench runner gets for free from its
        per-task JSON files: phases run (outcome + duration, folded from the
        run's progress events) and the final result fields.
        Fail-soft by construction — a telemetry error never reaches the
        caller, so it can never break generation.
        """
        if self.telemetry_dir is None:
            return
        try:
            events = (result or {}).get("events") or []
            line = {
                "schema": "v3_pipeline_summary_v1",
                "ts": datetime.now(timezone.utc).isoformat(),
                "task_id": task_id,
                "passed": bool((result or {}).get("passed")),
                "phase_solved": (result or {}).get("phase_solved", "none"),
                "task_type": (result or {}).get("task_type", ""),
                "candidates_generated": (result or {}).get("candidates_generated", 0),
                "total_tokens": (result or {}).get("total_tokens", 0),
                "total_time_ms": round(
                    (result or {}).get("total_time_ms")
                    or (time.time() - start) * 1000),
                "phases": _summarize_phases(events),
                "stages": (result or {}).get("stages", {}),
            }
            if error:
                line["error"] = error[:300]
            with _SUMMARY_LOCK:
                with open(self.telemetry_dir / "pipeline_summary.jsonl", "a") as f:
                    f.write(json.dumps(line) + "\n")
        except Exception as e:
            print(f"  [telemetry] pipeline summary write failed (non-fatal): {e}",
                  flush=True)

    def _run_impl(self, problem: str, task_id: str = "cli",
                  progress_callback=None, files: Dict[str, str] = None,
                  file_path: str = "", build_command: str = "",
                  working_dir: str = DEFAULT_WORKING_DIR, baseline_code: str = "",
                  _capture: Optional["_PoolCapture"] = None,
                  cancel_scope=None,
                  request_identity=None,
                  stages: Optional[Dict[str, bool]] = None,
                  *, turn: Dict[str, Any],
                  limits: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
        """The run's setup and its end; _run_turn runs the stage. See run()
        for the argument contract.

        `_capture` is the benchmark-only pool sink run() owns; it observes
        and decides nothing, and defaults to an inert one.
        """
        start = time.time()
        events = []
        files = files or {}
        capture = _capture if _capture is not None else _PoolCapture.disabled()
        problem = _with_file_context(problem, files)
        emit = _progress_emitter(events, start, progress_callback)
        check_client = _client_check(progress_callback, cancel_scope, task_id)
        limits = {**START_LIMITS, **(limits or {})}
        llm = _new_llm(emit, cancel_scope, limits,
                       request_identity=request_identity)
        result = _new_result(task_id)
        ctx = _RunContext(problem=problem, task_id=task_id, files=files, file_path=file_path,
                          build_command=build_command, working_dir=working_dir,
                          baseline_code=baseline_code,
                          emit=emit, check_client=check_client, llm=llm,
                          capture=capture, result=result,
                          stages=stage_switches(stages), stream_stages=stages is not None,
                          turn=turn, limits=limits)
        self._run_turn(ctx)
        result["total_time_ms"] = (time.time() - start) * 1000
        result["events"] = events
        return result

    def _run_turn(self, ctx):
        """Run the stage that the caller names, alone, on the failed attempts
        that it sends. A repair that verifies goes into the result. Without
        one the result has no code, and the caller keeps its own file."""
        start_stage = ctx.turn["start_stage"]
        for name in STAGES:
            if name != start_stage:
                _record_stage(ctx, name, "not the stage of the turn")
        task_type = scoring.classify_task_type(ctx.problem)
        ctx.emit("task_type", task_type)
        ctx.result["task_type"] = task_type
        check_candidate = _CandidateVerifier(ctx, task_type)
        _task = _task_identity(ctx.file_path, ctx.problem)
        failing = _turn_failing(ctx.turn)
        # The files of the request are the state of the last attempt, so its traceback names the function.
        chain_context_block = _call_chain_context(ctx, failing[-1])
        repair = self._repair_with_pr_cot if start_stage == "pr_cot" else self._repair_with_refinement
        repair(ctx, failing, check_candidate, _task, chain_context_block)

    def _repair_with_pr_cot(self, ctx, failing, check_candidate, _task, chain_context_block):
        """PR-CoT repairs the last failed attempt, and the first repair that
        verifies goes into the result. With no model call or no repair left
        it does not start."""
        problem, task_id, llm, emit, result = (
            ctx.problem, ctx.task_id, ctx.llm, ctx.emit, ctx.result)
        repairs = ctx.limits["repairs"]
        if repairs == 0:
            _record_stage(ctx, "pr_cot", "no repair left")
        elif ctx.no_call_left():
            _out_of_calls(ctx, "budget spent before PR-CoT repair")
        elif _start_stage(ctx, "pr_cot"):
            emit("pr_cot", "Attempting PR-CoT repair...",
                 strategy="pr_cot", failing=len(failing))
            best_failing = failing[0]
            # One repair is two calls. PR-CoT returns its repairs at the
            # end, so one that runs out of calls would lose those before it.
            max_repairs = min(repairs, len(PERSPECTIVES), max(1, llm.calls_left // 2))
            try:
                pr_result = self.pr_cot.repair(
                    problem=problem,
                    code=best_failing.code,
                    error=_enriched_error(best_failing.error_output, chain_context_block),
                    llm_call=llm,
                    task_id=task_id,
                    max_repairs=max_repairs,
                )
                result["total_tokens"] += pr_result.total_tokens
                for repair_code in pr_result.repairs:
                    passed, repair_evidence = _check_repair(
                        ctx, best_failing, pr_result, repair_code, check_candidate, _task)
                    if passed:
                        emit("pr_cot_pass", "PR-CoT repair succeeded!",
                             strategy="pr_cot", tokens=pr_result.total_tokens)
                        result["passed"] = True
                        result["code"] = repair_code
                        result["phase_solved"] = "pr_cot"
                        result["verification_evidence"] = repair_evidence
                        return
                emit("pr_cot_failed", "PR-CoT repair did not produce passing code")
            except Exception as e:
                emit("pr_cot_error", str(e)[:200])

    def _repair_with_refinement(self, ctx, failing, check_candidate, _task, chain_context_block):
        """The refinement loop over every failed attempt, each error given
        the call-chain context. A winner that verifies goes into the result.
        With no model call or no repair left the loop does not start."""
        problem, task_id, llm, file_path = (
            ctx.problem, ctx.task_id, ctx.llm, ctx.file_path)
        emit, capture, result = ctx.emit, ctx.capture, ctx.result
        repairs = ctx.limits["repairs"]
        if repairs == 0:
            _record_stage(ctx, "refinement", "no repair left")
            return
        if not _start_stage(ctx, "refinement"):
            return
        ctx.check_client()
        emit("refinement", "Starting refinement loop...",
             strategy="refinement", failing=len(failing))
        # Enrich each failing candidate's error_output
        # with call-chain context so the refinement loop sees it on
        # every iteration. Cheap (chain_context_block is built once
        # above and reused).
        failing_for_refinement = failing
        if chain_context_block:
            failing_for_refinement = [
                FailingCandidate(
                    index=c.index,
                    code=c.code,
                    error_output=_enriched_error(c.error_output, chain_context_block),
                )
                for c in failing
            ]
        try:
            ref_result = self.refinement_loop.run(
                problem=problem,
                failing_candidates=failing_for_refinement,
                original_constraints=[],
                llm_call=llm,
                sandbox_run=parse_check.as_run(file_path),
                task_id=task_id,
                max_iterations=repairs,  # One iteration is one repair.
            )
            result["total_tokens"] += ref_result.total_tokens
            if ref_result.solved:
                passed, _, stderr, refinement_evidence = check_candidate(ref_result.winning_code)
                # A refinement winner is a candidate too, and a candidate
                # with no record is one nothing can say anything about.
                capture.note_candidate(
                    role="refinement", index=None,
                    code=ref_result.winning_code, accepted=passed,
                    record=_evaluate_candidate(
                        file_path, ref_result.winning_code, passed,
                        emit, task=_task),
                    phase="refinement")
                if passed:
                    emit("refinement_pass",
                         f"Refinement solved in {ref_result.total_iterations} iterations!",
                         strategy="refinement",
                         iterations=ref_result.total_iterations,
                         tokens=ref_result.total_tokens)
                    result["passed"] = True
                    result["code"] = ref_result.winning_code
                    result["phase_solved"] = "refinement"
                    result["verification_evidence"] = refinement_evidence
                    return
                emit("refinement_verify_failed", (stderr or "")[:200])
            emit("refinement_failed", f"Exhausted {ref_result.total_iterations} iterations")
        except Exception as e:
            emit("refinement_error", str(e)[:200])


# --- Problem Builder for /v3/generate ----------------------------------------

def _build_problem_from_request(
    file_path: str, baseline_code: str, project_context: Dict[str, str],
    framework: str, build_command: str, constraints: List[str],
    user_message: str = "",
) -> str:
    """Build a problem description for the V3 pipeline from a generate request.

    Here the caller's file (baseline_code) is prose: the reference the
    repairs work from. It is no candidate.

    The user's own request leads, when the caller sends one. Without it the
    pipeline saw only "Create the file X", the project context and the
    baseline, under an instruction to improve on the baseline "preserving all
    functionality" — so every candidate could only mimic a draft whose
    requirement it had never been shown, and a baseline that misread the task
    was reproduced rather than corrected.

    Measured on the AoC tasks, whose prompt states "reads input.txt": 9 of the
    12 solutions ATLAS produced read stdin instead, and the caller runs
    `python solve.py` with no stdin. The same model given the task directly
    wrote file readers 12 times out of 12.
    """
    parts = []

    if user_message.strip():
        parts.append("## The request\n\n")
        parts.append(user_message.strip() + "\n\n")

    parts.append(f"Create the file `{file_path}`")
    if framework:
        parts.append(f" for a {framework} project")
    parts.append(".\n\n")

    # Project context
    if project_context:
        parts.append("## Existing project files:\n\n")
        for path, content in project_context.items():
            if len(content) < 500:
                parts.append(f"### {path}\n```\n{content}\n```\n\n")
            else:
                parts.append(f"### {path} (truncated)\n```\n{content[:300]}\n...\n```\n\n")

    # Constraints
    if constraints:
        parts.append("## Requirements:\n")
        for c in constraints:
            parts.append(f"- {c}\n")
        parts.append("\n")

    # Build command
    if build_command:
        parts.append(f"## Build verification:\nThe file must pass: `{build_command}`\n\n")

    # Baseline as reference
    if baseline_code:
        parts.append("## Reference implementation:\n")
        parts.append("Improve upon this baseline if possible, preserving all functionality.\n\n")
        parts.append(f"```\n{baseline_code}\n```\n")

    return "".join(parts)
