"""atlas-tui runs against the endpoint, paints its panes and shows the events of the endpoint.

The tests build the endpoint from this checkout, start it with a fake engine,
and run the real atlas-tui in a pseudo-terminal. The tests of /record and /chat
run the real `atlas record` and `atlas chat` of this checkout. No model and no
Docker. The job `proxy and TUI tests (no model)` builds clients/tui/atlas-tui first.
"""
import http.client
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from tests.infrastructure.tui_screen import REPO, TuiScreen, build_endpoint, fake_engine, running_endpoint

KEY = "client-key-of-this-test"


@pytest.fixture(scope="module")
def endpoint_binary(tmp_path_factory):
    return build_endpoint(tmp_path_factory.mktemp("endpoint"))


def checkout_atlas(folder: Path) -> Path:
    """Write into folder an atlas program that runs the atlas command of this checkout, and return it."""
    folder.mkdir()
    atlas = folder / "atlas"
    atlas.write_text(f'#!/bin/sh\nPYTHONPATH={shlex.quote(str(REPO))} exec {shlex.quote(sys.executable)} -m atlas "$@"\n')
    atlas.chmod(0o755)
    return atlas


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


def test_record_shows_the_lines_of_the_real_atlas_record(tmp_path):
    # One saved turn with each record type, in the home folder of this test.
    fixture = Path(__file__).resolve().parents[1] / "contracts" / "api" / "fixtures" / "debug-session.jsonl"
    session = tmp_path / ".local" / "share" / "atlas" / "sessions" / "session-a"
    session.mkdir(parents=True)
    (session / "record").write_text(fixture.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    atlas = checkout_atlas(tmp_path / "bin")
    extra_env = {"HOME": str(tmp_path), "PATH": f"{atlas.parent}{os.pathsep}{os.environ['PATH']}"}
    expected = subprocess.run([str(atlas), "record"], env=dict(os.environ, **extra_env), cwd=tmp_path,
                              capture_output=True, text=True, check=True).stdout.splitlines()
    assert expected[0].startswith("Turn req-1 (task-1, level 2)")
    assert len(expected) == 12

    with TuiScreen("http://127.0.0.1:9", KEY, cwd=tmp_path, extra_env=extra_env) as screen:
        # Enter goes as a key of its own: in the same read as the text, the input takes it as text.
        screen.press("/hide all")
        screen.read(0.5)
        screen.press("\r")
        screen.wait_for(r"all hidden", seconds=10)
        screen.press("/record")
        screen.read(0.5)
        screen.press("\r")
        # The program paints only the cells that change, so the test looks for the words of each line.
        for line in expected:
            screen.wait_for(r"\s+".join(re.escape(word) for word in line.split()), seconds=15)


def test_chat_shows_the_reply_and_the_lines_of_the_real_atlas_record(endpoint_binary, tmp_path):
    atlas = checkout_atlas(tmp_path / "bin")
    # The endpoint saves its turns under its HOME, and atlas record reads them there.
    extra_env = {"HOME": str(tmp_path), "PATH": f"{atlas.parent}{os.pathsep}{os.environ['PATH']}"}
    with fake_engine() as engine_url, \
            running_endpoint(endpoint_binary, tmp_path, engine_url, KEY) as endpoint_url, \
            TuiScreen(endpoint_url, KEY, cwd=tmp_path, extra_env=extra_env) as screen:
        screen.press("/hide all")
        screen.read(0.5)
        screen.press("\r")
        screen.wait_for(r"all hidden", seconds=10)
        screen.press("/chat Which color?")
        screen.read(0.5)
        screen.press("\r")
        screen.wait_for(r"Reply:\s+The\s+color\s+is\s+violet\.", seconds=60)
        screen.wait_for(r"Turn\s+\S+\s+\(", seconds=30)
        expected = subprocess.run([str(atlas), "record"], env=dict(os.environ, **extra_env), cwd=tmp_path,
                                  capture_output=True, text=True, check=True).stdout.splitlines()
        assert expected[0].startswith("Turn ")
        # The program paints only the cells that change, so the test looks for the words of each line.
        for line in expected:
            screen.wait_for(r"\s+".join(re.escape(word) for word in line.split()), seconds=5)
    assert KEY not in screen.text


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


def test_canary_must_fail():
    # Planted by scripts/canary.py for the canary pull request. Never merge it.
    assert 1 == 2, "canary: this test fails on purpose"
