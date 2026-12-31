# Six failed check runs in one OpenCode 2.2.7 turn

`17.json` is request 17 of one OpenCode session: the first request of the second typed message.
A local Chat Completions server recorded each request body before it sent a scripted reply.
In the first typed message, the scripted replies wrote `total.py` six times and ran it after each write.
Each run failed.
The client ran each tool call, so each tool result is a real client result.

## Capture

The session used a fresh container of the image that `scripts/eval/phase0-client/Dockerfile` builds.
The image identifier was `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
Docker used `--network none`. The client and the server used the loopback connection of the container.
The home was `/tmp`. The configuration directory was `/tmp/config`. The working directory was `/workspace`.
The only input file was `numbers.txt` with the lines `4`, `5` and `6`. Each line ended with a newline.

The server is a short Python program that came into the container through a read-only mount.
The same mount held the replies, the client configuration and the start script.
The server sent each reply as a stream. A tool call reply had the finish reason `tool_calls` and the call identifier `call_NN`, where `NN` is the request number.
A text reply had the finish reason `stop`.

The configuration selected `fixture/toy` and used the OpenAI-compatible provider.
The context limit was 32,768 tokens. The output limit was 1,024 tokens.
The permission setting was `{"*":"deny","read":"allow","write":"allow","shell":"allow"}`.
The client also listed `edit`, `skill` and `opencode_worktree_remove` in each request.

1. Send the first typed message with `opencode run --standalone --auto --title "Numbers" -- 'Write total.py so that it prints the sum of the numbers in numbers.txt. Run it to check it.'`.
2. Reply to request 01 with a `read` call of `numbers.txt`. This read comes before any change.
3. Reply to request 02 with a `write` call of `total.py` with the line `print(sum(open("numbers.txt")))`.
4. Reply to request 03 with the `shell` call `python3 total.py`. The run fails: failed check 1.
5. Reply to request 04 with the same `shell` call. No change comes between the two runs.
6. Reply to request 05 with a `read` call of `total.py`.
7. Reply to request 06 with a `write` call of `total.py` with the lines `numbers = open("numbers.txt").read().split()` and `print(sum(numbers))`.
8. Reply to request 07 with `python3 total.py`. The run fails: failed check 2.
9. Reply to request 08 with a `write` call of `total.py` with the line `print(sum(int(x) for x in open("numbers.txt").read().split(",")))`.
10. Reply to request 09 with `python3 total.py`. The run fails: failed check 3.
11. Reply to request 10 with a `write` call of `total.py` with the lines `import numbers_reader` and `print(numbers_reader.total("numbers.txt"))`.
12. Reply to request 11 with `python3 total.py`. The run fails: failed check 4.
13. Reply to request 12 with a `write` call of `total.py` with the lines `total = 0`, `for line in open("numbers.txt"):`, `    total += line` and `print(total)`.
14. Reply to request 13 with `python3 total.py`. The run fails: failed check 5.
15. Reply to request 14 with a `write` call of `total.py` with the line `print(sum(map(int, open("number.txt"))))`.
16. Reply to request 15 with `python3 total.py`. The run fails: failed check 6.
17. Reply to request 16 with `I could not make total.py work. The last run cannot find number.txt.`.
18. Send the second typed message with `opencode run --standalone --auto --continue -- 'Which error did the last run show?'`.
19. Reply to request 17 with `The last run showed FileNotFoundError, because total.py opens number.txt and the file is numbers.txt.`.

Each written file ended with a newline.
The recorder saved only request bodies. The fixture keeps the first paragraph of the system message and drops the remaining harness and environment details.
All other values match the captured body. The file uses indentation for review.

The messages of each request from 01 to 16 are a prefix of the messages of request 17.
The tools and the system message are the same in all 17 requests.
So request 17 holds each earlier request: request N is its first M messages, where M is the `messages` value of row N in `positions.json`.
Run `python -m pytest tests/infrastructure/supply/test_conformance_privacy.py` to check the public fixtures.

## Positions

`positions.json` is a hand-written table with one row for each request.
`messages` is the number of messages that the request sent.
`failed` gives the message index of each failed check result.
`stage` and `stop` give the position of the turn in the removed candidate step (tag `research/4.0/candidate-step`).
Message indices start at zero in the `messages` array of `17.json`.
The tests of the evidence chain read both files (tag `research/4.0/evidence-chain`).
`services/proxy/cmd/atlas-endpoint/switch_matrix_test.go` reads `17.json`.
