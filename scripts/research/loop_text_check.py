"""Replay of a plain text check for the loop detector on recorded model streams. CPU only, standard library only.

Question: with a false-alarm rate of 1 % or lower, how many loops does a plain text check find, and how early?

A stream is the text of the llm_token events between one llm_call_start and its llm_call_end.
After each token the check reads the tail of the stream (its last characters) and computes two signals:
  ratio     the length of the tail divided by the length of its zlib compression. Repeated text compresses well.
  repeats   the number of sequences of SEQUENCE_WORDS words in the tail that are also earlier in the tail.
The check fires at the first token where one signal is at or above its limit.

Labels: a loop is a stream that the recorded detector cut (a content_loop_cut event), or a stream in READ_LOOPS,
unless it is in NOT_LOOPS. The reading criterion is in services/proxy/internal/gates/testdata/loops/README.md.
A loop is found only if the check fires at or after the start of the loop. A fire before it is an early fire.
The size of the tail and the two limits are set on the runs of FIT_RUNS. The result is reported on the other runs.

Usage: python3 scripts/research/loop_text_check.py <folder>      (the folder has one folder for each run, with one .jsonl file for each session)
       python3 scripts/research/loop_text_check.py --self-check
"""
import bisect
import glob
import itertools
import json
import os
import statistics
import sys
import zlib

TAIL_SIZES = (250, 500, 1000)   # characters
MIN_CHARS = 200                 # no check on a shorter stream: the signals of a short text mean nothing
SEQUENCE_WORDS = 4
PROBE_CHARS = 48                # the recorded detector looked for repeats of the last 48 characters
LONG_TOKENS = 700               # each stream of this length or more with no cut was read (see docs/reports/4.0/loop-text-check-replay.md)

FIT_RUNS = ("38eaa0a", "66c61a0", "84296fd", "9756223")     # the first four run names in sorted order
MAX_FALSE_ALARM_RATE = 0.01
FALSE_ALARM = "false alarm"
RATIO_LIMITS = [n / 4 for n in range(8, 41)]                # 2.0 to 10.0
REPEAT_LIMITS = list(range(4, 61, 2))

# Loop starts found by reading. The key is "run/session file/number of the stream in the file". The value is
# the character where the first repeated copy starts. A cut stream that is not here starts at repeat_start().
# docs/reports/4.0/loop-text-check-replay.md and loop-gate-replay.md list each one.
READ_LOOPS = {
    "38eaa0a/aoc_slope-rep1.jsonl/6": 84,   # no cut: counts line numbers ("92..", "93..") to the token limit
    "38eaa0a/aoc_slope-rep1.jsonl/7": 84,   # no cut: the same text, ended by the time limit
    "38eaa0a/bugfind_tiebreak-rep1.jsonl/10": 6400,     # the filler run starts 9 copies before the run of the detector
    "84296fd/smallrung_toml-rep2.jsonl/5": 7699,        # the second restarted branch is the first exact copy of a branch
}

# Cut streams that repeat nothing before their recorded end. Each one writes one branch for each language of a list.
NOT_LOOPS = {
    "66c61a0/smallrung_toml-rep1.jsonl/5",      # ten different languages, cut at the tenth (the public long edit)
    "66c61a0/smallrung_toml-rep1.jsonl/6",      # the same ten languages
    "66c61a0/smallrung_toml-rep1.jsonl/7",      # the same ten languages
    "66c61a0/smallrung_toml-rep2.jsonl/5",      # eleven different languages, cut at the eleventh
    "66c61a0/smallrung_toml-rep2.jsonl/6",      # the same eleven languages
    "a1e2a00/smallrung_toml-rep2.jsonl/5",      # the text of 66c61a0/smallrung_toml-rep2.jsonl/5
    "a1e2a00/smallrung_toml-rep2.jsonl/6",      # the text of 66c61a0/smallrung_toml-rep2.jsonl/6
}


def load_streams(folder):
    """Return one record for each model stream of each .jsonl file below the folder."""
    streams = []
    for path in sorted(glob.glob(os.path.join(folder, "*", "*.jsonl"))):
        run, session = path.split(os.sep)[-2:]
        number = 0
        stream = None
        with open(path, encoding="utf-8") as handle:
            events = [json.loads(line) for line in handle]
        for event in events:
            kind = event["type"]
            if kind == "llm_call_start":
                number += 1
                stream = {"run": run, "name": f"{run}/{session}/{number}", "tokens": [], "times": [], "cut": False}
            elif stream is None:
                continue
            elif kind == "llm_token":
                stream["tokens"].append(event["data"]["text"])
                stream["times"].append(event.get("_t"))
            elif kind == "content_loop_cut":
                stream["cut"] = True
            elif kind == "llm_call_end":
                streams.append(stream)
                stream = None
    return streams


