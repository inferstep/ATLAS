"""Compare two or three matched Phase 0 output folders and print an anonymous Markdown report."""
import argparse
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import chain
import json
from math import lcm
from pathlib import Path
import posixpath
import re
from statistics import mean, median
import sys
from typing import Any, Iterable, Iterator, Optional

from grading import CONCLUSIVE, GradeRecordError, GraderState, final_workspace_state, read_grader_state
from phase0_relay import gpu_seconds
from report import grade_counts


STRATA = ("short", "medium", "long")
SETTINGS = ("suite_sha256", "model", "context_tokens", "output_tokens",
            "grader_image", "client_image")
SIGNIFICANCE = Fraction(1, 10)
WORK_FOLDER = "/workspace"  # of a task whose row names no work_folder


class InputError(ValueError):
    """A diagnostic safe to print for private records."""


def delivered(row: dict) -> bool:
    """Count only a verified delivery."""
    return row["status"] == "ok" and row["grade"] == "pass"


def hidden_share(row: dict, state: Optional[GraderState]) -> Optional[float]:
    """Share of obligations met, or the binary final check for an unnamed set."""
    if state not in CONCLUSIVE:
        return None
    if row["obligations"]:
        return row["obligations_met"] / row["obligations"]
    return int(state == GraderState.PASS)


def turns(records: list) -> list:
    """Return the work requests in their recorded order."""
    return [r for r in records if r["kind"] == "work"]


def prompt_tokens(records: list, arm: str) -> list:
    """Collect measured prompt sizes at the model boundary for this arm."""
    kind = "work" if arm == "A" else "engine_call"
    return [r["prompt_tokens"] for r in records
            if r["kind"] == kind and r.get("prompt_tokens") is not None]


def turn_times(work: list) -> list:
    """Keep the recorded precision when comparing task medians."""
    return [Fraction(str(r["elapsed_s"])) for r in work if "elapsed_s" in r]


def signature(name: str, arguments: Any) -> tuple:
    """Canonicalize object arguments and preserve other text verbatim."""
    if isinstance(arguments, dict):
        return name, json.dumps(arguments, sort_keys=True)
    return name, str(arguments)


def failed_call(name: str, result: str) -> bool:
    """Match the two result forms recognized by the reviewed prototype ledger."""
    if result.startswith('{"error":') and result.endswith("}"):
        try:
            obj = json.loads(result)
        except ValueError:
            obj = {}
        if (set(obj) == {"error", "content"} and isinstance(obj["error"], dict)
                and obj["content"] == []):
            return True
    exit_code = re.search(r"(?:^|\n)Exit code: (\d+)\Z", result) if name == "shell" else None
    return exit_code is not None and exit_code.group(1) != "0"


def result_text(message: dict) -> str:
    """The client sends plain text or a list of content parts."""
    content = message.get("content") or ""
    if isinstance(content, str):
        return content
    lines = []
    for part in content:
        if isinstance(part, str):
            lines.append(part)
        elif isinstance(part, dict) and isinstance(part.get("text"), str):
            lines.append(part["text"])
    return "\n".join(lines)


@dataclass
class Call:
    signature: tuple
    path: str
    failed: bool


def completed_call(function: dict, result: str, work_folder: str = WORK_FOLDER) -> Call:
    """Keep the facts needed to count calls after discarding the private transcript."""
    name = function.get("name") or ""
    raw = function.get("arguments") or "{}"
    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        obj = None
    arguments = obj if isinstance(obj, dict) else raw
    path = obj.get("path") if isinstance(obj, dict) else None
    if isinstance(path, str) and path:
        path = posixpath.normpath(posixpath.join(work_folder, path))
    else:
        path = ""
    return Call(signature(name, arguments), path, failed_call(name, result))


def history_calls(messages: list) -> Iterator[tuple]:
    """Yield completed calls in assistant order within each step."""
    pending = []
    results = {}
    for message in chain(messages, ({"role": "end"},)):
        if message["role"] == "tool":
            results[message["tool_call_id"]] = message
            continue
        for call in pending:
            if call["id"] in results:
                yield call, results[call["id"]]
        results.clear()
        pending = (message.get("tool_calls") or []) if message["role"] == "assistant" else []


