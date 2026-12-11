"""Send one message to the ATLAS endpoint and run its temporary file tools."""

import argparse
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional
from urllib.parse import urlsplit

from atlas import env

MAX_REQUESTS = 12


class ChatError(ValueError):
    """The test chat stopped. It keeps the messages so far and the request ID of the first reply."""

    def __init__(self, message: str, messages: list[dict], turn_id: Optional[str]):
        super().__init__(message)
        self.messages = messages
        self.turn_id = turn_id


@contextmanager
def _open_target(root: Path, relative: Path, flags: int) -> Iterator[int]:
    # After resolution, open each component without following a replacement link.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(root, directory_flags)
    try:
        for component in relative.parts[:-1]:
            child = os.open(component, directory_flags, dir_fd=parent)
            os.close(parent)
            parent = child
        target = os.open(relative.name or ".", flags | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        yield target
    finally:
        os.close(target)


def _file_result(root: Path, name: str, arguments: str) -> dict:
    if name not in ("list_directory", "read_file", "write_file"):
        return {"error": "Unknown file tool."}
    try:
        args = json.loads(arguments)
        required = {"path", "content"} if name == "write_file" else {"path"}
        if not isinstance(args, dict) or args.keys() != required:
            return {"error": "Invalid file tool arguments."}
        if not all(isinstance(value, str) for value in args.values()) or not args["path"]:
            return {"error": "Invalid file tool arguments."}

        target = (root / args["path"]).resolve()
        if not target.is_relative_to(root):
            return {"error": "Path outside the temporary directory."}
        relative = target.relative_to(root)
        if name == "list_directory":
            with _open_target(root, relative, os.O_RDONLY | os.O_DIRECTORY) as directory:
                return {"entries": sorted(os.listdir(directory))}
        if name == "read_file":
            with _open_target(root, relative, os.O_RDONLY) as fd:
                with open(fd, "rb", closefd=False) as source:
                    return {"content": source.read().decode("utf-8")}
        data = args["content"].encode("utf-8")
        with _open_target(root, relative, os.O_WRONLY | os.O_CREAT | os.O_TRUNC) as fd:
            with open(fd, "wb", closefd=False) as destination:
                destination.write(data)
        return {"written": True}
    except (ValueError, OSError, RuntimeError):
        # Filesystem exceptions can contain the resolved name outside the directory.
        return {"error": "Could not complete the file operation."}


def _client_key() -> str:
    key = os.environ.get("ATLAS_API_KEY")
    if not key:
        result = subprocess.run(
            [sys.executable, "-I", "-m", "atlas", "key"],
            capture_output=True, stdin=subprocess.DEVNULL, check=False,
        )
        if result.returncode != 0:
            error = " ".join(result.stderr.decode(errors="replace").split()) or f"exit status {result.returncode}"
            raise ValueError(f"Set ATLAS_API_KEY to the endpoint client key. `atlas key` failed: {error}")
        key = result.stdout.decode("ascii").rstrip("\n")
    if not key or not all(33 <= ord(char) <= 126 for char in key):
        raise ValueError("Set ATLAS_API_KEY to the endpoint client key.")
    return key


def send(method: str, path: str, body: Optional[bytes], headers: dict,
         timeout: Optional[float]) -> tuple[int, Optional[str], bytes]:
    """Send one request to the endpoint at ATLAS_PROXY_URL. Return the status, the request ID and the body.

    With a time limit, a request fails when the endpoint sends no answer within the limit.
    """
    address = urlsplit(env.PROXY_URL)
    if address.scheme not in ("http", "https") or not address.hostname:
        raise ValueError("ATLAS_PROXY_URL must be an HTTP or HTTPS address.")
    connection = (http.client.HTTPSConnection if address.scheme == "https"
                  else http.client.HTTPConnection)
    # Contact only the configured endpoint, without the CLI's internal service token.
    # shortcut: the limit applies to each wait for data, so an endpoint that sends a byte now and then
    # can take longer; use a deadline for the whole request if that case matters.
    client = connection(address.hostname, address.port, timeout=timeout)
    try:
        client.request(method, address.path.rstrip("/") + path, body, headers)
        response = client.getresponse()
        return response.status, response.getheader("X-Request-ID"), response.read()
    except socket.timeout:
        if timeout is None:
            raise
        raise ValueError(f"The endpoint sent no answer within {timeout:g} s.") from None
    finally:
        client.close()


def _completion(status: int, data: bytes) -> dict:
    if status == 401:
        raise ValueError("The endpoint rejected the client key.")
    if not 200 <= status < 300:
        raise ValueError(f"The endpoint returned HTTP {status}.")
    return json.loads(data)


def _assistant_choice(response: dict) -> tuple[dict, list]:
    try:
        choice = response["choices"][0]
        message = choice["message"]
        reason = choice["finish_reason"]
        if message["role"] != "assistant":
            raise ValueError("Expected an assistant message.")
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("Invalid chat completion from the endpoint.") from error
    if (reason == "stop" and isinstance(message.get("content"), str)
            and not message.get("tool_calls")):
        return message, []
    calls = message.get("tool_calls")
    if reason != "tool_calls" or not isinstance(calls, list) or not calls:
        raise ValueError("The endpoint returned an incomplete reply.")
    return message, calls


def _tool_message(root: Path, call: dict, seen: set[str]) -> dict:
    try:
        call_id = call["id"]
        function = call["function"]
        name, arguments = function["name"], function["arguments"]
        valid = (call["type"] == "function" and isinstance(call_id, str) and call_id
                 and call_id not in seen and isinstance(name, str) and isinstance(arguments, str))
    except (KeyError, TypeError) as error:
        raise ValueError("Invalid tool call from the endpoint.") from error
    if not valid:
        raise ValueError("Invalid tool call from the endpoint.")
    seen.add(call_id)
    result = _file_result(root, name, arguments)
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(result)}


