#!/usr/bin/env bash
# Feedback arms under plain PC and PC + manipulable exogeneity
# (docs/superpowers/specs/2026-12-21-feedback-exo-rescore-prereg.md).
# No LLM calls. Run on the VPS. Resumable: finished outputs are skipped.
# --allow-backend-mismatch: m7-adaptive-lt was produced on Accelerate; every
# arm is compared on its re-scored F1 only.
set -euo pipefail
cd "${REPO:-$(dirname "$0")/../..}"
W=${W:-4}
for SRC in m7-coverage-ms m7-effect-lt m7-adaptive-lt m7-blackboard-feedback-lt m7-adaptive-wt m7-adaptive-wt2; do
  for R in 300 1500; do
    for EST in pc pc_exo; do
      OUT="fbexo-$SRC-$EST-rows$R"
      if [ -f "runs/$OUT.parquet" ]; then echo "skip $OUT"; continue; fi
      echo "start $OUT $(date -u +%H:%M:%S)"
      uv run --no-sync python -m evaluation.chamber_pipeline.rescore "runs/$SRC.parquet" \
        --estimator "$EST" --pc-max-rows "$R" --n-pc-seeds 9 --max-workers "$W" \
        --allow-backend-mismatch --out "runs/$OUT.parquet" > "runs/$OUT.log" 2>&1
      echo "done  $OUT $(date -u +%H:%M:%S)"
    done
  done
done
echo ALLDONE