def tool_calls(work: list, work_folder: str = WORK_FOLDER) -> list:
    """Keep each completed call when its result first appears, before or after compaction."""
    calls = {}
    for record in work:
        for call, result in history_calls(record["body"]["messages"]):
            key = (record["session"], call["id"])
            if key not in calls:
                calls[key] = completed_call(call["function"], result_text(result), work_folder)
    return list(calls.values())


def repeated_calls(calls: list) -> int:
    """Count calls after the first with the same signature."""
    return len(calls) - len({c.signature for c in calls})


def repeated_reads(calls: list) -> int:
    """Count reads of the same path until an edit or write of that path."""
    read = set()
    count = 0
    for call in calls:
        name = call.signature[0]
        if name == "read" and call.path:
            count += call.path in read
            read.add(call.path)
        elif name in ("edit", "write"):
            read.discard(call.path)
    return count


def repeated_failures(calls: list) -> int:
    """Count failed signatures that already failed in this run."""
    return repeated_calls([c for c in calls if c.failed])


def label_state(label: dict) -> Optional[GraderState]:
    """A request can meet the obligations so far while its whole check still fails."""
    state = read_grader_state(label, "check" if "check" in label else "outcome")
    if "outcome" in label and "check" in label:
        progress = read_grader_state({"outcome": label["outcome"]}, "outcome")
        if progress != state and (state, progress) != (GraderState.FAIL, GraderState.PASS):
            raise GradeRecordError("request progress disagrees with the workspace check")
    return state


def validate_request(record: dict) -> None:
    """The outer state describes the actions. The arrival observation is independent."""
    if record["kind"] != "work" and "observed" in record:
        label_state(record["observed"])
    state = label_state(record["grade"]) if "grade" in record else None
    if record["kind"] != "work" or "refused" in record or "grade" not in record:
        if state not in (None, GraderState.UNCHECKED):
            raise GradeRecordError("unexpected post-action check for a request without actions")
        state = GraderState.UNCHECKED
    if "grader_state" in record and read_grader_state(record, "check") != state:
        raise GradeRecordError("request grader_state disagrees with its post-action check")


def missing_work_grade(record: dict) -> bool:
    """Only admitted work needs a post-action check."""
    if "refused" in record or (
        record.get("unfinished") and "call" not in record and "calls_before" not in record
    ):
        return False
    if "grader_state" in record:
        return record["grader_state"] == GraderState.UNCHECKED
    return "status" in record and "grade" not in record


def regressions(work: list) -> tuple:
    """Count confirmed regressions and work observations without a verdict."""
    later_fail = False
    met_in_all_later_grades = None
    count = 0
    excluded = 0
    for record in reversed(work):
        observed = record.get("observed", {})
        state = label_state(observed)
        if state not in CONCLUSIVE or missing_work_grade(record):
            excluded += 1
            continue
        grade = observed.get("outcome", state.value.lower())
        met = {line.strip() for line in observed.get("output", "").splitlines()
               if line.strip().endswith(": met")}
        if grade == "fail":
            later_fail = True
        elif observed.get("check") == "fail":
            if met_in_all_later_grades is not None:
                count += not met.issubset(met_in_all_later_grades)
        else:
            count += later_fail
        if met_in_all_later_grades is None:
            met_in_all_later_grades = met
        else:
            met_in_all_later_grades.intersection_update(met)
    return count, excluded


@dataclass
class Run:
    stratum: str
    session_script: bool
    delivered: bool
    unverified: bool
    grader_state: Optional[GraderState]
    share: Optional[float]
    turns: int
    calls: int
    failures: int
    repeats: int
    reads: int
    repeated_failures: int
    regressions: int
    excluded_work_observations: int
    tokens: list
    turn_times: list
    wall_s: float
    generated_tokens: int
    gpu_s: float
    false_completion: bool


