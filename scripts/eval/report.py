"""Aggregates over session records: rates with intervals, and no task text."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from grading import GRADER_ERROR, PASS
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


def arm_summary(records: list) -> dict:
    """One arm's numbers. Grader errors are counted apart and graded neither way."""
    graded = [r for r in records if r["grade"] != GRADER_ERROR]
    passed = sum(1 for r in graded if r["grade"] == PASS)
    completed = [r for r in graded if r["status"] == COMPLETED]
    false_completed = sum(1 for r in completed if r["grade"] != PASS)
    return {
        "sessions": len(records),
        "grader_errors": len(records) - len(graded),
        "passed": passed, "graded": len(graded),
        "pass_rate": _rate(passed, len(graded)),
        "completed": len(completed),
        "false_completed": false_completed,
        "false_completed_rate": _rate(false_completed, len(completed)),
        "passed_not_completed": sum(1 for r in graded
                                    if r["grade"] == PASS and r["status"] != COMPLETED),
        # A row of phase0.py has "stop" where a row of driver.py has "reason".
        "endings_of_failures": dict(Counter(f"{r['status']}/{r['reason'] if 'reason' in r else r['stop']}"
                                            for r in graded if r["grade"] != PASS)),
        "tasks_whose_repeats_disagree": _disagreeing_tasks(graded),
        "pass_rate_by_kind": _by_kind(graded),
    }


def phase0_summary(rows: list) -> dict:
    """One arm of Phase 0: the rows of one phase0.py output folder. The task
    specification asks for the session scripts as a subgroup, and for the
    share of obligations met of each long task. The shares have no task name."""
    long_tasks = defaultdict(list)
    for r in rows:
        if r.get("stratum") == "long" and r["status"] == "ok" and r["check"] != GRADER_ERROR:
            long_tasks[r["task"]].append(r)
    shares = [_obligations(rs)["share"] for rs in long_tasks.values()]
    return dict(_phase0_group(rows),
                # A long task that names no obligations has no share.
                obligations_met_share_of_each_long_task=sorted(s for s in shares if s is not None),
                session_scripts=_phase0_group([r for r in rows if r["messages"] > 1]))


def _phase0_group(rows: list) -> dict:
    """The numbers of a group of Phase 0 rows. A run that the harness could
    not measure (not valid) and a run whose final check broke are counted
    apart, and are in no rate. A delivered run has the grade "pass"."""
    valid = [r for r in rows if r["status"] == "ok"]
    checked = [r for r in valid if r["check"] != GRADER_ERROR]
    return {
        "runs": len(rows),
        "not_valid": len(rows) - len(valid),
        "final_check_errors": len(valid) - len(checked),
        # Each check of a run: after each request, and the final one.
        "check_errors_of_all_checks": sum(r["grader_errors"] for r in rows),
        "delivered": _rate(sum(r["grade"] == PASS for r in checked), len(checked)),
        "check_passed_not_delivered": sum(r["check"] == PASS and r["grade"] != PASS for r in checked),
        "endings_of_runs_not_delivered": dict(Counter(r["stop"] for r in checked if r["grade"] != PASS)),
        "tasks_whose_repeats_disagree": _disagreeing_tasks(checked),
        "delivered_by_kind": _by_kind(checked),
        "obligations_met": _obligations(checked),
    }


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
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)]}


def _by_kind(graded: list) -> dict:
    """Pass rates per suite category. A kind is a label the suite gives to
    several tasks, never a task's name."""
    kinds = defaultdict(list)
    for r in graded:
        kinds[r.get("kind") or "unlabelled"].append(r)
    return {k: _rate(sum(1 for r in rs if r["grade"] == PASS), len(rs))
            for k, rs in sorted(kinds.items())}


def _disagreeing_tasks(records: list) -> int:
    """Tasks whose repeats did not all grade the same: a count, never a name."""
    grades = defaultdict(set)
    for r in records:
        grades[r["task"]].add(r["grade"])
    return sum(1 for g in grades.values() if len(g) > 1)
