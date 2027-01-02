#!/usr/bin/env bash
# Run Terminus 2 on one task of Terminal-Bench 2.1 in both arms, one after the other.
# Usage: terminal_bench_pair.sh FOLDER POSITION TASK [ARMS]
#
# An odd POSITION starts with the arm `bare`, and an even one starts with the arm `atlas`. ARMS, for example `atlas`,
# replaces this order when one run is repeated. scripts/eval/README.md gives the setup of FOLDER:
#   harbor-env/  the environment of Harbor 0.32.0
#   tb21/        the checkout of the tasks
#   atlas.key    the key of the ATLAS endpoint
#   records/     the results: jobs/TASK.ARM and logs/TASK.ARM.log
# BARE_URL and ATLAS_URL are the addresses of the engine and of the endpoint. DOCKER_HOST is the Docker service.
set -euo pipefail
cd "$1"
position=$2 task=$3
arms="bare atlas"
(( position % 2 )) || arms="atlas bare"
arms=${4:-$arms}
: "${BARE_URL:?}" "${ATLAS_URL:?}" "${DOCKER_HOST:?}"
mkdir -p records/jobs records/logs records/configs

for arm in $arms; do
    name=$task.$arm
    url=$BARE_URL key=none
    if [[ $arm == atlas ]]; then url=$ATLAS_URL key=$(< atlas.key); fi
    # The time limit is the one of AA: 7,200 seconds, or the limit of the task if that is longer.
    harbor-env/bin/python - "$name" "$task" "$url" > "records/configs/$name.json" <<'PY'
import json, sys, tomllib
name, task, url = sys.argv[1:]
limit = tomllib.load(open(f"tb21/tasks/{task}/task.toml", "rb"))["agent"]["timeout_sec"]
json.dump({
    "job_name": name, "jobs_dir": "records/jobs", "retry": {"max_retries": 0}, "tasks": [{"path": f"tb21/tasks/{task}"}],
    "agents": [{
        "name": "terminus-2", "model_name": "openai/default", "override_timeout_sec": max(7200, limit),
        "kwargs": {"api_base": f"{url}/v1", "max_turns": 250, "model_info": {"max_input_tokens": 32768},
                   "llm_kwargs": {"timeout": 7200, "seed": 1678001}},
    }],
}, sys.stdout, indent=1)
PY
    # The debug log gives the time of each model request. A fault of one run does not stop the other arm.
    TZ=UTC HARBOR_TELEMETRY=off OPENAI_LOG=debug OPENAI_API_KEY=$key \
        harbor-env/bin/harbor run --yes --debug -c "records/configs/$name.json" > "records/logs/$name.log" 2>&1 \
        || echo "$name: harbor ended with a fault, see records/logs/$name.log" >&2
done
