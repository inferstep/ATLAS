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
FLAGS_SUFFIX = ".flags"
PROPS_SUFFIX = ".props"
SLOTS_SUFFIX = ".slots"
ROWS_FILE = "rows.jsonl"
SAMPLE_FILE = "inputs/sample.json"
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
# The registered tolerance: a reuse this many tokens below the shared prefix still counts as full reuse.
REUSE_TOLERANCE = 16
ENGINE_LOG_LINES = {
    "checkpoints_created": "created context checkpoint",
    "checkpoints_restored": "restored context checkpoint",
    "forced_full_evaluations": "forcing full prompt re-processing",
}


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


def setting_matches(log, setting, checkpoints):
    """Check the launched flags against the engine's live slot and build records."""
    engine = log / ("gf553-" + log.name.lower())
    try:
        flags, image = engine.with_suffix(FLAGS_SUFFIX).read_text().strip().rsplit(" ", 1)
        args = json.loads(flags)
        props = json.loads(engine.with_suffix(PROPS_SUFFIX).read_text())
        slots = json.loads(engine.with_suffix(SLOTS_SUFFIX).read_text())
    except (FileNotFoundError, ValueError):
        return False
    count, attention = setting.split("-")
    if ("--swa-full" in args) != (attention == "full"):
        return False
    launch = dict(zip(args, args[1:]))
    if launch.get("--ctx-checkpoints") != checkpoints:
        return False
    return (image == "sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb"
            and props.get("build_info") == "b12921-08dc1cea9" and props.get("total_slots") == int(count)
            and launch.get("--parallel") == count and launch.get("-c") == str(32768 * int(count))
            and [(s.get("id"), s.get("n_ctx")) for s in slots] == [(i, 32768) for i in range(int(count))])


def launched_checkpoints(log):
    """Give the --ctx-checkpoints value in the recorded launch flags of one run, or None."""
    try:
        flags = (log / ("gf553-" + log.name.lower())).with_suffix(FLAGS_SUFFIX).read_text().strip().rsplit(" ", 1)[0]
        args = json.loads(flags)
    except (FileNotFoundError, ValueError):
        return None
    return dict(zip(args, args[1:])).get("--ctx-checkpoints")


def session_rows(folder, setting, suite, index, form, phase, checkpoints):
    marker = folder / "finished" / f"{setting}-{suite}-{index}-{form}-{phase}"
    if not marker.is_file():
        return {}
    run = folder / "logs" / Path(marker.read_text().strip()).name
    if not setting_matches(run, setting, checkpoints):
        return {}
    log = run / ROWS_FILE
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


def matched(folder, sample, setting, suite, form, phase, checkpoints):
    pairs = []
    expected = 0
    exclusions = Counter()
    metrics = {"form": [], "transcript": []}
    for entry in sample:
        index = entry["index"]
        work = [r for r in entry["requests"] if r[1] == "work"]
        expected += len(work)
        base = session_rows(folder, setting, suite, index, "A", phase, checkpoints)
        other = session_rows(folder, setting, suite, index, form, phase, checkpoints)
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


def comparison(folder, sample, setting, suite, form, phase, checkpoints):
    pairs, expected, metrics, exclusions = matched(folder, sample, setting, suite, form, phase, checkpoints)
    result = compare(pairs, expected, phase != "first", 1 if suite == "layout" else 2)
    result["excluded_work_pairs"] = dict(exclusions)
    if pairs:
        result["observed_prompt_range"] = [min(p.prompt for p in pairs), max(p.prompt for p in pairs)]
        fields = ("prep_s", "engine_wall_s", "prompt_ms", "generation_ms", "reused", "generated", "prompt")
        result["median_counters"] = {arm: {key: median(r[key] for r in rows) for key in fields}
                                     for arm, rows in metrics.items()}
    return result


def rounds(folder, sample, setting, suite, form, checkpoints):
    row = {"suite": suite, "setting": setting, "form": form}
    first = comparison(folder, sample, setting, suite, form, "first", checkpoints)
    yield dict(row, phase="first", **first)
    if first["decision"] == "repair":
        second = comparison(folder, sample, setting, suite, form, "repair-" + form, checkpoints)
        yield dict(row, phase="repair", **second)


