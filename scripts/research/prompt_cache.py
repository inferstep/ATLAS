"""Compare P0-6 work turns from a private evidence directory on a CPU."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
from statistics import median
from typing import NamedTuple


SETTINGS = ("2-stock", "1-stock", "2-full", "1-full")
# Prior name and edit-anchor recall from Part 3b, section 3b.7.
RECALL = {
    "rebuilt": (98.0, 36),
    "mixed2000": (97.8, 35),
    "mixed1000": (97.3, 35),
    "append75": (96.9, 34),
    "append60": (95.3, 34),
    "append50": (94.9, 30),
}
THRESHOLDS = (8192, 16384, 24576)


class Pair(NamedTuple):
    session: int
    prompt: int
    transcript: float
    form: float


def medians(pairs):
    return median(p.transcript for p in pairs), median(p.form for p in pairs)


def enough(pairs, min_sessions):
    return len(pairs) >= 3 and len({p.session for p in pairs}) >= min_sessions


def faster(pairs):
    baseline, form = medians(pairs)
    return form < baseline


def crossover(pairs, min_sessions):
    for lower in THRESHOLDS:
        above = [p for p in pairs if p.prompt >= lower]
        if not enough(above, min_sessions) or not faster(above):
            continue
        for start, stop in zip(THRESHOLDS, (*THRESHOLDS[1:], float("inf"))):
            band = [p for p in above if start <= p.prompt < stop]
            if enough(band, min_sessions) and not faster(band):
                break
        else:
            return lower
    return None


def compare(pairs, expected, repaired, min_sessions):
    result = {"matched": len(pairs), "expected": expected, "decision": "unresolved"}
    if pairs:
        baseline, form = medians(pairs)
        result.update(transcript_s=baseline, form_s=form, difference_s=form - baseline)
    if len(pairs) != expected or not pairs:
        return result
    if form <= baseline:
        result["decision"] = "pass"
    elif not repaired:
        result["decision"] = "repair"
    else:
        threshold = crossover(pairs, min_sessions)
        result["decision"] = "omit in measured range" if threshold is None else "use above threshold"
        result["threshold_tokens"] = threshold
    return result


def valid(row, slot, kind, size, target):
    if not row or not row.get("valid") or row.get("http") != 200 or row["kind"] != kind:
        return False
    if row["slot"] != slot or row["asked_slot"] != slot or row["recorded_prompt"] != size:
        return False
    if row["generated"] != target or row["target"] != target or row["prompt"] != row["reused"] + row["evaluated"]:
        return False
    if row["label"] == "A" and row["prompt"] != size:
        return False
    return all(math.isfinite(row[k]) and row[k] >= 0 for k in
               ("total_s", "prep_s", "engine_wall_s", "prompt_ms", "generation_ms", "reused", "evaluated"))


def session_rows(folder, setting, suite, index, form, phase):
    marker = folder / "finished" / f"{setting}-{suite}-{index}-{form}-{phase}"
    if not marker.is_file():
        return {}
    log = folder / "logs" / Path(marker.read_text().strip()).name / "rows.jsonl"
    rows = {}
    for row in map(json.loads, log.read_text().splitlines()):
        if (row.get("suite"), row.get("index"), row.get("label"), row.get("phase")) != (suite, index, form, phase):
            continue
        number = row["number"]
        if row["setting"] != setting or number in rows:
            raise ValueError(f"Inconsistent measurement in {log.name}")
        rows[number] = row
    return rows


def complete_session(rows, entry, slots):
    if len(rows) != len(entry["requests"]):
        return False
    return all(valid(rows.get(number), int(slots == 2 and kind == "side"), kind, size, target)
               for number, kind, size, target in entry["requests"])


def matched(folder, sample, setting, suite, form, phase):
    pairs = []
    expected = 0
    metrics = {"form": [], "transcript": []}
    for entry in sample:
        index = entry["index"]
        work = [r for r in entry["requests"] if r[1] == "work"]
        expected += len(work)
        base = session_rows(folder, setting, suite, index, "A", phase)
        other = session_rows(folder, setting, suite, index, form, phase)
        slots = int(setting[0])
        if not all(complete_session(rows, entry, slots) for rows in (base, other)):
            continue
        for number, _, size, _ in work:
            pairs.append(Pair(index, size, base[number]["total_s"], other[number]["total_s"]))
            metrics["form"].append(other[number])
            metrics["transcript"].append(base[number])
    return pairs, expected, metrics


def comparison(folder, sample, setting, suite, form, phase):
    pairs, expected, metrics = matched(folder, sample, setting, suite, form, phase)
    result = compare(pairs, expected, phase != "first", 1 if suite == "layout" else 2)
    if pairs:
        result["observed_prompt_range"] = [min(p.prompt for p in pairs), max(p.prompt for p in pairs)]
        fields = ("prep_s", "engine_wall_s", "prompt_ms", "generation_ms", "reused", "generated", "prompt")
        for arm, rows in metrics.items():
            result[arm] = {key: median(r[key] for r in rows) for key in fields}
    return result


def rounds(folder, sample, setting, suite, form):
    row = dict(suite=suite, setting=setting, form=form)
    first = comparison(folder, sample, setting, suite, form, "first")
    yield dict(row, phase="first", **first)
    if first["decision"] == "repair":
        second = comparison(folder, sample, setting, suite, form, "repair-" + form)
        yield dict(row, phase="repair", **second)


def tables(folder):
    sample = json.loads((folder / "inputs/sample.json").read_text())
    comparisons = []
    passing = []
    for suite, settings, entries, forms in (
        ("layout", SETTINGS[:1], sample[4:5], RECALL), ("main", SETTINGS, sample, ("B", "C"))
    ):
        for setting in settings:
            for form in forms:
                comparisons.extend(rounds(folder, entries, setting, suite, form))
                result = comparisons[-1]
                if suite == "layout" and result["decision"] == "pass":
                    passing.append((RECALL[form], -result["form_s"], form))
    return {"comparisons": comparisons, "highest_recall_passing_layout": max(passing)[2] if passing else None,
            "attempts": [attempt(log) for log in sorted((folder / "logs").iterdir()) if log.is_dir()]}


def read_rows(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def control_row(row):
    fields = ("label", "valid", "http", "asked_slot", "slot", "prompt", "evaluated", "reused", "target",
              "generated", "prompt_tps", "prep_s", "prompt_ms", "generation_ms", "ttft_s", "total_s")
    result = {key: row.get(key) for key in fields}
    if row["label"] == "self-check-insert":
        result["log_probability"] = [token.get("logprob") for token in row.get("probabilities", [])]
    return result


def memory_free(path):
    with path.open() as stream:
        return [int(row[-1]) for row in csv.reader(stream)]


def attempt(log):
    rows = read_rows(log / "rows.jsonl")
    counts = Counter((row["suite"], row["valid"]) for row in rows)
    exit_file = log / "exit"
    return {
        "run": log.name,
        "exit": int(exit_file.read_text()) if exit_file.exists() else None,
        "counts": [{"suite": suite, "valid": valid_row, "count": count}
                   for (suite, valid_row), count in sorted(counts.items())],
        "controls": [control_row(row) for row in rows if row["suite"] in ("probe", "fixture")],
        "prefix": read_rows(log / "prefix.jsonl"),
        "free_MiB": {p.stem: memory_free(p) for p in sorted(log.glob("memory-*.csv"))},
        "model_load": {p.stem: p.read_text().strip() for p in sorted(log.glob("*.result"))},
    }


def layout_turns(folder):
    """Print individual layout observations only in the reviewer's private checkout."""
    for log in sorted((folder / "logs").glob("*/rows.jsonl")):
        for row in read_rows(log):
            if row["suite"] == "layout" and row["kind"] == "work":
                print(json.dumps(dict(control_row(row), phase=row["phase"], number=row["number"], run=log.parent.name)))


def self_check():
    tie = Pair(0, 5100, 1.0, 1.0)
    assert compare([tie], 1, False, 2)["decision"] == "pass"
    assert compare([tie], 2, False, 2)["decision"] == "unresolved"
    slow = [Pair(0, 6000, 1, 2)] * 5
    assert compare(slow, 5, False, 2)["decision"] == "repair"
    assert compare(slow, 5, True, 2)["decision"] == "omit in measured range"
    crossing = slow + [Pair(index, 9000, 1, 0.5) for index in (0, 0, 1)]
    assert compare(crossing, 8, True, 2)["threshold_tokens"] == 8192
    assert crossover(crossing[:-1], 2) is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--layout-turns", action="store_true", help="print private per-turn layout results")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.folder and args.layout_turns:
        layout_turns(args.folder)
    elif args.folder:
        print(json.dumps(tables(args.folder), indent=2, allow_nan=False))
    else:
        parser.error("give the private evidence directory or --self-check")


if __name__ == "__main__":
    main()