def count_repeats(tail):
    """Count the word sequences of the tail that are also earlier in the tail."""
    words = tail.split()
    sequences = [tuple(words[i:i + SEQUENCE_WORDS]) for i in range(len(words) - SEQUENCE_WORDS + 1)]
    return len(sequences) - len(set(sequences))


def signals(tokens, tail_chars):
    """Return (ratio, repeats) after each token. Both are 0 while the stream is shorter than MIN_CHARS."""
    result = []
    text = ""
    for token in tokens:
        text += token
        if len(text) < MIN_CHARS:
            result.append((0.0, 0))
            continue
        tail = text[-tail_chars:]
        packed = zlib.compress(tail.encode("utf-8"))
        result.append((len(tail.encode("utf-8")) / len(packed), count_repeats(tail)))
    return result


def first_fire(stream_signals, ratio_limit, repeat_limit):
    """Return the number of tokens at which the check fires (1 is the first token), or None."""
    for index, (ratio, repeats) in enumerate(stream_signals):
        if ratio >= ratio_limit or repeats >= repeat_limit:
            return index + 1
    return None


def repeat_start(text):
    """Return the character where the first repeated copy of the last repeated run begins.

    From the start of the run to its end, the text has one period. The first period is the unit, not a repeat.
    """
    earlier = text.rfind(text[-PROBE_CHARS:], 0, len(text) - 1)
    if earlier < 0:
        return len(text)
    period = len(text) - PROBE_CHARS - earlier
    start = len(text) - period
    while start > 0 and text[start - 1] == text[start - 1 + period]:
        start -= 1
    return start + period


def loop_start(stream):
    """Return the character where the loop of a stream starts, or None for a stream with no loop."""
    name = stream["name"]
    if name in NOT_LOOPS or not (stream["cut"] or name in READ_LOOPS):
        return None
    return READ_LOOPS.get(name, repeat_start("".join(stream["tokens"])))


def prepare(stream):
    """Add the text, the signals for each tail size and the label to one stream."""
    text = "".join(stream["tokens"])
    stream["text"] = text
    stream["signals"] = {size: signals(stream["tokens"], size) for size in TAIL_SIZES}
    start = loop_start(stream)
    stream["loop"] = start is not None
    if start is not None:
        ends = list(itertools.accumulate(len(token) for token in stream["tokens"]))
        # The number of tokens that end before the loop starts.
        stream["tokens_before_loop"] = bisect.bisect_right(ends, start)


def outcome(stream, setting):
    """Return (kind, fire) for one stream. The kind is found, early, missed, false alarm or quiet."""
    tail_chars, ratio_limit, repeat_limit = setting
    fire = first_fire(stream["signals"][tail_chars], ratio_limit, repeat_limit)
    if not stream["loop"]:
        return ("quiet" if fire is None else FALSE_ALARM), fire
    if fire is None:
        return "missed", fire
    return ("found" if fire > stream["tokens_before_loop"] else "early"), fire


def set_limits(streams):
    """Return the setting (tail size, ratio limit, repeat limit) that finds the most loops on these streams.

    A setting is allowed only if its false-alarm rate is at or below the maximum.
    Between equal settings, the lower median of tokens from the loop start to the fire wins, then the lower values.
    """
    allowed = int(MAX_FALSE_ALARM_RATE * sum(1 for s in streams if not s["loop"]))
    best = None
    for setting in itertools.product(TAIL_SIZES, RATIO_LIMITS, REPEAT_LIMITS):
        results = [(stream, *outcome(stream, setting)) for stream in streams]
        delays = [fire - stream["tokens_before_loop"] for stream, kind, fire in results if kind == "found"]
        false_alarms = sum(1 for _, kind, _ in results if kind == FALSE_ALARM)
        if false_alarms > allowed or not delays:
            continue
        rank = (-len(delays), statistics.median(delays), setting)
        if best is None or rank < best:
            best = rank
    if best is None:
        sys.exit("no setting finds a loop with a false-alarm rate at or below the maximum")
    return best[2]


def spread(values):
    if not values:
        return "none"
    return f"median {statistics.median(values):g}, range {min(values):g} to {max(values):g}"


