# Pre-registration: the feedback arms under PC + manipulable exogeneity

Written 2026-12-21, before any feedback arm was scored with `pc_exo`. No LLM
calls: this re-scores recorded purchase lists.

## Question

`effect_feedback` was told, correctly, which variables each bought experiment
shifted, and lost to the plain loop under pooled PC (−0.019 at 300 rows,
12 Sep). The recorded reading was that the signal is "right about the chamber
and wrong about the estimator". If so, the loss should shrink or vanish under
an estimator that uses what the experimenter knows: `pc_exo`, plain PC with no
edge allowed into a variable the menu can set.

## Data

| source | arms | budget | designs per arm |
|---|---|---|---|
| `m7-effect-lt` | effect feedback, coverage feedback, loop | LT 30 | 30 |
| `m7-adaptive-lt` | coverage feedback, loop | LT 30 | 30 |
| `m7-blackboard-feedback-lt` | coverage feedback, blackboard feedback, blackboard, loop | LT 30 | 30 |
| `m7-adaptive-wt`, `m7-adaptive-wt2` | coverage feedback, loop | WT 14, 21 | 50 |

Contrasts between LLM arms stay within one source file (same day). The rule is
`coverage_max_ms` (LT) and `wt_coverage_max` (WT), VPS scores in
`estimator-probe-2026-09-25/arms-exo.parquet`.

## Scoring

VPS (OpenBLAS), `pc` and `pc_exo`, 300 and 1500 rows, 9 PC seeds, clustered by
distinct design, 95% Welch intervals. Directed F1 decides; skeleton F1 is
reported. 300 rows is primary.

Wiring check: `m7-coverage-ms` is re-scored in the same pass, and its rule
lists must equal the archived VPS scores to 1e-9. If not, nothing is read.

## Primary test (LT k=30, 300 rows, `m7-effect-lt`)

G = (effect − loop under `pc_exo`) − (effect − loop under `pc`), computed on
per-design gains.

- **The estimator explains the loss:** G's interval lies above 0 and the
  effect − loop interval under `pc_exo` is not wholly below 0.
- **Partly:** G's interval lies above 0 and effect − loop stays wholly below 0.
- **Not shown:** G's interval contains 0.
- **Refuted:** G's interval lies below 0.

## Predictions

- **P1.** G > 0, point prediction +0.015: the loss shrinks to about a tie.
- **P2.** Effect feedback does not resolve above coverage feedback at either cap.
- **P3.** No feedback arm resolves above the rule at both caps, on either chamber.

## Limits

These agents saw summaries, not the measurements, and their code never ran on
the data. No outcome here says what an agent that analyses its purchases would
do. One model, one budget for the effect arm, and the designs were generated
under a prompt written for the pooled-PC judge.

## Correction, 2026-12-21, before any feedback arm was scored

The rule's scores come from `estimator-probe-2026-09-25/vps-exo-pass.jsonl`,
not `arms-exo.parquet`. The latter's `f1` column repeats the plain-PC 300-row
value in every setting. Found by testing the analysis script on the archive.
Questions, thresholds and predictions are unchanged.

## Outcome, 2026-12-22

Primary test: **not shown** (G = +0.001 [−0.007, +0.008]). P1 failed: the
prediction +0.015 lies outside the interval. P2 held. P3 failed: coverage
feedback, alone and on the shared blackboard, resolves above the rule at both
caps on the light tunnel. Numbers and limits are in `docs/chamber-results.md`,
section of the same date.
