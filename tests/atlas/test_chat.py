import json

import pytest

from atlas.commands import chat


def test_chat_uses_an_inside_link_and_refuses_a_call_with_missing_content(tmp_path):
    directory = tmp_path / "files"
    directory.mkdir()
    (tmp_path / "alias").symlink_to(directory, target_is_directory=True)
    args = {"path": "alias/note", "content": "keep this"}
    assert chat._file_result(tmp_path, "write_file", json.dumps(args)) == {"written": True}

    result = chat._file_result(tmp_path, "write_file", '{"path":"alias/note"}')
    assert "error" in result
    assert (directory / "note").read_text() == "keep this"


def test_chat_stops_if_the_model_keeps_requesting_tools(monkeypatch, tmp_path):
    monkeypatch.setenv("ATLAS_API_KEY", "test-key")
    monkeypatch.setattr(chat.tempfile, "tempdir", str(tmp_path))
    requests = []

    def ask_again(method, path, body, headers, timeout):
        requests.append(len(json.loads(body)["messages"]))
        call = {"id": "list", "type": "function",
                "function": {"name": "list_directory", "arguments": '{"path":"."}'}}
        reply = {"choices": [{"finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None, "tool_calls": [call]}}]}
        return 200, "request-1", json.dumps(reply).encode()

    monkeypatch.setattr(chat, "send", ask_again)
    with pytest.raises(ValueError, match="No final reply"):
        chat.exchange("List the files.")
    assert len(requests) == chat.MAX_REQUESTS
    assert list(tmp_path.iterdir()) == []
