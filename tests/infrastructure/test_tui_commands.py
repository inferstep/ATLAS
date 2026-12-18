"""The TUI survives its own command surface.

test_tui_render.py proves the binary starts and paints. It says nothing about
the 21 slash commands and 7 key handlers, which is most of what a user
actually touches — and a command that wedges the UI or panics would not show
up anywhere else.

What this asserts, precisely: every command repaints and none crashes or
hangs the program. `/help` and `/context` additionally have to produce their
own content. The rest are liveness checks, not behaviour checks — a command
that silently does the wrong thing still passes here.

Live-stack test: carries the integration marker, deselected by default.
The TUI runs against the endpoint, built from this checkout, with a fake engine.
"""
import re

import pytest

from tests.infrastructure.tui_screen import TuiScreen, build_endpoint, fake_engine, running_endpoint

KEY = "client-key-of-this-test"

# (label, keystrokes, regex the frame must match afterwards)
STEPS = [
    ("/help", "/help\r", r"help|command|/diff|/undo"),
    ("/context", "/context\r", r"context|token|ctx|model"),
    ("/show", "/show\r", r"."),
    ("/hide", "/hide\r", r"."),
    ("ctrl+t", "\x14", r"."),
    ("pgup", "\x1b[5~", r"."),
    ("pgdown", "\x1b[6~", r"."),
    ("/clear", "/clear\r", r"."),
    # Second wave. Excluded deliberately: /commit runs git, /demo spawns a
    # session, /quit exits, and /undo /redo /accept /deny mutate state — none
    # of which belong in an automated pass.
    ("/diff", "/diff\r", r"."),
    ("/copy", "/copy\r", r"."),
    ("/compact", "/compact\r", r"."),
    ("/mouse", "/mouse\r", r"."),
    ("/drop", "/drop\r", r"."),
    ("/review", "/review\r", r"."),
    ("/add", "/add\r", r"."),          # bare: should explain it needs a path
    ("/run", "/run\r", r"."),          # bare: should explain it needs a command
    ("/nonsense", "/nonsense\r", r"."),  # unknown command must not wedge it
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


def test_help_and_context_render_their_content(driven):
    for label, _, want in STEPS:
        if want == r".":
            continue
        frame = driven["frames"].get(label, "")
        assert re.search(want, frame, re.I), f"{label} produced no matching content"


def test_tui_survives_the_whole_sequence(driven):
    assert driven["alive"], "the TUI exited partway through its own commands"
