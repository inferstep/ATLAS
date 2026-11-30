#!/bin/sh
# Experiment E4 (Part 5, section 5.2): does a client send an API key, and what does the user see with a wrong key?
#
# Use: sh e4_api_key.sh <new output directory>
#
# It needs OpenCode and python3 on the PATH. It does not read or write the real configuration of the user:
# each run has its own XDG directories below the output directory.
# The key is made up. Only the mock endpoint on 127.0.0.1 knows it.
set -eu

out=$1
here=$(cd "$(dirname "$0")" && pwd)
key=e4-test-key
port=8793

# run <name> <the apiKey field of the client configuration, or nothing>
run() {
    dir=$out/$1
    mkdir -p "$dir/config/opencode" "$dir/data" "$dir/state" "$dir/workspace"
    printf '{"$schema":"https://opencode.ai/config.json","provider":{"atlasx":{"npm":"@ai-sdk/openai-compatible","name":"ATLAS experiment","options":{"baseURL":"http://127.0.0.1:%s/v1"%s},"models":{"m":{"name":"experiment model","limit":{"context":32768,"output":4096}}}}},"model":"atlasx/m"}\n' \
        "$port" "$2" > "$dir/config/opencode/opencode.json"

    PORT=$port REQUIRED_KEY=$key CAPTURE_DIR=$dir/captures python3 "$here/proxy.py" > "$dir/mock.log" 2>&1 &
    mock=$!
    sleep 1

    status=0
    (cd "$dir/workspace" && XDG_CONFIG_HOME=$dir/config XDG_DATA_HOME=$dir/data XDG_STATE_HOME=$dir/state ATLAS_TEST_KEY=$key \
        opencode run "Say hello." > "$dir/out.txt" 2>&1) || status=$?
    kill "$mock"
    wait "$mock" 2>/dev/null || true

    echo "== $1: exit code $status"
    tail -1 "$dir/out.txt"
    # "match", "other" or "missing", for each request that the mock endpoint got.
    grep -ho '"key": "[a-z]*"' "$dir"/captures/*-req.json | sort | uniq -c
}

run correct  ',"apiKey":"'"$key"'"'
run from_env ',"apiKey":"{env:ATLAS_TEST_KEY}"'
run wrong    ',"apiKey":"not-the-key"'
run none     ''

# A reference to a file: the client configuration holds no key and needs no shell variable.
mkdir -p "$out/secret"
printf '%s' "$key" > "$out/secret/api-key"
chmod 600 "$out/secret/api-key"
run from_file ',"apiKey":"{file:'"$out"'/secret/api-key}"'
