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
from loop_text_check import LONG_TOKENS, first_fire, signals
from phase0_silent_replies import frames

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
        raise ValueError(
            "recording list differs from Appendix A of the historical report"
        )
    for path, digest in expected.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"recording digest mismatch for {path.name}")


def onset(tokens, start):
    """Return the number of tokens that end at or before the start character of the loop."""
    ends = list(itertools.accumulate(map(len, tokens)))
    return bisect.bisect_right(ends, start)


def label(stream):
    start = reference.loop_start(stream)
    return None if start is None else onset(stream["tokens"], start)


def check_excerpts(streams):
    by_name = {s["name"]: s for s in streams}
    for line in EXCERPTS.read_text(encoding="utf-8").splitlines():
        excerpt = json.loads(line)
        source = by_name[excerpt["source"]]
        tokens = excerpt["tokens"]
        if (
            source["tokens"][: len(tokens)] != tokens
            or len(source["tokens"]) != excerpt["recorded_tokens"]
            or label(source) != excerpt["tokens_before_loop"]
        ):
            raise ValueError(f"excerpt differs from recording: {source['name']}")


def replay(streams):
    """Return the first rejected token of each stream with the switch on."""
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        with (directory / "streams.jsonl").open("w", encoding="utf-8") as output:
            for stream in streams:
                row = {
                    "source": stream["name"],
                    "tokens": stream["tokens"],
                    "channel": stream.get("channel", "answer"),
                }
                print(json.dumps(row), file=output)
        subprocess.run(
            [
                "go",
                "test",
                "-count=1",
                "-run",
                "^TestPrivateLoopReplay$",
                "./internal/gates",
            ],
            cwd=PROXY,
            env={**os.environ, "ATLAS_LOOP_REPLAY": work},
            check=True,
        )
        rows = (directory / "cuts.tsv").read_text(encoding="utf-8").splitlines()
    if len(streams) != len(rows):
        raise ValueError("missing or extra replay result")
    cuts = []
    for stream, line in zip(streams, rows):
        name, off, on = line.split("\t")
        if name != stream["name"] or int(off) != 0:
            raise ValueError(
                f"unpaired input or unexpected cut with switch off: {name}"
            )
        cuts.append(int(on))
    return cuts


def measure(streams):
    for stream, cut in zip(streams, replay(streams)):
        stream["cut_token"] = cut
        stream["onset"] = label(stream)


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


