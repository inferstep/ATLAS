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
    start = reference.loop_start(stream)
    if start is None:
        return None
    ends = list(itertools.accumulate(map(len, stream["tokens"])))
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


def replay(streams):
    """Return the first rejected token of each stream with the switch on."""
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        with (directory / "streams.jsonl").open("w", encoding="utf-8") as output:
            for stream in streams:
                row = {"source": stream["name"], "tokens": stream["tokens"], "channel": stream.get("channel", "answer")}
                print(json.dumps(row), file=output)
        subprocess.run(
            ["go", "test", "-count=1", "-run", "^TestPrivateLoopReplay$", "./internal/gates"],
            cwd=PROXY, env={**os.environ, "ATLAS_LOOP_REPLAY": work}, check=True,
        )
        rows = (directory / "cuts.tsv").read_text(encoding="utf-8").splitlines()
    if len(streams) != len(rows):
        raise ValueError("missing or extra replay result")
    cuts = []
    for stream, line in zip(streams, rows):
        name, off, on = line.split("\t")
        if name != stream["name"] or int(off) != 0:
            raise ValueError(f"unpaired input or unexpected cut with switch off: {name}")
        cuts.append(int(on))
    return cuts


def measure(streams):
    for stream, cut in zip(streams, replay(streams)):
        stream["cut_token"] = cut
        stream["onset"] = label(stream)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def tracked_texts(commit):
    """Yield the path and text of each tracked UTF-8 file under 64 KiB with no NUL byte, except .jsonl files."""
    for line in git("ls-tree", "-r", "-l", commit).splitlines():
        mode, _, _, size, path = line.split(maxsplit=4)
        if mode not in ("100644", "100755") or path.endswith(".jsonl") or int(size) >= 64 * 1024:
            continue
        data = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if "\0" not in text:
            yield path, text


def report_tracked_files(commit):
    """Send each tracked text file as answer text and as the arguments of one tool call, in fragments of seven characters."""
    streams = []
    for path, text in tracked_texts(commit):
        arguments = json.dumps({"path": path, "content": text}, ensure_ascii=False)
        for channel, sent in (("answer", text), ("arguments", arguments)):
            tokens = [sent[i:i + 7] for i in range(0, len(sent), 7)]
            streams.append({"name": path, "channel": channel, "tokens": tokens})
    cut = [(s, c) for s, c in zip(streams, replay(streams)) if c]
    print(f"Tracked text files at {git('rev-parse', '--short=8', commit).strip()}: {len(streams) // 2} files")
    for channel in ("answer", "arguments"):
        print(f"  {channel}: {sum(s['channel'] == channel for s, _ in cut)} cut")
    for stream, token in cut:
        print(f"  cut: {stream['channel']} {stream['name']} at fragment {token} of {len(stream['tokens'])}")


def report(title, streams):
    found = early = missed = healthy = false_alarms = 0
    off_waste = saved = 0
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
            saved += end - cut
        elif cut and cut <= onset:
            early += 1
            print(f"  early: {stream['name']} at {cut}, onset {onset}, end {end}")
        else:
            missed += 1
            print(f"  missed: {stream['name']} (onset {onset}, end {end})")
    loops = found + early + missed
    print(f"  Off: 0/{loops} loops found, {loops} misses, 0 early, 0/{healthy} healthy cut")
    print(f"  On: {found}/{loops} loops found, {missed} misses, {early} early, "
          f"{false_alarms}/{healthy} healthy cut ({100 * false_alarms / healthy:.2f}%)")
    if delays:
        print(f"  Tokens from onset to cut: median {statistics.median(delays):g}, "
              f"range {min(delays)} to {max(delays)}")
    print(f"  Paired wasted tokens: {off_waste} off, {off_waste - saved} on, {saved} saved")
    return false_alarms <= healthy * reference.MAX_FALSE_ALARM_RATE and saved > 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--fit-only", action="store_true")
    parser.add_argument("--tracked-files", metavar="COMMIT", help="replay healthy tracked text files instead of the archive")
    args = parser.parse_args()
    if args.tracked_files:
        report_tracked_files(args.tracked_files)
        return
    if args.archive is None:
        parser.error("give the archive folder or --tracked-files")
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
