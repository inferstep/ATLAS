"""build_cvector_prompts.py's main and prompt-rendering contracts.

The model is not called: each pair renders through a stub or local test server,
so the written lines and request headers are known in advance.
"""
import importlib.util
import json
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "research" / "steering" / "build_cvector_prompts.py"


def _load():
    spec = importlib.util.spec_from_file_location("build_cvector_prompts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pair(label, user):
    return json.dumps({"label": label, "user": user, "assistant_prefix": ""})


def _render(pair, llama_url):
    return f"{pair['user']}@{llama_url}"


class _Response:
    def __init__(self, prompt):
        self.prompt = prompt

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps({"prompt": self.prompt}).encode()


def _recording_urlopen(sent):
    def urlopen(request, timeout):
        sent.append(request)
        return _Response("TEMPLATE")
    return urlopen


def test_each_label_goes_to_its_own_file_in_order(tmp_path, monkeypatch, capsys):
    module = _load()
    monkeypatch.setattr(module, "render", _render)
    pairs = tmp_path / "pairs.jsonl"
    # A blank line between pairs is skipped.
    pairs.write_text("\n".join([_pair("structural_edit", "s1"), _pair("edit_file", "e1"), "",
                                _pair("structural_edit", "s2"), _pair("edit_file", "e2")]) + "\n")
    positive, negative = tmp_path / "positive.txt", tmp_path / "negative.txt"
    monkeypatch.setattr(sys, "argv", ["build_cvector_prompts.py", "--pairs", str(pairs), "--positive", str(positive),
                                      "--negative", str(negative), "--llama-url", "http://llama:1"])

    assert module.main() == 0

    assert positive.read_text() == "s1@http://llama:1\ns2@http://llama:1\n"
    assert negative.read_text() == "e1@http://llama:1\ne2@http://llama:1\n"
    printed = capsys.readouterr()
    assert f"wrote 2 positive prompts to {positive}" in printed.out
    assert f"wrote 2 negative prompts to {negative}" in printed.out
    assert printed.err == ""


def test_unequal_sides_are_written_with_a_warning(tmp_path, monkeypatch, capsys):
    module = _load()
    monkeypatch.setattr(module, "render", _render)
    pairs = tmp_path / "pairs.jsonl"
    pairs.write_text("\n".join([_pair("structural_edit", "s1"), _pair("edit_file", "e1"),
                                _pair("structural_edit", "s2")]) + "\n")
    positive, negative = tmp_path / "positive.txt", tmp_path / "negative.txt"
    monkeypatch.setattr(sys, "argv", ["build_cvector_prompts.py", "--pairs", str(pairs), "--positive", str(positive),
                                      "--negative", str(negative), "--llama-url", "http://llama:1"])

    assert module.main() == 0

    assert positive.read_text() == "s1@http://llama:1\ns2@http://llama:1\n"
    assert negative.read_text() == "e1@http://llama:1\n"
    assert "warning: 2 positive vs 1 negative" in capsys.readouterr().err


# Each run has a pair of both kinds before the line that stops it.
@pytest.mark.parametrize("bad_line, message", [
    ("{not json", "line 3: bad JSON"),
    (json.dumps({"user": "u", "assistant_prefix": ""}), "line 3: missing field 'label'"),
    (json.dumps({"label": "edit_file", "assistant_prefix": ""}), "line 3: missing field 'user'"),
    (json.dumps({"label": "edit_file", "user": "u"}), "line 3: missing field 'assistant_prefix'"),
], ids=["bad-json", "no-label", "no-user", "no-assistant-prefix"])
def test_a_line_that_is_not_a_pair_stops_the_run_and_writes_nothing(bad_line, message, tmp_path, monkeypatch, capsys):
    module = _load()
    monkeypatch.setattr(module, "render", _render)
    pairs = tmp_path / "pairs.jsonl"
    pairs.write_text("\n".join([_pair("structural_edit", "s"), _pair("edit_file", "e"), bad_line]) + "\n")
    positive, negative = tmp_path / "positive.txt", tmp_path / "negative.txt"
    monkeypatch.setattr(sys, "argv", ["build_cvector_prompts.py", "--pairs", str(pairs), "--positive", str(positive),
                                      "--negative", str(negative), "--llama-url", "http://llama:1"])

    assert module.main() == 1

    assert message in capsys.readouterr().err
    assert not positive.exists()
    assert not negative.exists()


@pytest.mark.parametrize("label, message", [
    ("structural_edit", "need both structural_edit and edit_file pairs; got 2 positive, 0 negative"),
    ("edit_file", "need both structural_edit and edit_file pairs; got 0 positive, 2 negative"),
])
def test_pairs_of_one_label_only_stop_the_run_and_write_nothing(label, message, tmp_path, monkeypatch, capsys):
    module = _load()
    monkeypatch.setattr(module, "render", _render)
    pairs = tmp_path / "pairs.jsonl"
    pairs.write_text("\n".join([_pair(label, "a"), _pair(label, "b")]) + "\n")
    positive, negative = tmp_path / "positive.txt", tmp_path / "negative.txt"
    monkeypatch.setattr(sys, "argv", ["build_cvector_prompts.py", "--pairs", str(pairs), "--positive", str(positive),
                                      "--negative", str(negative), "--llama-url", "http://llama:1"])

    assert module.main() == 1

    assert message in capsys.readouterr().err
    assert not positive.exists()
    assert not negative.exists()


def test_legacy_cvector_builder_uses_loaded_models_template(monkeypatch):
    module = _load()
    monkeypatch.setattr(module, "urlopen", lambda *_a, **_k: _Response("MODEL\nTEMPLATE\n"))
    rendered = module.render({
        "user": "edit a function",
        "assistant_prefix": '{"name":"structural_edit"',
    }, "http://llama-server:8080")
    assert rendered == 'MODEL\\nTEMPLATE\\n{"name":"structural_edit"'
    assert "<|im_start|>" not in rendered


def test_the_prompt_build_sends_the_installs_token(tmp_path, monkeypatch):
    module = _load()
    token_file = tmp_path / "service-token"
    token_file.write_text("the-token\n")
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(token_file))
    sent = []
    monkeypatch.setattr(module, "urlopen", _recording_urlopen(sent))

    module.render({"user": "edit a function", "assistant_prefix": ""}, "http://llama-server:8080")

    assert sent[0].get_header("Authorization") == "Bearer the-token"


