"""Replay the Phase 0 client result rules on private calibration records."""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random
import re


def record_files(folder):
    files = sorted((folder / "requests").glob("*.jsonl"))
    if not files:
        raise ValueError("expected request files under the record folder")
    return files


def work_requests(path):
    with path.open(encoding="utf-8") as stream:
        return [row for line in stream if (row := json.loads(line))["kind"] == "work"]


def engine_replies(path):
    """Read the model replies that arm B records before its repair of a tool call."""
    with path.open(encoding="utf-8") as stream:
        return [row["reply"] for line in stream if (row := json.loads(line))["kind"] == "engine_call"]


def reply_messages(reply):
    """Read assistant messages or stream fragments in the order they arrived."""
    frames = [line[5:].strip() for line in reply.splitlines() if line.startswith("data:")]
    for frame in frames or [reply]:
        if frame and frame != "[DONE]":
            for choice in json.loads(frame).get("choices", []):
                yield choice.get("index", 0), choice.get("delta") or choice.get("message") or {}


def add_calls(choice_index, message, calls):
    for position, call in enumerate(message.get("tool_calls") or []):
        key = choice_index, call.get("index", position)
        joined = calls.setdefault(key, {"id": "", "function": {"name": "", "arguments": ""}})
        joined["id"] += call.get("id") or ""
        for field in joined["function"]:
            joined["function"][field] += (call.get("function") or {}).get(field) or ""


def reply_calls(reply):
    calls = {}
    for choice, message in reply_messages(reply):
        add_calls(choice, message, calls)
    return [call["function"] for call in calls.values()]


def arguments(call):
    try:
        value = json.loads(call["function"]["arguments"])
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def error_message(text):
    if text.startswith("{"):
        try:
            value = json.loads(text)
        except ValueError:
            return ""
        if isinstance(value, dict) and isinstance(value.get("error"), dict):
            return value["error"].get("message") or "tool error"
    return ""


def result_path(tool, text):
    if tool not in ("read", "write", "edit"):
        return None
    patterns = (
        r"Read file (.+), lines? \d+", r"(?:Wrote|Created) file successfully: (.+)",
        r"Edited (.+) \(\d+ replacements?\)", r"File not found: (.+)",
        r"Could not find oldString in (.+?)\. It must match",
    )
    first = (error_message(text) or text).partition("\n")[0]
    for pattern in patterns:
        match = re.match(pattern, first)
        if match:
            return match[1].strip()
    return None


SHELL_ERROR = re.compile(
    r"Traceback \(most recent call last\):|^(?:Assertion|Syntax|Indentation)Error\b|"
    r"(?:command not found|No such file or directory|Permission denied)(?:$|\n)|"
    r"^.*command exited with (?:non-zero status|code [1-9])",
    re.MULTILINE | re.IGNORECASE,
)


def succeeded(tool, text):
    if error_message(text):
        return False
    if tool == "shell":
        return not SHELL_ERROR.search(text) and test_outcome(text) != "fail"
    if tool == "execute":
        return not re.match(r"\w*Error:", text)
    return True


def test_command(command):
    runnable = re.compile(
        r"(?:^|[;&|\n]\s*)\s*(?:python[\d.]*\s+(?:-m\s+)?)?"
        r"(?:pytest\b|unittest\b|(?:\S*/)?(?:test_[\w.-]+|[\w.-]+_test)\.py\b|"
        r"go\s+test\b|cargo\s+test\b|(?:npm|make)\s+test\b|(?:diff|cmp)\s)"
    )
    return bool(runnable.search(command) or re.search(r"(?:^|[;\n])\s*assert\s", command))


def test_outcome(text):
    if error_message(text) or SHELL_ERROR.search(text) or re.search(
        r"^FAILED\b|^FAIL[:\s]|\b[1-9]\d* (?:failed|errors?)\b", text, re.MULTILINE
    ):
        return "fail"
    if re.search(r"\b[1-9]\d* passed\b|^OK$|^PASS\b|all (?:test cases|tests) passed", text, re.I | re.M):
        return "pass"
    return "unknown"


# The client sends the second form when the session already has a checkpoint.
SECOND_SUMMARY_PREFIX = "Update the existing checkpoint in the conversation above"