def tracked_texts(commit):
    """Yield the path and text of each tracked UTF-8 file under 64 KiB with no NUL byte, except .jsonl files."""
    for line in git("ls-tree", "-r", "-l", commit).splitlines():
        mode, _, _, size, path = line.split(maxsplit=4)
        if (
            mode not in ("100644", "100755")
            or path.endswith(".jsonl")
            or int(size) >= 64 * 1024
        ):
            continue
        data = subprocess.run(
            ["git", "show", f"{commit}:{path}"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        ).stdout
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
            tokens = [sent[i : i + 7] for i in range(0, len(sent), 7)]
            streams.append({"name": path, "channel": channel, "tokens": tokens})
    cut = [(s, c) for s, c in zip(streams, replay(streams)) if c]
    print(
        f"Tracked text files at {git('rev-parse', '--short=8', commit).strip()}: {len(streams) // 2} files"
    )
    for channel in ("answer", "arguments"):
        print(f"  {channel}: {sum(s['channel'] == channel for s, _ in cut)} cut")
    for stream, token in cut:
        print(
            f"  cut: {stream['channel']} {stream['name']} at fragment {token} of {len(stream['tokens'])}"
        )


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
    print(
        f"  Off: 0/{loops} loops found, {loops} misses, 0 early, 0/{healthy} healthy cut"
    )
    print(
        f"  On: {found}/{loops} loops found, {missed} misses, {early} early, "
        f"{false_alarms}/{healthy} healthy cut ({100 * false_alarms / healthy:.2f}%)"
    )
    if delays:
        print(
            f"  Tokens from onset to cut: median {statistics.median(delays):g}, "
            f"range {min(delays)} to {max(delays)}"
        )
    print(
        f"  Paired wasted tokens: {off_waste} off, {off_waste - saved} on, {saved} saved"
    )
    return false_alarms <= healthy * reference.MAX_FALSE_ALARM_RATE and saved > 0


def add_delta(delta, answer, arguments):
    """Add the answer fragment and the argument fragment of each tool-call index of one stream delta."""
    if delta.get("content"):
        answer.append(delta["content"])
    for call in delta.get("tool_calls") or []:
        fragment = call.get("function", {}).get("arguments")
        if fragment:
            arguments.setdefault(call["index"], []).append(fragment)


def reply_streams(prefix, reply):
    """Yield the channel, name, fragments and finish reason of the answer and of each tool-call index of one reply."""
    answer, arguments, finish = [], {}, None
    for frame in frames(reply):
        for choice in frame.get("choices", []):
            add_delta(choice.get("delta", {}), answer, arguments)
            finish = choice.get("finish_reason") or finish
    if answer:
        yield "answer", f"{prefix}/answer", answer, finish
    for index in sorted(arguments):
        yield "arguments", f"{prefix}/arguments/{index}", arguments[index], finish


def record_streams(folder):
    """Yield the streams of each reply of one record folder: a row of requests/<run>.jsonl with completion tokens."""
    with (folder / "runs.jsonl").open(encoding="utf-8") as runs:
        run_names = [json.loads(line)["run"] for line in runs]
    for run in run_names:
        with (folder / "requests" / f"{run}.jsonl").open(encoding="utf-8") as rows:
            for number, line in enumerate(rows, 1):
                row = json.loads(line)
                if row.get("completion_tokens") is not None:
                    yield from reply_streams(f"{folder}/{run}/{number}", row["reply"])


def distinct_streams(folders):
    """Return the distinct answer and argument streams of the Phase 0 record folders, and the number of all streams.

    Streams with the same channel and text count one time; the first copy keeps its fragments. A stream is read when a
    copy ends at the output limit, or when the reference check fires on a stream of LONG_TOKENS fragments or more.
    """
    kept = {}
    total = 0
    for folder in sorted(folders, key=str):
        for channel, name, tokens, finish in record_streams(folder):
            total += 1
            new = {"name": name, "channel": channel, "tokens": tokens, "read": False}
            stream = kept.setdefault((channel, "".join(tokens)), new)
            stream["read"] = stream["read"] or finish == "length"
    streams = list(kept.values())
    for stream in [s for s in streams if len(s["tokens"]) >= LONG_TOKENS]:
        # The reference check: the setting of docs/reports/4.0/loop-text-check-replay.md.
        if first_fire(signals(stream["tokens"], 250), 3, 6):
            stream["read"] = True
    return streams, total


def write_phase0_streams(out, folders):
    streams, total = distinct_streams(folders)
    with out.open("w", encoding="utf-8") as output:
        for stream in streams:
            print(json.dumps(stream), file=output)
    fragments = sum(len(s["tokens"]) for s in streams)
    print(
        f"{total} streams, {len(streams)} distinct streams with {fragments} fragments"
    )
    for channel in ("answer", "arguments"):
        of_channel = [s for s in streams if s["channel"] == channel]
        print(
            f"  {channel}: {len(of_channel)} distinct, {sum(s['read'] for s in of_channel)} read"
        )
    print(f"SHA-256 of {out.name}: {hashlib.sha256(out.read_bytes()).hexdigest()}")


def label_onset(stream, row):
    """Return the onset of a read stream from its label row. Raise ValueError for a start that is not a position."""
    name = stream["name"]
    if not row["loop"]:
        if "start" not in row or row["start"] is not None:
            raise ValueError(f"healthy label of {name} must give start null")
        return None
    start = row.get("start")
    if start is None:
        raise ValueError(f"loop label of {name} has no start")
    if type(start) is not int:
        raise ValueError(
            f"loop label of {name} has a start that is not an integer: {start!r}"
        )
    length = sum(map(len, stream["tokens"]))
    if not 0 <= start < length:
        raise ValueError(
            f"loop label of {name} has start {start}, outside the text of {length} characters"
        )
    return onset(stream["tokens"], start)


def load_phase0(streams_file, labels_file):
    """Return the streams with the onset of each labeled loop. Each other stream is healthy."""
    streams = [
        json.loads(line)
        for line in streams_file.read_text(encoding="utf-8").splitlines()
    ]
    labels = [
        json.loads(line)
        for line in labels_file.read_text(encoding="utf-8").splitlines()
    ]
    rows = {row["name"]: row for row in labels}
    if sorted(row["name"] for row in labels) != sorted(
        s["name"] for s in streams if s["read"]
    ):
        raise ValueError("the labels file does not name each read stream one time")
    for stream in streams:
        row = rows.get(stream["name"])
        stream["onset"] = None if row is None else label_onset(stream, row)
    return streams


def report_phase0(streams):
    for stream, cut in zip(streams, replay(streams)):
        stream["cut_token"] = cut
    passed = report("All streams", streams)
    for channel in ("answer", "arguments"):
        report(f"Channel {channel}", [s for s in streams if s["channel"] == channel])
    print("\nCuts on streams outside the read set:")
    for stream in streams:
        if stream["cut_token"] and not stream["read"]:
            print(
                f"  {stream['channel']} {stream['name']} at {stream['cut_token']}/{len(stream['tokens'])}"
            )
    if not passed:
        raise SystemExit("The gate missed the decision rule on the Phase 0 streams.")


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def check_labels(streams_file, labels_file):
    """Check the valid and invalid label rows of load_phase0 on synthetic streams."""
    accents = ["éa", "b"]
    # Starts 0 and 2 give onsets 0 and 1. The healthy label and the unread stream give None.
    write_jsonl(
        streams_file,
        [
            {
                "name": "ok/start-0",
                "channel": "answer",
                "read": True,
                "tokens": accents,
            },
            {
                "name": "ok/start-2",
                "channel": "answer",
                "read": True,
                "tokens": accents,
            },
            {
                "name": "ok/healthy",
                "channel": "answer",
                "read": True,
                "tokens": accents,
            },
            {
                "name": "ok/unread",
                "channel": "answer",
                "read": False,
                "tokens": accents,
            },
        ],
    )
    write_jsonl(
        labels_file,
        [
            {"name": "ok/start-0", "loop": True, "start": 0},
            {"name": "ok/start-2", "loop": True, "start": 2},
            {"name": "ok/healthy", "loop": False, "start": None},
        ],
    )
    onsets = [s["onset"] for s in load_phase0(streams_file, labels_file)]
    assert onsets == [0, 1, None, None], onsets

    # Each invalid label raises ValueError that names the stream and the problem.
    write_jsonl(
        streams_file,
        [{"name": "bad/stream", "channel": "answer", "read": True, "tokens": accents}],
    )
    invalid = [
        ({"name": "bad/stream", "loop": True}, "has no start"),
        ({"name": "bad/stream", "loop": True, "start": None}, "has no start"),
        ({"name": "bad/stream", "loop": True, "start": -1}, "outside the text"),
        ({"name": "bad/stream", "loop": True, "start": 3}, "outside the text"),
        ({"name": "bad/stream", "loop": True, "start": 4}, "outside the text"),
        ({"name": "bad/stream", "loop": True, "start": 1.0}, "not an integer"),
        ({"name": "bad/stream", "loop": True, "start": "2"}, "not an integer"),
        ({"name": "bad/stream", "loop": True, "start": True}, "not an integer"),
        ({"name": "bad/stream", "loop": False, "start": 0}, "must give start null"),
        ({"name": "bad/stream", "loop": False}, "must give start null"),
    ]
    for row, reason in invalid:
        write_jsonl(labels_file, [row])
        try:
            load_phase0(streams_file, labels_file)
        except ValueError as error:
            assert "bad/stream" in str(error), str(error)
            assert reason in str(error), str(error)
        else:
            raise AssertionError(f"label was accepted: {row}")


def self_check():
    def reply(*deltas, finish):
        events = [{"choices": [{"delta": delta}]} for delta in deltas]
        events.append({"choices": [{"delta": {}, "finish_reason": finish}]})
        return (
            "\n".join("data: " + json.dumps(event) for event in events)
            + "\ndata: [DONE]"
        )

    def call(index, arguments):
        return {"tool_calls": [{"index": index, "function": {"arguments": arguments}}]}

    with tempfile.TemporaryDirectory() as work:
        first, second = Path(work, "one"), Path(work, "two")
        answer_and_calls = reply(
            {"reasoning_content": "Think first."},
            {"content": "Two "},
            {"content": "calls."},
            call(0, '{"path": '),
            call(1, '{"path": "b"}'),
            call(0, '"a"}'),
            finish="tool_calls",
        )
        rows = {
            first: [
                answer_and_calls,
                reply({"content": "Cut at the limit"}, finish="length"),
                reply({"reasoning_content": "Only thoughts."}, finish="stop"),
            ],
            second: [answer_and_calls],
        }
        for folder, replies in rows.items():
            (folder / "requests").mkdir(parents=True)
            (folder / "runs.jsonl").write_text(
                json.dumps({"run": "r1"}) + "\n", encoding="utf-8"
            )
            lines = [
                json.dumps({"completion_tokens": 9, "reply": text}) for text in replies
            ]
            (folder / "requests" / "r1.jsonl").write_text(
                "\n".join(lines) + "\n", encoding="utf-8"
            )
        streams, total = distinct_streams([second, first])
        # (a) three streams of one reply, (b) the copy in the second folder counts one time, (e) no reasoning stream.
        assert total == 7
        assert [(s["name"], s["channel"], s["read"]) for s in streams] == [
            (f"{first}/r1/1/answer", "answer", False),
            (f"{first}/r1/1/arguments/0", "arguments", False),
            (f"{first}/r1/1/arguments/1", "arguments", False),
            (f"{first}/r1/2/answer", "answer", True),  # (c) finish_reason "length"
        ]
        assert streams[1]["tokens"] == ['{"path": ', '"a"}']

        # (d) a labels row gives the onset that label() gives for the same start character.
        archive_stream = {
            "name": "38eaa0a/aoc_slope-rep1.jsonl/6",
            "cut": False,
            "tokens": ["ab"] * 100,
        }
        streams_file, labels_file = (
            Path(work, "streams.jsonl"),
            Path(work, "labels.jsonl"),
        )
        streams_file.write_text(
            json.dumps(dict(archive_stream, channel="answer", read=True)) + "\n",
            encoding="utf-8",
        )
        start = reference.READ_LOOPS[archive_stream["name"]]
        labels_file.write_text(
            json.dumps({"name": archive_stream["name"], "loop": True, "start": start})
            + "\n",
            encoding="utf-8",
        )
        assert (
            load_phase0(streams_file, labels_file)[0]["onset"]
            == label(archive_stream)
            == 42
        )

        check_labels(streams_file, labels_file)
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--fit-only", action="store_true")
    parser.add_argument(
        "--tracked-files",
        metavar="COMMIT",
        help="replay healthy tracked text files instead of the archive",
    )
    parser.add_argument(
        "--phase0-streams",
        nargs="+",
        type=Path,
        metavar="OUT FOLDER",
        help="write the distinct answer and argument streams of Phase 0 record folders to OUT",
    )
    parser.add_argument(
        "--phase0",
        nargs=2,
        type=Path,
        metavar=("STREAMS", "LABELS"),
        help="replay the Phase 0 streams one time with the labels of the read streams",
    )
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if args.phase0_streams:
        write_phase0_streams(args.phase0_streams[0], args.phase0_streams[1:])
        return
    if args.phase0:
        report_phase0(load_phase0(*args.phase0))
        return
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
    report(
        "Held out, text absent from fit",
        [s for s in held_out if "".join(s["tokens"]) not in fit_texts],
    )
    if not passed:
        raise SystemExit("The gate missed the held-out decision rule.")


if __name__ == "__main__":
    main()
