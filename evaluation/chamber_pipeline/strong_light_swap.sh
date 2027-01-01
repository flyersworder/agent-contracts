#!/usr/bin/env bash
# Score the swapped lists (docs/superpowers/specs/2026-12-22-strong-light-swap-prereg.md).
# No LLM calls. All jobs on one machine. Resumable.
set -euo pipefail
cd "$(dirname "$0")/../.."
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
D=runs/strong-light-swap-2026-12-22
for JOB in "ges 1500" "pc_exo 1500" "ges 300" "pc_exo 300"; do
  read -r EST R <<< "$JOB"
  O=$D/$EST-rows$R
  if [ -f "$O.parquet" ]; then echo "skip $O"; continue; fi
  echo "start $O $(date -u +%H:%M:%S)"
  .venv/bin/python -m evaluation.chamber_pipeline.rescore "$D/lists.parquet" \
    --estimator "$EST" --pc-max-rows "$R" --n-pc-seeds 9 --max-workers "${W:-7}" \
    --allow-backend-mismatch --out "$O.parquet" > "$O.log" 2>&1
  echo "done  $O $(date -u +%H:%M:%S)"
done
echo ALLDONE