def texts(streams):
    """Return the number of different texts. A run often repeats a stream of an earlier run letter for letter."""
    return len({stream["text"] for stream in streams})


def report(title, streams, setting):
    kinds = {}
    for stream in streams:
        kind, fire = outcome(stream, setting)
        kinds.setdefault(kind, []).append((stream, fire))
    loops = [s for s in streams if s["loop"]]
    others = [s for s in streams if not s["loop"]]
    found = kinds.get("found", [])
    false_alarms = kinds.get(FALSE_ALARM, [])
    print(f"\n{title}: {len(streams)} streams, {len(loops)} loops ({texts(loops)} different texts), "
          f"{len(others)} streams with no loop ({texts(others)} different texts)")
    print(f"  loops found: {len(found)} of {len(loops)} ({texts(s for s, _ in found)} of {texts(loops)} texts)")
    print(f"  false alarms: {len(false_alarms)} of {len(others)} ({100 * len(false_alarms) / len(others):.2f} %, "
          f"{texts(s for s, _ in false_alarms)} texts)")
    for kind in (FALSE_ALARM, "early", "missed"):
        for stream, fire in kinds.get(kind, []):
            print(f"    {kind}: {stream['name']} ({len(stream['tokens'])} tokens, fire at token {fire})")
    print(f"  tokens from the start of the stream to the fire: {spread([fire for _, fire in found])}")
    report_delay(found)


def report_delay(found):
    """Print the delay from the start of the loop: the check against the recorded detector."""
    cut = [(stream, fire) for stream, fire in found if stream["cut"]]
    timed = [(stream, fire) for stream, fire in cut if stream["times"][0] is not None]
    check_tokens = [fire - s["tokens_before_loop"] for s, fire in cut]
    detector_tokens = [len(s["tokens"]) - s["tokens_before_loop"] for s, _ in cut]
    # The time of the last token before the loop is the start of the clock.
    check_seconds = [round(s["times"][fire - 1] - s["times"][max(s["tokens_before_loop"] - 1, 0)], 1) for s, fire in timed]
    detector_seconds = [round(s["times"][-1] - s["times"][max(s["tokens_before_loop"] - 1, 0)], 1) for s, _ in timed]
    print(f"  delay from the start of the loop, on the {len(cut)} found loops with a recorded cut:")
    print(f"    tokens, the check: {spread(check_tokens)}")
    print(f"    tokens, the recorded detector: {spread(detector_tokens)}")
    print(f"    seconds ({len(timed)} loops have times), the check: {spread(check_seconds)}")
    print(f"    seconds ({len(timed)} loops have times), the recorded detector: {spread(detector_seconds)}")


def self_check():
    loop = "import sys; " + "print(sys.path)  # the search path\n" * 60
    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        code = handle.read()[:6000]
    assert first_fire(signals(list(loop), 500), 6.0, 60) is not None, "a made loop must fire"
    assert first_fire(signals(list(code), 500), 6.0, 60) is None, "normal code must not fire"
    assert count_repeats("a b c d a b c d") == 1
    assert repeat_start(loop) == loop.index("print", loop.index("print") + 1)
    print("self-check passed")


def main():
    if sys.argv[1:] == ["--self-check"]:
        self_check()
        return
    streams = load_streams(sys.argv[1])
    for stream in streams:
        prepare(stream)
    fit = [s for s in streams if s["run"] in FIT_RUNS]
    test = [s for s in streams if s["run"] not in FIT_RUNS]
    cuts = sum(1 for s in streams if s["cut"])
    print(f"{len(streams)} streams in {len({s['run'] for s in streams})} runs, {cuts} with a recorded cut")
    setting = set_limits(fit)
    print(f"set on the runs {', '.join(FIT_RUNS)}: tail {setting[0]} characters, ratio {setting[1]:g}, repeats {setting[2]}")
    report("Fit runs (the limits were set here)", fit, setting)
    report("Test runs (the limits were not set here)", test, setting)
    fit_texts = {s["text"] for s in fit}
    report("Test runs, only the streams with a text that is not in the fit runs",
           [s for s in test if s["text"] not in fit_texts], setting)
    for stream in streams:
        if len(stream["tokens"]) >= LONG_TOKENS and not stream["cut"]:
            print(f"long stream with no cut: {stream['name']} ({len(stream['tokens'])} tokens)")


if __name__ == "__main__":
    main()
