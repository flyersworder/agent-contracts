# Pre-registration: the feedback arms under GES

Written 2026-12-22, before these runs were scored with GES. No LLM calls.

## Question

On one light-tunnel run (`m7-blackboard-feedback-lt`, 1500 rows) coverage
feedback is 0.081 below the loop and 0.083 below the coverage rule under GES,
while it is above both under PC + manipulable exogeneity on three runs. Is the
reversal a pattern or that one run?

## Data and scoring

Recorded purchase lists of `m7-effect-lt`, `m7-adaptive-lt`,
`m7-blackboard-feedback-lt` (LT 30) and `m7-adaptive-wt`, `m7-adaptive-wt2`
(WT 14, 21), with the rule's lists from `m7-coverage-ms` (LT) and
`m7-coverage-wt2` (WT). GES, 300 and 1500 rows, 9 subsample seeds, clustered by
distinct design, 95% Welch intervals, directed F1. 1500 rows is primary: the
archived reversal was found there. All on one machine (local/Accelerate).

Wiring check: the blackboard run and the LT rule lists at 1500 rows must equal
the archived local GES scores to 1e-9. If not, nothing is read.

## Primary test

Coverage feedback − rule at LT k=30, 1500 rows, on the two runs not yet scored
(`m7-effect-lt`, `m7-adaptive-lt`):

- **A pattern:** both intervals lie wholly below 0.
- **One run:** neither does.
- **Mixed:** one does.

## Predictions

- **P1.** A pattern.
- **P2.** Coverage feedback − loop is also wholly below 0 on both runs.
- **P3.** On the wind tunnel at k=21 coverage feedback is wholly below the rule
  on both runs, as it is under PC + exogeneity.

## Limits

One model. The light-tunnel runs share the same 30 rule lists.

## Outcome, 2026-12-22

Wiring check passed: 30 rule designs and 119 blackboard-run designs equal the
archived scores.

- **Primary: a pattern.** Coverage feedback − rule, 1500 rows: −0.067
  [−0.103, −0.030] (`m7-effect-lt`) and −0.060 [−0.090, −0.030]
  (`m7-adaptive-lt`). P1 held.
- **P2 held.** Against the loop: −0.066 [−0.105, −0.028] and −0.066
  [−0.096, −0.036].
- **P3 failed.** Wind tunnel, k=21, 1500 rows, against the rule: −0.008
  [−0.014, −0.001] and −0.006 [−0.014, +0.003].
