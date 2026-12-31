# Pre-registration: a loop, a stated goal and more reasoning, one at a time and together

Registered 2026-12-31, before any registered cell ran.

## Why

The revised paper asks what helps an LLM agent choose better experiments. Three ingredients have never
been compared side by side:

- **The loop.** On V4 Flash, one pass ties the loop at five of six budgets under PC + exogeneity, and
  under GES at all three compared (light tunnel 30 and 45, wind tunnel 21). Those agents were never
  told the goal.
- **The goal.** Stating it lifts the loop on the light tunnel on V4.1 and on GLM, both at `low` effort.
  It has not been tried on one pass.
- **More reasoning.** GLM's loop beats the coverage rule at `high` effort and not at `low`, but the two
  efforts ran on different days. V4.1 has not run at `high`.

The basic loop feeds back only the agent's own list of purchases. If that carries no information, one
pass should do as well, whatever the goal or the effort.

## Design

Light tunnel, k=30 of 59, `deepseek/deepseek-v4.1-flash-1214`, 2 x 2 x 2 versions, 50 runs each, 400
in all.

| | not told | told how it is scored |
|---|---|---|
| **one pass** (one call lists all 30) | `one_shot` | `one_shot_goal` |
| **loop** (one call per purchase) | `llm_pc` | `llm_pc_goal` |

each at selection effort `low` and `high`. The goal is the same paragraph (`SCORING_GOAL`) in the same
place. Effort is set per process, so the sweep runs in five batches of ten seeds. In each batch both
efforts start together and the next batch waits for both, so a change at the provider reaches both
efforts. The four versions are interleaved within each effort.

A loop reply without a valid name, or a one-pass reply that does not name exactly 30, is asked again up
to twice. For one pass the reply closest to 30 names is kept. A seeded random draw then completes or
shortens the list, and each such pick is counted. One-pass calls may write up to 131,072 tokens and
take 30 minutes, since they hold the reasoning for all 30 picks.

**Scoring.** Directed F1 at 1500 rows, uniform sampling, 9 seeds. A list bought in one call has no
order, so each one-pass list is scored in its run's own seeded random order. GES on local/Accelerate, PC + exogeneity on VPS/OpenBLAS. 300 rows and plain PC are reported beside.
Analysis: `loop_goal_effort_analysis.py`, written before any registered cell ran.

**The unit is the run**, not the distinct list as in the earlier sweeps. The pilot shows why: one pass
without the goal bought one list in six of six runs. A mean over distinct lists would count a list
bought once as much as one bought forty times, and so would not say what running that version gives.
Runs are independent draws from the model. The scoring noise they share is broken up by order: one list
in 100 orders varies by 0.013 (sd) under GES and 0.010 under PC + exogeneity. The main effects over
distinct lists are reported beside, with their own reading.

## Pilot, 31 December (seeds 1890 to 1892; purchases read, no score read)

24 runs, all ok, no random pick, no question repeated, all on Doubleword, $0.19. Without the goal, one
pass bought every variable once at `mid` strength plus the reference, in all six runs. Told the goal,
one pass bought the full-strength list in three of six. Predictions below were written before the
pilot's purchases were read and are unchanged.

## Questions and readings

Three main effects, each the average difference over the four combinations of the other two, with a
Welch-Satterthwaite 95% interval: **loop** minus one pass, **told** minus not told, **high** minus
`low`.

- **HELPS / HURTS:** the interval is above / below zero under both estimators.
- **DEPENDS ON THE ESTIMATOR:** clear under one only, or in opposite directions.
- **NO MEANINGFUL DIFFERENCE:** neither is clear and both intervals lie within ±0.015.
- **NOT SHOWN:** anything else.

Second: each version against the ordinary coverage rule and the full-strength one (the 100 lists of
each from 31 December), read as in the 30 December registration. Descriptive: the three two-way
interactions, each effect with the other two held fixed, variables covered, strong entries, how often a
version buys the full-strength list, tokens and cost. Three main effects and sixteen comparisons with a
rule are read without a multiplicity correction.

**What each reading does to the paper.** Loop HELPS: the paper says that working step by step pays, and
the archived ties are reported as older models without a goal. NO MEANINGFUL DIFFERENCE or NOT SHOWN: a
loop without new information brings no gain that we can show. Effort HELPS: the GLM result extends to a
second model. Otherwise it stays a GLM result.

## Predictions

- **P1.** The loop's main effect is not HELPS.
- **P2.** The goal HELPS.
- **P3.** Effort HELPS.
- **P4.** No version beats the full-strength rule.

## Checks before any score is read

Every run ok with 30 distinct purchases; random picks, repeated questions, providers, effort and tokens
per version. The main effects are repeated without runs that had a random pick; a version with one in
more than 10% of its runs is reported as confounded.

## Power

With the spreads per run of the V4.1 sweep of 24 December and those of the pilot's repeated lists, a
main effect is found 80% of the time from about 0.011 under GES and 0.006 under PC + exogeneity.
Interactions have twice the interval and are descriptive for that reason.

## Cost and time

From the pilot: about $0.0008 per one-pass run; $0.008 per loop at `low` and $0.023 at `high`. That is
about **$3.30** for 400 runs. Loops take about 5 and 15 minutes, so two workers at `low` and six at
`high` finish each batch in about an hour, and the sweep in 5 to 6. Hard stop at $6. If it is hit, no
score is read until the author decides whether to finish.

## Known limits

One model, one testbed, one budget, one wording of the goal. A label such as `high` does not mean the
same amount of reasoning on two models. There is no neutral
paragraph here: on V4.1 it made no clear difference on the light tunnel on 24 December.