def test_the_prompt_build_falls_back_to_the_checkouts_secrets_folder(monkeypatch):
    # With no token file named, the build reads the checkout's own
    # secrets/service-token, at the root of the repository.
    module = _load()
    monkeypatch.delenv("ATLAS_SERVICE_TOKEN_FILE", raising=False)
    read = []

    def not_there(self, *args, **kwargs):
        read.append(self)
        raise FileNotFoundError(self)

    monkeypatch.setattr(Path, "read_text", not_there)
    assert module._service_token() == ""
    assert read == [ROOT / "secrets" / "service-token"]


def test_the_prompt_build_sends_no_token_on_an_install_without_one(tmp_path, monkeypatch):
    module = _load()
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(tmp_path / "no-such-file"))
    sent = []
    monkeypatch.setattr(module, "urlopen", _recording_urlopen(sent))

    module.render({"user": "edit a function", "assistant_prefix": ""}, "http://llama-server:8080")

    assert not sent[0].has_header("Authorization")


@pytest.fixture
def redirect_to_another_address():
    """A server that redirects every call to a second address, which records the token it is sent."""
    seen = []

    class Other(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            seen.append(self.headers.get("Authorization"))
            body = json.dumps({"prompt": "TEMPLATE"}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    other = ThreadingHTTPServer(("127.0.0.1", 0), Other)

    class Redirect(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{other.server_address[1]}/")
            self.send_header("Content-Length", "0")
            self.end_headers()

    redirect = ThreadingHTTPServer(("127.0.0.1", 0), Redirect)
    for server in (other, redirect):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{redirect.server_address[1]}", seen
    for server in (other, redirect):
        server.shutdown()
        server.server_close()
    urllib.request.install_opener(None)


def test_the_prompt_builds_token_does_not_follow_a_redirect(redirect_to_another_address, tmp_path, monkeypatch):
    url, seen = redirect_to_another_address
    token_file = tmp_path / "service-token"
    token_file.write_text("the-token\n")
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(token_file))
    module = _load()

    module.render({"user": "edit a function", "assistant_prefix": ""}, url)

    assert seen == [None]
