#!/usr/bin/env python3
"""Check a frozen held-out suite, and report on the records of its runs.

  driver.py check SUITE --image IMAGE
  driver.py report RESULTS.jsonl [--against BASELINE.jsonl]

The suite format is on #238. scripts/eval/phase0.py makes the runs. Records
hold task ids; reports hold aggregates only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from grading import GradeRecordError, check_controls, resolve_image
from report import arm_summary, compare, phase0_summary
from suite import SuiteError, load_suite


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        return args.func(args)
    except (SuiteError, GradeRecordError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


def cmd_check(args) -> int:
    """Every grader's controls must separate before any run."""
    image_id = resolve_image(args.image)
    if refused([] if image_id else [f"docker cannot resolve the grader image {args.image!r}"]):
        return 2
    print(f"grader image {args.image} = {image_id}")
    problems = [p for t in load_suite(Path(args.suite)) for p in check_controls(t, image_id)]
    for p in problems:
        print(f"control: {p}")
    print("controls separate" if not problems else f"{len(problems)} control problem(s)")
    return 1 if problems else 0


def cmd_report(args) -> int:
    runs = read_records(args.results)
    against = read_records(args.against) if args.against else []
    phase0 = any("check" in row or "stop" in row for rows in (runs, against) for row in rows)
    if phase0 and args.against:
        refused(["--against is not for rows of phase0.py: report each arm alone"])
        return 2
    if phase0:
        print(json.dumps(phase0_summary(runs), indent=2))
    elif args.against:
        print(json.dumps(compare(runs, against), indent=2))
    else:
        print(json.dumps(arm_summary(runs), indent=2))
    return 0


def refused(problems: list) -> bool:
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    return bool(problems)


def select(tasks: list, wanted: str) -> list:
    if not wanted:
        return tasks
    ids = [w.strip() for w in wanted.split(",") if w.strip()]
    known = {t.id: t for t in tasks}
    missing = [i for i in ids if i not in known]
    if missing:
        raise SuiteError(f"not in the suite: {', '.join(missing)}")
    return [known[i] for i in ids]


def read_records(path: str) -> list:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    check = sub.add_parser("check", help="every grader's controls separate")
    check.add_argument("suite")
    check.add_argument("--image", required=True, help="the sandbox image graders run in")
    check.set_defaults(func=cmd_check)
    rep = sub.add_parser("report", help="aggregates only, with no task text")
    rep.add_argument("results")
    rep.add_argument("--against", default="", help="the baseline's records, to compare")
    rep.set_defaults(func=cmd_report)
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
