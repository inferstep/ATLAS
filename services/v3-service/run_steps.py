"""The steps of one V3 pipeline run and the candidate verifier.
V3PipelineService._run_impl in pipeline.py calls these steps in order:
the probe, the allocation, the pool tests, the selection and the repair.
_RunContext holds the values of one run that no step reassigns, and _RunPool
holds the selectable pool. _CandidateVerifier checks each candidate with the
parse check."""

import dataclasses
import time
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional

from stages import cxgx_gate
from stages.failure_analysis import FailingCandidate
from stages.candidate_selection import CandidateInfo

import adapters
import parse_check
import scoring
import symbols
from candidate_records import (_announce_selection, _record_closes, _select_by_contract,
                               _unscored_lens_fields)
from stage_telemetry import STAGES
from vetoes import _call_graph_veto, _fails_a_name_check, _lens_veto, _structural_veto
from pool_capture import _capture_pool_member
from candidate_cases import _evaluate_candidate

DEFAULT_WORKING_DIR = "/workspace"


# The start values of the counts that bound a run.
# model_calls: a run with no failed attempt sends at most 23 calls (12 for
# PlanSearch, 5 for DivSampling, 6 for repair). The rest is for failed attempts:
# 3 parallel calls of 5 attempts each, and 2 more.
START_LIMITS = {"model_calls": 40, "candidates": 6, "repairs": 2}
# The most candidates of one round of a run, and the count of a hard
# first reply. The supplied first reply is one.
ROUND_CANDIDATES = 3


# --- The steps of a pipeline run ---------------------------------------------
#
# V3PipelineService._run_impl reads top to bottom as these steps.


