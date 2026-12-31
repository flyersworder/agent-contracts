# Pre-registration: a coverage rule that picks the strongest setting

Registered 2026-12-31, before any list below was scored. No model calls.

## Why

At `high` effort GLM's loop beats the coverage rule on the light tunnel (30 December sweep). The list
it buys most often, 41 of 100 plain and 57 of 100 told runs, is exactly the reference experiment plus
every variable once at its strongest available setting. Our rule also covers every variable but draws
medium or strong at random. So the comparison may say more about our rule than about the agent. This
adds the stronger rule as a second baseline.

**Already known, so not a test:** at k=30 the full-strength rule has only one possible set, and that
set's mean F1 at 1500 rows in the agents' purchase orders is 0.680 under GES and 0.588 under PC +
exogeneity, against 0.656 and 0.564 for the ordinary rule.

## Design

Light tunnel only: wind-tunnel experiments carry no strength setting, so the rule does not exist
there. Budgets k = 6, 15 and 30. For each budget, 100 pairs of lists:

- `rule`: k different variables in random order, each at medium or strong at random (one setting only
  where the menu has one). Never weak, as in the existing rule.
- `rule_strong`: the same variables in the same order, each at its strongest setting.

Scoring as in the earlier sweeps: directed F1, 1500 rows primary and 300 beside, uniform sampling, 9
seeds, GES on local/Accelerate, PC + exogeneity on VPS/OpenBLAS.

## Questions and readings

**S. Does strength help the rule?** Paired difference `rule_strong - rule`, 95% t interval, per
budget. HELPS: above zero under both estimators. HURTS: below zero under both. DEPENDS ON THE
ESTIMATOR: they disagree or only one is clear. NOT SHOWN: neither is clear.

**A. Does any agent beat the full-strength rule at k=30?** Each arm already scored at k=30: GLM at
`high` (loop, told loop) and `low` (loop, told loop, told analyst), and V4.1 Flash at `low` (loop, told
loop, told analyst, in each of two sweeps). Arm means over distinct sets against the rule's 100
purchase orders, Welch 95%. BEATS / LOSES / DEPENDS / NOT SHOWN as in the 30 December registration.
The rule's interval covers purchase order only, because it has one set.

## Predictions

- **P1.** Strength helps at k=30.
- **P2.** Strength helps at k=15.
- **P3.** Strength helps at k=6 under PC + exogeneity.
- **P4.** No agent arm beats the full-strength rule.

## Known limits

The rule was suggested by the agent's own purchases on the same testbed, so its k=30 lead over the
ordinary rule is not independent evidence. It needs to know which setting is strongest; the menu's
names say so, and the agents see the same names. Eleven comparisons are read in A without a
multiplicity correction.