def measure(row: dict, records: list) -> Run:
    """Reduce one private row and request file to its measures."""
    state = final_workspace_state(row)
    for record in records:
        validate_request(record)
    work = turns(records)
    calls = tool_calls(work, row.get("work_folder") or WORK_FOLDER)
    confirmed, excluded = regressions(work)
    return Run(
        stratum=row["stratum"], session_script=row["messages"] > 1,
        delivered=delivered(row), unverified=row["status"] != "ok" or row["grade"] == "unverified",
        grader_state=state, share=hidden_share(row, state),
        turns=len(work), calls=len(calls), failures=sum(c.failed for c in calls),
        repeats=repeated_calls(calls), reads=repeated_reads(calls),
        repeated_failures=repeated_failures(calls), regressions=confirmed, excluded_work_observations=excluded,
        tokens=prompt_tokens(records, row["arm"]), turn_times=turn_times(work),
        wall_s=row["wall_s"],
        generated_tokens=sum(r.get("completion_tokens") or 0 for r in records), gpu_s=gpu_seconds(records),
        false_completion=row["stop"] == "client_ended" and state == GraderState.FAIL,
    )


def read_jsonl(path: Path, label: str) -> list:
    """Read one JSON object per line without exposing a path in diagnostics."""
    try:
        with path.open(encoding="utf-8") as file:
            return [json.loads(line) for line in file]
    except OSError:
        raise InputError(f"missing or unreadable {label}") from None
    except ValueError:
        raise InputError(f"invalid JSON in {label}") from None


def check_settings(row: dict, arm: str, reference: dict) -> None:
    """Check every row against the settings of the first row in arm A."""
    if row["arm"] != arm:
        raise InputError(f"arm {arm} folder contains a row for another arm")
    if row["driver"]["dirty"] is not False:
        raise InputError(f"arm {arm} has a dirty driver")
    settings = {key: row[key] for key in SETTINGS}
    settings["budget"] = row.get("budget", "all_tokens")  # older rows do not have the field
    settings["driver commit"] = row["driver"]["commit"]
    if not settings["driver commit"]:
        raise InputError(f"arm {arm} has no driver commit")
    for key, value in settings.items():
        if reference.setdefault(key, value) != value:
            raise InputError(f"arm {arm} differs in {key}")


def load_arm(folder: Path, arm: str, reference: dict) -> dict:
    """Read one folder and index its measured runs by task and seed."""
    runs = {}
    for row in read_jsonl(folder / "runs.jsonl", f"arm {arm} runs file"):
        check_settings(row, arm, reference)
        key = row["task"], row["seed"]
        if key in runs:
            raise InputError(f"arm {arm} has a duplicate task and seed")
        if row["stratum"] not in STRATA:
            raise InputError(f"arm {arm} has an unknown stratum")
        request_file = Path(row["requests_file"])
        if request_file.is_absolute() or ".." in request_file.parts:
            raise InputError(f"arm {arm} has an invalid request file path")
        records = read_jsonl(folder / request_file, f"arm {arm} request file")
        runs[key] = measure(row, records)
    return runs


def signed_sums(values: list) -> list:
    """List the integer sum for each sign assignment, including ties."""
    sums = [0]
    for value in values:
        sums = [total + value for total in sums] + [total - value for total in sums]
    return sums


def sign_test(differences: Iterable) -> Fraction:
    """Exact upper tail. Count matching pairs of half sums, including ties."""
    values = [Fraction(d) for d in differences if d]
    scale = lcm(*(v.denominator for v in values))
    integers = [int(v * scale) for v in values]
    observed = sum(integers)
    middle = len(integers) // 2
    left = signed_sums(integers[:middle])
    right = sorted(signed_sums(integers[middle:]))
    hits = sum(len(right) - bisect_left(right, observed - partial) for partial in left)
    return Fraction(hits, len(left) * len(right))


def number(value: Any) -> str:
    """Format a table value, including a missing measurement."""
    return "n/a" if value is None else f"{float(value):.6f}".rstrip("0").rstrip(".")


def median_or_none(values: list) -> Any:
    """An empty group has no median."""
    return median(values) if values else None


def median_turn_time(runs: Iterable[Run]) -> Optional[Fraction]:
    """Pool the measured turns across the specified runs."""
    return median_or_none([t for r in runs for t in r.turn_times])


def table_row(values: list) -> None:
    """Print one Markdown table row."""
    print("| " + " | ".join(map(str, values)) + " |")


def table_header(columns: list) -> None:
    """Start a Markdown table."""
    table_row(columns)
    table_row(["---"] * len(columns))


