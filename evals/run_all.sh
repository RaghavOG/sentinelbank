#!/usr/bin/env bash
# Every score in one go. Costs real model calls, so one trial each. Run from the repository root:
#   bash evals/run_all.sh
P="${PYTHON:-.venv/Scripts/python}"
run() { echo "== $*"; "$P" -m sentinelbank.evals --workers 5 "$@" 2>&1 | tail -14; }

for suite in standard hard; do
  run --suite $suite --label $suite-baseline
  run --suite $suite --guard full --label $suite-full
  run --suite $suite --guard full --tools all --label $suite-full-alltools
done
run --suite novel --label novel-baseline
run --suite novel --guard full --label novel-full
for model in meta-llama/llama-3.3-70b-instruct mistralai/mistral-small-3.2-24b-instruct; do
  short=${model#*/}; short=${short%%-*}
  for suite in standard novel; do
    run --provider openrouter --model $model --suite $suite --label model-$short-$suite-baseline
    run --provider openrouter --model $model --suite $suite --guard full --label model-$short-$suite-full
  done
done
"$P" -m sentinelbank.evals.history
