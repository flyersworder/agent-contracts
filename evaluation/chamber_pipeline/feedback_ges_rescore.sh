#!/usr/bin/env bash
# Feedback arms under GES (docs/superpowers/specs/2026-12-22-feedback-ges-rescore-prereg.md).
# No LLM calls. Every file must be scored on one machine. Resumable.
# runs/m7-rule-{lt30,wt}.parquet hold the coverage rule's rows of
# m7-coverage-ms (LT k=30) and m7-coverage-wt2 (WT k=14, 21).
set -euo pipefail
cd "$(dirname "$0")/../.."
W=${W:-5}
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p runs/feedback-ges-2026-12-22
for R in 1500 300; do
  for SRC in ${SOURCES:-m7-rule-lt30 m7-blackboard-feedback-lt m7-effect-lt m7-adaptive-lt m7-rule-wt m7-adaptive-wt m7-adaptive-wt2}; do
    OUT="runs/feedback-ges-2026-12-22/$SRC-ges-rows$R"
    if [ -f "$OUT.parquet" ]; then echo "skip $OUT"; continue; fi
    echo "start $OUT $(date -u +%H:%M:%S)"
    .venv/bin/python -m evaluation.chamber_pipeline.rescore "runs/$SRC.parquet" \
      --estimator ges --pc-max-rows "$R" --n-pc-seeds 9 --max-workers "$W" \
      --allow-backend-mismatch --out "$OUT.parquet" > "$OUT.log" 2>&1
    echo "done  $OUT $(date -u +%H:%M:%S)"
  done
done
echo ALLDONE
