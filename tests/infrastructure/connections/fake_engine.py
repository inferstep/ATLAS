"""The engine of the job `Pipeline connections`: it gives scripted replies and prints each chat body that it gets.

The README of tests/conformance/opencode/2.2.7-two-tasks gives the replies. Each recorded request has another
number of messages, and that number selects the reply.

The V3 service also calls this engine. Such a call has the header X-ATLAS-V3-Invocation-ID. The engine gives it
the reply of its stage, keeps it in a list, and does not print it. The tests set the replies and read the list
with the routes /_test/config and /_test/v3-requests.
"""
import json
import os
import threading
import time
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
HOLD_LIMIT = 30  # seconds: a held V3 call goes on after this time also when no test releases it.

# What a test set with /_test/config, and the V3 calls since the last reset. Each thread of the server reads
# and changes them under LOCK. RELEASED is set when no V3 call is to wait.
LOCK = threading.Lock()
# Each call of /_test/config sets the whole config: a key that the call leaves out gets its value here again.
START_CONFIG = {"delay": 0.0, "v3_code": "", "v3_code_after_marker": None, "v3_reasoning": "", "endpoint_write": None}
CONFIG = dict(START_CONFIG)
V3_REQUESTS = []
RELEASED = threading.Event()
RELEASED.set()


def service_token():
    """The service token of the install. Read at each request, so a test can import this file with no token."""
    path = os.environ.get("ATLAS_SERVICE_TOKEN_FILE", "/run/atlas-secrets/service-token")
    return Path(path).read_text(encoding="utf-8").strip()


# The replies to V3 calls that do not ask for code, in the form that services/v3-service/stages reads.
CONSTRAINTS = ("CONSTRAINT SET 1:\nConstraint: read each line of the file as an integer\n"
               "CONSTRAINT SET 2:\nConstraint: add the integers in a loop\n")
PLAN = "Approach: read the integers, then print their sum.\n1. Read each line.\n2. Print the sum."
HYPOTHESIS = ("HYPOTHESIS 1:\nAPPROACH: convert each line to an integer before the sum\n"
              "RATIONALE: the error comes from a value that is not an integer\n"
              "CONSTRAINTS:\n- NEW: convert each value with int() before the sum\n")
FAILURE_ANALYSIS = ("Candidate 1: logic\nVIOLATED:\n- each value must be an integer\n"
                    "COMMON: the code adds values that are not integers\n"
                    "NEW_CONSTRAINTS:\n- convert each value with int() before the sum\n")
# Each kind of V3 call: its stage, words of its system prompt, the start of its user prompt, and its reply
# (None for code). The first row that a call matches gives its stage and its reply. "" matches each prompt.
# The prompts are those of services/v3-service/stages.
V3_CALLS = [
    ("self_tests", "generating test cases", "", None),
    ("pr_cot", "expert code reviewer", "", HYPOTHESIS),
    ("pr_cot", "Think carefully about the root cause", "", None),
    ("refinement", "expert debugger", "", FAILURE_ANALYSIS),
    ("refinement", "constraint engineering expert", "", HYPOTHESIS),
    ("refinement", "Think through the approach carefully", "", None),
    ("plansearch", "", "Read this problem carefully", CONSTRAINTS),
    ("plansearch", "", "Based on these constraints", PLAN),
    ("plansearch", "", "Implement this plan", None),
    # The probe sends the problem as it is. DivSampling puts another sentence before it.
    ("probe", "", "## The request", None),
    ("probe", "", "Create the file", None),
    ("divsampling", "expert programmer", "", None),
    ("unknown", "", "", None),
]


def v3_call(system, user):
    """The stage of one V3 call and the text of its reply, or None for its reply when the call asks for code."""
    return next((stage, reply) for stage, in_system, user_start, reply in V3_CALLS
                if in_system in system and user.startswith(user_start))


def v3_code():
    """The code of a V3 reply: v3_code_after_marker once a V3 prompt holds its marker, else v3_code. Needs LOCK."""
    after_marker = CONFIG["v3_code_after_marker"]
    if after_marker and any(after_marker["marker"] in call["system"] + call["user"] for call in V3_REQUESTS):
        return after_marker["code"]
    return CONFIG["v3_code"]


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
        elif self.path == "/_test/v3-requests":
            with LOCK:
                self.send_json(200, V3_REQUESTS)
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
        elif self.path == "/_test/config":
            self.set_config(body)
            self.send_json(200, {})
        elif self.path == "/_test/release":
            RELEASED.set()
            self.send_json(200, {})
        elif self.path != "/v1/chat/completions":
            self.send_json(404, {"error": {"message": "no such route"}})
        elif self.headers.get("X-ATLAS-V3-Invocation-ID"):
            self.answer_v3(body)
        else:
            self.answer_client(body)

    def set_config(self, body):
        with LOCK:
            if body.get("reset_v3"):
                V3_REQUESTS.clear()
                RELEASED.set()
            CONFIG.update({name: body.get(name, start) for name, start in START_CONFIG.items()})
            if body.get("hold"):
                RELEASED.clear()

    def answer_client(self, body):
        """The reply to a request that the endpoint sent for a client."""
        print(json.dumps(body), flush=True)
        if len(body["messages"]) in REPLIES:
            delta, finish_reason = REPLIES[len(body["messages"])]
        else:
            with LOCK:
                write = CONFIG["endpoint_write"]
            arguments = json.dumps({"path": write["path"], "content": write["content"]})
            delta = {"tool_calls": [{"index": 0, "id": "call_write", "type": "function",
                                     "function": {"name": "write", "arguments": arguments}}]}
            finish_reason = "tool_calls"
        self.start_stream()
        self.send_event({"choices": [{"index": 0, "delta": {"role": "assistant", **delta}}]})
        self.end_stream(finish_reason)

    def answer_v3(self, body):
        """The reply to a call of the V3 service: the text of its stage, after the delay and the hold of the test."""
        system = next((m["content"] for m in body["messages"] if m["role"] == "system"), "")
        user = next((m["content"] for m in body["messages"] if m["role"] == "user"), "")
        stage, text = v3_call(system, user)
        with LOCK:
            V3_REQUESTS.append({"stage": stage, "user": user, "system": system,
                                "request_id": self.headers.get("X-ATLAS-Request-ID", ""),
                                "invocation_id": self.headers["X-ATLAS-V3-Invocation-ID"]})
            delay, reasoning = CONFIG["delay"], CONFIG["v3_reasoning"]
            text = text or f"```python\n{v3_code()}```\n"
        if delay > 0:
            time.sleep(delay)
        self.start_stream()
        if reasoning:
            self.send_event({"choices": [{"index": 0, "delta": {"role": "assistant", "reasoning_content": reasoning}}]})
            self.wfile.flush()
        RELEASED.wait(HOLD_LIMIT)
        self.send_event({"choices": [{"index": 0, "delta": {"role": "assistant", "content": text}}]})
        self.end_stream("stop")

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
