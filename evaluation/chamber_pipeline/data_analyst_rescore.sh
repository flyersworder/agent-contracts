#!/usr/bin/env bash
# Score the data-analyst sweep (docs/superpowers/specs/2026-12-22-data-analyst-prereg.md),
# or with D and SOURCES set, the scoring-goal one (2026-12-23-scoring-goal-prereg.md).
# SAMPLING=equal draws equal rows per bought experiment, ROWS picks the caps.
# No LLM calls. ESTIMATOR=ges runs on the Mac, ESTIMATOR=pc_exo on the VPS. Resumable.
set -euo pipefail
cd "$(dirname "$0")/../.."
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
PY=${PY:-.venv/bin/python}
D=${D:-runs/data-analyst-sweep}
SAMPLING=${SAMPLING:-uniform}
SUFFIX=; [ "$SAMPLING" = uniform ] || SUFFIX=-$SAMPLING
for R in ${ROWS:-1500 300}; do
  for S in ${SOURCES:-data-analyst-lt-deepseek-v4.1-flash-1214 data-analyst-lt-deepseek-v4-flash-0731}; do
    O=$D/$S-$ESTIMATOR-rows$R$SUFFIX
    if [ -f "$O.parquet" ]; then echo "skip $O"; continue; fi
    echo "start $O $(date -u +%H:%M:%S)"
    "$PY" -m evaluation.chamber_pipeline.rescore "$D/$S.parquet" \
      --estimator "$ESTIMATOR" --pc-max-rows "$R" --n-pc-seeds 9 --max-workers "$W" \
      --row-sampling "$SAMPLING" --allow-backend-mismatch --out "$O.parquet" > "$O.log" 2>&1
    echo "done  $O $(date -u +%H:%M:%S)"
  done
done
echo ALLDONE