def tables(folder, checkpoints):
    sample = json.loads((folder / SAMPLE_FILE).read_text())
    comparisons = []
    passing = []
    for suite, settings, entries, forms in (
        ("layout", SETTINGS[:1], sample[4:5], RECALL), ("main", SETTINGS, sample, ("B", "C"))
    ):
        for setting in settings:
            for form in forms:
                comparisons.extend(rounds(folder, entries, setting, suite, form, checkpoints))
                result = comparisons[-1]
                if suite == "layout" and result["decision"] == "pass":
                    passing.append((RECALL[form], -result["form_s"], form))
    return {"comparisons": comparisons, "highest_recall_passing_layout": max(passing)[2] if passing else None,
            "attempts": [attempt(log, checkpoints) for log in sorted((folder / "logs").iterdir()) if log.is_dir()],
            "bookings": [booking(path) for path in sorted(folder.glob("booking-*")) if path.is_dir()]}


def part_of_sample(folder, checkpoints, sessions):
    """Compare the forms of the two-slot main replay on the given sessions only.

    The registered rule needs the whole sample, so the result has no decision."""
    sample = [entry for entry in json.loads((folder / SAMPLE_FILE).read_text()) if entry["index"] in sessions]
    results = []
    for form in ("B", "C"):
        result = comparison(folder, sample, "2-stock", "main", form, "first", checkpoints)
        del result["decision"]
        results.append(dict(form=form, sessions_given=sessions, **result))
    return results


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
    recorded = json.loads(state.read_text()) if state.is_file() else {}
    code = recorded.get("ExitCode")
    failure = {"engine_exit": code, "cause": "unclassified"}
    if recorded.get("OOMKilled"):
        failure["cause"] = "host memory: the kernel killed the engine at the memory limit of its container"
        return failure
    if not code or not output.is_file():
        return failure
    message = output.read_text(errors="replace")
    allocation = re.search(r"allocating (\d+(?:\.\d+)?) MiB on device 0: cudaMalloc failed: out of memory", message)
    if allocation and "failed to allocate buffer for kv cache" in message:
        failure.update(cause="insufficient GPU cache memory", requested_MiB=float(allocation[1]))
    return failure


def attempt(log, checkpoints):
    """Summarize one engine launch. A launch with another checkpoint value stays visible without its measurements."""
    exit_file = log / "exit"
    status = int(exit_file.read_text()) if exit_file.exists() else None
    launched = launched_checkpoints(log)
    if launched != checkpoints:
        # Return before the rows are read: a stopped run can end with a partial record.
        return {"run": log.name, "exit": status, "failure": failed_engine(log) if status else None,
                "rejected": f"the launch flags have --ctx-checkpoints {launched}, not {checkpoints}"}
    rows = read_rows(log / ROWS_FILE)
    counts = Counter((row["suite"], row["valid"]) for row in rows)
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


def lost_reuse(rows, entry, shared):
    """Count the work turns of one session and form that lost cache reuse, and split the lost tokens by cause.

    `shared` gives, for each request number, the CPU-rendered token count of the prompt, of the
    request before it on the slot, and of the start that the two have in common.
    A work turn without a valid measurement on slot 0 adds to its exclusion count only.
    The shared start is known only when the work request before it is verified on slot 0, and each side
    request between the two is verified on slot 1. If it is not, the turn is reached and adds to `unverified_predecessor`, but not to the counts that need the shared start."""
    count = Counter(reached=0, zero_reuse=0, below_shared=0, engine_lost_tokens=0, form_lost_tokens=0,
                    prototype_cap=0, missing_verified_record=0, invalid_measurement=0, unverified_predecessor=0)
    predecessor_verified = True  # The first work turn has no predecessor: its shared start is zero.
    for number, kind, size, target in entry["requests"]:
        row = rows.get(number)
        if kind != "work":
            # The render skips side requests. One that is not verified on slot 1 can have changed slot 0.
            predecessor_verified = predecessor_verified and valid(row, 1, kind, size, target)
            continue
        if not valid(row, 0, "work", size, target):
            reason = exclusion_reason(row, row, size, target)
            count[reason] += 1
            # A refused request sends nothing, so slot 0 keeps the request before it. The render skips it also.
            if reason != "prototype_cap":
                predecessor_verified = False
            continue
        rendered = shared[number]
        if rendered["prompt"] != row["prompt"]:
            raise ValueError(f"The rendered prompt of request {number} does not match its timed row")
        count["reached"] += 1
        count["zero_reuse"] += row["reused"] == 0
        if not predecessor_verified:
            count["unverified_predecessor"] += 1
            predecessor_verified = True
            continue
        count["below_shared"] += row["reused"] < rendered["shared"] - REUSE_TOLERANCE
        count["engine_lost_tokens"] += max(0, rendered["shared"] - row["reused"])
        count["form_lost_tokens"] += (rendered["previous"] or 0) - rendered["shared"]
    return count


