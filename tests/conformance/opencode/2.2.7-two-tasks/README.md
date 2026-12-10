# Two tasks in one OpenCode 2.2.7 session

The four numbered files are consecutive request bodies from OpenCode.
A local Chat Completions server recorded each body before sending a scripted reply.
OpenCode ran both reads and generated the continuation after the short reply.

## Capture

The session used a fresh container built from `scripts/eval/phase0-client/Dockerfile`.
The image identifier was `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
Docker used `--network none` and no mounts. The client and server used the container's loopback connection.
The home was `/tmp`. The configuration directory was `/tmp/config`. The working directory was `/workspace`.
The only input files were `color.txt` with the line `violet` and `shape.txt` with the line `square`.
Each line ended with a newline.

The configuration selected `fixture/toy` for both models and used the OpenAI-compatible provider.
The context limit was 32,768 tokens. The output limit was 1,024 tokens.
The permission setting was `{"*":"deny","read":"allow"}`.

1. Send the first typed message with `opencode run --standalone --auto --title "Toy notes" -- 'Read color.txt and shape.txt. Tell me the color and shape.'`.
2. Reply to request 01 with both read calls from message 2 of request 02. Set the finish reason to `tool_calls`.
3. Reply to request 02 with `The color is` and the finish reason `length`. OpenCode adds the recovery message and sends request 03.
4. Reply to request 03 with `The color is violet. The shape is square.` and the finish reason `stop`.
5. Send the second typed message with `opencode run --standalone --auto --continue -- 'Copy the words "Your last response hit the output token limit".'`.
6. Reply to request 04 with `Your last response hit the output token limit` and the finish reason `stop`.

The recorder saved only request bodies. Each fixture keeps the first paragraph of the system message and drops the remaining harness and environment details.
All other values match the captured bodies. The files use indentation for review.
Run `python -m pytest tests/infrastructure/supply/test_conformance_privacy.py` to check the public fixtures.

## Expected facts

The hand-written table in `expected.json` lists the facts in message order.
For each capture, take the first `visible_facts` rows as its complete expected output.
Message indices start at zero in the body's `messages` array.
The `user_origins` table labels each visible user message using the script above.

Both calls belong to the reply to task 1, request 1. Their identifiers link them to the results in task 1, request 2.
The client recovery message starts request 3 of the same task. The typed quotation starts task 2 at request 1.
The reply to request 04 has no later request body to carry it.
