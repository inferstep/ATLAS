"""The parts of an install work together: the published port, the endpoint, the engine and the session store.

The job `Pipeline connections` starts the install with `atlas serve` and runs these tests against it. Only the
engine is fake: see tests/infrastructure/connections. The requests are those of a recorded OpenCode session.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from atlas import endpoint_key
from atlas.commands import connect

httpx = pytest.importorskip("httpx")

ROOT = Path(__file__).resolve().parents[2]
RECORDING = ROOT / "tests" / "conformance" / "opencode" / "2.2.7-two-tasks"
REQUESTS = [json.loads((RECORDING / name).read_text(encoding="utf-8")) for name in ("01.json", "02.json", "03.json", "04.json")]
# The text, the tool calls and the finish reason of the reply to 04.json.
LAST_REPLY = ("Your last response hit the output token limit", [], "stop")
# The folder of the session store in the endpoint's volume.
SESSIONS = "/data/endpoint/.local/share/atlas/sessions"


def compose(*arguments):
    """Run Docker Compose on the install and return what it prints."""
    done = subprocess.run(["docker", "compose", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout


def client():
    """An HTTP client with the address and the client key of the install, and the User-Agent of the recorded requests."""
    key = endpoint_key.read_key(endpoint_key.key_path(str(ROOT)))
    return httpx.Client(base_url=connect.connection_values(ROOT)[connect.BASE_URL],
                        headers={"Authorization": f"Bearer {key}", "User-Agent": "opencode/latest/2.2.7/cli"},
                        timeout=60, trust_env=False)


def streamed_reply(response):
    """The text, the tool calls and the finish reason in a complete event stream."""
    assert response.status_code == 200, response.text
    data = [line.removeprefix("data: ") for line in response.text.splitlines() if line.startswith("data: ")]
    assert data[-1] == "[DONE]", response.text
    choices = [choice for chunk in data[:-1] for choice in json.loads(chunk)["choices"]]
    text = "".join(choice["delta"].get("content") or "" for choice in choices)
    calls = [(call["id"], call["function"]["name"], call["function"]["arguments"])
             for choice in choices for call in choice["delta"].get("tool_calls", [])]
    (finish_reason,) = [choice["finish_reason"] for choice in choices if choice.get("finish_reason")]
    return text, calls, finish_reason


def saved_turns():
    """The turns in the session records of the endpoint container, in the order that cat prints them."""
    lines = compose("exec", "-T", "atlas-endpoint", "sh", "-c", f"cat {SESSIONS}/*/record").splitlines()
    return [json.loads(line) for line in lines]


def recorded_turns():
    """The turns in all session records, oldest first. Each one gives the outcome of its requests by request id."""
    turns = sorted(saved_turns(), key=lambda turn: (turn["span"]["ended_at"], turn["span"]["started_at"]))
    return [{event["payload"]["span"]["id"]: event["payload"]["outcome"] for event in turn["events"]
             if event["payload"].get("record_type") == "request"} for turn in turns]


def engine_bodies():
    """Each chat body that the fake engine received, oldest first."""
    return [json.loads(line) for line in compose("logs", "--no-log-prefix", "llama-server").splitlines()]


def doctor_checks():
    """Run `atlas doctor --json` in the install. Return its output and its checks by name."""
    doctor = subprocess.run([sys.executable, "-m", "atlas", "doctor", "--json"], cwd=ROOT, capture_output=True,
                            text=True, timeout=300, check=False)
    return doctor.stdout + doctor.stderr, {check["name"]: check for check in json.loads(doctor.stdout)["checks"]}


def test_a_recorded_session_goes_through_the_endpoint_to_the_engine_and_into_the_session_record():
    bodies_before = engine_bodies()

    with client() as http:
        models = http.get("/models").json()
        responses = [http.post("/chat/completions", json=request) for request in REQUESTS]

    # The client gets the context limit that the engine states in /props, and the four replies of the engine.
    assert models["data"][0]["meta"]["n_ctx"] == 32768
    assert [streamed_reply(response) for response in responses] == [
        ("", [("call_color", "read", '{"path":"color.txt"}'), ("call_shape", "read", '{"path":"shape.txt"}')], "tool_calls"),
        ("The color is", [], "length"),
        ("The color is violet. The shape is square.", [], "stop"),
        LAST_REPLY,
    ]
    # The tool calls of the first reply keep its turn open, so the second request is in the same turn.
    first, second, third, fourth = [response.headers["X-Request-ID"] for response in responses]
    assert recorded_turns()[-3:] == [{first: "complete", second: "complete"}, {third: "complete"}, {fourth: "complete"}]
    # The requests are one session and the engine of the install has two slots, so the endpoint asks for one slot each time.
    # An earlier session can hold slot 0, so the number is 0 or 1.
    bodies = engine_bodies()[len(bodies_before):]
    slot = bodies[0]["id_slot"]
    assert slot in (0, 1)
    assert bodies == [{**request, "id_slot": slot} for request in REQUESTS]
    # Masking counted the prompt tokens at the engine: the log has the count of the fake engine, 321 tokens.
    # The budget is the context limit of /props minus the 1024 output tokens that each recorded request asks for.
    endpoint_log = compose("logs", "atlas-endpoint")
    assert "stage=mask" in endpoint_log
    assert "outcome=unchanged compaction=false original=321 sent=0 budget=31744" in endpoint_log
    assert "level_down" not in endpoint_log


def test_without_the_engine_the_client_gets_an_error_and_after_its_start_the_reply():
    with client() as http:
        compose("stop", "--timeout", "1", "llama-server")
        try:
            refused = http.post("/chat/completions", json=REQUESTS[3])
        finally:
            compose("up", "-d", "--no-deps", "--no-build", "--wait", "llama-server")
        answered = http.post("/chat/completions", json=REQUESTS[3])

    assert refused.status_code == 502
    assert refused.headers["Content-Type"] == "application/json"
    assert refused.json()["error"]["type"] == "server_error"
    assert refused.json()["error"]["message"] == "The engine is unavailable."
    assert streamed_reply(answered) == LAST_REPLY
    assert recorded_turns()[-2:] == [{refused.headers["X-Request-ID"]: "engine_unavailable"},
                                     {answered.headers["X-Request-ID"]: "complete"}]


def test_a_session_store_that_cannot_be_written_does_not_change_the_reply():
    with client() as http:
        http.post("/chat/completions", json=REQUESTS[3])  # The first request makes the folder of the store.
        compose("exec", "-T", "atlas-endpoint", "sh", "-c", f"mv {SESSIONS} {SESSIONS}-aside && touch {SESSIONS}")
        try:
            without_store = http.post("/chat/completions", json=REQUESTS[3])
            checks_without_store = doctor_checks()[1]
        finally:
            compose("exec", "-T", "atlas-endpoint", "sh", "-c", f"rm {SESSIONS} && mv {SESSIONS}-aside {SESSIONS}")
        with_store = http.post("/chat/completions", json=REQUESTS[3])
    checks_with_store = doctor_checks()[1]

    assert streamed_reply(without_store) == LAST_REPLY
    assert f"store_off request_id={without_store.headers['X-Request-ID']}" in compose("logs", "atlas-endpoint")
    assert checks_without_store["session_store"]["status"] == "warn"
    assert "store_off" in checks_without_store["session_store"]["message"]
    assert streamed_reply(with_store) == LAST_REPLY
    assert recorded_turns()[-1] == {with_store.headers["X-Request-ID"]: "complete"}
    assert checks_with_store["session_store"]["status"] == "pass"


def test_atlas_doctor_passes_the_endpoint_checks_of_the_install():
    key = endpoint_key.read_key(endpoint_key.key_path(str(ROOT)))
    # `atlas serve` returns when the endpoint is ready. Docker can report a container as healthy some seconds later.
    compose("up", "-d", "--no-build", "--wait", "llama-server", "atlas-endpoint", "v3-service")

    output, checks = doctor_checks()

    # The exit code is not 0, because the fake engine has no model file.
    for name in ("container/llama-server", "container/atlas-endpoint", "container/v3-service", "endpoint_ready",
                 "endpoint_key", "health/v3", "session_store"):
        assert checks[name]["status"] == "pass", checks[name]
    assert key not in output


def test_atlas_record_shows_the_turns_that_the_endpoint_container_saved():
    with client() as http:
        request_id = http.post("/chat/completions", json=REQUESTS[3]).headers["X-Request-ID"]

    shown = subprocess.run([sys.executable, "-m", "atlas", "record", "--json"], cwd=ROOT, capture_output=True,
                           text=True, timeout=60, check=False)

    assert shown.returncode == 0, shown.stderr
    turns = json.loads(shown.stdout)
    # The command shows the session that saved a turn last: the session of the request above.
    assert turns[-1]["turn_id"] == request_id
    assert turns == [turn for turn in saved_turns() if turn["session_id"] == turns[-1]["session_id"]]
