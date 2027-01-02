# The held-out evaluation interface

The capability and reliability proofs (#242, #243) run a held-out suite. A
separate evaluation side writes the suite and runs it. The development
side builds only the generic pieces in `scripts/eval/` and never sees the
tasks. This page is the contract between the two sides. The decisions behind
it are recorded on #238 (the suite) and #242 (the baseline).

## The suite

The suite lives in a private repository and never enters this one.

```
suite.json             suite id, version, and per task: its id and the SHA-256 of every file
tasks/<id>/
  task.json            {"id", "mode", "runtime", "network", "grader_timeout_s", "kind", "lang"}
  prompt.md            the request, sent verbatim as the user's message
  seed/                the workspace before the run (may be empty)
  grade                executable: grades a finished workspace
  grader/              optional: data the grader reads, mounted read-only at /grader
  controls/pass/       overlay on seed/ that the grader must pass
  controls/fail/       overlay on seed/ that the grader must fail
```

- `mode` is `work` or `question`: the task contract's `task_mode`.
- `runtime` is `python3.13`, `go` or `node`: a runtime the grader image has.
  A task with `image` can leave it out.
- `image`, `grader_image`, `work_folder`, `limit_generated_tokens` and `protected` are optional:
  see [A task that brings its own image, limits and tests](#a-task-that-brings-its-own-image-limits-and-tests).
- `kind` and `lang` are optional labels. `report` gives pass rates by `kind`,
  so a kind is a category that several tasks share, never a task's name.
- The driver refuses a suite whose files differ from `suite.json`, including
  a file added after the freeze. A link in a task folder stays a link:
  `suite.json` holds `link:` and its target text in place of a SHA-256.

## The grader

- It runs on a copy of the finished workspace, in a throwaway container from
  the grader image, or from the `grader_image` or the `image` of the task. The container has no network, runs as the caller's uid,
  and is stopped after `grader_timeout_s`.
- The driver resolves `--image` to its image ID once, and grades every
  session of a run, and every control in `check`, with that ID. A tag that
  moves during a block cannot change the grader.
- It is called as `/grade /w`, with the copy at `/w` as its cwd, and reads
  only the workspace. A task with `work_folder` has the copy at that path, and
  the grader gets that path in place of `/w`.
- The copy keeps links as links, as the session left them. A link can point
  anywhere in the grader's container, so a grader that compares the work with
  its own data checks that the work's paths resolve inside `/w`.
- Each check has a `grader_state` in the record.

  | State | When to record it |
  | --- | --- |
  | `UNCHECKED` | The harness requested no check for this result. |
  | `INDETERMINATE` | The harness requested a check but got no trustworthy verdict. Record the copy error, launch error, timeout or unexpected exit as the reason. |
  | `FAIL` | The grader ran and returned exit code 1. |
  | `PASS` | The grader ran and returned exit code 0. |

- `driver.py check` refuses the suite unless every grader passes
  `controls/pass`, and fails `controls/fail` and the untouched `seed/`.
- `grade_timing.py` grades one workspace one time and shows where the time went:

  ```
  scripts/eval/grade_timing.py TASK_FOLDER WORKSPACE --image SANDBOX_IMAGE --label NAME
  ```

  It prints one JSON line with the label, `grader_timeout_s`, the outcome and
  the seconds of each part: the copy, the container start, the check, the
  container removal and the removal of the copy. The line holds no task id,
  no path and no grader output.
  It does not read `image`, `grader_image`, `work_folder` or `protected`, so do not use it for a task that has one of them.

## A task that brings its own image, limits and tests

A task of a public benchmark brings its own container image, its own limits
and test files that the session must not change. Five optional fields of
`task.json` hold them. `suite.json` has the SHA-256 of `task.json`, so the
fields are the same in each arm.

- `image`: the ID of a Docker image, `sha256:` and 64 lowercase hex digits. A
  tag is refused, because a tag can move. The client container and each grader
  container of the task start from this image. `phase0.py` stops before
  the first run if Docker does not have the image.
- `grader_image`: the ID of a second image, in the same form. Only the grader
  starts from it, so it can hold the packages of the tests. The grader takes
  `grader_image` first, then `image`, then the image of the command line.
  `phase0.py` also stops if Docker does not have this image.
- `work_folder`: the absolute path where the task expects its files, for example
  `/app`. The client container has the workspace there and starts each message
  there. The grader container has the copy there. Without the field, the paths are
  `/workspace` and `/w`. The path must not be `/`, and it must have no `..` part,
  colon or comma. It must not be in or above a folder that the harness uses:
  `/config`, `/relay`, `/grade`, `/grader`, `/phase0-client` or `/tmp`.
- `limit_generated_tokens`: a whole number from 1. With
  `--generated-token-budget`, the run uses this limit and the `limit_calls` of
  the task, also when the task has a `stratum`. Without the option, the field
  has no effect.
- `protected`: a list of paths in the work folder. A path is a file or a folder.
  It must be relative, with no `..` part. Before each grade, the harness
  puts these paths from `seed/` into the copy that the grader gets. A
  protected path that `seed/` does not have is not in the copy. The work folder
  itself stays as the session left it. The same holds for the controls, so a
  protected path wins over a file in `controls/`.

The harness mounts the client image read-only at `/phase0-client` in the client
container of such a task, and its `rg` at `/usr/local/bin/rg`. The client thus
starts with its own Node. This has these conditions:

- The image must have the GNU C library, `libstdc++`, `libgcc_s` and GNU coreutils.
  An Alpine image does not work.
- The image must work for the caller's uid and with no network.
- The mount needs Docker 28 or later. Docker 29.4.1 calls it experimental.

### The tasks of Terminal-Bench 2.1

`terminal_bench_suite.py` builds a suite of such tasks from a checkout of
[terminal-bench-2-1](https://github.com/harbor-framework/terminal-bench-2-1) at its
registered commit. It needs Python 3.11, git, Docker and a network. It uses no model.

```
python3 scripts/eval/terminal_bench_suite.py CHECKOUT OUT
python3 scripts/eval/terminal_bench_suite.py CHECKOUT OUT --tasks NAME,NAME --keep-images
```

- [The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md) gives the rule that
  selects the tasks. The command takes the tasks in the order of the rule, one after the other. It stops when 40 tasks passed the reference check.
- `image` is the official image of the task. `seed/` is the content of its work folder.
- `grader_image` is the official image after one run of the official test script with a network. The packages of the tests are in it, and the test files are not.
  The grader then runs the same script with no network and with the user ID of the caller.
- The reference check runs the official solution with no network and with the user ID of the caller, as a session does.
  The grader must pass that work folder and fail the untouched one.
- `controls/pass` holds the files that the official solution added or changed. The benchmark supplies no wrong
  solution, so `controls/fail` is only one extra file with a placeholder text.
- A second start with the same `OUT` continues after the last finished task. It repeats a check only if the check stopped with an error.
  For a task whose check cannot get a result, write the status `no result` and a `cause` into `OUT/record/TASK/result.json`. The command then goes on without the task.
- The command removes the images of a task after its check, so `driver.py check` and `phase0.py` cannot start that suite.
  For a run, name the tasks with `--tasks` and use `--keep-images`. An image that Docker had before the start always stays.
- `OUT/record` holds the logs. They have text of the benchmark, so keep `OUT` out of the repository.
  `OUT/selection.json` holds only names, digests and causes.

### The official check of Terminal-Bench 2.1

This check runs all 89 tasks under their official conditions, with a network.
[The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md#the-official-conditions-of-terminal-bench)
gives the rules, the blocked hosts and the results.

**Use an isolated machine that has no secret and no other work. Do not run this check on the development server.**
The task containers have a root user and a network, and the network script changes the firewall and restarts Docker.
The machine needs Ubuntu, Docker, git, uv, at least 8 processors, 32 GB of memory and 100 GB of disk.

1. As root, set the network rules. Then prove them from the container of a task image. The last line must be `PASS`.
   Run `setup` again after a restart of the machine.

   ```
   scripts/eval/rented_network.sh setup
   scripts/eval/rented_network.sh test alexgshaw/regex-log:20251031
   ```

2. As a user of the group `docker`, get Harbor and the tasks:

   ```
   uv venv --python 3.12 harbor-env
   uv pip install --python harbor-env/bin/python harbor==0.32.0
   git clone https://github.com/harbor-framework/terminal-bench-2-1 tb21
   git -C tb21 checkout 12b7565679ce5006230b820666353673a133db93
   ```

3. Run the two agents on each task. `oracle` runs the official solution, and `nop` does nothing:

   ```
   export HARBOR_TELEMETRY=off
   mkdir -p records/images
   for folder in tb21/tasks/*/; do
     task=$(basename "$folder")
     image=$(sed -n 's/^docker_image = "\(.*\)"/\1/p' "$folder/task.toml")
     for agent in oracle nop; do
       harbor-env/bin/harbor run --yes -p "tb21/tasks/$task" -a "$agent" --jobs-dir records/jobs --job-name "$task-$agent-1"
     done
     docker image inspect "$image" > "records/images/$task.json"
     docker image rm "$image"
   done
   ```

   For a second try, use the same command with a new job name, for example `NAME-oracle-2`.
4. As root, copy the traffic log: `scripts/eval/rented_network.sh log records/network`.
5. Write `records/notes.json`. The text at the start of `terminal_bench_check.py` gives its form.
6. On a computer with a checkout of this repository and of the tasks, make the data file:

   ```
   python3 scripts/eval/terminal_bench_check.py check tb21 records docs/reports/4.0/data/terminal-bench-2.1-official-check.json
   ```

The records have text of the benchmark. Keep them out of the repository.

### The timed sample of Terminal-Bench 2.1

These commands run the client Terminus 2 in both arms, measure the time and make the forecast for the full run.
[The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md#the-timed-sample-of-terminal-bench-21)
gives the rules and the results.

There are two machines. The machine with the graphics card runs the engine, the ATLAS endpoint and the task containers.
The client and the task files stay on a second machine, because the model must not find the tests and the solutions.

1. On the card machine, set the network rules and prove them, as in step 1 of
   [the official check](#the-official-check-of-terminal-bench-21). Then start the engine with two slots of 32,768 tokens,
   and the endpoint in front of it.
2. On the client machine, make the folder `sample`. It holds `harbor-env` and `tb21` from step 2 of the official check.
   It also holds `atlas.key`, which is the key of the endpoint.
3. On the client machine, open the connection. In this example, the engine has the port 8080 and the endpoint has the port 8090:

   ```
   ssh -N -L 8080:127.0.0.1:8080 -L 8090:127.0.0.1:8090 -L "$PWD/docker.sock:/var/run/docker.sock" USER@CARD-MACHINE
   ```

4. In a second shell on the client machine, name the connection, and test it with one task that is not in the sample:

   ```
   export DOCKER_HOST=unix://$PWD/docker.sock BARE_URL=http://127.0.0.1:8080 ATLAS_URL=http://127.0.0.1:8090
   scripts/eval/terminal_bench_pair.sh sample 13 chess-best-move
   ```

   Keep the records of this test in another folder than the records of the sample.
5. Run the sample, two tasks at a time. Each line of `tasks.txt` has a position and a task name, for example `1 build-pmars`:

   ```
   xargs -P 2 -L 1 scripts/eval/terminal_bench_pair.sh sample < tasks.txt
   ```

6. On the card machine, save the engine log with `docker logs -t ENGINE > engine.log 2>&1`. Copy it to `sample/records/`.
7. Write `sample/records/notes.json`. The text at the start of `terminal_bench_forecast.py` gives its form.
8. Make the data file. Then print the forecast, which needs only the data file:

   ```
   python3 scripts/eval/terminal_bench_forecast.py data sample/records sample/tb21 docs/reports/4.0/data/terminal-bench-2.1-timed-sample.json
   python3 scripts/eval/terminal_bench_forecast.py forecast docs/reports/4.0/data/terminal-bench-2.1-timed-sample.json
   ```

The scored run uses the same run script. This command prints the score of one arm with three repeats.
`JOBS` is a folder with the job folders of this arm only:

```
python3 scripts/eval/terminal_bench_check.py score sample/tb21 JOBS 3
```

### The official check of Terminal-Bench 4.1

This check runs 63 of the 66 tasks under their official conditions. The 3 other tasks need an NVIDIA H100 and get the status `not_run`.
[The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md#check-of-the-66-tasks-of-terminal-bench-41)
gives the results.

The rules of [the check of Terminal-Bench 2.1](#the-official-check-of-terminal-bench-21) apply: **an isolated machine, and never the development server.**
The machine needs Ubuntu, Docker, git, uv, at least 16 processors, 32 GB of memory and 100 GB of disk.

Each task of this version has a Dockerfile and no finished image. Harbor builds one image for the task and one for its separate grading container.

1. As a user of the group `docker`, get Harbor as in step 2 of version 2.1. Then get the tasks:

   ```
   git clone https://github.com/harbor-framework/terminal-bench tb41
   git -C tb41 checkout 4070d6cef56a7d20cb5dc98d5e10ada88a6b9440
   ```

2. As root, set the network rules. Build the image of one task behind them, and prove the rules from its container. The last line must be `PASS`.
   Run `setup` again after a restart of the machine.

   ```
   scripts/eval/rented_network.sh setup
   docker build --no-cache -t task-image tb41/tasks/foodstuff-beta-activity/environment
   scripts/eval/rented_network.sh test task-image
   docker image rm task-image
   ```

3. Run the two agents on each task. `--no-delete` keeps the images, so that the loop can record the image of the task.
   The loop runs one task at a time. It removes all images, volumes and the build cache of the machine after each task, so start nothing else there.
   `attempt` is the number of the try, for both agents and for the image record:

   ```
   export HARBOR_TELEMETRY=off
   attempt=1
   mkdir -p records/images
   for folder in tb41/tasks/*/; do
     task=$(basename "$folder")
     grep -q '^gpus = 1' "$folder/task.toml" && continue
     for agent in oracle nop; do
       harbor-env/bin/harbor run --yes -p "tb41/tasks/$task" -a "$agent" --jobs-dir records/jobs --job-name "$task-$agent-$attempt" --no-delete
     done
     trial=$(basename "$(ls -d "records/jobs/$task-oracle-$attempt"/*__*)" | tr '[:upper:]' '[:lower:]')
     docker image inspect "${trial}__env-main" > "records/images/$task.json" || continue
     docker system prune --all --force --volumes
     docker volume prune --all --force
   done
   ```

   When the image record fails, the loop does no cleanup and goes to the next task. The usual cause is a failed image build: its log is in `records/jobs`. Repeat that task as a second try.
   For a second try, set `attempt=2` and name only the tasks to repeat in the `for folder in` line, for example `tb41/tasks/coq-block-bound/`.
   Both agents run again, and the image record then belongs to the second try.

   This loop runs each task alone, which is always correct. To save time, small tasks can share the machine while the sum of their processors and memory fits.
   Do not use the cleanup of this loop then, because it removes the images of the other tasks. These tasks must always run alone:
   - each task with 8 or more processors in the task or in its grader
   - each task whose grader measures speed, for example `kv-live-surgery`
   - each repeat of a failure
4. As root, copy the traffic log: `scripts/eval/rented_network.sh log records/network`.
5. Write `records/notes.json`. The text at the start of `terminal_bench_check.py` gives its form.
   Each of the 3 tasks with the status `not_run` needs an entry with its cause, evidence and proposed solution.
6. On a computer with a checkout of this repository and of the tasks, make the data file:

   ```
   python3 scripts/eval/terminal_bench_check.py check tb41 records docs/reports/4.0/data/terminal-bench-4.1-official-check.json
   ```

The records have text of the benchmark. Keep them out of the repository.

## The runs

- **The command.** `phase0.py` makes the runs: see [Phase 0 runs](#phase-0-runs).
  `driver.py` makes no run. It checks the suite before the runs and reports
  on their records.
- **Who runs it.** The evaluation side runs the commands and keeps the
  records, outside anything the development side reads. The maintainer
  schedules GPU time, so the two sides never share the GPU.

## The records

Each run gives one JSON line. [The records](#the-records-1) of the Phase 0
runs lists its fields.

Records name tasks and keep grader output, so they stay with the
evaluation side.

## Commands

```
scripts/eval/driver.py check SUITE --image SANDBOX_IMAGE
scripts/eval/driver.py report RESULTS.jsonl
scripts/eval/driver.py report RESULTS.jsonl --against OTHER.jsonl
```

`report --against` compares two files of records that have no Phase 0 rows.
It refuses rows of `phase0.py`: report each arm of Phase 0 alone.

`report` prints aggregates only, for each file of records:
- the pass rate with a Wilson 95% interval, overall and by kind;
- confirmed failures among completed sessions with conclusive grades (false completion rate);
- passed-but-not-completed;
- failure endings by session status (free-text reasons stay in private records);
- the number of attempts, conclusive grades, passes, failures and each non-verdict;
- the number of tasks whose repeats disagree;
- with `--against`, the pass rate of the first file minus the pass rate of the
  second, with Newcombe's interval.

The measured pass rate is `passed / graded`, where `graded` counts only `PASS` and `FAIL`.
Only conclusive grades enter the intervals, per-kind rates, repeat comparisons and false-completion rate.
With zero conclusive grades, the rate and interval are both null.
A comparison needs a conclusive grade in each file.

It names no task and quotes no task text, so only this output goes back to
development.

For example, consider four invented attempts:

| Attempt | Grader result | Conclusive check? |
| --- | --- | --- |
| A | PASS | Yes |
| B | FAIL | Yes |
| C | UNCHECKED | No |
| D | INDETERMINATE | No |

There are two conclusive checks and one pass, so the measured pass rate is
`passed / graded = 1 / 2 = 50%`. UNCHECKED means no verdict was recorded;
INDETERMINATE means the grader could not establish a verdict. Neither is a PASS or FAIL,
so neither enters the denominator. These counts match
[`test_report_excludes_non_verdicts_from_rates_and_comparisons`](../../tests/e2e/test_eval_driver.py).

## Phase 0 runs

`phase0.py` runs the tasks of a suite for one arm of the Phase 0 experiment of
the 4.0 plan. It does not change `driver.py`. It uses the same suite format,
the same work folders, the same grader and the same control check.

A Phase 0 task has more fields in its `task.json`. The task specification of
the 4.0 plan (`docs/project/task-specification-4.0.md`) defines them, and
`phase0.py` uses these:

- `limit_calls` and `limit_tokens`: the limit of each run of the task. The
  command refuses a task that has no limit. With `--generated-token-budget`,
  the command does not use `limit_tokens`. It uses `limit_calls` only for a
  task that has `limit_generated_tokens`.
- The folder `messages/`: the user messages after the first. Message 1 is
  `prompt.md`. Each later message is one file: `messages/2.md`,
  `messages/3.md` and so on. The suite does not load if the numbers have a
  gap, or if the folder has another file.
- `obligations`: optional. A list of `{"name": "...", "message": N}`: what the
  check tests, and the message that brings each obligation. The check prints
  one line `<name>: met` or `<name>: not met` for each obligation.
- `stratum`, `text_tokens`, `tokenizer`, `reference_files`, `early_fact` and
  `unrelated_messages`: the command copies them into the row of each run, for
  the report. It uses only `stratum` (the size group), and only with
  `--generated-token-budget`.

The command sends the messages in number order into one client session. It
sends each message after the client ended its work on the one before. Each
message is UTF-8 text.

### One working example

Build the grader image from the folder `scripts/eval/grader-image`.
The image holds the Python, Go and Node runtimes and the user `sandbox`, and no service of ATLAS.
Use the same image for the client build, the controls and the grader.
This gives the client and the grader the same runtimes.

```sh
SANDBOX_IMAGE=atlas-eval-grader:local
docker build -t "$SANDBOX_IMAGE" scripts/eval/grader-image
```

Each new build gives a new image ID. The driver resolves the tag to its image ID, and the records hold this ID.
Keep that tag on the same image for the entire run.

```sh
docker build -t phase0-client:2.2.7 --build-arg SANDBOX_IMAGE="$SANDBOX_IMAGE" scripts/eval/phase0-client
```

The lockfile pins OpenCode and its platform packages. To register another version,
run `npm install --package-lock-only --ignore-scripts --save-exact @opencode/cli@VERSION` in a clean `scripts/eval/phase0-client` directory.
Set the Dockerfile's `OPENCODE_VERSION` default to that version and commit both package files with it.
Check which ripgrep release the new client downloads when it finds no `rg`. Set the same release and its two SHA-256 values in the Dockerfile.
Use the new version in the client image tag.

Check the controls of the suite with the grader image. Each grader must pass
`controls/pass`, and must fail `controls/fail` and the untouched `seed/`:

```
python3 scripts/eval/driver.py check SUITE --image "$SANDBOX_IMAGE"
```

`phase0.py` does the same check on each task of the command that still has a
run to do. It checks each of these tasks one time, before the first run of the
command. This holds for one arm and for `--arm both`. The command starts no run
if a control of one task gives another result. When a command continues, it
does not check a task whose runs in the command all have a row.

Run the tasks `t01` and `t02` in arm A with seed 1:

```
python3 scripts/eval/phase0.py SUITE --arm A --seeds 1 --tasks t01,t02 --out out-a \
    --grader-image "$SANDBOX_IMAGE" --client-image phase0-client:2.2.7 \
    --engine-url http://127.0.0.1:8080
```

Arm A sends the requests to `--engine-url` (the bare engine). Arm B or C sends
them to `--endpoint-url` (the endpoint under test). Arm B or C also needs
`--engine-door HOST:PORT`. The relay listens there, and sends each request
that arrives there to `--engine-url`. Start the endpoint with this address as
its engine: the relay counts the model calls of the endpoint there, and
applies the limit of the run to them. The door counts and records only the
requests for `/v1/chat/completions`. It also sends `GET /health`, `GET /props`,
`POST /tokenize` and `POST /apply-template` to the engine, with no record and
no count, because they call no model. If the engine gives no reply to one of
these four, the door answers 502. Each other route gets 404. The relay checks
the use of the door in each run: a reply of the
endpoint to a client request counts only if the door got a call for it. If
the door got none, the endpoint uses another address for its engine. The run
then stops with the stop `uncounted_reply` and the status `infra_error`, and
the client does not get that reply. All other parts are the
same in each arm. If the engine or the endpoint needs a key, put the key in
the environment variable `PHASE0_API_KEY`. The command writes the key in no
file.

`--no-engine-door` runs arm B or C with `--endpoint-url` and no engine door.
The nightly live client check uses it, because the door holds each engine
reply until it is complete. The relay then counts each client request as one
model call, with the usage of the endpoint reply, as in arm A. The command
still erases the engine cache at `--engine-url` before each run. Its rows
have `engine_door` false. They count client requests, not engine calls, so
they do not compare with the rows of a round. The command refuses the option
in arm A and together with `--engine-door`.

`--client-label LABEL` gives each client container the Docker label LABEL,
so that the caller can remove the containers that a stopped command leaves.

`--arm both` runs arm A and arm B of each task and seed with one command.
`--tasks` and the other options work as in a one-arm command.

```
python3 scripts/eval/phase0.py SUITE --arm both --seeds 1,2 --out OUT \
    --grader-image "$SANDBOX_IMAGE" --client-image phase0-client:2.2.7 \
    --engine-url http://127.0.0.1:8080 --endpoint-url URL --engine-door HOST:PORT
```

The command finishes the two arms of one task and seed before it starts the
next task. The first, third and each later odd seed in `--seeds` has the order
A, B. The second, fourth and each later even seed has the order B, A.
The rows and records of arm A are in `OUT/A`, and those of arm B are in
`OUT/B`. Each row has the arm `A` or `B`, never `both`.
`PHASE0_API_KEY` goes only to the endpoint in arm B. The bare engine gets no
key in arm A. `--arm both` needs `--endpoint-url` and `--engine-door`, and it
refuses `--no-engine-door`.
Compare the two arms with this command:

```
python3 scripts/eval/phase0_compare.py --a OUT/A --b OUT/B
```

The same command again continues after the last row. This holds also for
`--arm both`: the command does only the runs that have no row in `OUT/A` or
`OUT/B`, in the same order. To do a run again,
remove its row from `runs.jsonl`. If a command stopped while it wrote a row,
the last line is not complete: the next command removes that line, says so,
and does the run again. It refuses a file with a damaged line before the
last line, and changes nothing. The command refuses to continue rows that a
command with other settings wrote: use one `--out` folder for one arm and one
suite. The command also refuses a seed that is two times in `--seeds` and a task
that is two times in `--tasks`.

One command at a time writes into one `--out` folder. The command holds a lock
on the folder until it ends. A second command on the same folder stops at
once and changes nothing.

One command at a time uses one engine, because each run must start with an
empty engine cache. The command holds a lock for the address in
`--engine-url` until it ends. A second command with the same address stops at
once, also when it has another `--out` folder. The lock is a file in the
temporary folder, so it holds only for the commands of one user on one host.

`--arm both` holds the lock of `OUT/A`, the lock of `OUT/B` and the lock of the
engine for the full command, also between two runs.

The command makes the `--out` folder for its owner only. It refuses a folder
that other users can open, because the records hold task text and grader output.

### One run

One run is one task with one seed. For each run the command:

1. Makes a new work folder from `seed/`, and reads the messages of the task.
   If a message is no UTF-8 text or has a null character, the run starts no client: its row has the
   status `infra_error`, and the command continues with the next run.
   Then it erases the cache of each slot of the engine at `--engine-url`, in
   each arm, so no run starts with the cache of the run before. The engine
   (`llama-server`) permits this only when it was started with
   `--slot-save-path`. If the engine does not erase a slot, the run starts no
   client and its row has the status `infra_error`.
2. Starts a new client container with no network. The container has three
   mounts: the work folder, the client configuration and the socket of the relay.
   For a task with `image`, the container starts from that image and also mounts the client image.
3. Starts the client in the work folder (the working directory and `PWD`).
4. Puts the relay (`phase0_relay.py`) between the client and the model. The
   relay keeps each request and each reply, applies the limit of the run and
   adds the seed of the run to each request. It serves only the route
   `/v1/chat/completions`. It sends the `x-` headers of the client to the
   model, because they name the client session. It follows no redirect.
5. Copies the work folder when each request of the client arrives, and
   grades the copy. The request is in the line of the relay from its arrival,
   and a stream request gets a comment line while its check runs. A request
   that arrives during the check of another request thus keeps the state of
   its own arrival. The command grades one more time after the client ended.
   The row keeps this last result in `check`.
   A work request gets its grade when the same client session sends its next
   work request, or when the client ended. A work request whose reply has no
   tool call asks for no action, so it gets its grade when its reply ends.
   The header `x-opencode-session-id` names the session. A subagent of the
   client is a session of its own, so its start does not close the request of
   its parent, and a later edit of the parent does not change the grade of
   its last request. The header `x-opencode-session` is the same for a parent
   and its subagents; the relay sends both headers to the model.
   Each grade has `check`: the verdict of the whole check. This is the label
   of section 5 of the task specification. If the task names its
   `obligations`, the grade has one more field, `outcome`, for the progress:
   it is `pass` when the check prints `<name>: met` for each obligation of the
   messages sent so far, also when an obligation of a later message makes
   the check fail. For a task with no obligations, `outcome` is `check`. The
   grade of the run tests the whole task.

The grader, its output, the records and the key are not in the client
container. The relay sends one request at a time to the model, in the order of
arrival, so the speed of the model does not change which request gets the last
tokens of a run. Before each next message, the command waits until no request
is in flight, so the tokens of a late side call count first.

The grade of a row is `pass` only for a delivered run: the final work folder
passes the check, the run is inside its limits, and the client got each
message of the task. If a limit ended the run before a message, the
obligations of that message count as not met. A run with the status
`infra_error` has the grade `unverified`: the harness could not measure the
run, so the check alone cannot say that the run is delivered. The row keeps
the result of the check in `check`.

### The two counting rules

A work request is a model request that has tool definitions. A side call is a
model request that has none, for example the title call of the client.

Each run has a limit of calls and a limit of tokens. The command has two budgets:

| Budget in the row | Option | The limits come from | Tokens that count |
| --- | --- | --- | --- |
| `all_tokens` | none | `limit_calls` and `limit_tokens` of the task | the prompt tokens and the generated tokens |
| `generated_tokens` | `--generated-token-budget` | `limit_calls` and `limit_generated_tokens` of the task, or else the table in `phase0.py`, by the size group of the task | the generated tokens |

The size group is the field `stratum` of the task: `short`, `medium` or `long`.
[The report page](../../docs/reports/4.0/generated-token-budget.md#the-limits-of-a-run) gives the values and their rule.
With the option, the command refuses a task that has no `limit_generated_tokens` and no known size group.

The rules are those of the task specification of the 4.0 plan. In rule 2, `limit_tokens` is the token limit of the run.

1. **Calls.** In arm A, each request that the relay sends to the model is one
   model call: a work request, a side call, and also a request that fails. In
   arm B or C, each request for `/v1/chat/completions` at the engine door is
   one model call, also a second try of the endpoint. A request of the client to the endpoint is then
   no model call. The relay admits `limit_calls` model calls. The client can do the actions of the last
   admitted request, and the grader grades them.
2. **Tokens.** The count is the total that the engine reports for each model
   call. With `--generated-token-budget`, only the generated tokens of that total count. The relay accepts a total only if it is the sum of the prompt tokens
   and the generated tokens of the same reply. Each request can generate only what is
   left of `limit_tokens`: the relay sets the output limit of the request to
   that number. A request that names no output limit gets the value of
   `--output-tokens`, or what is left of `limit_tokens` if that is less. This
   rule holds for each arm and for each kind of request. The records of P0-5
   and of the two C1 collections were made before this rule: there, such a
   request could generate all that was left of the run. The relay knows the size of a prompt only from the reply. So
   the relay holds each reply until it is complete. If the count then passed
   `limit_tokens`, the client gets the refusal text in place of the reply, and
   the record has `withheld`. The client thus does no action that the limit
   does not cover. The row keeps the full count, which is above the limit.
   Such a run is outside its limits, so the grade of its row is `fail`, also
   when the final work folder passes the check. The relay does not count a
   prompt before it sends the request: the size of the output is not known
   then, and the endpoint of arm B or C can change the prompt.
   With `--generated-token-budget`, a valid run cannot pass its token limit, because each request can generate only what is left.
   When no token is left, the relay refuses the next request. The grade then comes from the final work folder.
   The same holds when the client exits because it cannot use the reply with the last token: the stop is `token_limit`.
   If tokens are left after such a reply, the row has the status `infra_error`.

The relay sends the reply headers of a stream request of the client at once. While the
request waits for its turn, and while the relay holds its reply, it gets one
comment line every 5 seconds, so the client does not stop waiting. Each other
request gets its headers with the complete reply: a request with no stream, and
each request at the engine door.

When a limit refuses a request, the run stops: that request and each later
request get a short final text with no tool call, and the model does not get
them. The command sends no more messages of the task. It also sends no next
message when no call or no token is left. A run has no time limit.

A reply with no prompt count, no generated count or no total (an error of the model,
for example) also stops the run. A total that is not the sum of the two other
counts does the same. The relay cannot know what is left, so it admits no more requests.
The client gets the refusal text in place of that reply, so it does no action of it.
The row has the status `infra_error` and the stop `usage_unknown`. A count
that is no whole number from 0 is no count: the run stops in the same way.
The relay reads the full reply of the model also when the client went away
before the reply, so the tokens of that reply count. The row has the status
`infra_error` if a request has no valid count, also when a limit stopped the
run before that reply came.

A reply that reports more generated tokens than the relay permitted stops the run in
the same way. The row keeps the reported count and has the stop
`usage_over_allowance`.

One error reply does not stop the run: a context refusal. The engine sends it when a
request is too long for its context. It has the HTTP status 400, and its JSON body has the
`error.type` `exceed_context_size_error`. These rules apply to it in each arm:

- It counts as one model call with 0 tokens. The row counts it in `context_refusals` and not in `upstream_errors`.
- The sender gets the error of the engine, and the relay admits the next request. The client can then
  make its session shorter and continue.
- A stream request of the client gets the error as one `data:` event, because the relay sent the status 200 before.
- At the engine door, the endpoint gets the status 400 and the unchanged body. The endpoint recognizes an error
  of the engine by its status, and it passes the error on to the client.
- A client that repeats the refused request stops at the call limit.
- If the client exits with an error after a context refusal, the row has the status `infra_error`.

Rows with no `context_refusals` used an older rule: a context refusal stopped the run like each other error
reply. Do not mix these rows with newer rows. To replay such a run with `phase0_replay.py`, use the driver commit of its row.

A request that gets another error reply (not HTTP 200) also makes the status
`infra_error`, and `upstream_errors` counts such requests. The client gets
the refusal text in place of the error reply. The relay admits the next
request if the error reply has a token count.

A client can end while a request is in flight (its title call, for example).
The command waits for that reply before it writes the row, so the tokens
count. This wait has no time limit when the client ended correctly. In arm B
or C the engine door stays open during the wait, so the endpoint can make the
calls of that request. If the client broke, the command waits 10 seconds
only. Then the relay cuts its connection to the model or the endpoint for
each request with no reply. Such a request has `unfinished` in its record,
and the client gets no late reply. The command grades the final work folder
after it removed the client container.

The grader has a time limit, `grader_timeout_s` of the task. A grader that
does not stop at the limit gets a kill signal 5 seconds later, and the grade
is `grader_error`. The command stops `docker run` 305 seconds after the limit
of the check, timed from the call, and then removes the container. The 300
seconds of that allowance are for a slow start and removal. The section
[Time outside the check](../../docs/reports/confirmation-split.md#time-outside-the-check)
gives the measure. If docker cannot remove it, the reason of the grade names
the container.

If the launch of the client fails on a later message, the row keeps the
messages and the client exits before it, and `error` names the message.

### The records

```
OUT/runs.jsonl               one row for each run, also for a run that broke
OUT/requests/<run>.jsonl     one record for each request of the run, in order
OUT/workspaces/<run>/        the work folder after the run
OUT/client/<run>.log         what the client printed
```

`<run>` is `<task>-<arm>-s<seed>`. A row has:

- `status`: `ok`, or `infra_error` with `error` (the client, the model or a
  local step broke);
- `stop`: `call_limit`, `token_limit`, `usage_unknown`,
  `usage_over_allowance`, `uncounted_reply` or `client_ended`;
- `check` and `check_reason`: `pass`, `fail` or `grader_error`, for the final
  work folder, and the first line of the check;
- `grade`: `pass` only for a delivered run. It is `unverified` when the
  status is `infra_error`. It is `fail` when `check` is `pass` but the run
  passed its token limit or the client did not get each message, and
  `grade_reason` tells which. In all other cases it is `check`;
- `obligations` and `obligations_met`: how many obligations the task names,
  and how many the final work folder meets. An obligation of a message that
  the client did not get counts as not met;
- `grader_errors`: the number of grader runs of this run that broke;
- `grader_runs` and `grader_s`: how many checks of this run started a grader, and the seconds of these graders together.
  The restore of the protected files comes before the start of the grader, so its time is not in `grader_s`.
  A grader that still runs when the harness makes the row counts, with its seconds until then.
  A reused grade starts no grader and adds no seconds, so `grader_s` alone does not show the saved time. Older rows do not have these fields;
- `budget`: `all_tokens` or `generated_tokens`, the tokens that count for `limit_tokens`. Older rows do not have this field, and their budget is `all_tokens`;
- `engine_door`: true when the command opened an engine door, else false. Older rows do not have this field;
- `limit_calls` and `limit_tokens`: the limits that the run applied;
- `messages` and `messages_sent`: the messages of the task, and how many the client got;
- `task_image`: the `image` of the task, or null for a task with none;
- `work_folder`: the `work_folder` of the task, or null for a task with none;
- the six fields of the task that the command only carries (`stratum` and so on);
- the counts (`calls`, `tokens`, `prompt_tokens`, `generated_tokens`, `side_calls`, `engine_calls`,
  `refused_requests`, `requests_without_usage`, `upstream_errors`), `wall_s`, and the context
  (the suite hash, the two image identifiers, the driver commit);
- `context_refusals`: the model calls that the engine refused because the request was too long for the context.
  Older rows do not have this field;
- `gpu_s`: the GPU seconds of the run. It is the sum of `elapsed_s` of the records that have a `call` number.
  A refused request adds nothing. A call with no reply at the end of the run has no time, so it also adds nothing.

`driver.py report OUT/runs.jsonl` summarizes one arm. `runs` counts all attempts.
The final workspace state comes from the final check, even when a budget or infrastructure fault prevents delivery.
`pass_rate` measures workspace passes among all conclusive final checks.
`delivered` measures deliveries among valid runs with conclusive checks and a known delivery outcome.
`not_valid` counts infrastructure errors. `final_check_errors` counts indeterminate final checks.
`check_errors_of_all_checks` also includes intermediate check errors.
`generated_tokens` and `gpu_hours` are sums over all attempts, also over runs that are not valid.
`delivered_per_gpu_hour` divides the deliveries by `gpu_hours`. These three values are null when a row has no `gpu_s`.
`obligations_met` gives the share of obligations met in valid runs with conclusive checks.
`obligations_met_share_of_each_long_task` gives the long-task shares in order of size.
`session_scripts` gives the same measures for tasks with multiple messages.
Report each arm separately with this command.

Earlier records need no migration. The generic driver stores its workspace verdict in `grade`.
Phase 0 stores the final check in `check` and the delivery result in `grade`.
The old check values `pass`, `fail` and `grader_error` mean `PASS`, `FAIL` and `INDETERMINATE`.
Without a separate check, a recorded Phase 0 delivery pass establishes a workspace pass.
A delivery failure alone can mean the run exceeded its budget.
An `unverified` delivery alone cannot establish whether the grader ran.
The reports count these rows under `missing_check_evidence` and exclude them from grade measurements.
They reject unknown states and contradictions between a state and its check.

A request record has `request` (its number in the order of arrival), the
request as the sender sent it, the reply, `kind` (`work`, `side`, or
`engine_call` for a call of the endpoint at the engine door), `session`,
`call`, the token counts and `elapsed_s`. Each record of a client request has
`observed`: the grade of the work folder when the request arrived. The first
request observed the seed. A work record also has `grade`: the grade of the
work folder after the actions of that request. A refused record has `refused` and no reply.
The request's outer `grader_state` describes its post-action check.
Side calls, engine calls and refused requests have no post-action check. Their post-action state is `UNCHECKED`.
A side call can still have a conclusive arrival observation.
Within `observed` and `grade`, the state follows the whole workspace check.
The separate `outcome` can show a pass for the obligations due so far.
`reused` in `observed` and `grade` is true when the copy of the work folder was equal to the last graded copy of the run.
Then no grader ran for this check: the record has the verdict of that copy, with the label for the messages sent so far.
Two copies are equal when each path, type, mode, file content, link target and modification time is equal, also the times of folders.
The harness compares the copies before it restores the protected files. When a part of a copy cannot be read, the grader runs and nothing is stored.
A check that still runs has no grade, so an equal copy that arrives meanwhile starts its own grader.
A broken check is never reused, and the final work folder always gets a new grader run. Older records do not have `reused`.
`context_refused` is true when the engine refused the request because it was too long for the context.
The reply of the record is then the error of the engine. Older records do not have this field.
A record with `withheld` has the reply of the model, which the client did not get. The folders `requests/` and
`runs.jsonl` hold grader output: keep them on the evaluation side.

## P0-5: the comparison of the arms

P0-5 compared three ways to run the same client. A used the bare engine.
B masked old tool results and checked the form of each reply. C used the same reply check with a ledger and a compiled prompt, which release 4.0 does not have.
Compare the three output folders with Python 3.9 or later.

```sh
python3 scripts/eval/phase0_compare.py --a out-a --b out-b --c out-c
```

Each arm must have one row per task and seed, with the same pairs in all three arms.
Use the same suite, model, context limit, output limit, budget, grader image, client image, and clean harness commit.
The command reads the request file for each run. Its Markdown tables contain aggregate measures and anonymous differences.

### Measures

| Measure | Counting rule |
| --- | --- |
| Delivered | Credit a delivery when the status is `ok`, the grade is `pass` and the final check passed. Every scheduled task and seed stays in its arm for Gate G0. Unverified deliveries earn zero credit. |
| Share of hidden checks | Average the shares from conclusive final checks. For named obligations, divide `obligations_met` by `obligations`. Otherwise use 1 for `PASS` and 0 for `FAIL`. An empty sample has no mean. |
| Turn | Count each request record of kind `work`, including a refused request. |
| Tool call | Read every work request in arrival order. Count an assistant call when its matching result first appears. Use the session and call identifier to count it once. This retains earlier calls when the client replaces old messages with a summary. |
| Call signature | Use the tool name and its arguments. Serialize a JSON object with sorted keys. For other arguments, keep the original text. JSON is the data format of the records. |
| Failed call | Use the client error form from the prototype ledger at `c2204f0b`. The result starts with `{"error":` and consists of exactly an error object and empty `content` list. Also count a shell result whose last line is `Exit code: N` with a nonzero exit code. |
| Repeated identical call | Count each call after the first with the same signature in the run. |
| Repeated file read | Count a read if the run already read that path since its last edit or write call on the path. Resolve relative paths from the client working directory. |
| Repeated failed action | Count each failed call after the first failure with that signature in the run. |
| Regression | A partial pass has `observed.outcome` of `pass` and `observed.check` of `fail`. Count it once if any later grade loses a previously reported `<name>: met` line. For any other observed pass, count it once if a later observed outcome is `fail`. Count only conclusive observations and report how many work observations lack a verdict. |
| Prompt tokens | Use the engine's `prompt_tokens` from work records in A and `engine_call` records in B and C. Count each measured call above 16,384 tokens. |
| Wall time | Use each work record's `elapsed_s` for turn time. Use the row's `wall_s` for run time. Both use seconds. Omit absent measurements from medians. |
| Generated tokens | Add the `completion_tokens` of all model calls in all runs. Title calls count. |
| GPU hours | Add `elapsed_s` of each record with a `call` number, and divide by 3,600. Older records have these fields too. A client request that the endpoint answers has no `call` number, so it does not count again. |
| Delivered per GPU hour | Divide the delivered runs by the GPU hours of all runs, also of the runs that are not delivered. With zero GPU hours, the table shows `n/a`. |
| False completion | Count a stop of `client_ended` only when the final workspace state is `FAIL`. The prototype adds no completion note, so its false-alarm rate has no measurement. |

Table 1 gives a row per arm for all runs, each size group, and the session scripts.
A session script has more than one input message. The four repeat and regression columns give the total and the mean per run.
Two work requests from one session can overlap. The earlier request can finish without a post-action check.
Its arrival verdict stays in the record. The comparison excludes that request from regressions and counts it once in the missing observations.
The regression total counts confirmed losses. A missing work observation can hide a loss, so the regression mean then shows `n/a`.
An empty group has a count of zero. Its mean and median appear as `n/a`.

Earlier published tables counted every `client_ended` stop with `check != "pass"` as a false completion, including broken checks.
Those tables also averaged hidden-check shares over all runs. With no named obligations, any final check other than a pass contributed zero.
To reproduce the archived table, use the comparison command from commit `93ead403` with the original three output folders.
The registered delivery count and its paired probabilities use every scheduled attempt under both rules.

### Decision rule

For each task, subtract A's delivery count from the other arm's count across the same seeds.
The one-sided probability is the fraction of all sign assignments with a sum at least as large as the observed sum.
For a decrease, change the signs of the differences before the test.
A probability at or below 0.10 counts as evidence in that direction.

- **GO** if C delivers more than A by this test.
- **STOP** if B and C each deliver fewer than A by this test.
- **NO DIFFERENCE** in all other cases.

The command also reports six design checks, F1 through F6.

- F1 holds if C delivers at most as many medium and long runs as B.
- F2 holds if A delivers at least three more short runs than C.
- F3 adds repeated reads, repeated failed actions, and regressions for each run. Average the sum over seeds for each task. Test the increase from A to C. If either arm lacks a verdict for a work observation, report F3 as unmeasurable.
- F4 moves to Phase 3.
- F5 requires two people to label the failed long runs without knowing the arm.
- F6 uses the median of all measured turn times for each task and arm. Test the increase from A to C. Report the pooled medians for A and C. If either arm lacks a turn time for an entire task, report F6 as unmeasurable.

### Two arms: Gate G2, line 5

Without `--c`, the command compares A and B only:

```sh
python3 scripts/eval/phase0_compare.py --a out-a --b out-b
```

It prints Table 1, the result for line 5 of Gate G2 with the exact probability, and the sorted differences of each size group.
The result is **BELOW** if B delivers fewer than A by the test above, and **NOT BELOW** in all other cases.
Gate G0 and the design checks need arm C, so the command does not print them.
[Registration of the Level 1 check](../../docs/reports/4.0/level-1-check.md)

### Registered run rules

A test of one switch compares two endpoint arms, with the switch off and on, and not the endpoint with the bare engine. Only two endpoint arms give pairs with equal replies until the mechanism acts. See [ADR 0024](../../docs/adr/0024-a-mechanism-needs-a-measured-gain.md).

These rules govern each round that is registered under this section.

- **Count before the round.** On the stored records, count the tasks that have one or more undelivered runs of the switch-off arm in which the part acts. If the registered primary measure is another measure, count the tasks in which the part can change that measure. The registration of the test defines when a part acts. With fewer than four tasks, the round does not start. Three tasks give a p-value of 1/8 at best, and the limit of the test is 0.10. The start rule of experiment V1 is in [the candidate path page](../../docs/reports/4.0/candidate-path-v1.md#stop-rule-before-a-rental).
- **Count after the round.** The results page gives the same count again, with the same definition, before it gives the outcome. With fewer than four tasks, the outcome is NOT TESTED. Nothing is deleted for that outcome. The exception: if delivery is below by the registered test, and the part acted in four or more tasks, in delivered or undelivered runs, the outcome is Harm.
- **Parts named.** Each results page names the parts that were on, off and not built, with a link to [the pipeline inventory](../../docs/reports/4.0/pipeline-inventory.md). It makes no statement about ATLAS as a whole while a part is not built.
- **Scope.** These rules apply only to rounds that are registered after this change.

The next rules are about the compute. They apply to rounds and to replays, but only to experiments that are registered after the change that added these rules.
Experiments that were registered before keep their rules, their thresholds and their results.

- **Budget.** The primary inference budget is the number of generated tokens. It is equal for all arms. [The fairness check](../../docs/reports/4.0/generated-token-budget.md) compared the GPU time of the stored configurations at this budget.
- **The option of the harness.** A new Phase 0 round uses the option `--generated-token-budget` for each arm. [The two counting rules](#the-two-counting-rules) describe it. A replay sets its own limit of generated tokens for each request.
- **Records.** Each experiment records the prompt tokens, the number of calls, the GPU seconds and the wall-clock time.
- **All inference counts.** All inference that ATLAS starts itself counts in the budget and in each record. This includes candidates, repairs, checks by a model, title calls and calls to a second engine.
- **GPU seconds.** The GPU seconds of a run are the time in which the engine works on one or more model calls of the run. A program that runs calls in parallel counts the time that the calls share one time only. Compare arms only when they ran on the same card.
- **Measures.** Each result page gives the delivered tasks and the delivered tasks for each GPU hour, side by side, for each arm.
- **Guard.** Each result page gives the GPU seconds for each 1,000 generated tokens of both arms. When the two values differ by more than 5 %, the page says that the compute was not equal and gives the cause. The outcome Gain then also needs that the new arm has at least as many delivered tasks for each GPU hour as the other arm.

The next rules are about the cap of a round. They apply only to rounds that are registered after the change that added these rules.
[`round_budget.py`](round_budget.py) does the count. Its option `--help` gives the arguments.

- **Block time.** The cap counts the time of the blocks on the card, from the start to the end of each block, with the smoke checks. It does not count only the time of the model calls. A block with no end counts with its requested minutes.
- **Before the first scored run.** Run `round_budget.py check`. It refuses a round whose forecast is above the cap. It writes the limits to `limits.json` in the round folder one time, and they do not change after that. Give it the usable cap: the registered cap minus the hours that you keep for other work on the machine.
- **Files.** Keep the files of a long run out of `/tmp`, because the development server deletes old files there. Name each file and folder that the round needs in `--needs`.
- **Before each block.** Run `round_budget.py next` in the loop that starts the blocks. It prints the hours that are left and the projected total, and adds the line to `budget.log`. It stops the loop when all runs are complete, when the time is too short for a block, or when the last block gave no run.
- **Duties of the session.** Read the last line of `budget.log` after each block. The registration names its rule for an ALERT. On an ALERT, act by that rule, and write a dated public note before the next seed starts. The ALERT does not stop the loop and does not change a limit.

```bash
round=$HOME/example-round
while python3 scripts/eval/round_budget.py next "$round" --rows "$round"/{bare,endpoint}/runs.jsonl; do
    bash "$round/booking.sh" "b$(date -u +%d%H%M%S)" 360 || break  # a block with an error needs a person
done
```

The next rules are about the length of a booking on the home card. They apply only to rounds that are registered after the change that added these rules.
The night window is the time that the booking service keeps for the nightly run. These rules do not change the window, the limit of a booking or a guard.

- **Length.** Ask for the minutes that are left before the night window, and for at most 120 minutes. The 10 minutes of cleanup after a booking must also end before the window.
- **Shortest booking.** Do not ask for fewer than 45 minutes. Wait for the end of the window.
- **Last run of a block.** Start no run that cannot end in the block. The registration gives the reserve in minutes for each run. The reserve comes from the measured run times.

[The card time of the home card](../../docs/reports/4.0/home-card-time.md) gives the measurement behind these rules.

For rounds registered after [ADR 0027](../../docs/adr/0027-prospective-mechanism-elimination-rules.md) merges on `dev`, ADR 0027 adds prospective elimination, proxy-number and integrated-testing rules. Each such round reports 95 % two-sided task-level bootstrap intervals for both mean task delivery rate difference (ON minus OFF) and relative change in `delivered runs / total GPU hours` (counting all scheduled runs, ON compared with OFF), using a draw count and fixed seed registered before the first scored run. Earlier rounds keep their registered rules, thresholds and consequences.

This paragraph is for the rounds that were registered with the private suite tag `phase0-development-split-v1`. It is not a rule for a new round.
The registration of a new round names the suite tag of that round. The option of the harness, in the rules above, gives its limits.
The prototype commit and the table of seeds below are only for the comparison of the three Phase 0 arms ([#1092](https://github.com/inferstep/ATLAS/issues/1092)).
A round with this tag uses the limits of the calibration.
The SHA-256 fingerprint of its suite is `105de2ee67fe28e710dae03eb1e4b8f670fdeffa6c64d6ccdbc020f4ae848e0f`.
The calibration report gives the limits and image identifiers. [Development split](../../docs/reports/phase0-development-split.md)

The registered protocols pin their images by the image ID. Do not build these
images again for a registered run: a new build gives another ID.

A new round uses the grader image below and the client image with ripgrep, `phase0-client:2.2.7-ripgrep`:
`sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d`.
[The rule for the two client images](../../docs/reports/4.0/registered-artifacts.md#rule-for-the-two-client-images)
says which round uses which image. That page also gives the archive of the new image.

The earlier registered protocols pin the two images below. The project
keeps one private archive of both images on a second machine, made on 2026-12-12.

- Grader: `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`
- Client: `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`
- SHA-256 of the archive: `b9b3f87a71e76e1fd36f2866e93307a89e4ad619977e6bfc3942bf2d8f4c0332`

To restore the images, check the SHA-256 of the archive and run
`docker load -i ARCHIVE`. Docker must use the containerd image store, because
these IDs are the IDs of that store. Then compare the two IDs with
`docker image inspect --format '{{.Id}}' IMAGE`. Keep the archive until no
registered protocol needs these images.

Use the clean merge commit of this comparison command for the harness.
Use the engine launch and prototype at `c2204f0b` from the accepted handoff. [Prototype handoff](../../docs/reports/p0-5-prototype-acceptance.md)

| Seed | Repair seed | Arm order |
| --- | --- | --- |
| 3 | 6 | A, B, C |
| 4 | 7 | B, C, A |
| 5 | 8 | C, A, B |

Give each arm its own output folder. For each task and seed, run all three arms together in the listed order.
The full round has 72 runs per arm across the 24 tasks.
Start a new triple only if the booking has at least 45 minutes left.
If the booking stops a run, restart that run in the next booking. Count these restarts in the report.

Stop the round if a harness or grader fault makes a run unverified. Report the fault as a new work item.
After the fix, start the round again with new seeds. Classify each failed run from its record.

| Group | Evidence |
| --- | --- |
| Confirmed defect | The record shows a specific fault. Examples include an upstream error, a reply check error, or a count error. Another example is a fact in the transcript that the failed turn's prompt omits. |
| Wrong output with the correct facts | The prompt of the failed turn contains the facts needed for that step. |
| Not decidable | The record cannot establish either cause. |

Run one repair round if a failed run confirms a prototype defect or if F3 or F6 holds.
After the repair, use only that round to decide the gate.
Keep the records in a private folder on the development server. Publish their SHA-256 fingerprint with the report.

## The verifier bench inputs (experiment L3)

Experiment L3 tests the turn verifier on the stored work requests of Phase 0.
[Registration](../../docs/reports/4.0/verifier-bench-registration.md) gives the inputs, the rules and the limits.
These commands need no model, no endpoint and no GPU.
Run the first command on the public fixture:

```sh
python3 scripts/eval/verifier_bench_inputs.py tests/fixtures/verifier-bench
```

It prints the count of labelled requests and one count for each reason that a request has no label.
Add `--labels FILE` to write one JSON line for each labelled request.
Add `--jobs FILE` to write one JSON line for each stored work reply, with its job and the label of that job.
The [failure report](../../docs/reports/4.0/verifier-failure-report.md) uses the jobs. The registered labels do not use them.
On a private output folder of `phase0.py`, keep `FILE` in that private folder.

Replay one stored run of arm A with its stored replies. The replay needs docker for the client and the grader.

```sh
python3 scripts/eval/phase0_replay.py OUT-A t01-A-s9 SUITE --out replay \
    --grader-image "$SANDBOX_IMAGE" --client-image phase0-client:2.2.7 [--stop-after N]
```

The replay starts from the seed folder of the task. It never starts from a final work folder.
With `--stop-after N-1`, its final work folder is the work folder before the stored request N.
The command prints request numbers and counts only.

Make the private inventory of set T3 from the round folder and a full replay of each run of arm A in `REPLAYS/RUN`.
Keep `OUT` private. The command prints hashes and counts only.

```sh
python3 scripts/eval/verifier_bench_inventory.py ROUND REPLAYS OUT
```
`verifier_bench_rules.py` holds the registered statements, the threshold and the decision rules.

### The scores of step B

`verifier_bench_scores.py` scores the stored reply of each labelled request with one arm.
It appends one JSON line for each request to `OUT/ARM.jsonl`, and it skips each request that the file has.
Keep `OUT` private. Run the arms without a model on the public fixture:

```sh
python3 scripts/eval/verifier_bench_inputs.py tests/fixtures/verifier-bench --labels labels.jsonl
python3 scripts/eval/verifier_bench_scores.py score free-facts tests/fixtures/verifier-bench labels.jsonl OUT
python3 scripts/eval/verifier_bench_scores.py score gate tests/fixtures/verifier-bench labels.jsonl OUT
```

The self-check and the control need the stock engine: add `--engine URL --key-file FILE`.
GLiDE needs its model folder: add `--glide MODEL`, and run the command in its image with no network.
`check LABELS OUT` gives the coverage and the counts of each file. `decide LABELS OUT` gives step B: the line values, the decisions and the count behind each share.

`verifier_bench_result.py` prints each table of `docs/reports/4.0/verifier-bench-result.md` from the label file and the folder of the score files.
It needs no model, no network and no GPU, and it runs on a CPU in about one minute:

```sh
python3 scripts/eval/verifier_bench_result.py LABELS OUT
```

Each interval is a 95 % bootstrap interval: 2,000 draws of whole tasks from the seed 415, as constants in the script.

## The claim test of the turn verifier

The claim test measures the turn verifier on new public exercises.
[Registration](../../docs/reports/4.0/verifier-claim-test.md) gives the exercises, the runs, the two tests and the stop rule.
`verifier_claim_suite.py` builds the suite from a checkout of exercism/python and a checkout of exercism/go, each at its registered commit.
It writes `suite.json` and `order.json` and prints the counts and the SHA-256 of both files. `SUITE` must be a new folder outside the repository:

```sh
python3 -I scripts/eval/verifier_claim_suite.py PYTHON_CHECKOUT GO_CHECKOUT SUITE
python3 scripts/eval/driver.py check SUITE --image phase0-grader:gf551-pinned
```

`verifier_claim_test.py` reads the private files of the runs. Keep each file private. It needs no model, no network and no GPU:

```sh
python3 scripts/eval/verifier_claim_test.py mixed JOBS SUITE/order.json trial
python3 scripts/eval/verifier_claim_test.py keys JOBS SUITE/order.json KEYS
python3 scripts/eval/verifier_claim_test.py result JOBS SUITE/order.json OUT STATES
```

`JOBS` is the file of `verifier_bench_inputs.py --jobs`. `mixed` counts the exercises with a good and a bad candidate, and it reads no score.
`keys` writes the run and the request of each candidate, and `verifier_bench_scores.py score` reads `KEYS` as its label file.
`STATES` is `claim-states.jsonl`. This Go test writes it into the records folder:

```sh
cd services/proxy && ATLAS_CLAIM_ROUND=RECORDS go test ./internal/verifier/ -run TestClaimStates
```

## The official Aider Polyglot program

The external evaluation uses the official program of [Aider](https://github.com/Aider-AI/aider) with all 225 exercises, the original prompts and two tries.
[The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md) gives the official method, its sources and each difference that stays.

Clone Aider at the commit of that page as `AIDER`. Build the official image, and then the image with the exercises and the packages. The builds need the network:

```sh
docker build --file AIDER/benchmark/Dockerfile -t atlas-aider-official-base:gf1680 AIDER
docker build --build-arg AIDER_IMAGE=atlas-aider-official-base:gf1680 -t atlas-aider-official:gf1680 \
    - < scripts/eval/aider-polyglot/Dockerfile.official
```

Check the exercises of one language: `cpp`, `go`, `java`, `javascript`, `python` or `rust`. The check needs no network, no model and no graphics card.
`OUT` is a folder outside the repository, because the logs hold text of the tests. The command skips each exercise that `OUT/LANGUAGE.jsonl` has:

```sh
docker run --rm --init --network none --cpus 2 --memory 6g -v "$PWD:/atlas:ro" -v OUT:/out atlas-aider-official:gf1680 \
    python3 /atlas/scripts/eval/aider_official_check.py check LANGUAGE /out
```

After all six languages, write the data file:

```sh
python3 scripts/eval/aider_official_check.py merge OUT docs/reports/4.0/data/aider-polyglot-official-check.json
```

The program runs with no network: its container reaches one Unix socket, and behind the socket is the engine for the bare arm or the endpoint for the ATLAS arm.
`SOCKETS` is an empty folder of the server that runs the program. `PORT` is the port of the engine or of the endpoint on the machine where you give this command.
The command makes the socket and holds it. Use one folder for each arm, and remove an old `SOCKETS/sock` first:

```sh
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -R SOCKETS/sock:127.0.0.1:PORT SERVER
```

Run the official program for one arm. `ARM` is a name for the run, and `OPENAI_API_KEY` holds the key of the endpoint, or any text for the engine.
`RESULTS` is a folder outside the repository. `KEYWORDS` selects exercises by a part of their path, for example `go/exercises/practice/forth,rust/exercises/practice/say`.
Remove `--keywords "$1"` and `KEYWORDS` for all 225 exercises. `phase0-client/forward.js` connects port 8080 of the container with the socket.
It needs its own output file: it makes its output non-blocking, and the official program stops at a long reply when both share one output:

```sh
docker run --rm --init --network none --cpus 2 --memory 6g \
    -v RESULTS:/results -v SOCKETS:/relay:ro -v "$PWD/scripts/eval/phase0-client/forward.js:/forward.js:ro" \
    -e OPENAI_API_BASE=http://127.0.0.1:8080/v1 -e OPENAI_API_KEY -e AIDER_BENCHMARK_DIR=/results \
    atlas-aider-official:gf1680 sh -c 'node /forward.js > /results/forward.log 2>&1 & sleep 1
        exec ./benchmark/benchmark.py "$0" --new --model openai/default --threads 1 \
            --exercises-dir /benchmarks/polyglot-benchmark --keywords "$1"' \
    ARM KEYWORDS
```

## The Aider Polyglot suite (engineering trial)

This suite of 40 exercises is an engineering trial. It supports no external claim, because it has its own client, limits and interface texts.

[The page of the public benchmarks](../../docs/reports/4.0/public-benchmark-suite.md) gives the rule that selects the 40 exercises, and the image ID of the round.
A clone of [Aider-AI/polyglot-benchmark](https://github.com/Aider-AI/polyglot-benchmark) at the commit of that page is `CHECKOUT`.
`SUITE` must be a new folder outside the repository, because the text of an exercise never enters the repository.
`scripts/eval/aider-polyglot/interfaces/` has the interface texts, which we wrote. The builder adds the text `<language>-<exercise>.md` to the prompt of that exercise, after its instructions.

Build the image on the grader image. The build needs the network. A new build gives a new image ID, so a round uses one image:

```sh
docker build --build-arg SANDBOX_IMAGE=phase0-grader:gf551-pinned -t atlas-aider-polyglot:gf1629 scripts/eval/aider-polyglot
docker image inspect --format '{{.Id}}' atlas-aider-polyglot:gf1629
```

Build the suite with this image ID, and check the controls. The check needs no network, no model and no graphics card:

```sh
python3 scripts/eval/aider_polyglot_suite.py CHECKOUT IMAGE_ID SUITE
python3 scripts/eval/driver.py check SUITE --image phase0-grader:gf551-pinned
```

Run the smoke test: the first task of each language, in both arms. [Phase 0 runs](#phase-0-runs) tells how to start the engine and the endpoint:

```sh
python3 scripts/eval/phase0.py SUITE --arm both --seeds 1629 --out OUT --generated-token-budget \
    --tasks cpp-complex-numbers,go-pig-latin,java-ocr-numbers,javascript-book-store,python-zebra-puzzle,rust-macros \
    --grader-image phase0-grader:gf551-pinned --client-image phase0-client:2.2.7-ripgrep \
    --context-tokens 32768 --output-tokens 4096 --engine-url URL --endpoint-url URL --engine-door HOST:PORT
```

No other run uses the seed 1629.

## The reader test of the turn verifier on public agent runs

[Registration](../../docs/reports/4.0/verifier-reader-test.md) fixes the data, the readers and the decisions of this test.
`verifier_reader_test.py` has three commands. Keep `INPUTS` and `OUT` private: they hold text of the public runs and scores.

Build an input file from files of `nebius/SWE-agent-trajectories`. This command needs the packages `pyarrow` and `transformers`.
It prints counts and hashes only. It stops if a task of the result is in the development input file.

```sh
python3 scripts/eval/verifier_reader_test.py build INPUTS TOKENIZER PARQUET... \
    [--without-tasks-of PARQUET...] [--development DEVELOPMENT-INPUTS]
```

Score the input file with one reader through an engine. `READ` is `self-check`, `pairwise` or `control`.
`READER` is `product`, `qwen3-14b` or `ministral-3-14b`: it names the model that the engine has loaded.
The command appends to `OUT/READER.READ.jsonl` and skips each item that the file has. Add `--tasks 20` for the valid-read check.

```sh
python3 scripts/eval/verifier_reader_test.py score READ READER INPUTS OUT --engine URL --key-file FILE
```

Print the tables of the report. This command needs no model, no network and no GPU.

```sh
python3 scripts/eval/verifier_reader_test.py report INPUTS OUT
```
