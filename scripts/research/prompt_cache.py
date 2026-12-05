"""Compare P0-6 work turns from a private evidence directory on a CPU."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory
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


def paired_summary(pairs):
    result = {"matched": len(pairs), "sessions": len({p.session for p in pairs})}
    if pairs:
        baseline, form = medians(pairs)
        result.update(transcript_s=baseline, form_s=form, difference_s=form - baseline)
    return result


def compare(pairs, expected, repaired, min_sessions):
    result = dict(paired_summary(pairs), expected=expected, decision="unresolved")
    if len(pairs) != expected or not pairs:
        return result
    if result["difference_s"] <= 0:
        result["decision"] = "pass"
    elif not repaired:
        result["decision"] = "repair"
    else:
        threshold = crossover(pairs, min_sessions)
        result["decision"] = "omit in measured range" if threshold is None else "use above threshold"
        result["threshold_tokens"] = threshold
        result["threshold_results"] = [
            dict(paired_summary([p for p in pairs if p.prompt >= lower]), at_least_tokens=lower)
            for lower in THRESHOLDS
        ]
    return result


def valid(row, slot, kind, size, target):
    if not row or not row.get("valid") or row.get("http") != 200 or row.get("kind") != kind:
        return False
    if (row.get("slot"), row.get("asked_slot"), row.get("recorded_prompt")) != (slot, slot, size):
        return False
    fields = ("prompt", "generated", "reused", "evaluated", "total_s", "prep_s", "engine_wall_s",
              "prompt_ms", "generation_ms")
    if not all(isinstance(row.get(k), (float, int)) and math.isfinite(row[k]) and row[k] >= 0 for k in fields):
        return False
    if row["generated"] != target or row.get("target") != target or row["prompt"] != row["reused"] + row["evaluated"]:
        return False
    return row["label"] != "A" or row["prompt"] == size


def setting_matches(log, setting):
    """Check the launched flags against the engine's live slot and build records."""
    engine = log / ("gf553-" + log.name.lower())
    try:
        flags, image = engine.with_suffix(".flags").read_text().strip().rsplit(" ", 1)
        args = json.loads(flags)
        props = json.loads(engine.with_suffix(".props").read_text())
        slots = json.loads(engine.with_suffix(".slots").read_text())
    except (FileNotFoundError, ValueError):
        return False
    count, attention = setting.split("-")
    if ("--swa-full" in args) != (attention == "full"):
        return False
    launch = dict(zip(args, args[1:]))
    return (image == "sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb"
            and props.get("build_info") == "b12921-08dc1cea9" and props.get("total_slots") == int(count)
            and launch.get("--parallel") == count and launch.get("-c") == str(32768 * int(count))
            and [(s.get("id"), s.get("n_ctx")) for s in slots] == [(i, 32768) for i in range(int(count))])


def session_rows(folder, setting, suite, index, form, phase):
    marker = folder / "finished" / f"{setting}-{suite}-{index}-{form}-{phase}"
    if not marker.is_file():
        return {}
    run = folder / "logs" / Path(marker.read_text().strip()).name
    if not setting_matches(run, setting):
        return {}
    log = run / "rows.jsonl"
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


def exclusion_reason(base, form, size, target):
    for row in (base, form):
        if row and row.get("error") == "prototype refused the whole prompt cap" and row.get("http") is None:
            return "prototype_cap"
    if base is None or form is None:
        return "missing_verified_record"
    if not all(valid(row, 0, "work", size, target) for row in (base, form)):
        return "invalid_measurement"
    return "incomplete_session"


def matched(folder, sample, setting, suite, form, phase):
    pairs = []
    expected = 0
    exclusions = Counter()
    metrics = {"form": [], "transcript": []}
    for entry in sample:
        index = entry["index"]
        work = [r for r in entry["requests"] if r[1] == "work"]
        expected += len(work)
        base = session_rows(folder, setting, suite, index, "A", phase)
        other = session_rows(folder, setting, suite, index, form, phase)
        slots = int(setting[0])
        if not all(complete_session(rows, entry, slots) for rows in (base, other)):
            for number, _, size, target in work:
                exclusions[exclusion_reason(base.get(number), other.get(number), size, target)] += 1
            continue
        for number, _, size, _ in work:
            pairs.append(Pair(index, size, base[number]["total_s"], other[number]["total_s"]))
            metrics["form"].append(other[number])
            metrics["transcript"].append(base[number])
    return pairs, expected, metrics, exclusions


