"""Read and write the event envelope from the packaged debug format.

The /events broker stays open across turns. Its payloads can carry stage
measurements or older producer-specific fields. The v3-service streams use a
separate stage/detail frame. The reader reports those frames as legacy.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from importlib.resources import files
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# Type registry — exhaustive list of legal envelope types
# ---------------------------------------------------------------------------

# Terminal outcomes carried by a `done` payload's optional `status` key. The
# proxy owns the vocabulary (services/proxy/internal/wire/); this is the consumer half.
TERMINAL_STATUSES = (
    "completed",
    "incomplete",
    "stopped",
    "timed_out",
    "failed",
)


def terminal_status(payload: dict | None) -> str:
    """Read a `done` payload's outcome, failing closed.

    Absent, malformed, or unrecognised becomes "incomplete". A run whose
    outcome cannot be named did not finish, and the one thing this must never
    do is let that read as "completed".
    """
    if not isinstance(payload, dict):
        return "incomplete"
    raw = payload.get("status")
    if isinstance(raw, str) and raw in TERMINAL_STATUSES:
        return raw
    return "incomplete"


_FORMAT = json.loads(files("atlas").joinpath("debug_format.schema.json").read_text(encoding="utf-8"))
_EVENT = _FORMAT["$defs"]["event"]
EVENT_TYPES = tuple(_EVENT["properties"]["type"]["enum"])


# ---------------------------------------------------------------------------
# Envelope dataclass
# ---------------------------------------------------------------------------

@dataclass
class Event:
    """One event from the broker, with the payload from its producer."""
    event_id: str
    timestamp: float
    type: str
    stage: str
    payload: Dict[str, Any] = field(default_factory=dict)
    duration_ms: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "event_id": self.event_id,
            "timestamp": self.timestamp,
            "type": self.type,
            "stage": self.stage,
            "payload": self.payload,
        }
        if self.duration_ms is not None:
            d["duration_ms"] = self.duration_ms
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"))


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class EventError(ValueError):
    """Base class for all envelope parsing errors."""


class LegacyEventError(EventError):
    """The blob looked like the legacy {stage, detail} shape, not an
    envelope. Callers can catch this to fall back to legacy handling."""


class SchemaError(EventError):
    """Envelope was malformed — missing required field, wrong type,
    unknown event_type, etc."""


# ---------------------------------------------------------------------------
# Producer helpers (used by tests and any Python producer; production
# emitters live in their own services)
# ---------------------------------------------------------------------------

def new_event_id() -> str:
    """Short, log-readable, session-unique. 8 hex chars from a uuid4 is
    enough — collision risk is negligible for any realistic stream."""
    return "evt_" + uuid.uuid4().hex[:8]


def make_event(type: str, stage: str, payload: Optional[Dict[str, Any]] = None,
                duration_ms: Optional[int] = None,
                timestamp: Optional[float] = None) -> Event:
    """Build a well-formed Event with sensible defaults.

    Validates `type` is one of EVENT_TYPES — catches typos at producer
    time rather than letting them through to the consumer.
    """
    if type not in EVENT_TYPES:
        raise SchemaError(f"unknown event type {type!r}; "
                          f"must be one of {EVENT_TYPES}")
    return Event(
        event_id=new_event_id(),
        timestamp=timestamp if timestamp is not None else time.time(),
        type=type,
        stage=stage,
        payload=payload or {},
        duration_ms=duration_ms,
    )


# ---------------------------------------------------------------------------
# Parser / validator
# ---------------------------------------------------------------------------

# v3-service legacy frames are {stage, detail} plus an optional "data" key
# when structured data rides along (services/v3-service/stage_telemetry.py emit()).
_LEGACY_KEYS = {"stage", "detail", "data"}


def _envelope_object(blob: Any) -> dict:
    """Decode one frame and identify the older stage/detail protocol."""
    if isinstance(blob, str):
        try:
            blob = json.loads(blob)
        except json.JSONDecodeError as e:
            raise SchemaError(f"not valid JSON: {e}") from e
    if not isinstance(blob, dict):
        raise SchemaError(f"envelope must be a JSON object, got {type(blob).__name__}")

    if "stage" in blob and blob.keys() <= _LEGACY_KEYS:
        raise LegacyEventError(
            f"blob is the legacy {{stage, detail}} shape, not an envelope: "
            f"{blob!r}. Opt into v2 events via the "
            f"Accept: application/json+envelope header.")

    return blob


def parse_envelope(blob: Any) -> Event:
    """Parse a JSON blob (str or dict) into an Event.

    Raises:
      LegacyEventError — the blob is the legacy {stage, detail} shape
      SchemaError       — the blob is malformed
    """
    blob = _envelope_object(blob)
    for key in _EVENT["required"]:
        if key not in blob:
            raise SchemaError(f"missing required field {key!r}")

    if blob["type"] not in EVENT_TYPES:
        raise SchemaError(f"unknown event type {blob['type']!r}; "
                          f"must be one of {EVENT_TYPES}")
    if not isinstance(blob["event_id"], str) or not blob["event_id"]:
        raise SchemaError("event_id must be a nonempty string")
    if not isinstance(blob["stage"], str):
        raise SchemaError("stage must be a string")
    if isinstance(blob["timestamp"], bool) or not isinstance(blob["timestamp"], (int, float)):
        raise SchemaError(f"timestamp must be a number, got "
                          f"{type(blob['timestamp']).__name__}")
    if not isinstance(blob["payload"], dict):
        raise SchemaError(f"payload must be an object, got "
                          f"{type(blob['payload']).__name__}")

    duration = blob.get("duration_ms")
    if duration is not None and (type(duration) is not int or duration < 0):
        raise SchemaError("duration_ms must be a nonnegative integer")

    return Event(
        event_id=blob["event_id"],
        timestamp=float(blob["timestamp"]),
        type=blob["type"],
        stage=blob["stage"],
        payload=blob["payload"],
        duration_ms=duration,
    )
