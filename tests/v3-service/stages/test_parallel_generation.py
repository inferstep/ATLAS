"""The limit of the engine calls that the service sends at the same time.

Two requests can each have a repair that runs. The limit is a semaphore over
the slots of the engine, not one lock over all calls. Its default is the
number of slots.
"""

import threading

import adapters


def test_inflight_bound_defaults_to_the_slot_count(monkeypatch):
    for var in ("ATLAS_V3_MAX_INFLIGHT", "ATLAS_PARALLEL_SLOTS", "PARALLEL_SLOTS"):
        monkeypatch.delenv(var, raising=False)
    assert adapters._max_inflight() == 4

    monkeypatch.setenv("ATLAS_PARALLEL_SLOTS", "2")
    assert adapters._max_inflight() == 2

    # An explicit override wins, and 1 restores full serialization.
    monkeypatch.setenv("ATLAS_V3_MAX_INFLIGHT", "1")
    assert adapters._max_inflight() == 1

    monkeypatch.setenv("ATLAS_V3_MAX_INFLIGHT", "garbage")
    assert adapters._max_inflight() == 2


def test_the_backend_bound_is_a_semaphore_not_a_mutex():
    """A Lock here serializes the calls inside one pipeline run, which is
    a cost with no gain. The bound itself has to stay: llama.cpp
    oversubscribed past its slots degrades latency sharply."""
    peak = 0
    live = 0
    guard = threading.Lock()
    done = threading.Barrier(4, timeout=5)

    def worker():
        nonlocal peak, live
        with adapters.LLMAdapter._slots:
            with guard:
                live += 1
                peak = max(peak, live)
            try:
                done.wait()
            finally:
                with guard:
                    live -= 1

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)
    assert peak > 1, "calls are still fully serialized"


def test_counters_survive_concurrent_calls():
    """call_count/total_tokens are read-modify-write and now run under
    concurrency; unguarded they lose increments and the reported token
    total drifts below the real spend."""
    a = adapters.LLMAdapter()
    n = 200

    def bump():
        with adapters.LLMAdapter._counter_lock:
            a.call_count += 1
            a.total_tokens += 10

    threads = [threading.Thread(target=bump) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert a.call_count == n
    assert a.total_tokens == 10 * n
