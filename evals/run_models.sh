#!/usr/bin/env bash
# Another model in the agent's place, judge unchanged. Run from the repository root: bash evals/run_models.sh
P="${PYTHON:-.venv/Scripts/python}"
for model in meta-llama/llama-3.3-70b-instruct mistralai/mistral-small-3.2-24b-instruct; do
  short=${model#*/}; short=${short%%-*}
  for guard in "" "--guard full"; do
    label="model-$short-standard-${guard:+full}"; label="${label%-}"; [ -z "$guard" ] && label="model-$short-standard-baseline"
    [ -f "evals/results/$label.json" ] && continue
    echo "== $label"; "$P" -m sentinelbank.evals --workers 5 --provider openrouter --model $model $guard --label "$label" 2>&1 | tail -14
  done
done
