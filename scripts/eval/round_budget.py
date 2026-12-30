"""Keep a research round inside its registered limits.

A cap counts the time of the blocks on the card: from the start to the end of each block, with the smoke checks.
The time of the model calls is shorter, so a forecast from it can pass a cap that the round then breaks.

check: before the first scored run. Refuse a round that does not fit its cap, and write its limits one time.
next:  before each block. Print the hours that are left, and end with an error when no block must start.

A block is a folder in bookings/ or smoke-*/bookings/ of the round folder. It has the files start and end
(seconds since 1970) and requested-minutes. A row file is a runs.jsonl with one line for each completed run.
"""
import argparse
import json
import time
from pathlib import Path

TEMPORARY_FOLDER = Path("/", "tmp")  # the development server deletes old files there, also during a round
RESERVE = 1.1  # the open runs can take longer than the completed runs


def block_seconds(blocks):
    """The time of the blocks on the card. A block with no end counts with its requested minutes."""
    used = 0
    for block in blocks:
        if (block / "end").exists():
            used += int((block / "end").read_text()) - int((block / "start").read_text())
        else:
            used += 60 * int((block / "requested-minutes").read_text())
    return used


def forecast_seconds(used, open_runs, seconds_per_run):
    """The block time of the whole round."""
    return used + open_runs * seconds_per_run * RESERVE


def completed_runs(row_files):
    """The number of rows. An arm that did not start has no row file. A row that is not complete JSON is an error."""
    rows = [json.loads(line) for file in row_files if file.exists() for line in file.read_text().splitlines()]
    return len(rows)


def smoke_blocks(round_folder):
    return list(round_folder.glob("smoke-*/bookings/*"))


def check(args):
    for path in [args.round, *args.needs]:
        if TEMPORARY_FOLDER.resolve() in [path.resolve(), *path.resolve().parents]:
            raise SystemExit(f"refused: {path} is in {TEMPORARY_FOLDER}, where a cleanup can delete it during the round")
        if not path.exists():
            raise SystemExit(f"refused: {path} does not exist")

    earlier_blocks = list(args.earlier_bookings.iterdir())
    earlier_runs = completed_runs(args.earlier_rows)
    if not earlier_blocks or not earlier_runs:
        raise SystemExit("refused: the earlier records have no block or no completed run, so there is no forecast")
    limits = {"planned_runs": args.planned_runs, "cap_hours": args.cap_hours,
              "shortest_block_minutes": args.shortest_block_minutes,
              "seconds_per_run": block_seconds(earlier_blocks) / earlier_runs}

    used = block_seconds(smoke_blocks(args.round))
    forecast_hours = forecast_seconds(used, args.planned_runs, limits["seconds_per_run"]) / 3600
    numbers = (f"{args.planned_runs} runs x {limits['seconds_per_run']:.0f} block seconds x {RESERVE}"
               f" + {used / 3600:.2f} used hours = {forecast_hours:.2f} hours, and the cap is {args.cap_hours:g} hours")
    if forecast_hours > args.cap_hours:
        raise SystemExit(f"refused: the round does not fit its cap: {numbers}")

    limits_file = args.round / "limits.json"
    if limits_file.exists() and json.loads(limits_file.read_text()) != limits:
        raise SystemExit(f"refused: {limits_file} has other values, and a registered limit does not change")
    limits_file.write_text(json.dumps(limits, indent=2) + "\n")
    print(f"the round fits its cap: {numbers}")


def last_counts(log):
    """The blocks and the runs in the last line of the log."""
    if not log.exists():
        return 0, 0
    last_line = log.read_text().splitlines()[-1]
    fields = {name: value for name, _, value in (field.partition("=") for field in last_line.split())}
    return int(fields["blocks"]), int(fields["runs"])


def next_block(args):
    limits_file = args.round / "limits.json"
    if not limits_file.exists():
        raise SystemExit(f"no block: {limits_file} does not exist, so run the command check first")
    limits = json.loads(limits_file.read_text())
    planned, cap_hours = limits["planned_runs"], limits["cap_hours"]

    blocks = list(args.round.glob("bookings/*"))
    runs = completed_runs(args.rows)
    seconds_per_run = block_seconds(blocks) / runs if runs else limits["seconds_per_run"]
    used = block_seconds(blocks + smoke_blocks(args.round))
    hours_left = cap_hours - used / 3600
    projected_hours = forecast_seconds(used, planned - runs, seconds_per_run) / 3600

    log = args.round / "budget.log"
    earlier_blocks, earlier_runs = last_counts(log)
    line = (f"{time.strftime('%FT%TZ', time.gmtime())} blocks={len(blocks)} runs={runs} planned={planned}"
            f" used_hours={used / 3600:.2f} hours_left={hours_left:.2f} projected_hours={projected_hours:.2f}")
    if projected_hours > cap_hours:
        line += f" ALERT: the projected total is above the cap of {cap_hours:g} hours"
    print(line, flush=True)
    with log.open("a") as output:
        output.write(line + "\n")

    if runs >= planned:
        raise SystemExit("no block: all planned runs are complete")
    if hours_left * 60 < limits["shortest_block_minutes"]:
        raise SystemExit(f"no block: the hours that are left are less than {limits['shortest_block_minutes']} minutes,"
                         " the shortest useful block")
    if len(blocks) > earlier_blocks and runs <= earlier_runs:
        raise SystemExit("no block: the last block gave no new run, so find the cause before you start the loop again")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)

    check_parser = commands.add_parser("check", help="before the first scored run")
    check_parser.add_argument("round", type=Path, help="the round folder")
    check_parser.add_argument("--planned-runs", type=int, required=True)
    check_parser.add_argument("--cap-hours", type=float, required=True)
    check_parser.add_argument("--shortest-block-minutes", type=int, required=True)
    check_parser.add_argument("--earlier-bookings", type=Path, required=True,
                              help="the bookings folder of an earlier round or of the smoke check")
    check_parser.add_argument("--earlier-rows", type=Path, nargs="+", required=True, help="the row files of those blocks")
    check_parser.add_argument("--needs", type=Path, nargs="+", required=True, help="each file or folder that the round needs")
    check_parser.set_defaults(command=check)

    next_parser = commands.add_parser("next", help="before each block")
    next_parser.add_argument("round", type=Path, help="the round folder")
    next_parser.add_argument("--rows", type=Path, nargs="+", required=True, help="the row file of each arm")
    next_parser.set_defaults(command=next_block)

    args = parser.parse_args()
    args.command(args)


if __name__ == "__main__":
    main()
