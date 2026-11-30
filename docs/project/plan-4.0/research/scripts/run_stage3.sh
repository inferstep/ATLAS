#!/bin/bash
# The run of Part 3c, section 3c.10. Each step skips itself when its output file is complete, so the run can start again.
set -e
cd ~/verifier-test/scripts
S=${ENGINE_URL:?set ENGINE_URL to the address of the engine}
D=~/verifier-test/stage3
DATA=~/verifier-test/data/decision-index/when2call/when2call_test_mcq.jsonl
for _ in $(seq 60); do curl -sf -m 5 $S/v1/models >/dev/null && break; sleep 10; done
curl -sf -m 5 $S/v1/models | head -c 300; echo
if [ ! -f $D/outputs.done ]; then ../venv/bin/python verifier_own_outputs.py $S $DATA ~/verifier-test/stage2/examples-when2call.json $D/examples-own.json; touch $D/outputs.done; fi
if [ ! -f $D/scores-midtask.done ]; then ../venv/bin/python verifier_selfcheck.py $S $D/examples-midtask.json $D/scores-midtask.json 3,4; touch $D/scores-midtask.done; fi
if [ ! -f $D/scores-own.done ]; then ../venv/bin/python verifier_selfcheck.py $S $D/examples-own.json $D/scores-own.json 3,4; touch $D/scores-own.done; fi
touch $D/all.done
