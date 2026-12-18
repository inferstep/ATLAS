"""Producer/consumer drift check for the event protocol.

The 7 typed-envelope types on /events must agree between the proxy, the
packaged event format and the TUI.
"""

import re
from pathlib import Path

from atlas.events import EVENT_TYPES
from tests.contracts import go_source

REPO = Path(__file__).resolve().parents[3]


def test_envelope_types_agree_across_implementations():
    """The 7 typed-envelope types must match across the Go producer
    (services/proxy/internal/wire/events.go), the Go consumer
    (clients/tui/internal/proxyclient/chat.go), and the packaged event format."""
    go_src = (REPO / "services" / "proxy" / "internal" / "wire" / "events.go").read_text()
    go_types = set(re.findall(r'Evt\w+\s*=\s*"([a-z_]+)"', go_src))

    py_types = set(EVENT_TYPES)
    tui_src = go_source("clients/tui", "type Envelope struct")
    tui_types = set(re.findall(r'Evt\w+\s*=\s*"([a-z_]+)"', tui_src))

    assert go_types == py_types, (
        f"envelope types diverge: proxy {sorted(go_types)} vs "
        f"events.py {sorted(py_types)}")
    assert go_types == tui_types, (
        f"envelope types diverge: proxy {sorted(go_types)} vs "
        f"the TUI {sorted(tui_types)}")