def user_kind(text):
    if text.startswith("<conversation-checkpoint>"):
        return "checkpoint"
    if text.startswith("Your last response hit the output token limit"):
        return "length recovery"
    if text.startswith((
        "You MUST summarize the conversation",
        SECOND_SUMMARY_PREFIX,
    )):
        return "summary request"
    if text.startswith(
        "The previous response did not fill in the required summary template"
    ):
        return "summary retry"
    return "user"


@dataclass
class Result:
    tool: str
    args: dict
    text: str
    applies: bool = False
    defaulted: bool = False


def predict_edit(args, files):
    old = args.get("oldString")
    content = files.get(args.get("path"))
    if content is None:
        return True, True
    return bool(old and content.count(old) == 1), False


def update_files(files, result):
    tool, args, text = result.tool, result.args, result.text
    if tool in ("shell", "execute"):
        files.clear()  # Either tool can change files without naming them.
        return
    path = args.get("path")
    if not path or not succeeded(tool, text):
        return
    if tool == "write":
        files[path] = args.get("content")
    elif tool == "read":
        # Only a contiguous numbered view from the first line can seed the copy.
        header, _, body = text.partition("\n")
        numbered = re.fullmatch(r"Read file .+, lines 1-(\d+)", header)
        lines = body.splitlines()
        if numbered and len(lines) == int(numbered[1]):
            if all(line.startswith(f"{n}: ") for n, line in enumerate(lines, 1)):
                files[path] = "\n".join(line.partition(": ")[2] for line in lines)
    elif tool == "edit":
        old = args.get("oldString")
        content = files.pop(path, None)
        if content is not None and old and content.count(old) == 1:
            files[path] = content.replace(old, args["newString"], 1)


def transcript_events(requests):
    """Read each first-seen result and each new user row in transcript order."""
    seen = set()
    previous_users = []
    for request in requests:
        users = []
        for event in message_events(request["body"]["messages"]):
            if isinstance(event, str):
                users.append(event)
                if users != previous_users[:len(users)]:
                    yield user_kind(event)
            else:
                call_id, result = event
                if call_id not in seen:
                    yield result
                    seen.add(call_id)
        previous_users = users


def message_events(messages):
    files, pending = {}, {}
    for message in messages:
        role = message["role"]
        if role == "user":
            yield message["content"]
        elif role == "assistant":
            for call in message.get("tool_calls", []):
                tool, args = call["function"]["name"], arguments(call)
                prediction = predict_edit(args, files) if tool == "edit" else (False, False)
                pending[call["id"]] = (tool, args, prediction)
        elif role == "tool":
            call_id = message["tool_call_id"]
            tool, args, prediction = pending[call_id]
            result = Result(tool, args, message["content"], *prediction)
            update_files(files, result)
            yield call_id, result


def sample_results(results):
    edits = [i for i, r in enumerate(results) if r.tool == "edit"]
    others = [i for i, r in enumerate(results) if r.tool != "edit"]
    draw = random.Random(261).sample(others, 150 - len(edits))
    return [results[i] for i in sorted(edits + draw)]


def sample_arm_b(results):
    draw = random.Random(555).sample(range(len(results)), 50)
    return [results[i] for i in sorted(draw)]


def has_diagnostic(text):
    return bool(re.search(r"(?is)(?:LSP|language server|<diagnostics\b).*?\berror\b", text))


def collect(files):
    totals = Counter()
    results = []
    for path in files:
        requests = work_requests(path)
        totals["work requests"] += len(requests)
        for row in requests:
            if row.get("reply"):
                totals["work replies"] += 1
                totals["multiple calls"] += len(reply_calls(row["reply"])) > 1
        engine = engine_replies(path)
        totals["engine replies"] += len(engine)
        totals["engine multiple calls"] += sum(len(reply_calls(reply)) > 1 for reply in engine)
        for event in transcript_events(requests):
            if isinstance(event, str):
                totals[event] += 1
                continue
            results.append(event)
            if event.tool in ("edit", "write"):
                totals[event.tool + " results"] += 1
                totals[event.tool + " diagnostics"] += has_diagnostic(event.text)
    return results, totals


