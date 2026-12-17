"""Aggregates over session records: rates with intervals, and no task text."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from grading import CONCLUSIVE, PASS, GraderState, final_workspace_state, read_grader_state
from result import COMPLETED

Z95 = 1.959964


def wilson(k: int, n: int, z: float = Z95) -> tuple:
    """The Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def difference(k1: int, n1: int, k2: int, n2: int) -> tuple:
    """p1 - p2 with Newcombe's hybrid score interval."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p1 - p2
    return (d, d - math.hypot(p1 - l1, u2 - p2),
            d + math.hypot(u1 - p1, p2 - l2))


def grade_counts(states) -> dict:
    """Count final workspace checks, including attempts with missing evidence."""
    counts = Counter(states)
    passed, failed = counts[GraderState.PASS], counts[GraderState.FAIL]
    return {"passed": passed, "failed": failed, "graded": passed + failed,
            "pass_rate": _rate(passed, passed + failed),
            "unchecked": counts[GraderState.UNCHECKED], "indeterminate": counts[GraderState.INDETERMINATE],
            "missing_check_evidence": counts[None]}


def arm_summary(records: list) -> dict:
    """Report measured workspace grades and the coverage of those measurements."""
    rows = [dict(r, grader_state=read_grader_state(r, "grade")) for r in records]
    counts = grade_counts(r["grader_state"] for r in rows)
    graded = [r for r in rows if r["grader_state"] in CONCLUSIVE]
    completed = [r for r in graded if r["status"] == COMPLETED]
    failed = [r for r in graded if r["grader_state"] == GraderState.FAIL]
    false_completed = sum(r["status"] == COMPLETED for r in failed)
    return {
        "sessions": len(rows), **counts,
        "grader_errors": counts["indeterminate"],
        "completed": len(completed),
        "false_completed": false_completed,
        "false_completed_rate": _rate(false_completed, len(completed)),
        "passed_not_completed": sum(r["grader_state"] == GraderState.PASS and r["status"] != COMPLETED for r in graded),
        "endings_of_failures": dict(Counter(r["status"] for r in failed)),
        "tasks_whose_repeats_disagree": _disagreeing_tasks(graded, "grader_state"),
        "pass_rate_by_kind": _by_kind(graded, "grader_state", GraderState.PASS),
    }


def phase0_summary(rows: list) -> dict:
    """Report final workspace grades separately from valid deliveries."""
    rows = [dict(r, grader_state=final_workspace_state(r)) for r in rows]
    long_tasks = defaultdict(list)
    for r in rows:
        if r.get("stratum") == "long" and r["status"] == "ok" and r["grader_state"] in CONCLUSIVE:
            long_tasks[r["task"]].append(r)
    shares = [_obligations(rs)["share"] for rs in long_tasks.values()]
    return dict(_phase0_group(rows),
                obligations_met_share_of_each_long_task=sorted(s for s in shares if s is not None),
                session_scripts=_phase0_group([r for r in rows if r["messages"] > 1]))


def _phase0_group(rows: list) -> dict:
    """Measure delivery only for valid runs with a conclusive final check."""
    counts = grade_counts(r["grader_state"] for r in rows)
    valid = [r for r in rows if r["status"] == "ok"]
    checked = [r for r in valid if r["grader_state"] in CONCLUSIVE and r["grade"] != "unverified"]
    delivered = sum(r["grade"] == PASS for r in checked)
    return {
        "runs": len(rows), **counts,
        "not_valid": len(rows) - len(valid),
        "final_check_errors": counts["indeterminate"],
        "false_completed": sum(r["stop"] == "client_ended" and r["grader_state"] == GraderState.FAIL for r in rows),
        "check_errors_of_all_checks": sum(r["grader_errors"] for r in rows),
        "delivered": _rate(delivered, len(checked)),
        **_compute(rows, delivered),
        "check_passed_not_delivered": sum(r["grader_state"] == GraderState.PASS and r["grade"] != PASS for r in checked),
        "endings_of_runs_not_delivered": dict(Counter(r["stop"] for r in checked if r["grade"] != PASS)),
        "tasks_whose_repeats_disagree": _disagreeing_tasks(checked, "grade"),
        "delivered_by_kind": _by_kind(checked, "grade", PASS),
        "obligations_met": _obligations(checked),
    }


def _compute(rows: list, delivered: int) -> dict:
    """The compute of all runs, also of the runs that are not valid. A row from before `gpu_s` makes it unknown."""
    if any("gpu_s" not in r for r in rows):
        return {"generated_tokens": None, "gpu_hours": None, "delivered_per_gpu_hour": None}
    gpu_hours = sum(r["gpu_s"] for r in rows) / 3600
    return {"generated_tokens": sum(r["generated_tokens"] for r in rows), "gpu_hours": round(gpu_hours, 4),
            "delivered_per_gpu_hour": round(delivered / gpu_hours, 4) if gpu_hours else None}


def _obligations(rows: list) -> dict:
    met, of = sum(r["obligations_met"] for r in rows), sum(r["obligations"] for r in rows)
    return {"met": met, "of": of, "share": round(met / of, 4) if of else None}


def compare(atlas: list, baseline: list) -> dict:
    """Both arms, and ATLAS's pass rate minus the baseline's."""
    a, b = arm_summary(atlas), arm_summary(baseline)
    out = {"atlas": a, "baseline": b}
    if a["graded"] and b["graded"]:
        d, lo, hi = difference(a["passed"], a["graded"], b["passed"], b["graded"])
        out["pass_rate_difference"] = {"estimate": round(d, 4), "ci95": [round(lo, 4), round(hi, 4)]}
    return out


def _rate(k: int, n: int) -> dict:
    if not n:
        return {"k": k, "n": 0, "rate": None, "ci95": None}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4),
            "ci95": [round(lo, 4), round(hi, 4)]}


def _by_kind(graded: list, field: str, passing: str) -> dict:
    """Pass rates per suite category. A kind is a label the suite gives to
    several tasks, never a task's name."""
    kinds = defaultdict(list)
    for r in graded:
        kinds[r.get("kind") or "unlabelled"].append(r)
    return {k: _rate(sum(1 for r in rs if r[field] == passing), len(rs))
            for k, rs in sorted(kinds.items())}


def _disagreeing_tasks(records: list, field: str) -> int:
    """Tasks whose repeats did not all grade the same: a count, never a name."""
    grades = defaultdict(set)
    for r in records:
        grades[r["task"]].add(r[field])
    return sum(1 for g in grades.values() if len(g) > 1)
