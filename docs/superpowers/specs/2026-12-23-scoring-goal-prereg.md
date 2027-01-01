# Pre-registration: does the data analyst gain once it is told how it is scored?

Written 2026-12-23, after the first data-analyst sweep was scored
(`2026-12-22-data-analyst-prereg.md`; it read "no gain shown") and before any
cell of this one ran. That result stands whatever this sweep shows.

## Question

The V4.1 analyst scored no better than the loop and covered fewer variables (20
of 29 against 26). Its task says only to pick experiments, not that the bought
tables are pooled to estimate one graph. Was the result about data access, or
about a goal left open?

## Arms

LT `standard`, k=30, `deepseek-v4.1-flash-1214`, all calls at `low`, VPS, seeds
330 to 359, n=30 per arm, one sweep with the arms interleaved, six workers, cell
timeout 4 h, stopped if the cost passes $15. Output
`runs/scoring-goal-lt-deepseek-v4.1-flash-1214.parquet`.

| | Goal as before | Told the scoring |
|---|---|---|
| Names only | `llm_pc` (loop) | `llm_pc_goal` |
| Data and code | `data_analyst` | `data_analyst_goal` |

The right-hand arms get one extra paragraph, the same in both, after the task
description (`SCORING_GOAL` in `llm_planner.py`): the tables are pooled, a fixed
number of rows is drawn, a standard causal-discovery algorithm estimates a
directed graph over all measured variables, perturbed settings included, and the
score is the F1 of its edges, each counting equally. It names no estimator and
no strategy. Nothing else differs.

## Scoring

As in the first sweep: GES (Mac) and PC + manipulable exogeneity (VPS), 300 and
1500 rows, 9 seeds, clustered by design, 95% Welch intervals, directed F1. 1500
rows is primary. The coverage rule's 30 archived lists are the reference.

**Primary.** `data_analyst_goal` − `llm_pc_goal` at 1500 rows:

- **Data access helps once the goal is clear:** wholly above 0 under both.
- **Depends on the estimator:** wholly above 0 under exactly one.
- **No gain shown:** above 0 under neither. Report the intervals.

**Secondary**, same three readings unless stated:

- Goal effect on the analyst: `data_analyst_goal` − `data_analyst`.
- Goal effect on the loop: `llm_pc_goal` − `llm_pc`.
- Interaction: the first minus the second, with its interval.
- Each told arm − rule.
- Replication: `data_analyst` − `llm_pc`, beside the first sweep's −0.030 (GES)
  and −0.027 (PC + exogeneity). The two sweeps are not pooled.
- Variables covered per list (of 29, the reference excluded), all four arms.

## Predictions

- **P1.** Told the scoring, the analyst covers more variables (interval above 0).
- **P2.** The goal effect on the analyst is above 0 under both estimators
  (point estimates).
- **P3.** The primary does not read "data access helps".
- **P4.** `data_analyst_goal` does not beat the rule under both estimators.
- **P5.** The replication is below 0 under both estimators (point estimates).

## Checks

As in the first sweep, before any score is read: every purchase traced to a
reply, menu and budget at each step, a search for network, system-file and
chamber-package access, fallback picks, programs per purchase, purchases without
a program, runs that use PC or GES themselves, providers per arm. The primary is
repeated on lists without a fallback pick (not decisive).

## Limits

One chamber, one budget, one model at low effort, one wording of the goal.