def engine_log(run):
    """Count the engine's own checkpoint lines in one run, and read the memory that the launcher saved."""
    text = (run / ("gf553-" + run.name.lower())).with_suffix(".log").read_text(errors="replace")
    sizes = [float(size) for size in re.findall(r"created context checkpoint .* size = ([\d.]+) MiB", text)]
    result = {"run": run.name, **{name: text.count(line) for name, line in ENGINE_LOG_LINES.items()}}
    if sizes:
        result["checkpoint_MiB"] = {"smallest": min(sizes), "median": median(sizes), "largest": max(sizes)}
    result["host_kB"] = {p.stem: {line.split()[0].rstrip(":"): int(line.split()[1])
                                  for line in p.read_text().splitlines()} for p in sorted(run.glob("host-*.txt"))}
    return result


def reuse_tables(folder, shared_file, checkpoints, sessions):
    """Compare the reused tokens of the two-slot main replay with the shared prefix of each request.

    `sessions` limits the counts to those session indexes; an empty list keeps all sessions."""
    sample = [entry for entry in json.loads((folder / SAMPLE_FILE).read_text())
              if not sessions or entry["index"] in sessions]
    shared = {}
    for row in read_rows(shared_file):
        if not row["repair"] and not row.get("refused"):
            shared.setdefault((row["index"], row["form"]), {})[row["number"]] = row
    forms = []
    for form in "ABC":
        count = Counter()
        for entry in sample:
            rows = session_rows(folder, "2-stock", "main", entry["index"], form, "first", checkpoints)
            count.update(lost_reuse(rows, entry, shared.get((entry["index"], form), {})))
        forms.append({"form": form, **count})
    runs = {(folder / "logs" / Path(marker.read_text().strip()).name)
            for marker in (folder / "finished").glob("2-stock-main-*-first")}
    # The engine log totals cover each whole run: a session filter does not limit them.
    return {"ctx_checkpoints": checkpoints, "tolerance_tokens": REUSE_TOLERANCE, "forms": forms,
            "sessions": sessions or "all",
            "engine_logs_of_whole_runs": [engine_log(run) for run in sorted(runs)
                                          if setting_matches(run, "2-stock", checkpoints)]}


