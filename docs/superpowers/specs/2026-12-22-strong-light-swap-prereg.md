# Pre-registration: do the missing strong light experiments cause the GES loss?

Written 2026-12-22, before any swapped list was scored. No LLM calls.

## Question

Under GES coverage feedback loses to the loop on the light tunnel (−0.066 to
−0.079 at 1500 rows, three runs) and not on the wind tunnel. It buys
`uniform_red_strong` in 41% of lists and `uniform_blue_strong` in 44%, the loop
in 82% and 78%. Does that difference cause the loss?

The two entries were picked for their buy rates in all three runs, and because
lists with the blue one scored higher under GES in one run. No swapped list had
been scored.

## Lists

LT k=30, from `m7-effect-lt`, `m7-adaptive-lt`, `m7-blackboard-feedback-lt`.

- **A, feedback lists.** Take each list that lacks the strong red or strong
  blue experiment. For every one it lacks, remove one experiment on a
  non-light variable the list buys more than once, so no variable is lost.
  Put in its place either the `strong` version (`fb_strong`) or the `mid`
  version of the same light (`fb_mild`). Both use the same removals. Lists that
  already hold the needed `mid` version, or have too few spare duplicates, are
  left out.
- **B, loop lists.** Replace the strong red and strong blue experiments by their
  `mid` versions, in place (`loop_mild`). Lists that already hold a needed
  `mid` version, or hold neither strong one, are left out.

## Scoring

GES and PC + manipulable exogeneity, 300 and 1500 rows, 9 seeds, one machine
(local/Accelerate). Differences are paired by list, with 95% t intervals. GES
at 1500 rows is primary.

**Primary.** `fb_strong` − `fb_mild`, GES, 1500 rows.

- **Supported:** the interval lies above 0.
- **Not supported:** it contains 0.
- **Reversed:** it lies below 0.

**Second direction.** `loop_mild` − loop original, GES, 1500 rows: wholly below
0 confirms the cause from the other side.

**Share of the loss.** (`fb_strong` − feedback original) divided by the loss of
0.071, the average over the three runs, with the interval of the numerator.
The strong lights explain most of the loss only if its lower end exceeds half.

## Predictions

- **P1.** Supported.
- **P2.** The second direction is confirmed.
- **P3.** The share's interval includes values below one half: other entries
  matter too.
- **P4.** Under PC + exogeneity `fb_strong` − `fb_mild` is not wholly above 0.
  If so, the same purchases help one estimator and not the other.

## Limits

One chamber, one budget, one model's lists. A swap shows what the entries do to
the score, not why the agent skips them.

## Outcome, 2026-12-22

63 feedback lists and 80 loop lists were swapped; 27 and 10 were left out. All
143 original lists reproduce their earlier GES scores exactly at both row caps.

| Paired difference | GES 1500 | GES 300 | PC + exo 1500 | PC + exo 300 |
|---|---|---|---|---|
| `fb_strong` − `fb_mild` | +0.067 [+0.049, +0.085] | +0.013 [+0.006, +0.021] | +0.003 [−0.001, +0.007] | −0.011 [−0.013, −0.008] |
| `fb_strong` − original | +0.128 [+0.108, +0.148] | +0.039 [+0.030, +0.048] | −0.026 [−0.031, −0.020] | −0.020 [−0.023, −0.017] |
| `fb_mild` − original | +0.061 [+0.048, +0.073] | +0.025 [+0.017, +0.033] | −0.028 [−0.032, −0.025] | −0.009 [−0.012, −0.007] |
| `loop_mild` − original | −0.086 [−0.101, −0.070] | −0.019 [−0.028, −0.010] | −0.001 [−0.004, +0.002] | +0.010 [+0.008, +0.012] |

- **Primary: supported.** P1, P2 and P4 held.
- **P3 failed.** The registered share is 180% [152%, 208%].
- **The registered share is badly defined.** It divides a gain on the 63 swapped
  lists by a loss averaged over all 90. Spread over all 90 (the other 27
  unchanged) the swap is worth 0.090, or 126% [106%, 146%] of the loss. Strength
  alone (`fb_strong` − `fb_mild`) is worth 0.047, or 66% [48%, 84%]. These two
  figures were computed after seeing the result and ignore the uncertainty of
  the loss itself.
- **Not only strength.** The mild swap helps as well. It adds a light experiment
  and removes a duplicate on another variable; this test cannot separate the two.