def summary_row(arm: str, runs: list) -> list:
    """Aggregate the runs of one group in one arm."""
    tokens = [n for r in runs for n in r.tokens]
    shares = [r.share for r in runs if r.share is not None]
    counts = grade_counts(r.grader_state for r in runs)
    row = [arm, len(runs), sum(r.delivered for r in runs), sum(r.unverified for r in runs),
           number(mean(shares) if shares else None),
           number(median_or_none([r.turns for r in runs])),
           sum(r.calls for r in runs), sum(r.failures for r in runs)]
    for field in ("repeats", "reads", "repeated_failures"):
        total = sum(getattr(r, field) for r in runs)
        row.append(f"{total} / {number(total / len(runs) if runs else None)}")
    confirmed = sum(r.regressions for r in runs)
    excluded = sum(r.excluded_work_observations for r in runs)
    row.append(f"{confirmed} / {number(confirmed / len(runs) if runs and not excluded else None)}")
    gpu_hours = sum(r.gpu_s for r in runs) / 3600
    return row + [number(median_or_none(tokens)), number(max(tokens, default=None)),
                  sum(n > 16384 for n in tokens), number(median_turn_time(runs)),
                  number(median_or_none([r.wall_s for r in runs])),
                  sum(r.generated_tokens for r in runs), number(gpu_hours),
                  number(sum(r.delivered for r in runs) / gpu_hours if gpu_hours else None),
                  excluded, sum(r.false_completion for r in runs), counts["graded"], counts["passed"], counts["failed"],
                  counts["unchecked"], counts["indeterminate"], counts["missing_check_evidence"],
                  number(counts["pass_rate"]["rate"])]


def summary_tables(arms: dict) -> None:
    """Print Table 1 for the full set and each registered subset."""
    for group in ("all", *STRATA, "session scripts"):
        print(f"\n### Table 1, {group}\n")
        table_header([
            "Arm", "Runs", "Delivered", "Unverified", "Mean hidden share", "Median turns",
            "Tool calls", "Failed calls", "Repeated calls (sum / mean)",
            "Repeated reads (sum / mean)", "Repeated failed actions (sum / mean)",
            "Regressions (sum / mean)", "Median prompt tokens",
            "Max prompt tokens", "Prompts > 16,384", "Median turn (s)", "Median run (s)",
            "Generated tokens", "GPU hours", "Delivered per GPU hour",
            "Work observations without a verdict", "False completions", "Conclusive", "PASS", "FAIL", "UNCHECKED", "INDETERMINATE",
            "Missing check evidence", "Measured pass rate",
        ])
        for arm, runs in arms.items():
            selected = [r for r in runs.values() if group in ("all", r.stratum)
                        or group == "session scripts" and r.session_script]
            table_row(summary_row(arm, selected))
    print("\nCompletion note false-alarm rate is not measured: "
          "the prototype adds no completion note.")


def gate(by_task: dict) -> None:
    """Compare each arm with A on the same tasks, then apply the registered gate."""
    differences = {"B": {}, "C": {}}
    for task, runs in by_task.items():
        baseline = sum(r.delivered for r in runs["A"])
        for arm in ("B", "C"):
            differences[arm][task] = sum(r.delivered for r in runs[arm]) - baseline
    above = sign_test(differences["C"].values())
    below = sign_test(-d for d in differences["C"].values())
    b_below = sign_test(-d for d in differences["B"].values())
    result = "NO DIFFERENCE"
    if above <= SIGNIFICANCE:
        result = "GO"
    elif below <= SIGNIFICANCE and b_below <= SIGNIFICANCE:
        result = "STOP"
    print(f"\nGate G0: **{result}**\n")
    table_header(["C above A (p)", "C below A (p)", "B below A (p)"])
    table_row([above, below, b_below])
    print()
    table_header(["Stratum", "Delivered runs, B minus A", "Delivered runs, C minus A"])
    for stratum in STRATA:
        tasks = [task for task, runs in by_task.items() if runs["A"][0].stratum == stratum]
        table_row([stratum] + [sorted(differences[arm][t] for t in tasks) for arm in ("B", "C")])