def comparison(folder, sample, setting, suite, form, phase):
    pairs, expected, metrics, exclusions = matched(folder, sample, setting, suite, form, phase)
    result = compare(pairs, expected, phase != "first", 1 if suite == "layout" else 2)
    result["excluded_work_pairs"] = dict(exclusions)
    if pairs:
        result["observed_prompt_range"] = [min(p.prompt for p in pairs), max(p.prompt for p in pairs)]
        fields = ("prep_s", "engine_wall_s", "prompt_ms", "generation_ms", "reused", "generated", "prompt")
        result["median_counters"] = {arm: {key: median(r[key] for r in rows) for key in fields}
                                     for arm, rows in metrics.items()}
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
            "attempts": [attempt(log) for log in sorted((folder / "logs").iterdir()) if log.is_dir()],
            "bookings": [booking(path) for path in sorted(folder.glob("booking-*")) if path.is_dir()]}


def booking(folder):
    identifier = folder / "booking-id"
    end_file = folder / "end"
    start = int((folder / "start").read_text())
    end = int(end_file.read_text()) if end_file.exists() else None
    return {"id": identifier.read_text().strip() if identifier.exists() else None, "start": start,
            "end": end, "elapsed_hours": (end - start) / 3600 if end is not None else None}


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


def failed_engine(log):
    engine = log / ("gf553-" + log.name.lower())
    state = engine.with_suffix(".state")
    output = engine.with_suffix(".log")
    code = json.loads(state.read_text()).get("ExitCode") if state.is_file() else None
    failure = {"engine_exit": code, "cause": "unclassified"}
    if not code or not output.is_file():
        return failure
    message = output.read_text(errors="replace")
    allocation = re.search(r"allocating (\d+(?:\.\d+)?) MiB on device 0: cudaMalloc failed: out of memory", message)
    if allocation and "failed to allocate buffer for kv cache" in message:
        failure.update(cause="insufficient GPU cache memory", requested_MiB=float(allocation[1]))
    return failure


def attempt(log):
    rows = read_rows(log / "rows.jsonl")
    counts = Counter((row["suite"], row["valid"]) for row in rows)
    exit_file = log / "exit"
    status = int(exit_file.read_text()) if exit_file.exists() else None
    return {
        "run": log.name,
        "exit": status,
        "failure": failed_engine(log) if status else None,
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
    result = compare(crossing, 8, True, 2)
    assert result["threshold_tokens"] == 8192
    first, second, third = result["threshold_results"]
    assert (first["matched"], first["sessions"], first["difference_s"]) == (3, 2, -0.5)
    assert second == {"matched": 0, "sessions": 0, "at_least_tokens": 16384}
    assert third == {"matched": 0, "sessions": 0, "at_least_tokens": 24576}
    assert crossover(crossing[:-1], 2) is None
    row = dict(label="A", kind="work", valid=True, http=200, slot=0, asked_slot=0, recorded_prompt=8,
               target=1, generated=1, prompt=8, reused=6, evaluated=2, total_s=1, prep_s=0.2,
               engine_wall_s=0.8, prompt_ms=100, generation_ms=700)
    assert valid(row, 0, "work", 8, 1)
    assert not valid(row, 1, "work", 8, 1)
    assert exclusion_reason(row, row, 8, 1) == "incomplete_session"
    assert exclusion_reason(row, None, 8, 1) == "missing_verified_record"
    assert exclusion_reason(row, {"error": "prototype refused the whole prompt cap"}, 8, 1) == "prototype_cap"
    del row["prompt_ms"]
    assert not valid(row, 0, "work", 8, 1)
    assert exclusion_reason(row, row, 8, 1) == "invalid_measurement"
    with TemporaryDirectory() as directory:
        log = Path(directory)
        engine = log / ("gf553-" + log.name.lower())
        engine.with_suffix(".state").write_text('{"ExitCode": 1}')
        engine.with_suffix(".log").write_text("allocating 64.00 MiB on device 0: cudaMalloc failed: out of memory")
        assert failed_engine(log)["cause"] == "unclassified"
        with engine.with_suffix(".log").open("a") as output:
            output.write("\nfailed to allocate buffer for kv cache")
        assert failed_engine(log) == {"engine_exit": 1, "cause": "insufficient GPU cache memory", "requested_MiB": 64}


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
