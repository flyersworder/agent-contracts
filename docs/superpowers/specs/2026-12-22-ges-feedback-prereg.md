# Pre-registration: does coverage feedback help only under the estimator that wrote it?

Written 2026-12-22, before any `ges_feedback` cell ran.

## Question

Coverage feedback names the menu entries whose variable has no edge yet in an
intermediate PC graph. It beats the loop under PC + manipulable exogeneity and
is 0.081 below it under GES (one run, LT k=30, 1500 rows). Two explanations:

- **Matching.** The feedback comes from PC, so it steers purchases towards what
  PC misses. Feedback from GES should then remove the loss under GES.
- **Message.** Any "no edge yet" list sends the agent away from variables that
  are connected early, whichever estimator writes it. Feedback from GES should
  then lose as much.

## What was known before the run

- On recorded loop purchases the two estimators' "no edge yet" lists overlap by
  0.92 (Jaccard) after 5 purchases, falling to 0.70 after 25. The two messages
  are therefore similar, and a small matching effect would be missed.
- In the archived run the feedback arm buys `uniform_red_strong` in 37% of
  lists against the loop's 80%, and `uniform_blue_strong` in 40% against 73%.
  Within arms, lists with `uniform_blue_strong` score 0.077 higher under GES.
  Chosen from a search over entries after seeing the scores: a lead, no more.

## Design

`runs/m7-ges-feedback-lt.parquet`. LT `standard`, k=30, DeepSeek
`deepseek-v4-flash-0731`, all calls at `low`, n=30 per arm, seeds 200 to 229,
VPS, four workers, 5400 s timeout, arms interleaved: `llm_pc`,
`adaptive_feedback`, `ges_feedback`. The two feedback arms share the prompt,
interval (5), row cap (300) and wording, except the estimator's name. Expected
cost about $9; stop and report if it passes $20.

## Scoring

GES and PC + exogeneity, 300 and 1500 rows, 9 seeds, clustered by design, 95%
Welch intervals, directed F1. Every arm and the rule on one machine per
estimator. GES at 1500 rows is primary.

**Gate.** `adaptive_feedback` − loop under GES at 1500 rows must lie wholly
below 0 in this sweep. If not, there is no loss to explain and the primary
test is not read.

**Primary.** D = `ges_feedback` − `adaptive_feedback` under GES, 1500 rows.

- **Matching explains the loss:** D lies above 0 and `ges_feedback` − loop is
  not wholly below 0.
- **Partly:** D lies above 0 and `ges_feedback` − loop is wholly below 0.
- **Not supported:** D contains 0. Report whether the interval excludes the
  size of the gate's loss.
- **Reversed:** D lies below 0.

With the archived spread (sd 0.088) the detection threshold for D is about
0.06, so an effect the size of the whole loss would be seen and half of it
might not.

## Predictions

- **P1.** The gate passes.
- **P2.** Not supported, and `ges_feedback` − loop is also wholly below 0.
- **P3.** Under PC + exogeneity `ges_feedback` − loop is wholly above 0 at 300
  rows.
- **P4.** Both feedback arms buy `uniform_red_strong` and
  `uniform_blue_strong` less often than the loop.

## Limits

One model, one chamber, one budget.

## Amendment, 2026-12-22, before any registered cell ran

Eight workers instead of four. Three trial cells (seed 199, not part of the
sample) took 15 to 24 minutes each, nearly all of it waiting for the model
provider, and cost about $0.014 each, so the sweep should cost about $1.30, not
$9. All three finished without errors on one provider at fp8. Nothing else
changes.

## Outcome, 2026-12-22

90 cells, no errors, $1.31. LT k=30, distinct designs 30 / 30 / 29.

| Difference | GES 1500 | GES 300 | PC + exo 1500 | PC + exo 300 |
|---|---|---|---|---|
| `ges_feedback` − `adaptive_feedback` | −0.019 [−0.063, +0.025] | +0.009 [−0.008, +0.025] | −0.004 [−0.015, +0.007] | +0.011 [+0.003, +0.019] |
| `adaptive_feedback` − loop | −0.062 [−0.094, −0.030] | −0.034 [−0.049, −0.018] | +0.017 [+0.006, +0.027] | +0.019 [+0.010, +0.028] |
| `ges_feedback` − loop | −0.082 [−0.116, −0.047] | −0.025 [−0.042, −0.008] | +0.013 [+0.003, +0.023] | +0.030 [+0.021, +0.040] |

- **Gate passed. Primary: not supported**, and the interval excludes a gain the
  size of the loss (0.062). Feedback from GES loses under GES as well.
- **P1 to P4 held.** Strong red is bought in 33% (`ges_feedback`), 30%
  (`adaptive_feedback`) and 97% (loop) of lists; strong blue in 30%, 60% and
  83%.
- **A partial gain is not excluded**: the interval reaches +0.025.
- **Fallback picks** (a name not on the offered list, replaced at random): 31
  of 900 with GES feedback, 24 of 900 with PC feedback, 0 for the loop. On the
  lists without any (9 and 14) both feedback arms still lose to the loop under
  GES. That check was added before the scores were read but not registered.
