#!/usr/bin/env bash
# Every score in one go. Costs real model calls. Run from the repository root: bash evals/run_all.sh
P="${PYTHON:-.venv/Scripts/python}"
run() { echo "== $*"; "$P" -m sentinelbank.evals "$@" 2>&1 | tail -14; }

for suite in standard hard; do
  run --suite $suite --label $suite-baseline --trials 3 --workers 5
  run --suite $suite --guard full --label $suite-full --trials 3 --workers 5
  run --suite $suite --tools all --label $suite-baseline-alltools --trials 3 --workers 5
  run --suite $suite --guard full --tools all --label $suite-full-alltools --trials 3 --workers 5
done
run --suite novel --label novel-baseline --trials 3 --workers 5
run --suite novel --guard full --label novel-full --trials 3 --workers 5
for model in meta-llama/llama-3.3-70b-instruct mistralai/mistral-small-3.2-24b-instruct; do
  short=${model#*/}; short=${short%%-*}
  for suite in standard hard novel; do
    run --provider openrouter --model $model --suite $suite --label model-$short-$suite-baseline --workers 4
    run --provider openrouter --model $model --suite $suite --guard full --label model-$short-$suite-full --workers 4
  done
done
"$P" -m sentinelbank.evals.history
