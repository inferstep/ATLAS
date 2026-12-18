"""The TUI survives its own commands.

test_tui_render.py proves that the binary starts and paints. This file sends
each command and each key of the TUI (Enter, Tab, PgUp and PgDn), and text
that is not a command.

What this asserts: each step repaints, and no step crashes or stops the
program. `/help`, an unknown command and text that is not a command must also
show their own note. The other steps are liveness checks, not behaviour checks.

Live-stack test: carries the integration marker, deselected by default.
The TUI runs against the endpoint, built from this checkout, with a fake engine.
"""
import re

import pytest

from tests.infrastructure.tui_screen import TuiScreen, build_endpoint, fake_engine, running_endpoint

KEY = "client-key-of-this-test"

# (label, keystrokes, regex the frame must match afterwards)
# /quit and /demo are not here: each one ends the screen.
STEPS = [
    ("/help", "/help\r", r"Ctrl\+C / Ctrl\+D"),
    ("/hide", "/hide events\r", r"."),
    ("/show", "/show all\r", r"."),
    # One help fits in the notes pane. With two, PgUp and PgDn have rows to scroll, so they repaint
    # without the blink of the cursor, which does not always come.
    ("/help again", "/help\r", r"."),
    # Tab moves PgUp and PgDn to the notes, which hold the help text. Its title shows the keys.
    ("tab", "\t", r"Notes · PgUp/PgDn"),
    ("pgup", "\x1b[5~", r"."),
    ("pgdown", "\x1b[6~", r"."),
    ("/copy", "/copy\r", r"."),
    ("/mouse", "/mouse\r", r"."),
    ("/nonsense", "/nonsense\r", r"unknown command"),
    ("text", "fix the bug\r", r"atlas connect"),
]


@pytest.fixture(scope="module")
def driven(tmp_path_factory):
    """Run the TUI, send every step, return {label: frame} plus liveness."""
    folder = tmp_path_factory.mktemp("commands")
    endpoint_binary = build_endpoint(folder)
    # The TUI runs in a folder of its own, so that no command can act on the repository that it tests.
    workdir = tmp_path_factory.mktemp("workdir")
    frames = {}
    with fake_engine() as engine_url, \
            running_endpoint(endpoint_binary, folder, engine_url, KEY) as endpoint_url, \
            TuiScreen(endpoint_url, KEY, cwd=workdir) as screen:
        screen.read(6)
        for label, keys, _ in STEPS:
            if screen.process.poll() is not None:
                break
            painted = len(screen.text)
            screen.press(keys)
            screen.read(2.5)
            frames[label] = screen.text[painted:]
        alive = screen.process.poll() is None
    return {"frames": frames, "alive": alive}


def test_every_command_repaints(driven):
    missing = [label for label, _, _ in STEPS
               if not driven["frames"].get(label)]
    assert not missing, f"no repaint after: {missing}"


def test_no_command_panics(driven):
    for label, frame in driven["frames"].items():
        assert "panic:" not in frame, f"Go panic after {label}"
        assert "goroutine " not in frame, f"Go stack trace after {label}"


def test_some_steps_render_their_note(driven):
    for label, _, want in STEPS:
        if want == r".":
            continue
        frame = driven["frames"].get(label, "")
        assert re.search(want, frame, re.I), f"{label} produced no matching content"


def test_tui_survives_the_whole_sequence(driven):
    assert driven["alive"], "the TUI exited partway through its own commands"
