#!/usr/bin/env python3
"""The private inventory of the verifier bench (experiment L3): the hashes and counts of set T3.

  verifier_bench_inventory.py ROUND REPLAYS OUT

ROUND is the folder of the Phase 0 round, with the manifest audit/first-round.sha256, the
records of arm A in A/ and the suite in suite/. REPLAYS holds the --out folder of a full
replay (phase0_replay.py with no --stop-after) of each run of arm A, with the name of the run.
OUT is a private folder. The command writes two private files to OUT:
- t3-inputs.sha256: the lines of the round manifest for the records of arm A, and the hash of each suite file.
- t3-labels.jsonl: the labelled requests of verifier_bench_inputs.py.
It prints hashes and counts only. It sorts the runs by the result of their full replay.
A write request is an input of the selection only if its run replays: the replay gives each
stored work request again, with the same arrival check and the same grade.
It needs no model, no endpoint, no docker and no GPU.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import phase0_replay
import verifier_bench_inputs as inputs

T3_RECORDS = ("A/runs.jsonl", "A/requests/", "A/workspaces/")  # the records of arm A in the round manifest
NO_REPLAY = "no replay: the replay does not give each stored work request with the same check and grade"


def main(argv=None) -> int:
    args = parse_args(argv)
    round_folder, replays, out = Path(args.round), Path(args.replays), Path(args.out)
    manifest = [line for line in (round_folder / "audit" / "first-round.sha256").read_text().splitlines()
                if line.split(maxsplit=1)[1].startswith(T3_RECORDS)]
    suite = [f"{sha256(path)}  {path.relative_to(round_folder)}"
             for path in sorted((round_folder / "suite").rglob("*")) if path.is_file()]
    write_private(out / "t3-inputs.sha256", "\n".join(manifest + suite) + "\n")
    rows, counts, labels = inputs.read_records(round_folder / "A")
    write_private(out / "t3-labels.jsonl", "".join(json.dumps(item) + "\n" for item in labels))

    results = {row["run"]: replay_result(round_folder / "A", replays / row["run"], row["run"]) for row in rows}
    writes = [item for item in labels if item["write"]]
    no_folder = [item for item in writes if results[item["run"]] == NO_REPLAY]
    print(json.dumps({
        "t3_inputs_manifest": {"sha256": sha256(out / "t3-inputs.sha256"),
                               "round_files": len(manifest), "suite_files": len(suite)},
        "t3_labels": dict(inputs.summary(rows, counts, labels), sha256=sha256(out / "t3-labels.jsonl"),
                          middle_steps=sum(item["after_tool_result"] and bool(item["tools"]) for item in labels),
                          tasks_with_a_write=len({item["task"] for item in writes})),
        "replays": dict(sorted(Counter(results.values()).items())),
        "selection": {"write_requests": len(writes), "inputs": len(writes) - len(no_folder),
                      "no_work_folder_before_the_write": len(no_folder)},
    }, indent=1))
    return 0


def replay_result(records: Path, replay: Path, run: str) -> str:
    """The result of the full replay of one run: one row of the replay table."""
    stored = phase0_replay.read_lines(records / "requests" / f"{run}.jsonl")
    replayed_file = replay / "requests" / f"{run}.jsonl"
    replayed = phase0_replay.read_lines(replayed_file) if replayed_file.exists() else []
    comparison = phase0_replay.compare(stored, replayed)
    if (comparison["replayed_work_requests"] != comparison["stored_work_requests"]
            or comparison["observed_differ"] or comparison["grade_differ"]):
        return NO_REPLAY
    other_messages = set(comparison["roles_of_differing_messages"]) - {"system"}  # the system message holds the date
    folder = phase0_replay.compare_folders(records / "workspaces" / run, replay / "workspaces" / run)
    folder_differs = folder["differ"] or folder["only_stored"] or folder["only_replayed"]
    if not other_messages and not folder_differs:
        return "replays: only the system message differs"
    differ = sorted(f"{role} messages" for role in other_messages)
    if folder_differs:
        differ.append("final work folder")
    return "replays, but these differ: " + ", ".join(differ)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_private(path: Path, text: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o600)


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("round", help="the folder of the Phase 0 round")
    ap.add_argument("replays", help="the folder with a full replay of each run of arm A")
    ap.add_argument("out", help="a private folder for the manifest and the labels of T3")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