def reader_row(index, result):
    return {"index": index, "tool": result.tool, "result": result.text,
            "command": result.args.get("command") if result.tool == "shell" else None}


def write_sample(path, sample):
    # Exclusive creation keeps an earlier blind reading intact.
    with path.open("x", encoding="utf-8") as out:
        for i, result in enumerate(sample, 1):
            print(json.dumps(reader_row(i, result), ensure_ascii=False), file=out)


def measured_fields(result, label):
    answers = {"path": result_path(result.tool, result.text), "success": succeeded(result.tool, result.text)}
    if result.tool == "shell":
        answers["test"] = test_command(result.args.get("command", ""))
        if label["test"]:
            answers["outcome"] = test_outcome(result.text)
    if result.tool == "edit":
        answers["applies"] = result.applies
    if not all(type(label[k]) is bool for k in answers.keys() & {"success", "test", "applies"}):
        raise ValueError("expected a boolean label")
    if "outcome" in answers and label["outcome"] not in ("pass", "fail", "unknown"):
        raise ValueError("expected a test outcome")
    return answers


def compare(sample, labels):
    if len(sample) != len(labels):
        raise ValueError("sample and label counts differ")
    correct, eligible = Counter(), Counter()
    for i, (result, label) in enumerate(zip(sample, labels), 1):
        if label["index"] != i or label["tool"] != result.tool:
            raise ValueError(f"unexpected label order at row {i}")
        answers = measured_fields(result, label)
        for field, answer in answers.items():
            eligible[field] += 1
            correct[field] += label[field] == answer
    for field in ("path", "success", "test", "outcome", "applies"):
        print(f"{field}: {correct[field]} of {eligible[field]}")


def self_check():
    call = {"id": "x", "function": {"name": "edit", "arguments": '{"path":"cloth","oldString":"red"}'}}
    messages = [{"role": "user", "content": "begin"}, {"role": "assistant", "tool_calls": [call]},
                {"role": "tool", "tool_call_id": "x", "content": '{"error":{"message":"missing"}}'}]
    events = list(transcript_events([{"body": {"messages": messages}}] * 2))
    assert len(events) == 2
    assert events[0] == "user"
    assert events[1].applies
    assert events[1].defaulted
    assert not succeeded("edit", events[1].text)
    files = {}
    update_files(files, Result("read", {"path": "cloth"}, "Read file cloth, lines 1-1\n1: red"))
    assert predict_edit({"path": "cloth", "oldString": "red"}, files) == (True, False)
    assert predict_edit({"path": "cloth", "oldString": "blue"}, files) == (False, False)
    assert result_path("edit", "Edited cloth (1 replacement)") == "cloth"
    assert test_command("python -m unittest")
    assert not test_command("echo pytest")
    assert test_outcome("2 passed") == "pass"
    assert test_outcome("FAILED") == "fail"
    assert test_outcome("") == "unknown"
    assert has_diagnostic("<diagnostics>ERROR</diagnostics>")
    second_form = "Update the existing checkpoint in the conversation above."
    retry_form = "The previous response did not fill in the required summary template."
    assert user_kind(second_form) == "summary request"
    assert user_kind(retry_form) == "summary retry"
    numbers = list(range(200))
    arm_b = sample_arm_b(numbers)
    assert len(set(arm_b)) == 50
    assert arm_b == sample_arm_b(numbers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sample", type=Path, help="create a private input for the independent reader")
    mode.add_argument("--labels", type=Path, help="compare with the committed digest's private labels")
    parser.add_argument("--arm-b", action="store_true", help="draw 50 of all results with seed 555")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if not args.folder:
        parser.error("give a record folder")
    files = record_files(args.folder)
    results, totals = collect(files)
    sample = sample_arm_b(results) if args.arm_b else sample_results(results)
    print("sessions", len(files), "results", len(results), dict(totals))
    print("sample", dict(Counter(r.tool for r in sample)), "unknown edit copies", sum(r.defaulted for r in sample))
    if args.sample:
        write_sample(args.sample, sample)
    if args.labels:
        with args.labels.open(encoding="utf-8") as stream:
            compare(sample, [json.loads(line) for line in stream])
        files.append(args.labels)
    for path in files:
        print(hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