def exchange(prompt: str, timeout: Optional[float] = None) -> tuple[list[dict], Optional[str]]:
    """Run one test chat. Return its messages in wire order and the request ID of the first reply.

    The endpoint saves the turn under that ID, so `atlas record --turn` finds it.
    The optional time limit applies to each request. On a failure, raise ChatError.
    """
    messages = [{"role": "user", "content": prompt}]
    turn_id = None
    try:
        profile = json.loads(Path(__file__).with_name("chat_profile.json").read_text(encoding="utf-8"))
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + _client_key(),
            profile["session_header"]: str(uuid.uuid4()),
        }
        body = {"model": env.MODEL_NAME, "messages": messages, "tools": profile["tools"]}
        with tempfile.TemporaryDirectory(prefix="atlas-chat-") as directory:
            root = Path(directory).resolve()
            for number in range(MAX_REQUESTS):
                status, request_id, data = send("POST", "/v1/chat/completions", json.dumps(body).encode(),
                                                headers, timeout)
                if number == 0:
                    turn_id = request_id
                message, calls = _assistant_choice(_completion(status, data))
                messages.append(message)
                if not calls:
                    return messages, turn_id
                seen = set()
                for call in calls:
                    messages.append(_tool_message(root, call, seen))
        raise ValueError(f"No final reply after {MAX_REQUESTS} chat requests.")
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise ChatError(str(error), messages, turn_id) from error


def main(argv: Optional[list[str]] = None) -> int:
    """Read one prompt from an argument or standard input and print the reply."""
    parser = argparse.ArgumentParser(prog="atlas chat", description=__doc__)
    parser.add_argument("message", nargs="?", help="test message (default: standard input)")
    parser.add_argument("--json", action="store_true",
                        help="show the reply, all messages and the turn ID as JSON")
    args = parser.parse_args(argv)
    try:
        prompt = args.message
        if prompt is None:
            prompt = input() if sys.stdin.isatty() else sys.stdin.read().rstrip("\n")
        if not prompt.strip():
            raise ValueError("Supply a test message.")
        messages, turn_id = exchange(prompt)
        reply = messages[-1]["content"]
        print(json.dumps({"reply": reply, "messages": messages, "turn_id": turn_id}) if args.json else reply)
        return 0
    except (OSError, ValueError, EOFError, http.client.HTTPException) as error:
        print(f"atlas chat: {error}", file=sys.stderr)
        return 1