def layout_turns(folder, checkpoints):
    """Give individual layout observations, for the reviewer's private checkout only."""
    for log in sorted((folder / "logs").glob(f"*/{ROWS_FILE}")):
        if launched_checkpoints(log.parent) != checkpoints:
            continue
        for row in read_rows(log):
            if row["suite"] == "layout" and row["kind"] == "work":
                yield dict(control_row(row), phase=row["phase"], number=row["number"], run=log.parent.name)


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
    row = {"label": "A", "kind": "work", "valid": True, "http": 200, "slot": 0, "asked_slot": 0, "recorded_prompt": 8,
           "target": 1, "generated": 1, "prompt": 8, "reused": 6, "evaluated": 2, "total_s": 1, "prep_s": 0.2,
           "engine_wall_s": 0.8, "prompt_ms": 100, "generation_ms": 700}
    assert valid(row, 0, "work", 8, 1)
    assert not valid(row, 1, "work", 8, 1)
    assert exclusion_reason(row, row, 8, 1) == "incomplete_session"
    assert exclusion_reason(row, None, 8, 1) == "missing_verified_record"
    assert exclusion_reason(row, {"error": "prototype refused the whole prompt cap"}, 8, 1) == "prototype_cap"
    del row["prompt_ms"]
    assert not valid(row, 0, "work", 8, 1)
    assert exclusion_reason(row, row, 8, 1) == "invalid_measurement"
    self_check_lost_reuse()
    with TemporaryDirectory() as directory:
        log = Path(directory)
        engine = log / ("gf553-" + log.name.lower())
        engine.with_suffix(".state").write_text('{"ExitCode": 1}')
        engine.with_suffix(".log").write_text("allocating 64.00 MiB on device 0: cudaMalloc failed: out of memory")
        assert failed_engine(log)["cause"] == "unclassified"
        with engine.with_suffix(".log").open("a") as output:
            output.write("\nfailed to allocate buffer for kv cache")
        assert failed_engine(log) == {"engine_exit": 1, "cause": "insufficient GPU cache memory", "requested_MiB": 64}
        flags = ["--parallel", "2", "-c", "65536", "--ctx-checkpoints", "32"]
        engine.with_suffix(FLAGS_SUFFIX).write_text(
            json.dumps(flags) + " sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb")
        engine.with_suffix(PROPS_SUFFIX).write_text('{"build_info": "b12921-08dc1cea9", "total_slots": 2}')
        engine.with_suffix(SLOTS_SUFFIX).write_text('[{"id": 0, "n_ctx": 32768}, {"id": 1, "n_ctx": 32768}]')
        assert setting_matches(log, "2-stock", "32")
        assert not setting_matches(log, "2-stock", "0")
        marker = log / "finished" / "2-stock-main-0-A-first"
        marker.parent.mkdir()
        marker.write_text(str(log / "logs" / "run") + "\n")
        run = log / "logs" / "run"
        run.mkdir(parents=True)
        for suffix in (FLAGS_SUFFIX, PROPS_SUFFIX, SLOTS_SUFFIX):
            (run / "gf553-run").with_suffix(suffix).write_text(engine.with_suffix(suffix).read_text())
        timed = dict(row, prompt_ms=100, suite="main", index=0, phase="first", number=1, setting="2-stock")
        layout = dict(timed, suite="layout")
        probe = dict(timed, suite="probe")
        (run / ROWS_FILE).write_text("".join(json.dumps(r) + "\n" for r in (timed, layout, probe)))
        (run / "gf553-run.log").write_text("created context checkpoint 1 of 32 (size = 320.013 MiB)")
        (run / "gf553-run.state").write_text('{"ExitCode": 137, "OOMKilled": true}')
        (run / "exit").write_text("1")
        entry = {"index": 0, "requests": [[1, "work", 8, 1]]}
        (log / "inputs").mkdir()
        (log / "inputs" / "sample.json").write_text(json.dumps([entry]))
        shared = log / "shared.jsonl"
        shared.write_text(json.dumps({"index": 0, "form": "A", "repair": False, "number": 1, "prompt": 8, "previous": None, "shared": 0}))

        assert comparison(log, [entry], "2-stock", "main", "A", "first", "32")["decision"] == "pass"
        accepted = tables(log, "32")["attempts"][0]
        assert accepted["failure"]["cause"].startswith("host memory")
        assert len(accepted["controls"]) == 1
        assert reuse_tables(log, shared, "32", [])["engine_logs_of_whole_runs"][0]["checkpoints_created"] == 1
        assert reuse_tables(log, shared, "32", [])["forms"][0]["reached"] == 1
        assert len(list(layout_turns(log, "32"))) == 1
        assert part_of_sample(log, "32", [0])[0]["expected"] == 1
        assert part_of_sample(log, "32", [7])[0]["expected"] == 0
        assert "decision" not in part_of_sample(log, "32", [0])[0]

        # A run without the expected checkpoint flag gives no measurement on any output path.
        # Its rows are not read: a partial last record of a stopped run does not stop the tables.
        with (run / ROWS_FILE).open("a") as stream:
            stream.write('{"suite": "ma')
        assert comparison(log, [entry], "2-stock", "main", "A", "first", "0")["decision"] == "unresolved"
        rejected = tables(log, "0")["attempts"][0]
        assert rejected["exit"] == 1
        assert "controls" not in rejected
        assert "32, not 0" in rejected["rejected"]
        assert reuse_tables(log, shared, "0", [])["engine_logs_of_whole_runs"] == []
        assert reuse_tables(log, shared, "0", [])["forms"][0]["reached"] == 0
        assert list(layout_turns(log, "0")) == []