@dataclasses.dataclass(frozen=True)
class _RunContext:
    """What every step of one run reads and none reassigns.

    The request's own values, the start time, the run's emit and check_client,
    its adapters, the capture sink, the result dict the steps fill in, and
    the stage switches. `stream_stages` is True when the caller sent
    switches: only that caller gets the stage records as events. `limits`
    is the counts that bound the run. `failures` is the failed attempts that
    the generation prompts show.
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
    start: float
    events: List[Dict[str, Any]]
    emit: Any
    check_client: Any
    llm: Any
    embed: Any
    smoke_language: str
    capture: Any
    result: Dict[str, Any]
    stages: Dict[str, bool]
    stream_stages: bool
    limits: Dict[str, int]
    first_reply: Optional[Dict[str, Any]] = None
    turn: Optional[Dict[str, Any]] = None
    failures: List[Dict[str, str]] = dataclasses.field(default_factory=list)

    def no_call_left(self):
        """True when the run has no model call left."""
        return self.llm.calls_left == 0


class _Probe(NamedTuple):
    """The phase-zero probe as the later phases read it: its code, its
    combined Lens scores and the verdict of its check. With no probe code it is
    unscored and not passed, and `evidence` is None."""
    code: str
    scores: Dict[str, Any]
    energy_raw: Any
    energy_norm: Any
    cx_calibrated: bool
    passed: bool
    stdout: str
    stderr: str
    evidence: Any


def _score_and_test_probe(ctx, probe_code, tokens, check_candidate):
    """Check the probe, which has no score; its tokens count toward the run once it produced code."""
    emit, result = ctx.emit, ctx.result
    probe_scores = dict(scoring.NEUTRAL_COMBINED)
    probe_energy_raw, probe_energy_norm = 0.0, 0.5
    probe_cx_calibrated = False
    probe_passed = False
    probe_stdout = probe_stderr = ""
    probe_evidence = None
    if probe_code:
        # V3 does not call the Lens (ADR 0014).
        probe_scores = dict(scoring.UNSCORED_COMBINED)
        probe_energy_raw = probe_scores["cx_energy"]
        probe_energy_norm = probe_scores["cx_normalized"]
        probe_cx_calibrated = probe_scores["cx_calibrated"]
        probe_failure = probe_scores.get("failure")
        reason = scoring.describe_lens_failure(probe_failure) if probe_failure else "lens skipped"
        emit("probe_scored", f"unscored ({reason})",
             scored=False,
             gx_score=probe_scores["gx_score"],
             gx_available=probe_scores["gx_available"],
             verdict=probe_scores["verdict"],
             failure=probe_failure)
        probe_passed, probe_stdout, probe_stderr, probe_evidence = check_candidate(probe_code)
        emit("probe_sandbox", f"passed={probe_passed} stderr={probe_stderr[:80] if probe_stderr else ''}")
        result["total_tokens"] += tokens
    return _Probe(probe_code, probe_scores, probe_energy_raw, probe_energy_norm,
                  probe_cx_calibrated, probe_passed, probe_stdout, probe_stderr,
                  probe_evidence)
def _smoke_language(file_path):
    """The language of the target file: from its extension, or Python when
    the task names no file. It keeps the Python-only vetoes off other files."""
    _ext = Path(file_path).suffix.lower() if file_path else ""
    _ext_to_lang = {
        ".py": "python", ".pyw": "python", ".pyi": "python",
        ".html": "html", ".htm": "html",
        ".json": "json",
        ".yaml": "yaml", ".yml": "yaml",
        ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
        ".ts": "typescript", ".tsx": "typescript",
        ".xml": "xml",
        ".sh": "bash", ".bash": "bash",
        ".go": "go",
        ".java": "java",
        ".kt": "kotlin",
        ".rs": "rust",
        ".rb": "ruby",
        ".php": "php",
    }
    # A named file of another class keeps its own name. Defaulting it to
    # Python would run the Python-only checks on a stylesheet or a C file.
    if file_path:
        smoke_language = _ext_to_lang.get(_ext, _ext.lstrip(".") or "unknown")
    else:
        smoke_language = "python"
    return smoke_language


def _with_file_context(problem, files):
    """The problem, with the project's existing files in front of it when
    the caller sent any."""
    # If existing file context is provided, prepend it to the problem
    # so all V3 modules (PlanSearch, PR-CoT, etc.) can see the code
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
    # Set beside cancel_scope because it has the same lifetime and the
    # same reason for living on the adapter: PlanSearch dispatches from
    # worker threads, and a thread inherits neither a ContextVar nor a
    # local — it only sees the request-scoped object it was handed.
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


# The stages that cannot start without a model call. The
# probe is not one of them: the supplied reply takes its place.
_MODEL_STAGES = frozenset(("plansearch", "divsampling", "pr_cot", "refinement"))


def _start_stage(ctx, name):
    """True when the request leaves the stage on and the stage has the model
    call it needs. Records the stage as ran, or why it did not start."""
    if name in _MODEL_STAGES and ctx.no_call_left():
        _record_stage(ctx, name, "no model call left")
        return False
    _record_stage(ctx, name, "ran")
    return ctx.stages[name]


def _record_the_rest(ctx):
    """The record of each stage that has none yet: the run ended before it."""
    for name in STAGES:
        no_call = name in _MODEL_STAGES and ctx.no_call_left()
        _record_stage(ctx, name, "no model call left" if no_call else "not reached")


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


def _start_with_open_slots(ctx, name, open_slots):
    """True when the stage is on and has slots to fill. Records the stage
    as ran, switched off, or skipped for no open slots."""
    if open_slots == 0:
        _record_stage(ctx, name, "no open slots")
        return False
    return _start_stage(ctx, name)


def _thinking_tier(ctx, tier):
    """The thinking tier of one generation call: the tier asked for with
    Budget Forcing on, no thinking with it off."""
    return tier if _start_stage(ctx, "budget_forcing") else "nothink"


def _exit_with_first_reply(ctx):
    """The finished run when the caller's first reply may leave, else None.
    It leaves when it passed the caller's gates, its score is at or above
    the deliver threshold, and the early_exit stage is on. A Python reply
    must also parse. V3 parses a Python reply and checks nothing else, so
    the result holds no evidence record."""
    reply = ctx.first_reply
    if reply is None or not reply["gates_passed"] or "score" not in reply:
        return None
    # A plain >= on two numbers of one unit: negative scores work.
    if reply["score"] < reply["deliver_threshold"]:
        return None
    # A reply that does not parse is candidate 1, so the pipeline replaces it.
    if parse_check.parse_check(ctx.file_path, reply["code"])[0] == parse_check.FAILED:
        return None
    if not _start_stage(ctx, "early_exit"):
        return None
    ctx.emit("first_reply_pass", "The first reply passed its gates and score — returning it")
    result = ctx.result
    result["passed"] = True
    result["code"] = reply["code"]
    result["phase_solved"] = "first_reply"
    result["candidates_generated"] = 1
    result["total_time_ms"] = (time.time() - ctx.start) * 1000
    result["events"] = ctx.events
    return result


# The stages that a turn request does not run, by its start stage.
TURN_SKIPS = {
    "pr_cot": ("probe", "budget_forcing", "early_exit", "allocation", "plansearch",
               "divsampling", "sandbox_selection", "refinement"),
    "refinement": ("probe", "budget_forcing", "early_exit", "allocation", "plansearch",
                   "divsampling", "sandbox_selection", "pr_cot"),
    "candidates": ("probe", "early_exit", "allocation"),
}


def _turn_failing(turn):
    """The failed attempts of a turn as the FailingCandidate list of repair:
    the last attempt alone for a pr_cot start, else each one, oldest first."""
    failing = [FailingCandidate(index=i, code=f["code"], error_output=f["error"])
               for i, f in enumerate(turn["failures"])]
    return failing[-1:] if turn["start_stage"] == "pr_cot" else failing


def _generation_problem(ctx):
    """The problem text that PlanSearch and DivSampling get. It also has the
    code and the error of each failed attempt that the run knows, oldest
    first, so that the new candidates do not repeat them."""
    if not ctx.failures:
        return ctx.problem
    attempts = [f"Failed attempt {n}:\n```\n{f['code']}\n```\nError:\n{f['error']}"
                for n, f in enumerate(ctx.failures, start=1)]
    return "\n\n".join([ctx.problem, *attempts, "Use a different approach than the failed attempts"])


def _evaluate_probe(ctx, probe, _task):
    """Candidate zero's contract record, kept in the result and the capture.

    Returns (probe_result, result): result is the finished run when the
    probe passed and its own record closes, else None.
    """
    file_path, emit, capture, result, start, events = (
        ctx.file_path, ctx.emit, ctx.capture, ctx.result, ctx.start, ctx.events)
    probe_code, probe_passed, probe_evidence = probe.code, probe.passed, probe.evidence
    probe_scores, probe_energy_raw, probe_energy_norm = probe.scores, probe.energy_raw, probe.energy_norm
    probe_cx_calibrated = probe.cx_calibrated
    probe_result = _evaluate_candidate(
        file_path, probe_code, probe_passed, emit, task=_task)
    probe_adapter = probe_result["adapter_id"]
    result["evidence_record"] = probe_result
    capture.note_candidate(
        role="candidate_zero", index=0, code=probe_code,
        accepted=probe_passed, record=probe_result, phase="probe",
        lens={"energy": probe_energy_raw, "energy_norm": probe_energy_norm,
              "energy_calibrated": probe_cx_calibrated,
              "token_assertion": probe_scores.get("token_assertion"),
              "gx_score": probe_scores.get("gx_score"),
              "verdict": probe_scores.get("verdict"),
              "failure": probe_scores.get("failure")})
    emit("probe_evidence",
         f"adapter={probe_adapter} strength={probe_result['evidence_strength']} "
         f"supported={probe_result['supported']}",
         adapter=probe_adapter, strength=probe_result["evidence_strength"])

    # Early return is contract.select over the candidate's own record: it
    # closes only when that exact record is the VERIFIED WINNER
    # under its own rubric. A best record that is not closure-eligible,
    # anything unsupported, failed or incomparable, and any record whose
    # hash does not match these bytes, all leave the pipeline open. The
    # strength floor comes from the contract, so an artifact class whose
    # contract closes on syntax legitimately may, and one that demands
    # behaviour still cannot close on a compile.
    if (probe_passed and _record_closes(probe_result, probe_code)
            and _start_stage(ctx, "early_exit")):
        emit("probe_pass", "Probe passed — returning early")
        result["passed"] = True
        result["code"] = probe_code
        result["phase_solved"] = "probe"
        result["candidates_generated"] = 1
        result["total_time_ms"] = (time.time() - start) * 1000
        result["verification_evidence"] = probe_evidence
        result["winning_score"] = probe_energy_norm
        result["events"] = events
        return probe_result, result
    _record_stage(ctx, "early_exit", "the probe did not pass and close")
    return probe_result, None


def _first_reply_is_hard(ctx, probe):
    """True when the first reply needs other candidates: V3's check of it
    failed, the caller's gates refused it, its score is below the deliver
    threshold, or one of the two name checks of the selection refuses it."""
    reply = ctx.first_reply
    return (not probe.passed or not reply["gates_passed"]
            or ("score" in reply and reply["score"] < reply["deliver_threshold"])
            or _fails_a_name_check(reply["code"], ctx.files, ctx.file_path, ctx.smoke_language))


def _allocate(ctx, probe, diagnostic_total_candidates):
    """Phase 2: k and the thinking tier: k 3 for a hard first reply and
    k 1 for another one. A diagnostic floor may raise k. Returns
    (k, budget_tier, bf_tier)."""
    check_client, emit = ctx.check_client, ctx.emit
    # ===== PHASE 2: K ALLOCATION =====
    check_client()
    emit("phase2", "Allocating compute budget...")
    if not _start_stage(ctx, "allocation"):
        # The gate's own floor.
        alloc = cxgx_gate.Allocation(k=cxgx_gate.K_FLOOR, tier=cxgx_gate.FLOOR_TIER,
                                     base_tier=cxgx_gate.FLOOR_TIER, gx_escalation=0,
                                     reason="switched off")
    elif _first_reply_is_hard(ctx, probe):
        # The approved rule: a hard answer gets 3 candidates.
        alloc = cxgx_gate.Allocation(k=ROUND_CANDIDATES, tier="standard",
                                     base_tier="standard", gx_escalation=0,
                                     reason="the first reply is hard")
    else:
        # The first reply passes each check that can remove it, and no candidate
        # of this request has a score. The selection then takes the lowest
        # index, which is the first reply, whatever V3 generates.
        alloc = cxgx_gate.Allocation(k=1, tier="standard",
                                     base_tier="standard", gx_escalation=0,
                                     reason="the first reply is not hard")
    k, budget_tier = alloc.k, alloc.tier
    bf_tier = budget_tier
    # Diagnostic floor: raises the pool, never lowers it, and leaves the
    # tier and every budget guard exactly as allocated.
    if diagnostic_total_candidates and diagnostic_total_candidates > k:
        emit("diagnostic_allocation",
             f"k raised {k} -> {diagnostic_total_candidates} for measurement",
             allocated_k=k, diagnostic_k=diagnostic_total_candidates)
        k = diagnostic_total_candidates
    emit("phase2_allocated", f"k={k} tier={budget_tier}",
         k=k, tier=budget_tier, base_tier=alloc.base_tier,
         gx_escalation=alloc.gx_escalation,
         capped_from=alloc.capped_from, reason=alloc.reason)
    return k, budget_tier, bf_tier


@dataclasses.dataclass
class _RunPool:
    """The selectable pool of one run from phase one on: the candidates,
    the first reply first when it has code. `probe_code` names candidate
    zero in the capture. `repairs_left` is the count of repairs that the run
    can still make."""
    candidates: List[Dict[str, Any]]
    probe_code: str
    repairs_left: int


def _rank_key(candidate):
    """The sort key of the pool: the order of creation, the lowest index first."""
    return candidate["index"]


def _finish_with_best(ctx, run_pool, reason: str) -> Dict[str, Any]:
    """Hand back the best candidate found so far: the first passing
    candidate in the order of _rank_key.

    A run whose model calls are spent has to return its best answer:
    returning nothing discards every verified candidate.

    Vetoed candidates stay excluded for the same reason the end-of-run
    fallback excludes them: "executes but is wrong" is worse than an
    honest failure.
    """
    emit, capture, result, start, events = (
        ctx.emit, ctx.capture, ctx.result, ctx.start, ctx.events)
    candidates, probe_code = run_pool.candidates, run_pool.probe_code
    emit("budget_exhausted", reason, candidates=len(candidates))
    pool = [c for c in candidates if not c.get("vetoed_by")]
    passing = [c for c in pool if c.get("passed")]
    chosen = None
    if passing:
        passing.sort(key=_rank_key)
        chosen = passing[0]
        result["passed"] = True
        result["phase_solved"] = "budget"
    else:
        # No code rather than an unverified candidate. The caller's
        # baseline is the model's own write, which is syntax- and
        # structure-gated; a candidate that failed its check is
        # not better than that, and ranking the failures by energy
        # picks among them without evidence.
        #
        # Measured across a 28-session run: 7 of 8 returns took the
        # unverified path and task success fell 20/28 to 17/28 —
        # aoc_course and aoc_slope went 2/2 to 0/2 — while harness
        # integrity reached 28/28. The same reasoning the vetoed
        # path already uses: "executes but is wrong" is worse than
        # an honest failure.
        emit("budget_no_verified_candidate",
             f"{len(pool)} candidate(s), none verified — "
             f"leaving the caller's gated baseline in place")
    # A budget boundary can land after Lens scoring but before the
    # check of the pool.  Preserve those scored candidates as explicitly
    # unverified observations so diagnostic capture accounts for
    # every pre-score tokenization/embedding without changing which
    # candidate the live pipeline returns.
    for candidate in pool:
        _capture_pool_member(capture, candidate, probe_code)
    capture.note_pool(
        phase="budget", pool=passing,
        lens_index=(chosen or {}).get("index"),
        status="budget_exhausted", reason=reason,
        ineligible=len(pool) - len(passing))
    if chosen is not None:
        result["code"] = chosen["code"]
        result["verification_evidence"] = chosen.get("verification_evidence", [])
        result["winning_score"] = chosen.get("energy_norm", 0.0)
    result["total_time_ms"] = (time.time() - start) * 1000
    result["events"] = events
    return result


def _seed_with_probe(candidates, probe, probe_result):
    """Phase one's first candidate: the probe, as candidate 0 with its
    phase-zero evidence, when it produced code."""
    probe_code, probe_scores, probe_passed = probe.code, probe.scores, probe.passed
    probe_energy_raw, probe_energy_norm, probe_cx_calibrated = probe.energy_raw, probe.energy_norm, probe.cx_calibrated
    probe_stdout, probe_stderr, probe_evidence = probe.stdout, probe.stderr, probe.evidence
    # Start with probe if it produced code
    if probe_code:
        candidates.append({
            # Phase-zero evidence is cached here so candidate zero is
            # never re-probed, and never enters selection with defaults.
            # One canonical record, no parallel copies of its fields.
            "contract_record": probe_result,
            "index": 0, "code": probe_code,
            "energy": probe_energy_raw, "energy_norm": probe_energy_norm,
            "energy_calibrated": probe_cx_calibrated,
            "lens_failure": probe_scores.get("failure"),
            "passed": probe_passed, "stdout": probe_stdout, "stderr": probe_stderr,
            "verification_evidence": probe_evidence,
        })


def _test_pool(ctx, run_pool, check_candidate, _task):
    """Check every pool member in the order of _rank_key, and give each its
    contract record. A candidate already verified keeps its verdict. Returns
    (candidates, passing)."""
    emit, check_client, capture, file_path = ctx.emit, ctx.check_client, ctx.capture, ctx.file_path
    candidates, probe_code = run_pool.candidates, run_pool.probe_code
    # ===== CANDIDATE CHECK =====
    emit("sandbox_test", f"Testing {len(candidates)} candidates...",
         candidates=len(candidates))
    candidates.sort(key=_rank_key)

    passing = []
    for c in candidates:
        check_client()
        if c.get("passed"):
            # Cached check result -- do NOT skip evidence. A parse
            # check sets passed=True for an interactive artifact, so
            # continuing here without a record would let candidate zero
            # enter the pool with no behavioural evidence, and rank_key
            # would see defaults for it.
            if "contract_record" not in c:
                c["contract_record"] = _evaluate_candidate(
                    file_path, c["code"], True, emit, task=_task)
            _capture_pool_member(capture, c, probe_code)
            passing.append(c)
            continue
        sb_start = time.time()
        passed, stdout, stderr, verification_evidence = check_candidate(c["code"])
        sb_ms = int((time.time() - sb_start) * 1000)
        c["passed"] = passed
        c["stdout"] = stdout
        c["stderr"] = stderr
        c["verification_evidence"] = verification_evidence
        # ONE structured evaluation path: candidate zero and every
        # generated candidate get the same adapter, the same probe and
        # the same evidence record. A second set of verification
        # semantics would leave generated candidates with only a boolean,
        # and ATLAS could not rank the alternatives it generates.
        c["contract_record"] = _evaluate_candidate(
            file_path, c["code"], passed, emit, task=_task)
        _capture_pool_member(capture, c, probe_code)
        if passed:
            passing.append(c)
            emit("sandbox_pass", f"Candidate {c['index']} passed",
                 index=c["index"], elapsed_ms=sb_ms,
                 energy=c.get("energy_norm", 0.0))
        else:
            emit("sandbox_fail", f"Candidate {c['index']} failed",
                 index=c["index"], elapsed_ms=sb_ms,
                 stderr=(stderr or "")[:120])

    emit("sandbox_done", f"{len(passing)}/{len(candidates)} passed",
         passed=len(passing), total=len(candidates))
    return candidates, passing


def _select(ctx, passing):
    """Candidate selection among the candidates that passed: the lowest
    index, the order of creation. Contract selection over the records is
    what the evidence envelope reports. Returns the finished run, or None when no candidate is
    selectable."""
    emit, capture, result = ctx.emit, ctx.capture, ctx.result
    # ===== CANDIDATE SELECTION =====
    if passing:
        ci_list = [
            CandidateInfo(c["index"], c["code"], c["energy"], bool(c["passed"]))
            for c in passing
        ]
        selected = min(ci_list, key=lambda c: c.index)

        _select_by_contract(passing, selected, result, capture)

        if selected:
            winner = _announce_selection(emit, passing, selected)
            return _deliver_selected(ctx, selected, winner)
    return None


def _deliver_selected(ctx, selected, winner):
    """The finished run of a selected candidate: its code, the phase it
    solved in, its evidence and its score."""
    result, start, events = ctx.result, ctx.start, ctx.events
    result["passed"] = True
    result["code"] = selected.code
    result["phase_solved"] = "phase1"
    result["total_time_ms"] = (time.time() - start) * 1000
    result["verification_evidence"] = (winner or {}).get("verification_evidence", [])
    result["winning_score"] = (winner or {}).get("energy_norm", 0.0)
    result["evidence_record"] = ((winner or {}).get("contract_record")
                                 or result.get("evidence_record"))
    result["events"] = events
    return result


def _test_and_select(ctx, run_pool, check_candidate, _task):
    """Phase one after generation: check the pool, apply the three vetoes
    and select. Returns the finished run,
    or None when nothing is selectable."""
    emit, files, file_path, smoke_language = ctx.emit, ctx.files, ctx.file_path, ctx.smoke_language
    _, passing = _test_pool(ctx, run_pool, check_candidate, _task)
    passing = _lens_veto(passing, emit)
    passing = _structural_veto(passing, files, smoke_language, emit)
    passing = _call_graph_veto(passing, files, file_path, smoke_language, emit)
    return _select(ctx, passing)


def _enter_repair(ctx, run_pool):
    """Phase 3's entry. With no model call left, the best so far is the
    result: it is returned. Else None, and repair runs."""
    check_client, emit = ctx.check_client, ctx.emit
    # ===== PHASE 3: VERIFIED ITERATIVE REFINEMENT =====
    check_client()
    if ctx.no_call_left():
        return _finish_with_best(ctx, run_pool, "budget spent before the repair phase")
    failing = len(_failing_candidates(ctx, run_pool))
    emit("phase3", f"{failing} checked candidate(s) failed — entering repair phase...",
         failing=failing)
    return None


def _failing_candidates(ctx, run_pool):
    """Every pool member that a check ran on and that did not pass, in the
    order of _rank_key, as the FailingCandidate list repair works on."""
    failing = [
        FailingCandidate(
            index=c["index"], code=c["code"],
            error_output=c.get("stderr", ""),
        )
        # A member with no contract record was never checked, so it has no
        # error to repair.
        for c in sorted(run_pool.candidates, key=_rank_key)
        if "contract_record" in c and not c.get("passed")
    ]
    return failing


def _call_chain_context(ctx, failing):
    """The call-graph context of the first failing candidate's failing
    function, built once for both repair strategies; "" when there is none."""
    files, emit = ctx.files, ctx.emit
    # Build call-graph context for the failing
    # function once, reuse across PR-CoT + refinement. Skips
    # cleanly when stderr isn't a Python traceback or the failing
    # function isn't defined in the project — both arms get plain
    # error_output in that case. The block is a multi-hop
    # reachability slice (entry-point path, transitive impact,
    # callees). Fail-soft on any graph failure.
    chain_context_block = ""
    if failing:
        failing_func = symbols._failing_function_from_stderr(failing[0].error_output)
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
        parent_code=(failing[0].code if failing else None))
    passed, _, _, repair_evidence = check_candidate(repair_code)
    # Repairs are late-generated candidates.  In evidence
    # mode they need the same observational Lens record as
    # phase-one candidates; otherwise a successful repair
    # is captured with an empty Lens object and the frozen
    # diagnostic cannot prove its pre-score token bound.
    # Keep this capture-only so ordinary product behavior
    # and live repair selection remain unchanged.
    # V3 does not call the Lens (ADR 0014).
    repair_lens = _unscored_lens_fields() if capture.enabled else None
    # A repair is a candidate, and a candidate with no record
    # is one nothing can say anything about. Same canonical
    # adapter->contract path as every other candidate; it adds
    # no generation of its own.
    capture.note_candidate(
        role="repair", index=None, code=repair_code,
        accepted=passed,
        record=_evaluate_candidate(
            file_path, repair_code, passed, emit,
            task=_task),
        phase="repair_pr_cot", lens=repair_lens)
    return passed, repair_evidence


def _leave_baseline(ctx, run_pool):
    """The end of a run with nothing verified: no code, so the caller keeps
    its own gated baseline. Returns the result."""
    emit, result, start, events = ctx.emit, ctx.result, ctx.start, ctx.events
    # ===== FALLBACK: nothing passed, so no code is returned =====
    # The caller keeps its baseline, the model's own write, which is
    # syntax- and structure-gated; a candidate that failed its check is
    # not better than that, and ranking failures by energy picks among
    # them without evidence.
    #
    # Vetoed candidates are excluded outright: a veto means "executes but
    # is wrong" (stub, NameError-in-waiting), which is worse than an
    # honest failed check. Same reasoning as the budget boundary.
    unverified = [c for c in run_pool.candidates if not c.get("vetoed_by")]
    if unverified:
        emit("fallback_unverified",
             f"{len(unverified)} candidate(s), none passed verification — "
             f"leaving the caller's gated baseline in place")
    elif run_pool.candidates:
        emit("fallback_all_vetoed",
             "Every candidate was vetoed — returning no code")
    result["total_time_ms"] = (time.time() - start) * 1000
    result["events"] = events
    return result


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
        that file's role: every top-level name it binds. Every path that can
        hand back code -- phase one, PR-CoT, refinement, the budget boundary
        -- is held to these checks, and the reason reaches repair as the
        error to fix."""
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
