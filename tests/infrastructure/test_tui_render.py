"""atlas-tui runs against the endpoint, paints its panes and shows the events of the endpoint.

The tests build the endpoint from this checkout, start it with a fake engine,
and run the real atlas-tui in a pseudo-terminal. No model and no Docker. The
job `proxy and TUI tests (no model)` builds clients/tui/atlas-tui first.
"""
import http.client
import json

import pytest

from tests.infrastructure.tui_screen import TuiScreen, build_endpoint, fake_engine, running_endpoint

KEY = "client-key-of-this-test"


@pytest.fixture(scope="module")
def endpoint_binary(tmp_path_factory):
    return build_endpoint(tmp_path_factory.mktemp("endpoint"))


def test_the_events_pane_shows_the_engine_stage_of_a_chat_request(endpoint_binary, tmp_path):
    with fake_engine() as engine_url, \
            running_endpoint(endpoint_binary, tmp_path, engine_url, KEY) as endpoint_url, \
            TuiScreen(endpoint_url, KEY, log=tmp_path / "tui.log") as screen:
        # The endpoint sends each event only to the streams that are open at that time.
        screen.wait_for(r"events: connected", seconds=15)

        connection = http.client.HTTPConnection(endpoint_url.removeprefix("http://"), timeout=10)
        connection.request("POST", "/v1/chat/completions", json.dumps({
            "model": "atlas", "stream": False,
            "messages": [{"role": "user", "content": "Which color?"}]}),
            {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
        reply = connection.getresponse()
        assert reply.status == 200, reply.read()

        screen.wait_for(r"stage_end\s+engine\s+✓", seconds=10)
    assert KEY not in screen.text
    assert KEY not in (tmp_path / "tui.log").read_text()


def test_without_a_key_the_tui_stops_before_it_paints():
    with TuiScreen("http://127.0.0.1:9", key=None) as screen:
        screen.read(5)
        assert screen.process.wait(timeout=5) != 0
    assert screen.text.strip() == ('atlas-tui: ATLAS_API_KEY is not set. '
                                   'Start it as: ATLAS_API_KEY="$(atlas key)" atlas-tui')


@pytest.fixture(scope="module")
def painted(endpoint_binary, tmp_path_factory) -> str:
    """Run the TUI against the endpoint for a few seconds and return what it painted."""
    folder = tmp_path_factory.mktemp("painted")
    with fake_engine() as engine_url, \
            running_endpoint(endpoint_binary, folder, engine_url, KEY) as endpoint_url, \
            TuiScreen(endpoint_url, KEY) as screen:
        screen.read(8)
    return screen.text


def test_tui_paints_a_frame(painted):
    assert len(painted) > 200, (
        f"TUI painted only {len(painted)} bytes — it likely exited immediately")


def test_tui_does_not_panic(painted):
    assert "panic:" not in painted, "Go panic in the TUI"
    assert "goroutine " not in painted, "Go stack trace in the TUI output"


def test_tui_reaches_the_endpoint(painted):
    assert "events: connected" in painted, "the event stream of the endpoint did not connect"


def test_tui_renders_its_input_affordances(painted):
    """The prompt line is the one element every frame carries."""
    assert "for command" in painted or "for help" in painted, (
        "no input affordance painted — the layout did not render")