def self_check_lost_reuse():
    row = {"label": "B", "kind": "work", "valid": True, "http": 200, "slot": 0, "asked_slot": 0, "recorded_prompt": 8,
           "target": 1, "generated": 1, "prompt": 8, "evaluated": 8, "total_s": 1, "prep_s": 0.2,
           "engine_wall_s": 0.8, "prompt_ms": 100, "generation_ms": 700}
    side = dict(row, kind="side", slot=1, asked_slot=1, reused=0)
    kinds = ["side", "work", "work", "work", "work", "work", "side", "work", "work", "work"]
    entry = {"requests": [[number, kind, 8, 1] for number, kind in enumerate(kinds)]}
    rows = {
        0: side,  # A side request on slot 1 leaves slot 0 as it is.
        1: dict(row, reused=0),
        2: dict(row, prompt=110, reused=84, evaluated=26),
        # The engine answered this request on the other slot: it is not a reached turn.
        3: dict(row, prompt=100, reused=0, evaluated=100, slot=1),
        # Slot 0 still holds request 2, so the rendered shared start with request 3 does not apply to this turn.
        4: dict(row, prompt=120, reused=0, evaluated=120),
        5: dict(row, prompt=130, reused=120, evaluated=10),
        # The engine answered this side request on slot 0, so the shared start of request 7 does not apply.
        6: dict(side, slot=0),
        7: dict(row, prompt=130, reused=0, evaluated=130),
        8: dict(row, prompt=140, reused=100, evaluated=40),
    }
    shared = {1: {"prompt": 8, "previous": None, "shared": 0}, 2: {"prompt": 110, "previous": 120, "shared": 100},
              3: {"prompt": 100, "previous": 110, "shared": 90}, 4: {"prompt": 120, "previous": 100, "shared": 100},
              5: {"prompt": 130, "previous": 120, "shared": 120}, 7: {"prompt": 130, "previous": 130, "shared": 130},
              8: {"prompt": 140, "previous": 130, "shared": 130}}

    lost = lost_reuse(rows, entry, shared)

    # Requests 2 and 8 lose 16 and 30 engine tokens, and 20 and 0 form tokens. Requests 4 and 7 are unverified.
    assert lost == {"reached": 6, "zero_reuse": 3, "below_shared": 1, "engine_lost_tokens": 46, "form_lost_tokens": 20,
                    "prototype_cap": 0, "missing_verified_record": 1, "invalid_measurement": 1, "unverified_predecessor": 2}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--ctx-checkpoints", default="0", metavar="N",
                        help="the checkpoint limit that each accepted run must have in its launch flags")
    parser.add_argument("--reuse", type=Path, metavar="SHARED",
                        help="print the lost cache reuse; SHARED is the private file of rendered shared prefixes")
    parser.add_argument("--sessions", type=int, nargs="+", default=[], metavar="INDEX",
                        help="count only these sessions of the main replay; the result is then no decision")
    parser.add_argument("--layout-turns", action="store_true", help="print private per-turn layout results")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.folder and args.reuse:
        print(json.dumps(reuse_tables(args.folder, args.reuse, args.ctx_checkpoints, args.sessions), indent=2))
    elif args.folder and args.layout_turns:
        for turn in layout_turns(args.folder, args.ctx_checkpoints):
            print(json.dumps(turn))
    elif args.folder and args.sessions:
        print(json.dumps(part_of_sample(args.folder, args.ctx_checkpoints, args.sessions), indent=2))
    elif args.folder:
        print(json.dumps(tables(args.folder, args.ctx_checkpoints), indent=2, allow_nan=False))
    else:
        parser.error("give the private evidence directory or --self-check")


if __name__ == "__main__":
    main()
