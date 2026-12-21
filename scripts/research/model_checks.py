#!/usr/bin/env python3
"""Score the Gemma precision replay and the bare-engine Gemma vs Qwen comparison.

  model_checks.py tokenize-replay --manifest FILE --rows FILE --arm ARM --engine URL --out FILE [--seeds 1040 1041]
  model_checks.py precision --manifest FILE --control-rows FILE --precision-rows FILE \
      --control-tokens FILE --precision-tokens FILE [--seeds 1040 1041]
  model_checks.py live --gemma DIR --qwen DIR --seeds 77 78 79 --tasks-file FILE [--qwen-first-seeds 78]
  model_checks.py --self-check

docs/reports/4.0/model-checks.md registers the rules. Private inputs stay on the development server;
this script prints aggregate counts, timings, ratios, intervals and hashes only.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import median
import sys
import tempfile

RESEARCH_DIR = Path(__file__).resolve().parent
EVAL_DIR = RESEARCH_DIR.parent / "eval"
sys.path.insert(0, str(RESEARCH_DIR))
sys.path.insert(0, str(EVAL_DIR))

from first_turn_length import read_stream, token_count
from grading import GraderState, final_workspace_state
from masking_replay import invalid_reply
from phase0_compare import InputError, STRATA, check_settings, delivered, read_jsonl, validate_request
from phase0_relay import gpu_seconds, read_reply, whole_count
from python_write_replay import (
    CUT_CALL,
    EMPTY_REPLY,
    ENGINE_ERROR,
    INVALID_CALL,
    INVALID_FORM,
    OUTPUT_LIMIT,
    UNKNOWN_TOOL,
    count_forms,
    form_classes,
)

BOOTSTRAP_SEED = 938
BOOTSTRAP_DRAWS = 10_000
RANK_LOW = 249   # 250th of 10,000 sorted draws (1-indexed)
RANK_HIGH = 9749  # 9,750th of 10,000 sorted draws (1-indexed)
COST_FLAG_RATIO = 0.05
LIVE_TASK_COUNT = 24
LIVE_SEEDS = [77, 78, 79]
UNDEFINED_RATIO = "undefined (denominator 0)"
INCOMPLETE_SET_VERDICT = "No result (incomplete set)"
CONTROL_LABEL = "Gemma Q4_K_M (control)"
PRECISION_LABEL = "Gemma Q6_K (precision-file)"
GEMMA_LABEL = "Gemma 4 12B IT Q4_K_M"
QWEN_LABEL = "Qwen3.5 9B Q6_K"

DEFAULT_SUITE_SHA256 = "e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde"
DEFAULT_CLIENT_IMAGE = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
DEFAULT_GRADER_IMAGE = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
EXPECTED_LIMITS = {
    "short": (36, 13_000),
    "medium": (64, 16_000),
    "long": (120, 25_000),
}
STORED_CONTROL_REFERENCE = {
    "replies": 202,
    ENGINE_ERROR: 0,
    OUTPUT_LIMIT: 24,
    INVALID_FORM: 24,
}


def nearest_rank_percentile(values: list[int | float], percentile: float) -> int | float | None:
    """Nearest-rank percentile of a non-empty list, or None when empty."""
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile / 100.0 * len(ordered)) - 1)
    return ordered[index]


def safe_ratio(numerator: float, denominator: float) -> float | None:
    """Return numerator / denominator, or None when denominator is zero."""
    return None if denominator == 0 else numerator / denominator


def format_number(value: float | None, digits: int = 4, suffix: str = "") -> str:
    """Format a number or explicitly mark an undefined ratio."""
    if value is None:
        return UNDEFINED_RATIO
    return f"{value:.{digits}f}{suffix}"


def format_signed(value: float | None, digits: int = 4, suffix: str = "") -> str:
    """Format a signed difference or explicitly mark an undefined value."""
    if value is None:
        return UNDEFINED_RATIO
    return f"{value:+.{digits}f}{suffix}"


def paired_ratio_bootstrap(
    control_by_task: dict[str, tuple[float, float]],
    new_by_task: dict[str, tuple[float, float]],
) -> tuple[float | None, float | None, float | None]:
    """Paired 95% bootstrap interval for new pooled ratio minus default pooled ratio.

    Draws whole tasks with replacement BOOTSTRAP_DRAWS times with seed BOOTSTRAP_SEED.
    Returns (difference, lower, upper), or (None, None, None) if a pooled denominator is zero.
    """
    tasks = sorted(control_by_task.keys() | new_by_task.keys())
    if not tasks:
        return None, None, None
    ctrl_num = sum(control_by_task.get(t, (0.0, 0.0))[0] for t in tasks)
    ctrl_den = sum(control_by_task.get(t, (0.0, 0.0))[1] for t in tasks)
    new_num = sum(new_by_task.get(t, (0.0, 0.0))[0] for t in tasks)
    new_den = sum(new_by_task.get(t, (0.0, 0.0))[1] for t in tasks)
    if ctrl_den == 0 or new_den == 0:
        return None, None, None
    point = new_num / new_den - ctrl_num / ctrl_den
    pairs = [(control_by_task.get(t, (0.0, 0.0)), new_by_task.get(t, (0.0, 0.0))) for t in tasks]
    rng = random.Random(BOOTSTRAP_SEED)
    draws: list[float] = []
    for _ in range(BOOTSTRAP_DRAWS):
        sample = rng.choices(pairs, k=len(pairs))
        c_num = sum(c[0] for c, _ in sample)
        c_den = sum(c[1] for c, _ in sample)
        n_num = sum(n[0] for _, n in sample)
        n_den = sum(n[1] for _, n in sample)
        if c_den == 0 or n_den == 0:
            return point, None, None
        draws.append(n_num / n_den - c_num / c_den)
    draws.sort()
    return point, draws[RANK_LOW], draws[RANK_HIGH]


def interpret_interval(diff: float | None, lower: float | None, upper: float | None) -> str:
    """Apply the registered descriptive interpretation rule to a paired 95% interval."""
    if diff is None or lower is None or upper is None:
        return "No result (missing primary data or zero denominator)"
    if lower <= 0.0 <= upper:
        return "no clear difference"
    if lower > 0.0:
        return "higher for new file on this sample only"
    return "lower for new file on this sample only"


def _cached_token_count(usage: dict, timings: dict) -> int | None:
    """Return cached prompt token count from usage details or timings, or None."""
    details = usage.get("prompt_tokens_details")
    cached = whole_count(details.get("cached_tokens")) if isinstance(details, dict) else None
    return cached if cached is not None else whole_count(timings.get("cache_n"))


def _parse_usage_counts(usage: dict, ok_finish: bool) -> tuple[int | None, int | None, int | None, bool]:
    """Extract prompt, completion, total tokens and validity without replacing missing values with zero."""
    if not ok_finish:
        return None, None, None, False
    prompt_n = whole_count(usage.get("prompt_tokens"))
    completion_n = whole_count(usage.get("completion_tokens"))
    total_n = whole_count(usage.get("total_tokens"))
    valid = None not in (prompt_n, completion_n, total_n) and total_n == prompt_n + completion_n
    return prompt_n, completion_n, total_n, valid


def extract_reply_metrics(row: dict, count_tokens_fn) -> dict:
    """Measure reasoning tokens, cuts, usage and timings for one replay row."""
    status = row.get("status")
    reply_text = row.get("reply") or ""
    if status == 200:
        usage, finish, has_tool_call = read_reply(reply_text)
        channels, _, timings, _ = read_stream(reply_text.encode("utf-8"))
    else:
        usage, finish, has_tool_call = {}, "", False
        channels, timings = {"reasoning": "", "content": "", "tool": ""}, {}

    ok_finish = status == 200 and bool(finish)
    prompt_n, completion_n, total_n, usage_valid = _parse_usage_counts(usage, ok_finish)
    has_text = ok_finish and bool(channels["content"].strip())
    is_cut = ok_finish and finish == "length"
    cut_in_reasoning = is_cut and (not has_text) and (not has_tool_call)
    absent_reasoning = ok_finish and not channels["reasoning"]

    if not ok_finish:
        reasoning_tokens = None
    elif cut_in_reasoning:
        reasoning_tokens = completion_n if usage_valid else None
    else:
        reasoning_tokens = count_tokens_fn(channels["reasoning"])

    return {
        "arm": row["arm"],
        "request": row["request"],
        "seed": row["seed"],
        "status": status,
        "finish_reason": finish,
        "has_tool_call": has_tool_call,
        "has_text": has_text,
        "is_cut": is_cut,
        "cut_in_reasoning": cut_in_reasoning,
        "absent_reasoning": absent_reasoning,
        "prompt_tokens": prompt_n,
        "cached_tokens": _cached_token_count(usage, timings),
        "completion_tokens": completion_n,
        "total_tokens": total_n,
        "usage_valid": usage_valid,
        "reasoning_tokens": reasoning_tokens,
        "elapsed_s": row.get("elapsed_s"),
        "prompt_ms": timings.get("prompt_ms"),
        "predicted_ms": timings.get("predicted_ms"),
        "started_utc": row.get("started_utc"),
    }


def load_replay_arm(rows: list[dict], arm: str, tasks: dict[str, str], seeds: list[int]) -> dict[tuple[str, int], dict]:
    """Validate and index replay rows for one arm by (request, seed)."""
    seed_set = set(seeds)
    indexed: dict[tuple[str, int], dict] = {}
    for row in rows:
        if row.get("arm") != arm:
            raise InputError(f"unexpected arm {row.get('arm')!r}; expected {arm!r}")
        req, seed = row.get("request"), row.get("seed")
        if req not in tasks or seed not in seed_set:
            raise InputError("a replay row has an unregistered request or seed")
        key = (req, seed)
        if key in indexed:
            raise InputError("duplicate replay row for the same arm, request and seed")
        indexed[key] = row
    return indexed


def tokenize_replay_rows(
    manifest_entries: list[dict],
    raw_rows: list[dict],
    arm: str,
    seeds: list[int],
    count_tokens_fn,
) -> list[dict]:
    """Build anonymous per-reply metric records using the verified engine tokenizer."""
    tasks = {entry["request"]: entry["task"] for entry in manifest_entries}
    indexed = load_replay_arm(raw_rows, arm, tasks, seeds)
    order = [entry["request"] for entry in manifest_entries]
    records: list[dict] = []
    for seed in seeds:
        for req in order:
            key = (req, seed)
            if key in indexed:
                records.append(extract_reply_metrics(indexed[key], count_tokens_fn))
    return records


def verify_token_cache(
    rows_by_key: dict[tuple[str, int], dict],
    cache_by_key: dict[tuple[str, int], dict],
) -> None:
    """Confirm cached token records match the raw replay rows on observable fields."""
    if set(rows_by_key) != set(cache_by_key):
        raise InputError("token cache keys do not match replay row keys")
    for key, row in rows_by_key.items():
        cached = cache_by_key[key]
        status = row.get("status")
        usage, finish, has_call = read_reply(row.get("reply") or "") if status == 200 else ({}, "", False)
        comp = whole_count(usage.get("completion_tokens")) if status == 200 and finish else None
        if cached.get("status") != status or cached.get("finish_reason") != finish:
            raise InputError("token cache status or finish reason disagrees with raw replay row")
        if cached.get("has_tool_call") != has_call or cached.get("completion_tokens") != comp:
            raise InputError("token cache tool-call flag or completion tokens disagree with raw replay row")


def verify_stored_reference(counts: dict[str, int]) -> None:
    """Enforce the registered reference counts for the stored Gemma Q4_K_M newest-file rows."""
    for field, expected in STORED_CONTROL_REFERENCE.items():
        if counts.get(field) != expected:
            raise InputError(
                f"stored reference disagrees on {field}: expected {expected}, got {counts.get(field)}"
            )


def _sum_optional_timings(items: list[dict]) -> tuple[float | None, float | None, int]:
    """Sum prompt_ms and predicted_ms across items that report both."""
    prompt_ms = 0.0
    predicted_ms = 0.0
    count = 0
    for item in items:
        if item.get("prompt_ms") is not None and item.get("predicted_ms") is not None:
            prompt_ms += float(item["prompt_ms"])
            predicted_ms += float(item["predicted_ms"])
            count += 1
    if count == 0:
        return None, None, 0
    return prompt_ms, predicted_ms, count


def summarize_replay_arm(
    metrics_by_key: dict[tuple[str, int], dict],
    tasks: dict[str, str],
) -> tuple[dict, dict[str, tuple[float, float]]]:
    """Compute reasoning, cut, usage and compute summaries for one replay arm."""
    items = list(metrics_by_key.values())
    usable_items = [
        (req, item) for (req, _), item in metrics_by_key.items()
        if item["usage_valid"] and item["reasoning_tokens"] is not None
    ]
    usable_reasoning = [int(item["reasoning_tokens"]) for _, item in usable_items]
    total_reasoning = sum(usable_reasoning)
    total_generated = sum(int(item["completion_tokens"]) for _, item in usable_items)
    total_prompt = sum(int(item["prompt_tokens"]) for _, item in usable_items)
    cached_vals = [int(item["cached_tokens"]) for _, item in usable_items if item.get("cached_tokens") is not None]
    total_elapsed = sum(float(item["elapsed_s"]) for item in items if item.get("elapsed_s") is not None)
    prompt_ms, predicted_ms, timings_present = _sum_optional_timings(items)
    starts = [item["started_utc"] for item in items if item.get("started_utc")]

    by_task: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for req, item in usable_items:
        by_task[tasks[req]][0] += int(item["reasoning_tokens"])
        by_task[tasks[req]][1] += int(item["completion_tokens"])

    summary = {
        "replies": len(items),
        "usable_counts": len(usable_items),
        "cuts": sum(bool(item["is_cut"]) for item in items),
        "cuts_in_reasoning": sum(bool(item["cut_in_reasoning"]) for item in items),
        "absent_reasoning": sum(bool(item["absent_reasoning"]) for item in items),
        "replies_with_calls": sum(bool(item["has_tool_call"]) for item in items),
        "median_reasoning": median(usable_reasoning) if usable_reasoning else None,
        "p90_reasoning": nearest_rank_percentile(usable_reasoning, 90),
        "total_reasoning": total_reasoning,
        "total_generated": total_generated,
        "reasoning_share": safe_ratio(total_reasoning, total_generated),
        "prompt_tokens": total_prompt,
        "cached_tokens": sum(cached_vals) if cached_vals else None,
        "cached_present": len(cached_vals),
        "gpu_s": total_elapsed,
        "gpu_s_per_1k": safe_ratio(total_elapsed * 1000.0, total_generated),
        "prompt_ms": prompt_ms,
        "predicted_ms": predicted_ms,
        "timings_present": timings_present,
        "first_utc": min(starts) if starts else None,
        "last_utc": max(starts) if starts else None,
    }
    task_pairs = {task: (float(vals[0]), float(vals[1])) for task, vals in by_task.items()}
    return summary, task_pairs


def reply_indicator_flags(row: dict, metric: dict, tools: list[dict]) -> dict[str, bool]:
    """Binary per-reply flags for paired comparisons in the precision check."""
    ok = row.get("status") == 200
    finish = read_reply(row.get("reply") or "")[1] if ok else ""
    classes = form_classes(row["reply"], finish, tools) if ok and finish else set()
    return {
        "engine_error": not (ok and finish),
        "cut": bool(metric["is_cut"]),
        "cut_in_reasoning": bool(metric["cut_in_reasoning"]),
        "absent_reasoning": bool(metric["absent_reasoning"]),
        "has_tool_call": bool(metric["has_tool_call"]),
        "empty_reply": EMPTY_REPLY in classes,
        "cut_call": CUT_CALL in classes,
        "invalid_call": INVALID_CALL in classes,
        "unknown_tool": UNKNOWN_TOOL in classes,
        "invalid_form": invalid_reply(row, tools),
    }


def paired_binary_counts(
    keys: list[tuple[str, int]],
    ctrl_flags: dict[tuple[str, int], dict[str, bool]],
    new_flags: dict[tuple[str, int], dict[str, bool]],
    field: str,
) -> dict[str, int]:
    """Count (both, default_only, new_only, neither, diff) across matched pairs."""
    both = default_only = new_only = neither = 0
    for key in keys:
        c_val = ctrl_flags[key][field]
        n_val = new_flags[key][field]
        if c_val and n_val:
            both += 1
        elif c_val:
            default_only += 1
        elif n_val:
            new_only += 1
        else:
            neither += 1
    return {
        "both": both,
        "default_only": default_only,
        "new_only": new_only,
        "neither": neither,
        "diff": new_only - default_only,
    }


def evaluate_precision(
    manifest_entries: list[dict],
    ctrl_raw: list[dict],
    prec_raw: list[dict],
    ctrl_cache: list[dict],
    prec_cache: list[dict],
    seeds: list[int],
    ctrl_arm: str = "newest-file",
    prec_arm: str = "precision-file",
    verify_reference: bool = True,
) -> dict:
    """Validate inputs and compute all Check 1 precision replay tables."""
    tasks = {entry["request"]: entry["task"] for entry in manifest_entries}
    tools = {entry["request"]: entry["body"]["tools"] for entry in manifest_entries}
    expected_keys = {(entry["request"], seed) for entry in manifest_entries for seed in seeds}

    ctrl_rows = load_replay_arm(ctrl_raw, ctrl_arm, tasks, seeds)
    prec_rows = load_replay_arm(prec_raw, prec_arm, tasks, seeds)
    ctrl_metrics = load_replay_arm(ctrl_cache, ctrl_arm, tasks, seeds)
    prec_metrics = load_replay_arm(prec_cache, prec_arm, tasks, seeds)
    verify_token_cache(ctrl_rows, ctrl_metrics)
    verify_token_cache(prec_rows, prec_metrics)

    ctrl_forms, _ = count_forms(ctrl_rows, tasks, tools)
    prec_forms, _ = count_forms(prec_rows, tasks, tools)
    if verify_reference:
        verify_stored_reference(ctrl_forms)

    ctrl_summary, ctrl_by_task = summarize_replay_arm(ctrl_metrics, tasks)
    prec_summary, prec_by_task = summarize_replay_arm(prec_metrics, tasks)

    complete = (
        set(ctrl_rows) == expected_keys
        and set(prec_rows) == expected_keys
        and ctrl_summary["usable_counts"] == len(expected_keys)
        and prec_summary["usable_counts"] == len(expected_keys)
    )
    if complete:
        diff, lower, upper = paired_ratio_bootstrap(ctrl_by_task, prec_by_task)
        verdict = interpret_interval(diff, lower, upper)
    else:
        diff, lower, upper = None, None, None
        verdict = "No result (incomplete set or missing primary counts)"

    matched_keys = sorted(set(ctrl_rows) & set(prec_rows))
    ctrl_flags = {k: reply_indicator_flags(ctrl_rows[k], ctrl_metrics[k], tools[k[0]]) for k in matched_keys}
    prec_flags = {k: reply_indicator_flags(prec_rows[k], prec_metrics[k], tools[k[0]]) for k in matched_keys}
    paired = {
        field: paired_binary_counts(matched_keys, ctrl_flags, prec_flags, field)
        for field in (
            "engine_error", "cut", "cut_in_reasoning", "absent_reasoning", "has_tool_call",
            "empty_reply", "cut_call", "invalid_call", "unknown_tool", "invalid_form",
        )
    }

    cost_rel = None
    if ctrl_summary["gpu_s_per_1k"] and prec_summary["gpu_s_per_1k"] is not None:
        cost_rel = (prec_summary["gpu_s_per_1k"] - ctrl_summary["gpu_s_per_1k"]) / ctrl_summary["gpu_s_per_1k"]

    return {
        "expected_replies": len(expected_keys),
        "tasks": len(set(tasks.values())),
        "complete": complete,
        "control": {"summary": ctrl_summary, "forms": ctrl_forms},
        "precision": {"summary": prec_summary, "forms": prec_forms},
        "primary": {"diff": diff, "lower": lower, "upper": upper, "verdict": verdict},
        "paired": paired,
        "matched_pairs": len(matched_keys),
        "cost_rel_diff": cost_rel,
        "cost_flagged": cost_rel is not None and abs(cost_rel) > COST_FLAG_RATIO,
    }


def _format_precision_compute(result: dict) -> list[str]:
    """Render Check 1 compute and timing table plus 5% cost-difference flag."""
    c_sum, p_sum = result["control"]["summary"], result["precision"]["summary"]
    lines = [
        "",
        "### Precision replay: compute and timings",
        "",
        (
            "| File | Calls | Prompt tokens | Cached prompt tokens | Generated tokens | Wall / GPU s "
            "| GPU s / 1k gen | Prompt ms | Generation ms | First call (UTC) | Last call (UTC) |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for label, s in ((CONTROL_LABEL, c_sum), (PRECISION_LABEL, p_sum)):
        cached = s["cached_tokens"] if s["cached_tokens"] is not None else "n/a"
        lines.append(
            f"| {label} | {s['replies']} | {s['prompt_tokens']} | {cached} "
            f"| {s['total_generated']} | {s['gpu_s']:.3f} | {format_number(s['gpu_s_per_1k'], 3)} "
            f"| {format_number(s['prompt_ms'], 1)} | {format_number(s['predicted_ms'], 1)} "
            f"| {s['first_utc'] or 'n/a'} | {s['last_utc'] or 'n/a'} |"
        )
    if result["cost_rel_diff"] is not None:
        flag = "FLAG (> 5%)" if result["cost_flagged"] else "within 5%"
        lines.append(f"\nCost difference (GPU s / 1k generated, Q6_K vs Q4_K_M): {result['cost_rel_diff'] * 100:+.2f}% ({flag}).")
    return lines


def format_precision_report(result: dict) -> str:
    """Render Check 1 precision replay results as Markdown tables."""
    c_sum, p_sum = result["control"]["summary"], result["precision"]["summary"]
    c_frm, p_frm = result["control"]["forms"], result["precision"]["forms"]
    prim = result["primary"]
    lines = [
        "### Precision replay: reasoning tokens and cuts",
        "",
        (
            "| File | Replies | Usable counts | Engine errors | Cuts | Cuts in reasoning | Absent reasoning "
            "| Median reasoning | P90 reasoning | Total reasoning | Total generated | Reasoning share |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, s, f in ((CONTROL_LABEL, c_sum, c_frm), (PRECISION_LABEL, p_sum, p_frm)):
        share_pct = None if s["reasoning_share"] is None else s["reasoning_share"] * 100
        lines.append(
            f"| {label} | {s['replies']} | {s['usable_counts']} | {f[ENGINE_ERROR]} | {s['cuts']} "
            f"| {s['cuts_in_reasoning']} | {s['absent_reasoning']} | {format_number(s['median_reasoning'], 1)} "
            f"| {format_number(s['p90_reasoning'], 1)} | {s['total_reasoning']} | {s['total_generated']} "
            f"| {format_number(share_pct, 2, '%')} |"
        )
    diff_pp = None if prim["diff"] is None else prim["diff"] * 100
    low_pp = None if prim["lower"] is None else prim["lower"] * 100
    high_pp = None if prim["upper"] is None else prim["upper"] * 100
    lines += [
        "",
        f"Primary comparison (Q6_K minus Q4_K_M reasoning share): {format_signed(diff_pp, 2, ' pp')} "
        f"(95% paired task bootstrap CI: [{format_signed(low_pp, 2, ' pp')}, {format_signed(high_pp, 2, ' pp')}]) "
        f"— **{prim['verdict']}**.",
        "",
        "### Precision replay: tool-call forms",
        "",
        (
            "| File | Replies | Engine errors | Output limit | Cuts in reasoning | Replies with calls "
            "| Empty replies | Cut calls | Invalid arguments | Unknown tools | Invalid forms (union) |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, s, f in ((CONTROL_LABEL, c_sum, c_frm), (PRECISION_LABEL, p_sum, p_frm)):
        lines.append(
            f"| {label} | {f['replies']} | {f[ENGINE_ERROR]} | {f[OUTPUT_LIMIT]} | {s['cuts_in_reasoning']} "
            f"| {s['replies_with_calls']} | {f[EMPTY_REPLY]} | {f[CUT_CALL]} | {f[INVALID_CALL]} "
            f"| {f[UNKNOWN_TOOL]} | {f[INVALID_FORM]} |"
        )
    lines += [
        "",
        f"### Precision replay: paired changes ({result['matched_pairs']} matched pairs)",
        "",
        "| Class | Both | Q4_K_M only | Q6_K only | Neither | Q6_K minus Q4_K_M |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, counts in result["paired"].items():
        lines.append(
            f"| {name} | {counts['both']} | {counts['default_only']} | {counts['new_only']} "
            f"| {counts['neither']} | {counts['diff']:+d} |"
        )
    lines.extend(_format_precision_compute(result))
    return "\n".join(lines)


def _check_live_row_consistency(row: dict, records: list[dict], expected_tasks: set[str], seeds: set[int]) -> None:
    """Validate task, seed, limits, grading consistency and non-overlapping GPU time for one live run."""
    if row["task"] not in expected_tasks:
        raise InputError("live row names an unregistered task")
    if row["seed"] not in seeds:
        raise InputError("live row names an unregistered seed")
    if row["stratum"] not in EXPECTED_LIMITS:
        raise InputError("live row has an unknown stratum")
    limits = (row.get("limit_calls"), row.get("limit_tokens"))
    if limits != EXPECTED_LIMITS[row["stratum"]]:
        raise InputError(f"live row limits {limits} disagree with registered stratum limits")
    state = final_workspace_state(row)
    for rec in records:
        validate_request(rec)
    is_deliv = delivered(row)
    if is_deliv and (row.get("check") != "pass" or state != GraderState.PASS or row.get("messages_sent") != row.get("messages")):
        raise InputError("delivered live row contradicts final check or required messages")
    if abs(float(row.get("gpu_s", 0.0)) - gpu_seconds(records)) > 0.01:
        raise InputError("row gpu_s disagrees with non-overlapping sum of model-call elapsed_s")


def _reply_call_details(rec: dict) -> tuple[bool, int, float, float, int]:
    """Return (is_cut_work, cached_tokens, prompt_ms, predicted_ms, timing_seen) for one model call."""
    reply = rec.get("reply") or ""
    if rec.get("status") != 200 or not reply:
        return False, 0, 0.0, 0.0, 0
    usage, finish, _ = read_reply(reply)
    _, _, timings, _ = read_stream(reply.encode("utf-8"))
    is_cut = rec.get("kind") == "work" and finish == "length"
    cached = _cached_token_count(usage, timings) or 0
    if timings.get("prompt_ms") is not None and timings.get("predicted_ms") is not None:
        return is_cut, cached, float(timings["prompt_ms"]), float(timings["predicted_ms"]), 1
    return is_cut, cached, 0.0, 0.0, 0


def _extract_call_timings(records: list[dict]) -> dict[str, float | int]:
    """Extract reported token usage, cut work calls and engine timings from request records.

    A call that the engine refused (for example HTTP 400 over the slot size) reports no usage.
    Its tokens are left out of the token totals, and "usage_calls" gives the denominator.
    """
    model_calls = [rec for rec in records if "call" in rec]
    with_usage = [
        rec for rec in model_calls
        if rec.get("prompt_tokens") is not None and rec.get("completion_tokens") is not None
    ]
    details = [_reply_call_details(rec) for rec in model_calls]
    return {
        "prompt_tokens": sum(rec["prompt_tokens"] for rec in with_usage),
        "cached_tokens": sum(d[1] for d in details),
        "generated_tokens": sum(rec["completion_tokens"] for rec in with_usage),
        "calls": len(model_calls),
        "usage_calls": len(with_usage),
        "side_calls": sum(rec.get("kind") == "side" for rec in model_calls),
        "cut_work_calls": sum(d[0] for d in details),
        "prompt_ms": sum(d[2] for d in details),
        "predicted_ms": sum(d[3] for d in details),
        "timings_seen": sum(d[4] for d in details),
    }


def load_live_model(
    folder: Path,
    reference: dict,
    expected_tasks: set[str],
    seeds: list[int],
) -> dict[tuple[str, int], dict]:
    """Load and validate all arm A rows and request records for one model folder."""
    seed_set = set(seeds)
    loaded: dict[tuple[str, int], dict] = {}
    for row in read_jsonl(folder / "runs.jsonl", "live runs file"):
        check_settings(row, "A", reference)
        key = (row["task"], row["seed"])
        if key in loaded:
            raise InputError("duplicate task and seed in live runs file")
        req_path = Path(row["requests_file"])
        if req_path.is_absolute() or ".." in req_path.parts:
            raise InputError("invalid request file path in live runs file")
        records = read_jsonl(folder / req_path, "live request file")
        _check_live_row_consistency(row, records, expected_tasks, seed_set)
        timings = _extract_call_timings(records)
        loaded[key] = {
            "row": row,
            "delivered": delivered(row),
            "unverified": row["status"] != "ok" or row["grade"] == "unverified",
            # A client exit at a budget stop is a correct stop of the harness, not an unverified run.
            "exit_at_token_limit": row["status"] == "ok" and row["stop"] == "token_limit"
            and any(code != 0 for code in row.get("client_exits") or []),
            "stratum": row["stratum"],
            "session_script": row["messages"] > 1,
            "wall_s": float(row["wall_s"]),
            "gpu_s": float(row["gpu_s"]),
            "started_utc": row["started_utc"],
            **timings,
        }
    return loaded


def check_live_order(
    gemma_runs: dict[tuple[str, int], dict],
    qwen_runs: dict[tuple[str, int], dict],
    tasks: list[str],
    seeds: list[int],
    qwen_first_seeds: set[int],
) -> None:
    """Verify runs started in ascending seed, alternating first model per seed, and sorted task order."""
    planned: list[tuple[str, str, int]] = []
    for seed in sorted(seeds):
        model_order = ("qwen", "gemma") if seed in qwen_first_seeds else ("gemma", "qwen")
        for model in model_order:
            for task in sorted(tasks):
                planned.append((model, task, seed))
    actual_starts: list[tuple[str, tuple[str, str, int]]] = []
    for (task, seed), item in gemma_runs.items():
        actual_starts.append((item["started_utc"], ("gemma", task, seed)))
    for (task, seed), item in qwen_runs.items():
        actual_starts.append((item["started_utc"], ("qwen", task, seed)))
    if [key for _, key in sorted(actual_starts)] != planned:
        raise InputError("live runs did not start in the registered order")


def summarize_live_model(runs: dict[tuple[str, int], dict]) -> dict:
    """Aggregate delivery, stop classes, tokens and compute over all runs of one model."""
    items = list(runs.values())
    deliveries = sum(item["delivered"] for item in items)
    unverified = sum(item["unverified"] for item in items)
    exits_at_token_limit = sum(item["exit_at_token_limit"] for item in items)
    prompt_tokens = sum(item["prompt_tokens"] for item in items)
    cached_tokens = sum(item["cached_tokens"] for item in items)
    generated_tokens = sum(item["generated_tokens"] for item in items)
    calls = sum(item["calls"] for item in items)
    usage_calls = sum(item["usage_calls"] for item in items)
    side_calls = sum(item["side_calls"] for item in items)
    cut_work_calls = sum(item["cut_work_calls"] for item in items)
    wall_s = sum(item["wall_s"] for item in items)
    gpu_s = sum(item["gpu_s"] for item in items)
    prompt_ms = sum(item["prompt_ms"] for item in items)
    predicted_ms = sum(item["predicted_ms"] for item in items)
    timings_seen = sum(item["timings_seen"] for item in items)

    stops = defaultdict(int)
    for item in items:
        if not item["delivered"]:
            row = item["row"]
            if row["status"] != "ok":
                stops["infra_error"] += 1
            else:
                stops[row["stop"]] += 1

    by_group: dict[str, dict[str, int]] = {}
    for group in (*STRATA, "session_scripts"):
        subset = [
            it for it in items
            if (it["session_script"] if group == "session_scripts" else it["stratum"] == group)
        ]
        by_group[group] = {"runs": len(subset), "delivered": sum(it["delivered"] for it in subset)}

    starts = [item["started_utc"] for item in items if item.get("started_utc")]
    return {
        "runs": len(items),
        "delivered": deliveries,
        "delivery_rate": safe_ratio(deliveries, len(items)),
        "unverified": unverified,
        "exits_at_token_limit": exits_at_token_limit,
        "prompt_tokens": prompt_tokens,
        "cached_tokens": cached_tokens,
        "generated_tokens": generated_tokens,
        "calls": calls,
        "usage_calls": usage_calls,
        "mean_prompt_with_usage": safe_ratio(prompt_tokens, usage_calls),
        "side_calls": side_calls,
        "cut_work_calls": cut_work_calls,
        "wall_s": wall_s,
        "gpu_s": gpu_s,
        "gpu_s_per_1k": safe_ratio(gpu_s * 1000.0, generated_tokens),
        "deliveries_per_gpu_hour": safe_ratio(deliveries * 3600.0, gpu_s),
        "gen_tokens_per_delivery": safe_ratio(generated_tokens, deliveries),
        "gpu_s_per_delivery": safe_ratio(gpu_s, deliveries),
        "prompt_ms": prompt_ms if timings_seen else None,
        "predicted_ms": predicted_ms if timings_seen else None,
        "stops": dict(stops),
        "by_group": by_group,
        "first_utc": min(starts) if starts else None,
        "last_utc": max(starts) if starts else None,
    }


def _tally_paired_deliveries(
    gemma_runs: dict[tuple[str, int], dict],
    qwen_runs: dict[tuple[str, int], dict],
) -> tuple[dict[str, int], dict[str, tuple[float, float]], dict[str, tuple[float, float]]]:
    """Count paired delivery quadrants and per-task (delivered, runs) pairs."""
    both = gemma_only = qwen_only = neither = 0
    g_by_task: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    q_by_task: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for key in sorted(gemma_runs):
        task = key[0]
        g_ok, q_ok = gemma_runs[key]["delivered"], qwen_runs[key]["delivered"]
        g_by_task[task][0] += int(g_ok)
        g_by_task[task][1] += 1
        q_by_task[task][0] += int(q_ok)
        q_by_task[task][1] += 1
        both += int(g_ok and q_ok)
        gemma_only += int(g_ok and not q_ok)
        qwen_only += int(q_ok and not g_ok)
        neither += int(not g_ok and not q_ok)
    paired = {"both": both, "gemma_only": gemma_only, "qwen_only": qwen_only, "neither": neither}
    g_pairs = {t: (float(v[0]), float(v[1])) for t, v in g_by_task.items()}
    q_pairs = {t: (float(v[0]), float(v[1])) for t, v in q_by_task.items()}
    return paired, g_pairs, q_pairs


def evaluate_live(
    gemma_dir: Path,
    qwen_dir: Path,
    seeds: list[int],
    expected_tasks: list[str],
    suite_sha256: str = DEFAULT_SUITE_SHA256,
    client_image: str = DEFAULT_CLIENT_IMAGE,
    grader_image: str = DEFAULT_GRADER_IMAGE,
    qwen_first_seeds: set[int] | None = None,
    check_order: bool = True,
) -> dict:
    """Validate and compare matched bare-engine arm A live runs for Gemma and Qwen.

    The task list comes from outside the results, so a task missing from both folders gives No result.
    """
    reference = {
        "suite_sha256": suite_sha256,
        "model": "default",
        "context_tokens": 32768,
        "output_tokens": 4096,
        "budget": "generated_tokens",
        "client_image": {"ref": client_image, "id": client_image},
        "grader_image": {"ref": grader_image, "id": grader_image},
    }
    task_set = set(expected_tasks)
    gemma_runs = load_live_model(gemma_dir, reference, task_set, seeds)
    qwen_runs = load_live_model(qwen_dir, reference, task_set, seeds)

    if set(gemma_runs) != set(qwen_runs):
        raise InputError("mismatched (task, seed) pairs between Gemma and Qwen folders")
    tasks = sorted(task_set)
    expected_count = len(tasks) * len(seeds)
    complete = len(gemma_runs) == expected_count and expected_count > 0
    if complete and check_order:
        check_live_order(gemma_runs, qwen_runs, tasks, seeds, qwen_first_seeds or set())

    g_sum = summarize_live_model(gemma_runs)
    q_sum = summarize_live_model(qwen_runs)
    paired, g_pairs, q_pairs = _tally_paired_deliveries(gemma_runs, qwen_runs)

    if complete:
        diff, lower, upper = paired_ratio_bootstrap(g_pairs, q_pairs)
        verdict = interpret_interval(diff, lower, upper)
    else:
        diff, lower, upper = None, None, None
        verdict = INCOMPLETE_SET_VERDICT

    cost_rel = None
    if g_sum["gpu_s_per_1k"] and q_sum["gpu_s_per_1k"] is not None:
        cost_rel = (q_sum["gpu_s_per_1k"] - g_sum["gpu_s_per_1k"]) / g_sum["gpu_s_per_1k"]

    return {
        "driver_commit": reference.get("driver commit"),
        "expected_runs": expected_count,
        "complete": complete,
        "gemma": g_sum,
        "qwen": q_sum,
        "paired": paired,
        "primary": {"diff": diff, "lower": lower, "upper": upper, "verdict": verdict},
        "cost_rel_diff": cost_rel,
        "cost_flagged": cost_rel is not None and abs(cost_rel) > COST_FLAG_RATIO,
    }


def _format_live_compute(result: dict) -> list[str]:
    """Render Check 2 compute, timings and stop-type tables."""
    g, q = result["gemma"], result["qwen"]
    lines = [
        "",
        "### Bare-engine comparison: tokens, calls and compute (all runs including failures)",
        "",
        "Token columns hold reported usage only. Calls with no usage report are counted in Calls and in the times.",
        "",
        (
            "| Model | Calls | Calls with reported usage | Side calls | Cut work calls | Prompt tokens (reported) "
            "| Cached prompt tokens (reported) | Generated tokens (reported) | Wall s | GPU s | GPU s / 1k gen "
            "| Deliveries / GPU h | Gen tokens / delivery | GPU s / delivery |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, s in ((GEMMA_LABEL, g), (QWEN_LABEL, q)):
        lines.append(
            f"| {label} | {s['calls']} | {s['usage_calls']} | {s['side_calls']} | {s['cut_work_calls']} "
            f"| {s['prompt_tokens']} "
            f"| {s['cached_tokens']} | {s['generated_tokens']} | {s['wall_s']:.1f} | {s['gpu_s']:.1f} "
            f"| {format_number(s['gpu_s_per_1k'], 3)} | {format_number(s['deliveries_per_gpu_hour'], 3)} "
            f"| {format_number(s['gen_tokens_per_delivery'], 1)} | {format_number(s['gpu_s_per_delivery'], 1)} |"
        )
    lines.append(
        f"\nMean prompt tokens for each call with reported usage: Gemma {format_number(g['mean_prompt_with_usage'], 1)} "
        f"({g['usage_calls']} of {g['calls']} calls), Qwen {format_number(q['mean_prompt_with_usage'], 1)} "
        f"({q['usage_calls']} of {q['calls']} calls)."
    )
    lines += [
        "",
        "### Bare-engine comparison: timings and stop types",
        "",
        "| Model | Prompt ms | Generation ms | Cached share | Undelivered stops | First run (UTC) | Last run (UTC) |",
        "| --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for label, s in ((GEMMA_LABEL, g), (QWEN_LABEL, q)):
        c_pct = None if s["prompt_tokens"] == 0 else s["cached_tokens"] * 100.0 / s["prompt_tokens"]
        stop_text = ", ".join(f"{k}: {v}" for k, v in sorted(s["stops"].items())) or "none"
        lines.append(
            f"| {label} | {format_number(s['prompt_ms'], 1)} | {format_number(s['predicted_ms'], 1)} "
            f"| {format_number(c_pct, 1, '%')} | {stop_text} | {s['first_utc'] or 'n/a'} | {s['last_utc'] or 'n/a'} |"
        )
    if result["cost_rel_diff"] is not None:
        flag = "FLAG (> 5%)" if result["cost_flagged"] else "within 5%"
        lines.append(f"\nCost difference (GPU s / 1k generated, Qwen vs Gemma): {result['cost_rel_diff'] * 100:+.2f}% ({flag}).")
    return lines


def format_live_report(result: dict) -> str:
    """Render Check 2 bare-engine Gemma vs Qwen comparison as Markdown tables."""
    g, q = result["gemma"], result["qwen"]
    p = result["paired"]
    prim = result["primary"]
    diff_pp = None if prim["diff"] is None else prim["diff"] * 100
    low_pp = None if prim["lower"] is None else prim["lower"] * 100
    high_pp = None if prim["upper"] is None else prim["upper"] * 100
    lines = [
        f"Harness commit: `{result['driver_commit']}`",
        "",
        "### Bare-engine comparison: delivery",
        "",
        "| Model | Runs | Delivered | Delivery rate | Unverified | Short | Medium | Long | Session scripts |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, s in ((GEMMA_LABEL, g), (QWEN_LABEL, q)):
        rate_pct = None if s["delivery_rate"] is None else s["delivery_rate"] * 100
        grp = s["by_group"]
        lines.append(
            f"| {label} | {s['runs']} | {s['delivered']} | {format_number(rate_pct, 1, '%')} | {s['unverified']} "
            f"| {grp['short']['delivered']}/{grp['short']['runs']} "
            f"| {grp['medium']['delivered']}/{grp['medium']['runs']} "
            f"| {grp['long']['delivered']}/{grp['long']['runs']} "
            f"| {grp['session_scripts']['delivered']}/{grp['session_scripts']['runs']} |"
        )
    if result["complete"]:
        primary_line = (
            f"Primary comparison (Qwen minus Gemma delivery rate): {format_signed(diff_pp, 2, ' pp')} "
            f"(95% paired task bootstrap CI: [{format_signed(low_pp, 2, ' pp')}, {format_signed(high_pp, 2, ' pp')}]) "
            f"— **{prim['verdict']}**."
        )
    else:
        primary_line = (
            f"Primary comparison (Qwen minus Gemma delivery rate): **{prim['verdict']}** "
            f"({g['runs']} of {result['expected_runs']} expected pairs)."
        )
    lines += [
        "",
        "Unverified: runs with a status other than `ok` or the grade `unverified`. "
        f"Client exits at a token-limit stop (status `ok`, graded): Gemma {g['exits_at_token_limit']}, "
        f"Qwen {q['exits_at_token_limit']}.",
        "",
        f"Paired delivery across {g['runs']} pairs: both {p['both']}, Gemma only {p['gemma_only']}, "
        f"Qwen only {p['qwen_only']}, neither {p['neither']}.",
        primary_line,
    ]
    lines.extend(_format_live_compute(result))
    return "\n".join(lines)


def _sse_reply(
    finish: str,
    prompt_n: int | None,
    comp_n: int | None,
    reasoning: str = "",
    content: str = "",
    tool_name: str | None = None,
    tool_args: str = "",
    cache_n: int = 0,
    prompt_ms: float = 10.0,
    predicted_ms: float = 20.0,
) -> str:
    """Build a synthetic SSE stream reply matching llama-server output for self-check."""
    delta: dict = {}
    if reasoning:
        delta["reasoning_content"] = reasoning
    if content:
        delta["content"] = content
    if tool_name is not None:
        delta["tool_calls"] = [{"index": 0, "id": "c1", "type": "function",
                                "function": {"name": tool_name, "arguments": tool_args}}]
    chunks = [
        {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
         "timings": {"cache_n": cache_n, "prompt_n": prompt_n or 0, "prompt_ms": prompt_ms, "predicted_ms": predicted_ms}},
    ]
    if prompt_n is not None and comp_n is not None:
        chunks.append({
            "choices": [],
            "usage": {"prompt_tokens": prompt_n, "completion_tokens": comp_n, "total_tokens": prompt_n + comp_n,
                      "prompt_tokens_details": {"cached_tokens": cache_n}},
        })
    return "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"


def _self_check_precision() -> None:
    """Verify reasoning-cut rules, absent reasoning, missing usage, invalid calls and paired bootstrap."""
    tools = [{"type": "function", "function": {"name": "read", "parameters": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]
    manifest = [{"request": f"r{i}", "task": f"t{i}", "body": {"tools": tools}} for i in range(6)]
    count_fn = lambda text: len(text.split())

    ctrl_replies = {
        "r0": _sse_reply("tool_calls", 100, 20, reasoning="one two three four", tool_name="read", tool_args='{"path":"a"}'),
        "r1": _sse_reply("length", 100, 4096, reasoning="cut inside thought"),  # cut in reasoning -> 4096
        "r2": _sse_reply("length", 100, 50, reasoning="two words", content="partial text"),  # cut with text -> 2
        "r3": _sse_reply("tool_calls", 100, 10, reasoning="", tool_name="read", tool_args='{"path":"b"}'),  # absent reasoning
        "r4": _sse_reply("length", 100, 30, reasoning="r", tool_name="read", tool_args='{"pa'),  # cut + invalid call
        "r5": _sse_reply("tool_calls", 100, 15, reasoning="x y", tool_name="bogus", tool_args='{}'),  # unknown tool
    }
    prec_replies = dict(ctrl_replies)
    prec_replies["r1"] = _sse_reply("tool_calls", 100, 100, reasoning="short thought", tool_name="read", tool_args='{"path":"c"}')

    ctrl_rows = [{"arm": "newest-file", "request": f"r{i}", "seed": 1040, "status": 200,
                  "reply": ctrl_replies[f"r{i}"], "elapsed_s": 1.0, "started_utc": "2026-12-20T00:00:00Z"}
                 for i in range(6)]
    prec_rows = [{"arm": "precision-file", "request": f"r{i}", "seed": 1040, "status": 200,
                  "reply": prec_replies[f"r{i}"], "elapsed_s": 1.2, "started_utc": "2026-12-20T01:00:00Z"}
                 for i in range(6)]

    ctrl_tok = tokenize_replay_rows(manifest, ctrl_rows, "newest-file", [1040], count_fn)
    prec_tok = tokenize_replay_rows(manifest, prec_rows, "precision-file", [1040], count_fn)
    assert ctrl_tok[1]["cut_in_reasoning"] is True
    assert ctrl_tok[1]["reasoning_tokens"] == 4096
    assert ctrl_tok[2]["cut_in_reasoning"] is False
    assert ctrl_tok[2]["reasoning_tokens"] == 2
    assert ctrl_tok[3]["absent_reasoning"] is True
    assert ctrl_tok[3]["reasoning_tokens"] == 0

    res = evaluate_precision(manifest, ctrl_rows, prec_rows, ctrl_tok, prec_tok, [1040], verify_reference=False)
    assert res["complete"] is True
    assert res["control"]["forms"][INVALID_FORM] == 3  # r1 empty, r4 cut+invalid (counted once), r5 unknown
    assert res["control"]["forms"][CUT_CALL] == 1
    assert res["control"]["forms"][INVALID_CALL] == 1
    assert res["control"]["forms"][UNKNOWN_TOOL] == 1
    assert res["precision"]["summary"]["reasoning_share"] < res["control"]["summary"]["reasoning_share"]
    assert res["primary"]["diff"] < 0
    assert res["cost_flagged"] is True
    assert "Precision replay" in format_precision_report(res)

    # Reference verification must fail on disagreement.
    try:
        verify_stored_reference(res["control"]["forms"])
        raise AssertionError("expected InputError on reference mismatch")
    except InputError:
        pass

    # Missing usage must never be replaced with zero and yields No result.
    missing_usage = dict(prec_rows[0], reply=_sse_reply("stop", None, None, reasoning="a b", content="ok"))
    bad_rows = [missing_usage] + prec_rows[1:]
    bad_tok = tokenize_replay_rows(manifest, bad_rows, "precision-file", [1040], count_fn)
    assert bad_tok[0]["usage_valid"] is False
    assert bad_tok[0]["completion_tokens"] is None
    bad_res = evaluate_precision(manifest, ctrl_rows, bad_rows, ctrl_tok, bad_tok, [1040], verify_reference=False)
    assert bad_res["complete"] is False
    assert bad_res["precision"]["summary"]["usable_counts"] == 5
    assert "No result" in bad_res["primary"]["verdict"]

    # Duplicate keys must raise InputError.
    try:
        load_replay_arm(ctrl_rows + [ctrl_rows[0]], "newest-file", {f"r{i}": f"t{i}" for i in range(6)}, [1040])
        raise AssertionError("expected InputError on duplicate key")
    except InputError:
        pass


def _write_fake_live_dir(root: Path, rows_spec: list[tuple[str, int, bool, str, float, int]]) -> None:
    """Create a temporary arm A folder with valid runs.jsonl and requests/*.jsonl."""
    (root / "requests").mkdir(parents=True)
    with (root / "runs.jsonl").open("w", encoding="utf-8") as out:
        for task, seed, ok, started, gpu_s, gen_tok in rows_spec:
            run_id = f"{task}-A-s{seed}"
            req_rel = f"requests/{run_id}.jsonl"
            grade = "pass" if ok else "fail"
            state = "PASS" if ok else "FAIL"
            row = {
                "run": run_id, "arm": "A", "task": task, "seed": seed, "stratum": "short",
                "messages": 1, "messages_sent": 1, "status": "ok", "error": "", "stop": "client_ended",
                "check": grade, "grade": grade, "grader_state": state, "obligations": 0, "obligations_met": 0,
                "limit_calls": 36, "limit_tokens": 13_000, "calls": 1, "tokens": 100 + gen_tok,
                "prompt_tokens": 100, "generated_tokens": gen_tok, "wall_s": gpu_s + 1.0, "gpu_s": gpu_s,
                "started_utc": started, "requests_file": req_rel, "model": "default",
                "context_tokens": 32768, "output_tokens": 4096, "budget": "generated_tokens",
                "suite_sha256": DEFAULT_SUITE_SHA256,
                "client_image": {"ref": DEFAULT_CLIENT_IMAGE, "id": DEFAULT_CLIENT_IMAGE},
                "grader_image": {"ref": DEFAULT_GRADER_IMAGE, "id": DEFAULT_GRADER_IMAGE},
                "driver": {"commit": "abc1234", "dirty": False},
            }
            out.write(json.dumps(row) + "\n")
            rec = {
                "request": 1, "kind": "work", "call": 1, "status": 200, "elapsed_s": gpu_s,
                "prompt_tokens": 100, "completion_tokens": gen_tok, "total_tokens": 100 + gen_tok,
                "reply": _sse_reply("stop", 100, gen_tok, content="done"),
                "observed": {"outcome": "fail", "check": "fail", "grader_state": "FAIL", "output": ""},
                "grade": {"outcome": grade, "check": grade, "grader_state": state, "output": ""},
                "grader_state": state,
            }
            (root / req_rel).write_text(json.dumps(rec) + "\n", encoding="utf-8")


def _self_check_live() -> None:
    """Verify paired delivery bootstrap, zero deliveries, missing pairs and duplicate keys."""
    with tempfile.TemporaryDirectory(prefix="model-checks-self-") as tmp:
        base = Path(tmp)
        g_dir, q_dir = base / "gemma", base / "qwen"
        tasks = [f"t{i:02d}" for i in range(6)]
        # Seed 77: Gemma (all 6 tasks) then Qwen (all 6 tasks); Seed 78: Qwen then Gemma.
        g_spec = [
            ("t00", 77, True, "2026-12-20T10:00:00Z", 10.0, 500),
            ("t01", 77, True, "2026-12-20T10:01:00Z", 10.0, 500),
            ("t02", 77, True, "2026-12-20T10:02:00Z", 10.0, 500),
            ("t03", 77, True, "2026-12-20T10:03:00Z", 10.0, 500),
            ("t04", 77, True, "2026-12-20T10:04:00Z", 10.0, 500),
            ("t05", 77, False, "2026-12-20T10:05:00Z", 10.0, 500),
            ("t00", 78, True, "2026-12-20T11:10:00Z", 10.0, 500),
            ("t01", 78, True, "2026-12-20T11:11:00Z", 10.0, 500),
            ("t02", 78, True, "2026-12-20T11:12:00Z", 10.0, 500),
            ("t03", 78, True, "2026-12-20T11:13:00Z", 10.0, 500),
            ("t04", 78, True, "2026-12-20T11:14:00Z", 10.0, 500),
            ("t05", 78, False, "2026-12-20T11:15:00Z", 10.0, 500),
        ]
        q_spec = [
            ("t00", 77, False, "2026-12-20T10:10:00Z", 10.0, 500),
            ("t01", 77, False, "2026-12-20T10:11:00Z", 10.0, 500),
            ("t02", 77, False, "2026-12-20T10:12:00Z", 10.0, 500),
            ("t03", 77, False, "2026-12-20T10:13:00Z", 10.0, 500),
            ("t04", 77, False, "2026-12-20T10:14:00Z", 10.0, 500),
            ("t05", 77, False, "2026-12-20T10:15:00Z", 10.0, 500),
            ("t00", 78, False, "2026-12-20T11:00:00Z", 10.0, 500),
            ("t01", 78, False, "2026-12-20T11:01:00Z", 10.0, 500),
            ("t02", 78, False, "2026-12-20T11:02:00Z", 10.0, 500),
            ("t03", 78, False, "2026-12-20T11:03:00Z", 10.0, 500),
            ("t04", 78, False, "2026-12-20T11:04:00Z", 10.0, 500),
            ("t05", 78, False, "2026-12-20T11:05:00Z", 10.0, 500),
        ]
        _write_fake_live_dir(g_dir, g_spec)
        _write_fake_live_dir(q_dir, q_spec)

        res = evaluate_live(g_dir, q_dir, [77, 78], expected_tasks=tasks, qwen_first_seeds={78})
        assert res["complete"] is True
        assert res["gemma"]["delivered"] == 10
        assert res["qwen"]["delivered"] == 0
        assert res["qwen"]["gen_tokens_per_delivery"] is None
        assert res["qwen"]["gpu_s_per_delivery"] is None
        assert res["primary"]["upper"] < 0
        report = format_live_report(res)
        assert UNDEFINED_RATIO in report

        # Missing pair must raise InputError.
        q_short = base / "qwen-short"
        _write_fake_live_dir(q_short, q_spec[:-1])
        try:
            evaluate_live(g_dir, q_short, [77, 78], expected_tasks=tasks, qwen_first_seeds={78})
            raise AssertionError("expected InputError on mismatched pair")
        except InputError:
            pass

        # Equal rates -> no clear difference.
        g_eq, q_eq = base / "gemma-eq", base / "qwen-eq"
        _write_fake_live_dir(g_eq, g_spec)
        _write_fake_live_dir(q_eq, [(t, s, ok, ts.replace(":00:", ":01:").replace(":02:", ":03:"), g, n)
                                    for t, s, ok, ts, g, n in g_spec])
        eq_res = evaluate_live(g_eq, q_eq, [77, 78], expected_tasks=tasks, check_order=False)
        assert eq_res["primary"]["verdict"] == "no clear difference"


def _self_check_live_inputs() -> None:
    """Verify a task missing from both groups, a call without usage and the registered task list."""
    parser_help = build_parser().format_help()
    assert "--tasks-file FILE" in parser_help
    assert "[--tasks-file FILE]" not in parser_help
    with tempfile.TemporaryDirectory(prefix="model-checks-inputs-") as tmp:
        base = Path(tmp)
        tasks = ["t00", "t01"]
        spec = [
            ("t00", 77, True, "2026-12-20T10:00:00Z", 10.0, 500),
            ("t01", 77, False, "2026-12-20T10:01:00Z", 10.0, 500),
        ]

        # A task missing from both groups gives No result and keeps the available counts.
        g_gap, q_gap = base / "gemma-gap", base / "qwen-gap"
        _write_fake_live_dir(g_gap, spec[:1])
        _write_fake_live_dir(q_gap, spec[:1])
        gap_res = evaluate_live(g_gap, q_gap, [77], expected_tasks=tasks, check_order=False)
        assert gap_res["complete"] is False
        assert gap_res["primary"]["diff"] is None
        assert gap_res["primary"]["verdict"] == INCOMPLETE_SET_VERDICT
        assert (gap_res["gemma"]["runs"], gap_res["gemma"]["delivered"]) == (1, 1)
        gap_report = format_live_report(gap_res)
        assert gap_report.count(INCOMPLETE_SET_VERDICT) == 1
        assert UNDEFINED_RATIO not in gap_report
        assert "(1 of 2 expected pairs)" in gap_report
        assert f"| {GEMMA_LABEL} | 1 | 1 |" in gap_report
        assert f"| {QWEN_LABEL} | 1 | 1 |" in gap_report
        assert "Paired delivery across 1 pairs: both 1, Gemma only 0, Qwen only 0, neither 0." in gap_report

        # A refused call without usage stays in the calls, but not in the token totals.
        g_dir, q_dir = base / "gemma", base / "qwen"
        _write_fake_live_dir(g_dir, spec)
        _write_fake_live_dir(q_dir, spec)
        refused = {"request": 2, "kind": "work", "call": 2, "status": 400, "elapsed_s": 0.0,
                   "prompt_tokens": None, "completion_tokens": None, "reply": ""}
        with (g_dir / "requests" / "t00-A-s77.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps(refused) + "\n")
        res = evaluate_live(g_dir, q_dir, [77], expected_tasks=tasks, check_order=False)
        assert (res["gemma"]["calls"], res["gemma"]["usage_calls"]) == (3, 2)
        assert res["gemma"]["prompt_tokens"] == 200
        assert res["gemma"]["mean_prompt_with_usage"] == 100
        assert "2 of 3 calls" in format_live_report(res)

        # A complete set with missing primary bounds still reports a zero denominator.
        zero_res = dict(
            res,
            primary={
                "diff": None,
                "lower": None,
                "upper": None,
                "verdict": interpret_interval(None, None, None),
            },
        )
        assert UNDEFINED_RATIO in format_live_report(zero_res)

        # The registered command needs 24 distinct tasks and the seeds 77, 78 and 79.
        task_file = base / "tasks.txt"
        task_file.write_text("\n".join(f"t{i:02d}" for i in range(24)), encoding="utf-8")
        assert len(read_registered_tasks(task_file, [79, 78, 77])) == 24
        for bad_text, bad_seeds in ((" ".join(tasks * 12), [77, 78, 79]), (task_file.read_text(), [77, 78])):
            bad_file = base / "bad-tasks.txt"
            bad_file.write_text(bad_text, encoding="utf-8")
            try:
                read_registered_tasks(bad_file, bad_seeds)
                raise AssertionError("expected InputError on a task list or seeds that differ from the registration")
            except InputError:
                pass


def self_check() -> None:
    """Run all offline verification checks without a model server."""
    _self_check_precision()
    _self_check_live()
    _self_check_live_inputs()
    print("self-check passed")


def _cmd_tokenize(args: argparse.Namespace) -> int:
    manifest = read_jsonl(args.manifest, "manifest")
    raw_rows = read_jsonl(args.rows, "replay rows")
    engine = args.engine.rstrip("/")
    records = tokenize_replay_rows(manifest, raw_rows, args.arm, args.seeds, lambda text: token_count(engine, text))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(f"arm: {args.arm}, tokenized records: {len(records)}, SHA-256: {digest}")
    return 0


def _cmd_precision(args: argparse.Namespace) -> int:
    manifest = read_jsonl(args.manifest, "manifest")
    ctrl_raw = read_jsonl(args.control_rows, "control replay rows")
    prec_raw = read_jsonl(args.precision_rows, "precision replay rows")
    ctrl_tok = read_jsonl(args.control_tokens, "control token cache")
    prec_tok = read_jsonl(args.precision_tokens, "precision token cache")
    res = evaluate_precision(
        manifest, ctrl_raw, prec_raw, ctrl_tok, prec_tok, args.seeds,
        ctrl_arm=args.control_arm, prec_arm=args.precision_arm,
        verify_reference=not args.skip_reference_check,
    )
    print(format_precision_report(res))
    return 0


def read_registered_tasks(path: Path, seeds: list[int]) -> list[str]:
    """Read the independent task list; refuse a list or seed set that differs from the registration."""
    tasks = path.read_text(encoding="utf-8").split()
    if len(tasks) != LIVE_TASK_COUNT or len(set(tasks)) != LIVE_TASK_COUNT:
        raise InputError(f"the task list must name {LIVE_TASK_COUNT} distinct tasks")
    if sorted(seeds) != LIVE_SEEDS:
        raise InputError(f"the live seeds must be {LIVE_SEEDS}")
    return sorted(tasks)


def _cmd_live(args: argparse.Namespace) -> int:
    tasks = read_registered_tasks(args.tasks_file, args.seeds)
    res = evaluate_live(
        args.gemma, args.qwen, args.seeds, tasks,
        suite_sha256=args.suite_sha256,
        client_image=args.client_image,
        grader_image=args.grader_image,
        qwen_first_seeds=set(args.qwen_first_seeds),
        check_order=not args.no_order_check,
    )
    print(format_live_report(res))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    sub = parser.add_subparsers(dest="command")

    tok = sub.add_parser("tokenize-replay", help="tokenize replay reasoning text using a running engine")
    tok.add_argument("--manifest", type=Path, required=True)
    tok.add_argument("--rows", type=Path, required=True)
    tok.add_argument("--arm", required=True)
    tok.add_argument("--engine", required=True)
    tok.add_argument("--out", type=Path, required=True)
    tok.add_argument("--seeds", type=int, nargs="+", default=[1040, 1041])

    prec = sub.add_parser("precision", help="compute Check 1 precision replay tables from cached token counts")
    prec.add_argument("--manifest", type=Path, required=True)
    prec.add_argument("--control-rows", type=Path, required=True)
    prec.add_argument("--precision-rows", type=Path, required=True)
    prec.add_argument("--control-tokens", type=Path, required=True)
    prec.add_argument("--precision-tokens", type=Path, required=True)
    prec.add_argument("--seeds", type=int, nargs="+", default=[1040, 1041])
    prec.add_argument("--control-arm", default="newest-file")
    prec.add_argument("--precision-arm", default="precision-file")
    prec.add_argument("--skip-reference-check", action="store_true")

    live = sub.add_parser("live", help="compute Check 2 bare-engine Gemma vs Qwen comparison tables")
    live.add_argument("--gemma", type=Path, required=True)
    live.add_argument("--qwen", type=Path, required=True)
    live.add_argument("--seeds", type=int, nargs="+", required=True)
    live.add_argument("--tasks-file", type=Path, required=True)
    live.add_argument("--suite-sha256", default=DEFAULT_SUITE_SHA256)
    live.add_argument("--client-image", default=DEFAULT_CLIENT_IMAGE)
    live.add_argument("--grader-image", default=DEFAULT_GRADER_IMAGE)
    live.add_argument("--qwen-first-seeds", type=int, nargs="*", default=[78])
    live.add_argument("--no-order-check", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.self_check:
            self_check()
            return 0
        if args.command == "tokenize-replay":
            return _cmd_tokenize(args)
        if args.command == "precision":
            return _cmd_precision(args)
        if args.command == "live":
            return _cmd_live(args)
    except InputError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    build_parser().error("give a command or --self-check")
    return 2


if __name__ == "__main__":
    sys.exit(main())
