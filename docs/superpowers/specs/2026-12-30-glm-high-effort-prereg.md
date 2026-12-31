# Pre-registration: does GLM's loop beat the coverage rule when it reasons more?

Registered 2026-12-30, before any registered cell ran.

## Why

At `low` effort no agent reliably beats the coverage rule. But 50 GLM loop runs of 16 September at
`high` effort, re-scored on 29 December, lead the archived rule lists on the light tunnel at 1500
rows: +0.015 [-0.001, +0.032] under GES and +0.014 [+0.005, +0.023] under PC + exogeneity. That was
found after the fact, so it is tested here on new runs and new rule lists. The result decides
whether "no agent reliably beats the rule" can be claimed beyond `low` effort.

## Design

Light tunnel, k=30 of 59, GLM 5.3 Flash (`z-ai/glm-5.3-flash`), selection effort `high`, seeds
1000 to 1099, all arms interleaved in one sweep.

| Arm | Runs | |
|---|---|---|
| `llm_pc` | 100 | the plain loop; **primary** |
| `llm_pc_goal` | 100 | the loop told how it is scored; second |
| `coverage_max_ms` | 100 | the rule, new lists; no model |

Loops are asked again up to twice after an unreadable reply, as in the 30 December sweep. Providers:
BaseTen, Mistral, Z.AI, Near AI, in that order, all fp8.

**Scoring.** Directed F1 at 1500 rows, uniform sampling, 9 seeds, clustered by distinct purchase set,
95% Welch intervals. GES on local/Accelerate, PC + exogeneity on VPS/OpenBLAS. 300 rows and plain PC
are reported beside.

## Primary and its readings

`llm_pc` minus `coverage_max_ms`:

- **BEATS THE RULE:** the interval is above zero under both estimators.
- **DEPENDS ON THE ESTIMATOR:** above zero under exactly one.
- **LOSES:** below zero under both.
- **NOT SHOWN:** anything else.

Second, read the same way: `llm_pc_goal` minus `coverage_max_ms`. Descriptive: told loop minus loop,
variables covered, tokens per purchase, and the loops against the 30 archived rule lists.

**What each reading does to the paper.** BEATS: the claim becomes "at `low` effort", and the paper
reports that more reasoning lifts GLM's loop above the rule on the light tunnel. DEPENDS: the same,
naming the estimator. NOT SHOWN or LOSES: the claim extends to GLM's loop at `high` on this testbed.
In no case does this say anything about the wind tunnel or V4.1 at `high`.

**Power.** The September runs held 37 distinct sets in 50. With 70 distinct sets against 100 rule
lists and the spreads seen then, a true lead of 0.015 is found 79% of the time under GES and
99% under PC + exogeneity; a lead of 0.010, 48% and 86%.

## Predictions

- **P1.** The loop beats the rule under PC + exogeneity.
- **P2.** The loop beats the rule under GES.
- **P3.** The told loop does not beat the plain loop under both estimators: at `high` the plain loop
  already covered 28.6 of 30 variables.

## Checks before any score is read

Every run ok with 30 distinct purchases; random picks, reminders, providers and tokens per arm. The
primary is repeated without runs that had a random pick; if more than 10% of an arm's runs had one,
its reading is reported as confounded.

## Cost and time

About $0.02 per run at BaseTen's price and September's token counts, so about **$4** for 200 loop
runs, and 2 to 4 hours with eight at a time. Hard stop at $5. If it is hit, no score is read until
the author decides whether to finish the seeds.

## Amendment, 30 December, before any score was read

The sweep hit the $5 hard stop at 18:41 with 132 of 300 runs finished ($3.54): 42 plain loops, 43
told loops, 47 rule lists, all ok, no random pick. The author decided to finish all 300 with the hard
stop at **$11**. Design, seeds, arms and readings are unchanged; the eight runs cut off by the stop
are run again from their seeds.

- The plain loop costs $0.065 per run, not $0.02, and writes about 3,200 tokens per purchase.
- Loops repeat purchase sets more than in September: 24 distinct sets in 42 plain runs, 18 in 43 told
  ones. With about 50 distinct sets in 100 runs, a true lead of 0.015 is found about 70% of the time
  under GES and 96% under PC + exogeneity; a lead of 0.010, 41% and 75%.

## Known limits

One model, one testbed, one budget, one wording of the goal. The September result chose this test, so
those runs are not pooled with the new ones.
