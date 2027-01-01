# Pre-registration: does stating the goal help on the wind tunnel too?

Status: **registered 2026-12-29**, committed before launch. No registered cell had run;
the seven pilot runs below use other seeds, and their scores have not been read.

## Question

On the light tunnel (LT, k=30), one paragraph on how purchases are scored lifted
the V4.1 loop under both estimators, and a neutral paragraph of the same length did
not. A second agent showed no gain (`2026-12-24-goal-topology-prereg.md`). Both
were measured on one testbed at one budget. On the wind tunnel (WT):

1. Does stating the goal lift the loop, against the neutral paragraph?
2. With the goal stated, does the two-agent team beat the loop?
3. Where do the told loop and the told analyst stand against the coverage rule?

## Why 21 purchases, not 14

A goal effect can only show where the loop leaves something to gain. Existing V4
loop lists against the rule, 1500 rows:

| Budget | GES: loop / rule | PC + exo: loop / rule |
|---|---|---|
| 14 of 28 | 0.27 / 0.288 | 0.39 / 0.395 |
| 21 of 28 | 0.27 / 0.293 | 0.40 to 0.41 / 0.494 |

At 14 the loop already ties the rule under PC + exo, so a null would say little.
At 21 the gap is about 0.09 under PC + exo and 0.02 under GES. V4.1 has not run on
this testbed, so its own gap may differ.

## Arms

V4.1 Flash 1214, WT, k=21, every call at `low`, 50 runs per arm, seeds 500 to 549,
arms interleaved: 250 runs.

| Arm | What it is |
|---|---|
| `llm_pc` | the loop |
| `llm_pc_neutral` | the loop with the neutral paragraph |
| `llm_pc_goal` | the loop, told the scoring |
| `data_analyst_goal` | the loop that runs Python on its purchases, told |
| `team_goal` | the two-agent team, told |

Prompts are those of the LT sweep, unchanged. Left out: the planner + analyst team
(no gain on LT, most expensive), the untold team and analyst, and V4.

## Number of runs

Power to find the interval above 0, simulated from the spread of existing WT k=21
lists (sd about 0.026 under GES, 0.046 under PC + exo). On LT the told loop bought 14
distinct sets in 30 runs, so the same rate of repeats is assumed here.

| Runs per arm (distinct told sets) | GES, true effect 0.015 / 0.02 | PC + exo, 0.03 / 0.04 |
|---|---|---|
| 30 (14) | 0.41 / 0.63 | 0.52 / 0.76 |
| **50 (23)** | **0.62 / 0.86** | **0.75 / 0.94** |
| 80 (37) | 0.83 / 0.97 | 0.92 / 0.99 |

50 finds an effect that closes the whole GES gap to the rule. Half that gap would
probably be missed, so a tie under GES is not evidence of no effect.

## Scoring

GES (Mac), PC + exogeneity and plain PC (VPS), 300 and 1500 rows, 9 seeds, clustered
by design, 95% Welch intervals, directed F1. 1500 rows, rows sampled uniformly, is
primary, as on LT. Plain PC is descriptive. The rule is the archived
`wt_coverage_max` lists at k=21 (50 lists, 27 distinct sets), scored again on the same
machine as each arm; the new scores equal the archived ones.

**Equal rows, always reported beside the primary.** WT tables hold 49 to 8000 rows,
and under uniform sampling two large ones (`validate_hatch_mic`,
`validate_load_out_pressure_intake`) can swamp the pool. The rule's 1500-row lead
over random at k=21 was 0.059 under uniform and 0.004 under equal rows (plain PC).
All arms and the rule are therefore also scored at 1500 rows with
`--row-sampling equal` under GES and PC + exo.

**Primary.** `llm_pc_goal` − `llm_pc_neutral`:

- **The goal effect carries over:** both intervals above 0.
- **Depends on the estimator:** above 0 under exactly one.
- **It hurts:** below 0 under both.
- **Not shown:** anything else. Report the intervals.

If the reading differs under equal rows, both are reported and the paper does not
claim that the effect carries over.

**Second.** `team_goal` − `llm_pc_goal`, read as on LT: *the team gains*, *loses*,
*depends on the estimator*, or *no gain shown*.

**Also reported.** Neutral − loop; goal − loop; told analyst − told loop; each arm
− rule; variables covered (the longest node-name resolver of the coverage-curve
probe); how often each arm buys the two large tables; distinct sets; cost.

LT and WT ran on different days, so the size of the goal effect is not compared
between them.

## Predictions

- **P1.** The primary reads "depends on the estimator": above 0 under PC + exo
  (about +0.03), not clear under GES (about +0.01), where there is little room.
- **P2.** The team does not read "the team gains".
- **P3.** The told loop is not above the rule under both estimators.
- **P4.** The told loop covers more variables than the neutral one (interval above 0).
- **P5.** The told analyst is not above the rule under PC + exo, unlike on LT.

## Checks before any score is read

As on LT: every run ok with 21 distinct purchases, the team's budget certified, the
analyst's traces audited (purchases traced to replies; network, system-file and
chamber-package access), fallbacks and providers per arm. The primary is repeated
without runs that had a fallback or a StepFun call.

## Pilot, before registration

28 December, seeds 590 to 592, k=21, no score read: three told analysts and one run
of each other arm. All seven finished with 21 distinct purchases, no fallback and
first-choice provider only; the team's budget was certified; every analyst purchase
matched a reply. One analyst searched the disk for CSV files before its first
purchase and found nothing. The trace audit assumed 30 purchases and now takes the
budget from each record. No prompt was changed.

The pilot showed, and the predictions above were written before it: the loop covered
16 variables and bought both large tables, the told loop the same, the analysts 18 to
21 variables.

## Cost and time

Pilot cost per seed over the five arms: $0.12, so about **$6**, and about **4
hours** with six runs at a time. Hard stop at $15. Scoring costs nothing.

## Known limits

- One model, one wording, one budget on this testbed.
- The budget was chosen because the loop trails the rule there. The result says
  whether the goal helps where there is room, not on average over budgets.
- WT graphs are recovered poorly by every method (F1 0.27 to 0.50), so differences
  concern the easier edges.
- The told arms learn that a fixed number of rows is drawn from the pool. Only the
  analyst can see how large a table is, so it alone could act on that.
- Six WT entries were recorded on another day, about 2.3 kPa apart.
