# Chamber Pillar: Results

The canonical record of every chamber-pillar experiment and what it showed.
Results live here rather than in `claude.md`, which is project memory loaded
into every session and should stay instructions plus status.

**Companions.** `docs/chamber-harness-validity-register.md` records the thirty-two
harness defects that each changed or could have changed a result — read it
before trusting any number here. `docs/causal_chamber_validation_plan.md` is
the experiment plan; `docs/superpowers/specs/2026-08-22-m6-coordination-ladder-design.md`
is the ladder's design spec.

**Corpus as of 2026-09-23**: **19,839 orchestrator cells, $175.27, one errored cell** (a pre-launch probe: the `team_varsplit` partition raise at LT k=45 that motivated the repair) across two chambers and three arm models. 2026-09-23 adds the contract-as-floor re-run (200 cells, $6.71) and its smoke (4 cells, $0.12); 2026-09-22 added the Figure 2 fill (330 cells, $8.60) and its pre-launch probes (21 cells, $1.26); 2026-09-20 read 19,284 / $158.58 (`deepseek-v4-flash-0731`, `deepseek-v4-pro`, `glm-5.3-flash`). Unchanged since 2026-09-14 — the 2026-09-20 System-One probe (`typesafe/jev-1.13`, $0.07) ran through the direct Decisions API and produced designs, not cells, so it is listed below but deliberately NOT added to that count. (2026-09-13 read 19,164 / $145.69; 2026-09-12 evening 18,804 / $145.10; the GLM cross-vendor replication adds 300 cells / $0.48 and the `shared_blackboard` k=6 control 60 / $0.11.)
Two further models appear in prior-elicitation probes only, never as arms:
`gpt-5.6-sol` and `typesafe/jev-1.13`. (The 2026-08-30 line read "2,221 / $94.05";
it predated the seven M7 files, which add 1,220 cells and $14.34, and the two
LLM-free variance probes and re-scorings, which add 14,622 cells at no cost. The
table below is the arithmetic of record.)

| dataset | cells | cost | what it establishes |
|---|---|---|---|
| `runs/m6-ladder.parquet` | 450 | $54.53 | LT coordination ladder, 5 rungs x 3 budgets x 30 seeds |
| `runs/m6-wt-ladder.parquet` | 750 | $11.64 | WT ladder, same 5 rungs, n=50 |
| `runs/m6-lt-loop-curve.parquet` | 420 | $7.26 | loop vs random across 7 budgets |
| `runs/wt-random-vps.parquet` | 150 | $0.00 | WT random baseline, platform-matched |
| `runs/agg-ablation.parquet` | 60 | $1.74 | aggregator honored vs discarded |
| `runs/uncontracted.parquet` | 60 | $1.09 | the ungoverned control, both chambers |
| `runs/pro-lt.parquet` | 60 | $7.39 | v4-pro robustness, LT |
| `runs/pro-wt.parquet` | 100 | $7.16 | v4-pro robustness, WT |
| `runs/team-preflight.parquet` + `-lowk` | 9 | $0.42 | claim-cap incidence, LT k=45 and k=6 |
| `runs/wt-team-probe.parquet` | 3 | $0.04 | substring-conflict incidence, WT k=21 |
| `runs/m6-wt-team-rerun.parquet` | 150 | $2.78 | WT `team` re-run under the fixed parser; spliced into `m6-wt-ladder-final.parquet` |
| `runs/_provprobe.parquet` | 9 | $0.00 | VPS BLAS-stability probe; reproduces `wt-random-vps` 9/9 exactly |
| `runs/m7-phase1.parquet` | 20 | $0.53 | mechanism probe: variable- vs experiment-level coverage |
| `runs/m7-coverage.parquet` + `-ms` | 150 | $0.00 | LLM-free coverage manipulation, the +0.0073/variable price |
| `runs/m7-varsplit.parquet` | 90 | $2.25 | `team_varsplit`: partition variables, not experiments |
| `runs/m7-p2-lt.parquet` | 270 | $3.72 | Phase 2 LT: `one_shot`, `critique`, `shared_blackboard` |
| `runs/m7-p2-ref.parquet` | 90 | $2.29 | same-era LT `llm_pc` reference for the Phase 2 panel |
| `runs/m7-p2-wt.parquet` | 600 | $5.56 | Phase 2 WT, all four arms including the loop, in one sweep |
| `runs/variance-probe.parquet` | 3,150 | $0.00 | selection vs measurement variance, 7 LT budgets, no LLM |
| `runs/variance-probe-1500.parquet` | 150 | $0.00 | max-rows control; refutes the subsample-thinning mechanism |
| `runs/variance-probe-wt.parquet` | 3,150 | $0.00 | the same decomposition on WT, 7 budgets, no LLM |
| `runs/rescored.parquet` (+`-bykey`) | 8,172 | $0.00 | every M7 design re-scored at 9 PC seeds; validated 191/191 against production |
| `runs/m7-coverage-lt-ends.parquet` | 180 | $0.00 | the coverage rule at LT k=6 and k=45, LLM-free |
| `runs/m7-coverage-wt.parquet` | 300 | $0.00 | WT random at 3 budgets; the LT-only coverage arm correctly skipped |
| `runs/m7-coverage-wt2.parquet` | 300 | $0.00 | the WT coverage arms, breadth and depth, 3 budgets x 50 seeds |
| `runs/m7-adaptive-lt.parquet` | 60 | $6.15 | `adaptive_feedback` vs same-sweep `llm_pc`, LT k=30, n=30 each (pre-registered, spec §8.7 row 7) |
| `runs/m7-adaptive-wt.parquet` | 200 | $8.26 | `adaptive_feedback` vs same-sweep `llm_pc`, WT k=14/21, n=50 each (pre-registered 2026-09-11; P1/P3 refuted, P2 held); re-scored at 300/1500 rows in `runs/rescored-adaptive-wt-rows{300,1500}*.parquet` |
| `runs/m7-adaptive-wt2.parquet` (+ `wt3`, killed at 11 cells) | 211 | $8.81 | the two summariser fixes (register §36): disclosure changed the `osr_ambient` buy rate by 0 points; exclusion-on-drops cannot fire at feedback time |
| `runs/m7-effect-lt.parquet` | 90 | $12.16 | `effect_feedback` vs `adaptive_feedback` vs `llm_pc`, LT k=30, n=30 each, same day (pre-registered; E1 refuted, coverage − loop replicates); re-scored in `runs/rescored-effect-lt-rows{300,1500}*` |
| `runs/xv-glm-lt.parquet` | 200 | $0.42 | cross-vendor, `glm-5.3-flash`: LT k=30 × {`llm_pc`, `team`, `team_varsplit`, `one_shot`} × n=50 (pre-registered C1–C4; C1/C2 fail at 300 rows and replicate at 1500, C4 holds); re-scored in `runs/rescored-xv-glm-lt-rows{300,1500}*` |
| `runs/xv-glm-wt.parquet` | 100 | $0.06 | cross-vendor, `glm-5.3-flash`: WT k=14 × {`llm_pc`, `team`} × n=50 (C5 tie on both vendors, C6 100 % certified); re-scored in `runs/rescored-xv-glm-wt-rows{300,1500}*` |
| `runs/m7-blackboard-feedback-lt.parquet` | 120 | $12.89 | `blackboard_feedback` (the co-author's ring: two voices, one record, one shared PC estimate) vs same-sweep `shared_blackboard`, `adaptive_feedback`, `llm_pc`, LT k=30, n=30, flash-0731 (pre-registered 2026-09-14; B1 fails at 300 rows on the CI rule and holds at 1500; B2/B3 hold at 300, fail at 1500; B4 fails); re-scored in `runs/rescored-bbfb-lt-rows{300,1500}*` |
| `runs/ring-probe-*.parquet` | 110 designs, $0 | add-one-entry probes on the ring sweep's designs (P-osr, P-repeat, P-ref, P-strong), 9 PC seeds, both caps, Accelerate; the ring's 1500-row loss is the dropped observational baseline (+0.054 when added back) — register §39 |
| `runs/lt-baseline-{granted,ungranted}-rows{300,1500}*.parquet` | 1,432 designs × 2 policies, $0 | every LT M7-era design re-scored with `uniform_reference` granted outside the budget vs as bought, same run, 9 seeds, both caps (pre-registered G1–G5 2026-09-14, all hold; four resolved verdicts become ties incl. the loop's k=6 win over the rule) — register §40 |
| `runs/m7-effort-lt.parquet` | 150 | $2.17 | the reasoning-effort probe, `glm-5.3-flash` with selection at `high`, LT k=30, n=50 × {`llm_pc`, `fan_in_homog`, `fan_in_homog3`} interleaved (pre-registered E1–E4 2026-09-16; E1 and E2 FAIL resolved, E3 holds); re-scored in `runs/rescored-effort-lt-rows{300,1500}*` |
| `runs/m7-three-scouts-lt.parquet` | 300 | $0.95 | the three-agent ablation, `glm-5.3-flash`, LT k=30, n=50 × six arms interleaved (`llm_pc`, `fan_in_homog`, `fan_in_homog3`, `fan_in_varsplit`, `fan_in_varsplit3`, `team_varsplit`; pre-registered T1–T5 2026-09-15, all hold at both caps); re-scored in `runs/rescored-3s-lt-rows{300,1500}*` |
| `runs/m7-blackboard-k6-control.parquet` | 60 | $0.11 | same-day `shared_blackboard` + `llm_pc` at LT k=6, DeepSeek flash-0731: the 30 Aug −0.057 replicates (−0.055 / −0.043 at 300 / 1500 rows) |
| `runs/m7-oneshot-shuffle-lt.parquet` | 90 | $0.57 | `one_shot_shuffle`, LT k=6/30/45: menu order per seed does not diversify k=30 |
| `runs/m7-oneshot-k6-control.parquet` | 60 | $0.17 | same-day `one_shot` + `one_shot_shuffle` at LT k=6, interleaved |
| `runs/m7-loop-k6-control.parquet` | 30 | $0.59 | same-day `llm_pc` at LT k=6; the 30 Aug single-call loss does not replicate |
| `runs/oracle-probe-{lt,wt}-*.parquet` | — | $0.00 | ground-truth oracle sets, static ranking, policies, arm purchase gains (`oracle_probe.py`) |
| `runs/rescored-vps-{rows300,rows1500,jci-rows1500}.parquet` (+`-bykey`) | 2,206 designs | $0.00 | the corpus under PC at two caps and JCI-PC at 1500, 9 seeds |
| `runs/rescored-vps-utigsp-lt.parquet` (+`-bykey`) | 769 designs | $0.00 | the LT corpus under UT-IGSP, never pooled, core-20 |
| `runs/rescored-vps-ges-rows1500-subset.parquet` (+`-bykey`) | 1,190 designs | $0.00 | LT k=30/45 + WT k=21 under GES at 1500 rows, 3 seeds — the cross-family check |
| `runs/jev-probe-lt.parquet` | 30 designs | $0.02 | `typesafe/jev-1.13` selection arms at LT k=30 (general prompt, coverage-in-prompt, fan-out, in-rule) scored at both caps; NOT orchestrator cells — a direct-API probe |
| `runs/jev-probe-edges.json` | — | $0.02 | the same model's edge prior over all 1,406 LT node pairs, 5 order-shuffled draws (AUC 0.879 source→sink) |
| `runs/rescored-jev-ges-rows{300,1500}.parquet` | 50 designs | $0.00 | the probe's designs under GES at both caps — the cross-family check on the Jev verdict (GES@1500 widens it to −0.105; GES@300 resolves nothing for anyone) |
| `runs/rescored-jev-jci-rows1500.parquet` | 50 designs | $0.00 | the same under JCI-PC at 1500 (−0.044, resolved below) |
| `runs/rescored-jev-loopmatched-rows{300,1500}.parquet` | 180 designs | $0.00 | the probe's 50 designs plus the LT k=30 `llm_pc` designs of `m7-p2-ref` / `xv-glm-lt` / `m7-effort-lt`, re-scored together on ONE backend — the backend-matched Jev-vs-loop contrast that replaces retraction 2's cross-BLAS figure |
| `runs/rescored-t4-{k30,ends}-{pc5000,jci5000,jcireg5000}.parquet` | 380 designs | $0.00 | LT loop / team / varsplit / rule / random at 5000 rows under PC and JCI-PC (per-variable and per-regime indicators): pooling distortion is shared by every arm; the rewrite's tradeoff is not supported |
| `runs/floor-rerun-{lt,wt}.parquet` (+ `rescored-floor-rows{300,1500}`) | 200 | $6.71 | the pre-registered contract-as-floor re-run: `uncontracted` vs same-day `llm_pc`, LT k=30 / WT k=21, n=50, purchase lists recorded, DeepSeek on CoreWeave |
| `runs/feedback-exo-2026-12-21/` | re-score | $0.00 | every feedback arm's recorded lists under plain PC and PC + manipulable exogeneity, both caps, VPS/OpenBLAS (pre-registered) |
| `runs/feedback-ges-2026-12-22/` | re-score | $0.00 | the same lists under GES, both caps, local/Accelerate (pre-registered) |
| `runs/m7-ges-feedback-lt.parquet` | 90 | $1.31 | LT k=30, loop / feedback from PC / feedback from GES, n=30 each, all `low` (pre-registered) |
| `runs/strong-light-swap-2026-12-22/` | re-score | $0.00 | strong red and blue swapped into the feedback lists and weakened in the loop lists (pre-registered) |
| `runs/data-analyst-lt-*.parquet` (copies and scores in `runs/data-analyst-sweep/`) | 150 | $6.89 | LT k=30, the loop with Python on its bought tables against the loop, V4 Flash and V4.1 Flash, plus coverage feedback on V4.1, n=30 each, all `low` (pre-registered) |
| `runs/scoring-goal-lt-*.parquet` (copies and scores in `runs/scoring-goal-sweep/`) | 120 | $6.07 | LT k=30, V4.1 Flash, loop and data analyst, each with and without one paragraph on how purchases are scored, n=30 each, all `low` (pre-registered) |
| `runs/estimator-probe-2026-09-25/` | 1,662 designs + probes | ~$1.00 | the estimator-headroom follow-up, local/Accelerate: wiring and settings-first oracles, the withdrawn regression estimator and its null test, PC with background knowledge on rule lists, every Figure-2 arm under PC + manipulable exogeneity (`arms-exo.parquet`), JCI variants, the LT edge split, GES + knowledge, and the estimation-stage LLM probes (Jev prior into PC; DeepSeek and Jev emitting graphs, real vs anonymised names, ~$1); scripts alongside. VPS/OpenBLAS files: `vps-exo-pass.jsonl` (items 4–5, confirmed), `vps-greedy-ceiling.jsonl`, `vps-ceiling-v2.jsonl` (item 10); `make_exo_table.py` writes the paper's supplement Table 9 |
| `runs/fig2-fill-{lt,wt}.parquet` (+ `rescored-fig2-rows{300,1500}`) | 330 | $8.60 | the pre-registered Figure 2 fill: team / varsplit / same-day loop at LT k=6/45 and WT k=7, DeepSeek on CoreWeave; P1 3/3, P2 9/10, P3 one interval-rule fail against a loop below random, P5 a pre-registration error at LT k=6 |

**Never pool rows whose `blas_backend` differs** — see register §10. Every
sweep above ran on Linux / `scipy-openblas` except `runs/m4-pilot.parquet`
and the `curve-*` files, which are macOS / Accelerate. `m6-controls`'s
backend was attributed from a run log until 2026-08-29, when it was
positively verified against a platform-stamped file (register §13).

**Never pool across the collinear-fix boundary either** (register §13). The
fix of 2026-08-25 changes 20% of LT `random` cells — with *perfect* separation
against `n_collinear_dropped`, so it is a version difference, not noise. The
marker is whether a file carries that column. Pre-fix: `m4-pilot`,
**`m6-ladder`**, `m6-controls`, `curve-lt-random`, `curve-wt-random`.
Post-fix: everything else above. **Audited 2026-08-29: no published contrast
crosses the boundary** — the LT ladder's five arms ran pre-fix together,
`agg-ablation` and `pro-*` each carry their own control, and the uncontracted
contrast draws both baselines from post-fix files. For scale: the
cross-backend gap is ΔF1 = 0.055, larger than most effects reported below.

Chambers: light tunnel (LT) 38 nodes / 57 edges / 59-experiment menu; wind
tunnel (WT) 32 / 42 / 28. PC with Fisher-Z at alpha=0.05, 300-row subsample,
collinearity threshold 0.999. MDE = 2.8 * sd * sqrt(2/n) throughout.

---

## A LOOP THAT SEES ONLY ITS OWN PURCHASES LOSES TO ONE PASS WHEN IT HAS NEITHER A STATED GOAL NOR HIGH EFFORT; THE GOAL AND HIGH EFFORT EACH HELP AND PARTLY REPLACE EACH OTHER; NO VERSION BEATS A FULL-STRENGTH COVERAGE RULE (2026-12-31, V4.1 Flash, LT k=30, `runs/loop-goal-sweep/`, $3.20)

Pre-registered in `docs/superpowers/specs/2026-12-31-loop-goal-effort-prereg.md`. One pass or a loop ×
told the goal or not × effort `low` or `high`, 50 runs each, 400 in all. Every run ok with 30 distinct
purchases, no random pick, all on Doubleword. GES on local/Accelerate, PC on VPS/OpenBLAS; 9 seeds,
directed F1, 95% Welch–Satterthwaite. **The unit is the run**, not the distinct set as in the sections
below, because one pass repeats its lists. Script: `loop_goal_effort_analysis.py`.

**Registered main effects at 1500 rows: loop HURTS, goal HELPS, effort HELPS. P1 to P4 all held.**

| average effect | GES | PC + exo | plain PC (descriptive) |
|---|---|---|---|
| loop − one pass | −0.025 [−0.032, −0.018] | −0.007 [−0.011, −0.004] | −0.012 [−0.017, −0.008] |
| told − not told | +0.031 [+0.024, +0.038] | +0.028 [+0.025, +0.032] | +0.010 [+0.006, +0.014] |
| `high` − `low` | +0.019 [+0.012, +0.026] | +0.007 [+0.003, +0.010] | +0.012 [+0.008, +0.016] |

At 300 rows all nine keep their sign and exclude zero.

| F1 at 1500 rows | GES | PC + exo | plain PC | distinct lists in 50 runs | buys exactly the full-strength list | cost per run |
|---|---|---|---|---|---|---|
| one pass, `low` | 0.654 | 0.555 | 0.443 | 7 | 6% | $0.0003 |
| one pass, `high` | 0.668 | 0.563 | 0.447 | 2 | 28% | $0.0006 |
| one pass, told, `low` | 0.677 | 0.583 | 0.443 | 5 | 92% | $0.0004 |
| one pass, told, `high` | 0.672 | 0.574 | 0.444 | 4 | 60% | $0.0014 |
| loop, `low` | 0.586 | 0.527 | 0.399 | 49 | 0% | $0.0087 |
| loop, `high` | 0.650 | 0.559 | 0.443 | 36 | 8% | $0.0256 |
| loop, told, `low` | 0.664 | 0.582 | 0.442 | 20 | 60% | $0.0070 |
| loop, told, `high` | 0.670 | 0.578 | 0.443 | 23 | 54% | $0.0199 |

**Corrected 2027-01-01.** The exact shares above first read 94%, 12%, 88% and 72% where they now read
92%, 8%, 60% and 54%: the script counted lists that share at least 29 of the 30 entries. No score used them.

**What the goal changes (exploratory).** Untold, one pass mostly buys one list, each variable at its
medium setting (42 of 50 runs at `low`, 36 at `high`). Told, it mostly buys the full-strength list (46 and 30). So for one pass
the goal changes the strength, not the coverage (28.6 against 28.9 of 29 variables at `low`).

**The averages come mostly from one version (descriptive).** The plain loop at `low` covers 25.9 of the
29 variables, the others 28.6 to 29.0 (without the reference experiment). Against one pass it loses 0.068 under GES and 0.028 under PC + exo. Once the loop is
told the goal, the loss is 0.013 [0.002, 0.023] at `low` and not shown at `high` under GES, and not shown at
either effort under PC + exo. At 300 rows the told loop is slightly ahead of one pass under both PC
variants (+0.004 to +0.010; one of the four not clear). High effort lifts the plain loop by 0.064 and 0.032 and shows no gain once the goal
is stated. So the finding is not that loops hurt, but that this loop adds nothing that a goal or more
effort does not.

**Against the rules.** The full-strength rule buys each variable once at its strongest setting
(`2026-12-31-full-strength-rule-prereg.md`, `runs/strong-rule/`, 100 lists). At k=30 and 1500 rows it
beats the ordinary rule by +0.028 [+0.019, +0.037] under GES (0.682) and +0.025 [+0.022, +0.029] under
PC + exo (0.588); at k=6, k=15 and 300 rows no difference is shown. Seven of the eight versions score below it
under both estimators. The eighth, one pass told the goal at `low`, is NOT SHOWN to differ
(−0.005 [−0.012, +0.001] and −0.004 [−0.009, +0.000]). Three versions BEAT the ordinary rule: one pass
told at either effort, and the told loop at `high`.

**Over distinct lists** (registered beside): effort still HELPS, the loop is NOT SHOWN, and the goal
DEPENDS ON THE ESTIMATOR (+0.026 [−0.012, +0.063] under GES, +0.017 [+0.001, +0.033] under PC + exo). One pass has 2
to 7 lists per version, so its means rest on few designs.

**Limits.** One model, one testbed, one budget, one wording of the goal. This loop sees its past
purchases, not their data, so nothing here speaks against a loop that receives new information.

---

## AT `high` EFFORT GLM'S LOOP BEATS THE COVERAGE RULE ON THE LIGHT TUNNEL UNDER GES AND PC + EXOGENEITY AT 1500 ROWS; IT DOES SO BY BUYING EVERY VARIABLE AT ITS STRONGEST SETTING (2026-12-30/31, GLM 5.3 Flash at `high`, LT k=30, `runs/glm-high-sweep/`, $6.29)

Pre-registered in `docs/superpowers/specs/2026-12-30-glm-high-effort-prereg.md`, to test a lead
found after the fact in 50 runs of 16 September. 300 runs on new seeds: 100 plain loops, 100 loops
told the goal, 100 new rule lists. The sweep stopped at its $5 limit after 132 runs and was resumed
at $11 before any score was read. None failed, no random pick, all on BaseTen. GES on
local/Accelerate, PC on VPS/OpenBLAS; 9 seeds, clustered by distinct set, 95% Welch, directed F1.
Script: `glm_high_effort_analysis.py`. R = beyond the MDE.

| F1 | loop (58 sets) | told loop (40 sets) | rule (100 sets) | loop − rule | told loop − rule |
|---|---|---|---|---|---|
| GES, 1500 rows | 0.669 | 0.679 | 0.656 | +0.013 [+0.003, +0.024] | +0.023 [+0.014, +0.032] R |
| PC + exo, 1500 | 0.583 | 0.588 | 0.564 | +0.019 [+0.015, +0.024] R | +0.024 [+0.020, +0.028] R |
| plain PC, 1500 (descriptive) | 0.439 | 0.444 | 0.453 | −0.014 [−0.020, −0.008] R | −0.009 [−0.015, −0.002] |
| GES, 300 rows | 0.598 | 0.612 | 0.597 | +0.001 [−0.010, +0.011] | +0.015 [+0.006, +0.024] |
| PC + exo, 300 | 0.504 | 0.508 | 0.500 | +0.003 [−0.001, +0.008] | +0.007 [+0.002, +0.013] R |
| plain PC, 300 (descriptive) | 0.430 | 0.437 | 0.428 | +0.002 [−0.003, +0.007] | +0.009 [+0.004, +0.014] R |

**Registered reading: both loops BEAT THE RULE.** P1 and P2 held. P3 failed: the told loop beats the
plain loop under both estimators, barely (+0.010 [+0.001, +0.018] under GES, +0.005 [+0.000, +0.010]
under PC + exo). Against the 30 archived rule lists both loops lead by +0.020 to +0.030, all R.

**The lead depends on the setting.** At 300 rows only the told loop keeps it. Under plain PC at 1500
rows the rule leads both loops.

**What the agents buy (exploratory, seen after the scores).** The most common set, 41 of 100 plain
and 57 of 100 told runs, is exactly the reference experiment plus each of the other 29 variables once
at its strongest available setting (20 strong, 9 medium where the menu has no strong one). The rule
covers the same variables but draws medium or strong at random, 10 strong on average. That set scores
0.680 under GES and 0.588 under PC + exo in the agents' purchase orders. So the lead is over this
rule, not over every simple rule; `2026-12-31-full-strength-rule-prereg.md` adds the stronger one.

**Behaviour.** Variables covered per run: loop 29.2, told loop 29.7. The plain loop writes a median of
2,878 tokens per purchase and costs $0.049 per run, the told loop 440 and $0.014. Loops were asked
again after an unreadable reply in 45 and 36 of 100 runs.

**Limits.** One model, one testbed, one budget. It says nothing about V4.1 or the wind tunnel at
`high`. "No agent reliably beats the rule" holds at `low` effort only.

---

## ON A SECOND MODEL, STATING THE GOAL AGAIN HELPS ON THE LIGHT TUNNEL; THE DATA ANALYST'S WIND-TUNNEL GAIN IS SMALL, SHOWS UNDER ONE ESTIMATOR ONLY AND VANISHES WITH EQUAL ROWS (2026-12-30, GLM 5.3 Flash at `low`, LT k=30 and WT k=21, `runs/goal-data-sweep/`, $5.71)

Pre-registered in `docs/superpowers/specs/2026-12-29-goal-data-glm-prereg.md`
(committed before launch; providers and cost limit amended during it, before any score
was read). 560 runs, 60 per arm on LT and 80 on WT, fresh seeds, none failed, no random
pick. GES on local/Accelerate, PC + exo and plain PC on VPS/OpenBLAS; 9 seeds,
clustered by design, 95% Welch intervals, directed F1, 1500 rows and uniform sampling
primary. Script: `goal_data_glm_analysis.py`. R = beyond the MDE.

| F1, 1500 rows | loop | neutral paragraph | told loop | told analyst | rule |
|---|---|---|---|---|---|
| LT, GES | 0.624 | 0.602 | 0.649 | 0.657 | 0.649 |
| LT, PC + exo | 0.562 | 0.548 | 0.567 | 0.569 | 0.562 |
| LT, plain PC (descriptive) | 0.405 | 0.387 | 0.424 | 0.428 | 0.447 |
| WT, GES | 0.273 | 0.270 | 0.275 | 0.278 | 0.294 |
| WT, PC + exo | 0.412 | 0.409 | 0.421 | 0.438 | 0.495 |
| WT, plain PC (descriptive) | 0.209 | 0.206 | 0.218 | 0.229 | 0.246 |
| WT, GES, equal rows | 0.266 | 0.261 | 0.272 | 0.270 | 0.254 |
| WT, PC + exo, equal rows | 0.453 | 0.438 | 0.453 | 0.450 | 0.482 |
| variables covered per run, LT / WT | 25.2 / 17.9 | 24.3 / 18.1 | 27.1 / 17.7 | 25.6 / 18.0 | |
| output tokens per purchase, median, LT / WT | 47 / 22 | 2,073 / 1,054 | 77 / 43 | 687 / 631 | |

| Contrast, 1500 rows | LT, GES | LT, PC + exo | WT, GES | WT, PC + exo |
|---|---|---|---|---|
| **told loop − neutral paragraph** (primary on LT) | +0.047 [+0.031, +0.064] R | +0.019 [+0.009, +0.030] R | +0.005 [−0.004, +0.014] | +0.012 [−0.003, +0.027] |
| **told analyst − told loop** (primary on WT) | +0.008 [−0.010, +0.026] | +0.002 [−0.007, +0.012] | +0.003 [−0.005, +0.012] | +0.018 [+0.003, +0.033] |
| neutral paragraph − loop | −0.023 [−0.041, −0.004] | −0.014 [−0.024, −0.003] | −0.003 [−0.012, +0.005] | −0.003 [−0.019, +0.012] |
| told loop − loop | +0.025 [+0.008, +0.042] R | +0.005 [−0.005, +0.015] | +0.001 [−0.008, +0.011] | +0.009 [−0.005, +0.023] |
| told loop − rule | +0.000 [−0.015, +0.016] | +0.005 [−0.004, +0.014] | −0.019 [−0.027, −0.011] R | −0.075 [−0.098, −0.051] R |
| told analyst − rule | +0.008 [−0.011, +0.027] | +0.007 [−0.001, +0.016] | −0.016 [−0.022, −0.009] R | −0.057 [−0.081, −0.032] R |

Registered readings: the goal effect on LT **holds**; the data effect on WT **depends on
the estimator**, and is **not shown** with equal rows (GES −0.002 [−0.011, +0.008], PC +
exo −0.003 [−0.012, +0.007]). P1 to P4 held: the goal holds, the data does not hold, no
arm beats the rule under both estimators on either testbed, and the goal raises LT
coverage (+2.85 [+2.24, +3.46]).

**At 300 rows** the LT goal effect is +0.028 [+0.016, +0.040] R under GES and +0.028
[+0.018, +0.037] R under PC + exo. The WT data effect is +0.005 [−0.004, +0.014] and
+0.013 [+0.001, +0.026].

**Part of the goal effect is the neutral paragraph hurting.** On GLM it lowers the loop
under both estimators, so against the plain loop the goal gains under GES only. On V4.1
the neutral paragraph made no clear difference and the told loop beat the plain loop
under both (+0.060 [+0.033, +0.087] R and +0.040 [+0.028, +0.052] R). Report both
comparisons. The neutral arm also wrote 25 to 48 times as many tokens per purchase as
the plain and told loops.

**Beside V4.1.** V4.1's data effect on WT was +0.014 and +0.079 R, and +0.045 R under PC
+ exo with equal rows. GLM's is smaller and does not survive equal rows. The models ran on
different days and GLM wrote far less at the same setting, so this does not say whether
ability or amount of reasoning explains the difference.

**Against the rule with equal rows (WT).** Under GES the loop, told loop and told analyst
lead it (+0.012 to +0.018); under PC + exo all four arms trail it (−0.028 to −0.044 R).
V4.1 showed the same split.

**Checks.** The loops were asked again after an unreadable reply in 78 of 420 runs; the
analyst always had this. All 3,480 analyst purchases match a reply. No access to the
network, system files or the chamber package was found. The analyst ran PC or GES itself
in 19 of 140 runs, and bought 64% of its later experiments without running a program. The
server rebooted during the PC scoring; that pass was restarted, and 18 scores repeated
after the reboot were identical.

**Limits.** One budget per testbed, one goal wording, `low` effort only. In 50 older runs
at `high`, GLM's plain loop led the rule on LT (+0.015 [−0.001, +0.032] under GES, +0.014
[+0.005, +0.023] under PC + exo; found after the fact, `runs/glm-room-2026-12-29/`).
"No agent beats the rule" is therefore claimed at `low` effort only.

---

## STATING THE GOAL DOES NOT HELP ON THE WIND TUNNEL, AND A SECOND AGENT AGAIN SHOWS NO GAIN; HOW THE AGENTS COMPARE WITH THE RULE DEPENDS ON THE ESTIMATOR AND ON THE ROW SAMPLING (2026-12-29, V4.1 Flash, WT k=21, `runs/goal-wind-sweep/`, $5.07)

Pre-registered in `docs/superpowers/specs/2026-12-28-goal-wind-tunnel-prereg.md`
(committed before launch). 250 runs, 50 per arm, fresh seeds, none failed. GES on
local/Accelerate, PC + exo and plain PC on VPS/OpenBLAS; 9 seeds, clustered by
design, 95% Welch intervals, directed F1, 1500 rows and uniform sampling primary.
Script: `goal_wind_analysis.py`. The analyst's traces were audited before any score
was read: all 1,050 purchases matched a reply, and no access to the network, system
files or the chamber package was found. R = beyond the MDE.

k=21 and not 14, because at 14 the loop already ties the rule under PC + exo.

| F1, 1500 rows | loop | neutral paragraph | told loop | told analyst | told team | rule |
|---|---|---|---|---|---|---|
| GES | 0.260 | 0.260 | 0.268 | 0.282 | 0.267 | 0.294 |
| PC + exo | 0.402 | 0.399 | 0.385 | 0.465 | 0.380 | 0.495 |
| plain PC (descriptive) | 0.205 | 0.212 | 0.185 | 0.238 | 0.182 | 0.246 |
| GES, equal rows | 0.273 | 0.272 | 0.266 | 0.267 | 0.267 | 0.254 |
| PC + exo, equal rows | 0.434 | 0.432 | 0.418 | 0.463 | 0.419 | 0.482 |
| variables covered, per run | 16.6 | 16.3 | 16.4 | 19.8 | 16.2 | |
| distinct sets, of 50 runs | 44 | 30 | 37 | 27 | 49 | 27 |

| Contrast, 1500 rows | GES | PC + exo | GES, equal rows | PC + exo, equal rows |
|---|---|---|---|---|
| **primary: told loop − neutral paragraph** | +0.008 [−0.004, +0.021] | −0.014 [−0.030, +0.003] | −0.006 [−0.019, +0.006] | −0.014 [−0.026, −0.001] |
| second: told team − told loop | −0.001 [−0.012, +0.011] | −0.006 [−0.021, +0.010] | +0.001 [−0.008, +0.010] | +0.001 [−0.010, +0.012] |
| neutral paragraph − loop | −0.000 [−0.012, +0.012] | −0.003 [−0.021, +0.014] | −0.000 [−0.013, +0.012] | −0.003 [−0.016, +0.011] |
| told analyst − told loop | +0.014 [+0.002, +0.026] | +0.079 [+0.054, +0.105] R | +0.001 [−0.010, +0.013] | +0.045 [+0.028, +0.061] R |
| told loop − rule | −0.025 [−0.035, −0.016] R | −0.110 [−0.134, −0.086] R | +0.012 [+0.002, +0.021] | −0.064 [−0.078, −0.049] R |
| told analyst − rule | −0.012 [−0.021, −0.003] | −0.031 [−0.061, +0.000] | +0.013 [+0.001, +0.026] | −0.019 [−0.038, −0.001] |

Registered readings: the goal effect is **not shown** and the team shows **no gain**,
both also under equal rows. P2, P3 and P5 held. P1 failed: the goal does not help
under PC + exo. P4 failed: the told loop covers no more variables than the neutral
one (−0.15 [−0.52, +0.22]).

**At 300 rows** the told loop − neutral paragraph is +0.010 [−0.001, +0.022] under
GES and −0.031 [−0.047, −0.014] R under PC + exo. The team ties the told loop under
both.

**Against the rule.** Under PC + exo every arm is below the rule at 1500 rows, though
the told analyst's interval touches zero under uniform sampling. Under GES the rule
leads all five arms with uniform sampling and trails all five with equal rows (by
0.012 to 0.019; only the loop's lead is beyond its MDE).

**Checks.** One neutral run had a fallback and another was partly served by
StepFun. Without them the primary is +0.010 [−0.003, +0.022] and
−0.013 [−0.030, +0.004]. All 50 team budgets are certified.

**Exploratory.** On LT the told loop covered more variables than the neutral one
(28.6 against 26.4 per run); here it covers the same number and buys other
experiments instead (`validate_osr_ambient` in 78% of runs against 14%). The goal may
help only where it broadens the purchases. Two testbeds cannot establish that. The
told analyst covers more than the told loop here and fewer on LT (22.0 against 28.6).

**Limits.** One budget, one model, one goal wording, low effort. The GES interval
still allows an effect of +0.021, about the whole gap to the rule, so the GES result
is not evidence of no effect. LT and WT ran on different days, so the sizes of the two
goal effects are not compared.

---

## WITH THE GOAL STATED, A SECOND AGENT SHOWS NO GAIN: A TWO-WAY PLANNER + ANALYST TEAM DOES NOT BEAT THE SINGLE AGENTS, AND THE PAPER'S TEAM LOSES TO THE LOOP ON V4.1; THE LIFT COMES FROM THE GOAL, NOT FROM A LONGER PROMPT (2026-12-24/25, V4.1 and V4 Flash, LT k=30, `runs/goal-topology-sweep/`, $14.82)

Pre-registered in `docs/superpowers/specs/2026-12-24-goal-topology-prereg.md`
(committed before launch). 330 runs, 30 per arm, fresh seeds, none failed. GES on
local/Accelerate, PC + exo and plain PC on VPS/OpenBLAS; 9 seeds, clustered by
design, 95% Welch intervals, directed F1, 1500 rows primary. Script:
`goal_topology_analysis.py`. The traces of both arms that run code were audited
before any score was read: every purchase matched a reply except one recorded
fallback, and no access to the network or the chamber package was found.
R = beyond the MDE.

| F1, V4.1, 1500 rows | loop | neutral paragraph | told loop | told analyst | team | told team | planner + analyst | rule |
|---|---|---|---|---|---|---|---|---|
| GES | 0.606 | 0.595 | 0.666 | 0.613 | 0.577 | 0.596 | 0.583 | 0.649 |
| PC + exo | 0.530 | 0.541 | 0.570 | 0.589 | 0.518 | 0.548 | 0.577 | 0.562 |
| variables covered, per run | 26.5 | 26.4 | 28.6 | 22.0 | 22.3 | 23.9 | 21.2 | 29 |
| distinct sets | 30 | 30 | 14 | 29 | 30 | 30 | 30 | |

| Contrast | GES 1500 | PC + exo 1500 | GES 300 | PC + exo 300 |
|---|---|---|---|---|
| **primary: planner + analyst − told loop** | −0.083 [−0.127, −0.039] | +0.007 [−0.013, +0.026] | −0.046 R | +0.004 |
| **primary: planner + analyst − told analyst** | −0.030 [−0.080, +0.019] | −0.013 [−0.034, +0.008] | −0.019 | −0.020 |
| second: told team − told loop, V4.1 | −0.070 [−0.103, −0.037] R | −0.023 [−0.034, −0.011] R | −0.023 | −0.036 R |
| second: told team − told loop, V4 | −0.018 [−0.066, +0.029] | −0.024 [−0.036, −0.011] | −0.020 | −0.029 |
| told loop − neutral paragraph | +0.071 [+0.042, +0.099] R | +0.029 [+0.017, +0.042] R | +0.027 | +0.026 R |
| neutral paragraph − loop | −0.011 [−0.040, +0.019] | +0.010 [−0.004, +0.025] | +0.000 | −0.001 |
| goal effect on the V4.1 loop | +0.060 R | +0.040 R | +0.028 | +0.024 R |
| goal effect on the V4.1 team | +0.019 [−0.016, +0.054] | +0.030 R | +0.036 R | +0.025 R |
| team − loop, untold, V4 | −0.040 R | −0.023 R | −0.023 R | −0.035 R |
| team − loop, untold, V4.1 | −0.028 [−0.058, +0.001] | −0.012 [−0.027, +0.002] | −0.031 R | −0.036 R |
| told loop − rule, V4.1 | +0.017 [−0.005, +0.038] | +0.008 [−0.000, +0.016] | −0.001 | +0.002 |
| told analyst − rule, V4.1 | −0.036 [−0.068, −0.004] | +0.027 R | −0.028 R | +0.026 R |

Registered readings: the primary is **no gain shown**; the told team **loses** on
V4.1 and shows **no gain** on V4; **the goal matters**. P1 and P3 to P6 held. P2
failed: the planner + analyst team covers no more variables than the told analyst
(−0.6 [−1.9, +0.8]).

**Two arms against the rule, measured twice.** The told loop's lead did not clear
zero again (+0.019 and +0.019 on 23 December, +0.017 and +0.008 here), so it is
level with the rule, not above it. The told analyst leads under PC + exo both
times (+0.029, +0.027) and never under GES.

**Cost.** The planner + analyst team cost $0.21 per run against $0.08 for the told
analyst and ran 183 programs against 64. More analysis did not buy a gain.

**Checks.** StepFun served part of 23 of the 30 planner + analyst runs. Without
StepFun runs its deficits under GES are larger, on 7 runs. Leaving out runs with a
fallback changes no reading.

**Exploratory.** Within the planner + analyst arm, GES F1 rises with the number of
variables covered (r = 0.65). In both sweeps the V4.1 arms that see data cover
fewer variables than the loop with the same goal wording.

**Limits.** One chamber, one budget, two models of one family, one goal wording,
low effort. The goal effect did not carry over to WT (section above). On V4 the told loop bought 4 distinct sets in 30 runs, so contrasts
with it are weak. The planner + analyst design was chosen after the sweep of
23 December. Both of its agents run the same model.

---

## TELLING THE AGENT HOW ITS PURCHASES ARE SCORED LIFTS THE LOOP AND THE DATA ANALYST UNDER BOTH ESTIMATORS; ACCESS TO THE DATA ALONE SHOWS NO GAIN (2026-12-23/24, V4.1 Flash, LT k=30, `runs/data-analyst-sweep/`, `runs/scoring-goal-sweep/`, $12.96)

Two pre-registered sweeps: `docs/superpowers/specs/2026-12-22-data-analyst-prereg.md`
and `2026-12-23-scoring-goal-prereg.md`. GES scored on local/Accelerate, PC with
no edge into a settable variable ("PC + exo") on VPS/OpenBLAS; 9 seeds,
clustered by design, 95% Welch intervals, directed F1, 1500 rows primary. The
rule's 30 lists are archived ones. Scripts: `data_analyst_sweep.sh`,
`data_analyst_rescore.sh`, `data_analyst_audit.py`, `data_analyst_analysis.py`,
`scoring_goal_analysis.py`. Every trace was audited before any score was read:
no purchase without a matching reply except recorded fallbacks, and no access to
the network, system files or the chamber package. R = beyond the MDE.

**1. The data analyst** is the loop with the full table of every experiment it
bought and up to eight Python programs before each purchase. Primary reading on
V4.1: **no gain shown**, against the loop and against the rule.

| 1500 rows | GES | PC + exo |
|---|---|---|
| V4.1: analyst − loop | −0.030 [−0.063, +0.003] | −0.027 [−0.046, −0.007] |
| V4.1: analyst − rule | −0.076 R | −0.057 R |
| V4: analyst − loop | −0.023 [−0.046, −0.001] | −0.004 [−0.017, +0.009] |
| V4: analyst − rule | −0.014 | +0.001 |
| V4.1 gain minus V4 gain | −0.007 [−0.046, +0.033] | −0.023 [−0.046, +0.000] |

At 300 rows the V4.1 analyst is −0.040 R and −0.051 R against the loop.
Predictions: P1 and P2 held; P3 (V4.1 analyst at least V4's) and P4 (above
coverage feedback under GES) failed. The V4.1 analyst covered 20.0 of 29
variables against the loop's 26.0, bought several strengths of one setting and
ran no program before 45% of its purchases. Only 2 of its 30 runs used PC or GES
themselves, against 29 of 30 for V4.

**2. Told the scoring.** One paragraph (`SCORING_GOAL`) says that the tables are
pooled, a fixed number of rows is drawn, a standard causal-discovery algorithm
estimates one graph over all measured variables, and the score is the F1 of its
edges. It names no estimator and no strategy.

| F1, 1500 rows | loop | loop, told | analyst | analyst, told | rule |
|---|---|---|---|---|---|
| GES | 0.618 | 0.668 | 0.609 | 0.646 | 0.649 |
| PC + exo | 0.529 | 0.581 | 0.519 | 0.591 | 0.562 |
| variables covered | 26.3 | 28.8 | 19.6 | 22.5 | 29 |

| Contrast | GES 1500 | PC + exo 1500 | GES 300 | PC + exo 300 |
|---|---|---|---|---|
| **primary: told analyst − told loop** | −0.021 [−0.050, +0.007] | +0.010 [+0.001, +0.020] | −0.028 | +0.024 |
| goal effect on the loop | +0.050 R | +0.052 R | +0.038 R | +0.032 R |
| goal effect on the analyst | +0.037 [+0.004, +0.070] | +0.073 R | +0.027 | +0.081 R |
| told loop − rule | +0.019 [+0.0005, +0.037] | +0.019 R | +0.011 | −0.001 |
| told analyst − rule | −0.003 | +0.029 R | −0.017 | +0.023 R |
| replication: analyst − loop | −0.009 | −0.011 | −0.017 | −0.025 |

Registered readings: the primary **depends on the estimator**; the goal effect
**helps** both arms; the told loop **beats the rule** and the told analyst does
so under PC + exo only. All five predictions held.

**Read the told loop's lead over the rule with care.** The GES interval clears
zero by 0.0005 and is below its MDE, and at 300 rows both estimators tie. It did
not clear zero in the sweep of 24 December (section above). One model, one chamber, one budget. None of the feedback and analyst arms run or
re-scored since 21 December leads the rule under both estimators on this chamber.

**What the paragraph changed (descriptive).** The told loop covers nearly every
variable and prefers strong versions (19.8 strong entries per list against 7.0),
both strong lights always. It nearly stops varying: 11 distinct sets in 30 runs,
one of them bought 20 times. Its n in every contrast above is therefore 11.

**Consequence for older results.** Every LLM arm before this was told only to
pick experiments. That no arm is above the rule at LT k=30 and 45 or on the
wind tunnel (all-`low` sweep, 29 September) was measured under that wording.
The topology contrasts with a stated goal are in the section above. `team`'s
negotiation prompt already asks for a plan "that covers as much as possible",
which the loop was never told.

**Limits.** One chamber, one budget, one model for the goal test, one wording,
low effort. The analyst uses far more tokens than the loop: the budget is equal
in experiments, not in compute.

---

## COVERAGE FEEDBACK BEATS THE RULE ON THE LIGHT TUNNEL UNDER PC + EXOGENEITY, LOSES TO IT ON THE WIND TUNNEL AT k=21, AND LOSES UNDER GES; THE ESTIMATOR DOES NOT EXPLAIN EFFECT FEEDBACK'S LOSS (2026-12-21/22, VPS/OpenBLAS, `runs/feedback-exo-2026-12-21/`, $0)

Pre-registered in `docs/superpowers/specs/2026-12-21-feedback-exo-rescore-prereg.md`.
Recorded purchase lists of every feedback arm, re-scored under plain PC and
under PC with no edge allowed into a variable the menu can set ("PC + exo"),
300 and 1500 rows, 9 PC seeds, clustered by design. No LLM calls. Scripts:
`feedback_exo_rescore.sh`, `feedback_exo_analysis.py`. Wiring check passed:
the 30 rule lists, re-scored in the same pass, equal the archived scores in
all four settings.

**1. Primary test: not shown.** Effect feedback loses to the loop at LT k=30,
300 rows by as much under PC + exo as under plain PC: −0.018 [−0.027, −0.009]
against −0.019 [−0.029, −0.008]; change +0.001 [−0.007, +0.008]. The
prediction was +0.015. The 12 September reading, that the signal is "right
about the chamber and wrong about the estimator", is not supported for this
estimator. At 1500 rows effect feedback ties the loop under both.

**2. Coverage feedback − rule, directed F1** (R = resolved):

| run | k | plain PC, 300 / 1500 | PC + exo, 300 / 1500 |
|---|---|---|---|
| `m7-effect-lt` | LT 30 | +0.010 / −0.002 | +0.015 R / +0.026 R |
| `m7-adaptive-lt` | LT 30 | +0.021 R / −0.002 | +0.029 R / +0.022 R |
| `m7-blackboard-feedback-lt` | LT 30 | +0.010 / −0.006 | +0.015 R / +0.027 R |
| `m7-adaptive-wt` | WT 14 | −0.030 R / +0.001 | −0.005 / −0.005 |
| `m7-adaptive-wt2` | WT 14 | −0.027 R / +0.004 | −0.011 / +0.002 |
| `m7-adaptive-wt` | WT 21 | −0.027 R / −0.003 | −0.039 R / −0.048 R |
| `m7-adaptive-wt2` | WT 21 | −0.025 R / −0.004 | −0.035 R / −0.046 R |

Prediction P3 (no feedback arm resolves above the rule at both caps) failed on
the light tunnel. P2 held: effect feedback is 0.038 and 0.029 below coverage
feedback under PC + exo.

**3. Coverage feedback − loop.** Under PC + exo at LT k=30: +0.020 / +0.035 /
+0.022 at 300 rows (all R) and +0.029 R / +0.015 (below its MDE of 0.016) /
+0.029 R at 1500. On the wind tunnel it resolves only at k=21, 1500 rows
(+0.042, +0.037). Its plain-PC loss to the loop at WT k=14, 300 rows (−0.044,
−0.028) goes away under PC + exo (−0.003, −0.002).

**4. Two voices, one record, the same feedback** (`blackboard_feedback`, one
run): above the rule under PC + exo (+0.030 R / +0.041 R) and above the loop
(+0.037 R / +0.043 R), but not resolved above the single agent with feedback
(+0.016 / +0.014, MDE 0.020 / 0.021). Under plain PC at 1500 rows it is 0.046
below that agent.

**5. Not registered: checks added after the results.**

- **GES reverses it.** On the one light-tunnel run scored under GES (1500 rows,
  local/Accelerate, all arms on one machine) coverage feedback is −0.081 R
  against the loop and −0.083 R against the rule; the blackboard with feedback
  is −0.129 R and −0.131 R. GES recovers more of the light tunnel than PC + exo
  does (rule 0.65 against 0.56), so this is not a weaker judge disagreeing. The
  other runs were scored under GES afterwards: see section 6.
- **Multiplicity.** All 13 contrasts with the rule that resolve under PC + exo,
  in either direction, stay below 0.05 after Holm over all 18.
- **The three light-tunnel runs together**: +0.020 / +0.025 over the rule and
  +0.025 / +0.024 over the loop, all resolved.

**6. GES on every feedback run** (registered,
`docs/superpowers/specs/2026-12-22-feedback-ges-rescore-prereg.md`;
local/Accelerate, `runs/feedback-ges-2026-12-22/`, $0). Coverage feedback at
1500 rows:

| run | k | − rule | − loop |
|---|---|---|---|
| `m7-effect-lt` | LT 30 | −0.067 R | −0.066 R |
| `m7-adaptive-lt` | LT 30 | −0.060 R | −0.066 R |
| `m7-blackboard-feedback-lt` | LT 30 | −0.083 R | −0.079 R |
| `m7-adaptive-wt` | WT 14 | +0.003 | +0.016 |
| `m7-adaptive-wt2` | WT 14 | +0.003 | +0.022 R |
| `m7-adaptive-wt` | WT 21 | −0.008 | +0.013 |
| `m7-adaptive-wt2` | WT 21 | −0.006 | +0.013 |

The loss is a pattern on the light tunnel and absent on the wind tunnel. Effect
feedback shows no loss under GES (+0.014 against the rule, unresolved).

**7. Feedback written by GES does not remove the loss** (registered,
`docs/superpowers/specs/2026-12-22-ges-feedback-prereg.md`;
`runs/m7-ges-feedback-lt.parquet`, 90 new cells, $1.31). At 1500 rows under GES
the arm told what GES still misses is −0.082 R against the loop and −0.019
[−0.063, +0.025] against the arm told what PC still misses. An effect the size
of the loss (0.062) is excluded, a gain up to 0.025 is not. Under PC + exo both
feedback arms beat the rule again (+0.021 R / +0.019 R and +0.010 / +0.023 R).

**8. The skipped strong lights carry the loss** (registered,
`docs/superpowers/specs/2026-12-22-strong-light-swap-prereg.md`;
local/Accelerate, `runs/strong-light-swap-2026-12-22/`, $0). Swapping the
strong red and blue experiments into the feedback lists that lack them: +0.128
under GES and −0.026 under PC + exo at 1500 rows. Strong against mild in the
same slots: +0.067 [+0.049, +0.085] and +0.003 [−0.001, +0.007]. Weakening them
in the loop's lists: −0.086 under GES and −0.001 under PC + exo. The mild swap
also helps under GES (+0.061), so strength is not the whole story.

**Reading.** The "no edge yet" message, whichever estimator writes it, moves
purchases away from the strong light experiments, because light variables look
connected after a few purchases. That helps PC + exo and hurts GES. The earlier
hypothesis, that the feedback fails under GES because PC computes it, is not
supported. Why the wind tunnel shows no such loss is untested; it has no light
sources, but the chambers differ in other ways too.

**Limits.** One model (DeepSeek). One light-tunnel budget. The three
light-tunnel runs share the same 30 rule lists, so their contrasts with the
rule are not independent. The agents saw summaries, never the measurements.

**Trap.** `estimator-probe-2026-09-25/arms-exo.parquet` and
`rescored-vps-ges-rows1500-subset.parquet` both carry `f1`-like columns that
hold the plain-PC value, not the score under the estimator in the file name.
Check a known mean before reading either.

---

## THE RULE'S SMALLER JCI-PC GAIN AT LT k=30 IS PARTLY ITS MILDER LIGHT-SOURCE INTERVENTIONS; A PRE-REGISTERED STRENGTH SWAP CLOSES A THIRD OF THE GAP (2026-11-21, local/Accelerate, `runs/rebuttal-jci-gain-diagnose.parquet`, `runs/rebuttal-jci-swap-*`, $0)

**Why.** AAMAS 2027 reviewer xQHG: in the paper's 5000-row table the rule
gains least from JCI-PC although it covers the most variables. The rebuttal's
first answer (JCI repairs one variable bought at two strengths, and the rule
has no such pair) was asserted without a test and does not survive one.

**The fact is a k=30 fact.** Gain = F1(JCI-PC, regime context) − F1(PC), 5000
rows. At k=30 the rule gains +0.045, resolved below every arm (loop −0.035
[0.016], team −0.048, varsplit −0.033, random −0.027). At k=45 it is not the
lowest (team +0.036 against the rule's +0.043, a tie).

**Ruled out** (`rebuttal_jci_gain_diagnose.py`, the 120 non-rule lists at
k=30, each candidate asked to predict the rule's +0.045):

| candidate | correlation with gain | predicts for the rule |
|---|---|---|
| distinct variables | −0.05 | — |
| repeated variables | +0.04 | — |
| ceiling (gain on PC F1) | −0.16 | +0.071 |
| between-experiment share of pooled variance (the paper's Section 3.2 quantity) | +0.11 | +0.080 |
| number of strong, or of non-mid, experiments | +0.14 / +0.19 | +0.073 / +0.062 |

**The Section 3.2 quantity is a between-budget account, not a within-budget
one** (`rebuttal_section32_check.py`). Within k=30 it barely varies across
lists (sd 0.039; 0.017 at k=45), which is why it cannot rank them. Across the
three budgets it tracks the gain: 0.34 at k=6 against 0.70 and 0.71 at k=30
and 45, with gains of about 0.015 against 0.06 to 0.08, and a pooled
correlation of +0.63 over all 449 lists. So the paper's use of it (more
experiments pooled, more distortion) stands. One qualification for the text:
the between-experiment term is not only "the problem". About 38% of its
off-diagonal mass falls on true edges and 62% on non-edges, and at k=30 and
45 a larger between share goes with HIGHER PC F1 (+0.44, +0.41). The term
carries the interventional signal as well as the distortion.

**What predicts it.** A per-experiment ridge fit (lambda 10) on the non-rule
lists predicts the rule's gain at +0.049 (lambda 1: +0.036) and rule − loop
at −0.031 against −0.035 measured. By group: `mid` on light sources −0.014,
`strong` on light sources −0.010, `strong` elsewhere −0.005. The rule buys
the light sources at `mid` where the loop buys them at `strong`. At k=45 the
same fit puts the difference elsewhere (`mid` on other variables, −0.026), so
this is not a general account.

**The swap, pre-registered**
(`docs/superpowers/specs/2026-11-21-jci-gain-strength-swap-prereg.md`, commit
`5745f04` before launch). In 29 of the rule's 30 k=30 lists, each `mid`
light-source experiment replaced in position by the `strong` one on the same
variable (2.3 swaps per list); coverage and budget unchanged. Paired by list,
95% t interval:

| strong − original | measured | predicted |
|---|---|---|
| P1 gain | **+0.011** [+0.006, +0.017] | +0.017 |
| P2 F1 under JCI-PC | **+0.014** [+0.006, +0.022] | +0.022 |
| P3 F1 under PC | +0.003 [−0.005, +0.011] | +0.005 |

**Supported** under the registered rule (P1 above zero), at about two thirds
of the predicted size. The originals reproduce the table (PC 0.354, JCI-PC
0.398). The swap closes 0.011 of the rule's 0.035 gap to the loop; the rest is
unexplained. Note what moved: PC F1 did not change, JCI-PC F1 rose. Strong
light-source interventions are not hurting pooled PC here; JCI-PC extracts
more from them.

**For the paper.** "Broader coverage distorts more" is not what the 5000-row
table shows, and the tradeoff should be worded as distortion against rows
pooled, not against coverage at a fixed budget.

## UNDER AN EQUAL-ROWS CAP THE TEAM VERDICTS HOLD AND THE WIND-TUNNEL RULE LOSES ITS 1500-ROW LEAD OVER RANDOM; A PRE-REGISTERED SWAP CONFIRMS WHY (2026-11-20/21, VPS/OpenBLAS, `runs/rebuttal-eqrows-*`, `runs/rebuttal-swap-*`, $0)

**Why.** AAMAS 2027 reviewer xQHG: the row cap samples the pooled rows
uniformly, so an experiment's weight is its row count (LT: 1000 each, the
observational reference 10,000; WT: 49 to 8000). Would an equal number of rows
per bought experiment change the comparisons?

**Test.** `rescore --row-sampling equal` (`inference.pool_equal_rows`:
water-filling, so n matches the uniform cap). The 1,440 cells behind Figure 2
and the team contrasts (six arms, six budgets), plain PC, 9 seeds, 300 and
1500 rows. Gate before launch: the new code's uniform path reproduces the
stored VPS scores on 216/216 (design, seed) pairs. Analysis:
`rebuttal_equal_rows_analysis.py`, the paper's own contrast and MDE code.

**Result.** 25 of 96 verdicts change (LT 11 of 48, WT 14 of 48), one a
resolved sign flip (`team_varsplit` − `llm_pc`, WT k=21, 1500 rows: +0.022 →
−0.030).

| contrast | uniform 300 / 1500 | equal 300 / 1500 |
|---|---|---|
| team − loop, LT k=30 | −0.040 / −0.040 | −0.044 / −0.038 |
| varsplit − team, LT k=30 | +0.034 / +0.047 | +0.043 / +0.045 |
| rule − random, LT k=30 | +0.065 / +0.099 | +0.078 / +0.132 |
| rule − random, WT k=21 | +0.056 / +0.059 | +0.046 / **+0.004** |

Multi-agent − loop resolves above zero in 1 of 24 contrasts under equal rows
(+0.021, LT k=45, 1500 rows); arm − rule in 2 of 60 (4 under uniform). The
agent arms' lead over the rule at LT k=6, 300 rows, becomes a tie. At WT k=21,
1500 rows, all five arm − rule gaps become ties. Equal rows also raises WT
k=21 F1 at 300 rows by 0.07 to 0.09 for every arm.

**Why the WT rule loses its lead at 1500 rows**
(`rebuttal_equal_rows_diagnose.py`). Under the uniform cap a WT k=21 pool is
effectively 4 to 5 entries (top entry about 40% of rows). `load_in`,
`load_out` and `hatch` carry 22 of 42 true edges and are the only variables
with several menu entries; the rule buys one entry per variable and so mostly
skips their repeats, including `validate_hatch_mic` (4000 rows) and
`validate_load_out_pressure_intake` (3000). Per-entry OLS on the 230 non-rule
lists, times the rule − random buy-rate difference, splits the 1500-row gap:
the two big repeats +0.017 under uniform and −0.027 under equal; one-edge OSR
settings +0.017 and +0.001; predicted total +0.044 and −0.022 against measured
+0.059 and +0.004. F1 per distinct variable among non-rule lists: +0.011
uniform, −0.015 equal.

**The swap, pre-registered**
(`docs/superpowers/specs/2026-11-21-equal-rows-swap-prereg.md`, commit
`f53002a` before launch). The two big repeats swapped into the rule's k=21
lists in place of seeded one-edge OSR entries (`big`), with a small repeat on
the same hubs as size control (`small`). Paired by list, 95% t interval,
primary sample the 27 lists lacking both entries, 1500 rows:

| contrast | uniform (predicted) | equal (predicted) |
|---|---|---|
| P1 big − original | **−0.089** [−0.100, −0.077] (−0.046) | **+0.028** [+0.015, +0.040] (+0.056) |
| P2 big − small | **−0.075** [−0.087, −0.063] (−0.045) | +0.009 [−0.003, +0.020] (+0.045) |
| P3 small − original | −0.014 [−0.027, −0.001] (0.00) | +0.019 [+0.006, +0.032] (+0.01) |

**Confirmed and size confirmed** under the registered rule: P1 lies below zero
under uniform and above zero under equal rows; P2 lies below zero under
uniform. The signs were right and the sizes were not: the uniform harm is
about twice the regression's figure and the equal-rows gain about half. Under
equal rows big and small are indistinguishable (P2 contains zero), which is
what removing the row-count weighting should do. Secondary sample (47 lists):
same signs, P1 −0.077 and +0.014. At 300 rows: big − original −0.068 under
uniform (predicted −0.039) and −0.008 [−0.017, −0.000] under equal (predicted
+0.002).

**For the paper.** The team and multi-agent conclusions do not depend on the
sampling scheme. "The rule beats random on the wind tunnel across checks"
holds at 300 rows and, at 1500 rows, only under the uniform cap, where part of
the rule's lead is that it skips two entries that swamp the pool. Report both
samplings.

## WITH EVERY CALL AT `low`, THE TEAM STILL LOSES WHERE IT GIVES UP COVERAGE AND VARSPLIT STILL REPAIRS IT; "NO MULTI-AGENT ARM RESOLVES ABOVE THE LOOP" FAILS IN 4 OF 28 CONTRASTS, NONE OF WHICH SURVIVES MULTIPLICITY, AND THE ONE REPLICATED DOES NOT HOLD (2026-09-29/30, VPS/OpenBLAS, `runs-vps/lownego/`, $20.97, PRE-REGISTERED in `docs/superpowers/specs/2026-09-29-low-negotiation-prereg.md` (`e5ae71b`, amended `d143f59`, `e5a83eb`) and `2026-09-30-glm-varsplit-replication-prereg.md` (`1caf756`, amended `bc035b0`, corrected `9a69a8d`); verdicts **P1 holds, P2 holds, P3 falsified, P4 below random**)

**What prompted it.** A co-author found that every multi-agent cell in the
corpus records `reasoning_effort = "high,low"`: selection at `low` like the
loop, but the negotiate / revise / reconcile calls at `high` (pinned in
`ac386f1`, 2026-08-23, as a drift fix, never checked against the loop, never
disclosed). No team cell had ever run with coordination at `low`. This run
re-measures every topology contrast in Figure 2 with every call at `low`
(`--coordination-effort low`, commit `e5ae71b`).

**Design.** DeepSeek `flash-0731`, `llm_pc`, `team` and `team_varsplit`
interleaved, LT k = 6 / 30 / 45 (n=30) and WT k = 7 / 14 / 21 (n=50): 720
cells, 2026-09-29 10:06 to 2026-09-30 07:51, $19.33. GLM `glm-5.3-flash` at LT
k=30, the same three arms, n=50: 150 cells, $0.27 (Amendment 2). Every cell
`ok`, every cell `reasoning_effort = "low"`, 0 retries. Re-scored on the VPS
at 9 PC seeds and both caps; contrasts over distinct designs (every arm 30 or
50 designs except the LT k=6 loop, 29), 95% Welch CI, unequal-n MDE
(`evaluation/chamber_pipeline/lownego_analysis.py`, `7838374`).

**Primary and registered contrasts (DeepSeek unless marked):**

| setting | team - loop 300 / 1500 | varsplit - team 300 / 1500 | varsplit - loop 300 / 1500 |
|---|---|---|---|
| LT 6 | +0.006 / **+0.023** [+0.002, +0.043] | +0.001 / -0.012 | +0.007 / +0.011 |
| **LT 30 (P1, P2)** | **-0.040** [-0.051, -0.028] / **-0.040** [-0.054, -0.027] | **+0.034** [+0.022, +0.046] / **+0.047** [+0.034, +0.061] | -0.005 / +0.007 |
| LT 45 | -0.008 / -0.008 | **+0.012** [+0.004, +0.021] / +0.006 | +0.004 / -0.002 |
| WT 7 | **+0.017** [+0.001, +0.034] / +0.014 | -0.014 / -0.017 | +0.003 / -0.003 |
| WT 14 | **-0.028** [-0.044, -0.012] / **-0.018** [-0.031, -0.005] | +0.017 / **+0.015** [+0.000, +0.029] | -0.011 / -0.003 |
| WT 21 | **-0.019** [-0.036, -0.002] / +0.002 | **+0.024** [+0.007, +0.041] / **+0.021** [+0.005, +0.036] | +0.005 / **+0.022** [+0.008, +0.037] |
| GLM LT 30 | -0.010 / **-0.027** [-0.042, -0.013] | **+0.021** [+0.010, +0.031] / **+0.031** [+0.017, +0.045] | **+0.011** [+0.001, +0.021] / +0.003 |

Bold = the interval excludes zero; only those intervals are shown. P1:
p = 1e-8 / 3e-7; P2: p = 7e-7 / 3e-9.

- **P1 holds.** The team loses to the loop at LT k=30 with every call at
  `low`, by -0.040 at both caps (the corpus with `high` negotiation: -0.051).
- **P2 holds.** Varsplit repairs it at LT k=30, both caps, both vendors.
- **P3 is falsified.** Of the 28 multi-agent - loop intervals (DeepSeek 6
  budgets x 2 arms x 2 caps, GLM 1 x 2 x 2), four exclude zero on the
  positive side: DeepSeek LT 6 team @1500 (+0.023, p=0.035), WT 7 team @300
  (+0.017, p=0.043), WT 21 varsplit @1500 (+0.022, p=0.0021) and GLM LT 30
  varsplit @300 (+0.011, p=0.036). **None survives Bonferroni over the 28**
  (0.05/28 = 0.0018; WT 21 misses by 0.0003). Four positive exclusions
  against about 0.7 expected under a zero effect (Poisson P(>=4) = 0.006
  assuming independence, which overstates the evidence: the intervals share
  arms and caps) suggest small real edges at some settings without
  identifying which. Median power across the 28 is 28% to detect 0.01 and
  78% to detect 0.02, so such edges resolve in some runs and not others.
- **P4: at WT k=7 the loop is below random** at 300 rows (-0.020 [-0.035,
  -0.005]; team - random -0.003, varsplit - random -0.016), against the
  corpus's random designs on the same backend. The team's WT 7 win is a win
  over a loop below random, not a team advantage. At 1500 rows the loop ties
  random (+0.001). At LT k=6, 1500 rows, the loop also ties random (+0.011
  [-0.014, +0.036]) while the team sits above it (+0.033 [+0.010, +0.057]).
- **Predictions** (registered, 300 rows): team - loop below 0 at LT 30 (yes),
  LT 45 (**no**: tie, -0.008) and WT 21 (yes); ties at LT 6 (yes), WT 7
  (**no**: team above) and WT 14 (**no**: team loses); P3 holds everywhere
  (**no**).

**Coverage accounts for the robust contrasts.** Distinct variables at LT
k=30: loop 28.0, team 23.7, varsplit 27.9. Against the random-list curve
(`runs-vps/cc/probe-cc-lists-rescored`), coverage alone predicts team - loop
-0.033 / -0.045 (measured -0.040 / -0.040) and varsplit - team +0.030 /
+0.045 (measured +0.034 / +0.047). GLM: predicted -0.015 / -0.023 (measured
-0.010 / -0.027) and +0.020 / +0.030 (measured +0.021 / +0.031). At WT k=21
varsplit covers 17.7 variables against the loop's 16.6, and the WT curve
predicts +0.011 / +0.014 for varsplit - loop (measured +0.005 / +0.022). At LT 6 and WT 7
every arm covers 5.9-6.8 variables; the differences there are selection, not
coverage.

**Against the coverage rule** (corpus rule designs, same backend): no arm is
above the rule at LT 30, LT 45 or any WT budget, at either cap; gaps -0.001
to -0.061 (GLM LT 30: -0.020 to -0.083). At LT k=6 every arm is above it at
300 rows (+0.031 to +0.038) and the team and varsplit at 1500, where the rule
has no coverage advantage (all arms cover about 6 variables) — the k=6
caveat already in the results text.

**GLM replication** (seeds 100-199, n=100 per arm, 2026-09-30, $0.77, 200/200
ok). Primary, varsplit - loop at 300 rows: **-0.005 [-0.012, +0.003]**,
p=0.21, MDE 0.010 → **not replicated** (predicted; the point estimate is just
below the predicted 0 to +0.011). Pooled over both days (150 per arm, two days
stated): +0.001 [-0.005, +0.007]. Coverage: varsplit 24.9 variables, loop
25.2; coverage alone predicts -0.003. 1500 rows: -0.008 [-0.018, +0.003], p=0.15
(pooled over both days -0.004 [-0.013, +0.004]): a tie at both caps.
**Regime change, disclosed before launch:** GMICloud's GLM negotiation calls
reasoned 4-6x longer than the day before at the same pinned `low` (median
propose 7.9k vs 1.3k tokens, revise 6.9k vs 2.0k; selection 10.5k vs 10.6k),
so the verdict is on varsplit under that regime. The GLM LT 30 exception is
therefore one unreplicated interval.

**GLM WT k=14** (Amendment 3, registered `ffa20da` before any cell; seeds
0-49, n=50 per arm, 2026-10-03, $0.065, 100/100 ok, all 50 team cells
certified, every call `low`; VPS re-score, 9 PC seeds). P1-GLM-WT, team -
loop: **-0.000 [-0.016, +0.016]** at 300 rows (MDE 0.023), **-0.008
[-0.022, +0.006]** at 1500 (MDE 0.019): a tie at both caps, as predicted
from the corpus at `high` negotiation (+0.006 / +0.003). DeepSeek at the same
budget: -0.028 / -0.018. Tokens: loop median 304 output tokens per cell (12
Sep: 266), team negotiation median 1,487 (12 Sep, at `high`: 1,922); the
2-cell probe's 17k-token loop cell is in the tail (max 18,423), not a regime
change. This replaces the paper's high-effort GLM WT k=14 row; the
multi-agent - loop count becomes 4 of 30 intervals above zero, none
surviving Bonferroni over 30 (smallest corrected p 0.064). Files
`runs-vps/lownego/lownego-glm-wt*`. A queued re-score lost ~50 min:
`tmux has-session -t glmwt` matched the waiter's own session `glmwtrs`
(prefix match); use `-t =NAME`.

**Descriptive.** Uncertified multi-agent cells: 2 of 480 DeepSeek (LT 30 team
seed 3, WT 14 team seed 47), 0 of 150 GLM (100 at LT 30, 50 at WT 14), 0 of 100 in the replication (the
corpus with `high` negotiation: 7 of 40 LT 30 team cells). Selection fallbacks
at LT k=30 are 5 / 16 / 10 per 30 cells (loop / team / varsplit; the corpus
5 and 3 per 30 for team and varsplit), 14 / 18 / 20 at LT 45, 1-12 per 50 on
WT. Negotiation tokens at `low` are a quarter to a half of those at `high` (team
median, LT 6: 14k vs 31k; WT 7: 7.9k vs 32.9k).

**Cross-day, description only.** Against the corpus at `high` negotiation,
every team and varsplit arm moves by at most 0.015 F1 and 0.8 distinct
variables, the same size as the loop's own drift with unchanged settings (up
to 0.016 F1, 0.5 variables; today's loop reasoned longer, 144k output tokens
at LT 30 vs about 102k). At WT k=7 the corpus already had a positive
multi-agent exception (varsplit - loop +0.018 [+0.002, +0.034] at 300 rows);
at LT k=45 the corpus's resolved team loss (-0.016) is a tie here. The
same-day test of negotiation effort is below.

**Same-day negotiation effort test** (`2026-09-30-negotiation-effort-prereg.md`,
`de03e31`; team at LT k=30, coordination `high` vs `low`, n=50 each, margin
±0.02; 2026-09-30 09:45-17:52, $5.05, 100/100 ok, 50 distinct designs per
setting): **inert at both caps**, as predicted. `team@high - team@low`
**-0.006 [-0.015, +0.004]** at 300 rows (p=0.23) and **-0.003 [-0.014,
+0.008]** at 1500 (`runs-vps/lownego/negoeffort-analysis.txt`). Distinct
variables 23.44 vs 23.40 (+0.04 [-0.50, +0.58]). Manipulation check passed:
negotiation + reconcile tokens median 66k vs 35k (Mann-Whitney p = 2e-16);
selection 142k vs 138k.

*Why deliberation does nothing here* (post hoc, from the recorded diagnostics
and the prompt): the negotiation is asked to avoid duplicate EXPERIMENTS
("Any experiment you both named is wasted duplication"), and it does so
completely at both efforts (0 duplicate experiments; contested claims 3.7 vs
3.6). But LT has several experiments per variable, and both scouts still buy
the same VARIABLE at another strength 6.6 times per cell at both efforts,
which is the team's whole coverage deficit. More reasoning answers the
question it is asked, already solved at `low`; it cannot answer the one it is
not. Varsplit, which partitions by variable in code, is the variable-level
version and ties the loop. Untested: a negotiation prompt that names variable
duplication (its ceiling is varsplit).

*Certification, noticed after launch, not registered:* 11 of 50 `high` cells
are uncertified against 1 of 50 `low` (Fisher p = 0.004); negotiation
failures 8 vs 1. In every uncertified cell, and in no certified one, the
aggregator's reconcile call overran its grant of 1.5 x 11,427 = 17,140 tokens
(uncertified median 19,374, max 25,324; certified `high` max 17,115; `low`
certified max 11,773). The scouts are not involved. It is a provisioning miss
the certificate caught: at `high` the reconcile call reasons about twice as
long (median 11.8k vs 6.2k among certified cells) with a heavier tail. The
calibration's effort level was not checked.

**What this changes.**

- **The paper's first claims stand under matched effort**: the team loses
  where it gives up coverage, varsplit repairs it, no arm beats the rule
  wherever coverage is at stake, and coverage predicts the size of the
  robust gaps.
- **"No multi-agent arm resolves above the loop at any budget" must go**; the
  abstract's "no multi-agent arm beats the loop robustly" survives, because
  no exception survives multiplicity and the one replicated did not hold.
  Outside the coverage-driven settings, topology differences are within
  about ±0.02 and not stably resolved at n=30-50.
- **Figure 2's team and varsplit points and every table row using them move
  to this run** (pre-committed); the corpus's high-negotiation cells become a
  robustness check labelled with their effort.

**Files.** `runs-vps/lownego/lownego-{lt,wt,glm-lt,glm-rep}*` (re-scores
`-rescored-rows{300,1500}*`), probes `lownego-probe-{lt,wt}`,
`lownego-glm-probe`, `lownego-glm-rep-probe{,2}`; output
`runs-vps/lownego/lownego-ds-analysis.txt`. Code `lownego_analysis.py`,
`--coordination-effort` (`e5ae71b`), `--seed-start` (`797c6b0`).

---

## IN THE WIND TUNNEL, COVERAGE EXPLAINS ABOUT TWO THIRDS OF THE ARMS' GAP TO THE RULE AT 300 ROWS AND ABOUT 85% AT 1500; THE ARMS SIT SLIGHTLY ABOVE RANDOM LISTS OF EQUAL COVERAGE (2026-09-29, VPS/OpenBLAS, `runs-vps/cc/probe-wtcc-*`, $0, PRE-REGISTERED in `docs/superpowers/specs/2026-09-29-wt-coverage-curve-prereg.md`, commit `6a37079`; verdict **B at both caps**, predicted B at 300 and A at 1500)

**What prompted it.** The light-tunnel probe below is post hoc. This is its
out-of-sample test in the other chamber, registered before any WT list was
scored. WT has 28 menu entries over 21 variables; 18 variables have one entry
each and only `hatch` (3), `load_in` (3) and `load_out` (4) have more, so there
is little room to overlap. k=21 (0.75 x 28, which happens to equal the variable
count) is the only WT budget where arms fall measurably short of the rule
(3.7-4.8 variables).

**The probe.** 240 LLM-free lists at WT k=21 covering exactly m = 14..21
variables, 30 per level, re-scored on the VPS (the corpus backend) at 9 PC
seeds, both caps. The prediction for an arm is the mean over its lists of the
interpolated curve at each list's coverage, minus the rule. It never sees an
arm's F1. Arms are the five DeepSeek arms at WT k=21 in the corpus, clustered
by distinct design. The informativeness check passed: curve(21) - curve(16) =
+0.048 [+0.032, +0.064] at 300 rows and +0.053 [+0.036, +0.069] at 1500.

**The coverage curve** (random lists, WT k=21, mean F1):

| variables | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | rule |
|---|---|---|---|---|---|---|---|---|---|
| 300 rows | 0.209 | 0.231 | 0.236 | 0.241 | 0.254 | 0.263 | 0.270 | 0.284 | 0.289 |
| 1500 rows | 0.183 | 0.186 | 0.190 | 0.198 | 0.210 | 0.237 | 0.233 | 0.242 | 0.249 |

**Arms: predicted gap to the rule (coverage alone), measured gap, residual**
(95% bootstrap CI of the residual):

| arm | designs | variables | 300: pred / meas | residual | 1500: pred / meas | residual |
|---|---|---|---|---|---|---|
| loop | 100 | 17.1 | -0.046 / -0.026 | +0.019 [+0.007, +0.032] | -0.048 / -0.038 | +0.010 [-0.001, +0.021] |
| single call | 30 | 16.5 | -0.051 / -0.038 | +0.013 [-0.003, +0.030] | -0.048 / -0.041 | +0.007 [-0.004, +0.018] |
| team | 132 | 16.2 | -0.053 / -0.042 | +0.010 [-0.000, +0.021] | -0.056 / -0.056 | +0.000 [-0.008, +0.009] |
| varsplit | 124 | 17.3 | -0.043 / -0.029 | +0.014 [+0.003, +0.026] | -0.046 / -0.038 | +0.008 [-0.002, +0.018] |
| blackboard | 50 | 16.3 | -0.052 / -0.027 | +0.025 [+0.011, +0.038] | -0.056 / -0.041 | +0.015 [+0.002, +0.027] |

**Primary: mean residual over the five arms.** 300 rows **+0.016 [+0.008,
+0.025]**, verdict B (predicted B). 1500 rows **+0.008 [+0.001, +0.015]**,
verdict B (predicted A; the upper bound misses the registered ±0.015
equivalence margin by 0.0001, and the lower bound clears zero by 0.001).
Coverage alone accounts for about 66% of the mean gap at 300 rows and 84% at
1500; the team's residual at 1500 rows is 0.000.

**What this changes.**

- **The light-tunnel pattern replicates out of sample in the other chamber**:
  coverage is the first-order term, a positive entry-choice residual sits on
  top of it, and the residual shrinks with more rows. The WT residual is the
  same size as the LT one (+0.01 to +0.03 at 300 rows).
- **Every arm is below the rule, and every arm sits at or above random lists
  of equal coverage** (point estimates; three of five intervals exclude zero at
  300 rows, one at 1500). The LLM buys slightly better entries than chance but
  loses more by covering fewer variables.
- The 1500-row verdict is B by 0.001 on the lower bound; state it as "close
  to exact at 1500 rows", not as exact.

**Caveats.** The arm gaps were seen before registration (the curve was not).
The team and varsplit points are high-effort negotiation cells; the all-low
re-run (`2026-09-29-low-negotiation-prereg.md`) will replace them. DeepSeek
only.

**Files.** Lists `runs/probe-wtcc-lists.parquet`; VPS re-scores
`runs-vps/cc/probe-wtcc-lists-rescored-rows{300,1500}*`; output
`runs/probe-wtcc-analysis.txt`. Code
`evaluation/chamber_pipeline/wt_coverage_curve_probe.py` (analysis frozen at
`6a37079`).

---

## THE COVERAGE LAW'S SIZE MISS WAS MOSTLY CALIBRATION; AT 300 ROWS AN ARM-SPECIFIC ENTRY-CHOICE TERM REMAINS, AT 1500 ROWS THE LAW IS EXACT (2026-09-28, local/Accelerate, `runs/probe-cc-*`, $0, PRE-REGISTERED in `docs/superpowers/specs/2026-09-28-coverage-curve-prereg.md`, commit `d7151dc`; verdict **B at the primary setting, narrowly**)

**What prompted it.** A co-author's review of the paper's coverage-law check
(Table 3 / Fig. 3) at the main setting (DeepSeek, PC at 300 rows). Two things
held up and one did not:

- **Direction holds.** Every resolved arm contrast has the predicted sign.
  Fitting measured on predicted gaps across rows (bootstrap over purchase
  lists, one draw shared by all contrasts using an arm and by both caps), the
  slope is **1.70 [1.34, 2.03]** on the 10 DeepSeek 300-row rows and **1.18
  [0.63, 1.73]** without LT k=30 — so it is not one point. Rows with Δv ≈ 0
  (LT 6, WT 7, WT 14) are consistency checks, not tests.
- **Size does not, at 300 rows**: DeepSeek's light-tunnel gaps are ~2x the
  prediction (slope 1.97 [1.56, 2.41]); at 1500 rows 0.81 [0.68, 0.94]; GLM at
  300 rows 0.63, wide.
- The co-author's table averaged DeepSeek and GLM at LT 30. Their coverage gaps
  differ (−4.8 vs −2.8 variables), so the average mixes two predictions and
  hid a real miss: DeepSeek team − loop −0.051 against −0.022 predicted, Welch
  interval [−0.063, −0.038]. Per-row Welch and per-row bootstrap intervals
  agree to 0.001; the bootstrap is needed only for the pooled slope.

**Ruled out before the probe ($0):**

1. **A team penalty beyond coverage.** F1 ~ coverage + arm within each
   setting's own lists: every arm effect includes zero once coverage is held
   (DeepSeek LT 30 team vs loop −0.012 ± 0.017). The gaps are coverage gaps.
2. **Out-degree and strength weighting of coverage.** Replacing "distinct
   variables" by "true out-edges reachable" makes the DeepSeek 300-row fit
   worse (slope 3.8); counting only mid/strong interventions changes nothing.
   The team does not drop high-degree variables — its edge coverage falls in
   proportion to its variable count.
3. **The old calibration was unrepresentative.** The paper's rate is one
   straight line through LLM-free lists at ~11, 15, ~21 and 30 variables —
   none at 26–29, where the arms operate — and the two low-coverage rule lists
   score ABOVE random lists of similar coverage (0.344 at 11 variables vs
   ~0.30 for random lists at 13–16), which flattens the line.

**The probe.** 720 LLM-free lists covering EXACTLY m variables (random
variables, random entries; reference always included and counted): LT k=30 at
m = 13..30 and k=45 at m = 25..30, 30 per level. Scored on this Mac beside the
DeepSeek LLM lists re-scored locally and GLM (already Accelerate), 9 PC seeds,
both caps. The law's prediction = mean over each arm's lists of curve(coverage)
— it never sees an arm's F1.

**The coverage curve** (random lists, LT k=30, mean F1):

| variables | 13 | 15 | 17 | 19 | 21 | 23 | 25 | 27 | 28 | 29 | 30 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 300 rows | 0.308 | 0.295 | 0.306 | 0.324 | 0.357 | 0.358 | 0.373 | 0.388 | 0.405 | 0.402 | 0.414 |
| 1500 rows | 0.253 | 0.258 | 0.292 | 0.318 | 0.363 | 0.371 | 0.387 | 0.416 | 0.432 | 0.438 | 0.441 |

Flat at the bottom at 300 rows, steady through the middle, **diminishing
returns near full coverage** (28–30) at both caps. Local rate over 22–28
variables ≈ 0.0065 at 300 rows (paper: 0.0045) and ≈ 0.011 at 1500 (paper:
0.0131).

**The law, old vs calibrated** (pooled slope, bootstrap 95%; 1 = size right):

| | old rate | calibrated curve | pre-registered verdict |
|---|---|---|---|
| DeepSeek, 300 rows (primary) | 2.02 [1.66, 2.38] | **1.38 [1.04, 1.83]** | **B** (CI above 1, lower bound 1.04) |
| GLM, 300 rows | 0.67 [−0.16, 1.44] | 0.45 [−0.11, 1.10] | A (contains 1, wide) |
| DeepSeek, 1500 rows | 0.79 [0.66, 0.93] | **1.01 [0.81, 1.23]** | A |
| GLM, 1500 rows | 0.92 [0.61, 1.23] | **1.06 [0.68, 1.52]** | A |

(The analysis output's "line" column refits a straight line on the NEW lists —
DeepSeek 300 rows 1.24 [1.00, 1.49] — which shows the new calibration data,
not the curve's shape, does most of the work. The old-rate column above uses
the paper's constants on the same locally scored contrasts.)

**What is left at 300 rows is arm-specific entry choice.** LLM lists sit above
the curve at their own coverage — DeepSeek LT 30 **+0.022 [+0.017, +0.026]**,
GLM LT 30 **+0.029 [+0.024, +0.035]**, DeepSeek LT 45 +0.010 [+0.003, +0.017]
— and at 1500 rows they do not (−0.004, +0.007, −0.015). The term differs by
arm, and which arm gains more depends on the vendor:

| 300 rows, above the curve | loop | team | varsplit |
|---|---|---|---|
| DeepSeek LT 30 | **+0.031** | +0.011 | +0.019 |
| DeepSeek LT 45 | +0.014 | +0.010 | +0.012 |
| GLM LT 30 | +0.018 | **+0.029** | +0.020 |

DeepSeek's loop out-chooses its team by 0.020 (± ~0.011), which is exactly the
residual team − loop miss (−0.051 measured vs −0.031 from coverage); GLM's
team out-chooses its loop (borderline), which is why GLM's gaps come in BELOW
the curve (0.45). Random lists choose variables uniformly, so the term is
about WHICH ENTRIES are bought (strengths, which variables get the extra
slots), not which variables — untested. For scale, the coverage rule's own
preference for mid/strong entries is worth about 0.01 over plain maximum
coverage at 30 variables (0.424 vs 0.412; random lists at 30: 0.414).

**The calibrated law.**
ΔF1(A−B) ≈ [mean g(v) over A's lists − mean g(v) over B's lists] + (b_A − b_B),
with g the coverage curve of chance-chosen lists at the same budget and cap,
and b the arm's entry-choice term: ≈ 0 for every arm at 1500 rows, 0.01–0.03
and arm × vendor specific at 300 rows. Linear shorthand over the arms' range:
r_local × Δv + (b_A − b_B).

**What this changes.**

- **The law is right about the mechanism and, calibrated where the arms
  operate, right about the size once PC has enough rows** (1.01 and 1.06 at
  1500 rows). "Coverage explains most of the gap" should be restated per cap:
  direction everywhere; size at 1500 rows; at 300 rows a second-order
  entry-choice term of up to 0.02 enters and can push either way.
- **The earlier "LLM lists earn ~2x per variable" reading was a calibration
  artefact**, and so was the apparent 1500-row LLM bonus under a straight
  line (+0.014 / +0.032, gone against the curve). The real LLM effect is a
  level shift at 300 rows only.
- **The headline is untouched and gets a reason**: the rule wins or ties
  because coverage is the first-order lever; entry-choice bonuses are small,
  cap-dependent and inconsistent across arms, too small to buy back lost
  coverage.
- **"Above the LLM-free curve" means above chance-chosen lists of equal
  coverage — never above the rule**, which always covers all 30 variables.

**Caveats.** Verdict B is narrow (lower bound 1.04) and GLM points the other
way. Light tunnel only: the WT law is unchanged and has no curve. Everything
is scored on Accelerate — internally consistent, absolute F1 not the paper's
VPS values. The probe was registered after the co-author review, not planned
in advance; say so in the paper.

**Files.** Lists `runs/probe-cc-lists.parquet`; re-scores
`runs/probe-cc-lists-rescored-rows{300,1500}*`,
`runs/probe-cc-ds-rescored-rows{300,1500}*` (sources `runs/probe-cc-src/`),
old calibration lists `runs/probe-cc-oldcal-rescored-rows{300,1500}*`; output
`runs/probe-cc-analysis.txt`. Code
`evaluation/chamber_pipeline/coverage_curve_probe.py` (analysis unchanged
since `d7151dc`), figure `evaluation/chamber_pipeline/coverage_curve_figure.py`.

---

## THE HEADROOM IS IN THE ESTIMATOR, AND HOW MUCH OF THE GRAPH IS VISIBLE WITHOUT BUYING DECIDES WHETHER A BETTER ESTIMATOR WIDENS THE ARM GAPS (2026-09-25/26, local/Accelerate, `runs/estimator-probe-2026-09-25/`, $0 except item 9's ~$1 of LLM calls; FOLLOW-UP, NOT PRE-REGISTERED — chosen after the main results; items 4–5 CONFIRMED on the VPS/OpenBLAS 2026-09-26, the rest Accelerate only)

Prompted by a review of Figure 2's dashed "oracle" line, which turned out to
be the static ranking (`rank_at_k`) − rule from the Accelerate 300-row probe,
hard-coded into `make_figures.py` and plotted against OpenBLAS arms — the
weakest of the three ground-truth policies (−0.012 at WT k=7 where the
greedy set is +0.117), cross-backend, and a 300-row-only quantity (the
1500-row re-derivation has LT k=30 within noise of the rule). Every number
below is from ONE machine (this Mac), 9 PC seeds 0–8, design-clustered,
unequal-n MDE. The rule's plain-PC F1 here matches the VPS corpus within
0.006 at all six budgets, and the plain-PC arm contrasts reproduce Figure 2
(e.g. loop +0.037 R at LT k=6).

**1. A wiring oracle adds nothing over the rule under PC.** Buying the
variables with the most true out-edges first (same strength filter and
tie-breaking as the rule, only the variable order differs) is −0.123 R /
−0.136 R at LT k=6 and ties everywhere else (|Δ| ≤ 0.011). Two reasons:
LT's 11 light sources and polarisers (39 of 57 edges) are randomised in
EVERY experiment, so buying them unlocks nothing and a strong shift hurts
(directed TP 0.7 vs 9.7); on WT, PC recovers 2 of `load_out`'s 8 edges —
sensors with up to three hub parents are hard at 300 rows, so edges touched
≠ edges detectable. The corrected LT order (the 18 apparatus settings
first) is +0.040 R / +0.047 R at k=6, ties at k=30 at both caps, +0.024 R at
k=45 at 300 only. Both graphs are bipartite (no node both receives and sends).

**2. The regression estimator is WITHDRAWN.** Per sensor, OLS on every
varying manipulable variable, Holm 0.05, edges manipulable→sensor only. It
scored 0.61–0.83 on LT and 0.40–0.52 on WT (≈2× PC), but: it assumes no
sensor→sensor edges (knowledge of the graph's shape, not the design); it
FAILS the null test (sensors permuted: ≥1 false edge in 11/30 designs at LT
k=30 and 9/50 at WT k=21, where Holm allows 5%) because a variable varied in
one experiment is an indicator of that experiment and absorbs its batch
shift; and its precision FALLS with rows (LT k=30: 0.97 / 0.88 / 0.55 at
300 / 1500 / all rows). Do not cite it.

**3. What knowledge buys the gain (rule purchase lists).** PC's own
`background_knowledge`, manipulable variables read from the menu (29 LT,
21 WT), never from the graph:

| F1, rule lists | LT 6 | LT 30 | LT 45 | WT 7 | WT 14 | WT 21 |
|---|---|---|---|---|---|---|
| PC, 300 | 0.170 | 0.427 | 0.421 | 0.193 | 0.241 | 0.289 |
| PC + no edge into a manipulable variable, 300 | 0.260 | 0.501 | 0.494 | 0.282 | 0.372 | 0.433 |
| … + no sensor→sensor (graph shape), 300 | 0.334 | 0.588 | 0.582 | 0.316 | 0.396 | 0.470 |
| PC, 1500 | 0.172 | 0.444 | 0.445 | 0.185 | 0.205 | 0.249 |
| PC + no edge into a manipulable variable, 1500 | 0.322 | 0.560 | 0.574 | 0.316 | 0.395 | 0.494 |
| … + no sensor→sensor, 1500 | 0.416 | 0.679 | 0.692 | 0.353 | 0.410 | 0.495 |

The fair row is the second: exogeneity of what the experimenter sets (JCI's
assumption, applied to the manipulable variables rather than to regime
indicators). It gains **+0.07 to +0.15 on LT and +0.09 to +0.25 on WT**, and
the gain GROWS with rows, unlike the regression's.

Ten LT edges are invisible to any mean/correlation estimator: |r| ≤ 0.04
with every row (`l_*`→ir/vis, `osr_c`→current, `osr_angle_1`→angle_1). The
"ideal ceiling" (every edge whose source varied, nothing false) therefore
overstates what is reachable; do not quote it as a ceiling.

**4. Every Figure-2 arm under the fair estimator** (1,662 distinct purchase
lists, 560 LT + 1,102 WT, arm − rule, R = resolved):

| | plain PC | PC + manipulable exogeneity |
|---|---|---|
| any arm resolved ABOVE the rule (12 cells) | loop, LT k=6 @300 (+0.037) | **none** |
| LT loop k=6 @300 | +0.037 R | −0.003 |
| LT team k=30 @300 / @1500 | −0.048 R / −0.075 R | −0.050 R / −0.036 R |
| LT loop k=30 @1500 | −0.032 R | +0.006 |
| WT loop k=21 @300 / @1500 | −0.026 R / −0.038 R | −0.053 R / −0.088 R |
| WT team k=21 @300 / @1500 | −0.042 R / −0.056 R | −0.064 R / −0.104 R |

No team or varsplit team resolves above the loop under either estimator;
`team` − loop stays resolved below at LT k=30 (−0.049 / −0.043) and WT k=14.
The loop's one win dissolves — consistent with (not shown to be) the
observational baseline it bought at k=6 supplying what the exogeneity
constraint now supplies to every arm; untested.

*VPS confirmation (2026-09-26, `vps-exo-pass.jsonl`, 6,648 scores = 1,662
lists × 2 caps × {plain, exo}, 9 seeds, `scipy-openblas`, 0 errors).* The
VPS scores equal this Mac's to 1e-15 on 6,647 of 6,648; the one exception
(a WT list, plain PC, 300 rows) differs by 0.024 and moves no contrast.
Every number in this table and in item 5's mean-gain column holds on
OpenBLAS unchanged. Checked in all 12 cells on the VPS scores: no arm
resolves above the rule and no team or varsplit team above the loop under
PC + exogeneity. The rule's gain from the constraint is +0.073 to +0.245.
In the paper as PR #3 of the paper repo (a Results paragraph, supplement
S2 with Table 9, one future-work sentence); Table 9 is written by
`make_exo_table.py`, which asserts both verdicts.

**5. The moderator: how much of the graph is visible without buying.** LT:
39 of 57 edges come from sources randomised in every experiment, so only 18
(32%) depend on the purchase; WT: all 42 (100%). Prediction: where most
edges are free, a better estimator lifts every arm equally; where every edge
is bought, it raises the value of each variable bought. Within-budget slope
of the estimator's gain on distinct variables:

| | mean gain | gain per extra distinct variable |
|---|---|---|
| LT @300 | +0.075 | +0.0006 (se 0.0005) |
| LT @1500 | +0.139 | −0.0021 (se 0.0007) |
| WT @300 | +0.117 | **+0.0061** (se 0.0008) |
| WT @1500 | +0.182 | **+0.0082** (se 0.0010) |

On the VPS scores, with a per-list OLS and a fixed effect per budget (the
specification the paper quotes), the slopes are LT −0.0004 (p = 0.43) /
−0.0027 (p = 1e-4), WT +0.0061 / +0.0082 (both p < 1e-14), chamber
interaction p ≤ 2e-12 at both caps. The LT slopes differ from the table's
(+0.0006 / −0.0021) because the specification differs, not the backend;
the reading is the same.

Held on WT; on LT the slope is flat at 300 rows and slightly NEGATIVE at
1500 (−0.0021, about 3σ), so "lifts every arm equally" is right at 300 rows
only (item 7 finds the same cap split within LT). On WT the better estimator
raises the coverage exchange rate by about
half (0.0111 → ≈0.017 per variable at 300 rows, by addition — not yet fitted
directly), which is why the rule's lead WIDENS there and shrinks on LT. Two
chambers: a hypothesis the data fit, not a law.

**What it does to the paper.** (a) Drop the oracle line from Figure 2; the
greedy set is a lower bound for one estimator at one cap, and the plotted
ranking was the weakest policy, on another backend. (b) The abstract's "a
ground-truth oracle remains above that rule, so the headroom is real" is
superseded: selection headroom for a fixed estimator is concentrated on WT
and at the LT budget ends; the larger headroom is in the estimator, and
every agent already held the knowledge that unlocks it. (c) Neither
headline changes under the better estimator. (d) Estimation and selection
interact through the visible-without-buying share.

**6. JCI-PC, and JCI-PC + manipulable exogeneity** (same 1,662 lists,
`arms-jci.parquet`). Adding JCI's per-variable indicators on top of the
exogeneity constraint never helps: rule F1 is 0.01–0.05 lower everywhere
and 0.15 lower at LT k=45 (0.347 vs 0.494 @300), where JCI's skeleton pays
for one indicator per distinct variable and the rule buys the most. Under
PLAIN JCI-PC the rule is beaten at LT k=45 at both caps (loop / varsplit
+0.03 to +0.06, and at 1500 RANDOM +0.02 to +0.03 — the estimator
penalising coverage, not the arms selecting well) and at WT k=14 @300 by
the loop (+0.02; a tie at 1500). Under PC + manipulable exogeneity no arm
resolves above the rule in any of the 12 cells. PC + manipulable
exogeneity alone is the best fair estimator of the four in every cell.

**7. The mechanism, within one chamber** (`edge-split-lt.parquet`). LT
directed F1 scored separately on edges out of the 18 apparatus settings
(visible only if bought) and out of the 11 always-randomised sources,
within-budget slope of the estimator's gain, SE clustered by arm × budget:

| | 300 rows | 1500 rows |
|---|---|---|
| settings edges, per extra distinct setting | **+0.0071** (se 0.0025, p=0.004) | −0.0021 (p=0.73) |
| always-visible edges, per extra distinct variable | +0.0004 (p=0.57) | −0.0006 (p=0.81) |

Supported at 300 rows, NOT at 1500. The chamber interaction itself is
significant at both caps (WT − LT slope +0.0055, clustered p = 3e-7, and
+0.0102, p = 5e-6; 36 clusters; permutation p = 0.002 at both, the floor
of 500 draws). State it as: the chambers differ at both caps; the
visible-without-buying mechanism is supported within a chamber at the cap
of record only. Plain PC recovers settings edges far better than
always-visible ones (0.60 vs 0.23 at 300) — the always-visible edges are
also the hard ones, so "visible share" and "edge difficulty" are not
separated by this test.

**8. GES + manipulable exogeneity, applied to GES's output**
(`ges-knowledge-v2.parquet`; rule lists, 3 seeds; causal-learn's GES takes
no background knowledge). Two versions from the SAME GES run: orient only
the edges GES left undirected (then Meek R1–R3), or also FLIP edges GES
committed into a manipulable variable.

| rule F1 | plain GES | orient-only | flip |
|---|---|---|---|
| LT k=30 @300 / @1500 | 0.605 / 0.651 | 0.613 / 0.657 | 0.642 / 0.674 |
| LT k=6 @300 / @1500 | 0.376 / 0.423 | 0.382 / 0.439 | 0.472 / 0.538 |
| WT k=21 @300 / @1500 | 0.314 / 0.292 | 0.316 / 0.294 | 0.450 / 0.438 |

The clean version gains +0.002 to +0.016 everywhere. The whole GES gain is
the flip: GES commits 1–4 edges per run INTO a manipulable variable on LT
and 6–8 on WT, confidently wrong. Overriding them lets the design overrule
the data after the search — defensible, but not the same as PC's
constraint inside the search. The principled test is a search that takes
the knowledge (Tetrad FGES/BOSS with tiers); until then do NOT write "the
same fact helps both families". Plain GES is still the best LT estimator
by level (0.65–0.68 at 1500 vs 0.56–0.57 for PC + exogeneity). On WT PC +
exogeneity beats plain and orient-only GES everywhere, but the post-hoc
FLIP variant exceeds it in 5 of 6 WT cells (e.g. k=7 0.361 / 0.386 vs
0.282 / 0.316; k=21 @300 0.450 vs 0.433) — PC + exogeneity is ahead only
at k=21 @1500 (0.494 vs 0.438). "Best on WT" holds only among estimators
that apply the knowledge inside the search.

**9. Can a language model help in the ESTIMATION stage? Only through the
names** (2026-09-26, ~$1.00 total; `prior-pc.parquet`,
`llm-estimator-n10*.parquet`, `pc-5000.parquet`, `jev-estimator-n10.parquet`).
Probe A: 30 coverage-rule lists per budget at LT k=6/30/45 (the corpus
lists of items 3–4). Probe B and the Jev estimator: LT k=30, the first 10
of those lists (seeds 0–9), so Probe A's baselines are 30-list means and
Probe B's are 10-list means. The register's warning
applied: the names are lexical ground truth on a depth-1 bipartite graph, so
every LLM condition was run with REAL and ANONYMISED names (variables V01..
in a per-design shuffled order, experiments `exp<i>_on_Vxx_<strength>`; an
automatic check found no original name in any anonymised prompt).

*Probe A — Jev's name-only edge prior as PC background knowledge ($0,
`runs/jev-probe-edges.json`, order verified: AUC 0.863 vs truth).* Forbidding
the bottom half of pairs by prior on top of manipulable exogeneity: k=6
0.260 → 0.283 @300, 0.322 → 0.352 @1500; k=30 0.501 → 0.534, 0.560 → 0.613;
k=45 0.494 → 0.530, 0.574 → 0.630 (+0.02 to +0.06, smallest at k=6). The
same sparsity with the prior SHUFFLED loses 0.08–0.15 (0.08–0.12 at k=6),
so the gain is content. Forbidding 80% hurts. By construction this is name knowledge.

*Probe B — the model emits the graph from the per-experiment mean table*
(production `build_adjacency_prompt` / `parse_adjacency_response`, DeepSeek
v4 flash-0731, effort `high`, pinned providers; Jev via the Decisions API,
one call per sensor with one `noul` per candidate cause, told which
variables are manipulable and never asked what causes them). The table is
built from EXACTLY the rows PC gets (same pooled order, same subsample
seed). `max_tokens` 32768 truncated the first anonymised DeepSeek call
(`finish=length`, empty); raised to 65536.

| LT k=30, 10 lists | 300 rows | 5000 rows | all rows (39k) |
|---|---|---|---|
| plain PC | 0.432 | 0.373 | — (>14 min per run; stopped) |
| PC + manipulable exogeneity | 0.505 | **0.573** (sd 0.017) | — |
| DeepSeek, real names | 0.31 (≈300 edges) | 0.785 | 0.850 |
| DeepSeek, anonymised | 0.24 (≈420 edges) | 0.377 (3/10 empty; 0.538 on 7 valid, sd 0.24) | 0.776 (sd 0.14) |
| Jev, real names | — | 0.699 | 0.720 |
| Jev, anonymised | — | 0.467 (sd 0.07) | 0.478 |

Paired against PC + exogeneity at 5000 rows: DeepSeek real **+0.212, 9/10,
Wilcoxon p = 0.004**; DeepSeek anonymised −0.196, 3/10, p = 0.105; Jev real
**+0.126, 9/10, p = 0.004**; Jev anonymised **−0.106, 0/10, p = 0.002**.

Reading. (a) The advantage is the names: at 5000 rows anonymising costs Jev
0.232 (0.699 → 0.467, all 10 lists valid) and DeepSeek 0.408 on the same 10
lists with empty outputs scored 0 (0.785 → 0.377), or 0.247 against its 7
valid anonymised outputs (0.538) — recall, not inference, on this benchmark. (b) From
data alone neither model beats PC with one design assumption at a matched
sample; Jev is reliably below it, DeepSeek below on average and unreliable
(empty outputs; 111–181 edges for 57 true). (c) DeepSeek improves with rows
(0.54 → 0.78 anonymised), Jev does not (0.47 → 0.48). (d) At the paper's
300-row cap an LLM is a WORSE estimator than PC (per-experiment means of ~10
rows read as shifts everywhere). Paper: one future-work sentence — a fair
test of LLM priors needs systems whose names do not reveal the wiring.
PC at all rows was stopped twice (once by a memory-pressure reap at 8
workers, once by us at 2 workers after >14 min per run); 5000 rows is the
paper's existing pooling-check cap.

**10. Figure 2's selection-ceiling line — decision rule, fixed 2026-09-26
BEFORE the new-seed scores were read.** Correction first: calling the static
ranking "the weakest of the three ground-truth policies" (top of this
section) holds on WT only. On LT the ranking BEATS the greedy set at k=30
(0.483 vs 0.437) and k=45 (0.449 vs 0.435) and ties it at k=6 (0.239 vs
0.249), as the oracle probe's item 3 already said. Rule: plot the RANKING
(`rank_at_k`: ONE top-k set learned from 20 random contexts, averaged
over 10 purchase orders — not 10 lists) on LT and the GREEDY+SWAP set on WT, at every
budget — justified by the probe's context-dependence measurement (LT gain
variation at the PC noise floor, so a ranking suffices; WT above it at k=7
and k=21, so sets matter), not by which scores higher. Scored on the VPS at
NEW PC seeds 200–208 with the corpus rule lists (`vps-ceiling-v2.jsonl`,
both candidates at every budget, so the supplement can show the other).
The first redraw (PR #2 on the paper repo, greedy everywhere, seeds 100–108)
is superseded.

*Item 10's result (VPS, seeds 200–208, `vps-ceiling-v2.jsonl`).* The rule
held on the new seeds: LT ranking ≥ greedy at every budget (tie at k=45),
WT greedy far above the ranking. Plotted line (policy − corpus rule mean):
LT +0.071 / +0.045 / +0.030 (ranking; greedy +0.061 / +0.006 / +0.030),
WT +0.122 / +0.136 / +0.115 (greedy; ranking +0.012 / +0.045 / +0.050).
Selection headroom exists at every budget for PC at 300 rows and no arm
reaches it anywhere (closest: loop at LT k=6, +0.037). Figure 2 redrawn in
the paper repo's PR #2.

**11. REFUTED: WT hubs do not complement each other through colliders**
(2026-09-26, local/Accelerate, `hub-interaction.parquet`, $0). Proposed
mechanism for item 10's chamber difference: PC orients an edge from a
collider, which needs two varying parents of one sensor; LT's randomised
sources supply them for free, WT's hubs (`load_in`, `load_out`, `hatch`,
sharing most children) would need to be bought together. Pre-registered in
chat: P1 WT hub-pair interaction > 0; P2 the gain appears as ORIENTED pair
edges; P3 LT setting pairs sharing a child ≈ 0. Design: per pair, 30 random
base lists of non-pair experiments (WT m=5, LT m=10), then base / +A / +B /
+A+B, interaction = F(AB) − F(A) − F(B) + F(base), directed F1 at 300 rows,
seeds 0–8.

| pair | interaction (directed F1) | oriented pair edges, interaction |
|---|---|---|
| WT load_in + load_out | **−0.018** (se 0.007, p=0.02) | −0.33 |
| WT load_in + hatch | +0.001 (p=0.92) | −0.17 |
| WT load_out + hatch | −0.004 (p=0.54) | −0.19 |
| LT t_ir_1 + diode_ir_1 | **−0.017** (se 0.006, p=0.005) | +0.01 |
| LT t_vis_1 + diode_vis_1 | +0.001 (p=0.79) | +0.06 |
| LT osr_c + v_c | +0.009 (p=0.10) | −0.05 |

P1 and P2 FAIL; P3 holds loosely (one LT pair substitutes). The hubs are
substitutes, not complements, and PC barely sees their edges: of about 16
true out-edges of a hub pair, about 12 are missed even with both bought
(load_in + load_out: 12.6 missed at base, 11.6 with both). Item 10's
per-chamber rule is unaffected — it rests on the measured context
dependence, not on a mechanism — but NO mechanism may be stated for it, and
the "visible without buying" story is NOT extended to the selection side.
Knowing the wiring does not give the cause: effect sizes, functional form
(`osr_*` act on noise, not means), shared-child redundancy, the WT session
shift and the estimator all sit outside the graph.

**Open.** ~~VPS/OpenBLAS pass of the PC + exogeneity estimator before any
number enters the paper~~ — done 2026-09-26, see item 4. A direct refit of the coverage rate per
estimator. FGES/BOSS with knowledge tiers (future work unless cheap).

**Future work.** (1) A SEMI-SYNTHETIC test that separates structure from
data: simulate from the true graphs with linear mechanisms and clean
Gaussian noise, re-run the context-dependence measurement and the item-5
moderator test. If WT stays context-dependent and LT does not, the graph's
structure is the cause; if the difference vanishes, it is the real data
(effect sizes, noise-acting mechanisms, the WT session shift). About a day.
(2) Estimators that take the design knowledge inside the search (Tetrad
FGES/BOSS with tiers; GIES with known targets). (3) LLM priors tested on a
system whose variable names do not reveal the wiring (item 9).

## THE CONTRACT IS A FLOOR, AGAIN — SMALLER, AND ONLY AT THE CAP OF RECORD (2026-09-23, VPS/OpenBLAS, `runs/floor-rerun-{lt,wt}.parquet`, `runs/rescored-floor-rows{300,1500}*.parquet`, 200 cells / $6.71, pre-registered below)

The 27 Aug ungoverned control re-run on another day, n=50 per arm, against a
same-day interleaved contracted loop, with purchase lists recorded and
re-scored at 9 PC seeds on the corpus backend. 200/200 ok after one resume:
one LT cell had crashed because litellm's retry path imports `tenacity`,
which the VPS environment lacked (in the lock via another extra; installed at
the locked 9.1.4, and the cell re-ran). Providers: CoreWeave for 182 of 200
cells, the rest mixed with Parasail / DeepInfra / Baidu inside the pinned
order.

| | LT k=30 @300 | LT @1500 | WT k=21 @300 | WT @1500 |
|---|---|---|---|---|
| loop F1 | 0.4279 | 0.4304 | 0.2596 | 0.2069 |
| uncontracted F1 | 0.4234 | 0.4300 | 0.2233 | 0.1919 |
| **loop − uncontracted** | +0.0045 [0.018] tie | +0.0004 [0.021] tie | **+0.0363 [0.026] R+**, CI [+0.018, +0.055], p=0.0002 | +0.0150 [0.019] tie, CI [+0.001, +0.029] |
| skeleton | +0.008 tie | +0.008 tie | +0.019 [0.021] tie, CI excl. 0 | +0.014 [0.018] tie, CI excl. 0 |
| core-20 | +0.002 tie | −0.008 tie | — | — |
| distinct variables, loop / unc | 27.76 / 28.10 | | 16.60 / 12.46 | |

Design-clustered (50 distinct designs per arm everywhere), unequal-n MDE in
brackets.

**Scored against the registration.**

- **F1 holds.** Experiments bought: LT **28.55** (CI 27.3–29.8, range
  12–33) against 28.9; WT **14.34** (CI 13.1–15.6, range 8–26) against
  12.8; both inside their bands (±3 / ±2). The cap bound in 0/99. The smoke
  cell's 24 was a tail value, not a regime shift in stopping — although WT
  reasoning per call did double (amendment).
- **F2: direction replicates, size does not.** +0.036 at 300 rows, resolved
  and CI above zero; the CI excludes the 27 Aug +0.058 from below. **The
  registered rule is defective here**: "replicates if the CI excludes zero on
  the positive side" and "fails if it excludes +0.058 on the low side" both
  fire, and the entry did not order them. Recorded as a pre-registration
  error; reported as "the direction replicated, the size is smaller", not as
  either branch. At 1500 rows +0.015, below its MDE (the interval is just
  above zero), so under the pre-committed use **the WT floor claim is scoped
  to the 300-row cap**.
- **F3 holds.** LT ties at both caps; equivalence bound |Δ| ≲ 0.02.
- **F4: the registered number fails, the law holds.** +0.070 is outside the
  CI and Δv = +4.14 misses +6.3 ± 1.5 — both because the agent stopped at
  14.3, not 12.8. The amendment's recomputation from the measured coverage,
  0.0111 × 4.14 = **+0.046**, is inside the CI [+0.018, +0.055]. The floor
  effect is a coverage effect: the contract buys ~4 more variables.
- **F5 holds, more strongly.** Within `uncontracted`, r(bought, F1) =
  **+0.83** [+0.72, +0.90] on LT and **+0.55** [+0.32, +0.72] on WT at 300
  rows; with distinct variables +0.88 / +0.51. At 1500 rows WT falls to
  +0.30 [+0.03, +0.54] (+0.28 with variables, CI touching zero).

**What goes into the paper** (per the pre-committed use): the Setup paragraph
takes these numbers — LT stops at 28.6/59 and ties at k=30 at both caps; WT
stops at 14.3/28 and a k=21 contract beats it by +0.036 at 300 rows (4.1
more variables; the law predicts +0.046), not resolved at 1500 rows;
stopping point predicts F1 at r = +0.83 / +0.55. The LT k=59 comparison and
the footnote's "no purchase lists" clause are dropped; the prompt caveat
stays.

## PRE-REGISTERED (2026-09-22, before launch): the contract-as-floor control, re-run with purchase lists — `uncontracted` vs a same-day contracted loop, LT k=30 and WT k=21, DeepSeek

**Why.** The paper's Setup now states the floor result (the ungoverned loop
stops at 28.9/59 on LT and ties; at 12.8/28 on WT, where a k=21 contract
beats it by +0.058, p=0.0007). It rests on `runs/uncontracted.parquet`
(2026-08-27): one day, n=30, and **no purchase lists**, so it was never
re-scored at 9 PC seeds or at 1500 rows, and its contracted comparators came
from other files. Our own rule says a resolved n=30 verdict that the paper
rests on must be re-run on another day with its comparator before it is
written as resolved. This run does both, and the recorded purchase lists let
the floor be tested as a coverage effect.

**Design.** Branch `uncontracted-rerun`. DeepSeek `flash-0731`, selection
effort pinned at `low` (as the 27 Aug run and the corpus), provider order as
merged in #104 (CoreWeave first), `--cell-timeout-seconds 7200`. Two arms
interleaved by `iter_sweep_cells`: `uncontracted` (cap = menu size, a
physical limit) and `llm_pc` (the same-day contracted loop). **LT at
fraction 0.51 (k=30) and WT at fraction 0.75 (k=21), n=50 per arm per
chamber**: 200 cells, `runs/floor-rerun-{lt,wt}.parquet`. n=50 rather than
the original 30, to tighten the equivalence bound on LT. On the VPS
(OpenBLAS); re-scored at 9 PC seeds, clustered by distinct design, at 300
and 1500 rows, directed / skeleton / core-20. LT k=59 is not re-run: it was
a tie, it costs the most, and the paper will cite k=30 only.

**Before launch, in order:** (1) commit this entry; (2) re-probe the flash
provider order; (3) a smoke / cost probe of one cell per arm per chamber
that confirms `uncontracted` can still stop voluntarily under the current
harness and that `chosen_experiments` is recorded for it; re-estimate from
those cells.

**Estimated cost** from the recorded cells (`uncontracted` $0.026 / $0.010
per cell LT / WT; loop $0.021 at LT 30, $0.004 at WT 21): **about $3**,
~130k cell-seconds, about 4–5 h on eight workers.

**Coverage predictions.** From the corpus loop designs: distinct variables
27.51 at LT k=30; 6.78 / 11.68 / 17.11 at WT k=7 / 14 / 21. Interpolating
the loop's coverage curve at the 27 Aug stopping points (LT 28.9, WT 12.8)
gives WT ≈ 10.8 variables for the ungoverned loop, so Δv(loop@21 −
uncontracted) ≈ +6.3 and the law predicts **+0.070 at 300 rows**
(0.0111 × 6.3); on LT, Δv ≈ +0.9 and the prediction is **+0.004** (a tie).

- **F1 (stopping, replication).** Mean experiments bought by `uncontracted`
  falls within ±3 of 28.9 on LT and ±2 of 12.8 on WT, and the menu cap binds
  in no cell. A shift is reported, not corrected: the provider has changed
  since 27 Aug.
- **F2 (the floor, the headline).** WT, loop@21 − uncontracted, 300 rows:
  *replicates* if the 95 % CI excludes zero on the positive side;
  *consistent* if it contains both zero and +0.058; *fails* if it excludes
  +0.058 on the low side. Reported at 1500 rows too, where no WT rate has
  been measured, so no prediction is made there.
- **F3 (no cost at the knee).** LT, uncontracted − loop@30, both caps: the CI
  contains zero, reported with its MDE as an equivalence bound, not as "no
  effect".
- **F4 (the law).** The measured WT contrast's CI contains +0.070 at 300
  rows, and the measured Δv is within ±1.5 of +6.3.
- **F5 (spend variance is outcome variance).** Within `uncontracted`, the
  correlation between experiments bought and F1 is positive in both chambers
  (the 27 Aug r ≈ +0.5); reported with the CI, and again with distinct
  variables in place of experiments bought.

**Amendment before launch (2026-09-22, after the smoke run; no prediction
changed).** Smoke: one cell per arm per chamber on the VPS, 4/4 ok, all
served by CoreWeave, 0 fallbacks, `chosen_experiments` recorded, the safety
cap never bound. Two measured shifts, recorded before any full-run cell:
(a) **WT reasoning has roughly doubled** — median output per call 3,580
(loop) / 4,160 (uncontracted), against 1,750 in the corpus loop (Baidu),
2,490 on 27 Aug (Parasail) and 2,690 in the Figure 2 fill (CoreWeave); LT is
stable (3,360–3,520 against 3,390). (b) The single WT uncontracted cell
bought **24** experiments against the 27 Aug mean of 12.8. If that holds,
F1 fails on WT and F2's prediction (built on 12.8) no longer applies: the
coverage prediction is then recomputed from the measured stopping points
with the same formula and reported beside the registered one, and the
paper's paragraph reports the new stopping point whatever it is. The
same-day comparison is unaffected, since both arms share the provider and
the day. **Cost re-estimated from the smoke cells: ~$5.7** (LT $0.032 per
cell both arms, WT $0.022 / $0.030), ~215k cell-seconds, two processes of
four workers, ~7.5 h.

**Pre-committed use in the paper.** The re-run replaces the 27 Aug numbers in
the Setup paragraph whatever it shows, and the footnote's "did not record
purchase lists" clause is removed. If F2 replicates at 300 rows but not at
1500, the claim is scoped to the 300-row cap and says so. If F2 fails, the
paragraph keeps only what survives (the stopping points and F5) and states
that the WT floor effect did not replicate. Decision rules are keyed on
intervals, never on a significance threshold.

## THE FIGURE 2 FILL: NO MULTI-AGENT ARM BEATS THE LOOP AT THE NEW BUDGETS, AND THE LAW PREDICTS 9 OF 10 NEW CONTRASTS (2026-09-22, VPS/OpenBLAS, `runs/fig2-fill-{lt,wt}.parquet`, `runs/rescored-fig2-rows{300,1500}*.parquet`, 330 cells / $8.60, pre-registered below)

**What ran.** As pre-registered and amended (below): `llm_pc`, `team`,
`team_varsplit` at LT k=6 and k=45 (n=30) and WT k=7 (n=50), DeepSeek
`flash-0731`, CoreWeave-first routing, interleaved, 7200 s cap. 330/330 ok,
0 timeouts (slowest cell 3,491 s), selection fallbacks 26 of 5,640 picks
(0.5 %). Re-scored at 9 PC seeds on the VPS at 300 and 1500 rows beside the
`rescored-vps` rule and random designs; clustered by design.

**Audit.** Certification (team / varsplit): LT k=6 26/30 / 21/30, LT k=45
30/30 / 30/30, WT k=7 47/50 / 43/50 — the misses sit at the small budgets,
where the Baidu-calibrated negotiate grant is a large share of a small token
grant; the experiment budget k was exact in every cell. **The varsplit repair
fired in 24 of 30 LT k=45 cells** (mean 3.3 variables moved) and in none at
k=6 or WT k=7: at k=45 the arm is "negotiated split, repaired where
infeasible". **The same-day loop reproduces the corpus loop** at every budget
and both caps (|Δ| ≤ 0.007, all ties), so the provider change moved nothing
and the corpus loop stays the plotted one.

**Pre-registered predictions, directed F1 (the paper's primary metric):**

| | outcome |
|---|---|
| **P1** coverage predictor | **holds 3/3**: team 5.97 / 28.27 / 6.64 variables vs predicted 5.70 / 28.13 / 6.42 (±0.5); varsplit within 0.12 of the loop |
| **P2** law, 10 rows | **9 of 10 in CI.** The miss is the informative cell, LT k=45 at 1500 rows: team − loop predicted −0.0246, measured −0.0133, CI [−0.024, −0.003] — out by 0.0007 (0.0006 in the first draft subtracted a rounded bound), sign right |
| **P3** no multi-agent arm above the loop | **fails once on the interval rule**: varsplit − loop at WT k=7, 300 rows, +0.018, CI [+0.002, +0.034]; under the 2.8σ MDE a tie (MDE 0.023) |
| **P4** WT k=7 denominator | **loop below random again** at 300 rows (−0.020, CI [−0.036, −0.004]); not at 1500. As pre-committed, P3's exception is a win over a loop that is itself below random: varsplit − rule −0.006 and varsplit − random −0.002, both ties |
| **P5** no arm above the rule at 300 rows | **fails at LT k=6**: loop − rule +0.037 (MDE 0.028), resolved. **A pre-registration error, not a new finding**: the corpus already had the loop above the rule at LT k=6 (register §40 traces it to the observational baseline), and P5 should have excluded it. Team (+0.027) and varsplit (+0.022) there are ties under the MDE |

**The contrasts** (directed F1; R = resolved at the 2.8σ MDE):

| | LT 6 @300 | LT 6 @1500 | LT 45 @300 | LT 45 @1500 | WT 7 @300 | WT 7 @1500 |
|---|---|---|---|---|---|---|
| team − loop | −0.010 | +0.004 | **−0.016 R** | −0.013 | +0.009 | +0.011 |
| varsplit − team | −0.004 | −0.005 | **+0.014 R** | **+0.018 R** | +0.009 | +0.002 |
| varsplit − loop | −0.014 | −0.001 | −0.003 | +0.005 | +0.018 | +0.013 |
| loop − rule | **+0.037 R** | +0.022 | +0.005 | **−0.015 R** | **−0.024 R** | −0.019 |

**Readings.**

1. **No multi-agent arm resolves above the loop at any new budget, either
   cap, under the MDE bar.** The one interval-rule exception is against a
   loop below random. The old M6 WT k=7 team win (+0.040) does not
   replicate (+0.009 / +0.011).
2. **The law extends to three new budgets.** Its coverage input is right to
   within 0.3 variables, and 9 of 10 predictions land in the measured
   interval. Where it misses, it over-predicts the team's LT k=45 deficit at
   1500 rows — the opposite direction to its two recorded misses at LT 300.
3. **Varsplit − team replicates at a new budget**, LT k=45, at both caps.
4. **LT k=6 remains the budget where the loop beats the rule.** This is the
   corpus's standing exception, reproduced on a new day, and it is the one
   place Figure 2 shows a filled dot above zero.

Skeleton F1 moves the same way and adds one interval-rule fail
(varsplit − loop, LT k=45 at 1500, CI lower bound +0.000) and resolves
team − loop below at WT k=7 @1500 (−0.031).

---

## POOLING DISTORTION IS REAL AT 5000 ROWS AND SHARED BY EVERY ARM (2026-09-21, local/Accelerate, `runs/rescored-t4-*.parquet`, $0): the rewrite's "coverage vs. pooling distortion" tradeoff is not supported, and neither is "broader coverage distorts more"

**Why.** The co-author rewrite (`paper/aamas2027/main_jt.pdf`, 18 Sep) makes a
tradeoff its third contribution: broader coverage helps recovery, but pooling
more heterogeneous experiments distorts PC, and multi-agent buying makes that
worse. Its Table 4 (PC vs JCI-PC at 5000 rows) had one filled cell. A second
co-author hypothesis the same day: results should get LESS robust as the
number of bought experiments grows. Both are testable on recorded designs.

**Test, stated before the result.** Per design, score the SAME buy under plain
PC and under JCI-PC, both at 5000 rows, 9 subsample seeds; recovery = JCI − PC.
If multi-agent buying worsens pooling distortion, the team recovers more than
the loop. If broader coverage distorts more, recovery rises with distinct
variables. Designs: the `rescored-vps` LT designs of `llm_pc`, `team`,
`team_varsplit`, `coverage_max_ms` (the rule) and `random` at k=30 (200), and
of loop / rule / random at k=6 and k=45 (180); `runs/t4-designs.parquet`.
All scored together on one machine.

**First pass: JCI-PC with one indicator per intervened VARIABLE (the
estimator's default) appeared to support the rewrite.** At k=30 the team
recovered +0.022 more than the loop (resolved), and recovery fell with
coverage (r = −0.71 over all designs). But that configuration is confounded
with coverage twice over: a broad design gets more indicator nodes (more
tests, more forks), and merging a variable's weak and strong regimes into one
indicator mis-models exactly the depth buys a narrow design makes
(`jci.regime_label`'s docstring measured the second at ~0.010 F1 per merged
pair). The confound was flagged before the run.

**Deciding pass: one indicator per REGIME (`--context regime`).** Every design
buys exactly k experiments, so every design gets the same number of
indicators, and each strength is its own regime. LT k=30, 5000 rows:

| arm | distinct vars | PC | JCI (variable) | JCI (regime) | recovery (regime) |
|---|---|---|---|---|---|
| rule | 30.0 | 0.354 | 0.399 | 0.399 | +0.045 |
| varsplit | 28.2 | 0.302 | 0.389 | 0.379 | +0.076 |
| loop | 27.5 | 0.284 | 0.378 | 0.368 | +0.084 |
| team | 22.9 | 0.240 | 0.355 | 0.324 | +0.085 |
| random | 21.7 | 0.210 | 0.349 | 0.282 | +0.071 |

The rule scores 0.399 under both JCI variants, as it must: it buys one entry
per variable, so the two indicator schemes coincide. A built-in check that
passed.

| contrast, LT k=30, 5000 rows | PC | JCI (regime) | recovery difference |
|---|---|---|---|
| team − loop | −0.044 R− | **−0.043 R−** | **+0.001 tie** (variable context: +0.022 R+) |
| varsplit − team | +0.063 R+ | +0.054 R+ | −0.008 tie |
| varsplit − loop | +0.019 tie | +0.011 tie | −0.008 tie |
| loop − rule | −0.071 R− | −0.032 R− | +0.039 R+ |
| rule − random | +0.144 R+ | +0.118 R+ | −0.027 R− |

Recovery against distinct variables under the regime context: r = −0.23
pooled (p = 0.001); within the loop −0.42, within varsplit −0.68, within
random +0.19 and within team +0.13 (both n.s.).

**Readings.**

1. **Pooling distortion at 5000 rows is large and real** — the loop gains
   +0.084 when regimes are modelled — **and every arm suffers it about
   equally.** It is a property of PC on pooled data at a large cap, not of
   any topology.
2. **The rewrite's claim is not supported.** With regimes modelled, the team's
   extra recovery is +0.001: the team's whole deficit against the loop
   (−0.043) survives the correction unchanged, so it is coverage, not
   pooling. The +0.022 of the first pass was the per-variable indicator.
3. **"Broader coverage distorts more" is not supported.** With indicator
   counts equalised the correlation stays negative (−0.23), and the broadest
   design, the rule, recovers least. The one place recovery does move with
   design is loop − rule (+0.039): the loop's depth buys (a variable at two
   strengths) are what JCI repairs, the opposite direction to the hypothesis.
4. **Every topology verdict survives at 5000 rows under both estimators**,
   extending the paper's robustness table to a third row cap.

**For the paper.** Contribution (3) should not be stated as a finding. What the
data support: PC on pooled interventional data degrades at large caps, the
degradation is shared across arms, and every topology conclusion survives a
regime-aware estimator — which is why the paper reports two caps and several
estimators. The rewrite's Table 4 can be replaced by the contrast table above,
with no blank cells.

**The other budgets, all three estimators (loop / rule / random; team and
varsplit do not exist there yet).**

| LT, 5000 rows | k=6 | k=45 |
|---|---|---|
| loop: PC / JCI variable / JCI regime | 0.184 / 0.196 / 0.194 | 0.266 / 0.425 / 0.335 |
| rule | 0.165 / 0.180 / 0.180 | 0.278 / 0.408 / 0.321 |
| random | 0.174 / 0.194 / 0.194 | 0.233 / 0.444 / 0.295 |
| rule − random: PC / JCI variable / JCI regime | tie / tie / tie | +0.045 R+ / **−0.036 R−** / +0.026 tie |
| loop − random, JCI regime | +0.000 tie | +0.040 R+ |
| recovery (regime) vs distinct variables | r = +0.21 (range 5.8–6.0, uninformative) | r = −0.03 |

At k=45 the per-variable flip of rule − random disappears under the regime
context: it was the indicator scheme, not coverage. **No budget shows broader
coverage distorting more.** What does grow is the pooling distortion itself,
with the number of pooled experiments: the loop's regime recovery is +0.010 at
k=6, +0.084 at k=30 and +0.069 at k=45 — present once many regimes are
pooled, flat beyond, and shared across arms at every budget. That is the true
part of the co-author's "less robust as k grows" intuition.

**Levels are not comparable across indicator schemes.** Per-regime JCI puts
more indicator nodes into the graph at k=45 (up to 45 against ≤30) and scores
every arm lower (loop 0.335 vs 0.425). The rewrite's Table 4 figure of 0.418
at k=45 is the per-variable level. Only contrasts carry.

**Scope.** LT only; one large cap (5000); one regime-aware estimator. The team
and varsplit rows at k=6/45 do not exist yet — they come from the
pre-registered Figure 2 sweep below.

---

## PRE-REGISTERED (2026-09-21, before launch): completing Figure 2 — `team` and `team_varsplit` at the four budgets where they have no re-scorable designs (LT k=6, LT k=45, WT k=7), DeepSeek, with a same-day loop control

**Why.** The paper's distance-from-the-rule figure plots five arms at six
budgets, but `team` and `team_varsplit` exist as re-scorable designs only at
LT k=30 and WT k=14/21. `team` did run at LT k=6/45 and WT k=7 in the M6
ladder, but that sweep predates `chosen_experiments` and the collinear fix, so
it can be neither re-scored nor pooled; `team_varsplit` never ran there. The
co-author's rewrite dropped the cell-level ladder table, which leaves the
abstract's "no multi-agent arm beats the single-agent loop" with no evidence
at four of six budgets. This run fills the six missing points and turns each
into an out-of-sample test of the coverage law.

**Design.** `runs/fig2-fill.parquet`. DeepSeek `flash-0731` (the paper's main
vendor; Figure 2 is DeepSeek), selection effort pinned at `low` as in the
corpus, `--cell-timeout-seconds 1800`. Three arms interleaved within each
budget via `iter_sweep_cells`: `llm_pc` (same-day loop control), `team`,
`team_varsplit`. n=30 per arm at LT k=6 and k=45, n=50 at WT k=7, matching
the corpus: 330 cells. The coverage rule and random need no LLM; their
existing designs are re-scored on the same backend. Run on the VPS
(OpenBLAS, matching `rescored-vps`); re-scored at 9 PC seeds, clustered by
distinct design, at 300 and 1500 rows, directed / skeleton / core-20.

**Before launch, in this order:** (1) re-probe DeepSeek provider order and
confirm `flash-0731` is still served; (2) cost probe, one cell per arm per
budget, and re-estimate from those cells, not from the figures below;
(3) smoke `team_varsplit` at LT k=45 — `partition_pools_by_variable` raises
when a pool is at or below its budget, and its own docstring puts the worst
case at 20 entries, below k=45's 22/23 per-scout budgets, so a lopsided claim
can make a cell infeasible. Commit this entry before (1).

**Estimated cost**, from recorded cells (`m7-p2-ref` loop, `m7-varsplit` and
`m6-wt-team-rerun` team): loop $0.005 / $0.046 / $0.004 per cell at LT 6 /
LT 45 / WT 7, team and varsplit about 1.2x the loop at LT and $0.011 at WT
7. About **$7** ($6-10) and **~220k cell-seconds** — about 10 h on six
workers, an overnight run.

**The coverage predictor, validated before use.** Two scouts that each buy
k/2 breadth-first from ONE menu of V variables, without coordinating,
overlap by (k/2)²/V in expectation, so team coverage is k − (k/2)²/V (capped
at V). Checked against every budget where team designs exist, before this
entry was written:

| budget | V | predicted team variables | measured | error |
|---|---|---|---|---|
| LT 30 | 30 | 22.50 | 22.90 | +0.40 |
| WT 14 | 21 | 11.67 | 11.52 | −0.15 |
| WT 21 | 21 | 15.75 | 16.17 | +0.42 |

`team_varsplit` partitions variables, so there is no duplication across
scouts: predicted equal to the loop (measured +0.7 / +0.7 / +0.2 above it at
the three budgets above). The loop's coverage is read from its existing
designs: 5.90 (LT 6), 30.00 (LT 45), 6.78 (WT 7).

| budget | loop | team (pred.) | varsplit (pred.) | Δv team − loop | Δv varsplit − team |
|---|---|---|---|---|---|
| LT 6 | 5.90 | 5.70 | 5.90 | −0.20 | +0.20 |
| LT 45 | 30.00 | 28.13 | 30.00 | −1.88 | +1.88 |
| WT 7 | 6.78 | 6.42 | 6.78 | −0.36 | +0.36 |

**Predictions** (rate × Δv; rates LT 0.0045 / 0.0131 per variable at 300 /
1500 rows, WT 0.0111 at 300; **no WT 1500-row rate has been measured, so WT
k=7 at 1500 rows is reported, not predicted**):

| contrast | LT 6 @300 | LT 6 @1500 | LT 45 @300 | LT 45 @1500 | WT 7 @300 |
|---|---|---|---|---|---|
| team − loop | −0.001 | −0.003 | −0.008 | **−0.025** | −0.004 |
| varsplit − team | +0.001 | +0.003 | +0.008 | **+0.025** | +0.004 |
| varsplit − loop | 0 | 0 | 0 | 0 | 0 |

- **P1 (coverage).** Team's cell-mean distinct variables falls within ±0.5
  of the predicted value at each budget (the in-sample error band was ≤ 0.45),
  and varsplit's within ±0.8 of the loop's. Reported as measured − predicted,
  with the CI.
- **P2 (the law, out of sample).** For each of the 10 cells above with a
  prediction (team − loop and varsplit − team), the 95 % CI of the measured
  contrast contains the prediction. Every one enters Table 2 as a
  pre-registered row, in the order made. **Stated plainly: eight of the ten
  predict less than one MDE (~0.02 at these n), so they test that no gap
  appears where coverage predicts none — weak confirmation.** The
  informative cell is **LT 45 at 1500 rows**, where the law predicts a
  resolved −0.025 for team − loop and +0.025 for varsplit − team. The law's
  two recorded misses (LT 30 at 300 rows, team deficit about a third larger
  than coverage predicts) say that if LT 45 at 300 misses, it misses toward a
  larger team deficit.
- **P3 (the headline).** No multi-agent arm resolves above the same-day loop
  at any new budget, at either cap. *Falsified* if the CI of team − loop or
  varsplit − loop excludes zero on the positive side anywhere. **The cell to
  watch is WT k=7**: the M6 ladder had team − loop = **+0.040, resolved**,
  there — explained at the time as a broken denominator, because the loop
  itself scored below random at WT k=7 (−0.036, p = 0.0015).
- **P4 (the denominator).** Loop − random at WT k=7, both caps, reported
  against the existing random designs on the same backend. If the loop is
  again below random (CI below zero), any team − loop win at WT 7 is also
  reported as team − rule and team − random, and is described in the paper as
  a win over a loop that is itself below random, not as a team advantage.
- **P5 (the rule).** No arm resolves above the coverage rule at any new budget
  **at 300 rows**. At 1500 rows, LT k=6 is excluded in advance: the rule is
  known to fall below random there (0.152 vs 0.181, the 1500-row oracle
  section), so an arm above the rule at LT 6 @1500 is expected and is not a
  counterexample.

**Pre-committed use in the paper.** All six new points enter Figure 2 whatever
they show. If P3 fails anywhere, the abstract's sentence is scoped to the
budgets where it holds and names the exception; it is not dropped and not
left unqualified. The ten P2 rows enter Table 2 with the asterisk. Decision
rules are keyed on intervals, never on a significance threshold.

**Hygiene.** Same-day, interleaved comparator (§32). Mean pairwise design
overlap reported against the pigeonhole floor max(0, 2k − M)/k — 0 at LT 6,
**0.69 at LT 45**, 0 at WT 7 — so single-design re-picks at LT 45 are not
mistaken for replication. Selection fallbacks and partition-infeasibility
raises are reported per arm from `status` and `n_selection_fallbacks`.
Conservation is reported; a certification failure is a provisioning
statement, not a result.

**Amendment, 2026-09-21 evening, before launch (pre-flight results; no
prediction changes).** Code on branch `fig2-fill-coreweave`.

- **Providers reordered: CoreWeave, DeepInfra, Parasail, Baidu** (`76298ea`).
  Re-probe of `GET /models/deepseek/deepseek-v4-flash-0731/endpoints`: Baidu,
  first in the pinned order since 29 Aug, repriced 15x ($0.090/M → $1.32/M
  out). Probe A (9 cells, Baidu) cost ~5x the recorded cells and projected
  ~$30. Probe B (same 9 cells, CoreWeave first): about 4x cheaper per cell
  (LT k=45 loop $0.057 vs $0.203). A call-level check on a k=45 late-loop
  prompt kept CoreWeave first over the cheaper DeepInfra: CoreWeave 4 / 4
  calls at 93 tok/s, DeepInfra 1 / 4 (three instant failures) at 37 tok/s.
  All four endpoints fp8.
- **`team_varsplit` repair** (`3278b42`, review fix `9b14695`). Probe B's k=45
  varsplit cell raised: the negotiation claims left scout B 10 entries
  against a budget of 22. `repair_infeasible_split` moves least-contested
  variables only when a pool is at or below budget; feasible deals are
  untouched, so no recorded cell changes. Repairs are recorded per cell in
  `extra.partition_repairs`. **Varsplit at k=45 is reported as "negotiated
  split, repaired where infeasible", with its repair rate.** A repaired-code
  smoke (`runs/fig2-smoke-varsplit45.parquet`, seeds 0-2, not pooled): 3 / 3
  ok and certified on CoreWeave, repairs 0 / 4 / 5 variables — two of three
  k=45 cells needed the repair, so without it the arm would have been mostly
  undefined there. One selection fallback in two of the cells.
- **Cell timeout 1800 s → 7200 s.** Recorded k=45 cells already ran past
  1800 s (`m7-p2-ref` loop p90 1,869 s), and on CoreWeave probe B's k=45 loop
  cell took 2,066 s; a loop cell is 45 calls averaging ~80 s at this speed.
  A cap that kills slow-but-healthy cells would select against them.
- **Workers and files.** `runs/fig2-fill-lt.parquet` (LT k=6/45, n=30,
  180 cells, 8 workers) and `runs/fig2-fill-wt.parquet` (WT k=7, n=50,
  150 cells, 3 workers), in parallel; probe B peaked at 3.3 GB with 9
  workers. Budgets are fractions verified with `_budget_k_for`: LT 0.10 → 6,
  0.76 → 45; WT 0.25 → 7. Projected ~$9 and ~9 h.
- **Certification on the new routing:** every team and varsplit probe cell on
  CoreWeave certified (LT k=6, WT k=7). The negotiate calibration was
  measured on Baidu alone; certification is reported per cell and a failure
  is a provisioning statement.

---

## A SYSTEM-ONE DECISION MODEL KNOWS THE CHAMBER AND NOT THE ESTIMATOR (2026-09-20, local/Accelerate, `runs/jev-probe-lt.parquet`, `runs/jev-probe-edges.json`, ~750 LLM calls / **$0.074**; cross-family and backend-matched re-scores added 2026-09-21 at $0): `typesafe/jev-1.13` scores AUC 0.879 on which variables are connected and rho -0.44 on which experiment to buy — and is resolved below every loop and the rule under PC, JCI-PC and GES alike

Exploratory probe, prompted by the release of `typesafe/jev-1.13` (TypeSafe,
2026-09-18) — the first "System One" model: it returns typed decisions with
calibrated probabilities and **never generates text**. The question was whether
it belongs in the AAMAS resubmission. **It does not**, for a structural reason,
but the probe produced one result worth keeping and three retractions worth
recording.

**Model facts, verified against the vendor page and docs, not a summary.**
$0.042/M input, **$0/M output**, 64k context (32k for `state` plus the longest
question), **max 255 options per `Choice`** (LT's menu is 59, WT's 28), returns
a probability for every option plus a calibrated `confidence`. Reached at
`POST /api/alpha/decisions` on OpenRouter — **not** the chat-completions
endpoint, so it is invisible to `GET /api/v1/models` and unreachable through
LiteLLM. 0.26-0.6 s per call. Nondeterministic on byte-identical input
(confidence 0.17-0.23 over five repeats), so §21's menu-shuffling remedy
applies to it exactly as to DeepSeek.

**Why no arm above `loop` is constructible.** Every rung of the ladder above
the loop passes prose between agents — role briefs, the shared record,
negotiation, reconcile, the feedback summary. A model that emits only typed
decisions cannot occupy any of them, and cannot emit `llm_only`'s adjacency
matrix either. Whatever else is true, the topology benchmark cannot host it.

### The two priors come apart

This is the finding. **Which experiment to buy** and **which variables are
connected** are different questions, and the model is good at exactly one.

| what was asked | metric | value | chance |
|---|---|---|---|
| rank the 59-entry menu by informativeness (data-free) | Spearman rho vs the PC marginal-gain oracle | **-0.443 +/- 0.029** (8 order-draws) | 0.00 |
| does `i` directly cause `j`? all 1,406 ordered pairs | AUC / AP | 0.844 +/- 0.009 / 0.150 +/- 0.005 | 0.500 / 0.041 |
| same, restricted to true-source x true-sink pairs | **AUC / AP** | **0.879 +/- 0.012 / 0.718 +/- 0.032** | 0.500 / 0.218 |
| for a true edge, is P(i->j) > P(j->i)? (within one call) | direction correct | **67.7% +/- 5.6%** (p=0.0075) | 50% |

Five order-shuffled draws each. The source->sink stratum is the informative
one: the bipartite split (register §29) is granted, and the only remaining
question is **which** sensors a given setting drives. A 3.3x lift in average
precision says it knows the physics.

**This independently corroborates the UT-IGSP withdrawal.** That result reached
"the models' prior was right about the chamber and wrong about our judge" by
changing the estimator. This reaches the same place by asking the model about
the graph directly and never touching an estimator. Two unrelated routes, one
conclusion.

**Scope, and it is decisive against using it.** AUC 0.879 from variable names
alone means the knowledge is *lexical*, and on a bipartite depth-1 graph lexical
knowledge is most of the answer. Feeding it to GES as an edge prior would encode
the ground truth rather than discover it. The direction figure sharpens this:
67.7% on a graph where the answer is always "the actuator causes the sensor"
is far from the near-certainty the question deserves, and the underlying
probabilities are low and close (mean 0.215 forward vs 0.186 reverse). **It
knows the skeleton; it barely knows the DAG.** Do not compare 0.879 to PC's
F1 — an AUC is a ranking metric with the full pairwise ordering in hand, and
F1 is a thresholded decision made from data.

### Selection: four call shapes, both caps, seven verdicts, zero cap flips

`coverage_rule` and `random` are LLM-free controls at n=10; all arms scored at
9 PC seeds on one backend.

| arm | calls/design | F1@300 | F1@1500 | distinct vars |
|---|---|---|---|---|
| `coverage_rule` (no LLM) | 0 | **0.4373** | **0.4597** | 30.0 |
| `jev_in_rule_F2` — coverage round-robin in CODE, one call picks each variable's strength | **1** | 0.4241 | 0.4417 | 30.0 |
| `jev_loop_v2` — coverage heuristic written INTO the prompt | 30 | 0.4233 | 0.4428 | 30.0 |
| `jev_loop_v1` — the corpus's general `build_select_prompt` | 30 | 0.3764 | 0.3672 | 19.8 |
| `jev_fanout_F1` — 59 Nouls in one call, top-30 by probability | 1 | 0.3732 | 0.3204 | 20.4 |
| `random` (no LLM) | 0 | 0.3686 | 0.3090 | 20.7 |

| contrast | @300 | @1500 | verdict |
|---|---|---|---|
| `jev_loop_v1` - `coverage_rule` | -0.0609 | -0.0925 | **resolved below, both** |
| `jev_in_rule_F2` - `jev_loop_v2` | +0.0009 | -0.0011 | tie, both |
| `jev_in_rule_F2` - `coverage_rule` | -0.0132 | -0.0180 | below MDE, both |
| `jev_loop_v2` - `coverage_rule` | -0.0140 | -0.0169 | below MDE, both |
| `jev_fanout_F1` - `random` | +0.0046 | +0.0113 | tie, both |
| `jev_fanout_F1` - `coverage_rule` | -0.0642 | -0.1393 | resolved below, both |
| `jev_loop_v1` - `jev_fanout_F1` | +0.0032 | +0.0468 | below MDE / resolved |

**Every verdict is identical at both caps** — against the corpus baseline where
10 of 39 headline verdicts move with the cap (the two-cap re-score).

Three readings:

1. **C4 holds in a new model class.** Under the corpus's general prompt the
   model is resolved below the LLM-free coverage rule at both caps. No LLM arm
   beats the rule; this is now four models across three vendors and two model
   classes.
2. **One call reproduces thirty, within this model.** `F2` ties `v2` to
   +0.0009 / -0.0011. But `F1` — the same model, also one call, without the
   coverage wrapper — collapses to random. **What is load-bearing is coverage,
   not the call count and not the record.** This sharpens rather than
   contradicts the `one_shot` finding, and it is a within-model contrast, so it
   is immune to the cross-model prompt-fit confound below.
3. **`v2` is the coverage rule in disguise, not a better-wired model.** Its
   instruction contained *"Do not pick an experiment whose variable already
   appears in `already_purchased`"* — the rule as an imperative. It reaches
   30/30 variables because it was told to, and it lands within 0.001 of `F2`,
   which implements the same algorithm in code. Only `v1` and `F1` are
   protocol-consistent measurements of the model.

### Verifier: it detects coverage and nothing else

Pairwise design judging — show it two finished 30-experiment designs, ask which
recovers the graph better.

| pair type | accuracy | order-consistent pairs only | p |
|---|---|---|---|
| coverage DIFFERENT | 19/25 = 76.0% | 14/16 = **87.5%** | 0.0042 |
| coverage MATCHED | 6/18 = 33.3% | 3/7 = 42.9% | 1.0000 |

Across the design pool `spearman(distinct_variables, F1) = +0.856`, so "which
design is better" is largely readable off the surface of the list. Match the
coverage and the signal goes. **Report the matched row as undetermined, not as
a null** — it rests on 7 order-consistent pairs, which is almost no power. What
makes it credible is that `F2` probed the same quantity by an unrelated route
(30 per-pick judgments inside an already-optimal generator, both caps) and also
found <= 0.

**So a model-based verifier has no room here**, and the reason is the pillar's
own thesis: a verifier pays when it catches errors the score punishes; the error
here is under-coverage; coverage is `len({experiment_variable(x) for x in d})`;
and the code version *is* the coverage rule, which beats every LLM arm.

### Cross-family and backend-matched re-scores (2026-09-21, local/Accelerate, `runs/rescored-jev-ges-rows{300,1500}.parquet`, `runs/rescored-jev-jci-rows1500.parquet`, `runs/rescored-jev-loopmatched-rows{300,1500}.parquet`, $0)

The probe as first written had two gaps. Every contrast above is **PC-only**,
so "Jev loses to the rule" could not be told apart from "PC dislikes Jev's
designs". And retraction 2's "`v1` sits ~0.045 below the DeepSeek loop"
**crossed BLAS backends** — the probe is Accelerate, every loop sweep is
OpenBLAS, and the corpus's own cross-backend gap is 0.055, larger than the
effect being claimed (§10). Both are closed here by re-scoring recorded
designs at no LLM cost.

**Estimator robustness.** The 50 probe designs under three families,
directed F1, design-clustered, unequal-n MDE:

| `jev_loop_general_v1` - `coverage_rule` | delta | verdict |
|---|---|---|
| PC @300 | -0.051 | resolved below |
| PC @1500 | -0.097 | resolved below |
| JCI-PC @1500 | -0.044 | resolved below |
| **GES @1500** | **-0.105** | **resolved below** |
| GES @300 | -0.048 | **undetermined** |

`jev_fanout_F1` - rule runs -0.057 / -0.130 / -0.077 / **-0.206** / +0.015 over
the same five cells. The two rule-fed arms (`F2`, `v2`) tie the rule in every
cell, as they must.

**GES @300 resolves nothing for anyone**, including `random` - rule (-0.035,
MDE 0.077). It is a low-power cell, not a reversal: the coverage-F1 slope there
is +0.0038/variable at r = +0.35, against +0.0194 at r = +0.88 for GES @1500,
and its design-mean spread is only 1.20x the within-arm sd (2.85x at 1500).
Report it as undetermined.

**So the Jev verdict is not a PC artefact, and GES makes the case harder, not
easier** — the estimator under which the anti-prior REVERSES is also the one
that prices Jev's coverage shortfall highest, because its exchange rate is
2.7x PC's. The two facts are compatible because they answer different
questions: which experiment helps (estimator-relative) versus how many
variables were touched (upstream of the estimator).

**Backend-matched loop comparison.** All 180 designs re-scored together on one
machine — the probe's 50 plus the LT k=30 `llm_pc` designs from
`m7-p2-ref` (DeepSeek), `xv-glm-lt` (GLM at `low`) and `m7-effort-lt`
(GLM at `high`) — PC, 9 seeds, both caps.

| `jev_loop_general_v1` - | @300 | @1500 |
|---|---|---|
| `loop_deepseek` | **-0.039 R-** | **-0.060 R-** |
| `loop_glm` @`low` | -0.015 tie | **-0.048 R-** |
| `loop_glm` @`high` | **-0.047 R-** | **-0.076 R-** |

`jev_fanout_F1` is below all three at 1500 (-0.094 / -0.082 / -0.110) and below
two of three at 300. **The protocol-consistent Jev arms do not reach any loop.**
Validity check: the same re-score reproduces the corpus's own verdicts on this
backend — `loop_deepseek` - rule reads -0.011 tie @300 and -0.037 R- @1500
against the corpus's -0.001 tie / -0.032 R-. The published probe table and this
re-score agree on every shared arm to <= 0.015 (all below MDE), which is
seed-set noise between two 9-seed averages.

**Do not read `jev_in_rule_F2` - `loop_deepseek` = +0.027 R+ @1500 as Jev
beating the loop.** `F2` is the coverage round-robin in Python with the model
picking only strengths; that contrast is the RULE beating the loop, which the
corpus already reports.

**One line absorbs all of it.** Regressing design F1 on distinct variables
across all 180 designs: **+0.0121 per variable at 1500 rows, r = +0.82**
(+0.0066, r = +0.69 at 300).

| arm | distinct vars | F1@1500 | law | residual |
|---|---|---|---|---|
| `jev_loop_general_v1` (no reasoning) | 19.8 | 0.353 | 0.324 | +0.029 |
| `jev_fanout_F1` | 20.4 | 0.319 | 0.331 | -0.012 |
| `random` | 20.7 | 0.303 | 0.335 | -0.032 |
| `loop_glm` @`low` | 25.2 | 0.401 | 0.389 | +0.012 |
| `loop_deepseek` | 27.4 | 0.413 | 0.416 | -0.003 |
| `loop_glm` @`high` | 28.6 | 0.429 | 0.431 | -0.002 |
| `coverage_rule` (no LLM) | 30.0 | **0.450** | 0.448 | +0.002 |

Nine arms, four models, three vendors, two model classes, two reasoning
settings and one LLM-free rule on a single line, every residual within 0.032.
**Reasoning effort, model choice, vendor and call topology are not four levers;
they are one lever with four handles**, and the top of the ladder has no model
in it. The within-model reasoning contrast (`loop_glm` `high` - `low`,
+0.032 @300 / +0.030 @1500, both resolved, and independently pre-registered as
E2) is the clean evidence for the reasoning leg; Jev is the bottom rung and
illustrates the mechanism rather than establishing it, because a Jev-vs-loop
gap confounds model, vendor, API shape and prompt fit at once (retraction 2).

**Scope.** Re-scoring moves designs, never selections: no arm re-picked, so
this changes what the estimators say about fixed buys and nothing about how
the buys were made. UT-IGSP was not run — it needs the `igsp` extra plus an
OpenMP runtime, absent on this machine; three families already bracket the
question.

### Three retractions, and what caused each

1. **"`jev_loop_v1` - `coverage_rule` resolves even at n=5" — WRONG.** The five
   designs shared 27-30 of 30 entries and one pair was identical. The sd was
   measuring PC noise on nearly the same input, so the MDE answered the wrong
   question. §24 again. **The distinct-design count would NOT have caught it**
   (4/5 = 0.80 looks healthy); mean pairwise overlap would (0.95 against a
   pigeonhole floor of 0.03). Corpus check run in response: 50 arm x budget
   groups, median distinct ratio 1.00, and only `one_shot` falls below — already
   known and already re-analysed. **No existing result changes.**
   **Amended 2026-09-21: this is not confined to `v1`.** Mean pairwise overlap
   over the probe's own arms is `jev_fanout_F1` **0.965** (n=10),
   `jev_loop_general_v1` **0.947** (n=5) and `jev_in_rule_F2` **0.942** (n=10),
   against `coverage_rule` 0.647 and `random` 0.499 on the same floor of 0.033.
   **The model is near-deterministic in selection**, so all three Jev arms have
   an effective n far below their nominal one, and every MDE quoted for them
   above is optimistic in the same way. The effect sizes survive it — `v1` −
   rule and `F1` − rule clear even a doubled MDE and agree in sign and order
   across three estimator families and two backends (cross-family section
   above) — but the VERDICT LABELS for `F1` and `F2` carry the `v1` caveat and
   should be read as directional. The arm MEANS are sound: near-identical
   designs estimate their own score precisely. What is unknown is where a
   differently-drawn Jev design would land.
2. **"A non-reasoning model matches the DeepSeek loop at 1/700th the cost" —
   WRONG.** It paired a measured cost ratio with an unmeasured capability
   equality across two model classes, two API shapes and asymmetric tuning. The
   protocol-consistent arm is `v1`, which sits *below* the DeepSeek loop.
   **Corrected 2026-09-21:** the "~0.045 at 300 rows" first written here
   compared an Accelerate probe against an OpenBLAS sweep — a §10 violation on
   an effect smaller than the 0.055 cross-backend gap. Re-scored on one
   machine the figure is **−0.039 at 300 rows and −0.060 at 1500**, both
   resolved, and `v1` is resolved below the GLM loop at `high` effort as well
   (−0.047 / −0.076). The direction was right; the number was not quotable as
   published.
3. **"The `v1`-vs-`F1` gap at 1500 rows threatens the `one_shot` claim" —
   WRONG.** `F1` is not a `one_shot` analogue: `one_shot` is one generative call
   picking a *set*, while `F1` is 59 *independent* Nouls ranked in code, which
   structurally cannot reason about the set. The contrast confounds "has a
   record" with "can consider the set at all," and the two arms' coverage is
   nearly identical (19.8 vs 20.4), so the assumed mechanism is absent. **The
   record axis is not testable in this model class.**

A fourth prediction failed honestly and is kept for the record: pairwise
discrimination was pre-registered at or below chance and came in at 70%
(p=0.0066). The stated reason — that rho = -0.44 makes its criterion run
opposite to the score — was wrong in an instructive way: rho measures
*per-experiment* informativeness, while judging a finished list exposes
coverage as a surface feature. The follow-up prediction, that the 70% would
vanish at matched coverage, held.

A fifth correction, method rather than result: the first direction control
compared P(i->j) and P(j->i) drawn from **different calls** and returned 57.9%
(p=0.29, indistinguishable from chance). Asked inside one call it is 67.7%.
**Cross-call probability comparisons carry per-call variation; put both
directions in the same request.**

### Where it could still be used, and it is not here

`evaluation/indeterminacy_evaluator.py` builds `MultiLabelScore.omega` — a
probability vector over a response set — by ensembling chat judges and reading
their disagreement. This model emits that vector natively, with a calibrated
`confidence`, in one call at ~$0.0001. Incidental support from the probe: the
14 highest-confidence pairs in the discrimination test were **100%** correct,
so its confidence carries information where its point judgment does not.
**Caveat that decides the design:** Guerdan et al.'s omega is *rating
indeterminacy* estimated from disagreement **between** judges, while this is
**one** model's calibrated uncertainty. They are different objects. The
defensible use is as one judge in the ensemble that returns a response set
natively rather than through prompt gymnastics — not as a replacement for the
ensemble. Its jaggedness note warns against numeric representations, so the
0-10 dimensions would need descriptive `Score` levels.

### Reusable lessons

- **Mean pairwise overlap, measured against the pigeonhole floor
  `max(0, 2k-M)/k`, is a better pre-flight than the distinct-design count** —
  and it costs no PC run and no LLM call. Compute it when the designs exist,
  before any F1 does.
- **A prompt transplanted across API *shapes* is a defect, not a tuning
  difference.** Leaving `criteria` descriptions null on a typed-decision API
  cost 0.047 F1 at 300 rows and 0.076 at 1500 — larger than most topology
  contrasts in this corpus, and it *grows* with rows, so a single-cap read
  would have been more confidently wrong. Chat models have no analogue of this
  failure, so it does **not** generalise to the DeepSeek/GLM comparison.
- **Before asking whether a model can help, ask what the oracle looks like.**
  The coverage oracle is computable, so no model can beat it; the orientation
  oracle is lexical, so any model that helps is leaking. A task has room for a
  model only where the best achievable rule is neither computable nor a
  restatement of the label.


## MORE REASONING LIFTS THE LOOP TO THE RULE AND MAKES IDENTICAL SCOUTS LESS DIVERSE (2026-09-16, VPS/OpenBLAS, `runs/m7-effort-lt.parquet`, 150 cells / $2.17 / 5.2 h, pre-registered E1–E4 below — E1 and E2 FAIL, both resolved; E3 holds)

**The question.** The three-agent ablation found GLM near-deterministic at
the corpus's `low` selection effort. Is the corpus's "no arm beats the
rule" an artefact of thinking too little? Same three arms (`llm_pc`,
`fan_in_homog`, `fan_in_homog3`), same vendor, same budget, selection
calls at `high` (new `--selection-effort` flag, recorded per cell in
`reasoning_effort`; coordination calls were already `high`). n=50 per
arm, interleaved, four workers; 150/150 ok; drift audit CLEAN
(`window_overlap` 0.98, no trending block). Re-scored at 9 PC seeds,
clustered by design, both caps, three metrics. Reference arms are the
`low` cells of the 15 Sep sweep, and — for the loop — the 13 Sep
cross-vendor sweep as a second `low` day.

**Verdicts (design level, Welch 95 % CI, MDE in brackets):**

| contrast | 300 rows | 1500 rows | prediction | outcome |
|---|---|---|---|---|
| E1 distinct experiments, `fan_in_homog` high − low (cell) | −1.02 CI [−1.78, −0.26] | | > 0 | **FAILS** (opposite sign) |
| E1 distinct experiments, `fan_in_homog3` high − low (cell) | −2.52 CI [−3.26, −1.78] | | > 0 | **FAILS** (opposite sign) |
| E2 loop high − loop low (15 Sep), directed | **+0.029** [0.013] CI [+0.020, +0.038] | **+0.031** [0.020] CI [+0.016, +0.045] | tie | **FAILS** (resolved above) |
| E2 loop high − loop low (13 Sep), directed | **+0.032** [0.014] | **+0.028** [0.019] | | second `low` day agrees |
| E2 skeleton / core-20 | +0.024 R+ / +0.013 R+ | +0.021 R+ / +0.016 tie | | |
| E2 loop high − rule, directed | +0.004 [0.011] **tie** | −0.018 [0.017] R− | below | tie at the cap of record |
| E2 loop high − rule, skeleton | +0.001 tie | **+0.018** [0.013] R+ | | above the rule on the skeleton at 1500 |
| E3 `fan_in_homog3` − loop, both `high` | −0.146 [0.020] | −0.148 [0.022] | < 0 | holds |
| E3 `fan_in_homog3` − `fan_in_homog`, both `high` | −0.049 [0.024] | −0.056 [0.023] | ≤ 0 | holds (gap GROWS from −0.037 / −0.031) |
| ref `fan_in_homog` − loop, both `high` | −0.097 [0.016] | −0.092 [0.018] | | |
| ref `fan_in_homog` high − low | **+0.032** [0.018] | **+0.028** [0.019] | | the two-scout ensemble gains too |
| ref `fan_in_homog3` high − low | +0.020 [0.022] tie | +0.004 tie | | the three-scout one does not |

**Mechanism: coverage, again.** The `high` loop buys **28.6 distinct
variables of 30 against 25.3** (Δ +3.28, CI [+2.63, +3.93]; the two
`low` days read 25.2 and 25.3), one fewer light-source entry per cell,
and the same `osr`/baseline/repeat counts. The coverage law prices that
gap at +0.015 (300 rows) / +0.043 (1500) against the measured +0.029 /
+0.031: right sign, right order, the usual under/over on either side of
the fitted range. So thinking longer moves the loop TOWARD the coverage
rule — nearly full coverage — not past it: tie on directed at the cap of
record, still below at 1500, above only on the skeleton at 1500. The
two-scout ensemble gains +0.03 with +1.0 variable per cell (law +0.004 /
+0.013 — under-predicted; it also stops repeating whole experiments less
often, which the law does not price); the three-scout one gains nothing
because its scouts converge further (E1).

**E1's failure is a mechanism finding.** Longer reasoning makes identical
scouts MORE alike, not less: distinct experiments fall 22.2 → 21.2 and
19.7 → 17.2. Register §26's model — a chaotic branch point early in a long
trace — predicted the opposite for DeepSeek; on GLM at `high` the trace
converges on the model's canonical answer. Diversity from noise is not
something effort buys on this vendor.

**Confounders, checked before writing this ($0).** (1) *Day effect*: the
two independent `low` days agree to +0.003 / −0.002 (ties on every
metric) while the `high` day sits +0.03 above both — not a day. (2)
*Endpoint mix*: `low` cells touched Novita in 39–40/50 cells, `high` in
4/50, but within every sweep Novita-touched cells score identically
(0.399 vs 0.399; 0.425 vs 0.429). (3) *Fallback picks*: `low` 0.34–0.42
per cell vs `high` 0.28; `low` cells with ZERO fallbacks score 0.405 and
the `high` loop still beats them +0.023 [0.014] — fallbacks are at most a
quarter of the effect. (4) *Dose response within the `high` sweep*:
corr(tokens per call, distinct variables) = 0.00, corr(tokens, F1) =
+0.05 — effort acts as a regime switch, not a dial, which is consistent
with §32 (a 2.4x token drift within one regime moved nothing). A same-day
interleaved `low`/`high` loop pair (~$1) would be the cleanest form and
is optional; the two-day agreement is the evidence of record.

**Secondary metrics (loop, mean per cell):** output tokens per call 1,409
at `high` vs 75–130 at `low` (10–19x); wall 535 s vs 119 s; cost $0.016
vs $0.003 (5x). The whole sweep: $2.17.

**Consequences.** (1) "No LLM arm beats the coverage rule" STANDS at the
cap of record and on directed F1 at 1500; add "on the skeleton at 1500
rows the high-effort loop is +0.018 above it" as the first exception on
any metric on GLM. (2) The claim in yesterday's coauthor note — that more
reasoning would not lift the loop — was WRONG and is withdrawn (ninth
retraction; the note goes out corrected). What survives is narrower:
more reasoning buys coverage, and coverage is what the rule already
gives for free. (3) Every corpus contrast ran at `low`; absolute LLM-arm
F1 on GLM is a `low`-effort figure, and the paper should say the effort
setting is part of the configuration of record, like the row cap. (4) The
three-agent verdicts are effort-independent: the ensemble's loss to the
loop is −0.10 at both settings; the third scout's penalty grows with
effort. (5) DeepSeek's selection calls at `low` already emitted 2–11k
reasoning tokens (the vendor loosely honours the tier), so the GLM effort
gap is not evidence that DeepSeek's arms would move; that is a separate
$10 question, not bought.

---

## PRE-REGISTERED (2026-09-16, before launch): the reasoning-effort probe — does more thinking per selection call diversify near-deterministic scouts, and does it lift the loop? LT k=30, `glm-5.3-flash`, selection at `high`

**Why.** The three-agent ablation (below) found GLM at the corpus's
`low` selection effort near-deterministic: identical scouts make the same
first pick 96 % of the time and duplicate whole experiments (7.8 of 30 with
two scouts, 10.3 with three), which is why the three-scout ensemble loses
more than the coverage law predicts. A co-author's natural question is
whether the result is an artefact of thinking too little. The record says
more reasoning does not move the ceiling (DeepSeek's 2.4x reasoning drift
moved arm means +0.005 / +0.000, register §32; the WT blackboard's halving
moved −0.004; v4 Pro did not change the ordering), but no sweep has ever
run SELECTION at `high` on one vendor with a same-day `low` reference. This
buys that number.

**Design.** `runs/m7-effort-lt.parquet`. LT `standard`, k=30,
`openrouter/z-ai/glm-5.3-flash`, `--selection-effort high` (coordination
calls already run at `high`; the new flag reaches only the selection
calls and is recorded per cell in `reasoning_effort`), n=50 per arm, three
arms interleaved, four workers: `llm_pc`, `fan_in_homog`, `fan_in_homog3`.
150 cells. Reference arms are the same three at `low` from
`runs/m7-three-scouts-lt.parquet` (15 Sep, same vendor and price-pinned
endpoint order); that is a cross-sweep contrast one day apart, so the drift
probe runs on both files and any block that flags is reported beside the
verdict. Re-scored at 9 PC seeds, clustered by distinct design, both caps,
three metrics; the coverage rule re-scored on the same backend. Expected
cost: GLM at `high` emits 1.6–2.5k reasoning tokens per call against 0–163
at `low` (register §25), so roughly 10–20x the output tokens: about
$0.03–0.06 per cell, $5–10 total, 4–8 h on four workers.

**Predictions** (interval rules; design-level Welch 95 % CIs; each holds
or fails at each cap):

- **E1 (diversity)** More reasoning diversifies identical scouts: the
  three-scout ensemble at `high` reaches MORE distinct experiments per cell
  than at `low` (cell-level CI of the difference above zero; `low` mean
  19.7), and so does the two-scout ensemble (`low` mean 22.2).
- **E2 (ceiling)** The loop at `high` TIES the loop at `low` on directed F1
  at both caps (CI contains zero) and stays resolved below the coverage
  rule at both caps. *Falsified* if the `high` loop's CI against the `low`
  loop excludes zero on the positive side at either cap — that would be the
  first evidence in the corpus that thinking longer over the same prompt
  buys selection quality.
- **E3 (the ablation survives)** At `high`, `fan_in_homog3` − `llm_pc` is
  resolved below zero at both caps, and `fan_in_homog3` − `fan_in_homog` has
  a CI at or below zero at both caps. The T1 gap is expected to SHRINK in
  magnitude toward DeepSeek's two-scout figure as duplication falls; its
  size is reported, not predicted.
- **E4 (reported)** Reasoning tokens per selection call, fallback rate,
  first-pick agreement between scouts, wall and cost per cell, and the
  drift probe on both sweeps.

Decision rules key on intervals. E2 failing is the more interesting paper
and would change §6's claim that no arm we built beats the rule for
reasons other than knowledge; E1 failing would mean GLM's determinism is
not a function of trace length, which register §26's mechanism predicts it
is.

**Threats.** Cross-sweep reference (one day apart, same endpoint order;
drift probe on both). GLM's `high` may route to a different endpoint mix
than `low` under the price-pinned order; `providers_used` is recorded and
the contrast is reported per endpoint if the mix differs. DeepSeek-sized
grants as before; a conservation failure is a provisioning statement.

---

## THE THREE-AGENT ABLATION: A THIRD SCOUT BUYS LESS COVERAGE, NOT MORE, AND NO THREE-SCOUT ARM REACHES THE RULE (2026-09-16, VPS/OpenBLAS, `runs/m7-three-scouts-lt.parquet`, 300 cells / $0.95 / 2 h 56 min, pre-registered T1–T5 below — all five hold)

**The question.** A co-author asked whether the gain from a team would
become visible once there are more than two agents, on the reasoning that
the search space is what a team diversifies. The blind fan-in family was
generalised to n scouts (`scout_names`, `split_budget`,
`build_fan_in_graph(scout_c95s=...)`, `fan_in_agents(scout_budgets=...,
partition="variable")`; two-scout allocations byte-identical, tests pin
it) and run at LT k=30 on `glm-5.3-flash`, six arms interleaved, n=50 per
arm, four workers. 300/300 ok, zero errors, zero infeasible partitions.
Re-scored at 9 PC seeds, clustered by distinct design, at 300 and 1500 rows;
directed, skeleton and core-20. The coverage rule is re-scored on the same
backend (30 designs). Design-level MDEs 0.013–0.023.

**Verdicts, directed F1 (design level, Welch 95 % CI; MDE in brackets):**

| contrast | 300 rows | 1500 rows | prediction | holds |
|---|---|---|---|---|
| T1 `fan_in_homog3` − `fan_in_homog` | **−0.037** [0.016] CI [−0.049, −0.026] | **−0.031** [0.018] CI [−0.044, −0.019] | ≤ 0 | yes |
| T1 distinct variables, cell level | Δv = **−2.36** CI [−2.83, −1.89] | — | < 0 | yes |
| T2 `fan_in_varsplit3` − `fan_in_varsplit` | +0.005 [0.014] tie | +0.006 [0.021] tie | — | — |
| T2 distinct variables, cell level | Δv = −0.58 CI [−1.36, +0.20] | — | ≥ 0 (CI contains 0) | yes |
| T2 `fan_in_varsplit3` − rule | **−0.019** [0.015] | **−0.052** [0.022] | ≤ rule | yes |
| T3 `fan_in_homog3` − rule | **−0.162** [0.016] | **−0.170** [0.017] | not above | yes |
| T3 `fan_in_varsplit3` − rule (core-20) | +0.008 [0.014] tie | −0.011 [0.024] tie | not above | yes |
| T4 `fan_in_varsplit` − `team_varsplit` | −0.003 [0.013] tie | −0.005 [0.021] tie | tie | yes |
| T5 infeasible partitions | 0 / 50 | | reported | — |
| ref `fan_in_homog` − loop | **−0.100** [0.016] | **−0.090** [0.021] | | |
| ref `fan_in_homog3` − loop | **−0.137** [0.016] | **−0.121** [0.021] | | |
| ref `fan_in_varsplit3` − loop | +0.006 tie (core-20 **+0.017** [0.013], resolved) | −0.003 tie (skeleton **−0.022** [0.021]) | | |
| ref `team_varsplit` − loop | +0.004 tie | −0.005 tie | | |
| ref loop − rule | **−0.025** [0.016] | **−0.049** [0.023] | | |
| ref `fan_in_varsplit` − rule | **−0.023** [0.014] | **−0.058** [0.019] | | |

Skeleton agrees with directed on every row (T1 −0.042 / −0.038, T3 homog3
−0.169 / −0.151, varsplit3 − rule −0.017 / −0.025). Core-20 shrinks T1 to
−0.016 / −0.009 (resolved / tie) because the apparatus edges carry most of
the ensemble's loss, and puts `fan_in_varsplit3` a resolved **+0.017**
above the loop at 300 rows — the only positive resolved contrast in the
sweep, on one metric at one cap, and still a tie against the rule (+0.008).

**What the answer is.** Adding a scout to the ensemble makes it *worse*:
2.4 fewer distinct variables and −0.03 to −0.04 F1 at either cap, on top of
the two-scout ensemble's −0.09 to −0.10 against the loop. Adding a scout to
the variable split changes nothing: variables tie, F1 ties at both caps,
and both splits sit resolved below the rule on directed F1 (−0.02 / −0.05).
No arm with three agents resolves above the rule on any metric at any cap
(T3). The negotiated split and the blind split are indistinguishable (T4),
so `team_varsplit`'s contest over disjoint pools buys nothing — the
partition is the whole arm. More agents diversify the search space only in
the sense that the pool is dealt into more hands; the plateau is the same.

**Why the ensemble loses more with three (mechanism, $0).** GLM at `low`
effort is near-deterministic: identical scouts given the same menu make
the same first pick 96 % of the time and duplicate whole *experiments*, not
just variables — 7.8 of 30 buys are duplicates with two scouts (22.2 distinct
experiments) and 10.3 with three (19.7). The coverage law (0.0045 per
distinct variable at 300 rows) predicts only −0.011 for T1's −2.36-variable
gap against the measured −0.037. The law was fitted on arms that always
reached 30 distinct experiments and priced a lost variable; a lost
experiment also loses rows and a regime, which the law does not price. On
DeepSeek the two-scout ensemble reached 25–27 distinct experiments; GLM's
determinism is what makes the three-scout loss legible on a vendor where
the two-scout topology contrasts did not resolve at the cap of record (13
Sep). Note the ensemble's `n_selection_fallbacks` 0.6–0.7 per cell (loop
0.4, splits 0.4): the 1–3 % `rng.choice` rate biases *toward* diversity,
so it understates the duplication.

**Secondary metrics (median per cell):** calls 30 (loop) / 31 (fan-in) /
35 (`team_varsplit`); wall 96 s / 128 s (homog) / 98 s (homog3) / 86 s /
83 s / 153 s; output tokens 2.2k / 3.5k / 2.7k / 2.2k / 1.9k / 5.7k; cost
$0.003 / $0.004 / $0.004 / $0.002 / $0.002 / $0.004. A three-way split is
the cheapest LLM arm in the sweep. The whole sweep cost less than eight
DeepSeek cells.

**Drift.** Interleaved; `window_overlap` 1.0 for every arm pair, so no
between-arm exposure; one of six per-arm blocks flags on the
reasoning-per-call probe, within the corpus's rate (register §32).

**Consequences.** (1) The co-author's hypothesis is answered in the
negative on the only family that generalises without a design decision:
the count of agents is not a lever on this task. (2) The coverage law is a
topology law at fixed experiment coverage; once an arm loses distinct
experiments it under-predicts, which is the same limit that excluded the
feedback arms. (3) A DeepSeek replication (~$10) was to be bought only if
diversification showed something; it did not, so it is not bought. (4) In
the paper this is one sentence in §6.3 and a row in S7; the table above is
the record.

---

## PRE-REGISTERED (2026-09-15, before launch): the three-agent ablation — does diversifying the search space pay once there are more than two scouts? LT k=30, `glm-5.3-flash`

**Why.** A co-author asked whether the corpus holds any arm with more than
two agents, on the reasoning that if the gain from a team is search-space
diversity, it should become visible as the count grows. It does not: every
multi-agent arm to date is two scouts (plus an aggregator measured inert),
hard-wired in the delegation graph, the spec, the calibration, the record
and the reconcile prompt. This run adds a third scout to the BLIND fan-in
family, the one that generalises without a design decision (`team`'s
negotiation is pairwise with an A-wins-ties rule and stays so).
Implemented as `fan_in_agents(scout_budgets=...)` with lettered nodes
(`scout_c`), `build_fan_in_graph(scout_c95s=...)` forwarding `1.5·a95/n`
per scout so the reconcile call stays inside P2's window at any n, and
`partition="variable"` dealing the menu's variables into n disjoint pools
with no negotiation. Two-scout allocations are byte-identical to before
(tests pin it).

**Design.** `runs/m7-three-scouts-lt.parquet`. LT `standard`, k=30,
`openrouter/z-ai/glm-5.3-flash` (price-pinned order, GMICloud first), n=50
per arm, six arms interleaved in one sweep, four workers: `llm_pc` (loop
control), `fan_in_homog` (ensemble, 2), `fan_in_homog3` (ensemble, 3),
`fan_in_varsplit` (blind variable split, 2), `fan_in_varsplit3` (blind
variable split, 3), `team_varsplit` (the paper's negotiated arm, the bridge).
The coverage rule needs no LLM and is re-scored on the same backend. Re-scored
at 9 PC seeds, clustered by distinct design, at 300 and 1500 rows; directed,
skeleton and core-20. 300 cells; at the 13 Sep GLM prices ($0.0025–0.0031
per cell, 106–158 s median wall) about $1 and three hours.

GLM was chosen to save money, with the caveat the cross-vendor run
established: at the cap of record NONE of the two-scout topology contrasts
resolved on GLM (its coverage gaps are smaller), and they replicated only at
1500 rows. A tie at 300 rows is therefore expected rather than informative;
the 1500-row scoring is the one that can move, and a DeepSeek replication
(~$10) is the follow-up if it does.

**Predictions, from the coverage law** (rate × gap; each scout of n holds
k/n, so an ensemble duplicates more coverage as n grows, and a variable split
removes cross-scout duplication but cannot cross the coverage plateau):

- **T1** `fan_in_homog3` buys FEWER distinct variables than `fan_in_homog`
  (cell mean, 95 % CI of the difference below zero) and scores at or below it
  on directed F1 at both caps (CI contains zero or lies below). *Falsified*
  if the CI excludes zero on the positive side at either cap.
- **T2** `fan_in_varsplit3` buys at least as many distinct variables as
  `fan_in_varsplit` (CI contains zero or lies above) and scores no higher
  than the coverage rule at either cap (CI of arm − rule contains zero or
  lies below).
- **T3** No three-scout arm resolves above the rule at either cap. *This is
  the headline test of the co-author's hypothesis*: falsified if either
  three-scout arm's CI against the rule excludes zero on the positive side.
- **T4** The blind two-scout split ties the negotiated one:
  `fan_in_varsplit` − `team_varsplit` CI contains zero at both caps (the
  negotiation over disjoint pools contests nothing, so it should buy
  nothing).
- **T5** Reported, not predicted: the fraction of `fan_in_varsplit3` cells
  that raise on partition infeasibility (a pool at or below its budget). The
  mock dry run found none at k=30 on the live menu; the real rate is
  recorded from `status`.

Decision rules are keyed on intervals, never on a significance threshold
(the 2 Sep lesson). Every outcome is reported. T3 failing is a better paper
than T3 holding, and would be the first arm above the rule.

**Threats.** Same-sweep, interleaved arms guard against reasoning drift
(§32). GLM falls back to `rng.choice` on 1–3 % of picks (13 Sep); reported
per arm. Three-scout arms run under DeepSeek-sized grants as the 13 Sep GLM
run did (calibration is vendor-specific, the mechanism is not); conservation
is reported but a failure there is a provisioning statement. The variable
partition is LT-only. n=50 at GLM's spread resolves about 0.010 at the
design level.

---

## PRE-REGISTERED (2026-09-11, before launch): the adaptive-feedback arm on the wind tunnel

`adaptive_feedback` vs a same-sweep `llm_pc` control, WT `standard`, k=14 and
k=21, n=50 per arm per budget, interleaved (200 cells), flash-0731, VPS. The
feedback summary's menu→variable mapping was verified against
`wt_menu_taxonomy` before launch (28 of 28 entries). Analysis as for the LT
run: re-scored at 9 PC seeds on one machine at 300 and 1500 rows, clustered
by distinct design, unequal-n bound; purchases scored on the WT oracle
marginal-gain scale (`oracle-probe-wt-context.parquet`).

Predictions, written before any cell ran:

- **P1 (oracle scale).** The feedback arm's purchases sit above the
  same-sweep loop's at both budgets. On WT the loop already beats random on
  this scale (27–28% of the random→oracle range at k=14/21), so the
  prediction is that feedback STACKS on it, not merely that it clears random.
- **P2 (vs the rule).** The arm does NOT resolve above `wt_coverage_max` at
  either budget; at k=21, where the rule beats the loop (−0.026 R−), the arm
  sits at or below the rule. Same outcome as LT.
- **P3 (vs the same-sweep loop, the interval prediction).** Point prediction
  **+0.012 at k=14 and +0.010 at k=21** on directed F1 at 300 rows — LT's
  +0.027 scaled by WT's ~2.2× effect compression. Decision rule keyed on the
  interval, not a threshold (register §-lesson from the WT k=21
  confirmation): supported if the 95% CI contains the prediction and
  excludes zero; consistent-but-underpowered if it contains both; refuted if
  it excludes the prediction. At n=50 the bound is ~0.022–0.028, so a
  RESOLVED result is not expected and its absence is not a failure.
- **Also reported, not predicted:** the fallback rate (LT: 1.8% of picks),
  tokens per call vs the loop (LT: cheaper), and the 1500-row reading.

**SCORED 2026-09-12 — next section. P1 refuted at both budgets (reversed),
P2 held, P3 refuted at k=14 and undecided at k=21.**

---

## TELLING THE MODEL WAS NOT ENOUGH (2026-09-12, VPS/OpenBLAS, `runs/m7-adaptive-wt2.parquet`): the second WT feedback run, summariser naming the removed sensors

Pre-registered (section "…re-run with the summariser told what PC
dropped"). 200/200 ok, $8.44, same design as 11 Sep; re-scored at 9 seeds
at 300 and 1500 rows (`runs/rescored-adaptive-wt2-rows{300,1500}*`),
design-clustered (50 distinct designs per arm per budget again).

**M (mechanism, primary) FAILS.** With the line "Variables REMOVED from the
estimate as near-duplicates of another sensor (no edge can reach them, and
a setting that only affects one of them cannot be connected either):
pressure_downwind, pressure_ambient, pressure_intake" in every prompt
after the first feedback round, the arm bought `osr_ambient` in **90% /
98%** of cells (loop 26% / 74%), `osr_downwind` 72% / 100% (16% / 84%),
`osr_intake` 80% / 100% (12% / 42%). Unchanged from 11 Sep (78% / 100%).
The model does not make the `osr_ambient → pressure_ambient` inference
from the line, or makes it and buys anyway; `osr_ambient` still sat in
the "no edge has reached yet" list, and that list is what it acts on.

**The arm is a replicate of itself.** Arm run 2 − arm run 1: +0.002 /
+0.003 at 300 rows, +0.003 / −0.005 at 1500 — the tightest cross-day
agreement of any arm in the corpus, because the feedback makes its buy
nearly deterministic (the same poison pill and the same coverage-shaped
set every time). The loop moved −0.020 / −0.015 between days (ties).

**Predictions scored, 300 rows:**

| | k=14 | k=21 |
|---|---|---|
| P1′ purchases vs loop on the oracle scale (×10⁻³) | 0.1 vs 3.0, −2.9 [0.8] **refuted** (and below random, −0.9 [0.7]) | 0.9 vs 1.8, −0.9 [0.4] **refuted**; random tie |
| P2′ not above the rule | −0.028 [0.018] R− **held** | −0.020 [0.013] R− **held** |
| P3′ vs same-sweep loop (pred. 0.000 / +0.010) | 0.214 vs 0.241, **−0.027** [0.020], CI [−0.042, −0.013] **refuted** | 0.269 vs 0.249, **+0.021** [0.019] R+, CI [+0.007, +0.034] **supported** |

The k=21 "support" is the loop's day, not the arm's: the arm scored 0.267
on 11 Sep and 0.269 today; the loop scored 0.264 and 0.249. Skeleton:
tie at both budgets. At 1500 rows the pattern of 12 Sep repeats — tie at
k=14 (+0.017 [0.020]), +0.041 [0.020] R+ at k=21, tie with the rule at
both — for the reason already established (the loop's entries lose value
with rows; the arm reaches the rule and no further).

**What it adds to §36.** A practitioner cannot fix this by disclosure.
Naming the removed sensors, stating the implication in one sentence, and
leaving the entry in the candidate list changes the buy rate by zero
points. And the exclusion cannot be keyed on the estimator's drops either
(run 3, killed: nothing is dropped at feedback time). What is left is the
design itself: coverage-shaped feedback nominates every unbought variable
and overrides the model's prior, which was right about `osr_ambient` on
WT and wrong about the apparatus settings on LT. A feedback that could
tell the two apart has to report what each experiment CHANGED, not what
the estimate has not connected — the "what varied" arm, still unbuilt.

---

## THE CROSS-VENDOR REPLICATION ON `glm-5.3-flash` (2026-09-13, VPS/OpenBLAS, `runs/xv-glm-lt.parquet`, `runs/xv-glm-wt.parquet`): the topology contrasts are a coverage effect whose size is set by the estimator's cap and the model's coverage gap, not by the vendor — and the `shared_blackboard` k=6 control replicates

Pre-registered the night before (section below). 300 cells / $0.48, 0
errors; LT k=30 × {`llm_pc`, `team`, `team_varsplit`, `one_shot`} × n=50
and WT k=14 × {`llm_pc`, `team`} × n=50, interleaved, four workers,
`openrouter/z-ai/glm-5.3-flash` on GMICloud with rotation to Novita
(132/200 LT cells touched both; both probed fp8 that evening, register
§38). Re-scored at 9 PC seeds at 300 and 1500 rows
(`runs/rescored-xv-glm-{lt,wt}-rows{300,1500}*`); DeepSeek's reference
estimates below are the design-level values from
`runs/rescored-vps-rows{300,1500}` (the `m7-varsplit` sweep for C1/C2/C5,
`m7-p2` for C3), not the cell-level numbers in the pre-registration, so
both vendors are scored the same way. MDEs and CIs are GLM's own.

**Vendor facts first, because they are part of what is replicated.** GLM
emits **75 output tokens per selection call** at the pipeline's `low`
effort (DeepSeek flash-0731: ~2,200) and ~1,170 per negotiate call at
`high` (DeepSeek: ~4,100); cells cost $0.0025–0.0031 (LT) and $0.0005–0.0008
(WT), 6–8x cheaper than DeepSeek. **1.1–1.5 % of LT picks and 3.1 % of WT
loop picks fell back to `rng.choice`** (DeepSeek loop: 0; the feedback arm:
1.8 %) — no truncation (`n_claim_truncated` 0), so these are off-menu or
empty answers; a bias against every GLM arm equally, reported not
corrected. Drift audit clean (residual r = +0.11 LT, −0.11 WT, thresholds
0.21 / 0.31). `one_shot` gave **44 distinct designs from 50 cells**
(DeepSeek: 6 from 30) — GLM's single call is not a canonical answer.

### The verdicts, design-clustered, 9 seeds

Interval rule as pre-registered: *replicates* if GLM's 95 % CI excludes
zero on DeepSeek's side; *consistent* if it contains DeepSeek's estimate
and zero; *fails* if it excludes DeepSeek's estimate.

| contrast | cap | GLM Δ [MDE] verdict, 95 % CI | DeepSeek Δ (design-level) | rule |
|---|---|---|---|---|
| C1 `team` − `llm_pc`, LT k=30 | 300 | −0.009 [0.017] tie, [−0.021, +0.004] | −0.051 R− | **fails** |
| | 1500 | **−0.035 [0.021] R−**, [−0.049, −0.020] | −0.049 R− | **replicates** |
| C2 `team_varsplit` − `team`, LT k=30 | 300 | +0.007 [0.016] tie, [−0.004, +0.019] | +0.044 R+ | **fails** |
| | 1500 | **+0.029 [0.020] R+**, [+0.015, +0.043] | +0.061 R+ | **replicates** |
| C3 `one_shot` − `llm_pc`, LT k=30 | 300 | −0.005 [0.022] tie, [−0.021, +0.011] | +0.005 tie | consistent |
| | 1500 | −0.037 [0.028] R−, [−0.057, −0.016] | +0.040 R+ | **fails (sign)** |
| C5 `team` − `llm_pc`, WT k=14 | 300 | +0.006 [0.019] tie, [−0.008, +0.019] | −0.022 tie | fails vs the estimate; both vendors tie |
| | 1500 | +0.003 [0.021] tie | −0.002 tie | consistent |
| C4 any GLM arm above the rule, LT k=30 | 300 | all four **resolved below** (−0.028 to −0.036; rule 0.424) | — | **holds** |
| | 1500 | all four resolved below (−0.047 to −0.083; rule 0.447) | — | **holds** |
| C6 `team` certified ≥ 67 % | — | **150/150 = 100 %** (LT and WT) | WT 67 % | **holds** |

Skeleton F1 gives the same rows (C1/C2 replicate at 1500 only, C3 fails
at 1500, C5 tie), with one addition: on the skeleton C3 replicates at 1500
(both vendors below or tied). Core-20: `one_shot` is **resolved ABOVE the
loop on both vendors at both caps** (GLM +0.045 / +0.034; DeepSeek −0.007
tie at 300, +0.042 at 1500) and above the rule at 300 (+0.038, resolved)
— GLM's single call buys apparatus settings (`t_ir_*`, `t_vis_*` mid, 94 %
of cells) and 9.1 strong-light entries against the loop's 14.6, which is
the oracle's own preference (results doc "WHAT THE HEADROOM IS"); it pays
on the core edges and loses on the 18 apparatus source edges it covers
least (21.2 distinct variables vs the loop's 25.2).

### Why it fails at 300 and replicates at 1500: the two-factor model, with a cap-specific rate

`predicted gain = coverage exchange rate × variables recovered`
(`analyze_headroom.py`, first used for the WT `team_varsplit` prediction).
Re-fitting the rate on the single-backend re-score at each cap
(LLM-free arms, budget as a fixed effect): **LT 0.0045 ± 0.0003 per
distinct variable at 300 rows, 0.0131 ± 0.0004 at 1500** — a variable is
worth 2.9x more once the estimator has enough rows to use it (WT 0.0111 →
0.0093, flat). Variable gaps per arm (cell level, ± 95 %):

| gap | GLM | DeepSeek (`m7-varsplit`) |
|---|---|---|
| `team` − `llm_pc`, LT k=30 | −2.82 ± 0.61 | −4.80 ± 0.74 |
| `team_varsplit` − `team`, LT k=30 | +2.44 ± 0.67 | +5.47 ± 0.78 |
| `team` − `llm_pc`, WT k=14 | −0.20 ± 0.41 | — |

Predicted vs measured (design-level, directed F1):

| contrast | cap | predicted | measured | in CI? |
|---|---|---|---|---|
| GLM C1 | 300 | −0.013 | −0.009 | yes |
| GLM C1 | 1500 | −0.037 | −0.035 | yes |
| GLM C2 | 300 | +0.011 | +0.007 | yes |
| GLM C2 | 1500 | +0.032 | +0.029 | yes |
| GLM C5 | 300 / 1500 | −0.002 / −0.002 | +0.006 / +0.003 | yes / yes |
| DeepSeek C1 | 300 / 1500 | −0.022 / −0.063 | −0.051 / −0.049 | no / on the bound |
| DeepSeek C2 | 300 / 1500 | +0.025 / +0.072 | +0.044 / +0.061 | no / yes |

**Six of six GLM predictions land inside the measured CI, at both caps.**
DeepSeek's two 300-row misses are the residual already reported in M7
Phase 1 (about a third of `team`'s deficit is coordination, not
redundancy); at 1500 rows coverage accounts for all of it on both vendors.
**Correction (2026-09-13, while drawing the paper's Fig. 3 from the
unrounded intervals):** DeepSeek C1 at 1500 rows is predicted −0.0629
against a lower bound of −0.0628 — on the boundary, not inside; and the
pre-registered WT k=14 point (+0.010 predicted, −0.000 measured) IS
inside its ±0.016 interval, a miss on the point estimate only. Full
record under the interval rule over eleven predictions: **8 inside, 1 on
the bound, 2 outside** (DeepSeek LT k=30 at 300 rows, both contrasts).
So the non-replication at the cap of record is not a vendor disagreement:
GLM's loop covers fewer variables (25.2 vs 27.5), its `team` gives up
fewer (−2.8 vs −4.8) and its `team_varsplit` recovers fewer (+2.4 vs
+5.5), and at 0.0045 per variable those gaps are 0.01 — inside a 0.017
MDE. At 1500 rows the same gaps are worth 0.03 and resolve, in DeepSeek's
direction, at 60–70 % of DeepSeek's magnitude. Model record for the
two-factor model over eleven predictions: **8 inside the interval, 1 on
its bound, 2 outside** (see the correction above; on point estimates the
pre-registered WT k=14 zero is a third miss).

### What the paper says now

1. **"Topology is at least as large a lever as model choice" is withdrawn
   as stated.** The topology contrasts are coverage contrasts; their size
   is `rate(cap) × gap(model)`. Model choice sets the gap, the estimator
   sets the rate, and at the cap of record a cheaper model with a smaller
   gap shows no topology effect at all. State the result as "where a
   topology changes what gets bought, its effect is predictable from how
   much it changes coverage, on two vendors at two caps" — and report the
   cap-of-record ties on GLM in the same table as the DeepSeek verdicts.
2. **Breadth-beats-depth, rule-beats-every-arm and rule-beats-random are
   vendor-independent** (C4 at both caps, all four arms resolved below the
   rule; the rule's lead over the loop on GLM at 300 rows, −0.028, is
   larger than on DeepSeek, −0.001).
3. **The record claim survives on a second vendor** at the cap of record
   (C3 tie) and is a **cap-and-vendor-sensitive** directed-F1 verdict at
   1500 (DeepSeek +0.040, GLM −0.037). The skeleton and core-20 agree
   across vendors; the directed disagreement is orientation on the 18
   apparatus edges `one_shot` covers least. Say "ties at the cap of record
   on both vendors; the 1500-row directed verdict flips sign with the
   vendor".
4. **H-C on a second vendor: 100 %.** The grant was sized on DeepSeek's
   reasoning (register §33); GLM negotiates at 28 % of the tokens, so the
   same grant certifies every cell. Report it as: the conservation
   mechanism is vendor-independent, the calibration is not — a grant
   sized for one model is loose on a cheaper one and would be tight on a
   dearer one.
5. **A cheap replication is not a weak one.** $0.48 for 300 cells with
   n=50 per arm; the MDEs (0.016–0.022) are tighter than DeepSeek's n=30.
   Reasoning length as a variance multiplier (register §26) cuts the other
   way for a short-reasoning model.

### The `shared_blackboard` k=6 control (`runs/m7-blackboard-k6-control.parquet`, DeepSeek flash-0731, 60 cells / $0.11)

Same sweep, same day, n=30 each, re-scored at 9 seeds:

| cap | blackboard − loop | 30 Aug (design-level) | rule |
|---|---|---|---|
| 300 | **−0.055 [0.024] R−**, CI [−0.072, −0.038] | −0.058 R− | **replicates** |
| 1500 | **−0.043 [0.028] R−**, CI [−0.063, −0.023] | −0.047 R− | **replicates** |

Skeleton −0.028 / −0.028 (300 resolved, 1500 on the bound), core-20
−0.041 / −0.039 (both resolved). The one remaining n=30 LT verdict the
text leaned on now has its second-day re-run (§35's rule); the sentence
stays. Blackboard cells cost 1.17x the loop's tokens at k=6 (15,581 vs
13,296 output tokens) for −0.05 F1.

---

## THE CO-AUTHOR'S RING IS THE BEST ARM AT THE CAP OF RECORD AND THE WORST LLM ARM AT 1500 ROWS (2026-09-14, VPS/OpenBLAS, `runs/m7-blackboard-feedback-lt.parquet`, 120 cells / $12.89, pre-registered below)

**What ran.** `blackboard_feedback` — two role voices alternating over one
shared record AND one shared PC estimate of the pooled data, recomputed every
5 purchases (`shared_blackboard_agents(feedback_interval=5)`) — against
same-sweep `shared_blackboard`, `adaptive_feedback` and `llm_pc`. LT k=30,
DeepSeek `flash-0731`, n=30 per arm, four arms interleaved, four workers,
3.8 h, 120/120 ok, 0 PC degeneracies, drift audit CLEAN (arms overlap in
time 0.99, residual r −0.048). Re-scored at 9 PC seeds, design-clustered
(30 distinct designs per arm), at 300 and 1500 rows. The coverage rule is
the `rescored-vps` designs at the same cap (0.4243 / 0.4475).

**Arm means, design level (directed / skeleton / core-20):**

| arm | 300 rows | 1500 rows | distinct variables | strong light buys | `osr` buys | repeated variables | tokens/cell |
|---|---|---|---|---|---|---|---|
| loop | 0.419 / 0.469 / 0.221 | 0.411 / 0.525 / 0.221 | 27.8 | 2.4 | 3.7 | 2.2 | 101k |
| shared blackboard | 0.431 / 0.489 / 0.229 | 0.404 / 0.498 / 0.235 | 27.1 | 1.3 | 4.0 | 2.9 | 119k |
| coverage feedback | 0.435 / 0.488 / 0.219 | **0.442** / **0.546** / **0.250** | 26.4 | 1.7 | 5.6 | 3.6 | 95k |
| **ring** (`blackboard_feedback`) | **0.437** / **0.500** / 0.222 | 0.396 / 0.510 / 0.239 | **25.0** | 1.2 | 5.9 | 5.0 | 104k |
| coverage rule | 0.424 / 0.474 / 0.218 | 0.447 / 0.526 / 0.249 | 30 | 0 | — | 0 | 0 |

**The pre-registered verdicts** (directed F1 unless stated; 95 % Welch CI;
MDE = 2.8·pooled sd·√(1/n_a+1/n_b)):

- **B1 (ring − rule ≤ 0).** 300 rows: **+0.0131 [MDE 0.0138], CI [+0.003,
  +0.023]** — the CI excludes zero on the positive side, so **B1 FAILS by the
  registered rule** at the cap of record; under the pillar's 2.8σ bar it is
  a tie by 0.0007, and on the skeleton it is **resolved above the rule
  (+0.027, MDE 0.019)**. Core-20 tie (+0.004). 1500 rows: **−0.052 [0.019],
  resolved below** — **B1 HOLDS**, and the ring is the lowest LLM arm at that
  cap. Both are reported; the registered rule was the interval, so the
  record is one fail (300) and one hold (1500).
- **B2 (feedback additive over topology).** 300: ring − blackboard +0.006
  [−0.007, +0.019] contains feedback − loop (+0.016): **holds**. 1500: −0.008
  [−0.026, +0.010] does NOT contain +0.031: **fails** — at 1500 rows the
  feedback that lifts the loop by +0.031 lifts the blackboard by nothing.
- **B3 (topology cost additive over feedback).** 300: ring − feedback +0.003
  [−0.007, +0.012] contains blackboard − loop (+0.012): **holds** (on the
  bound). 1500: **−0.046 [−0.061, −0.031]** does not contain −0.007:
  **fails** — the ring pays a topology cost the plain blackboard does not.
- **B4 (ring buys ≥ feedback's distinct variables).** **Fails, resolved:**
  25.0 vs 26.4 (−1.4, MDE 0.8); the ring also buys 2.8 fewer than the loop.
  Two voices reading one coverage summary do NOT raise coverage; they
  converge on depth (5.0 repeated variables vs 2.2).

**What the ring buys differently** (cell level, per 30 picks): fewer strong
light-source experiments than the loop (1.2 vs 2.4), fewer strong entries of
any kind (14.6 vs 17.5), more `osr` settings (5.9 vs 3.7), more repeats of a
variable already bought (5.0 vs 2.2). That composition is why it wins at 300
rows and loses at 1500: fewer strong pooled regimes is the mechanism of
"WHY STRONG INTERVENTIONS HURT", and depth on sensor settings is the shape
of the 300-row oracle; but the coverage exchange rate nearly triples at 1500
(0.0045 → 0.0131 per variable) and 2.8 fewer distinct variables than the
loop then costs more than the strength mix returns.

**The coverage law does NOT cover this arm, and the paper must say so.**
Rate × gap for its three contrasts: ring − loop predicted −0.013 / −0.037,
measured **+0.018 [+0.009, +0.028] / −0.015 [−0.030, +0.001]** (outside,
outside); ring − feedback −0.006 / −0.018, measured +0.003 [−0.007, +0.012]
/ **−0.046 [−0.061, −0.031]** (inside, outside); ring − blackboard −0.009 /
−0.027, measured +0.006 [−0.007, +0.019] / −0.008 [−0.026, +0.010] (inside,
outside by 0.001). **2 of 6 inside.** The law was fitted on LLM-free arms
that differ in coverage only, and every prediction in the paper's Table 4
is a topology contrast between arms with the same feedback (none). A
feedback signal changes the strength mix and the repeat rate as well as
the coverage, and the law has no term for either. Scope sentence for the
paper: *the law predicts topology contrasts at fixed information; it does
not predict what a feedback signal does, because feedback changes what is
bought along more than one axis.* The eleven-prediction record in Table 4
is unchanged; these six are not topology contrasts and are not added to it.

**Replications inside the sweep.** coverage feedback − loop: +0.016 [0.011]
at 300 (12 Sep: +0.012), **+0.031 [0.018] at 1500** (12 Sep: +0.032) —
replicates a third time. coverage feedback − rule: +0.010 [0.011] at 300
(CI excludes zero, p = 0.011; 9 Sep read +0.008), −0.006 tie at 1500, and
**+0.020 resolved above the rule on the skeleton at 1500** — the first arm
resolved above the rule on any metric at the high cap; directed and core-20
tie. blackboard − loop: +0.012 tie at 300, −0.007 tie at 1500 (30 Aug: −0.019
resolved at 300; the middle-budget blackboard loss did not replicate on this
day — third same-day re-run to move a resolved n=30 verdict to a tie).

**For the co-authors, in one sentence.** The design they proposed is the best
arm we have at the cap of record and edges the ten-line rule there
(resolved on the skeleton, on the bound on directed), and it is the worst
LLM arm at 1500 rows, 0.05 below the rule; the single-agent feedback loop is
at least as good at both caps for fewer tokens, so real-time sharing between
two agents added nothing the estimate-in-the-prompt had not already added —
and at the higher cap it subtracted.

**Fallbacks.** ring 0.23 random picks per 30 calls (0.8 %), coverage
feedback 0.83 (2.8 %), loop 0.03, blackboard 0. Biases against the feedback
arms; not corrected.

### Pre-registration: which composition shift carries the ring's 1500-row loss (2026-09-14 evening, $0, `runs/ring-probe-*.parquet`)

**Question.** The ring loses to the loop by −0.015 and to the rule by
−0.052 at 1500 rows while buying a different mix, not a worse order (it is
strictly sequential; every pick sees the whole shared record). Which
component of the mix carries the loss? Cell-level profiling of the same
sweep (this evening) adds one fact the table above omits: the ring drops
the observational entry `uniform_reference` in **28 of 30** cells (loop:
0 of 30). The other shifts, per cell vs the loop: −1.2 strong light-source
entries (`red`/`green`/`blue` `_strong`), +2.2 `osr` entries, +2.8
second-strength entries of an already-bought variable.

**Method** (register §36's rule: test an entry by ADDING it to fixed
designs, never by swapping). Four probes, every design re-scored with
`rescore.py` at 9 PC seeds, `pc_alpha` 0.05, both caps, one backend
(Accelerate), joined on `design_key` to the existing baselines in
`rescored-bbfb-lt-rows{300,1500}-bykey.parquet`. The added entry goes LAST
in the buy order (the 31st purchase), matching the §36 probe.

- **P-osr** — to each of the 30 LOOP designs, add the first of
  `osr_angle_2_mid, osr_c_weak, osr_angle_1_mid, osr_c_mid, osr_angle_1_weak`
  (the ring's largest `osr` over-buys, in that order) that the design lacks.
- **P-repeat** — to each LOOP design, add the first of
  `diode_vis_3_mid, t_vis_2_mid, t_vis_1_mid, diode_vis_1_mid` whose
  VARIABLE the design already covers at another strength and whose entry it
  lacks (a second-strength repeat, the ring's other over-buy).
- **P-ref** — to each of the 28 RING designs lacking it, add
  `uniform_reference`.
- **P-strong** — to each RING design, add the first of
  `red_strong, blue_strong, green_strong` that it lacks (the light-source
  entries the ring under-buys).

**Predictions** (directed F1, ΔF1 = probe − its own baseline, paired over
designs, 95 % CI; "resolved" = |mean| > MDE of the paired difference):

- **H1 (osr is inert-to-harmful):** P-osr ≤ 0 at both caps; the LT oracle
  ranks `osr` last, and the law predicts +0.0045/+0.0131 for a NEW variable,
  which an `osr` entry usually is not here. FALSIFIED if P-osr resolves
  above +0.005 at either cap.
- **H2 (a repeat buys nothing):** |P-repeat| < MDE at 300 rows (no new
  variable, so the law says zero) and ≤ 0 at 1500 (one more pooled regime
  with no new variable). FALSIFIED if P-repeat resolves above zero at 1500.
- **H3 (the dropped reference is the carrier at 1500):** P-ref > 0 at
  1500, resolved, with a point estimate ≥ +0.015 (the ring − loop gap);
  at 300 rows undecided either way. FALSIFIED if P-ref ≤ 0 at 1500 or
  resolves below +0.005 — then the reference is not the carrier and the
  loss sits in the `osr`/repeat shifts (H1/H2).
- **H4 (fewer strong light is a gain, not the loss):** P-strong < 0 at
  1500 (the pooled-regime harm of "WHY STRONG INTERVENTIONS HURT"), so the
  ring's under-buying of strong light OFFSETS part of its loss rather than
  causing it. FALSIFIED if P-strong ≥ 0 at 1500.

**Accounting rule, stated before the numbers.** The per-entry effects times
the ring's per-cell excess counts (+2.2 `osr`, +2.8 repeats, −0.93
reference, −1.2 strong light) are summed and compared with the measured
ring − loop of −0.015 at 1500 / +0.018 at 300. A component is "the carrier"
if it alone accounts for more than half of the gap at 1500; if no single
term does, the sentence in the paper stays "a composition shift" and names
the two largest terms. Effects are additive only to first order, and the
probe adds a 31st entry to a 30-entry design, so the sum is a first-order
estimate, not a decomposition.

**RESULT (same evening, `runs/ring-probe-rows{300,1500}{,-bykey}.parquet`,
110 designs × 9 seeds × 2 caps, Accelerate, $0). One entry carries it:
the observational baseline.** Paired ΔF1 = probe − own baseline (directed /
skeleton / core-20; R = resolved against the paired MDE):

| probe | n | 300 rows | 1500 rows |
|---|---|---|---|
| P-osr (loop + `osr`) | 30 | −0.007 / −0.005 / −0.007, all ties | +0.004 / +0.002 / +0.007, all ties |
| P-repeat (loop + second strength) | 27 | −0.002 / +0.001 / +0.000, ties | +0.006 / −0.002 / +0.012, ties |
| **P-ref (ring + `uniform_reference`)** | 28 | −0.005 tie / **−0.018 R** / +0.003 tie | **+0.054 R [+0.045, +0.062] / +0.035 R / +0.019 R** |
| P-strong (ring + strong light) | 25 | −0.001 tie / **−0.016 R** / +0.001 tie | +0.008 tie / **−0.020 R** / +0.003 tie |

- **H3 HOLDS, and it is the whole story.** Adding the reference back to the
  ring's designs recovers +0.054 at 1500 rows — more than the ring − rule
  gap (−0.052) and 3.6× the ring − loop gap (−0.015). Accounting: −0.93
  reference/cell × +0.054 = **−0.050**, against the other three terms
  summed at |0.02| or less. At 300 rows the same addition is neutral on
  directed and *costs* 0.018 on the skeleton — which is why the ring WINS
  at the cap of record: dropping the baseline is free-to-good at 300 and
  ruinous at 1500. Same shape as WT's `osr_ambient` (§36): one entry whose
  price flips with the row cap.
- **H1 holds** (`osr` inert: nothing resolves, point estimates −0.007 /
  +0.004). **H2 holds** (a repeat buys nothing: all ties, |Δ| ≤ 0.012).
- **H4 is half-falsified**: strong light added to a ring design costs
  −0.020 on the skeleton at 1500 (as predicted) but +0.008, a tie, on
  directed. The pooled-regime harm is real on the skeleton and washed out
  by orientation noise on directed at this n. The ring's under-buying of
  strong light is not the carrier either way.

**Why the ring drops it, and the loop does not.** Reference buy rate and
mean position: loop 100 % at pick 2.9, coverage feedback 100 % at pick 1.2,
shared blackboard 40 % at pick 18, ring 7 %. The plain loop prompt buys a
baseline first; both role briefs ask for an intervention ("a target no
earlier pick has touched" / "disambiguates variables"), so neither voice
has a reason to buy an experiment that perturbs nothing, and the coverage
summary never nominates it because it perturbs nothing. Feedback cannot
restore what the feedback signal cannot name. So the ring's 1500-row loss
is `role briefs × coverage feedback × pooled estimator`, three design
choices each defensible alone; not the topology, not the sharing, and not
"two agents converge on depth" as the table above says (that composition
shift is real but inert — H2).

### Pre-registration: the LT corpus with the observational baseline GRANTED to every arm (2026-09-14 night, $0, `runs/lt-baseline-granted-*.parquet`)

**Why.** The baseline-dropping is not the ring's alone. LT reference buy
rate by arm (every M7 file with recorded purchases): loop / team /
varsplit / critique / coverage rule 0.87–1.00 at every budget; single call
0.43–0.63 at k=6, 1.00 above; **shared blackboard 0.03–0.10 at k=6, 0.40–0.70
at k=30, 1.00 at k=45**; ring 0.07 at k=30. Every arm built on the two role
briefs skips the baseline, worst at small budgets. The briefs and the
budget disagree about whether the baseline is an intervention: we charge
it against k, the chamber authors' estimator takes it as given, and a
brief written to pick interventions never spends on it. The blackboard's
k=6 loss (−0.057 DeepSeek, −0.055/−0.043 GLM, our most replicated topology
loss) is therefore suspect for the same reason as the ring's.

**Policy under test.** Grant `uniform_reference` to every arm outside the
budget, which is what UT-IGSP already does. Implementation: every distinct
LT design in the 15 M7-era files (1,442 designs; 352 lack the entry) is
re-scored with the entry PREPENDED where missing (position 0, the
estimator sees the observational data first) and unchanged where present.
So a design that bought it inside the budget keeps k−1 interventions +
baseline; one that did not gets k interventions + baseline — one extra
regime for the non-buyers, stated, not corrected. 9 PC seeds, alpha 0.05,
both caps, Accelerate, `rescore.py`. M6 ladder files predate recorded
purchase lists and cannot be re-scored: ensemble/roles/chain verdicts
carry a stated caveat instead.

**Predictions** (design-clustered, unequal-n MDE, both caps):

- **G1.** Contrasts between arms that already buy the baseline (team − loop,
  varsplit − team, coverage feedback − loop, effect feedback − loop,
  critique − loop at k=30/45, rule − loop at k=30/45) move by **< 0.005**
  and no verdict flips. FALSIFIED if any flips.
- **G2.** ring − rule and ring − coverage feedback at 1500 rows go from
  resolved losses (−0.052 / −0.046) to **ties**; at 300 rows the ring's
  +0.013 over the rule shrinks toward zero. FALSIFIED if either 1500-row
  loss stays resolved.
- **G3.** blackboard − loop at LT k=6 (−0.057 resolved at 300 in
  `m7-blackboard-k6-control`) shrinks by **at least half at 1500 rows**;
  at 300 rows undecided (the probe read the entry as neutral-to-negative
  at 300 on 30-entry designs, but at k=6 it is one regime in seven, so no
  prediction is registered). FALSIFIED if the 1500-row contrast is
  unchanged within 0.01.
- **G4 (the headline survives).** After granting, **no LLM arm resolves
  above the rule** at either cap on directed F1, and no fan-in arm resolves
  above the loop. FALSIFIED if either happens — then it goes in the paper
  as a correction, not a footnote.
- **G5.** single call − loop at k=6 (−0.006 tie on 11 Sep; −0.059 in the
  original Phase 2) stays a tie.

**Decision rule.** If G1–G5 hold, the paper adds one sentence to §7
(the baseline is charged against the budget and brief-driven arms skip it;
granting it moves only the arms that skipped it) and the ring/blackboard
small-budget losses are reported with and without the grant. If G4 fails,
the granted scoring becomes the configuration of record and every table
is regenerated.

**RESULT (2026-09-15, 00:40; `runs/lt-baseline-{granted,ungranted}-rows{300,1500}{,-bykey}.parquet`, 1,432 designs × 9 seeds × 2 caps × 2 policies, Accelerate, $0; both policies scored in the same run so every delta is paired; unchanged designs move by exactly 0.0). G1–G5 all hold, and the ring's story inverts.**

| contrast | 300 before → granted | 1500 before → granted |
|---|---|---|
| **ring − rule** (k30) | +0.013 tie → +0.004 tie | **−0.052 R → −0.006 tie** |
| **ring − coverage feedback** | +0.003 tie → −0.006 tie | **−0.046 R → −0.000 tie** |
| ring − loop | +0.018 R → +0.009 tie | −0.015 tie → **+0.031 R** (= feedback − loop +0.038) |
| shared blackboard − loop, k6 (control file) | −0.055 R → −0.023 R | **−0.043 R → −0.015 tie** |
| shared blackboard − loop, k6 (Phase 2 file) | −0.058 R → −0.037 R | **−0.047 R → −0.014 tie** |
| single call − loop, k6 (Phase 2 file) | −0.047 R → −0.015 tie | −0.042 R → −0.014 tie |
| **loop − rule, k6** | **+0.037 R → +0.000 tie** | +0.026 tie → −0.010 tie |
| **loop − random, k6** | **+0.036 R → −0.002 tie** | +0.018 tie → −0.022 tie |
| rule − random, k30 | +0.065 R → +0.067 R | +0.099 R → +0.082 R |
| team − loop, varsplit − team, feedback − loop, effect − loop, critique − loop (k30/45), loop − rule (k30/45), all four GLM contrasts | unchanged to 3 dp | unchanged to 3 dp |

- **G1 holds** exactly (every arm in those contrasts buys the entry).
- **G2 holds**: both 1500-row ring losses become ties. And more: the ring
  is now **resolved above the loop at 1500 (+0.031, MDE 0.019)** — but
  ring − feedback is −0.000, so that gain is the coverage feedback's
  (+0.038 over the loop in the same sweep), not the second agent's.
  Two agents sharing picks and estimate = one agent with the estimate.
- **G3 holds**: blackboard − loop at k=6 shrinks by two-thirds at 1500 and
  becomes a tie in both files; at 300 it shrinks by a third to a half and
  stays resolved. So the most replicated topology loss in the corpus is
  ~two-thirds "the briefs do not buy the baseline" and ~one-third
  something else at the cap of record.
- **G4 holds**: no LLM arm above the rule at either cap (ring −0.006,
  feedback −0.006 at 1500; +0.004 / +0.010 ties at 300).
- **G5 holds**; the original Phase 2 single-call k=6 loss (−0.047 /
  −0.042 R) becomes a tie under the grant at both caps, consistent with
  the 11 Sep non-replication.
- **NOT registered, and the largest correction: the loop's k=6 win over the
  rule (+0.037 R) and over random (+0.036 R) at 300 rows both go to
  zero.** At k=6 the loop buys the baseline in 87–100 % of cells, the
  rule in 13 %, random in 10 %. The paper's "the one regime in which the
  loop's knowledge of the chamber is worth something" was the loop
  knowing to buy the observational baseline first. Core-20 scoring had
  already taken it below MDE (+0.014); this names why. **Retraction the
  eighth, and the second time this claim has shrunk.**

**Decision.** Per the registered rule, G1–G5 hold, so the charged
scoring stays the configuration of record; §7 gains a paragraph; §4/§6
mark the k=6 exception and the ring's verdicts; supplement S2 carries the
before/after numbers. The ring paragraph for the co-authors changes from
"worst LLM arm at 1500" to "ties the single-agent feedback loop and the
rule once it is allowed a baseline; the second agent adds nothing".

**What changes in the write-up.** The ring paragraph in §6.6 now names the
entry instead of "a composition shift". The claim "fewer strong
interventions and more repeats pay at 300 and cost at 1500" is withdrawn
(both are ties at both caps, H1/H2). The design property stated for the
co-authors stands with a sharper cause: two intervention-seeking briefs
over one shared gap list drop the one entry the estimator needs most at
high row counts.

**Under the never-pooled estimator the ring is nothing (same night, $0,
`runs/rescored-bbfb-lt-utigsp*.parquet`, VPS, alpha 1e-4, 1,000-row cap,
3 seeds, core-20).** All four arms of the sweep sit at 0.637–0.641 and the
rule at 0.642: ring − loop −0.0015 [MDE 0.0039], ring − feedback −0.0025
[0.0034], ring − blackboard +0.0022 [0.0053], ring − rule −0.0030 [0.0031],
every one a tie. So the ring's +0.018 at 300 rows and its −0.052 at 1500
are both properties of PC on pooled data: what the ring buys differently
(fewer distinct variables, fewer strong regimes, more repeats) only matters
to a judge that pools regimes, and a judge that does not pool cannot tell
the co-author's design from one loop or from the ten-line rule. (A first
pass at the default alpha 0.05 read every arm at 0.50–0.52 against a 0.64
rule scored at 1e-4 — a settings mismatch, not a result; UT-IGSP's alpha is
a nuisance parameter and the calibrated value is 1e-4, results doc "the
estimator that never pools".) **Under GES (score-based, pools like PC; 1500 rows, 9 seeds,
`runs/rescored-bbfb-lt-ges-rows1500*.parquet`, local/Accelerate as the 11 Sep
GES subset) the ring is the worst arm by a wide margin:** directed 0.518 vs
loop 0.647, rule 0.644 — ring − loop **−0.129 [MDE 0.045]**, ring − rule
**−0.126 [0.046]**, both resolved on all three metrics; blackboard − loop
−0.077 [0.054] and feedback − loop −0.081 [0.052] also resolved, while the
loop ties the rule (+0.003). GES penalises every arm that departs from the
loop's purchases, and the ring departs most. So three pooled judges give
three answers (best arm at PC-300, worst LLM arm at PC-1500, worst arm by
0.13 under GES) and the never-pooled judge gives none. The paper's sentence
stands: every selection claim is a claim about the judge.

**Open ($0, not done tonight):** which of the three composition differences
(strength mix, `osr` share, repeats) carries the 1500-row loss — an
add-one-entry probe on fixed designs, as for `osr_ambient` in register §36.

---

## PRE-REGISTERED (2026-09-14, before launch): `blackboard_feedback` — the co-author's ring, LT k=30

**Why.** On 14 Sep a co-author sketched the multi-agent design they expected
to beat a single agent: two agents in a ring, each selecting against the
remaining budget and passing its output plus state (budget used, an accuracy
signal) to the other. Every piece exists across two arms — the ring with a
shared record is `shared_blackboard`, the state passed back is
`adaptive_feedback` — but the two were never combined. `blackboard_feedback`
is the combination: two role voices alternating over ONE record and ONE PC
estimate of the pooled data, recomputed every 5 purchases and read by both.
The board now holds picks *and* the current conclusion. Implemented as
`shared_blackboard_agents(feedback_interval=5)`; with the interval unset the
arm is byte-identical to the 30 Aug blackboard (tests pin both).

**Design.** `runs/m7-blackboard-feedback-lt.parquet`. LT `standard`, k=30,
DeepSeek `flash-0731`, n=30 per arm, four arms interleaved in one sweep on
the VPS (four workers, 5400 s timeout): `blackboard_feedback`,
`shared_blackboard`, `adaptive_feedback`, `llm_pc`. The coverage rule needs
no LLM and is re-scored on the same backend at the same seeds. Re-scored at
9 PC seeds, clustered by distinct design, at 300 and 1500 rows; directed,
skeleton and core-20. About 120 cells, ~$13 at 12 Sep prices (loop $0.108,
feedback $0.096 per cell; the "$2" quoted to the co-authors was a GLM-era
figure and is withdrawn here).

**Predictions, from the coverage law** (rate × gap: the state the ring shares
is coverage, so it can reach the coverage optimum and no further):

- **B1** `blackboard_feedback` − coverage rule, directed F1: **≤ 0** at both
  caps (95 % CI contains zero or lies below it). *Falsified* if the CI
  excludes zero on the positive side at either cap — that would be the first
  arm to beat the rule, and the headline would change.
- **B2** feedback is additive over topology: `blackboard_feedback` −
  `shared_blackboard` ≈ `adaptive_feedback` − `llm_pc` measured in the same
  sweep (the 12 Sep values were +0.012 at 300 rows, +0.032 at 1500). *Holds*
  if the CI of the first contrast contains the point estimate of the second.
- **B3** topology cost is additive over feedback: `blackboard_feedback` −
  `adaptive_feedback` ≈ `shared_blackboard` − `llm_pc` in the same sweep
  (12 Sep / 30 Aug: −0.019 at 300 rows, tie at 1500). Same rule.
- **B4** the ring buys at least as many distinct variables as
  `adaptive_feedback` (cell level, mean), because the feedback nominates every
  unbought variable to both voices.

Decision rules are keyed on intervals, never on a significance threshold
(the 2 Sep lesson). Every outcome is reported: B1 holding is the paper's
prediction confirmed on the co-author's own design; B1 failing is a better
paper.

**Threats.** Same-day controls guard against reasoning drift (§32); the
arm's per-call tokens are unmeasured, so no conservation figure is quoted
for it (it runs under `_maybe_node`, no delegation graph, as the blackboard
does). Temperature unpinned, as everywhere. n=30 resolves ~0.012 at LT k=30
design level; a true additive gain of +0.012 (B2) sits on that bound, so B2
may read "consistent" rather than "holds" — reported as such.

---

## PRE-REGISTERED (2026-09-12 night, before launch): cross-vendor replication on `glm-5.3-flash`, and the `shared_blackboard` k=6 control

**Cross-vendor (`runs/xv-glm-lt.parquet`, `runs/xv-glm-wt.parquet`).**
`openrouter/z-ai/glm-5.3-flash`, provider order re-pinned by price among
probed fp8 endpoints (GMICloud, Novita, Z.AI; the precision table is now
keyed by (provider, model) because DeepInfra serves this model at fp4 and
DeepSeek's at fp8). One-cell smoke: 6 calls, 0 fallbacks, GMICloud, ~24
output tokens per call at the pipeline's `low` selection effort (DeepSeek
emits thousands) — a vendor difference that is part of what is being
replicated, not a confound to remove. LT k=30 × {`llm_pc`, `team`,
`team_varsplit`, `one_shot`} × n=50 (200 cells); WT k=14 × {`llm_pc`,
`team`} × n=50 (100 cells); interleaved; VPS, four workers. MDEs from
GLM's OWN cells (reasoning length is a variance multiplier; DeepSeek's
bounds do not transfer — register §26). Re-scored at 9 seeds at 300 and
1500 rows as usual; `team`'s conservation grants stay DeepSeek-calibrated
and its certification rate is reported as a second-vendor H-C measurement.

Decision rule per contrast, keyed on GLM's 95 % CI against DeepSeek's
point estimate: *replicates* if the CI excludes zero on DeepSeek's side;
*consistent* if it contains DeepSeek's estimate and zero; *fails* if it
excludes DeepSeek's estimate on the far side of zero.

- **C1** `team` − `llm_pc`, LT k=30: DeepSeek −0.048 (resolved). Predict
  negative.
- **C2** `team_varsplit` − `team`, LT k=30: DeepSeek +0.043 (resolved).
  Predict positive.
- **C3** `one_shot` − `llm_pc`, LT k=30: DeepSeek tie (+0.003 at 300
  rows). Predict tie; selection-level analysis (distinct designs) as §24.
- **C4** No GLM arm resolves above the coverage rule (0.437 at LT k=30,
  fresh seeds).
- **C5** `team` − `llm_pc`, WT k=14: DeepSeek −0.047 (resolved). Predict
  negative.
- **C6** `team` conservation certified ≥ 67 % (DeepSeek's WT rate) — no
  prediction beyond that; the grant was sized on DeepSeek's reasoning.

**`shared_blackboard` k=6 control (`runs/m7-blackboard-k6-control.parquet`).**
The one resolved n=30 LT verdict the text still leans on that never got
its §35 re-run: `shared_blackboard` − `llm_pc` at LT k=6 = −0.057 (30 Aug,
cell level). DeepSeek `flash-0731`, LT k=6, n=30 each, same sweep as a fresh
loop. Prediction: negative; *replicates* if the 9-seed design-clustered CI
excludes zero on the negative side, *did not replicate* (and the sentence
goes) if the CI excludes −0.057 and contains zero.

---

## THE SESSION INDICATOR CHANGES NO WT VERDICT (2026-09-12 night, VPS/OpenBLAS, `runs/rescored-wt-jci-{var,session}-rows300*.parquet`): JCI's per-entry indicators already absorb the day shift; plain PC does not, and every arm faced the same menu

Pre-registered (next section). 1,637 distinct designs from the seven WT
headline files, JCI-PC at 300 rows, 9 seeds, variable context vs variable
+ session context, same machine, $0, ~3.5 h. The M6 ladder files carry no
`chosen_experiments` and cannot be re-scored, so `team`, `fan_in_*` and
`planner_reasoner` verdicts stay at cell level (as they always have);
the re-scorable contrasts are below.

**S1 — HOLDS: 0 sign flips.** Two boundary moves, both tie-ward: rule vs
loop at k=14 (−0.022 R− → −0.020 tie) and adaptive vs loop at k=21
(−0.018 R− → −0.012 tie). `one_shot` below the loop at k=14/21 under JCI
(−0.034 / −0.020, both contexts), varsplit vs team a tie at both budgets
(+0.010 at k=21, MDE 0.011), rule above random at k=21 (+0.028 / +0.023
R+), adaptive below the loop at k=14 (−0.036 / −0.033 R−).

**S2 — FAILS, and the reason is the finding.** The session column moves
design-clustered F1 by **−0.0003 / +0.0013 / +0.0041** at k=7/14/21 on
designs that contain a low-session entry (predicted ≥ +0.02) and by
exactly 0.0000 on designs that do not (as constructed). It is nearly
redundant because on WT every menu entry is its own variable, so JCI's
variable context already carries one indicator per low-session
experiment — the union of those six indicators IS the session column
whenever the design holds only one of them. Plain PC has no such column:
against it, JCI's gain per design correlates with the number of
low-session buys (r = 0.44 at k=21; JCI-var − PC is −0.040 on average at
k=21 but less negative the more low-session entries a design holds). So
the session shift is a plain-PC phenomenon at the cap of record, partly
absorbed by any estimator that knows the regimes, and fully absorbed by
one that also knows the session (+0.005 more).

**S3 — as predicted:** adaptive − loop shrinks at both budgets (k=14
−0.036 → −0.033, still R−; k=21 −0.018 → −0.012, R− → tie) and reverses
nowhere.

**What the paper says.** WT absolute F1 at the cap of record carries a
recording-session step in every design that bought one of six entries
(most designs at k ≥ 14); arm contrasts stand because every arm faced the
same menu and the same estimator, and an estimator that knows the regimes
removes the step without changing a single sign. Register §37 is a scope
note with numbers, not a retraction.

---

## PRE-REGISTERED (2026-09-12 evening, before launch): the WT corpus re-scored with a SESSION indicator (register §37)

**What runs.** Every WT headline file (`m6-wt-ladder-final`,
`m6-wt-team-rerun`, `m7-p2-wt`, `m7-wt-varsplit-n132`, `m7-adaptive-wt`,
`m7-coverage-wt`, `m7-coverage-wt2`) re-scored on the VPS at 300 rows, 9
PC seeds, under JCI-PC with (a) the variable context as before and (b)
`--context session`: the same variable indicators plus ONE 0/1 column
marking rows from the later recording session (`jci.session_ids`, clusters
of experiment timestamp medians more than 200,000 s apart; WT splits 6 vs
22, LT does not split, tested). Edges into the session column are
forbidden like any context column. Same machine for (a) and (b), so the
contrast is the indicator alone. Outputs `runs/rescored-wt-jci-var-rows300*`
and `runs/rescored-wt-jci-session-rows300*`.

**Predictions:**

- **S1.** No WT headline verdict changes SIGN between (a) and (b):
  team vs loop at k=7 (+, resolved) and k=14/21 (−), varsplit vs team at
  k=21 (+), the rule above every LLM arm at k=21, `shared_blackboard` vs
  `fan_in_spec` at k=14 (+), `one_shot` ties, adaptive vs loop at k=14
  (−) and k=21 (tie). Boundary verdicts may move between tie and resolved.
- **S2.** The session indicator RAISES design-clustered F1 on designs that
  contain a low-session entry (mean +0.02 or more) and leaves designs with
  none unchanged (|Δ| < 0.005) — the indicator absorbs the step and does
  nothing else.
- **S3.** The adaptive-feedback k=14 loss vs the loop SHRINKS under (b)
  (its designs carry `osr_ambient` in 78 % of cells, the loop's in 18 %)
  but does not reverse.
- If S1 fails on any contrast the paper reports that contrast under both
  contexts and says the session is the reason.

---

## EFFECT FEEDBACK LOSES TO COVERAGE FEEDBACK (2026-09-12 afternoon, VPS/OpenBLAS, `runs/m7-effect-lt.parquet`): a feedback that reports true effects steers the arm toward the regimes that hurt the judge

Pre-registered (next section). 90/90 ok, $12.16 (the effect arm reasons
2.2× longer: 152k output tokens per cell vs 68k coverage, 78k loop; 636 s
vs 289 / 343), three arms interleaved, drift r=0.01, fallbacks ≤ 0.02 of
picks. Re-scored at 9 seeds at 300 and 1500 rows
(`runs/rescored-effect-lt-rows{300,1500}*`), 30 distinct designs per arm.

**Predictions scored:**

| | 300 rows, directed | skeleton | core-20 | 1500 rows, directed |
|---|---|---|---|---|
| E1 effect − coverage (pred. +0.010) | **−0.033** [0.014] R−, CI [−0.043, −0.023] **REFUTED** | −0.034 R− | −0.006 tie | −0.046 [0.017] R− |
| effect − loop | −0.019 [0.015] R− | −0.018 R− | −0.011 tie | −0.007 tie |
| coverage − loop (9 Sep: +0.027) | **+0.015** [0.012] R+ — replicates | +0.015 R+ | −0.005 tie | +0.039 R+ |
| E2 vs the rule (0.437) | effect −0.037 R−; coverage −0.004 tie; loop −0.018 R− | | | |

E1 refuted the other way round: the effect arm is resolved BELOW the
coverage arm and below the loop on directed and skeleton F1 at 300 rows,
and below coverage by more at 1500. E2 held. **The coverage arm's LT gain
replicated on a second day** (+0.015 [0.012] vs +0.027 [0.013] on 9 Sep;
core-20 tie both days) — the §35 rule applied, and it passes.

**E3 (mechanism) — the effect arm buys what its summary praises, and
that is the wrong thing.** Purchases on the oracle scale: effect **8.4
×10⁻³, the first LLM arm on LT resolved BELOW random** (9.7, −1.3 [0.8]);
coverage 10.0, loop 9.6 (ties). Per cell of 30 buys: strong light-source
entries effect **18.6**, loop 16.3, coverage 17.4; `osr_*` 4.0 / 3.6 /
5.8; `v_*` 4.1 / 3.2 / 2.9. The effect summary is CORRECT on every line
checked: `t_ir_1_strong: shifted ir_1`, `osr_c_strong: changed nothing
else measurable`, and a strong red-light experiment shifts a dozen sensors
— so the model buys more strong light and fewer `osr`. Both are the wrong
call for a judge that pools regimes: strong light regimes are exactly the
pooled-regime harm ("WHY STRONG INTERVENTIONS HURT"), and the `osr`/`v`
apparatus settings are exactly what the coverage rule and the 300-row
oracle reward. **The data-driven signal is right about the chamber and
wrong about the estimator** — the same sentence as UT-IGSP's verdict on
the models' prior (register §34), now reached from the agent side.

**What this closes.** Three feedback signals have now been tried on the
same loop: coverage of the estimate (helps on LT, hurts on WT; §36),
coverage plus disclosure of the estimator's drops (no change), and true
per-experiment effects (hurts on LT, resolved). None beats the coverage
rule anywhere. The LT coverage gain is real, replicated, and small
(+0.015 / +0.027), and it comes from nudging the loop toward unbought
apparatus settings — which is what the rule does with no model at all.
"Feedback from the data" is not a lever on this task under this judge;
what pays is agreement with the judge's blind spots, and no
ground-truth-free signal knows them. Learnability of the oracle headroom:
closed, negative, three ways.

---

## PRE-REGISTERED (2026-09-12 afternoon, before launch): the EFFECT-feedback arm on LT — coverage feedback vs effect feedback vs the loop, same day

**Design.** `effect_feedback` (`summarize_effects`: every five purchases,
per bought experiment, which variables it shifted ≥ 0.5 sd or whose noise
it changed ≥ 2×, judged pairwise against more than half of the other
bought experiments; no estimator in the loop; the experiment's own target
excluded) vs `adaptive_feedback` (coverage feedback, unchanged) vs `llm_pc`,
LT k=30, n=30 each, interleaved (90 cells), `flash-0731`, VPS, four
workers; `runs/m7-effect-lt.parquet`. Replayed on real recorded LT cells
before launch: the summary reads `t_ir_1_strong: shifted ir_1`,
`osr_c_strong: changed nothing else measurable`, `reference: changed
nothing` — correct on every line checked. Same analysis as before (9-seed
re-score at 300 and 1500 rows, design-clustered, unequal-n bound, oracle
scale).

**Predictions, written before any cell ran:**

- **E1 (the designed contrast).** effect − coverage ≥ 0 at 300 rows; point
  prediction **+0.010**, interval rule. Both feedback arms above the
  same-sweep loop (coverage +0.027 on 9 Sep; effect predicted **+0.030**).
- **E2 (vs the rule).** Neither feedback arm resolves above the coverage
  rule (0.437 at fresh seeds).
- **E3 (mechanism).** The effect arm buys MORE of the entries its own
  summary calls "changed nothing" (`osr_*`, `v_*`, `reference`) than the
  loop only if the model ignores the line; prediction: it buys them at or
  below the loop's rate, and its distinct-variable count sits between the
  loop's and the coverage arm's.
- **WT (not launched; register §37).** On WT the summary is expected to
  report the six low-day entries as shifting every pressure, so the
  prediction there is "fooled the same way as PC": `osr_ambient` bought at
  or above the loop's rate, no gain. Held pending a decision on whether to
  spend $8 confirming a predicted failure or on a session-corrected
  variant.

---

## PRE-REGISTERED (2026-09-12, before launch): third WT feedback run — settings of removed sensors EXCLUDED from the feedback, not merely named

**Why a third run.** The second run (section below, `m7-adaptive-wt2`)
told the model which sensors PC removed and what that implies; at 38 cells
the fixed arm was still buying `osr_ambient` in 17 of 18 cells (loop 4 of
20). Its pre-registered mechanism check M fails; the pre-registration said
the next step is exclusion, not more text.

**The fix** (same branch): `sensor_configured_by(setting, nodes)` maps an
`osr_X`/`v_X` setting to the sensor it configures by the chamber manual's
naming (suffix match, with the manual's table for `c`→`current`,
`1`/`2`→`signal_N`, `in`/`out`→`current_in/out`); the test checks every
such setting against the ground truth on both chambers (each has exactly
one child and the rule names it). `summarize_estimate` now treats an entry
as dead if its target is a removed variable OR a setting that configures
one, moves it out of "unreached", and lists it on the removed line marked
"do not buy". On WT that excludes `osr_ambient`, `osr_downwind`,
`osr_intake` (settings of the three dropped barometers) whenever those are
dropped — and `pot_2`'s entry when it is. Nothing changes when nothing is
dropped (LT).

**Design:** identical to the two previous runs; output
`runs/m7-adaptive-wt3.parquet`.

**KILLED at 11 cells ($0.37).** The first three arm cells bought
`osr_ambient` at positions 7, 13 and 14 — post-feedback. Rebuilding their
feedback text offline: at every round `collinear=[]` (or `['pot_2']`),
`pressure_ambient` was neither collinear- nor zero-variance-dropped, and
`osr_ambient` sat in "unreached" as before. The barometers are NOT
collinear at feedback time (min |r| 0.79 after five load experiments); the
drop happens only at final scoring on some designs. The exclusion cannot
fire, so the run would have replicated run 2. Register §36 correction.

**Predictions, written before any cell ran:**

- **M″ (mechanism).** The arm buys `osr_ambient` in ≤ 25% of cells at
  k=14 and ≤ 65% at k=21 — i.e. at or below the loop's own rate (18%/58%
  on 11 Sep, 20% on 12 Sep at k=14) — and the same for `osr_downwind` and
  `osr_intake`. Residual buys can only come from the first five purchases
  (no feedback yet) and from the model buying an entry the line says not
  to. Fails if any of the three is more than 15 points above the loop's
  rate at either budget.
- **P3″ (vs the same-sweep loop, 300 rows, directed).** Point prediction
  **+0.010 at k=14 and +0.010 at k=21**; interval rule (contains prediction
  / excludes zero). No resolved win predicted. If M″ holds and P3″ still
  comes out below zero, the LT gain does not transfer for a reason beyond
  the poison pill, and that is the answer.
- **P2″ (vs the rule).** Not above `wt_coverage_max` at either budget.
- **P1″ (oracle scale, 300).** Tie with the loop; not above random.
- Also reported: tokens per call, fallbacks, drift, and the three loops'
  (11 Sep, wt2, wt3) agreement before any pooling.

---

## PRE-REGISTERED (2026-09-12, before launch): the WT feedback arm re-run with the summariser told what PC dropped (register §36 fix)

**The fix** (`feat/feedback-dropped-columns`): `run_pc` now reports the
columns it removed (`dropped_out`), and `summarize_estimate` receives the
collinear-dropped set. Entries that perturb a removed variable leave the
"no edge has reached yet" list, and a fourth line names the removed
variables with what that means for the buyer ("no edge can reach them, and
a setting that only affects one of them cannot be connected either"). When
nothing was dropped the text is byte-identical to the pre-fix summary
(tested), so the LT result needs no re-run: 58 of its 60 cells never had a
collinear drop and the other two had one drop in one PC run.

**Not changed, deliberately:** `osr_ambient` stays on the menu (removing it
would change the task for every arm and hide the lesson); the collinearity
policy stays (without it PC returns all-zeros on WT); the fix does NOT
hard-code the `osr_ambient → pressure_ambient` link — the model is told
which sensors were removed and has to make that inference itself. So this
tests whether *telling* the agent about the estimator's preprocessing is
enough, not whether excluding the entry helps (that we already know:
−0.086/−0.050 per buy).

**Design:** identical to the 11 Sep run — `adaptive_feedback` vs a
same-sweep `llm_pc` control, WT `standard`, k=14/21, n=50 per arm per
budget, seeds 0–49, `flash-0731`, VPS, four workers; output
`runs/m7-adaptive-wt2.parquet`. Same analysis (9-seed re-score at 300 and
1500 rows, design-clustered, unequal-n bound, oracle scale at 300).

**Predictions, written before any cell ran:**

- **M (mechanism, the primary check).** The fixed arm buys `osr_ambient`
  at no more than the same-sweep loop's rate at each budget (11 Sep: arm
  78% / 100% vs loop 18% / 58%). Fails if the arm's rate is still above the
  loop's by more than 15 points at either budget — that would mean the
  model reads the line and buys anyway, and the next step is exclusion, not
  more text.
- **P3′ (vs the same-sweep loop, 300 rows, directed).** The k=14 loss
  closes: point prediction **0.000 at k=14 and +0.010 at k=21**, interval
  rule as before (contains prediction / excludes zero). A resolved win over
  the loop is NOT predicted; the LT prior is "small or nothing" and WT
  compresses effects ~2×.
- **P2′ (vs the rule).** Still not above `wt_coverage_max` at either
  budget. At 1500 rows, ties the rule as on 12 Sep.
- **P1′ (oracle scale, 300).** Purchases no longer resolved BELOW the
  loop's; a tie with the loop is the prediction. Above random is not
  predicted.
- Also reported: fallback rate, tokens per call, drift audit, and the 11 Sep
  arm as a third comparator (same regime? — check arm means of the two loops
  agree before pooling anything).

---

## THE ADAPTIVE-FEEDBACK ARM ON THE WIND TUNNEL (2026-09-12, VPS/OpenBLAS, `runs/m7-adaptive-wt.parquet`): at the cap of record the LT gain does NOT transfer; at 1500 rows the arm beats the loop at k=21 — and the root cause of both is one poison-pill menu entry the feedback always buys

The pre-registered replication (section above, written before launch).
`adaptive_feedback` vs a same-sweep `llm_pc` control, WT `standard`, k=14
and k=21, n=50 per arm per budget, 200/200 ok, $8.26, `flash-0731`, four
workers on the VPS. Re-scored at 9 PC seeds at 300 and 1500 rows
(`runs/rescored-adaptive-wt-rows{300,1500}*.parquet`, together with
`m7-coverage-wt`, `m7-coverage-wt2` and `m7-p2-wt` so every comparator sits
on one backend); clustered by distinct design (50 of 50 for both arms at
both budgets — the loop and the feedback arm never re-pick a design on WT);
unequal-n bound. Purchases scored on the WT oracle marginal-gain scale.
One scheduling note: arms were interleaved within a budget but **k=14 ran
to completion before k=21 started** (the sidecar order), so the two budgets
are different windows. Every contrast below is within a budget, so nothing
rests on the cross-budget comparison. Drift audit inside the sweep is
clean: tokens per call residualised on arm×budget vs launch order r=−0.01
(threshold 0.21).

**All three pre-registered predictions scored, at 300 rows:**

| prediction | k | measured | MDE | verdict |
|---|---|---|---|---|
| P1: purchases above the same-sweep loop's on the oracle scale (×10⁻³) | 14 | adaptive **0.4** vs loop **3.2** (random 1.0) | 0.8 | **REFUTED — resolved the other way**, Δ −2.9; and not above random (−0.6, MDE 0.8) |
| | 21 | adaptive **0.6** vs loop **2.0** (random 1.0) | 0.4 | **REFUTED**, Δ −1.4; not above random (−0.4, MDE 0.4) |
| P2: does not resolve above `wt_coverage_max`; at k=21 at or below the rule | 14 | 0.212 vs 0.241, Δ **−0.030** | 0.019 | as predicted, but stronger: resolved BELOW the rule |
| | 21 | 0.267 vs 0.289, Δ **−0.023** | 0.013 | as predicted: resolved BELOW the rule |
| P3: adaptive − same-sweep loop = **+0.012 / +0.010**, interval rule | 14 | 0.212 vs 0.261, Δ **−0.049**, 95% CI [−0.064, −0.035] | 0.021 | **REFUTED** — the interval excludes the prediction and zero; resolved the wrong way, 2.4× the bound |
| | 21 | 0.267 vs 0.264, Δ **+0.003**, 95% CI [−0.013, +0.018] | 0.022 | consistent-but-underpowered (contains prediction and zero) |

Scorecard at the cap of record: **P1 refuted at both budgets, P2 held (the
conservative half of the prediction), P3 refuted at k=14 and undecided at
k=21.** The LT result (+0.027 vs the loop, resolved) does not replicate on
the second chamber at 300 rows; at the smaller budget it reverses.

**Skeleton, at 300 rows.** The k=14 loss shrinks to a tie (−0.007, MDE
0.017) and k=21 stays a tie (+0.006); the arm is above random on the
skeleton at both budgets (+0.023 / +0.024, resolved) and below the rule at
k=21 (−0.035, resolved). So the resolved directed loss at k=14 is mostly
orientation — but it is a loss on the metric the pillar reports, and the
purchase-scale result, which has no orientation in it, is the cleaner
refutation.

**At 1500 rows the picture inverts — and the arm is the only one that
does not move.** Every comparator loses 0.04–0.05 F1 going from 300 to
1500 rows on WT (the pooled-regime harm that grows with rows, section "WHY
STRONG INTERVENTIONS HURT"); the feedback arm loses 0.006 / 0.010:

| 300 → 1500 rows, directed F1 | k=14 | k=21 |
|---|---|---|
| `adaptive_feedback` | 0.212 → **0.206** (−0.006) | 0.267 → **0.256** (−0.010) |
| `llm_pc` same sweep | 0.261 → 0.208 (−0.053) | 0.264 → 0.210 (−0.054) |
| `wt_coverage_max` | 0.241 → 0.205 (−0.036) | 0.289 → 0.249 (−0.040) |
| `random` | 0.218 → 0.178 (−0.040) | 0.233 → 0.190 (−0.043) |

So at 1500 rows: vs the same-sweep loop **−0.002 [0.017] tie at k=14,
+0.047 [0.020] RESOLVED at k=21** (CI [+0.032, +0.061]; skeleton +0.040
[0.018], also resolved — not orientation); vs the rule **+0.001 / +0.008,
ties** on directed (skeleton: tie at k=14, −0.050 resolved below at k=21);
vs random **+0.028 / +0.067, resolved**. Under the pre-registered interval
rule P3 is still "refuted" at 1500 rows at both budgets — the k=14 interval
excludes the prediction on the low side, the k=21 interval on the HIGH side
(+0.047 vs +0.010 predicted) — which is the §-lesson about point
predictions again: the rule scores a miss, the direction and size at k=21
are a bigger version of the LT result. This is the two-cap corpus finding
(10 of 39 verdicts flip with the cap) landing on the one arm whose selection
is cap-robust.

**Root cause, found the same morning by three offline probes ($0).**

1. *Not the buy order.* Every design of both arms re-scored with its
   sequence permuted (two permutations, 400 designs,
   `runs/order-probe-wt-rows{300,1500}*.parquet`): shuffled − original is
   a tie on every cell of the table (|Δ| ≤ 0.008, MDE ≥ 0.011) and the
   300→1500 drops are identical (0.014 vs 0.006, 0.011 vs 0.010 for the
   arm; 0.046 vs 0.053, 0.054 vs 0.054 for the loop). The invariance is a
   property of the SET.
2. *One entry carries it: `validate_osr_ambient`.* A ridge fit of
   per-entry marginal value on all 433/425 WT designs at each cap gives
   `osr_ambient` the largest cap shift on the menu (value −0.016 → +0.016
   at k=14, −0.051 → −0.003 at k=21) and the feedback arm buys it in **78%
   / 100%** of cells against the loop's 18% / 58%. The additive model
   reproduces both arms' drops (arm 0.009 / 0.014 predicted vs 0.006 /
   0.010 measured; loop 0.040 / 0.049 vs 0.053 / 0.054). Within every arm
   the split agrees: loop cells that happen to contain it score −0.041 /
   −0.075 at 300 rows (k=14 / 21) and drop 0.027 / 0.031 instead of 0.059
   / 0.086; the feedback arm's 11 k=14 cells without it drop 0.038 like a
   loop.
3. *It is a poison pill, and the observational split UNDER-states it.*
   Adding `osr_ambient` as a 22nd buy to six same-sweep loop designs
   (nothing removed, 9 seeds, both caps): **−0.086 at 300 rows and −0.050
   at 1500**, every design negative at 300 and four of six at 1500;
   adding `osr_intake` instead, the other inert `osr` entry, gives −0.022
   / +0.005. Buying it makes PC drop **`pot_2` as a fourth collinear
   column** beside the three barometers, at both caps — one of the
   highest-value entries on the menu leaves the graph — and adds a node
   whose only true child (`pressure_ambient`) is already collinear-dropped,
   so every edge PC hangs on it is false. (The swap version of this probe
   is confounded — removing `pot_2` or `v_out` costs at both caps — and is
   not the evidence; the add version is.)

So the mechanism has one more step than "breadth on inert variables":
**the feedback reports coverage of the running estimate; every unbought
variable is "unreached"; the model, told to cover, buys `osr_ambient`
against its own prior (the loop buys it 18–26% at k=14, the arm 78–90%);
and the buy is not merely inert but destructive under this harness's
collinearity policy.** (Corrected the same day: an earlier version of this
sentence said the feedback nominates it because its child was dropped;
at feedback time nothing is dropped — register §36 correction.)
That is the 300-row loss. The "cap invariance" is the same tax paid at a
lower rate at 1500 rows (−0.05 vs −0.09) while the loop's preferred
entries — `pot_1` (bought 100% vs 16%), `load_out_pressure_intake` (68%
vs 4%), `load_in_current_out` (98% vs 0%) — lose their value with rows
(fitted 0.018 → 0.002, −0.014 → −0.030, unchanged). The k=21 win at 1500
rows is the loop's selection being cap-fragile, not feedback being right:
the arm reaches only the rule's level there (tie, +0.008). Register §36.

**Why it loses at the cap of record — the feedback buys breadth on the
variables the 300-row estimator cannot see.** The summary reports, per menu entry, whether the variable it perturbs has
been connected by the running estimate. On LT that steered the model
toward under-covered *apparatus* settings, which are exactly the informative
buys. On WT the under-connected variables are the oversampling-rate
settings (`osr_*`) — and the oracle ranks them last, because varying them
moves nothing PC can see. Measured over 50 cells per arm:

| | k=14 adaptive | loop | k=21 adaptive | loop |
|---|---|---|---|---|
| distinct variables per cell | **13.3** | 11.8 | **19.0** | 17.0 |
| mean oracle rank of buys (1 = best of 28) | 15.0 | **12.7** | 14.9 | **13.6** |

The feedback arm covers MORE variables than the loop (+1.4 / +2.0 per
cell; the LLM-free exchange rate of 0.011 F1 per variable would predict
+0.016 / +0.022) and scores lower, because of *which* variables: at k=14
it over-buys `osr_intake` (+35 of 50 cells, oracle rank 21), `osr_ambient`
(+30, rank 28 of 28), `osr_downwind` (+25, rank 20), and under-buys `pot_1`
(−38, rank 5), `osr_2` (−22, rank 1), `load_out_current_in` (−27, rank 10),
`load_in_current_out` (−18, rank 8). At k=21 the same pattern:
`load_in_current_out` −49, `pot_1` −42, `load_out_current_in` −40. **The
summary tells the model which variables have no edges yet, and the model
buys them; on WT those are the variables whose interventions have no
visible effect, so the arm is uncertainty sampling — the LT learner that
bought exactly the spurious-edge makers (section "WHAT THE HEADROOM IS"),
rebuilt inside the loop.** The LT gain and the WT loss have one mechanism
with opposite signs: "buy what the estimate has not connected" pays when
the unconnected variables are informative and unbought, and costs when
they are unconnected *because* they are uninformative. And "uninformative"
here is the 300-row oracle's verdict (register §34: the oracle is an oracle
for the harness) — which is consistent with the same buys being harmless,
and the arm cap-invariant, at 1500 rows.

**Costs and hygiene.** The arm is NOT cheaper on WT: output tokens 27.1k
vs 22.4k at k=14 (1,935 vs 1,601 per call) and 36.2k vs 34.9k at k=21;
wall 130 s vs 113 s and 178 vs 179. Input 5.5k vs 3.8k and 8.3k vs 5.7k.
Selection fallbacks 0.4% of picks in 3 of 50 cells for BOTH arms at k=14
(loop 5 cells at k=21) — no parse penalty on the shorter WT prompt. Both
loops (this sweep vs the earlier WT files) agree within their bound
(+0.018 / +0.010 at k=14/21, MDE 0.024 / 0.026), so the comparator is
not the anomaly.

**What the paper says now.** Report it at both caps, as for every arm
contrast since the two-cap re-score — and name the poison pill. At 300 rows, the configuration of
record: the adaptive-feedback result is **one chamber, one budget** — LT
k=30, +0.027 vs the loop, resolved, not above the rule; on WT resolved
*below* the loop at k=14, a tie at k=21, below the rule at both, purchases
below the loop's on the (300-row) oracle scale at both. At 1500 rows the
same WT cells tie the loop at k=14, beat it by +0.047 at k=21 (resolved on
directed and skeleton), and tie the rule on directed F1 at both. "Feedback
from the data moves an LLM arm off the random line" is withdrawn as a
cap-free claim and replaced by: *coverage-of-the-estimate feedback steers
selection toward whatever the estimator has not connected; at the 300-row
cap that is informative on LT and, on WT, a menu entry that this harness's
collinearity policy turns destructive — and in neither chamber at either
cap does it resolve above the coverage rule.* The 1500-row k=21 win over
the loop is reported with its cause: the loop's concentrated buys lose
value with rows, and the arm only reaches the rule. The per-experiment
"what varied" feedback the headroom section asked for is still the unbuilt
arm; this one reported coverage, and coverage is what it bought.

---

## MENU SHUFFLE, AND THE LT k=6 SINGLE-CALL LOSS THAT DID NOT REPLICATE (2026-09-11 night, VPS/OpenBLAS, `runs/m7-oneshot-shuffle-lt.parquet`, `runs/m7-oneshot-k6-control.parquet`, `runs/m7-loop-k6-control.parquet`)

Three small sweeps, 180 cells, $1.33, zero errors, all flash-0731, all
re-scored together with `m7-p2-lt` and `m7-p2-ref` at 9 PC seeds on one
machine at 300 and 1500 rows (`runs/rescored-shuffle-rows{300,1500}.parquet`).

1. **`one_shot_shuffle`** (new arm, `da68be1`): `one_shot` with the prompt's
   menu order permuted on a seeded RNG per seed, nothing else changed. LT
   k=6/30/45, n=30. Register §24's fix for the single-call arm re-picking
   the same design.
2. **Same-day k=6 control**: `one_shot` and `one_shot_shuffle` interleaved in
   one sweep, n=30 each — because (1) came out above the 30 Aug `one_shot`
   at k=6 and the two files were twelve days and one reasoning regime apart.
3. **Same-day loop control**: `llm_pc` at k=6, n=30, twenty minutes after
   (2) — because the loop reference was also from 30 Aug.

### The shuffle does not diversify the middle budget

| k | fixed prompt (30 Aug), distinct sets / 30 | shuffled (11 Sep) | sets shared | dominant set |
|---|---|---|---|---|
| 6 | 30 | 30 | 0 | — |
| **30** | **6** | **7** | 2 | **identical**: 18 of 30 shuffled cells buy the same 30 experiments as the fixed prompt's 17-cell mode (20 strong buys) |
| 45 | 24 | 24 | 3 | — |

At k=30 the model has a canonical answer — one experiment per variable, the
strong level wherever one exists — and menu order does not move it. There is
no position bias to remove either: picks sit at the uniform mean menu index
(30.7 / 30.3 vs 29.0 uniform; top-15 share 0.26 vs 0.25) in both files at
every budget. So register §24's k=30 bound is a property of the model's
prior, not of the prompt layout, and **menu shuffling cannot tighten it**.
Pooling both files' distinct designs (11) gives single-call − loop at k=30
of −0.000 [0.017] at 300 rows and +0.022 [0.026] at 1500: the same tie,
the same width. The remaining lever is a pinned non-zero temperature, which
register §21/§26 already showed to be no lever at all on this endpoint.
Closed, not deferred: at LT k=30 the single-call arm's bound is what it is.

The shuffled arm's F1 ties the loop and the fixed arm everywhere (LT k=30:
−0.000 [0.019] vs loop at 300, +0.012 [0.031] at 1500; k=45: −0.006 / +0.007,
both ties) — no prompt-order sensitivity in the score either.

### The k=6 loss was a 30 Aug draw

Phase 2's one resolved single-call finding — "the record pays at the tight
budget", `one_shot` − loop −0.047 [0.025] at LT k=6, −0.042 at 1500 rows,
−0.028 on core-20 — **does not replicate**. Same day, same reasoning
regime (2.1–2.4k output tokens per call on every arm), a fresh loop
control, design-clustered, unequal-n bound:

| LT k=6, 11 Sep | directed @300 | directed @1500 | skeleton @300 | core-20 @300 | core-20 @1500 |
|---|---|---|---|---|---|
| fixed prompt − loop (28/30) | −0.010 [0.026] tie | −0.008 [0.030] tie | +0.007 tie | −0.009 tie | −0.008 tie |
| shuffled − loop (29/30) | −0.002 [0.028] tie | +0.007 [0.029] tie | +0.001 tie | +0.000 tie | +0.012 tie |
| **both single-call − loop (57/30)** | **−0.006 [0.024] tie** | **−0.001 [0.026] tie** | +0.004 tie | −0.004 tie | +0.002 tie |
| 30 Aug fixed − 30 Aug loop (30/30) | −0.047 [0.025] **R−** | −0.042 [0.026] **R−** | −0.023 tie | −0.028 R− | −0.034 R− |

What moved is the single-call arm, not the loop: loop today − loop 30 Aug
is −0.015 [0.025] (tie, and the same to 0.000 on core-20), while `one_shot`
at k=6 went 0.159 → 0.182 (fixed) and 0.190 (shuffled). The 30 Aug
`one_shot` k=6 cells bought more strong light-source experiments (2.6 per
cell vs 1.9–2.3 today) — the PC-penalised buy — and reasoned twice as long
(5,015 vs 2,061 tokens per call). Whether that is the reasoning regime
(register §32) or a low draw at n=30 cannot be separated after the fact;
what can be said is that under today's regime, with 57 single-call designs
against 30 fresh loop designs, the gap is −0.006 with a bound of 0.024.

**Consequence.** "A running record pays only while the budget is tight" is
withdrawn as a resolved claim. The honest sentence is: **the single-call arm
ties the loop at every LT budget and every WT budget in the best-controlled
reading we have; the one resolved loss (LT k=6, 30 Aug) did not replicate
same-regime at n=57 vs 30.** The record is not load-bearing anywhere we
have measured. That strengthens Phase 2's headline and removes its one
exception; it also removes the "pays only when tight" moderator sentence
from the brief, §08 and the abstract. Sixth retraction, and the second
(after `critique`) to fall to a same-regime re-run of a resolved n=30 cell.
This is register §32's rule biting in the other direction: the two arms of
the 30 Aug contrast WERE interleaved, so drift could not land on one of
them — but a single-day n=30 resolution at 1.9× its bound is still one
draw of the endpoint's regime, and a resolved verdict that matters should
be re-run on another day before it goes in a paper.

**One estimate corrected.** This sweep was forecast at "hours" from the
Phase 2 pace and took 8 minutes: `one_shot` is one call per cell, and the
Phase 2 pace was set by the loop's k calls. Estimate from the arm's own
call count, never from the sweep it will be compared with.

---

## GES — THE CROSS-FAMILY CHECK (2026-09-11, VPS/OpenBLAS, `runs/rescored-vps-ges-rows1500-subset.parquet`): the structural claims hold under a score-based estimator; the anti-prior REVERSES

`ges.py` + `rescore.py --estimator ges --pc-max-rows 1500`, causal-learn
`local_score_BIC`, on the headline subset only: the LT k=30 and k=45 designs
and the WT k=21 designs (1,394 cells, 1,190 distinct designs × 3 seeds,
3,570 scorings, 3 workers, 4 h 08 min, ~550 MB per worker). The full
corpus would have taken two days and was not run. GES pools regimes exactly
as PC does and shares the row cap, so it tests the TEST FAMILY (score vs
independence tests), not the pooling. Compared throughout against PC and
JCI-PC at the same 1500-row cap on the same designs; design-clustered,
unequal-n MDE.

**The dossier's prediction (4) was "GES reproduces the anti-prior". It does
not — it reverses it.**

### Arm contrasts, directed F1 (design-level, 3 seeds)

| contrast | PC@300 | PC@1500 | JCI-PC@1500 | GES@1500 |
|---|---|---|---|---|
| LT k=30 loop − coverage rule | −0.001 tie | −0.032 R− | −0.043 R− | +0.007 tie |
| LT k=30 rule − random | +0.065 R+ | +0.099 R+ | +0.107 R+ | +0.096 R+ |
| LT k=30 min-rule − rule | −0.100 R− | −0.241 R− | −0.246 R− | **−0.303 R−** |
| LT k=30 loop − random | +0.065 R+ | +0.067 R+ | +0.065 R+ | +0.103 R+ |
| LT k=30 `team_varsplit` − `team` | +0.042 R+ | +0.057 R+ | +0.078 R+ | +0.061 R+ |
| LT k=30 `one_shot` − loop (6 designs) | +0.002 tie | +0.038 R+ | +0.038 R+ | +0.016 tie |
| LT k=30 `critique` − loop | −0.015 R− | +0.022 R+ | +0.021 R+ | +0.004 tie |
| LT k=30 `shared_blackboard` − loop | −0.020 R− | −0.022 tie | −0.014 tie | **−0.074 R−** |
| LT k=45 loop − rule | −0.001 tie | −0.012 R− | +0.044 R+ | −0.026 tie |
| LT k=45 rule − random | +0.017 R+ | +0.021 R+ | −0.032 R− | +0.069 R+ |
| LT k=45 min-rule − rule | −0.009 tie | −0.042 R− | −0.084 R− | **+0.002 tie** |
| LT k=45 Phase 2 arms − loop | tie ×3 | tie ×3 | R− / tie / R− | tie ×3 |
| WT k=21 loop − rule | −0.026 R− | −0.038 R− | −0.025 R− | −0.021 R− |
| WT k=21 rule − random | +0.056 R+ | +0.059 R+ | +0.031 R+ | +0.027 R+ |
| WT k=21 min-rule − rule | −0.074 R− | −0.067 R− | −0.032 R− | −0.028 R− |
| WT k=21 loop − random | +0.030 R+ | +0.020 R+ | +0.006 tie | +0.005 tie |
| WT k=21 `team_varsplit` − `team` | +0.013 tie | +0.018 R+ | +0.009 tie | +0.001 tie |
| WT k=21 Phase 2 arms − loop | tie ×3 | tie / R− / tie | tie ×3 | tie ×3 |

9 of 23 directed verdicts differ between GES and PC at 1500 rows; 5 of 23
on the skeleton; 9 of 15 on core-20 (where GES's absolute level is far
higher, so its MDEs are wider in the same units). Skeleton and core-20
tables: `ges_verdicts.py f1_skeleton` / `f1_core` in the session scratch.

What holds under all four estimator settings, both chambers:

- **Breadth beats depth.** The min-rule loses to the max-rule everywhere it
  is tested except LT k=45 under GES, where the two tie at 0.679 / 0.677 —
  at three-quarters of the menu a score-based estimator no longer cares
  which entries were bought. On LT k=30 the margin under GES is the largest
  of any estimator: −0.303, with `coverage_min` at 0.246 against
  `coverage_max` at 0.671.
- **The coverage rule beats random**, and **no LLM arm resolves above the
  rule** (LT k=30 +0.007 tie, LT k=45 −0.026 tie, WT k=21 −0.021 R−).
- **`team_varsplit` beats `team` at LT k=30** (+0.061 under GES), the
  fourth estimator setting to resolve it. At WT k=21 it is a tie under GES
  (+0.001), as under PC@300 and JCI-PC; only PC@1500 resolves it.
- **The loop beats random at LT k=30** (+0.103, the largest of the four).

What moves:

- **`shared_blackboard` is resolved BELOW the loop at LT k=30 under GES on
  every metric** (directed −0.074, skeleton −0.063, core −0.055), where PC
  had it on the boundary (−0.020 R− at 300, −0.022 tie at 1500) and UT-IGSP
  at −0.004 R−. The Phase 2 "sharing a record beats splitting one" finding
  is `shared_blackboard` vs `fan_in_spec`, which is not in this subset;
  what this says is that sharing a record with the loop is WORSE than the
  loop under a score-based judge, not merely equal. Report it beside the
  Phase 2 claim.
- `one_shot` and `critique` return to ties with the loop (PC@1500 and
  JCI-PC had both R+). Consistent with the standing rule: those two
  contrasts are orientation noise and should not be adjudicated.
- WT loop − random shrinks to +0.005 (tie) under GES and JCI-PC from
  +0.030 / +0.020 under PC. On WT the LLM's advantage over random is a
  PC-only result; the rule's advantage over random is not.

### The anti-prior reverses

Within-budget partial slope of F1 on the number of STRONG light-source
buys, controlling for light-source buys overall (the same regression as
the UT-IGSP section), LT subset:

| k | metric | PC@1500 | JCI-PC@1500 | GES@1500 | UT-IGSP (corpus) |
|---|---|---|---|---|---|
| 30 | core-20 | −0.0092 (r −0.31) | −0.0072 (r −0.38) | **+0.0088 (r +0.43)** | +0.0003 (r +0.25) |
| 45 | core-20 | −0.0065 (r −0.30) | −0.0030 (r −0.25) | **+0.0171 (r +0.31)** | +0.0008 (r +0.23) |
| 30 | directed | −0.0083 | −0.0149 | **+0.0023** | — |
| 45 | directed | −0.0053 | −0.0121 | **+0.0148** | — |

Under GES a strong light-source experiment is the BEST thing to buy on the
core graph, by the same margin per experiment that PC charges for it. GES
pools the same rows PC pools; the difference is the test. A BIC score over
the pooled Gaussian is a global fit and tolerates a shifted regime; a
sequence of Fisher-Z accept/reject decisions is not, and one shifted block
flips the borderline tests (results doc "WHY STRONG INTERVENTIONS HURT").
So the anti-prior is now bracketed from both sides: absent under the
estimator that never pools (UT-IGSP), reversed under a pooled estimator
from a different family (GES), present only under the independence-test
family (PC, JCI-PC). **The models' prior — "strong root interventions give
the most signal" — is right under two of the three families we have run.**
"The LLM arms carry the opposite of the needed knowledge" stays withdrawn,
and the sentence to use is: the selection findings are properties of the
independence-test family on pooled data at a fixed cap.

### Levels, and a caveat

GES sits far above PC in absolute terms on LT (loop 0.651 directed at k=30
against PC's ~0.40; core-20 0.686 against PC's ~0.22, beside UT-IGSP's
0.642 ceiling) and slightly below on WT (0.271 against ~0.29). LT arm means
under GES span 0.246–0.671 at k=30 — unlike UT-IGSP, GES discriminates
designs strongly, which is why it can resolve contrasts at all. Seed noise
is comparable (within-design sd 0.045 vs PC's 0.040). The CPDAG is read through
`cpdag_to_directed_adjacency`, PC's own encoding: an undirected edge
counts in both directions (one true positive and one false positive when
the true edge exists); the same convention for both estimators, favouring
neither.

Caveat: this is the headline SUBSET, not the corpus — LT k=6, WT k=7 and
k=14 and the ladder arms are not scored under GES, and the WT rule-vs-loop
figures above are the only WT budget tested.

### The 5000-row JCI-PC pass did not land

The per-variable JCI-PC pass at 5000 rows on the LT k=30 designs (2
workers) stalled at 205 of 356 designs after 12 h and was killed: per-worker
memory grew from ~2.4 GB at launch to 5.8 and 8.2 GB, 8 GB of swap filled,
and the pace fell to ~3 designs/h. PC's skeleton phase at 5000 rows with
~30 context columns is exponential in surviving degree; the re-scorer has
no checkpoint, so the partial work is lost. The k=45 and per-regime 5000-row
passes queued behind it were withdrawn. If re-run: one worker, one PC seed,
LT k=30 only, and only after `rescore.py` writes a per-design sidecar.
Prediction (5) of the dossier — whether JCI-PC at 5000 rows still ranks the
strong light-source experiments last — stays open; the GES and UT-IGSP
results above make it less load-bearing, since two other families already
answer it in the models' favour.

---

## UT-IGSP — THE ESTIMATOR THAT NEVER POOLS (2026-09-10 evening, VPS, `runs/igsp-calibration-lt.parquet`): first look, alpha sweep in progress

`igsp.py` + `rescore.py --estimator utigsp` (`5491860`..`0e94bfe`): the
chamber authors' interventional method (Squires, Wang & Uhler 2020, via the
maintained split of `causaldag`). One observational sample — the reference
run, 10,000 rows, given to every arm whether or not it bought it — plus one
sample per bought experiment with its known target; CI tests inside the
observational sample, invariance tests between it and each interventional
one; no table is ever concatenated. **LT only** (WT has no observational
entry). **Core-20 by construction**: the 18 apparatus settings are constant
within every sample and drop out, so the numbers belong beside `f1_core`.
Runtime 3–8 s per design at all rows.

**Alpha calibration on NEUTRAL designs only** (`random` + `coverage_max_ms`,
LT k=6/30/45, 120 designs, 3 seeds, all rows; CI and invariance alpha set
equal):

| alpha | core-20 F1 | full F1 | SHD |
|---|---|---|---|
| 0.05 | 0.461 | 0.387 | 69.4 |
| 0.01 | 0.471 | 0.393 | 66.0 |
| **0.001** | **0.489** | **0.404** | **61.5** |

Still monotone at 1e-4 (0.497) and 1e-5 (0.543) on ALL rows — a symptom,
not a calibration: the test rejects too often on this data and only an
extreme threshold compensates. **Capping every sample — observational
included — at 1,000 rows changes both facts** (`runs/igsp-obscap-lt.parquet`,
`igsp-calibration-lt-cap1000.parquet`): the level rises (core 0.49 → 0.63 at
alpha 1e-3) and alpha gains an interior optimum:

| alpha, all samples capped at 1,000 rows | core-20 F1 | full F1 | SHD |
|---|---|---|---|
| 1e-3 | 0.622 | 0.484 | 42.0 |
| **1e-4** | **0.634** | **0.492** | **40.7** |
| 1e-5 | 0.609 | 0.469 | 41.7 |
| 1e-6 | 0.599 | 0.460 | 42.1 |

**Design of record: every sample capped at 1,000 rows (the observational
run sized like an experiment — also the fair comparison), alpha 1e-4 for
both test families.** Chosen on neutral designs only, before the corpus
pass. The authors' grid on the same chamber is 1e-4…1e-2.

The 10,000-row observational sample scoring BELOW its own 1,000-row subsample
is the single-regime row effect of "WHY STRONG INTERVENTIONS HURT" item 3,
seen through a second test family.

**Two things visible before calibration ends, both to be read as hypotheses
for the corpus pass, not results:**

1. **Selection barely registers.** At every k, every alpha AND every cap,
   `random` and the coverage rule are within 0.01 core-20 F1 of each other
   (cap 1,000, k=30: 0.622 vs 0.628). So the flatness is not the free
   observational rows — it survives sizing them like one experiment. Under PC at 1500 rows the same two arms differ
   by 0.099. If this survives the corpus, the entire "which experiments to
   buy" signal this benchmark measures lives in the pooled reduction, and
   under the authors' own estimator the purchasing task has almost no
   headroom — because the observational sample identifies the core skeleton
   on its own and interventions only orient.
2. **The budget response is nearly flat**: core-20 0.61 → 0.63 → 0.63 at
   k=6/30/45 under the design of record, against PC's 0.18 → 0.22 → 0.23.
   Same reason.

**Absolute level.** Core-20 F1 ≈ 0.49 on random designs against PC's 0.22
at LT k=30: the never-pooled estimator with 10,000 observational rows is a
much better instrument for the core graph. That is not a comparison of
purchases; it is a statement about the judge, and the paper reports it as
one.

**Pre-registered for the LT corpus pass (before it ran):** (a) arm means
converge — the spread across arms at k=30 falls below 0.02; (b) the
coverage rule does NOT resolve above the loop; (c) the marginal gain of a
strong light-source experiment is non-negative, i.e. the anti-prior does
not reproduce when regimes are never mixed.

### Outcome (2026-09-10 night, `runs/rescored-vps-utigsp-lt.parquet`, 769 designs × 3 seeds, 51 min): all three hold

| k | spread of arm means, core-20 (UT-IGSP) | same under PC@1500 | loop − rule (UT-IGSP) | strong-buy slope (UT-IGSP) | strong-buy slope (PC@1500) |
|---|---|---|---|---|---|
| 6 | 0.013 | 0.051 | −0.004 (tie) | −0.003 | −0.022 |
| 30 | 0.015 | 0.077 | −0.002 (tie) | +0.000 | −0.009 |
| 45 | 0.004 | 0.033 | +0.002 (tie) | +0.001 | −0.006 |

- **(a) Convergence — confirmed.** Every arm sits at core-20 F1 0.615–0.642;
  at k=30 the spread is 0.015 and at k=45 it is 0.004. Several arms have
  **zero variance across designs** (`coverage_max` 0.642 ± 0.000, `llm_pc`
  at k=45 0.642 ± 0.000): the estimator returns the same graph whatever was
  bought. 0.642 is its ceiling on this chamber, and almost any k=30 purchase
  reaches it.
- **(b) The rule does not beat the loop — confirmed**, nor does anything
  beat anything by more than 0.008. Three contrasts "resolve" only because
  the variance collapsed (MDEs of 0.003–0.006): `shared_blackboard` −0.005,
  rule vs random +0.008, `coverage_min` vs `coverage_max` −0.006. Report
  them as what they are: differences smaller than a rounding convention.
- **(c) The anti-prior does not reproduce — confirmed.** Within each budget,
  the partial slope of core-20 F1 on the number of STRONG light-source
  buys (controlling for light-source buys overall) is −0.003 / +0.000 /
  +0.001 under UT-IGSP against −0.022 / −0.009 / −0.006 under PC at 1500
  rows; the raw correlation is **+0.25 / +0.23 at k=30/45** under UT-IGSP
  against −0.31 / −0.30 under PC. **The models' "strong root interventions
  give the most signal" prior was right about the chamber and wrong about
  our estimator.** "The LLM arms carry the opposite of the needed
  knowledge" is withdrawn; what they lacked was knowledge of the JUDGE.

**What this does to the paper.** Under the chamber authors' own estimator
the budgeted-selection task has essentially no headroom on the core graph:
the observational sample plus any handful of interventions identifies what
the tests can identify, and purchases only add orientation the ceiling
already includes. Every selection-level finding in this document — the
coverage rule as near-oracle, the oracle headroom, the sensor-setting
regime, the anti-prior — is therefore a property of **PC on pooled data at
a fixed row cap**, the estimator of record, and is reported as such. The
arm-contrast findings survive in the only form they ever had: under one
judge, held fixed, with the judge named. And the contract finding (a floor
on effort) does not depend on the judge at all.

**Two caveats that travel with this.** (1) UT-IGSP scores the 20-variable
core; the 18 apparatus edges, where 78% of PC's budget response lives
(register §28), are invisible to it by construction — so "no headroom"
is a core-graph statement. (2) The result depends on giving the estimator
the observational sample at all; sized like one experiment it still holds,
but an estimator denied any observational data was not tested.

---

## JCI-PC ON THE CORPUS AT 1500 ROWS (2026-09-10 afternoon, VPS/OpenBLAS, `runs/rescored-vps-jci-rows1500.parquet`): the predictions scored, and a defect in the indicator design found and fixed

The same 2,206 designs, 9 seeds, `--estimator jci_pc` (per-VARIABLE
indicators, the design of record when this ran), against PC at the same cap.

**Verdict changes, PC → JCI-PC, both at 1500 rows: 9 of 39 on directed F1,
5 of 39 on the skeleton.** Every change:

| contrast | PC Δ (verdict) | JCI-PC Δ (verdict) | skeleton |
|---|---|---|---|
| LT k=45 `one_shot` − loop | −0.002 (tie) | −0.049 (**R−**) | tie → R− |
| LT k=45 `shared_blackboard` − loop | −0.004 (tie) | −0.019 (**R−**) | tie, tie |
| LT k=45 loop − rule | −0.012 (R−) | **+0.044 (R+)** | tie → **R+** |
| LT k=45 rule − random | +0.021 (R+) | **−0.032 (R−)** | R+ → **R−** |
| LT k=30 loop − rule | −0.032 (R−) | −0.043 (R−) | tie → R− |
| LT k=6 `one_shot` − loop | −0.042 (R−) | −0.032 (R−) | tie → R− |
| WT k=7 `critique` − loop | −0.000 (tie) | −0.035 (R−) | tie, tie |
| WT k=7 loop − rule | −0.026 (R−) | +0.015 (tie) | tie, tie |
| WT k=14 `one_shot` − loop | +0.012 (tie) | −0.035 (R−) | tie, tie |
| WT k=21 `critique` − loop | −0.021 (R−) | +0.001 (tie) | tie, tie |
| WT k=21 `team_varsplit` − `team` | +0.018 (R+) | +0.009 (tie) | R+, R+ |

**Arm means, JCI-PC minus PC, LT:** k=6 every arm +0.005 to +0.027; k=30
every arm +0.018 to +0.030 (`coverage_min` +0.157 — the depth rule, one
variable at three strengths, gains most from a regime column); **k=45 every
arm LOSES, and unequally: loop −0.020, random −0.023, `shared_blackboard`
−0.035, `one_shot` −0.067, `coverage_max` −0.076, `coverage_min` −0.118.**
That inequality is where four of the nine flips come from, including the
one that reverses a headline (the rule falling below the loop AND below
random at LT k=45).

**Prediction scorecard** (written before the file came back, "JCI-PC PROBE"):

1. *Every resolved arm contrast reproduces.* **Partly false**: 9 of 39
   directed, 5 of 39 skeleton. Six of the nine are boundary cases; three at
   LT k=45 are not.
2. *The rule loses ground in proportion to distinct variables bought.*
   **Wrong as stated.** At LT k=45 every arm bought ≈11 light-source
   variables (loop 11.0, rule 11.0, `one_shot` 10.96) and their penalties
   differ four-fold, so the indicator COUNT explains nothing there
   (r = +0.32 the wrong way). What does: **light-source variables bought
   at two strengths and merged into ONE indicator** — r −0.38 directed /
   −0.47 skeleton, OLS **−0.0105 per merged pair** with single-regime light
   buys at +0.0093. `coverage_min_ms` merges 5.0 pairs (−0.118), the rule
   3.8 (−0.076), the loop 2.5 (−0.020). At LT k=30 the penalty tracks
   light-source experiments bought (r −0.71 / −0.74), i.e. regimes, not
   variables. The confound with coverage is real but it runs through
   DEPTH (regimes per variable), not breadth.
3. *Skeleton verdicts move less than directed ones.* **True** (5 vs 9).

**The defect and the fix.** "One indicator per target variable" (jci.py,
decision recorded that morning) puts `red_mid` and `red_strong` rows in one
block that is itself a two-regime mixture — the very thing the indicator
exists to remove. JCI's context variable is the REGIME. `regime_label` now
emits `<variable>@<strength>` on LT and one label per menu entry on WT;
`rescore.py --context regime` selects it and stamps `rescore_context`
(`3b101fa`, 47 tests).

**Probe on the 84 designs at 1500 rows, 3 seeds — the fix does NOT help:**

| chamber, k | PC | JCI per-variable | JCI per-regime |
|---|---|---|---|
| LT 6 | 0.176 | 0.194 | 0.185 |
| LT 30 | 0.379 | **0.410** | 0.380 |
| LT 45 | 0.432 | 0.388 | **0.310** |
| WT 7 / 14 / 21 | 0.177 / 0.175 / 0.196 | 0.196 / 0.185 / 0.206 | 0.199 / 0.192 / 0.210 |

Splitting a merged indicator removes one within-block mixture but adds one
more sparse binary node, and at 1500 rows the second cost exceeds the first
on LT (WT is unchanged: its entries are already one regime each). The merged-
pair correlation was genuine; its counterfactual was not. **Per-variable
stays the JCI-PC design of record; per-regime is queued at 5000 rows on the
LT k=30/45 subset, the only cap where a sparse indicator might be cheap
enough for the split to pay.** Third lesson of the day in the same shape as
the first two: a correlate that explains a penalty is not a fix until the
counterfactual is run.

**What stands regardless of the indicator design**, because it holds under
PC at both caps and under JCI-PC: no LLM arm beats the rule at LT k=6/30 or
WT k=14/21; `one_shot` ≥ loop at LT k=30; `team_varsplit` > `team` at LT
k=30 (+0.078 under JCI); `coverage_min` ≪ `coverage_max` everywhere. What
is estimator-sensitive: everything at LT k=45, `critique` everywhere, the
WT k=21 varsplit confirmation (R+ under PC-1500 and on every skeleton
reading; tie under JCI directed).

---

## THE TWO-CAP CORPUS RE-SCORE (2026-09-10, VPS/OpenBLAS, `runs/rescored-vps-rows300.parquet`, `runs/rescored-vps-rows1500.parquet`): arm contrasts are NOT cap-invariant on directed F1 — they are on the skeleton

The twelve M7 source files (2,206 distinct designs, 9 PC seeds, $0) re-scored
on ONE machine at `--pc-max-rows 300` and `1500` (`rescore.py --pc-max-rows`,
`14ab67c`). Every headline contrast, design-clustered, unequal-n MDE:

| contrast | n | Δ @300 (MDE) | Δ @1500 (MDE) | directed verdict 300 → 1500 | skeleton verdict 300 → 1500 |
|---|---|---|---|---|---|
| LT k=6 `one_shot` − `llm_pc` | 30/30 | -0.047 (0.025) | -0.042 (0.026) | **R−** → **R−** | tie → tie |
| LT k=6 `critique` − `llm_pc` | 30/30 | -0.010 (0.026) | -0.006 (0.028) | tie → tie | tie → tie |
| LT k=6 `shared_blackboard` − `llm_pc` | 30/30 | -0.058 (0.023) | -0.047 (0.027) | **R−** → **R−** | **R−** → **R−** |
| LT k=6 `llm_pc` − `coverage_max_ms` | 30/30 | +0.037 (0.029) | +0.026 (0.032) | **R+** → tie ◀ | tie → tie |
| LT k=6 `coverage_max_ms` − `random` | 30/30 | -0.001 (0.030) | -0.007 (0.037) | tie → tie | tie → tie |
| LT k=6 `coverage_min_ms` − `coverage_max_ms` | 30/30 | -0.014 (0.028) | +0.005 (0.034) | tie → tie | tie → tie |
| LT k=30 `one_shot` − `llm_pc` | 6/70 | +0.002 (0.019) | +0.038 (0.028) | tie → **R+** ◀ | tie → tie |
| LT k=30 `critique` − `llm_pc` | 30/70 | -0.015 (0.014) | +0.022 (0.019) | **R−** → **R+** ◀ | tie → tie |
| LT k=30 `shared_blackboard` − `llm_pc` | 30/70 | -0.020 (0.013) | -0.022 (0.022) | **R−** → tie ◀ | **R−** → **R−** |
| LT k=30 `llm_pc` − `coverage_max_ms` | 70/30 | -0.001 (0.010) | -0.032 (0.014) | tie → **R−** ◀ | tie → tie |
| LT k=30 `coverage_max_ms` − `random` | 30/30 | +0.065 (0.020) | +0.099 (0.027) | **R+** → **R+** | **R+** → **R+** |
| LT k=30 `coverage_min_ms` − `coverage_max_ms` | 30/30 | -0.100 (0.014) | -0.241 (0.017) | **R−** → **R−** | **R−** → **R−** |
| LT k=30 `team_varsplit` − `team` | 30/40 | +0.042 (0.018) | +0.057 (0.019) | **R+** → **R+** | **R+** → **R+** |
| LT k=45 `one_shot` − `llm_pc` | 24/30 | -0.007 (0.016) | -0.002 (0.014) | tie → tie | tie → tie |
| LT k=45 `critique` − `llm_pc` | 30/30 | -0.015 (0.019) | +0.010 (0.013) | tie → tie | tie → tie |
| LT k=45 `shared_blackboard` − `llm_pc` | 30/30 | -0.002 (0.012) | -0.004 (0.010) | tie → tie | tie → tie |
| LT k=45 `llm_pc` − `coverage_max_ms` | 30/30 | -0.001 (0.013) | -0.012 (0.011) | tie → **R−** ◀ | tie → tie |
| LT k=45 `coverage_max_ms` − `random` | 30/30 | +0.017 (0.015) | +0.021 (0.016) | **R+** → **R+** | tie → **R+** ◀ |
| LT k=45 `coverage_min_ms` − `coverage_max_ms` | 30/30 | -0.009 (0.012) | -0.042 (0.012) | tie → **R−** ◀ | tie → **R−** ◀ |
| WT k=7 `one_shot` − `llm_pc` | 32/50 | +0.009 (0.023) | +0.014 (0.026) | tie → tie | tie → tie |
| WT k=7 `critique` − `llm_pc` | 49/50 | +0.001 (0.022) | -0.000 (0.024) | tie → tie | tie → tie |
| WT k=7 `shared_blackboard` − `llm_pc` | 50/50 | +0.001 (0.021) | -0.000 (0.026) | tie → tie | tie → tie |
| WT k=7 `llm_pc` − `wt_coverage_max` | 50/50 | -0.024 (0.020) | -0.026 (0.024) | **R−** → **R−** | tie → tie |
| WT k=7 `wt_coverage_max` − `random` | 50/50 | +0.003 (0.020) | +0.018 (0.023) | tie → tie | tie → tie |
| WT k=7 `wt_coverage_min` − `wt_coverage_max` | 44/50 | -0.067 (0.015) | -0.081 (0.019) | **R−** → **R−** | **R−** → **R−** |
| WT k=14 `one_shot` − `llm_pc` | 34/100 | -0.006 (0.023) | +0.012 (0.020) | tie → tie | tie → tie |
| WT k=14 `critique` − `llm_pc` | 50/100 | -0.023 (0.021) | -0.004 (0.018) | **R−** → tie ◀ | tie → tie |
| WT k=14 `shared_blackboard` − `llm_pc` | 50/100 | -0.005 (0.021) | +0.016 (0.018) | tie → tie | tie → tie |
| WT k=14 `llm_pc` − `wt_coverage_max` | 100/50 | +0.003 (0.019) | -0.014 (0.018) | tie → tie | tie → tie |
| WT k=14 `wt_coverage_max` − `random` | 50/50 | +0.023 (0.018) | +0.028 (0.022) | **R+** → **R+** | **R+** → **R+** |
| WT k=14 `wt_coverage_min` − `wt_coverage_max` | 50/50 | -0.073 (0.019) | -0.043 (0.022) | **R−** → **R−** | **R−** → **R−** |
| WT k=14 `team_varsplit` − `team` | 50/50 | -0.000 (0.023) | +0.016 (0.020) | tie → tie | tie → tie |
| WT k=21 `one_shot` − `llm_pc` | 30/100 | -0.012 (0.025) | -0.002 (0.021) | tie → tie | tie → tie |
| WT k=21 `critique` − `llm_pc` | 50/100 | -0.008 (0.023) | -0.021 (0.017) | tie → **R−** ◀ | tie → tie |
| WT k=21 `shared_blackboard` − `llm_pc` | 50/100 | -0.001 (0.020) | -0.002 (0.018) | tie → tie | tie → tie |
| WT k=21 `llm_pc` − `wt_coverage_max` | 100/50 | -0.026 (0.018) | -0.038 (0.018) | **R−** → **R−** | **R−** → **R−** |
| WT k=21 `wt_coverage_max` − `random` | 50/50 | +0.056 (0.017) | +0.059 (0.018) | **R+** → **R+** | **R+** → **R+** |
| WT k=21 `wt_coverage_min` − `wt_coverage_max` | 50/50 | -0.074 (0.019) | -0.067 (0.018) | **R−** → **R−** | **R−** → **R−** |
| WT k=21 `team_varsplit` − `team` | 124/132 | +0.013 (0.015) | +0.018 (0.013) | tie → **R+** ◀ | **R+** → **R+** |

`R+` = first arm resolved above the second; `R−` below; ◀ = the verdict
changes with the cap. **Directed F1: 10 of 39 verdicts flip. Skeleton F1:
2 of 39**, both at LT k=45 and both toward MORE separation at 1500 rows.

**What the 1500-row estimator says, claim by claim.**

- **The coverage headline gets stronger.** At 300 rows the loop beat the rule
  at LT k=6 (+0.037, resolved) and tied it elsewhere on LT. At 1500 rows the
  LT k=6 win is a tie (+0.026, MDE 0.032), and the RULE beats the loop at
  LT k=30 (−0.032, resolved) and k=45 (−0.012, on the bound), as it already
  did at WT k=7 and k=21. **No LLM arm beats the rule at either cap; at 1500
  rows the rule beats the loop at four of six points.** The rule's escape at
  the smallest budgets (tie with random at LT k=6, WT k=7) is unchanged.
- **The record claim holds and, if anything, reverses.** `one_shot` ties the
  loop at five points at both caps and loses only at LT k=6 (−0.047 / −0.042).
  At LT k=30 and 1500 rows it is resolved ABOVE the loop on directed F1
  (+0.038, MDE 0.028; six distinct designs all at 0.435–0.466 against the
  loop's 0.415) while the skeleton says tie (−0.013). Orientation, not
  selection — say "ties or beats".
- **`critique` is cap-chaotic and must be reported as a tie.** Directed F1:
  LT k=30 goes from resolved-below (−0.015) to resolved-ABOVE (+0.022); WT
  k=14 from resolved-below to tie; WT k=21 from tie to resolved-below. Its
  skeleton verdict is a tie at every point at both caps. Third flip of this
  cell; the standing instruction ("stop re-adjudicating") now has its reason:
  the directed verdict is orientation noise.
- **`shared_blackboard` below the loop at LT k=6 and k=30 on the skeleton at
  both caps** (−0.038/−0.043, −0.016/−0.035, all resolved); directed LT k=30
  sits exactly on its bound at 1500 (−0.022, MDE 0.022). The WT ties hold.
- **`team_varsplit`: LT k=30 resolved at both caps (+0.042 → +0.057).** WT
  k=14 tie at both. **WT k=21 — the n=132 confirmation — resolves at 1500
  rows (+0.018, MDE 0.013) and on the SKELETON at both caps (+0.017 at 300,
  +0.030 at 1500)**, having read +0.013 / MDE 0.015 on the pre-registered
  directed-300 analysis. Report it as: does not clear the house bar on the
  pre-registered analysis; clears it under two of three alternative readings;
  the prediction (+0.0149) is inside every interval. Do not switch bars.
- **Breadth-vs-depth (`coverage_min` − `coverage_max`) widens at 1500** (LT
  k=30 −0.100 → −0.241); the one-per-variable rule's advantage is larger,
  not smaller, when the estimator has power.

**Consequence for register §34's wording.** "Arm contrasts stand because
every arm ran under one estimator" was too strong. Every contrast is FAIR at
either cap, but which ones resolve depends on the cap for a quarter of them
on directed F1 — mostly boundary cases, and mostly in the direction of more
separation at 1500. **On skeleton F1 the verdicts are cap-invariant to two
boundary cases**, consistent with §28's finding that the skeleton has ~1.7×
the signal-to-noise of the directed score. Rule: report every arm contrast at
both caps and on both metrics; a directed flip whose skeleton verdict holds is
orientation, and orientation is where PC's noise lives.

**And the BLAS finding, at the design level, is gone.** The same 2,207
designs re-scored at 300 rows on Accelerate (`rescored-single-backend`, 5 Sep)
and on OpenBLAS (this file) agree on the 9-seed design mean to the digit on
**2,202 of 2,207**; the remaining five differ by at most 0.025; correlation
1.0000; all 39 contrasts give the same delta to three decimals. Register §31's
cell-level divergence (0.38 vs 0.29 on one seed) is real and averages out at
nine seeds. The reproducibility statement can now say: design-level, 9-seed
scores are backend-invariant; single-seed cell scores are not.

---

## WHY STRONG INTERVENTIONS HURT (2026-09-10, local/Accelerate, `runs/mixture-probe-lt.parquet`, `runs/dilution-probe-lt.parquet`): pooled regimes, not the row cap and not the mean shift

Two LLM-free ladders, 9 PC seeds each, built to say WHICH part of the harness
makes a strong light-source experiment score badly. Register §34 had shown
the row cap reorders selections; this asks what the cap is interacting with.

**Ladder 1 — the source's own edges.** For each of `red`, `green`, `blue` at
`mid` and `strong`: PC on the experiment ALONE; on `reference` + experiment
POOLED as the pipeline pools; and on the same pool with every column CENTRED
within its block first (mean shift removed, within-block variation kept).

| strength | mode | rows | recall of source's out-edges | false positives |
|---|---|---|---|---|
| mid | alone | 1500 / all | 0.286 | 14.7 |
| mid | pooled | 1500 / all | 0.280 / 0.238 | 14.9 / 20.0 |
| mid | centred | 1500 / all | 0.275 / 0.238 | 18.3 / 21.8 |
| strong | alone | 1500 / all | 0.286 | 13.3 |
| strong | pooled | 1500 / all | 0.286 / 0.286 | 17.7 / 18.8 |
| strong | centred | 1500 / all | 0.249 / 0.243 | 16.2 / 20.6 |
| any | any | 300 | 0.185–0.243 | 14.6–17.6 |

- Strength does not matter for the source's own edges: `mid` and `strong`
  recover the same fraction, alone or pooled.
- The strong block ALONE is fine (recall equal to mid, fewer false
  positives). The regime is not the problem; mixing regimes is.
- Pooling adds false positives and **centring does not remove them** — so
  in a TWO-block pool the extra edges are not the between-block mean shift.
  (This does NOT generalise to many-block pools: see the JCI-PC probe below,
  where indicator columns DO prevent the large-n collapse. An earlier draft
  of this section said an indicator "cannot absorb them either"; withdrawn
  the same day, by measurement.)
- 300 rows is a power floor in every mode, alone included.

**Ladder 2 — the OTHER inputs' edges.** Base pool `reference`, `green_mid`,
`blue_mid`, `t_ir_1_mid`, `osr_c_mid`; add nothing, `red_mid` or
`red_strong`; read the recall of `green`'s and `blue`'s true out-edges.

| rows | added | recall green | recall blue | false positives | F1 |
|---|---|---|---|---|---|
| all (~6,000) | none | 0.000 | 0.429 | 27.0 | 0.194 |
| all | red_mid | 0.286 | 0.286 | 27.0 | 0.174 |
| all | red_strong | **0.000** | **0.000** | 30.0 | **0.067** |
| 1500 | none | 0.222 | 0.254 | 20.9 | 0.172 |
| 1500 | red_mid | 0.111 | 0.270 | 18.6 | 0.166 |
| 1500 | red_strong | 0.079 | 0.254 | 19.1 | 0.166 |
| 300 | any | 0.03–0.06 | 0.14–0.21 | 16.1–16.4 | 0.133–0.144 |

**The harm grows with rows.** With every row used, the strong block wipes
out both other inputs' edges and F1 falls from 0.194 to 0.067; at 1500 rows
the damage is partial; at 300 it is invisible under the power floor. Variance
dilution under a cap would have gone the other way (recovered with rows).

**What this settles.**

1. The strong-intervention penalty is **not a row-cap artefact** — a larger
   cap makes it worse. This is the mechanism behind §34's non-monotone row
   response: more rows give Fisher-Z more power to find the misfit of one
   linear-Gaussian model to two regimes with different covariance.
2. In a two-block pool it is **not a mean shift** (centring is inert). In
   the 30–45-block pools the arms actually buy, **one context indicator per
   intervened variable removes the large-n collapse** (JCI-PC probe, next
   section): PC at 5000 rows falls to 0.273 / 0.255 at LT k=30 / 45 while
   JCI-PC holds 0.376 / 0.418 and its skeleton keeps rising with rows.
3. It is **not the strong regime in particular**: alone, at 1,000 rows, the
   strong experiment is as recoverable as the mid one. **But it is partly
   the chamber's data meeting a linear-Gaussian test, even in ONE regime**
   (measured 2026-09-10 evening): PC on the reference run ALONE scores
   core-20 F1 0.177 / 0.205 / 0.186 / **0.114** at 300 / 1,000 / 3,000 /
   10,000 rows, false positives 15 → 27. The inputs are uniform and the
   sensor response is not exactly linear, so a partial-correlation test with
   enough power reads nonlinear residual dependence as edges. Pooling
   regimes AMPLIFIES that misfit (ladder 2's collapse is far sharper than
   the single-regime decline); it does not create it alone. UT-IGSP shows
   the same signature on its observational sample (core 0.49 at 10,000 rows,
   0.63 at 1,000), so the effect is the test family, not PC's search.
4. It IS a property of **pooled-regime estimation that ignores the regime**
   — the reduction this harness applies. The models' "strong root
   interventions give signal-to-noise" prior is right about the regime and
   wrong about the estimator. Whether an estimator that KNOWS the regime
   (JCI-PC at a large cap, or UT-IGSP/GIES which never pool) ranks strong
   interventions differently is now a runnable question, not a deferred one.

**Rules.** State the anti-prior as an estimator-relative finding. Never quote
a "more rows is better" default for ANY Gaussian-test estimator on chamber
data, pooled or not; sweep it.
When a penalty for adding data appears, test alone / pooled / centred before
naming a mechanism — the first two explanations offered here (saturation,
then mean-shift mixture) were both wrong and both plausible.

---

## JCI-PC PROBE (2026-09-10, local/Accelerate, `runs/jci-probe.parquet`, `runs/jci-probe-rows5000.parquet`): a second estimator that knows the regime

`jci.py` + `rescore.py --estimator jci_pc`: the plain PC on the pooled table
widened by one 0/1 column per intervened variable, with every edge INTO an
indicator forbidden (Joint Causal Inference, Mooij, Magliacane & Claassen,
JMLR 2020, assumption 0 only — assumption 3, declaring the mutually exclusive
indicators adjacent, is unenforceable in causal-learn's skeleton phase and
was removed after its own test showed it inert). Indicators are stripped
before scoring. Apparatus indicators are dropped as collinear with the
setting they mark unless the setting was bought at two strengths, so the
surviving indicators are mostly the sampled light-source inputs.

**84 corpus designs (14 per chamber × budget), 3 seeds, JCI-PC minus PC:**

| chamber, k | 300 rows | 1500 rows | 5000 rows (LT only) |
|---|---|---|---|
| LT 6 | +0.009 | +0.019 | +0.018 |
| LT 30 | −0.021 | **+0.032** | **+0.103** |
| LT 45 | −0.128 | −0.044 | **+0.163** |
| WT 7 | +0.016 | +0.019 | — |
| WT 14 | −0.002 | +0.010 | — |
| WT 21 | −0.026 | +0.010 | — |

98% of design × seed cells differ; mean |Δ| 0.053. Three mechanisms, each
measured:

1. **Orientation, not skeleton, at 1500 rows.** LT k=30: directed +0.032,
   skeleton +0.005. A forced C→X edge lets Meek's rule 1 orient X—Y whenever
   C is not adjacent to Y, and the scorer charges an unoriented edge as
   TP+FP. Core-20 F1 moves +0.017.
2. **An indicator penalty at small caps.** Δ correlates −0.58 (300 rows) /
   −0.48 (1500) with the number of range-shifting buys: each indicator is a
   sparse binary node (≈10 ones at 300 rows) that adds tests and forks. This
   is CONFOUNDED WITH VARIABLE COVERAGE — the coverage rule buys the most
   indicators — so JCI-PC at 300 rows must never adjudicate the rule.
3. **Monotone in rows where PC is not.** LT, same 42 designs:

| k | rows | PC | JCI-PC | PC skeleton | JCI-PC skeleton |
|---|---|---|---|---|---|
| 30 | 300 / 1500 / 5000 | 0.387 / 0.379 / **0.273** | 0.366 / 0.410 / 0.376 | 0.447 / 0.481 / 0.391 | 0.397 / 0.486 / 0.469 |
| 45 | 300 / 1500 / 5000 | 0.413 / 0.432 / **0.255** | 0.285 / 0.388 / **0.418** | 0.460 / 0.529 / 0.357 | 0.315 / 0.452 / **0.516** |

   PC's collapse past 1500 rows (register §34) is the pooled-regime misfit of
   the previous section given enough power to find it; the indicators block
   it. JCI-PC's natural cap is therefore LARGE, the reverse of PC's.

**How to read the corpus run** (queued on the VPS at 1500 rows; pre-registered
2026-09-10 before any file came back): (1) every resolved arm-vs-arm verdict
reproduces, because the orientation gain is shared by all arms; (2) the
coverage rule loses ground in proportion to distinct variables bought — the
indicator penalty, a harness signature, not a finding about coverage; (3)
skeleton verdicts move less than directed ones; a directed flip whose
skeleton verdict holds is orientation. Selection-level claims (oracle
headroom, the anti-prior) are read under JCI-PC ONLY at a cap where its
indicator penalty is gone, i.e. ≥1500 rows, and reported beside PC's.

---

## THE 1500-ROW ORACLE (2026-09-10, VPS/OpenBLAS, `runs/oracle-probe-rows1500-lt-*`): headroom at the ends, a tie in the middle

Re-derivation of the LT oracle with `--pc-max-rows 1500` (register §34),
same procedure (greedy to k=45 at search seeds 0–4, one-swap gated on the
noise floor, static ranking over 20 contexts, everything re-scored at
seeds 100–108). **Compare only within this file** — it is OpenBLAS; the
300-row probe and the corpus are Accelerate.

| k | coverage rule | random | ranking top-k | greedy(+swap) set, fresh | ranking − rule [MDE] | set − rule [MDE] |
|---|---|---|---|---|---|---|
| 6 | 0.152 ± 0.041 | 0.181 | 0.248 | **0.338** | **+0.096 [0.038] R** | **+0.185 [0.090] R** |
| 30 | 0.447 ± 0.015 | 0.324 | 0.414 | 0.475 | **−0.033 [0.018] R** (ranking is WORSE) | +0.028 [0.032] below MDE |
| 45 | 0.429 ± 0.013 | 0.411 | 0.432 (pooled 0.452) | **0.497** | +0.003 / **+0.023 [0.017] R** | **+0.068 [0.029] R** |

**Verdict.** "Coverage is a plateau, not the ceiling" **survives at k=6
and k=45 and fails at k=30** — the middle budget, where every headline
contrast of the pillar lives. At k=30 the best set found sits +0.028 above
the rule with an MDE of 0.032 (one design vs ten rule draws), and the
static ranking is resolved *below* the rule. The 300-row picture
(headroom at all three budgets, +0.046 by ranking at k=30) does not
replicate at the middle budget. State it as: **at a well-set estimator the
coverage rule is within noise of the best known selection at the middle
budget, and beatable at the small and large ones.**

**What the 1500-row oracle buys** — and what it does not. The sensor-setting
depth regime is gone: the k=30 set covers **22 distinct variables** (rule:
30; 300-row oracle: 15), families t 10 / diode 6 / v 5 / osr 3 / l 2 /
pol 2 / green 1 / reference, 19 of 30 at mid strength and 6 weak. The
residual advantage at k=45 is coverage plus a preference for apparatus
entries at mid strength and an aversion to `osr_*` and `red_*` (per-family
mean gain at k=30: reference +61, diode +8, v +6, t −1, osr −6, red −11
×10⁻³). `rule_no_strong_sources` — the coverage rule minus strong
light-source entries — captures +0.025 of the +0.068 at k=45 (resolved),
and `rule_mid_only` +0.060 of +0.185 at k=6 (resolved); at k=30 neither
moves. **Also new at 1500 rows: the coverage rule at k=6 (0.152) is BELOW
random (0.181)** — round-robin over 30 variables with 6 picks buys six
singletons, and at this cap the reference run alone is worth more.

**Arm purchases on this scale.** Only informative at k=6, where marginal
gains are large: `llm_pc` 4.7 and `critique` 4.6 ×10⁻³ vs random −0.8 (sd
≈ 5, n=30, MDE ≈ 3.6) — **the loop's purchases ARE better than random at
the small budget on the 1500-row scale**, consistent with its resolved
k=6 win over the rule at 300 rows. At k=30 and k=45 the per-experiment
gains are within ±1×10⁻³ of zero for every arm (sd 0.7): the scale is
flat and says nothing.

**Winner's curse is small here** (search 0.500 → fresh 0.475 at k=30;
0.506 → 0.497 at k=45), unlike the 300-row run (0.474 → 0.432), which is
itself a sign the 300-row search was optimising noise.

**Status of the 2026-09-09 claims after this run.**

| claim | 300 rows | 1500 rows | paper |
|---|---|---|---|
| headroom above the rule at every budget | yes (5/6 contrasts) | k=6 and k=45 yes; k=30 tie | "beatable at the ends, within noise in the middle" |
| the residual is sensor-setting depth | yes (15 vars of 30) | no (22 of 30, coverage-like) | withdrawn |
| the models' prior points the wrong way | ρ −0.4 | not re-run; their "one strong per target" ≈ rule ≈ best at k=30 | withdrawn as stated |
| feedback arm beats the loop | +0.027 R | +0.045 R (local re-score) | stands, strengthened |
| no LLM arm beats the rule | yes | yes (loop −0.055 R at k=30, local re-score) | stands |

---

## WHAT THE HEADROOM IS (2026-09-09, evening): a one-line rule claims two-thirds of it, data-only learners claim none, and the model's prior points the wrong way

> **CONDITIONAL ON `pc_max_rows=300` — see register §34 (found the same
> night).** At 1500 rows the coverage rule scores 0.460 and the 300-row
> oracle ranking 0.394, the sensor-setting rule 0.386. Everything in this
> section and the oracle-probe section below is a statement about the
> estimator at its 300-row cap, not about the chamber. The arm contrasts
> stand (adaptive − loop is +0.045 at 1500 rows, resolved). A 1500-row
> oracle is being derived on the VPS; until it lands, the coverage rule is
> the best policy we hold and "plateau, not ceiling" is withdrawn as a
> task property.


Three LLM-free probes and one $0.37 LLM probe, all LT, all scored at PC
seeds 100–108 like the oracle. Files: `runs/learners-lt.parquet`,
`runs/depth-rule-lt.parquet`, `runs/llm-prior-lt.parquet` (+`-2`).
Scripts in the session scratchpad (`learners.py`, `depth_rule.py`,
`llm_prior.py`); worth promoting to the pipeline if the paper quotes them.

**1. Data-only learners do not climb past the rule.** Every learner sees
only the data it bought. LT k=30, n=10 rule seeds:

| learner | F1 | vs rule 0.437 [MDE] | purchases on oracle scale (×10⁻³) |
|---|---|---|---|
| uncertainty sampling (bootstrap edge instability, B=8) | 0.267 ± 0.021 | **−0.170 [0.023] RESOLVED** | 5.9 |
| uncertainty inside coverage | 0.434 ± 0.014 | −0.003 [0.019] | 9.7 |
| credit-assignment bandit over (family, strength) | 0.382 ± 0.044 | **−0.056 [0.041] RESOLVED** | 9.2 |
| perfect family-level prior, one entry per variable (uses ground truth) | 0.434 ± 0.019 | −0.003 [0.022] | 10.0 |

Same picture at k=6 and k=45 (all learners ≤ rule; uncertainty −0.025
resolved at k=45). Pure uncertainty sampling fails for an instructive
reason: instability rewards the experiments that CREATE spurious edges, so
it buys every strong light-source entry (5.0 of 5 possible). And a perfect
family ordering that still covers every variable ties the rule — so the
headroom is neither a better estimate nor a better family order.

**2. The headroom is a different regime.** The oracle ranking's top-30
covers only **15 distinct variables**: 27 of 30 picks are sensor-setting
experiments (`t_*` ×18, `diode_*` ×9), the same variable bought at two or
three strengths. Testing that as a rule, n=10, k=30:

| rule | F1 | vs coverage rule [MDE] | rule→oracle | purchases (×10⁻³) |
|---|---|---|---|---|
| all 27 sensor-setting entries + 3 other apparatus | 0.462 ± 0.011 | +0.024 [0.017] RESOLVED | 53% | 17.6 |
| 30 random from sensor-setting + `v_*` + reference (34) | 0.464 ± 0.010 | +0.027 [0.017] RESOLVED | 59% | 17.1 |
| **sensor-setting mid/strong first (24), fill from the 34** | **0.468 ± 0.018** | **+0.031 [0.021] RESOLVED** | **67%** | 17.5 |
| 30 random from ALL apparatus incl. `osr_*` (48) | 0.425 ± 0.022 | −0.013 [0.024] | −28% | 14.0 |

**This corrects the oracle-probe section's "a one-line rule recovers some
of it at the ends and none in the middle"** — the rules tried there were
all coverage-first. A rule that ABANDONS coverage of the light sources,
polarisers, LED currents and `osr_*` and spends the freed budget on repeat
purchases of the sensor settings is one line long and gets two-thirds of
the way to the oracle, with purchases scoring 17.5 against the oracle's
own 17.8.

**3. Why, mechanically (measured on the data, not argued).** In EVERY LT
experiment the same 20 columns vary: `red`, `green`, `blue`, `current`,
`pol_1`, `pol_2`, `angle_1`, `angle_2`, the six sensors and the six `l_*`
— whatever the experiment is named. The intervened apparatus setting does
NOT vary inside its own experiment (`t_ir_2` is the constant 1.0 in
`uniform_t_ir_2_mid` and the constant 3.0 in `uniform_reference`); it
varies only ACROSS the pool, as a two-level contrast, once its experiment
is bought. Consequences: (a) a light-source experiment adds no new
variation in its own variable — it shifts the range (`red` 171–255 in
`red_strong` vs 0–85 at reference). **The sensors do NOT saturate under
it** (measured: sensor sd and corr(red, ir_1) are 0.78 in `red_strong` vs
0.77 at reference; no readings pinned at a ceiling), so the earlier
"pushes sensors off the linear regime" was an assumption and is
RETRACTED. What is measured instead: the 27 sensor-setting entries + 2
`v_*` score **0.510** at 9 fresh seeds — above the oracle ranking's
top-30 (0.483) — and adding ANY 30th experiment lowers it (`+red_strong`
0.440, `+red_mid` 0.455, `+green_strong` 0.460, `+l_11_mid` 0.456,
`+reference` 0.467); `red_strong` hurts most by LOSING input→sensor edges
(9.8 → 6.7 found of the 11 input sources' edges) with 4 more false
positives, not by spurious sensor–sensor edges (3.0 → 4.1). Whether that
is a property of pooling shifted regimes or of PC's 300-row subsample
(`pc_max_rows`) is being tested; if the latter, part of the oracle
headroom is a harness setting and belongs in the register;
(b) the 18 apparatus settings are the only purchases that add information,
each as one two-level contrast, so one entry per setting is not enough and
depth pays; (c) "breadth beats depth" (WT, `wt_coverage_min`) is a
statement about the fat drivers there, not a law — on LT depth on the
sensor settings beats breadth. `osr_*` is the exception among apparatus
settings (family gain +2.8 vs `t` +17.3, `diode` +20.1); including it
costs 0.04.

**4. The models' prior points the wrong way — and it is not a capability
gap.** Asked with no data to rank all 59 entries by informativeness (names
only, and with a one-paragraph chamber description), reasoning effort high,
five draws per condition, `runs/llm-prior-lt-all.parquet`, $0.87 total:

| model | condition | n | Spearman vs oracle (min…max) | top-30 purchases (×10⁻³; random 9.7, oracle 17.8) | top-30 F1 (rule 0.437) |
|---|---|---|---|---|---|
| `deepseek-v4-flash-0731` | names only | 4 | **−0.37** (−0.50…−0.12) | 5.7 | **0.323** (below random 0.369) |
| | + description | 5 | −0.22 (−0.26…−0.14) | 9.1 | 0.438 |
| `glm-5.3-flash` | names only | 5 | +0.07 (−0.02…+0.15) | 9.3 | 0.421 |
| | + description | 5 | −0.15 (−0.27…+0.02) | 9.5 | 0.433 |
| `gpt-5.6-sol` (frontier) | names only | 5 | **−0.28** (−0.37…−0.24) | 9.4 | 0.440 |
| | + description | 5 | −0.26 (−0.36…−0.04) | 9.4 | 0.437 |

Every one of 29 parsed draws across three models and two vendors puts the
five strong light-source and polariser interventions in its top 30, and
all give the same reason: "strong interventions on the roots give the
largest signal-to-noise for Fisher-Z". The oracle ranks those five
55th–59th of 59. The frontier model is not better — it is more
consistently wrong (sd 0.06) — and lands its purchases at exactly random's
level because it executes coverage tidily ("the reference plus one strong
intervention per target"). GLM is the only model near zero, for the same
reason. DeepSeek's four empty-content draws (of 14) are the register §8
failure mode and are excluded. **The LLM arms do not merely lack the
relevant knowledge; they carry its opposite, at every model scale we can
buy** — which is why `team` scores resolved BELOW random on the oracle
scale and why no LLM arm's purchases beat a random draw on LT. The fix is
therefore not a better model; it is documentation or learning (item 5).

**4b. Documentation works for the frontier model and not for the flash
model.** The same ranking prompt with a paragraph quoted from the dataset
README (all manipulable inputs sampled independently in every experiment;
mid/strong shift one input's range; apparatus-setting experiments fix one
setting) — documentation, not the answer:

| model | n parsed | Spearman (min…max) | purchases (×10⁻³) | top-30 F1 |
|---|---|---|---|---|
| `deepseek-v4-flash-0731` | 2 of 5 (3 empty) | −0.15 (−0.19…−0.12) | 9.4 | 0.446 |
| `gpt-5.6-sol` | 5 of 5 | **+0.32** (+0.06…+0.68) | 11.9 (two draws at 15.4) | 0.446 ± 0.021 |

**Reading these files: filter on `n_parsed == 59` before averaging.** The
Parquet retains the unparsed draws, and an empty response scores an identical
ρ = +0.0857 every time — the degenerate fallback ranking, not a measurement.
Averaging all five deepseek rows gives −0.01 and reverses the conclusion of
this table; the two rows with parsed content give −0.15. (Caught 2026-09-20
after the naive mean was quoted in a spec.)

sol's rationale flips to the correct one — "fixed-setting interventions
rank highest because those variables otherwise have no variance" — in 3
of 5 draws (those three buy zero strong light-source entries); the other
two revert to coverage. DeepSeek, given the identical text, restates its
belief in the document's own words ("larger distributional shifts, more
detectable dependencies"). **So no model HAS the knowledge, and only the
frontier model can DERIVE it from the manual, and not reliably.** Files
`runs/llm-prior-lt-protocol-*.parquet`, $0.59.

**5. What this does to the learnability question.** The signal that
separates the oracle from the rule — which columns vary within an
experiment and which only across the pool — is visible in the bought data
after ONE purchase. It is learnable in principle and cheaply. The
adaptive-feedback arm never saw it: its summary was coverage-shaped (edges
found; variables unreached). And a prior that must be overridden makes the
feedback's job harder, not easier. The next feedback design should tell the
model exactly this (per experiment: what varied, what did not, whether the
range moved) and nothing about coverage — a pre-registrable prediction that
it clears the rule. Not required for the AAMAS submission.

**Also corrects** oracle-probe item 5 below ("A one-line rule built from
that recovers some of it at the ends and none in the middle") — true of
coverage-first rules only.

---

## THE ADAPTIVE-FEEDBACK ARM (2026-09-09): the headroom is partly learnable without ground truth — and the effect is small

The oracle probe (next section) left one question that decides how the
paper reads: is the headroom above the coverage plateau *learnable* by an
agent that never sees the ground truth, or is it visible only to an oracle
that does? `adaptive_feedback` is the loop (`llm_pc`) with one change: every
five purchases it runs PC on the data bought so far and puts a menu-keyed
summary of the current estimate in the selection prompt (edges found so far;
which menu entries perturb variables the estimate has not yet connected).
Same budget, same call count, same contract. Pre-registered in spec §8.7
row 7 before launch (commit `33dcc6d`): LT k=30, n=30, interleaved with a
fresh `llm_pc` control in the same sweep so provider drift cannot land on one
arm. `runs/m7-adaptive-lt.parquet`, 60/60 ok, $6.15, 1.2 h on six workers,
`deepseek-v4-flash-0731`, macOS/Accelerate (matching the re-scored corpus).

**The two pre-registered predictions split**, re-scored at 9 PC seeds and
clustered by distinct design (30 distinct designs for the adaptive arm, 29
for the loop):

| prediction | measured | MDE | verdict |
|---|---|---|---|
| P1: purchases above random on the oracle marginal-gain scale (random 9.7×10⁻³) | adaptive **10.6×10⁻³**, Δ **+0.81×10⁻³** | 0.79×10⁻³ | **RESOLVED**, on the boundary (ratio 1.02; Welch p=0.0065). Same-sweep loop: 9.5×10⁻³, Δ −0.26, ns. |
| P2: F1 above the coverage rule (0.437 at fresh seeds) | adaptive **0.445**, Δ **+0.008** | 0.017 | **below MDE — not supported** |

Against the same-sweep loop the arm resolves cleanly: **+0.027 F1
(0.445 vs 0.418), MDE 0.013, 2.1× the bound**. Core-20 moves the same way
but does not resolve (+0.013, MDE 0.015; 0.236 vs 0.223, rule 0.228).

**How to read it.** The arm did what the oracle said an agent could do
and the coverage plateau said it could not: its purchases score above
random on the oracle's own scale, the first LLM arm on LT to do so, and it
beats the loop it is built from. But it covers **10% of the random→oracle
range** on the purchase scale and **17% of the rule→oracle headroom** in F1
(0.437 → 0.483). It reaches the plateau; it does not climb past it. The
paper's sentence is therefore: *feedback from the data is the first thing
that moves an LLM arm off the random line on the oracle scale, and the
first single-loop change that resolves above the loop at the middle
budget — and it is still not enough to beat a ten-line coverage rule.* The
oracle headroom is real and partly learnable, and most of it is still
unclaimed.

**Costs and hygiene.** The arm is *cheaper* than the loop per cell
(336 s vs 395 s; 68k vs 78k output tokens) despite a 53% longer prompt
(28k vs 18k input) — the model reasons less when told what it already
knows. Two things to carry into the write-up:

- **Selection fallbacks: 16 of 900 picks (1.8%) in 10 of 30 adaptive cells
  went to `rng.choice`; the loop had 0.** The longer prompt occasionally
  yields an unparsable reply. This biases the arm *toward* random, so it
  understates rather than inflates the effect; cells with a fallback scored
  0.455 vs 0.445 without (n=10 vs 20, noise). Report it; do not correct
  for it.
- **Drift audit CLEAN** (`analyze_drift.py`): window overlap 0.99, no block
  trending, tokens per call flat across the sweep for both arms.

**Not yet done, and the order to do it in:** WT replication (the only
chamber where an existing arm, the loop, already beats random on the oracle
scale — if feedback stacks on top of that, the learnability claim gets a
second chamber) — **RUN 2026-09-12: it does not stack, it reverses; see
"THE ADAPTIVE-FEEDBACK ARM ON THE WIND TUNNEL" near the top of this doc.
This LT result is one chamber, one budget;** the small and large LT budgets (the middle budget is where
skill peaks, so k=30 is the friendliest test, and a k=6 result would say
whether feedback helps where selection variance is largest); and a
feedback-interval ablation (5 was a guess). None of these is required for
the AAMAS submission; the k=30 result is the one the abstract needs.

---

## THE ORACLE PROBE (2026-09-09, regenerated after review): the task is NOT solved by coverage — headroom exists at every budget and no arm reached it

> **WITHDRAWN AS A TASK PROPERTY THE SAME NIGHT — register §34.** These
> oracles were derived and scored at `pc_max_rows=300`; at 1500 rows the LT
> k=30 ranking falls 0.066 BELOW the coverage rule. The tables stand as
> "best selection for the estimator at 300 rows". Re-derivation at 1500
> rows is in progress (`runs/oracle-probe-rows1500-*`, VPS/OpenBLAS).


The top-ranked threat was "the task is coverage-shaped, so a coverage rule
tying every LLM arm is a benchmark artefact". It was being *scoped*, not
measured. `oracle_probe.py` measures it, LLM-free and for $0, with the ground
truth as an oracle: forward-greedy selection on true mean F1 (a lower bound
on the best reachable set; a one-swap search gated on the measured noise
floor accepted nothing that survived re-scoring), and a **static ranking** of
experiments by mean marginal gain over 20 random contexts. Search used PC
seeds 0–4; **every reported figure is re-scored at disjoint seeds 100–108**,
enforced by the tool, so the oracle numbers are unbiased for the sets they
name. Same machine and BLAS backend (Accelerate, stamped on every row) as
`rescored-single-backend.parquet`, from which the LLM arms are quoted (seeds
0–8; the coverage rule scored at both seed sets differs by ≤0.013).

`python -m evaluation.chamber_pipeline.oracle_probe --chamber {lt,wt}` emits
`runs/oracle-probe-{lt,wt}-{greedy,context,policies,arm-gain}.parquet`;
everything below reads from those four files.

| | oracle set (n=1) | oracle ranking (n=10) | coverage rule (n=10) | best LLM arm (n=30–150) | random (n=10) |
|---|---|---|---|---|---|
| LT k=6 | **0.249** | 0.239 ± 0.009 | 0.176 ± 0.041 | 0.207 ± 0.035 (loop) | 0.171 ± 0.035 |
| LT k=30 | 0.437 | **0.483 ± 0.014** | 0.437 ± 0.016 | 0.432 ± 0.009 (`one_shot`) | 0.369 ± 0.036 |
| LT k=45 | **0.450** | 0.449 ± 0.015 | 0.429 ± 0.014 | 0.420 ± 0.018 (loop) | 0.398 ± 0.019 |
| WT k=7 | **0.331** | 0.249 ± 0.012 † | 0.214 ± 0.019 | 0.177 ± 0.026 (`one_shot`) | 0.186 ± 0.035 |
| WT k=14 | **0.341** | 0.327 ± 0.008 † | 0.231 ± 0.033 | 0.245 ± 0.041 (loop) | 0.196 ± 0.036 |
| WT k=21 | **0.391** | 0.337 ± 0.014 | 0.291 ± 0.018 | 0.266 ± 0.043 (loop) | 0.219 ± 0.038 |

± is sd over rule seeds / shuffles / cells. † the ranking pooled over all
budgets; at WT k=7/14 it beats the at-budget ranking (0.201 / 0.293), the
reverse on LT. The oracle SET is a single design; its uncertainty is the
9-seed inference noise, sd ≈ 0.013, so every set-vs-arm gap below is >4 sd.

**1. Headroom exists at every budget on both chambers, and it resolves.**
Oracle *ranking* minus best LLM arm, unequal-n MDE in brackets:

| | LT k=6 | LT k=30 | LT k=45 | WT k=7 | WT k=14 | WT k=21 |
|---|---|---|---|---|---|---|
| ranking − best arm | **+0.033** [0.032] | **+0.051** [0.010] | **+0.029** [0.018] | +0.024 [0.024] | **+0.047** [0.036] | **+0.071** [0.038] |
| ranking − coverage rule | **+0.063** [0.038] | **+0.046** [0.019] | **+0.020** [0.018] | −0.012 [0.019] | **+0.061** [0.031] | **+0.046** [0.020] |
| oracle SET − best arm | +0.042 | +0.005 | +0.030 | **+0.154** | **+0.096** | **+0.125** |

Five of six ranking contrasts resolve (LT k=6 and WT k=7 sit exactly on
their MDE). The oracle set adds nothing over the ranking on LT but is far
above it on WT at k=7 and k=14. The coverage rule is not the ceiling; it is
the plateau every policy we built converged to. On WT an oracle set of **7**
experiments (0.331) beats every arm at **21** (0.291).

**2. On LT the headroom is in the core subgraph, not the apparatus edges.**
Core-20 F1, oracle ranking vs rule vs loop: k=6 **0.201** / 0.174 / 0.176;
k=30 **0.284** / 0.228 / 0.226; k=45 **0.251** / 0.233 / 0.226. The gain is as
large on the 20 case-study variables as on the full graph. This retires the
§28 reading that the LLM's only possible edge over a rule lives in "did you
buy the experiment that makes this setting vary".

**3. The headroom is mostly a RANKING on LT and partly a SET on WT.** The
within-candidate sd of marginal gain across random contexts is at the
measured noise floor on LT (0.028/0.027/0.025 vs noise 0.023/0.030/0.031)
and on WT k=14 (0.032 vs 0.032) — context dependence is not separable from
PC noise there — but above it at WT k=7 and k=21 (0.040 / 0.042 vs 0.025 /
0.032). Consistent with that, the static top-k reaches or beats the greedy
set on LT at k=30/45 and 74–96% of it on WT, with the residual at WT k=7
(0.249 vs 0.331) where sets matter. Practical consequence: on LT the missing
knowledge is *which experiments are informative*, a per-experiment property.

**4. No arm reached it; on LT none moved.** Each arm's actual purchases
scored on the oracle's marginal-gain scale (mean gain of the experiments
bought, ×10⁻³; unequal-n MDE vs random in brackets; **R** = resolved):

| | LT k=6 | LT k=30 | LT k=45 | WT k=7 | WT k=14 | WT k=21 |
|---|---|---|---|---|---|---|
| oracle top-k | 23.1 | 17.8 | 14.1 | 11.2 | 7.6 | 4.7 |
| random | 9.0 | 9.7 | 9.9 | 1.1 | 1.0 | 1.0 |
| loop | 10.9 [3.7] | 9.6 [0.6] | 9.9 [0.5] | 1.6 [1.4] | **2.8 [0.7] R** | **1.9 [0.4] R** |
| `one_shot` | 7.1 [3.1] | 9.6 [0.7] | 9.6 [0.6] | 2.4 [1.4] | **2.2 [0.8] R** | 0.9 [0.6] |
| `critique` | 10.0 [2.9] | 9.9 [0.8] | 9.8 [0.7] | 1.5 [1.6] | 1.2 [0.9] | 1.0 [0.5] |
| `shared_blackboard` | 6.0 [3.1] | 9.3 [0.9] | 9.3 [0.4] R↓ | 1.8 [1.5] | 1.8 [0.9] | 1.4 [0.5] |
| `team` | — | **8.4 [0.7] R↓** | — | — | 1.4 [0.7] | 1.1 [0.4] |
| `team_varsplit` | — | 9.4 [0.8] | — | — | 1.7 [0.8] | **1.5 [0.4] R** |
| coverage rule | 9.3 [3.4] | 9.7 [0.7] | 9.4 [0.5] R↓ | 1.8 [1.7] | 1.6 [0.8] | **1.6 [0.4] R** |

On LT **no LLM arm is above random at any budget** (`team` is resolved
below it). On WT the loop IS resolved above random at k=14 and k=21 — but it
covers **28% and 27% of the random→oracle range**, and 5% at k=7. The
multi-agent arms are never above the loop on this scale. The topologies did
not differ because none of them had much to coordinate: **coordination among
agents that all lack the relevant knowledge cannot create it**, and the one
arm that found a little of it was the single loop.

**5. Is the ranking describable?** Partly, on LT: apparatus-setting
experiments gain +0.014 at any strength; source experiments gain +0.002 at
mid and **hurt (−0.009) at strong** — ~~strong interventions on the light
sources push sensors off the linear regime Fisher-Z assumes~~ (retracted
the same evening: no saturation is measurable; see "WHAT THE HEADROOM IS"
item 3 for what the data show). A one-line
**coverage-first** rule built from that recovers some of it at the ends and none
in the middle (**superseded the same evening — a rule that abandons coverage
and repeats the sensor settings gets 67% at k=30; see "WHAT THE HEADROOM IS"**):
mid-only coverage **+0.028** over the rule at k=6 (0.205 vs 0.176), nothing
at k=30; excluding strong-source experiments **+0.015** at k=45 (0.444 vs
0.429), nothing elsewhere. The ranking's power at k=30 is the sum of many
small per-experiment differences (sd 0.010 across the menu), not one
feature. On WT the per-experiment means are within noise of each other
(sd 0.009) and the set effect dominates at small k. Whether an agent can
learn the ranking WITHOUT ground truth — from the adjacency it has recovered
so far — is exactly the adaptive-feedback arm (spec §8.7 row 7), which this
result promotes from optional to the most informative next experiment.

**What this does to the paper.** The scoping sentence for threat 6 is
withdrawn: the task is not coverage-shaped in the sense that matters.
Coverage is where uninformed selection saturates; a ground-truth ranking
sits 0.02–0.07 above it (resolved at 5 of 6 budgets) and a ground-truth set
0.10–0.15 above every arm on WT. The negative topology result is therefore
stronger, not weaker — room existed, and no topology found it — and every
arm now has a distance-from-optimum: **LT arms at 83–96% of the oracle
ranking, WT arms at 52–75% of the oracle set.** Report the oracle curve
beside every results table.

**Caveats.** (a) The oracle uses the ground truth; it bounds what *any*
policy could reach, not what an agent could learn. (b) Greedy is a lower
bound on the optimum; the true ceiling is at least this high. (c) The
ranking was learned from 20 contexts × 5 seeds; noise in learning can only
make it worse, never inflate the fresh-seed evaluation. (d) A ranking
learned at one budget transfers imperfectly (pooled is 0.015 lower on LT and
higher on WT at small k). (e) The oracle set is one design, n=1; its sd is
inference noise only. (f) One BLAS backend, as everything else here.

**Lessons that went into `claude.md`.** An oracle's own search score is a
max over noisy candidates: greedy+swap read 0.474 in-search at LT k=30 and
0.432 fresh, and a swap accepted at 1e-9 over 5-seed means was a max over
noise (the regenerated tool gates on the measured floor and then accepts
almost nothing). Greedy is a weak optimiser under PC noise: a static ranking
beat the greedy set at LT k=30 by +0.046.

---

## THE COVERAGE ORACLE (2026-09-01): an LLM-free rule matches every LLM arm

> **CORRECTED 2026-09-02 — the tables below crossed BLAS backends, and two
> verdicts move.** The coverage arms ran locally on Accelerate; every LLM arm
> they are compared against came off the VPS on OpenBLAS (register §31). Only
> LT k=30 was clean. Re-scored on one backend at 9 PC seeds and clustered by
> selection, the headline "no LLM arm resolves above the rule at any budget"
> is **false at both ends**:
>
> | | best LLM − rule | MDE | verdict |
> |---|---|---|---|
> | LT k=6 | **+0.036** | 0.030 | **the LLM wins** |
> | LT k=30 | +0.001 | 0.029 | ties |
> | LT k=45 | −0.001 | 0.013 | ties |
> | WT k=7 | −0.015 | 0.020 | ties |
> | WT k=14 | +0.002 | 0.022 | ties |
> | WT k=21 | **−0.030** | 0.024 | **the rule wins** |
>
> **This is a better result than the one it replaces.** A flat row of ties
> reads as a task that cannot discriminate; a crossing is a finding — the
> model beats the heuristic when budget is scarce and loses to it when budget
> is ample, on two chambers. The "nuance that saves the story" below was
> therefore under-stated rather than over-stated: the tight-budget escape is
> not a near-miss, it resolves.
>
> **But it does not survive core-20 scoring, and that matters more.** Register
> §28 records that 18 of our 38 nodes are pure apparatus sources carrying 18
> of 57 edges. Scoring only the 20 variables the chambers' own case study uses:
>
> | LT | best LLM − rule (core-20) | MDE | verdict |
> |---|---|---|---|
> | k=6 | +0.029 | 0.030 | ties |
> | k=30 | +0.005 | 0.014 | ties |
> | k=45 | −0.000 | 0.016 | ties |
>
> `llm_pc`'s k=6 margin falls from +0.036 to **+0.014**. So the LLM's one
> resolved advantage over a ten-line rule lives substantially in the
> apparatus edges — "did you buy the experiment that makes this setting vary"
> — and **on the non-trivial subgraph no LLM arm we built beats round-robin
> coverage at any budget**. State it that way; a reviewer who checks will
> find it otherwise.
>
> Absolute values in the corrected tables are Accelerate re-scorings and are
> not comparable to the numbers below; the contrasts are, because every arm in
> them is read from `f1_rescored` on one machine.

Prompted by §29's finding that the contemporaneous ground truth is a bipartite
source→sink assignment with 32-40% trivially-structured edges: if the task is
coverage-shaped, a coverage rule should be hard to beat. It is.

`coverage_max_ms` is **no LLM at all** — round-robin over distinct variables,
weak intervention strengths excluded, seeded shuffle for tie-breaks. Same
platform, same BLAS, same post-collinear-fix era as every arm below.

| LT | coverage rule | loop | `one_shot` | best LLM − rule | MDE | verdict |
|---|---|---|---|---|---|---|
| k=6 | 0.1845 | **0.2188** | 0.1596 | +0.0343 | 0.0375 | ties |
| k=30 | **0.4336** | 0.4276 | 0.4392 | +0.0055 | 0.0293 | ties |
| k=45 | 0.4276 | 0.4359 | 0.4179 | +0.0083 | 0.0290 | ties |

**No LLM arm resolves above the rule at any budget.** At LT k=30 the full
ordering, all n=30, same era:

| arm | F1 | vs rule |
|---|---|---|
| `one_shot` | 0.4392 | ties |
| **`coverage_max_ms`** | **0.4336** | — |
| `llm_pc` (loop) | 0.4276 | ties |
| `shared_blackboard` | 0.4226 | ties |
| `critique` | 0.3957 | **worse** |
| `random` | 0.3604 | worse |

### The nuance that saves the story

The rule is **not** a universal oracle — it is near-optimal only where coverage
is the binding constraint:

| k | rule | random | rule − random |
|---|---|---|---|
| 6 | 0.1845 | 0.1771 | **+0.007** |
| 45 | 0.4276 | 0.4062 | +0.021 |
| 30 | 0.4336 | 0.3604 | **+0.073** |

**At k=6 the coverage rule is barely better than random** (+0.007), while the
loop beats random by **+0.056** and the rule by +0.034 (MDE 0.0375 — the
closest any LLM arm comes to resolving above it). So:

> **The LLM's contribution is confined to the tight-budget regime where a
> coverage heuristic does not help. Once the budget is large enough for
> coverage to bind, a ten-line rule matches every LLM arm we built.**

This dovetails with the variance decomposition — room to differ is largest at
small k, skill at exploiting it peaks mid-range — and it explains why every
Phase 2 arm converges above k/M ≈ 0.5: they are all converging on the coverage
optimum.

### Why this is an asset, not a refutation

Agent benchmarks almost never have a computable near-optimal reference policy.
This one does, and it turns every result into a distance-from-optimum:

- **loop ≈ rule** at k≥30 — the LLM reaches the coverage optimum and no further.
- **fan-in < loop** — coordination overhead, now measurable *against a known
  ceiling* rather than only against each other.
- **`team_varsplit` ≈ loop** — partitioning by variable restores the arm to the
  optimum; partitioning by task list does not.
- **`one_shot` ≈ loop** — no running record is needed to reach the optimum.

The +0.0073 F1 per distinct variable slope is the exchange rate that makes all
of this quantitative, and the rule is what makes it a *ceiling* rather than a
trend.

### WT replicates it, on a structurally opposite menu (2026-09-01)

`wt_coverage_max` / `wt_coverage_min` built the same day
(`wt_menu_taxonomy.py`: strip `validate_`, take the longest node-name prefix;
28 entries over **21 variables**). n=50 per cell, same platform and era:

| WT k | rule (max) | rule (min) | random | loop | best LLM | best LLM − rule | MDE | verdict |
|---|---|---|---|---|---|---|---|---|
| 7 | **0.1881** | 0.1242 | 0.1860 | 0.1703 | 0.1748 | −0.0132 | 0.0258 | ties |
| 14 | 0.2319 | 0.1647 | 0.2220 | **0.2469** | 0.2469 | +0.0150 | 0.0347 | ties |
| 21 | **0.2817** | 0.2292 | 0.2370 | 0.2538 | 0.2608 | −0.0209 | 0.0355 | ties |

**No LLM arm resolves above the rule on either chamber, at any budget** — six
budgets, two chambers, every arm. At WT k=21 the rule is 0.021 *above* the best
LLM, still within MDE but pointing the rule's way.

The same small-budget escape holds: at WT k=7 the rule beats random by only
+0.002 (LT k=6: +0.007), and the gap widens with budget to +0.045 at k=21
(LT k=30: +0.073). **Coverage is the binding constraint at middling and large
budgets on both chambers, and at neither small one.**

**A failed pre-registration worth reporting.** `wt_coverage_min` was predicted
in its own docstring, before the run, to do *well* — WT's only multi-entry
variables are `hatch`, `load_in` and `load_out`, precisely the highest
out-degree drivers (6, 8, 8), so concentrating there should have beaten
spreading across out-degree-1 settings. It lost badly: 0.124 / 0.165 / 0.229
against breadth's 0.188 / 0.232 / 0.282.

Buying a driver's several menu entries makes that *one* variable vary several
times — redundant in exactly the sense the M7 mechanism result measures — while
breadth activates a new source each time. **Out-degree is not what the budget
buys; a distinct varying variable is.** That this survives a menu whose fat
entries are the real drivers, rather than LT's intervention strengths, is the
stronger form of the coverage finding: the two chambers' menus are structurally
opposite and the conclusion is identical.

---

## M7 PHASE 2 COMPLETE (2026-08-31): the running record is not load-bearing

960 cells across both chambers, **960 ok / 0 errors**, $11.57. Phase 2 tests
the ladder's central axis directly — how much of the loop's running record
survives — by adding three arms at the ends of it:

| arm | record | cost shape |
|---|---|---|
| `one_shot` | **none**: one call picks all k experiments | 1 LLM call |
| `shared_blackboard` | complete, but written by two role-framed voices | k calls |
| `critique` | complete, plus a reviewer pass over the selection | k + 3 calls |

Datasets: `runs/m7-p2-lt.parquet` (270) + `runs/m7-p2-ref.parquet` (90, the
same-era `llm_pc` reference), `runs/m7-p2-wt.parquet` (600, all four arms
in one sweep). All post-collinear-fix, `scipy-openblas`, flash-0731.

### The panels

LT, n=30, against the same-day loop reference:

| k | loop | `one_shot` | `critique` | `shared_blackboard` |
|---|---|---|---|---|
| 6 | 0.219 | 0.160 (**−0.059 worse**) | 0.191 (−0.027) | 0.140 (**−0.079 worse**) |
| 30 | 0.428 | 0.439 (+0.012) | 0.396 (**−0.032 worse**) | 0.423 (−0.005) |
| 45 | 0.436 | 0.418 (−0.018) | 0.398 (**−0.038 worse**) | 0.425 (−0.011) |

WT, n=50, all four arms **within one sweep** — no cross-run splice:

| k | loop | `one_shot` | `critique` | `shared_blackboard` |
|---|---|---|---|---|
| 7 | 0.170 | 0.172 (+0.002) | 0.175 (+0.005) | 0.169 (−0.002) |
| 14 | 0.247 | 0.241 (−0.006) | 0.216 (−0.030) | 0.240 (−0.007) |
| 21 | 0.254 | 0.252 (−0.002) | 0.260 (+0.006) | 0.261 (+0.007) |

MDEs 0.028–0.037 throughout; bold marks the four contrasts that resolve.
**On WT nothing resolves at all** — nine ties.

### What it establishes

**1. One call matches k calls above the smallest budget.** `one_shot` carries
no record whatsoever, and it ties the loop at LT k=30 and k=45 and at all
three WT budgets. Five of six chances to beat it, and the loop takes none. The
record only pays at LT k=6, where it is worth +0.059. **(Did not replicate
2026-09-11: same-regime re-run with a fresh loop control gives −0.006
[0.024] over 57 single-call designs — see "MENU SHUFFLE, AND THE LT k=6
SINGLE-CALL LOSS THAT DID NOT REPLICATE". The record pays nowhere we have
measured.)**

This is the reverse of the ladder's premise. M6 ordered the rungs by how much
of the record survives a partition; Phase 2 removes the record entirely and
loses nothing. The M6 ordering is therefore **not explained by the record
axis**, and any account of why fan-in underperforms has to work without it.

**2. `critique` fails its pre-registration on both chambers.** Predicted
≈ loop; measured resolved *worse* at LT k=30 and k=45, with WT's only sizable
delta (−0.030 at k=14) pointing the same way. Nine contrasts, not one above
zero by more than noise. A reviewer pass over the selection costs three flat
calls and never helps. Reported as a negative result.

**3. Structure matters only in the middle of the budget range.** Read down the
columns: at the small budget the arms scatter (LT spread 0.079) but not along
the record axis; at the large budget everything converges (LT 0.398–0.436, WT
0.252–0.261, both narrower than a single arm's sd). The mid-budget cell is the
only place a coordination difference both exists and is detectable — consistent
with the loop saturating at F1 ≈ 0.42 by k=30 (see the LT loop curve section).

### Design-level re-scoring (2026-09-01): tighter bounds, and one verdict withdrawn

The panel above scores each cell once, with PC's subsample seeded by the cell
seed. That single draw carries the inference noise §"WHY THE MIDDLE BUDGET"
measured, and it is the larger half of the spread. Since
`chosen_experiments` is recorded, both problems are fixable **offline with no
LLM calls**: rebuild each purchased design, score it under 9 subsample seeds,
average, and cluster by distinct design so a repeated buy counts once
(register §24).

`evaluation/chamber_pipeline/rescore.py`; 908 distinct designs from 1,050
cells, 8,172 (design x seed) scores, ~15 min of CPU, **$0**.

**Validated before use.** Production scored each cell at `pc_seed = cell seed`,
so for every cell with seed < 9 the re-scoring computed that exact pair.
**191 of 191 match to the bit** (max abs diff 0.00e+00) — the rebuilt pooling
and inference are the production ones, not an approximation.

| | k | loop | `one_shot` | `critique` | `shared_blackboard` |
|---|---|---|---|---|---|
| **LT** | 6 | 0.206 | **−0.047 worse** | −0.010 | **−0.057 worse** |
| | 30 | 0.421 | +0.004 | −0.013 | −0.018 |
| | 45 | 0.420 | −0.007 | −0.015 | −0.002 |
| **WT** | 7 | 0.176 | −0.000 | −0.005 | −0.004 |
| | 14 | 0.244 | −0.004 | −0.022 | −0.005 |
| | 21 | 0.253 | −0.002 | +0.001 | +0.007 |

**MDEs fall about 35%** — LT k=30 from 0.031 to **0.019**, WT k=21 from 0.036
to **0.028** — because the averaged-away component was inference noise, which
is most of the per-cell spread and none of the arm.

**What improves.** The record claim's bound, which register §24 had widened to
±0.051 at LT k=30, is now **±0.021**. Against a loop-vs-random gap of +0.055
that bound *does* exclude "the record is worth nearly as much as selecting at
all" — the objection the cell-level analysis could not answer. The equivalence
is now a result rather than a shrug.

**What is withdrawn.** `critique` was reported as **resolved worse** at LT k=30
(−0.032) and k=45 (−0.038). Averaged over 9 subsample draws those deficits are
**−0.013 and −0.015, both inside a tighter MDE**. The original verdicts rested
on a favourable single PC draw — a ~1.8 standard-error shift, entirely
ordinary. **`critique`'s pre-registration ("≈ loop on accuracy") is therefore
SUPPORTED, not refuted**, and the "clean pre-registered negative" claim made on
2026-08-31 is retracted.

The honest statement is an equivalence with a bound: a reviewer pass over the
selection costs three extra flat calls and changes accuracy by less than 0.02
on either chamber at any budget. It does not help; it also does not hurt. That
is a weaker but more defensible negative than "it hurts".

**Corrected Phase 2 scorecard:**

| pre-registration | verdict |
|---|---|
| `one_shot` < loop | **FALSE at 5 of 6 budgets** (held only at LT k=6, −0.047 — and that did not replicate same-regime on 2026-09-11: −0.006 [0.024]) |
| `critique` ≈ loop | **TRUE** — |Δ| < 0.022 everywhere (was reported false) |
| `shared_blackboard` ≈ loop | **TRUE except LT k=6** (−0.057 there) |

**Scope of the method.** Only M7-era files record `chosen_experiments`, so the
M6 ladders cannot be re-scored. **The axis test and every topology contrast
stay at cell-level MDEs**, and must not be quoted alongside these tighter ones
as though they were measured the same way. Re-running M6 to obtain the column
would cost ~$12 at current provider prices and would tighten those contrasts
by roughly the same 35%.

### Robustness across three metrics, and what the node set is doing (2026-09-01)

Prompted by reading the chambers' own causal-discovery case study
(`causal-chamber-paper/case_studies/causal_discovery_iid.ipynb`), which differs
from our setup on two axes worth testing rather than defending.

**Axis 1 — orientation.** They compute precision/recall for *every DAG in the
estimated CPDAG*, because orientation inside a Markov equivalence class is not
identifiable. We score one directed graph, and
`cpdag_to_directed_adjacency` encodes an undirected CPDAG edge as **both**
directions — so a correctly-found but unoriented edge scores one true positive
AND one false positive. The cheap equivalent of their protocol is to score the
skeleton, where the whole equivalence class agrees.

**Axis 2 — the node set.** Their case study uses **20** light-tunnel variables;
we use **38**. The 18 extra are not a superset chosen for coverage — measured
against the ground truth, **every one is a pure source: out-degree 1,
in-degree 0**. They are apparatus settings (`t_*` exposure time, `osr_*`
oversampling rate, `v_*` reference voltage, `diode_*` select), each driving
exactly one sensor, and they carry **18 of the 57 true edges (32%)**.

Both were re-scored offline over the same 908 designs x 9 subsample seeds, $0.

| | | directed F1 | skeleton F1 | core-20 F1 |
|---|---|---|---|---|
| **LT k=6** | `one_shot` | **−0.047 worse** | −0.022 ties | **−0.028 worse** |
| | `critique` | −0.010 ties | −0.009 ties | +0.015 ties |
| | `shared_blackboard` | **−0.057 worse** | **−0.037 worse** | −0.023 ties |
| **LT k=30** | all three | ties | ties | ties |
| **LT k=45** | all three | ties | ties | ties |
| **WT, all budgets** | all three | ties | ties | (LT only) |

**The headline survives all three.** "The running record is not load-bearing
above the smallest budget" rests on the ties at LT k=30/45 and all of WT, and
**every one of those holds under every metric**. Nothing that was a tie becomes
a difference.

**The one resolved finding is metric-sensitive.** At LT k=6 both arms are
negative under all three metrics — `one_shot` −0.047 / −0.022 / −0.028,
`shared_blackboard` −0.057 / −0.037 / −0.023 — but neither clears MDE under all
three. **The sign is robust; the resolution is marginal.** Report the k=6 result
that way rather than as a clean effect. **Superseded 2026-09-11: the
`one_shot` k=6 loss did not replicate same-regime (−0.006 [0.024], n=57 vs
30); `shared_blackboard`'s was not re-run.**

### What the node set is doing to the headline numbers

The core-20 subgraph is the more uncomfortable finding, and it is about
absolute values rather than comparisons:

| LT loop | k=6 | k=30 | k=45 |
|---|---|---|---|
| full 38-node F1 | 0.206 | **0.421** | 0.420 |
| core 20-node F1 | 0.176 | **0.223** | 0.226 |

**78% of the loop's budget response sits on the 18 setting→sensor edges**
(k=6→k=30: full +0.215, core +0.047). Those edges are real, but they are
trivially structured — a pure source with one child — and they are recoverable
if and only if an experiment makes that setting vary. So a third of the
recoverable structure, and most of the measured improvement with budget, is
**"did you buy the experiment that activates this setting"** rather than "did
you infer non-obvious structure".

Three consequences, stated rather than fixed:

1. **Comparative claims are unaffected.** Every arm faces the identical node
   set and menu, so the topology, record and coverage contrasts are unchanged —
   as the table above confirms across all three metrics.
2. **Absolute F1 values must not be read as "recovered the light tunnel".**
   Quote the core-20 figures beside the headline ones, or a reader will compare
   0.42 against numbers from the case study's 20-variable setting.
3. **It reframes the coverage result rather than voiding it.** The
   +0.0073 F1 per distinct variable is partly the price of activating settings.
   That is still a real and actionable mechanism for an experiment-selection
   agent — but it is a statement about *coverage of manipulable variables*, not
   about discovering physics, and §"M7 PHASE 1"'s wording should say so.

**WT is worse, and it was never checked** (register §29). Same analysis on the
wind tunnel: **17 trivial sources carrying 40% of its 42 edges**, leaving a core
of 15 nodes and 25 edges — and 9 further in-edges sit on the three barometers
the collinearity fix drops, 6 of them from real drivers. And **both chambers'
ground truth is bipartite with maximum path length 1**: 0 mediators on
lt/standard, lt/camera and wt/standard alike. There are no causal chains to
discover; the task is an assignment of manipulable sources to observed sinks.
`wt/pressure-control` is the one configuration with actual depth (3 mediators),
and it needs its own dataset release wired before it can be run.

**Why not simply switch to 20 nodes.** The menu is built from the dataset's
experiments, and it *contains* interventions on those settings
(`uniform_t_ir_1_strong`, `uniform_v_c_strong`, …). Dropping the nodes while
keeping the buys would score an informative purchase as wasted budget. Changing
both is a different experiment, and it forks all 18,000 recorded cells. The
honest move is to report both scorings, which now costs nothing.

### Robustness: re-analysed at the selection level (2026-08-31)

A single LLM call re-picks nearly the same design each seed, so `one_shot`'s
cells are not 30 independent draws — at LT k=30 they are **6 distinct
selections, one covering 17 cells**. Re-running every Phase 2 contrast with one
row per distinct buy (register §24):

**Every verdict above is unchanged**, on both chambers, at every budget. One
bound moves, and it is the one the headline rests on: the LT k=30 equivalence
is **±0.051, not ±0.029**. Since the loop-vs-random gap there is +0.055, that
bound cannot exclude "the record is worth nearly as much as selecting at all",
so **the LT half of the record claim rests on k=45** (24 distinct selections,
±0.033) **and on WT** (30–34 of 50 distinct, bounds widening by ≤0.005). Every
other arm draws 29–50 distinct designs and is unaffected.

More seeds cannot tighten it — they buy more scorings of the same six designs.
The fix is selection diversity (menu-order shuffling per seed, or a pinned
non-zero temperature) and it requires re-running the arm.

### The axis test: sharing a record beats splitting it, at one budget

`shared_blackboard` versus `fan_in_spec` isolates the axis properly. Both run
the same two role prompts; the only difference is whether the two voices write
into one record or two.

| chamber | small k | middle k | large k |
|---|---|---|---|
| LT | −0.016 (MDE 0.027) | **+0.053 (MDE 0.039) RESOLVED** | −0.006 (MDE 0.026) |
| WT | +0.007 (MDE 0.032) | **+0.046 (MDE 0.039) RESOLVED** | +0.025 (MDE 0.038) |

Different graph, different menu, different budget fractions — and both chambers
resolve **only at the middle budget**, within 0.007 of each other. This is the
sharpest replication in the corpus.

Three caveats travel with it, all of them live:

- **Cross-run.** `fan_in_spec` comes from the M6 ladders, `shared_blackboard`
  from Phase 2. Era drift measured on `llm_pc` is +0.017/+0.008/+0.019 (LT) and
  +0.025/+0.008/−0.032 (WT). At the middle budget drift is +0.008 on both, so
  adjusting leaves LT at ≈+0.045 (clear) and WT at ≈+0.038 against an MDE of
  0.039 — **WT lands exactly on the boundary**. State it as such.
- **LT crosses the collinear-fix boundary** (`m6-ladder` is pre-fix). Measured
  rather than assumed: on post-fix LT the drop fires for 0% of cells at k=45,
  3% at k=30, and only at k=6 is it common. The budget where the LT axis test
  resolves is 3%-vs-0% affected. WT is post-fix on both sides and clean.
- **`shared_blackboard` vs the *loop* varies two things** (shared record AND
  two role-framed voices), which is why `fan_in_spec` and not `llm_pc` is its
  comparator here. The same caution the spec already carries for the parked
  rationale-passing arm.

### A confound checked and killed

At LT k=6 the collinear drop fires for **90% of `one_shot` cells** against 20%
for the loop — a rate correlated with the arm, which is exactly the shape of a
harness moderator. It is not one: the drop costs ~nothing. Pooled across arms,
drop-fired 0.172 vs not-fired 0.182; within `critique` −0.006, within
`shared_blackboard` −0.002. (`llm_pc` shows +0.036 on n=6, the wrong sign for
the confound and too small to weigh.) `one_shot`'s −0.059 at k=6 is not a
collinearity artifact — but it is not a stable record effect either: it did
not replicate same-regime on 2026-09-11 (−0.006 [0.024]).

---

## WHY THE MIDDLE BUDGET (2026-08-31): room falls, skill rises, the payoff peaks where they cross

Phase 2 left an interpretive gap: three separate results — the loop-vs-random
gap, the axis test, and `one_shot`'s collapse at LT k=6 — all pointed at the
middle of the budget range without a shared account of why. This section
supplies one, and it is measured rather than argued.

**Dataset**: `runs/variance-probe.parquet`, 3,150 PC runs, **no LLM**, ~5 min.
`runs/variance-probe-1500.parquet` (150) is the max-rows control.

### The probe: untie the two things the seed controls

Every cell's `seed` sets both WHICH experiments a selection-free agent buys and
WHICH 300 rows `run_pc` subsamples. So the spread of `random` at any budget is
`selection variance + measurement noise` with no way to separate them, and the
corpus's noise-floor claim ("at k=M selection freedom is zero, so the spread is
pure PC noise") was an argument from construction, not a measurement.

`evaluation/chamber_pipeline/variance_probe.py` crosses the two seeds instead
of tying them: 30 independent random buys per budget, each scored under 15
different subsample seeds. That is a one-way ANOVA layout — between-group
variance is what the CHOICE is worth, within-group is what the MEASUREMENT
costs. Group means over m draws still carry `sigma_within^2 / m`, so the
between-estimate is bias-corrected; without that, pure noise reads as a
selection effect.

**The method validates itself on the bottom row.** At k=M=59 every "selection"
buys the whole menu, so all 30 are literally identical and the true selection
variance is zero by construction. The decomposition recovers **sd 0.005**
without being told.

### What the choice is worth, by budget

| k | k/M | mean F1 | sd total | sd **PC noise** | sd **selection** | loop−random | gap in selection-sd |
|---|---|---|---|---|---|---|---|
| 6 | 0.10 | 0.170 | 0.048 | 0.032 | **0.036** | +0.047 | 1.3 |
| 12 | 0.20 | 0.256 | 0.055 | 0.037 | **0.042** | +0.014 | 0.3 |
| 20 | 0.34 | 0.326 | 0.052 | 0.036 | **0.038** | +0.042 | 1.1 |
| 30 | 0.51 | 0.368 | 0.050 | 0.043 | 0.026 | +0.055 | **2.1** |
| 40 | 0.68 | 0.393 | 0.045 | 0.041 | 0.018 | +0.036 | **2.0** |
| 50 | 0.85 | 0.412 | 0.046 | 0.043 | 0.015 | +0.000 | 0.0 |
| 59 | 1.00 | 0.416 | 0.042 | 0.041 | 0.005 | +0.008 | — |

`loop−random` is from `runs/m6-lt-loop-curve.parquet` (same chamber, same
backend, post-fix). The last column expresses it in units of the room that
actually exists at that budget.

### Three findings

**1. Total spread is flat because two opposing trends cancel.** `sd_total`
sits at 0.042–0.055 at every budget, which invites the reading that nothing
changes with k. The decomposition shows the opposite: **selection variance
falls by 8x (0.042 → 0.005) while measurement noise rises slightly (0.032 →
0.041)**, and the sum happens to stay put. Any inference from the flat total —
including one made in this project on 2026-08-31 and corrected here — is
reading a coincidence.

**2. Room to differ collapses with budget; this is the honest form of "fewer
choices matter more."** Which experiments you buy is worth sd 0.036–0.042 at
k/M <= 0.34, sd 0.015–0.026 above it, and sd 0.005 at k=M. Note the shape:
below k/M = 0.34 it is a **plateau, not a rise**. Selection does not become
progressively more decisive as the budget shrinks; it hits a ceiling and stays
there. The decisive change is the collapse above k/M = 0.5.

**3. Skill at exploiting the room moves the other way.** The loop captures
**2.1 and 2.0 selection-sd** at k=30 and k=40 against **1.3** at k=6 — it
lands near the top of the achievable distribution at middle budgets and only
partway up at the smallest. So:

> **The room to differ falls with budget while the ability to exploit it
> rises. The absolute payoff to good selection peaks where the two curves
> cross — the middle of the range.**

That single sentence accounts for all three Phase 2 observations: the
inverted-U in loop-vs-random on both chambers (LT peak +0.055 at k/M=0.51, WT
peak +0.039 at k/M=0.50); the axis test resolving only at the middle budget on
both; and every arm converging at the top, where there is nothing left to
exploit.

It also explains **`one_shot`'s split personality**. At LT k=6 it captures
**0.0** of the 0.036 available — it sits exactly on random (0.160 vs 0.163) —
while at k=30 it captures +0.079 over random, matching the loop. The room at
k=6 is real; a single call simply cannot find any of it, and sequential
deliberation can find some. Picking a *reasonable half* of a menu needs little
discrimination; picking the best six of 59 needs a lot.

### A mechanism proposed, tested, and refuted

Measurement noise rises with k, and the obvious explanation is that a
fixed 300-row subsample thins per-experiment coverage linearly: at k=6 those
300 rows cover 6 experiments (~50 rows each), at k=59 they cover 59 (~5 each).
Tested at 5x the rows on **identical selections**:

| | within-sd @ 300 | @ 1500 | mean F1 @ 300 | @ 1500 |
|---|---|---|---|---|
| k=6 | 0.0345 | 0.0346 | 0.212 | 0.236 |
| k=59 | 0.0390 | 0.0369 | 0.418 | 0.442 |

**Noise does not move** (−5% at k=59, 0% at k=6). The subsample is not what
makes PC noisy; the noise is intrinsic to the accept/reject cascade at alpha,
consistent with register §10's account of why a 1e-10 numerical perturbation
forks the conditioning-set search. The proposed mechanism is refuted and
recorded as such.

**Side finding with a cost attached**: 5x the rows buys **+0.025 F1 at both
budgets** — uniform, not budget-dependent. Free accuracy for runtime. It
cannot be retrofitted: `max_rows=300` is the configuration of record for all
3,441 corpus cells, and changing it would fork the pooling boundary the way
the collinear fix did. Worth stating as a known headroom, not a change.

### WT: the mechanism half-transfers, and the noise floor is the real constraint

Run on WT the same day (`runs/variance-probe-wt.parquet`, 3,150 runs, no LLM,
7 budgets x 30 selections x 15 subsample seeds). The k=M validation passes
again — at k=28 all 30 buys are identical and the decomposition returns
sd 0.007 without being told.

| k | k/M | mean F1 | sd total | sd PC noise | sd selection | loop−random | gap in selection-sd |
|---|---|---|---|---|---|---|---|
| 3 | 0.11 | 0.130 | 0.056 | 0.033 | **0.046** | — | — |
| 7 | 0.25 | 0.191 | 0.055 | 0.039 | 0.039 | −0.011 | −0.3 |
| 10 | 0.36 | 0.206 | 0.051 | 0.043 | 0.027 | — | — |
| 14 | 0.50 | 0.213 | 0.056 | 0.049 | 0.027 | +0.039 | **+1.4** |
| 19 | 0.68 | 0.227 | 0.064 | 0.054 | 0.034 | — | — |
| 21 | 0.75 | 0.233 | 0.065 | 0.053 | 0.040 | +0.020 | +0.5 |
| 28 | 1.00 | 0.248 | 0.067 | 0.067 | **0.007** | — | — |

**What replicates.** Skill peaks in the middle: the loop captures **+1.4
selection-sd at k=14** against −0.3 at k=7 and +0.5 at k=21, the same shape as
LT's 2.1 at k=30 versus 1.3 at k=6. And selection variance collapses to nothing
at k=M on both chambers, which is forced rather than discovered.

**What does not.** On LT the room to differ falls monotonically (0.036 →
0.005). On WT it does **not**: 0.046 → 0.027 at mid-range, then back up to
0.040 at k=21 before collapsing. So the LT sentence "room falls while skill
rises, and the payoff peaks where they cross" is **LT-specific**. The
chamber-general statement is weaker and should be the one the paper makes:

> **The payoff to good selection peaks in the middle of the budget range on
> both chambers, because that is where agents exploit the available room best.
> On LT the room also shrinks with budget, which sharpens the peak; on WT it
> does not.**

The rise at WT k=19–21 is ~2 sigma on the estimate's own uncertainty (±13% at
30 groups), so it is suggestive rather than established. **Collinearity is
ruled out as its cause**: the collinear drop count is flat at ~3.1 columns from
k=7 upward (between-selection sd 0.20 at k=19 and k=21), so it cannot generate
between-selection variance there. Zero-variance drops fall monotonically
(16.25 → 2.18 columns) and correlate −0.38 to −0.47 with F1.

**A WT scope note this exposes.** At k=3, **16.25 of 32 columns** are dropped
as zero-variance and padded back with zeros — over half the graph is answered
by padding rather than inference. Much of WT's large small-budget selection
variance is therefore "which half of the graph did you make measurable at all",
not "did you choose informatively". State it before reading WT's small-budget
numbers as selection quality.

### The MDE is mostly measurement noise, and that is a design constraint

The probe permits a calculation the corpus could not do before: what the MDE
would be if two arms selected *identically* and only PC noise separated them.

| | noise-only MDE | observed MDEs |
|---|---|---|
| LT k=6, n=30 | 0.023 | 0.031–0.038 |
| LT k=30, n=30 | 0.031 | 0.029–0.036 |
| WT k=14, n=50 | 0.028 | 0.035–0.037 |
| WT k=21, n=50 | 0.029 | 0.036–0.037 |

**Most of our resolving power is spent on measurement noise, not on arm
variability** — at LT k=30 the observed MDEs sit at or below the noise-only
floor. Two consequences:

1. **WT Phase 2's nine ties are partly a noise result.** WT noise doubles
   across the budget range (0.033 → 0.067), so at k=21 roughly 80% of the MDE
   is PC. An arm genuinely 0.025 better could not have been resolved there at
   n=50.
2. **The fix is seeds, not better agents.** Resolving a 0.02 difference at WT
   k=21 needs **n ≈ 110 per arm**; at LT k=30, **n ≈ 75**. No agent design
   closes a floor set by the inference procedure. Quote these when reporting
   an equivalence bound, so "below MDE" reads as a power statement rather than
   a null.

### What this does and does not license

It **does** support scoping every coordination claim in this pillar to the
middle of the budget range, with a mechanism rather than an apology: at the top
no topology can differ, and at the bottom the room exists but agents cannot
find it.

It **does not** transfer to WT whole. Measured the same day (section above):
the "skill peaks mid-range" half replicates, the "room falls with budget" half
does not. Use the chamber-general sentence, not the LT one.

---
## STATUS 2026-08-30: WT `team` re-run COMPLETE — every verdict unchanged

The parser defect that fired **only on WT and only on rung 4** is retired.
150 cells re-run, **150 ok / 0 errors / 0 PC degeneracies**. Spliced into
`runs/m6-wt-ladder-final.parquet` (750 rows; the 26 Aug
`runs/m6-wt-ladder.parquet` is left untouched for audit).

- **What was wrong.** `_parse_name_list` carried a substring guard on top of a
  word-boundary regex that already prevented the problem it was written for,
  so every time it fired it deleted a genuine claim. Three WT names can be
  deleted this way (`validate_load_in`, `validate_load_out`, `validate_osr_in`
  — the short, unqualified member of each family), each replaced by a random
  top-up. **LT's menu has no such pairs, so LT was untouched.**
- **How often — now measured at n=50 per budget**, via the
  `n_substring_conflicts` counter that records what the removed guard *would*
  have dropped: **0.02 / 0.14 / 1.02 per cell at k = 7 / 14 / 21**. The
  incidence scales with budget, as expected (more claims, more chances to
  collide), reaching ~1 affected pick in 21 at the top budget. The earlier
  3-cell probe (0, 0, 2 at k=21) was consistent with this.
- **What it moved: nothing that resolves.** `team` rose at every budget by
  **+0.0059 / +0.0075 / +0.0048**, all far below MDE, **all p ≥ 0.56**. The
  direction is as predicted — restoring deleted claims should help the arm —
  but the magnitude is not detectable.

| k | team (26 Aug) | team (re-run) | loop | delta vs loop | MDE | Welch p | verdict |
|---|---|---|---|---|---|---|---|
| 7 | 0.1791 | 0.1850 | 0.1451 | **+0.040** | 0.033 | 0.0008 | resolved (team) |
| 14 | 0.2176 | 0.2251 | 0.2388 | −0.014 | 0.032 | 0.31 | below MDE |
| 21 | 0.2402 | 0.2451 | 0.2854 | **−0.040** | 0.040 | 0.0051 | resolved (loop) |

**All three verdicts are unchanged**, so the headline tally is unchanged:
**24 contrasts, 10 resolve, 9 favour the loop, 1 favours a topology.** The WT
k=21 loop win survives at −0.040 (was −0.045); the WT k=7 inversion survives
at +0.040 (was +0.034) and is still explained by the broken denominator there
(the loop loses to random at k=7).

The cost frontier is also unchanged in every verdict: `team` moves 0.218 →
0.225 at k=14 and 0.240 → 0.245 at k=21, dominated at both, and **both blind
fan-in rungs remain strictly dominated 12/12** across the six chamber-budget
points.

### Provenance: this splice crosses a stamp boundary, and here is why it is sound

`m6-wt-ladder.parquet` (26 Aug) predates the provenance columns — 38 columns
against the re-run's 48, no `blas_backend`. So comparing new `team` rows to
old `llm_pc` rows is exactly the mixed-provenance case
`require_homogeneous_provenance` exists to refuse, and the analyzer *did*
refuse until passed `--allow-mixed-provenance`.

We did **not** backfill stamps onto the old file — writing a stamp we did not
observe defeats the guard. Instead the provenance was established by evidence:

1. **Origin.** The VPS holds `m6-wt-ladder.parquet` at a byte-identical md5
   (`b416f14f…`) to the local copy, dated 26 Aug — it was produced there.
2. **Backend today.** The VPS reports `scipy-openblas 0.3.34.0.0` on
   `Linux-x86_64`, matching the re-run's stamp.
3. **Backend stability across the window.** A 9-cell seeded, LLM-free `random`
   sweep run on the VPS on 30 Aug **reproduces `wt-random-vps.parquet`
   (26 Aug, stamped OpenBLAS) exactly — 9/9 on both F1 and SHD, max |diff| =
   0.000e+00.** Since PC amplifies a 1e-10 perturbation into structural noise
   (§"BLAS backend"), bit-exact reproduction is a sharp test: any backend
   change would have shown.

**Rule for the next such splice**: unstamped is not the same as wrong, but it
must be *established* rather than assumed, and a seeded LLM-free arm is the
cheapest instrument for doing it.

## M7 PHASE 1 (2026-08-30): `overlap_frac = 0.0` was a mirage, but redundancy is still not the cause

`runs/m7-phase1.parquet` — **20/20 cells, 20 ok, 0 errors, 0 PC degeneracies.**
LT, `llm_pc` + `team`, k=30, n=10, `deepseek-v4-flash-0731`, VPS
(`scipy-openblas`), ~35 min wall on 6 workers.

**The question**: why does `team` lose to the loop at equal experiment count?
Three hypotheses predicted the same recorded symptom, so they could only be
separated by what each arm actually *bought* — hence the `chosen_experiments`
roster instrument (shipped 2026-08-29, which is why M6's rows cannot answer
this and the cells had to be re-run).

### It replicates M6 first

| | loop | team | delta |
|---|---|---|---|
| M6, 24 Aug, n=30 | 0.420 ± 0.039 | 0.374 ± 0.046 | **−0.046** |
| M7 P1, 30 Aug, n=10 | 0.427 ± 0.042 | 0.379 ± 0.056 | **−0.048** |

Six days, a separate sweep, and the delta reproduces to 0.002. The n=10 delta
is itself *below* its own MDE (0.062) — n=10 was sized for the mechanism, not
for the contrast — but the contrast was already resolved at n=30, and the two
runs agreeing this closely is the useful part.

### What team buys, in variables rather than menu entries

The LT menu carries up to three entries per actuated variable
(`weak`/`mid`/`strong`), so 30 distinct *experiments* can touch 30 variables or
12. Counting in variables:

| | loop | team | delta | MDE | |
|---|---|---|---|---|---|
| experiments bought | 30.0 | 30.0 | +0.000 | 0.000 | matched by construction |
| **distinct variables** | **27.9** | **23.4** | **−4.500** | 2.273 | **RESOLVED** |
| variables bought at >1 strength | 1.8 | 6.3 | +4.500 | 1.951 | **RESOLVED** |
| zero-variance columns dropped | 0.9 | 3.1 | — | — | consistent |

**`overlap_frac` reads exactly 0.0 in all ten team cells, and 5.6 variables
were bought by both scouts** — 24% of team's variable coverage. The metric is
structurally incapable of seeing this: the two pools are disjoint *at the
experiment level by construction*, so zero measured overlap is guaranteed
rather than earned, while a quarter of the variable budget is spent twice.
This is H3 (blind depth duplication), and it is confirmed as a **description
of what team does**.

### Which hypothesis, precisely

- **H1 (scouts buy depth) — rejected.** Each scout individually is *more*
  breadth-seeking than the loop, not less: scout A repeats 0.8 variables over
  15 picks (0.053/pick), scout B 0.2 (0.013/pick), the loop 2.1 over 30
  (0.070/pick). Nothing is wrong with either scout's own behaviour.
- **H2 (forced allocation, lopsided) — rejected in that form.** The split is
  even: A touches 14.2 distinct variables, B 14.8. Neither pool is starved.
- **H3 (cross-scout duplication) — confirmed as the mechanism of the variable
  deficit.** 14.2 + 14.8 − 5.6 = 23.4 exactly. The entire 4.5-variable deficit
  is scouts unknowingly buying the same variable at different strengths.

### Does the duplication explain the accuracy loss? Yes, about two-thirds of it

Answered on 2026-08-30 by direct manipulation, after a first attempt got it
wrong. Both attempts are recorded because the correction is instructive.

**Attempt 1, and why it does not count.** Within the loop arm, F1 looked flat
in how many variables it happened to touch (r = +0.027, slope +0.0007 per
variable) — but over a range of only 25–30 at n=10, extrapolated to team's
23.4, which sits below the loop's observed minimum. That reading was reported
and is **withdrawn**: it was a range-and-power artifact.

**Attempt 2: manipulate coverage directly.** Two LLM-free arms at LT k=30,
`coverage_max` and `coverage_min`, spanning 11 to 30 distinct variables at
identical budget and PC settings. 90 cells, $0 in API spend, plus `random` at
n=30 on the VPS (which also closes the cross-platform gap in the loop-vs-random
contrasts).

That design was **confounded** — all 9 `weak` menu entries sit on exactly the
variables `coverage_min` exhausts first, so the arms differed in breadth *and*
intervention strength, correlated at −0.891. See register entry 20. Repeated
with the menu restricted to mid+strong (`_ms` arms), giving 15 to 30 variables
with zero weak at either end:

| arm | variables | weak | F1 | SHD |
|---|---|---|---|---|
| `coverage_min_ms` | 15 | 0 | 0.325 ± 0.055 | 59.2 |
| `coverage_max_ms` | 30 | 0 | 0.434 ± 0.043 | 52.4 |

**+0.109 F1 across 15 variables, MDE 0.030 — RESOLVED. Slope +0.0073 F1 per
distinct variable.** Deconfounding *doubled* the effect rather than shrinking
it (the confounded estimate was +0.0036/variable), because the two channels had
been partly cancelling.

### The attribution

Both the loop (27.9) and team (23.4) sit inside the manipulated 15–30 span, so
this is interpolation, not extrapolation:

| | |
|---|---|
| coverage deficit, team vs loop | 4.5 variables |
| predicted F1 cost at +0.0073/variable | **−0.033** |
| measured team − loop | **−0.048** |
| share explained by coverage | **≈68%** |
| unexplained residual | −0.015 (below the loop-vs-team MDE of 0.036) |

**So `team`'s deficit is mostly redundancy after all** — invisible at the
experiment level, where `overlap_frac` reads exactly 0.0 by construction, and
plainly visible at the variable level, where 5.6 of its ~29 variable-slots are
spent twice. What remains after coverage is accounted for is smaller than the
contrast's own detection threshold, so this analysis cannot say whether any
genuine coordination cost exists on top.

**Two assumptions this attribution rests on**, both worth a reviewer's
attention. The slope is measured on arms with *deterministic* coverage, so
applying it to LLM arms assumes variable identity does not matter beyond
variable count — the manipulated arms choose how many, the LLM arms also choose
which. And the `_ms` pair retains a mid/strong imbalance that, taken at face
value, would move the attribution from 68% to 62% (register entry 20).

### What this corrects, twice

Project memory recorded from 25 Aug: *"`team` reaches identical 30/30 coverage
and is still −0.047, so its cost is genuine coordination, not redundancy."*
Coverage is identical at the **experiment** level and not at the **variable**
level, and the variable deficit now accounts for about two-thirds of the gap.
**The conclusion is withdrawn, not merely re-founded** — an earlier edit on
30 Aug said it survived, which was based on the flat-slope reading now
withdrawn above.

`random`'s VPS baseline from the same sweep: 21.7 variables (range 17–26),
F1 0.360 ± 0.051, `scipy-openblas` — available for the loop-vs-random contrasts
that were previously cross-platform.

**Datasets**: `runs/m7-phase1.parquet` (20 cells), `runs/m7-coverage.parquet`
(90, confounded, retained for reproducibility), `runs/m7-coverage-ms.parquet`
(60, deconfounded).

## PROVIDER DRIFT AND THE DRIFT AUDIT (2026-09-02)

While running the WT k=21 confirmation, DeepSeek's reasoning per call rose
**2.4x** under an unchanged model id, unchanged code and a pinned
`n_llm_calls` of 26 — and it was still climbing (r=+0.44 with launch order
over two hours). Full detail in register §32; two things belong in the results
record.

### 1. No archived result is affected

Sweeps ran with arms blocked in time (fixed 2026-09-02), so drift during a
sweep could have landed on one arm. Audited rather than assumed
(`analyze_drift.py`, probe = tokens per LLM call, launch order, residualised
on arm x budget):

| file | n | hours | blocks | residual trend | worst block | verdict |
|---|---|---|---|---|---|---|
| m4-pilot | 262 | 35.6 | 9 | −0.006 | 0.378 | CLEAN |
| m6-ladder | 450 | 16.9 | 15 | −0.001 | 0.330 | CLEAN |
| m6-wt-ladder | 750 | 21.4 | 15 | +0.002 | 0.384 | CLEAN |
| m6-wt-ladder-final | 750 | 98.3 | 15 | +0.001 | 0.384 | CLEAN |
| m6-wt-team-rerun | 150 | 5.0 | 3 | −0.007 | 0.246 | CLEAN |
| m6-lt-loop-curve | 210 | 13.1 | 7 | +0.008 | 0.353 | CLEAN |
| m7-p2-lt | 270 | 5.3 | 9 | +0.016 | 0.525 | CLEAN |
| **m7-p2-wt** | 600 | 7.9 | 12 | −0.007 | **0.730** | **FLAG 1/12** |
| m7-p2-ref | 90 | 3.7 | 3 | −0.032 | 0.430 | CLEAN |
| m7-varsplit | 90 | 3.8 | 3 | +0.004 | 0.105 | CLEAN |
| m7-wt-varsplit | 298 | 4.3 | 6 | −0.007 | 0.287 | CLEAN |

Residual trend is within **±0.032 of zero in every file**. Scope:
`window_overlap` is 0.00-0.15 throughout, so this establishes that no drift
was detectable *within* blocks, not that between-block drift is impossible —
arm and window are confounded by construction under the old ordering, and that
gap cannot be closed retroactively.

### 2. A 1.7x swing in reasoning moved F1 by 0.004

The single flagged block is the useful one. `shared_blackboard` WT k=14:
reasoning per call **halved** across the block (5,520 -> 3,210, r=−0.730 over
50 cells in 74 minutes), and **F1 moved −0.004 against an MDE of ~0.023**. The
same arm is flat at k=7 (1.00x) and k=21 (0.98x).

So the provider genuinely moves on hour timescales and accuracy barely
notices. **This is a robustness result the paper should state**, not merely a
caveat: it bounds how much any given reasoning shift can plausibly matter, and
it is measured rather than argued.

**For the reproducibility section: a pinned model id does not pin the
computation.** Second recorded instance — 2026-08-13 was 4.35x tokens x 1.55x
throughput under unchanged weights. Recording `n_llm_calls` and `tokens_out`
per cell is what makes the question answerable at all.

---

## WT k=21 CONFIRMATION AT n=132 (2026-09-02): the prediction lands, the house bar does not clear

`runs/m7-wt-varsplit-n132.parquet` — **464 cells, 456 ok, 8 errors**, WT
`standard` k=21, `deepseek-v4-flash-0731`, VPS (`scipy-openblas`), arms
INTERLEAVED. Pre-registered before launch in
`docs/superpowers/specs/2026-09-02-wt-varsplit-confirmation.md` (commit
`c673121`), which fixed the predicted value, the sample size and the decision
rule while no new data existed.

**Predicted +0.0149. Measured +0.0139.**

| analysis | Δ | 95% CI | p | σ | n |
|---|---|---|---|---|---|
| **pooled (primary)** | **+0.0139** | **[+0.0032, +0.0246]** | 0.0117 | 2.53 | 121 / 131 |
| bootstrap, 100k resamples | +0.0139 | [+0.0032, +0.0245] | 0.0103 | — | — |
| new seeds only | +0.0118 | [−0.0020, +0.0256] | 0.096 | 1.68 | 73 / 81 |

Scored as pre-registered: `f1_rescored` at 9 PC seeds, clustered by distinct
design, Welch on cluster means. Zero is **outside** the interval; the predicted
value is **inside** it. The two-factor model's error is **−0.0010**.

### It does not clear the pillar's own 2.8σ bar, and that is the honest headline

2.53σ against a 2.8σ convention (≈ p<0.005). Resolving it needs **n≈154**; we
ran 132 and lost 8 to the feasibility guard. So:

> **The effect is significant at conventional levels and not at ours.** State
> both. The 2.8σ bar exists to control false positives while scanning dozens
> of exploratory contrasts; this is a single confirmatory test of a point
> prediction registered in advance, where that multiplicity argument does not
> apply the same way. We report the number, the bar, and let the reader choose
> — we do not quietly switch bars to the one that pays.

**No analytic technique closes the gap, and both were checked rather than
assumed:**

* **More PC seeds cannot.** At m=9, inference noise is only **18%** of the
  remaining variance; the rest is design variance (which experiments the LLM
  bought), which never averages away. m→∞ moves σ from 2.53 to **exactly
  2.80**. A verdict that turns on raising `m` after seeing the shortfall is
  decided by an analytic choice, not by evidence.
* **Bootstrapping cannot.** It estimates the same sampling distribution; it
  does not manufacture precision. Agreement was near-exact (SE 0.0055 both),
  which is expected since the cluster means are near-normal (Shapiro p=0.077 /
  0.220, skew 0.25 / 0.27). Its value here is corroboration by an assumption-
  free route, and it was committed to being reported whatever it said.

The clean route to the house bar is an **independent replication at
pre-specified n≈180**, never an extension of this sample — that would be
optional stopping on a result already seen.

### The decision rule was mis-specified, and the correction is ours to own

The pre-registration said: *"still below MDE at n=132 → MODEL FALSIFIED where
it predicts hardest."* Applied literally that is the verdict, and the analysis
script printed it.

**The label was wrong.** It conflated two questions — *did the effect clear our
threshold* and *was the prediction accurate*. Falsification requires the point
estimate to disagree with the prediction; it agrees to 0.001. What happened is
the test was under-powered: n=132 came from the n=50 MDE, the realised spread
was larger, and 8 cells went to the guard.

Recorded plainly because the failure mode is instructive: **a decision rule
keyed on a significance threshold cannot evaluate a point prediction.** The
rule should have keyed on whether the interval contains the prediction versus
contains zero. Had the estimate come back at +0.002 the original rule would
have been right and we would have reported falsification — the rule caught the
wrong thing, not the wrong answer.

### The model's record, stated with its miss

| chamber | k | predicted | measured | agreement |
|---|---|---|---|---|
| LT | 30 | +0.033 | +0.043 (resolved) | 1.30x |
| WT | 14 | +0.010 | −0.000 (below MDE) | **miss** |
| WT | 21 | +0.0149 | **+0.0139** (p=0.012) | **0.93x** |

Two close, one miss. WT k=14 predicted a small positive and measured zero;
both sit inside their bounds, so the two are not inconsistent, but the point
estimate does not match and saying "3/3" would be counting verdicts rather
than predictions.

### Free robustness result: the arm means ignored a 2.4x reasoning shift

The pre-registered pooling check compared seeds 0-49 (2026-09-01) against
50-131 (2026-09-02), across a provider regime change that took cells from
415 s / 67k output tokens to ~1,500 s / ~165k under an unchanged model id
(register §32):

| arm | old (n=50) | new (n=81/73) | diff | bound |
|---|---|---|---|---|
| `team` | 0.2431 | 0.2480 | +0.0049 | 0.0242 |
| `team_varsplit` | 0.2598 | 0.2598 | **+0.0001** | 0.0242 |

Both agree, so pooling is permitted by the rule set in advance. **This is the
second independent measurement that accuracy is nearly insensitive to large
reasoning shifts** — the first being `shared_blackboard` WT k=14, where
reasoning per call halved and F1 moved 0.004. Together they are a reportable
robustness claim, not merely a caveat.

### Feasibility guard

`team_varsplit` raised on **8 of 132 (6.1%)**; `team` on 0 of 132. Higher than
the 4% seen at n=50 — same code, so the earlier figure was a small sample.
The guard fires before any experiment is bought or scored, so the surviving
cells are selected on partition structure, not on outcome. Quote 6.1%.

---

## WT `team_varsplit` (2026-09-02): the non-replication is PREDICTED, not a failure

`runs/m7-wt-varsplit.parquet` — **300 cells, 298 ok, 2 errors**, WT
`standard`, k ∈ {14, 21}, n=50 per arm, `deepseek-v4-flash-0731`, VPS
(`scipy-openblas`), 3 h 32 m on 6 workers. All three arms in ONE run.
Scored at **9 PC seeds, clustered by distinct design** (`rescored-vps`).

The LT result below rests on 90 cells at one budget on one chamber, so this
was the replication that mattered. **It does not replicate.**

| contrast | LT k=30 | WT k=14 | WT k=21 |
|---|---|---|---|
| `team_varsplit` − `team` | **+0.0428** | **−0.0000** | +0.0172 |
| MDE | 0.0189 | 0.0232 | 0.0242 |
| verdict | **RESOLVED** | **flat** | below MDE |

Arm means (re-scored, design-clustered):

| arm | WT k=14 | WT k=21 |
|---|---|---|
| `llm_pc` (loop) | 0.2445 | 0.2727 |
| `team_varsplit` | 0.2240 | 0.2603 |
| `team` | 0.2241 | 0.2431 |

`team` − `llm_pc` is **−0.0296 RESOLVED** at k=21 and −0.0205 (below MDE) at
k=14, so the *deficit* the mechanism is supposed to close is present on WT.
What is absent is the closing of it.

### The mechanism fires; the accuracy does not follow

The manipulation works exactly as designed — this is not an implementation
failure:

| distinct variables bought | k=14 | k=21 |
|---|---|---|
| `team` | 11.52 | 16.06 |
| `team_varsplit` | **12.40** | **17.40** |
| loop | 11.64 | 17.14 |

+0.88 and +1.34 variables, `overlap_frac` 0.000 in both arms by construction.
At k=21 `team_varsplit` buys **more** distinct variables than the loop (17.40
vs 17.14) and still scores 0.012 lower. On LT the same +5.5 variables bought
+0.036 F1; on WT +1.34 buys nothing that resolves.

### A two-factor model predicts all three verdicts (added 2026-09-02)

An earlier version of this section stopped at "WT's menu gives the
manipulation almost no room" — true, but a post-hoc rationalisation with no
prediction in it. It is now a quantity, and it predicts the outcome:

> predicted gain  =  **coverage exchange rate**  ×  **variables recovered**

Both factors are measured **without any LLM**. The exchange rate is F1 per
additional distinct variable, regressed on the LLM-free arms alone
(`coverage_max` / `coverage_min` / `random`) with budget as a fixed effect —
a property of the *chamber's inference problem*. Variables recovered is what
partitioning actually buys — a property of the *menu*.
(`evaluation/chamber_pipeline/analyze_headroom.py`.)

| chamber | exchange rate | n cells |
|---|---|---|
| LT | **0.0061 ± 0.0005** | 240 |
| WT | **0.0111 ± 0.0006** | 450 |

**The two factors move in opposite directions, which is why neither alone
explains the non-replication.** WT's exchange rate is nearly **twice** LT's —
a distinct variable is worth *more* there, not less. What WT lacks is
headroom: 28 entries over 21 variables (1.33 each) against LT's 59 over 30
(1.97), and 18 of WT's entries are singletons.

| chamber | k | rate | variables recovered | **predicted** | **measured** | MDE | predicted verdict | actual |
|---|---|---|---|---|---|---|---|---|
| LT | 30 | 0.0061 | 5.47 | **+0.033** | **+0.043** | 0.019 | resolves | **RESOLVED** ✓ |
| WT | 14 | 0.0111 | 0.88 | **+0.010** | −0.000 | 0.023 | below MDE | below MDE ✓ |
| WT | 21 | 0.0111 | 1.34 | **+0.015** | +0.017 | 0.024 | below MDE | below MDE ✓ |

**Three for three on the verdict, and WT k=21 is nearly exact** (+0.015
predicted, +0.017 measured). Using instead the LT exchange rate from the
direct 15-vs-30-variable manipulation (0.0073, `M7 PHASE 1`) rather than this
regression puts LT at +0.040 against +0.043 measured — a 7% error from an
independent measurement of the same quantity.

**So the mechanism does not fail on WT; it is predicted to be undetectable
there.** That is a different and much stronger claim than non-replication:
the model says *in advance* which action spaces reward partitioning by
variable, and it correctly called the one where our own pre-registered
prediction would not resolve at n=50.

### The moderator is the ACTION SPACE, not the chamber

The user-facing form of this — the thing that transfers off our benchmark —
is that partitioning by role pays exactly to the extent that the action space
affords duplication. That quantity is computable **before running any agent**:
split the menu into two disjoint halves, have each side buy k/2 uniformly at
random, count the variables both touch (`a_priori_headroom`).

| chamber | menu | entries/variable | k | a-priori shared | observed `team` shared |
|---|---|---|---|---|---|
| LT | 59/30 | 1.97 | 30 | 4.14 | 6.50 |
| WT | 28/21 | 1.33 | 14 | 1.06 | 1.90 |
| WT | 28/21 | 1.33 | 21 | 1.85 | 2.42 |

The uniform model **under-predicts by ~1.5×** on both chambers, and for a
reason worth stating rather than tuning away: real scouts concentrate on the
variables that look informative, so they collide more often than random draws
do. Treat it as a **lower bound that ranks action spaces correctly** — the
LT:WT ratio is 3.9 predicted against 3.4 observed — not as a point estimate.

This is the sentence that reaches the loop-vs-graph discourse: two sub-agents
handed disjoint *task lists* still work the same modules; partition the
*module space* and the duplication goes away. How much that is worth is
`exchange rate × headroom`, and both terms are measurable in any benchmark
without running a model.

### The confirmatory test this makes available

The model's WT prediction is a real number, not a null: **+0.015 at k=21**.
At the observed spread that needs **n ≈ 132** per arm to clear its own MDE
(`50 × (0.0242/0.0149)²`), against the n=50 we ran. So the pre-registerable
follow-up is: *run WT k=21 varsplit vs team at n≈132 and the effect should
resolve at +0.015*. It is ~250 additional WT cells. **If it resolves there,
the non-replication converts into a confirmed quantitative law across two
chambers; if it does not, the model is falsified on the chamber where it
predicts hardest.** Either way it is a result, which is more than the current
"below MDE" delivers.

**Caveats, so this is not over-sold.** The exchange rate is measured on
LLM-free arms and applied to LLM arms, which assumes the coverage curve is
arm-independent — supported by the coverage oracle tying every LLM arm, but
an assumption. "Variables recovered" is measured from the runs, not predicted
from the menu; the fully a-priori version is the weaker lower bound above.
And three points is a model that fits, not a law that has been tested.

### The arm is INFEASIBLE at k/M = 0.75, by construction

Both errors are `partition_pools_by_variable` raising, at k=21 seeds 7 and 49
(**2 of 50, 4%**): a variable partition left scout B a pool of 10 entries
against a budget of 10, where the selection loop is inert because every name
gets queried.

This is a real limit of partition-granularity interventions, worth stating in
the paper rather than hiding: **the trick needs menu slack, and slack vanishes
as the budget approaches the menu size.** At WT k=21 the scout budgets are 11
and 10, so a feasible split needs 23 of 28 entries — five to spare — and claims
are assigned before balancing, so a scout claiming all three fat variables
(`load_out` 4, `load_in` 3, `hatch` 3) plus eight singletons takes 18 and
starves its peer. LT k=30 had 59 entries over 30 variables and could not hit it.

At 4% the surviving cells are close to an unbiased sample, but the selection
is on claim structure, which is the mechanism variable — so quote k=21 with
the exclusion stated.

### What this does to the paper's positive result

> The partition-granularity manipulation is demonstrated on LT k=30
> (+0.043, resolved, and a pre-registered slope predicting +0.040), and
> **does not reproduce on WT at either budget with n=50**. The mechanism
> variable moves on both chambers; the accuracy gain follows only where the
> menu leaves enough duplication to remove.

Resolving WT k=21's +0.017 would need **n ≈ 250 per arm**. That is not a null —
it is an equivalence bound at ±0.024 — but it is not the two-chamber
manipulation the earlier draft assumed.

**A correction to what was reported mid-run.** At cell level the two WT
budgets gave +0.0155 and +0.0160, and the stability across independent budgets
looked like a weak but real replication. Re-scored at 9 PC seeds, k=14 is
**−0.0000**. The apparent stability was single-draw PC noise — the exact
failure mode register §27 documents, arriving a second time in the same
quantity it was written about.

## M7 `team_varsplit` (2026-08-30): the deficit was redundancy, and a one-line change to WHAT is partitioned recovers it

`runs/m7-varsplit.parquet` — **90/90 cells, 90 ok, 0 errors, 0 PC
degeneracies.** LT, k=30, n=30 per arm, `deepseek-v4-flash-0731`, VPS
(`scipy-openblas`), 2 h 55 m on 6 workers. All three arms in ONE run, so the
contrast carries no cross-era confound.

**The strongest result in the chamber pillar, because it is a manipulation
confirming a mechanism rather than another observational contrast.**

| arm | distinct variables | shared | F1 | sd | SHD |
|---|---|---|---|---|---|
| `llm_pc` (loop) | 27.5 | — | 0.411 | 0.044 | 54.3 |
| `team` | 22.7 | **6.50** | 0.388 | 0.050 | 55.5 |
| **`team_varsplit`** | **28.2** | **0.00** | **0.424** | 0.045 | **53.4** |

### The pre-registered test

The prediction was fixed before the run, from a slope measured on unrelated
LLM-free arms (`coverage_*_ms`, +0.0073 F1 per distinct variable):

| | |
|---|---|
| predicted gain, +0.0073 x 5.5 variables | **+0.0399** |
| **observed gain** | **+0.0360** |

| contrast | delta | MDE | verdict |
|---|---|---|---|
| `team_varsplit` − `team` | **+0.0360** | 0.0344 | **RESOLVED** |
| `team_varsplit` − `llm_pc` | +0.0127 | 0.0322 | below MDE |
| `team` − `llm_pc` | −0.0233 | 0.0342 | below MDE |

Changing **only what gets partitioned** — identical topology, budgets, four
negotiation calls and A-wins-ties rule — recovers the deficit and brings the
two-agent arm level with the single sequential loop. Shared variables went
6.50 → **exactly 0.00**; distinct variables 22.7 → 28.2, slightly above the
loop's own 27.5.

**For the paper**: the cost measured across the whole ladder is not the cost of
having several agents, nor even of partitioning their information. It is the
cost of partitioning it **on the wrong object**. Drawn where the information
actually lives, a two-agent split is free.

### The caveat that must travel with it

`team` − `llm_pc` came in at **−0.023** here, against M6's −0.046 (n=30) and
M7 Phase 1's −0.048 (n=10). Pooling this run with Phase 1 — provenance verified
identical (OpenBLAS, flash-0731, LT k=30, same day) — gives **n=40 per arm:
−0.0296 against an MDE of 0.0298, i.e. just below threshold.**

So the honest statement is:

> `team_varsplit` beats `team` by a resolved **+0.036** and matches the loop.
> The `team`–loop deficit it closes is itself only marginally resolved at n=40
> (−0.030, MDE 0.030) and varies run to run from −0.023 to −0.048.

The recovery is **121% of the pooled deficit** — the arm fully closes a gap
whose size we know less precisely than we would like.

**The mechanism variable carries no such doubt.** Distinct variables are
near-deterministic per arm across independent runs (`team` 22.7 / 23.4; loop
27.5 / 27.9), and `shared` is 6.5 / 5.6 against a structural 0.00. Whatever is
adding variance to F1 is not touching what the arms buy.

### Why the F1 variance, and what follows

`llm_pc` and `team` run with **temperature unpinned**, so the seed governs only
the fallback RNG and PC; every cell is an independent draw from the provider's
default sampling (project memory records the same seed giving F1 0.330 and
0.482). This run is the clearest evidence yet that it inflates variance in
**arm means**, not only in cells — three estimates of one contrast spanning
−0.023 to −0.048.

**Pin temperature on the LLM arms before the next comparative sweep**, and
record the value per cell. Recorded as a scope limit on every contrast measured
before that lands.

## M7: `team`'s coordination is at CHANCE on the axis that costs it (2026-08-30)

The mechanism result above says team duplicates variables. This asks whether
its negotiation provides *any* protection against that, and the answer is no.

### What the negotiation actually decides

Four LLM calls (propose x2, revise x2), then a deterministic assembly. Recorded
diagnostics at LT k=30, n=10:

| | |
|---|---|
| conflicts to resolve (`n_contested`) | **1.2** of 30 claims |
| negotiation parse failures | 0 |
| claims needing truncation | 0 |
| claim's share of the resulting pool (`claim_pool_share`) | **0.51** |

Each scout claims its full 15 and they barely collide, because the menu is 59
entries wide. So the negotiation arbitrates almost nothing; it sets about
**half of each scout's option set**, and the other half is a seeded shuffle of
the ~29 unclaimed entries. Each scout then runs its own selection loop and
picks 15 from a pool of ~30.

### The null model

Split the menu into disjoint pools **at random**, pick 15 **at random** within
each pool — team's structure with the intelligence removed. 8,000 draws:

| | random null | actual `team` |
|---|---|---|
| scout A distinct variables (of 15) | 12.78 | **14.20** |
| scout B distinct variables | 12.76 | **14.80** |
| **variables bought by BOTH** | **4.11 ± 1.51** | **5.60** |
| distinct overall | 21.44 | 23.40 |

Two readings, and they are not in tension — `distinct = |A| + |B| − shared`:

- **Inside its own pool each scout clearly beats chance** (14.2 and 14.8
  against 12.8). The selection loops do real work.
- **Across scouts the coordination buys nothing.** 5.6 duplicated variables
  against 4.11 expected at random, z = +0.99 — if anything slightly worse, and
  within noise at n=10. **On the axis that costs accuracy, four LLM calls of
  negotiation perform at chance.**

### Why

Every stage that builds the pools is blind to variables. Conflict detection is
a set intersection on experiment NAMES; the leftover split is a parity slice of
a shuffled NAME list. Nothing in the pipeline knows `uniform_blue_mid` and
`uniform_blue_strong` are one variable.

**The scouts do not coordinate badly. They coordinate competently over the
wrong object.** For the paper: when work is partitioned between agents, the
partition has to be drawn where the *information* lives, not where the *task
list* lives.

### The one-change control: `team_varsplit`

Built 2026-08-30. Identical topology, budgets, four negotiation calls and
A-wins-ties rule; the only change is that pools are partitioned by VARIABLE, so
every entry of a variable travels to one scout and cross-scout duplication is
structurally impossible.

**Not a free win, and the outcome is open.** Concentrating a variable's entries
in one pool converts cross-scout duplication into within-scout duplication: a
~29-entry pool now spans only ~15 variables, so a scout must pick almost
exactly one entry per variable. Under `--mock-llm`, where selection degrades to
seeded random, the two effects cancel:

| | shared vars | per-scout distinct | total distinct |
|---|---|---|---|
| `team` | 3.83 | 12.5 / 12.3 | 21.0 |
| `team_varsplit` | **0.00** | 9.7 / 10.8 | 20.5 |

So the arm pays off only if scouts avoid SELF-repetition, which the real ones
do (0.8 and 0.2 repeats over 15 picks). **Pre-registered prediction**: if that
behaviour survives the narrower pools, distinct variables should reach ~29
against `team`'s 23.4, worth about **+0.041 F1** at the measured
+0.0073/variable — enough to close most of the −0.048 gap. If it does not, the
redundancy account is incomplete and the cost is coordination itself.

## M6 WT LADDER COMPLETE (2026-08-26): the topology result replicates

`runs/m6-wt-ladder.parquet` — **750/750 cells, 750 ok, 0 errors, 0 PC
degeneracies**, 21.3h wall on the VPS, **$11.64**, 127.7h active compute
across 6 workers. Grid: 5 rungs x k in {7,14,21} (k/M = 0.25/0.50/0.75 on
WT's 28-experiment menu) x 50 seeds. n=50 rather than 30 because WT compresses
effect sizes ~2.2x versus LT.

**Headline, scoped to what resolves (revised 2026-08-29): of the 24
topology-vs-loop contrasts — 4 multi-agent rungs x 3 budgets x 2 chambers —
**10 resolve at n=30/50, and 9 of those 10 favour the sequential loop.** The
tenth runs the other way. No fan-in topology ever resolves as *better* than
the loop on either chamber.

An earlier version of this line read "no multi-agent topology beats the single
sequential loop on EITHER chamber, at any budget where selection has signal",
and the table below it showed only the three budgets where the loop wins.
That is the claim the full grid does not support, for two reasons that must
travel with it.

**Exception 1 — at the lowest WT budget the ordering inverts, because the
baseline is broken there.** `team` beats the loop by **+0.040, resolved** at
WT k=7, and all four topologies are nominally above it (fan-in +0.029, roles
+0.016, chain +0.031, all below MDE). The reason is visible one table down:
**at WT k=7 the loop is itself significantly WORSE than random** — 0.145 vs
0.181, delta −0.036 against MDE 0.031, Welch p=0.0015. LLM selection actively
hurts at that budget, so the reference arm is below chance-level selection and
"beating the loop" there is not evidence for a topology. Report k=7 as a
regime where the comparison's denominator fails, not as a counterexample to
the topology result — and note the loop only overtakes random from k=14
(+0.031, p=0.028) and k=21 (+0.052, p=0.0004).

**Exception 2 — at LT's top budget nothing resolves at all.** All four deltas
at k=45 fall inside the MDE (−0.009, +0.014, +0.023, −0.003). That is an
equivalence bound, not a null: the design cannot separate the rungs there.
Note WT's top budget (k=21, the same k/M ≈ 0.75) *does* resolve three, so this
is specific to LT rather than a general property of high budgets.

**The chain is never resolved in either direction, anywhere.** All six of its
contrasts are below MDE (−0.038 to +0.031). "Delegation has measurable cost"
is not supported by this grid, and neither is its converse.

Every contrast, so the claim can be checked rather than taken:

| rung | LT k=6 | LT k=30 | LT k=45 | WT k=7 | WT k=14 | WT k=21 |
|---|---|---|---|---|---|---|
| ensemble `fan_in_homog` | −0.013 ns | −0.079 **R** | −0.009 ns | +0.029 ns | −0.048 **R** | −0.052 **R** |
| roles `fan_in_spec` | −0.046 **R** | −0.051 **R** | +0.014 ns | +0.016 ns | −0.044 **R** | −0.049 **R** |
| chain `planner_reasoner` | −0.038 ns | +0.011 ns | +0.023 ns | +0.031 ns | +0.022 ns | −0.024 ns |
| team (negotiation) | +0.006 ns | −0.047 **R** | −0.003 ns | **+0.040 R** | −0.014 ns | −0.040 **R** |

**R** = resolved against that cell's MDE; ns = below it. Negative favours the
loop. Reproduce with `analyze_results --input <ladder>.parquet --ladder`.

**The defensible sentence** is therefore: *where the comparison resolves, the
sequential loop is matched or beaten by no fan-in topology, and where it
resolves in the loop's favour the margin is 0.040-0.079 F1, on both chambers;
the one resolved exception is negotiation at the smallest WT budget.* The replication across two
chambers, different graphs (38 nodes/57 edges vs 32/42), different menus (59
vs 28) and different sample regimes (1,000 vs ~840 rows/experiment) is real
and is **the external-validity answer to "everything rests on LT's single
graph"** — it is the middle-budget result that replicates, not a claim about
every budget.

**Loop vs random** (recomputed 2026-08-26 on a matched platform; the figures
that stood here, +0.019 and +0.037, paired the VPS ladder against a *local*
random curve at n=30 and are superseded -- see §2b). Both arms VPS/OpenBLAS,
n=50, `runs/wt-random-vps.parquet`:

| k | loop | random | delta | MDE | Welch p | verdict |
|---|---|---|---|---|---|---|
| 7 | 0.1451 | 0.1813 | **−0.036** | 0.031 | 0.0015 | **RESOLVED** |
| 14 | 0.2388 | 0.2081 | +0.031 | 0.038 | 0.028 | below MDE |
| 21 | 0.2854 | 0.2339 | **+0.052** | 0.040 | 0.0004 | **RESOLVED** |

The matched contrast is **larger** at k=21 than the cross-platform one it
replaces. Unlike LT, WT does NOT converge at its top budget -- because
k/M=0.75 there is only 21 experiments absolute, against LT's 45. So **LT's
convergence is about absolute menu coverage, not budget fraction**; a useful
disambiguation for §5.

**k=7 is a resolved negative, not an uninformative band.** The earlier
reading -- "all five arms underperform random, report as below some budget
the LLM's selection is worse than chance" -- understated it: against a
matched-platform baseline the loop is worse than random by 0.036 at
**p=0.0015**, comfortably past the MDE. The claim is now positive and
directional: *on WT, below k≈10 the LLM's selection is measurably worse than
chance.* An earlier interim reading of k=7 as "splitting helps at low budget"
remains withdrawn.

**Conservation**: WT 64.3% (193/300 fan-in cells) against LT's 95.9%,
degrading 91% → 61% → 41% across budgets. `verify()` caught every overrun, so
this is provisioning, not mechanism — the WT c95/a95 figures were calibrated
from only 27 gate cells. **Report the two separately.** WT `team` carries no
conservation result at all (`_C95_NEGOTIATE` unmeasured for WT → forced None).

**Harness**: fallbacks 37/11,550 = 0.32%; 0 degeneracies; suspend **231s**
(the macOS gate recorded 70,029s — see register §9).

**Fixed after the sweep**: `allow_fallbacks` was True, so OpenRouter served 22
cells (2.9%) from OpenInference/Relace/DigitalOcean — unpinned, unknown
quantization. Impact nil (residualised +0.0095 vs −0.0003, p=0.55) but the
guarantee was void; now False. See register §8.

## COST–ACCURACY FRONTIER (2026-08-29): both blind fan-in rungs are dominated 12/12

Free result from the existing ladders — no new compute. `analyze_results
--cost-frontier` prices each arm in **LLM calls**, not dollars: call count is a
property of the topology, while price is a property of the provider that week
(the same model has billed 4.7x more on one endpoint than another). Every arm
buys exactly *k* interventions by construction, so the difference is
**coordination overhead alone**.

| arm | calls | overhead | what the overhead buys |
|---|---|---|---|
| loop (`llm_pc`) | k | — | reference |
| relay (`planner_reasoner`) | k | **+0** | a second system prompt at the seam |
| ensemble (`fan_in_homog`) | k+1 | +1 | the aggregator call |
| roles (`fan_in_spec`) | k+1 | +1 | the aggregator call |
| team | k+5 | +5 | 2 proposals, 2 revisions, 1 reconciliation |

At LT k=6 team's flat overhead is **+83%**; by k=45 it has amortised to +11%.

**Frontier (★ = Pareto-optimal; everything else costs more calls AND scores lower):**

| arm | LT k=30 | LT k=45 | WT k=14 | WT k=21 |
|---|---|---|---|---|
| loop | 0.420 / 30 | 0.417 / 45 | 0.239 / 14 | **0.285 / 21 ★** |
| relay | **0.431 / 30 ★** | **0.440 / 45 ★** | **0.260 / 14 ★** | 0.262 / 21 |
| ensemble | 0.341 / 31 | 0.409 / 46 | 0.191 / 15 | 0.234 / 22 |
| roles | 0.369 / 31 | 0.431 / 46 | 0.194 / 15 | 0.236 / 22 |
| team | 0.374 / 35 | 0.414 / 50 | 0.225 / 19 | 0.245 / 26 |

**Across all six chamber x budget points, both blind fan-in rungs are strictly
dominated — 12 of 12. Not one is worth its overhead at any budget on either
chamber.**

Two qualifications that must travel with this:

1. **The relay's stars are not "the relay is better".** Its accuracy edge over
   the loop is below MDE at every point (§"The chain resolves in neither
   direction"). What the frontier shows is that it is the only arm adding
   structure at *zero* call overhead. The honest sentence is **"structure is
   free when it costs no extra calls, and not worth paying for when it does"**.
2. **Pareto ranking ignores statistical resolution.** At LT k=6 and WT k=7
   `team` also lands on the frontier — as the most expensive endpoint with the
   nominally highest F1, and at both points that edge is below MDE. Read those
   stars as "not dominated", never as "best". A reviewer will check this.


## LT LOOP CURVE COMPLETE (2026-08-27): the gap closes because random catches up

`runs/m6-lt-loop-curve.parquet` — **420/420 cells, 420 ok, 0 errors, 0 PC
degeneracies**, 13.1 h wall on the VPS, **$7.26**, 76.9 h active compute
across 6 workers. Grid: `llm_pc` + `random` × k ∈ {6,12,20,30,40,50,59} × 30
seeds. Both arms fresh, one machine, one provider set, one model.

| k | k/M | loop | random | delta | MDE | Welch p | Holm | verdict |
|---|---|---|---|---|---|---|---|---|
| 6 | 0.10 | 0.2094 | 0.1627 | **+0.047** | 0.035 | 0.0004 | 0.0026 | **RESOLVED** |
| 12 | 0.20 | 0.2604 | 0.2466 | +0.014 | 0.034 | 0.26 | 0.78 | below MDE |
| 20 | 0.34 | 0.3553 | 0.3137 | **+0.042** | 0.033 | 0.0008 | 0.0038 | **RESOLVED** |
| 30 | 0.51 | 0.4156 | 0.3604 | **+0.055** | 0.035 | 0.00004 | 0.0003 | **RESOLVED** |
| 40 | 0.68 | 0.4208 | 0.3849 | **+0.036** | 0.031 | 0.0022 | 0.0089 | **RESOLVED** |
| 50 | 0.85 | 0.4106 | 0.4104 | +0.000 | 0.035 | 0.98 | 0.98 | below MDE |
| 59 | 1.00 | 0.4225 | 0.4146 | +0.008 | 0.030 | 0.46 | 0.93 | below MDE |

All four resolved points survive Holm correction across the seven contrasts.

**The mechanism of convergence, which we previously had wrong.** The loop's
own F1 saturates at ≈0.42 by k=30 and never improves (0.4156 → 0.4208 →
0.4106 → 0.4225). Random climbs the whole way (0.3604 → 0.3849 → 0.4104 →
0.4146). So the advantage does not vanish because the loop degrades — **it
vanishes because random catches up.** Above k/M ≈ 0.85 there is almost no
selection left to perform: both arms buy nearly the same set.

**Retracted: "LT's convergence is about absolute menu coverage, not budget
fraction."** That was inferred from the ladder's loop F1 plateauing between
k=30 and k=45, which is the *loop saturating*, not the *gap closing*. The
fresh curve separates the two and shows LT still holds a resolved +0.036 at
k=40. WT was never run above k/M=0.75 on either scaling, so this data does
not discriminate absolute coverage from budget fraction. **Open scope limit,
not a finding.**

**The low-budget reversal is WT-specific.** WT k=7 gives −0.036 (loop worse
than chance, p=0.0015); LT k=6 gives +0.047 (loop better, p=0.0004). Opposite
under *both* matched-k and matched-k/M readings, so it is a property of that
chamber — plausibly its 28-experiment menu — and not of small budgets as
such. Do not state "below some budget the LLM's selection is worse than
chance" without naming the chamber.

**k=12 is an observed non-monotonicity, reported not smoothed.** +0.014,
below MDE, sitting between two resolved positives, driven by random gaining
more than the loop over 6→12 (+0.084 vs +0.051). Checked against the
collinearity moderator (register §11) and it survives: restricted to cells
with no dropped columns the delta gets *smaller*, +0.0037. One of seven
points landing below MDE by chance is unremarkable; it is recorded as
observed.

**Harness**: fallbacks 9/6510 = **0.138%** and flat in k (0.00/0.00/0.17/
0.00/0.25/0.13/0.17%) — no §1 moderator. 0 degeneracies. Every cell
`scipy-openblas` / `Linux-x86_64`, `pc_alpha` 0.05, `max_rows` 300,
`collinearity_threshold` 0.999. Providers confined to the pinned fp8 set
(Parasail/SiliconFlow/Baidu), **no off-pin routing** — `allow_fallbacks:
False` holding. One live caveat: collinear-column drops are budget- and
arm-dependent on LT, biasing the low-budget contrast *conservatively*; see
register §11.

**Preflight (12 cells, k ∈ {15,59})** was clean on all four stated checks and
caught the BLAS confound that would otherwise have contaminated this curve
(§2b). Cost/wall scale as ≈`k^1.19`; the $14 projection overshot the $7.26
actual roughly 2×, so future LT estimates should use this curve's per-k costs.

## AGGREGATOR ABLATION + UNCONTRACTED CONTROL (2026-08-27)

Two experiments closing the two largest gaps in the chamber pillar's story.
Both VPS / `scipy-openblas`, `deepseek-v4-flash-0731`, pinned fp8 providers,
0 errors. Combined cost **$2.83**.

### 1. The aggregator is inert BY MEASUREMENT (`runs/agg-ablation.parquet`)

60 cells, LT k=30 (the budget where the fan-in negative lives), n=30 per arm,
both arms run fresh in one sweep.

| | F1 | sd |
|---|---|---|
| aggregator **honored** (`fan_in_agg`) | 0.3290 | 0.0395 |
| aggregator **discarded** (`fan_in_homog`) | 0.3259 | 0.0446 |

delta **+0.0031**, MDE 0.0305, Welch **p=0.78** — equivalence, well inside
the bound. The diagnostics matter more than the delta: across **30/30 cells**
the aggregator **dropped nothing, hallucinated nothing, never returned an
empty answer** (`agg_dropped`, `agg_hallucinated`, `agg_fallback` all 0;
`agg_named` mean 20.4 against 20.4 distinct experiments pooled).

**Given authority over the pooled set, the aggregator reproduces the union
verbatim.** So the Python dedup is a *faithful* implementation of what the
LLM aggregator does when asked, not a strawman — and the ladder's negative
fan-in result is not an artifact of discarding it.

The architectural reason, which the measurement confirms: by the time the
aggregator runs the scouts have **already bought** their experiments. Its
only levers are reordering (which reaches PC solely via `run_pc`'s row
subsample) and dropping (strictly less data). It cannot un-buy and holds no
information the scouts lack. That is a property of fan-in-*after-purchase*,
and it is the honest scope of the negative result: a fan-in where the
aggregator allocates budget *before* purchase is a different topology that
this ladder does not test.

Free consistency check: fresh `fan_in_homog` at k=30 scores 0.3259, against
0.337 predicted from the M6 ladder's −0.079 offset and the fresh loop curve's
0.4156. The arm reproduces across the Novita → pinned-fp8 provider change.

### 2. Contracts are a floor on effort, not only a ceiling on spend

`runs/uncontracted.parquet` — 60 cells, both chambers, n=30 each. The
UNCONTRACTED arm is `llm_pc` with the contract removed: no budget in the
prompt, the agent may answer `DONE`, and the adapter is capped at the menu
size (a physical limit, not a governance bound). **The cap never bound —
0/60 cells hit it, so every stop was voluntary.**

| chamber | bought | range | F1 | cost CV |
|---|---|---|---|---|
| LT (menu 59) | 28.9 (sd 4.9) | **6–33, 5.5×** | 0.4224 | 21% |
| WT (menu 28) | 12.8 (sd 3.6) | **7–19, 2.7×** | 0.2272 | 34% |

| comparison | delta | MDE | p | verdict |
|---|---|---|---|---|
| LT uncontracted vs contracted k=30 | +0.007 | 0.035 | 0.59 | below MDE |
| LT uncontracted vs contracted k=59 | −0.000 | 0.033 | 0.99 | below MDE |
| WT uncontracted vs contracted k=14 | −0.012 | 0.048 | 0.49 | below MDE |
| **WT uncontracted vs contracted k=21** | **−0.058** | 0.045 | **0.0007** | **RESOLVED** |

Three findings, in ascending order of interest:

1. **At matched spend the contract costs nothing in accuracy.** Every
   matched-budget contrast is below MDE. Governance is not paid for in
   quality here.
2. **Spend variance is outcome variance.** The stopping point predicts the
   result: r = **+0.51** on LT (p=0.004) and **+0.50** on WT (p=0.005). LT
   uncontracted F1 ranges 0.292–0.533. So an ungoverned agent is not merely
   unpredictable in cost — you cannot tell in advance which *graph quality*
   you will get. Contracted arms buy exactly k, sd = 0, by construction.
3. **On WT the agent stops in the wrong place, and the contract fixes it.**
   It quits at 12.8 of 28 available experiments; a contract mandating k=21
   beats it by **+0.058 at p=0.0007**. **The contract is a floor on effort,
   not only a ceiling on spend** — `k` is a commitment to do the work, not
   merely a cap on it. On LT the same agent stops at 28.9, right at the knee
   where the loop curve saturates, and loses nothing. Whether self-regulation
   suffices is therefore **chamber-dependent and not predictable in advance**,
   which is the governance argument in one sentence.

This independently reproduces the framework's Nov-2025 positioning —
"governance, not optimization" — on a pillar built five months later with a
different task, model and metric.

**Scope limit, stated not glossed:** removing the budget necessarily changes
the prompt (no budget line, plus a `DONE` option), so the contrast is
contract-plus-prompt, not contract alone. `build_uncontracted_select_prompt`
holds menu rendering, history block and answer format identical to
`build_select_prompt` to keep that difference as small as it can be, but it
cannot be zero.

## v4-PRO ROBUSTNESS CHECK (2026-08-28): the ordering survives; scale does not help

`runs/pro-lt.parquet` + `runs/pro-wt.parquet` — **160/160 cells, 0 errors**,
7.0 h wall on the VPS, **$14.55**. `deepseek-v4-pro`, LT k=30 n=30 and
WT k=21 n=50, contrast restricted to the decisive one (loop `llm_pc` vs
ensemble `fan_in_homog`). n=50 on WT because WT compresses effects ~2.2x —
at n=30 the MDE (0.051) exceeds the flash effect (0.052), so that run would
have been guaranteed inconclusive before it started.

### 1. The topology ordering is model-robust

Ensemble minus loop, provider- and platform-matched **within each model**:

| config | n | loop | ensemble | delta | MDE | p | verdict |
|---|---|---|---|---|---|---|---|
| LT k=30 flash | 30 | 0.4156 | 0.3259 | **−0.090** | 0.032 | <1e-6 | **RESOLVED** |
| LT k=30 **pro** | 30 | 0.3520 | 0.2765 | **−0.075** | 0.031 | <1e-6 | **RESOLVED** |
| WT k=21 flash | 50 | 0.2854 | 0.2336 | **−0.052** | 0.039 | 0.0004 | **RESOLVED** |
| WT k=21 **pro** | 50 | 0.2656 | 0.2453 | −0.020 | 0.036 | 0.11 | below MDE |

On LT the effect reproduces at nearly the same magnitude under a model
costing 3.9x more per cell. On WT it keeps its sign but attenuates below the
MDE. **The single sequential loop is not an artifact of one model snapshot**,
which was the largest open threat to the ladder's headline.

Report the WT pro cell as an attenuation, not a contradiction: the sign is
unchanged and the flash effect there was itself the smallest in the study.

### 2. The larger model is WORSE at this task, and it is resolved

Same arm, budget, seeds, platform and provider class; only the model differs:

| contrast | pro | flash | delta | MDE | p | verdict |
|---|---|---|---|---|---|---|
| LT k=30 loop | 0.3520 | 0.4156 | **−0.064** | 0.030 | <1e-5 | **RESOLVED** |
| LT k=30 ensemble | 0.2765 | 0.3259 | **−0.049** | 0.033 | 0.0001 | **RESOLVED** |
| WT k=21 loop | 0.2656 | 0.2854 | −0.020 | 0.039 | 0.16 | below MDE |
| WT k=21 ensemble | 0.2453 | 0.2336 | +0.012 | 0.036 | 0.36 | below MDE |

At **3.9x the cost per cell** ($0.123 vs $0.032), v4-pro selects measurably
worse experiments on LT — on both arms — and is indistinguishable on WT.
Model scale does not buy accuracy at experiment selection here.

**The comparison worth putting in the paper:** on LT, changing the
coordination topology costs **−0.075 to −0.090** F1, while changing to a
4x more expensive model costs **−0.064**. *Topology is at least as large a
lever as model choice, and it is the cheaper one.* That is the strongest
single sentence the coordination pillar can make.

No mechanism is claimed for why pro is worse. Do not speculate in the paper —
the harness, prompts, budget, seeds and platform are identical, and that is
all the design licenses.

**Harness**: 0 errors; fallbacks 3/900 (LT) and 1/1050 (WT), and **all of
them fall on the loop**, so the bias runs against the finding rather than
for it. Providers 97-99% Baidu, remainder StreamLake — the pinned fp8
per-model order, no strays. Single BLAS, single platform, single model tag.

---

## SINGLE-BACKEND RE-SCORE (2026-09-05): every headline verdict holds

`runs/rescored-single-backend.parquet` — the twelve M7 source files re-scored
together on one machine at 9 PC seeds: **2,604 cells, 19,854 design x seed
scorings, `rescore_blas_backend` uniformly `accelerate`**, folding in sources
that were originally `accelerate` AND `scipy-openblas`. Cost $0.

Register §31 found five of six coverage-oracle contrasts crossing BLAS
backends, and two verdicts moved when they were re-scored on one machine. The
open question since was whether the rest of the corpus hid more of the same.
**It does not.**

- **The coverage-oracle table (six contrasts): all six verdicts reproduce.**
  LT k=6 the loop wins (+0.036, MDE 0.030); WT k=21 the rule wins (−0.026,
  MDE 0.024, previously quoted −0.030); the other four tie.
- **Phase 2 (eighteen contrasts): seventeen reproduce exactly**, including
  every `one_shot` tie that carries the "record is not load-bearing" claim.
- **`team_varsplit` reproduces**: LT k=30 +0.041 resolved (was +0.043); WT
  k=14 +0.000; WT k=21 +0.014 below MDE — consistent with the confirmation's
  2.53σ not clearing the pillar's bar.

### The one contrast that is not stably resolvable: `critique` at LT k=30

It lands on either side of its own MDE depending on an analysis choice that
has nothing to do with the backend:

| basis for `llm_pc` | n | delta | MDE | verdict |
|---|---|---|---|---|
| reference file only (`m7-p2-ref`) | 30 | −0.013 | 0.020 | below MDE |
| pooled over three files | 68 | −0.015 | 0.014 | RESOLVED |

Pooling is defensible — the three sources' means are 0.4211 / 0.4230 / 0.4259,
agreeing far inside the MDE, which is the check CLAUDE.md requires before
pooling across a possible regime change. It buys real power. But a verdict that
turns on it is not a finding.

**This is the SECOND flip for this exact cell** — it was reported resolved-worse
on 31 Aug, retracted on 1 Sep after design-level re-scoring, and now sits on
the boundary again. Report `critique` as **tying the loop with the LT k=30
contrast on its MDE boundary**, permanently, and stop re-adjudicating it.

### An MDE convention that nearly flipped a verdict on its own

The house formula `2.8 * sd * sqrt(2/n)` assumes equal arms. Clustering by
distinct design breaks that badly here — `wt_coverage_max` yields **27 distinct
designs from 50 cells** against `llm_pc`'s 84 — and substituting `min(n_a, n_b)`
inflates the MDE by `sqrt(2/27) / sqrt(1/27 + 1/84)` = **1.23x**, which alone
turned WT k=21 from resolved to below MDE. The unequal-n form
`2.8 * pooled_sd * sqrt(1/n_a + 1/n_b)` is the correct one and is what the
numbers above use. **Any contrast between arms with different distinct-design
counts must use it**, and the coverage arms always will, because a
near-deterministic rule re-picks designs.

### Core-20 is now a standard column, and it is LT-only

`f1_core_rescored` is populated on **800/800 LT cells and 0/1,804 WT** —
`LT_CASE_STUDY_NODES` names the chambers' LT case study, and no WT equivalent
has been defined. So "no LLM arm beats round-robin coverage on the non-trivial
subgraph" is an **LT-only** statement; on WT it rests on full-node scoring.
State the scope. Like-for-like on LT, loop minus rule: **+0.014 / +0.008 /
−0.000** at k=6/30/45, none resolved — the earlier finding that the loop's
tight-budget win does not survive core-20 scoring, reproduced on one backend.

## Paper readiness (assessed 2026-08-28; amended 2026-08-31, 2026-09-02)

> **2026-09-02 amendment — the two lead sentences below both need restating,
> and the corpus now supports a better pair.**
>
> **1. "Topology is at least as large a lever as model choice" oversells.**
> It is true that fan-in *costs* 0.075–0.090, but the coverage oracle shows
> there is no topology *gain* available above small k — nothing we built beats
> a ten-line rule, and at WT k=21 the rule beats everything. The honest form
> is **topology can only cost you here**: you can lose 0.09 by choosing a
> fan-in and you cannot buy anything back by choosing a cleverer one.
>
> **2. "The contract is a floor on effort" is unchanged and is now the
> strongest positive in the corpus.** It should be co-headline, not §5.
>
> **The new lead, which the data does carry:**
>
> > On a task with a computable near-optimum, we measure agent topologies as
> > distance-from-optimum under contract-enforced matched budgets. LLM
> > selection beats a ten-line coverage rule only where the budget is too
> > tight for coverage to bind — and on the non-trivial subgraph, not even
> > there. Above that, no topology we built beats the rule and several lose to
> > it. No fan-in ever beats a single sequential loop.
>
> **What this buys:** a computable near-optimal reference policy is rare in
> agent benchmarks, and it converts three negatives into one measured claim
> with a ceiling. **What it costs:** it hands a reviewer the objection "your
> task is coverage-shaped." ~~That objection is correct — §29's bipartite,
> depth-1 ground truth says so — and the answer is to scope it in the title,
> not to argue it.~~ **Superseded 2026-09-09 (THE ORACLE PROBE): the
> objection is measured and refuted.** The rule is a plateau, not the ceiling
> — a ground-truth oracle sits above every arm at every budget, in the core
> subgraph on LT. Report the oracle curve beside every table; see threat 6.
>
> **The `team_varsplit` claim is no longer a single-chamber positive.** The
> non-replication on WT is *predicted* by an LLM-free two-factor model
> (`exchange rate × variables recovered`, 3/3 on the verdict) whose moderator
> is the ACTION SPACE, not the chamber. That is a stronger contribution than
> the original result, and it comes with a pre-registerable confirmatory test
> at WT k=21, n≈132. See the varsplit section.


> **Phase 2 amendment.** The two lead sentences below both survive Phase 2 —
> neither depends on the record axis. What Phase 2 changes is the *explanation*
> the paper may offer for the M6 ordering. `one_shot` carries no record and
> ties the loop at five of six budgets, so **the ordering is not explained by
> how much of the record survives**, and a draft that argues it that way is now
> contradicted by our own data. Two consequences: threat 1 below gains a
> sibling (the ladder's organising axis is unsupported at 5/6 budgets, which is
> a finding to report, not a defect to fix), and `critique` enters as a clean
> pre-registered negative. The one place the axis does hold — sharing a record
> beats splitting it at the middle budget, +0.053 LT / +0.046 WT — replicates
> across chambers and is the strongest single result in the corpus, but it is a
> mid-budget-only claim and must be stated as one.



**The empirical work now carries an AAMAS main-track submission.** Two weeks
earlier it did not — not because the results were weak, but because the title
promised a contracting framework while the experiments validated a
causal-discovery benchmark. Every arm in the registry was contracted, so
nothing measured what governance costs.

### The three ranked threats, all closed by measurement

| # | threat | status | evidence |
|---|---|---|---|
| 1 | The aggregator's output was discarded, so the fan-in negative could be a null-aggregator artifact | **CLOSED** | +0.003 against MDE 0.031, p=0.78; 30/30 cells dropped and hallucinated nothing |
| 2 | Everything rested on one model | **CLOSED** | a 3.9x pricier model reproduces the ordering on LT (−0.075 vs −0.090, both p<1e-6) and keeps its sign on WT |
| 3 | No contracted/uncontracted contrast existed | **CLOSED** | the control now exists on both chambers and yields the pillar's strongest framework claim |

### The two sentences to lead with

1. **Topology is at least as large a lever as model choice, and the cheaper
   one.** On LT, changing topology costs 0.075–0.090 F1; changing to a 4x
   pricier model costs 0.064. This converts a negative result about
   multi-agent systems into a positive claim about where to spend attention.
2. **The contract is a floor on effort, not only a ceiling on spend.** On WT
   the ungoverned agent quit at 12.8 of 28 experiments and a mandated k=21
   beat it by +0.058 (p=0.0007); on LT the same agent stopped at the knee and
   lost nothing. Whether self-regulation suffices is chamber-dependent and
   not knowable in advance.

### Still open, ranked

0. **The ladder's organising axis is unsupported at 5 of 6 budgets**
   (new 2026-08-31). Removing the record entirely (`one_shot`) costs nothing
   outside LT k=6. Report it: the M6 ordering is real and replicated, but the
   record-survival story we built it on is not what produces it. What remains
   is narrower and better evidenced — sharing a record beats splitting one at
   the middle budget, on both chambers.

1. ~~**The negative is carried by middle budgets.**~~ **CLOSED
   2026-08-29.** The headline above now states the scope it can support: of
   24 topology-vs-loop contrasts, 10 resolve and 9 favour the loop, with all
   24 tabulated so the sentence can be checked against the table rather than
   contradicted by it. Both exceptions travel with the claim — LT k=45
   resolves nothing (an equivalence bound, and note WT's equivalent k/M does
   resolve three, so it is specific to LT), and WT k=7 inverts because the
   loop is itself below random there (−0.036, p=0.0015), which makes it a
   broken denominator rather than a counterexample. The chain resolves in
   neither direction in any of its six contrasts.
2. **Conservation conflates mechanism with forecast.** LT 92.2% (249/270),
   WT 64.3% (193/300). A failure means `verify()` correctly CAUGHT an
   overrun: the mechanism worked every time, the cost prediction did not.
   Report as two numbers or a reader concludes the framework failed.

   **Both WT figures exclude `team` entirely** — all 300 WT `team` cells
   report `conservation_certified = None`, because its negotiate constant had
   never been isolated on WT and `is_provisional_calibration` correctly
   refuses to report conservation for a cell provisioned by a borrowed
   figure. So WT's H-C is currently missing its most-coordinated rung, which
   is the rung a reader will most want to see. **Unblocked 2026-09-05**
   (register §33): the constant is measured (6,102 per call, 27 cells,
   $0.13, drift audit clean) and WT `team` cells now certify True/False.

   **RECOVERED FOR $0, no re-run (2026-09-05, `recertify.py`).** The claim in
   the previous sentence of this entry — that the archived cells "cannot be
   retro-certified" because they ran under the wrong grant — was wrong, and
   checking it took three measurements. (a) `verify()`'s verdict is a pure
   function of state the cells already record, so the graph can be rebuilt,
   charged with the recorded per-node spend, and **the real `verify()`
   called** — not reimplemented, which matters because it carries a per-tool
   clause a scalar comparison drops. (b) The replay reproduces the recorded
   verdict on **300 of 300** cells of the two fan-in arms, where `verify()`
   did run. (c) The old grant never shaped the spend: **98 of 300 cells
   overspend by up to 13,833 tokens and complete normally**, and no node lands
   exactly on its ceiling (0 of 900) — a monitor that records rather than
   truncates.

   **WT `team` conservation: 202/300 = 67.3%** (90/100 at k=7, 56/100 at
   k=14, 56/100 at k=21). The corrected constant changes **no** verdict —
   identical under 4138 and 6102, because the correction only enlarges a grant
   and no cell sits in the band it moves. So WT H-C over all three graph arms
   is **395/600 = 65.8%**, against the 64.3% previously reported over two.
   Including the missing arm barely moves it.

   Scope: this worked because the correction enlarged the grant. A correction
   that SHRANK one, or an archive with cells sitting on their ceilings, would
   need the re-run — `recertify_frame` raises rather than return a number in
   that case.
3. **Chain vs loop cannot resolve at n=30.** At the observed spread,
   separating a ~0.03 gap needs n≈55. Reportable as an equivalence bound —
   the analyzer prints the MDE beside every delta so it cannot be read as a
   null — but it is not a finding.
4. **Fan-in is tested only after purchase.** By the time the aggregator runs
   the scouts have already bought their experiments, so it cannot un-buy and
   holds no information they lack. A topology allocating budget BEFORE
   purchase is a different design this ladder does not test. State it.
5. **Smaller disclosures.** Temperature unpinned, so the seed does not
   control the model (variance, not bias). The negotiation parser reads
   restatement as claim, inflating rung 4's headline metric. `overlap_frac`
   is structurally 0.0 for rung 4. Removing the budget necessarily changes
   the prompt, so the governance contrast is contract-plus-prompt.
6. ~~**The task is coverage-shaped, and we now have the evidence for it**~~
   **REFUTED BY MEASUREMENT 2026-09-09 — see "THE ORACLE PROBE" at the top
   of this document.** A ground-truth oracle sits +0.02–0.07 (LT) and
   +0.02–0.07 (WT) above every arm at every budget by ranking, +0.10–0.15
   by set on WT, in the core-20 subgraph
   on LT, and every LLM arm's purchases score as random on the oracle's
   marginal-gain scale. The threat now reads: *room existed and no topology
   found it*, which is a result, not a scope limit. The lagged-estimator
   idea below is dead, not deferred — the chambers ship no lagged ground
   truth to score against. The Antigravity verifier sentence survives as the
   TRANSFER condition (when partitioning pays elsewhere), not as a defence.
   The original entry, kept for the record: (new 2026-09-02, then the
   top-ranked threat). A ten-line LLM-free rule
   ties every LLM arm at 5 of 6 budgets and beats them all at WT k=21; on
   core-20 scoring it ties at every LT budget. §29 explains why — the
   contemporaneous ground truth is bipartite, depth 1, zero mediators — and
   §28 adds that 18 of 38 nodes are pure apparatus sources. The compressed
   objection is **"you flattened the structure that would make coordination
   pay, then reported that coordination doesn't pay."** It cannot be argued
   away and must be scoped in the title and abstract. The one closable
   version: the chamber's depth is TEMPORAL, and the authors' own WT case
   study answers the same autocorrelation problem with PCMCI+ rather than a
   different dataset — a lagged-estimator variant is the experiment that
   would answer it, at engineering cost and no API cost.

   **The scoping sentence now has a named foil** (added 2026-09-05, from
   `docs/related-work/2026-08-27-google-antigravity-teamwork.md`). Google's
   Teamwork post reports seven solved open problems, a cycle-accurate CPU
   simulator and two merged library optimisations — and **every one of them
   sits on a cheap automatic per-candidate verifier**: Lean checks the proof,
   an air-gapped Spike simulator checks the cycle counts in "continuous
   lockstep co-simulation", a benchmark checks the hash table. Their Long
   Proof pattern is built on exactly that — "Many candidate strategies are
   generated in parallel, each paired with a falsifier whose sole job is to
   break it" — and they give the reason: "the flaw stays invisible until deep
   into the attempt."

   So the boundary is statable in one sentence instead of conceded:
   **partitioning pays when the action space has headroom — which we measure
   and predict — or when a cheap verifier makes parallel generate-and-falsify
   affordable, which is their regime and not ours.** That converts the
   objection from a hole into a scope condition the paper states in its own
   voice, and it costs nothing to add. It does not remove the threat; it
   stops the threat from being the only thing a reader can say about the
   result.

### Method as a contribution

Twelve harness defects are recorded in the register, several worth reporting
rather than quietly fixing because they generalize to anyone benchmarking LLM
agents: a scaffold failure rate that varies with the experiment's x-axis
(§1); the linear-algebra backend determining a seeded result (§10); and five
separate tests that certified our REQUEST rather than what ran (§3-4, §7, §8,
§10, §12).
