# Memory of the host prompt cache

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

The host prompt cache is a store of the engine (llama-server) in host memory.
When a slot changes to another prompt, the engine copies the old prompt state and its checkpoints into this store.
A session that returns can then load its state and does not process its prompt again.
A slot is one of the parallel places where the engine holds a prompt. A checkpoint is a saved copy of a part of the slot state.

The engine limits this store with `LLAMA_ARG_CACHE_RAM`, in MiB. The default is 8192. The value 0 turns the store off.
Before this work, the ATLAS launchers did not set this value, and the guides did not name the store.

This experiment selects the limit that the launchers ship.
**Result: the launchers ship the value 0.** See [the results](#the-results).

The question is: which limit stays inside the host memory that the documented minimum machine has, and does the store make a return faster?

## The rule

This section and [the method](#the-method) were committed before the first booking.

An arm is one engine with one value of `LLAMA_ARG_CACHE_RAM`. There are three arms: 0, 4096 and not set (the engine default of 8192).

**An arm fits** when it completes the load with no out-of-memory kill, no stop by the launcher and no request error.

**An arm has a gain** when the two lines are true against the arm with 0:

- Each return turn of part A processes less than half of the prompt tokens that the same turn processes in the arm with 0.
- The median time to the first token of the return turns is lower.

| Result | Decision |
|---|---|
| The arm with 0 does not fit | Ship no limit. The goal of this work is not reached. |
| The arm with 8192 fits | Keep the engine default. Change only the guides and the changelog. |
| The arm with 8192 does not fit, and the arm with 4096 fits and has a gain | Ship 4096 |
| Each other case | Ship 0 |

The rows apply from top to bottom. The shipped value does not change after the results are known.

**A void arm.** The launcher stops an engine when the available host memory falls below 768 MiB.
When the container then holds less than 8 GiB, other programs used the memory, and the arm is void.
A void arm gives no result. It runs one more time at most.

## The results

**Decision: the launchers ship `LLAMA_ARG_CACHE_RAM=0`.**
The engine default does not fit. The limit of 4096 fits and has no gain by the rule. The arm with 0 fits. This is the last row of the table.

| Arm | Booking | Start of the booking (UTC) | Start of the arm (UTC) | Fits | Gain |
|---|---|---|---|---|---|
| 0 | `gpu-82Z9SW` | December 16, 2026, 13:25:42 | 13:25:42 | Yes | Reference |
| 4096 | `gpu-82Z9SW` | December 16, 2026, 13:25:42 | 13:38:39 | Yes | No |
| Not set (8192), lost run | `gpu-82Z9SW` | December 16, 2026, 13:25:42 | 13:50:58 | No valid result | No valid result |
| Not set (8192) | `gpu-V2QEG3` | December 16, 2026, 15:40:28 | 15:40:28 | No | Does not apply |

The commit of the rule has the time 12:49:22 UTC on the same day, before the first booking.

**The engine default.** The launcher stopped the engine about 60 seconds after its start, in the fourth request of part B.
The available host memory was 506 MiB, and the container held 9,136 MiB of its 9,216 MiB. This is more than 8 GiB, so the arm is not void.
The request that then ran ended with no data.

**The limit of 4096.** Four of the six return turns processed 1,005 tokens. Turns 3 and 4 of session B processed the complete prompt.
Before these two turns the engine evicted the only other entry of the store to make room. One stored prompt of 24,015 to 27,015 tokens with its checkpoints used 1,336 to 2,982 MiB.
The first line of the gain is thus false. The median time to the first token was lower, 1.829 seconds beside 17.516 seconds.

### The memory

| Reading | 0 | 4096 | Not set (8192) |
|---|---:|---:|---:|
| Completed requests, of 68 | 68 | 68 | 11 |
| Highest `VmRSS` after the model load (MiB) | 2,556 | 5,879 | 9,673 |
| Highest `RssAnon` after the model load (MiB) | 1,751 | 5,145 | 8,900 |
| Highest `VmRSS` during the model load (MiB) | 7,168 | 7,168 | 7,169 |
| Peak memory of the container, `memory.peak` (MiB) | 3,180 | 7,407 | 9,136 |
| Out-of-memory kills | 0 | 0 | 0 |
| Lowest available host memory (MiB) | 7,252 | 4,050 | 506 |
| Host swap, pages in / out | 0 / 92 | 649 / 46,362 | 10,704 / 32,259 |
| Most checkpoints, slot 0 / slot 1 | 2 / 2 | 7 / 2 | 7 / 2 |
| Evicted cache entries | 0 | 61 | 1 |
| Skipped cache entries | 0 | 0 | 0 |

`VmRSS` can be higher than the memory of the container. The host already held pages of the model file, and the kernel does not count those pages for the container.
A page is 4 KiB. The swap counts are for the complete host.

### Part A, each turn

Turn 1 of each session is not a return turn.

| Turn | Prompt tokens | 0: processed | 0: first token (s) | 4096: processed | 4096: first token (s) | Not set: processed | Not set: first token (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A, turn 1 | 24,000 | 24,000 | 16.194 | 24,000 | 15.898 | 24,000 | 16.026 |
| B, turn 1 | 24,000 | 24,000 | 16.057 | 24,000 | 16.268 | 24,000 | 16.440 |
| A, turn 2 | 25,000 | 25,000 | 16.752 | 1,005 | 1.803 | 1,005 | 1.704 |
| B, turn 2 | 25,000 | 25,000 | 16.791 | 1,005 | 1.797 | 1,005 | 1.708 |
| A, turn 3 | 26,000 | 26,000 | 17.528 | 1,005 | 1.855 | 1,005 | 1.751 |
| B, turn 3 | 26,000 | 26,000 | 17.503 | 26,000 | 17.962 | 1,005 | 1.826 |
| A, turn 4 | 27,000 | 27,000 | 18.277 | 1,005 | 1.761 | 1,005 | 1.827 |
| B, turn 4 | 27,000 | 27,000 | 18.267 | 27,000 | 18.773 | 1,005 | 1.914 |

The median over the six return turns is 17.516 seconds with 0, 1.829 seconds with 4096 and 1.789 seconds with the engine default.

### Part B

With 0 and with 4096, each of the 60 requests processed its complete prompt: 924,000 tokens in each arm.
The store with the limit of 4096 gave no reuse here. It evicted 61 entries in the complete load.

### The start command

`/proc/1/cmdline` was the same in the three arms:

```text
/usr/local/bin/llama-server -m /models/gemma-4-12b-it-Q4_K_M.gguf -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /tmp/slots --ctx-checkpoints 8 --embeddings --pooling none --jinja
```

`/proc/1/environ` gave `LLAMA_ARG_CACHE_RAM=0` in the first arm, `LLAMA_ARG_CACHE_RAM=4096` in the second arm and no such variable in the third arm.
The engine build was `b1-1579b02` in each arm.

### The model test group with the final entrypoint

The booking `gpu-5FPJ9V` started on December 16, 2026 at 17:32:21 UTC and ended at 17:33:02 UTC.
The engine used the changed `services/inference/entrypoint-v3.1.sh` (SHA-256 `e741a38d8029b70feed7000fca0148f0aa8b2ac3cd940b7718bcaebfced2df5e`), the same image and the same model file.
The commands are those of [engine-conformance.md](engine-conformance.md). The test did not set `LLAMA_ARG_CACHE_RAM`.

- `/proc/1/environ` of the engine gave `LLAMA_ARG_CACHE_RAM=0`.
- All 37 tests passed, with no skipped test.
- `python scripts/tests_counted.py model` accepted the result file: "all 37 tests that need a running model server ran and passed".

### The raw readings

```json
{"setting": "0", "start": "2026-12-16T13:25:42Z", "available_before_mib": 9892, "error": null, "engine_settings": ["LLAMA_ARG_CACHE_RAM=0", "LLAMA_ARG_LOG_VERBOSITY=4"], "build": "b1-1579b02", "oom_killed": "false", "exit_code": "0", "most_checkpoints_by_slot": {"0": 2, "1": 2}, "evicted": 0, "skipped": 0, "checkpoint_mib": ["320.013"], "stop": null, "requests": 68, "swapped_in_pages": 0, "swapped_out_pages": 92, "highest_rss_mib": 2556, "highest_anon_mib": 1751, "cgroup_peak_mib": 3180, "oom_kill": 0, "lowest_available_mib": 7252}
{"setting": "4096", "start": "2026-12-16T13:38:39Z", "available_before_mib": 9888, "error": null, "engine_settings": ["LLAMA_ARG_CACHE_RAM=4096", "LLAMA_ARG_LOG_VERBOSITY=4"], "build": "b1-1579b02", "oom_killed": "false", "exit_code": "0", "most_checkpoints_by_slot": {"0": 7, "1": 2}, "evicted": 61, "skipped": 0, "checkpoint_mib": ["319.700", "320.013"], "stop": null, "requests": 68, "swapped_in_pages": 649, "swapped_out_pages": 46362, "highest_rss_mib": 5879, "highest_anon_mib": 5145, "cgroup_peak_mib": 7407, "oom_kill": 0, "lowest_available_mib": 4050}
{"setting": "unset", "start": "2026-12-16T15:40:28Z", "available_before_mib": 10143, "error": "ValueError('the reply has no timings: {}')", "engine_settings": ["LLAMA_ARG_LOG_VERBOSITY=4"], "build": "b1-1579b02", "oom_killed": "false", "exit_code": "137", "most_checkpoints_by_slot": {"0": 7, "1": 2}, "evicted": 1, "skipped": 0, "checkpoint_mib": ["319.700", "320.013"], "stop": "stopped", "requests": 11, "swapped_in_pages": 10704, "swapped_out_pages": 32259, "highest_rss_mib": 9673, "highest_anon_mib": 8900, "last_cgroup_mib": 9136, "cgroup_peak_mib": 9136, "oom_kill": 0, "lowest_available_mib": 506}
```

## What this result does not show

- The load has two slots of 32,768 tokens. Four slots and a Mac are not measured.
- With 0, no slot held more than two checkpoints. Eight checkpoints in each slot use more memory: see [the replay with eight checkpoints](prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget).
- The engine default was faster for a return in part A. The decision is about the host memory, and it has this cost: with 0, a session that returns after another session on the same slot processes its prompt again.
- In the nightly run of December 14, 2026, a V3 call took 41 seconds for each stream and the complete host stalled. The launchers then set no limit, so the engine used its default.
  That the store caused the stall is a hypothesis. This measurement does not test it, and the new value is not a proven repair.
  If a night with V3 calls stalls again with the new value, that result speaks against the hypothesis.

## The method

| Item | Value |
|---|---|
| Image | `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`, with its own entrypoint |
| Model file | The newest upload of Gemma 4 12B IT Q4_K_M, SHA-256 `0a270ec9fe6b34f4`... |
| Context | 65,536 tokens, two slots of 32,768 tokens |
| Container memory | `--memory 9g --memory-swap 9g` |
| Log level | `LLAMA_ARG_LOG_VERBOSITY=4`, so that the log shows each checkpoint |

The [registered artifacts](registered-artifacts.md) give the complete checksum of the model file.
The three arms differ only in `LLAMA_ARG_CACHE_RAM`. Each arm starts a new engine.

**The container limit.** [The operations guide](../../guides/OPERATIONS.md) leaves 9.86 GiB for the engine on the documented minimum host.
9 GiB is below that value. The limit also protects the shared development server: the kernel stops the engine and not another program.

**The load.** The prompts are text of the tracked documentation at commit `b639a0a3`. No private record is used.
Each request gives 16 tokens, with temperature 0 and seed 42. One request runs at a time.

- Part A measures the gain. Sessions A and B alternate on slot 0, four turns each, with 24,000, 25,000, 26,000 and 27,000 prompt tokens.
  Turns 2, 3 and 4 of each session are the return turns: six in each arm.
- Part B measures the growth. Six other sessions run, three on each slot. Each grows in ten steps of 2,800 tokens to 28,000 prompt tokens.

**The readings.** The launcher takes one sample each second. After the model load, it keeps the highest `VmRSS` and the highest `RssAnon` of the engine process.
`VmRSS` is all the memory that the process holds in RAM. `RssAnon` is the part that is not a file.
It also keeps the peak memory and the out-of-memory kills of the container, the lowest available host memory and the swap activity of the host.
From the engine log it counts the checkpoints of each slot, the evicted cache entries and the skipped cache entries.
An evicted entry leaves the store to make room. A skipped entry is larger than the limit, and the engine does not store it.

### The first booking and the lost arm

The first booking, `gpu-82Z9SW`, started on December 16, 2026 at 13:25:42 UTC. The arms with 0 and 4096 completed the load.

The arm with the engine default started at 13:50:58 UTC. Its engine was killed 108 seconds later, at 13:52:46 UTC.
Docker recorded two kill commands in that second and no out-of-memory event, and no other container started.
This agrees with a stop by the launcher at low host memory and then the removal of the container.
The load script had a fault: it did not handle a reply that ends with no data. It ended with an error before it saved the samples and the log of this arm.

The memory of the container at the stop is thus not known, and the rule cannot decide if the arm is void.
This case is not in the rule. The decision is to handle the arm as void: it runs one more time, in a second booking, and that run counts.
The results of the arms with 0 and 4096 were known at this decision. They stay, and these arms do not run again.

The script got three changes. It handles a reply with no data, it handles a cut reply, and it gives the last memory of the container.
The load, the limits and the rule did not change. The script [below](#the-load-script) is the changed script.

### The commands

```bash
git archive b639a0a3 docs | tar -xO --wildcards '*.md' > corpus.txt
python3 cache_memory.py corpus.txt records 0 4096 unset   # first booking
python3 cache_memory.py corpus.txt records-2 unset        # second booking
```

The SHA-256 of `corpus.txt` is `658b858ef05132d8f0642e8e3f52765b00026ceb6179bc662c490c8d96195cac`.

### The load script

`cache_memory.py` needs only the standard library of Python 3.9:

```python
"""Run one engine for each cache setting, send the same load to each, and record the memory.

Usage: cache_memory.py CORPUS_FILE RECORD_FOLDER SETTING...
A setting is a value of LLAMA_ARG_CACHE_RAM, or "unset" for the default of the engine.
"""
import http.client
import json
import pathlib
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request

IMAGE = "ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7"
MODEL_FOLDER = "/srv/atlas-models"
MODEL_FILE = "gemma-4-12b-it-Q4_K_M.gguf"
CONTAINER = "gf1166-engine"
URL = "http://127.0.0.1:18466"
START_ABOVE_MIB = 8960  # 8 GiB for the container and the 768 MiB that stay free
STOP_BELOW_MIB = 768
VOID_BELOW_MIB = 8192
SESSION_TOKENS = 28000


def docker(*arguments):
    result = subprocess.run(["docker", *arguments], capture_output=True, text=True, check=True)
    return result.stdout.strip()


def proc_fields(path):
    """Read a /proc file of "name value" lines as numbers."""
    fields = {}
    for line in pathlib.Path(path).read_text().splitlines():
        words = line.replace(":", " ").split()
        if len(words) > 1 and words[1].isdigit():
            fields[words[0]] = int(words[1])
    return fields


def available_mib():
    return proc_fields("/proc/meminfo")["MemAvailable"] // 1024


def start_engine(setting):
    cache = [] if setting == "unset" else ["-e", f"LLAMA_ARG_CACHE_RAM={setting}"]
    docker("run", "-d", "--name", CONTAINER, "--gpus", "all", "-p", "127.0.0.1:18466:8080",
           "--memory", "9g", "--memory-swap", "9g", "--ulimit", "memlock=-1",
           "-v", f"{MODEL_FOLDER}:/models:ro", "-e", f"MODEL_PATH=/models/{MODEL_FILE}",
           "-e", "CONTEXT_LENGTH=65536", "-e", "PARALLEL_SLOTS=2",
           "-e", "LLAMA_ARG_LOG_VERBOSITY=4", *cache, IMAGE)
    return int(docker("inspect", "-f", "{{.State.Pid}}", CONTAINER))


def sample_memory(pid, samples, state):
    """Take one sample each second until the engine ends. Stop the engine when the host is short of memory."""
    cgroup = pathlib.Path("/sys/fs/cgroup" + pathlib.Path(f"/proc/{pid}/cgroup").read_text().strip().split("::")[1])
    while True:
        try:
            status = proc_fields(f"/proc/{pid}/status")
            sample = {
                "time": time.time(), "part": state["part"],
                "rss_mib": status["VmRSS"] // 1024, "anon_mib": status["RssAnon"] // 1024,
                "cgroup_mib": int((cgroup / "memory.current").read_text()) // 1048576,
                "cgroup_peak_mib": int((cgroup / "memory.peak").read_text()) // 1048576,
                "oom_kill": proc_fields(cgroup / "memory.events")["oom_kill"],
                "available_mib": available_mib(),
            }
        except (OSError, KeyError):
            return  # the engine ended
        samples.append(sample)
        if sample["available_mib"] < STOP_BELOW_MIB:
            state["stop"] = "void" if sample["cgroup_mib"] < VOID_BELOW_MIB else "stopped"
            docker("kill", CONTAINER)
            return
        time.sleep(1)


def post(path, body):
    request = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(request, timeout=300)


def wait_for_engine():
    for _ in range(300):
        try:
            urllib.request.urlopen(URL + "/health", timeout=5)
            return
        except OSError:
            time.sleep(1)
    raise TimeoutError("the engine did not start in 300 tries")


def complete(session, slot, tokens):
    """Send one request and return its row: the processed and reused tokens and the time to the first token."""
    start = time.time()
    first_token = None
    event = {}
    body = {"prompt": tokens, "id_slot": slot, "cache_prompt": True, "stream": True,
            "n_predict": 16, "ignore_eos": True, "temperature": 0, "seed": 42}
    with post("/completion", body) as reply:
        for line in reply:
            if line.startswith(b"data: "):
                first_token = first_token or time.time()
                event = json.loads(line[6:])
    if "timings" not in event:
        raise ValueError(f"the reply has no timings: {event}")
    return {"session": session, "slot": slot, "prompt_tokens": len(tokens),
            "processed": event["timings"]["prompt_n"], "reused": event["timings"]["cache_n"],
            "generated": event["timings"]["predicted_n"], "first_token_s": round(first_token - start, 3)}


def send_load(corpus, rows, state):
    with post("/tokenize", {"content": corpus[:1200000], "parse_special": False}) as reply:
        tokens = json.load(reply)["tokens"]
    if len(tokens) < 8 * SESSION_TOKENS:
        raise ValueError(f"the corpus has only {len(tokens)} tokens")
    sessions = {name: tokens[i * SESSION_TOKENS:(i + 1) * SESSION_TOKENS] for i, name in enumerate("ABCDEFGH")}
    state["part"] = "A"
    for length in (24000, 25000, 26000, 27000):
        for name in "AB":
            rows.append({"part": "A", **complete(name, 0, sessions[name][:length])})
    state["part"] = "B"
    for step in range(1, 11):
        for slot, name in enumerate("CDEFGH"):
            rows.append({"part": "B", **complete(name, slot % 2, sessions[name][:2800 * step])})


def count_log_events(log):
    checkpoints = {"0": 0, "1": 0}
    for slot, count in re.findall(r"id +(\d+) .*created context checkpoint (\d+) of", log):
        checkpoints[slot] = max(checkpoints[slot], int(count))
    return {"most_checkpoints_by_slot": checkpoints,
            "evicted": log.count("removing oldest entry"),
            "skipped": log.count("exceeds cache size limit"),
            "checkpoint_mib": sorted(set(re.findall(r"created context checkpoint.*size = ([\d.]+) MiB", log)))}


def run_arm(setting, corpus, folder):
    if available_mib() < START_ABOVE_MIB:
        raise SystemExit(f"arm {setting} did not start: {available_mib()} MiB available")
    swap_before = proc_fields("/proc/vmstat")
    result = {"setting": setting, "start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "available_before_mib": available_mib(), "error": None}
    samples, rows, state = [], [], {"part": "load", "stop": None}
    try:
        pid = start_engine(setting)
        sampler = threading.Thread(target=sample_memory, args=(pid, samples, state))
        sampler.start()
        try:
            wait_for_engine()
            command = docker("exec", CONTAINER, "cat", "/proc/1/cmdline").replace("\0", " ")
            environment = docker("exec", CONTAINER, "cat", "/proc/1/environ").split("\0")
            result["command"] = command
            result["engine_settings"] = sorted(v for v in environment if v.startswith("LLAMA_ARG_"))
            with urllib.request.urlopen(URL + "/props", timeout=30) as reply:
                result["build"] = json.load(reply)["build_info"]
            send_load(corpus, rows, state)
        except (OSError, ValueError, http.client.HTTPException, subprocess.CalledProcessError) as error:
            result["error"] = repr(error)
        time.sleep(2)  # one more sample, and time for Docker to record an ended container
        result["oom_killed"] = docker("inspect", "-f", "{{.State.OOMKilled}}", CONTAINER)
        result["exit_code"] = docker("inspect", "-f", "{{.State.ExitCode}}", CONTAINER)
        log = subprocess.run(["docker", "logs", CONTAINER], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        docker("rm", "-f", CONTAINER)
        sampler.join()
    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)

    (folder / f"{setting}.log").write_text(log)
    swap_after = proc_fields("/proc/vmstat")
    loaded = [sample for sample in samples if sample["part"] != "load"]
    result.update(count_log_events(log), stop=state["stop"], requests=len(rows),
                  swapped_in_pages=swap_after["pswpin"] - swap_before["pswpin"],
                  swapped_out_pages=swap_after["pswpout"] - swap_before["pswpout"],
                  highest_rss_mib=max((s["rss_mib"] for s in loaded), default=None),
                  highest_anon_mib=max((s["anon_mib"] for s in loaded), default=None),
                  last_cgroup_mib=samples[-1]["cgroup_mib"],
                  cgroup_peak_mib=samples[-1]["cgroup_peak_mib"], oom_kill=samples[-1]["oom_kill"],
                  lowest_available_mib=min(s["available_mib"] for s in samples))
    (folder / f"{setting}.json").write_text(json.dumps({"result": result, "rows": rows, "samples": samples}, indent=1))
    print(json.dumps(result, indent=1), flush=True)
    for row in rows:
        print(json.dumps(row), flush=True)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # a stopped booking also removes the container
    corpus = pathlib.Path(sys.argv[1]).read_text()
    folder = pathlib.Path(sys.argv[2])
    folder.mkdir(parents=True)
    for setting in sys.argv[3:]:
        run_arm(setting, corpus, folder)


if __name__ == "__main__":
    main()
```
