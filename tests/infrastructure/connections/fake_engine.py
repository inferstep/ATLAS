"""The engine of the job `Pipeline connections`: it gives scripted replies and prints each chat body that it gets.

The README of tests/conformance/opencode/2.2.7-two-tasks gives the replies. Each recorded request has another
number of messages, and that number selects the reply.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CONTEXT_LIMIT = 32768
PROMPT_TOKENS = 321  # The token count that the engine gives for each prompt.
READ_CALLS = [
    {"index": 0, "id": "call_color", "type": "function",
     "function": {"name": "read", "arguments": '{"path":"color.txt"}'}},
    {"index": 1, "id": "call_shape", "type": "function",
     "function": {"name": "read", "arguments": '{"path":"shape.txt"}'}},
]
# The number of messages in the request: the delta and the finish reason of the reply.
REPLIES = {
    2: ({"tool_calls": READ_CALLS}, "tool_calls"),
    5: ({"content": "The color is"}, "length"),
    7: ({"content": "The color is violet. The shape is square."}, "stop"),
    9: ({"content": "Your last response hit the output token limit"}, "stop"),
}


def service_token():
    """The service token of the install. Read at each request, so a test can import this file with no token."""
    path = os.environ.get("ATLAS_SERVICE_TOKEN_FILE", "/run/atlas-secrets/service-token")
    return Path(path).read_text(encoding="utf-8").strip()


class Engine(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
        elif not self.has_token():
            self.send_json(401, {"error": {"message": "wrong service token"}})
        elif self.path == "/v1/models":
            self.send_json(200, {"object": "list", "data": [{"id": "toy"}]})
        elif self.path == "/props":
            self.send_json(200, {"default_generation_settings": {"n_ctx": CONTEXT_LIMIT}})
        else:
            self.send_json(404, {"error": {"message": "no such route"}})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        if not self.has_token():
            self.send_json(401, {"error": {"message": "wrong service token"}})
            return
        # The endpoint counts the prompt tokens of a request with these two routes.
        if self.path == "/apply-template":
            self.send_json(200, {"prompt": "the prompt of the request"})
        elif self.path == "/tokenize":
            self.send_json(200, {"tokens": [0] * PROMPT_TOKENS})
        elif self.path != "/v1/chat/completions":
            self.send_json(404, {"error": {"message": "no such route"}})
        else:
            self.answer_client(body)

    def answer_client(self, body):
        """The reply to a request that the endpoint sent for a client."""
        print(json.dumps(body), flush=True)
        delta, finish_reason = REPLIES[len(body["messages"])]
        self.start_stream()
        self.send_event({"choices": [{"index": 0, "delta": {"role": "assistant", **delta}}]})
        self.end_stream(finish_reason)

    def has_token(self):
        return self.headers.get("Authorization") == f"Bearer {service_token()}"

    def send_json(self, status, content):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(content).encode())

    def start_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

    def end_stream(self, finish_reason):
        self.send_event({"choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}]})
        self.send_event({"choices": [], "usage": {"prompt_tokens": 8, "completion_tokens": 4, "total_tokens": 12}})
        self.wfile.write(b"data: [DONE]\n\n")

    def send_event(self, chunk):
        self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())

    def log_message(self, format, *args):
        """Print no line for a request: the standard output holds the chat bodies only."""


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Engine).serve_forever()
