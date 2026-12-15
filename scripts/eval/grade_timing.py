"""Grade one workspace one time, and print where the time of the grade went.

The output is one JSON line with a label and seconds only. It holds no task
id, no path and no grader output, so it can leave the evaluation server.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import grading
from suite import Task

EVENT_FORMAT = "{{.TimeNano}} {{.Action}}"


def timed_grade(task, workspace: Path, image: str, run=subprocess.run, popen=subprocess.Popen,
                clock=time.time) -> dict:
    """The outcome of grading.copy_to_grade and the seconds of each part.
    A part that did not occur is None."""
    at = {}
    streams = []

    def timed_run(argv, **kwargs):
        if argv[:2] == ["docker", "run"]:
            name = argv[argv.index("--name") + 1]
            # --since replays an event that occurs before the stream connects.
            streams.append(popen(["docker", "events", "--since", f"{clock() - 1:.3f}",
                                  "--filter", f"container={name}", "--filter", "event=start",
                                  "--filter", "event=die", "--format", EVENT_FORMAT],
                                 stdout=subprocess.PIPE, text=True))
            at["call"] = clock()
        try:
            return run(argv, **kwargs)
        finally:
            # After a time limit, the harness calls docker rm: its return replaces that of docker run.
            at["return"] = clock()

    at["begin"] = clock()
    grade_the_copy = grading.copy_to_grade(task, workspace, image, timed_run)
    at["copied"] = clock()
    grade = grade_the_copy()
    at["end"] = clock()
    if streams:
        at.update(event_times(streams[0]))

    def seconds(first: str, last: str):
        return round(at[last] - at[first], 3) if first in at and last in at else None

    return {"grader_timeout_s": task.grader_timeout_s, "outcome": grade.outcome,
            "copy_s": seconds("begin", "copied"), "start_s": seconds("call", "start"),
            "check_s": seconds("start", "die"), "removal_s": seconds("die", "return"),
            "cleanup_s": seconds("return", "end"), "total_s": seconds("begin", "end")}


def event_times(stream) -> dict:
    """The time of the first start event and of the first die event, in seconds."""
    try:
        # The stream does not end by itself. Two seconds let the last event arrive.
        out, _ = stream.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        stream.terminate()
        out, _ = stream.communicate()
    times = {}
    for line in out.splitlines():
        nanoseconds, _, action = line.partition(" ")
        if action in ("start", "die") and nanoseconds.isdigit():
            times.setdefault(action, int(nanoseconds) / 1e9)
    return times


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", type=Path, help="the task folder, with task.json and grade")
    parser.add_argument("workspace", type=Path, help="the workspace to grade")
    parser.add_argument("--image", required=True, help="the grading sandbox image")
    parser.add_argument("--label", required=True, help="the name of this grade in the output line")
    args = parser.parse_args()
    image = grading.resolve_image(args.image)
    if not image:
        print("docker does not know the image", file=sys.stderr)
        return 2
    meta = json.loads((args.task_dir / "task.json").read_text())
    task = Task(id=meta["id"], dir=args.task_dir.resolve(), mode="work", runtime=meta["runtime"],
                network=False, grader_timeout_s=meta["grader_timeout_s"])
    print(json.dumps({"label": args.label, **timed_grade(task, args.workspace, image)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
