"""Compare both positions of the endpoint loop switch on the checked recordings."""
import argparse
import bisect
import hashlib
import itertools
import json
import os
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

import loop_text_check as reference

ROOT = Path(__file__).resolve().parents[2]
PROXY = ROOT / "services/proxy"
REPORT = ROOT / "docs/reports/4.0/loop-text-check-replay.md"
EXCERPTS = PROXY / "internal/gates/testdata/loops/streams.jsonl"


def verify_archive(folder):
    expected = {}
    for line in REPORT.read_text(encoding="utf-8").splitlines():
        if match := re.fullmatch(r"\*\*Run ([0-9a-f]+)\*\*", line):
            run = match[1]
        if match := re.fullmatch(r"\| ([\w-]+\.jsonl) \| `([0-9a-f]{64})` \|", line):
            expected[folder / run / match[1]] = match[2]
    if len(expected) != 224 or set(folder.glob("*/*.jsonl")) != expected.keys():
        raise ValueError("recording list differs from Appendix A of the historical report")
    for path, digest in expected.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"recording digest mismatch for {path.name}")


def label(stream):
    name = stream["name"]
    if not stream["cut"] and name not in reference.READ_LOOPS:
        return None
    tokens = stream["tokens"]
    start = reference.READ_LOOPS.get(name)
    if start is None:
        start = reference.repeat_start("".join(tokens))
    ends = list(itertools.accumulate(map(len, tokens)))
    return bisect.bisect_right(ends, start)


def check_excerpts(streams):
    by_name = {s["name"]: s for s in streams}
    for line in EXCERPTS.read_text(encoding="utf-8").splitlines():
        excerpt = json.loads(line)
        source = by_name[excerpt["source"]]
        tokens = excerpt["tokens"]
        if (source["tokens"][:len(tokens)] != tokens or len(source["tokens"]) != excerpt["recorded_tokens"]
                or label(source) != excerpt["tokens_before_loop"]):
            raise ValueError(f"excerpt differs from recording: {source['name']}")


def measure(streams):
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        with (directory / "streams.jsonl").open("w", encoding="utf-8") as output:
            for stream in streams:
                row = {"source": stream["name"], "tokens": stream["tokens"], "channel": "answer"}
                print(json.dumps(row), file=output)
        subprocess.run(
            ["go", "test", "-count=1", "-run", "^TestPrivateLoopReplay$", "./internal/gates"],
            cwd=PROXY, env={**os.environ, "ATLAS_LOOP_REPLAY": work}, check=True,
        )
        rows = (directory / "cuts.tsv").read_text(encoding="utf-8").splitlines()
    for stream, line in zip(streams, rows, strict=True):
        name, off, on = line.split("\t")
        if name != stream["name"] or int(off) != 0:
            raise ValueError(f"unpaired input or unexpected cut with switch off: {name}")
        stream["cut_token"] = int(on)
        stream["onset"] = label(stream)


def report(title, streams):
    found = early = missed = healthy = false_alarms = 0
    off_waste = on_waste = 0
    delays = []
    print(f"\n{title} ({len(streams)} streams)")
    for stream in streams:
        onset, cut = stream["onset"], stream["cut_token"]
        end = len(stream["tokens"])
        if onset is None:
            healthy += 1
            if cut:
                false_alarms += 1
                print(f"  healthy cut: {stream['name']} at {cut}/{end}")
            continue
        off_waste += end - onset
        if onset < cut < end:
            found += 1
            delays.append(cut - onset)
            on_waste += cut - onset
        else:
            on_waste += end - onset
            if cut and cut <= onset:
                early += 1
                outcome = "early"
            else:
                missed += 1
                outcome = "missed"
            print(f"  {outcome}: {stream['name']} (onset {onset}, cut {cut}, end {end})")
    loops = found + early + missed
    print(f"  Off: 0/{loops} loops found, {loops} misses, 0 early, 0/{healthy} healthy cut")
    print(f"  On: {found}/{loops} loops found, {missed} misses, {early} early, "
          f"{false_alarms}/{healthy} healthy cut ({100 * false_alarms / healthy:.2f}%)")
    if delays:
        print(f"  Tokens from onset to cut: median {statistics.median(delays):g}, "
              f"range {min(delays)} to {max(delays)}")
    print(f"  Paired wasted tokens: {off_waste} off, {on_waste} on, {off_waste - on_waste} saved")
    return false_alarms <= healthy * reference.MAX_FALSE_ALARM_RATE and on_waste < off_waste


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fit-only", action="store_true")
    args = parser.parse_args()
    verify_archive(args.archive)
    streams = reference.load_streams(args.archive)
    check_excerpts(streams)
    fit = [s for s in streams if s["run"] in reference.FIT_RUNS]
    measure(fit if args.fit_only else streams)
    report("Fit", fit)
    if args.fit_only:
        return
    held_out = [s for s in streams if s["run"] not in reference.FIT_RUNS]
    passed = report("Held out", held_out)
    fit_texts = {"".join(s["tokens"]) for s in fit}
    report("Held out, text absent from fit", [s for s in held_out if "".join(s["tokens"]) not in fit_texts])
    if not passed:
        raise SystemExit("The gate missed the held-out decision rule.")


if __name__ == "__main__":
    main()
