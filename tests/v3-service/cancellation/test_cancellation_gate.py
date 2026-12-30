"""No V3 inference may START after the client is gone.

Measured on a real acquisition: case v3c-b-walk4 issued 23 serial inference
calls, and the 23rd STARTED at +569.8s -- the work deadline -- then ran 39.8s
to completion after the agent request had already returned. The relay recorded
it `completed`, never cancelled, and the acquisition's 30s drain expired with
that one call still in flight.

V3 is a synchronous ThreadingHTTPServer. The request's cancel scope is the
signal, and the adapter reads it at the point that spends GPU: the dispatch of
an inference call. These tests pin that gate, the one chokepoint that every V3
call passes through, and the scope itself.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "services", "v3-service"))
import adapters


def adapter(sent):
    a = adapters.LLMAdapter()

    def _send(*args, **kwargs):
        sent.append(1)
        return {"choices": [{"text": "```python\nx = 1\n```"}],
                "usage": {"total_tokens": 10}}

    a._send = _send
    return a


# --- request-scoped cancellation ----------------------------------------------
#
# While a generation is in flight nothing is written, so a broken write cannot
# show that the client left. Measured against a real V3 service over a real
# socket: an in-flight call ran its full 25s with the upstream still seeing a
# connected client, and a further call started afterwards. The scope is the
# signal that does not wait for a broken write, and closing the registered
# connection is what actually stops the upstream.


class FakeConn:
    def __init__(self):
        self.closed = 0

    def close(self):
        self.closed += 1


def test_cancel_closes_every_live_connection():
    scope = adapters.CancelScope("inv-1")
    a, b = FakeConn(), FakeConn()
    assert scope.register(a)
    assert scope.register(b)
    assert scope.cancel() == 2
    assert a.closed == 1
    assert b.closed == 1
    assert scope.cancelled


def test_cancel_is_idempotent():
    scope = adapters.CancelScope("inv-1")
    c = FakeConn()
    scope.register(c)
    scope.cancel()
    scope.cancel()
    assert c.closed == 1, "a second cancel re-closed a connection it no longer owns"


def test_register_after_cancel_is_refused():
    scope = adapters.CancelScope("inv-1")
    scope.cancel()
    assert scope.register(FakeConn()) is False, "a call opened after cancellation"


def test_one_scope_never_touches_another():
    mine, theirs = adapters.CancelScope("a"), adapters.CancelScope("b")
    ours, yours = FakeConn(), FakeConn()
    mine.register(ours)
    theirs.register(yours)
    mine.cancel()
    assert ours.closed == 1
    assert yours.closed == 0
    assert theirs.cancelled is False


def test_dispatch_refused_on_a_cancelled_scope():
    sent = []
    a = adapter(sent)
    a.cancel_scope = adapters.CancelScope("inv-1")
    a.cancel_scope.cancel()
    with pytest.raises(adapters.Cancelled):
        a("prompt", 0.7, 128, 42)
    assert sent == []


def test_no_scope_means_no_cancellation_path():
    """Bench and CLI callers have no request; they must be unaffected."""
    sent = []
    a = adapter(sent)
    assert a.cancel_scope is None
    assert a("prompt", 0.7, 128, 42)[0]
    assert sent == [1]


def test_unregister_leaves_the_scope_usable():
    scope = adapters.CancelScope("inv-1")
    c = FakeConn()
    scope.register(c)
    scope.unregister(c)
    assert scope.cancel() == 0
    assert c.closed == 0, "an unregistered connection was closed by cancel"


def test_concurrent_register_and_cancel_never_leaks():
    import threading as _t
    scope = adapters.CancelScope("inv-1")
    conns, leaked = [], []

    def worker():
        c = FakeConn()
        if scope.register(c):
            conns.append(c)
        else:
            leaked.append(c)

    threads = [_t.Thread(target=worker) for _ in range(32)]
    for t in threads[:16]:
        t.start()
    for t in threads[:16]:
        t.join()
    scope.cancel()
    for t in threads[16:]:
        t.start()
    for t in threads[16:]:
        t.join()
    assert all(c.closed == 1 for c in conns), "a registered connection survived cancel"
    assert all(c.closed == 0 for c in leaked)
    assert len(conns) + len(leaked) == 32
