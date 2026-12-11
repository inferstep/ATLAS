"""Check the E-1 sampling, measurements and public records with synthetic inputs."""

import json
import sys
from threading import Barrier

import pytest

from scripts.eval import experiment_e1 as e1


def test_select_in_manifest_and_request_order():
    sessions = [[(run, turn) for turn in range(9 if run % 2 == 0 else 13)] for run in range(50)]
    flat = [body for session in sessions for body in session]

    requests, selected = e1.select(sessions)

    assert requests == [flat[i * 550 // 200] for i in range(200)]
    assert selected == [sessions[i][:10] for i in (1, 11, 21, 31, 41)]
    assert e1.select(sessions) == (requests, selected)


@pytest.mark.parametrize(("name", "arguments", "expected"), [
    ("paint", '{"shade":"red"}', e1.VALID),
    ("paint", '{"shade":', e1.MALFORMED),
    ("paint", '{}', e1.MALFORMED),
    ("paint", '{"shade":3}', e1.MALFORMED),
    ("unknown", '{"shade":"red"}', e1.MALFORMED),
    ("paint", '{"shade":"red","extra":true}', e1.MALFORMED),
])
def test_tool_call(name, arguments, expected):
    schemas = {"paint": {"type": "object", "properties": {"shade": {"type": "string"}},
                         "required": ["shade"], "additionalProperties": False}}
    call = {"type": "function", "function": {"name": name, "arguments": arguments}}
    reply = {"choices": [{"message": {"tool_calls": [call]}}]}

    assert e1.classify(reply, schemas) == expected


def test_text_only():
    reply = {"choices": [{"message": {"content": "Finished."}}]}

    assert e1.classify(reply, {}) == e1.TEXT_ONLY


def test_recorded_schema_constraints():
    schema = {"type": "array", "minItems": 1, "items": {"type": "object", "required": ["n", "s"],
              "properties": {"n": {"type": "integer", "exclusiveMinimum": 0, "minimum": 0, "maximum": 3},
                             "s": {"type": "string", "minLength": 2, "enum": ["aa", "ab", "b"], "pattern": "b"}}}}

    e1.check_schema(schema)

    assert e1.matches([{"n": 1, "s": "ab"}], schema)
    for number in (False, 0, 1.5, 4):
        assert not e1.matches([{"n": number, "s": "ab"}], schema)
    for string in ("aa", "bb", "b"):
        assert not e1.matches([{"n": 2, "s": string}], schema)
    assert not e1.matches([], schema)
    with pytest.raises(ValueError, match="Unsupported"):
        e1.check_schema({"type": "array", "items": {"type": "string", "const": "x"}})


@pytest.mark.parametrize(("timings", "counts"), [
    ({"prompt_n": 7, "cache_n": 2}, {"prompt_tokens": 10, "prompt_n": 7, "cache_n": 2, "reused": 2}),
    ({"prompt_n": 7}, {"prompt_tokens": 10, "prompt_n": 7, "reused": 3}),
    ({"prompt_n": 11}, {"prompt_tokens": 10, "prompt_n": 11, "reused": 0}),
])
def test_cache_counts(timings, counts):
    reply = {"usage": {"prompt_tokens": 10}, "timings": timings}

    assert e1.cache_counts(reply) == counts


def test_public_records_and_render(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "private"
    (folder / "requests").mkdir(parents=True)
    records = tmp_path / "public"
    records.mkdir()
    output = records / "baseline.jsonl"
    schema = {"type": "object", "properties": {"value": {"type": "string"}}}
    tool = {"type": "function", "function": {"name": "paint", "parameters": schema}}
    body = {"messages": [{"role": "user", "content": "private prompt"}], "tools": [tool],
            "stream": True, "stream_options": {"include_usage": True}, "max_completion_tokens": 4096}
    manifest = []
    for i in range(5):
        name = f"private-run-{i}"
        filename = f"requests/{name}.jsonl"
        manifest.append({"run": name, "task": "private task", "requests_file": filename})
        work = {"kind": "work", "body": body}
        (folder / filename).write_text(json.dumps({"kind": "side"}) + "\n" + (json.dumps(work) + "\n") * 40)
    (folder / "runs.jsonl").write_text("\n".join(map(json.dumps, manifest)))

    def engine(url, request):
        assert url == "http://localhost:8080"
        assert (request["temperature"], request["seed"], request["stream"]) == (0, 1, False)
        assert "stream_options" not in request
        if "id_slot" in request:
            assert (request["id_slot"], request["cache_prompt"], request["max_tokens"]) == (0, True, 1)
            assert "max_completion_tokens" not in request
            return {"usage": {"prompt_tokens": 10}, "timings": {"prompt_n": 3}}
        assert request["max_completion_tokens"] == 4096
        call = {"type": "function", "function": {"name": "paint", "arguments": '{"value":"/private/path"}'}}
        return {"choices": [{"message": {"tool_calls": [call]}}]}

    monkeypatch.setattr(e1, "complete", engine)
    monkeypatch.setattr(sys, "argv", ["e1", "--calibration", str(folder), "--url", "http://localhost:8080",
                                     "--output", str(output)])
    e1.main()

    rows = list(map(json.loads, output.read_text().splitlines()))
    assert rows[:200] == [{"step": 1, "sample": i, "outcome": 1} for i in range(1, 201)]
    assert rows[200:] == [
        {"step": 2, "session": s, "turn": t, "prompt_tokens": 10, "prompt_n": 3, "reused": 7}
        for s in range(1, 6) for t in range(1, 11)]
    assert "private" not in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["e1", "--render", "--data", str(records)])
    e1.main()
    tables = capsys.readouterr().out
    assert "| 200/200 (100.0%) |" in tables
    assert "| baseline | All | 450 | 135 | — | 0/45 | 315 | 70.0000% |" in tables
    e1.main()
    assert capsys.readouterr().out == tables
    output.write_text(json.dumps(rows[0]) + "\n")
    with pytest.raises(ValueError, match="200 replies"):
        e1.main()


def test_parallel_parse_keeps_sample_order_and_excludes_cache_turns():
    sessions = [[{"tools": [], "messages": [run * 40 + turn]} for turn in range(40)] for run in range(5)]
    first_pair = Barrier(2, timeout=5)

    def send(body):
        assert "id_slot" not in body
        index, = body["messages"]
        if index < 2:
            first_pair.wait()
        calls = [{}] if index % 2 else []
        return {"choices": [{"message": {"tool_calls": calls}}]}

    rows = list(e1.replay(sessions, send, step=1, workers=2))

    assert rows == [{"step": 1, "sample": i+1, "outcome": e1.MALFORMED if i % 2 else e1.TEXT_ONLY}
                    for i in range(200)]


def test_cache_step_sends_ten_serial_turns_per_session():
    sessions = [[{"messages": [run, turn]} for turn in range(40)] for run in range(5)]
    seen = []

    def send(body):
        assert body["id_slot"] == 0
        assert body["max_tokens"] == 1
        assert body["cache_prompt"]
        seen.append(body["messages"])
        return {"usage": {"prompt_tokens": 10}, "timings": {"prompt_n": 3}}

    rows = list(e1.replay(sessions, send, step=2))

    assert seen == [[run, turn] for run in range(5) for turn in range(10)]
    assert all(row["step"] == 2 and row["reused"] == 7 for row in rows)


def test_render_counts_only_recorded_replies_when_the_budget_stops_a_run(tmp_path):
    path = tmp_path / "fallback.jsonl"
    rows = [{"step": 1, "sample": 1, "outcome": e1.VALID},
            {"step": 1, "sample": 2, "outcome": e1.TEXT_ONLY}]
    rows.extend({"step": 2, "session": session, "turn": turn, "prompt_tokens": 10, "prompt_n": 3, "reused": 7}
                for session in range(1, 6) for turn in range(1, 11))
    path.write_text("\n".join(map(json.dumps, rows + [{"unmeasured": 198}])))

    assert "| fallback | 1 | 0 | 1 | 198 | 1/2 (50.0%) |" in e1.render([path])
    for trailer in ([], [{"unmeasured": 197}], [{"unmeasured": -1}]):
        path.write_text("\n".join(map(json.dumps, rows + trailer)))
        with pytest.raises(ValueError):
            e1.render([path])
