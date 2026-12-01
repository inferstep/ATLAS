"""Experiment endpoint for the ATLAS 4.0 plan. Throwaway code.

It sits where ATLAS 4.0 would sit: a coding client calls it as an
OpenAI-compatible endpoint. It records each request and then answers in one of
two modes:

  MODE=mock     answer with a canned stream (tests client behavior, no model)
  MODE=forward  send the request to UPSTREAM (a llama-server) and relay the answer

Environment:
  PORT            listen port (default 8791)
  CAPTURE_DIR     where requests and answers are written
  UPSTREAM        base URL of llama-server for MODE=forward
  MOCK_DELAY      seconds to wait before the first content token (mock)
  MOCK_KEEPALIVE  "none", "comment" (SSE comment lines) or "reasoning"
                  (reasoning_content deltas) while waiting (mock)
  SNAPSHOT_FILE   a file of the work folder. The endpoint keeps a copy of it for each request.
  REQUIRED_KEY    if set, a request without "Authorization: Bearer <this key>" gets the status 401
"""
import http.client
import json
import os
import shutil
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8791"))
MODE = os.environ.get("MODE", "mock")
CAPTURE_DIR = os.environ.get("CAPTURE_DIR", "captures")
UPSTREAM = os.environ.get("UPSTREAM", "http://127.0.0.1:8080")
MOCK_DELAY = float(os.environ.get("MOCK_DELAY", "0"))
MOCK_KEEPALIVE = os.environ.get("MOCK_KEEPALIVE", "none")
SNAPSHOT_FILE = os.environ.get("SNAPSHOT_FILE", "")
REQUIRED_KEY = os.environ.get("REQUIRED_KEY", "")
NO_THINKING = os.environ.get("NO_THINKING", "") == "1"   # forward mode: the model answers with no thinking text

os.makedirs(CAPTURE_DIR, exist_ok=True)
counter_lock = threading.Lock()
counter = 0


def next_number():
    global counter
    with counter_lock:
        counter += 1
        return counter


def chunk(delta, finish=None):
    body = {
        "id": "chatcmpl-exp",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": "m",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
    }
    return ("data: " + json.dumps(body) + "\n\n").encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = json.dumps({"object": "list", "data": [{"id": "m", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        number = next_number()
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        started = time.time()
        record = {
            "path": self.path,
            "time": started,
            "headers": {k: v for k, v in self.headers.items() if k.lower() != "authorization"},
            "body": json.loads(raw) if raw else None,
        }
        sent = self.headers.get("Authorization")
        record["key"] = "missing" if sent is None else "match" if sent == f"Bearer {REQUIRED_KEY}" else "other"
        with open(os.path.join(CAPTURE_DIR, f"{number:04d}-req.json"), "w") as f:
            json.dump(record, f, indent=1)
        if os.path.exists(SNAPSHOT_FILE):   # the state of the work when this request came
            shutil.copy(SNAPSHOT_FILE, os.path.join(CAPTURE_DIR, f"{number:04d}-snapshot"))

        if REQUIRED_KEY and record["key"] != "match":
            body = json.dumps({"error": {"message": "The API key is missing or wrong. Run `atlas key` to see the key.", "type": "invalid_request_error",
                                         "code": "invalid_api_key"}}).encode()
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if MODE == "forward":
            self.forward(number, raw, started)
        else:
            self.mock(number, started)

    def write_sse(self, data):
        self.wfile.write(data)
        self.wfile.flush()

    def mock(self, number, started):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        outcome = "completed"
        try:
            self.write_sse(chunk({"role": "assistant"}))
            waited = 0.0
            while waited < MOCK_DELAY:
                time.sleep(5)
                waited += 5
                if MOCK_KEEPALIVE == "comment":
                    self.write_sse(b": keepalive\n\n")
                elif MOCK_KEEPALIVE == "reasoning":
                    self.write_sse(chunk({"reasoning_content": f"[atlas] stage running, {int(waited)} s\n"}))
            self.write_sse(chunk({"content": "MOCK-ANSWER-OK"}))
            self.write_sse(chunk({}, finish="stop"))
            self.write_sse(b"data: [DONE]\n\n")
        except (BrokenPipeError, ConnectionResetError):
            outcome = "client closed the connection"
        with open(os.path.join(CAPTURE_DIR, f"{number:04d}-resp.json"), "w") as f:
            json.dump({"outcome": outcome, "seconds": round(time.time() - started, 1)}, f)

    def forward(self, number, raw, started):
        target = urllib.parse.urlparse(UPSTREAM)
        upstream = http.client.HTTPConnection(target.hostname, target.port, timeout=1800)
        if NO_THINKING:
            raw = json.dumps({**json.loads(raw), "chat_template_kwargs": {"enable_thinking": False}}).encode()
        upstream.request("POST", self.path, body=raw, headers={"Content-Type": "application/json"})
        answer = upstream.getresponse()
        self.send_response(answer.status)
        self.send_header("Content-Type", answer.getheader("Content-Type", "application/json"))
        self.send_header("Connection", "close")
        self.end_headers()
        collected = b""
        first_byte = None
        while True:
            piece = answer.read1(65536)
            if not piece:
                break
            if first_byte is None:
                first_byte = time.time() - started
            collected += piece
            try:
                self.write_sse(piece)
            except (BrokenPipeError, ConnectionResetError):
                break
        with open(os.path.join(CAPTURE_DIR, f"{number:04d}-resp.txt"), "wb") as f:
            f.write(collected)
        with open(os.path.join(CAPTURE_DIR, f"{number:04d}-resp.json"), "w") as f:
            json.dump({"status": answer.status, "first_byte_s": first_byte,
                       "seconds": round(time.time() - started, 2)}, f)


if __name__ == "__main__":
    print(f"experiment endpoint: mode={MODE} port={PORT} captures={CAPTURE_DIR}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
