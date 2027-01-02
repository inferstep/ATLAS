"""structured_log.py of the V3 service gives each record its format and its request ID."""

import asyncio
import importlib.util
import json
import logging

from tests.contracts import REPO


def _load():
    spec = importlib.util.spec_from_file_location("structured_log_under_test", REPO / "services" / "v3-service" / "structured_log.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_request_id_roundtrip():
    m = _load()
    m.set_request_id("req-abc")
    assert m.get_request_id() == "req-abc"
    m.set_request_id("")
    assert m.get_request_id() == ""


def test_json_formatter_shape():
    m = _load()
    m.set_request_id("req-json")
    rec = logging.LogRecord("n", logging.INFO, "f", 1, "hello", None, None)
    d = json.loads(m.JsonFormatter("svc").format(rec))
    assert d["service"] == "svc"
    assert d["level"] == "INFO"
    assert d["msg"] == "hello"
    assert d["request_id"] == "req-json"
    m.set_request_id("")


def test_request_id_isolated_across_async_tasks():
    """Concurrent async tasks must not see each other's request id — the
    reason this uses contextvars, not threading.local (which would bleed
    between interleaved requests on one event-loop thread)."""
    m = _load()
    seen = {}

    async def worker(name):
        m.set_request_id(f"req-{name}")
        await asyncio.sleep(0)          # yield: another task runs here
        await asyncio.sleep(0)
        seen[name] = m.get_request_id()  # must still be our own id

    async def run():
        await asyncio.gather(*(worker(n) for n in ("a", "b", "c", "d")))

    asyncio.run(run())
    assert seen == {"a": "req-a", "b": "req-b", "c": "req-c", "d": "req-d"}, seen