def gate_g2_line_5(by_task: dict) -> None:
    """Report if B is below A on the same tasks. The test is the STOP side of Gate G0."""
    differences = {stratum: [] for stratum in STRATA}
    for runs in by_task.values():
        difference = sum(r.delivered for r in runs["B"]) - sum(r.delivered for r in runs["A"])
        differences[runs["A"][0].stratum].append(difference)
    below = sign_test(-d for d in chain.from_iterable(differences.values()))
    result = "BELOW" if below <= SIGNIFICANCE else "NOT BELOW"
    print(f"\nGate G2, line 5: **{result}**, B below A (p) = {below}\n")
    table_header(["Stratum", "Delivered runs, B minus A"])
    for stratum in STRATA:
        table_row([stratum, sorted(differences[stratum])])


def failure_mean(runs: list) -> Fraction:
    """Average the three F3 counts over the seeds of one task."""
    return Fraction(sum(r.reads + r.repeated_failures + r.regressions for r in runs), len(runs))


def holds(condition: bool) -> str:
    """The registered wording for a design check."""
    return "holds" if condition else "does not hold"


def falsifiers(arms: dict, by_task: dict) -> None:
    """Report each design check independently of the gate."""
    def deliveries(arm: str, strata: tuple) -> int:
        return sum(r.delivered for r in arms[arm].values() if r.stratum in strata)

    b, c = (deliveries(arm, ("medium", "long")) for arm in ("B", "C"))
    short_a, short_c = (deliveries(arm, ("short",)) for arm in ("A", "C"))
    print()
    table_header(["Falsifier", "Measures", "Result"])
    table_row(["F1", f"Medium and long delivered: B {b}, C {c}", holds(c <= b)])
    table_row(["F2", f"Short delivered: A {short_a}, C {short_c}", holds(short_a - short_c >= 3)])
    if any(r.excluded_work_observations for arm in ("A", "C") for r in arms[arm].values()):
        table_row(["F3", "", "not measurable: a work observation has no verdict"])
    else:
        failures = [failure_mean(runs["C"]) - failure_mean(runs["A"]) for runs in by_task.values()]
        p3 = sign_test(failures)
        table_row(["F3", f"Mean task difference {number(mean(failures))}, p = {p3}", holds(p3 <= SIGNIFICANCE)])
    table_row(["F4", "", "moved to Phase 3"])
    table_row(["F5", "", "not decided by this command: two persons label the failed long runs"])
    times = []
    for runs in by_task.values():
        a, c = median_turn_time(runs["A"]), median_turn_time(runs["C"])
        if a is not None and c is not None:
            times.append(c - a)
    a, c = (median_turn_time(arms[arm].values()) for arm in ("A", "C"))
    measure = f"Pooled median seconds: A {number(a)}, C {number(c)}"
    if len(times) == len(by_task):
        p6 = sign_test(times)
        table_row(["F6", f"{measure}, p = {p6}", holds(p6 <= SIGNIFICANCE)])
    else:
        table_row(["F6", measure, "not measurable: a task has no recorded turn time"])


def compare(folders: dict) -> None:
    """Validate all folders before printing the aggregate report. Without arm C, only Gate G2, line 5 applies."""
    reference = {}
    arms = {arm: load_arm(folder, arm, reference) for arm, folder in folders.items()}
    if any(runs.keys() != arms["A"].keys() for runs in arms.values()):
        raise InputError("the folders have different sets of tasks and seeds")
    if not arms["A"]:
        raise InputError("the folders contain no runs")
    by_task = defaultdict(lambda: defaultdict(list))
    groups = {}
    for arm, runs in arms.items():
        for (task, _seed), run in runs.items():
            group = run.stratum, run.session_script
            if groups.setdefault(task, group) != group:
                raise InputError("the rows disagree on task groups")
            by_task[task][arm].append(run)
    summary_tables(arms)
    if "C" in arms:
        gate(by_task)
        falsifiers(arms, by_task)
    else:
        gate_g2_line_5(by_task)


def main(argv: Optional[list] = None) -> int:
    """Run the comparison command."""
    parser = argparse.ArgumentParser(description=__doc__)
    for arm in "abc":
        parser.add_argument(f"--{arm}", type=Path, required=arm != "c", metavar="DIR")
    args = parser.parse_args(argv)
    folders = {"A": args.a, "B": args.b}
    if args.c is not None:
        folders["C"] = args.c
    try:
        compare(folders)
    except (InputError, GradeRecordError) as error:
        print(error, file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError):
        print("invalid field in a run or request record", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
